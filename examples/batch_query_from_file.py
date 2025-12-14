import argparse
import json
import sys
from pathlib import Path

import requests


def load_questions(path: Path, limit: int | None = None) -> list[str]:
    lines = []
    for raw in path.read_text(encoding="utf-8").splitlines():
        q = raw.strip()
        if not q:
            continue
        # 支持以 # 开头的注释行
        if q.startswith("#"):
            continue
        lines.append(q)
        if limit and len(lines) >= limit:
            break
    if not lines:
        raise ValueError("问题文件为空或无有效内容")
    # 每条至少3字符，后端也会校验，这里预检更友好
    for i, q in enumerate(lines):
        if len(q) < 3:
            raise ValueError(f"第{i+1}行问题长度不足: '{q}'")
    return lines


def main():
    parser = argparse.ArgumentParser(
        description="从文本文件批量提交问题到 LightRAG /query/batch"
    )
    parser.add_argument(
        "--file",
        required=True,
        help="问题txt文件路径（每行一个问题）",
    )
    parser.add_argument(
        "--endpoint",
        default="http://localhost:9621/query/batch",
        help="LightRAG 批量接口地址",
    )
    parser.add_argument("--mode", default="mix", help="查询模式：local/global/hybrid/naive/mix/bypass")
    parser.add_argument("--top-k", type=int, default=None, help="实体/关系 Top-K")
    parser.add_argument("--chunk-top-k", type=int, default=None, help="初始向量检索的 chunk Top-K")
    parser.add_argument(
        "--include-references",
        action="store_true",
        help="返回引用信息（默认True，未指定则后端使用默认）",
    )
    parser.add_argument(
        "--include-chunk-content",
        action="store_true",
        help="在引用中包含 chunk 内容（可能较长）",
    )
    parser.add_argument("--max-concurrent", type=int, default=4, help="并发请求上限")
    parser.add_argument("--limit", type=int, default=None, help="仅取前N个问题用于测试")
    parser.add_argument("--api-key", type=str, default=None, help="X-API-Key 认证")
    parser.add_argument("--token", type=str, default=None, help="Bearer JWT 认证")
    parser.add_argument(
        "--output",
        type=str,
        default=None,
        help="保存结果到文件（.json 写完整响应；.ndjson/.jsonl 每行一个结果项）",
    )
    parser.add_argument(
        "--save-md",
        type=str,
        default=None,
        help="保存 Markdown 汇总文件（更易读，包含问题、回答与引用）",
    )

    args = parser.parse_args()

    try:
        questions = load_questions(Path(args.file), args.limit)
    except Exception as e:
        print(f"读取问题失败: {e}", file=sys.stderr)
        sys.exit(1)

    payload = {
        "queries": questions,
        "mode": args.mode,
        "max_concurrent": args.max_concurrent,
    }
    # 仅在提供时传入，保持与后端默认值一致
    if args.top_k is not None:
        payload["top_k"] = args.top_k
    if args.chunk_top_k is not None:
        payload["chunk_top_k"] = args.chunk_top_k
    if args.include_references:
        payload["include_references"] = True
    if args.include_chunk_content:
        payload["include_chunk_content"] = True

    headers = {"Content-Type": "application/json"}
    if args.api_key:
        headers["X-API-Key"] = args.api_key
    if args.token:
        headers["Authorization"] = f"Bearer {args.token}"

    try:
        resp = requests.post(args.endpoint, headers=headers, data=json.dumps(payload), timeout=300)
    except requests.RequestException as e:
        print(f"请求失败: {e}", file=sys.stderr)
        sys.exit(2)

    if resp.status_code != 200:
        print(f"服务返回错误 {resp.status_code}: {resp.text}", file=sys.stderr)
        sys.exit(3)

    data = resp.json()
    results = data.get("results", [])
    for idx, item in enumerate(results, start=1):
        print(f"\n==== 问题 {idx} ====")
        print(item.get("response", "<无响应>"))
        refs = item.get("references")
        if refs:
            print("\n引用：")
            for r in refs:
                rid = r.get("reference_id", "")
                fp = r.get("file_path", "")
                print(f"- [{rid}] {fp}")
                content = r.get("content")
                if isinstance(content, list) and content:
                    print("  内容片段：")
                    # 仅展示前1-2段，避免过长
                    for c in content[:2]:
                        print(f"    · {c[:200]}{'...' if len(c)>200 else ''}")

    # 保存到文件（可选）
    if args.output:
        try:
            out_path = Path(args.output)
            if out_path.parent:
                out_path.parent.mkdir(parents=True, exist_ok=True)
            suffix = out_path.suffix.lower()
            if suffix in {".ndjson", ".jsonl"}:
                with out_path.open("w", encoding="utf-8") as f:
                    for item in results:
                        f.write(json.dumps(item, ensure_ascii=False) + "\n")
            else:
                out_path.write_text(
                    json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8"
                )
            print(f"\n结果已保存到: {out_path}")
        except Exception as e:
            print(f"\n保存结果失败: {e}", file=sys.stderr)

    # 保存 Markdown 汇总（可选）
    if args.save_md:
        try:
            md_path = Path(args.save_md)
            if md_path.parent:
                md_path.parent.mkdir(parents=True, exist_ok=True)
            lines = ["# 批量查询结果", ""]
            for i, item in enumerate(results):
                q_text = questions[i] if i < len(questions) else f"<问题 {i+1}>"
                resp_text = item.get("response", "") or ""
                refs = item.get("references") or []
                lines.append(f"## 问题 {i+1}")
                lines.append("")
                lines.append(f"- 问题：{q_text}")
                lines.append("")
                lines.append("**回答**：")
                lines.append("")
                lines.append(resp_text)
                lines.append("")
                if refs:
                    lines.append("**引用**：")
                    for r in refs:
                        rid = r.get("reference_id", "")
                        fp = r.get("file_path", "")
                        lines.append(f"- [{rid}] {fp}")
                    lines.append("")
                lines.append("")
            md_path.write_text("\n".join(lines), encoding="utf-8")
            print(f"\nMarkdown 汇总已保存到: {md_path}")
        except Exception as e:
            print(f"\n保存 Markdown 失败: {e}", file=sys.stderr)


if __name__ == "__main__":
    main()
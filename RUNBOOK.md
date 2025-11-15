# LightRAG 本地运行手册（使用 Conda 与清华镜像）

本文记录在 Windows + Conda 环境下，使用清华 PyPI 镜像安装依赖并成功启动 LightRAG 服务器（API + 文档，WebUI 可选构建）的完整步骤与注意事项。

## 前置条件
- 操作系统：Windows
- 已安装 Conda（Miniconda/Anaconda 均可）
- 已克隆仓库至 `E:\Github\LightRAG`

## 步骤一：创建 Conda 环境（Python 3.12）

```powershell
conda create -y -n lightrag python=3.12
```

## 步骤二：使用清华镜像安装依赖（含 API 组件）

> 说明：`-i https://pypi.tuna.tsinghua.edu.cn/simple` 指定清华镜像；`-e ".[api]"` 为源码可编辑安装并包含 API 额外依赖。

```powershell
conda run -n lightrag python -m pip install -i https://pypi.tuna.tsinghua.edu.cn/simple -U pip
conda run -n lightrag python -m pip install -i https://pypi.tuna.tsinghua.edu.cn/simple -e ".[api]"
```

## 步骤三：准备配置与运行目录

1) 在项目根目录创建 `.env`（可复制 `env.example` 并按需调整），示例关键项：

```
HOST=0.0.0.0
PORT=9621
RAG_STORAGE_PATH=./rag_storage
INPUTS_FOLDER_PATH=./inputs
LLM_BINDING=openai
LLM_BINDING_MODEL=gpt-4o-mini
LLM_BINDING_BASE_URL=https://api.openai.com/v1
LLM_BINDING_API_KEY=
EMBEDDING_BINDING=openai
EMBEDDING_BINDING_MODEL=text-embedding-3-small
EMBEDDING_BINDING_BASE_URL=https://api.openai.com/v1
EMBEDDING_BINDING_API_KEY=
```

> 注：若暂时没有 API Key，仍可启动并访问 `/health` 与文档页面；提交查询时可能需要配置合法的 Key。

2) 创建输入与存储目录：

```powershell
mkdir inputs
mkdir rag_storage
```

## 步骤四：启动 LightRAG 服务器

### A. 直接启动（推荐）

```powershell
conda run -n lightrag lightrag-server
```

如遇到提示“Frontend Not Built”，有两种方案：
- 快速占位：在 `lightrag\api\webui\index.html` 放置一个占位页面（已在本仓库添加），即可跳过检查。
- 正式构建 WebUI：
  ```powershell
  npm install -g bun
  cd lightrag_webui
  bun install --frozen-lockfile
  bun run build
  cd ..
  ```

### B. 模块方式启动（备选）

```powershell
conda run -n lightrag python -m lightrag.api.lightrag_server
```

## 步骤五：验证服务运行

- 访问 Swagger 文档：`http://localhost:9621/docs`
- 访问 ReDoc 文档：`http://localhost:9621/redoc`
- 健康检查：
  ```powershell
  curl.exe http://localhost:9621/health
  ```

示例返回（截断）：

```json
{
  "status": "healthy",
  "working_directory": "E:\\Github\\LightRAG\\rag_storage",
  "input_directory": "E:\\Github\\LightRAG\\inputs",
  "configuration": { "llm_binding": "openai", ... },
  "core_version": "1.4.9.9",
  "api_version": "0253"
}
```

## 常见问题与排查

- 端口占用或重复启动：确保只运行一个 `lightrag-server` 进程；必要时结束后台重复进程后重试。
- 未构建 WebUI：若不需要前端界面，可保留占位 `index.html`；需要可视化界面时使用 Bun 构建。
- 网络与镜像：若清华镜像存在暂时网络问题，可重试或切换到官方 PyPI（不推荐在国内环境）。

## 后续使用建议

- 上传文档与建索引：通过 `/documents/upload` 或 WebUI 上传后即可使用 `/query/*` 端点进行检索与问答。
- 生产部署：参考 `docs/DockerDeployment.md` 或 `k8s-deploy/` 进行容器化与集群部署。

—— 完 ——


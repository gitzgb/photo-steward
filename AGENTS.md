# AGENTS.md — AI 视觉看图管家（photo_steward）

本目录是 AI 视觉看图管家的本地应用。所有在本目录内执行的任务均须遵守以下约定。

## 一、密钥与隐私红线（最高优先级）

1. **网页前端绝不存放密钥**。前端代码（`static/` 下的 HTML/CSS/JS）不得出现 `AI_BUILDER_TOKEN`、任何 `sk_` 开头的字符串或可直接调用平台的凭证。前端只能请求本地后端接口，由后端代为调用视觉模型。
2. **后端通过环境变量读取密钥**。密钥只能由后端进程从环境变量 `AI_BUILDER_TOKEN` 读取（本地开发由 `python-dotenv` 从 `.env` 加载）。禁止把密钥硬编码进任何代码文件。
3. **密钥只在后端进程内存中**。所有对 `https://space.ai-builders.com/backend/v1` 的请求必须在后端发起；禁止把 base URL、Bearer 头或凭证拼进前端可调的 URL 或响应中。

## 二、Git 仓库排除清单

公开仓库必须在 `.gitignore` 中排除以下项，任何人不得将其提交入库：

- `.env`（含真实密钥）
- `.mcp.json`（含凭证的 MCP 配置）
- 私人图片（如 `*.jpg`、`*.jpeg`、`*.png`、`*.gif`、`*.webp`、`*.bmp` 等测试/用户图片）
- `.venv/`（Python 虚拟环境）

对外只提供不含真实密钥的 `.env.example`。新增密钥类配置时，同步更新 `.gitignore` 与 `.env.example`。

## 三、部署规范

- 涉及平台部署、环境变量注入、服务名、日志排查、生命周期状态等细节时，一律遵循 **ai-builders-coach** 插件提供的规范（通过插件工具 `get_deployment_guide`、`get_base_url`、`explain_authentication_model` 获取权威口径），不要凭记忆或猜测。
- 平台 API 基础地址以插件 `get_base_url` 返回值为准；认证方式以 `explain_authentication_model` 为准。
- 本地运行默认只监听 `127.0.0.1`，不对外公开；如需公开发布须另行征得确认。

## 四、项目约定（继承工作区）

1. 外部原文件只看不改：未经明确确认，不修改、不移动、不删除本工作区以外的任何文件。
2. 产物一律保存在当前工作区。
3. 全程使用中文（回复、注释、说明）。

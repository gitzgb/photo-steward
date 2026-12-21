# AI 视觉看图管家 - 云端镜像
# 遵循 ai-builders-coach FASTAPI 部署规范：监听 PORT、依赖文件齐全、密钥走环境变量

FROM python:3.12-slim

WORKDIR /app

# 先装依赖，利用层缓存
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# 复制应用代码（.dockerignore 会排除 .env / .mcp.json / 图片 / .venv）
COPY . .

# 平台通过 PORT 环境变量注入监听端口，默认 8000
ENV PORT=8000
EXPOSE 8000

# 监听 0.0.0.0 才能被平台网关访问；密钥由平台注入的环境变量提供，镜像内不含密钥
CMD ["sh", "-c", "uvicorn server:app --host 0.0.0.0 --port ${PORT}"]

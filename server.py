"""
AI 视觉看图管家 - 本地后端

职责：
1. 托管前端静态页面
2. 接收前端上传的图片，在后端调用视觉模型（密钥只留在后端）
3. 把模型输出解析为结构化结果返回前端

安全约束：
- 前端永远拿不到 AI_BUILDER_TOKEN
- 服务只监听 127.0.0.1，仅本机可访问
"""

import base64
import json
import os
import re
from pathlib import Path

import httpx
from dotenv import load_dotenv
from fastapi import FastAPI, File, UploadFile
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

# 读取本地 .env（密钥只进后端进程内存）
BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")

API_BASE = "https://space.ai-builders.com/backend/v1"
MODEL = os.getenv("VISION_MODEL", "gemini-3.8-flash")
MAX_UPLOAD_BYTES = 12 * 1024 * 1024  # 单图上限 12MB
ALLOWED_MIME = {"image/jpeg", "image/png", "image/webp", "image/gif", "image/bmp"}

app = FastAPI(title="AI 视觉看图管家")

# 系统提示词：要求模型返回严格 JSON，字段固定
SYSTEM_PROMPT = """你是一个专业的图片内容分析助手。请仔细观察图片，只输出一个合法的 JSON 对象（不要 markdown 代码块，不要任何解释文字），包含以下字段：
{
  "category": "图片类别，如 风景/人像/美食/文档截图/商品/动物/建筑/其他，尽量具体",
  "summary": "核心文字摘要，用 1-3 句话概括图片主要内容与文字信息；若图中无文字就描述画面主体",
  "tags": ["结构化标签", "3-8 个中文标签，涵盖场景、主体、情绪、颜色、用途等维度"],
  "rename_suggestion": "文件重命名建议，给出 一个不含扩展名的简洁文件名，使用中文或英文，用下划线连接，不要用空格和特殊符号"
}
务必保证 JSON 合法、可被直接解析。"""


def _get_token() -> str:
    token = os.getenv("AI_BUILDER_TOKEN", "").strip()
    if not token:
        raise RuntimeError("后端未读取到 AI_BUILDER_TOKEN，请检查 .env 配置")
    return token


def _extract_json(text: str) -> dict:
    """从模型回复里稳健地提取 JSON 对象。"""
    text = text.strip()
    # 去掉可能的 markdown 代码块
    text = re.sub(r"^```(?:json)?\s*", "", text)
    text = re.sub(r"\s*```$", "", text)
    # 取第一个 { 到最后一个 }
    start, end = text.find("{"), text.rfind("}")
    if start != -1 and end != -1 and end > start:
        text = text[start:end + 1]
    data = json.loads(text)
    # 规整字段类型
    return {
        "category": str(data.get("category", "未分类")).strip(),
        "summary": str(data.get("summary", "")).strip(),
        "tags": [str(t).strip() for t in data.get("tags", []) if str(t).strip()][:8],
        "rename_suggestion": str(data.get("rename_suggestion", "")).strip(),
    }


@app.get("/api/health")
async def health():
    return {
        "ok": True,
        "model": MODEL,
        "token_configured": bool(os.getenv("AI_BUILDER_TOKEN", "").strip()),
    }


@app.post("/api/analyze")
async def analyze(file: UploadFile = File(...)):
    # 1. 校验文件
    content = await file.read()
    if not content:
        return JSONResponse({"error": "上传文件为空"}, status_code=400)
    if len(content) > MAX_UPLOAD_BYTES:
        return JSONResponse({"error": "图片超过 12MB 上限"}, status_code=413)
    mime = (file.content_type or "").lower()
    if mime not in ALLOWED_MIME:
        return JSONResponse({"error": f"不支持的图片类型: {mime}"}, status_code=415)

    # 2. 组装视觉请求（图片转 base64 data URI，密钥只在此处出现在后端）
    try:
        token = _get_token()
    except RuntimeError as e:
        return JSONResponse({"error": str(e)}, status_code=500)

    b64 = base64.b64encode(content).decode("ascii")
    data_uri = f"data:{mime};base64,{b64}"
    payload = {
        "model": MODEL,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": "请分析这张图片并按系统要求只返回 JSON。"},
                    {"type": "image_url", "image_url": {"url": data_uri}},
                ],
            },
        ],
        "temperature": 0.2,
    }
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
    }

    # 3. 调用模型
    try:
        async with httpx.AsyncClient(timeout=120.0) as client:
            resp = await client.post(
                f"{API_BASE}/chat/completions", headers=headers, json=payload
            )
    except httpx.RequestError as e:
        return JSONResponse({"error": f"网络请求失败: {e}"}, status_code=502)

    if resp.status_code != 200:
        return JSONResponse(
            {"error": f"模型接口返回 {resp.status_code}: {resp.text[:300]}"},
            status_code=resp.status_code,
        )

    # 4. 解析结果
    try:
        body = resp.json()
        raw = body["choices"][0]["message"]["content"]
        result = _extract_json(raw)
    except Exception as e:
        return JSONResponse(
            {"error": f"解析模型结果失败: {e}", "raw": resp.text[:500]},
            status_code=500,
        )

    result["filename"] = file.filename
    result["mime"] = mime
    result["size"] = len(content)
    return result


# 托管前端静态页面（放在最后，避免覆盖 API 路由）
app.mount("/", StaticFiles(directory=str(BASE_DIR / "static"), html=True), name="static")

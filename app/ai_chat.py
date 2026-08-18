"""AI สำหรับถามตอบทั่วไป แยกจากระบบข่าวโดยสมบูรณ์"""
import os

import httpx


SYSTEM_PROMPT = os.getenv(
    "AI_SYSTEM_PROMPT",
    "คุณเป็นผู้ช่วยภาษาไทย ตอบให้ถูกต้อง กระชับ และบอกอย่างตรงไปตรงมาหากไม่แน่ใจ",
)


def is_configured() -> bool:
    provider = os.getenv("AI_PROVIDER", "gemini").lower()
    required = {
        "gemini": "GEMINI_API_KEY",
        "anthropic": "ANTHROPIC_API_KEY",
        "local": "LOCAL_AI_BASE_URL",
    }
    return bool(os.getenv(required.get(provider, ""), ""))


def _ask_gemini(question: str) -> dict:
    api_key = os.environ["GEMINI_API_KEY"]
    model = os.getenv("GEMINI_MODEL", "gemini-3.6-flash")
    response = httpx.post(
        f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
        params={"key": api_key},
        json={"contents": [{"parts": [{"text": f"{SYSTEM_PROMPT}\n\nคำถาม: {question}"}]}]},
        timeout=30,
    )
    response.raise_for_status()
    answer = response.json()["candidates"][0]["content"]["parts"][0]["text"].strip()
    return {"answer": answer, "provider": "gemini", "model": model}


def _ask_local(question: str) -> dict:
    base_url = os.environ["LOCAL_AI_BASE_URL"].rstrip("/")
    model = os.getenv("LOCAL_AI_MODEL", "gemma-4-31b-it")
    response = httpx.post(
        f"{base_url}/chat/completions",
        headers={"Authorization": f"Bearer {os.getenv('LOCAL_AI_API_KEY', 'ollama')}"},
        json={
            "model": model,
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": question},
            ],
            "stream": False,
        },
        timeout=45,
    )
    response.raise_for_status()
    answer = response.json()["choices"][0]["message"]["content"].strip()
    return {"answer": answer, "provider": "local", "model": model}


def _ask_anthropic(question: str) -> dict:
    from anthropic import Anthropic

    model = os.getenv("ANTHROPIC_MODEL", "claude-sonnet-4-6")
    response = Anthropic(api_key=os.environ["ANTHROPIC_API_KEY"]).messages.create(
        model=model,
        max_tokens=1200,
        system=SYSTEM_PROMPT,
        messages=[{"role": "user", "content": question}],
    )
    answer = "".join(block.text for block in response.content if block.type == "text")
    return {"answer": answer, "provider": "anthropic", "model": model}


def ask(question: str, conversation_id: str | None = None) -> dict:
    del conversation_id  # เตรียม interface ไว้สำหรับเพิ่ม memory ในระยะถัดไป
    if not question:
        raise ValueError("คำถามต้องไม่ว่าง")
    provider = os.getenv("AI_PROVIDER", "gemini").lower()
    handlers = {"gemini": _ask_gemini, "local": _ask_local, "anthropic": _ask_anthropic}
    if provider not in handlers:
        raise ValueError("AI_PROVIDER ต้องเป็น gemini, local หรือ anthropic")
    return handlers[provider](question)

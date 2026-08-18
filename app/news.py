"""
ค้นข่าวด้วย Google News RSS (ฟรี ไม่ต้องใช้ API key)
แล้วเลือกวิธีสรุปได้ 4 แบบ ค่าเริ่มต้นมาจากตัวแปร SUMMARY_PROVIDER ใน .env
แต่สลับได้ทันทีในแชทด้วยคำสั่ง "โหมด <ชื่อโหมด>" (เก็บ override ไว้ใน storage.json ทับ env):

  none      -> จัดรูปแบบด้วย Python ธรรมดา ฟรี 100% ไม่ต้องมี API key (ค่าเริ่มต้น)
  local     -> ใช้ AI ที่รันอยู่บนเครื่องคุณเอง (Ollama/LM Studio ฯลฯ) ผ่าน tunnel
  gemini    -> ใช้ Google Gemini API (มี free tier จริง ไม่ต้องผูกบัตรเครดิต)
  anthropic -> ใช้ Claude API (คุณภาพดีสุด แต่ต้องมีเครดิตในบัญชี Anthropic)
"""
import os
import logging
import urllib.parse
import feedparser
import httpx

from app import storage

_anthropic_client = None
logger = logging.getLogger(__name__)


def fetch_headlines(query: str | None = None, limit: int = 5) -> list[dict]:
    """
    ดึงหัวข้อข่าวจาก Google News RSS
    query=None -> ข่าวเด่นทั่วไป (ประเทศไทย)
    query="คำค้น" -> ข่าวตามคำค้นนั้น
    """
    if query:
        q = urllib.parse.quote(query)
        url = f"https://news.google.com/rss/search?q={q}&hl=th&gl=TH&ceid=TH:th"
    else:
        url = "https://news.google.com/rss?hl=th&gl=TH&ceid=TH:th"

    feed = feedparser.parse(url)
    items = []
    for entry in feed.entries[:limit]:
        items.append({
            "title": entry.get("title", ""),
            "link": entry.get("link", ""),
            "published": entry.get("published", ""),
            "source": entry.get("source", {}).get("title", "") if hasattr(entry, "source") else "",
        })
    return items


def _format_plain(topic_label: str, headlines: list[dict]) -> str:
    """โหมดฟรี 100% — จัดรูปแบบข่าวด้วย Python ธรรมดา ไม่พึ่ง AI เลย"""
    lines = [f"🗞️ {topic_label}"]
    for h in headlines:
        source = f" ({h['source']})" if h["source"] else ""
        lines.append(f"• {h['title']}{source}\n  {h['link']}")
    return "\n".join(lines)


def format_plain(topic_label: str, headlines: list[dict]) -> str:
    """Public interface สำหรับ News Service; ไม่เรียก AI"""
    if not headlines:
        return f"ไม่พบข่าวล่าสุดเกี่ยวกับ \"{topic_label}\" ครับ"
    return _format_plain(topic_label, headlines)


def _summarize_with_local(topic_label: str, headlines: list[dict]) -> str:
    """
    โหมด local — เรียก AI ที่รันบนเครื่องของคุณเอง (เช่น Ollama, LM Studio)
    ผ่าน API แบบ OpenAI-compatible (endpoint /chat/completions)
    ต้องเปิด tunnel ให้เครื่องนั้นเข้าถึงได้จากอินเทอร์เน็ต แล้วตั้ง LOCAL_AI_BASE_URL
    ให้ชี้ไปที่ tunnel URL นั้น (ดูวิธีตั้งค่าใน README)
    """
    base_url = os.environ["LOCAL_AI_BASE_URL"].rstrip("/")
    model = os.getenv("LOCAL_AI_MODEL", "gemma-4-31b-it")
    api_key = os.getenv("LOCAL_AI_API_KEY", "ollama")  # Ollama ไม่เช็คค่านี้จริงจัง ใส่อะไรก็ได้

    raw = "\n".join(f"- {h['title']} ({h['source']}) {h['link']}" for h in headlines)
    prompt = (
        f"นี่คือหัวข้อข่าวดิบเกี่ยวกับ \"{topic_label}\":\n{raw}\n\n"
        "ช่วยเรียบเรียงเป็นข้อความภาษาไทยสั้น กระชับ สำหรับส่งในแชท LINE "
        "โดยสรุปแต่ละข่าวเป็น 1 บรรทัด ใส่ emoji หัวข้อนำหน้าเล็กน้อยให้ดูง่าย "
        "และใส่ลิงก์ต่อท้ายแต่ละข่าว ห้ามเกิน 5 ข่าว ห้ามมีคำนำ/คำลงท้ายเยิ่นเย้อ"
    )
    resp = httpx.post(
        f"{base_url}/chat/completions",
        headers={"Authorization": f"Bearer {api_key}"},
        json={
            "model": model,
            "messages": [{"role": "user", "content": prompt}],
            "stream": False,
        },
        timeout=60,  # โมเดล local อาจช้ากว่า API คลาวด์ โดยเฉพาะถ้าเครื่องไม่มี GPU แรง
    )
    resp.raise_for_status()
    data = resp.json()
    return data["choices"][0]["message"]["content"].strip()


def _summarize_with_gemini(topic_label: str, headlines: list[dict]) -> str:
    """โหมด Gemini — มี free tier จริง สมัครคีย์ได้ที่ https://aistudio.google.com/apikey"""
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key or api_key == "your_gemini_api_key_here":
        raise RuntimeError("ยังไม่ได้ตั้ง GEMINI_API_KEY ที่ใช้งานได้")

    configured_model = os.getenv("GEMINI_MODEL", "gemini-2.5-flash").strip()
    # 2.5 Flash เป็น stable และเปิดใช้งานกว้างกว่า ส่วน 3.5 Flash-Lite
    # ใช้เป็นตัวสำรองในกรณีที่บัญชี/API key รองรับ
    models = list(dict.fromkeys([configured_model, "gemini-2.5-flash", "gemini-3.5-flash-lite"]))
    raw = "\n".join(f"- {h['title']} ({h['source']}) {h['link']}" for h in headlines)
    prompt = (
        f"นี่คือหัวข้อข่าวดิบเกี่ยวกับ \"{topic_label}\":\n{raw}\n\n"
        "ช่วยเรียบเรียงเป็นข้อความภาษาไทยสั้น กระชับ สำหรับส่งในแชท LINE "
        "โดยสรุปแต่ละข่าวเป็น 1 บรรทัด ใส่ emoji หัวข้อนำหน้าเล็กน้อยให้ดูง่าย "
        "และใส่ลิงก์ต่อท้ายแต่ละข่าว ห้ามเกิน 5 ข่าว ห้ามมีคำนำ/คำลงท้ายเยิ่นเย้อ"
    )
    errors = []
    for model in models:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
        try:
            resp = httpx.post(
                url,
                params={"key": api_key},
                json={"contents": [{"parts": [{"text": prompt}]}]},
                timeout=45,
            )
            if resp.is_error:
                try:
                    message = resp.json().get("error", {}).get("message", resp.text)
                except ValueError:
                    message = resp.text
                message = " ".join(message.split())[:500]
                errors.append(f"{model}: HTTP {resp.status_code} {message}")
                logger.warning("Gemini model %s failed: HTTP %s %s", model, resp.status_code, message)
                # 400/401/403/429 เป็นปัญหาคำขอ คีย์ สิทธิ์ หรือโควตา ลองโมเดลอื่นก็อาจช่วยได้
                continue
            data = resp.json()
            text = data["candidates"][0]["content"]["parts"][0]["text"].strip()
            if not text:
                raise ValueError("Gemini ส่งข้อความว่างกลับมา")
            logger.info("Gemini summary succeeded with model %s", model)
            return text
        except (httpx.HTTPError, KeyError, IndexError, ValueError) as exc:
            errors.append(f"{model}: {type(exc).__name__} {exc}")
            logger.warning("Gemini model %s failed: %s", model, exc)

    raise RuntimeError("เรียก Gemini ไม่สำเร็จทุกโมเดล: " + " | ".join(errors))


def _summarize_with_anthropic(topic_label: str, headlines: list[dict]) -> str:
    """โหมด Claude — คุณภาพดีสุด แต่ต้องมีเครดิตในบัญชี Anthropic"""
    global _anthropic_client
    if _anthropic_client is None:
        from anthropic import Anthropic
        _anthropic_client = Anthropic(api_key=os.environ["ANTHROPIC_API_KEY"])

    raw = "\n".join(f"- {h['title']} ({h['source']}) {h['link']}" for h in headlines)
    prompt = (
        f"นี่คือหัวข้อข่าวดิบเกี่ยวกับ \"{topic_label}\":\n{raw}\n\n"
        "ช่วยเรียบเรียงเป็นข้อความภาษาไทยสั้น กระชับ สำหรับส่งในแชท LINE "
        "โดยสรุปแต่ละข่าวเป็น 1 บรรทัด ใส่ emoji หัวข้อนำหน้าเล็กน้อยให้ดูง่าย "
        "และใส่ลิงก์ต่อท้ายแต่ละข่าว ห้ามเกิน 5 ข่าว ห้ามมีคำนำ/คำลงท้ายเยิ่นเย้อ"
    )
    resp = _anthropic_client.messages.create(
        model="claude-sonnet-4-6",
        max_tokens=800,
        messages=[{"role": "user", "content": prompt}],
    )
    return "".join(block.text for block in resp.content if block.type == "text")


def summarize_headlines(topic_label: str, headlines: list[dict]) -> str:
    """
    จุดเดียวที่ main.py/scheduler.py เรียกใช้ — เลือกวิธีสรุปตาม SUMMARY_PROVIDER
    ถ้าโหมดที่เลือกพังระหว่างทาง (เช่น API ล่ม/เครดิตหมด) จะ fallback มาโหมด plain
    อัตโนมัติ เพื่อให้บอทยังตอบกลับได้เสมอ ไม่เงียบใส่ผู้ใช้
    """
    if not headlines:
        return f"ไม่พบข่าวล่าสุดเกี่ยวกับ \"{topic_label}\" ครับ"

    provider = storage.get_setting("summary_provider") or os.getenv("SUMMARY_PROVIDER", "none")
    provider = provider.lower()

    try:
        if provider == "local":
            return _summarize_with_local(topic_label, headlines)
        if provider == "gemini":
            return _summarize_with_gemini(topic_label, headlines)
        if provider == "anthropic":
            return _summarize_with_anthropic(topic_label, headlines)
    except Exception as e:
        logger.exception("สรุปข่าวด้วย %s ไม่สำเร็จ (%s) — ใช้โหมด plain แทน", provider, e)

    return _format_plain(topic_label, headlines)


def get_stock_price(ticker: str) -> str:
    """
    ดึงราคาหุ้นล่าสุดด้วย yfinance (ฟรี ไม่ต้องใช้ API key)
    ticker เช่น AAPL, PTT.BK, DELTA.BK
    """
    try:
        import yfinance as yf
        t = yf.Ticker(ticker)
        info = t.fast_info
        price = info.get("last_price")
        prev_close = info.get("previous_close")
        if price is None:
            return f"ไม่พบข้อมูลราคาหุ้นของ \"{ticker}\" ครับ ลองตรวจสอบสัญลักษณ์หุ้นอีกครั้ง"
        change = price - prev_close if prev_close else 0
        pct = (change / prev_close * 100) if prev_close else 0
        arrow = "🔺" if change > 0 else ("🔻" if change < 0 else "➖")
        return f"📈 {ticker}: {price:,.2f} {arrow} {change:+.2f} ({pct:+.2f}%)"
    except Exception as e:
        return f"ดึงราคาหุ้น \"{ticker}\" ไม่สำเร็จ: {e}"

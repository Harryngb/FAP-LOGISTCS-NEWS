"""Batch translate English news to Chinese via free Google Translate API."""
import re
from typing import Optional

TRANSLATOR = None


def _get_translator():
    global TRANSLATOR
    if TRANSLATOR is None:
        try:
            from deep_translator import GoogleTranslator
            TRANSLATOR = GoogleTranslator(source="en", target="zh-CN")
        except Exception:
            TRANSLATOR = False
    return TRANSLATOR


def _split_long_text(text: str, max_len: int = 4000) -> list[str]:
    """Split text that exceeds translator's length limit."""
    if len(text) <= max_len:
        return [text]
    # Split by sentences
    sentences = re.split(r"(?<=[.!?])\s+", text)
    chunks = []
    current = ""
    for s in sentences:
        if len(current) + len(s) > max_len:
            chunks.append(current)
            current = s
        else:
            current = (current + " " + s).strip()
    if current:
        chunks.append(current)
    return chunks


def translate(text: str) -> str:
    """Translate a single text. Returns original on failure."""
    if not text or len(text.strip()) < 3:
        return text
    t = _get_translator()
    if not t:
        return text
    try:
        return t.translate(text)
    except Exception:
        return text


def translate_batch(texts: list[str]) -> list[str]:
    """Translate a list of texts in batch. Falls back to originals on failure."""
    t = _get_translator()
    if not t:
        return texts

    # Track non-empty items to translate
    valid_idx = [i for i, txt in enumerate(texts) if len(txt.strip()) > 3]

    try:
        # deep-translator supports list input → list output
        raw = t.translate([texts[i] for i in valid_idx])
        result = list(texts)
        # Some versions return a single string or list; handle both
        if isinstance(raw, list) and len(raw) == len(valid_idx):
            for i, translated in zip(valid_idx, raw):
                result[i] = translated if isinstance(translated, str) else texts[i]
        elif isinstance(raw, str):
            result[valid_idx[0]] = raw
        return result
    except Exception:
        pass

    # Fallback: translate one by one
    result = list(texts)
    for i in valid_idx:
        try:
            result[i] = t.translate(texts[i])
        except Exception:
            pass
    return result


def generate_summary(articles: list[dict]) -> str:
    """Generate a Chinese overview summary from the article list."""
    total = len(articles)
    if total == 0:
        return "今日暂无相关新闻。"

    # Count company mentions
    company_count: dict[str, int] = {}
    for a in articles:
        for c in a.get("matched_companies", []):
            company_count[c] = company_count.get(c, 0) + 1

    top_companies = sorted(company_count.items(), key=lambda x: -x[1])[:8]
    company_names = [c for c, _ in top_companies]

    # Detect hot topics from titles
    topic_kw = [
        ("仓储自动化", "warehouse|WMS|automation|robotics"),
        ("运输管理", "transportation|TMS|route|fleet|carrier"),
        ("供应链可视化", "visibility|tracking|real.time|iot|sensor"),
        ("货运匹配", "freight|load|matching|broker|spot"),
        ("人工智能", "AI|machine learning|intelligence|predictive"),
        ("最后一公里", "last.mile|delivery|parcel|courier"),
        ("可持续物流", "sustainable|green|emission|carbon|eco"),
        ("跨境贸易", "trade|customs|border|global"),
    ]
    topics = []
    for name, pattern in topic_kw:
        if any(re.search(pattern, f"{a['title']} {a['summary']}", re.I) for a in articles[:20]):
            topics.append(name)

    parts = [f"📊 今日共监测到 <strong>{total}</strong> 条新闻。"]
    if company_names:
        parts.append(f"最受关注的公司：{'、'.join(company_names[:5])}。")
    if topics:
        parts.append(f"热点领域：{'、'.join(topics)}。")
    parts.append("以下是按时间倒序排列的详细资讯。")

    return "".join(parts)

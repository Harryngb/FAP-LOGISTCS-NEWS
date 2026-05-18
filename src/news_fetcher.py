"""Fetch logistics/3PL news from NewsAPI and GDELT."""
import hashlib
import json
import re
import urllib.request
import urllib.parse
from datetime import datetime, timezone, timedelta
from typing import Optional

from companies import COMPANIES, COMPANY_SHORT_NAMES

CST = timezone(timedelta(hours=8))

SEARCH_QUERIES = [
    "logistics technology OR supply chain technology",
    "3PL OR third party logistics software",
    "warehouse management system OR WMS logistics",
    "transportation management OR TMS logistics",
    "freight technology OR freight tech",
    "supply chain management OR SCM digital",
    "logistics automation AI",
    "global trade logistics supply chain",
    "last mile delivery logistics technology",
    "inventory management supply chain",
]

CORE_COMPANIES = [
    "Blue Yonder",
    "Manhattan Associates",
    "Descartes Systems Group",
    "FourKites",
    "Trimble",
    "Uber Freight",
    "Epicor",
    "Infor",
    "o9 Solutions",
]

BASE_SEARCHES = [
    "logistics technology",
    "supply chain innovation",
    "freight digitalization",
]


def _company_names_for_search() -> list[str]:
    names = set(COMPANIES)
    for short in COMPANY_SHORT_NAMES.values():
        names.add(short)
    return [n for n in names if len(n) > 3]


def _matches_company(text: str, company_name: str) -> bool:
    """Check if text mentions a company."""
    pattern = re.escape(company_name)
    if len(company_name) <= 5:
        pattern = r"\b" + pattern + r"\b"
    return bool(re.search(pattern, text, re.IGNORECASE))


def _deduplicate(articles: list[dict]) -> list[dict]:
    seen = set()
    result = []
    for a in articles:
        url = a.get("url", "") or a.get("link", "")
        key = hashlib.md5(url.encode()).hexdigest() if url else hashlib.md5(a["title"].encode()).hexdigest()
        if key not in seen:
            seen.add(key)
            result.append(a)
    return result


def _parse_date(date_str: str) -> Optional[datetime]:
    if not date_str:
        return None
    from dateutil import parser as dateparser
    try:
        return dateparser.parse(date_str)
    except Exception:
        return None


def fetch_from_newsapi(api_key: str, max_articles: int = 100) -> list[dict]:
    """
    Fetch news from NewsAPI (newsapi.org).
    Requires a free API key from https://newsapi.org/register.
    """
    company_names = _company_names_for_search()
    all_articles = []

    # Search queries in batches
    queries = SEARCH_QUERIES + [f'"{c}"' for c in CORE_COMPANIES]

    for query in queries:
        encoded_query = urllib.parse.quote(query)
        url = (
            f"https://newsapi.org/v2/everything"
            f"?q={encoded_query}"
            f"&language=en"
            f"&sortBy=publishedAt"
            f"&pageSize=100"
            f"&apiKey={api_key}"
        )

        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=15) as resp:
                data = json.loads(resp.read().decode())
        except Exception as e:
            print(f"  NewsAPI query '{query[:30]}...' failed: {e}")
            continue

        if data.get("status") != "ok":
            print(f"  NewsAPI error for '{query[:30]}...': {data.get('message', 'unknown')}")
            continue

        for article in data.get("articles", []):
            title = (article.get("title") or "").strip()
            description = (article.get("description") or "").strip()
            url = (article.get("url") or "").strip()
            pub_date = _parse_date(article.get("publishedAt") or "")
            source_name = ""
            if isinstance(article.get("source"), dict):
                source_name = (article["source"].get("name") or "")

            if not title or not url:
                continue

            # Match companies
            text = f"{title} {description}"
            matched = [c for c in company_names if _matches_company(text, c)]

            all_articles.append({
                "title": title,
                "link": url,
                "summary": description[:400] if description else "",
                "source": source_name,
                "date": pub_date or datetime.now(tz=timezone.utc),
                "matched_companies": matched,
                "company_count": len(matched),
            })

    return _deduplicate(all_articles)


def _fetch_gdelt(query: str) -> list[dict]:
    """Fetch from GDELT Project (completely free, no key needed)."""
    url = (
        "http://api.gdeltproject.org/api/v2/doc/doc"
        f"?query={urllib.parse.quote(query)}"
        f"&mode=artlist"
        f"&format=json"
        f"&maxrecords=50"
        f"&sort=datedesc"
    )
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=15) as resp:
            data = json.loads(resp.read().decode())
    except Exception:
        return []

    articles = []
    for article in data.get("articles", []):
        articles.append({
            "title": (article.get("title") or "").strip(),
            "link": (article.get("url") or "").strip(),
            "summary": (article.get("summary") or "").strip()[:400],
            "source": (article.get("domain") or ""),
            "date": _parse_date(article.get("seendate", "")[:14]) if article.get("seendate") else None,
            "matched_companies": [],
            "company_count": 0,
        })
    return articles


def fetch_from_gdelt(max_articles: int = 100) -> list[dict]:
    """Fetch from GDELT Project."""
    company_names = _company_names_for_search()
    all_articles = []

    for query in BASE_SEARCHES:
        articles = _fetch_gdelt(query)
        all_articles.extend(articles)

    all_articles = _deduplicate(all_articles)

    # Match companies
    for article in all_articles:
        text = f"{article['title']} {article['summary']}"
        matched = [c for c in company_names if _matches_company(text, c)]
        article["matched_companies"] = matched
        article["company_count"] = len(matched)

    return all_articles


def fetch_news(
    newsapi_key: Optional[str] = None,
    max_articles: int = 50,
) -> list[dict]:
    """
    Fetch logistics news from multiple sources.
    Primary: NewsAPI (if api_key provided)
    Fallback: GDELT Project (free, no key needed)
    """
    all_articles = []

    if newsapi_key:
        print("  Fetching from NewsAPI...")
        articles = fetch_from_newsapi(newsapi_key)
        all_articles.extend(articles)
        print(f"  NewsAPI returned {len(articles)} raw articles")
    else:
        print("  No NewsAPI key. Using GDELT (coverage may be limited).")

    # Always try GDELT for additional coverage
    print("  Fetching from GDELT...")
    gdelt_articles = fetch_from_gdelt()
    print(f"  GDELT returned {len(gdelt_articles)} raw articles")

    # Merge GDELT results, avoiding duplicates with NewsAPI results
    existing_urls = {a["link"] for a in all_articles}
    for a in gdelt_articles:
        if a["link"] not in existing_urls:
            all_articles.append(a)

    # Filter relevance
    relevant = [a for a in all_articles if a["company_count"] > 0]

    # If not enough, include articles with general logistics terms
    if len(relevant) < 20:
        general_terms = re.compile(
            r"\blogistics\b|\bsupply.chain\b|\b3PL\b|\bfreight\b|\bwarehouse\b|\btransportation\b|\bWMS\b|\bTMS\b",
            re.IGNORECASE,
        )
        extras = [
            a for a in all_articles
            if a["company_count"] == 0
            and general_terms.search(f"{a['title']} {a['summary']}")
        ]
        relevant.extend(extras[:30])

    # Sort by date, newest first
    relevant.sort(key=lambda a: a.get("date") or datetime.min.replace(tzinfo=timezone.utc), reverse=True)

    print(f"  Relevant articles after filtering: {len(relevant)}")
    articles = relevant[:max_articles]

    # Translate titles and summaries to Chinese
    print("  Translating to Chinese...")
    _translate_articles(articles)
    print("  Translation complete.")

    # Generate Chinese summary
    from translator import generate_summary
    summary_text = generate_summary(articles)

    return {
        "summary": summary_text,
        "articles": articles,
    }


def _translate_articles(articles: list[dict]) -> None:
    """Translate article titles and summaries in-place."""
    from translator import translate_batch

    titles = [a["title"] for a in articles]
    summaries = [a["summary"] for a in articles]

    try:
        translated_titles = translate_batch(titles)
        translated_summaries = translate_batch(summaries)
    except Exception:
        return  # keep original

    for i, a in enumerate(articles):
        if i < len(translated_titles) and translated_titles[i]:
            a["title"] = translated_titles[i]
        if i < len(translated_summaries) and translated_summaries[i]:
            a["summary"] = translated_summaries[i]


def format_article(article: dict) -> dict:
    pub_date = article.get("date")
    if isinstance(pub_date, datetime):
        pub_date_cst = pub_date.astimezone(CST)
        date_str = pub_date_cst.strftime("%Y-%m-%d %H:%M")
    else:
        date_str = str(pub_date or "未知")

    return {
        "title": article["title"],
        "link": article["link"],
        "summary": article["summary"][:300],
        "source": article.get("source", ""),
        "date": date_str,
        "companies": article.get("matched_companies", [])[:5],
    }

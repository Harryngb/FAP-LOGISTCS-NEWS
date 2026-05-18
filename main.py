#!/usr/bin/env python3
"""
Logistics Technology News Aggregator
Daily digest of news about Top 100 Logistics IT Providers.
"""
import argparse
import os
import sys
from datetime import datetime, timezone, timedelta

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "src"))

from news_fetcher import fetch_news, format_article
from email_sender import send_email

CST = timezone(timedelta(hours=8))

DEFAULT_SENDER = os.environ.get("EMAIL_SENDER", "shenfu0124@163.com")
DEFAULT_PASSWORD = os.environ.get("EMAIL_PASSWORD", "")
DEFAULT_RECIPIENTS = os.environ.get("EMAIL_RECIPIENTS", "shenfu0124@163.com,hashen@nvisionglobal.com")
DEFAULT_MAX_ARTICLES = int(os.environ.get("MAX_ARTICLES", "50"))
DEFAULT_NEWSAPI_KEY = os.environ.get("NEWSAPI_KEY", "")


def main():
    parser = argparse.ArgumentParser(description="Logistics Tech News Aggregator")
    parser.add_argument("--sender", default=DEFAULT_SENDER, help="Sender email address")
    parser.add_argument("--password", default=DEFAULT_PASSWORD, help="SMTP password/authorization code")
    parser.add_argument(
        "--recipients", default=DEFAULT_RECIPIENTS,
        help="Comma-separated recipient email addresses",
    )
    parser.add_argument("--max-articles", type=int, default=DEFAULT_MAX_ARTICLES, help="Max articles per digest")
    parser.add_argument("--newsapi-key", default=DEFAULT_NEWSAPI_KEY, help="NewsAPI API key (newsapi.org)")
    parser.add_argument("--dry-run", action="store_true", help="Print digest without sending email")
    args = parser.parse_args()

    if not args.newsapi_key:
        print("NOTE: No NEWSAPI_KEY set. Coverage will be limited (GDELT fallback only).")
        print("      Get a free key at https://newsapi.org/register")

    if not args.password and not args.dry_run:
        print("ERROR: EMAIL_PASSWORD not set. Use --password or set EMAIL_PASSWORD env var.")
        sys.exit(1)

    recipients = [r.strip() for r in args.recipients.split(",") if r.strip()]
    today = datetime.now(tz=CST).strftime("%Y-%m-%d")

    print(f"[{today}] Fetching logistics tech news...")
    result = fetch_news(
        newsapi_key=args.newsapi_key or None,
        max_articles=args.max_articles,
    )

    summary = result["summary"]
    articles = result["articles"]

    if not articles:
        print("No articles found. Skipping email.")
        return

    formatted = [format_article(a) for a in articles]

    if args.dry_run:
        print(f"\n{'=' * 60}")
        print(f"DRY RUN - Would send digest with {len(formatted)} articles")
        print(f"To: {', '.join(recipients)}")
        print(f"{'=' * 60}")
        print(f"\n【今日概览】\n{summary}\n")
        for i, a in enumerate(formatted[:10], 1):
            print(f"\n{i}. [{a['date']}] {a['title']}")
            print(f"   Source: {a['source']} | Companies: {', '.join(a['companies'][:3])}")
        if len(formatted) > 10:
            print(f"\n... and {len(formatted) - 10} more articles")
        return

    success = send_email(
        sender=args.sender,
        password=args.password,
        recipients=recipients,
        articles=formatted,
        summary=summary,
    )

    if success:
        print(f"Email sent successfully to {', '.join(recipients)}")
    else:
        print("Failed to send email.")
        sys.exit(1)


if __name__ == "__main__":
    main()

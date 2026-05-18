"""Build and send HTML email digest via SMTP (Gmail / 163 / other)."""
import os
import smtplib
from datetime import datetime, timezone, timedelta
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from typing import Optional

CST = timezone(timedelta(hours=8))

SMTP_HOST = os.environ.get("SMTP_HOST") or "smtp.gmail.com"
SMTP_PORT = int(os.environ.get("SMTP_PORT") or "587")


def _build_html_body(articles: list[dict], summary: str = "") -> str:
    """Generate the HTML email body in Chinese."""
    today = datetime.now(tz=CST).strftime("%Y年%m月%d日")
    total = len(articles)
    summary_html = summary or f"今日共监测到 <strong>{total}</strong> 条与全球领先物流IT供应商相关的新闻。"

    items_html = ""
    for i, a in enumerate(articles, 1):
        companies = a.get("companies", [])
        tags = " ".join(
            f'<span style="display:inline-block;background:#e8f4fd;color:#1a73e8;'
            f'font-size:12px;padding:2px 8px;border-radius:10px;margin:2px 4px 2px 0;">'
            f'{c}</span>'
            for c in companies[:3]
        )

        items_html += f"""
        <tr>
            <td style="padding:16px 0;border-bottom:1px solid #eee;">
                <div style="font-size:10px;color:#999;margin-bottom:4px;">
                    {a["date"]} &nbsp;|&nbsp; {a.get("source", "未知来源")}
                </div>
                <div style="font-size:15px;font-weight:600;margin-bottom:6px;">
                    <a href="{a['link']}" style="color:#1a0dab;text-decoration:none;"
                       target="_blank">{a['title']}</a>
                </div>
                <div style="font-size:13px;color:#555;line-height:1.5;margin-bottom:6px;">
                    {a["summary"][:250]}
                </div>
                <div style="margin-top:4px;">{tags}</div>
            </td>
        </tr>"""

    html = f"""<!DOCTYPE html>
<html>
<head><meta charset="utf-8"></head>
<body style="margin:0;padding:0;background:#f5f5f5;font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,Helvetica,Arial,sans-serif;">
<table width="100%" cellpadding="0" cellspacing="0" style="background:#f5f5f5;">
<tr><td align="center" style="padding:20px 10px;">
<table width="640" cellpadding="0" cellspacing="0" style="background:#fff;border-radius:8px;overflow:hidden;box-shadow:0 1px 3px rgba(0,0,0,.08);">
    <!-- Header -->
    <tr>
        <td style="background:linear-gradient(135deg,#1a73e8,#0d47a1);padding:30px 32px;">
            <div style="font-size:22px;font-weight:700;color:#fff;margin-bottom:4px;">
                📦 物流科技早报
            </div>
            <div style="font-size:13px;color:rgba(255,255,255,.85);">
                {today} · 共 {total} 条新闻 · Top 100 物流IT供应商动态
            </div>
        </td>
    </tr>
    <!-- Summary -->
    <tr>
        <td style="padding:16px 24px;background:#f8faff;border-bottom:1px solid #e8eaf6;">
            <div style="font-size:13px;color:#444;line-height:1.6;">
                {summary_html}
            </div>
        </td>
    </tr>
    <!-- News Items -->
    <tr><td style="padding:0 24px;">
        <table width="100%" cellpadding="0" cellspacing="0">
            {items_html}
        </table>
    </td></tr>
    <!-- Footer -->
    <tr>
        <td style="padding:20px 24px;background:#fafafa;border-top:1px solid #eee;">
            <div style="font-size:11px;color:#999;text-align:center;line-height:1.6;">
                本邮件由新闻聚合机器人自动生成 · 每天早上8:00发送<br>
                数据来源：NewsAPI / GDELT · 涵盖 Inbound Logistics Top 100 物流IT供应商<br>
                如需退订，请联系管理员
            </div>
        </td>
    </tr>
</table>
</td></tr></table>
</body>
</html>"""
    return html


def _build_text_body(articles: list[dict], summary: str = "") -> str:
    """Plain text fallback."""
    today = datetime.now(tz=CST).strftime("%Y-%m-%d")
    lines = [f"物流科技早报 - {today}", f"共 {len(articles)} 条新闻", "=" * 40]
    if summary:
        lines.insert(1, f"\n【今日概览】\n{summary}\n")
    for a in articles:
        lines.append(f"\n[{a['date']}] {a['title']}")
        lines.append(f"来源: {a.get('source', '未知')}")
        lines.append(f"链接: {a['link']}")
        if a.get("companies"):
            lines.append(f"相关公司: {', '.join(a['companies'][:3])}")
        lines.append("-" * 40)
    return "\n".join(lines)


def send_email(
    sender: str,
    password: str,
    recipients: list[str],
    articles: list[dict],
    summary: str = "",
    smtp_host: str = SMTP_HOST,
    smtp_port: int = SMTP_PORT,
) -> bool:
    """Send the news digest email via SMTP.

    Gmail (port 587, STARTTLS): use App Password (enable 2FA → google App Passwords).
    163.com (port 465, SSL): use SMTP authorization code.
    Other: set SMTP_HOST / SMTP_PORT env vars.
    """
    today = datetime.now(tz=CST).strftime("%Y-%m-%d")

    msg = MIMEMultipart("alternative")
    msg["Subject"] = f"📦 物流科技早报 {today} - {len(articles)}条行业动态"
    msg["From"] = sender
    msg["To"] = ", ".join(recipients)

    msg.attach(MIMEText(_build_text_body(articles, summary), "plain", "utf-8"))
    msg.attach(MIMEText(_build_html_body(articles, summary), "html", "utf-8"))

    try:
        if smtp_port == 465:
            # Direct SSL (e.g. 163.com)
            with smtplib.SMTP_SSL(smtp_host, smtp_port) as server:
                server.login(sender, password)
                server.sendmail(sender, recipients, msg.as_string())
        else:
            # STARTTLS (e.g. Gmail port 587)
            with smtplib.SMTP(smtp_host, smtp_port) as server:
                server.starttls()
                server.login(sender, password)
                server.sendmail(sender, recipients, msg.as_string())
        return True
    except smtplib.SMTPAuthenticationError:
        print("ERROR: SMTP authentication failed.")
        print("  Gmail → use an App Password (not your regular password)")
        print("  163   → use the SMTP authorization code (not login password)")
        return False
    except smtplib.SMTPException as e:
        print(f"ERROR: SMTP error: {e}")
        return False

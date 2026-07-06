"""Transactional email sending with HTML templates.

In production, `send_email` is enqueued via Celery; the actual SMTP dispatch runs
in the worker. In tests/local it sends synchronously to Mailhog.
"""

from __future__ import annotations

import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText

from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger("email")

_BASE_STYLE = (
    "font-family:-apple-system,Segoe UI,Roboto,Helvetica,Arial,sans-serif;"
    "background:#f8fafc;padding:32px;color:#0f172a;"
)
_CARD = (
    "max-width:480px;margin:0 auto;background:#ffffff;border-radius:16px;"
    "padding:40px;box-shadow:0 4px 24px rgba(15,23,42,.08);"
)
_BTN = (
    "display:inline-block;background:#6366f1;color:#ffffff;text-decoration:none;"
    "padding:12px 24px;border-radius:10px;font-weight:600;margin:16px 0;"
)


def render_action_email(*, heading: str, body: str, action_label: str, action_url: str) -> str:
    return f"""
    <div style="{_BASE_STYLE}">
      <div style="{_CARD}">
        <div style="font-size:20px;font-weight:700;color:#6366f1;margin-bottom:24px;">
          Aurora CRM
        </div>
        <h1 style="font-size:22px;margin:0 0 12px;">{heading}</h1>
        <p style="font-size:15px;line-height:1.6;color:#475569;">{body}</p>
        <a href="{action_url}" style="{_BTN}">{action_label}</a>
        <p style="font-size:13px;color:#94a3b8;margin-top:24px;">
          If the button doesn't work, copy this link:<br/>
          <a href="{action_url}" style="color:#6366f1;">{action_url}</a>
        </p>
      </div>
    </div>
    """


def send_email(*, to: str, subject: str, html: str) -> bool:
    """Synchronously deliver an email over SMTP. Returns success flag."""
    message = MIMEMultipart("alternative")
    message["Subject"] = subject
    message["From"] = f"{settings.EMAILS_FROM_NAME} <{settings.EMAILS_FROM_EMAIL}>"
    message["To"] = to
    message.attach(MIMEText(html, "html"))

    try:
        with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT, timeout=10) as server:
            if settings.SMTP_TLS:
                server.starttls()
            if settings.SMTP_USER and settings.SMTP_PASSWORD:
                server.login(settings.SMTP_USER, settings.SMTP_PASSWORD)
            server.sendmail(settings.EMAILS_FROM_EMAIL, [to], message.as_string())
        logger.info("email.sent", to=to, subject=subject)
        return True
    except Exception as exc:  # pragma: no cover - network dependent
        logger.warning("email.failed", to=to, subject=subject, error=str(exc))
        return False

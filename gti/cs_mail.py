"""SMTP delivery for the portal.

If SMTP is not configured the caller must surface that fact explicitly; this
module never pretends a message was delivered.
"""
from __future__ import annotations

import smtplib
import ssl
from email.message import EmailMessage
from email.utils import formataddr
from typing import Dict

from . import cs_config


class MailNotConfigured(RuntimeError):
    pass


class MailDeliveryError(RuntimeError):
    pass


def send_email(to: str, subject: str, text: str, html: str | None = None) -> None:
    s = cs_config.settings()
    if not cs_config.smtp_configured(s):
        raise MailNotConfigured("SMTP 邮件服务尚未配置")
    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = formataddr(("GEI Customer Service", s["smtp_from"]))
    msg["To"] = to
    msg.set_content(text)
    if html:
        msg.add_alternative(html, subtype="html")

    try:
        if s["smtp_ssl"]:
            context = ssl.create_default_context()
            with smtplib.SMTP_SSL(s["smtp_host"], int(s["smtp_port"]), timeout=15, context=context) as smtp:
                if s["smtp_user"]:
                    smtp.login(s["smtp_user"], s["smtp_password"])
                smtp.send_message(msg)
        else:
            with smtplib.SMTP(s["smtp_host"], int(s["smtp_port"]), timeout=15) as smtp:
                smtp.ehlo()
                if s["smtp_tls"]:
                    smtp.starttls(context=ssl.create_default_context())
                    smtp.ehlo()
                if s["smtp_user"]:
                    smtp.login(s["smtp_user"], s["smtp_password"])
                smtp.send_message(msg)
    except (OSError, smtplib.SMTPException) as exc:  # noqa: PERF203
        raise MailDeliveryError(f"邮件发送失败: {exc.__class__.__name__}") from exc


def verification_link(token: str) -> str:
    s = cs_config.settings()
    return f"{s['public_base_url']}/portal/#/verify?token={token}"


def send_verification(email: str, token: str, contact_name: str = "") -> None:
    link = verification_link(token)
    name = contact_name or email
    text = (
        f"您好 {name}，\n\n"
        "感谢注册 GEI 客户服务。请打开下面的链接完成邮箱验证（24 小时内有效）：\n"
        f"{link}\n\n"
        "如果这不是您本人的操作，请忽略本邮件。\n\n"
        "GEI — Global Enterprise Intelligence"
    )
    html = (
        f"<p>您好 {name}，</p>"
        "<p>感谢注册 GEI 客户服务。请点击下面的链接完成邮箱验证（24 小时内有效）：</p>"
        f'<p><a href="{link}">{link}</a></p>'
        "<p>如果这不是您本人的操作，请忽略本邮件。</p>"
        "<p>GEI — Global Enterprise Intelligence</p>"
    )
    send_email(email, "GEI 客户服务 · 请验证您的邮箱", text, html)


def config_summary() -> Dict[str, str]:
    s = cs_config.settings()
    if not cs_config.smtp_configured(s):
        return {"status": "not_configured", "detail": "CS_SMTP_HOST / CS_SMTP_FROM 未配置"}
    return {
        "status": "configured",
        "host": s["smtp_host"],
        "port": str(s["smtp_port"]),
        "from": s["smtp_from"],
        "tls": "starttls" if s["smtp_tls"] else ("ssl" if s["smtp_ssl"] else "plain"),
    }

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

    mode = s["smtp_mode"]
    if s["production"] and mode == "none":
        raise MailDeliveryError("生产环境禁止使用明文 SMTP")
    try:
        if mode == "ssl":
            context = ssl.create_default_context()
            with smtplib.SMTP_SSL(s["smtp_host"], int(s["smtp_port"]), timeout=15, context=context) as smtp:
                if s["smtp_user"]:
                    smtp.login(s["smtp_user"], s["smtp_password"])
                smtp.send_message(msg)
        elif mode == "starttls":
            with smtplib.SMTP(s["smtp_host"], int(s["smtp_port"]), timeout=15) as smtp:
                smtp.ehlo()
                smtp.starttls(context=ssl.create_default_context())
                # A server that does not speak TLS raises SMTPNotSupportedError above;
                # we never fall back to cleartext.
                smtp.ehlo()
                if s["smtp_user"]:
                    smtp.login(s["smtp_user"], s["smtp_password"])
                smtp.send_message(msg)
        else:
            with smtplib.SMTP(s["smtp_host"], int(s["smtp_port"]), timeout=15) as smtp:
                if s["smtp_user"]:
                    smtp.login(s["smtp_user"], s["smtp_password"])
                smtp.send_message(msg)
    except (OSError, smtplib.SMTPException) as exc:  # noqa: PERF203
        raise MailDeliveryError(f"邮件发送失败: {exc.__class__.__name__}") from exc


def verification_link(token: str) -> str:
    s = cs_config.settings()
    return f"{s['public_base_url']}/portal/#/verify?token={token}"


def send_verification(email: str, token: str, contact_name: str = "") -> None:
    """Send one email that is readable in zh / en / vi.

    The portal does not yet store a preferred language, so a single message
    carries all three sections rather than guessing.
    """
    link = verification_link(token)
    name = contact_name or email
    text = (
        f"{name} 您好，\n\n"
        "感谢注册 GEI 客户服务。请打开下面的链接完成邮箱验证（24 小时内有效）：\n"
        f"{link}\n\n"
        "Hello " + name + ",\n\n"
        "Thank you for registering with GEI Customer Service. Open the link below to verify your email "
        "(valid for 24 hours):\n"
        f"{link}\n\n"
        "Xin chào " + name + ",\n\n"
        "Cảm ơn bạn đã đăng ký Dịch vụ Khách hàng GEI. Mở liên kết dưới đây để xác minh email "
        "(có hiệu lực 24 giờ):\n"
        f"{link}\n\n"
        "如果这不是您本人的操作，请忽略本邮件。 / If this was not you, ignore this email. / "
        "Nếu không phải bạn, hãy bỏ qua email này.\n\n"
        "GEI — Global Enterprise Intelligence"
    )
    subject = "GEI 邮箱验证 / Verify your email / Xác minh email"
    html = (
        '<div style="font-family:system-ui,-apple-system,Segoe UI,Roboto,sans-serif;color:#16324a">'
        f"<p>{name} 您好，</p>"
        "<p>感谢注册 GEI 客户服务。请点击下面的链接完成邮箱验证（24 小时内有效）：</p>"
        f'<p><a href="{link}">{link}</a></p>'
        "<hr style=\"border:none;border-top:1px solid #e3e8ee;margin:18px 0\">"
        f"<p>Hello {name},</p>"
        "<p>Thank you for registering with GEI Customer Service. Verify your email within 24 hours:</p>"
        f'<p><a href="{link}">{link}</a></p>'
        "<hr style=\"border:none;border-top:1px solid #e3e8ee;margin:18px 0\">"
        f"<p>Xin chào {name},</p>"
        "<p>Cảm ơn bạn đã đăng ký Dịch vụ Khách hàng GEI. Xác minh email trong 24 giờ:</p>"
        f'<p><a href="{link}">{link}</a></p>'
        "<p style=\"color:#7b8b9a;font-size:12px\">如果这不是您本人的操作，请忽略本邮件。 / "
        "If this was not you, ignore this email. / Nếu không phải bạn, hãy bỏ qua email này.</p>"
        "</div>"
    )
    send_email(email, subject, text, html)

def config_summary() -> dict:
    """Non-secret description of the mail transport, for the portal config endpoint."""
    s = cs_config.settings()
    if not s.get("smtp_host") or not s.get("smtp_from"):
        return {"status": "not_configured", "mode": "none"}
    return {"status": "configured", "mode": s.get("smtp_mode") or "starttls"}

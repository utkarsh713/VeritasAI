"""Password-reset e-mail delivery (SMTP).  Never logs the password or the token."""
from __future__ import annotations

import logging
import smtplib
import ssl
from email.message import EmailMessage

from config.settings import Settings

log = logging.getLogger(__name__)


def send_reset_email(s: Settings, to_email: str, full_name: str, link: str, minutes: int) -> bool:
    msg = EmailMessage()
    msg["Subject"] = "Reset your VeritasAI password"
    msg["From"] = s.smtp_from
    msg["To"] = to_email
    msg.set_content(
        f"Hello {full_name},\n\nWe received a request to reset your VeritasAI password.\n\n"
        f"Open this link within {minutes} minutes (it can be used only once):\n{link}\n\n"
        "If you did not request this, you can ignore this email — your password will not change.\n")
    try:
        ctx = ssl.create_default_context()
        if s.smtp_ssl:
            with smtplib.SMTP_SSL(s.smtp_host, s.smtp_port, timeout=10, context=ctx) as smtp:
                if s.smtp_user:
                    smtp.login(s.smtp_user, s.smtp_password)
                smtp.send_message(msg)
        else:
            with smtplib.SMTP(s.smtp_host, s.smtp_port, timeout=10) as smtp:
                smtp.ehlo()
                smtp.starttls(context=ctx)
                smtp.ehlo()
                if s.smtp_user:
                    smtp.login(s.smtp_user, s.smtp_password)
                smtp.send_message(msg)
        return True
    except Exception as exc:                       # never leak SMTP credentials / stack to the UI
        log.error("Could not send reset e-mail: %s", type(exc).__name__)
        return False

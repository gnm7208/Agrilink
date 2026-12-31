"""
Email sending service for verification and password reset.

Uses SMTP when configured; otherwise logs the link (development/testing).
"""

import logging
import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText

from flask import current_app

logger = logging.getLogger(__name__)


def email_is_configured() -> bool:
    return bool(current_app.config.get("MAIL_SERVER"))


def shows_links() -> bool:
    """Development and tests have no mail server, so links are shown instead. Never when live."""
    return bool(current_app.config.get("DEBUG") or current_app.config.get("TESTING"))


def send_verification_email(user_email: str, verification_link: str) -> None:
    """Send the link that proves the address is theirs."""
    _send(
        user_email,
        "Verify your AgriLink email address",
        "Please verify your email address by clicking the link below:",
        verification_link,
        "This link expires in 24 hours. If you did not create an account, you can ignore this email.",
    )


def send_password_reset_email(user_email: str, reset_link: str) -> None:
    """Send the link that sets a new password."""
    _send(
        user_email,
        "Set a new AgriLink password",
        "Click the link below to set a new password:",
        reset_link,
        "This link works once and expires in an hour. If you did not ask for it, ignore this "
        "email. Your password has not changed.",
    )


def _send(user_email: str, subject: str, intro: str, link: str, note: str) -> None:
    """Send by SMTP. Without a mail server, log the link in development and only the fact when live."""
    config = current_app.config
    if not config.get("MAIL_SERVER"):
        logger.info(
            "Email not configured; %r for %s: %s",
            subject,
            user_email,
            link if shows_links() else "not sent",
        )
        return

    msg = MIMEMultipart("alternative")
    msg["Subject"] = subject
    msg["From"] = config.get("EMAIL_FROM", "noreply@agrilink.example.com")
    msg["To"] = user_email
    msg.attach(MIMEText(f"{intro}\n\n{link}\n\n{note}\n", "plain"))
    msg.attach(
        MIMEText(f'<p>{intro}</p>\n<p><a href="{link}">{link}</a></p>\n<p>{note}</p>', "html")
    )
    try:
        with smtplib.SMTP(
            config["MAIL_SERVER"], config.get("MAIL_PORT", 587), timeout=15
        ) as server:
            if config.get("MAIL_USE_TLS", True):
                server.starttls()
            if config.get("MAIL_USERNAME") and config.get("MAIL_PASSWORD"):
                server.login(config["MAIL_USERNAME"], config["MAIL_PASSWORD"])
            server.sendmail(msg["From"], [user_email], msg.as_string())
        logger.info("%r sent to %s", subject, user_email)
    except Exception:
        logger.exception("Could not send %r to %s", subject, user_email)
        raise

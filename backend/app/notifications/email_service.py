import os
import smtplib
from email.message import EmailMessage


def is_email_configured() -> bool:
    return bool(
        os.environ.get("SMTP_HOST", "").strip()
        and os.environ.get("SMTP_USER", "").strip()
        and os.environ.get("SMTP_PASSWORD", "").strip()
    )


def send_email_notification(to_email: str, subject: str, body: str) -> tuple[str, str]:
    """
    Sends email via configured SMTP provider.
    Never claims delivery when SMTP is unconfigured or fails.
    Returns (status, detail).
    """
    if not is_email_configured():
        return "skipped_unconfigured", "SMTP provider is not configured."

    host = os.environ["SMTP_HOST"].strip()
    port = int(os.environ.get("SMTP_PORT", "587"))
    user = os.environ["SMTP_USER"].strip()
    password = os.environ["SMTP_PASSWORD"]
    from_email = os.environ.get("SMTP_FROM_EMAIL", user).strip()
    use_tls = os.environ.get("SMTP_USE_TLS", "true").strip().lower() != "false"

    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = from_email
    msg["To"] = to_email
    msg.set_content(body)

    try:
        with smtplib.SMTP(host, port, timeout=10) as server:
            if use_tls:
                server.starttls()
            server.login(user, password)
            server.send_message(msg)
        return "sent", "Delivered via SMTP provider."
    except Exception as exc:
        return "failed", f"SMTP error: {exc}"

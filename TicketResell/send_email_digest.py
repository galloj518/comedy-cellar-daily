from __future__ import annotations

import os
import smtplib
from email.message import EmailMessage
from pathlib import Path


DIGEST_PATH = Path("outputs/latest_email_digest.txt")


def require_env(name: str) -> str:
    value = os.getenv(name)
    if not value:
        raise RuntimeError(f"Missing required environment variable: {name}")
    return value


def build_subject(body: str) -> str:
    first_action_line = next((line for line in body.splitlines() if line.startswith("- VERIFIED:")), "")
    if first_action_line:
        return f"TicketResell Daily Intelligence | {first_action_line[11:80]}"
    return "TicketResell Daily Intelligence"


def main() -> int:
    smtp_host = os.getenv("SMTP_HOST", "smtp.gmail.com")
    smtp_port = int(os.getenv("SMTP_PORT", "465"))
    smtp_username = require_env("SMTP_USERNAME")
    smtp_password = require_env("SMTP_PASSWORD")
    email_to = require_env("EMAIL_TO")
    email_from = os.getenv("EMAIL_FROM", smtp_username)

    if not DIGEST_PATH.exists():
        raise RuntimeError(f"Digest file not found: {DIGEST_PATH}")

    body = DIGEST_PATH.read_text(encoding="utf-8")
    subject = build_subject(body)

    message = EmailMessage()
    message["From"] = email_from
    message["To"] = email_to
    message["Subject"] = subject
    message.set_content(body)

    with smtplib.SMTP_SSL(smtp_host, smtp_port) as smtp:
        smtp.login(smtp_username, smtp_password)
        smtp.send_message(message)

    print(f"Sent TicketResell digest to {email_to}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

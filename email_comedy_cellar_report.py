from __future__ import annotations

import os
import smtplib
import subprocess
import sys
from datetime import datetime, timezone
from email.message import EmailMessage
from pathlib import Path


SCRAPER = Path("scrape_comedy_cellar.py")
READABLE_REPORT = Path("comedy_cellar_readable_latest.md")


def main() -> int:
    run_scraper()

    gmail_username = require_env("GMAIL_USERNAME")
    gmail_app_password = require_env("GMAIL_APP_PASSWORD")
    report_to = os.getenv("REPORT_TO", gmail_username)

    body = build_email_body(READABLE_REPORT)
    subject = build_subject(body)

    send_email(
        gmail_username=gmail_username,
        gmail_app_password=gmail_app_password,
        report_to=report_to,
        subject=subject,
        body=body,
    )

    print(f"Emailed report to {report_to}")
    return 0


def run_scraper() -> None:
    completed = subprocess.run(
        [sys.executable, str(SCRAPER)],
        check=False,
        capture_output=True,
        text=True,
    )
    if completed.returncode != 0:
        raise RuntimeError(
            "Scraper failed.\n"
            f"STDOUT:\n{completed.stdout}\n"
            f"STDERR:\n{completed.stderr}"
        )


def require_env(name: str) -> str:
    value = os.getenv(name)
    if not value:
        raise RuntimeError(f"Missing required environment variable: {name}")
    return value


def build_email_body(path: Path) -> str:
    if not path.exists():
        raise RuntimeError(f"Expected report was not generated: {path}")
    return path.read_text(encoding="utf-8")


def build_subject(body: str) -> str:
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    top_line = next((line for line in body.splitlines() if line.startswith("The 5 biggest names")), "")
    if top_line:
        return f"Comedy Cellar Daily Report | {today}"
    return f"Comedy Cellar Daily Report | {today}"


def send_email(
    *,
    gmail_username: str,
    gmail_app_password: str,
    report_to: str,
    subject: str,
    body: str,
) -> None:
    message = EmailMessage()
    message["From"] = gmail_username
    message["To"] = report_to
    message["Subject"] = subject
    message.set_content(body)

    with smtplib.SMTP_SSL("smtp.gmail.com", 465) as smtp:
        smtp.login(gmail_username, gmail_app_password)
        smtp.send_message(message)


if __name__ == "__main__":
    raise SystemExit(main())

# GitHub Actions Setup

This project is ready to run daily in GitHub Actions and email the report through Gmail.

## Files

- `scrape_comedy_cellar.py`
- `email_comedy_cellar_report.py`
- `.github/workflows/comedy-cellar-daily.yml`

## GitHub Secrets

Add these repository secrets in GitHub:

- `GMAIL_USERNAME`
  - Your Gmail address, for example `you@gmail.com`
- `GMAIL_APP_PASSWORD`
  - A Google App Password, not your regular Gmail password
- `REPORT_TO`
  - The destination email address
  - You can set this to the same Gmail address if you want the report sent to yourself

## Gmail App Password

To create this:

1. Turn on 2-Step Verification for your Google account.
2. Open Google Account settings.
3. Go to Security.
4. Open App Passwords.
5. Create a new app password and use that value for `GMAIL_APP_PASSWORD`.

## Schedule

The workflow is set to run daily at `12:00 UTC`.

That is:

- `8:00 AM` Eastern Daylight Time
- `7:00 AM` Eastern Standard Time

You can also run it manually from the GitHub Actions tab with `workflow_dispatch`.

## Notes

- GitHub Actions only works after this folder is pushed into a GitHub repository.
- The workflow uploads the generated report files as artifacts after each run.
- The latest email content is built from `comedy_cellar_readable_latest.md`.

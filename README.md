# NewYork Scratchpad

This repository now includes a few small experiments and automations, including a daily jersey-sale scanner for AC Milan and USMNT shirts.

## Jersey Sale Scanner

The scanner checks a handful of major sellers each day and writes both JSON and Markdown reports showing:

- which AC Milan jerseys appear to be on sale
- which USMNT jerseys appear to be on sale
- which sellers were checked successfully
- which sellers failed because markup changed or a site blocked the fetch

Current seller list:

- PUMA
- Fanatics
- AC Milan Store
- U.S. Soccer Store

### Local run

```powershell
python scan_jersey_sales.py
```

This writes:

- `jersey_sale_report_latest.json`
- `jersey_sale_report_latest.md`
- date-stamped copies for the current UTC day

### Daily email run

```powershell
python email_jersey_sale_report.py
```

Required environment variables:

- `GMAIL_USERNAME`
- `GMAIL_APP_PASSWORD`

Optional destination variables:

- `JERSEY_REPORT_TO`
- `REPORT_TO`

`JERSEY_REPORT_TO` takes priority. If neither destination variable is set, the email is sent to `GMAIL_USERNAME`.

## GitHub Actions

The daily workflow lives in [.github/workflows/jersey-sale-daily.yml](C:\Users\gallo\NewYork\.github\workflows\jersey-sale-daily.yml) and runs at `12:00 UTC` every day, plus manual runs through `workflow_dispatch`.

To enable email delivery in GitHub Actions, add these repository secrets:

- `GMAIL_USERNAME`
- `GMAIL_APP_PASSWORD`
- `JERSEY_REPORT_TO` or `REPORT_TO`

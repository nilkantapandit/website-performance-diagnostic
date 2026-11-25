# Maintenance Report Generator

## Run
```
cp .env.example .env      # then put your PAGESPEED_API_KEY / VT_API_KEY in it
docker compose up -d --build
```
Open http://localhost:5000

## How the saved data works
- One row per domain in a small SQLite file (`/data/reports.db`, kept in the `report_data` volume).
- Type a domain on the form -> client details, "Previous" metrics and task estimates autofill.
- Generating a report saves this month's values; they become next month's "Previous" (old data is overwritten).
- Re-generating the SAME reporting period does not shift "Previous" (period text is compared ignoring case/extra spaces).
- Type the period BEFORE generating so the app can tell a new month from a re-run.

## Bulk reports (`/bulk`)
- Lists only domains that already have saved data (a brand-new site has no client details, so generate it once from the main form).
- Tick sites, enter the reporting period, optionally type each site's current Sessions / DB size, then generate.
- Sites run one at a time in the background; the page shows progress and downloads a ZIP of all reports at the end.
- Each report uses: saved client details + task estimates, last report's values as "Previous", fresh PageSpeed / broken links / SSL / security.
  Actual hours default to the estimates and every task is marked Completed. Sessions/DB size left blank show as N/A.
- One failing site doesn't stop the batch; it is marked Failed with the reason.
- Batch files live under `/data/jobs/` and are removed after 24 h.

## Housekeeping
- Forget a domain:  `curl -X DELETE http://localhost:5000/api/site/example.com`
- Back up the DB:   `docker cp maintenance-report:/data/reports.db .`
- Local (no Docker): `pip install -r requirements.txt && python app.py` (PDF needs LibreOffice, or Word + `pip install docx2pdf pywin32` on Windows)

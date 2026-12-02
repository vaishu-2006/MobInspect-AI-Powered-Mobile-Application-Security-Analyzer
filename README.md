# MobInspect — Mobile App Security Analyzer

MobInspect is a local-first web dashboard for submitting authorized Android APK and iOS IPA assessments to a configured [MobSF](https://github.com/MobSF/Mobile-Security-Framework-MobSF) server. It displays findings returned by MobSF, keeps scan history in SQLite, and creates downloadable PDF reports.

> **Use responsibly:** Scan only applications you own or are explicitly authorized to assess. Uploaded packages are not executed by the Flask server. A scan sends the package to the MobSF server configured by the operator.

## Features

- Responsive dark security dashboard, drag-and-drop APK/IPA uploads, client/server size and extension checks.
- Server-side MobSF API integration; credentials never go to browser code.
- Asynchronous static analysis through MobSF's upload, scan, and JSON report API endpoints.
- Finding severity, category, affected component, available MobSF recommendation, and filters.
- SQLite scan history, dashboard metrics, and downloadable PDF reports.
- Clear service health and configuration errors. Results are never fabricated when MobSF is unavailable.
- Security score derived from findings actually returned by MobSF: start at 100, subtract 20 per critical, 10 per high, 5 per medium, and 2 per low finding (minimum 0). Informational findings have no deduction. This is a summary heuristic, not a security guarantee.

The current integration performs **static analysis**. MobSF dynamic analysis requires a separately provisioned dynamic-analysis environment/device and an interactive workflow; MobInspect does not start or claim dynamic analysis.

## Technology and architecture

- Python 3.11+, Flask, Flask-CORS, Requests, python-dotenv, SQLite, ReportLab.
- HTML, CSS, JavaScript, Bootstrap 5, Chart.js, Font Awesome.
- `backend/app.py` creates the Flask app and serves the same-origin frontend.
- `backend/mobsf_service.py` calls MobSF's documented REST API (`/api/v1/upload`, `/api/v1/scan`, `/api/v1/report_json`, `/api/v1/scans`).
- `backend/scan_service.py` normalizes actual report findings and runs scans in a background thread.
- `backend/database.py` persists upload/scan state and report JSON.
- `backend/report_service.py` creates PDF reports in memory; generated PDFs are not kept on disk.
- `backend/routes/` contains upload, scan, report, history, dashboard, and health endpoints.
- `frontend/index.html` is a responsive single-page dashboard; its JavaScript modules call the Flask API.

## Screenshots

Screenshots below show the local application interface. The dashboard is shown in its empty state; no sample scans or vulnerability results are fabricated.

### Dashboard

<p align="center">
  <img src="./frontend/assets/dashboard.png" alt="MobInspect dashboard showing the security overview and empty scan history" width="100%">
</p>

### Application upload

<p align="center">
  <img src="./frontend/assets/upload.png" alt="MobInspect APK and IPA upload screen" width="100%">
</p>

## Requirements

- Python 3.11 or newer.
- A reachable MobSF instance and its API key for actual scans. Local dashboard browsing and tests work without MobSF.
- Optional: a virtual environment.

## Installation

From the project root:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r backend\requirements.txt
Copy-Item backend\.env.example .env
```

Edit `.env` and set `MOBSF_URL` and `MOBSF_API_KEY`. The example points to a MobSF instance on the same machine at `http://127.0.0.1:8000`; change it if MobSF runs elsewhere.

### MobSF setup

Install and run MobSF by following the [official MobSF documentation](https://mobsf.github.io/docs/). In the MobSF interface, obtain or configure an API key and provide it only to the backend `.env` file. Confirm that the backend machine can reach the MobSF URL and that its API key can access the API.

The static scan is synchronous inside the MobSF API request but runs asynchronously from the user's browser. Set `MOBSF_TIMEOUT` high enough for your server and package sizes. Dynamic analysis is not initiated by this application; it needs a separately configured MobSF dynamic-analysis environment.

### Environment variables

| Variable | Purpose | Default |
|---|---|---|
| `MOBSF_URL` | Base URL of MobSF (no trailing slash required) | unset |
| `MOBSF_API_KEY` | MobSF API key; backend only | unset |
| `MOBSF_TIMEOUT` | MobSF request timeout in seconds | `600` |
| `MAX_UPLOAD_MB` | Maximum package size | `500` |
| `DATABASE_PATH` | SQLite database file | `backend/mobinspect.db` |
| `UPLOAD_DIR` | Private server-side temporary/permanent upload storage | `backend/uploads` |
| `SECRET_KEY` | Flask secret configuration | development value; replace for deployment |
| `CORS_ORIGINS` | Comma-separated trusted browser origins | localhost on port 5000 |

Database and upload path overrides can be absolute paths. Keep `.env`, the database, and uploaded packages private. The application is intended for a trusted local environment; it does not implement user accounts or multi-tenant access control. Do not expose it directly to the public internet without adding authentication, authorization, TLS, and an upload-retention policy.

## Run the application

From the project root with the virtual environment active:

```powershell
python -m backend.app
```

Open [http://127.0.0.1:5000](http://127.0.0.1:5000). Flask serves both the dashboard and API, so no separate frontend build or dev server is needed. If MobSF is unset, the dashboard remains usable and clearly reports that scanning is not configured; scan requests return HTTP 503 rather than pretending to succeed.

## API

All API responses use JSON except successful PDF downloads.

| Method and path | Description |
|---|---|
| `POST /api/upload` | Multipart form field `file`; accepts `.apk` or `.ipa`; returns `scan_id`, platform, and upload state. |
| `POST /api/scan` | JSON body `{"scan_id":"<id>"}`; starts a MobSF static scan. Returns HTTP 202. |
| `GET /api/scan/<scan_id>` | Poll `uploaded`, `scanning`, `completed`, or `failed` status. |
| `GET /api/results/<scan_id>` | Retrieve normalized MobSF findings for a completed scan. |
| `GET /api/history?search=&platform=&status=` | Search and filter stored scan history. |
| `GET /api/report/<scan_id>` | Download a generated PDF for a completed scan. |
| `GET /api/dashboard` | Completed scan totals, severity totals, and recent assessments. |
| `GET /api/health` | Backend and MobSF configuration/connectivity state; never includes the API key. |

Errors use an `{"error":"..."}` shape with an appropriate HTTP status. Scan IDs are random UUIDs; reports are generated only for known completed IDs.

## Testing

Install backend dependencies, then run:

```powershell
python -m unittest discover -s tests -v
```

Tests cover upload validation/storage, missing MobSF configuration, scan processing with a mocked MobSF response, report/history endpoints, PDF generation, and health reporting. Mocked responses verify application behavior; they are not real MobSF scans. No APK sample corpus or live MobSF server was available for this implementation, so no claim is made that 25 APKs or any real applications were tested.

## Future enhancements

- Authentication, per-user authorization, audit logs, rate limits, and configurable upload retention.
- Optional dynamic-analysis orchestration for appropriately provisioned MobSF devices and explicit operator approval.
- Background job queue for multi-worker deployments, scan cancellation, and retry policy.
- Additional report export formats and comparison of repeated application versions.

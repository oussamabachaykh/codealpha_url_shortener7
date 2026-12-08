# CodeAlpha M1 — Task 1: Simple URL Shortener

A small, production-ready backend that shortens long URLs and redirects short codes to the original URL.  
Built for **CodeAlpha Backend Development Internship (M1) — Task 1**.

## What it does (meets task requirements)
- ✅ Backend server (Flask) with a **stdlib zero-dependency fallback** (runs even without installing packages).
- ✅ `POST /api/shorten` — accepts a long URL and returns a unique short code/URL.
- ✅ Persistent mapping stored in a local JSON database (`data/urls.json`).
- ✅ `GET /<code>` — redirects to the original long URL (HTTP 302).
- ✅ Basic frontend (`/`) to input a long URL and display the shortened link.
- ✅ Bonus: `GET /api/urls/<code>` info, `GET /api/health`, async non-blocking logging.

## Tech (simple & verified)
- Python 3.11+ (stdlib). Optional: **Flask >= 3.1.3, < 4** (PyPI stable, verified 2026-12-08).
- Storage: JSON file DB (no external DB/service required). Easy to swap for SQLite/Mongo if needed.
- No deprecated dependencies.

## Project structure
```text
.
├── app.py                 # API + redirect + server (Flask primary, stdlib fallback)
├── templates/index.html   # minimal frontend
├── tests/test_api.py      # stdlib unittest (no extra deps)
├── data/                   # runtime data (urls.json, app.log) - gitignored
├── requirements.txt
├── README.md
└── PROJECT_MAP.md
```

## Run locally
```bash
# 1) (optional, recommended) install Flask
pip install -r requirements.txt

# 2) run
python app.py
```
Open: http://127.0.0.1:5000

> If Flask is not installed, the app automatically runs the built-in stdlib server (same API/behavior).

### Environment variables
- `HOST` (default `127.0.0.1`)
- `PORT` (default `5000`)
- `BASE_URL` (optional, e.g. `https://your-domain.com`) — controls the returned short URL.
- `DATA_DIR` (optional) — where `urls.json` / `app.log` are stored.

## API
### 1) Shorten a URL
```bash
curl -X POST http://127.0.0.1:5000/api/shorten \
  -H "Content-Type: application/json" \
  -d '{"url":"https://www.example.com/some/very/long/path"}'
```
Response (201):
```json
{
  "short_code": "Ab3x9Qp",
  "short_url": "http://127.0.0.1:5000/Ab3x9Qp",
  "original_url": "https://www.example.com/some/very/long/path",
  "created_at": "2026-12-08T14:25:00+00:00"
}
```

### 2) Redirect
Open `http://127.0.0.1:5000/Ab3x9Qp` in a browser → 302 redirect to the original URL.

### 3) Info / health
- `GET /api/urls/<code>` — mapping + hit count
- `GET /api/health` — status

## Tests
```bash
python -m unittest -v
```

## Notes for submission / video
- Record a short demo: run server → shorten via UI → open short link (redirect) → show `curl` POST.
- Upload source code to GitHub (this repo). Include this README.

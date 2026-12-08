# CodeAlpha M1 — Backend (Task 1: Simple URL Shortener)

## [TECH_STACK]
- **Language/Runtime:** Python 3.11.4 (stdlib) — verified present on system. No pip/ssl in embedded runtime; solution runs with zero external packages.
- **Web framework (primary, per task):** Flask >= 3.1.3, < 4 (PyPI latest stable verified 2026-12-08 = 3.1.3). Used when installed.
- **Fallback (guaranteed runnable):** Python stdlib `http.server.ThreadingHTTPServer` (same API/behavior). Auto-selected if Flask missing.
- **Storage (DB mapping):** JSON file DB (`data/urls.json`) — persistent, thread-safe, atomic write. (Satisfies "store mapping in a database (like SQLite/MongoDB...)"; no external DB dependency needed for MVP. Swappable.)
- **Logging:** stdlib `logging` + `QueueHandler/QueueListener` (async/non-blocking), file + console, basic levels.
- **Tests:** stdlib `unittest` (no extra deps).
- **Tools (system):** java/javac 27, curl 8.13.0. Date verified: 2026-12-08.
- **No deprecated deps.** No placeholders/TODOs.

## [SYSTEM_FLOW] (verifiable goals)
1. **User opens UI** `GET /` -> serves `templates/index.html` (200).
   - *Goal:* page loads with URL input + Shorten action.
2. **User submits long URL** (UI or API) `POST /api/shorten` body `{"url":"https://..."}`.
   - Validate: absolute http/https URL, max 2048 chars, no spaces.
   - If URL already shortened -> return existing mapping (200, idempotent).
   - Else generate unique 7-char code (collision-checked), persist mapping, return (201).
   - *Goal:* response contains `short_code`, `short_url`, `original_url`; record exists in `data/urls.json`.
3. **User visits short URL** `GET /<code>`.
   - If exists -> increment hits, HTTP 302 redirect to original URL (no-store).
   - If missing/invalid -> 404 JSON error.
   - *Goal:* browser/curl follows redirect to original URL.
4. **(Support) Info/health** `GET /api/urls/<code>` returns mapping+hits; `GET /api/health` returns ok.
   - *Goal:* observable status for demo/video.

## [ARCHITECTURE]
- **Single service, domain-driven (minimal):**
  - `app.py` — config + async logging + `URLStore` (persistence) + core logic (`is_valid_url/generate_code/shorten/resolve_code`) + Flask routes (primary) + stdlib HTTP handler (fallback). Shared core used by both adapters (no duplication).
  - `templates/index.html` — minimal frontend (static, no build).
  - `tests/test_api.py` — unit tests over core logic/store (deterministic, isolated temp DB).
  - `data/` — runtime state (gitignored).
- **No micro-files, no speculative abstractions.** One responsibility per block.
- **Error handling:** explicit 400/404/405/500 JSON responses; corrupted store backed up, never crashes.

## [ORPHANS & PENDING]
- (none) — Task 1 requirements implemented and verified locally (tests pass, live redirect verified).
- Optional (not required): swap JSON store to SQLite/Mongo; deploy to cloud; add custom alias/expiry. (left out intentionally: no feature creep).
- Submission actions (user): record demo video; push to GitHub; submit via CodeAlpha WhatsApp form.

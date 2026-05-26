# Extended Features — Why & How

> **Local database:** Services default to **SQLite** (`dev_auth.db`, `dev_submissions.db`).  
> On startup, `init_db()` creates tables and adds any missing columns (e.g. `photo_hash`).  
> Docker/production uses PostgreSQL via `DATABASE_URL`.


This document describes additional capabilities beyond the core assessment requirements: what they do, **why** they exist, and **how** they are implemented.

---

## 1. Admin analytics dashboard (`GET /api/v1/admin/stats`)

**What:** Aggregated metrics: total submissions, average age, top countries, gender split, classification distribution, submissions in the last 7 days.

**Why:** Admins need insight beyond row-by-row tables — trends help prioritise review and detect skewed data (e.g. one country dominating).

**How:**
- `submission-service` → `app/analytics.py` uses SQLAlchemy `func.count` / `func.avg` with `GROUP BY`.
- Exposed as `GET /admin/stats` (admin JWT only).
- Frontend Admin page loads stats cards on open.

---

## 2. CSV export (`GET /api/v1/admin/submissions/export`)

**What:** Download filtered submissions as a CSV file (same filters as the list API).

**Why:** Supports offline analysis, reporting, and sharing with non-technical stakeholders without database access.

**How:**
- Builds rows in memory with Python `csv` module.
- Returns `StreamingResponse` with `Content-Disposition: attachment`.
- Admin UI **Export CSV** button opens the URL with current filter query string (Bearer token sent via `fetch` + blob download in JS).

---

## 3. Full-text style search (`q` on `GET /admin/submissions`)

**What:** Single search box matches name, location, country, description, or classification label (case-insensitive `ILIKE`).

**Why:** Faster than setting multiple filters when an admin remembers part of a name or label.

**How:** SQLAlchemy `or_()` across text columns; `q` query parameter on existing list endpoint.

---

## 4. Duplicate photo detection (perceptual hash)

**What:** Rejects uploads that are visually similar to an existing submission (409 Conflict).

**Why:** Reduces spam, accidental double-submits, and fraudulent reuse of the same image across profiles.

**How:**
- `app/image_hash.py` — **average hash (aHash)**: resize to 8×8 greyscale, compare bits to mean, store 16-char hex.
- **Hamming distance** between hashes; if ≤ `DUPLICATE_HASH_THRESHOLD` (default 5), reject.
- Config: `BLOCK_DUPLICATE_PHOTOS`, `DUPLICATE_HASH_THRESHOLD` in `.env`.
- Column `submissions.photo_hash` + index; Alembic migration `002_add_photo_hash.py`.

---

## 5. User submission summary (`GET /api/v1/submissions/me/summary`)

**What:** Quota usage (e.g. 3/10 submissions), hourly rate-limit remaining, latest classification.

**Why:** Users see limits **before** hitting 429 errors; improves UX and transparency.

**How:** `get_user_quota()` in `app/safety.py` counts rows + rate-limit table; returned as JSON; shown on **My submissions** page.

---

## 6. Rate-limit response headers

**What:** After each successful submit, response includes:
- `X-RateLimit-Limit`
- `X-RateLimit-Remaining`
- `X-Submission-Quota-Remaining`

**Why:** Standard pattern (like GitHub/Twitter APIs) for clients to show remaining capacity without extra round-trips.

**How:** FastAPI `Response` parameter on `POST /submissions`; headers set after commit using `get_rate_limit_remaining()`.

---

## 7. Classifier label explain & batch (`GET /explain/{label}`, `POST /classify/batch`, `GET /labels`)

**What:**
- **Explain** — human-readable sentence for a label (e.g. `landscape_bright_high_detail`).
- **Batch** — up to 10 images classified in one HTTP call.
- **Labels** — documents the taxonomy the heuristic model uses.

**Why:** Explain builds trust in automated decisions; batch supports back-office bulk imports; taxonomy helps integrators and assessors.

**How:** `classifier-service` `explain_label()` parses label segments; batch endpoint loops `classify_image_bytes()`; no extra ML dependencies.

---

## 8. Email availability check (`GET /api/v1/auth/check-email`)

**What:** `{ "email": "...", "available": true/false }` before registration.

**Why:** Immediate feedback on the register form instead of failing on submit with 409.

**How:** Auth service queries `users.email` unique index; frontend can call on blur (optional).

---

## 9. Password strength validation

**What:** Registration requires ≥8 characters with at least one letter and one digit.

**Why:** Baseline credential hygiene for a platform handling personal data and photos.

**How:** Pydantic `@field_validator` on `UserRegister.password` in auth `schemas.py`; returns 422 with clear message.

---

## Configuration reference

| Variable | Service | Default | Feature |
|----------|---------|---------|---------|
| `BLOCK_DUPLICATE_PHOTOS` | submissions | `true` | Duplicate detection |
| `DUPLICATE_HASH_THRESHOLD` | submissions | `5` | Hash sensitivity (lower = stricter) |
| `MAX_SUBMISSIONS_PER_USER` | submissions | `10` | Quota summary + enforcement |
| `RATE_LIMIT_SUBMISSIONS_PER_HOUR` | submissions | `100` | Headers + enforcement |

---

## API quick reference (new endpoints)

| Method | Path | Auth |
|--------|------|------|
| GET | `/api/v1/submissions/me/summary` | User |
| GET | `/api/v1/admin/stats` | Admin |
| GET | `/api/v1/admin/submissions/export` | Admin |
| GET | `/api/v1/admin/submissions?q=...` | Admin |
| GET | `/api/v1/auth/check-email?email=` | Public |
| GET | `/api/v1/labels` | Public |
| GET | `/api/v1/explain/{label}` | Public |
| POST | `/api/v1/classify/batch` | Internal |

See Swagger on `:8001`, `:8002`, `:8003` for full schemas.

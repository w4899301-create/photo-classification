# Photo Classification Platform

Cloud-deployable microservices platform for user profile submissions with photo upload, automated classification, and an admin review panel.

## Architecture

Three Python **FastAPI** microservices plus a static **frontend** (Nginx):

| Service | Port | Swagger |
|---------|------|---------|
| Auth | 8001 | http://localhost:8001/docs |
| Submissions | 8002 | http://localhost:8002/docs |
| Classifier | 8003 | http://localhost:8003/docs |
| Frontend | 8080 | http://localhost:8080 |

See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) and the block diagram [docs/architecture.drawio](docs/architecture.drawio) (open in [draw.io](https://app.diagrams.net/) — two pages: system architecture + request flows).

**Extended features (why & how):** [docs/FEATURES.md](docs/FEATURES.md) — admin analytics, CSV export, duplicate-photo detection, rate-limit headers, classifier explain/batch, and more.

## Quick start (Docker Compose)

**Prerequisites:** Docker Desktop (or Docker Engine + Compose v2)

```powershell
cd "d:\work\James Wang\Assessment"
copy .env.example .env
docker compose up -d --build
docker compose --profile setup run --rm seed-admin
```

Open **http://localhost:8080**

| Role | Email | Password |
|------|-------|----------|
| Admin | admin@example.com | adminpass123 |

Register a normal user via the UI for the applicant journey.

### Stop

```powershell
docker compose down
```

## User journey

1. **Register** → **Login**
2. **Submit profile**: name, age, place of living, gender, country of origin, optional description, photo
3. Metadata stored in **PostgreSQL**; photo in **MinIO**; **classifier-service** returns label + confidence
4. View **My submissions** with classification results

## Admin panel

Log in as admin → **Admin** tab. Filter by age range, gender, location (substring), country (substring). View photo URL, metadata, classification, timestamps.

API: `GET /api/v1/admin/submissions` (Bearer token, `is_admin=true`)

## API summary

### Auth (`/api/v1/auth`)

- `POST /register` — create user
- `POST /login` — JWT access token
- `GET /me` — current user (Bearer)
- `POST /verify` — token validation helper

### Submissions (`/api/v1`)

- `POST /submissions` — multipart form + photo (Bearer)
- `GET /submissions/me` — own submissions (Bearer)
- `GET /admin/submissions` — filter/list (admin)
- `GET /admin/submissions/{id}` — detail (admin)
- `GET /safety-rules` — active safety configuration

### Classifier (`/api/v1`)

- `POST /classify` — image file → `{ label, confidence, details }`

## Safety rules

Implemented in **submission-service** (`app/safety.py`), configurable via environment (see `.env.example`):

| Rule | Env variable | Default | Where | Why |
|------|----------------|---------|-------|-----|
| Max submissions per account | `MAX_SUBMISSIONS_PER_USER` | 10 | Before insert | Prevents abuse / storage flooding |
| Max upload size | `MAX_PHOTO_SIZE_MB` | 5 | On upload read | Protects bandwidth and storage |
| Allowed extensions | `ALLOWED_IMAGE_EXTENSIONS` | jpg,jpeg,png,webp | Filename check | Reduces malicious file uploads |
| Age bounds | `MIN_SUBMISSION_AGE`, `MAX_SUBMISSION_AGE` | 16–120 | Form validation | Data quality + policy compliance |
| Hourly rate limit | `RATE_LIMIT_SUBMISSIONS_PER_HOUR` | 100 | `submission_rate_limits` table | Mitigates automated spam |

Inspect live values: `GET http://localhost:8002/api/v1/safety-rules`

## Database design

### Local development (SQLite — default)

| Service | File |
|---------|------|
| Auth | `services/auth/dev_auth.db` |
| Submissions | `services/submissions/dev_submissions.db` |

Open in **Navicat** → connection type **SQLite** → select the `.db` file.  
No server install required. `init_db()` runs on startup and patches missing columns.

Start with: `python scripts/start_dev.py`

### Docker / production (PostgreSQL 16)

Separate databases per service:

- `auth_db` — `users` (email unique index, admin flag)
- `submissions_db` — `submissions` (indexes on `user_id`, `age`, `gender`, `place_of_living`, `country_of_origin`, `created_at`), `submission_rate_limits`

**Why PostgreSQL:** strong consistency for user/submission records, rich indexing for admin filters, Alembic migrations, wide cloud support (RDS, Cloud SQL, Azure Database).

Migrations:

```powershell
docker compose exec auth-service alembic upgrade head
docker compose exec submission-service alembic upgrade head
```

(Tables are also auto-created on startup for local dev.)

## Local development (without Docker)

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r services/auth/requirements.txt
cd services/auth; pytest tests -q; cd ../..
```

Repeat for `submissions` and `classifier`.

## CI/CD

[`.github/workflows/ci.yml`](.github/workflows/ci.yml):

1. **Lint** (Ruff) + **tests** (pytest) per service
2. **Build & push** images to `ghcr.io/<owner>/<repo>/<service>`
3. **Deploy** Kubernetes manifests from `k8s/` when `KUBE_CONFIG` secret is set

Configure GitHub `GITHUB_TOKEN` (packages) and optional `KUBE_CONFIG` (base64 kubeconfig).

## Kubernetes

Manifests under `k8s/`:

- Namespace `photo-platform`
- Postgres PVC + Deployment
- Deployments for auth, submissions, classifier, frontend (2 replicas each where applicable)
- `secrets.example.yaml` → copy to `secrets.yaml` for JWT, DB password, S3 keys

**Scaling:** HPA can target CPU on submission/classifier Deployments; stateless services scale horizontally. Postgres and MinIO should use managed cloud services in production.

**Secrets:** Kubernetes Secrets or external secret store (Vault, AWS Secrets Manager). Never commit `secrets.yaml`.

**Observability:** expose `/health` on each service; add Prometheus annotations, structured JSON logging, and distributed tracing (OpenTelemetry) in production. Aggregate logs via Loki/CloudWatch.

Replace `ghcr.io/OWNER/REPO` in `k8s/services.yaml` with your registry path.

## Deliverables checklist

- [x] Source code + GitHub-ready layout
- [x] `docker-compose.yml` + `.env.example`
- [x] CI/CD workflow (lint, test, build, deploy step)
- [x] Kubernetes manifests + strategy notes
- [x] Architecture diagram (draw.io + Mermaid)
- [ ] Screen recording — record locally: setup → register → submit → admin filter

## Screen recording script (suggested)

1. `docker compose up -d --build` and seed admin
2. Show architecture diagram
3. Register user, submit photo + metadata, show classification
4. Admin login, filter submissions
5. Open Swagger on :8001 / :8002
6. Briefly show `k8s/` and GitHub Actions

## License

Assessment / educational use.

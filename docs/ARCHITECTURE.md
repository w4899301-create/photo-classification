# Architecture

## System context

```mermaid
flowchart TB
  User[User / Admin Browser]
  FE[Frontend Nginx :8080]
  AUTH[Auth Service :8001]
  SUB[Submission Service :8002]
  CLS[Classifier Service :8003]
  PG[(PostgreSQL)]
  S3[(MinIO S3)]

  User --> FE
  FE -->|/api/auth/*| AUTH
  FE -->|/api/submissions/*| SUB
  SUB -->|JWT validate locally| SUB
  SUB -->|POST /classify| CLS
  AUTH --> PG
  SUB --> PG
  SUB --> S3
```

## Microservices

| Service | Responsibility | Port |
|---------|----------------|------|
| **auth-service** | Registration, login, JWT issuance, `/me` | 8001 |
| **submission-service** | Profile submissions, MinIO uploads, safety rules, admin APIs | 8002 |
| **classifier-service** | Image analysis and label/confidence (heuristic; swappable for ML) | 8003 |
| **frontend** | SPA + reverse proxy to backend APIs | 80 / 8080 |

Communication is **synchronous HTTP/REST**. The submission service validates JWTs with the shared secret (no per-request call to auth in the hot path). Classification is delegated to the classifier microservice.

## Data stores

- **PostgreSQL 16** — two logical databases (`auth_db`, `submissions_db`) for service isolation. Chosen for ACID transactions, mature indexing, and Alembic migrations.
- **MinIO** — S3-compatible object storage for photos. Chosen for cloud parity (AWS S3, GCS via gateway) and local/docker parity.

## Security

- Passwords hashed with **bcrypt**
- **JWT** bearer tokens (shared secret between auth and submission services)
- Admin routes require `is_admin` claim
- Safety rules enforced in submission-service (see README)

## Kubernetes & operations

See [README](../README.md) for scaling, secrets, and observability notes.

## Block diagram (draw.io)

Open **`docs/architecture.drawio`** in [draw.io / diagrams.net](https://app.diagrams.net/):

1. **File → Open from** → select `docs/architecture.drawio`
2. Two tabs:
   - **1. System Architecture** — layers, microservices, data stores, CI/CD, communication legend
   - **2. Request Flows** — login, submission, admin, and Docker network notes

Export for your report: **File → Export as → PNG** or **PDF**.

Extended platform features (analytics, CSV export, duplicate detection, etc.) are documented in **[FEATURES.md](FEATURES.md)** with rationale and implementation notes.

### Communication summary

| From | To | Protocol | Purpose |
|------|-----|----------|---------|
| Browser | Frontend | HTTPS | UI |
| Frontend | Auth | REST/JSON | Register, login, JWT |
| Frontend | Submissions | REST + multipart + Bearer JWT | Profile + photo upload |
| Submissions | Classifier | REST/multipart | Image classification |
| Submissions | MinIO | S3 API | Photo storage |
| Auth / Submissions | PostgreSQL | SQL (SQLAlchemy) | Metadata persistence |
| GitHub Actions | ghcr.io | Docker push | CI/CD images |
| ghcr.io → Kubernetes | kubectl | Deploy pods | Cloud runtime |

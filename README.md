# TalentScope — Recruitment & Talent Acquisition Analytics Platform

TalentScope is a full-stack, Dockerized recruitment analytics platform built from the TalentScope PRD (`plan.md`). It ingests, cleans, validates, and analyzes recruitment datasets in PostgreSQL, serving insights through an interactive **Next.js + Tailwind CSS + shadcn/ui (`dashboard-01`)** dashboard backed by a **FastAPI** Python analytics engine.

> **Note on data:** The baseline dataset seeded on startup is **100% synthetic** (5,000 candidates, 30 job openings, 6,000 applications, ~4,000 assessments, ~5,000 interviews, 8 recruitment sources, 6,000 hiring outcomes) and is clearly labelled as synthetic in the database and UI per PRD Section 7.3.

## Quick Start with Docker

```bash
# 1. Optional: copy environment template
cp .env.example .env

# 2. Build and start PostgreSQL, FastAPI backend, and Next.js frontend
docker compose up --build
```

Once healthy:
- **Dashboard UI:** http://localhost:3000
- **API & Swagger Docs:** http://localhost:8000/docs
- **PostgreSQL:** `localhost:5432` (user `talentscope`, db `talentscope`)

## Architecture

```text
Raw CSV / XLSX Upload
        ↓
Ingestion & File Validator (SHA-256 duplicate batch detection + raw preservation)
        ↓
Cleaning & Validation Pipeline (dedup, normalization, date ISO, score 0–100, audit log)
        ↓
PostgreSQL Database (11 normalized tables + stage progression events)
        ↓
Python Analytics Engine (KPIs, Cohort Funnel, Channels, Assessments, Time-to-Hire, Anomalies)
        ↓
FastAPI REST API  ←→  Next.js + shadcn/ui (dashboard-01) Dashboard  +  CSV/PDF Reports
```

### Services
- **`db`**: `postgres:16-alpine` initialized automatically with `backend/database/schema.sql`.
- **`backend`**: Python 3.12 FastAPI service running Pandas, NumPy, SciPy, Scikit-learn (Isolation Forest), openpyxl, and ReportLab. Seeds the synthetic dataset and runs anomaly detection automatically on first startup.
- **`frontend`**: Next.js standalone production build styled with Tailwind CSS and official **shadcn/ui** components imported from the `dashboard-01` block (`npx shadcn@latest add dashboard-01`).

## Features Mapped to PRD Requirements

| ID | Requirement | Implementation |
|----|-------------|----------------|
| FR-01 | Data Ingestion | `/ingestion` — CSV/XLSX upload, column detection, SHA-256 duplicate batch prevention, raw file & row preservation |
| FR-02 | Cleaning & Validation | `backend/preprocessing/` — dedup, canonical source/stage/status normalization, ISO date conversion, email/range checks, `data_quality_issues` audit log |
| FR-03 | Recruitment Database | `backend/database/schema.sql` — Candidates, Job Openings, Applications, Sources, Assessments, Interviews, Outcomes, Import Batches, Stage Events, Raw Records, Anomalies |
| FR-04 | Recruitment KPI Dashboard | `/` (`dashboard-01`) — All 8 primary KPIs with period comparison deltas, reporting period, and calculation definitions |
| FR-05 | Recruitment Funnel | `/funnel` — Cohort-consistent 7-stage funnel, step & cumulative conversion, largest drop-off detection, job comparison |
| FR-06 | Channel Analysis | `/channels` — Applications, qualified/interview/selection/hire rates, avg TTH, cost per hire, high-volume/low-conversion alerts |
| FR-07 | Assessment & Interview | `/assessments` — Score distribution, completion/pass rates, role breakdown, Pearson & Spearman correlation with explicit non-causation notice |
| FR-08 | Time-to-Hire Analysis | `/efficiency` — Average & median milestone durations, stage bottlenecks (median + p90), by job & channel trends |
| FR-09 | Anomaly Detection | `/quality` — Rule-based thresholds, Z-score, and Isolation Forest anomalies marked for investigation |
| FR-10 | Reporting & Export | `/reports` — All 6 required reports downloadable in both CSV and PDF with metric definitions & data limitations |
| FR-11 | Pipeline Automation | `POST /api/pipeline/refresh` and automatic anomaly refresh after every successful upload |

## Primary KPI Definitions

- **Total Applications:** Total valid applications matching active filters and reporting period.
- **Active Openings:** Job openings currently in `open` status.
- **Candidates in Pipeline:** Applications with `Active` status.
- **Interview Conversion Rate:** `(Applications reaching Technical or HR Interview) / (Total Applications) × 100`.
- **Selection Rate:** `(Applications with final outcome Hired) / (Total Applications) × 100`.
- **Offer Acceptance Rate:** `(Accepted offers) / (Offers extended) × 100`.
- **Average & Median Time to Hire:** Calendar days from application date to hire date for hired candidates.
- **Candidate Drop-off Rate:** `(Rejected + Withdrawn + Offer Declined) / (Total Applications) × 100`.

## Running Tests

Run unit tests inside the backend container (or locally with `backend/requirements.txt` installed):

```bash
docker compose exec backend pytest -v
```

## Project Layout

```text
TalentScope/
├── docker-compose.yml
├── .env.example
├── backend/
│   ├── api/main.py
│   ├── analytics/
│   ├── database/
│   ├── ingestion/
│   ├── preprocessing/
│   ├── tests/
│   └── Dockerfile
└── frontend/
    ├── src/app/
    ├── src/components/
    ├── src/lib/
    └── Dockerfile
```


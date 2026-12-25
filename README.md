# TalentScope

**Full-stack recruitment and talent acquisition analytics platform.**

TalentScope ingests raw hiring data (CSV/XLSX uploads or public benchmark datasets), cleans and validates it into a normalized PostgreSQL schema, runs Python analytics and anomaly detection, and presents interactive insights in a Next.js dashboard with downloadable CSV and PDF reports.

---

## Why I Built It

Hiring teams often track applicants across messy spreadsheets with inconsistent source labels, duplicate entries, and missing stages. TalentScope turns that raw data into a reliable analytics pipeline—cleaning records with an audit trail, adapting its funnel to whichever stages a dataset actually tracks, and surfacing actionable insights like bottlenecks and low-converting recruiting channels.

---

## How It Works

```text
  CSV / XLSX Upload   or   Live Dataset Switcher (4 built-in datasets)
           │
           ▼
  Ingestion & Validation (FastAPI + Pandas)
  • Format & required-column checks
  • SHA-256 file hash to prevent duplicate batch imports
  • Raw rows preserved separately from cleaned tables
           │
           ▼
  Cleaning & Normalization
  • Deduplication & canonical source/stage/status mapping
  • ISO date standardization & score/experience range checks
  • Every correction, flag, or rejection logged to data_quality_issues
           │
           ▼
  PostgreSQL (11 normalized tables)
  • candidates, job_openings, applications, application_stage_events
  • recruitment_sources, assessments, interviews, hiring_outcomes
  • import_batches, raw_import_records, anomalies
           │
           ▼
  Analytics Engine (SQL + Pandas + NumPy + SciPy + scikit-learn)
  • Dynamic KPIs with period-over-period comparisons
  • Stage-aware cohort hiring funnel & bottleneck detection
  • Channel conversion & cost-per-hire analysis
  • Assessment distributions & Pearson/Spearman correlation
  • Rule-based, Z-score, and Isolation Forest anomaly detection
           │
           ▼
  Next.js Dashboard + CSV / PDF Report Exports (ReportLab)
```

---

## Key Features

- **Overview Dashboard (`/`)** — Core hiring KPIs (Total Applications, Active Openings, Pipeline Count, Interview Conversion, Selection Rate, Offer Acceptance, Avg/Median Time to Hire, Drop-off Rate) with trend charts and global filters.
- **Adaptive Hiring Funnel (`/funnel`)** — Cohort-consistent stage progression that automatically detects which stages exist in the active dataset (e.g., 4-stage, 5-stage, or 7-stage) instead of inflating drop-off rates with missing stages. Highlights the largest real drop-off step and compares roles side by side.
- **Channel Effectiveness (`/channels`)** — Compares applications, interview rate, hire conversion, average time to hire, and cost per hire across sourcing channels, flagging high-volume / low-conversion sources.
- **Assessments & Interviews (`/assessments`)** — Score histograms, pass rates, role benchmarks, and score-vs-rating correlation (with explicit non-causation notes). Displays clear empty states and interview-only summaries when a dataset lacks assessment scores or numeric ratings.
- **Time to Hire (`/efficiency`)** — Average, median, and p90 durations per stage and milestone across jobs, channels, and monthly trends.
- **Data Quality & Anomalies (`/quality`)** — Import batch history, data quality score, logged cleaning actions, and anomalies flagged by peer ratios, Z-score thresholds, and Isolation Forest. Analysts can mark anomalies as reviewed, expected variance, or resolved.
- **Data Ingestion & Live Dataset Switcher (`/ingestion`)** — Drag-and-drop CSV/XLSX upload with instant cleaning feedback and SHA-256 duplicate prevention, plus a built-in Dataset Library to switch between 4 datasets directly from the UI (or top-bar dropdown on any page) without restarting Docker.
- **Reports & Exports (`/reports`)** — Downloadable CSV and PDF reports for overview, funnel, channels, assessments, efficiency, and data quality.

---

## Built-in Datasets

Switch between any of these inside the app via the header dropdown or `/ingestion`:

| Dataset | Source | Size | Highlights |
|---------|--------|------|------------|
| **Hugging Face Multi-Table ATS** | [Arivalagan2025/job-postings-applications](https://huggingface.co/datasets/Arivalagan2025/job-postings-applications) *(CC-BY-NC-4.0)* | 14,997 apps · 2,000 jobs · 7,194 interviews | Full 7-stage ATS schema (2024–2026) with real flagged date inconsistencies and duplicates |
| **People Analytics Funnel** | [vijayphd/people-analytics-projects](https://github.com/vijayphd/people-analytics-projects/blob/main/data/hr_recruitment.csv) *(MIT)* | 3,000 apps · 6 depts · 6 channels | Real stage durations and INR sourcing costs (2025); triggers Job Portal low-conversion alert |
| **HR Recruitment Applicants** | [joanajdi/employee-lifecycle-analytics-sql](https://github.com/joanajdi/employee-lifecycle-analytics-sql/blob/main/data/recruitment_data.csv) *(Kaggle mirror)* | 3,000 applicants · 636 roles | Education, experience, and application status snapshot (2023) |
| **TalentScope Baseline Seed** | Built-in generator | 6,000 apps · 30 jobs · 8 sources | Synthetic dataset covering every feature including 1–5 interview ratings and score correlations |

> All built-in datasets are public benchmark/simulated or synthetic data—clearly labeled in the UI for transparency.

---

## Tech Stack

| Layer | Technologies |
|-------|-------------|
| **Frontend** | Next.js 16 (App Router), React 19, TypeScript, Tailwind CSS v4, shadcn/ui (`@base-ui/react`), Recharts |
| **Backend** | Python 3.12, FastAPI, SQLAlchemy 2, Pydantic v2, Uvicorn |
| **Data & Analytics** | PostgreSQL 16, Pandas, NumPy, SciPy, scikit-learn (Isolation Forest), openpyxl, ReportLab |
| **DevOps & Testing** | Docker Compose, pytest, httpx |

---

## Quick Start

```bash
# 1. Clone the repo
git clone https://github.com/<your-username>/TalentScope.git
cd TalentScope

# 2. (Optional) Customize environment variables
cp .env.example .env

# 3. Build and start PostgreSQL, FastAPI backend, and Next.js frontend
docker compose up --build
```

Once running:
- **Dashboard:** http://localhost:3000
- **API Docs (Swagger):** http://localhost:8000/docs
- **PostgreSQL:** `localhost:5432` (db/user: `talentscope`)

### Running Tests

```bash
docker compose exec backend pytest -v
```

---

## API Overview

| Endpoint | Description |
|----------|-------------|
| `GET /api/health` | Service and database health check |
| `GET /api/dashboard/overview` | Primary KPIs, trends, funnel preview, channels, and anomalies |
| `GET /api/dashboard/applications` | Paginated, filterable applications table |
| `GET /api/analytics/funnel` | Adaptive cohort funnel and job-level comparison |
| `GET /api/analytics/channels` | Channel conversion, TTH, and cost-per-hire metrics |
| `GET /api/analytics/assessments` | Score distribution, interview outcomes, and correlations |
| `GET /api/analytics/time-to-hire` | Milestone durations, bottlenecks, and velocity trends |
| `GET /api/quality` | Batch audit history, data quality issues, and anomalies |
| `PATCH /api/anomalies/{id}` | Update anomaly investigation status |
| `GET /api/datasets` | List available datasets and active batch metadata |
| `POST /api/datasets/switch` | Swap the active dataset in PostgreSQL live |
| `POST /api/ingestion/upload` | Upload, validate, clean, and ingest a CSV/XLSX file |
| `GET /api/reports/export` | Export analytics reports as CSV or PDF |

---

## Project Structure

```text
TalentScope/
├── docker-compose.yml
├── backend/
│   ├── api/main.py                 # FastAPI REST endpoints
│   ├── analytics/                  # KPIs, funnel, channels, assessments, TTH, anomalies, reports
│   ├── database/                   # PostgreSQL schema & connection pooling
│   ├── ingestion/                  # File validation, CSV/XLSX importer, dataset switcher, seed data
│   ├── preprocessing/              # Cleaning, normalization, validation helpers
│   ├── data/public_datasets/       # Bundled public benchmark CSVs & provenance notes
│   └── tests/                      # Unit tests (pytest)
└── frontend/
    └── src/
        ├── app/                    # Next.js App Router pages (/, /funnel, /channels, etc.)
        ├── components/             # Charts, tables, filters, dataset switcher, shadcn/ui primitives
        └── lib/                    # API client & TypeScript types
```

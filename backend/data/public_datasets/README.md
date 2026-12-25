# Public Recruitment Datasets for TalentScope

These datasets were downloaded from public repositories (Hugging Face & GitHub) so TalentScope can run on external benchmark data instead of its built-in self-generated seed script.

| Key | Source URL | License | Volume | Notes |
|-----|-----------|---------|--------|-------|
| `hf_ats` | https://huggingface.co/datasets/Arivalagan2025/job-postings-applications | CC-BY-NC-4.0 | 15,000 applications, 9,000 candidates, 2,000 jobs, 7,196 interviews, 938 offers (2024–2026) | Multi-table ATS schema. Source labels it synthetic/simulated. Contains 3 duplicate `(candidate_id, job_id)` pairs and 217 `accepted_at < offered_at` rows (flagged in `data_quality_issues`). Numeric 1–5 interview ratings are not in source and stay `NULL`. |
| `gh_vijayphd` | https://github.com/vijayphd/people-analytics-projects/blob/main/data/hr_recruitment.csv | MIT | 3,000 applications across 6 departments & 6 channels (2025) | Includes real stage timing milestones (`days_to_screen`, `days_to_interview`, `days_to_offer`), `offer_accepted`, and `sourcing_cost_inr`. Job Portal shows classic high-volume / low-conversion alert (1.4% hire rate vs 17.4% for Referrals). |
| `gh_joanajdi` | https://github.com/joanajdi/employee-lifecycle-analytics-sql/blob/main/data/recruitment_data.csv | Public GitHub mirror of classic Kaggle HR Recruitment 3,000 dataset | 3,000 applicants (2023) | Includes education, experience, desired salary, job title, and status. Exported as a flat upload CSV for testing `/ingestion`. |

## Loading into PostgreSQL

Run inside the `backend` container (or locally with `DATABASE_URL` set):

```bash
# Load Hugging Face multi-table ATS dataset (default)
docker compose exec backend python -m ingestion.load_public_dataset --dataset hf_ats --replace

# Or switch to GitHub vijayphd funnel + cost dataset
docker compose exec backend python -m ingestion.load_public_dataset --dataset gh_vijayphd --replace

# Export TalentScope-compatible flat CSVs for testing /ingestion UI uploads
docker compose exec backend python -m ingestion.load_public_dataset --export-samples-only
```


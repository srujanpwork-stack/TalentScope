Product Requirements Document (PRD)

TalentScope – Recruitment & Talent Acquisition Analytics Platform

Version: 1.0
Status: Development Ready
Product Type: Data Analytics & Business Intelligence Platform
Primary Domain: Recruitment Analytics / HR Technology
Target Users: Recruiters, HR Managers, Talent Acquisition Leads
Project Purpose: Demonstrate practical data analytics capabilities through an end-to-end recruitment analytics solution.

---

1. Product Overview

1.1 Introduction

TalentScope is a recruitment analytics platform designed to help organizations understand, monitor and improve their hiring processes through data-driven insights.

Organizations receive applications from multiple recruitment channels and move candidates through several hiring stages. However, without centralized analytics, recruiters often struggle to identify inefficient recruitment channels, candidate drop-off points, hiring delays and assessment-related performance patterns.

TalentScope addresses this problem by collecting, cleaning, validating and analyzing recruitment data to generate actionable business insights.

The platform provides an interactive dashboard that allows recruiters and HR managers to monitor recruitment performance, evaluate hiring efficiency and identify opportunities for process improvement.

1.2 Product Vision

Build a centralized recruitment analytics platform that transforms raw hiring data into measurable business intelligence, helping organizations make better recruitment decisions.

1.3 Core Value Proposition

TalentScope enables organizations to:

- Understand the effectiveness of different recruitment channels.
- Monitor candidate progression across hiring stages.
- Identify bottlenecks in the recruitment pipeline.
- Measure recruitment efficiency through KPIs.
- Evaluate assessment and interview outcomes.
- Identify unusual trends and data inconsistencies.
- Generate reports for operational and strategic decision-making.

---

2. Problem Statement

Recruitment teams generate substantial amounts of data throughout the hiring process, including application records, candidate information, assessment scores, interview results and hiring decisions.

This data is often distributed across spreadsheets and different recruitment systems.

Without proper data analysis, organizations face the following challenges:

1. Limited recruitment visibility: Recruiters cannot easily understand how candidates progress through different hiring stages.

2. Inefficient recruitment channels: Organizations may spend resources on channels that generate applications but produce few successful candidates.

3. Hiring bottlenecks: Delays at particular recruitment stages may go unnoticed.

4. Poor performance measurement: Recruitment teams lack consistent metrics to evaluate hiring efficiency.

5. Data quality problems: Duplicate records, missing information and inconsistent values can affect reporting accuracy.

6. Limited reporting: Preparing recruitment performance reports manually consumes time and makes recurring analysis difficult.

TalentScope aims to solve these problems through a standardized data processing and analytics workflow.

---

3. Product Objectives

The primary objectives are:

ID| Objective| Success Indicator
OBJ-01| Centralize recruitment data| Unified recruitment database
OBJ-02| Improve data quality| Documented validation and cleaning pipeline
OBJ-03| Measure recruitment efficiency| Recruitment KPI dashboard
OBJ-04| Identify hiring bottlenecks| Stage-wise conversion and delay analysis
OBJ-05| Evaluate recruitment channels| Channel performance comparison
OBJ-06| Identify unusual patterns| Anomaly and exception reports
OBJ-07| Automate recurring analytics| Repeatable data refresh pipeline
OBJ-08| Improve business reporting| Downloadable recruitment reports

3.1 Non-Goals

The first version will NOT:

- Function as a complete Applicant Tracking System (ATS).
- Allow candidates to submit job applications.
- Conduct AI-powered interviews.
- Automatically rank candidates for hiring.
- Make autonomous hiring or rejection decisions.
- Replace existing HR management software.
- Require integration with a real company's private recruitment database.

The product focuses on analytics rather than recruitment execution.

---

4. Target Users and Personas

Persona 1: Talent Acquisition Manager

Responsibilities:

- Monitor recruitment performance.
- Evaluate hiring efficiency.
- Identify recruitment bottlenecks.
- Allocate recruitment resources.

Needs:

- High-level recruitment KPIs.
- Hiring funnel visualization.
- Recruitment channel comparisons.
- Periodic performance reports.

Persona 2: Recruiter

Responsibilities:

- Manage candidate applications.
- Coordinate interviews.
- Monitor candidate progress.

Needs:

- Candidate stage distribution.
- Interview completion statistics.
- Candidate drop-off analysis.
- Recruitment source performance.

Persona 3: HR Analyst

Responsibilities:

- Analyze recruitment datasets.
- Prepare reports.
- Maintain data quality.
- Identify operational trends.

Needs:

- Access to structured recruitment data.
- Data validation reports.
- Advanced filtering.
- Exportable analytical datasets.

---

5. Functional Requirements

FR-01: Data Ingestion

The platform must support importing recruitment datasets.

Supported formats:

- CSV
- XLSX

Expected input data:

- Candidate records.
- Job opening records.
- Recruitment source records.
- Assessment results.
- Interview records.
- Hiring outcomes.

Requirements:

1. Users must be able to upload datasets.
2. The system must identify available columns.
3. The system must validate required fields.
4. Invalid files must generate meaningful error messages.
5. Each import must be logged.
6. The system must preserve the original uploaded data separately from cleaned data.

Acceptance Criteria:

- Valid CSV and XLSX files can be imported.
- Unsupported file formats are rejected.
- Missing required columns are reported.
- Every successful import receives a unique batch identifier.

FR-02: Data Cleaning and Validation

The platform must process raw recruitment records before analytical use.

Cleaning operations:

- Remove duplicate records using defined identification rules.
- Handle missing values.
- Normalize categorical values.
- Standardize date formats.
- Validate email and identifier formats.
- Detect inconsistent application statuses.
- Identify invalid assessment scores.
- Validate relationships between candidate, job and interview records.

Example:

Raw data:

Candidate| Source| Status| Score
C001| LinkedIn| Interview| 85
C001| linkedin| Interview| 85
C002| Referral| Selected| 120
C003| NULL| Applied| 75

Processed data should:

- Detect the duplicate C001 record.
- Normalize LinkedIn naming.
- Flag the invalid score of 120 if the assessment scale is 0–100.
- Flag the missing recruitment source for C003.

Important: The platform must not silently discard questionable records. It should maintain a record of rejected, corrected and flagged data.

Acceptance Criteria:

- Every cleaning operation is documented.
- Duplicate records can be identified.
- Invalid values are flagged.
- A data quality report is generated after processing.

FR-03: Recruitment Database

The system must store normalized recruitment information in PostgreSQL.

Proposed database entities:

1. Candidates
2. Job Openings
3. Applications
4. Recruitment Sources
5. Assessments
6. Interviews
7. Hiring Outcomes
8. Import Batches

Database requirements:

- Use primary and foreign keys.
- Enforce appropriate data constraints.
- Avoid unnecessary duplication.
- Maintain timestamps.
- Support analytical SQL queries.

FR-04: Recruitment KPI Dashboard

The system must provide a centralized dashboard displaying recruitment performance.

Primary KPIs:

KPI| Description
Total Applications| Total valid applications received
Active Job Openings| Number of currently active positions
Candidates in Pipeline| Candidates currently progressing through recruitment
Interview Conversion Rate| Interviewed candidates / Applications
Selection Rate| Selected candidates / Applications
Offer Acceptance Rate| Accepted offers / Offers extended
Average Time to Hire| Average duration between application and hiring
Candidate Drop-off Rate| Candidates leaving the process / Eligible candidates entering it

Each KPI must include:

- Current value.
- Relevant reporting period.
- Comparison with the previous period where applicable.
- A clear calculation definition.

FR-05: Recruitment Funnel Analysis

The system must visualize candidate progression through recruitment stages.

Proposed recruitment stages:

1. Applied
2. Resume Screening
3. Assessment
4. Technical Interview
5. HR Interview
6. Offer Extended
7. Hired

Features:

- Display the number of candidates at each stage.
- Calculate stage-to-stage conversion rates.
- Identify the largest candidate drop-off.
- Compare funnels across different job openings.
- Filter by recruitment source and reporting period.

The funnel must use consistent cohort definitions to avoid misleading conversion calculations.

FR-06: Recruitment Channel Analysis

The platform must compare recruitment sources based on performance.

Example sources:

- LinkedIn
- Company Careers Page
- Employee Referrals
- Job Portals
- University Recruitment
- External Recruitment Agencies

Metrics:

- Total applications per source.
- Qualified application rate.
- Interview conversion rate.
- Selection rate.
- Hiring conversion rate.
- Average time to hire.
- Recruitment cost per hire, when cost data is available.

The system must allow recruiters to identify channels that produce high application volume but low hiring conversion.

FR-07: Assessment and Interview Analysis

The platform must analyze candidate assessment and interview outcomes.

Analysis dimensions:

- Average assessment scores.
- Score distributions.
- Assessment completion rates.
- Interview pass rates.
- Interview stage conversion.
- Assessment performance by job role.
- Relationship between assessment scores and subsequent interview outcomes.

The system should provide descriptive statistical analysis and correlation where appropriate.

It must not interpret correlation as proof of causation or treat assessment scores as definitive measures of candidate quality.

FR-08: Time-to-Hire Analysis

The platform must measure recruitment duration.

Required calculations:

- Application to first interview.
- Application to assessment completion.
- Interview-to-offer duration.
- Offer-to-acceptance duration.
- Total application-to-hire duration.

Visualizations:

- Average hiring duration.
- Median hiring duration.
- Hiring duration by job opening.
- Hiring duration by recruitment channel.
- Stage-wise processing delays.

Median values should be included because unusually long hiring processes can distort averages.

FR-09: Anomaly Detection

The platform must identify unusual patterns in recruitment data.

Examples:

- Sudden increases in candidate applications.
- Unusually high candidate rejection rates.
- Abnormally long recruitment stage durations.
- Unexpected assessment score distributions.
- Unusual changes in recruitment channel performance.

Implementation:

- Begin with rule-based thresholds and statistical methods.
- Use Isolation Forest or other suitable techniques as an optional extension.
- Generate anomaly records containing the affected metric, detected value, expected range and detection date.

Anomalies must be presented as items requiring investigation, not automatically classified as fraudulent or incorrect.

FR-10: Reporting and Export

Users must be able to generate recruitment performance reports.

Required reports:

1. Recruitment Overview Report.
2. Recruitment Funnel Report.
3. Channel Performance Report.
4. Assessment and Interview Report.
5. Hiring Efficiency Report.
6. Data Quality Report.

Export formats:

- CSV for analytical datasets.
- PDF for business reports.

Reports should include:

- Reporting period.
- Metric definitions.
- Key observations.
- Visualizations.
- Data limitations.

FR-11: Data Refresh and Pipeline Automation

The platform must support repeatable analytics processing.

Expected workflow:

1. Detect or receive new data.
2. Validate the incoming dataset.
3. Execute cleaning operations.
4. Update the database.
5. Recalculate analytical metrics.
6. Refresh dashboard data.
7. Record processing results.

The system must prevent duplicate ingestion when the same dataset is imported more than once.

---

6. Dashboard and User Interface Requirements

6.1 Dashboard Layout

The main dashboard should contain the following sections:

Section A: Overview

- Total Applications
- Active Openings
- Candidates Hired
- Average Time to Hire
- Selection Rate

Section B: Recruitment Funnel

- Stage-wise candidate distribution.
- Conversion percentages.
- Candidate drop-off visualization.

Section C: Recruitment Sources

- Applications by source.
- Hiring conversion by source.
- Source effectiveness comparison.

Section D: Assessment Analytics

- Assessment score distribution.
- Interview pass rates.
- Score-to-outcome relationship.

Section E: Hiring Efficiency

- Time-to-hire trends.
- Stage-wise processing duration.
- Job-wise hiring comparison.

Section F: Data Quality and Anomalies

- Missing records.
- Duplicate records.
- Invalid values.
- Unusual recruitment patterns.

6.2 Filters

The dashboard must support:

- Date range.
- Job opening.
- Department.
- Recruitment source.
- Recruitment stage.
- Candidate outcome.

All relevant dashboard visualizations should update when filters are applied.

6.3 UI Design Principles

- Clean and professional business dashboard.
- Clear KPI hierarchy.
- Consistent chart formatting.
- Readable labels and legends.
- Avoid unnecessary animations.
- Prioritize information density and usability.

---

7. Data Requirements

7.1 Proposed Dataset Structure

The initial dataset should simulate a medium-sized organization with multiple job openings and recruitment channels.

Recommended starting scale:

Dataset| Target Records
Candidates| 5,000
Job Openings| 30
Applications| 6,000
Assessments| 4,000
Interviews| 5,000
Recruitment Sources| 8
Hiring Outcomes| 6,000

These are development targets, not claims about actual recruitment volumes.

7.2 Candidate Dataset

Field| Type| Description
candidate_id| UUID| Unique candidate identifier
application_id| UUID| Application identifier
job_id| UUID| Associated job
application_date| Date| Application submission date
recruitment_source| String| Source of application
experience_years| Numeric| Candidate experience
assessment_score| Numeric| Assessment score
current_stage| String| Current recruitment stage
application_status| String| Application outcome
final_outcome| String| Hired, rejected, withdrawn, etc.

Additional interview and assessment records should be maintained in their own relational tables rather than duplicating all information in the candidate table.

7.3 Data Sources

The project may use:

- Publicly available recruitment datasets.
- Synthetic recruitment datasets.
- Manually generated supplementary data.

All synthetic records must be clearly labelled.

The system must not use real candidate personal information without appropriate authorization.

---

8. Technical Architecture

8.1 Proposed Technology Stack

Component| Technology| Purpose
Programming Language| Python| Main development language
Data Processing| Pandas, NumPy| Cleaning and transformation
Database| PostgreSQL| Structured storage
Query Language| SQL| Data retrieval and analysis
Visualization| Plotly| Interactive charts
Dashboard| Streamlit| Dashboard interface
Statistical Analysis| SciPy, Statsmodels| Statistical analysis
Anomaly Detection| Scikit-learn| Unusual pattern detection
Automation| Python scripts / Cron| Scheduled processing
Version Control| Git and GitHub| Project management
Deployment| Streamlit Community Cloud or equivalent| Application hosting

8.2 High-Level Architecture

Raw CSV / XLSX Data
↓
Data Ingestion Module
↓
Raw Data Storage
↓
Data Cleaning and Validation Pipeline
↓
PostgreSQL Database
↓
SQL Analytical Queries
↓
Python Analytics and KPI Computation
↓
Streamlit Dashboard
↓
Reports and Business Insights

8.3 Suggested Project Structure

talentscope/
│
├── data/
│   ├── raw/
│   ├── processed/
│   └── sample/
│
├── ingestion/
│   ├── import_data.py
│   └── file_validator.py
│
├── preprocessing/
│   ├── cleaning.py
│   ├── validation.py
│   └── transformations.py
│
├── database/
│   ├── schema.sql
│   ├── connection.py
│   └── queries.sql
│
├── analytics/
│   ├── recruitment_kpis.py
│   ├── funnel_analysis.py
│   ├── channel_analysis.py
│   ├── time_to_hire.py
│   └── anomaly_detection.py
│
├── dashboard/
│   ├── app.py
│   └── pages/
│
├── reports/
│
├── tests/
│
├── docs/
│
├── requirements.txt
├── README.md
└── .env.example

---

9. Non-Functional Requirements

NFR-01: Performance

- Dashboard should load within a reasonable timeframe on the target dataset.
- Analytical queries should use appropriate indexing.
- Data processing should support incremental imports where practical.

NFR-02: Reliability

- Failed imports must not corrupt existing records.
- Data processing failures must be logged.
- Database transactions must protect data consistency.
- Repeated imports must not create unintended duplicate records.

NFR-03: Security

- Database credentials must be stored in environment variables.
- Sensitive candidate information must not be exposed in public repositories.
- Access to uploaded datasets must be controlled.
- Public demonstrations should use synthetic or appropriately anonymized data.

NFR-04: Maintainability

- Code should be modular.
- Functions should have clear responsibilities.
- SQL queries should be organized and documented.
- Data transformations should be reproducible.

NFR-05: Usability

- Dashboard navigation should be straightforward.
- KPI definitions should be accessible.
- Invalid data should have understandable explanations.
- Charts should have meaningful titles and labels.

---

10. Success Metrics

The project will be considered successful when the following conditions are met:

Metric| Target
Dataset ingestion| CSV and XLSX supported
Data validation| All defined validation rules executed
Data quality reporting| Generated after each import
KPI calculations| All primary KPIs implemented
Dashboard| All six major analytical sections available
Filtering| All relevant filters operational
Reporting| CSV and PDF exports supported
Pipeline automation| Repeatable refresh workflow
Testing| Core transformation and KPI tests passing
Documentation| Setup, schema and metric definitions documented

The project should prioritize correctness and reproducibility over the number of charts or machine learning algorithms.

---

11. Development Roadmap

Phase 1: Research and Dataset Preparation

Duration: 2 days

- Research recruitment analytics metrics.
- Identify a suitable public dataset.
- Define the database schema.
- Understand the recruitment lifecycle.
- Prepare a data dictionary.

Deliverable: Dataset and data model specification.

Phase 2: Data Ingestion and Cleaning

Duration: 3 days

- Implement CSV and XLSX ingestion.
- Implement validation rules.
- Handle missing and duplicate values.
- Normalize categorical fields.
- Generate data quality reports.

Deliverable: Reproducible preprocessing pipeline.

Phase 3: Database and SQL Analytics

Duration: 2 days

- Implement PostgreSQL schema.
- Load cleaned datasets.
- Write analytical SQL queries.
- Verify KPI calculations.

Deliverable: Functional recruitment database and analytical query collection.

Phase 4: Exploratory Data Analysis

Duration: 2 days

- Analyze recruitment funnel.
- Evaluate recruitment channels.
- Examine assessment results.
- Analyze hiring duration.
- Identify meaningful patterns.

Deliverable: EDA notebook and findings report.

Phase 5: Dashboard Deve
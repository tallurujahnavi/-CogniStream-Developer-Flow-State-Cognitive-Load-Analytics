# Project Charter — CogniStream: Developer Flow-State & Cognitive Load Analytics

**Organization:** Infotact Solutions (Electronic City, Bengaluru)  
**Reference No.:** ITS/DA/2735  
**Intern:** Mogal Bushra Kousar (Data Associate L1. Intern — Data Analytics)  
**Project Duration:** 14 December 2026 – 14 January 2027 (4 Weeks)  
**Target Branch:** `bushra-dev`

---

## 1. Executive Summary & Problem Statement
Software engineers frequently experience productivity loss and burnout not from a lack of effort, but from **fragmented focus**, **excessive context switching**, and **sustained high cognitive load**. Traditional engineering metrics (lines of code, commit counts) fail to capture the mental effort and environmental friction behind software delivery.

**CogniStream** addresses this gap by analyzing developer workflow telemetry—IDE activity, meeting fragmentation, communication interruptions, and code-review latency—to quantify **Flow-State**, measure **Cognitive Load**, and surface **early burnout-risk signals** through predictive modeling and an interactive analytics dashboard.

---

## 2. Project Objectives
1. **Data Collection & Validation:** Ingest, clean, and validate multi-source developer telemetry datasets with strict schema and quality checks.
2. **Feature Engineering & KPI Design:** Derive interpretable behavioral metrics capturing deep-work windows, interruption density, and cognitive load.
3. **Exploratory Data Analysis (EDA):** Identify temporal flow patterns, team/role bottlenecks, and statistically significant drivers of cognitive overload.
4. **Predictive Modeling:** Train and evaluate classification/regression models to predict flow-state achievement and flag high cognitive-load / burnout risk.
5. **Interactive Dashboard & Reporting:** Build a Streamlit dashboard and deliver a formal Project Report, Model Evaluation Report, and Presentation (PPT).

---

## 3. Core KPIs & Metric Definitions

| KPI | Definition / Formula | Target / Healthy Benchmark |
|---|---|---|
| **Flow-State Index (FSI)** | Proportion of uninterrupted coding sessions lasting ≥ 45 minutes with low context-switching (`context_switches <= 2/hr`). | `>= 0.55` (55% of coding blocks) |
| **Cognitive Load Score (CLS)** | Composite normalized score (`0–100`) combining context switches, meeting fragmentation, PR review wait time, and build failures. | `< 60` (Moderate or Low load) |
| **Deep-Work Ratio (DWR)** | `ide_active_minutes / (ide_active_minutes + meeting_minutes + interruption_recovery_minutes)` | `>= 0.60` |
| **Context-Switch Penalty (CSP)** | Estimated recovery overhead (`~15–23 mins` per unplanned interruption or task switch). | `< 60 mins/day` |
| **Burnout Risk Index (BRI)** | Rolling 7-day weighted indicator of sustained `CLS >= 75`, after-hours activity, and low recovery proxy. | `< 0.35` (Low risk) |

---

## 4. Scope of Work & Deliverables
- **Source Code:** Modular Python pipeline (`src/`), EDA notebooks (`notebooks/`), unit tests (`tests/`), and Streamlit dashboard (`dashboard/app.py`).
- **Project Documentation:** Charter, data dictionary, architecture doc, and weekly mentor progress updates (`docs/`).
- **Model Evaluation Results:** Comparative benchmark report with ROC-AUC, F1-score, RMSE, and feature importance (`reports/model_evaluation_results.md`).
- **Project Report & Presentation:** Comprehensive final report and slide deck (`reports/`).
- **Final Demonstration:** Live walkthrough guide and reproducible execution pipeline.

---

## 5. Timeline & Milestones
- **Week 1 (14–20 Dec 2026):** Requirements, data ingestion, schema validation, cleaning, and feature engineering.
- **Week 2 (21–27 Dec 2026):** EDA, visualizations, workload segmentation, and statistical hypothesis testing.
- **Week 3 (28 Dec 2026 – 03 Jan 2027):** Predictive modeling, hyperparameter tuning, evaluation, and burnout-risk scoring.
- **Week 4 (04–14 Jan 2027):** Interactive Streamlit dashboard, final report, PPT deck, QA, and project demonstration.

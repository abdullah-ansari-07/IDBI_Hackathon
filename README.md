# MSME Credit Intelligence Platform

AI-powered Financial Health Score, default risk prediction, and loan eligibility engine for MSMEs — built for the IDB Innovate Hackathon (Problem Statement 3).

## What this is

Banks reject creditworthy MSMEs because they lack traditional financial documents. This platform aggregates alternate data (GST, UPI, AA-style bank data, EPFO-style payroll signals) into a single, explainable Financial Health Score, predicts default risk, estimates loan eligibility, and lets a lending officer ask an AI analyst *why* — grounded strictly in the business's actual computed metrics, never hallucinated.

## Architecture

```
Data sources (GST, UPI, AA, EPFO)
        ↓
Ingestion & normalization layer
        ↓
Scoring & ML engine (Health Score, Default Risk, Loan Eligibility)
        ↓
AI Analyst (Claude API) + What-If Simulator
        ↓
Dashboard UI (Streamlit)
        ↕
Database (SQLite)
```

See `data/schema.sql` for the full data model.

## Project structure

```
app/            Streamlit UI — pages and components
core/           Business logic — scoring, risk, eligibility, simulator, AI analyst
data/           Schema + synthetic dataset generator
models/         Trained model artifacts (gitignored, regenerate via core/risk/train.py)
tests/          Unit tests for core logic
```

## Setup

```bash
python3 -m venv venv
source venv/bin/activate          # Windows: venv\Scripts\activate
pip install -r requirements.txt

# Initialize the database
python3 -c "import sqlite3; conn = sqlite3.connect('data/msme.db'); conn.executescript(open('data/schema.sql').read())"

# Generate synthetic data (once Step 3 is built)
python3 data/synthetic/generate_dataset.py

# Run the app
streamlit run app/main.py
```

## Status

Build is following a staged plan (see `/docs` in conversation history / commit log for full step breakdown):

- [x] Step 1 — Requirements & architecture
- [x] Step 2 — Database design
- [ ] Step 3 — Synthetic dataset
- [ ] Step 4 — Health Score engine
- [ ] Step 5 — Default risk model (logistic regression → XGBoost upgrade path)
- [ ] Step 6 — Loan eligibility engine
- [ ] Step 7 — AI Analyst (Claude API)
- [ ] Step 8 — What-If Simulator
- [ ] Step 9 — Dashboard UI
- [ ] Step 10 — Deployment & demo script

## Key design decisions

- **Rule-based, weighted Health Score** (not ML) — explainability was an explicit judging criterion; every point on the score traces to a named factor.
- **Logistic regression first for default risk**, with an XGBoost upgrade path that reuses the same feature interface and explainer pattern (`LinearExplainer` → `TreeExplainer`).
- **Health scores stored as a time series** with an `is_simulated` flag, so the What-If Simulator reuses the exact same scoring function instead of needing separate logic.
- **AI Analyst is grounded, not freeform** — it only ever receives a structured JSON payload of already-computed metrics (score breakdown, risk, eligibility), so it can't invent numbers that don't match what's on screen.

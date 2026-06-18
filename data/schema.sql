-- MSME Credit Intelligence Platform — Database Schema (SQLite, Step 2 draft)
-- Designed so the data model maps 1:1 onto the Feature list in the hackathon brief.

PRAGMA foreign_keys = ON;

-- ============================================================
-- 1. Core business entity (Feature 1: Business Profile)
-- ============================================================
CREATE TABLE businesses (
    business_id         TEXT PRIMARY KEY,          -- UUID
    business_name       TEXT NOT NULL,
    industry_type        TEXT NOT NULL,             -- e.g. "Manufacturing", "Retail", "Services"
    years_in_operation   INTEGER NOT NULL,
    employee_count       INTEGER NOT NULL,
    annual_revenue        REAL NOT NULL,             -- in INR
    gst_compliance_pct    REAL NOT NULL,             -- 0-100
    created_at            TEXT DEFAULT (datetime('now')),
    updated_at            TEXT DEFAULT (datetime('now'))
);

-- ============================================================
-- 2. Monthly financial signals (drives Revenue Stability, Cash Flow, Growth Trend)
-- ============================================================
CREATE TABLE monthly_financials (
    record_id            INTEGER PRIMARY KEY AUTOINCREMENT,
    business_id           TEXT NOT NULL REFERENCES businesses(business_id) ON DELETE CASCADE,
    month                  TEXT NOT NULL,             -- 'YYYY-MM'
    revenue                REAL NOT NULL,
    upi_transaction_volume REAL NOT NULL,
    cash_inflow             REAL NOT NULL,
    cash_outflow            REAL NOT NULL,
    UNIQUE(business_id, month)
);

-- ============================================================
-- 3. Debt obligations (drives Debt Health)
-- ============================================================
CREATE TABLE debt_obligations (
    debt_id               INTEGER PRIMARY KEY AUTOINCREMENT,
    business_id            TEXT NOT NULL REFERENCES businesses(business_id) ON DELETE CASCADE,
    lender_name             TEXT,
    outstanding_amount       REAL NOT NULL,
    monthly_emi               REAL NOT NULL,
    interest_rate              REAL,
    status                      TEXT DEFAULT 'active'     -- active | closed | default
);

-- ============================================================
-- 4. Payroll signals (drives Payroll Stability — EPFO-like indicator)
-- ============================================================
CREATE TABLE payroll_records (
    record_id              INTEGER PRIMARY KEY AUTOINCREMENT,
    business_id              TEXT NOT NULL REFERENCES businesses(business_id) ON DELETE CASCADE,
    month                      TEXT NOT NULL,
    employees_paid              INTEGER NOT NULL,
    total_payroll_amount         REAL NOT NULL,
    payroll_delay_days            INTEGER DEFAULT 0          -- 0 = on time
);

-- ============================================================
-- 5. Computed Health Score snapshots (Feature 2)
-- Stored as a time series so trend + simulator can both reuse it
-- ============================================================
CREATE TABLE health_scores (
    score_id                 INTEGER PRIMARY KEY AUTOINCREMENT,
    business_id                TEXT NOT NULL REFERENCES businesses(business_id) ON DELETE CASCADE,
    computed_at                  TEXT DEFAULT (datetime('now')),
    overall_score                  REAL NOT NULL,              -- 0-100
    risk_grade                       TEXT NOT NULL,              -- Excellent/Very Good/Good/Moderate/High Risk
    revenue_stability_score           REAL NOT NULL,
    cash_flow_quality_score             REAL NOT NULL,
    compliance_score                     REAL NOT NULL,
    growth_trend_score                     REAL NOT NULL,
    debt_health_score                        REAL NOT NULL,
    payroll_stability_score                    REAL NOT NULL,
    is_simulated                                 INTEGER DEFAULT 0     -- 1 if from What-If Simulator, 0 if real
);

-- ============================================================
-- 6. Default Risk Predictions (Feature 3)
-- ============================================================
CREATE TABLE risk_predictions (
    prediction_id            INTEGER PRIMARY KEY AUTOINCREMENT,
    business_id                TEXT NOT NULL REFERENCES businesses(business_id) ON DELETE CASCADE,
    score_id                     INTEGER REFERENCES health_scores(score_id),
    computed_at                    TEXT DEFAULT (datetime('now')),
    probability_of_default           REAL NOT NULL,            -- 0-1
    risk_level                         TEXT NOT NULL,            -- Low/Medium/High
    recommended_action                   TEXT,
    feature_contributions                  TEXT                  -- JSON blob: SHAP/coef values per feature
);

-- ============================================================
-- 7. Loan Eligibility outputs (Feature 6)
-- ============================================================
CREATE TABLE loan_eligibility (
    eligibility_id           INTEGER PRIMARY KEY AUTOINCREMENT,
    business_id                TEXT NOT NULL REFERENCES businesses(business_id) ON DELETE CASCADE,
    score_id                     INTEGER REFERENCES health_scores(score_id),
    computed_at                    TEXT DEFAULT (datetime('now')),
    eligible_amount                  REAL NOT NULL,
    confidence_score                   REAL NOT NULL,           -- 0-100
    approval_probability                 REAL NOT NULL,         -- 0-1
    explanation                            TEXT                  -- short rationale string
);

-- ============================================================
-- 8. What-If Simulation runs (Feature 5)
-- Stores the delta inputs + resulting recalculated outputs together
-- ============================================================
CREATE TABLE simulations (
    simulation_id             INTEGER PRIMARY KEY AUTOINCREMENT,
    business_id                 TEXT NOT NULL REFERENCES businesses(business_id) ON DELETE CASCADE,
    created_at                    TEXT DEFAULT (datetime('now')),
    input_deltas                    TEXT NOT NULL,              -- JSON: {"revenue_pct": 10, "gst_pct": 5, ...}
    resulting_score_id                INTEGER REFERENCES health_scores(score_id),
    resulting_risk_id                   INTEGER REFERENCES risk_predictions(prediction_id),
    resulting_eligibility_id              INTEGER REFERENCES loan_eligibility(eligibility_id)
);

-- ============================================================
-- 9. AI Analyst conversation log (Feature 4)
-- Keeps a grounded audit trail of what context the AI was given
-- ============================================================
CREATE TABLE ai_analyst_queries (
    query_id                  INTEGER PRIMARY KEY AUTOINCREMENT,
    business_id                  TEXT NOT NULL REFERENCES businesses(business_id) ON DELETE CASCADE,
    asked_at                       TEXT DEFAULT (datetime('now')),
    user_question                    TEXT NOT NULL,
    grounding_context_json             TEXT NOT NULL,           -- exact JSON payload sent to Claude
    ai_response                          TEXT NOT NULL
);

-- Helpful indexes for dashboard queries
CREATE INDEX idx_monthly_financials_business ON monthly_financials(business_id);
CREATE INDEX idx_health_scores_business ON health_scores(business_id, computed_at);
CREATE INDEX idx_risk_predictions_business ON risk_predictions(business_id, computed_at);

"""
Health Score weights and risk-grade thresholds.

These are deliberately kept in one config module (not scattered as magic numbers)
so the methodology stays transparent and auditable — a judge or lender should be
able to look at exactly one file to understand how the score is computed.

Weight rationale (see commit message / README for full justification):
- Revenue Stability and Compliance kept at the hackathon brief's suggested weights,
  since multiple real-world MSME alternate-credit-scoring sources confirm GST
  compliance and revenue patterns as top-3 predictive signals.
- Cash Flow Quality bumped from 20% -> 22% because UPI/AA-sourced cash flow data
  is the most real-time, hardest-to-fake signal available, and several live
  Indian digital-lending models (ScoreMe, GST/AA-based underwriting engines)
  weight it at least as heavily as revenue.
- Growth Trend reduced from 15% -> 13% to fund that shift, since growth trend is
  noisier/more seasonal for small MSMEs and is partially already captured by
  revenue stability's trend component.
"""

HEALTH_SCORE_WEIGHTS = {
    "revenue_stability": 0.25,
    "cash_flow_quality": 0.22,
    "compliance": 0.20,
    "growth_trend": 0.13,
    "debt_health": 0.10,
    "payroll_stability": 0.10,
}

assert abs(sum(HEALTH_SCORE_WEIGHTS.values()) - 1.0) < 1e-9, "Weights must sum to 1.0"

# Risk grade bands, applied to the final 0-100 overall_score
RISK_GRADE_BANDS = [
    (90, 100, "Excellent"),
    (80, 89, "Very Good"),
    (70, 79, "Good"),
    (60, 69, "Moderate"),
    (0, 59, "High Risk"),
]


def grade_for_score(score: float) -> str:
    """Map a 0-100 score to its risk grade label."""
    for low, high, label in RISK_GRADE_BANDS:
        if low <= score <= high:
            return label
    raise ValueError(f"Score {score} out of expected 0-100 range")

"""
Data access layer for the MSME Credit Intelligence Platform.

Every read/write to SQLite goes through this module. Nothing else in the
codebase should open a raw sqlite3 connection or write inline SQL — this
keeps the schema as the single source of truth and makes it trivial to
swap SQLite -> PostgreSQL later (only this file changes).

Design choice: functions return plain dicts / lists of dicts rather than
sqlite3.Row objects directly, so callers (Streamlit pages, core scoring
functions, tests) never need to know anything about the DB layer.
"""

import json
import sqlite3
import uuid
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Optional

DB_PATH = Path(__file__).resolve().parent.parent / "data" / "msme.db"
SCHEMA_PATH = Path(__file__).resolve().parent.parent / "data" / "schema.sql"


def init_db(db_path: Path = DB_PATH, schema_path: Path = SCHEMA_PATH) -> None:
    """Create the database file from schema.sql if it doesn't already exist.

    Safe to call on every app startup — does nothing if the DB is already there.
    """
    if db_path.exists():
        return
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db_path)
    try:
        conn.executescript(schema_path.read_text())
        conn.commit()
    finally:
        conn.close()


@contextmanager
def get_connection(db_path: Path = DB_PATH):
    """Context-managed connection with row factory set for dict-like access."""
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def _row_to_dict(row: Optional[sqlite3.Row]) -> Optional[dict]:
    return dict(row) if row is not None else None


def _rows_to_list(rows: list[sqlite3.Row]) -> list[dict]:
    return [dict(r) for r in rows]


# ============================================================
# Businesses
# ============================================================

def create_business(conn: sqlite3.Connection, business: dict) -> str:
    """Insert a new business profile. Generates a UUID if business_id not supplied."""
    business_id = business.get("business_id") or str(uuid.uuid4())
    conn.execute(
        """
        INSERT INTO businesses
            (business_id, business_name, industry_type, years_in_operation,
             employee_count, annual_revenue, gst_compliance_pct)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        (
            business_id,
            business["business_name"],
            business["industry_type"],
            business["years_in_operation"],
            business["employee_count"],
            business["annual_revenue"],
            business["gst_compliance_pct"],
        ),
    )
    return business_id


def get_business(conn: sqlite3.Connection, business_id: str) -> Optional[dict]:
    row = conn.execute(
        "SELECT * FROM businesses WHERE business_id = ?", (business_id,)
    ).fetchone()
    return _row_to_dict(row)


def list_businesses(conn: sqlite3.Connection) -> list[dict]:
    rows = conn.execute("SELECT * FROM businesses ORDER BY business_name").fetchall()
    return _rows_to_list(rows)


# ============================================================
# Monthly financials
# ============================================================

def add_monthly_financial(conn: sqlite3.Connection, record: dict) -> int:
    cur = conn.execute(
        """
        INSERT INTO monthly_financials
            (business_id, month, revenue, upi_transaction_volume, cash_inflow, cash_outflow)
        VALUES (?, ?, ?, ?, ?, ?)
        ON CONFLICT(business_id, month) DO UPDATE SET
            revenue = excluded.revenue,
            upi_transaction_volume = excluded.upi_transaction_volume,
            cash_inflow = excluded.cash_inflow,
            cash_outflow = excluded.cash_outflow
        """,
        (
            record["business_id"],
            record["month"],
            record["revenue"],
            record["upi_transaction_volume"],
            record["cash_inflow"],
            record["cash_outflow"],
        ),
    )
    return cur.lastrowid


def get_monthly_financials(
    conn: sqlite3.Connection, business_id: str, limit_months: Optional[int] = None
) -> list[dict]:
    query = "SELECT * FROM monthly_financials WHERE business_id = ? ORDER BY month"
    rows = conn.execute(query, (business_id,)).fetchall()
    result = _rows_to_list(rows)
    if limit_months:
        result = result[-limit_months:]
    return result


# ============================================================
# Debt obligations
# ============================================================

def add_debt_obligation(conn: sqlite3.Connection, debt: dict) -> int:
    cur = conn.execute(
        """
        INSERT INTO debt_obligations
            (business_id, lender_name, outstanding_amount, monthly_emi, interest_rate, status)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (
            debt["business_id"],
            debt.get("lender_name"),
            debt["outstanding_amount"],
            debt["monthly_emi"],
            debt.get("interest_rate"),
            debt.get("status", "active"),
        ),
    )
    return cur.lastrowid


def get_debt_obligations(conn: sqlite3.Connection, business_id: str) -> list[dict]:
    rows = conn.execute(
        "SELECT * FROM debt_obligations WHERE business_id = ?", (business_id,)
    ).fetchall()
    return _rows_to_list(rows)


# ============================================================
# Payroll records
# ============================================================

def add_payroll_record(conn: sqlite3.Connection, record: dict) -> int:
    cur = conn.execute(
        """
        INSERT INTO payroll_records
            (business_id, month, employees_paid, total_payroll_amount, payroll_delay_days)
        VALUES (?, ?, ?, ?, ?)
        """,
        (
            record["business_id"],
            record["month"],
            record["employees_paid"],
            record["total_payroll_amount"],
            record.get("payroll_delay_days", 0),
        ),
    )
    return cur.lastrowid


def get_payroll_records(
    conn: sqlite3.Connection, business_id: str, limit_months: Optional[int] = None
) -> list[dict]:
    rows = conn.execute(
        "SELECT * FROM payroll_records WHERE business_id = ? ORDER BY month",
        (business_id,),
    ).fetchall()
    result = _rows_to_list(rows)
    if limit_months:
        result = result[-limit_months:]
    return result


# ============================================================
# Health scores
# ============================================================

def save_health_score(conn: sqlite3.Connection, score: dict) -> int:
    cur = conn.execute(
        """
        INSERT INTO health_scores
            (business_id, overall_score, risk_grade, revenue_stability_score,
             cash_flow_quality_score, compliance_score, growth_trend_score,
             debt_health_score, payroll_stability_score, is_simulated)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            score["business_id"],
            score["overall_score"],
            score["risk_grade"],
            score["revenue_stability_score"],
            score["cash_flow_quality_score"],
            score["compliance_score"],
            score["growth_trend_score"],
            score["debt_health_score"],
            score["payroll_stability_score"],
            int(score.get("is_simulated", False)),
        ),
    )
    return cur.lastrowid


def get_latest_health_score(
    conn: sqlite3.Connection, business_id: str, include_simulated: bool = False
) -> Optional[dict]:
    query = "SELECT * FROM health_scores WHERE business_id = ?"
    if not include_simulated:
        query += " AND is_simulated = 0"
    query += " ORDER BY computed_at DESC LIMIT 1"
    row = conn.execute(query, (business_id,)).fetchone()
    return _row_to_dict(row)


def get_health_score_history(conn: sqlite3.Connection, business_id: str) -> list[dict]:
    rows = conn.execute(
        """
        SELECT * FROM health_scores
        WHERE business_id = ? AND is_simulated = 0
        ORDER BY computed_at
        """,
        (business_id,),
    ).fetchall()
    return _rows_to_list(rows)


# ============================================================
# Risk predictions
# ============================================================

def save_risk_prediction(conn: sqlite3.Connection, prediction: dict) -> int:
    cur = conn.execute(
        """
        INSERT INTO risk_predictions
            (business_id, score_id, probability_of_default, risk_level,
             recommended_action, feature_contributions)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (
            prediction["business_id"],
            prediction.get("score_id"),
            prediction["probability_of_default"],
            prediction["risk_level"],
            prediction.get("recommended_action"),
            json.dumps(prediction.get("feature_contributions", {})),
        ),
    )
    return cur.lastrowid


def get_latest_risk_prediction(conn: sqlite3.Connection, business_id: str) -> Optional[dict]:
    row = conn.execute(
        """
        SELECT * FROM risk_predictions
        WHERE business_id = ?
        ORDER BY computed_at DESC LIMIT 1
        """,
        (business_id,),
    ).fetchone()
    result = _row_to_dict(row)
    if result and result.get("feature_contributions"):
        result["feature_contributions"] = json.loads(result["feature_contributions"])
    return result


# ============================================================
# Loan eligibility
# ============================================================

def save_loan_eligibility(conn: sqlite3.Connection, eligibility: dict) -> int:
    cur = conn.execute(
        """
        INSERT INTO loan_eligibility
            (business_id, score_id, eligible_amount, confidence_score,
             approval_probability, explanation)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (
            eligibility["business_id"],
            eligibility.get("score_id"),
            eligibility["eligible_amount"],
            eligibility["confidence_score"],
            eligibility["approval_probability"],
            eligibility.get("explanation"),
        ),
    )
    return cur.lastrowid


def get_latest_loan_eligibility(conn: sqlite3.Connection, business_id: str) -> Optional[dict]:
    row = conn.execute(
        """
        SELECT * FROM loan_eligibility
        WHERE business_id = ?
        ORDER BY computed_at DESC LIMIT 1
        """,
        (business_id,),
    ).fetchone()
    return _row_to_dict(row)


# ============================================================
# Simulations
# ============================================================

def save_simulation(conn: sqlite3.Connection, simulation: dict) -> int:
    cur = conn.execute(
        """
        INSERT INTO simulations
            (business_id, input_deltas, resulting_score_id,
             resulting_risk_id, resulting_eligibility_id)
        VALUES (?, ?, ?, ?, ?)
        """,
        (
            simulation["business_id"],
            json.dumps(simulation["input_deltas"]),
            simulation.get("resulting_score_id"),
            simulation.get("resulting_risk_id"),
            simulation.get("resulting_eligibility_id"),
        ),
    )
    return cur.lastrowid


def get_simulations(conn: sqlite3.Connection, business_id: str) -> list[dict]:
    rows = conn.execute(
        "SELECT * FROM simulations WHERE business_id = ? ORDER BY created_at DESC",
        (business_id,),
    ).fetchall()
    result = _rows_to_list(rows)
    for r in result:
        r["input_deltas"] = json.loads(r["input_deltas"])
    return result


# ============================================================
# AI analyst queries
# ============================================================

def save_ai_analyst_query(conn: sqlite3.Connection, query: dict) -> int:
    cur = conn.execute(
        """
        INSERT INTO ai_analyst_queries
            (business_id, user_question, grounding_context_json, ai_response)
        VALUES (?, ?, ?, ?)
        """,
        (
            query["business_id"],
            query["user_question"],
            json.dumps(query["grounding_context"]),
            query["ai_response"],
        ),
    )
    return cur.lastrowid


def get_ai_analyst_history(conn: sqlite3.Connection, business_id: str) -> list[dict]:
    rows = conn.execute(
        """
        SELECT * FROM ai_analyst_queries
        WHERE business_id = ?
        ORDER BY asked_at
        """,
        (business_id,),
    ).fetchall()
    result = _rows_to_list(rows)
    for r in result:
        r["grounding_context_json"] = json.loads(r["grounding_context_json"])
    return result

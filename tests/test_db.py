"""
Integration tests for core/db.py.

These run against a throwaway SQLite file (not the real msme.db), built fresh
from schema.sql for every test run, so they never pollute real data and always
reflect the current schema.
"""

import sqlite3
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core import db as db_module

SCHEMA_PATH = Path(__file__).resolve().parent.parent / "data" / "schema.sql"


def make_test_db() -> Path:
    tmp_path = Path(tempfile.mktemp(suffix=".db"))
    conn = sqlite3.connect(tmp_path)
    conn.executescript(SCHEMA_PATH.read_text())
    conn.commit()
    conn.close()
    return tmp_path


def test_create_and_get_business():
    test_db = make_test_db()
    with db_module.get_connection(test_db) as conn:
        business_id = db_module.create_business(
            conn,
            {
                "business_name": "Rao Textiles Pvt Ltd",
                "industry_type": "Manufacturing",
                "years_in_operation": 6,
                "employee_count": 24,
                "annual_revenue": 9_500_000,
                "gst_compliance_pct": 92.5,
            },
        )
    with db_module.get_connection(test_db) as conn:
        biz = db_module.get_business(conn, business_id)
    assert biz is not None
    assert biz["business_name"] == "Rao Textiles Pvt Ltd"
    assert biz["gst_compliance_pct"] == 92.5
    test_db.unlink()
    print("PASS: test_create_and_get_business")


def test_monthly_financials_upsert():
    test_db = make_test_db()
    with db_module.get_connection(test_db) as conn:
        business_id = db_module.create_business(
            conn,
            {
                "business_name": "Test Co",
                "industry_type": "Retail",
                "years_in_operation": 3,
                "employee_count": 5,
                "annual_revenue": 1_000_000,
                "gst_compliance_pct": 80.0,
            },
        )
        db_module.add_monthly_financial(
            conn,
            {
                "business_id": business_id,
                "month": "2026-01",
                "revenue": 80000,
                "upi_transaction_volume": 60000,
                "cash_inflow": 85000,
                "cash_outflow": 70000,
            },
        )
        # Upsert same month with different revenue -> should update, not duplicate
        db_module.add_monthly_financial(
            conn,
            {
                "business_id": business_id,
                "month": "2026-01",
                "revenue": 95000,
                "upi_transaction_volume": 60000,
                "cash_inflow": 85000,
                "cash_outflow": 70000,
            },
        )
    with db_module.get_connection(test_db) as conn:
        records = db_module.get_monthly_financials(conn, business_id)
    assert len(records) == 1, f"Expected 1 record after upsert, got {len(records)}"
    assert records[0]["revenue"] == 95000
    test_db.unlink()
    print("PASS: test_monthly_financials_upsert")


def test_health_score_history_excludes_simulated_by_default():
    test_db = make_test_db()
    with db_module.get_connection(test_db) as conn:
        business_id = db_module.create_business(
            conn,
            {
                "business_name": "Test Co 2",
                "industry_type": "Services",
                "years_in_operation": 4,
                "employee_count": 10,
                "annual_revenue": 2_000_000,
                "gst_compliance_pct": 88.0,
            },
        )
        base_score = {
            "business_id": business_id,
            "overall_score": 74.0,
            "risk_grade": "Good",
            "revenue_stability_score": 80,
            "cash_flow_quality_score": 70,
            "compliance_score": 90,
            "growth_trend_score": 55,
            "debt_health_score": 60,
            "payroll_stability_score": 75,
            "is_simulated": False,
        }
        db_module.save_health_score(conn, base_score)

        simulated_score = dict(base_score)
        simulated_score["overall_score"] = 81.0
        simulated_score["is_simulated"] = True
        db_module.save_health_score(conn, simulated_score)

    with db_module.get_connection(test_db) as conn:
        latest_real = db_module.get_latest_health_score(conn, business_id)
        latest_including_sim = db_module.get_latest_health_score(
            conn, business_id, include_simulated=True
        )
        history = db_module.get_health_score_history(conn, business_id)

    assert latest_real["overall_score"] == 74.0, "Real-only query should skip simulated row"
    assert latest_including_sim["overall_score"] == 81.0, "Should pick up the simulated row"
    assert len(history) == 1, "History should only contain non-simulated rows"
    test_db.unlink()
    print("PASS: test_health_score_history_excludes_simulated_by_default")


def test_risk_prediction_json_roundtrip():
    test_db = make_test_db()
    with db_module.get_connection(test_db) as conn:
        business_id = db_module.create_business(
            conn,
            {
                "business_name": "Test Co 3",
                "industry_type": "Manufacturing",
                "years_in_operation": 8,
                "employee_count": 40,
                "annual_revenue": 15_000_000,
                "gst_compliance_pct": 70.0,
            },
        )
        db_module.save_risk_prediction(
            conn,
            {
                "business_id": business_id,
                "probability_of_default": 0.082,
                "risk_level": "Low",
                "recommended_action": "Approve with standard terms",
                "feature_contributions": {"revenue_volatility": -0.12, "debt_burden": 0.05},
            },
        )
    with db_module.get_connection(test_db) as conn:
        pred = db_module.get_latest_risk_prediction(conn, business_id)
    assert pred["feature_contributions"]["revenue_volatility"] == -0.12
    assert isinstance(pred["feature_contributions"], dict)
    test_db.unlink()
    print("PASS: test_risk_prediction_json_roundtrip")


def test_foreign_key_cascade_delete():
    """If a business is deleted, its child records (financials, scores) should cascade-delete."""
    test_db = make_test_db()
    with db_module.get_connection(test_db) as conn:
        business_id = db_module.create_business(
            conn,
            {
                "business_name": "Cascade Test Co",
                "industry_type": "Retail",
                "years_in_operation": 2,
                "employee_count": 3,
                "annual_revenue": 500000,
                "gst_compliance_pct": 60.0,
            },
        )
        db_module.add_monthly_financial(
            conn,
            {
                "business_id": business_id,
                "month": "2026-01",
                "revenue": 40000,
                "upi_transaction_volume": 30000,
                "cash_inflow": 42000,
                "cash_outflow": 38000,
            },
        )
        conn.execute("DELETE FROM businesses WHERE business_id = ?", (business_id,))
    with db_module.get_connection(test_db) as conn:
        remaining = db_module.get_monthly_financials(conn, business_id)
    assert remaining == [], "Cascade delete should have removed child financial records"
    test_db.unlink()
    print("PASS: test_foreign_key_cascade_delete")


if __name__ == "__main__":
    test_create_and_get_business()
    test_monthly_financials_upsert()
    test_health_score_history_excludes_simulated_by_default()
    test_risk_prediction_json_roundtrip()
    test_foreign_key_cascade_delete()
    print("\nAll db.py integration tests passed.")

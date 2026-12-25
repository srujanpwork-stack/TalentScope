"""Unit tests for analytical helper transformations."""

from datetime import date

from preprocessing.transformations import build_filter_clauses, compute_previous_period, pct_change, safe_rate


def test_safe_rate_and_pct_change():
    assert safe_rate(25, 100) == 25.0
    assert safe_rate(5, 0) == 0.0
    assert pct_change(120, 100) == 20.0
    assert pct_change(80, 100) == -20.0
    assert pct_change(10, 0) == 100.0


def test_compute_previous_period():
    cs, ce, ps, pe = compute_previous_period(date(2026, 4, 1), date(2026, 4, 30))
    assert (ce - cs).days == 29
    assert pe == date(2026, 3, 31)
    assert (pe - ps).days == 29


def test_build_filter_clauses():
    sql, params = build_filter_clauses(
        {"department": "Engineering", "source": "LinkedIn", "stage": "all"}
    )
    assert "j.department = :department" in sql
    assert "rs.source_name = :source_name" in sql
    assert "stage" not in params
    assert params["department"] == "Engineering"


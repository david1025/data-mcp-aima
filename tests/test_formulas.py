from datetime import date
from decimal import Decimal, localcontext

import pytest

from wealth_mcp.formulas import annualized_nav_return, financial_decimal, max_drawdown, period_return


def test_annualized_matches_existing_initial_flag_rule():
    assert annualized_nav_return("1", "1.01", "1", "2026-11-01", "2026-11-01", is_initial=None) is None
    assert annualized_nav_return("1", "1.01", "1", "2026-11-01", "2026-11-01", is_initial=0) is None
    assert annualized_nav_return("1", "1.01", "1", "2026-11-01", "2026-11-01", is_initial=1) == Decimal("365")
    assert annualized_nav_return("1", "1.01", "0", "2026-11-01", "2026-11-02", is_initial=0) is None


def test_float_is_rejected():
    with pytest.raises(ValueError):
        financial_decimal(0.1)


def test_drawdown_uses_accumulated_nav_without_filling_gaps():
    result = max_drawdown([
        {"date": date(2025, 12, 29), "accumulated": "1.00"},
        {"date": "2026-01-02", "accumulated": "1.10"},
        {"date": "2026-01-05", "accumulated": "1.05"},
    ])
    assert result["status"] == "ok"
    with localcontext() as context:
        context.prec = 80
        expected = (Decimal("1.05") - Decimal("1.10")) / Decimal("1.10")
    assert result["drawdown"] == expected
    assert result["peak_date"].isoformat() == "2026-01-02"
    assert result["trough_date"].isoformat() == "2026-01-05"


def test_drawdown_conflict_and_missing():
    assert max_drawdown([])["status"] == "missing"
    assert max_drawdown([
        {"date": "2026-06-01", "accumulated": "1.00"},
        {"date": "2026-06-01", "accumulated": "1.20"},
    ])["status"] == "conflict"
    assert max_drawdown([{"date": "2026-06-01", "accumulated": None}])["status"] == "missing"


def test_period_return_records_actual_days():
    result = period_return("1.00", "1.05", "1.00", "2025-12-29", "2026-01-05", is_initial=1)
    assert result["days"] == 8
    assert result["period_return"] == Decimal("0.05")

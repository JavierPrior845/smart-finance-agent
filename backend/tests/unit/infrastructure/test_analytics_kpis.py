from decimal import Decimal
from unittest.mock import AsyncMock, MagicMock
import pytest

from src.infrastructure.adapters.db.repositories.analytics_repository import AnalyticsRepository


def _scalar_result(value):
    res = MagicMock()
    res.scalar_one_or_none.return_value = value
    return res


def _scalars_all_result(items):
    res = MagicMock()
    scalars = MagicMock()
    scalars.all.return_value = items
    res.scalars.return_value = scalars
    return res


@pytest.mark.asyncio
async def test_get_kpis_handles_decimal_income_with_zero_expenses():
    """Regression test: PostgreSQL returns Decimal for SUM(amount), while empty SUM
    falls back to float 0.0. Mixing Decimal and float in savings_rate caused TypeError."""
    session = AsyncMock()
    session.execute.side_effect = [
        _scalar_result(Decimal("5000.00")),  # liquid_net_worth
        _scalars_all_result([]),             # active_assets (OPEN)
        _scalar_result(Decimal("2000.00")),  # monthly_income (Decimal)
        _scalar_result(None),                # monthly_expenses (no expenses yet -> None)
        _scalar_result(Decimal("1800.00")),  # prev_income
        _scalar_result(Decimal("-900.00")),  # prev_expenses
        _scalar_result(None),                # target_savings_rate setting
    ]

    repo = AnalyticsRepository(session)
    kpis = await repo.get_kpis()

    assert kpis["net_worth"] == 5000.0
    assert kpis["monthly_income"] == 2000.0
    assert kpis["monthly_expenses"] == 0.0
    assert kpis["savings_rate"] == 100.0
    assert kpis["target_savings_rate"] == 50.0
    assert kpis["income_trend"] == pytest.approx(((2000.0 - 1800.0) / 1800.0) * 100)
    assert kpis["expenses_trend"] == pytest.approx(-100.0)


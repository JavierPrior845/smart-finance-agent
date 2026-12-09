import pytest
from unittest.mock import AsyncMock, patch

from src.client.http_client import http_client
from src.models.account import TransferAccountsInput, AdjustAccountBalanceInput
from src.models.transaction import (
    CreateTransactionInput,
    UpdateTransactionInput,
    ListTransactionsInput,
    ConfirmPendingTransactionInput,
)
from src.models.analytics import MonthlyReportInput
from src.models.investment import BuyMoreInvestmentInput, SellInvestmentInput
from src.services.account_service import account_service
from src.services.budget_service import budget_service
from src.services.analytics_service import analytics_service
from src.services.transaction_service import transaction_service
from src.services.investment_service import investment_service


MOCK_ACCOUNTS = [
    {
        "id": "a9db9681-41db-4f0d-bc5d-fad3ee8f24ab",
        "name": "Cuenta Principal",
        "account_type": "BANK",
        "current_balance": 3316.09,
        "initial_balance": 2500.0,
        "currency": "EUR",
        "is_main": True,
        "is_active": True,
    },
    {
        "id": "56ac2fb5-0213-49b4-ae7e-9d7990754db2",
        "name": "Bitvavo",
        "account_type": "WALLET",
        "current_balance": 0.0,
        "initial_balance": 0.0,
        "currency": "EUR",
        "is_main": False,
        "is_active": True,
    },
    {
        "id": "5399798e-f79f-4d3d-be5e-31bac19ac1fc",
        "name": "Revolut",
        "account_type": "BANK",
        "current_balance": 850.95,
        "initial_balance": 0.0,
        "currency": "EUR",
        "is_main": False,
        "is_active": True,
    },
]

MOCK_CATEGORIES = [
    {"id": "cat-ocio", "name": "Ocio", "type": "EXPENSE", "is_active": True, "is_budgetable": True},
    {"id": "cat-freelance", "name": "Webs Freelance", "type": "INCOME", "is_active": True, "is_budgetable": True},
    {"id": "cat-inv", "name": "Inversiones", "type": "INVESTMENT", "is_active": True, "is_budgetable": True},
]

MOCK_ASSETS = [
    {
        "id": "asset-btc",
        "name": "Bitcoin",
        "ticker": "BTC-EUR",
        "asset_type": "CRYPTO",
        "broker": "Bitvavo",
        "entry_date": "2026-10-30T09:22:55+00:00",
        "invested_amount": 463.01,
        "units_qty": 0.00891678,
        "average_buy_price": 51925.6952,
        "status": "OPEN",
        "withdrawn_amount": 0.0,
        "realized_pnl": 0.0,
    }
]


@pytest.mark.asyncio
async def test_accounts_read_current_balance_and_account_type():
    with patch.object(http_client, "get", new=AsyncMock(return_value=MOCK_ACCOUNTS)):
        summary = await account_service.list_accounts()
        assert summary.accounts_count == 3
        assert summary.total_balance == 4167.04
        assert summary.accounts[0].type == "BANK"
        assert summary.accounts[0].is_main is True

        default_acc = await account_service.get_default_account()
        assert default_acc is not None
        assert default_acc.name == "Cuenta Principal"


@pytest.mark.asyncio
async def test_account_transfer_and_balance_adjust():
    with patch.object(http_client, "get", new=AsyncMock(return_value=MOCK_ACCOUNTS)), \
         patch.object(http_client, "post", new=AsyncMock(return_value={"current_balance": 300.0})) as mock_post:

        adj = await account_service.adjust_balance(
            AdjustAccountBalanceInput(account_name="Bitvavo", amount=300.0, mode="ADD")
        )
        assert adj["account_name"] == "Bitvavo"
        assert adj["new_balance"] == 300.0
        mock_post.assert_called_with(
            "/accounts/56ac2fb5-0213-49b4-ae7e-9d7990754db2/balance",
            json_data={"amount": 300.0, "mode": "ADD", "description": "Ajuste de saldo"},
        )

        tr = await account_service.transfer_between_accounts(
            TransferAccountsInput(
                source_account_name="Principal",
                destination_account_name="Revolut",
                amount=150.0,
            )
        )
        assert tr["amount"] == 150.0


@pytest.mark.asyncio
async def test_budget_status_passes_month_year_and_separates_goals():
    mock_budgets = [
        {
            "category_id": "cat-ocio",
            "category_name": "Ocio",
            "category_type": "EXPENSE",
            "monthly_limit": 200.0,
            "spent": 118.70,
        },
        {
            "category_id": "cat-freelance",
            "category_name": "Webs Freelance",
            "category_type": "INCOME",
            "monthly_limit": 1000.0,
            "spent": 400.0,
        },
    ]
    with patch.object(http_client, "get", new=AsyncMock(return_value=mock_budgets)) as mock_get:
        overview = await budget_service.get_budget_status(month=12, year=2026)
        mock_get.assert_called_once_with("/budgets", params={"month": 12, "year": 2026})
        assert overview.total_budgeted == 200.0
        assert overview.total_spent == 118.70
        assert len(overview.budgets) == 1
        assert len(overview.goals) == 1
        assert overview.goals[0].category_name == "Webs Freelance"


@pytest.mark.asyncio
async def test_monthly_report_handles_negative_expense_amounts_correctly():
    mock_tx_page = {
        "total": 3,
        "items": [
            {"id": "1", "type": "INCOME", "amount": 1473.00, "category_id": "cat-freelance", "is_anomalous": False},
            {"id": "2", "type": "EXPENSE", "amount": -150.00, "category_id": "cat-ocio", "is_anomalous": False},
            {"id": "3", "type": "INVESTMENT_OUTFLOW", "amount": -100.00, "category_id": "cat-inv", "is_anomalous": False},
        ],
    }

    async def route_get(path, params=None):
        if path == "/transactions":
            return mock_tx_page
        if path == "/categories":
            return MOCK_CATEGORIES
        raise AssertionError(f"Unexpected GET {path}")

    with patch.object(http_client, "get", new=AsyncMock(side_effect=route_get)):
        report = await analytics_service.get_monthly_report(MonthlyReportInput(year=2026, month=11))
        assert report.total_income == 1473.00
        assert report.total_expenses == 150.00
        assert report.net_savings == 1323.00
        assert report.total_invested == 100.00
        assert report.top_categories[0].percentage == 100.0


@pytest.mark.asyncio
async def test_transaction_create_cross_type_category_confirm_and_update():
    created_resp = {
        "id": "tx-123",
        "type": "EXPENSE",
        "amount": -12.99,
        "description": "Curso",
        "transaction_date": "2026-12-08T12:00:00+00:00",
        "category_id": "cat-freelance",
        "is_anomalous": False,
    }

    async def route_get(path, params=None):
        if path == "/accounts":
            return MOCK_ACCOUNTS
        if path == "/categories":
            return MOCK_CATEGORIES
        if path == "/transactions/pending":
            return [
                {
                    "id": "draft-1",
                    "amount": 9.50,
                    "type": "EXPENSE",
                    "description": "Café",
                    "category_name": "Ocio",
                    "account_name": "Revolut",
                }
            ]
        raise AssertionError(f"Unexpected GET {path}")

    with patch.object(http_client, "get", new=AsyncMock(side_effect=route_get)), \
         patch.object(http_client, "post", new=AsyncMock(return_value=created_resp)) as mock_post, \
         patch.object(http_client, "put", new=AsyncMock(return_value=created_resp)) as mock_put:

        res = await transaction_service.create_transaction(
            CreateTransactionInput(
                amount=12.99,
                description="Curso",
                is_income=False,
                category_name="Webs Freelance",
                date="2026-12-08",
            )
        )
        assert res["success"] is True
        sent_payload = mock_post.call_args.kwargs["json_data"]
        assert sent_payload["category_id"] == "cat-freelance"
        assert sent_payload["account_id"] == "a9db9681-41db-4f0d-bc5d-fad3ee8f24ab"

        # Confirm pending draft without re-sending amount/description (must auto-fill from draft)
        conf = await transaction_service.confirm_pending_transaction(
            ConfirmPendingTransactionInput(transaction_id="draft-1")
        )
        assert conf["success"] is True
        conf_payload = mock_post.call_args.kwargs["json_data"]
        assert conf_payload["amount"] == 9.50
        assert conf_payload["description"] == "Café"
        assert conf_payload["category_id"] == "cat-ocio"
        assert conf_payload["account_id"] == "5399798e-f79f-4d3d-be5e-31bac19ac1fc"

        upd = await transaction_service.update_transaction(
            UpdateTransactionInput(transaction_id="tx-123", amount=15.00, account_name="Revolut")
        )
        assert upd["success"] is True
        assert mock_put.call_args.kwargs["json_data"]["account_id"] == "5399798e-f79f-4d3d-be5e-31bac19ac1fc"


@pytest.mark.asyncio
async def test_investment_dca_buy_and_sell_compute_prices_cleanly():
    updated_btc = {
        **MOCK_ASSETS[0],
        "invested_amount": 513.01,
        "units_qty": 0.00991678,
        "average_buy_price": 51731.51,
        "realized_pnl": 12.40,
    }

    async def route_get(path, params=None):
        if path == "/investments":
            return MOCK_ASSETS
        if path == "/accounts":
            return MOCK_ACCOUNTS
        raise AssertionError(f"Unexpected GET {path}")

    with patch.object(http_client, "get", new=AsyncMock(side_effect=route_get)), \
         patch.object(http_client, "post", new=AsyncMock(return_value=updated_btc)) as mock_post:

        res = await investment_service.buy_more(
            BuyMoreInvestmentInput(
                asset_query="BTC",
                total_amount=50.0,
                units=0.001,
                source_account_name="Bitvavo",
            )
        )
        assert res["cost"] == 50.0
        assert res["account_name"] == "Bitvavo"
        sent = mock_post.call_args.kwargs["json_data"]
        assert sent["units"] == 0.001
        assert sent["unit_price"] == 50000.0
        assert sent["source_account_id"] == "56ac2fb5-0213-49b4-ae7e-9d7990754db2"

        sell_res = await investment_service.sell_units(
            SellInvestmentInput(
                asset_query="Bitcoin",
                sell_all=True,
                total_amount=400.0,
                destination_account_name="Bitvavo",
            )
        )
        assert sell_res["revenue"] == 400.0
        assert sell_res["account_name"] == "Bitvavo"

from datetime import datetime, timezone
from typing import List, Optional, Dict, Any
from src.client.http_client import http_client
from src.models.account import (
    AccountDTO,
    AccountsSummaryDTO,
    CreateAccountInput,
    TransferAccountsInput,
    AdjustAccountBalanceInput,
)


class AccountService:
    """Business service for accounts management, transfers and balance adjustments."""

    async def list_accounts(self) -> AccountsSummaryDTO:
        """Retrieves all active accounts and calculates total liquid balance."""
        data = await http_client.get("/accounts")
        accounts: List[AccountDTO] = []
        total_balance = 0.0

        for item in data:
            if not item.get("is_active", True):
                continue
            balance = float(item.get("current_balance", item.get("balance", 0.0)))
            acc = AccountDTO(
                id=str(item.get("id")),
                name=item.get("name", "Sin nombre"),
                type=str(item.get("account_type") or item.get("type") or "BANK"),
                balance=round(balance, 2),
                initial_balance=float(item.get("initial_balance", 0.0)),
                currency=item.get("currency", "EUR"),
                is_main=bool(item.get("is_main", False)),
                is_active=bool(item.get("is_active", True)),
            )
            accounts.append(acc)
            total_balance += acc.balance

        return AccountsSummaryDTO(
            total_balance=round(total_balance, 2),
            currency="EUR",
            accounts_count=len(accounts),
            accounts=accounts,
        )

    async def find_account_by_name(self, name: str) -> Optional[AccountDTO]:
        """Case-insensitive exact or partial search for an account by name."""
        summary = await self.list_accounts()
        target = name.strip().lower()

        for acc in summary.accounts:
            if acc.name.lower() == target:
                return acc

        for acc in summary.accounts:
            if target in acc.name.lower() or acc.name.lower() in target:
                return acc

        return None

    async def require_account_by_name(self, name: str) -> AccountDTO:
        """Finds an account by friendly name or raises a descriptive error with available names."""
        acc = await self.find_account_by_name(name)
        if not acc:
            summary = await self.list_accounts()
            available = ", ".join(f"'{a.name}'" for a in summary.accounts)
            raise ValueError(
                f"No se encontró ninguna cuenta con el nombre '{name}'. Cuentas disponibles: {available}"
            )
        return acc

    async def get_default_account(self) -> Optional[AccountDTO]:
        """Gets default primary account (is_main=True), fallback by name heuristic or first active."""
        summary = await self.list_accounts()
        if not summary.accounts:
            return None

        for acc in summary.accounts:
            if acc.is_main:
                return acc

        for acc in summary.accounts:
            name_lower = acc.name.lower()
            if any(k in name_lower for k in ("principal", "corriente", "nómina", "nomina", "checking")):
                return acc

        return summary.accounts[0]

    async def create_account(self, input_data: CreateAccountInput) -> AccountDTO:
        """Creates a new financial account, optionally funded from an existing account."""
        source_account_id: Optional[str] = None
        if input_data.source_account_name:
            src = await self.require_account_by_name(input_data.source_account_name)
            source_account_id = src.id

        payload: Dict[str, Any] = {
            "name": input_data.name.strip(),
            "account_type": input_data.account_type.upper(),
            "currency": input_data.currency.upper(),
            "initial_balance": float(input_data.initial_balance),
            "is_main": input_data.is_main,
            "source_account_id": source_account_id,
        }
        created = await http_client.post("/accounts", json_data=payload)
        return AccountDTO(
            id=str(created.get("id")),
            name=created.get("name", input_data.name),
            type=str(created.get("account_type", input_data.account_type)),
            balance=round(float(created.get("current_balance", input_data.initial_balance)), 2),
            initial_balance=float(created.get("initial_balance", input_data.initial_balance)),
            currency=created.get("currency", "EUR"),
            is_main=bool(created.get("is_main", input_data.is_main)),
            is_active=bool(created.get("is_active", True)),
        )

    async def transfer_between_accounts(self, input_data: TransferAccountsInput) -> Dict[str, Any]:
        """Transfers funds neutrally between two accounts (supports historical date if provided)."""
        src = await self.require_account_by_name(input_data.source_account_name)
        dst = await self.require_account_by_name(input_data.destination_account_name)

        if src.id == dst.id:
            raise ValueError(f"La cuenta origen y destino son la misma ('{src.name}').")

        desc = (input_data.description or f"Traspaso a {dst.name}").strip()

        if input_data.date:
            try:
                dt = datetime.strptime(input_data.date.strip(), "%Y-%m-%d")
                tx_date = dt.replace(hour=12, minute=0, second=0, tzinfo=timezone.utc).isoformat()
            except ValueError:
                raise ValueError(f"Formato de fecha inválido '{input_data.date}'. Usa YYYY-MM-DD.")

            await http_client.post(
                "/transactions",
                json_data={
                    "account_id": src.id,
                    "destination_account_id": dst.id,
                    "type": "TRANSFER",
                    "amount": float(input_data.amount),
                    "currency": "EUR",
                    "description": desc,
                    "source": "mcp",
                    "transaction_date": tx_date,
                },
            )
        else:
            await http_client.post(
                "/accounts/transfer",
                json_data={
                    "source_account_id": src.id,
                    "destination_account_id": dst.id,
                    "amount": float(input_data.amount),
                    "description": desc,
                },
            )

        updated_src = await self.require_account_by_name(src.name)
        updated_dst = await self.require_account_by_name(dst.name)

        return {
            "source_name": updated_src.name,
            "source_balance": updated_src.balance,
            "destination_name": updated_dst.name,
            "destination_balance": updated_dst.balance,
            "amount": float(input_data.amount),
        }

    async def adjust_balance(self, input_data: AdjustAccountBalanceInput) -> Dict[str, Any]:
        """Adjusts an account's balance directly ('SET', 'ADD', or 'SUBTRACT') without creating expense/income."""
        acc = await self.require_account_by_name(input_data.account_name)
        previous_balance = acc.balance

        updated = await http_client.post(
            f"/accounts/{acc.id}/balance",
            json_data={
                "amount": float(input_data.amount),
                "mode": input_data.mode.upper(),
                "description": (input_data.description or "Ajuste de saldo").strip(),
            },
        )
        new_balance = round(float(updated.get("current_balance", acc.balance)), 2)
        return {
            "account_name": acc.name,
            "previous_balance": previous_balance,
            "new_balance": new_balance,
            "mode": input_data.mode.upper(),
            "amount": float(input_data.amount),
        }


account_service = AccountService()

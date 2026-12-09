from typing import List, Optional
from src.client.http_client import http_client
from src.models.account import AccountDTO, AccountsSummaryDTO


class AccountService:
    """Business service for accounts management."""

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


account_service = AccountService()

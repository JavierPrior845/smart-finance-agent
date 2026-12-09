from datetime import datetime, timezone
from typing import List, Optional, Dict, Any
from src.client.http_client import http_client
from src.services.account_service import account_service
from src.services.category_service import category_service
from src.models.transaction import (
    CreateTransactionInput,
    UpdateTransactionInput,
    ListTransactionsInput,
    ConfirmPendingTransactionInput,
    TransactionDTO,
    PendingTransactionDTO,
)


class TransactionService:
    """Business service for transactions orchestration."""

    @staticmethod
    def _parse_iso_date(date_str: Optional[str]) -> str:
        if not date_str:
            return datetime.now(timezone.utc).isoformat()
        try:
            dt = datetime.strptime(date_str.strip(), "%Y-%m-%d")
            return dt.replace(hour=12, minute=0, second=0, tzinfo=timezone.utc).isoformat()
        except ValueError:
            raise ValueError(f"Formato de fecha inválido '{date_str}'. Debe ser YYYY-MM-DD.")

    async def create_transaction(self, input_data: CreateTransactionInput) -> Dict[str, Any]:
        """Creates an expense or income transaction with smart resolution of account and category names."""
        # 1. Resolve Account
        account_id: Optional[str] = None
        account_name_resolved: str = "Cuenta Principal"

        if input_data.account_name:
            account = await account_service.find_account_by_name(input_data.account_name)
            if not account:
                summary = await account_service.list_accounts()
                available = ", ".join([f"'{a.name}'" for a in summary.accounts])
                raise ValueError(
                    f"No se encontró ninguna cuenta con el nombre '{input_data.account_name}'. "
                    f"Cuentas disponibles: {available}"
                )
            account_id = account.id
            account_name_resolved = account.name
        else:
            default_acc = await account_service.get_default_account()
            if default_acc:
                account_id = default_acc.id
                account_name_resolved = default_acc.name

        # 2. Resolve Category (supports cross-type net-flow categories like an expense in 'Webs Freelance')
        category_id: Optional[str] = None
        category_name_resolved: str = "Otros (por defecto)"

        if input_data.category_name:
            expected_type = "income" if input_data.is_income else "expense"
            category = await category_service.find_category_by_name(
                input_data.category_name, cat_type=expected_type
            )
            if not category:
                all_cats = await category_service.list_categories()
                available_cats = ", ".join([f"'{c.name}'" for c in all_cats])
                raise ValueError(
                    f"No se encontró la categoría '{input_data.category_name}'. "
                    f"Categorías disponibles: {available_cats}"
                )
            category_id = category.id
            category_name_resolved = category.name

        # 3. Resolve Date
        transaction_date = self._parse_iso_date(input_data.date)

        # 4. Prepare payload for FastAPI
        tx_type = "INCOME" if input_data.is_income else "EXPENSE"
        payload = {
            "account_id": account_id,
            "type": tx_type,
            "amount": float(input_data.amount),
            "currency": "EUR",
            "description": input_data.description.strip(),
            "category_id": category_id,
            "source": "mcp",
            "transaction_date": transaction_date,
        }

        created = await http_client.post("/transactions", json_data=payload)

        return {
            "success": True,
            "message": (
                f"Transacción registrada con éxito (ID: {created.get('id')}): "
                f"{tx_type} de {input_data.amount:.2f}€ en '{input_data.description}' "
                f"| Cuenta: '{account_name_resolved}' | Categoría: '{category_name_resolved}'."
            ),
            "transaction": {
                "id": str(created.get("id")),
                "type": tx_type,
                "amount": float(created.get("amount", 0.0)),
                "description": created.get("description"),
                "date": str(created.get("transaction_date", ""))[:10],
                "category_id": created.get("category_id"),
                "is_anomalous": created.get("is_anomalous", False),
            },
        }

    async def list_transactions(self, input_data: ListTransactionsInput) -> Dict[str, Any]:
        """Lists transactions with server-side and client-side filtering plus human-readable names."""
        categories = await category_service.list_categories()
        accounts_summary = await account_service.list_accounts()
        cat_map = {c.id: c.name for c in categories}
        acc_map = {a.id: a.name for a in accounts_summary.accounts}

        params: Dict[str, Any] = {}
        if input_data.search:
            params["search"] = input_data.search.strip()
        if input_data.month:
            params["month"] = input_data.month
        if input_data.year:
            params["year"] = input_data.year

        if input_data.category_name:
            cat = await category_service.find_category_by_name(input_data.category_name)
            if not cat:
                return {"total": 0, "returned_count": 0, "transactions": []}
            params["category_id"] = cat.id

        target_account_id: Optional[str] = None
        if input_data.account_name:
            acc = await account_service.find_account_by_name(input_data.account_name)
            if not acc:
                return {"total": 0, "returned_count": 0, "transactions": []}
            target_account_id = acc.id

        needs_client_filter = bool(target_account_id or input_data.start_date or input_data.end_date)

        matched_items: List[Dict[str, Any]] = []
        offset = 0
        page_size = 100 if needs_client_filter else input_data.limit
        api_total = 0

        while True:
            page_params = {**params, "limit": page_size, "offset": offset}
            response_data = await http_client.get("/transactions", params=page_params)
            raw_items = response_data.get("items", [])
            api_total = int(response_data.get("total", len(raw_items)))

            for item in raw_items:
                tx_date = str(item.get("transaction_date", ""))[:10]
                if target_account_id:
                    acc_match = (
                        str(item.get("account_id") or "") == target_account_id
                        or str(item.get("destination_account_id") or "") == target_account_id
                    )
                    if not acc_match:
                        continue
                if input_data.start_date and tx_date < input_data.start_date.strip():
                    continue
                if input_data.end_date and tx_date > input_data.end_date.strip():
                    continue
                matched_items.append(item)
                if len(matched_items) >= input_data.limit:
                    break

            offset += len(raw_items)
            if not needs_client_filter or len(matched_items) >= input_data.limit or not raw_items or offset >= api_total:
                break

        transactions: List[TransactionDTO] = []
        for item in matched_items[: input_data.limit]:
            cat_id = str(item.get("category_id") or "")
            acc_id = str(item.get("account_id") or "")
            dest_id = str(item.get("destination_account_id") or "")
            transactions.append(
                TransactionDTO(
                    id=str(item.get("id")),
                    amount=float(item.get("amount", 0.0)),
                    type=str(item.get("type", "EXPENSE")),
                    description=item.get("description", ""),
                    category=cat_map.get(cat_id) if cat_id else None,
                    account=acc_map.get(acc_id, acc_id or None),
                    destination_account=acc_map.get(dest_id) if dest_id else None,
                    date=str(item.get("transaction_date", ""))[:10],
                    source=item.get("source"),
                    is_anomalous=bool(item.get("is_anomalous", False)),
                )
            )

        effective_total = len(transactions) if needs_client_filter else api_total
        return {
            "total": effective_total,
            "returned_count": len(transactions),
            "transactions": [t.model_dump() for t in transactions],
        }

    async def list_pending_transactions(self) -> List[PendingTransactionDTO]:
        """Lists all pending drafts in the inbox."""
        items = await http_client.get("/transactions/pending")
        result: List[PendingTransactionDTO] = []

        for item in items:
            result.append(
                PendingTransactionDTO(
                    id=str(item.get("id")),
                    amount=float(item.get("amount", 0.0)),
                    type=str(item.get("type", "EXPENSE")),
                    description=item.get("description", ""),
                    suggested_category=item.get("category_name"),
                    suggested_account=item.get("account_name"),
                    raw_text=item.get("raw_text"),
                )
            )

        return result

    async def confirm_pending_transaction(self, input_data: ConfirmPendingTransactionInput) -> Dict[str, Any]:
        """Confirms and persists a pending draft, pre-filling missing required fields from the draft."""
        pending_list = await self.list_pending_transactions()
        draft = next((p for p in pending_list if p.id == input_data.transaction_id), None)

        if not draft and (input_data.amount is None or input_data.description is None):
            raise ValueError(
                f"No se encontró el borrador pendiente '{input_data.transaction_id}' o ya expiró."
            )

        resolved_type = draft.type.upper() if draft else "EXPENSE"
        if input_data.is_income is not None:
            resolved_type = "INCOME" if input_data.is_income else "EXPENSE"

        resolved_amount = input_data.amount if input_data.amount is not None else abs(draft.amount)
        resolved_desc = input_data.description if input_data.description is not None else draft.description

        payload: Dict[str, Any] = {
            "type": resolved_type,
            "amount": float(resolved_amount),
            "description": resolved_desc.strip(),
        }

        cat_name_to_resolve = input_data.category_name or (draft.suggested_category if draft else None)
        if cat_name_to_resolve:
            cat = await category_service.find_category_by_name(cat_name_to_resolve)
            if cat:
                payload["category_id"] = cat.id

        acc_name_to_resolve = input_data.account_name or (draft.suggested_account if draft else None)
        if acc_name_to_resolve:
            acc = await account_service.find_account_by_name(acc_name_to_resolve)
            if acc:
                payload["account_id"] = acc.id

        confirmed = await http_client.post(
            f"/transactions/pending/{input_data.transaction_id}/confirm",
            json_data=payload,
        )

        return {
            "success": True,
            "message": (
                f"Transacción borrador '{input_data.transaction_id}' confirmada y asentada "
                f"(ID definitivo: {confirmed.get('id')}, {resolved_amount:.2f}€ - '{resolved_desc}')."
            ),
            "transaction_id": str(confirmed.get("id")),
        }

    async def discard_pending_transaction(self, transaction_id: str) -> str:
        """Discards a pending draft from the Redis inbox."""
        await http_client.delete(f"/transactions/pending/{transaction_id}")
        return f"Borrador pendiente '{transaction_id}' descartado correctamente."

    async def update_transaction(self, input_data: UpdateTransactionInput) -> Dict[str, Any]:
        """Updates an existing INCOME or EXPENSE transaction and recalculates account balances."""
        payload: Dict[str, Any] = {}

        if input_data.amount is not None:
            payload["amount"] = float(input_data.amount)
        if input_data.description is not None:
            payload["description"] = input_data.description.strip()
        if input_data.is_income is not None:
            payload["type"] = "INCOME" if input_data.is_income else "EXPENSE"
        if input_data.date is not None:
            payload["transaction_date"] = self._parse_iso_date(input_data.date)

        if input_data.account_name is not None:
            acc = await account_service.require_account_by_name(input_data.account_name)
            payload["account_id"] = acc.id

        if input_data.category_name is not None:
            cat = await category_service.find_category_by_name(input_data.category_name)
            if not cat:
                all_cats = await category_service.list_categories()
                available = ", ".join(f"'{c.name}'" for c in all_cats)
                raise ValueError(
                    f"No se encontró la categoría '{input_data.category_name}'. Categorías disponibles: {available}"
                )
            payload["category_id"] = cat.id

        if not payload:
            raise ValueError("Debes proporcionar al menos un campo para actualizar la transacción.")

        updated = await http_client.put(f"/transactions/{input_data.transaction_id}", json_data=payload)
        abs_amt = abs(float(updated.get("amount", 0.0)))
        return {
            "success": True,
            "message": (
                f"Transacción {updated.get('id')} actualizada correctamente y saldo recalculado: "
                f"({updated.get('type')}) {abs_amt:.2f}€ - '{updated.get('description')}' "
                f"[{str(updated.get('transaction_date', ''))[:10]}]."
            ),
        }

    async def delete_transaction(self, transaction_id: str) -> str:
        """Deletes an existing INCOME or EXPENSE transaction and reverts its balance effect."""
        await http_client.delete(f"/transactions/{transaction_id}")
        return (
            f"Transacción '{transaction_id}' eliminada correctamente y saldo de la cuenta revertido."
        )


transaction_service = TransactionService()

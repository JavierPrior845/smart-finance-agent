from typing import Optional
from mcp.server.fastmcp import FastMCP
from src.models.transaction import (
    CreateTransactionInput,
    UpdateTransactionInput,
    ListTransactionsInput,
    ConfirmPendingTransactionInput,
)
from src.services.transaction_service import transaction_service


def register(mcp: FastMCP) -> None:
    """Registers transaction tools into FastMCP server."""

    @mcp.tool(
        name="create_transaction",
        description="Registra un nuevo gasto o ingreso en el gestor de finanzas actualizando automáticamente el saldo de la cuenta y vectorizando el concepto. Acepta nombres amigables de categoría y cuenta sin necesidad de UUIDs.",
    )
    async def create_transaction(
        amount: float,
        description: str,
        is_income: bool = False,
        category_name: Optional[str] = None,
        account_name: Optional[str] = None,
        date: Optional[str] = None,
    ) -> str:
        """Args:
            amount: Importe monetario positivo en euros (ej. 24.50).
            description: Concepto o descripción del movimiento (ej. 'Compra Mercadona').
            is_income: True si es un ingreso (nómina, abono), False si es un gasto.
            category_name: Nombre de la categoría (ej. 'Ocio', 'Móvil', 'Webs Freelance'). Si se omite, usa 'Otros'.
            account_name: Nombre de la cuenta bancaria (ej. 'Cuenta Principal', 'Revolut', 'Bitvavo'). Si se omite, usa la principal.
            date: Fecha en formato YYYY-MM-DD. Si se omite, se utiliza la fecha actual.
        """
        try:
            input_data = CreateTransactionInput(
                amount=amount,
                description=description,
                is_income=is_income,
                category_name=category_name,
                account_name=account_name,
                date=date,
            )
            result = await transaction_service.create_transaction(input_data)
            return result["message"]
        except Exception as e:
            return f"Error al registrar transacción: {str(e)}"

    @mcp.tool(
        name="list_transactions",
        description="Consulta transacciones registradas con filtros opcionales por texto, mes/año, categoría, cuenta y rango de fechas.",
    )
    async def list_transactions(
        limit: int = 15,
        search: Optional[str] = None,
        month: Optional[int] = None,
        year: Optional[int] = None,
        category_name: Optional[str] = None,
        account_name: Optional[str] = None,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
    ) -> str:
        """Args:
            limit: Número máximo de transacciones a devolver (1 a 100).
            search: Buscar por texto en la descripción.
            month: Filtrar por mes numérico (1 a 12).
            year: Filtrar por año (ej. 2026).
            category_name: Filtrar por nombre de categoría.
            account_name: Filtrar por nombre de cuenta bancaria.
            start_date: Fecha inicial (YYYY-MM-DD).
            end_date: Fecha final (YYYY-MM-DD).
        """
        try:
            input_data = ListTransactionsInput(
                limit=limit,
                search=search,
                month=month,
                year=year,
                category_name=category_name,
                account_name=account_name,
                start_date=start_date,
                end_date=end_date,
            )
            res = await transaction_service.list_transactions(input_data)
            items = res.get("transactions", [])
            if not items:
                return "No se encontraron transacciones para los filtros indicados."

            lines = [f"Mostrando {res['returned_count']} transacciones (total coincidencias: {res['total']}):"]
            for t in items:
                tx_type = str(t["type"]).upper()
                abs_amt = abs(float(t["amount"]))
                if tx_type in ("INCOME", "INVESTMENT_INFLOW"):
                    amt_fmt = f"+{abs_amt:.2f}€"
                elif tx_type == "TRANSFER":
                    amt_fmt = f"↔ {abs_amt:.2f}€"
                else:
                    amt_fmt = f"-{abs_amt:.2f}€"

                acc_info = t.get("account") or "Cuenta"
                if tx_type == "TRANSFER" and t.get("destination_account"):
                    acc_info = f"{acc_info} -> {t['destination_account']}"

                cat_info = f" | Cat: {t['category']}" if t.get("category") else ""
                anom = " ⚠️ [ANOMALÍA]" if t.get("is_anomalous") else ""
                lines.append(
                    f"- [{t['date']}] ({tx_type}) {amt_fmt} | '{t['description']}' | {acc_info}{cat_info}{anom} | ID: {t['id']}"
                )
            return "\n".join(lines)
        except Exception as e:
            return f"Error al listar transacciones: {str(e)}"

    @mcp.tool(
        name="get_pending_transactions",
        description="Obtiene la lista de recibos o borradores de transacciones pendientes de revisión en el Inbox (p. ej. enviados desde Telegram).",
    )
    async def get_pending_transactions() -> str:
        try:
            items = await transaction_service.list_pending_transactions()
            if not items:
                return "No hay transacciones pendientes en la bandeja de entrada."

            lines = [f"Hay {len(items)} transacciones pendientes de confirmar:"]
            for p in items:
                sug_cat = p.suggested_category or "Sin categoría asignada"
                sug_acc = p.suggested_account or "Sin cuenta asignada"
                lines.append(
                    f"- ID: {p.id} | ({p.type}) {abs(p.amount):.2f}€ | '{p.description}' | Sugerida: [{sug_cat}] en [{sug_acc}]"
                )
            return "\n".join(lines)
        except Exception as e:
            return f"Error al consultar transacciones pendientes: {str(e)}"

    @mcp.tool(
        name="confirm_pending_transaction",
        description="Confirma y registra definitivamente un borrador de transacción pendiente del Inbox.",
    )
    async def confirm_pending_transaction(
        transaction_id: str,
        description: Optional[str] = None,
        amount: Optional[float] = None,
        is_income: Optional[bool] = None,
        category_name: Optional[str] = None,
        account_name: Optional[str] = None,
    ) -> str:
        """Args:
            transaction_id: ID del borrador a confirmar.
            description: Ajuste opcional de la descripción.
            amount: Ajuste opcional del importe positivo en euros.
            is_income: Opcional, True si es ingreso o False si es gasto.
            category_name: Nombre de la categoría definitiva.
            account_name: Nombre de la cuenta bancaria de cargo/abono.
        """
        try:
            input_data = ConfirmPendingTransactionInput(
                transaction_id=transaction_id,
                description=description,
                amount=amount,
                is_income=is_income,
                category_name=category_name,
                account_name=account_name,
            )
            res = await transaction_service.confirm_pending_transaction(input_data)
            return res["message"]
        except Exception as e:
            return f"Error al confirmar borrador de transacción: {str(e)}"

    @mcp.tool(
        name="discard_pending_transaction",
        description="Descarta y elimina un borrador pendiente del Inbox sin registrarlo en contabilidad.",
    )
    async def discard_pending_transaction(transaction_id: str) -> str:
        """Args:
            transaction_id: ID del borrador pendiente a descartar.
        """
        try:
            return await transaction_service.discard_pending_transaction(transaction_id)
        except Exception as e:
            return f"Error al descartar borrador pendiente: {str(e)}"

    @mcp.tool(
        name="update_transaction",
        description="Modifica un gasto o ingreso existente (importe, concepto, categoría, cuenta, tipo o fecha) recalculando automáticamente los saldos afectados.",
    )
    async def update_transaction(
        transaction_id: str,
        amount: Optional[float] = None,
        description: Optional[str] = None,
        is_income: Optional[bool] = None,
        category_name: Optional[str] = None,
        account_name: Optional[str] = None,
        date: Optional[str] = None,
    ) -> str:
        """Args:
            transaction_id: UUID de la transacción (obtenible con list_transactions).
            amount: Nuevo importe positivo en euros.
            description: Nuevo concepto o descripción.
            is_income: True para ingreso, False para gasto.
            category_name: Nuevo nombre de categoría.
            account_name: Nuevo nombre de cuenta bancaria.
            date: Nueva fecha en formato YYYY-MM-DD.
        """
        try:
            res = await transaction_service.update_transaction(
                UpdateTransactionInput(
                    transaction_id=transaction_id,
                    amount=amount,
                    description=description,
                    is_income=is_income,
                    category_name=category_name,
                    account_name=account_name,
                    date=date,
                )
            )
            return res["message"]
        except Exception as e:
            return f"Error al actualizar transacción: {str(e)}"

    @mcp.tool(
        name="delete_transaction",
        description="Elimina un gasto o ingreso existente y revierte automáticamente su impacto en el saldo de la cuenta.",
    )
    async def delete_transaction(transaction_id: str) -> str:
        """Args:
            transaction_id: UUID de la transacción a eliminar (obtenible con list_transactions).
        """
        try:
            return await transaction_service.delete_transaction(transaction_id)
        except Exception as e:
            return f"Error al eliminar transacción: {str(e)}"

from typing import Optional, Literal
from mcp.server.fastmcp import FastMCP
from src.models.account import (
    CreateAccountInput,
    TransferAccountsInput,
    AdjustAccountBalanceInput,
)
from src.services.account_service import account_service


def register(mcp: FastMCP) -> None:
    """Registers account tools into FastMCP server."""

    @mcp.tool(
        name="get_accounts_balance",
        description="Consulta todas las cuentas bancarias/wallets activas y calcula el balance total líquido consolidado.",
    )
    async def get_accounts_balance() -> str:
        try:
            summary = await account_service.list_accounts()
            if not summary.accounts:
                return "No hay cuentas registradas en el sistema."

            lines = [
                "=== ESTADO GLOBAL DE CUENTAS ===",
                f"Liquidez Total Consolidada: {summary.total_balance:.2f} {summary.currency}",
                f"Cuentas activas ({summary.accounts_count}):",
            ]
            for acc in summary.accounts:
                main_tag = " [PRINCIPAL]" if acc.is_main else ""
                lines.append(f"- {acc.name} ({acc.type}){main_tag}: {acc.balance:.2f} {acc.currency}")

            return "\n".join(lines)
        except Exception as e:
            return f"Error al consultar el balance de cuentas: {str(e)}"

    @mcp.tool(
        name="transfer_between_accounts",
        description="Realiza un traspaso neutro de dinero entre dos cuentas propias (ej. de 'Cuenta Principal' a 'Revolut' o 'Bitvavo') sin computar como gasto ni ingreso.",
    )
    async def transfer_between_accounts(
        source_account_name: str,
        destination_account_name: str,
        amount: float,
        description: Optional[str] = "Traspaso entre cuentas",
        date: Optional[str] = None,
    ) -> str:
        """Args:
            source_account_name: Nombre de la cuenta origen (ej. 'Cuenta Principal').
            destination_account_name: Nombre de la cuenta destino (ej. 'Revolut', 'Bitvavo').
            amount: Importe positivo en euros a traspasar (ej. 300.0).
            description: Concepto opcional del traspaso.
            date: Fecha opcional YYYY-MM-DD si el traspaso ocurrió en una fecha pasada.
        """
        try:
            res = await account_service.transfer_between_accounts(
                TransferAccountsInput(
                    source_account_name=source_account_name,
                    destination_account_name=destination_account_name,
                    amount=amount,
                    description=description,
                    date=date,
                )
            )
            return (
                f"Traspaso de {res['amount']:.2f}€ completado: "
                f"'{res['source_name']}' ({res['source_balance']:.2f}€) -> "
                f"'{res['destination_name']}' ({res['destination_balance']:.2f}€)."
            )
        except Exception as e:
            return f"Error al realizar traspaso entre cuentas: {str(e)}"

    @mcp.tool(
        name="adjust_account_balance",
        description="Ajusta directamente el saldo de una cuenta ('SET' para fijar saldo exacto, 'ADD' para sumar capital externo sin contar como ingreso/gasto, 'SUBTRACT' para restar).",
    )
    async def adjust_account_balance(
        account_name: str,
        amount: float,
        mode: Literal["SET", "ADD", "SUBTRACT"] = "SET",
        description: Optional[str] = "Ajuste de saldo",
    ) -> str:
        """Args:
            account_name: Nombre de la cuenta a ajustar (ej. 'Efectivo', 'Bitvavo', 'Revolut').
            amount: Importe en euros (ej. 30.0).
            mode: 'SET' reemplaza el saldo actual por ese importe; 'ADD' suma ese importe; 'SUBTRACT' lo resta.
            description: Nota descriptiva opcional del ajuste.
        """
        try:
            res = await account_service.adjust_balance(
                AdjustAccountBalanceInput(
                    account_name=account_name,
                    amount=amount,
                    mode=mode,
                    description=description,
                )
            )
            return (
                f"Saldo de '{res['account_name']}' ajustado ({res['mode']} {res['amount']:.2f}€): "
                f"{res['previous_balance']:.2f}€ -> {res['new_balance']:.2f}€."
            )
        except Exception as e:
            return f"Error al ajustar el saldo de la cuenta: {str(e)}"

    @mcp.tool(
        name="create_account",
        description="Crea una nueva cuenta bancaria, wallet cripto, efectivo o broker (con fondeo opcional desde otra cuenta existente).",
    )
    async def create_account(
        name: str,
        account_type: Literal["BANK", "WALLET", "CASH", "INVESTMENT"] = "BANK",
        initial_balance: float = 0.0,
        source_account_name: Optional[str] = None,
    ) -> str:
        """Args:
            name: Nombre de la nueva cuenta (ej. 'MyInvestor', 'Cuenta Remunerada').
            account_type: Tipo de cuenta ('BANK', 'WALLET', 'CASH', 'INVESTMENT').
            initial_balance: Saldo inicial en euros.
            source_account_name: Opcional, cuenta existente desde la que traspasar ese saldo inicial.
        """
        try:
            created = await account_service.create_account(
                CreateAccountInput(
                    name=name,
                    account_type=account_type,
                    initial_balance=initial_balance,
                    source_account_name=source_account_name,
                )
            )
            return (
                f"Cuenta '{created.name}' ({created.type}) creada con éxito. "
                f"Saldo actual: {created.balance:.2f} {created.currency}."
            )
        except Exception as e:
            return f"Error al crear la cuenta: {str(e)}"

from typing import List, Optional, Literal
from pydantic import BaseModel, Field


class AccountDTO(BaseModel):
    id: str
    name: str
    type: str
    balance: float
    initial_balance: float = 0.0
    currency: str = "EUR"
    is_main: bool = False
    is_active: bool = True


class AccountsSummaryDTO(BaseModel):
    total_balance: float
    currency: str = "EUR"
    accounts_count: int
    accounts: List[AccountDTO]


class CreateAccountInput(BaseModel):
    name: str = Field(..., min_length=2, description="Nombre de la nueva cuenta (ej. 'MyInvestor', 'Cuenta Ahorro')")
    account_type: Literal["BANK", "WALLET", "CASH", "INVESTMENT"] = Field(
        "BANK",
        description="Tipo de cuenta: 'BANK', 'WALLET', 'CASH' o 'INVESTMENT'",
    )
    initial_balance: float = Field(0.0, ge=0.0, description="Saldo inicial en euros")
    currency: str = Field("EUR", min_length=3, max_length=3)
    is_main: bool = Field(False, description="True para marcarla como cuenta principal")
    source_account_name: Optional[str] = Field(
        None,
        description="Si el saldo inicial sale de otra cuenta existente, indica su nombre para traspasarlo sin inflar patrimonio",
    )


class TransferAccountsInput(BaseModel):
    source_account_name: str = Field(..., min_length=1, description="Nombre de la cuenta origen (ej. 'Cuenta Principal')")
    destination_account_name: str = Field(..., min_length=1, description="Nombre de la cuenta destino (ej. 'Revolut', 'Bitvavo')")
    amount: float = Field(..., gt=0, description="Importe positivo en euros a traspasar")
    description: Optional[str] = Field("Traspaso entre cuentas", description="Concepto opcional del traspaso")
    date: Optional[str] = Field(None, description="Fecha opcional YYYY-MM-DD si el traspaso se realizó en días pasados")


class AdjustAccountBalanceInput(BaseModel):
    account_name: str = Field(..., min_length=1, description="Nombre de la cuenta a ajustar (ej. 'Efectivo', 'Bitvavo')")
    amount: float = Field(..., ge=0.0, description="Importe en euros a fijar, sumar o restar")
    mode: Literal["SET", "ADD", "SUBTRACT"] = Field(
        "SET",
        description="'SET' fija el saldo exacto, 'ADD' suma dinero sin crear gasto/ingreso, 'SUBTRACT' resta dinero directamente",
    )
    description: Optional[str] = Field("Ajuste de saldo", description="Motivo del ajuste")

from typing import Optional
from pydantic import BaseModel, Field


class CreateTransactionInput(BaseModel):
    amount: float = Field(..., gt=0, description="Importe monetario positivo (ej. 24.50)")
    description: str = Field(..., min_length=1, description="Concepto o descripción (ej. 'Compra semanal en Mercadona')")
    is_income: bool = Field(False, description="True si es un ingreso (nómina, venta), False si es un gasto")
    category_name: Optional[str] = Field(None, description="Nombre de la categoría (ej. 'Ocio', 'Transporte', 'Webs Freelance')")
    account_name: Optional[str] = Field(None, description="Nombre de la cuenta bancaria (ej. 'Cuenta Principal', 'Revolut')")
    date: Optional[str] = Field(None, description="Fecha de la transacción en formato YYYY-MM-DD (por defecto hoy)")


class UpdateTransactionInput(BaseModel):
    transaction_id: str = Field(..., min_length=1, description="UUID de la transacción a modificar")
    amount: Optional[float] = Field(None, gt=0, description="Nuevo importe positivo en euros")
    description: Optional[str] = Field(None, min_length=1, description="Nuevo concepto o descripción")
    is_income: Optional[bool] = Field(None, description="Cambiar a ingreso (True) o gasto (False)")
    category_name: Optional[str] = Field(None, description="Nuevo nombre de categoría")
    account_name: Optional[str] = Field(None, description="Nuevo nombre de cuenta bancaria")
    date: Optional[str] = Field(None, description="Nueva fecha en formato YYYY-MM-DD")


class ListTransactionsInput(BaseModel):
    limit: int = Field(20, ge=1, le=100, description="Número máximo de transacciones a recuperar")
    search: Optional[str] = Field(None, description="Texto libre a buscar en la descripción")
    month: Optional[int] = Field(None, ge=1, le=12, description="Filtrar por mes (1-12)")
    year: Optional[int] = Field(None, ge=2000, le=2100, description="Filtrar por año (ej. 2026)")
    start_date: Optional[str] = Field(None, description="Fecha inicial en formato YYYY-MM-DD")
    end_date: Optional[str] = Field(None, description="Fecha final en formato YYYY-MM-DD")
    category_name: Optional[str] = Field(None, description="Filtrar por nombre de categoría")
    account_name: Optional[str] = Field(None, description="Filtrar por nombre de cuenta bancaria")


class ConfirmPendingTransactionInput(BaseModel):
    transaction_id: str = Field(..., description="ID del borrador o transacción pendiente a confirmar")
    description: Optional[str] = Field(None, description="Nueva descripción o ajuste")
    amount: Optional[float] = Field(None, gt=0, description="Ajuste del importe si fuese erróneo")
    is_income: Optional[bool] = Field(None, description="True si es ingreso, False si es gasto (por defecto usa el del borrador)")
    category_name: Optional[str] = Field(None, description="Asignar o cambiar categoría")
    account_name: Optional[str] = Field(None, description="Asignar o cambiar cuenta bancaria")


class TransactionDTO(BaseModel):
    id: str
    amount: float
    type: str
    description: str
    category: Optional[str] = None
    account: Optional[str] = None
    destination_account: Optional[str] = None
    date: str
    source: Optional[str] = None
    is_anomalous: bool = False


class PendingTransactionDTO(BaseModel):
    id: str
    amount: float
    type: str
    description: str
    suggested_category: Optional[str] = None
    suggested_account: Optional[str] = None
    raw_text: Optional[str] = None

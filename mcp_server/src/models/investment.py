from typing import Optional, List, Literal
from pydantic import BaseModel, Field


class InvestmentAssetDTO(BaseModel):
    id: str
    name: str
    ticker: Optional[str] = None
    asset_type: str
    broker: str
    status: str
    entry_date: str
    invested_amount: float
    units_qty: Optional[float] = None
    average_buy_price: Optional[float] = None
    current_price: Optional[float] = None
    quote_currency: str = "EUR"
    current_value: float
    unrealized_pnl: float
    unrealized_pnl_pct: float
    withdrawn_amount: float = 0.0
    realized_pnl: float = 0.0


class PortfolioOverviewDTO(BaseModel):
    total_invested: float
    total_current_value: float
    total_unrealized_pnl: float
    total_unrealized_pnl_pct: float
    total_realized_pnl: float
    open_positions_count: int
    assets: List[InvestmentAssetDTO]


class InvestmentMovementDTO(BaseModel):
    id: str
    movement_type: str
    date: str
    amount: float
    units: Optional[float] = None
    unit_price: Optional[float] = None
    notes: Optional[str] = None


class CreateInvestmentInput(BaseModel):
    name: str = Field(..., min_length=1, description="Nombre del activo (ej. 'Fidelity MSCI World', 'Bitcoin')")
    asset_type: Literal["CRYPTO", "STOCK", "ETF", "FUND", "BOND", "OTHER"] = Field(
        "FUND",
        description="Tipo de activo: 'CRYPTO', 'STOCK', 'ETF', 'FUND', 'BOND' u 'OTHER'",
    )
    broker: str = Field(..., min_length=1, description="Broker o plataforma (ej. 'MyInvestor', 'Bitvavo', 'Revolut')")
    ticker: Optional[str] = Field(None, description="Ticker oficial Yahoo Finance (ej. 'BTC-EUR', 'SOL-EUR', 'IWDA.AS')")
    invested_amount: Optional[float] = Field(None, gt=0, description="Capital total invertido en euros")
    units_qty: Optional[float] = Field(None, gt=0, description="Número de participaciones o unidades compradas")
    average_buy_price: Optional[float] = Field(None, gt=0, description="Precio unitario de compra")
    source_account_name: Optional[str] = Field(
        None,
        description="Nombre de la cuenta desde la que se descuenta el importe (ej. 'Bitvavo', 'Cuenta Principal')",
    )
    category_name: Optional[str] = Field(None, description="Categoría opcional (por defecto 'Inversiones')")


class BuyMoreInvestmentInput(BaseModel):
    asset_query: str = Field(..., min_length=1, description="Nombre o ticker del activo existente (ej. 'Bitcoin', 'BTC', 'Solana')")
    total_amount: Optional[float] = Field(None, gt=0, description="Importe total invertido en esta compra en euros (ej. 50.0)")
    units: Optional[float] = Field(None, gt=0, description="Unidades adquiridas en esta compra (ej. 0.00096279)")
    unit_price: Optional[float] = Field(None, gt=0, description="Precio unitario de compra (opcional si indicas total_amount y units)")
    source_account_name: Optional[str] = Field(
        None,
        description="Cuenta desde la que sale la liquidez (ej. 'Bitvavo', 'Revolut', 'Cuenta Principal')",
    )
    category_name: Optional[str] = Field(None, description="Categoría opcional (por defecto 'Inversiones')")
    notes: Optional[str] = Field(None, description="Nota opcional de la compra DCA")


class SellInvestmentInput(BaseModel):
    asset_query: str = Field(..., min_length=1, description="Nombre o ticker del activo a vender (ej. 'Solana', 'RKLB')")
    units: Optional[float] = Field(None, gt=0, description="Unidades a vender (ignorado si sell_all=True)")
    unit_price: Optional[float] = Field(None, gt=0, description="Precio unitario de venta")
    total_amount: Optional[float] = Field(None, gt=0, description="Importe total recibido por la venta")
    sell_all: bool = Field(False, description="True para vender el 100% de las unidades y cerrar la posición")
    destination_account_name: Optional[str] = Field(
        None,
        description="Cuenta donde ingresar el importe de la venta (ej. 'Bitvavo', 'Revolut', 'Cuenta Principal')",
    )
    notes: Optional[str] = Field(None, description="Nota opcional de la venta")


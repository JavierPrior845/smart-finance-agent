from typing import Optional, Literal
from mcp.server.fastmcp import FastMCP
from src.models.investment import (
    CreateInvestmentInput,
    BuyMoreInvestmentInput,
    SellInvestmentInput,
)
from src.services.investment_service import investment_service


def register(mcp: FastMCP) -> None:
    """Registers investment portfolio and DCA tools into FastMCP server."""

    @mcp.tool(
        name="list_investments",
        description="Consulta toda la cartera de inversiones con unidades, precio medio ponderado (PMP), capital invertido, cotización actual y beneficio/pérdida latente.",
    )
    async def list_investments(
        only_open: bool = True,
        include_live_quotes: bool = True,
    ) -> str:
        """Args:
            only_open: True para listar solo posiciones abiertas, False para incluir cerradas.
            include_live_quotes: True para enriquecer cada activo con su cotización actual de mercado.
        """
        try:
            overview = await investment_service.list_investments(
                status_filter="OPEN" if only_open else None,
                include_quotes=include_live_quotes,
            )
            if not overview.assets:
                return "No hay posiciones de inversión registradas."

            lines = [
                "=== CARTERA DE INVERSIONES ===",
                f"Posiciones abiertas: {overview.open_positions_count}",
                f"Capital Invertido:   {overview.total_invested:.2f}€",
                f"Valor Estimado Hoy:  {overview.total_current_value:.2f}€ "
                f"({overview.total_unrealized_pnl:+.2f}€ | {overview.total_unrealized_pnl_pct:+.2f}%)",
                f"PnL Realizado Acum.: {overview.total_realized_pnl:+.2f}€",
                "",
                "Detalle por Activo:",
            ]

            for a in overview.assets:
                units_str = f"{a.units_qty:g} u" if a.units_qty is not None else "N/A"
                pmp_str = f"PMP {a.average_buy_price:.4f}" if a.average_buy_price is not None else "PMP N/A"
                price_str = (
                    f"Cotiz: {a.current_price:.4f} {a.quote_currency}"
                    if a.current_price is not None
                    else "Sin cotiz. live"
                )
                lines.append(
                    f"- {a.name} ({a.ticker or 'N/A'}) [{a.asset_type} · {a.broker}] ({a.status}): "
                    f"{units_str} | Inv: {a.invested_amount:.2f}€ | {pmp_str} | {price_str} | "
                    f"Valor: {a.current_value:.2f}€ ({a.unrealized_pnl:+.2f}€ / {a.unrealized_pnl_pct:+.1f}%)"
                )

            return "\n".join(lines)
        except Exception as e:
            return f"Error al consultar cartera de inversiones: {str(e)}"

    @mcp.tool(
        name="get_investment_quote",
        description="Consulta la cotización actual de mercado y divisa de cualquier ticker en Yahoo Finance (ej. 'BTC-EUR', 'SOL-EUR', 'RKLB', 'IWDA.AS').",
    )
    async def get_investment_quote(ticker: str) -> str:
        """Args:
            ticker: Símbolo del activo en Yahoo Finance (ej. 'BTC-EUR', 'XRP-EUR', 'AAPL').
        """
        try:
            q = await investment_service.get_quote(ticker)
            if q["price"] is None:
                return f"No se encontró cotización en tiempo real para el ticker '{q['ticker']}'."
            return f"{q['name']} ({q['ticker']}): {q['price']:.4f} {q['currency']}"
        except Exception as e:
            return f"Error al consultar cotización de '{ticker}': {str(e)}"

    @mcp.tool(
        name="create_investment",
        description="Abre una nueva posición de inversión (fondo indexado, cripto, acción o ETF) y registra automáticamente la salida de capital de la cuenta indicada.",
    )
    async def create_investment(
        name: str,
        broker: str,
        asset_type: Literal["CRYPTO", "STOCK", "ETF", "FUND", "BOND", "OTHER"] = "FUND",
        ticker: Optional[str] = None,
        invested_amount: Optional[float] = None,
        units_qty: Optional[float] = None,
        average_buy_price: Optional[float] = None,
        source_account_name: Optional[str] = None,
        category_name: Optional[str] = None,
    ) -> str:
        """Args:
            name: Nombre descriptivo del activo (ej. 'Fidelity MSCI World', 'Bitcoin').
            broker: Broker o entidad (ej. 'MyInvestor', 'Bitvavo', 'Revolut').
            asset_type: 'CRYPTO', 'STOCK', 'ETF', 'FUND', 'BOND' u 'OTHER'.
            ticker: Ticker opcional en Yahoo Finance (ej. 'BTC-EUR', 'IWDA.AS').
            invested_amount: Importe total invertido en euros.
            units_qty: Unidades o participaciones adquiridas.
            average_buy_price: Precio unitario de entrada.
            source_account_name: Nombre de la cuenta de donde sale el dinero (ej. 'Bitvavo', 'Cuenta Principal').
            category_name: Categoría opcional (por defecto usa 'Inversiones').
        """
        try:
            res = await investment_service.create_investment(
                CreateInvestmentInput(
                    name=name,
                    broker=broker,
                    asset_type=asset_type,
                    ticker=ticker,
                    invested_amount=invested_amount,
                    units_qty=units_qty,
                    average_buy_price=average_buy_price,
                    source_account_name=source_account_name,
                    category_name=category_name,
                )
            )
            return (
                f"Nueva posición creada: '{res['name']}' ({res['ticker'] or 'sin ticker'}) en {res['broker']} | "
                f"Invertido: {res['invested_amount']:.2f}€ desde '{res['account_name']}'."
            )
        except Exception as e:
            return f"Error al crear posición de inversión: {str(e)}"

    @mcp.tool(
        name="buy_more_investment",
        description="Registra una compra adicional (DCA) sobre una inversión ya existente (ej. '50€ de Bitcoin equivalentes a 0.00096 unidades desde Bitvavo'), recalculando el PMP y descontando el saldo de la cuenta.",
    )
    async def buy_more_investment(
        asset_query: str,
        total_amount: Optional[float] = None,
        units: Optional[float] = None,
        unit_price: Optional[float] = None,
        source_account_name: Optional[str] = None,
        notes: Optional[str] = None,
    ) -> str:
        """Args:
            asset_query: Nombre o ticker del activo existente (ej. 'Bitcoin', 'BTC', 'Solana', 'HYPE').
            total_amount: Importe total invertido en euros en esta compra (ej. 50.0).
            units: Unidades adquiridas (ej. 0.00096279).
            unit_price: Precio unitario (opcional si se indican total_amount y units).
            source_account_name: Cuenta de cargo (ej. 'Bitvavo', 'Revolut', 'Cuenta Principal').
            notes: Nota opcional de la operación DCA.
        """
        try:
            res = await investment_service.buy_more(
                BuyMoreInvestmentInput(
                    asset_query=asset_query,
                    total_amount=total_amount,
                    units=units,
                    unit_price=unit_price,
                    source_account_name=source_account_name,
                    notes=notes,
                )
            )
            return (
                f"Compra DCA registrada en '{res['name']}' ({res['ticker'] or 'N/A'}): "
                f"+{res['added_units']:g} u por {res['cost']:.2f}€ (cargo en '{res['account_name']}'). "
                f"Posición acumulada: {res['total_units']:g} u | Invertido: {res['total_invested']:.2f}€ | Nuevo PMP: {res['new_pmp']:.4f}."
            )
        except Exception as e:
            return f"Error al registrar compra DCA: {str(e)}"

    @mcp.tool(
        name="sell_investment",
        description="Registra una venta parcial o cierre total de unidades de una inversión, calculando plusvalías/minusvalías realizadas e ingresando la liquidez en la cuenta destino.",
    )
    async def sell_investment(
        asset_query: str,
        units: Optional[float] = None,
        unit_price: Optional[float] = None,
        total_amount: Optional[float] = None,
        sell_all: bool = False,
        destination_account_name: Optional[str] = None,
        notes: Optional[str] = None,
    ) -> str:
        """Args:
            asset_query: Nombre o ticker del activo a vender (ej. 'Solana', 'RKLB').
            units: Unidades a vender (no necesario si sell_all=True).
            unit_price: Precio unitario de venta (opcional si indicas total_amount).
            total_amount: Importe total bruto/neto recibido por la venta en euros.
            sell_all: True para vender el 100% de las unidades y cerrar la posición.
            destination_account_name: Cuenta donde abonar el importe recibido (ej. 'Bitvavo', 'Revolut').
            notes: Nota opcional de la venta.
        """
        try:
            res = await investment_service.sell_units(
                SellInvestmentInput(
                    asset_query=asset_query,
                    units=units,
                    unit_price=unit_price,
                    total_amount=total_amount,
                    sell_all=sell_all,
                    destination_account_name=destination_account_name,
                    notes=notes,
                )
            )
            return (
                f"Venta registrada en '{res['name']}': -{res['sold_units']:g} u por {res['revenue']:.2f}€ "
                f"(abonado en '{res['account_name']}'). Estado: {res['status']} | "
                f"Unidades restantes: {res['remaining_units']:g} u | PnL realizado acum.: {res['realized_pnl']:+.2f}€."
            )
        except Exception as e:
            return f"Error al registrar venta de inversión: {str(e)}"

    @mcp.tool(
        name="get_investment_movements",
        description="Consulta el historial cronológico de compras DCA y ventas de un activo específico.",
    )
    async def get_investment_movements(asset_query: str) -> str:
        """Args:
            asset_query: Nombre o ticker del activo (ej. 'Bitcoin', 'Solana', 'XRP').
        """
        try:
            asset, movs = await investment_service.get_movements(asset_query)
            if not movs:
                return f"No hay movimientos registrados para '{asset.name}'."

            lines = [f"Historial de movimientos de {asset.name} ({asset.ticker or 'N/A'}) [{len(movs)} operaciones]:"]
            for m in movs:
                u_str = f" | {m.units:g} u @ {m.unit_price:.4f}" if m.units is not None and m.unit_price is not None else ""
                note_str = f" ({m.notes})" if m.notes else ""
                lines.append(f"- [{m.date}] {m.movement_type}: {m.amount:.2f}€{u_str}{note_str}")
            return "\n".join(lines)
        except Exception as e:
            return f"Error al consultar movimientos de inversión: {str(e)}"

    @mcp.tool(
        name="sync_investments",
        description="Sincroniza los precios históricos diarios de la cartera con Yahoo Finance para mantener al día las gráficas de Patrimonio Neto.",
    )
    async def sync_investments() -> str:
        try:
            return await investment_service.sync_snapshots()
        except Exception as e:
            return f"Error al sincronizar inversiones: {str(e)}"


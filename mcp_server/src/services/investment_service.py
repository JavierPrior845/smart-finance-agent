import asyncio
from typing import List, Optional, Dict, Any, Tuple
from src.client.http_client import http_client
from src.services.account_service import account_service
from src.services.category_service import category_service
from src.models.investment import (
    InvestmentAssetDTO,
    PortfolioOverviewDTO,
    InvestmentMovementDTO,
    CreateInvestmentInput,
    BuyMoreInvestmentInput,
    SellInvestmentInput,
)


class InvestmentService:
    """Business service for investment portfolio, live quotes, DCA purchases and sales."""

    async def get_quote(self, ticker: str) -> Dict[str, Any]:
        """Fetches live market quote for a ticker via backend yfinance endpoint."""
        clean = ticker.strip().upper()
        data = await http_client.get("/investments/quote", params={"ticker": clean})
        return {
            "ticker": data.get("ticker", clean),
            "price": float(data["price"]) if data.get("price") is not None else None,
            "currency": data.get("currency") or "EUR",
            "name": data.get("name") or clean,
        }

    async def list_investments(
        self,
        status_filter: Optional[str] = "OPEN",
        include_quotes: bool = True,
    ) -> PortfolioOverviewDTO:
        """Retrieves portfolio assets, optionally enriched with real-time market quotes."""
        raw_assets = await http_client.get("/investments")

        filtered = [
            a for a in raw_assets
            if not status_filter or str(a.get("status", "OPEN")).upper() == status_filter.upper()
        ]

        quotes_map: Dict[str, Tuple[Optional[float], str]] = {}
        if include_quotes:
            tickers = list({
                str(a["ticker"]).strip().upper()
                for a in filtered
                if a.get("ticker") and str(a.get("status", "OPEN")).upper() == "OPEN"
            })
            if tickers:
                results = await asyncio.gather(
                    *(self.get_quote(t) for t in tickers),
                    return_exceptions=True,
                )
                for res in results:
                    if isinstance(res, dict) and res.get("ticker"):
                        quotes_map[res["ticker"]] = (res.get("price"), res.get("currency", "EUR"))

        assets_dto: List[InvestmentAssetDTO] = []
        total_invested = 0.0
        total_current_val = 0.0
        total_realized_pnl = 0.0
        open_count = 0

        for item in filtered:
            status = str(item.get("status", "OPEN")).upper()
            invested = round(float(item.get("invested_amount", 0.0)), 2)
            units = float(item["units_qty"]) if item.get("units_qty") is not None else None
            pmp = float(item["average_buy_price"]) if item.get("average_buy_price") is not None else None
            realized = round(float(item.get("realized_pnl", 0.0)), 2)
            withdrawn = round(float(item.get("withdrawn_amount", 0.0)), 2)
            ticker = str(item["ticker"]).strip().upper() if item.get("ticker") else None

            live_price: Optional[float] = None
            quote_curr = "EUR"
            if ticker and ticker in quotes_map:
                live_price, quote_curr = quotes_map[ticker]

            if status == "OPEN":
                open_count += 1
                if live_price is not None and units is not None and units > 0:
                    curr_val = round(live_price * units, 2)
                else:
                    curr_val = invested
                unrealized = round(curr_val - invested, 2)
                unrealized_pct = round((unrealized / invested * 100.0), 2) if invested > 0 else 0.0
                total_invested += invested
                total_current_val += curr_val
            else:
                curr_val = 0.0
                unrealized = 0.0
                unrealized_pct = 0.0

            total_realized_pnl += realized

            assets_dto.append(
                InvestmentAssetDTO(
                    id=str(item.get("id")),
                    name=item.get("name", "Activo"),
                    ticker=ticker,
                    asset_type=str(item.get("asset_type", "OTHER")),
                    broker=item.get("broker", "N/A"),
                    status=status,
                    entry_date=str(item.get("entry_date", ""))[:10],
                    invested_amount=invested,
                    units_qty=units,
                    average_buy_price=pmp,
                    current_price=round(live_price, 4) if live_price is not None else None,
                    quote_currency=quote_curr,
                    current_value=curr_val,
                    unrealized_pnl=unrealized,
                    unrealized_pnl_pct=unrealized_pct,
                    withdrawn_amount=withdrawn,
                    realized_pnl=realized,
                )
            )

        total_unrealized = round(total_current_val - total_invested, 2)
        total_unrealized_pct = round((total_unrealized / total_invested * 100.0), 2) if total_invested > 0 else 0.0

        return PortfolioOverviewDTO(
            total_invested=round(total_invested, 2),
            total_current_value=round(total_current_val, 2),
            total_unrealized_pnl=total_unrealized,
            total_unrealized_pnl_pct=total_unrealized_pct,
            total_realized_pnl=round(total_realized_pnl, 2),
            open_positions_count=open_count,
            assets=assets_dto,
        )

    async def find_asset(self, query: str, only_open: bool = True) -> InvestmentAssetDTO:
        """Resolves an investment asset by name or ticker (e.g. 'Bitcoin', 'BTC', 'BTC-EUR')."""
        overview = await self.list_investments(
            status_filter="OPEN" if only_open else None,
            include_quotes=False,
        )
        target = query.strip().lower()

        for asset in overview.assets:
            name_l = asset.name.lower()
            ticker_l = (asset.ticker or "").lower()
            ticker_base = ticker_l.split("-")[0].split(".")[0]
            if target in (name_l, ticker_l, ticker_base):
                return asset

        for asset in overview.assets:
            name_l = asset.name.lower()
            ticker_l = (asset.ticker or "").lower()
            if target in name_l or name_l in target or (ticker_l and target in ticker_l):
                return asset

        available = ", ".join(
            f"'{a.name}' ({a.ticker or 'sin ticker'})" for a in overview.assets
        ) or "Ninguno"
        raise ValueError(
            f"No se encontró ninguna posición activa para '{query}'. Activos disponibles: {available}"
        )

    async def create_investment(self, input_data: CreateInvestmentInput) -> Dict[str, Any]:
        """Creates a new investment position and deducts cashflow from the chosen account."""
        invested = input_data.invested_amount
        units = input_data.units_qty
        price = input_data.average_buy_price

        if invested is None and units is not None and price is not None:
            invested = round(units * price, 2)
        elif invested is None:
            raise ValueError(
                "Debes indicar 'invested_amount' o bien ambos 'units_qty' y 'average_buy_price'."
            )

        source_account_id: Optional[str] = None
        acc_label = "Cuenta Principal (por defecto)"
        if input_data.source_account_name:
            acc = await account_service.require_account_by_name(input_data.source_account_name)
            source_account_id = acc.id
            acc_label = acc.name
        else:
            default_acc = await account_service.get_default_account()
            if default_acc:
                source_account_id = default_acc.id
                acc_label = default_acc.name

        category_id: Optional[str] = None
        if input_data.category_name:
            cat = await category_service.find_category_by_name(input_data.category_name)
            if cat:
                category_id = cat.id

        payload: Dict[str, Any] = {
            "name": input_data.name.strip(),
            "asset_type": input_data.asset_type.upper(),
            "broker": input_data.broker.strip(),
            "ticker": input_data.ticker.strip().upper() if input_data.ticker else None,
            "invested_amount": float(invested),
            "units_qty": float(units) if units is not None else None,
            "average_buy_price": float(price) if price is not None else None,
            "source_account_id": source_account_id,
            "category_id": category_id,
        }

        created = await http_client.post("/investments", json_data=payload)
        return {
            "id": str(created.get("id")),
            "name": created.get("name"),
            "ticker": created.get("ticker"),
            "broker": created.get("broker"),
            "invested_amount": float(created.get("invested_amount", invested)),
            "units_qty": created.get("units_qty"),
            "average_buy_price": created.get("average_buy_price"),
            "account_name": acc_label,
        }

    async def buy_more(self, input_data: BuyMoreInvestmentInput) -> Dict[str, Any]:
        """Registers an additional DCA purchase on an existing asset, computing units or unit_price automatically."""
        asset = await self.find_asset(input_data.asset_query, only_open=True)

        units = input_data.units
        unit_price = input_data.unit_price
        total = input_data.total_amount

        if units is not None and total is not None and unit_price is None:
            unit_price = total / units
        elif unit_price is not None and total is not None and units is None:
            units = total / unit_price
        elif total is not None and units is None and unit_price is None and asset.ticker:
            quote = await self.get_quote(asset.ticker)
            if quote.get("price"):
                unit_price = float(quote["price"])
                units = total / unit_price

        if units is None or unit_price is None:
            raise ValueError(
                "Para registrar una compra DCA debes proporcionar al menos dos de estos datos: "
                "'total_amount' (importe en €), 'units' (unidades) o 'unit_price' (precio unitario)."
            )

        source_account_id: Optional[str] = None
        acc_label = "Cuenta vinculada al activo"
        if input_data.source_account_name:
            acc = await account_service.require_account_by_name(input_data.source_account_name)
            source_account_id = acc.id
            acc_label = acc.name

        category_id: Optional[str] = None
        if input_data.category_name:
            cat = await category_service.find_category_by_name(input_data.category_name)
            if cat:
                category_id = cat.id

        payload: Dict[str, Any] = {
            "units": float(units),
            "unit_price": float(unit_price),
            "notes": input_data.notes or "Compra DCA vía MCP",
            "source_account_id": source_account_id,
            "category_id": category_id,
        }

        updated = await http_client.post(f"/investments/{asset.id}/buy", json_data=payload)
        cost = round(float(units) * float(unit_price), 2)
        return {
            "name": updated.get("name", asset.name),
            "ticker": updated.get("ticker", asset.ticker),
            "added_units": float(units),
            "unit_price": float(unit_price),
            "cost": cost,
            "total_units": float(updated.get("units_qty", 0.0)),
            "total_invested": float(updated.get("invested_amount", 0.0)),
            "new_pmp": float(updated.get("average_buy_price", 0.0)),
            "account_name": acc_label,
        }

    async def sell_units(self, input_data: SellInvestmentInput) -> Dict[str, Any]:
        """Registers a partial or total sale of an investment position and credits the destination account."""
        asset = await self.find_asset(input_data.asset_query, only_open=True)

        units = float(asset.units_qty or 0.0) if input_data.sell_all else input_data.units
        unit_price = input_data.unit_price
        total = input_data.total_amount

        if units and units > 0 and total is not None and unit_price is None:
            unit_price = total / units
        elif unit_price is not None and total is not None and not units:
            units = total / unit_price

        if not units or units <= 0 or unit_price is None:
            raise ValueError(
                "Para registrar una venta indica 'units' (o sell_all=True) junto con 'total_amount' o 'unit_price'."
            )

        destination_account_id: Optional[str] = None
        acc_label = "Cuenta vinculada al activo"
        if input_data.destination_account_name:
            acc = await account_service.require_account_by_name(input_data.destination_account_name)
            destination_account_id = acc.id
            acc_label = acc.name

        payload: Dict[str, Any] = {
            "units": float(units),
            "unit_price": float(unit_price),
            "notes": input_data.notes or ("Cierre completo vía MCP" if input_data.sell_all else "Venta parcial vía MCP"),
            "destination_account_id": destination_account_id,
        }

        updated = await http_client.post(f"/investments/{asset.id}/sell", json_data=payload)
        revenue = round(float(units) * float(unit_price), 2)
        return {
            "name": updated.get("name", asset.name),
            "sold_units": float(units),
            "revenue": revenue,
            "remaining_units": float(updated.get("units_qty") or 0.0),
            "status": updated.get("status", "OPEN"),
            "realized_pnl": float(updated.get("realized_pnl", 0.0)),
            "account_name": acc_label,
        }

    async def get_movements(self, asset_query: str) -> Tuple[InvestmentAssetDTO, List[InvestmentMovementDTO]]:
        """Retrieves chronological movement history (buys and sells) of an asset."""
        asset = await self.find_asset(asset_query, only_open=False)
        raw_movs = await http_client.get(f"/investments/{asset.id}/movements")
        movements = [
            InvestmentMovementDTO(
                id=str(m.get("id")),
                movement_type=str(m.get("movement_type", "BUY_MORE")),
                date=str(m.get("movement_date", ""))[:10],
                amount=round(float(m.get("amount", 0.0)), 2),
                units=float(m["units"]) if m.get("units") is not None else None,
                unit_price=float(m["unit_price"]) if m.get("unit_price") is not None else None,
                notes=m.get("notes"),
            )
            for m in raw_movs
        ]
        return asset, movements

    async def sync_snapshots(self) -> str:
        """Triggers yfinance historical snapshot synchronization on the backend."""
        res = await http_client.post("/investments/sync")
        if isinstance(res, dict) and res.get("message"):
            return str(res["message"])
        return "Snapshots de inversión sincronizados correctamente."


investment_service = InvestmentService()


from typing import List, Dict, Any, Tuple
from src.client.http_client import http_client
from src.services.category_service import category_service
from src.services.account_service import account_service
from src.models.analytics import (
    MonthlyReportInput,
    MonthlyReportDTO,
    CategorySpendingDTO,
    CompareMonthsInput,
    MonthComparisonDTO,
    CategoryVariationDTO,
    AnomalyDTO,
    DashboardKPIsDTO,
)


class AnalyticsService:
    """Business service for analytics, KPIs, reports and month-to-month comparisons."""

    MONTH_NAMES_ES = [
        "", "Enero", "Febrero", "Marzo", "Abril", "Mayo", "Junio",
        "Julio", "Agosto", "Septiembre", "Octubre", "Noviembre", "Diciembre",
    ]

    async def get_kpis(self) -> DashboardKPIsDTO:
        """Retrieves real-time global KPIs (Net Worth, monthly income, expenses, savings rate)."""
        data = await http_client.get("/analytics/kpis")
        return DashboardKPIsDTO(
            net_worth=round(float(data.get("net_worth", 0.0)), 2),
            monthly_income=round(float(data.get("monthly_income", 0.0)), 2),
            monthly_expenses=round(float(data.get("monthly_expenses", 0.0)), 2),
            savings_rate=round(float(data.get("savings_rate", 0.0)), 1),
            target_savings_rate=round(float(data.get("target_savings_rate", 20.0)), 1),
            income_trend=round(float(data["income_trend"]), 1) if data.get("income_trend") is not None else None,
            expenses_trend=round(float(data["expenses_trend"]), 1) if data.get("expenses_trend") is not None else None,
        )

    async def _fetch_all_month_transactions(self, year: int, month: int) -> List[Dict[str, Any]]:
        """Paginates through GET /transactions for a given month/year so large months never truncate."""
        all_items: List[Dict[str, Any]] = []
        offset = 0
        page_size = 100

        while True:
            response = await http_client.get(
                "/transactions",
                params={"year": year, "month": month, "limit": page_size, "offset": offset},
            )
            items = response.get("items", []) if isinstance(response, dict) else []
            total = int(response.get("total", len(items))) if isinstance(response, dict) else len(items)
            all_items.extend(items)
            offset += len(items)
            if not items or offset >= total:
                break

        return all_items

    async def _get_month_aggregated_data(
        self, year: int, month: int
    ) -> Tuple[float, float, float, Dict[str, float], int]:
        """Aggregates positive income, positive expense, net investment outflow, and category breakdown."""
        items = await self._fetch_all_month_transactions(year, month)

        categories = await category_service.list_categories()
        cat_map = {c.id: c.name for c in categories}

        total_income = 0.0
        total_expenses = 0.0
        total_invested = 0.0
        expenses_by_cat: Dict[str, float] = {}
        anomalies_count = 0

        for item in items:
            tx_type = str(item.get("type", "EXPENSE")).upper()
            abs_amount = abs(float(item.get("amount", 0.0)))
            if bool(item.get("is_anomalous", False)):
                anomalies_count += 1

            if tx_type == "INCOME":
                total_income += abs_amount
            elif tx_type == "EXPENSE":
                total_expenses += abs_amount
                cat_id = str(item.get("category_id") or "")
                cat_name = cat_map.get(cat_id, "Sin categoría")
                expenses_by_cat[cat_name] = expenses_by_cat.get(cat_name, 0.0) + abs_amount
            elif tx_type == "INVESTMENT_OUTFLOW":
                total_invested += abs_amount
            elif tx_type == "INVESTMENT_INFLOW":
                total_invested -= abs_amount

        return (
            round(total_income, 2),
            round(total_expenses, 2),
            round(max(0.0, total_invested), 2),
            expenses_by_cat,
            anomalies_count,
        )

    async def get_monthly_report(self, input_data: MonthlyReportInput) -> MonthlyReportDTO:
        """Generates a comprehensive monthly report with savings rate, investments, and top categories."""
        month_name = self.MONTH_NAMES_ES[input_data.month]
        period = f"{month_name} {input_data.year}"

        income, expenses, invested, cat_expenses, anomalies = await self._get_month_aggregated_data(
            input_data.year, input_data.month
        )

        net_savings = round(income - expenses, 2)
        savings_rate = round((net_savings / income * 100.0), 1) if income > 0 else 0.0

        sorted_cats = sorted(cat_expenses.items(), key=lambda x: x[1], reverse=True)
        top_categories = [
            CategorySpendingDTO(
                category_name=name,
                amount=round(amount, 2),
                percentage=round((amount / expenses * 100.0), 1) if expenses > 0 else 0.0,
            )
            for name, amount in sorted_cats[:5]
        ]

        top_cats_str = (
            ", ".join([f"{c.category_name} ({c.amount:.2f}€, {c.percentage:.1f}%)" for c in top_categories[:3]])
            or "Sin gastos"
        )
        summary = (
            f"Informe de {period}: Ingresos de {income:.2f}€, gastos de {expenses:.2f}€ "
            f"y capital destinado a inversión de {invested:.2f}€. "
            f"Ahorro neto operativo: {net_savings:+.2f}€ (Tasa de ahorro: {savings_rate:.1f}%). "
            f"Principales categorías de gasto: {top_cats_str}. "
            f"Gastos anómalos detectados: {anomalies}."
        )

        return MonthlyReportDTO(
            period=period,
            total_income=income,
            total_expenses=expenses,
            total_invested=invested,
            net_savings=net_savings,
            savings_rate_percentage=savings_rate,
            top_categories=top_categories,
            anomalies_count=anomalies,
            executive_summary=summary,
        )

    async def compare_months(self, input_data: CompareMonthsInput) -> MonthComparisonDTO:
        """Compares financial performance between two specific months."""
        m1_name = f"{self.MONTH_NAMES_ES[input_data.month1]} {input_data.year1}"
        m2_name = f"{self.MONTH_NAMES_ES[input_data.month2]} {input_data.year2}"

        inc1, exp1, _, cats1, _ = await self._get_month_aggregated_data(input_data.year1, input_data.month1)
        inc2, exp2, _, cats2, _ = await self._get_month_aggregated_data(input_data.year2, input_data.month2)

        sav1 = round(inc1 - exp1, 2)
        sav2 = round(inc2 - exp2, 2)

        rate1 = round((sav1 / inc1 * 100.0), 1) if inc1 > 0 else 0.0
        rate2 = round((sav2 / inc2 * 100.0), 1) if inc2 > 0 else 0.0

        income_delta = round(inc2 - inc1, 2)
        expenses_delta = round(exp2 - exp1, 2)
        savings_delta = round(sav2 - sav1, 2)

        all_cats = set(cats1.keys()) | set(cats2.keys())
        variations: List[CategoryVariationDTO] = []

        for cat in all_cats:
            amt1 = cats1.get(cat, 0.0)
            amt2 = cats2.get(cat, 0.0)
            diff = round(amt2 - amt1, 2)
            pct = round((diff / amt1 * 100.0), 1) if amt1 > 0 else None

            if diff > 5.0:
                trend = "increased"
            elif diff < -5.0:
                trend = "decreased"
            else:
                trend = "stable"

            variations.append(
                CategoryVariationDTO(
                    category_name=cat,
                    month1_amount=round(amt1, 2),
                    month2_amount=round(amt2, 2),
                    delta_amount=diff,
                    delta_percentage=pct,
                    trend=trend,
                )
            )

        top_increases = sorted([v for v in variations if v.delta_amount > 0], key=lambda x: x.delta_amount, reverse=True)[:3]
        top_savings = sorted([v for v in variations if v.delta_amount < 0], key=lambda x: x.delta_amount)[:3]

        inc_str = ", ".join([f"{v.category_name} (+{v.delta_amount:.2f}€)" for v in top_increases]) or "Ninguna"
        sav_str = ", ".join([f"{v.category_name} ({v.delta_amount:.2f}€)" for v in top_savings]) or "Ninguna"

        analysis = (
            f"Comparativa entre {m1_name} y {m2_name}: "
            f"El gasto total varió en {expenses_delta:+.2f}€ ({exp1:.2f}€ -> {exp2:.2f}€). "
            f"El ahorro neto varió en {savings_delta:+.2f}€ ({sav1:.2f}€ -> {sav2:.2f}€). "
            f"Categorías con mayor incremento de gasto: {inc_str}. "
            f"Categorías con mayor reducción de gasto: {sav_str}."
        )

        return MonthComparisonDTO(
            period1=m1_name,
            period2=m2_name,
            income_period1=inc1,
            income_period2=inc2,
            income_delta=income_delta,
            expenses_period1=exp1,
            expenses_period2=exp2,
            expenses_delta=expenses_delta,
            savings_period1=sav1,
            savings_period2=sav2,
            savings_delta=savings_delta,
            savings_rate_period1=rate1,
            savings_rate_period2=rate2,
            top_increases=top_increases,
            top_savings=top_savings,
            executive_analysis=analysis,
        )

    async def get_expense_anomalies(self, limit: int = 10) -> List[AnomalyDTO]:
        """Retrieves anomalous transactions detected by statistical IQR engine."""
        data = await http_client.get("/analytics/anomalies", params={"limit": limit})
        categories = await category_service.list_categories()
        accounts_summary = await account_service.list_accounts()

        cat_map = {c.id: c.name for c in categories}
        acc_map = {a.id: a.name for a in accounts_summary.accounts}
        anomalies: List[AnomalyDTO] = []

        for item in data:
            cat_id = str(item.get("category_id") or "")
            acc_id = str(item.get("account_id") or "")
            anomalies.append(
                AnomalyDTO(
                    transaction_id=str(item.get("id")),
                    date=str(item.get("transaction_date", ""))[:10],
                    description=item.get("description", "Sin descripción"),
                    amount=round(abs(float(item.get("amount", 0.0))), 2),
                    category_name=cat_map.get(cat_id, "Sin categoría"),
                    account_name=acc_map.get(acc_id, "Cuenta desconocida"),
                    reason="Importe significativamente superior al rango intercuartílico (IQR) habitual para esta categoría.",
                )
            )

        return anomalies

    async def dismiss_anomaly(self, transaction_id: str) -> str:
        """Dismisses an anomaly flag on a transaction."""
        res = await http_client.put(f"/analytics/anomalies/{transaction_id}/dismiss")
        if isinstance(res, dict) and res.get("message"):
            return str(res["message"])
        return f"Alerta de anomalía descartada para la transacción {transaction_id}."


analytics_service = AnalyticsService()

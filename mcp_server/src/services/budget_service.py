from datetime import datetime
from typing import List, Optional, Dict, Any
from src.client.http_client import http_client
from src.services.category_service import category_service
from src.models.budget import BudgetStatusItemDTO, BudgetsOverviewDTO


class BudgetService:
    """Business service for budgets progress and status."""

    async def get_budget_status(
        self,
        month: Optional[int] = None,
        year: Optional[int] = None,
    ) -> BudgetsOverviewDTO:
        """Retrieves active budget and income/investment goal progress per category."""
        now = datetime.now()
        target_month = month or now.month
        target_year = year or now.year

        data = await http_client.get(
            "/budgets",
            params={"month": target_month, "year": target_year},
        )

        budgets: List[BudgetStatusItemDTO] = []
        goals: List[BudgetStatusItemDTO] = []
        total_budgeted = 0.0
        total_spent = 0.0

        for item in data:
            cat_id = str(item.get("category_id", ""))
            cat_name = item.get("category_name", "Sin categoría")
            cat_type = str(item.get("category_type", "EXPENSE")).upper()
            limit = float(item.get("monthly_limit", item.get("limit", 0.0)))
            spent = float(item.get("spent", 0.0))
            remaining = limit - spent
            percentage = (spent / limit * 100.0) if limit > 0 else 0.0

            if cat_type == "EXPENSE":
                is_exceeded = spent > limit
                if percentage >= 100:
                    status = "danger"
                elif percentage >= 80:
                    status = "warning"
                else:
                    status = "ok"

                budgets.append(
                    BudgetStatusItemDTO(
                        category_id=cat_id,
                        category_name=cat_name,
                        category_type=cat_type,
                        limit=round(limit, 2),
                        spent=round(spent, 2),
                        remaining=round(remaining, 2),
                        percentage_spent=round(percentage, 1),
                        is_exceeded=is_exceeded,
                        status=status,
                    )
                )
                total_budgeted += limit
                total_spent += spent
            else:
                status = "goal_reached" if percentage >= 100 else "in_progress"
                goals.append(
                    BudgetStatusItemDTO(
                        category_id=cat_id,
                        category_name=cat_name,
                        category_type=cat_type,
                        limit=round(limit, 2),
                        spent=round(spent, 2),
                        remaining=round(max(0.0, remaining), 2),
                        percentage_spent=round(percentage, 1),
                        is_exceeded=False,
                        status=status,
                    )
                )

        overall_pct = (total_spent / total_budgeted * 100.0) if total_budgeted > 0 else 0.0

        return BudgetsOverviewDTO(
            month=target_month,
            year=target_year,
            total_budgeted=round(total_budgeted, 2),
            total_spent=round(total_spent, 2),
            overall_percentage=round(overall_pct, 1),
            budgets=budgets,
            goals=goals,
        )

    async def set_monthly_budget(
        self,
        category_name: str,
        monthly_limit: float,
        month: Optional[int] = None,
        year: Optional[int] = None,
    ) -> Dict[str, Any]:
        """Sets or updates the monthly budget limit / target for a category."""
        now = datetime.now()
        target_month = month or now.month
        target_year = year or now.year

        cat = await category_service.find_category_by_name(category_name)
        if not cat:
            all_cats = await category_service.list_categories()
            available = ", ".join(f"'{c.name}'" for c in all_cats)
            raise ValueError(
                f"No se encontró la categoría '{category_name}'. Categorías disponibles: {available}"
            )

        payload = {
            "category_id": cat.id,
            "monthly_limit": float(monthly_limit),
            "period_month": target_month,
            "period_year": target_year,
        }
        saved = await http_client.post("/budgets", json_data=payload)
        return {
            "id": str(saved.get("id")),
            "category_name": cat.name,
            "monthly_limit": float(saved.get("monthly_limit", monthly_limit)),
            "month": target_month,
            "year": target_year,
        }


budget_service = BudgetService()

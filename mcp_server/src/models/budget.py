from typing import List
from pydantic import BaseModel


class BudgetStatusItemDTO(BaseModel):
    category_id: str
    category_name: str
    category_type: str = "EXPENSE"
    limit: float
    spent: float
    remaining: float
    percentage_spent: float
    is_exceeded: bool
    status: str  # "ok", "warning" (>80%), "danger" (>=100%), "goal_reached", "in_progress"


class BudgetsOverviewDTO(BaseModel):
    month: int
    year: int
    total_budgeted: float
    total_spent: float
    overall_percentage: float
    budgets: List[BudgetStatusItemDTO]
    goals: List[BudgetStatusItemDTO] = []

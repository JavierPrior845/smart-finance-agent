from typing import List
from pydantic import BaseModel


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

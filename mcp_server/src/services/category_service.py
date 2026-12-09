from typing import List, Optional
from src.client.http_client import http_client
from src.models.category import CategoryDTO, CreateCategoryInput


class CategoryService:
    """Business service for categories management."""

    async def list_categories(self, type_filter: Optional[str] = None) -> List[CategoryDTO]:
        """Retrieves active categories with optional 'expense'/'income'/'investment' filter."""
        data = await http_client.get("/categories")
        categories: List[CategoryDTO] = []

        for item in data:
            if not item.get("is_active", True):
                continue
            cat_type = str(item.get("type", "EXPENSE")).lower()
            if type_filter and cat_type != type_filter.lower():
                continue

            limit_raw = item.get("default_budget_limit")
            categories.append(
                CategoryDTO(
                    id=str(item.get("id")),
                    name=item.get("name", "Sin categoría"),
                    type=cat_type,
                    icon=item.get("icon"),
                    color=item.get("color"),
                    default_budget_limit=float(limit_raw) if limit_raw is not None else None,
                    is_budgetable=bool(item.get("is_budgetable", True)),
                    is_active=bool(item.get("is_active", True)),
                )
            )

        return categories

    async def create_category(self, input_data: CreateCategoryInput) -> CategoryDTO:
        """Creates a new category via REST API."""
        payload = {
            "name": input_data.name.strip(),
            "type": input_data.type.upper(),
            "icon": input_data.icon or "tag",
            "color": input_data.color or "#6366f1",
            "is_budgetable": True,
            "default_budget_limit": input_data.default_budget_limit,
            "is_active": True,
        }

        data = await http_client.post("/categories", json_data=payload)
        limit_raw = data.get("default_budget_limit")
        return CategoryDTO(
            id=str(data.get("id")),
            name=data.get("name"),
            type=str(data.get("type", input_data.type)).lower(),
            icon=data.get("icon"),
            color=data.get("color"),
            default_budget_limit=float(limit_raw) if limit_raw is not None else None,
            is_budgetable=bool(data.get("is_budgetable", True)),
            is_active=bool(data.get("is_active", True)),
        )

    async def find_category_by_name(self, name: str, cat_type: Optional[str] = None) -> Optional[CategoryDTO]:
        """Case-insensitive search for a category by name, falling back across types for net-flow support."""
        target = name.strip().lower()

        def _match(pool: List[CategoryDTO]) -> Optional[CategoryDTO]:
            for cat in pool:
                if cat.name.lower() == target:
                    return cat
            for cat in pool:
                if target in cat.name.lower() or cat.name.lower() in target:
                    return cat
            return None

        if cat_type:
            typed_cats = await self.list_categories(type_filter=cat_type)
            found = _match(typed_cats)
            if found:
                return found

        all_cats = await self.list_categories(type_filter=None)
        return _match(all_cats)


category_service = CategoryService()

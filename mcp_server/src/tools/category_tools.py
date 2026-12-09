from typing import Optional, Literal
from mcp.server.fastmcp import FastMCP
from src.models.category import CreateCategoryInput
from src.services.category_service import category_service


def register(mcp: FastMCP) -> None:
    """Registers category tools into FastMCP server."""

    @mcp.tool(
        name="list_categories",
        description="Lista las categorías activas de gastos, ingresos e inversión registradas en el sistema.",
    )
    async def list_categories(
        category_type: Optional[Literal["expense", "income", "investment"]] = None,
    ) -> str:
        """Args:
            category_type: Filtrar por 'expense' (gasto), 'income' (ingreso) o 'investment' (inversión). Si se omite, devuelve todas.
        """
        try:
            categories = await category_service.list_categories(type_filter=category_type)
            if not categories:
                return "No se encontraron categorías."

            lines = [f"Categorías activas ({len(categories)}):"]
            for c in categories:
                limit_str = f" | Límite/Meta: {c.default_budget_limit:.2f}€" if c.default_budget_limit else ""
                lines.append(f"- {c.name} ({c.type.upper()}){limit_str} | Icono: {c.icon or 'tag'}")
            return "\n".join(lines)
        except Exception as e:
            return f"Error al listar categorías: {str(e)}"

    @mcp.tool(
        name="create_category",
        description="Crea una nueva categoría para organizar gastos, ingresos o inversiones.",
    )
    async def create_category(
        name: str,
        type: Literal["expense", "income", "investment"] = "expense",
        icon: Optional[str] = "tag",
        color: Optional[str] = "#6366f1",
        default_budget_limit: Optional[float] = None,
    ) -> str:
        """Args:
            name: Nombre de la nueva categoría (ej. 'Gimnasio', 'Alimentación').
            type: 'expense' para gastos, 'income' para ingresos o 'investment' para inversiones.
            icon: Icono identificador (ej. 'fitness', 'book', 'wallet').
            color: Color en hexadecimal (ej. '#10b981').
            default_budget_limit: Límite presupuestario o meta mensual opcional en euros.
        """
        try:
            input_data = CreateCategoryInput(
                name=name,
                type=type,
                icon=icon,
                color=color,
                default_budget_limit=default_budget_limit,
            )
            created = await category_service.create_category(input_data)
            return f"Categoría '{created.name}' creada exitosamente con tipo {created.type.upper()}."
        except Exception as e:
            return f"Error al crear categoría: {str(e)}"

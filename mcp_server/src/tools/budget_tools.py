from typing import Optional
from mcp.server.fastmcp import FastMCP
from src.services.budget_service import budget_service


def register(mcp: FastMCP) -> None:
    """Registers budget tools into FastMCP server."""

    @mcp.tool(
        name="get_budget_status",
        description="Consulta el estado de ejecución y cumplimiento de los presupuestos mensuales y metas por categoría.",
    )
    async def get_budget_status(
        month: Optional[int] = None,
        year: Optional[int] = None,
    ) -> str:
        """Args:
            month: Mes opcional (1 a 12). Si se omite, consulta el mes actual.
            year: Año opcional (ej. 2026). Si se omite, consulta el año actual.
        """
        try:
            overview = await budget_service.get_budget_status(month=month, year=year)
            if not overview.budgets and not overview.goals:
                return f"No hay presupuestos ni metas activas configuradas para {overview.month:02d}/{overview.year}."

            lines = [
                f"=== ESTADO DE PRESUPUESTOS ({overview.month:02d}/{overview.year}) ===",
            ]

            if overview.budgets:
                lines.append(
                    f"Presupuesto Gastos Total: {overview.total_budgeted:.2f}€ | "
                    f"Consumido Neto: {overview.total_spent:.2f}€ ({overview.overall_percentage:.1f}%)"
                )
                lines.append("\nLímites de Gasto por Categoría:")
                for b in overview.budgets:
                    indicator = "🔴" if b.status == "danger" else ("🟡" if b.status == "warning" else "🟢")
                    lines.append(
                        f"  {indicator} {b.category_name}: {b.spent:.2f}€ / {b.limit:.2f}€ "
                        f"({b.percentage_spent:.1f}%) | Disponible: {b.remaining:.2f}€"
                    )

            if overview.goals:
                lines.append("\nMetas de Ingreso / Inversión:")
                for g in overview.goals:
                    indicator = "✅" if g.status == "goal_reached" else "🎯"
                    lines.append(
                        f"  {indicator} {g.category_name} ({g.category_type}): {g.spent:.2f}€ / {g.limit:.2f}€ "
                        f"({g.percentage_spent:.1f}%)"
                    )

            return "\n".join(lines)
        except Exception as e:
            return f"Error al consultar presupuestos: {str(e)}"

    @mcp.tool(
        name="set_monthly_budget",
        description="Establece o actualiza el límite presupuestario o meta mensual para una categoría en un mes y año.",
    )
    async def set_monthly_budget(
        category_name: str,
        monthly_limit: float,
        month: Optional[int] = None,
        year: Optional[int] = None,
    ) -> str:
        """Args:
            category_name: Nombre de la categoría (ej. 'Ocio', 'Transporte').
            monthly_limit: Límite mensual en euros (> 0).
            month: Mes opcional (1 a 12, por defecto el actual).
            year: Año opcional (ej. 2026, por defecto el actual).
        """
        try:
            saved = await budget_service.set_monthly_budget(
                category_name=category_name,
                monthly_limit=monthly_limit,
                month=month,
                year=year,
            )
            return (
                f"Presupuesto actualizado: '{saved['category_name']}' fijado en "
                f"{saved['monthly_limit']:.2f}€ para {saved['month']:02d}/{saved['year']}."
            )
        except Exception as e:
            return f"Error al fijar presupuesto mensual: {str(e)}"

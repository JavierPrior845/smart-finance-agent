# 🤖 Smart Finance - Servidor MCP (Model Context Protocol)

Servidor oficial de integración **Model Context Protocol (MCP)** para el Gestor de Finanzas. Permite que Agentes de Inteligencia Artificial (Claude Desktop, Cursor, Antigravity IDE, etc.) interactúen de forma segura y natural con tus finanzas personales e inversiones sin tocar directamente la base de datos.

---

## 🏗️ Arquitectura Desacoplada

El servidor MCP opera como un **cliente externo de la API REST**:
* **Cero invasión:** No se conecta directamente a PostgreSQL ni altera los contenedores Docker en ejecución.
* **Integridad Contable Garantizada:** Todas las operaciones invocan los casos de uso reales de FastAPI (`http://localhost:8000/api/v1`), manteniendo siempre sincronizados los saldos de cuentas, recálculo de PMP en compras DCA, vectores de embedding (`pgvector`) y autenticación JWT.
* **Transporte Estándar:** Utiliza `stdio` (entrada y salida estándar) mediante el framework `FastMCP`.

---

## 🛠️ Catálogo Completo de Herramientas (27 Tools)

### 1. Transacciones e Inbox
| Herramienta | Descripción | Parámetros Clave |
|---|---|---|
| `create_transaction` | Registra un gasto o ingreso actualizando saldo y embeddings automáticamente. | `amount`, `description`, `is_income`, `category_name`, `account_name`, `date` |
| `list_transactions` | Consulta movimientos con filtros combinados de texto, mes/año, cuenta, categoría y fechas. | `limit`, `search`, `month`, `year`, `category_name`, `account_name`, `start_date`, `end_date` |
| `update_transaction` | Modifica un gasto o ingreso existente recalculando los saldos afectados. | `transaction_id`, `amount`, `description`, `is_income`, `category_name`, `account_name`, `date` |
| `delete_transaction` | Elimina un gasto o ingreso y revierte su impacto en el saldo de la cuenta. | `transaction_id` |
| `get_pending_transactions` | Lista borradores pendientes de revisión en el Inbox (p. ej. Telegram). | - |
| `confirm_pending_transaction` | Confirma y asienta un borrador del Inbox pre-rellenando sus campos automáticamente. | `transaction_id`, `description`, `amount`, `is_income`, `category_name`, `account_name` |
| `discard_pending_transaction` | Descarta un borrador pendiente del Inbox sin contabilizarlo. | `transaction_id` |

### 2. Cuentas, Traspasos y Ajustes de Saldo
| Herramienta | Descripción | Parámetros Clave |
|---|---|---|
| `get_accounts_balance` | Consulta todas las cuentas activas y la liquidez total consolidada. | - |
| `transfer_between_accounts` | Traspaso neutro entre dos cuentas propias (soporta fecha histórica opcional). | `source_account_name`, `destination_account_name`, `amount`, `description`, `date` |
| `adjust_account_balance` | Ajusta directamente el saldo (`SET`, `ADD`, `SUBTRACT`) sin computar gasto/ingreso. | `account_name`, `amount`, `mode`, `description` |
| `create_account` | Crea una nueva cuenta bancaria, wallet, efectivo o broker (con fondeo opcional). | `name`, `account_type`, `initial_balance`, `source_account_name` |

### 3. Cartera de Inversiones y DCA
| Herramienta | Descripción | Parámetros Clave |
|---|---|---|
| `list_investments` | Lista la cartera con unidades, PMP, capital invertido, precio actual y PnL latente. | `only_open`, `include_live_quotes` |
| `get_investment_quote` | Consulta cotización en tiempo real en Yahoo Finance. | `ticker` |
| `create_investment` | Abre una nueva posición de inversión descontando el capital de la cuenta elegida. | `name`, `broker`, `asset_type`, `ticker`, `invested_amount`, `units_qty`, `average_buy_price`, `source_account_name` |
| `buy_more_investment` | Registra una compra adicional (DCA) por nombre/ticker recalculando PMP y saldo. | `asset_query`, `total_amount`, `units`, `unit_price`, `source_account_name`, `notes` |
| `sell_investment` | Registra venta parcial o cierre total (`sell_all=True`) e ingresa liquidez en cuenta. | `asset_query`, `units`, `unit_price`, `total_amount`, `sell_all`, `destination_account_name` |
| `get_investment_movements` | Historial cronológico de compras DCA y ventas de un activo. | `asset_query` |
| `sync_investments` | Sincroniza snapshots históricos diarios con Yahoo Finance. | - |

### 4. Categorías, Presupuestos y Analítica
| Herramienta | Descripción | Parámetros Clave |
|---|---|---|
| `list_categories` | Lista categorías activas (`expense`, `income`, `investment`). | `category_type` |
| `create_category` | Crea una nueva categoría de gasto, ingreso o inversión. | `name`, `type`, `icon`, `color`, `default_budget_limit` |
| `get_budget_status` | Evalúa presupuestos de gasto y metas de ingreso/inversión del mes. | `month`, `year` |
| `set_monthly_budget` | Fija o actualiza el presupuesto o meta mensual de una categoría. | `category_name`, `monthly_limit`, `month`, `year` |
| `get_financial_kpis` | Consulta Patrimonio Neto en tiempo real, ingresos/gastos del mes y tasa de ahorro. | - |
| `get_monthly_report` | Informe ejecutivo mensual con ingresos, gastos, inversión, ahorro y top categorías. | `year`, `month` |
| `compare_months` | Compara dos meses cualesquiera con análisis delta por categoría. | `year1`, `month1`, `year2`, `month2` |
| `get_expense_anomalies` | Lista gastos atípicos detectados por el motor estadístico IQR. | `limit` |
| `dismiss_expense_anomaly` | Descarta una alerta de gasto anómalo confirmándolo como legítimo. | `transaction_id` |

---

## 🚀 Instalación y Configuración

### 1. Crear entorno virtual e instalar dependencias
```bash
cd mcp_server
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### 2. Configurar variables de entorno
Copia la plantilla `.env.example`:
```bash
cp .env.example .env
```
Configura tus credenciales o un token JWT en `.env`:
```env
SMART_FINANCE_API_BASE_URL=http://localhost:8000/api/v1
SMART_FINANCE_EMAIL=tu_usuario@ejemplo.com
SMART_FINANCE_PASSWORD=tu_contraseña
# O alternativamente un token JWT directo:
# SMART_FINANCE_ACCESS_TOKEN=eyJ...
```

---

## 🧪 Pruebas y Validación Visual (MCP Inspector)

```bash
cd mcp_server
npx @modelcontextprotocol/inspector .venv/bin/python main.py
```

---

## 🔌 Configuración en Clientes de IA

### Claude Desktop (`claude_desktop_config.json`)
```json
{
  "mcpServers": {
    "smart-finance": {
      "command": "/home/usuario/Documentos/projects/GestorFinanzas/smart-finance-agent/mcp_server/.venv/bin/python",
      "args": [
        "/home/usuario/Documentos/projects/GestorFinanzas/smart-finance-agent/mcp_server/main.py"
      ]
    }
  }
}
```

### Antigravity IDE (`mcp_config.json`)
```json
{
  "mcpServers": {
    "smart-finance": {
      "command": "/home/usuario/Documentos/projects/GestorFinanzas/smart-finance-agent/mcp_server/.venv/bin/python",
      "args": [
        "/home/usuario/Documentos/projects/GestorFinanzas/smart-finance-agent/mcp_server/main.py"
      ]
    }
  }
}
```

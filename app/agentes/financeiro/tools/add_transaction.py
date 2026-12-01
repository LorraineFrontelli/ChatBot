import logging
from typing import Optional, Tuple

from psycopg2.extensions import cursor
from langchain.tools import tool
from langchain_core.runnables import RunnableConfig
from pydantic import BaseModel, Field

from app.infra.database.unidade_de_trabalho import cursor_do_turno
from app.agentes.financeiro.tools.utils import resolve_type_id, resolve_category_id

logger = logging.getLogger(__name__)


class AddTransactionArgs(BaseModel):
    amount: float = Field(..., description="Valor da transação (use positivo).")
    source_text: str = Field(..., description="Texto original do usuário.")
    occurred_at: Optional[str] = Field(
        default=None,
        description="Data da transação segundo o prompt do usuário; se ausente, usa NOW() no banco.",
    )
    type_id: Optional[int] = Field(
        default=None,
        description="ID em transaction_types (1=INCOME, 2=EXPENSES, 3=TRANSFER).",
    )
    type_name: Optional[str] = Field(
        default=None, description="Nome do tipo: INCOME | EXPENSES | TRANSFER."
    )
    category_id: Optional[int] = Field(
        default=None, description="FK de categories (opcional)."
    )
    category_name: Optional[str] = Field(
        default="outros",
        description="Nome da categoria: comida | besteira | estudo | férias | transporte | moradia | saúde | lazer | contas | investimento | presente | outros",
    )
    description: Optional[str] = Field(
        default=None, description="Descrição (opcional)."
    )
    payment_method: Optional[str] = Field(
        default=None, description="Forma de pagamento (opcional)."
    )


def _insert_with_date(cur: cursor, *args: Tuple[float, int, int, str, str, str, str, int]):
    cur.execute(
        """
        INSERT INTO transactions
            (amount, type, category_id, description, payment_method, occurred_at, source_text, user_id)
        VALUES
            (%s, %s, %s, %s, %s, %s::timestamptz, %s, %s)
        RETURNING id, occurred_at;
        """,
        args,
    )


def _insert_without_date(cur: cursor, *args: Tuple[float, int, int, str, str, str, int]):
    cur.execute(
        """
        INSERT INTO transactions
            (amount, type, category_id, description, payment_method, occurred_at, source_text, user_id)
        VALUES
            (%s, %s, %s, %s, %s, NOW(), %s, %s)
        RETURNING id, occurred_at;
        """,
        args,
    )


@tool("add_transaction", args_schema=AddTransactionArgs)
def add_transaction(
    amount: float,
    source_text: str,
    config: RunnableConfig,
    occurred_at: Optional[str] = None,
    type_id: Optional[int] = None,
    type_name: Optional[str] = None,
    category_id: Optional[int] = None,
    category_name: Optional[str] = "outros",
    description: Optional[str] = None,
    payment_method: Optional[str] = None,
) -> dict:
    """Insere uma transação financeira no banco de dados Postgres."""
    logger.info("add_transaction tool called")
    user_id = (config or {}).get("configurable", {}).get("user_id")
    if user_id is None:
        logger.error("add_transaction chamada sem user_id no config")
        return {"status": "error", "message": "Não foi possível identificar o usuário."}
    try:
        with cursor_do_turno(config) as cur:
            resolved_type_id = resolve_type_id(cur, type_id, type_name)
            if not resolved_type_id:
                logger.error("Type id not resolved: (%s, %s)", type_id, type_name)
                return {"status": "error", "message": "Tipo inválido (use type_id ou type_name: INCOME/EXPENSES/TRANSFER)."}
            logger.debug("Type id resolved: %s", resolved_type_id)

            resolved_category_id = resolve_category_id(cur, category_id, category_name)
            if not resolved_category_id:
                logger.error("Category id not resolved: (%s, %s)", category_id, category_name)
                return {"status": "error", "message": "Categoria inválida (use category_id ou category_name: comida/besteira/estudo/férias/transporte/moradia/saúde/lazer/contas/investimento/presente/outros)"}
            logger.debug("Category id resolved: %s", resolved_category_id)

            if occurred_at:
                _insert_with_date(cur, amount, resolved_type_id, resolved_category_id, description, payment_method, occurred_at, source_text, user_id)
            else:
                _insert_without_date(cur, amount, resolved_type_id, resolved_category_id, description, payment_method, source_text, user_id)

            new_id, occurred = cur.fetchone()
            logger.info("Transaction added successfully: id=%s, occurred_at=%s", new_id, occurred)
            return {"status": "ok", "id": new_id, "occurred_at": str(occurred)}

    except Exception as e:
        logger.exception("Exception raised while trying to add transaction to database")
        return {"status": "error", "message": str(e)}
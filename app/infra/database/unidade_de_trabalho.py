"""Unidade de trabalho por turno: as escritas do Postgres só viram permanentes
depois do veredito do juiz.

As tools de escrita pedem o cursor por `cursor_do_turno(config)`. Se o config
traz um `turno_id`, todas as escritas daquele turno compartilham UMA conexão,
sem commit. O juiz_node chama `finalizar_turno(turno_id, aprovado)`: aprovado
confirma, qualquer outra coisa desfaz. O `finally` de executar_fluxo chama
`finalizar_turno(turno_id, False)` de novo, então exceção em qualquer nó também
desfaz. Se o processo morrer, o Postgres desfaz a transação aberta quando a
conexão cai.

Sem `turno_id` (servidor MCP, scripts) o comportamento é o de sempre: commit
imediato por get_cursor().

A chave é o turno_id no `configurable`, não um contextvar: o LangGraph copia o
contexto sem os nossos valores (ver observability.py)."""

import logging
import threading
from contextlib import contextmanager

from app.infra.database.postgres_client import _get_pool, get_cursor

logger = logging.getLogger(__name__)


class _Turno:
    def __init__(self, conn):
        self.conn = conn
        self.lock = threading.RLock()
        self.savepoint = 0


_lock = threading.Lock()
_abertos: dict[str, _Turno] = {}


def _turno_id(config) -> str | None:
    return ((config or {}).get("configurable") or {}).get("turno_id")


def _obter(turno_id: str) -> _Turno:
    with _lock:
        turno = _abertos.get(turno_id)
        if turno is None:
            turno = _Turno(_get_pool().getconn())
            _abertos[turno_id] = turno
        return turno


@contextmanager
def cursor_do_turno(config):
    turno_id = _turno_id(config)
    if not turno_id:
        with get_cursor() as cur:
            yield cur
        return

    turno = _obter(turno_id)
    with turno.lock:
        turno.savepoint += 1
        nome = f"sp_{turno.savepoint}"
        with turno.conn.cursor() as cur:
            cur.execute(f"SAVEPOINT {nome}")
            try:
                yield cur
            except Exception:
                cur.execute(f"ROLLBACK TO SAVEPOINT {nome}")
                raise
            else:
                cur.execute(f"RELEASE SAVEPOINT {nome}")


def finalizar_turno(turno_id: str | None, aprovado: bool) -> bool:
    """Confirma (aprovado) ou desfaz o turno e devolve a conexão ao pool.
    Idempotente: sem nada aberto, não faz nada e devolve False."""
    if not turno_id:
        return False
    with _lock:
        turno = _abertos.pop(turno_id, None)
    if turno is None:
        return False
    with turno.lock:
        try:
            if aprovado:
                turno.conn.commit()
            else:
                turno.conn.rollback()
        except Exception:
            try:
                turno.conn.rollback()
            except Exception:
                pass
            raise
        finally:
            _get_pool().putconn(turno.conn)
    logger.info("[turno %s] %s", turno_id, "commit" if aprovado else "rollback")
    return True

import time
from collections import defaultdict, deque
from threading import Lock

from fastapi import HTTPException, Request, status

_eventos: dict[str, deque] = defaultdict(deque)
_trava = Lock()


def limitar(request: Request, nome: str, maximo: int, janela_segundos: int) -> None:
    origem = request.client.host if request.client else "desconhecido"
    chave = f"{nome}:{origem}"
    agora = time.monotonic()
    with _trava:
        fila = _eventos[chave]
        while fila and agora - fila[0] > janela_segundos:
            fila.popleft()
        if len(fila) >= maximo:
            raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "muitas tentativas, aguarde um pouco")
        fila.append(agora)


def limpar() -> None:
    with _trava:
        _eventos.clear()

import logging

import psycopg2
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pymongo.errors import PyMongoError

from app.core.config.settings import validar_config
from app.routes import auth, chat, monitor, perfil, session

logger = logging.getLogger(__name__)

app = FastAPI(
    title="Girafinha Finanças",
    version="0.1.0",
    docs_url=None,
    redoc_url=None,
    openapi_url=None,
)

CABECALHOS_SEGURANCA = {
    "Content-Security-Policy": (
        "default-src 'self'; script-src 'self'; "
        "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; "
        "font-src https://fonts.gstatic.com; img-src 'self' data:; connect-src 'self'; "
        "frame-ancestors 'none'; base-uri 'self'; form-action 'self'"
    ),
    "X-Frame-Options": "DENY",
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
    "Cache-Control": "no-store",
}


@app.middleware("http")
async def cabecalhos_de_seguranca(request: Request, call_next):
    resposta = await call_next(request)
    for nome, valor in CABECALHOS_SEGURANCA.items():
        resposta.headers[nome] = valor
    return resposta


@app.exception_handler(psycopg2.OperationalError)
async def erro_conexao_postgres(request: Request, exc: psycopg2.OperationalError):
    logger.exception("Postgres indisponível")
    return JSONResponse(
        status_code=503,
        content={"detail": "Não foi possível acessar o banco de dados. Confira DATABASE_URL e se o banco está no ar."},
    )


@app.exception_handler(psycopg2.Error)
async def erro_postgres(request: Request, exc: psycopg2.Error):
    logger.exception("Erro no Postgres")
    return JSONResponse(
        status_code=500,
        content={"detail": "O banco de dados recusou a operação: a estrutura das tabelas pode não ser a esperada pelo código."},
    )


@app.exception_handler(PyMongoError)
async def erro_mongo(request: Request, exc: PyMongoError):
    logger.exception("Erro no MongoDB")
    return JSONResponse(
        status_code=503,
        content={"detail": "Não foi possível usar o MongoDB. Confira MONGODB_URI, MONGODB_DB e o acesso de rede no Atlas."},
    )


for _problema in validar_config():
    print(f"[config] ATENÇÃO: {_problema}")


@app.get("/health")
def health() -> dict:
    return {"status": "ok" if not validar_config() else "atencao"}


app.include_router(auth.router)
app.include_router(chat.router)
app.include_router(perfil.router)
app.include_router(session.router)
app.include_router(monitor.router)

app.mount("/", StaticFiles(directory="app/frontend", html=True), name="frontend")

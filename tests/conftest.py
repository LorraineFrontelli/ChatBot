import os
import sys
import types

os.environ.update(
    GEMINI_API_KEY="x",
    GROQ_API_KEY="x",
    DATABASE_URL="postgresql://u:p@localhost/db",
    MONGODB_URI="mongodb://localhost:27017",
    MONGODB_DB="teste",
    QDRANT_URL="http://localhost:6333",
    QDRANT_API_KEY="x",
    JWT_SECRET="s" * 40,
)

grafo = types.ModuleType("app.workflow.graph")
grafo.executar_fluxo = lambda *a, **k: {
    "resposta": "ok",
    "agentes_chamados": [],
    "pergunta_anonimizada": "",
}
sys.modules["app.workflow.graph"] = grafo

import pytest

import app.routes.chat as rota_chat
from app.core import rate_limit


@pytest.fixture(autouse=True)
def memoria_falsa(monkeypatch):
    monkeypatch.setattr(rota_chat, "salvar_mensagem", lambda *a, **k: None)
    monkeypatch.setattr(rota_chat, "timestamp_ultima_mensagem", lambda *a, **k: None)


@pytest.fixture(autouse=True)
def limpar_limites():
    rate_limit.limpar()
    yield
    rate_limit.limpar()

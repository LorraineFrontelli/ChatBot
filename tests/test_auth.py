import time

import jwt
import pytest
from fastapi.testclient import TestClient

import app.security as seguranca
from app.core.config.settings import settings
from app.main import app
from app.routes import auth as rota_auth
from app.security import ALGORITHM, criar_token

cliente = TestClient(app)

USUARIOS: dict[str, dict] = {}


@pytest.fixture(autouse=True)
def banco_falso(monkeypatch):
    USUARIOS.clear()

    def buscar(email):
        return USUARIOS.get(email.lower())

    def criar(nome, email, senha_hash):
        novo = {"id": len(USUARIOS) + 1, "nome": nome, "email": email, "senha_hash": senha_hash}
        USUARIOS[email.lower()] = novo
        return {k: novo[k] for k in ("id", "nome", "email")}

    monkeypatch.setattr(rota_auth, "buscar_usuario_por_email", buscar)
    monkeypatch.setattr(rota_auth, "criar_usuario", criar)
    monkeypatch.setattr(seguranca, "usuario_existe", lambda uid: any(u["id"] == uid for u in USUARIOS.values()))


def cadastrar(email="Ana@Exemplo.com", senha="senha1234", nome="  Ana  "):
    return cliente.post("/register", json={"nome": nome, "email": email, "senha": senha})


def test_cadastro_normaliza_email_e_nome():
    r = cadastrar()
    assert r.status_code == 201
    assert r.json()["email"] == "ana@exemplo.com"
    assert r.json()["nome"] == "Ana"


def test_email_em_outra_caixa_nao_duplica_e_faz_login():
    cadastrar(email="ana@exemplo.com")
    assert cadastrar(email="ANA@EXEMPLO.COM").status_code == 400
    r = cliente.post("/login", json={"email": "ANA@exemplo.com", "senha": "senha1234"})
    assert r.status_code == 200


def test_cadastro_fechado(monkeypatch):
    monkeypatch.setattr(settings, "ALLOW_REGISTRATION", False)
    assert cadastrar().status_code == 403


def test_limite_de_tentativas_de_login(monkeypatch):
    monkeypatch.setattr(settings, "RATE_LIMIT_AUTH_MAX", 3)
    codigos = [
        cliente.post("/login", json={"email": "a@a.com", "senha": "errada123"}).status_code
        for _ in range(4)
    ]
    assert codigos == [401, 401, 401, 429]


@pytest.mark.parametrize(
    "senha", ["curta", "x" * 129, "a" * 40 + "ç" * 20, "senha\x001234"]
)
def test_senha_invalida(senha):
    assert cadastrar(senha=senha).status_code == 422


def test_nome_vazio_ou_longo():
    assert cadastrar(nome="   ").status_code == 422
    assert cadastrar(nome="n" * 101).status_code == 422


def test_token_valido_e_chat():
    cadastrar(email="b@b.com")
    token = criar_token(1)
    r = cliente.post(
        "/chat",
        json={"session_id": "abc", "pergunta": "oi"},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert r.status_code != 401


def test_token_sem_exp_e_de_usuario_inexistente():
    sem_exp = jwt.encode({"user_id": 1}, settings.JWT_SECRET.get_secret_value(), algorithm=ALGORITHM)
    r = cliente.get("/monitor", headers={"Authorization": f"Bearer {sem_exp}"})
    assert r.status_code == 401
    inexistente = criar_token(999)
    r = cliente.get("/monitor", headers={"Authorization": f"Bearer {inexistente}"})
    assert r.status_code == 401


def test_token_expirado():
    cadastrar(email="c@c.com")
    velho = jwt.encode(
        {"user_id": 1, "exp": int(time.time()) - 10}, settings.JWT_SECRET.get_secret_value(), algorithm=ALGORITHM
    )
    r = cliente.get("/monitor", headers={"Authorization": f"Bearer {velho}"})
    assert r.status_code == 401


def test_limites_de_entrada_do_chat():
    cadastrar(email="d@d.com")
    h = {"Authorization": f"Bearer {criar_token(1)}"}
    assert cliente.post("/chat", json={"session_id": "a", "pergunta": "x" * 4001}, headers=h).status_code == 422
    assert cliente.post("/chat", json={"session_id": "a b$", "pergunta": "oi"}, headers=h).status_code == 422
    assert cliente.post("/chat", json={"session_id": "s" * 129, "pergunta": "oi"}, headers=h).status_code == 422


def test_perfil_recusa_infinito_e_restricao_longa():
    cadastrar(email="e@e.com")
    h = {"Authorization": f"Bearer {criar_token(1)}"}
    base = {
        "renda_mensal": 6000,
        "gasto_fixo_mensal": 3000,
        "horizonte_meses": 12,
        "perfil_investidor": "moderado",
        "restricoes": ["a"],
    }
    assert cliente.post("/perfil", json={**base, "renda_mensal": 1e12}, headers=h).status_code == 422
    assert cliente.post("/perfil", json={**base, "restricoes": ["a" * 201]}, headers=h).status_code == 422


def test_docs_fechados_e_cabecalhos():
    for caminho in ("/docs", "/openapi.json", "/redoc"):
        assert cliente.get(caminho).status_code == 404
    r = cliente.get("/health")
    assert r.json() == {"status": "ok"}
    assert "default-src 'self'" in r.headers["content-security-policy"]
    assert r.headers["x-frame-options"] == "DENY"
    assert r.headers["cache-control"] == "no-store"
    assert r.headers["x-content-type-options"] == "nosniff"
    assert "access-control-allow-origin" not in cliente.get("/health", headers={"Origin": "http://x.com"}).headers


def test_falha_do_banco_vira_mensagem_clara(monkeypatch):
    import psycopg2

    def quebra(email):
        raise psycopg2.OperationalError("connection refused")

    monkeypatch.setattr(rota_auth, "buscar_usuario_por_email", quebra)
    clientes = TestClient(app, raise_server_exceptions=False)
    r = clientes.post("/register", json={"nome": "A", "email": "a@a.com", "senha": "senha1234"})
    assert r.status_code == 503
    assert "banco de dados" in r.json()["detail"]


def test_me_exige_token_valido():
    assert cliente.get("/me").status_code == 401
    cadastrar(email="m@m.com")
    r = cliente.get("/me", headers={"Authorization": f"Bearer {criar_token(1)}"})
    assert r.json() == {"user_id": 1}

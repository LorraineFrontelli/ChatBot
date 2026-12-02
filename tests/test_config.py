import subprocess
import sys

from pydantic import SecretStr

from app.core.config.settings import settings

ENV_BASE = {
    "GEMINI_API_KEY": "chave-gemini-secreta",
    "GROQ_API_KEY": "chave-groq-secreta",
    "DATABASE_URL": "postgresql://u:senha-secreta@localhost/db",
    "MONGODB_URI": "mongodb://u:senha-mongo@localhost:27017",
    "MONGODB_DB": "teste",
    "QDRANT_URL": "http://localhost:6333",
    "QDRANT_API_KEY": "chave-qdrant-secreta",
    "JWT_SECRET": "s" * 40,
}


def rodar(env):
    return subprocess.run(
        [sys.executable, "-c", "from app.core.config.settings import settings"],
        env={**env, "PATH": "", "SYSTEMROOT": ""},
        capture_output=True,
        text=True,
    )


def test_segredos_nao_aparecem_na_representacao():
    texto = repr(settings) + str(settings)
    for valor in ("senha-secreta", "chave-groq", "s" * 40):
        assert valor not in texto
    assert isinstance(settings.JWT_SECRET, SecretStr)


def test_variavel_ausente_cita_o_nome_e_nunca_o_valor():
    env = {k: v for k, v in ENV_BASE.items() if k != "MONGODB_DB"}
    r = rodar(env)
    assert r.returncode != 0
    assert "MONGODB_DB" in r.stderr
    for valor in ("senha-secreta", "chave-groq-secreta", "senha-mongo"):
        assert valor not in r.stderr


def test_jwt_secret_curto_e_recusado_sem_mostrar_o_valor():
    r = rodar({**ENV_BASE, "JWT_SECRET": "curto-demais"})
    assert r.returncode != 0
    assert "JWT_SECRET" in r.stderr
    assert "curto-demais" not in r.stderr

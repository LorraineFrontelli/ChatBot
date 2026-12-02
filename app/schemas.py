from typing import Literal

from pydantic import BaseModel, EmailStr, Field, field_validator, model_validator


class UserCreate(BaseModel):
    """O que o navegador envia no POST /register."""
    nome: str = Field(..., min_length=1, max_length=100, examples=["Lorraine"])
    email: EmailStr = Field(..., max_length=150)
    senha: str = Field(..., max_length=128, examples=["minhasenha123"])

    @field_validator("nome")
    @classmethod
    def limpa_nome(cls, v: str) -> str:
        v = v.strip()
        if not v or "\x00" in v:
            raise ValueError("nome inválido")
        return v

    @field_validator("email")
    @classmethod
    def normaliza_email(cls, v: str) -> str:
        return v.strip().lower()

    @field_validator("senha")
    @classmethod
    def valida_senha(cls, v: str) -> str:
        if len(v) < 8:
            raise ValueError("senha precisa ter no mínimo 8 caracteres")
        if len(v.encode("utf-8")) > 72 or "\x00" in v:
            raise ValueError("senha inválida: use até 72 bytes e sem caractere nulo")
        return v


class UserOut(BaseModel):
    """O que a API devolve no POST /register."""
    id:    int
    nome:  str
    email: EmailStr


class LoginRequest(BaseModel):
    """O que o navegador envia no POST /login."""
    email: EmailStr = Field(..., max_length=150)
    senha: str = Field(..., max_length=128)

    @field_validator("email")
    @classmethod
    def normaliza_email(cls, v: str) -> str:
        return v.strip().lower()


class TokenResponse(BaseModel):
    """O que a API devolve no POST /login."""
    access_token: str
    token_type:   str = "bearer"


class ChatRequest(BaseModel):
    """O que o navegador envia no POST /chat"""
    session_id: str = Field(..., min_length=1, max_length=128, pattern=r"^[A-Za-z0-9_-]+$", examples=["id_usuario"])
    pergunta: str = Field(..., min_length=1, max_length=4000, examples=["Gastei 50 reais no mercado"])

class ChatResponse(BaseModel):
    """O que a API devolve no POST /chat."""
    resposta:         str
    agentes_chamados: list[str] = Field(default_factory=list)


class EncerrarSessaoRequest(BaseModel):
    """O que o navegador envia no POST /session/end."""
    session_id: str = Field(..., min_length=1, max_length=128, pattern=r"^[A-Za-z0-9_-]+$", examples=["id_usuario"])


class SessionResponse(BaseModel):
    """O que a API devolve no POST /session/end."""
    session_id: str
    resumo:     str | None = None


class PerfilRequest(BaseModel):
    """O que a tela Perfil envia no POST /perfil.

    Não leva `user_id`: o usuário vem do token, como em /chat. Salvar de
    novo substitui o cadastro inteiro, restrições incluídas — não é um
    PATCH incremental."""
    renda_mensal:       float = Field(..., gt=0, lt=1_000_000_000, allow_inf_nan=False, examples=[6000])
    gasto_fixo_mensal:   float = Field(..., ge=0, lt=1_000_000_000, allow_inf_nan=False, examples=[3800])
    horizonte_meses:     int = Field(..., ge=1, le=120, examples=[18])
    perfil_investidor:   Literal["conservador", "moderado", "arrojado"]
    restricoes:          list[str] = Field(..., min_length=1, max_length=5)

    @field_validator("restricoes")
    @classmethod
    def valida_restricoes(cls, v: list[str]) -> list[str]:
        limpas = [texto.strip() for texto in v]
        if any(texto == "" for texto in limpas):
            raise ValueError("restrições não podem ser vazias")
        if any(len(texto) > 200 for texto in limpas):
            raise ValueError("cada restrição pode ter no máximo 200 caracteres")
        return limpas

    @model_validator(mode="after")
    def valida_gasto_menor_que_renda(self) -> "PerfilRequest":
        if self.gasto_fixo_mensal >= self.renda_mensal:
            raise ValueError("gasto_fixo_mensal precisa ser menor que renda_mensal")
        return self


class PerfilResponse(PerfilRequest):
    """O que a API devolve no POST /perfil: o perfil que ficou salvo."""
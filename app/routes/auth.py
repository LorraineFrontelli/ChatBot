import logging

from fastapi import APIRouter, Depends, HTTPException, Request, status
from psycopg2.errors import UniqueViolation

from app.core.config.settings import settings
from app.core.rate_limit import limitar
from app.infra.database.users_repo import buscar_usuario_por_email, criar_usuario
from app.schemas import LoginRequest, TokenResponse, UserCreate, UserOut
from app.security import criar_token, get_current_user_id, hash_senha, verifica_senha

logger = logging.getLogger(__name__)

router = APIRouter(tags=["auth"])


def _limitar_auth(request: Request, nome: str) -> None:
    limitar(request, nome, settings.RATE_LIMIT_AUTH_MAX, settings.RATE_LIMIT_AUTH_WINDOW_SECONDS)


@router.post("/register", response_model=UserOut, status_code=status.HTTP_201_CREATED)
def register(usuario: UserCreate, request: Request) -> UserOut:
    if not settings.ALLOW_REGISTRATION:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "cadastro desativado")
    _limitar_auth(request, "register")
    if buscar_usuario_por_email(usuario.email):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "email já cadastrado")

    try:
        novo = criar_usuario(usuario.nome, usuario.email, hash_senha(usuario.senha))
    except UniqueViolation:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "email já cadastrado") from None
    logger.info("Usuário registrado: id=%s", novo["id"])
    return UserOut(**novo)


@router.post("/login", response_model=TokenResponse)
def login(credenciais: LoginRequest, request: Request) -> TokenResponse:
    _limitar_auth(request, "login")
    usuario = buscar_usuario_por_email(credenciais.email)
    if not usuario or not verifica_senha(credenciais.senha, usuario["senha_hash"]):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "credenciais inválidas")

    token = criar_token(usuario["id"])
    return TokenResponse(access_token=token)


@router.get("/me")
def me(user_id: int = Depends(get_current_user_id)) -> dict:
    return {"user_id": user_id}

import os
import secrets
import time
import base64
import bcrypt
import jwt
import re
from typing import Optional, Dict, Any
from fastapi import HTTPException, Security, status, Request
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials

try:
    from backend.core import config
except ImportError:
    from core import config


SENHA_PADRAO_SISTEMA = os.getenv("DEFAULT_USER_PASSWORD", "").strip()


def validate_password_complexity(password: str) -> None:
    """
    Valida a complexidade da senha:
    - Mínimo de 8 caracteres
    - Pelo menos uma letra maiúscula [A-Z]
    - Pelo menos uma letra minúscula [a-z]
    - Pelo menos um número [0-9]
    - Pelo menos um caractere especial
    """
    pwd = password or ""
    if len(pwd) < 8:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="A senha deve ter no mínimo 8 caracteres.")
    if not re.search(r"[A-Z]", pwd):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="A senha deve conter pelo menos uma letra maiúscula."
        )
    if not re.search(r"[a-z]", pwd):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="A senha deve conter pelo menos uma letra minúscula."
        )
    if not re.search(r"\d", pwd):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="A senha deve conter pelo menos um número.")
    if not re.search(r"[!@#$%^&*()_+\-=\[\]{};':\"\\|,.<>\/?~`]", pwd):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="A senha deve conter pelo menos um caractere especial."
        )


security_scheme = HTTPBearer(auto_error=False)


def _get_signing_key() -> bytes:
    # Decodifica a chave base64
    if not config.JWT_SECRET:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="JWT_SECRET não configurado no ambiente da aplicação.",
        )
    return base64.b64decode(config.JWT_SECRET)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verifica se a senha em texto puro bate com o hash BCrypt."""
    if not plain_password or not hashed_password:
        return False
    try:
        return bcrypt.checkpw(plain_password.encode("utf-8"), hashed_password.encode("utf-8"))
    except Exception:
        return False


def hash_password(plain_password: str) -> str:
    """Gera o hash BCrypt para nova senha."""
    salt = bcrypt.gensalt(rounds=10)
    return bcrypt.hashpw(plain_password.encode("utf-8"), salt).decode("utf-8")


def create_access_token(data: Dict[str, Any], expires_delta_seconds: Optional[int] = None) -> str:
    """Gera um token JWT com algoritmo HS384 compatível com o Spring Boot."""
    to_encode = data.copy()
    now = int(time.time())
    expire = now + (expires_delta_seconds if expires_delta_seconds else config.JWT_EXPIRATION_SECONDS)

    to_encode.update({"iat": now, "exp": expire})

    encoded_jwt = jwt.encode(to_encode, _get_signing_key(), algorithm=config.JWT_ALGORITHM)
    return encoded_jwt


def decode_access_token(token: str) -> Dict[str, Any]:
    """Decodifica e valida o token JWT."""
    try:
        payload = jwt.decode(token, _get_signing_key(), algorithms=[config.JWT_ALGORITHM])
        return payload
    except jwt.ExpiredSignatureError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Token expirado. Por favor, realize novo login."
        )
    except jwt.InvalidTokenError:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Token de autenticação inválido.")


def get_current_user(credentials: Optional[HTTPAuthorizationCredentials] = Security(security_scheme)) -> Dict[str, Any]:
    """Dependency do FastAPI para extrair o usuário autenticado a partir do Bearer Token."""
    if not credentials or not credentials.credentials:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Autenticação necessária.")
    return decode_access_token(credentials.credentials)


def check_moderador_permission(current_user: Dict[str, Any]) -> None:
    """Garante que apenas usuários com perfil MODERADOR tenham acesso."""
    user_role = (current_user.get("role") or "").upper()
    user_cargo = (current_user.get("cargo") or "").upper()

    if user_role != "MODERADOR" and "MODERADOR" not in user_cargo:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail="Acesso restrito exclusivamente ao perfil Moderador."
        )


# Perfis que enxergam TODA a operação (somente leitura). A escrita continua restrita a MODERADOR
# (todos os cadastros) e a SUPERVISOR identificado (a própria equipe).
FULL_VISIBILITY_ROLES = frozenset({"MODERADOR", "ADMIN", "GERENTE", "COORDENADOR"})
_FULL_VISIBILITY_CARGO = re.compile(r"\b(MODERADOR|GERENTE|COORDENADOR)\b")


def has_full_visibility(current_user: Dict[str, Any]) -> bool:
    """
    Indica se o usuário pode LER toda a operação (todos os técnicos, equipes e bases).
    Vale para moderador, administrador, gerente e coordenador, pelo `role` ou pelo `cargo`
    (palavra inteira, para que "Assistente Administrativo" não conte como administrador).
    Não concede nenhuma permissão de escrita.
    """
    role = (current_user.get("role") or "").upper()
    cargo = (current_user.get("cargo") or "").upper()
    return role in FULL_VISIBILITY_ROLES or bool(_FULL_VISIBILITY_CARGO.search(cargo))


def get_current_moderador(current_user: Dict[str, Any] = Security(get_current_user)) -> Dict[str, Any]:
    """Dependency do FastAPI para garantir que o usuário autenticado seja MODERADOR."""
    check_moderador_permission(current_user)
    return current_user


async def require_moderador_or_service_key(
    request: Request, credentials: Optional[HTTPAuthorizationCredentials] = Security(security_scheme)
) -> Dict[str, Any]:
    """
    Validador duplo para rotinas de ingestão e endpoints administrativos:
    1. Se header X-API-Key for fornecido e bater com DATA_INGEST_API_KEY (não vazia), autoriza como serviço.
    2. Se Bearer token JWT for fornecido, valida usuário e exige perfil MODERADOR.
    3. Caso contrário, rejeita a requisição com 403 Forbidden.
    """
    api_key_header = request.headers.get("x-api-key", "").strip()
    expected_key = getattr(config, "DATA_INGEST_API_KEY", "").strip()

    if expected_key and api_key_header and secrets.compare_digest(api_key_header, expected_key):
        return {"sub": "service", "role": "MODERADOR", "auth_type": "api_key"}

    if credentials and credentials.credentials:
        user = decode_access_token(credentials.credentials)
        check_moderador_permission(user)
        return user

    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="Acesso negado. Esta rota exige autenticação de Moderador ou Chave de Serviço autorizada.",
    )

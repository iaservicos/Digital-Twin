"""
Segurança e autenticação:
- AUTH_MODE=sso: valida JWT RS256 emitido pelo Microsoft Entra ID (JWKS + App Roles).
- AUTH_MODE=local (Exceção transitória E02): JWT local com bcrypt cost 12 e expiração de 15 min.
- Zero senhas literais hardcoded no código.
"""

import base64
import re
import time
from typing import Any, Dict, Optional, Set
import bcrypt
import jwt
from fastapi import Depends, HTTPException, Security, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from backend.core import config

security_scheme = HTTPBearer(auto_error=False)
_jwk_client: Optional[jwt.PyJWKClient] = None

MODERADOR_ROLES: Set[str] = {"MODERADOR", "ROLE_MODERADOR", "SUPER_ADMIN"}
GERENTE_ROLES: Set[str] = {"GERENTE", "ROLE_GERENTE", "COORDENADOR"}
SUPERVISOR_ROLES: Set[str] = {"SUPERVISOR", "ADMINISTRADOR", "ROLE_ADMIN"}


def get_default_user_password() -> str:
    """Retorna senha padrão configurada via ambiente (VaultSecrets), sem valor hardcoded."""
    pwd = config.DEFAULT_USER_PASSWORD
    if not pwd:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="DEFAULT_USER_PASSWORD não configurada no ambiente.",
        )
    return pwd


def validate_password_complexity(password: str) -> None:
    pwd = password or ""
    if len(pwd) < 8:
        raise HTTPException(status_code=400, detail="A senha deve ter no mínimo 8 caracteres.")
    if not re.search(r"[A-Z]", pwd):
        raise HTTPException(status_code=400, detail="A senha deve conter pelo menos uma letra maiúscula.")
    if not re.search(r"[a-z]", pwd):
        raise HTTPException(status_code=400, detail="A senha deve conter pelo menos uma letra minúscula.")
    if not re.search(r"\d", pwd):
        raise HTTPException(status_code=400, detail="A senha deve conter pelo menos um número.")
    if not re.search(r"[!@#$%^&*()_+\-=\[\]{};':\"\\|,.<>/?~`]", pwd):
        raise HTTPException(status_code=400, detail="A senha deve conter pelo menos um caractere especial.")


def _get_signing_key() -> bytes:
    if not config.JWT_SECRET:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="JWT_SECRET não configurado no ambiente da aplicação.",
        )
    return base64.b64decode(config.JWT_SECRET)


def _get_entra_jwk_client() -> jwt.PyJWKClient:
    global _jwk_client
    if _jwk_client is None:
        if not config.ENTRA_JWKS_URL:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="ENTRA_JWKS_URL / ENTRA_TENANT_ID não configurado para AUTH_MODE=sso.",
            )
        _jwk_client = jwt.PyJWKClient(config.ENTRA_JWKS_URL, cache_keys=True)
    return _jwk_client


def verify_password(plain_password: str, hashed_password: str) -> bool:
    if not plain_password or not hashed_password:
        return False
    try:
        return bcrypt.checkpw(plain_password.encode("utf-8"), hashed_password.encode("utf-8"))
    except Exception:
        return False


def hash_password(plain_password: str) -> str:
    """Hash BCrypt com cost factor mínimo 12 (padrão SI / PCI-DSS)."""
    salt = bcrypt.gensalt(rounds=12)
    return bcrypt.hashpw(plain_password.encode("utf-8"), salt).decode("utf-8")


def create_access_token(data: Dict[str, Any], expires_delta_seconds: Optional[int] = None) -> str:
    to_encode = data.copy()
    now = int(time.time())
    expire = now + (expires_delta_seconds if expires_delta_seconds else config.JWT_EXPIRATION_SECONDS)
    to_encode.update({"iat": now, "exp": expire})
    return jwt.encode(to_encode, _get_signing_key(), algorithm=config.JWT_ALGORITHM)


def _decode_sso_token(token: str) -> Dict[str, Any]:
    client = _get_entra_jwk_client()
    signing_key = client.get_signing_key_from_jwt(token)
    decode_kwargs: Dict[str, Any] = {"algorithms": ["RS256"]}
    if config.ENTRA_AUDIENCE:
        decode_kwargs["audience"] = config.ENTRA_AUDIENCE
    if config.ENTRA_ISSUER:
        decode_kwargs["issuer"] = config.ENTRA_ISSUER

    payload = jwt.decode(token, signing_key.key, **decode_kwargs)
    roles = [str(r).upper() for r in (payload.get("roles") or [])]
    if any(r in MODERADOR_ROLES for r in roles):
        resolved_role = "MODERADOR"
    elif any(r in GERENTE_ROLES for r in roles):
        resolved_role = "GERENTE"
    elif any(r in SUPERVISOR_ROLES for r in roles):
        resolved_role = "SUPERVISOR"
    else:
        resolved_role = "PADRAO"

    payload["role"] = resolved_role
    payload.setdefault("sub", payload.get("preferred_username") or payload.get("email") or payload.get("oid"))
    return payload


def decode_access_token(token: str) -> Dict[str, Any]:
    try:
        if config.AUTH_MODE == "sso":
            return _decode_sso_token(token)
        return jwt.decode(token, _get_signing_key(), algorithms=[config.JWT_ALGORITHM])
    except jwt.ExpiredSignatureError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token expirado. Por favor, realize novo login.",
        )
    except jwt.InvalidTokenError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token de autenticação inválido.",
        )


def get_current_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Security(security_scheme),
) -> Dict[str, Any]:
    if not credentials or not credentials.credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Autenticação necessária.",
        )
    return decode_access_token(credentials.credentials)


def get_user_role(user: Dict[str, Any]) -> str:
    return str(user.get("role") or "").upper().strip()


def is_moderador(user: Dict[str, Any]) -> bool:
    return get_user_role(user) in MODERADOR_ROLES


def is_gerente(user: Dict[str, Any]) -> bool:
    role = get_user_role(user)
    cargo = str(user.get("cargo") or "").upper()
    return role in GERENTE_ROLES or "GERENTE" in cargo


def has_full_visibility(user: Dict[str, Any]) -> bool:
    return is_moderador(user) or is_gerente(user)


def require_moderador(current_user: Dict[str, Any] = Depends(get_current_user)) -> Dict[str, Any]:
    if not is_moderador(current_user):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Acesso restrito ao perfil Moderador.",
        )
    return current_user

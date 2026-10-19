import logging
from typing import Optional, Dict, Any
from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel

try:
    from backend.core.database import get_db_cursor
    from backend.core.security import get_current_user
except ImportError:
    from core.database import get_db_cursor
    from core.security import get_current_user


logger = logging.getLogger(__name__)
router = APIRouter(tags=["Perfil & Foto"])


class FotoPerfilUpdateRequest(BaseModel):
    foto: Optional[str] = None


@router.get("/foto-perfil/{identificador}", status_code=200)
def get_foto_perfil(identificador: str, current_user: Dict[str, Any] = Depends(get_current_user)):
    try:
        mat = (identificador or "").strip()
        with get_db_cursor() as cur:
            # 1. Encontra id do técnico
            cur.execute("SELECT id_tecnico FROM tb_tecnico WHERE UPPER(matricula) = %s LIMIT 1;", (mat.upper(),))
            t = cur.fetchone()
            if not t and mat.isdigit():
                cur.execute("SELECT id_tecnico FROM tb_tecnico WHERE id_tecnico = %s LIMIT 1;", (int(mat),))
                t = cur.fetchone()

            if not t:
                return {"foto": None}

            # 2. Busca foto
            cur.execute("SELECT foto_base64 FROM tb_foto_perfil WHERE id_tecnico = %s LIMIT 1;", (t["id_tecnico"],))
            f = cur.fetchone()
            if f and f.get("foto_base64"):
                return {"foto": f["foto_base64"]}
            return {"foto": None}
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Erro ao obter foto de perfil: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Erro interno ao carregar foto de perfil.")


@router.put("/foto-perfil/{identificador}", status_code=200)
def update_foto_perfil(
    identificador: str, request: FotoPerfilUpdateRequest, current_user: Dict[str, Any] = Depends(get_current_user)
):
    try:
        user_role = (current_user.get("role") or "").upper()
        user_cargo = (current_user.get("cargo") or "").upper()
        user_mat = (current_user.get("sub") or "").upper()
        user_id = str(current_user.get("id"))

        # Apenas MODERADOR / ADMIN podem alterar foto de terceiros.
        # Usuários padrão só podem alterar a própria foto.
        is_admin = user_role in ("MODERADOR", "ADMIN") or "MODERADOR" in user_cargo or "COORDENADOR" in user_cargo
        mat = (identificador or "").strip().upper()
        if not is_admin and mat != user_mat and mat != user_id:
            raise HTTPException(
                status_code=403, detail="Acesso negado: você não tem permissão para alterar a foto de outro usuário."
            )

        with get_db_cursor(commit=True) as cur:
            cur.execute("SELECT id_tecnico FROM tb_tecnico WHERE UPPER(matricula) = %s LIMIT 1;", (mat,))
            t = cur.fetchone()
            if not t and mat.isdigit():
                cur.execute("SELECT id_tecnico FROM tb_tecnico WHERE id_tecnico = %s LIMIT 1;", (int(mat),))
                t = cur.fetchone()

            if not t:
                raise HTTPException(status_code=404, detail="Técnico não encontrado.")

            id_tec = t["id_tecnico"]
            cur.execute(
                """
                INSERT INTO tb_foto_perfil (id_tecnico, foto_base64)
                VALUES (%s, %s)
                ON CONFLICT (id_tecnico) 
                DO UPDATE SET foto_base64 = EXCLUDED.foto_base64;
            """,
                (id_tec, request.foto),
            )

            return {"message": "Foto atualizada com sucesso"}
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Erro ao atualizar foto de perfil: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Erro interno ao salvar foto de perfil.")

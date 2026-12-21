import logging
from typing import Any, Dict, Optional
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from backend.core.database import get_db_cursor
from backend.core.security import get_current_user, is_moderador

logger = logging.getLogger(__name__)
router = APIRouter(tags=["Perfil & Foto"])


class FotoPerfilUpdateRequest(BaseModel):
    foto: Optional[str] = None


@router.get("/foto-perfil/{identificador}", status_code=200)
def get_foto_perfil(identificador: str, current_user: Dict[str, Any] = Depends(get_current_user)):
    try:
        mat = (identificador or "").strip()
        with get_db_cursor() as cur:
            cur.execute(
                "SELECT id_tecnico FROM tb_tecnico WHERE UPPER(matricula) = %s LIMIT 1;",
                (mat.upper(),),
            )
            t = cur.fetchone()
            if not t and mat.isdigit():
                cur.execute(
                    "SELECT id_tecnico FROM tb_tecnico WHERE id_tecnico = %s LIMIT 1;",
                    (int(mat),),
                )
                t = cur.fetchone()
            if not t:
                return {"foto": None}

            cur.execute(
                "SELECT foto_base64 FROM tb_foto_perfil WHERE id_tecnico = %s LIMIT 1;",
                (t["id_tecnico"],),
            )
            f = cur.fetchone()
            return {"foto": f["foto_base64"] if (f and f.get("foto_base64")) else None}
    except HTTPException:
        raise
    except Exception:
        logger.exception("Erro ao obter foto de perfil.")
        raise HTTPException(status_code=500, detail="Erro interno ao carregar foto de perfil.")


@router.put("/foto-perfil/{identificador}", status_code=200)
def update_foto_perfil(
    identificador: str,
    request: FotoPerfilUpdateRequest,
    current_user: Dict[str, Any] = Depends(get_current_user),
):
    try:
        mat = (identificador or "").strip()
        user_sub = (current_user.get("sub") or "").strip().upper()
        user_id = current_user.get("id")
        is_mod = is_moderador(current_user)

        with get_db_cursor(commit=True) as cur:
            cur.execute(
                "SELECT id_tecnico, matricula FROM tb_tecnico WHERE UPPER(matricula) = %s LIMIT 1;",
                (mat.upper(),),
            )
            t = cur.fetchone()
            if not t and mat.isdigit():
                cur.execute(
                    "SELECT id_tecnico, matricula FROM tb_tecnico WHERE id_tecnico = %s LIMIT 1;",
                    (int(mat),),
                )
                t = cur.fetchone()
            if not t:
                raise HTTPException(status_code=404, detail="Técnico não encontrado.")

            target_mat = str(t.get("matricula") or "").strip().upper()
            if not is_mod and target_mat != user_sub and t["id_tecnico"] != user_id:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Não autorizado a alterar a foto de outro usuário.",
                )

            cur.execute(
                """
                INSERT INTO tb_foto_perfil (id_tecnico, foto_base64)
                VALUES (%s, %s)
                ON CONFLICT (id_tecnico)
                DO UPDATE SET foto_base64 = EXCLUDED.foto_base64;
                """,
                (t["id_tecnico"], request.foto),
            )
            return {"message": "Foto atualizada com sucesso"}
    except HTTPException:
        raise
    except Exception:
        logger.exception("Erro ao atualizar foto de perfil.")
        raise HTTPException(status_code=500, detail="Erro interno ao salvar foto de perfil.")

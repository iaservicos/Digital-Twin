import logging
import io
from datetime import datetime, date
from typing import Optional, List, Dict, Any, Tuple
from fastapi import APIRouter, HTTPException, Depends, Query
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
try:
    from backend.core.database import get_db_cursor
    from backend.core.security import hash_password, get_current_user, validate_password_complexity, get_default_user_password, is_moderador
    from backend.routes.dashboard_helpers import agora_brasilia, obter_contexto_supervisor_detalhado
except ImportError:
    try:
        from core.database import get_db_cursor
        from core.security import hash_password, get_current_user, validate_password_complexity, get_default_user_password, is_moderador
        from routes.dashboard_helpers import agora_brasilia, obter_contexto_supervisor_detalhado
    except ImportError:
        from api.core.database import get_db_cursor
        from api.core.security import hash_password, get_current_user, validate_password_complexity, get_default_user_password, is_moderador
        from api.routes.dashboard_helpers import agora_brasilia, obter_contexto_supervisor_detalhado

logger = logging.getLogger(__name__)
router = APIRouter(tags=["Técnicos & Equipes"], dependencies=[Depends(get_current_user)])

def obter_contexto_supervisor(cur, current_user: Dict[str, Any]) -> Tuple[bool, Optional[int], List[str]]:
    """
    Retorna (is_supervisor, id_supervisor, lista_ct_codigos).
    Perfis MODERADOR e Coordenadores ativos retornam (False, None, []).
    Supervisores (ADMINISTRADOR) retornam is_supervisor = True com seu id_supervisor e bases autorizadas.
    """
    role = (current_user.get("role") or "").upper()
    if role in ("MODERADOR", "ROLE_MODERADOR", "SUPER_ADMIN", "GERENTE", "ROLE_GERENTE"):
        return False, None, []

    mat = (current_user.get("sub") or "").strip().upper()
    if role in ("ADMINISTRADOR", "ROLE_ADMIN", "ADMIN") and mat:
        cur.execute("""
            SELECT 1
            FROM tb_colaborador
            WHERE UPPER(TRIM(matricula)) = %s
              AND ativo = true
              AND COALESCE(cargo, '') ILIKE %s
            LIMIT 1;
        """, (mat, "%COORDENADOR%"))
        if cur.fetchone():
            return False, None, []

    sup = None

    # 1. Busca direta por matrícula em tb_supervisor
    if mat:
        cur.execute("SELECT id_supervisor, matricula, nome_completo FROM tb_supervisor WHERE UPPER(matricula) = %s AND ativo = true LIMIT 1;", (mat,))
        sup = cur.fetchone()

    # 2. Busca por ID em tb_supervisor
    if not sup and current_user.get("id"):
        cur.execute("SELECT id_supervisor, matricula, nome_completo FROM tb_supervisor WHERE id_supervisor = %s AND ativo = true LIMIT 1;", (current_user["id"],))
        sup = cur.fetchone()

    # 3. Busca por correspondência via tb_usuario
    if not sup and mat:
        cur.execute("""
            SELECT s.id_supervisor, s.matricula, s.nome_completo
            FROM tb_supervisor s
            JOIN tb_usuario u ON s.id_usuario = u.id_usuario
            WHERE UPPER(u.matricula) = %s AND s.ativo = true
            LIMIT 1;
        """, (mat,))
        sup = cur.fetchone()

    # 4. Busca por nome completo do usuário em tb_supervisor
    user_nome = (current_user.get("nome") or "").strip().upper()
    if not sup and user_nome:
        cur.execute("""
            SELECT id_supervisor, matricula, nome_completo
            FROM tb_supervisor
            WHERE UPPER(TRIM(nome_completo)) = %s AND ativo = true
            LIMIT 1;
        """, (user_nome,))
        sup = cur.fetchone()

    # 5. Busca cruzada via tb_tecnico pelo nome
    if not sup and mat:
        cur.execute("""
            SELECT s.id_supervisor, s.matricula, s.nome_completo
            FROM tb_supervisor s
            JOIN tb_tecnico t ON UPPER(TRIM(s.nome_completo)) = UPPER(TRIM(t.nome_completo))
            WHERE UPPER(t.matricula) = %s AND s.ativo = true
            LIMIT 1;
        """, (mat,))
        sup = cur.fetchone()

    sup_id = sup["id_supervisor"] if sup else None

    # Garante bloqueio de restrição para Coordenador (cargo no JWT ou tb_colaborador)
    if "COORDENADOR" in (current_user.get("cargo") or "").upper():
        return False, None, []
    if mat:
        cur.execute(
            "SELECT cargo FROM tb_colaborador WHERE UPPER(TRIM(COALESCE(matricula, ''))) = %s AND COALESCE(ativo, true) = true LIMIT 1;",
            (mat.upper(),),
        )
        col_row = cur.fetchone()
        if col_row and "COORDENADOR" in (col_row.get("cargo") or "").upper():
            return False, None, []

    ctx_det = obter_contexto_supervisor_detalhado(cur, current_user)
    if not ctx_det.get("isSupervisor"):
        return False, None, []
    if not sup_id and ctx_det.get("idSupervisor"):
        sup_id = ctx_det["idSupervisor"]

    is_teste = bool(ctx_det.get("isTeste")) or (sup_id == 17)
    bases_set = set(ctx_det.get("ctCodigos") or [])
    if sup_id:
        # Bases explicitamente atribuídas em tb_base_atp
        cur.execute("SELECT ct_codigo FROM tb_base_atp WHERE id_supervisor = %s AND COALESCE(ativa, true) = true AND ct_codigo IS NOT NULL;", (sup_id,))
        for r in cur.fetchall():
            ct_val = (r.get("ct_codigo") or "").strip()
            if ct_val and (is_teste or ct_val != "TESTE-SUP17"):
                bases_set.add(ct_val)

        # Bases dos técnicos ativos sob sua supervisão (titular ou empréstimo)
        cur.execute("""
            SELECT DISTINCT ct_codigo FROM (
                SELECT codigo_base_atp AS ct_codigo
                FROM tb_tecnico
                WHERE id_supervisor = %s
                  AND COALESCE(ativo, true) = true
                  AND COALESCE(status_colaborador, 'Ativo') IN ('Ativo', 'Emprestado')
                  AND codigo_base_atp IS NOT NULL
                UNION
                SELECT codigo_base_atp_emprestimo AS ct_codigo
                FROM tb_tecnico
                WHERE id_supervisor_emprestimo = %s
                  AND COALESCE(ativo, true) = true
                  AND COALESCE(status_colaborador, 'Ativo') IN ('Ativo', 'Emprestado')
                  AND codigo_base_atp_emprestimo IS NOT NULL
            ) sub;
        """, (sup_id, sup_id))
        for r in cur.fetchall():
            ct_val = (r.get("ct_codigo") or "").strip()
            if ct_val and (is_teste or ct_val != "TESTE-SUP17"):
                bases_set.add(ct_val)

    # Base própria do técnico/líder logado (se for supervisor)
    if sup_id and mat:
        cur.execute("SELECT codigo_base_atp FROM tb_tecnico WHERE UPPER(matricula) = %s AND codigo_base_atp IS NOT NULL;", (mat,))
        row_t = cur.fetchone()
        if row_t and row_t.get("codigo_base_atp"):
            ct_val = row_t["codigo_base_atp"].strip()
            if ct_val and (is_teste or ct_val != "TESTE-SUP17"):
                bases_set.add(ct_val)

    if not is_teste:
        bases_set.discard("TESTE-SUP17")

    return True, sup_id, sorted(list(bases_set))

def _resolve_password_input(raw_input: Optional[str]) -> Tuple[str, bool]:
    """Resolve senha informada (customizada validada ou padrão do ambiente). Retorna (senha_hash, is_custom)."""
    candidate = (raw_input or "").strip()
    if candidate:
        validate_password_complexity(candidate)
        return hash_password(candidate), True
    return hash_password(get_default_user_password()), False


def _validar_escopo_supervisor_tecnico(
    cur,
    current_user: Dict[str, Any],
    id_tecnico: int,
    target_role: str,
) -> Tuple[bool, Optional[int], List[str], bool]:
    """
    Valida se o usuário autenticado pode gerenciar o colaborador alvo.
    Bloqueia PADRAO; para não-Moderadores, restringe a alvo PADRAO e (para Supervisor) à sua supervisão.
    Retorna (is_sup, sup_id, sup_bases, is_mod_actor).
    """
    user_role = (current_user.get("role") or "").upper()
    is_mod_actor = _is_moderator_role(user_role)
    is_gerente_actor = _is_gerente_role(user_role)
    is_sup, sup_id, sup_bases = obter_contexto_supervisor(cur, current_user)

    if is_gerente_actor:
        raise HTTPException(
            status_code=403,
            detail="Operação não permitida: perfil Gerente possui acesso somente leitura na Gestão de Usuários."
        )

    if user_role in ("PADRAO", "ROLE_PADRAO") or (not is_mod_actor and is_sup and not sup_id):
        raise HTTPException(
            status_code=403,
            detail="Acesso não autorizado para gerenciar colaboradores."
        )

    if not is_mod_actor:
        if (target_role or "PADRAO").strip().upper() in ("MODERADOR", "ROLE_MODERADOR", "SUPER_ADMIN", "ADMINISTRADOR", "ADMIN", "GERENTE", "ROLE_GERENTE"):
            raise HTTPException(
                status_code=403,
                detail="Operação não permitida: Supervisores não podem alterar contas com perfil de Moderador, Gerente ou Administrador."
            )
        if is_sup:
            cur.execute("""
                SELECT id_tecnico
                FROM tb_tecnico
                WHERE id_tecnico = %s AND (
                    id_supervisor = %s
                    OR id_supervisor_emprestimo = %s
                );
            """, (id_tecnico, sup_id, sup_id))
            if not cur.fetchone():
                raise HTTPException(
                    status_code=403,
                    detail="Acesso não autorizado: Este colaborador não pertence à sua supervisão."
                )

    return is_sup, sup_id, sup_bases, is_mod_actor


def normalizar_status(raw: Optional[str]) -> str:
    if not raw:
        return "Ativo"
    u = raw.strip().upper()
    if u in ("FERIAS", "FÉRIAS"):
        return "Férias"
    if u == "AFASTADO":
        return "Afastado"
    if u == "EMPRESTADO":
        return "Emprestado"
    if u == "INATIVO":
        return "Inativo"
    return "Ativo"

class TecnicoCreateRequest(BaseModel):
    matricula: str
    nomeCompleto: Optional[str] = None
    primeiroNome: Optional[str] = None
    sobrenome: Optional[str] = None
    cargo: Optional[str] = "Tecnico de Campo"
    idSupervisor: Optional[int] = None
    role: Optional[str] = "PADRAO"
    cpf: Optional[str] = None
    email: Optional[str] = None
    celularCorporativo: Optional[str] = None
    senha: Optional[str] = None
    ativo: Optional[bool] = True
    statusColaborador: Optional[str] = "Ativo"
    centroCusto: Optional[str] = None
    codigoBaseAtp: Optional[str] = None
    idSupervisorEmprestimo: Optional[int] = None
    codigoBaseAtpEmprestimo: Optional[str] = None
    ctBases: Optional[List[str]] = []
    tipoContrato: Optional[str] = None
    dataInicioFerias: Optional[str] = None
    dataFimFerias: Optional[str] = None

class TecnicoUpdateRequest(BaseModel):
    nomeCompleto: Optional[str] = None
    primeiroNome: Optional[str] = None
    sobrenome: Optional[str] = None
    matricula: Optional[str] = None
    cargo: Optional[str] = None
    idSupervisor: Optional[int] = None
    role: Optional[str] = None
    ativo: Optional[bool] = None
    statusColaborador: Optional[str] = None
    centroCusto: Optional[str] = None
    codigoBaseAtp: Optional[str] = None
    idSupervisorEmprestimo: Optional[int] = None
    codigoBaseAtpEmprestimo: Optional[str] = None
    email: Optional[str] = None
    celularCorporativo: Optional[str] = None
    ctBases: Optional[List[str]] = None
    tipoContrato: Optional[str] = None
    dataInicioFerias: Optional[str] = None
    dataFimFerias: Optional[str] = None

class ResetSenhaRequest(BaseModel):
    novaSenha: Optional[str] = None

@router.get("/tecnicos")
def list_tecnicos(
    idSupervisor: Optional[int] = Query(None), 
    codigoBaseAtp: Optional[str] = Query(None),
    apenasValidados: Optional[bool] = Query(False),
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    with get_db_cursor() as cur:
        is_sup, sup_id, sup_bases = obter_contexto_supervisor(cur, current_user)
        
        sql = """
            SELECT t.id_tecnico, t.matricula, t.nome_completo, t.primeiro_nome, t.sobrenome,
                   t.cargo, t.role, t.ativo,
                   t.id_supervisor, s.nome_completo AS nome_supervisor,
                   t.email, t.cpf, t.is_primeiro_acesso,
                   t.celular_corporativo, t.regiao, t.tipo_contrato, t.afastado,
                   t.dia_inventario, t.horario_inventario, t.nome_databricks,
                   t.email_logistica, t.nome_base_origem, t.cidade_uf, t.status_colaborador,
                   t.centro_custo, t.codigo_base_atp,
                   t.id_supervisor_emprestimo, s_emp.nome_completo AS nome_supervisor_emprestimo,
                   t.codigo_base_atp_emprestimo, t.fl_validado,
                   col_extra.data_inicio_ferias, col_extra.data_fim_ferias,
                   COALESCE((SELECT ARRAY_AGG(tb.ct_codigo) FROM tb_tecnico_base tb WHERE tb.id_tecnico = t.id_tecnico AND EXISTS (SELECT 1 FROM tb_base_atp ba WHERE ba.ct_codigo = tb.ct_codigo AND COALESCE(ba.ativa, true) = true)), '{}') AS ct_bases
            FROM tb_tecnico t
            LEFT JOIN tb_colaborador col_extra ON col_extra.id_colaborador = t.id_tecnico
            LEFT JOIN tb_supervisor s ON t.id_supervisor = s.id_supervisor
            LEFT JOIN tb_supervisor s_emp ON t.id_supervisor_emprestimo = s_emp.id_supervisor
        """
        conditions = []
        params = []
        
        if is_sup:
            if sup_id:
                # O perfil é estritamente filtrado pelo campo supervisor (titular ou empréstimo).
                # Uma base ATP pode ter mais de um supervisor, logo não se deve usar OR pela base.
                conditions.append("""(
                    t.id_supervisor = %s
                    OR t.id_supervisor_emprestimo = %s
                )""")
                params.extend([sup_id, sup_id])
            else:
                conditions.append("UPPER(t.matricula) = %s")
                params.append((current_user.get("sub") or "").upper())
        elif idSupervisor:
            conditions.append("(t.id_supervisor = %s OR t.id_supervisor_emprestimo = %s)")
            params.extend([idSupervisor, idSupervisor])

        if codigoBaseAtp:
            conditions.append("(t.codigo_base_atp = %s OR t.codigo_base_atp_emprestimo = %s)")
            params.extend([codigoBaseAtp, codigoBaseAtp])
            
        if apenasValidados:
            conditions.append("""(
                (t.status_colaborador IN ('Ativo', 'Emprestado') AND t.ativo = true)
                AND NOT EXISTS (SELECT 1 FROM tb_supervisor s_check WHERE UPPER(TRIM(s_check.matricula)) = UPPER(TRIM(t.matricula)))
                AND (t.role IS NULL OR t.role NOT IN ('SUPERVISOR', 'ADMINISTRADOR', 'ADMIN', 'MODERADOR', 'GERENTE', 'ROLE_SUPERVISOR', 'ROLE_ADMIN', 'ROLE_MODERADOR', 'ROLE_GERENTE'))
                AND (t.cargo IS NULL OR (
                    UPPER(t.cargo) NOT LIKE '%%SUPERVISOR%%' 
                    AND UPPER(t.cargo) NOT LIKE '%%COORDENADOR%%' 
                    AND UPPER(t.cargo) NOT LIKE '%%GERENTE%%' 
                    AND UPPER(t.cargo) NOT LIKE '%%LIDER%%'
                ))
                AND UPPER(t.matricula) NOT IN ('ADMIN', 'JOSE.EDUARDO', 'LEONARDO.SUP', 'SANTANNA-SUP', '72916', '72916-SUP', '72916-TEC')
            )""")
        
        if conditions:
            sql += " WHERE " + " AND ".join(conditions)
        
        sql += " ORDER BY t.nome_completo ASC;"
        cur.execute(sql, tuple(params))
        rows = cur.fetchall()

        is_mod = is_moderador(current_user)
        user_sub = (current_user.get("sub") or "").strip().upper()
        return [
            {
                "idTecnico": r["id_tecnico"],
                "matricula": r["matricula"],
                "nomeCompleto": r["nome_completo"],
                "primeiroNome": r.get("primeiro_nome"),
                "sobrenome": r.get("sobrenome"),
                "cargo": r.get("cargo"),
                "role": r.get("role"),
                "ativo": r.get("ativo", True),
                "idSupervisor": r.get("id_supervisor"),
                "nomeSupervisor": r.get("nome_supervisor"),
                "email": r.get("email"),
                "cpf": r.get("cpf") if (is_mod or str(r.get("matricula") or "").strip().upper() == user_sub) else None,
                "celularCorporativo": r.get("celular_corporativo"),
                "regiao": r.get("regiao"),
                "tipoContrato": r.get("tipo_contrato"),
                "afastado": r.get("afastado", False),
                "diaInventario": r.get("dia_inventario"),
                "horarioInventario": str(r["horario_inventario"]) if r.get("horario_inventario") else None,
                "nomeDatabricks": r.get("nome_databricks"),
                "emailLogistica": r.get("email_logistica"),
                "nomeBaseOrigem": r.get("nome_base_origem"),
                "cidadeUf": r.get("cidade_uf"),
                "statusColaborador": r.get("status_colaborador") or ("Ativo" if r.get("ativo", True) else "Inativo"),
                "centroCusto": r.get("centro_custo"),
                "codigoBaseAtp": r.get("codigo_base_atp"),
                "idSupervisorEmprestimo": r.get("id_supervisor_emprestimo"),
                "nomeSupervisorEmprestimo": r.get("nome_supervisor_emprestimo"),
                "codigoBaseAtpEmprestimo": r.get("codigo_base_atp_emprestimo"),
                "isPrimeiroAcesso": r.get("is_primeiro_acesso"),
                "flValidado": bool(r.get("fl_validado")),
                "dataInicioFerias": r["data_inicio_ferias"].isoformat() if r.get("data_inicio_ferias") else None,
                "dataFimFerias": r["data_fim_ferias"].isoformat() if r.get("data_fim_ferias") else None,
                "ctBases": r.get("ct_bases") or []
            }
            for r in rows
        ]

@router.post("/tecnicos")
def create_tecnico(request: TecnicoCreateRequest, current_user: Dict[str, Any] = Depends(get_current_user)):
    user_role = (current_user.get("role") or "").upper()
    if _is_gerente_role(user_role):
        raise HTTPException(status_code=403, detail="Operação não permitida: perfil Gerente possui acesso somente leitura na Gestão de Usuários.")
    if user_role not in ("MODERADOR", "ADMINISTRADOR", "ROLE_MODERADOR", "ROLE_ADMIN"):
        raise HTTPException(status_code=403, detail="Operação não permitida para perfil Técnico.")

    try:
        mat = (request.matricula or "").strip()
        if not mat:
            raise HTTPException(status_code=400, detail="A matrícula do colaborador é obrigatória.")
        
        with get_db_cursor(commit=True) as cur:
            is_sup, sup_id, sup_bases = obter_contexto_supervisor(cur, current_user)
            
            # 1. Regra de Negócio: Supervisores e perfis não-moderadores só podem cadastrar perfil 'PADRAO' (técnico)
            if not _is_moderator_role(user_role) or is_sup:
                role_to_set = "PADRAO"
            else:
                raw_role = (request.role or "PADRAO").strip().upper()
                role_to_set = raw_role if raw_role in ("PADRAO", "ADMINISTRADOR", "GERENTE", "MODERADOR") else "PADRAO"
            
            # Tratamento consistente de primeiro nome, sobrenome e nome completo
            primeiro_nome = request.primeiroNome.strip() if request.primeiroNome else ""
            sobrenome = request.sobrenome.strip() if request.sobrenome else ""
            if request.nomeCompleto and not (primeiro_nome and sobrenome):
                parts = request.nomeCompleto.strip().split()
                if not primeiro_nome and parts:
                    primeiro_nome = parts[0]
                if not sobrenome and len(parts) > 1:
                    sobrenome = " ".join(parts[1:])
            nome_completo = f"{primeiro_nome} {sobrenome}".strip() or (request.nomeCompleto.strip() if request.nomeCompleto else mat)

            # 2. Definição do Supervisor de Origem, Base ATP e Senha
            if is_sup and sup_id:
                id_sup = sup_id
                base_atp = (request.codigoBaseAtp or "").strip()
                if sup_bases and base_atp not in sup_bases:
                    raise HTTPException(
                        status_code=403,
                        detail=f"Operação não permitida: Você só pode cadastrar técnicos em sua própria base ATP. Suas bases autorizadas: {', '.join(sup_bases)}."
                    )
                senha_hash, _ = _resolve_password_input(request.senha)
            else:
                id_sup = request.idSupervisor
                if not id_sup and current_user.get("id_supervisor"):
                    id_sup = current_user.get("id_supervisor")
                senha_hash, _ = _resolve_password_input(request.senha)

            ativo_val = True if request.ativo is None else request.ativo
            status_colab = normalizar_status(request.statusColaborador or ("Ativo" if ativo_val else "Inativo"))
            if status_colab in ("Ativo", "Emprestado"):
                ativo_val = True
            else:
                ativo_val = False

            id_sup_emp = request.idSupervisorEmprestimo if status_colab == "Emprestado" else None
            base_emp = request.codigoBaseAtpEmprestimo.strip() if (status_colab == "Emprestado" and request.codigoBaseAtpEmprestimo) else None

            # Validação de duplicidade de matrícula
            cur.execute("SELECT id_tecnico, nome_completo FROM tb_tecnico WHERE UPPER(matricula) = %s LIMIT 1;", (mat.upper(),))
            existe = cur.fetchone()
            if existe:
                raise HTTPException(
                    status_code=400,
                    detail=f"Já existe um colaborador cadastrado com a matrícula {mat} ({existe['nome_completo']})."
                )

            # Sincronização centralizada com tb_usuario
            nivel_org_create = _resolve_nivel_organizacional(role_to_set, request.cargo)
            cur.execute("""
                INSERT INTO tb_usuario (matricula, senha_hash, nome_completo, primeiro_nome, sobrenome, email, perfil_acesso, nivel_organizacional, ativo, is_primeiro_acesso)
                VALUES (%s, %s, %s, %s, %s, %s, %s::enum_perfil_acesso, %s::enum_nivel_organizacional, %s, true)
                ON CONFLICT (matricula) DO UPDATE SET
                    senha_hash = EXCLUDED.senha_hash,
                    perfil_acesso = EXCLUDED.perfil_acesso,
                    nivel_organizacional = EXCLUDED.nivel_organizacional,
                    ativo = EXCLUDED.ativo
                RETURNING id_usuario;
            """, (
                mat, senha_hash, nome_completo, primeiro_nome, sobrenome, request.email,
                role_to_set, nivel_org_create, ativo_val
            ))
            usr_row = cur.fetchone()
            id_usr = usr_row["id_usuario"] if usr_row else None

            # Se for supervisor existente em tb_supervisor, sincronizar credenciais
            cur.execute("""
                UPDATE tb_supervisor
                SET email = COALESCE(email, %s),
                    senha = %s,
                    id_usuario = COALESCE(id_usuario, %s),
                    ativo = true
                WHERE UPPER(matricula) = %s;
            """, (request.email, senha_hash, id_usr, mat.upper()))

            # Inserção do técnico/colaborador
            cur.execute("""
                INSERT INTO tb_tecnico (
                    matricula, nome_completo, primeiro_nome, sobrenome, cargo, id_supervisor, role, 
                    cpf, email, celular_corporativo, senha, ativo, status_colaborador, centro_custo, codigo_base_atp,
                    id_supervisor_emprestimo, codigo_base_atp_emprestimo, is_primeiro_acesso, id_usuario, fl_validado
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, true, %s, true)
                RETURNING id_tecnico;
            """, (
                mat, nome_completo, primeiro_nome, sobrenome, request.cargo or "Tecnico de Campo", id_sup, role_to_set, 
                request.cpf, request.email, request.celularCorporativo.strip() if request.celularCorporativo else None,
                senha_hash, ativo_val, status_colab, 
                request.centroCusto.strip() if request.centroCusto else None,
                request.codigoBaseAtp.strip() if request.codigoBaseAtp else None,
                id_sup_emp, base_emp, id_usr
            ))
            novo = cur.fetchone()
            id_tec = novo["id_tecnico"]
            base_principal = request.codigoBaseAtp.strip() if request.codigoBaseAtp else None
            if base_principal:
                cur.execute("""
                    INSERT INTO tb_colaborador_base (id_colaborador, ct_codigo, tipo_vinculo)
                    VALUES (%s, %s, 'PRINCIPAL')
                    ON CONFLICT (id_colaborador, ct_codigo) DO NOTHING;
                """, (id_tec, base_principal))

            if request.ctBases:
                for ct in request.ctBases:
                    if ct and ct != base_principal:
                        cur.execute("""
                            INSERT INTO tb_colaborador_base (id_colaborador, ct_codigo, tipo_vinculo)
                            VALUES (%s, %s, 'SECUNDARIO')
                            ON CONFLICT (id_colaborador, ct_codigo) DO NOTHING;
                        """, (id_tec, ct))

            tc_create = (request.tipoContrato or "proprio").strip().lower()
            if tc_create not in ("proprio", "temporario"):
                tc_create = "proprio"
            d_f_ini = date.fromisoformat(request.dataInicioFerias.strip()[:10]) if (request.dataInicioFerias and request.dataInicioFerias.strip()) else None
            d_f_fim = date.fromisoformat(request.dataFimFerias.strip()[:10]) if (request.dataFimFerias and request.dataFimFerias.strip()) else None
            cur.execute(
                """
                UPDATE tb_colaborador
                SET tipo_contrato = %s, data_inicio_ferias = %s, data_fim_ferias = %s
                WHERE id_colaborador = %s;
                """,
                (tc_create, d_f_ini, d_f_fim, id_tec),
            )
            if d_f_ini and d_f_fim and d_f_ini <= d_f_fim:
                actor_c = current_user.get("matricula") or None
                cur.execute(
                    """
                    INSERT INTO tb_colaborador_ferias (id_colaborador, data_inicio, data_fim, observacao, criado_por, ativo)
                    VALUES (%s, %s, %s, %s, %s, TRUE);
                    """,
                    (id_tec, d_f_ini, d_f_fim, "Cadastro inicial de colaborador", actor_c),
                )

            return {"idTecnico": id_tec, "message": "Colaborador cadastrado com sucesso."}
    except HTTPException:
        raise
    except Exception as e:
        err_msg = str(e)
        if "tb_colaborador_ct_codigo_base_fkey" in err_msg or "tb_colaborador_base_ct_codigo_fkey" in err_msg:
            raise HTTPException(
                status_code=400,
                detail="Base ATP ou CT informado não está cadastrado no sistema."
            )
        if "unique constraint" in err_msg.lower() or "duplicate key" in err_msg.lower():
            raise HTTPException(
                status_code=400,
                detail="Já existe um registro conflitante para a matrícula informada."
            )
        logger.exception("Erro ao cadastrar colaborador")
        raise HTTPException(status_code=500, detail="Erro interno ao cadastrar colaborador.")

def _is_moderator_role(role: str) -> bool:
    return (role or "").strip().upper() in ("MODERADOR", "ROLE_MODERADOR", "SUPER_ADMIN")

def _is_gerente_role(role: str) -> bool:
    return (role or "").strip().upper() in ("GERENTE", "ROLE_GERENTE")

def _resolve_nivel_organizacional(role_up: str, cargo: Optional[str] = None) -> str:
    if role_up == "MODERADOR":
        return "TI"
    if role_up == "GERENTE":
        return "GERENTE"
    if role_up == "ADMINISTRADOR" or "SUPERVISOR" in (cargo or "").upper():
        return "SUPERVISOR"
    return "TECNICO"

def _sync_usuario_perfil(
    cur,
    *,
    id_usuario: Optional[int],
    matricula_atual: str,
    nova_matricula: Optional[str],
    nome_completo: str,
    primeiro_nome: str,
    sobrenome: str,
    email: Optional[str],
    role_val: str,
    ativo_val: bool,
) -> None:
    """Sincroniza perfil_acesso, nivel_organizacional, matricula e dados cadastrais em tb_usuario."""
    role_up = (role_val or "PADRAO").strip().upper()
    if role_up not in ("MODERADOR", "GERENTE", "ADMINISTRADOR", "PADRAO"):
        if role_up in ("ROLE_MODERADOR", "SUPER_ADMIN"):
            role_up = "MODERADOR"
        elif role_up in ("ROLE_GERENTE",):
            role_up = "GERENTE"
        elif role_up in ("ADMIN", "SUPERVISOR", "ROLE_ADMIN", "ROLE_SUPERVISOR"):
            role_up = "ADMINISTRADOR"
        else:
            role_up = "PADRAO"
    nivel_org = _resolve_nivel_organizacional(role_up)
    mat_final = (nova_matricula or matricula_atual or "").strip()

    if id_usuario:
        cur.execute("""
            UPDATE tb_usuario
            SET matricula = %s,
                nome_completo = %s,
                primeiro_nome = %s,
                sobrenome = %s,
                email = %s,
                perfil_acesso = %s::enum_perfil_acesso,
                nivel_organizacional = %s::enum_nivel_organizacional,
                ativo = %s,
                updated_at = NOW()
            WHERE id_usuario = %s;
        """, (mat_final, nome_completo, primeiro_nome, sobrenome, email, role_up, nivel_org, ativo_val, id_usuario))
    elif matricula_atual:
        cur.execute("""
            UPDATE tb_usuario
            SET matricula = %s,
                nome_completo = %s,
                primeiro_nome = %s,
                sobrenome = %s,
                email = %s,
                perfil_acesso = %s::enum_perfil_acesso,
                nivel_organizacional = %s::enum_nivel_organizacional,
                ativo = %s,
                updated_at = NOW()
            WHERE UPPER(TRIM(matricula)) = UPPER(TRIM(%s));
        """, (mat_final, nome_completo, primeiro_nome, sobrenome, email, role_up, nivel_org, ativo_val, matricula_atual))

@router.put("/tecnicos/{id_tecnico}")
def update_tecnico(id_tecnico: int, request: TecnicoUpdateRequest, current_user: Dict[str, Any] = Depends(get_current_user)):
    try:
        with get_db_cursor(commit=True) as cur:
            cur.execute("""
                SELECT t.id_tecnico, t.matricula, t.role, t.nome_completo, t.primeiro_nome, t.sobrenome,
                       t.email, t.ativo, t.status_colaborador, t.id_usuario, t.cargo, t.codigo_base_atp
                FROM tb_tecnico t
                WHERE t.id_tecnico = %s;
            """, (id_tecnico,))
            tec_rec = cur.fetchone()
            if not tec_rec:
                raise HTTPException(status_code=404, detail="Colaborador não encontrado.")

            curr_mat = str(tec_rec.get("matricula") or "").strip()
            curr_role = str(tec_rec.get("role") or "PADRAO").strip().upper()
            is_sup, _sup_id, sup_bases, is_mod_actor = _validar_escopo_supervisor_tecnico(
                cur, current_user, id_tecnico, curr_role
            )
            actor_mat = str(current_user.get("sub") or "").strip().upper()
            is_self = bool(actor_mat and curr_mat.upper() == actor_mat)

            # Proteção contra auto-bloqueio ou remoção do último moderador ativo
            inativando = (request.statusColaborador in ("Inativo", "Afastado")) or (request.ativo is False)
            novo_role = request.role.strip().upper() if request.role else None
            if is_self and inativando:
                raise HTTPException(
                    status_code=400,
                    detail="Operação não permitida: você não pode inativar sua própria conta enquanto estiver logado."
                )
            if is_self and novo_role and not _is_moderator_role(novo_role) and _is_moderator_role(curr_role):
                raise HTTPException(
                    status_code=400,
                    detail="Operação não permitida: você não pode remover seu próprio perfil de Moderador."
                )
            if _is_moderator_role(curr_role) and (inativando or (novo_role and not _is_moderator_role(novo_role))):
                cur.execute("""
                    SELECT COUNT(*) AS total
                    FROM tb_colaborador
                    WHERE ativo = true
                      AND UPPER(COALESCE(role, '')) IN ('MODERADOR', 'ROLE_MODERADOR', 'SUPER_ADMIN')
                      AND id_colaborador <> %s;
                """, (id_tecnico,))
                outros_mods = (cur.fetchone() or {}).get("total", 0)
                if outros_mods == 0:
                    raise HTTPException(
                        status_code=400,
                        detail="Operação não permitida: deve existir pelo menos um Moderador ativo no sistema."
                    )

            updates = []
            params = []

            if request.primeiroNome is not None:
                updates.append("primeiro_nome = %s")
                params.append(request.primeiroNome.strip())
            if request.sobrenome is not None:
                updates.append("sobrenome = %s")
                params.append(request.sobrenome.strip())
            if request.nomeCompleto is not None:
                updates.append("nome_completo = %s")
                params.append(request.nomeCompleto.strip())
            elif request.primeiroNome is not None or request.sobrenome is not None:
                p_nome = request.primeiroNome.strip() if request.primeiroNome is not None else (tec_rec.get("primeiro_nome") or "")
                s_nome = request.sobrenome.strip() if request.sobrenome is not None else (tec_rec.get("sobrenome") or "")
                updates.append("nome_completo = %s")
                params.append(f"{p_nome} {s_nome}".strip())

            nova_mat = None
            if request.matricula is not None:
                nova_mat = request.matricula.strip()
                if not nova_mat:
                    raise HTTPException(status_code=400, detail="A matrícula não pode ficar vazia.")
                if nova_mat.upper() != curr_mat.upper():
                    if not is_mod_actor:
                        raise HTTPException(status_code=403, detail="Apenas moderadores podem alterar matrícula.")
                    cur.execute(
                        "SELECT id_colaborador FROM tb_colaborador WHERE UPPER(TRIM(matricula)) = UPPER(TRIM(%s)) AND id_colaborador <> %s LIMIT 1;",
                        (nova_mat, id_tecnico)
                    )
                    if cur.fetchone():
                        raise HTTPException(status_code=400, detail=f"Já existe outro colaborador com a matrícula {nova_mat}.")
                    updates.append("matricula = %s")
                    params.append(nova_mat)

            if request.cargo is not None:
                updates.append("cargo = %s")
                params.append(request.cargo)

            # Apenas Moderadores podem transferir titularidade de supervisor de origem
            if not is_sup and request.idSupervisor is not None:
                updates.append("id_supervisor = %s")
                params.append(request.idSupervisor)

            if request.role is not None:
                if not is_mod_actor and novo_role != "PADRAO":
                    raise HTTPException(status_code=403, detail="Supervisores só podem gerenciar usuários com perfil técnico.")
                updates.append("role = %s")
                params.append(novo_role)
                if request.cargo is None:
                    if novo_role == "GERENTE" and "GERENTE" not in (tec_rec.get("cargo") or "").upper():
                        updates.append("cargo = %s")
                        params.append("Gerente de Operações")
                    elif novo_role == "ADMINISTRADOR" and "SUPERVISOR" not in (tec_rec.get("cargo") or "").upper():
                        updates.append("cargo = %s")
                        params.append("Supervisor de Campo")
                    elif novo_role == "PADRAO" and "TECNIC" not in (tec_rec.get("cargo") or "").upper():
                        updates.append("cargo = %s")
                        params.append("Tecnico On-site")

            # Supervisores podem alterar status (Ativo, Férias, Emprestado, Afastado, Inativo)
            if request.statusColaborador is not None:
                s_colab = normalizar_status(request.statusColaborador)
                updates.append("status_colaborador = %s")
                params.append(s_colab)

                is_ativo = s_colab in ("Ativo", "Emprestado")
                updates.append("ativo = %s")
                params.append(is_ativo)

                if s_colab == "Emprestado":
                    if request.idSupervisorEmprestimo is not None:
                        updates.append("id_supervisor_emprestimo = %s")
                        params.append(request.idSupervisorEmprestimo)
                    if request.codigoBaseAtpEmprestimo is not None:
                        updates.append("codigo_base_atp_emprestimo = %s")
                        params.append(request.codigoBaseAtpEmprestimo.strip())
                else:
                    updates.append("id_supervisor_emprestimo = NULL")
                    updates.append("codigo_base_atp_emprestimo = NULL")
            else:
                if request.idSupervisorEmprestimo is not None:
                    updates.append("id_supervisor_emprestimo = %s")
                    params.append(request.idSupervisorEmprestimo)
                if request.codigoBaseAtpEmprestimo is not None:
                    updates.append("codigo_base_atp_emprestimo = %s")
                    params.append(request.codigoBaseAtpEmprestimo.strip())

            if request.ativo is not None and request.statusColaborador is None:
                updates.append("ativo = %s")
                params.append(request.ativo)
                updates.append("status_colaborador = %s")
                params.append("Ativo" if request.ativo else "Inativo")

            if request.centroCusto is not None:
                updates.append("centro_custo = %s")
                params.append(request.centroCusto.strip() if request.centroCusto else None)

            # Moderadores alteram livremente; Supervisores alteram somente para suas bases autorizadas
            base_atual = (tec_rec.get("codigo_base_atp") or "").strip() or None
            if request.codigoBaseAtp is not None:
                nova_base = request.codigoBaseAtp.strip() or None
                if is_sup and not is_mod_actor:
                    if nova_base and nova_base != base_atual:
                        if not sup_bases or nova_base not in sup_bases:
                            raise HTTPException(
                                status_code=403,
                                detail=f"Operação não permitida: Você só pode vincular técnicos às suas próprias bases ATP ({', '.join(sup_bases)})."
                            )
                        updates.append("codigo_base_atp = %s")
                        params.append(nova_base)
                else:
                    updates.append("codigo_base_atp = %s")
                    params.append(nova_base)

            if request.email is not None:
                updates.append("email = %s")
                params.append(request.email.strip() if request.email else None)

            if request.celularCorporativo is not None:
                updates.append("celular_corporativo = %s")
                params.append(request.celularCorporativo.strip() if request.celularCorporativo else None)

            if updates:
                sql = " ".join(["UPDATE tb_tecnico SET", ", ".join(updates), "WHERE id_tecnico = %s;"])
                params.append(id_tecnico)
                cur.execute(sql, tuple(params))

            # Atualiza tipo_contrato e janela de férias diretamente na tabela base tb_colaborador + histórico tb_colaborador_ferias
            col_updates = []
            col_params: List[Any] = []
            if request.tipoContrato is not None and request.tipoContrato.strip():
                tc_val = request.tipoContrato.strip().lower()
                if tc_val in ("proprio", "temporario"):
                    col_updates.append("tipo_contrato = %s")
                    col_params.append(tc_val)

            d_ferias_ini = None
            d_ferias_fim = None
            if request.dataInicioFerias is not None:
                d_ferias_ini = date.fromisoformat(request.dataInicioFerias.strip()[:10]) if request.dataInicioFerias.strip() else None
                col_updates.append("data_inicio_ferias = %s")
                col_params.append(d_ferias_ini)
            if request.dataFimFerias is not None:
                d_ferias_fim = date.fromisoformat(request.dataFimFerias.strip()[:10]) if request.dataFimFerias.strip() else None
                col_updates.append("data_fim_ferias = %s")
                col_params.append(d_ferias_fim)

            if col_updates:
                col_params.append(id_tecnico)
                cur.execute(f"UPDATE tb_colaborador SET {', '.join(col_updates)} WHERE id_colaborador = %s;", tuple(col_params))

            if d_ferias_ini and d_ferias_fim and d_ferias_ini <= d_ferias_fim:
                cur.execute(
                    """
                    UPDATE tb_colaborador_ferias SET ativo = FALSE, updated_at = NOW()
                    WHERE id_colaborador = %s AND ativo = TRUE AND data_inicio <= %s AND data_fim >= %s;
                    """,
                    (id_tecnico, d_ferias_fim, d_ferias_ini),
                )
                cur.execute(
                    """
                    INSERT INTO tb_colaborador_ferias (id_colaborador, data_inicio, data_fim, observacao, criado_por, ativo)
                    VALUES (%s, %s, %s, %s, %s, TRUE);
                    """,
                    (id_tecnico, d_ferias_ini, d_ferias_fim, "Cadastro via Gestão de Técnicos", actor_mat or None),
                )

            # Sincroniza explicitamente perfil_acesso, nivel_organizacional e matrícula em tb_usuario
            cur.execute("""
                SELECT matricula, nome_completo, primeiro_nome, sobrenome, email, role, ativo, id_usuario
                FROM tb_colaborador
                WHERE id_colaborador = %s;
            """, (id_tecnico,))
            pos_rec = cur.fetchone()
            if pos_rec:
                _sync_usuario_perfil(
                    cur,
                    id_usuario=pos_rec.get("id_usuario") or tec_rec.get("id_usuario"),
                    matricula_atual=curr_mat,
                    nova_matricula=pos_rec.get("matricula"),
                    nome_completo=pos_rec.get("nome_completo") or curr_mat,
                    primeiro_nome=pos_rec.get("primeiro_nome") or "",
                    sobrenome=pos_rec.get("sobrenome") or "",
                    email=pos_rec.get("email"),
                    role_val=pos_rec.get("role") or "PADRAO",
                    ativo_val=bool(pos_rec.get("ativo", True)),
                )

            # Preserva e sincroniza a base principal de lotação em tb_colaborador_base
            cur.execute("SELECT codigo_base_atp FROM tb_tecnico WHERE id_tecnico = %s;", (id_tecnico,))
            b_row = cur.fetchone()
            base_principal = b_row["codigo_base_atp"].strip() if (b_row and b_row.get("codigo_base_atp")) else None

            if request.ctBases is not None:
                cur.execute("DELETE FROM tb_colaborador_base WHERE id_colaborador = %s;", (id_tecnico,))
                if base_principal:
                    cur.execute("""
                        INSERT INTO tb_colaborador_base (id_colaborador, ct_codigo, tipo_vinculo)
                        VALUES (%s, %s, 'PRINCIPAL')
                        ON CONFLICT (id_colaborador, ct_codigo) DO NOTHING;
                    """, (id_tecnico, base_principal))
                for ct in request.ctBases:
                    if ct and ct != base_principal:
                        cur.execute("""
                            INSERT INTO tb_colaborador_base (id_colaborador, ct_codigo, tipo_vinculo)
                            VALUES (%s, %s, 'SECUNDARIO')
                            ON CONFLICT (id_colaborador, ct_codigo) DO NOTHING;
                        """, (id_tecnico, ct))
            elif base_principal:
                cur.execute("""
                    INSERT INTO tb_colaborador_base (id_colaborador, ct_codigo, tipo_vinculo)
                    VALUES (%s, %s, 'PRINCIPAL')
                    ON CONFLICT (id_colaborador, ct_codigo) DO NOTHING;
                """, (id_tecnico, base_principal))

            return {"message": "Técnico atualizado com sucesso."}
    except HTTPException:
        raise
    except Exception as e:
        err_msg = str(e)
        if "tb_colaborador_ct_codigo_base_fkey" in err_msg or "tb_colaborador_base_ct_codigo_fkey" in err_msg:
            raise HTTPException(status_code=400, detail="Base ATP ou CT informado não está cadastrado no sistema.")
        if "unique constraint" in err_msg.lower() or "duplicate key" in err_msg.lower():
            raise HTTPException(status_code=400, detail="Já existe um registro conflitante para a matrícula informada.")
        logger.exception("Erro ao atualizar colaborador")
        raise HTTPException(status_code=500, detail="Erro interno ao atualizar colaborador.")

@router.delete("/tecnicos/{id_tecnico}")
def delete_tecnico(id_tecnico: int, current_user: Dict[str, Any] = Depends(get_current_user)):
    user_role = current_user.get("role", "").upper()
    if not _is_moderator_role(user_role):
        raise HTTPException(
            status_code=403,
            detail="Operação não permitida: Apenas moderadores podem excluir colaboradores. Para inativar, altere o status para 'Inativo'."
        )
    with get_db_cursor(commit=True) as cur:
        cur.execute("SELECT matricula, role, id_usuario FROM tb_tecnico WHERE id_tecnico = %s;", (id_tecnico,))
        t_row = cur.fetchone()
        if not t_row:
            raise HTTPException(status_code=404, detail="Colaborador não encontrado.")

        matricula = str(t_row.get("matricula") or "").strip()
        target_role = str(t_row.get("role") or "").strip().upper()
        actor_mat = str(current_user.get("sub") or "").strip().upper()
        if actor_mat and matricula.upper() == actor_mat:
            raise HTTPException(
                status_code=403,
                detail="Operação não permitida: você não pode excluir sua própria conta."
            )

        if _is_moderator_role(target_role):
            cur.execute("""
                SELECT COUNT(*) AS total
                FROM tb_colaborador
                WHERE ativo = true
                  AND UPPER(COALESCE(role, '')) IN ('MODERADOR', 'ROLE_MODERADOR', 'SUPER_ADMIN')
                  AND id_colaborador <> %s;
            """, (id_tecnico,))
            if (cur.fetchone() or {}).get("total", 0) == 0:
                raise HTTPException(
                    status_code=400,
                    detail="Operação não permitida: não é possível excluir o último Moderador ativo do sistema."
                )

        # Impede exclusão se houver chamados vinculados ao técnico
        cur.execute("SELECT COUNT(*) AS total FROM tb_chamado WHERE id_tecnico = %s;", (id_tecnico,))
        ch_row = cur.fetchone()
        if ch_row and ch_row.get("total", 0) > 0:
            raise HTTPException(
                status_code=400,
                detail="Operação não permitida: Este técnico possui chamados vinculados no histórico. Altere o status para 'Inativo' em vez de excluir."
            )

        # Remove dependências filhas e auto-referências antes de excluir o colaborador
        cur.execute("UPDATE tb_colaborador SET id_gestor = NULL WHERE id_gestor = %s;", (id_tecnico,))
        cur.execute("UPDATE tb_colaborador SET id_gestor_emprestimo = NULL WHERE id_gestor_emprestimo = %s;", (id_tecnico,))
        cur.execute("DELETE FROM tb_apuracao_mensal WHERE id_tecnico = %s;", (id_tecnico,))
        cur.execute("DELETE FROM tb_colaborador_base WHERE id_colaborador = %s;", (id_tecnico,))
        cur.execute("DELETE FROM tb_colaborador WHERE id_colaborador = %s;", (id_tecnico,))

        # Limpa usuário associado se não houver outro colaborador vinculado à mesma matrícula/id_usuario
        id_usr = t_row.get("id_usuario")
        if id_usr:
            cur.execute("""
                DELETE FROM tb_usuario
                WHERE id_usuario = %s
                  AND NOT EXISTS (SELECT 1 FROM tb_colaborador WHERE id_usuario = %s);
            """, (id_usr, id_usr))
        elif matricula:
            cur.execute("""
                DELETE FROM tb_usuario
                WHERE UPPER(TRIM(matricula)) = UPPER(TRIM(%s))
                  AND NOT EXISTS (SELECT 1 FROM tb_colaborador WHERE UPPER(TRIM(matricula)) = UPPER(TRIM(%s)));
            """, (matricula, matricula))

        return {"message": "Colaborador removido com sucesso."}

@router.put("/tecnicos/{id_tecnico}/reset-senha")
def reset_senha(id_tecnico: int, request: Optional[ResetSenhaRequest] = None, current_user: Dict[str, Any] = Depends(get_current_user)):
    with get_db_cursor(commit=True) as cur:
        cur.execute("SELECT matricula, role, id_usuario FROM tb_tecnico WHERE id_tecnico = %s;", (id_tecnico,))
        t = cur.fetchone()
        if not t:
            raise HTTPException(status_code=404, detail="Técnico não encontrado.")

        target_role = str(t.get("role") or "PADRAO").strip().upper()
        _validar_escopo_supervisor_tecnico(cur, current_user, id_tecnico, target_role)

        senha_hash = hash_password(get_default_user_password())
        msg = "Senha resetada para a senha padrão de primeiro acesso com sucesso."

        cur.execute("UPDATE tb_tecnico SET senha = %s, is_primeiro_acesso = true WHERE id_tecnico = %s;", (senha_hash, id_tecnico))

        # Sincronização automática com tb_usuario e tb_supervisor
        mat_upper = str(t.get("matricula") or "").strip().upper()
        id_usr = t.get("id_usuario")
        if id_usr:
            cur.execute("UPDATE tb_usuario SET senha_hash = %s, is_primeiro_acesso = true WHERE id_usuario = %s;", (senha_hash, id_usr))
        elif mat_upper:
            cur.execute("UPDATE tb_usuario SET senha_hash = %s, is_primeiro_acesso = true WHERE UPPER(TRIM(matricula)) = %s;", (senha_hash, mat_upper))
        if mat_upper:
            cur.execute("UPDATE tb_supervisor SET senha = %s, is_primeiro_acesso = true WHERE UPPER(TRIM(matricula)) = %s;", (senha_hash, mat_upper))

        return {"message": msg}

@router.get("/supervisores")
def list_supervisores(current_user: Dict[str, Any] = Depends(get_current_user)):
    is_mod = (current_user.get("role") or "").upper() in ("MODERADOR", "ROLE_MODERADOR")
    with get_db_cursor() as cur:
        cur.execute("""
            SELECT s.id_supervisor, s.matricula, s.nome_completo, s.email, s.celular_corporativo, s.ativo, s.role, s.cpf, s.id_coordenador,
                   (SELECT MAX(c2.id_colaborador) FROM tb_colaborador c2 WHERE UPPER(TRIM(c2.matricula)) = UPPER(TRIM(s.matricula))) AS id_colaborador
            FROM tb_supervisor s
            WHERE s.ativo = true
              AND UPPER(COALESCE(s.role, '')) = 'ADMINISTRADOR'
              AND UPPER(TRIM(COALESCE(s.matricula, ''))) NOT IN ('72916-SUP', '72916', '72916-TEC', 'ADMIN')
              AND UPPER(COALESCE(s.nome_completo, '')) NOT LIKE '%%(SUPERVISOR)%%'
              AND UPPER(COALESCE(s.nome_completo, '')) NOT LIKE '%%TESTE%%'
              AND NOT EXISTS (
                  SELECT 1 FROM tb_colaborador c
                  WHERE UPPER(TRIM(c.matricula)) = UPPER(TRIM(s.matricula))
                    AND COALESCE(c.cargo, '') ILIKE %s
              )
            ORDER BY s.nome_completo ASC;
        """, ('%COORDENADOR%',))
        rows = cur.fetchall()
        return [
            {
                "idSupervisor": r["id_supervisor"],
                "idColaborador": r.get("id_colaborador"),
                "matricula": r["matricula"],
                "nomeCompleto": r["nome_completo"],
                "email": r.get("email"),
                "celularCorporativo": r.get("celular_corporativo"),
                "cpf": r.get("cpf") if is_mod else None,
                "idCoordenador": r.get("id_coordenador"),
                "ativo": r.get("ativo", True),
                "role": r.get("role") or "ADMINISTRADOR"
            }
            for r in rows
        ]

@router.get("/bases")
def list_bases(idSupervisor: Optional[int] = Query(None), current_user: Dict[str, Any] = Depends(get_current_user)):
    with get_db_cursor() as cur:
        ctx = obter_contexto_supervisor_detalhado(cur, current_user)
        is_sup = bool(ctx.get("isSupervisor"))
        sup_id = ctx.get("idSupervisor")

        if is_sup:
            if ctx.get("isTeste") and ctx.get("bases"):
                return [
                    {
                        "idBase": -1 - idx,
                        "ctCodigo": b["ctCodigo"],
                        "nomeAtp": b["nomeBase"],
                        "cidade": "CURITIBA",
                        "uf": "PR",
                        "idSupervisor": sup_id,
                        "atpResumidas": b.get("torreLabel") or b["nomeBase"],
                        "torreLabel": b.get("torreLabel"),
                        "isTeste": bool(b.get("isTeste")),
                    }
                    for idx, b in enumerate(ctx["bases"])
                ]

            if sup_id:
                cur.execute(
                    """
                    SELECT
                        COALESCE(b.id_base, -sb.id_supervisor_base) AS id_base,
                        sb.ct_codigo,
                        COALESCE(NULLIF(TRIM(sb.nome_exibicao), ''), b.nome_atp, sb.ct_codigo) AS nome_atp,
                        b.cidade,
                        b.uf,
                        sb.id_supervisor,
                        COALESCE(b.atp_resumidas, sb.torre_label) AS atp_resumidas,
                        sb.torre_label,
                        COALESCE(sb.is_teste, false) AS is_teste
                    FROM tb_supervisor_base sb
                    LEFT JOIN tb_base_atp b ON b.ct_codigo = sb.ct_codigo
                    WHERE sb.id_supervisor = %s
                      AND COALESCE(sb.ativo, true) = true
                      AND COALESCE(sb.is_teste, false) = false
                      AND sb.ct_codigo <> 'TESTE-SUP17'
                    ORDER BY b.cidade ASC NULLS LAST, sb.ct_codigo ASC, sb.torre_label ASC NULLS LAST;
                    """,
                    (sup_id,),
                )
                sb_rows = cur.fetchall()
                if sb_rows:
                    return [
                        {
                            "idBase": r["id_base"],
                            "ctCodigo": r["ct_codigo"],
                            "nomeAtp": r["nome_atp"],
                            "cidade": r.get("cidade"),
                            "uf": r.get("uf"),
                            "idSupervisor": r.get("id_supervisor"),
                            "atpResumidas": r.get("atp_resumidas"),
                            "torreLabel": r.get("torre_label"),
                            "isTeste": bool(r.get("is_teste", False)),
                        }
                        for r in sb_rows
                    ]

        is_sup_legacy, sup_id_legacy, sup_bases = obter_contexto_supervisor(cur, current_user)
        sql = """
            SELECT b.id_base, b.ct_codigo, b.nome_atp, b.cidade, b.uf, b.id_supervisor, b.atp_resumidas
            FROM tb_base_atp b
            WHERE COALESCE(b.ativa, true) = true
              AND COALESCE(b.ct_codigo, '') <> 'TESTE-SUP17'
        """
        params = []
        if is_sup_legacy:
            if sup_id_legacy or sup_bases:
                sql += " AND (b.id_supervisor = %s OR b.ct_codigo = ANY(%s))"
                params.extend([sup_id_legacy, sup_bases])
            else:
                sql += " AND 1=0"
        elif idSupervisor:
            sql += """
                AND (b.id_supervisor = %s
                   OR b.ct_codigo IN (
                       SELECT sb.ct_codigo
                       FROM tb_supervisor_base sb
                       WHERE sb.id_supervisor = %s
                         AND COALESCE(sb.ativo, true) = true
                         AND COALESCE(sb.is_teste, false) = false
                       UNION
                       SELECT codigo_base_atp
                       FROM tb_tecnico
                       WHERE id_supervisor = %s
                         AND COALESCE(ativo, true) = true
                         AND COALESCE(status_colaborador, 'Ativo') IN ('Ativo', 'Emprestado')
                         AND codigo_base_atp IS NOT NULL
                       UNION
                       SELECT codigo_base_atp_emprestimo
                       FROM tb_tecnico
                       WHERE id_supervisor_emprestimo = %s
                         AND COALESCE(ativo, true) = true
                         AND COALESCE(status_colaborador, 'Ativo') IN ('Ativo', 'Emprestado')
                         AND codigo_base_atp_emprestimo IS NOT NULL
                   ))
            """
            params.extend([idSupervisor, idSupervisor, idSupervisor, idSupervisor])
        sql += " ORDER BY b.cidade ASC, b.nome_atp ASC;"
        cur.execute(sql, tuple(params))
        rows = cur.fetchall()
        return [
            {
                "idBase": r["id_base"],
                "ctCodigo": r["ct_codigo"],
                "nomeAtp": r["nome_atp"],
                "cidade": r.get("cidade"),
                "uf": r.get("uf"),
                "idSupervisor": r.get("id_supervisor"),
                "atpResumidas": r.get("atp_resumidas"),
                "torreLabel": None,
                "isTeste": False,
            }
            for r in rows
        ]

@router.get("/tecnicos/relatorio-acessos")
def get_relatorio_acessos(
    dataInicio: Optional[str] = Query(None, description="Data inicial YYYY-MM-DD"),
    dataFim: Optional[str] = Query(None, description="Data final YYYY-MM-DD"),
    idCampanha: Optional[int] = Query(None, description="ID da Campanha (ativa ou encerrada)"),
    perfil: Optional[str] = Query("TODOS", description="TODOS, OPERACAO, TECNICOS, SUPERVISORES, MODERADORES"),
    statusAcesso: Optional[str] = Query("TODOS", description="TODOS, COM_ACESSO, SEM_ACESSO"),
    statusColaborador: Optional[str] = Query("ATIVOS", description="ATIVOS, INATIVOS, TODOS"),
    idSupervisor: Optional[int] = Query(None, description="Filtrar por Supervisor"),
    codigoBaseAtp: Optional[str] = Query(None, description="Filtrar por Base ATP"),
    busca: Optional[str] = Query(None, description="Busca textual por nome, matrícula, cidade ou base"),
    exportar: Optional[str] = Query(None, description="Formato de exportação: xlsx"),
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    """
    Relatório oficial de adesão e acessos à plataforma para a Gestão de Usuários.
    Consulta unificada de Técnicos, Supervisores, Moderadores e Administradores com
    suporte a filtro dinâmico por perfil, campanhas ativas, campanhas encerradas e períodos customizados.
    """
    try:
        user_role = (current_user.get("role") or "").upper()
        if user_role not in ("MODERADOR", "ROLE_MODERADOR", "SUPER_ADMIN"):
            raise HTTPException(status_code=403, detail="Acesso restrito a Moderadores no Controle de Acessos.")

        with get_db_cursor() as cur:
            is_sup, sup_id, _ = obter_contexto_supervisor(cur, current_user)
            if is_sup and sup_id:
                idSupervisor = sup_id

            # 1. Definição do Intervalo de Período & Campanha
            dt_ini_str = None
            dt_fim_str = None
            campanha_nome = "Período Personalizado"

            if idCampanha:
                cur.execute("""
                    SELECT id_campanha, data_inicio, data_fim, ativa, duracao_meses
                    FROM tb_campanha
                    WHERE id_campanha = %s
                    LIMIT 1;
                """, (idCampanha,))
                camp_row = cur.fetchone()
                if camp_row:
                    dt_ini = camp_row["data_inicio"]
                    dt_fim = camp_row["data_fim"]
                    dt_ini_str = dt_ini.isoformat() if hasattr(dt_ini, 'isoformat') else str(dt_ini)[:10]
                    dt_fim_str = dt_fim.isoformat() if hasattr(dt_fim, 'isoformat') else str(dt_fim)[:10]
                    st_camp = "Ativa" if camp_row.get("ativa") else "Encerrada"
                    campanha_nome = f"Campanha {dt_ini_str[:7]} ({st_camp})"

            if not dt_ini_str or not dt_fim_str:
                if dataInicio and dataFim:
                    dt_ini_str = dataInicio.strip()
                    dt_fim_str = dataFim.strip()
                elif dataInicio:
                    dt_ini_str = dataInicio.strip()
                    dt_fim_str = date.today().isoformat()
                else:
                    # Busca campanha ativa padrão
                    cur.execute("""
                        SELECT id_campanha, data_inicio, data_fim, ativa
                        FROM tb_campanha
                        WHERE ativa = true
                        ORDER BY data_inicio DESC
                        LIMIT 1;
                    """)
                    camp_ativa = cur.fetchone()
                    if camp_ativa and camp_ativa.get("data_inicio") and camp_ativa.get("data_fim"):
                        dt_ini = camp_ativa["data_inicio"]
                        dt_fim = camp_ativa["data_fim"]
                        dt_ini_str = dt_ini.isoformat() if hasattr(dt_ini, 'isoformat') else str(dt_ini)[:10]
                        dt_fim_str = dt_fim.isoformat() if hasattr(dt_fim, 'isoformat') else str(dt_fim)[:10]
                        campanha_nome = "Campanha Vigente"
                    else:
                        hoje = date.today()
                        dt_ini_str = date(hoje.year, hoje.month, 1).isoformat()
                        dt_fim_str = hoje.isoformat()

            # 2. Sessões agrupadas por matrícula dentro do período (inclusivo para todos os perfis)
            cur.execute("""
                SELECT 
                    UPPER(TRIM(s.matricula)) AS matricula_norm,
                    COUNT(*) AS total_sessoes,
                    MIN(s.login_at) AS primeiro_login,
                    MAX(s.login_at) AS ultimo_login,
                    COALESCE(SUM(s.duracao_segundos), 0) AS tempo_total_segundos
                FROM tb_sessao_acesso s
                WHERE s.login_at >= %s::date 
                  AND s.login_at < (%s::date + interval '1 day')
                GROUP BY UPPER(TRIM(s.matricula));
            """, (dt_ini_str, dt_fim_str))
            sessoes_rows = cur.fetchall()
            sessoes_map: Dict[str, dict] = {
                r["matricula_norm"]: r for r in sessoes_rows
            }

            # 3. Consulta unificada de colaboradores (Somente 3 roles oficiais: PADRAO=Técnico, ADMINISTRADOR=Supervisor, MODERADOR=Analista/TI)
            # Flag is_ativo_vinculo identifica se o colaborador está ativo em operação ou inativo/desligado.
            cur.execute("""
                -- 1. Técnicos (Ativos e Inativos)
                SELECT 
                    t.id_tecnico AS id_registro,
                    t.matricula,
                    t.nome_completo,
                    CASE 
                        WHEN UPPER(COALESCE(t.role, '')) IN ('MODERADOR', 'ROLE_MODERADOR') THEN 'Moderador'
                        WHEN UPPER(COALESCE(t.role, '')) IN ('ADMINISTRADOR', 'ADMIN', 'ROLE_ADMIN', 'SUPERVISOR', 'ROLE_SUPERVISOR') THEN 'Supervisor'
                        ELSE 'Técnico'
                    END AS perfil,
                    COALESCE(t.cargo, 'Técnico de Campo') AS cargo,
                    COALESCE(NULLIF(TRIM(t.codigo_base_atp_emprestimo), ''), NULLIF(TRIM(t.codigo_base_atp), ''), b.ct_codigo) AS codigo_base_atp,
                    COALESCE(
                        NULLIF(TRIM(b.cidade), ''),
                        NULLIF(TRIM(t.cidade_uf), ''),
                        NULLIF(TRIM(b.nome_atp), ''),
                        NULLIF(TRIM(t.nome_base_origem), ''),
                        NULLIF(TRIM(t.codigo_base_atp), ''),
                        '-'
                    ) AS cidade_raw,
                    COALESCE(t.id_supervisor_emprestimo, t.id_supervisor, b.id_supervisor) AS id_supervisor,
                    COALESCE(
                        NULLIF(TRIM(s_emp.nome_completo), ''),
                        NULLIF(TRIM(s_dir.nome_completo), ''),
                        NULLIF(TRIM(s_base.nome_completo), ''),
                        NULLIF(TRIM(b.supervisor), ''),
                        'Não Atribuído'
                    ) AS nome_supervisor_raw,
                    (t.ativo = true AND COALESCE(t.status_colaborador, 'Ativo') IN ('Ativo', 'Emprestado') AND t.data_demissao IS NULL) AS is_ativo_vinculo,
                    1 AS prioridade_origem
                FROM tb_tecnico t
                LEFT JOIN tb_supervisor s_dir ON t.id_supervisor = s_dir.id_supervisor
                LEFT JOIN tb_supervisor s_emp ON t.id_supervisor_emprestimo = s_emp.id_supervisor
                LEFT JOIN tb_base_atp b ON b.ct_codigo = COALESCE(
                    NULLIF(TRIM(t.codigo_base_atp_emprestimo), ''),
                    NULLIF(TRIM(t.codigo_base_atp), ''),
                    (SELECT tb.ct_codigo FROM tb_tecnico_base tb WHERE tb.id_tecnico = t.id_tecnico LIMIT 1)
                )
                LEFT JOIN tb_supervisor s_base ON b.id_supervisor = s_base.id_supervisor

                UNION ALL

                -- 2. Supervisores (Role: ADMINISTRADOR)
                SELECT 
                    sup.id_supervisor AS id_registro,
                    sup.matricula,
                    sup.nome_completo,
                    CASE 
                        WHEN UPPER(COALESCE(sup.role, '')) IN ('MODERADOR', 'ROLE_MODERADOR') THEN 'Moderador'
                        ELSE 'Supervisor'
                    END AS perfil,
                    'Supervisor de Campo' AS cargo,
                    NULL AS codigo_base_atp,
                    'Base Central' AS cidade_raw,
                    sup.id_supervisor,
                    'Coordenação' AS nome_supervisor_raw,
                    sup.ativo AS is_ativo_vinculo,
                    2 AS prioridade_origem
                FROM tb_supervisor sup

                UNION ALL

                -- 3. Moderadores (MODERADOR = Analista/TI) e Supervisores (ADMINISTRADOR) em tb_usuario
                SELECT 
                    u.id_usuario AS id_registro,
                    u.matricula,
                    u.nome_completo,
                    CASE 
                        WHEN UPPER(u.perfil_acesso::text) = 'MODERADOR' THEN 'Moderador'
                        ELSE 'Supervisor'
                    END AS perfil,
                    CASE 
                        WHEN UPPER(u.perfil_acesso::text) = 'MODERADOR' THEN 'Analista / TI'
                        ELSE 'Supervisor de Campo'
                    END AS cargo,
                    NULL AS codigo_base_atp,
                    CASE 
                        WHEN UPPER(u.perfil_acesso::text) = 'MODERADOR' THEN 'Gestão Central'
                        ELSE 'Base Central'
                    END AS cidade_raw,
                    NULL AS id_supervisor,
                    CASE 
                        WHEN UPPER(u.perfil_acesso::text) = 'MODERADOR' THEN 'Governança'
                        ELSE 'Coordenação'
                    END AS nome_supervisor_raw,
                    (
                        u.ativo = true 
                        AND NOT EXISTS (
                            SELECT 1 FROM tb_colaborador c 
                            WHERE UPPER(TRIM(c.matricula)) = UPPER(TRIM(u.matricula)) 
                              AND (c.ativo = false OR COALESCE(c.status_colaborador, 'Ativo') NOT IN ('Ativo', 'Emprestado'))
                        )
                    ) AS is_ativo_vinculo,
                    3 AS prioridade_origem
                FROM tb_usuario u
                WHERE UPPER(u.perfil_acesso::text) IN ('MODERADOR', 'ADMINISTRADOR', 'ADMIN')
                ORDER BY prioridade_origem DESC, nome_completo ASC;
            """)
            colab_rows = cur.fetchall()

            def extract_first_name(raw_name: Optional[str], fallback: str = "Não Atribuído") -> str:
                if not raw_name or not str(raw_name).strip():
                    return fallback
                clean = str(raw_name).strip()
                if clean in ("Não Atribuído", "Coordenação", "Governança"):
                    return clean
                first = clean.split()[0]
                return first.capitalize()

            def format_city_name(raw_city: Optional[str]) -> str:
                if not raw_city or not str(raw_city).strip() or str(raw_city).strip() == "-":
                    return "-"
                c = str(raw_city).strip()
                for sep in (" - ", "/", " | "):
                    if sep in c:
                        part = c.split(sep)[0].strip()
                        if len(part) >= 3:
                            c = part
                            break
                preps = {"da", "de", "do", "das", "dos", "e"}
                words = c.lower().split()
                formatted = [
                    w if (idx > 0 and w in preps) else w.capitalize()
                    for idx, w in enumerate(words)
                ]
                return " ".join(formatted) if formatted else "-"

            # 3.5 Busca apuração de elegibilidade e premiação para o período de referência
            cur.execute("""
                SELECT MAX(mes_ano) AS ref_mes
                FROM tb_apuracao_mensal
                WHERE mes_ano >= DATE_TRUNC('month', %s::date)::date
                  AND mes_ano <= DATE_TRUNC('month', %s::date)::date
                  AND total_chamados > 0;
            """, (dt_ini_str, dt_fim_str))
            ref_row = cur.fetchone()
            ref_mes = ref_row["ref_mes"] if ref_row and ref_row.get("ref_mes") else None

            if not ref_mes:
                cur.execute("""
                    SELECT MAX(mes_ano) AS ref_mes
                    FROM tb_apuracao_mensal
                    WHERE mes_ano <= DATE_TRUNC('month', %s::date)::date
                      AND total_chamados > 0;
                """, (dt_fim_str,))
                ref_row2 = cur.fetchone()
                ref_mes = ref_row2["ref_mes"] if ref_row2 and ref_row2.get("ref_mes") else None

            apuracao_map: Dict[int, dict] = {}
            if ref_mes:
                cur.execute("""
                    SELECT id_tecnico, total_chamados, pontuacao_total, status_elegibilidade
                    FROM tb_apuracao_mensal
                    WHERE mes_ano = %s;
                """, (ref_mes,))
                for ar in cur.fetchall():
                    apuracao_map[int(ar["id_tecnico"])] = ar

            # 4. Deduplicação por matrícula (prioridade_origem maior prevalece) e cruzamento com sessões
            colaboradores_map: Dict[str, dict] = {}
            for r in colab_rows:
                mat = str(r["matricula"] or "").strip().upper()
                if not mat or mat in colaboradores_map:
                    continue

                sess = sessoes_map.get(mat, {})
                qtd = int(sess.get("total_sessoes", 0))
                status_acesso = "COM_ACESSO" if qtd > 0 else "SEM_ACESSO"
                primeiro = sess.get("primeiro_login")
                ultimo = sess.get("ultimo_login")
                duracao = int(sess.get("tempo_total_segundos", 0))

                cidade_fmt = format_city_name(r.get("cidade_raw"))
                sup_first_name = extract_first_name(r.get("nome_supervisor_raw"))

                # Resolução de Elegibilidade e Valor do Prêmio (apenas para Técnicos)
                elegibilidade_label = None
                elegivel_flag = None
                valor_premio = None

                if r["perfil"] == "Técnico":
                    ap = apuracao_map.get(int(r["id_registro"]))
                    sem_chamados = (not ap) or (not ap.get("total_chamados")) or (int(ap["total_chamados"]) == 0)
                    pts = 0.0 if sem_chamados else float(ap.get("pontuacao_total") or 0.0)
                    is_el = False if sem_chamados else bool(ap.get("status_elegibilidade"))

                    premio = 0.0
                    if is_el:
                        if pts >= 90.0:
                            premio = 300.0
                        elif pts >= 80.0:
                            premio = 200.0
                        elif pts >= 70.0:
                            premio = 100.0

                    elegivel_flag = is_el
                    elegibilidade_label = "Elegível" if is_el else "Inelegível"
                    valor_premio = premio

                colaboradores_map[mat] = {
                    "idRegistro": r["id_registro"],
                    "matricula": r["matricula"],
                    "nomeCompleto": r["nome_completo"],
                    "perfil": r["perfil"],
                    "cargo": r["cargo"],
                    "codigoBaseAtp": r.get("codigo_base_atp"),
                    "cidadeUf": cidade_fmt,
                    "cidadeColaborador": cidade_fmt,
                    "idSupervisor": r.get("id_supervisor"),
                    "nomeSupervisor": sup_first_name,
                    "qtdAcessos": qtd,
                    "primeiroAcesso": primeiro.isoformat() if primeiro else None,
                    "ultimoAcesso": ultimo.isoformat() if ultimo else None,
                    "duracaoSegundos": duracao,
                    "statusAcesso": status_acesso,
                    "statusVinculo": "Ativo" if bool(r.get("is_ativo_vinculo")) else "Inativo",
                    "isAtivoVinculo": bool(r.get("is_ativo_vinculo")),
                    "elegibilidade": elegibilidade_label,
                    "elegivel": elegivel_flag,
                    "valorPremio": valor_premio
                }

            sc_up = (statusColaborador if isinstance(statusColaborador, str) else "ATIVOS").strip().upper()
            if sc_up == "ATIVOS":
                base_por_vinculo = [c for c in colaboradores_map.values() if c["isAtivoVinculo"]]
            elif sc_up == "INATIVOS":
                base_por_vinculo = [c for c in colaboradores_map.values() if not c["isAtivoVinculo"]]
            else:
                base_por_vinculo = list(colaboradores_map.values())

            colaboradores = sorted(
                base_por_vinculo,
                key=lambda x: (0 if x["statusAcesso"] == "COM_ACESSO" else 1, -x["qtdAcessos"], (x["nomeCompleto"] or "").lower())
            )

            # 5. Cálculo dos KPIs Globais (do recorte temporal completo)
            tecnicos_todos = [c for c in colaboradores if c["perfil"] == "Técnico"]
            tecnicos_acessaram = [c for c in tecnicos_todos if c["statusAcesso"] == "COM_ACESSO"]
            tot_tec_cadastrados = len(tecnicos_todos)
            tot_tec_acessaram = len(tecnicos_acessaram)
            taxa_adesao_tec = round((tot_tec_acessaram / tot_tec_cadastrados * 100), 1) if tot_tec_cadastrados > 0 else 0.0
            tot_tec_sem_acesso = tot_tec_cadastrados - tot_tec_acessaram

            supervisores_todos = [c for c in colaboradores if c["perfil"] == "Supervisor"]
            supervisores_acessaram = [c for c in supervisores_todos if c["statusAcesso"] == "COM_ACESSO"]
            tot_sup_cadastrados = len(supervisores_todos)
            tot_sup_acessaram = len(supervisores_acessaram)
            taxa_adesao_sup = round((tot_sup_acessaram / tot_sup_cadastrados * 100), 1) if tot_sup_cadastrados > 0 else 0.0
            tot_sup_sem_acesso = tot_sup_cadastrados - tot_sup_acessaram

            moderadores_todos = [c for c in colaboradores if c["perfil"] == "Moderador"]
            moderadores_acessaram = [c for c in moderadores_todos if c["statusAcesso"] == "COM_ACESSO"]
            tot_mod_cadastrados = len(moderadores_todos)
            tot_mod_acessaram = len(moderadores_acessaram)
            taxa_adesao_mod = round((tot_mod_acessaram / tot_mod_cadastrados * 100), 1) if tot_mod_cadastrados > 0 else 0.0
            tot_mod_sem_acesso = tot_mod_cadastrados - tot_mod_acessaram

            total_sessoes_geral = sum(c["qtdAcessos"] for c in colaboradores)

            # 6. Aplicação de Filtros Opcionais de Listagem
            itens_filtrados = colaboradores

            if perfil and perfil.upper() != "TODOS":
                p_up = perfil.upper()
                if p_up in ("OPERACAO", "TECNICOS_E_SUPERVISORES"):
                    itens_filtrados = [c for c in itens_filtrados if c["perfil"] in ("Técnico", "Supervisor")]
                elif p_up in ("TECNICOS", "TECNICO"):
                    itens_filtrados = [c for c in itens_filtrados if c["perfil"] == "Técnico"]
                elif p_up in ("SUPERVISORES", "SUPERVISOR"):
                    itens_filtrados = [c for c in itens_filtrados if c["perfil"] == "Supervisor"]
                elif p_up in ("MODERADORES", "MODERADOR", "ADMINS"):
                    itens_filtrados = [c for c in itens_filtrados if c["perfil"] == "Moderador"]

            if statusAcesso and statusAcesso.upper() != "TODOS":
                st_norm = "COM_ACESSO" if statusAcesso.upper() in ("COM_ACESSO", "ACESSARAM") else "SEM_ACESSO"
                itens_filtrados = [c for c in itens_filtrados if c["statusAcesso"] == st_norm]

            if idSupervisor:
                itens_filtrados = [c for c in itens_filtrados if c["idSupervisor"] == idSupervisor]

            if codigoBaseAtp and codigoBaseAtp.strip():
                cb_norm = codigoBaseAtp.strip().upper()
                itens_filtrados = [c for c in itens_filtrados if (c["codigoBaseAtp"] or "").strip().upper() == cb_norm]

            if busca and busca.strip():
                b = busca.strip().lower()
                itens_filtrados = [
                    c for c in itens_filtrados
                    if b in (c["nomeCompleto"] or "").lower()
                    or b in (c["matricula"] or "").lower()
                    or b in (c["codigoBaseAtp"] or "").lower()
                    or b in (c["cidadeUf"] or "").lower()
                    or b in (c["nomeSupervisor"] or "").lower()
                    or b in (c["perfil"] or "").lower()
                ]

            total_sessoes_filtrados = sum(c["qtdAcessos"] for c in itens_filtrados)

            # 7. Exportação em Excel (.xlsx) se solicitada
            if exportar and exportar.lower() == "xlsx":
                import openpyxl
                from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
                from openpyxl.utils import get_column_letter

                wb = openpyxl.Workbook()

                # --- ABA 1: RESUMO EXECUTIVO ---
                ws_resumo = wb.active
                ws_resumo.title = "Resumo Executivo"
                ws_resumo.views.sheetView[0].showGridLines = True

                fill_header = PatternFill(start_color="0F172A", end_color="0F172A", fill_type="solid")
                fill_teal = PatternFill(start_color="0D9488", end_color="0D9488", fill_type="solid")
                fill_card = PatternFill(start_color="F8FAFC", end_color="F8FAFC", fill_type="solid")
                font_title = Font(name="Calibri", size=15, bold=True, color="FFFFFF")
                font_sub = Font(name="Calibri", size=10, italic=True, color="FFFFFF")
                font_bold = Font(name="Calibri", size=11, bold=True, color="0F172A")
                font_regular = Font(name="Calibri", size=11, color="334155")
                border_thin = Border(
                    left=Side(style='thin', color='CBD5E1'),
                    right=Side(style='thin', color='CBD5E1'),
                    top=Side(style='thin', color='CBD5E1'),
                    bottom=Side(style='thin', color='CBD5E1')
                )

                ws_resumo.merge_cells("A1:E2")
                cell_title = ws_resumo["A1"]
                cell_title.value = "RELATÓRIO DE ACESSOS À PLATAFORMA - GESTÃO DE USUÁRIOS"
                cell_title.fill = fill_header
                cell_title.font = font_title
                cell_title.alignment = Alignment(horizontal="center", vertical="center")

                ws_resumo.merge_cells("A3:E3")
                cell_sub = ws_resumo["A3"]
                perfil_label = perfil.upper() if perfil else "TODOS"
                cell_sub.value = f"Período: {dt_ini_str} até {dt_fim_str} • {campanha_nome} • Filtro Perfil: {perfil_label} • Gerado em: {agora_brasilia().strftime('%d/%m/%Y %H:%M')}"
                cell_sub.fill = fill_teal
                cell_sub.font = font_sub
                cell_sub.alignment = Alignment(horizontal="center", vertical="center")

                kpi_data = [
                    ("Total de Técnicos Cadastrados (Ativos)", tot_tec_cadastrados),
                    ("Total de Técnicos que Acessaram no Período", tot_tec_acessaram),
                    ("Taxa de Adesão dos Técnicos", f"{taxa_adesao_tec}%"),
                    ("Técnicos que Não Acessaram no Período", tot_tec_sem_acesso),
                    ("Total de Supervisores Cadastrados (Ativos)", tot_sup_cadastrados),
                    ("Supervisores que Acessaram no Período", tot_sup_acessaram),
                    ("Taxa de Adesão dos Supervisores", f"{taxa_adesao_sup}%"),
                    ("Supervisores que Não Acessaram no Período", tot_sup_sem_acesso),
                    ("Moderadores (Analistas / TI) Cadastrados (Ativos)", tot_mod_cadastrados),
                    ("Moderadores (Analistas / TI) que Acessaram no Período", tot_mod_acessaram),
                    ("Volume Total de Sessões no Recorte Selecionado", total_sessoes_filtrados),
                    ("Total de Colaboradores no Recorte Atual", len(itens_filtrados))
                ]

                ws_resumo.cell(row=5, column=1, value="INDICADOR / MÉTRICA").font = font_bold
                ws_resumo.cell(row=5, column=1).fill = fill_card
                ws_resumo.cell(row=5, column=2, value="VALOR CONSOLIDADO").font = font_bold
                ws_resumo.cell(row=5, column=2).fill = fill_card
                ws_resumo.cell(row=5, column=1).border = border_thin
                ws_resumo.cell(row=5, column=2).border = border_thin

                for idx, (label, val) in enumerate(kpi_data, start=6):
                    c1 = ws_resumo.cell(row=idx, column=1, value=label)
                    c2 = ws_resumo.cell(row=idx, column=2, value=val)
                    c1.font = font_regular
                    c2.font = font_bold
                    c1.border = border_thin
                    c2.border = border_thin
                    c2.alignment = Alignment(horizontal="center")

                ws_resumo.column_dimensions["A"].width = 48
                ws_resumo.column_dimensions["B"].width = 25

                # --- ABA 2: LISTA DE COLABORADORES ---
                ws_lista = wb.create_sheet(title="Lista de Colaboradores")
                ws_lista.views.sheetView[0].showGridLines = True

                headers = [
                    "Matrícula", "Nome Completo", "Perfil", "Cargo",
                    "Supervisor", "Base ATP", "Acesso",
                    "Qtd Acessos", "Primeiro Acesso", "Último Acesso", "Tempo Conectado",
                    "Elegibilidade", "Valor do Prêmio"
                ]

                for col_idx, h in enumerate(headers, start=1):
                    cell = ws_lista.cell(row=1, column=col_idx, value=h)
                    cell.fill = fill_teal
                    cell.font = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
                    cell.alignment = Alignment(horizontal="center", vertical="center")
                    cell.border = border_thin

                def format_date_br(iso_s):
                    if not iso_s:
                        return "-"
                    try:
                        dt = datetime.fromisoformat(iso_s)
                        return dt.strftime("%d/%m/%Y %H:%M")
                    except Exception:
                        return str(iso_s)

                def format_sec(s):
                    if not s or s <= 0:
                        return "0s"
                    h = s // 3600
                    m = (s % 3600) // 60
                    return f"{h}h {m}m" if h > 0 else f"{m}m"

                fill_green_soft = PatternFill(start_color="ECFDF5", end_color="ECFDF5", fill_type="solid")
                fill_amber_soft = PatternFill(start_color="FFFBEB", end_color="FFFBEB", fill_type="solid")
                fill_rose_soft = PatternFill(start_color="FFF1F2", end_color="FFF1F2", fill_type="solid")

                for row_idx, colab in enumerate(itens_filtrados, start=2):
                    st_label = "Acessou" if colab["statusAcesso"] == "COM_ACESSO" else "Não acessou"
                    el_label = colab.get("elegibilidade") or "-"
                    is_el = bool(colab.get("elegivel"))
                    premio_val = colab.get("valorPremio")
                    premio_cell = premio_val if (is_el and premio_val and premio_val > 0) else "-"

                    row_data = [
                        colab["matricula"],
                        colab["nomeCompleto"],
                        colab["perfil"],
                        colab["cargo"],
                        colab["nomeSupervisor"],
                        colab.get("cidadeColaborador") or colab.get("cidadeUf") or "-",
                        st_label,
                        colab["qtdAcessos"],
                        format_date_br(colab["primeiroAcesso"]),
                        format_date_br(colab["ultimoAcesso"]),
                        format_sec(colab["duracaoSegundos"]),
                        el_label,
                        premio_cell
                    ]

                    is_com_acesso = colab["statusAcesso"] == "COM_ACESSO"
                    row_fill = fill_green_soft if is_com_acesso else fill_amber_soft

                    for col_idx, val in enumerate(row_data, start=1):
                        cell = ws_lista.cell(row=row_idx, column=col_idx, value=val)
                        cell.font = font_regular
                        cell.border = border_thin
                        if col_idx in (1, 3, 5, 6, 7, 8, 9, 10, 11, 12, 13):
                            cell.alignment = Alignment(horizontal="center")
                        if col_idx == 7:
                            cell.fill = row_fill
                            cell.font = Font(name="Calibri", size=11, bold=True, color="047857" if is_com_acesso else "B45309")
                        if col_idx == 12 and el_label != "-":
                            cell.fill = fill_green_soft if is_el else fill_rose_soft
                            cell.font = Font(name="Calibri", size=11, bold=True, color="047857" if is_el else "BE123C")
                        if col_idx == 13 and isinstance(val, (int, float)):
                            cell.number_format = '[$R$-pt-BR] #,##0.00'
                            cell.alignment = Alignment(horizontal="right")
                            cell.font = Font(name="Calibri", size=11, bold=True, color="047857")

                for col in ws_lista.columns:
                    col_letter = get_column_letter(col[0].column)
                    max_len = max(len(str(c.value or '')) for c in col)
                    ws_lista.column_dimensions[col_letter].width = max(max_len + 3, 12)

                stream = io.BytesIO()
                wb.save(stream)
                stream.seek(0)

                filename = f"Relatorio_Acessos_{dt_ini_str}_a_{dt_fim_str}.xlsx"
                return StreamingResponse(
                    stream,
                    media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    headers={
                        "Content-Disposition": f'attachment; filename="{filename}"',
                        "Cache-Control": "no-store, no-cache, must-revalidate, max-age=0",
                        "Pragma": "no-cache",
                        "X-Content-Type-Options": "nosniff",
                    }
                )

            # 8. Retorno Padrão em JSON
            return {
                "periodo": {
                    "dataInicio": dt_ini_str,
                    "dataFim": dt_fim_str,
                    "campanhaNome": campanha_nome,
                    "idCampanha": idCampanha
                },
                "kpis": {
                    "totalTecnicosCadastrados": tot_tec_cadastrados,
                    "totalTecnicosAcessaram": tot_tec_acessaram,
                    "taxaAdesaoTecnicos": taxa_adesao_tec,
                    "totalTecnicosSemAcesso": tot_tec_sem_acesso,
                    "totalSupervisoresCadastrados": tot_sup_cadastrados,
                    "totalSupervisoresAcessaram": tot_sup_acessaram,
                    "taxaAdesaoSupervisores": taxa_adesao_sup,
                    "totalSupervisoresSemAcesso": tot_sup_sem_acesso,
                    "totalModeradoresCadastrados": tot_mod_cadastrados,
                    "totalModeradoresAcessaram": tot_mod_acessaram,
                    "taxaAdesaoModeradores": taxa_adesao_mod,
                    "totalModeradoresSemAcesso": tot_mod_sem_acesso,
                    "totalSessoesGeral": total_sessoes_geral,
                    "totalSessoesFiltrados": total_sessoes_filtrados,
                    "totalFiltrados": len(itens_filtrados)
                },
                "colaboradores": itens_filtrados
            }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Erro ao gerar relatório de acessos na gestão de usuários: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Erro interno ao gerar relatório de acessos.")


def _import_cadastros_export_helper():
    try:
        from routes import cadastros_irregulares_export_helper as mod
        return mod
    except ImportError:
        try:
            from api.routes import cadastros_irregulares_export_helper as mod
            return mod
        except ImportError:
            from backend.routes import cadastros_irregulares_export_helper as mod
            return mod


def _executar_auditoria_cadastros_com_rbac(
    cur,
    helper,
    current_user: Dict[str, Any],
    *,
    situacao: str,
    somente_irregulares: bool,
    id_supervisor: Optional[int],
    codigo_base_atp: Optional[str],
    agrupamento: str,
) -> Tuple[Dict[str, Any], str]:
    role = (current_user.get("role") or "").upper()
    if role not in ("MODERADOR", "ROLE_MODERADOR", "SUPER_ADMIN", "GERENTE", "ROLE_GERENTE", "ADMINISTRADOR", "ROLE_ADMIN", "ADMIN", "SUPERVISOR"):
        raise HTTPException(status_code=403, detail="Acesso negado. Apenas gestores e moderadores podem extrair este relatório.")

    try:
        helper.normalizar_situacao(situacao)
        helper.normalizar_agrupamento(agrupamento)
    except ValueError as ve:
        raise HTTPException(status_code=400, detail=str(ve))

    is_sup, sup_id, sup_bases = obter_contexto_supervisor(cur, current_user)
    if is_sup and sup_id is None:
        raise HTTPException(status_code=403, detail="Supervisor sem vínculo ativo para extrair relatórios.")

    if is_sup and id_supervisor is not None and id_supervisor != sup_id:
        raise HTTPException(status_code=403, detail="Sem permissão para extrair dados de outro supervisor.")

    if is_sup and codigo_base_atp and codigo_base_atp.strip().upper() not in ("__SEM_BASE__", "SEM_BASE"):
        bases_autorizadas = {b.strip().upper() for b in (sup_bases or []) if b}
        if codigo_base_atp.strip().upper() not in bases_autorizadas:
            raise HTTPException(status_code=403, detail="Sem permissão para extrair dados de Base ATP fora da sua carteira.")

    alvo_sup_id = sup_id if is_sup else id_supervisor
    partes_escopo = []
    if alvo_sup_id is not None:
        if alvo_sup_id == -1:
            partes_escopo.append("Sem Supervisor")
        else:
            cur.execute(
                "SELECT nome_completo FROM tb_supervisor WHERE id_supervisor = %s LIMIT 1;",
                (alvo_sup_id,),
            )
            row_sup = cur.fetchone()
            sup_nome = (row_sup.get("nome_completo") if row_sup else None) or current_user.get("nome") or f"ID {alvo_sup_id}"
            partes_escopo.append(f"Supervisão: {sup_nome}")
    elif is_sup:
        partes_escopo.append(f"Supervisão: {current_user.get('nome') or current_user.get('sub') or 'Restrita'}")

    if codigo_base_atp:
        base_clean = codigo_base_atp.strip().upper()
        partes_escopo.append("Sem Base ATP" if base_clean in ("__SEM_BASE__", "SEM_BASE") else f"Base: {base_clean}")

    escopo_label = " | ".join(partes_escopo) if partes_escopo else "Visão Completa"

    auditoria = helper.buscar_tecnicos_auditoria(
        cur,
        is_sup=is_sup,
        sup_id=sup_id,
        id_supervisor_filtro=None if is_sup else id_supervisor,
        codigo_base_atp=codigo_base_atp,
        situacao=situacao,
        somente_irregulares=somente_irregulares,
    )
    return auditoria, escopo_label


@router.get("/tecnicos/relatorio-cadastros-irregulares/preview")
def preview_relatorio_cadastros_irregulares(
    situacao: str = Query("ativos", description="Filtro de situação: todos, ativos, inativos, ferias, emprestados, afastado"),
    somenteIrregulares: bool = Query(True, description="True = apenas com erro/incompleto; False = todos os cadastros"),
    idSupervisor: Optional[int] = Query(None, description="Filtrar por ID de supervisor (-1 = Sem Supervisor)"),
    codigoBaseAtp: Optional[str] = Query(None, description="Filtrar por código da Base ATP (__SEM_BASE__ = Sem Base)"),
    agrupamento: str = Query("supervisor", description="Quebra de abas: supervisor ou base_atp"),
    current_user: Dict[str, Any] = Depends(get_current_user),
):
    """Retorna contagem prévia do recorte antes do download do Excel."""
    helper = _import_cadastros_export_helper()
    try:
        with get_db_cursor() as cur:
            auditoria, escopo_label = _executar_auditoria_cadastros_com_rbac(
                cur,
                helper,
                current_user,
                situacao=situacao,
                somente_irregulares=somenteIrregulares,
                id_supervisor=idSupervisor,
                codigo_base_atp=codigoBaseAtp,
                agrupamento=agrupamento,
            )
        return {
            "total": len(auditoria["registros"]),
            "totalAvaliados": auditoria["total_avaliados"],
            "comErro": auditoria["total_com_erro"],
            "completos": auditoria["total_completos"],
            "escopoLabel": escopo_label,
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Erro na prévia do relatório de cadastros: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Erro interno ao calcular prévia do relatório.")


@router.get("/tecnicos/relatorio-cadastros-irregulares/xlsx")
def exportar_relatorio_cadastros_irregulares_xlsx(
    situacao: str = Query("todos", description="Filtro de situação: todos, ativos, inativos, ferias, emprestados, afastado"),
    somenteIrregulares: bool = Query(True, description="True = apenas com erro/incompleto; False = todos os cadastros"),
    idSupervisor: Optional[int] = Query(None, description="Filtrar por ID de supervisor (-1 = Sem Supervisor)"),
    codigoBaseAtp: Optional[str] = Query(None, description="Filtrar por código da Base ATP (__SEM_BASE__ = Sem Base)"),
    agrupamento: str = Query("supervisor", description="Quebra de abas: supervisor ou base_atp"),
    current_user: Dict[str, Any] = Depends(get_current_user),
):
    """Extrai planilha Excel (.xlsx) auditada de cadastros por Supervisão ou Base ATP."""
    helper = _import_cadastros_export_helper()
    try:
        with get_db_cursor() as cur:
            auditoria, escopo_label = _executar_auditoria_cadastros_com_rbac(
                cur,
                helper,
                current_user,
                situacao=situacao,
                somente_irregulares=somenteIrregulares,
                id_supervisor=idSupervisor,
                codigo_base_atp=codigoBaseAtp,
                agrupamento=agrupamento,
            )

        logger.info(
            "EXPORT_CADASTROS user=%s role=%s situacao=%s somente_irregulares=%s agrupamento=%s sup=%s base=%s total=%s com_erro=%s",
            current_user.get("sub"),
            current_user.get("role"),
            situacao,
            somenteIrregulares,
            agrupamento,
            idSupervisor,
            codigoBaseAtp,
            len(auditoria["registros"]),
            auditoria["total_com_erro"],
        )

        stream = helper.gerar_workbook_cadastros_irregulares_xlsx(
            total_avaliados=auditoria["total_avaliados"],
            irregulares=auditoria["registros"],
            escopo_label=escopo_label,
            agrupamento=agrupamento,
            somente_irregulares=somenteIrregulares,
            total_completos=auditoria["total_completos"],
        )
        stamp = agora_brasilia().strftime("%Y%m%d_%H%M")
        prefixo = "Relatorio_Cadastros_Irregulares_Tecnicos" if somenteIrregulares else "Relatorio_Geral_Cadastros_Tecnicos"
        filename = f"{prefixo}_{stamp}.xlsx"
        return StreamingResponse(
            stream,
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={
                "Content-Disposition": f'attachment; filename="{filename}"',
                "Cache-Control": "no-store, no-cache, must-revalidate, max-age=0",
                "Pragma": "no-cache",
                "X-Content-Type-Options": "nosniff",
            },
        )
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Erro ao exportar relatório de cadastros: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Erro interno ao gerar planilha de cadastros.")

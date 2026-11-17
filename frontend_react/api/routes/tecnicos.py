import logging
from typing import Optional, List, Dict, Any, Tuple
from fastapi import APIRouter, HTTPException, Depends, Query
from pydantic import BaseModel
try:
    from core.database import get_db_cursor
    from core.security import hash_password, get_current_user, validate_password_complexity, SENHA_PADRAO_SISTEMA
except ImportError:
    try:
        from api.core.database import get_db_cursor
        from api.core.security import hash_password, get_current_user, validate_password_complexity, SENHA_PADRAO_SISTEMA
    except ImportError:
        from backend_python.core.database import get_db_cursor
        from backend_python.core.security import hash_password, get_current_user, validate_password_complexity, SENHA_PADRAO_SISTEMA

logger = logging.getLogger(__name__)
router = APIRouter(tags=["Técnicos & Equipes"])

def obter_contexto_supervisor(cur, current_user: Dict[str, Any]) -> Tuple[bool, Optional[int], List[str]]:
    """
    Retorna (is_supervisor, id_supervisor, lista_ct_codigos).
    Se perfil for MODERADOR, retorna (False, None, []).
    Para qualquer outro usuário, retorna is_supervisor = True com seu id_supervisor e bases autorizadas.
    """
    role = (current_user.get("role") or "").upper()
    if role in ("MODERADOR", "ADMIN", "ADMINISTRADOR", "SUPER_ADMIN", "ROLE_MODERADOR", "ROLE_ADMIN"):
        return False, None, []

    mat = (current_user.get("sub") or "").strip().upper()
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
    
    bases_set = set()
    if sup_id:
        # Bases explicitamente atribuídas em tb_base_atp
        cur.execute("SELECT ct_codigo FROM tb_base_atp WHERE id_supervisor = %s AND ct_codigo IS NOT NULL;", (sup_id,))
        for r in cur.fetchall():
            if r.get("ct_codigo"):
                bases_set.add(r["ct_codigo"])

        # Bases dos técnicos sob sua supervisão (direta ou empréstimo)
        cur.execute("""
            SELECT DISTINCT codigo_base_atp 
            FROM tb_tecnico 
            WHERE (id_supervisor = %s OR id_supervisor_emprestimo = %s) AND codigo_base_atp IS NOT NULL;
        """, (sup_id, sup_id))
        for r in cur.fetchall():
            if r.get("codigo_base_atp"):
                bases_set.add(r["codigo_base_atp"])

    # Base própria do técnico/líder logado (se for supervisor)
    if sup_id and mat:
        cur.execute("SELECT codigo_base_atp FROM tb_tecnico WHERE UPPER(matricula) = %s AND codigo_base_atp IS NOT NULL;", (mat,))
        row_t = cur.fetchone()
        if row_t and row_t.get("codigo_base_atp"):
            bases_set.add(row_t["codigo_base_atp"])

    return True, sup_id, sorted(list(bases_set))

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
                   COALESCE((SELECT ARRAY_AGG(tb.ct_codigo) FROM tb_tecnico_base tb WHERE tb.id_tecnico = t.id_tecnico), '{}') AS ct_bases
            FROM tb_tecnico t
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
            conditions.append("t.id_supervisor = %s")
            params.append(idSupervisor)

        if codigoBaseAtp:
            conditions.append("(t.codigo_base_atp = %s OR t.codigo_base_atp_emprestimo = %s)")
            params.extend([codigoBaseAtp, codigoBaseAtp])
            
        if apenasValidados:
            conditions.append("""(
                (t.status_colaborador IN ('Ativo', 'Emprestado') AND t.ativo = true)
                AND NOT EXISTS (SELECT 1 FROM tb_supervisor s_check WHERE UPPER(TRIM(s_check.matricula)) = UPPER(TRIM(t.matricula)))
                AND (t.role IS NULL OR t.role NOT IN ('SUPERVISOR', 'ADMINISTRADOR', 'ADMIN', 'MODERADOR', 'ROLE_SUPERVISOR', 'ROLE_ADMIN', 'ROLE_MODERADOR'))
                AND (t.cargo IS NULL OR (
                    UPPER(t.cargo) NOT LIKE '%%SUPERVISOR%%' 
                    AND UPPER(t.cargo) NOT LIKE '%%COORDENADOR%%' 
                    AND UPPER(t.cargo) NOT LIKE '%%GERENTE%%' 
                    AND UPPER(t.cargo) NOT LIKE '%%LIDER%%'
                ))
                AND UPPER(t.matricula) NOT IN ('ADMIN', '72916-SUP', 'JOSE.EDUARDO', 'LEONARDO.SUP', 'SANTANNA-SUP')
            )""")
        
        if conditions:
            sql += " WHERE " + " AND ".join(conditions)
        
        sql += " ORDER BY t.nome_completo ASC;"
        cur.execute(sql, tuple(params))
        rows = cur.fetchall()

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
                "cpf": r.get("cpf"),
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
                "ctBases": r.get("ct_bases") or []
            }
            for r in rows
        ]

@router.post("/tecnicos")
def create_tecnico(request: TecnicoCreateRequest, current_user: Dict[str, Any] = Depends(get_current_user)):
    try:
        mat = (request.matricula or "").strip()
        if not mat:
            raise HTTPException(status_code=400, detail="A matrícula do colaborador é obrigatória.")
        
        with get_db_cursor(commit=True) as cur:
            is_sup, sup_id, sup_bases = obter_contexto_supervisor(cur, current_user)
            user_role = current_user.get("role", "").upper()
            
            # 1. Regra de Negócio: Supervisores e perfis não-moderadores só podem cadastrar perfil 'PADRAO' (técnico)
            role_to_set = "PADRAO" if (user_role != "MODERADOR" or is_sup) else (request.role or "PADRAO")
            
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
                # Supervisor não pode definir senha: sem exceção, recebe a senha padrão do sistema
                raw_senha = SENHA_PADRAO_SISTEMA
            else:
                id_sup = request.idSupervisor
                if not id_sup and current_user.get("id_supervisor"):
                    id_sup = current_user.get("id_supervisor")
                    
                if request.senha and request.senha.strip():
                    raw_senha = request.senha.strip()
                    if SENHA_PADRAO_SISTEMA and raw_senha.lower() == SENHA_PADRAO_SISTEMA.lower():
                        raw_senha = SENHA_PADRAO_SISTEMA
                    else:
                        validate_password_complexity(raw_senha)
                else:
                    raw_senha = SENHA_PADRAO_SISTEMA
                    
            senha_hash = hash_password(raw_senha)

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
            cur.execute("""
                INSERT INTO tb_usuario (matricula, senha_hash, nome_completo, primeiro_nome, sobrenome, email, perfil_acesso, nivel_organizacional, ativo, is_primeiro_acesso)
                VALUES (%s, %s, %s, %s, %s, %s, %s::enum_perfil_acesso, %s::enum_nivel_organizacional, %s, true)
                ON CONFLICT (matricula) DO UPDATE SET
                    senha_hash = EXCLUDED.senha_hash,
                    perfil_acesso = EXCLUDED.perfil_acesso,
                    ativo = EXCLUDED.ativo
                RETURNING id_usuario;
            """, (
                mat, senha_hash, nome_completo, primeiro_nome, sobrenome, request.email,
                role_to_set, "SUPERVISOR" if "SUPERVISOR" in (request.cargo or "").upper() else "TECNICO", ativo_val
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
                detail=f"Já existe um registro conflitante para a matrícula informada."
            )
        logger.exception("Erro ao cadastrar colaborador")
        raise HTTPException(status_code=500, detail="Erro interno ao cadastrar colaborador.")

@router.put("/tecnicos/{id_tecnico}")
def update_tecnico(id_tecnico: int, request: TecnicoUpdateRequest, current_user: Dict[str, Any] = Depends(get_current_user)):
    user_role = current_user.get("role", "").upper()
    
    with get_db_cursor(commit=True) as cur:
        is_sup, sup_id, sup_bases = obter_contexto_supervisor(cur, current_user)
        
        if is_sup:
            # Validação estrita de titularidade: o técnico pertence à supervisão deste supervisor?
            cur.execute("""
                SELECT id_tecnico, id_supervisor, codigo_base_atp, id_supervisor_emprestimo, codigo_base_atp_emprestimo
                FROM tb_tecnico
                WHERE id_tecnico = %s AND (
                    id_supervisor = %s
                    OR id_supervisor_emprestimo = %s
                );
            """, (id_tecnico, sup_id, sup_id))
            tec_autorizado = cur.fetchone()
            if not tec_autorizado:
                raise HTTPException(
                    status_code=403,
                    detail="Acesso não autorizado: Este colaborador não pertence à sua supervisão."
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
            cur.execute("SELECT primeiro_nome, sobrenome FROM tb_tecnico WHERE id_tecnico = %s;", (id_tecnico,))
            curr = cur.fetchone()
            p_nome = request.primeiroNome.strip() if request.primeiroNome is not None else (curr["primeiro_nome"] or "")
            s_nome = request.sobrenome.strip() if request.sobrenome is not None else (curr["sobrenome"] or "")
            updates.append("nome_completo = %s")
            params.append(f"{p_nome} {s_nome}".strip())

        if request.matricula is not None:
            updates.append("matricula = %s")
            params.append(request.matricula.strip())
        if request.cargo is not None:
            updates.append("cargo = %s")
            params.append(request.cargo)
            
        # Apenas Moderadores podem transferir titularidade de supervisor de origem
        if not is_sup and request.idSupervisor is not None:
            updates.append("id_supervisor = %s")
            params.append(request.idSupervisor)
            
        if request.role is not None:
            if user_role != "MODERADOR" and request.role != "PADRAO":
                raise HTTPException(status_code=403, detail="Supervisores só podem gerenciar usuários com perfil técnico.")
            updates.append("role = %s")
            params.append(request.role)
            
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

        # Apenas Moderadores podem alterar permanentemente a Base ATP de origem (empréstimos usam o bloco de empréstimo)
        if not is_sup and request.codigoBaseAtp is not None:
            updates.append("codigo_base_atp = %s")
            params.append(request.codigoBaseAtp.strip() if request.codigoBaseAtp else None)

        if request.email is not None:
            updates.append("email = %s")
            params.append(request.email.strip() if request.email else None)

        if getattr(request, 'celularCorporativo', None) is not None:
            updates.append("celular_corporativo = %s")
            params.append(request.celularCorporativo.strip() if request.celularCorporativo else None)

        # Proteção permanente da conta do moderador Márcio (72916)
        cur.execute("SELECT matricula FROM tb_tecnico WHERE id_tecnico = %s;", (id_tecnico,))
        tec_rec = cur.fetchone()
        if tec_rec and str(tec_rec.get("matricula", "")).strip() == "72916":
            if request.statusColaborador in ("Inativo", "Afastado") or (request.ativo is False):
                raise HTTPException(
                    status_code=403,
                    detail="Operação não permitida: A conta do moderador (72916) é protegida e não pode ser inativada."
                )

        if updates:
            sql = " ".join(["UPDATE tb_tecnico SET", ", ".join(updates), "WHERE id_tecnico = %s;"])
            params.append(id_tecnico)
            cur.execute(sql, tuple(params))

        # Preserva e sincroniza a base principal de lotação em tb_colaborador_base
        base_principal = None
        if not is_sup and request.codigoBaseAtp is not None:
            base_principal = request.codigoBaseAtp.strip() if request.codigoBaseAtp else None
        else:
            cur.execute("SELECT codigo_base_atp FROM tb_tecnico WHERE id_tecnico = %s;", (id_tecnico,))
            b_row = cur.fetchone()
            if b_row and b_row.get("codigo_base_atp"):
                base_principal = b_row["codigo_base_atp"]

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

@router.delete("/tecnicos/{id_tecnico}")
def delete_tecnico(id_tecnico: int, current_user: Dict[str, Any] = Depends(get_current_user)):
    user_role = current_user.get("role", "").upper()
    if user_role != "MODERADOR":
        raise HTTPException(
            status_code=403,
            detail="Operação não permitida: Apenas moderadores podem excluir colaboradores. Para inativar, altere o status para 'Inativo'."
        )
    with get_db_cursor(commit=True) as cur:
        # Proteção permanente da conta do moderador Márcio (72916)
        cur.execute("SELECT matricula FROM tb_tecnico WHERE id_tecnico = %s;", (id_tecnico,))
        t_row = cur.fetchone()
        if t_row and str(t_row.get("matricula", "")).strip() == "72916":
            raise HTTPException(
                status_code=403,
                detail="Operação não permitida: A conta do moderador (72916) é permanentemente protegida contra exclusão."
            )
        matricula = str(t_row.get("matricula", "")).strip() if t_row else None

        # Impede exclusão se houver chamados vinculados ao técnico
        cur.execute("SELECT COUNT(*) AS total FROM tb_chamado WHERE id_tecnico = %s;", (id_tecnico,))
        ch_row = cur.fetchone()
        if ch_row and ch_row.get("total", 0) > 0:
            raise HTTPException(
                status_code=400,
                detail="Operação não permitida: Este técnico possui chamados vinculados no histórico. Altere o status para 'Inativo' em vez de excluir."
            )

        # Remove dependências filhas antes de excluir o colaborador
        cur.execute("DELETE FROM tb_apuracao_mensal WHERE id_tecnico = %s;", (id_tecnico,))
        cur.execute("DELETE FROM tb_colaborador_base WHERE id_colaborador = %s;", (id_tecnico,))
        cur.execute("DELETE FROM tb_tecnico_base WHERE id_tecnico = %s;", (id_tecnico,))
        cur.execute("DELETE FROM tb_tecnico WHERE id_tecnico = %s;", (id_tecnico,))

        # Limpa usuário associado se não houver outro colaborador vinculado à mesma matrícula
        if matricula:
            cur.execute("""
                DELETE FROM tb_usuario 
                WHERE UPPER(TRIM(matricula)) = UPPER(TRIM(%s)) 
                  AND NOT EXISTS (SELECT 1 FROM tb_colaborador WHERE UPPER(TRIM(matricula)) = UPPER(TRIM(%s)));
            """, (matricula, matricula))

        return {"message": "Técnico removido com sucesso."}

@router.put("/tecnicos/{id_tecnico}/reset-senha")
def reset_senha(id_tecnico: int, request: Optional[ResetSenhaRequest] = None, current_user: Dict[str, Any] = Depends(get_current_user)):
    user_role = current_user.get("role", "").upper()
    if user_role != "MODERADOR":
        raise HTTPException(
            status_code=403,
            detail="Operação não permitida: Supervisores não possuem permissão para redefinir senhas de colaboradores."
        )
    with get_db_cursor(commit=True) as cur:
        cur.execute("SELECT matricula FROM tb_tecnico WHERE id_tecnico = %s;", (id_tecnico,))
        t = cur.fetchone()
        if not t:
            raise HTTPException(status_code=404, detail="Técnico não encontrado.")
        
        if request and request.novaSenha and request.novaSenha.strip():
            nova_senha = request.novaSenha.strip()
            if SENHA_PADRAO_SISTEMA and nova_senha.lower() == SENHA_PADRAO_SISTEMA.lower():
                nova_senha = SENHA_PADRAO_SISTEMA
            else:
                validate_password_complexity(nova_senha)
            senha_hash = hash_password(nova_senha)
            msg = "Senha redefinida com sucesso."
        else:
            senha_hash = hash_password(SENHA_PADRAO_SISTEMA)
            msg = "Senha resetada para a senha padrão de primeiro acesso com sucesso."

        cur.execute("UPDATE tb_tecnico SET senha = %s, is_primeiro_acesso = true WHERE id_tecnico = %s;", (senha_hash, id_tecnico))
        
        # Sincronização automática com tb_usuario e tb_supervisor
        cur.execute("UPDATE tb_usuario SET senha_hash = %s, is_primeiro_acesso = true WHERE UPPER(matricula) = %s;", (senha_hash, t["matricula"].upper()))
        cur.execute("UPDATE tb_supervisor SET senha = %s, is_primeiro_acesso = true WHERE UPPER(matricula) = %s;", (senha_hash, t["matricula"].upper()))
        
        return {"message": msg}

@router.get("/supervisores")
def list_supervisores():
    with get_db_cursor() as cur:
        cur.execute("""
            SELECT id_supervisor, matricula, nome_completo, email, celular_corporativo, ativo, role, cpf, id_coordenador
            FROM tb_supervisor
            WHERE ativo = true AND UPPER(COALESCE(role, '')) NOT IN ('MODERADOR', 'ROLE_MODERADOR')
            ORDER BY nome_completo ASC;
        """)
        rows = cur.fetchall()
        return [
            {
                "idSupervisor": r["id_supervisor"],
                "matricula": r["matricula"],
                "nomeCompleto": r["nome_completo"],
                "email": r.get("email"),
                "celularCorporativo": r.get("celular_corporativo"),
                "cpf": r.get("cpf"),
                "idCoordenador": r.get("id_coordenador"),
                "ativo": r.get("ativo", True),
                "role": r.get("role", "SUPERVISOR")
            }
            for r in rows
        ]

@router.get("/bases")
def list_bases(idSupervisor: Optional[int] = Query(None), current_user: Dict[str, Any] = Depends(get_current_user)):
    with get_db_cursor() as cur:
        is_sup, sup_id, sup_bases = obter_contexto_supervisor(cur, current_user)
        sql = """
            SELECT b.id_base, b.ct_codigo, b.nome_atp, b.cidade, b.uf, b.id_supervisor, b.atp_resumidas
            FROM tb_base_atp b
        """
        params = []
        if is_sup:
            if sup_id or sup_bases:
                sql += " WHERE (b.id_supervisor = %s OR b.ct_codigo = ANY(%s))"
                params.extend([sup_id, sup_bases])
            else:
                sql += " WHERE 1=0"
        elif idSupervisor:
            sql += """
                WHERE (b.id_supervisor = %s 
                   OR b.ct_codigo IN (
                       SELECT DISTINCT codigo_base_atp 
                       FROM tb_tecnico 
                       WHERE (id_supervisor = %s OR id_supervisor_emprestimo = %s) 
                         AND codigo_base_atp IS NOT NULL
                   ))
            """
            params.extend([idSupervisor, idSupervisor, idSupervisor])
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
                "atpResumidas": r.get("atp_resumidas")
            }
            for r in rows
        ]

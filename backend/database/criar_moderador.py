"""
Cria o primeiro usuário MODERADOR de um banco novo (nenhuma matrícula é privilegiada por código).

Uso (a senha vem por variável de ambiente, nunca por argumento, para não ficar no histórico do shell):
    MODERADOR_SENHA='...' python -m backend.database.criar_moderador --matricula 12345 --nome "Fulano de Tal"

Se a matrícula já existir, o comando recusa e não altera nada. Para promover uma conta existente use a tela de
cadastro, com outro moderador. No cluster, rode uma vez com `kubectl exec` ou como Job, com a senha no Secret.
"""

import argparse
import os
import sys

try:
    from backend.core.database import get_db_cursor
    from backend.core.security import hash_password, validate_password_complexity
except ImportError:  # execução fora do pacote
    from core.database import get_db_cursor
    from core.security import hash_password, validate_password_complexity


class ModeradorJaExiste(Exception):
    pass


def criar_moderador(matricula: str, nome: str, senha: str) -> int:
    matricula = (matricula or "").strip()
    nome = (nome or "").strip()
    if not matricula or not nome:
        raise ValueError("Informe matrícula e nome.")
    validate_password_complexity(senha)
    with get_db_cursor(commit=True) as cur:
        cur.execute("SELECT 1 FROM tb_usuario WHERE UPPER(matricula) = %s", (matricula.upper(),))
        if cur.fetchone():
            raise ModeradorJaExiste(f"A matrícula {matricula} já existe; nada foi alterado.")
        cur.execute(
            """INSERT INTO tb_usuario (matricula, senha_hash, nome_completo, perfil_acesso, nivel_organizacional, ativo, is_primeiro_acesso)
               VALUES (%s, %s, %s, 'MODERADOR'::enum_perfil_acesso, 'TI'::enum_nivel_organizacional, true, true)
               RETURNING id_usuario""",
            (matricula, hash_password(senha), nome),
        )
        return cur.fetchone()["id_usuario"]


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Cria o primeiro usuário MODERADOR.")
    parser.add_argument("--matricula", required=True)
    parser.add_argument("--nome", required=True)
    args = parser.parse_args(argv)
    senha = os.getenv("MODERADOR_SENHA", "")
    if not senha:
        print("Defina a senha na variável de ambiente MODERADOR_SENHA.", file=sys.stderr)
        return 2
    try:
        criar_moderador(args.matricula, args.nome, senha)
    except ModeradorJaExiste as exc:
        print(str(exc), file=sys.stderr)
        return 1
    except Exception as exc:  # senha fraca, banco indisponível etc.
        detalhe = getattr(exc, "detail", None) or str(exc)
        print(f"Falha ao criar o moderador: {detalhe}", file=sys.stderr)
        return 1
    print(f"Moderador {args.matricula} criado. A senha deverá ser trocada no primeiro acesso.")
    return 0


if __name__ == "__main__":
    sys.exit(main())

"""
Serviço principal de ETL (Extract, Transform, Load) de Alta Performance.
Conecta o extrator Databricks ao carregador PostgreSQL com streaming PyArrow/Polars,
projeção estrita de colunas, exclusão seletiva e rastreamento dinâmico de progresso.
"""

import gc
import logging
import time
from typing import Optional
import polars as pl
from src.connectors.databricks_client import DatabricksClient
from src.connectors.postgres_client import PostgreSQLClient

logger = logging.getLogger(__name__)

# Tracker de Estado Global em Tempo Real para Acompanhamento do Frontend
sync_status_tracker = {
    "status": "idle",  # "idle" | "processing" | "success" | "failed"
    "progress": 0,
    "step": "Pronto para iniciar",
    "current_table": None,
    "tables": {
        "chamados": {"status": "pending", "rows": 0, "seconds": 0},
        "reincidentes": {"status": "pending", "rows": 0, "seconds": 0},
        "pecas": {"status": "pending", "rows": 0, "seconds": 0}
    },
    "estimated_seconds_remaining": 0,
    "elapsed_seconds": 0,
    "total_rows": 0,
    "error": None,
    "periodo": {"data_inicio": None, "data_fim": None},
    "start_timestamp": None
}


class ETLService:
    def __init__(self) -> None:
        self.databricks = DatabricksClient()
        self.postgres = PostgreSQLClient()

    def update_progress(self, progress: int, step: str, current_table: str = None) -> None:
        """
        Atualiza o progresso % e recalcula dinamicamente o tempo restante estimado com base no tempo decorrido real.
        """
        global sync_status_tracker
        start_ts = sync_status_tracker.get("start_timestamp")
        
        elapsed = round(time.time() - start_ts, 1) if start_ts else 0
        remaining = 0
        
        if progress > 0 and progress < 100 and elapsed > 0:
            estimated_total = (elapsed / progress) * 100
            remaining = max(1, int(round(estimated_total - elapsed)))
        elif progress >= 100:
            remaining = 0

        sync_status_tracker.update({
            "progress": progress,
            "step": step,
            "current_table": current_table,
            "elapsed_seconds": elapsed,
            "estimated_seconds_remaining": remaining
        })
        try:
            self.postgres.save_sync_status(sync_status_tracker)
        except Exception:
            pass
        logger.info(f"Progresso ETL: {progress}% - {step} (Decorrido: {elapsed}s, Restante: ~{remaining}s)")

    def run_pipeline(
        self, 
        query: str, 
        target_table: str, 
        conflict_column: str = None
    ) -> dict:
        """
        Executa a extração em lote e ingestão no PostgreSQL via streaming.
        """
        start_time = time.time()
        logger.info(f"Iniciando pipeline ETL para a tabela de destino '{target_table}'...")

        total_rows = 0
        total_batches = 0
        cleared_pecas_chamados: set = set()

        try:
            for arrow_batch in self.databricks.fetch_arrow_batches(query):
                total_batches += 1
                df = pl.from_arrow(arrow_batch)

                # Espelho 1:1 em pecas: limpa resíduos antigos de ft alterado na 1ª aparição do chamado neste pipeline
                if (
                    target_table == "pecas"
                    and not df.is_empty()
                    and "chamado" in df.columns
                    and hasattr(self.postgres, "delete_pecas_by_chamados")
                ):
                    batch_chamados = {
                        str(c).strip()
                        for c in df["chamado"].drop_nulls().to_list()
                        if str(c).strip()
                    }
                    to_clear = sorted(batch_chamados - cleared_pecas_chamados)
                    if to_clear:
                        self.postgres.delete_pecas_by_chamados(to_clear)
                        cleared_pecas_chamados.update(to_clear)

                rows_inserted = self.postgres.write_polars_df(
                    df=df,
                    table_name=target_table,
                    conflict_column=conflict_column
                )
                total_rows += rows_inserted

                # Libera buffers Arrow/Polars imediatamente para conter pico de RAM (512MB Render)
                del arrow_batch
                del df
                gc.collect()

                # Mantém updated_at ativo em tb_sync_status durante cargas multi-lote
                if sync_status_tracker.get("status") == "processing":
                    self.update_progress(
                        sync_status_tracker.get("progress", 15),
                        f"Processando {target_table} (lote {total_batches}: {total_rows:,} registros)...",
                        sync_status_tracker.get("current_table") or target_table
                    )

            elapsed_time = round(time.time() - start_time, 2)
            summary = {
                "status": "SUCCESS",
                "target_table": target_table,
                "total_rows": total_rows,
                "total_batches": total_batches,
                "elapsed_seconds": elapsed_time
            }
            logger.info(f"Pipeline ETL concluído com sucesso: {summary}")
            return summary

        except Exception as e:
            elapsed_time = round(time.time() - start_time, 2)
            logger.error(f"Erro durante a execução do pipeline ETL ({target_table}): {e}", exc_info=True)
            return {
                "status": "FAILED",
                "target_table": target_table,
                "error": str(e),
                "elapsed_seconds": elapsed_time
            }


    MAPA_CT_PROPRIO_DF_GO = {
        "7004721": ("7004722", "POSITIVO DF"),
        "8788600": ("8788601", "POSITIVO GO"),
    }
    TECNICOS_VOLANTES_PROPRIOS_DF_GO = (
        "ALEXANDRE DO NASCIMENTO FOGACA",
    )
    BASE_DL_TIPOS = (
        "ATENDIMENTO ON SITE",
        "SUPORTE TÉCNICO HW",
        "TROCA APROVADA - ATP",
        "PEDIDO FORA DA COMPOSIÇÃO",
    )
    BASE_DL_STATUS_VALIDOS = (
        "FINALIZADA COM CONSERTO",
        "PENDÊNCIA DE RETIRADA NA ASSISTÊNCIA TÉCNICA",
        "PENDENTE DE ACEITE TSE",
        "PENDÊNCIA DE CONCLUSÃO DO CONSERTO",
        "FINALIZADA SEM TROCA DE PEÇA",
        "CHAMADOS EM ABERTO",
        "PENDENTE DE AVALIAÇÃO TSE",
        "REJEITE DE RECEBIMENTO TSE",
    )

    @staticmethod
    def _sql_norm_nome(col_expr: str) -> str:
        """Expressão SQL para normalizar nomes (maiúsculas, trim e remoção de acentos)."""
        return f"TRANSLATE(UPPER(TRIM(COALESCE({col_expr}, ''))), 'ÁÀÂÃÄÉÈÊËÍÌÎÏÓÒÔÕÖÚÙÛÜÇÑÝ', 'AAAAAEEEEIIIIOOOOOUUUUCNY')"

    @classmethod
    def _sql_condicao_tecnico_proprio(cls, col_tecnico: str) -> str:
        """Retorna condição SQL que identifica técnicos próprios Positivo (ativos, inativos ou volantes DF/GO)."""
        norm_src = cls._sql_norm_nome(col_tecnico)
        norm_col_nome = cls._sql_norm_nome("col.nome_completo")
        norm_col_db = cls._sql_norm_nome("col.nome_databricks")
        volantes_sql = ", ".join(f"'{nome}'" for nome in cls.TECNICOS_VOLANTES_PROPRIOS_DF_GO)
        return (
            f"({norm_src} != '' AND ({norm_src} IN ({volantes_sql}) OR EXISTS ("
            f"SELECT 1 FROM tb_colaborador col "
            f"WHERE COALESCE(col.tipo_contrato, 'proprio') IN ('proprio', 'temporario') "
            f"AND ({norm_col_nome} = {norm_src} OR (col.nome_databricks IS NOT NULL AND {norm_col_db} = {norm_src}))"
            f")))"
        )

    @classmethod
    def _sql_cte_colab_lookup(cls) -> str:
        """Materializa uma única vez os lookups normalizados de tb_colaborador (evita Seq Scan N^2 por linha)."""
        norm_nome = cls._sql_norm_nome("nome_completo")
        norm_db = cls._sql_norm_nome("nome_databricks")
        return f"""
            colab_norm AS MATERIALIZED (
                SELECT
                    id_colaborador,
                    nome_completo,
                    {norm_nome} AS norm_nome,
                    CASE WHEN nome_databricks IS NOT NULL AND TRIM(nome_databricks) != '' THEN {norm_db} ELSE '' END AS norm_db,
                    CASE WHEN COALESCE(status_colaborador, 'Ativo') IN ('Ativo', 'Emprestado', 'Férias') THEN 0 ELSE 1 END AS status_prio,
                    (COALESCE(tipo_contrato, 'proprio') IN ('proprio', 'temporario')) AS is_proprio
                FROM tb_colaborador
            ),
            colab_proprio AS MATERIALIZED (
                SELECT norm_nome AS norm_key FROM colab_norm WHERE is_proprio AND norm_nome != ''
                UNION
                SELECT norm_db AS norm_key FROM colab_norm WHERE is_proprio AND norm_db != ''
            ),
            colab_lookup AS MATERIALIZED (
                SELECT DISTINCT ON (cand.norm_key)
                    cand.norm_key,
                    cand.id_colaborador AS id_tecnico,
                    cand.nome_completo,
                    (cp.norm_key IS NOT NULL) AS is_proprio_any
                FROM (
                    SELECT norm_nome AS norm_key, 0 AS match_prio, status_prio, id_colaborador, nome_completo
                    FROM colab_norm
                    WHERE norm_nome != ''
                    UNION ALL
                    SELECT c1.norm_db AS norm_key, 1 AS match_prio, c1.status_prio, c1.id_colaborador, c1.nome_completo
                    FROM colab_norm c1
                    WHERE c1.norm_db != ''
                      AND NOT EXISTS (
                          SELECT 1 FROM colab_norm c2
                          WHERE c2.id_colaborador != c1.id_colaborador
                            AND c2.norm_nome = c1.norm_db
                      )
                ) cand
                LEFT JOIN colab_proprio cp ON cp.norm_key = cand.norm_key
                ORDER BY cand.norm_key, cand.match_prio ASC, cand.status_prio ASC, cand.id_colaborador ASC
            )
        """

    @classmethod
    def _sql_condicao_tecnico_proprio_lookup(cls, norm_src: str, alias_lookup: str = "t") -> str:
        """Condição equivalente a _sql_condicao_tecnico_proprio usando is_proprio_any já materializado em colab_lookup."""
        volantes_sql = ", ".join(f"'{nome}'" for nome in cls.TECNICOS_VOLANTES_PROPRIOS_DF_GO)
        return f"({norm_src} != '' AND ({norm_src} IN ({volantes_sql}) OR COALESCE({alias_lookup}.is_proprio_any, FALSE)))"

    @classmethod
    def _sql_resolver_ct_proprio(
        cls,
        col_ct: str,
        col_tecnico: str,
        col_data: str,
        col_uf: Optional[str] = None,
        cond_tec_override: Optional[str] = None,
    ) -> str:
        """Separa os CTs SAP mistos de DF (7004721->7004722), GO (8788600->8788601) e AP (89009820->89000651)."""
        cond_tec = cond_tec_override if cond_tec_override is not None else cls._sql_condicao_tecnico_proprio(col_tecnico)
        branches = " ".join(
            f"WHEN TRIM(COALESCE({col_ct}, '')) = '{ct_orig}' AND COALESCE({col_data}, '2026-11-01'::timestamp) >= '2026-11-01'::timestamp AND {cond_tec} THEN '{ct_dest}'"
            for ct_orig, (ct_dest, _) in cls.MAPA_CT_PROPRIO_DF_GO.items()
        )
        if col_uf:
            branches += (
                f" WHEN TRIM(COALESCE({col_ct}, '')) = '89009820'"
                f" AND UPPER(TRIM(COALESCE({col_uf}, ''))) = 'AP'"
                f" AND {cond_tec} THEN '89000651'"
            )
        return f"CASE {branches} ELSE {col_ct} END"

    @classmethod
    def _sql_resolver_nome_atp_proprio(
        cls,
        col_ct: str,
        col_tecnico: str,
        col_nome_orig: str,
        col_data: str,
        col_uf: Optional[str] = None,
        cond_tec_override: Optional[str] = None,
    ) -> str:
        """Normaliza o nome da ATP quando um chamado DF/GO/AP pertence à operação própria Positivo."""
        cond_tec = cond_tec_override if cond_tec_override is not None else cls._sql_condicao_tecnico_proprio(col_tecnico)
        branches = " ".join(
            f"WHEN TRIM(COALESCE({col_ct}, '')) = '{ct_orig}' AND COALESCE({col_data}, '2026-11-01'::timestamp) >= '2026-11-01'::timestamp AND {cond_tec} THEN '{nome_dest}'"
            for ct_orig, (_, nome_dest) in cls.MAPA_CT_PROPRIO_DF_GO.items()
        )
        if col_uf:
            branches += (
                f" WHEN TRIM(COALESCE({col_ct}, '')) = '89009820'"
                f" AND UPPER(TRIM(COALESCE({col_uf}, ''))) = 'AP'"
                f" AND {cond_tec} THEN 'POSITIVO AP'"
            )
        return f"CASE {branches} ELSE {col_nome_orig} END"

    def _garantir_coluna_classifica_chamado(self) -> None:
        """Garante a existência das colunas classifica_chamado e detentor_* sem adquirir lock DDL quando já existem."""
        with self.postgres._get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute("""
                    SELECT COUNT(*)
                    FROM information_schema.columns
                    WHERE table_schema = 'public'
                      AND (
                          (table_name = 'chamados' AND column_name IN ('classifica_chamado', 'detentor_cidade', 'detentor_uf', 'detentor_bairro'))
                          OR (table_name = 'tb_chamado' AND column_name IN ('detentor_cidade', 'detentor_uf', 'detentor_bairro'))
                      );
                """)
                row = cur.fetchone()
                if row and int(row[0] or 0) >= 7:
                    conn.rollback()
                    return
                cur.execute("""
                    ALTER TABLE public.chamados
                        ADD COLUMN IF NOT EXISTS classifica_chamado TEXT,
                        ADD COLUMN IF NOT EXISTS detentor_cidade TEXT,
                        ADD COLUMN IF NOT EXISTS detentor_uf TEXT,
                        ADD COLUMN IF NOT EXISTS detentor_bairro TEXT;
                    ALTER TABLE public.tb_chamado
                        ADD COLUMN IF NOT EXISTS detentor_cidade VARCHAR(255),
                        ADD COLUMN IF NOT EXISTS detentor_uf VARCHAR(20),
                        ADD COLUMN IF NOT EXISTS detentor_bairro VARCHAR(255);
                """)
            conn.commit()

    def _validar_databricks_antes_delete(self) -> None:
        """Valida autenticação e conectividade no Databricks antes de executar DELETE no PostgreSQL."""
        list(self.databricks.fetch_arrow_batches("SELECT 1 AS ok", batch_size=1))

    def normalizar_cts_reincidentes(self) -> int:
        """Aplica a separação Próprio vs Terceiro (DF/GO/AP) em reincidentes a partir de Nov/2026."""
        ct_ant_expr = self._sql_resolver_ct_proprio("ct_anterior", "tecnico_nome_anterior", "COALESCE(encerramento_rrc, ft_rrc)", "cliente_uf_rrc")
        ct_rrc_expr = self._sql_resolver_ct_proprio("ct_rrc", "tecnico_nome_rrc", "COALESCE(encerramento_rrc, ft_rrc)", "cliente_uf_rrc")
        cond_ant = self._sql_condicao_tecnico_proprio("tecnico_nome_anterior")
        cond_rrc = self._sql_condicao_tecnico_proprio("tecnico_nome_rrc")
        sql_norm = f"""
            UPDATE public.reincidentes
            SET ct_anterior = {ct_ant_expr},
                ct_rrc = {ct_rrc_expr}
            WHERE COALESCE(encerramento_rrc, ft_rrc) >= '2026-11-01'::timestamp
              AND (
                  (TRIM(COALESCE(ct_anterior, '')) IN ('7004721', '8788600', '89009820') AND {cond_ant})
                  OR (TRIM(COALESCE(ct_rrc, '')) IN ('7004721', '8788600', '89009820') AND {cond_rrc})
              );
        """
        with self.postgres._get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(sql_norm)
                updated = cur.rowcount
            conn.commit()
        if updated:
            logger.info(f"Reincidentes DF/GO normalizados (Próprio vs Terceiro): {updated} registros atualizados.")
        return updated

    @classmethod
    def _sql_join_lateral_colaborador(cls, col_tecnico: str = "c.tecnico_nome") -> str:
        """Resolve o colaborador canônico em tb_colaborador usando normalização de acentos e proteção anti-colisão."""
        norm_src = cls._sql_norm_nome(col_tecnico)
        norm_t_nome = cls._sql_norm_nome("t.nome_completo")
        norm_t_db = cls._sql_norm_nome("t.nome_databricks")
        norm_t2_nome = cls._sql_norm_nome("t2.nome_completo")
        return f"""
            LEFT JOIN LATERAL (
                SELECT t.id_colaborador AS id_tecnico, t.nome_completo
                FROM tb_colaborador t
                WHERE (
                    {norm_t_nome} = {norm_src}
                    OR (
                        t.nome_databricks IS NOT NULL
                        AND TRIM(t.nome_databricks) != ''
                        AND {norm_t_db} = {norm_src}
                        AND NOT EXISTS (
                            SELECT 1 FROM tb_colaborador t2
                            WHERE t2.id_colaborador != t.id_colaborador
                              AND {norm_t2_nome} = {norm_t_db}
                        )
                    )
                )
                ORDER BY
                    CASE
                        WHEN {norm_t_nome} = {norm_src} THEN 0
                        ELSE 1
                    END,
                    CASE WHEN COALESCE(t.status_colaborador, 'Ativo') IN ('Ativo', 'Emprestado', 'Férias') THEN 0 ELSE 1 END,
                    t.id_colaborador ASC
                LIMIT 1
            ) t ON TRUE
        """

    @staticmethod
    def _reinc_business_rules(prefix: str = "r.") -> str:
        """Regras Databricks de reincidência equiparadas à planilha do Rone (sem bloqueio de ocorrencia_chamado)."""
        p = prefix
        return f"""
        AND {p}segmento_rrc IN ('PI-GOVERNO', 'PI-CORPORA')
        AND {p}prioritario IN ('PROJETO', 'LOCAÇÃO', 'TABELA', 'PLATAFORMA', 'LOCAÃ‡ÃƒO')
        AND UPPER(COALESCE({p}encdesc_rrc, '')) = 'ENCERRAMENTO'
        AND UPPER(COALESCE({p}encdesc_anterio, '')) = 'ENCERRAMENTO'
        AND NOT (
            UPPER(COALESCE({p}projeto_rrc, '')) IN ('H3-02956', 'H3-03509')
            OR UPPER(COALESCE({p}projeto_anterior, '')) IN ('H3-02956', 'H3-03509')
        )
        AND {p}meses_rrc IN (1, 2, 3)
        AND {p}tecnico_nome_anterior IS NOT NULL
        AND TRIM({p}tecnico_nome_anterior) != ''
        AND NOT (
            {p}tecnico_nome_anterior RLIKE '^[0-9]'
            OR UPPER({p}tecnico_nome_anterior) LIKE '11S%'
            OR UPPER({p}tecnico_nome_anterior) LIKE '2OLA%'
            OR UPPER({p}tecnico_nome_anterior) LIKE '%BANCADA%'
            OR UPPER({p}tecnico_nome_anterior) LIKE '%LABORATORIO%'
            OR UPPER({p}tecnico_nome_anterior) = 'N1 POSITIVO'
        )
        AND UPPER(COALESCE({p}defeito_anterior, '')) NOT IN ('IMPRODUTIVO', 'CANCELADO', 'ORÇAMENTO', 'ORCAMENTO')
        AND UPPER(COALESCE({p}defeito_rrc, '')) NOT IN ('IMPRODUTIVO', 'CANCELADO', 'ORÇAMENTO', 'ORCAMENTO')
        AND NOT (
            UPPER(COALESCE({p}texto_encerrado_anterior, '')) LIKE '%IMPRODUTIV%'
            OR UPPER(COALESCE({p}texto_encerrado_anterior, '')) LIKE '%CANCELAD%'
            OR UPPER(COALESCE({p}texto_encerrado_anterior, '')) LIKE '%ERRO NA ABERTURA%'
            OR UPPER(COALESCE({p}texto_encerrado_anterior, '')) LIKE '%ERRO DE ABERTURA%'
            OR UPPER(COALESCE({p}texto_encerrado_anterior, '')) LIKE '%ORÇAMENTO%'
            OR UPPER(COALESCE({p}texto_encerrado_anterior, '')) LIKE '%ORCAMENTO%'
            OR UPPER(COALESCE({p}texto_encerrado_anterior, '')) LIKE '%FALHA NÃO ENCONTRADA%'
            OR UPPER(COALESCE({p}texto_encerrado_anterior, '')) LIKE '%FALHA NAO ENCONTRADA%'
            OR UPPER(COALESCE({p}texto_encerrado_anterior, '')) LIKE '%FNE -%'
            OR UPPER(COALESCE({p}texto_encerrado_anterior, '')) LIKE '%EQUIPAMENTO OPERACIONAL, SEM DEFEITO%'
            OR UPPER(COALESCE({p}texto_encerrado_anterior, '')) LIKE '%SEM DEFEITO%'
            OR UPPER(COALESCE({p}texto_encerrado_rrc, '')) LIKE '%IMPRODUTIV%'
            OR UPPER(COALESCE({p}texto_encerrado_rrc, '')) LIKE '%CANCELAD%'
            OR UPPER(COALESCE({p}texto_encerrado_rrc, '')) LIKE '%ERRO NA ABERTURA%'
            OR UPPER(COALESCE({p}texto_encerrado_rrc, '')) LIKE '%ERRO DE ABERTURA%'
            OR UPPER(COALESCE({p}texto_encerrado_rrc, '')) LIKE '%ORÇAMENTO%'
            OR UPPER(COALESCE({p}texto_encerrado_rrc, '')) LIKE '%ORCAMENTO%'
            OR UPPER(COALESCE({p}texto_encerrado_rrc, '')) LIKE '%FALHA NÃO ENCONTRADA%'
            OR UPPER(COALESCE({p}texto_encerrado_rrc, '')) LIKE '%FALHA NAO ENCONTRADA%'
            OR UPPER(COALESCE({p}texto_encerrado_rrc, '')) LIKE '%FNE -%'
            OR UPPER(COALESCE({p}texto_encerrado_rrc, '')) LIKE '%EQUIPAMENTO OPERACIONAL, SEM DEFEITO%'
            OR UPPER(COALESCE({p}texto_encerrado_rrc, '')) LIKE '%SEM DEFEITO%'
        )
    """

    REINC_BUSINESS_RULES = _reinc_business_rules("")

    def sincronizar_tb_chamados(self) -> int:
        """
        Transfere e atualiza os chamados da tabela bruta 'chamados' (Databricks)
        para a tabela operacional 'tb_chamado' vinculando aos técnicos cadastrados.
        Garante que todos os chamados recentes reflitam na base operacional.
        """
        self._garantir_coluna_classifica_chamado()
        norm_tec = self._sql_norm_nome("c.tecnico_nome")
        cond_tec = self._sql_condicao_tecnico_proprio_lookup("c.norm_tec", "t")
        ct_res_expr = self._sql_resolver_ct_proprio(
            "c.assistencia_centro_trabalho", "c.tecnico_nome", "c.ft", "c.detentor_uf", cond_tec_override=cond_tec
        )
        nome_atp_expr = self._sql_resolver_nome_atp_proprio(
            "c.assistencia_centro_trabalho", "c.tecnico_nome", "c.assistencia_razao_social", "c.ft", "c.detentor_uf", cond_tec_override=cond_tec
        )
        tipos_sql = ", ".join(f"'{t}'" for t in self.BASE_DL_TIPOS)
        status_sql = ", ".join(f"'{s}'" for s in self.BASE_DL_STATUS_VALIDOS)
        query_sync = f"""
            WITH {self._sql_cte_colab_lookup()},
            pecas_solic AS MATERIALIZED (
                SELECT DISTINCT chamado::text as ch
                FROM pecas
                WHERE UPPER(acao) LIKE '%SOLICITADA%' 
                   OR UPPER(acao) LIKE '%PEDIDO DE PE%'
                   OR UPPER(acao) LIKE '%ORCAMENTO%'
                   OR UPPER(acao) LIKE '%ORÇAMENTO%'
                   OR UPPER(acao) LIKE '%RMDF - PP%'
            ),
            chamados_filtrados AS MATERIALIZED (
                SELECT c.*, {norm_tec} AS norm_tec
                FROM chamados c
                WHERE c.chamado ~ '^[0-9]+$'
                  AND UPPER(TRIM(COALESCE(c.segmento, ''))) IN ('PI-GOVERNO', 'PI-CORPORA')
                  AND UPPER(TRIM(COALESCE(c.prioritario, ''))) IN ('PROJETO', 'LOCAÇÃO', 'TABELA', 'LOCAÃ‡ÃƒO')
                  AND UPPER(TRIM(COALESCE(c.canais_de_vendas, ''))) <> 'CANAIS INDIRETOS'
                  AND TRIM(COALESCE(c.escritorio_vendas, '')) <> '1139'
                  AND UPPER(TRIM(COALESCE(c.tipo, ''))) IN ({tipos_sql})
                  AND (c.encdesc IS NULL OR UPPER(TRIM(c.encdesc)) IN ('', 'ENCERRAMENTO', 'ENCERRAMENTO - FALHA NÃO ENCONTRADA', 'ENCERRAMENTO COM NEGOCIAÇÃO'))
                  AND UPPER(COALESCE(c.encdesc, '')) NOT IN ('IMPRODUTIVO', 'ORÇAMENTO', 'ORCAMENTO', 'CANCELADO', 'GARANTIA ALL COVERED')
                  AND (c.status_chamado IS NULL OR UPPER(TRIM(c.status_chamado)) IN ({status_sql}))
                  AND UPPER(TRIM(COALESCE(c.tecnico_nome, ''))) NOT IN ('TECNICO', 'TECNICO TESTE', 'TESTE', 'SCUE', 'SCUE OPERACAO')
            )
            INSERT INTO tb_chamado (
                chamado,
                id_tecnico,
                assistencia_centro_trabalho,
                ft,
                equipamento,
                projeto,
                sla_status,
                material_descricao,
                texto_encerrado,
                assistencia_nome,
                tecnico_nome,
                is_urna,
                classifica_chamado,
                detentor_cidade,
                detentor_uf,
                detentor_bairro
            )
            SELECT DISTINCT ON (c.chamado::bigint)
                c.chamado::bigint,
                t.id_tecnico,
                {ct_res_expr},
                c.ft,
                c.tipo_equipamento,
                c.projeto,
                c.sla_status,
                c.descricao_material,
                c.texto_encerrado,
                {nome_atp_expr},
                COALESCE(t.nome_completo, c.tecnico_nome),
                (UPPER(COALESCE(c.tipo_equipamento, '')) LIKE '%URNA%' OR UPPER(COALESCE(c.projeto, '')) IN ('H3-02956', 'H3-03509')),
                CASE
                    WHEN COALESCE(c.ft, '2026-11-01'::timestamp) >= '2026-11-01'::timestamp
                         AND NULLIF(TRIM(COALESCE(c.classifica_chamado, '')), '') IS NOT NULL
                    THEN TRIM(c.classifica_chamado)
                    WHEN UPPER(COALESCE(c.sla_status, '')) = 'DENTRO' THEN 'DENTRO DO SLA'
                    WHEN UPPER(COALESCE(c.ocorrencia_chamado, '')) ILIKE '%TRANSFERENCIA%' THEN 'TRANSFERENCIA ENTRE BASES'
                    WHEN ps.ch IS NOT NULL THEN 'PEDIDO DE PEÇA'
                    WHEN UPPER(COALESCE(c.ocorrencia_chamado, '')) IN ('BACKUP EM TRANSPORTE', 'EQUIVALENCIA NAO CADASTRADA', 'ATUALIZACAO DE INFORMACOES PELA ENGENHARIA') THEN 'PP PAGO COM BACKUP'
                    WHEN UPPER(COALESCE(c.tipo_equipamento, '')) LIKE '%SERVIDOR%' AND UPPER(COALESCE(c.sla_status, '')) = 'FORA' THEN 'FORA DO SLA (SERVIDOR)'
                    WHEN UPPER(COALESCE(c.sla_status, '')) = 'FORA' THEN 'PERFORMANCE FALHA GESTAO'
                    ELSE 'DENTRO DO SLA'
                END AS classifica_chamado,
                NULLIF(TRIM(c.detentor_cidade), ''),
                LEFT(NULLIF(TRIM(c.detentor_uf), ''), 20),
                LEFT(NULLIF(TRIM(c.detentor_bairro), ''), 255)
            FROM chamados_filtrados c
            LEFT JOIN colab_lookup t ON t.norm_key = c.norm_tec
            LEFT JOIN pecas_solic ps ON c.chamado::text = ps.ch
            ORDER BY c.chamado::bigint, c.ft DESC NULLS LAST
            ON CONFLICT (chamado) DO UPDATE SET
                id_tecnico = EXCLUDED.id_tecnico,
                assistencia_centro_trabalho = EXCLUDED.assistencia_centro_trabalho,
                ft = EXCLUDED.ft,
                equipamento = EXCLUDED.equipamento,
                projeto = EXCLUDED.projeto,
                sla_status = EXCLUDED.sla_status,
                material_descricao = EXCLUDED.material_descricao,
                texto_encerrado = EXCLUDED.texto_encerrado,
                assistencia_nome = EXCLUDED.assistencia_nome,
                tecnico_nome = EXCLUDED.tecnico_nome,
                is_urna = EXCLUDED.is_urna,
                classifica_chamado = EXCLUDED.classifica_chamado,
                detentor_cidade = EXCLUDED.detentor_cidade,
                detentor_uf = EXCLUDED.detentor_uf,
                detentor_bairro = EXCLUDED.detentor_bairro;
        """
        logger.info("Executando sincronização de chamados para tb_chamado (regras exatas Base DL do Rone)...")
        with self.postgres._get_connection() as conn:
            with conn.cursor() as cur:
                # 1. Expurgar de tb_chamado registros fora das regras da Base DL ou técnicos fictícios
                query_clean = f"""
                    DELETE FROM tb_chamado
                    WHERE UPPER(TRIM(COALESCE(tecnico_nome, ''))) IN ('TECNICO', 'TECNICO TESTE', 'TESTE', 'SCUE', 'SCUE OPERACAO')
                       OR chamado::text IN (
                        SELECT c.chamado::text
                        FROM chamados c
                        WHERE UPPER(COALESCE(c.encdesc, '')) IN ('IMPRODUTIVO', 'ORÇAMENTO', 'ORCAMENTO', 'CANCELADO', 'GARANTIA ALL COVERED')
                           OR UPPER(TRIM(COALESCE(c.tecnico_nome, ''))) IN ('TECNICO', 'TECNICO TESTE', 'TESTE', 'SCUE', 'SCUE OPERACAO')
                           OR UPPER(TRIM(COALESCE(c.segmento, ''))) NOT IN ('PI-GOVERNO', 'PI-CORPORA')
                           OR UPPER(TRIM(COALESCE(c.prioritario, ''))) NOT IN ('PROJETO', 'LOCAÇÃO', 'TABELA', 'LOCAÃ‡ÃƒO')
                           OR UPPER(TRIM(COALESCE(c.canais_de_vendas, ''))) = 'CANAIS INDIRETOS'
                           OR TRIM(COALESCE(c.escritorio_vendas, '')) = '1139'
                           OR UPPER(TRIM(COALESCE(c.tipo, ''))) NOT IN ({tipos_sql})
                           OR (c.status_chamado IS NOT NULL AND UPPER(TRIM(c.status_chamado)) NOT IN ({status_sql}))
                    );
                """
                cur.execute(query_clean)
                cleaned = cur.rowcount
                if cleaned > 0:
                    logger.info(f"Expurgados {cleaned} chamados improdutivos/cancelados de tb_chamado.")
                
                # 2. Inserir e atualizar chamados válidos (Hash Join evita Nested Loop em pecas_solic)
                cur.execute("SET LOCAL enable_nestloop = off;")
                cur.execute(query_sync)
                cur.execute("RESET enable_nestloop;")
                affected = cur.rowcount
                # 3. Preservar ajustes manuais e expurgos feitos pela Moderação
                self._reaplicar_correcoes_manuais_chamados(cur)
            conn.commit()
        logger.info(f"Sincronização de tb_chamado concluída: {affected} registros atualizados.")
        return affected

    def sincronizar_tb_encerrados_rrc(self, data_inicio: str = None, data_fim: str = None) -> int:
        """
        Transfere os chamados de encerramento da tabela bruta 'chamados' (Databricks)
        para a tabela 'tb_encerrados_rrc', alimentando o denominador oficial do RRC.
        Desconsidera chamados de Urna Eletrônica (TSE).
        """
        where_periodo = ""
        where_periodo_clean = ""
        if data_inicio and data_fim:
            clean_inicio = data_inicio.replace("'", "''")
            clean_fim = data_fim.replace("'", "''")
            where_periodo = f"AND c.encerramento >= '{clean_inicio} 00:00:00' AND c.encerramento <= '{clean_fim} 23:59:59'"
            where_periodo_clean = f"AND encerramento >= '{clean_inicio} 00:00:00' AND encerramento <= '{clean_fim} 23:59:59'"

        norm_tec = self._sql_norm_nome("c.tecnico_nome")
        cond_tec = self._sql_condicao_tecnico_proprio_lookup(norm_tec, "t")
        ct_rrc_res_expr = self._sql_resolver_ct_proprio(
            "c.assistencia_centro_trabalho", "c.tecnico_nome", "COALESCE(c.encerramento, c.ft)", "c.detentor_uf", cond_tec_override=cond_tec
        )
        nome_atp_rrc_expr = self._sql_resolver_nome_atp_proprio(
            "c.assistencia_centro_trabalho", "c.tecnico_nome", "c.assistencia_razao_social", "COALESCE(c.encerramento, c.ft)", "c.detentor_uf", cond_tec_override=cond_tec
        )
        query_sync = f"""
            WITH {self._sql_cte_colab_lookup()}
            INSERT INTO tb_encerrados_rrc (
                chamado, serie, descricao_material, equipamento,
                segmento, tipo, projeto, assistencia_codigo,
                assistencia_nome, ft, encerramento,
                encerramento_desc, tecnico_nome, texto_encerrado,
                ocorrencia_chamado
            )
            SELECT DISTINCT ON (c.chamado)
                c.chamado,
                c.serie,
                c.descricao_material,
                c.tipo_equipamento,
                COALESCE(NULLIF(TRIM(c.segmento), ''), c.gp_segmento),
                c.tipo,
                c.projeto,
                {ct_rrc_res_expr},
                {nome_atp_rrc_expr},
                c.ft,
                c.encerramento,
                c.encdesc,
                COALESCE(t.nome_completo, c.tecnico_nome),
                c.texto_encerrado,
                c.ocorrencia_chamado
            FROM chamados c
            LEFT JOIN colab_lookup t ON t.norm_key = {norm_tec}
            WHERE UPPER(COALESCE(c.encdesc, '')) = 'ENCERRAMENTO'
              AND UPPER(TRIM(COALESCE(c.tipo, ''))) IN ('ATENDIMENTO ON SITE', 'SUPORTE TÉCNICO HW')
              AND UPPER(TRIM(COALESCE(c.segmento, ''))) IN ('PI-GOVERNO', 'PI-CORPORA')
              AND UPPER(TRIM(COALESCE(c.prioritario, ''))) IN ('PROJETO', 'LOCAÇÃO', 'TABELA', 'PLATAFORMA', 'LOCAÃ‡ÃƒO')
              AND UPPER(TRIM(COALESCE(c.canais_de_vendas, ''))) <> 'CANAIS INDIRETOS'
              AND TRIM(COALESCE(c.escritorio_vendas, '')) <> '1139'
              AND UPPER(TRIM(COALESCE(c.tipo_equipamento, ''))) IN ('NOTEBOOK', 'MINIPRO', 'TABLET', 'DESKTOP', 'AIO', 'SMARTPHONE', 'SMART2CHIP')
              AND c.encerramento IS NOT NULL
              AND c.ft IS NOT NULL
              AND DATE_TRUNC('month', c.ft) = DATE_TRUNC('month', c.encerramento)
              AND NOT (UPPER(COALESCE(c.tipo_equipamento, '')) LIKE '%URNA%' OR c.projeto IN ('H3-02956', 'H3-03509'))
              AND UPPER(TRIM(COALESCE(c.tecnico_nome, ''))) NOT IN ('TECNICO', 'TECNICO TESTE', 'TESTE', 'SCUE', 'SCUE OPERACAO')
              {where_periodo}
            ORDER BY c.chamado, c.encerramento DESC NULLS LAST
            ON CONFLICT (chamado) DO UPDATE SET
                serie = COALESCE(EXCLUDED.serie, tb_encerrados_rrc.serie),
                descricao_material = COALESCE(EXCLUDED.descricao_material, tb_encerrados_rrc.descricao_material),
                equipamento = COALESCE(EXCLUDED.equipamento, tb_encerrados_rrc.equipamento),
                segmento = COALESCE(EXCLUDED.segmento, tb_encerrados_rrc.segmento),
                tipo = COALESCE(EXCLUDED.tipo, tb_encerrados_rrc.tipo),
                projeto = COALESCE(EXCLUDED.projeto, tb_encerrados_rrc.projeto),
                assistencia_codigo = COALESCE(EXCLUDED.assistencia_codigo, tb_encerrados_rrc.assistencia_codigo),
                assistencia_nome = COALESCE(EXCLUDED.assistencia_nome, tb_encerrados_rrc.assistencia_nome),
                ft = COALESCE(EXCLUDED.ft, tb_encerrados_rrc.ft),
                encerramento = COALESCE(EXCLUDED.encerramento, tb_encerrados_rrc.encerramento),
                encerramento_desc = COALESCE(EXCLUDED.encerramento_desc, tb_encerrados_rrc.encerramento_desc),
                tecnico_nome = COALESCE(EXCLUDED.tecnico_nome, tb_encerrados_rrc.tecnico_nome),
                texto_encerrado = COALESCE(EXCLUDED.texto_encerrado, tb_encerrados_rrc.texto_encerrado),
                ocorrencia_chamado = COALESCE(EXCLUDED.ocorrencia_chamado, tb_encerrados_rrc.ocorrencia_chamado);
        """
        logger.info("Executando sincronização de chamados para tb_encerrados_rrc (FT e encerramento no mês vigente)...")
        with self.postgres._get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(f"""
                    DELETE FROM tb_encerrados_rrc
                    WHERE UPPER(TRIM(COALESCE(tecnico_nome, ''))) IN ('TECNICO', 'TECNICO TESTE', 'TESTE', 'SCUE', 'SCUE OPERACAO')
                       OR (
                           1 = 1 {where_periodo_clean}
                           AND (
                               ft IS NULL
                               OR DATE_TRUNC('month', ft) <> DATE_TRUNC('month', encerramento)
                               OR chamado IN (
                                   SELECT c.chamado FROM chamados c
                                   WHERE UPPER(TRIM(COALESCE(c.canais_de_vendas, ''))) = 'CANAIS INDIRETOS'
                                      OR TRIM(COALESCE(c.escritorio_vendas, '')) = '1139'
                                      OR UPPER(TRIM(COALESCE(c.segmento, ''))) NOT IN ('PI-GOVERNO', 'PI-CORPORA')
                                      OR UPPER(TRIM(COALESCE(c.prioritario, ''))) NOT IN ('PROJETO', 'LOCAÇÃO', 'TABELA', 'PLATAFORMA', 'LOCAÃ‡ÃƒO')
                                      OR UPPER(TRIM(COALESCE(c.tipo, ''))) NOT IN ('ATENDIMENTO ON SITE', 'SUPORTE TÉCNICO HW')
                                      OR UPPER(TRIM(COALESCE(c.tipo_equipamento, ''))) NOT IN ('NOTEBOOK', 'MINIPRO', 'TABLET', 'DESKTOP', 'AIO', 'SMARTPHONE', 'SMART2CHIP')
                               )
                           )
                       );
                """)
                cur.execute(query_sync)
                affected = cur.rowcount
                self._reaplicar_correcoes_manuais_chamados(cur)
            conn.commit()
        logger.info(f"Sincronização de tb_encerrados_rrc concluída: {affected} registros atualizados.")
        return affected

    def _reaplicar_correcoes_manuais_chamados(self, cur) -> None:
        """Reaplica ajustes manuais e expurgos da Moderação após sincronizações do Databricks."""
        cur.execute("SELECT to_regclass('public.tb_chamado_correcao_manual');")
        row_tbl = cur.fetchone()
        exists = bool(row_tbl and (row_tbl[0] if not isinstance(row_tbl, dict) else next(iter(row_tbl.values()))))
        if not exists:
            return

        cur.execute("""
            DELETE FROM public.tb_chamado tc
            USING public.tb_chamado_correcao_manual m
            WHERE tc.chamado = m.chamado
              AND COALESCE(m.desconsiderar_auditoria, FALSE) = TRUE;
        """)
        cur.execute("""
            DELETE FROM public.tb_encerrados_rrc e
            USING public.tb_chamado_correcao_manual m
            WHERE e.chamado = m.chamado::text
              AND COALESCE(m.desconsiderar_auditoria, FALSE) = TRUE;
        """)
        cur.execute("""
            DELETE FROM public.chamados_sla cs
            USING public.tb_chamado_correcao_manual m
            WHERE cs.chamado = m.chamado::text
              AND COALESCE(m.desconsiderar_auditoria, FALSE) = TRUE;
        """)

        cur.execute("""
            UPDATE public.tb_chamado tc
            SET id_tecnico = COALESCE(m.id_tecnico, tc.id_tecnico),
                tecnico_nome = COALESCE(NULLIF(TRIM(m.tecnico_nome), ''), tc.tecnico_nome),
                assistencia_centro_trabalho = COALESCE(NULLIF(TRIM(m.assistencia_centro_trabalho), ''), tc.assistencia_centro_trabalho),
                assistencia_nome = COALESCE(NULLIF(TRIM(m.assistencia_nome), ''), tc.assistencia_nome),
                equipamento = COALESCE(NULLIF(TRIM(m.equipamento), ''), tc.equipamento),
                projeto = COALESCE(NULLIF(TRIM(m.projeto), ''), tc.projeto),
                sla_status = COALESCE(NULLIF(TRIM(m.sla_status), ''), tc.sla_status),
                classifica_chamado = COALESCE(NULLIF(TRIM(m.classifica_chamado), ''), tc.classifica_chamado),
                detentor_uf = COALESCE(NULLIF(TRIM(m.detentor_uf), ''), tc.detentor_uf),
                detentor_cidade = COALESCE(NULLIF(TRIM(m.detentor_cidade), ''), tc.detentor_cidade),
                texto_encerrado = COALESCE(NULLIF(TRIM(m.texto_encerrado), ''), tc.texto_encerrado),
                is_urna = (
                    UPPER(COALESCE(NULLIF(TRIM(m.equipamento), ''), tc.equipamento, '')) LIKE '%URNA%'
                    OR UPPER(COALESCE(NULLIF(TRIM(m.projeto), ''), tc.projeto, '')) IN ('H3-02956', 'H3-03509')
                )
            FROM public.tb_chamado_correcao_manual m
            WHERE tc.chamado = m.chamado
              AND NOT COALESCE(m.desconsiderar_auditoria, FALSE);
        """)

        cur.execute("""
            UPDATE public.chamados ch
            SET tecnico_nome = COALESCE(NULLIF(TRIM(m.tecnico_nome), ''), ch.tecnico_nome),
                assistencia_centro_trabalho = COALESCE(NULLIF(TRIM(m.assistencia_centro_trabalho), ''), ch.assistencia_centro_trabalho),
                assistencia_razao_social = COALESCE(NULLIF(TRIM(m.assistencia_nome), ''), ch.assistencia_razao_social),
                tipo_equipamento = COALESCE(NULLIF(TRIM(m.equipamento), ''), ch.tipo_equipamento),
                projeto = COALESCE(NULLIF(TRIM(m.projeto), ''), ch.projeto),
                sla_status = COALESCE(NULLIF(TRIM(m.sla_status), ''), ch.sla_status),
                classifica_chamado = COALESCE(NULLIF(TRIM(m.classifica_chamado), ''), ch.classifica_chamado),
                detentor_uf = COALESCE(NULLIF(TRIM(m.detentor_uf), ''), ch.detentor_uf),
                detentor_cidade = COALESCE(NULLIF(TRIM(m.detentor_cidade), ''), ch.detentor_cidade),
                texto_encerrado = COALESCE(NULLIF(TRIM(m.texto_encerrado), ''), ch.texto_encerrado)
            FROM public.tb_chamado_correcao_manual m
            WHERE ch.chamado = m.chamado::text
              AND NOT COALESCE(m.desconsiderar_auditoria, FALSE);
        """)

        cur.execute("""
            UPDATE public.tb_encerrados_rrc e
            SET tecnico_nome = COALESCE(NULLIF(TRIM(m.tecnico_nome), ''), e.tecnico_nome),
                assistencia_codigo = COALESCE(NULLIF(TRIM(m.assistencia_centro_trabalho), ''), e.assistencia_codigo),
                assistencia_nome = COALESCE(NULLIF(TRIM(m.assistencia_nome), ''), e.assistencia_nome),
                equipamento = COALESCE(NULLIF(TRIM(m.equipamento), ''), e.equipamento),
                projeto = COALESCE(NULLIF(TRIM(m.projeto), ''), e.projeto),
                texto_encerrado = COALESCE(NULLIF(TRIM(m.texto_encerrado), ''), e.texto_encerrado)
            FROM public.tb_chamado_correcao_manual m
            WHERE e.chamado = m.chamado::text
              AND NOT COALESCE(m.desconsiderar_auditoria, FALSE);
        """)

    def recalcular_indicadores_campanha(self) -> dict:
        """
        Aciona o motor de cálculo modular para apurar os meses da campanha ativa
        e consolidar a média de elegibilidade na tabela tb_apuracao_mensal.
        """
        from src.services.calculo_pontuacao import CalculoPontuacaoService
        calc = CalculoPontuacaoService(postgres_client=self.postgres)
        
        logger.info("Recalculando apuração analítica da campanha ativa...")
        return calc.calcular_campanha_ativa()

    def get_campanha_ativa(self) -> dict:
        """
        Obtém a campanha oficial ativa no banco de dados PostgreSQL.
        """
        from datetime import date
        with self.postgres._get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute("""
                    SELECT id_campanha, data_inicio, data_fim, duracao_meses, ativa
                    FROM public.tb_campanha 
                    WHERE ativa = true 
                    ORDER BY id_campanha DESC 
                    LIMIT 1;
                """)
                row = cur.fetchone()
                if not row:
                    today = date.today()
                    start = today.replace(day=1)
                    return {"id_campanha": None, "data_inicio": start.strftime("%Y-%m-%d"), "data_fim": today.strftime("%Y-%m-%d")}
                
                is_dict = isinstance(row, dict)
                return {
                    "id_campanha": row.get("id_campanha") if is_dict else row[0],
                    "data_inicio": str(row.get("data_inicio") if is_dict else row[1]),
                    "data_fim": str(row.get("data_fim") if is_dict else row[2]),
                }

    def sync_campanha_incremental(self, dias_retroativos: int = 3) -> dict:
        """
        Rotina DIÁRIA: Sincronização incremental dos chamados e peças recentes da campanha ativa.
        Calcula os últimos dias_retroativos (D-3 a hoje) dentro da campanha ativa e sincroniza,
        executando o recálculo automático de pontuações e KPIs ao final.
        """
        from datetime import date, timedelta
        camp = self.get_campanha_ativa()
        today = date.today()
        d_inicio_dt = today - timedelta(days=dias_retroativos)
        
        # Não voltar antes do início oficial da campanha
        try:
            camp_ini = date.fromisoformat(camp["data_inicio"])
            if d_inicio_dt < camp_ini:
                d_inicio_dt = camp_ini
        except Exception:
            pass
            
        data_inicio = d_inicio_dt.strftime("%Y-%m-%d")
        data_fim = today.strftime("%Y-%m-%d")
        
        logger.info(f"Iniciando rotina DIÁRIA incremental da campanha ativa ({data_inicio} até {data_fim})...")
        return self.sync_all_tables(data_inicio=data_inicio, data_fim=data_fim)

    def sync_campanha_completa(self) -> dict:
        """
        Rotina SEMANAL: Reingestão completa de todo o período da campanha ativa no Postgres.
        Sobrescreve e atualiza todos os chamados da campanha desde o início oficial até a data atual,
        e recalcula todo o período da campanha de ponta a ponta.
        """
        from datetime import date
        camp = self.get_campanha_ativa()
        today = date.today()
        data_inicio = camp["data_inicio"]
        
        try:
            camp_fim = date.fromisoformat(camp["data_fim"])
            data_fim = today.strftime("%Y-%m-%d") if today < camp_fim else camp["data_fim"]
        except Exception:
            data_fim = today.strftime("%Y-%m-%d")
            
        logger.info(f"Iniciando rotina SEMANAL completa da campanha ativa ({data_inicio} até {data_fim})...")
        return self.sync_all_tables(data_inicio=data_inicio, data_fim=data_fim)

    def resolve_periodo(self, data_inicio: str = None, data_fim: str = None) -> tuple:
        """Resolve as datas de início e fim com base na campanha ativa se não informadas."""
        from datetime import date, timedelta
        if data_inicio and data_fim:
            return data_inicio, data_fim
        camp = self.get_campanha_ativa()
        today = date.today()
        d_inicio_dt = today - timedelta(days=3)
        try:
            camp_ini = date.fromisoformat(camp["data_inicio"])
            if d_inicio_dt < camp_ini:
                d_inicio_dt = camp_ini
        except Exception:
            pass
        return d_inicio_dt.strftime("%Y-%m-%d"), today.strftime("%Y-%m-%d")

    @staticmethod
    def classificar_subgrupo_peca(cod_desc: str, grp_desc: str) -> str:
        """Classifica o subgrupo da peça em milissegundos via regex compilado em memória."""
        import re
        val = f"{cod_desc or ''} {grp_desc or ''}"
        if re.search(r'(PLM|PLACA M|MOTHERBOARD)', val, re.I): return 'Placa Mãe'
        if re.search(r'(MEMORIA|MEMÓRIA|\bDDR\b|\bRAM\b)', val, re.I): return 'Memória'
        if re.search(r'\bSSD\b', val, re.I): return 'SSD'
        if re.search(r'(HARD DISK|\bHD\b|\bHDD\b)', val, re.I): return 'HD'
        if re.search(r'(LCD|TELA|DISPLAY|PAINEL)', val, re.I): return 'Tela / LCD'
        if re.search(r'BATER', val, re.I): return 'Bateria'
        if re.search(r'TECL', val, re.I): return 'Teclado'
        if re.search(r'(TAMPA|TRASEIR|FRONT|DECO|FRAME|CARC)', val, re.I): return 'Gabinete / Carcaça'
        if re.search(r'(FONTE|CARREG|ADAPTADOR AC)', val, re.I): return 'Fonte / Carregador'
        if re.search(r'IMPR', val, re.I): return 'Impressora Térmica'
        if re.search(r'PROCESSADOR', val, re.I): return 'Processador'
        return grp_desc or 'Outros'

    def _normalizar_subgrupo_pecas(self) -> None:
        """Atualiza classificação de subgrupo na tabela pecas quando estiver nula/vazia."""
        try:
            logger.info("Atualizando classificação de subgrupos na tabela pecas...")
            self.postgres.execute_query("""
                UPDATE public.pecas
                SET subgrupo = CASE
                    WHEN UPPER(COALESCE(cod_aplic_desc, grupo_mercadoria_desc, '')) ~* '(PLM|PLACA M|MOTHERBOARD)' THEN 'Placa Mãe'
                    WHEN UPPER(COALESCE(cod_aplic_desc, grupo_mercadoria_desc, '')) ~* '(MEMORIA|MEMÓRIA|\\bDDR\\b|\\bRAM\\b)' THEN 'Memória'
                    WHEN UPPER(COALESCE(cod_aplic_desc, grupo_mercadoria_desc, '')) ~* '\\bSSD\\b' THEN 'SSD'
                    WHEN UPPER(COALESCE(cod_aplic_desc, grupo_mercadoria_desc, '')) ~* '(HARD DISK|\\bHD\\b|\\bHDD\\b)' THEN 'HD'
                    WHEN UPPER(COALESCE(cod_aplic_desc, grupo_mercadoria_desc, '')) ~* '(LCD|TELA|DISPLAY|PAINEL)' THEN 'Tela / LCD'
                    WHEN UPPER(COALESCE(cod_aplic_desc, grupo_mercadoria_desc, '')) ~* 'BATER' THEN 'Bateria'
                    WHEN UPPER(COALESCE(cod_aplic_desc, grupo_mercadoria_desc, '')) ~* 'TECL' THEN 'Teclado'
                    WHEN UPPER(COALESCE(cod_aplic_desc, grupo_mercadoria_desc, '')) ~* '(TAMPA|TRASEIR|FRONT|DECO|FRAME|CARC)' THEN 'Gabinete / Carcaça'
                    WHEN UPPER(COALESCE(cod_aplic_desc, grupo_mercadoria_desc, '')) ~* '(FONTE|CARREG|ADAPTADOR AC)' THEN 'Fonte / Carregador'
                    WHEN UPPER(COALESCE(cod_aplic_desc, grupo_mercadoria_desc, '')) ~* 'IMPR' THEN 'Impressora Térmica'
                    WHEN UPPER(COALESCE(cod_aplic_desc, grupo_mercadoria_desc, '')) ~* 'PROCESSADOR' THEN 'Processador'
                    ELSE COALESCE(grupo_mercadoria_desc, 'Outros')
                END
                WHERE subgrupo IS NULL OR subgrupo = '';
            """)
        except Exception as e_sub:
            logger.warning(f"Erro ao normalizar subgrupo de pecas: {e_sub}")

    def sync_step_chamados(self, data_inicio: str = None, data_fim: str = None, limit_per_table: int = None) -> dict:
        """Etapa 1 atômica: Extrai e grava a tabela de chamados (regras Base DL + ultima_atualizacao_chamado)."""
        data_inicio, data_fim = self.resolve_periodo(data_inicio, data_fim)
        clean_inicio = data_inicio.replace("'", "''")
        clean_fim = data_fim.replace("'", "''")
        month_start = f"{clean_inicio[:7]}-01 00:00:00"
        date_clause_chamados_del = f" AND ((ft >= '{clean_inicio} 00:00:00' AND ft <= '{clean_fim} 23:59:59') OR (encerramento >= '{clean_inicio} 00:00:00' AND encerramento <= '{clean_fim} 23:59:59'))"
        date_clause_chamados = (
            f" AND ((ft >= '{clean_inicio} 00:00:00' AND ft <= '{clean_fim} 23:59:59')"
            f" OR (encerramento >= '{clean_inicio} 00:00:00' AND encerramento <= '{clean_fim} 23:59:59')"
            f" OR (ultima_atualizacao_chamado >= '{clean_inicio} 00:00:00' AND ft >= '{month_start}'))"
        )
        limit_clause = f" LIMIT {limit_per_table}" if limit_per_table else ""
        tipos_sql = ", ".join(f"'{t}'" for t in self.BASE_DL_TIPOS)

        sync_status_tracker["status"] = "processing"
        if not sync_status_tracker.get("start_timestamp"):
            sync_status_tracker["start_timestamp"] = time.time()
        sync_status_tracker["tables"]["chamados"]["status"] = "processing"
        sync_status_tracker["periodo"] = {"data_inicio": data_inicio, "data_fim": data_fim}

        self._garantir_coluna_classifica_chamado()
        self._validar_databricks_antes_delete()
        self.update_progress(15, "Extraindo e gravando Chamados (1/4)...", "Chamados")
        del_chamados_sql = " ".join(["DELETE FROM public.chamados WHERE 1=1", date_clause_chamados_del, ";"])
        self.postgres.execute_query(del_chamados_sql)

        cols_chamados = """
            chamado, assistencia_centro_trabalho, assistencia_razao_social, tecnico_nome,
            ft, tipo_equipamento, projeto, sla_status, descricao_material, texto_encerrado,
            gp_desc, gp_segmento, segmento, canais_de_vendas, escritorio_vendas,
            status_chamado, modal, prioritario, ocorrencia_chamado, tipo,
            encerramento, encdesc, serie, material, classifica_chamado,
            detentor_cidade, detentor_uf, detentor_bairro
        """
        q_chamados = " ".join([
            "SELECT", cols_chamados.strip(),
            "FROM chamados WHERE chamado IS NOT NULL",
            "AND segmento IN ('PI-GOVERNO', 'PI-CORPORA')",
            "AND prioritario IN ('PROJETO', 'LOCAÇÃO', 'TABELA', 'PLATAFORMA', 'LOCAÃ‡ÃƒO')",
            "AND COALESCE(canais_de_vendas, '') <> 'CANAIS INDIRETOS'",
            "AND COALESCE(escritorio_vendas, '') <> '1139'",
            f"AND tipo IN ({tipos_sql})",
            date_clause_chamados, limit_clause, ";"
        ])
        res_chamados = self.run_pipeline(query=q_chamados, target_table="chamados", conflict_column="chamado")
        if res_chamados.get("status") == "FAILED":
            raise Exception(f"Falha na tabela chamados: {res_chamados.get('error')}")

        sync_status_tracker["tables"]["chamados"] = {
            "status": "success",
            "rows": res_chamados["total_rows"],
            "seconds": res_chamados["elapsed_seconds"]
        }
        self.update_progress(35, f"Chamados concluídos ({res_chamados['total_rows']:,} registros)", "Chamados")
        return res_chamados

    def sync_step_reincidentes(self, data_inicio: str = None, data_fim: str = None, limit_per_table: int = None) -> dict:
        """Etapa 2 atômica: Extrai e grava a tabela de reincidentes com regras homologadas (~4s)."""
        data_inicio, data_fim = self.resolve_periodo(data_inicio, data_fim)
        clean_inicio = data_inicio.replace("'", "''")
        clean_fim = data_fim.replace("'", "''")
        date_clause_rrc_pg = f" AND ((encerramento_rrc >= '{clean_inicio} 00:00:00' AND encerramento_rrc <= '{clean_fim} 23:59:59') OR (encerramento_rrc IS NULL AND ft_rrc >= '{clean_inicio} 00:00:00' AND ft_rrc <= '{clean_fim} 23:59:59'))"
        date_clause_rrc = (
            f" AND ((r.encerramento_rrc >= '{clean_inicio} 00:00:00' AND r.encerramento_rrc <= '{clean_fim} 23:59:59')"
            f" OR (r.encerramento_rrc IS NULL AND r.ft_rrc >= '{clean_inicio} 00:00:00' AND r.ft_rrc <= '{clean_fim} 23:59:59'))"
        )
        limit_clause = f" LIMIT {limit_per_table}" if limit_per_table else ""

        sync_status_tracker["status"] = "processing"
        if not sync_status_tracker.get("start_timestamp"):
            sync_status_tracker["start_timestamp"] = time.time()
        sync_status_tracker["tables"]["reincidentes"]["status"] = "processing"
        sync_status_tracker["periodo"] = {"data_inicio": data_inicio, "data_fim": data_fim}

        self._validar_databricks_antes_delete()
        self.update_progress(45, "Extraindo e gravando Reincidências (2/4)...", "Reincidências")
        del_rrc_sql = " ".join(["DELETE FROM public.reincidentes WHERE 1=1", date_clause_rrc_pg, ";"])
        self.postgres.execute_query(del_rrc_sql)

        cols_reinc = """
            r.chamado_rrc, r.chamado_anterior, r.ft_rrc, r.ft_anterior, r.ct_anterior, r.ct_rrc,
            r.tecnico_nome_anterior, r.tecnico_nome_rrc, r.projeto_anterior, r.projeto_rrc,
            r.aplicado_peca_anterior, r.defeito_anterior, r.texto_encerrado_anterior, r.ocorrencia_chamado_anterior,
            r.defeito_rrc, r.texto_encerrado_rrc, r.texto_abertura_rrc, r.texto_abertura_anterior, r.ocorrencia_chamado_rrc,
            r.aplicado_peca_rrc, r.trocou_plm_anterior, r.trocou_plm_rrc, r.encerramento_anterior, r.encerramento_rrc,
            r.abertura_anterior, r.abertura_rrc, r.meses_rrc, r.classificacao, r.material_descricao_rrc, r.serie, r.segmento_rrc,
            r.encdesc_rrc, r.encdesc_anterio, r.prioritario, r.material_rrc, r.tipo_rrc, r.tipo_anterior,
            r.cliente_nome_rrc, r.cliente_uf_rrc, r.cliente_cidade_rrc,
            c.canais_de_vendas AS canais_de_vendas,
            c.tipo_equipamento AS equipamento
        """

        q_reincidentes = " ".join([
            "SELECT", cols_reinc.strip(),
            "FROM reincidentes r",
            "LEFT JOIN chamados c ON CAST(c.chamado AS STRING) = CAST(r.chamado_rrc AS STRING)",
            "WHERE r.chamado_rrc IS NOT NULL",
            "AND COALESCE(c.canais_de_vendas, '') <> 'CANAIS INDIRETOS'",
            "AND UPPER(COALESCE(c.tipo_equipamento, '')) NOT IN ('DIVERSOS', 'URNA', 'TRM1CIELO', 'TRM2CIELO', 'SMART HOME')",
            date_clause_rrc, self._reinc_business_rules("r.").strip(), limit_clause, ";"
        ])
        res_reincidentes = self.run_pipeline(
            query=q_reincidentes,
            target_table="reincidentes",
            conflict_column="chamado_anterior,chamado_rrc",
        )
        if res_reincidentes.get("status") == "FAILED":
            raise Exception(f"Falha na tabela reincidentes: {res_reincidentes.get('error')}")

        self.normalizar_cts_reincidentes()

        sync_status_tracker["tables"]["reincidentes"] = {
            "status": "success",
            "rows": res_reincidentes["total_rows"],
            "seconds": res_reincidentes["elapsed_seconds"]
        }
        self.update_progress(65, f"Reincidências concluídas ({res_reincidentes['total_rows']:,} registros)", "Reincidências")
        return res_reincidentes

    def sync_step_pecas(self, data_inicio: str = None, data_fim: str = None, limit_per_table: int = None) -> dict:
        """Etapa 3 atômica: Extrai e grava a tabela de peças com filtro cirúrgico e alta performance (~12s)."""
        data_inicio, data_fim = self.resolve_periodo(data_inicio, data_fim)
        clean_inicio = data_inicio.replace("'", "''")
        clean_fim = data_fim.replace("'", "''")
        date_clause_ft = (
            f" AND ((ft >= '{clean_inicio} 00:00:00' AND ft <= '{clean_fim} 23:59:59')"
            f" OR (encerrado >= '{clean_inicio} 00:00:00' AND encerrado <= '{clean_fim} 23:59:59'))"
        )
        date_clause_rrc_pg = f" AND ((encerramento_rrc >= '{clean_inicio} 00:00:00' AND encerramento_rrc <= '{clean_fim} 23:59:59') OR (ft_rrc >= '{clean_inicio} 00:00:00' AND ft_rrc <= '{clean_fim} 23:59:59'))"
        limit_clause = f" LIMIT {limit_per_table}" if limit_per_table else ""

        sync_status_tracker["status"] = "processing"
        if not sync_status_tracker.get("start_timestamp"):
            sync_status_tracker["start_timestamp"] = time.time()
        sync_status_tracker["tables"]["pecas"]["status"] = "processing"
        sync_status_tracker["periodo"] = {"data_inicio": data_inicio, "data_fim": data_fim}

        self._validar_databricks_antes_delete()
        self.update_progress(75, "Extraindo e gravando Peças (3/4)...", "Peças")

        # 1. DELETE indexado por ft
        del_pecas_sql1 = " ".join(["DELETE FROM public.pecas WHERE ft >=", f"'{clean_inicio} 00:00:00'", "AND ft <=", f"'{clean_fim} 23:59:59';",])
        self.postgres.execute_query(del_pecas_sql1)
        # 2. DELETE indexado por chamados de reincidentes
        del_pecas_sql2 = " ".join([
            "DELETE FROM public.pecas WHERE chamado IN (",
            "SELECT chamado_anterior FROM public.reincidentes WHERE chamado_anterior IS NOT NULL",
            "AND UPPER(aplicado_peca_anterior) = 'SIM'", date_clause_rrc_pg, ");"
        ])
        self.postgres.execute_query(del_pecas_sql2)

        cols_pecas = """
            chamado, ft, tecnico_nome, grupo_mercadoria_desc, grupo_mercadoria,
            cod_solic_desc, cod_aplic_desc, tipo_equipamento, acao
        """
        reinc_pecas_clause = f"OR chamado IN (SELECT chamado_anterior FROM reincidentes WHERE chamado_anterior IS NOT NULL AND (UPPER(COALESCE(aplicado_peca_anterior, '')) = 'SIM'){date_clause_rrc_pg})"
        where_pecas = f"WHERE chamado IS NOT NULL AND ( (1=1{date_clause_ft}) {reinc_pecas_clause} )"

        q_pecas = " ".join(["SELECT", cols_pecas.strip(), "FROM pecas", where_pecas, limit_clause, ";"])
        res_pecas = self.run_pipeline(query=q_pecas, target_table="pecas")
        if res_pecas.get("status") == "FAILED":
            raise Exception(f"Falha na tabela pecas: {res_pecas.get('error')}")

        self._normalizar_subgrupo_pecas()

        sync_status_tracker["tables"]["pecas"] = {
            "status": "success",
            "rows": res_pecas["total_rows"],
            "seconds": res_pecas["elapsed_seconds"]
        }

        self.update_progress(88, f"Peças concluídas ({res_pecas['total_rows']:,} registros)", "Peças")
        return res_pecas

    def sync_step_consolidar(self, data_inicio: str = None, data_fim: str = None) -> dict:
        """Etapa 4 atômica: Cargas operacionais tb_chamado/tb_encerrados_rrc e recálculo dos KPIs (~12s)."""
        data_inicio, data_fim = self.resolve_periodo(data_inicio, data_fim)
        sync_status_tracker["status"] = "processing"
        self.update_progress(90, "Atualizando base operacional de chamados...", "Processamento")
        novos_tb = self.sincronizar_tb_chamados()

        self.update_progress(93, "Atualizando base de Encerrados RRC...", "Processamento")
        novos_enc = self.sincronizar_tb_encerrados_rrc(data_inicio, data_fim)

        self.update_progress(96, "Recalculando apuração analítica da campanha...", "Cálculo Analítico")
        self.recalcular_indicadores_campanha()

        self.update_progress(100, "Sincronização concluída com sucesso! Todos os indicadores foram atualizados.", None)
        sync_status_tracker["status"] = "success"
        try:
            self.postgres.save_sync_status(sync_status_tracker)
        except Exception:
            pass

        return {
            "status": "SUCCESS",
            "novos_tb_chamados": novos_tb,
            "novos_encerrados_rrc": novos_enc
        }

    def sync_all_tables(
        self, 
        data_inicio: str = None, 
        data_fim: str = None, 
        limit_per_table: int = None
    ) -> dict:
        """
        Sincroniza as 3 tabelas operacionais do Databricks para o PostgreSQL filtradas por período
        com projeção cirúrgica de colunas e alta performance.
        """
        global sync_status_tracker

        start_all_time = time.time()
        
        # Resetar o Tracker para o início do processamento com timestamp inicial
        sync_status_tracker.update({
            "status": "processing",
            "progress": 5,
            "step": "Conectando ao Databricks SQL Warehouse...",
            "current_table": "chamados",
            "tables": {
                "chamados": {"status": "processing", "rows": 0, "seconds": 0},
                "reincidentes": {"status": "pending", "rows": 0, "seconds": 0},
                "pecas": {"status": "pending", "rows": 0, "seconds": 0}
            },
            "estimated_seconds_remaining": 30,
            "elapsed_seconds": 0,
            "total_rows": 0,
            "error": None,
            "periodo": {"data_inicio": data_inicio, "data_fim": data_fim},
            "start_timestamp": start_all_time
        })

        limit_clause = f" LIMIT {limit_per_table}" if limit_per_table else ""
        
        date_clause_ft = ""
        date_clause_ft_pg = ""
        date_clause_chamados = ""
        date_clause_chamados_del = ""
        date_clause_rrc = ""
        if data_inicio and data_fim:
            clean_inicio = data_inicio.replace("'", "''")
            clean_fim = data_fim.replace("'", "''")
            month_start = f"{clean_inicio[:7]}-01 00:00:00"
            date_clause_ft_pg = f" AND ft >= '{clean_inicio} 00:00:00' AND ft <= '{clean_fim} 23:59:59'"
            date_clause_ft = (
                f" AND ((ft >= '{clean_inicio} 00:00:00' AND ft <= '{clean_fim} 23:59:59')"
                f" OR (encerrado >= '{clean_inicio} 00:00:00' AND encerrado <= '{clean_fim} 23:59:59'))"
            )
            date_clause_chamados_del = f" AND ((ft >= '{clean_inicio} 00:00:00' AND ft <= '{clean_fim} 23:59:59') OR (encerramento >= '{clean_inicio} 00:00:00' AND encerramento <= '{clean_fim} 23:59:59'))"
            date_clause_chamados = (
                f" AND ((ft >= '{clean_inicio} 00:00:00' AND ft <= '{clean_fim} 23:59:59')"
                f" OR (encerramento >= '{clean_inicio} 00:00:00' AND encerramento <= '{clean_fim} 23:59:59')"
                f" OR (ultima_atualizacao_chamado >= '{clean_inicio} 00:00:00' AND ft >= '{month_start}'))"
            )
            date_clause_rrc = (
                f" AND ((r.encerramento_rrc >= '{clean_inicio} 00:00:00' AND r.encerramento_rrc <= '{clean_fim} 23:59:59')"
                f" OR (r.ft_rrc >= '{clean_inicio} 00:00:00' AND r.ft_rrc <= '{clean_fim} 23:59:59'))"
                f" AND (DATEDIFF(r.abertura_rrc, r.encerramento_anterior) <= 90 OR r.encerramento_anterior IS NULL)"
            )

        tipos_sql = ", ".join(f"'{t}'" for t in self.BASE_DL_TIPOS)
        results = {}

        try:
            # -----------------------------------------------------------------
            # Etapa 1: Sync chamados (SLA & Atendimentos)
            # -----------------------------------------------------------------
            self.update_progress(15, "Extraindo e gravando Chamados (1/3)...", "Chamados")
            self._garantir_coluna_classifica_chamado()
            self._validar_databricks_antes_delete()

            if data_inicio and data_fim:
                logger.info(f"Removendo dados antigos de chamados do período {clean_inicio} a {clean_fim}...")
                del_ch_all = " ".join(["DELETE FROM public.chamados WHERE 1=1", date_clause_chamados_del, ";"])
                self.postgres.execute_query(del_ch_all)

            cols_chamados = """
                chamado, assistencia_centro_trabalho, assistencia_razao_social, tecnico_nome,
                ft, tipo_equipamento, projeto, sla_status, descricao_material, texto_encerrado,
                gp_desc, gp_segmento, segmento, canais_de_vendas, escritorio_vendas,
                status_chamado, modal, prioritario, ocorrencia_chamado, tipo,
                encerramento, encdesc, serie, material, classifica_chamado,
                detentor_cidade, detentor_uf, detentor_bairro
            """
            q_chamados = " ".join([
                "SELECT", cols_chamados.strip(),
                "FROM chamados WHERE chamado IS NOT NULL",
                "AND segmento IN ('PI-GOVERNO', 'PI-CORPORA')",
                "AND prioritario IN ('PROJETO', 'LOCAÇÃO', 'TABELA', 'PLATAFORMA', 'LOCAÃ‡ÃƒO')",
                "AND COALESCE(canais_de_vendas, '') <> 'CANAIS INDIRETOS'",
                "AND COALESCE(escritorio_vendas, '') <> '1139'",
                f"AND tipo IN ({tipos_sql})",
                date_clause_chamados, limit_clause, ";"
            ])
            res_chamados = self.run_pipeline(query=q_chamados, target_table="chamados", conflict_column="chamado")
            results["chamados"] = res_chamados

            if res_chamados["status"] == "FAILED":
                raise Exception(f"Falha na tabela chamados: {res_chamados.get('error')}")

            sync_status_tracker["tables"]["chamados"] = {
                "status": "success", 
                "rows": res_chamados["total_rows"], 
                "seconds": res_chamados["elapsed_seconds"]
            }

            # -----------------------------------------------------------------
            # Etapa 2: Sync reincidentes (Voltas RRC)
            # -----------------------------------------------------------------
            self.update_progress(50, "Extraindo e gravando Reincidências (2/3)...", "Reincidências")
            sync_status_tracker["tables"]["reincidentes"]["status"] = "processing"

            if data_inicio and data_fim:
                logger.info(f"Removendo dados antigos de reincidentes do período {clean_inicio} a {clean_fim}...")
                del_rrc_all = " ".join([
                    "DELETE FROM public.reincidentes WHERE 1=1 AND ((encerramento_rrc >=", f"'{clean_inicio} 00:00:00'",
                    "AND encerramento_rrc <=", f"'{clean_fim} 23:59:59')",
                    "OR (encerramento_rrc IS NULL AND ft_rrc >=", f"'{clean_inicio} 00:00:00'", "AND ft_rrc <=", f"'{clean_fim} 23:59:59'));"
                ])
                self.postgres.execute_query(del_rrc_all)

            cols_reinc = """
                r.chamado_rrc, r.chamado_anterior, r.ft_rrc, r.ft_anterior, r.ct_anterior, r.ct_rrc,
                r.tecnico_nome_anterior, r.tecnico_nome_rrc, r.projeto_anterior, r.projeto_rrc,
                r.aplicado_peca_anterior, r.defeito_anterior, r.texto_encerrado_anterior, r.ocorrencia_chamado_anterior,
                r.defeito_rrc, r.texto_encerrado_rrc, r.texto_abertura_rrc, r.texto_abertura_anterior, r.ocorrencia_chamado_rrc,
                r.aplicado_peca_rrc, r.trocou_plm_anterior, r.trocou_plm_rrc, r.encerramento_anterior, r.encerramento_rrc,
                r.abertura_anterior, r.abertura_rrc, r.meses_rrc, r.classificacao, r.material_descricao_rrc, r.serie, r.segmento_rrc,
                r.encdesc_rrc, r.encdesc_anterio, r.prioritario, r.material_rrc, r.tipo_rrc, r.tipo_anterior,
                r.cliente_nome_rrc, r.cliente_uf_rrc, r.cliente_cidade_rrc,
                c.canais_de_vendas AS canais_de_vendas,
                c.tipo_equipamento AS equipamento
            """

            q_reincidentes = " ".join([
                "SELECT", cols_reinc.strip(),
                "FROM reincidentes r",
                "LEFT JOIN chamados c ON CAST(c.chamado AS STRING) = CAST(r.chamado_rrc AS STRING)",
                "WHERE r.chamado_rrc IS NOT NULL",
                "AND COALESCE(c.canais_de_vendas, '') <> 'CANAIS INDIRETOS'",
                "AND UPPER(COALESCE(c.tipo_equipamento, '')) NOT IN ('DIVERSOS', 'URNA', 'TRM1CIELO', 'TRM2CIELO', 'SMART HOME')",
                date_clause_rrc, self._reinc_business_rules("r.").strip(), limit_clause, ";"
            ])
            res_reincidentes = self.run_pipeline(
                query=q_reincidentes,
                target_table="reincidentes",
                conflict_column="chamado_anterior,chamado_rrc",
            )
            results["reincidentes"] = res_reincidentes

            if res_reincidentes["status"] == "FAILED":
                raise Exception(f"Falha na tabela reincidentes: {res_reincidentes.get('error')}")

            self.normalizar_cts_reincidentes()

            sync_status_tracker["tables"]["reincidentes"] = {
                "status": "success", 
                "rows": res_reincidentes["total_rows"], 
                "seconds": res_reincidentes["elapsed_seconds"]
            }

            # -----------------------------------------------------------------
            # Etapa 3: Sync pecas (Consumo de Peças)
            # -----------------------------------------------------------------
            self.update_progress(80, "Extraindo e gravando Peças (3/3)...", "Peças")
            sync_status_tracker["tables"]["pecas"]["status"] = "processing"

            if data_inicio and data_fim:
                logger.info(f"Removendo dados antigos de pecas do período {clean_inicio} a {clean_fim} e chamados de reincidência...")
                del_pecas_all = " ".join([
                    "DELETE FROM public.pecas WHERE 1=1", date_clause_ft_pg,
                    "OR chamado IN (SELECT chamado_anterior FROM public.reincidentes WHERE chamado_anterior IS NOT NULL AND UPPER(aplicado_peca_anterior) = 'SIM');"
                ])
                self.postgres.execute_query(del_pecas_all)

            cols_pecas = """
                chamado, ft, tecnico_nome, grupo_mercadoria_desc, grupo_mercadoria,
                cod_solic_desc, cod_aplic_desc, tipo_equipamento, acao
            """
            reinc_pecas_clause = "OR chamado IN (SELECT chamado_anterior FROM reincidentes WHERE chamado_anterior IS NOT NULL AND (UPPER(COALESCE(aplicado_peca_anterior, '')) = 'SIM'))"
            if date_clause_ft:
                where_pecas = f"WHERE chamado IS NOT NULL AND ( (1=1{date_clause_ft}) {reinc_pecas_clause} )"
            else:
                where_pecas = "WHERE chamado IS NOT NULL"

            q_pecas = " ".join(["SELECT", cols_pecas.strip(), "FROM pecas", where_pecas, limit_clause, ";"])
            res_pecas = self.run_pipeline(query=q_pecas, target_table="pecas")
            results["pecas"] = res_pecas

            if res_pecas["status"] == "FAILED":
                raise Exception(f"Falha na tabela pecas: {res_pecas.get('error')}")

            sync_status_tracker["tables"]["pecas"] = {
                "status": "success", 
                "rows": res_pecas["total_rows"], 
                "seconds": res_pecas["elapsed_seconds"]
            }

            # Normalização de subgrupo na tabela pecas
            self._normalizar_subgrupo_pecas()

            # -----------------------------------------------------------------
            # Etapa 4: Carga Incremental Automática em tb_chamado e tb_encerrados_rrc
            # -----------------------------------------------------------------
            self.update_progress(88, "Atualizando base operacional de chamados...", "Processamento")
            novos_tb = self.sincronizar_tb_chamados()

            self.update_progress(92, "Atualizando base de Encerrados RRC...", "Processamento")
            novos_enc = self.sincronizar_tb_encerrados_rrc(data_inicio, data_fim)

            # -----------------------------------------------------------------
            # Etapa 5: Recálculo Analítico Automático da Campanha
            # -----------------------------------------------------------------
            self.update_progress(96, "Recalculando apuração analítica da campanha...", "Cálculo Analítico")
            self.recalcular_indicadores_campanha()

            # -----------------------------------------------------------------
            # Conclusão com Sucesso
            # -----------------------------------------------------------------
            total_elapsed = round(time.time() - start_all_time, 2)
            total_rows_all = sum(res["total_rows"] for res in results.values())

            sync_status_tracker.update({
                "status": "success",
                "progress": 100,
                "step": "Sincronização concluída com sucesso! Todos os indicadores foram atualizados.",
                "current_table": None,
                "estimated_seconds_remaining": 0,
                "elapsed_seconds": total_elapsed,
                "total_rows": total_rows_all
            })

            return results

        except Exception as e:
            total_elapsed = round(time.time() - start_all_time, 2)
            err_msg = str(e)
            logger.error(f"Erro durante a sincronização completa: {err_msg}")
            
            sync_status_tracker.update({
                "status": "failed",
                "progress": 0,
                "step": f"Falha na sincronização: {err_msg}",
                "estimated_seconds_remaining": 0,
                "elapsed_seconds": total_elapsed,
                "error": err_msg
            })
            return results

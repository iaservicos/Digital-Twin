-- V4: Deduplica registros em public.reincidentes por (chamado_anterior, chamado_rrc)
-- e cria índice único permanente para impedir novas duplicações no ETL Databricks/Excel.

DELETE FROM public.reincidentes r
USING (
    SELECT ctid,
           ROW_NUMBER() OVER (
               PARTITION BY chamado_anterior, chamado_rrc
               ORDER BY (encerramento_rrc IS NOT NULL) DESC, ft_rrc DESC NULLS LAST, ctid DESC
           ) AS rn
    FROM public.reincidentes
    WHERE chamado_anterior IS NOT NULL AND chamado_rrc IS NOT NULL
) d
WHERE r.ctid = d.ctid
  AND d.rn > 1;

CREATE UNIQUE INDEX IF NOT EXISTS uq_reincidentes_par
    ON public.reincidentes (chamado_anterior, chamado_rrc);

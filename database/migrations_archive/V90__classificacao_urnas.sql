-- Migration V90: Classificação de chamados de Urnas Eletrônicas (TSE)
-- Urnas não são contabilizadas nas regras de pontuação da campanha Brilha+,
-- mas permanecem preservadas na base de dados e visíveis no Card 3 de histórico operacional.

UPDATE tb_chamado 
SET is_urna = (
    UPPER(COALESCE(equipamento, '')) LIKE '%URNA%' 
    OR UPPER(COALESCE(projeto, '')) IN ('H3-02956', 'H3-03509')
);

-- Garantir índice para otimização de consultas da campanha
CREATE INDEX IF NOT EXISTS idx_tb_chamado_is_urna ON tb_chamado(is_urna);

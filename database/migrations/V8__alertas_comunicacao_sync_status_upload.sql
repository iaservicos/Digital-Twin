-- =============================================================================
-- V8: Consolida no schema public as tabelas antes criadas em runtime
-- (alertas, comunicacao, sync status e progresso persistido de upload)
-- =============================================================================

CREATE TABLE IF NOT EXISTS public.tb_alerta (
    id_alerta SERIAL PRIMARY KEY,
    remetente_matricula VARCHAR(50) NOT NULL,
    remetente_nome VARCHAR(255) NOT NULL,
    remetente_role VARCHAR(50) NOT NULL,
    titulo VARCHAR(255) NOT NULL,
    mensagem TEXT NOT NULL,
    categoria VARCHAR(50) DEFAULT 'COMUNICADO',
    publico_alvo VARCHAR(50) NOT NULL,
    alvo_id VARCHAR(100),
    criado_em TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    expira_em TIMESTAMP WITH TIME ZONE
);

CREATE TABLE IF NOT EXISTS public.tb_alerta_leitura (
    id_leitura SERIAL PRIMARY KEY,
    id_alerta INT REFERENCES public.tb_alerta(id_alerta) ON DELETE CASCADE,
    matricula VARCHAR(50) NOT NULL,
    lido_em TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(id_alerta, matricula)
);

CREATE TABLE IF NOT EXISTS public.tb_comunicacao_suporte (
    id_ticket SERIAL PRIMARY KEY,
    autor_matricula VARCHAR(50) NOT NULL,
    autor_nome VARCHAR(255) NOT NULL,
    autor_role VARCHAR(50) NOT NULL,
    destinatario_tipo VARCHAR(50) NOT NULL,
    destinatario_id VARCHAR(50),
    assunto VARCHAR(255) NOT NULL,
    categoria VARCHAR(100) NOT NULL,
    mensagem TEXT NOT NULL,
    resposta TEXT,
    respondido_por VARCHAR(255),
    respondido_em TIMESTAMP WITH TIME ZONE,
    status VARCHAR(50) DEFAULT 'ABERTO',
    criado_em TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS public.tb_sync_status (
    id_sync INT PRIMARY KEY,
    status VARCHAR(50) NOT NULL DEFAULT 'idle',
    progresso INT NOT NULL DEFAULT 0,
    etapa VARCHAR(255) NOT NULL DEFAULT '',
    tabela_atual VARCHAR(100),
    total_linhas INT DEFAULT 0,
    tempo_segundos NUMERIC DEFAULT 0,
    estimated_seconds_remaining INT DEFAULT 0,
    erro TEXT,
    detalhes JSONB DEFAULT '{}'::jsonb,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS public.tb_upload_progress (
    task_id VARCHAR(64) PRIMARY KEY,
    status VARCHAR(32) NOT NULL DEFAULT 'queued',
    progress INT NOT NULL DEFAULT 0,
    message TEXT NOT NULL DEFAULT '',
    tipo_planilha VARCHAR(50),
    filename VARCHAR(255),
    criado_por VARCHAR(100),
    detalhes JSONB DEFAULT '{}'::jsonb,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

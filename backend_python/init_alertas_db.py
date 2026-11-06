import logging
from backend_python.core.database import get_db_cursor

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def init_tables():
    logger.info("Criando tabelas de alertas e comunicados...")
    with get_db_cursor(commit=True) as cur:
        cur.execute("""
        CREATE TABLE IF NOT EXISTS tb_alerta (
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

        CREATE TABLE IF NOT EXISTS tb_alerta_leitura (
            id_leitura SERIAL PRIMARY KEY,
            id_alerta INT REFERENCES tb_alerta(id_alerta) ON DELETE CASCADE,
            matricula VARCHAR(50) NOT NULL,
            lido_em TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(id_alerta, matricula)
        );

        CREATE TABLE IF NOT EXISTS tb_comunicacao_suporte (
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
        """)
        
        # Inserir alguns alertas de boas-vindas padrão se a tabela estiver vazia
        cur.execute("SELECT COUNT(*) AS total FROM tb_alerta;")
        row = cur.fetchone()
        if row and row["total"] == 0:
            cur.execute("""
            INSERT INTO tb_alerta (remetente_matricula, remetente_nome, remetente_role, titulo, mensagem, categoria, publico_alvo)
            VALUES 
            ('SISTEMA', 'Coordenação do Programa', 'MODERADOR', 'Bem-vindo ao Cockpit Digital Brilha+!', 'Acompanhe suas metas de SLA, Reincidência e Eficiência de Peças em tempo real com apuração oficial.', 'COMUNICADO', 'TODOS'),
            ('SISTEMA', 'Suporte Técnico', 'MODERADOR', 'Novo Canal de Atendimento e Centro de Ajuda', 'Tire suas dúvidas sobre pontuação diretamente com seu supervisor ou suporte através da Central de Ajuda.', 'OPERACIONAL', 'TODOS');
            """)
            logger.info("Alertas iniciais inseridos com sucesso.")
            
    logger.info("Tabelas de alertas e comunicados criadas/verificadas com sucesso!")

if __name__ == "__main__":
    init_tables()


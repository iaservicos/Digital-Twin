# 09 — Escalabilidade, Performance e FinOps

## 9.1 Perfil de carga

- Até **~300 usuários** (de 0 a 300 acessando por dia), predominantemente leitura (ranking e painéis).
- Cargas pesadas **esporádicas**, disparadas por moderador: sincronização com o Data Lake e upload de planilhas.
- Apuração mensal por campanha.

## 9.2 Estratégia de escalabilidade

| Camada | Estratégia |
|---|---|
| Interface | Conteúdo estático servido por nginx, com 2 réplicas |
| API | Escala **horizontal** (HPA por CPU, de 2 a 4 réplicas). Exige API *stateless* |
| Banco | Servidor PostgreSQL corporativo; ajuste de índices e de consultas antes de qualquer particionamento |
| Ingestão | Separar do atendimento (item 9.3) |

## 9.3 Limitações conhecidas e ações

| Limitação | Efeito | Ação |
|---|---|---|
| **Estado em memória:** o progresso de upload (`task_progress`) vive em dicionário do módulo, e o Uvicorn roda com `--workers 2` | Com mais de um processo ou réplica, a consulta de progresso pode cair em outro processo e não achar a tarefa | Persistir o progresso no PostgreSQL (como já é feito com `tb_sync_status` na sincronização) |
| **ETL no processo da API** (`BackgroundTasks`) | Carga pesada compete com o atendimento; reiniciar o pod interrompe a carga | Avaliar um componente de lote (`worker` ou `job`) com `cronjob.yaml` (agendamento em **UTC**) para as rotinas diária e semanal |
| **Pool de conexões** (`ThreadedConnectionPool`, `psycopg2`) | Dimensionamento hoje voltado ao *pooler* do Supabase | Redimensionar conforme o limite de conexões do servidor do DBA e o número de réplicas |
| **Consultas pesadas no painel** (SQL direto, sem cache) | Latência alta em períodos de maior volume | Medir (OpenTelemetry), indexar e, se necessário, cachear respostas de leitura de ranking |
| **Ranking idêntico para muitos usuários** | Recalcula a mesma consulta | Cache de curta duração por filtro (avaliar Redis corporativo ou cache em memória por réplica) |

## 9.4 Testes de carga

Ainda **não realizados**. Plano mínimo: 300 usuários simultâneos consultando ranking e painel, com uma sincronização incremental em paralelo; critério de aceite p95 < 500 ms nas consultas e nenhum erro 5xx. Os resultados calibram `requests`, `limits` e o HPA ([06](06-infraestrutura-implantacao.md)).

## 9.5 Cache e CDN

- Sem cache hoje. Se houver acesso pela internet, o Cloudflare serve o conteúdo estático e a interface usa *cache busting* nos arquivos versionados.
- Redis só se a medição justificar (padrão: Redis dentro do cluster com PVC, nunca Redis externo gerenciado em on-premises).

## 9.6 FinOps

| Prática | Aplicação |
|---|---|
| **Tags obrigatórias** em todos os recursos (`labels` do Kubernetes) | Já nos manifestos: `Environment` (`qa` ou `production`), `Team` (`servicos`), `Product` (`digitaltwin`) e `CostCenter` = `1145300` (centro de custo da área dona; padrão no `.gitlab-ci.yml`, e uma variável `COST_CENTER` do projeto prevalece) |
| **Budget mensal** com alertas em 80% e 100% | A definir com FinOps após o dimensionamento; hoje sem estimativa de custo (o *rate card* on-premises não foi levantado) |
| **Right-sizing** justificado | `requests` e `limits` iniciais conservadores, revisados após o teste de carga |
| **Quotas por namespace** (`ResourceQuota`) | Referência em `k8s/infra/resourcequota.yaml` (cobre o máximo do HPA mais o *rolling update*); **a pedir à Infra** junto do primeiro deploy |
| **Desligar ambientes fora do expediente** | QA com escala a zero fora do horário comercial (KEDA ou CronJob), se compatível com os testes |
| **Unit economics** | Custo por usuário ativo, a partir do custo mensal do namespace |
| **Aprovação de alto custo** | Recursos acima de R$ 5.000/mês exigem FinOps e comitê de arquitetura; não é o caso previsto |
| **Dashboard de custo** | Custo por componente e por equipe, com variação semanal (alerta de +20%) |

Os custos do app se resumem a CPU e memória no cluster, banco no servidor PostgreSQL compartilhado e eventual Cloudflare se houver acesso pela internet. **Não há custo de LLM, de Power Platform nem de nuvem pública.**

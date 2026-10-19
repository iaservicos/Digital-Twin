# 03 — Requisitos Arquiteturais

## 3.1 Requisitos funcionais principais

Derivados das rotas e telas existentes no código (detalhe em [04a](04a-catalogo-endpoints.md)).

| ID | Requisito | Módulo |
|---|---|---|
| RF01 | Autenticar usuários por matrícula e senha, com troca de senha no primeiro acesso | `auth` |
| RF02 | Vincular a matrícula do usuário ao seu cadastro de técnico (onboarding) | `auth` |
| RF03 | Exibir ranking nacional e regional | `dashboard` |
| RF04 | Exibir o painel do técnico: notas, SLA, perdas, reincidências, consumo de peças, chamados e histórico semanal | `dashboard` |
| RF05 | Cadastrar, alterar, inativar e excluir técnicos; redefinir senha; consultar supervisores e bases ATP | `tecnicos` |
| RF06 | Gerenciar campanhas (criar, ativar, encerrar) e regras de pontuação com suas faixas | `campanhas` |
| RF07 | Sincronizar dados do Data Lake (incremental, completa e por período) e acompanhar o progresso | `ingest` |
| RF08 | Recalcular a apuração da campanha ativa | `ingest` |
| RF09 | Receber planilhas operacionais (`BaseDL`, `Parts`, `Reincidencia`, `EncerradosRRC`) e acompanhar o processamento | `ingest` |
| RF10 | Registrar e auditar sessões de acesso (ping, encerramento, painel de auditoria para moderadores) | `auth`, `auditoria` |
| RF11 | Manter foto de perfil do usuário | `perfil` |
| RF12 | Restringir supervisores às bases ATP sob sua responsabilidade | `tecnicos` |

## 3.2 Requisitos não funcionais

"Estado atual" é o que o código faz hoje (verificado em 2026-10-15). "Alvo" é o requisito para QA e produção.

| Atributo | Alvo | Estado atual |
|---|---|---|
| **Segurança** | SSO Microsoft (Entra ID) com App Roles; JWT RS256; bcrypt custo ≥ 12; **toda rota autenticada e autorizada por perfil**, exceto login, health e version; rate limiting; secrets só por `APP_SECRETS` | Login local por matrícula e senha; JWT HS384; bcrypt custo 10; 45 de 51 operações exigem autenticação (públicas: login, `health`, `health/live`, `health/ready`, `version` e `session/end`); escopo por técnico validado no painel; limitação de tentativas só no login (em memória, com teto de chaves). Detalhe em [07](07-seguranca.md) |
| **Privacidade e conformidade** | LGPD: dados pessoais de colaboradores minimizados e protegidos; política de retenção definida; auditoria | CPF de técnicos persistido; sem política de retenção. Clientes são pessoas jurídicas |
| **Desempenho** | p95 < 500 ms nas consultas do painel e do ranking (baseline corporativo de alerta); sincronização em segundo plano sem degradar o atendimento | Não medido. Consultas diretas ao PostgreSQL; sem cache |
| **Escalabilidade** | Até ~300 usuários; API *stateless* escalável horizontalmente (2 réplicas no mínimo) | API usa estado em memória para progresso de sincronização e de upload; precisa ser persistido para suportar mais de uma réplica ([09](09-escalabilidade-performance-finops.md)) |
| **Disponibilidade** | Tier 2: parada de 1 hora tolerável. Meta proposta: 99% em horário comercial *(a validar com o dono do produto)* | Já existem `/health/live` e `/health/ready` (a verificação do banco ocorre no *readiness*) |
| **Resiliência** | Timeouts e *retry* nas chamadas externas; falha do Data Lake não derruba o atendimento | Timeout de conexão com o banco de 15 s; fallback de porta específico do Supabase |
| **Manutenibilidade** | Camadas claras, testes automatizados, lint no CI, dependências com versão fixa | Camadas `routes` → `services` → `connectors` → `core`; 1 módulo de testes; dependências com `>=` |
| **Observabilidade** | OpenTelemetry (traces, métricas, logs JSON com `trace_id`), dashboards e alertas de baseline | **Implementado no código**: traces e métricas OTLP (ativados quando há `OTEL_EXPORTER_OTLP_ENDPOINT`), logs JSON com `trace_id`, cabeçalho `X-Trace-Id` e erro 500 estruturado. Faltam liberar a rede até o collector, criar dashboards e alertas ([08](08-observabilidade.md)) |
| **Continuidade (DR)** | RPO e RTO por componente documentados; backup do banco; runbook de restore | Não documentado ([06](06-infraestrutura-implantacao.md), seção 6.8) |
| **Portabilidade** | Executar em Kubernetes corporativo (porta 8080, usuário não-root UID 1001, imagens UBI) | **Atende**: backend em `ubi9/python-312` e frontend em `ubi9/nginx-124`, UID 1001, porta 8080 |

## 3.3 Restrições técnicas

- **Stack corporativa:** FastAPI/Python e React/Vite aprovados; PostgreSQL 15+ como banco principal; Kubernetes como plataforma. Hospedagens fora do stack (Render, Vercel, Supabase) não são aceitas em QA e produção.
- **Contrato do primeiro deploy:** aplicação escuta em `0.0.0.0:8080`; segredos só por `APP_SECRETS`; banco entregue em 6 chaves `DB_*`; migrações executadas pela aplicação (Job ou `initContainer`).
- **Publicação interna por padrão;** exposição à internet exige WAF Cloudflare.
- **Sem IA/LLM:** as exigências específicas de apps de IA não se aplicam.
- **Dados reais só após a migração para o PostgreSQL corporativo** e a definição de retenção.

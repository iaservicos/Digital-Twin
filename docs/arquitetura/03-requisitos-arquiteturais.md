# 03 — Requisitos Arquiteturais

> Seção 3 de 10 (`padroes-arquitetura`).

## 3.1 Requisitos Funcionais Principais

1. **Autenticação e Perfil:** acesso por perfil (`PADRAO`, `SUPERVISOR`, `GERENTE`, `MODERADOR`), controle de sessão por inatividade (15 min), troca de foto de perfil e exibição de termos/onboarding.
2. **Apuração de Desempenho (Brilha+):** cálculo mensal por campanha e faixas parametrizáveis (SLA, Consumo de Peças, Reincidência e Perdas), com segregação por base ATP / UF / cidade e tratamento de regras operacionais (ex.: exclusão de smartphones/tablets no KPI de peças, orçamentos, RMDF conforme regra oficial).
3. **Painéis e Ranking:** visão individual (técnico), visão por bases vinculadas (supervisor), visão global de supervisão e leitura global de usuários (gerente), e gestão completa + exportação `.xlsx` (moderador).
4. **Ingestão de Dados:** sincronização incremental/completa/por etapa com Databricks (`datalake_prod.indicadores_servicos`) e upload manual de planilhas operacionais (`BaseDL`, `Parts`, `Reincidencia`, `EncerradosRRC`).
5. **Auditoria e Comunicação:** histórico de sessões (`tb_sessao_acesso`), log de correções manuais de chamados (`tb_chamado_correcao_log`), alertas/comunicações e chamados internos para a supervisão.

## 3.2 Requisitos Não-Funcionais

| Categoria | Requisito / Meta | Base / Política |
|---|---|---|
| **Segurança (Internet / PRD)** | Acesso `B` (internet pública) somente em PRD, com **Cloudflare WAF** (TLS *Full strict*, OWASP, rate limit 100/min em auth), justificativa + análise de risco SI e mapeamento de comunicações. **QA/DEV nunca expostos à internet.** | `Perímetro 6.3.1-4 / 6.3.1-5`, `DevSeg 6.1.ii / 6.1.v` |
| **Autenticação e Sessão** | **SSO Microsoft Entra ID** (OAuth 2.0 + PKCE + App Reg SPA) + MFA; sem sessões simultâneas; timeout de inatividade **15 min**; menor privilégio por App Roles. | `DevSeg 6.1.xiv / 6.3 / 6.7` |
| **Segredos e Cripto** | Zero segredos em código/frontend/ConfigMap; entrega via **VaultSecrets** (`APP_SECRETS`); **TLS ≥ 1.2** com certificado válido (sem autoassinado). | `DevSeg 6.3.1-2`, `Cripto 3.3 / 3.5` |
| **Privacidade / LGPD** | Mapeamento prévio no Cervello (Privacidade/DPO + base legal Jurídico); minimização de colunas de `tb_colaborador`; mascaramento obrigatório em DEV/QA (ou exceção formal). | `PDOC 30272` e `PDOC 68067` |
| **Performance** | Consultas de dashboard/ranking com **p95 < 500 ms**; cargas de ingestão assíncronas com acompanhamento de progresso persistido em banco. | `observabilidade-positivo` |
| **Disponibilidade e DR** | Tier 2 (parada de 1h tolerável). Alvo PostgreSQL: **RPO 15 min / RTO 2h** (a confirmar com DBA); teste DR trimestral. | `dr-backup-positivo` |
| **Observabilidade** | OpenTelemetry obrigatório (`grpc-collector-cjb-otel.positivo.corp:4317`), logs JSON estruturados com `trace_id`, métricas RED/USE e trilha auditável para SIEM. | `observabilidade-positivo`, `DevSeg 6.4` |
| **Escalabilidade** | API *stateless* (sem progresso de upload ou rate-limit críticos apenas em memória), escalonável horizontalmente (HPA 2–4 réplicas em PRD). | `k8s-positivo` |
| **Manutenibilidade** | Backend único (sem espelho Vercel), dependências Python com versão travada (`==`), migrations idempotentes no schema `public`, `ruff` + `pytest` + SAST no CI. | `gitlab-cicd-positivo`, `DevSeg 6.10.2` |

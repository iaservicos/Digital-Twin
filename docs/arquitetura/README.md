# Arquitetura — Digital Twin (Brilha+)

Documentação técnica oficial nas **10 seções obrigatórias** do padrão Positivo Tecnologia (`padroes-arquitetura`), mais o registro formal de exceções e o inventário de diagramas.

| Arquivo | Seção |
|---|---|
| [`00-excecoes.md`](./00-excecoes.md) | Exceções formais temporárias (`E01`–`E03`), correções obrigatórias sem exceção e pendências com terceiros |
| [`01-informacoes-projeto.md`](./01-informacoes-projeto.md) | Identificação, Tier 2, Fora do Escopo, Dentro do Escopo e partes interessadas |
| [`02-visao-geral.md`](./02-visao-geral.md) | Propósito, contexto de negócio, visão arquitetural e principais decisões |
| [`03-requisitos-arquiteturais.md`](./03-requisitos-arquiteturais.md) | Requisitos funcionais e não-funcionais (segurança internet, performance, LGPD, observabilidade) |
| [`04-arquitetura-software.md`](./04-arquitetura-software.md) | Estrutura real do código, arquitetura alvo unificada, contratos de dados e divergências com o `README.md` |
| [`05-qualidade-codigo.md`](./05-qualidade-codigo.md) | Padrões de código, lint, estratégia de testes e SAST |
| [`06-infraestrutura-implantacao.md`](./06-infraestrutura-implantacao.md) | Ambientes, K8s mono `ser-digitaltwin`, acesso B (Internet + Cloudflare WAF), mapeamento de comunicações, CI/CD e VaultSecrets |
| [`07-seguranca.md`](./07-seguranca.md) | Políticas PDOC da SI, SSO Entra ID, matriz de acesso (incluindo `GERENTE`), achados críticos atuais, OWASP Top 10 e LGPD |
| [`08-observabilidade.md`](./08-observabilidade.md) | OpenTelemetry, collector corporativo, RED/USE, logs JSON com `trace_id`, SIEM e privacidade de IP |
| [`09-escalabilidade-performance-finops.md`](./09-escalabilidade-performance-finops.md) | Perfil de carga, limitações em memória, FinOps (`CostCenter=1145300` *confirmar*) e **DR/Backup** (RPO/RTO) |
| [`10-evolucao-governanca.md`](./10-evolucao-governanca.md) | Roadmap por etapas, débitos técnicos, ADRs (`ADR-001` a `ADR-010`) e governança |

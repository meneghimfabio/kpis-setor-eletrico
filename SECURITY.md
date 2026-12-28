# Política de Segurança 🔐

A segurança da aplicação, dos pipelines de dados e da infraestrutura em nuvem é prioridade no **Painel do Setor Elétrico Brasileiro & Data Lakehouse ANEEL**.

---

## 📊 Escopo de Dados

Este projeto consome e consolida **exclusivamente dados abertos públicos e regulatórios** de órgãos oficiais brasileiros (ANEEL, ONS, CCEE, CVM e Banco Central do Brasil). **Nenhum dado pessoal (PII) ou dado privado de consumidores deve ser ingerido ou comitado neste repositório.**

---

## 🚨 Como Reportar uma Vulnerabilidade

Se você identificar uma vulnerabilidade de segurança, exposição indevida de credenciais ou falha de controle de acesso:

1. **Não abra uma Issue pública** detalhando como explorar a falha.
2. Utilize o recurso **Report a vulnerability** na aba **Security** do repositório GitHub (`https://github.com/meneghimfabio/kpis-setor-eletrico/security/advisories/new`) ou contate diretamente o mantenedor (`@meneghimfabio`).
3. Inclua, sempre que possível:
   - Descrição clara do problema e impacto potencial;
   - Passos mínimos para reprodução em ambiente local;
   - Sugestão de mitigação (se aplicável).

---

## 🛡️ Diretrizes Obrigatórias para Contribuidores

- **Zero segredos no Git:** Nunca comite arquivos `.env`, chaves de Service Account (`*.json`), tokens de API, chaves privadas (`*.key`, `*.pem`) ou credenciais de nuvem.
- **Isolamento de ambiente GCP:** Para testar pipelines de ingestão ou Dataform, utilize **o seu próprio projeto Google Cloud** configurado via variáveis de ambiente locais (`.env`).
- **Proteção de endpoints de escrita:** Em produção (Cloud Run), os endpoints `POST /api/v1/ingestion/*` operam em modo *fail-closed* e exigem autenticação via `INGESTION_API_KEY` (`X-Ingestion-Token`) ou token OIDC do Google Cloud Scheduler (`INGESTION_OIDC_AUDIENCE`).
- **Dependências e CI:** Pull Requests de forks são validados em pipelines sem acesso a segredos de produção.

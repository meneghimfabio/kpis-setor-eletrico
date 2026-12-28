# Passagem de Conhecimento (Handover Técnico) — Painel KPIs do Setor Elétrico & WeatherNext 3

**Repositório:** `kpis-setor-eletrico` (`main`)  
**Projeto Google Cloud:** `kpisetoreletrico` | **Região Principal:** `us-central1` | **Multi-região WeatherNext 3:** `US` (`kpisetoreletrico.weathernext_3`)  
**Bucket Bronze GCS:** `gs://kpisetoreletrico-datalake-bronze`  
**Status na Passagem:** Ondas 1, 2 e 3 implementadas, hidratadas no BigQuery ao vivo e validadas (**64/64** testes unitários aprovados, `oxlint` com 0 warnings/errors e `vite build` verde).

---

## 1. Resumo Executivo das Entregas (Ondas 1, 2 e 3)

| Onda | Escopo Implementado | Principais Artefatos | Evidências Verificadas em Produção (`kpisetoreletrico`) |
|---|---|---|---|
| **Onda 1** — Fundação Geoespacial & Radar Climático WeatherNext 3 | Extração *cross-region* do Analytics Hub (`US` ➔ Bronze GCS ➔ Silver `us-central1`), granularidade por conjunto (`dec_fec_conjuntos`) e município MMGD (`mmgd_municipios`), risco climático PRODIST (rajada 10m, chuva 24h/72h P90), geração MMGD P10/P50/P90, estresse térmico 5 km e unificação de alertas regulatórios + climáticos. | `brazil_geo_catalog.py`, `weathernext3_br_ingestor.py`, `routes_weather_radar.py`, `WeatherRadar.tsx`, `BrazilSubsystemsMap.tsx`, `AlertsCenter.tsx`, `dag_weathernext3_radar.py`, `test_weathernext3_wave1.py` | `aneel_silver.dec_fec_conjuntos` (**36.546** linhas; 11 distribuidoras; 1.732 conjuntos; 22 meses), `weathernext_silver.previsao_horaria_br` & `previsao_estacoes_5km_br`, `gold_kpis.kpi_clima_risco_distribuicao`, `kpi_clima_mmgd_carga_liquida` (**672** linhas) e `kpi_alertas_climaticos_preditivos`. |
| **Onda 2** — Modelos Físicos, Hidrologia & Agente SATI | Substituição de dados estáticos de Curtailment/GSF/ESS/Bandeiras por feeds reais ONS S3 / CKAN CCEE / ANEEL, usinas georreferenciadas SIGA, curvas físicas eólica 100m e UFV SSRD (P10/P50/P90), hidrologia D+7 por bacia e **Agente SATI** determinístico (`Decimal`) com stress-test climático P10/P50/P90 e fluxo SAP TRM *Maker-Checker* (`PARKED`). | `aneel_siga_ingestor.py`, `ons_hidrologia_bacias_ingestor.py`, `ccee_live_ingestor.py`, `ccee_guarantee_agent.py`, `routes_generation_hydro.py`, `routes_ccee.py`, `GenerationHydroSati.tsx`, `ddl_ccee_guarantees.sql`, `test_wave2_generation_hydro_sati.py` | `aneel_silver.usinas_siga_geo` (**5.000** usinas), `operacao_sin.ena_bacias_diario` (**478** linhas / 7 macro-bacias), `operacao_sin.balanco_geracao_fonte` (**124** linhas), `mercado_ccee.curtailment_renovaveis` (**6** registros), `weathernext_silver.previsao_horaria_br` (**6.216** linhas em **37 polos**), `gold_kpis.kpi_previsao_renovavel_curtailment` (**10** complexos), `kpi_hidrologia_bacias_weathernext` (**7** bacias), `kpi_sati_stress_climatico_referencia` (**4** subsistemas) e tabela `trm_ccee.ccee_guarantee_proposals`. |
| **Onda 3** — Copiloto C-Level Grounded (OKF + BigQuery ML) | Feature stores cronológicas (`is_eval`), 4 modelos nativos BigQuery ML (`LINEAR_REG` vs `BOOSTED_TREE_REGRESSOR` + `ML.GLOBAL_EXPLAIN`), especificação `TABLES_ONLY` + **12 Verified Queries** parametrizadas (*pre-flight* `< 500 GB` e label `ca-bq-job: true`), feixe OKF v0.2 (`72` conceitos) e **Copiloto C-Level** no backend/UI. | `pipelines/ml/bqml_climate_models.py`, `verified_queries.py`, `okf_copilot_agent.py`, `routes_copilot.py`, `ExecutiveCopilot.tsx`, `populate_knowledge_catalog.py`, `test_wave3_copilot_bqml_okf.py` | `bqml_dec_xgboost` (**R² = 0,8644**; Campeão DEC), `bqml_carga_liquida_linear_reg` (**R² = 0,9549**; Campeão Carga Líquida), **12/12 Verified Queries `PASSED`**, **72** conceitos OKF validados, smoke test Sul P90 retornando MCP SATI + estresse PVd/RAP e DEC BQML em 4 blocos. |

---

## 2. Arquitetura Ponta a Ponta (Medallion + BigQuery ML + Copiloto OKF)

```mermaid
flowchart LR
    subgraph SOURCES["Fontes Externas"]
        WN3["WeatherNext 3 Analytics Hub\n(kpisetoreletrico.weathernext_3 @ US)"]
        OPEN["Dados Abertos\nANEEL SIGA/PRODIST/MMGD/Bandeiras\nONS S3 ENA/Balanço/Curtailment\nCCEE PLD/GSF/ESS & CVM"]
    end

    subgraph GCS["Camada Bronze (GCS)"]
        BRZ["gs://kpisetoreletrico-datalake-bronze\n(Parquet / CSV / JSON)"]
    end

    subgraph BQ["BigQuery Corporativo (us-central1)"]
        SLV["Camada Silver\naneel_silver | operacao_sin\nmercado_ccee | weathernext_silver"]
        ML["Feature Stores & Modelos BQML\nml_models (LINEAR_REG & XGBOOST)"]
        GLD["Camada Gold (BI Engine Ready)\ngold_kpis.* (19 tabelas Analíticas + ML)\ntrm_ccee.ccee_guarantee_proposals"]
    end

    subgraph GOV["Governança & Semântica"]
        KC["Knowledge Catalog / Dataplex\n+ PK/FK NOT ENFORCED"]
        OKF["Feixe OKF v0.2 (72 conceitos)\n+ 12 Verified Queries (ca-bq-job: true)"]
    end

    subgraph APP["Aplicação FastAPI + React 19"]
        API["Backend FastAPI (backend/app/)\n+ Agente SATI (Decimal)\n+ Copiloto OKF (okf_copilot_agent.py)"]
        UI["Frontend SPA (frontend/src/)\nWeatherRadar | GenerationHydroSati\nExecutiveCopilot & BQML Lab"]
    end

    WN3 -->|"Extract <= 2.5 TB\ninit_time + ST_DWITHIN"| BRZ
    OPEN -->|"Ingestores Python\n(Cloud Scheduler / Composer)"| BRZ
    BRZ --> SLV
    SLV --> ML
    SLV --> GLD
    ML -->|"ML.EVALUATE / GLOBAL_EXPLAIN / PREDICT"| GLD
    GLD --> KC
    KC --> OKF
    GLD --> API
    OKF --> API
    API -->|"REST JSON"| UI
```

---

## 3. Inventário de Código, APIs, BigQuery ML & Orquestração

### 3.1 Backend & Agentes (`backend/`)
* **Entry-point e Config:** [backend/app/main.py](../backend/app/main.py), [backend/app/core/config.py](../backend/app/core/config.py), [backend/app/core/bigquery_client.py](../backend/app/core/bigquery_client.py) (`BigQueryManager` com overlay Gold ao vivo + fallback determinístico resiliente por domínio).
* **Agentes Especializados:**
  * [backend/agents/ccee_guarantee_agent.py](../backend/agents/ccee_guarantee_agent.py): `CCEEGuaranteeAgent.run_pre_market_cycle` e `run_climatic_stress_test` (aritmética `Decimal` estrita; pré-edita SAP `PARKED` apenas mediante solicitação explícita via [backend/integrations/sap_trm_apigee.py](../backend/integrations/sap_trm_apigee.py)).
  * [backend/agents/okf_copilot_agent.py](../backend/agents/okf_copilot_agent.py): `OkfKnowledgeIndex` + `OkfCopilotAgent` no padrão *"Investigate, then Report"*, com *Proactive Disambiguation*, roteamento seguro para Verified Queries (`ca-bq-job: true`) e resposta em 4 blocos C-Level.
* **Principais Rotas REST (`/api/v1`):**
  * **Radar WeatherNext 3** ([routes_weather_radar.py](../backend/app/api/routes_weather_radar.py)): `GET /weather-radar/overview`, `/distribution-risk`, `/mmgd-forecast`, `/alerts`.
  * **Geração, Hidrologia & SIGA** ([routes_generation_hydro.py](../backend/app/api/routes_generation_hydro.py)): `GET /generation-hydro/overview`, `/siga-plants`, `/hydro-basins`.
  * **CCEE & Agente SATI** ([routes_ccee.py](../backend/app/api/routes_ccee.py)): `GET /ccee/overview`, `GET /ccee/sati/reference`, `POST /ccee/sati/stress-test`.
  * **Copiloto C-Level & BQML** ([routes_copilot.py](../backend/app/api/routes_copilot.py)): `GET /copilot/ml-models/overview`, `GET /copilot/okf/catalog`, `POST /copilot/ask`.
  * **Alertas Unificados** ([routes_alerts.py](../backend/app/api/routes_alerts.py)): `GET /alerts/?origem=todos|regulatorio|climatico`.
  * **Ingestão & Retreino** ([routes_ingestion.py](../backend/app/api/routes_ingestion.py)): `GET /ingestion/datalake/status`, `/weathernext/status`, `/siga/status`, `/hidrologia-bacias/status`, `/bqml/status` e respectivos `POST /ingestion/datalake/*/run` protegidos por `verify_ingestion_token` (*fail-closed*).

### 3.2 Pipelines, ML & Governança (`pipelines/`)
* **Ingestores:** [brazil_geo_catalog.py](../pipelines/ingestion/brazil_geo_catalog.py) (37 polos: 15 distribuidoras + 4 subsistemas + 8 bacias + 10 complexos renováveis), [weathernext3_br_ingestor.py](../pipelines/ingestion/weathernext3_br_ingestor.py), [aneel_siga_ingestor.py](../pipelines/ingestion/aneel_siga_ingestor.py), [ons_hidrologia_bacias_ingestor.py](../pipelines/ingestion/ons_hidrologia_bacias_ingestor.py), [ccee_live_ingestor.py](../pipelines/ingestion/ccee_live_ingestor.py), [gcp_client.py](../pipelines/ingestion/gcp_client.py).
* **Transformações Gold & DDL:** [run_transformations.py](../pipelines/dataform/run_transformations.py) (15 modelos em `pipelines/dataform/definitions/gold/`), [ddl_ccee_guarantees.sql](../pipelines/sql/ddl_ccee_guarantees.sql).
* **BigQuery ML (`us-central1`):** [bqml_climate_models.py](../pipelines/ml/bqml_climate_models.py)
  * **Métricas Reais Observadas (`ML.EVALUATE`):**
    * `ml_models.bqml_dec_xgboost` (**Campeão `dec_clima`**): `MAE = 0.1231h` | `RMSE = 0.3081h` | `R² = 0.8644`
    * `ml_models.bqml_dec_linear_reg`: `MAE = 0.1779h` | `RMSE = 0.4003h` | `R² = 0.7709`
    * `ml_models.bqml_carga_liquida_linear_reg` (**Campeão `carga_liquida`**): `MAE = 2,268.64 MW` | `RMSE = 3,147.68 MW` | `R² = 0.9549`
    * `ml_models.bqml_carga_liquida_xgboost`: `MAE = 6,753.34 MW` | `RMSE = 8,335.34 MW` | `R² = 0.6838`
* **Governança OKF & Conversational Analytics:** [metadata_dictionary.py](../pipelines/governance/metadata_dictionary.py), [schema_constraints.sql](../pipelines/governance/schema_constraints.sql), [populate_knowledge_catalog.py](../pipelines/governance/populate_knowledge_catalog.py), [verified_queries.py](../pipelines/governance/verified_queries.py) (12 Verified Queries + `validate_verified_queries_preflight`) e feixe versionado em `pipelines/governance/okf_bundle/`.

### 3.3 Cloud Scheduler (`setup_cloud_scheduler.sh`) — 14 Jobs
Configurados em [setup_cloud_scheduler.sh](../pipelines/infrastructure/setup_cloud_scheduler.sh): além dos 10 jobs base das Sprints 1–3 (`aneel-*`, `ccee-mercado-diario`, `cvm-dre-financeiro`, `ons-sin-hidrologia-diario`), foram adicionados:
1. `weathernext3-radar-6h` (`0 */6 * * *`) ➔ `/api/v1/ingestion/datalake/weathernext/run`
2. `aneel-siga-semanal` (`0 3 * * 0`) ➔ `/api/v1/ingestion/datalake/siga/run`
3. `ons-bacias-diario` (`30 5 * * *`) ➔ `/api/v1/ingestion/datalake/hidrologia-bacias/run`
4. `bqml-models-retrain-semanal` (`0 4 * * 0`) ➔ `/api/v1/ingestion/datalake/bqml/run`

### 3.4 Frontend (`frontend/src/`)
* Novas páginas adicionadas em [Sidebar.tsx](../frontend/src/components/layout/Sidebar.tsx) e [App.tsx](../frontend/src/App.tsx):
  * [WeatherRadar.tsx](../frontend/src/pages/WeatherRadar.tsx) (`weather_radar`)
  * [GenerationHydroSati.tsx](../frontend/src/pages/GenerationHydroSati.tsx) (`generation_hydro_sati`)
  * [ExecutiveCopilot.tsx](../frontend/src/pages/ExecutiveCopilot.tsx) (`executive_copilot`)
* Tipos e cliente HTTP centralizados em [frontend/src/types/index.ts](../frontend/src/types/index.ts) e [frontend/src/services/api.ts](../frontend/src/services/api.ts).

---

## 4. Guia de Setup Local & Desenvolvimento

### 4.1 Variáveis de Ambiente (`.env.example`)
Copie `.env.example` para `.env` na raiz (nunca versione `.env`!). Variáveis principais:
* `GCP_PROJECT_ID=kpisetoreletrico`, `GCP_REGION=us-central1`, `GCS_BRONZE_BUCKET=kpisetoreletrico-datalake-bronze`
* `BIGQUERY_SILVER_DATASET=aneel_silver`, `BIGQUERY_GOLD_DATASET=gold_kpis`
* `WEATHERNEXT_SILVER_DATASET=weathernext_silver`, `WEATHERNEXT3_SOURCE_DATASET=kpisetoreletrico.weathernext_3`, `WEATHERNEXT3_MAX_BYTES_BILLED=2500000000000`
* `ENVIRONMENT=development` (em `production`, configure obrigatoriamente `INGESTION_API_KEY` e/ou `INGESTION_OIDC_AUDIENCE` + `INGESTION_OIDC_SERVICE_ACCOUNT`)

### 4.2 Autenticação GCP
Para executar pipelines contra o BigQuery/GCS ao vivo:
```bash
gcloud auth login
gcloud auth application-default login
gcloud config set project kpisetoreletrico
```

### 4.3 Subindo Backend e Frontend
```bash
# Backend (porta 8000)
./backend/venv/bin/python -m uvicorn app.main:app --app-dir backend --reload --host 127.0.0.1 --port 8000

# Frontend (em outro terminal, porta 5173 com proxy para :8000)
cd frontend && npm install && npm run dev
```

### 4.4 Suíte de Testes, Lint & Build (Validados na Entrega)
```bash
# Testes automatizados (64/64 aprovados em ~1.8s mesmo offline)
./backend/venv/bin/python -m unittest discover -s backend/tests -p "test_*.py" -v

# Lint React 19 & Build de Produção
cd frontend
npx oxlint src/pages/WeatherRadar.tsx src/pages/GenerationHydroSati.tsx src/pages/ExecutiveCopilot.tsx src/pages/CceeMarket.tsx src/App.tsx src/components/layout/Sidebar.tsx
npm run build
```
> **Nota:** O arquivo legado `frontend/src/pages/FinancialProret.tsx` possui um aviso/erro pré-existente de `oxlint` anterior às Ondas 1–3; ao validar alterações novas, rode `oxlint` direcionado aos arquivos modificados ou corrija `FinancialProret.tsx` em PR dedicado.

---

## 5. Runbook Operacional (Execução Ao Vivo)

```bash
# 1. Atualizar feeds ANEEL SIGA, ONS Bacias, CCEE Constrained-Off e WeatherNext 3 (168h)
./backend/venv/bin/python pipelines/ingestion/aneel_siga_ingestor.py
./backend/venv/bin/python pipelines/ingestion/ons_hidrologia_bacias_ingestor.py
./backend/venv/bin/python pipelines/ingestion/ccee_live_ingestor.py
WEATHERNEXT3_SOURCE_DATASET=kpisetoreletrico.weathernext_3 ./backend/venv/bin/python pipelines/ingestion/weathernext3_br_ingestor.py

# 2. Materializar todas as 15 tabelas da Camada Gold
./backend/venv/bin/python pipelines/dataform/run_transformations.py

# 3. Retreinar modelos BQML (use skip_existing_models=True para pular DEC XGBoost já treinado)
./backend/venv/bin/python pipelines/ml/bqml_climate_models.py

# 4. Republicar descrições no Knowledge Catalog e regenerar/validar feixe OKF v0.2
./backend/venv/bin/python pipelines/governance/populate_knowledge_catalog.py \
  --datasets gold_kpis,aneel_silver,mercado_ccee,operacao_sin,weathernext_silver,ml_models

# 5. Validar Pre-Flight das 12 Verified Queries (dry-run < 500 GB + execução real > 0 linhas)
./backend/venv/bin/python -c "from pipelines.governance.verified_queries import validate_verified_queries_preflight; print(validate_verified_queries_preflight())"
```

---

## 6. Decisões Arquiteturais, Segurança & Armadilhas Conhecidas

1. **Extração *Cross-Region* do WeatherNext 3 (`US` ➔ `us-central1`):**
   * BigQuery só ativa *partition pruning* no *dry-run* de `maximum_bytes_billed` (`2.5 TB` = `2500000000000` bytes) com **igualdade estrita** `init_time = TIMESTAMP('YYYY-MM-DD HH:MM:SS UTC')` + `EXISTS (SELECT 1 FROM UNNEST(t.forecast) AS f WHERE f.hours >= @horizon_hours)` + predicado explícito `OR ST_DWITHIN(...)` sobre coordenadas literais do catálogo.
   * Ao passar a lista de polos no `QueryJobConfig`, **use obrigatoriamente** `bigquery.ArrayQueryParameter("poles", "STRUCT", struct_items)` (sem `<...>` no tipo).
   * *Atenção FinOps:* Nunca eleve `WEATHERNEXT3_MAX_BYTES_BILLED` para mascarar *full table scan*; uma query saudável em 37 polos processa dezenas/centenas de MB.
2. **Performance do `BOOSTED_TREE_REGRESSOR` no BigQuery ML:**
   * `bqml_dec_xgboost` (36.546 linhas com `enable_global_explain=TRUE`) levou ~15m40s; já `bqml_carga_liquida_xgboost` com `max_iterations=12` e `max_tree_depth=4` manteve explicabilidade global e rodou dentro do ciclo previsto. Em janelas de teste rápidas, use `run_bqml_training_pipeline(skip_existing_models=True)`.
3. **Auth *Fail-Closed* e Zero SQL Livre:**
   * Todas as rotas `POST /api/v1/ingestion/datalake/*` usam `verify_ingestion_token` (retornam HTTP `503` se `ENVIRONMENT=production` sem chave/OIDC configurado e `401` para token inválido).
   * O Copiloto (`OkfCopilotAgent`) **nunca** monta SQL a partir de texto livre do usuário — ele faz roteamento determinístico para as 12 Verified Queries com `ScalarQueryParameter` e job label `ca-bq-job: true`.
4. **Cálculos Financeiros e *Maker-Checker* (SATI):**
   * Todo cálculo monetário MCP do SATI usa `decimal.Decimal` (`ROUND_HALF_UP`). O fluxo SAP TRM nunca contabiliza automaticamente (`POST`); cria apenas documento `PARKED` (`PENDING_APPROVAL`).
5. **Convenções Frontend & Testes Legados:**
   * `StatCard` aceita exclusivamente `{ title, value, unit?, statusText?, statusVariant?, subtitle?, icon? }` (nunca `status` ou `footer`).
   * Em React 19 + `oxlint`, evite `setState` síncrono dentro de `useEffect` (derive `loading` de `state.loadedKey !== requestKey`).
   * Ao editar `pipelines/infrastructure/setup_cloud_scheduler.sh`, preserve as strings literais `"10 Jobs do Cloud Scheduler"` e `"Jobs do Cloud Scheduler foram configurados com sucesso"` (validadas pelas suítes Sprint 2/3).

---

## 7. Backlog Prioritário (Próximos Passos Recomendados)

1. **Histórico Pareado Real (WeatherNext 3 × Ocorrências ANEEL):** Atualmente `feat_clima_dec_treino` combina histórico real do PRODIST por conjunto com o perfil meteorológico sazonal da rodada mais recente do WeatherNext 3. Recomenda-se acumular *snapshots* diários em `weathernext_silver` (`WRITE_APPEND` particionado por `init_time`) para treinar com vento/chuva históricos observados hora a hora por evento.
2. **Habilitar Vertex AI / BigQuery Generative AI & Conversational Analytics API:** Para habilitar funções `AI.FORECAST`, `AI.GENERATE` e publicação nativa no *Gemini Enterprise Agent Gallery*, ativar `aiplatform.googleapis.com` e `geminidataanalytics.googleapis.com` no projeto `kpisetoreletrico` e rodar `create_or_update` com `AGENT_SPEC` + `VERIFIED_QUERIES`.
3. **Persistência Real do SATI & SAP TRM Apigee:** Conectar [sap_trm_apigee.py](../backend/integrations/sap_trm_apigee.py) ao gateway Apigee corporativo via Secret Manager e persistir cada proposta gerada por `run_climatic_stress_test` em `kpisetoreletrico.trm_ccee.ccee_guarantee_proposals`.
4. **Otimização de Bundle Frontend:** O build atual gera chunk JS principal de ~848 kB; aplicar `React.lazy()` nas páginas (`WeatherRadar`, `GenerationHydroSati`, `ExecutiveCopilot`) para reduzir carregamento inicial.

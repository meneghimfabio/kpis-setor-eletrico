---
type: Table
title: Tabela kpi_bqml_previsao_carga_liquida
description: Previsão horária de carga líquida sistêmica via BigQuery ML XGBoost cruzando demanda, calor 5km e irradiância solar (P50 vs P90).
resource: bigquery:kpisetoreletrico.gold_kpis.kpi_bqml_previsao_carga_liquida
tags: [gold_kpis, kpi_bqml_previsao_carga_liquida, governado, producao]
status: stable
generated:
  by: agent/gcp_knowledge_catalog
  at: 2026-12-28T13:12:37Z
verified:
  by: human:engenharia.dados@empresa.com.br
  at: 2026-12-28T13:12:37Z
---

# Tabela: `kpi_bqml_previsao_carga_liquida`

**Dataset:** [gold_kpis](../datasets/gold_kpis.md)  
**Recurso:** `bigquery:kpisetoreletrico.gold_kpis.kpi_bqml_previsao_carga_liquida`

### Descrição Executiva
Previsão horária de carga líquida sistêmica via BigQuery ML XGBoost cruzando demanda, calor 5km e irradiância solar (P50 vs P90).

### Esquema e Dicionário de Dados
| Coluna | Descrição Semântica / Regulatória |
| :--- | :--- |
| `subsistema` | Subsistema do SIN (SE_CO, S, NE, N). |
| `forecast_time` | Timestamp UTC da previsão horária. |
| `lead_hours` | Horizonte de antecedência em horas. |
| `carga_liquida_p50_mw` | Carga líquida prevista no cenário mediano P50 (MW). |
| `carga_liquida_p90_mw` | Carga líquida prevista sob calor P90 e queda de geração solar MMGD P10 (MW). |
| `delta_carga_p90_mw` | Exposição adicional de carga líquida entre P90 e P50 (MW). |
| `temp_max_5km_p90_c` | Temperatura máxima a 5 km prevista no P90 (°C). |
| `irradiancia_p50_wm2` | Irradiância solar descendente P50 (W/m²). |
| `risco_rampa_critica` | Indicador booleano de rampa crítica de carga vespertina/noturna. |
| `init_time` | Timestamp de inicialização WeatherNext 3. |

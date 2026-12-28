---
type: Table
title: Tabela kpi_bqml_previsao_dec_clima
description: Inferência BigQuery ML XGBoost do impacto esperado de eventos WeatherNext 3 (P50 vs P90) no DEC mensal e compensações das distribuidoras.
resource: bigquery:kpisetoreletrico.gold_kpis.kpi_bqml_previsao_dec_clima
tags: [gold_kpis, kpi_bqml_previsao_dec_clima, governado, producao]
status: stable
generated:
  by: agent/gcp_knowledge_catalog
  at: 2026-12-28T13:12:37Z
verified:
  by: human:engenharia.dados@empresa.com.br
  at: 2026-12-28T13:12:37Z
---

# Tabela: `kpi_bqml_previsao_dec_clima`

**Dataset:** [gold_kpis](../datasets/gold_kpis.md)  
**Recurso:** `bigquery:kpisetoreletrico.gold_kpis.kpi_bqml_previsao_dec_clima`

### Descrição Executiva
Inferência BigQuery ML XGBoost do impacto esperado de eventos WeatherNext 3 (P50 vs P90) no DEC mensal e compensações das distribuidoras.

### Esquema e Dicionário de Dados
| Coluna | Descrição Semântica / Regulatória |
| :--- | :--- |
| `distribuidora` | Identificador padronizado da distribuidora. |
| `nome_concessionaria` | Nome completo da concessionária. |
| `sigla_uf` | Unidade Federativa de atuação. |
| `subsistema` | Subsistema do SIN (SE_CO, S, NE, N). |
| `vento_10m_p90_kmh` | Rajada máxima prevista a 10m no cenário P90 (km/h). |
| `chuva_72h_p90_mm` | Precipitação acumulada 72h prevista no cenário P90 (mm). |
| `dec_atual_horas` | DEC apurado histórico mais recente (horas). |
| `dec_limite_aneel_horas` | Limite anual regulatório homologado pela ANEEL (horas). |
| `dec_previsto_p50_horas` | DEC mensal previsto pelo modelo XGBoost no cenário P50 (horas). |
| `dec_previsto_p90_horas` | DEC mensal previsto pelo modelo XGBoost sob estresse P90 (horas). |
| `delta_dec_p90_horas` | Agravamento adicional de DEC atribuível ao cenário P90 vs P50 (horas). |
| `impacto_compensacao_p90_rs_mm` | Pressão financeira estimada de compensação ao consumidor (R$ MM). |
| `init_time` | Timestamp de inicialização da rodada WeatherNext 3. |

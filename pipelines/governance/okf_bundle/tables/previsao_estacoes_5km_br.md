---
type: Table
title: Tabela previsao_estacoes_5km_br
description: Previsão horária de alta resolução WeatherNext 3 (0.05° ~5 km) calibrada em estações para temperatura e ponto de orvalho.
resource: bigquery:kpisetoreletrico.weathernext_silver.previsao_estacoes_5km_br
tags: [weathernext_silver, previsao_estacoes_5km_br, governado, producao]
status: stable
generated:
  by: agent/gcp_knowledge_catalog
  at: 2026-12-28T13:12:37Z
verified:
  by: human:engenharia.dados@empresa.com.br
  at: 2026-12-28T13:12:37Z
---

# Tabela: `previsao_estacoes_5km_br`

**Dataset:** [weathernext_silver](../datasets/weathernext_silver.md)  
**Recurso:** `bigquery:kpisetoreletrico.weathernext_silver.previsao_estacoes_5km_br`

### Descrição Executiva
Previsão horária de alta resolução WeatherNext 3 (0.05° ~5 km) calibrada em estações para temperatura e ponto de orvalho.

### Esquema e Dicionário de Dados
| Coluna | Descrição Semântica / Regulatória |
| :--- | :--- |
| `polo_id` | Identificador do polo monitorado. |
| `subsistema` | Subsistema do SIN. |
| `init_time` | Timestamp UTC de inicialização. |
| `forecast_time` | Timestamp UTC da previsão. |
| `temp_5km_p90_c` | Temperatura do ar a 2 metros no percentil 90 (°C). |
| `orvalho_5km_p90_c` | Ponto de orvalho a 2 metros no percentil 90 (°C). |
| `indice_calor_5km_p90_c` | Sensação térmica / Índice de Calor derivado no P90 (°C). |

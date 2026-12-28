---
type: Table
title: Tabela previsao_horaria_br
description: Previsão horária probabilística WeatherNext 3 (0.1° ~11 km) para os polos elétricos do Brasil.
resource: bigquery:kpisetoreletrico.weathernext_silver.previsao_horaria_br
tags: [weathernext_silver, previsao_horaria_br, governado, producao]
status: stable
generated:
  by: agent/gcp_knowledge_catalog
  at: 2026-12-28T13:12:37Z
verified:
  by: human:engenharia.dados@empresa.com.br
  at: 2026-12-28T13:12:37Z
---

# Tabela: `previsao_horaria_br`

**Dataset:** [weathernext_silver](../datasets/weathernext_silver.md)  
**Recurso:** `bigquery:kpisetoreletrico.weathernext_silver.previsao_horaria_br`

### Descrição Executiva
Previsão horária probabilística WeatherNext 3 (0.1° ~11 km) para os polos elétricos do Brasil.

### Esquema e Dicionário de Dados
| Coluna | Descrição Semântica / Regulatória |
| :--- | :--- |
| `polo_id` | Identificador único do polo monitorado (distribuidora ou subsistema). |
| `distribuidora` | Código regulatório da distribuidora ou subsistema. |
| `subsistema` | Subsistema do SIN (SE_CO, S, NE, N). |
| `sigla_uf` | Unidade Federativa do polo. |
| `init_time` | Timestamp UTC de inicialização do modelo WeatherNext 3. |
| `forecast_time` | Timestamp UTC alvo da previsão. |
| `lead_hours` | Horizonte em horas à frente da inicialização (1 a 360). |
| `vento_10m_p90_kmh` | Velocidade do vento a 10 metros no percentil 90 (km/h). |
| `vento_100m_p90_kmh` | Velocidade do vento a 100 metros no percentil 90 (km/h). |
| `irradiancia_solar_p50_wm2` | Irradiância solar descendente mediana na superfície (W/m²). |
| `precipitacao_p90_mm` | Precipitação horária no percentil 90 (mm). |

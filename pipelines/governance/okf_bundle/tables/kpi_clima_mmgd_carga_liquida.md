---
type: Table
title: Tabela kpi_clima_mmgd_carga_liquida
description: Projeção horária probabilística de geração solar MMGD (P10/P50/P90) e estresse térmico 5km por subsistema.
resource: bigquery:kpisetoreletrico.gold_kpis.kpi_clima_mmgd_carga_liquida
tags: [gold_kpis, kpi_clima_mmgd_carga_liquida, governado, producao]
status: stable
generated:
  by: agent/gcp_knowledge_catalog
  at: 2026-12-28T13:12:37Z
verified:
  by: human:engenharia.dados@empresa.com.br
  at: 2026-12-28T13:12:37Z
---

# Tabela: `kpi_clima_mmgd_carga_liquida`

**Dataset:** [gold_kpis](../datasets/gold_kpis.md)  
**Recurso:** `bigquery:kpisetoreletrico.gold_kpis.kpi_clima_mmgd_carga_liquida`

### Descrição Executiva
Projeção horária probabilística de geração solar MMGD (P10/P50/P90) e estresse térmico 5km por subsistema.

### Esquema e Dicionário de Dados
| Coluna | Descrição Semântica / Regulatória |
| :--- | :--- |
| `subsistema` | Subsistema do SIN. |
| `forecast_time` | Timestamp UTC da previsão. |
| `lead_hours` | Horizonte em horas à frente. |
| `mmgd_geracao_p10_mw` | Geração solar MMGD prevista no cenário conservador P10 (MW). |
| `mmgd_geracao_p50_mw` | Geração solar MMGD prevista no cenário mediano P50 (MW). |
| `mmgd_geracao_p90_mw` | Geração solar MMGD prevista no cenário otimista P90 (MW). |
| `temp_max_5km_p90_c` | Temperatura máxima 5km prevista no P90 (°C). |
| `risco_rampa_vespertina` | Sinalizador de rampa crítica (calor >= 33.5°C entre 16h e 21h BRT). |

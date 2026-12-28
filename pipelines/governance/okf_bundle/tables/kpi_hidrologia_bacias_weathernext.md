---
type: Table
title: Tabela kpi_hidrologia_bacias_weathernext
description: Projeção hidrológica D+7 por bacia combinando ENA verificada ONS com precipitação WeatherNext 3.
resource: bigquery:kpisetoreletrico.gold_kpis.kpi_hidrologia_bacias_weathernext
tags: [gold_kpis, kpi_hidrologia_bacias_weathernext, governado, producao]
status: stable
generated:
  by: agent/gcp_knowledge_catalog
  at: 2026-12-28T13:12:37Z
verified:
  by: human:engenharia.dados@empresa.com.br
  at: 2026-12-28T13:12:37Z
---

# Tabela: `kpi_hidrologia_bacias_weathernext`

**Dataset:** [gold_kpis](../datasets/gold_kpis.md)  
**Recurso:** `bigquery:kpisetoreletrico.gold_kpis.kpi_hidrologia_bacias_weathernext`

### Descrição Executiva
Projeção hidrológica D+7 por bacia combinando ENA verificada ONS com precipitação WeatherNext 3.

### Esquema e Dicionário de Dados
| Coluna | Descrição Semântica / Regulatória |
| :--- | :--- |
| `bacia_id` | Identificador canônico da bacia. |
| `nom_bacia` | Nome da bacia hidrográfica. |
| `ena_atual_pct_mlt` | ENA verificada atual (% MLT). |
| `chuva_168h_p90_mm` | Precipitação acumulada prevista em 7 dias no P90 (mm). |
| `ena_projetada_d7_p50_pct_mlt` | ENA projetada para D+7 no cenário P50 (% MLT). |
| `tendencia_hidrologica` | Recuperação, Estável ou Depleção. |

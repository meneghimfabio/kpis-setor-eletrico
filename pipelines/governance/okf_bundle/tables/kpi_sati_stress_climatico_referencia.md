---
type: Table
title: Tabela kpi_sati_stress_climatico_referencia
description: Multiplicadores climáticos por subsistema para stress-test determinístico de garantias CCEE no Agente SATI.
resource: bigquery:kpisetoreletrico.gold_kpis.kpi_sati_stress_climatico_referencia
tags: [gold_kpis, kpi_sati_stress_climatico_referencia, governado, producao]
status: stable
generated:
  by: agent/gcp_knowledge_catalog
  at: 2026-12-28T13:12:37Z
verified:
  by: human:engenharia.dados@empresa.com.br
  at: 2026-12-28T13:12:37Z
---

# Tabela: `kpi_sati_stress_climatico_referencia`

**Dataset:** [gold_kpis](../datasets/gold_kpis.md)  
**Recurso:** `bigquery:kpisetoreletrico.gold_kpis.kpi_sati_stress_climatico_referencia`

### Descrição Executiva
Multiplicadores climáticos por subsistema para stress-test determinístico de garantias CCEE no Agente SATI.

### Esquema e Dicionário de Dados
| Coluna | Descrição Semântica / Regulatória |
| :--- | :--- |
| `subsistema` | Subsistema do SIN. |
| `pld_base_rs_mwh` | PLD de referência atual (R$/MWh). |
| `temp_max_5km_p90_c` | Pico térmico 5 km previsto no P90 (°C). |
| `fator_carga_p90` | Multiplicador de carga sob onda de calor P90. |
| `fator_pld_p90` | Multiplicador de estresse de PLD no cenário P90. |

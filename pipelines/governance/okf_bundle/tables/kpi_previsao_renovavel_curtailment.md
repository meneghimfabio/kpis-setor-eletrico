---
type: Table
title: Tabela kpi_previsao_renovavel_curtailment
description: Previsão física horária P10/P50/P90 de geração eólica/solar por complexo SIGA e exposição ao curtailment ONS.
resource: bigquery:kpisetoreletrico.gold_kpis.kpi_previsao_renovavel_curtailment
tags: [gold_kpis, kpi_previsao_renovavel_curtailment, governado, producao]
status: stable
generated:
  by: agent/gcp_knowledge_catalog
  at: 2026-12-28T13:12:37Z
verified:
  by: human:engenharia.dados@empresa.com.br
  at: 2026-12-28T13:12:37Z
---

# Tabela: `kpi_previsao_renovavel_curtailment`

**Dataset:** [gold_kpis](../datasets/gold_kpis.md)  
**Recurso:** `bigquery:kpisetoreletrico.gold_kpis.kpi_previsao_renovavel_curtailment`

### Descrição Executiva
Previsão física horária P10/P50/P90 de geração eólica/solar por complexo SIGA e exposição ao curtailment ONS.

### Esquema e Dicionário de Dados
| Coluna | Descrição Semântica / Regulatória |
| :--- | :--- |
| `complexo_id` | Identificador do complexo eólico ou solar. |
| `nome` | Nome do complexo renovável. |
| `fonte` | EOL ou UFV. |
| `subsistema` | Subsistema do SIN. |
| `geracao_media_p50_mw` | Geração média esperada P50 no horizonte 72h (MW). |
| `geracao_pico_p90_mw` | Geração de pico no percentil P90 (MW). |
| `curtailment_previsto_pct` | Percentual de corte estimado por saturação de escoamento (%). |
| `cod_razao_predominante` | Razão ONS predominante: REL, CNF ou ENE. |
| `receita_em_risco_rs_mil_dia` | Receita diária em risco valorada ao PLD (R$ mil/dia). |

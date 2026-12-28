---
type: Attested Computation
title: Distribuidoras com Maior Agravamento P90 de DEC Previsto pelo BigQuery ML
description: Consulta atestada de referência para `kpi_bqml_previsao_dec_clima`.
tags: [golden-query, kpi_bqml_previsao_dec_clima, gold_kpis]
status: stable
runtime: bigquery
generated:
  by: agent/gcp_knowledge_catalog
  at: 2026-12-28T13:12:37Z
verified:
  by: human:diretoria.regulatoria@empresa.com.br
  at: 2026-12-28T13:12:37Z
---

# Distribuidoras com Maior Agravamento P90 de DEC Previsto pelo BigQuery ML

Esta consulta SQL é certificada como a forma padrão e otimizada de responder perguntas executivas sobre `kpi_bqml_previsao_dec_clima`:

```sql
SELECT distribuidora, nome_concessionaria, subsistema, dec_previsto_p50_horas, dec_previsto_p90_horas, delta_dec_p90_horas, impacto_compensacao_p90_rs_mm FROM `kpisetoreletrico.gold_kpis.kpi_bqml_previsao_dec_clima` ORDER BY delta_dec_p90_horas DESC LIMIT 10
```

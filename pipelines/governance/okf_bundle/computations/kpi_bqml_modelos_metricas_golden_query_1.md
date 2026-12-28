---
type: Attested Computation
title: Comparativo de Performance dos Modelos BigQuery ML (Linear vs XGBoost)
description: Consulta atestada de referência para `kpi_bqml_modelos_metricas`.
tags: [golden-query, kpi_bqml_modelos_metricas, gold_kpis]
status: stable
runtime: bigquery
generated:
  by: agent/gcp_knowledge_catalog
  at: 2026-12-28T13:12:37Z
verified:
  by: human:diretoria.regulatoria@empresa.com.br
  at: 2026-12-28T13:12:37Z
---

# Comparativo de Performance dos Modelos BigQuery ML (Linear vs XGBoost)

Esta consulta SQL é certificada como a forma padrão e otimizada de responder perguntas executivas sobre `kpi_bqml_modelos_metricas`:

```sql
SELECT model_name, target_domain, model_type, mean_absolute_error, root_mean_squared_error, r2_score, is_champion FROM `kpisetoreletrico.gold_kpis.kpi_bqml_modelos_metricas` ORDER BY target_domain ASC, root_mean_squared_error ASC
```

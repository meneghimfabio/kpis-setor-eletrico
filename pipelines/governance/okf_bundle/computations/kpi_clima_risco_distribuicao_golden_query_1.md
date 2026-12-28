---
type: Attested Computation
title: Distribuidoras com Maior Risco Climático de DEC nas Próximas 72h
description: Consulta atestada de referência para `kpi_clima_risco_distribuicao`.
tags: [golden-query, kpi_clima_risco_distribuicao, gold_kpis]
status: stable
runtime: bigquery
generated:
  by: agent/gcp_knowledge_catalog
  at: 2026-12-28T13:12:37Z
verified:
  by: human:diretoria.regulatoria@empresa.com.br
  at: 2026-12-28T13:12:37Z
---

# Distribuidoras com Maior Risco Climático de DEC nas Próximas 72h

Esta consulta SQL é certificada como a forma padrão e otimizada de responder perguntas executivas sobre `kpi_clima_risco_distribuicao`:

```sql
SELECT distribuidora, sigla_uf, vento_10m_pico_p90_kmh, chuva_acum_72h_p90_mm, indice_risco_climatico, exposicao_dec_adicional_horas FROM `kpisetoreletrico.gold_kpis.kpi_clima_risco_distribuicao` ORDER BY indice_risco_climatico DESC LIMIT 10
```

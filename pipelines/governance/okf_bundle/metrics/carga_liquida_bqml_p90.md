---
type: Metric
title: Carga Líquida sob Estresse Térmico e Nuvem P90 (BigQuery ML)
description: Demanda líquida sistêmica descontada da geração fotovoltaica MMGD quando há simultaneidade de onda de calor P90 e cobertura de nuvens P10.
tags: [metrica-regulatoria, ons-/-aneel-mmgd-/-bqml]
status: stable
generated:
  by: agent/gcp_knowledge_catalog
  at: 2026-12-28T13:12:37Z
verified:
  by: process:regulacao-setorial
  at: 2026-12-28T13:12:37Z
---

# Métrica: Carga Líquida sob Estresse Térmico e Nuvem P90 (BigQuery ML)

- **Regulador / Norma:** ONS / ANEEL MMGD / BQML
- **Unidade de Medida:** `Megawatts (MW)`
- **Fórmula de Cálculo:** `ML.PREDICT(bqml_carga_liquida_xgboost, temp_P90, irr_P10)`

### Definição Regulatória
Demanda líquida sistêmica descontada da geração fotovoltaica MMGD quando há simultaneidade de onda de calor P90 e cobertura de nuvens P10.

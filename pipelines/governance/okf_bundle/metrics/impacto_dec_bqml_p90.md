---
type: Metric
title: Agravamento Climático de DEC P90 (BigQuery ML XGBoost)
description: Estimativa não-linear aprendida via Gradient Boosted Trees do acréscimo de duração de interrupções em eventos de vento e chuva P90.
tags: [metrica-regulatoria, aneel-prodist-/-bqml]
status: stable
generated:
  by: agent/gcp_knowledge_catalog
  at: 2026-12-28T13:12:37Z
verified:
  by: process:regulacao-setorial
  at: 2026-12-28T13:12:37Z
---

# Métrica: Agravamento Climático de DEC P90 (BigQuery ML XGBoost)

- **Regulador / Norma:** ANEEL PRODIST / BQML
- **Unidade de Medida:** `Horas`
- **Fórmula de Cálculo:** `ML.PREDICT(bqml_dec_xgboost, P90) - ML.PREDICT(bqml_dec_xgboost, P50)`

### Definição Regulatória
Estimativa não-linear aprendida via Gradient Boosted Trees do acréscimo de duração de interrupções em eventos de vento e chuva P90.

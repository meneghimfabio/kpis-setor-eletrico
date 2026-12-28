---
type: Metric
title: Geração Solar MMGD Prevista (P10/P50/P90)
description: Estimativa física horária de geração distribuída fotovoltaica baseada em irradiância solar descendente probabilística.
tags: [metrica-regulatoria, aneel-sisgd-/-weathernext-3]
status: stable
generated:
  by: agent/gcp_knowledge_catalog
  at: 2026-12-28T13:12:37Z
verified:
  by: process:regulacao-setorial
  at: 2026-12-28T13:12:37Z
---

# Métrica: Geração Solar MMGD Prevista (P10/P50/P90)

- **Regulador / Norma:** ANEEL SISGD / WeatherNext 3
- **Unidade de Medida:** `Megawatts (MW)`
- **Fórmula de Cálculo:** `potencia_instalada_mw * (irradiancia_solar_wm2 / 1000.0) * 0.78`

### Definição Regulatória
Estimativa física horária de geração distribuída fotovoltaica baseada em irradiância solar descendente probabilística.

---
type: Metric
title: Índice de Risco Climático PRODIST (WeatherNext 3)
description: Indicador preditivo que combina exposição meteorológica extrema (P90) com a folga regulatória de DEC da distribuidora.
tags: [metrica-regulatoria, aneel-/-weathernext-3]
status: stable
generated:
  by: agent/gcp_knowledge_catalog
  at: 2026-12-28T13:12:37Z
verified:
  by: process:regulacao-setorial
  at: 2026-12-28T13:12:37Z
---

# Métrica: Índice de Risco Climático PRODIST (WeatherNext 3)

- **Regulador / Norma:** ANEEL / WeatherNext 3
- **Unidade de Medida:** `Score (0 a 100)`
- **Fórmula de Cálculo:** `MIN(100, severidade_vento_10m_p90 + severidade_chuva_24h_72h_p90 + vulnerabilidade_dec_aneel)`

### Definição Regulatória
Indicador preditivo que combina exposição meteorológica extrema (P90) com a folga regulatória de DEC da distribuidora.

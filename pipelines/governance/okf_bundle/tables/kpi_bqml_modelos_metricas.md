---
type: Table
title: Tabela kpi_bqml_modelos_metricas
description: Avaliação comparativa out-of-time (Linear Regression vs XGBoost) dos modelos BigQuery ML de impacto climático no DEC e carga líquida.
resource: bigquery:kpisetoreletrico.gold_kpis.kpi_bqml_modelos_metricas
tags: [gold_kpis, kpi_bqml_modelos_metricas, governado, producao]
status: stable
generated:
  by: agent/gcp_knowledge_catalog
  at: 2026-12-28T13:12:37Z
verified:
  by: human:engenharia.dados@empresa.com.br
  at: 2026-12-28T13:12:37Z
---

# Tabela: `kpi_bqml_modelos_metricas`

**Dataset:** [gold_kpis](../datasets/gold_kpis.md)  
**Recurso:** `bigquery:kpisetoreletrico.gold_kpis.kpi_bqml_modelos_metricas`

### Descrição Executiva
Avaliação comparativa out-of-time (Linear Regression vs XGBoost) dos modelos BigQuery ML de impacto climático no DEC e carga líquida.

### Esquema e Dicionário de Dados
| Coluna | Descrição Semântica / Regulatória |
| :--- | :--- |
| `model_name` | Nome único do modelo treinado no dataset ml_models. |
| `target_domain` | Domínio alvo do modelo: dec_clima ou carga_liquida. |
| `model_type` | Algoritmo BigQuery ML (LINEAR_REG ou BOOSTED_TREE_REGRESSOR). |
| `mean_absolute_error` | Erro médio absoluto (MAE) na amostra de validação cronológica. |
| `root_mean_squared_error` | Raiz do erro quadrático médio (RMSE) para seleção do campeão. |
| `r2_score` | Coeficiente de determinação (R²) na validação cronológica. |
| `median_absolute_error` | Mediana do erro absoluto (MedAE) na validação. |
| `is_champion` | Indica se o modelo venceu a comparação no respectivo domínio. |
| `trained_at` | Timestamp UTC do último retreinamento. |

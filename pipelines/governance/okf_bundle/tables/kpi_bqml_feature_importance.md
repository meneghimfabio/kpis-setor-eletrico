---
type: Table
title: Tabela kpi_bqml_feature_importance
description: Atribuições globais (Explainable AI / ML.GLOBAL_EXPLAIN) das variáveis climáticas e operacionais nos modelos XGBoost.
resource: bigquery:kpisetoreletrico.gold_kpis.kpi_bqml_feature_importance
tags: [gold_kpis, kpi_bqml_feature_importance, governado, producao]
status: stable
generated:
  by: agent/gcp_knowledge_catalog
  at: 2026-12-28T13:12:37Z
verified:
  by: human:engenharia.dados@empresa.com.br
  at: 2026-12-28T13:12:37Z
---

# Tabela: `kpi_bqml_feature_importance`

**Dataset:** [gold_kpis](../datasets/gold_kpis.md)  
**Recurso:** `bigquery:kpisetoreletrico.gold_kpis.kpi_bqml_feature_importance`

### Descrição Executiva
Atribuições globais (Explainable AI / ML.GLOBAL_EXPLAIN) das variáveis climáticas e operacionais nos modelos XGBoost.

### Esquema e Dicionário de Dados
| Coluna | Descrição Semântica / Regulatória |
| :--- | :--- |
| `model_name` | Nome do modelo XGBoost explicado. |
| `target_domain` | Domínio alvo (dec_clima ou carga_liquida). |
| `feature` | Nome da feature climática ou regulatória explicativa. |
| `attribution` | Magnitude média da contribuição da feature na predição. |
| `rank_importancia` | Ranking decrescente de relevância dentro do modelo. |

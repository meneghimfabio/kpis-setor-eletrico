---
type: Table
title: Tabela ena_bacias_diario
description: Energia Natural Afluente (ENA) diária verificada por Bacia Hidrográfica no ONS.
resource: bigquery:kpisetoreletrico.operacao_sin.ena_bacias_diario
tags: [operacao_sin, ena_bacias_diario, governado, producao]
status: stable
generated:
  by: agent/gcp_knowledge_catalog
  at: 2026-12-28T13:12:37Z
verified:
  by: human:engenharia.dados@empresa.com.br
  at: 2026-12-28T13:12:37Z
---

# Tabela: `ena_bacias_diario`

**Dataset:** [operacao_sin](../datasets/operacao_sin.md)  
**Recurso:** `bigquery:kpisetoreletrico.operacao_sin.ena_bacias_diario`

### Descrição Executiva
Energia Natural Afluente (ENA) diária verificada por Bacia Hidrográfica no ONS.

### Esquema e Dicionário de Dados
| Coluna | Descrição Semântica / Regulatória |
| :--- | :--- |
| `data_referencia` | Data da medição diária da ENA. |
| `bacia_id` | Identificador canônico da bacia hidrográfica. |
| `nom_bacia` | Nome oficial da bacia hidrográfica. |
| `subsistema` | Subsistema predominante do SIN. |
| `ena_mwmed` | Energia Natural Afluente em MW médios. |
| `ena_percentual_mlt` | Percentual da Média de Longo Termo histórica (% MLT). |

---
type: Table
title: Tabela kpi_alertas_climaticos_preditivos
description: Alertas preditivos unificados WeatherNext 3 integráveis ao Centro de Alertas regulatório.
resource: bigquery:kpisetoreletrico.gold_kpis.kpi_alertas_climaticos_preditivos
tags: [gold_kpis, kpi_alertas_climaticos_preditivos, governado, producao]
status: stable
generated:
  by: agent/gcp_knowledge_catalog
  at: 2026-12-28T13:12:37Z
verified:
  by: human:engenharia.dados@empresa.com.br
  at: 2026-12-28T13:12:37Z
---

# Tabela: `kpi_alertas_climaticos_preditivos`

**Dataset:** [gold_kpis](../datasets/gold_kpis.md)  
**Recurso:** `bigquery:kpisetoreletrico.gold_kpis.kpi_alertas_climaticos_preditivos`

### Descrição Executiva
Alertas preditivos unificados WeatherNext 3 integráveis ao Centro de Alertas regulatório.

### Esquema e Dicionário de Dados
| Coluna | Descrição Semântica / Regulatória |
| :--- | :--- |
| `id` | Identificador único do alerta preditivo (ALT-WN3-*). |
| `nivel` | Severidade: critico, alerta ou info. |
| `modulo` | Módulo setorial impactado. |
| `titulo` | Título executivo do alerta. |
| `descricao` | Detalhamento quantitativo de impacto climático e regulatório. |
| `origem` | Origem fixa 'climatico'. |
| `horizonte_horas` | Horizonte da previsão (horas). |

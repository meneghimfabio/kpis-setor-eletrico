---
type: Table
title: Tabela kpi_clima_risco_distribuicao
description: Matriz preditiva de Storm Readiness cruzando WeatherNext 3 (P90) com metas de DEC/FEC do PRODIST Módulo 8.
resource: bigquery:kpisetoreletrico.gold_kpis.kpi_clima_risco_distribuicao
tags: [gold_kpis, kpi_clima_risco_distribuicao, governado, producao]
status: stable
generated:
  by: agent/gcp_knowledge_catalog
  at: 2026-12-28T13:12:37Z
verified:
  by: human:engenharia.dados@empresa.com.br
  at: 2026-12-28T13:12:37Z
---

# Tabela: `kpi_clima_risco_distribuicao`

**Dataset:** [gold_kpis](../datasets/gold_kpis.md)  
**Recurso:** `bigquery:kpisetoreletrico.gold_kpis.kpi_clima_risco_distribuicao`

### Descrição Executiva
Matriz preditiva de Storm Readiness cruzando WeatherNext 3 (P90) com metas de DEC/FEC do PRODIST Módulo 8.

### Esquema e Dicionário de Dados
| Coluna | Descrição Semântica / Regulatória |
| :--- | :--- |
| `distribuidora` | Chave regulatória da distribuidora. |
| `nome_concessionaria` | Nome comercial da concessionária. |
| `sigla_uf` | Unidade Federativa principal. |
| `subsistema` | Subsistema do SIN. |
| `conjuntos_em_pressao` | Quantidade de conjuntos elétricos operando >= 90% da meta de DEC. |
| `dec_apurado_horas` | DEC apurado recente (horas). |
| `dec_limite_aneel_horas` | Meta regulatória anual de DEC (horas). |
| `vento_10m_pico_p90_kmh` | Maior rajada prevista a 10m no horizonte 72h (P90 km/h). |
| `chuva_acum_24h_p90_mm` | Chuva acumulada em 24h no percentil 90 (mm). |
| `chuva_acum_72h_p90_mm` | Chuva acumulada em 72h no percentil 90 (mm). |
| `indice_risco_climatico` | Score composto de risco climático-regulatório (0 a 100). |
| `nivel_alerta` | Classificação preditiva: critico, alerta ou normal. |
| `exposicao_dec_adicional_horas` | Exposição estimada de acréscimo ao DEC caso o evento P90 ocorra (horas). |
| `impacto_componente_q_estimado_pct` | Pressão estimada sobre o Componente Q tarifário (%). |

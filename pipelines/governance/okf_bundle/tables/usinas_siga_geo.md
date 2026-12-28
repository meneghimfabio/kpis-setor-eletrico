---
type: Table
title: Tabela usinas_siga_geo
description: Parque gerador brasileiro georreferenciado em operação comercial extraído do SIGA/ANEEL.
resource: bigquery:kpisetoreletrico.aneel_silver.usinas_siga_geo
tags: [aneel_silver, usinas_siga_geo, governado, producao]
status: stable
generated:
  by: agent/gcp_knowledge_catalog
  at: 2026-12-28T13:12:37Z
verified:
  by: human:engenharia.dados@empresa.com.br
  at: 2026-12-28T13:12:37Z
---

# Tabela: `usinas_siga_geo`

**Dataset:** [aneel_silver](../datasets/aneel_silver.md)  
**Recurso:** `bigquery:kpisetoreletrico.aneel_silver.usinas_siga_geo`

### Descrição Executiva
Parque gerador brasileiro georreferenciado em operação comercial extraído do SIGA/ANEEL.

### Esquema e Dicionário de Dados
| Coluna | Descrição Semântica / Regulatória |
| :--- | :--- |
| `data_referencia` | Data de extração da base SIGA. |
| `cod_ceg` | Código Único de Empreendimentos de Geração (CEG) da ANEEL. |
| `nome_usina` | Denominação oficial da usina geradora. |
| `tipo_geracao` | Fonte primária: EOL, UFV, UHE, UTE, PCH ou CGH. |
| `sigla_uf` | Unidade Federativa de localização. |
| `subsistema` | Subsistema do SIN (SE_CO, S, NE, N). |
| `potencia_instalada_mw` | Potência fiscalizada/outorgada em Megawatts (MW). |
| `latitude` | Latitude em graus decimais (WGS84). |
| `longitude` | Longitude em graus decimais (WGS84). |

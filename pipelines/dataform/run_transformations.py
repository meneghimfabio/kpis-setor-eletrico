import os
import logging
from google.cloud import bigquery
from pipelines.ingestion.gcp_client import PROJECT_ID, get_bigquery_client

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("dataform_runner")

SQL_DEC_FEC = f"""
CREATE OR REPLACE TABLE `{PROJECT_ID}.gold_kpis.kpi_dec_fec_conformidade` AS
WITH latest_records AS (
  SELECT
    data_referencia,
    distribuidora,
    nome_concessionaria,
    sigla_uf,
    dec_apurado_horas,
    dec_limite_aneel_horas,
    conformidade_dec,
    fec_apurado_vezes,
    fec_limite_aneel_vezes,
    conformidade_fec,
    ROW_NUMBER() OVER (
      PARTITION BY distribuidora 
      ORDER BY data_referencia DESC
    ) as rn
  FROM
    `{PROJECT_ID}.aneel_silver.dec_fec_distribuidoras`
)
SELECT
  data_referencia,
  distribuidora,
  nome_concessionaria,
  sigla_uf,
  dec_apurado_horas,
  dec_limite_aneel_horas,
  ROUND((dec_apurado_horas - dec_limite_aneel_horas), 2) AS desvio_dec_horas,
  ROUND(((dec_apurado_horas / NULLIF(dec_limite_aneel_horas, 0)) - 1.0) * 100, 1) AS percentual_ultrapassagem_dec,
  conformidade_dec,
  fec_apurado_vezes,
  fec_limite_aneel_vezes,
  ROUND((fec_apurado_vezes - fec_limite_aneel_vezes), 2) AS desvio_fec_vezes,
  ROUND(((fec_apurado_vezes / NULLIF(fec_limite_aneel_vezes, 0)) - 1.0) * 100, 1) AS percentual_ultrapassagem_fec,
  conformidade_fec,
  CASE
    WHEN conformidade_dec AND conformidade_fec THEN "Conforme"
    WHEN NOT conformidade_dec AND NOT conformidade_fec THEN "Crítico (DEC e FEC)"
    WHEN NOT conformidade_dec THEN "Atenção (DEC Ultrapassado)"
    ELSE "Atenção (FEC Ultrapassado)"
  END AS status_regulatorio,
  ROUND(
    CASE 
      WHEN dec_apurado_horas > dec_limite_aneel_horas 
      THEN (dec_apurado_horas - dec_limite_aneel_horas) * 4.5 
      ELSE 0.0 
    END, 2
  ) AS compensacao_estimada_rs_mm,
  RANK() OVER (ORDER BY dec_apurado_horas ASC) AS ranking_qualidade_dec
FROM
  latest_records
WHERE
  rn = 1
ORDER BY
  dec_apurado_horas ASC;
"""

SQL_MMGD = f"""
CREATE OR REPLACE TABLE `{PROJECT_ID}.gold_kpis.kpi_mmgd_expansao_uf` AS
WITH base_agg AS (
  SELECT
    sigla_uf,
    COALESCE(subsistema, "SE_CO") AS subsistema,
    MAX(data_referencia) AS ultima_data_referencia,
    SUM(qtd_conexoes) AS total_conexoes,
    ROUND(SUM(potencia_instalada_kw) / 1000.0, 2) AS potencia_instalada_mw,
    ROUND((SUM(potencia_instalada_kw) / 1000.0) * 720 * 0.19 / 1000.0, 2) AS energia_autogerada_gwh_mes
  FROM
    `{PROJECT_ID}.aneel_silver.mmgd_instalacoes`
  GROUP BY
    sigla_uf, subsistema
),
totals AS (
  SELECT
    SUM(potencia_instalada_mw) AS total_mw_brasil,
    SUM(total_conexoes) AS total_conexoes_brasil
  FROM
    base_agg
)
SELECT
  b.sigla_uf,
  b.subsistema,
  b.ultima_data_referencia,
  b.total_conexoes,
  b.potencia_instalada_mw,
  b.energia_autogerada_gwh_mes,
  ROUND((b.potencia_instalada_mw / NULLIF(t.total_mw_brasil, 0)) * 100, 2) AS market_share_nacional_pct,
  RANK() OVER (ORDER BY b.potencia_instalada_mw DESC) AS ranking_nacional_potencia
FROM
  base_agg b
CROSS JOIN
  totals t
ORDER BY
  b.potencia_instalada_mw DESC;
"""

SQL_TARIFAS = f"""
CREATE OR REPLACE TABLE `{PROJECT_ID}.gold_kpis.kpi_tarifas_ranking` AS
SELECT
  distribuidora,
  concessionaria,
  uf,
  resolucao_homologatoria,
  data_vigencia,
  tarifa_b1_rs_kwh,
  tusd_rs_mwh,
  te_rs_mwh,
  ROUND((tusd_rs_mwh / NULLIF(tusd_rs_mwh + te_rs_mwh, 0)) * 100, 1) AS share_tusd_fio_pct,
  ROUND((te_rs_mwh / NULLIF(tusd_rs_mwh + te_rs_mwh, 0)) * 100, 1) AS share_te_energia_pct,
  tarifa_b2_rural_rs_kwh,
  tarifa_b3_comercial_rs_kwh,
  a4_verde_demanda_rs_kw,
  a4_verde_energia_fora_ponta_rs_mwh,
  a4_verde_energia_ponta_rs_mwh,
  wacc_regulatorio_pct,
  fator_x_pct,
  RANK() OVER (ORDER BY tarifa_b1_rs_kwh ASC) AS ranking_tarifa_mais_barata,
  RANK() OVER (ORDER BY tarifa_b3_comercial_rs_kwh ASC) AS ranking_tarifa_comercial,
  RANK() OVER (ORDER BY a4_verde_demanda_rs_kw ASC) AS ranking_demanda_industrial_a4
FROM
  `{PROJECT_ID}.aneel_silver.tarifas_homologadas`
ORDER BY
  tarifa_b1_rs_kwh ASC;
"""

SQL_OUVIDORIA = f"""
CREATE OR REPLACE TABLE `{PROJECT_ID}.gold_kpis.kpi_ouvidoria_satisfacao` AS
SELECT
  distribuidora,
  data_referencia,
  score_iasc,
  ranking_iasc,
  total_reclamacoes,
  procedencia_pct,
  tempo_medio_resolucao_dias,
  cumprimento_sla_pct,
  CASE
    WHEN score_iasc >= 72.0 THEN "Alta Satisfação (Excelente)"
    WHEN score_iasc >= 65.0 THEN "Satisfação Moderada"
    ELSE "Baixa Satisfação (Alerta Regulatório)"
  END AS classificacao_satisfacao
FROM
  `{PROJECT_ID}.aneel_silver.ouvidoria_reclamacoes`
ORDER BY
  ranking_iasc ASC;
"""

SQL_CCEE = f"""
CREATE OR REPLACE TABLE `{PROJECT_ID}.gold_kpis.kpi_ccee_mercado_resumo` AS
WITH latest_pld AS (
  SELECT
    data_hora,
    subsistema,
    pld_rs_mwh,
    pld_teto_rs_mwh,
    pld_piso_rs_mwh,
    patamar,
    ROW_NUMBER() OVER (PARTITION BY subsistema ORDER BY data_hora DESC) as rn
  FROM
    `{PROJECT_ID}.mercado_ccee.pld_horario`
),
pld_filtrado AS (
  SELECT
    subsistema,
    pld_rs_mwh,
    pld_teto_rs_mwh,
    pld_piso_rs_mwh,
    patamar,
    data_hora as data_apuracao
  FROM
    latest_pld
  WHERE
    rn = 1
),
pld_stats AS (
  SELECT
    ROUND(AVG(pld_rs_mwh), 2) as pld_medio_nacional_rs_mwh,
    ROUND(MAX(pld_rs_mwh) - MIN(pld_rs_mwh), 2) as spread_maximo_regional_rs_mwh,
    CASE 
      WHEN (MAX(pld_rs_mwh) - MIN(pld_rs_mwh)) > 15.0 THEN "Alerta: Descolamento Estrutural entre Submercados"
      ELSE "Equilíbrio Inter-regional"
    END as status_integracao_sin
  FROM
    pld_filtrado
)
SELECT
  p.subsistema,
  p.pld_rs_mwh,
  p.pld_teto_rs_mwh,
  p.pld_piso_rs_mwh,
  p.patamar,
  p.data_apuracao,
  s.pld_medio_nacional_rs_mwh,
  s.spread_maximo_regional_rs_mwh,
  s.status_integracao_sin,
  ROUND((p.pld_rs_mwh - s.pld_medio_nacional_rs_mwh), 2) as diferenca_vs_media_nacional
FROM
  pld_filtrado p
CROSS JOIN
  pld_stats s
ORDER BY
  p.pld_rs_mwh DESC;
"""

SQL_CVM_DRE = f"""
CREATE OR REPLACE TABLE `{PROJECT_ID}.gold_kpis.kpi_financeiro_dre_empresas` AS
SELECT
  empresa,
  ticker,
  codigo_cvm,
  cnpj,
  segmento,
  ano_referencia,
  tipo_demonstrativo,
  status_auditoria,
  receita_liquida_rs_mm,
  ebitda_rs_mm,
  margem_ebitda_pct,
  lucro_liquido_rs_mm,
  divida_liquida_rs_mm,
  capex_rs_mm,
  alavancagem,
  CURRENT_TIMESTAMP() AS data_processamento
FROM
  `{PROJECT_ID}.aneel_silver.cvm_dre_empresas`
ORDER BY
  receita_liquida_rs_mm DESC;
"""

SQL_SIN_RESUMO = f"""
CREATE OR REPLACE TABLE `{PROJECT_ID}.gold_kpis.kpi_sin_operacao_resumo` AS
WITH latest_ear AS (
  SELECT
    data_referencia,
    subsistema,
    ear_percentual,
    ear_max_mwmes,
    ear_atual_mwmes,
    meta_seguranca_percentual,
    status_criticidade as status_ear,
    ROW_NUMBER() OVER (PARTITION BY subsistema ORDER BY data_referencia DESC) as rn
  FROM
    `{PROJECT_ID}.operacao_sin.ear_subsistemas`
),
latest_ena AS (
  SELECT
    data_referencia,
    subsistema,
    ena_mwmed,
    ena_percentual_mlt,
    classificacao_hidrologica,
    ROW_NUMBER() OVER (PARTITION BY subsistema ORDER BY data_referencia DESC) as rn
  FROM
    `{PROJECT_ID}.operacao_sin.ena_historico`
),
latest_cmo AS (
  SELECT
    data_referencia,
    subsistema,
    cmo_rs_mwh as cmo_medio_rs_mwh,
    despacho_termico_mw,
    ROW_NUMBER() OVER (PARTITION BY subsistema ORDER BY data_referencia DESC) as rn
  FROM
    `{PROJECT_ID}.operacao_sin.cmo_horario_semanal`
)
SELECT
  e.subsistema,
  e.data_referencia,
  e.ear_percentual,
  e.ear_max_mwmes,
  e.ear_atual_mwmes,
  e.meta_seguranca_percentual,
  ROUND((e.ear_percentual - e.meta_seguranca_percentual), 2) AS folga_seguranca_ear_pct,
  e.status_ear,
  COALESCE(n.ena_mwmed, 0.0) AS ena_mwmed,
  COALESCE(n.ena_percentual_mlt, 100.0) AS ena_percentual_mlt,
  COALESCE(n.classificacao_hidrologica, "Normal") AS classificacao_ena,
  ROUND(COALESCE(c.cmo_medio_rs_mwh, 68.0), 2) AS cmo_medio_rs_mwh,
  ROUND(COALESCE(c.despacho_termico_mw, 0.0), 1) AS despacho_termico_mw,
  CASE
    WHEN e.ear_percentual < e.meta_seguranca_percentual AND COALESCE(n.ena_percentual_mlt, 100.0) < 80.0 THEN "Alerta Crítico: Armazenamento e Afluência Insuficientes"
    WHEN e.ear_percentual < e.meta_seguranca_percentual THEN "Atenção: Armazenamento Abaixo da Meta de Segurança"
    WHEN COALESCE(n.ena_percentual_mlt, 100.0) < 75.0 THEN "Atenção: Afluência Severa (Seca Hidrológica)"
    ELSE "Condição Favorável / Segurança Energética"
  END AS status_seguranca_energetica
FROM
  (SELECT * FROM latest_ear WHERE rn = 1) e
LEFT JOIN
  (SELECT * FROM latest_ena WHERE rn = 1) n ON e.subsistema = n.subsistema
LEFT JOIN
  (SELECT * FROM latest_cmo WHERE rn = 1) c ON e.subsistema = c.subsistema
ORDER BY
  e.subsistema ASC;
"""

SQL_TRANSMISSAO = f"""
CREATE OR REPLACE TABLE `{PROJECT_ID}.gold_kpis.kpi_transmissao_concessoes`
PARTITION BY DATE_TRUNC(data_referencia, MONTH)
CLUSTER BY sigla, status AS
SELECT
  concessionaria,
  sigla,
  holding,
  ano_ciclo,
  rap_homologada_rs_mm,
  pvd_rs_mm,
  pvd_sobre_rap_pct,
  disponibilidade_pct,
  ens_mwh,
  extensao_km,
  status,
  RANK() OVER (ORDER BY pvd_sobre_rap_pct ASC) AS ranking_eficiencia,
  data_referencia,
  CURRENT_TIMESTAMP() AS data_processamento
FROM
  `{PROJECT_ID}.aneel_silver.desempenho_transmissao`;
"""

SQL_ATENDIMENTO_SLAS = f"""
CREATE OR REPLACE TABLE `{PROJECT_ID}.gold_kpis.kpi_atendimento_slas_comerciais`
PARTITION BY DATE_TRUNC(data_referencia, MONTH)
CLUSTER BY sigla_indicador, status AS
SELECT
  servico,
  sigla_indicador,
  artigo_ren_1000,
  unidade_sla,
  sla_regulatorio_valor,
  tempo_medio_real,
  cumprimento_pct,
  total_solicitacoes,
  solicitacoes_violadas,
  compensacao_paga_rs_mm,
  status,
  data_referencia,
  CURRENT_TIMESTAMP() AS data_processamento
FROM
  `{PROJECT_ID}.aneel_silver.qualidade_atendimento_comercial`;
"""

SQL_CLIMA_RISCO_DISTRIBUICAO = f"""
CREATE OR REPLACE TABLE `{PROJECT_ID}.gold_kpis.kpi_clima_risco_distribuicao` AS
WITH conjuntos_pressao AS (
  SELECT
    distribuidora,
    COUNT(DISTINCT CASE WHEN (dec_apurado_horas / NULLIF(dec_limite_aneel_horas, 0)) >= 0.90 THEN cod_conjunto END) AS conjuntos_em_pressao
  FROM
    `{PROJECT_ID}.aneel_silver.dec_fec_conjuntos`
  WHERE
    data_referencia = (SELECT MAX(data_referencia) FROM `{PROJECT_ID}.aneel_silver.dec_fec_conjuntos`)
  GROUP BY
    distribuidora
),
clima_agg AS (
  SELECT
    distribuidora,
    ANY_VALUE(subsistema) AS subsistema,
    MAX(init_time) AS init_time,
    ROUND(MAX(CASE WHEN lead_hours <= 72 THEN vento_10m_p90_kmh END), 1) AS vento_10m_pico_p90_kmh,
    ROUND(SUM(CASE WHEN lead_hours <= 24 THEN precipitacao_p90_mm ELSE 0.0 END), 1) AS chuva_acum_24h_p90_mm,
    ROUND(SUM(CASE WHEN lead_hours <= 72 THEN precipitacao_p90_mm ELSE 0.0 END), 1) AS chuva_acum_72h_p90_mm,
    ARRAY_AGG(forecast_time ORDER BY vento_10m_p90_kmh DESC LIMIT 1)[OFFSET(0)] AS janela_pico_utc
  FROM
    `{PROJECT_ID}.weathernext_silver.previsao_horaria_br`
  WHERE
    polo_id LIKE "DIST-%"
  GROUP BY
    distribuidora
),
scored AS (
  SELECT
    d.distribuidora,
    d.nome_concessionaria,
    d.sigla_uf,
    COALESCE(c.subsistema, "SE_CO") AS subsistema,
    COALESCE(cp.conjuntos_em_pressao, 1) AS conjuntos_em_pressao,
    d.dec_apurado_horas,
    d.dec_limite_aneel_horas,
    c.init_time,
    c.vento_10m_pico_p90_kmh,
    c.chuva_acum_24h_p90_mm,
    c.chuva_acum_72h_p90_mm,
    c.janela_pico_utc,
    ROUND(
      LEAST(100.0, GREATEST(0.0,
        LEAST(40.0, GREATEST(0.0, (c.vento_10m_pico_p90_kmh - 30.0) * 0.85))
        + LEAST(20.0, GREATEST(0.0, (c.chuva_acum_24h_p90_mm - 15.0) * 0.35))
        + LEAST(10.0, GREATEST(0.0, (c.chuva_acum_72h_p90_mm - 35.0) * 0.12))
        + LEAST(30.0, GREATEST(0.0, ((d.dec_apurado_horas / NULLIF(d.dec_limite_aneel_horas, 0)) - 0.70) * 60.0))
      )),
      1
    ) AS indice_risco_climatico
  FROM
    `{PROJECT_ID}.gold_kpis.kpi_dec_fec_conformidade` d
  JOIN
    clima_agg c ON d.distribuidora = c.distribuidora
  LEFT JOIN
    conjuntos_pressao cp ON d.distribuidora = cp.distribuidora
)
SELECT
  distribuidora,
  nome_concessionaria,
  sigla_uf,
  subsistema,
  conjuntos_em_pressao,
  dec_apurado_horas,
  dec_limite_aneel_horas,
  init_time,
  vento_10m_pico_p90_kmh,
  chuva_acum_24h_p90_mm,
  chuva_acum_72h_p90_mm,
  janela_pico_utc,
  indice_risco_climatico,
  CASE
    WHEN indice_risco_climatico >= 68.0 OR vento_10m_pico_p90_kmh >= 65.0 OR chuva_acum_24h_p90_mm >= 60.0 THEN "critico"
    WHEN indice_risco_climatico >= 42.0 OR vento_10m_pico_p90_kmh >= 48.0 OR chuva_acum_24h_p90_mm >= 35.0 THEN "alerta"
    ELSE "normal"
  END AS nivel_alerta,
  ROUND(
    (indice_risco_climatico / 100.0) * CASE
      WHEN indice_risco_climatico >= 68.0 OR vento_10m_pico_p90_kmh >= 65.0 OR chuva_acum_24h_p90_mm >= 60.0 THEN 0.45
      WHEN indice_risco_climatico >= 42.0 OR vento_10m_pico_p90_kmh >= 48.0 OR chuva_acum_24h_p90_mm >= 35.0 THEN 0.25
      ELSE 0.08
    END,
    2
  ) AS exposicao_dec_adicional_horas,
  ROUND(
    ((indice_risco_climatico / 100.0) * CASE
      WHEN indice_risco_climatico >= 68.0 OR vento_10m_pico_p90_kmh >= 65.0 OR chuva_acum_24h_p90_mm >= 60.0 THEN 0.45
      WHEN indice_risco_climatico >= 42.0 OR vento_10m_pico_p90_kmh >= 48.0 OR chuva_acum_24h_p90_mm >= 35.0 THEN 0.25
      ELSE 0.08
    END) * 0.22,
    3
  ) AS impacto_componente_q_estimado_pct
FROM
  scored
ORDER BY
  indice_risco_climatico DESC;
"""

SQL_CLIMA_MMGD_CARGA_LIQUIDA = f"""
CREATE OR REPLACE TABLE `{PROJECT_ID}.gold_kpis.kpi_clima_mmgd_carga_liquida` AS
WITH mmgd_sub AS (
  SELECT
    subsistema,
    SUM(potencia_instalada_mw) AS potencia_instalada_mw
  FROM
    `{PROJECT_ID}.gold_kpis.kpi_mmgd_expansao_uf`
  GROUP BY
    subsistema
),
clima_sub AS (
  SELECT
    w.subsistema,
    w.init_time,
    w.forecast_time,
    w.lead_hours,
    w.irradiancia_solar_p10_wm2,
    w.irradiancia_solar_p50_wm2,
    w.irradiancia_solar_p90_wm2,
    w.vento_100m_p90_kmh,
    COALESCE(s.temp_5km_p90_c, w.temp_2m_p90_c) AS temp_max_5km_p90_c,
    COALESCE(s.indice_calor_5km_p90_c, w.temp_2m_p90_c) AS indice_calor_5km_c
  FROM
    `{PROJECT_ID}.weathernext_silver.previsao_horaria_br` w
  LEFT JOIN
    `{PROJECT_ID}.weathernext_silver.previsao_estacoes_5km_br` s
    ON w.polo_id = s.polo_id AND w.forecast_time = s.forecast_time
  WHERE
    w.polo_id LIKE "SUB-%"
)
SELECT
  c.subsistema,
  c.init_time,
  c.forecast_time,
  c.lead_hours,
  ROUND(COALESCE(m.potencia_instalada_mw, 5000.0), 2) AS potencia_mmgd_instalada_mw,
  ROUND(COALESCE(m.potencia_instalada_mw, 5000.0) * (LEAST(1200.0, GREATEST(0.0, c.irradiancia_solar_p10_wm2)) / 1000.0) * 0.78, 1) AS mmgd_geracao_p10_mw,
  ROUND(COALESCE(m.potencia_instalada_mw, 5000.0) * (LEAST(1200.0, GREATEST(0.0, c.irradiancia_solar_p50_wm2)) / 1000.0) * 0.78, 1) AS mmgd_geracao_p50_mw,
  ROUND(COALESCE(m.potencia_instalada_mw, 5000.0) * (LEAST(1200.0, GREATEST(0.0, c.irradiancia_solar_p90_wm2)) / 1000.0) * 0.78, 1) AS mmgd_geracao_p90_mw,
  ROUND(c.temp_max_5km_p90_c, 1) AS temp_max_5km_p90_c,
  ROUND(c.indice_calor_5km_c, 1) AS indice_calor_5km_c,
  ROUND(c.vento_100m_p90_kmh, 1) AS vento_100m_p90_kmh,
  (c.temp_max_5km_p90_c >= 33.5 AND EXTRACT(HOUR FROM DATETIME(c.forecast_time, "America/Sao_Paulo")) BETWEEN 16 AND 21) AS risco_rampa_vespertina
FROM
  clima_sub c
LEFT JOIN
  mmgd_sub m ON c.subsistema = m.subsistema
ORDER BY
  c.forecast_time ASC, c.subsistema ASC;
"""

SQL_ALERTAS_CLIMATICOS_PREDITIVOS = f"""
CREATE OR REPLACE TABLE `{PROJECT_ID}.gold_kpis.kpi_alertas_climaticos_preditivos` AS
WITH dist_alerts AS (
  SELECT
    CONCAT("ALT-WN3-DIST-", distribuidora) AS id,
    nivel_alerta AS nivel,
    "Clima / Distribuição (WeatherNext 3)" AS modulo,
    CONCAT("Risco Climático ", UPPER(nivel_alerta), " (D+72h) — ", nome_concessionaria, " (", sigla_uf, ")") AS titulo,
    CONCAT(
      "WeatherNext 3 (P90) projeta rajadas de ", CAST(vento_10m_pico_p90_kmh AS STRING), " km/h e chuva de ",
      CAST(chuva_acum_72h_p90_mm AS STRING), " mm/72h. Exposição estimada de +",
      CAST(exposicao_dec_adicional_horas AS STRING), "h no DEC (pressão de +",
      CAST(impacto_componente_q_estimado_pct AS STRING), "% no Componente Q)."
    ) AS descricao,
    FORMAT_DATE("%Y-%m-%d", DATE(init_time)) AS data_evento,
    "climatico" AS origem,
    72 AS horizonte_horas,
    subsistema,
    "P90" AS probabilidade_referencia
  FROM
    `{PROJECT_ID}.gold_kpis.kpi_clima_risco_distribuicao`
  WHERE
    nivel_alerta IN ("critico", "alerta")
),
heat_alerts AS (
  SELECT
    CONCAT("ALT-WN3-MMGD-", subsistema) AS id,
    "alerta" AS nivel,
    "Clima / MMGD & Carga (WeatherNext 3 5km)" AS modulo,
    CONCAT("Onda de Calor 5km (", CAST(ROUND(MAX(temp_max_5km_p90_c), 1) AS STRING), "°C P90) no Subsistema ", subsistema) AS titulo,
    CONCAT(
      "Estações 0.05° indicam pico térmico de ", CAST(ROUND(MAX(temp_max_5km_p90_c), 1) AS STRING),
      "°C (sensação ", CAST(ROUND(MAX(indice_calor_5km_c), 1) AS STRING),
      "°C). Risco de rampa vespertina de carga líquida (17h-21h)."
    ) AS descricao,
    FORMAT_DATE("%Y-%m-%d", DATE(MAX(init_time))) AS data_evento,
    "climatico" AS origem,
    72 AS horizonte_horas,
    subsistema,
    "P90" AS probabilidade_referencia
  FROM
    `{PROJECT_ID}.gold_kpis.kpi_clima_mmgd_carga_liquida`
  WHERE
    lead_hours <= 72
  GROUP BY
    subsistema
  HAVING
    MAX(temp_max_5km_p90_c) >= 35.0
)
SELECT * FROM dist_alerts
UNION ALL
SELECT * FROM heat_alerts;
"""

SQL_PREVISAO_RENOVAVEL_CURTAILMENT = f"""
CREATE OR REPLACE TABLE `{PROJECT_ID}.gold_kpis.kpi_previsao_renovavel_curtailment` AS
WITH complexos_ref AS (
  SELECT * FROM UNNEST([
    STRUCT("REN-JOAO_CAMARA" AS polo_id, "JOAO_CAMARA" AS complexo_id, "Complexo Eólico João Câmara" AS nome, "EOL" AS fonte, 2450.0 AS potencia_base_mw, 1950.0 AS limite_escoamento_mw),
    STRUCT("REN-SERRA_DO_MEL", "SERRA_DO_MEL", "Complexo Eólico Serra do Mel", "EOL", 1820.0, 1480.0),
    STRUCT("REN-ARARIPE", "ARARIPE", "Complexo Eólico Chapada do Araripe", "EOL", 1680.0, 1350.0),
    STRUCT("REN-CAMPO_FORMOSO", "CAMPO_FORMOSO", "Complexo Eólico Campo Formoso", "EOL", 2150.0, 1720.0),
    STRUCT("REN-LAGOA_DOS_VENTOS", "LAGOA_DOS_VENTOS", "Complexo Eólico Lagoa dos Ventos", "EOL", 1960.0, 1550.0),
    STRUCT("REN-ACARAU", "ACARAU", "Complexo Eólico Litoral Oeste (Acaraú)", "EOL", 1540.0, 1320.0),
    STRUCT("REN-OSORIO", "OSORIO", "Complexo Eólico Osório / Litoral RS", "EOL", 1120.0, 980.0),
    STRUCT("REN-JANAUBA", "JANAUBA", "Complexo Solar Janaúba / Norte MG", "UFV", 2850.0, 2400.0),
    STRUCT("REN-BOM_JESUS_LAPA", "BOM_JESUS_LAPA", "Complexo Solar Bom Jesus da Lapa", "UFV", 1950.0, 1450.0),
    STRUCT("REN-SAO_GONCALO", "SAO_GONCALO", "Complexo Solar São Gonçalo", "UFV", 1720.0, 1300.0)
  ])
),
siga_sub_totais AS (
  SELECT
    subsistema,
    tipo_geracao,
    SUM(potencia_instalada_mw) AS siga_potencia_total_mw
  FROM `{PROJECT_ID}.aneel_silver.usinas_siga_geo`
  WHERE tipo_geracao IN ("EOL", "UFV")
  GROUP BY subsistema, tipo_geracao
),
curt_hist AS (
  SELECT
    subsistema,
    CASE WHEN LOWER(fonte) LIKE "%eol%" OR LOWER(fonte) LIKE "%eól%" THEN "EOL" ELSE "UFV" END AS tipo_geracao,
    MAX(taxa_curtailment_percentual) AS hist_curt_pct,
    ANY_VALUE(motivo_restricao) AS motivo_hist
  FROM `{PROJECT_ID}.mercado_ccee.curtailment_renovaveis`
  GROUP BY subsistema, tipo_geracao
),
hourly_calc AS (
  SELECT
    c.complexo_id,
    c.polo_id,
    c.nome,
    c.fonte,
    w.sigla_uf,
    w.subsistema,
    c.potencia_base_mw AS potencia_instalada_mw,
    c.limite_escoamento_mw,
    COALESCE(s.siga_potencia_total_mw, c.potencia_base_mw) AS siga_potencia_regional_mw,
    w.init_time,
    w.lead_hours,
    w.vento_100m_p50_kmh,
    w.vento_100m_p90_kmh,
    w.irradiancia_solar_p10_wm2,
    w.irradiancia_solar_p50_wm2,
    w.irradiancia_solar_p90_wm2,
    CASE
      WHEN c.fonte = "EOL" THEN
        c.potencia_base_mw * (
          CASE
            WHEN (w.vento_100m_p50_kmh / 3.6) < 3.0 OR (w.vento_100m_p50_kmh / 3.6) > 25.0 THEN 0.0
            WHEN (w.vento_100m_p50_kmh / 3.6) >= 12.0 THEN 0.92
            ELSE 0.92 * POW(((w.vento_100m_p50_kmh / 3.6) - 3.0) / 9.0, 3)
          END
        )
      ELSE c.potencia_base_mw * LEAST(0.95, (GREATEST(0.0, w.irradiancia_solar_p50_wm2) / 1000.0) * 0.80)
    END AS ger_p50_mw,
    CASE
      WHEN c.fonte = "EOL" THEN
        c.potencia_base_mw * (
          CASE
            WHEN (w.vento_100m_p90_kmh / 3.6) < 3.0 OR (w.vento_100m_p90_kmh / 3.6) > 25.0 THEN 0.0
            WHEN (w.vento_100m_p90_kmh / 3.6) >= 12.0 THEN 0.92
            ELSE 0.92 * POW(((w.vento_100m_p90_kmh / 3.6) - 3.0) / 9.0, 3)
          END
        )
      ELSE c.potencia_base_mw * LEAST(0.95, (GREATEST(0.0, w.irradiancia_solar_p90_wm2) / 1000.0) * 0.80)
    END AS ger_p90_mw,
    CASE
      WHEN c.fonte = "EOL" THEN
        0.65 * c.potencia_base_mw * (
          CASE
            WHEN (w.vento_100m_p50_kmh / 3.6) < 3.0 OR (w.vento_100m_p50_kmh / 3.6) > 25.0 THEN 0.0
            WHEN (w.vento_100m_p50_kmh / 3.6) >= 12.0 THEN 0.92
            ELSE 0.92 * POW(((w.vento_100m_p50_kmh / 3.6) - 3.0) / 9.0, 3)
          END
        )
      ELSE c.potencia_base_mw * LEAST(0.95, (GREATEST(0.0, w.irradiancia_solar_p10_wm2) / 1000.0) * 0.80)
    END AS ger_p10_mw
  FROM `{PROJECT_ID}.weathernext_silver.previsao_horaria_br` w
  JOIN complexos_ref c ON w.polo_id = c.polo_id
  LEFT JOIN siga_sub_totais s ON w.subsistema = s.subsistema AND c.fonte = s.tipo_geracao
  WHERE w.lead_hours <= 72
),
agg_complexo AS (
  SELECT
    h.complexo_id,
    h.polo_id,
    h.nome,
    h.fonte,
    h.sigla_uf,
    h.subsistema,
    h.potencia_instalada_mw,
    h.limite_escoamento_mw,
    MAX(h.siga_potencia_regional_mw) AS siga_potencia_regional_mw,
    MAX(h.init_time) AS init_time,
    ROUND(AVG(h.ger_p10_mw), 1) AS geracao_media_p10_mw,
    ROUND(AVG(h.ger_p50_mw), 1) AS geracao_media_p50_mw,
    ROUND(MAX(h.ger_p90_mw), 1) AS geracao_pico_p90_mw,
    ROUND(MAX(h.vento_100m_p90_kmh), 1) AS vento_100m_pico_p90_kmh,
    ROUND(MAX(h.irradiancia_solar_p50_wm2), 1) AS irradiancia_pico_p50_wm2,
    ROUND(GREATEST(0.0, MAX(h.ger_p90_mw) - h.limite_escoamento_mw), 1) AS excedente_mw,
    COALESCE(MAX(ch.hist_curt_pct), 4.5) AS hist_curt_pct,
    CASE
      WHEN MAX(ch.motivo_hist) LIKE "%REL%" THEN "REL"
      WHEN MAX(ch.motivo_hist) LIKE "%CNF%" THEN "CNF"
      ELSE "ENE"
    END AS cod_razao_predominante,
    COALESCE(MAX(pld.pld_rs_mwh), 69.0) AS pld_subsistema_rs_mwh
  FROM hourly_calc h
  LEFT JOIN curt_hist ch ON h.subsistema = ch.subsistema AND h.fonte = ch.tipo_geracao
  LEFT JOIN `{PROJECT_ID}.gold_kpis.kpi_ccee_mercado_resumo` pld ON h.subsistema = pld.subsistema
  GROUP BY
    h.complexo_id, h.polo_id, h.nome, h.fonte, h.sigla_uf, h.subsistema, h.potencia_instalada_mw, h.limite_escoamento_mw
)
SELECT
  complexo_id,
  polo_id,
  nome,
  fonte,
  sigla_uf,
  subsistema,
  potencia_instalada_mw,
  limite_escoamento_mw,
  siga_potencia_regional_mw,
  init_time,
  geracao_media_p10_mw,
  geracao_media_p50_mw,
  geracao_pico_p90_mw,
  vento_100m_pico_p90_kmh,
  irradiancia_pico_p50_wm2,
  excedente_mw,
  ROUND(LEAST(45.0, GREATEST(
    CASE WHEN geracao_pico_p90_mw > 0 THEN (excedente_mw / geracao_pico_p90_mw) * 100.0 ELSE 0.0 END,
    (hist_curt_pct * 0.65) + (CASE WHEN geracao_pico_p90_mw > 0 THEN (excedente_mw / geracao_pico_p90_mw) * 55.0 ELSE 0.0 END)
  )), 1) AS curtailment_previsto_pct,
  cod_razao_predominante,
  ROUND((excedente_mw * 6.0) + (geracao_media_p50_mw * 24.0 * (hist_curt_pct / 100.0) * 0.65), 1) AS energia_em_risco_mwh_dia,
  ROUND(((excedente_mw * 6.0) + (geracao_media_p50_mw * 24.0 * (hist_curt_pct / 100.0) * 0.65)) * pld_subsistema_rs_mwh / 1000.0, 1) AS receita_em_risco_rs_mil_dia,
  CASE
    WHEN excedente_mw > (limite_escoamento_mw * 0.15) OR hist_curt_pct >= 12.0 THEN "critico"
    WHEN excedente_mw > 0.0 OR hist_curt_pct >= 6.0 THEN "alerta"
    ELSE "normal"
  END AS nivel_risco_curtailment
FROM agg_complexo
ORDER BY receita_em_risco_rs_mil_dia DESC;
"""

SQL_HIDROLOGIA_BACIAS_WN3 = f"""
CREATE OR REPLACE TABLE `{PROJECT_ID}.gold_kpis.kpi_hidrologia_bacias_weathernext` AS
WITH latest_bacia AS (
  SELECT
    bacia_id,
    nom_bacia,
    subsistema,
    ena_mwmed,
    ena_percentual_mlt,
    classificacao_hidrologica,
    data_referencia,
    ROW_NUMBER() OVER (PARTITION BY bacia_id ORDER BY data_referencia DESC) AS rn
  FROM `{PROJECT_ID}.operacao_sin.ena_bacias_diario`
),
chuva_bacia AS (
  SELECT
    REPLACE(polo_id, "BACIA-", "") AS bacia_id,
    MAX(init_time) AS init_time,
    ROUND(SUM(CASE WHEN lead_hours <= 72 THEN precipitacao_p50_mm ELSE 0.0 END), 1) AS chuva_72h_p50_mm,
    ROUND(SUM(CASE WHEN lead_hours <= 72 THEN precipitacao_p90_mm ELSE 0.0 END), 1) AS chuva_72h_p90_mm,
    ROUND(SUM(CASE WHEN lead_hours <= 168 THEN precipitacao_p50_mm ELSE 0.0 END), 1) AS chuva_168h_p50_mm,
    ROUND(SUM(CASE WHEN lead_hours <= 168 THEN precipitacao_p90_mm ELSE 0.0 END), 1) AS chuva_168h_p90_mm
  FROM `{PROJECT_ID}.weathernext_silver.previsao_horaria_br`
  WHERE polo_id LIKE "BACIA-%"
  GROUP BY bacia_id
),
bacias_cap AS (
  SELECT * FROM UNNEST([
    STRUCT("PARANA" AS bacia_id, 24800.0 AS capacidade_uhe_mw),
    STRUCT("GRANDE", 7650.0),
    STRUCT("PARANAIBA", 6980.0),
    STRUCT("IGUACU", 6840.0),
    STRUCT("URUGUAI", 4620.0),
    STRUCT("SAO_FRANCISCO", 10720.0),
    STRUCT("TOCANTINS", 12450.0),
    STRUCT("XINGU", 11233.0)
  ])
),
joined AS (
  SELECT
    b.bacia_id,
    b.nom_bacia,
    b.subsistema,
    COALESCE(cap.capacidade_uhe_mw, 5000.0) AS capacidade_uhe_mw,
    b.data_referencia AS data_ena_ons,
    b.ena_mwmed,
    ROUND(b.ena_percentual_mlt, 1) AS ena_atual_pct_mlt,
    b.classificacao_hidrologica,
    c.init_time,
    COALESCE(c.chuva_72h_p50_mm, 0.0) AS chuva_72h_p50_mm,
    COALESCE(c.chuva_72h_p90_mm, 0.0) AS chuva_72h_p90_mm,
    COALESCE(c.chuva_168h_p50_mm, 0.0) AS chuva_168h_p50_mm,
    COALESCE(c.chuva_168h_p90_mm, 0.0) AS chuva_168h_p90_mm,
    ROUND(GREATEST(30.0, b.ena_percentual_mlt - 6.5 + (COALESCE(c.chuva_168h_p50_mm, 0.0) * 0.04)), 1) AS ena_projetada_d7_p10_pct_mlt,
    ROUND(GREATEST(35.0, LEAST(160.0, b.ena_percentual_mlt + ((COALESCE(c.chuva_168h_p50_mm, 0.0) - 30.0) * 0.18))), 1) AS ena_projetada_d7_p50_pct_mlt,
    ROUND(GREATEST(35.0, LEAST(180.0, b.ena_percentual_mlt + ((COALESCE(c.chuva_168h_p90_mm, 0.0) - 20.0) * 0.22))), 1) AS ena_projetada_d7_p90_pct_mlt
  FROM (SELECT * FROM latest_bacia WHERE rn = 1) b
  LEFT JOIN chuva_bacia c ON b.bacia_id = c.bacia_id
  LEFT JOIN bacias_cap cap ON b.bacia_id = cap.bacia_id
)
SELECT
  bacia_id,
  nom_bacia,
  subsistema,
  capacidade_uhe_mw,
  data_ena_ons,
  ena_mwmed,
  ena_atual_pct_mlt,
  classificacao_hidrologica,
  init_time,
  chuva_72h_p50_mm,
  chuva_72h_p90_mm,
  chuva_168h_p50_mm,
  chuva_168h_p90_mm,
  ena_projetada_d7_p10_pct_mlt,
  ena_projetada_d7_p50_pct_mlt,
  ena_projetada_d7_p90_pct_mlt,
  CASE
    WHEN ena_projetada_d7_p50_pct_mlt > ena_atual_pct_mlt + 2.0 THEN "Recuperação"
    WHEN ena_projetada_d7_p50_pct_mlt < ena_atual_pct_mlt - 2.0 THEN "Depleção"
    ELSE "Estável"
  END AS tendencia_hidrologica,
  ROUND((ena_projetada_d7_p50_pct_mlt - ena_atual_pct_mlt) * 0.0025, 3) AS impacto_gsf_estimado
FROM joined
ORDER BY capacidade_uhe_mw DESC;
"""

SQL_SATI_STRESS_REFERENCIA = f"""
CREATE OR REPLACE TABLE `{PROJECT_ID}.gold_kpis.kpi_sati_stress_climatico_referencia` AS
WITH thermal_5km AS (
  SELECT
    subsistema,
    MAX(init_time) AS weather_init_time,
    ROUND(MAX(CASE WHEN lead_hours <= 72 THEN temp_5km_p90_c END), 1) AS temp_max_5km_p90_c
  FROM `{PROJECT_ID}.weathernext_silver.previsao_estacoes_5km_br`
  GROUP BY subsistema
)
SELECT
  s.subsistema,
  ROUND(COALESCE(c.pld_rs_mwh, 69.0), 2) AS pld_base_rs_mwh,
  ROUND(s.ear_percentual, 2) AS ear_percentual,
  COALESCE(t.temp_max_5km_p90_c, 34.0) AS temp_max_5km_p90_c,
  CASE WHEN s.subsistema IN ("NE", "S") THEN 0.72 ELSE 0.78 END AS fator_geracao_p10,
  1.00 AS fator_geracao_p50,
  1.18 AS fator_geracao_p90,
  ROUND(1.0 + GREATEST(0.0, (COALESCE(t.temp_max_5km_p90_c, 34.0) - 28.0) * 0.015), 3) AS fator_carga_p90,
  1.35 AS fator_pld_p10,
  CASE WHEN COALESCE(t.temp_max_5km_p90_c, 34.0) >= 35.0 THEN 1.85 ELSE 1.55 END AS fator_pld_p90,
  t.weather_init_time
FROM `{PROJECT_ID}.gold_kpis.kpi_sin_operacao_resumo` s
LEFT JOIN `{PROJECT_ID}.gold_kpis.kpi_ccee_mercado_resumo` c ON s.subsistema = c.subsistema
LEFT JOIN thermal_5km t ON s.subsistema = t.subsistema
ORDER BY s.subsistema ASC;
"""

def run_gold_transformations():
    client = get_bigquery_client()
    logger.info("=== Executando Transformações Silver -> Gold (Dataform / BigQuery) ===")
    if not client:
        logger.warning("BigQuery client indisponível. Materialização Gold ignorada em modo offline.")
        return {"status": "skipped", "reason": "bigquery_offline"}
    
    queries = [
        ("kpi_dec_fec_conformidade", SQL_DEC_FEC),
        ("kpi_mmgd_expansao_uf", SQL_MMGD),
        ("kpi_tarifas_ranking", SQL_TARIFAS),
        ("kpi_ouvidoria_satisfacao", SQL_OUVIDORIA),
        ("kpi_ccee_mercado_resumo", SQL_CCEE),
        ("kpi_financeiro_dre_empresas", SQL_CVM_DRE),
        ("kpi_sin_operacao_resumo", SQL_SIN_RESUMO),
        ("kpi_transmissao_concessoes", SQL_TRANSMISSAO),
        ("kpi_atendimento_slas_comerciais", SQL_ATENDIMENTO_SLAS),
        ("kpi_clima_risco_distribuicao", SQL_CLIMA_RISCO_DISTRIBUICAO),
        ("kpi_clima_mmgd_carga_liquida", SQL_CLIMA_MMGD_CARGA_LIQUIDA),
        ("kpi_alertas_climaticos_preditivos", SQL_ALERTAS_CLIMATICOS_PREDITIVOS),
        ("kpi_previsao_renovavel_curtailment", SQL_PREVISAO_RENOVAVEL_CURTAILMENT),
        ("kpi_hidrologia_bacias_weathernext", SQL_HIDROLOGIA_BACIAS_WN3),
        ("kpi_sati_stress_climatico_referencia", SQL_SATI_STRESS_REFERENCIA),
    ]
    
    for name, sql in queries:
        logger.info(f"Materializando tabela Gold: {PROJECT_ID}.gold_kpis.{name}...")
        try:
            job = client.query(sql)
            job.result()
            logger.info(f"Tabela Gold {name} criada e atualizada com sucesso.")
        except Exception as e:
            logger.warning(f"Aviso ao materializar {name} no BigQuery: {e}")
        
    logger.info("=== Transformações Gold processadas! ===")

if __name__ == "__main__":
    run_gold_transformations()

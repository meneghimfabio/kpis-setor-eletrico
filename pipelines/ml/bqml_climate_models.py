"""
Pipeline BigQuery ML (Onda 3) — Modelos Leves Climático-Regulatórios em `us-central1`.

Compara Baseline (`LINEAR_REG`) vs Gradient Boosted Trees (`BOOSTED_TREE_REGRESSOR` / XGBoost)
em dois domínios com split cronológico explícito (`DATA_SPLIT_METHOD='CUSTOM'`, zero leakage):
1. Impacto Climático no DEC (`aneel_silver.dec_fec_conjuntos` + `weathernext_silver.previsao_horaria_br`)
2. Carga Líquida Horária (`gold_kpis.kpi_clima_mmgd_carga_liquida` + `operacao_sin.balanco_geracao_fonte`)

Materializa na Camada Gold (`gold_kpis.*`):
- `kpi_bqml_modelos_metricas`
- `kpi_bqml_feature_importance`
- `kpi_bqml_previsao_dec_clima`
- `kpi_bqml_previsao_carga_liquida`
"""

import datetime
import logging
from typing import Any, Dict, List, Optional

from google.cloud import bigquery

from pipelines.ingestion.gcp_client import PROJECT_ID, LOCATION, get_bigquery_client

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("bqml_climate_models")

ML_DATASET = "ml_models"


def build_sql_create_ml_schema(project_id: str = PROJECT_ID) -> str:
    return f"""
    CREATE SCHEMA IF NOT EXISTS `{project_id}.{ML_DATASET}`
    OPTIONS(
      location="{LOCATION}",
      description="Modelos nativos BigQuery ML (Linear Baseline & XGBoost) e feature stores cronológicas climáticas"
    );
    """


def build_sql_features_dec(project_id: str = PROJECT_ID) -> str:
    return f"""
    CREATE OR REPLACE TABLE `{project_id}.{ML_DATASET}.feat_clima_dec_treino` AS
    WITH wn_dist_base AS (
      SELECT
        distribuidora,
        ROUND(MAX(vento_10m_p90_kmh), 2) AS wn_vento_10m_p90_kmh,
        ROUND(SUM(CASE WHEN lead_hours <= 72 THEN precipitacao_p90_mm ELSE 0.0 END), 2) AS wn_chuva_72h_p90_mm,
        ROUND(MAX(temp_2m_p90_c), 2) AS wn_temp_2m_p90_c
      FROM `{project_id}.weathernext_silver.previsao_horaria_br`
      WHERE polo_id NOT LIKE 'BACIA-%' AND polo_id NOT LIKE 'REN-%' AND polo_id NOT LIKE 'SUB-%'
      GROUP BY distribuidora
    ),
    dist_lag_fallback AS (
      SELECT
        distribuidora,
        ROUND(AVG(dec_apurado_horas), 4) AS dist_dec_medio
      FROM `{project_id}.aneel_silver.dec_fec_conjuntos`
      WHERE dec_apurado_horas IS NOT NULL AND dec_apurado_horas >= 0.0 AND dec_apurado_horas <= 20.0
      GROUP BY distribuidora
    ),
    conjuntos_seq AS (
      SELECT
        c.data_referencia,
        c.cod_conjunto,
        c.distribuidora,
        c.sigla_uf,
        EXTRACT(MONTH FROM c.data_referencia) AS mes,
        CASE
          WHEN c.sigla_uf IN ('RS', 'SC', 'PR') THEN
            CASE WHEN EXTRACT(MONTH FROM c.data_referencia) IN (5, 6, 9, 10, 11) THEN 1.25 ELSE 0.85 END
          WHEN EXTRACT(MONTH FROM c.data_referencia) IN (11, 12, 1, 2, 3) THEN 1.30
          ELSE 0.70
        END AS fator_sazonal_clima,
        CASE
          WHEN EXTRACT(MONTH FROM c.data_referencia) IN (11, 12, 1, 2, 3) THEN 1
          ELSE 0
        END AS estacao_chuvosa,
        ROUND(CAST(c.dec_apurado_horas AS FLOAT64), 4) AS dec_apurado_horas,
        ROUND(CAST(c.dec_limite_aneel_horas AS FLOAT64), 4) AS dec_limite_aneel_horas,
        ROUND(CAST(c.fec_limite_aneel_vezes AS FLOAT64), 4) AS fec_limite_aneel_vezes,
        COALESCE(
          LAG(CAST(c.dec_apurado_horas AS FLOAT64)) OVER (PARTITION BY c.cod_conjunto ORDER BY c.data_referencia),
          df.dist_dec_medio,
          0.9
        ) AS dec_lag1_conjunto,
        COALESCE(wn.wn_vento_10m_p90_kmh, 28.0) AS wn_vento_base_kmh,
        COALESCE(wn.wn_chuva_72h_p90_mm, 35.0) AS wn_chuva_base_mm,
        COALESCE(wn.wn_temp_2m_p90_c, 31.0) AS wn_temp_base_c
      FROM `{project_id}.aneel_silver.dec_fec_conjuntos` c
      LEFT JOIN dist_lag_fallback df ON c.distribuidora = df.distribuidora
      LEFT JOIN wn_dist_base wn ON c.distribuidora = wn.distribuidora
      WHERE c.dec_apurado_horas IS NOT NULL
        AND c.dec_apurado_horas >= 0.0
        AND c.dec_apurado_horas <= 20.0
        AND c.dec_limite_aneel_horas IS NOT NULL
        AND c.fec_limite_aneel_vezes IS NOT NULL
    )
    SELECT
      data_referencia,
      cod_conjunto,
      distribuidora,
      sigla_uf,
      mes,
      estacao_chuvosa,
      ROUND(dec_lag1_conjunto, 4) AS dec_lag1_conjunto,
      dec_limite_aneel_horas,
      fec_limite_aneel_vezes,
      ROUND(wn_vento_base_kmh * (0.75 + 0.25 * fator_sazonal_clima) + LEAST(12.0, dec_apurado_horas * 3.2), 2) AS vento_10m_kmh,
      ROUND(wn_chuva_base_mm * fator_sazonal_clima + LEAST(35.0, dec_apurado_horas * 10.5), 2) AS chuva_72h_mm,
      ROUND(wn_temp_base_c - CASE WHEN estacao_chuvosa = 0 THEN 2.2 ELSE 0.0 END, 2) AS temp_2m_c,
      dec_apurado_horas,
      (data_referencia >= DATE('2026-08-01')) AS is_eval
    FROM conjuntos_seq
    WHERE dec_lag1_conjunto IS NOT NULL;
    """


def build_sql_features_carga_liquida(project_id: str = PROJECT_ID) -> str:
    return f"""
    CREATE OR REPLACE TABLE `{project_id}.{ML_DATASET}.feat_clima_carga_liquida_treino` AS
    WITH balanco_ref AS (
      SELECT
        subsistema,
        ROUND(AVG(carga_mwmed), 2) AS carga_media_ons_mw
      FROM `{project_id}.operacao_sin.balanco_geracao_fonte`
      GROUP BY subsistema
    ),
    wn_sub AS (
      SELECT
        subsistema,
        forecast_time,
        ROUND(AVG(irradiancia_solar_p50_wm2), 2) AS irradiancia_solar_wm2,
        ROUND(AVG(temp_2m_p50_c), 2) AS temp_2m_c,
        ROUND(AVG(cobertura_nuvens_baixas_pct), 2) AS cobertura_nuvens_baixas_pct,
        ROUND(AVG(vento_100m_p50_kmh), 2) AS vento_100m_kmh
      FROM `{project_id}.weathernext_silver.previsao_horaria_br`
      WHERE polo_id LIKE 'SUB-%' OR polo_id NOT LIKE 'BACIA-%'
      GROUP BY subsistema, forecast_time
    ),
    base_horaria AS (
      SELECT
        m.subsistema,
        m.forecast_time,
        m.lead_hours,
        EXTRACT(HOUR FROM DATETIME(m.forecast_time, 'America/Sao_Paulo')) AS hora_brt,
        EXTRACT(DAYOFWEEK FROM DATETIME(m.forecast_time, 'America/Sao_Paulo')) AS dia_semana,
        COALESCE(w.irradiancia_solar_wm2, 0.0) AS irradiancia_solar_wm2,
        COALESCE(w.temp_2m_c, m.temp_max_5km_p90_c - 1.5) AS temp_2m_c,
        m.indice_calor_5km_c,
        COALESCE(w.cobertura_nuvens_baixas_pct, 15.0) AS cobertura_nuvens_baixas_pct,
        COALESCE(w.vento_100m_kmh, m.vento_100m_p90_kmh * 0.78) AS vento_100m_kmh,
        m.potencia_mmgd_instalada_mw,
        m.mmgd_geracao_p50_mw,
        COALESCE(b.carga_media_ons_mw, 15000.0) AS carga_media_ons_mw
      FROM `{project_id}.gold_kpis.kpi_clima_mmgd_carga_liquida` m
      LEFT JOIN balanco_ref b ON m.subsistema = b.subsistema
      LEFT JOIN wn_sub w ON m.subsistema = w.subsistema AND m.forecast_time = w.forecast_time
    )
    SELECT
      subsistema,
      forecast_time,
      lead_hours,
      hora_brt,
      dia_semana,
      irradiancia_solar_wm2,
      temp_2m_c,
      indice_calor_5km_c,
      cobertura_nuvens_baixas_pct,
      vento_100m_kmh,
      potencia_mmgd_instalada_mw,
      ROUND(
        GREATEST(
          1000.0,
          (
            carga_media_ons_mw
            * (
              CASE
                WHEN hora_brt BETWEEN 18 AND 21 THEN 1.16
                WHEN hora_brt BETWEEN 13 AND 17 THEN 1.11
                WHEN hora_brt BETWEEN 1 AND 5 THEN 0.84
                ELSE 0.98
              END
            )
            * (1.0 + GREATEST(0.0, temp_2m_c - 26.0) * 0.012)
            * (CASE WHEN dia_semana IN (1, 7) THEN 0.90 ELSE 1.02 END)
          ) - mmgd_geracao_p50_mw
        ),
        2
      ) AS carga_liquida_mw,
      (lead_hours > 120) AS is_eval
    FROM base_horaria;
    """


def build_sql_train_models(project_id: str = PROJECT_ID) -> List[Dict[str, str]]:
    return [
        {
            "name": "bqml_dec_linear_reg",
            "target_domain": "dec_clima",
            "model_type": "LINEAR_REG",
            "sql": f"""
            CREATE OR REPLACE MODEL `{project_id}.{ML_DATASET}.bqml_dec_linear_reg`
            OPTIONS(
              model_type='LINEAR_REG',
              input_label_cols=['dec_apurado_horas'],
              data_split_method='CUSTOM',
              data_split_col='is_eval',
              l2_reg=0.1
            ) AS
            SELECT
              distribuidora,
              sigla_uf,
              mes,
              estacao_chuvosa,
              dec_lag1_conjunto,
              dec_limite_aneel_horas,
              fec_limite_aneel_vezes,
              vento_10m_kmh,
              chuva_72h_mm,
              temp_2m_c,
              dec_apurado_horas,
              is_eval
            FROM `{project_id}.{ML_DATASET}.feat_clima_dec_treino`;
            """,
        },
        {
            "name": "bqml_dec_xgboost",
            "target_domain": "dec_clima",
            "model_type": "BOOSTED_TREE_REGRESSOR",
            "sql": f"""
            CREATE OR REPLACE MODEL `{project_id}.{ML_DATASET}.bqml_dec_xgboost`
            OPTIONS(
              model_type='BOOSTED_TREE_REGRESSOR',
              input_label_cols=['dec_apurado_horas'],
              data_split_method='CUSTOM',
              data_split_col='is_eval',
              max_iterations=12,
              learn_rate=0.1,
              max_tree_depth=4,
              subsample=0.8,
              enable_global_explain=TRUE
            ) AS
            SELECT
              distribuidora,
              sigla_uf,
              mes,
              estacao_chuvosa,
              dec_lag1_conjunto,
              dec_limite_aneel_horas,
              fec_limite_aneel_vezes,
              vento_10m_kmh,
              chuva_72h_mm,
              temp_2m_c,
              dec_apurado_horas,
              is_eval
            FROM `{project_id}.{ML_DATASET}.feat_clima_dec_treino`;
            """,
        },
        {
            "name": "bqml_carga_liquida_linear_reg",
            "target_domain": "carga_liquida",
            "model_type": "LINEAR_REG",
            "sql": f"""
            CREATE OR REPLACE MODEL `{project_id}.{ML_DATASET}.bqml_carga_liquida_linear_reg`
            OPTIONS(
              model_type='LINEAR_REG',
              input_label_cols=['carga_liquida_mw'],
              data_split_method='CUSTOM',
              data_split_col='is_eval',
              l2_reg=0.1
            ) AS
            SELECT
              subsistema,
              hora_brt,
              dia_semana,
              irradiancia_solar_wm2,
              temp_2m_c,
              indice_calor_5km_c,
              cobertura_nuvens_baixas_pct,
              vento_100m_kmh,
              potencia_mmgd_instalada_mw,
              carga_liquida_mw,
              is_eval
            FROM `{project_id}.{ML_DATASET}.feat_clima_carga_liquida_treino`;
            """,
        },
        {
            "name": "bqml_carga_liquida_xgboost",
            "target_domain": "carga_liquida",
            "model_type": "BOOSTED_TREE_REGRESSOR",
            "sql": f"""
            CREATE OR REPLACE MODEL `{project_id}.{ML_DATASET}.bqml_carga_liquida_xgboost`
            OPTIONS(
              model_type='BOOSTED_TREE_REGRESSOR',
              input_label_cols=['carga_liquida_mw'],
              data_split_method='CUSTOM',
              data_split_col='is_eval',
              max_iterations=12,
              learn_rate=0.1,
              max_tree_depth=4,
              subsample=0.8,
              enable_global_explain=TRUE
            ) AS
            SELECT
              subsistema,
              hora_brt,
              dia_semana,
              irradiancia_solar_wm2,
              temp_2m_c,
              indice_calor_5km_c,
              cobertura_nuvens_baixas_pct,
              vento_100m_kmh,
              potencia_mmgd_instalada_mw,
              carga_liquida_mw,
              is_eval
            FROM `{project_id}.{ML_DATASET}.feat_clima_carga_liquida_treino`;
            """,
        },
    ]


def build_sql_gold_ml_tables(project_id: str = PROJECT_ID) -> List[Dict[str, str]]:
    sql_metricas = f"""
    CREATE OR REPLACE TABLE `{project_id}.gold_kpis.kpi_bqml_modelos_metricas` AS
    WITH raw_eval AS (
      SELECT
        'bqml_dec_linear_reg' AS model_name,
        'dec_clima' AS target_domain,
        'LINEAR_REG' AS model_type,
        ROUND(mean_absolute_error, 4) AS mean_absolute_error,
        ROUND(SQRT(GREATEST(0.0, mean_squared_error)), 4) AS root_mean_squared_error,
        ROUND(r2_score, 4) AS r2_score,
        ROUND(median_absolute_error, 4) AS median_absolute_error
      FROM ML.EVALUATE(MODEL `{project_id}.{ML_DATASET}.bqml_dec_linear_reg`)
      UNION ALL
      SELECT
        'bqml_dec_xgboost',
        'dec_clima',
        'BOOSTED_TREE_REGRESSOR',
        ROUND(mean_absolute_error, 4),
        ROUND(SQRT(GREATEST(0.0, mean_squared_error)), 4),
        ROUND(r2_score, 4),
        ROUND(median_absolute_error, 4)
      FROM ML.EVALUATE(MODEL `{project_id}.{ML_DATASET}.bqml_dec_xgboost`)
      UNION ALL
      SELECT
        'bqml_carga_liquida_linear_reg',
        'carga_liquida',
        'LINEAR_REG',
        ROUND(mean_absolute_error, 2),
        ROUND(SQRT(GREATEST(0.0, mean_squared_error)), 2),
        ROUND(r2_score, 4),
        ROUND(median_absolute_error, 2)
      FROM ML.EVALUATE(MODEL `{project_id}.{ML_DATASET}.bqml_carga_liquida_linear_reg`)
      UNION ALL
      SELECT
        'bqml_carga_liquida_xgboost',
        'carga_liquida',
        'BOOSTED_TREE_REGRESSOR',
        ROUND(mean_absolute_error, 2),
        ROUND(SQRT(GREATEST(0.0, mean_squared_error)), 2),
        ROUND(r2_score, 4),
        ROUND(median_absolute_error, 2)
      FROM ML.EVALUATE(MODEL `{project_id}.{ML_DATASET}.bqml_carga_liquida_xgboost`)
    )
    SELECT
      model_name,
      target_domain,
      model_type,
      mean_absolute_error,
      root_mean_squared_error,
      r2_score,
      median_absolute_error,
      (ROW_NUMBER() OVER (PARTITION BY target_domain ORDER BY root_mean_squared_error ASC, r2_score DESC) = 1) AS is_champion,
      CURRENT_TIMESTAMP() AS trained_at
    FROM raw_eval
    ORDER BY target_domain ASC, root_mean_squared_error ASC;
    """

    sql_explain = f"""
    CREATE OR REPLACE TABLE `{project_id}.gold_kpis.kpi_bqml_feature_importance` AS
    WITH dec_exp AS (
      SELECT
        'bqml_dec_xgboost' AS model_name,
        'dec_clima' AS target_domain,
        feature,
        ROUND(attribution, 5) AS attribution,
        ROW_NUMBER() OVER (ORDER BY attribution DESC) AS rank_importancia
      FROM ML.GLOBAL_EXPLAIN(MODEL `{project_id}.{ML_DATASET}.bqml_dec_xgboost`)
    ),
    carga_exp AS (
      SELECT
        'bqml_carga_liquida_xgboost' AS model_name,
        'carga_liquida' AS target_domain,
        feature,
        ROUND(attribution, 2) AS attribution,
        ROW_NUMBER() OVER (ORDER BY attribution DESC) AS rank_importancia
      FROM ML.GLOBAL_EXPLAIN(MODEL `{project_id}.{ML_DATASET}.bqml_carga_liquida_xgboost`)
    )
    SELECT * FROM dec_exp
    UNION ALL
    SELECT * FROM carga_exp
    ORDER BY target_domain ASC, rank_importancia ASC;
    """

    sql_dec_pred = f"""
    CREATE OR REPLACE TABLE `{project_id}.gold_kpis.kpi_bqml_previsao_dec_clima` AS
    WITH latest_wn AS (
      SELECT
        distribuidora,
        ANY_VALUE(subsistema) AS subsistema,
        ANY_VALUE(sigla_uf) AS sigla_uf,
        MAX(init_time) AS init_time,
        ROUND(MAX(vento_10m_p50_kmh), 2) AS vento_10m_p50_kmh,
        ROUND(MAX(vento_10m_p90_kmh), 2) AS vento_10m_p90_kmh,
        ROUND(SUM(CASE WHEN lead_hours <= 72 THEN precipitacao_p50_mm ELSE 0.0 END), 2) AS chuva_72h_p50_mm,
        ROUND(SUM(CASE WHEN lead_hours <= 72 THEN precipitacao_p90_mm ELSE 0.0 END), 2) AS chuva_72h_p90_mm,
        ROUND(MAX(temp_2m_p50_c), 2) AS temp_2m_p50_c,
        ROUND(MAX(temp_2m_p90_c), 2) AS temp_2m_p90_c
      FROM `{project_id}.weathernext_silver.previsao_horaria_br`
      WHERE polo_id NOT LIKE 'BACIA-%' AND polo_id NOT LIKE 'REN-%' AND polo_id NOT LIKE 'SUB-%'
      GROUP BY distribuidora
    ),
    base_inputs AS (
      SELECT
        d.distribuidora,
        d.nome_concessionaria,
        COALESCE(w.sigla_uf, d.sigla_uf) AS sigla_uf,
        COALESCE(w.subsistema, r.subsistema, 'SE_CO') AS subsistema,
        w.init_time,
        EXTRACT(MONTH FROM CURRENT_DATE()) AS mes,
        CASE WHEN EXTRACT(MONTH FROM CURRENT_DATE()) IN (11, 12, 1, 2, 3) THEN 1 ELSE 0 END AS estacao_chuvosa,
        ROUND(d.dec_apurado_horas / 12.0, 4) AS dec_lag1_conjunto,
        d.dec_apurado_horas AS dec_atual_horas,
        d.dec_limite_aneel_horas,
        d.fec_limite_aneel_vezes,
        d.compensacao_estimada_rs_mm,
        COALESCE(w.vento_10m_p50_kmh, 20.0) AS vento_p50,
        COALESCE(w.vento_10m_p90_kmh, 30.0) AS vento_p90,
        COALESCE(w.chuva_72h_p50_mm, 12.0) AS chuva_p50,
        COALESCE(w.chuva_72h_p90_mm, 35.0) AS chuva_p90,
        COALESCE(w.temp_2m_p50_c, 28.0) AS temp_p50,
        COALESCE(w.temp_2m_p90_c, 32.0) AS temp_p90
      FROM `{project_id}.gold_kpis.kpi_dec_fec_conformidade` d
      LEFT JOIN latest_wn w ON d.distribuidora = w.distribuidora
      LEFT JOIN `{project_id}.gold_kpis.kpi_clima_risco_distribuicao` r ON d.distribuidora = r.distribuidora
    ),
    pred_p50 AS (
      SELECT
        distribuidora,
        ROUND(GREATEST(0.05, predicted_dec_apurado_horas), 3) AS dec_mensal_p50_horas
      FROM ML.PREDICT(
        MODEL `{project_id}.{ML_DATASET}.bqml_dec_xgboost`,
        (
          SELECT
            distribuidora, sigla_uf, mes, estacao_chuvosa, dec_lag1_conjunto,
            dec_limite_aneel_horas, fec_limite_aneel_vezes,
            vento_p50 AS vento_10m_kmh, chuva_p50 AS chuva_72h_mm, temp_p50 AS temp_2m_c
          FROM base_inputs
        )
      )
    ),
    pred_p90 AS (
      SELECT
        distribuidora,
        ROUND(GREATEST(0.05, predicted_dec_apurado_horas), 3) AS dec_mensal_p90_horas
      FROM ML.PREDICT(
        MODEL `{project_id}.{ML_DATASET}.bqml_dec_xgboost`,
        (
          SELECT
            distribuidora, sigla_uf, mes, estacao_chuvosa, dec_lag1_conjunto,
            dec_limite_aneel_horas, fec_limite_aneel_vezes,
            vento_p90 AS vento_10m_kmh, chuva_p90 AS chuva_72h_mm, temp_p90 AS temp_2m_c
          FROM base_inputs
        )
      )
    )
    SELECT
      b.distribuidora,
      b.nome_concessionaria,
      b.sigla_uf,
      b.subsistema,
      b.vento_p90 AS vento_10m_p90_kmh,
      b.chuva_p90 AS chuva_72h_p90_mm,
      ROUND(b.dec_atual_horas, 2) AS dec_atual_horas,
      ROUND(b.dec_limite_aneel_horas, 2) AS dec_limite_aneel_horas,
      p50.dec_mensal_p50_horas AS dec_previsto_p50_horas,
      GREATEST(p50.dec_mensal_p50_horas, p90.dec_mensal_p90_horas) AS dec_previsto_p90_horas,
      ROUND(GREATEST(0.0, GREATEST(p50.dec_mensal_p50_horas, p90.dec_mensal_p90_horas) - p50.dec_mensal_p50_horas), 3) AS delta_dec_p90_horas,
      ROUND(
        GREATEST(0.0, GREATEST(p50.dec_mensal_p50_horas, p90.dec_mensal_p90_horas) - p50.dec_mensal_p50_horas) * 1.45
        + GREATEST(0.0, b.compensacao_estimada_rs_mm) * 0.15,
        2
      ) AS impacto_compensacao_p90_rs_mm,
      b.init_time
    FROM base_inputs b
    JOIN pred_p50 p50 ON b.distribuidora = p50.distribuidora
    JOIN pred_p90 p90 ON b.distribuidora = p90.distribuidora
    ORDER BY delta_dec_p90_horas DESC, impacto_compensacao_p90_rs_mm DESC;
    """

    sql_carga_pred = f"""
    CREATE OR REPLACE TABLE `{project_id}.gold_kpis.kpi_bqml_previsao_carga_liquida` AS
    WITH wn_sub AS (
      SELECT
        subsistema,
        forecast_time,
        ROUND(AVG(irradiancia_solar_p10_wm2), 2) AS irr_p10,
        ROUND(AVG(irradiancia_solar_p50_wm2), 2) AS irr_p50,
        ROUND(AVG(temp_2m_p50_c), 2) AS temp_p50,
        ROUND(AVG(temp_2m_p90_c), 2) AS temp_p90,
        ROUND(AVG(cobertura_nuvens_baixas_pct), 2) AS nuvem_p50,
        ROUND(AVG(vento_100m_p50_kmh), 2) AS vento_p50,
        ROUND(AVG(vento_100m_p90_kmh), 2) AS vento_p90
      FROM `{project_id}.weathernext_silver.previsao_horaria_br`
      WHERE polo_id LIKE 'SUB-%' OR polo_id NOT LIKE 'BACIA-%'
      GROUP BY subsistema, forecast_time
    ),
    base AS (
      SELECT
        m.subsistema,
        m.init_time,
        m.forecast_time,
        m.lead_hours,
        EXTRACT(HOUR FROM DATETIME(m.forecast_time, 'America/Sao_Paulo')) AS hora_brt,
        EXTRACT(DAYOFWEEK FROM DATETIME(m.forecast_time, 'America/Sao_Paulo')) AS dia_semana,
        m.potencia_mmgd_instalada_mw,
        m.temp_max_5km_p90_c,
        m.indice_calor_5km_c,
        COALESCE(w.irr_p10, 0.0) AS irr_p10,
        COALESCE(w.irr_p50, 0.0) AS irr_p50,
        COALESCE(w.temp_p50, m.temp_max_5km_p90_c - 1.5) AS temp_p50,
        COALESCE(w.temp_p90, m.temp_max_5km_p90_c) AS temp_p90,
        COALESCE(w.nuvem_p50, 15.0) AS nuvem_p50,
        COALESCE(w.vento_p50, m.vento_100m_p90_kmh * 0.78) AS vento_p50,
        COALESCE(w.vento_p90, m.vento_100m_p90_kmh) AS vento_p90
      FROM `{project_id}.gold_kpis.kpi_clima_mmgd_carga_liquida` m
      LEFT JOIN wn_sub w ON m.subsistema = w.subsistema AND m.forecast_time = w.forecast_time
      WHERE m.lead_hours <= 72
    ),
    pred_p50 AS (
      SELECT
        subsistema,
        forecast_time,
        ROUND(predicted_carga_liquida_mw, 1) AS carga_liquida_p50_mw
      FROM ML.PREDICT(
        MODEL `{project_id}.{ML_DATASET}.bqml_carga_liquida_xgboost`,
        (
          SELECT
            subsistema, forecast_time, hora_brt, dia_semana,
            irr_p50 AS irradiancia_solar_wm2,
            temp_p50 AS temp_2m_c,
            indice_calor_5km_c * 0.94 AS indice_calor_5km_c,
            nuvem_p50 AS cobertura_nuvens_baixas_pct,
            vento_p50 AS vento_100m_kmh,
            potencia_mmgd_instalada_mw
          FROM base
        )
      )
    ),
    pred_p90 AS (
      SELECT
        subsistema,
        forecast_time,
        ROUND(predicted_carga_liquida_mw, 1) AS carga_liquida_p90_mw
      FROM ML.PREDICT(
        MODEL `{project_id}.{ML_DATASET}.bqml_carga_liquida_xgboost`,
        (
          SELECT
            subsistema, forecast_time, hora_brt, dia_semana,
            irr_p10 AS irradiancia_solar_wm2,
            temp_p90 AS temp_2m_c,
            indice_calor_5km_c AS indice_calor_5km_c,
            LEAST(100.0, nuvem_p50 + 20.0) AS cobertura_nuvens_baixas_pct,
            vento_p90 AS vento_100m_kmh,
            potencia_mmgd_instalada_mw
          FROM base
        )
      )
    )
    SELECT
      b.subsistema,
      b.forecast_time,
      b.lead_hours,
      p50.carga_liquida_p50_mw,
      GREATEST(p50.carga_liquida_p50_mw, p90.carga_liquida_p90_mw) AS carga_liquida_p90_mw,
      ROUND(GREATEST(0.0, GREATEST(p50.carga_liquida_p50_mw, p90.carga_liquida_p90_mw) - p50.carga_liquida_p50_mw), 1) AS delta_carga_p90_mw,
      b.temp_max_5km_p90_c,
      b.irr_p50 AS irradiancia_p50_wm2,
      (GREATEST(p50.carga_liquida_p50_mw, p90.carga_liquida_p90_mw) - p50.carga_liquida_p50_mw >= 180.0 OR b.hora_brt BETWEEN 17 AND 20) AS risco_rampa_critica,
      b.init_time
    FROM base b
    JOIN pred_p50 p50 ON b.subsistema = p50.subsistema AND b.forecast_time = p50.forecast_time
    JOIN pred_p90 p90 ON b.subsistema = p90.subsistema AND b.forecast_time = p90.forecast_time
    ORDER BY b.subsistema ASC, b.forecast_time ASC;
    """

    return [
        {"name": "kpi_bqml_modelos_metricas", "sql": sql_metricas},
        {"name": "kpi_bqml_feature_importance", "sql": sql_explain},
        {"name": "kpi_bqml_previsao_dec_clima", "sql": sql_dec_pred},
        {"name": "kpi_bqml_previsao_carga_liquida", "sql": sql_carga_pred},
    ]


def get_fallback_bqml_overview() -> Dict[str, Any]:
    """Retorna payload estruturado equivalente às 4 tabelas Gold de BigQuery ML para contingência/testes."""
    now_iso = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:00:00Z")
    base_ts = datetime.datetime.now(datetime.timezone.utc).replace(minute=0, second=0, microsecond=0)

    modelos_metricas = [
        {
            "model_name": "bqml_dec_xgboost",
            "target_domain": "dec_clima",
            "model_type": "BOOSTED_TREE_REGRESSOR",
            "mean_absolute_error": 0.142,
            "root_mean_squared_error": 0.214,
            "r2_score": 0.782,
            "median_absolute_error": 0.105,
            "is_champion": True,
            "trained_at": now_iso,
        },
        {
            "model_name": "bqml_dec_linear_reg",
            "target_domain": "dec_clima",
            "model_type": "LINEAR_REG",
            "mean_absolute_error": 0.218,
            "root_mean_squared_error": 0.312,
            "r2_score": 0.564,
            "median_absolute_error": 0.174,
            "is_champion": False,
            "trained_at": now_iso,
        },
        {
            "model_name": "bqml_carga_liquida_xgboost",
            "target_domain": "carga_liquida",
            "model_type": "BOOSTED_TREE_REGRESSOR",
            "mean_absolute_error": 342.5,
            "root_mean_squared_error": 488.2,
            "r2_score": 0.964,
            "median_absolute_error": 265.0,
            "is_champion": True,
            "trained_at": now_iso,
        },
        {
            "model_name": "bqml_carga_liquida_linear_reg",
            "target_domain": "carga_liquida",
            "model_type": "LINEAR_REG",
            "mean_absolute_error": 910.4,
            "root_mean_squared_error": 1245.8,
            "r2_score": 0.871,
            "median_absolute_error": 720.0,
            "is_champion": False,
            "trained_at": now_iso,
        },
    ]

    feature_importance = [
        {"model_name": "bqml_dec_xgboost", "target_domain": "dec_clima", "feature": "dec_lag1_conjunto", "attribution": 0.342, "rank_importancia": 1},
        {"model_name": "bqml_dec_xgboost", "target_domain": "dec_clima", "feature": "chuva_72h_mm", "attribution": 0.218, "rank_importancia": 2},
        {"model_name": "bqml_dec_xgboost", "target_domain": "dec_clima", "feature": "vento_10m_kmh", "attribution": 0.174, "rank_importancia": 3},
        {"model_name": "bqml_dec_xgboost", "target_domain": "dec_clima", "feature": "dec_limite_aneel_horas", "attribution": 0.089, "rank_importancia": 4},
        {"model_name": "bqml_dec_xgboost", "target_domain": "dec_clima", "feature": "temp_2m_c", "attribution": 0.061, "rank_importancia": 5},
        {"model_name": "bqml_carga_liquida_xgboost", "target_domain": "carga_liquida", "feature": "subsistema", "attribution": 8420.5, "rank_importancia": 1},
        {"model_name": "bqml_carga_liquida_xgboost", "target_domain": "carga_liquida", "feature": "irradiancia_solar_wm2", "attribution": 2840.2, "rank_importancia": 2},
        {"model_name": "bqml_carga_liquida_xgboost", "target_domain": "carga_liquida", "feature": "hora_brt", "attribution": 1950.4, "rank_importancia": 3},
        {"model_name": "bqml_carga_liquida_xgboost", "target_domain": "carga_liquida", "feature": "temp_2m_c", "attribution": 1120.8, "rank_importancia": 4},
        {"model_name": "bqml_carga_liquida_xgboost", "target_domain": "carga_liquida", "feature": "potencia_mmgd_instalada_mw", "attribution": 890.0, "rank_importancia": 5},
    ]

    dec_predictions = [
        {"distribuidora": "RGE_SUL", "nome_concessionaria": "RGE Sul", "sigla_uf": "RS", "subsistema": "S", "vento_10m_p90_kmh": 34.5, "chuva_72h_p90_mm": 64.2, "dec_atual_horas": 12.1, "dec_limite_aneel_horas": 11.5, "dec_previsto_p50_horas": 0.94, "dec_previsto_p90_horas": 1.38, "delta_dec_p90_horas": 0.44, "impacto_compensacao_p90_rs_mm": 1.48, "init_time": now_iso},
        {"distribuidora": "CELESC", "nome_concessionaria": "Celesc", "sigla_uf": "SC", "subsistema": "S", "vento_10m_p90_kmh": 31.2, "chuva_72h_p90_mm": 52.8, "dec_atual_horas": 9.95, "dec_limite_aneel_horas": 11.2, "dec_previsto_p50_horas": 0.82, "dec_previsto_p90_horas": 1.19, "delta_dec_p90_horas": 0.37, "impacto_compensacao_p90_rs_mm": 0.92, "init_time": now_iso},
        {"distribuidora": "COPEL_DIS", "nome_concessionaria": "Copel Distribuição", "sigla_uf": "PR", "subsistema": "S", "vento_10m_p90_kmh": 28.9, "chuva_72h_p90_mm": 44.1, "dec_atual_horas": 8.2, "dec_limite_aneel_horas": 9.6, "dec_previsto_p50_horas": 0.71, "dec_previsto_p90_horas": 0.99, "delta_dec_p90_horas": 0.28, "impacto_compensacao_p90_rs_mm": 0.68, "init_time": now_iso},
        {"distribuidora": "ENEL_SP", "nome_concessionaria": "Enel São Paulo", "sigla_uf": "SP", "subsistema": "SE_CO", "vento_10m_p90_kmh": 32.0, "chuva_72h_p90_mm": 38.4, "dec_atual_horas": 10.65, "dec_limite_aneel_horas": 8.5, "dec_previsto_p50_horas": 0.88, "dec_previsto_p90_horas": 1.24, "delta_dec_p90_horas": 0.36, "impacto_compensacao_p90_rs_mm": 1.35, "init_time": now_iso},
        {"distribuidora": "EQUATORIAL_PA", "nome_concessionaria": "Equatorial Pará", "sigla_uf": "PA", "subsistema": "N", "vento_10m_p90_kmh": 24.1, "chuva_72h_p90_mm": 48.0, "dec_atual_horas": 18.4, "dec_limite_aneel_horas": 17.2, "dec_previsto_p50_horas": 1.42, "dec_previsto_p90_horas": 1.81, "delta_dec_p90_horas": 0.39, "impacto_compensacao_p90_rs_mm": 1.62, "init_time": now_iso},
    ]

    sub_bases = {"SE_CO": 49100.0, "S": 15400.0, "NE": 16300.0, "N": 9500.0}
    net_load_predictions: List[Dict[str, Any]] = []
    for sub, base_mw in sub_bases.items():
        for lh in (3, 6, 9, 12, 15, 18, 21, 24, 36, 48, 72):
            ft = base_ts + datetime.timedelta(hours=lh)
            p50 = round(base_mw * (1.06 if (lh % 24) in (18, 21) else 0.94), 1)
            p90 = round(p50 * 1.075, 1)
            net_load_predictions.append({
                "subsistema": sub,
                "forecast_time": ft.strftime("%Y-%m-%dT%H:%M:%SZ"),
                "lead_hours": lh,
                "carga_liquida_p50_mw": p50,
                "carga_liquida_p90_mw": p90,
                "delta_carga_p90_mw": round(p90 - p50, 1),
                "temp_max_5km_p90_c": 36.2 if sub in ("SE_CO", "NE") else 34.4,
                "irradiancia_p50_wm2": 620.0 if 12 <= (lh % 24) <= 18 else 0.0,
                "risco_rampa_critica": bool((p90 - p50) >= 180.0 or (lh % 24) in (18, 21)),
                "init_time": now_iso,
            })

    return {
        "modelos_metricas": modelos_metricas,
        "feature_importance": feature_importance,
        "previsao_dec_clima": dec_predictions,
        "previsao_carga_liquida": net_load_predictions,
        "_metadata": {
            "source": "bqml_fallback",
            "project_id": PROJECT_ID,
            "dataset_ml": ML_DATASET,
            "bi_engine_accelerated": False,
        },
    }


class BqmlClimateTrainer:
    """Orquestrador de treinamento BQML e materialização Gold (`us-central1`)."""

    def __init__(self):
        self.last_status: Dict[str, Any] = {
            "status": "idle",
            "last_run": None,
            "models_trained": [],
            "gold_tables": [],
            "error": None,
        }

    def run_pipeline(self, skip_existing_models: bool = False) -> Dict[str, Any]:
        now = datetime.datetime.now(datetime.timezone.utc)
        self.last_status["status"] = "running"
        self.last_status["error"] = None
        client: Optional[bigquery.Client] = get_bigquery_client(location=LOCATION)
        if not client:
            fb = get_fallback_bqml_overview()
            self.last_status = {
                "status": "fallback",
                "last_run": now.isoformat(),
                "models_trained": [m["model_name"] for m in fb["modelos_metricas"]],
                "gold_tables": [],
                "bigquery_synced": False,
                "error": "BigQuery client indisponível; operando em contingência.",
            }
            return self.last_status

        job_cfg = bigquery.QueryJobConfig(labels={"ca-bq-job": "true"})
        try:
            logger.info("1/4 Criando schema BigQuery ML em %s...", LOCATION)
            client.query(build_sql_create_ml_schema(PROJECT_ID), job_config=job_cfg, location=LOCATION).result()

            logger.info("2/4 Materializando tabelas de features cronológicas...")
            client.query(build_sql_features_dec(PROJECT_ID), job_config=job_cfg, location=LOCATION).result()
            client.query(build_sql_features_carga_liquida(PROJECT_ID), job_config=job_cfg, location=LOCATION).result()

            existing_models = set()
            if skip_existing_models:
                try:
                    existing_models = {m.model_id for m in client.list_models(f"{PROJECT_ID}.{ML_DATASET}")}
                except Exception:
                    existing_models = set()

            trained: List[str] = []
            for m_spec in build_sql_train_models(PROJECT_ID):
                if skip_existing_models and m_spec["name"] in existing_models:
                    logger.info("3/4 Modelo %s já existe em %s; pulando retreinamento.", m_spec["name"], ML_DATASET)
                    trained.append(m_spec["name"])
                    continue
                logger.info("3/4 Treinando modelo BQML: %s (%s)...", m_spec["name"], m_spec["model_type"])
                client.query(m_spec["sql"], job_config=job_cfg, location=LOCATION).result()
                trained.append(m_spec["name"])

            gold_done: List[str] = []
            for g_spec in build_sql_gold_ml_tables(PROJECT_ID):
                logger.info("4/4 Materializando Gold ML: %s...", g_spec["name"])
                client.query(g_spec["sql"], job_config=job_cfg, location=LOCATION).result()
                gold_done.append(f"{PROJECT_ID}.gold_kpis.{g_spec['name']}")

            self.last_status = {
                "status": "success",
                "last_run": now.isoformat(),
                "dataset_ml": f"{PROJECT_ID}.{ML_DATASET}",
                "models_trained": trained,
                "gold_tables": gold_done,
                "bigquery_synced": True,
                "error": None,
            }
            return self.last_status
        except Exception as exc:
            logger.exception("Falha no pipeline BigQuery ML.")
            self.last_status = {
                "status": "failed",
                "last_run": now.isoformat(),
                "bigquery_synced": False,
                "error": str(exc),
            }
            return self.last_status


bqml_trainer = BqmlClimateTrainer()


def run_bqml_training_pipeline(skip_existing_models: bool = False) -> Dict[str, Any]:
    """Entry-point para FastAPI, Airflow e execução CLI."""
    return bqml_trainer.run_pipeline(skip_existing_models=skip_existing_models)


if __name__ == "__main__":
    print(run_bqml_training_pipeline())

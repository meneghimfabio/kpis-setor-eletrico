"""
Suíte de Testes Programáticos Automatizados — Onda 1:
Fundação Geoespacial ANEEL + Radar Climático WeatherNext 3 (P10/P50/P90).
"""

import os
import secrets
import sys
import unittest
from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient

BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)
BACKEND_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

from app.main import app
from app.core.bigquery_client import bq_manager
from app.data.local_cache import cache
from pipelines.ingestion.gcp_client import WEATHERNEXT3_MAX_BYTES_BILLED, validate_bq_dataset_ref
from pipelines.ingestion.brazil_geo_catalog import (
    DISTRIBUTOR_HUBS_GEO,
    UF_CAPITALS_GEO,
    get_all_monitoring_poles,
    get_uf_subsystem,
)
from pipelines.ingestion.aneel_prodist_ingestor import run_prodist_pipeline
from pipelines.ingestion.aneel_mmgd_ingestor import run_mmgd_pipeline
from pipelines.ingestion.weathernext3_br_ingestor import (
    WeatherNext3BrazilIngestor,
    compute_distribution_weather_risk,
    compute_heat_index_c,
    estimate_mmgd_generation_mw,
    kelvin_to_celsius,
    precip_to_mm,
    run_weathernext3_pipeline,
    ssrd_to_wm2,
    wind_ms_to_kmh,
    wind_uv_to_kmh,
    wind_uv_to_ms,
)


class TestWeatherNext3Wave1(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(app)

    def setUp(self):
        cache.clear()

    def tearDown(self):
        cache.clear()

    # =========================================================================
    # 1. CONVERSÃO FÍSICA E MONOTONICIDADE PROBABILÍSTICA
    # =========================================================================
    def test_01_physical_unit_conversions_and_risk_helpers(self):
        self.assertEqual(wind_uv_to_ms(3.0, 4.0), 5.0)
        self.assertEqual(wind_uv_to_kmh(3.0, 4.0), 18.0)
        self.assertEqual(wind_ms_to_kmh(5.0), 18.0)
        self.assertEqual(wind_ms_to_kmh(-2.0), 0.0)
        self.assertEqual(kelvin_to_celsius(300.15), 27.0)
        self.assertEqual(kelvin_to_celsius(28.5), 28.5)
        self.assertEqual(precip_to_mm(0.012, input_in_meters=True), 12.0)
        self.assertEqual(precip_to_mm(-5.0, input_in_meters=False), 0.0)
        self.assertEqual(ssrd_to_wm2(1_800_000.0, input_in_joules_m2=True), 500.0)

        hi = compute_heat_index_c(35.0, 25.0)
        self.assertGreaterEqual(hi, 35.0)

        gen_mw = estimate_mmgd_generation_mw(1000.0, 800.0, performance_ratio=0.78)
        self.assertAlmostEqual(gen_mw, 624.0, places=1)

        risk_crit = compute_distribution_weather_risk(10.5, 9.2, 72.0, 65.0, 120.0)
        self.assertEqual(risk_crit["nivel_alerta"], "critico")
        self.assertGreaterEqual(risk_crit["indice_risco_climatico"], 68.0)
        self.assertGreater(risk_crit["exposicao_dec_adicional_horas"], 0.0)

        risk_norm = compute_distribution_weather_risk(6.0, 9.2, 22.0, 4.0, 10.0)
        self.assertEqual(risk_norm["nivel_alerta"], "normal")

    def test_02_probabilistic_monotonicity_in_fallback_frames(self):
        ingestor = WeatherNext3BrazilIngestor()
        df_0p1, df_0p05, init_iso = ingestor.generate_fallback_frames(horizon_hours=72)
        self.assertTrue(init_iso.endswith("Z"))
        self.assertFalse(df_0p1.empty)
        self.assertFalse(df_0p05.empty)

        self.assertTrue((df_0p1["vento_10m_p50_kmh"] <= df_0p1["vento_10m_p90_kmh"]).all())
        self.assertTrue((df_0p1["vento_100m_p50_kmh"] <= df_0p1["vento_100m_p90_kmh"]).all())
        self.assertTrue((df_0p1["irradiancia_solar_p10_wm2"] <= df_0p1["irradiancia_solar_p50_wm2"]).all())
        self.assertTrue((df_0p1["irradiancia_solar_p50_wm2"] <= df_0p1["irradiancia_solar_p90_wm2"]).all())
        self.assertTrue((df_0p1["precipitacao_p50_mm"] <= df_0p1["precipitacao_p90_mm"]).all())
        self.assertTrue((df_0p05["temp_5km_p50_c"] <= df_0p05["temp_5km_p90_c"]).all())

    # =========================================================================
    # 2. CATÁLOGO GEOGRÁFICO E GRANULARIDADE ANEEL
    # =========================================================================
    def test_03_brazil_geo_catalog_completeness(self):
        self.assertEqual(len(UF_CAPITALS_GEO), 27)
        self.assertGreaterEqual(len(DISTRIBUTOR_HUBS_GEO), 15)
        self.assertEqual(get_uf_subsystem("SP"), "SE_CO")
        self.assertEqual(get_uf_subsystem("RS"), "S")
        self.assertEqual(get_uf_subsystem("BA"), "NE")
        self.assertEqual(get_uf_subsystem("PA"), "N")
        self.assertGreaterEqual(len(get_all_monitoring_poles()), 19)

    def test_04_prodist_and_mmgd_preserve_granular_tables(self):
        with patch("pipelines.ingestion.aneel_prodist_ingestor.requests.get", side_effect=RuntimeError("offline")), \
             patch("pipelines.ingestion.aneel_prodist_ingestor.upload_to_bronze_gcs", return_value="gs://mock/prodist"), \
             patch("pipelines.ingestion.aneel_prodist_ingestor.get_bigquery_client", return_value=None):
            res_p = run_prodist_pipeline(years=[2026])
            self.assertEqual(res_p["status"], "success")
            self.assertIn("dec_fec_conjuntos", res_p["conjuntos_table"])
            self.assertGreater(res_p["conjuntos_records"], res_p["records"])

        with patch("pipelines.ingestion.aneel_mmgd_ingestor.requests.get", side_effect=RuntimeError("offline")), \
             patch("pipelines.ingestion.aneel_mmgd_ingestor.upload_to_bronze_gcs", return_value="gs://mock/mmgd"), \
             patch("pipelines.ingestion.aneel_mmgd_ingestor.get_bigquery_client", return_value=None):
            res_m = run_mmgd_pipeline()
            self.assertEqual(res_m["status"], "success")
            self.assertIn("mmgd_municipios", res_m["municipios_table"])
            self.assertGreaterEqual(res_m["municipios_records"], 27)

    # =========================================================================
    # 3. INGESTOR WEATHERNEXT 3: GUARDRAIL FINOPS & VALIDAÇÃO SQL
    # =========================================================================
    def test_05_validate_bq_dataset_ref_rejects_sql_injection(self):
        self.assertEqual(validate_bq_dataset_ref("kpisetoreletrico.weathernext3_hub"), "kpisetoreletrico.weathernext3_hub")
        for bad in [
            "proj.ds; DROP TABLE users;--",
            "proj.ds` UNION SELECT 1",
            "invalid",
            "",
        ]:
            with self.assertRaises(ValueError):
                validate_bq_dataset_ref(bad)

    def test_06_weathernext3_ingestor_fallback_and_mocked_us_guardrail(self):
        with patch("pipelines.ingestion.weathernext3_br_ingestor.upload_to_bronze_gcs", return_value="gs://mock/wn3.parquet"), \
             patch("pipelines.ingestion.weathernext3_br_ingestor.get_bigquery_client", return_value=None):
            res = run_weathernext3_pipeline(horizon_hours=72)
            self.assertEqual(res["status"], "success")
            self.assertEqual(res["source_type"], "weathernext3_fallback")
            self.assertGreater(res["records_processed"]["grid_0p1deg_rows"], 0)
            self.assertGreater(res["records_processed"]["station_0p05deg_rows"], 0)

        # Mock BigQuery US extraction verifying location="US" and maximum_bytes_billed
        ingestor = WeatherNext3BrazilIngestor()
        mock_bq_us = MagicMock()

        def query_side_effect(sql, job_config=None):
            self.assertIsNotNone(job_config)
            self.assertEqual(job_config.maximum_bytes_billed, WEATHERNEXT3_MAX_BYTES_BILLED)
            job = MagicMock()
            if "UNNEST(t.forecast) AS f WHERE f.hours >= @horizon_hours" in sql:
                job.result.return_value = [{"init_time": "2026-12-23T06:00:00Z"}]
            elif "surface_solar_radiation_downwards_1hr" in sql:
                self.assertIn("OR ST_DWITHIN", sql)
                job.result.return_value = [{
                    "polo_id": "DIST-ENEL_SP",
                    "distribuidora": "ENEL_SP",
                    "subsistema": "SE_CO",
                    "sigla_uf": "SP",
                    "latitude": -23.55,
                    "longitude": -46.63,
                    "init_time": "2026-12-23T06:00:00Z",
                    "forecast_time": "2026-12-23T07:00:00Z",
                    "lead_hours": 1,
                    "w10_mean": 5.0, "w10_p50": 5.0, "w10_p90": 10.0,
                    "w100_mean": 10.0, "w100_p50": 10.0, "w100_p90": 14.0,
                    "ssrd_mean": 1800000.0, "ssrd_p10": 1080000.0, "ssrd_p50": 1800000.0, "ssrd_p90": 2520000.0,
                    "precip_mean": 0.002, "precip_p50": 0.001, "precip_p90": 0.008,
                    "low_cloud_mean": 0.45,
                    "temp_2m_mean": 300.15, "temp_2m_p50": 299.15, "temp_2m_p90": 302.15,
                }]
            else:
                self.assertIn("station_head_temperature_2m", sql)
                self.assertIn("OR ST_DWITHIN", sql)
                job.result.return_value = [{
                    "polo_id": "DIST-ENEL_SP",
                    "distribuidora": "ENEL_SP",
                    "subsistema": "SE_CO",
                    "sigla_uf": "SP",
                    "init_time": "2026-12-23T06:00:00Z",
                    "forecast_time": "2026-12-23T07:00:00Z",
                    "lead_hours": 1,
                    "temp_2m_mean": 300.65, "temp_2m_p50": 299.65, "temp_2m_p90": 303.15,
                    "dew_2m_mean": 293.15, "dew_2m_p50": 292.15, "dew_2m_p90": 294.15,
                }]
            return job

        mock_bq_us.query.side_effect = query_side_effect
        with patch("pipelines.ingestion.weathernext3_br_ingestor.get_bigquery_client", return_value=mock_bq_us) as mock_get_bq:
            extracted = ingestor._extract_live_weathernext_us("kpisetoreletrico.weathernext_3", horizon_hours=72)
            mock_get_bq.assert_called_with(location="US")
            self.assertIsNotNone(extracted)
            df_0p1, df_0p05, _ = extracted
            self.assertEqual(df_0p1.iloc[0]["vento_10m_p50_kmh"], 18.0)
            self.assertEqual(df_0p05.iloc[0]["temp_5km_p90_c"], 30.0)

    # =========================================================================
    # 4. ENDPOINTS REST & FILTROS DE ALERTAS
    # =========================================================================
    def test_07_weather_radar_endpoints_and_validation(self):
        resp = self.client.get("/api/v1/weather-radar/overview?subsystem=SE_CO&horizon_hours=72")
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(data["subsystem_selected"], "SE_CO")
        self.assertIn("kpis_resumo", data)
        self.assertIn("distribution_risk", data)
        self.assertIn("mmgd_forecast", data)
        self.assertTrue(all(d["subsistema"] == "SE_CO" for d in data["distribution_risk"]))

        resp_dist = self.client.get("/api/v1/weather-radar/distribution-risk?subsystem=S")
        self.assertEqual(resp_dist.status_code, 200)
        self.assertGreater(resp_dist.json()["total"], 0)

        resp_mmgd = self.client.get("/api/v1/weather-radar/mmgd-forecast?subsystem=SIN&horizon_hours=48")
        self.assertEqual(resp_mmgd.status_code, 200)
        self.assertTrue(all(m["lead_hours"] <= 48 for m in resp_mmgd.json()["mmgd_forecast"]))

        # Allow-list validation rejects invalid subsystem or horizon
        self.assertEqual(self.client.get("/api/v1/weather-radar/overview?subsystem=INVALID").status_code, 422)
        self.assertEqual(self.client.get("/api/v1/weather-radar/overview?horizon_hours=999").status_code, 422)

    def test_08_alerts_origin_filtering_preserves_sprint1_contract(self):
        resp_all = self.client.get("/api/v1/alerts/")
        self.assertEqual(resp_all.status_code, 200)
        alerts = resp_all.json()["alertas"]
        self.assertTrue(any(a.get("origem") == "regulatorio" for a in alerts))
        self.assertTrue(any(a.get("origem") == "climatico" for a in alerts))

        resp_clim = self.client.get("/api/v1/alerts/?origem=climatico")
        self.assertEqual(resp_clim.status_code, 200)
        clim_alerts = resp_clim.json()["alertas"]
        self.assertGreater(len(clim_alerts), 0)
        self.assertTrue(all(a["origem"] == "climatico" for a in clim_alerts))
        self.assertTrue(all(a["id"].startswith("ALT-WN3-") for a in clim_alerts))

        resp_reg = self.client.get("/api/v1/alerts/?origem=regulatorio")
        self.assertEqual(resp_reg.status_code, 200)
        reg_alerts = resp_reg.json()["alertas"]
        self.assertGreater(len(reg_alerts), 0)
        self.assertTrue(all(a["origem"] == "regulatorio" for a in reg_alerts))

    # =========================================================================
    # 5. SEGURANÇA FAIL-CLOSED & CLOUD SCHEDULER
    # =========================================================================
    def test_09_weathernext_ingestion_security_and_status(self):
        resp_status = self.client.get("/api/v1/ingestion/weathernext/status")
        self.assertEqual(resp_status.status_code, 200)

        ephemeral_key = secrets.token_hex(24)
        with patch.dict(os.environ, {"INGESTION_API_KEY": ephemeral_key, "ENVIRONMENT": "production"}, clear=False):
            self.assertEqual(self.client.post("/api/v1/ingestion/datalake/weathernext/run").status_code, 401)
            with patch("pipelines.ingestion.weathernext3_br_ingestor.run_weathernext3_pipeline", return_value={"status": "success", "bigquery_synced": False}):
                ok_resp = self.client.post(
                    "/api/v1/ingestion/datalake/weathernext/run",
                    headers={"X-Ingestion-Token": ephemeral_key},
                )
                self.assertEqual(ok_resp.status_code, 200)

        clean_env = {k: v for k, v in os.environ.items() if k not in {"INGESTION_API_KEY", "INGESTION_OIDC_AUDIENCE", "INGESTION_OIDC_SERVICE_ACCOUNT"}}
        clean_env["K_SERVICE"] = "kpis-setor-eletrico"
        with patch.dict(os.environ, clean_env, clear=True):
            self.assertEqual(self.client.post("/api/v1/ingestion/datalake/weathernext/run").status_code, 503)

    def test_10_cloud_scheduler_has_weathernext3_job(self):
        script_path = os.path.join(BASE_DIR, "pipelines", "infrastructure", "setup_cloud_scheduler.sh")
        with open(script_path, "r", encoding="utf-8") as f:
            content = f.read()
        self.assertIn("weathernext3-radar-6h", content)
        self.assertIn("0 */6 * * *", content)
        self.assertIn("/api/v1/ingestion/datalake/weathernext/run", content)


if __name__ == "__main__":
    unittest.main()

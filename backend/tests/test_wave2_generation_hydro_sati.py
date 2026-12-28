import datetime
import os
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

import pandas as pd
from fastapi.testclient import TestClient

REPO_ROOT = Path(__file__).resolve().parents[2]
BACKEND_DIR = REPO_ROOT / "backend"
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.main import app
from backend.agents.ccee_guarantee_agent import CCEEGuaranteeAgent
from pipelines.ingestion.aneel_siga_ingestor import parse_siga_dataframe, build_curated_siga_fallback
from pipelines.ingestion.brazil_geo_catalog import (
    HYDRO_BASINS_GEO,
    RENEWABLE_COMPLEXES_GEO,
    get_all_monitoring_poles,
)
from pipelines.ingestion.ccee_live_ingestor import parse_constrained_off_dataframe
from pipelines.ingestion.ons_hidrologia_bacias_ingestor import (
    parse_balanco_dataframe,
    parse_ena_bacias_dataframe,
)
from pipelines.ingestion.weathernext3_br_ingestor import (
    estimate_curtailment_risk,
    solar_utility_capacity_factor,
    weathernext3_ingestor,
    wind_100m_capacity_factor,
)


class TestWave2GenerationHydroSati(unittest.TestCase):
    def setUp(self) -> None:
        self.client = TestClient(app)

    def test_geo_catalog_wave2_poles(self):
        self.assertEqual(len(HYDRO_BASINS_GEO), 8)
        self.assertEqual(len(RENEWABLE_COMPLEXES_GEO), 10)
        all_poles = get_all_monitoring_poles()
        self.assertEqual(len(all_poles), 37)
        pole_ids = {p["polo_id"] for p in all_poles}
        self.assertEqual(len(pole_ids), 37)
        self.assertIn("BACIA-PARANA", pole_ids)
        self.assertIn("REN-JOAO_CAMARA", pole_ids)

    def test_parse_siga_dataframe_and_fallback(self):
        df_raw = pd.DataFrame([
            {
                "NomEmpreendimento": "Eólica Teste Potiguar",
                "CodCEG": "EOL.CV.RN.001.01",
                "SigTipoGeracao": "EOL",
                "DscFaseUsina": "Operação",
                "SigUFPrincipal": "RN",
                "MdaPotenciaFiscalizadaKw": "120000,5",
                "NumCoordNEmpreendimento": "-5,5321",
                "NumCoordEEmpreendimento": "-35,8182",
                "DscMuninicpios": "João Câmara",
            },
            {
                "NomEmpreendimento": "UFV Em Construção",
                "CodCEG": "UFV.RS.MG.002.01",
                "SigTipoGeracao": "UFV",
                "DscFaseUsina": "Construção",
                "SigUFPrincipal": "MG",
                "MdaPotenciaFiscalizadaKw": "50000",
                "NumCoordNEmpreendimento": "-15,8",
                "NumCoordEEmpreendimento": "-43,3",
                "DscMuninicpios": "Janaúba",
            },
        ])
        parsed = parse_siga_dataframe(df_raw, ref_date=datetime.date(2026, 12, 23))
        self.assertEqual(len(parsed), 1)
        row = parsed.iloc[0]
        self.assertEqual(row["subsistema"], "NE")
        self.assertAlmostEqual(float(row["potencia_instalada_mw"]), 120.0, places=1)
        self.assertAlmostEqual(float(row["latitude"]), -5.5321, places=3)

        fb = build_curated_siga_fallback()
        self.assertGreaterEqual(len(fb), 10)
        self.assertIn("cod_ceg", fb.columns)

    def test_parse_ons_ena_bacias_and_balanco(self):
        df_ena = pd.DataFrame([
            {
                "nom_bacia": "Paraná",
                "ena_data": "2026-12-22",
                "ena_bruta_bacia_mwmed": 35400.0,
                "ena_bruta_bacia_percentualmlt": 92.5,
            },
            {
                "nom_bacia": "São Francisco",
                "ena_data": "2026-12-22",
                "ena_bruta_bacia_mwmed": 4100.0,
                "ena_bruta_bacia_percentualmlt": 68.0,
            },
        ])
        ena_parsed = parse_ena_bacias_dataframe(df_ena)
        self.assertEqual(len(ena_parsed), 2)
        sf_row = ena_parsed[ena_parsed["bacia_id"] == "SAO_FRANCISCO"].iloc[0]
        self.assertEqual(sf_row["classificacao_hidrologica"], "Seca Severa")

        df_bal = pd.DataFrame([
            {
                "id_subsistema": "NE",
                "din_instante": "2026-12-22 14:00:00",
                "val_gerhidraulica": 2500.0,
                "val_gertermica": 600.0,
                "val_gereolica": 12000.0,
                "val_gersolar": 4500.0,
                "val_carga": 14500.0,
            }
        ])
        bal_parsed = parse_balanco_dataframe(df_bal)
        self.assertEqual(len(bal_parsed), 1)
        self.assertEqual(bal_parsed.iloc[0]["subsistema"], "NE")
        self.assertAlmostEqual(float(bal_parsed.iloc[0]["geracao_eolica_mwmed"]), 12000.0)

    def test_parse_constrained_off_curtailment_reasons(self):
        df_coff = pd.DataFrame([
            {
                "id_subsistema": "NE",
                "val_geracao": 4000.0,
                "val_geracaoreferenciafinal": 5000.0,
                "cod_razaorestricao": "REL",
            },
            {
                "id_subsistema": "NE",
                "val_geracao": 4200.0,
                "val_geracaoreferenciafinal": 4800.0,
                "cod_razaorestricao": "REL",
            },
        ])
        records = parse_constrained_off_dataframe(df_coff, "Eólica")
        self.assertEqual(len(records), 1)
        rec = records[0]
        self.assertEqual(rec["subsistema"], "NE")
        self.assertEqual(rec["cod_razao_principal"], "REL")
        self.assertAlmostEqual(rec["gerada_gwh"], 4.1, places=1)
        self.assertAlmostEqual(rec["cortada_gwh"], 0.8, places=1)
        self.assertGreater(rec["taxa_curtailment_pct"], 10.0)

    def test_weathernext3_physical_curves_and_payload(self):
        self.assertEqual(wind_100m_capacity_factor(5.0), 0.0)  # < 3 m/s cut-in
        self.assertAlmostEqual(wind_100m_capacity_factor(45.0), 0.92)  # >= 12 m/s rated
        self.assertEqual(wind_100m_capacity_factor(95.0), 0.0)  # > 25 m/s cut-out

        self.assertEqual(solar_utility_capacity_factor(0.0), 0.0)
        self.assertAlmostEqual(solar_utility_capacity_factor(1000.0), 0.80)

        risk = estimate_curtailment_risk(2100.0, 1750.0, hist_curt_pct=10.0)
        self.assertEqual(risk["excedente_mw"], 350.0)
        self.assertEqual(risk["nivel_risco_curtailment"], "critico")

        payload = weathernext3_ingestor.get_fallback_generation_hydro_payload(horizon_hours=72)
        self.assertEqual(len(payload["renewable_complexes"]), 10)
        self.assertEqual(len(payload["hydro_basins"]), 8)
        self.assertIn("SE_CO", payload["sati_reference"])
        self.assertTrue(len(payload["renewable_series"]) > 0)

    def test_sati_agent_climatic_stress_test_decimal_and_maker_checker(self):
        agent = CCEEGuaranteeAgent(prudential_margin_rate=0.05)

        res_sim = agent.run_climatic_stress_test(
            ccee_code="AG_ENER_01",
            company_code="1000",
            assessment_date="2026-12-23",
            subsystem="SE_CO",
            base_consumption_mw=320.0,
            renewable_generation_mw=140.0,
            bilateral_contracts_mw=120.0,
            existing_guarantees_brl=45000.0,
            pld_base_brl_mwh=75.0,
            create_parked_document=False,
        )
        self.assertIsNone(res_sim["sap_parked_document"])
        self.assertEqual(res_sim["maker_checker_status"], "SIMULATED_ONLY")
        self.assertGreaterEqual(
            res_sim["scenarios"]["p90"]["required_additional_guarantee_brl"],
            res_sim["scenarios"]["p50"]["required_additional_guarantee_brl"],
        )
        self.assertGreaterEqual(
            res_sim["scenarios"]["p90"]["total_exposure_brl"],
            res_sim["scenarios"]["p50"]["total_exposure_brl"],
        )

        res_parked = agent.run_climatic_stress_test(
            ccee_code="AG_ENER_01",
            company_code="1000",
            assessment_date="2026-12-23",
            subsystem="SE_CO",
            base_consumption_mw=320.0,
            renewable_generation_mw=140.0,
            bilateral_contracts_mw=120.0,
            existing_guarantees_brl=45000.0,
            pld_base_brl_mwh=75.0,
            create_parked_document=True,
            parked_scenario="p90",
        )
        self.assertIsNotNone(res_parked["sap_parked_document"])
        self.assertTrue(str(res_parked["sap_parked_document"]).startswith("PARK-"))
        self.assertEqual(res_parked["maker_checker_status"], "PENDING_APPROVAL")

    def test_generation_hydro_and_sati_routes(self):
        r_ov = self.client.get("/api/v1/generation-hydro/overview?subsystem=NE&horizon_hours=72")
        self.assertEqual(r_ov.status_code, 200)
        body = r_ov.json()
        self.assertEqual(body["subsystem_selected"], "NE")
        self.assertTrue(all(c["subsistema"] == "NE" for c in body["renewable_complexes"]))
        self.assertTrue(all(pt["lead_hours"] <= 72 for pt in body["renewable_series"]))

        r_siga = self.client.get("/api/v1/generation-hydro/siga-plants?fonte=EOL")
        self.assertEqual(r_siga.status_code, 200)
        self.assertTrue(all(p["tipo_geracao"] == "EOL" for p in r_siga.json()["usinas"]))

        r_basins = self.client.get("/api/v1/generation-hydro/hydro-basins")
        self.assertEqual(r_basins.status_code, 200)
        self.assertEqual(r_basins.json()["total"], 8)

        r_ref = self.client.get("/api/v1/ccee/sati/reference?subsystem=SE_CO")
        self.assertEqual(r_ref.status_code, 200)
        self.assertIn("fator_pld_p90", r_ref.json()["reference"])

        r_sati = self.client.post(
            "/api/v1/ccee/sati/stress-test",
            json={
                "ccee_code": "AG_ENER_01",
                "company_code": "1000",
                "subsystem": "SE_CO",
                "base_consumption_mw": 300.0,
                "renewable_generation_mw": 120.0,
                "bilateral_contracts_mw": 110.0,
                "existing_guarantees_brl": 30000.0,
                "create_parked_document": False,
            },
        )
        self.assertEqual(r_sati.status_code, 200)
        self.assertIn("climatic_var_delta_brl", r_sati.json())

        # Validação de input (Pydantic allow-list / regex)
        r_bad = self.client.post(
            "/api/v1/ccee/sati/stress-test",
            json={"ccee_code": "INVALID;DROP", "subsystem": "XX", "base_consumption_mw": -10},
        )
        self.assertEqual(r_bad.status_code, 422)

    def test_wave2_ingestion_endpoints_fail_closed_in_production(self):
        with patch.dict(os.environ, {"ENVIRONMENT": "production", "INGESTION_API_KEY": ""}, clear=False):
            r1 = self.client.post("/api/v1/ingestion/datalake/siga/run")
            r2 = self.client.post("/api/v1/ingestion/datalake/hidrologia-bacias/run")
            self.assertEqual(r1.status_code, 503)
            self.assertEqual(r2.status_code, 503)

        with patch.dict(os.environ, {"ENVIRONMENT": "production", "INGESTION_API_KEY": "secret-wave2-key"}, clear=False):
            r_unauth = self.client.post("/api/v1/ingestion/datalake/siga/run")
            self.assertEqual(r_unauth.status_code, 401)

    def test_cloud_scheduler_script_contains_wave2_jobs_and_preserves_legacy_markers(self):
        script_path = REPO_ROOT / "pipelines" / "infrastructure" / "setup_cloud_scheduler.sh"
        content = script_path.read_text(encoding="utf-8")
        self.assertIn("aneel-siga-semanal", content)
        self.assertIn("ons-bacias-diario", content)
        self.assertIn("10 Jobs do Cloud Scheduler", content)
        self.assertIn("Jobs do Cloud Scheduler foram configurados com sucesso", content)


if __name__ == "__main__":
    unittest.main()

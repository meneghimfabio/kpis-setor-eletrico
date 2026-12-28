import os
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

REPO_ROOT = Path(__file__).resolve().parents[2]
BACKEND_DIR = REPO_ROOT / "backend"
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.main import app
from backend.agents.okf_copilot_agent import OkfCopilotAgent, OkfKnowledgeIndex
from pipelines.governance.verified_queries import AGENT_SPEC, build_verified_queries
from pipelines.ml.bqml_climate_models import (
    build_sql_train_models,
    get_fallback_bqml_overview,
)


class TestWave3CopilotBqmlOkf(unittest.TestCase):
    def setUp(self) -> None:
        self.client = TestClient(app)
        self.copilot = OkfCopilotAgent()

    def test_agent_spec_golden_rules_and_verified_queries(self):
        self.assertEqual(AGENT_SPEC["mutually_exclusive_mode"], "TABLES_ONLY")
        self.assertGreaterEqual(len(AGENT_SPEC["data_sources"]), 10)
        for src in AGENT_SPEC["data_sources"]:
            self.assertNotIn("GRAPH", src.upper())

        vqs = build_verified_queries("kpisetoreletrico")
        self.assertGreaterEqual(len(vqs), 12)
        for q in vqs:
            sql_up = q["sql"].upper()
            self.assertIn("ORDER BY", sql_up, f"Missing ORDER BY in {q['id']}")
            self.assertIn("IS NOT NULL", sql_up, f"Missing IS NOT NULL guard in {q['id']}")

    def test_okf_knowledge_index_loads_bundle(self):
        idx = OkfKnowledgeIndex()
        summary = idx.get_catalog_summary()
        self.assertGreaterEqual(summary["okf_counts"]["datasets"], 4)
        self.assertGreaterEqual(summary["okf_counts"]["tables"], 25)
        self.assertGreaterEqual(summary["okf_counts"]["metrics"], 8)
        self.assertEqual(len(summary["verified_queries"]), 12)

        concepts = idx.search_concepts(["pld", "pvd", "dec", "mmgd"])
        self.assertTrue(len(concepts) > 0)

    def test_bqml_model_sql_definitions_and_fallback(self):
        models = build_sql_train_models("kpisetoreletrico")
        self.assertEqual(len(models), 4)
        names = {m["name"] for m in models}
        self.assertEqual(
            names,
            {
                "bqml_dec_linear_reg",
                "bqml_dec_xgboost",
                "bqml_carga_liquida_linear_reg",
                "bqml_carga_liquida_xgboost",
            },
        )
        for m in models:
            self.assertIn("data_split_method='CUSTOM'", m["sql"])
            self.assertIn("data_split_col='is_eval'", m["sql"])

        fb = get_fallback_bqml_overview()
        self.assertEqual(len(fb["modelos_metricas"]), 4)
        self.assertEqual(sum(1 for m in fb["modelos_metricas"] if m["is_champion"]), 2)
        self.assertTrue(all(d["dec_previsto_p90_horas"] >= d["dec_previsto_p50_horas"] for d in fb["previsao_dec_clima"]))
        self.assertTrue(all(c["carga_liquida_p90_mw"] >= c["carga_liquida_p50_mw"] for c in fb["previsao_carga_liquida"]))

    def test_copilot_target_question_mcp_pvd_sul_p90(self):
        question = "Qual a exposição no MCP e risco de PVd nas nossas concessões caso o cenário P90 de chuva se confirme no Sul?"
        res = self.copilot.ask(question=question, scenario="P90", include_sql=True)
        self.assertFalse(res["disambiguation_needed"])
        self.assertEqual(res["subsystem"], "S")
        self.assertEqual(res["scenario"], "P90")
        self.assertIn("S", res["executive_summary"])
        self.assertTrue(len(res["structured_tables"]) >= 3)
        self.assertIsNotNone(res["chart_spec"])
        self.assertIn("vq_01_mcp_pvd_hidrologia_submercado", res["governance_trace"]["verified_queries_executed"])
        self.assertIn("vq_09_transmissao_pvd_concessoes", res["governance_trace"]["verified_queries_executed"])
        self.assertEqual(res["governance_trace"]["bq_job_labels"], {"ca-bq-job": "true"})

    def test_copilot_proactive_disambiguation_and_ml_queries(self):
        ambiguous = self.copilot.ask(question="como estamos?", scenario="P90")
        self.assertTrue(ambiguous["disambiguation_needed"])
        self.assertGreaterEqual(len(ambiguous["disambiguation_options"]), 3)
        self.assertEqual(ambiguous["governance_trace"]["sql_executed"], [])

        ml_res = self.copilot.ask(
            question="Qual modelo XGBoost ou Linear venceu no BigQuery ML e quais features explicam?",
            scenario="P90",
        )
        self.assertFalse(ml_res["disambiguation_needed"])
        self.assertIn("vq_07_bqml_comparativo_modelos", ml_res["governance_trace"]["verified_queries_executed"])
        self.assertIn("vq_08_bqml_feature_importance", ml_res["governance_trace"]["verified_queries_executed"])

    def test_copilot_api_endpoints_and_input_validation(self):
        r_ml = self.client.get("/api/v1/copilot/ml-models/overview")
        self.assertEqual(r_ml.status_code, 200)
        self.assertEqual(len(r_ml.json()["modelos_metricas"]), 4)

        r_okf = self.client.get("/api/v1/copilot/okf/catalog")
        self.assertEqual(r_okf.status_code, 200)
        self.assertEqual(len(r_okf.json()["verified_queries"]), 12)

        r_ask = self.client.post(
            "/api/v1/copilot/ask",
            json={
                "question": "Qual a exposição no MCP e risco de PVd nas nossas concessões caso o cenário P90 de chuva se confirme no Sul?",
                "scenario": "P90",
            },
        )
        self.assertEqual(r_ask.status_code, 200)
        self.assertEqual(r_ask.json()["subsystem"], "S")

        r_bad = self.client.post(
            "/api/v1/copilot/ask",
            json={"question": "x", "subsystem": "INVALID", "scenario": "P99"},
        )
        self.assertEqual(r_bad.status_code, 422)

    def test_bqml_ingestion_endpoint_fail_closed_in_production(self):
        with patch.dict(os.environ, {"ENVIRONMENT": "production", "INGESTION_API_KEY": ""}, clear=False):
            r1 = self.client.post("/api/v1/ingestion/datalake/bqml/run")
            self.assertEqual(r1.status_code, 503)

        with patch.dict(os.environ, {"ENVIRONMENT": "production", "INGESTION_API_KEY": "secret-wave3"}, clear=False):
            r2 = self.client.post("/api/v1/ingestion/datalake/bqml/run")
            self.assertEqual(r2.status_code, 401)

    def test_cloud_scheduler_contains_bqml_job_and_legacy_markers(self):
        script = (REPO_ROOT / "pipelines" / "infrastructure" / "setup_cloud_scheduler.sh").read_text(encoding="utf-8")
        self.assertIn("bqml-models-retrain-semanal", script)
        self.assertIn("10 Jobs do Cloud Scheduler", script)
        self.assertIn("Jobs do Cloud Scheduler foram configurados com sucesso", script)


if __name__ == "__main__":
    unittest.main()

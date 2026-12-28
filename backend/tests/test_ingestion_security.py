"""
Testes automatizados de seguranca e controle FinOps para os endpoints de ingestao:
- Exigencia de X-Ingestion-Token quando INGESTION_API_KEY esta definida
- Validacao criptografica de OIDC Bearer quando INGESTION_OIDC_AUDIENCE esta definida
- Politica fail-closed em producao (ENVIRONMENT=production ou K_SERVICE do Cloud Run)
- Manutencao dos endpoints GET /status acessiveis para observabilidade
"""

import os
import secrets
import sys
import unittest
from unittest.mock import patch
from fastapi.testclient import TestClient

BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from app.main import app


class TestIngestionSecurity(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(app)

    def test_01_post_requires_valid_token_when_api_key_configured(self):
        """Rejeita requisicoes sem header ou com token invalido quando INGESTION_API_KEY esta ativa."""
        ephemeral_key = secrets.token_hex(24)
        wrong_key = secrets.token_hex(24)

        with patch.dict(
            os.environ,
            {"INGESTION_API_KEY": ephemeral_key, "ENVIRONMENT": "production"},
            clear=False,
        ):
            resp_missing = self.client.post("/api/v1/ingestion/ccee/run")
            self.assertEqual(resp_missing.status_code, 401)

            resp_wrong = self.client.post(
                "/api/v1/ingestion/ccee/run",
                headers={"X-Ingestion-Token": wrong_key},
            )
            self.assertEqual(resp_wrong.status_code, 401)

            with patch("app.api.routes_ingestion.ccee_ingestor.run_pipeline", return_value={"status": "ok"}) as mock_run:
                resp_ok = self.client.post(
                    "/api/v1/ingestion/ccee/run",
                    headers={"X-Ingestion-Token": ephemeral_key},
                )
                self.assertEqual(resp_ok.status_code, 200)
                mock_run.assert_called_once()

    def test_02_fail_closed_in_production_without_configured_auth(self):
        """Bloqueia (503) endpoints POST em producao/Cloud Run se nenhuma chave ou OIDC estiver configurada."""
        clean_env = {
            k: v
            for k, v in os.environ.items()
            if k not in {"INGESTION_API_KEY", "INGESTION_OIDC_AUDIENCE", "INGESTION_OIDC_SERVICE_ACCOUNT", "K_SERVICE", "ENVIRONMENT"}
        }
        clean_env["K_SERVICE"] = "kpis-setor-eletrico"

        with patch.dict(os.environ, clean_env, clear=True):
            resp = self.client.post("/api/v1/ingestion/datalake/run")
            self.assertEqual(resp.status_code, 503)

    def test_03_oidc_bearer_token_verification_and_email_check(self):
        """Aceita Bearer OIDC valido com email verificado e rejeita service account divergente."""
        expected_sa = "scheduler@kpisetoreletrico.iam.gserviceaccount.com"
        audience = "https://kpis-setor-eletrico-623774526601.us-central1.run.app"
        fake_jwt = secrets.token_urlsafe(32)

        env_vars = {
            "INGESTION_OIDC_AUDIENCE": audience,
            "INGESTION_OIDC_SERVICE_ACCOUNT": expected_sa,
            "ENVIRONMENT": "production",
        }
        with patch.dict(os.environ, env_vars, clear=False):
            with patch("google.oauth2.id_token.verify_oauth2_token", return_value={"email": "outro@evil.com", "email_verified": True}):
                resp_bad_sa = self.client.post(
                    "/api/v1/ingestion/ccee/run",
                    headers={"Authorization": f"Bearer {fake_jwt}"},
                )
                self.assertEqual(resp_bad_sa.status_code, 401)

            with patch("google.oauth2.id_token.verify_oauth2_token", return_value={"email": expected_sa, "email_verified": True}), \
                 patch("app.api.routes_ingestion.ccee_ingestor.run_pipeline", return_value={"status": "ok"}):
                resp_good_sa = self.client.post(
                    "/api/v1/ingestion/ccee/run",
                    headers={"Authorization": f"Bearer {fake_jwt}"},
                )
                self.assertEqual(resp_good_sa.status_code, 200)

    def test_04_get_status_remains_accessible_for_observability(self):
        """Mantem endpoints GET /status acessiveis mesmo com protecao ativa nos POSTs."""
        ephemeral_key = secrets.token_hex(24)
        with patch.dict(
            os.environ,
            {"INGESTION_API_KEY": ephemeral_key, "ENVIRONMENT": "production"},
            clear=False,
        ):
            resp = self.client.get("/api/v1/ingestion/ccee/status")
            self.assertEqual(resp.status_code, 200)

    def test_05_local_dev_allows_mocked_post_without_token(self):
        """Em desenvolvimento local (sem K_SERVICE e sem ENVIRONMENT=production), permite testes locais."""
        clean_env = {
            k: v
            for k, v in os.environ.items()
            if k not in {"INGESTION_API_KEY", "INGESTION_OIDC_AUDIENCE", "INGESTION_OIDC_SERVICE_ACCOUNT", "K_SERVICE", "ENVIRONMENT"}
        }
        clean_env["ENVIRONMENT"] = "development"

        with patch.dict(os.environ, clean_env, clear=True), \
             patch("app.api.routes_ingestion.ccee_ingestor.run_pipeline", return_value={"status": "ok"}):
            resp = self.client.post("/api/v1/ingestion/ccee/run")
            self.assertEqual(resp.status_code, 200)


if __name__ == "__main__":
    unittest.main()

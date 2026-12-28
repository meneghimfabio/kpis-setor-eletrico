import hmac
import logging
import os
from typing import Any, Dict, List, Optional
from fastapi import APIRouter, BackgroundTasks, Depends, Header, HTTPException, Query
from pydantic import BaseModel
from app.ingestion.ons_sin import ons_ingestor
from app.ingestion.ccee_market import ccee_ingestor
from app.ingestion.aneel_distribution import aneel_ingestor
from app.ingestion.aneel_perdas_mmgd import aneel_perdas_mmgd_ingestor

logger = logging.getLogger("routes_ingestion")

router = APIRouter(prefix="/ingestion", tags=["Ingestao de Dados"])


def _verify_google_oidc_token(authorization: Optional[str], audience: str, expected_email: str) -> bool:
    """Valida token OIDC Bearer emitido pelo Google Cloud Scheduler / IAM."""
    if not authorization or not authorization.startswith("Bearer "):
        return False
    token = authorization[7:].strip()
    if not token:
        return False
    try:
        from google.auth.transport import requests as google_requests
        from google.oauth2 import id_token

        claims = id_token.verify_oauth2_token(token, google_requests.Request(), audience=audience)
        if expected_email:
            email = claims.get("email", "")
            email_verified = claims.get("email_verified", False)
            if not email_verified or not hmac.compare_digest(str(email), expected_email):
                return False
        return True
    except Exception:
        # Nunca registrar o token nos logs
        logger.warning("Falha na verificacao criptografica do token OIDC de ingestao.")
        return False


def verify_ingestion_token(
    x_ingestion_token: Optional[str] = Header(default=None, alias="X-Ingestion-Token"),
    authorization: Optional[str] = Header(default=None, alias="Authorization"),
) -> None:
    """
    Protege endpoints POST /api/v1/ingestion/* contra acionamento indevido e abuso FinOps no GCP.
    - Em producao (Cloud Run / ENVIRONMENT=production): opera em modo fail-closed.
      Exige INGESTION_API_KEY (header X-Ingestion-Token) ou OIDC (INGESTION_OIDC_AUDIENCE).
    - Em desenvolvimento/testes locais sem chave configurada: permite execucao local.
    """
    expected_token = os.getenv("INGESTION_API_KEY", "").strip()
    oidc_audience = os.getenv("INGESTION_OIDC_AUDIENCE", "").strip()
    oidc_email = os.getenv("INGESTION_OIDC_SERVICE_ACCOUNT", "").strip()
    is_production = (
        os.getenv("ENVIRONMENT", "").strip().lower() == "production"
        or bool(os.getenv("K_SERVICE", "").strip())
    )

    if expected_token and x_ingestion_token and hmac.compare_digest(x_ingestion_token, expected_token):
        return

    if oidc_audience and _verify_google_oidc_token(authorization, oidc_audience, oidc_email):
        return

    if expected_token or oidc_audience:
        logger.warning("Requisicao de ingestao rejeitada por credencial ausente ou invalida.")
        raise HTTPException(
            status_code=401,
            detail="Autenticacao obrigatoria para disparar pipelines de ingestao.",
        )

    if is_production:
        logger.error("Endpoints de ingestao bloqueados em producao: INGESTION_API_KEY/INGESTION_OIDC_AUDIENCE nao configurado.")
        raise HTTPException(
            status_code=503,
            detail="Ingestao protegida: configure INGESTION_API_KEY ou INGESTION_OIDC_AUDIENCE em producao.",
        )

    # TODO(security): Ambiente local de desenvolvimento/testes permite execucao sem token
    # quando INGESTION_API_KEY nao esta definida; em producao (Cloud Run / ENVIRONMENT=production)
    # a politica e estritamente fail-closed. Rate limiting adicional pode ser aplicado no API Gateway/Cloud Armor.


class IngestionRequest(BaseModel):
    years: Optional[List[int]] = [2025, 2026]
    async_mode: Optional[bool] = False

@router.get("/sin/status")
def get_sin_ingestion_status():
    """Retorna o status da ultima execucao do pipeline ONS (Operacao do SIN)."""
    return ons_ingestor.last_status

@router.post("/sin/run", dependencies=[Depends(verify_ingestion_token)])
def trigger_sin_ingestion(payload: Optional[IngestionRequest] = None, background_tasks: BackgroundTasks = None):
    """
    Dispara a ingestao dos dados abertos do ONS (EAR, ENA, CMO) para os anos selecionados.
    """
    years = payload.years if payload and payload.years else [2025, 2026]
    async_mode = payload.async_mode if payload else False

    if async_mode and background_tasks:
        background_tasks.add_task(ons_ingestor.run_pipeline, years)
        return {
            "message": "Ingestao ONS iniciada em background.",
            "years": years,
            "status": "processing"
        }
    
    result = ons_ingestor.run_pipeline(years)
    return {
        "message": "Ingestao ONS concluida com sucesso.",
        "result": result
    }

@router.get("/ccee/status")
def get_ccee_ingestion_status():
    """Retorna o status da ultima execucao do pipeline de Mercado CCEE."""
    return ccee_ingestor.last_status

@router.post("/ccee/run", dependencies=[Depends(verify_ingestion_token)])
def trigger_ccee_ingestion(background_tasks: BackgroundTasks = None):
    """
    Dispara a ingestao e atualizacao dos dados de Mercado CCEE (PLD, GSF, ESS, Bandeiras).
    """
    result = ccee_ingestor.run_pipeline()
    return {
        "message": "Ingestao Mercado CCEE concluida com sucesso.",
        "result": result
    }

@router.get("/distribuicao/status")
def get_distribuicao_ingestion_status():
    """Retorna o status da ultima execucao do pipeline ANEEL PRODIST."""
    return aneel_ingestor.last_status

@router.post("/distribuicao/run", dependencies=[Depends(verify_ingestion_token)])
def trigger_distribuicao_ingestion(background_tasks: BackgroundTasks = None):
    """
    Dispara a ingestao e atualizacao dos dados de qualidade da distribuicao da ANEEL (PRODIST Modulo 8).
    """
    result = aneel_ingestor.run_pipeline()
    return {
        "message": "Ingestao ANEEL PRODIST concluida com sucesso.",
        "result": result
    }

@router.get("/perdas-mmgd/status")
def get_perdas_mmgd_ingestion_status():
    """Retorna o status da ultima execucao do pipeline ANEEL Perdas & MMGD."""
    return aneel_perdas_mmgd_ingestor.last_status

@router.post("/perdas-mmgd/run", dependencies=[Depends(verify_ingestion_token)])
def trigger_perdas_mmgd_ingestion(background_tasks: BackgroundTasks = None):
    """
    Dispara a ingestao e atualizacao dos dados de Perdas de Energia e MMGD da ANEEL (Lei 14.300).
    """
    result = aneel_perdas_mmgd_ingestor.run_pipeline()
    return {
        "message": "Ingestao ANEEL Perdas & MMGD concluida com sucesso.",
        "result": result
    }

@router.get("/datalake/status")
def get_datalake_status():
    """
    Retorna o status completo das 3 camadas do Data Lakehouse da ANEEL:
    - Camada Bronze: GCS Bucket
    - Camada Silver: Datasets e tabelas tratadas
    - Camada Gold: Tabelas analíticas de KPIs com aceleração BI Engine
    """
    from app.core.bigquery_client import bq_manager
    from app.core.config import settings

    status = {
        "project_id": settings.GCP_PROJECT_ID,
        "bronze_layer": {
            "storage_type": "Google Cloud Storage",
            "bucket": "gs://kpisetoreletrico-datalake-bronze",
            "status": "active",
            "domains": ["prodist", "mmgd", "tarifas_proret", "ouvidoria_iasc", "cvm_dfp_itr", "transmissao", "atendimento_comercial", "weathernext3", "siga", "ons_bacias"]
        },
        "silver_layer": {
            "storage_type": "Google BigQuery",
            "dataset": "aneel_silver",
            "status": "healthy",
            "tables": {}
        },
        "gold_layer": {
            "storage_type": "Google BigQuery + BI Engine",
            "dataset": "gold_kpis",
            "status": "healthy",
            "bi_engine_accelerated": True,
            "tables": {}
        }
    }

    if bq_manager.client:
        try:
            # Silver counts
            for tbl in ["dec_fec_distribuidoras", "mmgd_instalacoes", "tarifas_homologadas", "ouvidoria_reclamacoes", "cvm_dre_empresas", "desempenho_transmissao", "qualidade_atendimento_comercial"]:
                try:
                    q = f"SELECT count(1) as total FROM `{settings.GCP_PROJECT_ID}.aneel_silver.{tbl}`"
                    r = list(bq_manager.client.query(q).result())
                    status["silver_layer"]["tables"][tbl] = r[0].total if r else 0
                except Exception:
                    status["silver_layer"]["tables"][tbl] = "pending"

            # Gold counts
            for tbl in [
                "kpi_dec_fec_conformidade", "kpi_mmgd_expansao_uf", "kpi_tarifas_ranking",
                "kpi_ouvidoria_satisfacao", "kpi_financeiro_dre_empresas", "kpi_transmissao_concessoes",
                "kpi_atendimento_slas_comerciais", "kpi_atendimento_canais",
                "kpi_clima_risco_distribuicao", "kpi_clima_mmgd_carga_liquida", "kpi_alertas_climaticos_preditivos",
                "kpi_previsao_renovavel_curtailment", "kpi_hidrologia_bacias_weathernext", "kpi_sati_stress_climatico_referencia",
                "kpi_bqml_modelos_metricas", "kpi_bqml_feature_importance", "kpi_bqml_previsao_dec_clima", "kpi_bqml_previsao_carga_liquida",
            ]:
                try:
                    q = f"SELECT count(1) as total FROM `{settings.GCP_PROJECT_ID}.gold_kpis.{tbl}`"
                    r = list(bq_manager.client.query(q).result())
                    status["gold_layer"]["tables"][tbl] = r[0].total if r else 0
                except Exception:
                    status["gold_layer"]["tables"][tbl] = "pending"
        except Exception as e:
            status["error"] = str(e)

    return status


def run_datalake_master_pipeline():
    """Executa a cadeia Medallion completa: Ingestao 7 dominios (ANEEL + CVM) -> Gold -> Quality Check."""
    from pipelines.ingestion.aneel_prodist_ingestor import run_prodist_pipeline
    from pipelines.ingestion.aneel_mmgd_ingestor import run_mmgd_pipeline
    from pipelines.ingestion.aneel_tarifas_ingestor import run_tarifas_pipeline
    from pipelines.ingestion.aneel_ouvidoria_ingestor import run_ouvidoria_pipeline
    from pipelines.ingestion.cvm_dre_ingestor import run_cvm_pipeline
    from pipelines.ingestion.aneel_transmissao_ingestor import run_transmissao_pipeline
    from pipelines.ingestion.aneel_comercial_ingestor import run_comercial_pipeline
    from pipelines.dataform.run_transformations import run_gold_transformations, get_bigquery_client, PROJECT_ID
    
    results = {}
    results["prodist"] = run_prodist_pipeline()
    results["mmgd"] = run_mmgd_pipeline()
    results["tarifas"] = run_tarifas_pipeline()
    results["ouvidoria"] = run_ouvidoria_pipeline()
    results["cvm_dre"] = run_cvm_pipeline()
    results["transmissao"] = run_transmissao_pipeline()
    results["atendimento_comercial"] = run_comercial_pipeline()
    results["gold"] = run_gold_transformations()
    
    # Assertions de Qualidade
    client = get_bigquery_client()
    checks = [
        ("kpi_dec_fec_conformidade", f"SELECT count(1) as total FROM `{PROJECT_ID}.gold_kpis.kpi_dec_fec_conformidade`"),
        ("kpi_mmgd_expansao_uf", f"SELECT count(1) as total FROM `{PROJECT_ID}.gold_kpis.kpi_mmgd_expansao_uf`"),
        ("kpi_tarifas_ranking", f"SELECT count(1) as total FROM `{PROJECT_ID}.gold_kpis.kpi_tarifas_ranking`"),
        ("kpi_ouvidoria_satisfacao", f"SELECT count(1) as total FROM `{PROJECT_ID}.gold_kpis.kpi_ouvidoria_satisfacao`"),
        ("kpi_financeiro_dre_empresas", f"SELECT count(1) as total FROM `{PROJECT_ID}.gold_kpis.kpi_financeiro_dre_empresas`"),
        ("kpi_transmissao_concessoes", f"SELECT count(1) as total FROM `{PROJECT_ID}.gold_kpis.kpi_transmissao_concessoes`"),
        ("kpi_atendimento_slas_comerciais", f"SELECT count(1) as total FROM `{PROJECT_ID}.gold_kpis.kpi_atendimento_slas_comerciais`"),
    ]
    quality = {}
    for name, query in checks:
        try:
            rows = list(client.query(query).result())
            cnt = rows[0].total if rows else 0
            quality[name] = cnt
        except Exception as e:
            quality[name] = f"error: {str(e)}"
    results["quality_check"] = quality
    return results


@router.post("/datalake/run", dependencies=[Depends(verify_ingestion_token)])
def trigger_datalake_master(background_tasks: BackgroundTasks = None, async_mode: bool = False):
    """
    Dispara a orquestracao unificada do Data Lakehouse ANEEL + CVM:
    Ingestao paralela dos 5 dominios (Bronze -> Silver), transformacao Gold e validacao de integridade.
    Ideal para agendamento serverless via Google Cloud Scheduler.
    """
    if async_mode and background_tasks:
        background_tasks.add_task(run_datalake_master_pipeline)
        return {"status": "processing", "message": "Pipeline Data Lakehouse ANEEL + CVM iniciado em background."}
    
    try:
        results = run_datalake_master_pipeline()
        return {"status": "success", "message": "Pipeline Data Lakehouse ANEEL + CVM concluido com sucesso.", "results": results}
    except Exception:
        logger.exception("Erro interno na execucao do pipeline Data Lakehouse ANEEL + CVM.")
        return {"status": "error", "message": "Erro interno na execucao do pipeline. Consulte os logs do servidor."}


@router.get("/cvm/status")
def get_cvm_ingestion_status():
    """Retorna o status da ultima execucao do pipeline CVM DFP/ITR."""
    from pipelines.ingestion.cvm_dre_ingestor import cvm_ingestor
    return cvm_ingestor.last_status


@router.post("/cvm/run", dependencies=[Depends(verify_ingestion_token)])
def trigger_cvm_ingestion(background_tasks: BackgroundTasks = None, async_mode: bool = False):
    """
    Dispara a ingestao dos dados de demonstrativos contabeis auditados da CVM (DFP/ITR).
    Extrai Receita Liquida, EBITDA, Margem EBITDA, Lucro Liquido, Divida Liquida e CAPEX.
    """
    from pipelines.ingestion.cvm_dre_ingestor import run_cvm_pipeline
    if async_mode and background_tasks:
        background_tasks.add_task(run_cvm_pipeline)
        return {"status": "processing", "message": "Ingestao CVM DFP/ITR iniciada em background."}
    result = run_cvm_pipeline()
    return {"message": "Ingestao CVM DFP/ITR concluida com sucesso.", "result": result}


@router.post("/datalake/cvm/run", dependencies=[Depends(verify_ingestion_token)])
def trigger_datalake_cvm():
    """Ingestao especifica de CVM DFP/ITR (Bronze -> Silver -> Gold)."""
    from pipelines.ingestion.cvm_dre_ingestor import run_cvm_pipeline
    return run_cvm_pipeline()


@router.post("/datalake/prodist/run", dependencies=[Depends(verify_ingestion_token)])
def trigger_datalake_prodist():
    """Ingestao especifica de PRODIST DEC/FEC (Bronze -> Silver)."""
    from pipelines.ingestion.aneel_prodist_ingestor import run_prodist_pipeline
    return run_prodist_pipeline()


@router.post("/datalake/mmgd/run", dependencies=[Depends(verify_ingestion_token)])
def trigger_datalake_mmgd():
    """Ingestao especifica de MMGD (Bronze -> Silver)."""
    from pipelines.ingestion.aneel_mmgd_ingestor import run_mmgd_pipeline
    return run_mmgd_pipeline()


@router.post("/datalake/tarifas/run", dependencies=[Depends(verify_ingestion_token)])
def trigger_datalake_tarifas():
    """Ingestao especifica de Tarifas Homologadas (Bronze -> Silver)."""
    from pipelines.ingestion.aneel_tarifas_ingestor import run_tarifas_pipeline
    return run_tarifas_pipeline()


@router.post("/datalake/ouvidoria/run", dependencies=[Depends(verify_ingestion_token)])
def trigger_datalake_ouvidoria():
    """Ingestao especifica de Ouvidoria & IASC (Bronze -> Silver)."""
    from pipelines.ingestion.aneel_ouvidoria_ingestor import run_ouvidoria_pipeline
    return run_ouvidoria_pipeline()


@router.post("/datalake/gold/run", dependencies=[Depends(verify_ingestion_token)])
def trigger_datalake_gold():
    """Transformacao analitica das tabelas Silver para a Camada Gold."""
    from pipelines.dataform.run_transformations import run_gold_transformations
    return run_gold_transformations()


@router.post("/datalake/transmissao/run", dependencies=[Depends(verify_ingestion_token)])
def trigger_datalake_transmissao():
    """Ingestao especifica de Transmissao CKAN - RAP e PVd (Bronze -> Silver -> Gold)."""
    from pipelines.ingestion.aneel_transmissao_ingestor import run_transmissao_pipeline
    return run_transmissao_pipeline()


@router.post("/datalake/comercial/run", dependencies=[Depends(verify_ingestion_token)])
def trigger_datalake_comercial():
    """Ingestao especifica de Atendimento Comercial e SLAs REN 1.000/2021 (Bronze -> Silver -> Gold)."""
    from pipelines.ingestion.aneel_comercial_ingestor import run_comercial_pipeline
    return run_comercial_pipeline()


@router.get("/weathernext/status")
def get_weathernext_ingestion_status():
    """Retorna o status da ultima execucao do pipeline WeatherNext 3 (Recorte Brasil)."""
    from pipelines.ingestion.weathernext3_br_ingestor import weathernext3_ingestor
    return weathernext3_ingestor.last_status


@router.post("/datalake/weathernext/run", dependencies=[Depends(verify_ingestion_token)])
def trigger_datalake_weathernext(horizon_hours: int = Query(168, ge=24, le=360)):
    """
    Ingestao especifica de WeatherNext 3 (Analytics Hub US -> Bronze GCS -> Silver us-central1)
    e atualizacao da Camada Gold climatica.
    """
    from app.core.bigquery_client import bq_manager
    from app.data.local_cache import cache
    from pipelines.ingestion.weathernext3_br_ingestor import run_weathernext3_pipeline
    from pipelines.dataform.run_transformations import run_gold_transformations

    try:
        res = run_weathernext3_pipeline(horizon_hours=horizon_hours)
        if res.get("bigquery_synced"):
            run_gold_transformations()
        cache.delete("domain_weather_radar")
        cache.delete("domain_alertas_regulatorios")
        return res
    except Exception:
        logger.exception("Erro interno na execucao do pipeline WeatherNext 3.")
        raise HTTPException(
            status_code=500,
            detail="Erro interno na execucao do pipeline WeatherNext 3. Consulte os logs do servidor.",
        )


@router.get("/siga/status")
def get_siga_ingestion_status():
    """Retorna o status da ultima execucao do pipeline ANEEL SIGA Geo."""
    from pipelines.ingestion.aneel_siga_ingestor import siga_ingestor
    return siga_ingestor.last_status


@router.post("/datalake/siga/run", dependencies=[Depends(verify_ingestion_token)])
def trigger_datalake_siga():
    """Ingestao das usinas georreferenciadas do SIGA/ANEEL (Bronze -> Silver)."""
    from app.data.local_cache import cache
    from pipelines.ingestion.aneel_siga_ingestor import run_siga_pipeline
    try:
        res = run_siga_pipeline()
        cache.delete("domain_generation_hydro")
        return res
    except Exception:
        logger.exception("Erro interno na execucao do pipeline ANEEL SIGA.")
        raise HTTPException(status_code=500, detail="Erro interno na execucao do pipeline SIGA.")


@router.get("/hidrologia-bacias/status")
def get_hidrologia_bacias_status():
    """Retorna o status da ultima execucao do pipeline ONS Bacias & Balanco."""
    from pipelines.ingestion.ons_hidrologia_bacias_ingestor import ons_bacias_ingestor
    return ons_bacias_ingestor.last_status


@router.post("/datalake/hidrologia-bacias/run", dependencies=[Depends(verify_ingestion_token)])
def trigger_datalake_hidrologia_bacias():
    """Ingestao da ENA por bacias hidrográficas e balanco por fonte do ONS (Bronze -> Silver -> Gold)."""
    from app.data.local_cache import cache
    from pipelines.ingestion.ons_hidrologia_bacias_ingestor import run_hidrologia_bacias_pipeline
    from pipelines.dataform.run_transformations import run_gold_transformations
    try:
        res = run_hidrologia_bacias_pipeline()
        if res.get("bigquery_synced"):
            run_gold_transformations()
        cache.delete("domain_generation_hydro")
        return res
    except Exception:
        logger.exception("Erro interno na execucao do pipeline ONS Hidrologia Bacias.")
        raise HTTPException(status_code=500, detail="Erro interno na execucao do pipeline de bacias ONS.")


@router.get("/bqml/status")
def get_bqml_status():
    """Retorna o status da ultima execucao de treinamento dos modelos BigQuery ML."""
    from pipelines.ml.bqml_climate_models import bqml_trainer
    return bqml_trainer.last_status


@router.post("/datalake/bqml/run", dependencies=[Depends(verify_ingestion_token)])
def trigger_bqml_training():
    """Retreina os modelos BigQuery ML (Linear vs XGBoost) e atualiza as tabelas Gold de ML."""
    from app.data.local_cache import cache
    from pipelines.ml.bqml_climate_models import run_bqml_training_pipeline
    try:
        res = run_bqml_training_pipeline()
        cache.delete("domain_bqml_overview")
        return res
    except Exception:
        logger.exception("Erro interno no retreinamento dos modelos BigQuery ML.")
        raise HTTPException(status_code=500, detail="Erro interno no pipeline BigQuery ML.")

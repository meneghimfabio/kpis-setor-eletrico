"""
Rotas REST da Onda 3 — Copiloto C-Level Grounded (OKF + Verified Queries) & BigQuery ML Lab.
"""

import logging
from typing import Literal, Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.core.bigquery_client import bq_manager
from backend.agents.okf_copilot_agent import OkfCopilotAgent

logger = logging.getLogger("routes_copilot")

router = APIRouter(prefix="/copilot", tags=["Copiloto C-Level (OKF + BigQuery ML)"])

_copilot_agent = OkfCopilotAgent()


class CopilotAskRequest(BaseModel):
    question: str = Field(..., min_length=2, max_length=600, description="Pergunta executiva em linguagem natural")
    subsystem: Optional[Literal["SIN", "SE_CO", "S", "NE", "N"]] = None
    scenario: Literal["P10", "P50", "P90"] = "P90"
    include_sql: bool = True


@router.get("/ml-models/overview")
def get_bqml_models_overview():
    """Retorna métricas comparativas Linear vs XGBoost, feature importance e previsões P50/P90 do BigQuery ML."""
    try:
        return bq_manager.get_domain_data("bqml_overview")
    except Exception:
        logger.exception("Erro ao carregar domínio bqml_overview.")
        raise HTTPException(status_code=500, detail="Falha interna ao carregar métricas e previsões BigQuery ML.")


@router.get("/okf/catalog")
def get_okf_catalog_summary():
    """Retorna o catálogo OKF v0.2 indexado, Agent Spec e as 12 Verified Queries homologadas."""
    try:
        return _copilot_agent.okf_index.get_catalog_summary()
    except Exception:
        logger.exception("Erro ao carregar catálogo OKF v0.2.")
        raise HTTPException(status_code=500, detail="Falha interna ao carregar catálogo semântico OKF.")


@router.post("/ask")
def ask_executive_copilot(payload: CopilotAskRequest):
    """
    Executa consulta executiva ad-hoc governada pelo OKF v0.2 + Verified Queries + BigQuery ML + SATI.
    """
    try:
        return _copilot_agent.ask(
            question=payload.question,
            subsystem=payload.subsystem,
            scenario=payload.scenario,
            include_sql=payload.include_sql,
        )
    except Exception:
        logger.exception("Erro interno no Copiloto C-Level OKF.")
        raise HTTPException(status_code=500, detail="Falha interna ao processar consulta no Copiloto C-Level.")

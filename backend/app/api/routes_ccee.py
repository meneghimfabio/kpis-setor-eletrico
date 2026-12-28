import datetime
import logging
import sys
from pathlib import Path
from typing import Literal, Optional

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field

_REPO_ROOT = str(Path(__file__).resolve().parents[3])
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)

from app.core.bigquery_client import bq_manager

logger = logging.getLogger("routes_ccee")

router = APIRouter(prefix="/ccee", tags=["Mercado CCEE"])

SubsystemSatiLiteral = Literal["SE_CO", "S", "NE", "N"]


class SatiStressTestRequest(BaseModel):
    ccee_code: str = Field(default="AG_ENER_01", pattern=r"^[A-Za-z0-9_-]{2,32}$")
    company_code: str = Field(default="1000", pattern=r"^[A-Za-z0-9_-]{2,16}$")
    subsystem: SubsystemSatiLiteral = "SE_CO"
    assessment_date: Optional[str] = Field(default=None, pattern=r"^\d{4}-\d{2}-\d{2}$")
    base_consumption_mw: float = Field(default=320.0, gt=0.0, le=50000.0)
    renewable_generation_mw: float = Field(default=140.0, ge=0.0, le=50000.0)
    bilateral_contracts_mw: float = Field(default=120.0, ge=0.0, le=50000.0)
    existing_guarantees_brl: float = Field(default=45000.0, ge=0.0, le=1e11)
    pld_base_brl_mwh: Optional[float] = Field(default=None, ge=0.0, le=5000.0)
    prudential_margin_rate: float = Field(default=0.05, ge=0.0, le=0.5)
    create_parked_document: bool = False
    parked_scenario: Literal["p10", "p50", "p90"] = "p90"


@router.get("/overview")
def get_ccee_overview():
    data = bq_manager.get_domain_data("mercado_ccee")
    return {
        "pld_atual": data.get("pld_atual", {}),
        "gsf_historico": data.get("gsf_historico", []),
        "ess_encargos": data.get("ess_encargos", {}),
        "bandeira_vigente": data.get("bandeira_vigente", {}),
        "curtailment": data.get("curtailment", []),
        "ultima_atualizacao_ccee": data.get("ultima_atualizacao_ccee", "Dados Oficiais CCEE"),
        "_metadata": data.get("_metadata")
    }


@router.get("/sati/reference")
def get_sati_climatic_reference(
    subsystem: SubsystemSatiLiteral = Query("SE_CO", description="Subsistema do SIN: SE_CO, S, NE ou N"),
):
    """Retorna os multiplicadores climáticos (WeatherNext 3) e PLD base do subsistema para o Agente SATI."""
    gen_data = bq_manager.get_domain_data("generation_hydro")
    sati_map = gen_data.get("sati_reference", {})
    ref = sati_map.get(subsystem) or next(iter(sati_map.values()), {
        "subsistema": subsystem,
        "pld_base_rs_mwh": 69.0,
        "temp_max_5km_p90_c": 35.0,
        "fator_geracao_p10": 0.75,
        "fator_geracao_p50": 1.00,
        "fator_geracao_p90": 1.18,
        "fator_carga_p90": 1.10,
        "fator_pld_p10": 1.35,
        "fator_pld_p90": 1.75,
    })
    return {
        "subsystem": subsystem,
        "reference": ref,
        "_metadata": gen_data.get("_metadata", {}),
    }


@router.post("/sati/stress-test")
def run_sati_climatic_stress_test(payload: SatiStressTestRequest):
    """
    Executa Stress-Test Climático (P10 / P50 / P90) no Agente SATI usando motor decimal determinístico
    e multiplicadores WeatherNext 3. Opcionalmente pré-edita Parked Document no SAP TRM/FI.
    """
    try:
        from backend.agents.ccee_guarantee_agent import CCEEGuaranteeAgent

        gen_data = bq_manager.get_domain_data("generation_hydro")
        sati_ref = gen_data.get("sati_reference", {}).get(payload.subsystem, {})
        pld_base = payload.pld_base_brl_mwh if payload.pld_base_brl_mwh is not None else float(sati_ref.get("pld_base_rs_mwh", 69.45))
        assess_date = payload.assessment_date or datetime.date.today().strftime("%Y-%m-%d")

        agent = CCEEGuaranteeAgent(prudential_margin_rate=payload.prudential_margin_rate)
        result = agent.run_climatic_stress_test(
            ccee_code=payload.ccee_code,
            company_code=payload.company_code,
            assessment_date=assess_date,
            subsystem=payload.subsystem,
            base_consumption_mw=payload.base_consumption_mw,
            renewable_generation_mw=payload.renewable_generation_mw,
            bilateral_contracts_mw=payload.bilateral_contracts_mw,
            existing_guarantees_brl=payload.existing_guarantees_brl,
            pld_base_brl_mwh=pld_base,
            weather_factors=sati_ref,
            create_parked_document=payload.create_parked_document,
            parked_scenario=payload.parked_scenario,
        )
        result["_metadata"] = gen_data.get("_metadata", {})
        return result
    except Exception:
        logger.exception("Erro interno ao executar stress-test climático SATI.")
        raise HTTPException(
            status_code=500,
            detail="Erro interno ao processar o stress-test climático SATI.",
        )

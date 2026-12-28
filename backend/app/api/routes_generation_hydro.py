"""
Rotas REST da Onda 2 — Previsão Renovável (P10/P50/P90), Curtailment, Hidrologia por Bacias e Usinas SIGA.
"""

import logging
from typing import Any, Dict, Literal
from fastapi import APIRouter, HTTPException, Query

from app.core.bigquery_client import bq_manager

logger = logging.getLogger("routes_generation_hydro")

router = APIRouter(prefix="/generation-hydro", tags=["Geração Renovável, Hidrologia & SIGA"])

SubsystemLiteral = Literal["SIN", "SE_CO", "S", "NE", "N"]
FonteLiteral = Literal["TODAS", "EOL", "UFV", "UHE", "UTE", "PCH"]


def _get_filtered_generation_hydro(subsystem: SubsystemLiteral, horizon_hours: int) -> Dict[str, Any]:
    try:
        raw = bq_manager.get_domain_data("generation_hydro")
    except Exception:
        logger.exception("Erro ao carregar domínio generation_hydro.")
        raise HTTPException(status_code=500, detail="Falha interna ao carregar previsão renovável e hidrologia.")

    complexes = list(raw.get("renewable_complexes", []))
    basins = list(raw.get("hydro_basins", []))
    series = [s for s in raw.get("renewable_series", []) if int(s.get("lead_hours", 0)) <= horizon_hours]
    siga_plants = list(raw.get("siga_plants", []))

    if subsystem != "SIN":
        complexes = [c for c in complexes if c.get("subsistema") == subsystem]
        basins = [b for b in basins if b.get("subsistema") == subsystem]
        siga_plants = [p for p in siga_plants if p.get("subsistema") == subsystem]

    kpis_resumo = {
        "geracao_renovavel_pico_p50_mw": round(max((r.get("geracao_p50_mw", 0.0) for r in series), default=0.0), 1),
        "curtailment_risco_p90_mwh_dia": round(sum(float(c.get("energia_em_risco_mwh_dia", 0.0)) for c in complexes), 1),
        "receita_risco_curtailment_rs_mil_dia": round(sum(float(c.get("receita_em_risco_rs_mil_dia", 0.0)) for c in complexes), 1),
        "chuva_media_bacias_7d_p90_mm": round(sum(float(b.get("chuva_168h_p90_mm", 0.0)) for b in basins) / max(1, len(basins)), 1),
        "complexos_em_alerta_curtailment": sum(1 for c in complexes if c.get("nivel_risco_curtailment") in ("critico", "alerta")),
    }

    return {
        "subsystem_selected": subsystem,
        "init_time": raw.get("init_time"),
        "horizon_hours": horizon_hours,
        "kpis_resumo": kpis_resumo,
        "renewable_complexes": complexes,
        "renewable_series": series,
        "hydro_basins": basins,
        "sati_reference": raw.get("sati_reference", {}),
        "siga_plants": siga_plants,
        "_metadata": raw.get("_metadata", {}),
    }


@router.get("/overview")
def get_generation_hydro_overview(
    subsystem: SubsystemLiteral = Query("SIN", description="Subsistema do SIN: SIN, SE_CO, S, NE ou N"),
    horizon_hours: int = Query(72, ge=24, le=168, description="Horizonte de previsão em horas (24 a 168)"),
):
    """Retorna visão consolidada de Previsão Renovável P10/P50/P90, Curtailment e Hidrologia por Bacias."""
    return _get_filtered_generation_hydro(subsystem=subsystem, horizon_hours=horizon_hours)


@router.get("/siga-plants")
def get_siga_plants(
    subsystem: SubsystemLiteral = Query("SIN", description="Subsistema do SIN"),
    fonte: FonteLiteral = Query("TODAS", description="Filtro por tipo de geração (TODAS, EOL, UFV, UHE, UTE, PCH)"),
):
    """Retorna usinas georreferenciadas do SIGA/ANEEL."""
    payload = _get_filtered_generation_hydro(subsystem=subsystem, horizon_hours=72)
    plants = payload["siga_plants"]
    if fonte != "TODAS":
        plants = [p for p in plants if str(p.get("tipo_geracao", "")).upper() == fonte]
    return {
        "subsystem_selected": subsystem,
        "fonte": fonte,
        "total": len(plants),
        "usinas": plants,
        "_metadata": payload.get("_metadata", {}),
    }


@router.get("/hydro-basins")
def get_hydro_basins_forecast(
    subsystem: SubsystemLiteral = Query("SIN", description="Subsistema do SIN"),
):
    """Retorna projeção hidrológica D+7 por bacia hidrográfica (ONS ENA + WeatherNext 3)."""
    payload = _get_filtered_generation_hydro(subsystem=subsystem, horizon_hours=168)
    return {
        "subsystem_selected": subsystem,
        "init_time": payload.get("init_time"),
        "total": len(payload["hydro_basins"]),
        "bacias": payload["hydro_basins"],
        "_metadata": payload.get("_metadata", {}),
    }

"""
Rotas REST do Radar Climático WeatherNext 3 (Onda 1).
Fornece previsões probabilísticas P10/P50/P90 acopladas aos ativos regulatórios (PRODIST/MMGD).
"""

import logging
from typing import Any, Dict, Literal
from fastapi import APIRouter, HTTPException, Query

from app.core.bigquery_client import bq_manager

logger = logging.getLogger("routes_weather_radar")

router = APIRouter(prefix="/weather-radar", tags=["Radar Climático WeatherNext 3"])

SubsystemLiteral = Literal["SIN", "SE_CO", "S", "NE", "N"]


def _get_filtered_payload(subsystem: SubsystemLiteral, horizon_hours: int) -> Dict[str, Any]:
    """Obtém payload do domínio `weather_radar` e aplica filtros validados de subsistema/horizonte."""
    try:
        raw = bq_manager.get_domain_data("weather_radar")
    except Exception:
        logger.exception("Erro ao recuperar dados do Radar Climático WeatherNext 3.")
        raise HTTPException(
            status_code=500,
            detail="Falha interna ao carregar dados climáticos do Radar WeatherNext 3.",
        )

    dist_risk = list(raw.get("distribution_risk", []))
    mmgd_forecast = list(raw.get("mmgd_forecast", []))
    predictive_alerts = list(raw.get("predictive_alerts", []))
    subsystems_summary = dict(raw.get("subsystems_summary", {}))

    if subsystem != "SIN":
        dist_risk = [d for d in dist_risk if d.get("subsistema") == subsystem]
        predictive_alerts = [a for a in predictive_alerts if a.get("subsistema") == subsystem]
        if subsystem in subsystems_summary:
            subsystems_summary = {subsystem: subsystems_summary[subsystem]}

    mmgd_forecast = [m for m in mmgd_forecast if int(m.get("lead_hours", 0)) <= horizon_hours]

    if dist_risk:
        kpis_resumo = {
            "maior_rajada_10m_p90_kmh": max(float(d.get("vento_10m_pico_p90_kmh", 0.0)) for d in dist_risk),
            "maior_chuva_72h_p90_mm": max(float(d.get("chuva_acum_72h_p90_mm", 0.0)) for d in dist_risk),
            "pico_termico_5km_p90_c": max(
                (float(s.get("temp_max_5km_p90_c", 0.0)) for s in subsystems_summary.values()),
                default=0.0,
            ),
            "distribuidoras_em_risco": sum(1 for d in dist_risk if d.get("nivel_alerta") in ("critico", "alerta")),
            "total_distribuidoras_monitoradas": len(dist_risk),
        }
    else:
        kpis_resumo = raw.get("kpis_resumo", {})

    return {
        "subsystem_selected": subsystem,
        "init_time": raw.get("init_time"),
        "horizon_hours": horizon_hours,
        "kpis_resumo": kpis_resumo,
        "subsystems_summary": subsystems_summary,
        "distribution_risk": dist_risk,
        "mmgd_forecast": mmgd_forecast,
        "predictive_alerts": predictive_alerts,
        "_metadata": raw.get("_metadata", {}),
    }


@router.get("/overview")
def get_weather_radar_overview(
    subsystem: SubsystemLiteral = Query("SIN", description="Subsistema do SIN: SIN, SE_CO, S, NE ou N"),
    horizon_hours: int = Query(72, ge=24, le=360, description="Horizonte de previsão em horas (24 a 360)"),
):
    """Retorna visão executiva consolidada do Radar Climático WeatherNext 3."""
    return _get_filtered_payload(subsystem=subsystem, horizon_hours=horizon_hours)


@router.get("/distribution-risk")
def get_weather_distribution_risk(
    subsystem: SubsystemLiteral = Query("SIN", description="Subsistema do SIN: SIN, SE_CO, S, NE ou N"),
):
    """Retorna matriz de risco PRODIST x WeatherNext 3 por distribuidora."""
    payload = _get_filtered_payload(subsystem=subsystem, horizon_hours=72)
    return {
        "subsystem_selected": subsystem,
        "init_time": payload.get("init_time"),
        "total": len(payload["distribution_risk"]),
        "distribution_risk": payload["distribution_risk"],
        "_metadata": payload.get("_metadata", {}),
    }


@router.get("/mmgd-forecast")
def get_weather_mmgd_forecast(
    subsystem: SubsystemLiteral = Query("SIN", description="Subsistema do SIN: SIN, SE_CO, S, NE ou N"),
    horizon_hours: int = Query(72, ge=24, le=360, description="Horizonte de previsão em horas (24 a 360)"),
):
    """Retorna curva horária probabilística P10/P50/P90 de geração MMGD e temperatura 5km."""
    payload = _get_filtered_payload(subsystem=subsystem, horizon_hours=horizon_hours)
    return {
        "subsystem_selected": subsystem,
        "init_time": payload.get("init_time"),
        "horizon_hours": horizon_hours,
        "mmgd_forecast": payload["mmgd_forecast"],
        "_metadata": payload.get("_metadata", {}),
    }


@router.get("/alerts")
def get_weather_predictive_alerts(
    subsystem: SubsystemLiteral = Query("SIN", description="Subsistema do SIN: SIN, SE_CO, S, NE ou N"),
):
    """Retorna alertas climáticos preditivos do WeatherNext 3."""
    payload = _get_filtered_payload(subsystem=subsystem, horizon_hours=72)
    return {
        "subsystem_selected": subsystem,
        "init_time": payload.get("init_time"),
        "total": len(payload["predictive_alerts"]),
        "alertas": payload["predictive_alerts"],
        "_metadata": payload.get("_metadata", {}),
    }

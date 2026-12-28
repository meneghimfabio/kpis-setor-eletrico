"""
Agente Copiloto Executivo Grounded pelo OKF v0.2 & BigQuery ML (Onda 3).

Implementa o fluxo "Investigate, then Report" (Google Cloud Data Agents Guidebook V11):
- Grounding em Open Knowledge Format (`pipelines/governance/okf_bundle/`).
- Zero SQL livre por texto do usuário: roteamento determinístico para as 12 Verified Queries
  parametrizadas em `pipelines/governance/verified_queries.py` com job label `ca-bq-job: true`.
- Cálculos monetários de MCP/CCEE delegados ao motor Decimal determinístico `CCEEGuaranteeAgent`.
- Proactive Disambiguation para perguntas genéricas sem domínio/escopo.
- Resposta C-Level estruturada em 4 blocos (Bottom Line, Tabelas/Visual, Drivers, Próximas Perguntas).
"""

import datetime
import json
import logging
import re
import time
import unicodedata
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
from typing import Any, Dict, List, Literal, Optional, Tuple

import yaml
from google.cloud import bigquery

from pipelines.governance.verified_queries import (
    AGENT_SPEC,
    MAX_BILLED_BYTES,
    build_verified_queries,
)
from pipelines.ingestion.gcp_client import LOCATION, PROJECT_ID, get_bigquery_client
from pipelines.ml.bqml_climate_models import get_fallback_bqml_overview

logger = logging.getLogger("okf_copilot_agent")

_REPO_ROOT = Path(__file__).resolve().parents[2]
_DEFAULT_OKF_DIR = _REPO_ROOT / "pipelines" / "governance" / "okf_bundle"

SubsystemOpt = Literal["SIN", "SE_CO", "S", "NE", "N"]
ScenarioOpt = Literal["P10", "P50", "P90"]


def _strip_accents(text: str) -> str:
    return "".join(
        ch for ch in unicodedata.normalize("NFKD", str(text or ""))
        if not unicodedata.combining(ch)
    ).lower()


def _parse_frontmatter(md_path: Path) -> Dict[str, Any]:
    raw = md_path.read_text(encoding="utf-8")
    if not raw.startswith("---"):
        return {"slug": md_path.stem, "path": str(md_path.relative_to(_REPO_ROOT))}
    parts = raw.split("---", 2)
    if len(parts) < 3:
        return {"slug": md_path.stem, "path": str(md_path.relative_to(_REPO_ROOT))}
    try:
        meta = yaml.safe_load(parts[1]) or {}
    except Exception:
        meta = {}
    return {
        "slug": md_path.stem,
        "type": meta.get("type", "Unknown"),
        "title": meta.get("title", md_path.stem),
        "description": meta.get("description", ""),
        "resource": meta.get("resource", ""),
        "tags": meta.get("tags", []),
        "path": str(md_path.relative_to(_REPO_ROOT)),
    }


class OkfKnowledgeIndex:
    """Índice em memória dos artefatos OKF v0.2 e das Verified Queries homologadas."""

    def __init__(self, okf_dir: Path = _DEFAULT_OKF_DIR):
        self.okf_dir = okf_dir
        self.datasets: List[Dict[str, Any]] = []
        self.tables: List[Dict[str, Any]] = []
        self.metrics: List[Dict[str, Any]] = []
        self.computations: List[Dict[str, Any]] = []
        self.reload()

    def reload(self) -> None:
        self.datasets = self._load_folder("datasets")
        self.tables = self._load_folder("tables")
        self.metrics = self._load_folder("metrics")
        self.computations = self._load_folder("computations")

    def _load_folder(self, subdir: str) -> List[Dict[str, Any]]:
        target = self.okf_dir / subdir
        if not target.exists():
            return []
        items: List[Dict[str, Any]] = []
        for md in sorted(target.glob("*.md")):
            items.append(_parse_frontmatter(md))
        return items

    def search_concepts(self, tokens: List[str], limit: int = 8) -> List[str]:
        """Seleciona conceitos OKF mais aderentes aos domínios consultados."""
        scored: List[Tuple[int, str]] = []
        norm_tokens = [_strip_accents(t) for t in tokens if t]
        for bucket in (self.metrics, self.tables, self.datasets, self.computations):
            for item in bucket:
                hay = _strip_accents(
                    f"{item['slug']} {item.get('title', '')} {item.get('description', '')} {' '.join(map(str, item.get('tags', [])))}"
                )
                score = sum(1 for tok in norm_tokens if tok in hay)
                if score > 0:
                    scored.append((score, f"{item['type']}: {item['slug']}"))
        scored.sort(key=lambda x: (-x[0], x[1]))
        unique: List[str] = []
        for _, label in scored:
            if label not in unique:
                unique.append(label)
            if len(unique) >= limit:
                break
        return unique

    def get_catalog_summary(self) -> Dict[str, Any]:
        vqs = build_verified_queries(PROJECT_ID)
        return {
            "agent_spec": {
                "agent_id": AGENT_SPEC["agent_id"],
                "display_name": AGENT_SPEC["display_name"],
                "mutually_exclusive_mode": AGENT_SPEC["mutually_exclusive_mode"],
                "description": AGENT_SPEC["description"],
                "governed_tables_count": len(AGENT_SPEC["data_sources"]),
                "governed_tables": AGENT_SPEC["data_sources"],
            },
            "okf_counts": {
                "datasets": len(self.datasets),
                "tables": len(self.tables),
                "metrics": len(self.metrics),
                "computations": len(self.computations),
                "total_concepts": len(self.datasets) + len(self.tables) + len(self.metrics) + len(self.computations),
            },
            "metrics_catalog": self.metrics,
            "verified_queries": [
                {
                    "id": q["id"],
                    "title": q["title"],
                    "domain": q["domain"],
                    "natural_language_examples": q["natural_language_examples"],
                    "params": list(q["params"].keys()),
                }
                for q in vqs
            ],
        }


class OkfCopilotAgent:
    """
    Copiloto C-Level Grounded (OKF + Verified Queries + BigQuery ML + SATI Decimal).
    """

    def __init__(self, okf_dir: Path = _DEFAULT_OKF_DIR):
        self.okf_index = OkfKnowledgeIndex(okf_dir=okf_dir)
        self.verified_queries = {q["id"]: q for q in build_verified_queries(PROJECT_ID)}

    def _detect_subsystem(self, q_norm: str, explicit_subsystem: Optional[str]) -> Tuple[str, str]:
        if explicit_subsystem in ("SE_CO", "S", "NE", "N"):
            return explicit_subsystem, explicit_subsystem
        if explicit_subsystem == "SIN":
            pass
        if re.search(r"\b(sul|regiao sul|parana|santa catarina|rio grande do sul|rge|celesc|copel)\b", q_norm):
            return "S", "S"
        if re.search(r"\b(nordeste|neoenergia|coelba|bahia|ceara|piaui|pernambuco|rn)\b", q_norm):
            return "NE", "NE"
        if re.search(r"\b(norte|para|amazonas|tucurui|belo monte|xingu|equatorial pa)\b", q_norm):
            return "N", "N"
        if re.search(r"\b(sudeste|centro-oeste|se_co|se/co|sao paulo|enel|cpfl|cemig|minas|rio|light)\b", q_norm):
            return "SE_CO", "SE_CO"
        return "SIN", "SE_CO"

    def _detect_scenario(self, q_norm: str, explicit_scenario: str) -> str:
        if "p90" in q_norm or "extremo" in q_norm or "severo" in q_norm or "critico" in q_norm:
            return "P90"
        if "p10" in q_norm or "conservador" in q_norm or "baixa" in q_norm:
            return "P10"
        if "p50" in q_norm or "base" in q_norm or "mediano" in q_norm:
            return "P50"
        return explicit_scenario if explicit_scenario in ("P10", "P50", "P90") else "P90"

    def _detect_intents(self, q_norm: str) -> List[str]:
        intents: List[str] = []
        if re.search(r"\b(mcp|ccee|pld|garantia|sati|exposicao|spot|liquidacao|curto prazo)\b", q_norm):
            intents.append("mcp_sati")
        if re.search(r"\b(pvd|transmissao|transmissora|rap|parcela variavel|indisponibilidade|concessoes|concessao)\b", q_norm):
            intents.append("pvd_transmissao")
        if re.search(r"\b(dec|fec|distribui|chuva|vento|tempestade|prodist|compensacao)\b", q_norm):
            intents.append("dec_bqml")
        if re.search(r"\b(carga liquida|carga|mmgd|calor|irradiancia|rampa)\b", q_norm):
            intents.append("carga_liquida_bqml")
        if re.search(r"\b(curtailment|eolica|solar|corte|constrained|renova)\b", q_norm):
            intents.append("curtailment")
        if re.search(r"\b(hidrolog|bacia|ena|ear|gsf|reservatorio)\b", q_norm):
            intents.append("hidrologia")
        if re.search(r"\b(xgboost|linear|modelo|bqml|rmse|mae|r2|feature|machine learning)\b", q_norm):
            intents.append("ml_governance")
        if re.search(r"\b(cvm|ebitda|alavancagem|divida|financeir|receita|lucro)\b", q_norm):
            intents.append("cvm_financeiro")
        return intents

    def _run_verified_query(
        self,
        vq_id: str,
        overrides: Optional[Dict[str, Any]] = None,
    ) -> Tuple[List[Dict[str, Any]], str, str]:
        vq = self.verified_queries[vq_id]
        sql = vq["sql"].strip()
        bq_params: List[bigquery.ScalarQueryParameter] = []
        for p_name, (p_type, default_val) in vq.get("params", {}).items():
            val = (overrides or {}).get(p_name, default_val)
            bq_params.append(bigquery.ScalarQueryParameter(p_name, p_type, val))

        client = get_bigquery_client(location=LOCATION)
        if client:
            try:
                cfg = bigquery.QueryJobConfig(
                    query_parameters=bq_params,
                    use_query_cache=True,
                    maximum_bytes_billed=MAX_BILLED_BYTES,
                    labels={"ca-bq-job": "true"},
                )
                rows = [dict(r) for r in client.query(sql, job_config=cfg, location=LOCATION).result()]
                if rows:
                    return rows, "bigquery_gold", sql
            except Exception as exc:
                logger.warning("Fallback para Verified Query %s (%s).", vq_id, exc)

        return self._fallback_rows_for_vq(vq_id, overrides or {}), "okf_fallback", sql

    def _fallback_rows_for_vq(self, vq_id: str, params: Dict[str, Any]) -> List[Dict[str, Any]]:
        from app.core.bigquery_client import bq_manager

        sub = params.get("subsistema", "SIN")
        top_n = int(params.get("top_n", 10))
        fb_ml = get_fallback_bqml_overview()

        if vq_id in ("vq_01_mcp_pvd_hidrologia_submercado", "vq_06_sati_multiplicadores_climaticos"):
            gh = bq_manager.get_domain_data("generation_hydro")
            sati_map = gh.get("sati_reference", {})
            ccee = bq_manager.get_domain_data("mercado_ccee")
            pld_list = ccee.get("pld_atual", {}).get("subsistemas", [])
            pld_map = {p.get("subsistema"): p for p in pld_list}
            basins = gh.get("hydro_basins", [])
            rows = []
            for s_id, ref in sati_map.items():
                if sub != "SIN" and s_id != sub:
                    continue
                sub_b = [b for b in basins if b.get("subsistema") == s_id]
                rows.append({
                    "subsistema": s_id,
                    "pld_base_rs_mwh": ref.get("pld_base_rs_mwh", 69.0),
                    "pld_atual_rs_mwh": pld_map.get(s_id, {}).get("pld", ref.get("pld_base_rs_mwh", 69.0)),
                    "spread_maximo_regional_rs_mwh": 228.18,
                    "ear_percentual": ref.get("ear_percentual", 72.0),
                    "temp_max_5km_p90_c": ref.get("temp_max_5km_p90_c", 34.0),
                    "fator_geracao_p10": ref.get("fator_geracao_p10", 0.72),
                    "fator_geracao_p50": ref.get("fator_geracao_p50", 1.00),
                    "fator_geracao_p90": ref.get("fator_geracao_p90", 1.18),
                    "fator_carga_p90": ref.get("fator_carga_p90", 1.12),
                    "fator_pld_p10": ref.get("fator_pld_p10", 1.35),
                    "fator_pld_p90": ref.get("fator_pld_p90", 1.85),
                    "chuva_7d_p90_media_bacias_mm": round(
                        sum(float(b.get("chuva_168h_p90_mm", 0.0)) for b in sub_b) / max(1, len(sub_b)), 1
                    ),
                    "ena_atual_media_pct_mlt": round(
                        sum(float(b.get("ena_atual_pct_mlt", 0.0)) for b in sub_b) / max(1, len(sub_b)), 1
                    ),
                    "ena_d7_p90_pct_mlt": round(
                        sum(float(b.get("ena_projetada_d7_p90_pct_mlt", 0.0)) for b in sub_b) / max(1, len(sub_b)), 1
                    ),
                })
            return rows

        if vq_id == "vq_02_dec_impacto_climatico_bqml":
            items = [r for r in fb_ml["previsao_dec_clima"] if sub == "SIN" or r["subsistema"] == sub]
            return items[:top_n]

        if vq_id == "vq_03_curtailment_complexos_risco":
            gh = bq_manager.get_domain_data("generation_hydro")
            items = [c for c in gh.get("renewable_complexes", []) if sub == "SIN" or c.get("subsistema") == sub]
            return items[:top_n]

        if vq_id == "vq_04_carga_liquida_bqml_p50_p90":
            horizon = int(params.get("horizon_hours", 72))
            return [
                r for r in fb_ml["previsao_carga_liquida"]
                if (sub == "SIN" or r["subsistema"] == sub) and r["lead_hours"] <= horizon
            ]

        if vq_id == "vq_05_hidrologia_bacias_ena_d7":
            gh = bq_manager.get_domain_data("generation_hydro")
            return [b for b in gh.get("hydro_basins", []) if sub == "SIN" or b.get("subsistema") == sub]

        if vq_id == "vq_07_bqml_comparativo_modelos":
            return fb_ml["modelos_metricas"]

        if vq_id == "vq_08_bqml_feature_importance":
            return fb_ml["feature_importance"][:top_n]

        if vq_id == "vq_09_transmissao_pvd_concessoes":
            tr = bq_manager.get_domain_data("transmissao")
            items = tr.get("concessionarias", tr.get("transmissoras", []))
            return sorted(items, key=lambda x: float(x.get("pvd_sobre_rap_pct", 0.0)), reverse=True)[:top_n]

        if vq_id == "vq_10_cvm_financeiro_empresas":
            fin = bq_manager.get_domain_data("financeiro_cvm")
            return fin.get("empresas", [])[:top_n]

        if vq_id == "vq_11_mmgd_expansao_por_uf":
            mmgd = bq_manager.get_domain_data("perdas_mmgd")
            items = mmgd.get("ranking_uf", mmgd.get("mmgd_estados", []))
            return [r for r in items if sub == "SIN" or r.get("subsistema", "SE_CO") == sub][:top_n]

        alerts = bq_manager.get_domain_data("alertas_regulatorios")
        return [a for a in alerts if isinstance(a, dict) and a.get("origem") == "climatico"][:top_n]

    def ask(
        self,
        question: str,
        subsystem: Optional[SubsystemOpt] = None,
        scenario: ScenarioOpt = "P90",
        include_sql: bool = True,
    ) -> Dict[str, Any]:
        """Executa o fluxo 'Investigate, then Report' sobre OKF, Verified Queries e BQML/SATI."""
        t0 = time.perf_counter()
        q_clean = " ".join(str(question or "").split())
        q_norm = _strip_accents(q_clean)

        sub_filter, sub_sati = self._detect_subsystem(q_norm, subsystem)
        scen = self._detect_scenario(q_norm, scenario)
        intents = self._detect_intents(q_norm)

        # Proactive Disambiguation para perguntas muito vagas ou sem domínio
        if len(q_norm) < 8 or not intents:
            elapsed_ms = round((time.perf_counter() - t0) * 1000, 1)
            self._log_audit(q_clean, sub_filter, scen, intents, [], "disambiguation", elapsed_ms)
            return {
                "question": q_clean,
                "disambiguation_needed": True,
                "disambiguation_prompt": (
                    "Para evitar consultas amplas e garantir precisão auditável no BigQuery, "
                    "selecione qual dimensão executiva ou combinação você deseja investigar:"
                ),
                "disambiguation_options": [
                    "Qual a exposição no MCP e risco de PVd nas nossas concessões caso o cenário P90 de chuva se confirme no Sul?",
                    "Qual o impacto do vento/chuva P90 no DEC e compensações previsto pelo modelo BigQuery ML XGBoost?",
                    "Como fica a carga líquida horária no SE/CO com calor extremo P90 e queda de geração solar MMGD?",
                    "Comparar métricas RMSE e R² entre Regressão Linear e XGBoost no BigQuery ML e variáveis mais importantes.",
                ],
                "subsystem": sub_filter,
                "scenario": scen,
                "executive_summary": "Aguardando desambiguação de domínio ou submercado antes de consultar o Lakehouse.",
                "structured_tables": [],
                "chart_spec": None,
                "key_drivers": [],
                "follow_up_questions": [],
                "governance_trace": {
                    "agent_id": AGENT_SPEC["agent_id"],
                    "mutually_exclusive_mode": AGENT_SPEC["mutually_exclusive_mode"],
                    "okf_concepts_used": [],
                    "verified_queries_executed": [],
                    "sql_executed": [],
                    "bqml_models_used": [],
                    "bq_job_labels": {"ca-bq-job": "true"},
                    "data_source": "proactive_disambiguation",
                    "latency_ms": elapsed_ms,
                },
            }

        # Investigação paralela lógica em Verified Queries + SATI Decimal + BQML
        vqs_run: List[str] = []
        sql_list: List[str] = []
        sources_seen: List[str] = []
        structured_tables: List[Dict[str, Any]] = []
        key_drivers: List[str] = []
        bqml_used: List[str] = []
        chart_spec: Optional[Dict[str, Any]] = None
        summary_parts: List[str] = []

        # 1. MCP + SATI
        sati_result: Optional[Dict[str, Any]] = None
        if "mcp_sati" in intents or "hidrologia" in intents:
            rows_mcp, src_mcp, sql_mcp = self._run_verified_query(
                "vq_01_mcp_pvd_hidrologia_submercado",
                {"subsistema": sub_filter},
            )
            vqs_run.append("vq_01_mcp_pvd_hidrologia_submercado")
            sources_seen.append(src_mcp)
            if include_sql:
                sql_list.append(sql_mcp)

            rows_bacias, src_bac, sql_bac = self._run_verified_query(
                "vq_05_hidrologia_bacias_ena_d7",
                {"subsistema": sub_filter},
            )
            vqs_run.append("vq_05_hidrologia_bacias_ena_d7")
            sources_seen.append(src_bac)
            if include_sql:
                sql_list.append(sql_bac)

            structured_tables.append({
                "title": f"Hidrologia D+7 por Bacia ({sub_filter})",
                "rows": rows_bacias[:6],
            })

            if "mcp_sati" in intents:
                from backend.agents.ccee_guarantee_agent import CCEEGuaranteeAgent

                sati_row = next((r for r in rows_mcp if r.get("subsistema") == sub_sati), rows_mcp[0] if rows_mcp else {})
                pld_base = float(sati_row.get("pld_base_rs_mwh", 69.0))
                sati_agent = CCEEGuaranteeAgent(prudential_margin_rate=0.05)
                sati_result = sati_agent.run_climatic_stress_test(
                    ccee_code="AG_EXEC_01",
                    company_code="1000",
                    assessment_date=datetime.date.today().strftime("%Y-%m-%d"),
                    subsystem=sub_sati,
                    base_consumption_mw=320.0,
                    renewable_generation_mw=140.0,
                    bilateral_contracts_mw=120.0,
                    existing_guarantees_brl=45000.0,
                    pld_base_brl_mwh=pld_base,
                    weather_factors=sati_row,
                    create_parked_document=False,
                )
                scen_key = scen.lower()
                sc_data = sati_result["scenarios"].get(scen_key, sati_result["scenarios"]["p90"])
                var_delta = sati_result["climatic_var_delta_brl"]
                chuva_avg = sati_row.get("chuva_7d_p90_media_bacias_mm", 0.0)
                ena_p90 = sati_row.get("ena_d7_p90_pct_mlt", 100.0)
                summary_parts.append(
                    f"No submercado **{sub_sati}** (cenário **{scen}**), o stress-test determinístico SATI projeta "
                    f"exposição no MCP de **R$ {sc_data['total_exposure_brl']:,.2f}** (aporte adicional de "
                    f"**R$ {sc_data['required_additional_guarantee_brl']:,.2f}**, VaR Climático P90 vs P50 de "
                    f"**R$ {var_delta:,.2f}**), com chuva média 7d P90 de **{chuva_avg} mm** e ENA projetada D+7 P90 em **{ena_p90}% MLT**."
                )
                key_drivers.append(
                    f"CCEE/SATI (Decimal): PLD base R$ {pld_base:.2f}/MWh escalado por multiplicador climático {scen} "
                    f"(EAR atual {sati_row.get('ear_percentual', '--')}%)."
                )
                structured_tables.append({
                    "title": f"Cenários de Exposição MCP / Garantias SATI ({sub_sati})",
                    "rows": [
                        sati_result["scenarios"]["p10"],
                        sati_result["scenarios"]["p50"],
                        sati_result["scenarios"]["p90"],
                    ],
                })

        # 2. PVd Transmissão + Estresse Climático
        if "pvd_transmissao" in intents:
            rows_pvd, src_pvd, sql_pvd = self._run_verified_query("vq_09_transmissao_pvd_concessoes", {"top_n": 8})
            vqs_run.append("vq_09_transmissao_pvd_concessoes")
            sources_seen.append(src_pvd)
            if include_sql:
                sql_list.append(sql_pvd)

            stress_mult = Decimal("1.35") if scen == "P90" else (Decimal("1.15") if scen == "P10" else Decimal("1.00"))
            enriched_pvd: List[Dict[str, Any]] = []
            tot_rap = Decimal("0")
            tot_pvd_base = Decimal("0")
            tot_pvd_stress = Decimal("0")

            for r in rows_pvd:
                rap = Decimal(str(r.get("rap_homologada_rs_mm", 0.0)))
                pvd_b = Decimal(str(r.get("pvd_rs_mm", 0.0)))
                pvd_s = (pvd_b * stress_mult).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
                tot_rap += rap
                tot_pvd_base += pvd_b
                tot_pvd_stress += pvd_s
                enriched_pvd.append({
                    "concessionaria": r.get("concessionaria"),
                    "holding": r.get("holding"),
                    "rap_homologada_rs_mm": float(rap),
                    "pvd_verificada_rs_mm": float(pvd_b),
                    "pvd_estresse_rs_mm": float(pvd_s),
                    "delta_pvd_rs_mm": float((pvd_s - pvd_b).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)),
                    "disponibilidade_pct": r.get("disponibilidade_pct"),
                    "status": r.get("status"),
                })

            delta_pvd_total = (tot_pvd_stress - tot_pvd_base).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
            pvd_rap_pct = ((tot_pvd_stress / tot_rap) * Decimal("100")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP) if tot_rap > 0 else Decimal("0.00")

            summary_parts.append(
                f"Em Transmissão, a PVd verificada das {len(enriched_pvd)} principais concessões soma **R$ {float(tot_pvd_base):,.2f} MM**; "
                f"sob estresse severo **{scen}** (fator +{int((stress_mult - 1) * 100)}% por desligamentos intempestivos), "
                f"o risco de PVd avança para **R$ {float(tot_pvd_stress):,.2f} MM** (+**R$ {float(delta_pvd_total):,.2f} MM**, "
                f"**{float(pvd_rap_pct)}% da RAP**)."
            )
            key_drivers.append(
                f"Transmissão ANEEL (PVd/RAP): {enriched_pvd[0]['concessionaria']} lidera exposição com PVd base de "
                f"R$ {enriched_pvd[0]['pvd_verificada_rs_mm']:.2f} MM e projeção {scen} de R$ {enriched_pvd[0]['pvd_estresse_rs_mm']:.2f} MM."
            )
            structured_tables.append({
                "title": f"Risco de PVd em Concessões de Transmissão (Verificado ANEEL vs Estresse {scen})",
                "rows": enriched_pvd[:6],
            })
            chart_spec = {
                "title": f"PVd Base vs Estresse {scen} por Concessionária (R$ MM)",
                "xKey": "concessionaria",
                "bars": [
                    {"dataKey": "pvd_verificada_rs_mm", "name": "PVd Verificada (R$ MM)", "color": "#64748b"},
                    {"dataKey": "pvd_estresse_rs_mm", "name": f"PVd Estresse {scen} (R$ MM)", "color": "#dc2626"},
                ],
                "data": enriched_pvd[:6],
            }

        # 3. DEC Impacto BQML
        if "dec_bqml" in intents or ("pvd_transmissao" in intents and sub_filter == "S"):
            rows_dec, src_dec, sql_dec = self._run_verified_query(
                "vq_02_dec_impacto_climatico_bqml",
                {"subsistema": sub_filter, "top_n": 6},
            )
            vqs_run.append("vq_02_dec_impacto_climatico_bqml")
            sources_seen.append(src_dec)
            if include_sql:
                sql_list.append(sql_dec)
            bqml_used.append("ml_models.bqml_dec_xgboost")

            if rows_dec:
                top_dist = rows_dec[0]
                key_drivers.append(
                    f"BQML XGBoost (DEC): {top_dist.get('nome_concessionaria', top_dist.get('distribuidora'))} "
                    f"apresenta Δ DEC P90 de +{top_dist.get('delta_dec_p90_horas')}h "
                    f"(chuva 72h P90 {top_dist.get('chuva_72h_p90_mm')} mm, compensação estimada R$ {top_dist.get('impacto_compensacao_p90_rs_mm')} MM)."
                )
                structured_tables.append({
                    "title": f"Previsão BigQuery ML (XGBoost) — Impacto no DEC ({sub_filter})",
                    "rows": rows_dec,
                })
                if not chart_spec:
                    chart_spec = {
                        "title": "DEC Previsto P50 vs P90 por Concessionária (BigQuery ML)",
                        "xKey": "distribuidora",
                        "bars": [
                            {"dataKey": "dec_previsto_p50_horas", "name": "DEC P50 (h)", "color": "#2563eb"},
                            {"dataKey": "dec_previsto_p90_horas", "name": "DEC P90 (h)", "color": "#dc2626"},
                        ],
                        "data": rows_dec[:6],
                    }

        # 4. Carga Líquida BQML
        if "carga_liquida_bqml" in intents:
            rows_cl, src_cl, sql_cl = self._run_verified_query(
                "vq_04_carga_liquida_bqml_p50_p90",
                {"subsistema": sub_filter, "horizon_hours": 72},
            )
            vqs_run.append("vq_04_carga_liquida_bqml_p50_p90")
            sources_seen.append(src_cl)
            if include_sql:
                sql_list.append(sql_cl)
            bqml_used.append("ml_models.bqml_carga_liquida_xgboost")
            if rows_cl:
                pico_p90 = max(rows_cl, key=lambda x: float(x.get("carga_liquida_p90_mw", 0.0)))
                summary_parts.append(
                    f"O modelo **BigQuery ML Carga Líquida (`bqml_carga_liquida_xgboost`)** aponta pico de "
                    f"**{pico_p90['carga_liquida_p90_mw']:,.1f} MW** no cenário P90 (delta +{pico_p90['delta_carga_p90_mw']:,.1f} MW vs P50 "
                    f"em {pico_p90['subsistema']} com T.Max 5km de {pico_p90['temp_max_5km_p90_c']}°C)."
                )
                structured_tables.append({
                    "title": f"Carga Líquida P50 vs P90 (BQML XGBoost — {sub_filter})",
                    "rows": rows_cl[:8],
                })
                if not chart_spec:
                    chart_spec = {
                        "title": f"Carga Líquida Horária P50 vs P90 ({sub_filter})",
                        "xKey": "lead_hours",
                        "bars": [
                            {"dataKey": "carga_liquida_p50_mw", "name": "Carga Líquida P50 (MW)", "color": "#0f766e"},
                            {"dataKey": "carga_liquida_p90_mw", "name": "Carga Líquida P90 (MW)", "color": "#dc2626"},
                        ],
                        "data": rows_cl[:12],
                    }

        # 5. Curtailment, ML Governance & CVM Financeiro
        if "curtailment" in intents:
            rows_curt, src_curt, sql_curt = self._run_verified_query(
                "vq_03_curtailment_complexos_risco",
                {"subsistema": sub_filter, "top_n": 6},
            )
            vqs_run.append("vq_03_curtailment_complexos_risco")
            sources_seen.append(src_curt)
            if include_sql:
                sql_list.append(sql_curt)
            structured_tables.append({"title": "Complexos Renováveis em Risco de Curtailment", "rows": rows_curt})

        if "ml_governance" in intents:
            rows_m, src_m, sql_m = self._run_verified_query("vq_07_bqml_comparativo_modelos")
            rows_fi, src_fi, sql_fi = self._run_verified_query("vq_08_bqml_feature_importance", {"top_n": 5})
            vqs_run.extend(["vq_07_bqml_comparativo_modelos", "vq_08_bqml_feature_importance"])
            sources_seen.extend([src_m, src_fi])
            if include_sql:
                sql_list.extend([sql_m, sql_fi])
            bqml_used.extend(["ml_models.bqml_dec_xgboost", "ml_models.bqml_carga_liquida_xgboost"])
            structured_tables.append({"title": "Comparativo de Modelos BigQuery ML (Linear vs XGBoost)", "rows": rows_m})
            structured_tables.append({"title": "Feature Importance (ML.GLOBAL_EXPLAIN)", "rows": rows_fi})
            champs = [m for m in rows_m if m.get("is_champion")]
            if champs:
                summary_parts.append(
                    "Modelos campeões selecionados por menor RMSE cronológico: "
                    + ", ".join(f"**{c['model_name']}** (R²={c['r2_score']}, MAE={c['mean_absolute_error']})" for c in champs)
                    + "."
                )

        if "cvm_financeiro" in intents:
            rows_cvm, src_cvm, sql_cvm = self._run_verified_query("vq_10_cvm_financeiro_empresas")
            vqs_run.append("vq_10_cvm_financeiro_empresas")
            sources_seen.append(src_cvm)
            if include_sql:
                sql_list.append(sql_cvm)
            structured_tables.append({"title": "Indicadores Financeiros Auditados CVM", "rows": rows_cvm[:8]})

        if not summary_parts:
            summary_parts.append(
                f"Consulta executada para o subsistema **{sub_filter}** no cenário **{scen}** "
                f"com base em {len(vqs_run)} Verified Queries homologadas no Knowledge Catalog."
            )

        okf_concepts = self.okf_index.search_concepts(
            intents + [sub_filter, scen, "pld", "pvd", "dec", "mmgd", "bqml", "sati"]
        )
        data_source = "bigquery_gold" if "bigquery_gold" in sources_seen else "okf_fallback"
        elapsed_ms = round((time.perf_counter() - t0) * 1000, 1)

        self._log_audit(q_clean, sub_filter, scen, intents, vqs_run, data_source, elapsed_ms)

        return {
            "question": q_clean,
            "disambiguation_needed": False,
            "disambiguation_prompt": None,
            "disambiguation_options": [],
            "subsystem": sub_filter,
            "scenario": scen,
            "executive_summary": " ".join(summary_parts),
            "structured_tables": structured_tables,
            "chart_spec": chart_spec,
            "key_drivers": key_drivers or [
                f"Execução governada pelo agente `{AGENT_SPEC['agent_id']}` ({AGENT_SPEC['mutually_exclusive_mode']})."
            ],
            "follow_up_questions": [
                f"Deseja simular um Parked Document no SAP TRM para cobrir o cenário {scen} em {sub_sati}?",
                "Quais variáveis climáticas têm maior peso no XGBoost (ML.GLOBAL_EXPLAIN) para o DEC e Carga Líquida?",
                "Qual a previsão de curtailment e receita em risco nos complexos eólicos e solares do Nordeste?",
            ],
            "governance_trace": {
                "agent_id": AGENT_SPEC["agent_id"],
                "mutually_exclusive_mode": AGENT_SPEC["mutually_exclusive_mode"],
                "okf_concepts_used": okf_concepts,
                "verified_queries_executed": list(dict.fromkeys(vqs_run)),
                "sql_executed": sql_list if include_sql else [],
                "bqml_models_used": list(dict.fromkeys(bqml_used)),
                "bq_job_labels": {"ca-bq-job": "true"},
                "data_source": data_source,
                "latency_ms": elapsed_ms,
            },
        }

    def _log_audit(
        self,
        question: str,
        subsystem: str,
        scenario: str,
        intents: List[str],
        vqs: List[str],
        data_source: str,
        latency_ms: float,
    ) -> None:
        record = {
            "event": "copilot_audit",
            "agent_id": AGENT_SPEC["agent_id"],
            "subsystem": subsystem,
            "scenario": scenario,
            "intents": intents,
            "verified_queries": vqs,
            "data_source": data_source,
            "latency_ms": latency_ms,
            "question_len": len(question),
        }
        logger.info(json.dumps(record, ensure_ascii=False))

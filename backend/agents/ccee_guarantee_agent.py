"""
Agente Especialista CCEE e Garantias (SATI).
Orquestra o ciclo de abertura de mercado:
1. Conecta aos dados operacionais e de mercado (PLD e medições horárias)
2. Invoca o motor determinístico de cálculo de garantia regulatória
3. Gera o Documento Pré-editado (Parked Document) no SAP TRM/FI via Apigee
4. Registra a trilha de auditoria e emite síntese executiva
"""
import logging
import uuid
from typing import Dict, Any, List, Optional
from decimal import Decimal, ROUND_HALF_UP
from pipelines.ccee.guarantee_calculator import CCEEGuaranteeEngine, HourlyPosition
from backend.integrations.sap_trm_apigee import SapTrmApigeeClient

logger = logging.getLogger("ccee_guarantee_agent")

SYSTEM_INSTRUCTION = """
Você é o Agente Especialista CCEE e Garantias do SATI (Sistema Agêntico de Tesouraria Inteligente).
Sua missão é dimensionar com rigor analítico a necessidade de garantias financeiras no Mercado de Curto Prazo (MCP)
e propor o provisionamento adequado no SAP TRM / FI antes da abertura do mercado.

DIRETRIZES CRÍTICAS DE SEGURANÇA E NEGÓCIO:
1. NUNCA faça contas matemáticas de garantias ou exposições por conta própria. Use SEMPRE o motor determinístico.
2. NUNCA tente efetivar ou pagar transações diretamente. Utilize SEMPRE a rotina de pré-edição (Parked Documents).
3. Todo documento pré-editado no SAP deve conter justificativa técnica e código do agente CCEE.
4. O Tesoureiro Humano (Maker-Checker) é a autoridade exclusiva para efetivação contábil e liquidação bancária.
"""

class CCEEGuaranteeAgent:
    def __init__(self, prudential_margin_rate: float = 0.05):
        self.calc_engine = CCEEGuaranteeEngine(prudential_margin_rate=Decimal(str(prudential_margin_rate)))
        self.sap_client = SapTrmApigeeClient()

    def run_pre_market_cycle(
        self,
        ccee_code: str,
        company_code: str,
        assessment_date: str,
        subsystem: str,
        hourly_positions: List[Dict[str, Any]],
        existing_guarantees: float
    ) -> Dict[str, Any]:
        """
        Executa o ciclo pre-market de apuração e provisionamento de garantias CCEE.
        """
        proposal_id = f"PROP-{assessment_date.replace('-', '')}-{uuid.uuid4().hex[:8].upper()}"

        # 1. Parsing com precisão decimal
        positions = [
            HourlyPosition(
                hour=p["hour"],
                consumption_mwh=Decimal(str(p["consumption_mwh"])),
                generation_mwh=Decimal(str(p["generation_mwh"])),
                bilateral_contracts_mwh=Decimal(str(p["bilateral_contracts_mwh"])),
                pld_brl_mwh=Decimal(str(p["pld_brl_mwh"]))
            ) for p in hourly_positions
        ]

        # 2. Execução do cálculo determinístico
        assessment = self.calc_engine.calculate_daily_requirement(
            ccee_code=ccee_code,
            assessment_date=assessment_date,
            hourly_data=positions,
            existing_guarantees=Decimal(str(existing_guarantees))
        )

        # 3. Interação com SAP TRM/FI via Apigee (Somente Parked Document)
        sap_result = None
        if assessment.required_additional_guarantee_brl > Decimal("0.00"):
            sap_result = self.sap_client.create_parked_guarantee_document(
                company_code=company_code,
                ccee_agent_code=ccee_code,
                amount=assessment.required_additional_guarantee_brl,
                text_memo=f"Aporte MCP CCEE {assessment_date} Submercado {subsystem}"
            )

        # 4. Formatação do payload estruturado e auditável (BigQuery & Cockpit)
        record = {
            "proposal_id": proposal_id,
            "ccee_code": assessment.agent_ccee_code,
            "subsystem": subsystem,
            "assessment_date": assessment.assessment_date,
            "net_exposure_mwh": float(assessment.net_exposure_mwh),
            "total_exposure_brl": float(assessment.total_exposure_brl),
            "prudential_margin_brl": float(assessment.prudential_margin_brl),
            "existing_guarantees_brl": float(assessment.existing_guarantees_brl),
            "required_additional_guarantee_brl": float(assessment.required_additional_guarantee_brl),
            "recommendation": assessment.recommendation,
            "sap_parked_document": sap_result.get("sap_document_number") if sap_result else None,
            "maker_checker_status": "PENDING_APPROVAL" if sap_result else "EXEMPT",
            "executive_summary": self._generate_executive_summary(assessment, sap_result, subsystem)
        }

        return record

    def _generate_executive_summary(self, assessment, sap_result, subsystem: str) -> str:
        """Gera síntese narrativa em formato executivo para o Tesoureiro / CFO."""
        if assessment.required_additional_guarantee_brl > Decimal("0.00"):
            doc_info = sap_result.get("sap_document_number") if sap_result else "N/A"
            return (
                f"🚨 **Atenção Tesouraria (Abertura de Mercado CCEE):**\n"
                f"Para a data {assessment.assessment_date} (Submercado {subsystem}), foi apurada uma exposição líquida "
                f"devedora de {assessment.net_exposure_mwh:,.2f} MWh, totalizando R$ {assessment.total_exposure_brl:,.2f} em PLD, "
                f"com margem prudencial de R$ {assessment.prudential_margin_brl:,.2f}.\n"
                f"Considerando garantias ativas de R$ {assessment.existing_guarantees_brl:,.2f}, é exigido aporte adicional de "
                f"**R$ {assessment.required_additional_guarantee_brl:,.2f}** até as 09:30 BRT.\n"
                f"✅ **Ação Realizada:** Documento Pré-editado (Parked) `{doc_info}` criado no SAP TRM/FI. "
                f"Aguardando liberação humana no Fiori para emissão de carta de fiança ou trava de saldo."
            )
        else:
            return (
                f"🟢 **Posição Confortável (CCEE):**\n"
                f"Para a data {assessment.assessment_date} (Submercado {subsystem}), a posição líquida apurada "
                f"não requer aporte adicional de garantia. As garantias ativas cobrem a totalidade da exposição estimada."
            )

    def run_climatic_stress_test(
        self,
        ccee_code: str,
        company_code: str,
        assessment_date: str,
        subsystem: str,
        base_consumption_mw: float,
        renewable_generation_mw: float,
        bilateral_contracts_mw: float,
        existing_guarantees_brl: float,
        pld_base_brl_mwh: float,
        weather_factors: Optional[Dict[str, Any]] = None,
        create_parked_document: bool = False,
        parked_scenario: str = "p90",
    ) -> Dict[str, Any]:
        """
        Executa Stress-Test Climático Determinístico (P10 / P50 / P90) acoplando
        multiplicadores do WeatherNext 3 ao motor decimal de garantias CCEE (sem aritmética em LLM).
        """
        proposal_id = f"SATI-{assessment_date.replace('-', '')}-{uuid.uuid4().hex[:8].upper()}"
        wf = weather_factors or {}

        f_gen_p10 = Decimal(str(wf.get("fator_geracao_p10", 0.72)))
        f_gen_p50 = Decimal(str(wf.get("fator_geracao_p50", 1.00)))
        f_gen_p90 = Decimal(str(wf.get("fator_geracao_p90", 0.85)))
        f_load_p90 = Decimal(str(wf.get("fator_carga_p90", 1.12)))
        f_pld_p10 = Decimal(str(wf.get("fator_pld_p10", 1.35)))
        f_pld_p90 = Decimal(str(wf.get("fator_pld_p90", 1.75)))
        temp_5km = float(wf.get("temp_max_5km_p90_c", 35.0))
        weather_init_time = str(wf.get("weather_init_time") or "N/A")

        c_base = Decimal(str(base_consumption_mw))
        g_base = Decimal(str(renewable_generation_mw))
        b_base = Decimal(str(bilateral_contracts_mw))
        pld_base = Decimal(str(pld_base_brl_mwh))
        existing = Decimal(str(existing_guarantees_brl))

        def _build_24h_curve(scenario: str) -> List[HourlyPosition]:
            curve: List[HourlyPosition] = []
            for h in range(1, 25):
                # Modulação diurna típica do setor elétrico (pico térmico 17h-21h)
                is_peak = 17 <= h <= 21
                load_shape = Decimal("1.14") if is_peak else (Decimal("0.88") if h <= 6 else Decimal("1.00"))
                gen_shape = Decimal("1.15") if 10 <= h <= 16 else Decimal("0.88")

                if scenario == "p50":
                    cons = (c_base * load_shape).quantize(Decimal("0.001"))
                    gen = (g_base * f_gen_p50 * gen_shape).quantize(Decimal("0.001"))
                    pld = pld_base
                elif scenario == "p10":
                    cons = (c_base * load_shape).quantize(Decimal("0.001"))
                    gen = (g_base * f_gen_p10 * gen_shape).quantize(Decimal("0.001"))
                    pld = (pld_base * f_pld_p10).quantize(Decimal("0.01"))
                else:  # p90: Onda de calor 5km (pico de carga vespertino) + queda/curtailment renovável + estresse PLD
                    heat_mult = f_load_p90 if is_peak else ((Decimal("1.00") + f_load_p90) / Decimal("2"))
                    cons = (c_base * load_shape * heat_mult).quantize(Decimal("0.001"))
                    gen = (g_base * min(f_gen_p90, Decimal("0.85")) * gen_shape).quantize(Decimal("0.001"))
                    pld = (pld_base * f_pld_p90).quantize(Decimal("0.01"))

                curve.append(
                    HourlyPosition(
                        hour=h,
                        consumption_mwh=cons,
                        generation_mwh=gen,
                        bilateral_contracts_mwh=b_base,
                        pld_brl_mwh=pld,
                    )
                )
            return curve

        assessments = {}
        scenarios_payload = {}
        for sc in ("p10", "p50", "p90"):
            res = self.calc_engine.calculate_daily_requirement(
                ccee_code=ccee_code,
                assessment_date=assessment_date,
                hourly_data=_build_24h_curve(sc),
                existing_guarantees=existing,
            )
            assessments[sc] = res
            scenarios_payload[sc] = {
                "scenario": sc.upper(),
                "net_exposure_mwh": float(res.net_exposure_mwh),
                "total_exposure_brl": float(res.total_exposure_brl),
                "prudential_margin_brl": float(res.prudential_margin_brl),
                "required_additional_guarantee_brl": float(res.required_additional_guarantee_brl),
                "recommendation": res.recommendation,
            }

        p50_req = assessments["p50"].required_additional_guarantee_brl
        p90_req = assessments["p90"].required_additional_guarantee_brl
        var_delta = max(Decimal("0.00"), (p90_req - p50_req).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))

        target_sc = parked_scenario if parked_scenario in ("p10", "p50", "p90") else "p90"
        target_res = assessments[target_sc]

        sap_result = None
        if create_parked_document and target_res.required_additional_guarantee_brl > Decimal("0.00"):
            sap_result = self.sap_client.create_parked_guarantee_document(
                company_code=company_code,
                ccee_agent_code=ccee_code,
                amount=target_res.required_additional_guarantee_brl,
                text_memo=(
                    f"SATI Stress-Test {target_sc.upper()} {assessment_date} "
                    f"Sub {subsystem} WN3 {weather_init_time[:16]}"
                ),
            )

        summary = (
            f"🛡️ **SATI Stress-Test Climático ({ccee_code} | Submercado {subsystem}):**\n"
            f"• Cenário Base (P50): exposição de R$ {float(assessments['p50'].total_exposure_brl):,.2f} "
            f"(aporte adicional R$ {float(p50_req):,.2f}).\n"
            f"• Cenário Seca/Baixa Renovável (P10): aporte adicional R$ {float(assessments['p10'].required_additional_guarantee_brl):,.2f}.\n"
            f"• Cenário Extremo Onda de Calor {temp_5km:.1f}°C (P90): exposição de R$ {float(assessments['p90'].total_exposure_brl):,.2f} "
            f"(aporte recomendado **R$ {float(p90_req):,.2f}**).\n"
            f"• **VaR Climático (Delta P90 vs P50):** R$ {float(var_delta):,.2f}.\n"
            + (
                f"✅ **SAP TRM/FI (Maker-Checker):** Parked Document `{sap_result['sap_document_number']}` "
                f"pré-editado com status `PENDING_APPROVAL`."
                if sap_result
                else "ℹ️ Simulação concluída em modo diagnóstico (nenhum documento SAP pré-editado)."
            )
        )

        return {
            "proposal_id": proposal_id,
            "ccee_code": ccee_code,
            "company_code": company_code,
            "subsystem": subsystem,
            "assessment_date": assessment_date,
            "existing_guarantees_brl": float(existing),
            "pld_base_brl_mwh": float(pld_base),
            "weather_context": {
                "temp_max_5km_p90_c": temp_5km,
                "fator_carga_p90": float(f_load_p90),
                "fator_geracao_p10": float(f_gen_p10),
                "fator_pld_p90": float(f_pld_p90),
                "weather_init_time": weather_init_time,
            },
            "scenarios": scenarios_payload,
            "climatic_var_delta_brl": float(var_delta),
            "recommended_prudential_guarantee_brl": float(p90_req),
            "sap_parked_document": sap_result.get("sap_document_number") if sap_result else None,
            "maker_checker_status": "PENDING_APPROVAL" if sap_result else "SIMULATED_ONLY",
            "sap_response": sap_result,
            "executive_summary": summary,
        }

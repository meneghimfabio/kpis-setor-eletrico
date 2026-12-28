"""
Especificação do Data Agent C-Level & 12 Verified Queries (BigQuery Conversational Analytics / OKF).

Implementa integralmente as 7 Regras de Ouro do Data Agent (`gcp_conversacional_analytics`):
1. Exclusividade Mútua estrita (`TABLES_ONLY`, zero Property Graphs misturados).
2. 100% das tabelas e colunas descritas no Knowledge Catalog + OKF v0.2.
3. Data Profile Scans publicados (`dataplex-dp-published-scan: true`).
4. Catálogo integral no feixe OKF v0.2 (`pipelines/governance/okf_bundle/`).
5. Descrição executiva C-Level sem jargões técnicos.
6. Instructions estruturadas com regras de negócio, sinônimos, Proactive Disambiguation e namespace `AI.` / BQML.
7. Mínimo de 10 (12 aqui) Verified Queries parametrizadas com `@param`, validadas com dry-run (< 500 GB),
   execução física real (> 0 linhas), job label `ca-bq-job: true` e defesas contra Buganizer
   (`ROW_NUMBER()` Top-N, `COUNT(DISTINCT)`, `WHERE ... IS NOT NULL`, `CAST(... AS STRING)`, `ORDER BY`).
"""

import logging
from typing import Any, Dict, List

from google.cloud import bigquery

from pipelines.ingestion.gcp_client import PROJECT_ID, LOCATION, get_bigquery_client

logger = logging.getLogger("verified_queries")

MAX_DRY_RUN_BYTES = 500 * 1024 * 1024 * 1024  # 500 GB
MAX_BILLED_BYTES = 500 * 1024 * 1024  # 500 MB guardrail FinOps para queries analíticas Gold

AGENT_SPEC: Dict[str, Any] = {
    "agent_id": "copiloto_setor_eletrico_c_level",
    "display_name": "Copiloto Executivo do Setor Elétrico Brasileiro",
    "mutually_exclusive_mode": "TABLES_ONLY",
    "description": (
        "Copiloto executivo de inteligência regulatória, operacional e financeira do Setor Elétrico Brasileiro. "
        "Conecta metas da ANEEL, operação hidrotérmica do ONS, liquidação financeira e garantias da CCEE (MCP/SATI), "
        "receita e penalidades de transmissão (RAP/PVd) e previsões probabilísticas de tempo severo (P10/P50/P90) "
        "para responder perguntas de diretoria com dados auditados e zero alucinação."
    ),
    "data_sources": [
        f"{PROJECT_ID}.gold_kpis.kpi_ccee_mercado_resumo",
        f"{PROJECT_ID}.gold_kpis.kpi_sati_stress_climatico_referencia",
        f"{PROJECT_ID}.gold_kpis.kpi_hidrologia_bacias_weathernext",
        f"{PROJECT_ID}.gold_kpis.kpi_transmissao_concessoes",
        f"{PROJECT_ID}.gold_kpis.kpi_dec_fec_conformidade",
        f"{PROJECT_ID}.gold_kpis.kpi_previsao_renovavel_curtailment",
        f"{PROJECT_ID}.gold_kpis.kpi_bqml_previsao_dec_clima",
        f"{PROJECT_ID}.gold_kpis.kpi_bqml_previsao_carga_liquida",
        f"{PROJECT_ID}.gold_kpis.kpi_bqml_modelos_metricas",
        f"{PROJECT_ID}.gold_kpis.kpi_bqml_feature_importance",
        f"{PROJECT_ID}.gold_kpis.kpi_financeiro_dre_empresas",
        f"{PROJECT_ID}.gold_kpis.kpi_mmgd_expansao_uf",
        f"{PROJECT_ID}.gold_kpis.kpi_alertas_climaticos_preditivos",
    ],
    "instructions": """
Você é o Copiloto C-Level do Painel de KPIs do Setor Elétrico Brasileiro (CFO / CRO / COO).
SIGA ESTRITAMENTE AS REGRAS ABAIXO:

1. GROUNDING & ZERO ALUCINAÇÃO:
   - Toda métrica monetária, regulatória ou física deve vir diretamente das tabelas Gold auditadas ou dos cálculos determinísticos do motor SATI.
   - Nunca estime valores financeiros sem declarar explicitamente a fonte verificada ANEEL/ONS/CCEE versus a projeção probabilística WeatherNext 3 / BigQuery ML.

2. DICIONÁRIO CORPORATIVO & SINÔNIMOS:
   - MCP / Mercado de Curto Prazo / Garantias CCEE: usar `kpi_ccee_mercado_resumo` + `kpi_sati_stress_climatico_referencia` + Agente SATI.
   - PVd / Parcela Variável por Indisponibilidade / Transmissão / RAP: usar `kpi_transmissao_concessoes`.
   - Sul -> subsistema `'S'`; Sudeste/Centro-Oeste -> `'SE_CO'`; Nordeste -> `'NE'`; Norte -> `'N'`.
   - DEC/FEC & Chuva/Vento -> usar `kpi_dec_fec_conformidade` + `kpi_bqml_previsao_dec_clima`.
   - Carga Líquida & MMGD -> usar `kpi_bqml_previsao_carga_liquida` (preferir funções modernas `AI.` se estender para análises ad-hoc).

3. PROACTIVE DISAMBIGUATION:
   - Se o usuário fizer pergunta genérica sem especificar domínio, concessão, subsistema ou horizonte (ex.: "como estamos?" ou "me dê um resumo"), solicite esclarecimento estruturado antes de executar consultas amplas.

4. ESTRUTURA OBRIGATÓRIA EM 4 BLOCOS (C-LEVEL REPORT):
   - Bloco 1: Bottom Line Executivo (1-2 frases com os números-chave).
   - Bloco 2: Tabela / Visual Estruturado.
   - Bloco 3: Principais Drivers e Impacto Regulatório/Climático.
   - Bloco 4: Próximas Perguntas Recomendadas para Aprofundamento.
""",
}


def build_verified_queries(project_id: str = PROJECT_ID) -> List[Dict[str, Any]]:
    """Retorna as 12 Verified Queries parametrizadas em conformidade com as 7 Regras de Ouro."""
    return [
        {
            "id": "vq_01_mcp_pvd_hidrologia_submercado",
            "title": "Exposição MCP (PLD/SATI) + Hidrologia D+7 por Submercado",
            "domain": "mcp_sati",
            "natural_language_examples": [
                "Qual a exposição no MCP e hidrologia P90 no Sul?",
                "Como estão PLD, EAR, chuva P90 e estresse climático no submercado?",
            ],
            "params": {"subsistema": ("STRING", "S")},
            "sql": f"""
            SELECT
              s.subsistema,
              s.pld_base_rs_mwh,
              c.pld_rs_mwh AS pld_atual_rs_mwh,
              c.spread_maximo_regional_rs_mwh,
              s.ear_percentual,
              s.temp_max_5km_p90_c,
              s.fator_geracao_p10,
              s.fator_geracao_p90,
              s.fator_carga_p90,
              s.fator_pld_p90,
              ROUND(AVG(h.chuva_168h_p90_mm), 1) AS chuva_7d_p90_media_bacias_mm,
              ROUND(AVG(h.ena_atual_pct_mlt), 1) AS ena_atual_media_pct_mlt,
              ROUND(AVG(h.ena_projetada_d7_p90_pct_mlt), 1) AS ena_d7_p90_pct_mlt
            FROM `{project_id}.gold_kpis.kpi_sati_stress_climatico_referencia` s
            JOIN `{project_id}.gold_kpis.kpi_ccee_mercado_resumo` c
              ON s.subsistema = c.subsistema
            LEFT JOIN `{project_id}.gold_kpis.kpi_hidrologia_bacias_weathernext` h
              ON s.subsistema = h.subsistema
            WHERE (@subsistema = 'SIN' OR s.subsistema = @subsistema)
              AND s.subsistema IS NOT NULL
            GROUP BY
              s.subsistema, s.pld_base_rs_mwh, c.pld_rs_mwh, c.spread_maximo_regional_rs_mwh,
              s.ear_percentual, s.temp_max_5km_p90_c, s.fator_geracao_p10,
              s.fator_geracao_p90, s.fator_carga_p90, s.fator_pld_p90
            ORDER BY s.subsistema ASC
            """,
        },
        {
            "id": "vq_02_dec_impacto_climatico_bqml",
            "title": "Previsão BigQuery ML (XGBoost) de Impacto no DEC sob Cenário P90",
            "domain": "dec_bqml",
            "natural_language_examples": [
                "Qual o impacto de chuva e vento P90 no DEC das distribuidoras?",
                "Quais concessões têm maior delta de DEC previsto pelo XGBoost?",
            ],
            "params": {"subsistema": ("STRING", "S"), "top_n": ("INT64", 10)},
            "sql": f"""
            SELECT
              distribuidora,
              nome_concessionaria,
              sigla_uf,
              subsistema,
              vento_10m_p90_kmh,
              chuva_72h_p90_mm,
              dec_atual_horas,
              dec_limite_aneel_horas,
              dec_previsto_p50_horas,
              dec_previsto_p90_horas,
              delta_dec_p90_horas,
              impacto_compensacao_p90_rs_mm
            FROM `{project_id}.gold_kpis.kpi_bqml_previsao_dec_clima`
            WHERE (@subsistema = 'SIN' OR subsistema = @subsistema)
              AND distribuidora IS NOT NULL
            QUALIFY ROW_NUMBER() OVER (ORDER BY delta_dec_p90_horas DESC, impacto_compensacao_p90_rs_mm DESC) <= @top_n
            ORDER BY delta_dec_p90_horas DESC, impacto_compensacao_p90_rs_mm DESC
            """,
        },
        {
            "id": "vq_03_curtailment_complexos_risco",
            "title": "Ranking de Complexos Eólicos/Solares por Risco de Curtailment P90",
            "domain": "curtailment",
            "natural_language_examples": [
                "Quais parques eólicos e solares sofrem maior risco de curtailment?",
                "Qual a receita em risco por cortes REL/CNF/ENE no Nordeste?",
            ],
            "params": {"subsistema": ("STRING", "SIN"), "top_n": ("INT64", 10)},
            "sql": f"""
            SELECT
              complexo_id,
              nome,
              fonte,
              sigla_uf,
              subsistema,
              potencia_instalada_mw,
              limite_escoamento_mw,
              geracao_media_p50_mw,
              geracao_pico_p90_mw,
              curtailment_previsto_pct,
              cod_razao_predominante,
              receita_em_risco_rs_mil_dia,
              nivel_risco_curtailment
            FROM `{project_id}.gold_kpis.kpi_previsao_renovavel_curtailment`
            WHERE (@subsistema = 'SIN' OR subsistema = @subsistema)
              AND complexo_id IS NOT NULL
            QUALIFY ROW_NUMBER() OVER (ORDER BY receita_em_risco_rs_mil_dia DESC) <= @top_n
            ORDER BY receita_em_risco_rs_mil_dia DESC
            """,
        },
        {
            "id": "vq_04_carga_liquida_bqml_p50_p90",
            "title": "Projeção Horária de Carga Líquida P50 vs P90 (BigQuery ML XGBoost)",
            "domain": "carga_liquida_bqml",
            "natural_language_examples": [
                "Como evolui a carga líquida P50 e P90 com calor extremo e queda solar?",
                "Há risco de rampa crítica de carga líquida nas próximas 72 horas?",
            ],
            "params": {"subsistema": ("STRING", "SE_CO"), "horizon_hours": ("INT64", 72)},
            "sql": f"""
            SELECT
              subsistema,
              CAST(forecast_time AS STRING) AS forecast_time,
              lead_hours,
              carga_liquida_p50_mw,
              carga_liquida_p90_mw,
              delta_carga_p90_mw,
              temp_max_5km_p90_c,
              irradiancia_p50_wm2,
              risco_rampa_critica
            FROM `{project_id}.gold_kpis.kpi_bqml_previsao_carga_liquida`
            WHERE (@subsistema = 'SIN' OR subsistema = @subsistema)
              AND lead_hours <= @horizon_hours
              AND forecast_time IS NOT NULL
            ORDER BY subsistema ASC, lead_hours ASC
            """,
        },
        {
            "id": "vq_05_hidrologia_bacias_ena_d7",
            "title": "Hidrologia por Bacias (ENA % MLT) e Chuva Acumulada 7d WeatherNext 3",
            "domain": "hidrologia",
            "natural_language_examples": [
                "Qual a previsão de chuva P90 nas bacias do Sul e impacto na ENA D+7?",
                "Quais bacias estão em tendência de recuperação ou depleção?",
            ],
            "params": {"subsistema": ("STRING", "S")},
            "sql": f"""
            SELECT
              bacia_id,
              nom_bacia,
              subsistema,
              capacidade_uhe_mw,
              ena_atual_pct_mlt,
              chuva_72h_p90_mm,
              chuva_168h_p50_mm,
              chuva_168h_p90_mm,
              ena_projetada_d7_p50_pct_mlt,
              ena_projetada_d7_p90_pct_mlt,
              tendencia_hidrologica,
              impacto_gsf_estimado
            FROM `{project_id}.gold_kpis.kpi_hidrologia_bacias_weathernext`
            WHERE (@subsistema = 'SIN' OR subsistema = @subsistema)
              AND bacia_id IS NOT NULL
            ORDER BY chuva_168h_p90_mm DESC, capacidade_uhe_mw DESC
            """,
        },
        {
            "id": "vq_06_sati_multiplicadores_climaticos",
            "title": "Parâmetros Climáticos do Agente SATI por Subsistema",
            "domain": "mcp_sati",
            "natural_language_examples": [
                "Quais são os multiplicadores de estresse térmico e PLD P90 no SATI?",
            ],
            "params": {"subsistema": ("STRING", "SIN")},
            "sql": f"""
            SELECT
              subsistema,
              pld_base_rs_mwh,
              ear_percentual,
              temp_max_5km_p90_c,
              fator_geracao_p10,
              fator_geracao_p50,
              fator_geracao_p90,
              fator_carga_p90,
              fator_pld_p10,
              fator_pld_p90
            FROM `{project_id}.gold_kpis.kpi_sati_stress_climatico_referencia`
            WHERE (@subsistema = 'SIN' OR subsistema = @subsistema)
              AND subsistema IS NOT NULL
            ORDER BY fator_pld_p90 DESC, temp_max_5km_p90_c DESC
            """,
        },
        {
            "id": "vq_07_bqml_comparativo_modelos",
            "title": "Métricas Comparativas dos Modelos BigQuery ML (Linear vs XGBoost)",
            "domain": "ml_governance",
            "natural_language_examples": [
                "Qual modelo de Machine Learning venceu no BigQuery ML e qual o RMSE e R2?",
            ],
            "params": {},
            "sql": f"""
            SELECT
              model_name,
              target_domain,
              model_type,
              mean_absolute_error,
              root_mean_squared_error,
              r2_score,
              median_absolute_error,
              is_champion,
              CAST(trained_at AS STRING) AS trained_at
            FROM `{project_id}.gold_kpis.kpi_bqml_modelos_metricas`
            WHERE model_name IS NOT NULL
            ORDER BY target_domain ASC, root_mean_squared_error ASC
            """,
        },
        {
            "id": "vq_08_bqml_feature_importance",
            "title": "Explicabilidade Global (ML.GLOBAL_EXPLAIN) das Features nos Modelos XGBoost",
            "domain": "ml_governance",
            "natural_language_examples": [
                "Quais variáveis climáticas mais explicam o DEC e a carga líquida?",
            ],
            "params": {"top_n": ("INT64", 6)},
            "sql": f"""
            SELECT
              model_name,
              target_domain,
              feature,
              attribution,
              rank_importancia
            FROM `{project_id}.gold_kpis.kpi_bqml_feature_importance`
            WHERE feature IS NOT NULL
            QUALIFY ROW_NUMBER() OVER (PARTITION BY target_domain ORDER BY rank_importancia ASC) <= @top_n
            ORDER BY target_domain ASC, rank_importancia ASC
            """,
        },
        {
            "id": "vq_09_transmissao_pvd_concessoes",
            "title": "Concessões de Transmissão Ordenadas por Risco de PVd sobre a RAP",
            "domain": "pvd_transmissao",
            "natural_language_examples": [
                "Qual o risco de PVd nas concessões de transmissão e impacto sobre a RAP?",
                "Quais transmissoras têm maior percentual de PVd?",
            ],
            "params": {"top_n": ("INT64", 12)},
            "sql": f"""
            SELECT
              concessionaria,
              sigla,
              holding,
              ano_ciclo,
              rap_homologada_rs_mm,
              pvd_rs_mm,
              pvd_sobre_rap_pct,
              disponibilidade_pct,
              ens_mwh,
              status
            FROM `{project_id}.gold_kpis.kpi_transmissao_concessoes`
            WHERE concessionaria IS NOT NULL
            QUALIFY ROW_NUMBER() OVER (ORDER BY pvd_sobre_rap_pct DESC) <= @top_n
            ORDER BY pvd_sobre_rap_pct DESC
            """,
        },
        {
            "id": "vq_10_cvm_financeiro_empresas",
            "title": "Saúde Financeira Setorial CVM (EBITDA, Dívida Líquida e Alavancagem)",
            "domain": "cvm_financeiro",
            "natural_language_examples": [
                "Qual a alavancagem financeira e EBITDA das empresas de energia na CVM?",
            ],
            "params": {},
            "sql": f"""
            SELECT
              empresa,
              ticker,
              segmento,
              CAST(ano_referencia AS STRING) AS ano_referencia,
              receita_liquida_rs_mm,
              ebitda_rs_mm,
              margem_ebitda_pct,
              lucro_liquido_rs_mm,
              divida_liquida_rs_mm,
              alavancagem
            FROM `{project_id}.gold_kpis.kpi_financeiro_dre_empresas`
            WHERE empresa IS NOT NULL
            ORDER BY ebitda_rs_mm DESC
            """,
        },
        {
            "id": "vq_11_mmgd_expansao_por_uf",
            "title": "Ranking de Expansão MMGD por UF e Market Share",
            "domain": "mmgd",
            "natural_language_examples": [
                "Quais estados lideram a potência instalada de geração distribuída MMGD?",
            ],
            "params": {"subsistema": ("STRING", "SIN"), "top_n": ("INT64", 10)},
            "sql": f"""
            SELECT
              sigla_uf,
              subsistema,
              total_conexoes,
              potencia_instalada_mw,
              energia_autogerada_gwh_mes,
              market_share_nacional_pct,
              ranking_nacional_potencia
            FROM `{project_id}.gold_kpis.kpi_mmgd_expansao_uf`
            WHERE (@subsistema = 'SIN' OR subsistema = @subsistema)
              AND sigla_uf IS NOT NULL
            QUALIFY ROW_NUMBER() OVER (ORDER BY potencia_instalada_mw DESC) <= @top_n
            ORDER BY potencia_instalada_mw DESC
            """,
        },
        {
            "id": "vq_12_alertas_climaticos_preditivos",
            "title": "Alertas Preditivos WeatherNext 3 Ativos (Horizonte D+7)",
            "domain": "alertas",
            "natural_language_examples": [
                "Quais alertas climáticos críticos estão ativos no SIN?",
            ],
            "params": {"subsistema": ("STRING", "SIN")},
            "sql": f"""
            SELECT
              id,
              nivel,
              modulo,
              titulo,
              descricao,
              subsistema,
              horizonte_horas,
              probabilidade_referencia,
              data_evento
            FROM `{project_id}.gold_kpis.kpi_alertas_climaticos_preditivos`
            WHERE (@subsistema = 'SIN' OR subsistema = @subsistema OR subsistema = 'SIN')
              AND id IS NOT NULL
            ORDER BY
              CASE WHEN nivel = 'critico' THEN 1 WHEN nivel = 'alerta' THEN 2 ELSE 3 END ASC,
              horizonte_horas ASC
            """,
        },
    ]


def validate_verified_queries_preflight(
    client: bigquery.Client = None,
    project_id: str = PROJECT_ID,
) -> Dict[str, Any]:
    """
    Executa validação pre-flight obrigatória nas 12 Verified Queries:
    1. Dry-run validando sintaxe e estimativa < 500 GB.
    2. Execução física real em `us-central1` com job label `ca-bq-job: true` e guardrail <= 500 MB.
    3. Confirmação estrita `rows_returned > 0` e zero erros.
    """
    bq = client or get_bigquery_client(location=LOCATION)
    if not bq:
        raise RuntimeError("BigQuery client indisponível para pre-flight das Verified Queries.")

    queries = build_verified_queries(project_id=project_id)
    results: List[Dict[str, Any]] = []
    passed = 0

    for q in queries:
        bq_params = [
            bigquery.ScalarQueryParameter(name, p_type, val)
            for name, (p_type, val) in q.get("params", {}).items()
        ]
        dry_cfg = bigquery.QueryJobConfig(
            query_parameters=bq_params,
            dry_run=True,
            use_query_cache=False,
        )
        dry_job = bq.query(q["sql"], job_config=dry_cfg, location=LOCATION)
        est_bytes = int(dry_job.total_bytes_processed or 0)
        if est_bytes >= MAX_DRY_RUN_BYTES:
            raise ValueError(f"Verified query {q['id']} excede teto de 500 GB ({est_bytes} bytes).")

        exec_cfg = bigquery.QueryJobConfig(
            query_parameters=bq_params,
            use_query_cache=False,
            maximum_bytes_billed=MAX_BILLED_BYTES,
            labels={"ca-bq-job": "true"},
        )
        rows = list(bq.query(q["sql"], job_config=exec_cfg, location=LOCATION).result())
        row_cnt = len(rows)
        if row_cnt > 0:
            passed += 1
        results.append({
            "id": q["id"],
            "title": q["title"],
            "dry_run_bytes": est_bytes,
            "rows_returned": row_cnt,
            "status": "PASSED" if row_cnt > 0 else "EMPTY",
        })

    return {
        "total": len(queries),
        "passed": passed,
        "all_passed": passed == len(queries),
        "results": results,
    }

export type SubsystemId = 'SE_CO' | 'S' | 'NE' | 'N' | 'SIN';

export interface SubsystemInfo {
  id: SubsystemId;
  name: string;
  uf_list: string[];
  peso_carga: number;
}

export interface ExecutiveSummary {
  kpis_destaque: {
    ear_sin_pct: { valor: number; meta: number; unidade: string; status: string; tendencia: string };
    cmo_medio_sin: { valor: number; unidade: string; status: string; tendencia: string };
    pld_medio: { valor: number; teto: number; piso: number; unidade: string; status: string };
    gsf_risco_hidro: { valor: number; alerta: string; unidade: string; status: string };
    rap_nacional: { valor: number; unidade: string; status: string };
    perdas_totais: { valor: number; meta: number; unidade: string; status: string };
    ebitda_setorial: { valor: number; unidade: string; status: string };
    bandeira_tarifaria: { valor: string; adicional: string; status: string };
  };
  matriz_sintese: Array<{
    categoria: string;
    cadeia: string[];
    owner: string;
    kpis: string;
    status: string;
    nivel: 'sucesso' | 'alerta' | 'critico';
  }>;
  subsistemas_resumo: SubsystemInfo[];
  alertas_recentes: AlertItem[];
}

export interface AlertItem {
  id: string;
  nivel: 'critico' | 'alerta' | 'info';
  modulo: string;
  titulo: string;
  descricao: string;
  data_evento: string;
  origem?: 'regulatorio' | 'climatico';
  horizonte_horas?: number;
  subsistema?: string;
  probabilidade_referencia?: string;
}

export interface WeatherSubsystemSummary {
  subsistema: SubsystemId;
  nome: string;
  vento_10m_p90_kmh: number;
  vento_100m_p90_kmh: number;
  chuva_72h_p90_mm: number;
  irradiancia_pico_p50_wm2: number;
  temp_max_5km_p90_c: number;
  indice_calor_max_c: number;
  indice_risco_climatico: number;
  nivel_alerta: 'critico' | 'alerta' | 'normal';
  status_climatico: string;
}

export interface DistributionWeatherRisk {
  distribuidora: string;
  nome_concessionaria: string;
  sigla_uf: string;
  subsistema: string;
  conjuntos_em_pressao: number;
  dec_apurado_horas: number;
  dec_limite_aneel_horas: number;
  vento_10m_pico_p90_kmh: number;
  chuva_acum_24h_p90_mm: number;
  chuva_acum_72h_p90_mm: number;
  janela_pico_utc: string;
  indice_risco_climatico: number;
  nivel_alerta: 'critico' | 'alerta' | 'normal';
  exposicao_dec_adicional_horas: number;
  impacto_componente_q_estimado_pct: number;
}

export interface MmgdWeatherForecastPoint {
  lead_hours: number;
  forecast_label: string;
  forecast_time: string;
  mmgd_geracao_p10_mw: number;
  mmgd_geracao_p50_mw: number;
  mmgd_geracao_p90_mw: number;
  temp_max_5km_p90_c: number;
  indice_calor_5km_c: number;
  risco_rampa_vespertina: boolean;
}

export interface WeatherRadarOverview {
  subsystem_selected: SubsystemId;
  init_time: string;
  horizon_hours: number;
  kpis_resumo: {
    maior_rajada_10m_p90_kmh: number;
    maior_chuva_72h_p90_mm: number;
    pico_termico_5km_p90_c: number;
    distribuidoras_em_risco: number;
    total_distribuidoras_monitoradas: number;
  };
  subsystems_summary: Record<string, WeatherSubsystemSummary>;
  distribution_risk: DistributionWeatherRisk[];
  mmgd_forecast: MmgdWeatherForecastPoint[];
  predictive_alerts: AlertItem[];
  _metadata?: Record<string, any>;
}

export interface ProretInput {
  distribuidora: string;
  brr_liquida_rs_mm: number;
  wacc_regulatorio_pct: number;
  opex_eficiente_rs_mm: number;
  fator_x_pct: number;
  componente_q_pct: number;
  mercado_faturado_gwh: number;
  custos_parcela_a_rs_mm: number;
}

export interface ProretResult {
  remuneracao_capital_rs_mm: number;
  opex_eficiente_rs_mm: number;
  deducao_fator_x_rs_mm: number;
  ajuste_componente_q_rs_mm: number;
  parcela_b_rs_mm: number;
  parcela_a_rs_mm: number;
  receita_requerida_total_rs_mm: number;
  tarifa_media_rs_mwh: number;
  tarifa_media_rs_kwh: number;
  impacto_tarifa_percentual: number;
  analise_qualidade_dec_fec: string;
  detalhes_calculo: Record<string, any>;
}

export interface RenewableComplexForecast {
  complexo_id: string;
  polo_id: string;
  nome: string;
  fonte: 'EOL' | 'UFV' | string;
  sigla_uf: string;
  subsistema: SubsystemId | string;
  potencia_instalada_mw: number;
  limite_escoamento_mw: number;
  siga_potencia_regional_mw?: number;
  geracao_media_p10_mw: number;
  geracao_media_p50_mw: number;
  geracao_pico_p90_mw: number;
  vento_100m_pico_p90_kmh?: number;
  irradiancia_pico_p50_wm2?: number;
  excedente_mw: number;
  curtailment_previsto_pct: number;
  cod_razao_predominante: 'REL' | 'CNF' | 'ENE' | 'PAR' | string;
  energia_em_risco_mwh_dia: number;
  receita_em_risco_rs_mil_dia: number;
  nivel_risco_curtailment: 'critico' | 'alerta' | 'normal' | string;
}

export interface RenewableSeriesPoint {
  lead_hours: number;
  forecast_label: string;
  geracao_p10_mw: number;
  geracao_p50_mw: number;
  geracao_p90_mw: number;
  limite_escoamento_mw: number;
}

export interface HydroBasinForecast {
  bacia_id: string;
  nom_bacia: string;
  subsistema: SubsystemId | string;
  capacidade_uhe_mw: number;
  ena_atual_pct_mlt: number;
  ena_mwmed?: number;
  classificacao_hidrologica?: string;
  chuva_72h_p50_mm: number;
  chuva_72h_p90_mm: number;
  chuva_168h_p50_mm: number;
  chuva_168h_p90_mm: number;
  ena_projetada_d7_p10_pct_mlt: number;
  ena_projetada_d7_p50_pct_mlt: number;
  ena_projetada_d7_p90_pct_mlt: number;
  tendencia_hidrologica: string;
  impacto_gsf_estimado: number;
}

export interface SigaPlantGeo {
  cod_ceg: string;
  nome_usina: string;
  tipo_geracao: string;
  sigla_uf: string;
  subsistema: string;
  municipio?: string;
  potencia_instalada_mw: number;
  latitude: number;
  longitude: number;
  fase?: string;
}

export interface SatiClimaticReference {
  subsistema: string;
  pld_base_rs_mwh: number;
  ear_percentual?: number;
  temp_max_5km_p90_c: number;
  fator_geracao_p10: number;
  fator_geracao_p50: number;
  fator_geracao_p90: number;
  fator_carga_p90: number;
  fator_pld_p10: number;
  fator_pld_p90: number;
  weather_init_time?: string;
}

export interface GenerationHydroOverview {
  subsystem_selected: string;
  init_time: string;
  horizon_hours: number;
  kpis_resumo: {
    geracao_renovavel_pico_p50_mw: number;
    curtailment_risco_p90_mwh_dia: number;
    receita_risco_curtailment_rs_mil_dia: number;
    chuva_media_bacias_7d_p90_mm: number;
    complexos_em_alerta_curtailment: number;
  };
  renewable_complexes: RenewableComplexForecast[];
  renewable_series: RenewableSeriesPoint[];
  hydro_basins: HydroBasinForecast[];
  sati_reference: Record<string, SatiClimaticReference>;
  siga_plants: SigaPlantGeo[];
  _metadata?: Record<string, any>;
}

export interface SatiStressScenario {
  scenario: string;
  net_exposure_mwh: number;
  total_exposure_brl: number;
  prudential_margin_brl: number;
  required_additional_guarantee_brl: number;
  recommendation: string;
}

export interface SatiStressTestInput {
  ccee_code: string;
  company_code: string;
  subsystem: 'SE_CO' | 'S' | 'NE' | 'N';
  assessment_date?: string;
  base_consumption_mw: number;
  renewable_generation_mw: number;
  bilateral_contracts_mw: number;
  existing_guarantees_brl: number;
  pld_base_brl_mwh?: number;
  prudential_margin_rate: number;
  create_parked_document: boolean;
  parked_scenario: 'p10' | 'p50' | 'p90';
}

export interface SatiStressTestResult {
  proposal_id: string;
  ccee_code: string;
  company_code: string;
  subsystem: string;
  assessment_date: string;
  existing_guarantees_brl: number;
  pld_base_brl_mwh: number;
  weather_context: Record<string, any>;
  scenarios: {
    p10: SatiStressScenario;
    p50: SatiStressScenario;
    p90: SatiStressScenario;
  };
  climatic_var_delta_brl: number;
  recommended_prudential_guarantee_brl: number;
  sap_parked_document: string | null;
  maker_checker_status: string;
  sap_response: Record<string, any> | null;
  executive_summary: string;
  _metadata?: Record<string, any>;
}

export interface BqmlModelMetric {
  model_name: string;
  target_domain: 'dec_clima' | 'carga_liquida' | string;
  model_type: 'LINEAR_REG' | 'BOOSTED_TREE_REGRESSOR' | string;
  mean_absolute_error: number;
  root_mean_squared_error: number;
  r2_score: number;
  median_absolute_error: number;
  is_champion: boolean;
  trained_at: string;
}

export interface BqmlFeatureImportance {
  model_name: string;
  target_domain: string;
  feature: string;
  attribution: number;
  rank_importancia: number;
}

export interface BqmlDecPrediction {
  distribuidora: string;
  nome_concessionaria: string;
  sigla_uf: string;
  subsistema: string;
  vento_10m_p90_kmh: number;
  chuva_72h_p90_mm: number;
  dec_atual_horas: number;
  dec_limite_aneel_horas: number;
  dec_previsto_p50_horas: number;
  dec_previsto_p90_horas: number;
  delta_dec_p90_horas: number;
  impacto_compensacao_p90_rs_mm: number;
  init_time: string;
}

export interface BqmlNetLoadPrediction {
  subsistema: string;
  forecast_time: string;
  lead_hours: number;
  carga_liquida_p50_mw: number;
  carga_liquida_p90_mw: number;
  delta_carga_p90_mw: number;
  temp_max_5km_p90_c: number;
  irradiancia_p50_wm2: number;
  risco_rampa_critica: boolean;
  init_time: string;
}

export interface BqmlOverviewResponse {
  modelos_metricas: BqmlModelMetric[];
  feature_importance: BqmlFeatureImportance[];
  previsao_dec_clima: BqmlDecPrediction[];
  previsao_carga_liquida: BqmlNetLoadPrediction[];
  _metadata?: Record<string, any>;
}

export interface OkfCatalogResponse {
  agent_spec: {
    agent_id: string;
    display_name: string;
    mutually_exclusive_mode: string;
    description: string;
    governed_tables_count: number;
    governed_tables: string[];
  };
  okf_counts: {
    datasets: number;
    tables: number;
    metrics: number;
    computations: number;
    total_concepts: number;
  };
  metrics_catalog: Array<Record<string, any>>;
  verified_queries: Array<{
    id: string;
    title: string;
    domain: string;
    natural_language_examples: string[];
    params: string[];
  }>;
}

export interface CopilotAskRequest {
  question: string;
  subsystem?: SubsystemId;
  scenario?: 'P10' | 'P50' | 'P90';
  include_sql?: boolean;
}

export interface CopilotChartSpec {
  title: string;
  xKey: string;
  bars: Array<{
    dataKey: string;
    name: string;
    color: string;
  }>;
  data: Array<Record<string, any>>;
}

export interface CopilotAskResponse {
  question: string;
  disambiguation_needed: boolean;
  disambiguation_prompt: string | null;
  disambiguation_options: string[];
  subsystem: string;
  scenario: string;
  executive_summary: string;
  structured_tables: Array<{
    title: string;
    rows: Array<Record<string, any>>;
  }>;
  chart_spec: CopilotChartSpec | null;
  key_drivers: string[];
  follow_up_questions: string[];
  governance_trace: {
    agent_id: string;
    mutually_exclusive_mode: string;
    okf_concepts_used: string[];
    verified_queries_executed: string[];
    sql_executed: string[];
    bqml_models_used: string[];
    bq_job_labels: Record<string, string>;
    data_source: string;
    latency_ms: number;
  };
}

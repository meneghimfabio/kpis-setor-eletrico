import React, { useEffect, useMemo, useState } from 'react';
import {
  Area,
  Bar,
  BarChart,
  CartesianGrid,
  ComposedChart,
  Legend,
  Line,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import {
  Activity,
  AlertTriangle,
  CheckCircle2,
  Droplets,
  FileCheck2,
  Landmark,
  ShieldAlert,
  Sun,
  Waves,
  Wind,
} from 'lucide-react';
import { StatCard } from '../components/common/StatCard';
import { Badge } from '../components/common/Badge';
import { apiService } from '../services/api';
import type {
  GenerationHydroOverview,
  HydroBasinForecast,
  RenewableComplexForecast,
  SatiStressScenario,
  SatiStressTestInput,
  SatiStressTestResult,
  SubsystemId,
} from '../types';

interface GenerationHydroSatiProps {
  selectedSubsystem?: SubsystemId;
}

const HORIZON_OPTIONS = [24, 48, 72, 120, 168];

const SATI_SUBSYSTEMS: Array<{ id: 'SE_CO' | 'S' | 'NE' | 'N'; label: string }> = [
  { id: 'SE_CO', label: 'SE / Centro-Oeste' },
  { id: 'S', label: 'Sul' },
  { id: 'NE', label: 'Nordeste' },
  { id: 'N', label: 'Norte' },
];

const formatCurrencyBrl = (value: number): string =>
  new Intl.NumberFormat('pt-BR', {
    style: 'currency',
    currency: 'BRL',
    maximumFractionDigits: 2,
  }).format(value);

const reasonLabel = (cod: string): { text: string; variant: 'critico' | 'alerta' | 'info' | 'neutro' } => {
  if (cod === 'REL') return { text: 'REL · Confiabilidade Elétrica', variant: 'critico' };
  if (cod === 'CNF') return { text: 'CNF · Indisponibilidade', variant: 'alerta' };
  if (cod === 'ENE') return { text: 'ENE · Razão Energética', variant: 'info' };
  return { text: cod || 'ENE', variant: 'neutro' };
};

const riskBadgeVariant = (level: string): 'critico' | 'alerta' | 'sucesso' => {
  if (level === 'critico') return 'critico';
  if (level === 'alerta') return 'alerta';
  return 'sucesso';
};

const formatInitTime = (iso?: string): string => {
  if (!iso) return '—';
  const dt = new Date(iso);
  if (Number.isNaN(dt.getTime())) return iso;
  return dt.toLocaleString('pt-BR', {
    day: '2-digit',
    month: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
  });
};

export const GenerationHydroSati: React.FC<GenerationHydroSatiProps> = ({
  selectedSubsystem = 'SIN',
}) => {
  const [horizonHours, setHorizonHours] = useState<number>(72);
  const requestKey = `${selectedSubsystem}:${horizonHours}`;

  const [state, setState] = useState<{
    loadedKey: string;
    payload: GenerationHydroOverview | null;
    errorKey: string | null;
    error: string | null;
  }>({
    loadedKey: '',
    payload: null,
    errorKey: null,
    error: null,
  });

  const [fonteFilter, setFonteFilter] = useState<'TODAS' | 'EOL' | 'UFV'>('TODAS');

  const initialSatiSub: 'SE_CO' | 'S' | 'NE' | 'N' =
    selectedSubsystem === 'S' || selectedSubsystem === 'NE' || selectedSubsystem === 'N'
      ? selectedSubsystem
      : 'SE_CO';

  const [satiForm, setSatiForm] = useState<SatiStressTestInput>({
    ccee_code: 'AG_ENER_01',
    company_code: '1000',
    subsystem: initialSatiSub,
    base_consumption_mw: 320,
    renewable_generation_mw: 140,
    bilateral_contracts_mw: 120,
    existing_guarantees_brl: 45000,
    prudential_margin_rate: 0.05,
    create_parked_document: false,
    parked_scenario: 'p90',
  });

  const [satiState, setSatiState] = useState<{
    running: boolean;
    result: SatiStressTestResult | null;
    error: string | null;
  }>({
    running: false,
    result: null,
    error: null,
  });

  useEffect(() => {
    let cancelled = false;
    apiService
      .getGenerationHydroOverview(selectedSubsystem, horizonHours)
      .then((res) => {
        if (!cancelled) {
          setState({
            loadedKey: requestKey,
            payload: res,
            errorKey: null,
            error: null,
          });
        }
      })
      .catch(() => {
        if (!cancelled) {
          setState((prev) => ({
            ...prev,
            errorKey: requestKey,
            error: 'Não foi possível carregar os dados de Geração Renovável & Hidrologia.',
          }));
        }
      });
    return () => {
      cancelled = true;
    };
  }, [selectedSubsystem, horizonHours, requestKey]);

  const loading = state.loadedKey !== requestKey && state.errorKey !== requestKey;
  const error = state.errorKey === requestKey ? state.error : null;
  const data = state.payload;

  const filteredComplexes = useMemo<RenewableComplexForecast[]>(() => {
    const items = data?.renewable_complexes ?? [];
    if (fonteFilter === 'TODAS') return items;
    return items.filter((item) => item.fonte === fonteFilter);
  }, [data, fonteFilter]);

  const hydroBasins = useMemo<HydroBasinForecast[]>(() => data?.hydro_basins ?? [], [data]);
  const activeSatiRef = data?.sati_reference?.[satiForm.subsystem];

  const handleRunSati = async (createParked: boolean) => {
    setSatiState({ running: true, result: satiState.result, error: null });
    try {
      const result = await apiService.runSatiStressTest({
        ...satiForm,
        create_parked_document: createParked,
      });
      setSatiState({ running: false, result, error: null });
    } catch {
      setSatiState((prev) => ({
        running: false,
        result: prev.result,
        error: 'Falha ao executar o stress-test climático no Agente SATI.',
      }));
    }
  };

  if (loading && !data) {
    return (
      <div className="flex flex-col items-center justify-center h-96 space-y-3 text-slate-500">
        <Waves className="w-8 h-8 text-blue-600 animate-pulse" />
        <p className="text-sm font-medium">
          Cruzando WeatherNext 3 com usinas ANEEL SIGA, curtailment ONS e bacias ENA...
        </p>
      </div>
    );
  }

  if (error && !data) {
    return (
      <div className="bg-red-50 border border-red-200 text-red-700 rounded-xl p-6 text-sm">
        <p className="font-bold">Erro de Carregamento</p>
        <p className="mt-1">{error}</p>
      </div>
    );
  }

  const kpis = data?.kpis_resumo;
  const sourceLabel = data?._metadata?.source || 'weathernext3_fallback';
  const biAccelerated = Boolean(data?._metadata?.bi_engine_accelerated);

  const renderScenarioCard = (
    key: 'p10' | 'p50' | 'p90',
    title: string,
    subtitle: string,
    scenario: SatiStressScenario,
    tone: 'amber' | 'blue' | 'red',
  ) => {
    const borderClass =
      tone === 'red'
        ? 'border-red-200 bg-red-50/70'
        : tone === 'amber'
          ? 'border-amber-200 bg-amber-50/70'
          : 'border-blue-200 bg-blue-50/60';
    const deficit = Number(scenario.required_additional_guarantee_brl ?? 0);
    return (
      <div key={key} className={`rounded-xl border p-4 ${borderClass}`}>
        <div className="flex items-center justify-between">
          <div>
            <p className="text-xs font-bold uppercase tracking-wider text-slate-600">{title}</p>
            <p className="text-[11px] text-slate-500">{subtitle}</p>
          </div>
          <Badge variant={deficit > 0 ? 'critico' : 'sucesso'}>
            {deficit > 0 ? 'Déficit' : 'Coberto'}
          </Badge>
        </div>
        <div className="mt-3 space-y-1.5 text-xs">
          <div className="flex justify-between">
            <span className="text-slate-600">Exposição Líquida:</span>
            <span className="font-semibold text-slate-900">
              {Number(scenario.net_exposure_mwh ?? 0).toLocaleString('pt-BR', { maximumFractionDigits: 1 })} MWh
            </span>
          </div>
          <div className="flex justify-between">
            <span className="text-slate-600">Exposição Spot:</span>
            <span className="font-semibold text-slate-900">
              {formatCurrencyBrl(Number(scenario.total_exposure_brl ?? 0))}
            </span>
          </div>
          <div className="flex justify-between">
            <span className="text-slate-600">Margem Prudencial:</span>
            <span className="font-semibold text-slate-900">
              {formatCurrencyBrl(Number(scenario.prudential_margin_brl ?? 0))}
            </span>
          </div>
          <div className="flex justify-between border-t border-slate-200/80 pt-1.5">
            <span className="text-slate-600">Aporte Adicional:</span>
            <span className={`font-bold ${deficit > 0 ? 'text-red-700' : 'text-emerald-700'}`}>
              {formatCurrencyBrl(deficit)}
            </span>
          </div>
        </div>
      </div>
    );
  };

  return (
    <div className="space-y-6">
      {/* Cabeçalho Executiva + Seletor de Horizonte */}
      <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm flex flex-col lg:flex-row lg:items-center lg:justify-between gap-4">
        <div>
          <div className="flex items-center flex-wrap gap-2">
            <Badge variant={biAccelerated ? 'sucesso' : 'info'}>
              {biAccelerated ? 'BigQuery Gold + WeatherNext 3' : `Modelo Físico (${sourceLabel})`}
            </Badge>
            <Badge variant="neutro">SIGA ANEEL + ONS Curtailment/ENA + CCEE SATI</Badge>
          </div>
          <h2 className="text-lg font-bold text-slate-900 mt-2">
            Previsão Renovável, Hidrologia & Tesouraria Agêntica (SATI)
          </h2>
          <p className="text-xs text-slate-500 mt-0.5">
            Rodada sinóptica {formatInitTime(data?.init_time)} • Subsistema: <span className="font-semibold">{selectedSubsystem}</span> • Horizonte: <span className="font-semibold">{horizonHours}h</span>
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <span className="text-xs font-medium text-slate-500 mr-1">Horizonte:</span>
          {HORIZON_OPTIONS.map((h) => (
            <button
              key={h}
              type="button"
              onClick={() => setHorizonHours(h)}
              className={`px-3 py-1.5 rounded-lg text-xs font-semibold transition-colors ${
                horizonHours === h
                  ? 'bg-blue-700 text-white shadow-sm'
                  : 'bg-slate-100 text-slate-700 hover:bg-slate-200'
              }`}
            >
              {h}h
            </button>
          ))}
        </div>
      </div>

      {/* KPIs Principais */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
        <StatCard
          title="Pico Renovável Previsto (P50)"
          value={`${(kpis?.geracao_renovavel_pico_p50_mw ?? 0).toLocaleString('pt-BR')} MW`}
          subtitle="Curvas físicas EOL 100m + UFV SSRD"
          icon={<Wind className="w-5 h-5" />}
          statusVariant="sucesso"
          statusText={`Alertas: ${kpis?.complexos_em_alerta_curtailment ?? 0}`}
        />
        <StatCard
          title="Energia em Risco de Curtailment (P90)"
          value={`${(kpis?.curtailment_risco_p90_mwh_dia ?? 0).toLocaleString('pt-BR')} MWh/d`}
          subtitle="Excedente acima do limite"
          icon={<AlertTriangle className="w-5 h-5" />}
          statusVariant={(kpis?.complexos_em_alerta_curtailment ?? 0) > 0 ? 'alerta' : 'sucesso'}
          statusText={`R$ ${(kpis?.receita_risco_curtailment_rs_mil_dia ?? 0).toLocaleString('pt-BR')}k/d`}
        />
        <StatCard
          title="Chuva Média Bacias D+7 (P90)"
          value={`${(kpis?.chuva_media_bacias_7d_p90_mm ?? 0).toLocaleString('pt-BR')} mm`}
          subtitle="8 bacias (ONS ENA + WN3)"
          icon={<Droplets className="w-5 h-5" />}
          statusVariant="info"
          statusText="Projeção D+7 & GSF"
        />
        <StatCard
          title="VaR Climático SATI (P90 − P50)"
          value={
            satiState.result
              ? formatCurrencyBrl(satiState.result.climatic_var_delta_brl)
              : activeSatiRef
                ? `PLD Base R$ ${activeSatiRef.pld_base_rs_mwh.toFixed(2)}`
                : 'Pronto p/ Simular'
          }
          subtitle="Estresse de garantia CCEE"
          icon={<Landmark className="w-5 h-5" />}
          statusVariant={satiState.result && satiState.result.climatic_var_delta_brl > 0 ? 'critico' : 'neutro'}
          statusText={
            satiState.result?.sap_parked_document
              ? `Parked: ${satiState.result.sap_parked_document}`
              : 'Maker-Checker SAP'
          }
        />
      </div>

      {/* Seção 1: Curva P10/P50/P90 vs Limite de Escoamento + Tabela Complexos SIGA */}
      <div className="grid grid-cols-1 xl:grid-cols-12 gap-6">
        <div className="xl:col-span-7 bg-white rounded-xl border border-slate-200 p-5 shadow-sm">
          <div className="flex items-center justify-between mb-4">
            <div>
              <h3 className="text-sm font-bold text-slate-900">
                Envelope de Geração Renovável (P10 / P50 / P90) vs Limite de Escoamento
              </h3>
              <p className="text-xs text-slate-500">
                Curva agregada SIN por lead horario ({horizonHours}h) — identificação preventiva de cortes REL/CNF/ENE
              </p>
            </div>
            <Badge variant="info">WeatherNext 3 0.1°</Badge>
          </div>
          <div className="h-72">
            <ResponsiveContainer width="100%" height="100%">
              <ComposedChart data={data?.renewable_series ?? []} margin={{ top: 10, right: 16, left: 0, bottom: 0 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis dataKey="forecast_label" tick={{ fontSize: 11, fill: '#64748b' }} />
                <YAxis tick={{ fontSize: 11, fill: '#64748b' }} unit=" MW" />
                <Tooltip
                  contentStyle={{ fontSize: '12px', borderRadius: '8px', borderColor: '#cbd5e1' }}
                />
                <Legend wrapperStyle={{ fontSize: '12px' }} />
                <Area
                  type="monotone"
                  dataKey="geracao_p90_mw"
                  name="Geração P90 (MW)"
                  fill="#93c5fd"
                  fillOpacity={0.35}
                  stroke="#2563eb"
                  strokeWidth={2}
                />
                <Line
                  type="monotone"
                  dataKey="geracao_p50_mw"
                  name="Geração P50 (MW)"
                  stroke="#0f766e"
                  strokeWidth={2.5}
                  dot={false}
                />
                <Line
                  type="monotone"
                  dataKey="geracao_p10_mw"
                  name="Geração P10 (MW)"
                  stroke="#64748b"
                  strokeWidth={1.5}
                  dot={false}
                />
                <Line
                  type="monotone"
                  dataKey="limite_escoamento_mw"
                  name="Limite Escoamento SIN (MW)"
                  stroke="#dc2626"
                  strokeDasharray="6 4"
                  strokeWidth={2}
                  dot={false}
                />
              </ComposedChart>
            </ResponsiveContainer>
          </div>
        </div>

        {/* Tabela Complexos Eólicos & Solares SIGA */}
        <div className="xl:col-span-5 bg-white rounded-xl border border-slate-200 p-5 shadow-sm flex flex-col">
          <div className="flex items-center justify-between mb-3 gap-2">
            <div>
              <h3 className="text-sm font-bold text-slate-900">Risco de Curtailment por Complexo (SIGA/ONS)</h3>
              <p className="text-xs text-slate-500">Classificação de corte REL, CNF ou ENE e receita em risco</p>
            </div>
            <div className="flex items-center gap-1">
              {(['TODAS', 'EOL', 'UFV'] as const).map((f) => (
                <button
                  key={f}
                  type="button"
                  onClick={() => setFonteFilter(f)}
                  className={`px-2.5 py-1 rounded text-[11px] font-semibold ${
                    fonteFilter === f
                      ? 'bg-slate-900 text-white'
                      : 'bg-slate-100 text-slate-600 hover:bg-slate-200'
                  }`}
                >
                  {f}
                </button>
              ))}
            </div>
          </div>

          <div className="overflow-y-auto max-h-72 space-y-2.5 pr-1">
            {filteredComplexes.map((comp) => {
              const reason = reasonLabel(comp.cod_razao_predominante);
              return (
                <div
                  key={comp.complexo_id}
                  className="p-3 rounded-lg border border-slate-200 bg-slate-50/70 hover:bg-slate-50 transition-colors"
                >
                  <div className="flex items-start justify-between gap-2">
                    <div className="flex items-center gap-1.5">
                      {comp.fonte === 'EOL' ? (
                        <Wind className="w-4 h-4 text-blue-600 shrink-0" />
                      ) : (
                        <Sun className="w-4 h-4 text-amber-500 shrink-0" />
                      )}
                      <div>
                        <p className="text-xs font-bold text-slate-900">{comp.nome}</p>
                        <p className="text-[11px] text-slate-500">
                          {comp.sigla_uf} ({comp.subsistema}) • Inst.: {comp.potencia_instalada_mw} MW / Lim.: {comp.limite_escoamento_mw} MW
                        </p>
                      </div>
                    </div>
                    <Badge variant={riskBadgeVariant(comp.nivel_risco_curtailment)}>
                      {comp.curtailment_previsto_pct}% corte
                    </Badge>
                  </div>

                  <div className="mt-2 flex flex-wrap items-center justify-between gap-2 text-[11px]">
                    <Badge variant={reason.variant}>{reason.text}</Badge>
                    <span className="text-slate-600 font-medium">
                      P50: <strong>{comp.geracao_media_p50_mw} MW</strong> • P90: <strong>{comp.geracao_pico_p90_mw} MW</strong> • Risco: <strong className="text-red-700">R$ {comp.receita_em_risco_rs_mil_dia}k/d</strong>
                    </span>
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      </div>

      {/* Seção 2: Hidrologia por Bacias ONS ENA + WeatherNext 3 */}
      <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm">
        <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2 mb-4">
          <div>
            <h3 className="text-sm font-bold text-slate-900">
              Hidrologia por Bacia Hidrográfica — ENA Atual (% MLT) vs Projeção D+7 (WeatherNext 3)
            </h3>
            <p className="text-xs text-slate-500">
              Chuva acumulada 72h/168h nas cabeceiras das UHEs e impacto estimado no GSF do MRE
            </p>
          </div>
          <Badge variant="info">{hydroBasins.length} Bacias Monitoradas</Badge>
        </div>

        <div className="grid grid-cols-1 xl:grid-cols-12 gap-6">
          <div className="xl:col-span-5 h-72">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={hydroBasins} margin={{ top: 10, right: 12, left: 0, bottom: 10 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis dataKey="bacia_id" tick={{ fontSize: 10, fill: '#64748b' }} />
                <YAxis tick={{ fontSize: 11, fill: '#64748b' }} unit="%" />
                <Tooltip contentStyle={{ fontSize: '12px', borderRadius: '8px' }} />
                <Legend wrapperStyle={{ fontSize: '12px' }} />
                <Bar dataKey="ena_atual_pct_mlt" name="ENA Atual (% MLT)" fill="#64748b" radius={[4, 4, 0, 0]} />
                <Bar dataKey="ena_projetada_d7_p50_pct_mlt" name="ENA D+7 P50 (%)" fill="#2563eb" radius={[4, 4, 0, 0]} />
                <Bar dataKey="ena_projetada_d7_p90_pct_mlt" name="ENA D+7 P90 (%)" fill="#059669" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>

          <div className="xl:col-span-7 overflow-x-auto">
            <table className="w-full text-left border-collapse text-xs">
              <thead>
                <tr className="border-b border-slate-200 text-slate-500 uppercase text-[11px]">
                  <th className="py-2 pr-3">Bacia</th>
                  <th className="py-2 px-2">Sub.</th>
                  <th className="py-2 px-2 text-right">ENA Atual</th>
                  <th className="py-2 px-2 text-right">Chuva 72h P90</th>
                  <th className="py-2 px-2 text-right">Chuva 7d P50/P90</th>
                  <th className="py-2 px-2 text-right">ENA D+7 P50</th>
                  <th className="py-2 px-2">Tendência</th>
                  <th className="py-2 pl-2 text-right">Δ GSF Est.</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {hydroBasins.map((b) => (
                  <tr key={b.bacia_id} className="hover:bg-slate-50">
                    <td className="py-2 pr-3 font-semibold text-slate-900">
                      {b.nom_bacia}
                      <span className="block text-[10px] font-normal text-slate-400">
                        {b.capacidade_uhe_mw.toLocaleString('pt-BR')} MW UHE
                      </span>
                    </td>
                    <td className="py-2 px-2 font-medium text-slate-600">{b.subsistema}</td>
                    <td className="py-2 px-2 text-right font-semibold">{b.ena_atual_pct_mlt}%</td>
                    <td className="py-2 px-2 text-right">{b.chuva_72h_p90_mm} mm</td>
                    <td className="py-2 px-2 text-right">
                      {b.chuva_168h_p50_mm} / <strong>{b.chuva_168h_p90_mm}</strong> mm
                    </td>
                    <td className="py-2 px-2 text-right font-bold text-blue-700">
                      {b.ena_projetada_d7_p50_pct_mlt}%
                    </td>
                    <td className="py-2 px-2">
                      <Badge
                        variant={
                          b.tendencia_hidrologica === 'Recuperação'
                            ? 'sucesso'
                            : b.tendencia_hidrologica === 'Depleção'
                              ? 'critico'
                              : 'neutro'
                        }
                      >
                        {b.tendencia_hidrologica}
                      </Badge>
                    </td>
                    <td
                      className={`py-2 pl-2 text-right font-bold ${
                        b.impacto_gsf_estimado >= 0 ? 'text-emerald-700' : 'text-red-700'
                      }`}
                    >
                      {b.impacto_gsf_estimado >= 0 ? '+' : ''}
                      {b.impacto_gsf_estimado.toFixed(3)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      </div>

      {/* Seção 3: Agente SATI — Stress-Test Climático & SAP TRM Maker-Checker */}
      <div className="bg-white rounded-xl border border-slate-200 p-6 shadow-sm">
        <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-3 border-b border-slate-100 pb-4 mb-5">
          <div>
            <div className="flex items-center gap-2">
              <ShieldAlert className="w-5 h-5 text-blue-700" />
              <h3 className="text-base font-bold text-slate-900">
                Agente SATI — Stress-Test Climático de Garantias Financeiras CCEE (P10 / P50 / P90)
              </h3>
            </div>
            <p className="text-xs text-slate-500 mt-1">
              Motor aritmético 100% Decimal determinístico cruzando exposição contratual com choques de vento/irradiação, calor extremo e PLD. Pré-edição em SAP TRM exige aprovação humana (Maker-Checker).
            </p>
          </div>
          {activeSatiRef && (
            <div className="text-xs bg-blue-50 border border-blue-200 rounded-lg px-3 py-2 text-blue-900">
              <span className="font-bold">Parâmetros {satiForm.subsystem} (WN3):</span>{' '}
              T.Max 5km P90 <strong>{activeSatiRef.temp_max_5km_p90_c}°C</strong> • Carga P90{' '}
              <strong>×{activeSatiRef.fator_carga_p90}</strong> • PLD P90{' '}
              <strong>×{activeSatiRef.fator_pld_p90}</strong>
            </div>
          )}
        </div>

        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
          {/* Formulário SATI */}
          <div className="lg:col-span-5 space-y-4">
            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="block text-[11px] font-semibold text-slate-600 mb-1">
                  Subsistema CCEE
                </label>
                <select
                  value={satiForm.subsystem}
                  onChange={(e) =>
                    setSatiForm((prev) => ({
                      ...prev,
                      subsystem: e.target.value as 'SE_CO' | 'S' | 'NE' | 'N',
                    }))
                  }
                  className="w-full rounded-lg border border-slate-300 px-3 py-2 text-xs font-medium bg-white"
                >
                  {SATI_SUBSYSTEMS.map((s) => (
                    <option key={s.id} value={s.id}>
                      {s.label} ({s.id})
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <label className="block text-[11px] font-semibold text-slate-600 mb-1">
                  Código Agente CCEE
                </label>
                <input
                  type="text"
                  value={satiForm.ccee_code}
                  onChange={(e) => setSatiForm((prev) => ({ ...prev, ccee_code: e.target.value }))}
                  className="w-full rounded-lg border border-slate-300 px-3 py-2 text-xs"
                />
              </div>
              <div>
                <label className="block text-[11px] font-semibold text-slate-600 mb-1">
                  Carga Base (MWm)
                </label>
                <input
                  type="number"
                  min={1}
                  step={10}
                  value={satiForm.base_consumption_mw}
                  onChange={(e) =>
                    setSatiForm((prev) => ({ ...prev, base_consumption_mw: Number(e.target.value) || 0 }))
                  }
                  className="w-full rounded-lg border border-slate-300 px-3 py-2 text-xs"
                />
              </div>
              <div>
                <label className="block text-[11px] font-semibold text-slate-600 mb-1">
                  Geração Renovável (MWm)
                </label>
                <input
                  type="number"
                  min={0}
                  step={10}
                  value={satiForm.renewable_generation_mw}
                  onChange={(e) =>
                    setSatiForm((prev) => ({
                      ...prev,
                      renewable_generation_mw: Number(e.target.value) || 0,
                    }))
                  }
                  className="w-full rounded-lg border border-slate-300 px-3 py-2 text-xs"
                />
              </div>
              <div>
                <label className="block text-[11px] font-semibold text-slate-600 mb-1">
                  Contratos Bilaterais (MWm)
                </label>
                <input
                  type="number"
                  min={0}
                  step={10}
                  value={satiForm.bilateral_contracts_mw}
                  onChange={(e) =>
                    setSatiForm((prev) => ({
                      ...prev,
                      bilateral_contracts_mw: Number(e.target.value) || 0,
                    }))
                  }
                  className="w-full rounded-lg border border-slate-300 px-3 py-2 text-xs"
                />
              </div>
              <div>
                <label className="block text-[11px] font-semibold text-slate-600 mb-1">
                  Garantia Depositada (R$)
                </label>
                <input
                  type="number"
                  min={0}
                  step={5000}
                  value={satiForm.existing_guarantees_brl}
                  onChange={(e) =>
                    setSatiForm((prev) => ({
                      ...prev,
                      existing_guarantees_brl: Number(e.target.value) || 0,
                    }))
                  }
                  className="w-full rounded-lg border border-slate-300 px-3 py-2 text-xs"
                />
              </div>
              <div>
                <label className="block text-[11px] font-semibold text-slate-600 mb-1">
                  Cenário p/ SAP Parked
                </label>
                <select
                  value={satiForm.parked_scenario}
                  onChange={(e) =>
                    setSatiForm((prev) => ({
                      ...prev,
                      parked_scenario: e.target.value as 'p10' | 'p50' | 'p90',
                    }))
                  }
                  className="w-full rounded-lg border border-slate-300 px-3 py-2 text-xs font-medium bg-white"
                >
                  <option value="p90">P90 — Estresse Severo (Calor + PLD)</option>
                  <option value="p10">P10 — Déficit Renovável</option>
                  <option value="p50">P50 — Cenário Base</option>
                </select>
              </div>
              <div>
                <label className="block text-[11px] font-semibold text-slate-600 mb-1">
                  Empresa SAP (BUKRS)
                </label>
                <input
                  type="text"
                  value={satiForm.company_code}
                  onChange={(e) => setSatiForm((prev) => ({ ...prev, company_code: e.target.value }))}
                  className="w-full rounded-lg border border-slate-300 px-3 py-2 text-xs"
                />
              </div>
            </div>

            <div className="flex flex-col sm:flex-row gap-2.5 pt-1">
              <button
                type="button"
                disabled={satiState.running}
                onClick={() => handleRunSati(false)}
                className="flex-1 inline-flex items-center justify-center gap-2 rounded-lg bg-blue-700 hover:bg-blue-800 text-white px-4 py-2.5 text-xs font-bold transition-colors disabled:opacity-60"
              >
                <Activity className="w-4 h-4" />
                {satiState.running ? 'Calculando SATI...' : 'Simular Stress-Test (P10/P50/P90)'}
              </button>
              <button
                type="button"
                disabled={satiState.running}
                onClick={() => handleRunSati(true)}
                className="flex-1 inline-flex items-center justify-center gap-2 rounded-lg border border-amber-500 bg-amber-50 hover:bg-amber-100 text-amber-900 px-4 py-2.5 text-xs font-bold transition-colors disabled:opacity-60"
              >
                <FileCheck2 className="w-4 h-4" />
                Pré-editar Parked Document no SAP TRM
              </button>
            </div>

            {satiState.error && (
              <div className="text-xs text-red-700 bg-red-50 border border-red-200 rounded-lg p-3">
                {satiState.error}
              </div>
            )}
          </div>

          {/* Resultado SATI */}
          <div className="lg:col-span-7">
            {!satiState.result ? (
              <div className="h-full min-h-[240px] rounded-xl border border-dashed border-slate-300 bg-slate-50/70 flex flex-col items-center justify-center p-6 text-center text-slate-500">
                <Landmark className="w-8 h-8 text-slate-400 mb-2" />
                <p className="text-sm font-semibold text-slate-700">
                  Simulador Prudencial SATI pronto para execução
                </p>
                <p className="text-xs max-w-md mt-1">
                  Execute a simulação para comparar os cenários climáticos P10, P50 e P90 ou gere um documento pré-editado (SAP Status: PARKED) para aprovação do Tesoureiro.
                </p>
              </div>
            ) : (
              <div className="space-y-4">
                <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
                  {renderScenarioCard(
                    'p10',
                    'Cenário P10',
                    'Baixa Geração Renovável',
                    satiState.result.scenarios.p10,
                    'amber',
                  )}
                  {renderScenarioCard(
                    'p50',
                    'Cenário P50',
                    'Base Sinóptica Esperada',
                    satiState.result.scenarios.p50,
                    'blue',
                  )}
                  {renderScenarioCard(
                    'p90',
                    'Cenário P90',
                    'Calor Extremo + Spike PLD',
                    satiState.result.scenarios.p90,
                    'red',
                  )}
                </div>

                <div className="rounded-xl border border-slate-200 bg-slate-50 p-4 space-y-2.5 text-xs">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex items-center gap-2">
                      <CheckCircle2 className="w-4 h-4 text-blue-700" />
                      <span className="font-bold text-slate-900">
                        Proposta {satiState.result.proposal_id} • Recomendação Prudencial:{' '}
                        {formatCurrencyBrl(satiState.result.recommended_prudential_guarantee_brl)}
                      </span>
                    </div>
                    <Badge
                      variant={satiState.result.sap_parked_document ? 'alerta' : 'neutro'}
                    >
                      {satiState.result.sap_parked_document
                        ? `SAP PARKED: ${satiState.result.sap_parked_document} (${satiState.result.maker_checker_status})`
                        : `Modo Simulação (${satiState.result.maker_checker_status})`}
                    </Badge>
                  </div>
                  <p className="text-slate-700 leading-relaxed">
                    {satiState.result.executive_summary}
                  </p>
                </div>
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
};

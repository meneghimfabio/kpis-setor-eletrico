import React, { useEffect, useMemo, useState } from 'react';
import {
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
  BookCheck,
  BrainCircuit,
  ChevronDown,
  ChevronUp,
  Cpu,
  Database,
  HelpCircle,
  Send,
  ShieldCheck,
  Sparkles,
} from 'lucide-react';
import { StatCard } from '../components/common/StatCard';
import { Badge } from '../components/common/Badge';
import { apiService } from '../services/api';
import type {
  BqmlOverviewResponse,
  CopilotAskResponse,
  OkfCatalogResponse,
  SubsystemId,
} from '../types';

interface ExecutiveCopilotProps {
  selectedSubsystem?: SubsystemId;
}

const PRESET_QUESTIONS: string[] = [
  'Qual a exposição no MCP e risco de PVd nas nossas concessões caso o cenário P90 de chuva se confirme no Sul?',
  'Qual o impacto de chuva e vento P90 no DEC e compensações previsto pelo modelo BigQuery ML XGBoost?',
  'Como evolui a carga líquida P50 e P90 no SE/CO com calor extremo e queda de geração solar MMGD?',
  'Quais métricas RMSE e R² comparam Linear Regression vs XGBoost e quais variáveis explicam melhor os modelos?',
];

const formatCell = (val: any): string => {
  if (val === null || val === undefined) return '—';
  if (typeof val === 'boolean') return val ? 'Sim' : 'Não';
  if (typeof val === 'number') {
    return val.toLocaleString('pt-BR', { maximumFractionDigits: 3 });
  }
  return String(val);
};

export const ExecutiveCopilot: React.FC<ExecutiveCopilotProps> = ({
  selectedSubsystem = 'SIN',
}) => {
  const [question, setQuestion] = useState<string>(PRESET_QUESTIONS[0]);
  const [scenario, setScenario] = useState<'P10' | 'P50' | 'P90'>('P90');
  const [domainFilter, setDomainFilter] = useState<'dec_clima' | 'carga_liquida'>('dec_clima');
  const [showTrace, setShowTrace] = useState<boolean>(false);

  const [labState, setLabState] = useState<{
    loaded: boolean;
    ml: BqmlOverviewResponse | null;
    okf: OkfCatalogResponse | null;
    error: string | null;
  }>({
    loaded: false,
    ml: null,
    okf: null,
    error: null,
  });

  const [askState, setAskState] = useState<{
    asking: boolean;
    response: CopilotAskResponse | null;
    error: string | null;
  }>({
    asking: false,
    response: null,
    error: null,
  });

  useEffect(() => {
    let cancelled = false;
    Promise.all([apiService.getBqmlOverview(), apiService.getOkfCatalog()])
      .then(([mlRes, okfRes]) => {
        if (!cancelled) {
          setLabState({ loaded: true, ml: mlRes, okf: okfRes, error: null });
        }
      })
      .catch(() => {
        if (!cancelled) {
          setLabState({
            loaded: true,
            ml: null,
            okf: null,
            error: 'Não foi possível carregar os metadados OKF e modelos BigQuery ML.',
          });
        }
      });
    return () => {
      cancelled = true;
    };
  }, []);

  const handleAsk = async (qOverride?: string) => {
    const queryText = (qOverride ?? question).trim();
    if (queryText.length < 2) return;
    if (qOverride) setQuestion(qOverride);
    setAskState((prev) => ({ asking: true, response: prev.response, error: null }));
    try {
      const res = await apiService.askCopilot({
        question: queryText,
        subsystem: selectedSubsystem,
        scenario,
        include_sql: true,
      });
      setAskState({ asking: false, response: res, error: null });
    } catch {
      setAskState((prev) => ({
        asking: false,
        response: prev.response,
        error: 'Falha ao consultar o Copiloto C-Level OKF.',
      }));
    }
  };

  const mlData = labState.ml;
  const okfData = labState.okf;

  const decChampion = useMemo(
    () =>
      mlData?.modelos_metricas.find(
        (m) => m.target_domain === 'dec_clima' && m.is_champion,
      ) ?? mlData?.modelos_metricas.find((m) => m.target_domain === 'dec_clima'),
    [mlData],
  );

  const loadChampion = useMemo(
    () =>
      mlData?.modelos_metricas.find(
        (m) => m.target_domain === 'carga_liquida' && m.is_champion,
      ) ?? mlData?.modelos_metricas.find((m) => m.target_domain === 'carga_liquida'),
    [mlData],
  );

  const featureImportanceFiltered = useMemo(
    () =>
      (mlData?.feature_importance ?? []).filter((f) => f.target_domain === domainFilter),
    [mlData, domainFilter],
  );

  const netLoadChartData = useMemo(() => {
    const targetSub = selectedSubsystem === 'SIN' ? 'SE_CO' : selectedSubsystem;
    return (mlData?.previsao_carga_liquida ?? [])
      .filter((p) => p.subsistema === targetSub)
      .slice(0, 16)
      .map((p) => ({
        ...p,
        lead_label: `+${p.lead_hours}h`,
      }));
  }, [mlData, selectedSubsystem]);

  const mlSource = mlData?._metadata?.source ?? 'bqml_fallback';

  return (
    <div className="space-y-6">
      {/* Banner Executivo */}
      <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm flex flex-col lg:flex-row lg:items-center lg:justify-between gap-4">
        <div>
          <div className="flex flex-wrap items-center gap-2">
            <Badge variant={mlSource === 'bigquery_gold' ? 'sucesso' : 'info'}>
              {mlSource === 'bigquery_gold'
                ? 'BigQuery ML Live (us-central1)'
                : `Model Lab (${mlSource})`}
            </Badge>
            <Badge variant="neutro">
              {okfData?.agent_spec.mutually_exclusive_mode ?? 'TABLES_ONLY'} • Label ca-bq-job
            </Badge>
          </div>
          <h2 className="text-lg font-bold text-slate-900 mt-2 flex items-center gap-2">
            <Sparkles className="w-5 h-5 text-blue-700" />
            Copiloto C-Level Grounded (OKF v0.2 + BigQuery ML)
          </h2>
          <p className="text-xs text-slate-500 mt-0.5">
            Perguntas executivas ad-hoc ancoradas em conceitos OKF, 12 Verified Queries validadas e modelos XGBoost / Regressão Linear nativos no BigQuery.
          </p>
        </div>

        <div className="flex items-center gap-2">
          <span className="text-xs font-medium text-slate-500">Cenário:</span>
          {(['P10', 'P50', 'P90'] as const).map((sc) => (
            <button
              key={sc}
              type="button"
              onClick={() => setScenario(sc)}
              className={`px-3 py-1.5 rounded-lg text-xs font-bold transition-colors ${
                scenario === sc
                  ? 'bg-slate-900 text-white'
                  : 'bg-slate-100 text-slate-700 hover:bg-slate-200'
              }`}
            >
              {sc}
            </button>
          ))}
        </div>
      </div>

      {/* KPIs do Model Lab & OKF */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
        <StatCard
          title="Campeão DEC Climático (BQML)"
          value={decChampion ? `R² ${decChampion.r2_score.toFixed(3)}` : '—'}
          subtitle={decChampion ? `${decChampion.model_type} • MAE ${decChampion.mean_absolute_error}h` : 'Carregando...'}
          icon={<BrainCircuit className="w-5 h-5" />}
          statusVariant="sucesso"
          statusText={decChampion?.model_name ?? 'bqml_dec_xgboost'}
        />
        <StatCard
          title="Campeão Carga Líquida (BQML)"
          value={loadChampion ? `R² ${loadChampion.r2_score.toFixed(3)}` : '—'}
          subtitle={loadChampion ? `${loadChampion.model_type} • MAE ${loadChampion.mean_absolute_error} MW` : 'Carregando...'}
          icon={<Cpu className="w-5 h-5" />}
          statusVariant="info"
          statusText={loadChampion?.model_name ?? 'bqml_carga_liquida_xgboost'}
        />
        <StatCard
          title="Conceitos OKF v0.2 Indexados"
          value={okfData?.okf_counts.total_concepts ?? 0}
          subtitle={`${okfData?.okf_counts.tables ?? 0} tabelas • ${okfData?.okf_counts.metrics ?? 0} métricas`}
          icon={<BookCheck className="w-5 h-5" />}
          statusVariant="sucesso"
          statusText={`${okfData?.agent_spec.governed_tables_count ?? 13} Gold sources`}
        />
        <StatCard
          title="Verified Queries Homologadas"
          value={okfData?.verified_queries.length ?? 12}
          subtitle="Pre-flight < 500 GB + Anti-Buganizer"
          icon={<ShieldCheck className="w-5 h-5" />}
          statusVariant="neutro"
          statusText="Zero SQL livre"
        />
      </div>

      {/* Seção 1: Console Conversacional Executiva */}
      <div className="bg-white rounded-xl border border-slate-200 p-6 shadow-sm space-y-4">
        <div className="flex flex-col gap-3">
          <label className="text-xs font-bold uppercase tracking-wider text-slate-600">
            Pergunta Executiva ad-hoc (Subsistema {selectedSubsystem} • Cenário {scenario})
          </label>
          <div className="flex flex-col sm:flex-row gap-2.5">
            <input
              type="text"
              value={question}
              onChange={(e) => setQuestion(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === 'Enter') handleAsk();
              }}
              placeholder="Ex.: Qual a exposição no MCP e risco de PVd nas nossas concessões caso o cenário P90 de chuva se confirme no Sul?"
              className="flex-1 rounded-lg border border-slate-300 px-3.5 py-2.5 text-sm text-slate-900 focus:outline-none focus:ring-2 focus:ring-blue-600"
            />
            <button
              type="button"
              disabled={askState.asking}
              onClick={() => handleAsk()}
              className="inline-flex items-center justify-center gap-2 rounded-lg bg-blue-700 hover:bg-blue-800 text-white px-5 py-2.5 text-xs font-bold transition-colors disabled:opacity-60"
            >
              <Send className="w-4 h-4" />
              {askState.asking ? 'Investigando OKF + BQML...' : 'Consultar Copiloto'}
            </button>
          </div>

          {/* Perguntas rápidas */}
          <div className="flex flex-wrap gap-2">
            {PRESET_QUESTIONS.map((pq) => (
              <button
                key={pq}
                type="button"
                onClick={() => handleAsk(pq)}
                className="text-left rounded-full border border-slate-200 bg-slate-50 hover:bg-blue-50 hover:border-blue-300 px-3 py-1 text-[11px] font-medium text-slate-700 transition-colors"
              >
                {pq}
              </button>
            ))}
          </div>
        </div>

        {askState.error && (
          <div className="rounded-lg border border-red-200 bg-red-50 p-3 text-xs text-red-700">
            {askState.error}
          </div>
        )}

        {/* Resposta C-Level em 4 Blocos */}
        {askState.response && (
          <div className="border-t border-slate-100 pt-5 space-y-5">
            {askState.response.disambiguation_needed ? (
              <div className="rounded-xl border border-amber-200 bg-amber-50 p-4 space-y-3">
                <div className="flex items-center gap-2 text-amber-900 font-bold text-sm">
                  <HelpCircle className="w-4 h-4" />
                  Desambiguação Proativa (FinOps Guardrail)
                </div>
                <p className="text-xs text-amber-800">{askState.response.disambiguation_prompt}</p>
                <div className="flex flex-wrap gap-2">
                  {askState.response.disambiguation_options.map((opt) => (
                    <button
                      key={opt}
                      type="button"
                      onClick={() => handleAsk(opt)}
                      className="rounded-lg border border-amber-300 bg-white hover:bg-amber-100 px-3 py-1.5 text-xs font-medium text-slate-800"
                    >
                      {opt}
                    </button>
                  ))}
                </div>
              </div>
            ) : (
              <>
                {/* Bloco 1: Bottom Line Executivo */}
                <div className="rounded-xl border border-blue-200 bg-blue-50/60 p-4">
                  <div className="flex flex-wrap items-center justify-between gap-2 mb-1.5">
                    <span className="text-xs font-bold uppercase tracking-wider text-blue-900">
                      1. Bottom Line Executivo ({askState.response.subsystem} • {askState.response.scenario})
                    </span>
                    <Badge variant={askState.response.governance_trace.data_source === 'bigquery_gold' ? 'sucesso' : 'info'}>
                      {askState.response.governance_trace.data_source} • {askState.response.governance_trace.latency_ms} ms
                    </Badge>
                  </div>
                  <p className="text-sm text-slate-800 leading-relaxed">
                    {askState.response.executive_summary}
                  </p>
                </div>

                {/* Bloco 2: Chart + Tabelas Estruturadas */}
                {askState.response.chart_spec && askState.response.chart_spec.data.length > 0 && (
                  <div className="rounded-xl border border-slate-200 p-4">
                    <h4 className="text-xs font-bold uppercase tracking-wider text-slate-700 mb-3">
                      2. Visual Comparativo — {askState.response.chart_spec.title}
                    </h4>
                    <div className="h-64">
                      <ResponsiveContainer width="100%" height="100%">
                        <BarChart data={askState.response.chart_spec.data}>
                          <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                          <XAxis dataKey={askState.response.chart_spec.xKey} tick={{ fontSize: 10, fill: '#64748b' }} />
                          <YAxis tick={{ fontSize: 11, fill: '#64748b' }} />
                          <Tooltip contentStyle={{ fontSize: '12px', borderRadius: '8px' }} />
                          <Legend wrapperStyle={{ fontSize: '12px' }} />
                          {askState.response.chart_spec.bars.map((b) => (
                            <Bar key={b.dataKey} dataKey={b.dataKey} name={b.name} fill={b.color} radius={[4, 4, 0, 0]} />
                          ))}
                        </BarChart>
                      </ResponsiveContainer>
                    </div>
                  </div>
                )}

                {askState.response.structured_tables.map((tbl) => {
                  const cols = tbl.rows.length > 0 ? Object.keys(tbl.rows[0]).slice(0, 8) : [];
                  if (cols.length === 0) return null;
                  return (
                    <div key={tbl.title} className="rounded-xl border border-slate-200 p-4 overflow-x-auto">
                      <h4 className="text-xs font-bold uppercase tracking-wider text-slate-700 mb-3">
                        {tbl.title}
                      </h4>
                      <table className="w-full text-left border-collapse text-xs">
                        <thead>
                          <tr className="border-b border-slate-200 text-slate-500 uppercase text-[10px]">
                            {cols.map((c) => (
                              <th key={c} className="py-2 pr-3 font-semibold">{c}</th>
                            ))}
                          </tr>
                        </thead>
                        <tbody className="divide-y divide-slate-100">
                          {tbl.rows.slice(0, 8).map((row, idx) => (
                            <tr key={idx} className="hover:bg-slate-50">
                              {cols.map((c) => (
                                <td key={c} className="py-2 pr-3 text-slate-800 whitespace-nowrap">
                                  {formatCell(row[c])}
                                </td>
                              ))}
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  );
                })}

                {/* Bloco 3 & 4: Principais Drivers + Próximas Perguntas */}
                <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
                  <div className="rounded-xl border border-slate-200 bg-slate-50/70 p-4">
                    <h4 className="text-xs font-bold uppercase tracking-wider text-slate-700 mb-2">
                      3. Principais Drivers (OKF / BQML / SATI)
                    </h4>
                    <ul className="space-y-1.5 text-xs text-slate-700 list-disc pl-4">
                      {askState.response.key_drivers.map((drv, idx) => (
                        <li key={idx}>{drv}</li>
                      ))}
                    </ul>
                  </div>

                  <div className="rounded-xl border border-slate-200 bg-slate-50/70 p-4">
                    <h4 className="text-xs font-bold uppercase tracking-wider text-slate-700 mb-2">
                      4. Aprofundamentos Recomendados
                    </h4>
                    <div className="space-y-2">
                      {askState.response.follow_up_questions.map((fq) => (
                        <button
                          key={fq}
                          type="button"
                          onClick={() => handleAsk(fq)}
                          className="w-full text-left rounded-lg border border-slate-200 bg-white hover:border-blue-400 hover:bg-blue-50 px-3 py-2 text-xs font-medium text-slate-700 transition-colors"
                        >
                          → {fq}
                        </button>
                      ))}
                    </div>
                  </div>
                </div>

                {/* Trilha de Governança OKF & SQL Auditado */}
                <div className="rounded-xl border border-slate-200">
                  <button
                    type="button"
                    onClick={() => setShowTrace((v) => !v)}
                    className="w-full flex items-center justify-between px-4 py-3 text-xs font-bold text-slate-700 hover:bg-slate-50"
                  >
                    <span className="flex items-center gap-2">
                      <Database className="w-4 h-4 text-blue-700" />
                      Trilha de Governança OKF &amp; Verified Queries Executadas ({askState.response.governance_trace.verified_queries_executed.length})
                    </span>
                    {showTrace ? <ChevronUp className="w-4 h-4" /> : <ChevronDown className="w-4 h-4" />}
                  </button>
                  {showTrace && (
                    <div className="border-t border-slate-200 p-4 bg-slate-50 space-y-3 text-xs">
                      <div className="flex flex-wrap gap-1.5">
                        {askState.response.governance_trace.okf_concepts_used.map((c) => (
                          <Badge key={c} variant="info">{c}</Badge>
                        ))}
                        {askState.response.governance_trace.bqml_models_used.map((m) => (
                          <Badge key={m} variant="sucesso">{m}</Badge>
                        ))}
                      </div>
                      {askState.response.governance_trace.sql_executed.map((sql, idx) => (
                        <pre
                          key={idx}
                          className="overflow-x-auto rounded-lg bg-slate-900 text-slate-100 p-3 text-[11px] leading-relaxed"
                        >
                          {sql}
                        </pre>
                      ))}
                    </div>
                  )}
                </div>
              </>
            )}
          </div>
        )}
      </div>

      {/* Seção 2: BigQuery ML Model Lab */}
      {labState.error && (
        <div className="rounded-xl border border-red-200 bg-red-50 p-4 text-xs text-red-700">
          {labState.error}
        </div>
      )}

      {mlData && (
        <div className="space-y-6">
          <div className="grid grid-cols-1 xl:grid-cols-12 gap-6">
            {/* Tabela Linear vs XGBoost */}
            <div className="xl:col-span-6 bg-white rounded-xl border border-slate-200 p-5 shadow-sm">
              <div className="flex items-center justify-between mb-3">
                <div>
                  <h3 className="text-sm font-bold text-slate-900">
                    Comparativo Out-of-Time: Linear Regression vs XGBoost (BigQuery ML)
                  </h3>
                  <p className="text-xs text-slate-500">
                    Validação cronológica (`DATA_SPLIT_METHOD=&apos;CUSTOM&apos;`) sem vazamento temporal
                  </p>
                </div>
                <Badge variant="info">ML.EVALUATE</Badge>
              </div>
              <div className="overflow-x-auto">
                <table className="w-full text-left border-collapse text-xs">
                  <thead>
                    <tr className="border-b border-slate-200 text-slate-500 uppercase text-[10px]">
                      <th className="py-2 pr-2">Modelo</th>
                      <th className="py-2 px-2">Domínio</th>
                      <th className="py-2 px-2 text-right">MAE</th>
                      <th className="py-2 px-2 text-right">RMSE</th>
                      <th className="py-2 px-2 text-right">R²</th>
                      <th className="py-2 pl-2">Status</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {mlData.modelos_metricas.map((m) => (
                      <tr key={m.model_name} className="hover:bg-slate-50">
                        <td className="py-2 pr-2 font-semibold text-slate-900">
                          {m.model_name}
                          <span className="block text-[10px] font-normal text-slate-400">
                            {m.model_type}
                          </span>
                        </td>
                        <td className="py-2 px-2 text-slate-600">{m.target_domain}</td>
                        <td className="py-2 px-2 text-right">{m.mean_absolute_error}</td>
                        <td className="py-2 px-2 text-right font-semibold">{m.root_mean_squared_error}</td>
                        <td className="py-2 px-2 text-right font-bold text-blue-700">{m.r2_score}</td>
                        <td className="py-2 pl-2">
                          <Badge variant={m.is_champion ? 'sucesso' : 'neutro'}>
                            {m.is_champion ? 'Campeão' : 'Baseline'}
                          </Badge>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>

            {/* Feature Importance (ML.GLOBAL_EXPLAIN) */}
            <div className="xl:col-span-6 bg-white rounded-xl border border-slate-200 p-5 shadow-sm">
              <div className="flex items-center justify-between mb-3 gap-2">
                <div>
                  <h3 className="text-sm font-bold text-slate-900">
                    Explainable AI — Importância Global das Features (`ML.GLOBAL_EXPLAIN`)
                  </h3>
                  <p className="text-xs text-slate-500">Peso médio das variáveis climáticas e operacionais</p>
                </div>
                <div className="flex gap-1">
                  <button
                    type="button"
                    onClick={() => setDomainFilter('dec_clima')}
                    className={`px-2.5 py-1 rounded text-[11px] font-semibold ${
                      domainFilter === 'dec_clima'
                        ? 'bg-slate-900 text-white'
                        : 'bg-slate-100 text-slate-600'
                    }`}
                  >
                    DEC Clima
                  </button>
                  <button
                    type="button"
                    onClick={() => setDomainFilter('carga_liquida')}
                    className={`px-2.5 py-1 rounded text-[11px] font-semibold ${
                      domainFilter === 'carga_liquida'
                        ? 'bg-slate-900 text-white'
                        : 'bg-slate-100 text-slate-600'
                    }`}
                  >
                    Carga Líquida
                  </button>
                </div>
              </div>
              <div className="h-56">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart
                    layout="vertical"
                    data={featureImportanceFiltered}
                    margin={{ top: 5, right: 16, left: 20, bottom: 5 }}
                  >
                    <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                    <XAxis type="number" tick={{ fontSize: 11, fill: '#64748b' }} />
                    <YAxis type="category" dataKey="feature" width={145} tick={{ fontSize: 10, fill: '#334155' }} />
                    <Tooltip contentStyle={{ fontSize: '12px', borderRadius: '8px' }} />
                    <Bar dataKey="attribution" name="Atribuição Média" fill="#2563eb" radius={[0, 4, 4, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>
          </div>

          {/* Gráficos de Previsão P50 vs P90 */}
          <div className="grid grid-cols-1 xl:grid-cols-12 gap-6">
            <div className="xl:col-span-6 bg-white rounded-xl border border-slate-200 p-5 shadow-sm">
              <div className="flex items-center justify-between mb-3">
                <div>
                  <h3 className="text-sm font-bold text-slate-900">
                    Inferência BQML — DEC Mensal Previsto (P50 vs P90)
                  </h3>
                  <p className="text-xs text-slate-500">
                    Agravamento não-linear sob rajadas e chuva P90 do WeatherNext 3
                  </p>
                </div>
                <Badge variant="alerta">XGBoost DEC</Badge>
              </div>
              <div className="h-64">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={mlData.previsao_dec_clima.slice(0, 8)}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                    <XAxis dataKey="distribuidora" tick={{ fontSize: 10, fill: '#64748b' }} />
                    <YAxis tick={{ fontSize: 11, fill: '#64748b' }} unit="h" />
                    <Tooltip contentStyle={{ fontSize: '12px', borderRadius: '8px' }} />
                    <Legend wrapperStyle={{ fontSize: '12px' }} />
                    <Bar dataKey="dec_previsto_p50_horas" name="DEC P50 (h)" fill="#0f766e" radius={[4, 4, 0, 0]} />
                    <Bar dataKey="dec_previsto_p90_horas" name="DEC P90 (h)" fill="#dc2626" radius={[4, 4, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>

            <div className="xl:col-span-6 bg-white rounded-xl border border-slate-200 p-5 shadow-sm">
              <div className="flex items-center justify-between mb-3">
                <div>
                  <h3 className="text-sm font-bold text-slate-900">
                    Inferência BQML — Carga Líquida P50 vs P90 ({selectedSubsystem === 'SIN' ? 'SE_CO' : selectedSubsystem})
                  </h3>
                  <p className="text-xs text-slate-500">
                    Simultaneidade de onda de calor 5km + redução de geração solar MMGD
                  </p>
                </div>
                <Badge variant="info">XGBoost Carga</Badge>
              </div>
              <div className="h-64">
                <ResponsiveContainer width="100%" height="100%">
                  <ComposedChart data={netLoadChartData}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                    <XAxis dataKey="lead_label" tick={{ fontSize: 10, fill: '#64748b' }} />
                    <YAxis tick={{ fontSize: 11, fill: '#64748b' }} unit=" MW" />
                    <Tooltip contentStyle={{ fontSize: '12px', borderRadius: '8px' }} />
                    <Legend wrapperStyle={{ fontSize: '12px' }} />
                    <Line type="monotone" dataKey="carga_liquida_p50_mw" name="Carga Líquida P50 (MW)" stroke="#0f766e" strokeWidth={2.5} dot={false} />
                    <Line type="monotone" dataKey="carga_liquida_p90_mw" name="Carga Líquida P90 (MW)" stroke="#dc2626" strokeWidth={2.5} dot={false} />
                  </ComposedChart>
                </ResponsiveContainer>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};

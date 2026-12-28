import React, { useEffect, useState } from 'react';
import {
  CloudLightning,
  Wind,
  CloudRain,
  ThermometerSun,
  ShieldAlert,
  SunMedium
} from 'lucide-react';
import {
  ResponsiveContainer,
  ComposedChart,
  Area,
  Line,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  CartesianGrid,
  Legend
} from 'recharts';
import { apiService } from '../services/api';
import { StatCard } from '../components/common/StatCard';
import { Badge } from '../components/common/Badge';
import type { SubsystemId, WeatherRadarOverview } from '../types';

interface WeatherRadarProps {
  selectedSubsystem: SubsystemId;
}

export const WeatherRadar: React.FC<WeatherRadarProps> = ({ selectedSubsystem }) => {
  const [horizonHours, setHorizonHours] = useState<number>(72);
  const [state, setState] = useState<{
    data: WeatherRadarOverview | null;
    errorMsg: string | null;
    loadedKey: string | null;
  }>({ data: null, errorMsg: null, loadedKey: null });

  const requestKey = `${selectedSubsystem}:${horizonHours}`;
  const loading = state.loadedKey !== requestKey;
  const { data, errorMsg } = state;

  useEffect(() => {
    let cancelled = false;
    apiService
      .getWeatherRadarOverview(selectedSubsystem, horizonHours)
      .then((res) => {
        if (!cancelled) {
          setState({ data: res, errorMsg: null, loadedKey: requestKey });
        }
      })
      .catch(() => {
        if (!cancelled) {
          setState({
            data: null,
            errorMsg: 'Não foi possível carregar os dados do Radar WeatherNext 3.',
            loadedKey: requestKey,
          });
        }
      });
    return () => {
      cancelled = true;
    };
  }, [selectedSubsystem, horizonHours, requestKey]);

  if (loading) {
    return (
      <div className="p-8 flex items-center justify-center min-h-[400px]">
        <div className="text-sm font-semibold text-slate-500 animate-pulse">
          Carregando Radar Climático WeatherNext 3 ({selectedSubsystem} • {horizonHours}h)...
        </div>
      </div>
    );
  }

  if (errorMsg || !data) {
    return (
      <div className="bg-rose-50 border border-rose-200 text-rose-800 rounded-xl p-6 text-sm font-semibold">
        {errorMsg || 'Dados climáticos indisponíveis.'}
      </div>
    );
  }

  const { kpis_resumo, subsystems_summary, distribution_risk, mmgd_forecast, init_time, _metadata } = data;
  const subsystemBarData = Object.values(subsystems_summary || {});
  const sourceLabel = _metadata?.source === 'weathernext3_bigquery_gold' ? 'BigQuery Gold (Live)' : 'WeatherNext 3 Curated Fallback';

  return (
    <div className="space-y-6">
      {/* Hero Banner */}
      <div className="bg-gradient-to-r from-indigo-950 via-blue-900 to-slate-900 text-white rounded-2xl p-6 shadow-md border border-indigo-800/60">
        <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-4">
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <span className="px-2.5 py-0.5 rounded-full text-xs font-bold bg-indigo-500/30 text-indigo-200 border border-indigo-400/30 flex items-center gap-1.5">
                <CloudLightning className="w-3.5 h-3.5" />
                Google DeepMind WeatherNext 3
              </span>
              <span className="px-2.5 py-0.5 rounded-full text-xs font-semibold bg-white/10 text-blue-100 border border-white/15">
                0.1° (~11km) + 0.05° (~5km) • 64 Membros (P10/P50/P90)
              </span>
              <span className="px-2.5 py-0.5 rounded-full text-xs font-semibold bg-emerald-500/20 text-emerald-200 border border-emerald-400/30">
                {sourceLabel}
              </span>
            </div>
            <h2 className="text-xl font-bold mt-2 tracking-tight">
              Radar Climático Preditivo & Storm Readiness ({selectedSubsystem === 'SIN' ? 'Nacional - SIN' : selectedSubsystem})
            </h2>
            <p className="text-xs text-blue-200/80 mt-1 max-w-3xl">
              Cruzamento probabilístico entre previsões horárias WeatherNext 3 e ativos regulatórios ANEEL (PRODIST DEC/FEC e MMGD Solar).
              Última inicialização: <code className="font-mono text-white">{init_time || 'UTC'}</code>.
            </p>
          </div>

          <div className="flex items-center space-x-1 bg-white/10 p-1.5 rounded-xl border border-white/15 shrink-0">
            {[
              { label: '24h', value: 24 },
              { label: '72h (D+3)', value: 72 },
              { label: '7 Dias (168h)', value: 168 },
            ].map((opt) => (
              <button
                key={opt.value}
                type="button"
                onClick={() => setHorizonHours(opt.value)}
                className={`px-3 py-1.5 rounded-lg text-xs font-bold transition-colors ${
                  horizonHours === opt.value
                    ? 'bg-white text-indigo-950 shadow-sm'
                    : 'text-blue-100 hover:bg-white/10'
                }`}
              >
                {opt.label}
              </button>
            ))}
          </div>
        </div>
      </div>

      {/* KPI Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <StatCard
          title="Maior Rajada 10m (P90)"
          value={kpis_resumo.maior_rajada_10m_p90_kmh}
          unit="km/h"
          statusText={kpis_resumo.maior_rajada_10m_p90_kmh >= 65 ? 'Risco Crítico Rede' : 'Atenção Operacional'}
          statusVariant={kpis_resumo.maior_rajada_10m_p90_kmh >= 65 ? 'critico' : 'alerta'}
          subtitle="Grade 0.1° (~11 km)"
          icon={<Wind className="w-4 h-4 text-blue-600" />}
        />
        <StatCard
          title="Chuva Acum. 72h (P90)"
          value={kpis_resumo.maior_chuva_72h_p90_mm}
          unit="mm"
          statusText={kpis_resumo.maior_chuva_72h_p90_mm >= 80 ? 'Frente Severa' : 'Monitorado'}
          statusVariant={kpis_resumo.maior_chuva_72h_p90_mm >= 80 ? 'critico' : 'info'}
          subtitle="Acumulado Convectivo"
          icon={<CloudRain className="w-4 h-4 text-indigo-600" />}
        />
        <StatCard
          title="Pico Térmico 5km (P90)"
          value={`${kpis_resumo.pico_termico_5km_p90_c}°C`}
          statusText={kpis_resumo.pico_termico_5km_p90_c >= 35 ? 'Estresse de Carga' : 'Normal'}
          statusVariant={kpis_resumo.pico_termico_5km_p90_c >= 35 ? 'alerta' : 'sucesso'}
          subtitle="Estações 0.05° (~5 km)"
          icon={<ThermometerSun className="w-4 h-4 text-amber-600" />}
        />
        <StatCard
          title="Distribuidoras em Alerta DEC"
          value={`${kpis_resumo.distribuidoras_em_risco}/${kpis_resumo.total_distribuidoras_monitoradas}`}
          statusText={kpis_resumo.distribuidoras_em_risco > 0 ? 'Pré-Despacho Sugerido' : 'Sob Controle'}
          statusVariant={kpis_resumo.distribuidoras_em_risco > 0 ? 'critico' : 'sucesso'}
          subtitle="Pressão PRODIST / Comp. Q"
          icon={<ShieldAlert className="w-4 h-4 text-rose-600" />}
        />
      </div>

      {/* Charts */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        <div className="lg:col-span-7 bg-white rounded-xl border border-slate-200/80 p-5 shadow-sm">
          <div className="flex items-center justify-between mb-4 border-b border-slate-100 pb-3">
            <div className="flex items-center space-x-2">
              <SunMedium className="w-4 h-4 text-amber-500" />
              <div>
                <h3 className="text-sm font-bold text-slate-900 uppercase tracking-wider">
                  Projeção MMGD Solar (P10 / P50 / P90) vs Calor 5km
                </h3>
                <p className="text-xs text-slate-500">
                  Substitui fator fixo de 19% por irradiância física horária e identifica rampas vespertinas
                </p>
              </div>
            </div>
          </div>
          <div className="h-72">
            <ResponsiveContainer width="100%" height="100%">
              <ComposedChart data={mmgd_forecast} margin={{ top: 10, right: 10, left: 0, bottom: 0 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                <XAxis dataKey="forecast_label" tick={{ fontSize: 10, fill: '#64748B' }} minTickGap={18} />
                <YAxis yAxisId="left" tick={{ fontSize: 10, fill: '#64748B' }} unit=" MW" />
                <YAxis yAxisId="right" orientation="right" tick={{ fontSize: 10, fill: '#DC2626' }} unit="°C" domain={[15, 45]} />
                <Tooltip />
                <Legend wrapperStyle={{ fontSize: 11 }} />
                <Area
                  yAxisId="left"
                  type="monotone"
                  dataKey="mmgd_geracao_p90_mw"
                  name="MMGD P90 (MW)"
                  fill="#FDE68A"
                  stroke="#F59E0B"
                  fillOpacity={0.45}
                />
                <Area
                  yAxisId="left"
                  type="monotone"
                  dataKey="mmgd_geracao_p10_mw"
                  name="MMGD P10 (MW)"
                  fill="#FFFFFF"
                  stroke="#D97706"
                  strokeDasharray="3 3"
                  fillOpacity={0.75}
                />
                <Line
                  yAxisId="left"
                  type="monotone"
                  dataKey="mmgd_geracao_p50_mw"
                  name="MMGD Mediana P50 (MW)"
                  stroke="#2563EB"
                  strokeWidth={2.2}
                  dot={false}
                />
                <Line
                  yAxisId="right"
                  type="monotone"
                  dataKey="temp_max_5km_p90_c"
                  name="Temp Máx 5km P90 (°C)"
                  stroke="#DC2626"
                  strokeWidth={1.8}
                  dot={false}
                />
              </ComposedChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="lg:col-span-5 bg-white rounded-xl border border-slate-200/80 p-5 shadow-sm">
          <div className="flex items-center space-x-2 mb-4 border-b border-slate-100 pb-3">
            <Wind className="w-4 h-4 text-blue-600" />
            <div>
              <h3 className="text-sm font-bold text-slate-900 uppercase tracking-wider">
                Vento 100m (Eólico) & Chuva 72h por Subsistema
              </h3>
              <p className="text-xs text-slate-500">
                Exposição P90 para corredores eólicos e bacias regionais
              </p>
            </div>
          </div>
          <div className="h-72">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={subsystemBarData} margin={{ top: 10, right: 10, left: 0, bottom: 0 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                <XAxis dataKey="subsistema" tick={{ fontSize: 11, fill: '#334155', fontWeight: 600 }} />
                <YAxis tick={{ fontSize: 10, fill: '#64748B' }} />
                <Tooltip />
                <Legend wrapperStyle={{ fontSize: 11 }} />
                <Bar dataKey="vento_100m_p90_kmh" name="Vento 100m P90 (km/h)" fill="#2563EB" radius={[4, 4, 0, 0]} />
                <Bar dataKey="chuva_72h_p90_mm" name="Chuva 72h P90 (mm)" fill="#0EA5E9" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      {/* Storm Readiness Table */}
      <div className="bg-white rounded-xl border border-slate-200/80 p-5 shadow-sm">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 mb-4 border-b border-slate-100 pb-3">
          <div>
            <h3 className="text-sm font-bold text-slate-900 uppercase tracking-wider">
              Matriz Storm Readiness: Risco Climático × PRODIST (DEC & Componente Q)
            </h3>
            <p className="text-xs text-slate-500">
              Priorização de equipes de campo e contingência de call center antes da janela de tempestade
            </p>
          </div>
          <span className="text-xs text-slate-500 font-medium">
            {distribution_risk.length} concessionárias monitoradas
          </span>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead>
              <tr className="border-b border-slate-200 text-slate-500 uppercase font-bold text-[10px]">
                <th className="py-2.5 px-2">Concessionária</th>
                <th className="py-2.5 px-2">UF / Sub</th>
                <th className="py-2.5 px-2 text-right">DEC Atual / Meta</th>
                <th className="py-2.5 px-2 text-right">Vento 10m P90</th>
                <th className="py-2.5 px-2 text-right">Chuva 72h P90</th>
                <th className="py-2.5 px-2 text-right">Índice Risco</th>
                <th className="py-2.5 px-2 text-right">Exposição DEC</th>
                <th className="py-2.5 px-2 text-right">Pressão Comp. Q</th>
                <th className="py-2.5 px-2 text-right">Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {distribution_risk.map((row) => (
                <tr key={row.distribuidora} className="hover:bg-slate-50 transition-colors">
                  <td className="py-2.5 px-2 font-semibold text-slate-900">
                    <div>{row.nome_concessionaria}</div>
                    <div className="text-[10px] font-normal text-slate-500">
                      {row.conjuntos_em_pressao} conjuntos em pressão
                    </div>
                  </td>
                  <td className="py-2.5 px-2 text-slate-700 font-mono">
                    {row.sigla_uf} • {row.subsistema}
                  </td>
                  <td className="py-2.5 px-2 text-right font-mono">
                    <span className={row.dec_apurado_horas > row.dec_limite_aneel_horas ? 'text-rose-700 font-bold' : 'text-slate-800'}>
                      {row.dec_apurado_horas.toFixed(2)}h
                    </span>
                    <span className="text-slate-400"> / {row.dec_limite_aneel_horas.toFixed(2)}h</span>
                  </td>
                  <td className="py-2.5 px-2 text-right font-mono font-semibold text-slate-800">
                    {row.vento_10m_pico_p90_kmh.toFixed(1)} km/h
                  </td>
                  <td className="py-2.5 px-2 text-right font-mono text-slate-700">
                    {row.chuva_acum_72h_p90_mm.toFixed(1)} mm
                  </td>
                  <td className="py-2.5 px-2 text-right font-bold text-slate-900">
                    {row.indice_risco_climatico.toFixed(1)} / 100
                  </td>
                  <td className="py-2.5 px-2 text-right font-mono text-rose-700 font-semibold">
                    +{row.exposicao_dec_adicional_horas.toFixed(2)}h
                  </td>
                  <td className="py-2.5 px-2 text-right font-mono text-amber-700 font-semibold">
                    +{row.impacto_componente_q_estimado_pct.toFixed(3)}%
                  </td>
                  <td className="py-2.5 px-2 text-right">
                    <Badge
                      variant={
                        row.nivel_alerta === 'critico'
                          ? 'critico'
                          : row.nivel_alerta === 'alerta'
                          ? 'alerta'
                          : 'sucesso'
                      }
                    >
                      {row.nivel_alerta.toUpperCase()}
                    </Badge>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
};

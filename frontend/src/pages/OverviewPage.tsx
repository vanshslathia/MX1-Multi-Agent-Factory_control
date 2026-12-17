import { useRun } from '../services/watch';
import React, { useEffect, useState } from 'react';
import {
  ResponsiveContainer,
  AreaChart,
  Area,
  XAxis,
  YAxis,
  Tooltip,
  CartesianGrid,
  BarChart,
  Bar,
} from 'recharts';
import { AlertTriangle, CheckCircle2, Clock, Cpu, DollarSign, PackageCheck, ShieldAlert } from 'lucide-react';
import { api } from '../services/api';

export const OverviewPage: React.FC<{ onRefreshGlobal: () => void }> = () => {
  const [data, setData] = useState<any>(null);
  const [error, setError] = useState<string | null>(null);

  const run = useRun();
  useEffect(() => {
    api.getOverview().then(setData).catch((e) => setError(e.message));
  }, [run]);

  if (error) return <div className="text-rose-400 text-sm">{error}</div>;
  if (!data) return <div className="text-slate-400 text-sm">Loading factory overview...</div>;

  const k = data.kpis;
  const costData = [
    { name: 'Procurement', value: k.cost_breakdown.material_procurement_cost },
    { name: 'Downtime', value: k.cost_breakdown.breakdown_downtime_cost },
    { name: 'Maint.', value: k.cost_breakdown.maintenance_cost },
    { name: 'Late Pen.', value: k.cost_breakdown.late_delivery_penalty },
    { name: 'Scrap/Rwk', value: k.cost_breakdown.scrap_and_rework_cost },
    { name: 'QA Insp.', value: k.cost_breakdown.quality_inspection_cost },
    { name: 'Holding', value: k.cost_breakdown.inventory_holding_cost },
  ];

  const kpiCards = [
    { label: 'Total Production', value: `${k.total_production_units} units`, sub: `${k.completed_orders}/${k.total_orders} orders done`, icon: <PackageCheck className="w-4 h-4 text-emerald-400" /> },
    { label: 'OTIF Delivery', value: `${k.otif_pct}%`, sub: `${k.on_time_in_full_orders} On-Time In-Full`, icon: <CheckCircle2 className="w-4 h-4 text-cyan-400" /> },
    { label: 'Total Operational Cost', value: `$${k.total_operational_cost.toLocaleString()}`, sub: `${k.hard_constraint_violations} constraint violations`, icon: <DollarSign className="w-4 h-4 text-amber-400" /> },
    { label: 'Machine Utilisation', value: `${k.machine_utilisation_pct}%`, sub: `${k.total_downtime_hr}h total downtime`, icon: <Cpu className="w-4 h-4 text-sky-400" /> },
    { label: 'Active Orders', value: `${data.active_orders}`, sub: `${k.delayed_orders} delayed`, icon: <Clock className="w-4 h-4 text-blue-400" /> },
    { label: 'Quality & Material Alerts', value: `${data.quality_alerts} QA / ${data.material_shortage_alerts} Mat`, sub: `Defect rate ${k.defect_rate_pct}%`, icon: <ShieldAlert className="w-4 h-4 text-rose-400" /> },
  ];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-slate-100">Executive Control Tower Overview</h1>
          <p className="text-sm text-slate-400">
            Run <span className="font-mono text-cyan-400">{data.run_id}</span> · Seed {data.seed} · Mode:{' '}
            <span className="text-slate-200 font-medium">{data.mode === 'ollama_local' ? 'Ollama · Qwen3 4B' : data.reasoning_source}</span>
          </p>
        </div>
        {data.mode === 'ai_multi_agent' && !data.claude_status?.claude_available && (
          <div className="px-3 py-1.5 rounded-lg bg-amber-500/10 border border-amber-500/30 text-amber-300 text-xs flex items-center gap-2">
            <AlertTriangle className="w-4 h-4 shrink-0" />
            <span>Claude API key not set — running labeled Local Multi-Agent Policy Fallback</span>
          </div>
        )}
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
        {kpiCards.map((c) => (
          <div key={c.label} className="bg-slate-900 border border-slate-800 rounded-xl p-4">
            <div className="flex items-center justify-between text-xs text-slate-400 mb-1">
              <span>{c.label}</span>
              {c.icon}
            </div>
            <div className="text-2xl font-bold text-slate-100">{c.value}</div>
            <div className="text-xs text-slate-400 mt-1">{c.sub}</div>
          </div>
        ))}
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="bg-slate-900 border border-slate-800 rounded-xl p-5">
          <h2 className="text-sm font-semibold text-slate-200 mb-4">Plant Health & Running OTIF (%) Over Sim Time</h2>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={data.telemetry_history || []}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                <XAxis dataKey="time_hr" stroke="#94a3b8" fontSize={11} />
                <YAxis stroke="#94a3b8" fontSize={11} domain={[0, 100]} />
                <Tooltip contentStyle={{ backgroundColor: '#0f172a', borderColor: '#334155', fontSize: 12 }} />
                <Area type="monotone" dataKey="avg_health" name="Avg Machine Health %" stroke="#22d3ee" fill="#22d3ee" fillOpacity={0.15} />
                <Area type="monotone" dataKey="running_otif_pct" name="Running OTIF %" stroke="#34d399" fill="#34d399" fillOpacity={0.12} />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="bg-slate-900 border border-slate-800 rounded-xl p-5">
          <h2 className="text-sm font-semibold text-slate-200 mb-4">Operational Cost Breakdown (USD)</h2>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={costData}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                <XAxis dataKey="name" stroke="#94a3b8" fontSize={11} />
                <YAxis stroke="#94a3b8" fontSize={11} />
                <Tooltip contentStyle={{ backgroundColor: '#0f172a', borderColor: '#334155', fontSize: 12 }} />
                <Bar dataKey="value" name="Cost ($)" fill="#38bdf8" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      <div className="bg-slate-900 border border-slate-800 rounded-xl p-5">
        <h2 className="text-sm font-semibold text-slate-200 mb-3">Latest Digital Twin Simulator Events</h2>
        <div className="space-y-2 max-h-64 overflow-y-auto">
          {(data.recent_events || []).map((ev: any, idx: number) => (
            <div key={idx} className="flex items-start justify-between gap-3 text-xs p-2.5 rounded-lg bg-slate-950/70 border border-slate-800/80">
              <div className="flex items-center gap-2.5">
                <span className="font-mono text-cyan-400 shrink-0">{ev.timestamp_hr}h</span>
                <span className="px-2 py-0.5 rounded bg-slate-800 text-slate-300 font-mono text-[11px]">{ev.event_type}</span>
                <span className="text-slate-200">{ev.message}</span>
              </div>
              <span className={`uppercase font-semibold text-[10px] ${ev.severity === 'critical' ? 'text-rose-400' : ev.severity === 'warning' ? 'text-amber-400' : 'text-slate-400'}`}>
                {ev.severity}
              </span>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
};

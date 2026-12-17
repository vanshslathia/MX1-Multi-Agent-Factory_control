import { ValidationSummary } from '../components/ValidationSummary';
import React, { useEffect, useState } from 'react';
import {
  ResponsiveContainer,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  Legend,
  LineChart,
  Line,
} from 'recharts';
import { api, Benchmark, benchmarkLabel } from '../services/api';

export const ComparisonPage: React.FC<{ onReplay: (id: string) => void }> = ({onReplay}) => {
  const [archives, setArchives] = useState<Benchmark[]>([]);
  const [selected, setSelected] = useState('');
  const [progressLabel, setProgressLabel] = useState('Loading saved benchmarks…');
  const [report, setReport] = useState<any>(undefined);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    setProgressLabel("Loading saved benchmarks…");
    setLoading(true);
    let cancelled = false;
    let timer: number;
    async function load() {
      try {
        const progress = await api.getEvalProgress();
        if (cancelled) return;
        if (!selected && progress.status === 'running') {
          setProgressLabel('Running ' + progress.horizon_hours + 'h comparison · ' + progress.completed + ' / ' + progress.total + ' pairs complete');
          timer = window.setTimeout(load, 800);
          return;
        }
        const saved = await api.getBenchmarks();
        const result = selected === 'holdout' ? await api.getHoldout() : await api.getEvalResults(selected);
        if (cancelled) return;
        setArchives(saved);
        setReport(result);
      } catch { if (cancelled) return; setReport(undefined); }
      setLoading(false);
    }
    load();
    return () => { cancelled = true; clearTimeout(timer); };
  }, [selected]);

  if (loading) return <div className="text-slate-400 text-sm">{progressLabel}</div>;
  const heldOut = selected === 'holdout';
  const tabs = <nav aria-label="Comparison source" className="flex flex-wrap gap-2">
    {['Practice benchmarks', 'Held-out test \u00b7 50 months'].map((title, i) =>
      <button key={title} aria-pressed={heldOut === Boolean(i)} onClick={() => setSelected(i ? 'holdout' : '')}
        className="text-sm font-medium rounded-lg px-4 py-2 border border-slate-700 text-slate-300 aria-pressed:bg-cyan-950 aria-pressed:text-cyan-300 aria-pressed:border-cyan-700">
        {title}
      </button>)}
  </nav>;
  if (report === null) return (
    <div className="space-y-4">{tabs}<p className="text-slate-300">No benchmarks yet. Start a comparison in Simulation Lab or view the held-out test.</p></div>
  );
  if (!report) return <div className="text-rose-400 text-sm">{tabs}Failed to load evaluation report.</div>;

  const s = report.summary;
  const costBreakdownData = Object.entries(report.avg_cost_breakdown || {}).map(([key, val]: [string, any]) => ({
    component: key.replace(/_/g, ' ').replace('cost', '').trim(),
    AI: val.ai,
    Baseline: val.rule_based,
  }));

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-slate-100">Performance Comparison ({report.num_seeds} Paired Seeds)</h1>
          <p className="text-sm text-slate-400">
            Synthetic factory ({report.difficulty ?? 'reference'}) · {report.horizon_hours}h · AI Multi-Agent ({report.reasoning_source}) vs Rule-Based Baseline across Seeds {report.start_seed}–{report.start_seed + report.num_seeds - 1}.
          </p>
        </div>
        <span className="px-3 py-1 rounded-lg bg-emerald-500/15 border border-emerald-500/30 text-emerald-300 text-xs font-mono">
          Hard Constraint Violations: {s.hard_constraint_violations}
        </span>
      </div>

      {tabs}
      {heldOut ? <ValidationSummary report={report} onReplay={onReplay} /> : archives.length ? <label className="block text-xs text-slate-300">Saved benchmark
        <select aria-label="Saved benchmark" value={report.evaluation_id} onChange={e => setSelected(e.target.value)}
          className="ml-2 max-w-full bg-slate-900 rounded-lg p-2 border border-slate-700">
          {archives.map(b => <option key={b.evaluation_id} value={b.evaluation_id}>{benchmarkLabel(b)}</option>)}
        </select>
      </label> : <p className="text-sm text-amber-300">Bundled reference results. Launch a benchmark in Simulation Lab to save replayable runs.</p>}
      {report.horizon_hours === 720 && <p className="text-sm text-slate-300">
        30 days per run · 360 orders per seed. Both methods start with the same demand. Late fees include unfinished overdue work at the cutoff. Review downtime as well as cost.
      </p>}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4 text-xs">
        <div className="bg-slate-900 border border-slate-800 rounded-xl p-4">
          <div className="text-slate-400">Average OTIF (AI vs Baseline)</div>
          <div className="text-2xl font-bold text-emerald-400 mt-1">
            {s.ai_avg_otif_pct}% <span className="text-sm text-slate-400 font-normal">vs {s.rule_based_avg_otif_pct}%</span>
          </div>
          <div className="text-slate-300 mt-1 font-mono">
            Diff: {s.otif_diff_stats.mean_diff > 0 ? '+' : ''}{s.otif_diff_stats.mean_diff} pp · 95% CI [{s.otif_diff_stats.ci_low}, {s.otif_diff_stats.ci_high}]
          </div>
        </div>

        <div className="bg-slate-900 border border-slate-800 rounded-xl p-4">
          <div className="text-slate-400">Average Total Operational Cost</div>
          <div className="text-2xl font-bold text-cyan-400 mt-1">
            ${s.ai_avg_total_cost.toLocaleString()} <span className="text-sm text-slate-400 font-normal">vs ${s.rule_based_avg_total_cost.toLocaleString()}</span>
          </div>
          <div className="text-slate-300 mt-1 font-mono">
            Diff: ${s.cost_diff_stats.mean_diff} · 95% CI [{s.cost_diff_stats.ci_low}, {s.cost_diff_stats.ci_high}]
          </div>
        </div>

        <div className="bg-slate-900 border border-slate-800 rounded-xl p-4">
          <div className="text-slate-400">Average Defect Rate</div>
          <div className="text-2xl font-bold text-sky-400 mt-1">
            {s.ai_avg_defect_rate_pct}% <span className="text-sm text-slate-400 font-normal">vs {s.rule_based_avg_defect_rate_pct}%</span>
          </div>
          <div className="text-slate-300 mt-1 font-mono">
            Diff: {s.defect_diff_stats.mean_diff} pp · 95% CI [{s.defect_diff_stats.ci_low}, {s.defect_diff_stats.ci_high}]
          </div>
        </div>

        <div className="bg-slate-900 border border-slate-800 rounded-xl p-4">
          <div className="text-slate-400">Production Output & Downtime</div>
          <div className="text-2xl font-bold text-slate-100 mt-1">
            {s.ai_avg_production_units} <span className="text-sm text-slate-400 font-normal">vs {s.rule_based_avg_production_units} units</span>
          </div>
          <div className="text-slate-300 mt-1 font-mono">
            Downtime: {s.ai_avg_downtime_hr}h vs {s.rule_based_avg_downtime_hr}h
          </div>
        </div>
      </div>

      {report.evaluation_id && <section className="bg-slate-900 border border-slate-800 rounded-xl p-4 space-y-3">
        <h2 className="text-sm font-semibold">Paired runs &amp; replay</h2>
        <p className="text-xs text-slate-400">Each row uses the same seed. Savings equal fixed-rule cost minus agent cost. Open either log to inspect decisions.</p>
        <div className="overflow-auto max-h-64">
          <table className="text-xs text-left w-full whitespace-nowrap">
            <thead className="sticky top-0 bg-slate-950 text-slate-300"><tr>
              {['Seed','Agent OTIF','FIFO OTIF','Agent cost','FIFO cost','Savings','Violations','Replay'].map(c => <th key={c} className="p-2">{c}</th>)}
            </tr></thead>
            <tbody>{report.paired_runs.map((r: any) => <tr key={r.seed} className="border-t border-slate-800">
              <td className="p-2">{r.seed}</td><td className="p-2">{r.ai_otif_pct}%</td><td className="p-2">{r.rb_otif_pct}%</td>
              {[r.ai_total_cost, r.rb_total_cost, -r.cost_diff].map((v,i) => <td key={i} className="p-2">{v.toLocaleString('en-US',{style:'currency',currency:'USD'})}</td>)}
              <td className="p-2">{r.ai_violations + r.rb_violations}</td>
              <td className="space-x-3 p-2"><button className="text-cyan-300 underline" aria-label={'Replay agents seed ' + r.seed} onClick={() => onReplay(r.ai_run_id)}>Agents</button>
              <button className="text-indigo-300 underline" aria-label={'Replay FIFO seed ' + r.seed} onClick={() => onReplay(r.rb_run_id)}>FIFO</button></td>
            </tr>)}</tbody>
          </table>
        </div>
      </section>}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="bg-slate-900 border border-slate-800 rounded-xl p-5">
          <h2 className="text-sm font-semibold text-slate-200 mb-4">OTIF % Across {report.num_seeds} Paired Seeds</h2>
          <div className="h-72">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={report.paired_runs}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                <XAxis dataKey="seed" stroke="#94a3b8" fontSize={11} />
                <YAxis stroke="#94a3b8" fontSize={11} domain={[0, 100]} />
                <Tooltip contentStyle={{ backgroundColor: '#0f172a', borderColor: '#334155', fontSize: 12 }} />
                <Legend />
                <Line type="monotone" dataKey="ai_otif_pct" name="AI Multi-Agent OTIF %" stroke="#34d399" dot={false} strokeWidth={2} />
                <Line type="monotone" dataKey="rb_otif_pct" name="Rule-Based OTIF %" stroke="#f87171" dot={false} strokeWidth={2} />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="bg-slate-900 border border-slate-800 rounded-xl p-5">
          <h2 className="text-sm font-semibold text-slate-200 mb-4">Average Cost Breakdown Comparison ($)</h2>
          <div className="h-72">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={costBreakdownData}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                <XAxis dataKey="component" stroke="#94a3b8" fontSize={10} />
                <YAxis stroke="#94a3b8" fontSize={11} />
                <Tooltip contentStyle={{ backgroundColor: '#0f172a', borderColor: '#334155', fontSize: 12 }} />
                <Legend />
                <Bar dataKey="AI" name="AI Multi-Agent ($)" fill="#22d3ee" radius={[3, 3, 0, 0]} />
                <Bar dataKey="Baseline" name="Rule-Based ($)" fill="#64748b" radius={[3, 3, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      <div className="bg-slate-900 border border-slate-800 rounded-xl p-5">
        <h2 className="text-sm font-semibold text-slate-200 mb-3">Paired Statistical Significance Summary (Student-t 95% CI)</h2>
        <div className="overflow-x-auto text-xs">
          <table className="w-full text-left">
            <thead className="bg-slate-950 text-slate-400 border-b border-slate-800">
              <tr>
                <th className="px-4 py-2.5">Metric</th>
                <th className="px-4 py-2.5">AI Mean</th>
                <th className="px-4 py-2.5">Rule-Based Mean</th>
                <th className="px-4 py-2.5">Mean Paired Diff (AI - RB)</th>
                <th className="px-4 py-2.5">95% Confidence Interval</th>
                <th className="px-4 py-2.5">p-value</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/70 font-mono">
              <tr>
                <td className="px-4 py-2.5 font-sans font-medium text-slate-200">OTIF (%)</td>
                <td className="px-4 py-2.5 text-emerald-400">{s.ai_avg_otif_pct}%</td>
                <td className="px-4 py-2.5">{s.rule_based_avg_otif_pct}%</td>
                <td className="px-4 py-2.5 text-emerald-400">{s.otif_diff_stats.mean_diff > 0 ? '+' : ''}{s.otif_diff_stats.mean_diff}</td>
                <td className="px-4 py-2.5">[{s.otif_diff_stats.ci_low}, {s.otif_diff_stats.ci_high}]</td>
                <td className="px-4 py-2.5">{s.otif_diff_stats.p_value === 0 ? '< 0.000001' : s.otif_diff_stats.p_value}</td>
              </tr>
              <tr>
                <td className="px-4 py-2.5 font-sans font-medium text-slate-200">Total Operational Cost ($)</td>
                <td className="px-4 py-2.5 text-cyan-400">${s.ai_avg_total_cost.toLocaleString()}</td>
                <td className="px-4 py-2.5">${s.rule_based_avg_total_cost.toLocaleString()}</td>
                <td className="px-4 py-2.5 text-emerald-400">${s.cost_diff_stats.mean_diff.toLocaleString()}</td>
                <td className="px-4 py-2.5">[{s.cost_diff_stats.ci_low}, {s.cost_diff_stats.ci_high}]</td>
                <td className="px-4 py-2.5">{s.cost_diff_stats.p_value === 0 ? '< 0.000001' : s.cost_diff_stats.p_value}</td>
              </tr>
              <tr>
                <td className="px-4 py-2.5 font-sans font-medium text-slate-200">Defect Rate (%)</td>
                <td className="px-4 py-2.5 text-sky-400">{s.ai_avg_defect_rate_pct}%</td>
                <td className="px-4 py-2.5">{s.rule_based_avg_defect_rate_pct}%</td>
                <td className="px-4 py-2.5 text-emerald-400">{s.defect_diff_stats.mean_diff}</td>
                <td className="px-4 py-2.5">[{s.defect_diff_stats.ci_low}, {s.defect_diff_stats.ci_high}]</td>
                <td className="px-4 py-2.5">{s.defect_diff_stats.p_value === 0 ? '< 0.000001' : s.defect_diff_stats.p_value}</td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
};

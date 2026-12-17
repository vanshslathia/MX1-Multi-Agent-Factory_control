import { providerLabel } from '../services/api';
import { useMemo, useState } from 'react';
import { Download, Pin } from 'lucide-react';
import { KPIs, SimulationStatus } from '../types/mx1';

type Summary = {
  mode?: string; number: number; company: string; title: string; id: string; seed: number; hours: number;
  ai: KPIs; baseline: KPIs; conflicts: number;
};
type History = { last?: Summary; previous?: Summary; pin?: Summary };
type Comparison = { active_run: SimulationStatus; ai_kpis: KPIs; baseline_kpis: KPIs; conflicts_resolved: unknown[] };

export function useClientRuns(userId: number, sharedDemo: boolean) {
  // Older summaries were recorded against the shared demo, even for personal logins.
  const key = (sharedDemo ? 'mx1.rounds.v1.' : 'mx1.rounds.client.') + userId;
  const [latest, setLatest] = useState<{key: string; data: History}>();
  const history = useMemo<History>(() => {
    if (latest?.key === key) return latest.data;
    try { return JSON.parse(sessionStorage.getItem(key) || '{}') || {}; }
    catch { return {}; }
  }, [key, latest]);
  function save(next: History) {
    setLatest({ key, data: next });
    try { sessionStorage.setItem(key, JSON.stringify(next)); }
    catch { /* Retain in memory if browser storage is disabled. */ }
  }
  function record(res: Comparison, company: string, title: string) {
    const {run_id, seed, horizon_hours} = res.active_run;
    const number = (history.last?.number ?? 0) + 1;
    save({ ...history, previous: history.last, last: {
      number, company, mode: res.active_run.mode, title: title.trim() || company, id: run_id, seed, hours: horizon_hours,
      ai: res.ai_kpis, baseline: res.baseline_kpis, conflicts: res.conflicts_resolved.length,
    }});
  }
  return { history, record, save };
}

const usd = new Intl.NumberFormat('en-US', {style: 'currency', currency: 'USD'});
const metrics = [
  ['On time and in full', 'otif_pct', '%'],
  ['Operating cost', 'total_operational_cost', '$'],
  ['Good units', 'total_production_units', ''],
  ['Orders dispatched', 'completed_orders', ''],
  ['Late orders', 'delayed_orders', ''],
  ['Defect rate', 'defect_rate_pct', '%'],
  ['Machine utilisation', 'machine_utilisation_pct', '%'],
  ['Downtime', 'total_downtime_hr', 'h'],
  ['Breakdowns', 'breakdown_count', ''],
  ['Constraint violations', 'hard_constraint_violations', ''],
] as const;

function comparison(first: KPIs, second: KPIs) {
  return metrics.map(([name, key, unit]) => {
    const delta = +(second[key] - first[key]).toFixed(2);
    const format = (n: number, diff = false) => unit === '$' ? usd.format(n) : n + (diff && unit === '%' ? ' pp' : unit);
    return [name, format(first[key]), format(second[key]), (delta > 0 ? '+' : '') + format(delta, true)];
  });
}

export function download(name: string, content: string, type: string) {
  const link = document.createElement('a');
  link.href = URL.createObjectURL(new Blob([content], { type }));
  link.download = name;
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 30000);
}

function report(run: Summary) {
  const savings = +(run.baseline.total_operational_cost - run.ai.total_operational_cost).toFixed(2);
  const escape = (text: string) => text.replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;');
  const rows = comparison(run.baseline, run.ai).map(row => '<tr><td>' + row.join('</td><td>') + '</td></tr>').join('');
  download('MX1-' + run.id + '.html', `<!doctype html><html lang="en"><meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>MX1 executive summary · ${escape(run.company)}</title>
  <style>body{font:15px/1.5 system-ui;color:#15263d;max-width:900px;margin:5% auto;padding:1rem}h1{margin:0}h2{font-size:18px;color:#066b76}
  article{border-top:5px solid #066b76;border-bottom:1px solid #9ab6c0;padding:12px 0}table{width:100%;border-collapse:collapse;font-variant-numeric:tabular-nums}
  td,th{text-align:right;padding:8px;border-bottom:1px solid #ccd6df}td:first-child,th:first-child{text-align:left}small{color:#425569}
  @media print{body{margin:0;font-size:12px}}</style>
  <body><article>MX1 &nbsp; / &nbsp; EXECUTIVE SUMMARY<h1>${escape(run.company)}</h1>
  Run #${run.number} · ${escape(run.title)} · Seed ${run.seed} · ${run.hours} simulated hours · ${run.ai.total_orders} orders</article>
  <h2>${savings < 0 ? 'Additional cost' : 'Cost savings'} of ${usd.format(Math.abs(savings))}</h2>
  <p>${escape(providerLabel(run.mode))} agents resolved ${run.conflicts} conflicts. The simulation recorded ${run.ai.hard_constraint_violations} constraint violations under agent control.</p>
  <table><thead><tr><th>Measure</th><th>Rule-based</th><th>Local agents</th><th>Change</th></tr></thead><tbody>${rows}</tbody></table>
  <p>Change is local agents minus rule-based. Percentage changes are in percentage points (pp). Lower cost, defects and downtime are preferable.</p>
  <small>${escape(run.id)} · Simulated estimates in USD. Both runs use the same starting configuration and seed. Actual results may differ.</small></body></html>`, 'text/html;charset=utf-8');
}

export function ClientRuns({ runs }: { runs: ReturnType<typeof useClientRuns> }) {
  const { history, save } = runs;
  const { last, previous, pin } = history;
  if (!last) return null;
  const pinned = pin?.id === last.id;
  const before = pinned ? previous : pin ?? previous;
  const describe = (r: Summary) => `#${r.number} · ${r.title} · ${providerLabel(r.mode)} · seed ${r.seed} · ${r.hours}h · ${r.ai.total_orders} orders`;
  return <section className="rounded-xl border border-slate-800 bg-slate-900 p-4 space-y-3 text-xs">
    <div className="flex gap-3 flex-wrap items-center">
      <h3 className="font-semibold text-base mr-auto">{before ? `Run #${before.number} vs Run #${last.number}` : 'Run #1 · Scenario comparison'}</h3>
      <button className="flex gap-2 items-center px-3 py-2 rounded-lg border border-slate-700" onClick={() => save({...history, pin: pinned ? undefined : last})}>
        <Pin size={14}/>{pinned ? 'Unpin' : 'Pin'} Run #{last.number}
      </button>
      {pin && !pinned && <button className="text-slate-300 underline" onClick={() => save({...history, pin: undefined})}>Unpin #{pin.number}</button>}
      <button className="flex gap-2 items-center px-3 py-2 rounded-lg bg-cyan-600 text-white" onClick={() => report(last)}>
        <Download size={14}/> Export Summary Report
      </button>
    </div>
    <p className="text-slate-400">{before && <>{describe(before)} → </>}{describe(last)}</p>
    {before ? <div className="overflow-auto"><table className="w-full text-right whitespace-nowrap tabular-nums">
      <thead className="text-slate-400"><tr><th className="text-left">Agent results</th><th>#{before.number}</th><th>#{last.number}</th><th>Change</th></tr></thead>
      <tbody>{comparison(before.ai, last.ai).map(row => <tr key={row[0]} className="border-t border-slate-800">
        {row.map((v,i) => <td key={i} className="py-1.5 pl-3 first:pl-0 first:text-left last:text-cyan-300">{v}</td>)}
      </tr>)}</tbody>
    </table></div> : <p className="text-slate-400">Run a second scenario to compare agent results. Pin this run to keep it as the reference in this tab.</p>}
  </section>;
}


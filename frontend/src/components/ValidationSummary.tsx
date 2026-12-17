type Pair = {
  seed: number; ai_run_id: string; rb_run_id: string; otif_diff_pct: number; cost_diff: number;
  ai_downtime_hr: number; rb_downtime_hr: number; ai_breakdowns: number; rb_breakdowns: number;
};

type Report = {
  paired_runs: Pair[];
  summary: { cost_diff_stats: { mean_diff: number }; downtime_diff_stats: { mean_diff: number } };
  avg_cost_breakdown: { late_delivery_penalty: { ai: number; rule_based: number } };
};

export function ValidationSummary({report, onReplay}: {report: Report; onReplay: (id: string) => void}) {
  const pairs = report.paired_runs;
  const gap = (p: Pair) => p.ai_downtime_hr - p.rb_downtime_hr;
  const worst = pairs.reduce((a, b) => gap(a) > gap(b) ? a : b);
  const late = report.avg_cost_breakdown.late_delivery_penalty;
  const extra = report.summary.cost_diff_stats.mean_diff - late.ai + late.rule_based;
  const money = (amount: number) => Math.round(amount).toLocaleString('en-US');
  return <section className="grid gap-4 lg:grid-cols-3 bg-slate-900 border border-cyan-900 rounded-xl p-4 text-sm text-slate-300">
    <div>
      <h2 className="text-cyan-300 font-semibold mb-1">Frozen synthetic test</h2>
      Higher on-time delivery and lower total cost in <strong>{pairs.filter(p => p.otif_diff_pct > 0 && p.cost_diff < 0).length} of {pairs.length} pairs</strong>.
      Each pair uses the same plant and orders. SimPy records the outcome.
    </div>
    <div>
      <h2 className="text-amber-300 font-semibold mb-1">Where the agents lost</h2>
      More downtime in {pairs.filter(p => gap(p) > 0).length} months (+{report.summary.downtime_diff_stats.mean_diff.toFixed(2)} machine-hours on average).
      Seed {worst.seed} had {worst.ai_breakdowns} breakdowns vs {worst.rb_breakdowns} for FIFO.
      <div className="flex gap-4 mt-2 text-xs text-cyan-300 underline">
        <button onClick={() => onReplay(worst.ai_run_id)}>Inspect agents</button>
        <button onClick={() => onReplay(worst.rb_run_id)}>Inspect FIFO</button>
      </div>
    </div>
    <div>
      <h2 className="text-amber-300 font-semibold mb-1">Late fees drive the savings</h2>
      Monthly penalties averaged ${money(late.ai)} vs ${money(late.rule_based)}.
      Removing those fees from these same bills puts agent costs ${money(extra)} above FIFO.
      These are simulated dollars.
    </div>
  </section>;
}

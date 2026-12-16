import { DecisionRecord } from '../types/mx1';

const usd = new Intl.NumberFormat('en-US', { style: 'currency', currency: 'USD' });

export function Tradeoff({ decision }: {decision: DecisionRecord}) {
  const { tradeoff, conflict_group, timestamp_hr, coordinator_reason, validation_passed } = decision;
  return <article className="rounded-xl border border-slate-800 bg-slate-950 p-4 space-y-3 text-xs">
    <div className="flex flex-wrap items-center gap-2 font-mono">
      <strong className="text-amber-300 break-all">{conflict_group}</strong>
      <span className="ml-auto text-slate-400">{timestamp_hr}h · {decision.agent_name}</span>
    </div>
    {tradeoff ? <div className="grid sm:grid-cols-2 gap-3">
      {(['a', 'b'] as const).map(k => {
        const option = tradeoff[k];
        const winner = k === tradeoff.winner && validation_passed;
        return <div key={k} className={`border rounded-lg p-3 ${winner ? 'border-emerald-500/50 bg-emerald-400/5' : 'border-slate-800 bg-slate-900'}`}>
          <div className="flex justify-between items-center text-slate-400">
            Option {k.toUpperCase()}
            {winner && <b className="text-emerald-300">Winner</b>}
          </div>
          <p className="font-medium my-2 text-sm">{option.label}</p>
          {Object.entries(option.costs).map(([label, value]) =>
            <div className="flex justify-between gap-2 text-slate-300 capitalize py-0.5" key={label}>{label}<span className="font-mono">{usd.format(value)}</span></div>)}
          <div className="flex justify-between font-medium mt-2 border-t border-slate-700 pt-2">
            Estimated cost <span className="font-mono">{usd.format(option.total)}</span>
          </div>
        </div>;
      })}
    </div> : <p>No cost breakdown was supplied for this decision.</p>}
    <p className="leading-relaxed text-slate-300">{coordinator_reason}</p>
    <p className="text-slate-400">{decision.actual_outcome}</p>
  </article>;
}


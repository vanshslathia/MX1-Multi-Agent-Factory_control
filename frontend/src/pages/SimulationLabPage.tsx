import { ProviderStatus } from '../components/ProviderStatus';
import { providerLabel } from '../services/api';
import React, { useEffect, useState } from 'react';
import { FlaskConical, Pause, Play, RotateCcw, StepForward, Zap } from 'lucide-react';
import { api } from '../services/api';
import { Watch } from '../services/watch';

export const SimulationLabPage: React.FC<{ watch: Watch }> = ({ watch }) => {
  const { status, playing, setPlaying, busy, execute } = watch;
  const [seed, setSeed] = useState(status?.seed ?? 42);
  const [mode, setMode] = useState(status?.mode ?? 'ai_multi_agent');
  const [duration, setDuration] = useState(48);
  const [difficulty, setDifficulty] = useState('reference');
  const [poId, setPoId] = useState('');
  const [evalProg, setEvalProg] = useState<any>({ status: 'idle', completed: 0, total: 0 });
  const [error, setError] = useState<string | null>(null);
  const locked = busy || !status || status.preview || status.completed || status.paused;
  const selectedPO = poId ? status?.open_pos.find(p => p.po_id === poId) : status?.open_pos[0];

  useEffect(() => {
    let active = true;
    let timer: number;
    const poll = async () => {
      try {
        const result = await api.getEvalProgress();
        if (!active) return;
        setEvalProg(result);
        if (result.status === 'running') timer = window.setTimeout(poll, 800);
      } catch (e: any) { setError(e.message); }
    };
    poll();
    return () => { active = false; clearTimeout(timer); };
  }, [evalProg.status === 'running']);

  const start = (full: boolean) => {
    setPlaying(false);
    setPoId('');
    execute(() => full ? api.startSim({ seed, mode, horizon_hours: 48, auto_run: true }) : api.resetSim(seed, mode));
  };

  const handleStart50Seed = async () => {
    setError(null);
    try {
      const p = await api.startEvaluation({
        num_seeds: 50,
        start_seed: 1, difficulty,
        horizon_hours: duration,
        ai_mode: mode === 'rule_based' ? 'ai_multi_agent' : mode,
      });
      setEvalProg(p);
    } catch (e: any) {
      setError(e.message);
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-100">Simulation Lab</h1>
        <p className="text-sm text-slate-400">
          Launch reproducible SimPy runs, step interactively hour-by-hour, switch between AI Multi-Agent and Rule-Based Baseline, or run the 50-seed paired evaluation.
        </p>
      </div>

      {error && (
        <div className="p-3.5 rounded-xl bg-rose-500/10 border border-rose-500/30 text-rose-300 text-xs">
          {error}
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="bg-slate-900 border border-slate-800 rounded-xl p-5 space-y-4">
          <h2 className="text-base font-semibold text-slate-100 flex items-center gap-2">
            <FlaskConical className="w-5 h-5 text-cyan-400" /> Single Simulation Controller
          </h2>

          <div className="grid grid-cols-2 gap-4 text-xs">
            <div>
              <label className="block text-slate-400 mb-1.5">Random Seed (Reproducible)</label>
              <input
                type="number"
                value={seed}
                onChange={(e) => setSeed(Number(e.target.value))}
                className="w-full bg-slate-950 border border-slate-800 rounded-lg px-3 py-2 text-slate-100 font-mono"
              />
            </div>
            <div>
              <label className="block text-slate-400 mb-1.5">Control Mode</label>
              <select
                aria-label="Control Mode" disabled={busy}
                value={mode}
                onChange={(e) => setMode(e.target.value as any)}
                className="w-full bg-slate-950 border border-slate-800 rounded-lg px-3 py-2 text-slate-100"
              >
                <option value="ai_multi_agent">AI Multi-Agent (Policy Fallback)</option>
                <option value="ollama_local">Ollama · Qwen3 4B (Local)</option>
                <option value="rule_based">Rule-Based Baseline (FIFO + Fixed PM)</option>
                <option value="claude_live">Live Claude API (Requires Key)</option>
              </select>
            </div>
          </div>

          <ProviderStatus mode={mode} busy={busy} />
          {status?.provider_error && <p className="text-rose-300 text-xs">{status.provider_error}</p>}
          {status && status.mode !== mode && <p className="text-xs text-amber-200">Use Reset Interactive or Run Full to apply the new control mode. Steps and shocks affect the current run.</p>}
          {status?.preview && !status.kpis.total_orders && (
            <p className="text-sm text-cyan-300">Add and save orders in Client Data &amp; AI Journey to start your simulation.</p>
          )}
          <div className="flex flex-wrap gap-2.5 pt-1">
            <button
              onClick={() => start(true)}
              disabled={busy || (status?.preview && !status.kpis.total_orders)}
              className="px-4 py-2 rounded-lg bg-cyan-600 hover:bg-cyan-500 text-white text-xs font-medium flex items-center gap-1.5 disabled:opacity-50"
            >
              <Zap className="w-4 h-4" /> Run Full 48h Simulation
            </button>
            <button
              onClick={() => start(false)}
              disabled={busy || (status?.preview && !status.kpis.total_orders)}
              className="px-4 py-2 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-200 text-xs font-medium flex items-center gap-1.5"
            >
              <RotateCcw className="w-4 h-4" /> Reset Interactive
            </button>
            <button
              onClick={() => execute(() => api.stepSim(1, status?.run_id))}
              disabled={locked || playing}
              className="px-3.5 py-2 rounded-lg bg-emerald-600/20 border border-emerald-500/40 text-emerald-300 text-xs font-medium flex items-center gap-1.5 disabled:opacity-40"
            >
              <StepForward className="w-4 h-4" /> Step +1h
            </button>
            <button
              onClick={() => execute(() => api.stepSim(4, status?.run_id))}
              disabled={locked || playing}
              className="px-3.5 py-2 rounded-lg bg-emerald-600/20 border border-emerald-500/40 text-emerald-300 text-xs font-medium flex items-center gap-1.5 disabled:opacity-40"
            >
              <StepForward className="w-4 h-4" /> Step +4h
            </button>
            <button
              disabled={busy || !status || status.preview || status.completed || Boolean(status.provider_error)}
              onClick={() => { setPlaying(false); execute(status?.paused ? api.resumeSim : api.pauseSim); }}
              className="px-3.5 py-2 rounded-lg bg-amber-500/15 border border-amber-500/30 text-amber-300 text-xs font-medium flex items-center gap-1.5"
            >
              {status?.paused ? <Play className="w-4 h-4" /> : <Pause className="w-4 h-4" />}
              {status?.paused ? 'Resume' : 'Pause'}
            </button>
            <button aria-pressed={playing} disabled={!playing && locked} onClick={() => setPlaying(!playing)}
              className="px-3 py-2 rounded-lg font-medium text-xs bg-cyan-400/10 text-cyan-300 border border-cyan-500/40 disabled:opacity-40">
              {playing ? 'Stop Auto-Play' : 'Auto-Play · 1h / sec'}
            </button>
          </div>

          {status && (
            <div className="p-4 rounded-lg bg-slate-950 border border-slate-800 text-xs space-y-2">
              <div className="flex justify-between">
                <span className="text-slate-400">Active Run ID:</span>
                <span className="font-mono text-cyan-400">{status.run_id}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-slate-400">Progress:</span>
                <span className="font-mono text-slate-100">{status.sim_time_hr}h / {status.horizon_hours}h ({status.progress_pct}%)</span>
              </div>
              <div className="w-full h-2 rounded bg-slate-800 overflow-hidden">
                <div className="h-full bg-cyan-500 transition-all" style={{ width: `${status.progress_pct}%` }} />
              </div>
              <div className="grid grid-cols-3 gap-2 pt-2">
                <div>OTIF: <span className="font-mono font-bold text-emerald-400">{status.kpis.otif_pct}%</span></div>
                <div>Cost: <span className="font-mono font-bold text-amber-300">${status.kpis.total_operational_cost.toLocaleString()}</span></div>
                <div>Violations: <span className="font-mono font-bold text-cyan-400">{status.kpis.hard_constraint_violations}</span></div>
              </div>
            </div>
          )}
        </div>

        <div className="bg-slate-900 border border-slate-800 rounded-xl p-5 space-y-4">
          <h2 className="font-semibold flex items-center gap-2"><Zap size={18} className="text-amber-300"/> Live disruption injector</h2>
          <p className="text-xs text-slate-400">Choose Reset Interactive to begin at hour 1. A shock changes this run only. Agents reassess immediately in multi-agent mode.</p>
          {status && <div className="space-y-2 text-xs">
            <button className="shock" disabled={locked || !status.m2_job}
              onClick={() => execute(() => api.disrupt(status.run_id, 'm2_spike'))}>
              Trigger M2 thermal / wear spike <span>{status.m2_job || 'Needs active job and no PM'}</span>
            </button>
            <button className="shock" disabled={locked} onClick={() => execute(() => api.disrupt(status.run_id, 'rush_order'))}>
              Inject rush order <span>10 units · due +4h</span>
            </button>
            <select aria-label="Supplier purchase order" className="bg-slate-950 rounded-lg border border-slate-700 w-full p-2.5"
              value={selectedPO?.po_id ?? ''} onChange={e => setPoId(e.target.value)} disabled={!selectedPO}>
              {!selectedPO && <option value="">{status.open_pos.length ? 'Choose an open PO' : 'No open purchase orders'}</option>}
              {status.open_pos.map(p => <option key={p.po_id} value={p.po_id}>{p.po_id} · {p.material_id} · ETA {p.eta}h</option>)}
            </select>
            <button className="shock" disabled={locked || !selectedPO}
              onClick={() => execute(() => api.disrupt(status.run_id, 'po_delay', selectedPO?.po_id))}>
              Delay supplier PO <span>+6h</span>
            </button>
            <div role="status" className="space-y-1 pt-1">{status.disruptions.map((d, i) =>
              <p className="text-slate-300" key={i}><b className="font-mono text-amber-300">{d.time}h</b> · {d.message}</p>)}</div>
          </div>}
        </div>
      </div>
      <div>
        <div className="bg-slate-900 border border-slate-800 rounded-xl p-5 space-y-4">
          <h2 className="text-base font-semibold text-slate-100">50-Seed Paired Evaluation Experiment</h2>
          <p className="text-xs text-slate-400 leading-relaxed">
            Uses the bundled synthetic factory. Executes 50 independent seeds (Seeds 1–50) across both AI Multi-Agent and Rule-Based Baseline under identical initial factory states and matched RNG streams, computing paired differences and 95% Student-t confidence intervals.
          </p>

          <label className="block text-sm text-slate-200">
            Benchmark duration
            <select aria-label="Benchmark duration" className="ml-2 max-w-full rounded-lg bg-slate-950 border border-slate-700 p-2"
              disabled={evalProg.status === 'running'} value={duration} onChange={e => setDuration(Number(e.target.value))}>
              <option value={48}>Quick demo · 48h · 24 orders</option>
              <option value={720}>Full month · 720h · 360 orders</option>
            </select>
          </label>
          <label className="block text-sm text-slate-200">Synthetic plant difficulty
            <select aria-label="Synthetic plant difficulty" value={difficulty} onChange={e => setDifficulty(e.target.value)}
              disabled={evalProg.status === 'running'} className="ml-2 max-w-full rounded-lg bg-slate-950 border border-slate-700 p-2">
              <option value="reference">Reference · fixed factory</option>
              <option value="light">Light · smaller batches, more stock</option>
              <option value="standard">Standard · generated plant</option>
              <option value="stress">Stress · larger batches, less stock</option>
            </select>
          </label>
          <p className="text-sm text-cyan-200">Comparison · {providerLabel(mode === 'rule_based' ? 'ai_multi_agent' : mode)} vs FIFO</p>
          {mode === 'ollama_local' && <p className="text-xs text-amber-300">50 live Qwen runs can take hours or days. Try Reset Interactive first. The held-out report uses the original local policy.</p>}
          <p className="text-xs text-slate-400">Practice seeds 1–50. Generated plants vary stock, wear, suppliers, recipes, shifts and orders. The separate held-out test is in Performance Comparison.</p>
          <p className="text-xs text-slate-400">
            {duration === 720 ? '30 continuous days per run with new orders every day and a 24-hour forecast. Run time depends on the selected provider.' : 'Two days per run for a quick comparison.'}
            {' '}Completed pairs are saved for Performance Comparison and Decision History &amp; Replay.
          </p>
          <button
            onClick={handleStart50Seed}
            disabled={evalProg.status === 'running'}
            className="px-4 py-2.5 rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white text-xs font-medium disabled:opacity-50"
          >
            {evalProg.status === 'running'
              ? `Running Paired Evaluation (${evalProg.completed}/${evalProg.total})...`
              : 'Launch 50-Seed Paired Evaluation'}
          </button>

          <div className="p-4 rounded-lg bg-slate-950 border border-slate-800 text-xs space-y-2">
            <div className="flex justify-between">
              <span className="text-slate-400">Evaluation Status {evalProg.horizon_hours ? '· ' + evalProg.horizon_hours + 'h' : ''}</span>
              <span className="font-mono text-cyan-400 uppercase">{evalProg.status}</span>
            </div>
            <div className="w-full h-2 rounded bg-slate-800 overflow-hidden">
              <div
                className="h-full bg-indigo-500 transition-all"
                style={{ width: `${evalProg.total ? (evalProg.completed / evalProg.total) * 100 : 0}%` }}
              />
            </div>
            <div className="text-slate-400">
              Completed Pairs: <span className="font-mono text-slate-200">{evalProg.completed} / {evalProg.total}</span>
            </div>
            {evalProg.error && <div className="text-rose-400">{evalProg.error}</div>}
          </div>
        </div>
      </div>
    </div>
  );
};

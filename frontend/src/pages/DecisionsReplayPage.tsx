import React, { useEffect, useState } from 'react';
import { Tradeoff } from '../components/Tradeoff';
import { History, PlayCircle } from 'lucide-react';
import { api, benchmarkLabel, Benchmark, providerLabel } from '../services/api';
import { DecisionRecord } from '../types/mx1';
import { StatusBadge } from '../components/StatusBadge';

export const DecisionsReplayPage: React.FC<{ initialRun: string }> = ({initialRun}) => {
  const [archives, setArchives] = useState<Benchmark[]>([]);
  const [error, setError] = useState('');
  const [limit, setLimit] = useState(80);
  const [runs, setRuns] = useState<any[]>([]);
  const [decisions, setDecisions] = useState<DecisionRecord[]>([]);
  const [selectedRun, setSelectedRun] = useState<string | null>(initialRun || null);
  const [selectedAgent, setSelectedAgent] = useState<string>('');
  const [selectedStatus, setSelectedStatus] = useState<string>('');
  const [replay, setReplay] = useState<any>(null);
  const [replayIdx, setReplayIdx] = useState<number>(0);

  useEffect(() => {
    let cancelled = false;
    Promise.all([api.getBenchmarks(), api.getHoldout().catch(() => null), api.getQwenExample().catch(() => null)])
      .then(([rows, test, example]) => {
        if (cancelled) return;
        if (test) rows.push({...test, difficulty: 'Held-out test'});
        if (example) rows.push({...example, difficulty: 'Qwen example'});
        setArchives(rows);
      })
      .catch(e => {if (!cancelled) setError(e.message)});
    return () => { cancelled = true; };
  }, []);

  useEffect(() => {
    let cancelled = false;
    if (selectedRun && runs.length) return;
    api.getDecisions({
      agent_name: selectedAgent || undefined, decision_status: selectedStatus || undefined,
    }).then(res => {
      if (cancelled) return;
      setRuns(res.runs || []);
      setDecisions(res.decisions || []);
      if (selectedRun === null && res.runs?.length) setSelectedRun(res.runs[0].run_id);
    }).catch(e => {if (!cancelled) setError(e.message)});
    return () => { cancelled = true; };
  }, [selectedRun, selectedAgent, selectedStatus, runs.length]);

  useEffect(() => {
    setReplay(null);
    setReplayIdx(0);
    setError('');
    if (!selectedRun) return;
    let cancelled = false;
    api.getReplay(selectedRun).then(r => {if (!cancelled) setReplay(r)})
      .catch(e => {if (!cancelled) setError(e.message)});
    return () => { cancelled = true; };
  }, [selectedRun]);

  useEffect(() => {setLimit(80)}, [selectedAgent, selectedStatus, selectedRun]);
  const rows: DecisionRecord[] = selectedRun ? (replay?.timeline ?? []).filter((d: DecisionRecord) =>
    (!selectedAgent || d.agent_name === selectedAgent) && (!selectedStatus || d.decision_status === selectedStatus)
  ).reverse() : decisions;

  const example = archives.find(b => b.difficulty === 'Qwen example');
  const currentStep = replay?.timeline?.[replayIdx];

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-100">Decision History & Run Replay</h1>
        <p className="text-sm text-slate-400">
          Audit every specialist proposal, coordinator conflict resolution, simulator validation, and step-by-step replay timeline.
        </p>
      </div>

      {example && <div className="flex flex-wrap gap-3 items-center text-xs">
        <span className="text-slate-400">Recorded synthetic example · Seed {example.start_seed} · 48h</span>
        {['AI', 'RB'].map(side => <button key={side} className="text-cyan-300 underline" onClick={() => {
          setSelectedAgent(''); setSelectedStatus('');
          setSelectedRun(example.evaluation_id + '-' + side + '-S' + example.start_seed);
        }}>{side === 'AI' ? 'Replay Qwen3 4B' : 'Replay matched FIFO'}</button>)}
      </div>}
      <div className="bg-slate-900 border border-slate-800 rounded-xl p-4 flex flex-wrap gap-3 text-xs">
        <select
          aria-label="Replay run"
          value={selectedRun ?? ''}
          onChange={(e) => setSelectedRun(e.target.value)}
          className="max-w-full bg-slate-950 border border-slate-800 rounded-lg px-3 py-2 text-slate-200 font-mono"
        >
          <option value="">All recent interactive runs</option>
          {runs.map((r) => (
            <option key={r.run_id} value={r.run_id}>
              {r.run_id} (Seed {r.seed} · {providerLabel(r.mode)})
            </option>
          ))}
          {archives.map(b => <optgroup key={b.evaluation_id} label={benchmarkLabel(b)}>
            {Array.from({length: b.num_seeds}, (_,i) => b.start_seed+i).flatMap(seed =>
              ['AI','RB'].map(mode => {
                const id = b.evaluation_id + '-' + mode + '-S' + seed;
                return <option value={id} key={id}>{b.horizon_hours}h · Seed {seed} · {mode === 'AI' ? 'Agents' : 'FIFO'} · {b.evaluation_id.slice(5,11)}</option>;
              }))}
          </optgroup>)}
        </select>

        <select
          value={selectedAgent}
          onChange={(e) => setSelectedAgent(e.target.value)}
          className="bg-slate-950 border border-slate-800 rounded-lg px-3 py-2 text-slate-200"
        >
          <option value="">All Agents</option>
          <option value="Maintenance Agent">Maintenance Agent</option>
          <option value="Quality Agent">Quality Agent</option>
          <option value="Scheduling Agent">Scheduling Agent</option>
          <option value="Materials Agent">Materials Agent</option>
          <option value="Rule-Based Controller">Rule-Based Controller</option>
        </select>

        <select
          value={selectedStatus}
          onChange={(e) => setSelectedStatus(e.target.value)}
          className="bg-slate-950 border border-slate-800 rounded-lg px-3 py-2 text-slate-200"
        >
          <option value="">Accepted & Rejected</option>
          <option value="accepted">Accepted Only</option>
          <option value="rejected">Rejected Only</option>
        </select>
      </div>

      {error && <p role="alert" className="text-rose-300 text-sm">{error}</p>}
      {selectedRun && !replay && !error && <p className="text-sm text-slate-400">Loading saved decisions…</p>}
      {replay && selectedRun?.startsWith('EVAL-') && <div className="text-sm text-slate-300 space-y-2">
        <p>Benchmark · Seed {replay.run.seed} · {replay.run.mode === 'rule_based' ? 'FIFO' : 'Agents'} · {replay.run.horizon_hours}h · {replay.kpis.total_orders} orders · {replay.events.length} events · {replay.kpis.hard_constraint_violations} violations</p>
        <p className="text-xs text-slate-400">The header shows the interactive plant. These saved decisions belong to the selected benchmark.</p>
        <button className="text-xs text-cyan-300 underline" onClick={() => {
          const href = URL.createObjectURL(new Blob([JSON.stringify(replay)], {type:'application/json'}));
          const link = document.createElement('a');
          link.href = href;
          link.download = replay.run.run_id + '.json';
          link.click();
          setTimeout(() => URL.revokeObjectURL(href), 1000);
        }}>Download full replay (JSON)</button>
      </div>}
      {replay?.events?.filter((e: any) => e.event_type === 'disruption').map((e: any, i: number) =>
        <p key={i} className="text-xs text-amber-300">{e.timestamp_hr}h · {e.message}</p>)}
      {replay?.run?.mode === 'ollama_local' && <p className="text-sm text-cyan-300">Ollama · Qwen3 4B · Local replay</p>}
      {currentStep?.tradeoff && <Tradeoff decision={currentStep} />}
      {replay && replay.timeline?.length > 0 && (
        <div className="bg-slate-900 border border-cyan-500/30 rounded-xl p-5 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h2 className="text-sm font-semibold text-cyan-300 flex items-center gap-2">
              <PlayCircle className="w-4 h-4" /> Interactive Replay: {replay.run.run_id.startsWith('EVAL-') ? replay.run.run_id.split('-').slice(-2).join('-') : replay.run.run_id} (OTIF {replay.kpis?.otif_pct}% · Cost ${replay.kpis?.total_operational_cost?.toLocaleString()})
            </h2>
            <div className="flex items-center gap-2 text-xs">
              <button
                onClick={() => setReplayIdx((i) => Math.max(0, i - 1))}
                disabled={replayIdx === 0}
                className="px-2.5 py-1 rounded bg-slate-800 text-slate-200 disabled:opacity-40"
              >
                Prev
              </button>
              <span className="font-mono text-slate-300">
                Step {replayIdx + 1} / {replay.timeline.length}
              </span>
              <button
                onClick={() => setReplayIdx((i) => Math.min(replay.timeline.length - 1, i + 1))}
                disabled={replayIdx >= replay.timeline.length - 1}
                className="px-2.5 py-1 rounded bg-slate-800 text-slate-200 disabled:opacity-40"
              >
                Next
              </button>
            </div>
          </div>

          <input
            type="range"
            min={0}
            max={replay.timeline.length - 1}
            value={replayIdx}
            onChange={(e) => setReplayIdx(Number(e.target.value))}
            className="w-full accent-cyan-500"
          />

          {currentStep && (
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4 text-xs bg-slate-950 border border-slate-800 rounded-lg p-4">
              <div className="space-y-1.5">
                <div className="flex items-center gap-2">
                  <span className="font-mono text-cyan-400">@{currentStep.timestamp_hr}h</span>
                  <span className="font-semibold text-slate-100">{currentStep.agent_name}</span>
                  <StatusBadge value={currentStep.decision_status} />
                </div>
                <div><span className="text-slate-500">Observation:</span> {currentStep.observation || 'N/A'}</div>
                <div><span className="text-slate-500">Proposed Action:</span> <span className="font-mono text-cyan-300">{currentStep.proposed_action}</span> {JSON.stringify(currentStep.action_params)}</div>
                <div><span className="text-slate-500">Agent Rationale:</span> {currentStep.agent_reason || 'N/A'}</div>
              </div>
              <div className="space-y-1.5">
                <div><span className="text-slate-500">Coordinator Decision:</span> {currentStep.coordinator_reason}</div>
                <div><span className="text-slate-500">Expected Impact:</span> {currentStep.expected_impact || 'N/A'}</div>
                <div><span className="text-slate-500">Simulator Validation:</span> {currentStep.validation_message?.startsWith('Rejected by Coordinator') ? 'Not submitted' : currentStep.validation_passed ? 'Passed' : 'Blocked'}</div>
                <div><span className="text-slate-500">Actual Outcome:</span> <span className="text-emerald-300">{currentStep.actual_outcome}</span></div>
              </div>
            </div>
          )}
        </div>
      )}

      <div className="bg-slate-900 border border-slate-800 rounded-xl p-5">
        <h2 className="text-sm font-semibold text-slate-200 mb-3 flex items-center gap-2">
          <History className="w-4 h-4 text-cyan-400" /> Recorded Decisions ({rows.length})
        </h2>
        <div className="space-y-2 max-h-96 overflow-y-auto text-xs">
          {rows.slice(0, limit).map((d, i) => (
            <div key={d.id || i} className="p-3 rounded-lg bg-slate-950 border border-slate-800 space-y-1">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <span className="font-mono text-cyan-400">{d.timestamp_hr}h</span>
                  <span className="font-semibold text-slate-100">{d.agent_name}</span>
                  <span className="font-mono px-2 py-0.5 rounded bg-slate-800 text-slate-200">{d.proposed_action}</span>
                </div>
                <StatusBadge value={d.decision_status} />
              </div>
              {selectedRun && <button className="text-cyan-300 underline" onClick={() => {
                setReplayIdx(replay.timeline.indexOf(d));
                document.querySelector('input[type=range]')?.scrollIntoView({block: 'center'});
              }}>Show in replay</button>}
              <div className="text-slate-300">{d.coordinator_reason}</div>
              <div className="text-[11px] text-slate-400">{d.actual_outcome}</div>
            </div>
          ))}
          {rows.length > limit && <button className="p-2 text-cyan-300" onClick={() => setLimit(limit+80)}>Show more decisions</button>}
        </div>
      </div>
    </div>
  );
};

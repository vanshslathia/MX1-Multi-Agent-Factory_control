import { useRun } from '../services/watch';
import React, { useEffect, useState } from 'react';
import { AlertTriangle, Bot, CheckCircle2, GitMerge, ShieldCheck, XCircle } from 'lucide-react';
import { api, providerLabel } from '../services/api';
import { Tradeoff } from '../components/Tradeoff';
import { AgentSummary, DecisionRecord } from '../types/mx1';
import { StatusBadge } from '../components/StatusBadge';

export const AgentsPage: React.FC = () => {
  const [data, setData] = useState<any>(null);

  const run = useRun();
  useEffect(() => {
    api.getAgents().then(setData);
  }, [run]);

  if (!data) return <div className="text-slate-400 text-sm">Loading AI Agent Control Room...</div>;

  const agents: AgentSummary[] = data.agents || [];
  const decisions: DecisionRecord[] = data.recent_decisions || [];
  const claude = data.claude_status;
  const conflicts: DecisionRecord[] = data.conflicts ?? [];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-slate-100">AI Agent Control Room</h1>
          <p className="text-sm text-slate-400">
            Four specialist agents + central Coordinator negotiating conflicting factory goals through validated simulator tools.
          </p>
        </div>
        <span className="px-3 py-1 rounded-lg bg-slate-900 border border-slate-700 text-xs font-mono text-cyan-400">
          {providerLabel(data.mode)}
        </span>
      </div>

      {data.mode === 'ollama_local' ? (
        <section aria-label="Qwen inference" className="rounded-xl border border-cyan-800 bg-cyan-950/30 text-cyan-100 p-4 text-sm space-y-2">
          <h2 className="font-semibold">Qwen3 4B · Local decisions</h2>
          <p className="text-xs text-slate-300">Local rules generate candidate tools. Qwen votes as each specialist, then reviews the choices as Coordinator. The simulator validates approved actions.</p>
          <div className="flex flex-wrap gap-2">
            {Object.entries(data.model_calls ?? {}).map(([role, n]) => <span className="bg-slate-950 text-cyan-200 px-2 py-1 rounded-md text-xs" key={role}>{role} · {String(n)} calls</span>)}
            {!Object.keys(data.model_calls ?? {}).length && <span>No model calls yet.</span>}
          </div>
        </section>
      ) : data.mode === 'claude_live' && <div
        className={`p-3.5 rounded-xl border text-xs flex items-start gap-2.5 ${
          claude?.claude_available
            ? 'bg-emerald-500/10 border-emerald-500/30 text-emerald-300'
            : 'bg-amber-500/10 border-amber-500/30 text-amber-300'
        }`}
      >
        <AlertTriangle className="w-4 h-4 shrink-0 mt-0.5" />
        <div>
          <span className="font-semibold">
            {claude?.claude_available ? `Claude API Connected (${claude.model})` : 'Claude API Unavailable (Zero-Cost Policy Active)'}:
          </span>{' '}
          {claude?.blocker || 'Live Anthropic Claude Messages API tool-calling active.'}
        </div>
      </div>}

      <section className="space-y-3">
        <h2 className="font-semibold">Coordinator trade-offs · {conflicts.length}</h2>
        <div className="max-h-[26rem] overflow-y-auto space-y-3">
          {conflicts.map((d: DecisionRecord, i: number) => <Tradeoff key={d.conflict_group + '-' + i} decision={d}/>)}
          {!conflicts.length && <p className="text-xs text-slate-400">{data.mode === 'rule_based' ? 'FIFO has no Coordinator.' : 'No conflicting proposals yet. Try an M2 spike in Simulation Lab during a job.'}</p>}
        </div>
      </section>

      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
        {agents.map((ag) => (
          <div
            key={ag.agent_name}
            className={`rounded-xl p-4 border ${
              ag.agent_name === 'Coordinator Agent'
                ? 'bg-cyan-950/20 border-cyan-500/40 md:col-span-2 lg:col-span-1'
                : 'bg-slate-900 border-slate-800'
            }`}
          >
            <div className="flex items-center justify-between mb-2">
              <div className="flex items-center gap-2 font-semibold text-slate-100">
                {ag.agent_name === 'Coordinator Agent' ? (
                  <GitMerge className="w-4 h-4 text-cyan-400" />
                ) : (
                  <Bot className="w-4 h-4 text-sky-400" />
                )}
                <span>{ag.agent_name}</span>
              </div>
              <span className="text-[11px] px-2 py-0.5 rounded bg-slate-800 text-cyan-300 font-mono">{ag.status}</span>
            </div>
            <p className="text-xs text-slate-400 mb-3">{ag.responsibility}</p>

            <div className="space-y-2 text-xs bg-slate-950/80 border border-slate-800 rounded-lg p-3">
              <div>
                <span className="text-slate-500">Latest Observation: </span>
                <span className="text-slate-200">{ag.latest_observation}</span>
              </div>
              <div>
                <span className="text-slate-500">Latest Proposal: </span>
                <span className="font-mono text-cyan-300">{ag.latest_proposal}</span>
              </div>
              {ag.reasoning_summary && (
                <div>
                  <span className="text-slate-500">Coordinator Rationale: </span>
                  <span className="text-slate-300">{ag.reasoning_summary}</span>
                </div>
              )}
              <div className="flex justify-between pt-1 border-t border-slate-800 text-[11px] text-slate-500">
                <span>Source: {ag.reasoning_source}</span>
                <span>@{ag.last_updated_hr}h</span>
              </div>
            </div>
          </div>
        ))}
      </div>

      <div className="bg-slate-900 border border-slate-800 rounded-xl p-5">
        <h2 className="text-sm font-semibold text-slate-200 mb-3 flex items-center gap-2">
          <ShieldCheck className="w-4 h-4 text-emerald-400" /> Chronological Agent Negotiation & Conflict Resolution Feed
        </h2>
        <div className="space-y-2.5 max-h-96 overflow-y-auto">
          {decisions.map((d, idx) => (
            <div key={idx} className="p-3 rounded-lg bg-slate-950 border border-slate-800 text-xs space-y-1.5">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="font-mono text-cyan-400">{d.timestamp_hr}h</span>
                  <span className="font-semibold text-slate-100">{d.agent_name}</span>
                  <span className="font-mono px-2 py-0.5 rounded bg-slate-800 text-slate-200">{d.proposed_action}</span>
                  {d.conflict_group && (
                    <span className="px-2 py-0.5 rounded bg-amber-500/15 text-amber-300 border border-amber-500/30 font-mono text-[10px]">
                      {d.conflict_group}
                    </span>
                  )}
                </div>
                <StatusBadge value={d.decision_status} />
              </div>
              <div className="text-slate-300">{d.coordinator_reason}</div>
              <div className="flex items-center gap-2 text-[11px] text-slate-400">
                {d.validation_passed ? (
                  <CheckCircle2 className="w-3.5 h-3.5 text-emerald-400" />
                ) : (
                  <XCircle className="w-3.5 h-3.5 text-rose-400" />
                )}
                <span>{d.actual_outcome}</span>
              </div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
};

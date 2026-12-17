import { ModelSummary } from '../components/MaintenanceModel';
import { useRun } from '../services/watch';
import React, { useEffect, useState } from 'react';
import { AlertTriangle, Cpu, Edit3, Save, ShieldAlert, Wrench } from 'lucide-react';
import { api } from '../services/api';
import { Machine } from '../types/mx1';
import { StatusBadge } from '../components/StatusBadge';

export const DigitalTwinPage: React.FC = () => {
  const [machines, setMachines] = useState<Machine[]>([]);
  const [lines, setLines] = useState<any[]>([]);
  const [events, setEvents] = useState<any[]>([]);
  const [selectedId, setSelectedId] = useState<string>('M2');
  const [editing, setEditing] = useState(false);
  const [editForm, setEditForm] = useState({ name: '', production_capacity_units_per_hr: 20, base_processing_time_min_per_unit: 3 });
  const [saveMsg, setSaveMsg] = useState<string | null>(null);

  const loadData = async () => {
    const [mRes, lRes] = await Promise.all([api.getMachines(), api.getLines()]);
    setMachines(mRes.machines || []);
    setEvents(mRes.events || []);
    setLines(lRes.lines || []);
  };

  const run = useRun();
  useEffect(() => {
    loadData();
  }, [run]);

  const selected = machines.find((m) => m.machine_id === selectedId) || machines[0];

  const startEdit = () => {
    if (!selected) return;
    setEditForm({
      name: selected.name,
      production_capacity_units_per_hr: selected.production_capacity_units_per_hr,
      base_processing_time_min_per_unit: selected.base_processing_time_min_per_unit,
    });
    setEditing(true);
    setSaveMsg(null);
  };

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selected) return;
    try {
      await api.updateMachine(selected.machine_id, editForm);
    } catch (error: any) {
      setSaveMsg(error.message);
      return;
    }
    setEditing(false);
    setSaveMsg(`Saved configuration for ${selected.machine_id}`);
    await loadData();
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-100">Plant Digital Twin — 2 Production Lines · 5 Machines</h1>
        <p className="text-sm text-slate-400">
          AI4I 2020 physical wear, thermal delta, torque/power stress, and SimPy live machine states. Select any machine to inspect or edit config.
        </p>
      </div>

      <div className="space-y-4">
        {lines.map((line) => {
          const lineMachines = machines.filter((m) => m.production_line === line.line_id);
          return (
            <div key={line.line_id} className="bg-slate-900 border border-slate-800 rounded-xl p-5">
              <div className="flex items-center justify-between mb-4">
                <div>
                  <h2 className="text-base font-semibold text-slate-100">{line.name}</h2>
                  <p className="text-xs text-slate-400">{line.description}</p>
                </div>
                <span className="text-xs font-mono px-2.5 py-1 rounded bg-slate-950 border border-slate-800 text-cyan-400">
                  {line.line_id}
                </span>
              </div>

              <div className="flex flex-col xl:flex-row items-stretch gap-1">
                {lineMachines.map((m, idx) => {
                  const isSel = selected?.machine_id === m.machine_id;
                  return (
                    <React.Fragment key={m.machine_id}>
                      <button
                        onClick={() => {
                          setSelectedId(m.machine_id);
                          setSaveMsg(null);
                          setEditing(false);
                        }}
                        className={`flex-1 min-w-0 text-left rounded-xl p-4 border transition-all ${
                          isSel
                            ? 'bg-slate-950 border-cyan-500 ring-1 ring-cyan-500/40'
                            : 'bg-slate-950/70 border-slate-800 hover:border-slate-700'
                        }`}
                      >
                        <div className="flex items-center justify-between mb-2">
                          <span className="font-mono font-bold text-slate-100 flex items-center gap-1.5">
                            <Cpu className="w-4 h-4 text-cyan-400" />
                            {m.machine_id}
                          </span>
                          <StatusBadge value={m.status} />
                        </div>
                        <div className="text-sm font-medium text-slate-200 truncate">{m.name}</div>

                        <div className="flex items-center gap-3 mt-3">
                          <svg viewBox="0 0 80 80" width="76" role="img" aria-label={`Health ${m.health_score}%`}>
                            <circle cx="40" cy="40" r="34" fill="none" stroke="#1e293b" strokeWidth="6"/>
                            <circle cx="40" cy="40" r="34" fill="none" pathLength="100" transform="rotate(-90 40 40)"
                              stroke={m.health_score < 55 ? '#fb7185' : m.health_score < 75 ? '#fbbf24' : '#34d399'}
                              strokeWidth="6" strokeLinecap="round" strokeDasharray={`${m.health_score} 100`} className="motion-safe:transition-all"/>
                            <text x="40" y="40" textAnchor="middle" fontSize="15" fontWeight="600" fill="white">{+m.health_score.toFixed(1)}%</text>
                            <text x="40" y="53" textAnchor="middle" fontSize="9" fill="#94a3b8">HEALTH</text>
                          </svg>
                          <div className="text-xs text-slate-400">Simulator risk
                            <div className="text-base text-slate-100 tabular-nums">{(m.failure_probability * 100).toFixed(1)}%</div>
                            {m.scheduled_pm_requested && <div className="text-sky-300">PM queued</div>}
                          </div>
                        </div>

                        <div className="mt-3 grid grid-cols-2 gap-2 text-[11px] text-slate-400">
                          <div>Job: <span className="text-slate-200 font-mono">{m.current_job || 'None'}</span></div>
                          <div>Progress: <span className="text-slate-200 font-mono">{m.current_job_progress_pct}%</span></div>
                          <div>Downtime: <span className="text-slate-200 font-mono">{m.total_downtime_hr}h</span></div>
                          <div>Units: <span className="text-slate-200 font-mono">{m.units_processed}</span></div>
                        </div>

                        {(m.active_alerts.length > 0 || m.safety_lockout) && (
                          <div className="mt-2.5 px-2 py-1 rounded bg-rose-500/10 border border-rose-500/30 text-[11px] text-rose-300 flex items-center gap-1.5">
                            <AlertTriangle className="w-3.5 h-3.5 shrink-0" />
                            <span className="truncate">{m.safety_lockout_reason || m.active_alerts[0]}</span>
                          </div>
                        )}
                      </button>
                      {idx < lineMachines.length - 1 && (
                        <Flow pair={[m, lineMachines[idx+1]]} />
                      )}
                    </React.Fragment>
                  );
                })}
              </div>
            </div>
          );
        })}
      </div>

      {selected && (
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          <div className="lg:col-span-2 bg-slate-900 border border-slate-800 rounded-xl p-5 space-y-4">
            <div className="flex items-center justify-between">
              <div>
                <h3 className="text-lg font-semibold text-slate-100">{selected.name} ({selected.machine_id})</h3>
                <p className="text-xs text-slate-400">
                  Line: {selected.production_line} · Stage: {selected.stage} · Breakdowns: {selected.breakdown_count}
                </p>
              </div>
              <button
                onClick={startEdit}
                className="px-3 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 text-xs text-slate-200 flex items-center gap-1.5"
              >
                <Edit3 className="w-3.5 h-3.5" /> Edit Config
              </button>
            </div>

            {saveMsg && <div className="text-xs text-emerald-400">{saveMsg}</div>}

            {editing && (
              <form onSubmit={handleSave} className="p-4 rounded-lg bg-slate-950 border border-slate-800 grid grid-cols-1 md:grid-cols-3 gap-3">
                <div>
                  <label className="block text-[11px] text-slate-400 mb-1">Machine Name</label>
                  <input
                    value={editForm.name}
                    onChange={(e) => setEditForm({ ...editForm, name: e.target.value })}
                    className="w-full bg-slate-900 border border-slate-700 rounded px-2.5 py-1.5 text-xs"
                  />
                </div>
                <div>
                  <label className="block text-[11px] text-slate-400 mb-1">Capacity (units/hr)</label>
                  <input
                    type="number"
                    step="0.5"
                    value={editForm.production_capacity_units_per_hr}
                    onChange={(e) => setEditForm({ ...editForm, production_capacity_units_per_hr: Number(e.target.value) })}
                    className="w-full bg-slate-900 border border-slate-700 rounded px-2.5 py-1.5 text-xs"
                  />
                </div>
                <div>
                  <label className="block text-[11px] text-slate-400 mb-1">Cycle Time (min/unit)</label>
                  <input
                    type="number"
                    step="0.1"
                    value={editForm.base_processing_time_min_per_unit}
                    onChange={(e) => setEditForm({ ...editForm, base_processing_time_min_per_unit: Number(e.target.value) })}
                    className="w-full bg-slate-900 border border-slate-700 rounded px-2.5 py-1.5 text-xs"
                  />
                </div>
                <div className="md:col-span-3 flex justify-end gap-2">
                  <button type="button" onClick={() => setEditing(false)} className="px-3 py-1 rounded text-xs bg-slate-800 text-slate-300">Cancel</button>
                  <button type="submit" className="px-3 py-1 rounded text-xs bg-cyan-600 text-white flex items-center gap-1"><Save className="w-3.5 h-3.5" /> Save</button>
                </div>
              </form>
            )}

            <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-xs">
              <div className="p-3 rounded-lg bg-slate-950 border border-slate-800">
                <div className="text-slate-400">Tool Wear (TWF)</div>
                <div className="text-base font-mono font-semibold text-slate-100 mt-0.5">{selected.operating_condition.tool_wear_min} min</div>
              </div>
              <div className="p-3 rounded-lg bg-slate-950 border border-slate-800">
                <div className="text-slate-400">Torque / Speed</div>
                <div className="text-base font-mono font-semibold text-slate-100 mt-0.5">{selected.operating_condition.torque_nm} Nm · {selected.operating_condition.rotational_speed_rpm} rpm</div>
              </div>
              <div className="p-3 rounded-lg bg-slate-950 border border-slate-800">
                <div className="text-slate-400">Power (PWF)</div>
                <div className="text-base font-mono font-semibold text-slate-100 mt-0.5">{selected.operating_condition.power_watts} W</div>
              </div>
              <div className="p-3 rounded-lg bg-slate-950 border border-slate-800">
                <div className="text-slate-400">Temp Δ (HDF)</div>
                <div className="text-base font-mono font-semibold text-slate-100 mt-0.5">{selected.operating_condition.temp_delta_k} K</div>
              </div>
            </div>

            {selected.ai4i && <div className="bg-slate-950 p-3 border border-slate-800 rounded-lg space-y-2">
              <ModelSummary check={selected.ai4i}/>
              <p className="text-[11px] text-slate-400">The decision tree checks sensor patterns separately from simulator risk. Explore test cases in Quality &amp; Maintenance.</p>
            </div>}

            <div>
              <h4 className="text-xs font-semibold text-slate-300 uppercase tracking-wider mb-2 flex items-center gap-1.5">
                <Wrench className="w-3.5 h-3.5 text-sky-400" /> Maintenance History
              </h4>
              <div className="space-y-1.5 max-h-40 overflow-y-auto text-xs">
                {selected.maintenance_history.length === 0 ? (
                  <div className="text-slate-500">No maintenance events recorded yet for {selected.machine_id}.</div>
                ) : (
                  selected.maintenance_history.map((mh: any, i: number) => (
                    <div key={i} className="p-2 rounded bg-slate-950 border border-slate-800 flex justify-between">
                      <span>
                        <span className="font-semibold text-sky-300">{mh.maintenance_type}</span> ({mh.failure_mode || 'PM'}) · {mh.notes}
                      </span>
                      <span className="font-mono text-slate-400">{mh.start_time_hr}h–{mh.end_time_hr}h (${mh.cost})</span>
                    </div>
                  ))
                )}
              </div>
            </div>
          </div>

          <div className="bg-slate-900 border border-slate-800 rounded-xl p-5">
            <h3 className="text-sm font-semibold text-slate-200 mb-3 flex items-center gap-1.5">
              <ShieldAlert className="w-4 h-4 text-cyan-400" /> {selected.machine_id} Event Log
            </h3>
            <div className="space-y-2 max-h-80 overflow-y-auto text-xs">
              {events
                .filter((e) => e.machine_id === selected.machine_id)
                .map((e, i) => (
                  <div key={i} className="p-2.5 rounded-lg bg-slate-950 border border-slate-800">
                    <div className="flex justify-between text-slate-400 mb-1">
                      <span className="font-mono text-cyan-400">{e.timestamp_hr}h</span>
                      <span className="font-mono">{e.event_type}</span>
                    </div>
                    <div className="text-slate-200">{e.message}</div>
                  </div>
                ))}
            </div>
          </div>
        </div>
      )}
    </div>
  );
};

function Flow({ pair }: { pair: Machine[] }) {
  const stopped = pair.some(m => m.safety_lockout || ['Safety Lockout', 'Breakdown', 'Under Maintenance'].includes(m.status));
  const degraded = pair.some(m => m.status === 'Degraded');
  const moving = !stopped && pair.some(m => m.current_job);
  const color = stopped ? '#fb7185' : degraded ? '#fbbf24' : moving ? '#34d399' : '#475569';
  return <svg viewBox="0 0 36 24" width="36" height="24" className="self-center rotate-90 xl:rotate-0 shrink-0" stroke={color}
      fill="none" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round" role="img" aria-label={stopped ? 'Stopped' : degraded ? 'Degraded' : moving ? 'Running' : 'Idle'}>
    <path d="M4 12H31" strokeOpacity=".27"/>
    <path d="M4 12H31" strokeDasharray="4 4" className={moving ? 'running-flow' : ''}/>
    <path d={stopped ? 'M31 5V19' : 'M25 6L32 12L25 18'}/>
  </svg>;
}

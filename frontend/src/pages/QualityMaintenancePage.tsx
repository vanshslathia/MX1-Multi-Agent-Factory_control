import { MaintenanceModel } from '../components/MaintenanceModel';
import type { Machine } from '../types/mx1';
import { useRun } from '../services/watch';
import React, { useEffect, useState } from 'react';
import { ShieldCheck, Users, Wrench } from 'lucide-react';
import { api } from '../services/api';
import { StatusBadge } from '../components/StatusBadge';

export const QualityMaintenancePage: React.FC = () => {
  const [qa, setQa] = useState<any>(null);
  const [maint, setMaint] = useState<any>(null);

  const run = useRun();
  useEffect(() => {
    Promise.all([api.getQuality(), api.getMaintenance()]).then(([q, m]) => {
      setQa(q);
      setMaint(m);
    });
  }, [run]);

  if (!qa || !maint) return <div className="text-slate-400 text-sm">Loading quality & maintenance telemetry...</div>;

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-100">Quality Control & Maintenance Operations</h1>
        <p className="text-sm text-slate-400">
          QA lot holds, defect inspections, AI4I machine health, preventive/corrective maintenance records, and shift technician rosters.
        </p>
      </div>

      <MaintenanceModel machines={maint.machines.map((m: Machine) => ({
        id: m.machine_id, reading: m.operating_condition, check: m.ai4i,
      }))}/>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Quality Section */}
        <div className="bg-slate-900 border border-slate-800 rounded-xl p-5 space-y-4">
          <div className="flex items-center justify-between">
            <h2 className="text-base font-semibold text-slate-100 flex items-center gap-2">
              <ShieldCheck className="w-5 h-5 text-emerald-400" /> Quality Assurance
            </h2>
            <span className="text-xs font-mono px-2.5 py-1 rounded bg-slate-950 border border-slate-800 text-amber-300">
              Defect Rate: {qa.defect_rate_pct}% ({qa.total_defective_units} units)
            </span>
          </div>

          <div>
            <div className="text-xs font-semibold text-slate-400 uppercase mb-2">Currently Held Lots ({qa.held_lots.length})</div>
            {qa.held_lots.length === 0 ? (
              <div className="text-xs text-slate-500 p-2.5 rounded bg-slate-950 border border-slate-800">
                No production lots currently held.
              </div>
            ) : (
              <div className="space-y-2 text-xs">
                {qa.held_lots.map((h: any) => (
                  <div key={h.order_id} className="p-2.5 rounded bg-amber-500/10 border border-amber-500/30 flex justify-between">
                    <span>{h.order_id} ({h.product_id})</span>
                    <span className="font-mono">{h.defective_qty}/{h.quantity} defects</span>
                  </div>
                ))}
              </div>
            )}
          </div>

          <div>
            <div className="text-xs font-semibold text-slate-400 uppercase mb-2">Recent Inspections</div>
            <div className="space-y-1.5 max-h-64 overflow-y-auto text-xs">
              {(qa.inspections || []).map((ins: any, i: number) => (
                <div key={i} className="p-2.5 rounded bg-slate-950 border border-slate-800 flex items-center justify-between">
                  <div>
                    <span className="font-mono text-cyan-400 mr-2">{ins.timestamp_hr}h</span>
                    <span className="font-semibold text-slate-200">{ins.order_id}</span>
                    <span className="text-slate-400 ml-2">via {ins.machine_id} · {ins.defective_qty}/{ins.inspected_qty} defects</span>
                  </div>
                  <StatusBadge value={ins.lot_status} />
                </div>
              ))}
            </div>
          </div>
        </div>

        {/* Maintenance Section */}
        <div className="bg-slate-900 border border-slate-800 rounded-xl p-5 space-y-4">
          <div className="flex items-center justify-between">
            <h2 className="text-base font-semibold text-slate-100 flex items-center gap-2">
              <Wrench className="w-5 h-5 text-sky-400" /> Reliability & Maintenance
            </h2>
            <span className="text-xs font-mono text-slate-400">
              {maint.maintenance_records.length} work orders completed
            </span>
          </div>

          <div className="grid grid-cols-5 gap-2 text-center text-xs">
            {(maint.machines || []).map((m: any) => (
              <div key={m.machine_id} className="p-2 rounded-lg bg-slate-950 border border-slate-800">
                <div className="font-mono font-bold text-slate-200">{m.machine_id}</div>
                <div className={`text-sm font-mono font-semibold mt-1 ${m.health_score < 55 ? 'text-rose-400' : 'text-emerald-400'}`}>
                  {m.health_score}%
                </div>
                <div className="text-[10px] text-slate-500">Wear {m.operating_condition.tool_wear_min}m</div>
              </div>
            ))}
          </div>

          <div>
            <div className="text-xs font-semibold text-slate-400 uppercase mb-2">Maintenance Log (PM & CM)</div>
            <div className="space-y-1.5 max-h-64 overflow-y-auto text-xs">
              {(maint.maintenance_records || []).map((mr: any, i: number) => (
                <div key={i} className="p-2.5 rounded bg-slate-950 border border-slate-800 flex items-center justify-between">
                  <div>
                    <span className="font-mono text-cyan-400 mr-2">{mr.start_time_hr}h–{mr.end_time_hr}h</span>
                    <span className="font-semibold text-slate-200">{mr.machine_id}</span>
                    <span className={`ml-2 px-1.5 py-0.5 rounded text-[10px] uppercase ${mr.maintenance_type === 'preventive' ? 'bg-sky-500/15 text-sky-300' : 'bg-rose-500/15 text-rose-300'}`}>
                      {mr.maintenance_type} {mr.failure_mode ? `(${mr.failure_mode})` : ''}
                    </span>
                  </div>
                  <span className="font-mono text-slate-300">${mr.cost}</span>
                </div>
              ))}
            </div>
          </div>
        </div>
      </div>

      <div className="bg-slate-900 border border-slate-800 rounded-xl p-5">
        <h2 className="text-sm font-semibold text-slate-200 mb-3 flex items-center gap-2">
          <Users className="w-4 h-4 text-cyan-400" /> Employee Shifts & Technical Roster (Synthetic)
        </h2>
        <div className="grid grid-cols-1 md:grid-cols-3 gap-4 text-xs">
          {(maint.shifts || []).map((sh: any) => (
            <div key={sh.shift_id} className="p-3 rounded-lg bg-slate-950 border border-slate-800 space-y-1">
              <div className="font-semibold text-slate-100">{sh.name}</div>
              <div className="text-slate-400">
                Operators: {sh.operators_available} · Maint Techs: {sh.maintenance_techs_available} · QA: {sh.qa_inspectors_available}
              </div>
              <div className="text-[11px] text-cyan-400 font-mono">Labor Multiplier: {sh.hourly_rate_multiplier}x</div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
};

import { useRun } from '../services/watch';
import React, { useEffect, useState } from 'react';
import { ArrowRightLeft, ClipboardList } from 'lucide-react';
import { api } from '../services/api';
import { Timeline, Schedule } from '../components/Timeline';
import { Order } from '../types/mx1';
import { StatusBadge } from '../components/StatusBadge';

export const ProductionPage: React.FC = () => {
  const [schedule, setSchedule] = useState<Schedule>();
  const [orders, setOrders] = useState<Order[]>([]);
  const [reschedules, setReschedules] = useState<any[]>([]);
  const [filterLine, setFilterLine] = useState<string>('ALL');

  const run = useRun();
  useEffect(() => {
    api.getOrders().then((d) => {
      if (d.timeline) setSchedule(d);
      setOrders(d.orders || []);
      setReschedules(d.reschedule_events || []);
    });
  }, [run]);

  const filtered = filterLine === 'ALL' ? orders : orders.filter((o) => o.assigned_line === filterLine);

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-slate-100">Production Management & Scheduling</h1>
          <p className="text-sm text-slate-400">{orders.length} production orders, due dates, line assignments, and dynamic rescheduling log.</p>
        </div>
        <div className="flex gap-2 text-xs">
          {['ALL', 'LINE-A', 'LINE-B'].map((l) => (
            <button
              key={l}
              onClick={() => setFilterLine(l)}
              className={`px-3 py-1.5 rounded-lg border ${
                filterLine === l
                  ? 'bg-cyan-500/20 border-cyan-500/50 text-cyan-300'
                  : 'bg-slate-900 border-slate-800 text-slate-400'
              }`}
            >
              {l}
            </button>
          ))}
        </div>
      </div>

      {schedule && <Timeline key={filterLine + run?.run_id} schedule={schedule} filter={filterLine}/>}
      <div className="bg-slate-900 border border-slate-800 rounded-xl overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="bg-slate-950 text-slate-400 border-b border-slate-800">
              <tr>
                <th className="px-4 py-3">Order ID</th>
                <th className="px-4 py-3">Product</th>
                <th className="px-4 py-3">Qty (Good/Req)</th>
                <th className="px-4 py-3">Priority</th>
                <th className="px-4 py-3">Line</th>
                <th className="px-4 py-3">Due / Dispatch</th>
                <th className="px-4 py-3">QA Lot</th>
                <th className="px-4 py-3">Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/70">
              {filtered.map((o) => (
                <tr key={o.order_id} className="hover:bg-slate-800/30">
                  <td className="px-4 py-2.5 font-mono font-semibold text-cyan-300">{o.order_id}</td>
                  <td className="px-4 py-2.5">
                    <div className="text-slate-100 font-medium">{o.product_name}</div>
                    <div className="text-[11px] text-slate-400">{o.product_id} · {o.customer}</div>
                  </td>
                  <td className="px-4 py-2.5 font-mono">
                    {o.good_qty}/{o.quantity}
                    {o.defective_qty > 0 && <span className="text-rose-400 ml-1">({o.defective_qty} {o.lot_status === 'Released' ? 'reworked' : 'defective'})</span>}
                  </td>
                  <td className="px-4 py-2.5"><StatusBadge value={o.priority} /></td>
                  <td className="px-4 py-2.5 font-mono">
                    {o.assigned_line}
                    {o.reschedule_count > 0 && (
                      <span className="ml-1.5 text-[10px] px-1.5 py-0.5 rounded bg-amber-500/15 text-amber-300">
                        rerouted
                      </span>
                    )}
                  </td>
                  <td className="px-4 py-2.5 font-mono text-slate-300">
                    Due {o.due_time_hr}h
                    {o.dispatched_at_hr !== null && (
                      <div className={`text-[11px] ${o.dispatched_at_hr <= o.due_time_hr ? 'text-emerald-400' : 'text-rose-400'}`}>
                        Out {o.dispatched_at_hr}h
                      </div>
                    )}
                  </td>
                  <td className="px-4 py-2.5"><StatusBadge value={o.lot_status} /></td>
                  <td className="px-4 py-2.5"><StatusBadge value={o.status} /></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      <div className="bg-slate-900 border border-slate-800 rounded-xl p-5">
        <h2 className="text-sm font-semibold text-slate-200 mb-3 flex items-center gap-2">
          <ArrowRightLeft className="w-4 h-4 text-cyan-400" /> Dynamic Rescheduling & Line-Balancing Events
        </h2>
        {reschedules.length === 0 ? (
          <div className="text-xs text-slate-500 flex items-center gap-2">
            <ClipboardList className="w-4 h-4" /> No line rerouting events occurred in this run.
          </div>
        ) : (
          <div className="space-y-2 text-xs">
            {reschedules.map((r, i) => (
              <div key={i} className="p-2.5 rounded-lg bg-slate-950 border border-slate-800 flex justify-between">
                <span>
                  <span className="font-mono text-cyan-400 mr-2">{r.timestamp_hr}h</span>
                  {r.message}
                </span>
                <span className="font-mono text-slate-400">{r.order_id}</span>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
};

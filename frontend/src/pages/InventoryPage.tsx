import { useRun } from '../services/watch';
import React, { useEffect, useState } from 'react';
import { AlertTriangle, Package, Truck } from 'lucide-react';
import { api } from '../services/api';
import { MaterialItem } from '../types/mx1';

export const InventoryPage: React.FC = () => {
  const [data, setData] = useState<any>(null);

  const run = useRun();
  useEffect(() => {
    api.getInventory().then(setData);
  }, [run]);

  if (!data) return <div className="text-slate-400 text-sm">Loading inventory & materials...</div>;

  const materials: MaterialItem[] = data.materials || [];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-slate-100">Inventory & Raw Materials</h1>
          <p className="text-sm text-slate-400">
            Real-time stock on hand, BOM reservations, reorder levels, and supplier purchase orders (negative inventory strictly blocked).
          </p>
        </div>
        <div className="flex gap-4 text-xs bg-slate-900 border border-slate-800 rounded-xl px-4 py-2.5">
          <div>Procurement: <span className="font-mono font-semibold text-cyan-400">${data.total_procurement_cost?.toLocaleString()}</span></div>
          <div>Holding: <span className="font-mono font-semibold text-amber-400">${data.total_holding_cost?.toLocaleString()}</span></div>
        </div>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
        {materials.map((m) => {
          const pct = Math.min(100, Math.round((m.available / Math.max(1, m.reorder_level * 2)) * 100));
          return (
            <div key={m.material_id} className="bg-slate-900 border border-slate-800 rounded-xl p-4 space-y-3">
              <div className="flex items-start justify-between">
                <div>
                  <div className="font-mono text-xs text-cyan-400">{m.material_id}</div>
                  <div className="font-semibold text-slate-100">{m.name}</div>
                </div>
                {m.below_reorder && (
                  <span className="px-2 py-0.5 rounded bg-amber-500/15 border border-amber-500/30 text-amber-300 text-[11px] flex items-center gap-1">
                    <AlertTriangle className="w-3 h-3" /> Low Stock
                  </span>
                )}
              </div>

              <div className="grid grid-cols-3 gap-2 text-xs bg-slate-950 rounded-lg p-2.5 border border-slate-800">
                <div>
                  <div className="text-slate-500">On Hand</div>
                  <div className="font-mono font-semibold text-slate-100">{m.on_hand} {m.unit}</div>
                </div>
                <div>
                  <div className="text-slate-500">Reserved</div>
                  <div className="font-mono font-semibold text-amber-300">{m.reserved}</div>
                </div>
                <div>
                  <div className="text-slate-500">Available</div>
                  <div className="font-mono font-semibold text-emerald-400">{m.available}</div>
                </div>
              </div>

              <div>
                <div className="flex justify-between text-[11px] text-slate-400 mb-1">
                  <span>Reorder Threshold: {m.reorder_level} {m.unit}</span>
                  <span>Consumed: {m.consumed_total}</span>
                </div>
                <div className="w-full h-1.5 rounded bg-slate-800 overflow-hidden">
                  <div
                    className={`h-full ${m.below_reorder ? 'bg-amber-500' : 'bg-emerald-500'}`}
                    style={{ width: `${pct}%` }}
                  />
                </div>
              </div>

              <div className="flex items-center justify-between text-[11px] text-slate-400 pt-1 border-t border-slate-800">
                <span>Shortages blocked: <span className="text-slate-200 font-mono">{m.shortage_events}</span></span>
                <span>Open POs: <span className="text-cyan-400 font-mono">{m.open_pos.length}</span></span>
              </div>
            </div>
          );
        })}
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="bg-slate-900 border border-slate-800 rounded-xl p-5">
          <h2 className="text-sm font-semibold text-slate-200 mb-3 flex items-center gap-2">
            <Truck className="w-4 h-4 text-cyan-400" /> Approved Suppliers & Lead Times
          </h2>
          <div className="space-y-2 text-xs">
            {(data.suppliers || []).map((s: any) => (
              <div key={s.supplier_id} className="p-3 rounded-lg bg-slate-950 border border-slate-800 flex justify-between items-center">
                <div>
                  <div className="font-semibold text-slate-100">{s.name} ({s.supplier_id})</div>
                  <div className="text-slate-400">Standard: {s.standard_lead_time_hr}h · Expedited: {s.expedited_lead_time_hr}h (+${s.expedite_surcharge})</div>
                </div>
                <span className="font-mono text-emerald-400">{Math.round(s.reliability * 100)}% rel.</span>
              </div>
            ))}
          </div>
        </div>

        <div className="bg-slate-900 border border-slate-800 rounded-xl p-5">
          <h2 className="text-sm font-semibold text-slate-200 mb-3 flex items-center gap-2">
            <Package className="w-4 h-4 text-amber-400" /> Replenishment & Shortage Events
          </h2>
          <div className="space-y-2 max-h-60 overflow-y-auto text-xs">
            {(data.shortage_events || []).map((ev: any, i: number) => (
              <div key={i} className="p-2.5 rounded-lg bg-slate-950 border border-slate-800">
                <span className="font-mono text-cyan-400 mr-2">{ev.timestamp_hr}h</span>
                <span className="text-slate-200">{ev.message}</span>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
};

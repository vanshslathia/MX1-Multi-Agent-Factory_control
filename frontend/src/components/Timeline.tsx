import { useState } from 'react';
import { Order, TimelineBlock } from '../types/mx1';

export interface Schedule {
  timeline: TimelineBlock[];
  orders: Order[];
  lines: {line_id: string; machine_ids: string[]}[];
  now: number;
  horizon: number;
}

const palette = {
  production: 'bg-cyan-400 text-slate-950',
  rerouted: 'bg-violet-400 text-slate-950',
  pm: 'bg-amber-300 text-slate-950',
  breakdown: 'bg-rose-400 text-slate-950',
};

export function Timeline({ schedule, filter }: { schedule: Schedule; filter: string }) {
  const [selected, setSelected] = useState('');
  const [zoom, setZoom] = useState(false);
  const { timeline, orders, lines, now, horizon } = schedule;
  const byId = new Map(orders.map(o => [o.order_id, o]));
  const scale = (hr: number) => (100 * hr / horizon) + '%';
  const key = (b: TimelineBlock) => b.machine_id + '-' + b.start;
  const active = timeline.find(b => key(b) === selected);
  const details = (b: TimelineBlock) => {
    const order = b.order_id ? byId.get(b.order_id) : null;
    const name = order ? order.order_id + (order.reschedule_count ? ' · rerouted' : '') + ' · due ' + order.due_time_hr + 'h'
      : b.kind === 'pm' ? 'Preventive maintenance' : 'Breakdown · ' + (b.failure_mode ?? 'repair');
    return [b.machine_id, name, b.start.toFixed(2) + 'h – ' + (b.end === null ? 'in progress' : b.end.toFixed(2) + 'h')].join(' · ');
  };
  const ticks = Array.from({ length: 9 }, (_, i) => +(horizon * i / 8).toFixed(2));
  return (
    <section className="bg-slate-900 border border-slate-800 rounded-xl p-4 sm:p-5 space-y-4 text-xs">
      <div className="flex items-center gap-3 flex-wrap">
        <h2 className="text-base font-semibold mr-auto">Production timeline</h2>
        {Object.entries(palette).map(([name, color]) => <span className="flex items-center gap-1.5 text-slate-300 capitalize" key={name}>
          <i className={'size-2.5 rounded-sm ' + color}/>{name === 'pm' ? 'PM' : name}
        </span>)}
        <button aria-pressed={zoom} onClick={() => setZoom(!zoom)} className="border border-slate-700 rounded-md px-3 py-1 text-cyan-300">{zoom ? 'Fit timeline' : 'Zoom 2×'}</button>
      </div>
      <div className="overflow-x-auto">
        <div className="pr-5" style={{ minWidth: zoom ? 1600 : 660 }}>
          <div className="relative ml-20 h-6 text-slate-400 font-mono text-[11px]">
            {ticks.map(t => <span key={t} style={{left: scale(t)}} className="absolute -translate-x-1/2">{t}h</span>)}
          </div>
          {lines.filter(l => filter === 'ALL' || filter === l.line_id).map(line => {
            const waiting = orders.filter(o => o.assigned_line === line.line_id && o.started_at_hr === null);
            return <div key={line.line_id} className="mb-3">
              <div className="flex gap-3 items-center mb-1.5">
                <strong className="text-slate-200">{line.line_id}</strong>
                <span className="text-slate-400">{waiting.filter(o => o.status === 'Queued').length} queued · {waiting.filter(o => o.status === 'Pending').length} upcoming</span>
              </div>
              {line.machine_ids.map(mid => <div key={mid} className="flex items-center py-0.5">
                <span className="w-20 pl-3 font-mono text-slate-400">{mid}</span>
                <div className="relative flex-1 bg-slate-950 rounded h-9">
                  {ticks.map(t => <i key={t} style={{left: scale(t)}} className="absolute inset-y-0 border-l border-slate-800"/>)}
                  {timeline.filter(b => b.machine_id === mid).map(b => {
                    const rerouted = b.order_id && byId.get(b.order_id)?.reschedule_count;
                    const label = b.order_id?.replace(/^ORD-10/, '') ?? (b.kind === 'pm' ? 'PM' : b.failure_mode);
                    const space = (zoom ? 1500 : 560) * ((b.end ?? now) - b.start) / horizon;
                    return <button key={key(b)} title={details(b)} aria-label={details(b)} aria-pressed={selected === key(b)}
                      onMouseEnter={() => setSelected(key(b))} onClick={() => setSelected(key(b))} onFocus={() => setSelected(key(b))}
                      style={{ left: scale(b.start), width: scale((b.end ?? now) - b.start) }}
                      className={`absolute inset-y-1 min-w-px overflow-hidden rounded-sm border-r border-slate-950 font-mono text-[10px] hover:brightness-125 focus:z-10 aria-pressed:ring-2 ring-white ${palette[rerouted ? 'rerouted' : b.kind]}`}>
                      {label && space >= label.length * 6 + 2 ? label : ''}
                    </button>;
                  })}
                  <i className="pointer-events-none absolute inset-y-0 border-l border-white/75" style={{ left: scale(now) }}/>
                </div>
              </div>)}
            </div>;
          })}
        </div>
      </div>
      <div className="rounded-lg bg-slate-950 px-3 py-2.5 text-slate-300">
        <b className="text-cyan-300 mr-3">Clock {now}h</b>
        {active ? details(active) : 'Select a block for details. Short labels show order suffixes. Unstarted orders appear below.'}
      </div>
    </section>
  );
}


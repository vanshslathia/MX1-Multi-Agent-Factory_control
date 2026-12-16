import React from 'react';

const STATUS_STYLES: Record<string, string> = {
  Running: 'bg-emerald-500/15 text-emerald-400 border-emerald-500/30',
  Idle: 'bg-slate-500/15 text-slate-300 border-slate-500/30',
  Degraded: 'bg-amber-500/15 text-amber-400 border-amber-500/30',
  'Under Maintenance': 'bg-sky-500/15 text-sky-400 border-sky-500/30',
  Breakdown: 'bg-rose-500/15 text-rose-400 border-rose-500/30',
  'Safety Lockout': 'bg-red-600/25 text-red-300 border-red-500/60 font-semibold',

  accepted: 'bg-emerald-500/15 text-emerald-400 border-emerald-500/30',
  rejected: 'bg-rose-500/15 text-rose-400 border-rose-500/30',

  Dispatched: 'bg-emerald-500/15 text-emerald-400 border-emerald-500/30',
  'Ready to Dispatch': 'bg-cyan-500/15 text-cyan-300 border-cyan-500/30',
  'In Progress': 'bg-blue-500/15 text-blue-300 border-blue-500/30',
  Queued: 'bg-slate-500/15 text-slate-300 border-slate-500/30',
  Pending: 'bg-slate-700/30 text-slate-400 border-slate-600/40',
  'Quality Hold': 'bg-amber-500/20 text-amber-300 border-amber-500/40',

  Held: 'bg-amber-500/20 text-amber-300 border-amber-500/40',
  Passed: 'bg-emerald-500/15 text-emerald-400 border-emerald-500/30',
  Released: 'bg-cyan-500/15 text-cyan-300 border-cyan-500/30',

  Urgent: 'bg-rose-500/20 text-rose-300 border-rose-500/40',
  High: 'bg-amber-500/15 text-amber-300 border-amber-500/30',
  Normal: 'bg-sky-500/15 text-sky-300 border-sky-500/30',
  Low: 'bg-slate-600/25 text-slate-300 border-slate-600/40',
};

export const StatusBadge: React.FC<{ value: string }> = ({ value }) => {
  const cls = STATUS_STYLES[value] || 'bg-slate-700/30 text-slate-300 border-slate-600/40';
  return (
    <span className={`inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-xs border ${cls}`}>
      <span className="w-1.5 h-1.5 rounded-full bg-current" />
      {value}
    </span>
  );
};

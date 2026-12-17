import React from 'react';
import {
  Menu,
  Activity,
  BarChart3,
  Bot,
  ClipboardEdit,
  Cpu,
  Factory,
  FlaskConical,
  History,
  LogOut,
  Package,
  ShieldCheck,
  ClipboardList,
} from 'lucide-react';
import { api } from "../services/api";
import { Watch } from "../services/watch";
import { User } from '../types/mx1';

export type PageKey =
  | 'client'
  | 'overview'
  | 'twin'
  | 'agents'
  | 'production'
  | 'inventory'
  | 'quality'
  | 'simlab'
  | 'comparison'
  | 'decisions';

const NAV_ITEMS: { key: PageKey; label: string; icon: React.ReactNode }[] = [
  { key: 'client', label: 'Client Data & AI Journey', icon: <ClipboardEdit className="w-4 h-4" /> },
  { key: 'overview', label: 'Executive Overview', icon: <Activity className="w-4 h-4" /> },
  { key: 'twin', label: 'Digital Twin', icon: <Cpu className="w-4 h-4" /> },
  { key: 'agents', label: 'AI Agent Control Room', icon: <Bot className="w-4 h-4" /> },
  { key: 'production', label: 'Production Management', icon: <ClipboardList className="w-4 h-4" /> },
  { key: 'inventory', label: 'Inventory & Materials', icon: <Package className="w-4 h-4" /> },
  { key: 'quality', label: 'Quality & Maintenance', icon: <ShieldCheck className="w-4 h-4" /> },
  { key: 'simlab', label: 'Simulation Lab', icon: <FlaskConical className="w-4 h-4" /> },
  { key: 'comparison', label: 'Performance Comparison', icon: <BarChart3 className="w-4 h-4" /> },
  { key: 'decisions', label: 'Decision History & Replay', icon: <History className="w-4 h-4" /> },
];

interface LayoutProps {
  activePage: PageKey;
  onSelectPage: (p: PageKey) => void;
  user: User;
  watch: Watch;
  onLogout: () => void;
  children: React.ReactNode;
}

export const Layout: React.FC<LayoutProps> = ({
  activePage,
  onSelectPage,
  user,
  watch,
  onLogout,
  children,
}) => {
  const { status: simStatus, playing, setPlaying } = watch;
  const [drawer, setDrawer] = React.useState(false);
  React.useEffect(() => { document.querySelector('main')?.scrollTo(0, 0); }, [activePage]);
  const violations = simStatus?.kpis.hard_constraint_violations;
  const modeLabel =
    simStatus?.mode === 'ollama_local' ? 'Ollama · Qwen3 4B' : simStatus?.mode === 'claude_live'
      ? 'Live Claude API'
      : simStatus?.mode === 'rule_based'
      ? 'Rule-Based Baseline'
      : 'AI Multi-Agent (Policy Fallback)';

  return (
    <div className="h-dvh overflow-hidden flex bg-slate-950 text-slate-100">
      {drawer && <button aria-label="Close navigation" onClick={() => setDrawer(false)} className="fixed inset-0 z-30 bg-black/50 lg:hidden" />}
      <aside className={`${drawer ? 'flex' : 'hidden'} fixed inset-y-0 left-0 z-40 lg:static lg:flex w-64 shrink-0 border-r border-slate-800 bg-slate-900 flex-col`}>
        <div className="p-4 border-b border-slate-800 flex items-center gap-3">
          <div className="w-9 h-9 rounded-lg bg-cyan-500/15 border border-cyan-500/40 flex items-center justify-center text-cyan-400">
            <Factory className="w-5 h-5" />
          </div>
          <div>
            <div className="font-bold tracking-tight text-slate-100 leading-tight">MX1 Control Tower</div>
            <div className="text-[11px] text-slate-400">Digital Twin · Multi-Agent</div>
          </div>
        </div>

        <nav className="flex-1 p-3 space-y-1 overflow-y-auto">
          {NAV_ITEMS.map((item) => {
            const active = activePage === item.key;
            return (
              <button
                key={item.key}
                onClick={() => { onSelectPage(item.key); setDrawer(false); }}
                className={`w-full flex items-center gap-2.5 px-3 py-2 rounded-lg text-sm transition-colors text-left ${
                  active
                    ? 'bg-cyan-500/15 text-cyan-300 border border-cyan-500/30 font-medium'
                    : 'text-slate-400 hover:text-slate-200 hover:bg-slate-800/60 border border-transparent'
                }`}
              >
                {item.icon}
                <span>{item.label}</span>
              </button>
            );
          })}
        </nav>

        <div className="p-3 border-t border-slate-800 space-y-3">
          {simStatus && (
            <div className="p-2.5 rounded-lg bg-slate-950/80 border border-slate-800 text-xs space-y-1">
              <div className="flex items-center justify-between text-slate-400">
                <span>{simStatus.preview ? 'Ready to start' : 'Active Run'}</span>
                <span className="font-mono text-cyan-400">Seed {simStatus.seed}</span>
              </div>
              <div className="text-slate-200 font-medium truncate">{modeLabel}</div>
              <div className="flex items-center justify-between text-slate-400">
                <span>Sim Clock</span>
                <span className="font-mono">
                  {simStatus.sim_time_hr}h / {simStatus.horizon_hours}h
                </span>
              </div>
              <div className="w-full h-1.5 rounded bg-slate-800 overflow-hidden">
                <div
                  className="h-full bg-cyan-500 transition-all"
                  style={{ width: `${Math.min(100, simStatus.progress_pct)}%` }}
                />
              </div>
            </div>
          )}

          <div className="flex items-center justify-between px-1">
            <div className="min-w-0">
              <div className="text-xs font-medium text-slate-200 truncate">{user.full_name}</div>
              <div className="text-[11px] text-slate-400 truncate">{user.role}</div>
            </div>
            <button
              onClick={onLogout}
              title="Sign out"
              className="p-1.5 rounded-lg text-slate-400 hover:text-rose-400 hover:bg-slate-800"
            >
              <LogOut className="w-4 h-4" />
            </button>
          </div>
        </div>
      </aside>

      <main className="flex-1 min-w-0 overflow-y-auto">
        <header className="sticky top-0 z-20 bg-slate-950/95 backdrop-blur border-b border-slate-800">
          <div className="max-w-7xl mx-auto px-4 sm:px-6 py-3 flex flex-wrap items-center gap-x-5 gap-y-2 text-xs text-slate-300 tabular-nums">
            <button className="lg:hidden" aria-label="Open navigation" onClick={() => setDrawer(true)}><Menu size={20}/></button>
            {simStatus && <>
              <span className={`inline-flex items-center gap-1.5 rounded-full px-3 py-1.5 border ${violations ? 'text-rose-300 bg-rose-500/10 border-rose-500/30' : 'text-emerald-300 bg-emerald-500/10 border-emerald-500/30'}`}>
                <ShieldCheck size={15}/> Safety &amp; Quality Shield: {violations} Violations
              </span>
              <span className="text-xs text-cyan-300">Synthetic demo</span>
              <button onClick={() => onSelectPage('quality')} className={simStatus.active_breakdowns.length ? 'text-rose-300' : ''} title={simStatus.active_breakdowns.join(', ')}>
                Active breakdowns · {simStatus.active_breakdowns.length}</button>
              <button onClick={() => onSelectPage('quality')} className={simStatus.held_lots.length ? 'text-amber-300' : ''} title={simStatus.held_lots.join(', ')}>
                Held lots · {simStatus.held_lots.length}</button>
              <span className="ml-auto flex items-center gap-2 text-cyan-300 font-mono">
                <span className={`size-2 rounded-full ${playing ? 'bg-emerald-400 motion-safe:animate-pulse' : 'bg-slate-500'}`} />
                {simStatus.sim_time_hr}h / {simStatus.horizon_hours}h
                {playing && <button onClick={() => setPlaying(false)} className="rounded bg-cyan-900 px-2 py-1">Stop Auto-Play</button>}
              </span>
            </>}
          </div>
          {watch.error && <div role="alert" className="text-xs px-6 pb-2 text-rose-300">{watch.error} <button className="underline" onClick={() => watch.execute(api.getSimStatus)}>Refresh status</button></div>}
        </header>
        <div key={activePage} className="max-w-7xl mx-auto p-4 sm:p-6">{children}</div>
      </main>
    </div>
  );
};

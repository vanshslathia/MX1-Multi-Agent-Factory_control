import { useEffect, useState } from 'react';
import { Cpu, RefreshCw } from 'lucide-react';
import { api } from '../services/api';

type LocalModel = {available: boolean; model: string; blocker?: string; digest?: string};

export function ProviderStatus({mode, busy}: {mode: string; busy: boolean}) {
  const [info, setInfo] = useState<LocalModel>();
  const [refresh, setRefresh] = useState(0);
  const [seconds, setSeconds] = useState(0);
  useEffect(() => {
    if (mode !== 'ollama_local') return;
    let active = true;
    setInfo(undefined);
    api.getOllama().then(data => {if (active) setInfo(data)})
      .catch(e => {if (active) setInfo({available:false, model:'qwen3:4b', blocker:e.message})});
    return () => {active = false};
  }, [mode, refresh]);
  useEffect(() => {
    if (mode !== 'ollama_local' || !busy) return;
    setSeconds(0);
    const timer = window.setInterval(() => setSeconds(v => v + 1), 1000);
    return () => window.clearInterval(timer);
  }, [mode, busy]);

  if (mode === 'claude_live') return <p className="text-xs text-amber-300">
    Claude uses an external API and may incur charges. For local inference choose Ollama.
  </p>;
  if (mode !== 'ollama_local') return null;
  return <section aria-label="Local model" className="w-full rounded-xl border border-cyan-800/70 bg-cyan-950/30 p-3 space-y-2 text-xs">
    <div className="flex flex-wrap items-center gap-2 text-cyan-200">
      <Cpu size={16}/><strong>Qwen3 4B · Ollama</strong>
      <span className={info?.available ? 'text-emerald-300' : 'text-amber-300'} aria-live="polite">
        {!info ? 'Checking local server…' : info.available ? 'Installed locally' : 'Unavailable'}
      </span>
      {info?.digest && <span className="font-mono text-slate-400" title={info.digest}>{info.digest.slice(0, 10)}</span>}
      <button type="button" onClick={() => setRefresh(n => n+1)} disabled={busy || !info}
        className="ml-auto inline-flex items-center gap-1 text-cyan-300 disabled:opacity-50">
        <RefreshCw size={12}/> Check again
      </button>
    </div>
    {info?.blocker && <p className="text-amber-200">{info.blocker}</p>}
    <p className="text-slate-300">Specialists vote on eligible actions. Qwen reviews their votes as Coordinator.
      The simulator checks every approved action. No cloud calls or automatic fallback.</p>
    <p className="text-cyan-200">{busy ? 'Working locally · ' + seconds + 's elapsed. Keep this window open.' :
      'The first request loads the model. A 48-hour run can take several minutes.'}</p>
  </section>;
}

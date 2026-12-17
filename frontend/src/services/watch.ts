import { createContext, useCallback, useContext, useEffect, useRef, useState } from 'react';
import { SimulationStatus } from '../types/mx1';
import { api } from './api';

export const RunContext = createContext<SimulationStatus | null>(null);
export const useRun = () => useContext(RunContext);

export function useWatch() {
  const [status, setStatus] = useState<SimulationStatus | null>(null);
  const [playing, setPlaying] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const working = useRef(false);
  const execute = useCallback(async (request: () => Promise<SimulationStatus>) => {
    if (working.current) return;
    working.current = true;
    setBusy(true);
    setError('');
    try {
      const result = await request();
      setStatus(result);
      if (result.completed || result.paused) setPlaying(false);
    } catch (e) {
      setPlaying(false);
      setError(e instanceof Error ? e.message : 'Simulation request failed');
    } finally {
      working.current = false;
      setBusy(false);
    }
  }, []);

  // Other tabs signed into this account can change its plant.
  useEffect(() => {
    if (!status || playing || busy || !Array.isArray(status.active_breakdowns)) return;
    let active = true;
    const poll = async () => {
      try {
        const next: SimulationStatus = await api.getSimStatus();
        if (active && !working.current && JSON.stringify(status) !== JSON.stringify(next)) setStatus(next);
      } catch (e) {
        if (active) setError(e instanceof Error ? e.message : 'Status refresh failed');
      }
    };
    const timer = window.setInterval(poll, 5000);
    return () => { active = false; clearInterval(timer); };
  }, [status, playing, busy]);

  const runId = status?.run_id;
  useEffect(() => {
    if (!playing || !runId) return;
    const timer = window.setInterval(() => execute(() => api.stepSim(1, runId)), 1000);
    return () => window.clearInterval(timer);
  }, [playing, runId, execute]);
  return { status, setStatus, playing, setPlaying, busy, execute, error };
}

export type Watch = ReturnType<typeof useWatch>;


import type { Ai4iCheck, Ai4iEvidence, Ai4iSensors } from '../types/mx1';

const TOKEN_KEY = 'mx1_auth_token';

export function getToken(): string | null {
  return localStorage.getItem(TOKEN_KEY);
}

export function setToken(token: string): void {
  localStorage.setItem(TOKEN_KEY, token);
}

export function clearToken(): void {
  localStorage.removeItem(TOKEN_KEY);
}

async function apiRequest<T>(path: string, options: RequestInit = {}): Promise<T> {
  const token = getToken();
  const headers: Record<string, string> = {
    'Content-Type': 'application/json',
    ...(options.headers as Record<string, string> || {}),
  };
  if (token) {
    headers['Authorization'] = `Bearer ${token}`;
  }
  const res = await fetch(path, { ...options, headers });
  if (res.status === 401) {
    clearToken();
    throw new Error('Unauthorized — please sign in again');
  }
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }));
    if (res.status === 405) {
      throw new Error(
        'Backend server returned 405 Method Not Allowed — an older backend process may still be running. Restart uvicorn (uvicorn app.main:app --port 8000 --reload) and refresh.'
      );
    }
    if (Array.isArray(err.detail)) throw new Error(err.detail.map((e: any) => e.loc.slice(1).join('.') + ' — ' + e.msg).join(' · '));
    throw new Error(err.detail || `Request failed (${res.status})`);
  }
  return res.json();
}

export interface Benchmark {
  evaluation_id: string;
  completed_at: string;
  num_seeds: number;
  start_seed: number;
  horizon_hours: number;
  difficulty?: string;
  ai_mode: string;
}

export function providerLabel(mode?: string) {
  if (mode === 'ollama_local') return 'Ollama · Qwen3 4B';
  if (mode === 'claude_live') return 'Claude API';
  if (mode === 'rule_based') return 'FIFO';
  return 'Local policy';
}

export function benchmarkLabel(b: Benchmark) {
  return [b.horizon_hours === 720 ? '30 days · 720h' : b.horizon_hours + 'h', b.num_seeds + ' pairs', b.difficulty ?? 'reference',
    providerLabel(b.ai_mode), new Date(b.completed_at).toLocaleString(), b.evaluation_id.slice(5, 11)].join(' · ');
}

export const api = {
  login: (email: string, password: string) =>
    apiRequest<{ access_token: string; user: any }>('/api/auth/login', {
      method: 'POST',
      body: JSON.stringify({ email, password }),
    }),
  register: (email: string, full_name: string, password: string) =>
    apiRequest<{ access_token: string; user: any }>('/api/auth/register', {
      method: 'POST',
      body: JSON.stringify({ email, full_name, password }),
    }),
  me: () => apiRequest<any>('/api/auth/me'),
  logout: () => apiRequest<any>('/api/auth/logout', { method: 'POST' }),

  getOverview: () => apiRequest<any>('/api/factory/overview'),
  getMachines: () => apiRequest<any>('/api/factory/machines'),
  updateMachine: (machineId: string, body: any) =>
    apiRequest<any>(`/api/factory/machines/${machineId}`, {
      method: 'PUT',
      body: JSON.stringify(body),
    }),
  getLines: () => apiRequest<any>('/api/factory/lines'),
  getOrders: () => apiRequest<any>('/api/factory/orders'),
  getInventory: () => apiRequest<any>('/api/factory/inventory'),
  getQuality: () => apiRequest<any>('/api/factory/quality'),
  ai4iEvidence: () => apiRequest<Ai4iEvidence>('/api/maintenance/ai4i'),
  checkSensors: (reading: Ai4iSensors) => apiRequest<Ai4iCheck>('/api/maintenance/ai4i/check', {
    method: 'POST', body: JSON.stringify(reading),
  }),
  getMaintenance: () => apiRequest<any>('/api/factory/maintenance'),

  getAgents: () => apiRequest<any>('/api/agents'),
  getAgentActivity: () => apiRequest<any>('/api/agents/activity'),

  getOllama: () => apiRequest<{available:boolean; model:string; blocker?:string; digest?:string}>('/api/simulation/ollama'),
  getSimStatus: () => apiRequest<any>('/api/simulation/status'),
  startSim: (body: { seed: number; mode: string; horizon_hours: number; auto_run: boolean }) =>
    apiRequest<any>('/api/simulation/start', {
      method: 'POST',
      body: JSON.stringify(body),
    }),
  disrupt: (run_id: string, kind: 'm2_spike' | 'rush_order' | 'po_delay', po_id?: string) =>
    apiRequest<any>('/api/simulation/disrupt', { method: 'POST', body: JSON.stringify({ run_id, kind, po_id }) }),
  stepSim: (hours: number, run_id?: string) =>
    apiRequest<any>('/api/simulation/step', {
      method: 'POST',
      body: JSON.stringify({ hours, run_id }),
    }),
  pauseSim: () => apiRequest<any>('/api/simulation/pause', { method: 'POST' }),
  resumeSim: () => apiRequest<any>('/api/simulation/resume', { method: 'POST' }),
  resetSim: (seed: number, mode: string) =>
    apiRequest<any>(`/api/simulation/reset?seed=${seed}&mode=${encodeURIComponent(mode)}`, {
      method: 'POST',
    }),

  startEvaluation: (body: { num_seeds: number; start_seed: number; horizon_hours: number; ai_mode: string; difficulty?: string }) =>
    apiRequest<any>('/api/simulation/evaluate', {
      method: 'POST',
      body: JSON.stringify(body),
    }),
  getEvalProgress: () => apiRequest<any>('/api/simulation/evaluate/status'),
  getBenchmarks: () => apiRequest<Benchmark[]>('/api/simulation/benchmarks'),
  getQwenExample: () => apiRequest<Benchmark>('/api/simulation/ollama/example'),
  getHoldout: () => apiRequest<any>('/api/simulation/holdout'),
  getEvalResults: (id = '') => apiRequest<any>('/api/simulation/results' + (id ? '?evaluation_id=' + encodeURIComponent(id) : '')),

  getDecisions: (params: { run_id?: string; agent_name?: string; decision_status?: string } = {}) => {
    const qs = new URLSearchParams();
    if (params.run_id) qs.set('run_id', params.run_id);
    if (params.agent_name) qs.set('agent_name', params.agent_name);
    if (params.decision_status) qs.set('decision_status', params.decision_status);
    const suffix = qs.toString() ? `?${qs.toString()}` : '';
    return apiRequest<any>(`/api/decisions${suffix}`);
  },
  getReplay: (runId: string) => apiRequest<any>(`/api/simulation/${encodeURIComponent(runId)}/replay`),

  importFile: (kind: 'orders' | 'inventory', file: File) =>
    apiRequest<{ rows: any[] }>(`/api/client/import/${kind}?extension=${file.name.split('.').pop()?.toLowerCase()}`, {
      method: 'POST', headers: { 'Content-Type': 'application/octet-stream' }, body: file,
    }),
  getClientConfig: () => apiRequest<any>('/api/client/config'),
  saveClientConfig: (body: any) =>
    apiRequest<any>('/api/client/config', {
      method: 'PUT',
      body: JSON.stringify(body),
    }),
  loadClientPreset: (presetName: 'clean_client_starter' | 'full_synthetic_demo') =>
    apiRequest<any>(`/api/client/preset/${presetName}`, { method: 'POST' }),
  analyseClientFactory: () =>
    apiRequest<any>('/api/client/analyse', { method: 'POST' }),
  runClientDigitalTwin: (body: { seed: number; horizon_hours: number; ai_mode: string }) =>
    apiRequest<any>('/api/client/run', {
      method: 'POST',
      body: JSON.stringify(body),
    }),
};

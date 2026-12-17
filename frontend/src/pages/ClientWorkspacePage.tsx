import { ProviderStatus } from '../components/ProviderStatus';
import React, { useEffect, useState } from 'react';
import {
  AlertTriangle,
  ArrowRight,
  Bot,
  CheckCircle2,
  ClipboardEdit,
  Cpu,
  Layers,
  Package,
  Play,
  Plus,
  RotateCcw,
  ShieldAlert,
  Sparkles,
  Trash2,
} from 'lucide-react';
import {
  ResponsiveContainer,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  Legend,
} from 'recharts';
import { MaintenanceModel, ModelBadge } from '../components/MaintenanceModel';
import { ClientRuns, download, useClientRuns } from '../components/ClientRuns';
import { api } from '../services/api';
import { SimulationStatus } from '../types/mx1';
import { PageKey } from '../components/Layout';
import { StatusBadge } from '../components/StatusBadge';

interface ClientWorkspacePageProps {
  userId: number;
  onSimulationUpdated: (status: SimulationStatus) => void;
  onNavigate: (page: PageKey) => void;
}

export const ClientWorkspacePage: React.FC<ClientWorkspacePageProps> = ({
  userId,
  onSimulationUpdated,
  onNavigate,
}) => {
  const [sharedDemo, setSharedDemo] = useState(false);
  const runs = useClientRuns(userId, sharedDemo);
  const [scenario, setScenario] = useState('');
  const [importNote, setImportNote] = useState('');
  const [step, setStep] = useState<1 | 2 | 3>(1);
  const [dataTab, setDataTab] = useState<'orders' | 'machines' | 'inventory' | 'quality'>('orders');
  const [config, loadConfig] = useState<any>(null);
  const [analysis, setAnalysis] = useState<any>(null);
  const [runResult, setRunResult] = useState<any>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [provider, setProvider] = useState('ai_multi_agent');
  const [seed, setSeed] = useState(42);
  const [horizonHours, setHorizonHours] = useState(48);

  const [newOrder, setNewOrder] = useState({
    order_id: 'ORD-C01',
    product_id: 'PRD-AX100',
    quantity: '20',
    priority: 'Urgent',
    assigned_line: 'LINE-A',
    arrival_time_hr: 0,
    due_time_hr: '8',
    customer: 'Client Priority Account',
  });

  const [newQaAlert, setNewQaAlert] = useState({
    machine_id: 'M2',
    observed_defect_pct: '8',
    notes: 'Surface finish defects spotted by shift QA',
  });

  useEffect(() => {
    api
      .getClientConfig()
      .then((c) => {
        loadConfig(c);
        setSharedDemo(c.shared_demo);
        if (!c.shared_demo) {
          setNewOrder(prev => ({ ...prev, order_id: '', customer: '', quantity: '', due_time_hr: '', priority: 'Normal' }));
          setNewQaAlert({ machine_id: 'M1', observed_defect_pct: '', notes: '' });
        }
        if (c.products?.length) {
          setNewOrder((prev) => ({ ...prev, product_id: c.products[0].product_id }));
        }
      })
      .catch((e) => setError(e.message));
  }, []);

  if (!config) {
    return <div className="text-slate-400 text-sm">{error || 'Loading client factory workspace...'}</div>;
  }

  function setConfig(next: any) {
    loadConfig(next);
    setAnalysis(null);
    setRunResult(null);
  }

  async function importRows(kind: 'orders' | 'inventory', file: File) {
    setBusy(true);
    setImportNote('');
    setError(null);
    try {
      if (file.size > 2097152 || !/\.(csv|xlsx)$/i.test(file.name)) throw new Error('Choose a CSV or XLSX file up to 2 MB.');
      const { rows } = await api.importFile(kind, file);
      const patches = new Map(rows.map(r => [r.material_id, r]));
      loadConfig((old: any) => kind === 'orders' ? { ...old, orders: rows } : {
        ...old, materials: old.materials.map((m: any) => ({ ...m, ...patches.get(m.material_id) })),
      });
      setAnalysis(null);
      setRunResult(null);
      setDataTab(kind);
      setImportNote(`${file.name} · ${rows.length} rows loaded. Review below before saving.`);
    } catch (e: any) { setError(e.message); }
    finally { setBusy(false); }
  }

  const handleLoadPreset = async (preset: 'clean_client_starter' | 'full_synthetic_demo') => {
    setBusy(true);
    setError(null);
    try {
      const updated = await api.loadClientPreset(preset);
      loadConfig(updated);
      setImportNote("");
      setScenario("");
      setAnalysis(null);
      setRunResult(null);
      setStep(1);
    } catch (e: any) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  };

  const handleSaveAndAnalyse = async () => {
    setBusy(true);
    setError(null);
    try {
      const saved = await api.saveClientConfig({
        company_name: config.company_name,
        defect_hold_threshold_pct: Number(config.defect_hold_threshold_pct),
        initial_quality_alerts: config.initial_quality_alerts || [],
        machines: config.machines,
        materials: config.materials,
        products: config.products,
        orders: config.orders,
      });
      loadConfig(saved);
      setRunResult(null);
      const diag = await api.analyseClientFactory();
      setAnalysis(diag);
      setStep(2);
    } catch (e: any) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  };

  const handleRunSimulation = async () => {
    setBusy(true);
    setError(null);
    try {
      const res = await api.runClientDigitalTwin({
        seed,
        horizon_hours: horizonHours,
        ai_mode: provider,
      });
      runs.record(res, config.company_name, scenario);
      setRunResult(res);
      setScenario('');
      if (res.active_run) {
        onSimulationUpdated(res.active_run);
      }
      setStep(3);
    } catch (e: any) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  };

  const addOrder = (e: React.FormEvent) => {
    e.preventDefault();
    if (!newOrder.order_id.trim() || !newOrder.customer.trim()) {
      setError('Enter an order ID and customer name.');
      return;
    }
    if (config.orders.some((o: any) => o.order_id === newOrder.order_id.trim())) {
      setError(`Order ID '${newOrder.order_id}' already exists.`);
      return;
    }
    setError(null);
    setConfig({
      ...config,
      orders: [...config.orders, { ...newOrder, order_id: newOrder.order_id.trim(),
        quantity: Number(newOrder.quantity), due_time_hr: Number(newOrder.due_time_hr) }],
    });
    if (!sharedDemo) {
      setNewOrder({ ...newOrder, order_id: '', customer: '', quantity: '', due_time_hr: '' });
      return;
    }
    const nextNum = config.orders.length + 2;
    setNewOrder({ ...newOrder, order_id: `ORD-C${String(nextNum).padStart(2, '0')}` });
  };

  const removeOrder = (orderId: string) => {
    setConfig({
      ...config,
      orders: config.orders.filter((o: any) => o.order_id !== orderId),
    });
  };

  const updateOrderField = (idx: number, field: string, value: any) => {
    const next = [...config.orders];
    next[idx] = { ...next[idx], [field]: value };
    setConfig({ ...config, orders: next });
  };

  const updateMachineField = (idx: number, field: string, value: any) => {
    const next = [...config.machines];
    next[idx] = { ...next[idx], [field]: value };
    setConfig({ ...config, machines: next });
  };

  const updateMaterialField = (idx: number, field: string, value: any) => {
    const next = [...config.materials];
    next[idx] = { ...next[idx], [field]: value };
    setConfig({ ...config, materials: next });
  };

  const updateProductField = (idx: number, field: string, value: any) => {
    const next = [...config.products];
    next[idx] = { ...next[idx], [field]: value };
    setConfig({ ...config, products: next });
  };

  const updateBomQty = (prodIdx: number, matId: string, qty: number) => {
    const nextProds = [...config.products];
    const prod = { ...nextProds[prodIdx] };
    const existing = prod.bom.find((b: any) => b.material_id === matId);
    if (qty <= 0) {
      prod.bom = prod.bom.filter((b: any) => b.material_id !== matId);
    } else if (existing) {
      prod.bom = prod.bom.map((b: any) => (b.material_id === matId ? { ...b, qty_per_unit: qty } : b));
    } else {
      prod.bom = [...prod.bom, { material_id: matId, qty_per_unit: qty }];
    }
    nextProds[prodIdx] = prod;
    setConfig({ ...config, products: nextProds });
  };

  const addQaAlert = () => {
    const rate = Number(newQaAlert.observed_defect_pct);
    if (newQaAlert.observed_defect_pct === '' || rate < 0 || rate > 50) {
      setError('Enter a defect rate between 0 and 50%.');
      return;
    }
    setError(null);
    setConfig({
      ...config,
      initial_quality_alerts: [...(config.initial_quality_alerts || []), { ...newQaAlert, observed_defect_pct: rate }],
    });
  };

  const costCompareData = runResult
    ? [
        {
          name: 'Maintenance',
          AI: runResult.ai_kpis.cost_breakdown.maintenance_cost,
          Baseline: runResult.baseline_kpis.cost_breakdown.maintenance_cost,
        },
        {
          name: 'Downtime',
          AI: runResult.ai_kpis.cost_breakdown.breakdown_downtime_cost,
          Baseline: runResult.baseline_kpis.cost_breakdown.breakdown_downtime_cost,
        },
        {
          name: 'Scrap/Rwk',
          AI: runResult.ai_kpis.cost_breakdown.scrap_and_rework_cost,
          Baseline: runResult.baseline_kpis.cost_breakdown.scrap_and_rework_cost,
        },
        {
          name: 'Procurement',
          AI: runResult.ai_kpis.cost_breakdown.material_procurement_cost,
          Baseline: runResult.baseline_kpis.cost_breakdown.material_procurement_cost,
        },
        {
          name: 'Late Penalty',
          AI: runResult.ai_kpis.cost_breakdown.late_delivery_penalty,
          Baseline: runResult.baseline_kpis.cost_breakdown.late_delivery_penalty,
        },
      ]
    : [];

  return (
    <div className="space-y-6">
      {/* Header & Journey Stepper */}
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-100">Client Factory Onboarding & AI Control Journey</h1>
          <p className="text-sm text-slate-400">
            Enter your factory’s live orders, machines, inventory, BOM, and quality data → Run AI analysis → Simulate & view live results.
          </p>
        </div>
        <div className="flex flex-wrap gap-2 text-xs">
          <button
            onClick={() => handleLoadPreset('clean_client_starter')}
            disabled={busy}
            className="px-3 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-200 border border-slate-700 flex items-center gap-1.5"
          >
            <RotateCcw className="w-3.5 h-3.5 text-cyan-400" /> Load Client Starter (6 Orders)
          </button>
          <button
            onClick={() => handleLoadPreset('full_synthetic_demo')}
            disabled={busy}
            className="px-3 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-200 border border-slate-700 flex items-center gap-1.5"
          >
            <Layers className="w-3.5 h-3.5 text-sky-400" /> Load Full 24-Order Plant
          </button>
        </div>
      </div>

      <p className="text-xs text-amber-200/90">{sharedDemo ? 'Shared demo plant' : 'Your factory workspace'} · Presets replace saved inputs. Use synthetic data only. Client records require written approval.</p>
      {/* 3-Stage Interactive Stepper */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
        {[
          { num: 1, title: '1. Enter Factory & Business Data', sub: 'Orders, machines, inventory, BOM, quality' },
          { num: 2, title: '2. AI Pre-Flight Analysis', sub: 'Specialist agents detect risks & conflicts' },
          { num: 3, title: '3. Digital Twin Simulation & Insights', sub: 'AI vs Rule-Based KPIs & live dashboards' },
        ].map((s) => {
          const active = step === s.num;
          const completed = step > s.num;
          return (
            <button
              key={s.num}
              type="button"
              onClick={() => {
                if (s.num === 1 || (s.num === 2 && analysis) || (s.num === 3 && runResult)) {
                  setStep(s.num as 1 | 2 | 3);
                }
              }}
              className={`text-left p-3.5 rounded-xl border transition-all ${
                active
                  ? 'bg-cyan-500/15 border-cyan-500/50 text-slate-100'
                  : completed
                  ? 'bg-emerald-500/10 border-emerald-500/30 text-slate-200'
                  : 'bg-slate-900 border-slate-800 text-slate-400'
              }`}
            >
              <div className="text-sm font-semibold flex items-center justify-between">
                <span>{s.title}</span>
                {completed && <CheckCircle2 className="w-4 h-4 text-emerald-400" />}
              </div>
              <div className="text-xs text-slate-400 mt-0.5">{s.sub}</div>
            </button>
          );
        })}
      </div>

      {error && (
        <div className="p-3.5 rounded-xl bg-rose-500/10 border border-rose-500/30 text-rose-300 text-xs flex items-center gap-2">
          <AlertTriangle className="w-4 h-4 shrink-0" />
          <span>{error}</span>
        </div>
      )}

      {/* ==================== STEP 1: ENTER FACTORY DATA ==================== */}
      {step === 1 && (
        <fieldset disabled={busy} className="space-y-5 min-w-0">
          <div className="bg-slate-900 border border-slate-800 rounded-xl p-4 flex flex-wrap items-end justify-between gap-4">
            <div className="flex flex-wrap gap-4 items-end min-w-0">
              <div>
                <label className="block text-xs text-slate-400 mb-1">Client Company / Plant Name</label>
                <input
                  aria-label="Plant name" placeholder="Enter your plant name" value={config.company_name}
                  onChange={(e) => setConfig({ ...config, company_name: e.target.value })}
                  className="bg-slate-950 border border-slate-800 rounded-lg px-3 py-2 text-sm text-slate-100 w-64 max-w-full"
                />
              </div>
              <div>
                <label className="block text-xs text-slate-400 mb-1">QA Lot Hold Threshold (%)</label>
                <input
                  type="number"
                  step="0.5"
                  min="1"
                  max="50"
                  value={config.defect_hold_threshold_pct}
                  onChange={(e) => setConfig({ ...config, defect_hold_threshold_pct: Number(e.target.value) })}
                  className="bg-slate-950 border border-slate-800 rounded-lg px-3 py-2 text-sm text-slate-100 w-36 font-mono"
                />
              </div>
            </div>

            <button
              onClick={handleSaveAndAnalyse}
              disabled={busy || config.orders.length === 0}
              className="px-5 py-2.5 rounded-lg bg-cyan-600 hover:bg-cyan-500 text-white text-sm font-medium flex items-center gap-2 disabled:opacity-50"
            >
              <Sparkles className="w-4 h-4" />
              {busy ? 'Saving & Analysing...' : 'Save Data & Run AI Analysis'}
              <ArrowRight className="w-4 h-4" />
            </button>
          </div>

          <section className="bg-slate-900 border border-slate-800 rounded-xl p-4 text-xs space-y-3">
            <h3 className="font-semibold text-sm">Bulk import · CSV or Excel (.xlsx)</h3>
            <p className="text-slate-400">Orders replace the draft list. Inventory updates matching materials. Up to 500 rows and 2 MB per file. Save Data applies your changes.</p>
            <div className="grid md:grid-cols-2 gap-4">
              {(['orders','inventory'] as const).map(kind => <div key={kind} className="flex flex-wrap items-center gap-3">
                <label className="flex flex-col gap-2 min-w-0 capitalize">{kind}
                  <input type="file" aria-label={`Import ${kind}`} accept=".csv,.xlsx" disabled={busy}
                    className="file:rounded-md file:bg-slate-800 file:py-2 file:px-3 file:mr-3 file:text-slate-200 text-slate-400"
                    onChange={e => {
                      const file = e.target.files?.[0];
                      e.target.value = '';
                      if (file) importRows(kind, file);
                    }}/>
                </label>
                <button className="text-cyan-300 hover:underline self-end py-2" onClick={() => download(kind + '.csv',
                  kind === 'orders' ? 'order_id,product_id,quantity,priority,assigned_line,arrival_time_hr,due_time_hr,customer\r\nDEMO-01,PRD-AX100,20,Urgent,LINE-A,0,8,Apex Robotics\r\n'
                  : 'material_id,initial_stock,reorder_level,reorder_quantity,unit_cost\r\nMAT-COIL,32,10,50,5\r\n', 'text/csv')}>{kind}.csv template</button>
              </div>)}
            </div>
            {importNote && <p role="status" className="text-emerald-300">{importNote}</p>}
          </section>
          {runs.history.last && <details className="space-y-3 text-xs">
            <summary className="cursor-pointer text-cyan-300">Last completed comparison · Run #{runs.history.last.number}</summary>
            <ClientRuns runs={runs}/>
          </details>}
          {/* Data Entry Sub-tabs */}
          <div className="flex flex-wrap gap-2 text-xs">
            {[
              { id: 'orders', label: `Production Orders (${config.orders.length})`, icon: <ClipboardEdit className="w-3.5 h-3.5" /> },
              { id: 'machines', label: `Machines & Health (${config.machines.length})`, icon: <Cpu className="w-3.5 h-3.5" /> },
              { id: 'inventory', label: `Inventory & Stock (${config.materials.length})`, icon: <Package className="w-3.5 h-3.5" /> },
              { id: 'quality', label: `Products, BOM & Quality`, icon: <ShieldAlert className="w-3.5 h-3.5" /> },
            ].map((t) => (
              <button
                key={t.id}
                onClick={() => setDataTab(t.id as any)}
                className={`px-3.5 py-2 rounded-lg border flex items-center gap-2 ${
                  dataTab === t.id
                    ? 'bg-cyan-500/15 border-cyan-500/40 text-cyan-300 font-medium'
                    : 'bg-slate-900 border-slate-800 text-slate-400 hover:text-slate-200'
                }`}
              >
                {t.icon}
                {t.label}
              </button>
            ))}
          </div>

          {/* TAB 1: ORDERS */}
          {dataTab === 'orders' && (
            <div className="space-y-4">
              <form onSubmit={addOrder} className="bg-slate-900 border border-slate-800 rounded-xl p-4 grid grid-cols-2 md:grid-cols-8 gap-3 text-xs items-end">
                <div>
                  <label className="block text-slate-400 mb-1">Order ID</label>
                  <input aria-label="New order ID" value={newOrder.order_id} onChange={(e) => setNewOrder({ ...newOrder, order_id: e.target.value })} className="w-full bg-slate-950 border border-slate-800 rounded px-2.5 py-1.5 font-mono" required />
                </div>
                <div>
                  <label className="block text-slate-400 mb-1">Product</label>
                  <select value={newOrder.product_id} onChange={(e) => setNewOrder({ ...newOrder, product_id: e.target.value })} className="w-full bg-slate-950 border border-slate-800 rounded px-2 py-1.5">
                    {config.products.map((p: any) => (
                      <option key={p.product_id} value={p.product_id}>{p.product_id}</option>
                    ))}
                  </select>
                </div>
                <div>
                  <label className="block text-slate-400 mb-1">Qty</label>
                  <input type="number" min={1} required value={newOrder.quantity} onChange={(e) => setNewOrder({ ...newOrder, quantity: e.target.value })} className="w-full bg-slate-950 border border-slate-800 rounded px-2.5 py-1.5 font-mono" />
                </div>
                <div>
                  <label className="block text-slate-400 mb-1">Priority</label>
                  <select value={newOrder.priority} onChange={(e) => setNewOrder({ ...newOrder, priority: e.target.value })} className="w-full bg-slate-950 border border-slate-800 rounded px-2 py-1.5">
                    <option value="Urgent">Urgent</option>
                    <option value="High">High</option>
                    <option value="Normal">Normal</option>
                    <option value="Low">Low</option>
                  </select>
                </div>
                <div>
                  <label className="block text-slate-400 mb-1">Line</label>
                  <select value={newOrder.assigned_line} onChange={(e) => setNewOrder({ ...newOrder, assigned_line: e.target.value })} className="w-full bg-slate-950 border border-slate-800 rounded px-2 py-1.5">
                    <option value="LINE-A">LINE-A</option>
                    <option value="LINE-B">LINE-B</option>
                  </select>
                </div>
                <div>
                  <label className="block text-slate-400 mb-1">Due (hr)</label>
                  <input type="number" step="0.5" min={1} required value={newOrder.due_time_hr} onChange={(e) => setNewOrder({ ...newOrder, due_time_hr: e.target.value })} className="w-full bg-slate-950 border border-slate-800 rounded px-2.5 py-1.5 font-mono" />
                </div>
                <div>
                  <label className="block text-slate-400 mb-1">Customer</label>
                  <input required value={newOrder.customer} onChange={(e) => setNewOrder({ ...newOrder, customer: e.target.value })} className="w-full bg-slate-950 border border-slate-800 rounded px-2.5 py-1.5" />
                </div>
                <button type="submit" className="px-3 py-1.5 rounded bg-emerald-600 hover:bg-emerald-500 text-white font-medium flex items-center justify-center gap-1">
                  <Plus className="w-3.5 h-3.5" /> Add Order
                </button>
              </form>

              <div className="bg-slate-900 border border-slate-800 rounded-xl overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead className="bg-slate-950 text-slate-400 border-b border-slate-800">
                    <tr>
                      <th className="px-3 py-2.5">Order ID</th>
                      <th className="px-3 py-2.5">Product</th>
                      <th className="px-3 py-2.5">Quantity</th>
                      <th className="px-3 py-2.5">Priority</th>
                      <th className="px-3 py-2.5">Line</th>
                      <th className="px-3 py-2.5">Arrival (h)</th>
                      <th className="px-3 py-2.5">Deadline (h)</th>
                      <th className="px-3 py-2.5">Customer</th>
                      <th className="px-3 py-2.5"></th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-800/70">
                    {config.orders.length === 0 && (
                      <tr><td colSpan={9} className="py-6 text-center text-slate-400">
                        No orders yet. Add your first order above or import a file.
                      </td></tr>
                    )}
                    {config.orders.map((o: any, idx: number) => (
                      <tr key={o.order_id}>
                        <td className="px-3 py-2 font-mono text-cyan-300 font-semibold">{o.order_id}</td>
                        <td className="px-3 py-2">
                          <select value={o.product_id} onChange={(e) => updateOrderField(idx, 'product_id', e.target.value)} className="bg-slate-950 border border-slate-800 rounded px-2 py-1">
                            {config.products.map((p: any) => (
                              <option key={p.product_id} value={p.product_id}>{p.product_id}</option>
                            ))}
                          </select>
                        </td>
                        <td className="px-3 py-2">
                          <input type="number" min={1} value={o.quantity} onChange={(e) => updateOrderField(idx, 'quantity', Number(e.target.value))} className="w-20 bg-slate-950 border border-slate-800 rounded px-2 py-1 font-mono" />
                        </td>
                        <td className="px-3 py-2">
                          <select value={o.priority} onChange={(e) => updateOrderField(idx, 'priority', e.target.value)} className="bg-slate-950 border border-slate-800 rounded px-2 py-1">
                            <option value="Urgent">Urgent</option>
                            <option value="High">High</option>
                            <option value="Normal">Normal</option>
                            <option value="Low">Low</option>
                          </select>
                        </td>
                        <td className="px-3 py-2">
                          <select value={o.assigned_line} onChange={(e) => updateOrderField(idx, 'assigned_line', e.target.value)} className="bg-slate-950 border border-slate-800 rounded px-2 py-1">
                            <option value="LINE-A">LINE-A</option>
                            <option value="LINE-B">LINE-B</option>
                          </select>
                        </td>
                        <td className="px-3 py-2">
                          <input type="number" step="0.5" min={0} value={o.arrival_time_hr} onChange={(e) => updateOrderField(idx, 'arrival_time_hr', Number(e.target.value))} className="w-20 bg-slate-950 border border-slate-800 rounded px-2 py-1 font-mono" />
                        </td>
                        <td className="px-3 py-2">
                          <input type="number" step="0.5" min={1} value={o.due_time_hr} onChange={(e) => updateOrderField(idx, 'due_time_hr', Number(e.target.value))} className="w-20 bg-slate-950 border border-slate-800 rounded px-2 py-1 font-mono" />
                        </td>
                        <td className="px-3 py-2">
                          <input value={o.customer} onChange={(e) => updateOrderField(idx, 'customer', e.target.value)} className="w-36 bg-slate-950 border border-slate-800 rounded px-2 py-1" />
                        </td>
                        <td className="px-3 py-2 text-right">
                          <button type="button" aria-label={`Remove ${o.order_id}`} onClick={() => removeOrder(o.order_id)} className="text-slate-500 hover:text-rose-400">
                            <Trash2 className="w-4 h-4" />
                          </button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}

          {/* TAB 2: MACHINES */}
          {dataTab === 'machines' && (
            <>
            <div className="bg-slate-900 border border-slate-800 rounded-xl overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="bg-slate-950 text-slate-400 border-b border-slate-800">
                  <tr>
                    <th className="px-3 py-2.5">Machine</th>
                    <th className="px-3 py-2.5">Line</th>
                    <th className="px-3 py-2.5">Initial Health %</th>
                    <th className="px-3 py-2.5">Tool Wear (min)</th>
                    <th className="px-3 py-2.5">Torque (Nm)</th>
                    <th className="px-3 py-2.5">RPM</th>
                    <th className="px-3 py-2.5">Cycle (min/unit)</th>
                    <th className="px-3 py-2.5">PM / CM Cost ($)</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-800/70">
                  {config.machines.map((m: any, idx: number) => (
                    <tr key={m.machine_id}>
                      <td className="px-3 py-2">
                        <div className="font-mono text-cyan-400 font-bold">{m.machine_id}</div>
                        <input value={m.name} onChange={(e) => updateMachineField(idx, 'name', e.target.value)} className="mt-1 bg-slate-950 border border-slate-800 rounded px-2 py-1 w-48" />
                      </td>
                      <td className="px-3 py-2 font-mono">{m.production_line}</td>
                      <td className="px-3 py-2">
                        <input type="number" min={5} max={100} value={m.initial_health_score} onChange={(e) => updateMachineField(idx, 'initial_health_score', Number(e.target.value))} className="w-20 bg-slate-950 border border-slate-800 rounded px-2 py-1 font-mono" />
                      </td>
                      <td className="px-3 py-2">
                        <input type="number" min={0} max={235} value={m.initial_tool_wear_min} onChange={(e) => updateMachineField(idx, 'initial_tool_wear_min', Number(e.target.value))} className="w-20 bg-slate-950 border border-slate-800 rounded px-2 py-1 font-mono" />
                      </td>
                      <td className="px-3 py-2">
                        <input type="number" step="0.5" value={m.nominal_torque_nm} onChange={(e) => updateMachineField(idx, 'nominal_torque_nm', Number(e.target.value))} className="w-20 bg-slate-950 border border-slate-800 rounded px-2 py-1 font-mono" />
                      </td>
                      <td className="px-3 py-2">
                        <input type="number" step="10" value={m.nominal_rpm} onChange={(e) => updateMachineField(idx, 'nominal_rpm', Number(e.target.value))} className="w-20 bg-slate-950 border border-slate-800 rounded px-2 py-1 font-mono" />
                      </td>
                      <td className="px-3 py-2">
                        <input type="number" step="0.1" value={m.base_processing_time_min_per_unit} onChange={(e) => updateMachineField(idx, 'base_processing_time_min_per_unit', Number(e.target.value))} className="w-20 bg-slate-950 border border-slate-800 rounded px-2 py-1 font-mono" />
                      </td>
                      <td className="px-3 py-2 font-mono">
                        ${m.pm_cost} / ${m.cm_cost}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <MaintenanceModel draft machines={config.machines.map((m: any) => ({
              id: m.machine_id,
              reading: {
                air_temp_k: m.nominal_air_temp_k, process_temp_k: m.nominal_process_temp_k,
                rotational_speed_rpm: m.nominal_rpm, torque_nm: m.nominal_torque_nm,
                tool_wear_min: m.initial_tool_wear_min,
              },
            }))}/>
            </>
          )}

          {/* TAB 3: INVENTORY */}
          {dataTab === 'inventory' && (
            <div className="bg-slate-900 border border-slate-800 rounded-xl overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="bg-slate-950 text-slate-400 border-b border-slate-800">
                  <tr>
                    <th className="px-4 py-2.5">Material ID</th>
                    <th className="px-4 py-2.5">Name</th>
                    <th className="px-4 py-2.5">Current Stock</th>
                    <th className="px-4 py-2.5">Reorder Level</th>
                    <th className="px-4 py-2.5">Reorder Qty</th>
                    <th className="px-4 py-2.5">Unit Cost ($)</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-800/70">
                  {config.materials.map((mat: any, idx: number) => (
                    <tr key={mat.material_id}>
                      <td className="px-4 py-2.5 font-mono text-cyan-400 font-semibold">{mat.material_id}</td>
                      <td className="px-4 py-2.5 text-slate-200">{mat.name} ({mat.unit})</td>
                      <td className="px-4 py-2.5">
                        <input type="number" min={0} step="1" value={mat.initial_stock} onChange={(e) => updateMaterialField(idx, 'initial_stock', Number(e.target.value))} className="w-28 bg-slate-950 border border-slate-800 rounded px-2.5 py-1 font-mono" />
                      </td>
                      <td className="px-4 py-2.5">
                        <input type="number" min={0} step="1" value={mat.reorder_level} onChange={(e) => updateMaterialField(idx, 'reorder_level', Number(e.target.value))} className="w-28 bg-slate-950 border border-slate-800 rounded px-2.5 py-1 font-mono" />
                      </td>
                      <td className="px-4 py-2.5">
                        <input type="number" min={1} step="1" value={mat.reorder_quantity} onChange={(e) => updateMaterialField(idx, 'reorder_quantity', Number(e.target.value))} className="w-28 bg-slate-950 border border-slate-800 rounded px-2.5 py-1 font-mono" />
                      </td>
                      <td className="px-4 py-2.5">
                        <input type="number" min={0} step="0.5" value={mat.unit_cost} onChange={(e) => updateMaterialField(idx, 'unit_cost', Number(e.target.value))} className="w-24 bg-slate-950 border border-slate-800 rounded px-2.5 py-1 font-mono" />
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}

          {/* TAB 4: PRODUCTS, BOM & QUALITY */}
          {dataTab === 'quality' && (
            <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
              <div className="bg-slate-900 border border-slate-800 rounded-xl p-4 space-y-3 text-xs">
                <h3 className="text-sm font-semibold text-slate-100">Products, Quality Tiers & Bills of Materials (BOM)</h3>
                {config.products.map((p: any, pIdx: number) => (
                  <div key={p.product_id} className="p-3 rounded-lg bg-slate-950 border border-slate-800 space-y-2">
                    <div className="flex items-center justify-between gap-2">
                      <div>
                        <span className="font-mono text-cyan-400 font-semibold mr-2">{p.product_id}</span>
                        <span className="text-slate-100 font-medium">{p.name}</span>
                      </div>
                      <select value={p.quality_tier} onChange={(e) => updateProductField(pIdx, 'quality_tier', e.target.value)} className="bg-slate-900 border border-slate-700 rounded px-2 py-1">
                        <option value="H">Tier H (Strict)</option>
                        <option value="M">Tier M (Standard)</option>
                        <option value="L">Tier L (Economy)</option>
                      </select>
                    </div>
                    <div className="flex flex-wrap gap-2">
                      {config.materials.map((b: any) => (
                        <label key={b.material_id} className="flex items-center gap-1.5 bg-slate-900 px-2 py-1 rounded border border-slate-800">
                          <span className="font-mono text-slate-300">{b.material_id}:</span>
                          <input
                            type="number"
                            step="0.5"
                            min={0}
                            value={p.bom.find((item: any) => item.material_id === b.material_id)?.qty_per_unit ?? 0}
                            onChange={(e) => updateBomQty(pIdx, b.material_id, Number(e.target.value))}
                            className="w-14 bg-slate-950 border border-slate-700 rounded px-1.5 py-0.5 font-mono"
                          />
                        </label>
                      ))}
                    </div>
                  </div>
                ))}
              </div>

              <div className="bg-slate-900 border border-slate-800 rounded-xl p-4 space-y-4 text-xs">
                <h3 className="text-sm font-semibold text-slate-100">Recent Quality Inspection Observations (Pre-Run Signals)</h3>
                <div className="grid grid-cols-1 sm:grid-cols-3 gap-2">
                  <select value={newQaAlert.machine_id} onChange={(e) => setNewQaAlert({ ...newQaAlert, machine_id: e.target.value })} className="bg-slate-950 border border-slate-800 rounded px-2.5 py-1.5">
                    {config.machines.map((m: any) => (
                      <option key={m.machine_id} value={m.machine_id}>{m.machine_id}</option>
                    ))}
                  </select>
                  <input type="number" step="0.5" min={0} max={50} value={newQaAlert.observed_defect_pct} onChange={(e) => setNewQaAlert({ ...newQaAlert, observed_defect_pct: e.target.value })} placeholder="Defect %" className="bg-slate-950 border border-slate-800 rounded px-2.5 py-1.5 font-mono" />
                  <button type="button" onClick={addQaAlert} className="px-3 py-1.5 rounded bg-amber-600 hover:bg-amber-500 text-white font-medium">
                    + Add QA Signal
                  </button>
                </div>
                <input value={newQaAlert.notes} onChange={(e) => setNewQaAlert({ ...newQaAlert, notes: e.target.value })} placeholder="Inspection notes" className="w-full bg-slate-950 border border-slate-800 rounded px-2.5 py-1.5" />

                <div className="space-y-2">
                  {(config.initial_quality_alerts || []).length === 0 ? (
                    <div className="text-slate-500">No pre-run quality defect signals entered.</div>
                  ) : (
                    (config.initial_quality_alerts || []).map((qa: any, i: number) => (
                      <div key={i} className="p-2.5 rounded bg-amber-500/10 border border-amber-500/30 flex justify-between items-center">
                        <div>
                          <span className="font-mono font-semibold text-amber-300 mr-2">{qa.machine_id}</span>
                          <span>{qa.observed_defect_pct}% observed defect rate — {qa.notes}</span>
                        </div>
                        <button
                          type="button"
                          onClick={() =>
                            setConfig({
                              ...config,
                              initial_quality_alerts: config.initial_quality_alerts.filter((_: any, j: number) => j !== i),
                            })
                          }
                          className="text-rose-400 hover:underline"
                        >
                          Remove
                        </button>
                      </div>
                    ))
                  )}
                </div>
              </div>
            </div>
          )}
        </fieldset>
      )}

      {/* ==================== STEP 2: AI PRE-FLIGHT ANALYSIS ==================== */}
      {step === 2 && analysis && (
        <div className="space-y-6">
          <div className="bg-slate-900 border border-cyan-500/30 rounded-xl p-5 flex flex-wrap items-center justify-between gap-4">
            <div>
              <h2 className="text-lg font-bold text-slate-100">AI Pre-Flight Diagnostic Report — {analysis.company_name}</h2>
              <p className="text-xs text-slate-400">
                Analysed {analysis.summary.total_orders} orders ({analysis.summary.total_units} units) · Line A load {analysis.summary.line_workload_hr['LINE-A'] || 0}h · Line B load {analysis.summary.line_workload_hr['LINE-B'] || 0}h
              </p>
            </div>
            <div className="flex flex-wrap items-center gap-3 text-xs">
              <label className="flex items-center gap-1.5 text-slate-300">
                Scenario
                <input placeholder="e.g. Stressed" value={scenario} maxLength={60} onChange={e => setScenario(e.target.value)} className="w-36 bg-slate-950 border border-slate-700 rounded px-2 py-1"/>
              </label>
              <label className="flex items-center gap-1.5 text-slate-300">
                Seed:
                <input type="number" value={seed} onChange={(e) => setSeed(Number(e.target.value))} className="w-16 bg-slate-950 border border-slate-700 rounded px-2 py-1 font-mono" />
              </label>
              <label className="flex items-center gap-1.5 text-slate-300">
                Horizon (h):
                <input type="number" min={12} max={120} value={horizonHours} onChange={(e) => setHorizonHours(Number(e.target.value))} className="w-16 bg-slate-950 border border-slate-700 rounded px-2 py-1 font-mono" />
              </label>
              <label className="flex flex-wrap items-center gap-1.5 text-slate-300">
                Simulation provider
                <select aria-label="Simulation provider" value={provider} disabled={busy} onChange={e => setProvider(e.target.value)}
                  className="rounded-lg border border-slate-700 bg-slate-950 p-2">
                  <option value="ai_multi_agent">Local policy</option>
                  <option value="ollama_local">Ollama · Qwen3 4B</option>
                  <option value="claude_live">Claude API (Requires Key)</option>
                </select>
              </label>
              <ProviderStatus mode={provider} busy={busy}/>
              <button
                onClick={handleRunSimulation}
                disabled={busy}
                className="px-5 py-2.5 rounded-lg bg-emerald-600 hover:bg-emerald-500 text-white text-sm font-medium flex items-center gap-2 disabled:opacity-50"
              >
                <Play className="w-4 h-4" />
                {busy ? 'Simulating Digital Twin...' : 'Run Digital Twin & AI Control Tower'}
              </button>
            </div>
          </div>

          {analysis.conflicts?.length > 0 && (
            <div className="bg-amber-500/10 border border-amber-500/30 rounded-xl p-4 space-y-2 text-xs">
              <div className="font-semibold text-amber-300 flex items-center gap-2">
                <AlertTriangle className="w-4 h-4" /> Cross-Department Conflicts Detected by Coordinator ({analysis.conflicts.length})
              </div>
              {analysis.conflicts.map((c: string, i: number) => (
                <div key={i} className="text-amber-100/90 pl-6">• {c}</div>
              ))}
            </div>
          )}

          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6 text-xs">
            <div className="bg-slate-900 border border-slate-800 rounded-xl p-4 space-y-3">
              <h3 className="text-sm font-semibold text-slate-100">Maintenance Agent — Machine Breakdown Risk</h3>
              {analysis.machine_diagnostics.map((m: any) => (
                <div key={m.machine_id} className="p-2.5 rounded-lg bg-slate-950 border border-slate-800 flex items-center justify-between gap-2">
                  <div>
                    <span className="font-mono font-bold text-cyan-400 mr-2">{m.machine_id}</span>
                    <span className="text-slate-200">Health {m.health_score}% · Wear {m.tool_wear_min}m · Simulator risk {(m.failure_probability * 100).toFixed(1)}%</span>
                    {m.ai4i && <div className="my-1.5"><ModelBadge check={m.ai4i}/></div>}
                    <div className="text-slate-400 mt-0.5">{m.recommendation}</div>
                  </div>
                  <span className={`px-2 py-0.5 rounded font-mono text-[10px] ${m.risk_level === 'CRITICAL' ? 'bg-rose-500/20 text-rose-300' : m.risk_level === 'ELEVATED' ? 'bg-amber-500/20 text-amber-300' : 'bg-emerald-500/15 text-emerald-300'}`}>
                    {m.risk_level}
                  </span>
                </div>
              ))}
            </div>

            <div className="bg-slate-900 border border-slate-800 rounded-xl p-4 space-y-3">
              <h3 className="text-sm font-semibold text-slate-100">Materials Agent — BOM Explosion & Stock Check</h3>
              {analysis.material_diagnostics.map((mat: any) => (
                <div key={mat.material_id} className="p-2.5 rounded-lg bg-slate-950 border border-slate-800 flex items-center justify-between gap-2">
                  <div>
                    <span className="font-mono font-bold text-cyan-400 mr-2">{mat.material_id}</span>
                    <span className="text-slate-200">Stock {mat.on_hand} {mat.unit} vs Required {mat.total_bom_required} {mat.unit}</span>
                    <div className="text-slate-400 mt-0.5">{mat.recommendation}</div>
                  </div>
                  <span className={`px-2 py-0.5 rounded font-mono text-[10px] ${mat.status === 'SHORTAGE RISK' ? 'bg-rose-500/20 text-rose-300' : mat.status === 'LOW BUFFER' ? 'bg-amber-500/20 text-amber-300' : 'bg-emerald-500/15 text-emerald-300'}`}>
                    {mat.status}
                  </span>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}

      {/* ==================== STEP 3: SIMULATION RESULTS & INSIGHTS ==================== */}
      {step === 3 && runResult && (
        <div className="space-y-6">
          <div className="bg-emerald-500/10 border border-emerald-500/30 rounded-xl p-5 flex flex-wrap items-center justify-between gap-4">
            <div>
              <h2 className="text-lg font-bold text-emerald-300">Digital Twin Simulation Complete — Live Results on Your Factory Data</h2>
              <div className="text-xs text-slate-300 mt-1 space-y-0.5">
                {runResult.insights.map((ins: string, i: number) => (
                  <div key={i}>• {ins}</div>
                ))}
              </div>
            </div>
            <div className="flex flex-wrap gap-2 text-xs">
              <button onClick={() => onNavigate('overview')} className="px-3 py-1.5 rounded-lg bg-cyan-600 text-white font-medium">Open Executive Overview</button>
              <button onClick={() => onNavigate('twin')} className="px-3 py-1.5 rounded-lg bg-slate-800 text-slate-200 border border-slate-700">Inspect Digital Twin</button>
              <button onClick={() => onNavigate('agents')} className="px-3 py-1.5 rounded-lg bg-slate-800 text-slate-200 border border-slate-700">Open Agent Room</button>
              <button onClick={() => onNavigate('decisions')} className="px-3 py-1.5 rounded-lg bg-slate-800 text-slate-200 border border-slate-700">Replay Decisions</button>
            </div>
          </div>

          <ClientRuns runs={runs}/>
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4 text-xs">
            <div className="bg-slate-900 border border-slate-800 rounded-xl p-4">
              <div className="text-slate-400">OTIF Delivery (AI vs Rule-Based)</div>
              <div className="text-2xl font-bold text-emerald-400 mt-1">
                {runResult.ai_kpis.otif_pct}% <span className="text-sm text-slate-400 font-normal">vs {runResult.baseline_kpis.otif_pct}%</span>
              </div>
              <div className="font-mono text-slate-300 mt-1">Delta: {runResult.deltas.otif_pct >= 0 ? '+' : ''}{runResult.deltas.otif_pct} pp</div>
            </div>
            <div className="bg-slate-900 border border-slate-800 rounded-xl p-4">
              <div className="text-slate-400">Total Operational Cost</div>
              <div className="text-2xl font-bold text-cyan-400 mt-1">
                ${runResult.ai_kpis.total_operational_cost.toLocaleString()} <span className="text-sm text-slate-400 font-normal">vs ${runResult.baseline_kpis.total_operational_cost.toLocaleString()}</span>
              </div>
              <div className="font-mono text-slate-300 mt-1">Delta: ${runResult.deltas.total_operational_cost.toLocaleString()}</div>
            </div>
            <div className="bg-slate-900 border border-slate-800 rounded-xl p-4">
              <div className="text-slate-400">Defect Rate & Utilisation</div>
              <div className="text-2xl font-bold text-sky-400 mt-1">
                {runResult.ai_kpis.defect_rate_pct}% <span className="text-sm text-slate-400 font-normal">defects</span>
              </div>
              <div className="font-mono text-slate-300 mt-1">Machine Utilisation: {runResult.ai_kpis.machine_utilisation_pct}%</div>
            </div>
            <div className="bg-slate-900 border border-slate-800 rounded-xl p-4">
              <div className="text-slate-400">Output & Safety Compliance</div>
              <div className="text-2xl font-bold text-slate-100 mt-1">
                {runResult.ai_kpis.total_production_units} units
              </div>
              <div className="font-mono text-emerald-400 mt-1">Hard Violations: {runResult.ai_kpis.hard_constraint_violations}</div>
            </div>
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            <div className="bg-slate-900 border border-slate-800 rounded-xl p-5">
              <h3 className="text-sm font-semibold text-slate-200 mb-4">Your Factory Cost Breakdown: AI vs Rule-Based ($)</h3>
              <div className="h-64">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={costCompareData}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                    <XAxis dataKey="name" stroke="#94a3b8" fontSize={11} />
                    <YAxis stroke="#94a3b8" fontSize={11} />
                    <Tooltip contentStyle={{ backgroundColor: '#0f172a', borderColor: '#334155', fontSize: 12 }} />
                    <Legend />
                    <Bar dataKey="AI" name="AI Multi-Agent ($)" fill="#22d3ee" radius={[3, 3, 0, 0]} />
                    <Bar dataKey="Baseline" name="Rule-Based ($)" fill="#64748b" radius={[3, 3, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>

            <div className="bg-slate-900 border border-slate-800 rounded-xl p-5">
              <h3 className="text-sm font-semibold text-slate-200 mb-3 flex items-center gap-2">
                <Bot className="w-4 h-4 text-cyan-400" /> AI Agent Decisions & Conflict Resolutions on Your Data ({runResult.decisions.length})
              </h3>
              <div className="space-y-2 max-h-64 overflow-y-auto text-xs">
                {runResult.decisions.slice(0, 20).map((d: any, i: number) => (
                  <div key={i} className="p-2.5 rounded-lg bg-slate-950 border border-slate-800 space-y-1">
                    <div className="flex items-center justify-between">
                      <span className="font-mono text-cyan-400">@{d.timestamp_hr}h · {d.agent_name} → {d.proposed_action}</span>
                      <StatusBadge value={d.decision_status} />
                    </div>
                    <div className="text-slate-300">{d.coordinator_reason}</div>
                  </div>
                ))}
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};

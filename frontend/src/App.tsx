import React, { useEffect, useState } from 'react';
import { api, clearToken, getToken } from './services/api';
import { RunContext, useWatch } from "./services/watch";
import { User } from './types/mx1';
import { Layout, PageKey } from './components/Layout';
import { LoginPage } from './pages/LoginPage';
const OverviewPage = React.lazy(() => import('./pages/OverviewPage').then(m => ({ default: m.OverviewPage })));
const DigitalTwinPage = React.lazy(() => import('./pages/DigitalTwinPage').then(m => ({ default: m.DigitalTwinPage })));
const AgentsPage = React.lazy(() => import('./pages/AgentsPage').then(m => ({ default: m.AgentsPage })));
const ProductionPage = React.lazy(() => import('./pages/ProductionPage').then(m => ({ default: m.ProductionPage })));
const InventoryPage = React.lazy(() => import('./pages/InventoryPage').then(m => ({ default: m.InventoryPage })));
const QualityMaintenancePage = React.lazy(() => import('./pages/QualityMaintenancePage').then(m => ({ default: m.QualityMaintenancePage })));
const SimulationLabPage = React.lazy(() => import('./pages/SimulationLabPage').then(m => ({ default: m.SimulationLabPage })));
const ComparisonPage = React.lazy(() => import('./pages/ComparisonPage').then(m => ({ default: m.ComparisonPage })));
const DecisionsReplayPage = React.lazy(() => import('./pages/DecisionsReplayPage').then(m => ({ default: m.DecisionsReplayPage })));
const ClientWorkspacePage = React.lazy(() => import('./pages/ClientWorkspacePage').then(m => ({ default: m.ClientWorkspacePage })));

export function App() {
  const [user, setUser] = useState<User | null>(null);
  const [checkingAuth, setCheckingAuth] = useState(true);
  const [activePage, setActivePage] = useState<PageKey>('overview');
  const [replayId, setReplayId] = useState('');
  const watch = useWatch();
  const refreshSimStatus = () => watch.execute(api.getSimStatus);
  const navigate = (page: PageKey) => {
    if (page === 'client') watch.setPlaying(false);
    setReplayId('');
    setActivePage(page);
  };

  useEffect(() => {
    // Discard stale plant data when another tab switches the signed-in account.
    const onAuthChange = (event: StorageEvent) => {
      if (event.key === 'mx1_auth_token' || event.key === null) window.location.reload();
    };
    window.addEventListener('storage', onAuthChange);
    return () => window.removeEventListener('storage', onAuthChange);
  }, []);

  useEffect(() => {
    const token = getToken();
    if (!token) {
      setCheckingAuth(false);
      return;
    }
    api
      .me()
      .then((u) => {
        setUser(u);
        if (u.role === 'client') {
          setActivePage('client');
        }
        return refreshSimStatus();
      })
      .catch(() => clearToken())
      .finally(() => setCheckingAuth(false));
  }, []);

  const handleLogout = async () => {
    try {
      watch.setPlaying(false);
      await api.logout();
    } catch {
      // ignore
    }
    clearToken();
    setReplayId('');
    watch.setStatus(null);
    setUser(null);
  };

  if (checkingAuth) {
    return <div className="min-h-screen flex items-center justify-center bg-slate-950 text-slate-400 text-sm">Initializing MX1 Control Tower...</div>;
  }

  if (!user) {
    return (
      <LoginPage
        onLoggedIn={(u) => {
          setUser(u);
          setActivePage(u.role === 'client' ? 'client' : 'overview');
          refreshSimStatus();
        }}
      />
    );
  }

  if (watch.status && !Array.isArray(watch.status.active_breakdowns)) {
    return <main className="max-w-xl mx-auto mt-16 p-6 rounded-xl bg-slate-900 space-y-3">
      <h1 className="text-xl font-bold">This MX1 server needs a restart</h1>
      <p className="text-slate-300">The dashboard has been upgraded. Restart the backend to enable the live simulation and imports, then refresh this page.</p>
      <a className="inline-block text-cyan-300 underline" href="http://127.0.0.1:8010">Open the local demo on port 8010</a>
    </main>;
  }

  return (
    <Layout activePage={activePage} onSelectPage={navigate} user={user} watch={watch} onLogout={handleLogout}>
      <RunContext.Provider value={watch.status}>
      <React.Suspense fallback={<div className="text-slate-400 text-sm">Loading view…</div>}>
      {activePage === 'client' && (
        <ClientWorkspacePage onSimulationUpdated={watch.setStatus} onNavigate={navigate} userId={user.id} />
      )}
      {activePage === 'overview' && <OverviewPage onRefreshGlobal={refreshSimStatus} />}
      {activePage === 'twin' && <DigitalTwinPage />}
      {activePage === 'agents' && <AgentsPage />}
      {activePage === 'production' && <ProductionPage />}
      {activePage === 'inventory' && <InventoryPage />}
      {activePage === 'quality' && <QualityMaintenancePage />}
      {activePage === 'simlab' && <SimulationLabPage watch={watch} />}
      {activePage === 'comparison' && <ComparisonPage onReplay={id => { setReplayId(id); setActivePage('decisions'); }} />}
      {activePage === 'decisions' && <DecisionsReplayPage initialRun={replayId} />}
      </React.Suspense>
      </RunContext.Provider>
    </Layout>
  );
}

export default App;

import React, { useState } from 'react';
import { Factory, Lock, Mail, AlertCircle, UserPlus, LogIn } from 'lucide-react';
import { api, setToken } from '../services/api';
import { User } from '../types/mx1';

export const LoginPage: React.FC<{ onLoggedIn: (user: User) => void }> = ({ onLoggedIn }) => {
  const [authTab, setAuthTab] = useState<'login' | 'register'>('login');
  const [email, setEmail] = useState('client@mx1-factory.local');
  const [fullName, setFullName] = useState('');
  const [password, setPassword] = useState('MX1Client!2026');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    setError(null);
    try {
      const res =
        authTab === 'login'
          ? await api.login(email, password)
          : await api.register(email, fullName, password);
      setToken(res.access_token);
      onLoggedIn(res.user);
    } catch (err: any) {
      setError(err.message || 'Authentication failed');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen flex items-center justify-center bg-slate-950 px-4">
      <div className="w-full max-w-md bg-slate-900 border border-slate-800 rounded-2xl p-8 shadow-2xl">
        <div className="flex items-center gap-3 mb-6">
          <div className="w-11 h-11 rounded-xl bg-cyan-500/15 border border-cyan-500/40 flex items-center justify-center text-cyan-400">
            <Factory className="w-6 h-6" />
          </div>
          <div>
            <h1 className="text-xl font-bold text-slate-100">MX1 Control Tower</h1>
            <p className="text-xs text-slate-400">Multi-Agent Digital Twin Manufacturing Platform</p>
          </div>
        </div>

        <div className="grid grid-cols-2 gap-1 p-1 rounded-lg bg-slate-950 border border-slate-800 mb-5 text-xs">
          <button
            type="button"
            onClick={() => {
              setAuthTab('login');
              setError(null);
            }}
            className={`py-2 rounded-md font-medium flex items-center justify-center gap-1.5 transition-colors ${
              authTab === 'login' ? 'bg-cyan-600 text-white' : 'text-slate-400 hover:text-slate-200'
            }`}
          >
            <LogIn className="w-3.5 h-3.5" /> Sign In
          </button>
          <button
            type="button"
            onClick={() => {
              setAuthTab('register');
              setEmail('');
              setPassword('');
              setError(null);
            }}
            className={`py-2 rounded-md font-medium flex items-center justify-center gap-1.5 transition-colors ${
              authTab === 'register' ? 'bg-cyan-600 text-white' : 'text-slate-400 hover:text-slate-200'
            }`}
          >
            <UserPlus className="w-3.5 h-3.5" /> Client Sign Up
          </button>
        </div>

        {error && (
          <div className="mb-4 p-3 rounded-lg bg-rose-500/10 border border-rose-500/30 text-rose-300 text-xs flex items-center gap-2">
            <AlertCircle className="w-4 h-4 shrink-0" />
            <span>{error}</span>
          </div>
        )}

        <form onSubmit={handleSubmit} className="space-y-4">
          {authTab === 'register' && (
            <div>
              <label className="block text-xs font-medium text-slate-400 mb-1.5">Your Name / Plant Manager</label>
              <input
                type="text"
                value={fullName}
                onChange={(e) => setFullName(e.target.value)}
                required
                placeholder="e.g. Sarah Jenkins"
                className="w-full bg-slate-950 border border-slate-800 rounded-lg px-3 py-2 text-sm text-slate-100 focus:outline-none focus:border-cyan-500"
              />
            </div>
          )}

          <div>
            <label className="block text-xs font-medium text-slate-400 mb-1.5">Email Address</label>
            <div className="relative">
              <Mail className="w-4 h-4 text-slate-500 absolute left-3 top-2.5" />
              <input
                type="email"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                required
                placeholder="client@company.com"
                className="w-full bg-slate-950 border border-slate-800 rounded-lg pl-9 pr-3 py-2 text-sm text-slate-100 focus:outline-none focus:border-cyan-500"
              />
            </div>
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-400 mb-1.5">Password</label>
            <div className="relative">
              <Lock className="w-4 h-4 text-slate-500 absolute left-3 top-2.5" />
              <input
                type="password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                required
                minLength={6}
                className="w-full bg-slate-950 border border-slate-800 rounded-lg pl-9 pr-3 py-2 text-sm text-slate-100 focus:outline-none focus:border-cyan-500"
              />
            </div>
          </div>

          <button
            type="submit"
            disabled={loading}
            className="w-full py-2.5 rounded-lg bg-cyan-600 hover:bg-cyan-500 text-white font-medium text-sm transition-colors disabled:opacity-50"
          >
            {loading
              ? 'Authenticating...'
              : authTab === 'login'
              ? 'Sign In to Control Tower'
              : 'Create Client Account & Enter Data'}
          </button>
        </form>

        <div className="mt-6 p-3.5 rounded-lg bg-slate-950/90 border border-slate-800 text-xs text-slate-400 space-y-2">
          <div className="font-semibold text-slate-300">Demo Accounts (1-Click Fill):</div>
          <div className="flex justify-between items-center gap-2">
            <span className="text-cyan-300 font-medium">Client Journey:</span>
            <button
              type="button"
              onClick={() => {
                setAuthTab('login');
                setEmail('client@mx1-factory.local');
                setPassword('MX1Client!2026');
              }}
              className="font-mono text-cyan-400 hover:underline text-right"
            >
              client@mx1-factory.local / MX1Client!2026
            </button>
          </div>
          <div className="flex justify-between items-center gap-2">
            <span>Operator:</span>
            <button
              type="button"
              onClick={() => {
                setAuthTab('login');
                setEmail('operator@mx1-factory.local');
                setPassword('MX1Control!2026');
              }}
              className="font-mono text-slate-300 hover:underline text-right"
            >
              operator@mx1-factory.local / MX1Control!2026
            </button>
          </div>
          <div className="flex justify-between items-center gap-2">
            <span>Admin:</span>
            <button
              type="button"
              onClick={() => {
                setAuthTab('login');
                setEmail('admin@mx1-factory.local');
                setPassword('MX1Admin!2026');
              }}
              className="font-mono text-slate-300 hover:underline text-right"
            >
              admin@mx1-factory.local / MX1Admin!2026
            </button>
          </div>
        </div>
      </div>
    </div>
  );
};

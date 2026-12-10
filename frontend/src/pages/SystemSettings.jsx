import React, { useEffect, useState, useCallback } from 'react';
import {
  Activity,
  AlertTriangle,
  CheckCircle2,
  Cpu,
  Database,
  Loader2,
  RefreshCw,
  Terminal,
} from 'lucide-react';
import { api } from '../services/api';
import { useAuth } from '../context/AuthContext';
import { ErrorBanner, LoadingState, useToast } from '../components/CommonUI';

export default function SystemSettings() {
  const [status, setStatus] = useState(null);
  const [dbHealth, setDbHealth] = useState(null);
  const [logs, setLogs] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  // MongoDB Atlas Configuration Form (Credentials sent only to backend, never stored in frontend)
  const [mongoUri, setMongoUri] = useState('');
  const [dbName, setDbName] = useState('eye_q_ai_surveillance');
  const [saveToEnv, setSaveToEnv] = useState(true);
  const [testingDb, setTestingDb] = useState(false);
  const [dbTestMsg, setDbTestMsg] = useState(null);

  const { refreshSystemStatus } = useAuth();
  const { notify } = useToast();

  const loadSettings = useCallback(async () => {
    setError('');
    try {
      const [stRes, healthRes, lgRes] = await Promise.all([
        api.getSystemStatus(),
        api.getDbHealth().catch(() => null),
        api.getSystemLogs('ALL', 50),
      ]);
      setStatus(stRes);
      setDbHealth(healthRes);
      setLogs(lgRes.logs || []);
      if (healthRes?.mongodb?.db_name || stRes?.database?.mongodb?.db_name) {
        setDbName(healthRes?.mongodb?.db_name || stRes.database.mongodb.db_name);
      }
    } catch (err) {
      setError(err.message || 'Failed to load system diagnostics.');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadSettings();
  }, [loadSettings]);

  const handleTestMongo = async (e) => {
    e.preventDefault();
    if (!mongoUri.trim()) return;
    setTestingDb(true);
    setDbTestMsg(null);
    try {
      const res = await api.testMongoConnection({
        mongodb_uri: mongoUri.trim(),
        db_name: dbName.trim() || 'iq_ai_surveillance',
        save_to_env: saveToEnv,
      });
      const connected = res?.mongodb?.connected;
      setDbTestMsg({
        ok: connected,
        text: connected
          ? `Connected to MongoDB Atlas (${res.mongodb.db_name}) and initialized all 10 collections & indexes!`
          : res?.mongodb?.error || 'Could not connect to MongoDB Atlas.',
      });
      notify(connected ? 'MongoDB Atlas connected' : 'MongoDB connection failed', connected ? 'success' : 'error');
      setMongoUri('');
      await refreshSystemStatus();
      await loadSettings();
    } catch (err) {
      setDbTestMsg({ ok: false, text: err.message });
    } finally {
      setTestingDb(false);
    }
  };

  if (loading) return <LoadingState label="Inspecting system & MongoDB Atlas diagnostics..." />;

  const mongo = dbHealth?.mongodb || status?.database?.mongodb || {};
  const collections = mongo?.collections || {};
  const diag = mongo?.diagnostic || {};

  return (
    <div className="space-y-6">
      <ErrorBanner error={error} onRetry={loadSettings} />

      {/* Top System Cards */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        <div className="glass-card rounded-2xl p-5 space-y-2">
          <div className="flex items-center justify-between">
            <span className="text-xs text-slate-400">Primary Database Engine</span>
            <Database className={`h-4 w-4 ${mongo.connected ? 'text-emerald-400' : 'text-amber-400'}`} />
          </div>
          <p className="text-lg font-bold text-white">
            {mongo.connected
              ? mongo.is_atlas
                ? 'MongoDB Atlas Connected'
                : 'MongoDB Connected'
              : 'SQLite Local Fallback'}
          </p>
          <p className="text-[11px] text-slate-400 font-mono truncate">
            URI: {mongo.uri_masked || 'Not configured'} {dbHealth?.ping_ms != null ? `· ${dbHealth.ping_ms} ms` : ''}
          </p>
        </div>

        <div className="glass-card rounded-2xl p-5 space-y-2">
          <div className="flex items-center justify-between">
            <span className="text-xs text-slate-400">Computer Vision Engine</span>
            <Cpu className="h-4 w-4 text-cyan-400" />
          </div>
          <p className="text-lg font-bold text-white">
            {status?.yolo_active ? 'YOLOv8n + OpenCV' : 'OpenCV Vision Engine'}
          </p>
          <p className="text-[11px] text-slate-400">
            OpenCV v{status?.opencv_version} · Ultralytics {status?.ultralytics_available ? 'Installed' : 'Standby'}
          </p>
        </div>

        <div className="glass-card rounded-2xl p-5 space-y-2">
          <div className="flex items-center justify-between">
            <span className="text-xs text-slate-400">LLM Incident Narrator</span>
            <Activity className="h-4 w-4 text-blue-400" />
          </div>
          <p className="text-lg font-bold text-white">
            {status?.llm_configured ? 'Google Gemini Active' : 'Contextual Forensic Engine'}
          </p>
          <p className="text-[11px] text-slate-400">
            Configure GEMINI_API_KEY in backend .env for Gemini 1.5 Flash
          </p>
        </div>
      </div>

      {/* MongoDB Atlas Integration & Connection Diagnostics */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        <form onSubmit={handleTestMongo} className="lg:col-span-7 glass-panel rounded-2xl p-5 space-y-4">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2.5">
              <Database className="h-5 w-5 text-cyan-400" />
              <div>
                <h2 className="text-sm font-semibold text-white">MongoDB Atlas Integration</h2>
                <p className="text-xs text-slate-400">
                  Credentials are stored securely in backend <code className="text-cyan-300">.env</code> and never exposed to the browser.
                </p>
              </div>
            </div>
            <span
              className={`rounded-full px-2.5 py-0.5 text-[11px] font-semibold border ${
                mongo.connected
                  ? 'bg-emerald-500/15 border-emerald-500/40 text-emerald-300'
                  : 'bg-amber-500/15 border-amber-500/40 text-amber-300'
              }`}
            >
              {mongo.connected ? 'CONNECTED' : 'NOT CONNECTED'}
            </span>
          </div>

          {!mongo.connected && (mongo.error || diag.remediation) && (
            <div className="flex items-start gap-2 rounded-xl border border-amber-500/35 bg-amber-950/25 p-3 text-xs text-amber-200">
              <AlertTriangle className="h-4 w-4 shrink-0 text-amber-400 mt-0.5" />
              <div className="space-y-1">
                <strong className="block">
                  Connection Diagnostic{diag.category ? ` (${diag.category})` : ''}:
                </strong>
                {mongo.error && <span className="block">{mongo.error}</span>}
                {diag.remediation && (
                  <span className="block text-amber-300/90">Fix: {diag.remediation}</span>
                )}
              </div>
            </div>
          )}

          <div>
            <label className="block text-xs font-medium text-slate-300 mb-1.5">
              MongoDB Atlas SRV Connection String
            </label>
            <input
              type="password"
              required
              value={mongoUri}
              onChange={(e) => setMongoUri(e.target.value)}
              placeholder="mongodb+srv://<username>:<password>@cluster0.xxxxx.mongodb.net/?retryWrites=true&w=majority"
              className="w-full rounded-xl bg-slate-900 border border-slate-700 px-3.5 py-2.5 text-xs text-white font-mono focus:border-cyan-500 focus:outline-none"
            />
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 items-center">
            <div>
              <label className="block text-xs font-medium text-slate-300 mb-1.5">Database Name</label>
              <input
                type="text"
                value={dbName}
                onChange={(e) => setDbName(e.target.value)}
                className="w-full rounded-xl bg-slate-900 border border-slate-700 px-3.5 py-2 text-xs text-white font-mono"
              />
            </div>
            <label className="flex items-center gap-2 text-xs text-slate-300 pt-5 cursor-pointer">
              <input
                type="checkbox"
                checked={saveToEnv}
                onChange={(e) => setSaveToEnv(e.target.checked)}
                className="rounded border-slate-600"
              />
              Persist URI to backend .env file
            </label>
          </div>

          {dbTestMsg && (
            <div
              className={`flex items-start gap-2 rounded-xl border p-3 text-xs ${
                dbTestMsg.ok
                  ? 'border-emerald-500/40 bg-emerald-950/30 text-emerald-200'
                  : 'border-rose-500/40 bg-rose-950/30 text-rose-200'
              }`}
            >
              {dbTestMsg.ok ? <CheckCircle2 className="h-4 w-4 text-emerald-400 shrink-0" /> : <AlertTriangle className="h-4 w-4 text-rose-400 shrink-0" />}
              <span>{dbTestMsg.text}</span>
            </div>
          )}

          <button
            type="submit"
            disabled={testingDb}
            className="inline-flex items-center gap-2 rounded-xl bg-gradient-to-r from-blue-600 to-cyan-600 px-4 py-2.5 text-xs font-semibold text-white hover:from-blue-500 hover:to-cyan-500 disabled:opacity-50"
          >
            {testingDb ? <Loader2 className="h-4 w-4 animate-spin" /> : <Database className="h-4 w-4" />}
            Connect & Initialize MongoDB Atlas
          </button>
        </form>

        {/* Collections Schema Summary */}
        <div className="lg:col-span-5 glass-panel rounded-2xl p-5">
          <h3 className="text-sm font-semibold text-white mb-3">MongoDB Collections & Indexes</h3>
          <div className="grid grid-cols-2 gap-2.5 text-xs">
            {[
              'users',
              'cameras',
              'uploaded_files',
              'detection_results',
              'events',
              'incident_descriptions',
              'alerts',
              'alert_rules',
              'video_metadata',
              'search_history',
              'system_logs',
              'investigation_cases',
            ].map((col) => (
              <div
                key={col}
                className="flex items-center justify-between rounded-xl border border-slate-800 bg-slate-900/60 px-3 py-2"
              >
                <span className="font-mono text-cyan-300 truncate">{col}</span>
                <span className="font-mono text-[11px] text-slate-400">
                  {mongo.connected ? collections[col] ?? 0 : '—'}
                </span>
              </div>
            ))}
          </div>
        </div>
      </div>

      {/* System Activity Logs */}
      <div className="glass-panel rounded-2xl p-5">
        <div className="flex items-center justify-between mb-4">
          <div className="flex items-center gap-2">
            <Terminal className="h-4 w-4 text-cyan-400" />
            <h3 className="text-sm font-semibold text-white">System Activity Audit Logs</h3>
          </div>
          <button
            onClick={loadSettings}
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-700 bg-slate-900 px-2.5 py-1 text-xs text-slate-300 hover:border-cyan-500/40"
          >
            <RefreshCw className="h-3 w-3" /> Refresh
          </button>
        </div>

        <div className="max-h-72 overflow-y-auto space-y-1.5 font-mono text-xs">
          {logs.map((l) => (
            <div
              key={l.log_id}
              className="flex flex-wrap items-center gap-3 rounded-lg border border-slate-800/70 bg-slate-950/70 px-3 py-2"
            >
              <span className="text-slate-500">{l.timestamp}</span>
              <span
                className={`px-1.5 py-0.5 rounded text-[10px] font-bold ${
                  l.level === 'WARNING' || l.level === 'ERROR'
                    ? 'bg-amber-500/15 text-amber-300'
                    : 'bg-cyan-500/15 text-cyan-300'
                }`}
              >
                {l.level}
              </span>
              <span className="text-blue-300">[{l.module}]</span>
              <span className="text-slate-200 flex-1">{l.action}</span>
              <span className="text-slate-500">{l.actor}</span>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}

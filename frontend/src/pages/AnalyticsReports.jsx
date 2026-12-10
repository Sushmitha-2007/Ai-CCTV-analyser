import React, { useEffect, useState, useCallback } from 'react';
import {
  BarChart3,
  CheckCircle2,
  Download,
  FileText,
  Loader2,
  ShieldCheck,
} from 'lucide-react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { api } from '../services/api';
import { useAuth } from '../context/AuthContext';
import { ErrorBanner, LoadingState, SeverityBadge } from '../components/CommonUI';

const CAT_COLORS = ['#06b6d4', '#3b82f6', '#8b5cf6', '#f59e0b', '#f43f5e', '#10b981'];

export default function AnalyticsReports() {
  const [summary, setSummary] = useState(null);
  const [events, setEvents] = useState([]);
  const [cases, setCases] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  // Dossier Form
  const { user } = useAuth();
  const [title, setTitle] = useState('Multi-Camera Security Anomaly Investigation');
  const [investigator, setInvestigator] = useState(user?.full_name || 'Commander R. Vance');
  const [notes, setNotes] = useState(
    'Automated CCTV forensic indexing compiled verified evidence clips and AI incident narratives.'
  );
  const [selectedIds, setSelectedIds] = useState([]);
  const [generating, setGenerating] = useState(false);
  const [generatedCase, setGeneratedCase] = useState(null);

  const loadAll = useCallback(async () => {
    setError('');
    try {
      const [sumRes, evRes, caseRes] = await Promise.all([
        api.getDashboardSummary(),
        api.getEvents({ limit: 50 }),
        api.getCases(),
      ]);
      setSummary(sumRes);
      setEvents(evRes.events || []);
      setCases(caseRes.cases || []);
      if ((evRes.events || []).length > 0 && selectedIds.length === 0) {
        setSelectedIds(evRes.events.slice(0, 3).map((e) => e.event_id));
      }
    } catch (err) {
      setError(err.message || 'Failed to load analytics and dossiers.');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadAll();
  }, [loadAll]);

  const toggleEvent = (eid) => {
    setSelectedIds((prev) =>
      prev.includes(eid) ? prev.filter((id) => id !== eid) : [...prev, eid]
    );
  };

  const handleGenerateReport = async (e) => {
    e.preventDefault();
    setGenerating(true);
    setError('');
    try {
      const res = await api.createCaseReport({
        title,
        investigator,
        query: 'Analytics & Forensic Dossier Compilation',
        event_ids: selectedIds,
        notes,
      });
      setGeneratedCase(res);
      await loadAll();
    } catch (err) {
      setError(err.message || 'Failed to compile report.');
    } finally {
      setGenerating(false);
    }
  };

  if (loading) return <LoadingState label="Generating surveillance analytics..." />;

  const byCategory = summary?.incident_analytics?.by_category || [];
  const camActivity = summary?.camera_activity || [];

  return (
    <div className="space-y-6">
      <ErrorBanner error={error} onRetry={loadAll} />

      {/* Charts Section */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
        <div className="glass-panel rounded-2xl p-5">
          <div className="flex items-center gap-2 mb-4">
            <BarChart3 className="h-4 w-4 text-cyan-400" />
            <h2 className="text-sm font-semibold text-white">Incidents by Classification</h2>
          </div>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={byCategory}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                <XAxis dataKey="category" stroke="#94a3b8" fontSize={10} />
                <YAxis stroke="#94a3b8" fontSize={11} allowDecimals={false} />
                <Tooltip
                  contentStyle={{
                    backgroundColor: '#0b1220',
                    borderColor: '#334155',
                    borderRadius: '10px',
                    fontSize: '12px',
                  }}
                />
                <Bar dataKey="count" radius={[6, 6, 0, 0]}>
                  {byCategory.map((entry, idx) => (
                    <Cell key={entry.category} fill={CAT_COLORS[idx % CAT_COLORS.length]} />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="glass-panel rounded-2xl p-5">
          <div className="flex items-center gap-2 mb-4">
            <BarChart3 className="h-4 w-4 text-blue-400" />
            <h2 className="text-sm font-semibold text-white">Events per Camera Node</h2>
          </div>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={camActivity}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                <XAxis dataKey="camera_id" stroke="#94a3b8" fontSize={11} />
                <YAxis stroke="#94a3b8" fontSize={11} allowDecimals={false} />
                <Tooltip
                  contentStyle={{
                    backgroundColor: '#0b1220',
                    borderColor: '#334155',
                    borderRadius: '10px',
                    fontSize: '12px',
                  }}
                />
                <Bar dataKey="events_count" name="Events" fill="#06b6d4" radius={[6, 6, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      {/* Forensic Case Dossier Builder */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        <form onSubmit={handleGenerateReport} className="lg:col-span-7 glass-panel rounded-2xl p-5 space-y-4">
          <div className="flex items-center gap-2.5">
            <FileText className="h-5 w-5 text-cyan-400" />
            <div>
              <h2 className="text-sm font-semibold text-white">Generate Official Forensic Case Dossier</h2>
              <p className="text-xs text-slate-400">Compile selected incident exhibits into signed Markdown & Printable HTML reports</p>
            </div>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <div>
              <label className="block text-xs text-slate-400 mb-1">Investigation Title</label>
              <input
                required
                value={title}
                onChange={(e) => setTitle(e.target.value)}
                className="w-full rounded-xl bg-slate-900 border border-slate-700 px-3 py-2 text-xs text-white"
              />
            </div>
            <div>
              <label className="block text-xs text-slate-400 mb-1">Lead Investigator</label>
              <input
                required
                value={investigator}
                onChange={(e) => setInvestigator(e.target.value)}
                className="w-full rounded-xl bg-slate-900 border border-slate-700 px-3 py-2 text-xs text-white"
              />
            </div>
          </div>

          <div>
            <label className="block text-xs text-slate-400 mb-1">Executive Findings Notes</label>
            <textarea
              rows={2}
              value={notes}
              onChange={(e) => setNotes(e.target.value)}
              className="w-full rounded-xl bg-slate-900 border border-slate-700 p-3 text-xs text-white"
            />
          </div>

          <div>
            <label className="block text-xs text-slate-400 mb-2">
              Select Evidence Exhibits ({selectedIds.length} selected)
            </label>
            <div className="max-h-52 overflow-y-auto space-y-1.5 pr-1">
              {events.map((ev) => {
                const checked = selectedIds.includes(ev.event_id);
                return (
                  <label
                    key={ev.event_id}
                    className={`flex items-center justify-between gap-2 rounded-xl border p-2.5 cursor-pointer text-xs transition ${
                      checked
                        ? 'border-cyan-500/40 bg-cyan-500/10'
                        : 'border-slate-800 bg-slate-900/50 hover:border-slate-700'
                    }`}
                  >
                    <div className="flex items-center gap-2.5 min-w-0">
                      <input
                        type="checkbox"
                        checked={checked}
                        onChange={() => toggleEvent(ev.event_id)}
                        className="rounded border-slate-600 text-cyan-500"
                      />
                      <span className="font-mono text-cyan-300">{ev.camera_id}</span>
                      <span className="truncate text-slate-200">{ev.title}</span>
                    </div>
                    <SeverityBadge severity={ev.severity} />
                  </label>
                );
              })}
            </div>
          </div>

          <button
            type="submit"
            disabled={generating || selectedIds.length === 0}
            className="inline-flex items-center gap-2 rounded-xl bg-gradient-to-r from-blue-600 to-cyan-600 px-5 py-2.5 text-xs font-semibold text-white hover:from-blue-500 hover:to-cyan-500 disabled:opacity-50"
          >
            {generating ? <Loader2 className="h-4 w-4 animate-spin" /> : <ShieldCheck className="h-4 w-4" />}
            Compile Case Dossier
          </button>

          {generatedCase && (
            <div className="rounded-xl border border-emerald-500/40 bg-emerald-950/30 p-4 space-y-3">
              <div className="flex items-center gap-2 text-xs font-semibold text-emerald-300">
                <CheckCircle2 className="h-4 w-4" />
                Case Dossier Generated: <span className="font-mono">{generatedCase.case_id}</span>
              </div>
              <div className="flex flex-wrap gap-2">
                <a
                  href={api.getReportDownloadUrl(generatedCase.case_id, 'html')}
                  target="_blank"
                  rel="noreferrer"
                  className="inline-flex items-center gap-1.5 rounded-lg bg-emerald-500/20 border border-emerald-500/40 px-3 py-1.5 text-xs font-semibold text-emerald-200 hover:bg-emerald-500/30"
                >
                  <Download className="h-3.5 w-3.5" /> Download HTML Dossier
                </a>
                <a
                  href={api.getReportDownloadUrl(generatedCase.case_id, 'md')}
                  target="_blank"
                  rel="noreferrer"
                  className="inline-flex items-center gap-1.5 rounded-lg bg-slate-800 border border-slate-700 px-3 py-1.5 text-xs font-semibold text-slate-200 hover:border-cyan-500/40"
                >
                  <Download className="h-3.5 w-3.5" /> Download Markdown (.md)
                </a>
              </div>
            </div>
          )}
        </form>

        {/* Archived Cases List */}
        <div className="lg:col-span-5 glass-panel rounded-2xl p-5">
          <h3 className="text-sm font-semibold text-white mb-3">Archived Investigation Cases ({cases.length})</h3>
          {cases.length === 0 ? (
            <p className="text-xs text-slate-500 py-8 text-center">No forensic case dossiers compiled yet.</p>
          ) : (
            <div className="space-y-3 max-h-[420px] overflow-y-auto pr-1">
              {cases.map((c) => (
                <div key={c.case_id} className="rounded-xl border border-slate-800 bg-slate-900/60 p-3.5 space-y-2">
                  <div className="flex items-center justify-between">
                    <span className="font-mono text-xs font-bold text-cyan-300">{c.case_id}</span>
                    <span className="text-[11px] font-mono text-slate-400">{c.created_at}</span>
                  </div>
                  <p className="text-xs font-semibold text-white">{c.title}</p>
                  <p className="text-[11px] text-slate-400">
                    Lead: {c.investigator_name} · {(c.event_ids || []).length} exhibits
                  </p>
                  <div className="flex gap-2 pt-1">
                    <a
                      href={api.getReportDownloadUrl(c.case_id, 'html')}
                      target="_blank"
                      rel="noreferrer"
                      className="text-[11px] text-cyan-400 hover:underline"
                    >
                      HTML Report
                    </a>
                    <a
                      href={api.getReportDownloadUrl(c.case_id, 'md')}
                      target="_blank"
                      rel="noreferrer"
                      className="text-[11px] text-slate-400 hover:underline"
                    >
                      Markdown
                    </a>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}

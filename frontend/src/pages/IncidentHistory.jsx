import React, { useEffect, useState, useCallback } from 'react';
import {
  Clock,
  Download,
  Eye,
  History,
  Search,
  X,
} from 'lucide-react';
import { api } from '../services/api';
import {
  ClipPlayer,
  EmptyState,
  ErrorBanner,
  LoadingState,
  SeverityBadge,
  StatusBadge,
} from '../components/CommonUI';

export default function IncidentHistory() {
  const [events, setEvents] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [search, setSearch] = useState('');
  const [statusFilter, setStatusFilter] = useState('ALL');
  const [selectedEvent, setSelectedEvent] = useState(null);
  const [notesInput, setNotesInput] = useState('');
  const [savingNotes, setSavingNotes] = useState(false);

  const loadHistory = useCallback(async () => {
    setError('');
    try {
      const res = await api.getEvents({
        status: statusFilter,
        search: search || undefined,
        limit: 200,
      });
      setEvents(res.events || []);
    } catch (err) {
      setError(err.message || 'Failed to load incident history.');
    } finally {
      setLoading(false);
    }
  }, [statusFilter, search]);

  useEffect(() => {
    loadHistory();
  }, [loadHistory]);

  const exportCsv = () => {
    const headers = ['event_id', 'timestamp', 'camera_id', 'category', 'severity', 'status', 'title', 'zone_breached', 'confidence'];
    const rows = events.map((ev) =>
      headers.map((h) => `"${String(ev[h] ?? '').replace(/"/g, '""')}"`).join(',')
    );
    const csv = [headers.join(','), ...rows].join('\n');
    const blob = new Blob([csv], { type: 'text/csv;charset=utf-8;' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `iq_ai_incident_history_${new Date().toISOString().slice(0, 10)}.csv`;
    a.click();
    URL.revokeObjectURL(url);
  };

  const handleOpenDetail = (ev) => {
    setSelectedEvent(ev);
    setNotesInput(ev.investigation_notes || '');
  };

  const handleSaveDetail = async (newStatus) => {
    if (!selectedEvent) return;
    setSavingNotes(true);
    try {
      const res = await api.updateEventStatus(selectedEvent.event_id, newStatus, notesInput);
      setSelectedEvent(res.event);
      setEvents((prev) =>
        prev.map((e) => (e.event_id === selectedEvent.event_id ? res.event : e))
      );
    } catch (err) {
      setError(err.message);
    } finally {
      setSavingNotes(false);
    }
  };

  return (
    <div className="space-y-5">
      <ErrorBanner error={error} onRetry={loadHistory} />

      {/* Toolbar */}
      <div className="glass-panel rounded-2xl p-4 flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-3 flex-1">
          <div className="relative min-w-[240px] flex-1 max-w-md">
            <Search className="absolute left-3.5 top-2.5 h-4 w-4 text-slate-400" />
            <input
              type="text"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search historical events by keyword, zone, or object..."
              className="w-full rounded-xl bg-slate-900 border border-slate-700 pl-10 pr-4 py-2 text-xs text-white focus:border-cyan-500 focus:outline-none"
            />
          </div>

          <select
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            className="rounded-xl bg-slate-900 border border-slate-700 px-3 py-2 text-xs text-white focus:border-cyan-500 focus:outline-none"
          >
            <option value="ALL">All Statuses</option>
            <option value="NEW">NEW</option>
            <option value="INVESTIGATING">INVESTIGATING</option>
            <option value="RESOLVED">RESOLVED</option>
            <option value="FALSE_POSITIVE">FALSE_POSITIVE</option>
          </select>
        </div>

        <button
          onClick={exportCsv}
          disabled={events.length === 0}
          className="inline-flex items-center gap-1.5 rounded-xl border border-slate-700 bg-slate-900 px-3.5 py-2 text-xs font-semibold text-slate-200 hover:border-cyan-500/40 disabled:opacity-40"
        >
          <Download className="h-3.5 w-3.5 text-cyan-400" />
          Export CSV Ledger
        </button>
      </div>

      {/* Table */}
      {loading ? (
        <LoadingState label="Querying historical incident ledger..." />
      ) : events.length === 0 ? (
        <EmptyState
          icon={History}
          title="No Historical Records Found"
          description="No surveillance events match your current search criteria."
        />
      ) : (
        <div className="glass-panel rounded-2xl overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="bg-slate-900/90 text-slate-400 border-b border-slate-800 uppercase tracking-wider text-[10px]">
                <tr>
                  <th className="px-4 py-3.5">Event ID</th>
                  <th className="px-4 py-3.5">Timestamp</th>
                  <th className="px-4 py-3.5">Camera</th>
                  <th className="px-4 py-3.5">Incident & Zone</th>
                  <th className="px-4 py-3.5">Category</th>
                  <th className="px-4 py-3.5">Severity</th>
                  <th className="px-4 py-3.5">Status</th>
                  <th className="px-4 py-3.5 text-right">Inspect</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/70">
                {events.map((ev) => (
                  <tr key={ev.event_id} className="hover:bg-slate-900/50 transition">
                    <td className="px-4 py-3 font-mono text-slate-300 whitespace-nowrap">{ev.event_id}</td>
                    <td className="px-4 py-3 font-mono text-slate-400 whitespace-nowrap">{ev.timestamp}</td>
                    <td className="px-4 py-3">
                      <span className="font-mono font-semibold text-cyan-300">{ev.camera_id}</span>
                    </td>
                    <td className="px-4 py-3 max-w-xs">
                      <p className="font-semibold text-slate-100 truncate">{ev.title}</p>
                      <p className="text-[11px] text-slate-400 truncate">{ev.zone_breached}</p>
                    </td>
                    <td className="px-4 py-3 text-slate-300">{ev.category}</td>
                    <td className="px-4 py-3">
                      <SeverityBadge severity={ev.severity} />
                    </td>
                    <td className="px-4 py-3">
                      <StatusBadge status={ev.status} />
                    </td>
                    <td className="px-4 py-3 text-right">
                      <button
                        onClick={() => handleOpenDetail(ev)}
                        className="inline-flex items-center gap-1 rounded-lg border border-slate-700 bg-slate-800/70 px-2.5 py-1 text-[11px] font-medium text-cyan-300 hover:border-cyan-500/40"
                      >
                        <Eye className="h-3.5 w-3.5" /> Evidence
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* Detail Modal */}
      {selectedEvent && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/80 backdrop-blur-sm p-4">
          <div className="w-full max-w-2xl glass-panel rounded-2xl p-6 space-y-4 max-h-[90vh] overflow-y-auto">
            <div className="flex items-start justify-between gap-3">
              <div>
                <div className="flex items-center gap-2 mb-1">
                  <span className="font-mono text-xs font-bold text-cyan-300">{selectedEvent.camera_id}</span>
                  <SeverityBadge severity={selectedEvent.severity} />
                  <StatusBadge status={selectedEvent.status} />
                </div>
                <h3 className="text-base font-semibold text-white">{selectedEvent.title}</h3>
                <p className="text-xs text-slate-400 flex items-center gap-1.5 mt-1 font-mono">
                  <Clock className="h-3.5 w-3.5" /> {selectedEvent.timestamp} · {selectedEvent.zone_breached}
                </p>
              </div>
              <button onClick={() => setSelectedEvent(null)} className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-800">
                <X className="h-5 w-5" />
              </button>
            </div>

            <ClipPlayer clipPath={selectedEvent.clip_path} thumbnailPath={selectedEvent.thumbnail_path} title={selectedEvent.title} />

            <div className="rounded-xl bg-slate-900/80 border border-slate-800 p-3.5 text-xs text-slate-200 leading-relaxed">
              <strong className="text-cyan-300 block mb-1">AI Forensic Description:</strong>
              {selectedEvent.description}
            </div>

            <div>
              <label className="block text-xs font-medium text-slate-300 mb-1.5">Investigator Notes</label>
              <textarea
                rows={3}
                value={notesInput}
                onChange={(e) => setNotesInput(e.target.value)}
                placeholder="Record badge verification, suspect details, or follow-up actions..."
                className="w-full rounded-xl bg-slate-900 border border-slate-700 p-3 text-xs text-white focus:border-cyan-500 focus:outline-none"
              />
            </div>

            <div className="flex flex-wrap justify-end gap-2">
              {['INVESTIGATING', 'RESOLVED', 'FALSE_POSITIVE'].map((st) => (
                <button
                  key={st}
                  disabled={savingNotes}
                  onClick={() => handleSaveDetail(st)}
                  className="rounded-xl border border-slate-700 bg-slate-800 px-3.5 py-2 text-xs font-semibold text-slate-200 hover:border-cyan-500/40"
                >
                  Save as {st}
                </button>
              ))}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

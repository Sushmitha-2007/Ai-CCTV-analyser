import React, { useEffect, useState, useCallback } from 'react';
import {
  Clock,
  History,
  Loader2,
  MapPin,
  Search,
  Sparkles,
  Trash2,
} from 'lucide-react';
import { api } from '../services/api';
import {
  ClipPlayer,
  EmptyState,
  ErrorBanner,
  SeverityBadge,
  StatusBadge,
} from '../components/CommonUI';

const EXAMPLE_QUERIES = [
  'Find a person entering the main gate between 10 PM and 11 PM',
  'Show vehicles detected near the parking area',
  'Find suspicious activities from Camera 02',
  'Show all incidents recorded yesterday',
  'Unattended duffle bag in the reception lobby',
];

export default function NaturalLanguageSearch() {
  const [query, setQuery] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [result, setResult] = useState(null);
  const [history, setHistory] = useState([]);
  const [cameras, setCameras] = useState([]);

  const camMap = Object.fromEntries(cameras.map((c) => [c.camera_id, c]));

  const loadMeta = useCallback(async () => {
    try {
      const [hRes, cRes] = await Promise.all([api.getSearchHistory(15), api.getCameras()]);
      setHistory(hRes.history || []);
      setCameras(cRes.cameras || []);
    } catch {
      // non-fatal
    }
  }, []);

  useEffect(() => {
    loadMeta();
  }, [loadMeta]);

  const executeSearch = async (qText) => {
    const clean = (qText || query).trim();
    if (!clean) return;
    setQuery(clean);
    setLoading(true);
    setError('');
    try {
      const res = await api.searchNLP(clean, 12);
      setResult(res);
      await loadMeta();
    } catch (err) {
      setError(err.message || 'Natural language search failed.');
    } finally {
      setLoading(false);
    }
  };

  const handleSubmit = (e) => {
    e.preventDefault();
    executeSearch(query);
  };

  const handleDeleteHistory = async (queryId) => {
    try {
      await api.deleteSearchHistory(queryId);
      setHistory((prev) => prev.filter((h) => h.query_id !== queryId));
    } catch {
      // ignore
    }
  };

  return (
    <div className="space-y-6">
      {/* Search Hero Box */}
      <div className="glass-panel rounded-2xl p-6">
        <div className="flex items-center gap-3 mb-4">
          <div className="rounded-xl bg-gradient-to-br from-cyan-500/20 to-blue-600/20 border border-cyan-500/40 p-2.5 text-cyan-300">
            <Search className="h-5 w-5" />
          </div>
          <div>
            <h2 className="text-base font-semibold text-white">Natural-Language Surveillance Video Search</h2>
            <p className="text-xs text-slate-400">
              Query recorded CCTV logs & evidence clips in plain English — powered by IQ_AI InvestigatorQueryEngine
            </p>
          </div>
        </div>

        <form onSubmit={handleSubmit} className="flex flex-col sm:flex-row gap-3">
          <div className="relative flex-1">
            <Search className="absolute left-4 top-3.5 h-4 w-4 text-slate-400" />
            <input
              type="text"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="e.g., Find a person entering the main gate between 10 PM and 11 PM..."
              className="w-full rounded-xl bg-slate-950/90 border border-slate-700/80 pl-11 pr-4 py-3 text-sm text-white placeholder-slate-500 focus:border-cyan-500 focus:outline-none"
            />
          </div>
          <button
            type="submit"
            disabled={loading || !query.trim()}
            className="inline-flex items-center justify-center gap-2 rounded-xl bg-gradient-to-r from-blue-600 to-cyan-600 px-6 py-3 text-sm font-semibold text-white hover:from-blue-500 hover:to-cyan-500 transition disabled:opacity-50"
          >
            {loading ? <Loader2 className="h-4 w-4 animate-spin" /> : <Sparkles className="h-4 w-4" />}
            Search Footage
          </button>
        </form>

        {/* Suggested Queries */}
        <div className="mt-4 flex flex-wrap gap-2">
          {EXAMPLE_QUERIES.map((ex) => (
            <button
              key={ex}
              type="button"
              onClick={() => executeSearch(ex)}
              className="rounded-lg border border-slate-800 bg-slate-900/70 px-3 py-1.5 text-xs text-slate-300 hover:border-cyan-500/40 hover:text-cyan-300 transition text-left"
            >
              “{ex}”
            </button>
          ))}
        </div>
      </div>

      <ErrorBanner error={error} onRetry={() => executeSearch(query)} />

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        {/* Main Results Column */}
        <div className="lg:col-span-9 space-y-5">
          {loading ? (
            <div className="glass-panel rounded-2xl p-12 flex flex-col items-center justify-center text-slate-400">
              <Loader2 className="h-8 w-8 animate-spin text-cyan-400 mb-3" />
              <p className="text-sm font-medium">Parsing investigator query & retrieving video evidence...</p>
            </div>
          ) : result ? (
            <>
              {/* Parsed Intent & Investigator Summary */}
              <div className="glass-panel rounded-2xl p-5 space-y-3">
                <div className="flex flex-wrap items-center gap-2 text-xs">
                  <span className="font-semibold text-slate-300">Extracted Intent:</span>
                  <span className="rounded-md bg-cyan-500/15 border border-cyan-500/30 px-2.5 py-0.5 font-mono text-cyan-300">
                    Camera: {result.parsed_intent?.camera_id || 'All Cameras'}
                  </span>
                  <span className="rounded-md bg-blue-500/15 border border-blue-500/30 px-2.5 py-0.5 text-blue-300">
                    Category: {result.parsed_intent?.category || 'Any'}
                  </span>
                  {result.parsed_intent?.time_window && (
                    <span className="rounded-md bg-indigo-500/15 border border-indigo-500/30 px-2.5 py-0.5 text-indigo-300">
                      Window: {result.parsed_intent.time_window}
                    </span>
                  )}
                  <span className="ml-auto text-slate-400 font-semibold">
                    {result.total_matches} match(es)
                  </span>
                </div>

                <div className="rounded-xl bg-slate-900/80 border border-slate-800 p-4 text-sm text-slate-200 leading-relaxed">
                  <div className="flex items-center gap-1.5 text-xs font-semibold text-cyan-300 mb-1">
                    <Sparkles className="h-3.5 w-3.5" /> Grounded AI Investigation Summary
                  </div>
                  {result.investigator_summary}
                </div>
              </div>

              {/* Video Evidence Matches */}
              {result.evidence_events?.length > 0 ? (
                <div className="space-y-4">
                  {result.evidence_events.map((ev) => {
                    const cam = camMap[ev.camera_id];
                    return (
                      <div key={ev.event_id} className="glass-card rounded-2xl p-4 flex flex-col md:flex-row gap-5">
                        <div className="md:w-72 shrink-0">
                          <ClipPlayer clipPath={ev.clip_path} thumbnailPath={ev.thumbnail_path} title={ev.title} />
                        </div>

                        <div className="flex-1 flex flex-col justify-between space-y-3">
                          <div>
                            <div className="flex flex-wrap items-center justify-between gap-2 mb-2">
                              <div className="flex flex-wrap items-center gap-2">
                                <span className="font-mono text-xs font-bold text-cyan-300 bg-cyan-500/10 border border-cyan-500/30 px-2 py-0.5 rounded">
                                  {ev.camera_id}
                                </span>
                                <SeverityBadge severity={ev.severity} />
                                <StatusBadge status={ev.status} />
                              </div>

                              {ev.relevance_score !== undefined && (
                                <span className="rounded-full bg-emerald-500/15 border border-emerald-500/30 px-2.5 py-0.5 text-[11px] font-semibold text-emerald-300">
                                  {Math.round(ev.relevance_score * 100)}% Relevance
                                </span>
                              )}
                            </div>

                            <h3 className="text-base font-semibold text-white">{ev.title}</h3>
                            <div className="flex flex-wrap items-center gap-3 text-xs text-slate-400 mt-1">
                              <span className="flex items-center gap-1">
                                <MapPin className="h-3.5 w-3.5 text-cyan-400" />
                                {cam ? `${cam.name} (${cam.location})` : ev.zone_breached}
                              </span>
                              <span className="flex items-center gap-1 font-mono">
                                <Clock className="h-3.5 w-3.5 text-blue-400" />
                                {ev.timestamp}
                              </span>
                            </div>

                            <p className="mt-3 text-xs text-slate-300 leading-relaxed">{ev.description}</p>
                          </div>

                          <div className="flex flex-wrap items-center justify-between gap-2 pt-2 border-t border-slate-800 text-[11px] text-slate-400">
                            <span>
                              Zone: <strong className="text-slate-200">{ev.zone_breached}</strong> · Dwell:{' '}
                              <strong className="text-slate-200">{ev.dwell_time_seconds}s</strong>
                            </span>
                            <span className="font-mono text-slate-500">{ev.event_id}</span>
                          </div>
                        </div>
                      </div>
                    );
                  })}
                </div>
              ) : (
                <EmptyState
                  icon={Search}
                  title="No Matching Surveillance Clips"
                  description="No recorded incidents matched the extracted camera, category, or time parameters of your query."
                />
              )}
            </>
          ) : (
            <EmptyState
              icon={Search}
              title="Ready for Forensic Investigation"
              description="Enter a natural-language query above or select an example prompt to retrieve timestamped CCTV evidence clips."
            />
          )}
        </div>

        {/* Search History Sidebar */}
        <div className="lg:col-span-3 glass-panel rounded-2xl p-4 h-fit">
          <div className="flex items-center gap-2 mb-3 pb-2.5 border-b border-slate-800">
            <History className="h-4 w-4 text-cyan-400" />
            <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-300">Search History</h3>
          </div>
          {history.length === 0 ? (
            <p className="text-xs text-slate-500 py-4 text-center">No recent searches logged.</p>
          ) : (
            <div className="space-y-2 max-h-[520px] overflow-y-auto pr-1">
              {history.map((h) => (
                <div
                  key={h.query_id}
                  className="group rounded-xl border border-slate-800/80 bg-slate-900/60 p-2.5 hover:border-cyan-500/35 transition"
                >
                  <div className="flex items-start justify-between gap-2">
                    <button
                      onClick={() => executeSearch(h.query_text)}
                      className="text-left text-xs font-medium text-slate-200 hover:text-cyan-300 line-clamp-2"
                    >
                      {h.query_text}
                    </button>
                    <button
                      onClick={() => handleDeleteHistory(h.query_id)}
                      className="opacity-0 group-hover:opacity-100 text-slate-500 hover:text-rose-400 p-0.5 transition"
                    >
                      <Trash2 className="h-3.5 w-3.5" />
                    </button>
                  </div>
                  <div className="mt-1.5 flex items-center justify-between text-[10px] text-slate-500">
                    <span>{h.results_count} results</span>
                    <span className="font-mono">{h.executed_at?.slice(11, 19)}</span>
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

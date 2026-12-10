import React, { useEffect, useState, useCallback } from 'react';
import {
  Calendar,
  Clock,
  Filter,
  Loader2,
  MessageSquare,
  Send,
  ShieldAlert,
  Sparkles,
  Upload,
} from 'lucide-react';
import { api, getThumbnailUrl } from '../services/api';
import {
  ClipPlayer,
  EmptyState,
  ErrorBanner,
  LoadingState,
  SeverityBadge,
  StatusBadge,
} from '../components/CommonUI';

export default function IncidentDetection() {
  const [events, setEvents] = useState([]);
  const [cameras, setCameras] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  // Filters
  const [cameraFilter, setCameraFilter] = useState('ALL');
  const [categoryFilter, setCategoryFilter] = useState('ALL');
  const [severityFilter, setSeverityFilter] = useState('ALL');
  const [dateFilter, setDateFilter] = useState('');

  // Video Upload & AI Video-QA State
  const [uploadCam, setUploadCam] = useState('CAM-01');
  const [analyzing, setAnalyzing] = useState(false);
  const [videoAnalysis, setVideoAnalysis] = useState(null);
  const [qaPrompt, setQaPrompt] = useState('');
  const [qaAnswer, setQaAnswer] = useState('');
  const [qaLoading, setQaLoading] = useState(false);

  const camMap = Object.fromEntries(cameras.map((c) => [c.camera_id, c]));

  const loadData = useCallback(async () => {
    setError('');
    try {
      const [evRes, camRes] = await Promise.all([
        api.getEvents({
          camera_id: cameraFilter,
          category: categoryFilter,
          severity: severityFilter,
          start_date: dateFilter || undefined,
          end_date: dateFilter || undefined,
        }),
        api.getCameras(),
      ]);
      setEvents(evRes.events || []);
      setCameras(camRes.cameras || []);
    } catch (err) {
      setError(err.message || 'Failed to load AI incident feed.');
    } finally {
      setLoading(false);
    }
  }, [cameraFilter, categoryFilter, severityFilter, dateFilter]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const handleStatusChange = async (eventId, newStatus) => {
    try {
      await api.updateEventStatus(eventId, newStatus);
      setEvents((prev) => prev.map((e) => (e.event_id === eventId ? { ...e, status: newStatus } : e)));
    } catch (err) {
      setError(err.message);
    }
  };

  const handleVideoUpload = async (e) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setAnalyzing(true);
    setError('');
    setQaAnswer('');
    try {
      const res = await api.analyzeVideo(file, uploadCam);
      setVideoAnalysis(res);
      await loadData();
    } catch (err) {
      setError(err.message || 'Video analysis failed.');
    } finally {
      setAnalyzing(false);
    }
  };

  const handleAskVideo = async (e) => {
    e.preventDefault();
    if (!videoAnalysis?.video_id || !qaPrompt.trim()) return;
    setQaLoading(true);
    try {
      const res = await api.askVideoQuestion(videoAnalysis.video_id, qaPrompt);
      setQaAnswer(res.answer);
    } catch (err) {
      setError(err.message);
    } finally {
      setQaLoading(false);
    }
  };

  return (
    <div className="space-y-6">
      <ErrorBanner error={error} onRetry={loadData} />

      {/* Video Upload & AI Detection Pipeline Card */}
      <div className="glass-panel rounded-2xl p-5">
        <div className="flex flex-wrap items-center justify-between gap-4 mb-4">
          <div className="flex items-center gap-3">
            <div className="rounded-xl bg-blue-500/15 border border-blue-500/30 p-2.5 text-blue-400">
              <Upload className="h-5 w-5" />
            </div>
            <div>
              <h2 className="text-sm font-semibold text-white">AI Video Ingestion & Incident Analyzer</h2>
              <p className="text-xs text-slate-400">
                Upload real CCTV footage (.mp4, .avi, .mov) to run YOLO object tracking, Vision Analytics, and LLM narration.
              </p>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2.5">
            <select
              value={uploadCam}
              onChange={(e) => setUploadCam(e.target.value)}
              className="rounded-xl bg-slate-900 border border-slate-700 px-3 py-2 text-xs text-white focus:border-cyan-500 focus:outline-none"
            >
              {cameras.map((c) => (
                <option key={c.camera_id} value={c.camera_id}>
                  {c.camera_id} · {c.name}
                </option>
              ))}
            </select>

            <label className="cursor-pointer inline-flex items-center gap-2 rounded-xl bg-gradient-to-r from-blue-600 to-cyan-600 px-4 py-2 text-xs font-semibold text-white hover:from-blue-500 hover:to-cyan-500 transition">
              {analyzing ? <Loader2 className="h-4 w-4 animate-spin" /> : <Upload className="h-4 w-4" />}
              {analyzing ? 'Processing Frames...' : 'Upload & Analyze Video'}
              <input type="file" accept=".mp4,.avi,.mov,.mkv" onChange={handleVideoUpload} className="hidden" disabled={analyzing} />
            </label>
          </div>
        </div>

        {videoAnalysis && (
          <div className="mt-4 pt-4 border-t border-slate-800 space-y-4">
            <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
              <div className="rounded-xl bg-slate-900/70 border border-slate-800 p-3">
                <span className="text-[11px] text-slate-400">Video Duration</span>
                <p className="text-lg font-bold text-white">{videoAnalysis.duration_formatted}</p>
              </div>
              <div className="rounded-xl bg-slate-900/70 border border-slate-800 p-3">
                <span className="text-[11px] text-slate-400">People Frames</span>
                <p className="text-lg font-bold text-cyan-300">{videoAnalysis.object_counts?.person || 0}</p>
              </div>
              <div className="rounded-xl bg-slate-900/70 border border-slate-800 p-3">
                <span className="text-[11px] text-slate-400">Vehicle Frames</span>
                <p className="text-lg font-bold text-blue-300">
                  {(videoAnalysis.object_counts?.car || 0) + (videoAnalysis.object_counts?.truck || 0)}
                </p>
              </div>
              <div className="rounded-xl bg-slate-900/70 border border-slate-800 p-3">
                <span className="text-[11px] text-slate-400">Incidents Indexed</span>
                <p className="text-lg font-bold text-amber-300">{videoAnalysis.created_events?.length || 0}</p>
              </div>
            </div>

            {videoAnalysis.keyframes?.length > 0 && (
              <div>
                <p className="text-xs font-medium text-slate-300 mb-2">YOLO Annotated Keyframes</p>
                <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-2.5">
                  {videoAnalysis.keyframes.map((kf, idx) => (
                    <div key={idx} className="rounded-lg overflow-hidden border border-slate-800 bg-slate-950">
                      <img
                        src={getThumbnailUrl(kf.thumbnail_filename)}
                        alt={kf.description}
                        className="w-full aspect-video object-cover"
                      />
                      <div className="p-1.5 text-[10px] text-slate-400 truncate">
                        <span className="text-cyan-300 font-mono">{kf.timecode}</span> {kf.description}
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            )}

            {/* Video-QA Prompt Box */}
            <form onSubmit={handleAskVideo} className="flex flex-col sm:flex-row gap-2.5">
              <div className="relative flex-1">
                <MessageSquare className="absolute left-3.5 top-3 h-4 w-4 text-cyan-400" />
                <input
                  type="text"
                  value={qaPrompt}
                  onChange={(e) => setQaPrompt(e.target.value)}
                  placeholder="Ask AI about this uploaded video (e.g., 'What happened?', 'Did anyone loiter?')..."
                  className="w-full rounded-xl bg-slate-900 border border-slate-700 pl-10 pr-4 py-2.5 text-xs text-white focus:border-cyan-500 focus:outline-none"
                />
              </div>
              <button
                type="submit"
                disabled={qaLoading}
                className="inline-flex items-center justify-center gap-1.5 rounded-xl bg-cyan-500/20 border border-cyan-500/40 px-4 py-2.5 text-xs font-semibold text-cyan-300 hover:bg-cyan-500/30"
              >
                {qaLoading ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Send className="h-3.5 w-3.5" />}
                Ask Video AI
              </button>
            </form>

            {qaAnswer && (
              <div className="rounded-xl border border-cyan-500/30 bg-cyan-950/20 p-4 text-xs text-slate-200 whitespace-pre-line leading-relaxed">
                <div className="flex items-center gap-1.5 font-semibold text-cyan-300 mb-1.5">
                  <Sparkles className="h-3.5 w-3.5" /> Video-QA Analysis
                </div>
                {qaAnswer}
              </div>
            )}
          </div>
        )}
      </div>

      {/* Filters Toolbar */}
      <div className="glass-panel rounded-2xl p-4 flex flex-wrap items-center gap-3">
        <div className="flex items-center gap-2 text-xs font-semibold text-slate-300 mr-2">
          <Filter className="h-4 w-4 text-cyan-400" /> Filters:
        </div>

        <select
          value={cameraFilter}
          onChange={(e) => setCameraFilter(e.target.value)}
          className="rounded-xl bg-slate-900 border border-slate-700 px-3 py-2 text-xs text-white focus:border-cyan-500 focus:outline-none"
        >
          <option value="ALL">All Cameras</option>
          {cameras.map((c) => (
            <option key={c.camera_id} value={c.camera_id}>
              {c.camera_id} · {c.name}
            </option>
          ))}
        </select>

        <select
          value={categoryFilter}
          onChange={(e) => setCategoryFilter(e.target.value)}
          className="rounded-xl bg-slate-900 border border-slate-700 px-3 py-2 text-xs text-white focus:border-cyan-500 focus:outline-none"
        >
          <option value="ALL">All Categories</option>
          <option value="INTRUSION">INTRUSION</option>
          <option value="LOITERING">LOITERING</option>
          <option value="UNATTENDED_OBJECT">UNATTENDED_OBJECT</option>
          <option value="CROWD_SURGE">CROWD_SURGE</option>
          <option value="SUSPICIOUS_MOTION">SUSPICIOUS_MOTION</option>
          <option value="NORMAL">NORMAL</option>
        </select>

        <select
          value={severityFilter}
          onChange={(e) => setSeverityFilter(e.target.value)}
          className="rounded-xl bg-slate-900 border border-slate-700 px-3 py-2 text-xs text-white focus:border-cyan-500 focus:outline-none"
        >
          <option value="ALL">All Severities</option>
          <option value="CRITICAL">CRITICAL</option>
          <option value="HIGH">HIGH</option>
          <option value="MEDIUM">MEDIUM</option>
          <option value="LOW">LOW</option>
        </select>

        <div className="relative">
          <Calendar className="absolute left-3 top-2.5 h-3.5 w-3.5 text-slate-400 pointer-events-none" />
          <input
            type="date"
            value={dateFilter}
            onChange={(e) => setDateFilter(e.target.value)}
            className="rounded-xl bg-slate-900 border border-slate-700 pl-8 pr-3 py-2 text-xs text-white focus:border-cyan-500 focus:outline-none"
          />
        </div>

        {(cameraFilter !== 'ALL' || categoryFilter !== 'ALL' || severityFilter !== 'ALL' || dateFilter) && (
          <button
            onClick={() => {
              setCameraFilter('ALL');
              setCategoryFilter('ALL');
              setSeverityFilter('ALL');
              setDateFilter('');
            }}
            className="text-xs text-cyan-400 hover:text-cyan-300 px-2"
          >
            Clear Filters
          </button>
        )}
      </div>

      {/* Incident List */}
      {loading ? (
        <LoadingState label="Fetching detected AI incidents..." />
      ) : events.length === 0 ? (
        <EmptyState
          icon={ShieldAlert}
          title="No Incidents Match Filters"
          description="Try relaxing your category, severity, camera, or date filter to inspect all recorded surveillance events."
        />
      ) : (
        <div className="grid grid-cols-1 xl:grid-cols-2 gap-5">
          {events.map((ev) => {
            const camInfo = camMap[ev.camera_id];
            return (
              <div key={ev.event_id} className="glass-card rounded-2xl p-4 flex flex-col sm:flex-row gap-4">
                <div className="sm:w-56 shrink-0">
                  <ClipPlayer clipPath={ev.clip_path} thumbnailPath={ev.thumbnail_path} title={ev.title} />
                </div>

                <div className="flex-1 min-w-0 flex flex-col justify-between space-y-3">
                  <div>
                    <div className="flex flex-wrap items-center gap-2 mb-1.5">
                      <span className="font-mono text-[11px] font-bold text-cyan-300 bg-cyan-500/10 border border-cyan-500/30 px-2 py-0.5 rounded">
                        {ev.camera_id}
                      </span>
                      <span className="rounded bg-slate-800 px-2 py-0.5 text-[10px] font-semibold text-slate-300">
                        {ev.category}
                      </span>
                      <SeverityBadge severity={ev.severity} />
                      <StatusBadge status={ev.status} />
                    </div>

                    <h3 className="text-sm font-semibold text-white">{ev.title}</h3>
                    <p className="text-[11px] text-slate-400 mt-0.5">
                      {camInfo ? `${camInfo.name} · ${camInfo.location}` : ev.zone_breached}
                    </p>
                    <p className="mt-2 text-xs text-slate-300 leading-relaxed">{ev.description}</p>
                  </div>

                  <div className="pt-2 border-t border-slate-800/80 flex flex-wrap items-center justify-between gap-2 text-[11px] text-slate-400">
                    <div className="flex items-center gap-3">
                      <span className="flex items-center gap-1 font-mono">
                        <Clock className="h-3 w-3 text-cyan-400" /> {ev.timestamp}
                      </span>
                      <span>
                        Confidence:{' '}
                        <strong className="text-emerald-300">{Math.round((ev.confidence || 0.9) * 100)}%</strong>
                      </span>
                    </div>

                    <select
                      value={ev.status}
                      onChange={(e) => handleStatusChange(ev.event_id, e.target.value)}
                      className="rounded-lg bg-slate-900 border border-slate-700 px-2 py-1 text-[11px] text-slate-200 focus:border-cyan-500 focus:outline-none"
                    >
                      <option value="NEW">NEW</option>
                      <option value="INVESTIGATING">INVESTIGATING</option>
                      <option value="RESOLVED">RESOLVED</option>
                      <option value="FALSE_POSITIVE">FALSE_POSITIVE</option>
                    </select>
                  </div>
                </div>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}

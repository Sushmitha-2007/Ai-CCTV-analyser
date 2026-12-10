import React, { useEffect, useState, useCallback } from 'react';
import {
  Camera,
  CheckCircle2,
  Loader2,
  Plus,
  Radio,
  RefreshCw,
  Trash2,
  Webcam,
  XCircle,
} from 'lucide-react';
import { api } from '../services/api';
import { EmptyState, ErrorBanner, LoadingState, StatusBadge, useToast } from '../components/CommonUI';

export default function CameraManagement() {
  const [cameras, setCameras] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [probingId, setProbingId] = useState(null);
  const [probeBanner, setProbeBanner] = useState(null);
  const { notify } = useToast();
  const [showAdd, setShowAdd] = useState(false);
  const [form, setForm] = useState({
    camera_id: 'CAM-07',
    name: '',
    location: '',
    zone: 'Perimeter Zone',
    resolution: '1920x1080',
    fps: 30,
    stream_type: 'RTSP',
    stream_source: '',
    ai_enabled: true,
  });

  const loadCameras = useCallback(async () => {
    setError('');
    try {
      const res = await api.getCameras();
      setCameras(res.cameras || []);
    } catch (err) {
      setError(err.message || 'Unable to load camera inventory.');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadCameras();
  }, [loadCameras]);

  const handleCreate = async (e) => {
    e.preventDefault();
    setError('');
    try {
      await api.createCamera(form);
      notify(`Camera ${form.camera_id} registered`, 'success');
      setShowAdd(false);
      setForm({
        camera_id: `CAM-0${cameras.length + 2}`,
        name: '',
        location: '',
        zone: 'Perimeter Zone',
        resolution: '1920x1080',
        fps: 30,
        stream_type: 'RTSP',
        stream_source: '',
        ai_enabled: true,
      });
      await loadCameras();
    } catch (err) {
      setError(err.message);
    }
  };

  const handleProbe = async (cameraId) => {
    setProbingId(cameraId);
    setProbeBanner(null);
    try {
      const res = await api.probeCamera(cameraId);
      setProbeBanner({
        cameraId,
        ok: res.probe?.reachable,
        message: res.probe?.reason || 'Probe complete.',
      });
      await loadCameras();
    } catch (err) {
      setProbeBanner({ cameraId, ok: false, message: err.message });
    } finally {
      setProbingId(null);
    }
  };

  const handleToggleAI = async (cam) => {
    try {
      await api.updateCamera(cam.camera_id, { ai_enabled: !cam.ai_enabled });
      setCameras((prev) =>
        prev.map((c) => (c.camera_id === cam.camera_id ? { ...c, ai_enabled: !c.ai_enabled } : c))
      );
    } catch (err) {
      setError(err.message);
    }
  };

  const handleDelete = async (cameraId) => {
    try {
      await api.deleteCamera(cameraId);
      setCameras((prev) => prev.filter((c) => c.camera_id !== cameraId));
    } catch (err) {
      setError(err.message);
    }
  };

  const handleDetectWebcam = async () => {
    try {
      const res = await api.probeWebcam();
      if (res.reachable) {
        setForm((prev) => ({ ...prev, stream_type: 'WEBCAM', stream_source: '0' }));
        setProbeBanner({ cameraId: 'WEBCAM-0', ok: true, message: `Webcam 0 available (${res.width}x${res.height}).` });
      } else {
        setProbeBanner({ cameraId: 'WEBCAM-0', ok: false, message: res.reason });
      }
    } catch (err) {
      setError(err.message);
    }
  };

  if (loading) return <LoadingState label="Loading CCTV node inventory..." />;

  return (
    <div className="space-y-5">
      <ErrorBanner error={error} onRetry={loadCameras} />

      <div className="glass-panel rounded-2xl p-4 flex flex-wrap items-center justify-between gap-4">
        <div className="flex items-center gap-3">
          <div className="rounded-xl bg-cyan-500/15 border border-cyan-500/30 p-2.5 text-cyan-400">
            <Camera className="h-5 w-5" />
          </div>
          <div>
            <h2 className="text-sm font-semibold text-white">Camera Node Registry ({cameras.length} Cameras)</h2>
            <p className="text-xs text-slate-400">
              Register IP/RTSP streams, USB webcams, or recorded footage sources and verify stream health.
            </p>
          </div>
        </div>

        <div className="flex items-center gap-2">
          <button
            onClick={handleDetectWebcam}
            className="inline-flex items-center gap-1.5 rounded-xl border border-slate-700 bg-slate-900 px-3 py-2 text-xs font-medium text-slate-200 hover:border-cyan-500/40"
          >
            <Webcam className="h-3.5 w-3.5 text-cyan-400" /> Probe Local Webcam
          </button>
          <button
            onClick={() => setShowAdd(!showAdd)}
            className="inline-flex items-center gap-1.5 rounded-xl bg-gradient-to-r from-blue-600 to-cyan-600 px-4 py-2 text-xs font-semibold text-white hover:from-blue-500 hover:to-cyan-500"
          >
            <Plus className="h-3.5 w-3.5" /> Add Camera Node
          </button>
        </div>
      </div>

      {probeBanner && (
        <div
          className={`flex items-center gap-2.5 rounded-xl border px-4 py-3 text-xs ${
            probeBanner.ok
              ? 'border-emerald-500/40 bg-emerald-950/30 text-emerald-200'
              : 'border-amber-500/40 bg-amber-950/30 text-amber-200'
          }`}
        >
          {probeBanner.ok ? <CheckCircle2 className="h-4 w-4 text-emerald-400" /> : <XCircle className="h-4 w-4 text-amber-400" />}
          <span>
            <strong>{probeBanner.cameraId}:</strong> {probeBanner.message}
          </span>
        </div>
      )}

      {showAdd && (
        <form onSubmit={handleCreate} className="glass-panel rounded-2xl p-5 grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
          <div>
            <label className="block text-xs text-slate-400 mb-1">Camera ID</label>
            <input
              required
              value={form.camera_id}
              onChange={(e) => setForm({ ...form, camera_id: e.target.value })}
              className="w-full rounded-xl bg-slate-900 border border-slate-700 px-3 py-2 text-xs text-white font-mono"
            />
          </div>
          <div>
            <label className="block text-xs text-slate-400 mb-1">Camera Name</label>
            <input
              required
              value={form.name}
              onChange={(e) => setForm({ ...form, name: e.target.value })}
              placeholder="North Gate Checkpoint"
              className="w-full rounded-xl bg-slate-900 border border-slate-700 px-3 py-2 text-xs text-white"
            />
          </div>
          <div>
            <label className="block text-xs text-slate-400 mb-1">Physical Location</label>
            <input
              required
              value={form.location}
              onChange={(e) => setForm({ ...form, location: e.target.value })}
              placeholder="Building A Entrance"
              className="w-full rounded-xl bg-slate-900 border border-slate-700 px-3 py-2 text-xs text-white"
            />
          </div>
          <div>
            <label className="block text-xs text-slate-400 mb-1">Stream Type</label>
            <select
              value={form.stream_type}
              onChange={(e) => setForm({ ...form, stream_type: e.target.value })}
              className="w-full rounded-xl bg-slate-900 border border-slate-700 px-3 py-2 text-xs text-white"
            >
              <option value="RTSP">RTSP / IP Stream</option>
              <option value="WEBCAM">USB Webcam</option>
              <option value="VIDEO_FILE">Video File</option>
            </select>
          </div>
          <div className="sm:col-span-2 lg:col-span-3">
            <label className="block text-xs text-slate-400 mb-1">Stream Source (RTSP URL / Webcam Index / File Path)</label>
            <input
              value={form.stream_source}
              onChange={(e) => setForm({ ...form, stream_source: e.target.value })}
              placeholder="rtsp://192.168.1.10:554/h264 or 0"
              className="w-full rounded-xl bg-slate-900 border border-slate-700 px-3 py-2 text-xs text-white font-mono"
            />
          </div>
          <div className="flex items-end gap-2">
            <button
              type="submit"
              className="w-full rounded-xl bg-cyan-600 py-2 text-xs font-semibold text-white hover:bg-cyan-500"
            >
              Register Camera
            </button>
          </div>
        </form>
      )}

      {cameras.length === 0 ? (
        <EmptyState
          icon={Camera}
          title="No Cameras Registered"
          description="Add your first CCTV camera node to begin monitoring and AI incident indexing."
        />
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-5">
          {cameras.map((cam) => (
            <div key={cam.camera_id} className="glass-card rounded-2xl p-5 space-y-4">
              <div className="flex items-start justify-between gap-2">
                <div>
                  <div className="flex items-center gap-2">
                    <span className="font-mono text-xs font-bold text-cyan-300 bg-cyan-500/10 border border-cyan-500/30 px-2 py-0.5 rounded">
                      {cam.camera_id}
                    </span>
                    <StatusBadge status={cam.status} />
                  </div>
                  <h3 className="text-sm font-semibold text-white mt-2">{cam.name}</h3>
                  <p className="text-xs text-slate-400">{cam.location}</p>
                </div>

                <button
                  onClick={() => handleDelete(cam.camera_id)}
                  title="Remove camera"
                  className="rounded-lg p-1.5 text-slate-500 hover:bg-slate-800 hover:text-rose-400 transition"
                >
                  <Trash2 className="h-4 w-4" />
                </button>
              </div>

              <div className="rounded-xl bg-slate-900/70 border border-slate-800 p-3 text-xs space-y-1.5">
                <div className="flex justify-between">
                  <span className="text-slate-400">Zone</span>
                  <span className="text-slate-200">{cam.zone || 'General'}</span>
                </div>
                <div className="flex justify-between">
                  <span className="text-slate-400">Spec</span>
                  <span className="text-slate-200 font-mono">{cam.resolution} @ {cam.fps || 30}fps</span>
                </div>
                <div className="flex justify-between">
                  <span className="text-slate-400">Stream Source</span>
                  <span className="text-cyan-300 font-mono truncate max-w-[170px]">
                    {cam.stream_source || 'Unassigned'}
                  </span>
                </div>
              </div>

              <div className="flex items-center justify-between gap-2 pt-1">
                <button
                  onClick={() => handleToggleAI(cam)}
                  className={`inline-flex items-center gap-1.5 rounded-lg border px-2.5 py-1.5 text-[11px] font-semibold transition ${
                    cam.ai_enabled
                      ? 'bg-blue-500/15 border-blue-500/40 text-blue-300'
                      : 'bg-slate-800 border-slate-700 text-slate-400'
                  }`}
                >
                  <Radio className="h-3.5 w-3.5" />
                  AI Detection: {cam.ai_enabled ? 'ON' : 'OFF'}
                </button>

                <button
                  onClick={() => handleProbe(cam.camera_id)}
                  disabled={probingId === cam.camera_id}
                  className="inline-flex items-center gap-1.5 rounded-lg border border-slate-700 bg-slate-800/80 px-3 py-1.5 text-[11px] font-semibold text-slate-200 hover:border-cyan-500/40"
                >
                  {probingId === cam.camera_id ? (
                    <Loader2 className="h-3.5 w-3.5 animate-spin text-cyan-400" />
                  ) : (
                    <RefreshCw className="h-3.5 w-3.5 text-cyan-400" />
                  )}
                  Probe Stream
                </button>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

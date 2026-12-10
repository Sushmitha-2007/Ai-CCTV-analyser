import React, { useEffect, useState, useRef, useCallback } from 'react';
import {
  AlertTriangle,
  CheckCircle2,
  Expand,
  Grid2X2,
  Grid3X3,
  Link2,
  Loader2,
  RefreshCw,
  Square,
  Upload,
  Video,
  VideoOff,
  Webcam,
  X,
} from 'lucide-react';
import { api, getWsUrl } from '../services/api';
import { ErrorBanner, SkeletonGrid, StatusBadge, useToast } from '../components/CommonUI';

function LiveCameraTile({ camera, onSelectFullScreen, onConfigureSource }) {
  const [frameImg, setFrameImg] = useState(null);
  const [telemetry, setTelemetry] = useState(null);
  const [streamState, setStreamState] = useState('idle');
  const [unavailableReason, setUnavailableReason] = useState('');
  const wsRef = useRef(null);

  const startStream = useCallback(() => {
    if (!camera.stream_source) {
      setStreamState('unavailable');
      setUnavailableReason('No live RTSP URL, webcam index, or video file attached.');
      return;
    }

    if (wsRef.current) wsRef.current.close();
    setStreamState('connecting');
    setUnavailableReason('');

    const ws = new WebSocket(getWsUrl(`/ws/camera/${encodeURIComponent(camera.camera_id)}`));
    wsRef.current = ws;

    ws.onmessage = (evt) => {
      try {
        const msg = JSON.parse(evt.data);
        if (msg.type === 'frame') {
          setFrameImg(`data:image/jpeg;base64,${msg.image}`);
          setTelemetry(msg.telemetry);
          setStreamState('live');
        } else if (msg.type === 'unavailable') {
          setStreamState('unavailable');
          setUnavailableReason(msg.reason || 'Live camera stream unavailable.');
          ws.close();
        }
      } catch {
        // ignore
      }
    };

    ws.onerror = () => {
      setStreamState('unavailable');
      setUnavailableReason('WebSocket stream connection failed.');
    };

    ws.onclose = () => {
      setStreamState((prev) => (prev === 'live' ? 'idle' : prev));
    };
  }, [camera.camera_id, camera.stream_source]);

  const stopStream = () => {
    if (wsRef.current) {
      wsRef.current.close();
      wsRef.current = null;
    }
    setStreamState('idle');
  };

  useEffect(() => {
    if (camera.status === 'ACTIVE' && camera.stream_source) {
      startStream();
    } else {
      setStreamState('unavailable');
      setUnavailableReason(
        camera.stream_source
          ? 'Stream offline. Click Reconnect to probe.'
          : 'No real camera stream configured — attach RTSP, Webcam (0), or a recorded MP4 file.'
      );
    }
    return () => {
      if (wsRef.current) wsRef.current.close();
    };
  }, [camera.camera_id, camera.status, camera.stream_source, startStream]);

  return (
    <div className="glass-panel rounded-2xl overflow-hidden flex flex-col">
      <div className="flex items-center justify-between px-4 py-3 border-b border-white/[0.07] bg-slate-950/60">
        <div className="flex items-center gap-2.5 min-w-0">
          <span className="font-mono text-xs font-bold text-cyan-300 bg-cyan-500/10 border border-cyan-500/30 px-2 py-0.5 rounded">
            {camera.camera_id}
          </span>
          <div className="min-w-0">
            <p className="truncate text-xs font-semibold text-white">{camera.name}</p>
            <p className="truncate text-[11px] text-slate-400">{camera.location}</p>
          </div>
        </div>

        <div className="flex items-center gap-2 shrink-0">
          <StatusBadge status={streamState === 'live' ? 'ACTIVE' : camera.status} />
          <button
            onClick={() => onSelectFullScreen({ camera, frameImg, telemetry, streamState, unavailableReason })}
            title="Full-screen view"
            className="rounded-lg p-1.5 text-slate-400 hover:bg-white/[0.06] hover:text-cyan-300 transition"
          >
            <Expand className="h-4 w-4" />
          </button>
        </div>
      </div>

      <div className="relative aspect-video bg-[#02050b] flex items-center justify-center">
        {streamState === 'live' && frameImg ? (
          <>
            <img src={frameImg} alt={camera.name} className="h-full w-full object-contain" />
            <div className="absolute top-2.5 left-2.5 flex items-center gap-2 rounded-lg bg-slate-950/85 border border-white/10 px-2.5 py-1 text-[11px]">
              <span className="h-2 w-2 rounded-full bg-rose-500 animate-pulse" />
              <span className="font-semibold text-white">LIVE VISION</span>
              <span className="font-mono text-cyan-300">{telemetry?.timestamp}</span>
            </div>
            <div className="absolute bottom-2.5 left-2.5 right-2.5 flex flex-wrap items-center justify-between gap-2 rounded-xl bg-slate-950/85 border border-white/10 px-3 py-1.5 text-[11px] backdrop-blur-md">
              <div className="flex items-center gap-3 text-slate-200">
                <span>People: <strong className="text-emerald-300">{telemetry?.people_count ?? 0}</strong></span>
                <span>Vehicles: <strong className="text-sky-300">{telemetry?.vehicle_count ?? 0}</strong></span>
                <span>Conf: <strong className="text-cyan-300">{telemetry?.avg_confidence ? `${Math.round(telemetry.avg_confidence * 100)}%` : '—'}</strong></span>
              </div>
              <button
                onClick={stopStream}
                className="inline-flex items-center gap-1 rounded-md bg-rose-500/20 px-2 py-0.5 text-rose-300 hover:bg-rose-500/30"
              >
                <Square className="h-3 w-3" /> Stop
              </button>
            </div>
          </>
        ) : streamState === 'connecting' ? (
          <div className="flex flex-col items-center text-slate-400">
            <Loader2 className="h-7 w-7 animate-spin text-cyan-400 mb-2" />
            <span className="text-xs">Connecting OpenCV & YOLO pipeline...</span>
          </div>
        ) : (
          <div className="flex flex-col items-center justify-center p-6 text-center">
            <div className="rounded-2xl bg-slate-900/90 border border-white/10 p-3 text-slate-500 mb-3">
              <VideoOff className="h-6 w-6" />
            </div>
            <p className="text-xs font-semibold text-slate-200">Stream Unavailable</p>
            <p className="mt-1 max-w-xs text-[11px] text-slate-500 leading-relaxed">{unavailableReason}</p>
            <div className="mt-3 flex flex-wrap justify-center gap-2">
              {camera.stream_source && (
                <button
                  onClick={startStream}
                  className="inline-flex items-center gap-1.5 rounded-lg bg-cyan-500/15 border border-cyan-500/30 px-2.5 py-1 text-[11px] font-semibold text-cyan-300 hover:bg-cyan-500/25"
                >
                  <RefreshCw className="h-3 w-3" /> Reconnect
                </button>
              )}
              <button
                onClick={() => onConfigureSource(camera)}
                className="inline-flex items-center gap-1.5 rounded-lg border border-white/10 bg-white/[0.04] px-3 py-1.5 text-[11px] font-semibold text-slate-200 hover:border-cyan-400/40 hover:text-cyan-200 transition"
              >
                <Link2 className="h-3 w-3 text-cyan-400" /> Connect Feed
              </button>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}

export default function LiveMonitoring() {
  const [cameras, setCameras] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [gridCols, setGridCols] = useState(2);
  const [fullScreenModal, setFullScreenModal] = useState(null);
  const [configModalCam, setConfigModalCam] = useState(null);
  const [sourceInput, setSourceInput] = useState('');
  const [streamTypeInput, setStreamTypeInput] = useState('RTSP');
  const [probing, setProbing] = useState(false);
  const [uploadingClip, setUploadingClip] = useState(false);
  const [probeMsg, setProbeMsg] = useState(null);
  const [videos, setVideos] = useState([]);
  const { notify } = useToast();

  const loadData = useCallback(async () => {
    setError('');
    try {
      const [camRes, vidRes] = await Promise.all([api.getCameras(), api.getVideos()]);
      setCameras(camRes.cameras || []);
      setVideos(vidRes.videos || []);
    } catch (err) {
      setError(err.message || 'Unable to load camera feeds.');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const handleOpenConfig = (cam) => {
    setConfigModalCam(cam);
    setSourceInput(cam.stream_source || '');
    setStreamTypeInput(cam.stream_type || 'RTSP');
    setProbeMsg(null);
  };

  const handleTestWebcam = async () => {
    setProbing(true);
    setProbeMsg(null);
    try {
      const res = await api.probeWebcam();
      if (res.reachable) {
        setStreamTypeInput('WEBCAM');
        setSourceInput('0');
        setProbeMsg({ ok: true, text: `Webcam detected (${res.width}x${res.height} @ ${res.fps}fps). Click Save Connection to stream.` });
      } else {
        setProbeMsg({ ok: false, text: res.reason || 'No webcam detected at device index 0.' });
      }
    } catch (err) {
      setProbeMsg({ ok: false, text: err.message });
    } finally {
      setProbing(false);
    }
  };

  const handleUploadAndBindVideo = async (e) => {
    const file = e.target.files?.[0];
    if (!file || !configModalCam) return;
    setUploadingClip(true);
    setProbeMsg(null);
    try {
      const res = await api.analyzeVideo(file, configModalCam.camera_id);
      const filePath = res?.metadata?.file_path;
      if (filePath) {
        setStreamTypeInput('VIDEO_FILE');
        setSourceInput(filePath);
        await api.updateCamera(configModalCam.camera_id, {
          stream_type: 'VIDEO_FILE',
          stream_source: filePath,
        });
        await api.probeCamera(configModalCam.camera_id);
        notify(`Attached ${file.name} to ${configModalCam.camera_id}`, 'success');
        await loadData();
        setConfigModalCam(null);
      }
    } catch (err) {
      setProbeMsg({ ok: false, text: err.message });
    } finally {
      setUploadingClip(false);
    }
  };

  const handleSaveSource = async (e) => {
    e.preventDefault();
    if (!configModalCam) return;
    setProbing(true);
    setProbeMsg(null);
    try {
      await api.updateCamera(configModalCam.camera_id, {
        stream_type: streamTypeInput,
        stream_source: sourceInput.trim(),
      });
      const probe = await api.probeCamera(configModalCam.camera_id);
      if (probe.probe?.reachable) {
        notify(`${configModalCam.camera_id} stream connected`, 'success');
        await loadData();
        setConfigModalCam(null);
      } else {
        setProbeMsg({ ok: false, text: probe.probe?.reason || 'Saved, but stream is currently unreachable.' });
        await loadData();
      }
    } catch (err) {
      setProbeMsg({ ok: false, text: err.message });
    } finally {
      setProbing(false);
    }
  };

  if (loading) return <SkeletonGrid count={4} />;

  const activeCount = cameras.filter((c) => c.status === 'ACTIVE').length;

  return (
    <div className="space-y-5">
      <ErrorBanner error={error} onRetry={loadData} />

      {/* Controls Bar */}
      <div className="glass-panel rounded-2xl p-4 flex flex-wrap items-center justify-between gap-4">
        <div className="flex items-center gap-3">
          <div className="rounded-xl bg-cyan-500/15 border border-cyan-500/30 p-2.5 text-cyan-300">
            <Video className="h-5 w-5" />
          </div>
          <div>
            <h2 className="font-display text-sm font-semibold text-white">
              Multi-Camera Live Matrix ({activeCount}/{cameras.length} Active)
            </h2>
            <p className="text-xs text-slate-400">
              Authentic OpenCV + YOLOv8 streams with live bounding boxes, confidence scores, and timestamps.
            </p>
          </div>
        </div>

        <div className="flex items-center gap-2">
          <div className="inline-flex rounded-xl border border-white/10 bg-slate-950/80 p-1">
            {[
              { cols: 1, label: '1×1', icon: Square },
              { cols: 2, label: '2×2', icon: Grid2X2 },
              { cols: 3, label: '3×2', icon: Grid3X3 },
            ].map((g) => {
              const Icon = g.icon;
              return (
                <button
                  key={g.cols}
                  onClick={() => setGridCols(g.cols)}
                  className={`inline-flex items-center gap-1.5 rounded-lg px-2.5 py-1 text-xs font-medium transition ${
                    gridCols === g.cols
                      ? 'bg-cyan-500/20 text-cyan-300 border border-cyan-500/30'
                      : 'text-slate-400 hover:text-white'
                  }`}
                >
                  <Icon className="h-3.5 w-3.5" />
                  {g.label}
                </button>
              );
            })}
          </div>
          <button
            onClick={loadData}
            className="inline-flex items-center gap-1.5 rounded-xl border border-white/10 bg-white/[0.03] px-3 py-2 text-xs font-medium text-slate-300 hover:border-cyan-400/40"
          >
            <RefreshCw className="h-3.5 w-3.5" /> Sync
          </button>
        </div>
      </div>

      {/* Camera Grid */}
      <div
        className={`grid gap-5 ${
          gridCols === 1 ? 'grid-cols-1' : gridCols === 2 ? 'grid-cols-1 lg:grid-cols-2' : 'grid-cols-1 md:grid-cols-2 xl:grid-cols-3'
        }`}
      >
        {cameras.map((cam) => (
          <LiveCameraTile
            key={cam.camera_id}
            camera={cam}
            onSelectFullScreen={setFullScreenModal}
            onConfigureSource={handleOpenConfig}
          />
        ))}
      </div>

      {/* Fullscreen Viewer Modal */}
      {fullScreenModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/85 backdrop-blur-md p-4">
          <div className="w-full max-w-5xl glass-panel rounded-3xl overflow-hidden animate-fade-in-up">
            <div className="flex items-center justify-between px-5 py-3.5 border-b border-white/10">
              <div className="flex items-center gap-3">
                <span className="font-mono text-xs font-bold text-cyan-300 bg-cyan-500/10 border border-cyan-500/30 px-2 py-0.5 rounded">
                  {fullScreenModal.camera.camera_id}
                </span>
                <span className="text-sm font-semibold text-white">{fullScreenModal.camera.name}</span>
                <span className="text-xs text-slate-400">· {fullScreenModal.camera.location}</span>
              </div>
              <button
                onClick={() => setFullScreenModal(null)}
                className="rounded-lg p-1.5 text-slate-400 hover:bg-white/[0.08] hover:text-white"
              >
                <X className="h-5 w-5" />
              </button>
            </div>
            <div className="aspect-video bg-black flex items-center justify-center">
              {fullScreenModal.frameImg ? (
                <img src={fullScreenModal.frameImg} alt="Fullscreen feed" className="h-full w-full object-contain" />
              ) : (
                <div className="text-center p-8">
                  <VideoOff className="h-10 w-10 text-slate-600 mx-auto mb-3" />
                  <p className="text-sm font-semibold text-slate-300">Camera Feed Unavailable</p>
                  <p className="text-xs text-slate-500 mt-1">{fullScreenModal.unavailableReason}</p>
                </div>
              )}
            </div>
          </div>
        </div>
      )}

      {/* Connect Real Camera Source Modal */}
      {configModalCam && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/80 backdrop-blur-sm p-4">
          <div className="w-full max-w-lg glass-panel rounded-3xl p-6 animate-fade-in-up">
            <div className="flex items-center justify-between mb-4">
              <div>
                <h3 className="font-display text-base font-semibold text-white">
                  Connect Camera Source — {configModalCam.camera_id}
                </h3>
                <p className="text-xs text-slate-400">{configModalCam.name}</p>
              </div>
              <button
                onClick={() => setConfigModalCam(null)}
                className="rounded-lg p-1.5 text-slate-400 hover:bg-white/[0.08]"
              >
                <X className="h-5 w-5" />
              </button>
            </div>

            <form onSubmit={handleSaveSource} className="space-y-4">
              <div>
                <label className="block text-xs font-medium text-slate-300 mb-1.5">Stream Type</label>
                <select
                  value={streamTypeInput}
                  onChange={(e) => setStreamTypeInput(e.target.value)}
                  className="w-full rounded-xl bg-slate-950 border border-white/10 px-3 py-2.5 text-sm text-white focus:border-cyan-400 focus:outline-none"
                >
                  <option value="RTSP">RTSP / IP Camera URL</option>
                  <option value="WEBCAM">Host Webcam Index</option>
                  <option value="VIDEO_FILE">Recorded CCTV Video File (.mp4 / .avi)</option>
                </select>
              </div>

              <div>
                <label className="block text-xs font-medium text-slate-300 mb-1.5">
                  Source URL, Webcam Index ("0"), or Video Path
                </label>
                <input
                  type="text"
                  value={sourceInput}
                  onChange={(e) => setSourceInput(e.target.value)}
                  placeholder="rtsp://user:pass@192.168.1.50:554/stream1 or 0"
                  className="w-full rounded-xl bg-slate-950 border border-white/10 px-3.5 py-2.5 text-sm text-white font-mono focus:border-cyan-400 focus:outline-none"
                />
              </div>

              <div className="flex flex-wrap gap-2">
                <button
                  type="button"
                  onClick={handleTestWebcam}
                  disabled={probing || uploadingClip}
                  className="inline-flex items-center gap-1.5 rounded-lg border border-white/10 bg-white/[0.04] px-3 py-1.5 text-xs font-medium text-slate-200 hover:border-cyan-400/40"
                >
                  <Webcam className="h-3.5 w-3.5 text-cyan-400" />
                  Detect Host Webcam (0)
                </button>

                <label className="cursor-pointer inline-flex items-center gap-1.5 rounded-lg border border-cyan-500/30 bg-cyan-500/10 px-3 py-1.5 text-xs font-medium text-cyan-200 hover:bg-cyan-500/20">
                  {uploadingClip ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Upload className="h-3.5 w-3.5" />}
                  {uploadingClip ? 'Uploading...' : 'Upload & Bind MP4 File'}
                  <input type="file" accept=".mp4,.avi,.mov,.mkv" onChange={handleUploadAndBindVideo} className="hidden" disabled={uploadingClip} />
                </label>

                {videos.length > 0 && (
                  <button
                    type="button"
                    onClick={() => {
                      setStreamTypeInput('VIDEO_FILE');
                      setSourceInput(videos[0].file_path);
                    }}
                    className="inline-flex items-center gap-1.5 rounded-lg border border-white/10 bg-white/[0.04] px-3 py-1.5 text-xs font-medium text-slate-200 hover:border-blue-400/40"
                  >
                    Use Latest Video ({videos[0].filename})
                  </button>
                )}
              </div>

              {probeMsg && (
                <div
                  className={`flex items-start gap-2 rounded-xl border p-3 text-xs ${
                    probeMsg.ok
                      ? 'border-emerald-500/40 bg-emerald-950/30 text-emerald-200'
                      : 'border-amber-500/40 bg-amber-950/30 text-amber-200'
                  }`}
                >
                  {probeMsg.ok ? <CheckCircle2 className="h-4 w-4 shrink-0 text-emerald-400" /> : <AlertTriangle className="h-4 w-4 shrink-0 text-amber-400" />}
                  <span>{probeMsg.text}</span>
                </div>
              )}

              <div className="flex justify-end gap-2 pt-2">
                <button
                  type="button"
                  onClick={() => setConfigModalCam(null)}
                  className="rounded-xl border border-white/10 px-4 py-2 text-xs font-medium text-slate-300 hover:bg-white/[0.05]"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={probing || uploadingClip}
                  className="inline-flex items-center gap-1.5 rounded-xl bg-gradient-to-r from-cyan-400 to-blue-500 px-4 py-2 text-xs font-semibold text-slate-950 hover:from-cyan-300 hover:to-blue-400 disabled:opacity-50"
                >
                  {probing && <Loader2 className="h-3.5 w-3.5 animate-spin" />}
                  Test & Save Connection
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}

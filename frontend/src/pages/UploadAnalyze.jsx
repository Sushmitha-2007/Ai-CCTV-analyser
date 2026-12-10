import React, { useEffect, useState, useRef } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  CheckCircle2,
  Clock,
  FileImage,
  FileVideo,
  FolderOpen,
  Image as ImageIcon,
  Loader2,
  LogIn,
  MessageSquare,
  RefreshCw,
  Send,
  ShieldAlert,
  Sparkles,
  Trash2,
  UploadCloud,
  Video,
} from 'lucide-react';
import { api, getMediaUrl, getThumbnailUrl } from '../services/api';
import { useAuth } from '../context/AuthContext';
import { ClipPlayer, ErrorBanner, SeverityBadge, useToast } from '../components/CommonUI';

function formatBytes(bytes) {
  if (!bytes) return '0 B';
  const k = 1024;
  const sizes = ['B', 'KB', 'MB', 'GB'];
  const i = Math.floor(Math.log(bytes) / Math.log(k));
  return `${parseFloat((bytes / Math.pow(k, i)).toFixed(2))} ${sizes[i]}`;
}

export default function UploadAnalyze() {
  const { user } = useAuth();
  const { notify } = useToast();
  const navigate = useNavigate();

  const [cameras, setCameras] = useState([]);
  const [selectedCamera, setSelectedCamera] = useState('CAM-01');
  const [error, setError] = useState('');

  // IMAGE UPLOAD STATE
  const [imageFile, setImageFile] = useState(null);
  const [imagePreview, setImagePreview] = useState('');
  const [imageDragOver, setImageDragOver] = useState(false);
  const [imageUploadPct, setImageUploadPct] = useState(0);
  const [imageAnalyzing, setImageAnalyzing] = useState(false);
  const [imageResult, setImageResult] = useState(null);
  const imageInputRef = useRef(null);

  // VIDEO UPLOAD STATE
  const [videoFile, setVideoFile] = useState(null);
  const [videoPreview, setVideoPreview] = useState('');
  const [videoDragOver, setVideoDragOver] = useState(false);
  const [videoUploadPct, setVideoUploadPct] = useState(0);
  const [videoProcessingPct, setVideoProcessingPct] = useState(0);
  const [videoStatus, setVideoStatus] = useState('IDLE'); // IDLE | UPLOADING | PROCESSING | COMPLETED | FAILED
  const [videoResult, setVideoResult] = useState(null);
  const videoInputRef = useRef(null);

  // VIDEO QA STATE
  const [qaPrompt, setQaPrompt] = useState('');
  const [qaAnswer, setQaAnswer] = useState('');
  const [qaLoading, setQaLoading] = useState(false);

  useEffect(() => {
    api.getCameras().then((res) => {
      const cams = res.cameras || [];
      setCameras(cams);
      if (cams.length > 0) setSelectedCamera(cams[0].camera_id);
    }).catch(() => {});
  }, []);

  if (!user) {
    return (
      <div className="glass-panel rounded-3xl p-10 text-center max-w-lg mx-auto my-10 space-y-4">
        <div className="mx-auto flex h-14 w-14 items-center justify-center rounded-2xl bg-cyan-500/15 border border-cyan-400/30 text-cyan-300">
          <UploadCloud className="h-7 w-7" />
        </div>
        <h2 className="font-display text-lg font-semibold text-white">Sign In Required for Upload & Analyze</h2>
        <p className="text-xs text-slate-400 leading-relaxed">
          All uploaded CCTV images, videos, and AI detection records are securely isolated under your unique officer account.
        </p>
        <div className="flex justify-center gap-3 pt-1">
          <button
            onClick={() => navigate('/login')}
            className="inline-flex items-center gap-2 rounded-xl bg-gradient-to-r from-cyan-400 to-blue-500 px-5 py-2.5 text-xs font-semibold text-slate-950"
          >
            <LogIn className="h-4 w-4" /> Sign In
          </button>
          <button
            onClick={() => navigate('/register')}
            className="rounded-xl border border-white/10 bg-white/[0.04] px-5 py-2.5 text-xs font-semibold text-slate-200 hover:border-cyan-400/40"
          >
            Create Account
          </button>
        </div>
      </div>
    );
  }

  // Image Handlers
  const handleSelectImage = (file) => {
    if (!file) return;
    const ext = file.name.split('.').pop()?.toLowerCase();
    if (!['jpg', 'jpeg', 'png', 'webp'].includes(ext)) {
      setError('Invalid image format. Please choose JPG, JPEG, PNG, or WEBP.');
      return;
    }
    setError('');
    setImageFile(file);
    setImagePreview(URL.createObjectURL(file));
    setImageResult(null);
    setImageUploadPct(0);
  };

  const handleClearImage = () => {
    setImageFile(null);
    setImagePreview('');
    setImageResult(null);
    setImageUploadPct(0);
    if (imageInputRef.current) imageInputRef.current.value = '';
  };

  const handleAnalyzeImage = async () => {
    if (!imageFile) return;
    setError('');
    setImageAnalyzing(true);
    setImageUploadPct(0);
    try {
      const res = await api.uploadImage(imageFile, selectedCamera, setImageUploadPct);
      setImageResult(res);
      notify('Image analyzed and saved to MongoDB', 'success');
    } catch (err) {
      setError(err.message || 'Image analysis failed.');
    } finally {
      setImageAnalyzing(false);
    }
  };

  // Video Handlers
  const handleSelectVideo = (file) => {
    if (!file) return;
    const ext = file.name.split('.').pop()?.toLowerCase();
    if (!['mp4', 'avi', 'mov', 'mkv'].includes(ext)) {
      setError('Invalid video format. Please choose MP4, AVI, or MOV.');
      return;
    }
    setError('');
    setVideoFile(file);
    setVideoPreview(URL.createObjectURL(file));
    setVideoResult(null);
    setVideoUploadPct(0);
    setVideoProcessingPct(0);
    setVideoStatus('IDLE');
    setQaAnswer('');
  };

  const handleClearVideo = () => {
    setVideoFile(null);
    setVideoPreview('');
    setVideoResult(null);
    setVideoUploadPct(0);
    setVideoProcessingPct(0);
    setVideoStatus('IDLE');
    setQaAnswer('');
    if (videoInputRef.current) videoInputRef.current.value = '';
  };

  const handleAnalyzeVideo = async () => {
    if (!videoFile) return;
    setError('');
    setVideoStatus('UPLOADING');
    setVideoUploadPct(0);
    setVideoProcessingPct(0);
    setVideoResult(null);
    setQaAnswer('');

    try {
      const initRes = await api.uploadVideo(videoFile, selectedCamera, setVideoUploadPct);
      const uploadId = initRes.upload_id;
      setVideoStatus('PROCESSING');

      // Poll real backend processing status
      let done = false;
      while (!done) {
        await new Promise((r) => setTimeout(r, 900));
        const st = await api.getUploadStatus(uploadId);
        setVideoProcessingPct(st.progress || 0);
        if (st.status === 'COMPLETED') {
          done = true;
          const finalRes = await api.getUploadResults(uploadId);
          setVideoResult(finalRes);
          setVideoStatus('COMPLETED');
          notify('Video analysis complete and stored in MongoDB', 'success');
        } else if (st.status === 'FAILED') {
          done = true;
          setVideoStatus('FAILED');
          throw new Error(st.error_message || 'Video processing failed.');
        }
      }
    } catch (err) {
      setVideoStatus('FAILED');
      setError(err.message || 'Video upload or analysis failed.');
    }
  };

  const handleAskVideo = async (e) => {
    e.preventDefault();
    const uploadId = videoResult?.upload?.upload_id;
    if (!uploadId || !qaPrompt.trim()) return;
    setQaLoading(true);
    try {
      const res = await api.askVideoQuestion(uploadId, qaPrompt);
      setQaAnswer(res.answer);
    } catch (err) {
      setError(err.message);
    } finally {
      setQaLoading(false);
    }
  };

  return (
    <div className="space-y-6">
      <ErrorBanner error={error} />

      {/* Header Strip */}
      <div className="glass-panel rounded-2xl p-4 sm:px-5 flex flex-wrap items-center justify-between gap-4">
        <div className="flex items-center gap-3.5">
          <div className="flex h-11 w-11 items-center justify-center rounded-xl bg-gradient-to-br from-cyan-500/20 to-blue-600/20 border border-cyan-400/35 text-cyan-300">
            <UploadCloud className="h-5 w-5" />
          </div>
          <div>
            <h2 className="font-display text-base font-semibold text-white">EYE Q AI Upload & Analysis Center</h2>
            <p className="text-xs text-slate-400">
              Upload CCTV images or surveillance recordings to run real YOLOv8 + OpenCV detection & store evidence.
            </p>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-3">
          <div className="flex items-center gap-2">
            <span className="text-xs text-slate-400">Source Camera Tag:</span>
            <select
              value={selectedCamera}
              onChange={(e) => setSelectedCamera(e.target.value)}
              className="rounded-xl bg-slate-950 border border-white/10 px-3 py-2 text-xs text-white focus:border-cyan-400 focus:outline-none"
            >
              {cameras.map((c) => (
                <option key={c.camera_id} value={c.camera_id}>
                  {c.camera_id} · {c.name}
                </option>
              ))}
              <option value="CAM-UPLOAD">CAM-UPLOAD · Manual Footage</option>
            </select>
          </div>

          <button
            onClick={() => navigate('/my-uploads')}
            className="inline-flex items-center gap-1.5 rounded-xl border border-white/10 bg-white/[0.04] px-3.5 py-2 text-xs font-semibold text-cyan-300 hover:border-cyan-400/40 transition"
          >
            <FolderOpen className="h-3.5 w-3.5" /> My Uploads
          </button>
        </div>
      </div>

      {/* Two Upload Sections: IMAGE UPLOAD & VIDEO UPLOAD */}
      <div className="grid grid-cols-1 xl:grid-cols-2 gap-6">
        {/* ==================== 1. IMAGE UPLOAD ==================== */}
        <div className="glass-panel rounded-3xl p-6 space-y-5">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-3">
              <div className="rounded-xl bg-cyan-500/15 border border-cyan-500/30 p-2.5 text-cyan-300">
                <ImageIcon className="h-5 w-5" />
              </div>
              <div>
                <h3 className="font-display text-sm font-semibold text-white">Image Upload & Object Detection</h3>
                <p className="text-[11px] text-slate-400">Supports JPG, JPEG, PNG, WEBP</p>
              </div>
            </div>
            {imageFile && (
              <span className="rounded-full bg-white/[0.05] border border-white/10 px-2.5 py-0.5 font-mono text-[11px] text-slate-300">
                {formatBytes(imageFile.size)}
              </span>
            )}
          </div>

          {!imageFile ? (
            <div
              onDragOver={(e) => {
                e.preventDefault();
                setImageDragOver(true);
              }}
              onDragLeave={() => setImageDragOver(false)}
              onDrop={(e) => {
                e.preventDefault();
                setImageDragOver(false);
                handleSelectImage(e.dataTransfer.files?.[0]);
              }}
              className={`rounded-2xl border-2 border-dashed p-10 text-center transition ${
                imageDragOver
                  ? 'border-cyan-400 bg-cyan-500/10'
                  : 'border-white/15 bg-slate-950/60 hover:border-cyan-500/40'
              }`}
            >
              <FileImage className="h-10 w-10 text-cyan-400 mx-auto mb-3 opacity-85" />
              <p className="text-sm font-semibold text-white">Drag & drop a CCTV image here</p>
              <p className="text-xs text-slate-400 mt-1 mb-4">JPG, JPEG, PNG, or WEBP snapshot</p>
              <button
                type="button"
                onClick={() => imageInputRef.current?.click()}
                className="rounded-xl bg-white/[0.06] border border-white/15 px-4 py-2 text-xs font-semibold text-cyan-200 hover:bg-white/[0.1] transition"
              >
                Browse Files
              </button>
            </div>
          ) : (
            <div className="space-y-4">
              <div className="relative overflow-hidden rounded-2xl border border-white/10 bg-black aspect-video flex items-center justify-center">
                <img src={imagePreview} alt="Upload preview" className="h-full w-full object-contain" />
              </div>

              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="text-xs text-slate-300 truncate max-w-[220px] font-medium">{imageFile.name}</span>
                <div className="flex items-center gap-2">
                  <button
                    type="button"
                    onClick={() => imageInputRef.current?.click()}
                    disabled={imageAnalyzing}
                    className="inline-flex items-center gap-1.5 rounded-xl border border-white/10 bg-white/[0.04] px-3 py-2 text-xs font-medium text-slate-200 hover:border-cyan-400/40"
                  >
                    <RefreshCw className="h-3.5 w-3.5" /> Replace
                  </button>
                  <button
                    type="button"
                    onClick={handleClearImage}
                    disabled={imageAnalyzing}
                    className="inline-flex items-center gap-1.5 rounded-xl border border-rose-500/30 bg-rose-500/10 px-3 py-2 text-xs font-medium text-rose-300 hover:bg-rose-500/20"
                  >
                    <Trash2 className="h-3.5 w-3.5" /> Remove
                  </button>
                  <button
                    type="button"
                    onClick={handleAnalyzeImage}
                    disabled={imageAnalyzing}
                    className="inline-flex items-center gap-2 rounded-xl bg-gradient-to-r from-cyan-400 to-blue-500 px-4 py-2 text-xs font-semibold text-slate-950 hover:from-cyan-300 hover:to-blue-400 shadow-lg shadow-cyan-500/20 disabled:opacity-50"
                  >
                    {imageAnalyzing ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Sparkles className="h-3.5 w-3.5" />}
                    {imageAnalyzing ? 'Analyzing...' : 'Analyze Image'}
                  </button>
                </div>
              </div>

              {imageAnalyzing && (
                <div className="space-y-1.5">
                  <div className="flex justify-between text-[11px] text-cyan-300">
                    <span>Uploading & Running YOLOv8 Detection...</span>
                    <span>{imageUploadPct}%</span>
                  </div>
                  <div className="h-1.5 w-full rounded-full bg-slate-800 overflow-hidden">
                    <div className="h-full bg-gradient-to-r from-cyan-400 to-blue-500 transition-all" style={{ width: `${Math.max(15, imageUploadPct)}%` }} />
                  </div>
                </div>
              )}
            </div>
          )}

          <input
            ref={imageInputRef}
            type="file"
            accept=".jpg,.jpeg,.png,.webp"
            onChange={(e) => handleSelectImage(e.target.files?.[0])}
            className="hidden"
          />

          {/* Image Analysis Results */}
          {imageResult?.results && (
            <div className="pt-4 border-t border-white/10 space-y-4 animate-fade-in-up">
              <div className="flex items-center justify-between">
                <span className="inline-flex items-center gap-1.5 text-xs font-semibold text-emerald-300">
                  <CheckCircle2 className="h-4 w-4" /> AI Image Detection Results
                </span>
                <span className="font-mono text-[11px] text-slate-400">{imageResult.upload?.upload_id}</span>
              </div>

              {imageResult.upload?.annotated_path && (
                <div className="overflow-hidden rounded-2xl border border-cyan-500/30 bg-black">
                  <img
                    src={getMediaUrl(imageResult.upload.annotated_path)}
                    alt="Annotated AI Output"
                    className="w-full max-h-72 object-contain"
                  />
                </div>
              )}

              <div className="rounded-xl border border-white/10 bg-slate-950/70 p-3.5 text-xs text-slate-200 leading-relaxed">
                <strong className="text-cyan-300 block mb-1">AI Forensic Description:</strong>
                {imageResult.results.ai_description}
              </div>

              {imageResult.results.detections?.length > 0 ? (
                <div className="space-y-2">
                  <p className="text-xs font-semibold text-slate-300">
                    Detected Objects ({imageResult.results.detections.length})
                  </p>
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
                    {imageResult.results.detections.map((d, i) => (
                      <div
                        key={i}
                        className="flex items-center justify-between rounded-xl border border-white/[0.08] bg-slate-950/80 px-3 py-2 text-xs"
                      >
                        <span className="font-semibold text-white uppercase">{d.class_name}</span>
                        <span className="font-mono text-cyan-300">{Math.round(d.confidence * 100)}% conf</span>
                      </div>
                    ))}
                  </div>
                </div>
              ) : (
                <p className="text-xs text-slate-400">0 objects detected above confidence threshold.</p>
              )}
            </div>
          )}
        </div>

        {/* ==================== 2. VIDEO UPLOAD ==================== */}
        <div className="glass-panel rounded-3xl p-6 space-y-5">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-3">
              <div className="rounded-xl bg-blue-500/15 border border-blue-500/30 p-2.5 text-blue-300">
                <Video className="h-5 w-5" />
              </div>
              <div>
                <h3 className="font-display text-sm font-semibold text-white">Video Upload & Frame-by-Frame AI</h3>
                <p className="text-[11px] text-slate-400">Supports MP4, AVI, MOV</p>
              </div>
            </div>
            {videoFile && (
              <span className="rounded-full bg-white/[0.05] border border-white/10 px-2.5 py-0.5 font-mono text-[11px] text-slate-300">
                {formatBytes(videoFile.size)}
              </span>
            )}
          </div>

          {!videoFile ? (
            <div
              onDragOver={(e) => {
                e.preventDefault();
                setVideoDragOver(true);
              }}
              onDragLeave={() => setVideoDragOver(false)}
              onDrop={(e) => {
                e.preventDefault();
                setVideoDragOver(false);
                handleSelectVideo(e.dataTransfer.files?.[0]);
              }}
              className={`rounded-2xl border-2 border-dashed p-10 text-center transition ${
                videoDragOver
                  ? 'border-blue-400 bg-blue-500/10'
                  : 'border-white/15 bg-slate-950/60 hover:border-blue-500/40'
              }`}
            >
              <FileVideo className="h-10 w-10 text-blue-400 mx-auto mb-3 opacity-85" />
              <p className="text-sm font-semibold text-white">Drag & drop a CCTV video here</p>
              <p className="text-xs text-slate-400 mt-1 mb-4">MP4, AVI, or MOV surveillance recording</p>
              <button
                type="button"
                onClick={() => videoInputRef.current?.click()}
                className="rounded-xl bg-white/[0.06] border border-white/15 px-4 py-2 text-xs font-semibold text-blue-200 hover:bg-white/[0.1] transition"
              >
                Browse Files
              </button>
            </div>
          ) : (
            <div className="space-y-4">
              <div className="overflow-hidden rounded-2xl border border-white/10 bg-black aspect-video">
                <video src={videoPreview} controls className="h-full w-full object-contain" />
              </div>

              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="text-xs text-slate-300 truncate max-w-[220px] font-medium">
                  {videoFile.name} ({formatBytes(videoFile.size)})
                </span>
                <div className="flex items-center gap-2">
                  <button
                    type="button"
                    onClick={() => videoInputRef.current?.click()}
                    disabled={videoStatus === 'UPLOADING' || videoStatus === 'PROCESSING'}
                    className="inline-flex items-center gap-1.5 rounded-xl border border-white/10 bg-white/[0.04] px-3 py-2 text-xs font-medium text-slate-200 hover:border-blue-400/40"
                  >
                    <RefreshCw className="h-3.5 w-3.5" /> Replace
                  </button>
                  <button
                    type="button"
                    onClick={handleClearVideo}
                    disabled={videoStatus === 'UPLOADING' || videoStatus === 'PROCESSING'}
                    className="inline-flex items-center gap-1.5 rounded-xl border border-rose-500/30 bg-rose-500/10 px-3 py-2 text-xs font-medium text-rose-300 hover:bg-rose-500/20"
                  >
                    <Trash2 className="h-3.5 w-3.5" /> Remove
                  </button>
                  <button
                    type="button"
                    onClick={handleAnalyzeVideo}
                    disabled={videoStatus === 'UPLOADING' || videoStatus === 'PROCESSING'}
                    className="inline-flex items-center gap-2 rounded-xl bg-gradient-to-r from-blue-500 to-cyan-400 px-4 py-2 text-xs font-semibold text-slate-950 hover:from-blue-400 hover:to-cyan-300 shadow-lg shadow-blue-500/20 disabled:opacity-50"
                  >
                    {videoStatus === 'UPLOADING' || videoStatus === 'PROCESSING' ? (
                      <Loader2 className="h-3.5 w-3.5 animate-spin" />
                    ) : (
                      <Sparkles className="h-3.5 w-3.5" />
                    )}
                    {videoStatus === 'UPLOADING'
                      ? 'Uploading...'
                      : videoStatus === 'PROCESSING'
                      ? 'Analyzing...'
                      : 'Analyze Video'}
                  </button>
                </div>
              </div>

              {/* Upload & Processing Progress Bars */}
              {(videoStatus === 'UPLOADING' || videoStatus === 'PROCESSING') && (
                <div className="rounded-xl border border-white/10 bg-slate-950/75 p-3.5 space-y-3">
                  <div className="space-y-1">
                    <div className="flex justify-between text-[11px] text-slate-300">
                      <span>1. File Upload Progress</span>
                      <span className="font-mono text-cyan-300">{videoUploadPct}%</span>
                    </div>
                    <div className="h-1.5 w-full rounded-full bg-slate-800 overflow-hidden">
                      <div className="h-full bg-cyan-400 transition-all" style={{ width: `${videoUploadPct}%` }} />
                    </div>
                  </div>
                  <div className="space-y-1">
                    <div className="flex justify-between text-[11px] text-slate-300">
                      <span>2. AI Frame-by-Frame Analysis</span>
                      <span className="font-mono text-blue-300">{videoProcessingPct}%</span>
                    </div>
                    <div className="h-1.5 w-full rounded-full bg-slate-800 overflow-hidden">
                      <div className="h-full bg-blue-500 transition-all" style={{ width: `${videoProcessingPct}%` }} />
                    </div>
                  </div>
                </div>
              )}
            </div>
          )}

          <input
            ref={videoInputRef}
            type="file"
            accept=".mp4,.avi,.mov,.mkv"
            onChange={(e) => handleSelectVideo(e.target.files?.[0])}
            className="hidden"
          />

          {/* Video Analysis Results */}
          {videoResult?.results && (
            <div className="pt-4 border-t border-white/10 space-y-4 animate-fade-in-up">
              <div className="flex items-center justify-between">
                <span className="inline-flex items-center gap-1.5 text-xs font-semibold text-emerald-300">
                  <CheckCircle2 className="h-4 w-4" /> AI Video Analysis Complete
                </span>
                <span className="font-mono text-[11px] text-slate-400">
                  Duration: {videoResult.results.duration_formatted}
                </span>
              </div>

              {videoResult.upload?.processed_video_path && (
                <div>
                  <p className="text-xs font-medium text-slate-300 mb-1.5">Processed Video Output (Annotated)</p>
                  <ClipPlayer
                    clipPath={videoResult.upload.processed_video_path}
                    thumbnailPath={videoResult.upload.annotated_path}
                    title={videoResult.upload.filename}
                  />
                </div>
              )}

              <div className="grid grid-cols-3 gap-2.5 text-center">
                <div className="rounded-xl border border-white/[0.08] bg-slate-950/70 p-2.5">
                  <span className="text-[10px] text-slate-400">People Frames</span>
                  <p className="font-display text-lg font-bold text-cyan-300">
                    {videoResult.results.object_counts?.person || 0}
                  </p>
                </div>
                <div className="rounded-xl border border-white/[0.08] bg-slate-950/70 p-2.5">
                  <span className="text-[10px] text-slate-400">Vehicle Frames</span>
                  <p className="font-display text-lg font-bold text-blue-300">
                    {(videoResult.results.object_counts?.car || 0) + (videoResult.results.object_counts?.truck || 0)}
                  </p>
                </div>
                <div className="rounded-xl border border-white/[0.08] bg-slate-950/70 p-2.5">
                  <span className="text-[10px] text-slate-400">Incidents</span>
                  <p className="font-display text-lg font-bold text-amber-300">
                    {videoResult.results.incidents?.length || 0}
                  </p>
                </div>
              </div>

              <div className="rounded-xl border border-white/10 bg-slate-950/70 p-3.5 text-xs text-slate-200 whitespace-pre-line leading-relaxed">
                {videoResult.results.ai_description}
              </div>

              {videoResult.results.incidents?.length > 0 && (
                <div className="space-y-1.5">
                  <p className="text-xs font-semibold text-slate-300">Event Timestamps</p>
                  {videoResult.results.incidents.map((inc, idx) => (
                    <div key={idx} className="flex items-center justify-between rounded-xl border border-white/[0.07] bg-slate-950/60 px-3 py-2 text-xs">
                      <div className="flex items-center gap-2">
                        <span className="font-mono text-cyan-300 flex items-center gap-1">
                          <Clock className="h-3 w-3" /> {inc.timecode}
                        </span>
                        <span className="text-white font-medium">{inc.title}</span>
                      </div>
                      <SeverityBadge severity={inc.severity} />
                    </div>
                  ))}
                </div>
              )}

              {videoResult.results.keyframes?.length > 0 && (
                <div className="grid grid-cols-3 gap-2">
                  {videoResult.results.keyframes.map((kf, idx) => (
                    <div key={idx} className="rounded-lg overflow-hidden border border-white/10 bg-black">
                      <img src={getThumbnailUrl(kf.thumbnail_filename)} alt={kf.description} className="w-full aspect-video object-cover" />
                      <p className="px-2 py-1 text-[10px] font-mono text-cyan-300 truncate">{kf.timecode}</p>
                    </div>
                  ))}
                </div>
              )}

              {/* Ask AI about this video */}
              <form onSubmit={handleAskVideo} className="flex gap-2">
                <div className="relative flex-1">
                  <MessageSquare className="absolute left-3 top-2.5 h-3.5 w-3.5 text-cyan-400" />
                  <input
                    type="text"
                    value={qaPrompt}
                    onChange={(e) => setQaPrompt(e.target.value)}
                    placeholder="Ask AI about this video (e.g., 'Did anyone loiter?')..."
                    className="w-full rounded-xl bg-slate-950 border border-white/10 pl-9 pr-3 py-2 text-xs text-white focus:border-cyan-400 focus:outline-none"
                  />
                </div>
                <button
                  type="submit"
                  disabled={qaLoading}
                  className="inline-flex items-center gap-1.5 rounded-xl bg-cyan-500/20 border border-cyan-500/40 px-3.5 py-2 text-xs font-semibold text-cyan-300 hover:bg-cyan-500/30"
                >
                  {qaLoading ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Send className="h-3.5 w-3.5" />}
                  Ask
                </button>
              </form>

              {qaAnswer && (
                <div className="rounded-xl border border-cyan-500/30 bg-cyan-950/20 p-3.5 text-xs text-slate-200 whitespace-pre-line">
                  {qaAnswer}
                </div>
              )}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}

import React, { useEffect, useState, useCallback } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  Clock,
  Eye,
  FileImage,
  FileVideo,
  FolderOpen,
  Loader2,
  LogIn,
  MessageSquare,
  Search,
  Send,
  Trash2,
  UploadCloud,
  X,
} from 'lucide-react';
import { api, getMediaUrl, getThumbnailUrl } from '../services/api';
import { useAuth } from '../context/AuthContext';
import {
  ClipPlayer,
  EmptyState,
  ErrorBanner,
  SeverityBadge,
  SkeletonGrid,
  StatusBadge,
  useToast,
} from '../components/CommonUI';

function formatBytes(bytes) {
  if (!bytes) return '0 B';
  const k = 1024;
  const sizes = ['B', 'KB', 'MB', 'GB'];
  const i = Math.floor(Math.log(bytes) / Math.log(k));
  return `${parseFloat((bytes / Math.pow(k, i)).toFixed(2))} ${sizes[i]}`;
}

export default function MyUploads() {
  const { user } = useAuth();
  const { notify } = useToast();
  const navigate = useNavigate();

  const [uploads, setUploads] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [search, setSearch] = useState('');
  const [typeFilter, setTypeFilter] = useState('ALL');
  const [statusFilter, setStatusFilter] = useState('ALL');

  // Reopen / View Results Modal
  const [modalData, setModalData] = useState(null);
  const [modalLoading, setModalLoading] = useState(false);
  const [qaPrompt, setQaPrompt] = useState('');
  const [qaAnswer, setQaAnswer] = useState('');
  const [qaLoading, setQaLoading] = useState(false);

  const loadUploads = useCallback(async () => {
    if (!user) {
      setLoading(false);
      return;
    }
    setError('');
    try {
      const res = await api.getUploads({
        file_type: typeFilter,
        status: statusFilter,
        search: search || undefined,
      });
      setUploads(res.uploads || []);
    } catch (err) {
      setError(err.message || 'Failed to load your uploads.');
    } finally {
      setLoading(false);
    }
  }, [user, typeFilter, statusFilter, search]);

  useEffect(() => {
    loadUploads();
  }, [loadUploads]);

  if (!user) {
    return (
      <div className="glass-panel rounded-3xl p-10 text-center max-w-lg mx-auto my-10 space-y-4">
        <div className="mx-auto flex h-14 w-14 items-center justify-center rounded-2xl bg-cyan-500/15 border border-cyan-400/30 text-cyan-300">
          <FolderOpen className="h-7 w-7" />
        </div>
        <h2 className="font-display text-lg font-semibold text-white">Sign In to View My Uploads</h2>
        <p className="text-xs text-slate-400">
          Your uploaded surveillance images, processed videos, and AI detection histories are isolated to your operator account.
        </p>
        <button
          onClick={() => navigate('/login')}
          className="inline-flex items-center gap-2 rounded-xl bg-gradient-to-r from-cyan-400 to-blue-500 px-5 py-2.5 text-xs font-semibold text-slate-950"
        >
          <LogIn className="h-4 w-4" /> Sign In
        </button>
      </div>
    );
  }

  const handleViewResults = async (uploadId) => {
    setModalLoading(true);
    setQaAnswer('');
    setQaPrompt('');
    try {
      const res = await api.getUploadResults(uploadId);
      setModalData(res);
    } catch (err) {
      setError(err.message);
    } finally {
      setModalLoading(false);
    }
  };

  const handleDelete = async (uploadId) => {
    try {
      await api.deleteUpload(uploadId);
      setUploads((prev) => prev.filter((u) => u.upload_id !== uploadId));
      if (modalData?.upload?.upload_id === uploadId) setModalData(null);
      notify('Upload and associated detection records deleted', 'info');
    } catch (err) {
      setError(err.message);
    }
  };

  const handleAskVideo = async (e) => {
    e.preventDefault();
    const uid = modalData?.upload?.upload_id;
    if (!uid || !qaPrompt.trim()) return;
    setQaLoading(true);
    try {
      const res = await api.askVideoQuestion(uid, qaPrompt);
      setQaAnswer(res.answer);
    } catch (err) {
      setError(err.message);
    } finally {
      setQaLoading(false);
    }
  };

  return (
    <div className="space-y-6">
      <ErrorBanner error={error} onRetry={loadUploads} />

      {/* Header & Filters */}
      <div className="glass-panel rounded-2xl p-4 flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-3 flex-1">
          <div className="relative min-w-[230px] flex-1 max-w-md">
            <Search className="absolute left-3.5 top-2.5 h-4 w-4 text-slate-400" />
            <input
              type="text"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search your uploaded images & videos..."
              className="w-full rounded-xl bg-slate-950 border border-white/10 pl-10 pr-4 py-2 text-xs text-white focus:border-cyan-400 focus:outline-none"
            />
          </div>

          <select
            value={typeFilter}
            onChange={(e) => setTypeFilter(e.target.value)}
            className="rounded-xl bg-slate-950 border border-white/10 px-3 py-2 text-xs text-white focus:border-cyan-400 focus:outline-none"
          >
            <option value="ALL">All Types</option>
            <option value="image">Images Only</option>
            <option value="video">Videos Only</option>
          </select>

          <select
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            className="rounded-xl bg-slate-950 border border-white/10 px-3 py-2 text-xs text-white focus:border-cyan-400 focus:outline-none"
          >
            <option value="ALL">All Statuses</option>
            <option value="COMPLETED">COMPLETED</option>
            <option value="PROCESSING">PROCESSING</option>
            <option value="FAILED">FAILED</option>
          </select>
        </div>

        <button
          onClick={() => navigate('/upload')}
          className="inline-flex items-center gap-2 rounded-xl bg-gradient-to-r from-cyan-400 to-blue-500 px-4 py-2 text-xs font-semibold text-slate-950 hover:from-cyan-300 hover:to-blue-400 transition"
        >
          <UploadCloud className="h-3.5 w-3.5" /> New Upload
        </button>
      </div>

      {/* Grid of User's Uploads */}
      {loading ? (
        <SkeletonGrid count={4} cols="grid-cols-1 md:grid-cols-2 xl:grid-cols-3" />
      ) : uploads.length === 0 ? (
        <EmptyState
          icon={FolderOpen}
          title="No Uploads Found"
          description="Upload a CCTV image or surveillance video in UPLOAD & ANALYZE to inspect AI detection results here."
          action={
            <button
              onClick={() => navigate('/upload')}
              className="inline-flex items-center gap-2 rounded-xl bg-gradient-to-r from-cyan-400 to-blue-500 px-4 py-2 text-xs font-semibold text-slate-950"
            >
              <UploadCloud className="h-4 w-4" /> Go to Upload & Analyze
            </button>
          }
        />
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-5">
          {uploads.map((up) => {
            const previewUrl = up.annotated_path
              ? getMediaUrl(up.annotated_path)
              : up.file_type === 'image'
              ? getMediaUrl(up.storage_path)
              : '';
            return (
              <div key={up.upload_id} className="glass-card rounded-2xl overflow-hidden flex flex-col">
                <div className="relative aspect-video bg-black border-b border-white/[0.07] flex items-center justify-center">
                  {previewUrl ? (
                    <img src={previewUrl} alt={up.filename} className="h-full w-full object-cover" />
                  ) : (
                    <FileVideo className="h-10 w-10 text-slate-600" />
                  )}
                  <div className="absolute top-2.5 left-2.5 flex items-center gap-1.5 rounded-lg bg-slate-950/85 border border-white/10 px-2 py-1 text-[10px] font-semibold text-white">
                    {up.file_type === 'image' ? (
                      <FileImage className="h-3 w-3 text-cyan-400" />
                    ) : (
                      <FileVideo className="h-3 w-3 text-blue-400" />
                    )}
                    {up.file_type.toUpperCase()}
                  </div>
                  <div className="absolute top-2.5 right-2.5">
                    <StatusBadge status={up.status} />
                  </div>
                </div>

                <div className="p-4 flex-1 flex flex-col justify-between space-y-3">
                  <div>
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-mono text-[11px] text-cyan-300">{up.camera_id}</span>
                      <span className="font-mono text-[11px] text-slate-400">{formatBytes(up.file_size_bytes)}</span>
                    </div>
                    <h3 className="text-sm font-semibold text-white truncate mt-1">{up.filename}</h3>
                    <p className="text-xs text-slate-400 mt-1 line-clamp-2">
                      {up.summary || (up.status === 'PROCESSING' ? `Processing (${up.progress}%)...` : up.error_message || 'No summary')}
                    </p>
                  </div>

                  <div className="pt-2.5 border-t border-white/[0.07] flex items-center justify-between gap-2">
                    <span className="flex items-center gap-1 text-[11px] font-mono text-slate-500">
                      <Clock className="h-3 w-3" /> {up.uploaded_at}
                    </span>
                    <div className="flex items-center gap-1.5">
                      <button
                        onClick={() => handleViewResults(up.upload_id)}
                        className="inline-flex items-center gap-1 rounded-lg bg-cyan-500/15 border border-cyan-500/35 px-2.5 py-1.5 text-[11px] font-semibold text-cyan-300 hover:bg-cyan-500/25"
                      >
                        <Eye className="h-3.5 w-3.5" /> View Results
                      </button>
                      <button
                        onClick={() => handleDelete(up.upload_id)}
                        title="Delete upload"
                        className="rounded-lg border border-rose-500/30 bg-rose-500/10 p-1.5 text-rose-300 hover:bg-rose-500/20"
                      >
                        <Trash2 className="h-3.5 w-3.5" />
                      </button>
                    </div>
                  </div>
                </div>
              </div>
            );
          })}
        </div>
      )}

      {/* Results Reopen Modal */}
      {(modalLoading || modalData) && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/85 backdrop-blur-md p-4">
          <div className="w-full max-w-3xl glass-panel rounded-3xl p-6 max-h-[90vh] overflow-y-auto space-y-4 animate-fade-in-up">
            {modalLoading ? (
              <div className="py-16 flex flex-col items-center text-slate-400">
                <Loader2 className="h-8 w-8 animate-spin text-cyan-400 mb-3" />
                <span className="text-xs">Loading stored AI analysis results...</span>
              </div>
            ) : (
              <>
                <div className="flex items-start justify-between gap-3">
                  <div>
                    <div className="flex items-center gap-2">
                      <span className="font-mono text-xs font-bold text-cyan-300">{modalData.upload?.upload_id}</span>
                      <StatusBadge status={modalData.upload?.status} />
                    </div>
                    <h3 className="font-display text-lg font-semibold text-white mt-1">
                      {modalData.upload?.filename}
                    </h3>
                    <p className="text-xs text-slate-400">
                      Uploaded {modalData.upload?.uploaded_at} · Storage: {modalData.upload?.storage_provider}
                    </p>
                  </div>
                  <button
                    onClick={() => setModalData(null)}
                    className="rounded-lg p-1.5 text-slate-400 hover:bg-white/[0.08]"
                  >
                    <X className="h-5 w-5" />
                  </button>
                </div>

                {modalData.upload?.file_type === 'image' ? (
                  <div className="overflow-hidden rounded-2xl border border-white/10 bg-black">
                    <img
                      src={getMediaUrl(modalData.upload?.annotated_path || modalData.upload?.storage_path)}
                      alt={modalData.upload?.filename}
                      className="w-full max-h-96 object-contain"
                    />
                  </div>
                ) : (
                  <ClipPlayer
                    clipPath={modalData.upload?.processed_video_path || modalData.upload?.storage_path}
                    thumbnailPath={modalData.upload?.annotated_path}
                    title={modalData.upload?.filename}
                  />
                )}

                {modalData.results && (
                  <>
                    <div className="rounded-xl border border-white/10 bg-slate-950/75 p-4 text-xs text-slate-200 whitespace-pre-line leading-relaxed">
                      <strong className="text-cyan-300 block mb-1">AI Description & Summary:</strong>
                      {modalData.results.ai_description}
                    </div>

                    {modalData.results.detections?.length > 0 && (
                      <div className="grid grid-cols-2 sm:grid-cols-3 gap-2">
                        {modalData.results.detections.map((d, idx) => (
                          <div key={idx} className="rounded-xl border border-white/[0.08] bg-slate-950/70 px-3 py-2 text-xs flex justify-between">
                            <span className="font-semibold text-white uppercase">{d.class_name}</span>
                            <span className="font-mono text-cyan-300">{Math.round(d.confidence * 100)}%</span>
                          </div>
                        ))}
                      </div>
                    )}

                    {modalData.results.incidents?.length > 0 && (
                      <div className="space-y-1.5">
                        <p className="text-xs font-semibold text-slate-300">Recorded Incidents</p>
                        {modalData.results.incidents.map((inc, i) => (
                          <div key={i} className="flex items-center justify-between rounded-xl border border-white/[0.07] bg-slate-950/60 px-3 py-2 text-xs">
                            <span>
                              {inc.timecode && <span className="font-mono text-cyan-300 mr-2">[{inc.timecode}]</span>}
                              {inc.title}
                            </span>
                            <SeverityBadge severity={inc.severity} />
                          </div>
                        ))}
                      </div>
                    )}

                    {modalData.results.keyframes?.length > 0 && modalData.upload?.file_type === 'video' && (
                      <div className="grid grid-cols-3 gap-2">
                        {modalData.results.keyframes.map((kf, idx) => (
                          <div key={idx} className="rounded-lg overflow-hidden border border-white/10 bg-black">
                            <img src={getThumbnailUrl(kf.thumbnail_filename)} alt={kf.description} className="w-full aspect-video object-cover" />
                            <p className="px-2 py-1 text-[10px] font-mono text-cyan-300 truncate">{kf.timecode}</p>
                          </div>
                        ))}
                      </div>
                    )}

                    {modalData.upload?.file_type === 'video' && (
                      <form onSubmit={handleAskVideo} className="flex gap-2 pt-2">
                        <div className="relative flex-1">
                          <MessageSquare className="absolute left-3 top-2.5 h-3.5 w-3.5 text-cyan-400" />
                          <input
                            type="text"
                            value={qaPrompt}
                            onChange={(e) => setQaPrompt(e.target.value)}
                            placeholder="Ask AI a question about this previously analyzed video..."
                            className="w-full rounded-xl bg-slate-950 border border-white/10 pl-9 pr-3 py-2 text-xs text-white focus:border-cyan-400 focus:outline-none"
                          />
                        </div>
                        <button
                          type="submit"
                          disabled={qaLoading}
                          className="inline-flex items-center gap-1.5 rounded-xl bg-cyan-500/20 border border-cyan-500/40 px-3.5 py-2 text-xs font-semibold text-cyan-300"
                        >
                          {qaLoading ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Send className="h-3.5 w-3.5" />}
                          Ask
                        </button>
                      </form>
                    )}

                    {qaAnswer && (
                      <div className="rounded-xl border border-cyan-500/30 bg-cyan-950/20 p-3.5 text-xs text-slate-200 whitespace-pre-line">
                        {qaAnswer}
                      </div>
                    )}
                  </>
                )}
              </>
            )}
          </div>
        </div>
      )}
    </div>
  );
}

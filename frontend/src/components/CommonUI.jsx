import React, { createContext, useCallback, useContext, useState } from 'react';
import {
  AlertTriangle,
  CheckCircle2,
  Eye,
  Film,
  Info,
  Play,
  RefreshCw,
  ShieldAlert,
  X,
  XCircle,
} from 'lucide-react';
import { getClipMjpegUrl, getClipUrl, getThumbnailUrl } from '../services/api';

/* ============================================================================
 * Toast Notification System
 * ========================================================================== */
const ToastContext = createContext(null);

export function ToastProvider({ children }) {
  const [toasts, setToasts] = useState([]);

  const notify = useCallback((message, type = 'info') => {
    const id = Date.now() + Math.random();
    setToasts((prev) => [...prev, { id, message, type }]);
    setTimeout(() => {
      setToasts((prev) => prev.filter((t) => t.id !== id));
    }, 3600);
  }, []);

  const dismiss = (id) => setToasts((prev) => prev.filter((t) => t.id !== id));

  return (
    <ToastContext.Provider value={{ notify }}>
      {children}
      <div className="fixed bottom-5 right-5 z-[100] flex flex-col gap-2.5 max-w-sm w-full pointer-events-none px-4 sm:px-0">
        {toasts.map((t) => {
          const styles = {
            success: 'border-emerald-500/40 bg-[#071917]/95 text-emerald-200',
            error: 'border-rose-500/40 bg-[#1c0910]/95 text-rose-200',
            warning: 'border-amber-500/40 bg-[#1a1306]/95 text-amber-200',
            info: 'border-cyan-500/40 bg-[#081526]/95 text-cyan-200',
          };
          const Icon =
            t.type === 'success'
              ? CheckCircle2
              : t.type === 'error'
              ? XCircle
              : t.type === 'warning'
              ? AlertTriangle
              : Info;
          return (
            <div
              key={t.id}
              className={`pointer-events-auto animate-fade-in-up flex items-center justify-between gap-3 rounded-xl border px-4 py-3 text-xs font-medium shadow-2xl backdrop-blur-xl ${
                styles[t.type] || styles.info
              }`}
            >
              <div className="flex items-center gap-2.5">
                <Icon className="h-4 w-4 shrink-0" />
                <span>{t.message}</span>
              </div>
              <button onClick={() => dismiss(t.id)} className="opacity-70 hover:opacity-100">
                <X className="h-3.5 w-3.5" />
              </button>
            </div>
          );
        })}
      </div>
    </ToastContext.Provider>
  );
}

export function useToast() {
  return useContext(ToastContext) || { notify: () => {} };
}

/* ============================================================================
 * Brand Mark
 * ========================================================================== */
export function EyeQLogo({ size = 'md', showTagline = false }) {
  const boxSize = size === 'lg' ? 'h-12 w-12' : size === 'sm' ? 'h-8 w-8' : 'h-10 w-10';
  const iconSize = size === 'lg' ? 'h-6 w-6' : size === 'sm' ? 'h-4 w-4' : 'h-5 w-5';
  return (
    <div className="flex items-center gap-3 select-none">
      <div
        className={`relative flex ${boxSize} shrink-0 items-center justify-center rounded-xl bg-gradient-to-br from-cyan-500/20 via-blue-600/20 to-indigo-600/20 border border-cyan-400/40 shadow-lg shadow-cyan-500/15`}
      >
        <Eye className={`${iconSize} text-cyan-300`} />
        <span className="absolute -right-0.5 -top-0.5 h-2.5 w-2.5 rounded-full bg-cyan-400 ring-2 ring-[#050b16]" />
      </div>
      <div className="min-w-0">
        <div className="flex items-center gap-2">
          <span className="font-display text-base font-bold tracking-tight text-white">
            EYE Q <span className="text-cyan-400">AI</span>
          </span>
        </div>
        {showTagline && (
          <p className="truncate text-[11px] text-slate-400">Intelligent Vision. Safer Tomorrow.</p>
        )}
      </div>
    </div>
  );
}

/* ============================================================================
 * Badges
 * ========================================================================== */
export function SeverityBadge({ severity }) {
  const sev = (severity || 'LOW').toUpperCase();
  const styles = {
    CRITICAL: 'bg-rose-500/15 text-rose-300 border-rose-500/35 shadow-[0_0_12px_rgba(244,63,94,0.18)]',
    HIGH: 'bg-amber-500/15 text-amber-300 border-amber-500/35',
    MEDIUM: 'bg-sky-500/15 text-sky-300 border-sky-500/35',
    LOW: 'bg-emerald-500/15 text-emerald-300 border-emerald-500/35',
  };
  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-[11px] font-semibold tracking-wide ${
        styles[sev] || styles.LOW
      }`}
    >
      <span
        className={`h-1.5 w-1.5 rounded-full ${
          sev === 'CRITICAL'
            ? 'bg-rose-400 animate-pulse'
            : sev === 'HIGH'
            ? 'bg-amber-400'
            : sev === 'MEDIUM'
            ? 'bg-sky-400'
            : 'bg-emerald-400'
        }`}
      />
      {sev}
    </span>
  );
}

export function StatusBadge({ status }) {
  const st = (status || 'NEW').toUpperCase();
  const styles = {
    NEW: 'bg-cyan-500/15 text-cyan-300 border-cyan-500/35',
    ACKNOWLEDGED: 'bg-indigo-500/15 text-indigo-300 border-indigo-500/35',
    INVESTIGATING: 'bg-amber-500/15 text-amber-300 border-amber-500/35',
    RESOLVED: 'bg-emerald-500/15 text-emerald-300 border-emerald-500/35',
    FALSE_POSITIVE: 'bg-slate-500/15 text-slate-300 border-slate-500/35',
    ACTIVE: 'bg-emerald-500/15 text-emerald-300 border-emerald-500/35',
    OFFLINE: 'bg-rose-500/15 text-rose-300 border-rose-500/35',
    MAINTENANCE: 'bg-amber-500/15 text-amber-300 border-amber-500/35',
  };
  return (
    <span
      className={`inline-flex items-center rounded-md border px-2 py-0.5 text-[11px] font-medium tracking-wide ${
        styles[st] || 'bg-slate-800/70 text-slate-300 border-slate-700'
      }`}
    >
      {st}
    </span>
  );
}

/* ============================================================================
 * Skeleton Loaders & States
 * ========================================================================== */
export function SkeletonDashboard() {
  return (
    <div className="space-y-6 animate-pulse">
      <div className="h-16 rounded-2xl bg-slate-900/70 border border-white/5" />
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-6 gap-4">
        {Array.from({ length: 6 }).map((_, i) => (
          <div key={i} className="h-28 rounded-2xl bg-slate-900/70 border border-white/5 p-4 space-y-3">
            <div className="h-3 w-24 rounded bg-slate-800" />
            <div className="h-7 w-14 rounded bg-slate-800" />
            <div className="h-2.5 w-20 rounded bg-slate-800/70" />
          </div>
        ))}
      </div>
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
        <div className="lg:col-span-7 h-72 rounded-2xl bg-slate-900/70 border border-white/5" />
        <div className="lg:col-span-5 h-72 rounded-2xl bg-slate-900/70 border border-white/5" />
      </div>
    </div>
  );
}

export function SkeletonGrid({ count = 4, cols = 'grid-cols-1 md:grid-cols-2' }) {
  return (
    <div className={`grid ${cols} gap-5 animate-pulse`}>
      {Array.from({ length: count }).map((_, i) => (
        <div key={i} className="h-52 rounded-2xl bg-slate-900/70 border border-white/5 p-5 space-y-3">
          <div className="h-4 w-32 rounded bg-slate-800" />
          <div className="h-4 w-3/4 rounded bg-slate-800/80" />
          <div className="h-20 w-full rounded-xl bg-slate-800/50" />
        </div>
      ))}
    </div>
  );
}

export function LoadingState({ label = 'Synchronizing EYE Q AI telemetry...' }) {
  return <SkeletonGrid count={4} />;
}

export function ErrorBanner({ error, onRetry }) {
  if (!error) return null;
  return (
    <div className="animate-fade-in-up flex items-center justify-between gap-4 rounded-xl border border-rose-500/40 bg-rose-950/30 px-4 py-3 text-xs sm:text-sm text-rose-200 mb-5">
      <div className="flex items-center gap-2.5">
        <XCircle className="h-5 w-5 text-rose-400 shrink-0" />
        <span>{error}</span>
      </div>
      {onRetry && (
        <button
          onClick={onRetry}
          className="inline-flex items-center gap-1.5 rounded-lg bg-rose-500/20 px-3 py-1.5 text-xs font-semibold text-rose-200 hover:bg-rose-500/30 transition"
        >
          <RefreshCw className="h-3.5 w-3.5" />
          Retry
        </button>
      )}
    </div>
  );
}

export function EmptyState({ icon: Icon = ShieldAlert, title, description, action }) {
  return (
    <div className="glass-panel flex flex-col items-center justify-center rounded-2xl px-6 py-14 text-center animate-fade-in-up">
      <div className="mb-3.5 rounded-2xl bg-slate-900/90 p-4 text-cyan-400 border border-white/10 shadow-lg shadow-cyan-500/10">
        <Icon className="h-7 w-7" />
      </div>
      <h3 className="text-base font-semibold text-white">{title}</h3>
      <p className="mt-1.5 max-w-md text-xs sm:text-sm text-slate-400 leading-relaxed">{description}</p>
      {action && <div className="mt-5">{action}</div>}
    </div>
  );
}

/* ============================================================================
 * Smart Video Clip Player (HTML5 Video + MJPEG Fallback)
 * ========================================================================== */
export function ClipPlayer({ clipPath, thumbnailPath, title = 'Evidence Clip', className = '' }) {
  const [useMjpeg, setUseMjpeg] = useState(false);
  const [playingMjpeg, setPlayingMjpeg] = useState(false);
  const videoUrl = getClipUrl(clipPath);
  const mjpegUrl = getClipMjpegUrl(clipPath);
  const thumbUrl = getThumbnailUrl(thumbnailPath);

  if (!videoUrl) {
    return (
      <div
        className={`flex flex-col items-center justify-center rounded-xl bg-slate-950/90 border border-white/10 aspect-video text-slate-500 ${className}`}
      >
        <Film className="h-7 w-7 mb-1.5 opacity-60" />
        <span className="text-xs">No video clip attached</span>
      </div>
    );
  }

  if (useMjpeg) {
    return (
      <div className={`relative overflow-hidden rounded-xl bg-black border border-white/10 aspect-video ${className}`}>
        {playingMjpeg ? (
          <img src={mjpegUrl} alt={title} className="h-full w-full object-contain" />
        ) : (
          <div className="relative h-full w-full">
            {thumbUrl ? (
              <img src={thumbUrl} alt={title} className="h-full w-full object-cover opacity-85" />
            ) : (
              <div className="h-full w-full bg-slate-950" />
            )}
            <button
              onClick={() => setPlayingMjpeg(true)}
              className="absolute inset-0 flex flex-col items-center justify-center bg-slate-950/45 hover:bg-slate-950/30 transition group"
            >
              <div className="flex h-12 w-12 items-center justify-center rounded-full bg-gradient-to-br from-cyan-400 to-blue-500 text-slate-950 shadow-xl shadow-cyan-500/30 group-hover:scale-105 transition">
                <Play className="h-5 w-5 fill-current ml-0.5" />
              </div>
              <span className="mt-2 text-[11px] font-semibold text-white bg-slate-950/80 border border-white/10 px-2.5 py-0.5 rounded-full">
                Play Evidence Stream
              </span>
            </button>
          </div>
        )}
        {playingMjpeg && (
          <button
            onClick={() => setPlayingMjpeg(false)}
            className="absolute bottom-2 right-2 rounded-lg bg-slate-950/85 border border-white/15 px-2.5 py-1 text-[11px] font-medium text-slate-200 hover:bg-slate-800"
          >
            Pause
          </button>
        )}
      </div>
    );
  }

  return (
    <div className={`relative overflow-hidden rounded-xl bg-black border border-white/10 aspect-video ${className}`}>
      <video
        src={videoUrl}
        poster={thumbUrl || undefined}
        controls
        preload="metadata"
        onError={() => setUseMjpeg(true)}
        className="h-full w-full object-contain"
      />
    </div>
  );
}

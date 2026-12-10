import React from 'react';
import { useNavigate } from 'react-router-dom';
import {
  Activity,
  ArrowRight,
  Bell,
  Camera,
  Cpu,
  Database,
  Eye,
  FileText,
  Lock,
  Search,
  ShieldCheck,
  Sparkles,
  Video,
  Zap,
} from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { EyeQLogo } from '../components/CommonUI';

const FEATURES = [
  {
    icon: Video,
    title: 'Real-Time CCTV Matrix',
    desc: 'Stream RTSP IP cameras, USB webcams, or recorded footage with live OpenCV + YOLOv8 bounding boxes and confidence telemetry.',
  },
  {
    icon: Sparkles,
    title: 'AI Incident Narration',
    desc: 'Automatically converts computer vision events (intrusions, loitering, unattended objects) into timestamped forensic descriptions.',
  },
  {
    icon: Search,
    title: 'Natural-Language Smart Search',
    desc: 'Ask investigator questions in plain English—filter by camera, time window, and activity—and retrieve video clips as evidence.',
  },
  {
    icon: Bell,
    title: 'Priority Alerts Center',
    desc: 'Configurable threshold policies with Critical, High, Medium, and Low severity workflows and instant WebSocket notifications.',
  },
  {
    icon: Database,
    title: 'MongoDB Atlas Persistence',
    desc: 'Structured schemas and indexed collections for cameras, events, descriptions, alerts, search history, and audit logs.',
  },
  {
    icon: FileText,
    title: 'Forensic Case Dossiers',
    desc: 'Compile verified incident exhibits and timestamps into signed HTML and Markdown investigation reports in one click.',
  },
];

const TECH_STACK = [
  { label: 'YOLOv8 + OpenCV', role: 'Object & Zone Analytics' },
  { label: 'LLM & NLP Engine', role: 'Event Narration & RAG' },
  { label: 'FastAPI + WebSockets', role: 'Real-Time Backend' },
  { label: 'MongoDB Atlas', role: 'Indexed Cloud Database' },
  { label: 'React + Tailwind', role: 'Command Center UI' },
];

export default function LandingPage() {
  const navigate = useNavigate();
  const { user, systemStatus } = useAuth();

  return (
    <div className="min-h-screen bg-[#030712] bg-cyber-grid text-slate-100 relative overflow-hidden">
      {/* Ambient Radial Glows */}
      <div className="pointer-events-none absolute -top-40 left-1/2 -translate-x-1/2 h-[520px] w-[900px] rounded-full bg-cyan-500/10 blur-[140px]" />
      <div className="pointer-events-none absolute top-[38%] -right-40 h-[420px] w-[420px] rounded-full bg-blue-600/10 blur-[130px]" />

      {/* Top Navigation */}
      <header className="sticky top-0 z-40 border-b border-white/[0.06] bg-[#030712]/75 backdrop-blur-xl">
        <div className="mx-auto flex max-w-7xl items-center justify-between px-5 py-4">
          <EyeQLogo showTagline />

          <nav className="hidden md:flex items-center gap-7 text-xs font-medium text-slate-300">
            <a href="#features" className="hover:text-cyan-300 transition">Capabilities</a>
            <a href="#architecture" className="hover:text-cyan-300 transition">Architecture</a>
            <button onClick={() => navigate('/search')} className="hover:text-cyan-300 transition">
              Smart Search
            </button>
            <button onClick={() => navigate('/live')} className="hover:text-cyan-300 transition">
              Live Feeds
            </button>
          </nav>

          <div className="flex items-center gap-2.5">
            {user ? (
              <button
                onClick={() => navigate('/dashboard')}
                className="inline-flex items-center gap-2 rounded-xl bg-gradient-to-r from-cyan-400 to-blue-500 px-4 py-2 text-xs font-semibold text-slate-950 hover:from-cyan-300 hover:to-blue-400 transition shadow-lg shadow-cyan-500/20"
              >
                Open Command Center <ArrowRight className="h-3.5 w-3.5" />
              </button>
            ) : (
              <>
                <button
                  onClick={() => navigate('/login')}
                  className="rounded-xl border border-white/10 bg-white/[0.03] px-4 py-2 text-xs font-semibold text-slate-200 hover:border-cyan-400/40 hover:text-white transition"
                >
                  Sign In
                </button>
                <button
                  onClick={() => navigate('/register')}
                  className="inline-flex items-center gap-1.5 rounded-xl bg-gradient-to-r from-cyan-400 to-blue-500 px-4 py-2 text-xs font-semibold text-slate-950 hover:from-cyan-300 hover:to-blue-400 transition shadow-lg shadow-cyan-500/20"
                >
                  Get Started <ArrowRight className="h-3.5 w-3.5" />
                </button>
              </>
            )}
          </div>
        </div>
      </header>

      {/* Hero Section */}
      <section className="relative mx-auto max-w-7xl px-5 pt-16 pb-20 lg:pt-24 lg:pb-28">
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-12 items-center">
          <div className="lg:col-span-7 space-y-6 animate-fade-in-up">
            <div className="inline-flex items-center gap-2 rounded-full border border-cyan-400/30 bg-cyan-500/10 px-3.5 py-1.5 text-xs font-medium text-cyan-300">
              <span className="h-2 w-2 rounded-full bg-cyan-400 animate-pulse" />
              EYE Q AI Platform · {systemStatus?.yolo_active ? 'YOLOv8 Neural Engine Active' : 'Vision Engine Ready'}
            </div>

            <h1 className="font-display text-4xl sm:text-5xl lg:text-6xl font-bold tracking-tight leading-[1.08] text-white">
              Intelligent Vision.{' '}
              <span className="text-gradient-cyan block mt-1">Safer Tomorrow.</span>
            </h1>

            <p className="max-w-2xl text-sm sm:text-base text-slate-400 leading-relaxed">
              An enterprise AI surveillance command center that turns raw CCTV streams into structured forensic
              intelligence—combining real-time object detection, AI-narrated incident logs, configurable priority
              alerts, and plain-English video search.
            </p>

            <div className="flex flex-wrap items-center gap-3.5 pt-2">
              <button
                onClick={() => navigate('/dashboard')}
                className="inline-flex items-center gap-2 rounded-xl bg-gradient-to-r from-cyan-400 to-blue-500 px-6 py-3.5 text-sm font-semibold text-slate-950 hover:from-cyan-300 hover:to-blue-400 transition shadow-xl shadow-cyan-500/25"
              >
                Launch Command Center <ArrowRight className="h-4 w-4" />
              </button>
              <button
                onClick={() => navigate('/login')}
                className="inline-flex items-center gap-2 rounded-xl border border-white/15 bg-white/[0.04] px-6 py-3.5 text-sm font-semibold text-white hover:border-cyan-400/40 hover:bg-white/[0.07] transition"
              >
                <Lock className="h-4 w-4 text-cyan-400" />
                Operator Access
              </button>
            </div>

            <div className="grid grid-cols-3 gap-4 pt-6 border-t border-white/[0.08] max-w-lg">
              <div>
                <p className="font-display text-xl font-bold text-white">YOLOv8</p>
                <p className="text-[11px] text-slate-400">Multi-object tracking</p>
              </div>
              <div>
                <p className="font-display text-xl font-bold text-cyan-300">NLP RAG</p>
                <p className="text-[11px] text-slate-400">Plain-English video query</p>
              </div>
              <div>
                <p className="font-display text-xl font-bold text-white">Atlas</p>
                <p className="text-[11px] text-slate-400">MongoDB persistence</p>
              </div>
            </div>
          </div>

          {/* Animated Futuristic Vision HUD Visual */}
          <div className="lg:col-span-5">
            <div className="relative glass-panel rounded-3xl p-5 overflow-hidden glow-cyan animate-float">
              <div className="flex items-center justify-between border-b border-white/[0.08] pb-3 mb-4">
                <div className="flex items-center gap-2">
                  <Eye className="h-4 w-4 text-cyan-400" />
                  <span className="font-mono text-xs font-semibold text-white">EYE_Q_CORE · TELEMETRY</span>
                </div>
                <span className="inline-flex items-center gap-1.5 rounded-full bg-emerald-500/15 border border-emerald-500/30 px-2.5 py-0.5 text-[10px] font-semibold text-emerald-300">
                  <span className="h-1.5 w-1.5 rounded-full bg-emerald-400 animate-pulse" />
                  SYSTEM ONLINE
                </span>
              </div>

              {/* Neural Scan Viewport */}
              <div className="relative h-56 rounded-2xl border border-cyan-500/25 bg-[#040812] overflow-hidden p-4 flex flex-col justify-between">
                <div className="pointer-events-none absolute inset-x-0 h-12 bg-gradient-to-b from-cyan-400/20 to-transparent animate-scan-line" />

                {/* Corner reticles */}
                <div className="flex justify-between">
                  <div className="h-4 w-4 border-t-2 border-l-2 border-cyan-400/70" />
                  <div className="h-4 w-4 border-t-2 border-r-2 border-cyan-400/70" />
                </div>

                {/* Simulated AI pipeline telemetry badges (System Capabilities, NOT fake video) */}
                <div className="space-y-2.5 my-auto">
                  <div className="flex items-center justify-between rounded-xl border border-white/[0.08] bg-slate-900/70 px-3.5 py-2.5 text-xs">
                    <span className="flex items-center gap-2 text-slate-300">
                      <Cpu className="h-4 w-4 text-cyan-400" />
                      Vision Pipeline
                    </span>
                    <span className="font-mono text-cyan-300">
                      {systemStatus?.yolo_active ? 'YOLOv8n + OpenCV' : 'OpenCV CV'}
                    </span>
                  </div>
                  <div className="flex items-center justify-between rounded-xl border border-white/[0.08] bg-slate-900/70 px-3.5 py-2.5 text-xs">
                    <span className="flex items-center gap-2 text-slate-300">
                      <Zap className="h-4 w-4 text-blue-400" />
                      Query Grounding
                    </span>
                    <span className="font-mono text-blue-300">NLP + Video Clips</span>
                  </div>
                  <div className="flex items-center justify-between rounded-xl border border-white/[0.08] bg-slate-900/70 px-3.5 py-2.5 text-xs">
                    <span className="flex items-center gap-2 text-slate-300">
                      <ShieldCheck className="h-4 w-4 text-emerald-400" />
                      Database Engine
                    </span>
                    <span className="font-mono text-emerald-300">
                      {systemStatus?.database?.mongodb?.connected ? 'MongoDB Atlas' : 'Ready (SQLite/Atlas)'}
                    </span>
                  </div>
                </div>

                <div className="flex justify-between">
                  <div className="h-4 w-4 border-b-2 border-l-2 border-cyan-400/70" />
                  <div className="h-4 w-4 border-b-2 border-r-2 border-cyan-400/70" />
                </div>
              </div>

              <div className="mt-4 flex items-center justify-between text-[11px] text-slate-400">
                <span className="flex items-center gap-1.5">
                  <Activity className="h-3.5 w-3.5 text-cyan-400" />
                  FastAPI + WebSocket Telemetry
                </span>
                <button
                  onClick={() => navigate('/dashboard')}
                  className="font-semibold text-cyan-300 hover:text-cyan-200"
                >
                  Enter Console →
                </button>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* Features Showcase */}
      <section id="features" className="mx-auto max-w-7xl px-5 py-16 border-t border-white/[0.06]">
        <div className="max-w-2xl mb-10">
          <span className="text-xs font-semibold uppercase tracking-[0.2em] text-cyan-400">
            Platform Capabilities
          </span>
          <h2 className="font-display text-2xl sm:text-3xl font-bold text-white mt-2">
            Engineered for Modern Security Operations
          </h2>
          <p className="text-sm text-slate-400 mt-2">
            Every module connects directly to real computer vision pipelines, indexed storage, and verifiable clip retrieval.
          </p>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-5">
          {FEATURES.map((f) => {
            const Icon = f.icon;
            return (
              <div key={f.title} className="glass-card rounded-2xl p-6 space-y-3">
                <div className="flex h-11 w-11 items-center justify-center rounded-xl bg-cyan-500/10 border border-cyan-500/30 text-cyan-300">
                  <Icon className="h-5 w-5" />
                </div>
                <h3 className="font-display text-base font-semibold text-white">{f.title}</h3>
                <p className="text-xs text-slate-400 leading-relaxed">{f.desc}</p>
              </div>
            );
          })}
        </div>
      </section>

      {/* Architecture Strip */}
      <section id="architecture" className="mx-auto max-w-7xl px-5 py-16 border-t border-white/[0.06]">
        <div className="glass-panel rounded-3xl p-7 sm:p-10 flex flex-col lg:flex-row items-start lg:items-center justify-between gap-8">
          <div className="max-w-xl space-y-2">
            <span className="text-xs font-semibold uppercase tracking-[0.2em] text-blue-400">
              End-to-End Stack
            </span>
            <h2 className="font-display text-2xl font-bold text-white">
              From Raw Video Frames to Actionable Evidence
            </h2>
            <p className="text-xs sm:text-sm text-slate-400">
              Built on Python, OpenCV, YOLOv8, FastAPI, MongoDB Atlas, and React for low-latency security operations.
            </p>
          </div>

          <div className="grid grid-cols-2 sm:grid-cols-3 gap-3 w-full lg:w-auto">
            {TECH_STACK.map((t) => (
              <div key={t.label} className="rounded-xl border border-white/[0.08] bg-slate-950/75 px-4 py-3">
                <p className="text-xs font-semibold text-white">{t.label}</p>
                <p className="text-[11px] text-slate-400 mt-0.5">{t.role}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* Footer */}
      <footer className="border-t border-white/[0.06] py-8 px-5">
        <div className="mx-auto max-w-7xl flex flex-col sm:flex-row items-center justify-between gap-4 text-xs text-slate-500">
          <div className="flex items-center gap-2">
            <Camera className="h-4 w-4 text-cyan-400" />
            <span>EYE Q AI — Intelligent Vision. Safer Tomorrow.</span>
          </div>
          <div className="flex items-center gap-5">
            <button onClick={() => navigate('/login')} className="hover:text-slate-300">Sign In</button>
            <button onClick={() => navigate('/register')} className="hover:text-slate-300">Register</button>
            <button onClick={() => navigate('/dashboard')} className="hover:text-cyan-300">Command Center</button>
          </div>
        </div>
      </footer>
    </div>
  );
}

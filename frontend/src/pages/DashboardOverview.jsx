import React, { useEffect, useState, useCallback } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  Activity,
  Bell,
  Camera,
  Car,
  Clock,
  RefreshCw,
  Search,
  ShieldAlert,
  Users,
  Video,
} from 'lucide-react';
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { api } from '../services/api';
import { useAuth } from '../context/AuthContext';
import { ErrorBanner, SeverityBadge, SkeletonDashboard, StatusBadge } from '../components/CommonUI';

const SEVERITY_COLORS = {
  CRITICAL: '#f43f5e',
  HIGH: '#f59e0b',
  MEDIUM: '#38bdf8',
  LOW: '#10b981',
};

export default function DashboardOverview() {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const { user, liveNotifications } = useAuth();
  const navigate = useNavigate();

  const fetchDashboard = useCallback(async () => {
    setError('');
    try {
      const res = await api.getDashboardSummary();
      setData(res);
    } catch (err) {
      setError(err.message || 'Failed to load dashboard telemetry.');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    fetchDashboard();
  }, [fetchDashboard, liveNotifications.length, user?.user_id]);

  if (loading) return <SkeletonDashboard />;

  const kpis = data?.kpis || {};
  const recentEvents = data?.recent_events || [];
  const trends = data?.detection_trends || [];
  const byCategory = data?.incident_analytics?.by_category || [];
  const bySeverity = (data?.incident_analytics?.by_severity || []).filter((s) => s.count > 0);
  const cameraActivity = data?.camera_activity || [];

  const statCards = [
    {
      label: 'Total Cameras',
      value: kpis.total_cameras ?? 0,
      sub: `${kpis.active_cameras ?? 0} live streaming`,
      icon: Camera,
      accent: 'text-cyan-300 bg-cyan-500/10 border-cyan-500/30',
      to: '/cameras',
    },
    {
      label: 'Active Feeds',
      value: kpis.active_cameras ?? 0,
      sub: kpis.active_cameras > 0 ? 'Streams online' : 'Awaiting stream source',
      icon: Video,
      accent: 'text-emerald-300 bg-emerald-500/10 border-emerald-500/30',
      to: '/live',
    },
    {
      label: 'People Detected',
      value: kpis.people_detected ?? 0,
      sub: 'Indexed frames',
      icon: Users,
      accent: 'text-blue-300 bg-blue-500/10 border-blue-500/30',
      to: '/incidents',
    },
    {
      label: 'Vehicles Detected',
      value: kpis.vehicles_detected ?? 0,
      sub: 'Tracked transport',
      icon: Car,
      accent: 'text-indigo-300 bg-indigo-500/10 border-indigo-500/30',
      to: '/incidents',
    },
    {
      label: 'Suspicious Events',
      value: kpis.suspicious_activities ?? 0,
      sub: 'AI classified',
      icon: ShieldAlert,
      accent: 'text-amber-300 bg-amber-500/10 border-amber-500/30',
      to: '/incidents',
    },
    {
      label: 'Security Alerts',
      value: kpis.total_security_alerts ?? 0,
      sub: `${kpis.open_security_alerts ?? 0} requiring review`,
      icon: Bell,
      accent: 'text-rose-300 bg-rose-500/10 border-rose-500/30',
      to: '/alerts',
    },
  ];

  return (
    <div className="space-y-6">
      <ErrorBanner error={error} onRetry={fetchDashboard} />

      {/* Live Status Bar */}
      <div className="glass-panel rounded-2xl p-4 sm:px-5 flex flex-wrap items-center justify-between gap-4">
        <div className="flex items-center gap-3.5">
          <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-cyan-500/15 border border-cyan-400/30">
            <Activity className="h-5 w-5 text-cyan-300" />
          </div>
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <span className="font-display text-sm font-semibold text-white">EYE Q AI Command Center</span>
              <span className="inline-flex items-center gap-1.5 rounded-full bg-emerald-500/15 border border-emerald-500/30 px-2.5 py-0.5 text-[10px] font-semibold text-emerald-300">
                <span className="h-1.5 w-1.5 rounded-full bg-emerald-400 animate-pulse" />
                ONLINE
              </span>
            </div>
            <p className="text-xs text-slate-400 mt-0.5">
              Vision: {data?.system_health?.yolo_active ? 'YOLOv8 Neural Detector' : 'OpenCV Engine'} · Storage:{' '}
              {data?.system_health?.mongodb_connected ? 'MongoDB Atlas' : 'SQLite Local Store'}
            </p>
          </div>
        </div>

        <div className="flex items-center gap-2.5">
          <button
            onClick={() => navigate('/search')}
            className="inline-flex items-center gap-2 rounded-xl bg-gradient-to-r from-cyan-400 to-blue-500 px-4 py-2 text-xs font-semibold text-slate-950 hover:from-cyan-300 hover:to-blue-400 transition shadow-lg shadow-cyan-500/20"
          >
            <Search className="h-3.5 w-3.5" />
            Smart Video Search
          </button>
          <button
            onClick={fetchDashboard}
            className="inline-flex items-center gap-1.5 rounded-xl border border-white/10 bg-white/[0.03] px-3 py-2 text-xs font-medium text-slate-300 hover:border-cyan-400/40 hover:text-white transition"
          >
            <RefreshCw className="h-3.5 w-3.5" />
            Refresh
          </button>
        </div>
      </div>

      {/* 6 KPI Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-6 gap-4">
        {statCards.map((card) => {
          const Icon = card.icon;
          return (
            <button
              key={card.label}
              onClick={() => navigate(card.to)}
              className="glass-card rounded-2xl p-4 text-left flex flex-col justify-between hover:-translate-y-0.5"
            >
              <div className="flex items-center justify-between mb-3">
                <span className="text-xs font-medium text-slate-400">{card.label}</span>
                <div className={`rounded-xl border p-2 ${card.accent}`}>
                  <Icon className="h-4 w-4" />
                </div>
              </div>
              <div>
                <div className="font-display text-2xl font-bold text-white tracking-tight">{card.value}</div>
                <p className="text-[11px] text-slate-400 mt-1">{card.sub}</p>
              </div>
            </button>
          );
        })}
      </div>

      {/* Charts */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
        <div className="lg:col-span-7 glass-panel rounded-2xl p-5">
          <div className="mb-4">
            <h2 className="font-display text-sm font-semibold text-white">Detection Trends</h2>
            <p className="text-xs text-slate-400">Hourly AI-indexed incidents and person detections</p>
          </div>
          <div className="h-64 w-full">
            {trends.length > 0 ? (
              <ResponsiveContainer width="100%" height="100%">
                <AreaChart data={trends}>
                  <defs>
                    <linearGradient id="incGrad" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="5%" stopColor="#22d3ee" stopOpacity={0.35} />
                      <stop offset="95%" stopColor="#22d3ee" stopOpacity={0} />
                    </linearGradient>
                    <linearGradient id="pplGrad" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="5%" stopColor="#3b82f6" stopOpacity={0.35} />
                      <stop offset="95%" stopColor="#3b82f6" stopOpacity={0} />
                    </linearGradient>
                  </defs>
                  <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                  <XAxis dataKey="hour" stroke="#64748b" fontSize={11} />
                  <YAxis stroke="#64748b" fontSize={11} allowDecimals={false} />
                  <Tooltip
                    contentStyle={{
                      backgroundColor: '#050b16',
                      borderColor: 'rgba(255,255,255,0.12)',
                      borderRadius: '12px',
                      fontSize: '12px',
                    }}
                  />
                  <Area type="monotone" dataKey="incidents" name="Incidents" stroke="#22d3ee" fill="url(#incGrad)" strokeWidth={2} />
                  <Area type="monotone" dataKey="people" name="People" stroke="#3b82f6" fill="url(#pplGrad)" strokeWidth={2} />
                </AreaChart>
              </ResponsiveContainer>
            ) : (
              <div className="h-full flex items-center justify-center text-xs text-slate-500">
                No trend telemetry recorded yet.
              </div>
            )}
          </div>
        </div>

        <div className="lg:col-span-5 glass-panel rounded-2xl p-5 flex flex-col">
          <div className="mb-4">
            <h2 className="font-display text-sm font-semibold text-white">Incident Analytics</h2>
            <p className="text-xs text-slate-400">Distribution by classification & severity</p>
          </div>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 flex-1 items-center">
            <div className="h-52">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={byCategory} layout="vertical" margin={{ left: 10, right: 10 }}>
                  <XAxis type="number" hide />
                  <YAxis type="category" dataKey="category" stroke="#94a3b8" fontSize={10} width={95} />
                  <Tooltip
                    contentStyle={{
                      backgroundColor: '#050b16',
                      borderColor: 'rgba(255,255,255,0.12)',
                      borderRadius: '12px',
                      fontSize: '12px',
                    }}
                  />
                  <Bar dataKey="count" fill="#3b82f6" radius={[0, 6, 6, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
            <div className="h-52 flex flex-col items-center justify-center">
              {bySeverity.length > 0 ? (
                <ResponsiveContainer width="100%" height="100%">
                  <PieChart>
                    <Pie
                      data={bySeverity}
                      dataKey="count"
                      nameKey="severity"
                      innerRadius={42}
                      outerRadius={68}
                      paddingAngle={3}
                    >
                      {bySeverity.map((entry) => (
                        <Cell key={entry.severity} fill={SEVERITY_COLORS[entry.severity] || '#64748b'} />
                      ))}
                    </Pie>
                    <Tooltip
                      contentStyle={{
                        backgroundColor: '#050b16',
                        borderColor: 'rgba(255,255,255,0.12)',
                        borderRadius: '12px',
                        fontSize: '12px',
                      }}
                    />
                  </PieChart>
                </ResponsiveContainer>
              ) : (
                <span className="text-xs text-slate-500">No severity data</span>
              )}
              <div className="flex flex-wrap justify-center gap-2 mt-1">
                {bySeverity.map((s) => (
                  <span key={s.severity} className="flex items-center gap-1 text-[10px] text-slate-300">
                    <span
                      className="h-2 w-2 rounded-full"
                      style={{ backgroundColor: SEVERITY_COLORS[s.severity] || '#64748b' }}
                    />
                    {s.severity} ({s.count})
                  </span>
                ))}
              </div>
            </div>
          </div>
        </div>
      </div>

      {/* Bottom Feed & Camera Activity */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
        <div className="lg:col-span-7 glass-panel rounded-2xl p-5">
          <div className="flex items-center justify-between mb-4">
            <div>
              <h2 className="font-display text-sm font-semibold text-white">Recent AI-Detected Events</h2>
              <p className="text-xs text-slate-400">Latest narrated surveillance logs</p>
            </div>
            <button onClick={() => navigate('/incidents')} className="text-xs font-medium text-cyan-400 hover:text-cyan-300">
              View All →
            </button>
          </div>
          <div className="space-y-3">
            {recentEvents.slice(0, 5).map((ev) => (
              <div
                key={ev.event_id}
                onClick={() => navigate('/incidents')}
                className="cursor-pointer rounded-xl border border-white/[0.07] bg-slate-950/60 p-3.5 hover:border-cyan-400/35 transition"
              >
                <div className="flex flex-wrap items-center justify-between gap-2 mb-1.5">
                  <div className="flex items-center gap-2">
                    <span className="rounded bg-white/[0.05] border border-white/10 px-2 py-0.5 font-mono text-[11px] font-semibold text-cyan-300">
                      {ev.camera_id}
                    </span>
                    <SeverityBadge severity={ev.severity} />
                    <span className="text-sm font-semibold text-white">{ev.title}</span>
                  </div>
                  <div className="flex items-center gap-2">
                    <StatusBadge status={ev.status} />
                    <span className="flex items-center gap-1 text-[11px] font-mono text-slate-400">
                      <Clock className="h-3 w-3" />
                      {ev.timestamp}
                    </span>
                  </div>
                </div>
                <p className="text-xs text-slate-400 line-clamp-2">{ev.description}</p>
              </div>
            ))}
          </div>
        </div>

        <div className="lg:col-span-5 glass-panel rounded-2xl p-5">
          <div className="flex items-center justify-between mb-4">
            <div>
              <h2 className="font-display text-sm font-semibold text-white">Camera Status Overview</h2>
              <p className="text-xs text-slate-400">Hardware nodes & indexed incident counts</p>
            </div>
            <button onClick={() => navigate('/cameras')} className="text-xs font-medium text-cyan-400 hover:text-cyan-300">
              Manage →
            </button>
          </div>
          <div className="space-y-2.5">
            {cameraActivity.map((cam) => (
              <div
                key={cam.camera_id}
                className="flex items-center justify-between rounded-xl border border-white/[0.07] bg-slate-950/60 px-3.5 py-2.5"
              >
                <div className="min-w-0">
                  <div className="flex items-center gap-2">
                    <span className="font-mono text-xs font-bold text-cyan-300">{cam.camera_id}</span>
                    <span className="truncate text-xs font-semibold text-slate-200">{cam.name}</span>
                  </div>
                  <p className="truncate text-[11px] text-slate-400">{cam.location}</p>
                </div>
                <div className="flex items-center gap-3 shrink-0">
                  <span className="text-xs text-slate-400 font-mono">{cam.events_count} evts</span>
                  <StatusBadge status={cam.status} />
                </div>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}

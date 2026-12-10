import React, { useState } from 'react';
import { NavLink, useLocation, useNavigate } from 'react-router-dom';
import {
  Activity,
  AlertTriangle,
  BarChart3,
  Bell,
  Camera,
  ChevronLeft,
  ChevronRight,
  Database,
  FolderOpen,
  History,
  Home,
  LayoutDashboard,
  LogIn,
  LogOut,
  Menu,
  Radio,
  Search,
  Settings,
  ShieldAlert,
  UploadCloud,
  User,
  Video,
  X,
} from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { EyeQLogo } from './CommonUI';

const NAV_ITEMS = [
  { to: '/dashboard', label: 'Dashboard', icon: LayoutDashboard },
  { to: '/upload', label: 'UPLOAD & ANALYZE', icon: UploadCloud, highlight: true },
  { to: '/my-uploads', label: 'My Uploads', icon: FolderOpen },
  { to: '/live', label: 'Live Monitoring', icon: Video },
  { to: '/incidents', label: 'AI Detection', icon: ShieldAlert },
  { to: '/search', label: 'Smart Search', icon: Search },
  { to: '/alerts', label: 'Alerts Center', icon: Bell },
  { to: '/cameras', label: 'Camera Management', icon: Camera },
  { to: '/history', label: 'Incident History', icon: History },
  { to: '/analytics', label: 'Analytics & Reports', icon: BarChart3 },
  { to: '/profile', label: 'User Profile', icon: User },
  { to: '/settings', label: 'Settings', icon: Settings },
];

export default function Layout({ children }) {
  const [mobileOpen, setMobileOpen] = useState(false);
  const [collapsed, setCollapsed] = useState(false);
  const { user, logout, systemStatus, wsConnected, liveNotifications } = useAuth();
  const location = useLocation();
  const navigate = useNavigate();

  const currentPage = NAV_ITEMS.find((n) => n.to === location.pathname)?.label || 'Command Center';
  const mongoConnected = systemStatus?.database?.mongodb?.connected;
  const activeEngine = systemStatus?.database?.active_engine || 'connecting';

  return (
    <div className="min-h-screen bg-[#030712] bg-cyber-grid text-slate-100 flex">
      {/* Mobile Overlay */}
      {mobileOpen && (
        <div
          className="fixed inset-0 z-40 bg-black/75 backdrop-blur-sm lg:hidden"
          onClick={() => setMobileOpen(false)}
        />
      )}

      {/* Collapsible Sidebar */}
      <aside
        className={`fixed inset-y-0 left-0 z-50 flex flex-col bg-[#050b16]/95 backdrop-blur-xl border-r border-white/[0.08] transition-all duration-300 lg:static lg:translate-x-0 ${
          mobileOpen ? 'translate-x-0' : '-translate-x-full'
        } ${collapsed ? 'lg:w-20 w-72' : 'w-72'}`}
      >
        {/* Sidebar Header */}
        <div className="flex items-center justify-between px-4 py-4 border-b border-white/[0.07]">
          <button onClick={() => navigate('/')} className="text-left min-w-0">
            {collapsed ? (
              <div className="mx-auto flex h-10 w-10 items-center justify-center rounded-xl bg-gradient-to-br from-cyan-500/20 to-blue-600/20 border border-cyan-400/40 text-cyan-300 font-bold text-xs">
                EQ
              </div>
            ) : (
              <EyeQLogo size="sm" showTagline />
            )}
          </button>

          <button
            onClick={() => setCollapsed(!collapsed)}
            title={collapsed ? 'Expand sidebar' : 'Collapse sidebar'}
            className="hidden lg:flex h-7 w-7 items-center justify-center rounded-lg border border-white/10 bg-slate-900/80 text-slate-400 hover:text-cyan-300 hover:border-cyan-500/40 transition"
          >
            {collapsed ? <ChevronRight className="h-4 w-4" /> : <ChevronLeft className="h-4 w-4" />}
          </button>

          <button
            onClick={() => setMobileOpen(false)}
            className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-800 lg:hidden"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        {/* Navigation Links */}
        <nav className="flex-1 overflow-y-auto px-3 py-4 space-y-1">
          {!collapsed && (
            <div className="px-3 pb-1.5 text-[10px] font-semibold uppercase tracking-[0.16em] text-slate-500">
              Command Operations
            </div>
          )}
          {NAV_ITEMS.slice(0, 10).map((item) => {
            const Icon = item.icon;
            return (
              <NavLink
                key={item.to}
                to={item.to}
                title={collapsed ? item.label : undefined}
                onClick={() => setMobileOpen(false)}
                className={({ isActive }) =>
                  `group flex items-center ${
                    collapsed ? 'justify-center px-2' : 'justify-between px-3.5'
                  } rounded-xl py-2.5 text-sm font-medium transition-all duration-200 ${
                    isActive
                      ? 'bg-gradient-to-r from-cyan-500/20 via-blue-600/20 to-transparent text-cyan-300 border border-cyan-400/40 shadow-[0_0_20px_rgba(34,211,238,0.12)]'
                      : item.highlight
                      ? 'bg-cyan-500/10 text-cyan-200 border border-cyan-500/30 hover:bg-cyan-500/15 hover:border-cyan-400/50'
                      : 'text-slate-400 hover:bg-white/[0.04] hover:text-slate-100 border border-transparent'
                  }`
                }
              >
                <div className="flex items-center gap-3 min-w-0">
                  <Icon className="h-4 w-4 shrink-0" />
                  {!collapsed && <span className="truncate">{item.label}</span>}
                </div>
                {!collapsed && item.to === '/alerts' && liveNotifications.length > 0 && (
                  <span className="rounded-full bg-rose-500/20 border border-rose-500/40 px-2 py-0.5 text-[10px] font-bold text-rose-300">
                    {liveNotifications.length}
                  </span>
                )}
                {!collapsed && item.highlight && (
                  <span className="rounded-full bg-cyan-500/20 border border-cyan-400/40 px-1.5 py-0.5 text-[9px] font-bold uppercase tracking-wider text-cyan-300">
                    AI
                  </span>
                )}
              </NavLink>
            );
          })}

          {!collapsed && (
            <div className="px-3 pt-4 pb-1.5 text-[10px] font-semibold uppercase tracking-[0.16em] text-slate-500">
              Account & Platform
            </div>
          )}
          {NAV_ITEMS.slice(10).map((item) => {
            const Icon = item.icon;
            return (
              <NavLink
                key={item.to}
                to={item.to}
                title={collapsed ? item.label : undefined}
                onClick={() => setMobileOpen(false)}
                className={({ isActive }) =>
                  `flex items-center ${
                    collapsed ? 'justify-center px-2' : 'gap-3 px-3.5'
                  } rounded-xl py-2.5 text-sm font-medium transition-all duration-200 ${
                    isActive
                      ? 'bg-gradient-to-r from-cyan-500/15 via-blue-600/15 to-transparent text-cyan-300 border border-cyan-400/30'
                      : 'text-slate-400 hover:bg-white/[0.04] hover:text-slate-100 border border-transparent'
                  }`
                }
              >
                <Icon className="h-4 w-4 shrink-0" />
                {!collapsed && <span className="truncate">{item.label}</span>}
              </NavLink>
            );
          })}
        </nav>

        {/* System Status & Operator Card */}
        <div className="p-3 border-t border-white/[0.07] space-y-2.5">
          {!collapsed && (
            <div className="rounded-xl bg-slate-950/80 border border-white/[0.07] p-3 text-[11px] space-y-2">
              <div className="flex items-center justify-between">
                <span className="flex items-center gap-1.5 text-slate-400">
                  <Radio className={`h-3.5 w-3.5 ${wsConnected ? 'text-emerald-400' : 'text-amber-400'}`} />
                  WebSocket
                </span>
                <span className={wsConnected ? 'text-emerald-400 font-semibold' : 'text-amber-300 font-semibold'}>
                  {wsConnected ? 'LIVE' : 'STANDBY'}
                </span>
              </div>
              <div className="flex items-center justify-between">
                <span className="flex items-center gap-1.5 text-slate-400">
                  <Database className="h-3.5 w-3.5 text-cyan-400" />
                  Storage
                </span>
                <span className={mongoConnected ? 'text-emerald-400 font-semibold' : 'text-amber-300 font-semibold'}>
                  {mongoConnected
                    ? systemStatus?.database?.mongodb?.is_atlas
                      ? 'MongoDB Atlas'
                      : 'MongoDB Live'
                    : activeEngine === 'sqlite_fallback'
                    ? 'SQLite Local'
                    : 'Offline'}
                </span>
              </div>
            </div>
          )}

          {user ? (
            <div className={`flex items-center ${collapsed ? 'justify-center' : 'justify-between'} rounded-xl bg-white/[0.03] border border-white/[0.07] px-2.5 py-2`}>
              <button
                onClick={() => navigate('/profile')}
                className="flex items-center gap-2.5 min-w-0 text-left"
              >
                <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-gradient-to-br from-cyan-500/25 to-blue-600/25 border border-cyan-400/40 text-xs font-bold text-cyan-200">
                  {user.avatar_initials || 'OP'}
                </div>
                {!collapsed && (
                  <div className="min-w-0">
                    <p className="truncate text-xs font-semibold text-white">{user.full_name}</p>
                    <p className="truncate text-[10px] font-mono text-slate-400">{user.user_id}</p>
                  </div>
                )}
              </button>
              {!collapsed && (
                <button
                  onClick={logout}
                  title="Sign out"
                  className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-800 hover:text-rose-300 transition"
                >
                  <LogOut className="h-4 w-4" />
                </button>
              )}
            </div>
          ) : (
            <button
              onClick={() => navigate('/login')}
              className="w-full flex items-center justify-center gap-2 rounded-xl bg-gradient-to-r from-cyan-500/20 to-blue-600/20 border border-cyan-400/35 px-3 py-2 text-xs font-semibold text-cyan-200 hover:border-cyan-400/60 transition"
            >
              <LogIn className="h-3.5 w-3.5 shrink-0" />
              {!collapsed && <span>Operator Sign In</span>}
            </button>
          )}
        </div>
      </aside>

      {/* Main Content Shell */}
      <div className="flex-1 flex flex-col min-w-0">
        <header className="sticky top-0 z-30 flex items-center justify-between gap-4 border-b border-white/[0.07] bg-[#030712]/80 backdrop-blur-xl px-5 py-3.5">
          <div className="flex items-center gap-3 min-w-0">
            <button
              onClick={() => setMobileOpen(true)}
              className="rounded-lg p-2 text-slate-400 hover:bg-white/[0.06] lg:hidden"
            >
              <Menu className="h-5 w-5" />
            </button>
            <div className="min-w-0">
              <div className="flex items-center gap-2">
                <h1 className="font-display text-base sm:text-lg font-semibold text-white tracking-tight truncate">
                  {currentPage}
                </h1>
              </div>
              <p className="hidden sm:block text-[11px] text-slate-400">
                EYE Q AI · Intelligent Vision. Safer Tomorrow.
              </p>
            </div>
          </div>

          <div className="flex items-center gap-2.5 shrink-0">
            {!mongoConnected && (
              <button
                onClick={() => navigate('/settings')}
                className="hidden xl:inline-flex items-center gap-1.5 rounded-lg border border-amber-500/35 bg-amber-500/10 px-2.5 py-1.5 text-[11px] font-medium text-amber-300 hover:bg-amber-500/20 transition"
              >
                <AlertTriangle className="h-3.5 w-3.5" />
                Connect MongoDB Atlas
              </button>
            )}

            <div className="hidden sm:flex items-center gap-2 rounded-lg border border-white/[0.08] bg-white/[0.03] px-3 py-1.5 text-xs">
              <Activity className="h-3.5 w-3.5 text-cyan-400" />
              <span className="text-slate-300">
                Engine:{' '}
                <strong className="text-cyan-300">
                  {systemStatus?.yolo_active ? 'YOLOv8 Neural' : 'OpenCV Vision'}
                </strong>
              </span>
            </div>

            <button
              onClick={() => navigate('/')}
              title="Back to Landing Page"
              className="inline-flex items-center gap-1.5 rounded-lg border border-white/[0.08] bg-white/[0.03] px-2.5 py-1.5 text-xs text-slate-300 hover:border-cyan-500/40 hover:text-cyan-200 transition"
            >
              <Home className="h-3.5 w-3.5" />
            </button>

            <button
              onClick={() => navigate('/search')}
              className="inline-flex items-center gap-1.5 rounded-lg bg-gradient-to-r from-cyan-500 to-blue-600 px-3 py-1.5 text-xs font-semibold text-slate-950 hover:from-cyan-400 hover:to-blue-500 transition shadow-lg shadow-cyan-500/20"
            >
              <Search className="h-3.5 w-3.5" />
              <span className="hidden sm:inline">Smart Search</span>
            </button>
          </div>
        </header>

        <main
          key={location.pathname}
          className="animate-fade-in-up flex-1 p-4 sm:p-6 lg:p-7 max-w-[1600px] w-full mx-auto"
        >
          {children}
        </main>
      </div>
    </div>
  );
}

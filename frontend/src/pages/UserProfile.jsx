import React, { useEffect, useState, useCallback } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  Activity,
  BadgeCheck,
  CheckCircle2,
  Copy,
  History,
  KeyRound,
  Loader2,
  LogIn,
  Search,
  Shield,
  User,
} from 'lucide-react';
import { api } from '../services/api';
import { useAuth } from '../context/AuthContext';
import { ErrorBanner, useToast } from '../components/CommonUI';

export default function UserProfile() {
  const { user, updateUser } = useAuth();
  const { notify } = useToast();
  const navigate = useNavigate();

  const [fullName, setFullName] = useState('');
  const [department, setDepartment] = useState('');
  const [phone, setPhone] = useState('');
  const [badgeId, setBadgeId] = useState('');
  const [soundAlerts, setSoundAlerts] = useState(true);
  const [defaultGrid, setDefaultGrid] = useState('2x2');
  const [saving, setSaving] = useState(false);
  const [message, setMessage] = useState('');
  const [error, setError] = useState('');

  const [currPw, setCurrPw] = useState('');
  const [newPw, setNewPw] = useState('');
  const [pwMsg, setPwMsg] = useState('');

  // Personal Activity History (real backend searches, uploads & audit logs)
  const [recentSearches, setRecentSearches] = useState([]);
  const [recentUploads, setRecentUploads] = useState([]);
  const [activityLogs, setActivityLogs] = useState([]);

  const loadPersonalHistory = useCallback(async () => {
    if (!user) return;
    try {
      const [shRes, upRes, logRes] = await Promise.all([
        api.getSearchHistory(15),
        api.getUploads({ limit: 8 }).catch(() => ({ uploads: [] })),
        api.getSystemLogs('ALL', 40),
      ]);
      const mySearches = (shRes.history || []).filter(
        (s) => !s.user_id || s.user_id === user.user_id || s.user_id === user.email || s.user_id === 'operator'
      );
      const myLogs = (logRes.logs || []).filter(
        (l) => l.actor === user.email || l.actor === user.full_name || l.actor === user.user_id
      );
      setRecentSearches(mySearches.slice(0, 6));
      setRecentUploads((upRes.uploads || []).slice(0, 6));
      setActivityLogs(myLogs.slice(0, 8));
    } catch {
      // non-fatal
    }
  }, [user]);

  useEffect(() => {
    if (user) {
      setFullName(user.full_name || '');
      setDepartment(user.department || '');
      setPhone(user.phone || '');
      setBadgeId(user.badge_id || '');
      setSoundAlerts(user.preferences?.sound_alerts ?? true);
      setDefaultGrid(user.preferences?.default_grid || '2x2');
      loadPersonalHistory();
    }
  }, [user, loadPersonalHistory]);

  if (!user) {
    return (
      <div className="glass-panel rounded-3xl p-10 text-center max-w-lg mx-auto my-8 space-y-4">
        <div className="mx-auto flex h-14 w-14 items-center justify-center rounded-2xl bg-cyan-500/15 border border-cyan-400/30 text-cyan-300">
          <User className="h-7 w-7" />
        </div>
        <h2 className="font-display text-lg font-semibold text-white">Operator Authentication Required</h2>
        <p className="text-xs text-slate-400 leading-relaxed">
          Sign in to inspect your unique EYE Q AI User ID, update officer credentials, and view personal activity history.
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
            Register
          </button>
        </div>
      </div>
    );
  }

  const handleCopyUserId = () => {
    navigator.clipboard.writeText(user.user_id || '');
    notify(`Copied User ID ${user.user_id}`, 'info');
  };

  const handleSaveProfile = async (e) => {
    e.preventDefault();
    setSaving(true);
    setError('');
    setMessage('');
    try {
      const res = await api.updateProfile({
        full_name: fullName,
        department,
        phone,
        badge_id: badgeId,
        preferences: { sound_alerts: soundAlerts, default_grid: defaultGrid, notifications: true },
      });
      updateUser(res.user);
      setMessage('Profile & preferences saved.');
      notify('Operator profile updated', 'success');
      loadPersonalHistory();
    } catch (err) {
      setError(err.message);
    } finally {
      setSaving(false);
    }
  };

  const handlePasswordChange = async (e) => {
    e.preventDefault();
    setError('');
    setPwMsg('');
    try {
      await api.changePassword({ current_password: currPw, new_password: newPw });
      setPwMsg('Password updated securely.');
      notify('Password updated', 'success');
      setCurrPw('');
      setNewPw('');
      loadPersonalHistory();
    } catch (err) {
      setError(err.message);
    }
  };

  return (
    <div className="max-w-5xl mx-auto space-y-6">
      <ErrorBanner error={error} />

      {/* Officer Identity Banner */}
      <div className="glass-panel rounded-3xl p-6 flex flex-wrap items-center justify-between gap-4">
        <div className="flex items-center gap-4">
          <div className="flex h-16 w-16 items-center justify-center rounded-2xl bg-gradient-to-br from-cyan-500/25 to-blue-600/25 border border-cyan-400/40 font-display text-xl font-bold text-cyan-200 shadow-lg shadow-cyan-500/15">
            {user.avatar_initials || 'OP'}
          </div>
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <h2 className="font-display text-lg font-bold text-white">{user.full_name}</h2>
              <span className="inline-flex items-center gap-1 rounded-full bg-cyan-500/15 border border-cyan-500/35 px-2.5 py-0.5 text-[11px] font-semibold text-cyan-300">
                <BadgeCheck className="h-3.5 w-3.5" /> {user.role}
              </span>
            </div>
            <p className="text-xs text-slate-400 mt-0.5">{user.email} · {user.badge_id}</p>
            <p className="text-[11px] text-slate-500 mt-0.5">Last login: {user.last_login}</p>
          </div>
        </div>

        {/* Unique User ID Pill */}
        <div className="flex items-center gap-3 rounded-2xl border border-cyan-500/30 bg-cyan-950/20 px-4 py-2.5">
          <div>
            <span className="block text-[10px] uppercase tracking-widest text-cyan-400 font-semibold">
              Unique User ID
            </span>
            <span className="font-mono text-sm font-bold text-white">{user.user_id}</span>
          </div>
          <button
            onClick={handleCopyUserId}
            title="Copy User ID"
            className="rounded-lg border border-white/10 bg-white/[0.05] p-2 text-cyan-300 hover:bg-white/[0.1] transition"
          >
            <Copy className="h-4 w-4" />
          </button>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Profile Details */}
        <form onSubmit={handleSaveProfile} className="glass-panel rounded-2xl p-5 space-y-4">
          <div className="flex items-center gap-2">
            <Shield className="h-4 w-4 text-cyan-400" />
            <h3 className="font-display text-sm font-semibold text-white">Operator Details & Preferences</h3>
          </div>

          <div>
            <label className="block text-xs text-slate-400 mb-1">Full Name</label>
            <input
              value={fullName}
              onChange={(e) => setFullName(e.target.value)}
              className="w-full rounded-xl bg-slate-950 border border-white/10 px-3.5 py-2 text-xs text-white focus:border-cyan-400 focus:outline-none"
            />
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-xs text-slate-400 mb-1">Badge ID</label>
              <input
                value={badgeId}
                onChange={(e) => setBadgeId(e.target.value)}
                className="w-full rounded-xl bg-slate-950 border border-white/10 px-3.5 py-2 text-xs text-white font-mono focus:border-cyan-400 focus:outline-none"
              />
            </div>
            <div>
              <label className="block text-xs text-slate-400 mb-1">Phone</label>
              <input
                value={phone}
                onChange={(e) => setPhone(e.target.value)}
                className="w-full rounded-xl bg-slate-950 border border-white/10 px-3.5 py-2 text-xs text-white focus:border-cyan-400 focus:outline-none"
              />
            </div>
          </div>
          <div>
            <label className="block text-xs text-slate-400 mb-1">Department / Unit</label>
            <input
              value={department}
              onChange={(e) => setDepartment(e.target.value)}
              className="w-full rounded-xl bg-slate-950 border border-white/10 px-3.5 py-2 text-xs text-white focus:border-cyan-400 focus:outline-none"
            />
          </div>

          <div className="flex items-center justify-between pt-2">
            <label className="flex items-center gap-2 text-xs text-slate-300 cursor-pointer">
              <input
                type="checkbox"
                checked={soundAlerts}
                onChange={(e) => setSoundAlerts(e.target.checked)}
                className="rounded border-slate-600"
              />
              Enable critical alert notifications
            </label>
            <select
              value={defaultGrid}
              onChange={(e) => setDefaultGrid(e.target.value)}
              className="rounded-lg bg-slate-950 border border-white/10 px-2.5 py-1 text-xs text-white"
            >
              <option value="1x1">1×1 Grid</option>
              <option value="2x2">2×2 Grid</option>
              <option value="3x2">3×2 Grid</option>
            </select>
          </div>

          {message && (
            <p className="flex items-center gap-1.5 text-xs text-emerald-300">
              <CheckCircle2 className="h-4 w-4" /> {message}
            </p>
          )}

          <button
            type="submit"
            disabled={saving}
            className="inline-flex items-center gap-2 rounded-xl bg-gradient-to-r from-cyan-400 to-blue-500 px-4 py-2 text-xs font-semibold text-slate-950"
          >
            {saving && <Loader2 className="h-3.5 w-3.5 animate-spin" />}
            Save Profile Changes
          </button>
        </form>

        {/* Security Credentials */}
        <form onSubmit={handlePasswordChange} className="glass-panel rounded-2xl p-5 space-y-4 h-fit">
          <div className="flex items-center gap-2">
            <KeyRound className="h-4 w-4 text-cyan-400" />
            <h3 className="font-display text-sm font-semibold text-white">Security Credentials</h3>
          </div>

          <div>
            <label className="block text-xs text-slate-400 mb-1">Current Password</label>
            <input
              type="password"
              required
              value={currPw}
              onChange={(e) => setCurrPw(e.target.value)}
              className="w-full rounded-xl bg-slate-950 border border-white/10 px-3.5 py-2 text-xs text-white focus:border-cyan-400 focus:outline-none"
            />
          </div>
          <div>
            <label className="block text-xs text-slate-400 mb-1">New Password (min 6 chars)</label>
            <input
              type="password"
              required
              value={newPw}
              onChange={(e) => setNewPw(e.target.value)}
              className="w-full rounded-xl bg-slate-950 border border-white/10 px-3.5 py-2 text-xs text-white focus:border-cyan-400 focus:outline-none"
            />
          </div>

          {pwMsg && (
            <p className="flex items-center gap-1.5 text-xs text-emerald-300">
              <CheckCircle2 className="h-4 w-4" /> {pwMsg}
            </p>
          )}

          <button
            type="submit"
            className="rounded-xl border border-white/10 bg-white/[0.04] px-4 py-2 text-xs font-semibold text-slate-200 hover:border-cyan-400/40"
          >
            Update Password
          </button>
        </form>
      </div>

      {/* Personal Activity History */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="glass-panel rounded-2xl p-5 space-y-3">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2">
              <Activity className="h-4 w-4 text-emerald-400" />
              <h3 className="font-display text-sm font-semibold text-white">Recent Uploaded Media</h3>
            </div>
            <button
              onClick={() => navigate('/my-uploads')}
              className="text-[11px] text-cyan-300 hover:underline"
            >
              View All
            </button>
          </div>
          {recentUploads.length === 0 ? (
            <p className="text-xs text-slate-500 py-4">No images or videos uploaded yet.</p>
          ) : (
            <div className="space-y-2">
              {recentUploads.map((u) => (
                <div
                  key={u.upload_id}
                  onClick={() => navigate('/my-uploads')}
                  className="cursor-pointer rounded-xl border border-white/[0.06] bg-slate-950/60 px-3.5 py-2.5 hover:border-cyan-400/35 transition"
                >
                  <div className="flex items-center justify-between gap-2">
                    <p className="text-xs font-medium text-slate-200 truncate">{u.filename}</p>
                    <span className="rounded px-1.5 py-0.5 text-[10px] font-mono bg-cyan-500/10 text-cyan-300 uppercase">
                      {u.file_type}
                    </span>
                  </div>
                  <p className="text-[11px] text-slate-500 mt-1 font-mono">
                    {u.status} · {u.created_at}
                  </p>
                </div>
              ))}
            </div>
          )}
        </div>

        <div className="glass-panel rounded-2xl p-5 space-y-3">
          <div className="flex items-center gap-2">
            <Search className="h-4 w-4 text-cyan-400" />
            <h3 className="font-display text-sm font-semibold text-white">Recent Smart Searches</h3>
          </div>
          {recentSearches.length === 0 ? (
            <p className="text-xs text-slate-500 py-4">No smart search queries logged yet.</p>
          ) : (
            <div className="space-y-2">
              {recentSearches.map((s) => (
                <div
                  key={s.query_id}
                  onClick={() => navigate('/search')}
                  className="cursor-pointer rounded-xl border border-white/[0.06] bg-slate-950/60 px-3.5 py-2.5 hover:border-cyan-400/35 transition"
                >
                  <p className="text-xs font-medium text-slate-200 truncate">“{s.query_text}”</p>
                  <p className="text-[11px] text-slate-500 mt-1 font-mono">
                    {s.results_count} matches · {s.executed_at}
                  </p>
                </div>
              ))}
            </div>
          )}
        </div>

        <div className="glass-panel rounded-2xl p-5 space-y-3">
          <div className="flex items-center gap-2">
            <History className="h-4 w-4 text-blue-400" />
            <h3 className="font-display text-sm font-semibold text-white">Personal Audit Trail</h3>
          </div>
          {activityLogs.length === 0 ? (
            <p className="text-xs text-slate-500 py-4">No personal actions logged in this session.</p>
          ) : (
            <div className="space-y-2">
              {activityLogs.map((l) => (
                <div
                  key={l.log_id}
                  className="flex items-center justify-between gap-3 rounded-xl border border-white/[0.06] bg-slate-950/60 px-3.5 py-2.5 text-xs"
                >
                  <div className="min-w-0">
                    <span className="font-mono text-[10px] text-cyan-300 mr-2">[{l.module}]</span>
                    <span className="text-slate-200">{l.action}</span>
                  </div>
                  <span className="font-mono text-[10px] text-slate-500 shrink-0">{l.timestamp}</span>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}

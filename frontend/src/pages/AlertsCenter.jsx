import React, { useEffect, useState, useCallback } from 'react';
import {
  Bell,
  Check,
  CheckCheck,
  Clock,
  Plus,
  Search,
  Settings2,
  ShieldAlert,
  Trash2,
} from 'lucide-react';
import { api } from '../services/api';
import { useAuth } from '../context/AuthContext';
import { EmptyState, ErrorBanner, LoadingState, SeverityBadge, StatusBadge, useToast } from '../components/CommonUI';

export default function AlertsCenter() {
  const [alerts, setAlerts] = useState([]);
  const [rules, setRules] = useState([]);
  const [cameras, setCameras] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [tab, setTab] = useState('alerts'); // alerts | rules

  // Alert Filters
  const [severityFilter, setSeverityFilter] = useState('ALL');
  const [statusFilter, setStatusFilter] = useState('ALL');
  const [searchQuery, setSearchQuery] = useState('');

  // New Rule Form
  const [showRuleForm, setShowRuleForm] = useState(false);
  const [newRule, setNewRule] = useState({
    rule_name: '',
    camera_id: 'ALL',
    event_type: 'INTRUSION',
    threshold_seconds: 10,
    severity: 'HIGH',
    notify_channel: 'DASHBOARD,AUDIO',
  });

  const { user, liveNotifications } = useAuth();
  const { notify } = useToast();

  const loadAll = useCallback(async () => {
    setError('');
    try {
      const [alRes, rlRes, camRes] = await Promise.all([
        api.getAlerts({
          severity: severityFilter,
          status: statusFilter,
          search: searchQuery || undefined,
        }),
        api.getRules(),
        api.getCameras(),
      ]);
      setAlerts(alRes.alerts || []);
      setRules(rlRes.rules || []);
      setCameras(camRes.cameras || []);
    } catch (err) {
      setError(err.message || 'Failed to load alerts & rules.');
    } finally {
      setLoading(false);
    }
  }, [severityFilter, statusFilter, searchQuery]);

  useEffect(() => {
    loadAll();
  }, [loadAll, liveNotifications.length]);

  const handleAlertStatus = async (alertId, newStatus) => {
    try {
      await api.updateAlertStatus(alertId, newStatus, user?.full_name || 'Security Operator');
      setAlerts((prev) =>
        prev.map((a) => (a.alert_id === alertId ? { ...a, status: newStatus } : a))
      );
      notify(`Alert marked ${newStatus}`, 'success');
    } catch (err) {
      setError(err.message);
    }
  };

  const handleToggleRule = async (rule) => {
    try {
      await api.updateRule(rule.id, {
        is_enabled: !rule.is_enabled,
        threshold_seconds: rule.threshold_seconds,
      });
      setRules((prev) =>
        prev.map((r) => (r.id === rule.id ? { ...r, is_enabled: !r.is_enabled } : r))
      );
    } catch (err) {
      setError(err.message);
    }
  };

  const handleCreateRule = async (e) => {
    e.preventDefault();
    if (!newRule.rule_name.trim()) return;
    try {
      await api.createRule(newRule);
      setShowRuleForm(false);
      setNewRule({
        rule_name: '',
        camera_id: 'ALL',
        event_type: 'INTRUSION',
        threshold_seconds: 10,
        severity: 'HIGH',
        notify_channel: 'DASHBOARD,AUDIO',
      });
      await loadAll();
    } catch (err) {
      setError(err.message);
    }
  };

  const handleDeleteRule = async (ruleId) => {
    try {
      await api.deleteRule(ruleId);
      setRules((prev) => prev.filter((r) => r.id !== ruleId));
    } catch (err) {
      setError(err.message);
    }
  };

  const counts = {
    new: alerts.filter((a) => a.status === 'NEW').length,
    acknowledged: alerts.filter((a) => a.status === 'ACKNOWLEDGED').length,
    resolved: alerts.filter((a) => a.status === 'RESOLVED').length,
    critical: alerts.filter((a) => a.severity === 'CRITICAL').length,
  };

  return (
    <div className="space-y-6">
      <ErrorBanner error={error} onRetry={loadAll} />

      {/* Top Priority Summary & Tabs */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        <div className="glass-card rounded-2xl p-4">
          <span className="text-xs text-slate-400">New Unacknowledged</span>
          <p className="text-2xl font-bold text-cyan-300 mt-1">{counts.new}</p>
        </div>
        <div className="glass-card rounded-2xl p-4">
          <span className="text-xs text-slate-400">Acknowledged / Active</span>
          <p className="text-2xl font-bold text-indigo-300 mt-1">{counts.acknowledged}</p>
        </div>
        <div className="glass-card rounded-2xl p-4">
          <span className="text-xs text-slate-400">Critical Priority</span>
          <p className="text-2xl font-bold text-rose-400 mt-1">{counts.critical}</p>
        </div>
        <div className="glass-card rounded-2xl p-4">
          <span className="text-xs text-slate-400">Resolved Alerts</span>
          <p className="text-2xl font-bold text-emerald-400 mt-1">{counts.resolved}</p>
        </div>
      </div>

      {/* Sub-navigation + Filters */}
      <div className="glass-panel rounded-2xl p-4 flex flex-wrap items-center justify-between gap-4">
        <div className="inline-flex rounded-xl bg-slate-900 border border-slate-800 p-1">
          <button
            onClick={() => setTab('alerts')}
            className={`inline-flex items-center gap-2 rounded-lg px-4 py-2 text-xs font-semibold transition ${
              tab === 'alerts'
                ? 'bg-cyan-500/20 text-cyan-300 border border-cyan-500/30'
                : 'text-slate-400 hover:text-white'
            }`}
          >
            <Bell className="h-3.5 w-3.5" /> Security Alerts ({alerts.length})
          </button>
          <button
            onClick={() => setTab('rules')}
            className={`inline-flex items-center gap-2 rounded-lg px-4 py-2 text-xs font-semibold transition ${
              tab === 'rules'
                ? 'bg-cyan-500/20 text-cyan-300 border border-cyan-500/30'
                : 'text-slate-400 hover:text-white'
            }`}
          >
            <Settings2 className="h-3.5 w-3.5" /> Alert Rules ({rules.length})
          </button>
        </div>

        {tab === 'alerts' ? (
          <div className="flex flex-wrap items-center gap-2.5 flex-1 justify-end">
            <div className="relative min-w-[200px]">
              <Search className="absolute left-3 top-2.5 h-3.5 w-3.5 text-slate-400" />
              <input
                type="text"
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                placeholder="Search alerts..."
                className="w-full rounded-xl bg-slate-900 border border-slate-700 pl-8 pr-3 py-2 text-xs text-white focus:border-cyan-500 focus:outline-none"
              />
            </div>
            <select
              value={severityFilter}
              onChange={(e) => setSeverityFilter(e.target.value)}
              className="rounded-xl bg-slate-900 border border-slate-700 px-3 py-2 text-xs text-white focus:border-cyan-500 focus:outline-none"
            >
              <option value="ALL">All Priorities</option>
              <option value="CRITICAL">CRITICAL</option>
              <option value="HIGH">HIGH</option>
              <option value="MEDIUM">MEDIUM</option>
              <option value="LOW">LOW</option>
            </select>
            <select
              value={statusFilter}
              onChange={(e) => setStatusFilter(e.target.value)}
              className="rounded-xl bg-slate-900 border border-slate-700 px-3 py-2 text-xs text-white focus:border-cyan-500 focus:outline-none"
            >
              <option value="ALL">All Statuses</option>
              <option value="NEW">NEW</option>
              <option value="ACKNOWLEDGED">ACKNOWLEDGED</option>
              <option value="RESOLVED">RESOLVED</option>
            </select>
          </div>
        ) : (
          <button
            onClick={() => setShowRuleForm(!showRuleForm)}
            className="inline-flex items-center gap-1.5 rounded-xl bg-gradient-to-r from-blue-600 to-cyan-600 px-4 py-2 text-xs font-semibold text-white hover:from-blue-500 hover:to-cyan-500"
          >
            <Plus className="h-3.5 w-3.5" /> New Alert Policy
          </button>
        )}
      </div>

      {loading ? (
        <LoadingState label="Loading alert management queue..." />
      ) : tab === 'alerts' ? (
        alerts.length === 0 ? (
          <EmptyState
            icon={Bell}
            title="No Security Alerts Found"
            description="No alerts match the selected priority or status filters."
          />
        ) : (
          <div className="space-y-3">
            {alerts.map((al) => {
              const borderClass =
                al.severity === 'CRITICAL'
                  ? 'border-l-4 border-l-rose-500'
                  : al.severity === 'HIGH'
                  ? 'border-l-4 border-l-amber-500'
                  : al.severity === 'MEDIUM'
                  ? 'border-l-4 border-l-sky-500'
                  : 'border-l-4 border-l-emerald-500';
              return (
                <div
                  key={al.alert_id}
                  className={`glass-card rounded-2xl p-4 ${borderClass} flex flex-col md:flex-row md:items-center justify-between gap-4`}
                >
                  <div className="space-y-1.5 flex-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="font-mono text-xs font-bold text-cyan-300 bg-cyan-500/10 border border-cyan-500/30 px-2 py-0.5 rounded">
                        {al.camera_id}
                      </span>
                      <SeverityBadge severity={al.severity} />
                      <StatusBadge status={al.status} />
                      <span className="flex items-center gap-1 text-[11px] font-mono text-slate-400">
                        <Clock className="h-3 w-3" /> {al.timestamp}
                      </span>
                    </div>
                    <h3 className="text-sm font-semibold text-white">{al.title}</h3>
                    <p className="text-xs text-slate-300 leading-relaxed">{al.description}</p>
                    <p className="text-[11px] text-slate-500">
                      Policy: {al.rule_name || 'Automated Rule'}
                      {al.acknowledged_by ? ` · Ack by ${al.acknowledged_by}` : ''}
                      {al.resolved_by ? ` · Resolved by ${al.resolved_by}` : ''}
                    </p>
                  </div>

                  <div className="flex items-center gap-2 shrink-0">
                    {al.status === 'NEW' && (
                      <button
                        onClick={() => handleAlertStatus(al.alert_id, 'ACKNOWLEDGED')}
                        className="inline-flex items-center gap-1.5 rounded-xl border border-indigo-500/40 bg-indigo-500/15 px-3 py-2 text-xs font-semibold text-indigo-300 hover:bg-indigo-500/25 transition"
                      >
                        <Check className="h-3.5 w-3.5" /> Acknowledge
                      </button>
                    )}
                    {al.status !== 'RESOLVED' && (
                      <button
                        onClick={() => handleAlertStatus(al.alert_id, 'RESOLVED')}
                        className="inline-flex items-center gap-1.5 rounded-xl border border-emerald-500/40 bg-emerald-500/15 px-3 py-2 text-xs font-semibold text-emerald-300 hover:bg-emerald-500/25 transition"
                      >
                        <CheckCheck className="h-3.5 w-3.5" /> Mark Resolved
                      </button>
                    )}
                  </div>
                </div>
              );
            })}
          </div>
        )
      ) : (
        <div className="space-y-4">
          {showRuleForm && (
            <form onSubmit={handleCreateRule} className="glass-panel rounded-2xl p-5 grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-3 items-end">
              <div className="lg:col-span-2">
                <label className="block text-xs text-slate-400 mb-1">Rule Name</label>
                <input
                  type="text"
                  required
                  value={newRule.rule_name}
                  onChange={(e) => setNewRule({ ...newRule, rule_name: e.target.value })}
                  placeholder="After-Hours Server Door Breach"
                  className="w-full rounded-xl bg-slate-900 border border-slate-700 px-3 py-2 text-xs text-white"
                />
              </div>
              <div>
                <label className="block text-xs text-slate-400 mb-1">Camera</label>
                <select
                  value={newRule.camera_id}
                  onChange={(e) => setNewRule({ ...newRule, camera_id: e.target.value })}
                  className="w-full rounded-xl bg-slate-900 border border-slate-700 px-3 py-2 text-xs text-white"
                >
                  <option value="ALL">ALL CAMERAS</option>
                  {cameras.map((c) => (
                    <option key={c.camera_id} value={c.camera_id}>
                      {c.camera_id}
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <label className="block text-xs text-slate-400 mb-1">Incident Type</label>
                <select
                  value={newRule.event_type}
                  onChange={(e) => setNewRule({ ...newRule, event_type: e.target.value })}
                  className="w-full rounded-xl bg-slate-900 border border-slate-700 px-3 py-2 text-xs text-white"
                >
                  <option value="INTRUSION">INTRUSION</option>
                  <option value="LOITERING">LOITERING</option>
                  <option value="UNATTENDED_OBJECT">UNATTENDED_OBJECT</option>
                  <option value="CROWD_SURGE">CROWD_SURGE</option>
                </select>
              </div>
              <div className="flex gap-2">
                <select
                  value={newRule.severity}
                  onChange={(e) => setNewRule({ ...newRule, severity: e.target.value })}
                  className="flex-1 rounded-xl bg-slate-900 border border-slate-700 px-2.5 py-2 text-xs text-white"
                >
                  <option value="CRITICAL">CRITICAL</option>
                  <option value="HIGH">HIGH</option>
                  <option value="MEDIUM">MEDIUM</option>
                </select>
                <button
                  type="submit"
                  className="rounded-xl bg-cyan-600 px-4 py-2 text-xs font-semibold text-white hover:bg-cyan-500"
                >
                  Save
                </button>
              </div>
            </form>
          )}

          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {rules.map((r) => (
              <div key={r.id} className="glass-card rounded-2xl p-4 flex items-center justify-between gap-4">
                <div className="space-y-1">
                  <div className="flex items-center gap-2">
                    <ShieldAlert className="h-4 w-4 text-cyan-400" />
                    <span className="text-sm font-semibold text-white">{r.rule_name}</span>
                  </div>
                  <div className="flex flex-wrap items-center gap-2 text-xs text-slate-400">
                    <span className="font-mono text-cyan-300">{r.camera_id}</span>
                    <span>· {r.event_type}</span>
                    <span>· Dwell ≥ {r.threshold_seconds}s</span>
                    <SeverityBadge severity={r.severity} />
                  </div>
                </div>

                <div className="flex items-center gap-2">
                  <button
                    onClick={() => handleToggleRule(r)}
                    className={`rounded-lg px-3 py-1.5 text-xs font-semibold border transition ${
                      r.is_enabled
                        ? 'bg-emerald-500/15 border-emerald-500/40 text-emerald-300'
                        : 'bg-slate-800 border-slate-700 text-slate-400'
                    }`}
                  >
                    {r.is_enabled ? 'ENABLED' : 'DISABLED'}
                  </button>
                  <button
                    onClick={() => handleDeleteRule(r.id)}
                    className="rounded-lg p-1.5 text-slate-500 hover:bg-slate-800 hover:text-rose-400"
                  >
                    <Trash2 className="h-4 w-4" />
                  </button>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}

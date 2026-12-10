import React, { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import {
  ArrowLeft,
  ArrowRight,
  Cpu,
  KeyRound,
  Loader2,
  Lock,
  Mail,
  ShieldCheck,
  UserCheck,
} from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { ErrorBanner, EyeQLogo, useToast } from '../components/CommonUI';

export default function LoginPage() {
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  const { login, systemStatus } = useAuth();
  const { notify } = useToast();
  const navigate = useNavigate();

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');
    setLoading(true);
    try {
      const loggedUser = await login(email, password);
      notify(`Welcome back, ${loggedUser.full_name}`, 'success');
      navigate('/dashboard');
    } catch (err) {
      setError(err.message || 'Authentication failed.');
    } finally {
      setLoading(false);
    }
  };

  const handleQuickDemo = async () => {
    setError('');
    setLoading(true);
    try {
      const loggedUser = await login('commander@iq-ai.sec', 'Security@2026');
      notify(`Signed in as ${loggedUser.full_name}`, 'success');
      navigate('/dashboard');
    } catch (err) {
      setError(err.message || 'Quick login failed.');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen bg-[#030712] bg-cyber-grid text-slate-100 grid grid-cols-1 lg:grid-cols-12">
      {/* Left Futuristic Showcase Panel */}
      <div className="hidden lg:flex lg:col-span-6 relative flex-col justify-between p-12 border-r border-white/[0.07] bg-gradient-to-br from-[#060f20] via-[#030712] to-[#050b18] overflow-hidden">
        <div className="pointer-events-none absolute -top-24 -left-24 h-80 w-80 rounded-full bg-cyan-500/15 blur-[120px]" />
        <div className="pointer-events-none absolute -bottom-24 right-0 h-80 w-80 rounded-full bg-blue-600/15 blur-[120px]" />

        <Link to="/" className="relative z-10 w-fit">
          <EyeQLogo size="lg" showTagline />
        </Link>

        <div className="relative z-10 space-y-6 max-w-lg">
          <div className="inline-flex items-center gap-2 rounded-full border border-cyan-400/30 bg-cyan-500/10 px-3 py-1 text-xs font-medium text-cyan-300">
            <ShieldCheck className="h-3.5 w-3.5" />
            Encrypted JWT Command Clearance
          </div>
          <h2 className="font-display text-4xl font-bold text-white leading-tight">
            Access the Neural Surveillance Grid.
          </h2>
          <p className="text-sm text-slate-400 leading-relaxed">
            Monitor live multi-camera feeds, investigate AI-narrated incidents, and search recorded footage using
            natural language.
          </p>

          <div className="grid grid-cols-2 gap-3.5 pt-2">
            <div className="glass-card rounded-2xl p-4">
              <Cpu className="h-5 w-5 text-cyan-400 mb-2" />
              <p className="text-xs font-semibold text-white">
                {systemStatus?.yolo_active ? 'YOLOv8n Active' : 'OpenCV Vision'}
              </p>
              <p className="text-[11px] text-slate-400 mt-0.5">Real-time object tracking</p>
            </div>
            <div className="glass-card rounded-2xl p-4">
              <ShieldCheck className="h-5 w-5 text-emerald-400 mb-2" />
              <p className="text-xs font-semibold text-white">
                {systemStatus?.database?.mongodb?.connected ? 'MongoDB Atlas' : 'Local Fallback Ready'}
              </p>
              <p className="text-[11px] text-slate-400 mt-0.5">Indexed forensic storage</p>
            </div>
          </div>
        </div>

        <div className="relative z-10 text-xs text-slate-500">
          EYE Q AI · Intelligent Vision. Safer Tomorrow.
        </div>
      </div>

      {/* Right Login Form Panel */}
      <div className="lg:col-span-6 flex items-center justify-center p-6 sm:p-10">
        <div className="w-full max-w-md space-y-6 animate-fade-in-up">
          <div className="flex items-center justify-between lg:hidden">
            <EyeQLogo size="sm" showTagline />
            <Link to="/" className="text-xs text-slate-400 hover:text-white inline-flex items-center gap-1">
              <ArrowLeft className="h-3.5 w-3.5" /> Home
            </Link>
          </div>

          <div className="glass-panel rounded-3xl p-7 sm:p-8 shadow-2xl">
            <div className="mb-6">
              <h1 className="font-display text-2xl font-bold text-white">Operator Sign In</h1>
              <p className="text-xs text-slate-400 mt-1">
                Enter your security credentials to access EYE Q AI Command Center.
              </p>
            </div>

            <ErrorBanner error={error} />

            <form onSubmit={handleSubmit} className="space-y-4">
              <div>
                <label className="block text-xs font-medium text-slate-300 mb-1.5">Email Address</label>
                <div className="relative">
                  <Mail className="absolute left-3.5 top-3 h-4 w-4 text-slate-500" />
                  <input
                    type="email"
                    required
                    value={email}
                    onChange={(e) => setEmail(e.target.value)}
                    placeholder="commander@iq-ai.sec"
                    className="w-full rounded-xl bg-slate-950/90 border border-white/10 pl-10 pr-3.5 py-2.5 text-sm text-white placeholder-slate-500 focus:border-cyan-400 focus:outline-none transition"
                  />
                </div>
              </div>

              <div>
                <label className="block text-xs font-medium text-slate-300 mb-1.5">Password</label>
                <div className="relative">
                  <Lock className="absolute left-3.5 top-3 h-4 w-4 text-slate-500" />
                  <input
                    type="password"
                    required
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    placeholder="••••••••"
                    className="w-full rounded-xl bg-slate-950/90 border border-white/10 pl-10 pr-3.5 py-2.5 text-sm text-white placeholder-slate-500 focus:border-cyan-400 focus:outline-none transition"
                  />
                </div>
              </div>

              <button
                type="submit"
                disabled={loading}
                className="w-full flex items-center justify-center gap-2 rounded-xl bg-gradient-to-r from-cyan-400 to-blue-500 py-3 text-sm font-semibold text-slate-950 hover:from-cyan-300 hover:to-blue-400 transition shadow-lg shadow-cyan-500/20 disabled:opacity-50"
              >
                {loading ? <Loader2 className="h-4 w-4 animate-spin" /> : <KeyRound className="h-4 w-4" />}
                Sign In to Command Center
              </button>
            </form>

            <div className="mt-5 pt-5 border-t border-white/[0.08] space-y-3">
              <button
                type="button"
                onClick={handleQuickDemo}
                disabled={loading}
                className="w-full flex items-center justify-center gap-2 rounded-xl border border-white/10 bg-white/[0.03] py-2.5 text-xs font-semibold text-slate-200 hover:border-cyan-400/40 hover:text-cyan-200 transition"
              >
                <UserCheck className="h-4 w-4 text-cyan-400" />
                Quick Sign In (Seeded Commander Account)
              </button>

              <div className="flex items-center justify-between text-xs text-slate-400 pt-1">
                <span>
                  New operator?{' '}
                  <Link to="/register" className="text-cyan-400 font-semibold hover:text-cyan-300">
                    Register Account
                  </Link>
                </span>
                <Link to="/dashboard" className="inline-flex items-center gap-1 hover:text-white">
                  Dashboard <ArrowRight className="h-3 w-3" />
                </Link>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}

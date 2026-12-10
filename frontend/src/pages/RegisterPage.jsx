import React, { useMemo, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import {
  ArrowLeft,
  ArrowRight,
  BadgeCheck,
  Check,
  Copy,
  Loader2,
  Lock,
  Mail,
  Shield,
  UserPlus,
} from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { ErrorBanner, EyeQLogo, useToast } from '../components/CommonUI';

function evaluatePasswordStrength(pw) {
  const checks = [
    { label: 'At least 6 characters', ok: pw.length >= 6 },
    { label: 'Contains uppercase letter', ok: /[A-Z]/.test(pw) },
    { label: 'Contains number', ok: /\d/.test(pw) },
    { label: 'Contains special symbol', ok: /[^A-Za-z0-9]/.test(pw) },
  ];
  const score = checks.filter((c) => c.ok).length;
  const label =
    score === 0 ? 'Enter password' : score <= 1 ? 'Weak' : score === 2 ? 'Fair' : score === 3 ? 'Good' : 'Strong';
  const color =
    score <= 1 ? 'bg-rose-500' : score === 2 ? 'bg-amber-500' : score === 3 ? 'bg-sky-400' : 'bg-emerald-400';
  return { checks, score, label, color };
}

export default function RegisterPage() {
  const [fullName, setFullName] = useState('');
  const [username, setUsername] = useState('');
  const [email, setEmail] = useState('');
  const [department, setDepartment] = useState('Metro Security & Forensics Command');
  const [badgeId, setBadgeId] = useState('');
  const [password, setPassword] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [createdUser, setCreatedUser] = useState(null);

  const { register } = useAuth();
  const { notify } = useToast();
  const navigate = useNavigate();

  const strength = useMemo(() => evaluatePasswordStrength(password), [password]);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');
    setLoading(true);
    try {
      const user = await register({
        full_name: fullName,
        username: username || email.split('@')[0],
        email,
        password,
        department,
        badge_id: badgeId,
      });
      setCreatedUser(user);
      notify(`Officer account issued (${user.user_id})`, 'success');
    } catch (err) {
      setError(err.message || 'Registration failed.');
    } finally {
      setLoading(false);
    }
  };

  const handleCopyId = () => {
    if (!createdUser?.user_id) return;
    navigator.clipboard.writeText(createdUser.user_id);
    notify('Unique User ID copied to clipboard', 'info');
  };

  return (
    <div className="min-h-screen bg-[#030712] bg-cyber-grid text-slate-100 grid grid-cols-1 lg:grid-cols-12">
      {/* Left Info Panel */}
      <div className="hidden lg:flex lg:col-span-5 relative flex-col justify-between p-12 border-r border-white/[0.07] bg-gradient-to-br from-[#060f20] via-[#030712] to-[#050b18] overflow-hidden">
        <div className="pointer-events-none absolute top-10 -left-20 h-72 w-72 rounded-full bg-blue-600/15 blur-[120px]" />
        <Link to="/" className="relative z-10 w-fit">
          <EyeQLogo size="lg" showTagline />
        </Link>

        <div className="relative z-10 space-y-5">
          <div className="inline-flex items-center gap-2 rounded-full border border-blue-400/30 bg-blue-500/10 px-3 py-1 text-xs font-medium text-blue-300">
            <Shield className="h-3.5 w-3.5" />
            Operator Onboarding & Identity Issuance
          </div>
          <h2 className="font-display text-3xl font-bold text-white leading-tight">
            Create Your Surveillance Clearance Profile.
          </h2>
          <p className="text-sm text-slate-400 leading-relaxed">
            Every registered security operator receives an immutable unique User ID (<code className="text-cyan-300">USR-XXXXXXXX</code>)
            tracked across incident investigations, alert acknowledgments, and search history.
          </p>

          <div className="glass-card rounded-2xl p-4 space-y-2">
            <span className="text-[10px] uppercase tracking-widest text-slate-400 font-semibold">
              Assigned Identity Format
            </span>
            <p className="font-mono text-lg font-bold text-cyan-300">
              {createdUser ? createdUser.user_id : 'USR-••••••••'}
            </p>
            <p className="text-[11px] text-slate-400">
              {createdUser ? 'Clearance active and persisted in database.' : 'Generated automatically upon registration.'}
            </p>
          </div>
        </div>

        <div className="relative z-10 text-xs text-slate-500">
          Already cleared?{' '}
          <Link to="/login" className="text-cyan-400 hover:underline">
            Sign in here
          </Link>
        </div>
      </div>

      {/* Right Registration Panel */}
      <div className="lg:col-span-7 flex items-center justify-center p-6 sm:p-10">
        <div className="w-full max-w-lg animate-fade-in-up">
          <div className="flex items-center justify-between lg:hidden mb-5">
            <EyeQLogo size="sm" showTagline />
            <Link to="/" className="text-xs text-slate-400 hover:text-white inline-flex items-center gap-1">
              <ArrowLeft className="h-3.5 w-3.5" /> Home
            </Link>
          </div>

          {createdUser ? (
            <div className="glass-panel rounded-3xl p-8 text-center space-y-5 shadow-2xl">
              <div className="mx-auto flex h-16 w-16 items-center justify-center rounded-2xl bg-emerald-500/15 border border-emerald-400/40 text-emerald-300">
                <BadgeCheck className="h-8 w-8" />
              </div>
              <div>
                <h1 className="font-display text-2xl font-bold text-white">Operator Account Created</h1>
                <p className="text-xs text-slate-400 mt-1">
                  Welcome, {createdUser.full_name}. Your unique EYE Q AI User ID has been generated.
                </p>
              </div>

              <div className="rounded-2xl border border-cyan-500/35 bg-cyan-950/25 p-5 space-y-2">
                <span className="text-[11px] uppercase tracking-widest text-cyan-300 font-semibold">
                  Unique Officer User ID
                </span>
                <div className="flex items-center justify-center gap-3">
                  <span className="font-mono text-2xl font-bold text-white tracking-wider">
                    {createdUser.user_id}
                  </span>
                  <button
                    onClick={handleCopyId}
                    className="rounded-lg border border-white/10 bg-white/[0.05] p-2 text-cyan-300 hover:bg-white/[0.1]"
                  >
                    <Copy className="h-4 w-4" />
                  </button>
                </div>
                <p className="text-xs text-slate-400">
                  Badge: <span className="font-mono text-slate-200">{createdUser.badge_id}</span> · Role:{' '}
                  <span className="text-cyan-300">{createdUser.role}</span>
                </p>
              </div>

              <button
                onClick={() => navigate('/dashboard')}
                className="w-full inline-flex items-center justify-center gap-2 rounded-xl bg-gradient-to-r from-cyan-400 to-blue-500 py-3 text-sm font-semibold text-slate-950 hover:from-cyan-300 hover:to-blue-400 transition"
              >
                Enter Command Center <ArrowRight className="h-4 w-4" />
              </button>
            </div>
          ) : (
            <div className="glass-panel rounded-3xl p-7 sm:p-8 shadow-2xl">
              <div className="mb-6">
                <h1 className="font-display text-2xl font-bold text-white">Register Security Operator</h1>
                <p className="text-xs text-slate-400 mt-1">
                  Create an authenticated account with instant unique User ID provisioning.
                </p>
              </div>

              <ErrorBanner error={error} />

              <form onSubmit={handleSubmit} className="space-y-4">
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-3.5">
                  <div>
                    <label className="block text-xs font-medium text-slate-300 mb-1.5">Full Name</label>
                    <input
                      type="text"
                      required
                      value={fullName}
                      onChange={(e) => setFullName(e.target.value)}
                      placeholder="Inspector Sarah Jenkins"
                      className="w-full rounded-xl bg-slate-950/90 border border-white/10 px-3.5 py-2.5 text-sm text-white focus:border-cyan-400 focus:outline-none"
                    />
                  </div>
                  <div>
                    <label className="block text-xs font-medium text-slate-300 mb-1.5">Username</label>
                    <input
                      type="text"
                      required
                      value={username}
                      onChange={(e) => setUsername(e.target.value)}
                      placeholder="sjenkins"
                      className="w-full rounded-xl bg-slate-950/90 border border-white/10 px-3.5 py-2.5 text-sm text-white focus:border-cyan-400 focus:outline-none"
                    />
                  </div>
                </div>

                <div>
                  <label className="block text-xs font-medium text-slate-300 mb-1.5">Official Email</label>
                  <div className="relative">
                    <Mail className="absolute left-3.5 top-3 h-4 w-4 text-slate-500" />
                    <input
                      type="email"
                      required
                      value={email}
                      onChange={(e) => setEmail(e.target.value)}
                      placeholder="s.jenkins@eyeq-ai.sec"
                      className="w-full rounded-xl bg-slate-950/90 border border-white/10 pl-10 pr-3.5 py-2.5 text-sm text-white focus:border-cyan-400 focus:outline-none"
                    />
                  </div>
                </div>

                <div className="grid grid-cols-1 sm:grid-cols-2 gap-3.5">
                  <div>
                    <label className="block text-xs font-medium text-slate-300 mb-1.5">Department</label>
                    <input
                      type="text"
                      value={department}
                      onChange={(e) => setDepartment(e.target.value)}
                      className="w-full rounded-xl bg-slate-950/90 border border-white/10 px-3.5 py-2.5 text-sm text-white focus:border-cyan-400 focus:outline-none"
                    />
                  </div>
                  <div>
                    <label className="block text-xs font-medium text-slate-300 mb-1.5">Badge ID (Optional)</label>
                    <input
                      type="text"
                      value={badgeId}
                      onChange={(e) => setBadgeId(e.target.value)}
                      placeholder="BADGE-7102"
                      className="w-full rounded-xl bg-slate-950/90 border border-white/10 px-3.5 py-2.5 text-sm text-white font-mono focus:border-cyan-400 focus:outline-none"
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
                      placeholder="Create a strong password"
                      className="w-full rounded-xl bg-slate-950/90 border border-white/10 pl-10 pr-3.5 py-2.5 text-sm text-white focus:border-cyan-400 focus:outline-none"
                    />
                  </div>

                  {/* Password Strength Indicator */}
                  <div className="mt-2.5 space-y-2">
                    <div className="flex items-center justify-between text-[11px]">
                      <span className="text-slate-400">Password Strength</span>
                      <span className="font-semibold text-slate-200">{strength.label}</span>
                    </div>
                    <div className="grid grid-cols-4 gap-1.5">
                      {[1, 2, 3, 4].map((step) => (
                        <div
                          key={step}
                          className={`h-1.5 rounded-full transition-all duration-300 ${
                            strength.score >= step ? strength.color : 'bg-slate-800'
                          }`}
                        />
                      ))}
                    </div>
                    <div className="grid grid-cols-2 gap-1.5 pt-1">
                      {strength.checks.map((c) => (
                        <span
                          key={c.label}
                          className={`flex items-center gap-1.5 text-[11px] ${
                            c.ok ? 'text-emerald-300' : 'text-slate-500'
                          }`}
                        >
                          <Check className={`h-3 w-3 ${c.ok ? 'opacity-100' : 'opacity-30'}`} />
                          {c.label}
                        </span>
                      ))}
                    </div>
                  </div>
                </div>

                <button
                  type="submit"
                  disabled={loading}
                  className="w-full flex items-center justify-center gap-2 rounded-xl bg-gradient-to-r from-cyan-400 to-blue-500 py-3 text-sm font-semibold text-slate-950 hover:from-cyan-300 hover:to-blue-400 transition shadow-lg shadow-cyan-500/20 disabled:opacity-50"
                >
                  {loading ? <Loader2 className="h-4 w-4 animate-spin" /> : <UserPlus className="h-4 w-4" />}
                  Provision Operator Account
                </button>
              </form>

              <p className="mt-5 text-center text-xs text-slate-400">
                Already have an account?{' '}
                <Link to="/login" className="text-cyan-400 font-semibold hover:text-cyan-300">
                  Sign In
                </Link>
              </p>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}

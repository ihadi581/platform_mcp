import { useState, type FormEvent } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { ApiError } from "../api/client";
import { safeNext, useAuth } from "../auth/AuthContext";
import { NetworkBackground } from "../components/NetworkBackground";
import { PasswordInput } from "../components/PasswordInput";
import { NetworkIcon, ShieldIcon } from "../components/icons";

export function Login() {
  const { login, clearExpired } = useAuth();
  const navigate = useNavigate();
  const [params] = useSearchParams();
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [remember, setRemember] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const reason = params.get("reason");
  const next = safeNext(params.get("next"));

  const onSubmit = async (event: FormEvent) => {
    event.preventDefault();
    if (loading) return;
    setError(null);
    setLoading(true);
    try {
      await login(username.trim(), password, remember);
      clearExpired();
      navigate(next, { replace: true });
    } catch (err) {
      if (err instanceof ApiError) {
        setError(
          err.status === 403
            ? err.message
            : err.status === 429
              ? "Too many failed attempts. Please wait and try again."
              : "Invalid username or password.",
        );
      } else {
        setError(err instanceof Error ? err.message : "Unable to sign in.");
      }
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="relative flex min-h-screen flex-col overflow-hidden bg-noc-950 text-slate-100">
      <NetworkBackground />

      <header className="relative z-10 flex items-center justify-between px-5 py-5 sm:px-8">
        <div className="flex items-center gap-3">
          <div className="flex h-10 w-10 items-center justify-center rounded-xl border border-accent/30 bg-accent/10 text-accent">
            <NetworkIcon className="h-5 w-5" />
          </div>
          <div>
            <p className="text-sm font-semibold tracking-wide text-white">Apstra</p>
            <p className="text-[11px] uppercase tracking-[0.2em] text-slate-400">Network Workspace</p>
          </div>
        </div>
        <div className="hidden items-center gap-2 rounded-full border border-white/10 bg-white/5 px-3 py-1.5 text-[11px] uppercase tracking-wider text-slate-300 sm:flex">
          <span className="h-1.5 w-1.5 animate-pulse rounded-full bg-emerald-400" />
          Secure NOC Portal
        </div>
      </header>

      <main className="relative z-10 mx-auto flex w-full max-w-6xl flex-1 items-center px-5 py-8 sm:px-8">
        <div className="grid w-full gap-12 lg:grid-cols-[1.05fr_0.95fr] lg:items-center">
          <section className="hidden lg:block">
            <p className="mb-4 inline-flex items-center gap-2 rounded-full border border-accent/20 bg-accent/5 px-3 py-1 text-[11px] font-medium uppercase tracking-[0.18em] text-accent-soft">
              <ShieldIcon className="h-3.5 w-3.5" /> Enterprise Network Operations
            </p>
            <h1 className="max-w-xl text-5xl font-semibold leading-[1.05] tracking-tight text-white">
              Operate your Apstra fabric with confidence.
            </h1>
            <p className="mt-5 max-w-lg text-base leading-relaxed text-slate-400">
              Centralized blueprints, resources, topology, and MCP automation — protected by server-side
              sessions, role-based access control, and a complete audit trail.
            </p>
            <div className="mt-10 grid max-w-lg grid-cols-2 gap-4">
              {[
                { title: "Server-side RBAC", body: "Four roles enforced on every API and MCP operation." },
                { title: "Audited actions", body: "Login, user, settings, and tool events recorded." },
                { title: "Hardened sessions", body: "HttpOnly cookies, CSRF protection, rotation." },
                { title: "Encrypted secrets", body: "Apstra and AI credentials encrypted at rest." },
              ].map((item) => (
                <div key={item.title} className="rounded-xl border border-white/10 bg-noc-900/50 p-4 backdrop-blur">
                  <p className="text-sm font-semibold text-slate-100">{item.title}</p>
                  <p className="mt-1 text-xs leading-relaxed text-slate-400">{item.body}</p>
                </div>
              ))}
            </div>
          </section>

          <section className="mx-auto w-full max-w-md">
            <div className="rounded-2xl border border-white/10 bg-noc-900/85 p-6 shadow-2xl shadow-black/40 backdrop-blur-xl sm:p-8">
              <div className="mb-6">
                <div className="mb-4 flex h-11 w-11 items-center justify-center rounded-xl border border-accent/25 bg-accent/10 text-accent lg:hidden">
                  <NetworkIcon className="h-5 w-5" />
                </div>
                <h2 className="text-2xl font-semibold text-white">Sign in</h2>
                <p className="mt-1.5 text-sm text-slate-400">Access the Apstra Network Workspace portal.</p>
              </div>

              {reason === "session_expired" ? (
                <div className="mb-5 rounded-lg border border-amber-400/25 bg-amber-400/10 px-4 py-3 text-sm text-amber-200" role="status">
                  Your session expired. Sign in again to continue.
                </div>
              ) : null}

              {error ? (
                <div className="mb-5 rounded-lg border border-rose-400/25 bg-rose-400/10 px-4 py-3 text-sm text-rose-200" role="alert">
                  {error}
                </div>
              ) : null}

              <form onSubmit={onSubmit} className="space-y-5" noValidate>
                <div>
                  <label htmlFor="username" className="label">
                    Username or email
                  </label>
                  <input
                    id="username"
                    name="username"
                    type="text"
                    className="input"
                    value={username}
                    onChange={(event) => setUsername(event.target.value)}
                    placeholder="you@example.com"
                    autoComplete="username"
                    autoFocus
                    required
                    disabled={loading}
                  />
                </div>

                <div>
                  <label htmlFor="password" className="label">
                    Password
                  </label>
                  <PasswordInput
                    id="password"
                    value={password}
                    onChange={setPassword}
                    placeholder="Enter your password"
                    autoComplete="current-password"
                    disabled={loading}
                    required
                  />
                </div>

                <label className="flex cursor-pointer items-center gap-2.5 text-sm text-slate-300">
                  <input
                    type="checkbox"
                    checked={remember}
                    onChange={(event) => setRemember(event.target.checked)}
                    className="h-4 w-4 rounded border-white/20 bg-noc-950 text-accent focus:ring-accent/40"
                    disabled={loading}
                  />
                  Remember me for 30 days
                </label>

                <button type="submit" className="btn-primary w-full" disabled={loading || !username || !password}>
                  {loading ? (
                    <>
                      <span className="h-4 w-4 animate-spin rounded-full border-2 border-noc-950/30 border-t-noc-950" />
                      Authenticating…
                    </>
                  ) : (
                    "Sign in"
                  )}
                </button>
              </form>

              <div className="mt-6 flex items-start gap-2 rounded-lg border border-white/5 bg-noc-950/50 px-3 py-2.5 text-[11px] leading-relaxed text-slate-500">
                <ShieldIcon className="mt-0.5 h-3.5 w-3.5 shrink-0" />
                <span>
                  All access is logged. Credentials are verified server-side; passwords are stored using
                  Argon2id hashing and never sent back to the browser.
                </span>
              </div>
            </div>
            <p className="mt-4 text-center text-[11px] text-slate-600">
              Need access? Contact your Super Admin or network administrator.
            </p>
          </section>
        </div>
      </main>
    </div>
  );
}

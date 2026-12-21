import { useMemo, useState, type FormEvent } from "react";
import { useNavigate } from "react-router-dom";
import { ApiError, authApi, ensurePreCsrf } from "../api/client";
import { useAuth } from "../auth/AuthContext";
import { NetworkBackground } from "../components/NetworkBackground";
import { PasswordInput } from "../components/PasswordInput";
import { NetworkIcon, ShieldIcon } from "../components/icons";

const RULES = [
  { label: "At least 12 characters", test: (value: string) => value.length >= 12 },
  { label: "Uppercase and lowercase letters", test: (value: string) => /[A-Z]/.test(value) && /[a-z]/.test(value) },
  { label: "At least one digit", test: (value: string) => /[0-9]/.test(value) },
  { label: "At least one symbol", test: (value: string) => /[^A-Za-z0-9]/.test(value) },
];

export function Setup() {
  const { completeSetup } = useAuth();
  const navigate = useNavigate();
  const [fullName, setFullName] = useState("");
  const [username, setUsername] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [confirm, setConfirm] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const passed = useMemo(() => RULES.filter((rule) => rule.test(password)).length, [password]);

  const onSubmit = async (event: FormEvent) => {
    event.preventDefault();
    setError(null);
    if (password !== confirm) {
      setError("Passwords do not match.");
      return;
    }
    setLoading(true);
    try {
      const token = await ensurePreCsrf();
      if (!token) throw new Error("Unable to initialize secure setup.");
      await authApi.setup(
        { full_name: fullName.trim(), username: username.trim(), email: email.trim(), password },
        token,
      );
      await completeSetup();
      navigate("/", { replace: true });
    } catch (err) {
      if (err instanceof ApiError) {
        setError(err.errors[0] ?? err.message);
      } else {
        setError(err instanceof Error ? err.message : "Unable to create the initial administrator.");
      }
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="relative flex min-h-screen items-center justify-center overflow-hidden bg-noc-950 px-5 py-10 text-slate-100">
      <NetworkBackground />
      <div className="relative z-10 w-full max-w-xl">
        <div className="mb-6 flex items-center justify-center gap-3">
          <div className="flex h-11 w-11 items-center justify-center rounded-xl border border-accent/30 bg-accent/10 text-accent">
            <NetworkIcon className="h-5 w-5" />
          </div>
          <div>
            <p className="text-sm font-semibold text-white">Apstra Network Workspace</p>
            <p className="text-[11px] uppercase tracking-[0.2em] text-slate-400">Secure first-run setup</p>
          </div>
        </div>

        <div className="rounded-2xl border border-white/10 bg-noc-900/90 p-6 shadow-2xl backdrop-blur-xl sm:p-8">
          <div className="mb-6">
            <p className="mb-3 inline-flex items-center gap-2 rounded-full border border-accent/20 bg-accent/5 px-3 py-1 text-[11px] font-medium uppercase tracking-[0.16em] text-accent-soft">
              <ShieldIcon className="h-3.5 w-3.5" /> One-time bootstrap
            </p>
            <h1 className="text-2xl font-semibold text-white">Create the first Super Admin</h1>
            <p className="mt-2 text-sm leading-relaxed text-slate-400">
              No administrator exists yet. This page is available only until the first Super Admin is created.
              Credentials are never hardcoded or committed to source control.
            </p>
          </div>

          {error ? (
            <div className="mb-5 rounded-lg border border-rose-400/25 bg-rose-400/10 px-4 py-3 text-sm text-rose-200" role="alert">
              {error}
            </div>
          ) : null}

          <form onSubmit={onSubmit} className="space-y-4">
            <div className="grid gap-4 sm:grid-cols-2">
              <div>
                <label className="label" htmlFor="setup-name">Full name</label>
                <input id="setup-name" className="input" value={fullName} onChange={(e) => setFullName(e.target.value)} required disabled={loading} />
              </div>
              <div>
                <label className="label" htmlFor="setup-username">Username</label>
                <input id="setup-username" className="input" value={username} onChange={(e) => setUsername(e.target.value)} autoComplete="username" required disabled={loading} />
              </div>
            </div>
            <div>
              <label className="label" htmlFor="setup-email">Email</label>
              <input id="setup-email" type="email" className="input" value={email} onChange={(e) => setEmail(e.target.value)} autoComplete="email" required disabled={loading} />
            </div>
            <div>
              <label className="label" htmlFor="setup-password">Password</label>
              <PasswordInput id="setup-password" value={password} onChange={setPassword} autoComplete="new-password" disabled={loading} required />
            </div>
            <div>
              <label className="label" htmlFor="setup-confirm">Confirm password</label>
              <PasswordInput id="setup-confirm" name="confirm" value={confirm} onChange={setConfirm} autoComplete="new-password" disabled={loading} required />
            </div>

            <div className="rounded-lg border border-white/10 bg-noc-950/50 p-3">
              <div className="mb-2 flex items-center justify-between text-[11px] uppercase tracking-wider text-slate-500">
                <span>Password strength</span>
                <span>{passed}/{RULES.length}</span>
              </div>
              <div className="mb-3 h-1.5 overflow-hidden rounded-full bg-white/10">
                <div
                  className={`h-full transition-all ${passed >= 4 ? "bg-emerald-400" : passed >= 3 ? "bg-amber-400" : "bg-rose-400"}`}
                  style={{ width: `${(passed / RULES.length) * 100}%` }}
                />
              </div>
              <ul className="grid gap-1.5 sm:grid-cols-2">
                {RULES.map((rule) => {
                  const ok = rule.test(password);
                  return (
                    <li key={rule.label} className={`flex items-center gap-2 text-xs ${ok ? "text-emerald-300" : "text-slate-500"}`}>
                      <span className={`flex h-4 w-4 items-center justify-center rounded-full border text-[9px] ${ok ? "border-emerald-400/40 bg-emerald-400/10" : "border-white/10"}`}>
                        {ok ? "✓" : ""}
                      </span>
                      {rule.label}
                    </li>
                  );
                })}
              </ul>
            </div>

            <button type="submit" className="btn-primary w-full" disabled={loading || passed < RULES.length}>
              {loading ? "Creating administrator…" : "Create Super Admin"}
            </button>
          </form>
        </div>
      </div>
    </div>
  );
}

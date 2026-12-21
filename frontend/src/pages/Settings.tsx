import { useEffect, useState } from "react";
import { settingsApi } from "../api/client";
import { adminApi } from "../api/network";
import { useAuth } from "../auth/AuthContext";
import { PasswordInput } from "../components/PasswordInput";
import { ErrorBanner, PageHeader, Tabs } from "../components/ui";
import { SettingsIcon, ShieldIcon } from "../components/icons";

const TABS = [
  { id: "application", label: "Application" },
  { id: "apstra", label: "Apstra Connection" },
  { id: "ai", label: "AI Provider" },
];

export function Settings() {
  const { hasPermission } = useAuth();
  const canWrite = hasPermission("settings.write");
  const [tab, setTab] = useState("application");
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [appInfo, setAppInfo] = useState<Awaited<ReturnType<typeof adminApi.applicationInfo>> | null>(null);

  const [apstra, setApstra] = useState({
    server: "",
    port: 443,
    username: "",
    password: "",
    verify_tls: false,
    has_password: false,
  });
  const [ai, setAi] = useState({
    provider: "openai-compatible",
    base_url: "",
    model: "",
    api_key: "",
    has_api_key: false,
  });

  useEffect(() => {
    (async () => {
      try {
        const [apstraData, aiData, info] = await Promise.all([
          settingsApi.getApstra(),
          settingsApi.getAi(),
          adminApi.applicationInfo().catch(() => null),
        ]);
        setApstra({ ...apstraData, password: "" });
        setAi({ ...aiData, api_key: "" });
        setAppInfo(info);
      } catch (err) {
        setError(err instanceof Error ? err.message : "Unable to load settings.");
      } finally {
        setLoading(false);
      }
    })();
  }, []);

  const saveApstra = async (event: React.FormEvent) => {
    event.preventDefault();
    setSaving(true);
    setError(null);
    setMessage(null);
    try {
      const updated = await settingsApi.saveApstra({
        server: apstra.server,
        port: Number(apstra.port),
        username: apstra.username,
        password: apstra.password || null,
        verify_tls: apstra.verify_tls,
      });
      setApstra((current) => ({ ...current, ...(updated as typeof current), password: "" }));
      setMessage("Apstra connection settings saved.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to save Apstra settings.");
    } finally {
      setSaving(false);
    }
  };

  const testConnection = async () => {
    setSaving(true);
    setError(null);
    setMessage(null);
    try {
      const result = await settingsApi.testApstra();
      if (result.success) setMessage(result.message);
      else setError(result.message);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Connection test failed.");
    } finally {
      setSaving(false);
    }
  };

  const saveAi = async (event: React.FormEvent) => {
    event.preventDefault();
    setSaving(true);
    setError(null);
    setMessage(null);
    try {
      const updated = await settingsApi.saveAi({
        provider: ai.provider,
        base_url: ai.base_url,
        model: ai.model,
        api_key: ai.api_key || null,
      });
      setAi((current) => ({ ...current, ...(updated as typeof current), api_key: "" }));
      setMessage("AI provider settings saved.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to save AI settings.");
    } finally {
      setSaving(false);
    }
  };

  if (loading) return <div className="panel p-8 text-center text-sm text-slate-500">Loading settings…</div>;

  return (
    <div className="space-y-5">
      <PageHeader
        eyebrow="Administration"
        title="Settings"
        subtitle={`Global application and integration configuration. ${canWrite ? "Changes are encrypted at rest and audited." : "Read-only for your role."}`}
        actions={<span className="flex h-10 w-10 items-center justify-center rounded-lg border border-accent/20 bg-accent/10 text-accent"><SettingsIcon className="h-5 w-5" /></span>}
      />

      {error ? <ErrorBanner message={error} /> : null}
      {message ? <div className="rounded-lg border border-emerald-400/25 bg-emerald-400/10 px-4 py-3 text-sm text-emerald-200">{message}</div> : null}

      <Tabs tabs={TABS} active={tab} onChange={setTab} />

      {tab === "application" ? (
        <div className="grid gap-5 xl:grid-cols-2">
          <section className="panel">
            <div className="panel-header"><h2 className="text-sm font-semibold text-white">Session & login policy</h2></div>
            <dl className="space-y-3 p-5 text-sm">
              {[
                ["Environment", appInfo?.environment],
                ["Session idle timeout", appInfo?.session?.idle_minutes ? `${appInfo.session.idle_minutes} minutes` : "—"],
                ["Absolute session lifetime", appInfo?.session?.absolute_hours ? `${appInfo.session.absolute_hours} hours` : "—"],
                ["Remember-me lifetime", appInfo?.session?.remember_days ? `${appInfo.session.remember_days} days` : "—"],
                ["Cookie Secure", appInfo?.session?.cookie_secure ? "Enabled" : "Disabled"],
                ["Cookie SameSite", appInfo?.session?.cookie_samesite],
                ["Login max failures", appInfo?.login?.max_failures],
                ["Lockout duration", appInfo?.login?.lockout_minutes ? `${appInfo.login.lockout_minutes} minutes` : "—"],
              ].map(([label, value]) => (
                <div key={String(label)} className="flex items-center justify-between gap-4 border-b border-white/5 pb-2 last:border-0">
                  <dt className="text-slate-500">{String(label ?? "")}</dt>
                  <dd className="text-right text-slate-200">{String(value ?? "—")}</dd>
                </div>
              ))}
            </dl>
          </section>
          <section className="panel">
            <div className="panel-header"><h2 className="text-sm font-semibold text-white">Password & security</h2></div>
            <dl className="space-y-3 p-5 text-sm">
              {[
                ["Minimum password length", appInfo?.password_policy?.min_length],
                ["Requires uppercase", appInfo?.password_policy?.requires_uppercase ? "Yes" : "No"],
                ["Requires lowercase", appInfo?.password_policy?.requires_lowercase ? "Yes" : "No"],
                ["Requires digit", appInfo?.password_policy?.requires_digit ? "Yes" : "No"],
                ["Requires symbol", appInfo?.password_policy?.requires_symbol ? "Yes" : "No"],
                ["Argon2id hashing", appInfo?.security?.argon2id ? "Enabled" : "—"],
                ["CSRF protection", appInfo?.security?.csrf ? "Enabled" : "—"],
                ["Audit logging", appInfo?.security?.audit_logging ? "Enabled" : "—"],
              ].map(([label, value]) => (
                <div key={String(label)} className="flex items-center justify-between gap-4 border-b border-white/5 pb-2 last:border-0">
                  <dt className="text-slate-500">{String(label ?? "")}</dt>
                  <dd className="text-right text-slate-200">{String(value ?? "—")}</dd>
                </div>
              ))}
            </dl>
            <p className="px-5 pb-5 text-[11px] leading-relaxed text-slate-500">
              Application security policy is environment-driven and applies on service restart. Update deployment environment variables to change these values.
            </p>
          </section>
        </div>
      ) : null}

      {tab === "apstra" ? (
        <section className="panel max-w-3xl">
          <div className="panel-header">
            <div>
              <h3 className="text-sm font-semibold text-white">Apstra connection</h3>
              <p className="mt-0.5 text-xs text-slate-500">Controller endpoint and service credentials</p>
            </div>
            <span className="badge border-cyan-400/30 bg-cyan-400/10 text-cyan-200">Super Admin</span>
          </div>
          <form onSubmit={saveApstra} className="space-y-4 p-5">
            <div>
              <label className="label" htmlFor="apstra-server">Server</label>
              <input id="apstra-server" className="input" value={apstra.server} onChange={(e) => setApstra({ ...apstra, server: e.target.value })} disabled={!canWrite} placeholder="apstra.example.com" required />
            </div>
            <div className="grid gap-4 sm:grid-cols-2">
              <div>
                <label className="label" htmlFor="apstra-port">Port</label>
                <input id="apstra-port" type="number" className="input" value={apstra.port} onChange={(e) => setApstra({ ...apstra, port: Number(e.target.value) })} disabled={!canWrite} min={1} max={65535} required />
              </div>
              <div>
                <label className="label" htmlFor="apstra-username">Username</label>
                <input id="apstra-username" className="input" value={apstra.username} onChange={(e) => setApstra({ ...apstra, username: e.target.value })} disabled={!canWrite} autoComplete="off" required />
              </div>
            </div>
            <div>
              <label className="label" htmlFor="apstra-password">Password</label>
              <PasswordInput id="apstra-password" name="apstra-password" value={apstra.password} onChange={(value) => setApstra({ ...apstra, password: value })} autoComplete="new-password" disabled={!canWrite} placeholder={apstra.has_password ? "Stored — leave blank to keep" : "Enter password"} />
              <p className="mt-1.5 text-[11px] text-slate-500">{apstra.has_password ? "A password is stored encrypted. Leave blank to keep it." : "No password stored yet."}</p>
            </div>
            {canWrite ? (
              <div className="flex flex-wrap gap-2">
                <button type="submit" className="btn-primary" disabled={saving}>{saving ? "Saving…" : "Save connection"}</button>
                <button type="button" className="btn-secondary" onClick={testConnection} disabled={saving}>Test connection</button>
              </div>
            ) : null}
          </form>
        </section>
      ) : null}

      {tab === "ai" ? (
        <section className="panel max-w-3xl">
          <div className="panel-header">
            <div>
              <h3 className="text-sm font-semibold text-white">AI provider</h3>
              <p className="mt-0.5 text-xs text-slate-500">OpenAI-compatible endpoint used by the AI Network Assistant</p>
            </div>
            <span className="badge border-fuchsia-400/30 bg-fuchsia-400/10 text-fuchsia-200">Super Admin</span>
          </div>
          <form onSubmit={saveAi} className="space-y-4 p-5">
            <div>
              <label className="label" htmlFor="ai-provider">Provider</label>
              <input id="ai-provider" className="input" value={ai.provider} onChange={(e) => setAi({ ...ai, provider: e.target.value })} disabled={!canWrite} />
            </div>
            <div>
              <label className="label" htmlFor="ai-base">Base URL</label>
              <input id="ai-base" className="input" value={ai.base_url} onChange={(e) => setAi({ ...ai, base_url: e.target.value })} disabled={!canWrite} placeholder="https://api.example.com/v1" />
            </div>
            <div>
              <label className="label" htmlFor="ai-model">Model</label>
              <input id="ai-model" className="input" value={ai.model} onChange={(e) => setAi({ ...ai, model: e.target.value })} disabled={!canWrite} />
            </div>
            <div>
              <label className="label" htmlFor="ai-key">API key</label>
              <PasswordInput id="ai-key" name="ai-key" value={ai.api_key} onChange={(value) => setAi({ ...ai, api_key: value })} autoComplete="new-password" disabled={!canWrite} placeholder={ai.has_api_key ? "Stored — leave blank to keep" : "Enter API key"} />
              <p className="mt-1.5 text-[11px] text-slate-500">{ai.has_api_key ? "An API key is stored encrypted." : "No API key stored yet."}</p>
            </div>
            {canWrite ? <button type="submit" className="btn-primary" disabled={saving}>{saving ? "Saving…" : "Save AI settings"}</button> : null}
          </form>
        </section>
      ) : null}

      <div className="flex items-start gap-2 rounded-lg border border-white/5 bg-noc-900/50 px-4 py-3 text-[11px] leading-relaxed text-slate-500">
        <ShieldIcon className="mt-0.5 h-3.5 w-3.5 shrink-0" />
        <span>
          Secrets are encrypted using a key derived from <code className="font-mono">APP_SECRET_KEY</code> and are never
          returned by the API. Rotating the application secret requires re-entering stored credentials.
        </span>
      </div>
    </div>
  );
}

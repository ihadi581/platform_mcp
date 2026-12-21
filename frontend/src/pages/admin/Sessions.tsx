import { useCallback, useEffect, useState } from "react";
import { ApiError } from "../../api/client";
import { adminApi } from "../../api/network";
import { useAuth } from "../../auth/AuthContext";
import {
  ConfirmDialog,
  EmptyState,
  ErrorBanner,
  LoadingBlock,
  PageHeader,
  StatCard,
} from "../../components/ui";
import { SessionIcon } from "../../components/icons";

type SessionRow = Awaited<ReturnType<typeof adminApi.sessions>>["sessions"][number];

export function Sessions() {
  const { user } = useAuth();
  const [sessions, setSessions] = useState<SessionRow[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [target, setTarget] = useState<SessionRow | null>(null);
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await adminApi.sessions();
      setSessions(data.sessions);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to load sessions.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { load(); }, [load]);

  const revoke = async () => {
    if (!target) return;
    setBusy(true);
    setError(null);
    try {
      await adminApi.revokeSession(target.id);
      setTarget(null);
      setNotice("Session revoked.");
      await load();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Unable to revoke session.");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="space-y-5">
      <PageHeader
        eyebrow="Administration"
        title="Session Management"
        subtitle="Active server-side sessions. Revoking a session signs that browser out immediately."
        actions={<button type="button" className="btn-secondary" onClick={load}>Refresh</button>}
      />
      {error ? <ErrorBanner message={error} onRetry={load} /> : null}
      {notice ? <div className="rounded-lg border border-emerald-400/25 bg-emerald-400/10 px-4 py-3 text-sm text-emerald-200">{notice}</div> : null}
      <div className="grid gap-4 sm:grid-cols-3">
        <StatCard label="Active sessions" value={sessions.length} icon={<SessionIcon />} />
        <StatCard label="Your sessions" value={sessions.filter((session) => session.user_id === user?.id).length} />
        <StatCard label="Other users" value={new Set(sessions.map((session) => session.user_id)).size} />
      </div>
      {loading ? <LoadingBlock label="Loading active sessions…" /> : sessions.length === 0 ? (
        <EmptyState title="No active sessions" message="No unexpired sessions were found." icon={<SessionIcon />} />
      ) : (
        <div className="panel overflow-hidden">
          <div className="overflow-x-auto">
            <table className="min-w-full text-sm">
              <thead className="table-head">
                <tr>
                  <th className="px-5 py-3">User</th>
                  <th className="px-5 py-3">IP</th>
                  <th className="px-5 py-3">Created</th>
                  <th className="px-5 py-3">Last seen</th>
                  <th className="px-5 py-3">Idle expires</th>
                  <th className="px-5 py-3 text-right">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-white/5">
                {sessions.map((session) => (
                  <tr key={session.id}>
                    <td className="px-5 py-3">
                      <p className="font-medium text-slate-100">{session.full_name || session.username || "Unknown"}</p>
                      <p className="text-[10px] uppercase tracking-wider text-slate-500">{session.role || "—"}</p>
                    </td>
                    <td className="px-5 py-3 font-mono text-xs text-slate-400">{session.ip || "—"}</td>
                    <td className="whitespace-nowrap px-5 py-3 text-xs text-slate-500">{new Date(session.created_at).toLocaleString()}</td>
                    <td className="whitespace-nowrap px-5 py-3 text-xs text-slate-500">{new Date(session.last_seen_at).toLocaleString()}</td>
                    <td className="whitespace-nowrap px-5 py-3 text-xs text-slate-500">{new Date(session.idle_expires_at).toLocaleString()}</td>
                    <td className="px-5 py-3 text-right">
                      <div className="flex items-center justify-end gap-2">
                        {session.current ? <span className="badge border-accent/30 bg-accent/10 text-accent-soft">Current</span> : null}
                        <button type="button" className="text-xs text-rose-300 hover:text-rose-200" onClick={() => setTarget(session)}>Revoke</button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      <ConfirmDialog
        open={Boolean(target)}
        title="Revoke session"
        message={<>Revoke the session for <strong>{target?.full_name || target?.username}</strong>? They will be signed out immediately.</>}
        confirmLabel="Revoke session"
        danger
        busy={busy}
        onClose={() => setTarget(null)}
        onConfirm={revoke}
      />
    </div>
  );
}

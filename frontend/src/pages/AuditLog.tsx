import { useCallback, useEffect, useState } from "react";
import { auditApi, type AuditEntry } from "../api/client";
import { SearchIcon, AuditIcon } from "../components/icons";

const EVENT_OPTIONS = [
  "",
  "login_success",
  "login_failure",
  "login_locked",
  "logout",
  "password_change",
  "password_reset",
  "user_created",
  "user_updated",
  "user_enabled",
  "user_disabled",
  "user_deleted",
  "settings_updated",
  "tool_execute",
  "tool_denied",
  "tool_error",
  "setup",
];

export function AuditLog() {
  const [entries, setEntries] = useState<AuditEntry[]>([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [pageSize] = useState(50);
  const [event, setEvent] = useState("");
  const [username, setUsername] = useState("");
  const [dateFrom, setDateFrom] = useState("");
  const [dateTo, setDateTo] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const params: Record<string, string> = { page: String(page), page_size: String(pageSize) };
      if (event) params.event = event;
      if (username.trim()) params.username = username.trim();
      if (dateFrom) params.date_from = dateFrom;
      if (dateTo) params.date_to = dateTo;
      const data = await auditApi.list(params);
      setEntries(data.entries);
      setTotal(data.total);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to load audit log.");
    } finally {
      setLoading(false);
    }
  }, [page, pageSize, event, username, dateFrom, dateTo]);

  useEffect(() => {
    const timer = setTimeout(load, username ? 300 : 0);
    return () => clearTimeout(timer);
  }, [load, username]);

  useEffect(() => {
    setPage(1);
  }, [event, username, dateFrom, dateTo]);

  const totalPages = Math.max(1, Math.ceil(total / pageSize));

  return (
    <div className="space-y-5">
      <div className="flex items-start gap-3">
        <span className="flex h-10 w-10 items-center justify-center rounded-lg border border-accent/20 bg-accent/10 text-accent">
          <AuditIcon className="h-5 w-5" />
        </span>
        <div>
          <h2 className="text-lg font-semibold text-white">Audit Log</h2>
          <p className="mt-0.5 text-sm text-slate-400">Immutable record of authentication, user, settings, and MCP activity.</p>
        </div>
      </div>

      {error ? <div className="rounded-lg border border-rose-400/25 bg-rose-400/10 px-4 py-3 text-sm text-rose-200">{error}</div> : null}

      <div className="panel overflow-hidden">
        <div className="grid gap-3 border-b border-white/10 p-4 md:grid-cols-4">
          <select className="input" value={event} onChange={(e) => setEvent(e.target.value)} aria-label="Event filter">
            {EVENT_OPTIONS.map((option) => (
              <option key={option} value={option}>{option ? option : "All events"}</option>
            ))}
          </select>
          <div className="relative">
            <SearchIcon className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-500" />
            <input className="input pl-9" placeholder="Username…" value={username} onChange={(e) => setUsername(e.target.value)} aria-label="Username filter" />
          </div>
          <input type="date" className="input" value={dateFrom} onChange={(e) => setDateFrom(e.target.value)} aria-label="From date" />
          <input type="date" className="input" value={dateTo} onChange={(e) => setDateTo(e.target.value)} aria-label="To date" />
        </div>

        <div className="overflow-x-auto">
          <table className="min-w-full text-sm">
            <thead className="table-head">
              <tr>
                <th className="px-5 py-3">Time</th>
                <th className="px-5 py-3">Event</th>
                <th className="px-5 py-3">User</th>
                <th className="px-5 py-3">IP</th>
                <th className="px-5 py-3">Details</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-white/5">
              {loading ? (
                <tr><td colSpan={5} className="px-5 py-10 text-center text-sm text-slate-500">Loading audit entries…</td></tr>
              ) : entries.length === 0 ? (
                <tr><td colSpan={5} className="px-5 py-10 text-center text-sm text-slate-500">No audit entries match the filters.</td></tr>
              ) : (
                entries.map((entry) => (
                  <tr key={entry.id} className="align-top">
                    <td className="whitespace-nowrap px-5 py-3 text-xs text-slate-500">{new Date(entry.created_at).toLocaleString()}</td>
                    <td className="px-5 py-3">
                      <span className={`badge ${
                        entry.event.includes("failure") || entry.event.includes("denied") || entry.event.includes("locked")
                          ? "border-rose-400/30 bg-rose-400/10 text-rose-200"
                          : entry.event.includes("success") || entry.event.includes("setup")
                            ? "border-emerald-400/30 bg-emerald-400/10 text-emerald-200"
                            : "border-white/10 bg-white/5 text-slate-300"
                      }`}>{entry.event}</span>
                    </td>
                    <td className="px-5 py-3 text-xs text-slate-300">{entry.username ?? "—"}</td>
                    <td className="px-5 py-3 font-mono text-xs text-slate-500">{entry.ip ?? "—"}</td>
                    <td className="px-5 py-3">
                      {entry.details ? (
                        <details>
                          <summary className="cursor-pointer text-xs text-slate-400 hover:text-slate-200">View</summary>
                          <pre className="mt-2 max-w-md overflow-x-auto rounded-lg border border-white/10 bg-noc-950 p-2 font-mono text-[10px] text-slate-400">
                            {JSON.stringify(entry.details, null, 2)}
                          </pre>
                        </details>
                      ) : <span className="text-xs text-slate-600">—</span>}
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>

        <div className="flex flex-col items-center justify-between gap-2 border-t border-white/10 px-4 py-3 text-xs text-slate-500 sm:flex-row">
          <span>{total} entr{total === 1 ? "y" : "ies"} · page {page} of {totalPages}</span>
          <div className="flex gap-2">
            <button type="button" className="btn-secondary px-3 py-1.5 text-xs" disabled={page <= 1} onClick={() => setPage((value) => Math.max(1, value - 1))}>Previous</button>
            <button type="button" className="btn-secondary px-3 py-1.5 text-xs" disabled={page >= totalPages} onClick={() => setPage((value) => value + 1)}>Next</button>
          </div>
        </div>
      </div>
    </div>
  );
}

import { useCallback, useEffect, useMemo, useState } from "react";
import { networkApi, type Anomaly } from "../api/network";
import { useBlueprints } from "../context/BlueprintContext";
import {
  BlueprintGuard,
  DetailDrawer,
  EmptyState,
  ErrorBanner,
  JsonViewer,
  LoadingBlock,
  PageHeader,
  SearchInput,
  SeverityBadge,
  StatCard,
  StatusPill,
  WarningBanner,
} from "../components/ui";
import { AnomalyIcon } from "../components/icons";

export function Anomalies() {
  return (
    <BlueprintGuard>
      <AnomaliesInner />
    </BlueprintGuard>
  );
}

function AnomaliesInner() {
  const { selected } = useBlueprints();
  const [items, setItems] = useState<Anomaly[]>([]);
  const [warnings, setWarnings] = useState<string[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [search, setSearch] = useState("");
  const [severity, setSeverity] = useState("");
  const [status, setStatus] = useState("");
  const [detail, setDetail] = useState<Anomaly | null>(null);

  const load = useCallback(() => {
    if (!selected) return;
    setLoading(true);
    setError(null);
    networkApi.anomalies(selected.id, { q: search, severity, status })
      .then((data) => {
        setItems(data.items);
        setWarnings(data.warnings ?? []);
      })
      .catch((err) => setError(err instanceof Error ? err.message : "Unable to load anomalies."))
      .finally(() => setLoading(false));
  }, [selected?.id, search, severity, status]);

  useEffect(() => {
    const timer = setTimeout(load, search ? 300 : 0);
    return () => clearTimeout(timer);
  }, [load, search]);

  const severityCounts = useMemo(() => {
    const counts: Record<string, number> = {};
    items.forEach((item) => {
      const key = (item.severity || "unknown").toLowerCase();
      counts[key] = (counts[key] || 0) + 1;
    });
    return counts;
  }, [items]);

  const severities = useMemo(() => Array.from(new Set(items.map((item) => item.severity))), [items]);
  const statuses = useMemo(() => Array.from(new Set(items.map((item) => item.status))), [items]);

  if (!selected) return null;

  return (
    <div className="space-y-5">
      <PageHeader
        eyebrow="Health monitoring"
        title="Anomaly Monitoring"
        subtitle={`Centralized anomaly view for ${selected.label}. Filter by severity, status, or affected device.`}
        actions={<button type="button" className="btn-secondary" onClick={load}>Refresh</button>}
      />

      {error ? <ErrorBanner message={error} onRetry={load} /> : null}
      <WarningBanner messages={warnings} />

      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <StatCard label="Total anomalies" value={items.length} icon={<AnomalyIcon />} />
        <StatCard label="High / critical" value={(severityCounts.critical || 0) + (severityCounts.major || 0) + (severityCounts.high || 0)} tone="bad" />
        <StatCard label="Warning / minor" value={(severityCounts.warning || 0) + (severityCounts.minor || 0)} tone="warn" />
        <StatCard label="Other" value={items.length - (severityCounts.critical || 0) - (severityCounts.major || 0) - (severityCounts.high || 0) - (severityCounts.warning || 0) - (severityCounts.minor || 0)} />
      </div>

      <div className="flex flex-col gap-3 lg:flex-row lg:items-center">
        <SearchInput value={search} onChange={setSearch} placeholder="Search description or device…" className="w-full sm:max-w-md" />
        <select className="input w-auto" value={severity} onChange={(e) => setSeverity(e.target.value)} aria-label="Filter severity">
          <option value="">All severities</option>
          {severities.map((value) => <option key={value} value={value}>{value}</option>)}
        </select>
        <select className="input w-auto" value={status} onChange={(e) => setStatus(e.target.value)} aria-label="Filter status">
          <option value="">All statuses</option>
          {statuses.map((value) => <option key={value} value={value}>{value}</option>)}
        </select>
      </div>

      {loading ? <LoadingBlock label="Loading anomalies…" /> : items.length === 0 ? (
        <EmptyState title="No anomalies detected" message="No anomalies matched the current blueprint and filters." icon={<AnomalyIcon />} />
      ) : (
        <div className="panel overflow-hidden">
          <div className="overflow-x-auto">
            <table className="min-w-full text-sm">
              <thead className="table-head">
                <tr>
                  <th className="px-5 py-3">Severity</th>
                  <th className="px-5 py-3">Description</th>
                  <th className="px-5 py-3">Device</th>
                  <th className="px-5 py-3">Status</th>
                  <th className="px-5 py-3">Detected</th>
                  <th className="px-5 py-3 text-right">Details</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-white/5">
                {items.map((anomaly) => (
                  <tr key={anomaly.id || `${anomaly.description}-${anomaly.device}`} className="hover:bg-white/[0.02]">
                    <td className="px-5 py-3"><SeverityBadge severity={anomaly.severity} /></td>
                    <td className="max-w-md px-5 py-3">
                      <p className="truncate text-slate-200">{anomaly.description}</p>
                    </td>
                    <td className="px-5 py-3 text-xs text-slate-300">{anomaly.device || "—"}</td>
                    <td className="px-5 py-3"><StatusPill status={anomaly.status} /></td>
                    <td className="whitespace-nowrap px-5 py-3 text-xs text-slate-500">
                      {anomaly.timestamp ? new Date(anomaly.timestamp).toLocaleString() : "—"}
                    </td>
                    <td className="px-5 py-3 text-right">
                      <button type="button" className="text-xs text-accent-soft hover:text-accent" onClick={() => setDetail(anomaly)}>Inspect</button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      <DetailDrawer open={Boolean(detail)} title="Anomaly details" subtitle={detail?.device || undefined} onClose={() => setDetail(null)}>
        {detail ? (
          <>
            <div className="flex flex-wrap gap-2">
              <SeverityBadge severity={detail.severity} />
              <StatusPill status={detail.status} />
            </div>
            <dl className="space-y-2 text-sm">
              <div><dt className="text-slate-500">Description</dt><dd className="mt-0.5 text-slate-200">{detail.description}</dd></div>
              <div><dt className="text-slate-500">Device</dt><dd className="mt-0.5 text-slate-200">{detail.device || "—"}</dd></div>
              <div><dt className="text-slate-500">Detected</dt><dd className="mt-0.5 text-slate-200">{detail.timestamp ? new Date(detail.timestamp).toLocaleString() : "—"}</dd></div>
            </dl>
            <JsonViewer value={detail.raw} />
          </>
        ) : null}
      </DetailDrawer>
    </div>
  );
}

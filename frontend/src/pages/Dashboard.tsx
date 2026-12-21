import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { networkApi, type DashboardData } from "../api/network";
import { useAuth } from "../auth/AuthContext";
import { useBlueprints } from "../context/BlueprintContext";
import { RoleBadge } from "../components/Badges";
import { EmptyState, ErrorBanner, LoadingBlock, PageHeader, SeverityBadge, StatCard, StatusPill, WarningBanner } from "../components/ui";
import {
  AnomalyIcon,
  AssistantIcon,
  BlueprintIcon,
  DeployIcon,
  DevicesIcon,
  NetworkIcon,
  TopologyIcon,
} from "../components/icons";

export function Dashboard() {
  const { user, hasPermission } = useAuth();
  const { selected, selectBlueprint } = useBlueprints();
  const [data, setData] = useState<DashboardData | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      setData(await networkApi.dashboard());
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to load dashboard.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  if (!user) return null;

  const stats = data?.stats;

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Network Operations Center"
        title={`Welcome back, ${user.full_name.split(" ")[0]}`}
        subtitle="Live Apstra blueprint, device, anomaly, and deployment posture across your fabric."
        actions={
          <>
            <div className="flex items-center gap-2 rounded-lg border border-white/10 bg-noc-900/70 px-3 py-2">
              <span className="text-[10px] uppercase tracking-wider text-slate-500">Role</span>
              <RoleBadge role={user.role} />
            </div>
            <button type="button" className="btn-secondary" onClick={load} disabled={loading}>Refresh</button>
          </>
        }
      />

      {error ? <ErrorBanner message={error} onRetry={load} /> : null}
      {loading && !data ? <LoadingBlock label="Aggregating Apstra network health…" /> : null}

      {data && !data.configured ? (
        <EmptyState
          title="Apstra is not configured"
          message="Configure the Apstra controller under Administration → Settings → Apstra Connection. Dashboard metrics will populate automatically once connectivity is available."
          icon={<NetworkIcon />}
          action={hasPermission("settings.read") ? <Link to="/admin/settings" className="btn-primary">Open settings</Link> : undefined}
        />
      ) : null}

      {data?.configured ? (
        <>
          <WarningBanner messages={data.warnings} />

          <section className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
            <StatCard label="Total blueprints" value={stats?.total_blueprints ?? 0} hint={`${stats?.active_blueprints ?? 0} active`} icon={<BlueprintIcon />} />
            <StatCard label="Network devices" value={stats?.total_devices ?? 0} hint={`${stats?.connected_devices ?? 0} connected`} icon={<DevicesIcon />} />
            <StatCard
              label="Device health"
              value={`${stats?.device_health_percent ?? 0}%`}
              hint={`${data.health?.disconnected ?? 0} not connected · ${data.health?.unknown ?? 0} unknown`}
              icon={<NetworkIcon />}
              tone={(stats?.device_health_percent ?? 0) >= 80 ? "good" : (stats?.device_health_percent ?? 0) >= 50 ? "warn" : "bad"}
            />
            <StatCard
              label="Anomalies"
              value={stats?.anomalies ?? 0}
              hint={`${stats?.critical_anomalies ?? 0} high / critical`}
              icon={<AnomalyIcon />}
              tone={(stats?.critical_anomalies ?? 0) > 0 ? "bad" : "default"}
            />
          </section>

          <section className="grid gap-5 xl:grid-cols-[1.45fr_0.55fr]">
            <div className="panel overflow-hidden">
              <div className="panel-header">
                <div>
                  <h2 className="text-sm font-semibold text-white">Blueprint overview</h2>
                  <p className="mt-0.5 text-xs text-slate-500">Fabric status, device counts, and anomalies</p>
                </div>
                <Link to="/blueprints" className="link text-xs">Manage blueprints</Link>
              </div>
              <div className="overflow-x-auto">
                <table className="min-w-full text-sm">
                  <thead className="table-head">
                    <tr>
                      <th className="px-5 py-3">Blueprint</th>
                      <th className="px-5 py-3">Status</th>
                      <th className="px-5 py-3 text-right">Devices</th>
                      <th className="px-5 py-3 text-right">Connected</th>
                      <th className="px-5 py-3 text-right">Anomalies</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-white/5">
                    {data.blueprints.length === 0 ? (
                      <tr><td colSpan={5} className="px-5 py-10 text-center text-slate-500">No blueprints found.</td></tr>
                    ) : (
                      data.blueprints.map((blueprint) => (
                        <tr key={blueprint.id} className="group">
                          <td className="px-5 py-3">
                            <Link to={`/blueprints/${blueprint.id}`} className="font-medium text-slate-100 hover:text-accent-soft">
                              {blueprint.label}
                            </Link>
                            <p className="font-mono text-[10px] text-slate-600">{blueprint.id}</p>
                          </td>
                          <td className="px-5 py-3"><StatusPill status={blueprint.status} /></td>
                          <td className="px-5 py-3 text-right text-slate-300">{blueprint.device_count ?? 0}</td>
                          <td className="px-5 py-3 text-right text-emerald-200">{blueprint.connected_count ?? 0}</td>
                          <td className="px-5 py-3 text-right">
                            <span className={(blueprint.anomaly_count ?? 0) > 0 ? "text-amber-200" : "text-slate-500"}>
                              {blueprint.anomaly_count ?? 0}
                            </span>
                          </td>
                        </tr>
                      ))
                    )}
                  </tbody>
                </table>
              </div>
            </div>

            <div className="space-y-5">
              <div className="panel p-5">
                <div className="flex items-center justify-between">
                  <h2 className="text-sm font-semibold text-white">Network health</h2>
                  {selected ? (
                    <button
                      type="button"
                      className="text-xs text-accent-soft hover:text-accent"
                      onClick={() => selectBlueprint(selected.id)}
                    >
                      {selected.label}
                    </button>
                  ) : null}
                </div>
                <div className="mt-4 space-y-3 text-sm">
                  {[
                    { label: "Connected", value: data.health?.connected ?? 0, color: "bg-emerald-400" },
                    { label: "Disconnected", value: data.health?.disconnected ?? 0, color: "bg-rose-400" },
                    { label: "Unknown", value: data.health?.unknown ?? 0, color: "bg-slate-500" },
                  ].map((row) => {
                    const total = Math.max(
                      1,
                      (data.health?.connected ?? 0) +
                        (data.health?.disconnected ?? 0) +
                        (data.health?.unknown ?? 0),
                    );
                    return (
                      <div key={row.label}>
                        <div className="mb-1 flex justify-between text-xs text-slate-400">
                          <span>{row.label}</span>
                          <span>{row.value}</span>
                        </div>
                        <div className="h-1.5 overflow-hidden rounded-full bg-white/10">
                          <div className={`h-full ${row.color}`} style={{ width: `${Math.min(100, (row.value / total) * 100)}%` }} />
                        </div>
                      </div>
                    );
                  })}
                </div>
              </div>

              <div className="panel p-5">
                <div className="flex items-start justify-between gap-3">
                  <div>
                    <h2 className="text-sm font-semibold text-white">Deployment status</h2>
                    <p className="mt-0.5 text-xs text-slate-500">Current staging posture</p>
                  </div>
                  <DeployIcon className="h-4 w-4 text-slate-500" />
                </div>
                {data.deployment ? (
                  <div className="mt-3 space-y-2 text-sm">
                    <p className="truncate font-medium text-slate-200">{data.deployment.label}</p>
                    <StatusPill status={data.deployment.status} />
                    <p className="text-xs text-slate-500">
                      {data.deployment.history.length
                        ? `Last deployment: ${new Date(data.deployment.history[0].created_at).toLocaleString()}`
                        : "No deployment history recorded."}
                    </p>
                    <Link to="/deployment" className="link text-xs">Open Deployment Center</Link>
                  </div>
                ) : (
                  <p className="mt-3 text-sm text-slate-500">No blueprint selected.</p>
                )}
              </div>
            </div>
          </section>

          <section className="grid gap-5 xl:grid-cols-2">
            <div className="panel">
              <div className="panel-header">
                <div>
                  <h2 className="text-sm font-semibold text-white">Recent anomalies</h2>
                  <p className="mt-0.5 text-xs text-slate-500">Highest-signal fabric warnings</p>
                </div>
                <Link to="/anomalies" className="link text-xs">View all</Link>
              </div>
              <div className="divide-y divide-white/5">
                {data.anomalies.length === 0 ? (
                  <p className="px-5 py-8 text-center text-sm text-slate-500">No anomalies detected.</p>
                ) : (
                  data.anomalies.slice(0, 6).map((anomaly) => (
                    <div key={anomaly.id} className="flex items-start gap-3 px-5 py-3">
                      <SeverityBadge severity={anomaly.severity} />
                      <div className="min-w-0 flex-1">
                        <p className="truncate text-sm text-slate-200">{anomaly.description}</p>
                        <p className="mt-0.5 text-xs text-slate-500">{anomaly.device || "Unknown device"} · {anomaly.status}</p>
                      </div>
                    </div>
                  ))
                )}
              </div>
            </div>

            <div className="panel">
              <div className="panel-header">
                <div>
                  <h2 className="text-sm font-semibold text-white">Recent network activity</h2>
                  <p className="mt-0.5 text-xs text-slate-500">Audited workspace operations</p>
                </div>
                {hasPermission("audit.read") ? <Link to="/admin/audit" className="link text-xs">Audit log</Link> : null}
              </div>
              <div className="divide-y divide-white/5">
                {data.recent_activities.length === 0 ? (
                  <p className="px-5 py-8 text-center text-sm text-slate-500">No recent activity.</p>
                ) : (
                  data.recent_activities.slice(0, 6).map((activity) => (
                    <div key={activity.id} className="flex items-center justify-between gap-3 px-5 py-3">
                      <div className="min-w-0">
                        <p className="truncate text-sm text-slate-200">
                          {String(activity.details?.description ?? activity.details?.tool ?? activity.event)}
                        </p>
                        <p className="text-xs text-slate-500">{activity.username || "system"} · {activity.event}</p>
                      </div>
                      <span className="shrink-0 text-[10px] text-slate-600">
                        {activity.created_at ? new Date(activity.created_at).toLocaleTimeString() : ""}
                      </span>
                    </div>
                  ))
                )}
              </div>
            </div>
          </section>

          <section>
            <h2 className="mb-3 text-sm font-semibold text-slate-200">Quick actions</h2>
            <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
              {[
                { to: "/blueprints", label: "Blueprints", detail: "Create or open a blueprint", icon: BlueprintIcon },
                { to: "/topology", label: "Topology", detail: "Inspect devices and links", icon: TopologyIcon },
                { to: "/deployment", label: "Deployment", detail: "Review and deploy changes", icon: DeployIcon },
                { to: "/assistant", label: "AI Assistant", detail: "Analyze current network context", icon: AssistantIcon },
              ].map((action) => {
                const Icon = action.icon;
                return (
                  <Link key={action.to} to={action.to} className="group rounded-xl border border-white/10 bg-noc-900/70 p-4 transition hover:border-accent/30 hover:bg-noc-800">
                    <div className="mb-3 flex h-9 w-9 items-center justify-center rounded-lg border border-white/10 bg-white/5 text-slate-300 group-hover:text-accent-soft">
                      <Icon />
                    </div>
                    <p className="text-sm font-medium text-slate-100">{action.label}</p>
                    <p className="mt-1 text-xs text-slate-500">{action.detail}</p>
                  </Link>
                );
              })}
            </div>
          </section>
        </>
      ) : null}
    </div>
  );
}

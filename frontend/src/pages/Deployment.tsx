import { useCallback, useEffect, useState } from "react";
import { ApiError } from "../api/client";
import { networkApi, type BlueprintDetail, type DeploymentRecord } from "../api/network";
import { useAuth } from "../auth/AuthContext";
import { useBlueprints } from "../context/BlueprintContext";
import {
  BlueprintGuard,
  EmptyState,
  ErrorBanner,
  LoadingBlock,
  PageHeader,
  StatCard,
  StatusPill,
  WarningBanner,
} from "../components/ui";
import { DeployIcon } from "../components/icons";

export function Deployment() {
  return (
    <BlueprintGuard>
      <DeploymentInner />
    </BlueprintGuard>
  );
}

function DeploymentInner() {
  const { selected } = useBlueprints();
  const { hasPermission } = useAuth();
  const canDeploy = hasPermission("tools.deploy");
  const [history, setHistory] = useState<DeploymentRecord[]>([]);
  const [note, setNote] = useState<string | null>(null);
  const [detail, setDetail] = useState<BlueprintDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [description, setDescription] = useState("");
  const [stagingVersion, setStagingVersion] = useState("1");
  const [confirm, setConfirm] = useState(false);
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState<string | null>(null);
  const [formError, setFormError] = useState<string | null>(null);

  const load = useCallback(async () => {
    if (!selected) return;
    setLoading(true);
    setError(null);
    try {
      const [deploymentData, blueprintData] = await Promise.all([
        networkApi.deployments(selected.id),
        networkApi.blueprint(selected.id),
      ]);
      setHistory(deploymentData.items);
      setNote(deploymentData.note);
      setDetail(blueprintData);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to load deployment data.");
    } finally {
      setLoading(false);
    }
  }, [selected?.id]);

  useEffect(() => { load(); }, [load]);

  const submit = async (event: React.FormEvent) => {
    event.preventDefault();
    if (!selected) return;
    setBusy(true);
    setFormError(null);
    setNotice(null);
    try {
      const result = await networkApi.deploy(selected.id, {
        description: description.trim(),
        staging_version: Number(stagingVersion),
        confirm: true,
      });
      setNotice(result.message || "Deployment submitted.");
      setDescription("");
      setConfirm(false);
      await load();
    } catch (err) {
      setFormError(err instanceof ApiError ? err.message : "Deployment failed.");
    } finally {
      setBusy(false);
    }
  };

  if (!selected) return null;

  return (
    <div className="space-y-5">
      <PageHeader
        eyebrow="Change control"
        title="Deployment Center"
        subtitle={`Deploy staged changes for ${selected.label}. Deployments require explicit confirmation and deploy permission.`}
        actions={<button type="button" className="btn-secondary" onClick={load}>Refresh</button>}
      />

      {error ? <ErrorBanner message={error} onRetry={load} /> : null}
      {detail?.warnings?.length ? <WarningBanner messages={detail.warnings} /> : null}
      {notice ? <div className="rounded-lg border border-emerald-400/25 bg-emerald-400/10 px-4 py-3 text-sm text-emerald-200">{notice}</div> : null}
      {loading ? <LoadingBlock label="Loading deployment state…" /> : null}

      <div className="grid gap-4 sm:grid-cols-3">
        <StatCard label="Blueprint status" value={<StatusPill status={selected.status} />} icon={<DeployIcon />} />
        <StatCard label="Devices" value={detail?.counts.devices ?? 0} hint={`${detail?.counts.connected ?? 0} connected`} />
        <StatCard label="Deployment records" value={history.length} hint="Recorded in audit history" />
      </div>

      <div className="rounded-lg border border-amber-400/20 bg-amber-400/5 px-4 py-3 text-xs leading-relaxed text-amber-100">
        <p className="font-semibold">Deployment data limitations</p>
        <p className="mt-1">
          {note || "The current MCP integration cannot enumerate pending changes or retrieve the staging version. Enter the staging version explicitly and review the blueprint before deploying."}
        </p>
      </div>

      <div className="grid gap-5 xl:grid-cols-[0.9fr_1.1fr]">
        <section className="panel h-fit">
          <div className="panel-header">
            <div>
              <h2 className="text-sm font-semibold text-white">Deploy blueprint</h2>
              <p className="mt-0.5 text-xs text-slate-500">Super Admin permission required</p>
            </div>
            <DeployIcon className="h-4 w-4 text-accent" />
          </div>
          {canDeploy ? (
            <form onSubmit={submit} className="space-y-4 p-5">
              {formError ? <ErrorBanner message={formError} /> : null}
              <div>
                <label className="label" htmlFor="deploy-description">Deployment description</label>
                <input
                  id="deploy-description"
                  className="input"
                  value={description}
                  onChange={(event) => setDescription(event.target.value)}
                  placeholder="Describe the change being deployed"
                  required
                />
              </div>
              <div>
                <label className="label" htmlFor="deploy-version">Staging version</label>
                <input
                  id="deploy-version"
                  type="number"
                  min={0}
                  className="input"
                  value={stagingVersion}
                  onChange={(event) => setStagingVersion(event.target.value)}
                  required
                />
                <p className="mt-1.5 text-[11px] text-slate-500">
                  This value is sent to the existing deploy MCP tool; it is not retrieved from Apstra.
                </p>
              </div>
              <label className="flex items-start gap-3 rounded-lg border border-rose-400/20 bg-rose-400/5 px-3 py-2.5 text-xs text-rose-100">
                <input
                  type="checkbox"
                  className="mt-0.5 h-4 w-4 rounded border-rose-300/30 bg-noc-950 text-rose-400"
                  checked={confirm}
                  onChange={(event) => setConfirm(event.target.checked)}
                />
                I have reviewed the blueprint and explicitly confirm this deployment.
              </label>
              <button type="submit" className="btn-primary w-full" disabled={busy || !confirm || !description.trim()}>
                {busy ? "Deploying…" : "Deploy changes"}
              </button>
            </form>
          ) : (
            <div className="p-5">
              <EmptyState
                title="Deployment restricted"
                message="Only users with the deploy permission can execute a deployment. You can still review blueprint status and deployment history."
                icon={<DeployIcon />}
              />
            </div>
          )}
        </section>

        <section className="panel">
          <div className="panel-header">
            <div>
              <h2 className="text-sm font-semibold text-white">Deployment history</h2>
              <p className="mt-0.5 text-xs text-slate-500">Derived from the workspace audit trail</p>
            </div>
          </div>
          <div className="divide-y divide-white/5">
            {history.length === 0 ? (
              <p className="px-5 py-10 text-center text-sm text-slate-500">No deployment records for this blueprint.</p>
            ) : (
              history.map((item) => (
                <div key={item.id} className="flex flex-col gap-2 px-5 py-3 sm:flex-row sm:items-center sm:justify-between">
                  <div className="min-w-0">
                    <p className="truncate text-sm text-slate-200">{item.description || "Deployment"}</p>
                    <p className="mt-0.5 text-xs text-slate-500">
                      {item.username || "system"} · staging v{item.staging_version ?? "—"} · {new Date(item.created_at).toLocaleString()}
                    </p>
                  </div>
                  <StatusPill status={item.success ? "success" : "failed"} />
                </div>
              ))
            )}
          </div>
        </section>
      </div>
    </div>
  );
}

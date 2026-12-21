import { useEffect, useMemo, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { ApiError } from "../api/client";
import { networkApi, type Blueprint } from "../api/network";
import { useBlueprints } from "../context/BlueprintContext";
import { Modal } from "../components/Modal";
import {
  BlueprintGuard,
  ConfirmDialog,
  EmptyState,
  ErrorBanner,
  LoadingBlock,
  PageHeader,
  SearchInput,
  StatCard,
  StatusPill,
  WarningBanner,
} from "../components/ui";
import { BlueprintIcon, DevicesIcon, PlusIcon, TopologyIcon } from "../components/icons";

export function Blueprints() {
  const { blueprints, selected, selectBlueprint, loading, configured, warnings, error, refresh } = useBlueprints();
  const navigate = useNavigate();
  const [search, setSearch] = useState("");
  const [createOpen, setCreateOpen] = useState(false);
  const [deleteTarget, setDeleteTarget] = useState<Blueprint | null>(null);
  const [kind, setKind] = useState<"freeform" | "datacenter">("freeform");
  const [name, setName] = useState("");
  const [templateId, setTemplateId] = useState("");
  const [confirm, setConfirm] = useState(false);
  const [busy, setBusy] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const filtered = useMemo(
    () => blueprints.filter((blueprint) => `${blueprint.label} ${blueprint.id}`.toLowerCase().includes(search.toLowerCase())),
    [blueprints, search],
  );

  const activeCount = blueprints.filter((item) => ["active", "deployed"].includes((item.status || "").toLowerCase())).length;

  const submitCreate = async (event: React.FormEvent) => {
    event.preventDefault();
    setBusy(true);
    setFormError(null);
    try {
      await networkApi.createBlueprint({
        kind,
        blueprint_name: name.trim(),
        template_id: kind === "datacenter" ? templateId.trim() : null,
        confirm,
      });
      setCreateOpen(false);
      setName("");
      setTemplateId("");
      setConfirm(false);
      setNotice("Blueprint creation requested successfully.");
      await refresh();
    } catch (err) {
      setFormError(err instanceof ApiError ? err.message : "Unable to create blueprint.");
    } finally {
      setBusy(false);
    }
  };

  const submitDelete = async () => {
    if (!deleteTarget) return;
    setBusy(true);
    setFormError(null);
    try {
      await networkApi.deleteBlueprint(deleteTarget.id);
      setDeleteTarget(null);
      setNotice("Blueprint deletion requested successfully.");
      await refresh();
    } catch (err) {
      setFormError(err instanceof ApiError ? err.message : "Unable to delete blueprint.");
    } finally {
      setBusy(false);
    }
  };

  if (loading) return <LoadingBlock label="Loading blueprints…" />;

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Fabric workspaces"
        title="Blueprint Management"
        subtitle="Create, open, switch, and remove Apstra blueprints. Each blueprint provides its own topology, device, configuration, and deployment context."
        actions={
          <>
            <button type="button" className="btn-secondary" onClick={refresh}>Refresh</button>
            <button type="button" className="btn-primary" onClick={() => setCreateOpen(true)}>
              <PlusIcon className="h-4 w-4" /> New blueprint
            </button>
          </>
        }
      />

      {error ? <ErrorBanner message={error} onRetry={refresh} /> : null}
      {formError && !createOpen && !deleteTarget ? <ErrorBanner message={formError} /> : null}
      {notice ? <div className="rounded-lg border border-emerald-400/25 bg-emerald-400/10 px-4 py-3 text-sm text-emerald-200">{notice}</div> : null}
      <WarningBanner messages={warnings} />

      {!configured ? (
        <EmptyState
          title="Apstra connection unavailable"
          message="The workspace cannot load blueprints until the Apstra controller is configured."
          icon={<BlueprintIcon />}
        />
      ) : (
        <>
          <section className="grid gap-4 sm:grid-cols-3">
            <StatCard label="Blueprints" value={blueprints.length} icon={<BlueprintIcon />} />
            <StatCard label="Active" value={activeCount} icon={<TopologyIcon />} tone="good" />
            <StatCard
              label="Active workspace"
              value={selected?.label ?? "None"}
              hint={selected ? `Status: ${selected.status}` : "Select a blueprint"}
              icon={<DevicesIcon />}
            />
          </section>

          <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
            <SearchInput value={search} onChange={setSearch} placeholder="Search blueprints…" className="w-full sm:max-w-sm" />
            <p className="text-xs text-slate-500">Select a blueprint to make it the active context across the workspace.</p>
          </div>

          {filtered.length === 0 ? (
            <EmptyState title="No blueprints found" message="Create your first blueprint or adjust the search filter." icon={<BlueprintIcon />} />
          ) : (
            <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
              {filtered.map((blueprint) => {
                const isActive = selected?.id === blueprint.id;
                return (
                  <article
                    key={blueprint.id}
                    className={`panel flex flex-col p-5 transition ${isActive ? "border-accent/30 ring-1 ring-accent/20" : ""}`}
                  >
                    <div className="flex items-start justify-between gap-3">
                      <div className="min-w-0">
                        <div className="flex items-center gap-2">
                          <h2 className="truncate text-base font-semibold text-white">{blueprint.label}</h2>
                          {isActive ? <span className="badge border-accent/30 bg-accent/10 text-accent-soft">Active</span> : null}
                        </div>
                        <p className="mt-1 truncate font-mono text-[10px] text-slate-600">{blueprint.id}</p>
                      </div>
                      <StatusPill status={blueprint.status} />
                    </div>

                    <div className="mt-4 grid grid-cols-2 gap-2 text-xs">
                      <div className="rounded-lg border border-white/5 bg-noc-950/50 p-2.5">
                        <p className="text-slate-500">Devices</p>
                        <p className="mt-0.5 text-sm font-semibold text-slate-200">{blueprint.device_count ?? "—"}</p>
                      </div>
                      <div className="rounded-lg border border-white/5 bg-noc-950/50 p-2.5">
                        <p className="text-slate-500">Anomalies</p>
                        <p className="mt-0.5 text-sm font-semibold text-slate-200">{blueprint.anomaly_count ?? "—"}</p>
                      </div>
                    </div>

                    <div className="mt-4 flex flex-wrap gap-2 border-t border-white/5 pt-4">
                      <button type="button" className="btn-primary px-3 py-1.5 text-xs" onClick={() => { selectBlueprint(blueprint.id); navigate(`/blueprints/${blueprint.id}`); }}>
                        Open workspace
                      </button>
                      <button type="button" className="btn-secondary px-3 py-1.5 text-xs" onClick={() => selectBlueprint(blueprint.id)} disabled={isActive}>
                        {isActive ? "Selected" : "Set active"}
                      </button>
                      <button type="button" className="btn-ghost px-3 py-1.5 text-xs text-rose-300" onClick={() => setDeleteTarget(blueprint)}>
                        Delete
                      </button>
                    </div>
                  </article>
                );
              })}
            </div>
          )}
        </>
      )}

      <Modal
        open={createOpen}
        title="Create blueprint"
        onClose={() => { setCreateOpen(false); setFormError(null); }}
        footer={
          <>
            <button type="button" className="btn-secondary" onClick={() => setCreateOpen(false)}>Cancel</button>
            <button type="submit" form="blueprint-form" className="btn-primary" disabled={busy || !confirm || !name.trim()}>
              {busy ? "Creating…" : "Create blueprint"}
            </button>
          </>
        }
      >
        <form id="blueprint-form" onSubmit={submitCreate} className="space-y-4">
          {formError ? <ErrorBanner message={formError} /> : null}
          <div>
            <label className="label" htmlFor="blueprint-name">Blueprint name</label>
            <input id="blueprint-name" className="input" value={name} onChange={(event) => setName(event.target.value)} required />
          </div>
          <div>
            <label className="label" htmlFor="blueprint-kind">Blueprint type</label>
            <select id="blueprint-kind" className="input" value={kind} onChange={(event) => setKind(event.target.value as "freeform" | "datacenter")}>
              <option value="freeform">Freeform</option>
              <option value="datacenter">Datacenter</option>
            </select>
          </div>
          {kind === "datacenter" ? (
            <div>
              <label className="label" htmlFor="blueprint-template">Template ID</label>
              <input id="blueprint-template" className="input" value={templateId} onChange={(event) => setTemplateId(event.target.value)} placeholder="Apstra datacenter template ID" required />
              <p className="mt-1.5 text-[11px] text-slate-500">The current MCP integration does not list datacenter templates, so enter the template ID explicitly.</p>
            </div>
          ) : null}
          <label className="flex items-start gap-3 rounded-lg border border-amber-400/20 bg-amber-400/5 px-3 py-2.5 text-xs text-amber-100">
            <input type="checkbox" className="mt-0.5 h-4 w-4 rounded border-amber-300/30 bg-noc-950 text-amber-400" checked={confirm} onChange={(event) => setConfirm(event.target.checked)} />
            I confirm this will create a new Apstra blueprint.
          </label>
        </form>
      </Modal>

      <ConfirmDialog
        open={Boolean(deleteTarget)}
        title="Delete blueprint"
        message={
          <>
            Delete <strong>{deleteTarget?.label}</strong>? This is a destructive Apstra operation and cannot be undone.
          </>
        }
        confirmLabel="Delete blueprint"
        danger
        busy={busy}
        onClose={() => setDeleteTarget(null)}
        onConfirm={submitDelete}
      />
    </div>
  );
}

export function BlueprintWorkspace() {
  const { blueprintId } = useParams();
  const { blueprints, selected, selectBlueprint, loading } = useBlueprints();

  useEffect(() => {
    if (blueprintId && selected?.id !== blueprintId && blueprints.some((item) => item.id === blueprintId)) {
      selectBlueprint(blueprintId);
    }
  }, [blueprintId, blueprints, selected?.id, selectBlueprint]);

  if (loading) return <LoadingBlock />;
  const exists = blueprintId ? blueprints.some((item) => item.id === blueprintId) : true;
  if (blueprintId && !exists) {
    return (
      <EmptyState
        title="Blueprint not found"
        message="This blueprint is not available in the current Apstra connection or has been deleted."
        icon={<BlueprintIcon />}
        action={<Link to="/blueprints" className="btn-primary">Back to blueprints</Link>}
      />
    );
  }
  if (blueprintId && selected?.id !== blueprintId) {
    return <LoadingBlock label="Switching blueprint context…" />;
  }

  return (
    <BlueprintGuard>
      <WorkspaceInner />
    </BlueprintGuard>
  );
}

function WorkspaceInner() {
  const { selected } = useBlueprints();
  const [detail, setDetail] = useState<Awaited<ReturnType<typeof networkApi.blueprint>> | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!selected) return;
    setLoading(true);
    setError(null);
    networkApi.blueprint(selected.id)
      .then(setDetail)
      .catch((err) => setError(err instanceof Error ? err.message : "Unable to load blueprint."))
      .finally(() => setLoading(false));
  }, [selected?.id]);

  if (!selected) return null;
  if (loading) return <LoadingBlock />;
  if (error) return <ErrorBanner message={error} />;

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Blueprint workspace"
        title={selected.label}
        subtitle={`Status ${selected.status} · ${detail?.counts.devices ?? 0} devices · ${detail?.counts.anomalies ?? 0} anomalies`}
        actions={<Link to="/blueprints" className="btn-secondary">All blueprints</Link>}
      />
      {detail?.warnings?.length ? <WarningBanner messages={detail.warnings} /> : null}
      <section className="grid gap-4 sm:grid-cols-3">
        <StatCard label="Devices" value={detail?.counts.devices ?? 0} hint={`${detail?.counts.connected ?? 0} connected`} icon={<DevicesIcon />} />
        <StatCard label="Anomalies" value={detail?.counts.anomalies ?? 0} icon={<TopologyIcon />} tone={(detail?.counts.anomalies ?? 0) > 0 ? "warn" : "default"} />
        <StatCard label="Blueprint status" value={<StatusPill status={selected.status} />} icon={<BlueprintIcon />} />
      </section>
      <section className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
        {[
          { to: "/topology", label: "Open topology" },
          { to: "/devices", label: "Device inventory" },
          { to: "/anomalies", label: "Anomaly monitoring" },
          { to: "/deployment", label: "Deployment center" },
        ].map((link) => (
          <Link key={link.to} to={link.to} className="panel p-4 text-sm font-medium text-slate-200 transition hover:border-accent/30 hover:text-accent-soft">
            {link.label}
          </Link>
        ))}
      </section>
      <div className="panel">
        <div className="panel-header">
          <h2 className="text-sm font-semibold text-white">Deployment history</h2>
        </div>
        <div className="divide-y divide-white/5">
          {detail?.deployment_history?.length ? detail.deployment_history.map((item) => (
            <div key={item.id} className="flex items-center justify-between gap-3 px-5 py-3 text-sm">
              <div>
                <p className="text-slate-200">{item.description || "Deployment"}</p>
                <p className="text-xs text-slate-500">{item.username || "system"} · staging v{item.staging_version ?? "—"}</p>
              </div>
              <StatusPill status={item.success ? "success" : "failed"} />
            </div>
          )) : <p className="px-5 py-8 text-center text-sm text-slate-500">No deployment history recorded.</p>}
        </div>
      </div>
    </div>
  );
}

import { useCallback, useEffect, useState } from "react";
import { ApiError } from "../../api/client";
import { configurationApi, type ResourceItem } from "../../api/network";
import { useAuth } from "../../auth/AuthContext";
import { useBlueprints } from "../../context/BlueprintContext";
import { Modal } from "../../components/Modal";
import {
  BlueprintGuard,
  ConfirmDialog,
  DetailDrawer,
  EmptyState,
  ErrorBanner,
  JsonViewer,
  LoadingBlock,
  PageHeader,
  SearchInput,
  StatCard,
  WarningBanner,
} from "../../components/ui";
import { PlusIcon, ResourceIcon } from "../../components/icons";

export function ResourceGroups() {
  return <BlueprintGuard><GroupsInner /></BlueprintGuard>;
}

function GroupsInner() {
  const { selected } = useBlueprints();
  const { hasPermission } = useAuth();
  const canWrite = hasPermission("tools.write");
  const [items, setItems] = useState<ResourceItem[]>([]);
  const [warnings, setWarnings] = useState<string[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [search, setSearch] = useState("");
  const [detail, setDetail] = useState<ResourceItem | null>(null);
  const [createOpen, setCreateOpen] = useState(false);
  const [deleteTarget, setDeleteTarget] = useState<ResourceItem | null>(null);
  const [label, setLabel] = useState("");
  const [parentLabel, setParentLabel] = useState("");
  const [data, setData] = useState("");
  const [confirm, setConfirm] = useState(false);
  const [busy, setBusy] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const load = useCallback(async () => {
    if (!selected) return;
    setLoading(true);
    setError(null);
    try {
      const response = await configurationApi.resourceGroups(selected.id);
      setItems(response.items);
      setWarnings(response.warnings ?? []);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to load resource groups.");
    } finally {
      setLoading(false);
    }
  }, [selected?.id]);

  useEffect(() => { load(); }, [load]);

  const filtered = items.filter((item) => `${item.label} ${item.id}`.toLowerCase().includes(search.toLowerCase()));

  const submitCreate = async (event: React.FormEvent) => {
    event.preventDefault();
    if (!selected) return;
    setBusy(true);
    setFormError(null);
    try {
      const body: Record<string, unknown> = { label, parent_label: parentLabel || null };
      if (data.trim()) body.data = JSON.parse(data);
      await configurationApi.createResourceGroup(selected.id, body);
      setCreateOpen(false);
      setLabel("");
      setParentLabel("");
      setData("");
      setConfirm(false);
      setNotice("Resource group creation requested.");
      await load();
    } catch (err) {
      setFormError(err instanceof ApiError ? err.message : "Unable to create resource group. Verify JSON payload.");
    } finally {
      setBusy(false);
    }
  };

  const submitDelete = async () => {
    if (!selected || !deleteTarget) return;
    setBusy(true);
    setFormError(null);
    try {
      await configurationApi.deleteResourceGroup(selected.id, { group_id: deleteTarget.id, label: deleteTarget.label });
      setDeleteTarget(null);
      setNotice("Resource group deletion requested.");
      await load();
    } catch (err) {
      setFormError(err instanceof ApiError ? err.message : "Unable to delete resource group.");
    } finally {
      setBusy(false);
    }
  };

  if (!selected) return null;

  return (
    <div className="space-y-5">
      <PageHeader
        eyebrow="Configuration"
        title="Resource Groups"
        subtitle={`Hierarchical resource groups in ${selected.label}, such as underlay, overlay, VLAN, and VRF groups.`}
        actions={
          <>
            <button type="button" className="btn-secondary" onClick={load}>Refresh</button>
            {canWrite ? <button type="button" className="btn-primary" onClick={() => { setCreateOpen(true); setFormError(null); }}><PlusIcon className="h-4 w-4" /> New group</button> : null}
          </>
        }
      />
      {error ? <ErrorBanner message={error} onRetry={load} /> : null}
      {notice ? <div className="rounded-lg border border-emerald-400/25 bg-emerald-400/10 px-4 py-3 text-sm text-emerald-200">{notice}</div> : null}
      <WarningBanner messages={warnings} />
      <div className="grid gap-4 sm:grid-cols-3">
        <StatCard label="Resource groups" value={items.length} icon={<ResourceIcon />} />
        <StatCard label="Blueprint" value={selected.label} />
        <StatCard label="Warnings" value={warnings.length} tone={warnings.length ? "warn" : "default"} />
      </div>
      <SearchInput value={search} onChange={setSearch} placeholder="Search groups…" className="w-full sm:max-w-md" />
      {loading ? <LoadingBlock label="Loading resource groups…" /> : filtered.length === 0 ? (
        <EmptyState title="No resource groups" message="No resource groups matched this blueprint." icon={<ResourceIcon />} />
      ) : (
        <div className="panel overflow-hidden">
          <div className="overflow-x-auto">
            <table className="min-w-full text-sm">
              <thead className="table-head"><tr><th className="px-5 py-3">Group</th><th className="px-5 py-3">ID</th><th className="px-5 py-3">Status</th><th className="px-5 py-3 text-right">Actions</th></tr></thead>
              <tbody className="divide-y divide-white/5">
                {filtered.map((item) => (
                  <tr key={item.id || item.label}>
                    <td className="px-5 py-3 font-medium text-slate-100">{item.label}</td>
                    <td className="px-5 py-3 font-mono text-[11px] text-slate-500">{item.id || "—"}</td>
                    <td className="px-5 py-3 text-xs text-slate-400">{item.status || "—"}</td>
                    <td className="px-5 py-3">
                      <div className="flex justify-end gap-2">
                        <button type="button" className="text-xs text-accent-soft hover:text-accent" onClick={() => setDetail(item)}>Inspect</button>
                        {canWrite ? <button type="button" className="text-xs text-rose-300 hover:text-rose-200" onClick={() => setDeleteTarget(item)}>Delete</button> : null}
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      <DetailDrawer open={Boolean(detail)} title={detail?.label || "Resource group"} subtitle={detail?.id} onClose={() => setDetail(null)}>
        {detail ? <JsonViewer value={detail.raw} /> : null}
      </DetailDrawer>

      <Modal
        open={createOpen}
        title="Create resource group"
        onClose={() => setCreateOpen(false)}
        footer={
          <>
            <button type="button" className="btn-secondary" onClick={() => setCreateOpen(false)}>Cancel</button>
            <button type="submit" form="group-form" className="btn-primary" disabled={busy || !confirm || !label.trim()}>Create group</button>
          </>
        }
      >
        <form id="group-form" onSubmit={submitCreate} className="space-y-4">
          {formError ? <ErrorBanner message={formError} /> : null}
          <div><label className="label" htmlFor="group-label">Group label</label><input id="group-label" className="input" value={label} onChange={(e) => setLabel(e.target.value)} required /></div>
          <div>
            <label className="label" htmlFor="group-parent">Parent group label</label>
            <input id="group-parent" className="input" value={parentLabel} onChange={(e) => setParentLabel(e.target.value)} placeholder="e.g. vlans, vrfs, underlay, overlay" />
          </div>
          <div><label className="label" htmlFor="group-data">Group data (JSON object)</label><textarea id="group-data" className="input min-h-[100px] font-mono text-xs" value={data} onChange={(e) => setData(e.target.value)} placeholder="{}" /></div>
          <label className="flex items-start gap-3 rounded-lg border border-amber-400/20 bg-amber-400/5 px-3 py-2.5 text-xs text-amber-100">
            <input type="checkbox" className="mt-0.5 h-4 w-4 rounded border-amber-300/30 bg-noc-950 text-amber-400" checked={confirm} onChange={(e) => setConfirm(e.target.checked)} />
            I confirm this will create a resource group in the blueprint.
          </label>
        </form>
      </Modal>

      <ConfirmDialog open={Boolean(deleteTarget)} title="Delete resource group" message={<>Delete <strong>{deleteTarget?.label}</strong>? Resources in this group may be affected.</>} confirmLabel="Delete group" danger busy={busy} onClose={() => setDeleteTarget(null)} onConfirm={submitDelete} />
    </div>
  );
}

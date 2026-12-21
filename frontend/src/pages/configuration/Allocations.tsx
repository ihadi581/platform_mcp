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
  Tabs,
  WarningBanner,
} from "../../components/ui";
import { PlusIcon, ResourceIcon } from "../../components/icons";

const TABS = [{ id: "allocations", label: "Allocations" }, { id: "resources", label: "Allocated Resources" }];

export function Allocations() {
  return <BlueprintGuard><AllocationsInner /></BlueprintGuard>;
}

function AllocationsInner() {
  const { selected } = useBlueprints();
  const { hasPermission } = useAuth();
  const canWrite = hasPermission("tools.write");
  const [tab, setTab] = useState("allocations");
  const [items, setItems] = useState<ResourceItem[]>([]);
  const [resources, setResources] = useState<ResourceItem[]>([]);
  const [warnings, setWarnings] = useState<string[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [search, setSearch] = useState("");
  const [detail, setDetail] = useState<ResourceItem | null>(null);
  const [createOpen, setCreateOpen] = useState(false);
  const [deleteTarget, setDeleteTarget] = useState<ResourceItem | null>(null);
  const [resourceType, setResourceType] = useState<"ip" | "asn" | "integer">("integer");
  const [groupName, setGroupName] = useState("");
  const [poolIds, setPoolIds] = useState("");
  const [confirm, setConfirm] = useState(false);
  const [filterType, setFilterType] = useState("integer");
  const [filterGroup, setFilterGroup] = useState("");
  const [filterLabel, setFilterLabel] = useState("");
  const [busy, setBusy] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const load = useCallback(async () => {
    if (!selected) return;
    setLoading(true);
    setError(null);
    try {
      if (tab === "allocations") {
        const response = await configurationApi.allocations(selected.id);
        setItems(response.items);
        setWarnings(response.warnings ?? []);
      } else {
        const response = await configurationApi.allocatedResources(selected.id, {
          resource_type: filterType,
          group_id: filterGroup,
          label: filterLabel,
        });
        setResources(response.items);
        setWarnings(response.warnings ?? []);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to load allocations.");
    } finally {
      setLoading(false);
    }
  }, [selected?.id, tab, filterType, filterGroup, filterLabel]);

  useEffect(() => { load(); }, [load]);

  const visible = tab === "allocations" ? items : resources;
  const filtered = visible.filter((item) => `${item.label} ${item.id}`.toLowerCase().includes(search.toLowerCase()));

  const submitCreate = async (event: React.FormEvent) => {
    event.preventDefault();
    if (!selected) return;
    setBusy(true);
    setFormError(null);
    try {
      await configurationApi.createAllocation(selected.id, {
        resource_type: resourceType,
        manual_group_name: groupName,
        pool_ids: poolIds ? poolIds.split(",").map((id) => id.trim()).filter(Boolean) : null,
      });
      setCreateOpen(false);
      setGroupName("");
      setPoolIds("");
      setConfirm(false);
      setNotice("Resource allocation creation requested.");
      await load();
    } catch (err) {
      setFormError(err instanceof ApiError ? err.message : "Unable to create allocation.");
    } finally {
      setBusy(false);
    }
  };

  const submitDelete = async () => {
    if (!selected || !deleteTarget) return;
    setBusy(true);
    setFormError(null);
    try {
      const raw = deleteTarget.raw as Record<string, unknown>;
      await configurationApi.deleteAllocation(selected.id, {
        resource_type: (raw.resource_type as string) || resourceType,
        manual_group_name: (raw.group_name as string) || (raw.manual_group_name as string) || deleteTarget.label,
      });
      setDeleteTarget(null);
      setNotice("Resource allocation deletion requested.");
      await load();
    } catch (err) {
      setFormError(err instanceof ApiError ? err.message : "Unable to delete allocation.");
    } finally {
      setBusy(false);
    }
  };

  if (!selected) return null;

  return (
    <div className="space-y-5">
      <PageHeader
        eyebrow="Configuration"
        title="Resource Allocations"
        subtitle={`Blueprint resource allocations and allocated resources for ${selected.label}.`}
        actions={
          <>
            <button type="button" className="btn-secondary" onClick={load}>Refresh</button>
            {canWrite ? <button type="button" className="btn-primary" onClick={() => { setCreateOpen(true); setFormError(null); }}><PlusIcon className="h-4 w-4" /> New allocation</button> : null}
          </>
        }
      />
      {error ? <ErrorBanner message={error} onRetry={load} /> : null}
      {notice ? <div className="rounded-lg border border-emerald-400/25 bg-emerald-400/10 px-4 py-3 text-sm text-emerald-200">{notice}</div> : null}
      <WarningBanner messages={warnings} />
      <div className="grid gap-4 sm:grid-cols-3">
        <StatCard label={tab === "allocations" ? "Allocations" : "Allocated resources"} value={visible.length} icon={<ResourceIcon />} />
        <StatCard label="Blueprint" value={selected.label} />
        <StatCard label="Warnings" value={warnings.length} tone={warnings.length ? "warn" : "default"} />
      </div>
      <div className="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
        <Tabs tabs={TABS} active={tab} onChange={setTab} />
        <div className="flex flex-wrap gap-2">
          <SearchInput value={search} onChange={setSearch} placeholder="Search resources…" className="w-full sm:w-64" />
          {tab === "resources" ? (
            <>
              <select className="input w-auto" value={filterType} onChange={(e) => setFilterType(e.target.value)} aria-label="Resource type">
                <option value="integer">integer</option><option value="ip">ip</option><option value="asn">asn</option>
              </select>
              <input className="input w-auto" value={filterGroup} onChange={(e) => setFilterGroup(e.target.value)} placeholder="Group ID" />
              <input className="input w-auto" value={filterLabel} onChange={(e) => setFilterLabel(e.target.value)} placeholder="Label" />
            </>
          ) : null}
        </div>
      </div>
      {loading ? <LoadingBlock label="Loading allocations…" /> : filtered.length === 0 ? (
        <EmptyState title="No allocations" message="No resource allocations or allocated resources matched the current filters." icon={<ResourceIcon />} />
      ) : (
        <div className="panel overflow-hidden">
          <div className="overflow-x-auto">
            <table className="min-w-full text-sm">
              <thead className="table-head"><tr><th className="px-5 py-3">Label</th><th className="px-5 py-3">ID</th><th className="px-5 py-3">Status</th><th className="px-5 py-3 text-right">Actions</th></tr></thead>
              <tbody className="divide-y divide-white/5">
                {filtered.map((item) => (
                  <tr key={item.id || item.label}>
                    <td className="px-5 py-3 font-medium text-slate-100">{item.label}</td>
                    <td className="px-5 py-3 font-mono text-[11px] text-slate-500">{item.id || "—"}</td>
                    <td className="px-5 py-3 text-xs text-slate-400">{item.status || "—"}</td>
                    <td className="px-5 py-3">
                      <div className="flex justify-end gap-2">
                        <button type="button" className="text-xs text-accent-soft hover:text-accent" onClick={() => setDetail(item)}>Inspect</button>
                        {canWrite && tab === "allocations" ? <button type="button" className="text-xs text-rose-300 hover:text-rose-200" onClick={() => setDeleteTarget(item)}>Delete</button> : null}
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      <DetailDrawer open={Boolean(detail)} title={detail?.label || "Resource"} subtitle={detail?.id} onClose={() => setDetail(null)}>
        {detail ? <JsonViewer value={detail.raw} /> : null}
      </DetailDrawer>

      <Modal
        open={createOpen}
        title="Create resource allocation"
        onClose={() => setCreateOpen(false)}
        footer={
          <>
            <button type="button" className="btn-secondary" onClick={() => setCreateOpen(false)}>Cancel</button>
            <button type="submit" form="allocation-form" className="btn-primary" disabled={busy || !confirm || !groupName.trim()}>Create allocation</button>
          </>
        }
      >
        <form id="allocation-form" onSubmit={submitCreate} className="space-y-4">
          {formError ? <ErrorBanner message={formError} /> : null}
          <div>
            <label className="label" htmlFor="alloc-type">Resource type</label>
            <select id="alloc-type" className="input" value={resourceType} onChange={(e) => setResourceType(e.target.value as "ip" | "asn" | "integer")}>
              <option value="integer">integer</option><option value="ip">ip</option><option value="asn">asn</option>
            </select>
          </div>
          <div><label className="label" htmlFor="alloc-group">Manual group name</label><input id="alloc-group" className="input" value={groupName} onChange={(e) => setGroupName(e.target.value)} required /></div>
          <div><label className="label" htmlFor="alloc-pools">Pool IDs (comma separated)</label><input id="alloc-pools" className="input" value={poolIds} onChange={(e) => setPoolIds(e.target.value)} /></div>
          <label className="flex items-start gap-3 rounded-lg border border-amber-400/20 bg-amber-400/5 px-3 py-2.5 text-xs text-amber-100">
            <input type="checkbox" className="mt-0.5 h-4 w-4 rounded border-amber-300/30 bg-noc-950 text-amber-400" checked={confirm} onChange={(e) => setConfirm(e.target.checked)} />
            I confirm this will create a resource allocation in the blueprint.
          </label>
        </form>
      </Modal>

      <ConfirmDialog open={Boolean(deleteTarget)} title="Delete allocation" message={<>Delete allocation <strong>{deleteTarget?.label}</strong>?</>} confirmLabel="Delete allocation" danger busy={busy} onClose={() => setDeleteTarget(null)} onConfirm={submitDelete} />
    </div>
  );
}

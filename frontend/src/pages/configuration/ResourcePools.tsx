import { useCallback, useEffect, useState } from "react";
import { ApiError } from "../../api/client";
import { configurationApi, type ResourceItem } from "../../api/network";
import { useAuth } from "../../auth/AuthContext";
import { Modal } from "../../components/Modal";
import {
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

const POOL_TABS = [
  { id: "asn-pools", label: "ASN Pools" },
  { id: "ip-pools", label: "IP Pools" },
  { id: "integer-pools", label: "Integer Pools" },
];

export function ResourcePools() {
  const { hasPermission } = useAuth();
  const canWrite = hasPermission("tools.write");
  const [poolType, setPoolType] = useState("asn-pools");
  const [items, setItems] = useState<ResourceItem[]>([]);
  const [warnings, setWarnings] = useState<string[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [search, setSearch] = useState("");
  const [detail, setDetail] = useState<ResourceItem | null>(null);
  const [createOpen, setCreateOpen] = useState(false);
  const [deleteOpen, setDeleteOpen] = useState(false);
  const [name, setName] = useState("");
  const [ranges, setRanges] = useState("");
  const [subnets, setSubnets] = useState("");
  const [tags, setTags] = useState("");
  const [confirm, setConfirm] = useState(false);
  const [busy, setBusy] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await configurationApi.resourcePools(poolType);
      setItems(data.items);
      setWarnings(data.warnings ?? []);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to load resource pools.");
    } finally {
      setLoading(false);
    }
  }, [poolType]);

  useEffect(() => { load(); }, [load]);

  const filtered = items.filter((item) => `${item.label} ${item.id}`.toLowerCase().includes(search.toLowerCase()));

  const submitCreate = async (event: React.FormEvent) => {
    event.preventDefault();
    setBusy(true);
    setFormError(null);
    try {
      const body: Record<string, unknown> = { display_name: name };
      if (ranges.trim()) body.ranges = JSON.parse(ranges);
      if (subnets.trim()) body.subnets = JSON.parse(subnets);
      if (tags.trim()) body.tags = tags.split(",").map((tag) => tag.trim()).filter(Boolean);
      await configurationApi.createResourcePool(poolType, body);
      setCreateOpen(false);
      setName("");
      setRanges("");
      setSubnets("");
      setTags("");
      setConfirm(false);
      setNotice("Resource pool creation requested.");
      await load();
    } catch (err) {
      setFormError(err instanceof ApiError ? err.message : "Unable to create resource pool. Verify JSON payloads.");
    } finally {
      setBusy(false);
    }
  };

  const submitDelete = async () => {
    setBusy(true);
    setFormError(null);
    try {
      await configurationApi.deleteResourcePool(poolType);
      setDeleteOpen(false);
      setNotice("Resource pool deletion requested.");
      await load();
    } catch (err) {
      setFormError(err instanceof ApiError ? err.message : "Unable to delete resource pools.");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="space-y-5">
      <PageHeader
        eyebrow="Configuration"
        title="Resource Pools"
        subtitle="Global ASN, IP, and integer pools used by blueprint resource allocations."
        actions={
          <>
            <button type="button" className="btn-secondary" onClick={load}>Refresh</button>
            {canWrite ? <button type="button" className="btn-primary" onClick={() => { setCreateOpen(true); setFormError(null); }}><PlusIcon className="h-4 w-4" /> New pool</button> : null}
          </>
        }
      />
      {error ? <ErrorBanner message={error} onRetry={load} /> : null}
      {notice ? <div className="rounded-lg border border-emerald-400/25 bg-emerald-400/10 px-4 py-3 text-sm text-emerald-200">{notice}</div> : null}
      <WarningBanner messages={warnings} />
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <Tabs tabs={POOL_TABS} active={poolType} onChange={setPoolType} />
        <SearchInput value={search} onChange={setSearch} placeholder="Search pools…" className="w-full sm:w-72" />
      </div>
      <div className="grid gap-4 sm:grid-cols-3">
        <StatCard label="Pools in scope" value={items.length} icon={<ResourceIcon />} />
        <StatCard label="Pool type" value={poolType.replace("-pools", "").toUpperCase()} />
        <StatCard label="Warnings" value={warnings.length} tone={warnings.length ? "warn" : "default"} />
      </div>
      {loading ? <LoadingBlock label="Loading resource pools…" /> : filtered.length === 0 ? (
        <EmptyState title="No resource pools" message="No pools were returned for this resource type." icon={<ResourceIcon />} />
      ) : (
        <div className="panel overflow-hidden">
          <div className="overflow-x-auto">
            <table className="min-w-full text-sm">
              <thead className="table-head"><tr><th className="px-5 py-3">Pool</th><th className="px-5 py-3">ID</th><th className="px-5 py-3">Status</th><th className="px-5 py-3 text-right">Details</th></tr></thead>
              <tbody className="divide-y divide-white/5">
                {filtered.map((item) => (
                  <tr key={item.id || item.label} className="hover:bg-white/[0.02]">
                    <td className="px-5 py-3 font-medium text-slate-100">{item.label}</td>
                    <td className="px-5 py-3 font-mono text-[11px] text-slate-500">{item.id || "—"}</td>
                    <td className="px-5 py-3 text-xs text-slate-400">{item.status || "—"}</td>
                    <td className="px-5 py-3 text-right"><button type="button" className="text-xs text-accent-soft hover:text-accent" onClick={() => setDetail(item)}>Inspect</button></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {canWrite ? (
            <div className="flex items-center justify-between gap-3 border-t border-white/10 px-5 py-3">
              <p className="text-[11px] text-slate-500">The current MCP delete operation removes pools by type and does not accept a pool ID.</p>
              <button type="button" className="text-xs text-rose-300 hover:text-rose-200" onClick={() => { setDeleteOpen(true); setFormError(null); }}>Delete pools of this type</button>
            </div>
          ) : null}
        </div>
      )}

      <DetailDrawer open={Boolean(detail)} title={detail?.label || "Resource pool"} subtitle={detail?.id} onClose={() => setDetail(null)}>
        {detail ? <JsonViewer value={detail.raw} /> : null}
      </DetailDrawer>

      <Modal
        open={createOpen}
        title={`Create ${poolType.replace("-pools", "")} pool`}
        onClose={() => setCreateOpen(false)}
        footer={
          <>
            <button type="button" className="btn-secondary" onClick={() => setCreateOpen(false)}>Cancel</button>
            <button type="submit" form="pool-form" className="btn-primary" disabled={busy || !confirm || !name.trim()}>Create pool</button>
          </>
        }
      >
        <form id="pool-form" onSubmit={submitCreate} className="space-y-4">
          {formError ? <ErrorBanner message={formError} /> : null}
          <div>
            <label className="label" htmlFor="pool-name">Display name</label>
            <input id="pool-name" className="input" value={name} onChange={(event) => setName(event.target.value)} required />
          </div>
          {poolType !== "ip-pools" ? (
            <div>
              <label className="label" htmlFor="pool-ranges">Ranges (JSON array)</label>
              <textarea id="pool-ranges" className="input min-h-[80px] font-mono text-xs" value={ranges} onChange={(event) => setRanges(event.target.value)} placeholder='[{"first":"65000","last":"65099"}]' />
            </div>
          ) : null}
          {poolType === "ip-pools" ? (
            <div>
              <label className="label" htmlFor="pool-subnets">Subnets (JSON array)</label>
              <textarea id="pool-subnets" className="input min-h-[80px] font-mono text-xs" value={subnets} onChange={(event) => setSubnets(event.target.value)} placeholder='[{"network":"192.0.2.0/24"}]' />
            </div>
          ) : null}
          <div>
            <label className="label" htmlFor="pool-tags">Tags (comma separated)</label>
            <input id="pool-tags" className="input" value={tags} onChange={(event) => setTags(event.target.value)} />
          </div>
          <label className="flex items-start gap-3 rounded-lg border border-amber-400/20 bg-amber-400/5 px-3 py-2.5 text-xs text-amber-100">
            <input type="checkbox" className="mt-0.5 h-4 w-4 rounded border-amber-300/30 bg-noc-950 text-amber-400" checked={confirm} onChange={(event) => setConfirm(event.target.checked)} />
            I confirm this will create a global resource pool.
          </label>
        </form>
      </Modal>

      <ConfirmDialog
        open={deleteOpen}
        title="Delete resource pools"
        message={<>Delete pools for type <strong>{poolType}</strong>? The MCP operation deletes by type and may remove more than one pool. This cannot be undone.</>}
        confirmLabel="Delete pools"
        danger
        busy={busy}
        onClose={() => setDeleteOpen(false)}
        onConfirm={submitDelete}
      />
    </div>
  );
}

import { useCallback, useEffect, useMemo, useState } from "react";
import { ApiError } from "../api/client";
import { networkApi, type Device, type ResourceItem } from "../api/network";
import { useAuth } from "../auth/AuthContext";
import { useBlueprints } from "../context/BlueprintContext";
import { Modal } from "../components/Modal";
import { PasswordInput } from "../components/PasswordInput";
import {
  BlueprintGuard,
  DetailDrawer,
  EmptyState,
  ErrorBanner,
  JsonViewer,
  LoadingBlock,
  PageHeader,
  SearchInput,
  StatCard,
  StatusPill,
  WarningBanner,
} from "../components/ui";
import { DevicesIcon } from "../components/icons";

export function Devices() {
  return (
    <BlueprintGuard>
      <DevicesInner />
    </BlueprintGuard>
  );
}

function DevicesInner() {
  const { selected } = useBlueprints();
  const { hasPermission } = useAuth();
  const canOnboard = hasPermission("tools.onboard");
  const canWrite = hasPermission("tools.write");
  const [devices, setDevices] = useState<Device[]>([]);
  const [warnings, setWarnings] = useState<string[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [search, setSearch] = useState("");
  const [role, setRole] = useState("");
  const [status, setStatus] = useState("");
  const [detail, setDetail] = useState<Device | null>(null);
  const [onboardOpen, setOnboardOpen] = useState(false);
  const [profilesOpen, setProfilesOpen] = useState(false);
  const [profiles, setProfiles] = useState<ResourceItem[]>([]);
  const [profileMode, setProfileMode] = useState<"import" | "assign">("import");
  const [profileId, setProfileId] = useState("");
  const [nodeId, setNodeId] = useState("");
  const [form, setForm] = useState({
    management_ip: "",
    username: "",
    password: "",
    agent_type: "offbox",
    platform: "junos",
    install: "install",
  });
  const [confirm, setConfirm] = useState(false);
  const [busy, setBusy] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const load = useCallback(() => {
    if (!selected) return;
    setLoading(true);
    setError(null);
    networkApi.devices(selected.id)
      .then((data) => {
        setDevices(data.items);
        setWarnings(data.warnings ?? []);
      })
      .catch((err) => setError(err instanceof Error ? err.message : "Unable to load devices."))
      .finally(() => setLoading(false));
  }, [selected?.id]);

  useEffect(load, [load]);

  const roles = useMemo(() => Array.from(new Set(devices.map((device) => device.role).filter(Boolean))) as string[], [devices]);
  const statuses = useMemo(() => Array.from(new Set(devices.map((device) => device.status).filter(Boolean))), [devices]);

  const filtered = useMemo(
    () =>
      devices.filter((device) => {
        if (role && (device.role || "") !== role) return false;
        if (status && device.status !== status) return false;
        if (search && !`${device.hostname} ${device.management_ip} ${device.role} ${device.model}`.toLowerCase().includes(search.toLowerCase())) return false;
        return true;
      }),
    [devices, role, status, search],
  );

  const openProfiles = async (mode: "import" | "assign") => {
    setProfileMode(mode);
    setProfilesOpen(true);
    setFormError(null);
    if (!profiles.length) {
      try {
        const data = await networkApi.deviceProfiles();
        setProfiles(data.items);
      } catch (err) {
        setFormError(err instanceof Error ? err.message : "Unable to load device profiles.");
      }
    }
  };

  const submitOnboard = async (event: React.FormEvent) => {
    event.preventDefault();
    if (!selected) return;
    setBusy(true);
    setFormError(null);
    try {
      await networkApi.onboard(selected.id, form);
      setOnboardOpen(false);
      setForm({ management_ip: "", username: "", password: "", agent_type: "offbox", platform: "junos", install: "install" });
      setConfirm(false);
      setNotice("Device onboarding requested. The system agent operation was submitted.");
      load();
    } catch (err) {
      setFormError(err instanceof ApiError ? err.message : "Unable to onboard device.");
    } finally {
      setBusy(false);
    }
  };

  const submitProfile = async (event: React.FormEvent) => {
    event.preventDefault();
    if (!selected) return;
    setBusy(true);
    setFormError(null);
    try {
      if (profileMode === "import") {
        await networkApi.importProfile(selected.id, { device_profile_id: profileId });
      } else {
        await networkApi.assignProfile(selected.id, { node_id: nodeId, device_profile_id: profileId });
      }
      setProfilesOpen(false);
      setNotice(`Device profile ${profileMode} requested.`);
      load();
    } catch (err) {
      setFormError(err instanceof ApiError ? err.message : "Unable to update device profile.");
    } finally {
      setBusy(false);
    }
  };

  if (!selected) return null;

  return (
    <div className="space-y-5">
      <PageHeader
        eyebrow="Inventory"
        title="Systems / Device Management"
        subtitle={`Managed and generic systems in ${selected.label}. Onboard devices, inspect properties, and manage profiles.`}
        actions={
          <>
            <button type="button" className="btn-secondary" onClick={load}>Refresh</button>
            {canWrite ? <button type="button" className="btn-secondary" onClick={() => openProfiles("import")}>Import profile</button> : null}
            {canWrite ? <button type="button" className="btn-secondary" onClick={() => openProfiles("assign")}>Assign profile</button> : null}
            {canOnboard ? <button type="button" className="btn-primary" onClick={() => { setOnboardOpen(true); setFormError(null); }}>Onboard device</button> : null}
          </>
        }
      />

      {error ? <ErrorBanner message={error} onRetry={load} /> : null}
      {notice ? <div className="rounded-lg border border-emerald-400/25 bg-emerald-400/10 px-4 py-3 text-sm text-emerald-200">{notice}</div> : null}
      <WarningBanner messages={warnings} />

      <div className="grid gap-4 sm:grid-cols-3">
        <StatCard label="Total devices" value={devices.length} icon={<DevicesIcon />} />
        <StatCard label="Connected" value={devices.filter((device) => device.connected).length} tone="good" />
        <StatCard label="Not connected" value={devices.filter((device) => !device.connected).length} tone={devices.some((device) => !device.connected) ? "warn" : "default"} />
      </div>

      <div className="flex flex-col gap-3 sm:flex-row sm:items-center">
        <SearchInput value={search} onChange={setSearch} placeholder="Search hostname, IP, role, model…" className="w-full sm:max-w-md" />
        <select className="input w-auto" value={role} onChange={(e) => setRole(e.target.value)} aria-label="Filter role">
          <option value="">All roles</option>
          {roles.map((value) => <option key={value} value={value}>{value}</option>)}
        </select>
        <select className="input w-auto" value={status} onChange={(e) => setStatus(e.target.value)} aria-label="Filter status">
          <option value="">All statuses</option>
          {statuses.map((value) => <option key={value} value={value}>{value}</option>)}
        </select>
      </div>

      {loading ? <LoadingBlock label="Loading device inventory…" /> : filtered.length === 0 ? (
        <EmptyState title="No devices found" message="No managed or generic systems matched this blueprint and filter set." icon={<DevicesIcon />} />
      ) : (
        <div className="panel overflow-hidden">
          <div className="overflow-x-auto">
            <table className="min-w-full text-sm">
              <thead className="table-head">
                <tr>
                  <th className="px-5 py-3">Hostname</th>
                  <th className="px-5 py-3">Management IP</th>
                  <th className="px-5 py-3">Role</th>
                  <th className="px-5 py-3">Model</th>
                  <th className="px-5 py-3">Status</th>
                  <th className="px-5 py-3">Agent</th>
                  <th className="px-5 py-3 text-right">Details</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-white/5">
                {filtered.map((device) => (
                  <tr key={device.id || device.hostname} className="hover:bg-white/[0.02]">
                    <td className="px-5 py-3">
                      <p className="font-medium text-slate-100">{device.hostname}</p>
                      <p className="font-mono text-[10px] text-slate-600">{device.id || "no system id"}</p>
                    </td>
                    <td className="px-5 py-3 font-mono text-xs text-slate-300">{device.management_ip || "—"}</td>
                    <td className="px-5 py-3 text-xs text-slate-300">{device.role || "—"}</td>
                    <td className="px-5 py-3 text-xs text-slate-400">{device.model || "—"}</td>
                    <td className="px-5 py-3"><StatusPill status={device.status} connected={device.connected} /></td>
                    <td className="px-5 py-3 text-xs text-slate-400">{device.agent_status || device.management_level || "—"}</td>
                    <td className="px-5 py-3 text-right">
                      <button type="button" className="text-xs text-accent-soft hover:text-accent" onClick={() => setDetail(device)}>Inspect</button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      <DetailDrawer open={Boolean(detail)} title={detail?.hostname || "Device"} subtitle={detail?.management_ip || "No management IP"} onClose={() => setDetail(null)}>
        {detail ? (
          <>
            <div className="flex flex-wrap gap-2">
              <StatusPill status={detail.status} connected={detail.connected} />
              {detail.role ? <span className="badge border-white/10 bg-white/5 text-slate-300">{detail.role}</span> : null}
            </div>
            <dl className="space-y-2 text-sm">
              <div className="flex justify-between gap-3"><dt className="text-slate-500">Blueprint</dt><dd className="text-slate-200">{selected?.label || "—"}</dd></div>
              <div className="flex justify-between gap-3"><dt className="text-slate-500">System ID</dt><dd className="font-mono text-xs text-slate-200">{detail.id || "—"}</dd></div>
              <div className="flex justify-between gap-3"><dt className="text-slate-500">Management IP</dt><dd className="font-mono text-xs text-slate-200">{detail.management_ip || "—"}</dd></div>
              <div className="flex justify-between gap-3"><dt className="text-slate-500">Model</dt><dd className="text-slate-200">{detail.model || "—"}</dd></div>
              <div className="flex justify-between gap-3"><dt className="text-slate-500">Agent status</dt><dd className="text-slate-200">{detail.agent_status || "—"}</dd></div>
              <div className="flex justify-between gap-3"><dt className="text-slate-500">Management level</dt><dd className="text-slate-200">{detail.management_level || "—"}</dd></div>
              <div className="flex justify-between gap-3"><dt className="text-slate-500">Tags</dt><dd className="text-slate-200">{detail.tags.length ? detail.tags.join(", ") : "—"}</dd></div>
            </dl>
            <JsonViewer value={detail.raw} />
          </>
        ) : null}
      </DetailDrawer>

      <Modal
        open={onboardOpen}
        title="Onboard device"
        onClose={() => { setOnboardOpen(false); setFormError(null); }}
        footer={
          <>
            <button type="button" className="btn-secondary" onClick={() => setOnboardOpen(false)}>Cancel</button>
            <button type="submit" form="onboard-form" className="btn-primary" disabled={busy || !confirm}>Onboard device</button>
          </>
        }
      >
        <form id="onboard-form" onSubmit={submitOnboard} className="space-y-4">
          {formError ? <ErrorBanner message={formError} /> : null}
          <div>
            <label className="label" htmlFor="onboard-ip">Management IP</label>
            <input id="onboard-ip" className="input" value={form.management_ip} onChange={(e) => setForm({ ...form, management_ip: e.target.value })} required />
          </div>
          <div className="grid gap-4 sm:grid-cols-2">
            <div>
              <label className="label" htmlFor="onboard-user">Username</label>
              <input id="onboard-user" className="input" value={form.username} onChange={(e) => setForm({ ...form, username: e.target.value })} autoComplete="off" required />
            </div>
            <div>
              <label className="label" htmlFor="onboard-pass">Password</label>
              <PasswordInput id="onboard-pass" name="device-password" value={form.password} onChange={(value) => setForm({ ...form, password: value })} autoComplete="new-password" required />
            </div>
          </div>
          <div className="grid gap-4 sm:grid-cols-3">
            <div>
              <label className="label" htmlFor="onboard-agent">Agent type</label>
              <select id="onboard-agent" className="input" value={form.agent_type} onChange={(e) => setForm({ ...form, agent_type: e.target.value })}>
                <option value="offbox">offbox</option>
                <option value="onbox">onbox</option>
              </select>
            </div>
            <div>
              <label className="label" htmlFor="onboard-platform">Platform</label>
              <input id="onboard-platform" className="input" value={form.platform} onChange={(e) => setForm({ ...form, platform: e.target.value })} />
            </div>
            <div>
              <label className="label" htmlFor="onboard-install">Install</label>
              <input id="onboard-install" className="input" value={form.install} onChange={(e) => setForm({ ...form, install: e.target.value })} />
            </div>
          </div>
          <label className="flex items-start gap-3 rounded-lg border border-amber-400/20 bg-amber-400/5 px-3 py-2.5 text-xs text-amber-100">
            <input type="checkbox" className="mt-0.5 h-4 w-4 rounded border-amber-300/30 bg-noc-950 text-amber-400" checked={confirm} onChange={(e) => setConfirm(e.target.checked)} />
            I confirm this will onboard a device and may install a system agent.
          </label>
        </form>
      </Modal>

      <Modal
        open={profilesOpen}
        title={profileMode === "import" ? "Import device profile" : "Assign device profile"}
        onClose={() => { setProfilesOpen(false); setFormError(null); }}
        footer={
          <>
            <button type="button" className="btn-secondary" onClick={() => setProfilesOpen(false)}>Cancel</button>
            <button type="submit" form="profile-form" className="btn-primary" disabled={busy || !profileId}>Apply</button>
          </>
        }
      >
        <form id="profile-form" onSubmit={submitProfile} className="space-y-4">
          {formError ? <ErrorBanner message={formError} /> : null}
          {profileMode === "assign" ? (
            <div>
              <label className="label" htmlFor="profile-node">Node ID</label>
              <input id="profile-node" className="input" value={nodeId} onChange={(e) => setNodeId(e.target.value)} required placeholder="Blueprint node ID" />
            </div>
          ) : null}
          <div>
            <label className="label" htmlFor="profile-select">Device profile</label>
            <select id="profile-select" className="input" value={profileId} onChange={(e) => setProfileId(e.target.value)} required>
              <option value="">Select a profile…</option>
              {profiles.map((profile) => (
                <option key={profile.id || profile.label} value={profile.id || profile.label}>{profile.label}</option>
              ))}
            </select>
          </div>
          <p className="text-[11px] text-slate-500">This operation is permission-checked and recorded in the audit log.</p>
        </form>
      </Modal>
    </div>
  );
}

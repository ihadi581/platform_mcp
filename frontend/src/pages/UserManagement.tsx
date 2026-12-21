import { useCallback, useEffect, useMemo, useState } from "react";
import { ApiError, usersApi, type Role, type User } from "../api/client";
import { useAuth } from "../auth/AuthContext";
import { RoleBadge, ROLE_LABELS, StatusBadge } from "../components/Badges";
import { Modal } from "../components/Modal";
import { PasswordInput } from "../components/PasswordInput";
import { PlusIcon, SearchIcon, UsersIcon } from "../components/icons";

const ROLES: Role[] = ["SUPER_ADMIN", "ADMIN", "NETWORK_OPERATOR", "VIEWER"];

type ModalMode = "create" | "edit" | "reset" | "delete" | null;

interface FormState {
  full_name: string;
  username: string;
  email: string;
  password: string;
  role: Role;
}

const EMPTY_FORM: FormState = {
  full_name: "",
  username: "",
  email: "",
  password: "",
  role: "VIEWER",
};

export function UserManagement() {
  const { user, hasPermission } = useAuth();
  const [users, setUsers] = useState<User[]>([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [pageSize] = useState(20);
  const [search, setSearch] = useState("");
  const [roleFilter, setRoleFilter] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const [mode, setMode] = useState<ModalMode>(null);
  const [target, setTarget] = useState<User | null>(null);
  const [form, setForm] = useState<FormState>(EMPTY_FORM);
  const [resetPassword, setResetPassword] = useState("");
  const [generatedPassword, setGeneratedPassword] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  const canWrite = hasPermission("users.write");
  const canDelete = hasPermission("users.delete");
  const isSuper = user?.role === "SUPER_ADMIN";

  const availableRoles = useMemo(
    () => (isSuper ? ROLES : ROLES.filter((role) => role !== "SUPER_ADMIN")),
    [isSuper],
  );

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const params: Record<string, string> = { page: String(page), page_size: String(pageSize) };
      if (search.trim()) params.search = search.trim();
      if (roleFilter) params.role = roleFilter;
      if (statusFilter) params.status = statusFilter;
      const data = await usersApi.list(params);
      setUsers(data.users);
      setTotal(data.total);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to load users.");
    } finally {
      setLoading(false);
    }
  }, [page, pageSize, search, roleFilter, statusFilter]);

  useEffect(() => {
    const timer = setTimeout(load, search ? 300 : 0);
    return () => clearTimeout(timer);
  }, [load, search]);

  useEffect(() => {
    setPage(1);
  }, [search, roleFilter, statusFilter]);

  const openCreate = () => {
    setMode("create");
    setTarget(null);
    setForm({ ...EMPTY_FORM, role: availableRoles.includes("VIEWER") ? "VIEWER" : availableRoles[0] });
    setError(null);
    setNotice(null);
  };

  const openEdit = (item: User) => {
    setMode("edit");
    setTarget(item);
    setForm({
      full_name: item.full_name,
      username: item.username,
      email: item.email,
      password: "",
      role: item.role,
    });
    setError(null);
    setNotice(null);
  };

  const closeModal = () => {
    setMode(null);
    setTarget(null);
    setSaving(false);
    setGeneratedPassword(null);
    setResetPassword("");
  };

  const submitForm = async (event: React.FormEvent) => {
    event.preventDefault();
    setSaving(true);
    setError(null);
    try {
      if (mode === "create") {
        await usersApi.create({
          full_name: form.full_name.trim(),
          username: form.username.trim(),
          email: form.email.trim(),
          password: form.password,
          role: form.role,
        });
        setNotice("User created. They will be prompted to change the temporary password.");
      } else if (mode === "edit" && target) {
        await usersApi.update(target.id, {
          full_name: form.full_name.trim(),
          username: form.username.trim(),
          email: form.email.trim(),
          role: form.role,
        });
        setNotice("User updated.");
      }
      closeModal();
      await load();
    } catch (err) {
      if (err instanceof ApiError) {
        setError(err.errors[0] ?? err.message);
      } else {
        setError(err instanceof Error ? err.message : "Unable to save user.");
      }
      setSaving(false);
    }
  };

  const doReset = async () => {
    if (!target) return;
    setSaving(true);
    setError(null);
    try {
      const data = await usersApi.resetPassword(target.id, resetPassword || undefined);
      setGeneratedPassword(data.temporary_password);
      setNotice("Password reset. All active sessions for this user were invalidated.");
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to reset password.");
    } finally {
      setSaving(false);
    }
  };

  const doDelete = async () => {
    if (!target) return;
    setSaving(true);
    setError(null);
    try {
      await usersApi.remove(target.id);
      setNotice("User deleted.");
      closeModal();
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to delete user.");
      setSaving(false);
    }
  };

  const toggleActive = async (item: User) => {
    setError(null);
    try {
      if (item.is_active) await usersApi.disable(item.id);
      else await usersApi.enable(item.id);
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to update account status.");
    }
  };

  const totalPages = Math.max(1, Math.ceil(total / pageSize));

  return (
    <div className="space-y-5">
      <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
        <div className="flex items-start gap-3">
          <span className="flex h-10 w-10 items-center justify-center rounded-lg border border-accent/20 bg-accent/10 text-accent">
            <UsersIcon className="h-5 w-5" />
          </span>
          <div>
            <h2 className="text-lg font-semibold text-white">User Management</h2>
            <p className="mt-0.5 text-sm text-slate-400">Manage accounts, roles, status, and password resets.</p>
          </div>
        </div>
        {canWrite ? (
          <button type="button" className="btn-primary" onClick={openCreate}>
            <PlusIcon className="h-4 w-4" /> Create user
          </button>
        ) : null}
      </div>

      {error ? (
        <div className="rounded-lg border border-rose-400/25 bg-rose-400/10 px-4 py-3 text-sm text-rose-200" role="alert">{error}</div>
      ) : null}
      {notice ? (
        <div className="rounded-lg border border-emerald-400/25 bg-emerald-400/10 px-4 py-3 text-sm text-emerald-200" role="status">{notice}</div>
      ) : null}

      <div className="panel overflow-hidden">
        <div className="flex flex-col gap-3 border-b border-white/10 p-4 lg:flex-row lg:items-center">
          <div className="relative flex-1">
            <SearchIcon className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-500" />
            <input
              className="input pl-9"
              placeholder="Search by name, username, or email…"
              value={search}
              onChange={(event) => setSearch(event.target.value)}
              aria-label="Search users"
            />
          </div>
          <div className="flex gap-2">
            <select className="input w-auto min-w-[11rem]" value={roleFilter} onChange={(event) => setRoleFilter(event.target.value)} aria-label="Filter by role">
              <option value="">All roles</option>
              {ROLES.filter((role) => isSuper || role !== "SUPER_ADMIN").map((role) => (
                <option key={role} value={role}>{ROLE_LABELS[role]}</option>
              ))}
            </select>
            <select className="input w-auto min-w-[9rem]" value={statusFilter} onChange={(event) => setStatusFilter(event.target.value)} aria-label="Filter by status">
              <option value="">All statuses</option>
              <option value="active">Active</option>
              <option value="disabled">Disabled</option>
            </select>
          </div>
        </div>

        <div className="overflow-x-auto">
          <table className="min-w-full text-sm">
            <thead className="table-head">
              <tr>
                <th className="px-5 py-3">User</th>
                <th className="px-5 py-3">Role</th>
                <th className="px-5 py-3">Status</th>
                <th className="px-5 py-3">Last login</th>
                <th className="px-5 py-3">Created</th>
                <th className="px-5 py-3 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-white/5">
              {loading ? (
                <tr>
                  <td colSpan={6} className="px-5 py-10 text-center text-sm text-slate-500">Loading users…</td>
                </tr>
              ) : users.length === 0 ? (
                <tr>
                  <td colSpan={6} className="px-5 py-10 text-center text-sm text-slate-500">No users match the current filters.</td>
                </tr>
              ) : (
                users.map((item) => (
                  <tr key={item.id} className="align-top">
                    <td className="px-5 py-3">
                      <p className="font-medium text-slate-100">{item.full_name}</p>
                      <p className="text-xs text-slate-500">@{item.username} · {item.email}</p>
                      {item.must_change_password ? <p className="mt-1 text-[10px] uppercase tracking-wide text-amber-300">Password change required</p> : null}
                    </td>
                    <td className="px-5 py-3"><RoleBadge role={item.role} /></td>
                    <td className="px-5 py-3"><StatusBadge active={item.is_active} /></td>
                    <td className="whitespace-nowrap px-5 py-3 text-xs text-slate-400">
                      {item.last_login_at ? new Date(item.last_login_at).toLocaleString() : "Never"}
                    </td>
                    <td className="whitespace-nowrap px-5 py-3 text-xs text-slate-500">
                      {new Date(item.created_at).toLocaleDateString()}
                    </td>
                    <td className="px-5 py-3">
                      <div className="flex flex-wrap justify-end gap-1.5">
                        {canWrite ? (
                          <>
                            <button type="button" className="rounded-md px-2 py-1 text-xs text-slate-300 hover:bg-white/5 hover:text-white" onClick={() => openEdit(item)}>Edit</button>
                            <button
                              type="button"
                              className="rounded-md px-2 py-1 text-xs text-slate-300 hover:bg-white/5 hover:text-white"
                              onClick={() => { setMode("reset"); setTarget(item); setGeneratedPassword(null); setResetPassword(""); }}
                            >
                              Reset
                            </button>
                            <button
                              type="button"
                              className={`rounded-md px-2 py-1 text-xs hover:bg-white/5 ${item.is_active ? "text-amber-300" : "text-emerald-300"}`}
                              onClick={() => toggleActive(item)}
                            >
                              {item.is_active ? "Disable" : "Enable"}
                            </button>
                          </>
                        ) : null}
                        {canDelete ? (
                          <button
                            type="button"
                            className="rounded-md px-2 py-1 text-xs text-rose-300 hover:bg-rose-500/10"
                            onClick={() => { setMode("delete"); setTarget(item); }}
                          >
                            Delete
                          </button>
                        ) : null}
                      </div>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>

        <div className="flex flex-col items-center justify-between gap-2 border-t border-white/10 px-4 py-3 text-xs text-slate-500 sm:flex-row">
          <span>{total} user{total === 1 ? "" : "s"} · page {page} of {totalPages}</span>
          <div className="flex gap-2">
            <button type="button" className="btn-secondary px-3 py-1.5 text-xs" disabled={page <= 1} onClick={() => setPage((value) => Math.max(1, value - 1))}>Previous</button>
            <button type="button" className="btn-secondary px-3 py-1.5 text-xs" disabled={page >= totalPages} onClick={() => setPage((value) => value + 1)}>Next</button>
          </div>
        </div>
      </div>

      <Modal
        open={mode === "create" || mode === "edit"}
        title={mode === "create" ? "Create user" : "Edit user"}
        onClose={closeModal}
        footer={
          <>
            <button type="button" className="btn-secondary" onClick={closeModal}>Cancel</button>
            <button type="submit" form="user-form" className="btn-primary" disabled={saving}>{saving ? "Saving…" : "Save user"}</button>
          </>
        }
      >
        <form id="user-form" onSubmit={submitForm} className="space-y-4">
          {error ? <div className="rounded-lg border border-rose-400/25 bg-rose-400/10 px-3 py-2 text-xs text-rose-200">{error}</div> : null}
          {mode === "edit" && target ? (
            <div>
              <label className="label" htmlFor="user-id">User ID</label>
              <input id="user-id" className="input font-mono text-xs text-slate-400" value={target.id} readOnly />
            </div>
          ) : null}
          <div>
            <label className="label" htmlFor="user-fullname">Full name</label>
            <input id="user-fullname" className="input" value={form.full_name} onChange={(e) => setForm({ ...form, full_name: e.target.value })} required />
          </div>
          <div className="grid gap-4 sm:grid-cols-2">
            <div>
              <label className="label" htmlFor="user-username">Username</label>
              <input id="user-username" className="input" value={form.username} onChange={(e) => setForm({ ...form, username: e.target.value })} required />
            </div>
            <div>
              <label className="label" htmlFor="user-email">Email</label>
              <input id="user-email" type="email" className="input" value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} required />
            </div>
          </div>
          <div>
            <label className="label" htmlFor="user-role">Role</label>
            <select id="user-role" className="input" value={form.role} onChange={(e) => setForm({ ...form, role: e.target.value as Role })}>
              {availableRoles.map((role) => (
                <option key={role} value={role}>{ROLE_LABELS[role]}</option>
              ))}
            </select>
          </div>
          {mode === "create" ? (
            <div>
              <label className="label" htmlFor="user-password">Temporary password</label>
              <PasswordInput id="user-password" value={form.password} onChange={(value) => setForm({ ...form, password: value })} autoComplete="new-password" required />
              <p className="mt-1.5 text-[11px] text-slate-500">Must meet the password policy. The user will be asked to change it.</p>
            </div>
          ) : null}
        </form>
      </Modal>

      <Modal
        open={mode === "reset"}
        title={`Reset password${target ? ` for ${target.username}` : ""}`}
        onClose={closeModal}
        size="sm"
        footer={
          <>
            <button type="button" className="btn-secondary" onClick={closeModal}>Close</button>
            <button type="button" className="btn-primary" onClick={doReset} disabled={saving}>{saving ? "Resetting…" : "Reset password"}</button>
          </>
        }
      >
        <div className="space-y-4">
          <p className="text-sm text-slate-400">Leave blank to generate a secure temporary password. All active sessions will be invalidated.</p>
          <div>
            <label className="label" htmlFor="reset-password">New password (optional)</label>
            <PasswordInput id="reset-password" name="reset" value={resetPassword} onChange={setResetPassword} autoComplete="new-password" />
          </div>
          {generatedPassword ? (
            <div className="rounded-lg border border-emerald-400/25 bg-emerald-400/10 p-3">
              <p className="text-xs uppercase tracking-wider text-emerald-300">Temporary password (shown once)</p>
              <p className="mt-1 break-all font-mono text-sm text-emerald-100">{generatedPassword}</p>
            </div>
          ) : null}
          {error ? <div className="text-sm text-rose-300">{error}</div> : null}
        </div>
      </Modal>

      <Modal
        open={mode === "delete"}
        title="Delete user"
        onClose={closeModal}
        size="sm"
        footer={
          <>
            <button type="button" className="btn-secondary" onClick={closeModal}>Cancel</button>
            <button type="button" className="btn-danger" onClick={doDelete} disabled={saving}>{saving ? "Deleting…" : "Delete user"}</button>
          </>
        }
      >
        <p className="text-sm text-slate-300">
          Delete <strong>{target?.full_name}</strong> (@{target?.username})? This action cannot be undone and all sessions will be invalidated.
        </p>
        {error ? <div className="mt-3 text-sm text-rose-300">{error}</div> : null}
      </Modal>
    </div>
  );
}

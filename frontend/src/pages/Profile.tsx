import { useState } from "react";
import { ApiError, authApi } from "../api/client";
import { useAuth } from "../auth/AuthContext";
import { RoleBadge, StatusBadge } from "../components/Badges";
import { PasswordInput } from "../components/PasswordInput";
import { KeyIcon } from "../components/icons";

export function Profile() {
  const { user, refresh } = useAuth();
  const [currentPassword, setCurrentPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [confirm, setConfirm] = useState("");
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);

  if (!user) return null;

  const onSubmit = async (event: React.FormEvent) => {
    event.preventDefault();
    setError(null);
    setMessage(null);
    if (newPassword !== confirm) {
      setError("New passwords do not match.");
      return;
    }
    setSaving(true);
    try {
      await authApi.changePassword({ current_password: currentPassword, new_password: newPassword });
      setMessage("Password changed. Other sessions were invalidated and this session was rotated.");
      setCurrentPassword("");
      setNewPassword("");
      setConfirm("");
      await refresh();
    } catch (err) {
      if (err instanceof ApiError) {
        setError(err.errors[0] ?? err.message);
      } else {
        setError(err instanceof Error ? err.message : "Unable to change password.");
      }
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="grid gap-5 xl:grid-cols-[1fr_1.2fr]">
      <section className="panel h-fit">
        <div className="panel-header">
          <h2 className="text-sm font-semibold text-white">Account</h2>
        </div>
        <div className="space-y-5 p-5">
          <div className="flex items-center gap-4">
            <div className="flex h-14 w-14 items-center justify-center rounded-2xl bg-accent/15 text-lg font-bold text-accent-soft">
              {user.full_name.split(/\s+/).slice(0, 2).map((part) => part[0]?.toUpperCase()).join("")}
            </div>
            <div className="min-w-0">
              <p className="truncate text-base font-semibold text-white">{user.full_name}</p>
              <p className="truncate text-sm text-slate-400">@{user.username}</p>
              <div className="mt-2 flex flex-wrap gap-2">
                <RoleBadge role={user.role} />
                <StatusBadge active={user.is_active} />
              </div>
            </div>
          </div>
          <dl className="space-y-3 text-sm">
            <div className="flex items-center justify-between gap-4 border-t border-white/5 pt-3">
              <dt className="text-slate-500">Email</dt>
              <dd className="truncate text-slate-200">{user.email}</dd>
            </div>
            <div className="flex items-center justify-between gap-4 border-t border-white/5 pt-3">
              <dt className="text-slate-500">Last login</dt>
              <dd className="text-slate-200">{user.last_login_at ? new Date(user.last_login_at).toLocaleString() : "—"}</dd>
            </div>
            <div className="flex items-center justify-between gap-4 border-t border-white/5 pt-3">
              <dt className="text-slate-500">Created</dt>
              <dd className="text-slate-200">{new Date(user.created_at).toLocaleString()}</dd>
            </div>
            <div className="flex items-center justify-between gap-4 border-t border-white/5 pt-3">
              <dt className="text-slate-500">Permissions</dt>
              <dd className="text-slate-200">{user.permissions.length}</dd>
            </div>
          </dl>
        </div>
      </section>

      <section className="panel">
        <div className="panel-header">
          <div className="flex items-center gap-2">
            <KeyIcon className="h-4 w-4 text-accent" />
            <h2 className="text-sm font-semibold text-white">Change password</h2>
          </div>
        </div>
        <form onSubmit={onSubmit} className="space-y-4 p-5">
          {error ? <div className="rounded-lg border border-rose-400/25 bg-rose-400/10 px-4 py-3 text-sm text-rose-200">{error}</div> : null}
          {message ? <div className="rounded-lg border border-emerald-400/25 bg-emerald-400/10 px-4 py-3 text-sm text-emerald-200">{message}</div> : null}

          <div>
            <label className="label" htmlFor="current-password">Current password</label>
            <PasswordInput id="current-password" value={currentPassword} onChange={setCurrentPassword} autoComplete="current-password" required />
          </div>
          <div>
            <label className="label" htmlFor="new-password">New password</label>
            <PasswordInput id="new-password" name="new-password" value={newPassword} onChange={setNewPassword} autoComplete="new-password" required />
          </div>
          <div>
            <label className="label" htmlFor="confirm-password">Confirm new password</label>
            <PasswordInput id="confirm-password" name="confirm-password" value={confirm} onChange={setConfirm} autoComplete="new-password" required />
          </div>
          <p className="text-[11px] leading-relaxed text-slate-500">
            Minimum 12 characters with uppercase, lowercase, digit, and symbol. Your password must not contain
            your username, email, or name. All other sessions are invalidated after a successful change.
          </p>
          <button type="submit" className="btn-primary" disabled={saving || !currentPassword || !newPassword}>
            {saving ? "Changing…" : "Change password"}
          </button>
        </form>
      </section>
    </div>
  );
}

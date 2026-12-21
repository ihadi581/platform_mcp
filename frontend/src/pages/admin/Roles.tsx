import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { adminApi } from "../../api/network";
import { RoleBadge } from "../../components/Badges";
import { ErrorBanner, LoadingBlock, PageHeader, StatCard } from "../../components/ui";
import { RoleIcon } from "../../components/icons";

export function Roles() {
  const [data, setData] = useState<Awaited<ReturnType<typeof adminApi.roles>> | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    adminApi.roles()
      .then(setData)
      .catch((err) => setError(err instanceof Error ? err.message : "Unable to load roles."))
      .finally(() => setLoading(false));
  }, []);

  if (loading) return <LoadingBlock label="Loading role matrix…" />;
  if (error) return <ErrorBanner message={error} />;

  const permissions = Array.from(new Set((data?.roles ?? []).flatMap((role) => role.permissions))).sort();

  return (
    <div className="space-y-5">
      <PageHeader
        eyebrow="Administration"
        title="Role Management"
        subtitle="The workspace uses four fixed roles. Assign roles in User Management; permissions are enforced server-side on every API and MCP operation."
        actions={<Link to="/admin/users" className="btn-primary">Assign roles</Link>}
      />
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        {(data?.roles ?? []).map((role) => (
          <StatCard
            key={role.role}
            label={role.label}
            value={role.user_count}
            hint={`${role.permissions.length} permissions · users`}
            icon={<RoleIcon />}
          />
        ))}
      </div>
      <div className="panel overflow-hidden">
        <div className="panel-header">
          <div>
            <h2 className="text-sm font-semibold text-white">Permission matrix</h2>
            <p className="mt-0.5 text-xs text-slate-500">Fixed roles cannot be edited from the UI.</p>
          </div>
        </div>
        <div className="overflow-x-auto">
          <table className="min-w-full text-sm">
            <thead className="table-head">
              <tr>
                <th className="px-5 py-3">Permission</th>
                {(data?.roles ?? []).map((role) => (
                  <th key={role.role} className="px-4 py-3 text-center">
                    <div className="flex justify-center"><RoleBadge role={role.role as never} /></div>
                  </th>
                ))}
              </tr>
            </thead>
            <tbody className="divide-y divide-white/5">
              {permissions.map((permission) => (
                <tr key={permission}>
                  <td className="px-5 py-2.5 font-mono text-xs text-slate-300">{permission}</td>
                  {(data?.roles ?? []).map((role) => (
                    <td key={role.role} className="px-4 py-2.5 text-center">
                      {role.permissions.includes(permission)
                        ? <span className="text-emerald-300">✓</span>
                        : <span className="text-slate-700">—</span>}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}

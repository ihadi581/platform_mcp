import { Navigate, Outlet, useLocation } from "react-router-dom";
import { useAuth } from "./AuthContext";

export function FullPageLoader({ label = "Verifying session…" }: { label?: string }) {
  return (
    <div className="flex min-h-screen items-center justify-center bg-noc-950">
      <div className="flex flex-col items-center gap-4 text-slate-400">
        <div className="h-10 w-10 animate-spin rounded-full border-2 border-white/10 border-t-accent" />
        <p className="text-sm tracking-wide">{label}</p>
      </div>
    </div>
  );
}

export function RequireAuth() {
  const { user, loading, setupRequired, expired } = useAuth();
  const location = useLocation();

  if (loading) return <FullPageLoader />;
  if (setupRequired) return <Navigate to="/setup" replace />;
  if (!user) {
    const params = new URLSearchParams();
    params.set("next", `${location.pathname}${location.search}`);
    if (expired) params.set("reason", "session_expired");
    return <Navigate to={`/login?${params.toString()}`} replace />;
  }
  return <Outlet />;
}

export function PublicOnly() {
  const { user, loading, setupRequired } = useAuth();
  if (loading) return <FullPageLoader />;
  if (setupRequired) return <Navigate to="/setup" replace />;
  if (user) return <Navigate to="/" replace />;
  return <Outlet />;
}

export function RequireSetup() {
  const { user, loading, setupRequired } = useAuth();
  if (loading) return <FullPageLoader />;
  if (!setupRequired) return <Navigate to={user ? "/" : "/login"} replace />;
  return <Outlet />;
}

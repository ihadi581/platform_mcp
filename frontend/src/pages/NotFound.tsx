import { useNavigate } from "react-router-dom";

export function NotFound() {
  const navigate = useNavigate();
  return (
    <div className="panel mx-auto max-w-lg p-8 text-center">
      <p className="text-5xl font-semibold text-white">404</p>
      <h2 className="mt-3 text-lg font-semibold text-slate-200">Page not found</h2>
      <p className="mt-2 text-sm text-slate-500">The requested workspace page does not exist.</p>
      <button type="button" className="btn-secondary mt-5" onClick={() => navigate("/")}>Return to dashboard</button>
    </div>
  );
}

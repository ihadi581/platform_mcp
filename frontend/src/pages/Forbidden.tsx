import { useNavigate } from "react-router-dom";
import { ShieldIcon } from "../components/icons";

export function Forbidden() {
  const navigate = useNavigate();
  return (
    <div className="panel mx-auto max-w-lg p-8 text-center">
      <div className="mx-auto mb-4 flex h-14 w-14 items-center justify-center rounded-2xl border border-rose-400/20 bg-rose-400/10 text-rose-300">
        <ShieldIcon className="h-6 w-6" />
      </div>
      <h2 className="text-xl font-semibold text-white">Access denied</h2>
      <p className="mt-2 text-sm leading-relaxed text-slate-400">
        Your role does not grant permission for this module. Contact a Super Admin if you believe you should have access.
      </p>
      <button type="button" className="btn-secondary mt-5" onClick={() => navigate("/")}>Return to dashboard</button>
    </div>
  );
}

import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react";
import { networkApi, type Blueprint } from "../api/network";

const STORAGE_KEY = "apstra.activeBlueprint";

interface BlueprintState {
  blueprints: Blueprint[];
  selected: Blueprint | null;
  selectedId: string | null;
  loading: boolean;
  configured: boolean;
  warnings: string[];
  error: string | null;
  selectBlueprint: (id: string) => void;
  refresh: () => Promise<void>;
}

const BlueprintContext = createContext<BlueprintState | null>(null);

export function BlueprintProvider({ children }: { children: ReactNode }) {
  const [blueprints, setBlueprints] = useState<Blueprint[]>([]);
  const [selectedId, setSelectedId] = useState<string | null>(() => localStorage.getItem(STORAGE_KEY));
  const [loading, setLoading] = useState(true);
  const [configured, setConfigured] = useState(true);
  const [warnings, setWarnings] = useState<string[]>([]);
  const [error, setError] = useState<string | null>(null);

  const refresh = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await networkApi.blueprints();
      setBlueprints(data.items);
      setConfigured(data.configured);
      setWarnings(data.warnings ?? []);
      setSelectedId((current) => {
        const stored = current ?? localStorage.getItem(STORAGE_KEY);
        if (stored && data.items.some((item) => item.id === stored)) return stored;
        const preferred =
          data.items.find((item) => ["active", "deployed"].includes((item.status || "").toLowerCase())) ??
          data.items[0];
        if (preferred) {
          localStorage.setItem(STORAGE_KEY, preferred.id);
          return preferred.id;
        }
        localStorage.removeItem(STORAGE_KEY);
        return null;
      });
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to load blueprints.");
      setBlueprints([]);
      setConfigured(false);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    refresh();
  }, [refresh]);

  const selectBlueprint = useCallback((id: string) => {
    setSelectedId(id);
    localStorage.setItem(STORAGE_KEY, id);
  }, []);

  const selected = useMemo(
    () => blueprints.find((item) => item.id === selectedId) ?? null,
    [blueprints, selectedId],
  );

  const value = useMemo(
    () => ({
      blueprints,
      selected,
      selectedId: selected?.id ?? null,
      loading,
      configured,
      warnings,
      error,
      selectBlueprint,
      refresh,
    }),
    [blueprints, selected, loading, configured, warnings, error, selectBlueprint, refresh],
  );

  return <BlueprintContext.Provider value={value}>{children}</BlueprintContext.Provider>;
}

export function useBlueprints(): BlueprintState {
  const context = useContext(BlueprintContext);
  if (!context) throw new Error("useBlueprints must be used within BlueprintProvider");
  return context;
}

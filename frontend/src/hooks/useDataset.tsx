import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react";
import { api, type Upload } from "../services/api";
import { useAuth } from "./useAuth";

/**
 * Which dataset the analysis pages use: one completed upload, or all of them combined
 * (selected = null). The choice is remembered per organization in this browser.
 */
interface DatasetState {
  datasets: Upload[];
  selected: string | null;
  current: Upload | null;
  loaded: boolean;
  select: (uploadId: string | null) => void;
  reload: () => Promise<void>;
}

const DatasetContext = createContext<DatasetState | null>(null);
const keyFor = (tenantId: number) => `decynera.dataset.${tenantId}`;

export function DatasetProvider({ children }: { children: ReactNode }) {
  const { user } = useAuth();
  const [datasets, setDatasets] = useState<Upload[]>([]);
  const [loaded, setLoaded] = useState(false);
  const [selected, setSelected] = useState<string | null>(null);

  const reload = useCallback(async () => {
    if (!user) return;
    try {
      const page = await api.listUploads(1, 200);
      setDatasets(page.items.filter((u) => u.status === "completed"));
    } catch {
      setDatasets([]);
    } finally {
      setLoaded(true);
    }
  }, [user]);

  useEffect(() => {
    setLoaded(false);
    setSelected(user ? localStorage.getItem(keyFor(user.tenant_id)) : null);
    reload();
  }, [user, reload]);

  // A deleted (or unknown) dataset falls back to "all datasets".
  useEffect(() => {
    if (loaded && selected && !datasets.some((d) => d.upload_id === selected)) {
      setSelected(null);
      if (user) localStorage.removeItem(keyFor(user.tenant_id));
    }
  }, [loaded, selected, datasets, user]);

  const select = useCallback(
    (uploadId: string | null) => {
      setSelected(uploadId);
      if (!user) return;
      if (uploadId) localStorage.setItem(keyFor(user.tenant_id), uploadId);
      else localStorage.removeItem(keyFor(user.tenant_id));
    },
    [user],
  );

  const value = useMemo(() => {
    const current = datasets.find((d) => d.upload_id === selected) ?? null;
    return { datasets, selected: current?.upload_id ?? null, current, loaded, select, reload };
  }, [datasets, selected, loaded, select, reload]);

  return <DatasetContext.Provider value={value}>{children}</DatasetContext.Provider>;
}

export function useDataset() {
  const ctx = useContext(DatasetContext);
  if (!ctx) throw new Error("useDataset must be used inside DatasetProvider");
  return ctx;
}

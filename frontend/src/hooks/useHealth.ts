import { useEffect, useState } from "react";
import { getHealth, type HealthResponse } from "../services/api";

export function useHealth(pollMs = 30_000) {
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let alive = true;
    const load = () =>
      getHealth()
        .then((h) => alive && (setHealth(h), setError(null)))
        .catch((e: Error) => alive && (setHealth(null), setError(e.message)));
    load();
    const id = setInterval(load, pollMs);
    return () => {
      alive = false;
      clearInterval(id);
    };
  }, [pollMs]);

  return { health, error };
}

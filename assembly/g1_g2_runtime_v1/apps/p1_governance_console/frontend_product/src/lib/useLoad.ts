import { useCallback, useEffect, useState } from "react";
import { api } from "./api";

export function useLoad<T>(path: string) {
  const [data, setData] = useState<T>();
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [version, setVersion] = useState(0);
  const refresh = useCallback(() => setVersion((v) => v + 1), []);
  useEffect(() => {
    if (!path) { setLoading(false); return; } // lecture sans objet dans cet espace
    let active = true;
    setLoading(true);
    setError("");
    api<T>(path).then((value) => { if (active) setData(value); }).catch((reason: unknown) => {
      if (active) setError(reason instanceof Error ? reason.message : "Chargement impossible");
    }).finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, [path, version]);
  return { data, loading, error, refresh };
}

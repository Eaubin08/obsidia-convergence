import { createContext, useCallback, useContext, useEffect, useState } from "react";
import { get, post } from "../lib/api";
import type { Environment } from "../lib/api";

export type Mark = { ref: string; label: string; path: string; favorite: boolean; tags: string[] };
const Ctx = createContext<{ items: Mark[]; of: (ref: string) => Mark | undefined; save: (m: Mark) => void; error: string }>({ items: [], of: () => undefined, save: () => {}, error: "" });
export const useMarks = () => useContext(Ctx);

export function MarksProvider({ environment, children }: { environment: Environment; children: React.ReactNode }) {
  const url = environment === "FOUNDER" ? "/api/ws/marks" : "/api/client/marks";
  const [items, setItems] = useState<Mark[]>([]); const [error, setError] = useState("");
  useEffect(() => { void get<{ items: Mark[] }>(url).then((r) => setItems(r.items)).catch((e) => setError(e.message)); }, [url]);
  const save = useCallback((m: Mark) => { void post<{ items: Mark[] }>(url, m).then((r) => { setItems(r.items); setError(""); }).catch((e) => setError(e.message)); }, [url]);
  return <Ctx.Provider value={{ items, of: (r) => items.find((i) => i.ref === r), save, error }}>{children}</Ctx.Provider>;
}

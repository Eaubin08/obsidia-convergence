import { createContext, useCallback, useContext, useEffect, useLayoutEffect, useRef, useState } from "react";

export type Item = { label: string; run?: () => void; at?: (e: { clientX: number; clientY: number }) => void; hint?: string; danger?: boolean; disabled?: boolean } | "-" | { title: string };
type Open = (e: { clientX: number; clientY: number; preventDefault?: () => void; stopPropagation?: () => void }, items: Item[]) => void;
const Ctx = createContext<Open>(() => {});
export const useMenu = () => useContext(Ctx);

/** Menu contextuel unique : souris, clavier (flèches, Entrée, Échap) et touche Menu. */
export function MenuProvider({ children }: { children: React.ReactNode }) {
  const [m, setM] = useState<{ x: number; y: number; items: Item[] } | null>(null); const box = useRef<HTMLDivElement>(null); const back = useRef<HTMLElement | null>(null);
  const open = useCallback<Open>((e, items) => { e.preventDefault?.(); e.stopPropagation?.(); back.current = document.activeElement as HTMLElement; setM({ x: e.clientX, y: e.clientY, items }); }, []);
  const close = useCallback(() => { setM(null); back.current?.focus?.(); }, []);
  useLayoutEffect(() => { const b = box.current; if (!b || !m) return; const r = b.getBoundingClientRect(); b.style.left = `${Math.max(4, Math.min(m.x, innerWidth - r.width - 6))}px`; b.style.top = `${Math.max(4, Math.min(m.y, innerHeight - r.height - 6))}px`; b.querySelector<HTMLButtonElement>("button:not(:disabled)")?.focus(); }, [m]);
  useEffect(() => { if (!m) return; const out = (e: Event) => { if (!box.current?.contains(e.target as Node)) setM(null); }; addEventListener("pointerdown", out, true); addEventListener("blur", close); return () => { removeEventListener("pointerdown", out, true); removeEventListener("blur", close); }; }, [m, close]);
  const key = (e: React.KeyboardEvent) => { const all = [...(box.current?.querySelectorAll<HTMLButtonElement>("button:not(:disabled)") || [])]; const i = all.indexOf(document.activeElement as HTMLButtonElement); e.stopPropagation(); if (e.key === "Escape" || e.key === "Tab") { e.preventDefault(); close(); } else if (e.key === "ArrowDown" || e.key === "ArrowUp") { e.preventDefault(); all[(i + (e.key === "ArrowDown" ? 1 : all.length - 1)) % all.length]?.focus(); } };
  return <Ctx.Provider value={open}>{children}{m && <div ref={box} className="ob-menu" role="menu" onKeyDown={key} onContextMenu={(e) => e.preventDefault()}>{m.items.map((i, n) => i === "-" ? <hr key={n} /> : "title" in i ? <h3 key={n}>{i.title}</h3> : <button key={n} type="button" role="menuitem" disabled={i.disabled} className={i.danger ? "danger" : ""} onClick={() => { setM(null); if (i.at) i.at({ clientX: m.x, clientY: m.y }); else i.run?.(); }}><span>{i.label}</span>{i.at && <small aria-hidden>›</small>}{i.hint && <small>{i.hint}</small>}</button>)}</div>}</Ctx.Provider>;
}

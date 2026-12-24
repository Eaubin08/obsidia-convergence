import { useEffect, useMemo, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { Star, Tag as TagIcon } from "lucide-react";
import { type Any, post, q, useViewState, why } from "./api";
import { useMarks } from "../shell/marks";

export function Head({ title, sub, actions }: { title: string; sub?: React.ReactNode; actions?: React.ReactNode }) {
  return <header className="ob-head"><div><h1>{title}</h1>{sub && <p>{sub}</p>}</div>{actions && <div className="ob-actions">{actions}</div>}</header>;
}
export function Btn({ children, kind = "", ...p }: React.ButtonHTMLAttributes<HTMLButtonElement> & { kind?: "" | "primary" | "danger" | "quiet" | "on" }) { return <button type="button" className={`ob-btn ${kind}`} {...p}>{children}</button>; }
export function Note({ tone = "info", children }: { tone?: "info" | "warn" | "error" | "ok"; children: React.ReactNode }) { return <div className={`ob-note ${tone}`} role={tone === "error" ? "alert" : "status"}>{children}</div>; }
export function Pill({ children, tone = "" }: { children: React.ReactNode; tone?: "" | "ok" | "warn" | "bad" | "info" }) { return <span className={`ob-pill ${tone}`}>{children}</span>; }
export function Empty({ children }: { children: React.ReactNode }) { return <p className="ob-empty">{children}</p>; }
export function State({ s, what }: { s: { loading: boolean; error: string; data?: unknown; at?: number }; what: string }) {
  if (s.error) return <Note tone="error">{s.data ? `${s.at ? `Informations anciennes, relevées à ${new Date(s.at * 1000).toLocaleTimeString("fr-FR", { hour: "2-digit", minute: "2-digit" })}.` : "Dernier relevé affiché."} ${s.error}` : `${what} : ${s.error}`}</Note>;
  return s.loading && !s.data ? <p className="ob-empty">Lecture en cours…</p> : null;
}
export function Tabs({ items, value, onChange }: { items: Array<[string, string, (number | string)?]>; value: string; onChange: (v: string) => void }) {
  return <div className="ob-subtabs" role="tablist">{items.map(([k, label, n]) => <button key={k} type="button" role="tab" aria-selected={value === k} className={value === k ? "on" : ""} onClick={() => onChange(k)}>{label}{n !== undefined && n !== "" && <i>{n}</i>}</button>)}</div>;
}
export function Props({ rows }: { rows: Array<[string, React.ReactNode]> }) { return <dl className="ob-props">{rows.filter(([, v]) => v !== undefined && v !== null && v !== "").map(([k, v]) => <div key={k}><dt>{k}</dt><dd>{v}</dd></div>)}</dl>; }
export function Field({ label, children }: { label: string; children: React.ReactNode }) { return <label className="ob-field"><span>{label}</span>{children}</label>; }
/** Panneau latéral passager : il prend le clavier à l'ouverture (Échap le ferme, même venant d'un terminal) et le rend à la fermeture. */
export function Tiroir({ label, children }: { label: string; children: React.ReactNode }) { const box = useRef<HTMLElement>(null); useEffect(() => { const from = document.activeElement as HTMLElement | null; box.current?.focus({ preventScroll: true }); return () => { if (from?.isConnected && (!document.activeElement || document.activeElement === document.body)) from.focus({ preventScroll: true }); }; }, []); return <aside ref={box} tabIndex={-1} className="ob-drawer" aria-label={label}>{children}</aside>; }
const OPEN: object[] = [];
export function Modal({ title, onClose, children, wide }: { title: string; onClose: () => void; children: React.ReactNode; wide?: boolean }) {
  // Échap ferme la boîte du dessus, même quand le bouton cliqué vient de disparaître et que le clavier n'est plus dedans.
  const box = useRef<HTMLElement>(null); const close = useRef(onClose); close.current = onClose;
  useEffect(() => { const me = {}; OPEN.push(me); const from = document.activeElement as HTMLElement | null; if (!box.current?.contains(from)) box.current?.focus(); const key = (e: KeyboardEvent) => { if (e.key !== "Escape" || OPEN[OPEN.length - 1] !== me) return; e.preventDefault(); e.stopImmediatePropagation(); close.current(); }; window.addEventListener("keydown", key, true); return () => { window.removeEventListener("keydown", key, true); OPEN.splice(OPEN.indexOf(me), 1); if (from?.isConnected) from.focus(); }; }, []);
  return <div className="ob-modal-back" onMouseDown={(e) => e.target === e.currentTarget && onClose()}><section ref={box} tabIndex={-1} className={`ob-modal ${wide ? "wide" : ""}`} role="dialog" aria-modal="true" aria-label={title}><header><h2>{title}</h2><Btn kind="quiet" onClick={onClose}>Fermer</Btn></header>{children}</section></div>;
}

export type Col = { key: string; label: string; render?: (r: Any) => React.ReactNode; value?: (r: Any) => string | number; num?: boolean };
/** Tableau commun : recherche, tri conservé, sélection et accès clavier. */
export function Table({ id, rows, cols, onRow, selected, rowKey = "id", search = true, limit = 200, tools }: { id: string; rows: Any[]; cols: Col[]; onRow?: (r: Any) => void; selected?: string; rowKey?: string; search?: boolean; limit?: number; tools?: React.ReactNode }) {
  const [text, setText] = useViewState(`${id}.q`, "");
  const [sort, setSort] = useViewState<{ k: string; d: number } | null>(`${id}.s`, null);
  const [more, setMore] = useState(limit);
  const val = (r: Any, c: Col) => (c.value ? c.value(r) : r[c.key]);
  const shown = useMemo(() => {
    const t = text.trim().toLowerCase();
    let out = t ? rows.filter((r) => cols.some((c) => String(val(r, c) ?? "").toLowerCase().includes(t))) : rows;
    const c = sort && cols.find((x) => x.key === sort.k);
    if (c && sort) out = [...out].sort((a, b) => { const x = val(a, c) ?? "", y = val(b, c) ?? ""; return (typeof x === "number" && typeof y === "number" ? x - y : String(x).localeCompare(String(y), "fr", { numeric: true })) * sort.d; });
    return out;
  }, [rows, text, sort]); // eslint-disable-line react-hooks/exhaustive-deps
  return <div className="ob-tablebox">{(search || tools) && <div className="ob-tools">{search && <input type="search" aria-label="Filtrer" placeholder="Filtrer…" value={text} onChange={(e) => setText(e.target.value)} />}<span className="ob-count">{shown.length === rows.length ? `${rows.length}` : `${shown.length} sur ${rows.length}`}</span>{tools}</div>}
    <div className="ob-scroll"><table className="ob-table"><thead><tr>{cols.map((c) => <th key={c.key} className={c.num ? "num" : ""} aria-sort={sort?.k === c.key ? (sort.d > 0 ? "ascending" : "descending") : "none"}><button type="button" onClick={() => setSort({ k: c.key, d: sort?.k === c.key ? -sort.d : 1 })}>{c.label}{sort?.k === c.key ? (sort.d > 0 ? " ↑" : " ↓") : ""}</button></th>)}</tr></thead>
      <tbody>{shown.slice(0, more).map((r, i) => <tr key={String(r[rowKey] ?? i)} className={`${onRow ? "act" : ""} ${selected !== undefined && selected === String(r[rowKey]) ? "on" : ""}`} tabIndex={onRow ? 0 : undefined} onClick={() => onRow?.(r)} onKeyDown={(e) => e.key === "Enter" && e.target === e.currentTarget && onRow?.(r)}>{cols.map((c) => <td key={c.key} className={c.num ? "num" : ""}>{c.render ? c.render(r) : r[c.key] == null || r[c.key] === "" ? <span className="ob-dim">inconnu</span> : String(r[c.key])}</td>)}</tr>)}</tbody></table></div>
    {shown.length === 0 && <Empty>{rows.length ? "Aucun élément ne correspond au filtre." : "Aucun élément."}</Empty>}{shown.length > more && <Btn onClick={() => setMore(more + limit)}>Afficher la suite ({shown.length - more})</Btn>}</div>;
}

/** Favori et tags : portent sur la référence de l'objet, dans toutes les vues. */
export function Marks({ refId, label, path }: { refId: string; label: string; path: string }) {
  const { of, save } = useMarks();
  const m = of(refId);
  const [open, setOpen] = useState(false); const [text, setText] = useState("");
  return <span className="ob-marks"><Btn kind="quiet" aria-pressed={!!m?.favorite} title={m?.favorite ? "Retirer des favoris" : "Ajouter aux favoris"} onClick={() => save({ ref: refId, label, path, favorite: !m?.favorite, tags: m?.tags || [] })}><Star size={15} fill={m?.favorite ? "currentColor" : "none"} /></Btn>
    {(m?.tags || []).map((t) => <Pill key={t}><Link to={`/tags?t=${q(t)}`}>{t}</Link><button type="button" aria-label={`Retirer ${t}`} onClick={() => save({ ref: refId, label, path, favorite: !!m?.favorite, tags: m!.tags.filter((x) => x !== t) })}>×</button></Pill>)}
    {open ? <form onSubmit={(e) => { e.preventDefault(); if (text.trim()) save({ ref: refId, label, path, favorite: !!m?.favorite, tags: [...(m?.tags || []), text.trim()] }); setText(""); setOpen(false); }}><input autoFocus aria-label="Nouveau tag" value={text} onChange={(e) => setText(e.target.value)} onBlur={() => !text && setOpen(false)} placeholder="Tag puis Entrée" /></form> : <Btn kind="quiet" title="Ajouter un tag" onClick={() => setOpen(true)}><TagIcon size={14} /></Btn>}</span>;
}

/** Demande au serveur avec état et erreur lisibles. */
export function useAction() {
  const [busy, setBusy] = useState(""); const [error, setError] = useState(""); const [done, setDone] = useState("");
  const run = async <T,>(name: string, fn: () => Promise<T>, ok = ""): Promise<T | undefined> => { setBusy(name); setError(""); setDone(""); try { const r = await fn(); setDone(ok); return r; } catch (e) { setError(why(e)); return undefined; } finally { setBusy(""); } };
  return { busy, error, done, run, post, feedback: <>{error && <Note tone="error">{error}</Note>}{done && <Note tone="ok">{done}</Note>}</> };
}
export function Copy({ text, label = "Copier" }: { text: string; label?: string }) { const [ok, setOk] = useState(false); return <Btn kind="quiet" onClick={() => { void navigator.clipboard.writeText(text).then(() => { setOk(true); setTimeout(() => setOk(false), 1500); }); }}>{ok ? "Copié" : label}</Btn>; }
export function Diff({ text }: { text: string }) { return <pre className="ob-diff">{text.split("\n").slice(0, 6000).map((l, i) => <span key={i} className={l.startsWith("+") && !l.startsWith("+++") ? "a" : l.startsWith("-") && !l.startsWith("---") ? "d" : l.startsWith("@@") ? "h" : l.startsWith("diff ") ? "f" : ""}>{l + "\n"}</span>)}</pre>; }

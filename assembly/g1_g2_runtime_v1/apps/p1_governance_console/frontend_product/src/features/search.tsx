import { useEffect, useMemo, useRef, useState } from "react";
import { ago, type Any, baseName, get, q, useStored, why } from "../shared/api";
import { useMarks } from "../shell/marks";
import { useCwd, useMagasin, useTabs } from "../shell/tabs";
import { allNodes, type Node } from "../workspaces/tree";
import { rust } from "../shared/runtime";
import { TOOL } from "./session";

const plain = (s: string) => s.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();
const TABS: Array<[string, string]> = [["", "Tout"], ["pages", "Rubriques"], ["travail", "Chantiers et agents"], ["contenu", "Dans les conversations"], ["choses", "Dépôts, ressources, fichiers"]];
const group = (i: Any) => (i.kind === "Rubrique" || i.kind === "Favori" ? "pages" : i.kind === "Conversation" ? "contenu" : /Espace|Chantier|Projet|Session|Mission|Agent|Terminal/.test(i.kind) ? "travail" : "choses");

/** Lit la réponse ligne à ligne : les résultats s'affichent pendant que la lecture des journaux continue. */
async function stream(url: string, signal: AbortSignal, on: (x: Any) => void) {
  const r = await fetch(url, { signal, headers: { "X-Obsidia-Environment": "FOUNDER" }, credentials: "same-origin" }); if (!r.ok || !r.body) throw new Error(`HTTP ${r.status}`);
  const rd = r.body.pipeThrough(new TextDecoderStream()).getReader(); let rest = "";
  for (;;) { const { value, done } = await rd.read(); if (done) break; const lines = (rest + value).split("\n"); rest = lines.pop() || ""; lines.filter(Boolean).forEach((l) => on(JSON.parse(l))); } if (rest.trim()) on(JSON.parse(rest));
}

/** Recherche universelle, entièrement locale : rien ne part vers un service externe. */
export function SearchPanel({ founder, tree, onClose }: { founder: boolean; tree: Node[]; onClose: () => void }) {
  const tabs = useTabs(); const marks = useMarks(); const [text, setText] = useState(""); const [items, setItems] = useState<Any[]>([]); const [deep, setDeep] = useState<Any[]>([]); const [files, setFiles] = useState<Any[] | null>(null); const [state, setState] = useState(""); const [reading, setReading] = useState(""); const [at, setAt] = useState(0); const [tab, setTab] = useStored("obsidia.search.tab", ""); const [tool, setTool] = useState(""); const list = useRef<HTMLUListElement>(null);
  const w = text.trim(); const m = useMagasin(); const ou = useCwd(); const folder = founder ? ou : "";
  const espaces = founder && w.length >= 2 ? m.tous().filter((e) => plain(`${e.nom} ${e.projet?.nom || ""} ${e.dossier}`).includes(plain(w))).map((e) => ({ kind: "Espace", label: e.nom, detail: [m.ordre().ouverts.includes(e.id) ? "ouvert" : "fermé, se rouvre tel quel", e.projet?.nom, e.dossier].filter(Boolean).join(" · "), target: "", espace: e.id })) : [];
  const pages = useMemo(() => { const words = plain(w).split(/\s+/).filter(Boolean); if (w.length < 2) return []; const seen = new Set<string>(); return allNodes(tree).filter((e) => { if (!e.node.to || seen.has(e.node.to)) return false; const hay = plain(`${e.node.label} ${e.node.hint || ""} ${e.trail.map((x) => x.label).join(" ")}`); const ok = words.every((x) => hay.includes(x)); if (ok) seen.add(e.node.to); return ok; }).sort((a, b) => Number(plain(b.node.label).startsWith(words[0])) - Number(plain(a.node.label).startsWith(words[0]))).slice(0, 12).map((e) => ({ kind: "Rubrique", label: e.node.label, detail: [e.trail.map((x) => x.label).join(" / "), !plain(e.node.label).includes(plain(w)) && e.node.hint ? `contient : ${e.node.hint.split(" ").filter((x) => plain(w).split(/\s+/).some((y) => plain(x).includes(y))).join(" ")}` : ""].filter((x) => x && x !== "contient : ").join(" · "), target: e.node.to })); }, [w, tree]);
  useEffect(() => {
    setAt(0); setFiles(null); if (w.length < 2) { setItems([]); setState(""); return; }
    if (!founder) { setItems(marks.items.filter((m) => plain(m.label).includes(plain(w))).map((m) => ({ kind: "Favori", label: m.label, detail: "", target: m.path }))); return; }
    let on = true; setState("Recherche…"); const timer = setTimeout(() => { void get<Any>(`/api/ws/search?q=${q(w)}`).then((r) => { if (on) { setItems(r.items); setState(r.partial ? "Service P1 en veille : missions et ressources P1 non comprises." : ""); } }).catch((e) => on && setState(why(e))); }, 200);
    return () => { on = false; clearTimeout(timer); };
  }, [w, founder, marks.items]);
  // Contenu des conversations : lecture des journaux locaux, arrêtée dès que la demande change.
  useEffect(() => {
    setDeep([]); setReading(""); if (!founder || !rust() || w.length < 3 || !["", "contenu"].includes(tab)) return; const stop = new AbortController(); const got: Any[] = [];
    const timer = setTimeout(() => { setReading("Lecture des conversations…"); let last = 0; const show = () => setDeep(got.slice());
      void stream(`/api/ws/search/content?q=${q(w)}${tool ? `&outil=${tool}` : ""}${tab === "contenu" ? "&tout=1" : ""}`, stop.signal, (x) => { if (x.f) { const f = x.f; got.push({ kind: "Conversation", label: f.name, detail: f.excerpt, meta: `${TOOL[f.tool] || f.tool}${f.at ? ` · ${ago(typeof f.at === "number" ? f.at : Date.parse(f.at) / 1000)}` : ""}`, target: `/session/${f.tool}/${f.id}?position=${f.pos}` }); if (Date.now() - last > 120) { last = Date.now(); show(); } } if (x.done) { show(); setReading(`${x.done.files} conversation(s) lue(s)${x.done.unreadable ? `, ${x.done.unreadable} illisible(s)` : ""}${x.done.complete ? "" : ", arrêt à la limite"}`); } }).catch((e) => { if ((e as Error).name !== "AbortError") setReading(why(e)); }); }, 450);
    return () => { clearTimeout(timer); stop.abort(); };
  }, [w, founder, tab, tool]);
  const direct = founder && /^([a-z]:[\\/]|\\\\)/i.test(w) ? [{ kind: "Dossier", label: baseName(w), detail: w, target: `/fichiers?chemin=${q(w)}` }] : [];
  const all: Any[] = [...espaces, ...direct, ...pages, ...items, ...(files || []), ...(tab === "contenu" ? deep : deep.slice(0, 8))].filter((i) => !tab || !founder || group(i) === tab || (direct as Any[]).includes(i));
  const go = (i: Any, e?: { ctrlKey: boolean; shiftKey: boolean }) => { onClose(); if (i.espace) return m.activer(i.espace); if (founder && e?.shiftKey) return void m.panneaux.ouvrir(m.ordre().actif, { outil: "page", cle: i.target.split("?")[0], titre: i.label, path: i.target }); tabs.open(i.target, { newTab: !!e?.ctrlKey }); };
  useEffect(() => { list.current?.children[at]?.scrollIntoView({ block: "nearest" }); }, [at]);
  const inFiles = () => { setFiles([]); setState("Recherche dans les fichiers…"); void get<Any>(`/api/ws/files/search?root=${q(folder)}&q=${q(w)}`).then((r) => { setFiles(r.items.slice(0, 60).map((f: Any) => ({ kind: f.dir ? "Dossier" : "Fichier", label: f.name, detail: f.path, target: f.dir ? `/fichiers?chemin=${q(f.path)}` : `/fichier?chemin=${q(f.path)}` }))); setState(r.complete ? "" : "Recherche de fichiers arrêtée à sa limite."); }).catch((e) => setState(why(e))); };
  return <div className="ob-modal-back" onMouseDown={(e) => e.target === e.currentTarget && onClose()}><section className="ob-palette" role="dialog" aria-modal="true" aria-label="Recherche"><input autoFocus type="search" aria-label="Recherche" placeholder={founder ? "Chantier, agent, phrase d’une conversation, dépôt, rubrique, chemin…" : "Rubriques et favoris…"} value={text} onChange={(e) => setText(e.target.value)} onKeyDown={(e) => { if (e.key === "Escape") onClose(); if (e.key === "ArrowDown") { e.preventDefault(); setAt(Math.min(at + 1, all.length - 1)); } if (e.key === "ArrowUp") { e.preventDefault(); setAt(Math.max(0, at - 1)); } if (e.key === "Enter" && all[at]) go(all[at], e); }} />
    {founder && <div className="ob-tools">{TABS.map(([k, l]) => <button key={k} type="button" className={`ob-chip ${tab === k ? "on" : ""}`} aria-pressed={tab === k} onClick={() => setTab(k)}>{l}</button>)}{tab === "contenu" && <select aria-label="Outil" value={tool} onChange={(e) => setTool(e.target.value)}><option value="">Tous les outils</option>{["claude", "codex", "agy"].map((k) => <option key={k} value={k}>{TOOL[k]}</option>)}</select>}</div>}
    <ul ref={list}>{all.slice(0, 200).map((i, n) => <li key={n}><button type="button" className={`${n === at ? "on" : ""} ${i.kind === "Conversation" ? "deep" : ""}`} onMouseMove={() => at !== n && setAt(n)} onClick={(e) => go(i, e)}><small>{i.meta || i.kind}</small><strong>{i.label || "Sans titre"}</strong><span>{i.detail}</span></button></li>)}</ul>
    <p>{[state || (w.length < 2 ? "Deux caractères au moins ; trois pour lire dans les conversations. Tout reste sur cet ordinateur. Ctrl : nouvel onglet. Maj : à côté." : `${all.length} résultat(s)`), reading].filter(Boolean).join(" · ")}{founder && folder && w.length >= 2 && files === null && <> · <button type="button" className="ob-link" onClick={inFiles}>Chercher « {w} » dans {baseName(folder)}</button></>}</p></section></div>;
}

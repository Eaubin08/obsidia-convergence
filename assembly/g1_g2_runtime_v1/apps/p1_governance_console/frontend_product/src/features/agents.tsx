import { useEffect, useMemo, useState, useRef } from "react";
import { Link } from "react-router-dom";
import { ago, type Any, baseName, num, post, q, usePoll, useStored, useViewState, when } from "../shared/api";
import { Btn, Copy, Empty, Field, Head, Marks, Note, Pill, Props, State, Table, Tabs, useAction } from "../shared/ui";
import { useMenu } from "../shared/menu";
import { useActions, useLive } from "../shell/live";
import { useDock } from "../shell/dock";
import { Inspector } from "../shell/slots";
import { useTabs } from "../shell/tabs";
import { DataView } from "./work";

/** Six états, repris tels que l'hôte les établit. Le voyant n'est jamais seul : le mot l'accompagne. */
export const ETAT: Record<string, { label: string; tone: "" | "ok" | "warn" | "bad" | "info"; dot: string; what: string }> = {
  ATTEND: { label: "Vous attend", tone: "warn", dot: "WAITING", what: "Une question ou une permission bloque la suite." }, TRAVAILLE: { label: "Travaille", tone: "ok", dot: "WORKING", what: "L’outil produit ou exécute en ce moment." }, OUVERT: { label: "Ouvert sans activité", tone: "info", dot: "IDLE", what: "La fenêtre est ouverte, rien n’est en cours." },
  REPRENDRE: { label: "À reprendre", tone: "", dot: "", what: "Fermé, la conversation peut être rouverte." }, INCONNU: { label: "État inconnu", tone: "", dot: "", what: "Codex et AGY ne publient pas l’état de leurs conversations." }, TERMINE: { label: "Terminé", tone: "", dot: "", what: "Marqué terminé par vous, ou programme arrêté." },
};
const ORDER = Object.keys(ETAT); const OPEN: Record<string, boolean> = { ATTEND: true, TRAVAILLE: true, OUVERT: true, REPRENDRE: true };
export const Etat = ({ a }: { a: Any }) => <span className="ob-etat" title={`${ETAT[a.etat]?.what || ""} ${a.etat_source || ""}`}><span className={`ob-dot ${ETAT[a.etat]?.dot || ""}`} />{ETAT[a.etat]?.label || a.etat}</span>;

/** Une seule liste d'agents pour l'accueil, les agents et les chantiers. */
export function useAgents() {
  const live = useLive(); const s = usePoll<{ items: Any[]; claude_live_observable: boolean }>("/api/ws/agents", 9000); const mark = live.sessions.map((x) => `${x.id}${x.activity}${x.alive}`).join(); const { refresh } = s;
  useEffect(() => { if (s.data) refresh(); }, [mark]); // eslint-disable-line react-hooks/exhaustive-deps
  // Au démarrage, Claude Code met quelques secondes à dire quelles conversations sont ouvertes : on relit sans attendre le tour suivant.
  const tries = useRef(0); useEffect(() => { if (!s.data || s.data.claude_live_observable || tries.current >= 6) return; const t = window.setTimeout(() => { tries.current++; refresh(); }, 1500); return () => clearTimeout(t); }, [s.data, refresh]);
  return s;
}
/** Écrit un lot de rangement. Tout ou rien ; chaque lot s'annule depuis l'historique de rangement. */
export const organise = (label: string, actions: Any[]) => post<Any>("/api/ws/organisation", { label, actions });

/** Action principale d'un agent : elle dépend de son état réel, et ne promet que ce que l'outil permet. */
export function useAgentAction() {
  const dock = useDock(); const tabs = useTabs(); const { quick, launch } = useActions();
  return (a: Any): { label: string; run: () => void; hint?: string } => {
    if (a.terminal && a.alive) return { label: a.etat === "ATTEND" ? "Répondre" : "Ouvrir", run: () => dock.focus(a.terminal) };
    if (a.alive && a.live_kind === "background" && a.live_id) return { label: "Rejoindre", run: () => launch({ kind: "claude", attach: a.live_id, native_id: a.id, cwd: a.cwd, title: a.name }) };
    if (a.alive) return { label: "Lire", hint: "Ouvert dans un autre terminal : répondez dans sa fenêtre, lisez ici", run: () => tabs.open(a.target) };
    if (a.resume && a.agent) return { label: "Reprendre", hint: "Rouvre la même conversation dans un terminal", run: () => quick(a.tool, a.cwd, { resume: a.id, title: a.name }) };
    return { label: "Lire", run: () => tabs.open(a.target) };
  };
}
const where = (a: Any) => a.chantiers?.map((c: Any) => c.name).join(", ") || (a.cwd ? baseName(a.cwd) : "dossier inconnu");

export function AgentRow({ a, on, pick, hide }: { a: Any; on?: boolean; pick?: (a: Any) => void; hide?: "chantier" | "etat" }) {
  const main = useAgentAction()(a); const tabs = useTabs();
  return <li className={`ob-agent ${on ? "on" : ""}`}><button type="button" className="ob-agent-body" aria-pressed={pick ? !!on : undefined} onClick={() => (pick ? pick(a) : tabs.open(a.target))} onDoubleClick={() => tabs.open(a.target)}><strong>{a.name}</strong><small>{a.label}{hide !== "chantier" && ` · ${where(a)}`}{a.name_kind === "PROPOSE" && " · titre proposé"}</small></button>{hide !== "etat" ? <Etat a={a} /> : <span />}<time title={when(a.updated_at)}>{ago(a.updated_at)}</time><Btn kind={a.etat === "ATTEND" ? "primary" : ""} title={main.hint} onClick={main.run}>{main.label}</Btn></li>;
}

/** Détails techniques : dans l'inspecteur seulement, jamais dans la liste. */
export function AgentInspector({ a, changed }: { a: Any; changed: () => void }) {
  const act = useAction(); const tabs = useTabs(); const { ask } = useActions(); const o = usePoll<Any>("/api/ws/organisation"); const [name, setName] = useState<string | null>(null); const main = useAgentAction()(a);
  useEffect(() => setName(null), [a.key]);
  const go = (label: string, ops: Any[], ok: string) => act.run("org", async () => { await organise(label, ops); setName(null); changed(); o.refresh(); }, ok); const mine = new Set((a.chantiers || []).map((c: Any) => c.id));
  const BASIS: Record<string, string> = { MANUEL: "rattaché par vous", SUGGESTION_CONFIRMEE: "proposition confirmée par vous", LANCE_DANS_LE_CHANTIER: "lancé depuis ce chantier", DOSSIER: "travaille dans un dossier du chantier" };
  return <Inspector><h2>{a.name}</h2><div className="ob-actions"><Btn kind="primary" title={main.hint} onClick={main.run}>{main.label}</Btn><Btn onClick={() => tabs.open(a.target)}>Historique</Btn><Btn onClick={() => ask({ label: a.name, cwd: a.cwd, text: a.objective || "" })}>Demander</Btn></div>{act.feedback}
    <Props rows={[["État", <Etat key="e" a={a} />], ["D’après", a.etat_source], ["En attente depuis", a.etat === "ATTEND" ? when(a.waiting?.at || a.updated_at) : undefined], ["Outil", a.label], ["Dossier", a.cwd ? <Link key="d" to={`/fichiers?chemin=${q(a.cwd)}`}>{a.cwd}</Link> : "inconnu"], ["Branche", a.branch], ["Modèle", a.model], ["Début", when(a.started_at)], ["Dernière activité", when(a.updated_at)], ["Sous-agents", a.subagents || undefined], ["Première demande", a.objective ? <span key="o" className="ob-clip">{a.objective}</span> : undefined]]} />
    <form className="ob-form" onSubmit={(e) => { e.preventDefault(); void go("Renommer", [{ op: "alias", ref: a.key, name: name ?? "" }], "Nom enregistré dans Obsidia. L’outil garde le sien."); }}><Field label="Nom dans Obsidia"><input value={name ?? (a.name_kind === "ALIAS" ? a.name : "")} placeholder={a.name} maxLength={160} onChange={(e) => setName(e.target.value)} /></Field>{name !== null && <button className="ob-btn">{name.trim() ? "Renommer" : "Reprendre le nom de l’outil"}</button>}</form>
    <Props rows={[["Nom donné par l’outil", a.native_title || "aucun"], ["Identifiant natif", a.id ? <span key="i" className="ob-id"><code>{a.id}</code><Copy text={a.id} label="Copier" /></span> : "pas encore connu"]]} />
    <h3>Chantiers</h3>{a.chantiers?.length ? <ul className="ob-plain">{a.chantiers.map((c: Any) => <li key={c.id}><Link to={`/chantier/${q(c.id)}`}>{c.name}</Link> <small>{BASIS[c.basis] || c.basis}{c.evidence ? ` : ${c.evidence}` : ""}</small> <button type="button" className="ob-link" onClick={() => void go("Détacher", [c.basis === "DOSSIER" ? { op: "refuser", ref: a.key, chantier: c.id } : { op: "delier", ref: a.key, chantier: c.id }], "Détaché.")}>Détacher</button></li>)}</ul> : <Empty>Rattaché à aucun chantier.</Empty>}
    <select aria-label="Rattacher à un chantier" value="" onChange={(e) => e.target.value && void go("Rattacher", [{ op: "lier", ref: a.key, chantier: e.target.value, label: a.name }], "Rattaché.")}><option value="">Rattacher à un chantier…</option>{(o.data?.chantiers || []).filter((c: Any) => !c.archived && !mine.has(c.id)).map((c: Any) => <option key={c.id} value={c.id}>{c.name}</option>)}</select>
    <div className="ob-actions">{!a.alive && <Btn onClick={() => void go(a.etat === "TERMINE" ? "Rouvrir" : "Terminer", [{ op: "termine", ref: a.key, on: a.etat !== "TERMINE" }], a.etat === "TERMINE" ? "Remis à reprendre." : "Marqué terminé.")}>{a.etat === "TERMINE" ? "Remettre à reprendre" : "Marquer terminé"}</Btn>}<Marks refId={`session:${a.tool}:${a.id}`} label={a.name} path={a.target} /></div></Inspector>;
}

const VIEWS: Array<[string, string]> = [["etat", "Par état"], ["chantier", "Par chantier"], ["outil", "Par outil"], ["activite", "Par activité"], ["outils", "Outils installés"]];
const age = (t: number) => { const d = (Date.now() / 1000 - t) / 86400; return d < 1 ? "Aujourd’hui" : d < 2 ? "Hier" : d < 7 ? "Cette semaine" : d < 31 ? "Ce mois-ci" : "Plus ancien"; };
/** Liste groupée : les groupes éteints restent repliés, avec leur nombre. */
export function AgentGroups({ items, view, picked, pick, id }: { items: Any[]; view: string; picked: string; pick: (a: Any) => void; id: string }) {
  const [open, setOpen] = useViewState<Record<string, boolean>>(`${id}.open`, {}); const [more, setMore] = useState<Record<string, number>>({});
  const groups = useMemo(() => { const m = new Map<string, { label: string; items: Any[]; order: number }>(); const put = (k: string, label: string, a: Any, order: number) => { const g = m.get(k) || { label, items: [], order }; g.items.push(a); m.set(k, g); }; for (const a of items) { if (view === "chantier") { if (a.chantiers?.length) a.chantiers.forEach((c: Any) => put(c.id, c.name, a, 0)); else put("", "Sans chantier", a, 1); } else if (view === "outil") put(a.tool, a.label, a, 0); else if (view === "activite") { const k = age(a.updated_at || 0); put(k, k, a, -(a.updated_at || 0)); } else put(a.etat, ETAT[a.etat]?.label || a.etat, a, ORDER.indexOf(a.etat)); } return [...m].map(([k, g]) => ({ k, ...g })).sort((a, b) => a.order - b.order || (view === "chantier" ? (b.items[0].updated_at || 0) - (a.items[0].updated_at || 0) : 0)); }, [items, view]);
  return <>{groups.map((g, i) => { const on = open[view + g.k] ?? (view === "etat" ? !!OPEN[g.k] || !groups.some((x) => OPEN[x.k]) && i === 0 : i < 3); const n = more[g.k] || 25; return <section key={g.k} className="ob-agroup"><button type="button" className="ob-agroup-head" aria-expanded={on} onClick={() => setOpen({ ...open, [view + g.k]: !on })}><span aria-hidden>{on ? "−" : "+"}</span><strong>{g.label}</strong><i>{g.items.length}</i>{view === "etat" && <small>{ETAT[g.k]?.what}</small>}</button>{on && <><ul className="ob-agents">{g.items.slice(0, n).map((a) => <AgentRow key={a.key} a={a} on={picked === a.key} pick={pick} hide={view === "etat" ? "etat" : view === "chantier" ? "chantier" : undefined} />)}</ul>{g.items.length > n && <Btn kind="quiet" onClick={() => setMore({ ...more, [g.k]: n + 50 })}>Afficher la suite ({g.items.length - n})</Btn>}</>}</section>; })}</>;
}

export function AgentsPage({ params }: { params: URLSearchParams }) {
  const s = useAgents(); const live = useLive(); const menu = useMenu(); const { launch, quick } = useActions(); const [saved, setView] = useStored("obsidia.agents.view", "etat"); const asked = params.get("vue") || ""; const [over, setOver] = useViewState("agents.view", ""); const view = over || ({ terminaux: "outil", agents: "etat" } as Record<string, string>)[asked] || (VIEWS.some((v) => v[0] === asked) ? asked : saved);
  const [text, setText] = useViewState("agents.q", ""); const [picked, setPicked] = useViewState("agents.pick", ""); const w = text.trim().toLowerCase(); const all = s.data?.items || []; const items = w ? all.filter((a) => `${a.name} ${a.native_title} ${a.label} ${a.cwd} ${a.branch} ${a.model} ${a.id} ${where(a)}`.toLowerCase().includes(w)) : all; const one = all.find((a) => a.key === picked); const count = (k: string) => all.filter((a) => a.etat === k).length;
  return <><Head title="Agents" sub={s.data ? `${count("ATTEND")} vous attendent, ${count("TRAVAILLE")} travaillent, ${count("OUVERT")} ouverts sans activité.` : "Lecture des conversations…"} actions={<><Btn kind="primary" disabled={!live.kinds.length} onClick={(e) => menu(e, [{ title: "Ouvrir dans le dossier personnel" }, ...live.kinds.filter((k) => k.present && k.agent).map((k) => ({ label: k.label, run: () => (k.id === "ollama" ? launch({ kind: k.id }) : quick(k.id, "")) })), "-", { label: "Autre dossier, modèle, permissions…", run: () => launch() }])}>Nouvel agent</Btn><Link className="ob-btn" to="/ranger">Ranger</Link></>} />
    <Tabs items={VIEWS} value={view} onChange={(v) => { setOver(v); if (v !== "outils") setView(v); }} />
    {view === "outils" ? <InstalledTools /> : <><div className="ob-tools"><input type="search" aria-label="Filtrer les agents" placeholder="Nom, chantier, dossier, modèle…" value={text} onChange={(e) => setText(e.target.value)} /><span className="ob-count">{w ? `${items.length} sur ${all.length}` : `${all.length} conversations et terminaux`}</span><Link to="/activite">Toute l’activité</Link></div><State s={s} what="Agents" />{s.data && !s.data.claude_live_observable && <Note tone="warn">Claude Code n’a pas rendu la liste de ses conversations ouvertes : leur état peut être en retard.</Note>}<AgentGroups id="agents" items={items} view={view} picked={picked} pick={(a) => setPicked(a.key === picked ? "" : a.key)} />{s.data && !items.length && <Empty>{w ? "Aucun agent ne correspond." : "Aucune conversation trouvée sur cet ordinateur."}</Empty>}</>}
    {one && <AgentInspector a={one} changed={s.refresh} />}</>;
}
function InstalledTools() {
  const s = usePoll<Any>("/api/ws/sessions"); const act = useAction(); const [quota, setQuota] = useState<Any>();
  return <><State s={s} what="Outils" /><Table id="kinds" search={false} rows={s.data?.kinds || []} cols={[{ key: "label", label: "Outil" }, { key: "present", label: "Présence", render: (k) => <Pill tone={k.present ? "ok" : ""}>{k.present ? "installé" : "introuvable"}</Pill> }, { key: "r", label: "Reprise", render: (k) => (k.resume ? "oui" : "non") }, { key: "w", label: "Attente détectée", render: (k) => k.support?.waiting || "sans objet" }, { key: "u", label: "Quota", render: (k) => (k.id === "agy" && k.present ? <Btn kind="quiet" onClick={() => void act.run("quota", async () => setQuota(await post("/api/ws/quota/agy", {})))}>{act.busy ? "Lecture…" : "Interroger AGY"}</Btn> : k.support?.quota || "sans objet") }]} />{act.feedback}{quota && (quota.observable ? <DataView data={quota.usage || { Texte: quota.text }} /> : <Note tone="warn">AGY n’a pas rendu son quota : {quota.reason}</Note>)}<p className="ob-dim">{num((s.data?.kinds || []).filter((k: Any) => k.present).length)} outils installés. Chacun garde sa propre connexion.</p></>;
}

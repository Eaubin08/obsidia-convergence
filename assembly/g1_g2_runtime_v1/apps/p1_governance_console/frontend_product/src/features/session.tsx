import { useEffect, useMemo, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { Pause, Play, Square, OctagonX } from "lucide-react";
import { ago, type Any, api, baseName, bytes, get, num, post, q, usePoll, useViewState, when, why } from "../shared/api";
import { Btn, Copy, Diff, Empty, Head, Marks, Modal, Note, Pill, Props, State, Tabs, useAction } from "../shared/ui";
import { useActions, useLive } from "../shell/live";
import { Explorer, Inspector } from "../shell/slots";
import { AgentInspector, useAgents } from "./agents";
import { EtatIcon } from "../shared/etat";
import { motDe, situation, SITUATIONS } from "../lib/travaux";
import { useTabTitle } from "../shell/tabs";
import { ACTIVITY } from "../shell/Shell";
import { LiveTerminal } from "./terminal";
import { useDock } from "../shell/dock";

export const TOOL: Record<string, string> = { claude: "Claude Code", codex: "Codex", agy: "AGY", obsidia: "Obsidia" };
const KIND: Record<string, string> = { user: "Vous", assistant: "Réponse", thinking: "Réflexion", tool_call: "Appel d’outil", tool_result: "Résultat", system: "Système", error: "Erreur", usage: "Mesure" };
const CATS: Array<[string, string, (e: Any) => boolean]> = [
  ["tout", "Tout", (e) => e.kind !== "usage"], ["messages", "Messages", (e) => e.kind === "user" || e.kind === "assistant"], ["modele", "Modèle", (e) => e.kind === "thinking" || e.kind === "assistant"],
  ["fichiers", "Fichiers", (e) => e.kind === "tool_call" && (!!e.files?.length || /read|glob|grep|edit|write|view_file|list_dir/i.test(e.tool))], ["terminal", "Terminal", (e) => e.kind === "tool_call" && !!e.command], ["reseau", "Réseau", (e) => e.kind === "tool_call" && /web|fetch|url|browser|search_web/i.test(e.tool)],
  ["mcp", "MCP", (e) => e.kind === "tool_call" && /mcp/i.test(e.tool)], ["agents", "Sous-agents", (e) => e.kind === "tool_call" && /^(agent|task|spawn_agent|invoke_subagent|send_message)/i.test(e.tool)], ["skills", "Skills", (e) => !!e.skill], ["tests", "Tests", (e) => !!e.is_test], ["erreurs", "Erreurs", (e) => e.kind === "error" || !!e.is_error],
];

/** Texte long abrégé à l’écran ; le contenu complet reste à un clic. */
function Body({ text }: { text: string }) { const [all, setAll] = useState(false); const cut = !all && text.length > 6000; return <><pre>{cut ? text.slice(0, 6000) : text}</pre>{cut && <button type="button" className="ob-btn quiet" onClick={() => setAll(true)}>Afficher les {num(text.length)} caractères</button>}</>; }

export function EventLog({ tool, id, subagent = "", live, focus }: { tool: string; id: string; subagent?: string; live?: boolean; focus?: number }) {
  const [aim, setAim] = useState(focus); useEffect(() => setAim(focus), [focus]); const target = useRef<HTMLElement>(null);
  const [cat, setCat] = useViewState(`log.cat.${subagent}`, "tout"); const [text, setText] = useState("");
  const [items, setItems] = useState<Any[]>([]); const [total, setTotal] = useState(0); const [error, setError] = useState(""); const base = `/api/ws/sessions/native/${tool}/${id}/log?subagent=${q(subagent)}`;
  const end = useRef<HTMLDivElement>(null); const stick = useRef(true); const last = useRef(-1);
  useEffect(() => {
    let on = true, timer = 0; last.current = -1; setItems([]); if (aim !== undefined) stick.current = false;
    const run = async () => {
      try { const r = await get<{ total: number; items: Any[] }>(last.current < 0 ? (aim === undefined ? `${base}&limit=150` : `${base}&before=${aim + 40}&limit=90`) : `${base}&after=${last.current}&limit=2000`); if (!on) return; setTotal(r.total); setError(""); if (r.items.length) { const first = last.current < 0; last.current = r.items[r.items.length - 1].i; setItems((old) => (first ? r.items : [...old, ...r.items])); } }
      catch (e) { if (on) setError(why(e)); }
      if (on && live && aim === undefined) timer = window.setTimeout(run, 3000);
    };
    void run(); return () => { on = false; clearTimeout(timer); };
  }, [base, live, aim]);
  useEffect(() => { if (aim !== undefined) { target.current?.scrollIntoView({ block: "center" }); return; } if (stick.current) end.current?.scrollIntoView({ block: "end" }); }, [items.length]);
  const older = async () => { stick.current = false; const r = await get<{ items: Any[] }>(`${base}&before=${items[0].i}&limit=600`); setItems((o) => [...r.items, ...o]); };
  const test = CATS.find((c) => c[0] === cat)![2]; const needle = text.toLowerCase();
  const shown = items.filter((e) => test(e) && (!needle || `${e.text} ${e.tool || ""} ${e.command || ""}`.toLowerCase().includes(needle)));
  const results = useMemo(() => new Map(items.filter((e) => e.kind === "tool_result" && e.call_id).map((e) => [e.call_id, e])), [items]);
  return <div className="ob-log"><div className="ob-tools"><select aria-label="Catégorie d’activité" value={cat} onChange={(e) => setCat(e.target.value)}>{CATS.map(([k, l]) => <option key={k} value={k}>{l}</option>)}</select><input type="search" aria-label="Filtrer le journal" placeholder="Filtrer le journal chargé…" value={text} onChange={(e) => setText(e.target.value)} /><span className="ob-count">{shown.length} affichés, {items.length} chargés sur {total}</span></div>
    {error && <Note tone="error">{error}</Note>}{aim !== undefined && <div className="ob-actions"><span className="ob-dim">Passage trouvé par la recherche.</span><Btn onClick={() => { stick.current = true; setAim(undefined); }}>Aller à la fin de la conversation</Btn></div>}
    <div className="ob-log-body" onScroll={(e) => { const x = e.currentTarget; stick.current = x.scrollHeight - x.scrollTop - x.clientHeight < 60; }}>{items.length > 0 && items[0].i > 0 && <Btn onClick={() => void older()}>Charger ce qui précède</Btn>}
      {shown.map((e) => { const res = e.kind === "tool_call" && e.call_id ? results.get(e.call_id) : null; const long = e.text?.length > 1200 || ["thinking", "tool_result", "system"].includes(e.kind);
        return <article key={e.i} ref={e.i === aim ? target : undefined} className={`ob-ev ${e.kind} ${e.is_error ? "error" : ""} ${e.i === aim ? "aim" : ""}`}><header><strong>{KIND[e.kind] || e.kind}{e.tool ? ` · ${e.tool}` : ""}</strong>{e.is_test && <Pill tone="info">test</Pill>}{e.skill && <Pill>{e.skill}</Pill>}{res && e.at && res.at && <small>{Math.max(0, res.at - e.at).toFixed(1).replace(".", ",")} s</small>}{res?.is_error && <Pill tone="bad">erreur</Pill>}<time>{when(e.at)}</time></header>
          {e.command ? <code>{e.command}</code> : e.path ? <Link to={`/fichier?chemin=${q(e.path)}`}>{e.path}</Link> : null}{e.kind === "tool_call" ? <details><summary>Paramètres</summary><Body text={e.text || ""} /></details> : long ? <details open={e.kind === "assistant" || e.is_error || e.i === aim}><summary>{e.text.slice(0, 160)}</summary><Body text={e.text || ""} /></details> : <Body text={e.text || ""} />}</article>; })}<div ref={end} /></div></div>;
}

function Usage({ u }: { u?: Any }) {
  if (!u) return null; if (!u.observable) return <Empty>Aucune consommation inscrite dans le journal.</Empty>;
  const limits = u.rate_limits ? Object.entries(u.rate_limits as Any).filter(([, v]) => v && typeof v === "object" && "used_percent" in (v as Any)) as Array<[string, Any]> : [];
  return <Props rows={[["Modèle", Object.keys(u.models || {}).join(", ") || "inconnu"], ["Contexte (dernier appel)", `${num(u.context_tokens)} jetons${u.context_window ? ` sur ${num(u.context_window)}` : " ; taille de fenêtre inconnue"}`], ["Jetons d’entrée", num(u.input_tokens)], ["Lus en cache", num(u.cache_read_tokens)], ["Jetons de sortie", num(u.output_tokens)], ["Appels au modèle", u.requests == null ? undefined : num(u.requests)], ...(limits.length ? limits.map(([k, v]) => [`Quota ${k}`, `${v.used_percent} % utilisé${v.window_minutes ? ` (fenêtre ${v.window_minutes} min)` : ""}`] as [string, string]) : [["Quota", "inconnu ici"] as [string, string]])]} />;
}

function GitPane({ cwd }: { cwd: string }) {
  const f = usePoll<Any>(cwd ? `/api/ws/files/list?path=${q(cwd)}` : null); const repo = f.data?.repo as string | undefined;
  const d = usePoll<Any>(repo ? `/api/ws/git/diff?path=${q(repo)}` : null, 15000); const g = usePoll<Any>(repo ? `/api/ws/git/detail?path=${q(repo)}` : null, 30000);
  if (f.data && !repo) return <Empty>Le dossier de travail n’est pas dans un dépôt Git.</Empty>;
  return <><State s={g} what="Git" />{g.data && <p><Link to={`/git?repo=${q(repo!)}`}>{g.data.name}</Link> · {g.data.branch} · {g.data.changes ?? "?"} fichier(s) modifié(s)</p>}{d.data && (d.data.text ? <Diff text={d.data.text} /> : <Empty>Aucune différence avec le dernier commit (fichiers nouveaux non suivis exclus).</Empty>)}</>;
}

export function SessionPage({ tool, id, position }: { tool: string; id: string; position?: string }) {
  const ag = useAgents(); const a = ag.data?.items.find((x) => (tool === "obsidia" ? x.terminal === id : x.tool === tool && x.id === id)); const spot = usePoll<Any>(position && tool !== "obsidia" ? `/api/ws/sessions/native/${tool}/${id}/at/${position}` : null);
  const here = tool === "obsidia"; const live = useLive(); const dock = useDock(); const { launch, ask } = useActions(); const act = useAction();
  const local = usePoll<Any>(here ? `/api/ws/sessions/here/${id}` : null, 5000);
  const s: any = here ? live.sessions.find((x) => x.id === id) || local.data : undefined;
  const nTool = here ? s?.kind : tool; const nId = here ? s?.native_id : id; const readable = ["claude", "codex", "agy"].includes(nTool) && !!nId;
  const native = usePoll<Any>(readable ? `/api/ws/sessions/native/${nTool}/${nId}` : null, 12000);
  const [tab, setTab] = useViewState("onglet", here ? "session" : "journal"); const [sub, setSub] = useViewState("sous", ""); const [confirm, setConfirm] = useState<"" | "stop" | "handoff">("");
  const digest = usePoll<Any>(readable && native.data ? `/api/ws/sessions/native/${nTool}/${nId}/digest` : null, 15000);
  const subs = usePoll<{ items: Any[] }>(readable && native.data ? `/api/ws/sessions/native/${nTool}/${nId}/subagents` : null, 20000);
  const res = usePoll<Any>(here && s?.alive && tab === "ressources" ? `/api/ws/sessions/here/${id}/resources` : null, 4000);
  const missions = usePoll<Any>("/api/v16/missions?environment=FOUNDER");
  const n = native.data; const title = a?.name || s?.title || n?.title || id; useTabTitle(a?.name || s?.title || n?.title);
  const cwd = s?.cwd || n?.cwd || ""; const alive = here ? !!s?.alive : !!n?.live; const d = digest.data;
  const doIt = (a: string) => act.run(a, async () => { await post(`/api/ws/sessions/here/${id}/${a}`, {}); live.refresh(); local.refresh(); });
  const attach = async (files: FileList | File[] | null) => { for (const f of Array.from(files || [])) await act.run("fichier", () => api(`/api/ws/sessions/here/${id}/attachments/add?name=${q(f.name || "image.png")}`, { method: "POST", body: f, headers: { "Content-Type": "application/octet-stream" } }), "Chemin du fichier inscrit dans l’invite. Validez vous-même l’envoi."); };
  const pick = useRef<HTMLInputElement>(null);
  if (here && !s) return <><Head title="Session" /><State s={local} what="Session" /></>;
  if (!here && !n) return <><Head title={TOOL[tool] || tool} /><State s={native} what="Session" /></>;
  const facts: Array<[string, React.ReactNode]> = [["Agent", s?.label || TOOL[nTool]], ["État", s ? `${ACTIVITY[s.activity] || s.activity}${s.state !== "RUNNING" ? ` · ${STATE[s.state] || s.state}` : ""}` : n?.live ? `ouverte dans l’outil${n.live_state ? ` (${n.live_state})` : ""}` : n?.live_known ? "fermée" : "inconnu : l’outil ne le publie pas"], ["Source de l’état", s?.basis === "hook" ? "Événements de Claude Code" : s ? "Sortie du terminal" : n?.live_known ? "Commande « claude agents »" : "Journal local"],
    ["Chantiers", a?.chantiers?.length ? a.chantiers.map((c: Any) => c.name).join(", ") : "aucun"], ["Mission", s?.mission_id || "non rattachée"], ["Mandat", "aucun déclaré"], ["Dossier", cwd ? <Link to={`/fichiers?chemin=${q(cwd)}`}>{cwd}</Link> : "inconnu"], ["Branche au lancement", n?.branch || "inconnue"], ["Modèle", n?.model || s?.model || "inconnu"], ["Permissions", n?.permission_mode || s?.mode || "réglage de l’outil"], ["Machine", s?.machine || "machine locale"], ["Processus", s?.pid || n?.pid || "inconnu"], ["Version", n?.version || "inconnue"], ["Début", when(s?.created_at || n?.started_at)], ["Fin", s?.ended_at ? when(s.ended_at) : undefined], ["Dernière activité", ago(n?.updated_at || s?.last_output_at)], ["Identifiant natif", nId || "pas encore connu"], ["Objectif", s?.objective || n?.objective]];
  const items: Array<[string, string, (number | string)?]> = [...(here ? [["session", s.agent ? "Session interactive" : "Terminal"] as [string, string]] : []), ...(readable ? [["journal", "Historique"], ["sous", "Sous-agents", subs.data?.items.length ?? ""], ["outils", "Appels d’outils", d?.tools.reduce((a: number, x: Any) => a + x.calls, 0) ?? ""], ["fichiers", "Fichiers", d?.files.length ?? ""]] as Array<[string, string, (number | string)?]> : []), ["git", "Git et diff"], ...(readable ? [["tests", "Tests", d?.tests.length ?? ""] as [string, string, number | string]] : []), ["ressources", "Ressources"], ["mission", "Mission"], ["preuves", "Preuves"], ["fiche", "Fiche technique"]];
  return <div className={`ob-session ${tab === "session" ? "fill" : ""}`} onPaste={(e) => { const f = Array.from(e.clipboardData.files); if (here && s.can?.attach_file && f.length) { e.preventDefault(); void attach(f); } }} onDragOver={(e) => here && s.can?.attach_file && e.preventDefault()} onDrop={(e) => { if (here && s.can?.attach_file && e.dataTransfer.files.length) { e.preventDefault(); void attach(e.dataTransfer.files); } }}>
    <div className="ob-bar"><div><h1>{title}</h1><Pill tone={s?.activity === "WAITING" ? "warn" : alive ? "ok" : ""}>{facts[1][1]}</Pill></div>
      <div className="ob-actions"><Btn kind={tab === "ou" ? "on" : ""} disabled={!readable} title={readable ? "" : "Aucun journal lisible pour cet outil"} onClick={() => setTab("ou")}>Où en est-il ?</Btn>
        {here && alive && <><Btn title="Envoie l’interruption propre à l’outil ; la session reste ouverte" onClick={() => void doIt("interrupt")}><OctagonX size={14} /> Interrompre</Btn>{s.can.resume_process ? <Btn onClick={() => void doIt("resume")}><Play size={14} /> Reprendre</Btn> : <Btn title="Suspend les processus sur la machine ; un appel réseau en cours peut expirer" onClick={() => void doIt("pause")}><Pause size={14} /> Suspendre</Btn>}<Btn kind="danger" onClick={() => setConfirm("stop")}><Square size={13} /> Arrêter</Btn>{s.can.attach_file && <><Btn onClick={() => pick.current?.click()}>Joindre</Btn><input ref={pick} type="file" multiple hidden onChange={(e) => { void attach(e.target.files); e.target.value = ""; }} /></>}</>}
        {here && tab === "session" && !dock.visible(id) && <Btn title="Le terminal passe dans la zone du bas et libère le centre. Le programme continue" onClick={() => dock.focus(id)}>Placer en bas</Btn>}{a && a.agent && !a.outside && <Link className="ob-btn" title="Prépare un texte de reprise pour un autre assistant. Rien ne part sans votre accord" to={`/relais?de=${q(a.key)}`}>Passer le relais</Link>}{here && s.can?.handoff && <Btn onClick={() => setConfirm("handoff")}>Rendre au terminal</Btn>}
        {here && s.can?.resume && <Btn kind="primary" onClick={() => launch({ kind: s.kind, resume: s.native_id, cwd: s.cwd, title: s.title, project_id: s.project_id })}>Reprendre</Btn>}
        {!here && (n!.live_kind === "background" && n!.live_id ? <Btn kind="primary" onClick={() => launch({ kind: "claude", attach: n!.live_id, native_id: id, cwd, title })}>Rejoindre</Btn> : n!.live ? <Pill tone="info">Ouverte dans un autre terminal : lecture seule ici</Pill> : <Btn kind="primary" onClick={() => launch({ kind: tool, resume: id, cwd, title })}>Reprendre ici</Btn>)}
        <Marks refId={`session:${tool}:${id}`} label={title} path={`/session/${tool}/${id}`} /></div></div>{act.feedback}
    <Tabs items={items} value={tab} onChange={setTab} />
    {here && <div className="ob-termwrap" hidden={tab !== "session"}>{dock.visible(id) ? <div className="ob-welcome"><p>Ce terminal est affiché dans la zone de terminaux, en bas de la fenêtre.</p><Btn onClick={() => dock.hide(id)}>L’afficher plutôt ici</Btn></div> : <LiveTerminal sid={id} alive={!!s.alive} onEnd={() => { live.refresh(); local.refresh(); }} />}</div>}
    {tab === "ou" && (d ? <div className="ob-where"><Props rows={[["État", facts[1][1]], ["Dernière activité", ago(n?.updated_at)], ["Dernier outil", d.last_tool ? `${d.last_tool.tool} · ${when(d.last_tool.at)}` : "aucun"], ["Erreurs au journal", num(d.errors)], ["Sous-agents", num(subs.data?.items.length)]]} /><h3>Dernière demande</h3><pre>{d.last_user?.text || "aucune"}</pre><h3>Dernière réponse</h3><pre>{d.last_assistant?.text || "aucune"}</pre><p className="ob-dim">Relevé du journal, sans interprétation. Pour un résumé, interrogez la session elle-même.</p></div> : <State s={digest} what="Journal" />)}
    {tab === "journal" && readable && (native.data ? position && !spot.data && !spot.error ? <Empty>Recherche du passage…</Empty> : <EventLog tool={nTool} id={nId} live={alive} focus={typeof spot.data?.i === "number" ? spot.data.i : undefined} /> : <State s={native} what="Journal de l’outil" />)}
    {tab === "sous" && <div className="ob-split"><ul className="ob-list">{(subs.data?.items || []).map((x) => <li key={x.id}>{x.session ? <Link to={`/session/${nTool}/${x.id}`}><strong>{x.title}</strong><small>{x.type} · {ago(x.updated_at)}</small></Link> : <button type="button" className={sub === x.id ? "on" : ""} onClick={() => setSub(x.id)}><strong>{x.title}</strong><small>{x.type || "type non déclaré"} · {when(x.started_at)}</small></button>}</li>)}{subs.data && !subs.data.items.length && <Empty>Aucun sous-agent déclaré par l’outil.</Empty>}</ul>{sub && nTool === "claude" && <EventLog tool={nTool} id={nId} subagent={sub} live={alive} />}</div>}
    {tab === "outils" && d && <><table className="ob-table"><thead><tr><th>Outil</th><th className="num">Appels</th><th className="num">Erreurs</th></tr></thead><tbody>{d.tools.map((x: Any) => <tr key={x.name}><td>{x.name}</td><td className="num">{x.calls}</td><td className="num">{x.errors}</td></tr>)}</tbody></table>{d.skills.length > 0 && <p>Skills : {d.skills.map((x: Any) => `${x.name} (${x.calls})`).join(", ")}</p>}</>}
    {tab === "fichiers" && d && <ul className="ob-list">{d.files.map((x: Any) => <li key={x.path}><Link to={`/fichier?chemin=${q(x.path)}`}><strong>{baseName(x.path)}</strong><small>{x.changes} modification(s) · {when(x.last_at)} · {x.path}</small></Link></li>)}{!d.files.length && <Empty>Aucun fichier modifié par un outil d’édition. Les écritures faites en ligne de commande ne figurent pas ici : voir Git.</Empty>}</ul>}
    {tab === "git" && <GitPane cwd={cwd} />}
    {tab === "tests" && d && <div>{d.tests.map((x: Any) => <article className="ob-ev" key={x.i}><header><Pill tone={x.result === "ERROR" ? "bad" : x.result === "RETURNED" ? "info" : ""}>{x.result === "ERROR" ? "erreur" : x.result === "RETURNED" ? "sortie reçue" : "sans résultat"}</Pill><time>{when(x.at)}</time></header><code>{x.command}</code>{x.output && <details><summary>Fin de la sortie</summary><pre>{x.output}</pre></details>}</article>)}{!d.tests.length && <Empty>Aucune commande de test reconnue dans le journal.</Empty>}<p className="ob-dim">« Sortie reçue » ne vaut pas réussite : lisez la sortie.</p></div>}
    {tab === "ressources" && <><h3>Consommation</h3>{readable ? <Usage u={d?.usage} /> : <Empty>Non exposée par cet outil.</Empty>}{here && <><h3>Machine</h3>{res.data?.observable ? <><Props rows={[["Processeur", `${res.data.cpu_percent} %`], ["Mémoire", bytes(res.data.memory_bytes)], ["Durée", ago(s.created_at)]]} /><ul className="ob-plain">{res.data.processes.map((p: Any) => <li key={p.pid}>{p.name} <span className="ob-dim">{p.pid}</span> · {p.cpu_percent} % · {bytes(p.memory_bytes)}</li>)}</ul></> : <Empty>{alive ? "Mesure en cours…" : "Processus terminé."}</Empty>}</>}</>}
    {tab === "mission" && <div className="ob-form">{here ? <><p>Rattachement déclaratif : il ne crée ni mandat ni autorisation. Le chantier se choisit dans la fiche, à droite.</p><label className="ob-field"><span>Mission</span><select value={s.mission_id} onChange={(e) => void act.run("lien", async () => { await post(`/api/ws/sessions/here/${id}`, { mission_id: e.target.value }); live.refresh(); local.refresh(); })}><option value="">Aucune</option>{missions.data?.missions.map((m: Any) => <option key={m.id} value={m.id}>{m.title}</option>)}</select></label><Link to="/p1/missions">Ouvrir les missions</Link></> : <Empty>Reprenez cette conversation dans Obsidia pour la relier à une mission.</Empty>}</div>}
    {tab === "preuves" && <><p>Une sortie d’agent n’est pas une preuve. Les reçus gouvernés restent dans leur registre.</p><Props rows={[["Journal natif", n?.path], ["Événements", num(d?.events)], ["Taille", bytes(n?.size)]]} /><Link className="ob-btn" to="/p1/historique">Ouvrir l’historique et les preuves</Link></>}
    {tab === "fiche" && <><Props rows={facts} /><div className="ob-actions">{nId && <Copy text={nId} label="Copier l’identifiant" />}<Btn onClick={() => ask({ label: `Session ${title}`, cwd, text: d ? `Dernière demande :\n${d.last_user?.text || ""}\n\nDernière réponse :\n${d.last_assistant?.text || ""}` : "" })}>Demander à propos de cette session</Btn></div></>}
    <Explorer><AgentTree current={`${tool}:${id}`} /></Explorer>{a ? <AgentInspector a={a} changed={ag.refresh} /> : <Inspector><h2>Fiche</h2><Props rows={facts} /></Inspector>}
    {confirm && <Modal title={confirm === "stop" ? "Arrêter la session" : "Rendre la session au terminal"} onClose={() => setConfirm("")}><p>{confirm === "stop" ? "Le programme et ses sous-processus lancés ici seront arrêtés. Le travail en cours de l’agent est interrompu." : `Le terminal intégré est arrêté, puis ${s?.label} rouvre la même conversation dans une fenêtre externe. Un seul processus reste actif.`}</p><div className="ob-actions"><Btn onClick={() => setConfirm("")}>Annuler</Btn><Btn kind={confirm === "stop" ? "danger" : "primary"} onClick={() => { const a = confirm; setConfirm(""); void doIt(a); }}>{confirm === "stop" ? "Arrêter la session" : "Rendre au terminal"}</Btn></div></Modal>}
  </div>;
}
export const STATE: Record<string, string> = { RUNNING: "en cours", COMPLETED: "terminée", FAILED: "en erreur", STOPPED: "arrêtée par vous", INTERRUPTED: "coupée par l’arrêt du serveur", HANDED_OFF: "rendue au terminal" };

/** Les agents rangés par chantier, à côté de la conversation ouverte. */
export function AgentTree({ current }: { current?: string }) {
  const s = useAgents(); const [text, setText] = useViewState("tree.q", ""); const w = text.trim().toLowerCase(); const items = (s.data?.items || []).filter((a) => !w || `${a.name} ${a.cwd} ${a.label} ${(a.chantiers || []).map((c: Any) => c.name).join(" ")}`.toLowerCase().includes(w));
  const groups = new Map<string, { name: string; to?: string; items: Any[] }>(); for (const a of items) for (const c of (a.chantiers?.length ? a.chantiers : [{ id: "", name: "Sans chantier" }]) as Any[]) { const g: { name: string; to?: string; items: Any[] } = groups.get(c.id) || { name: c.name, to: c.id ? `/chantier/${q(c.id)}` : undefined, items: [] }; g.items.push(a); groups.set(c.id, g); } const list = [...groups].sort((a, b) => Number(!a[0]) - Number(!b[0]));
  return <div className="ob-tree"><h2>Agents</h2><input type="search" aria-label="Filtrer les agents" placeholder="Filtrer…" value={text} onChange={(e) => setText(e.target.value)} /><State s={s} what="Agents" />{list.map(([k, g]) => <section key={k || "_"}><h3>{g.to ? <Link to={g.to}>{g.name}</Link> : g.name}</h3><ul>{g.items.slice(0, w ? 80 : 14).map((a) => <li key={a.key}><Link className={current === `${a.tool}:${a.id}` || current === `obsidia:${a.terminal}` ? "on" : ""} to={a.target} title={`${a.label} · ${motDe(a)}`}><EtatIcon code={SITUATIONS[situation(a)].code} /><span>{a.name}</span><small>{ago(a.updated_at)}</small></Link></li>)}</ul></section>)}</div>;
}

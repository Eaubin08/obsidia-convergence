import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../lib/api";
import { Badge, Button, InlineNotice, PageHeader, Panel } from "../components/ui";
import { ConvergencePanel, SaveRow } from "../components/ConvergencePanel";

type Piloted = { tool: string; label: string; intent?: string; available?: boolean; answer: string; details: string[]; save_summary?: string };

const EXAMPLES = [
  "Que dit la mémoire sur KX108 autorité de décision ?",
  "Quel est le risque d’un virement de 5000 euros ?",
  "Crée un code : décision A ; décision B",
  "Les preuves du noyau sont-elles complètes ?",
  "Où en sont mes chantiers ?",
];
const TOOL_TONE: Record<string, "green" | "amber" | "blue"> = { memory: "blue", sigma: "blue", seal: "blue", proofs: "green", worksites: "green", action_blocked: "amber", need_input: "amber" };

type Cap = { id: string; name: string; status: string; target_path?: string };
type Advice = { headline: string; why: string; tool: string; where: string[]; cli: string | null };
type Step = { n: number; name: string; result: string; by: string };
type Governed = { action: string; effect_label: string; steps: Step[]; status: string; suspended: boolean; seal?: string | null; at: string };
type Worked = { suggested_action?: { text: string; effect: string } | null; summary: string; lines: string[]; seal?: string | null; qwen: { ok: boolean; answer?: string | null } | null };
type Site = { id: string; title: string; status: "TODO" | "DOING" | "REVIEW"; status_label: string; owner: string; details: string; capabilities: Cap[];
  progress: { total: number; reprises: number; sources: number; restantes: number } };
type Board = { counts: Record<string, number>; items: Site[]; matching: string };
const CAP_TEXT: Record<string, string> = { MERGED_IN_LAB: "reprise et testée", FUNCTIONAL_FOR_P1: "fonctionnelle", SOURCES_IMPORTED: "sources rapatriées", NOT_IMPORTED: "pas encore rapatriée", X138_SCOPE: "chantier X138", TO_DECIDE: "à trancher" };
const CAP_TONE: Record<string, "green" | "blue" | "neutral" | "amber"> = { MERGED_IN_LAB: "green", FUNCTIONAL_FOR_P1: "green", SOURCES_IMPORTED: "blue", NOT_IMPORTED: "neutral", X138_SCOPE: "amber", TO_DECIDE: "amber" };
const NEXT: Record<string, { to: string; label: string } | undefined> = { TODO: { to: "DOING", label: "Démarrer" }, DOING: { to: "REVIEW", label: "Passer à contrôler" }, REVIEW: { to: "DONE", label: "Marquer terminé" } };
const BACK: Record<string, string | undefined> = { DOING: "TODO", REVIEW: "DOING" };
const COLS: Record<string, string> = { TODO: "À faire", DOING: "En cours", REVIEW: "À contrôler" };

// Mes chantiers : vos missions actives, reliées aux capacités du dépôt de réunification. Le statut est déclaratif : il n’atteste rien.
type LabPlan = { lines: string[]; confirm_token: string };
type LabResult = { ok: boolean; exit_code: number; output_tail: string[]; seal?: string | null; reason?: string };
// Geste réel de laboratoire en deux temps : on montre ce qui va se passer, puis la personne confirme.
export function LabRunner({ kind, params, label }: { kind: string; params: Record<string, string>; label: string }) {
  const [plan, setPlan] = useState<LabPlan | null>(null);
  const [res, setRes] = useState<LabResult | null>(null);
  const [err, setErr] = useState(""); const [busy, setBusy] = useState(false);
  async function prepare() {
    setBusy(true); setErr(""); setRes(null);
    try { setPlan(await api<LabPlan>("/api/v16/lab/plan?environment=FOUNDER", { method: "POST", body: JSON.stringify({ kind, params }) })); }
    catch (e) { setErr(e instanceof Error ? e.message : "Préparation impossible"); setPlan(null); }
    finally { setBusy(false); }
  }
  async function confirm() {
    if (!plan) return; setBusy(true); setErr("");
    try { setRes(await api<LabResult>("/api/v16/lab/run?environment=FOUNDER", { method: "POST", body: JSON.stringify({ confirm_token: plan.confirm_token }) })); setPlan(null); }
    catch (e) { setErr(e instanceof Error ? e.message : "Lancement impossible"); }
    finally { setBusy(false); }
  }
  return <div className="lab-runner">
    {!plan ? <Button variant="secondary" busy={busy} disabled={busy} onClick={() => void prepare()}>{label}</Button> : null}
    {plan ? <div className="next-step"><strong>Ce qui va se passer</strong>{plan.lines.map((l, i) => <small key={i}>{l}</small>)}
      <small>Dans le dépôt de laboratoire seulement. Aucun commit, aucun envoi ailleurs.</small>
      <div className="row"><Button busy={busy} disabled={busy} onClick={() => void confirm()}>Confirmer et lancer</Button><Button variant="ghost" onClick={() => setPlan(null)}>Annuler</Button></div></div> : null}
    {err ? <InlineNotice tone="warning">{err}</InlineNotice> : null}
    {res ? <div className="next-step"><strong>{res.ok ? "Fait." : `Échec (code ${res.exit_code}).`}</strong>{res.output_tail.map((l, i) => <small key={i}>{l}</small>)}{res.seal ? <small>Preuve (code) : {res.seal}</small> : null}</div> : null}
  </div>;
}

export function LabCard() {
  const [kind, setKind] = useState("import_local");
  const [path, setPath] = useState(""); const [repo, setRepo] = useState("Eaubin08/"); const [capDir, setCapDir] = useState(""); const [name, setName] = useState("");
  const params: Record<string, string> = kind === "import_local" ? { path, label: name } : kind === "import_github" ? { repo, label: name } : { capability_dir: capDir };
  return <Panel title="Travail de laboratoire (réel)" description="Importer une source ou rejouer des tests dans OBSIDIA_UNIFIED. Vous voyez ce qui va se passer, puis vous confirmez.">
    <div className="intent-try">
      <select value={kind} onChange={(e) => setKind(e.target.value)} aria-label="Geste">
        <option value="import_local">Importer un dossier de ce PC</option><option value="import_github">Importer un dépôt GitHub (Eaubin08)</option><option value="retest">Rejouer les tests d’une capacité</option></select>
      {kind === "import_local" ? <label>Dossier<input value={path} placeholder="C:\\Users\\User\\…" onChange={(e) => setPath(e.target.value)} /></label> : null}
      {kind === "import_github" ? <label>Dépôt<input value={repo} onChange={(e) => setRepo(e.target.value)} /></label> : null}
      {kind === "retest" ? <label>Dossier de la capacité<input value={capDir} placeholder="CAP-OBS-03_semantic-compiler" onChange={(e) => setCapDir(e.target.value)} /></label> : null}
      {kind !== "retest" ? <label>Nom de l’instantané<input value={name} placeholder="x138-exemple-20261221" onChange={(e) => setName(e.target.value)} /></label> : null}
      <LabRunner key={kind + JSON.stringify(params)} kind={kind} params={params} label="Préparer (rien n’est fait)" />
    </div></Panel>;
}

function CompilerCard() {
  const [path, setPath] = useState("periphery/exemple.py");
  const [cls, setCls] = useState("Client");
  const [doc, setDoc] = useState("Module d’exemple.");
  const [fields, setFields] = useState([{ name: "nom", annotation: "str" }]);
  const [out, setOut] = useState<{ ok: boolean; reason?: string; deltas?: { primitive: string; preview: string }[] } | null>(null);
  const [err, setErr] = useState(""); const [busy, setBusy] = useState(false);
  async function preview() {
    setBusy(true); setErr(""); setOut(null);
    try { const r = await api<{ available: boolean; result?: { ok: boolean; reason?: string; deltas?: { primitive: string; preview: string }[] } }>("/api/v16/convergence/compile-preview?environment=FOUNDER", { method: "POST", body: JSON.stringify({ path, class_name: cls, docstring: doc, fields: fields.filter((f) => f.name.trim()) }) }); setOut(r.result ?? { ok: false, reason: "Compilateur indisponible" }); }
    catch (e) { setErr(e instanceof Error ? e.message : "Aperçu impossible"); }
    finally { setBusy(false); }
  }
  return <Panel title="Compilateur Obsidure (aperçu)" description="Décrivez une classe simple : Obsidure montre le code qu’il produirait. Rien n’est écrit ni appliqué.">
    <div className="intent-try">
      <label>Fichier visé<input value={path} onChange={(e) => setPath(e.target.value)} /></label>
      <label>Description<input value={doc} onChange={(e) => setDoc(e.target.value)} /></label>
      <label>Nom de la classe<input value={cls} onChange={(e) => setCls(e.target.value)} /></label>
      {fields.map((f, i) => <div className="row" key={i}><input aria-label="Nom du champ" value={f.name} onChange={(e) => setFields(fields.map((x, j) => j === i ? { ...x, name: e.target.value } : x))} />
        <select aria-label="Type" value={f.annotation} onChange={(e) => setFields(fields.map((x, j) => j === i ? { ...x, annotation: e.target.value } : x))}><option value="str">texte</option><option value="int">entier</option><option value="float">décimal</option><option value="bool">oui/non</option></select></div>)}
      <div className="row"><Button variant="secondary" onClick={() => setFields([...fields, { name: "", annotation: "str" }])}>Ajouter un champ</Button><Button busy={busy} disabled={busy} onClick={() => void preview()}>Voir le code produit</Button></div>
      {err ? <InlineNotice tone="warning">{err}</InlineNotice> : null}
      {out && !out.ok ? <InlineNotice tone="warning">Refusé par le compilateur : {out.reason}</InlineNotice> : null}
      {out?.ok ? <pre className="code-preview">{(out.deltas ?? []).map((d) => d.preview).join("\n")}</pre> : null}
      <small>Aperçu en lecture seule (CAP-OBS-03). Pour appliquer un code, il faudra passer par une action gouvernée : le noyau est en HOLD.</small>
    </div></Panel>;
}

export function WorksitesBoard() {
  const [data, setData] = useState<Board | null>(null);
  const [open, setOpen] = useState<string>("");
  const [selId, setSelId] = useState("");
  const [busyId, setBusyId] = useState("");
  const [asked, setAsked] = useState<Record<string, Piloted>>({});
  const [worked, setWorked] = useState<Record<string, Worked>>({});
  const [kept, setKept] = useState<Record<string, boolean>>({});
  const [govern, setGovern] = useState<Record<string, { text: string; effect: string }>>({});
  const [journal, setJournal] = useState<Record<string, Governed[]>>({});
  async function loadJournal(id: string) {
    try { const r = await api<{ items: Governed[] }>(`/api/v16/convergence/governed?site_id=${encodeURIComponent(id)}&environment=FOUNDER`); setJournal((j) => ({ ...j, [id]: r.items })); } catch { /* journal facultatif */ }
  }
  async function submitAction(site: Site) {
    const g = govern[site.id]; if (!g || !g.text.trim()) return;
    setBusyId(site.id);
    try { await api("/api/v16/convergence/govern?environment=FOUNDER", { method: "POST", body: JSON.stringify({ site_id: site.id, action: g.text, effect: g.effect }) }); await loadJournal(site.id); setGovern((x) => ({ ...x, [site.id]: { ...g, text: "" } })); }
    catch (e) { setError(e instanceof Error ? e.message : "Action impossible"); }
    finally { setBusyId(""); }
  }
  const [error, setError] = useState("");
  const [advice, setAdvice] = useState<Record<string, Advice>>({});
  async function load() { try { setData(await api<Board>("/api/v16/convergence/worksites?environment=FOUNDER")); setError(""); try { const n = await api<{ items: (Advice & { site_id: string })[] }>("/api/v16/convergence/next?environment=FOUNDER"); setAdvice(Object.fromEntries(n.items.map((i) => [i.site_id, i]))); } catch { /* conseil facultatif */ } } catch (e) { setError(e instanceof Error ? e.message : "Chargement impossible"); } }
  useEffect(() => { void load(); }, []);
  async function move(site: Site, status: string) {
    setBusyId(site.id);
    try { await api(`/api/v16/missions/${site.id}`, { method: "POST", body: JSON.stringify({ environment: "FOUNDER", status }) }); await load(); }
    catch (e) { setError(e instanceof Error ? e.message : "Changement impossible"); }
    finally { setBusyId(""); }
  }
  async function work(site: Site, withQwen: boolean) {
    setBusyId(site.id);
    try { const r = await api<Worked>("/api/v16/convergence/work?environment=FOUNDER", { method: "POST", body: JSON.stringify({ site_id: site.id, with_qwen: withQwen }) }); setWorked((w) => ({ ...w, [site.id]: r })); }
    catch (e) { setError(e instanceof Error ? e.message : "Travail impossible"); }
    finally { setBusyId(""); }
  }
  async function keep(site: Site, r: Worked) {
    try { await api("/api/v16/convergence/saved?environment=FOUNDER", { method: "POST", body: JSON.stringify({ kind: "chantier", title: `Chantier : ${site.title}`.slice(0, 120), summary: r.summary.slice(0, 1900), details: { lines: r.lines, seal: r.seal, qwen: r.qwen?.answer ?? null } }) }); setKept((k) => ({ ...k, [site.id]: true })); }
    catch (e) { setError(e instanceof Error ? e.message : "Impossible de garder le résultat"); }
  }
  async function ask(site: Site) {
    setBusyId(site.id);
    try { const r = await api<Piloted>("/api/v16/convergence/pilot?environment=FOUNDER", { method: "POST", body: JSON.stringify({ message: `Que dit la mémoire sur ${site.title} ?` }) }); setAsked((a) => ({ ...a, [site.id]: r })); }
    catch (e) { setError(e instanceof Error ? e.message : "Question impossible"); }
    finally { setBusyId(""); }
  }
  if (error && !data) return <Panel title="Mes chantiers"><InlineNotice tone="warning">{error}</InlineNotice></Panel>;
  if (!data) return null;
  const sel = data.items.find((i) => i.id === selId);
  return <Panel title="Mes chantiers" description="Vos missions actives, avec les capacités d’Obsidia qui s’y rattachent. Cliquez sur un chantier pour le faire avancer.">
    {error ? <InlineNotice tone="warning">{error}</InlineNotice> : null}
    <div className="kanban">{(["TODO", "DOING", "REVIEW"] as const).map((col) => {
      const cards = data.items.filter((i) => i.status === col);
      return <div className="kanban-col" key={col}><div className="kanban-head"><span>{COLS[col]}</span><Badge tone={col === "DOING" ? "green" : col === "REVIEW" ? "amber" : "neutral"}>{cards.length}</Badge></div>
        {cards.map((i) => <button type="button" key={i.id} className={`kanban-card${selId === i.id ? " on" : ""}`} onClick={() => { setSelId(i.id); setTimeout(() => document.getElementById("site-detail")?.scrollIntoView({ behavior: "smooth", block: "start" }), 60); }}>
          <strong>{i.title}</strong>
          <span className="bar"><span style={{ width: `${i.progress.total ? Math.round((100 * i.progress.reprises) / i.progress.total) : 0}%` }} /></span>
          <small>{i.progress.total ? `${i.progress.reprises}/${i.progress.total} capacités reprises` : "aucune capacité reliée"}</small>
          {advice[i.id] ? <small className="kanban-next">→ {advice[i.id].headline}</small> : null}</button>)}
        {cards.length === 0 ? <small>Rien ici.</small> : null}</div>; })}</div>
    {sel ? null : <small>Cliquez sur un chantier pour voir quoi faire et le faire avancer.</small>}
    <ul className="cap-list" id="site-detail">{(sel ? [sel] : []).map((site) => {
      const next = NEXT[site.status]; const back = BACK[site.status]; const answer = asked[site.id];
      return <li key={site.id} className="cap-item"><div className="cap-head"><span className="cap-main"><strong>{site.title}</strong>
        <small>{site.status_label} · {site.id}{site.owner && site.owner !== "À attribuer" ? ` · ${site.owner}` : ""}</small>
        <small>{site.progress.total ? `Capacités liées : ${site.progress.reprises} reprises sur ${site.progress.total} (${site.progress.sources} avec sources, ${site.progress.restantes} pas encore rapatriées)` : "Aucune capacité reconnue pour ce chantier."}</small></span>
        {advice[site.id] ? <div className="next-step"><strong>À faire : {advice[site.id].headline}</strong>
          <small>{advice[site.id].why}</small><small>Avec quoi : {advice[site.id].tool}</small>
          {advice[site.id].where.map((w, i) => <small key={i}>Où : {w}</small>)}
          {advice[site.id].cli ? <small>Dans le terminal : <code>{advice[site.id].cli}</code></small> : null}</div> : null}
        <Badge tone={site.status === "DOING" ? "green" : site.status === "REVIEW" ? "amber" : "neutral"}>{site.status_label}</Badge></div>
        <div className="row">
          {next ? <Button busy={busyId === site.id} disabled={busyId === site.id} onClick={() => void move(site, next.to)}>{next.label}</Button> : null}
          {back ? <Button variant="secondary" disabled={busyId === site.id} onClick={() => void move(site, back)}>Reculer</Button> : null}
          <Button busy={busyId === site.id} disabled={busyId === site.id} onClick={() => void work(site, false)}>Faire travailler Obsidia</Button>
        </div>
        {site.capabilities.filter((c) => c.target_path && (c.status === "MERGED_IN_LAB" || c.status === "FUNCTIONAL_FOR_P1")).length ? <div className="next-step"><strong>Vérifier maintenant (réel)</strong>
          {site.capabilities.filter((c) => c.target_path && (c.status === "MERGED_IN_LAB" || c.status === "FUNCTIONAL_FOR_P1")).slice(0, 6).map((c) => <div key={c.id}><small>{c.id} — {c.name}</small><LabRunner kind="retest" params={{ capability_dir: c.target_path!.split("/").pop() || "" }} label="Rejouer ses tests" /></div>)}</div> : null}
        <details className="cap-details"><summary>Plus d’options</summary><div className="row">
          <Button variant="secondary" disabled={busyId === site.id} onClick={() => void ask(site)}>Demander à Obsidia</Button>
          {site.progress.total ? <Button variant="secondary" onClick={() => setOpen(open === site.id ? "" : site.id)}>{open === site.id ? "Masquer les capacités" : "Voir les capacités"}</Button> : null}
          <Link className="nav-link" to={`/projects?delegate=${encodeURIComponent(site.id)}`}>Confier à une IA externe (en dernier recours)</Link></div></details>
        {worked[site.id] ? <div className="intent-try"><strong>{worked[site.id].summary}</strong>
          {worked[site.id].lines.map((l, i) => <small key={i}>{l}</small>)}
          <small>Fait par Obsidia (capacités reprises, sans IA). Non attesté : rien n’est modifié ni décidé.{worked[site.id].seal ? ` Code anti-modification : ${worked[site.id].seal}` : ""}</small>
          {worked[site.id].qwen ? <small>{worked[site.id].qwen?.ok ? `Mise en forme par Qwen (secondaire) : ${worked[site.id].qwen?.answer}` : "Qwen n’a pas répondu."}</small> : null}
          <div className="row">{!worked[site.id].qwen ? <Button variant="secondary" disabled={busyId === site.id} onClick={() => void work(site, true)}>Rédiger avec Qwen (secondaire)</Button> : null}
            <Button variant="secondary" disabled={!!kept[site.id]} onClick={() => void keep(site, worked[site.id])}>{kept[site.id] ? "Gardé" : "Garder ce résultat"}</Button></div></div> : null}
        <details className="cap-details"><summary>Proposer une action gouvernée</summary><div className="intent-try">
          <small>Proposez une action sur ce chantier : elle passe par l’évaluation, puis par la décision du noyau KX108. Tant que le noyau est en HOLD, elle reste suspendue : rien n’est exécuté.</small>
          {worked[site.id]?.suggested_action ? <Button variant="secondary" onClick={() => setGovern((x) => ({ ...x, [site.id]: { text: worked[site.id].suggested_action!.text, effect: worked[site.id].suggested_action!.effect } }))}>Reprendre l’action conseillée par Obsidia</Button> : null}
          <textarea rows={2} placeholder="Ex. Reprendre la capacité X dans le dépôt unique" value={govern[site.id]?.text ?? ""} onChange={(e) => setGovern((x) => ({ ...x, [site.id]: { text: e.target.value, effect: x[site.id]?.effect ?? "CREATE_TARGET_FROM_SOURCE" } }))} />
          <select value={govern[site.id]?.effect ?? "CREATE_TARGET_FROM_SOURCE"} onChange={(e) => setGovern((x) => ({ ...x, [site.id]: { text: x[site.id]?.text ?? "", effect: e.target.value } }))}>
            <option value="CREATE_TARGET_FROM_SOURCE">Créer quelque chose à partir d’une source</option>
            <option value="UPDATE_TARGET_FROM_SOURCE">Modifier quelque chose qui existe déjà</option>
            <option value="WORLD_ACTION">Agir sur le monde extérieur</option>
          </select>
          <div className="row"><Button busy={busyId === site.id} disabled={busyId === site.id || !(govern[site.id]?.text ?? "").trim()} onClick={() => void submitAction(site)}>Faire passer par la gouvernance</Button>
            <Button variant="secondary" onClick={() => void loadJournal(site.id)}>Voir le journal</Button></div>
          {(journal[site.id] ?? []).slice(0, 3).map((g, i) => <div key={i}><small><strong>{g.action}</strong> — {g.status}{g.suspended ? " · suspendue" : ""} · {g.at}</small>
            {g.steps.map((st) => <small key={st.n}>{st.n}. {st.name} : {st.result}</small>)}{g.seal ? <small>Preuve (code) : {g.seal}</small> : null}</div>)}
        </div></details>
        {answer ? <div><small>{answer.answer}</small>{answer.details?.map((d, i) => <small key={i}>{d}</small>)}</div> : null}
        {open === site.id ? <ul className="cap-list">{site.capabilities.map((c) => <li key={c.id}><small>{c.id} · {c.name} — </small><Badge tone={CAP_TONE[c.status] || "neutral"}>{CAP_TEXT[c.status] || c.status}</Badge></li>)}</ul> : null}
      </li>; })}</ul>
    <small className="cap-limits">Le statut que vous posez est déclaratif : il n’atteste rien et n’autorise rien. {data.matching}</small>
  </Panel>;
}

// Piloter : une phrase en français, Obsidia choisit l’outil. Lecture seule : rien n’est exécuté ni décidé.
export function PilotPage() {
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);
  const [answer, setAnswer] = useState<Piloted | null>(null);
  const [asked, setAsked] = useState("");
  const [error, setError] = useState("");
  const [tab, setTab] = useState<"chantiers" | "outils">("chantiers");
  async function run(text: string) {
    const clean = text.trim(); if (!clean) return;
    setMessage(clean); setBusy(true); setError("");
    try { setAnswer(await api<Piloted>("/api/v16/convergence/pilot?environment=FOUNDER", { method: "POST", body: JSON.stringify({ message: clean }) })); setAsked(clean); }
    catch (e) { setError(e instanceof Error ? e.message : "Impossible de répondre"); setAnswer(null); }
    finally { setBusy(false); }
  }
  return <>
    <PageHeader eyebrow="Piloter" title="Piloter" description="Vos chantiers d’un côté, les outils d’Obsidia de l’autre. Obsidia lit et conseille : le noyau KX108 décide." />
    <div className="row pilot-tabs"><Button variant={tab === "chantiers" ? "primary" : "secondary"} onClick={() => setTab("chantiers")}>Mes chantiers</Button><Button variant={tab === "outils" ? "primary" : "secondary"} onClick={() => setTab("outils")}>Mes outils</Button></div>
    {tab === "outils" ? <Panel title="Ma demande">
      <div className="intent-try">
        <div className="row"><input value={message} maxLength={2000} placeholder="Ex. : Quel est le risque d’un virement de 5000 euros ?" onChange={(e) => setMessage(e.target.value)}
          onKeyDown={(e) => { if (e.key === "Enter" && !busy) void run(message); }} aria-label="Ma demande" />
          <Button busy={busy} disabled={!message.trim() || busy} onClick={() => void run(message)}>Go</Button></div>
        <small>Pas d’idée ? Cliquez sur un exemple :</small>
        <div className="row">{EXAMPLES.map((e) => <Button key={e} variant="secondary" disabled={busy} onClick={() => void run(e)}>{e}</Button>)}</div>
        {error ? <InlineNotice tone="warning">{error}</InlineNotice> : null}
        {answer ? <div>
          <div className="row"><Badge tone={TOOL_TONE[answer.tool] || "neutral"}>{answer.label}</Badge></div>
          <p className="chain-text">{answer.answer}</p>
          {answer.details?.length ? <details open={answer.tool === "memory" || answer.tool === "sigma"}><summary>Détails</summary>{answer.details.map((d, i) => <small key={i}>{d}</small>)}</details> : null}
          {answer.available && answer.save_summary ? <SaveRow kind={answer.tool} title={`${answer.label} : « ${asked.slice(0, 60)} »`} summary={answer.save_summary} details={{ question: asked, details: answer.details }} /> : null}
        </div> : null}
      </div>
    </Panel> : null}
    {tab === "chantiers" ? <WorksitesBoard /> : <><LabCard /><CompilerCard /><ConvergencePanel /></>}
  </>;
}

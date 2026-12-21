import { useEffect, useRef, useState } from "react";
import { api } from "../lib/api";
import { Button, InlineNotice } from "../components/ui";

type Plan = { files: Record<string, string>; confirm_token: string; root: string };
type Lab = { lines: string[]; confirm_token: string };
type Msg = { role: "user" | "brody" | "qwen"; text: string; ok?: boolean; status?: string; engines?: string[]; at: string; sources?: string[]; plan?: Plan; lab?: Lab };
type WsState = { root: string; files: string[]; pending: string[]; has_changes: boolean; diff: string; diff_stat: string };
type Checks = { compiles: boolean; problems: string[]; tests: { ok: boolean; tail: string[] } | null };
type LabResult = { ok: boolean; exit_code: number; output_tail: string[]; seal?: string | null };

// Ce que l'on peut demander : un clic remplit la phrase. Tout passe par la même zone de saisie.
const ABILITIES: { group: string; items: string[] }[] = [
  { group: "Parler", items: ["Que sais-tu de KX108 et de son autorité de décision ?", "Comment fonctionne Sigma ?"] },
  { group: "Construire", items: ["Crée une classe Client avec nom, age:int dans src/client.py", "Ajoute un champ email à Client dans src/client.py", "Ajoute une fonction total(a:int, b:int) -> int dans src/calcul.py"] },
  { group: "Mes chantiers", items: ["Où en sont mes chantiers ?", "Que dois-je faire sur le chantier BRODY Contexte ?"] },
  { group: "Contrôler", items: ["Les preuves du noyau sont-elles complètes ?", "Quel est le risque d’un virement de 5000 euros ?", "Crée un code : décision A ; décision B"] },
  { group: "Laboratoire", items: ["Rejoue les tests de CAP-OBS-03", "Importe le dépôt Eaubin08/obsidia-unified"] },
];

export function AtelierPage() {
  const [msgs, setMsgs] = useState<Msg[]>([]);
  const [text, setText] = useState(""); const [busy, setBusy] = useState(false); const [error, setError] = useState("");
  const [ws, setWs] = useState<WsState | null>(null); const [checks, setChecks] = useState<Checks | null>(null);
  const [labRes, setLabRes] = useState<LabResult | null>(null); const [done, setDone] = useState<Record<number, string>>({});
  const end = useRef<HTMLDivElement>(null);
  const loadWs = () => api<WsState>("/api/v16/workspace?environment=FOUNDER").then(setWs).catch(() => undefined);
  useEffect(() => { void api<{ messages: Msg[] }>("/api/v16/atelier/conversation?environment=FOUNDER").then((r) => setMsgs(r.messages)).catch(() => undefined); void loadWs(); }, []);
  useEffect(() => { end.current?.scrollIntoView({ block: "end" }); }, [msgs, busy, checks, labRes]);

  async function send(raw?: string) {
    const t = (raw ?? text).trim(); if (!t || busy) return;
    setBusy(true); setError(""); setText(""); setChecks(null); setLabRes(null);
    setMsgs((m) => [...m, { role: "user", text: t, at: new Date().toISOString() }]);
    try { const r = await api<{ reply: Msg }>("/api/v16/atelier/say?environment=FOUNDER", { method: "POST", body: JSON.stringify({ message: t }) }); setMsgs((m) => [...m, r.reply]); }
    catch (e) { setError(e instanceof Error ? e.message : "Envoi impossible"); }
    finally { setBusy(false); }
  }
  async function guard(fn: () => Promise<void>) { setBusy(true); setError(""); try { await fn(); } catch (e) { setError(e instanceof Error ? e.message : "Impossible"); } finally { setBusy(false); } }
  const applyPlan = (i: number, plan: Plan) => guard(async () => { const r = await api<{ checks: Checks; state: WsState }>("/api/v16/workspace/apply?environment=FOUNDER", { method: "POST", body: JSON.stringify({ confirm_token: plan.confirm_token }) }); setChecks(r.checks); setWs(r.state); setDone((d) => ({ ...d, [i]: "Appliqué dans l’espace de travail." })); });
  const runLab = (i: number, lab: Lab) => guard(async () => { setLabRes(await api<LabResult>("/api/v16/lab/run?environment=FOUNDER", { method: "POST", body: JSON.stringify({ confirm_token: lab.confirm_token }) })); setDone((d) => ({ ...d, [i]: "Lancé." })); });
  const keep = () => guard(async () => { const r = await api<{ state: WsState }>("/api/v16/workspace/keep?environment=FOUNDER", { method: "POST", body: JSON.stringify({ message: "Travail Obsidure confirmé" }) }); setWs(r.state); setChecks(null); });
  const undo = () => guard(async () => { const r = await api<{ state: WsState }>("/api/v16/workspace/undo?environment=FOUNDER", { method: "POST" }); setWs(r.state); setChecks(null); });
  async function clear() { await api("/api/v16/atelier/conversation?environment=FOUNDER", { method: "DELETE" }); setMsgs([]); setDone({}); }
  const last = msgs.length - 1;

  return <div className="atelier-simple">
    <h1>Atelier</h1>
    <p className="atelier-lead">Écrivez ce que vous voulez : parler à Brody, construire du code avec Obsidure, suivre vos chantiers, contrôler un risque, vérifier des preuves. Rien d’important n’est fait sans votre confirmation.</p>
    <div className="chat-box chat-wide">
      {msgs.length === 0 ? <div className="abilities"><strong>Essayez (un clic remplit la phrase) :</strong>
        {ABILITIES.map((g) => <div key={g.group}><small>{g.group}</small><div className="row">{g.items.map((it) => <Button key={it} variant="secondary" onClick={() => setText(it)}>{it}</Button>)}</div></div>)}</div> : null}
      {msgs.map((m, i) => <div key={i} className={`bubble ${m.role}`}><strong>{m.role === "user" ? "Vous" : m.role === "qwen" ? "Qwen (secours, non attesté)" : "Brody"}</strong><p>{m.text}</p>
        {m.sources?.length ? <details><summary>Fiches de mémoire proposées au modèle</summary>{m.sources.map((x, k) => <small key={k}>{x}</small>)}</details> : null}
        {m.plan && i === last ? <div className="next-step"><strong>Obsidure va écrire dans votre espace de travail :</strong>
          {Object.entries(m.plan.files).map(([f, code]) => <div key={f}><small>{f}</small><pre className="code-preview">{code}</pre></div>)}
          {done[i] ? <small>{done[i]}</small> : <div className="row"><Button busy={busy} disabled={busy} onClick={() => void applyPlan(i, m.plan!)}>Appliquer</Button><Button variant="ghost" onClick={() => setDone((d) => ({ ...d, [i]: "Annulé : rien n’a été écrit." }))}>Ne pas appliquer</Button></div>}</div> : null}
        {m.lab && i === last ? <div className="next-step">
          {done[i] ? <small>{done[i]}</small> : <div className="row"><Button busy={busy} disabled={busy} onClick={() => void runLab(i, m.lab!)}>Confirmer et lancer</Button><Button variant="ghost" onClick={() => setDone((d) => ({ ...d, [i]: "Annulé : rien n’a été fait." }))}>Annuler</Button></div>}</div> : null}
        {m.engines?.length && m.role === "brody" ? <details><summary>Ce qui a été utilisé</summary><small>{m.engines.join(" · ")}</small></details> : null}</div>)}
      {busy ? <div className="bubble brody"><strong>Brody</strong><p>…</p></div> : null}
      {checks ? <div className="next-step"><strong>Contrôle : {checks.compiles ? "le code compile" : "problème détecté"}</strong>{checks.problems.map((p, i) => <small key={i}>{p}</small>)}{checks.tests ? <small>Tests : {checks.tests.ok ? "réussis" : "échec"}</small> : null}</div> : null}
      {labRes ? <div className="next-step"><strong>{labRes.ok ? "Fait." : `Échec (code ${labRes.exit_code}).`}</strong>{labRes.output_tail.map((l, i) => <small key={i}>{l}</small>)}{labRes.seal ? <small>Preuve (code) : {labRes.seal}</small> : null}</div> : null}
      <div ref={end} />
    </div>
    {ws?.has_changes ? <div className="next-step"><strong>Changements non gardés dans l’espace de travail ({ws.root})</strong>{ws.pending.map((l, i) => <small key={i}>{l}</small>)}
      <div className="row"><Button busy={busy} disabled={busy} onClick={() => void keep()}>Garder</Button><Button variant="secondary" disabled={busy} onClick={() => void undo()}>Annuler les changements</Button></div></div> : null}
    {error ? <InlineNotice tone="warning">{error}</InlineNotice> : null}
    <div className="row composer"><textarea rows={3} value={text} placeholder="Écrivez ici… (Entrée pour envoyer)" aria-label="Votre message" onChange={(e) => setText(e.target.value)}
      onKeyDown={(e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); void send(); } }} />
      <Button busy={busy} disabled={busy || !text.trim()} onClick={() => void send()}>Envoyer</Button>
      <Button variant="ghost" disabled={busy || msgs.length === 0} onClick={() => void clear()}>Effacer</Button></div>
    {msgs.length > 0 ? <details className="cap-details"><summary>Que puis-je demander ?</summary>{ABILITIES.map((g) => <div key={g.group}><small>{g.group}</small><div className="row">{g.items.map((it) => <Button key={it} variant="secondary" onClick={() => setText(it)}>{it}</Button>)}</div></div>)}</details> : null}
  </div>;
}

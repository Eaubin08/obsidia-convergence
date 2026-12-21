import { useEffect, useRef, useState } from "react";
import { api } from "../lib/api";
import { Badge, Button, InlineNotice, PageHeader, Panel } from "../components/ui";

type Msg = { role: "user" | "brody" | "qwen"; text: string; ok?: boolean; status?: string; engines?: string[]; at: string; fallback?: string; sources?: string[]; plan?: Plan; form?: { kind?: string; path: string; class_name?: string; docstring?: string; name?: string; args?: { name: string; annotation: string }[]; returns?: string; returns_arg?: string; fields?: { name: string; annotation: string }[] } };
type WsState = { root: string; files: string[]; pending: string[]; has_changes: boolean; diff_stat: string; diff: string; history: string[] };
type Checks = { compiles: boolean; problems: string[]; files_checked: number; tests: { ok: boolean; tail: string[] } | null };
type Plan = { files: Record<string, string>; confirm_token: string; root: string };

// Atelier : on parle à Brody (lecture seule) et on fait construire par Obsidure dans un espace de travail réel, après confirmation.
export function AtelierPage() {
  const [msgs, setMsgs] = useState<Msg[]>([]);
  const [text, setText] = useState(""); const [busy, setBusy] = useState(false); const [error, setError] = useState("");
  const end = useRef<HTMLDivElement>(null);
  useEffect(() => { void api<{ messages: Msg[] }>("/api/v16/atelier/conversation?environment=FOUNDER").then((r) => setMsgs(r.messages)).catch(() => undefined); }, []);
  useEffect(() => { end.current?.scrollIntoView({ block: "end" }); }, [msgs, busy]);
  async function send() {
    const t = text.trim(); if (!t || busy) return;
    setBusy(true); setError(""); setText("");
    setMsgs((m) => [...m, { role: "user", text: t, at: new Date().toISOString() }]);
    try { const r = await api<{ reply: Msg }>("/api/v16/atelier/say?environment=FOUNDER", { method: "POST", body: JSON.stringify({ message: t }) }); setMsgs((m) => [...m, r.reply]);
      if (r.reply.plan && r.reply.form) { const f = r.reply.form; setKind(f.kind || "classe"); setPath(f.path); setCls(f.class_name || ""); setDoc(f.docstring || ""); setFname(f.name || ""); setRet(f.returns || "str"); setRetArg(f.returns_arg || "");
        const list = (f.kind === "fonction" ? f.args : f.fields) || []; setFields(list.length ? list : [{ name: "", annotation: "str" }]); setChecks(null); setPlan(r.reply.plan); } }
    catch (e) { setError(e instanceof Error ? e.message : "Envoi impossible"); }
    finally { setBusy(false); }
  }
  async function askQwen(question: string) {
    setBusy(true); setError("");
    try { const r = await api<{ reply: Msg }>("/api/v16/atelier/qwen?environment=FOUNDER", { method: "POST", body: JSON.stringify({ message: question }) }); setMsgs((m) => [...m, r.reply]); }
    catch (e) { setError(e instanceof Error ? e.message : "Qwen indisponible"); }
    finally { setBusy(false); }
  }
  async function clear() { await api("/api/v16/atelier/conversation?environment=FOUNDER", { method: "DELETE" }); setMsgs([]); }

  const [path, setPath] = useState("src/client.py"); const [cls, setCls] = useState("Client"); const [doc, setDoc] = useState("Un client.");
  const [fields, setFields] = useState([{ name: "nom", annotation: "str" }]);
  const [kind, setKind] = useState("classe"); const [fname, setFname] = useState("total"); const [ret, setRet] = useState("int"); const [retArg, setRetArg] = useState("");
  const [plan, setPlan] = useState<Plan | null>(null); const [ws, setWs] = useState<WsState | null>(null); const [checks, setChecks] = useState<Checks | null>(null);
  const [wsBusy, setWsBusy] = useState(false); const [wsErr, setWsErr] = useState(""); const [note, setNote] = useState("");
  async function loadWs() { try { setWs(await api<WsState>("/api/v16/workspace?environment=FOUNDER")); } catch (e) { setWsErr(e instanceof Error ? e.message : "Espace indisponible"); } }
  useEffect(() => { void loadWs(); }, []);
  async function act(fn: () => Promise<void>) { setWsBusy(true); setWsErr(""); setNote(""); try { await fn(); } catch (e) { setWsErr(e instanceof Error ? e.message : "Impossible"); } finally { setWsBusy(false); } }
  const preview = () => act(async () => { setChecks(null); setPlan(await api<Plan>("/api/v16/workspace/plan?environment=FOUNDER", { method: "POST", body: JSON.stringify(kind === "fonction" ? { kind, path, name: fname, args: fields.filter((f) => f.name.trim()), returns: ret, returns_arg: retArg } : kind === "champ" ? { kind, path, class_name: cls, fields: fields.filter((f) => f.name.trim()).slice(0, 1) } : { kind, path, class_name: cls, docstring: doc, fields: fields.filter((f) => f.name.trim()) }) })); });
  const apply = () => act(async () => { if (!plan) return; const r = await api<{ checks: Checks; state: WsState }>("/api/v16/workspace/apply?environment=FOUNDER", { method: "POST", body: JSON.stringify({ confirm_token: plan.confirm_token }) }); setChecks(r.checks); setWs(r.state); setPlan(null); });
  const keep = () => act(async () => { const r = await api<{ ok: boolean; state: WsState }>("/api/v16/workspace/keep?environment=FOUNDER", { method: "POST", body: JSON.stringify({ message: `Classe ${cls}` }) }); setWs(r.state); setChecks(null); setNote(r.ok ? "Gardé dans l’espace de travail (commit local, rien n’est envoyé ailleurs)." : "Rien à garder."); });
  const undo = () => act(async () => { const r = await api<{ state: WsState }>("/api/v16/workspace/undo?environment=FOUNDER", { method: "POST" }); setWs(r.state); setChecks(null); setNote("Annulé : l’espace de travail est revenu à son dernier état gardé."); });

  return <>
    <PageHeader eyebrow="Atelier" title="Atelier" description="À gauche, parlez à Brody. À droite, faites construire du code par Obsidure dans votre espace de travail : vous voyez, vous confirmez, vous gardez ou vous annulez." />
    <div className="atelier-grid">
      <Panel title="Brody" description="Conversation continue, mémoire et sources d’Obsidia. Lecture seule : il répond, il n’agit pas.">
        <div className="chat-box">
          {msgs.length === 0 ? <small>Posez une question : « Que sais-tu de KX108 ? », « Comment fonctionne Sigma ? »…</small> : null}
          {msgs.map((m, i) => <div key={i} className={`bubble ${m.role}`}><strong>{m.role === "user" ? "Vous" : m.role === "qwen" ? "Qwen (secours, non attesté)" : "Brody"}</strong><p>{m.text}</p>
            {m.role === "brody" && m.status !== "SUCCESS" && !m.fallback && m.status !== "OBSIDURE_PLAN" && i > 0 && msgs[i - 1].role === "user" ? <div className="row"><Button variant="secondary" disabled={busy} onClick={() => void askQwen(msgs[i - 1].text)}>Demander à Qwen (secours)</Button></div> : null}
            {m.sources?.length ? <details><summary>Fiches de mémoire proposées au modèle</summary>{m.sources.map((x, k) => <small key={k}>{x}</small>)}</details> : null}
            {m.engines?.length ? <details><summary>Ce que Brody a utilisé</summary><small>{m.engines.join(" · ")}</small></details> : null}</div>)}
          {busy ? <div className="bubble brody"><strong>Brody</strong><p>…</p></div> : null}
          <div ref={end} />
        </div>
        {error ? <InlineNotice tone="warning">{error}</InlineNotice> : null}
        <div className="row"><textarea rows={2} value={text} placeholder="Ex. : Crée une classe Client avec nom, age:int dans src/client.py — ou : Ajoute une fonction total(a:int, b:int) -> int" aria-label="Message à Brody" onChange={(e) => setText(e.target.value)}
          onKeyDown={(e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); void send(); } }} />
          <Button busy={busy} disabled={busy || !text.trim()} onClick={() => void send()}>Envoyer</Button>
          <Button variant="ghost" disabled={busy || msgs.length === 0} onClick={() => void clear()}>Effacer</Button></div>
      </Panel>

      <Panel title="Obsidure — espace de travail" description={ws ? `Dossier réel : ${ws.root}` : "Dossier réel sur ce PC"}>
        <div className="intent-try">
          <label>Que faire ?<select value={kind} onChange={(e) => { setKind(e.target.value); setPlan(null); }}><option value="classe">Créer une classe (nouveau fichier)</option><option value="champ">Ajouter un champ à une classe existante</option><option value="fonction">Ajouter une fonction</option></select></label>
          <label>Fichier<input value={path} onChange={(e) => setPath(e.target.value)} /></label>
          {kind !== "fonction" ? <label>Nom de la classe<input value={cls} onChange={(e) => setCls(e.target.value)} /></label> : <label>Nom de la fonction<input value={fname} onChange={(e) => setFname(e.target.value)} /></label>}
          {kind === "classe" ? <label>Description<input value={doc} onChange={(e) => setDoc(e.target.value)} /></label> : null}
          <small>{kind === "fonction" ? "Paramètres de la fonction :" : kind === "champ" ? "Le champ à ajouter :" : "Champs de la classe :"}</small>
          {(kind === "champ" ? fields.slice(0, 1) : fields).map((f, i) => <div className="row" key={i}><input aria-label="Nom" value={f.name} onChange={(e) => setFields(fields.map((x, j) => j === i ? { ...x, name: e.target.value } : x))} />
            <select aria-label="Type" value={f.annotation} onChange={(e) => setFields(fields.map((x, j) => j === i ? { ...x, annotation: e.target.value } : x))}><option value="str">texte</option><option value="int">entier</option><option value="float">décimal</option><option value="bool">oui/non</option></select></div>)}
          {kind === "fonction" ? <div className="row"><label>Retourne le type<select value={ret} onChange={(e) => setRet(e.target.value)}><option value="str">texte</option><option value="int">entier</option><option value="float">décimal</option><option value="bool">oui/non</option></select></label>
            <label>…en renvoyant le paramètre<select value={retArg} onChange={(e) => setRetArg(e.target.value)}><option value="">(une valeur par défaut)</option>{fields.filter((f) => f.name.trim()).map((f) => <option key={f.name} value={f.name}>{f.name}</option>)}</select></label></div> : null}
          <div className="row">{kind !== "champ" ? <Button variant="secondary" onClick={() => setFields([...fields, { name: "", annotation: "str" }])}>{kind === "fonction" ? "Ajouter un paramètre" : "Ajouter un champ"}</Button> : null}
            <Button busy={wsBusy} disabled={wsBusy} onClick={() => void preview()}>Voir le code</Button></div>
          {wsErr ? <InlineNotice tone="warning">{wsErr}</InlineNotice> : null}
          {note ? <InlineNotice tone="success">{note}</InlineNotice> : null}
          {plan ? <div className="next-step"><strong>Obsidure va écrire dans l’espace de travail :</strong>
            {Object.entries(plan.files).map(([f, code]) => <div key={f}><small>{f}</small><pre className="code-preview">{code}</pre></div>)}
            <small>Rien n’est encore écrit. Dossier : {plan.root}</small>
            <div className="row"><Button busy={wsBusy} disabled={wsBusy} onClick={() => void apply()}>Appliquer dans l’espace de travail</Button><Button variant="ghost" onClick={() => setPlan(null)}>Annuler</Button></div></div> : null}
          {checks ? <div className="next-step"><strong>Contrôle : {checks.compiles ? "le code compile" : "problème détecté"}</strong>
            <small>{checks.files_checked} fichier(s) Python contrôlé(s).</small>{checks.problems.map((p, i) => <small key={i}>{p}</small>)}
            {checks.tests ? <small>Tests : {checks.tests.ok ? "réussis" : "échec"} — {checks.tests.tail.join(" / ")}</small> : null}</div> : null}
          {ws?.has_changes ? <div className="next-step"><strong>Changements non gardés</strong>{ws.pending.map((l, i) => <small key={i}>{l}</small>)}
            <pre className="code-preview">{ws.diff || ws.diff_stat}</pre>
            <div className="row"><Button busy={wsBusy} disabled={wsBusy} onClick={() => void keep()}>Garder</Button><Button variant="secondary" busy={wsBusy} disabled={wsBusy} onClick={() => void undo()}>Annuler les changements</Button></div></div> : null}
          {ws ? <details className="cap-details"><summary>Contenu de l’espace de travail ({ws.files.length} fichier(s))</summary>{ws.files.map((f) => <small key={f}>{f}</small>)}{ws.history.map((h, i) => <small key={i}><Badge tone="neutral">gardé</Badge> {h}</small>)}</details> : null}
          <small>Écrit seulement dans ce dossier, avec son propre petit dépôt Git local : jamais de push, jamais dans vos projets. Le noyau KX108 n’est pas sollicité : c’est du travail de laboratoire que vous confirmez.</small>
        </div>
      </Panel>
    </div>
  </>;
}

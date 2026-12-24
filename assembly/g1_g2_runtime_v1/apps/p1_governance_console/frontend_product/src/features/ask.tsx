import { useState } from "react";
import { type Any, post, usePoll, why } from "../shared/api";
import { Btn, Field, Modal, Note } from "../shared/ui";
import { type AskContext, useLive } from "../shell/live";
import { useEspace, useTabs } from "../shell/tabs";

/** « Demander » : le contexte transmis est montré avant l'envoi, et l'exécutant est toujours choisi par la personne. */
export function AskDialog({ context, onClose }: { context: AskContext; onClose: () => void }) {
  const tabs = useTabs(); const ici = useEspace().id; const live = useLive(); const r = usePoll("/api/ws/resources"); const s = usePoll("/api/ws/sessions");
  const [engine, setEngine] = useState(""); const [text, setText] = useState(""); const [busy, setBusy] = useState(false); const [error, setError] = useState("");
  const models: Any[] = (r.data?.items || []).filter((x: Any) => x.kind === "model_local"); const agents: Any[] = (s.data?.kinds || []).filter((k: Any) => ["claude", "codex", "agy"].includes(k.id) && k.present);
  const running = live.sessions.filter((x) => x.alive && x.agent);
  const paths = context.paths || [];
  const wrapped = `${text}\n\nContexte choisi : ${context.label}${paths.length ? `\nFichiers :\n${paths.map((p) => `- ${p}`).join("\n")}` : ""}${context.text ? `\n\n${context.text.slice(0, 6000)}` : ""}`;
  async function send(e: React.FormEvent) {
    e.preventDefault(); setBusy(true); setError("");
    try {
      const [type, id] = [engine.slice(0, engine.indexOf(":")), engine.slice(engine.indexOf(":") + 1)];
      if (type === "model") { sessionStorage.setItem(`obsidia.chat.draft.${ici}`, JSON.stringify({ message: text, model: id, context: paths, context_text: context.text || "", label: context.label })); onClose(); tabs.open(`/chat?n=${Date.now()}`); }
      else if (type === "agent") { const x = await post<Any>("/api/ws/sessions", { kind: id, cwd: context.cwd || "", project_id: context.project_id || "", title: `Demande · ${context.label}`.slice(0, 80), prompt: wrapped }); live.refresh(); onClose(); tabs.open(`/session/obsidia/${x.id}`); }
      else if (type === "brody") { sessionStorage.setItem(`obsidia.brody.draft.${ici}`, text); await navigator.clipboard?.writeText(text).catch(() => undefined); onClose(); tabs.open("/brody"); }
      else { await navigator.clipboard.writeText(wrapped); onClose(); tabs.open(`/session/obsidia/${id}`); }
    } catch (x) { setError(why(x)); setBusy(false); }
  }
  return <Modal title="Demander" onClose={onClose}><form className="ob-form" onSubmit={(e) => void send(e)}>
    <Field label="Votre demande"><textarea autoFocus required rows={4} value={text} onChange={(e) => setText(e.target.value)} /></Field>
    <Field label="Exécutant"><select required value={engine} onChange={(e) => setEngine(e.target.value)}><option value="">Choisir</option><optgroup label="Modèles locaux (le contenu reste sur la machine)">{models.map((m) => <option key={m.id} value={`model:${m.name}`}>{m.name}</option>)}</optgroup><optgroup label="Nouvelle session (service externe de l’outil)">{agents.map((a) => <option key={a.id} value={`agent:${a.id}`}>{a.label}</option>)}</optgroup>{running.length > 0 && <optgroup label="Session ouverte (copie la demande, à coller)">{running.map((x) => <option key={x.id} value={`session:${x.id}`}>{x.title}</option>)}</optgroup>}<optgroup label="Obsidia natif"><option value="brody:">Brody (question seule, copiée, sans le contexte)</option></optgroup></select></Field>
    <div className="ob-context"><strong>Contexte transmis</strong><p>{context.label}</p>{paths.map((p) => <code key={p}>{p}</code>)}{context.text && <pre>{context.text.slice(0, 1500)}{context.text.length > 1500 ? "\n…" : ""}</pre>}</div>
    {engine.startsWith("agent:") && <Note tone="warn">Le contexte et les fichiers lus par cet outil sont envoyés à son fournisseur.</Note>}{error && <Note tone="error">{error}</Note>}
    <div className="ob-actions"><Btn onClick={onClose}>Annuler</Btn><button className="ob-btn primary" disabled={busy || !engine}>Envoyer</button></div></form></Modal>;
}

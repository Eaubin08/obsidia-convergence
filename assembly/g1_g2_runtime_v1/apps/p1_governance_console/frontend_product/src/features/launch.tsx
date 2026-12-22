import { useEffect, useState } from "react";
import { type Any, baseName, get, post, usePoll, why } from "../shared/api";
import { Btn, Field, Modal, Note } from "../shared/ui";
import { type LaunchPreset, useLive } from "../shell/live";
import { useTabs } from "../shell/tabs";

const MODE: Record<string, string> = { default: "Réglage habituel de l’outil", plan: "Plan : propose sans modifier", acceptEdits: "Accepte les modifications de fichiers", "read-only": "Lecture seule", "workspace-write": "Écriture dans le dossier de travail", "accept-edits": "Accepte les modifications de fichiers" };

/** Lance un vrai processus dans un terminal tenu par le serveur local. */
export function LaunchDialog({ preset, onClose }: { preset: LaunchPreset; onClose: () => void }) {
  const tabs = useTabs(); const live = useLive();
  const s = usePoll("/api/ws/sessions"); const p = usePoll("/api/ws/projects"); const [models, setModels] = useState<string[]>([]);
  const [f, setF] = useState<Any>({ kind: "claude", cwd: "", title: "", prompt: "", model: "", mode: "", project_id: "", ...preset });
  const [busy, setBusy] = useState(false); const [error, setError] = useState("");
  const set = (k: string, v: string) => setF((x: Any) => ({ ...x, [k]: v }));
  const kinds: Any[] = s.data?.kinds || []; const kind = kinds.find((k) => k.id === f.kind);
  useEffect(() => { if (f.kind === "ollama") void get<{ items: Any[] }>("/api/ws/resources").then((r) => setModels(r.items.filter((x) => x.kind === "model_local").map((x) => x.name as string))).catch(() => setModels([])); }, [f.kind]);
  const dirs = [...new Set<string>([...(p.data?.items || []).flatMap((x: Any) => [...x.repos.map((r: Any) => r.path), ...x.folders]), ...(p.data?.unattached_repos || []).map((r: Any) => r.path)])];
  async function start(e: React.FormEvent) {
    e.preventDefault(); setBusy(true); setError("");
    try { const r = await post<Any>("/api/ws/sessions", { ...f, title: f.title || (f.cwd ? `${kind?.label || f.kind} · ${baseName(f.cwd)}` : "") }); live.refresh(); onClose(); tabs.open(`/session/obsidia/${r.id}`); }
    catch (x) { setError(why(x)); setBusy(false); }
  }
  return <Modal title={f.attach ? "Rejoindre la session" : f.resume ? "Reprendre la session" : "Lancer une session"} onClose={onClose}><form className="ob-form" onSubmit={(e) => void start(e)}>
    <Field label="Outil"><select value={f.kind} disabled={!!f.resume || !!f.attach} onChange={(e) => setF({ ...f, kind: e.target.value, mode: "", model: "" })}>{kinds.map((k) => <option key={k.id} value={k.id} disabled={!k.present}>{k.label}{k.present ? "" : " (introuvable)"}</option>)}</select></Field>
    {f.kind === "ssh" ? <Field label="Destination (utilisateur@machine)"><input required value={f.destination || ""} onChange={(e) => set("destination", e.target.value)} /></Field> : <Field label="Dossier de travail"><input list="ob-dirs" value={f.cwd} placeholder="Votre dossier personnel si vide" onChange={(e) => set("cwd", e.target.value)} /><datalist id="ob-dirs">{dirs.map((d) => <option key={d} value={d} />)}</datalist></Field>}
    <Field label="Projet"><select value={f.project_id} onChange={(e) => set("project_id", e.target.value)}><option value="">Aucun</option>{(p.data?.items || []).map((x: Any) => <option key={x.id} value={x.id}>{x.name}</option>)}</select></Field>
    {f.kind === "ollama" ? <Field label="Modèle"><select required value={f.model} onChange={(e) => set("model", e.target.value)}><option value="">Choisir</option>{models.map((m) => <option key={m}>{m}</option>)}</select></Field> : ["claude", "codex", "agy", "gemini"].includes(f.kind) && !f.attach && <Field label="Modèle (celui de l’outil si vide)"><input value={f.model} onChange={(e) => set("model", e.target.value)} /></Field>}
    {!!kind?.modes?.length && !f.attach && <Field label="Permissions"><select value={f.mode} onChange={(e) => set("mode", e.target.value)}><option value="">{MODE.default}</option>{kind.modes.filter((m: string) => m !== "default").map((m: string) => <option key={m} value={m}>{MODE[m] || m}</option>)}</select></Field>}
    <Field label="Nom de l’onglet"><input value={f.title} onChange={(e) => set("title", e.target.value)} /></Field>
    {["claude", "codex", "agy"].includes(f.kind) && !f.attach && !f.resume && <Field label="Première instruction (facultatif, envoyée au lancement)"><textarea rows={5} value={f.prompt} onChange={(e) => set("prompt", e.target.value)} /></Field>}
    {f.kind === "powershell" && <Field label="Commande au démarrage (facultatif)"><textarea rows={2} value={f.prompt} onChange={(e) => set("prompt", e.target.value)} /></Field>}
    {f.resume && <Note>La conversation native est reprise dans un nouveau terminal. Si elle est déjà ouverte ailleurs, fermez-la d’abord là-bas.</Note>}
    <Note>Les permissions demandées par l’outil restent les siennes. Elles ne valent pas autorisation KX108.</Note>
    {s.data && !s.data.terminal_available && <Note tone="error">Composant de terminal absent du serveur.</Note>}{error && <Note tone="error">{error}</Note>}
    <div className="ob-actions"><Btn onClick={onClose}>Annuler</Btn><button className="ob-btn primary" disabled={busy || !kind?.present}>{busy ? "Lancement…" : f.attach ? "Rejoindre" : f.resume ? "Reprendre" : "Lancer"}</button></div>
  </form></Modal>;
}

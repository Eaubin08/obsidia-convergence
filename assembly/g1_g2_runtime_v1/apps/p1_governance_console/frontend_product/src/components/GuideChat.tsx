import { useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { ArrowLeft, Bot, Send, X } from "lucide-react";
import { get, post } from "../lib/api";
import { GUIDES } from "../lib/guides";
import type { Guide } from "../lib/guides";
import type { Environment } from "../lib/api";

type Source = { n: number; path: string; heading: string; excerpt: string };
type Msg = { role: "user" | "assistant"; content: string; sources?: Source[]; unsupported?: string[] };
type Status = { reachable: boolean; model: string | null; reason: string | null };
type Answer = { ok: boolean; answer?: string; reason?: string; sources?: Source[]; unsupported_details?: string[] };

const REASONS: Record<string, string> = {
  OLLAMA_UNREACHABLE: "Le modèle local (Ollama) n’est pas lancé. Les parcours ci-dessus fonctionnent quand même.",
  NO_QWEN_MODEL_INSTALLED: "Aucun modèle Qwen n’est installé dans Ollama. Les parcours restent disponibles.",
  OLLAMA_NO_ANSWER: "Le modèle n’a pas répondu à temps. Réessayez, ou utilisez un parcours.",
  OLLAMA_EMPTY_ANSWER: "Le modèle n’a rien répondu. Reformulez votre question.",
  QUESTION_TOO_LONG: "Question trop longue (800 caractères au plus).",
};

/** `onExit` : ouvert depuis le bouton « Guide » de la barre haute, sans bouton flottant concurrent. */
export function GuideChat({ environment, page, onExit }: { environment: Environment; page: string; onExit?: () => void }) {
  const [open, setOpen] = useState(() => { if (onExit) return true; try { return localStorage.getItem("obsidia.guide.open") === "1"; } catch { return false; } });
  const [guide, setGuide] = useState<Guide | null>(null);
  const [messages, setMessages] = useState<Msg[]>([]);
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const [status, setStatus] = useState<Status | null>(null);
  const bottom = useRef<HTMLDivElement>(null);
  const setOpenSaved = (value: boolean) => { if (onExit) return void (!value && onExit()); setOpen(value); try { localStorage.setItem("obsidia.guide.open", value ? "1" : "0"); } catch { /* ignoré */ } };

  useEffect(() => { if (open && !status) void get<Status>("/api/v16/guide/status").then(setStatus).catch(() => setStatus({ reachable: false, model: null, reason: "OLLAMA_UNREACHABLE" })); }, [open, status]);
  useEffect(() => { bottom.current?.scrollIntoView?.({ block: "end" }); }, [messages, busy, guide]);

  async function send() {
    const question = text.trim();
    if (!question || busy) return;
    const history = messages.map(({ role, content }) => ({ role, content }));
    setMessages([...history, { role: "user", content: question }]); setText(""); setBusy(true); setGuide(null);
    try {
      const res = await post<Answer>("/api/v16/guide/ask", { question, page, history });
      setMessages((m) => [...m, { role: "assistant", content: res.ok && res.answer ? res.answer : (REASONS[res.reason || ""] || "Je n’ai pas pu répondre. Essayez un parcours."), sources: res.ok ? res.sources : undefined, unsupported: res.ok ? res.unsupported_details : undefined }]);
    } catch { setMessages((m) => [...m, { role: "assistant", content: "Je n’ai pas pu joindre le serveur. Essayez un parcours." }]); }
    finally { setBusy(false); }
  }

  if (!open) return <button type="button" className="guide-fab" onClick={() => setOpenSaved(true)} aria-label="Ouvrir le guide"><Bot size={18} /> Guide</button>;
  const guides = GUIDES.filter((g) => !g.founderOnly || environment === "FOUNDER");
  return <aside className="guide-panel" aria-label="Guide Obsidia">
    <header className="guide-head"><div><strong>Guide Obsidia</strong><small>{status?.reachable && status.model ? `Questions libres : ${status.model} (local)` : "Parcours guidés (questions libres indisponibles)"}</small></div><button type="button" className="icon-button" onClick={() => setOpenSaved(false)} aria-label="Fermer le guide"><X size={16} /></button></header>
    <div className="guide-body">
      {guide ? <div className="guide-steps">
        <button type="button" className="guide-back" onClick={() => setGuide(null)}><ArrowLeft size={14} /> Tous les parcours</button>
        <h3>{guide.title}</h3>
        <ol>{guide.steps.map((s) => <li key={s.text}>{s.text}{s.to && <> <Link to={s.to} className="guide-link">{s.linkLabel || "Y aller"}</Link></>}</li>)}</ol>
        {guide.note && <p className="guide-note">{guide.note}</p>}
      </div> : <>
        {messages.length === 0 && <p className="guide-hello">Bonjour. Que voulez-vous faire ? Choisissez un parcours, ou posez votre question en bas.</p>}
        <div className="guide-list">{guides.map((g) => <button type="button" key={g.id} className="guide-item" onClick={() => setGuide(g)}>{g.title}</button>)}</div>
        {messages.map((m, i) => <div key={i} className={`guide-msg guide-msg-${m.role}`}>{m.content}{m.unsupported && m.unsupported.length > 0 && <div className="guide-warning">⚠ À vérifier : {m.unsupported.join(", ")} ne figure pas dans les sources retrouvées.</div>}{m.sources && m.sources.length > 0 && <details className="guide-sources"><summary>Sources ({m.sources.length})</summary><ul>{m.sources.map((src) => <li key={src.n}><strong>[{src.n}]</strong> {src.path} › {src.heading}<small>{src.excerpt}</small></li>)}</ul></details>}</div>)}
        {busy && <div className="guide-msg guide-msg-assistant">Je réfléchis… (quelques secondes)</div>}
      </>}
      <div ref={bottom} />
    </div>
    <footer className="guide-input">
      <input value={text} placeholder={status && !status.reachable ? "Questions libres indisponibles" : "Posez votre question…"} disabled={busy || (status !== null && !status.reachable)} maxLength={800} aria-label="Votre question" onChange={(e) => setText(e.target.value)} onKeyDown={(e) => { if (e.key === "Enter") void send(); }} />
      <button type="button" className="button button-primary" disabled={busy || !text.trim() || (status !== null && !status.reachable)} onClick={() => void send()} aria-label="Envoyer"><Send size={14} /></button>
    </footer>
    <small className="guide-foot">Le guide conseille seulement : il ne clique pas, n’écrit rien et ne voit pas vos clés.</small>
  </aside>;
}

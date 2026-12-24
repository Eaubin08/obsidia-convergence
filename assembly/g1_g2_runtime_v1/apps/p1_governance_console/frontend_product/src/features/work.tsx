import { type Any, api, get, num, usePoll, useViewState, why } from "../shared/api";
import { Btn, Field, Head, Note, Props, Table } from "../shared/ui";
import { TabContext, useEspace, useTabs, useTabTitle } from "../shell/tabs";
import { useContext, useEffect, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";

/** Rendu lisible de toute réponse structurée : jamais de JSON brut. */
export function DataView({ data, depth = 0 }: { data: unknown; depth?: number }): React.ReactNode {
  const scalar = (v: unknown) => v === null || typeof v !== "object"; const human = (k: string) => { const t = k.replace(/_/g, " "); return t[0]?.toUpperCase() + t.slice(1); };
  const show = (v: unknown) => (v === null || v === "" ? <span className="ob-dim">vide</span> : typeof v === "boolean" ? (v ? "oui" : "non") : String(v));
  if (scalar(data)) return <>{show(data)}</>;
  if (Array.isArray(data)) {
    if (!data.length) return <span className="ob-dim">aucun</span>; if (data.every(scalar)) return <ul className="ob-plain">{data.map((v, i) => <li key={i}>{show(v)}</li>)}</ul>;
    const rows = data as Any[]; const keys = [...new Set(rows.flatMap((r) => (r && typeof r === "object" ? Object.keys(r) : [])))]; const simple = keys.filter((k) => rows.every((r) => scalar(r?.[k]) || (Array.isArray(r[k]) && r[k].every(scalar)))).slice(0, 7);
    return <Table id={`d${depth}${keys.slice(0, 3).join("")}`} rows={rows.map((r, i) => ({ ...r, _i: i }))} rowKey="_i" search={rows.length > 8} cols={simple.map((k) => ({ key: k, label: human(k), value: (r: Any) => (Array.isArray(r[k]) ? r[k].join(", ") : typeof r[k] === "boolean" ? (r[k] ? "oui" : "non") : r[k]), render: (r: Any) => (Array.isArray(r[k]) ? r[k].join(", ") : show(r[k] ?? null)) }))} />;
  }
  const entries = Object.entries(data as Any);
  return <><Props rows={entries.filter(([, v]) => scalar(v)).map(([k, v]) => [human(k), show(v)])} />{entries.filter(([, v]) => !scalar(v)).map(([k, v]) => (depth < 2 ? <section key={k} className="ob-block"><h3>{human(k)}</h3><DataView data={v} depth={depth + 1} /></section> : <details key={k}><summary>{human(k)}</summary><DataView data={v} depth={depth + 1} /></details>))}</>;
}

export function ChatPage({ params }: { params: URLSearchParams }) {
  const tabs = useTabs(); const ici = useEspace().id; const surface = useContext(TabContext).id; const nav = useNavigate(); const [id, setId] = useState(params.get("id") || ""); const [msgs, setMsgs] = useState<Any[]>([]); const [text, setText] = useViewState("chat.texte", ""); const [model, setModel] = useState(params.get("modele") || ""); const [ctx, setCtx] = useState<string[]>([]); const [note, setNote] = useState(""); const [busy, setBusy] = useState(false); const [error, setError] = useState(""); const [title, setTitle] = useState("Conversation locale");
  const r = usePoll<Any>("/api/ws/resources"); const models: Any[] = (r.data?.items || []).filter((x: Any) => x.kind === "model_local"); const stop = useRef<AbortController | null>(null); const end = useRef<HTMLDivElement>(null); const started = useRef(false); useTabTitle(title);
  async function send(message: string, m = model, context = ctx, extra = note) {
    if (!message.trim() || busy) return; setBusy(true); setError(""); setText(""); setMsgs((o) => [...o, { role: "user", content: message }, { role: "assistant", content: "", model: m }]); if (!id) setTitle(message.slice(0, 40)); stop.current = new AbortController();
    try {
      const res = await fetch("/api/ws/chat", { method: "POST", signal: stop.current.signal, headers: { "Content-Type": "application/json", "X-Obsidia-Environment": "FOUNDER" }, body: JSON.stringify({ id, message, model: m, context, context_text: id ? "" : extra }) });
      if (!res.ok || !res.body) throw new Error((await res.json())?.detail?.reason || "Erreur");
      const reader = res.body.getReader(); const dec = new TextDecoder(); let buf = "";
      for (;;) { const { done, value } = await reader.read(); if (done) break; buf += dec.decode(value, { stream: true }); const lines = buf.split("\n"); buf = lines.pop() || ""; for (const l of lines) { const x = JSON.parse(l); if (x.id) { setId(x.id); setCtx(x.context); if (x.id !== id) nav(`/chat?id=${x.id}`, { replace: true }); } if (x.d) setMsgs((o) => [...o.slice(0, -1), { ...o[o.length - 1], content: o[o.length - 1].content + x.d }]); if (x.done) { if (x.error) setError(`Le modèle s’est interrompu : ${x.error}`); setMsgs((o) => [...o.slice(0, -1), { ...o[o.length - 1], stats: x.stats }]); } } }
    } catch (e) { if ((e as Error).name !== "AbortError") setError(why(e)); } finally { setBusy(false); }
  }
  useEffect(() => { if (started.current) return; started.current = true; if (id) { void get<Any>(`/api/ws/chat/${id}`).then((c) => { setMsgs(c.messages); setModel(c.model); setCtx(c.context); setTitle(c.title.slice(0, 40)); }).catch((e) => setError(why(e))); return; } const d = params.get("n") && sessionStorage.getItem(`obsidia.chat.draft.${ici}`); if (d) { sessionStorage.removeItem(`obsidia.chat.draft.${ici}`); const x = JSON.parse(d); setModel(x.model); setCtx(x.context); setNote(x.context_text); setTitle(x.label); void send(x.message, x.model, x.context, x.context_text); } }, []); // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => { end.current?.scrollIntoView({ block: "end" }); }, [msgs]);
  return <div className="ob-chat"><Head title={title} sub="Modèle local sans outil ni accès aux fichiers, sauf ceux listés comme contexte." actions={id ? <Btn onClick={() => void api(`/api/ws/chat/${id}`, { method: "DELETE" }).then(() => tabs.close(surface))}>Supprimer</Btn> : undefined} /><div className="ob-chat-body">{msgs.map((m, i) => <article key={i} className={m.role}><pre>{m.content || (busy ? "…" : "(sans réponse)")}</pre>{m.stats?.output_tokens != null && <small>{m.model} · {num(m.stats.input_tokens)} jetons lus, {num(m.stats.output_tokens)} écrits · {m.stats.seconds} s</small>}{m.incomplete && <small>Réponse interrompue</small>}</article>)}<div ref={end} /></div>{error && <Note tone="error">{error}</Note>}
    {(ctx.length > 0 || note) && <p className="ob-dim">Contexte : {ctx.join(", ")}{note && " extrait joint"}</p>}
    <form className="ob-composer" onSubmit={(e) => { e.preventDefault(); void send(text); }}><Field label="Modèle"><select required value={model} onChange={(e) => setModel(e.target.value)}><option value="">Choisir</option>{models.map((m) => <option key={m.id}>{m.name}</option>)}</select></Field><textarea aria-label="Message" rows={3} value={text} onChange={(e) => setText(e.target.value)} onKeyDown={(e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); void send(text); } }} />{busy ? <Btn onClick={() => stop.current?.abort()}>Interrompre</Btn> : <button className="ob-btn primary" disabled={!model || !text.trim()}>Envoyer</button>}</form></div>;
}

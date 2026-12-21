import { useEffect, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { api } from "../lib/api";
import { Badge, Button } from "../components/ui";
import { ChatSpace } from "../components/ChatSpace";

type Conv = { id: string; title: string; at: string };
type Rec = { level: string; title: string; why: string; prompt: string | null; href: string | null; label: string };
const TONE: Record<string, "red" | "amber" | "green"> = { "Gouverner l'existant": "red", "Comprendre et optimiser": "amber", "Construire et maintenir": "green" };

// Assistant du Fondateur : une conversation comme dans ChatGPT, qui connaît toute la pile Obsidia,
// avec les conseils du jour (P1 appliqué au Fondateur : gouverner, optimiser, construire).
export function AssistantPage() {
  const [convs, setConvs] = useState<Conv[]>([]); const [cur, setCur] = useState("all");
  const [recs, setRecs] = useState<Rec[] | null>(null); const [showGuide, setShowGuide] = useState(true); const [allRecs, setAllRecs] = useState(false);
  const [inject, setInject] = useState({ text: "", n: 0 });
  const loadConvs = () => api<{ items: Conv[] }>("/api/v16/assistant/conversations?environment=FOUNDER").then((r) => setConvs(r.items)).catch(() => undefined);
  const [params, setParams] = useSearchParams();
  useEffect(() => { const q = params.get("q"); if (q) { setParams({ t: "discuter" }, { replace: true }); void ask(q); } }, []);
  useEffect(() => { void loadConvs(); void api<{ items: Rec[] }>("/api/v16/assistant/guide?environment=FOUNDER").then((r) => setRecs(r.items)).catch(() => setRecs([])); }, []);
  async function newConv() { setShowGuide(false); const r = await api<{ scope: string }>("/api/v16/assistant/conversations?environment=FOUNDER", { method: "POST" }); setCur(r.scope); await loadConvs(); }
  async function drop(id: string) { await api(`/api/v16/assistant/conversations/${id}?environment=FOUNDER`, { method: "DELETE" }); if (cur === `c-${id}`) setCur("all"); await loadConvs(); }
  async function ask(text: string) { setShowGuide(false); if (cur === "all") { await newConv(); } setInject((x) => ({ text, n: x.n + 1 })); window.setTimeout(() => void loadConvs(), 4000); }
  return <div className="assistant-layout">
    <aside className="assistant-side"><Button onClick={() => void newConv()}>+ Nouvelle conversation</Button>
      <button type="button" className={`conv-item${cur === "all" ? " on" : ""}`} onClick={() => setCur("all")}>Conversation générale</button>
      {convs.map((c) => <div key={c.id} className={`conv-item${cur === `c-${c.id}` ? " on" : ""}`}><button type="button" onClick={() => setCur(`c-${c.id}`)}>{c.title}</button>
        <button type="button" className="conv-del" aria-label="Supprimer" onClick={() => void drop(c.id)}>×</button></div>)}
    </aside>
    <section className="assistant-main">
      <div className="guide-box"><div className="row"><strong>Conseils du jour</strong><Button variant="ghost" onClick={() => setShowGuide(!showGuide)}>{showGuide ? "Replier" : "Déplier"}</Button>{showGuide && recs && recs.length > 3 ? <Button variant="ghost" onClick={() => setAllRecs(!allRecs)}>{allRecs ? "Voir moins" : `Voir les ${recs.length} conseils`}</Button> : null}</div>
        {showGuide ? (recs === null ? <small>Calcul sur l’état réel de la pile…</small> : <div className="guide-list">{(allRecs ? recs : recs.slice(0, 3)).map((r, i) => <div key={i} className="guide-card"><div className="row"><Badge tone={TONE[r.level] || "neutral"}>{r.level}</Badge><strong>{r.title}</strong></div><small>{r.why}</small>
          {r.prompt ? <Button variant="secondary" onClick={() => void ask(r.prompt!)}>{r.label}</Button> : r.href ? <Link className="nav-link" to={r.href}>{r.label}</Link> : null}</div>)}</div>) : null}</div>
      <ChatSpace scope={cur} bare title="" lead="" inject={inject} placeholder="Dites ce que vous voulez : question, construction, chantier, risque, preuve, test…"
        abilities={[{ group: "Comprendre", items: ["Que sais-tu de KX108 et de son autorité de décision ?", "Qui est Brody ?"] },
          { group: "Mes chantiers", items: ["Où en sont mes chantiers ?", "Que dois-je faire sur le chantier BRODY Contexte ?"] },
          { group: "Contrôler et décider", items: ["Les preuves du noyau sont-elles complètes ?", "Quel est le risque d’un virement de 5000 euros ?", "Demande au noyau si je peux créer un nouveau fichier", "Quelles sont les dernières traces ?", "Quels sont les invariants ?"] },
          { group: "Construire", items: ["Crée une classe Client avec nom, age:int dans src/client.py"] },
          { group: "Skills (confier à une IA)", items: ["Confie à Qwen : résumer le rôle de Sigma"] },
          { group: "Capacités et laboratoire", items: ["Quel est l’état des capacités ?", "Rejoue les tests de CAP-OBS-03"] }]} />
    </section>
  </div>;
}

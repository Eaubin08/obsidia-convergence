import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../lib/api";
import { Badge, Button, Panel } from "../components/ui";

type Comp = { name: string; state: "ok" | "warn" | "down"; detail: string };
type Layer = { n: number; title: string; role: string; what: string[]; ask: string[]; tab: string; tabLabel: string; comps: string[] };
const TONE: Record<string, "green" | "amber" | "red"> = { ok: "green", warn: "amber", down: "red" };

// Carte du projet : les couches d'Obsidia, ce que chacune fait, son état réel, et comment la piloter depuis le chat.
const LAYERS: Layer[] = [
  { n: 1, title: "Gouvernance", role: "Décide, conseille, prouve", what: ["Noyau KX108 : seule autorité de décision (aujourd’hui en HOLD tant que vous ne signez pas).", "Sigma : avis consultatif, n’autorise jamais.", "Preuves : théorèmes Lean, racines de preuve (Merkle), journal tracé."],
    ask: ["Demande au noyau si je peux créer un nouveau fichier", "Quels sont les invariants ?", "Les preuves du noyau sont-elles complètes ?", "Quel est le risque d’un virement de 5000 euros ?", "Quelles sont les dernières traces ?"], tab: "piloter", tabLabel: "Voir la pile mesurée", comps: ["Noyau KX108", "Preuves Lean du noyau"] },
  { n: 2, title: "Cognition (Brody)", role: "Comprend, retrouve, répond", what: ["Mémoire native, contexte, raisonnement, composition de réponses, voix.", "Il comprend et propose ; il ne décide ni n’exécute rien."],
    ask: ["Que sais-tu de KX108 et de son autorité de décision ?", "Qui est Brody ?", "Que dit la mémoire sur le routeur Brody ?"], tab: "discuter", tabLabel: "Parler à Brody", comps: ["Mémoire d'Obsidia", "IA locale (Qwen)"] },
  { n: 3, title: "Construction (Obsidure)", role: "Propose, compile, répare", what: ["Prépare du code (classe, champ, fonction), le compile, le contrôle.", "Tout s’écrit dans un espace de travail à vous, après votre confirmation."],
    ask: ["Crée une classe Client avec nom, age:int dans src/client.py", "Ajoute un champ email à Client dans src/client.py", "Ajoute une fonction total(a:int, b:int) -> int dans src/calcul.py"], tab: "construire", tabLabel: "Ouvrir l’espace de travail", comps: ["Espace de travail d'Obsidure"] },
  { n: 4, title: "Capacités et sources", role: "Ce qu’Obsidia sait faire, d’où ça vient", what: ["Chaque capacité est reprise depuis une source figée, avec ses tests d’origine rejoués.", "Le dépôt unique (OBSIDIA_UNIFIED) garde les sources et leurs empreintes."],
    ask: ["Quel est l’état des capacités ?", "Rejoue les tests de CAP-OBS-03", "Importe le dépôt Eaubin08/obsidia-unified"], tab: "piloter", tabLabel: "Voir les capacités", comps: ["Dépôt unique (OBSIDIA_UNIFIED)"] },
  { n: 5, title: "Travail en cours", role: "Chantiers, missions, skills", what: ["Vos chantiers actifs, reliés aux capacités.", "Skills : confier un travail à une IA, contrôler son retour."],
    ask: ["Où en sont mes chantiers ?", "Que dois-je faire sur le chantier BRODY Contexte ?", "Confie à Qwen : résumer le rôle de Sigma"], tab: "skills", tabLabel: "Ouvrir les skills", comps: [] },
  { n: 6, title: "Outils et connexions", role: "Ce qui relie Obsidia à l’extérieur", what: ["GitHub et Gmail en lecture seule, Ollama en local.", "Processus : suites d’étapes en lecture seule."],
    ask: ["Où en sont mes chantiers ?"], tab: "outils", tabLabel: "Ouvrir les outils", comps: [] },
];

export function MapPage({ go }: { go: (tab: string, q?: string) => void }) {
  const [comps, setComps] = useState<Comp[]>([]);
  useEffect(() => { void api<{ components: Comp[] }>("/api/v16/stack/status?environment=FOUNDER").then((r) => setComps(r.components)).catch(() => undefined); }, []);
  return <div className="atelier-simple">
    <h1>Carte du projet</h1>
    <p className="atelier-lead">Les couches d’Obsidia, ce que chacune fait et son état réel. Cette page est une banque de repères : on pilote tout depuis le chat. Chaque bouton « Demander » envoie la phrase au chat.</p>
    {LAYERS.map((l) => <Panel key={l.n} title={`${l.n}. ${l.title} — ${l.role}`}>
      <ul>{l.what.map((w, i) => <li key={i}><small>{w}</small></li>)}</ul>
      {l.comps.map((c) => { const k = comps.find((x) => x.name === c); return k ? <div key={c} className="row"><Badge tone={TONE[k.state]}>{k.state === "ok" ? "OK" : k.state === "warn" ? "À regarder" : "Hors service"}</Badge><small>{k.name} : {k.detail}</small></div> : null; })}
      <div className="row">{l.ask.map((a) => <Button key={a} variant="secondary" onClick={() => go("discuter", a)}>{a}</Button>)}</div>
      <div className="row"><Button variant="ghost" onClick={() => go(l.tab)}>{l.tabLabel}</Button></div>
    </Panel>)}
    <small>Pour le détail du projet : <Link className="nav-link" to="/hub?t=fonctions">État des fonctions</Link> · <Link className="nav-link" to="/hub?t=preuves">Historique & preuves</Link></small>
  </div>;
}

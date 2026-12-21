import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../lib/api";
import { Badge, Button, InlineNotice, Panel } from "../components/ui";
import { LabRunner, WorksitesBoard } from "./PilotPage";

type Comp = { name: string; state: "ok" | "warn" | "down"; detail: string };
type Cap = { id: string; dir: string; name: string; status: string; passed: number | null; failed: number | null; aside: number; when: string | null; usable_in_p1: boolean };
type Stack = { components: Comp[]; capabilities: Cap[] };
const TONE: Record<string, "green" | "amber" | "red"> = { ok: "green", warn: "amber", down: "red" };
const LABEL: Record<string, string> = { ok: "OK", warn: "À regarder", down: "Hors service" };

// Gouvernance : piloter toute la pile Obsidia avec des mesures réelles et des gestes réels (confirmés), pas une simple description.
export function CockpitPage() {
  const [tab, setTab] = useState<"pile" | "chantiers" | "decider">("pile");
  const [stack, setStack] = useState<Stack | null>(null); const [err, setErr] = useState(""); const [busy, setBusy] = useState(false);
  async function load() { setBusy(true); try { setStack(await api<Stack>("/api/v16/stack/status?environment=FOUNDER")); setErr(""); } catch (e) { setErr(e instanceof Error ? e.message : "Mesure impossible"); } finally { setBusy(false); } }
  useEffect(() => { void load(); }, []);
  const tabBtn = (id: typeof tab, label: string) => <Button variant={tab === id ? "primary" : "secondary"} onClick={() => setTab(id)}>{label}</Button>;
  return <div className="atelier-simple">
    <h1>Gouvernance</h1>
    <p className="atelier-lead">Pilotez toute la pile Obsidia : ce qui tourne vraiment, ce qui est testé, ce qui avance, et ce que le noyau autorise. Chaque geste réel passe par votre confirmation.</p>
    <div className="row pilot-tabs">{tabBtn("pile", "La pile et les capacités")}{tabBtn("chantiers", "Mes chantiers")}{tabBtn("decider", "Décider et signer")}</div>
    {err ? <InlineNotice tone="warning">{err}</InlineNotice> : null}
    {tab === "pile" ? <>
      <Panel title="État mesuré à l’instant" description="Chaque ligne est vérifiée au moment où vous ouvrez la page, pas lue dans un document."><div className="comp-grid">
        {(stack?.components ?? []).map((c) => <div key={c.name} className="comp-card"><div className="row"><strong>{c.name}</strong><Badge tone={TONE[c.state]}>{LABEL[c.state]}</Badge></div><small>{c.detail}</small></div>)}</div>
        <div className="row"><Button variant="secondary" busy={busy} disabled={busy} onClick={() => void load()}>Remesurer</Button>
          <LabRunner kind="verify_sources" params={{}} label="Vérifier toutes les sources (réel)" /></div></Panel>
      <Panel title="Capacités d’Obsidia" description="Ce qui est repris, testé, et rejouable. « Rejouer » relance ses tests d’origine après votre confirmation.">
        <div className="cap-table">{(stack?.capabilities ?? []).map((c) => <div key={c.id} className="cap-row"><div><strong>{c.id}</strong> <small>{c.name}</small>
          <small>{c.passed ?? "?"} tests réussis · {c.failed ?? "?"} en échec · {c.aside} mis à part{c.when ? ` · ${c.when.slice(0, 10)}` : ""}{c.usable_in_p1 ? " · utilisable dans l’interface" : ""}</small></div>
          <LabRunner key={c.dir} kind="retest" params={{ capability_dir: c.dir }} label="Rejouer" /></div>)}</div></Panel></> : null}
    {tab === "chantiers" ? <WorksitesBoard /> : null}
    {tab === "decider" ? <Panel title="Décider et signer" description="Le noyau KX108 est la seule autorité. Cette page le montre tel qu’il est.">
      <div className="comp-card"><strong>Exécution réelle : {(stack?.components.find((c) => c.name === "Noyau KX108")?.detail || "…")}</strong>
        <small>Lever le HOLD se fait par votre signature avec votre code. L’interface ne la remplace pas et n’y touche pas : je n’ai ni votre clé ni le droit de la manipuler.</small></div>
      <div className="row"><Link className="nav-link" to="/hub?t=decisions">Demander au noyau</Link><Link className="nav-link" to="/hub?t=preuves">Historique & preuves</Link><Link className="nav-link" to="/hub?t=securite">Sécurité</Link><Link className="nav-link" to="/hub?t=skills">Confier à une IA externe</Link></div>
      <small>Les actions que vous proposez sur un chantier passent par la porte du noyau et sont tracées avec une preuve (voir « Mes chantiers » → Proposer une action gouvernée).</small></Panel> : null}
  </div>;
}

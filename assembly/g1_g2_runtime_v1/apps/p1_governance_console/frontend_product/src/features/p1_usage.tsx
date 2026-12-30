import { useState } from "react";
import { type Any, post, usePoll } from "../shared/api";
import { Btn, Empty, Field, Head, State, useAction } from "../shared/ui";

export function P1UsagePage() {
  const sum = usePoll<Any>("/api/p1/usage/summary", 15000);
  const proj = usePoll<Any>("/api/p1/usage/projects", 15000);
  const res = usePoll<Any>("/api/p1/usage/resources", 30000);
  const act = useAction();

  const [pid, setPid] = useState("");
  const [pname, setPname] = useState("");
  const [titre, setTitre] = useState("");
  const [classe, setClasse] = useState("qualification_raccordement");
  const [desc, setDesc] = useState("");
  const [tradOut, setTradOut] = useState<Any>();
  const [optOut, setOptOut] = useState<Any>();
  const [handoffOut, setHandoffOut] = useState<Any>();
  const [consulted, setConsulted] = useState<string>("");

  const actif = sum.data?.chantier_actif || "p1";
  const list: Any[] = [...(proj.data?.projects_cartographie || []).slice(0, 10), ...(proj.data?.chantiers_declares || [])];

  return (
    <>
      <Head
        title="Exploitation quotidienne P1"
        sub={`KX108_ONLY = TRUE · FRONTEND_AUTHORITY = NONE · PILOT_SCOPE = READ_AND_PROPOSE · Chantier actif : ${actif}`}
        actions={<Btn onClick={() => { sum.refresh(); proj.refresh(); }}>Actualiser</Btn>}
      />
      {act.feedback}
      <div className="ob-cols">
        <section className="ob-block">
          <h2>Chantiers (Cartographie &amp; Déclarés)</h2>
          <State s={proj} what="Chantiers" />
          {consulted && <p className="ob-dim">Consultation latérale : <strong>{consulted}</strong> (chantier actif inchangé : {actif}).</p>}
          {list.length ? (
            <ul className="ob-list tight">
              {list.map((c) => (
                <li key={c.id} className="ob-row">
                  <div>
                    <strong>{c.name || c.id}</strong>
                    <small>{c.source || "cartographie.json"}</small>
                  </div>
                  <Btn kind="quiet" onClick={() => setConsulted(c.name || c.id)}>Consulter</Btn>
                </li>
              ))}
            </ul>
          ) : (
            <Empty>Aucun chantier chargé.</Empty>
          )}
          <h3>Déclarer un chantier (sans modifier son dépôt)</h3>
          <form className="ob-form" onSubmit={(e) => {
            e.preventDefault();
            void act.run("declarer", async () => {
              await post("/api/p1/usage/projects", { id: pid, name: pname });
              setPid(""); setPname(""); proj.refresh(); sum.refresh();
            });
          }}>
            <Field label="Identifiant"><input required value={pid} onChange={(e) => setPid(e.target.value)} placeholder="ex: chantier_demo" /></Field>
            <Field label="Nom"><input required value={pname} onChange={(e) => setPname(e.target.value)} placeholder="Nom du chantier" /></Field>
            <Btn kind="primary">Déclarer</Btn>
          </form>
        </section>

        <section className="ob-block">
          <h2>Traducteur universel natif (UDIP / Composition)</h2>
          <form className="ob-form" onSubmit={(e) => {
            e.preventDefault();
            void act.run("traduire", async () => {
              setTradOut(await post("/api/p1/usage/translate", { titre, classe, description: desc, chantier: actif }));
            });
          }}>
            <Field label="Titre du besoin"><input required value={titre} onChange={(e) => setTitre(e.target.value)} /></Field>
            <Field label="Classe"><input required value={classe} onChange={(e) => setClasse(e.target.value)} /></Field>
            <Field label="Description"><textarea rows={2} required value={desc} onChange={(e) => setDesc(e.target.value)} /></Field>
            <Btn kind="primary">Traduire (READ_AND_PROPOSE)</Btn>
          </form>
          {tradOut && <pre className="ob-pre">{JSON.stringify(tradOut, null, 2)}</pre>}

          <h2>Optimisation &amp; Transmission</h2>
          <div className="ob-actions">
            <Btn onClick={() => void act.run("opt", async () => setOptOut(await post("/api/p1/usage/optimize", { observations: [] })))}>Analyser structure</Btn>
            <Btn onClick={() => void act.run("handoff", async () => setHandoffOut(await post("/api/p1/usage/handoff", { mission_id: "mission:rust", instruction_originale: "Cockpit Rust", plan_directeur: "P1-USAGE-02", prochaine_action: "Revue Fondateur" })))}>Préparer transmission</Btn>
          </div>
          {res.data && <p className="ob-dim">Ressources : {res.data.mode} (autorité : {res.data.resource_allocation_authority})</p>}
          {optOut && <pre className="ob-pre">{JSON.stringify(optOut, null, 2)}</pre>}
          {handoffOut && <pre className="ob-pre">{JSON.stringify(handoffOut, null, 2)}</pre>}
        </section>
      </div>
    </>
  );
}

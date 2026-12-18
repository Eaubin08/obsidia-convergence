import { useState } from "react";
import { Plus } from "lucide-react";
import { Link } from "react-router-dom";
import { SectionTabs } from "../components/SectionTabs";
import { useLoad } from "../lib/useLoad";
import { post } from "../lib/api";
import type { NovaOrganization } from "../lib/api";
import { friendlyError } from "../lib/friendlyErrors";
import { Badge, Button, EmptyState, InlineNotice, Loading, PageHeader, Panel, SelectField, TextAreaField, TextField } from "../components/ui";
import { CompositionPanel } from "../components/CompositionPanel";
import { OrganizationDiagnostic } from "../components/OrganizationDiagnostic";
import { AssignmentsDiagnostic } from "../components/AssignmentsDiagnostic";
import { useEnvironment } from "../App";

type Org = NovaOrganization & { active_organization_id: string; organizations: Array<{ organization_id: string; name: string; is_synthetic_demo: boolean }> };
type Person = NovaOrganization["collaborators"][number];

export function OrganizationPage() {
  const { environment } = useEnvironment();
  const q = useLoad<Org>("/api/v13/nova");
  const [orgName, setOrgName] = useState("");
  const [newOrg, setNewOrg] = useState<string | null>(null);
  const [service, setService] = useState("");
  const [personName, setPersonName] = useState("");
  const [personRole, setPersonRole] = useState("");
  const [personService, setPersonService] = useState("");
  const [rule, setRule] = useState("");
  const [notice, setNotice] = useState("");
  const [error, setError] = useState("");

  async function act(fn: () => Promise<unknown>, message: string) {
    setNotice(""); setError("");
    try { await fn(); setNotice(message); q.refresh(); return true; }
    catch (reason) { setError(friendlyError(reason, "L’enregistrement a échoué.")); return false; }
  }

  if (!q.data) return q.loading ? <Loading label="Chargement de votre organisation…" /> : <InlineNotice tone="error">{q.error || "Organisation indisponible."}</InlineNotice>;
  const org = q.data;

  return <>
    <SectionTabs group="organisation" />
    <PageHeader eyebrow={environment === "FOUNDER" ? "ESPACE FONDATEUR" : "ESPACE CLIENT"} title="Mon organisation" help={{"purpose": "C’est la fiche de votre entreprise : son nom, ses services et les personnes qui y travaillent. Les autres pages (processus, missions, approbations) s’appuient dessus.", "steps": ["Vérifiez le nom de l’organisation.", "Ajoutez vos services (ex. Direction, Technique).", "Ajoutez les personnes avec leur rôle. En tant que Fondateur, vous devez y figurer."], "note": "Ce sont des déclarations : elles ne donnent aucun droit d’agir."}} description="Décrivez votre entreprise : son nom, ses services et les personnes qui y travaillent. Vos processus et assistants s’appuient dessus." action={<Badge tone={org.is_synthetic_demo ? "blue" : "green"}>{org.is_synthetic_demo ? "Exemple (NOVA Commerce)" : "Mon organisation"}</Badge>} />
    {notice && <InlineNotice tone="success">{notice}</InlineNotice>}{error && <InlineNotice tone="error">{error}</InlineNotice>}

    <Panel title="Entreprise" description={org.is_synthetic_demo ? "Vous consultez un exemple. Créez votre propre organisation pour saisir vos données." : "Le nom de votre organisation."}>
      <div className="process-bar">
        <SelectField label="Organisation affichée" value={org.active_organization_id} onChange={(e) => void act(() => post(`/api/v13/nova/organizations/${encodeURIComponent(e.target.value)}/select`, {}), "Organisation changée.")}>
          {org.organizations.map((o) => <option key={o.organization_id} value={o.organization_id}>{o.name}{o.is_synthetic_demo ? " (exemple)" : ""}</option>)}
        </SelectField>
        <TextField label="Nom" value={orgName} onChange={(e) => setOrgName(e.target.value)} placeholder={org.company.name} />
        <div className="inline-action"><Button variant="secondary" disabled={!orgName.trim()} onClick={() => void act(async () => { await post("/api/v13/nova", { name: orgName.trim() }); setOrgName(""); }, "Nom enregistré.")}>Renommer</Button></div>
      </div>
      {newOrg === null
        ? <div className="form-actions"><Button variant="ghost" onClick={() => setNewOrg("")}><Plus size={14} />Nouvelle organisation vierge</Button></div>
        : <div className="process-bar"><TextField label="Nom de la nouvelle organisation" value={newOrg} onChange={(e) => setNewOrg(e.target.value)} placeholder="Ex. Ma boutique" />
            <div className="inline-action"><Button disabled={!newOrg.trim()} onClick={() => void act(async () => { await post("/api/v13/nova/organizations", { name: newOrg.trim() }); setNewOrg(null); }, "Organisation créée et sélectionnée.")}>Créer</Button><Button variant="ghost" onClick={() => setNewOrg(null)}>Annuler</Button></div></div>}
    </Panel>

    <Panel title="Services" description="Les équipes ou départements de l’entreprise (ex. Support, Ventes).">
      <div className="chip-row">{org.services.map((s) => <span className="chip" key={s.id}>{s.name}</span>)}{org.services.length === 0 && <span className="muted small">Aucun service pour l’instant.</span>}</div>
      <div className="process-bar"><TextField label="Ajouter un service" value={service} onChange={(e) => setService(e.target.value)} placeholder="Ex. Support client" />
        <div className="inline-action"><Button disabled={!service.trim()} onClick={() => void act(async () => { await post("/api/v13/nova", { add_service: service.trim() }); setService(""); }, "Service ajouté.")}>Ajouter</Button></div></div>
    </Panel>

    <Panel title="Personnes" description="Les collaborateurs et leur rôle.">
      {org.collaborators.length === 0 && <EmptyState title="Personne pour l’instant" description="Ajoutez une première personne ci-dessous." />}
      <div className="stack">{org.collaborators.map((c) => <PersonCard key={c.id} person={c} services={org.services.map((s) => s.name)} onSave={(body) => act(async () => { await post(`/api/v13/nova/collaborators/${encodeURIComponent(c.id)}`, body); }, `${c.name} mis à jour.`)} />)}</div>
      <div className="divider" />
      <div className="field-label">Ajouter une personne</div>
      {org.services.length === 0 && <p className="tool-hint">Ajoutez d’abord un service, pour pouvoir y rattacher la personne.</p>}
      <div className="form-grid">
        <TextField label="Nom" value={personName} onChange={(e) => setPersonName(e.target.value)} placeholder="Ex. Camille Martin" />
        <TextField label="Rôle" value={personRole} onChange={(e) => setPersonRole(e.target.value)} placeholder="Ex. Responsable du support" />
        <SelectField label="Service" value={personService} onChange={(e) => setPersonService(e.target.value)}><option value="">Choisir un service…</option>{org.services.map((s) => <option key={s.id} value={s.name}>{s.name}</option>)}</SelectField>
      </div>
      <div className="form-actions"><Button disabled={!personName.trim() || !personRole.trim() || !personService} onClick={() => void act(async () => { await post("/api/v13/nova/collaborators", { name: personName.trim(), role: personRole.trim(), service: personService }); setPersonName(""); setPersonRole(""); }, "Personne ajoutée.")}>Ajouter</Button></div>
    </Panel>

    <Panel title="Règles de l’entreprise" description="Une règle importante à respecter (ex. « Un remboursement au-delà de 500 € demande une validation »).">
      <TextAreaField label="Nouvelle règle" value={rule} onChange={(e) => setRule(e.target.value)} />
      <div className="form-actions"><Button disabled={!rule.trim()} onClick={() => void act(async () => { await post("/api/v13/nova", { add_business_rule: rule.trim() }); setRule(""); }, "Règle ajoutée.")}>Ajouter la règle</Button></div>
    </Panel>

    <AssignmentsDiagnostic refreshKey={`${org.active_organization_id}-${org.collaborators.map((c) => c.id + c.role + c.service).join("|")}`} />
    <OrganizationDiagnostic refreshKey={`${org.active_organization_id}-${org.collaborators.length}-${org.services.length}-${org.workflows.length}`} />

    <p className="muted small">Missions, délégations et changements de l’organisation : <Link to="/pilotage">ouvrir le pilotage de l’organisation</Link>.</p>

    <details className="advanced-block"><summary>Options avancées : relations entre les éléments</summary>
      <p className="muted small">Relier des personnes, des rôles et des processus entre eux. Ces liens restent des déclarations : ils ne donnent aucun droit d’agir.</p>
      <CompositionPanel title="Relations de l’organisation" />
    </details>
  </>;
}

function PersonCard({ person, services, onSave }: { person: Person; services: string[]; onSave: (v: Record<string, string>) => Promise<boolean> }) {
  const [open, setOpen] = useState(false);
  const [role, setRole] = useState(person.role);
  const [service, setService] = useState(person.service);
  const [hats, setHats] = useState((person.hats || []).join(", "));
  const [responsibility, setResponsibility] = useState(person.transversal_responsibility || "");
  const [mandate, setMandate] = useState(person.mandate_candidate || "");
  const options = services.includes(service) || !service ? services : [service, ...services];
  return <div className="person-card">
    <div className="space-between"><div><strong>{person.name}</strong><div className="muted small">{person.role} · {person.service}</div></div><Button variant="ghost" onClick={() => setOpen(!open)}>{open ? "Fermer" : "Modifier"}</Button></div>
    {open && <div className="stack">
      <div className="form-grid">
        <TextField label="Rôle" value={role} onChange={(e) => setRole(e.target.value)} />
        <SelectField label="Service" value={service} onChange={(e) => setService(e.target.value)}>{options.map((s) => <option key={s} value={s}>{s}</option>)}</SelectField>
      </div>
      <details className="step-options"><summary>Plus d’informations</summary>
        <div className="form-grid">
          <TextField label="Autres rôles (séparés par des virgules)" value={hats} onChange={(e) => setHats(e.target.value)} />
          <TextField label="Responsabilité sur plusieurs services" value={responsibility} onChange={(e) => setResponsibility(e.target.value)} />
          <TextField label="Ce que cette personne peut décider" value={mandate} onChange={(e) => setMandate(e.target.value)} />
        </div>
      </details>
      <div className="form-actions"><Button variant="secondary" onClick={() => void onSave({ role, service, hats: hats.split(",").map((x) => x.trim()).filter(Boolean).join(", "), transversal_responsibility: responsibility, mandate_candidate: mandate }).then((ok) => ok && setOpen(false))}>Enregistrer</Button></div>
    </div>}
  </div>;
}

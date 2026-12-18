import { useState } from "react";
import { SectionTabs } from "../components/SectionTabs";
import { useLoad } from "../lib/useLoad";
import { post } from "../lib/api";
import type { NovaOrganization } from "../lib/api";
import { friendlyError } from "../lib/friendlyErrors";
import { Advanced, Badge, Button, FormError, InlineNotice, Loading, PageHeader, Panel, TextAreaField, TextField } from "../components/ui";

type Approval = { id: string; subject: string; details: string; subject_sha256: string; status: string; created_at: string; expires_at: string; decided_at?: string; decided_by?: string };

const STATUS: Record<string, { label: string; tone: "amber" | "green" | "red" | "neutral" }> = {
  PENDING: { label: "En attente de votre confirmation au terminal", tone: "amber" },
  CONFIRMED: { label: "Approuvée", tone: "green" },
  REFUSED: { label: "Refusée", tone: "red" },
  EXPIRED: { label: "Expirée (24 h dépassées)", tone: "neutral" },
};
const when = (iso?: string) => { if (!iso) return ""; const d = new Date(iso); return Number.isNaN(d.getTime()) ? iso : d.toLocaleString("fr-FR", { dateStyle: "short", timeStyle: "short" }); };

export function ApprovalsPage() {
  const org = useLoad<NovaOrganization>("/api/v13/nova");
  const list = useLoad<{ approvals: Approval[] }>("/api/v16/approvals?environment=FOUNDER");
  const [name, setName] = useState("");
  const [subject, setSubject] = useState("");
  const [details, setDetails] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [showForm, setShowForm] = useState<boolean | null>(null);

  if ((org.loading && !org.data) || (list.loading && !list.data)) return <Loading />;
  const founder = (org.data?.collaborators || []).find((c) => /fondateur/i.test(c.role || ""));
  const approvals = list.data?.approvals || [];
  const pendingList = approvals.filter((a) => a.status === "PENDING");
  const doneList = approvals.filter((a) => a.status !== "PENDING");
  const formOpen = showForm ?? pendingList.length === 0;

  async function act(work: () => Promise<unknown>, done: string) {
    setBusy(true); setError(""); setNotice("");
    try { await work(); setNotice(done); await Promise.all([org.refresh(), list.refresh()]); }
    catch (reason) { setError(friendlyError(reason, "L’action a échoué.")); }
    finally { setBusy(false); }
  }
  const declareFounder = () => act(async () => {
    await post("/api/v13/nova", { add_service: "Direction" });
    await post("/api/v13/nova/collaborators", { name: name.trim(), role: "Fondateur", service: "Direction" });
    setName("");
  }, "Vous êtes déclaré comme Fondateur de l’organisation.");
  const createRequest = () => act(async () => {
    await post("/api/v16/approvals", { environment: "FOUNDER", subject: subject.trim(), details: details.trim() });
    setSubject(""); setDetails("");
  }, "Demande créée. Confirmez-la maintenant dans le terminal (voir plus bas).");

  return <>
    <SectionTabs group="ia" />
    <PageHeader eyebrow="ESPACE FONDATEUR" title="Mes approbations" description="Quand quelque chose demande votre accord, vous le donnez ici et dans votre terminal, jamais d’un simple clic." help={{
      purpose: "Cette page garde la trace de ce que vous, Fondateur, approuvez ou refusez. L’approbation se confirme dans un terminal, en retapant un code : un clic accidentel ne peut donc rien valider.",
      steps: ["Vérifiez que vous êtes bien déclaré comme Fondateur (carte « Qui approuve »).", "Créez une demande : ce que vous allez approuver, en une phrase.", "Ouvrez le terminal (double-clic sur OBSIDIA_TERMINAL.cmd) puis tapez la commande affichée sous la demande.", "Le terminal affiche la demande et vous demande de retaper un code. La page se met à jour."],
      note: "Honnêteté : c’est une confirmation humaine, pas encore une signature avec vos clés personnelles. Elle n’autorise aucune action : seul le noyau KX108 décide.",
    }} />
    {notice && <InlineNotice tone="success">{notice}</InlineNotice>}<FormError>{error}</FormError>

    {pendingList.length > 0 && <Panel title="À confirmer maintenant" description="Ces demandes attendent votre confirmation dans le terminal.">
      {pendingList.map((a) => <div className="approval-item" key={a.id} data-approval-id={a.id}>
        <div className="space-between"><strong>{a.subject}</strong><Badge tone="amber">{STATUS.PENDING.label}</Badge></div>
        {a.details && <p className="muted">{a.details}</p>}
        <small className="muted">{a.id} · créée le {when(a.created_at)}</small>
        <p className="muted small">Dans le terminal, tapez :</p><code className="terminal-cmd">obsidia approuver {a.id}</code><p className="muted small">Pour refuser : <code>obsidia refuser {a.id}</code></p>
      </div>)}
    </Panel>}
    <div className="board-actions"><Button onClick={() => setShowForm(!formOpen)}>{formOpen ? "Fermer" : "Nouvelle demande"}</Button></div>
    {formOpen && <Panel title="Nouvelle demande d’approbation" description="Écrivez ce que vous vous apprêtez à approuver. L’empreinte de ce texte est enregistrée pour qu’il ne puisse pas changer ensuite.">
      <div className="form-grid">
        <TextField label="Objet (une phrase)" value={subject} onChange={(e) => setSubject(e.target.value)} placeholder="Ex. Autoriser la relance du processus « Lire mes dépôts GitHub »" />
        <TextAreaField label="Détails (facultatif)" rows={3} value={details} onChange={(e) => setDetails(e.target.value)} />
      </div>
      <div className="form-actions"><Button busy={busy} disabled={!subject.trim()} onClick={() => void createRequest()}>Créer la demande</Button></div>
    </Panel>}
    <Panel title="Qui approuve" description="La personne déclarée Fondateur dans l’organisation « Obsidia » de cet espace.">
      {founder
        ? <div className="connection-row"><div><strong>{founder.name}</strong><small>{founder.role} · {founder.service}</small></div><Badge tone="green">Déclaré</Badge></div>
        : <>
          <p className="muted">Personne n’est encore déclaré Fondateur. Indiquez votre nom : cela crée le service « Direction » et vous y ajoute avec le rôle Fondateur.</p>
          <div className="process-bar"><TextField label="Votre nom" value={name} onChange={(e) => setName(e.target.value)} placeholder="Prénom Nom" /><div className="inline-action"><Button busy={busy} disabled={!name.trim()} onClick={() => void declareFounder()}>Me déclarer Fondateur</Button></div></div>
        </>}
      <Advanced title="Clés personnelles : où en est-on ?">
        <ul className="result-list">
          <li><strong>Aujourd’hui :</strong> confirmation au terminal (code à retaper). Aucun mot de passe ni clé n’est demandé ni stocké.</li>
          <li><strong>Prévu, pas encore branché :</strong> une vraie signature avec votre certificat de Fondateur (déjà décrit dans le dépôt). Elle se fera dans votre terminal, avec votre code, sans que l’interface ne voie jamais la clé.</li>
        </ul>
      </Advanced>
    </Panel>

    <Advanced title={`Historique des demandes (${doneList.length})`}>
      {doneList.length === 0 ? <p className="muted">Aucune demande terminée.</p> : doneList.map((a) => <div className="approval-item" key={a.id} data-approval-id={a.id}>
        <div className="space-between"><strong>{a.subject}</strong><Badge tone={(STATUS[a.status] || STATUS.EXPIRED).tone}>{(STATUS[a.status] || { label: a.status }).label}</Badge></div>
        <small className="muted">{a.id} · créée le {when(a.created_at)}{a.decided_at ? ` · décidée le ${when(a.decided_at)} par ${a.decided_by}` : ""}</small>
      </div>)}
    </Advanced>
  </>;
}

import { useState } from "react";
import { Download, Upload } from "lucide-react";
import { get, post } from "../lib/api";
import { friendlyError } from "../lib/friendlyErrors";
import { Button, FormError, InlineNotice, Panel } from "./ui";

type Backup = { schema: string; created_at: string; counts: { entries: number; organizations: number; workflows: number; collaborators: number } };
const REASONS: Record<string, string> = {
  BACKUP_FORMAT_INVALID: "Ce fichier n’est pas une sauvegarde Obsidia.",
  BACKUP_INTEGRITY_MISMATCH: "Ce fichier a été modifié : son empreinte ne correspond plus. Il n’a pas été restauré.",
  BACKUP_KEY_NOT_ALLOWED: "Ce fichier contient un élément que la restauration n’accepte pas (connexion, secret…). Il n’a pas été restauré.",
  BACKUP_TOO_LARGE: "Ce fichier est trop volumineux.", CONFIRMATION_REQUIRED: "Cochez d’abord la case de confirmation.",
};

// Sauvegarde et restauration des données du produit. Aucun secret ni état de connexion n'est inclus.
export function BackupPanel() {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [pending, setPending] = useState<{ name: string; backup: Backup } | null>(null);
  const [confirm, setConfirm] = useState(false);

  async function download() {
    setBusy(true); setError(""); setNotice("");
    try {
      const backup = await get<Backup>("/api/v16/backup/export");
      const blob = new Blob([JSON.stringify(backup, null, 2)], { type: "application/json" });
      const url = URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = url; link.download = `obsidia-sauvegarde-${backup.created_at.slice(0, 10)}.json`;
      document.body.appendChild(link); link.click(); link.remove(); URL.revokeObjectURL(url);
      setNotice(`Sauvegarde téléchargée : ${backup.counts.organizations} organisation(s), ${backup.counts.collaborators} personne(s), ${backup.counts.workflows} processus.`);
    } catch (r) { setError(friendlyError(r, "La sauvegarde a échoué.")); } finally { setBusy(false); }
  }
  async function choose(file?: File) {
    if (!file) return;
    setError(""); setNotice(""); setPending(null); setConfirm(false);
    try {
      if (file.size > 16 * 1024 * 1024) throw new Error("Ce fichier est trop volumineux.");
      const backup = JSON.parse(await file.text()) as Backup;
      if (backup.schema !== "OBSIDIA_P1_PRODUCT_BACKUP_V16") throw new Error("Ce fichier n’est pas une sauvegarde Obsidia.");
      setPending({ name: file.name, backup });
    } catch (r) { setError(friendlyError(r, "Fichier illisible.")); }
  }
  async function restore() {
    if (!pending) return;
    setBusy(true); setError(""); setNotice("");
    try {
      const result = await post<{ restored: number }>("/api/v16/backup/restore", { backup: pending.backup, confirm: true });
      setNotice(`Restauration terminée : ${result.restored} élément(s). Rechargez la page pour voir les données.`); setPending(null); setConfirm(false);
    } catch (r) {
      const text = friendlyError(r, "La restauration a échoué.");
      setError(Object.entries(REASONS).find(([code]) => text.includes(code))?.[1] || text);
    } finally { setBusy(false); }
  }

  return <Panel title="Sauvegarde de vos données" description="Un fichier avec vos organisations, personnes, processus, missions, délégations et historiques de lancement. Les secrets, les clés et les connexions (GitHub, Gmail) n’y sont jamais inclus.">
    <FormError>{error}</FormError>
    {notice && <InlineNotice tone="success">{notice}</InlineNotice>}
    <div className="form-actions">
      <Button busy={busy} onClick={() => void download()}><Download size={14} />Télécharger une sauvegarde</Button>
      <label className="button button-secondary file-pick"><Upload size={14} />Restaurer depuis un fichier<input type="file" accept=".json,application/json" hidden aria-label="Choisir une sauvegarde à restaurer" onChange={(e) => { void choose(e.target.files?.[0]); e.target.value = ""; }} /></label>
    </div>
    {pending && <div className="decision-card">
      <strong>Restaurer « {pending.name} » ?</strong>
      <p className="muted small">Sauvegarde du {pending.backup.created_at.slice(0, 10)} : {pending.backup.counts.organizations} organisation(s), {pending.backup.counts.collaborators} personne(s), {pending.backup.counts.workflows} processus. Les éléments présents dans la sauvegarde remplacent les éléments actuels de même identité ; ce qui a été créé depuis reste en place.</p>
      <label className="row"><input type="checkbox" checked={confirm} onChange={(e) => setConfirm(e.target.checked)} /> Je comprends que cela remplace mes données actuelles correspondantes</label>
      <div className="form-actions"><Button variant="danger" busy={busy} disabled={!confirm} onClick={() => void restore()}>Restaurer</Button><Button variant="ghost" onClick={() => setPending(null)}>Annuler</Button></div>
    </div>}
    <p className="muted small">Après une restauration sur un autre ordinateur, reconnectez GitHub et Gmail : leurs accès restent chiffrés sur la machine d’origine.</p>
  </Panel>;
}

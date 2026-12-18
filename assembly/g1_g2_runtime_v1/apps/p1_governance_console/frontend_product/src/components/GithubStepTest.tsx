import { useState } from "react";
import { Play } from "lucide-react";
import { Button, FormError, InlineNotice, TextField } from "./ui";
import { get, type Environment } from "../lib/api";
import { friendlyError } from "../lib/friendlyErrors";

type RepoList = { repositories: Array<{ full_name: string; private: boolean; description: string }>; has_more: boolean };
type Contents = { repository: string; file: { path: string; entries?: Array<{ name: string; type: string; size: number }>; content?: string } };

// Essai en lecture seule d'une étape GitHub : appelle réellement GitHub et montre le résultat en clair.
export function GithubStepTest({ capabilityId, environment }: { capabilityId: string; environment: Environment }) {
  const isList = capabilityId.endsWith("/LIST_REPOSITORIES");
  const [repo, setRepo] = useState("");
  const [path, setPath] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [list, setList] = useState<RepoList | null>(null);
  const [contents, setContents] = useState<Contents | null>(null);

  async function run() {
    setBusy(true); setError(""); setList(null); setContents(null);
    try {
      if (isList) setList(await get<RepoList>(`/api/v16/github/repositories?environment=${environment}&page=1`));
      else {
        const [owner, name] = repo.trim().split("/");
        if (!owner || !name) throw new Error("Indiquez le dépôt sous la forme propriétaire/nom, par exemple Eaubin08/obsidia-convergence.");
        const params = new URLSearchParams({ environment, path: path.trim() });
        setContents(await get<Contents>(`/api/v16/github/repositories/${encodeURIComponent(owner)}/${encodeURIComponent(name)}/contents?${params}`));
      }
    } catch (reason) { setError(friendlyError(reason, "GitHub n’a pas répondu. Vérifiez que GitHub est connecté.")); }
    finally { setBusy(false); }
  }

  return <div className="step-test">
    <div className="field-label">Essayer cette étape (lecture seule, rien n’est modifié)</div>
    {!isList && <div className="form-grid"><TextField label="Dépôt" value={repo} onChange={e => setRepo(e.target.value)} placeholder="Eaubin08/obsidia-convergence" /><TextField label="Fichier ou dossier (facultatif)" value={path} onChange={e => setPath(e.target.value)} placeholder="README.md" /></div>}
    <div className="form-actions"><Button variant="secondary" busy={busy} disabled={!isList && !repo.includes("/")} onClick={() => void run()}><Play size={14} />Essayer maintenant</Button></div>
    <FormError>{error}</FormError>
    {list && <InlineNotice tone="success"><div><strong>GitHub a répondu : {list.repositories.length} dépôt(s){list.has_more ? " (et d’autres)" : ""}</strong><ul className="result-list">{list.repositories.slice(0, 8).map(r => <li key={r.full_name}>{r.full_name} <small>{r.private ? "privé" : "public"}</small></li>)}</ul></div></InlineNotice>}
    {contents && <InlineNotice tone="success"><div><strong>GitHub a répondu : {contents.repository} · {contents.file.path || "racine"}</strong>
      {contents.file.entries && <ul className="result-list">{contents.file.entries.slice(0, 12).map(e => <li key={e.name}>{e.type === "dir" ? "📁" : "📄"} {e.name}</li>)}</ul>}
      {contents.file.content !== undefined && <pre className="result-text">{contents.file.content.slice(0, 1500)}{contents.file.content.length > 1500 ? "\n…" : ""}</pre>}</div></InlineNotice>}
  </div>;
}

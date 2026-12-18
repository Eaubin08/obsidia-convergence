import { useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { ExternalLink, GitBranch, KeyRound, RefreshCw, Unplug } from "lucide-react";
import { Badge, Button, FormError, InlineNotice, Loading, Panel, SelectField, TextAreaField, TextField } from "../components/ui";
import { get, post, remove, type Environment } from "../lib/api";
import { useLoad } from "../lib/useLoad";
import { friendlyError } from "../lib/friendlyErrors";

const GITHUB_TOKEN_URL = "https://github.com/settings/personal-access-tokens/new?name=Obsidia&description=Lecture+seule+pour+Obsidia&expires_in=90&contents=read&metadata=read";

type Repo = { id: number; full_name: string; name: string; owner: string; private: boolean; default_branch: string; html_url: string; description: string; permissions: Record<string, boolean>; updated_at: string };
type Connection = { environment: Environment; connected: boolean; connection: { status: string; login?: string; account_type?: string; repository_count_observed?: number; authentication_method?: string }; capabilities: string[] };
type RepoPage = { repositories: Repo[]; has_more: boolean; page: number };
type Project = { project_id: string; name: string; description?: string; objective?: string };
type FileView = { repository: string; file: { path: string; entries?: Array<{ name: string; path: string; type: string; size: number; sha: string }>; content?: string; html_url?: string; size?: number } };

export function GitHubConnectorPanel({ environment }: { environment: Environment }) {
  const connection = useLoad<Connection>(`/api/v16/github/connection?environment=${environment}`);
  const projects = useLoad<{ projects: Project[] }>(`/api/v16/projects?environment=${environment}`);
  const links = useLoad<{ links: Array<{ project_id: string; full_name: string; relation_state: string }> }>(`/api/v16/github/project-links?environment=${environment}`);
  const [token, setToken] = useState("");
  const [repositories, setRepositories] = useState<Repo[]>([]);
  const [reuseAsk, setReuseAsk] = useState(false);
  const [hasMore, setHasMore] = useState(false);
  const [page, setPage] = useState(1);
  const [selected, setSelected] = useState<Repo | null>(null);
  const [repoQuery, setRepoQuery] = useState("");
  const [showAllRepos, setShowAllRepos] = useState(false);
  const [projectId, setProjectId] = useState("");
  const [projectName, setProjectName] = useState("");
  const [projectObjective, setProjectObjective] = useState("");
  const [filePath, setFilePath] = useState("");
  const [fileView, setFileView] = useState<FileView | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const projectOptions = useMemo(() => projects.data?.projects || [], [projects.data]);

  async function connect() {
    setBusy(true); setError(""); setNotice("");
    try {
      const result = await post<{ account: { login: string }; repositories: Repo[]; has_more: boolean }>("/api/v16/github/connect", { environment, token });
      setToken(""); setRepositories(result.repositories); setHasMore(result.has_more); setPage(1);
      await connection.refresh(); setNotice(`Compte GitHub ${result.account.login} identifié par l’API officielle. ${result.repositories.length} dépôt(s) observé(s) avec ce jeton.`);
    } catch (reason) { setError(friendlyError(reason, "Connexion GitHub refusée")); }
    finally { setBusy(false); }
  }
  async function reloadRepos(nextPage = 1) {
    setBusy(true); setError("");
    try { const result = await get<RepoPage>(`/api/v16/github/repositories?environment=${environment}&page=${nextPage}`); setRepositories(current => nextPage === 1 ? result.repositories : [...current, ...result.repositories]); setHasMore(result.has_more); setPage(nextPage); }
    catch (reason) { setError(friendlyError(reason, "Lecture des dépôts impossible")); }
    finally { setBusy(false); }
  }
  async function browse() {
    if (!selected) return;
    setBusy(true); setError(""); setFileView(null);
    try { const params = new URLSearchParams({ environment, path: filePath.trim() }); const result = await get<FileView>(`/api/v16/github/repositories/${encodeURIComponent(selected.owner)}/${encodeURIComponent(selected.name)}/contents?${params}`); setFileView(result); }
    catch (reason) { setError(friendlyError(reason, "Lecture du dépôt impossible")); }
    finally { setBusy(false); }
  }
  async function createProject() {
    setBusy(true); setError(""); setNotice("");
    try {
      const result = await post<{ project: Project }>("/api/v16/projects", { environment, name: projectName, objective: projectObjective });
      setProjectName(""); setProjectId(result.project.project_id); await projects.refresh();
      setNotice(`Projet Client ${result.project.name} cree comme candidat, dans le seul environnement Client.`);
    } catch (reason) { setError(friendlyError(reason, "Creation du projet impossible")); }
    finally { setBusy(false); }
  }
  async function associate() {
    if (!selected || !projectId) return;
    setBusy(true); setError(""); setNotice("");
    try { await post("/api/v16/github/associate", { environment, project_id: projectId, owner: selected.owner, repo: selected.name }); await links.refresh(); setNotice(`${selected.full_name} est relié au projet comme relation candidate observée.`); }
    catch (reason) { setError(friendlyError(reason, "Association refusée")); }
    finally { setBusy(false); }
  }
  async function disconnect() {
    if (!window.confirm("Déconnecter GitHub ? Pour annuler complètement la clé, supprimez-la aussi dans les paramètres GitHub.")) return;
    setBusy(true); setError("");
    try { await remove(`/api/v16/github/connection?environment=${environment}`); setRepositories([]); setSelected(null); setFileView(null); await connection.refresh(); setNotice("Jeton retiré du coffre local. Révoquez-le également dans les paramètres GitHub si vous n’en avez plus besoin."); }
    catch (reason) { setError(friendlyError(reason, "Déconnexion locale impossible")); }
    finally { setBusy(false); }
  }

  const isConnected = connection.data?.connected === true;
  async function reuseOther() {
    setBusy(true); setError(""); setNotice("");
    try {
      const result = await post<{ repositories: Repo[]; has_more: boolean }>("/api/v16/github/reuse", { environment, from_environment: environment === "FOUNDER" ? "CLIENT" : "FOUNDER", confirm: true });
      setRepositories(result.repositories); setHasMore(result.has_more); setReuseAsk(false); await connection.refresh();
      setNotice(`Connexion réutilisée : ${result.repositories.length} dépôt(s) visibles.`);
    } catch (reason) { setError(friendlyError(reason, "La connexion n’a pas pu être réutilisée.")); }
    finally { setBusy(false); }
  }
  useEffect(() => { if (isConnected && repositories.length === 0) void reloadRepos(1); }, [isConnected]);
  if (connection.loading || projects.loading || links.loading) return <Loading label="Chargement de la connexion GitHub…" />;
  const connected = connection.data?.connected === true;
  return <div className="stack">
    {notice && <InlineNotice tone="success">{notice}</InlineNotice>}{connected && error && <FormError>{error}</FormError>}
    {!connected ? <div className="stack wizard">
      <ol className="wizard-steps">
        <li className="wizard-step">
          <span className="wizard-num">1</span>
          <div className="wizard-body">
            <strong>Créez votre clé d’accès GitHub</strong>
            <p>Un bouton ouvre GitHub avec les droits déjà remplis (lecture seule). Choisissez les dépôts à partager, puis cliquez sur <em>Generate token</em> en bas de la page GitHub.</p>
            <a className="button button-secondary wizard-link" href={GITHUB_TOKEN_URL} target="_blank" rel="noreferrer"><ExternalLink size={14} />Ouvrir GitHub et créer la clé</a>
          </div>
        </li>
        <li className="wizard-step">
          <span className="wizard-num">2</span>
          <div className="wizard-body">
            <strong>Collez la clé ici</strong>
            <p>GitHub n’affiche la clé qu’une seule fois : copiez-la, puis collez-la ci-dessous. Elle est gardée chiffrée sur votre ordinateur et n’est jamais réaffichée.</p>
            <TextField label="Clé GitHub" type="password" autoComplete="new-password" value={token} onChange={event => setToken(event.target.value)} placeholder="github_pat_…" name="obsidia-github-key" />
            {error && <InlineNotice tone="error">{error}</InlineNotice>}
            <div className="form-actions"><Button busy={busy} disabled={token.trim().length < 20} onClick={() => void connect()}><KeyRound size={14} />Connecter GitHub</Button></div>
          </div>
        </li>
        <li className="wizard-step wizard-step-future">
          <span className="wizard-num">3</span>
          <div className="wizard-body"><strong>C’est prêt</strong><p>Vous verrez vos dépôts et pourrez les utiliser dans vos processus.</p></div>
        </li>
      </ol>
      <p className="muted small">Si votre organisation GitHub demande une approbation, l’accès restera refusé tant qu’un administrateur ne l’a pas donnée.</p>
    </div> : <>
      <Panel title="GitHub est connecté" description="Obsidia peut lire les dépôts que vous avez partagés. Rien ne peut être modifié.">
        <div className="connection-row"><div className="connection-primary"><strong><GitBranch size={16} /> {connection.data?.connection.login}</strong><small>lecture seule · {connection.data?.connection.repository_count_observed ?? 0} dépôt(s) partagé(s)</small></div><Badge tone="green">Connecté</Badge></div>
      </Panel>
      <Panel title="Que voulez-vous faire ?" description="Choisissez la suite.">
        <div className="next-steps">
          <Link className="button button-primary" to="/workflows?new=github">Créer un processus qui lit mes dépôts</Link>
          <Link className="button button-secondary" to="/agents">Donner GitHub à un assistant</Link>
        </div>
        <p className="muted small">Le premier bouton crée un processus prêt à lancer : il suffira de cliquer sur « Lancer le processus ».</p>
      </Panel>
      <Panel title="Vos dépôts" description="Les dépôts que GitHub vous a autorisés. Cliquez sur l’un d’eux pour parcourir ses fichiers." action={<Button variant="ghost" busy={busy} onClick={() => void reloadRepos(1)}><RefreshCw size={14} />Actualiser</Button>}>
        {busy && repositories.length === 0 && <Loading label="Lecture de vos dépôts sur GitHub…" />}
        {repositories.length > 0 && !hasMore && repositories.every(r => !r.private) && <InlineNotice tone="warning">Ce jeton ne voit que {repositories.length} dépôt(s), tous publics. Si vous avez des dépôts privés, le jeton n’y a pas accès. Sur GitHub : Settings, Developer settings, Fine-grained tokens, votre jeton, « Repository access » : choisissez « All repositories », puis revenez ici et cliquez sur « Actualiser » (pas besoin de recoller le jeton).
          <div className="reuse-box"><strong>Plus rapide :</strong> si l’autre espace ({environment === "FOUNDER" ? "Client" : "Fondateur"}) est déjà connecté avec un jeton qui voit tous vos dépôts, vous pouvez le réutiliser ici.
            {!reuseAsk ? <div><Button variant="secondary" onClick={() => setReuseAsk(true)}>Utiliser la connexion de l’espace {environment === "FOUNDER" ? "Client" : "Fondateur"}</Button></div>
              : <div><p className="small">Le jeton est recopié sur ce PC, dans le coffre chiffré, sans jamais s’afficher. Les deux espaces utiliseront alors le même jeton (même compte GitHub, lecture seule).</p>
                <Button disabled={busy} onClick={() => void reuseOther()}>Oui, réutiliser</Button> <Button variant="ghost" onClick={() => setReuseAsk(false)}>Annuler</Button></div>}</div>
        </InlineNotice>}
        {repositories.length > 0 && <p className="muted small">{repositories.length} dépôt(s) visibles dont {repositories.filter(r => r.private).length} privé(s){hasMore ? " (liste partielle : « Charger la suite »)" : ""}.</p>}
        <input className="repo-search" value={repoQuery} onChange={e => setRepoQuery(e.target.value)} placeholder="Rechercher un dépôt…" aria-label="Rechercher un dépôt" />
        {(() => {
          const visible = [...repositories].filter(r => !repoQuery.trim() || `${r.full_name} ${r.description}`.toLowerCase().includes(repoQuery.trim().toLowerCase())).sort((a, b) => (b.updated_at || "").localeCompare(a.updated_at || ""));
          const shown = showAllRepos || repoQuery.trim() ? visible : visible.slice(0, 6);
          return <div className="stack">
            {shown.map(repo => <button type="button" className={`github-repo-row ${selected?.id === repo.id ? "selected" : ""}`} key={repo.id} onClick={() => { setSelected(repo); setFileView(null); setFilePath(""); }}><span className="connection-primary"><strong>{repo.full_name}</strong><small>{repo.description || "Aucune description"}</small></span><Badge tone={repo.private ? "amber" : "neutral"}>{repo.private ? "Privé" : "Public"}</Badge></button>)}
            {visible.length > shown.length && <Button variant="ghost" onClick={() => setShowAllRepos(true)}>Afficher les {visible.length - shown.length} autres dépôts</Button>}
            {showAllRepos && hasMore && <Button variant="secondary" busy={busy} onClick={() => void reloadRepos(page + 1)}>Charger la page suivante</Button>}
            {!visible.length && repositories.length > 0 && <p className="muted small">Aucun dépôt ne correspond à « {repoQuery} ».</p>}
          </div>;
        })()}
      </Panel>
      {selected && <Panel title={`Parcourir ${selected.full_name}`} description="Lecture en direct sur GitHub. Rien n’est modifié.">
        <div className="form-grid"><TextField label="Fichier ou dossier (vide = racine)" value={filePath} onChange={event => setFilePath(event.target.value)} placeholder="README.md" /><div className="form-actions"><Button busy={busy} onClick={() => void browse()}>Lire depuis GitHub</Button></div></div>
        {fileView?.file.entries && <div className="stack">{fileView.file.entries.map(item => <button type="button" className="selection-item github-file-entry" key={item.path} onClick={() => setFilePath(item.path)}><span><strong>{item.name}</strong><small>{item.type === "dir" ? "dossier" : `fichier · ${item.size} octets`}</small></span></button>)}</div>}
        {fileView?.file.content !== undefined && <TextAreaField label={`Contenu de ${fileView.file.path}`} value={fileView.file.content} readOnly rows={12} />}
      </Panel>}
      {selected && <details className="advanced-block"><summary>Options avancées : relier ce dépôt à un projet</summary>
        <div className="stack">
          <div className="form-grid"><TextField label="Nom d’un nouveau projet" value={projectName} onChange={event => setProjectName(event.target.value)} /><TextField label="Objectif" value={projectObjective} onChange={event => setProjectObjective(event.target.value)} /></div>
          <div className="form-actions"><Button variant="secondary" busy={busy} disabled={!projectName.trim()} onClick={() => void createProject()}>Créer le projet</Button></div>
          <SelectField label="Associer à un projet existant" value={projectId} onChange={event => setProjectId(event.target.value)}><option value="">Choisir un projet…</option>{projectOptions.map(project => <option key={project.project_id} value={project.project_id}>{project.name}</option>)}</SelectField>
          <div className="form-actions"><Button variant="secondary" busy={busy} disabled={!projectId} onClick={() => void associate()}>Associer le dépôt</Button></div>
          {(links.data?.links || []).filter(link => link.full_name === selected.full_name).map(link => <InlineNotice key={link.project_id} tone="info">Associé au projet {projectOptions.find(project => project.project_id === link.project_id)?.name || link.project_id}</InlineNotice>)}
        </div>
      </details>}
      <details className="step-options replace-token"><summary>Remplacer le jeton (sans se déconnecter)</summary>
        <p className="muted small">Collez ici le nouveau jeton. Il est vérifié auprès de GitHub avant d’être enregistré : s’il est refusé, l’ancien jeton et le statut « connecté » ne changent pas.</p>
        <TextField label="Nouveau jeton GitHub" type="password" autoComplete="new-password" value={token} onChange={event => setToken(event.target.value)} placeholder="github_pat_…" name="obsidia-github-new-key" />
        <div className="form-actions"><Button variant="secondary" busy={busy} disabled={token.trim().length < 20} onClick={() => void connect()}>Vérifier et remplacer</Button></div>
      </details>
      <div className="disconnect-row"><button type="button" className="link-button" disabled={busy} onClick={() => void disconnect()}><Unplug size={13} /> Déconnecter GitHub</button></div>
    </>}
  </div>;
}

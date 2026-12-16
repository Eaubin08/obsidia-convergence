import { useMemo, useState } from "react";
import { ExternalLink, GitBranch, KeyRound, RefreshCw, Unplug } from "lucide-react";
import { Badge, Button, FormError, InlineNotice, Loading, Panel, SelectField, TextAreaField, TextField } from "../components/ui";
import { get, post, remove, type Environment } from "../lib/api";
import { useLoad } from "../lib/useLoad";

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
  const [hasMore, setHasMore] = useState(false);
  const [page, setPage] = useState(1);
  const [selected, setSelected] = useState<Repo | null>(null);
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
    } catch (reason) { setError(reason instanceof Error ? reason.message : "Connexion GitHub refusée"); }
    finally { setBusy(false); }
  }
  async function reloadRepos(nextPage = 1) {
    setBusy(true); setError("");
    try { const result = await get<RepoPage>(`/api/v16/github/repositories?environment=${environment}&page=${nextPage}`); setRepositories(current => nextPage === 1 ? result.repositories : [...current, ...result.repositories]); setHasMore(result.has_more); setPage(nextPage); }
    catch (reason) { setError(reason instanceof Error ? reason.message : "Lecture des dépôts impossible"); }
    finally { setBusy(false); }
  }
  async function browse() {
    if (!selected) return;
    setBusy(true); setError(""); setFileView(null);
    try { const params = new URLSearchParams({ environment, path: filePath.trim() }); const result = await get<FileView>(`/api/v16/github/repositories/${encodeURIComponent(selected.owner)}/${encodeURIComponent(selected.name)}/contents?${params}`); setFileView(result); }
    catch (reason) { setError(reason instanceof Error ? reason.message : "Lecture du dépôt impossible"); }
    finally { setBusy(false); }
  }
  async function createProject() {
    setBusy(true); setError(""); setNotice("");
    try {
      const result = await post<{ project: Project }>("/api/v16/projects", { environment, name: projectName, objective: projectObjective });
      setProjectName(""); setProjectId(result.project.project_id); await projects.refresh();
      setNotice(`Projet Client ${result.project.name} cree comme candidat, dans le seul environnement Client.`);
    } catch (reason) { setError(reason instanceof Error ? reason.message : "Creation du projet impossible"); }
    finally { setBusy(false); }
  }
  async function associate() {
    if (!selected || !projectId) return;
    setBusy(true); setError(""); setNotice("");
    try { await post("/api/v16/github/associate", { environment, project_id: projectId, owner: selected.owner, repo: selected.name }); await links.refresh(); setNotice(`${selected.full_name} est relié au projet comme relation candidate observée.`); }
    catch (reason) { setError(reason instanceof Error ? reason.message : "Association refusée"); }
    finally { setBusy(false); }
  }
  async function disconnect() {
    if (!window.confirm("Retirer le jeton du coffre local ? Pour révoquer le jeton, utilisez aussi les paramètres développeur de GitHub.")) return;
    setBusy(true); setError("");
    try { await remove(`/api/v16/github/connection?environment=${environment}`); setRepositories([]); setSelected(null); setFileView(null); await connection.refresh(); setNotice("Jeton retiré du coffre local. Révoquez-le également dans les paramètres GitHub si vous n’en avez plus besoin."); }
    catch (reason) { setError(reason instanceof Error ? reason.message : "Déconnexion locale impossible"); }
    finally { setBusy(false); }
  }

  if (connection.loading || projects.loading || links.loading) return <Loading label="Chargement de la connexion GitHub…" />;
  const connected = connection.data?.connected === true;
  return <div className="stack">
    {notice && <InlineNotice tone="success">{notice}</InlineNotice>}{error && <FormError>{error}</FormError>}
    {!connected ? <Panel title="Connecter GitHub" description="Un jeton finement limité permet à Obsidia de vérifier le compte et de lire uniquement les dépôts auxquels GitHub l’autorise. Aucun dépôt n’est modifié.">
      <ol className="gmail-setup-steps">
        <li>Dans GitHub, ouvrez <strong>Settings → Developer settings → Fine-grained personal access tokens</strong>.</li>
        <li>Limitez le jeton aux seuls dépôts nécessaires. Choisissez <strong>Metadata: read-only</strong> et, pour lire des fichiers, <strong>Contents: read-only</strong>.</li>
        <li>Collez le jeton ici. Il est vérifié auprès de GitHub puis chiffré dans le coffre Windows; sa valeur n’est jamais renvoyée à l’interface.</li>
      </ol>
      <a className="external-doc-link" href="https://github.com/settings/personal-access-tokens/new" target="_blank" rel="noreferrer"><ExternalLink size={14} />Créer un jeton GitHub limité</a>
      <a className="external-doc-link" href="https://docs.github.com/en/rest/authentication/permissions-required-for-fine-grained-personal-access-tokens" target="_blank" rel="noreferrer"><ExternalLink size={14} />Vérifier les permissions des opérations de lecture</a>
      <TextField label="Jeton finement limité" type="password" autoComplete="new-password" value={token} onChange={event => setToken(event.target.value)} placeholder="github_pat_…" help="Obsidia utilise ce jeton uniquement pour GET /user, GET /user/repos et la lecture du contenu autorisé." />
      <div className="form-actions"><Button busy={busy} disabled={token.trim().length < 20} onClick={() => void connect()}><KeyRound size={14} />Vérifier le compte et connecter</Button></div>
      <InlineNotice tone="info">Si l’organisation GitHub impose une approbation, GitHub peut refuser l’accès jusqu’à cette approbation. Aucun état connecté ne sera affiché avant les réponses réelles de GitHub.</InlineNotice>
    </Panel> : <>
      <Panel title="Compte GitHub connecté" description="Identité observée sur l’API GitHub. Les dépôts affichés sont ceux accessibles avec les permissions du jeton.">
        <div className="connection-row"><div className="connection-primary"><strong><GitBranch size={16} /> {connection.data?.connection.login}</strong><small>{connection.data?.connection.account_type} · accès en lecture · {connection.data?.connection.repository_count_observed ?? 0} dépôt(s) vus à la connexion</small></div><Badge tone="green">AUTHENTIFIÉ</Badge></div>
        <div className="form-actions"><Button variant="secondary" busy={busy} onClick={() => void reloadRepos(1)}><RefreshCw size={14} />Actualiser les dépôts</Button><Button variant="danger" busy={busy} onClick={() => void disconnect()}><Unplug size={14} />Retirer le jeton local</Button></div>
      </Panel>
      <Panel title="Dépôts accessibles" description="Sélectionnez un dépôt pour consulter ses fichiers autorisés ou le relier à un projet Obsidia.">
        {repositories.length === 0 && <Button busy={busy} onClick={() => void reloadRepos(1)}>Charger les dépôts GitHub</Button>}
        <div className="stack">{repositories.map(repo => <button type="button" className={`github-repo-row ${selected?.id === repo.id ? "selected" : ""}`} key={repo.id} onClick={() => { setSelected(repo); setFileView(null); setFilePath(""); }}><span className="connection-primary"><strong>{repo.full_name}</strong><small>{repo.description || "Aucune description"} · branche {repo.default_branch || "non définie"}</small></span><Badge tone={repo.private ? "amber" : "neutral"}>{repo.private ? "PRIVÉ" : "PUBLIC"}</Badge></button>)}{hasMore && <Button variant="secondary" busy={busy} onClick={() => void reloadRepos(page + 1)}>Charger la page suivante</Button>}</div>
      </Panel>
      {selected && <div className="grid grid-2">
        <Panel title={`Explorer ${selected.full_name}`} description="Lecture en direct sur GitHub. Les écritures sont absentes de ce connecteur.">
          <div className="form-grid"><TextField label="Chemin de fichier ou dossier" value={filePath} onChange={event => setFilePath(event.target.value)} placeholder="Laisser vide pour la racine" /><div className="form-actions"><Button busy={busy} onClick={() => void browse()}>Lire depuis GitHub</Button></div></div>
          {fileView?.file.entries && <div className="stack">{fileView.file.entries.map(item => <button type="button" className="selection-item github-file-entry" key={item.path} onClick={() => setFilePath(item.path)}><span><strong>{item.name}</strong><small>{item.type} · {item.size} octets</small></span></button>)}</div>}
          {fileView?.file.content !== undefined && <TextAreaField label={`Contenu de ${fileView.file.path}`} value={fileView.file.content} readOnly rows={12} />}
        </Panel>
        <Panel title="Creer un projet Client" description="Les projets Client sont stockes separement des projets Fondateur. Leur creation reste candidate et ne declenche aucun effet externe.">
          <div className="form-grid"><TextField label="Nom du projet Client" value={projectName} onChange={event => setProjectName(event.target.value)} /><TextField label="Objectif" value={projectObjective} onChange={event => setProjectObjective(event.target.value)} /></div>
          <div className="form-actions"><Button busy={busy} disabled={!projectName.trim()} onClick={() => void createProject()}>Creer le projet Client</Button></div>
        </Panel>
        <Panel title="Relier à un projet" description="Cette association enregistre une relation candidate après une vérification d’accès réelle du dépôt. Elle ne modifie aucun droit GitHub.">
          <SelectField label="Projet Obsidia" value={projectId} onChange={event => setProjectId(event.target.value)}><option value="">Sélectionner un projet…</option>{projectOptions.map(project => <option key={project.project_id} value={project.project_id}>{project.name}</option>)}</SelectField>
          <div className="form-actions"><Button busy={busy} disabled={!projectId} onClick={() => void associate()}>Associer le dépôt</Button></div>
          {(links.data?.links || []).filter(link => link.full_name === selected.full_name).map(link => <InlineNotice key={link.project_id} tone="info">Projet {projectOptions.find(project => project.project_id === link.project_id)?.name || link.project_id} · {link.relation_state}</InlineNotice>)}
        </Panel>
      </div>}
    </>}
  </div>;
}

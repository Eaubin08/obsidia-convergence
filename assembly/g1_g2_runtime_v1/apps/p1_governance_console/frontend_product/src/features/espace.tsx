import { useEffect, useState } from "react";
import { GitBranch } from "lucide-react";
import { type Any, baseName, q, usePoll } from "../shared/api";
import { prendre } from "../lib/contexte";
import { Btn, Field, Modal, Note } from "../shared/ui";
import type { Item } from "../shared/menu";
import { projectPath } from "../lib/projets";
import { useActions, useLive } from "../shell/live";
import { useToolItems } from "../shell/dock";
import { type Espace, type Magasin, type Projet } from "../shell/espaces";
import { useEspace, useMagasin, useOrdre } from "../shell/tabs";

export type Depart = { modifier?: string; nom?: string; projet?: string; dossier?: string; path?: string };
/** Nouvel espace, ou réglage d'un espace. Le chantier et le dossier sont facultatifs : rien n'oblige à en choisir un. */
export function EspaceDialog({ depart, onClose }: { depart: Depart; onClose: () => void }) {
  const m = useMagasin(); const e = depart.modifier ? m.get(depart.modifier) : undefined; const carte = usePoll<Any>("/api/ws/cartographie"); const orga = usePoll<Any>("/api/ws/organisation");
  const [nom, setNom] = useState(e?.nom || depart.nom || ""); const [pid, setPid] = useState(e?.projet?.id || depart.projet || ""); const [dossier, setDossier] = useState(e?.dossier ?? depart.dossier ?? ""); const [touche, setTouche] = useState(!!e || !!depart.dossier);
  const mine: Any[] = (orga.data?.chantiers || []).filter((c: Any) => !c.archived); const projets: Any[] = carte.data?.projects || [];
  const p: Projet | undefined = pid.startsWith("chantier:") ? mine.filter((c) => `chantier:${c.id}` === pid).map((c) => ({ id: pid, nom: c.name, to: `/chantier/${q(c.id)}` }))[0] : projets.filter((x) => x.id === pid).map((x) => ({ id: x.id, nom: x.name, to: projectPath(x.id) }))[0];
  const fiche = usePoll<Any>(pid && !pid.startsWith("chantier:") ? `/api/ws/cartographie/projet/${q(pid)}` : null); const f = fiche.data?.projects[0]; const lieux: string[] = pid.startsWith("chantier:") ? (mine.find((c) => `chantier:${c.id}` === pid)?.dirs || []).map((d: Any) => d.path || d).filter((d: unknown) => typeof d === "string") : [...(f?.places || []).filter((x: Any) => x.present), ...(f?.dirs || [])].map((x: Any) => x.path);
  // Un seul lieu possible : il est proposé. Plusieurs : le choix reste à la personne.
  const seul = lieux.length === 1 ? lieux[0] : ""; useEffect(() => { if (!touche) setDossier(seul); }, [seul, touche]);
  const deja = !e && p ? m.duProjet(p.id) : undefined;
  const valider = (x: React.FormEvent) => { x.preventDefault(); const n = nom.trim() || p?.nom || (dossier ? baseName(dossier) : "Espace libre"); onClose(); if (e) m.editer(e.id, (y) => ({ ...y, nom: n, projet: p || (pid ? y.projet : undefined), dossier: dossier.trim() })); else m.ouvrir({ nom: n, projet: p, dossier: dossier.trim(), path: depart.path || p?.to || (dossier.trim() ? `/fichiers?chemin=${q(dossier.trim())}` : "/accueil") }); };
  return <Modal title={e ? "Régler cet espace" : "Nouvel espace de travail"} onClose={onClose}><form className="ob-form" onSubmit={valider}>
    <Field label="Chantier (facultatif)"><select autoFocus value={pid} onChange={(x) => { setPid(x.target.value); if (!e) setTouche(false); }}><option value="">Aucun : espace indépendant</option>{mine.length > 0 && <optgroup label="Mes chantiers">{mine.map((c) => <option key={c.id} value={`chantier:${c.id}`}>{c.name}</option>)}</optgroup>}{(carte.data?.families || []).map((g: Any) => { const l = projets.filter((x) => x.family === g.id); return l.length > 0 && <optgroup key={g.id} label={g.name}>{l.map((x) => <option key={x.id} value={x.id}>{x.name}</option>)}</optgroup>; })}</select></Field>
    {carte.error && <Note tone="warn">La liste des projets n’est pas lisible : {carte.error} Un espace sans chantier reste possible.</Note>}
    {deja && <Note>Un espace existe déjà pour ce chantier : « {deja.nom} ». <button type="button" className="ob-link" onClick={() => { onClose(); m.activer(deja.id); }}>Y aller</button></Note>}
    <Field label="Dossier de travail (facultatif)"><input list="ob-lieux" value={dossier} placeholder={lieux.length > 1 ? `${lieux.length} copies de travail : choisissez, ou laissez vide` : "Aucun"} onChange={(x) => { setTouche(true); setDossier(x.target.value); }} /><datalist id="ob-lieux">{lieux.map((d) => <option key={d} value={d} />)}</datalist></Field>
    <Field label="Nom de l’espace"><input value={nom} maxLength={60} placeholder={p?.nom || (dossier ? baseName(dossier) : "Espace libre")} onChange={(x) => setNom(x.target.value)} /></Field>
    <p className="ob-dim">Le dossier sert aux nouveaux terminaux, à Git et à la documentation de cet espace. Rien n’est créé ni déplacé sur le disque.</p>
    <div className="ob-actions"><Btn onClick={onClose}>Annuler</Btn><button className="ob-btn primary">{e ? "Enregistrer" : "Ouvrir l’espace"}</button></div></form></Modal>;
}

/** Depuis la fiche d'un projet ou d'un chantier : ouvrir son espace, ou y retourner s'il existe. */
export function EspaceBtn({ id, nom, to, ouvrir, court }: { id: string; nom: string; to: string; ouvrir?: string; court?: boolean }) {
  const m = useMagasin(); const o = useOrdre(); const ici = useEspace(); const e = m.duProjet(id); if (ici.projet?.id === id) return court ? <span className="ob-dim">Espace actuel</span> : null;
  return e ? <Btn title={o.ouverts.includes(e.id) ? "Un espace est déjà ouvert pour ce projet" : "Cet espace est fermé : il se rouvre tel quel"} onClick={() => m.activer(e.id)}>{o.ouverts.includes(e.id) ? (court ? "Reprendre" : "Aller à son espace") : court ? "Rouvrir" : "Rouvrir son espace"}</Btn> : <Btn title="Un espace à part, avec ses onglets, ses terminaux et ses panneaux. Celui-ci ne change pas." onClick={() => m.ouvrir({ nom, projet: { id, nom, to }, dossier: ouvrir, path: to })}>{court ? "Ouvrir un espace" : "Ouvrir dans un espace"}</Btn>;
}

type Outil = { id: string; nom: string; path: (dossier: string, e: Espace) => string; lie?: "dossier" | "projet" | "espace" };
const TRAVAIL: Outil[] = [
  { id: "git", nom: "Git", lie: "dossier", path: (d) => `/git?dossier=${q(d)}` },
  { id: "documentation", nom: "Documentation", lie: "dossier", path: (d) => `/documentation?chemin=${q(d)}` }, { id: "ressources-dossier", nom: "Essais et preuves du dossier", lie: "dossier", path: (d) => `/documentation?chemin=${q(d)}&vue=preuves` }, { id: "fichiers", nom: "Fichiers", lie: "dossier", path: (d) => (d ? `/fichiers?chemin=${q(d)}` : "/fichiers") },
  { id: "assistants", nom: "Assistants pour ce travail", lie: "espace", path: () => "/assistants" }, { id: "sessions", nom: "Sessions de cet espace", lie: "espace", path: () => "/espace/sessions" },
  { id: "tests", nom: "Tests", path: () => "/tests" }, { id: "preuves", nom: "Preuves et reçus", path: () => "/p1/historique" }, { id: "gouvernance", nom: "Gouvernance", lie: "espace", path: () => "/p1" }, { id: "patrimoine", nom: "Patrimoine", lie: "espace", path: () => "/patrimoine/bibliotheque" }, { id: "ressources", nom: "Ressources", path: () => "/ressources" }, { id: "machine", nom: "État de l’ordinateur", path: () => "/systeme/performances" },
];
const NATIFS: Outil[] = [
  { id: "brody", nom: "Brody", lie: "espace", path: () => "/stack/brody" }, { id: "obsidure", nom: "Obsidure", lie: "espace", path: () => "/stack/obsidure" }, { id: "sigma", nom: "Sigma", lie: "espace", path: () => "/stack/sigma" }, { id: "memoire", nom: "Mémoire", lie: "espace", path: () => "/stack/memoire" }, { id: "translator", nom: "Traducteur universel", lie: "espace", path: () => "/stack/utiliser/translator" }, { id: "reverse", nom: "Reverse", lie: "espace", path: () => "/stack/utiliser/reverse" }, { id: "uwg", nom: "World Graph, chercher", lie: "espace", path: () => "/stack/utiliser/uwg" }, { id: "jarvis", nom: "Jarvis, classer une demande", lie: "espace", path: () => "/stack/utiliser/jarvis" }, { id: "scelle", nom: "Preuves et provenance", lie: "espace", path: () => "/stack/utiliser/preuves" }, { id: "convergence", nom: "Convergence native", lie: "espace", path: () => "/stack/convergence" }, { id: "kx108", nom: "KX108", path: () => "/stack/kx108" },
];
/** Dépôt et branche du dossier de l’espace, relus de temps en temps. Rien ne s’affiche s’il n’y en a pas. */
export function PuceDepot() { const m = useMagasin(); const e = useEspace(); const { sessions } = useLive(); const s = usePoll<Any>(`/api/ws/dossier/depot?path=${q(e.dossier)}`, 60000); const d = s.data?.depot; if (!d) return null; return <button type="button" className="ob-chip ob-puce-git" title={`Dépôt ${d.name}, branche observée à ${new Date(s.at * 1000).toLocaleTimeString("fr-FR", { hour: "2-digit", minute: "2-digit" })}\n${d.path}\nOuvre Git à côté`} onClick={() => placer(m, e.id, TRAVAIL[0], sessions, e.dossier)}><GitBranch size={12} />{d.branch || "HEAD détachée"}</button>; }
/** Dossier dont parle la page affichée, sinon celui de l'espace. */
export function lieuDe(e: Espace, sessions: Any[]): { dossier: string; objet?: string } {
  const t = e.tabs.find((x) => x.id === e.active); const [p, s = ""] = (t?.path || "").split("?"); const x = new URLSearchParams(s); const d = p === "/fichiers" ? x.get("chemin") : p === "/git" ? x.get("repo") : p === "/fichier" ? (x.get("chemin") || "").replace(/[\\/][^\\/]*$/, "") : /^\/session\/obsidia\//.test(p) ? sessions.find((y) => p.endsWith(`/${y.id}`))?.cwd : "";
  return d ? { dossier: d, objet: t?.title || baseName(d) } : { dossier: e.dossier };
}
/** Ouvre un outil à côté du travail de l'espace `id`. Le contexte est lu au moment du clic, puis il ne bouge plus. */
function placer(m: Magasin, id: string, o: Outil, sessions: Any[], dossier?: string) {
  const e = m.get(id); const l = dossier ? { dossier } as { dossier: string; objet?: string } : lieuDe(e, sessions); const lie = o.lie === "dossier" ? !!l.dossier : !!o.lie; const page = e.tabs.find((t) => t.id === e.active);
  const ctx = prendre(o.id, e, { lie, dossier: l.dossier, objet: lie ? l.objet : undefined, origine: page?.title }); const deja = o.id === "git" ? e.panneaux.find((p) => p.outil === "git" && p.ctx.dossier === ctx.dossier) : undefined;
  m.panneaux.ouvrir(id, { outil: o.id, cle: lie && o.lie === "dossier" ? l.dossier.toLowerCase() : "", titre: o.nom, path: deja ? deja.h[deja.at] : o.path(l.dossier, e), ctx });
}
/** « À côté » : les outils viennent dans le travail. Trois familles, une seule liste. Un outil absent de la machine n'y figure pas. */
export function useOutils() {
  const m = useMagasin(); const e = useEspace(); const live = useLive(); const tools = useToolItems(); const { launch } = useActions();
  return (erreur: (t: string) => void): Item[] => { const go = (o: Outil): Item => ({ label: o.nom, run: () => { try { placer(m, e.id, o, live.sessions); } catch (x) { erreur(`${o.nom} : ${(x as Error).message}`); } } }); const l = lieuDe(e, live.sessions); const agents = live.kinds.filter((k) => k.present && k.agent).map((k) => k.label);
    return [{ title: "Pour ce travail" }, ...(e.projet ? [{ label: `Fiche : ${e.projet.nom}`, run: () => void m.panneaux.ouvrir(e.id, { outil: "fiche", titre: e.projet!.nom, path: e.projet!.to, ctx: { lie: true } }) }] : []), ...TRAVAIL.map(go), { title: "Outils d’Obsidia" }, ...NATIFS.map(go), { title: `Agents, ${l.dossier ? `dans ${baseName(l.dossier)}` : "dans le dossier personnel"}` }, ...tools(l.dossier).filter((x) => x !== "-" && "label" in x && agents.includes(x.label)), { label: "Terminal, modèle, permissions…", run: () => launch({ cwd: l.dossier }) }]; };
}

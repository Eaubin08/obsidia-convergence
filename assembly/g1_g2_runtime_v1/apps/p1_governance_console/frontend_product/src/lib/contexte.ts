/** Contexte d'un outil : le modèle, sans React ni réseau, pour être essayé seul.
 *  Un contexte est une liste de références, prise au moment du geste et attachée à la surface qui l'a demandée. Il ne contient jamais le contenu des fichiers.
 *  Règle unique : ce qui n'est pas connu n'est pas rempli, et ce qui n'est pas choisi n'est pas transmis. */
export type Contexte = {
  espace: string; nom: string; projet?: string; projetId?: string; dossier?: string; depot?: string; branche?: string; vue_le?: number;
  fichiers?: string[]; session?: string; ressource?: string; origine?: string; pris_le?: number; objet?: string; lie: boolean;
};
/** Ce qu'un outil reçoit réellement. Un outil absent d'ici n'est relié à rien, et l'écran le dit. */
export const RECOIT: Record<string, Array<keyof Contexte>> = {
  git: ["dossier", "depot", "branche"], documentation: ["dossier"], ressources: ["dossier"], fichiers: ["dossier"], sessions: ["session"], assistants: ["dossier"], gouvernance: [], brody: [], obsidure: [], sigma: [], memoire: [], translator: [], reverse: [], uwg: [], jarvis: [], scelle: [], fiche: ["projet"], page: ["ressource"],
};
const court = (p: string) => p.split(/[\\/]/).filter(Boolean).pop() || p;
/** Références d'un espace pour un outil donné : seulement celles que l'outil utilise, plus l'origine. */
export function prendre(outil: string, e: { id: string; nom: string; projet?: { id: string; nom: string } }, x: Partial<Contexte> = {}): Contexte {
  const c: Contexte = { espace: e.id, nom: e.nom, lie: false, pris_le: Date.now() / 1000 }; const l = RECOIT[outil] || [];
  if (e.projet && l.length) { c.projet = e.projet.nom; c.projetId = e.projet.id; }
  for (const k of l) if (x[k] !== undefined && x[k] !== "") (c as Record<string, unknown>)[k] = x[k];
  if (x.origine) c.origine = x.origine; if (x.objet) c.objet = x.objet; c.lie = x.lie ?? l.some((k) => c[k] !== undefined && k !== "ressource"); return c;
}
/** Lignes lisibles : ce que la surface sait, d'où elle le tient. Rien n'est affiché comme connu s'il manque. */
export function lignes(c: Contexte): Array<[string, string]> {
  const h = (t?: number) => (t ? new Date(t * 1000).toLocaleTimeString("fr-FR", { hour: "2-digit", minute: "2-digit" }) : "");
  const l: Array<[string, string | undefined]> = [["Espace", c.nom], ["Chantier", c.projet], ["Dossier", c.dossier], ["Dépôt", c.depot], ["Branche", c.branche && `${c.branche}${c.vue_le ? `, vue à ${h(c.vue_le)}` : ""}`], ["Fichiers", c.fichiers?.length ? c.fichiers.map(court).join(", ") : undefined], ["Session", c.session], ["Objet", c.objet], ["Ouvert depuis", c.origine], ["Pris à", h(c.pris_le) || undefined]];
  return l.filter((x): x is [string, string] => !!x[1]);
}
/** Mention courte de l'en-tête. Un outil général le dit : il n'a reçu ni dossier ni chantier. */
export const portee = (c: Contexte) => (c.lie ? [c.nom, c.depot ? `${court(c.depot)}${c.branche ? ` @ ${c.branche}` : ""}` : c.dossier && court(c.dossier)].filter((x, i, l) => x && l.indexOf(x) === i).join(" · ") : c.objet || "Vue générale");
/** Texte transmis à un assistant : les références gardées par la personne, et rien d'autre. */
export function transmis(demande: string, c: { label: string; paths: string[]; text?: string; dossier?: string }): string { return `${demande}\n\nContexte choisi : ${c.label}${c.dossier ? `\nDossier : ${c.dossier}` : ""}${c.paths.length ? `\nFichiers :\n${c.paths.map((p) => `- ${p}`).join("\n")}` : ""}${c.text ? `\n\n${c.text.slice(0, 6000)}` : ""}`; }
/** Clé d'un panneau : deux fichiers, deux dépôts ou deux dossiers ne partagent jamais le même. */
export function cleDe(path: string): string { const [p, x = ""] = path.split("?"); const s = new URLSearchParams(x); const o = s.get("chemin") || s.get("repo") || s.get("dossier") || ""; return `${p}${o ? `|${o.replace(/[\\/]+$/, "").toLowerCase()}` : ""}`; }

/** Natures d'une ressource. Aucune ne vaut l'autre : un rapport n'est pas un résultat, un résultat n'est pas une preuve formelle. */
export const NATURES_RES: Record<string, [string, string]> = {
  DOCUMENT: ["Documents", "Décrit quelque chose. Peut être en retard sur le code."], RAPPORT: ["Rapports", "Raconte un travail. À vérifier dans sa source."], ESSAI: ["Tests écrits", "Le code d’un test, pas son résultat."],
  RESULTAT: ["Résultats d’essais", "Sortie enregistrée d’un essai, à sa date."], RECU: ["Preuves consignées", "Reçus, empreintes et relevés déposés sur le disque. Non revérifiés ici."], FORMELLE: ["Sources formelles", "Énoncés Lean ou TLA. Leur vérification se lance dans un terminal."],
};

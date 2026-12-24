/** États du travail : le modèle, sans React ni réseau, pour être essayé seul.
 *  Trois questions séparées, jamais déduites l'une de l'autre : que sait-on de cette session (`situation`), Obsidia peut-il lui écrire (`maitrise`), que donne une reprise (`reprise`).
 *  Tout vient des relevés du gestionnaire local. Rien n'est enregistré ici, et une information absente reste « inconnue ». */
type Any = Record<string, any>;

export type Situation = "ATTENTE" | "ACTIF" | "OUVERT" | "DETECTE" | "FERME" | "TERMINE" | "INCONNU";
/** Ordre d'affichage : ce qui bloque, ce qui avance, ce qui est ouvert, puis le reste. */
export const SITUATIONS: Record<Situation, { label: string; what: string; code: string }> = {
  ATTENTE: { label: "En attente", what: "Une question ou une permission bloque la suite.", code: "ATTENTE" },
  ACTIF: { label: "Actif", what: "Une activité est constatée en ce moment.", code: "ACTIVITE" },
  OUVERT: { label: "Ouvert", what: "Le programme est ouvert, aucune activité d’agent n’est constatée.", code: "INACTIF" },
  DETECTE: { label: "Détecté", what: "Windows voit un programme ouvert hors d’Obsidia. Cela ne prouve pas qu’il travaille.", code: "NON_VERIFIE" },
  FERME: { label: "Fermé", what: "La conversation n’est plus ouverte. Cela ne dit pas que le travail est fini.", code: "REPRENDRE" },
  TERMINE: { label: "Terminé", what: "Le programme est arrêté, ou vous l’avez déclaré terminé.", code: "TERMINE" },
  INCONNU: { label: "État inconnu", what: "Informations insuffisantes ou trop anciennes.", code: "NON_VERIFIE" },
};
export const ORDRE = Object.keys(SITUATIONS) as Situation[];
/** Attente annoncée par l'outil depuis plus de trois jours : l'information est ancienne, elle ne vaut plus pour maintenant. */
export const ancienne = (a: Any) => a.etat === "EXAMINER" && !a.terminal && !a.outside;
/** Un mot inconnu de l'hôte donne « inconnu », jamais « actif ». */
export function situation(a: Any): Situation {
  if (a.outside) return "DETECTE"; if (a.failed) return "TERMINE";
  return ({ ATTEND: "ATTENTE", EXAMINER: a.terminal ? "TERMINE" : "INCONNU", TRAVAILLE: "ACTIF", OUVERT: "OUVERT", REPRENDRE: "FERME", TERMINE: "TERMINE" } as Record<string, Situation>)[a.etat] || "INCONNU";
}
export const motDe = (a: Any) => (a.failed ? "Terminé en erreur" : ancienne(a) ? "Attente ancienne" : situation(a) === "FERME" && a.resume ? "À reprendre" : SITUATIONS[situation(a)].label);

/** Source de l'état. La force d'une preuve se lit : « déclaré par l'outil » n'est pas « déduit de l'affichage ». */
export const PREUVES: Record<string, string> = { OUTIL: "Déclaré par l’outil", ECRAN: "Lu à l’écran du terminal", SORTIE: "Déduit de la sortie du terminal", JOURNAL: "Déduit du journal de l’outil", PROCESSUS: "Déduit des programmes ouverts dans Windows", VOUS: "Indiqué par vous", AUCUNE: "Aucune source pour l’instant" };
export const preuveDe = (a: Any) => PREUVES[a.etat_base] || "Source non précisée";

/** Un programme arrêté n'est ni pilotable ni non pilotable : la question ne se pose plus. */
export type Maitrise = "PILOTABLE" | "NON_PILOTABLE" | "";
export const maitrise = (a: Any): Maitrise => (["FERME", "TERMINE"].includes(situation(a)) ? "" : a.level === "PILOTABLE" ? "PILOTABLE" : "NON_PILOTABLE");
export const MAITRISE: Record<string, [string, string]> = { PILOTABLE: ["Pilotable", "Obsidia peut lui écrire et l’arrêter."], NON_PILOTABLE: ["Non pilotable", "Obsidia le voit, mais ne peut ni lui écrire ni l’arrêter."] };

export type Classe = "VIVANTE" | "HISTORIQUE" | "RECONNECTABLE" | "REFERENCE" | "INDISPONIBLE";
export const CLASSES: Record<Classe, [string, string]> = {
  VIVANTE: ["Session vivante", "Le programme tourne encore."], HISTORIQUE: ["Historique seul", "Elle est finie. On peut la relire, pas la continuer."], RECONNECTABLE: ["Reconnectable", "L’outil sait rouvrir cette même conversation."],
  REFERENCE: ["Référence seule", "Un espace en garde l’identifiant, le gestionnaire local ne la connaît plus."], INDISPONIBLE: ["Indisponible", "Rien à rouvrir ni à relire pour l’instant."],
};
/** `outils` : identifiants installés, ou rien tant que la liste n'est pas lue. */
export function reprise(a: Any, outils?: Set<string>): { classe: Classe; ici: boolean; pourquoi: string } {
  const r = (classe: Classe, pourquoi: string, ici = false) => ({ classe, ici, pourquoi });
  if (a.outside) return r("INDISPONIBLE", "Programme vu par Windows, sans conversation reconnue");
  if (a.terminal && a.alive) return r("VIVANTE", "Terminal tenu par Obsidia", true);
  const s = situation(a);
  if (a.alive || ["ACTIF", "OUVERT", "ATTENTE"].includes(s)) return a.alive && a.live_kind === "background" && a.live_id ? r("VIVANTE", "Agent en arrière-plan, Obsidia peut le rejoindre", true) : r("VIVANTE", "Ouverte dans une autre fenêtre");
  if (ancienne(a)) return r("HISTORIQUE", "L’outil l’annonce en attente depuis plus de trois jours : à relire avant de la rouvrir"); if (s === "INCONNU" && a.target) return r("HISTORIQUE", "On ne sait pas si elle est encore ouverte ailleurs : la rouvrir pourrait la doubler");
  if (a.resume && outils && !outils.has(a.tool)) return r("HISTORIQUE", `${a.label} n’est pas installé sur cet ordinateur`);
  if (a.resume) return r("RECONNECTABLE", "Même conversation, même identifiant, même dossier");
  if (a.target) return r("HISTORIQUE", a.terminal ? "Un terminal arrêté ne se reprend pas, son journal est gardé" : "Son dossier n’existe plus, ou l’outil ne sait pas la rouvrir");
  return r("INDISPONIBLE", "Aucun historique connu");
}

export type Reference = { sid: string; classe: Classe; agent?: Any; session?: Any };
/** Sessions dont un espace se souvient, confrontées aux relevés. `ici` absent : le gestionnaire n'a pas répondu, on ne conclut rien. */
export function references(sids: string[], ici: Any[] | undefined, agents: Any[], outils?: Set<string>): Reference[] {
  const vues = new Set<string>(); const l: Reference[] = [];
  for (const sid of sids) {
    const agent = agents.find((a) => a.terminal === sid || a.obsidia?.includes(sid)); const session = ici?.find((s) => s.id === sid); const cle = agent ? agent.key : sid; if (vues.has(cle)) continue; vues.add(cle);
    l.push({ sid, agent, session, classe: session?.alive ? "VIVANTE" : agent ? reprise(agent, outils).classe : !ici ? "INDISPONIBLE" : session ? "HISTORIQUE" : "REFERENCE" });
  }
  return l;
}
const pl = (n: number, mot: string) => `${n} ${mot}${n > 1 ? "s" : ""}`;
/** Phrase courte pour un espace. Vide quand il n'a tenu aucune session. */
export function bilan(l: Reference[]): string { const n = (c: Classe) => l.filter((r) => r.classe === c).length; return [n("VIVANTE") && pl(n("VIVANTE"), "session vivante").replace("session vivantes", "sessions vivantes"), n("RECONNECTABLE") && `${n("RECONNECTABLE")} à reprendre`, n("HISTORIQUE") && `${n("HISTORIQUE")} à relire`, n("REFERENCE") && `${n("REFERENCE")} introuvable${n("REFERENCE") > 1 ? "s" : ""}`, n("INDISPONIBLE") && `${n("INDISPONIBLE")} non lue${n("INDISPONIBLE") > 1 ? "s" : ""}`].filter(Boolean).join(", "); }

/** Où l'on en était dans un espace : dernière page qui n'est pas l'accueil, tant que son onglet existe. */
export function derniere(e: { hist: Array<{ t: string; p: string }>; pos: number; tabs: Array<{ id: string; path: string; title?: string }>; active: string }): { tab: string; path: string; title?: string } | undefined {
  const pas = (p: string) => !/^\/(accueil)?(\?|$)/.test(p);
  for (let i = Math.min(e.pos, e.hist.length - 1); i >= 0; i--) { const h = e.hist[i]; const t = e.tabs.find((x) => x.id === h.t); if (t && pas(h.p)) return { tab: t.id, path: h.p, title: t.path === h.p ? t.title : undefined }; }
  const t = e.tabs.find((x) => x.id === e.active && pas(x.path)) || e.tabs.find((x) => pas(x.path)); return t && { tab: t.id, path: t.path, title: t.title };
}

/** Une demande a une nature : elle dit pourquoi elle est là. Aucune n'est une autorisation. */
export type Nature = "DEMANDE" | "BLOCAGE" | "RECEPTION" | "DECISION" | "INFORMATION";
export const NATURES: Record<Nature, [string, string]> = { DEMANDE: ["Demandes d’agents", "Un outil est arrêté sur une question ou une permission."], DECISION: ["Décisions attendues", "Une étape P1 attend un geste humain. Le verdict reste celui de KX108."], BLOCAGE: ["Blocages et erreurs", "Quelque chose empêche de continuer."], RECEPTION: ["À réceptionner", "Un travail a été rendu, il reste à le lire."], INFORMATION: ["Pour information", "Rien n’est bloqué."] };
export function natureDe(i: Any): Nature {
  const k = i.kind; if (["PERMISSION_OUTIL", "AGENT_EN_ATTENTE"].includes(k)) return "DEMANDE"; if (["REPONSE_ATTENDUE", "MISSION_A_CONTROLER"].includes(k)) return "RECEPTION"; if (["APPROBATION", "OPERATION_HOLD"].includes(k)) return "DECISION";
  return i.level === "info" ? "INFORMATION" : i.level === "alert" || ["CONNEXION", "AUTHENTIFICATION", "MACHINE_INDISPONIBLE", "ECHEC_SESSION", "STOCKAGE"].includes(k) ? "BLOCAGE" : "DEMANDE";
}

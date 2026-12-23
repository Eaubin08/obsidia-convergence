import type { Node } from "../tree";
const n = (id: string, label: string, to?: string, children?: Node[], hint?: string): Node => ({ id, label, to, children, hint });
const f = (id: string, label: string) => n(`c-${id}`, label, `/fiches/${id}`);

/** Douze entrées, dans les mots du métier. Les vues d'une entrée s'affichent en tête de page, pas dans le menu. */
export const clientTree: Node[] = [
  n("accueil", "Accueil", "/", [n("c-accueil", "Accueil", "/"), n("c-capacites", "Ce que P1 sait faire", "/client/capacites")]),
  n("organisation", "Mon organisation", "/organization", [n("c-org", "Ensemble", "/organization"), n("c-orga", "Organigramme", "/organigramme"), n("c-carte", "Cartographie", "/organigramme?vue=carte"), f("services", "Services"), f("acteurs", "Acteurs"), f("personnes", "Personnes"), f("fonctions", "Fonctions"), f("responsabilites", "Responsabilités"), f("droits", "Droits"), f("identites", "Identités"), f("juridictions", "Juridictions"), f("fautes", "Fautes et sanctions"), n("c-coherence", "Cohérence", "/client/coherence")]),
  n("operations", "Mes opérations", "/client/operation", [n("c-operation", "Contrôler une opération", "/client/operation"), n("c-activites", "Suivi", "/client/activites")]),
  n("missions", "Mes missions", "/pilotage", [n("c-missions", "Missions et délégations", "/pilotage"), f("resultats", "Résultats")]),
  n("processus", "Mes processus", "/workflows"),
  n("assistants", "Mes assistants", "/agents"),
  n("outils", "Mes outils", "/connections", [n("c-connexions", "Outils reliés", "/connections"), f("applications", "Inventaire"), f("infrastructures", "Diagnostic")]),
  n("interventions", "À valider", "/client/interventions"),
  n("decisions", "Décisions et preuves", "/client/decisions", [n("c-decisions", "Décisions", "/client/decisions"), n("c-historique", "Historique", "/client/historique"), n("c-constitution", "Constitution", "/client/constitution"), n("c-securite", "Garanties", "/governance")]),
  n("optimiser", "Optimiser", "/improve", [n("o-analyses", "Proposer une amélioration", "/improve"), f("simulation", "Simulation")]),
  n("construire", "Construire", "/client/construire", [n("k-besoin", "Exprimer un besoin", "/client/construire"), n("k-suivi", "Suivi des besoins", "/client/construire?vue=suivi")]),
  n("documents", "Documents", "/client/documents"),
];
export const clientMore: Node[] = [n("discussion", "Poser une question", "/client/discussion"), n("favoris", "Favoris et étiquettes", "/favoris"), n("preferences", "Préférences", "/preferences")];

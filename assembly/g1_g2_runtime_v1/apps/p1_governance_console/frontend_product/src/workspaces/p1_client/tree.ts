import type { Node } from "../tree";
const n = (id: string, label: string, to?: string, children?: Node[]): Node => ({ id, label, to, children });
const f = (id: string, label: string) => n(`c-${id}`, label, `/fiches/${id}`);

export const clientTree: Node[] = [
  n("accueil", "Accueil", "/"), n("discussion", "Discussion", "/client/discussion"), n("activites", "Activités", "/client/activites"), n("interventions", "Interventions", "/client/interventions"), n("historique", "Historique", "/client/historique"),
  n("gouverner", "Gouverner", undefined, [
    n("c-org", "Organisations", "/organization"), n("c-orga", "Organigrammes", "/organigramme"), f("services", "Unités et services"), f("acteurs", "Acteurs"), f("personnes", "Personnes"), n("c-agents", "Agents", "/agents"), f("fonctions", "Fonctions et casquettes"),
    n("c-missions", "Missions et mandats", "/pilotage"), n("c-proc", "Processus", "/workflows"), f("applications", "Applications et ressources"), f("identites", "Identités"), f("droits", "Droits, devoirs et habilitations"), f("juridictions", "Juridictions"), f("responsabilites", "Responsabilités"),
    n("c-decisions", "Décisions", "/client/decisions"), n("c-operation", "Contrôler une opération", "/client/operation"), n("c-constitution", "Constitution", "/client/constitution"), n("c-securite", "Garanties", "/governance"), f("fautes", "Fautes et sanctions"), n("c-preuves", "Preuves, audit et relecture", "/client/historique"),
  ]),
  n("optimiser", "Optimiser", undefined, [
    n("o-carto", "Cartographie", "/organigramme?vue=carte"), n("o-analyses", "Analyses et propositions", "/improve"), n("o-infra", "Diagnostic des infrastructures", "/fiches/infrastructures"), n("o-inco", "Détection des incohérences", "/client/coherence"), n("o-simu", "Simulation", "/fiches/simulation"), n("o-verif", "Vérification des résultats", "/fiches/resultats"),
  ]),
  n("construire", "Construire", undefined, [
    n("k-besoin", "Exprimer un besoin", "/client/construire"), n("k-outils", "Outils et connecteurs", "/connections"), n("k-proc", "Processus et workflows", "/workflows"), n("k-auto", "Automatisations", "/agents"), n("k-suivi", "Candidats, tests et réparations", "/client/construire?vue=suivi"),
  ]),
  n("documents", "Documents", "/client/documents"), n("favoris", "Favoris et tags", "/favoris"), n("preferences", "Préférences", "/preferences"),
];

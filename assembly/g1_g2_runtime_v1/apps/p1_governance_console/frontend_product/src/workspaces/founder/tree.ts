import type { Node } from "../tree";

const n = (id: string, label: string, to?: string, children?: Node[], hint?: string): Node => ({ id, label, to, children, hint });

/** Arborescence directrice du Fondateur. Une même ressource présente dans plusieurs rubriques est une référence vers le même objet. */
export const founderTree: Node[] = [
  n("direction", "Direction", undefined, [
    n("vue", "Vue d’ensemble", "/bureau"), n("discussion", "Conversation Obsidia", "/discussion"), n("travaux", "Travaux en cours", "/travail"), n("interventions", "Interventions attendues", "/interventions"),
    n("activite", "Activité générale", "/activite"), n("historique", "Historique", "/activite?vue=audit"),
  ]),
  n("gestion", "Gestionnaire de ressources", "/ressources", [
    n("g-fichiers", "Fichiers", "/fichiers"), n("g-projets", "Projets et chantiers", "/projets"), n("g-git", "Dépôts Git", "/git"), n("g-sessions", "Agents et sessions", "/travail"), n("g-capacites", "Moteurs et capacités", "/ressources?famille=native"),
    n("g-apps", "Applications", "/ressources?famille=application"), n("g-machines", "Infrastructures et machines", "/infra/machines"), n("g-connexions", "Connexions et identifiants", "/ressources?famille=connexion"), n("g-savoir", "Patrimoine scientifique et cognitif", "/patrimoine/tous"),
  ]),
  n("explorateur", "Explorateur", "/fichiers", [
    n("personnel", "Dossier personnel", "/fichiers?lieu=personnel"), n("documents", "Documents", "/fichiers?lieu=documents"), n("telechargements", "Téléchargements", "/fichiers?lieu=telechargements"), n("images", "Images", "/fichiers?lieu=images"),
    n("videos", "Vidéos", "/fichiers?lieu=videos"), n("musique", "Audio et musique", "/fichiers?lieu=musique"), n("archives", "Archives", "/fichiers?genre=archive"), n("corbeille", "Corbeille", "/corbeille"), n("favoris", "Favoris", "/favoris"), n("tags", "Tags", "/tags"),
    n("locaux", "Emplacements locaux", "/emplacements"), n("distants", "Emplacements distants", "/emplacements?vue=distants"), n("derives", "Transformations", "/transformations"),
  ]),
  n("patrimoine", "Patrimoine", undefined, [
    n("p-git", "Dépôts Git", "/git"), n("p-corpus", "Corpus et documentation", "/patrimoine/corpus"), n("p-sci", "Patrimoine scientifique", "/patrimoine/physique"),
    n("p-math", "Patrimoine mathématique", "/patrimoine/mathematiques", [n("math-objets", "Objets", "/uwg?vue=recherche"), n("math-theoremes", "Théorèmes et axiomes", "/patrimoine/mathematiques?genre=lean"), n("math-calcul", "Calcul symbolique", "/calcul"), n("math-campagnes", "Campagnes", "/patrimoine/mathematiques?vue=campagnes")]),
    n("p-preuves", "Preuves et démonstrations", "/preuves"), n("p-uwg", "Universal World Graph", "/uwg?vue=global", undefined, "UWG graphe"), n("p-memoire", "Mémoire native", "/memoire"), n("p-archives", "Archives historiques", "/patrimoine/corpus?vue=archives"), n("p-surfaces", "Surfaces historiques", "/surfaces"),
  ]),
  n("dev", "Développement", undefined, [
    n("d-projets", "Projets et chantiers", "/projets", [n("d-chantiers", "Chantiers", "/pilot"), n("d-campagnes", "Campagnes", "/vue/campagnes"), n("d-checkpoints", "Missions, contrats et checkpoints", "/missions-registre"), n("d-missions", "Missions", "/projects")]),
    n("d-travail", "Au travail", "/travail"), n("d-agents", "Agents et sous-agents", "/travail?vue=agents"), n("d-terminaux", "Terminaux et sessions", "/travail?vue=terminaux"),
    n("d-git", "Git", "/git"), n("d-branches", "Branches et worktrees", "/git?vue=worktrees"), n("d-diff", "Éditeur et différences", "/git?vue=modifications"), n("d-env", "Environnements de développement", "/ressources?famille=runtime"),
    n("d-tests", "Tests et compilations", "/tests"), n("d-docker", "Docker et conteneurs", "/infra/docker"), n("d-github", "GitHub", "/connections?tab=github"),
  ]),
  n("intelligence", "Intelligence Obsidia", undefined, [
    n("i-brody", "Brody", "/brody"), n("i-sens", "Sens", "/moteurs/sens"), n("i-cognition", "Cognition", "/moteurs/cognition"), n("i-ling", "Linguistique", "/moteurs/linguistique"), n("i-app", "Apprentissage", "/moteurs/apprentissage"),
    n("i-mem", "Mémoire fractale", "/memoire", [n("m-travail", "Travail", "/memoire?type=travail"), n("m-epi", "Épisodique", "/memoire?type=episodique"), n("m-sem", "Sémantique", "/memoire?type=semantique"), n("m-proc", "Procédurielle", "/memoire?type=procedurielle"), n("m-struct", "Structures natives", "/memoire?type=structures"), n("m-oubli", "Oubli", "/memoire?type=oubli")]),
    n("i-uwg", "Universal World Graph", "/uwg?vue=global"), n("i-arbres", "Arbres cognitifs", "/uwg?vue=arbres"), n("i-trad", "Translator", "/moteurs/translator"), n("i-rev", "Reverse", "/moteurs/reverse"),
    n("i-phys", "World Physique", "/patrimoine/physique", [n("ph-modeles", "Modèles", "/patrimoine/physique?vue=modeles"), n("ph-sim", "Simulations et expériences", "/patrimoine/physique?vue=simulations"), n("ph-obs", "Observations et preuves", "/patrimoine/physique?vue=preuves")]), n("i-autres", "Autres capacités natives", "/ressources?famille=native"),
  ]),
  n("architecture", "Architecture", undefined, [
    n("a-vision", "Vision globale", "/uwg?vue=global"), n("a-stack", "Stack Obsidia", "/uwg?vue=stack"),
    n("a-os", "Couches OS0–OS4", "/couches", [n("os0", "OS0 Moteur", "/couches?os=OS0"), n("os1", "OS1 Cognitif", "/couches?os=OS1"), n("os2", "OS2 MCP", "/couches?os=OS2"), n("os3", "OS3 Reverse", "/couches?os=OS3"), n("os4", "OS4 Traducteur", "/couches?os=OS4")]),
    n("a-kx", "KX108", "/decisions"), n("a-sigma", "Sigma", "/decisions?organe=sigma"), n("a-obs", "Obsidure", "/obsidure"), n("a-moteurs", "Moteurs natifs", "/vue/organes"), n("a-cap", "Capacités et fonctions", "/registres-capacites"), n("a-dep", "Relations et dépendances", "/vue/dependances"), n("a-contrats", "Contrats et interfaces", "/vue/interfaces"),
  ]),
  n("ressources", "Ressources et connexions", undefined, [
    n("r-toutes", "Toutes les ressources", "/ressources"), n("r-app", "Applications", "/ressources?famille=application"), n("r-ag", "Agents externes", "/ressources?famille=agent"), n("r-ia", "Fournisseurs IA", "/ressources?famille=model_remote"), n("r-loc", "Modèles locaux", "/ressources?famille=model_local"),
    n("r-mcp", "MCP", "/ressources?famille=mcp"), n("r-api", "API", "/ressources?famille=api"), n("r-cli", "CLI", "/ressources?famille=cli"), n("r-sk", "Skills", "/ressources?famille=skill"), n("r-hk", "Hooks", "/ressources?famille=hook"), n("r-co", "Connecteurs", "/connections"), n("r-coffre", "Coffre et références de secrets", "/coffre"),
  ]),
  n("infra", "Infrastructure", undefined, [
    n("f-app", "Appareils", "/infra/machines"), n("f-loc", "Machine locale", "/infra/locale"), n("f-dist", "Machines distantes", "/infra/machines?vue=distantes"), n("f-srv", "Serveurs", "/infra/serveurs"), n("f-res", "Réseau", "/infra/reseau"), n("f-ssh", "SSH", "/infra/ssh"), n("f-vpn", "VPN", "/infra/vpn"),
    n("f-sto", "Stockage", "/systeme/stockage"), n("f-svc", "Services", "/infra/services"), n("f-rt", "Runtimes", "/ressources?famille=runtime"), n("f-vm", "Machines virtuelles", "/infra/vms"), n("f-ct", "Conteneurs", "/infra/docker"),
  ]),
  n("gouvernance", "Gouvernance P1", undefined, [
    n("v-const", "Constitution et organes", "/governance", [n("v-art", "Dispositions", "/vue/constitution"), n("v-applic", "Applicabilité", "/vue/applicabilite")]), n("v-gouv", "Gouverner", "/gouvernance"), n("v-opt", "Optimiser", "/improve"), n("v-cons", "Construire", "/build"),
    n("v-org", "Organisations", "/organization", [n("v-orga", "Organigrammes", "/organigramme"), n("v-unites", "Unités organisationnelles", "/fiches/services")]), n("v-act", "Identités et acteurs", "/fiches/acteurs"), n("v-roles", "Fonctions et casquettes", "/fiches/fonctions"), n("v-droits", "Droits et habilitations", "/fiches/droits"),
    n("v-mand", "Missions et mandats", "/pilotage"), n("v-proc", "Processus", "/workflows"), n("v-auto", "Automatisations", "/agents"), n("v-dec", "Décisions et approbations", "/approvals"), n("v-resp", "Responsabilités", "/fiches/responsabilites"), n("v-fautes", "Fautes et sanctions", "/fiches/fautes"), n("v-jur", "Juridictions", "/fiches/juridictions"),
    n("v-exec", "Exécution gouvernée", "/governed"), n("v-recus", "Reçus et preuves", "/heritage"), n("v-exc", "Exceptions", "/vue/exceptions"), n("v-admin", "Administration", "/vue/administration"),
  ]),
  n("qualif", "Qualification", undefined, [
    n("q-obs", "Obsidure", "/obsidure"), n("q-centre", "Centre de qualification", "/vue/qualification"), n("q-fonctions", "État des fonctions", "/qualification"), n("q-camp", "Campagnes de tests", "/tests"), n("q-reg", "Régressions", "/tests?vue=echecs"), n("q-aud", "Audits", "/activite?vue=audit"),
    n("q-man", "Manifestes", "/vue/validations"), n("q-prov", "Provenance", "/vue/tracabilite"), n("q-rejeu", "Rejouabilité", "/heritage"), n("q-freeze", "Freeze et releases", "/vue/blocages"),
  ]),
  n("systeme", "Système", undefined, [
    n("s-perf", "Ressources et performances", "/systeme/performances"), n("s-prog", "Programmes", "/systeme/programmes"), n("s-proc", "Processus", "/systeme/processus"), n("s-svc", "Services actifs", "/infra/services"), n("s-maj", "Mises à jour", "/systeme/mises-a-jour"), n("s-sto", "Stockage", "/systeme/stockage"), n("s-esp", "Libérer de l’espace", "/systeme/espace"),
    n("s-maint", "Maintenance et sauvegardes", "/systeme/sauvegardes"), n("s-sec", "Sécurité", "/vue/securite"), n("s-pref", "Préférences", "/preferences"),
  ]),
];

/** Navigation principale : onze entrées. Les rubriques ci-dessus restent toutes accessibles par la recherche, par leur contexte et par les pages Obsidia, P1 Gouvernance, Machines et Paramètres. */
export const founderNav: Array<{ id: string; label: string; to: string; own: RegExp; tops?: string[] }> = [
  { id: "accueil", label: "Accueil", to: "/accueil", own: /^\/accueil/ },
  { id: "ordinateur", label: "Ordinateur", to: "/fichiers", own: /^\/(fichiers?|corbeille|emplacements|transformations|favoris|tags)$/ },
  { id: "projets", label: "Projets", to: "/projets", own: /^\/(projets|projet|git|tests|missions-registre|projects|pilot)(\/|$)/ },
  { id: "terminaux", label: "Terminaux", to: "/terminaux", own: /^\/(terminaux|session\/obsidia)/ },
  { id: "agents", label: "Agents", to: "/travail", own: /^\/(travail|session|activite)(\/|$)/ },
  { id: "demander", label: "Demander", to: "/interventions", own: /^\/(interventions|approvals|discussion|chat)$/ },
  { id: "ressources", label: "Ressources", to: "/ressources", own: /^\/(ressources?|coffre|connections)(\/|$)/ },
  { id: "machines", label: "Machines", to: "/machines", own: /^\/(machines|infra|systeme)(\/|$)/, tops: ["infra", "systeme"] },
  { id: "obsidia", label: "Obsidia", to: "/obsidia", own: /^\/obsidia/, tops: ["direction", "intelligence", "architecture", "patrimoine", "dev"] },
  { id: "p1", label: "P1 Gouvernance", to: "/p1", own: /^\/(p1|governance|gouvernance|governed|decisions|heritage|organization|organigramme|fiches|workflows|agents|pilotage|improve|build|qualification|vue|obsidure)(\/|$)/, tops: ["gouvernance", "qualif"] },
  { id: "parametres", label: "Paramètres", to: "/preferences", own: /^\/preferences/ },
];
export const navOf = (path: string) => founderNav.find((n) => n.own.test(path.split("?")[0]))?.id || "obsidia";

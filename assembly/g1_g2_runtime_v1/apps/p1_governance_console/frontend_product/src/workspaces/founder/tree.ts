import type { Node } from "../tree";

const n = (id: string, label: string, to?: string, children?: Node[], hint?: string): Node => ({ id, label, to, children, hint });

/** Navigation principale : cinq groupes. Stack, Patrimoine et P1 possèdent chacun leur navigation interne. */
export type Entry = { id: string; label: string; to: string; own: RegExp };
export const founderGroups: Array<{ label: string; items: Entry[] }> = [
  { label: "Espace de travail", items: [
    { id: "accueil", label: "Accueil", to: "/accueil", own: /^\/accueil/ },
    { id: "projets", label: "Projets et chantiers", to: "/projets", own: /^\/(projets|projet|chantier|ranger|git|tests)(\/|$)/ },
    { id: "agents", label: "Agents", to: "/travail", own: /^\/(travail|session|activite)(\/|$)/ },
    { id: "traiter", label: "À traiter", to: "/a-traiter", own: /^\/a-traiter/ },
  ] },
  { label: "Mon ordinateur", items: [
    { id: "ordinateur", label: "Explorateur", to: "/fichiers", own: /^\/(fichiers?|corbeille|emplacements|transformations|favoris|tags)$/ },
    { id: "terminaux", label: "Terminaux", to: "/terminaux", own: /^\/(terminaux|session\/obsidia)/ },
    { id: "ressources", label: "Ressources", to: "/ressources", own: /^\/(ressources?|coffre)(\/|$)/ },
    { id: "machines", label: "Machines", to: "/machines", own: /^\/(machines|infra|systeme)(\/|$)/ },
  ] },
  { label: "Obsidia", items: [
    { id: "stack", label: "Stack Obsidia", to: "/stack", own: /^\/stack(\/|$)/ },
    { id: "patrimoine", label: "Patrimoine", to: "/patrimoine", own: /^\/patrimoine(\/|$)/ },
  ] },
  { label: "P1", items: [{ id: "p1", label: "Gouvernance", to: "/p1", own: /^\/p1(\/|$)/ }] },
  { label: "", items: [{ id: "parametres", label: "Paramètres", to: "/preferences", own: /^\/preferences/ }] },
];
export const founderNav: Entry[] = founderGroups.flatMap((g) => g.items);
export const navOf = (path: string) => founderNav.find((e) => e.id === "terminaux" && e.own.test(path))?.id || founderNav.find((e) => e.own.test(path.split("?")[0]))?.id || "";

/** Espaces à navigation interne. On reste dans l'espace tant qu'on n'ouvre pas un objet qui appartient à un autre. */
export type Space = { id: string; title: string; home: string; groups: Array<{ label: string; items: Node[] }> };
export const spaces: Space[] = [
  { id: "stack", title: "Stack Obsidia", home: "/stack", groups: [
    { label: "Comprendre", items: [n("st-vue", "Vue d’ensemble", "/stack"), n("st-archi", "Architecture native", "/stack/architecture", undefined, "couches trajet étapes"), n("st-os", "Couches OS0–OS4", "/stack/couches", undefined, "os0 os1 os2 os3 os4"), n("st-org", "Organes et moteurs", "/stack/organes", undefined, "moteurs natifs sens cognition linguistique apprentissage"), n("st-rel", "Relations et dépendances", "/stack/relations", undefined, "dépendances git")] },
    { label: "Penser", items: [n("st-int", "Intelligence", "/stack/intelligence", undefined, "cognition modules continuum ghostlogic era"), n("st-brody", "Brody", "/stack/brody", undefined, "conversation atelier"), n("st-con", "Connaissance", "/stack/connaissance", undefined, "oracles graphe"), n("st-arb", "34 arbres cognitifs", "/stack/arbres", undefined, "tree34 cognition familles"), n("st-uwg", "Graphe universel", "/stack/graphe", undefined, "Universal World Graph UWG"), n("st-mem", "Mémoire", "/stack/memoire", undefined, "fractale épisodique sémantique procédurielle oubli")] },
    { label: "Faire", items: [n("st-cons", "Construire et traduire", "/stack/construire", undefined, "translator reverse langage"), n("st-obs", "Obsidure", "/stack/obsidure", undefined, "atelier réparer code"), n("st-tra", "Translator", "/stack/moteur/translator"), n("st-rev", "Reverse", "/stack/moteur/reverse"), n("st-cap", "Capacités natives", "/stack/capacites", undefined, "CAP fonctions registres")] },
    { label: "Décider", items: [n("st-kx", "KX108", "/stack/kx108", undefined, "autorité décision noyau"), n("st-sig", "Sigma", "/stack/sigma", undefined, "avis consultatif")] },
    { label: "Vérifier", items: [n("st-etat", "États de raccordement", "/stack/etats", undefined, "raccordé candidat testé")] },
  ] },
  { id: "patrimoine", title: "Patrimoine", home: "/patrimoine", groups: [
    { label: "", items: [n("pa-vue", "Vue d’ensemble", "/patrimoine")] },
    { label: "Retrouver", items: [n("pa-src", "Sources et dépôts", "/patrimoine/sources"), n("pa-arc", "Archives", "/patrimoine/archives"), n("pa-tra", "Travaux historiques", "/patrimoine/travaux", undefined, "campagnes réunification"), n("pa-cor", "Corpus", "/patrimoine/corpus")] },
    { label: "Savoir", items: [n("pa-sci", "Patrimoine scientifique", "/patrimoine/scientifique", undefined, "world physique"), n("pa-math", "Mathématiques", "/patrimoine/mathematiques", undefined, "théorèmes axiomes lean calcul symbolique"), n("pa-mon", "Mondes et simulations", "/patrimoine/mondes"), n("pa-pre", "Preuves", "/patrimoine/preuves", undefined, "démonstrations validations")] },
    { label: "Reprendre", items: [n("pa-reu", "Réunifications", "/patrimoine/reunifications", undefined, "conservation matrice"), n("pa-non", "Composants non intégrés", "/patrimoine/composants", undefined, "jarvis jarjar"), n("pa-can", "Capacités candidates", "/patrimoine/candidates"), n("pa-int", "Interfaces historiques", "/patrimoine/interfaces", undefined, "V1 V12 console surfaces"), n("pa-dem", "Démonstrateurs", "/patrimoine/demonstrateurs", undefined, "jarjar démonstration")] },
  ] },
  { id: "p1", title: "P1 Gouvernance", home: "/p1", groups: [
    { label: "", items: [n("p1-vue", "Vue d’ensemble", "/p1")] },
    { label: "Gouverner", items: [n("p1-op", "Contrôler une opération", "/p1/operation", undefined, "admissibilité contrôle natif"), n("p1-app", "Approbations", "/p1/approbations", undefined, "mes approbations"), n("p1-dec", "Décisions", "/p1/decisions", undefined, "autorité"), n("p1-exe", "Exécution gouvernée", "/p1/execution", undefined, "governed"), n("p1-his", "Historique et preuves", "/p1/historique", undefined, "reçus audit relecture"), n("p1-con", "Constitution", "/p1/constitution", undefined, "dispositions applicabilité"), n("p1-sec", "Sécurité et sauvegardes", "/p1/securite")] },
    { label: "Organiser", items: [n("p1-org", "Organisation", "/p1/organisation", undefined, "organigramme fiches services personnes"), n("p1-man", "Mandats et délégations", "/p1/mandats", undefined, "pilotage rôles acteurs habilitations casquettes"), n("p1-mis", "Missions", "/p1/missions", undefined, "command center contrats checkpoints skills passeport handoff")] },
    { label: "Optimiser", items: [n("p1-opt", "Améliorer un fonctionnement", "/p1/optimiser", undefined, "optimiser améliorer")] },
    { label: "Construire", items: [n("p1-bat", "Construire et réparer", "/p1/construire", undefined, "build laboratoire contrat ingénierie"), n("p1-pro", "Processus", "/p1/processus", undefined, "workflows"), n("p1-ass", "Assistants métier", "/p1/assistants", undefined, "agents IA"), n("p1-con2", "Convergence", "/p1/convergence", undefined, "chantiers techniques piloter")] },
    { label: "Qualifier", items: [n("p1-fon", "État des fonctions", "/p1/fonctions", undefined, "qualification capacités P1"), n("p1-qua", "Centre de qualification", "/p1/qualification", undefined, "freeze blocages manifestes traçabilité"), n("p1-reg", "Registres", "/p1/registres", undefined, "campagnes administration interfaces exceptions validations")] },
  ] },
];
export const spaceOf = (path: string) => { const id = path.split("?")[0].split("/")[1]; return spaces.find((s) => s.id === id); };

/** Rubriques propres aux objets de l'ordinateur et des ressources : trouvées par la recherche et par leur page. */
const inside: Node[] = [
  n("i-projets", "Projets et chantiers", undefined, [n("ranger", "À ranger", "/ranger", undefined, "trier sessions dépôts dossiers"), n("git", "Dépôts Git", "/git"), n("git-wt", "Copies de travail", "/git?vue=worktrees", undefined, "worktrees branches"), n("git-mod", "Modifications en cours", "/git?vue=modifications", undefined, "diff"), n("tests", "Tests et compilations", "/tests"), n("tests-ko", "Tests en échec", "/tests?vue=echecs", undefined, "régressions")]),
  n("i-agents", "Agents", undefined, [n("activite", "Activité", "/activite", undefined, "historique général"), n("discussion", "Demander à Obsidia", "/discussion", undefined, "assistant conversation question")]),
  n("i-ordi", "Explorateur", undefined, [["personnel", "Dossier personnel"], ["documents", "Documents"], ["telechargements", "Téléchargements"], ["images", "Images"], ["videos", "Vidéos"], ["musique", "Musique"]].map(([k, l]) => n(`f-${k}`, l, `/fichiers?lieu=${k}`)).concat([n("f-arch", "Archives compressées", "/fichiers?genre=archive"), n("corbeille", "Corbeille", "/corbeille"), n("favoris", "Favoris", "/favoris"), n("tags", "Étiquettes", "/tags"), n("empl", "Emplacements locaux", "/emplacements"), n("empld", "Emplacements distants", "/emplacements?vue=distants"), n("transf", "Transformations", "/transformations")])),
  n("i-res", "Ressources", undefined, [["application", "Applications"], ["agent", "Agents externes"], ["model_remote", "Fournisseurs IA"], ["model_local", "Modèles locaux"], ["mcp", "Serveurs MCP"], ["api", "API"], ["cli", "Outils en ligne de commande"], ["skill", "Skills"], ["hook", "Hooks"], ["runtime", "Environnements d’exécution"], ["connexion", "Connexions et identifiants"]].map(([k, l]) => n(`r-${k}`, l, `/ressources?famille=${k}`)).concat([n("r-gest", "Gestionnaire de connexions", "/ressources/connexions", undefined, "connecteurs github oauth"), n("coffre", "Coffre", "/coffre", undefined, "secrets")])),
  n("i-mach", "Machines", undefined, [n("m-loc", "Machine locale", "/infra/locale"), n("m-dist", "Machines distantes", "/infra/machines?vue=distantes"), n("m-app", "Appareils", "/infra/machines"), n("m-srv", "Serveurs", "/infra/serveurs"), n("m-res", "Réseau", "/infra/reseau"), n("m-ssh", "SSH", "/infra/ssh"), n("m-vpn", "VPN", "/infra/vpn"), n("m-svc", "Services", "/infra/services"), n("m-doc", "Docker et conteneurs", "/infra/docker"), n("m-vm", "Machines virtuelles", "/infra/vms"), n("s-perf", "Performances", "/systeme/performances"), n("s-prog", "Programmes", "/systeme/programmes"), n("s-proc", "Processus Windows", "/systeme/processus"), n("s-maj", "Mises à jour", "/systeme/mises-a-jour"), n("s-sto", "Stockage", "/systeme/stockage"), n("s-esp", "Libérer de l’espace", "/systeme/espace"), n("s-sauv", "Maintenance et sauvegardes", "/systeme/sauvegardes")]),
];
/** Tout ce qui s'ouvre par une adresse, pour la recherche, le fil d'Ariane et les titres d'onglets. */
export const founderTree: Node[] = [
  ...founderGroups.filter((g) => g.label !== "").map((g) => n(`g-${g.label}`, g.label, undefined, g.items.map((i) => n(i.id, i.label, i.to)))), n("parametres", "Paramètres", "/preferences"),
  ...spaces.map((s) => n(`sp-${s.id}`, s.title, undefined, s.groups.flatMap((g) => g.items.filter((i) => i.to !== s.home)))), ...inside,
];

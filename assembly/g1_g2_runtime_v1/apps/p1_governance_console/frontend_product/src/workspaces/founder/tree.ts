import type { Node } from "../tree";

const n = (id: string, label: string, to?: string, children?: Node[], hint?: string): Node => ({ id, label, to, children, hint });

/** Navigation principale. Chaque organe d'Obsidia et P1 possèdent leur navigation interne : `spaceOf` dit à quel espace appartient une adresse. */
const SPACE = /^$/;
export type Entry = { id: string; label: string; to: string; own: RegExp; sub?: Entry[] };
export const founderGroups: Array<{ label: string; items: Entry[] }> = [
  { label: "Espace de travail", items: [
    { id: "accueil", label: "Accueil", to: "/accueil", own: /^\/accueil/ },
    { id: "agents", label: "Au travail", to: "/travail", own: /^\/(travail|session|activite|assistants|relais)(\/|$)/ },
    { id: "projets", label: "Projets et chantiers", to: "/projets", own: /^\/(projets|projet|carte|chantier|ranger|git|tests)(\/|$)/ },
    { id: "traiter", label: "À traiter", to: "/a-traiter", own: /^\/a-traiter/ },
  ] },
  { label: "Mon ordinateur", items: [
    { id: "ordinateur", label: "Explorateur", to: "/fichiers", own: /^\/(fichiers?|corbeille|emplacements|transformations|favoris|tags)$/ },
    { id: "terminaux", label: "Terminaux", to: "/terminaux", own: /^\/(terminaux|session\/obsidia)/ },
    { id: "ressources", label: "Ressources", to: "/ressources", own: /^\/(ressources?|coffre)(\/|$)/ },
    { id: "machines", label: "Machines", to: "/machines", own: /^\/(machines|infra|systeme)(\/|$)/ },
  ] },
  { label: "Obsidia", items: [
    { id: "obsidia", label: "Obsidia", to: "/stack/utiliser", own: SPACE, sub: [
      { id: "brody", label: "Intelligence, Brody", to: "/stack/organe/brody", own: SPACE },
      { id: "memoire", label: "Mémoire", to: "/stack/organe/memoire", own: SPACE },
      { id: "education", label: "Éducation", to: "/stack/organe/education", own: SPACE },
      { id: "construction", label: "Construction, Obsidure", to: "/stack/organe/construction", own: SPACE },
      { id: "architecture", label: "Architecture", to: "/stack", own: SPACE },
      { id: "recherche", label: "Recherche et preuves", to: "/stack/organe/recherche", own: SPACE },
    ] },
    { id: "p1", label: "Gouvernance", to: "/p1", own: SPACE },
    { id: "convergence", label: "Convergence native", to: "/stack/convergence", own: /^\/stack\/convergence/ },
    { id: "patrimoine", label: "Patrimoine", to: "/patrimoine", own: SPACE },
  ] },
  { label: "", items: [{ id: "parametres", label: "Paramètres", to: "/preferences", own: /^\/preferences/ }] },
];
export const founderNav: Entry[] = founderGroups.flatMap((g) => g.items.flatMap((i) => [i, ...(i.sub || [])]));
export const navOf = (path: string) => founderNav.find((e) => ["terminaux", "convergence"].includes(e.id) && e.own.test(path))?.id || spaceOf(path)?.id || founderNav.find((e) => e.own.test(path.split("?")[0]))?.id || "";

/** Espaces à navigation interne. On reste dans l'espace tant qu'on n'ouvre pas un objet qui appartient à un autre. */
export type Space = { id: string; title: string; home: string; groups: Array<{ label: string; items: Node[]; also?: Node[] }> };
export const spaces: Space[] = [
  { id: "obsidia", title: "Obsidia", home: "/stack/utiliser", groups: [
    { label: "", items: [n("us-vue", "Tous les organes", "/stack/utiliser", undefined, "utiliser organes brody obsidure sigma mémoire services catalogue")] },
    { label: "Utiliser", items: [n("us-tra", "Transformer un texte", "/stack/utiliser/translator", undefined, "translator traducteur json python html sql"), n("us-rev", "Aller-retour et restauration", "/stack/utiliser/reverse", undefined, "reverse"), n("us-uwg", "Chercher dans le graphe", "/stack/utiliser/uwg", undefined, "uwg universal world graph"), n("us-jar", "Classer une demande", "/stack/utiliser/jarvis", undefined, "jarvis jarjar"), n("us-pre", "Sceller et contrôler", "/stack/utiliser/preuves", undefined, "merkle provenance lean")], also: [n("u1", "Brody", "/stack/brody"), n("u2", "Obsidure", "/stack/obsidure"), n("u3", "Sigma", "/stack/sigma"), n("u4", "Mémoire", "/stack/memoire")] },
  ] },
  { id: "brody", title: "Intelligence, Brody", home: "/stack/organe/brody", groups: [
    { label: "", items: [n("br-vue", "Vue d’ensemble", "/stack/organe/brody"), n("st-brody", "Dialogue", "/stack/brody", undefined, "conversation atelier brody interaction")] },
    { label: "Cognition, raisonnement et sens", items: [n("st-int", "Modules cognitifs", "/stack/intelligence", undefined, "intelligence cognition continuum ghostlogic era"), n("br-cog", "Cognition", "/stack/moteur/cognition", undefined, "raisonnement contexte"), n("br-sens", "Sens", "/stack/moteur/sens", undefined, "intention sémantique"), n("br-app", "Apprentissage", "/stack/moteur/apprentissage")] },
    { label: "Langage et traducteur universel", items: [n("br-ling", "Linguistique", "/stack/moteur/linguistique", undefined, "langue symbolisme"), n("st-tra", "Traducteur universel", "/stack/moteur/translator", undefined, "translator traduire langage domaine"), n("st-rev", "Reverse", "/stack/moteur/reverse", undefined, "remonter structure")] },
    { label: "Arbres cognitifs", items: [n("st-arb", "34 arbres", "/stack/arbres", undefined, "tree34 cognition familles")], also: [n("x1", "Mémoire", "/stack/memoire"), n("x2", "Capacités natives", "/stack/capacites")] },
  ] },
  { id: "memoire", title: "Mémoire et connaissances", home: "/stack/organe/memoire", groups: [
    { label: "", items: [n("me-vue", "Vue d’ensemble", "/stack/organe/memoire"), n("st-mem", "Mémoire native", "/stack/memoire", undefined, "continuité fractale épisodique sémantique procédurielle oubli"), n("st-uwg", "Universal World Graph", "/stack/graphe", undefined, "graphe universel UWG"), n("st-con", "Sources et relations", "/stack/connaissance", undefined, "connaissance oracles graphe représentations"), n("pa-cor", "Corpus", "/patrimoine/corpus", undefined, "documents")], also: [n("x3", "34 arbres cognitifs", "/stack/arbres")] },
  ] },
  { id: "education", title: "Éducation", home: "/stack/organe/education", groups: [
    { label: "", items: [n("ed-vue", "Vue d’ensemble", "/stack/organe/education"), n("ed-wp", "World Physique", "/stack/projet/world-physique", undefined, "physique éducation monde"), n("ed-wi", "World Images", "/stack/projet/world-images", undefined, "word images apprentissage visuel"), n("ed-ox", "Oxygène", "/stack/projet/oxygene", undefined, "oxygen apprentissage continu"), n("pa-mon", "Mondes et simulations", "/patrimoine/mondes", undefined, "simulations")], also: [n("x4", "Moteur d’apprentissage", "/stack/moteur/apprentissage")] },
  ] },
  { id: "construction", title: "Construction, Obsidure", home: "/stack/organe/construction", groups: [
    { label: "", items: [n("co-vue", "Vue d’ensemble", "/stack/organe/construction"), n("st-obs", "Obsidure", "/stack/obsidure", undefined, "atelier réparer code"), n("st-cons", "Laboratoire", "/stack/construire", undefined, "construire traduire tests"), n("co-bui", "Builder Engine", "/stack/projet/builder", undefined, "bâtir intégrer")] },
    { label: "Capacités et qualification", items: [n("st-cap", "Capacités natives", "/stack/capacites", undefined, "CAP fonctions registres"), n("st-etat", "États de raccordement", "/stack/etats", undefined, "raccordé candidat testé"), n("pa-can", "Capacités candidates", "/patrimoine/candidates"), n("co-pil", "Capability Pilot", "/stack/projet/capability-pilot", undefined, "4491 campagne")], also: [n("x5", "Construire et réparer dans P1", "/p1/construire")] },
  ] },
  { id: "architecture", title: "Architecture", home: "/stack", groups: [
    { label: "", items: [n("st-vue", "Vue d’ensemble", "/stack", undefined, "stack"), n("st-vis", "Vision", "/stack/vision", undefined, "oxygen fondatrice conscience identité sao droit de dire non"), n("st-kx", "KX108", "/stack/kx108", undefined, "autorité décision noyau"), n("st-os", "Couches OS0–OS4", "/stack/couches", undefined, "os0 os1 os2 os3 os4")] },
    { label: "Sigma, routeurs et organes", items: [n("st-sig", "Sigma", "/stack/sigma", undefined, "avis consultatif"), n("ar-rou", "Router", "/stack/projet/router", undefined, "routeur circulation capacités"), n("st-org", "Moteurs et composants", "/stack/organes", undefined, "moteurs natifs"), n("st-archi", "Architecture native", "/stack/architecture", undefined, "couches trajet étapes"), n("st-rel", "Relations de l’architecture", "/stack/relations", undefined, "dépendances git")] },
    { label: "Registre et patrimoine", items: [], also: [n("x12", "Patrimoine", "/patrimoine")] },
  ] },
  { id: "convergence", title: "Convergence native", home: "/stack/convergence", groups: [
    { label: "", items: [n("cv-vue", "Entre les organes", "/stack/convergence", undefined, "composition raccordement"), n("cv-mat", "Matrice des capacités", "/stack/convergence/matrice", undefined, "organe composant source runtime adaptateur test preuve limitation"), n("cv-rel", "Relations", "/stack/convergence/relations", undefined, "provenance"), n("cv-pre", "Constats et essais", "/stack/convergence/preuves", undefined, "verdict socle composition")], also: [n("x13", "Chantiers techniques de P1", "/p1/convergence"), n("x14", "Services de cet ordinateur", "/stack/utiliser?niveau=architecture")] },
  ] },
  { id: "patrimoine", title: "Patrimoine", home: "/patrimoine", groups: [
    { label: "", items: [n("pa-vue", "Vue d’ensemble", "/patrimoine", undefined, "patrimoine"), n("pa-bib", "Bibliothèque", "/patrimoine/bibliotheque", undefined, "documents rapports contrats décisions preuves tests livraisons campagnes cartographies fondateurs"), n("pa-src", "Sources et dépôts", "/patrimoine/sources"), n("pa-arc", "Archives", "/patrimoine/archives"), n("pa-tra", "Travaux historiques", "/patrimoine/travaux", undefined, "campagnes réunification"), n("pa-reu", "Réunifications", "/patrimoine/reunifications", undefined, "conservation matrice"), n("pa-non", "Composants non intégrés", "/patrimoine/composants", undefined, "jarvis jarjar"), n("pa-int", "Interfaces historiques", "/patrimoine/interfaces", undefined, "V1 V12 console surfaces"), n("pa-dem", "Démonstrateurs", "/patrimoine/demonstrateurs", undefined, "jarjar démonstration")] },
  ] },
  { id: "recherche", title: "Recherche et preuves", home: "/stack/organe/recherche", groups: [
    { label: "", items: [n("re-vue", "Vue d’ensemble", "/stack/organe/recherche"), n("pa-sci", "Campagnes scientifiques", "/patrimoine/scientifique", undefined, "patrimoine scientifique modèles observations"), n("pa-math", "Mathématiques et Lean", "/patrimoine/mathematiques", undefined, "théorèmes axiomes calcul symbolique"), n("re-mil", "Problèmes du millénaire", "/stack/projet/millenaire", undefined, "riemann poincaré navier-stokes avdr"), n("pa-pre", "Preuves du noyau", "/patrimoine/preuves", undefined, "démonstrations validations"), n("re-pub", "Publications", "/stack/projet/preuves", undefined, "obsidia-preuves portail")], also: [n("x6", "Preuves et reçus de P1", "/p1/historique")] },
  ] },
  { id: "p1", title: "P1 Gouvernance", home: "/p1", groups: [
    { label: "", items: [n("p1-vue", "Accueil et guidage", "/p1")] },
    { label: "Missions", items: [n("p1-mis", "Missions", "/p1/missions", undefined, "command center contrats checkpoints skills passeport handoff"), n("p1-man", "Mandats et délégations", "/p1/mandats", undefined, "pilotage rôles acteurs habilitations casquettes")] },
    { label: "Processus", items: [n("p1-pro", "Processus", "/p1/processus", undefined, "workflows"), n("p1-ass", "Assistants métier", "/p1/assistants", undefined, "agents IA")] },
    { label: "Capacités et outils", items: [n("p1-cap", "Ce que P1 sait faire", "/p1/capacites", undefined, "fonctionnalités parcours guidés socle natif adresses adaptateurs dispositions"), n("p1-nat", "Commandes natives", "/p1/natif", undefined, "CLI terminal laboratoire exécutions zones admin"), n("p1-fon", "État des fonctions", "/p1/fonctions", undefined, "qualification capacités P1")], also: [n("x7", "Traducteur universel", "/stack/moteur/translator"), n("x8", "Connexions", "/ressources/connexions")] },
    { label: "Gouvernance des opérations", items: [n("p1-cha", "Chaîne native", "/p1/chaine", undefined, "PRE POST Binder EAH C132 HOLD blocage préconditions"), n("p1-op", "Contrôler une opération", "/p1/operation", undefined, "admissibilité contrôle natif"), n("p1-app", "Approbations", "/p1/approbations", undefined, "mes approbations"), n("p1-dec", "Décisions", "/p1/decisions", undefined, "autorité"), n("p1-exe", "Exécution gouvernée", "/p1/execution", undefined, "governed"), n("p1-con", "Constitution", "/p1/constitution", undefined, "dispositions applicabilité")], also: [n("x9", "KX108", "/stack/kx108"), n("x10", "Sigma", "/stack/sigma")] },
    { label: "Optimisation et réparation", items: [n("p1-opt", "Améliorer un fonctionnement", "/p1/optimiser", undefined, "optimiser améliorer"), n("p1-bat", "Construire et réparer", "/p1/construire", undefined, "build laboratoire contrat ingénierie"), n("p1-con2", "Chantiers techniques", "/p1/convergence", undefined, "chantiers techniques piloter")], also: [n("x11", "Obsidure", "/stack/obsidure")] },
    { label: "Qualification, preuves et reçus", items: [n("p1-his", "Historique et preuves", "/p1/historique", undefined, "reçus audit relecture"), n("p1-qua", "Centre de qualification", "/p1/qualification", undefined, "freeze blocages manifestes traçabilité"), n("p1-reg", "Registres", "/p1/registres", undefined, "campagnes administration interfaces exceptions validations")] },
    { label: "Configuration et administration", items: [n("p1-org", "Organisation", "/p1/organisation", undefined, "organigramme fiches services personnes"), n("p1-sec", "Sécurité et sauvegardes", "/p1/securite")] },
  ] },
];
const own: Record<string, string> = { "/p1/organigramme": "/p1/organisation", "/p1/applicabilite": "/p1/constitution" };
const homes = spaces.flatMap((s) => s.groups.flatMap((g) => g.items.map((i) => ({ s, to: i.to! })))).sort((a, b) => b.to.length - a.to.length);
/** Rubrique la plus précise pour une adresse. Un projet sans rubrique propre s'ouvre dans la carte des projets. */
const hit = (path: string) => { const p = path.split("?")[0]; const k = p.startsWith("/p1/fiches") ? "/p1/organisation" : p.startsWith("/patrimoine/ouvrir") ? "/patrimoine/interfaces" : own[p] || p; return /^\/(stack|patrimoine|p1)(\/|$)/.test(k) ? homes.find((h) => k === h.to || k.startsWith(`${h.to}/`)) : undefined; };
export const spaceOf = (path: string) => hit(path)?.s;
export const itemOf = (path: string) => hit(path)?.to;

/** Rubriques propres aux objets de l'ordinateur et des ressources : trouvées par la recherche et par leur page. */
const inside: Node[] = [
  n("i-projets", "Projets et chantiers", undefined, [n("ch-miens", "Mes chantiers", "/projets?vue=chantiers"), n("ch-rel", "Relations entre projets", "/projets?vue=relations", undefined, "matrice dépendances"), n("ch-inc", "Rattachements à confirmer", "/projets?vue=incertains", undefined, "incertains non vérifiés"), n("ch-mac", "Relevés des machines", "/projets?vue=machines", undefined, "pc fixe portable"), n("ranger", "À ranger", "/ranger", undefined, "trier sessions dépôts dossiers"), n("git", "Dépôts Git", "/git"), n("git-wt", "Copies de travail", "/git?vue=worktrees", undefined, "worktrees branches"), n("git-mod", "Modifications en cours", "/git?vue=modifications", undefined, "diff"), n("tests", "Tests et compilations", "/tests"), n("tests-ko", "Tests en échec", "/tests?vue=echecs", undefined, "régressions")]),
  n("i-agents", "Agents", undefined, [n("ia", "Assistants", "/assistants", undefined, "claude codex agy ia"), n("ia-mod", "Modèles locaux", "/assistants?vue=modeles", undefined, "ollama qwen"), n("ia-quo", "Limites et quotas", "/assistants?vue=quotas"), n("ia-rel", "Relais entre assistants", "/assistants?vue=relais"), n("activite", "Activité", "/activite", undefined, "historique général"), n("discussion", "Demander à Obsidia", "/discussion", undefined, "assistant conversation question")]),
  n("i-ordi", "Explorateur", undefined, [["personnel", "Dossier personnel"], ["documents", "Documents"], ["telechargements", "Téléchargements"], ["images", "Images"], ["videos", "Vidéos"], ["musique", "Musique"]].map(([k, l]) => n(`f-${k}`, l, `/fichiers?lieu=${k}`)).concat([n("f-arch", "Archives compressées", "/fichiers?genre=archive"), n("corbeille", "Corbeille", "/corbeille"), n("favoris", "Favoris", "/favoris"), n("tags", "Étiquettes", "/tags"), n("empl", "Emplacements locaux", "/emplacements"), n("empld", "Emplacements distants", "/emplacements?vue=distants"), n("transf", "Transformations", "/transformations")])),
  n("i-res", "Ressources", undefined, [["application", "Applications"], ["agent", "Agents externes"], ["model_remote", "Fournisseurs IA"], ["model_local", "Modèles locaux"], ["mcp", "Serveurs MCP"], ["api", "API"], ["cli", "Outils en ligne de commande"], ["skill", "Skills"], ["hook", "Hooks"], ["runtime", "Environnements d’exécution"], ["connexion", "Connexions et identifiants"]].map(([k, l]) => n(`r-${k}`, l, `/ressources?famille=${k}`)).concat([n("r-gest", "Gestionnaire de connexions", "/ressources/connexions", undefined, "connecteurs github oauth"), n("coffre", "Coffre", "/coffre", undefined, "secrets")])),
  n("i-mach", "Machines", undefined, [n("m-loc", "Machine locale", "/infra/locale"), n("m-dist", "Machines distantes", "/infra/machines?vue=distantes"), n("m-app", "Appareils", "/infra/machines"), n("m-srv", "Serveurs", "/infra/serveurs"), n("m-res", "Réseau", "/infra/reseau"), n("m-ssh", "SSH", "/infra/ssh"), n("m-vpn", "VPN", "/infra/vpn"), n("m-svc", "Services", "/infra/services"), n("m-doc", "Docker et conteneurs", "/infra/docker"), n("m-vm", "Machines virtuelles", "/infra/vms"), n("s-perf", "Performances", "/systeme/performances"), n("s-prog", "Programmes", "/systeme/programmes"), n("s-proc", "Processus Windows", "/systeme/processus"), n("s-maj", "Mises à jour", "/systeme/mises-a-jour"), n("s-sto", "Stockage", "/systeme/stockage"), n("s-esp", "Libérer de l’espace", "/systeme/espace"), n("s-sauv", "Maintenance et sauvegardes", "/systeme/sauvegardes")]),
];
/** Tout ce qui s'ouvre par une adresse, pour la recherche, le fil d'Ariane et les titres d'onglets. */
export const founderTree: Node[] = [
  ...founderGroups.filter((g) => g.label !== "").map((g) => n(`g-${g.label}`, g.label, undefined, g.items.flatMap((i) => [i, ...(i.sub || [])]).map((i) => n(i.id, i.label, i.to)))), n("parametres", "Paramètres", "/preferences"),
  ...spaces.map((s) => n(`sp-${s.id}`, s.title, undefined, s.groups.flatMap((g) => g.items.filter((i) => i.to !== s.home)))), ...inside,
];

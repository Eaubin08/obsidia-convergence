// Parcours écrits à la main : fonctionnent sans modèle. Chaque étape peut renvoyer vers une page.
export type GuideStep = { text: string; to?: string; linkLabel?: string };
export type Guide = { id: string; title: string; founderOnly?: boolean; steps: GuideStep[]; note?: string };

export const GUIDES: Guide[] = [
  { id: "github", title: "Je veux connecter GitHub", steps: [
    { text: "Ouvrez Mes outils (menu de gauche) puis GitHub.", to: "/connections", linkLabel: "Aller à Mes outils" },
    { text: "Cliquez sur le bouton qui ouvre GitHub avec les bonnes options (lecture seule). Créez le jeton." },
    { text: "Copiez le jeton et collez-le dans Obsidia. Il est chiffré sur ce PC et jamais réaffiché." },
    { text: "Choisissez ce que vous voulez faire : voir vos dépôts ou lire un fichier." },
  ] },
  { id: "github-prives", title: "Mon jeton ne voit pas mes dépôts privés", steps: [
    { text: "Sur GitHub : Settings, Developer settings, Fine-grained tokens, puis votre jeton." },
    { text: "Dans « Repository access », choisissez « All repositories », puis enregistrez." },
    { text: "Revenez dans Mes outils, ouvrez GitHub et cliquez sur « Actualiser ». Pas besoin de recoller le jeton.", to: "/connections", linkLabel: "Aller à Mes outils" },
    { text: "Chaque espace (Client, Fondateur) a son propre jeton : faites-le dans l’espace concerné." },
  ] },
  { id: "gmail", title: "Je veux connecter Gmail", steps: [
    { text: "Ouvrez Mes outils puis Gmail et suivez l’assistant en 3 étapes.", to: "/connections", linkLabel: "Aller à Mes outils" },
    { text: "Votre compte doit être « utilisateur test » dans Google Cloud, sinon Google répond 403 access_denied." },
    { text: "Suivez la page de Google, puis revenez dans Obsidia." },
  ], note: "Gmail est en lecture seule : Obsidia compte les messages, il ne garde ni objet ni expéditeur." },
  { id: "processus", title: "Je veux créer et lancer un processus", steps: [
    { text: "Ouvrez Mes processus et créez-en un nouveau.", to: "/workflows", linkLabel: "Aller à Mes processus" },
    { text: "Ajoutez des étapes, par exemple « Lister mes dépôts GitHub »." },
    { text: "Enregistrez, puis cliquez sur « Lancer ». Le résultat s’affiche étape par étape." },
  ], note: "Le lancement est en lecture seule : rien n’est modifié chez GitHub ou Gmail." },
  { id: "assistant", title: "Je veux créer un assistant", steps: [
    { text: "Ouvrez Mes assistants et cliquez sur « Créer » sous un modèle prêt à l’emploi.", to: "/agents", linkLabel: "Aller à Assistants" },
    { text: "La fenêtre « Gérer » s’ouvre toute seule." },
    { text: "Cochez les outils qu’il a le droit d’utiliser. Sans coche, il n’a aucun accès. Enregistrez." },
    { text: "Dans Mes processus, attribuez-le à une étape : c’est là qu’il travaille.", to: "/workflows", linkLabel: "Aller à Mes processus" },
  ] },
  { id: "mission", title: "Je veux confier un travail à une IA", founderOnly: true, steps: [
    { text: "Ouvrez Travailler avec une IA, onglet Missions, et décrivez le travail voulu.", to: "/projects", linkLabel: "Aller à Missions" },
    { text: "Copiez la consigne préparée par Obsidia." },
    { text: "Donnez-la à l’IA (Codex, Claude…) dans son propre outil. Obsidia ne la pilote pas." },
    { text: "Collez la réponse de l’IA dans Obsidia et lisez le contrôle." },
  ], note: "Le contrôle n’est pas une validation : la décision finale appartient à KX108." },
  { id: "approuver", title: "Je veux approuver quelque chose", founderOnly: true, steps: [
    { text: "Ouvrez Travailler avec une IA, onglet Approbations. Déclarez-vous Fondateur si ce n’est pas fait.", to: "/approvals", linkLabel: "Aller à Approbations" },
    { text: "Créez une demande : une phrase qui dit ce que vous approuvez." },
    { text: "Double-cliquez sur scripts\\OBSIDIA_TERMINAL.cmd pour ouvrir le terminal." },
    { text: "Tapez la commande affichée sous la demande (obsidia approuver APR-…), puis retapez le code demandé." },
  ], note: "Aucun mot de passe n’est demandé. Ce n’est pas une signature : cela n’autorise rien, KX108 décide." },
  { id: "sauvegarde", title: "Je veux sauvegarder mes données", founderOnly: true, steps: [
    { text: "Ouvrez Machines, Sauvegardes.", to: "/systeme/sauvegardes", linkLabel: "Aller aux sauvegardes" },
    { text: "Exportez le fichier. Il ne contient aucun secret ni connexion." },
    { text: "Pour restaurer : choisissez le fichier et confirmez explicitement." },
  ] },
  { id: "hold", title: "Pourquoi tout répond « HOLD » ?", steps: [
    { text: "HOLD veut dire « pas encore ». Ce n’est pas une panne." },
    { text: "Dans cette version, l’exécution réelle n’est pas libérée : le noyau KX108, seule autorité, répond HOLD par défaut." },
    { text: "Vous pouvez le constater dans Décisions.", to: "/client/decisions", linkLabel: "Aller à Décisions" },
  ] },
];

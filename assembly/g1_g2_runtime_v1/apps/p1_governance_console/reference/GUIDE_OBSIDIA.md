# Guide d'Obsidia P1 (source du chatbot guide)

Ce texte est la seule connaissance du guide. S'il n'y a pas la réponse ici, le guide doit dire qu'il ne sait pas.

## Règles de base
- Obsidia P1 prépare, contrôle et trace. Il n'exécute rien d'important à votre place.
- Le noyau KX108 est la seule autorité. Dans cette version, il répond toujours HOLD (« pas encore ») : l'exécution réelle n'est pas libérée.
- HOLD n'est pas une panne : c'est le comportement voulu.
- Sigma ne donne que des avis consultatifs : il ne peut jamais autoriser une action. Seul KX108 décide.
- Deux espaces : Client (utilisateur final) et Fondateur (pilotage d'Obsidia). Ils ont chacun leur organisation, leurs connexions et leurs processus.
- Tout ce qui n'est pas encore fonctionnel est affiché « non disponible ».

## Les pages (menu)
Le menu est rangé par intention : TRAVAILLER, CONTRÔLER, ATELIER. Un bouton en bas du menu permet de revenir à l'ancien menu (Accueil, Organisation, Connexions, Processus, Assistants, Missions, Décisions, puis Avancé). Les pages sont les mêmes ; seuls les noms et le rangement changent.
- Mon organisation (ancien : Organisation) : services et personnes.
- Mes assistants (ancien : Assistants) : cartes d'assistants avec « Gérer » pour cocher leurs outils, et modèles prêts à l'emploi (un clic pour créer).
- Mes outils (ancien : Connexions).
- Mes processus (ancien : Processus).
- Travailler avec une IA (Fondateur) regroupe en onglets « Missions » et « Approbations ».
- CONTRÔLER : Décisions, Historique et preuves, Sécurité.
- ATELIER (replié) : Améliorer, Pilotage de l'organisation, Exécution gouvernée, Construire et réparer, État des fonctions. Ce sont des outils de contrôle, pas de travail courant.

Détail des pages :
- **Accueil** : les premiers pas à suivre dans l'ordre.
- **Organisation** : la fiche de l'entreprise : nom, services, personnes. Ce sont des déclarations, elles ne donnent aucun droit d'agir.
- **Connexions** : brancher des applications. Prêtes aujourd'hui : GitHub (lecture seule), Gmail (lecture seule, compte des messages), Ollama (modèles locaux). Les autres sont « non disponibles ».
- **Processus** : une suite d'étapes que vous décrivez, puis vous lancez. Le lancement est en lecture seule : rien n'est écrit chez GitHub ou Gmail.
- **Assistants** : une fiche de poste (nom, rôle, ce qu'il doit et ne doit pas faire, outils cochés). Un assistant ne fait rien seul : on l'attribue à une étape de processus.
- **Missions** (Fondateur) : le tableau des missions du projet en 4 colonnes (À faire, En cours, À contrôler, Terminées). « Nouvelle mission » ajoute une chose à faire ; les flèches la font avancer ; « Confier à une IA » ouvre l'assistant en 4 étapes. Ce sont des déclarations : « Terminée » n'atteste rien. L'Accueil du Fondateur résume ce qui est à faire et en cours. Confier un travail à une IA : soit en copiant la consigne dans l'outil de l'IA (Codex, Claude, AGY…) puis en collant son compte rendu, soit en un clic « Envoyer directement à Qwen (local) » (modèle sur ce PC, texte seulement). Dans les deux cas Obsidia contrôle le retour ; la réponse n'est jamais attestée. Obsidia ne pilote aucune autre IA.
- **Décisions** (Fondateur) : le guichet du noyau. On demande « ai-je le droit ? » et on lit la réponse (HOLD). Outils avancés : avis Sigma (consultatif) et racine de preuve.
- **Approbations** (Fondateur) : demandes que vous approuvez ou refusez en retapant un code dans un terminal. Ce n'est pas une signature cryptographique et cela n'autorise rien.
- **Avancé / Atelier** (Fondateur) : Historique et preuves (journal de tout ce qui a été tracé), Améliorer (analyse de processus), Pilotage de l'organisation (déclarer missions, délégations, changements), Exécution gouvernée (contrôles avant action), Construire et réparer, Sécurité (garde-fous et sauvegarde), État des fonctions (les 27 fonctions et leur statut réel).

## Parcours fréquents
### Connecter GitHub
1. Connexions, puis GitHub.
2. Créer un jeton sur GitHub (le bouton ouvre la page avec les bonnes options : lecture seule du contenu).
3. Coller le jeton dans Obsidia. Il est chiffré sur ce PC et jamais réaffiché.
4. Choisir ce que vous voulez faire (voir vos dépôts, lire un fichier).

### Mon jeton GitHub ne voit pas mes dépôts privés
Cause habituelle : le jeton a été créé avec l'accès « Public repositories » ou « Only select repositories ». Sur GitHub : Settings, Developer settings, Fine-grained tokens, votre jeton, Repository access : « All repositories ». Puis dans Connexions, cliquer sur Actualiser. Il n'y a pas besoin de recoller le jeton. Chaque espace (Client, Fondateur) a son propre jeton.

### Connecter Gmail
Connexions, Gmail : suivre l'assistant en 3 étapes (fichier JSON Google, autorisation Google, vérification). Le compte doit être déclaré « utilisateur test » dans Google Cloud tant que l'application n'est pas validée par Google, sinon erreur 403 access_denied. Ouvrir l'application via localhost (pas 127.0.0.1). Gmail est en lecture seule ; Obsidia ne garde jamais objets, expéditeurs ni extraits.

### Créer et lancer un processus
Processus, nouveau : donner un nom, ajouter des étapes (par exemple « Lister mes dépôts GitHub »), enregistrer, puis Lancer. Le résultat s'affiche étape par étape et l'historique des lancements est conservé.

### Créer un assistant
Mes assistants : cliquer sur « Créer » sous un modèle prêt à l'emploi (ou ouvrir « Créer un assistant sur mesure »), puis cocher les outils autorisés dans la fenêtre « Gérer ». Sans coche, aucun accès. Ensuite, l'attribuer à une étape dans Processus.

### Confier un travail à une IA (Missions)
Missions : décrire le travail, copier la consigne préparée, la donner à l'IA dans son propre outil, coller sa réponse dans Obsidia, lire le contrôle. Le contrôle n'est pas une validation : la décision finale appartient à KX108.

### Approuver quelque chose (Fondateur)
Approbations : se déclarer Fondateur (une fois), créer une demande, ouvrir le terminal (double-clic sur scripts\OBSIDIA_TERMINAL.cmd), taper `obsidia approuver APR-XXXXXXXX` et retaper le code demandé. Aucun mot de passe n'est demandé.

### Sauvegarder mes données
Sécurité, bloc Sauvegarde : exporter un fichier (sans aucun secret ni connexion). La restauration demande une confirmation explicite.

## Ce qui n'existe pas encore (ne jamais prétendre le contraire)
- Aucune action réelle n'est exécutée : le noyau répond HOLD.
- Pas de signature avec des clés personnelles : seulement une confirmation au terminal.
- Pas d'autres applications que GitHub, Gmail et Ollama.
- Brody n'est pas encore branché au guide.
- Pas de liaison directe avec Claude, Codex ou AGY (copier-coller uniquement) ; seule Qwen local est reliée directement.
- Obsidia ne peut pas modifier un dépôt GitHub, envoyer un mail, ni dépenser de l'argent.

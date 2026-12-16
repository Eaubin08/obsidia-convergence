# OBSIDIA — P1
## Périmètre fonctionnel, commercial et trajectoire d'évolution

**Source d'orientation produit — 9 décembre 2026**

# 1. Les trois niveaux d'évolution du Produit 1

```mermaid
flowchart TD
    A["NIVEAU 1 — PREMIÈRE COMMERCIALISATION<br/>Gouvernance universelle<br/>Diriger et gouverner les infrastructures, logiciels, agents IA et processus métier existants de n'importe quelle entreprise."]
    B["NIVEAU 2 — PREMIÈRE COMMERCIALISATION ET APPROFONDISSEMENT<br/>Optimisation universelle des entreprises<br/>Comprendre le fonctionnement de l'entreprise, identifier ses problèmes et améliorer ses performances humaines, organisationnelles, économiques et techniques."]
    C["NIVEAU 3 — VISION HAUTE ET INDUSTRIALISATION<br/>Autonomie infrastructurelle<br/>Construire, maintenir, réparer et faire évoluer l'ensemble des outils et infrastructures nécessaires à l'entreprise avec la stack native Obsidia."]
    A --> B --> C
```

Ces trois niveaux constituent une continuité fonctionnelle du même produit.

Le premier niveau doit être opérationnel pour la commercialisation initiale. Le deuxième doit également être présent dès cette sortie, avec une profondeur de démonstration progressive. Le troisième constitue la trajectoire d'autonomisation avancée.

---

# 2. Niveau 1 — Gouvernance universelle des infrastructures existantes

## 2.1. Situation de départ d'une entreprise

Une entreprise possède généralement déjà un ensemble de logiciels, de services, de systèmes informatiques et de processus humains.

Elle peut utiliser :

| Famille | Exemples d'infrastructures clientes |
|---|---|
| CRM | Salesforce, HubSpot, Pipedrive, CRM interne |
| ERP | SAP, Odoo, Microsoft Dynamics |
| Comptabilité | Logiciels comptables, facturation, trésorerie |
| E-commerce | Shopify, WooCommerce, sites marchands |
| Marketing | Campagnes publicitaires, emailing, réseaux sociaux |
| Ressources humaines | Gestion des salariés, contrats, planning |
| Gestion de projet | Notion, Jira, Monday, outils internes |
| Automatisation | n8n, Make, scripts et workflows |
| Intelligence artificielle | Agents IA, LLM, assistants spécialisés |
| Développement | GitHub, GitLab, environnements locaux |
| Communication | Messagerie, documents, espaces collaboratifs |
| Infrastructure | Serveurs, bases de données, API et MCP |
| Industrie | Machines, capteurs, systèmes de production |
| Logiciels spécialisés | Applications propres à chaque métier |

Le premier P1 doit permettre de gouverner cet ensemble **sans obliger l'entreprise à remplacer ses outils existants**.

## 2.2. Positionnement d'Obsidia dans l'entreprise

```mermaid
flowchart TD
    A["Entreprise<br/>Direction · salariés · objectifs · besoins · politiques métier"]
    subgraph P["OBSIDIA — P1"]
        direction TB
        T["Compréhension · coordination · gouvernance · décision · exécution"]
        T --- U["Traducteur universel"]
        T --- S["Sigma"]
        T --- K["KX108"]
        T --- O["Obsidure"]
        T --- C["Company Model"]
        T --- R["Preuves et replay"]
    end
    A --> T
    T <--> CRM["CRM externe"]
    T <--> ERP["ERP externe"]
    T <--> CO["Comptabilité"]
    T <--> IA["Agents IA"]
    T <--> AU["n8n / Make"]
    T <--> WEB["Sites internet"]
    T <--> M["Marketing"]
    T <--> RH["Logiciels RH"]
    T <--> DB["Bases de données"]
    T <--> API["API / MCP"]
    T <--> GH["GitHub"]
    T <--> MET["Outils métier"]
```

Obsidia devient une couche transversale de pilotage et de gouvernance de l'infrastructure cliente.

Il ne remplace pas nécessairement les logiciels. Il doit pouvoir les comprendre, les coordonner et mobiliser leurs fonctionnalités dans le cadre des permissions disponibles.

## 2.3. Fonctionnalités concrètes par métier

| Métier ou service | Ce qu'Obsidia doit permettre |
|---|---|
| Direction | Piloter les opérations et définir les objectifs |
| Commerce | Coordonner la prospection, les commandes et le suivi client |
| CRM | Consulter, qualifier et actualiser les informations clients selon les droits |
| Marketing | Préparer, coordonner et gouverner les campagnes |
| Comptabilité | Contrôler les justificatifs, préparer les opérations et détecter les incohérences |
| Ressources humaines | Encadrer les fonctions, affectations, habilitations et workflows |
| Logistique | Suivre les flux, coordonner les opérations et gérer les exceptions |
| Informatique | Gouverner les modifications, accès et déploiements |
| Service client | Coordonner les demandes, réponses, escalades et résolutions |
| Production | Encadrer les opérations, ressources et contraintes métier |
| Administration | Gérer les documents, demandes, autorisations et responsabilités |
| Recherche et développement | Organiser les expériences, méthodes, outils et preuves |

## 2.4. Exemple : exploitation d'un CRM externe

Une entreprise utilise HubSpot ou Salesforce.

Obsidia doit pouvoir exploiter ce CRM pour accompagner un processus commercial.

```mermaid
flowchart TD
    A["1. Expression du besoin<br/>La direction souhaite améliorer le suivi des prospects."]
    B["2. Consultation du CRM<br/>Récupération des informations accessibles et identification des dossiers concernés."]
    C["3. Analyse<br/>Identification des prospects sans suivi, des demandes en attente et des informations manquantes."]
    D["4. Proposition<br/>Préparation d'une liste de relances, d'affectations ou d'actions commerciales."]
    E["5. Gouvernance<br/>Vérification des droits, consentements, politiques et limites."]
    F["6. Exécution autorisée<br/>Mobilisation du CRM, des agents et des outils de communication."]
    G["7. Résultat<br/>Suivi des actions, réponses, erreurs et preuves."]
    A --> B --> C --> D --> E --> F --> G
```

Le CRM reste externe. L'intelligence de coordination et la gouvernance sont apportées par Obsidia.

## 2.5. Exemple : pilotage d'une infrastructure multi-agents

Une entreprise possède plusieurs agents IA spécialisés.

| Agent | Mission |
|---|---|
| Agent commercial | Recherche de prospects |
| Agent marketing | Préparation de contenus |
| Agent administratif | Traitement documentaire |
| Agent financier | Analyse des dépenses |
| Agent développeur | Construction et maintenance |
| Agent de support | Traitement des demandes clients |

Obsidia doit pouvoir sélectionner les agents pertinents, répartir les missions, limiter leurs droits, contrôler leurs interactions, vérifier leurs productions et coordonner leurs résultats.

Un agent peut être techniquement capable d'envoyer un email, de modifier un fichier ou d'effectuer une transaction sans être habilité à le faire dans le contexte considéré.

C'est précisément cette séparation qu'apporte P1.

## 2.6. Socle fonctionnel attendu pour la première sortie

| Fonctionnalité | Périmètre initial |
|---|---|
| Raccordement d'infrastructures | API, MCP, CLI, adaptateurs |
| Gestion des organisations | Structures, fonctions, responsabilités |
| Gestion des utilisateurs | Identités et qualifications |
| Gestion des permissions | Droits contextualisés et délégations |
| Gestion des agents | Missions, capacités et restrictions |
| Gestion des workflows | Coordination des opérations |
| Traduction métier | Conversion vers les contrats universels |
| Évaluation | Analyse consultative par Sigma |
| Décision | Autorité finale KX108 |
| Exécution | Exécuteurs et permissions gouvernées |
| Construction logicielle | Obsidure, périmètre borné |
| Gestion des exceptions | Attentes, refus, reprises |
| Traçabilité | Reçus et preuves |
| Pilotage | Consultation des états et résultats |

---

# 3. Niveau 2 — Intelligence organisationnelle et optimisation universelle

## 3.1. Finalité

Le deuxième niveau ne consiste plus uniquement à gouverner ce que fait l'entreprise.

Il consiste à comprendre **comment l'entreprise fonctionne et comment elle pourrait mieux fonctionner**.

Cette dimension appartient au périmètre initial de P1, même si toutes ses fonctionnalités ne seront pas démontrées avec la même profondeur lors de la première commercialisation.

Obsidia doit progressivement pouvoir examiner une organisation dans son ensemble et identifier les améliorations possibles, indépendamment des logiciels employés.

## 3.2. Représentation du fonctionnement de l'entreprise

```mermaid
flowchart TD
    O(("OBSIDIA<br/>Compréhension<br/>transversale"))
    O --- D["Direction"]
    O --- C["Commerce"]
    O --- M["Marketing"]
    O --- F["Finance"]
    O --- P["Production"]
    O --- L["Logistique"]
    O --- RH["RH"]
    O --- I["Informatique"]
```

*Représentation fonctionnelle cible : comprendre les relations entre les services, les ressources, les processus et leurs conséquences.*

L'intérêt est de ne pas limiter l'optimisation à un logiciel ou à un service isolé.

Une difficulté commerciale peut provenir de la logistique. Une surcharge administrative peut provenir d'une mauvaise organisation des données. Une dépense informatique excessive peut provenir de la multiplication des agents et des logiciels.

Obsidia doit pouvoir établir ces relations lorsqu'elles sont suffisamment documentées.

## 3.3. Les familles d'optimisation

| Famille | Fonctionnalités recherchées |
|---|---|
| Organisationnelle | Détecter les responsabilités mal définies, les doublons et les conflits de fonctionnement |
| Opérationnelle | Réduire les étapes inutiles, les délais et les blocages |
| Commerciale | Améliorer le suivi des clients, les processus de vente et la qualification des demandes |
| Marketing | Comparer les campagnes, identifier les canaux utiles et réduire les dépenses inefficaces |
| Financière | Identifier les coûts évitables, les incohérences et les ressources sous-utilisées |
| Humaine | Réduire les tâches répétitives et améliorer la répartition des missions |
| Logistique | Optimiser les flux, stocks, approvisionnements et déplacements |
| Informatique | Réduire les redondances, les erreurs, les dépendances et la complexité inutile |
| Cognitive | Améliorer la disponibilité, la circulation et l'utilisation des connaissances |
| Algorithmique | Sélectionner les moteurs, agents, modèles et méthodes pertinents |
| Énergétique | Identifier les consommations évitables |
| Environnementale | Réduire les gaspillages et mesurer les conséquences des opérations |
| Stratégique | Comparer les scénarios d'évolution et les choix d'organisation |
| Qualitative | Identifier les erreurs récurrentes et mesurer la qualité des résultats |

## 3.4. Exemples concrets d'optimisation

### Optimisation d'un CRM

L'entreprise possède déjà un CRM performant, mais ses salariés utilisent mal certaines fonctionnalités.

Obsidia peut rechercher les dossiers incomplets, les doublons, les demandes oubliées, les tâches manuelles automatisables et les incohérences entre les informations.

L'objectif n'est pas nécessairement de remplacer le CRM, mais d'améliorer son exploitation.

### Optimisation marketing

Une entreprise utilise plusieurs logiciels et agents pour produire du contenu, gérer ses campagnes et analyser ses résultats.

Obsidia peut coordonner ces outils, comparer leurs productions, identifier les dépenses inutiles, réutiliser les ressources disponibles et proposer une meilleure organisation du processus marketing.

Le système doit mesurer les résultats réellement obtenus, plutôt que supposer qu'une augmentation du volume de contenu constitue une amélioration.

### Optimisation administrative

Une même information est saisie dans plusieurs logiciels par plusieurs salariés.

Obsidia peut identifier cette redondance, proposer une circulation automatisée de l'information, préparer le workflow nécessaire et encadrer sa mise en place.

### Optimisation des agents IA

Une entreprise utilise plusieurs modèles et agents coûteux pour des tâches qui ne nécessitent pas toujours leur niveau de capacité.

Obsidia peut rechercher les possibilités de répartition entre modèles locaux, services distants, moteurs déterministes et outils spécialisés.

L'objectif est d'utiliser la capacité pertinente au moment pertinent, selon le coût, la qualité, les contraintes et la disponibilité.

### Optimisation des logiciels

Une entreprise paie plusieurs abonnements pour des fonctionnalités similaires.

Obsidia peut établir une cartographie fonctionnelle, détecter les recouvrements et proposer une consolidation, une automatisation ou la construction d'une capacité de remplacement.

### Optimisation humaine

Une équipe consacre une partie importante de son temps à des opérations répétitives.

Obsidia doit pouvoir identifier les tâches automatisables et proposer une nouvelle organisation du travail, sans réduire les personnes à un score global de productivité ni décider arbitrairement de leur valeur.

## 3.5. La boucle d'amélioration continue

```mermaid
flowchart TD
    subgraph O["OBSIDIA — Gouvernance · Causalité · Preuves"]
        A["Observer"] --> B["Comprendre"] --> C["Diagnostiquer"] --> D["Proposer"] --> E["Décider"] --> F["Appliquer"] --> G["Mesurer"] --> H["Réexaminer"] --> A
    end
```

L'optimisation devient une boucle permanente permettant de proposer, mesurer et réexaminer les améliorations.

Elle ne doit pas reposer exclusivement sur des estimations génératives.

## 3.6. Les métriques d'amélioration

| Dimension | Exemples de mesures |
|---|---|
| Temps | Durée des tâches, délais de traitement |
| Économie | Coûts, dépenses évitées, valeur produite |
| Qualité | Erreurs, reprises, résultats conformes |
| Ressources | Utilisation des logiciels, machines et capacités |
| Énergie | Consommation par opération |
| Organisation | Blocages, dépendances, doublons |
| Travail humain | Charge répétitive, temps libéré |
| Résilience | Incidents, délais de récupération |
| Gouvernance | Respect des permissions et des politiques |
| Causalité | Relations démontrables entre changements et résultats |

L'entreprise doit pouvoir constater ce qu'Obsidia lui apporte réellement.

L'amélioration économique ne doit pas automatiquement se faire au détriment de la qualité, des salariés, de la sécurité ou de l'environnement.

---

# 4. Niveau 3 — Autonomie infrastructurelle de l'entreprise

## 4.1. Finalité

Dans la vision haute, Obsidia ne se contente plus de gouverner et d'optimiser une infrastructure extérieure.

Il devient capable de construire progressivement les outils dont l'entreprise a besoin.

L'entreprise exprime un besoin métier. La stack Obsidia recherche les capacités disponibles, les assemble, construit les éléments manquants et maintient le système obtenu.

## 4.2. Les solutions constructibles

| Besoin exprimé par l'entreprise | Solution native visée |
|---|---|
| Gérer les clients | CRM personnalisé |
| Vendre sur Internet | Site e-commerce |
| Présenter son activité | Site internet |
| Gérer les ressources | ERP adapté |
| Organiser les salariés | Application RH |
| Suivre les dépenses | Outils financiers et comptables adaptés |
| Gérer les stocks | Logiciel de gestion logistique |
| Produire des contenus | Studio marketing et multimédia |
| Analyser son activité | Tableaux de bord et moteurs analytiques |
| Automatiser ses opérations | Workflows natifs |
| Traiter des documents | Moteurs documentaires |
| Disposer d'assistants spécialisés | Agents IA construits selon les besoins |
| Connecter deux systèmes | Adaptateur ou API |
| Exploiter une capacité spécifique | Skill, outil ou moteur spécialisé |
| Maintenir ses logiciels | Système de diagnostic et réparation |
| Faire évoluer son infrastructure | Construction et modification gouvernées |

## 4.3. La chaîne de construction native

```mermaid
flowchart TD
    A["Besoin métier<br/>L'entreprise définit ce qu'elle souhaite accomplir."]
    B["Brody / SENS / Cognition<br/>Compréhension et décomposition du besoin."]
    C["Mémoire fractale / Capability Graph<br/>Recherche des méthodes et capacités existantes."]
    D["Universal Builder<br/>Sélection, réutilisation et assemblage des capacités."]
    E["Obsidure<br/>Construction, modification, diagnostic et réparation."]
    F["Sigma / P1 / KX108<br/>Évaluation et gouvernance des opérations de construction."]
    G["Infrastructure de l'entreprise<br/>Solution personnalisée, utilisable et maintenable."]
    H["Retour d'expérience<br/>Mesure, amélioration et évolution gouvernée."]
    A --> B --> C --> D --> E --> F --> G --> H
```

*Représentation fonctionnelle cible. La gouvernance intervient aux frontières d'action tout au long de la chaîne, et non uniquement à la fin.*

## 4.4. Exemple : évolution d'un CRM sur les trois niveaux

**NIVEAU 1**

**Gouverner un CRM externe**

L'entreprise utilise HubSpot. Obsidia raccorde le logiciel, coordonne les agents, contrôle les opérations et conserve les preuves.

---

**NIVEAU 2**

**Optimiser la fonction commerciale**

Obsidia analyse le fonctionnement commercial, détecte les inefficacités, améliore les workflows et mesure les résultats, indépendamment du CRM employé.

---

**NIVEAU 3**

**Construire un CRM propre à l'entreprise**

Si le besoin le justifie, Obsidia construit une solution adaptée aux processus réels de l'entreprise, puis assure progressivement sa maintenance et son évolution.

La même logique s'applique à un ERP, un site internet, une application métier, un logiciel de comptabilité ou une infrastructure multi-agents.

Le but n'est pas de remplacer systématiquement les logiciels externes. Le but est que l'entreprise dispose de cette possibilité, sans dépendance obligatoire à une solution extérieure pour chaque nouveau besoin.

---

# 5. Comparaison des trois niveaux par fonctionnalité

| Fonction | Niveau 1 — Gouvernance | Niveau 2 — Optimisation | Niveau 3 — Autonomie |
|---|---|---|---|
| CRM | Piloter le CRM externe | Améliorer le processus commercial | Construire un CRM natif |
| ERP | Gouverner les opérations | Optimiser les ressources | Construire un ERP adapté |
| Site internet | Encadrer les modifications | Améliorer les performances | Construire et maintenir le site |
| E-commerce | Gouverner les opérations | Optimiser les ventes et les coûts | Construire la plateforme |
| Marketing | Coordonner les campagnes | Optimiser les résultats | Construire les outils marketing |
| Comptabilité | Encadrer les opérations | Identifier les inefficacités | Construire les outils nécessaires |
| RH | Gouverner fonctions et droits | Améliorer l'organisation | Construire les applications RH |
| Agents IA | Piloter les agents existants | Optimiser leur coordination | Construire les agents nécessaires |
| Automatisation | Gouverner les workflows | Améliorer les processus | Générer les workflows natifs |
| Développement | Gouverner les modifications | Optimiser l'infrastructure | Construire les logiciels |
| Maintenance | Encadrer les interventions | Diagnostiquer les faiblesses | Réparer nativement |
| Données | Gouverner les accès | Améliorer leur utilisation | Construire les structures nécessaires |
| Logistique | Encadrer les opérations | Optimiser les flux | Construire les outils métier |
| Production | Gouverner les actions | Optimiser les processus | Construire les systèmes numériques adaptés |

---

# 6. Les cinq piliers historiques de P1

La définition originale retrouvée dans GitHub reste applicable aux trois niveaux.

| Pilier | Fonction |
|---|---|
| Traducteur universel | Comprendre et traduire les domaines |
| Sigma | Évaluer les propositions et les risques |
| KX108 | Exercer l'autorité finale d'exécution |
| Obsidure | Construire, réparer et proposer des opérations |
| Preuves et replay | Vérifier les décisions et les résultats |

Source : [PRODUCT_1_GOVERNANCE_DEFINITION.md](https://github.com/Eaubin08/obsidia-convergence/blob/main/PRODUCT_1_GOVERNANCE_DEFINITION.md)

Ces cinq piliers constituent le socle technique. Les trois niveaux définissent leur exploitation fonctionnelle et commerciale.

# 7. Positionnement des capacités Obsidia existantes

| Organe ou famille | Utilité pour P1 |
|---|---|
| Constitution | Fondements et limites de toutes les opérations |
| Gouvernance fonctionnelle | Droits, responsabilités, mandats et juridictions |
| Company Model C0/C1/C2 | Représentation des organisations et de leur contexte |
| UDIP | Raccordement universel des domaines |
| Brody Linguistique | Compréhension des demandes et représentations linguistiques |
| SENS / Cognition | Analyse, relations et compréhension des situations |
| Sigma | Évaluation consultative |
| KX108 | Autorité finale |
| Obsidure | Construction, modification et réparation |
| Universal Builder | Fabrication et assemblage de capacités |
| Mémoire fractale | Conservation et réutilisation gouvernées |
| Capability Graph | Recherche et sélection des capacités |
| Agents / MCP | Exploitation des outils et exécuteurs |
| Studio | Création, marketing, communication et médias |
| World Bus / GenCoin | Représentation et traitement des dimensions économiques selon les contrats disponibles |
| Universal World Graph | Données, connaissances et représentation du monde |
| Domaines spécialisés | Exploitation progressive des capacités métiers |

Toutes ces briques ne doivent pas devenir des dépendances obligatoires du premier produit.

L'Universal World Graph, les moteurs métiers spécialisés, les travaux Monde et certaines capacités avancées peuvent être mobilisés progressivement selon les besoins.

# 8. Périmètre exact de la première commercialisation

## Niveau 1 — Gouvernance universelle

**Périmètre prioritaire à terminer**

Gouvernance, pilotage des infrastructures clientes, gestion des organisations, agents, logiciels, workflows, permissions, traduction, décision et preuves.

---

## Niveau 2 — Optimisation des entreprises

**Inclus dès le premier produit**

Compréhension métier minimale, diagnostic, propositions d'amélioration, coordination, optimisation de premiers processus et mesure des résultats. Approfondissement progressif après la sortie.

---

## Niveau 3 — Autonomie infrastructurelle

**Construction initiale bornée, vision haute évolutive**

Capacité à construire ou réparer certains outils dès P1, sans exiger la fabrication autonome de l'intégralité d'une infrastructure d'entreprise avant la commercialisation.

## Ce qui ne doit pas retarder la première sortie

- L'industrialisation exhaustive de tous les métiers.
- La récupération intégrale de toutes les capacités historiques.
- L'intégration complète de l'Universal World Graph.
- La construction d'un CRM, d'un ERP ou d'un logiciel natif pour chaque métier.
- L'optimisation intégrale de toutes les dimensions d'une entreprise.
- L'autonomie infrastructurelle totale.

Ces éléments ne sont pas abandonnés. Ils restent dans le périmètre évolutif de P1.

# 9. Finalité commerciale d'Obsidia

L'entreprise doit pouvoir obtenir trois formes de valeur successives et complémentaires.

| Niveau | Valeur apportée |
|---|---|
| Gouvernance universelle | Maîtriser et coordonner son infrastructure |
| Optimisation universelle | Améliorer son fonctionnement et réduire ses inefficacités |
| Autonomie infrastructurelle | Construire et faire évoluer ses propres solutions |

Le client pourra entrer dans l'écosystème Obsidia avec son infrastructure existante, exploiter progressivement les capacités d'optimisation, puis développer des solutions natives lorsque cela devient pertinent.

**Obsidia n'a pas vocation à devenir simplement un CRM, un ERP, un logiciel marketing ou un orchestrateur d'agents supplémentaire.**

Il doit devenir une infrastructure transversale capable de gouverner ces systèmes, d'améliorer leur fonctionnement et, progressivement, de les construire.

# 10. Définition consolidée du Produit 1

Le Produit 1 d'Obsidia est un moteur de gouvernance universelle et d'intelligence organisationnelle permettant aux entreprises de diriger leurs infrastructures, leurs logiciels, leurs agents IA et leurs processus métier, d'améliorer progressivement leur fonctionnement et de construire les capacités nécessaires à leur autonomie.

Sa trajectoire fonctionnelle est :

```mermaid
flowchart TD
    A["Gouverner l'existant"] --> B["Comprendre l'entreprise"] --> C["Optimiser son fonctionnement"] --> D["Étendre ses capacités"] --> E["Construire ce qui manque"] --> F["Maintenir et réparer"] --> G["Faire évoluer son infrastructure"] --> H["Accroître son autonomie"]
```

La première commercialisation doit rendre les deux premiers niveaux accessibles dans un périmètre démontré, tout en conservant la capacité architecturale d'évoluer vers le troisième.

---

**Statut du document :** définition du périmètre fonctionnel et commercial cible. Les exemples constituent des fonctionnalités attendues, et non des déclarations de capacités déjà opérationnelles. La nomenclature des trois niveaux est descriptive, sans création de nouveaux organes ni modification de la Constitution.

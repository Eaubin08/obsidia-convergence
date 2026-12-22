# Qualification contextuelle — complément architectural P1

**État :** complément architectural candidat du 9 décembre 2026. Ce document consigne les orientations opérationnelles données après l'acte D1–D8. Il ne modifie ni ne complète rétroactivement les octets signés de cet acte et ne vaut ni ratification générale, ni politique souveraine reconnue, ni autorisation d'exécution.

## État de confiance repris

- La politique constituante V2 et la racine G4Q épinglée passent la vérification cryptographique native. Le pin DER est `3482ccfe2d182d89ce7266a25387d0511c6c8e22ff9623ef2c04ca1cfa65e7a2`.
- La reconnaissance de cette racine n'admet pas l'identité civile. `G4Q_CIVIL_ADMISSION=HOLD` jusqu'à réception et vérification des preuves consommables correspondantes.
- L'activation de l'Identité Numérique La Poste depuis le 25 novembre 2026 est une confirmation fournie par le fondateur, issue du message original consulté par celui-ci. Le message n'a pas été recherché ni importé dans ce dépôt. L'attestation civile consommable par G4Q et la liaison identité-clé indépendante restent à obtenir ou à satisfaire par des pièces déjà détenues.
- Aucun secret, clé privée ou registre anti-rejeu actif n'est inclus dans ce complément.

## Réutilisation des organes natifs

La qualification est enregistrée comme sous-état du cycle de vie des mandats C655 déjà existant, dans son journal d'événements natif. L'opération de laboratoire `MANDATE_QUALIFICATION_UPDATED` réutilise la chaîne d'événements et les reçus C655. Aucun registre ou moteur de cycle de vie parallèle n'est introduit.

C675 inclut dans son snapshot et son engagement Merkle l'état de qualification, l'empreinte du dernier acte, les droits de qualification, les opérations autorisées et la continuité d'événements. C875 vérifie la concordance de ces éléments avec le snapshot C655 et refuse une opération hors périmètre. Ces parcours demeurent candidats/laboratoire et non autorisants.

## Qualification selon le contexte

Une politique candidate déclare explicitement ses juridictions, fonctions, types de personnes, fenêtre de validité et expression probatoire (`all_of` / `any_of`). Elle peut décrire des exigences ou équivalences sans que le moteur attribue de score ni transforme l'addition de preuves faibles en preuve forte. La reconnaissance de la politique est séparée de sa validité de forme et de la vérification cryptographique de ses preuves.

Les natures de preuve disponibles dans le contrat comprennent notamment validation de contact, possession cryptographique, mandat, attestations d'employeur ou d'organisation, documents horodatés, certificats ou signatures électroniques, certification civile ou municipale, attestation indépendante, preuve matérielle, Merkle, ancrage externe et preuve historique admise. Une preuve conserve sa référence, son empreinte, son émetteur/source, son périmètre et ses fenêtres temporelles.

Une attestation organisationnelle doit lier l'émetteur à un mandat et à une juridiction vérifiés, et ses assertions à son périmètre. Elle peut établir des faits organisationnels tels que l'appartenance, une fonction ou une habilitation dans cette juridiction; elle n'établit pas à elle seule une identité civile et ne confère pas d'autorité universelle.

## Qualification provisoire et transitions

Les états de qualification sont des sous-états du cycle C655 : `UNQUALIFIED`, `PROVISIONAL`, `RESTRICTED`, `QUALIFIED`, `EXPIRED`, `SUSPENDED`, `REVOKED`. Les actes provisoires exigent une politique qui les autorise explicitement et lient bénéficiaire, ancre stable du sujet, mandat, juridiction, fonction, opération, droits, preuves disponibles et manquantes, motif, obligations, interdictions, dates, politique/version, conditions de suspension/révocation/réévaluation et preuve d'autorité.

La qualification provisoire n'est jamais une certification complète. Les droits effectifs sont limités à l'intersection des droits du mandat et des droits expressément permis par la politique. Les opérations non dérogeables et les interdictions de la demande sont refusées. À l'expiration, C655 renvoie `EXPIRED` et vide immédiatement les droits et opérations issus de cette qualification, tout en préservant l'acte et l'état historiques.

Les renouvellements sont liés à la chaîne C655 existante pour le même ancrage de sujet et la même politique : une référence antérieure, le numéro de renouvellement et le cumul des durées sont recalculés à partir des événements enregistrés. Une nouvelle preuve peut déclencher une réévaluation et une mise à niveau; cette réévaluation conserve l'échéance originale et requiert un nouvel événement C655 traçable. Elle ne ratifie ni ne valide rétroactivement les actes antérieurs.

## Niveaux de preuve et limites actuelles

Les tests positifs utilisent seulement des identités, preuves, politiques et clés synthétiques isolées sous `%TEMP%`. Les objets de laboratoire restent marqués non souverains et ne peuvent pas satisfaire le consommateur de production. Le vérificateur de politique de production demeure en HOLD en l'absence de résolveur de politique de qualification reconnu. La simple déclaration de l'appelant, y compris une clé ou un indicateur `issuer_recognized`, ne reconnaît pas une politique.

Les chaînes et compteurs locaux détectent des altérations visibles, mais ne prouvent pas à eux seuls la résistance au rollback après restauration de l'ensemble de l'état local. Cette garantie exige le compteur protégé et les témoins/ancrages indépendants prévus; aucune garantie anti-retour-arrière n'est revendiquée par ce complément.

Les HOLD sont ciblés au mandat, à la juridiction, à la qualification ou à l'opération qui dépend de la preuve manquante. Ils ne sont pas propagés à des opérations indépendantes sans lien contractuel.

## Invariants

`ROOT_RECOGNIZED=TRUE` (pin natif existant); `G4Q_CIVIL_ADMISSION=HOLD`; `CONSTITUTION_RATIFIED=FALSE`; `KX108_AUTHORITY=UNCHANGED`; `FREEZE=HOLD`; `RELEASE=HOLD`. Pas de nouvelle signature, rejeu, activation souveraine, Writer réel, mutation d'un registre protégé, commit ou push.


## Raccordements op?rationnels (2026-12-09)

Le r?solveur C655 transmet maintenant l'?tat effectif de qualification, les droits, les op?rations, l'?ch?ance, les r?f?rences probatoires, les preuves manquantes, la politique et l'?tat anti-retour-arri?re aux liaisons OS0 ? OS4. Les retours HOLD conservent aussi ce r?sum? afin de rendre la d?pendance localisable; ils n'accordent aucune permission. OS1 conserve la r?solution C655 dans ses contr?les de juridiction. OS3 ne retombe pas en traduction locale lorsqu'un contexte explicite ?choue; l'observation sans contexte continue de rester consultative. OS4 expose le contexte m?me sur son chemin HOLD.

Le dossier PRE natif conserve une enveloppe hach?e de qualification candidate et ses r?f?rences. Elle est pr?sent?e comme non reconnue, non autorisante et non consomm?e par KX108; aucun champ ni r?gle du noyau KX108 n'a ?t? chang?. Les d?cisions Sigma, Guard et PRE restent distinctes de la qualification de l'acteur. Les qualifications expir?es ou hors port?e restent HOLD au niveau des op?rations qui en d?pendent. Les v?rifications n?cessitant un ?tat courant prot?g? par t?moin externe demeurent HOLD hors laboratoire.

L'intake probatoire g?n?rique accepte les types de preuve du contrat et lie r?f?rence, nature, sujet, port?e, source, empreinte, dates et provenance dans un artefact candidat. Il ne valide ni le contenu ni l'?metteur. Les contrats indiquent le consommateur natif et l'autorit? de reconnaissance attendus; les cat?gories sans consommateur configur? restent en attente. En production, des drapeaux fournis par l'appelant tels que `issuer_recognized` ou `native_consumer_verified` ne satisfont pas une exigence probatoire. Seules les preuves v?rifi?es par un consommateur natif reli? ? une politique reconnue pourront ?tre admises.

La validation cibl?e de cette passe couvre 37 tests d'int?gration S11 ? S14. Les identit?s et preuves positives restent des donn?es de laboratoire. G4Q_CIVIL_ADMISSION reste HOLD; anti-rollback ind?pendant non d?montr?; KX108 inchang?; aucune activation ni ?criture r?elle.


## Contrats de consommation des preuves

`describe_contextual_evidence_contract(kind)` expose, pour chaque type de preuve pris en charge, le producteur attendu, le contrat d'entr?e, le consommateur natif connu, l'autorit? qui peut le reconna?tre, la garantie limit?e d?montrable, le p?rim?tre d'usage et la d?pendance externe. `prepare_contextual_evidence_intake(...)` lie l'empreinte, le sujet, la port?e, la source, les dates et la provenance dans un paquet non v?rifi?. Il ne valide pas la v?racit? du contenu ou la confiance de l'?metteur. Les cat?gories qui ne disposent pas encore d'un consommateur natif configur? renvoient explicitement qu'une configuration de consommateur est requise. L'admission de production ne peut ?tre tir?e de statuts ou bool?ens fournis par l'appelant.

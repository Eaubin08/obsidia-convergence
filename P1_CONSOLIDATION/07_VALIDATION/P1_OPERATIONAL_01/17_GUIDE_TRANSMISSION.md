# Guide de transmission

Pour confier P1 à une autre personne, ou le poser sur un autre poste.

**Ce qui n'est pas prouvé.** L'installation a été essayée dans un dossier isolé de ce poste, avec un profil neutre. Aucune autre personne et aucun autre poste ne l'ont essayée.

## Ce qu'on transmet

1. Le paquet `P1.zip` et son empreinte SHA-256, par deux canaux différents.
2. Ces trois guides.
3. Si l'activité continue : une sauvegarde vérifiée.

## Ce qu'on ne transmet jamais

- le dossier de confiance du Fondateur et sa clé ;
- les clés privées des personnes : chacune crée la sienne ;
- le paquet sur un espace public.

## Recevoir

1. Comparer l'empreinte : `certutil -hashfile P1.zip SHA256`.
2. Installer, puis `fonctions paquet etat` : `CONFORME` attendu.
3. Si une sauvegarde est fournie : `fonctions sauvegarde restaurer`, puis `reconnaitre` avec un motif écrit. Avant cela, la base est en lecture seule.
4. Inscrire la nouvelle personne avec ses propres droits. **Retirer ceux de la précédente.**

## Vérifier que la personne est autonome

Elle réalise seule, avec les guides :

- [ ] installer et afficher les zones ;
- [ ] accueillir une organisation fictive ;
- [ ] terminer une mission et franchir un palier avec une seconde personne ;
- [ ] suspendre, puis faire rouvrir ;
- [ ] sauvegarder, restaurer dans un dossier neuf, reconnaître ;
- [ ] expliquer pourquoi HOLD n'est pas une panne ;
- [ ] désinstaller et retrouver ses données.

Notez chaque endroit où elle a dû demander de l'aide : ce sont les défauts du guide.

## Où trouver le reste

- Toutes les commandes : `P1_CONSOLIDATION/00_DIRECTION/P1_CLI_GUIDE_FR.md`
- Chaque fonction, ses entrées et ses limites : `P1_FUNCTION_REFERENCE_FR.md`, même dossier
- Pour une interface : `P1_TRANSMISSION_INTERFACE_FR.md`, même dossier

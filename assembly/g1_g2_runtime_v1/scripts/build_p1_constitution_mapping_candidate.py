"""Build the reviewed 105-disposition P1 construction mapping from DOCX extraction."""
from __future__ import annotations

import re
from pathlib import Path
from xml.etree import ElementTree
from zipfile import ZipFile


SOURCE = Path(r"C:\Users\User\Downloads\OBSIDIA_01_Constitution_P1_V0.3.docx")
OUTPUT = Path(__file__).resolve().parents[3] / "P1_CONSTITUTION_ARCHITECTURE_MAPPING.md"
HEAD = re.compile(r"^Article (\d+)(?: (bis|ter|quater|quinquies|sexies|septies))? — ")
NS = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}


def main() -> None:
    with ZipFile(SOURCE) as archive:
        document = ElementTree.fromstring(archive.read("word/document.xml"))
    paragraphs = ["".join(node.text or "" for node in paragraph.findall(".//w:t", NS))
                  for paragraph in document.findall(".//w:p", NS)]
    headings = [line for line in paragraphs if HEAD.match(line)]
    if len(headings) != 105:
        raise SystemExit(f"Expected 105 constitutional dispositions; found {len(headings)}")
    out = [
        "# P1 Constitution–Architecture Mapping", "",
        "Référence de construction candidate fondée sur la Constitution V0.3 non ratifiée, le dossier juridique V0.3 et les archives constituantes. `FREEZE=HOLD`, `LEGAL_VALIDATION=PENDING`, `KX108_AUTHORITY=UNCHANGED`, `RELEASE=HOLD`. Les arbitrages directs du fondateur sont distingués des formulations candidates; les références historiques ne sont pas élevées en règles actives.", "",
        "## Sources de statut et composants natifs observés", "",
        "- Constitution: `C:\\Users\\User\\Downloads\\OBSIDIA_01_Constitution_P1_V0.3.docx`; les articles 55 bis à 55 septies forment six des 105 dispositions. Version de travail, non ratifiée.",
        "- Consultation juridique: `C:\\Users\\User\\Downloads\\OBSIDIA_02_Dossier_Consultation_Juridique_V0.3.docx`; validation juridique externe en attente, thèmes ouverts dont succession, votes, arbitrage, sanctions et gouvernance économique.",
        "- Archives: `C:\\Users\\User\\Downloads\\OBSIDIA_03_Archives_Constituantes_V0.3.docx`; sources historiques séparées; Genesis, autorités souveraines et qualification ne sont pas activées.",
        "- Directeur: `OBSIDIA_CONSTITUTION_AUTORITES_RECONCILIATION_P1.md`, sections 31–32; procédure Genesis candidate et séparation des preuves.",
        "- Natif: `assembly/g1_g2_runtime_v1/scripts/obsidia_p1_admin_cli_v1.py` (`founder_review`, `genesis_review`, `trust_review`, `main`); `scripts/obsidia_founder_genesis_candidate_v1.py` (déclaration et mandat candidats); preuves publiques G4P et contrats G4Q C645/C665 sous Downloads.",
        "- KX108: `scripts/obsidia_mission_authority_v0.py` et `scripts/obsidia_bounded_mission_v0.py`; aucune clause Genesis ne peut produire un verdict d’exécution.", "",
        "## Règles de lecture", "",
        "- `FONDATEUR-EXPLICITE`: arbitrages formulés directement dans la mission du 3 décembre; construction candidate autorisée, sans ratification ni activation.",
        "- `CONSTITUTION-CANDIDATE`: texte V0.3 repris comme référence de construction mais non ratifié. `HISTORIQUE`: formulation d’une version antérieure. `JURIDIQUE-EXTERNE`: thème à qualifier avec conseil compétent.",
        "- Les fonctions décrivent le code observé. Une absence de code est signalée comme écart; la ligne ne prétend pas que la disposition constitutionnelle est déjà exécutée.", "",
        "## Matrice des 105 dispositions", "",
        "| Référence constitutionnelle | Statut constituant | Composant architectural | Contrat ou fichier natif et fonction observée | Écart et correction nécessaire | Dépendances | Priorité | Condition de validation |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for heading in headings:
        number = int(HEAD.match(heading).group(1))
        extension = bool(re.match(r"^Article 55 (bis|ter|quater|quinquies|sexies|septies)", heading))
        p1 = 29 <= number <= 35 or 77 <= number <= 89 or number == 98 or extension
        if 29 <= number <= 35 or 77 <= number <= 84 or number == 98:
            status = "FONDATEUR-EXPLICITE + constitution candidate"
        elif 85 <= number <= 89:
            status = "CONSTITUTION-CANDIDATE, non ratifiée"
        elif number >= 91 or number in {41, 42, 44, 45, 50}:
            status = "CONSTITUTION-CANDIDATE; JURIDIQUE-EXTERNE selon thème"
        else:
            status = "CONSTITUTION-CANDIDATE, non ratifiée"
        if number in {36, 45}:
            status = "HISTORIQUE / constitution candidate à arbitrer"
        if 29 <= number <= 35:
            component, native = "Autorités Genesis et frontières de juridiction", "obsidia_p1_admin_cli_v1.py::genesis_review; G4Q_BOOTSTRAP_POLICY_CANDIDATE.json; G4Q_INITIAL_AUTHORITY_CONTRACT.json"
            function = "Reviewe Genesis et les exigences issuer/anchor; état HOLD observé."
            gap = "Clarifier origine constituante interne versus certification externe; conserver issuer indépendant pour identité-clé. La déclaration candidate est préparée par obsidia_founder_genesis_candidate_v1.py."
            dependencies = "Ratification V0.3; preuve identité-clé; G4P; politique issuer."
            validation = "Tests: aucune autorité constituante externe; aucune permission d’exécution fondateur; preuve externe toujours requise."
        elif 77 <= number <= 89:
            component, native = "Mandats, délégation, durée et révocation", "obsidia_founder_genesis_candidate_v1.py::prepare_mandate; CLI P1; registre G4Q C655/C675"
            function = "Prépare un mandat borné candidat; C655/C675 est un registre laboratoire."
            gap = "Aucun registre souverain natif ni cycle de vie actif; borner les droits par origine et délégabilité, conserver la responsabilité."
            dependencies = "Acte ratifié; registraire autorisé; règles de révocation et preuves."
            validation = "Droits hors portée refusés; état non enregistré; aucun mandat actif implicite."
        elif number == 98:
            component, native = "Séparation autorité, capacité et exécution", "obsidia_bounded_mission_v0.py::_verify_genesis; obsidia_mission_authority_v0.py::verify"
            function = "Vérifie les liaisons Genesis/mission/HMA et l’autorité KX108."
            gap = "Ne jamais convertir identité, mandat ou approbation en autorisation d’exécution."
            dependencies = "Contrat d’action et décision KX108 par opération."
            validation = "Seul KX108 statue sur l’admissibilité."
        elif extension:
            component, native = "Objection et états HOLD (Article 55)", "obsidia_governed_build_convergence_v1.py; sigma/guard.py; KX108 PRE"
            function = "Votes consultatifs; verdict HOLD observé RULELESS_VOTE_CANNOT_AUTHORIZE."
            gap = "Extensions candidates non compilées en politiques; garder objections séparées et le refus."
            dependencies = "Texte ratifié; contrat Sigma/C132 et décision KX108."
            validation = "Aucun vote seul n’autorise; KX108 garde son autorité exclusive."
        elif number <= 28:
            component, native = "Invariants éthiques, données et contexte", "sigma/guard.py; sigma/protocols.py; contrats action KX108"
            function = "Gardes et protocoles existent; couverture article par article non établie."
            gap = "Ne pas compiler les articles comme règles sans adoption/qualification; classifier chaque correction."
            dependencies = "Ratification; contrats métier; faits et preuves du contexte."
            validation = "Tests ciblés sur clauses adoptées; aucune règle inventée depuis le seul texte."
        elif number >= 91:
            component, native = "Qualification, responsabilité et contextes légaux", "KX108 PRE/POST et journaux natifs"
            function = "KX108 statue sur l’admissibilité; qualification juridique générale non prouvée."
            gap = "Ne pas coder faute ou sanctions abstraites; preuves contextuelles et avis juridique si nécessaire."
            dependencies = "Contexte, juridiction, preuves, conseil légal compétent."
            validation = "HOLD si preuve ou qualification applicable manque; aucune conclusion pénale native."
        else:
            component, native = "Autorité individuelle ou organisationnelle", "P1 admin CLI; candidat G4Q trust; KX108 par action"
            function = "Review et préparation disponibles; portée juridique et activation non établies."
            gap = "Juridictions bornées; pas de hiérarchie universelle linéaire ni de droit hérité par titre."
            dependencies = "Constitution ratifiée; adhésion/mandat valide; politique de la juridiction."
            validation = "Tests de non-transitivité, séparation des preuves et limites par juridiction."
        cells = [heading, status, component, f"{native} — {function}", gap, dependencies,
                 "P1" if p1 else "Extension ultérieure", validation]
        out.append("| " + " | ".join(value.replace("|", "/") for value in cells) + " |")
    out.extend([
        "", "## Réconciliation P1-R02", "",
        "Le texte historique `identify an independently recognized establishment authority` se trouve sous `initial_establishment_authority.requirements` dans `Downloads/P1_C645001_C655000_G4Q_AUTHORITY_BOOTSTRAP/G4Q_BOOTSTRAP_POLICY_CANDIDATE.json` et sa copie C665. `tools/build_deliverables.py` des deux lots répète ce texte. `scripts/obsidia_p1_admin_cli_v1.py::genesis_review` distinguait déjà `issuer`, mais associait encore Genesis à une autorité de policy à désigner indépendamment.", "",
        "Formulation candidate dans le code: enregistrer la déclaration constituante explicite du fondateur comme origine proposée de l’autorité interne; reconnaître indépendamment un émetteur externe uniquement pour les assertions civiles identité-clé. Cela ne supprime ni signature de l’émetteur, ni révocation fraîche, ni preuve de possession, ni approbation administrative, ni reçu natif d’enregistrement. Aucun contrat source dans Downloads n’a été modifié; la divergence est matérialisée par le contrat candidat du worktree et la sortie Genesis de la CLI.", "",
        "| Fonction | Autorité candidate | État observé ou garde |", "|---|---|---|",
        "| Déclaration constituante | Fondateur | Préparation unsigned candidate seulement |",
        "| Certification civile | Certificateur externe | Assertion délimitée; preuve manquante |",
        "| Possession cryptographique | G4P | Matériel historique présent; ne prouve ni identité ni autorité |",
        "| Liaison identité-clé | Attestation vérifiable | FounderKeyBinding attendu; actuellement manquant |",
        "| Constitution des mandats | Autorité fondatrice | Préparation candidate; Constitution non ratifiée |",
        "| Enregistrement des mandats | Registraire habilité | Pas d’endpoint souverain; C655/C675 laboratoire |",
        "| Vérification des preuves | Vérificateur compétent | C132/contrat de bootstrap indépendant requis |",
        "| Qualification | Composants natifs désignés | Ne pas inférer depuis identité ou votes; dépend du contexte |",
        "| Admissibilité de l’exécution | KX108 | Autorité exclusive inchangée; Genesis ne produit aucun ALLOW |", "",
        "## Dépendances restantes et décision humaine P1-R03", "",
        "- Preuve civile actuelle d’un certificateur compétent reconnu par une politique approuvée.",
        "- FounderKeyBinding signé liant identité déclarée et certificat DER/SPKI G4P existant, avec audience, nonce, échéance et portée; clé fondatrice non régénérée.",
        "- RevocationSnapshot signé, frais et vérifié sous politique; aucun état actuel n’est déduit des preuves historiques.",
        "- Acte constituant ratifié/signé et mandat interne enregistré avec reçu natif; non réalisés par cette passe.",
        "- Décision P1-R03: ratifier ou amender V0.3, résoudre les questions D-01 à D-12 du directeur, désigner la reconnaissance du certificateur et du registraire, décider si le Genesis corrigé est la base de construction. Conseil juridique externe requis sur les thèmes du dossier juridique.",
        "- Pas de promotion souveraine implicite, activation Writer, activation Voie B, changement Sigma/KX108, freeze ou release. `RULELESS_VOTE_CANNOT_AUTHORIZE` reste HOLD.", "",
    ])
    OUTPUT.write_text("\n".join(out), encoding="utf-8")
    print(f"Wrote {OUTPUT} with {len(headings)} disposition rows")


if __name__ == "__main__":
    main()

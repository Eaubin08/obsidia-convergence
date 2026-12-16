"""Layer 3: NOVA Commerce Synthetic Demo Enterprise Adapter (V13 Sections 3–8).

All entities are explicitly tagged SYNTHETIC_DEMO_DATA.
Never simulates real external connections or overrides a user's personal organization.
"""
from __future__ import annotations

import copy
import uuid
from typing import Any

_SERVICES = [
    {"id": "SRV-DIR", "name": "Direction", "lead": "Claire Moreau", "mission": "Pilotage stratégique et arbitrages"},
    {"id": "SRV-COM", "name": "Commerce", "lead": "Lucas Bernard", "mission": "Ventes e-commerce, B2B et comptes clients"},
    {"id": "SRV-MKT", "name": "Marketing", "lead": "Sarah Petit", "mission": "Acquisition, campagnes et réseaux sociaux"},
    {"id": "SRV-LOG", "name": "Logistique", "lead": "MehdiBenali", "mission": "Stocks, expéditions et réapprovisionnement"},
    {"id": "SRV-FIN", "name": "Finance", "lead": "Hélène Girard", "mission": "Facturation, paiements et contrôle dépenses"},
    {"id": "SRV-SUP", "name": "Support client", "lead": "Thomas Laurent", "mission": "Tickets, retours et satisfaction client"},
]

_COLLABORATOR_NAMES = [
    ("Claire Moreau", "Direction", "Directrice générale", ["Mandat Direction", "Validation > 1000 EUR"]),
    ("Antoine Lefèvre", "Direction", "Directeur des opérations", ["Coordination transverse", "Reprise incidents"]),
    ("Nadia Khelifi", "Direction", "Responsable conformité", ["Audit règles métier", "Revue HOLD"]),
    ("JulienMercier", "Direction", "Chef de projet transverse", ["Suivi roadmaps", "Coordination agences"]),
    ("Lucas Bernard", "Commerce", "Directeur commercial", ["Validation remises B2B", "Suivi pipeline"]),
    ("Camille Roux", "Commerce", "Responsable e-commerce", ["Catalogue Shopify", "Synchronisation commandes"]),
    ("Hugo Fontaine", "Commerce", "Chargé de comptes B2B", ["Devis HubSpot", "Relance prospects"]),
    ("Inès Garnier", "Commerce", "Analyste ventes", ["Suivi conversion", "Rapports hebdomadaires"]),
    ("Sarah Petit", "Marketing", "Directrice marketing", ["Validation campagnes", "Budget publicitaire"]),
    ("Léo Chevalier", "Marketing", "Traffic manager", ["Campagnes Instagram/TikTok", "Suivi ROAS"]),
    ("Chloé Simon", "Marketing", "Content manager", ["Calendrier éditorial", "Notion/Drive"]),
    ("Yanis Haddad", "Marketing", "Community manager", ["Modération Facebook/Instagram", "Réponses messages"]),
    ("Mehdi Benali", "Logistique", "Responsable logistique", ["Arbitrage ruptures", "Commandes fournisseurs"]),
    ("Manon Faure", "Logistique", "Gestionnaire stocks", ["Contrôle inventaire Odoo", "Seuils alerte"]),
    ("Romain Blanc", "Logistique", "Coordinateur expéditions", ["Préparation colis", "Suivi transporteurs"]),
    ("Eva Perrin", "Logistique", "Chargée approvisionnement", ["Réassort fournisseurs", "Délais réception"]),
    ("Hélène Girard", "Finance", "Directrice financière", ["Validation dépenses", "Clôture mensuelle"]),
    ("Pauline André", "Finance", "Comptable fournisseurs", ["Rapprochement Stripe/Odoo", "Notes de frais"]),
    ("Maxime Leroy", "Finance", "Contrôleur de gestion", ["Analyse marges", "Suivi budgets"]),
    ("Zoé Barbier", "Finance", "Chargée facturation", ["Factures clients", "Relances impayés"]),
    ("Thomas Laurent", "Support client", "Responsable support", ["Escalade litiges", "Qualité SLA"]),
    ("Amira Mansouri", "Support client", "Chargée support N1", ["Réponses Gmail", "Suivi retours"]),
    ("Kévin Dupuis", "Support client", "Chargé support N2", ["Incidents techniques", "Suivi remboursements"]),
    ("Léa Martinez", "Support client", "Spécialiste fidélisation", ["Avis clients", "Enquêtes satisfaction"]),
]


def _build_initial_nova() -> dict[str, Any]:
    collaborators = [
        {
            "id": f"COL-{i+1:02d}",
            "name": name,
            "service": srv,
            "role": role,
            "hats": hats,
            "transversal_responsibility": "Continuité opérationnelle" if i % 4 == 0 else "Exécution métier",
            "synthetic": True,
        }
        for i, (name, srv, role, hats) in enumerate(_COLLABORATOR_NAMES)
    ]

    agents = [
        {
            "id": "AGT-COM", "name": "Agent commercial", "objective": "Qualifier les prospects et préparer les devis",
            "declared_capabilities": ["Lecture CRM", "Préparation devis"], "usable_tools": ["HubSpot", "Gmail"],
            "restrictions": ["Aucune remise > 10% sans validation"], "responsible": "Lucas Bernard",
            "active_mission": "Relance prospects inactifs > 7j", "intervention_condition": "Prospect qualifié",
            "last_return": "3 brouillons préparés", "proof_status": "CANDIDATE_ONLY", "authorization": "HOLD_EAH", "synthetic": True,
        },
        {
            "id": "AGT-MKT", "name": "Agent marketing", "objective": "Préparer les campagnes sociales et calendriers",
            "declared_capabilities": ["Rédaction posts", "Analyse audience"], "usable_tools": ["Instagram", "Facebook", "TikTok", "Notion"],
            "restrictions": ["Aucune publication sans validation Sarah Petit"], "responsible": "Sarah Petit",
            "active_mission": "Campagne hiver e-commerce", "intervention_condition": "Brief validé",
            "last_return": "Calendrier candidat prêt", "proof_status": "CANDIDATE_ONLY", "authorization": "HOLD_EAH", "synthetic": True,
        },
        {
            "id": "AGT-SUP", "name": "Agent support", "objective": "Trier les demandes Gmail et préparer les réponses",
            "declared_capabilities": ["Classification tickets", "Brouillon réponse"], "usable_tools": ["Gmail", "Shopify"],
            "restrictions": ["Aucun remboursement direct"], "responsible": "Thomas Laurent",
            "active_mission": "Traitement file SAV", "intervention_condition": "Ticket entrant",
            "last_return": "5 réponses proposées", "proof_status": "CANDIDATE_ONLY", "authorization": "HOLD_EAH", "synthetic": True,
        },
        {
            "id": "AGT-LOG", "name": "Agent logistique", "objective": "Surveiller les écarts de stock Shopify/Odoo",
            "declared_capabilities": ["Comparaison stocks", "Alerte réassort"], "usable_tools": ["Shopify", "Odoo"],
            "restrictions": ["Aucune commande fournisseur automatique"], "responsible": "Mehdi Benali",
            "active_mission": "Contrôle écart stock quotidien", "intervention_condition": "Seuil critique",
            "last_return": "1 incohérence détectée", "proof_status": "CANDIDATE_ONLY", "authorization": "HOLD_EAH", "synthetic": True,
        },
        {
            "id": "AGT-ADM", "name": "Agent administratif", "objective": "Classer les documents Drive/Notion et agendas",
            "declared_capabilities": ["Indexation documents", "Préparation onboarding"], "usable_tools": ["Google Drive", "Notion", "Google Calendar"],
            "restrictions": ["Aucune suppression documentaire"], "responsible": "Antoine Lefèvre",
            "active_mission": "Dossier accueil collaborateur", "intervention_condition": "Nouvelle arrivée",
            "last_return": "Checklist prête", "proof_status": "CANDIDATE_ONLY", "authorization": "HOLD_EAH", "synthetic": True,
        },
        {
            "id": "AGT-FIN", "name": "Agent financier", "objective": "Rapprocher factures, dépenses et paiements Stripe",
            "declared_capabilities": ["Rapprochement Stripe/Odoo", "Contrôle seuils"], "usable_tools": ["Stripe", "Odoo"],
            "restrictions": ["Aucun virement ou paiement réel"], "responsible": "Hélène Girard",
            "active_mission": "Contrôle dépenses > 500 EUR", "intervention_condition": "Facture reçue",
            "last_return": "2 dépenses signalées", "proof_status": "CANDIDATE_ONLY", "authorization": "HOLD_EAH", "synthetic": True,
        },
        {
            "id": "AGT-DEV", "name": "Agent développeur", "objective": "Préparer correctifs et connecteurs en laboratoire",
            "declared_capabilities": ["Analyse AST", "Patch candidat Obsidure"], "usable_tools": ["GitHub", "n8n"],
            "restrictions": ["Aucun déploiement direct (NOT_APPLIED)"], "responsible": "Antoine Lefèvre",
            "active_mission": "Connecteur rapprochement factures", "intervention_condition": "Demande validée",
            "last_return": "Patch candidat vérifié", "proof_status": "LAB_NOT_APPLIED", "authorization": "NOT_GRANTED", "synthetic": True,
        },
        {
            "id": "AGT-OPT", "name": "Agent d'analyse et d'optimisation", "objective": "Identifier goulots, redondances et simplifications",
            "declared_capabilities": ["Analyse structurelle BUILD08", "Comparaison options"], "usable_tools": ["n8n", "Notion", "Odoo"],
            "restrictions": ["Avis consultatif uniquement (SIGMA_AUTHORITY=CONSULTATIVE_ONLY)"], "responsible": "Claire Moreau",
            "active_mission": "Audit délai traitement commandes", "intervention_condition": "Demande direction",
            "last_return": "3 pistes d'optimisation", "proof_status": "CONSULTATIVE_ONLY", "authorization": "NOT_GRANTED", "synthetic": True,
        },
    ]

    apps = [
        {"id": "APP-SHOPIFY", "name": "Shopify", "family": "Commerce et e-commerce", "connection_status": "SYNTHETIC_DEMO_DATA", "objects": ["Produits", "Commandes", "Stocks"]},
        {"id": "APP-HUBSPOT", "name": "HubSpot", "family": "CRM et ERP", "connection_status": "SYNTHETIC_DEMO_DATA", "objects": ["Prospects", "Clients", "Opportunités"]},
        {"id": "APP-GMAIL", "name": "Gmail", "family": "Communication", "connection_status": "SYNTHETIC_DEMO_DATA", "objects": ["Messages", "Demandes de support"]},
        {"id": "APP-GDRIVE", "name": "Google Drive", "family": "Documents et organisation", "connection_status": "SYNTHETIC_DEMO_DATA", "objects": ["Documents", "Contrats"]},
        {"id": "APP-IG", "name": "Instagram", "family": "Réseaux sociaux", "connection_status": "SYNTHETIC_DEMO_DATA", "objects": ["Campagnes", "Publications"]},
        {"id": "APP-FB", "name": "Facebook", "family": "Réseaux sociaux", "connection_status": "SYNTHETIC_DEMO_DATA", "objects": ["Campagnes", "Messages"]},
        {"id": "APP-TIKTOK", "name": "TikTok", "family": "Réseaux sociaux", "connection_status": "SYNTHETIC_DEMO_DATA", "objects": ["Campagnes", "Vidéos"]},
        {"id": "APP-ODOO", "name": "Odoo", "family": "CRM et ERP", "connection_status": "SYNTHETIC_DEMO_DATA", "objects": ["Stocks", "Factures", "Dépenses"]},
        {"id": "APP-STRIPE", "name": "Stripe", "family": "Paiements et gestion", "connection_status": "SYNTHETIC_DEMO_DATA", "objects": ["Paiements", "Remboursements"]},
        {"id": "APP-N8N", "name": "n8n", "family": "Automatisation", "connection_status": "SYNTHETIC_DEMO_DATA", "objects": ["Workflows", "Webhooks"]},
        {"id": "APP-NOTION", "name": "Notion", "family": "Documents et organisation", "connection_status": "SYNTHETIC_DEMO_DATA", "objects": ["Procédures", "Tâches"]},
        {"id": "APP-GCAL", "name": "Google Calendar", "family": "Documents et organisation", "connection_status": "SYNTHETIC_DEMO_DATA", "objects": ["Rendez-vous"]},
        {"id": "APP-GITHUB", "name": "GitHub", "family": "Développement", "connection_status": "SYNTHETIC_DEMO_DATA", "objects": ["Dépôts", "Incidents"]},
    ]

    linked_records = {
        "clients": [{"id": "CLI-NOVA-01", "name": "Atelier Lumière SAS", "owner": "Hugo Fontaine", "app": "HubSpot"}],
        "prospects": [{"id": "PRO-NOVA-01", "name": "Maison Verrière", "days_idle": 9, "owner": "Hugo Fontaine", "app": "HubSpot"}],
        "products": [{"id": "PRD-NOVA-01", "name": "Module Capteur Pro", "shopify_stock": 12, "odoo_stock": 7, "app": "Shopify/Odoo"}],
        "orders": [{
            "id": "CMD-NOVA-1001", "client_id": "CLI-NOVA-01", "product_id": "PRD-NOVA-01",
            "amount_eur": 840, "status": "EN_ATTENTE_STOCK", "workflow_id": "WF-ORDER",
            "responsible": "Camille Roux", "app": "Shopify",
        }],
        "expenses": [{"id": "DEP-NOVA-04", "label": "Renouvellement outils marketing", "amount_eur": 1250, "status": "EXAMEN_REQUIS", "responsible": "Hélène Girard", "app": "Odoo"}],
        "support_tickets": [{"id": "TKT-NOVA-19", "client_id": "CLI-NOVA-01", "order_id": "CMD-NOVA-1001", "subject": "Délai livraison", "owner": "Thomas Laurent", "app": "Gmail"}],
        "incidents": [{"id": "INC-NOVA-02", "system": "Connecteur stock Shopify/Odoo", "severity": "MOYENNE", "owner": "Antoine Lefèvre", "app": "GitHub"}],
    }

    workflows = [
        {"id": "WF-ORDER", "name": "Traitement d'une commande", "objective": "Valider, déstocker, facturer et expédier", "inputs": ["Commande Shopify"], "steps": ["Contrôle paiement Stripe", "Vérification stock Odoo", "Préparation colis", "Facture"], "actors": ["Camille Roux", "Romain Blanc"], "agents": ["AGT-LOG", "AGT-FIN"], "tools": ["Shopify", "Stripe", "Odoo"], "rules": ["Blocage si écart stock"], "controls": ["BUILD07"], "outputs": ["Commande expédiée"], "reprise": "Checkpoint étape 2"},
        {"id": "WF-PROSPECT", "name": "Gestion d'un prospect", "objective": "Qualifier et relancer sous 48h", "inputs": ["Lead HubSpot"], "steps": ["Scoring", "Assignation commercial", "Brouillon Gmail", "RDV Calendar"], "actors": ["Hugo Fontaine"], "agents": ["AGT-COM"], "tools": ["HubSpot", "Gmail", "Google Calendar"], "rules": ["Aucune remise > 10%"], "controls": ["BUILD07"], "outputs": ["Devis préparé"], "reprise": "Checkpoint relance"},
        {"id": "WF-SUPPORT", "name": "Traitement d'une demande de support", "objective": "Répondre dans le SLA 24h", "inputs": ["Email Gmail"], "steps": ["Catégorisation", "Vérification commande", "Réponse N1/N2"], "actors": ["Amira Mansouri", "Thomas Laurent"], "agents": ["AGT-SUP"], "tools": ["Gmail", "Shopify"], "rules": ["Escalade si litige"], "controls": ["BUILD07"], "outputs": ["Ticket résolu"], "reprise": "Checkpoint escalade"},
        {"id": "WF-MKT", "name": "Préparation d'une campagne marketing", "objective": "Planifier campagne multicanale", "inputs": ["Brief Notion"], "steps": ["Création visuels", "Planification IG/FB/TikTok", "Validation direction"], "actors": ["Sarah Petit", "Léo Chevalier"], "agents": ["AGT-MKT"], "tools": ["Notion", "Instagram", "Facebook", "TikTok"], "rules": ["Validation humaine obligatoire"], "controls": ["BUILD07"], "outputs": ["Campagne prête"], "reprise": "Checkpoint validation"},
        {"id": "WF-RESTOCK", "name": "Réapprovisionnement", "objective": "Éviter les ruptures de stock", "inputs": ["Seuil Odoo"], "steps": ["Audit écart", "Demande fournisseur", "Validation budget"], "actors": ["Mehdi Benali", "Eva Perrin"], "agents": ["AGT-LOG"], "tools": ["Odoo", "Shopify"], "rules": ["Seuil min 10 unités"], "controls": ["BUILD08"], "outputs": ["Bon réassort candidat"], "reprise": "Checkpoint budget"},
        {"id": "WF-EXPENSE", "name": "Validation d'une dépense", "objective": "Contrôler toute dépense > 500 EUR", "inputs": ["Facture fournisseur"], "steps": ["Vérification pièce", "Contrôle budget", "Approbation DAF"], "actors": ["Hélène Girard", "Pauline André"], "agents": ["AGT-FIN"], "tools": ["Odoo", "Stripe"], "rules": ["Double signature > 1000 EUR"], "controls": ["BUILD07"], "outputs": ["Dépense validée/refusée"], "reprise": "Checkpoint DAF"},
        {"id": "WF-DOCS", "name": "Gestion documentaire", "objective": "Centraliser et tracer les contrats", "inputs": ["Document Drive/Notion"], "steps": ["Classement", "Empreinte SHA-256", "Indexation"], "actors": ["Antoine Lefèvre"], "agents": ["AGT-ADM"], "tools": ["Google Drive", "Notion"], "rules": ["Aucune suppression"], "controls": ["C675/Merkle"], "outputs": ["Document tracé"], "reprise": "Checkpoint index"},
        {"id": "WF-ONBOARD", "name": "Intégration d'un collaborateur", "objective": "Préparer accès et mandats bornés", "inputs": ["Fiche RH"], "steps": ["Création rôle", "Attribution casquettes", "Formation outils"], "actors": ["Claire Moreau", "Antoine Lefèvre"], "agents": ["AGT-ADM"], "tools": ["Notion", "Google Calendar"], "rules": ["Principe moindre privilège"], "controls": ["BUILD01-06"], "outputs": ["Collaborateur intégré"], "reprise": "Checkpoint habilitations"},
        {"id": "WF-INCIDENT", "name": "Gestion d'un incident informatique", "objective": "Diagnostiquer et réparer sans perte", "inputs": ["Alerte GitHub/n8n"], "steps": ["Diagnostic", "Proposition correctif", "Revue sécurité"], "actors": ["Antoine Lefèvre", "Kévin Dupuis"], "agents": ["AGT-DEV"], "tools": ["GitHub", "n8n"], "rules": ["Patch NOT_APPLIED sans EAH"], "controls": ["BUILD09"], "outputs": ["Correctif candidat"], "reprise": "Checkpoint diagnostic"},
        {"id": "WF-BUILD", "name": "Construction d'un nouvel outil", "objective": "Combler un manque fonctionnel via Obsidure", "inputs": ["Besoin métier"], "steps": ["Spécification", "Comparaison 4 options", "Génération labo"], "actors": ["Claire Moreau"], "agents": ["AGT-DEV", "AGT-OPT"], "tools": ["GitHub", "n8n"], "rules": ["NOT_GRANTED sans EAH"], "controls": ["BUILD08", "BUILD09"], "outputs": ["Outil candidat"], "reprise": "Checkpoint labo"},
    ]

    situations = [
        {"id": "SIT-01", "title": "Commandes en attente", "linked_ref": "CMD-NOVA-1001", "severity": "HAUTE", "summary": "La commande CMD-NOVA-1001 (840 EUR) est bloquée pour incohérence de stock.", "recommended_engine": "BUILD07", "workflow_id": "WF-ORDER"},
        {"id": "SIT-02", "title": "Prospects sans suivi", "linked_ref": "PRO-NOVA-01", "severity": "MOYENNE", "summary": "Maison Verrière sans relance depuis 9 jours dans HubSpot.", "recommended_engine": "BUILD07", "workflow_id": "WF-PROSPECT"},
        {"id": "SIT-03", "title": "Incohérence de stock", "linked_ref": "PRD-NOVA-01", "severity": "HAUTE", "summary": "Shopify indique 12 unités mais Odoo en compte 7.", "recommended_engine": "BUILD08", "workflow_id": "WF-RESTOCK"},
        {"id": "SIT-04", "title": "Demande d'autorisation d'un collaborateur", "linked_ref": "COL-07", "severity": "MOYENNE", "summary": "Hugo Fontaine demande une dérogation de remise B2B à 15%.", "recommended_engine": "BUILD07", "workflow_id": "WF-PROSPECT"},
        {"id": "SIT-05", "title": "Conflit de responsabilités", "linked_ref": "SRV-COM / SRV-LOG", "severity": "MOYENNE", "summary": "Chevauchement sur la priorisation des expéditions urgentes.", "recommended_engine": "BUILD08", "workflow_id": "WF-ORDER"},
        {"id": "SIT-06", "title": "Agent utilisant des ressources redondantes", "linked_ref": "AGT-MKT", "severity": "BASSE", "summary": "Double écriture Notion + Google Drive sur les briefs.", "recommended_engine": "BUILD08", "workflow_id": "WF-MKT"},
        {"id": "SIT-07", "title": "Processus contenant des étapes inutiles", "linked_ref": "WF-DOCS", "severity": "BASSE", "summary": "Double saisie manuelle entre Gmail et Notion.", "recommended_engine": "BUILD08", "workflow_id": "WF-DOCS"},
        {"id": "SIT-08", "title": "Dépense nécessitant un examen", "linked_ref": "DEP-NOVA-04", "severity": "HAUTE", "summary": "Dépense de 1250 EUR dépassant le seuil de validation DAF.", "recommended_engine": "BUILD07", "workflow_id": "WF-EXPENSE"},
        {"id": "SIT-09", "title": "Absence d'un responsable", "linked_ref": "COL-13", "severity": "MOYENNE", "summary": "Délégation temporaire requise pour Mehdi Benali.", "recommended_engine": "BUILD07", "workflow_id": "WF-RESTOCK"},
        {"id": "SIT-10", "title": "Logiciel nécessitant une réparation", "linked_ref": "INC-NOVA-02", "severity": "HAUTE", "summary": "Le connecteur de stock Shopify/Odoo perd les mises à jour partielles.", "recommended_engine": "BUILD09", "workflow_id": "WF-INCIDENT"},
        {"id": "SIT-11", "title": "Fonctionnalité manquante", "linked_ref": "WF-BUILD", "severity": "MOYENNE", "summary": "Aucun rapprochement automatique des factures Stripe/Odoo.", "recommended_engine": "BUILD09", "workflow_id": "WF-BUILD"},
        {"id": "SIT-12", "title": "Échec d'une opération nécessitant une reprise", "linked_ref": "CMD-NOVA-1001", "severity": "HAUTE", "summary": "Reprise depuis le checkpoint étape 2 après blocage stock.", "recommended_engine": "BUILD07", "workflow_id": "WF-ORDER"},
    ]

    return {
        "schema": "OBSIDIA_P1_NOVA_COMMERCE_V13",
        "is_synthetic_demo": True,
        "real_external_connections_opened": 0,
        "company": {
            "name": "NOVA Commerce",
            "activity": "Commerce, distribution, e-commerce et services numériques",
            "services_count": len(_SERVICES),
            "collaborators_count": len(collaborators),
            "agents_count": len(agents),
            "apps_count": len(apps),
            "workflows_count": len(workflows),
            "situations_count": len(situations),
        },
        "services": _SERVICES,
        "collaborators": collaborators,
        "agents": agents,
        "apps": apps,
        "linked_records": linked_records,
        "workflows": workflows,
        "situations": situations,
    }


_NOVA_STATE = _build_initial_nova()


def create_empty_nova_organization(name: str, organization_id: str) -> dict[str, Any]:
    """Create an empty, explicitly non-synthetic organization candidate."""
    return {
        "schema": "OBSIDIA_P1_NOVA_COMMERCE_V13",
        "organization_id": organization_id,
        "is_synthetic_demo": False,
        "real_external_connections_opened": 0,
        "company": {
            "name": name,
            "activity": "",
            "services_count": 0,
            "collaborators_count": 0,
            "agents_count": 0,
            "apps_count": 0,
            "workflows_count": 0,
            "situations_count": 0,
        },
        "services": [],
        "business_rules": [],
        "collaborators": [],
        "agents": [],
        "apps": [],
        "linked_records": {},
        "workflows": [],
        "situations": [],
    }


def _refresh_company_counts(state: dict[str, Any]) -> None:
    company = state.get("company")
    if not isinstance(company, dict):
        return
    for key, collection in (
        ("services_count", "services"),
        ("collaborators_count", "collaborators"),
        ("agents_count", "agents"),
        ("apps_count", "apps"),
        ("workflows_count", "workflows"),
        ("situations_count", "situations"),
    ):
        company[key] = len(state.get(collection) or [])


def get_nova_commerce_state(state: dict[str, Any] | None = None) -> dict[str, Any]:
    return copy.deepcopy(state if state is not None else _NOVA_STATE)


def update_nova_organization(state: dict[str, Any], updates: dict[str, Any]) -> dict[str, Any]:
    company = state.setdefault("company", {})
    for key in ("name", "activity"):
        value = updates.get(key)
        if isinstance(value, str) and value.strip():
            company[key] = value.strip()
    service_name = str(updates.get("add_service", "")).strip()
    if service_name and not any((s.get("name") if isinstance(s, dict) else s) == service_name for s in state.setdefault("services", [])):
        state["services"].append({"id": f"SRV-{uuid.uuid4().hex[:8].upper()}", "name": service_name, "record_state": "CANDIDATE"})
    rule = str(updates.get("add_business_rule", "")).strip()
    if rule and rule not in state.setdefault("business_rules", []):
        state["business_rules"].append(rule)
    _refresh_company_counts(state)
    return copy.deepcopy(state)


def create_nova_collaborator(name: str, role: str, service: str, state: dict[str, Any]) -> dict[str, Any]:
    collaborator = {
        "id": f"COL-{uuid.uuid4().hex[:10].upper()}",
        "name": name,
        "role": role,
        "service": service,
        "hats": [],
        "transversal_responsibility": "",
        "mandate_candidate": "",
        "record_state": "CANDIDATE",
    }
    state.setdefault("collaborators", []).append(collaborator)
    _refresh_company_counts(state)
    return copy.deepcopy(collaborator)


def create_nova_agent(name: str, role: str, objective: str, restrictions: str, state: dict[str, Any]) -> dict[str, Any]:
    agent = {
        "id": f"AGT-{uuid.uuid4().hex[:10].upper()}",
        "name": name,
        "role": role,
        "objective": objective,
        "active_mission": "",
        "restrictions": restrictions,
        "usable_tools": [],
        "state": "CONFIGURATION_CANDIDATE",
        "runtime_connected": False,
        "qualified": False,
    }
    state.setdefault("agents", []).append(agent)
    _refresh_company_counts(state)
    return copy.deepcopy(agent)


def create_nova_workflow(name: str, objective: str, state: dict[str, Any]) -> dict[str, Any]:
    workflow = {
        "id": f"WF-{uuid.uuid4().hex[:10].upper()}",
        "name": name,
        "objective": objective,
        "inputs": [],
        "steps": [],
        "actors": [],
        "agents": [],
        "tools": [],
        "rules": [],
        "outputs": [],
        "graph_nodes": [],
        "graph_edges": [],
        "record_state": "CANDIDATE",
    }
    state.setdefault("workflows", []).append(workflow)
    _refresh_company_counts(state)
    return copy.deepcopy(workflow)


def reset_nova_commerce_state(confirm: bool = False) -> dict[str, Any]:
    if not confirm:
        return {"ok": False, "status": "CONFIRMATION_REQUIRED", "message": "Confirmez la réinitialisation de NOVA Commerce."}
    global _NOVA_STATE
    _NOVA_STATE = _build_initial_nova()
    return {"ok": True, "status": "NOVA_DEMO_RESET", "state": get_nova_commerce_state()}


def update_nova_workflow(workflow_id: str, updates: dict[str, Any], state: dict[str, Any] | None = None) -> dict[str, Any]:
    target = state if state is not None else _NOVA_STATE
    for wf in target["workflows"]:
        if wf["id"] == workflow_id:
            for k in ("name", "objective", "steps", "actors", "agents", "tools", "rules", "graph_nodes", "graph_edges"):
                if k in updates:
                    wf[k] = updates[k]
            return {"ok": True, "workflow": copy.deepcopy(wf)}
    return {"ok": False, "reason": "WORKFLOW_NOT_FOUND"}


def update_nova_agent(agent_id: str, updates: dict[str, Any], state: dict[str, Any] | None = None) -> dict[str, Any]:
    target = state if state is not None else _NOVA_STATE
    for ag in target["agents"]:
        if ag["id"] == agent_id:
            for k in ("role", "objective", "active_mission", "restrictions", "usable_tools"):
                if k in updates:
                    ag[k] = updates[k]
            return {"ok": True, "agent": copy.deepcopy(ag)}
    return {"ok": False, "reason": "AGENT_NOT_FOUND"}


def update_nova_collaborator(col_id: str, updates: dict[str, Any], state: dict[str, Any] | None = None) -> dict[str, Any]:
    target = state if state is not None else _NOVA_STATE
    for col in target["collaborators"]:
        if col["id"] == col_id:
            for k in ("role", "service", "hats", "transversal_responsibility", "mandate_candidate"):
                if k in updates:
                    value = updates[k]
                    if k == "hats" and isinstance(value, str):
                        value = [item.strip() for item in value.split(",") if item.strip()]
                    col[k] = value
            return {"ok": True, "collaborator": copy.deepcopy(col)}
    return {"ok": False, "reason": "COLLABORATOR_NOT_FOUND"}

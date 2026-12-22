#!/usr/bin/env python3
"""OBSIDIA P1 — terminal produit (NON SOUVERAIN).

Même API locale que l'interface, mêmes règles, aucun pouvoir en plus.

Garanties (par construction) :
  - bibliothèque standard uniquement, aucun sous-processus ;
  - n'appelle que le serveur local (127.0.0.1 / localhost) ;
  - lectures, plus un seul envoi : lancer un processus EN LECTURE SEULE ;
  - aucun --apply / --deploy / --act : ces options n'existent pas ;
  - le terminal ne décide rien : l'autorité reste KX108.

Exemples :
  obsidia sante
  obsidia etat                       # les 27 fonctions et leur statut
  obsidia etat --detail C04
  obsidia connexions
  obsidia organisation
  obsidia processus liste
  obsidia processus lancer "Lire mes dépôts GitHub"
  obsidia noyau                      # état des rails KX108
  obsidia demande WORLD_ACTION       # demande au noyau (réponse HOLD attendue)
  obsidia preuves racine <sha256> <sha256>
  obsidia parler ["phrase"]          # parler à Brody (sans phrase : conversation), comme dans l'Atelier
  obsidia obsidure f.py Classe nom:str [--appliquer]   # aperçu, ou écriture réelle dans l'espace de travail
  obsidia atelier etat|garder|annuler   # espace de travail d'Obsidure
  obsidia outils "phrase"            # mémoire, avis Sigma, preuves, chantiers
  obsidia labo retester CAP-DOSSIER  # geste réel de labo, confirmation OUI
  obsidia chantiers                  # vos chantiers actifs
  obsidia suite [ID]                 # que faire ensuite, avec quel outil, où
  obsidia travailler ID              # Obsidia prépare le dossier (Qwen seulement avec --qwen)
  obsidia gouverner ID "action"      # parcours gouverné ; le noyau décide (HOLD = suspendue)
  obsidia journal [ID]               # actions déjà proposées
  obsidia approbations               # demandes à approuver (Fondateur)
  obsidia approuver APR-XXXXXXXX     # confirmation humaine, au terminal
  obsidia github depots
  obsidia gmail messages --max 5
  obsidia --espace client connexions
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
from typing import Any, Callable

DEFAULT_URL = "http://127.0.0.1:8413"
LOOPBACK = {"127.0.0.1", "localhost", "::1", "[::1]"}
SPACES = {"client": "CLIENT", "fondateur": "FOUNDER"}
READY_APPS = {"APP-GITHUB": "GitHub", "APP-GMAIL": "Gmail", "APP-OLLAMA": "Ollama"}
STEP_LABEL = {"OK": "réussie", "FAILED": "échec", "SKIPPED": "ignorée", "NEEDS_INPUT": "à compléter", "NOT_AVAILABLE": "non disponible"}
OUTCOME_LABEL = {"COMPLETED": "terminé", "FAILED": "échec", "INCOMPLETE": "incomplet"}


class CliError(Exception):
    pass


Caller = Callable[[str, str, str, "dict[str, Any] | None"], Any]


def _founder_header(environment: str) -> dict[str, str]:
    """Clé locale du Fondateur, si le serveur a été lancé avec la séparation des espaces."""
    path = os.environ.get("OBSIDIA_FOUNDER_ACCESS_FILE", "").strip()
    if environment != "FOUNDER" or not path or not os.path.isfile(path):
        return {}
    with open(path, encoding="ascii") as handle:
        return {"X-Obsidia-Founder-Key": handle.read().strip()}


def make_caller(base: str, environment: str) -> Caller:
    host = urllib.parse.urlparse(base).hostname or ""
    if host not in LOOPBACK:
        raise CliError("Ce terminal ne parle qu'au serveur local (127.0.0.1 ou localhost).")

    def call(_env: str, method: str, path: str, body: "dict[str, Any] | None" = None) -> Any:
        data = json.dumps(body).encode("utf-8") if body is not None else None
        request = urllib.request.Request(base.rstrip("/") + path, data=data, method=method,
                                         headers={"X-Obsidia-Environment": environment, "Content-Type": "application/json", **_founder_header(environment)})
        try:
            with urllib.request.urlopen(request, timeout=30) as response:  # noqa: S310 (boucle locale vérifiée ci-dessus)
                return json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            detail: Any = ""
            try:
                detail = json.loads(exc.read().decode("utf-8")).get("detail", "")
            except Exception:
                pass
            reason = detail.get("reason") if isinstance(detail, dict) else detail
            raise CliError(f"Le serveur a refusé (HTTP {exc.code}) : {reason or 'sans détail'}") from exc
        except urllib.error.URLError as exc:
            raise CliError("Serveur injoignable. Lancez-le avec START_P1_PRODUCT.ps1, puis réessayez.") from exc

    return call


def out(text: str = "") -> None:
    sys.stdout.write(text + "\n")


def cut(text: str, width: int) -> str:
    text = " ".join(str(text).split())
    return text if len(text) <= width else text[: width - 1] + "…"


# ---------------------------------------------------------------- commandes
def cmd_sante(call: Caller, env: str, args: argparse.Namespace) -> Any:
    data = call(env, "GET", "/api/health")
    if args.json:
        return data
    out(f"Serveur : {data.get('status')}  ·  produit : {data.get('product')}")
    out(f"Autorité de décision : {data.get('decision_authority')}  ·  autorité de l'interface : {data.get('frontend_authority')}")
    out(f"Mise en production : {data.get('release')}  ·  noyau inchangé : {data.get('kx108_authority_unchanged')}")
    return None


def cmd_etat(call: Caller, env: str, args: argparse.Namespace) -> Any:
    data = call(env, "GET", "/api/v16/capability-matrix")
    rows = data["capabilities"]
    if args.json:
        return data
    if args.detail:
        row = next((r for r in rows if r["id"].lower() == args.detail.lower()), None)
        if not row:
            raise CliError(f"Fonction inconnue : {args.detail}")
        out(f"{row['id']} — {row['capability']}")
        out(f"Domaine : {row['domain']}  ·  statut : {row['status_in_P1']}  ·  accès : {row['client_access']}")
        out(f"\nObservé  : {row['evidence_observed']}")
        out(f"\nLimite   : {row['limit']}")
        out(f"\nSources  : {row['source_documents']}  ·  production : {row['operational_authorization']}")
        return None
    out(f"État des fonctions au {data['status_date']} — production : {data['production_authorization']} (aucune fonction n'est autorisée)")
    for status, count in data["counts"].items():
        out(f"  {count:>2}  {status}")
    out("")
    for row in rows:
        if args.statut and args.statut.lower() not in row["status_in_P1"].lower():
            continue
        out(f"{row['id']:<4} {cut(row['status_in_P1'], 36):<36} {cut(row['capability'], 70)}")
    return None


def cmd_connexions(call: Caller, env: str, args: argparse.Namespace) -> Any:
    data = call(env, "GET", f"/api/v13/connectors/catalog?environment={env}")
    apps = [a for a in data["apps"] if a["app_id"] in READY_APPS]
    if args.json:
        return apps
    labels = {"AUTHENTICATED_READ_ONLY": "connecté", "LOCAL_SERVICE_REACHABLE_READ_ONLY": "détecté", "LOCAL_SERVICE_NOT_REACHABLE": "non lancé",
              "USER_CONSENT_REQUIRED": "autorisation Google à donner", "REAUTHORIZATION_REQUIRED": "reconnexion nécessaire"}
    for app in apps:
        out(f"{READY_APPS[app['app_id']]:<8} {labels.get(app.get('readiness_state', ''), 'pas encore connecté')}")
    out(f"\n{len(data['apps']) - len(apps)} autres applications : non disponibles pour l'instant.")
    return None


def cmd_organisation(call: Caller, env: str, args: argparse.Namespace) -> Any:
    data = call(env, "GET", "/api/v13/nova")
    if args.json:
        return data
    company = data["company"]
    out(f"{company['name']}  ({'exemple' if data.get('is_synthetic_demo') else 'organisation réelle'})")
    out(f"Services : {', '.join(s['name'] for s in data['services']) or 'aucun'}")
    out(f"Personnes : {len(data['collaborators'])}  ·  assistants : {len(data['agents'])}  ·  processus : {len(data['workflows'])}")
    return None


def find_workflow(call: Caller, env: str, ref: str) -> dict[str, Any]:
    workflows = call(env, "GET", "/api/v13/nova")["workflows"]
    exact = [w for w in workflows if w["id"].lower() == ref.lower() or w["name"].lower() == ref.lower()]
    found = exact or [w for w in workflows if w["name"].lower().startswith(ref.lower())]
    if len(found) != 1:
        names = ", ".join(w["name"] for w in workflows) or "aucun"
        raise CliError(f"Processus introuvable ou ambigu : « {ref} ». Disponibles : {names}")
    return found[0]


def cmd_processus(call: Caller, env: str, args: argparse.Namespace) -> Any:
    if args.action == "liste":
        workflows = call(env, "GET", "/api/v13/nova")["workflows"]
        if args.json:
            return workflows
        for w in workflows:
            out(f"{w['id']:<16} {cut(w['name'], 40):<40} {len(w.get('graph_nodes') or [])} étape(s)")
        if not workflows:
            out("Aucun processus.")
        return None
    if not args.ref:
        raise CliError("Indiquez le processus à lancer : obsidia processus lancer <nom ou identifiant>")
    workflow = find_workflow(call, env, args.ref)
    run = call(env, "POST", f"/api/v16/workflows/{workflow['id']}/run", {"environment": env})["run"]
    if args.json:
        return run
    out(f"Processus « {run['workflow_name']} » — {OUTCOME_LABEL.get(run['outcome'], run['outcome'])}  (lecture seule, aucun effet réel)")
    for index, step in enumerate(run["steps"], 1):
        out(f"\n{index}. {step['label'] or 'Étape'} — {STEP_LABEL.get(step['status'], step['status'])}")
        out(f"   {step['message']}")
        for line in step["lines"]:
            out(f"   · {cut(line, 90)}")
    return None


def cmd_github(call: Caller, env: str, args: argparse.Namespace) -> Any:
    data = call(env, "GET", f"/api/v16/github/repositories?environment={env}&page=1")
    repos = data["repositories"][: args.max]
    if args.json:
        return repos
    for repo in repos:
        out(f"{repo['full_name']:<50} {'privé' if repo['private'] else 'public'}")
    out(f"\n{len(repos)} affiché(s){' (il y en a d’autres)' if data.get('has_more') or len(data['repositories']) > len(repos) else ''}.")
    return None


def cmd_gmail(call: Caller, env: str, args: argparse.Namespace) -> Any:
    query = {"environment": env, "max_results": str(args.max)}
    if args.recherche:
        query["q"] = args.recherche
    data = call(env, "GET", f"/api/v16/gmail/messages?{urllib.parse.urlencode(query)}")
    if args.json:
        return data
    for message in data["messages"]:
        out(f"{cut(message.get('date', ''), 25):<26} {cut(message.get('from', ''), 32):<33} {cut(message.get('subject') or '(sans objet)', 60)}")
    out(f"\n{len(data['messages'])} message(s), lecture seule.")
    return None


OPERATIONS = ("CREATE_TARGET_FROM_SOURCE", "UPDATE_TARGET_FROM_SOURCE", "WORLD_ACTION")


def cmd_noyau(call: Caller, env: str, args: argparse.Namespace) -> Any:
    data = call(env, "GET", "/api/v16/kx108/status")
    if args.json:
        return data
    out(f"Noyau : {'joignable' if data['connected'] else 'NON joignable'}  ·  autorité : {data['decision_authority']}  ·  interface : {data['frontend_authority']}")
    for key, value in data["capabilities"].items():
        if key in {"runtime", "decision_authority", "engine", "target_mutated"}:
            continue
        out(f"  {key:<24} {value}")
    return None


def cmd_demande(call: Caller, env: str, args: argparse.Namespace) -> Any:
    data = call(env, "POST", "/api/governed/execute-attempt", {"operation": args.operation})
    verdict = data["native_verdict"]
    if args.json:
        return data
    out(f"Demande « {args.operation} » — réponse du noyau : {verdict['status']}")
    out(f"  raison : {verdict.get('reason')}")
    out(f"  action autorisée : {'oui' if verdict.get('execution_authorized') else 'non'}  ·  cible modifiée : {'oui' if verdict.get('target_mutated') else 'non'}  ·  ticket émis : {'oui' if verdict.get('action_ticket_issued') else 'non'}")
    out(f"  trace : {data['op_id']}  ·  autorité : KX108 seul")
    return None


def cmd_preuves(call: Caller, env: str, args: argparse.Namespace) -> Any:
    data = call(env, "POST", "/api/audit/merkle", {"digests": args.digests})
    result = data["result"]
    if args.json:
        return data
    if result.get("status") != "MERKLE_ROOT_COMPUTED_READ_ONLY":
        raise CliError(f"Racine non calculée : {result.get('reason') or result.get('status')} (64 caractères hexadécimaux par empreinte)")
    out(f"Racine de Merkle ({result['count']} empreinte(s), lecture seule) :\n{result['root']}")
    return None


# ---------------------------------------------------------------- approbations (Fondateur)
def cmd_approbations(call: Caller, env: str, args: argparse.Namespace) -> Any:
    data = call(env, "GET", f"/api/v16/approvals?environment={env}")
    items = data["approvals"]
    if args.json:
        return items
    labels = {"PENDING": "en attente", "CONFIRMED": "approuvée", "REFUSED": "refusée", "EXPIRED": "expirée"}
    if not items:
        out("Aucune demande d'approbation. Créez-en une dans l'interface : Approbations > Nouvelle demande.")
        return None
    for item in items:
        out(f"{item['id']}  {labels.get(item['status'], item['status']):<11} {cut(item['subject'], 70)}")
    out("\nPour répondre à une demande en attente : obsidia approuver <ID>   ou   obsidia refuser <ID>")
    return None


def cmd_decider(call: Caller, env: str, args: argparse.Namespace, decision: str) -> Any:
    ch = call(env, "GET", f"/api/v16/approvals/{urllib.parse.quote(args.id)}/challenge?environment={env}")
    out(f"Demande {ch['id']} (valable jusqu'au {ch['expires_at'][:16].replace('T', ' ')} UTC)")
    out(f"  Objet     : {ch['subject']}")
    if ch.get("details"):
        out(f"  Détails   : {ch['details']}")
    out(f"  Empreinte : {ch['subject_sha256']}")
    out("")
    out("Ceci est une confirmation humaine au terminal. Ce n'est PAS une signature cryptographique")
    out("et cela n'autorise rien : le noyau KX108 reste seul décideur.")
    verb = "APPROUVER" if decision == "APPROVE" else "REFUSER"
    try:
        typed = input(f"Pour confirmer, tapez exactement « {verb} {ch['nonce']} » (Entrée seule = annuler) : ")
    except (EOFError, KeyboardInterrupt):
        typed = ""
    if not typed.strip():
        out("Annulé. Rien n'a été enregistré.")
        return None
    res = call(env, "POST", f"/api/v16/approvals/{urllib.parse.quote(args.id)}/confirm",
               {"environment": env, "decision": decision, "typed": typed})
    out(f"Enregistré : {res['approval']['status']} par {res['approval'].get('decided_by', '?')}.")
    return None


def cmd_approuver(call: Caller, env: str, args: argparse.Namespace) -> Any:
    return cmd_decider(call, env, args, "APPROVE")


def cmd_refuser(call: Caller, env: str, args: argparse.Namespace) -> Any:
    return cmd_decider(call, env, args, "REFUSE")


# ---------------------------------------------------------------- chantiers (mêmes réponses que la page « Piloter »)
EFFETS = {"creer": "CREATE_TARGET_FROM_SOURCE", "modifier": "UPDATE_TARGET_FROM_SOURCE", "monde": "WORLD_ACTION"}


def cmd_chantiers(call: Caller, env: str, args: argparse.Namespace) -> Any:
    data = call(env, "GET", f"/api/v16/convergence/worksites?environment={env}")
    if args.json:
        return data
    c = data["counts"]
    out(f"{sum(c.values())} chantiers actifs : {c['DOING']} en cours, {c['REVIEW']} à contrôler, {c['TODO']} à faire.")
    for i in data["items"]:
        p = i["progress"]
        out(f"  {i['id']}  [{i['status_label']:<12}] {cut(i['title'], 58):<58} {p['reprises']}/{p['total']} capacités reprises")
    out("\nPour savoir quoi faire : obsidia suite <ID>   (ou obsidia suite pour tous)")
    return None


def cmd_suite(call: Caller, env: str, args: argparse.Namespace) -> Any:
    query = f"&site_id={urllib.parse.quote(args.id)}" if args.id else ""
    data = call(env, "GET", f"/api/v16/convergence/next?environment={env}{query}")
    if args.json:
        return data
    for item in data["items"][: (1 if args.id else args.max)]:
        out("\n".join(item["text"]))
        out("")
    return None


def cmd_travailler(call: Caller, env: str, args: argparse.Namespace) -> Any:
    data = call(env, "POST", f"/api/v16/convergence/work?environment={env}", {"site_id": args.id, "with_qwen": bool(args.qwen)})
    if args.json:
        return data
    out(data["summary"])
    for line in data["lines"]:
        out(f"  - {line}")
    out(f"Fait par Obsidia (capacités reprises), non attesté. Code anti-modification : {data.get('seal')}")
    if data.get("qwen"):
        out("Qwen (secondaire) : " + str(data["qwen"].get("answer") or "n'a pas répondu"))
    if data.get("suggested_action"):
        out(f"Action conseillée : {data['suggested_action']['text']}\n  -> obsidia gouverner {args.id} \"{data['suggested_action']['text']}\" --effet creer")
    return None


def cmd_gouverner(call: Caller, env: str, args: argparse.Namespace) -> Any:
    data = call(env, "POST", f"/api/v16/convergence/govern?environment={env}", {"site_id": args.id, "action": args.action, "effect": EFFETS[args.effet]})
    if args.json:
        return data
    out(f"Action : {data['action']}  ({data['effect_label']})")
    for st in data["steps"]:
        out(f"  {st['n']}. {st['name']} : {st['result']}")
    out(f"Preuve (code) : {data.get('seal')}  ·  trace : {data.get('op_id')}  ·  autorité : KX108 seul")
    return None


def cmd_journal(call: Caller, env: str, args: argparse.Namespace) -> Any:
    query = f"&site_id={urllib.parse.quote(args.id)}" if args.id else ""
    data = call(env, "GET", f"/api/v16/convergence/governed?environment={env}{query}")
    if args.json:
        return data
    if not data["items"]:
        out("Aucune action gouvernée pour l'instant.")
    for g in data["items"][: args.max]:
        out(f"{g['at']}  {g['site_id']}  {g['status']}{' (suspendue)' if g['suspended'] else ''}  {cut(g['action'], 70)}  preuve {str(g.get('seal'))[:12]}")
    return None


# ---------------------------------------------------------------- parler, obsidure, labo
def _say(call: Caller, env: str, text: str, as_json: bool) -> Any:
    data = call(env, "POST", f"/api/v16/atelier/say?environment={env}", {"message": text})
    if as_json:
        return data
    reply = data["reply"]
    out(f"Brody : {reply['text']}")
    if reply.get("engines"):
        out(f"  (utilisé : {', '.join(reply['engines'][:6])})")
    plan = reply.get("plan")
    if plan:
        for name, code in plan["files"].items():
            out(f"--- {name} (pas encore écrit) ---\n{code}")
        out(f"Obsidure écrirait dans : {plan['root']}")
        if not sys.stdin.isatty():
            out("Pour écrire : relancez cette phrase dans un terminal, ou utilisez l'Atelier.")
            return None
        try:
            answer = input("Tapez OUI pour écrire ces fichiers : ").strip()
        except EOFError:
            answer = ""
        if answer != "OUI":
            out("Rien n'a été écrit.")
            return None
        done = call(env, "POST", f"/api/v16/workspace/apply?environment={env}", {"confirm_token": plan["confirm_token"]})
        out(f"Écrit : {', '.join(done['written'])}  ·  contrôle : {'le code compile' if done['checks']['compiles'] else 'PROBLÈME'}.  Pour garder : obsidia atelier garder  ·  annuler : obsidia atelier annuler")
    return None


def cmd_outils(call: Caller, env: str, args: argparse.Namespace) -> Any:
    """Une phrase au routeur d'outils d'Obsidia (mémoire, avis Sigma, preuves, code anti-modification, chantiers), lecture seule."""
    data = call(env, "POST", f"/api/v16/convergence/pilot?environment={env}", {"message": " ".join(args.texte)})
    if args.json:
        return data
    out(f"[{data['label']}] {data['answer']}")
    for line in data.get("details") or []:
        out(f"  - {line}")
    return None


def cmd_parler(call: Caller, env: str, args: argparse.Namespace) -> Any:
    """Une phrase (ou une conversation) avec Brody : la conversation est gardée et partagée avec l'Atelier. Lecture seule."""
    if args.texte:
        return _say(call, env, " ".join(args.texte), args.json)
    out("Conversation avec Brody (la même que dans l'Atelier, lecture seule). Ligne vide ou « fin » pour quitter.")
    while True:
        try:
            line = input("vous > ").strip()
        except EOFError:
            return None
        if not line or line.lower() in {"fin", "quitter", "exit"}:
            return None
        _say(call, env, line, False)


def _workspace_show(state: "dict[str, Any]") -> None:
    out(f"Espace de travail : {state['root']}")
    for line in state["pending"]:
        out(f"  non gardé : {line}")
    if state["has_changes"]:
        out(state["diff"] or state["diff_stat"])


def cmd_atelier(call: Caller, env: str, args: argparse.Namespace) -> Any:
    """Espace de travail réel d'Obsidure : état, garder (commit local), annuler."""
    if args.geste == "etat":
        state = call(env, "GET", f"/api/v16/workspace?environment={env}")
        if args.json:
            return state
        _workspace_show(state)
        out(f"{len(state['files'])} fichier(s) ; gardé : {state['history'][0] if state['history'] else 'rien'}")
        return None
    if args.geste == "garder":
        res = call(env, "POST", f"/api/v16/workspace/keep?environment={env}", {"message": args.message})
        out("Gardé dans l'espace de travail (commit local, rien n'est envoyé)." if res["ok"] else "Rien à garder.")
        return None
    if not sys.stdin.isatty():
        raise CliError("Annulation impossible hors d'un terminal : lancez la commande vous-même pour confirmer.")
    try:
        answer = input("Annuler les changements non gardés ? Tapez OUI : ").strip()
    except EOFError:
        answer = ""
    if answer != "OUI":
        out("Rien n'a été fait.")
        return None
    call(env, "POST", f"/api/v16/workspace/undo?environment={env}")
    out("Annulé : l'espace de travail est revenu à son dernier état gardé.")
    return None


def cmd_obsidure(call: Caller, env: str, args: argparse.Namespace) -> Any:
    """Aperçu du code qu'Obsidure produirait pour une classe simple (rien n'est écrit)."""
    fields = []
    for spec in args.champs:
        name, _, ann = spec.partition(":")
        fields.append({"name": name, "annotation": ann or "str"})
    if args.appliquer:
        plan = call(env, "POST", f"/api/v16/workspace/plan?environment={env}", {"path": args.fichier, "class_name": args.classe, "docstring": args.description, "fields": fields})
        for name, code in plan["files"].items():
            out(f"--- {name} (pas encore écrit) ---\n{code}")
        out(f"Obsidure va écrire dans : {plan['root']}")
        if not sys.stdin.isatty():
            raise CliError("Confirmation impossible hors d'un terminal : lancez la commande vous-même.")
        try:
            answer = input("Tapez OUI pour écrire ces fichiers : ").strip()
        except EOFError:
            answer = ""
        if answer != "OUI":
            out("Annulé : rien n'a été écrit.")
            return None
        done = call(env, "POST", f"/api/v16/workspace/apply?environment={env}", {"confirm_token": plan["confirm_token"]})
        out(f"Écrit : {', '.join(done['written'])}  ·  contrôle : {'le code compile' if done['checks']['compiles'] else 'PROBLÈME'}  ·  trace : {done['op_id']}")
        for problem in done["checks"]["problems"]:
            out(f"  {problem}")
        out("Pour garder : obsidia atelier garder   ·   pour annuler : obsidia atelier annuler   ·   pour voir : obsidia atelier etat")
        return None
    data = call(env, "POST", f"/api/v16/convergence/compile-preview?environment={env}", {"path": args.fichier, "class_name": args.classe, "docstring": args.description, "fields": fields})
    if args.json:
        return data
    res = data.get("result") or {}
    if not res.get("ok"):
        raise CliError(f"Refusé par le compilateur : {res.get('reason')}")
    out("Code qu'Obsidure produirait (aperçu, rien n'est écrit) :\n")
    out("\n".join(d["preview"] for d in res["deltas"]))
    return None


def _confirm_lab(call: Caller, env: str, kind: str, params: "dict[str, str]", as_json: bool) -> Any:
    plan = call(env, "POST", f"/api/v16/lab/plan?environment={env}", {"kind": kind, "params": params})
    out("Ce qui va se passer :")
    for line in plan["lines"]:
        out(f"  - {line}")
    out("  - Dépôt de laboratoire seulement. Aucun commit, aucun envoi ailleurs.")
    if not sys.stdin.isatty():
        raise CliError("Confirmation impossible : lancez cette commande dans un terminal pour répondre à la question.")
    try:
        answer = input("Tapez OUI pour confirmer : ").strip()
    except EOFError:
        answer = ""
    if answer != "OUI":
        out("Annulé : rien n'a été fait.")
        return None
    res = call(env, "POST", f"/api/v16/lab/run?environment={env}", {"confirm_token": plan["confirm_token"]})
    if as_json:
        return res
    out(("Fait." if res["ok"] else f"Échec (code {res['exit_code']}).") + f"  Preuve : {res.get('seal')}  ·  trace : {res.get('op_id')}")
    for line in res["output_tail"]:
        out(f"  {line}")
    return None


def cmd_labo(call: Caller, env: str, args: argparse.Namespace) -> Any:
    if args.geste == "retester":
        return _confirm_lab(call, env, "retest", {"capability_dir": args.cible}, args.json)
    if args.geste == "importer-dossier":
        return _confirm_lab(call, env, "import_local", {"path": args.cible, "label": args.nom}, args.json)
    return _confirm_lab(call, env, "import_github", {"repo": args.cible, "label": args.nom}, args.json)


# ---------------------------------------------------------------- analyse
def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="obsidia", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--espace", choices=sorted(SPACES), default=os.environ.get("OBSIDIA_ESPACE", "fondateur"), help="espace utilisé (défaut : fondateur)")
    parser.add_argument("--url", default=os.environ.get("OBSIDIA_URL", DEFAULT_URL), help=f"serveur local (défaut : {DEFAULT_URL})")
    parser.add_argument("--json", action="store_true", help="sortie JSON brute")
    sub = parser.add_subparsers(dest="commande", required=True)
    sub.add_parser("sante", help="état du serveur et autorités").set_defaults(func=cmd_sante)
    etat = sub.add_parser("etat", help="les 27 fonctions et leur statut")
    etat.add_argument("--statut", help="filtre sur le statut (ex. partielle, qualifiée, envisagée)")
    etat.add_argument("--detail", metavar="ID", help="détail d'une fonction (ex. C04)")
    etat.set_defaults(func=cmd_etat)
    sub.add_parser("connexions", help="applications connectées").set_defaults(func=cmd_connexions)
    sub.add_parser("organisation", help="organisation de l'espace").set_defaults(func=cmd_organisation)
    proc = sub.add_parser("processus", help="liste ou lance un processus (lecture seule)")
    proc.add_argument("action", choices=["liste", "lancer"])
    proc.add_argument("ref", nargs="?", help="nom ou identifiant du processus")
    proc.set_defaults(func=cmd_processus)
    sub.add_parser("noyau", help="état des rails du noyau KX108").set_defaults(func=cmd_noyau)
    dem = sub.add_parser("demande", help="demander une opération au noyau (aucune exécution)")
    dem.add_argument("operation", choices=OPERATIONS)
    dem.set_defaults(func=cmd_demande)
    pre = sub.add_parser("preuves", help="racine de preuve (lecture seule)")
    pre.add_argument("action", choices=["racine"])
    pre.add_argument("digests", nargs="+", metavar="SHA256")
    pre.set_defaults(func=cmd_preuves)
    gh = sub.add_parser("github", help="GitHub (lecture seule)")
    gh.add_argument("action", choices=["depots"])
    gh.add_argument("--max", type=int, default=20)
    gh.set_defaults(func=cmd_github)
    gm = sub.add_parser("gmail", help="Gmail (lecture seule)")
    gm.add_argument("action", choices=["messages"])
    gm.add_argument("--max", type=int, default=5)
    gm.add_argument("--recherche")
    gm.set_defaults(func=cmd_gmail)
    pa = sub.add_parser("parler", help="parler à Brody (une phrase, ou une conversation sans argument) ; même conversation que l'Atelier")
    pa.add_argument("texte", nargs="*", help="votre phrase (vide : conversation)")
    pa.set_defaults(func=cmd_parler)
    ob = sub.add_parser("obsidure", help="aperçu du code qu'Obsidure produirait pour une classe (rien n'est écrit)")
    ob.add_argument("fichier", help="ex. periphery/exemple.py")
    ob.add_argument("classe")
    ob.add_argument("champs", nargs="*", help="champ:type (str, int, float, bool), ex. nom:str age:int")
    ob.add_argument("--description", default="Module d'exemple.")
    ob.add_argument("--appliquer", action="store_true", help="écrire réellement dans l'espace de travail (après confirmation OUI)")
    ob.set_defaults(func=cmd_obsidure)
    at = sub.add_parser("atelier", help="espace de travail réel d'Obsidure : etat, garder, annuler")
    at.add_argument("geste", choices=["etat", "garder", "annuler"])
    at.add_argument("--message", default="Travail Obsidure confirmé", help="texte du « garder »")
    at.set_defaults(func=cmd_atelier)
    ou = sub.add_parser("outils", help="une phrase au routeur d'outils (mémoire, Sigma, preuves, chantiers), lecture seule")
    ou.add_argument("texte", nargs="+")
    ou.set_defaults(func=cmd_outils)
    lb = sub.add_parser("labo", help="geste RÉEL de laboratoire (OBSIDIA_UNIFIED seulement), après confirmation OUI")
    lb.add_argument("geste", choices=["retester", "importer-dossier", "importer-github"])
    lb.add_argument("cible", help="retester : dossier de la capacité ; importer-dossier : chemin ; importer-github : Eaubin08/depot")
    lb.add_argument("--nom", default="", help="nom de l'instantané (importations)")
    lb.set_defaults(func=cmd_labo)
    sub.add_parser("chantiers", help="vos chantiers actifs").set_defaults(func=cmd_chantiers)
    su = sub.add_parser("suite", help="que faire ensuite, avec quel outil, où (comme la page Piloter)")
    su.add_argument("id", nargs="?", default="", metavar="ID", help="chantier (sinon : tous)")
    su.add_argument("--max", type=int, default=8, help="nombre de chantiers affichés")
    su.set_defaults(func=cmd_suite)
    tr = sub.add_parser("travailler", help="Obsidia prépare le dossier du chantier (capacités reprises, lecture seule)")
    tr.add_argument("id", metavar="ID")
    tr.add_argument("--qwen", action="store_true", help="faire mettre en forme par Qwen (secondaire)")
    tr.set_defaults(func=cmd_travailler)
    go = sub.add_parser("gouverner", help="faire passer une action par la gouvernance (le noyau décide ; HOLD = suspendue)")
    go.add_argument("id", metavar="ID")
    go.add_argument("action", help="l'action proposée, entre guillemets")
    go.add_argument("--effet", choices=sorted(EFFETS), default="creer", help="creer, modifier ou monde (défaut : creer)")
    go.set_defaults(func=cmd_gouverner)
    jo = sub.add_parser("journal", help="actions gouvernées déjà proposées")
    jo.add_argument("id", nargs="?", default="", metavar="ID")
    jo.add_argument("--max", type=int, default=10)
    jo.set_defaults(func=cmd_journal)
    sub.add_parser("approbations", help="demandes d'approbation du Fondateur").set_defaults(func=cmd_approbations)
    for name, func, text in (("approuver", cmd_approuver, "approuver une demande (confirmation au terminal)"),
                             ("refuser", cmd_refuser, "refuser une demande (confirmation au terminal)")):
        sp = sub.add_parser(name, help=text)
        sp.add_argument("id", metavar="ID", help="identifiant de la demande, ex. APR-1A2B3C4D")
        sp.set_defaults(func=func)
    return parser


def main(argv: "list[str] | None" = None, caller: "Caller | None" = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
        except Exception:
            pass
    args = build_parser().parse_args(argv)
    environment = SPACES[args.espace]
    try:
        call = caller or make_caller(args.url, environment)
        result = args.func(call, environment, args)
        if result is not None:
            out(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    except CliError as exc:
        sys.stderr.write(f"Erreur : {exc}\n")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())

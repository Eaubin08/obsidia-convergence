"""Relève la Stack Obsidia dans ses sources réelles et écrit `host/src/stack_native.json`.

Lecture seule. Chaque relation porte son étiquette de preuve et l'endroit exact qui la fonde ; aucune relation n'est déduite d'une ressemblance.
Les empreintes permettent à l'hôte de dire, à l'usage, si une source a changé depuis ce relevé.
Usage : python -I extraire_stack.py
"""
import ast, collections, csv, datetime, hashlib, json, pathlib, re

HOME = pathlib.Path.home(); UNI = HOME / "OBSIDIA_UNIFIED"; CAPS = UNI / "capabilities"; DESK = HOME / "Desktop"
BRD = CAPS / "CAP-BRD-06_orchestration-router" / "brody"; TREES = BRD / "cognition" / "trees"
DOCS = DESK / "BRODY_X138" / "periphery" / "OBSIDIA_MMONDE_REVERSE_OS_34ARBRES_AGENTS_P2PLUS_V1" / "04_ARBRES_34_TENSOR_MATRIX"
UWG = DESK / "universal-world-graph" / "artifacts" / "v1.24" / "UWG_V1.24_ARBRES34_ALIGNMENT.json"
LAYERS = CAPS / "CAP-MON-01_monde-obsidia" / "public" / "data" / "obsidia-layers.json"
OS = CAPS / "CAP-P1-GOVERNANCE_cli-os4-obsidure" / "scripts" / "obsidia_os_authority_bindings_v1.py"
MODS = CAPS / "CAP-API-01_obsidia-api" / "apps" / "obsidia_api" / "brody_cognitive_modules_adapter.py"
ORACLE = CAPS / "CAP-API-01_obsidia-api" / "periphery" / "blockchain" / "oracle_freshness_gate.py"
CSV = UNI / "registry" / "CAPABILITIES.csv"; DEMOS = UNI / "registry" / "DEMOS.json"
SRC = {"canon": ("Registre canonique des 34 arbres", TREES / "arbres_34.canon.json"), "registre": ("Registre d’exécution des arbres", TREES / "tree_registry.py"), "shazam": ("Shazam cognitif", TREES / "shazam_cognitif.py"), "dominants": ("Arbres dominants", TREES / "dominant_trees.py"), "uwg": ("Alignement UWG v1.24", UWG), "couches": ("Guides de couches d’Obsidia", LAYERS), "os": ("Rattachements OS0 à OS4", OS), "modules": ("Modules cognitifs de Brody", MODS), "oracle": ("Contrôle de fraîcheur des Oracles", ORACLE), "capacites": ("Registre des capacités", CSV), "demos": ("Démonstrations du terminal Obsidia", DEMOS)}

rel = lambda p: str(p.relative_to(HOME))
load = lambda p: json.loads(p.read_text(encoding="utf-8-sig"))
def constant(p, name):
    for n in ast.parse(p.read_text(encoding="utf-8-sig")).body:
        t = n.targets[0] if isinstance(n, ast.Assign) else n.target if isinstance(n, ast.AnnAssign) else None
        if isinstance(t, ast.Name) and t.id == name: return n
def line_of(p, needle): return next((i for i, l in enumerate(p.read_text(encoding="utf-8-sig").splitlines(), 1) if needle in l), None)

out = {"schema": "OBSIDIA_STACK_RELEVE_V1", "generated_at": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"), "sources": {k: {"label": l, "path": rel(p), "sha256": hashlib.sha256(p.read_bytes()).hexdigest(), "size": p.stat().st_size} for k, (l, p) in SRC.items()}}
R = []
def link(a, kind, b, proof, source, why, line=None): R.append({"from": a, "type": kind, "to": b, "proof": proof, "source": source, "why": why, **({"line": line} if line else {})})

# Arbres : canon, exécution, documents, alignement UWG
canon, uwg = load(TREES / "arbres_34.canon.json")["trees"], load(UWG)["anchor"]; U = {t["canon_id"]: t for t in uwg["trees"]}; reg = TREES / "tree_registry.py"; regtext = reg.read_text(encoding="utf-8-sig").splitlines()
assert len(canon) == 34 and len(U) == 34 and len(uwg["families"]) == 8
trees = []
for t in canon:
    i, u = t["id"], U[t["id"]]; assert u["folder"] == t["folder"] and u["family_id"] == t["family"]; d = DOCS / t["folder"]; code = f"T{i}"
    ln = next((n for n, l in enumerate(regtext, 1) if f'"{t["folder"]}"' in l), None); dom = re.search(r'"domain":\s*"([^"]+)"', regtext[ln - 1]); done = "**_prov(" in regtext[ln - 1]
    definition = (d / "definition.md"); docs = [{"name": f.name, "path": rel(f)} for f in sorted(d.iterdir()) if f.suffix in (".md", ".json")] if d.is_dir() else []
    trees.append({"code": code, "id": i, "name": t["name"], "family": t["family"], "domain": dom.group(1), "compiled": done, "needs_validation": t["needs_human_validation"], "definition": u["documentary_definition"], "native_definition": (definition.read_text(encoding="utf-8-sig").split("\n", 1)[1].strip() if definition.is_file() else ""), "docs": docs, "folder": rel(d) if d.is_dir() else "",
        "uwg": {"objects": u["uwg_cumulative_objects"], "established": u["uwg_established_count"], "status": u["alignment_label_fr"], "used_in_reasoning": u["used_in_reasoning_count"], "gaps": u["integration_gaps"]}, "subdomains": [{"code": s["tax_id"], "parent": s["parent_id"], "name": s["name_fr"], "definition": s["definition_fr"], "objects": s["uwg_cumulative_objects"], "origin": s["origin_status"]} for s in u["uwg_subdomains"]]})
    link(code, "APPARTIENT_A", t["family"], "RELATION_NATIVE", "canon", "Famille inscrite au registre canonique"); link(code, "DOMAINE_EXECUTION", dom.group(1), "RELATION_NATIVE", "registre", "Domaine inscrit au registre d’exécution", ln)
    lk = d / "links_to_other_trees.json"
    if lk.is_file():
        for o in load(lk)["related_trees"]: link(code, "LIEN_PROVISOIRE", f"T{o}", "RELATION_CANDIDATE", "documents", f"{rel(lk)} : statut PROVISIONAL, à confirmer par le Fondateur")
    for c in u["connected_organs"]: link(c, "ALIMENTE", code, "RELATION_DOCUMENTEE", "uwg", "Index organe vers arbre de l’alignement UWG v1.24 ; aucun usage dans un raisonnement n’y est attesté")
    for c in u["gap_only_organs"]: link(c, "ALIMENTE", code, "RELATION_CANDIDATE", "uwg", "Cité par l’alignement UWG v1.24, non intégré")
out["trees"] = trees; name = {t["code"]: t["name"] for t in trees}
out["families"] = [{"id": f["family_id"], "roman": f["roman"], "label": f["label_fr"].split("·")[-1].strip(), "trees": [t["code"] for t in trees if t["family"] == f["family_id"]]} for f in uwg["families"]]

# Motifs reconnus : numéros de dimension à partir de zéro, donc arbre = dimension + 1 (convention écrite dans dominant_trees.py)
sh = TREES / "shazam_cognitif.py"; node = constant(sh, "_PATTERN_MAP"); PFR = {"LANGUAGE_PATTERN_DETECTED": "Langage", "CAUSAL_REASONING_PATTERN": "Raisonnement causal", "RISK_CONFLICT_PATTERN": "Risque et conflit", "AUTHORITY_TRUST_PATTERN": "Autorité et confiance", "EPISTEMIC_UNCERTAINTY_PATTERN": "Incertitude épistémique", "GOVERNANCE_SOVEREIGNTY_PATTERN": "Gouvernance et souveraineté"}; out["patterns"] = []
for k, v in zip(node.value.keys, node.value.values):
    ids = sorted(e.value + 1 for e in k.args[0].elts); out["patterns"].append({"id": v.value, "label": PFR.get(v.value, v.value), "trees": [f"T{i:02d}" for i in ids]})
    for i in ids: link(f"T{i:02d}", "PARTICIPE_AU_MOTIF", v.value, "RELATION_NATIVE", "shazam", "Motif reconnu quand ces arbres sont dominants ensemble", k.lineno)

# Ponts entre sous-domaines : une seule fois par pont
seen = set()
for u in uwg["trees"]:
    for b in u["uwg_verified_bridges"]:
        if b["bridge_id"] in seen: continue
        seen.add(b["bridge_id"]); link(b["source_tax_id"], "PONT_" + b["bridge_type"], b["target_tax_id"], "RELATION_CANDIDATE", "uwg", f"Pont entre sous-domaines candidats, appuyé sur {b['canonical_backing_edges']} liens du graphe")

# Composants : code qui importe le registre des arbres, ou qui cite un arbre par son nom
files = collections.defaultdict(list)
for p in CAPS.rglob("*.py"):
    s = p.parts
    if any(x in s for x in ("tests", "__pycache__", "node_modules")) or p.name.startswith("test_") or p.name == "__init__.py": continue
    try: b = p.read_bytes()
    except OSError: continue
    if b"ARBRE_" in b or b"tree_registry" in b or b"cognition.trees" in b: files[hashlib.sha256(b).hexdigest()].append(p)
comps = []; canonname = {t["folder"].lower(): f"T{t['id']}" for t in canon}
for h, ps in files.items():
    p = min(ps, key=lambda x: ("CAP-BRD-06" not in str(x), len(str(x)))); lines = p.read_text(encoding="utf-8-sig", errors="replace").splitlines(); cap = lambda q: q.relative_to(CAPS).parts[0].split("_")[0]; caps = sorted({cap(q) for q in ps}); cid = f"code:{p.stem}:{h[:6]}"
    imp = next((n for n, l in enumerate(lines, 1) if re.search(r"^\s*(from|import)\s+.*(tree_registry|cognition\.trees|cognitive_trees)", l)), None); hits, odd = {}, []
    for n, l in enumerate(lines, 1):
        for m in re.finditer(r"ARBRE_(\d{2})(__\w+)?", l):
            c = f"T{m.group(1)}"
            if c not in name: continue
            if m.group(2) and m.group(0).lower() not in canonname: odd.append({"line": n, "text": m.group(0)}); continue
            hits.setdefault(c, n)
    if not imp and not hits: continue
    comps.append({"id": cid, "name": p.stem, "path": rel(p), "copies": len(ps), "capabilities": caps, "all_trees": len(hits) >= 30 or bool(imp), "odd": odd[:5]})
    if imp: link(cid, "UTILISE_LES_34_ARBRES", "ARBRES_34", "RELATION_NATIVE", "code", f"{rel(p)} importe le registre des arbres", imp)
    if len(hits) < 30:
        for c, n in hits.items(): link(cid, "CITE", c, "RELATION_DOCUMENTEE", "code", f"{rel(p)} nomme cet arbre", n)
out["components"] = sorted(comps, key=lambda c: c["name"])

# Couches documentées, OS, modules, Oracles
steps = lambda t: sorted({int(x) for x in re.findall(r"Étape (\d) ·", t)}); out["layers"] = []; names = {}
for l in load(LAYERS)["layers"]:
    c = l["content"]; get = lambda h: (re.search(h + r"[^\n]*\n\n(.+?)\n\n(?=\n*#|Voir|\S)", c, re.S) or [None, ""])[1].strip(); where = c.split("## Où elle intervient", 1)[-1].split("\n## ", 1)[0]
    for a, b in re.findall(r"Étape (\d) · ([^*]+)\*\*", where): names[int(a)] = b
    kind = "transverse" if "**transverse**" in where else "conceptuelle" if "**conceptuelle**" in where else "trajet"; n = re.search(r"\*\*(\d+) fichier", c)
    out["layers"].append({"id": l["id"], "number": l["id"][:2], "title": l["title"].split("·", 1)[-1].strip(), "purpose": get("## À quoi sert cette couche").replace("**", ""), "kind": kind, "steps": steps(where), "files": int(n[1]) if n else None, "folders": re.findall(r"\| `([^`]+)` \| (\d+) \|", c)[:8], "path": l["path"], "commit": l["commit"][:10]})
out["steps"] = [{"n": k, "label": v} for k, v in sorted(names.items())]
FR = {"ENGINE": "Moteur", "COGNITION": "Cognition", "MCP_INTERFACES_AND_CAPABILITIES": "Interfaces MCP et capacités", "REVERSE": "Reverse", "TRANSLATION": "Traduction"}; txt = OS.read_text(encoding="utf-8-sig"); out["os"] = []
for m in re.finditer(r'"(OS[0-4])": \{"responsibility": "([A-Z_]+)",\s*"source": ([^\n]+)', txt): out["os"].append({"id": m[1], "responsibility": m[2], "label": FR[m[2]], "source": m[3].strip().rstrip(",").strip('"('), "line": txt[:m.start()].count("\n") + 1})
assert len(out["os"]) == 5
out["os_note"] = "Les sources se contredisent sur OS3 : le rattachement P1 le nomme Reverse, le guide de couche 25 et l’agent « os3_proof_agent » le nomment Preuve et attestation. Les deux lectures sont montrées ; le choix appartient au Fondateur."
MFR = {"EXACT_FOUND": "Trouvé tel quel", "DESIGN_SPEC_NOT_IMPLEMENTED": "Spécifié, non réalisé", "COVERED_BY_EXISTING_MODULE": "Couvert par un autre module", "TEST_ONLY": "Présent dans les tests seulement", "FULLY_BRANCHED": "Branché", "PARTIALLY_COVERED": "Couvert en partie", "PROOF_ONLY": "Présent dans les preuves seulement"}
out["modules"] = [{**{k: m.get(k) for k in ("name", "resolution", "covered_by", "active")}, "label": MFR[m["resolution"]]} for m in ast.literal_eval(constant(MODS, "_MODULES").value)]
out["oracles"] = [{"name": "Oracle de données externes", "status": "Défini dans les sources", "definition": "Source de données externe dont dépend une action. Sa donnée doit dater de moins de 300 secondes ; sinon le contrôle rend HOLD (ORACLE_STALE_DATA).", "path": rel(ORACLE), "line": line_of(ORACLE, "class OracleFreshnessDecision")}, {"name": "Oracle de conformité", "status": "Défini dans les sources", "definition": "Réponse attendue, établie sans l’analyseur testé, qui sert à vérifier son résultat (tests linguistiques et vecteurs Lean de l’autorité de mission).", "path": rel(CAPS / "CAP-LEAN-01_core-proofs/proofs/lean/Obsidia/MissionAuthority.lean"), "line": line_of(CAPS / "CAP-LEAN-01_core-proofs/proofs/lean/Obsidia/MissionAuthority.lean", "oracle")}, {"name": "Oracles comme organe d’Obsidia", "status": "Non établi", "definition": "Aucune source lue ne définit un organe natif nommé « Oracles ». Rien n’est affiché à sa place.", "path": "", "line": None}]

# Capacités : dossiers réels, tests mesurés, lignes du registre
rows = list(csv.DictReader(CSV.open(encoding="utf-8-sig"))); by = collections.defaultdict(list)
for r in rows: by[r["target_path"].replace("\\", "/").rstrip("/").split("/")[-1]].append(r)
short = lambda r: {"id": r["capability_id"], "name": r["capability"], "domain": r["domain"], "status": r["unified_status"], "original": r["original_status"], "source": r["source_ref"], "action": r["proposed_action"], "notes": r["notes"]}
out["capabilities"] = []
for d in sorted(CAPS.glob("CAP-*")):
    st = load(d / "STATUS.json") if (d / "STATUS.json").is_file() else {}; pv = (d / "PROVENANCE.md").read_text(encoding="utf-8-sig") if (d / "PROVENANCE.md").is_file() else ""; h = pv.split("\n", 1)[0].lstrip("# "); cid = d.name.split("_")[0]; body = re.sub(r"^#.*\n", "", pv).strip().split("\n\n")[0]
    title = re.sub(r"^CAP-[\w./ -]*?(?:\d\d|CORE|GOVERNANCE)(?:\.\.\d+| et CAP-[\w-]+| / CAP-[\w-]+|/\d+)*\s*[—:]\s*", "", h); title = re.sub(r"\s*[—(-]*\s*\(?reprise.*$", "", title, flags=re.I).strip(" —(")
    mine = by.get(d.name, []); title = title if title and title != "provenance" else (mine[0]["capability"] if mine else d.name.split("_", 1)[1].replace("-", " "))
    out["capabilities"].append({"id": cid, "name": title[:1].upper() + title[1:], "folder": rel(d), "adapter": (d / "adapter_p1.py").is_file(), "tested_at": st.get("when"), "passed": st.get("passed"), "failed": st.get("failed"), "aside": len(st.get("deselected") or []), "about": body[:600], "entries": [short(r) for r in mine]})
out["not_integrated"] = [short(r) for r in rows if r["unified_status"] != "MERGED_IN_LAB"]
out["demos"] = [{"id": k, "title": g["titre"], "intro": g["intro"], "steps": [{"title": s["titre"], "why": s.get("expl", "")} for s in g["etapes"]]} for k, g in load(DEMOS)["groupes"].items()]
out["relations"] = R; out["proof_labels"] = {"RELATION_NATIVE": "Inscrite dans le code ou le registre natif", "RELATION_DOCUMENTEE": "Écrite dans un document ou un relevé, sans preuve d’exécution", "RELATION_CANDIDATE": "Proposée par une source, à confirmer", "RELATION_NON_ETABLIE": "Aucune source ne l’établit"}
dest = pathlib.Path(__file__).resolve().parent.parent / "host" / "src" / "stack_native.json"; dest.write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
print(dest.stat().st_size, "octets"); print({k: len(v) for k, v in out.items() if isinstance(v, (list, dict))}); print(collections.Counter((r["proof"], r["type"].split("_")[0]) for r in R))

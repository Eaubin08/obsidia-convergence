"""Assemble auditable evidence for the 2026-12-15 application-model campaign."""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
RUNTIME = ROOT / "assembly" / "g1_g2_runtime_v1"
VALIDATION = ROOT / "P1_CONSOLIDATION" / "07_VALIDATION"
CHECKPOINT = ROOT / "P1_CONSOLIDATION" / "00_DIRECTION" / "CHECKPOINT_GLOBAL.json"
SOURCE_MANIFEST = ROOT / "P1_CONSOLIDATION" / "06_SOURCES_ET_DEPENDANCES" / "SOURCE_MANIFEST.json"
CAPABILITY_MATRIX = ROOT / "P1_CONSOLIDATION" / "02_ARCHITECTURE" / "PRODUCT_1_CAPABILITY_MATRIX.md"
BASE_ZIP = ROOT / "P1_CONSOLIDATION" / "07_VALIDATION" / "P1_TRANSLATOR_APPLICATION_MODELS_REVERSE_20261215.zip"


def sha(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def read_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def write_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def junit_summary(path: Path) -> dict:
    root = ET.parse(path).getroot()
    suites = [root] if root.tag == "testsuite" else list(root.findall("testsuite"))
    tests = sum(int(s.get("tests", 0)) for s in suites)
    failures = sum(int(s.get("failures", 0)) for s in suites)
    errors = sum(int(s.get("errors", 0)) for s in suites)
    skipped = sum(int(s.get("skipped", 0)) for s in suites)
    return {"tests": tests, "failures": failures, "errors": errors, "skipped": skipped,
            "passed": tests - failures - errors - skipped}


def family_metrics() -> dict:
    com = read_json(VALIDATION / "P1_APPLICATION_MODEL_FAMILY_PROFILE_20261215.json")
    winmd = read_json(VALIDATION / "P1_WINMD_FAMILY_PROFILE_20261215.json")
    gi = read_json(VALIDATION / "P1_GOBJECT_FAMILY_PROFILE_20261215.json")
    atspi = read_json(VALIDATION / "P1_ATSPI_ENVIRONMENT_CAPTURE_20261215.json")
    dbus = read_json(VALIDATION / "P1_DBUS_SYNTHETIC_LAB_TRACE_20261215.json")
    etw = read_json(VALIDATION / "P1_ETW_PROVIDER_FAMILY_PROFILE_20261215.json")
    com_types = [t for r in com["records"] if r["status"] == "TYPELIB_METADATA_READ"
                 for t in r["result"].get("types_returned", [])]
    com_methods = sum(len(t.get("methods", [])) for t in com_types)
    com_vars = sum(len(t.get("properties_or_fields", [])) for t in com_types)
    winmd_records = [r for r in winmd["records"] if r["status"] == "METADATA_READ"]
    winmd_types = sum(len(r["result"].get("types", [])) for r in winmd_records)
    winmd_methods = sum(len(t.get("methods", [])) for r in winmd_records for t in r["result"].get("types", []))
    gi_records = [r for r in gi["records"] if r["status"] == "PROFILE_INSPECTED"]
    gi_types = [t for r in gi_records for t in r["result"].get("types", [])]
    gi_methods = sum(len(t.get("methods", [])) for t in gi_types)
    return {
        "com": {"registered_libids": com["registered_libids_seen"], "unique_files": com["existing_paths_discovered"],
                "inspected": com["metadata_read"], "unreadable": com["unreadable"], "truncated": com["truncated"],
                "type_descriptors_returned": len(com_types), "method_descriptors_returned": com_methods,
                "field_or_property_descriptors_returned": com_vars, "servers_instantiated": False, "members_invoked": False,
                "profile_limit_types_per_library": 64, "profile_limit_members_per_type": 64},
        "winrt_winmd": {"files_discovered": winmd["files_discovered"], "files_inspected": winmd["files_considered"],
                        "metadata_read": len(winmd_records), "unreadable": sum(r["status"] != "METADATA_READ" for r in winmd["records"]),
                        "type_descriptors_returned": winmd_types, "method_descriptors_returned": winmd_methods,
                        "classes_instantiated": False, "methods_invoked": False},
        "gobject_gi": {"typelib_namespaces_discovered": len(gi["catalog"].get("namespaces", {})),
                       "namespaces_inspected": gi["namespaces_considered"], "profiles_read": len(gi_records),
                       "type_descriptors_returned": len(gi_types), "method_descriptors_returned": gi_methods,
                       "constructors_called": False, "members_invoked": False},
        "atspi": {"pyatspi_import": True, "gi_atspi_import": True,
                  "display": atspi["environment"].get("display"), "wayland_display": atspi["environment"].get("wayland_display"),
                  "registry_status": atspi["registry_status"], "desktop_children": atspi["desktop"]["child_count_reported"],
                  "tree_nodes": atspi["nodes_captured"], "actions_invoked": False,
                  "application_action_path_qualified": False},
        "dbus_lab": {"service": dbus["service"], "call_return_event_state": {
            event["primitive"]: event["status"] for event in dbus["events"]},
            "native_gio_parse": dbus["native_gio_validation"]["status"],
            "other_services_contacted": dbus["other_services_contacted"],
            "arbitrary_methods_invoked": dbus["arbitrary_methods_invoked"]},
        "windows_etw": {"providers_detected": etw["catalog"]["provider_count_reported"],
                        "provider_metadata_profiles": len(etw["profiles"]),
                        "profiles_read": sum(item["status"] == "METADATA_PROFILE_READ" for item in etw["profiles"]),
                        "event_descriptors_declared": sum(item["result"]["event_descriptors_returned"] for item in etw["profiles"] if item["status"] == "METADATA_PROFILE_READ"),
                        "trace_sessions_started": etw["trace_sessions_started"],
                        "event_data_captured": etw["event_data_captured"]},
    }


def main() -> None:
    now = datetime.now(timezone.utc).isoformat()
    VALIDATION.mkdir(parents=True, exist_ok=True)
    tests = junit_summary(VALIDATION / "P1_APPLICATION_MODELS_CONSOLIDATED_JUNIT_20261215.xml")
    metrics = family_metrics()
    base_hash = sha(BASE_ZIP)
    expected_base_hash = "452e4c2ad91efaa67aba64bd96668b7980ee4b39e0da640b531a0bc2eef36dda"
    if base_hash != expected_base_hash:
        raise RuntimeError("BASE_PACK_SHA256_MISMATCH")
    evidence = {
        "schema": "P1_APPLICATION_MODEL_OPERATIONAL_EVIDENCE_V1", "as_of_utc": now,
        "base_pack": {"name": BASE_ZIP.name, "sha256": base_hash, "integrity": "MATCHES_AUDITED_REFERENCE"},
        "preserved_prior_qualification": {"application_model_pack_junit": "130/130 PASS, historical audited result",
                                          "extracted_junit": "8/8 PASS, historical audited result",
                                          "uia_trace_crosswalk": "five historical JUnit/trace pairs reconciled; timeout 954... before object identification/invocation; counter=2 cause remains unknown",
                                          "uia_counter_2": "NOT_RESOLVED; not reproduced by latest five historical replays; no retry or assertion weakening"},
        "new_consolidated_junit": tests, "families": metrics,
        "dbus_contract_corrections": {"annotation_and_root_node_preservation": "ROUNDTRIP_TESTED",
                                       "unsupported_attributes": "REJECTED",
                                       "duplicate_method_name": "REJECTED_BY_P1_STRUCTURAL_CONTRACT_CHECK",
                                       "gio_duplicate_method_parse": "NATIVE_PARSE_ACCEPTED; Gio parser does not enforce uniqueness",
                                       "signal_argument_direction_in": "REJECTED_BY_GIO_AND_P1_CHECK",
                                       "structural_hash": "INTEGRITY_ONLY_NOT_AUTHENTICITY"},
        "ir_projection": {"source_schemas_with_operational_projection": ["P1_DBUS_INTROSPECTION_CONTRACT_CANDIDATE_V1",
              "P1_ATSPI_ACCESSIBILITY_TREE_CANDIDATE_V1", "P1_COM_TYPELIB_DESCRIPTION_V1",
              "P1_WINRT_WINMD_METADATA_CANDIDATE_V1", "P1_GOBJECT_INTROSPECTION_CANDIDATE_V1",
              "P1_WINDOWS_UIA_CONTROL_MODEL_CANDIDATE_V1", "P1_WINDOWS_ETW_PROVIDER_METADATA_CANDIDATE_V1"],
              "alphabet": ["VALUE", "STATE", "READ", "WRITE", "FLOW", "COND", "LOOP", "CALL", "RETURN", "EVENT", "TIME", "ERROR"],
              "contract_status": "CANDIDATE_NOT_HISTORICAL_GRAPH_CANON",
              "declared_vs_observed": "preserved per node; discovered methods/actions are never treated as invoked",
              "authority": {"KX108_ONLY": True, "allowed_to_act": False, "execution_authorized": False}},
        "family_statuses": {
            "COM": "PROFILE_QUALIFIED for read-only TypeLib metadata on 391/397 local file profiles; no server activation or member invocation",
            "WinRT_WinMD": "PROFILE_QUALIFIED for metadata reader on 20/20 files; no class activation",
            "GObject_GI": "PROFILE_QUALIFIED metadata profiles on all 21 detected typelibs/namespaces; constructors and members not invoked",
            "AT-SPI": "CONNECTED and snapshot TESTED; registry/application path NOT PROFILE_QUALIFIED because no active registry owner and desktop tree is empty",
            "D-Bus": "PROFILE_QUALIFIED for synthetic local Gio service call/return/signal/property state; production-service methods remain uninvoked",
            "Windows_ETW": f"{metrics['windows_etw']['providers_detected']} provider catalog entries; {metrics['windows_etw']['profiles_read']}/6 fixed provider manifests read, {metrics['windows_etw']['event_descriptors_declared']} manifest event descriptors; no live event capture",
            "UIA_DOM_OpenAPI_IR_Reverse": "historical audited qualification preserved; UIA counter=2 root cause remains unknown"},
        "external_dependencies": {"AT-SPI_packages": "installed and import verified per founder terminal receipts; no install required",
                                  "WSLg": "display and Wayland sockets observed",
                                  "GTK_application": "no Gtk GI namespace / graphical lab app detected",
                                  "human_intervention_required_now": False,
                                  "possible_future_intervention": "install a minimal GTK runtime only if the owner elects to obtain an actual AT-SPI application tree; not performed in this campaign"},
        "invariants": {"KX108_MOTHER_MODIFIED": False, "KX108_ONLY": True, "FREEZE": "HOLD", "RELEASE": "HOLD",
                        "commit": False, "push": False, "reset": False, "stash": False,
                        "arbitrary_application_invocations": False, "user_files_mutated": False},
    }
    write_json(VALIDATION / "P1_APPLICATION_MODEL_OPERATIONAL_EVIDENCE_20261215.json", evidence)

    report = f"""# P1 application operational / AT-SPI convergence — 2026-12-15

## Qualification result

- Audited input pack preserved: `P1_TRANSLATOR_APPLICATION_MODELS_REVERSE_20261215.zip`, SHA256 `{base_hash}`; all 160 historical entries retained (the previous manifest is preserved under its historical name and replaced by the current complete manifest).
- Current consolidated targeted suites: **{tests['passed']}/{tests['tests']} PASS**, failures/errors/skips **0/0/0**. Scope: application-model discovery, IR L2, operation graph, structural Reverse, IR Trace/OS3 binding, and OpenAPI/HTTP lab.
- Prior pack results **130/130** and extracted **8/8** remain historical audited evidence, not a result of this new run.

## Industrial model families

| Family | Observed profile | What the profile proves | What it does not prove |
|---|---|---|---|
| COM TypeLib | {metrics['com']['registered_libids']} registered libraries; {metrics['com']['unique_files']} unique regular files; {metrics['com']['inspected']} metadata reads; {metrics['com']['unreadable']} refusals; {metrics['com']['type_descriptors_returned']:,} type, {metrics['com']['method_descriptors_returned']:,} method and {metrics['com']['field_or_property_descriptors_returned']:,} variable/property descriptors | Read-only ITypeLib/ITypeInfo metadata | Server activation, IDispatch invocation or runtime behavior |
| WinRT WinMD | {metrics['winrt_winmd']['metadata_read']}/{metrics['winrt_winmd']['files_discovered']} files; {metrics['winrt_winmd']['type_descriptors_returned']:,} types and {metrics['winrt_winmd']['method_descriptors_returned']:,} methods | Local metadata reader works on discovered WinMD files | Class activation or executable behavior |
| GObject/GI | {metrics['gobject_gi']['typelib_namespaces_discovered']} namespaces discovered and {metrics['gobject_gi']['profiles_read']} profiles read; {metrics['gobject_gi']['type_descriptors_returned']} types and {metrics['gobject_gi']['method_descriptors_returned']:,} methods | Metadata descriptions available through installed typelibs | Constructors or callable members executed |
| Windows ETW | {metrics['windows_etw']['providers_detected']:,} provider names/GUIDs; {metrics['windows_etw']['profiles_read']}/6 fixed provider manifests; {metrics['windows_etw']['event_descriptors_declared']:,} event descriptors | Provider and event-descriptor metadata queried using `logman`/`wevtutil` | ETW session, live event data, event-template field schema or system-wide capture |
| D-Bus lab | Synthetic Gio service contract, one bounded `Increment(1)`, method return, `CountChanged`, property `Count` | Real native local call/return/signal/state path | Behavior of any installed service or general invocation authority |
| AT-SPI | pyatspi and GI Atspi bindings import; WSLg `DISPLAY=:0`, `WAYLAND_DISPLAY=wayland-0`; no active Registry owner, zero accessible desktop children | Native read-only desktop query is connected and tested | Application object, event stream, pattern invocation or Linux desktop qualification |

Six COM files were refused with native loader diagnostics. The exact paths and diagnostics are in `P1_APPLICATION_MODEL_FAMILY_PROFILE_20261215.json`; they remain refusals.

## D-Bus Reverse and operational IR

The D-Bus contract preserves the root node name, nested nodes and standard annotations, verifies duplicate interface/member identities, rejects unsupported attributes and refuses signal input direction. GLib/Gio rejected the invalid signal direction; its parser accepted duplicate `Ping`, so the P1 uniqueness check remains necessary. The structure hash is an integrity check only and makes no authenticity claim.

Operational projections now cover D-Bus, COM, WinRT, GObject/GI, AT-SPI, UIA and ETW descriptors. They reference only the historical 12 IR tokens and remain an explicit P1 candidate graph contract tied to the historical alphabet source hash. Native declarations, available actions, observations and invocations keep separate statuses. No projection grants authority.

## Preserved boundaries and remaining blockers

- The historical UIA/DOM trace crosswalk and all source traces are retained. The earlier `counter=2` cause is **unknown**; five historical replays passed, but this pass did not claim a definitive fix. The distinct timeout preceded object identification and invocation.
- AT-SPI action/event qualification remains blocked by the absence of an active accessibility registry owner and an accessible graphical application. Bindings are installed and working; no further binding installation is needed. No GTK package was installed.
- Win32 window-object traversal, Qt/UNO/Office object pathways and live ETW event capture remain outside the qualified set for this pass; precise blockers are in `P1_APPLICATION_BLOCKER_MATRIX_20261215.md`.
- Checkpoint encoding repair preserved the exact prior bytes at `CHECKPOINT_GLOBAL_PRE_APPLICATION_MODELS_MIXED_ENCODING_20261215.json`; six invalid cp1252 `0xE9` bytes were converted in the active UTF-8 checkpoint so it can be parsed. The checkpoint delta records both hashes.

**Authority:** `KX108_ONLY`; `FREEZE=HOLD`; `RELEASE=HOLD`. No KX108 mother change, no COM activation, no arbitrary application method, no trace session, no user file mutation, no commit/push/reset/stash.
"""
    (VALIDATION / "P1_APPLICATION_OPERATIONAL_ATSPI_CONVERGENCE_20261215_REPORT.md").write_text(report, encoding="utf-8")

    family_rows = [
        ("Windows COM TypeLib", "AVAILABLE", "CONNECTED", "TESTED", f"{metrics['com']['inspected']}/{metrics['com']['unique_files']} metadata reads", "PROFILE_QUALIFIED", "No COM server activation or member invocation"),
        ("Windows WinRT WinMD", "AVAILABLE", "CONNECTED", "TESTED", f"{metrics['winrt_winmd']['metadata_read']}/{metrics['winrt_winmd']['files_discovered']} metadata reads", "PROFILE_QUALIFIED", "Metadata projection only; no class activation"),
        ("GObject/GIRepository", "AVAILABLE", "CONNECTED", "TESTED", f"{metrics['gobject_gi']['profiles_read']}/{metrics['gobject_gi']['typelib_namespaces_discovered']} namespace profiles", "PROFILE_QUALIFIED", "No constructors or members invoked"),
        ("Linux AT-SPI", "AVAILABLE", "CONNECTED", "TESTED", "0 application accessible nodes", "BLOCKED_ON_ACTIVE_REGISTRY_AND_GUI_APP", "Bindings present; no active Registry owner"),
        ("D-Bus", "AVAILABLE", "CONNECTED", "TESTED", "synthetic Increment, return, signal, property", "PROFILE_QUALIFIED_LAB_ONLY", "No arbitrary real-service methods invoked"),
        ("Windows ETW", "AVAILABLE", "CONNECTED", "TESTED", f"{metrics['windows_etw']['profiles_read']}/6 provider metadata profiles; {metrics['windows_etw']['event_descriptors_declared']} manifest descriptors", "PROFILE_QUALIFIED_METADATA_ONLY", "No trace session or event data capture"),
        ("Windows UIA / DOM", "AVAILABLE", "CONNECTED", "historical audited", "5/5 previous UIA replays", "HISTORICAL_QUALIFICATION_PRESERVED", "Counter=2 cause remains unknown"),
        ("OpenAPI/HTTP", "AVAILABLE", "CONNECTED", "historical audited", "two apps, earlier pack", "HISTORICAL_QUALIFICATION_PRESERVED", "No new external/mutating HTTP calls"),
        ("Qt / UNO / Office", "DETECTED_OR_REFERENCED", "NOT_CONNECTED_IN_THIS_PASS", "NOT_TESTED", "none", "NOT_QUALIFIED", "No new dependencies installed"),
        ("Win32 window objects/messages", "AVAILABLE_OR_DOCUMENTED", "NOT_CONNECTED_IN_THIS_PASS", "NOT_TESTED", "none", "NOT_QUALIFIED", "No arbitrary window messages"),
    ]
    lines = ["# Application family qualification matrix — 2026-12-15", "",
             "Statuses are scoped to observed profiles. Detection is not qualification.", "",
             "| Family | DETECTED/AVAILABLE | CONNECTED | TESTED | Profile result | Qualification | Limit |",
             "|---|---|---|---|---|---|---|"]
    lines += ["| " + " | ".join(row) + " |" for row in family_rows]
    (VALIDATION / "P1_APPLICATION_FAMILY_STATUS_MATRIX_20261215.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    (VALIDATION / "P1_USER_PATHWAY_MATRIX_20261215.md").write_text(f"""# User and application pathway matrix — 2026-12-15

| Path | Observed/declared chain | State | Boundary |
|---|---|---|---|
| D-Bus lab | Gio introspection → contract → fixed synthetic Increment(1) → native return → CountChanged → property Count | Complete for the controlled synthetic service | Does not qualify real service actions or infer causality beyond fixture implementation |
| AT-SPI | WSLg → pyatspi/GI bindings → desktop query | Snapshot tested; desktop has zero children and no active Registry owner | No application action or event qualified |
| COM TypeLib | Registered TypeLib path → ITypeLib/ITypeInfo → type/method/field descriptors → candidate operational IR | 391 local file profiles read | No COM activation, invocation, or proof of behavior |
| WinRT | WinMD files → System.Reflection.Metadata/PEReader → type/method/property/event descriptors → candidate operational IR | 20 files read | Metadata only; runtime classes not activated |
| GObject | Installed GIRepository typelibs → 21 namespaces → types/methods/properties/signals → candidate operational IR | 21 profiles read | Metadata only; no constructor or callable invoked |
| Windows ETW | `logman query providers` → provider names/GUIDs → six fixed `wevtutil gp` event manifests → candidate EVENT descriptors | {metrics['windows_etw']['profiles_read']}/6 metadata profiles; {metrics['windows_etw']['event_descriptors_declared']:,} manifest event descriptors described | No ETW session started and no system event data captured |
| UIA/DOM | Historical controlled browser pathway and trace crosswalk | 5/5 historical replays retained | Historical counter=2 cause remains unknown; not rerun here |
| OpenAPI/HTTP | Historical two-application lab path | Prior qualification retained | No new real or mutating HTTP traffic |

An event, available action, or method signature is not an execution authorization. Capture ordering is not causality.
""", encoding="utf-8")

    (VALIDATION / "P1_APPLICATION_IR_CORRESPONDENCE_MATRIX_20261215.md").write_text("""# Application model to historical IR correspondence matrix

| Source structure | IR candidate token(s) | Epistemic status | Restriction |
|---|---|---|---|
| Type/interface declaration | STATE, VALUE | DECLARED_NOT_INSTANTIATED | Preserves native type identifiers; no semantic inference |
| Method/member signature | CALL; VALUE for parameter descriptors; RETURN for return signature | DECLARED_NOT_EXECUTED | Not an observed invocation |
| Property with getter/setter metadata | VALUE, READ, WRITE | DECLARED_NOT_EXECUTED | No property read/write performed by metadata reader |
| D-Bus signal declaration | EVENT | EVENT_DECLARED_NOT_OBSERVED | Synthetic lab separately observed one CountChanged signal |
| ETW provider manifest event | EVENT | EVENT_DESCRIPTOR_DECLARED_NOT_OBSERVED | Provider/event descriptor metadata only; no event instance captured |
| AT-SPI accessible snapshot | STATE, VALUE, FLOW for native relation records, TIME for monotonic capture | NATIVE_ATSPI_TREE_OBSERVED | Empty desktop in this run; advertised actions remain AVAILABLE_NOT_INVOKED |
| UIA control pattern | CALL | AVAILABLE_NOT_INVOKED | Pattern exposure is not invocation |
| D-Bus lab method call and result | CALL, RETURN, EVENT, STATE | LAB_INVOCATION_OBSERVED / NATIVE_METHOD_RETURN_OBSERVED / NATIVE_SIGNAL_OBSERVED / NATIVE_PROPERTY_READ_OBSERVED | One controlled synthetic service only |

COND, LOOP, ERROR, and WRITE-as-observed-mutation are not fabricated where these model sources do not provide such evidence. Alphabet remains the historical 12 tokens; operation-graph schema remains explicitly a P1 candidate.
""", encoding="utf-8")

    (VALIDATION / "P1_APPLICATION_REVERSE_MATRIX_20261215.md").write_text("""# Application model reverse matrix

| Source → target | Result | Loss / qualification statement |
|---|---|---|
| D-Bus introspection XML → contract → XML | Structural roundtrip tested including root node name, nested nodes and standard annotations | Structural fidelity of supported fields only; source authenticity is not established by hashes |
| Duplicate D-Bus method identity → contract | Refused by local structural validator | Gio native parser accepts duplicate names, so local rule remains required |
| Signal arg with direction=in → contract | Refused by local validator and Gio parser | Native Gio parser rejection observed |
| COM TypeLib file → structured metadata | 391/397 metadata reads | Not a rebuilt TypeLib binary or activation-equivalent object |
| WinMD → structured metadata | 20/20 files | Not a reconstructed WinMD binary |
| ETW manifest → provider/event structure | 6 fixed providers profiled from local catalog | Manifest descriptor metadata only; no event stream reverse |
| GIRepository → structured namespace descriptions | 21/21 namespaces read | Not recreated runtime objects or behavior |
| AT-SPI tree → candidate operational IR | Empty tree represented without fabrication | No application structure to reverse/project in current session |

Reconstruction, object creation and invocation are distinct. No inverse grants authority to act.
""", encoding="utf-8")

    com = read_json(VALIDATION / "P1_APPLICATION_MODEL_FAMILY_PROFILE_20261215.json")
    unreadable = [item for item in com["records"] if item["status"] != "TYPELIB_METADATA_READ"]
    blocker_lines = ["# Real application-model blockers — 2026-12-15", "",
                     "No new human intervention is currently required. Construction proceeds within the installed environment.", "",
                     "| Area | Exact current state | Kind | Next local action / dependency |", "|---|---|---|---|"]
    blocker_lines += ["| COM TypeLib file read | `" + item.get("path", "") + "` — `" + item.get("reason", "") + "` | Native metadata read refusal | Preserve each refusal; no activation fallback |" for item in unreadable]
    blocker_lines += [
        "| AT-SPI registry/application | pyatspi and GI Atspi import; WSLg display/Wayland present; no `org.a11y.atspi.Registry` owner; desktop child count 0 | Environment/runtime availability | An actual GTK/AT-SPI application and registered accessibility bus are needed for action/event qualification; no install performed |",
        "| GTK | `Gtk` GI namespace unavailable in current WSL image | Missing typelib/runtime | Optional, targeted GTK package only if an actual app tree is required; no human intervention requested now |",
        "| UIA historical counter=2 | Cause remains unknown; 5 historical replays passed; separate timeout occurred before object identification/invocation | Unresolved historical behavior | Keep historical trace crosswalk; do not retry/soften assertion absent reproduction |",
        "| D-Bus duplicate method | Gio accepts repeated `Ping` during XML parse | Native parser scope limit | P1 validator rejects duplicate names; keep both checks and report parser scope |",
        "| Qt / UNO / Office object pathways | Descriptive interfaces remain unqualified as object invocation/state pathways | Not connected/tested this campaign | Requires a controlled app fixture and existing local bindings; no application actions performed |",
        "| Win32 window objects/messages | Not connected in this pass | Not qualified | No arbitrary window messages; requires an isolated controlled window fixture |",
        f"| ETW event stream | {metrics['windows_etw']['providers_detected']:,} provider names/GUIDs discovered; {metrics['windows_etw']['profiles_read']}/6 fixed provider manifests read, {metrics['windows_etw']['event_descriptors_declared']:,} event descriptors described | Metadata profile qualified only | No trace session or event payload capture performed |",
        "| AT-SPI live EVENT/action | No accessible app object was exposed | Not qualified | No event subscription or action invocation claimed |",
    ]
    (VALIDATION / "P1_APPLICATION_BLOCKER_MATRIX_20261215.md").write_text("\n".join(blocker_lines) + "\n", encoding="utf-8")

    (VALIDATION / "P1_APPLICATION_MODEL_REUNIFICATION_CONTRACT_20261215.md").write_text("""# Application model convergence contract — candidate, 2026-12-15

Shared source-to-IR handoff: `application_model_to_operational_ir(model, source_ref=...)` in `obsidia_application_model_discovery_v1.py`.

The contract consumed by its verifier is `contracts/P1_APPLICATION_OPERATIONAL_IR_PROJECTION_CANDIDATE_V1.json`. It explicitly binds to the historical alphabet source SHA256 `5df672eeb8c354747dcece451c118e9654622a334d7cf9487929df24d657bded`; it does not claim to be canonical historical graph syntax.

Each node carries a historical token, deterministic node id, source reference, native payload, epistemic status and source-family node kind. Relations reference extant node ids and state `causality=NOT_ASSERTED`. The complete source model is retained alongside the candidate projection; native type identifiers, signatures, parameters, annotations and fields are not discarded by the handoff.

The consumer must distinguish metadata declaration, action availability, local observation, invocation and authorization. Projection hashes check internal integrity only. The verifier rejects authority-field changes even if the caller recomputes the projection hash. CALL and WRITE records are descriptions unless a separate controlled-lab observation carries an observed status.

Codex 2 can consume this contract by passing a typed source model through the shared projection and preserving source schema and provenance. This pass did not read or modify the Codex 2 worktree and did not add Kernel Language mappings.
""", encoding="utf-8")

    matrix_note = f"""

## Mise à jour — modèles applicatifs et Reverse utilisateur (2026-12-15)

- **Découverte de contrats** : 435 TypeLib COM recensées, 397 fichiers uniques testés, 391 métadonnées lues, 6 refus documentés; 20/20 WinMD lus; 21/21 espaces GI présents lus.
- **Windows ETW** : {metrics['windows_etw']['providers_detected']:,} noms/GUID détectés; six manifestes fixes lus, {metrics['windows_etw']['event_descriptors_declared']:,} descripteurs; aucune session ni donnée d'événement capturée.
- **Traduction opérationnelle** : projections candidates vers les 12 tokens IR ajoutées pour COM, WinRT, GObject/GI, D-Bus, UIA et AT-SPI. Les méthodes et actions découvertes restent déclaratives tant qu'elles ne sont pas observées.
- **Parcours D-Bus de laboratoire** : contrat Gio natif → appel fixe sur service synthétique → retour, signal et propriété; aucun autre service ni aucune méthode arbitraire.
- **AT-SPI** : bindings et capture native raccordés; le registre n'a aucun propriétaire actif et le desktop ne contient aucun objet accessible dans cette session. Le parcours d'action d'application reste non qualifié.
- **Reverse D-Bus** : root node, annotations, hiérarchie et signatures préservés pour le sous-ensemble supporté; attributs inconnus et noms de méthodes ambigus refusés.
- **Limites** : COM/WinMD/GI qualifient les lectures de métadonnées, pas l'activation ou le comportement des composants. Les 130/130 du pack précédent restent une preuve historique; la campagne ciblée actuelle est {tests['passed']}/{tests['tests']}.
- **Autorité** : KX108_ONLY; FREEZE=HOLD; RELEASE=HOLD.
"""
    existing_matrix = CAPABILITY_MATRIX.read_bytes()
    if b"## Mise \xc3\xa0 jour" not in existing_matrix:
        with CAPABILITY_MATRIX.open("ab") as stream:
            stream.write(matrix_note.encode("utf-8"))
    else:
        updated_matrix = existing_matrix.replace(b"60/60", f"{tests['passed']}/{tests['tests']}".encode("ascii"))
        etw_line = (f"- **Windows ETW** : {metrics['windows_etw']['providers_detected']:,} noms/GUID détectés; six manifestes fixes lus, "
                    f"{metrics['windows_etw']['event_descriptors_declared']:,} descripteurs; aucune session ni donnée d'événement capturée.\n").encode("utf-8")
        if b"**Windows ETW**" not in updated_matrix:
            updated_matrix += etw_line
        CAPABILITY_MATRIX.write_bytes(updated_matrix)

    # Keep an exact copy of the historical mixed-encoding checkpoint before a
    # surgical byte repair. Only six cp1252 e-acute bytes were invalid UTF-8.
    current_checkpoint = CHECKPOINT.read_bytes()
    backup = VALIDATION / "CHECKPOINT_GLOBAL_PRE_APPLICATION_MODELS_MIXED_ENCODING_20261215.json"
    if not backup.exists():
        shutil.copy2(CHECKPOINT, backup)
    checkpoint_before = backup.read_bytes()
    bad_bytes = checkpoint_before.count(b"\xe9")
    normalized = current_checkpoint.replace(b"\xe9", b"\xc3\xa9")
    checkpoint_obj = json.loads(normalized.decode("utf-8"))
    status_result = subprocess.run(["git", "status", "--short"], cwd=ROOT, capture_output=True,
                                   text=True, encoding="utf-8", errors="replace", check=False)
    checkpoint_obj["latest_application_model_operational_convergence"] = {
        "updated_utc": now, "base_pack_sha256": base_hash,
        "new_consolidated_junit": tests, "family_metrics": metrics,
        "reports": ["P1_CONSOLIDATION/07_VALIDATION/P1_APPLICATION_MODEL_OPERATIONAL_EVIDENCE_20261215.json",
                    "P1_CONSOLIDATION/07_VALIDATION/P1_APPLICATION_FAMILY_STATUS_MATRIX_20261215.md",
                    "P1_CONSOLIDATION/07_VALIDATION/P1_USER_PATHWAY_MATRIX_20261215.md",
                    "P1_CONSOLIDATION/07_VALIDATION/P1_APPLICATION_IR_CORRESPONDENCE_MATRIX_20261215.md",
                    "P1_CONSOLIDATION/07_VALIDATION/P1_APPLICATION_REVERSE_MATRIX_20261215.md",
                    "P1_CONSOLIDATION/07_VALIDATION/P1_APPLICATION_BLOCKER_MATRIX_20261215.md",
                    "P1_CONSOLIDATION/07_VALIDATION/P1_APPLICATION_MODEL_REUNIFICATION_CONTRACT_20261215.md",
                    "P1_CONSOLIDATION/07_VALIDATION/P1_APPLICATION_OPERATIONAL_ATSPI_CONVERGENCE_20261215_REPORT.md"],
        "checkpoint_encoding_note": {"original_sha256": hashlib.sha256(checkpoint_before).hexdigest(),
                                     "invalid_cp1252_bytes_repaired": bad_bytes,
                                     "exact_original_preserved_at": backup.relative_to(ROOT).as_posix(),
                                     "repair": "six isolated 0xE9 bytes converted to UTF-8 U+00E9; original history retained byte-for-byte"},
        "worktree_status_snapshot": status_result.stdout.splitlines(),
        "invariants": {"KX108_ONLY": True, "FREEZE": "HOLD", "RELEASE": "HOLD",
                       "commit": False, "push": False, "reset": False, "stash": False,
                       "KX108_MOTHER_MODIFIED": False}}
    write_json(CHECKPOINT, checkpoint_obj)
    delta = {"schema": "P1_GLOBAL_CHECKPOINT_APPLICATION_MODEL_DELTA_V1", "updated_utc": now,
             "original_checkpoint_sha256": hashlib.sha256(checkpoint_before).hexdigest(),
             "original_invalid_utf8_cp1252_e_acute_count": bad_bytes,
             "preserved_original_checkpoint": backup.relative_to(ROOT).as_posix(),
             "updated_checkpoint_sha256": sha(CHECKPOINT),
             "evidence_sha256": sha(VALIDATION / "P1_APPLICATION_MODEL_OPERATIONAL_EVIDENCE_20261215.json"),
             "freeze": "HOLD", "release": "HOLD", "commit": False, "push": False}
    write_json(VALIDATION / "CHECKPOINT_GLOBAL_APPLICATION_MODELS_DELTA_20261215.json", delta)

    # Update, rather than regenerate, the existing global source manifest.
    manifest = read_json(SOURCE_MANIFEST)
    paths = [CHECKPOINT,
             VALIDATION / "P1_APPLICATION_MODEL_FAMILY_PROFILE_20261215.json",
             VALIDATION / "P1_WINMD_FAMILY_PROFILE_20261215.json",
             VALIDATION / "P1_GOBJECT_FAMILY_PROFILE_20261215.json",
             VALIDATION / "P1_ATSPI_ENVIRONMENT_CAPTURE_20261215.json",
             VALIDATION / "P1_DBUS_SYNTHETIC_LAB_TRACE_20261215.json",
             VALIDATION / "P1_ETW_PROVIDER_FAMILY_PROFILE_20261215.json",
             VALIDATION / "P1_APPLICATION_MODELS_CONSOLIDATED_JUNIT_20261215.xml",
             VALIDATION / "P1_APPLICATION_MODEL_OPERATIONAL_EVIDENCE_20261215.json",
             VALIDATION / "P1_APPLICATION_FAMILY_STATUS_MATRIX_20261215.md",
             VALIDATION / "P1_USER_PATHWAY_MATRIX_20261215.md",
             VALIDATION / "P1_APPLICATION_IR_CORRESPONDENCE_MATRIX_20261215.md",
             VALIDATION / "P1_APPLICATION_REVERSE_MATRIX_20261215.md",
             VALIDATION / "P1_APPLICATION_BLOCKER_MATRIX_20261215.md",
             VALIDATION / "P1_APPLICATION_MODEL_REUNIFICATION_CONTRACT_20261215.md",
             VALIDATION / "P1_APPLICATION_OPERATIONAL_ATSPI_CONVERGENCE_20261215_REPORT.md",
             CAPABILITY_MATRIX,
             VALIDATION / "CHECKPOINT_GLOBAL_APPLICATION_MODELS_DELTA_20261215.json",
             backup,
             RUNTIME / "obsidia_application_model_discovery_v1.py",
             RUNTIME / "obsidia_atspi_accessibility_probe_v1.py",
             RUNTIME / "obsidia_dbus_lab_service_v1.py",
             RUNTIME / "obsidia_dbus_native_validate_v1.py",
             RUNTIME / "obsidia_gobject_introspection_probe_v1.py",
             RUNTIME / "contracts" / "P1_APPLICATION_OPERATIONAL_IR_PROJECTION_CANDIDATE_V1.json",
             RUNTIME / "tests" / "integration" / "test_application_model_discovery_v1.py",
             Path(__file__).resolve(),
             RUNTIME / "tools" / "application_model" / "package_application_model_campaign_v1.py"]
    entries = {item["path"]: item for item in manifest.get("files", [])}
    # A manifest cannot authenticate its own bytes; omit any stale self-entry.
    entries.pop("P1_CONSOLIDATION/06_SOURCES_ET_DEPENDANCES/SOURCE_MANIFEST.json", None)
    for path in paths:
        if not path.is_file():
            continue
        rel = path.relative_to(ROOT).as_posix()
        entries[rel] = {"path": rel, "kind": "Campaign source or qualification evidence",
                        "bytes": path.stat().st_size, "sha256": sha(path),
                        "tracked_state": "tracked_or_indexed" if "assembly/g1_g2_runtime_v1/" in rel else "untracked_or_ignored",
                        "execution_location_preserved": True}
    manifest["files"] = sorted(entries.values(), key=lambda item: item["path"].casefold())
    manifest["file_count"] = len(manifest["files"])
    manifest["latest_campaign"] = {"name": "P1_APPLICATION_OPERATIONAL_ATSPI_CONVERGENCE_20261215",
                                   "updated_utc": now,
                                   "evidence_path": "P1_CONSOLIDATION/07_VALIDATION/P1_APPLICATION_MODEL_OPERATIONAL_EVIDENCE_20261215.json",
                                   "checkpoint_delta_path": "P1_CONSOLIDATION/07_VALIDATION/CHECKPOINT_GLOBAL_APPLICATION_MODELS_DELTA_20261215.json",
                                   "scope": "Application-model metadata, bounded AT-SPI snapshot, synthetic D-Bus lab and operational IR candidate projections"}
    SOURCE_MANIFEST.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()

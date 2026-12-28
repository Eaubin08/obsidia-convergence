# P1 application operational / AT-SPI convergence — 2026-12-15

## Qualification result

- Audited input pack preserved: `P1_TRANSLATOR_APPLICATION_MODELS_REVERSE_20261215.zip`, SHA256 `452e4c2ad91efaa67aba64bd96668b7980ee4b39e0da640b531a0bc2eef36dda`; all 160 historical entries retained (the previous manifest is preserved under its historical name and replaced by the current complete manifest).
- Current consolidated targeted suites: **61/61 PASS**, failures/errors/skips **0/0/0**. Scope: application-model discovery, IR L2, operation graph, structural Reverse, IR Trace/OS3 binding, and OpenAPI/HTTP lab.
- Prior pack results **130/130** and extracted **8/8** remain historical audited evidence, not a result of this new run.

## Industrial model families

| Family | Observed profile | What the profile proves | What it does not prove |
|---|---|---|---|
| COM TypeLib | 435 registered libraries; 397 unique regular files; 391 metadata reads; 6 refusals; 10,147 type, 60,095 method and 27,284 variable/property descriptors | Read-only ITypeLib/ITypeInfo metadata | Server activation, IDispatch invocation or runtime behavior |
| WinRT WinMD | 20/20 files; 6,630 types and 30,263 methods | Local metadata reader works on discovered WinMD files | Class activation or executable behavior |
| GObject/GI | 21 namespaces discovered and 21 profiles read; 33 types and 560 methods | Metadata descriptions available through installed typelibs | Constructors or callable members executed |
| Windows ETW | 1,224 provider names/GUIDs; 6/6 fixed provider manifests; 2,792 event descriptors | Provider and event-descriptor metadata queried using `logman`/`wevtutil` | ETW session, live event data, event-template field schema or system-wide capture |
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

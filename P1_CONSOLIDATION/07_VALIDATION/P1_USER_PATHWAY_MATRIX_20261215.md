# User and application pathway matrix — 2026-12-15

| Path | Observed/declared chain | State | Boundary |
|---|---|---|---|
| D-Bus lab | Gio introspection → contract → fixed synthetic Increment(1) → native return → CountChanged → property Count | Complete for the controlled synthetic service | Does not qualify real service actions or infer causality beyond fixture implementation |
| AT-SPI | WSLg → pyatspi/GI bindings → desktop query | Snapshot tested; desktop has zero children and no active Registry owner | No application action or event qualified |
| COM TypeLib | Registered TypeLib path → ITypeLib/ITypeInfo → type/method/field descriptors → candidate operational IR | 391 local file profiles read | No COM activation, invocation, or proof of behavior |
| WinRT | WinMD files → System.Reflection.Metadata/PEReader → type/method/property/event descriptors → candidate operational IR | 20 files read | Metadata only; runtime classes not activated |
| GObject | Installed GIRepository typelibs → 21 namespaces → types/methods/properties/signals → candidate operational IR | 21 profiles read | Metadata only; no constructor or callable invoked |
| Windows ETW | `logman query providers` → provider names/GUIDs → six fixed `wevtutil gp` event manifests → candidate EVENT descriptors | 6/6 metadata profiles; 2,792 manifest event descriptors described | No ETW session started and no system event data captured |
| UIA/DOM | Historical controlled browser pathway and trace crosswalk | 5/5 historical replays retained | Historical counter=2 cause remains unknown; not rerun here |
| OpenAPI/HTTP | Historical two-application lab path | Prior qualification retained | No new real or mutating HTTP traffic |

An event, available action, or method signature is not an execution authorization. Capture ordering is not causality.

## Sufficiency research update

The synthetic D-Bus pathway now projects CALL/RETURN/EVENT/STATE nodes with harness-association and capture-order relations; relation evidence is explicit and `causality=NOT_ASSERTED`. Native message serials and per-event timestamps were not captured. AT-SPI remains without an active registry owner/application in the observed WSLg profile. This is an environment qualification gap, not an AT-SPI structural impossibility.

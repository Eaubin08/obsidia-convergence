# Application family qualification matrix — 2026-12-15

Statuses are scoped to observed profiles. Detection is not qualification.

| Family | DETECTED/AVAILABLE | CONNECTED | TESTED | Profile result | Qualification | Limit |
|---|---|---|---|---|---|---|
| Windows COM TypeLib | AVAILABLE | CONNECTED | TESTED | 391/397 metadata reads | PROFILE_QUALIFIED | No COM server activation or member invocation |
| Windows WinRT WinMD | AVAILABLE | CONNECTED | TESTED | 20/20 metadata reads | PROFILE_QUALIFIED | Metadata projection only; no class activation |
| GObject/GIRepository | AVAILABLE | CONNECTED | TESTED | 21/21 namespace profiles | PROFILE_QUALIFIED | No constructors or members invoked |
| Linux AT-SPI | AVAILABLE | CONNECTED | TESTED | 0 application accessible nodes | BLOCKED_ON_ACTIVE_REGISTRY_AND_GUI_APP | Bindings present; no active Registry owner |
| D-Bus | AVAILABLE | CONNECTED | TESTED | synthetic Increment, return, signal, property | PROFILE_QUALIFIED_LAB_ONLY | No arbitrary real-service methods invoked |
| Windows ETW | AVAILABLE | CONNECTED | TESTED | 6/6 provider metadata profiles; 2792 manifest descriptors | PROFILE_QUALIFIED_METADATA_ONLY | No trace session or event data capture |
| Windows UIA / DOM | AVAILABLE | CONNECTED | historical audited | 5/5 previous UIA replays | HISTORICAL_QUALIFICATION_PRESERVED | Counter=2 cause remains unknown |
| OpenAPI/HTTP | AVAILABLE | CONNECTED | historical audited | two apps, earlier pack | HISTORICAL_QUALIFICATION_PRESERVED | No new external/mutating HTTP calls |
| Qt / UNO / Office | DETECTED_OR_REFERENCED | NOT_CONNECTED_IN_THIS_PASS | NOT_TESTED | none | NOT_QUALIFIED | No new dependencies installed |
| Win32 window objects/messages | AVAILABLE_OR_DOCUMENTED | NOT_CONNECTED_IN_THIS_PASS | NOT_TESTED | none | NOT_QUALIFIED | No arbitrary window messages |

## Corpus-level IR sufficiency profile

391/397 accessible COM libraries, 20/20 WinMD files, 21 GI namespaces and six ETW manifests supplied 137,804 raw descriptors. Automated grouping found recurring signature shapes (1,983 COM method shapes; 5,866 WinRT method shapes; 174 GI method shapes; 2,722 ETW descriptor shapes). Group identity is structural-profile-specific and not a capability qualification. See `P1_IR_SUFFICIENCY_20261215/IR_CORPUS_INDEX.json`.

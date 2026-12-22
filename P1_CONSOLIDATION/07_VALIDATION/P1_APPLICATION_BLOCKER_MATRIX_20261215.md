# Real application-model blockers — 2026-12-15

No new human intervention is currently required. Construction proceeds within the installed environment.

| Area | Exact current state | Kind | Next local action / dependency |
|---|---|---|---|
| COM TypeLib file read | `C:\Windows\SysWOW64\msjtes40.dll` — `OSError:[WinError -2147312566] Erreur lors du chargement de la bibliothèque/DLL du type` | Native metadata read refusal | Preserve each refusal; no activation fallback |
| COM TypeLib file read | `C:\Windows\System32\WSTPager.ax` — `OSError:[WinError -2147312566] Erreur lors du chargement de la bibliothèque/DLL du type` | Native metadata read refusal | Preserve each refusal; no activation fallback |
| COM TypeLib file read | `C:\Windows\System32\RACPLDlg.dll` — `OSError:[WinError -2147312566] Erreur lors du chargement de la bibliothèque/DLL du type` | Native metadata read refusal | Preserve each refusal; no activation fallback |
| COM TypeLib file read | `C:\Program Files\Adobe\Acrobat DC\Acrobat\Acrobat.tlb` — `COMError:(-2147312566, 'Erreur lors du chargement de la bibliothèque/DLL du type.', (None, None, None, 0, None))` | Native metadata read refusal | Preserve each refusal; no activation fallback |
| COM TypeLib file read | `C:\Windows\System32\LocationFramework.dll` — `OSError:[WinError -2147312566] Erreur lors du chargement de la bibliothèque/DLL du type` | Native metadata read refusal | Preserve each refusal; no activation fallback |
| COM TypeLib file read | `C:\Program Files (x86)\Microsoft Analysis Services\AS OLEDB\140\msolap.dll` — `OSError:[WinError -2147312566] Erreur lors du chargement de la bibliothèque/DLL du type` | Native metadata read refusal | Preserve each refusal; no activation fallback |
| AT-SPI registry/application | pyatspi and GI Atspi import; WSLg display/Wayland present; no `org.a11y.atspi.Registry` owner; desktop child count 0 | Environment/runtime availability | An actual GTK/AT-SPI application and registered accessibility bus are needed for action/event qualification; no install performed |
| GTK | `Gtk` GI namespace unavailable in current WSL image | Missing typelib/runtime | Optional, targeted GTK package only if an actual app tree is required; no human intervention requested now |
| UIA historical counter=2 | Cause remains unknown; 5 historical replays passed; separate timeout occurred before object identification/invocation | Unresolved historical behavior | Keep historical trace crosswalk; do not retry/soften assertion absent reproduction |
| D-Bus duplicate method | Gio accepts repeated `Ping` during XML parse | Native parser scope limit | P1 validator rejects duplicate names; keep both checks and report parser scope |
| Qt / UNO / Office object pathways | Descriptive interfaces remain unqualified as object invocation/state pathways | Not connected/tested this campaign | Requires a controlled app fixture and existing local bindings; no application actions performed |
| Win32 window objects/messages | Not connected in this pass | Not qualified | No arbitrary window messages; requires an isolated controlled window fixture |
| ETW event stream | 1,224 provider names/GUIDs discovered; 6/6 fixed provider manifests read, 2,792 event descriptors described | Metadata profile qualified only | No trace session or event payload capture performed |
| AT-SPI live EVENT/action | No accessible app object was exposed | Not qualified | No event subscription or action invocation claimed |

## Targeted AT-SPI dependency simulation

The pyatspi/GI Atspi bindings remain installed. `apt-get -s --no-install-recommends install gir1.2-gtk-4.0 at-spi2-core` reports 13 additional GTK 4 packages, approximately 20.21 MiB installed and 5.09 MiB downloaded; `at-spi2-core` is already installed. No installation was performed. GTK introspection/runtime alone does not ensure a running AT-SPI registry or accessible app. Exact package versions and estimates: `P1_ATSPI_TARGETED_APT_SIMULATION_20261215.json`.

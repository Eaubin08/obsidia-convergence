# Application model reverse matrix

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

## Reverse fidelity research

The new corpus defines separate lexical, syntactic, structural, relational, operational, semantic and behavioral fidelity dimensions. Source restoration is explicitly not an intrinsic inverse. Eighteen counterexamples and formal obligations are indexed in `P1_IR_SUFFICIENCY_20261215/IR_REVERSE_COUNTEREXAMPLES.json` and `IR_SUFFICIENCY_FORMAL_OBLIGATIONS.json`.

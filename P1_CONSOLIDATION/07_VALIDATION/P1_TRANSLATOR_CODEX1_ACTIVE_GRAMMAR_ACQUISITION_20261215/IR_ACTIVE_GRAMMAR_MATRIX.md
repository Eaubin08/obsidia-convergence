# Active grammar acquisition matrix

| Authority | Acquired domain | Active evidence | Limit |
|---|---|---|---|
| GLib/Gio | GVariant type grammar, value construction, local message blob parse | 512 generated terms, 512 local roundtrips | no bus transport; `h` FD contract open |
| JSON Schema | two Draft 2020-12 synthetic object grammars | 12 validator cases; 257 items accepted where no maximum is declared | bounded schema generator, not full JSON Schema synthesis |
| XML Schema | one recursive synthetic signature grammar | 257 items accepted; duplicate/missing/type violations refused | one controlled XSD |
| Codex 2 codec | unsigned 16-bit little-endian cardinality | one verified encode/decode transfer with residual reconstruction | general composition remains OPEN |
| COM/WinRT/GI/ETW | prior extracted corpus | 154,969 records and 15,282 forms preserved as historical evidence | not reprocessed or requalified this pass |

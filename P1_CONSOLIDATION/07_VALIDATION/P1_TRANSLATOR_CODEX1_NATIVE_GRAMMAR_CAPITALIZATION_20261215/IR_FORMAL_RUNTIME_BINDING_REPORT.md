# Formal/runtime binding report

Lean 4.36.0 compiled `IR_RECURSIVE_RESIDUAL_AND_GRAMMAR_V1.lean` with warnings as errors. The five reported theorems establish properties of the standalone inductive model only. `#print axioms` reports `propext` for each theorem. No theorem is claimed to prove Python, GLib, Gio, the residual serializer, or the end-to-end runtime correct. Runtime binding remains OPEN.

The residual inverse consumes serialized target bytes and residual bytes only. Its residual stores all ordered parameter records, so it is reconstruction with complementary information, not compression and not an intrinsic inverse of the cardinality codec. Ten negative controls reject malformed or incompatible inputs. The 512-signature D-Bus corpus exercises two byte orders locally; no bus transport or file descriptor transfer was performed.

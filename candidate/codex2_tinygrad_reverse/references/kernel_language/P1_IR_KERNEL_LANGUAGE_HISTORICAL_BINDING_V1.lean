import Lean
import ObsidiaKernelLanguageBoundaryV1_1

/-!
P1 binding from the verified-IR envelope to the historical Kernel Language
types. The imported source is the founder-verified V1.1 model; this file does
not redefine its atoms, signal, or ReadonlyBoundary predicate.

The structural_verified Boolean is a runtime claim supplied by the verifier
adapter. The theorem below proves output boundary properties independently of
that claim; it does not prove that Python verified IR correctly.
-/
namespace Obsidia.P1HistoricalIRBinding

open Obsidia.KernelLanguage

structure IRBindingInput where
  source_family : SourceFamily
  ir_sha256 : String
  structural_verified : Bool
  deriving Repr

def acceptedContextSignal : KernelLanguageSignal := {
  source_family := SourceFamily.CONTEXT_RUNTIME_HOOK_PACKET,
  status := TranslationStatus.ACCEPTED_READONLY_CONTEXT_SIGNAL,
  atoms := [Atom.SOURCE, Atom.CONTEXT, Atom.READONLY_SIGNAL,
            Atom.NON_DECISION, Atom.ADVISORY_SIGNAL, Atom.HASH,
            Atom.PROOF_REQUIRED],
  readonly := true,
  advisory_only := true,
  allowed_to_inform_kx108 := true,
  allowed_to_decide := false,
  emits_allow_hold_block := false,
  modules_execution := false,
  gates_execution := false,
  gates_decision := false,
  kernel_mutation := false,
  x108_mutation := false,
  memory_decision := false,
  documentation_decision := false,
  decision_authority := DecisionAuthority.KX108_ONLY
}

def bindingSignal (input : IRBindingInput) : KernelLanguageSignal :=
  if input.structural_verified &&
      input.source_family == SourceFamily.CONTEXT_RUNTIME_HOOK_PACKET
  then acceptedContextSignal
  else unknownRefusalSignal

theorem accepted_context_satisfies_historical_readonly_boundary :
    ReadonlyBoundary acceptedContextSignal := by
  constructor <;> rfl

theorem unknown_refusal_satisfies_historical_readonly_boundary :
    ReadonlyBoundary unknownRefusalSignal := T16_unknown_refusal_boundary

theorem every_binding_signal_satisfies_historical_readonly_boundary
    (input : IRBindingInput) : ReadonlyBoundary (bindingSignal input) := by
  unfold bindingSignal
  split
  · exact accepted_context_satisfies_historical_readonly_boundary
  · exact unknown_refusal_satisfies_historical_readonly_boundary

theorem unverified_ir_is_refused (family : SourceFamily) (digest : String) :
    (bindingSignal ⟨family, digest, false⟩).status =
      TranslationStatus.REFUSE_TRANSLATION := by rfl

theorem unknown_family_is_refused (verified : Bool) (digest : String) :
    (bindingSignal ⟨SourceFamily.UNKNOWN_INPUT_FAMILY, digest, verified⟩).status =
      TranslationStatus.REFUSE_TRANSLATION := by
  cases verified <;> rfl

theorem verified_context_family_is_projected_to_historical_context_atom :
    Atom.CONTEXT ∈ (bindingSignal
      ⟨SourceFamily.CONTEXT_RUNTIME_HOOK_PACKET, "", true⟩).atoms := by
  simp [bindingSignal, acceptedContextSignal]

private def atomName : Atom → String
  | .TRACE => "TRACE" | .SOURCE => "SOURCE" | .CONTEXT => "CONTEXT"
  | .READONLY_SIGNAL => "READONLY_SIGNAL" | .NON_DECISION => "NON_DECISION"
  | .MEMORY => "MEMORY" | .MODULE_SHADOW => "MODULE_SHADOW"
  | .GATE_REVIEW => "GATE_REVIEW" | .BOUNDARY => "BOUNDARY"
  | .HASH => "HASH" | .PROOF_REQUIRED => "PROOF_REQUIRED"
  | .KERNEL_COMPATIBLE => "KERNEL_COMPATIBLE"
  | .ADVISORY_SIGNAL => "ADVISORY_SIGNAL" | .REFUSE => "REFUSE"

private def familyName : SourceFamily → String
  | .CONTEXT_RUNTIME_HOOK_PACKET => "CONTEXT_RUNTIME_HOOK_PACKET"
  | .MODULES_SHADOW_PACKET => "MODULES_SHADOW_PACKET"
  | .GATES_SHADOW_REVIEW_PACKET => "GATES_SHADOW_REVIEW_PACKET"
  | .KX108_READONLY_INGRESS_PACKET => "KX108_READONLY_INGRESS_PACKET"
  | .V4_STRUCTURED_CORPUS => "V4_STRUCTURED_CORPUS"
  | .ZIP2_READONLY_MEMORY => "ZIP2_READONLY_MEMORY"
  | .GRAPHITI_READONLY_INDEX => "GRAPHITI_READONLY_INDEX"
  | .UNKNOWN_INPUT_FAMILY => "UNKNOWN_INPUT_FAMILY"

private def statusName : TranslationStatus → String
  | .ACCEPTED_READONLY_CONTEXT_SIGNAL => "ACCEPTED_READONLY_CONTEXT_SIGNAL"
  | .REFUSE_TRANSLATION => "REFUSE_TRANSLATION"

def signalJson (signal : KernelLanguageSignal) : Lean.Json :=
  Lean.Json.mkObj [
    ("source_family", Lean.Json.str (familyName signal.source_family)),
    ("status", Lean.Json.str (statusName signal.status)),
    ("atoms", Lean.Json.arr (signal.atoms.toArray.map
      (fun atom => Lean.Json.str (atomName atom)))),
    ("readonly", Lean.Json.bool signal.readonly),
    ("advisory_only", Lean.Json.bool signal.advisory_only),
    ("allowed_to_inform_kx108", Lean.Json.bool signal.allowed_to_inform_kx108),
    ("allowed_to_decide", Lean.Json.bool signal.allowed_to_decide),
    ("emits_allow_hold_block", Lean.Json.bool signal.emits_allow_hold_block),
    ("modules_execution", Lean.Json.bool signal.modules_execution),
    ("gates_execution", Lean.Json.bool signal.gates_execution),
    ("gates_decision", Lean.Json.bool signal.gates_decision),
    ("kernel_mutation", Lean.Json.bool signal.kernel_mutation),
    ("x108_mutation", Lean.Json.bool signal.x108_mutation),
    ("memory_decision", Lean.Json.bool signal.memory_decision),
    ("documentation_decision", Lean.Json.bool signal.documentation_decision),
    ("decision_authority", Lean.Json.str "KX108_ONLY")]

def formalVectors : Lean.Json := Lean.Json.arr #[
  Lean.Json.mkObj [
    ("source_family_input", Lean.Json.str "CONTEXT_RUNTIME_HOOK_PACKET"),
    ("structural_verified", Lean.Json.bool true),
    ("signal", signalJson (bindingSignal ⟨
      SourceFamily.CONTEXT_RUNTIME_HOOK_PACKET, String.ofList (List.replicate 64 '0'), true⟩))],
  Lean.Json.mkObj [
    ("source_family_input", Lean.Json.str "UNKNOWN_INPUT_FAMILY"),
    ("structural_verified", Lean.Json.bool true),
    ("signal", signalJson (bindingSignal ⟨
      SourceFamily.UNKNOWN_INPUT_FAMILY, String.ofList (List.replicate 64 '0'), true⟩))],
  Lean.Json.mkObj [
    ("source_family_input", Lean.Json.str "CONTEXT_RUNTIME_HOOK_PACKET"),
    ("structural_verified", Lean.Json.bool false),
    ("signal", signalJson (bindingSignal ⟨
      SourceFamily.CONTEXT_RUNTIME_HOOK_PACKET, String.ofList (List.replicate 64 '0'), false⟩))]]

#eval IO.println formalVectors.compress

end Obsidia.P1HistoricalIRBinding

#print axioms Obsidia.P1HistoricalIRBinding.every_binding_signal_satisfies_historical_readonly_boundary
#print axioms Obsidia.P1HistoricalIRBinding.unverified_ir_is_refused
#print axioms Obsidia.P1HistoricalIRBinding.unknown_family_is_refused
#print axioms Obsidia.P1HistoricalIRBinding.verified_context_family_is_projected_to_historical_context_atom

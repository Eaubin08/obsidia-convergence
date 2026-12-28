import Std

namespace Obsidia.GrammarResidual

inductive TypeTerm where
  | atom (code : String)
  | array (element : TypeTerm)
  | tuple (elements : List TypeTerm)
  | dictionary (key value : TypeTerm)
  | variant
  deriving Repr

def atomCodes : List String := ["y", "b", "n", "q", "i", "u", "x", "t", "d", "s", "o", "g", "h"]

def BasicKey : TypeTerm → Prop
  | .atom code => code ∈ atomCodes
  | _ => False

inductive WellFormed : TypeTerm → Prop where
  | atom {code : String} (h : code ∈ atomCodes) : WellFormed (.atom code)
  | array {element : TypeTerm} (h : WellFormed element) : WellFormed (.array element)
  | tuple {elements : List TypeTerm}
      (h : ∀ element, element ∈ elements → WellFormed element) : WellFormed (.tuple elements)
  | dictionary {key value : TypeTerm}
      (keyBasic : BasicKey key) (keyWf : WellFormed key) (valueWf : WellFormed value) :
      WellFormed (.dictionary key value)
  | variant : WellFormed .variant

theorem recursive_array_preserves_well_formed
    {element : TypeTerm} (h : WellFormed element) : WellFormed (.array element) :=
  WellFormed.array h

theorem recursive_tuple_preserves_well_formed
    {elements : List TypeTerm}
    (h : ∀ element, element ∈ elements → WellFormed element) :
    WellFormed (.tuple elements) := WellFormed.tuple h

theorem dictionary_requires_basic_key
    {key value : TypeTerm} (h : WellFormed (.dictionary key value)) : BasicKey key := by
  cases h with
  | dictionary keyBasic _ _ => exact keyBasic

structure OrderedResidual where
  records : List String
  deriving DecidableEq, Repr

def reverseByCardinality (targetCardinality : Nat) (residual : OrderedResidual) :
    Option (List String) :=
  if targetCardinality = residual.records.length then some residual.records else none

theorem residual_reverse_reconstructs_records (r : OrderedResidual) :
    reverseByCardinality r.records.length r = some r.records := by
  simp [reverseByCardinality]

theorem residual_reverse_rejects_cardinality_mismatch
    (target : Nat) (r : OrderedResidual) (h : target ≠ r.records.length) :
    reverseByCardinality target r = none := by
  simp [reverseByCardinality, h]

#print axioms recursive_array_preserves_well_formed
#print axioms recursive_tuple_preserves_well_formed
#print axioms dictionary_requires_basic_key
#print axioms residual_reverse_reconstructs_records
#print axioms residual_reverse_rejects_cardinality_mismatch

end Obsidia.GrammarResidual

/-
  F-06, obligation I : modèle fini « statut × nature » de la grammaire candidate.
  Complète IR_APPLICATION_GRAMMAR_CANDIDATE_V1.lean (inchangé), dont aucun théorème ne portait sur la phase « disponible ».
  Le tableau imprimé en fin de fichier est comparé, case par case, au programme Python : c'est un contrôle exhaustif sur un domaine fini,
  pas une preuve du programme.
-/

inductive Phase where
  | declared | available | invoked | observed
  deriving DecidableEq, Repr

inductive Statut where
  | DECLARED_NOT_EXECUTED | AVAILABLE_NOT_INVOKED | INVOCATION_OBSERVED | OPERATION_OBSERVED | EVENT_DECLARED
  | EVENT_OBSERVED | STATE_OBSERVED | TRANSFORMATION_EXECUTED | ERROR_OBSERVED | UNKNOWN
  deriving DecidableEq, Repr

inductive Nature where
  | declaration | invocation
  deriving DecidableEq, Repr

def tous : List Statut :=
  [.DECLARED_NOT_EXECUTED, .AVAILABLE_NOT_INVOKED, .INVOCATION_OBSERVED, .OPERATION_OBSERVED, .EVENT_DECLARED,
   .EVENT_OBSERVED, .STATE_OBSERVED, .TRANSFORMATION_EXECUTED, .ERROR_OBSERVED, .UNKNOWN]

def phase : Statut → Option Phase
  | .DECLARED_NOT_EXECUTED | .EVENT_DECLARED => some .declared
  | .AVAILABLE_NOT_INVOKED => some .available
  | .INVOCATION_OBSERVED => some .invoked
  | .UNKNOWN => none
  | _ => some .observed

def admis : Nature → Statut → Bool
  | .declaration, s => decide (s = .DECLARED_NOT_EXECUTED)
  | .invocation, s => decide (phase s ≠ some .declared ∧ phase s ≠ some .available)

theorem tous_est_complet (s : Statut) : s ∈ tous := by cases s <;> decide

theorem available_is_not_invoked (s : Statut) (h : phase s = some .available) : phase s ≠ some .invoked := by
  rw [h]; decide

theorem available_is_not_observed (s : Statut) (h : phase s = some .available) : phase s ≠ some .observed := by
  rw [h]; decide

theorem invocation_refuses_declared (s : Statut) (h : phase s = some .declared) : admis .invocation s = false := by
  simp [admis, h]

theorem invocation_refuses_available (s : Statut) (h : phase s = some .available) : admis .invocation s = false := by
  simp [admis, h]

theorem declaration_requires_declared (s : Statut) (h : admis .declaration s = true) : phase s = some .declared := by
  cases s <;> simp_all [admis, phase]

theorem no_status_serves_both (s : Statut) : ¬ (admis .declaration s = true ∧ admis .invocation s = true) := by
  cases s <;> decide

#print axioms invocation_refuses_declared
#print axioms invocation_refuses_available
#print axioms no_status_serves_both
#eval tous.forM fun s => IO.println s!"CASE {reprStr s} {admis .declaration s} {admis .invocation s}"

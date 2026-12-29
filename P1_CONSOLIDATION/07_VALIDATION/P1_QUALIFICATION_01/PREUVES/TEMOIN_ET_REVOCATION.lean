/-
P1-QUALIFICATION-01, Q07 : obligations différentielles des mécanismes ajoutés par cette campagne.
Modèle, pas extraction du programme. Hypothèses : signature infalsifiable, défis tirés sans collision,
lecture-puis-écriture indivisible (verrou du témoin, transaction SQLite). Aucun axiome ajouté, aucune admission.
-/
namespace P1Q01

/-- Une déclaration du témoin : numéro d'état et tête d'historique. -/
structure Decl where
  n : Nat
  tete : Nat
deriving DecidableEq

/-- `Temoin.recevoir` sous verrou : signe et garde si le numéro croît, sinon ne garde rien de neuf. Dernière en tête. -/
def recevoir : List Decl → Decl → List Decl
  | [], d => [d]
  | x :: s, d => if x.n < d.n then d :: x :: s else x :: s

def Croissant (s : List Decl) : Prop := s.Pairwise (fun a b => b.n < a.n)

theorem recevoir_croissant (s : List Decl) (d : Decl) (h : Croissant s) : Croissant (recevoir s d) := by
  cases s with
  | nil => simp [recevoir, Croissant]
  | cons x s =>
    by_cases hx : x.n < d.n
    · have e : recevoir (x :: s) d = d :: x :: s := by simp [recevoir, hx]
      rw [e]
      unfold Croissant at *
      refine List.pairwise_cons.mpr ⟨?_, h⟩
      intro b hb
      cases List.mem_cons.mp hb with
      | inl e => subst e; exact hx
      | inr m => exact Nat.lt_trans ((List.pairwise_cons.mp h).1 b m) hx
    · have e : recevoir (x :: s) d = x :: s := by simp [recevoir, hx]
      rw [e]; exact h

theorem toute_suite_croissante (ds : List Decl) : Croissant (ds.foldl recevoir []) := by
  have aux : ∀ (ds s : List Decl), Croissant s → Croissant (ds.foldl recevoir s) := by
    intro ds
    induction ds with
    | nil => intro s h; exact h
    | cons d ds ih => intro s h; exact ih _ (recevoir_croissant s d h)
  exact aux ds [] List.Pairwise.nil

/-- Sous verrou, un numéro n'a qu'une seule tête signée. -/
theorem une_seule_histoire (s : List Decl) (h : Croissant s) (a b : Decl) (ha : a ∈ s) (hb : b ∈ s) (e : a.n = b.n) : a = b := by
  induction s with
  | nil => cases ha
  | cons x s ih =>
    unfold Croissant at h
    rw [List.pairwise_cons] at h
    cases List.mem_cons.mp ha with
    | inl ea =>
      cases List.mem_cons.mp hb with
      | inl eb => rw [ea, eb]
      | inr mb => have := h.1 b mb; subst ea; omega
    | inr ma =>
      cases List.mem_cons.mp hb with
      | inl eb => have := h.1 a ma; subst eb; omega
      | inr mb => exact ih h.2 ma mb

/-- Le défaut constaté : deux lectures du même état, sans verrou, signent deux histoires sous le même numéro. -/
theorem sans_verrou_deux_histoires :
    ∃ (s : List Decl) (a b : Decl), Croissant s ∧ a ∈ recevoir s a ∧ b ∈ recevoir s b ∧ a.n = b.n ∧ a ≠ b := by
  refine ⟨[⟨1, 0⟩], ⟨2, 0⟩, ⟨2, 1⟩, ?_, ?_, ?_, rfl, ?_⟩
  · simp [Croissant]
  · simp [recevoir]
  · simp [recevoir]
  · decide

/-- Défis émis et non consommés. `presenter` accepte et retire. -/
def presenter (emis : List Nat) (d : Nat) : Bool × List Nat := (emis.contains d, emis.filter (· != d))

theorem un_defi_ne_sert_qu_une_fois (emis : List Nat) (d : Nat) : (presenter (presenter emis d).2 d).1 = false := by
  simp [presenter]

theorem un_defi_non_emis_est_refuse (emis : List Nat) (d : Nat) (h : d ∉ emis) : (presenter emis d).1 = false := by
  simp [presenter, h]

/-- Boucle d'une mission : le droit est relu avant chaque étape `i, i+1, …`. Rend les étapes lancées. -/
def derouler (droit : Nat → Bool) : Nat → Nat → List Nat
  | _, 0 => []
  | i, k + 1 => if droit i then i :: derouler droit (i + 1) k else []

/-- Aucune étape n'est lancée à partir du premier contrôle qui constate le retrait. -/
theorem rien_apres_le_retrait (droit : Nat → Bool) (r : Nat) (h : droit r = false) :
    ∀ (k i : Nat), i ≤ r → ∀ x ∈ derouler droit i k, x < r := by
  intro k
  induction k with
  | zero => intro i _ x hx; cases hx
  | succ k ih =>
    intro i hi x hx
    unfold derouler at hx
    split at hx
    · rename_i hd
      have hne : i ≠ r := by intro e; subst e; rw [h] at hd; cases hd
      cases List.mem_cons.mp hx with
      | inl e => omega
      | inr m => exact ih (i + 1) (by omega) x m
    · cases hx

end P1Q01

#print axioms P1Q01.toute_suite_croissante
#print axioms P1Q01.une_seule_histoire
#print axioms P1Q01.sans_verrou_deux_histoires
#print axioms P1Q01.un_defi_ne_sert_qu_une_fois
#print axioms P1Q01.un_defi_non_emis_est_refuse
#print axioms P1Q01.rien_apres_le_retrait

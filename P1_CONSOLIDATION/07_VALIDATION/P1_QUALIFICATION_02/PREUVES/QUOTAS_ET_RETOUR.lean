/-
P1-QUALIFICATION-02, Q02.05 : obligations des mécanismes ajoutés par cette campagne.
MODÈLE, pas extraction du programme : aucun raffinement n'est démontré. Hypothèses : lecture-puis-écriture indivisible
(transaction SQLite), empreintes sans collision, horloge non reculée. Aucun axiome ajouté, aucune admission.
-/
namespace P1Q02

/-- `occuper_session` : les places échues sont retirées, puis une place n'est prise que sous la limite. -/
def occuper (limite : Nat) (places : List Nat) (t expire : Nat) : Bool × List Nat :=
  let v := places.filter (fun e => t < e)
  if v.length < limite then (true, expire :: v) else (false, v)

theorem places_bornees (limite t expire : Nat) (places : List Nat) (h : places.length ≤ limite) :
    (occuper limite places t expire).2.length ≤ limite := by
  have hv : (places.filter (fun e => t < e)).length ≤ limite := Nat.le_trans (List.length_filter_le _ _) h
  unfold occuper
  simp only
  split
  · simp only [List.length_cons]; omega
  · exact hv

/-- Quel que soit l'ordre des demandes, venues d'un ou de plusieurs processus. -/
theorem toute_suite_bornee (limite : Nat) (ds : List (Nat × Nat)) :
    (ds.foldl (fun p d => (occuper limite p d.1 d.2).2) []).length ≤ limite := by
  have aux : ∀ (ds : List (Nat × Nat)) (p : List Nat), p.length ≤ limite →
      (ds.foldl (fun p d => (occuper limite p d.1 d.2).2) p).length ≤ limite := by
    intro ds
    induction ds with
    | nil => intro p h; exact h
    | cons d ds ih => intro p h; exact ih _ (places_bornees limite d.1 d.2 p h)
  exact aux ds [] (Nat.zero_le _)

/-- Marque : la base est la suite des empreintes du journal ; la marque retient (position, empreinte). -/
def recul (base : List Nat) (n h : Nat) : Bool := base[n]? != some h

theorem base_plus_courte_detectee (base : List Nat) (n h : Nat) (c : base.length ≤ n) : recul base n h = true := by
  have : base[n]? = none := List.getElem?_eq_none c
  simp [recul, this]

/-- Écrire davantage ne fait jamais crier au retour en arrière. -/
theorem ajout_jamais_signale (base suite : List Nat) (n h : Nat) (s : recul base n h = false) :
    recul (base ++ suite) n h = false := by
  have e : base[n]? = some h := by simpa [recul] using s
  have l : n < base.length := by
    rcases Nat.lt_or_ge n base.length with x | x
    · exact x
    · rw [List.getElem?_eq_none x] at e; cases e
  simp [recul, List.getElem?_append_left l, e]

/-- LIMITE, démontrée : une image complète (base et marque prises ensemble) passe le contrôle. Ce qui a été écrit après elle n'entre pas dans le contrôle. -/
theorem image_complete_indetectable (image : List Nat) (n h : Nat) (m : image[n]? = some h) : recul image n h = false := by
  simp [recul, m]

/-- Compteurs de défis par source : servir une source ne touche pas le compte d'une autre. -/
def compter (c : Nat → Nat) (s : Nat) : Nat → Nat := fun x => if x = s then c x + 1 else c x

theorem sources_independantes (c : Nat → Nat) (a b : Nat) (h : b ≠ a) : compter c a b = c b := by
  simp [compter, h]

/-- Journal borné : au-delà de la limite une action est refusée, une lecture non ; le refus s'ajoute, rien ne se retire. -/
def etape (limite : Nat) (journal : List Nat) (lecture : Bool) (entree : Nat) : Bool × List Nat :=
  (lecture || decide (journal.length < limite), journal ++ [entree])

theorem rien_n_est_efface (limite : Nat) (j : List Nat) (l : Bool) (e : Nat) : j <+: (etape limite j l e).2 := by
  simp [etape]

theorem journal_plein_aucune_action (limite : Nat) (j : List Nat) (e : Nat) (h : limite ≤ j.length) :
    (etape limite j false e).1 = false := by
  simp [etape, Nat.not_lt.mpr h]

end P1Q02

#print axioms P1Q02.toute_suite_bornee
#print axioms P1Q02.base_plus_courte_detectee
#print axioms P1Q02.ajout_jamais_signale
#print axioms P1Q02.image_complete_indetectable
#print axioms P1Q02.sources_independantes
#print axioms P1Q02.rien_n_est_efface
#print axioms P1Q02.journal_plein_aucune_action

-- Tables calculées par Lean, que l'implémentation doit reproduire (domaine fini).
def suites : Nat → List (List Nat)
  | 0 => [[]]
  | k + 1 => (suites k).flatMap (fun s => [1, 3, 6].map (fun d => d :: s))

#eval (suites 5).map (fun ds =>
  let r := (ds.zipIdx).foldl (fun (acc : List Nat × List Bool) (d, i) =>
    let x := P1Q02.occuper 2 acc.1 i (i + d); (x.2, acc.2 ++ [x.1])) ([], [])
  (ds, r.2.map (fun b => if b then 1 else 0)))

#eval ((List.range 4).flatMap (fun len => (List.range 4).flatMap (fun n => [10, 11, 12, 13].map (fun h =>
  (len, n, h, if P1Q02.recul ([10, 11, 12].take len) n h then 1 else 0)))))

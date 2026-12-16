import Std

namespace ObsidiaCodex2GeneratedActiveLaws

theorem tinygrad_i32_or_idempotence_model (x : BitVec 32) : x ||| x = x := by
  exact BitVec.or_self

#print axioms tinygrad_i32_or_idempotence_model

end ObsidiaCodex2GeneratedActiveLaws

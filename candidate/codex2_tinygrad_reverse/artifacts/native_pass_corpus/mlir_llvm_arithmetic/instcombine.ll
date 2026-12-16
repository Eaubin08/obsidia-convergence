; ModuleID = '/mnt/c/Users/User/obsidia-ir-tinygrad-reverse/candidate/codex2_tinygrad_reverse/artifacts/native_pass_corpus/mlir_llvm_arithmetic/translated.bc'
source_filename = "LLVMDialectModule"

define i32 @add_zero(i32 %0) {
  ret i32 %0
}

define i32 @sub_zero(i32 %0) {
  ret i32 %0
}

define i32 @mul_zero(i32 %0) {
  ret i32 0
}

define i32 @mul_one(i32 %0) {
  ret i32 %0
}

define i32 @div_one(i32 %0) {
  ret i32 %0
}

define i32 @rem_one(i32 %0) {
  ret i32 0
}

define i32 @and_zero(i32 %0) {
  ret i32 0
}

define i32 @or_zero(i32 %0) {
  ret i32 %0
}

define i32 @xor_zero(i32 %0) {
  ret i32 %0
}

define i1 @signed_less_self(i32 %0) {
  ret i1 false
}

define i32 @add_two_variables(i32 %0, i32 %1) {
  %3 = add i32 %0, %1
  ret i32 %3
}

!llvm.module.flags = !{!0}

!0 = !{i32 2, !"Debug Info Version", i32 3}

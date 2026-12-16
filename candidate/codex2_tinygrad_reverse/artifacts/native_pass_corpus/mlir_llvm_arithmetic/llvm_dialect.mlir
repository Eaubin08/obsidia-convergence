module {
  llvm.func @add_zero(%arg0: i32) -> i32 {
    llvm.return %arg0 : i32
  }
  llvm.func @sub_zero(%arg0: i32) -> i32 {
    llvm.return %arg0 : i32
  }
  llvm.func @mul_zero(%arg0: i32) -> i32 {
    %0 = llvm.mlir.constant(0 : i32) : i32
    llvm.return %0 : i32
  }
  llvm.func @mul_one(%arg0: i32) -> i32 {
    llvm.return %arg0 : i32
  }
  llvm.func @div_one(%arg0: i32) -> i32 {
    llvm.return %arg0 : i32
  }
  llvm.func @rem_one(%arg0: i32) -> i32 {
    %0 = llvm.mlir.constant(0 : i32) : i32
    llvm.return %0 : i32
  }
  llvm.func @and_zero(%arg0: i32) -> i32 {
    %0 = llvm.mlir.constant(0 : i32) : i32
    llvm.return %0 : i32
  }
  llvm.func @or_zero(%arg0: i32) -> i32 {
    llvm.return %arg0 : i32
  }
  llvm.func @xor_zero(%arg0: i32) -> i32 {
    llvm.return %arg0 : i32
  }
  llvm.func @signed_less_self(%arg0: i32) -> i1 {
    %0 = llvm.mlir.constant(false) : i1
    llvm.return %0 : i1
  }
  llvm.func @add_two_variables(%arg0: i32, %arg1: i32) -> i32 {
    %0 = llvm.add %arg0, %arg1  : i32
    llvm.return %0 : i32
  }
}


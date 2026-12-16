module {
  func.func @add_zero(%arg0: i32) -> i32 {
    return %arg0 : i32
  }
  func.func @sub_zero(%arg0: i32) -> i32 {
    return %arg0 : i32
  }
  func.func @mul_zero(%arg0: i32) -> i32 {
    %c0_i32 = arith.constant 0 : i32
    return %c0_i32 : i32
  }
  func.func @mul_one(%arg0: i32) -> i32 {
    return %arg0 : i32
  }
  func.func @div_one(%arg0: i32) -> i32 {
    return %arg0 : i32
  }
  func.func @rem_one(%arg0: i32) -> i32 {
    %c0_i32 = arith.constant 0 : i32
    return %c0_i32 : i32
  }
  func.func @and_zero(%arg0: i32) -> i32 {
    %c0_i32 = arith.constant 0 : i32
    return %c0_i32 : i32
  }
  func.func @or_zero(%arg0: i32) -> i32 {
    return %arg0 : i32
  }
  func.func @xor_zero(%arg0: i32) -> i32 {
    return %arg0 : i32
  }
  func.func @signed_less_self(%arg0: i32) -> i1 {
    %false = arith.constant false
    return %false : i1
  }
  func.func @add_two_variables(%arg0: i32, %arg1: i32) -> i32 {
    %0 = arith.addi %arg0, %arg1 : i32
    return %0 : i32
  }
}


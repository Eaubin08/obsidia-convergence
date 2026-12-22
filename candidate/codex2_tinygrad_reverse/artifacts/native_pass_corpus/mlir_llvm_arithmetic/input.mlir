module {
  func.func @add_zero(%x: i32) -> i32 {
    %zero = arith.constant 0 : i32
    %r = arith.addi %x, %zero : i32
    return %r : i32
  }
  func.func @sub_zero(%x: i32) -> i32 {
    %zero = arith.constant 0 : i32
    %r = arith.subi %x, %zero : i32
    return %r : i32
  }
  func.func @mul_zero(%x: i32) -> i32 {
    %zero = arith.constant 0 : i32
    %r = arith.muli %x, %zero : i32
    return %r : i32
  }
  func.func @mul_one(%x: i32) -> i32 {
    %one = arith.constant 1 : i32
    %r = arith.muli %x, %one : i32
    return %r : i32
  }
  func.func @div_one(%x: i32) -> i32 {
    %one = arith.constant 1 : i32
    %r = arith.divsi %x, %one : i32
    return %r : i32
  }
  func.func @rem_one(%x: i32) -> i32 {
    %one = arith.constant 1 : i32
    %r = arith.remsi %x, %one : i32
    return %r : i32
  }
  func.func @and_zero(%x: i32) -> i32 {
    %zero = arith.constant 0 : i32
    %r = arith.andi %x, %zero : i32
    return %r : i32
  }
  func.func @or_zero(%x: i32) -> i32 {
    %zero = arith.constant 0 : i32
    %r = arith.ori %x, %zero : i32
    return %r : i32
  }
  func.func @xor_zero(%x: i32) -> i32 {
    %zero = arith.constant 0 : i32
    %r = arith.xori %x, %zero : i32
    return %r : i32
  }
  func.func @signed_less_self(%x: i32) -> i1 {
    %r = arith.cmpi slt, %x, %x : i32
    return %r : i1
  }
  func.func @add_two_variables(%x: i32, %y: i32) -> i32 {
    %r = arith.addi %x, %y : i32
    return %r : i32
  }
}

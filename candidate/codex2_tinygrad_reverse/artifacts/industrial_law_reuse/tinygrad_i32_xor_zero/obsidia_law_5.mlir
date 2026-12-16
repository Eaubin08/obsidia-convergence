module {
  func.func @obsidia_law_5(%x: i32) -> i32 {
    %v0 = arith.constant 0 : i32
    %v1 = arith.xori %x, %v0 : i32
    return %v1 : i32
  }
}

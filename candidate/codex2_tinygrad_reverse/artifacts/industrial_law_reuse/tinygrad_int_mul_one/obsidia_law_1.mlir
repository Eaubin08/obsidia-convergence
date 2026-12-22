module {
  func.func @obsidia_law_1(%x: i32) -> i32 {
    %v0 = arith.constant 1 : i32
    %v1 = arith.muli %x, %v0 : i32
    return %v1 : i32
  }
}

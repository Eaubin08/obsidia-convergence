module {
  func.func @obsidia_law_6(%x: i32) -> i32 {
    %v0 = arith.ori %x, %x : i32
    return %v0 : i32
  }
}

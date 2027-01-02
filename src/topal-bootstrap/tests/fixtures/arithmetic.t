use language (version is v0.1)
adjust is fn (left : Int, right : Int) -> Int
  delta is left - right
  negative is delta < 0
  negative
    true then negate delta
    otherwise delta

# Keep large intermediate values live across signs and calls.
limit is 18_446_744_073_709_551_616
first is limit + 1
second is limit - 1
n is first * second
n adjust -1

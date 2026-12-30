use language (version is v0.1)

increment is fn (n : Int) -> Int
  n + 1

make-offset is fn (offset : Int) -> Function
  { value } value + offset

keep is fn static (point : (Int, String)) -> Function
  { ignored } point

local is fn (x : Int) -> Int
  transform is make-offset (increment x)
  transform 20

offset is 99
first is make-offset (increment 1)
other is make-offset (increment 5)
alias is first
pair is keep (7, "seven")
(first 40, other 40, alias 0, pair 1, local 21, first, pair)

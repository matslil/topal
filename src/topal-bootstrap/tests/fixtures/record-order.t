use language (version is v0.1)

initial is fn (x : Int) -> Int
  x + 1

increment is fn (x : Int) -> Int
  x + 1

suffix is fn (text : String) -> String
  text concat "!"

local is fn (n : Int) -> Int
  point is (x is n, y is n + 1)
  swapped is point with (y is point x, x is point y)
  ((swapped x) - (swapped y)) + (point x)

original is (z is initial 40, a is "label", flag is true)
changed is original with (a is suffix (original a), z is increment (original z))
copy is changed with (flag is false)
(original z, changed z, copy a, original a, changed flag, copy flag, local 41)

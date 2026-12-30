use language (version is v0.1)

offset is 38

add is fn ((x : Int, n : Int default 1)) -> Int
  (x + n) + (@ offset)

read is fn (item : Record (value : Int, flag : Boolean)) -> Int
  (item value) + (root extra)

answer is fn () -> Int
  root total

extra is add (x is 1)
total is read (flag is true, value is 2)
answer ()

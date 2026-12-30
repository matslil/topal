use language (version is v0.1)

initial is fn (n : Int) -> Int
  n + 1

unused is 12
before is initial 40
flag is true

read is fn (before : Int) -> (Boolean, Int, Int, Int, Int)
  (@ flag, @ before, before, root later, root before)

relay is fn (before : Int) -> (Boolean, Int, Int, Int, Int)
  read before

later is 42
relay 7

use language (version is v0.1)

initial is fn (n : Int) -> Int
  n + 1

next is fn static (n : Int) -> Int
  n + 1

pub answer is initial 40
earlier : Scope is root
later is true
copy is use earlier
(copy, copy answer, root answer, root later, earlier next 41)

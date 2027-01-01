use language (version is v0.1)

head is fn (xs : List String) -> String
  xs
    Empty then "-"
    Entry (x, rest) then x

last-entry is fn (source : String) -> String
  nil is Empty String
  last is (unicode-scalar-characters source) fold nil { prior, ch } nil prepend ("" concat ch)
  head last

solve is fn (source : String) -> String
  a is last-entry source
  b is last-entry source
  c is last-entry source
  d is last-entry source
  e is last-entry source
  f is last-entry source
  g is last-entry source
  h is last-entry source
  i is last-entry source
  a concat b concat c concat d concat e concat f concat g concat h concat i

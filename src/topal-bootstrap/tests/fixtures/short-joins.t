use language (version is v0.1)

label is fn (source : String) -> String
  (unicode-scalar-characters source) fold "" { prior, ch } "0123456789ab" concat ch

solve is fn (source : String) -> String
  first is "A" concat "b"
  second is "B" concat "A"
  saved is first concat second concat first
  a is label source
  b is label source
  c is label source
  d is label source
  e is label source
  f is label source
  saved concat a concat b concat c concat d concat e concat f

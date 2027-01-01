use language (version is v0.1)

last-label is fn (source : String) -> String
  (unicode-scalar-characters source) fold "" { prior, ch } "0123456789abcdef0123456789abcdef" concat ch

solve is fn (source : String) -> String
  a is last-label source
  b is last-label source
  c is last-label source
  d is last-label source
  e is last-label source
  f is last-label source
  a concat b concat c concat d concat e concat f

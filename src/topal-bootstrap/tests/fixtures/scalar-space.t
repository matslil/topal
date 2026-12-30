use language (version is v0.1)

last is fn (source : String) -> String
  (unicode-scalar-characters source) fold "" { prior, ch } "" concat ch

three is fn (source : String) -> String
  (last source) concat (last source) concat (last source)

solve is fn (source : String) -> String
  (three source) concat (three source) concat (three source)

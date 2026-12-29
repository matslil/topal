use language (version is v0.1)
choose is fn (text : String) -> String
  text
    = "x" then "!"
    otherwise text
solve is fn (source : String) -> String
  mapped is (unicode-scalar-characters source) fold "" { state, character } state concat (choose ("" concat character))
  source concat ":" concat mapped

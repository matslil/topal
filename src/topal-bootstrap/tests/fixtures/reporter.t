use language (version is v0.1)

compiler-diagnostic is fn (source : String) -> String
  source concat source concat source

solve is fn (source : String) -> String
  source
    = "success" then "module"
    otherwise ""

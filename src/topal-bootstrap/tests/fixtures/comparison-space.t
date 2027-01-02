use language (version is v0.1)

compare-text is fn ((left : String, right : String)) -> String
  left
    = right then "y"
    otherwise "n"

solve is fn (source : String) -> String
  left is source concat "a"
  same is source concat "a"
  different is source concat "b"
  rounds is "12345678901234567890123456789012345678901234567890123456789012345"
  (unicode-scalar-characters rounds) fold "" { result, step } result concat (compare-text (left, same)) concat (compare-text (left, different))

use language (version is v0.1)
choose is fn ((needle : String, previous : String, word : String)) -> String
  word
    = needle then "found"
    otherwise previous

lookup is fn ((needle : String, words : List String)) -> String
  words fold "missing" { prior, word } choose (needle, prior, word)

describe is fn ((query : String, words : List String)) -> String
  words
    Empty then "none"
    Entry (front, remaining) then front concat ":" concat (lookup (query, remaining))

solve is fn (source : String) -> String
  initial is Empty String
  names is initial prepend "a" prepend "b" prepend "names"
  describe (source, names)

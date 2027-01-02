use language (version is v0.1)

label is fn (item : String) -> String
  item concat "!"

describe is fn (item : String) -> String
  key is label item
  alias : String is key
  words is one alias
  result is words fold "" { text, word } text concat word
  result
    = key then alias
    otherwise "wrong"

pick is fn (items : List String) -> String
  fallback is label "none"
  items
    Empty then fallback
    Entry (head, tail) then head concat fallback

(describe "Topal", pick (empty List String), pick (one "first"))

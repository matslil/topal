use language (version is v0.1)

words is fn (item : String) -> List String
  (one item) prepend "first"

start is fn () -> String
  "start:"

join is fn (items : List String) -> String
  (items reverse) fold "" { prior, item } prior concat item

none is fn () -> List Boolean
  Empty Boolean

text is (words "last") fold (start ()) { prior, item } prior concat item
reversed is join (words "last")
flags is (none ()) fold true { prior, item } prior and item
(text, reversed, flags,
 (one true) fold false { prior, item } prior or item,
 (one "abc") fold (0, "x") { prior, item } (42, item))

use language (version is v0.1)
# A quote, hash and braces inside the tag must survive both folds.
solve is fn (source : String) -> String
  prefix is tag""#{
}"tag
  loop is (unicode-scalar-characters source) fold "" { acc, item } acc concat prefix concat item
  words is (Empty String) prepend source prepend loop
  words fold (prefix concat ":") { acc, item } acc concat item

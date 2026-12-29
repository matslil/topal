use language (version is v0.1)

width is fn (text : String) -> String
  text byte-count Utf8
    = 1 then "1"
    = 2 then "2"
    = 3 then "3"
    otherwise "4"

append is fn (result : String, scalar : String) -> String
  result concat (width scalar) concat scalar

solve is fn (source : String) -> String
  (unicode-scalar-characters source) fold "" { state, ch } state append ("" concat ch)

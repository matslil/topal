use language (version is v0.1)

# TK-LINUX-ELF-INTERPRETER-001. Rows are decoded unsigned fields in
# table order. Only the first PT_INTERP can determine a name request.
pub InterpreterSelection is Union
  NoInterpreter
  BadInterpreterSize
  InterpreterRange : (Int, Int)

consider is fn (
  prior : Optional (Int, Int, Int),
  (kind : Int, offset : Int, size : Int)
) -> Optional (Int, Int, Int)
  prior
    Some row then prior
    None then match-type (kind, offset, size)

match-type is fn ((kind : Int, offset : Int, size : Int)) -> Optional (Int, Int, Int)
  absent : Optional (Int, Int, Int) is None
  kind = 3
    false then absent
    true then Some (kind, offset, size)

check-size is fn ((kind : Int, offset : Int, size : Int), maximum : Int) -> InterpreterSelection
  (offset >= 0) and ((size >= 2) and (size <= maximum))
    true then InterpreterRange (offset, size)
    false then BadInterpreterSize

pub select-interpreter is fn (rows : List (Int, Int, Int), maximum : Int) -> InterpreterSelection
  absent : Optional (Int, Int, Int) is None
  first is rows fold absent { choice, row } consider (choice, row)
  first
    None then NoInterpreter
    Some row then check-size (row, maximum)

# Keep the position of the first NUL while checking the entire field.
advance is fn (
  (length : Int, ended : Boolean, last : Int, valid : Boolean), byte : Int
) -> (Int, Boolean, Int, Boolean)
  stop is ended or (byte = 0)
  octet is (byte >= 0) and (byte <= 255)
  stop
    true then (length, true, byte, valid and octet)
    false then (length + 1, false, byte, valid and octet)

finish is fn (
  bytes : List Int,
  (length : Int, ended : Boolean, last : Int, valid : Boolean)
) -> Optional List Int
  absent : Optional List Int is None
  valid and (ended and (last = 0))
    false then absent
    true then Some (bytes select-index (0 .. length))

pub interpreter-name is fn (bytes : List Int, maximum : Int) -> Optional List Int
  absent : Optional List Int is None
  size : Int is entry-count bytes
  (size >= 2) and (size <= maximum)
    false then absent
    true then finish (bytes, bytes fold (0, false, 1, true) { state, byte } advance (state, byte))

use language (version is v0.1)

# TK-LINUX-PROCESS-COUNT-001. Follow one observed chain of accounts.
# The stored ceiling at each step applies to the next account.
CountState is Union
  InvalidChain
  CheckNext : (Int, Int, Int, List Int, Boolean)
  AtInitial : Boolean

next-account is fn (
  (parent : Int, creator : Int, ceiling : Int),
  (last : Boolean, maximum : Int, seen : List Int, over : Boolean)
) -> CountState
  last
    true then finish-chain ((parent, creator, ceiling), over)
    false then require-parent ((parent, creator, ceiling), (maximum, seen, over))

finish-chain is fn ((parent : Int, creator : Int, ceiling : Int), over : Boolean) -> CountState
  (parent = 0) and ((creator = 0) and (ceiling = 0))
    true then AtInitial over
    false then InvalidChain

require-parent is fn (
  (parent : Int, creator : Int, ceiling : Int), (maximum : Int, seen : List Int, over : Boolean)
) -> CountState
  identified is (parent > 0) and (creator >= 0)
  identified and ((ceiling >= 0) and (ceiling <= maximum))
    true then CheckNext (parent, creator, ceiling, seen, over)
    false then InvalidChain

inspect-account is fn (
  (expected : Int, owner : Int, bound : Int, seen : List Int, over : Boolean, initial : Int, maximum : Int),
  (space : Int, user : Int, count : Int, parent : Int, creator : Int, ceiling : Int)
) -> CountState
  matches is (space = expected) and (user = owner)
  fits is (count >= (-1 - maximum)) and (count <= maximum)
  excess is over or ((count < 0) or (count > bound))
  matches and (fits and (not (seen contains-entry space)))
    false then InvalidChain
    true then next-account ((parent, creator, ceiling), (space = initial, maximum, seen prepend space, excess))

check-account is fn (
  (space : Int, user : Int, bound : Int, seen : List Int, over : Boolean),
  (row : (Int, Int, Int, Int, Int, Int), initial : Int, maximum : Int)
) -> CountState
  inspect-account ((space, user, bound, seen, over, initial, maximum), row)

advance is fn (state : CountState, input : ((Int, Int, Int, Int, Int, Int), Int, Int)) -> CountState
  state
    CheckNext expected then check-account (expected, input)
    otherwise InvalidChain

first-bound is fn (soft : Int, maximum : Int) -> Int
  soft > maximum
    true then maximum
    false then soft

pub process-excess is fn (
  (initial : Int, space : Int, user : Int),
  (maximum : Int, soft : Int, rows : List (Int, Int, Int, Int, Int, Int))
) -> Optional Boolean
  absent : Optional Boolean is None
  labels is (initial > 0) and ((space > 0) and (user >= 0))
  limits is (maximum > 0) and ((soft >= 0) and (soft <= ((2 * maximum) + 1)))
  labels and limits
    false then absent
    true then walk ((initial, space, user), (maximum, soft, rows))

walk is fn (
  (initial : Int, space : Int, user : Int),
  (maximum : Int, soft : Int, rows : List (Int, Int, Int, Int, Int, Int))
) -> Optional Boolean
  absent : Optional Boolean is None
  empty : List Int is Empty
  start is CheckNext (space, user, first-bound (soft, maximum), empty, false)
  result is rows fold start { state, row } advance (state, (row, initial, maximum))
  result
    AtInitial over then Some over
    otherwise absent

# Carry the owner's opaque image and attempt number through measurement.
measure is fn (
  (image : (Int, Int, Int, Int, Int, Int), serial : Int, initial : Int, space : Int, user : Int, maximum : Int),
  (soft : Int, rows : List (Int, Int, Int, Int, Int, Int))
) -> Optional Boolean
  absent : Optional Boolean is None
  serial > 0
    true then process-excess ((initial, space, user), (maximum, soft, rows))
    false then absent

pub process-measure is fn (
  checked : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, Int, Int), snapshot : (Int, List (Int, Int, Int, Int, Int, Int))
) -> Record (checked : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, Int, Int), over : Optional Boolean)
  absent : Optional Boolean is None
  checked
    None then (checked is checked, over is absent)
    Some key then (checked is checked, over is measure (key, snapshot))

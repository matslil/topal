use language (version is v0.1)
use library policy (version is v0.1)

# TK-DEC-652. The allocator keeps every handle. Only its observations
# and the independently retained first assignment enter this comparison.
identity? is fn (value : Int) -> Boolean
  (value > 0) and (value < 18446744073709551616)

matches? is fn (
  (life : Int, generation : Int, first : Int, slot : Int, page : Int, base : Int, mask : Int, ticket : Int),
  (owner : (Int, Int, Int, Int), retained : (Int, Int, Int, Int, Int, Int, Int, Int), provider : Int, grant : Int)
) -> Boolean
  current is (life, generation, first, slot) = owner
  current and (retained = (life, generation, first, slot, page, base, provider, grant))

check-row is fn (
  (life : Int, generation : Int, first : Int, provider : Int, width : Int, count : Int),
  (grants : List Int, retained : (Int, Int, Int, Int, Int, Int, Int, Int), record : List Int, instance : Int, grant : Int, payload : List Int)
) -> Boolean
  observed is policy elf-loads observe-slot (width, record)
  slot : Int is entry-count grants
  owner is (life, generation, first, slot)
  fresh is grants fold true { ok, earlier } ok and (not (earlier = grant))
  live is (instance = provider) and ((identity? grant) and fresh)
  observed facts
    None then false
    Some fields then (live and ((observed bytes) = payload)) and (matches? (fields, (owner, retained, provider, grant)))

advance is fn (
  (valid : Boolean, grants : List Int, records : List List Int),
  (reservation : (Int, Int, Int, Int, Int, Int), retained : (Int, Int, Int, Int, Int, Int, Int, Int), record : List Int, instance : Int, grant : Int, payload : List Int)
) -> (Boolean, List Int, List List Int)
  valid and (check-row (reservation, (grants, retained, record, instance, grant, payload)))
    false then (false, grants, records)
    true then (true, grants append grant, records append record)

finish is fn ((valid : Boolean, grants : List Int, records : List List Int)) -> List List Int
  empty : List List Int is Empty
  valid
    false then empty
    true then records

pub checked-records is fn (
  (life : Int, generation : Int, first : Int, provider : Int, width : Int, count : Int),
  rows : List ((Int, Int, Int, Int, Int, Int, Int, Int), List Int, Int, Int, List Int)
) -> List List Int
  empty : List List Int is Empty
  grants : List Int is Empty
  reservation is (life, generation, first, provider, width, count)
  ready is (identity? provider) and ((count > 0) and (count = (entry-count rows)))
  ready
    false then empty
    true then finish (rows fold (true, grants, empty) { state, (key, record, instance, grant, payload) } advance (state, (reservation, key, record, instance, grant, payload)))

# TK-DEC-664. Join the observed metadata with the independent target
# report before checking the staging records, live grants and payloads.
BindingReads is Union
  BadBindingRead
  ReadingBindings : (List ((Int, Int, Int, Int, Int, Int, Int, Int), List Int, Int, Int, List Int), List (Int, Int, Int, Int, Boolean, Boolean, Boolean))

join-binding is fn (
  (key : (Int, Int, Int, Int, Int, Int, Int, Int), target : (Int, Int, Int, Int, Boolean, Boolean, Boolean)),
  (rows : List ((Int, Int, Int, Int, Int, Int, Int, Int), List Int, Int, Int, List Int), targets : List (Int, Int, Int, Int, Boolean, Boolean, Boolean), record : List Int, instance : Int, grant : Int, payload : List Int, proposed : (Int, Int, Int, Int, Boolean, Boolean, Boolean))
) -> BindingReads
  target = proposed
    false then BadBindingRead
    true then ReadingBindings (rows append (key, record, instance, grant, payload), targets append target)

read-binding is fn (
  (rows : List ((Int, Int, Int, Int, Int, Int, Int, Int), List Int, Int, Int, List Int), targets : List (Int, Int, Int, Int, Boolean, Boolean, Boolean)),
  (width : Int, bytes : List Int, record : List Int, instance : Int, grant : Int, payload : List Int, proposed : (Int, Int, Int, Int, Boolean, Boolean, Boolean))
) -> BindingReads
  policy elf-loads observe-binding (width, bytes)
    None then BadBindingRead
    Some fields then join-binding (fields, (rows, targets, record, instance, grant, payload, proposed))

next-binding is fn (
  state : BindingReads, input : (Int, List Int, List Int, Int, Int, List Int, (Int, Int, Int, Int, Boolean, Boolean, Boolean))
) -> BindingReads
  state
    BadBindingRead then BadBindingRead
    ReadingBindings fields then read-binding (fields, input)

binding-lists is fn (
  (rows : List ((Int, Int, Int, Int, Int, Int, Int, Int), List Int, Int, Int, List Int), targets : List (Int, Int, Int, Int, Boolean, Boolean, Boolean))
) -> Record (rows : List ((Int, Int, Int, Int, Int, Int, Int, Int), List Int, Int, Int, List Int), targets : List (Int, Int, Int, Int, Boolean, Boolean, Boolean))
  (rows is rows, targets is targets)

pub binding-inventory is fn (
  width : Int, inputs : List (List Int, List Int, Int, Int, List Int, (Int, Int, Int, Int, Boolean, Boolean, Boolean))
) -> Record (rows : List ((Int, Int, Int, Int, Int, Int, Int, Int), List Int, Int, Int, List Int), targets : List (Int, Int, Int, Int, Boolean, Boolean, Boolean))
  none : List ((Int, Int, Int, Int, Int, Int, Int, Int), List Int, Int, Int, List Int) is Empty
  empty : List (Int, Int, Int, Int, Boolean, Boolean, Boolean) is Empty
  initial is ReadingBindings (none, empty)
  result is inputs fold initial { state, (bytes, record, instance, grant, payload, proposed) } next-binding (state, (width, bytes, record, instance, grant, payload, proposed))
  result
    BadBindingRead then (rows is none, targets is empty)
    ReadingBindings fields then binding-lists fields

# TK-DEC-654. Only the complete checked inventory can supply the keys.
# The provider reports target rights independently of staging rights.
Targets is Union
  BadTargets
  CheckingTargets : (List (Int, Int, Int, Int, Boolean, Boolean, Boolean), List (Int, Int, Int, Int, Int, Int, Boolean, Boolean, Boolean))

accept-target is fn (
  (life : Int, generation : Int, first : Int, slot : Int, page : Int, base : Int, provider : Int, grant : Int),
  (width : Int, target : (Int, Int, Int, Int, Boolean, Boolean, Boolean), rest : List (Int, Int, Int, Int, Boolean, Boolean, Boolean), runs : List (Int, Int, Int, Int, Int, Int, Boolean, Boolean, Boolean))
) -> Targets
  expected is (provider, grant, base, base + width)
  push-target (target, (expected, (life, generation, first, slot), rest, runs))

push-target is fn (
  (provider : Int, grant : Int, low : Int, high : Int, read : Boolean, write : Boolean, execute : Boolean),
  (expected : (Int, Int, Int, Int), owner : (Int, Int, Int, Int), rest : List (Int, Int, Int, Int, Boolean, Boolean, Boolean), runs : List (Int, Int, Int, Int, Int, Int, Boolean, Boolean, Boolean))
) -> Targets
  matches is expected = (provider, grant, low, high)
  matches and (not (write and execute))
    false then BadTargets
    true then CheckingTargets (rest, runs append (target-run (owner, (low, high, read, write, execute))))

target-run is fn (
  (life : Int, generation : Int, first : Int, slot : Int),
  (low : Int, high : Int, read : Boolean, write : Boolean, execute : Boolean)
) -> (Int, Int, Int, Int, Int, Int, Boolean, Boolean, Boolean)
  (life, generation, first, slot, low, high, read, write, execute)

next-target is fn (
  (targets : List (Int, Int, Int, Int, Boolean, Boolean, Boolean), runs : List (Int, Int, Int, Int, Int, Int, Boolean, Boolean, Boolean)),
  (width : Int, key : (Int, Int, Int, Int, Int, Int, Int, Int))
) -> Targets
  targets
    Empty then BadTargets
    Entry (target, rest) then accept-target (key, (width, target, rest, runs))

check-target is fn (cursor : Targets, input : (Int, (Int, Int, Int, Int, Int, Int, Int, Int))) -> Targets
  cursor
    BadTargets then BadTargets
    CheckingTargets fields then next-target (fields, input)

no-handoff is fn () -> Record (records : List List Int, runs : List (Int, Int, Int, Int, Int, Int, Boolean, Boolean, Boolean))
  records : List List Int is Empty
  runs : List (Int, Int, Int, Int, Int, Int, Boolean, Boolean, Boolean) is Empty
  (records is records, runs is runs)

finish-targets is fn (
  (remaining : List (Int, Int, Int, Int, Boolean, Boolean, Boolean), runs : List (Int, Int, Int, Int, Int, Int, Boolean, Boolean, Boolean)),
  records : List List Int
) -> Record (records : List List Int, runs : List (Int, Int, Int, Int, Int, Int, Boolean, Boolean, Boolean))
  empty? remaining
    false then no-handoff ()
    true then (records is records, runs is runs)

handoff is fn (cursor : Targets, records : List List Int) -> Record (records : List List Int, runs : List (Int, Int, Int, Int, Int, Int, Boolean, Boolean, Boolean))
  cursor
    BadTargets then no-handoff ()
    CheckingTargets fields then finish-targets (fields, records)

pub checked-handoff is fn (
  (life : Int, generation : Int, first : Int, provider : Int, width : Int, count : Int),
  (rows : List ((Int, Int, Int, Int, Int, Int, Int, Int), List Int, Int, Int, List Int), targets : List (Int, Int, Int, Int, Boolean, Boolean, Boolean))
) -> Record (records : List List Int, runs : List (Int, Int, Int, Int, Int, Int, Boolean, Boolean, Boolean))
  records is checked-records ((life, generation, first, provider, width, count), rows)
  empty : List (Int, Int, Int, Int, Int, Int, Boolean, Boolean, Boolean) is Empty
  start is CheckingTargets (targets, empty)
  (entry-count records) = 0
    true then no-handoff ()
    false then handoff ((rows fold start { cursor, (key, record, instance, grant, data) } check-target (cursor, (width, key))), records)

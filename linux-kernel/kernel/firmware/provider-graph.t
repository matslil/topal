use language (version is v0.1)
use library std (version is v0.1)
# TK-DRIVER-GRAPH-001. A link goes from a consumer to its supplier.
# Identity and service provenance stay with the caller's snapshot.

include-once is fn (values : List Int, item : Int) -> List Int
  values contains-entry item
    true then values
    false then values append item

include-target is fn ((values : List Int, item : Int, selected : Boolean)) -> List Int
  selected
    true then include-once (values, item)
    false then values

neighbours is fn (links : List (Int, Int), owner : Int) -> List Int
  empty : List Int is Empty
  links fold empty { values, (source, target) } include-target (values, target, source = owner)

select-row is fn ((previous : List Int, row : List Int, selected : Boolean)) -> List Int
  selected
    true then row
    false then previous

targets is fn (table : List (Int, List Int), owner : Int) -> List Int
  empty : List Int is Empty
  table fold empty { previous, (id, row) } select-row (previous, row, id = owner)

through is fn ((row : List Int, via : Int, extra : List Int)) -> List Int
  row contains-entry via
    true then extra fold row { found, target } include-once (found, target)
    false then row

# Every row reads the preceding table. A node is never added to its own
# row merely for existing. Self reachability must come from a real link.
extend is fn (table : List (Int, List Int), via : Int) -> List (Int, List Int)
  extra is targets (table, via)
  empty : List (Int, List Int) is Empty
  table fold empty { result, (owner, row) } result append (owner, through (row, via, extra))

closure is fn (links : List (Int, Int)) -> List (Int, List Int)
  empty : List Int is Empty
  consumers is links fold empty { ids, (source, target) } include-once (ids, source)
  rows : List (Int, List Int) is Empty
  direct is consumers fold rows { table, owner } table append (owner, neighbours (links, owner))
  consumers fold direct { table, via } extend (table, via)

classify is fn ((source : Int, target : Int, row : List Int, cyclic : List Int)) -> (Int, Int, Boolean, Boolean)
  member is row contains-entry source
  reaches is cyclic fold false { found, id } found or (row contains-entry id)
  (source, target, member, (not member) and reaches)

pub analyze is fn (links : List (Int, Int)) -> List (Int, Int, Boolean, Boolean)
  table is closure links
  empty : List Int is Empty
  cyclic is table fold empty { ids, (id, row) } include-target (ids, id, row contains-entry id)
  results : List (Int, Int, Boolean, Boolean) is Empty
  links fold results { rows, (source, target) } rows append (classify (source, target, targets (table, target), cyclic))

# Hosted input is a sequence of nonnegative decimal endpoint pairs.
# A malformed token, negative identity or unmatched endpoint rejects it all.
words is std text words
parse-int is std parse int

append-id is fn ((links : List (Int, Int), pending : Int, valid : Boolean, value : Int)) -> (List (Int, Int), Int, Boolean)
  pending < 0
    true then (links, value, valid and (value >= 0))
    false then (links append (pending, value), -1, valid and (value >= 0))

read-id is fn ((links : List (Int, Int), pending : Int, valid : Boolean), value : Optional Int) -> (List (Int, Int), Int, Boolean)
  value
    None then (links, pending, false)
    Some id then append-id (links, pending, valid, id)

finish is fn ((links : List (Int, Int), pending : Int, valid : Boolean)) -> Optional List (Int, Int, Boolean, Boolean)
  absent : Optional List (Int, Int, Boolean, Boolean) is None
  valid and (pending = -1)
    true then Some (analyze links)
    false then absent

solve is fn (input : String) -> Optional List (Int, Int, Boolean, Boolean)
  empty : List (Int, Int) is Empty
  parsed is (words input) fold (empty, -1, true) { state, token } read-id (state, parse-int token)
  finish parsed

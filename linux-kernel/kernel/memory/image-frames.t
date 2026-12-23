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

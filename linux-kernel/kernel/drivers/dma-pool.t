use language (version is v0.1)

# TK-DEC-863. A provider holds the disjoint storage. A slot describes
# (name, capacity, start alignment). A claim records the ever-fresh
# label, slot name, usable length and guaranteed request alignment.
# Only this device, lifetime and domain can consume the label interval.
pub Pool is Union
  InvalidPool
  Inventory : ((Int, Int, Int), Int, Int, List (Int, Int, Int), List (Int, Int, Int, Int))

empty : List (Int, Int, Int, Int) is Empty

positive? is fn (value : Int) -> Boolean
  (value > 0) and (value < 18446744073709551616)

power? is fn (alignment : Int) -> Boolean
  powers is collect (1 iterate ({ n } n * 2) take-while ({ n } n <= alignment))
  powers contains-entry alignment

shape? is fn ((length : Int, alignment : Int)) -> Boolean
  (positive? length) and (positive? alignment)
    false then false
    true then power? alignment

check-slot is fn (
  (valid : Boolean, names : List Int), (slot : Int, capacity : Int, alignment : Int)
) -> (Boolean, List Int)
  distinct is (positive? slot) and (not (names contains-entry slot))
  (valid and (distinct and (shape? (capacity, alignment))), names append slot)

valid-slots? is fn ((valid : Boolean, names : List Int)) -> Boolean
  valid and (not (empty? names))

pub open-pool is fn (
  (device : Int, lifetime : Int, domain : Int),
  (start : Int, stop : Int, slots : List (Int, Int, Int))
) -> Pool
  names : List Int is Empty
  owner is (positive? device) and ((positive? lifetime) and (positive? domain))
  labels is (positive? start) and ((start < stop) and (stop <= 18446744073709551616))
  checked is slots fold (true, names) { state, slot } check-slot (state, slot)
  owner and (labels and (valid-slots? checked))
    false then InvalidPool
    true then Inventory ((device, lifetime, domain), start, stop, slots, empty)

inventory-claims is fn (
  (owner : (Int, Int, Int), next : Int, stop : Int, slots : List (Int, Int, Int), held : List (Int, Int, Int, Int))
) -> List (Int, Int, Int, Int)
  held

pub live-claims is fn (pool : Pool) -> List (Int, Int, Int, Int)
  pool
    InvalidPool then empty
    Inventory state then inventory-claims state

fits? is fn ((length : Int, required : Int), (capacity : Int, alignment : Int)) -> Boolean
  (capacity >= length) and (alignment >= required)

available? is fn (
  (slot : Int, capacity : Int, alignment : Int),
  (shape : (Int, Int), held : List (Int, Int, Int, Int))
) -> Boolean
  live is held fold false { found, (label, name, size, boundary) } found or (name = slot)
  (not live) and (fits? (shape, (capacity, alignment)))

# No allocation is visible to the caller until the complete batch fits.
Attempt is Union
  Shortage
  Pending : (Pool, List (Int, Int, Int, Int))

claim-for is fn ((label : Int, slot : Int), (length : Int, required : Int)) -> (Int, Int, Int, Int)
  (label, slot, length, required)

slot-name is fn ((name : Int, capacity : Int, alignment : Int)) -> Int
  name

claim-slot is fn (
  (owner : (Int, Int, Int), next : Int, stop : Int, slots : List (Int, Int, Int), held : List (Int, Int, Int, Int)),
  (chosen : Optional (Int, Int, Int), shape : (Int, Int), batch : List (Int, Int, Int, Int))
) -> Attempt
  chosen
    None then Shortage
    Some slot then take-slot ((owner, next, stop, slots, held), (claim-for ((next, slot-name slot), shape), batch))

take-slot is fn (
  (owner : (Int, Int, Int), next : Int, stop : Int, slots : List (Int, Int, Int), held : List (Int, Int, Int, Int)),
  (claim : (Int, Int, Int, Int), batch : List (Int, Int, Int, Int))
) -> Attempt
  pool is Inventory (owner, next + 1, stop, slots, held append claim)
  Pending (pool, batch append claim)

select-slot is fn (
  (owner : (Int, Int, Int), next : Int, stop : Int, slots : List (Int, Int, Int), held : List (Int, Int, Int, Int)),
  (source : (Int, Int, Int), shape : (Int, Int), batch : List (Int, Int, Int, Int))
) -> Attempt
  fits is slots select { slot } available? (slot, (shape, held))
  (owner = source) and ((next < stop) and (shape? shape))
    false then Shortage
    true then claim-slot ((owner, next, stop, slots, held), (first fits, shape, batch))

reserve-one is fn (
  (pool : Pool, batch : List (Int, Int, Int, Int)), (source : (Int, Int, Int), shape : (Int, Int))
) -> Attempt
  pool
    InvalidPool then Shortage
    Inventory state then select-slot (state, (source, shape, batch))

reserve-next is fn (attempt : Attempt, item : ((Int, Int, Int), (Int, Int))) -> Attempt
  attempt
    Shortage then Shortage
    Pending state then reserve-one (state, item)

reserve-all is fn (pool : Pool, (source : (Int, Int, Int), shapes : List (Int, Int))) -> Attempt
  initial is Pending (pool, empty)
  empty? shapes
    true then Shortage
    false then shapes fold initial { state, shape } reserve-next (state, (source, shape))

# TK-DEC-864. Return the grant with its batch. Only a successful
# reservation can supply the owner and claims to the caller.
absent : Optional ((Int, Int, Int), List (Int, Int, Int, Int)) is None

claimed is fn (
  (pool : Pool, batch : List (Int, Int, Int, Int)), source : (Int, Int, Int)
) -> (Pool, Optional ((Int, Int, Int), List (Int, Int, Int, Int)))
  (pool, Some (source, batch))

reserve-shapes is fn (
  pool : Pool, (source : (Int, Int, Int), shapes : List (Int, Int))
) -> (Pool, Optional ((Int, Int, Int), List (Int, Int, Int, Int)))
  reserve-all (pool, (source, shapes))
    Shortage then (pool, absent)
    Pending data then claimed (data, source)

pub reserve is fn (
  pool : Pool, request : Optional ((Int, Int, Int), List (Int, Int))
) -> (Pool, Optional ((Int, Int, Int), List (Int, Int, Int, Int)))
  request
    None then (pool, absent)
    Some data then reserve-shapes (pool, data)

batch-claims is fn ((owner : (Int, Int, Int), claims : List (Int, Int, Int, Int))) -> List (Int, Int, Int, Int)
  claims

pub claims-of is fn (
  (pool : Pool, assignment : Optional ((Int, Int, Int), List (Int, Int, Int, Int)))
) -> List (Int, Int, Int, Int)
  assignment
    None then empty
    Some data then batch-claims data

# A label is unique within this provider's device, lifetime and domain.
# An old confirmation cannot retire a reused slot with a fresh label.
return-slot is fn (
  (owner : (Int, Int, Int), next : Int, stop : Int, slots : List (Int, Int, Int), held : List (Int, Int, Int, Int)),
  (source : (Int, Int, Int), confirmed : Int)
) -> Pool
  retained is held select { (label, slot, length, alignment) } not ((owner = source) and (confirmed = label))
  Inventory (owner, next, stop, slots, retained)

return-confirmed is fn (pool : Pool, receipt : ((Int, Int, Int), Int)) -> Pool
  pool
    InvalidPool then InvalidPool
    Inventory state then return-slot (state, receipt)

pub released is fn (pool : Pool, receipt : Optional ((Int, Int, Int), Int)) -> Pool
  receipt
    None then pool
    Some confirmation then return-confirmed (pool, confirmation)

# TK-DEC-866. Preserve provider order across release and reuse.
# The result describes storage only. No label leaves the pool here.
add-backing is fn (
  (rows : List (Int, Int, Int, Int), capacity : Int, alignment : Int),
  (label : Int, slot : Int, length : Int, required : Int)
) -> List (Int, Int, Int, Int)
  fits? ((length, required), (capacity, alignment))
    false then rows
    true then rows append (slot, length, capacity, alignment)

include-slot is fn (
  (rows : List (Int, Int, Int, Int), held : List (Int, Int, Int, Int)),
  (slot : Int, capacity : Int, alignment : Int)
) -> List (Int, Int, Int, Int)
  matches is held select { (label, name, length, required) } name = slot
  first matches
    None then rows
    Some claim then add-backing ((rows, capacity, alignment), claim)

no-plan : Optional List (Int, Int, Int, Int) is None

complete-plan is fn (
  (owner : (Int, Int, Int), next : Int, stop : Int, slots : List (Int, Int, Int), held : List (Int, Int, Int, Int))
) -> Optional List (Int, Int, Int, Int)
  rows is slots fold empty { result, slot } include-slot ((result, held), slot)
  count is entry-count slots
  (count > 0) and ((count = (entry-count held)) and (count = (entry-count rows)))
    false then no-plan
    true then Some rows

pub backing-plan is fn (pool : Pool) -> Optional List (Int, Int, Int, Int)
  pool
    InvalidPool then no-plan
    Inventory state then complete-plan state

# TK-DEC-869. Check an assignment against the current owner. Other
# batches can occupy the remaining slots. Comparing a slot alone
# would accept a claim from a previous use of the same backing.
held-by? is fn (
  (owner : (Int, Int, Int), next : Int, stop : Int, slots : List (Int, Int, Int), held : List (Int, Int, Int, Int)),
  (source : (Int, Int, Int), claims : List (Int, Int, Int, Int))
) -> Boolean
  current is claims fold true { ok, claim } ok and (held contains-entry claim)
  (owner = source) and ((not (empty? claims)) and current)

pub holds? is fn (pool : Pool, assignment : ((Int, Int, Int), List (Int, Int, Int, Int))) -> Boolean
  pool
    Inventory state then held-by? (state, assignment)
    InvalidPool then false

placement is fn (
  (owner : (Int, Int, Int), next : Int, stop : Int, slots : List (Int, Int, Int), held : List (Int, Int, Int, Int)),
  (source : (Int, Int, Int), claim : (Int, Int, Int, Int))
) -> Optional (Int, Int, Int, Int)
  one is empty append claim
  absent : Optional (Int, Int, Int, Int) is None
  held-by? ((owner, next, stop, slots, held), (source, one))
    false then absent
    true then first (slots fold empty { rows, slot } include-slot ((rows, one), slot))

pub backing-for is fn (pool : Pool, request : ((Int, Int, Int), (Int, Int, Int, Int))) -> Optional (Int, Int, Int, Int)
  absent : Optional (Int, Int, Int, Int) is None
  pool
    Inventory state then placement (state, request)
    InvalidPool then absent

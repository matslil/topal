use language (version is v0.1)
use library transport (version is v0.1)

# TK-X64-Q35-ROOT-001. Board facts identify a bound block session.
# Only the partition owner knows its extent within the disk.
root-serial is fn () -> List Int
  empty : List Int is Empty
  (unicode-scalar-characters "topal-root") fold empty { bytes, c } bytes append (unicode-scalar-value c)

matches-disk? is fn (
  (device : Int, generation : Int, sectors : Int, unit : Int, limit : Int),
  (reported : Int, observed : Int)
) -> Boolean
  current is (device = reported) and (generation = observed)
  current and (sectors = 25165824)

root-device? is fn (
  (device : Int, generation : Int, bus : Int, slot : Int, function : Int, serial : List Int),
  session : (Int, Int, Int, Int, Int)
) -> Boolean
  address is (bus = 0) and ((slot = 3) and (function = 0))
  (address and (serial = (root-serial ()))) and (matches-disk? (session, (device, generation)))

pub root-partition is fn (
  owner : (Int, Int, Int, Int, Int, List Int),
  (session : (Int, Int, Int, Int, Int), number : Int, location : (Int, Int, Int, Int))
) -> Optional (Int, Int, Int, Int, Int, Int)
  absent : Optional (Int, Int, Int, Int, Int, Int) is None
  (number = 1) and (root-device? (owner, session))
    false then absent
    true then transport virtio-block virtio-partition (session, location)

# TK-DEC-517. Identify the whole disk before asking for the first
# partition record. Preserve the negotiated geometry across discovery.
pub root-disk is fn (
  owner : (Int, Int, Int, Int, Int, List Int),
  (device : Int, generation : Int, sectors : Int, unit : Int, maximum : Int)
) -> Optional (Int, Int, Int, Int, Int, Int)
  absent : Optional (Int, Int, Int, Int, Int, Int) is None
  session is (device, generation, sectors, unit, maximum)
  root-device? (owner, session)
    false then absent
    true then transport virtio-block virtio-partition (session, (device, generation, 0, sectors))

same-region? is fn (disk : Optional (Int, Int, Int, Int, Int, Int), expected : (Int, Int, Int, Int, Int, Int)) -> Boolean
  disk
    None then false
    Some region then region = expected

confirmed-root is fn (
  (owner : (Int, Int, Int, Int, Int, List Int), session : (Int, Int, Int, Int, Int)),
  (region : (Int, Int, Int, Int, Int, Int), slot : Int, location : (Int, Int, Int, Int))
) -> Optional (Int, Int, Int, Int, Int, Int)
  absent : Optional (Int, Int, Int, Int, Int, Int) is None
  same-region? (root-disk (owner, session), region)
    false then absent
    true then root-partition (owner, (session, slot, location))

pub root-from-table is fn (
  bound : ((Int, Int, Int, Int, Int, List Int), (Int, Int, Int, Int, Int)),
  partition : Optional ((Int, Int, Int, Int, Int, Int), Int, (Int, Int, Int, Int))
) -> Optional (Int, Int, Int, Int, Int, Int)
  absent : Optional (Int, Int, Int, Int, Int, Int) is None
  partition
    None then absent
    Some fields then confirmed-root (bound, fields)

# TK-DEC-521. Match the private identity ticket against the original
# PCI observation. Keep the same session through partition discovery.
pub RootBinding is Union
  NoRootBinding
  IdentifiedRoot : ((Int, Int, Int, Int, Int, List Int), (Int, Int, Int, Int, Int))

checked-owner is fn (
  (device : Int, generation : Int, ticket : Int, bus : Int, slot : Int, function : Int),
  (source : Int, observed : Int, serial : Int, name : List Int)
) -> Optional (Int, Int, Int, Int, Int, List Int)
  absent : Optional (Int, Int, Int, Int, Int, List Int) is None
  current is (device = source) and (generation = observed)
  current and ((ticket > 0) and (serial = ticket))
    false then absent
    true then Some (device, generation, bus, slot, function, name)

select-disk is fn (
  owner : (Int, Int, Int, Int, Int, List Int), session : (Int, Int, Int, Int, Int)
) -> RootBinding
  root-disk (owner, session)
    None then NoRootBinding
    Some region then IdentifiedRoot (owner, session)

bind-owner is fn (
  checked : Optional (Int, Int, Int, Int, Int, List Int), session : (Int, Int, Int, Int, Int)
) -> RootBinding
  checked
    None then NoRootBinding
    Some owner then select-disk (owner, session)

pub root-binding is fn (
  (candidate : (Int, Int, Int, Int, Int, Int), session : (Int, Int, Int, Int, Int)),
  observation : Optional (Int, Int, Int, List Int)
) -> RootBinding
  observation
    None then NoRootBinding
    Some reply then bind-owner (checked-owner (candidate, reply), session)

pub bound-disk is fn (binding : RootBinding) -> Optional (Int, Int, Int, Int, Int, Int)
  absent : Optional (Int, Int, Int, Int, Int, Int) is None
  binding
    NoRootBinding then absent
    IdentifiedRoot bound then root-disk bound

pub bound-root is fn (
  binding : RootBinding, partition : Optional ((Int, Int, Int, Int, Int, Int), Int, (Int, Int, Int, Int))
) -> Optional (Int, Int, Int, Int, Int, Int)
  absent : Optional (Int, Int, Int, Int, Int, Int) is None
  binding
    NoRootBinding then absent
    IdentifiedRoot bound then root-from-table (bound, partition)

# TK-DEC-525. Retain the limits that admitted the identity request.
pub session-binding is fn (
  (candidate : (Int, Int, Int, Int, Int, Int), session : Optional (Int, Int, Int, Int, Int)),
  observation : Optional (Int, Int, Int, List Int)
) -> RootBinding
  session
    None then NoRootBinding
    Some current then root-binding ((candidate, current), observation)

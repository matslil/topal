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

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

pub root-partition is fn (
  (device : Int, generation : Int, bus : Int, slot : Int, function : Int, serial : List Int),
  (session : (Int, Int, Int, Int, Int), number : Int, location : (Int, Int, Int, Int))
) -> Optional (Int, Int, Int, Int, Int, Int)
  absent : Optional (Int, Int, Int, Int, Int, Int) is None
  address is (bus = 0) and ((slot = 3) and (function = 0))
  selected is address and ((serial = (root-serial ())) and (number = 1))
  selected and (matches-disk? (session, (device, generation)))
    false then absent
    true then transport virtio-block virtio-partition (session, location)

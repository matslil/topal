use language (version is v0.1)
use library drivers (version is v0.1)

# TK-VIRTIO-BLOCK-001. Capacity and partition boundaries use
# protocol sectors. The logical block size and queue limit use bytes.
session? is fn ((device : Int, generation : Int, sectors : Int, unit : Int, limit : Int)) -> Boolean
  identity is (device > 0) and (generation > 0)
  capacity is (sectors > 0) and (sectors < 18446744073709551616)
  alignment is (unit > 0) and ((unit % 512) = 0)
  transfer is (limit >= unit) and (limit < 4294967296)
  (identity and capacity) and (alignment and transfer)

aligned? is fn ((base : Int, length : Int, unit : Int)) -> Boolean
  unit = 0
    true then false
    false then ((base % unit) = 0) and ((length % unit) = 0)

pub virtio-partition is fn (
  (device : Int, generation : Int, sectors : Int, unit : Int, limit : Int),
  (source : Int, observed : Int, start : Int, count : Int)
) -> Optional (Int, Int, Int, Int, Int, Int)
  absent : Optional (Int, Int, Int, Int, Int, Int) is None
  current is (device = source) and (generation = observed)
  valid is session? (device, generation, sectors, unit, limit)
  extent is (count > 0) and (drivers block-read block-range? (start, count, sectors))
  base is start * 512
  bytes is count * 512
  (current and valid) and (extent and (aligned? (base, bytes, unit)))
    false then absent
    true then Some (device, generation, base, bytes, unit, limit)

quotient is fn ((whole : Int, remainder : Int)) -> Int
  whole

# The identity and ticket remain private to the queue owner.
# Only the last two fields change units at this boundary.
sector-range is fn (
  (device : Int, generation : Int, ticket : Int, start : Int, length : Int)
) -> Optional (Int, Int, Int, Int, Int)
  absent : Optional (Int, Int, Int, Int, Int) is None
  sector is quotient (start /% 512)
  count is quotient (length /% 512)
  identity is (device > 0) and ((generation > 0) and (ticket > 0))
  size is (length > 0) and (length < 4294967296)
  extent is drivers block-read block-range? (sector, count, 18446744073709551615)
  (identity and size) and (extent and (aligned? (start, length, 512)))
    true then Some (device, generation, ticket, sector, count)
    false then absent

pub virtio-read is fn (request : Optional (Int, Int, Int, Int, Int)) -> Optional (Int, Int, Int, Int, Int)
  absent : Optional (Int, Int, Int, Int, Int) is None
  request
    None then absent
    Some key then sector-range key

# A receipt is a queue owner's observation, never device authority.
unmatched is fn () -> Record (checked : Optional (Int, Int, Int, Int, Int), status : Optional Int, data : List Int)
  missing : Optional (Int, Int, Int, Int, Int) is None
  unknown : Optional Int is None
  empty : List Int is Empty
  (checked is missing, status is unknown, data is empty)

returned-bytes is fn (status : Optional Int, data : List Int) -> List Int
  empty : List Int is Empty
  status
    None then empty
    Some code then success-bytes (code, data)

success-bytes is fn (code : Int, data : List Int) -> List Int
  empty : List Int is Empty
  code = 0
    true then data
    false then empty

confirm is fn (
  (requested : Optional (Int, Int, Int, Int, Int), expected : (Int, Int, Int, Int, Int)),
  (actual : (Int, Int, Int, Int, Int), status : Optional Int, data : List Int)
) -> Record (checked : Optional (Int, Int, Int, Int, Int), status : Optional Int, data : List Int)
  expected = actual
    false then unmatched ()
    true then (checked is requested, status is status, data is returned-bytes (status, data))

received is fn (
  (requested : Optional (Int, Int, Int, Int, Int), expected : (Int, Int, Int, Int, Int)),
  (completed : Optional (Int, Int, Int, Int, Int), status : Optional Int, data : List Int)
) -> Record (checked : Optional (Int, Int, Int, Int, Int), status : Optional Int, data : List Int)
  completed
    None then unmatched ()
    Some actual then confirm ((requested, expected), (actual, status, data))

pub virtio-return is fn (
  (requested : Optional (Int, Int, Int, Int, Int), completed : Optional (Int, Int, Int, Int, Int)),
  (status : Optional Int, data : List Int)
) -> Record (checked : Optional (Int, Int, Int, Int, Int), status : Optional Int, data : List Int)
  virtio-read requested
    None then unmatched ()
    Some expected then received ((requested, expected), (completed, status, data))

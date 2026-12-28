use language (version is v0.1)

# TK-BLOCK-READ-001. A ticket identifies one read on a bound generation.
pub ReadResult is Union
  NoReadResult
  ReadPending
  ReadBytes : List Int
  ReadCancelled
  ReadIoError
  UnsupportedRead
  InvalidReadReply

pub ReadWindow is Union
  RefusedWindow
  WaitingWindow : (((Int, Int, Int), (Int, Int, Int, Int, Int, Int)), Int, Int, Int, Int, List Int)
  FinalWindow : (((Int, Int, Int), (Int, Int, Int, Int, Int, Int)), ReadResult)

# Compare the exact sum, including the carry from two full words.
pub block-range? is fn ((offset : Int, count : Int, capacity : Int)) -> Boolean
  offset >= 0
    false then false
    true then nonnegative-range? (offset, count, capacity)

nonnegative-range? is fn ((offset : Int, count : Int, capacity : Int)) -> Boolean
  count >= 0
    false then false
    true then (offset + count) <= capacity

begin is fn (
  key : ((Int, Int, Int), (Int, Int, Int, Int, Int, Int)),
  (position : Int, count : Int, unit : Int, maximum : Int)
) -> ReadWindow
  empty : List Int is Empty
  count = 0
    true then FinalWindow (key, ReadBytes empty)
    false then WaitingWindow (key, position, position + count, unit, maximum, empty)

# Keep the nonzero divisor proof beside the remainder expression.
unit-start is fn (value : Int, unit : Int) -> Int
  unit = 0
    true then -1
    false then value - (value % unit)

bound-window is fn (
  (device : Int, generation : Int, base : Int, size : Int, unit : Int, limit : Int),
  (ticket : Int, offset : Int, count : Int, space : Int)
) -> ReadWindow
  aligned is ((unit-start (base, unit)) = base) and ((unit-start (size, unit)) = size)
  maximum is unit-start (limit, unit)
  key is ((device, generation, ticket), (base, size, unit, limit, offset, count))
  valid is (block-range? (offset, count, size)) and (count <= space)
  aligned and (valid and (maximum >= unit))
    false then RefusedWindow
    true then begin (key, (base + offset, count, unit, maximum))

start-window is fn (
  (device : Int, generation : Int, base : Int, size : Int, unit : Int, limit : Int),
  (ticket : Int, offset : Int, count : Int, space : Int)
) -> ReadWindow
  identity is (device > 0) and ((generation > 0) and (ticket > 0))
  bounds is (base >= 0) and ((size > 0) and ((unit > 0) and (limit > 0)))
  identity and bounds
    false then RefusedWindow
    true then bound-window ((device, generation, base, size, unit, limit), (ticket, offset, count, space))

pub block-read is fn (
  region : Optional (Int, Int, Int, Int, Int, Int), input : (Int, Int, Int, Int)
) -> ReadWindow
  region
    None then RefusedWindow
    Some facts then start-window (facts, input)

# TK-DEC-461. Keep the region and its request together when
# a filesystem selects a range. Reuse all block reader checks.
pub selected-read is fn (
  selected : Optional ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int))
) -> ReadWindow
  selected
    None then RefusedWindow
    Some request then start-window request

minimum is fn (left : Int, right : Int) -> Int
  left < right
    true then left
    false then right

transfer is fn (
  (device : Int, generation : Int, ticket : Int),
  (position : Int, stop : Int, unit : Int, maximum : Int)
) -> (Int, Int, Int, Int, Int)
  start is unit-start (position, unit)
  end is (unit-start (stop - 1, unit)) + unit
  (device, generation, ticket, start, minimum (end - start, maximum))

read-owner is fn ((owner : (Int, Int, Int), facts : (Int, Int, Int, Int, Int, Int))) -> (Int, Int, Int)
  owner

request is fn (
  (key : ((Int, Int, Int), (Int, Int, Int, Int, Int, Int)), position : Int, stop : Int, unit : Int, maximum : Int, prefix : List Int)
) -> (Int, Int, Int, Int, Int)
  transfer (read-owner key, (position, stop, unit, maximum))

# TK-BLOCK-READ-001. Admission needs to know whether a transfer is
# pending. Only the issuer needs the aligned command for that window.
pub block-pending? is fn (window : ReadWindow) -> Boolean
  window
    WaitingWindow data then true
    otherwise false

pub block-request is fn (window : ReadWindow) -> Optional (Int, Int, Int, Int, Int)
  absent : Optional (Int, Int, Int, Int, Int) is None
  window
    WaitingWindow data then Some (request data)
    otherwise absent

# TK-DEC-530. Reproduce one window of an admitted range. Measure
# transfer boundaries from the first aligned byte, not the slice.
piece-window is fn (
  (owner : (Int, Int, Int), facts : (Int, Int, Int, Int, Int, Int)),
  (position : Int, count : Int, maximum : Int)
) -> ReadWindow
  piece-origin (facts, (owner, position, count, maximum))

piece-origin is fn (
  (base : Int, size : Int, unit : Int, limit : Int, offset : Int, total : Int),
  (owner : (Int, Int, Int), position : Int, count : Int, maximum : Int)
) -> ReadWindow
  key is (owner, (base, size, unit, limit, position - base, count))
  begin (key, (position, count, unit, maximum))

next-piece is fn (
  (key : ((Int, Int, Int), (Int, Int, Int, Int, Int, Int)), position : Int, stop : Int, unit : Int, maximum : Int, prefix : List Int),
  consumed : Int
) -> ReadWindow
  cursor is position + consumed
  distance is cursor - (unit-start (position, unit))
  boundary is (consumed = 0) or ((unit-start (distance, maximum)) = distance)
  end is minimum (stop, (unit-start (cursor, unit)) + maximum)
  boundary and ((consumed >= 0) and (cursor < stop))
    false then RefusedWindow
    true then piece-window (key, (cursor, end - cursor, maximum))

pub block-piece is fn (
  selected : Optional ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int)), consumed : Int
) -> ReadWindow
  initial is selected-read selected
  initial
    WaitingWindow data then next-piece (data, consumed)
    otherwise empty-piece (initial, consumed)

empty-piece is fn (initial : ReadWindow, consumed : Int) -> ReadWindow
  consumed = 0
    true then initial
    false then RefusedWindow

owned-result is fn ((key : ((Int, Int, Int), (Int, Int, Int, Int, Int, Int)), result : ReadResult), current : (Int, Int, Int)) -> ReadResult
  (read-owner key) = current
    true then result
    false then NoReadResult

pending-result is fn (
  (key : ((Int, Int, Int), (Int, Int, Int, Int, Int, Int)), position : Int, stop : Int, unit : Int, maximum : Int, prefix : List Int),
  current : (Int, Int, Int)
) -> ReadResult
  owned-result ((key, ReadPending), current)

pub block-result is fn (window : ReadWindow, current : (Int, Int, Int)) -> ReadResult
  window
    RefusedWindow then NoReadResult
    WaitingWindow data then pending-result (data, current)
    FinalWindow data then owned-result (data, current)

# TK-DEC-451. The queue retains the ticket and its buffer until
# completion. A reply for another transfer leaves this one pending.
advance is fn (
  (key : ((Int, Int, Int), (Int, Int, Int, Int, Int, Int)), next : Int, stop : Int, unit : Int, maximum : Int),
  gathered : List Int
) -> ReadWindow
  next = stop
    true then FinalWindow (key, ReadBytes gathered)
    false then WaitingWindow (key, next, stop, unit, maximum, gathered)

# Reuse the validated list when the entire reply belongs to this read.
portion is fn (bytes : List Int, (skip : Int, end : Int, length : Int)) -> List Int
  (skip = 0) and (end = length)
    true then bytes
    false then bytes select-index (skip .. end)

consume is fn (
  (key : ((Int, Int, Int), (Int, Int, Int, Int, Int, Int)), position : Int, stop : Int, unit : Int, maximum : Int, prefix : List Int),
  (start : Int, length : Int, bytes : List Int)
) -> ReadWindow
  next is minimum (stop, start + length)
  skip is position - start
  selected is portion (bytes, (skip, next - start, length))
  advance ((key, next, stop, unit, maximum), prefix concat selected)

check-bytes is fn (
  pending : (((Int, Int, Int), (Int, Int, Int, Int, Int, Int)), Int, Int, Int, Int, List Int),
  (key : ((Int, Int, Int), (Int, Int, Int, Int, Int, Int)), start : Int, length : Int, bytes : List Int)
) -> ReadWindow
  exact is (entry-count bytes) = length
  valid is bytes fold exact { ok, b } ok and ((b >= 0) and (b < 256))
  valid
    false then FinalWindow (key, InvalidReadReply)
    true then consume (pending, (start, length, bytes))

failure is fn (status : Int) -> ReadResult
  status = 1
    true then ReadIoError
    false then unsupported status

unsupported is fn (status : Int) -> ReadResult
  status = 2
    true then UnsupportedRead
    false then InvalidReadReply

complete is fn (
  pending : (((Int, Int, Int), (Int, Int, Int, Int, Int, Int)), Int, Int, Int, Int, List Int),
  (key : ((Int, Int, Int), (Int, Int, Int, Int, Int, Int)), start : Int, length : Int, status : Int, bytes : List Int)
) -> ReadWindow
  status = 0
    true then check-bytes (pending, (key, start, length, bytes))
    false then FinalWindow (key, failure status)

read-origin is fn (
  (key : ((Int, Int, Int), (Int, Int, Int, Int, Int, Int)), position : Int, stop : Int, unit : Int, maximum : Int, prefix : List Int)
) -> ((Int, Int, Int), (Int, Int, Int, Int, Int, Int))
  key

returned is fn (
  (device : Int, generation : Int, ticket : Int, start : Int, length : Int),
  (pending : (((Int, Int, Int), (Int, Int, Int, Int, Int, Int)), Int, Int, Int, Int, List Int), status : Optional Int, bytes : List Int)
) -> ReadWindow
  key is read-origin pending
  status
    None then FinalWindow (key, InvalidReadReply)
    Some code then complete (pending, (key, start, length, code, bytes))

match-request is fn (
  pending : (((Int, Int, Int), (Int, Int, Int, Int, Int, Int)), Int, Int, Int, Int, List Int),
  (actual : (Int, Int, Int, Int, Int), status : Optional Int, bytes : List Int)
) -> ReadWindow
  (request pending) = actual
    false then WaitingWindow pending
    true then returned (actual, (pending, status, bytes))

receive is fn (
  pending : (((Int, Int, Int), (Int, Int, Int, Int, Int, Int)), Int, Int, Int, Int, List Int),
  reply : Record (checked : Optional (Int, Int, Int, Int, Int), status : Optional Int, data : List Int)
) -> ReadWindow
  reply checked
    None then WaitingWindow pending
    Some key then match-request (pending, (key, reply status, reply data))

pub block-complete is fn (
  window : ReadWindow,
  reply : Record (checked : Optional (Int, Int, Int, Int, Int), status : Optional Int, data : List Int)
) -> ReadWindow
  window
    WaitingWindow pending then receive (pending, reply)
    otherwise window

# TK-DEC-529. The ticket alone also matches previous pieces. Drop
# the private prefix only when cancelling this exact pending piece.
abort-pending is fn (
  pending : (((Int, Int, Int), (Int, Int, Int, Int, Int, Int)), Int, Int, Int, Int, List Int),
  (actual : (Int, Int, Int, Int, Int), broken : Boolean)
) -> ReadWindow
  (request pending) = actual
    false then WaitingWindow pending
    true then FinalWindow (read-origin pending, abort-result broken)

abort-result is fn (broken : Boolean) -> ReadResult
  broken
    true then InvalidReadReply
    false then ReadCancelled

abort-current is fn (
  window : ReadWindow, details : ((Int, Int, Int, Int, Int), Boolean)
) -> ReadWindow
  window
    WaitingWindow pending then abort-pending (pending, details)
    otherwise window

pub block-abort is fn (
  window : ReadWindow, notice : Optional ((Int, Int, Int, Int, Int), Boolean)
) -> ReadWindow
  notice
    None then window
    Some details then abort-current (window, details)

# TK-DEC-454. Preserve the region and the original relative range,
# independently of alignment, splitting and final cursor position.
delivery is fn (
  (device : Int, generation : Int, ticket : Int),
  (base : Int, size : Int, unit : Int, limit : Int, offset : Int, count : Int, bytes : List Int)
) -> Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, List Int)
  Some ((device, generation, base, size, unit, limit), ticket, offset, count, bytes)

attach is fn (
  (base : Int, size : Int, unit : Int, limit : Int, offset : Int, count : Int),
  (owner : (Int, Int, Int), bytes : List Int)
) -> Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, List Int)
  delivery (owner, (base, size, unit, limit, offset, count, bytes))

offered is fn (
  (owner : (Int, Int, Int), facts : (Int, Int, Int, Int, Int, Int)), result : ReadResult
) -> Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, List Int)
  absent : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, List Int) is None
  result
    ReadBytes bytes then attach (facts, (owner, bytes))
    otherwise absent

owned-delivery is fn (
  (key : ((Int, Int, Int), (Int, Int, Int, Int, Int, Int)), result : ReadResult), current : (Int, Int, Int)
) -> Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, List Int)
  offered (key, owned-result ((key, result), current))

pub block-delivery is fn (
  window : ReadWindow, current : (Int, Int, Int)
) -> Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, List Int)
  absent : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, List Int) is None
  window
    FinalWindow data then owned-delivery (data, current)
    otherwise absent

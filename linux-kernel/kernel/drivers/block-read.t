use language (version is v0.1)

# TK-BLOCK-READ-001. A ticket identifies one read on a bound generation.
pub ReadResult is Union
  NoReadResult
  ReadPending
  ReadBytes : List Int
  ReadIoError
  UnsupportedRead
  InvalidReadReply

pub ReadWindow is Union
  RefusedWindow
  WaitingWindow : ((Int, Int, Int), Int, Int, Int, Int, List Int)
  FinalWindow : ((Int, Int, Int), ReadResult)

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
  (device : Int, generation : Int, ticket : Int),
  (position : Int, count : Int, unit : Int, maximum : Int)
) -> ReadWindow
  empty : List Int is Empty
  key is (device, generation, ticket)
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
  valid is (block-range? (offset, count, size)) and (count <= space)
  aligned and (valid and (maximum >= unit))
    false then RefusedWindow
    true then begin ((device, generation, ticket), (base + offset, count, unit, maximum))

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

request is fn (
  (key : (Int, Int, Int), position : Int, stop : Int, unit : Int, maximum : Int, prefix : List Int)
) -> (Int, Int, Int, Int, Int)
  transfer (key, (position, stop, unit, maximum))

pub block-request is fn (window : ReadWindow) -> Optional (Int, Int, Int, Int, Int)
  absent : Optional (Int, Int, Int, Int, Int) is None
  window
    WaitingWindow data then Some (request data)
    otherwise absent

owned-result is fn ((key : (Int, Int, Int), result : ReadResult), current : (Int, Int, Int)) -> ReadResult
  key = current
    true then result
    false then NoReadResult

pending-result is fn (
  (key : (Int, Int, Int), position : Int, stop : Int, unit : Int, maximum : Int, prefix : List Int),
  current : (Int, Int, Int)
) -> ReadResult
  owned-result ((key, ReadPending), current)

pub block-result is fn (window : ReadWindow, current : (Int, Int, Int)) -> ReadResult
  window
    RefusedWindow then NoReadResult
    WaitingWindow data then pending-result (data, current)
    FinalWindow data then owned-result (data, current)

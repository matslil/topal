use language (version is v0.1)

# TK-BLOCK-TICKETS-001. The serialized owner controls one fresh
# interval for a device lifetime. Only the prefix can be assigned.
unchanged is fn (
  supply : (Int, Int, Int, Int)
) -> Record (remaining : (Int, Int, Int, Int), receipt : Optional (Int, Int, Int))
  absent : Optional (Int, Int, Int) is None
  (remaining is supply, receipt is absent)

split is fn (
  (device : Int, generation : Int, next : Int, stop : Int),
  (first : Int, end : Int, limit : Int)
) -> Record (remaining : (Int, Int, Int, Int), receipt : Optional (Int, Int, Int))
  same is (first = next) and (limit = stop)
  fits is (first <= end) and (end <= stop)
  same and fits
    false then unchanged (device, generation, next, stop)
    true then (remaining is (device, generation, end, stop), receipt is Some (first, end, stop))

assign is fn (
  supply : (Int, Int, Int, Int), proposal : Optional (Int, Int, Int)
) -> Record (remaining : (Int, Int, Int, Int), receipt : Optional (Int, Int, Int))
  proposal
    None then unchanged supply
    Some bounds then split (supply, bounds)

pub reserve is fn (
  (device : Int, generation : Int, next : Int, stop : Int),
  (source : (Int, Int), proposal : Optional (Int, Int, Int))
) -> Record (remaining : (Int, Int, Int, Int), receipt : Optional (Int, Int, Int))
  supply is (device, generation, next, stop)
  live is (device > 0) and ((generation > 0) and (source = (device, generation)))
  live and ((next > 0) and (next <= stop))
    false then unchanged supply
    true then assign (supply, proposal)

# TK-DEC-633. Keep the checked device lifetime on the receipt.
on-device is fn (
  (device : Int, generation : Int), (first : Int, end : Int, stop : Int)
) -> Optional (Int, Int, Int, Int, Int)
  Some (device, generation, first, end, stop)

reserve-request is fn (
  supply : (Int, Int, Int, Int), (device : Int, generation : Int, first : Int, end : Int, stop : Int)
) -> Record (remaining : (Int, Int, Int, Int), receipt : Optional (Int, Int, Int, Int, Int))
  absent : Optional (Int, Int, Int, Int, Int) is None
  source is (device, generation)
  result is reserve (supply, (source, Some (first, end, stop)))
  result receipt
    None then (remaining is result remaining, receipt is absent)
    Some bounds then (remaining is result remaining, receipt is on-device (source, bounds))

pub reserve-on-device is fn (
  supply : (Int, Int, Int, Int), request : Optional (Int, Int, Int, Int, Int)
) -> Record (remaining : (Int, Int, Int, Int), receipt : Optional (Int, Int, Int, Int, Int))
  request
    None then (remaining is supply, receipt is request)
    Some proposal then reserve-request (supply, proposal)

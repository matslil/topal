use language (version is v0.1)

# TK-X64-DIRENT-001. One row holds inode, next cookie, type and name.
# The owner provides the visible rows in order. No row is a handle.
record-size is fn (name : List Int) -> Int
  end is 20 + (entry-count name)
  end + ((8 - (end % 8)) % 8)

checked-width is fn ((inode : Int, cookie : Int, kind : Int, name : List Int)) -> Int
  inode-ok is (inode >= 0) and (inode < 18446744073709551616)
  cookie-ok is (cookie >= -9223372036854775808) and (cookie < 9223372036854775808)
  kind-ok is (kind >= 0) and (kind < 16)
  length is entry-count name
  size-ok is (length > 0) and (length <= 255)
  name-ok is name fold true { ok, b } ok and (((b > 0) and (b <= 255)) and (not (b = 47)))
  ((inode-ok and cookie-ok) and kind-ok) and (size-ok and name-ok)
    true then record-size name
    false then 0

pub dirent64-widths is fn (rows : List (Int, Int, Int, List Int)) -> Optional List Int
  absent : Optional List Int is None
  empty : List Int is Empty
  widths is rows fold empty { result, row } result append (checked-width row)
  valid is widths fold true { ok, width } ok and (width > 0)
  valid
    true then Some widths
    false then absent

# Euclidean division emits a low byte even for a negative signed cookie.
add-octet is fn (bytes : List Int, (high : Int, low : Int)) -> (List Int, Int)
  (bytes append low, high)

octets is fn (bytes : List Int, rest : Int) -> List Int
  bytes

little-endian is fn (value : Int, size : Int) -> List Int
  empty : List Int is Empty
  positions is collect (0 iterate ({ i } i + 1) take-while ({ i } i < size))
  result is positions fold (empty, value) { (bytes, rest), i } add-octet (bytes, rest /% 256)
  octets result

pack-record is fn ((inode : Int, cookie : Int, kind : Int, name : List Int)) -> List Int
  size is record-size name
  numbers is (little-endian (inode, 8)) concat (little-endian (cookie, 8))
  header is (numbers concat (little-endian (size, 2))) append kind
  data is (header concat name) append 0
  used : Int is entry-count data
  padding is collect (used iterate ({ i } i + 1) take-while ({ i } i < size))
  padding fold data { bytes, i } bytes append 0

pack-selected is fn ((bytes : List Int, index : Int, start : Int, end : Int), row : (Int, Int, Int, List Int)) -> (List Int, Int)
  (start <= index) and (index < end)
    true then (bytes concat (pack-record row), index + 1)
    false then (bytes, index + 1)

pack-span is fn (rows : List (Int, Int, Int, List Int), (start : Int, end : Int)) -> List Int
  empty : List Int is Empty
  result is rows fold (empty, 0) { (bytes, index), row } pack-selected ((bytes, index, start, end), row)
  octets result

check-count is fn ((rows : List (Int, Int, Int, List Int), widths : List Int, start : Int, end : Int, count : Int)) -> Optional List Int
  absent : Optional List Int is None
  selected is widths select-index (start .. end)
  size is selected fold 0 { total, width } total + width
  size = count
    true then Some (pack-span (rows, (start, end)))
    false then absent

check-span is fn ((rows : List (Int, Int, Int, List Int), widths : List Int, start : Int, end : Int, count : Int)) -> Optional List Int
  absent : Optional List Int is None
  ((start >= 0) and (start < end)) and (end <= (entry-count widths))
    true then check-count (rows, widths, start, end, count)
    false then absent

pub encode-dirents64 is fn ((rows : List (Int, Int, Int, List Int), start : Int, end : Int, count : Int)) -> Optional List Int
  absent : Optional List Int is None
  dirent64-widths rows
    None then absent
    Some widths then check-span (rows, widths, start, end, count)

# TK-VFS-DIRECTORY-TRANSFER-001. No staged bytes for an absent span.
stage-span is fn (rows : List (Int, Int, Int, List Int), (start : Int, end : Int, count : Int)) -> Optional List Int
  encode-dirents64 (rows, start, end, count)

pub stage-dirents64 is fn (rows : List (Int, Int, Int, List Int), selection : Optional (Int, Int, Int)) -> Optional List Int
  absent : Optional List Int is None
  selection
    None then absent
    Some span then stage-span (rows, span)

# TK-VFS-DIRECTORY-LISTING-001. Measure once on open and compare every
# retained width again before supplying even the first record.
pub dirent64-listing is fn (rows : List (Int, Int, Int, List Int)) -> Optional (List (Int, Int, Int, List Int), List Int)
  absent : Optional (List (Int, Int, Int, List Int), List Int) is None
  dirent64-widths rows
    None then absent
    Some widths then Some (rows, widths)

# An unavailable listing must not become an openable empty directory.
pub measure-listing64 is fn (listing : Optional List (Int, Int, Int, List Int)) -> Optional (List (Int, Int, Int, List Int), List Int)
  absent : Optional (List (Int, Int, Int, List Int), List Int) is None
  listing
    None then absent
    Some rows then dirent64-listing rows

stage-measured is fn ((rows : List (Int, Int, Int, List Int), widths : List Int, start : Int, end : Int, count : Int)) -> Optional List Int
  absent : Optional List Int is None
  (dirent64-widths rows) = (Some widths)
    true then check-span (rows, widths, start, end, count)
    false then absent

pub stage-listing64 is fn (page : Optional (List (Int, Int, Int, List Int), List Int, Int, Int, Int)) -> Optional List Int
  absent : Optional List Int is None
  page
    None then absent
    Some data then stage-measured data

# TK-VFS-DIRECTORY-DELIVERY-001. A page is an offer, never a receipt.
pub DirentOffer is Union
  NoPage
  UnknownCapacity
  RefusedPage : Int
  OfferedPage : List Int

measured-page is fn (bytes : List Int, available : Int) -> DirentOffer
  amount : Int is entry-count bytes
  amount <= available
    true then OfferedPage bytes
    false then RefusedPage amount

checked-page is fn (bytes : List Int, available : Int) -> DirentOffer
  (available >= 0) and (available < 18446744073709551616)
    true then measured-page (bytes, available)
    false then UnknownCapacity

page-offer is fn (page : Optional (List (Int, Int, Int, List Int), List Int, Int, Int, Int), available : Int) -> DirentOffer
  stage-listing64 page
    None then UnknownCapacity
    Some bytes then checked-page (bytes, available)

known-page is fn (page : Optional (List (Int, Int, Int, List Int), List Int, Int, Int, Int), capacity : Optional Int) -> DirentOffer
  capacity
    None then UnknownCapacity
    Some available then page-offer (page, available)

pub prepare-dirents64 is fn (page : Optional (List (Int, Int, Int, List Int), List Int, Int, Int, Int), capacity : Optional Int) -> DirentOffer
  page
    None then NoPage
    Some data then known-page (page, capacity)

pub dirent64-transfer is fn (offer : DirentOffer) -> Optional List Int
  absent : Optional List Int is None
  offer
    OfferedPage bytes then Some bytes
    otherwise absent

pub DirentReceipt is Union
  NoDelivery
  RefusedDelivery : Int
  ConfirmedDelivery : Int
  UnconfirmedDelivery

without-receipt is fn (offer : DirentOffer) -> DirentReceipt
  offer
    NoPage then NoDelivery
    RefusedPage size then RefusedDelivery size
    otherwise UnconfirmedDelivery

compare-receipt is fn (expected : List Int, copied : List Int) -> DirentReceipt
  amount : Int is entry-count expected
  (amount > 0) and (expected = copied)
    true then ConfirmedDelivery amount
    false then UnconfirmedDelivery

with-receipt is fn (offer : DirentOffer, copied : List Int) -> DirentReceipt
  offer
    OfferedPage bytes then compare-receipt (bytes, copied)
    otherwise UnconfirmedDelivery

# Re-encode the owner's current page before confirming the count.
pub dirent64-delivery is fn ((page : Optional (List (Int, Int, Int, List Int), List Int, Int, Int, Int), capacity : Optional Int), receipt : Optional List Int) -> DirentReceipt
  offer is prepare-dirents64 (page, capacity)
  receipt
    None then without-receipt offer
    Some copied then with-receipt (offer, copied)

pub dirent64-confirmation is fn (receipt : DirentReceipt) -> Optional Int
  absent : Optional Int is None
  receipt
    ConfirmedDelivery amount then Some amount
    otherwise absent

terminal-result is fn (ended : Boolean) -> Optional Int
  ended
    true then Some 0
    false then Some -22

no-data-result is fn (outcome : Record (span : Optional Int, advanced : Boolean, ended : Boolean, short : Boolean)) -> Optional Int
  absent : Optional Int is None
  (outcome advanced) or ((outcome ended) = (outcome short))
    true then absent
    false then terminal-result (outcome ended)

empty-result is fn (outcome : Record (span : Optional Int, advanced : Boolean, ended : Boolean, short : Boolean)) -> Optional Int
  absent : Optional Int is None
  outcome span
    None then no-data-result outcome
    Some size then absent

page-result is fn ((amount : Int, expected : Boolean, result : Int), outcome : Record (span : Optional Int, advanced : Boolean, ended : Boolean, short : Boolean)) -> Optional Int
  absent : Optional Int is None
  matched is ((outcome span) = (Some amount)) and ((outcome advanced) = expected)
  valid is (amount > 0) and (not ((outcome ended) or (outcome short)))
  matched and valid
    true then Some result
    false then absent

pub dirent64-result is fn (receipt : DirentReceipt, outcome : Record (span : Optional Int, advanced : Boolean, ended : Boolean, short : Boolean)) -> Optional Int
  absent : Optional Int is None
  receipt
    NoDelivery then empty-result outcome
    RefusedDelivery size then page-result ((size, false, -14), outcome)
    ConfirmedDelivery size then page-result ((size, true, size), outcome)
    UnconfirmedDelivery then absent

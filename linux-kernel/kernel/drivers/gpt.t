use language (version is v0.1)
use library checksums (version is v0.1)

# TK-GPT-READ-001. Decode only after checking the exact byte count.
octets? is fn (bytes : List Int, count : Int) -> Boolean
  bytes fold ((entry-count bytes) = count) { ok, b } ok and ((b >= 0) and (b < 256))

value is fn ((total : Int, scale : Int)) -> Int
  total

little is fn (bytes : List Int, (start : Int, width : Int)) -> Int
  field is bytes select-index (start .. (start + width))
  value (field fold (0, 1) { (n, scale), b } (n + (scale * b), scale * 256))

word is fn (bytes : List Int, start : Int) -> Int
  little (bytes, (start, 4))

lba is fn (bytes : List Int, start : Int) -> Int
  little (bytes, (start, 8))

zero? is fn (bytes : List Int) -> Boolean
  bytes fold true { ok, b } ok and (b = 0)

# TK-DEC-515. Count exactly one protective record, in any slot.
# A resized disk can still have the original recorded size.
protective-record is fn ((bytes : List Int, start : Int), (valid : Boolean, found : Boolean)) -> (Boolean, Boolean)
  kind is little (bytes, (start + 4, 1))
  protective is (kind = 238) and ((word (bytes, start + 8)) = 1)
  kind = 0
    true then (valid, found)
    false then (valid and (protective and (not found)), true)

protective-table? is fn (bytes : List Int) -> Boolean
  starts is collect (446 iterate ({ i } i + 16) take-while ({ i } i < 510))
  records is starts fold (true, false) { prior, i } protective-record ((bytes, i), prior)
  (records = (true, true)) and ((little (bytes, (510, 2))) = 43605)

pub protective? is fn (bytes : List Int) -> Boolean
  octets? (bytes, 512)
    false then false
    true then protective-table? bytes

logical-size? is fn (unit : Int) -> Boolean
  ((unit = 512) or (unit = 1024)) or ((unit = 2048) or (unit = 4096))

aligned-disk? is fn (size : Int, unit : Int) -> Boolean
  unit = 0
    true then false
    false then ((size % unit) = 0) and (size >= ((unit * 4) + 32768))

signature? is fn (bytes : List Int) -> Boolean
  empty : List Int is Empty
  magic is (unicode-scalar-characters "EFI PART") fold empty { seen, c } seen append (unicode-scalar-value c)
  prefix is (bytes select-index (0 .. 8)) = magic
  version is ((word (bytes, 8)) = 65536) and ((word (bytes, 12)) = 92)
  reserved is (word (bytes, 20)) = 0
  identity is not (zero? (bytes select-index (56 .. 72)))
  (prefix and version) and (reserved and identity)

checksum? is fn (bytes : List Int) -> Boolean
  before is bytes select-index (0 .. 16)
  after is bytes select-index (20 .. 92)
  covered is (before append 0 append 0 append 0 append 0) concat after
  checksums crc32 crc32 (0, covered)
    None then false
    Some computed then computed = (word (bytes, 16))

reserved-size is fn (slots : Int) -> Int
  slots < 128
    true then 16384
    false then slots * 128

# Work in bytes when checking space for the arrays. The backup
# header itself occupies a complete logical block.
placed? is fn (
  (size : Int, unit : Int, other : Int, first : Int, last : Int),
  (start : Int, count : Int)
) -> Boolean
  available is (first <= last) and (((other + 1) * unit) <= size)
  needed is reserved-size count
  primary is (start >= 2) and (((start * unit) + needed) <= (first * unit))
  backup is (((last + 1) * unit) + needed) <= (other * unit)
  available and (primary and backup)

layout is fn (
  (size : Int, unit : Int, slot : Int, limit : Int),
  bytes : List Int
) -> Optional (Int, Int, Int, Int, Int)
  absent : Optional (Int, Int, Int, Int, Int) is None
  first is lba (bytes, 40)
  last is lba (bytes, 48)
  start is lba (bytes, 72)
  count is word (bytes, 80)
  fits is (slot > 0) and ((slot <= count) and (count <= limit))
  primary is ((lba (bytes, 24)) = 1) and ((word (bytes, 84)) = 128)
  located is placed? ((size, unit, lba (bytes, 32), first, last), (start, count))
  (fits and primary) and located
    false then absent
    true then Some (start * unit, count, first, last, word (bytes, 88))

checked-header is fn (
  dimensions : (Int, Int, Int, Int), bytes : List Int
) -> Optional (Int, Int, Int, Int, Int)
  absent : Optional (Int, Int, Int, Int, Int) is None
  # Range selection walks its entire input. Read fields only from
  # the fixed prefix once the remaining reserved bytes are clear.
  prefix is bytes select-index (0 .. 92)
  reserved is zero? (bytes select-index (92 .. (entry-count bytes)))
  reserved and ((signature? prefix) and (checksum? prefix))
    false then absent
    true then layout (dimensions, prefix)

# The array observation is a byte offset, slot count, inclusive usable
# block interval and CRC. It cannot supply any partition on its own.
pub primary-array is fn (
  (size : Int, unit : Int, slot : Int, limit : Int), bytes : List Int
) -> Optional (Int, Int, Int, Int, Int)
  absent : Optional (Int, Int, Int, Int, Int) is None
  disk is (logical-size? unit) and (aligned-disk? (size, unit))
  disk and (octets? (bytes, unit))
    false then absent
    true then checked-header ((size, unit, slot, limit), bytes)

# TK-DEC-516. Keep earlier tickets and occupied intervals private.
# Entries holds the array layout, slots consumed, CRC and used slots.
Step is Union
  Protective
  Primary
  Entries : ((Int, Int, Int, Int, Int), Int, Int, List (Int, List Int, Int, Int))

pub Scan is Union
  Unavailable
  Reading : ((Int, Int, Int, Int, Int, Int), Int, Int, List Int, Step)
  Selected : ((Int, Int, Int, Int, Int, Int), Int, Int, Int)

start is fn (
  (device : Int, generation : Int, base : Int, size : Int, unit : Int, maximum : Int),
  (slot : Int, limit : Int)
) -> Scan
  current is ((device > 0) and (generation > 0)) and (base = 0)
  disk is (logical-size? unit) and (aligned-disk? (size, unit))
  supported is (maximum >= unit) and ((slot > 0) and (slot <= limit))
  empty : List Int is Empty
  current and (disk and supported)
    false then Unavailable
    true then Reading ((device, generation, base, size, unit, maximum), slot, limit, empty, Protective)

pub gpt-start is fn (source : Optional (Int, Int, Int, Int, Int, Int), selection : (Int, Int)) -> Scan
  source
    None then Unavailable
    Some region then start (region, selection)

unit-size is fn ((device : Int, generation : Int, base : Int, size : Int, unit : Int, maximum : Int)) -> Int
  unit

disk-size is fn ((device : Int, generation : Int, base : Int, size : Int, unit : Int, maximum : Int)) -> Int
  size

remaining-bytes is fn (count : Int, seen : Int) -> Int
  (count - seen) * 128

# The last request ends at the declared array length, even when
# the byte reader has to read a complete final logical block.
array-range is fn (
  (base : Int, count : Int, first : Int, last : Int, expected : Int), (seen : Int, unit : Int)
) -> (Int, Int)
  position is base + (seen * 128)
  left is remaining-bytes (count, seen)
  left < unit
    true then (position, left)
    false then (position, unit)

entry-range is fn (
  (layout : (Int, Int, Int, Int, Int), seen : Int, prior : Int, used : List (Int, List Int, Int, Int)), unit : Int
) -> (Int, Int)
  array-range (layout, (seen, unit))

next-range is fn (step : Step, unit : Int) -> (Int, Int)
  step
    Protective then (0, 512)
    Primary then (unit, unit)
    Entries fields then entry-range (fields, unit)

offer is fn (
  (region : (Int, Int, Int, Int, Int, Int), ticket : Int, space : Int),
  (offset : Int, count : Int)
) -> Optional ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int))
  absent : Optional ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int)) is None
  (count > 0) and (space >= count)
    false then absent
    true then Some (region, (ticket, offset, count, space))

plan is fn (
  (region : (Int, Int, Int, Int, Int, Int), slot : Int, limit : Int, tickets : List Int, step : Step),
  (ticket : Int, space : Int)
) -> Optional ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int))
  absent : Optional ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int)) is None
  (ticket > 0) and (not (tickets contains-entry ticket))
    false then absent
    true then offer ((region, ticket, space), next-range (step, unit-size region))

pub gpt-read is fn (
  state : Scan, input : (Int, Int)
) -> Optional ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int))
  absent : Optional ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int)) is None
  state
    Reading fields then plan (fields, input)
    otherwise absent

# Test every occupied interval, including later slots that cannot
# change the requested number but could overlap its data.
distinct? is fn (
  (guid : List Int, first : Int, last : Int),
  (slot : Int, other : List Int, begin : Int, end : Int)
) -> Boolean
  (not (guid = other)) and ((last < begin) or (end < first))

occupied is fn (
  (rows : List (Int, List Int, Int, Int), slot : Int, lower : Int, upper : Int),
  (guid : List Int, first : Int, last : Int)
) -> (Boolean, List (Int, List Int, Int, Int))
  valid is (lower <= first) and ((first <= last) and (last <= upper))
  identified is valid and (not (zero? guid))
  fresh is rows fold identified { ok, row } ok and (distinct? ((guid, first, last), row))
  fresh
    false then (false, rows)
    true then (true, rows append (slot, guid, first, last))

# Walk the page once. A type GUID needs just a presence bit. Keep
# the next 32 bytes only for a used slot. The CRC covers the entire
# record, including the attributes and name skipped by this decoder.
SlotScan is Union
  InvalidSlot
  TypeBytes : (Int, Int, Boolean, List (Int, List Int, Int, Int))
  LocationBytes : (Int, List Int, List (Int, List Int, Int, Int))
  SkipBytes : (Int, Int, List (Int, List Int, Int, Int))

slot-type is fn (
  (slot : Int, left : Int, present : Boolean, rows : List (Int, List Int, Int, Int)), byte : Int
) -> SlotScan
  used is present or (not (byte = 0))
  left = 1
    false then TypeBytes (slot, left - 1, used, rows)
    true then after-type ((slot, rows), used)

after-type is fn ((slot : Int, rows : List (Int, List Int, Int, Int)), used : Boolean) -> SlotScan
  empty : List Int is Empty
  used
    true then LocationBytes (slot, empty, rows)
    false then SkipBytes (slot, 112, rows)

after-location is fn (slot : Int, (valid : Boolean, rows : List (Int, List Int, Int, Int))) -> SlotScan
  valid
    false then InvalidSlot
    true then SkipBytes (slot, 80, rows)

slot-location is fn (
  (slot : Int, bytes : List Int, rows : List (Int, List Int, Int, Int)), (byte : Int, lower : Int, upper : Int)
) -> SlotScan
  fields is bytes append byte
  (entry-count fields) = 32
    false then LocationBytes (slot, fields, rows)
    true then after-location (slot, occupied ((rows, slot, lower, upper), (fields select-index (0 .. 16), lba (fields, 16), lba (fields, 24))))

skip-field is fn ((slot : Int, left : Int, rows : List (Int, List Int, Int, Int))) -> SlotScan
  left = 1
    false then SkipBytes (slot, left - 1, rows)
    true then TypeBytes (slot + 1, 16, false, rows)

next-byte is fn (state : SlotScan, (byte : Int, lower : Int, upper : Int)) -> SlotScan
  state
    InvalidSlot then InvalidSlot
    TypeBytes fields then slot-type (fields, byte)
    LocationBytes fields then slot-location (fields, (byte, lower, upper))
    SkipBytes fields then skip-field fields

page-result is fn (
  (slot : Int, left : Int, present : Boolean, rows : List (Int, List Int, Int, Int)), expected : Int
) -> (Boolean, List (Int, List Int, Int, Int))
  ((slot = expected) and (left = 16), rows)

complete-page is fn (state : SlotScan, expected : Int) -> (Boolean, List (Int, List Int, Int, Int))
  empty : List (Int, List Int, Int, Int) is Empty
  state
    TypeBytes fields then page-result (fields, expected)
    otherwise (false, empty)

choose is fn (
  (wanted : Int, found : Scan, region : (Int, Int, Int, Int, Int, Int)),
  (slot : Int, guid : List Int, first : Int, last : Int)
) -> Scan
  slot = wanted
    true then Selected (region, slot, first, last)
    false then found

finish-array is fn (
  (region : (Int, Int, Int, Int, Int, Int), wanted : Int, expected : Int),
  (sum : Int, rows : List (Int, List Int, Int, Int))
) -> Scan
  sum = expected
    false then Unavailable
    true then rows fold Unavailable { found, row } choose ((wanted, found, region), row)

keep-array is fn (
  (region : (Int, Int, Int, Int, Int, Int), slot : Int, limit : Int, tickets : List Int,
   layout : (Int, Int, Int, Int, Int), count : Int, expected : Int, seen : Int, sum : Int),
  (valid : Boolean, rows : List (Int, List Int, Int, Int))
) -> Scan
  valid
    false then Unavailable
    true then advance-array ((region, slot, limit, tickets, count, expected), (layout, seen, sum, rows))

advance-array is fn (
  (region : (Int, Int, Int, Int, Int, Int), slot : Int, limit : Int, tickets : List Int, count : Int, expected : Int),
  (layout : (Int, Int, Int, Int, Int), seen : Int, sum : Int, rows : List (Int, List Int, Int, Int))
) -> Scan
  seen = count
    false then Reading (region, slot, limit, tickets, Entries (layout, seen, sum, rows))
    true then finish-array ((region, slot, expected), (sum, rows))

quotient is fn ((whole : Int, remainder : Int)) -> Int
  whole

scan-slots is fn (
  (bytes : List Int, lower : Int, upper : Int),
  (seen : Int, length : Int, used : List (Int, List Int, Int, Int))
) -> (Boolean, List (Int, List Int, Int, Int))
  initial is TypeBytes (seen + 1, 16, false, used)
  scanned is bytes fold initial { state, b } next-byte (state, (b, lower, upper))
  complete-page (scanned, seen + length + 1)

# The checksum has already covered the entire page. Complete zero
# records have no type GUID, so they advance only the slot count.
page-slots is fn (
  (bytes : List Int, lower : Int, upper : Int),
  (seen : Int, length : Int, used : List (Int, List Int, Int, Int))
) -> (Boolean, List (Int, List Int, Int, Int))
  ((entry-count bytes) = (length * 128)) and (zero? bytes)
    true then (true, used)
    false then scan-slots ((bytes, lower, upper), (seen, length, used))

scan-page is fn (
  (region : (Int, Int, Int, Int, Int, Int), slot : Int, limit : Int, tickets : List Int,
   bytes : List Int, seen : Int, sum : Int, used : List (Int, List Int, Int, Int)),
  (base : Int, count : Int, lower : Int, upper : Int, expected : Int)
) -> Scan
  length is quotient ((entry-count bytes) /% 128)
  checked is page-slots ((bytes, lower, upper), (seen, length, used))
  layout is (base, count, lower, upper, expected)
  keep-array ((region, slot, limit, tickets, layout, count, expected, seen + length, sum), checked)

entry-page is fn (
  (region : (Int, Int, Int, Int, Int, Int), slot : Int, limit : Int, tickets : List Int, bytes : List Int),
  (layout : (Int, Int, Int, Int, Int), seen : Int, prior : Int, used : List (Int, List Int, Int, Int))
) -> Scan
  checksums crc32 crc32 (prior, bytes)
    None then Unavailable
    Some sum then scan-page ((region, slot, limit, tickets, bytes, seen, sum, used), layout)

receive-mbr is fn (
  (region : (Int, Int, Int, Int, Int, Int), slot : Int, limit : Int, tickets : List Int), bytes : List Int
) -> Scan
  protective? bytes
    false then Unavailable
    true then Reading (region, slot, limit, tickets, Primary)

receive-header is fn (
  (region : (Int, Int, Int, Int, Int, Int), slot : Int, limit : Int, tickets : List Int), bytes : List Int
) -> Scan
  empty : List (Int, List Int, Int, Int) is Empty
  primary-array ((disk-size region, unit-size region, slot, limit), bytes)
    None then Unavailable
    Some layout then Reading (region, slot, limit, tickets, Entries (layout, 0, 0, empty))

receive is fn (
  (region : (Int, Int, Int, Int, Int, Int), slot : Int, limit : Int, tickets : List Int, step : Step),
  (ticket : Int, bytes : List Int)
) -> Scan
  next is tickets append ticket
  step
    Protective then receive-mbr ((region, slot, limit, next), bytes)
    Primary then receive-header ((region, slot, limit, next), bytes)
    Entries fields then entry-page ((region, slot, limit, next, bytes), fields)

accept is fn (state : Scan, answer : (Int, List Int)) -> Scan
  state
    Reading fields then receive (fields, answer)
    otherwise Unavailable

# Use the exact same plan for admission and completion. A status or
# a queue transfer alone cannot establish delivery of the requested bytes.
matches? is fn (
  (region : (Int, Int, Int, Int, Int, Int), request : (Int, Int, Int, Int)),
  (source : (Int, Int, Int, Int, Int, Int), observed : (Int, Int, Int, Int))
) -> Boolean
  (region = source) and (request = observed)

requested? is fn (
  expected : Optional ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int)),
  actual : ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int))
) -> Boolean
  expected
    None then false
    Some fields then matches? (fields, actual)

match-delivery is fn (
  (state : Scan, space : Int, expected : Optional ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int))),
  (region : (Int, Int, Int, Int, Int, Int), ticket : Int, offset : Int, count : Int, bytes : List Int)
) -> Scan
  actual is (region, (ticket, offset, count, space))
  (requested? (expected, actual)) and ((entry-count bytes) = count)
    false then Unavailable
    true then accept (state, (ticket, bytes))

pub gpt-return is fn (
  (state : Scan, ticket : Int, space : Int),
  reply : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, List Int)
) -> Scan
  reply
    None then Unavailable
    Some fields then match-delivery ((state, space, gpt-read (state, (ticket, space))), fields)

current-disk? is fn (disk : Optional (Int, Int, Int, Int, Int, Int), region : (Int, Int, Int, Int, Int, Int)) -> Boolean
  disk
    None then false
    Some source then source = region

selected-range is fn (
  (region : (Int, Int, Int, Int, Int, Int), slot : Int, first : Int, last : Int),
  (disk : Optional (Int, Int, Int, Int, Int, Int), wanted : Int)
) -> Optional (Int, Int)
  absent : Optional (Int, Int) is None
  (slot = wanted) and (current-disk? (disk, region))
    false then absent
    true then Some (first, last)

pub gpt-extent is fn (
  state : Scan, selection : (Optional (Int, Int, Int, Int, Int, Int), Int)
) -> Optional (Int, Int)
  absent : Optional (Int, Int) is None
  state
    Selected fields then selected-range (fields, selection)
    otherwise absent

# TK-DEC-517. Both endpoints are included. Keep the disk geometry
# and original slot for the consumer of the sector observation.
sector-location is fn (
  (device : Int, generation : Int, base : Int, size : Int, unit : Int, maximum : Int),
  (slot : Int, first : Int, last : Int)
) -> ((Int, Int, Int, Int, Int, Int), Int, (Int, Int, Int, Int))
  region is (device, generation, base, size, unit, maximum)
  sectors is quotient (unit /% 512)
  length is (last - first) + 1
  (region, slot, (device, generation, first * sectors, length * sectors))

publish is fn (
  (region : (Int, Int, Int, Int, Int, Int), slot : Int, first : Int, last : Int),
  (disk : Optional (Int, Int, Int, Int, Int, Int), wanted : Int)
) -> Optional ((Int, Int, Int, Int, Int, Int), Int, (Int, Int, Int, Int))
  absent : Optional ((Int, Int, Int, Int, Int, Int), Int, (Int, Int, Int, Int)) is None
  (slot = wanted) and (current-disk? (disk, region))
    false then absent
    true then Some (sector-location (region, (slot, first, last)))

pub gpt-partition is fn (
  state : Scan, selection : (Optional (Int, Int, Int, Int, Int, Int), Int)
) -> Optional ((Int, Int, Int, Int, Int, Int), Int, (Int, Int, Int, Int))
  absent : Optional ((Int, Int, Int, Int, Int, Int), Int, (Int, Int, Int, Int)) is None
  state
    Selected fields then publish (fields, selection)
    otherwise absent

# TK-GPT-DISCOVERY-001. The owner grants fresh tickets [first, stop)
# once. Only the active scan can offer a request from that interval.
pub Discovery is Union
  RejectedDiscovery
  Discovering : (Scan, Int, Int, Int, Int)
  ExhaustedDiscovery
  UndeliveredRead
  UnusableTable
  FoundPartition : (Scan, (Int, Int, Int, Int))
  CancelledDiscovery

pub DiscoveryPhase is Enum (RefusedScan, ReadingTable, NoTickets, ReadFailure, InvalidTable, PartitionReady, ScanCancelled)

pub discovery-phase is fn (attempt : Discovery) -> DiscoveryPhase
  attempt
    RejectedDiscovery then RefusedScan
    Discovering data then ReadingTable
    ExhaustedDiscovery then NoTickets
    UndeliveredRead then ReadFailure
    UnusableTable then InvalidTable
    FoundPartition result then PartitionReady
    CancelledDiscovery then ScanCancelled

# TK-DEC-754. Round up once, including a partial page.
array-pages is fn ((count : Int, seen : Int), unit : Int) -> Optional Int
  absent : Optional Int is None
  unit = 0
    true then absent
    false then Some (1 + (quotient (((remaining-bytes (count, seen)) - 1) /% unit)))

with-headers is fn (count : Optional Int) -> Optional Int
  absent : Optional Int is None
  count
    None then absent
    Some pages then Some (2 + pages)

pub discovery-tickets is fn (unit : Int, limit : Int) -> Optional Int
  absent : Optional Int is None
  (logical-size? unit) and ((limit > 0) and (limit < 4294967296))
    false then absent
    true then with-headers (array-pages ((limit, 0), unit))

# TK-DEC-535. A partial final page still needs its own ticket.
array-fits? is fn (
  (layout : (Int, Int, Int, Int, Int), seen : Int, prior : Int, used : List (Int, List Int, Int, Int)),
  (left : Int, unit : Int)
) -> Boolean
  within-capacity? (layout, (seen, left, unit))

within-capacity? is fn (
  (base : Int, count : Int, first : Int, last : Int, expected : Int), (seen : Int, left : Int, unit : Int)
) -> Boolean
  array-pages ((count, seen), unit)
    None then false
    Some pages then pages <= left

enough-reads? is fn (step : Step, (left : Int, unit : Int)) -> Boolean
  step
    Protective then left >= 3
    Primary then left >= 2
    Entries fields then array-fits? (fields, (left, unit))

schedule is fn (
  (region : (Int, Int, Int, Int, Int, Int), slot : Int, limit : Int, tickets : List Int, step : Step),
  (first : Int, ticket : Int, stop : Int, space : Int)
) -> Discovery
  scan is Reading (region, slot, limit, tickets, step)
  enough-reads? (step, (stop - ticket, unit-size region))
    false then ExhaustedDiscovery
    true then Discovering (scan, first, ticket, stop, space)

schedule-start is fn (
  (region : (Int, Int, Int, Int, Int, Int), slot : Int, limit : Int, tickets : List Int, step : Step),
  (first : Int, stop : Int, space : Int)
) -> Discovery
  (first > 0) and ((stop > first) and (space >= (unit-size region)))
    false then RejectedDiscovery
    true then schedule ((region, slot, limit, tickets, step), (first, first, stop, space))

pub discover is fn (
  disk : Optional (Int, Int, Int, Int, Int, Int),
  (slot : Int, limit : Int, first : Int, stop : Int, space : Int)
) -> Discovery
  gpt-start (disk, (slot, limit))
    Reading fields then schedule-start (fields, (first, stop, space))
    otherwise RejectedDiscovery

# TK-DEC-723. The board keeps ownership of the assignment. Only
# the table reader knows how many logical reads the array needs.
begin-selected is fn (
  (region : (Int, Int, Int, Int, Int, Int), slot : Int, first : Int, stop : Int, space : Int), limit : Int
) -> Discovery
  discover (Some region, (slot, limit, first, stop, space))

pub selected-discovery is fn (
  selection : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, Int), limit : Int
) -> Discovery
  selection
    None then RejectedDiscovery
    Some fields then begin-selected (fields, limit)

scheduled-read is fn (
  (scan : Scan, first : Int, ticket : Int, stop : Int, space : Int)
) -> Optional ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int))
  gpt-read (scan, (ticket, space))

pub discovery-request is fn (
  attempt : Discovery
) -> Optional ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int))
  absent : Optional ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int)) is None
  attempt
    Discovering data then scheduled-read data
    otherwise absent

# TK-DEC-761. A current selection must still describe the entire
# original grant. Only the discovery state supplies the next ticket.
assigned-page is fn (
  (region : (Int, Int, Int, Int, Int, Int), slot : Int, limit : Int, tickets : List Int, step : Step),
  (selected : ((Int, Int, Int, Int, Int, Int), Int, Int, Int, Int), slots : Int, first : Int, ticket : Int, stop : Int, space : Int)
) -> Optional ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int))
  absent : Optional ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int)) is None
  (limit = slots) and (selected = (region, slot, first, stop, space))
    false then absent
    true then plan ((region, slot, limit, tickets, step), (ticket, space))

assigned-read is fn (
  (scan : Scan, first : Int, ticket : Int, stop : Int, space : Int),
  (selected : ((Int, Int, Int, Int, Int, Int), Int, Int, Int, Int), slots : Int)
) -> Optional ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int))
  absent : Optional ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int)) is None
  scan
    Reading fields then assigned-page (fields, (selected, slots, first, ticket, stop, space))
    otherwise absent

current-read is fn (
  attempt : Discovery, selection : (((Int, Int, Int, Int, Int, Int), Int, Int, Int, Int), Int)
) -> Optional ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int))
  absent : Optional ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int)) is None
  attempt
    Discovering data then assigned-read (data, selection)
    otherwise absent

pub selected-discovery-request is fn (
  attempt : Discovery, (selection : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, Int), limit : Int)
) -> Optional ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int))
  absent : Optional ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int)) is None
  selection
    None then absent
    Some fields then current-read (attempt, (fields, limit))

after-read is fn (scan : Scan, grant : (Int, Int, Int, Int)) -> Discovery
  scan
    Unavailable then UnusableTable
    Selected fields then FoundPartition (scan, grant)
    Reading fields then schedule (fields, grant)

accept-report is fn (
  (scan : Scan, first : Int, ticket : Int, stop : Int, space : Int),
  report : Record (waiting : Boolean, delivered : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, List Int))
) -> Discovery
  data is (scan, first, ticket, stop, space)
  report delivered
    None then pending-report (data, report waiting)
    Some fields then final-report (data, report)

pending-report is fn ((scan : Scan, first : Int, ticket : Int, stop : Int, space : Int), waiting : Boolean) -> Discovery
  waiting
    true then Discovering (scan, first, ticket, stop, space)
    false then UndeliveredRead

final-report is fn (
  (scan : Scan, first : Int, ticket : Int, stop : Int, space : Int),
  report : Record (waiting : Boolean, delivered : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, List Int))
) -> Discovery
  report waiting
    true then UndeliveredRead
    false then after-read (gpt-return ((scan, ticket, space), report delivered), (first, ticket + 1, stop, space))

pub discovery-return is fn (
  attempt : Discovery,
  report : Record (waiting : Boolean, delivered : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, List Int))
) -> Discovery
  attempt
    Discovering data then accept-report (data, report)
    otherwise attempt

pub cancel-discovery is fn (attempt : Discovery) -> Discovery
  attempt
    Discovering data then CancelledDiscovery
    otherwise attempt

checked-result is fn (
  (scan : Scan, grant : (Int, Int, Int, Int)), selection : (Optional (Int, Int, Int, Int, Int, Int), Int)
) -> Optional (((Int, Int, Int, Int, Int, Int), Int, (Int, Int, Int, Int)), (Int, Int, Int, Int))
  absent : Optional (((Int, Int, Int, Int, Int, Int), Int, (Int, Int, Int, Int)), (Int, Int, Int, Int)) is None
  gpt-partition (scan, selection)
    None then absent
    Some partition then Some (partition, grant)

pub discovery-handoff is fn (
  attempt : Discovery, selection : (Optional (Int, Int, Int, Int, Int, Int), Int)
) -> Optional (((Int, Int, Int, Int, Int, Int), Int, (Int, Int, Int, Int)), (Int, Int, Int, Int))
  absent : Optional (((Int, Int, Int, Int, Int, Int), Int, (Int, Int, Int, Int)), (Int, Int, Int, Int)) is None
  attempt
    FoundPartition result then checked-result (result, selection)
    otherwise absent

result-partition is fn (
  (partition : ((Int, Int, Int, Int, Int, Int), Int, (Int, Int, Int, Int)), grant : (Int, Int, Int, Int))
) -> Optional ((Int, Int, Int, Int, Int, Int), Int, (Int, Int, Int, Int))
  Some partition

pub discovery-partition is fn (
  attempt : Discovery, selection : (Optional (Int, Int, Int, Int, Int, Int), Int)
) -> Optional ((Int, Int, Int, Int, Int, Int), Int, (Int, Int, Int, Int))
  absent : Optional ((Int, Int, Int, Int, Int, Int), Int, (Int, Int, Int, Int)) is None
  discovery-handoff (attempt, selection)
    None then absent
    Some result then result-partition result

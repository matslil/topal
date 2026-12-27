use language (version is v0.1)

# TK-DEC-739. One checked function, no enumeration or device access.
# Rows retain the capability position, type, BAR, offset, length
# and notification multiplier in link order.
Cursor is Union
  InvalidList
  Pending : (Int, Int, (Int, Int, Int, Int, Int), List (Int, Int), List (Int, Int, Int, Int, Int, Int))
  Complete : List (Int, Int, Int, Int, Int, Int)

pub BlockWalk is Union
  Walking : ((Int, Int, Int, Int, Int, Int), Cursor)

quotient is fn ((whole : Int, remainder : Int)) -> Int
  whole

byte is fn (word : Int, scale : Int) -> Int
  (quotient (word /% scale)) % 256

next-header is fn (offset : Int, (used : List (Int, Int), rows : List (Int, Int, Int, Int, Int, Int))) -> Cursor
  Pending (offset, offset, (0, 0, 0, 0, 0), used, rows)

pub block-start is fn (
  (device : Int, lifetime : Int, segment : Int, bus : Int, slot : Int, function : Int)
) -> BlockWalk
  owner is (device, lifetime, segment, bus, slot, function)
  used : List (Int, Int) is Empty
  rows : List (Int, Int, Int, Int, Int, Int) is Empty
  bound is (device > 0) and (lifetime > 0)
  domain is ((segment >= 0) and (segment < 65536)) and ((bus >= 0) and (bus < 256))
  address is ((slot >= 0) and (slot < 32)) and ((function >= 0) and (function < 8))
  (bound and domain) and address
    false then Walking (owner, InvalidList)
    true then Walking (owner, next-header (0, (used, rows)))

next-offset is fn (
  (at : Int, base : Int, fields : (Int, Int, Int, Int, Int), used : List (Int, Int), rows : List (Int, Int, Int, Int, Int, Int))
) -> Optional Int
  Some at

pending-offset is fn ((owner : (Int, Int, Int, Int, Int, Int), cursor : Cursor)) -> Optional Int
  absent : Optional Int is None
  cursor
    Pending data then next-offset data
    otherwise absent

pub pci-offset is fn (walk : BlockWalk) -> Optional Int
  walk
    Walking data then pending-offset data

outside? is fn ((low : Int, high : Int), (start : Int, end : Int)) -> Boolean
  (high <= start) or (end <= low)

free? is fn (used : List (Int, Int), (start : Int, length : Int)) -> Boolean
  end is start + length
  fresh is used fold true { valid, prior } valid and (outside? (prior, (start, end)))
  fresh and ((length >= 4) and (end <= 256))

follow is fn (link : Int, (used : List (Int, Int), rows : List (Int, Int, Int, Int, Int, Int))) -> Cursor
  aligned is (link >= 64) and ((link % 4) = 0)
  aligned and (free? (used, (link, 4)))
    false then InvalidList
    true then next-header (link, (used, rows))

continue-list is fn (link : Int, (used : List (Int, Int), rows : List (Int, Int, Int, Int, Int, Int))) -> Cursor
  link = 0
    true then Complete rows
    false then follow (link, (used, rows))

# The four initial dwords are identity, command/status, header type
# and capability pointer. The multifunction flag is independent.
initial-word is fn (
  (at : Int, word : Int), (used : List (Int, Int), rows : List (Int, Int, Int, Int, Int, Int))
) -> Cursor
  identity is (at = 0) and (word = 272767732)
  listed is (at = 4) and (((byte (word, 65536)) % 32) >= 16)
  normal is (at = 12) and (((byte (word, 65536)) % 128) = 0)
  (identity or listed) or (normal or (at = 52))
    false then InvalidList
    true then header-link ((at, word), (used, rows))

header-link is fn (
  (at : Int, word : Int), (used : List (Int, Int), rows : List (Int, Int, Int, Int, Int, Int))
) -> Cursor
  at
    = 0 then next-header (4, (used, rows))
    = 4 then next-header (12, (used, rows))
    = 12 then next-header (52, (used, rows))
    = 52 then follow (word % 256, (used, rows))
    otherwise InvalidList

vendor-entry is fn (
  (base : Int, link : Int, length : Int, kind : Int),
  (used : List (Int, Int), rows : List (Int, Int, Int, Int, Int, Int))
) -> Cursor
  region is (kind >= 1) and (kind <= 4)
  longer is (kind = 2) or (kind = 5)
  short is (region and (length < 16)) or (longer and (length < 20))
  short
    true then InvalidList
    false then vendor-type ((base, link, kind), (used, rows))

vendor-type is fn (
  (base : Int, link : Int, kind : Int),
  (used : List (Int, Int), rows : List (Int, Int, Int, Int, Int, Int))
) -> Cursor
  kind
    = 0 then continue-list (link, (used, rows))
    < 5 then Pending (base + 4, base, (link, kind, 0, 0, 0), used, rows)
    = 5 then continue-list (link, (used, rows append (base, kind, 0, 0, 0, 0)))
    otherwise continue-list (link, (used, rows))

entry-length is fn (id : Int, word : Int) -> Int
  id
    = 9 then byte (word, 65536)
    = 17 then 12
    otherwise 4

list-entry is fn (
  (base : Int, word : Int), (used : List (Int, Int), rows : List (Int, Int, Int, Int, Int, Int))
) -> Cursor
  id is word % 256
  link is byte (word, 256)
  length is entry-length (id, word)
  occupied is used append (base, base + length)
  free? (used, (base, length))
    false then InvalidList
    true then checked-entry ((base, id, link, length, word), (occupied, rows))

checked-entry is fn (
  (base : Int, id : Int, link : Int, length : Int, word : Int),
  (used : List (Int, Int), rows : List (Int, Int, Int, Int, Int, Int))
) -> Cursor
  id = 9
    true then vendor-entry ((base, link, length, byte (word, 16777216)), (used, rows))
    false then continue-list (link, (used, rows))

region-word is fn (
  (at : Int, base : Int, word : Int, used : List (Int, Int), rows : List (Int, Int, Int, Int, Int, Int)),
  (link : Int, kind : Int, bar : Int, offset : Int, length : Int)
) -> Cursor
  at - base
    = 4 then region-bar ((base, link, kind, word % 256), (used, rows))
    = 8 then Pending (at + 4, base, (link, kind, bar, word, 0), used, rows)
    = 12 then region-size ((base, link, kind, bar, offset, word), (used, rows))
    = 16 then continue-list (link, (used, rows append (base, kind, bar, offset, length, word)))
    otherwise InvalidList

region-bar is fn (
  (base : Int, link : Int, kind : Int, bar : Int),
  (used : List (Int, Int), rows : List (Int, Int, Int, Int, Int, Int))
) -> Cursor
  bar > 5
    true then continue-list (link, (used, rows))
    false then Pending (base + 8, base, (link, kind, bar, 0, 0), used, rows)

region-size is fn (
  (base : Int, link : Int, kind : Int, bar : Int, offset : Int, length : Int),
  (used : List (Int, Int), rows : List (Int, Int, Int, Int, Int, Int))
) -> Cursor
  kind = 2
    true then Pending (base + 16, base, (link, kind, bar, offset, length), used, rows)
    false then continue-list (link, (used, rows append (base, kind, bar, offset, length, 0)))

observe is fn (
  (at : Int, base : Int, fields : (Int, Int, Int, Int, Int), used : List (Int, Int), rows : List (Int, Int, Int, Int, Int, Int)),
  (offset : Int, word : Int)
) -> Cursor
  valid is (at = offset) and ((word >= 0) and (word < 4294967296))
  valid
    false then InvalidList
    true then decode-word ((at, base, word, used, rows), fields)

decode-word is fn (
  (at : Int, base : Int, word : Int, used : List (Int, Int), rows : List (Int, Int, Int, Int, Int, Int)),
  fields : (Int, Int, Int, Int, Int)
) -> Cursor
  at
    < 64 then initial-word ((at, word), (used, rows))
    = base then list-entry ((base, word), (used, rows))
    otherwise region-word ((at, base, word, used, rows), fields)

advance is fn (cursor : Cursor, reply : (Int, Int)) -> Cursor
  cursor
    Pending fields then observe (fields, reply)
    otherwise InvalidList

checked-word is fn (
  (owner : (Int, Int, Int, Int, Int, Int), cursor : Cursor), (source : (Int, Int, Int, Int, Int, Int), offset : Int, word : Int)
) -> BlockWalk
  owner = source
    false then Walking (owner, InvalidList)
    true then Walking (owner, advance (cursor, (offset, word)))

pub pci-receive is fn (
  walk : BlockWalk, reply : ((Int, Int, Int, Int, Int, Int), Int, Int)
) -> BlockWalk
  walk
    Walking data then checked-word (data, reply)

completed-rows is fn (
  (owner : (Int, Int, Int, Int, Int, Int), cursor : Cursor)
) -> Optional List (Int, Int, Int, Int, Int, Int)
  absent : Optional List (Int, Int, Int, Int, Int, Int) is None
  cursor
    Complete rows then Some rows
    otherwise absent

pub pci-capabilities is fn (walk : BlockWalk) -> Optional List (Int, Int, Int, Int, Int, Int)
  walk
    Walking data then completed-rows data

# TK-DEC-740. The bus owner supplies supported BAR numbers and
# capacities only. A relative region is never a mapped address.
pub BlockLayout is Union
  NoLayout
  SelectedLayout : ((Int, Int, Int, Int, Int, Int), List (Int, Int, Int, Int, Int, Int))

count-bar is fn ((total : Int, index : Int), (bar : Int, length : Int)) -> Int
  bar = index
    false then total
    true then total + 1

valid-bar? is fn ((index : Int, length : Int), bars : List (Int, Int)) -> Boolean
  count is bars fold 0 { total, row } count-bar ((total, index), row)
  number is (index >= 0) and (index <= 5)
  extent is (length > 0) and (length < 18446744073709551616)
  (number and extent) and (count = 1)

fits-bar? is fn ((index : Int, length : Int), (bar : Int, end : Int)) -> Boolean
  (index = bar) and (end <= length)

available? is fn (bars : List (Int, Int), (bar : Int, offset : Int, length : Int)) -> Boolean
  end is offset + length
  fits is bars fold false { found, row } found or (fits-bar? (row, (bar, end)))
  fits and (end <= 4294967296)

multiplier? is fn (value : Int) -> Boolean
  powers is collect (2 iterate ({ n } n * 2) take-while ({ n } n <= 2147483648))
  (value = 0) or (powers contains-entry value)

supported? is fn ((kind : Int, offset : Int, length : Int, scale : Int)) -> Boolean
  aligned is (offset % 4) = 0
  kind
    = 1 then aligned and (length >= 56)
    = 2 then (((offset % 2) = 0) and (length >= 2)) and (multiplier? scale)
    = 3 then length >= 1
    = 4 then aligned and (length >= 8)
    otherwise false

compatible? is fn (
  (position : Int, kind : Int, bar : Int, offset : Int, length : Int, scale : Int),
  (wanted : Int, index : Int, start : Int, count : Int)
) -> Boolean
  separate is ((kind = 5) or (wanted = 5)) or (not (bar = index))
  clear is outside? ((offset, offset + length), (start, start + count))
  (not (kind = wanted)) and (separate or clear)

choose-region is fn (
  (selected : List (Int, Int, Int, Int, Int, Int), bars : List (Int, Int)),
  (position : Int, kind : Int, bar : Int, offset : Int, length : Int, scale : Int)
) -> List (Int, Int, Int, Int, Int, Int)
  usable is (supported? (kind, offset, length, scale)) and (available? (bars, (bar, offset, length)))
  fits is selected fold true { ok, row } ok and (compatible? (row, (kind, bar, offset, length)))
  fits and ((kind = 5) or usable)
    false then selected
    true then selected append (position, kind, bar, offset, length, scale)

select-layout is fn (
  (owner : (Int, Int, Int, Int, Int, Int), bars : List (Int, Int)), rows : List (Int, Int, Int, Int, Int, Int)
) -> BlockLayout
  empty : List (Int, Int, Int, Int, Int, Int) is Empty
  selected is rows fold empty { result, row } choose-region ((result, bars), row)
  count is selected fold 0 { total, row } total + 1
  count = 5
    false then NoLayout
    true then SelectedLayout (owner, selected)

layout-of is fn (
  (owner : (Int, Int, Int, Int, Int, Int), cursor : Cursor), bars : List (Int, Int)
) -> BlockLayout
  cursor
    Complete rows then select-layout ((owner, bars), rows)
    otherwise NoLayout

current-layout is fn (
  (owner : (Int, Int, Int, Int, Int, Int), cursor : Cursor), (source : (Int, Int, Int, Int, Int, Int), bars : List (Int, Int))
) -> BlockLayout
  valid is bars fold true { ok, row } ok and (valid-bar? (row, bars))
  (source = owner) and valid
    false then NoLayout
    true then layout-of ((owner, cursor), bars)

pub block-layout is fn (
  walk : BlockWalk, resources : ((Int, Int, Int, Int, Int, Int), List (Int, Int))
) -> BlockLayout
  walk
    Walking data then current-layout (data, resources)

current-regions is fn (
  (owner : (Int, Int, Int, Int, Int, Int), rows : List (Int, Int, Int, Int, Int, Int)), source : (Int, Int, Int, Int, Int, Int)
) -> Optional List (Int, Int, Int, Int, Int, Int)
  absent : Optional List (Int, Int, Int, Int, Int, Int) is None
  source = owner
    false then absent
    true then Some rows

pub layout-regions is fn (
  layout : BlockLayout, owner : (Int, Int, Int, Int, Int, Int)
) -> Optional List (Int, Int, Int, Int, Int, Int)
  absent : Optional List (Int, Int, Int, Int, Int, Int) is None
  layout
    NoLayout then absent
    SelectedLayout data then current-regions (data, owner)

region-kind is fn ((position : Int, kind : Int, bar : Int, offset : Int, length : Int, scale : Int)) -> Int
  kind

region-of is fn (rows : List (Int, Int, Int, Int, Int, Int), kind : Int) -> (Int, Int, Int, Int, Int, Int)
  none is (0, 0, 0, 0, 0, 0)
  rows fold none { previous, row } keep-kind ((previous, row), kind)

keep-kind is fn ((previous : (Int, Int, Int, Int, Int, Int), row : (Int, Int, Int, Int, Int, Int)), kind : Int) -> (Int, Int, Int, Int, Int, Int)
  (region-kind row) = kind
    false then previous
    true then row

gate-position is fn ((position : Int, kind : Int, bar : Int, offset : Int, length : Int, scale : Int)) -> Int
  position

notify-word is fn (
  (position : Int, kind : Int, bar : Int, offset : Int, length : Int, scale : Int),
  (gateway : Int, index : Int)
) -> Optional (Int, Int, Int, Int, Int, Int)
  absent : Optional (Int, Int, Int, Int, Int, Int) is None
  delta is index * scale
  (delta + 2) <= length
    false then absent
    true then Some (gateway, bar, offset, length, delta, 2)

region-notice is fn (
  rows : List (Int, Int, Int, Int, Int, Int), index : Int
) -> Optional (Int, Int, Int, Int, Int, Int)
  absent : Optional (Int, Int, Int, Int, Int, Int) is None
  (index >= 0) and (index < 65536)
    false then absent
    true then notify-word (region-of (rows, 2), (gate-position (region-of (rows, 5)), index))

notification is fn (
  (owner : (Int, Int, Int, Int, Int, Int), rows : List (Int, Int, Int, Int, Int, Int)), (source : (Int, Int, Int, Int, Int, Int), queue : Int, index : Int)
) -> Optional (Int, Int, Int, Int, Int, Int)
  absent : Optional (Int, Int, Int, Int, Int, Int) is None
  current is (owner = source) and (queue = 0)
  current
    false then absent
    true then region-notice (rows, index)

pub queue-notification is fn (
  layout : BlockLayout, observation : ((Int, Int, Int, Int, Int, Int), Int, Int)
) -> Optional (Int, Int, Int, Int, Int, Int)
  absent : Optional (Int, Int, Int, Int, Int, Int) is None
  layout
    NoLayout then absent
    SelectedLayout data then notification (data, observation)

# TK-DEC-741. Only the device-specific region bounds a block sample.
config-length is fn ((position : Int, kind : Int, bar : Int, offset : Int, length : Int, scale : Int)) -> Int
  length

controller is fn (
  (device : Int, lifetime : Int, segment : Int, bus : Int, slot : Int, function : Int),
  rows : List (Int, Int, Int, Int, Int, Int)
) -> (Int, Int, Int, Int, Int, Int, Int)
  length is config-length (region-of (rows, 4))
  (device, lifetime, segment, bus, slot, function, length)

pub block-controller is fn (
  layout : BlockLayout, owner : (Int, Int, Int, Int, Int, Int)
) -> Optional (Int, Int, Int, Int, Int, Int, Int)
  absent : Optional (Int, Int, Int, Int, Int, Int, Int) is None
  layout-regions (layout, owner)
    None then absent
    Some rows then Some (controller (owner, rows))

# TK-DEC-786. Take the controller and selected regions from one
# function. The running sample never reads the interrupt status.
pub running-site is fn (
  layout : BlockLayout, owner : (Int, Int, Int, Int, Int, Int)
) -> Optional ((Int, Int, Int, Int, Int, Int, Int), List (Int, Int, Int, Int, Int, Int))
  absent : Optional ((Int, Int, Int, Int, Int, Int, Int), List (Int, Int, Int, Int, Int, Int)) is None
  layout-regions (layout, owner)
    None then absent
    Some rows then Some (controller (owner, rows), rows)

running-width? is fn ((kind : Int, delta : Int, width : Int)) -> Boolean
  empty : List Int is Empty
  queue is empty append 18 append 22 append 24 append 28 append 30
  block is empty append 0 append 4 append 8 append 12 append 20
  byte is (width = 1) and ((delta = 20) or (delta = 21))
  half is (width = 2) and (queue contains-entry delta)
  kind
    = 1 then byte or half
    = 4 then (width = 4) and (block contains-entry delta)
    otherwise false

append-read is fn (
  (result : List (Int, Int, Int, Int, Int, Int), gate : Int, delta : Int, width : Int),
  (position : Int, kind : Int, bar : Int, offset : Int, length : Int, scale : Int)
) -> List (Int, Int, Int, Int, Int, Int)
  (running-width? (kind, delta, width)) and ((delta + width) <= length)
    false then result
    true then result append (gate, bar, offset, length, delta, width)

# TK-DEC-786. Resolve each permitted region once per sample. Missing
# regions still carry kind zero and cannot pass the width check.
running-region is fn (
  kind : Int, (common : (Int, Int, Int, Int, Int, Int), block : (Int, Int, Int, Int, Int, Int))
) -> (Int, Int, Int, Int, Int, Int)
  kind
    = 1 then common
    = 4 then block
    otherwise (0, 0, 0, 0, 0, 0)

selected-reads is fn (
  (source : (Int, Int, Int, Int, Int, Int, Int), rows : List (Int, Int, Int, Int, Int, Int)), reads : List (Int, Int, Int)
) -> List (Int, Int, Int, Int, Int, Int)
  empty : List (Int, Int, Int, Int, Int, Int) is Empty
  gate is gate-position (region-of (rows, 5))
  regions is (region-of (rows, 1), region-of (rows, 4))
  fields is reads fold empty { result, (kind, delta, width) } append-read ((result, gate, delta, width), running-region (kind, regions))
  (entry-count fields) = (entry-count reads)
    true then fields
    false then empty

pub running-fields is fn (
  site : Optional ((Int, Int, Int, Int, Int, Int, Int), List (Int, Int, Int, Int, Int, Int)), reads : List (Int, Int, Int)
) -> List (Int, Int, Int, Int, Int, Int)
  empty : List (Int, Int, Int, Int, Int, Int) is Empty
  site
    None then empty
    Some data then selected-reads (data, reads)

selected-notice is fn (
  (source : (Int, Int, Int, Int, Int, Int, Int), rows : List (Int, Int, Int, Int, Int, Int)), index : Int
) -> Optional (Int, Int, Int, Int, Int, Int)
  region-notice (rows, index)

pub running-notice is fn (
  site : Optional ((Int, Int, Int, Int, Int, Int, Int), List (Int, Int, Int, Int, Int, Int)), index : Int
) -> Optional (Int, Int, Int, Int, Int, Int)
  absent : Optional (Int, Int, Int, Int, Int, Int) is None
  site
    None then absent
    Some data then selected-notice (data, index)

# TK-DEC-788. Preserve every report position. An unknown region
# yields kind zero, which cannot match any running read.
same-region? is fn (
  (position : Int, kind : Int, bar : Int, offset : Int, length : Int, scale : Int),
  (index : Int, base : Int, extent : Int)
) -> Boolean
  (bar, offset, length) = (index, base, extent)

reported-kind is fn (
  (common : (Int, Int, Int, Int, Int, Int), block : (Int, Int, Int, Int, Int, Int)), region : (Int, Int, Int)
) -> Int
  (same-region? (common, region), same-region? (block, region))
    = (true, false) then 1
    = (false, true) then 4
    otherwise 0

reported-word is fn (
  (gate : Int, common : (Int, Int, Int, Int, Int, Int), block : (Int, Int, Int, Int, Int, Int)),
  (gateway : Int, bar : Int, base : Int, extent : Int, delta : Int, width : Int, value : Int)
) -> (Int, Int, Int, Int)
  gate = gateway
    false then (0, delta, width, value)
    true then (reported-kind ((common, block), (bar, base, extent)), delta, width, value)

pub running-words is fn (
  rows : List (Int, Int, Int, Int, Int, Int), reports : List (Int, Int, Int, Int, Int, Int, Int)
) -> List (Int, Int, Int, Int)
  empty : List (Int, Int, Int, Int) is Empty
  regions is (gate-position (region-of (rows, 5)), region-of (rows, 1), region-of (rows, 4))
  reports fold empty { result, row } result append (reported-word (regions, row))

# TK-DEC-800. Initial queue selection is the only write. The
# configuration owner determines the exact sequence of reads.
survey-access? is fn (step : Int, (kind : Int, delta : Int, width : Int, write : Boolean)) -> Boolean
  (step = 19) or write
    true then (step, kind, delta, width, write) = (19, 1, 22, 2, true)
    false then ((step >= 16) and (step <= 30)) and (running-width? (kind, delta, width))

survey-output is fn (write : Boolean) -> Optional Int
  read : Optional Int is None
  write
    true then Some 0
    false then read

survey-location is fn (
  (source : (Int, Int, Int, Int, Int, Int, Int), rows : List (Int, Int, Int, Int, Int, Int), step : Int),
  (kind : Int, delta : Int, width : Int, write : Boolean)
) -> Optional ((Int, Int, Int, Int, Int, Int, Int), Int, (Int, Int, Int, Int, Int, Int), Optional Int)
  absent : Optional ((Int, Int, Int, Int, Int, Int, Int), Int, (Int, Int, Int, Int, Int, Int), Optional Int) is None
  empty : List (Int, Int, Int, Int, Int, Int) is Empty
  gate is gate-position (region-of (rows, 5))
  append-read ((empty, gate, delta, width), region-of (rows, kind))
    Empty then absent
    Entry (field, rest) then Some (source, step, field, survey-output write)

project-survey is fn (
  (source : (Int, Int, Int, Int, Int, Int, Int), rows : List (Int, Int, Int, Int, Int, Int)),
  (step : Int, access : (Int, Int, Int, Boolean))
) -> Optional ((Int, Int, Int, Int, Int, Int, Int), Int, (Int, Int, Int, Int, Int, Int), Optional Int)
  absent : Optional ((Int, Int, Int, Int, Int, Int, Int), Int, (Int, Int, Int, Int, Int, Int), Optional Int) is None
  survey-access? (step, access)
    true then survey-location ((source, rows, step), access)
    false then absent

pub survey-field is fn (
  site : ((Int, Int, Int, Int, Int, Int, Int), List (Int, Int, Int, Int, Int, Int)),
  operation : Optional (Int, (Int, Int, Int, Boolean))
) -> Optional ((Int, Int, Int, Int, Int, Int, Int), Int, (Int, Int, Int, Int, Int, Int), Optional Int)
  absent : Optional ((Int, Int, Int, Int, Int, Int, Int), Int, (Int, Int, Int, Int, Int, Int), Optional Int) is None
  operation
    None then absent
    Some request then project-survey (site, request)

# Match both the gateway and the region. Offset 20 alone could be
# the common status byte or the device's four-byte logical block size.
survey-value is fn (
  (rows : List (Int, Int, Int, Int, Int, Int), step : Int, write : Boolean, value : Int),
  (gate : Int, bar : Int, base : Int, length : Int, delta : Int, width : Int)
) -> (Int, Int, Int, Int, Boolean, Int)
  regions is (region-of (rows, 1), region-of (rows, 4))
  kind is reported-kind (regions, (bar, base, length))
  current is (gate = (gate-position (region-of (rows, 5)))) and ((delta + width) <= length)
  allowed is (not write) or (value = 0)
  (current and allowed) and (survey-access? (step, (kind, delta, width, write)))
    true then (step, kind, delta, width, write, value)
    false then (0, 0, 0, 0, false, 0)

survey-row is fn (
  (source : (Int, Int, Int, Int, Int, Int, Int), rows : List (Int, Int, Int, Int, Int, Int)),
  (owner : (Int, Int, Int, Int, Int, Int, Int), step : Int, field : (Int, Int, Int, Int, Int, Int), write : Boolean, value : Int)
) -> (Int, Int, Int, Int, Boolean, Int)
  source = owner
    true then survey-value ((rows, step, write, value), field)
    false then (0, 0, 0, 0, false, 0)

pub survey-words is fn (
  site : ((Int, Int, Int, Int, Int, Int, Int), List (Int, Int, Int, Int, Int, Int)),
  reports : List ((Int, Int, Int, Int, Int, Int, Int), Int, (Int, Int, Int, Int, Int, Int), Boolean, Int)
) -> List (Int, Int, Int, Int, Boolean, Int)
  empty : List (Int, Int, Int, Int, Boolean, Int) is Empty
  (entry-count reports) <= 15
    false then empty append (0, 0, 0, 0, false, 0)
    true then reports fold empty { result, row } result append (survey-row (site, row))

# TK-DEC-797. Use the same common region in both directions. Only
# the configuration policy knows which operation is due next.
feature-width? is fn ((delta : Int, width : Int, write : Boolean)) -> Boolean
  delta
    = 20 then width = 1
    = 4 then (width = 4) and (not write)
    = 0 then (width = 4) and write
    = 8 then (width = 4) and write
    = 12 then (width = 4) and write
    otherwise false

common-location is fn (
  rows : List (Int, Int, Int, Int, Int, Int),
  (position : Int, kind : Int, bar : Int, base : Int, length : Int, scale : Int)
) -> (Int, Int, Int, Int)
  (gate-position (region-of (rows, 5)), bar, base, length)

feature-row is fn (
  (source : (Int, Int, Int, Int, Int, Int, Int), location : (Int, Int, Int, Int)),
  (observed : (Int, Int, Int, Int, Int, Int, Int), step : Int, field : (Int, Int, Int, Int, Int, Int), write : Boolean, value : Int)
) -> (Int, Int, Int, Boolean, Int)
  source = observed
    true then feature-value ((location, step, write, value), field)
    false then (0, 0, 0, false, 0)

feature-value is fn (
  (location : (Int, Int, Int, Int), step : Int, write : Boolean, value : Int),
  (gate : Int, bar : Int, base : Int, length : Int, delta : Int, width : Int)
) -> (Int, Int, Int, Boolean, Int)
  current is (gate, bar, base, length) = location
  fits is (delta + width) <= length
  (current and fits) and (feature-width? (delta, width, write))
    true then (step, delta, width, write, value)
    false then (0, 0, 0, false, 0)

# Keep the position of a rejected report. Ordinal zero always fails
# the exchange, even when the remaining rows would form a valid prefix.
validated-features is fn (
  (source : (Int, Int, Int, Int, Int, Int, Int), rows : List (Int, Int, Int, Int, Int, Int)),
  reports : List ((Int, Int, Int, Int, Int, Int, Int), Int, (Int, Int, Int, Int, Int, Int), Boolean, Int)
) -> List (Int, Int, Int, Boolean, Int)
  empty : List (Int, Int, Int, Boolean, Int) is Empty
  location is common-location (rows, region-of (rows, 1))
  (entry-count reports) <= 15
    false then empty append (0, 0, 0, false, 0)
    true then reports fold empty { result, row } result append (feature-row ((source, location), row))

pub feature-sample is fn (
  layout : BlockLayout,
  (owner : (Int, Int, Int, Int, Int, Int), reports : List ((Int, Int, Int, Int, Int, Int, Int), Int, (Int, Int, Int, Int, Int, Int), Boolean, Int))
) -> Optional (((Int, Int, Int, Int, Int, Int, Int), List (Int, Int, Int, Int, Int, Int)), List (Int, Int, Int, Boolean, Int))
  absent : Optional (((Int, Int, Int, Int, Int, Int, Int), List (Int, Int, Int, Int, Int, Int)), List (Int, Int, Int, Boolean, Int)) is None
  running-site (layout, owner)
    None then absent
    Some site then Some (site, validated-features (site, reports))

feature-output? is fn (delta : Int, value : Int) -> Boolean
  delta
    = 20 then (value = 1) or ((value = 3) or (value = 11))
    = 12 then (value >= 0) and (value < 4294967296)
    otherwise (value = 0) or (value = 1)

feature-access? is fn ((delta : Int, width : Int, value : Optional Int)) -> Boolean
  value
    None then feature-width? (delta, width, false)
    Some word then (feature-width? (delta, width, true)) and (feature-output? (delta, word))

feature-target is fn (
  (source : (Int, Int, Int, Int, Int, Int, Int), location : (Int, Int, Int, Int)),
  (step : Int, delta : Int, width : Int, output : Optional Int)
) -> Optional ((Int, Int, Int, Int, Int, Int, Int), Int, (Int, Int, Int, Int, Int, Int), Optional Int)
  absent : Optional ((Int, Int, Int, Int, Int, Int, Int), Int, (Int, Int, Int, Int, Int, Int), Optional Int) is None
  valid is (step >= 1) and (step <= 15)
  valid and (feature-access? (delta, width, output))
    false then absent
    true then bounded-common ((source, step, delta, width, output), location)

bounded-common is fn (
  (source : (Int, Int, Int, Int, Int, Int, Int), step : Int, delta : Int, width : Int, output : Optional Int),
  (gate : Int, bar : Int, base : Int, length : Int)
) -> Optional ((Int, Int, Int, Int, Int, Int, Int), Int, (Int, Int, Int, Int, Int, Int), Optional Int)
  absent : Optional ((Int, Int, Int, Int, Int, Int, Int), Int, (Int, Int, Int, Int, Int, Int), Optional Int) is None
  (gate > 0) and ((delta + width) <= length)
    false then absent
    true then Some (source, step, (gate, bar, base, length, delta, width), output)

pub feature-field is fn (
  (source : (Int, Int, Int, Int, Int, Int, Int), rows : List (Int, Int, Int, Int, Int, Int)),
  operation : Optional (Int, Int, Int, Optional Int)
) -> Optional ((Int, Int, Int, Int, Int, Int, Int), Int, (Int, Int, Int, Int, Int, Int), Optional Int)
  absent : Optional ((Int, Int, Int, Int, Int, Int, Int), Int, (Int, Int, Int, Int, Int, Int), Optional Int) is None
  operation
    None then absent
    Some fields then feature-target ((source, common-location (rows, region-of (rows, 1))), fields)

# TK-DEC-808. A logical reference is distinct from a register value.
# The provider alone resolves the buffer and any narrower accesses.
reference-owner? is fn (
  (device : Int, lifetime : Int, segment : Int, bus : Int, slot : Int, function : Int, length : Int),
  (owner : Int, epoch : Int, revision : Int, index : Int, entries : Int, domain : Int)
) -> Boolean
  current is ((device, lifetime) = (owner, epoch)) and ((device > 0) and (lifetime > 0))
  generation is (revision >= 0) and (revision <= 255)
  queue is (index = 0) and ((entries >= 4) and (entries <= 32768))
  (current and generation) and (queue and (domain > 0))

reference-location? is fn ((gate : Int, bar : Int, base : Int, length : Int)) -> Boolean
  gateway is ((gate >= 64) and (gate <= 236)) and ((gate % 4) = 0)
  region is (base >= 0) and ((base + length) <= 4294967296)
  common is supported? (1, base, length, 0)
  (gateway and region) and (common and ((bar >= 0) and (bar <= 5)))

reference-target is fn (
  (source : (Int, Int, Int, Int, Int, Int, Int), reference : ((Int, Int, Int, Int, Int, Int), Int, Int, Int), delta : Int),
  (gate : Int, bar : Int, base : Int, length : Int)
) -> Optional ((Int, Int, Int, Int, Int, Int, Int), ((Int, Int, Int, Int, Int, Int), Int, Int, Int), (Int, Int, Int, Int, Int, Int))
  Some (source, reference, (gate, bar, base, length, delta, 8))

project-reference is fn (
  (source : (Int, Int, Int, Int, Int, Int, Int), rows : List (Int, Int, Int, Int, Int, Int)),
  (key : (Int, Int, Int, Int, Int, Int), role : Int, label : Int, offset : Int)
) -> Optional ((Int, Int, Int, Int, Int, Int, Int), ((Int, Int, Int, Int, Int, Int), Int, Int, Int), (Int, Int, Int, Int, Int, Int))
  absent : Optional ((Int, Int, Int, Int, Int, Int, Int), ((Int, Int, Int, Int, Int, Int), Int, Int, Int), (Int, Int, Int, Int, Int, Int)) is None
  location is common-location (rows, region-of (rows, 1))
  valid is (reference-owner? (source, key)) and (reference-location? location)
  part is ((role >= 1) and (role <= 3)) and ((label > 0) and (offset = 0))
  valid and part
    false then absent
    true then reference-target ((source, (key, role, label, offset), 24 + (8 * role)), location)

pub reference-field is fn (
  site : ((Int, Int, Int, Int, Int, Int, Int), List (Int, Int, Int, Int, Int, Int)), prepared : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int)
) -> Optional ((Int, Int, Int, Int, Int, Int, Int), ((Int, Int, Int, Int, Int, Int), Int, Int, Int), (Int, Int, Int, Int, Int, Int))
  absent : Optional ((Int, Int, Int, Int, Int, Int, Int), ((Int, Int, Int, Int, Int, Int), Int, Int, Int), (Int, Int, Int, Int, Int, Int)) is None
  prepared
    None then absent
    Some reference then project-reference (site, reference)

reported-reference? is fn (
  expected : ((Int, Int, Int, Int, Int, Int, Int), ((Int, Int, Int, Int, Int, Int), Int, Int, Int), (Int, Int, Int, Int, Int, Int)), received : Optional ((Int, Int, Int, Int, Int, Int, Int), ((Int, Int, Int, Int, Int, Int), Int, Int, Int), (Int, Int, Int, Int, Int, Int))
) -> Boolean
  received
    None then false
    Some report then expected = report

pub reference-published? is fn (
  pending : Optional ((Int, Int, Int, Int, Int, Int, Int), ((Int, Int, Int, Int, Int, Int), Int, Int, Int), (Int, Int, Int, Int, Int, Int)),
  (received : Optional ((Int, Int, Int, Int, Int, Int, Int), ((Int, Int, Int, Int, Int, Int), Int, Int, Int), (Int, Int, Int, Int, Int, Int)), complete : Boolean)
) -> Boolean
  pending
    None then false
    Some expected then complete and (reported-reference? (expected, received))

# TK-DEC-804. The activation policy checks the precise read sequence.
# Both directions here use one common region and just two legal writes.
activation-access? is fn ((step : Int, delta : Int, width : Int, write : Boolean, value : Int)) -> Boolean
  inside is (step >= 31) and (step <= 48)
  byte is (width = 1) and ((delta = 20) or (delta = 21))
  half is (width = 2) and ((delta = 22) or ((delta = 24) or (delta = 28)))
  step
    = 36 then (delta, width, write, value) = (28, 2, true, 1)
    = 42 then (delta, width, write, value) = (20, 1, true, 15)
    otherwise (inside and (not write)) and (byte or half)

activation-request? is fn ((step : Int, delta : Int, width : Int, output : Optional Int)) -> Boolean
  output
    None then activation-access? (step, delta, width, false, 0)
    Some value then activation-access? (step, delta, width, true, value)

activation-target is fn (
  (source : (Int, Int, Int, Int, Int, Int, Int), location : (Int, Int, Int, Int)),
  (step : Int, delta : Int, width : Int, output : Optional Int)
) -> Optional ((Int, Int, Int, Int, Int, Int, Int), Int, (Int, Int, Int, Int, Int, Int), Optional Int)
  absent : Optional ((Int, Int, Int, Int, Int, Int, Int), Int, (Int, Int, Int, Int, Int, Int), Optional Int) is None
  activation-request? (step, delta, width, output)
    false then absent
    true then bounded-common ((source, step, delta, width, output), location)

pub activation-field is fn (
  (source : (Int, Int, Int, Int, Int, Int, Int), rows : List (Int, Int, Int, Int, Int, Int)),
  operation : Optional (Int, Int, Int, Optional Int)
) -> Optional ((Int, Int, Int, Int, Int, Int, Int), Int, (Int, Int, Int, Int, Int, Int), Optional Int)
  absent : Optional ((Int, Int, Int, Int, Int, Int, Int), Int, (Int, Int, Int, Int, Int, Int), Optional Int) is None
  operation
    None then absent
    Some fields then activation-target ((source, common-location (rows, region-of (rows, 1))), fields)

activation-value is fn (
  (location : (Int, Int, Int, Int), step : Int, write : Boolean, value : Int),
  (gate : Int, bar : Int, base : Int, length : Int, delta : Int, width : Int)
) -> (Int, Int, Int, Boolean, Int)
  current is (gate, bar, base, length) = location
  fits is (gate > 0) and ((delta + width) <= length)
  row is (step, delta, width, write, value)
  (current and fits) and (activation-access? row)
    true then row
    false then (0, 0, 0, false, 0)

activation-row is fn (
  (source : (Int, Int, Int, Int, Int, Int, Int), location : (Int, Int, Int, Int)),
  (observed : (Int, Int, Int, Int, Int, Int, Int), step : Int, field : (Int, Int, Int, Int, Int, Int), write : Boolean, value : Int)
) -> (Int, Int, Int, Boolean, Int)
  source = observed
    true then activation-value ((location, step, write, value), field)
    false then (0, 0, 0, false, 0)

pub activation-words is fn (
  (source : (Int, Int, Int, Int, Int, Int, Int), rows : List (Int, Int, Int, Int, Int, Int)),
  reports : List ((Int, Int, Int, Int, Int, Int, Int), Int, (Int, Int, Int, Int, Int, Int), Boolean, Int)
) -> List (Int, Int, Int, Boolean, Int)
  empty : List (Int, Int, Int, Boolean, Int) is Empty
  location is common-location (rows, region-of (rows, 1))
  (entry-count reports) <= 18
    false then empty append (0, 0, 0, false, 0)
    true then reports fold empty { result, row } result append (activation-row ((source, location), row))

# TK-DEC-781. Bind the read-to-clear field to the same controller
# and notification field. A capability alone cannot prove INTx mode.
status-field is fn (
  (position : Int, kind : Int, bar : Int, offset : Int, length : Int, scale : Int), gateway : Int
) -> (Int, Int, Int, Int, Int, Int)
  (gateway, bar, offset, length, 0, 1)

interrupt-region is fn (
  (owner : (Int, Int, Int, Int, Int, Int), rows : List (Int, Int, Int, Int, Int, Int)),
  notify : Optional (Int, Int, Int, Int, Int, Int)
) -> Optional ((Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int))
  absent : Optional ((Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int)) is None
  gate is gate-position (region-of (rows, 5))
  status is status-field (region-of (rows, 3), gate)
  notify
    None then absent
    Some field then Some (controller (owner, rows), field, status)

line-interrupt is fn (
  layout : BlockLayout, (owner : (Int, Int, Int, Int, Int, Int), msix : Boolean, index : Int)
) -> Optional ((Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int))
  absent : Optional ((Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int)) is None
  msix
    true then absent
    false then select-interrupt (layout, (owner, index))

select-interrupt is fn (
  layout : BlockLayout, (owner : (Int, Int, Int, Int, Int, Int), index : Int)
) -> Optional ((Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int))
  absent : Optional ((Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int)) is None
  layout
    NoLayout then absent
    SelectedLayout data then interrupt-region (data, notification (data, (owner, 0, index)))

pub block-interrupt is fn (
  layout : BlockLayout, observation : Optional ((Int, Int, Int, Int, Int, Int), Boolean, Int)
) -> Optional ((Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int))
  absent : Optional ((Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int)) is None
  observation
    None then absent
    Some fields then line-interrupt (layout, fields)

# The two bits share one observation, including when both are set.
decode-status is fn (value : Int) -> Optional (Boolean, Boolean)
  absent : Optional (Boolean, Boolean) is None
  value
    = 0 then Some (false, false)
    = 1 then Some (true, false)
    = 2 then Some (false, true)
    = 3 then Some (true, true)
    otherwise absent

pub interrupt-bits is fn (bytes : List Int) -> Optional (Boolean, Boolean)
  absent : Optional (Boolean, Boolean) is None
  (entry-count bytes) = 1
    false then absent
    true then decode-status (bytes fold 0 { previous, value } value)

# TK-DEC-742. Keep the configuration extent and the queue observation
# together. TK-DEC-752 also retains the checked relative notification
# field with the geometry. The board decides which geometry to accept.
queue-source is fn (
  source : Optional (Int, Int, Int, Int, Int, Int, Int),
  report : ((Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int))
) -> Optional ((Int, Int, Int, Int, Int, Int, Int), ((Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int)))
  absent : Optional ((Int, Int, Int, Int, Int, Int, Int), ((Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int))) is None
  source
    None then absent
    Some fields then Some (fields, report)

pub block-queue-source is fn (
  layout : BlockLayout,
  (owner : (Int, Int, Int, Int, Int, Int), count : Int, index : Int, offset : Int, entries : Int, enabled : Int)
) -> Optional ((Int, Int, Int, Int, Int, Int, Int), ((Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int)))
  absent : Optional ((Int, Int, Int, Int, Int, Int, Int), ((Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int))) is None
  queue-notification (layout, (owner, index, offset))
    None then absent
    Some field then queue-source (block-controller (layout, owner), ((count, index, entries, enabled), field))

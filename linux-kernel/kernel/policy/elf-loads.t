use language (version is v0.1)

# TK-LINUX-ELF-INTERVALS-001. All numbers describe unplaced half-open
# intervals. A checked row contains the original index, flags, file
# bounds, virtual start, zero tail start, memory end, page bounds and
# original alignment. The result grants no memory or file access.
pub LoadCheck is Enum (ValidLoad, BadLoadFields, BadLoadIndex, BadFileSpan, BadMemorySpan, BadLoadAlignment, EmptyLoad, WritableCode, BackwardLoad, SharedPage)

pub LoadIntervals is Union
  MissingLoadInput
  NoLoadSegments
  RejectedLoad : (Int, LoadCheck)
  CheckedLoads : ((Int, Int, Int, Int, Int, Int, Int), Int, List (Int, Int, Int, Int, Int, Int, Int, Int, Int, Int))

LoadScan is Union
  Scanning : (Int, Int, Int, List (Int, Int, Int, Int, Int, Int, Int, Int, Int, Int))
  FailedRow : (Int, LoadCheck)

word? is fn (value : Int) -> Boolean
  (value >= 0) and (value < 18446744073709551616)

# Called only on positive, bounded words.
power? is fn (value : Int) -> Boolean
  powers is collect (1 iterate ({ i } i * 2) take-while ({ i } i <= value))
  powers fold false { found, n } found or (n = value)

# Keep the nonzero proof local to each use of dynamic modulo.
congruent? is fn ((left : Int, right : Int), width : Int) -> Boolean
  width = 0
    true then false
    false then (left % width) = (right % width)

envelope? is fn ((page : Int, ceiling : Int)) -> Boolean
  valid is ((word? page) and (page > 0)) and ((word? ceiling) and (ceiling >= page))
  valid
    false then false
    true then (power? page) and (congruent? ((ceiling, 0), page))

page-start is fn (value : Int, page : Int) -> Int
  page = 0
    true then -1
    false then value - (value % page)

page-end is fn (value : Int, page : Int) -> Int
  page-start ((value + page) - 1, page)

alignment? is fn ((offset : Int, start : Int), alignment : Int) -> Boolean
  alignment <= 1
    true then true
    false then (power? alignment) and (congruent? ((offset, start), alignment))

fields? is fn ((index : Int, flags : Int, offset : Int, start : Int, stored : Int, memory : Int, alignment : Int)) -> Boolean
  bits is (flags >= 0) and (flags < 4294967296)
  positions is (word? offset) and (word? start)
  lengths is (word? stored) and (word? memory)
  (bits and positions) and (lengths and (word? alignment))

# A zero-only load has a real memory interval and an empty file interval.
# Round ends only after checking the exact bounds.
keep-row is fn (
  (prior : List (Int, Int, Int, Int, Int, Int, Int, Int, Int, Int), page : Int),
  (index : Int, flags : Int, offset : Int, start : Int, stored : Int, memory : Int, alignment : Int)
) -> LoadScan
  end is start + memory
  low is page-start (start, page)
  high is page-end (end, page)
  interval is (index, flags, offset, offset + stored, start, start + stored, end, low, high, alignment)
  Scanning (index, start, high, prior append interval)

# All conditions below use bounded fields and a nonzero page size.
# Keep the first failure even when several conditions hold.
check-next is fn (prior : LoadCheck, (bad : Boolean, reason : LoadCheck)) -> LoadCheck
  bad and (prior = ValidLoad)
    true then reason
    false then prior

# Earlier page ends can never exceed the previous one. A hole between
# two loads stays a hole.
inspect-row is fn (
  (last : Int, previous : Int, upper : Int, prior : List (Int, Int, Int, Int, Int, Int, Int, Int, Int, Int), count : Int, size : Int, page : Int, ceiling : Int),
  (index : Int, flags : Int, offset : Int, start : Int, stored : Int, memory : Int, alignment : Int)
) -> LoadScan
  row is (index, flags, offset, start, stored, memory, alignment)
  ordinal is check-next (ValidLoad, ((index <= last) or (index >= count), BadLoadIndex))
  file is check-next (ordinal, ((stored > memory) or ((offset + stored) > size), BadFileSpan))
  address is check-next (file, ((start + memory) > ceiling, BadMemorySpan))
  length is check-next (address, (memory = 0, EmptyLoad))
  same is congruent? ((offset, start), page)
  aligned is check-next (length, (not (same and (alignment? ((offset, start), alignment))), BadLoadAlignment))
  permissions is check-next (aligned, ((flags % 4) = 3, WritableCode))
  order is check-next (permissions, (start < previous, BackwardLoad))
  result is check-next (order, ((page-start (start, page)) < upper, SharedPage))
  result
    ValidLoad then keep-row ((prior, page), row)
    otherwise FailedRow (index, result)

index-of is fn ((index : Int, flags : Int, offset : Int, start : Int, stored : Int, memory : Int, alignment : Int)) -> Int
  index

visit is fn (
  (last : Int, previous : Int, upper : Int, prior : List (Int, Int, Int, Int, Int, Int, Int, Int, Int, Int)),
  (row : (Int, Int, Int, Int, Int, Int, Int), count : Int, size : Int, page : Int, ceiling : Int)
) -> LoadScan
  fields? row
    false then FailedRow (index-of row, BadLoadFields)
    true then inspect-row ((last, previous, upper, prior, count, size, page, ceiling), row)

advance is fn (
  prior : LoadScan, step : ((Int, Int, Int, Int, Int, Int, Int), Int, Int, Int, Int)
) -> LoadScan
  prior
    FailedRow problem then prior
    Scanning state then visit (state, step)

finish is fn (
  (info : (Int, Int, Int, Int, Int, Int, Int), page : Int),
  (last : Int, start : Int, upper : Int, checked : List (Int, Int, Int, Int, Int, Int, Int, Int, Int, Int))
) -> LoadIntervals
  empty? checked
    true then NoLoadSegments
    false then CheckedLoads (info, page, checked)

scan is fn (
  (object : Int, version : Int, size : Int, kind : Int, entry : Int, offset : Int, count : Int),
  (rows : List (Int, Int, Int, Int, Int, Int, Int), page : Int, ceiling : Int)
) -> LoadIntervals
  empty : List (Int, Int, Int, Int, Int, Int, Int, Int, Int, Int) is Empty
  initial is Scanning (-1, 0, 0, empty)
  result is rows fold initial { state, row } advance (state, (row, count, size, page, ceiling))
  result
    FailedRow problem then RejectedLoad problem
    Scanning data then finish (((object, version, size, kind, entry, offset, count), page), data)

inspect is fn (
  (object : Int, version : Int, size : Int, kind : Int, entry : Int, offset : Int, count : Int, rows : List (Int, Int, Int, Int, Int, Int, Int)),
  (page : Int, ceiling : Int)
) -> LoadIntervals
  current is ((object > 0) and (version > 0)) and ((word? size) and (size >= 64))
  format is ((kind = 2) or (kind = 3)) and (word? entry)
  table is ((count > 0) and (count <= 1170)) and ((offset >= 0) and ((offset + (56 * count)) <= size))
  valid is (current and format) and (table and (envelope? (page, ceiling)))
  valid
    false then MissingLoadInput
    true then scan ((object, version, size, kind, entry, offset, count), (rows, page, ceiling))

pub load-intervals is fn (
  input : Optional (Int, Int, Int, Int, Int, Int, Int, List (Int, Int, Int, Int, Int, Int, Int)), limits : (Int, Int)
) -> LoadIntervals
  input
    None then MissingLoadInput
    Some data then inspect (data, limits)

# TK-LINUX-ELF-SPAN-001. A span summarizes the rows from load-intervals.
# Gaps between them carry no coverage. A matching first table byte and
# a complete file-backed table are distinct observations.
pub LoadSpan is Union
  MissingSpan
  SpanData : ((Int, Int, Int, Int, Int, Int, Int), Int, Int, Int, Int, Int, Boolean, Optional (Int, Boolean))

at-least is fn (minimum : Int, value : Int) -> Int
  value > minimum
    true then value
    false then minimum

first-page is fn (first : Int, low : Int) -> Int
  first < 0
    true then low
    false then first

# When two file intervals cover the first byte the later one supplies
# both the translation and the whole-table answer, even when shorter.
table-location is fn (
  (prior : Optional (Int, Boolean), position : Int, limit : Int),
  (offset : Int, stop : Int, start : Int)
) -> Optional (Int, Boolean)
  (offset <= position) and (position < stop)
    true then Some (start + (position - offset), limit <= stop)
    false then prior

extend-span is fn (
  (first : Int, last : Int, end : Int, largest : Int, found : Boolean, table : Optional (Int, Boolean), entry : Int, position : Int, limit : Int),
  (index : Int, flags : Int, offset : Int, stop : Int, start : Int, zero : Int, top : Int, low : Int, high : Int, alignment : Int)
) -> (Int, Int, Int, Int, Boolean, Optional (Int, Boolean), Int, Int, Int)
  inside is (start <= entry) and (entry < top)
  covered is found or (inside and ((flags % 2) = 1))
  location is table-location ((table, position, limit), (offset, stop, start))
  # Accepted intervals are ordered and share no pages. The last row
  # supplies both the highest page end and the exact memory end.
  (first-page (first, low), high, top, at-least (largest, alignment), covered, location, entry, position, limit)

span-result is fn (
  (info : (Int, Int, Int, Int, Int, Int, Int), page : Int),
  (first : Int, last : Int, end : Int, largest : Int, found : Boolean, table : Optional (Int, Boolean), entry : Int, position : Int, limit : Int)
) -> LoadSpan
  first < 0
    true then MissingSpan
    false then SpanData (info, page, first, last, end, largest, found, table)

summarize is fn (
  (object : Int, version : Int, size : Int, kind : Int, entry : Int, position : Int, count : Int),
  (page : Int, rows : List (Int, Int, Int, Int, Int, Int, Int, Int, Int, Int))
) -> LoadSpan
  absent : Optional (Int, Boolean) is None
  limit is position + (56 * count)
  initial is (-1, 0, 0, page, false, absent, entry, position, limit)
  result is rows fold initial { state, row } extend-span (state, row)
  span-result (((object, version, size, kind, entry, position, count), page), result)

checked-span is fn (
  (info : (Int, Int, Int, Int, Int, Int, Int), page : Int, rows : List (Int, Int, Int, Int, Int, Int, Int, Int, Int, Int))
) -> LoadSpan
  summarize (info, (page, rows))

pub load-span is fn (layout : LoadIntervals) -> LoadSpan
  layout
    CheckedLoads data then checked-span data
    otherwise MissingSpan

# TK-LINUX-ELF-PLACEMENT-001. A proposal names one file version and
# the first page in the final layout. It does not choose an address.
pub PlacementIssue is Enum (PositionReady, UnavailableLoads, DifferentFile, InvalidDomain, FixedPosition, PositionAlignment, PositionBounds, InvalidReservation, OccupiedPage)

pub FilePlacement is Union
  MissingPlacement
  RefusedPosition : PlacementIssue
  FilePages : ((Int, Int, Int, Int, Int, Int, Int), Int, Int, Optional Int, Optional (Int, Boolean), List (Int, Int, Int, Int, Int, Int, Int, Int, Int, Int))

shift-interval is fn (
  shift : Int, (index : Int, flags : Int, offset : Int, stop : Int, start : Int, zero : Int, end : Int, low : Int, high : Int, alignment : Int)
) -> (Int, Int, Int, Int, Int, Int, Int, Int, Int, Int)
  (index, flags, offset, stop, start + shift, zero + shift, end + shift, low + shift, high + shift, alignment)

shift-table is fn (shift : Int, (address : Int, complete : Boolean)) -> (Int, Boolean)
  (address + shift, complete)

shift-location is fn (shift : Int, table : Optional (Int, Boolean)) -> Optional (Int, Boolean)
  table
    None then table
    Some data then Some (shift-table (shift, data))

shift-entry is fn ((address : Int, shift : Int), covered : Boolean) -> Optional Int
  absent : Optional Int is None
  covered
    false then absent
    true then Some (address + shift)

shift-pages is fn (
  (info : (Int, Int, Int, Int, Int, Int, Int), page : Int, shift : Int, entry : Int, covered : Boolean, table : Optional (Int, Boolean)),
  rows : List (Int, Int, Int, Int, Int, Int, Int, Int, Int, Int)
) -> FilePlacement
  initial : List (Int, Int, Int, Int, Int, Int, Int, Int, Int, Int) is Empty
  placed is rows fold initial { pages, row } pages append (shift-interval (shift, row))
  observed is shift-entry ((entry, shift), covered)
  FilePages (info, page, shift, observed, shift-location (shift, table), placed)

placement-check is fn (prior : PlacementIssue, (bad : Boolean, reason : PlacementIssue)) -> PlacementIssue
  bad and (prior = PositionReady)
    true then reason
    false then prior

# page and alignment come from the checked sequence. The first page
# and the highest exclusive end bound all the translated intervals.
propose-position is fn (
  (object : Int, version : Int, size : Int, kind : Int, entry : Int, position : Int, count : Int),
  (page : Int, low : Int, high : Int, alignment : Int, covered : Boolean, table : Optional (Int, Boolean), rows : List (Int, Int, Int, Int, Int, Int, Int, Int, Int, Int), owner : Int, description : Int, first : Int, minimum : Int, ceiling : Int)
) -> FilePlacement
  info is (object, version, size, kind, entry, position, count)
  shift is first - low
  matches is (owner = object) and (description = version)
  domain is ((minimum >= 0) and (minimum < ceiling)) and (congruent? ((minimum, 0), page))
  fixed is (kind = 2) and (not (shift = 0))
  aligned is congruent? ((first, low), alignment)
  fits is (minimum <= first) and ((high + shift) <= ceiling)
  identity is placement-check (PositionReady, (not matches, DifferentFile))
  limits is placement-check (identity, (not domain, InvalidDomain))
  movement is placement-check (limits, (fixed, FixedPosition))
  boundary is placement-check (movement, (not aligned, PositionAlignment))
  decision is placement-check (boundary, (not fits, PositionBounds))
  decision
    PositionReady then shift-pages ((info, page, shift, entry, covered, table), rows)
    otherwise RefusedPosition decision

position-span is fn (
  (info : (Int, Int, Int, Int, Int, Int, Int), page : Int, low : Int, high : Int, end : Int, alignment : Int, covered : Boolean, table : Optional (Int, Boolean)),
  (rows : List (Int, Int, Int, Int, Int, Int, Int, Int, Int, Int), owner : Int, description : Int, first : Int, minimum : Int, ceiling : Int)
) -> FilePlacement
  propose-position (info, (page, low, high, alignment, covered, table, rows, owner, description, first, minimum, ceiling))

position-rows is fn (
  (info : (Int, Int, Int, Int, Int, Int, Int), page : Int, rows : List (Int, Int, Int, Int, Int, Int, Int, Int, Int, Int)),
  (owner : Int, description : Int, first : Int, minimum : Int, ceiling : Int)
) -> FilePlacement
  summary is summarize (info, (page, rows))
  summary
    MissingSpan then RefusedPosition UnavailableLoads
    SpanData data then position-span (data, (rows, owner, description, first, minimum, ceiling))

position-file is fn (
  (owner : Int, description : Int, first : Int), (input : Optional (Int, Int, Int, Int, Int, Int, Int, List (Int, Int, Int, Int, Int, Int, Int)), page : Int, minimum : Int, ceiling : Int)
) -> FilePlacement
  checked is load-intervals (input, (page, ceiling))
  checked
    MissingLoadInput then MissingPlacement
    CheckedLoads data then position-rows (data, (owner, description, first, minimum, ceiling))
    otherwise RefusedPosition UnavailableLoads

pub propose-pages is fn (
  input : Optional (Int, Int, Int, Int, Int, Int, Int, List (Int, Int, Int, Int, Int, Int, Int)), (offer : Optional (Int, Int, Int), page : Int, minimum : Int, ceiling : Int)
) -> FilePlacement
  offer
    None then MissingPlacement
    Some data then position-file (data, (input, page, minimum, ceiling))

# Only final pages matter for this check. Occupied intervals can be
# unsorted, repeated or overlapping. Invalid ranges fail the whole view.
reservation? is fn (
  (page : Int, minimum : Int, ceiling : Int), (low : Int, high : Int)
) -> Boolean
  inside is (minimum <= low) and ((low < high) and (high <= ceiling))
  inside and ((congruent? ((low, 0), page)) and (congruent? ((high, 0), page)))

free-pages? is fn (occupied : List (Int, Int), (low : Int, high : Int)) -> Boolean
  occupied fold true { free, (left, right) } free and ((right <= low) or (high <= left))

available? is fn (
  occupied : List (Int, Int),
  (index : Int, flags : Int, offset : Int, stop : Int, start : Int, zero : Int, end : Int, low : Int, high : Int, alignment : Int)
) -> Boolean
  free-pages? (occupied, (low, high))

check-reservations is fn (
  (rows : List (Int, Int, Int, Int, Int, Int, Int, Int, Int, Int), page : Int, minimum : Int, ceiling : Int),
  occupied : List (Int, Int)
) -> PlacementIssue
  valid is occupied fold true { ok, pair } ok and (reservation? ((page, minimum, ceiling), pair))
  free is rows fold true { ok, row } ok and (available? (occupied, row))
  ranges is placement-check (PositionReady, (not valid, InvalidReservation))
  placement-check (ranges, (not free, OccupiedPage))

placement-issue is fn (
  (info : (Int, Int, Int, Int, Int, Int, Int), page : Int, shift : Int, entry : Optional Int, table : Optional (Int, Boolean), rows : List (Int, Int, Int, Int, Int, Int, Int, Int, Int, Int)),
  (minimum : Int, ceiling : Int, occupied : List (Int, Int))
) -> PlacementIssue
  check-reservations ((rows, page, minimum, ceiling), occupied)

checked-position is fn (placement : FilePlacement, issue : PlacementIssue) -> FilePlacement
  issue
    PositionReady then placement
    otherwise RefusedPosition issue

pub place-file is fn (
  input : Optional (Int, Int, Int, Int, Int, Int, Int, List (Int, Int, Int, Int, Int, Int, Int)),
  (offer : Optional (Int, Int, Int), page : Int, minimum : Int, ceiling : Int, occupied : List (Int, Int))
) -> FilePlacement
  proposed is propose-pages (input, (offer, page, minimum, ceiling))
  proposed
    FilePages data then checked-position (proposed, placement-issue (data, (minimum, ceiling, occupied)))
    otherwise proposed

# TK-LINUX-ELF-PROGRAM-001. A direct selection expects one file and
# no second offer. Missing evidence for a pair never selects that case.
pub ProgramPlacement is Union
  InvalidFileOrder
  MainNotPlaced : FilePlacement
  InterpreterNotPlaced : FilePlacement
  DirectPages : FilePlacement
  PairedPages : (FilePlacement, FilePlacement)
  UnconfirmedSegments

description-id is fn ((object : Int, description : Int)) -> Int
  description

offered-file is fn ((object : Int, description : Int, first : Int)) -> (Int, Int)
  (object, description)

same-offer? is fn (expected : (Int, Int), offer : Optional (Int, Int, Int)) -> Boolean
  offer
    None then false
    Some data then expected = (offered-file data)

second-offer? is fn (
  (first : (Int, Int), second : (Int, Int), tail : List (Int, Int)),
  (peer : Optional (Int, Int, Int, Int, Int, Int, Int, List (Int, Int, Int, Int, Int, Int, Int)), offer : Optional (Int, Int, Int))
) -> Boolean
  distinct is not ((description-id first) = (description-id second))
  matches is (empty? tail) and (same-offer? (second, offer))
  peer
    None then false
    Some data then distinct and matches

only-main? is fn (peer : Optional (Int, Int, Int, Int, Int, Int, Int, List (Int, Int, Int, Int, Int, Int, Int)), offer : Optional (Int, Int, Int)) -> Boolean
  absent is no-proposal? offer
  peer
    None then absent
    Some data then false

no-proposal? is fn (offer : Optional (Int, Int, Int)) -> Boolean
  offer
    None then true
    Some data then false

after-first? is fn (
  (first : (Int, Int), rest : List (Int, Int), main : Optional (Int, Int, Int)),
  (peer : Optional (Int, Int, Int, Int, Int, Int, Int, List (Int, Int, Int, Int, Int, Int, Int)), offer : Optional (Int, Int, Int))
) -> Boolean
  selected is same-offer? (first, main)
  rest
    Empty then selected and (only-main? (peer, offer))
    Entry (second, tail) then selected and (second-offer? ((first, second, tail), (peer, offer)))

order-matches? is fn (
  order : List (Int, Int), (main : Optional (Int, Int, Int), peer : Optional (Int, Int, Int, Int, Int, Int, Int, List (Int, Int, Int, Int, Int, Int, Int)), offer : Optional (Int, Int, Int))
) -> Boolean
  order
    Empty then false
    Entry (first, rest) then after-first? ((first, rest, main), (peer, offer))

# Retain the gaps in the main image. Occupancy includes every complete
# load page and all ranges already held by other owners.
include-pages is fn (
  occupied : List (Int, Int),
  (info : (Int, Int, Int, Int, Int, Int, Int), page : Int, shift : Int, entry : Optional Int, table : Optional (Int, Boolean), rows : List (Int, Int, Int, Int, Int, Int, Int, Int, Int, Int))
) -> List (Int, Int)
  rows fold occupied { ranges, (index, flags, offset, stop, start, zero, end, low, high, alignment) } ranges append (low, high)

joined-pages is fn (first : FilePlacement, second : FilePlacement) -> ProgramPlacement
  second
    FilePages data then PairedPages (first, second)
    otherwise InterpreterNotPlaced second

place-interpreter is fn (
  first : FilePlacement, (peer : Optional (Int, Int, Int, Int, Int, Int, Int, List (Int, Int, Int, Int, Int, Int, Int)), offer : Optional (Int, Int, Int), page : Int, minimum : Int, ceiling : Int, occupied : List (Int, Int))
) -> ProgramPlacement
  peer
    None then DirectPages first
    Some data then joined-pages (first, place-file (peer, (offer, page, minimum, ceiling, occupied)))

after-main is fn (
  first : FilePlacement, (peer : Optional (Int, Int, Int, Int, Int, Int, Int, List (Int, Int, Int, Int, Int, Int, Int)), offer : Optional (Int, Int, Int), page : Int, minimum : Int, ceiling : Int, occupied : List (Int, Int))
) -> ProgramPlacement
  first
    FilePages data then place-interpreter (first, (peer, offer, page, minimum, ceiling, include-pages (occupied, data)))
    otherwise MainNotPlaced first

pub place-program is fn (
  (order : List (Int, Int), main : Optional (Int, Int, Int, Int, Int, Int, Int, List (Int, Int, Int, Int, Int, Int, Int)), peer : Optional (Int, Int, Int, Int, Int, Int, Int, List (Int, Int, Int, Int, Int, Int, Int))),
  (first : Optional (Int, Int, Int), second : Optional (Int, Int, Int), page : Int, minimum : Int, ceiling : Int, occupied : List (Int, Int))
) -> ProgramPlacement
  order-matches? (order, (first, peer, second))
    false then InvalidFileOrder
    true then after-main (place-file (main, (first, page, minimum, ceiling, occupied)), (peer, second, page, minimum, ceiling, occupied))

# TK-LINUX-ELF-PROGRAM-001. Observe page size, main entry, main table
# address and count, initial entry and interpreter displacement. The
# last value is signed here. No native word has been encoded.
no-startup is fn () -> Optional (Int, Int, Int, Int, Int, Int)
  absent : Optional (Int, Int, Int, Int, Int, Int) is None
  absent

table-count is fn ((object : Int, version : Int, size : Int, kind : Int, entry : Int, position : Int, count : Int)) -> Int
  count

startup-table is fn (
  (page : Int, main : Int, count : Int, initial : Int, base : Int), (address : Int, complete : Boolean)
) -> Optional (Int, Int, Int, Int, Int, Int)
  complete
    false then no-startup ()
    true then Some (page, main, address, count, initial, base)

main-table is fn (
  (page : Int, main : Int, count : Int, table : Optional (Int, Boolean)), (initial : Int, base : Int)
) -> Optional (Int, Int, Int, Int, Int, Int)
  table
    None then no-startup ()
    Some data then startup-table ((page, main, count, initial, base), data)

initial-entry is fn (
  (page : Int, main : Int, count : Int, table : Optional (Int, Boolean)), loader : Optional (Int, Int)
) -> Optional (Int, Int, Int, Int, Int, Int)
  loader
    None then main-table ((page, main, count, table), (main, 0))
    Some pair then main-table ((page, main, count, table), pair)

main-startup is fn (
  (info : (Int, Int, Int, Int, Int, Int, Int), page : Int, shift : Int, entry : Optional Int, table : Optional (Int, Boolean), rows : List (Int, Int, Int, Int, Int, Int, Int, Int, Int, Int)),
  loader : Optional (Int, Int)
) -> Optional (Int, Int, Int, Int, Int, Int)
  entry
    None then no-startup ()
    Some address then initial-entry ((page, address, table-count info, table), loader)

file-startup is fn (main : FilePlacement, loader : Optional (Int, Int)) -> Optional (Int, Int, Int, Int, Int, Int)
  main
    FilePages data then main-startup (data, loader)
    otherwise no-startup ()

interpreter-startup is fn (
  main : FilePlacement,
  (info : (Int, Int, Int, Int, Int, Int, Int), page : Int, shift : Int, entry : Optional Int, table : Optional (Int, Boolean), rows : List (Int, Int, Int, Int, Int, Int, Int, Int, Int, Int))
) -> Optional (Int, Int, Int, Int, Int, Int)
  entry
    None then no-startup ()
    Some address then file-startup (main, Some (address, shift))

pair-startup is fn ((main : FilePlacement, peer : FilePlacement)) -> Optional (Int, Int, Int, Int, Int, Int)
  peer
    FilePages data then interpreter-startup (main, data)
    otherwise no-startup ()

pub program-startup is fn (layout : ProgramPlacement) -> Optional (Int, Int, Int, Int, Int, Int)
  direct : Optional (Int, Int) is None
  layout
    DirectPages main then file-startup (main, direct)
    PairedPages data then pair-startup data
    otherwise no-startup ()

# TK-LINUX-ELF-AUXV-IMAGE-001. Match the accepted transaction to this
# exact placement before retaining the six observations for an image.
file-key is fn (
  (object : Int, description : Int, size : Int, kind : Int, entry : Int, position : Int, count : Int)
) -> (Int, Int, Int)
  (object, description, size)

add-key is fn (
  prior : List (Int, Int, Int),
  (info : (Int, Int, Int, Int, Int, Int, Int), page : Int, shift : Int, entry : Optional Int, table : Optional (Int, Boolean), rows : List (Int, Int, Int, Int, Int, Int, Int, Int, Int, Int))
) -> List (Int, Int, Int)
  prior append (file-key info)

placed-key is fn (prior : List (Int, Int, Int), file : FilePlacement) -> List (Int, Int, Int)
  file
    FilePages data then add-key (prior, data)
    otherwise prior

paired-keys is fn ((first : FilePlacement, second : FilePlacement)) -> List (Int, Int, Int)
  initial : List (Int, Int, Int) is Empty
  placed-key (placed-key (initial, first), second)

placement-keys is fn (layout : ProgramPlacement) -> List (Int, Int, Int)
  initial : List (Int, Int, Int) is Empty
  layout
    DirectPages file then placed-key (initial, file)
    PairedPages pair then paired-keys pair
    otherwise initial

no-image-startup is fn () -> Optional (Int, Int, Int, Int, Int, Int, Int, Int)
  missing : Optional (Int, Int, Int, Int, Int, Int, Int, Int) is None
  missing

running-file? is fn ((object : Int, size : Int), (file : Int, description : Int, length : Int)) -> Boolean
  (object = file) and (size = length)

running-main? is fn ((object : Int, size : Int), files : List (Int, Int, Int)) -> Boolean
  files
    Empty then false
    Entry (main, rest) then running-file? ((object, size), main)

associate-startup is fn (
  (life : Int, generation : Int),
  (page : Int, entry : Int, table : Int, count : Int, initial : Int, base : Int)
) -> Optional (Int, Int, Int, Int, Int, Int, Int, Int)
  Some (life, generation, page, entry, table, count, initial, base)

associate-if-known is fn ((life : Int, generation : Int), startup : Optional (Int, Int, Int, Int, Int, Int)) -> Optional (Int, Int, Int, Int, Int, Int, Int, Int)
  startup
    None then no-image-startup ()
    Some data then associate-startup ((life, generation), data)

accepted-startup is fn (
  (life : Int, generation : Int, pid : Int, tid : Int, object : Int, size : Int),
  (owner : Int, version : Int, files : List (Int, Int, Int), startup : Optional (Int, Int, Int, Int, Int, Int))
) -> Optional (Int, Int, Int, Int, Int, Int, Int, Int)
  current is ((life > 0) and (generation > 0)) and ((pid > 0) and (tid > 0))
  same is (life = owner) and (generation = version)
  (current and same) and (running-main? ((object, size), files))
    false then no-image-startup ()
    true then associate-if-known ((life, generation), startup)

check-image is fn (
  (owner : Int, version : Int),
  (files : List (Int, Int, Int), observed : List (Int, Int, Int), active : (Int, Int, Int, Int, Int, Int), startup : Optional (Int, Int, Int, Int, Int, Int))
) -> Optional (Int, Int, Int, Int, Int, Int, Int, Int)
  observed = files
    false then no-image-startup ()
    true then accepted-startup (active, (owner, version, files, startup))

match-image is fn (
  layout : ProgramPlacement, (active : (Int, Int, Int, Int, Int, Int), accepted : Optional (Int, Int), files : List (Int, Int, Int))
) -> Optional (Int, Int, Int, Int, Int, Int, Int, Int)
  accepted
    None then no-image-startup ()
    Some data then check-image (data, (files, placement-keys layout, active, program-startup layout))

pub image-startup is fn (
  layout : ProgramPlacement,
  receipt : Record (running : Optional (Int, Int, Int, Int, Int, Int), accepted : Optional (Int, Int), files : List (Int, Int, Int))
) -> Optional (Int, Int, Int, Int, Int, Int, Int, Int)
  receipt running
    None then no-image-startup ()
    Some active then match-image (layout, (active, receipt accepted, receipt files))

# TK-X64-EXEC-INPUT-001. A proposed image is not a running image.
# Bind the complete old observation, the selected main file and
# the ordered set of accepted descriptions to one fresh generation.
no-proposal is fn () -> Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, (Int, Int, Int, Int, Int, Int, Int, Int))
  absent : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, (Int, Int, Int, Int, Int, Int, Int, Int)) is None
  absent

with-proposed-startup is fn (
  (source : (Int, Int, Int, Int, Int, Int), object : Int, description : Int, size : Int),
  startup : Optional (Int, Int, Int, Int, Int, Int, Int, Int)
) -> Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, (Int, Int, Int, Int, Int, Int, Int, Int))
  startup
    None then no-proposal ()
    Some data then Some (source, object, description, size, data)

proposed-generation? is fn (
  (life : Int, generation : Int, pid : Int, thread : Int, object : Int, size : Int),
  (owner : Int, fresh : Int)
) -> Boolean
  current is ((life > 0) and (generation > 0)) and ((pid > 0) and (thread > 0))
  active is current and ((object > 0) and (size > 0))
  active and ((owner = life) and ((fresh > 0) and (not (fresh = generation))))

selected-main? is fn (target : (Int, Int, Int), files : List (Int, Int, Int)) -> Boolean
  files
    Empty then false
    Entry (main, rest) then main = target

bind-proposal is fn (
  (source : (Int, Int, Int, Int, Int, Int), object : Int, description : Int, size : Int),
  (layout : ProgramPlacement, current : (Int, Int, Int, Int, Int, Int), successor : (Int, Int), files : List (Int, Int, Int))
) -> Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, (Int, Int, Int, Int, Int, Int, Int, Int))
  same is (source = current) and (proposed-generation? (current, successor))
  main is selected-main? ((object, description, size), files)
  same and (main and (files = (placement-keys layout)))
    false then no-proposal ()
    true then with-proposed-startup ((source, object, description, size), associate-if-known (successor, program-startup layout))

with-source is fn (
  (layout : ProgramPlacement, choice : ((Int, Int, Int, Int, Int, Int), Int, Int, Int), files : List (Int, Int, Int), successor : (Int, Int)),
  running : Optional (Int, Int, Int, Int, Int, Int)
) -> Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, (Int, Int, Int, Int, Int, Int, Int, Int))
  running
    None then no-proposal ()
    Some current then bind-proposal (choice, (layout, current, successor, files))

with-successor is fn (
  (layout : ProgramPlacement, choice : ((Int, Int, Int, Int, Int, Int), Int, Int, Int), files : List (Int, Int, Int), running : Optional (Int, Int, Int, Int, Int, Int)),
  successor : Optional (Int, Int)
) -> Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, (Int, Int, Int, Int, Int, Int, Int, Int))
  successor
    None then no-proposal ()
    Some identity then with-source ((layout, choice, files, identity), running)

pub proposed-startup is fn (
  layout : ProgramPlacement,
  receipt : Record (selection : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int), running : Optional (Int, Int, Int, Int, Int, Int), successor : Optional (Int, Int), files : List (Int, Int, Int))
) -> Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, (Int, Int, Int, Int, Int, Int, Int, Int))
  receipt selection
    None then no-proposal ()
    Some choice then with-successor ((layout, choice, receipt files, receipt running), receipt successor)

# TK-DEC-577 and TK-DEC-588. Keep file coordinates and the original
# placed start together. No position here identifies a memory resource.
pub SegmentPlan is Union
  NoSegmentPlan
  PendingSegments : (ProgramPlacement, List (Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int, Int, Int)
  CompletedSegments : ProgramPlacement

segment-file is fn ((object : Int, description : Int, size : Int), page : Int) -> (Int, Int, Int)
  (object, description, page)

segment-row is fn (
  (object : Int, description : Int, page : Int),
  (index : Int, flags : Int, offset : Int, stop : Int, start : Int, zero : Int, end : Int, low : Int, high : Int, alignment : Int)
) -> (Int, Int, Int, Int, Int, Int, Int, Int, Int)
  (object, description, index, offset, stop - offset, end - start, start, page, flags)

append-segments is fn (
  prior : List (Int, Int, Int, Int, Int, Int, Int, Int, Int),
  (info : (Int, Int, Int, Int, Int, Int, Int), page : Int, shift : Int, entry : Optional Int, table : Optional (Int, Boolean), rows : List (Int, Int, Int, Int, Int, Int, Int, Int, Int, Int))
) -> List (Int, Int, Int, Int, Int, Int, Int, Int, Int)
  key is segment-file (file-key info, page)
  rows fold prior { result, row } result append (segment-row (key, row))

file-segments is fn (
  prior : List (Int, Int, Int, Int, Int, Int, Int, Int, Int), file : FilePlacement
) -> List (Int, Int, Int, Int, Int, Int, Int, Int, Int)
  file
    FilePages fields then append-segments (prior, fields)
    otherwise prior

paired-segments is fn (
  (main : FilePlacement, peer : FilePlacement)
) -> List (Int, Int, Int, Int, Int, Int, Int, Int, Int)
  initial : List (Int, Int, Int, Int, Int, Int, Int, Int, Int) is Empty
  file-segments (file-segments (initial, main), peer)

placed-segments is fn (layout : ProgramPlacement) -> List (Int, Int, Int, Int, Int, Int, Int, Int, Int)
  initial : List (Int, Int, Int, Int, Int, Int, Int, Int, Int) is Empty
  layout
    DirectPages main then file-segments (initial, main)
    PairedPages files then paired-segments files
    otherwise initial

pub segment-start is fn (
  layout : ProgramPlacement,
  (current : List (Int, Int, Int), first : Int, stop : Int, limit : Int)
) -> SegmentPlan
  same is (not (empty? current)) and (current = (placement-keys layout))
  bounds is (limit > 0) and ((first > 0) and (first < stop))
  same and bounds
    false then NoSegmentPlan
    true then PendingSegments (layout, placed-segments layout, 0, first, stop, limit)

# TK-DEC-627. Keep one entry per checked row, including zero-only
# rows. The storage owner needs the file span and the actual split
# rules, independently of the remaining memory bytes.
no-spans is fn () -> Optional (Int, Int, Int, Int, Int, List (Int, Int))
  absent : Optional (Int, Int, Int, Int, Int, List (Int, Int)) is None
  absent

file-spans is fn (
  (info : (Int, Int, Int, Int, Int, Int, Int), page : Int, shift : Int, entry : Optional Int, table : Optional (Int, Boolean), rows : List (Int, Int, Int, Int, Int, Int, Int, Int, Int, Int)),
  limit : Int
) -> Optional (Int, Int, Int, Int, Int, List (Int, Int))
  empty : List (Int, Int) is Empty
  spans is rows fold empty { prior, (index, flags, offset, stop, start, zero, end, low, high, alignment) } prior append (offset, stop - offset)
  stored-spans (file-key info, (page, limit, spans))

stored-spans is fn (
  (object : Int, id : Int, size : Int), (page : Int, limit : Int, spans : List (Int, Int))
) -> Optional (Int, Int, Int, Int, Int, List (Int, Int))
  Some (object, id, size, page, limit, spans)

placed-spans is fn (file : FilePlacement, limit : Int) -> Optional (Int, Int, Int, Int, Int, List (Int, Int))
  file
    FilePages fields then file-spans (fields, limit)
    otherwise no-spans ()

paired-spans is fn (
  (first : FilePlacement, second : FilePlacement), limit : Int
) -> Record (main : Optional (Int, Int, Int, Int, Int, List (Int, Int)), interpreter : Optional (Int, Int, Int, Int, Int, List (Int, Int)))
  (main is placed-spans (first, limit), interpreter is placed-spans (second, limit))

layout-spans is fn (
  layout : ProgramPlacement, limit : Int
) -> Record (main : Optional (Int, Int, Int, Int, Int, List (Int, Int)), interpreter : Optional (Int, Int, Int, Int, Int, List (Int, Int)))
  layout
    DirectPages file then (main is placed-spans (file, limit), interpreter is no-spans ())
    PairedPages pair then paired-spans (pair, limit)
    otherwise (main is no-spans (), interpreter is no-spans ())

initial-spans is fn (
  (layout : ProgramPlacement, rows : List (Int, Int, Int, Int, Int, Int, Int, Int, Int), used : Int, tag : Int, stop : Int, limit : Int),
  current : List (Int, Int, Int)
) -> Record (main : Optional (Int, Int, Int, Int, Int, List (Int, Int)), interpreter : Optional (Int, Int, Int, Int, Int, List (Int, Int)))
  original is (used = 0) and (held-rows? (layout, rows))
  original and (current = (placement-keys layout))
    false then (main is no-spans (), interpreter is no-spans ())
    true then layout-spans (layout, limit)

pub segment-file-spans is fn (
  plan : SegmentPlan, current : List (Int, Int, Int)
) -> Record (main : Optional (Int, Int, Int, Int, Int, List (Int, Int)), interpreter : Optional (Int, Int, Int, Int, Int, List (Int, Int)))
  plan
    PendingSegments fields then initial-spans (fields, current)
    otherwise (main is no-spans (), interpreter is no-spans ())

no-segment is fn () -> Record (part : Optional (Int, Int, Int, Int, Int, Int, Boolean), read : Optional (Int, Int, Int, Int, Int), destination : Optional (Int, Int, Int, Int))
  empty : Optional (Int, Int, Int, Int, Int, Int, Boolean) is None
  absent : Optional (Int, Int, Int, Int, Int) is None
  missing : Optional (Int, Int, Int, Int) is None
  (part is empty, read is absent, destination is missing)

smaller is fn (left : Int, limit : Int) -> Int
  left < limit
    true then left
    false then limit

segment-piece is fn (
  (object : Int, description : Int, index : Int, offset : Int, stored : Int, total : Int, start : Int, page : Int, flags : Int),
  (used : Int, tag : Int, limit : Int)
) -> Record (part : Optional (Int, Int, Int, Int, Int, Int, Boolean), read : Optional (Int, Int, Int, Int, Int), destination : Optional (Int, Int, Int, Int))
  absent : Optional (Int, Int, Int, Int, Int) is None
  position is start + used
  base is page-start (position, page)
  within is position - base
  available is smaller (page - within, limit)
  target is Some (base, page, within, flags)
  used < stored
    true then file-piece ((tag, object, description, index, used, offset, target), smaller (stored - used, available))
    false then (part is Some (tag, object, description, index, used, smaller (total - used, available), true), read is absent, destination is target)

file-piece is fn (
  (tag : Int, object : Int, description : Int, index : Int, used : Int, offset : Int, target : Optional (Int, Int, Int, Int)), count : Int
) -> Record (part : Optional (Int, Int, Int, Int, Int, Int, Boolean), read : Optional (Int, Int, Int, Int, Int), destination : Optional (Int, Int, Int, Int))
  (part is Some (tag, object, description, index, used, count, false), read is Some (tag, object, description, offset + used, count), destination is target)

segment-front is fn (
  rows : List (Int, Int, Int, Int, Int, Int, Int, Int, Int), request : (Int, Int, Int)
) -> Record (part : Optional (Int, Int, Int, Int, Int, Int, Boolean), read : Optional (Int, Int, Int, Int, Int), destination : Optional (Int, Int, Int, Int))
  rows
    Empty then no-segment ()
    Entry (row, rest) then segment-piece (row, request)

next-segment is fn (
  (layout : ProgramPlacement, rows : List (Int, Int, Int, Int, Int, Int, Int, Int, Int), used : Int, tag : Int, stop : Int, limit : Int),
  current : List (Int, Int, Int)
) -> Record (part : Optional (Int, Int, Int, Int, Int, Int, Boolean), read : Optional (Int, Int, Int, Int, Int), destination : Optional (Int, Int, Int, Int))
  ((placement-keys layout) = current) and (tag < stop)
    false then no-segment ()
    true then segment-front (rows, (used, tag, limit))

pub segment-next is fn (
  plan : SegmentPlan, current : List (Int, Int, Int)
) -> Record (part : Optional (Int, Int, Int, Int, Int, Int, Boolean), read : Optional (Int, Int, Int, Int, Int), destination : Optional (Int, Int, Int, Int))
  plan
    PendingSegments fields then next-segment (fields, current)
    otherwise no-segment ()

# TK-DEC-578. The independent observation is always required. The
# zero tail has neither a storage ticket nor a provider byte list.
no-source? is fn (ticket : Optional (Int, Int, Int, Int, Int), data : Optional List Int) -> Boolean
  missing is no-data? data
  ticket
    None then missing
    Some request then false

no-data? is fn (data : Optional List Int) -> Boolean
  data
    None then true
    Some bytes then false

segment-octets? is fn (data : List Int) -> Boolean
  data fold true { ok, byte } ok and ((byte >= 0) and (byte <= 255))

same-source? is fn (data : Optional List Int, observed : List Int) -> Boolean
  data
    None then false
    Some bytes then (segment-octets? observed) and (bytes = observed)

source-ticket? is fn (
  expected : (Int, Int, Int, Int, Int), ticket : Optional (Int, Int, Int, Int, Int)
) -> Boolean
  ticket
    None then false
    Some request then request = expected

segment-content? is fn (
  (read : Optional (Int, Int, Int, Int, Int), observed : List Int),
  (ticket : Optional (Int, Int, Int, Int, Int), bytes : Optional List Int)
) -> Boolean
  read
    None then (no-source? (ticket, bytes)) and (observed fold true { ok, byte } ok and (byte = 0))
    Some expected then (source-ticket? (expected, ticket)) and (same-source? (bytes, observed))

segment-count is fn (
  (tag : Int, object : Int, description : Int, index : Int, used : Int, count : Int, zero : Boolean)
) -> Int
  count

reported-count is fn (
  expected : (Int, Int, Int, Int, Int, Int, Boolean), part : Optional (Int, Int, Int, Int, Int, Int, Boolean)
) -> Int
  part
    None then 0
    Some fields then matching-count (expected, fields)

matching-count is fn (
  expected : (Int, Int, Int, Int, Int, Int, Boolean), part : (Int, Int, Int, Int, Int, Int, Boolean)
) -> Int
  part = expected
    false then 0
    true then segment-count part

segment-length is fn (
  (object : Int, description : Int, index : Int, offset : Int, stored : Int, total : Int, start : Int, page : Int, flags : Int)
) -> Int
  total

remaining-segments is fn (
  (layout : ProgramPlacement, rows : List (Int, Int, Int, Int, Int, Int, Int, Int, Int), used : Int, tag : Int, stop : Int, limit : Int)
) -> SegmentPlan
  empty? rows
    true then CompletedSegments layout
    false then pending-segments (layout, rows, used, tag, stop, limit)

pending-segments is fn (
  (layout : ProgramPlacement, rows : List (Int, Int, Int, Int, Int, Int, Int, Int, Int), used : Int, tag : Int, stop : Int, limit : Int)
) -> SegmentPlan
  tag < stop
    true then PendingSegments (layout, rows, used, tag, stop, limit)
    false then NoSegmentPlan

advance-segment is fn (
  (layout : ProgramPlacement, rows : List (Int, Int, Int, Int, Int, Int, Int, Int, Int), used : Int, tag : Int, stop : Int, limit : Int),
  count : Int
) -> SegmentPlan
  end is used + count
  rows
    Empty then NoSegmentPlan
    Entry (row, rest) then finish-piece ((layout, rows, end, tag + 1, stop, limit), (segment-length row, rest))

finish-piece is fn (
  (layout : ProgramPlacement, rows : List (Int, Int, Int, Int, Int, Int, Int, Int, Int), used : Int, tag : Int, stop : Int, limit : Int),
  (length : Int, rest : List (Int, Int, Int, Int, Int, Int, Int, Int, Int))
) -> SegmentPlan
  used = length
    true then remaining-segments (layout, rest, 0, tag, stop, limit)
    false then pending-segments (layout, rows, used, tag, stop, limit)

accept-segment is fn ((plan : SegmentPlan, count : Int), matches : Boolean) -> SegmentPlan
  matches
    false then NoSegmentPlan
    true then accept-piece (plan, count)

accept-piece is fn (plan : SegmentPlan, count : Int) -> SegmentPlan
  plan
    PendingSegments fields then advance-segment (fields, count)
    otherwise NoSegmentPlan

inspect-segment is fn (
  (plan : SegmentPlan, count : Int, read : Optional (Int, Int, Int, Int, Int)),
  (ticket : Optional (Int, Int, Int, Int, Int), bytes : Optional List Int, observed : List Int)
) -> SegmentPlan
  complete is (count > 0) and ((entry-count observed) = count)
  complete
    false then NoSegmentPlan
    true then accept-segment ((plan, count), segment-content? ((read, observed), (ticket, bytes)))

verify-segment is fn (
  (plan : SegmentPlan, request : Record (part : Optional (Int, Int, Int, Int, Int, Int, Boolean), read : Optional (Int, Int, Int, Int, Int), destination : Optional (Int, Int, Int, Int))),
  (observed : List Int, reply : Record (part : Optional (Int, Int, Int, Int, Int, Int, Boolean), ticket : Optional (Int, Int, Int, Int, Int), bytes : Optional List Int, observed : Optional List Int))
) -> SegmentPlan
  request part
    None then NoSegmentPlan
    Some fields then inspect-segment ((plan, reported-count (fields, reply part), request read), (reply ticket, reply bytes, observed))

pub segment-confirm is fn (
  (plan : SegmentPlan, current : List (Int, Int, Int)),
  reply : Record (part : Optional (Int, Int, Int, Int, Int, Int, Boolean), ticket : Optional (Int, Int, Int, Int, Int), bytes : Optional List Int, observed : Optional List Int)
) -> SegmentPlan
  reply observed
    None then NoSegmentPlan
    Some data then verify-segment ((plan, segment-next (plan, current)), (data, reply))

# TK-DEC-579. The same files may fit at different positions. Only
# the placement that supplied the rows can accompany completion.
current-placement is fn (layout : ProgramPlacement, current : List (Int, Int, Int)) -> ProgramPlacement
  (placement-keys layout) = current
    false then UnconfirmedSegments
    true then layout

pub segment-result is fn (plan : SegmentPlan, current : List (Int, Int, Int)) -> ProgramPlacement
  plan
    CompletedSegments layout then current-placement (layout, current)
    otherwise UnconfirmedSegments

pub segments-complete? is fn (plan : SegmentPlan, current : List (Int, Int, Int)) -> Boolean
  result is segment-result (plan, current)
  result
    DirectPages main then true
    PairedPages pair then true
    otherwise false

# TK-DEC-580. Reserve every page touched by the stack. Retain only
# the original usable window for the target's stack calculation.
pub ReservedProgram is Union
  NoReservedProgram
  ReservedPages : (ProgramPlacement, Int, Int)

free-stack is fn (
  (page : Int, minimum : Int, ceiling : Int, occupied : List (Int, Int)),
  pages : (Int, Int)
) -> Optional (Int, Int)
  missing : Optional (Int, Int) is None
  valid is occupied fold true { ok, pair } ok and (reservation? ((page, minimum, ceiling), pair))
  valid and (free-pages? (occupied, pages))
    false then missing
    true then Some pages

pub stack-reservation is fn (
  (page : Int, minimum : Int, ceiling : Int, occupied : List (Int, Int)),
  (low : Int, high : Int)
) -> Optional (Int, Int)
  missing : Optional (Int, Int) is None
  domain is (envelope? (page, ceiling)) and ((minimum >= 0) and (congruent? ((minimum, 0), page)))
  inside is ((minimum <= low) and (low > 0)) and ((low < high) and (high <= ceiling))
  domain and inside
    false then missing
    true then free-stack ((page, minimum, ceiling, occupied), (page-start (low, page), page-end (high, page)))

retain-reservation is fn (layout : ProgramPlacement, (files : List (Int, Int, Int), low : Int, high : Int)) -> ReservedProgram
  (not (empty? files)) and (files = (placement-keys layout))
    false then NoReservedProgram
    true then ReservedPages (layout, low, high)

pub reserve-program is fn (
  inputs : Record (order : List (Int, Int), main : Optional (Int, Int, Int, Int, Int, Int, Int, List (Int, Int, Int, Int, Int, Int, Int)), interpreter : Optional (Int, Int, Int, Int, Int, Int, Int, List (Int, Int, Int, Int, Int, Int, Int)), versions : List (Int, Int, Int)),
  offer : Record (main : Optional (Int, Int, Int), interpreter : Optional (Int, Int, Int), page : Int, minimum : Int, ceiling : Int, occupied : List (Int, Int), low : Int, high : Int)
) -> ReservedProgram
  domain is (offer page, offer minimum, offer ceiling, offer occupied)
  pages is stack-reservation (domain, (offer low, offer high))
  files is (inputs order, inputs main, inputs interpreter)
  keep is (inputs versions, offer low, offer high)
  pages
    None then NoReservedProgram
    Some stack then retain-reservation (place-program (files, (offer main, offer interpreter, offer page, offer minimum, offer ceiling, (offer occupied) append stack)), keep)

# TK-DEC-595. Count pieces with the same page and source boundaries
# as segment-next. No per-page or per-ticket list is constructed.
rounded-count is fn ((quotient : Int, remainder : Int)) -> Int
  remainder = 0
    true then quotient
    false then quotient + 1

units is fn (amount : Int, width : Int) -> Int
  width = 0
    true then 0
    false then rounded-count (amount /% width)

remaining-pieces is fn ((pages : Int, tail : Int), (width : Int, limit : Int)) -> Int
  (pages * (units (width, limit))) + (units (tail, limit))

source-pieces is fn ((start : Int, amount : Int), (width : Int, limit : Int)) -> Int
  first is smaller (amount, width - (start - (page-start (start, width))))
  width = 0
    true then 0
    false then (units (first, limit)) + (remaining-pieces ((amount - first) /% width, (width, limit)))

row-demand is fn (
  (pages : Int, reads : Int, zeros : Int, limit : Int),
  (object : Int, description : Int, index : Int, offset : Int, stored : Int, total : Int, start : Int, page : Int, flags : Int)
) -> (Int, Int, Int)
  count is units ((start - (page-start (start, page))) + total, page)
  file is source-pieces ((start, stored), (page, limit))
  tail is source-pieces ((start + stored, total - stored), (page, limit))
  (pages + count, reads + file, zeros + tail)

reserved-demand is fn (
  (layout : ProgramPlacement, low : Int, high : Int),
  (files : List (Int, Int, Int), limit : Int)
) -> Optional (Int, Int, Int)
  absent : Optional (Int, Int, Int) is None
  same is (not (empty? files)) and (files = (placement-keys layout))
  same and (limit > 0)
    false then absent
    true then Some (layout-demand (placed-segments layout, limit))

layout-demand is fn (rows : List (Int, Int, Int, Int, Int, Int, Int, Int, Int), limit : Int) -> (Int, Int, Int)
  rows fold (0, 0, 0) { (pages, reads, zeros), row } row-demand ((pages, reads, zeros, limit), row)

pub page-load-demand is fn (
  reserved : ReservedProgram, current : (List (Int, Int, Int), Int)
) -> Optional (Int, Int, Int)
  absent : Optional (Int, Int, Int) is None
  reserved
    NoReservedProgram then absent
    ReservedPages fields then reserved-demand (fields, current)

# TK-DEC-581. The immutable request stays with the reserved placement.
# Only a completed segment plan can supply the final startup fields.
pub LoadSession is Union
  NoLoadSession
  BoundLoad : (SegmentPlan, ((Int, Int, Int, Int, Int, Int), Int, Int, Int), (Int, Int), Int, Int, (List Int, List Int, List Int))

hold-load is fn (
  plan : SegmentPlan,
  (choice : ((Int, Int, Int, Int, Int, Int), Int, Int, Int), successor : (Int, Int), low : Int, high : Int, copy : (List Int, List Int, List Int))
) -> LoadSession
  plan
    NoSegmentPlan then NoLoadSession
    otherwise BoundLoad (plan, choice, successor, low, high, copy)

proposal-owner is fn (
  (life : Int, generation : Int, page : Int, main : Int, table : Int, count : Int, initial : Int, bias : Int)
) -> (Int, Int)
  (life, generation)

begin-pieces is fn (
  (source : (Int, Int, Int, Int, Int, Int), object : Int, description : Int, size : Int, facts : (Int, Int, Int, Int, Int, Int, Int, Int)),
  (layout : ProgramPlacement, low : Int, high : Int, copy : (List Int, List Int, List Int), files : List (Int, Int, Int), first : Int, stop : Int, limit : Int)
) -> LoadSession
  plan is segment-start (layout, (files, first, stop, limit))
  hold-load (plan, ((source, object, description, size), proposal-owner facts, low, high, copy))

begin-reserved is fn (
  (layout : ProgramPlacement, low : Int, high : Int),
  (request : Record (selection : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int), arguments : List Int, environment : List Int, filename : List Int), live : Record (running : Optional (Int, Int, Int, Int, Int, Int), successor : Optional (Int, Int), files : List (Int, Int, Int)), first : Int, stop : Int, limit : Int)
) -> LoadSession
  receipt is (selection is request selection, running is live running, successor is live successor, files is live files)
  copy is (request arguments, request environment, request filename)
  proposed-startup (layout, receipt)
    None then NoLoadSession
    Some fields then begin-pieces (fields, (layout, low, high, copy, live files, first, stop, limit))

pub load-begin is fn (
  (reserved : ReservedProgram, request : Record (selection : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int), arguments : List Int, environment : List Int, filename : List Int)),
  (live : Record (running : Optional (Int, Int, Int, Int, Int, Int), successor : Optional (Int, Int), files : List (Int, Int, Int)), first : Int, stop : Int, limit : Int)
) -> LoadSession
  reserved
    NoReservedProgram then NoLoadSession
    ReservedPages fields then begin-reserved (fields, (request, live, first, stop, limit))

same-source-image? is fn (
  (source : (Int, Int, Int, Int, Int, Int), object : Int, description : Int, size : Int),
  running : Optional (Int, Int, Int, Int, Int, Int)
) -> Boolean
  running
    None then false
    Some current then source = current

same-load? is fn (
  (choice : ((Int, Int, Int, Int, Int, Int), Int, Int, Int), owner : (Int, Int)),
  live : Record (running : Optional (Int, Int, Int, Int, Int, Int), successor : Optional (Int, Int), files : List (Int, Int, Int))
) -> Boolean
  live successor
    None then false
    Some fresh then (owner = fresh) and (same-source-image? (choice, live running))

load-piece is fn (
  (plan : SegmentPlan, choice : ((Int, Int, Int, Int, Int, Int), Int, Int, Int), owner : (Int, Int), low : Int, high : Int, copy : (List Int, List Int, List Int)),
  live : Record (running : Optional (Int, Int, Int, Int, Int, Int), successor : Optional (Int, Int), files : List (Int, Int, Int))
) -> Record (part : Optional (Int, Int, Int, Int, Int, Int, Boolean), read : Optional (Int, Int, Int, Int, Int), destination : Optional (Int, Int, Int, Int))
  same-load? ((choice, owner), live)
    false then no-segment ()
    true then segment-next (plan, live files)

pub load-next is fn (
  session : LoadSession, live : Record (running : Optional (Int, Int, Int, Int, Int, Int), successor : Optional (Int, Int), files : List (Int, Int, Int))
) -> Record (part : Optional (Int, Int, Int, Int, Int, Int, Boolean), read : Optional (Int, Int, Int, Int, Int), destination : Optional (Int, Int, Int, Int))
  session
    NoLoadSession then no-segment ()
    BoundLoad data then load-piece (data, live)

advance-load is fn (
  (plan : SegmentPlan, choice : ((Int, Int, Int, Int, Int, Int), Int, Int, Int), owner : (Int, Int), low : Int, high : Int, copy : (List Int, List Int, List Int)),
  (live : Record (running : Optional (Int, Int, Int, Int, Int, Int), successor : Optional (Int, Int), files : List (Int, Int, Int)), reply : Record (part : Optional (Int, Int, Int, Int, Int, Int, Boolean), ticket : Optional (Int, Int, Int, Int, Int), bytes : Optional List Int, observed : Optional List Int))
) -> LoadSession
  same-load? ((choice, owner), live)
    false then NoLoadSession
    true then hold-load (segment-confirm ((plan, live files), reply), (choice, owner, low, high, copy))

pub load-confirm is fn (
  (session : LoadSession, live : Record (running : Optional (Int, Int, Int, Int, Int, Int), successor : Optional (Int, Int), files : List (Int, Int, Int))),
  reply : Record (part : Optional (Int, Int, Int, Int, Int, Int, Boolean), ticket : Optional (Int, Int, Int, Int, Int), bytes : Optional List Int, observed : Optional List Int)
) -> LoadSession
  session
    NoLoadSession then NoLoadSession
    BoundLoad data then advance-load (data, (live, reply))

no-loaded-program is fn () -> Record (proposal : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, (Int, Int, Int, Int, Int, Int, Int, Int)), low : Int, high : Int, arguments : List Int, environment : List Int, filename : List Int)
  empty : List Int is Empty
  (proposal is no-proposal (), low is 0, high is 0, arguments is empty, environment is empty, filename is empty)

loaded-program is fn (
  (proposal : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, (Int, Int, Int, Int, Int, Int, Int, Int)), low : Int, high : Int),
  (args : List Int, env : List Int, name : List Int)
) -> Record (proposal : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, (Int, Int, Int, Int, Int, Int, Int, Int)), low : Int, high : Int, arguments : List Int, environment : List Int, filename : List Int)
  proposal
    None then no-loaded-program ()
    Some facts then (proposal is proposal, low is low, high is high, arguments is args, environment is env, filename is name)

finish-load is fn (
  (plan : SegmentPlan, choice : ((Int, Int, Int, Int, Int, Int), Int, Int, Int), owner : (Int, Int), low : Int, high : Int, copy : (List Int, List Int, List Int)),
  live : Record (running : Optional (Int, Int, Int, Int, Int, Int), successor : Optional (Int, Int), files : List (Int, Int, Int))
) -> Record (proposal : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, (Int, Int, Int, Int, Int, Int, Int, Int)), low : Int, high : Int, arguments : List Int, environment : List Int, filename : List Int)
  receipt is (selection is Some choice, running is live running, successor is live successor, files is live files)
  layout is segment-result (plan, live files)
  same-load? ((choice, owner), live)
    false then no-loaded-program ()
    true then loaded-program ((proposed-startup (layout, receipt), low, high), copy)

pub load-result is fn (
  session : LoadSession, live : Record (running : Optional (Int, Int, Int, Int, Int, Int), successor : Optional (Int, Int), files : List (Int, Int, Int))
) -> Record (proposal : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, (Int, Int, Int, Int, Int, Int, Int, Int)), low : Int, high : Int, arguments : List Int, environment : List Int, filename : List Int)
  session
    NoLoadSession then no-loaded-program ()
    BoundLoad data then finish-load (data, live)

# TK-DEC-587. Admit the placement and the copied request together.
pub load-program is fn (
  (inputs : Record (order : List (Int, Int), main : Optional (Int, Int, Int, Int, Int, Int, Int, List (Int, Int, Int, Int, Int, Int, Int)), interpreter : Optional (Int, Int, Int, Int, Int, Int, Int, List (Int, Int, Int, Int, Int, Int, Int)), versions : List (Int, Int, Int)), offer : Record (main : Optional (Int, Int, Int), interpreter : Optional (Int, Int, Int), page : Int, minimum : Int, ceiling : Int, occupied : List (Int, Int), low : Int, high : Int)),
  (request : Record (selection : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int), arguments : List Int, environment : List Int, filename : List Int), live : Record (running : Optional (Int, Int, Int, Int, Int, Int), successor : Optional (Int, Int), files : List (Int, Int, Int)), first : Int, stop : Int, limit : Int)
) -> LoadSession
  reserved is reserve-program (inputs, offer)
  load-begin ((reserved, request), (live, first, stop, limit))

# Retain the reader's answer until the independent staging receipt.
pub LoadTransfer is Union
  NoLoadTransfer
  StagingPiece : (LoadSession, Optional (Int, Int, Int, Int, Int), Optional List Int)

full-source? is fn (data : Optional List Int, count : Int) -> Boolean
  data
    None then false
    Some bytes then ((entry-count bytes) = count) and (segment-octets? bytes)

checked-source? is fn (
  (part : (Int, Int, Int, Int, Int, Int, Boolean), read : Optional (Int, Int, Int, Int, Int)),
  answer : Record (ticket : Optional (Int, Int, Int, Int, Int), bytes : Optional List Int)
) -> Boolean
  read
    None then no-source? (answer ticket, answer bytes)
    Some expected then (source-ticket? (expected, answer ticket)) and (full-source? (answer bytes, segment-count part))

stage-piece is fn (
  (session : LoadSession, answer : Record (ticket : Optional (Int, Int, Int, Int, Int), bytes : Optional List Int)), valid : Boolean
) -> LoadTransfer
  valid
    false then NoLoadTransfer
    true then StagingPiece (session, answer ticket, answer bytes)

pub load-stage is fn (
  (session : LoadSession, live : Record (running : Optional (Int, Int, Int, Int, Int, Int), successor : Optional (Int, Int), files : List (Int, Int, Int))),
  answer : Record (ticket : Optional (Int, Int, Int, Int, Int), bytes : Optional List Int)
) -> LoadTransfer
  request is load-next (session, live)
  request part
    None then NoLoadTransfer
    Some part then stage-piece ((session, answer), checked-source? ((part, request read), answer))

no-transfer is fn () -> Record (part : Optional (Int, Int, Int, Int, Int, Int, Boolean), bytes : Optional List Int, destination : Optional (Int, Int, Int, Int))
  missing : Optional (Int, Int, Int, Int, Int, Int, Boolean) is None
  absent : Optional List Int is None
  nowhere : Optional (Int, Int, Int, Int) is None
  (part is missing, bytes is absent, destination is nowhere)

current-transfer is fn (
  (session : LoadSession, ticket : Optional (Int, Int, Int, Int, Int), data : Optional List Int),
  live : Record (running : Optional (Int, Int, Int, Int, Int, Int), successor : Optional (Int, Int), files : List (Int, Int, Int))
) -> Record (part : Optional (Int, Int, Int, Int, Int, Int, Boolean), bytes : Optional List Int, destination : Optional (Int, Int, Int, Int))
  request is load-next (session, live)
  request part
    None then no-transfer ()
    Some fields then (part is Some fields, bytes is data, destination is request destination)

pub load-transfer is fn (
  transfer : LoadTransfer, live : Record (running : Optional (Int, Int, Int, Int, Int, Int), successor : Optional (Int, Int), files : List (Int, Int, Int))
) -> Record (part : Optional (Int, Int, Int, Int, Int, Int, Boolean), bytes : Optional List Int, destination : Optional (Int, Int, Int, Int))
  transfer
    NoLoadTransfer then no-transfer ()
    StagingPiece data then current-transfer (data, live)

receive-transfer is fn (
  (session : LoadSession, ticket : Optional (Int, Int, Int, Int, Int), data : Optional List Int),
  (live : Record (running : Optional (Int, Int, Int, Int, Int, Int), successor : Optional (Int, Int), files : List (Int, Int, Int)), receipt : Record (part : Optional (Int, Int, Int, Int, Int, Int, Boolean), observed : Optional List Int))
) -> LoadSession
  reply is (part is receipt part, ticket is ticket, bytes is data, observed is receipt observed)
  load-confirm ((session, live), reply)

pub load-receive is fn (
  (transfer : LoadTransfer, live : Record (running : Optional (Int, Int, Int, Int, Int, Int), successor : Optional (Int, Int), files : List (Int, Int, Int))),
  receipt : Record (part : Optional (Int, Int, Int, Int, Int, Int, Boolean), observed : Optional List Int)
) -> LoadSession
  transfer
    NoLoadTransfer then NoLoadSession
    StagingPiece data then receive-transfer (data, (live, receipt))

# TK-DEC-589. The previous confirmed page belongs to this session.
# Its key is the successor, the page's first ticket and the placed base.
pub PageLoad is Union
  NoPageLoad
  LoadingPages : (LoadSession, Optional ((Int, Int, Int, Int), List Int), Int)

pub PageChange is Union
  NoPageChange
  StagedPage : (LoadTransfer, (Int, Int, Int, Int), List Int)

retain-page is fn ((session : LoadSession, previous : Optional ((Int, Int, Int, Int), List Int), last : Int)) -> PageLoad
  session
    NoLoadSession then NoPageLoad
    otherwise LoadingPages (session, previous, last)

# TK-DEC-637. Retain the full sum until the exclusive stop is checked.
# Zero cannot be the end of a nonempty interval of positive tickets.
bounded-ticket-end is fn (end : Int, stop : Int) -> Int
  end <= stop
    true then end
    false then 0

positive-ticket-end is fn ((first : Int, pieces : Int, stop : Int)) -> Int
  (smaller (first, pieces)) > 0
    false then 0
    true then bounded-ticket-end (first + pieces, stop)

piece-ticket-end is fn ((first : Int, reads : Int, zeros : Int, stop : Int)) -> Int
  (smaller (reads, zeros)) >= 0
    false then 0
    true then positive-ticket-end (first, reads + zeros, stop)

pub page-tickets-fit? is fn ((first : Int, reads : Int, zeros : Int, stop : Int)) -> Boolean
  (piece-ticket-end (first, reads, zeros, stop)) > 0

# TK-DEC-596. Admit the entire construction before starting a read.
# Confine the session to precisely the tickets in the calculation.
page-ticket-end is fn (
  (pages : Int, reads : Int, zeros : Int), (first : Int, stop : Int)
) -> Int
  pages > 0
    false then 0
    true then piece-ticket-end (first, reads, zeros, stop)

page-ticket-limit is fn (
  demand : Optional (Int, Int, Int), grant : (Int, Int)
) -> Int
  demand
    None then 0
    Some counts then page-ticket-end (counts, grant)

start-page-load is fn (
  (reserved : ReservedProgram, request : Record (selection : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int), arguments : List Int, environment : List Int, filename : List Int)),
  (live : Record (running : Optional (Int, Int, Int, Int, Int, Int), successor : Optional (Int, Int), files : List (Int, Int, Int)), first : Int, bound : Int, limit : Int)
) -> PageLoad
  absent : Optional ((Int, Int, Int, Int), List Int) is None
  bound = 0
    true then NoPageLoad
    false then retain-page (load-begin ((reserved, request), (live, first, bound, limit)), absent, 0)

pub page-load-begin is fn (
  (reserved : ReservedProgram, request : Record (selection : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int), arguments : List Int, environment : List Int, filename : List Int)),
  (live : Record (running : Optional (Int, Int, Int, Int, Int, Int), successor : Optional (Int, Int), files : List (Int, Int, Int)), first : Int, stop : Int, limit : Int)
) -> PageLoad
  demand is page-load-demand (reserved, (live files, limit))
  bound is page-ticket-limit (demand, (first, stop))
  start-page-load ((reserved, request), (live, first, bound, limit))

page-session is fn ((session : LoadSession, previous : Optional ((Int, Int, Int, Int), List Int), last : Int)) -> LoadSession
  session

current-session is fn (pages : PageLoad) -> LoadSession
  pages
    NoPageLoad then NoLoadSession
    LoadingPages fields then page-session fields

# TK-DEC-629. Keep storage sizing on the admitted plan. A later
# page or a stale owner cannot start a second grant calculation.
first-page? is fn (
  previous : Optional ((Int, Int, Int, Int), List Int), last : Int
) -> Boolean
  previous
    Some prior then false
    None then last = 0

initial-page-session is fn (
  (session : LoadSession, previous : Optional ((Int, Int, Int, Int), List Int), last : Int)
) -> LoadSession
  first-page? (previous, last)
    false then NoLoadSession
    true then session

unstarted-session is fn (pages : PageLoad) -> LoadSession
  pages
    NoPageLoad then NoLoadSession
    LoadingPages fields then initial-page-session fields

owned-segment-plan is fn (
  (plan : SegmentPlan, choice : ((Int, Int, Int, Int, Int, Int), Int, Int, Int), owner : (Int, Int), low : Int, high : Int, copy : (List Int, List Int, List Int)),
  live : Record (running : Optional (Int, Int, Int, Int, Int, Int), successor : Optional (Int, Int), files : List (Int, Int, Int))
) -> SegmentPlan
  same-load? ((choice, owner), live)
    false then NoSegmentPlan
    true then plan

pub page-load-file-spans is fn (
  pages : PageLoad, live : Record (running : Optional (Int, Int, Int, Int, Int, Int), successor : Optional (Int, Int), files : List (Int, Int, Int))
) -> Record (main : Optional (Int, Int, Int, Int, Int, List (Int, Int)), interpreter : Optional (Int, Int, Int, Int, Int, List (Int, Int)))
  unstarted-session pages
    NoLoadSession then (main is no-spans (), interpreter is no-spans ())
    BoundLoad data then segment-file-spans (owned-segment-plan (data, live), live files)

pub page-load-next is fn (
  pages : PageLoad, live : Record (running : Optional (Int, Int, Int, Int, Int, Int), successor : Optional (Int, Int), files : List (Int, Int, Int))
) -> Record (part : Optional (Int, Int, Int, Int, Int, Int, Boolean), read : Optional (Int, Int, Int, Int, Int), destination : Optional (Int, Int, Int, Int))
  load-next (current-session pages, live)

piece-ticket is fn ((tag : Int, object : Int, description : Int, index : Int, used : Int, count : Int, zero : Boolean)) -> Int
  tag

page-key is fn ((life : Int, generation : Int), (tag : Int, base : Int)) -> (Int, Int, Int, Int)
  (life, generation, tag, base)

page-base is fn ((life : Int, generation : Int, tag : Int, base : Int)) -> Int
  base

fresh-page? is fn (
  expected : (Int, Int, Int, Int), (key : (Int, Int, Int, Int), data : List Int)
) -> Boolean
  (key = expected) and (data fold true { ok, byte } ok and (byte = 0))

continued-page? is fn (
  (key : (Int, Int, Int, Int), data : List Int),
  (expected : (Int, Int, Int, Int), current : ((Int, Int, Int, Int), List Int))
) -> Boolean
  (page-base key) = (page-base expected)
    true then current = (key, data)
    false then fresh-page? (expected, current)

matches-page? is fn (
  previous : Optional ((Int, Int, Int, Int), List Int),
  (expected : (Int, Int, Int, Int), current : ((Int, Int, Int, Int), List Int))
) -> Boolean
  previous
    None then fresh-page? (expected, current)
    Some fields then continued-page? (fields, (expected, current))

replace-piece is fn (
  (data : List Int, start : Int, stop : Int, width : Int), source : Optional List Int
) -> List Int
  source
    None then data
    Some bytes then ((data select-index (0 .. start)) concat bytes) concat (data select-index (stop .. width))

build-page is fn (
  (transfer : LoadTransfer, key : (Int, Int, Int, Int), data : List Int, source : Optional List Int),
  (start : Int, count : Int, width : Int, accepted : Boolean)
) -> PageChange
  stop is start + count
  inside is (start >= 0) and ((count > 0) and (stop <= width))
  accepted and (inside and ((entry-count data) = width))
    false then NoPageChange
    true then StagedPage (transfer, key, replace-piece ((data, start, stop, width), source))

check-page is fn (
  (base : Int, width : Int, start : Int, flags : Int),
  (transfer : LoadTransfer, previous : Optional ((Int, Int, Int, Int), List Int), key : (Int, Int, Int, Int), data : List Int, source : Optional List Int, owner : (Int, Int), part : (Int, Int, Int, Int, Int, Int, Boolean))
) -> PageChange
  expected is page-key (owner, (piece-ticket part, base))
  matches is matches-page? (previous, (expected, (key, data)))
  build-page ((transfer, key, data, source), (start, segment-count part, width, matches))

place-piece is fn (
  (transfer : LoadTransfer, previous : Optional ((Int, Int, Int, Int), List Int), key : (Int, Int, Int, Int), data : List Int, owner : (Int, Int), part : (Int, Int, Int, Int, Int, Int, Boolean)),
  (source : Optional List Int, destination : Optional (Int, Int, Int, Int))
) -> PageChange
  destination
    None then NoPageChange
    Some fields then check-page (fields, (transfer, previous, key, data, source, owner, part))

stage-page is fn (
  (key : (Int, Int, Int, Int), data : List Int),
  (transfer : LoadTransfer, previous : Optional ((Int, Int, Int, Int), List Int), owner : (Int, Int), live : Record (running : Optional (Int, Int, Int, Int, Int, Int), successor : Optional (Int, Int), files : List (Int, Int, Int)))
) -> PageChange
  piece is load-transfer (transfer, live)
  piece part
    None then NoPageChange
    Some fields then place-piece ((transfer, previous, key, data, owner, fields), (piece bytes, piece destination))

prepare-page is fn (
  (session : LoadSession, previous : Optional ((Int, Int, Int, Int), List Int), last : Int),
  (live : Record (running : Optional (Int, Int, Int, Int, Int, Int), successor : Optional (Int, Int), files : List (Int, Int, Int)), answer : Record (ticket : Optional (Int, Int, Int, Int, Int), bytes : Optional List Int), current : ((Int, Int, Int, Int), List Int))
) -> PageChange
  live successor
    None then NoPageChange
    Some owner then stage-page (current, (load-stage ((session, live), answer), previous, owner, live))

pub page-load-stage is fn (
  (pages : PageLoad, live : Record (running : Optional (Int, Int, Int, Int, Int, Int), successor : Optional (Int, Int), files : List (Int, Int, Int))),
  (answer : Record (ticket : Optional (Int, Int, Int, Int, Int), bytes : Optional List Int), current : ((Int, Int, Int, Int), List Int))
) -> PageChange
  pages
    NoPageLoad then NoPageChange
    LoadingPages fields then prepare-page (fields, (live, answer, current))

no-page-offer is fn () -> Optional ((Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int, Boolean), (Int, Int, Int, Int), List Int)
  absent : Optional ((Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int, Boolean), (Int, Int, Int, Int), List Int) is None
  absent

offer-destination is fn (
  (key : (Int, Int, Int, Int), part : (Int, Int, Int, Int, Int, Int, Boolean), data : List Int),
  destination : Optional (Int, Int, Int, Int)
) -> Optional ((Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int, Boolean), (Int, Int, Int, Int), List Int)
  destination
    None then no-page-offer ()
    Some fields then Some (key, part, fields, data)

offer-page is fn (
  (transfer : LoadTransfer, key : (Int, Int, Int, Int), data : List Int),
  live : Record (running : Optional (Int, Int, Int, Int, Int, Int), successor : Optional (Int, Int), files : List (Int, Int, Int))
) -> Optional ((Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int, Boolean), (Int, Int, Int, Int), List Int)
  piece is load-transfer (transfer, live)
  piece part
    None then no-page-offer ()
    Some fields then offer-destination ((key, fields, data), piece destination)

pub page-load-offer is fn (
  change : PageChange, live : Record (running : Optional (Int, Int, Int, Int, Int, Int), successor : Optional (Int, Int), files : List (Int, Int, Int))
) -> Optional ((Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int, Boolean), (Int, Int, Int, Int), List Int)
  change
    NoPageChange then no-page-offer ()
    StagedPage fields then offer-page (fields, live)

page-piece is fn ((base : Int, width : Int, start : Int, flags : Int), (data : List Int, count : Int)) -> List Int
  data select-index (start .. (start + count))

receive-page is fn (
  (transfer : LoadTransfer, live : Record (running : Optional (Int, Int, Int, Int, Int, Int), successor : Optional (Int, Int), files : List (Int, Int, Int))),
  (key : (Int, Int, Int, Int), part : (Int, Int, Int, Int, Int, Int, Boolean), destination : (Int, Int, Int, Int), data : List Int)
) -> PageLoad
  observed is page-piece (destination, (data, segment-count part))
  next is load-receive ((transfer, live), (part is Some part, observed is Some observed))
  retain-page (next, Some (key, data), piece-ticket part)

matching-page? is fn (
  expected : Optional ((Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int, Boolean), (Int, Int, Int, Int), List Int),
  observed : ((Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int, Boolean), (Int, Int, Int, Int), List Int)
) -> Boolean
  expected
    None then false
    Some fields then fields = observed

confirm-page is fn (
  (transfer : LoadTransfer, key : (Int, Int, Int, Int), data : List Int),
  (live : Record (running : Optional (Int, Int, Int, Int, Int, Int), successor : Optional (Int, Int), files : List (Int, Int, Int)), observed : ((Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int, Boolean), (Int, Int, Int, Int), List Int))
) -> PageLoad
  matching-page? (offer-page ((transfer, key, data), live), observed)
    false then NoPageLoad
    true then receive-page ((transfer, live), observed)

confirmed-change is fn (
  (change : PageChange, live : Record (running : Optional (Int, Int, Int, Int, Int, Int), successor : Optional (Int, Int), files : List (Int, Int, Int))),
  observed : ((Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int, Boolean), (Int, Int, Int, Int), List Int)
) -> PageLoad
  change
    NoPageChange then NoPageLoad
    StagedPage fields then confirm-page (fields, (live, observed))

pub page-load-confirm is fn (
  (change : PageChange, live : Record (running : Optional (Int, Int, Int, Int, Int, Int), successor : Optional (Int, Int), files : List (Int, Int, Int))),
  receipt : Optional ((Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int, Boolean), (Int, Int, Int, Int), List Int)
) -> PageLoad
  receipt
    None then NoPageLoad
    Some observed then confirmed-change ((change, live), observed)

pub page-load-result is fn (
  pages : PageLoad, live : Record (running : Optional (Int, Int, Int, Int, Int, Int), successor : Optional (Int, Int), files : List (Int, Int, Int))
) -> Record (proposal : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, (Int, Int, Int, Int, Int, Int, Int, Int)), low : Int, high : Int, arguments : List Int, environment : List Int, filename : List Int)
  load-result (current-session pages, live)

# TK-DEC-590. The owner checks actual storage. Compare its independent
# report with the retained plan, including rows on earlier pages.
match-held-row is fn (
  (remaining : List (Int, Int, Int, Int, Int, Int, Int, Int, Int), valid : Boolean),
  expected : (Int, Int, Int, Int, Int, Int, Int, Int, Int)
) -> (List (Int, Int, Int, Int, Int, Int, Int, Int, Int), Boolean)
  remaining
    Empty then (remaining, false)
    Entry (row, rest) then (rest, valid and (row = expected))

all-held? is fn ((remaining : List (Int, Int, Int, Int, Int, Int, Int, Int, Int), valid : Boolean)) -> Boolean
  valid and (empty? remaining)

pub same-image-rows? is fn (
  expected : List (Int, Int, Int, Int, Int, Int, Int, Int, Int),
  rows : List (Int, Int, Int, Int, Int, Int, Int, Int, Int)
) -> Boolean
  start is (rows, true)
  result is expected fold start { state, row } match-held-row (state, row)
  all-held? result

held-rows? is fn (layout : ProgramPlacement, rows : List (Int, Int, Int, Int, Int, Int, Int, Int, Int)) -> Boolean
  same-image-rows? (placed-segments layout, rows)

held-layout? is fn (
  (plan : SegmentPlan, choice : ((Int, Int, Int, Int, Int, Int), Int, Int, Int), owner : (Int, Int), low : Int, high : Int, copy : (List Int, List Int, List Int)),
  (window : (Int, Int), rows : List (Int, Int, Int, Int, Int, Int, Int, Int, Int))
) -> Boolean
  plan
    CompletedSegments layout then (window = (low, high)) and (held-rows? (layout, rows))
    otherwise false

held-session? is fn (
  session : LoadSession,
  (window : (Int, Int), rows : List (Int, Int, Int, Int, Int, Int, Int, Int, Int))
) -> Boolean
  session
    NoLoadSession then false
    BoundLoad fields then held-layout? (fields, (window, rows))

last-page? is fn ((key : (Int, Int, Int, Int), data : List Int), reported : (Int, Int, Int, Int)) -> Boolean
  key = reported

held-pages? is fn (
  (session : LoadSession, previous : Optional ((Int, Int, Int, Int), List Int), last : Int),
  (key : (Int, Int, Int, Int), ticket : Int, window : (Int, Int), rows : List (Int, Int, Int, Int, Int, Int, Int, Int, Int))
) -> Boolean
  previous
    None then false
    Some fields then ((last = ticket) and (last-page? (fields, key))) and (held-session? (session, (window, rows)))

reported-pages? is fn (
  (pages : PageLoad, rows : List (Int, Int, Int, Int, Int, Int, Int, Int, Int)),
  (key : (Int, Int, Int, Int), ticket : Int, low : Int, high : Int)
) -> Boolean
  pages
    NoPageLoad then false
    LoadingPages fields then held-pages? (fields, (key, ticket, (low, high), rows))

current-pages? is fn (
  pages : PageLoad,
  report : Record (receipt : Optional ((Int, Int, Int, Int), Int, Int, Int), rows : List (Int, Int, Int, Int, Int, Int, Int, Int, Int))
) -> Boolean
  report receipt
    None then false
    Some observed then reported-pages? ((pages, report rows), observed)

pub page-load-handoff is fn (
  (pages : PageLoad, live : Record (running : Optional (Int, Int, Int, Int, Int, Int), successor : Optional (Int, Int), files : List (Int, Int, Int))),
  report : Record (receipt : Optional ((Int, Int, Int, Int), Int, Int, Int), rows : List (Int, Int, Int, Int, Int, Int, Int, Int, Int))
) -> Record (proposal : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, (Int, Int, Int, Int, Int, Int, Int, Int)), low : Int, high : Int, arguments : List Int, environment : List Int, filename : List Int)
  current-pages? (pages, report)
    false then no-loaded-program ()
    true then page-load-result (pages, live)

# TK-DEC-632. The builder owns the current page. The image owner
# retains exactly one final observation for each earlier page.
# TK-DEC-635. Keep (file pages, next ticket after all pieces,
# exclusive ticket limit, remaining slots) throughout construction.
pub PrivateImage is Union
  NoPrivateImage
  BuildingImage : (PageLoad, (Int, Int, Int, Int), List ((Int, Int, Int, Int), Int, List Int))
  UpdatingImage : (PageChange, (Int, Int, Int, Int), List ((Int, Int, Int, Int), Int, List Int), List Int)

keep-image is fn (
  pages : PageLoad, (budget : (Int, Int, Int, Int), prior : List ((Int, Int, Int, Int), Int, List Int))
) -> PrivateImage
  pages
    NoPageLoad then NoPrivateImage
    LoadingPages fields then BuildingImage (pages, budget, prior)

image-capacity is fn ((count : Int, reads : Int, zeros : Int), slots : Int) -> Int
  count <= slots
    true then count
    false then 0

pub private-image-begin is fn (
  (reserved : ReservedProgram, request : Record (selection : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int), arguments : List Int, environment : List Int, filename : List Int)),
  (live : Record (running : Optional (Int, Int, Int, Int, Int, Int), successor : Optional (Int, Int), files : List (Int, Int, Int)), first : Int, stop : Int, limit : Int, slots : Int)
) -> PrivateImage
  demand is page-load-demand (reserved, (live files, limit))
  bound is page-ticket-limit (demand, (first, stop))
  demand
    None then NoPrivateImage
    Some counts then start-image ((reserved, request), (live, first, bound, limit, image-capacity (counts, slots), stop, slots))

start-image is fn (
  (reserved : ReservedProgram, request : Record (selection : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int), arguments : List Int, environment : List Int, filename : List Int)),
  (live : Record (running : Optional (Int, Int, Int, Int, Int, Int), successor : Optional (Int, Int), files : List (Int, Int, Int)), first : Int, bound : Int, limit : Int, count : Int, stop : Int, slots : Int)
) -> PrivateImage
  empty : List ((Int, Int, Int, Int), Int, List Int) is Empty
  budget is (count, bound, stop, slots - count)
  count > 0
    false then NoPrivateImage
    true then keep-image (start-page-load ((reserved, request), (live, first, bound, limit)), (budget, empty))

image-builder is fn ((pages : PageLoad, budget : (Int, Int, Int, Int), prior : List ((Int, Int, Int, Int), Int, List Int))) -> PageLoad
  pages

image-pages is fn (image : PrivateImage) -> PageLoad
  image
    BuildingImage fields then image-builder fields
    otherwise NoPageLoad

pub private-image-file-spans is fn (
  image : PrivateImage, live : Record (running : Optional (Int, Int, Int, Int, Int, Int), successor : Optional (Int, Int), files : List (Int, Int, Int))
) -> Record (main : Optional (Int, Int, Int, Int, Int, List (Int, Int)), interpreter : Optional (Int, Int, Int, Int, Int, List (Int, Int)))
  page-load-file-spans (image-pages image, live)

pub private-image-next is fn (
  image : PrivateImage, live : Record (running : Optional (Int, Int, Int, Int, Int, Int), successor : Optional (Int, Int), files : List (Int, Int, Int))
) -> Record (part : Optional (Int, Int, Int, Int, Int, Int, Boolean), read : Optional (Int, Int, Int, Int, Int), destination : Optional (Int, Int, Int, Int))
  page-load-next (image-pages image, live)

close-page is fn (
  (key : (Int, Int, Int, Int), data : List Int),
  (prior : List ((Int, Int, Int, Int), Int, List Int), last : Int, next : (Int, Int, Int, Int))
) -> List ((Int, Int, Int, Int), Int, List Int)
  key = next
    true then prior
    false then prior append (key, last, data)

closed-pages is fn (
  (session : LoadSession, previous : Optional ((Int, Int, Int, Int), List Int), last : Int),
  (prior : List ((Int, Int, Int, Int), Int, List Int), next : (Int, Int, Int, Int))
) -> List ((Int, Int, Int, Int), Int, List Int)
  previous
    None then prior
    Some fields then close-page (fields, (prior, last, next))

stage-image is fn (
  (pages : PageLoad, budget : (Int, Int, Int, Int), prior : List ((Int, Int, Int, Int), Int, List Int)),
  (live : Record (running : Optional (Int, Int, Int, Int, Int, Int), successor : Optional (Int, Int), files : List (Int, Int, Int)), answer : Record (ticket : Optional (Int, Int, Int, Int, Int), bytes : Optional List Int), current : ((Int, Int, Int, Int), List Int))
) -> PrivateImage
  change is page-load-stage ((pages, live), (answer, current))
  change
    NoPageChange then NoPrivateImage
    StagedPage fields then retain-change ((pages, budget, prior, change), current)

retain-change is fn (
  (pages : PageLoad, budget : (Int, Int, Int, Int), prior : List ((Int, Int, Int, Int), Int, List Int), change : PageChange),
  (key : (Int, Int, Int, Int), before : List Int)
) -> PrivateImage
  pages
    NoPageLoad then NoPrivateImage
    LoadingPages fields then UpdatingImage (change, budget, closed-pages (fields, (prior, key)), before)

pub private-image-stage is fn (
  (image : PrivateImage, live : Record (running : Optional (Int, Int, Int, Int, Int, Int), successor : Optional (Int, Int), files : List (Int, Int, Int))),
  (answer : Record (ticket : Optional (Int, Int, Int, Int, Int), bytes : Optional List Int), current : ((Int, Int, Int, Int), List Int))
) -> PrivateImage
  image
    BuildingImage fields then stage-image (fields, (live, answer, current))
    otherwise NoPrivateImage

image-change is fn ((change : PageChange, budget : (Int, Int, Int, Int), prior : List ((Int, Int, Int, Int), Int, List Int), before : List Int)) -> PageChange
  change

pub private-image-offer is fn (image : PrivateImage, live : Record (running : Optional (Int, Int, Int, Int, Int, Int), successor : Optional (Int, Int), files : List (Int, Int, Int))) -> Optional ((Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int, Boolean), (Int, Int, Int, Int), List Int)
  image
    UpdatingImage fields then page-load-offer (image-change fields, live)
    otherwise no-page-offer ()

# TK-DEC-647. Prior contains exactly the pages closed before this
# change. The first page keeps its own key across all its pieces.
offered-slot is fn (
  prior : List ((Int, Int, Int, Int), Int, List Int),
  (transfer : LoadTransfer, key : (Int, Int, Int, Int), bytes : List Int)
) -> Optional (Int, Int, Int, Int)
  empty? prior
    true then storage-key (key, 0)
    false then file-storage prior

current-slot is fn (
  (change : PageChange, budget : (Int, Int, Int, Int), prior : List ((Int, Int, Int, Int), Int, List Int), before : List Int)
) -> Optional (Int, Int, Int, Int)
  absent : Optional (Int, Int, Int, Int) is None
  change
    NoPageChange then absent
    StagedPage fields then offered-slot (prior, fields)

pub private-image-slot is fn (
  image : PrivateImage, live : Record (running : Optional (Int, Int, Int, Int, Int, Int), successor : Optional (Int, Int), files : List (Int, Int, Int))
) -> Optional (Int, Int, Int, Int)
  absent : Optional (Int, Int, Int, Int) is None
  private-image-offer (image, live)
    None then absent
    Some offer then image-slot image

image-slot is fn (image : PrivateImage) -> Optional (Int, Int, Int, Int)
  absent : Optional (Int, Int, Int, Int) is None
  image
    UpdatingImage fields then current-slot fields
    otherwise absent

# TK-DEC-649. Pack the old and new bytes together. Empty old input is
# reserved for a page already checked to be entirely zero at staging.
no-slot-words is fn () -> (Optional (Int, Int, Int, Int, Int, Int, Int, Int), List (Int, Int, Int))
  missing : Optional (Int, Int, Int, Int, Int, Int, Int, Int) is None
  empty : List (Int, Int, Int) is Empty
  (missing, empty)

slot-value is fn ((value : Int, factor : Int)) -> Int
  value

slot-word is fn (bytes : List Int, start : Int) -> Int
  part is bytes select-index (start .. (start + 8))
  slot-value (part fold (0, 1) { (value, factor), byte } (value + (byte * factor), factor * 256))

prior-word is fn (bytes : List Int, start : Int) -> Int
  empty? bytes
    true then 0
    false then slot-word (bytes, start)

# Advance by a complete word. Carry only the output across iterations,
# never a shrinking copy of the previous page through every byte.
packed-slot is fn ((before : List Int, data : List Int), width : Int) -> List (Int, Int, Int)
  empty : List (Int, Int, Int) is Empty
  starts is collect (0 iterate ({ i } i + 8) take-while ({ i } i < width))
  starts fold empty { result, i } result append (i, prior-word (before, i), slot-word (data, i))

slot-geometry? is fn ((base : Int, width : Int), (before : List Int, data : List Int)) -> Boolean
  lengths is ((entry-count data) = width) and ((empty? before) or ((entry-count before) = width))
  supported is (width >= 8) and (width <= 4611686018427387904)
  lengths and (supported and (word? base))
    false then false
    true then (envelope? (width, base + width)) and ((segment-octets? before) and (segment-octets? data))

slot-tickets? is fn (
  (life : Int, generation : Int, first : Int, slot : Int),
  (page : Int, ticket : Int)
) -> Boolean
  owner is ((life > 0) and (word? life)) and ((generation > 0) and (word? generation))
  order is ((first > 0) and (slot >= 0)) and ((first + slot) <= page)
  initial is (slot > 0) or (page = first)
  (owner and order) and (initial and ((page <= ticket) and (word? ticket)))

page-first is fn ((life : Int, generation : Int, ticket : Int, base : Int)) -> Int
  ticket

encode-slot is fn (
  (life : Int, generation : Int, first : Int, slot : Int),
  (key : (Int, Int, Int, Int), width : Int, ticket : Int, before : List Int, data : List Int)
) -> (Optional (Int, Int, Int, Int, Int, Int, Int, Int), List (Int, Int, Int))
  page is page-first key
  base is page-base key
  same is key = (life, generation, page, base)
  issued is slot-tickets? ((life, generation, first, slot), (page, ticket))
  valid is slot-geometry? ((base, width), (before, data))
  facts is (life, generation, first, slot, page, base, width - 1, ticket)
  (same and issued) and valid
    false then no-slot-words ()
    true then (Some facts, packed-slot ((before, data), width))

file-extent? is fn ((base : Int, width : Int, start : Int, flags : Int), (address : Int, count : Int)) -> Boolean
  (base = address) and (width = count)

# A fresh file page already passed fresh-page? at staging. Check it
# again before using the same zero prior as the stack owner. A later
# piece must always compare with the retained bytes.
file-prior is fn (fresh : Boolean, before : List Int) -> List Int
  blank : List Int is Empty
  fresh
    true then blank
    false then before

file-prior-valid? is fn (fresh : Boolean, before : List Int) -> Boolean
  fresh
    true then before fold true { ok, byte } ok and (byte = 0)
    false then true

file-words is fn (
  (slot : Optional (Int, Int, Int, Int), before : List Int),
  (key : (Int, Int, Int, Int), part : (Int, Int, Int, Int, Int, Int, Boolean), destination : (Int, Int, Int, Int), data : List Int)
) -> (Optional (Int, Int, Int, Int, Int, Int, Int, Int), List (Int, Int, Int))
  width is entry-count before
  ticket is piece-ticket part
  fresh is ticket = (page-first key)
  complete is file-extent? (destination, (page-base key, width))
  offered is require-slot (complete and (file-prior-valid? (fresh, before)), slot)
  offered
    None then no-slot-words ()
    Some label then encode-slot (label, (key, width, ticket, file-prior (fresh, before), data))

require-slot is fn (valid : Boolean, slot : Optional (Int, Int, Int, Int)) -> Optional (Int, Int, Int, Int)
  missing : Optional (Int, Int, Int, Int) is None
  valid
    true then slot
    false then missing

# TK-DEC-662. Read the original flags from the same live offer as
# the words. These are requested application rights only.
no-transfer-words is fn () -> (Optional ((Int, Int, Int, Int, Int, Int, Int, Int), (Boolean, Boolean, Boolean)), List (Int, Int, Int))
  missing : Optional ((Int, Int, Int, Int, Int, Int, Int, Int), (Boolean, Boolean, Boolean)) is None
  empty : List (Int, Int, Int) is Empty
  (missing, empty)

transfer-rights is fn (
  (base : Int, width : Int, start : Int, flags : Int),
  (header : Optional (Int, Int, Int, Int, Int, Int, Int, Int), words : List (Int, Int, Int))
) -> (Optional ((Int, Int, Int, Int, Int, Int, Int, Int), (Boolean, Boolean, Boolean)), List (Int, Int, Int))
  bits is (flags >= 0) and (flags < 4294967296)
  read is (flags % 8) >= 4
  write is (flags % 4) >= 2
  execute is (flags % 2) = 1
  bits and (not (write and execute))
    false then no-transfer-words ()
    true then with-rights ((header, words), (read, write, execute))

with-rights is fn (
  (header : Optional (Int, Int, Int, Int, Int, Int, Int, Int), words : List (Int, Int, Int)),
  rights : (Boolean, Boolean, Boolean)
) -> (Optional ((Int, Int, Int, Int, Int, Int, Int, Int), (Boolean, Boolean, Boolean)), List (Int, Int, Int))
  header
    None then no-transfer-words ()
    Some facts then (Some (facts, rights), words)

file-transfer is fn (
  input : (Optional (Int, Int, Int, Int), List Int),
  (key : (Int, Int, Int, Int), part : (Int, Int, Int, Int, Int, Int, Boolean), destination : (Int, Int, Int, Int), data : List Int)
) -> (Optional ((Int, Int, Int, Int, Int, Int, Int, Int), (Boolean, Boolean, Boolean)), List (Int, Int, Int))
  transfer-rights (destination, file-words (input, (key, part, destination, data)))

pending-transfer is fn (
  (change : PageChange, budget : (Int, Int, Int, Int), prior : List ((Int, Int, Int, Int), Int, List Int), before : List Int),
  live : Record (running : Optional (Int, Int, Int, Int, Int, Int), successor : Optional (Int, Int), files : List (Int, Int, Int))
) -> (Optional ((Int, Int, Int, Int, Int, Int, Int, Int), (Boolean, Boolean, Boolean)), List (Int, Int, Int))
  page-load-offer (change, live)
    None then no-transfer-words ()
    Some offer then file-transfer ((current-slot (change, budget, prior, before), before), offer)

pub private-image-transfer is fn (
  image : PrivateImage, live : Record (running : Optional (Int, Int, Int, Int, Int, Int), successor : Optional (Int, Int), files : List (Int, Int, Int))
) -> (Optional ((Int, Int, Int, Int, Int, Int, Int, Int), (Boolean, Boolean, Boolean)), List (Int, Int, Int))
  image
    UpdatingImage fields then pending-transfer (fields, live)
    otherwise no-transfer-words ()

storage-header is fn ((facts : (Int, Int, Int, Int, Int, Int, Int, Int), rights : (Boolean, Boolean, Boolean))) -> (Int, Int, Int, Int, Int, Int, Int, Int)
  facts

storage-words is fn (
  (header : Optional ((Int, Int, Int, Int, Int, Int, Int, Int), (Boolean, Boolean, Boolean)), words : List (Int, Int, Int))
) -> (Optional (Int, Int, Int, Int, Int, Int, Int, Int), List (Int, Int, Int))
  header
    None then no-slot-words ()
    Some fields then (Some (storage-header fields), words)

pub private-image-words is fn (
  image : PrivateImage, live : Record (running : Optional (Int, Int, Int, Int, Int, Int), successor : Optional (Int, Int), files : List (Int, Int, Int))
) -> (Optional (Int, Int, Int, Int, Int, Int, Int, Int), List (Int, Int, Int))
  storage-words (private-image-transfer (image, live))

# The stack builder checks the complete blank page before constructing
# its offer. One ticket covers the page, so no earlier piece can exist.
pub fresh-slot-words is fn (
  (slot : (Int, Int, Int, Int), key : (Int, Int, Int, Int)),
  (width : Int, data : List Int)
) -> (Optional (Int, Int, Int, Int, Int, Int, Int, Int), List (Int, Int, Int))
  blank : List Int is Empty
  encode-slot (slot, (key, width, page-first key, blank, data))

same-slot? is fn (wanted : Optional (Int, Int, Int, Int), slot : (Int, Int, Int, Int)) -> Boolean
  wanted
    None then false
    Some key then key = slot

confirm-image is fn (
  (change : PageChange, budget : (Int, Int, Int, Int), prior : List ((Int, Int, Int, Int), Int, List Int), before : List Int),
  (live : Record (running : Optional (Int, Int, Int, Int, Int, Int), successor : Optional (Int, Int), files : List (Int, Int, Int)), observed : Optional ((Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int, Boolean), (Int, Int, Int, Int), List Int))
) -> PrivateImage
  keep-image (page-load-confirm ((change, live), observed), (budget, prior))

pub private-image-confirm is fn (
  (image : PrivateImage, live : Record (running : Optional (Int, Int, Int, Int, Int, Int), successor : Optional (Int, Int), files : List (Int, Int, Int))),
  (slot : (Int, Int, Int, Int), observed : Optional ((Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int, Boolean), (Int, Int, Int, Int), List Int))
) -> PrivateImage
  # page-load-confirm independently rechecks the live offer.
  same-slot? (image-slot image, slot)
    false then NoPrivateImage
    true then accept-image ((image, live), observed)

accept-image is fn (
  (image : PrivateImage, live : Record (running : Optional (Int, Int, Int, Int, Int, Int), successor : Optional (Int, Int), files : List (Int, Int, Int))),
  observed : Optional ((Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int, Boolean), (Int, Int, Int, Int), List Int)
) -> PrivateImage
  image
    UpdatingImage fields then confirm-image (fields, (live, observed))
    otherwise NoPrivateImage

# TK-DEC-664. The page width is independent of the stored final index.
# Decode only the retained metadata. No page-sized value is required.
missing-binding is fn () -> Optional ((Int, Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Boolean, Boolean, Boolean))
  None

decode-binding is fn (width : Int, bytes : List Int) -> Optional ((Int, Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Boolean, Boolean, Boolean))
  life is slot-word (bytes, 0)
  generation is slot-word (bytes, 8)
  first is slot-word (bytes, 16)
  slot is slot-word (bytes, 24)
  page is slot-word (bytes, 32)
  base is slot-word (bytes, 40)
  provider is slot-word (bytes, 48)
  grant is slot-word (bytes, 56)
  last is slot-word (bytes, 64)
  read is slot-word (bytes, 72)
  write is slot-word (bytes, 80)
  execute is slot-word (bytes, 88)
  issued is slot-tickets? ((life, generation, first, slot), (page, page))
  owner is (provider > 0) and (grant > 0)
  extent is (last + 1) = width
  stop is base + width
  rights is (read <= 1) and ((write + execute) <= 1)
  valid is (issued and owner) and (extent and (envelope? (width, stop)))
  valid and rights
    false then missing-binding ()
    true then Some ((life, generation, first, slot, page, base, provider, grant), (provider, grant, base, stop, read = 1, write = 1, execute = 1))

binding-octets is fn (width : Int, bytes : List Int) -> Optional ((Int, Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Boolean, Boolean, Boolean))
  segment-octets? bytes
    false then missing-binding ()
    true then decode-binding (width, bytes)

pub observe-binding is fn (width : Int, bytes : List Int) -> Optional ((Int, Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Boolean, Boolean, Boolean))
  supported is (width >= 8) and (width <= 4611686018427387904)
  supported and ((entry-count bytes) = 96)
    false then missing-binding ()
    true then binding-octets (width, bytes)

# TK-DEC-650. Decode the owner's independent observation. Only a
# completed verification can expose the header facts and page together.
no-record is fn () -> Record (facts : Optional (Int, Int, Int, Int, Int, Int, Int, Int), bytes : List Int)
  missing : Optional (Int, Int, Int, Int, Int, Int, Int, Int) is None
  empty : List Int is Empty
  (facts is missing, bytes is empty)

decode-slot is fn (
  header : List Int, (width : Int, data : List Int)
) -> Record (facts : Optional (Int, Int, Int, Int, Int, Int, Int, Int), bytes : List Int)
  life is slot-word (header, 0)
  generation is slot-word (header, 8)
  first is slot-word (header, 16)
  slot is slot-word (header, 24)
  page is slot-word (header, 32)
  base is slot-word (header, 40)
  ticket is slot-word (header, 48)
  progress is slot-word (header, 56)
  empty : List Int is Empty
  complete is progress = (width * 2)
  issued is slot-tickets? ((life, generation, first, slot), (page, ticket))
  geometry is slot-geometry? ((base, width), (empty, data))
  (complete and issued) and geometry
    false then no-record ()
    true then (facts is Some (life, generation, first, slot, page, base, width - 1, ticket), bytes is data)

split-slot is fn (
  width : Int, (header : List Int, data : List Int)
) -> Record (facts : Optional (Int, Int, Int, Int, Int, Int, Int, Int), bytes : List Int)
  segment-octets? header
    false then no-record ()
    true then decode-slot (header, (width, data))

pub observe-slot is fn (
  width : Int, record : List Int
) -> Record (facts : Optional (Int, Int, Int, Int, Int, Int, Int, Int), bytes : List Int)
  size is entry-count record
  (width >= 8) and (size = (64 + width))
    false then no-record ()
    true then split-slot (width, (record select-index (0 .. 64), record select-index (64 .. size)))

# TK-DEC-665. Zero denotes a new page. A continuation uses the
# first page key and the last confirmed ticket, which may differ.
no-backing is fn () -> Optional ((Int, Int, Int, Int), Int, Int)
  None

prior-backing is fn (
  (key : (Int, Int, Int, Int), data : List Int),
  (fresh : (Int, Int, Int, Int), width : Int, last : Int)
) -> Optional ((Int, Int, Int, Int), Int, Int)
  (page-base key) = (page-base fresh)
    true then Some (key, width, last)
    false then Some (fresh, width, 0)

select-backing is fn (
  (base : Int, width : Int, start : Int, flags : Int),
  (owner : (Int, Int), piece : (Int, Int, Int, Int, Int, Int, Boolean), previous : Optional ((Int, Int, Int, Int), List Int), last : Int)
) -> Optional ((Int, Int, Int, Int), Int, Int)
  fresh is page-key (owner, (piece-ticket piece, base))
  previous
    None then Some (fresh, width, 0)
    Some fields then prior-backing (fields, (fresh, width, last))

piece-backing is fn (
  destination : Optional (Int, Int, Int, Int),
  (owner : (Int, Int), piece : (Int, Int, Int, Int, Int, Int, Boolean), previous : Optional ((Int, Int, Int, Int), List Int), last : Int)
) -> Optional ((Int, Int, Int, Int), Int, Int)
  destination
    None then no-backing ()
    Some fields then select-backing (fields, (owner, piece, previous, last))

pending-backing is fn (
  (session : LoadSession, previous : Optional ((Int, Int, Int, Int), List Int), last : Int),
  (owner : (Int, Int), live : Record (running : Optional (Int, Int, Int, Int, Int, Int), successor : Optional (Int, Int), files : List (Int, Int, Int)))
) -> Optional ((Int, Int, Int, Int), Int, Int)
  request is load-next (session, live)
  request part
    None then no-backing ()
    Some piece then piece-backing (request destination, (owner, piece, previous, last))

current-backing is fn (pages : PageLoad, (owner : (Int, Int), live : Record (running : Optional (Int, Int, Int, Int, Int, Int), successor : Optional (Int, Int), files : List (Int, Int, Int)))) -> Optional ((Int, Int, Int, Int), Int, Int)
  pages
    NoPageLoad then no-backing ()
    LoadingPages fields then pending-backing (fields, (owner, live))

pub private-image-backing is fn (image : PrivateImage, live : Record (running : Optional (Int, Int, Int, Int, Int, Int), successor : Optional (Int, Int), files : List (Int, Int, Int))) -> Optional ((Int, Int, Int, Int), Int, Int)
  live successor
    None then no-backing ()
    Some owner then current-backing (image-pages image, (owner, live))

# The staged change has already checked the complete prior payload.
# Verify the previous receipt's header against that same slot.
continued-image is fn (
  (life : Int, generation : Int, first : Int, slot : Int, page : Int, base : Int, last : Int, ticket : Int),
  (staged : PrivateImage, key : (Int, Int, Int, Int), previous : Int)
) -> PrivateImage
  same is (ticket = previous) and (key = (life, generation, page, base))
  same and (same-slot? (image-slot staged, (life, generation, first, slot)))
    false then NoPrivateImage
    true then staged

prepare-matching is fn (
  (key : (Int, Int, Int, Int), width : Int, previous : Int),
  (image : PrivateImage, live : Record (running : Optional (Int, Int, Int, Int, Int, Int), successor : Optional (Int, Int), files : List (Int, Int, Int)), answer : Record (ticket : Optional (Int, Int, Int, Int, Int), bytes : Optional List Int), data : List Int)
) -> PrivateImage
  previous = 0
    true then private-image-stage ((image, live), (answer, (key, data)))
    false then prepare-continuation ((image, live, answer), (key, previous, width, data))

prepare-continuation is fn (
  (image : PrivateImage, live : Record (running : Optional (Int, Int, Int, Int, Int, Int), successor : Optional (Int, Int), files : List (Int, Int, Int)), answer : Record (ticket : Optional (Int, Int, Int, Int, Int), bytes : Optional List Int)),
  (key : (Int, Int, Int, Int), previous : Int, width : Int, data : List Int)
) -> PrivateImage
  observed is observe-slot (width, data)
  observed facts
    None then NoPrivateImage
    Some fields then continued-image (fields, (private-image-stage ((image, live), (answer, (key, observed bytes))), key, previous))

prepare-backing is fn (
  (key : (Int, Int, Int, Int), width : Int, previous : Int),
  (image : PrivateImage, live : Record (running : Optional (Int, Int, Int, Int, Int, Int), successor : Optional (Int, Int), files : List (Int, Int, Int)), answer : Record (ticket : Optional (Int, Int, Int, Int, Int), bytes : Optional List Int), supplied : (Int, Int, Int, Int), data : List Int)
) -> PrivateImage
  key = supplied
    false then NoPrivateImage
    true then prepare-matching ((key, width, previous), (image, live, answer, data))

pub private-image-prepare is fn (
  (image : PrivateImage, live : Record (running : Optional (Int, Int, Int, Int, Int, Int), successor : Optional (Int, Int), files : List (Int, Int, Int))),
  (answer : Record (ticket : Optional (Int, Int, Int, Int, Int), bytes : Optional List Int), supplied : (Int, Int, Int, Int), data : List Int)
) -> PrivateImage
  private-image-backing (image, live)
    None then NoPrivateImage
    Some fields then prepare-backing (fields, (image, live, answer, supplied, data))

observed-file is fn (
  (life : Int, generation : Int, first : Int, slot : Int, page : Int, base : Int, last : Int, ticket : Int),
  (image : PrivateImage, live : Record (running : Optional (Int, Int, Int, Int, Int, Int), successor : Optional (Int, Int), files : List (Int, Int, Int)), part : (Int, Int, Int, Int, Int, Int, Boolean), destination : (Int, Int, Int, Int), bytes : List Int)
) -> PrivateImage
  label is (life, generation, first, slot)
  key is (life, generation, page, base)
  same is (ticket = (piece-ticket part)) and (file-extent? (destination, (base, last + 1)))
  same
    false then NoPrivateImage
    true then private-image-confirm ((image, live), (label, Some (key, part, destination, bytes)))

destination-width is fn ((base : Int, width : Int, start : Int, flags : Int)) -> Int
  width

pub private-image-stored is fn (
  (image : PrivateImage, live : Record (running : Optional (Int, Int, Int, Int, Int, Int), successor : Optional (Int, Int), files : List (Int, Int, Int))),
  (part : (Int, Int, Int, Int, Int, Int, Boolean), destination : (Int, Int, Int, Int), record : List Int)
) -> PrivateImage
  observed is observe-slot (destination-width destination, record)
  observed facts
    None then NoPrivateImage
    Some fields then observed-file (fields, (image, live, part, destination, observed bytes))

# TK-DEC-666. Retain the request separately from the transfer.
# Storage supplies only the complete observed record at confirmation.
pub ImageWrite is Union
  NoImageWrite
  PendingImageWrite : (PrivateImage, (Int, Int, Int, Int, Int, Int, Boolean), (Int, Int, Int, Int))

hold-write is fn (
  staged : PrivateImage, (piece : (Int, Int, Int, Int, Int, Int, Boolean), destination : (Int, Int, Int, Int))
) -> ImageWrite
  staged
    UpdatingImage fields then PendingImageWrite (staged, piece, destination)
    otherwise NoImageWrite

requested-write is fn (
  (image : PrivateImage, live : Record (running : Optional (Int, Int, Int, Int, Int, Int), successor : Optional (Int, Int), files : List (Int, Int, Int)), piece : (Int, Int, Int, Int, Int, Int, Boolean), destination : Optional (Int, Int, Int, Int)),
  (answer : Record (ticket : Optional (Int, Int, Int, Int, Int), bytes : Optional List Int), supplied : (Int, Int, Int, Int), data : List Int)
) -> ImageWrite
  destination
    None then NoImageWrite
    Some target then hold-write (private-image-prepare ((image, live), (answer, supplied, data)), (piece, target))

pub image-write-begin is fn (
  (image : PrivateImage, live : Record (running : Optional (Int, Int, Int, Int, Int, Int), successor : Optional (Int, Int), files : List (Int, Int, Int))),
  (answer : Record (ticket : Optional (Int, Int, Int, Int, Int), bytes : Optional List Int), supplied : (Int, Int, Int, Int), data : List Int)
) -> ImageWrite
  request is private-image-next (image, live)
  request part
    None then NoImageWrite
    Some piece then requested-write ((image, live, piece, request destination), (answer, supplied, data))

write-image is fn ((staged : PrivateImage, piece : (Int, Int, Int, Int, Int, Int, Boolean), destination : (Int, Int, Int, Int))) -> PrivateImage
  staged

pub image-write-transfer is fn (
  write : ImageWrite, live : Record (running : Optional (Int, Int, Int, Int, Int, Int), successor : Optional (Int, Int), files : List (Int, Int, Int))
) -> (Optional ((Int, Int, Int, Int, Int, Int, Int, Int), (Boolean, Boolean, Boolean)), List (Int, Int, Int))
  write
    NoImageWrite then no-transfer-words ()
    PendingImageWrite fields then private-image-transfer (write-image fields, live)

confirm-write is fn (
  (staged : PrivateImage, piece : (Int, Int, Int, Int, Int, Int, Boolean), destination : (Int, Int, Int, Int)),
  (live : Record (running : Optional (Int, Int, Int, Int, Int, Int), successor : Optional (Int, Int), files : List (Int, Int, Int)), record : List Int)
) -> PrivateImage
  private-image-stored ((staged, live), (piece, destination, record))

pub image-write-finish is fn (
  write : ImageWrite, (live : Record (running : Optional (Int, Int, Int, Int, Int, Int), successor : Optional (Int, Int), files : List (Int, Int, Int)), record : List Int)
) -> PrivateImage
  write
    NoImageWrite then NoPrivateImage
    PendingImageWrite fields then confirm-write (fields, (live, record))

# Require the original reservation in slot order before dropping
# the slot labels for the existing full-image handoff comparison.
append-observation is fn (
  (life : Int, generation : Int, first : Int, slot : Int, page : Int, base : Int, last : Int, ticket : Int),
  (pages : List ((Int, Int, Int, Int), Int, List Int), bytes : List Int)
) -> (Boolean, List ((Int, Int, Int, Int), Int, List Int))
  label is (life, generation, first, slot)
  held is ((empty? pages) and (slot = 0)) or (same-slot? (file-storage pages, label))
  held
    false then (false, pages)
    true then (true, pages append ((life, generation, page, base), ticket, bytes))

read-observation is fn (
  pages : List ((Int, Int, Int, Int), Int, List Int), (width : Int, record : List Int)
) -> (Boolean, List ((Int, Int, Int, Int), Int, List Int))
  observed is observe-slot (width, record)
  observed facts
    None then (false, pages)
    Some fields then append-observation (fields, (pages, observed bytes))

read-inventory is fn (
  (valid : Boolean, pages : List ((Int, Int, Int, Int), Int, List Int)), input : (Int, List Int)
) -> (Boolean, List ((Int, Int, Int, Int), Int, List Int))
  valid
    false then (false, pages)
    true then read-observation (pages, input)

complete-inventory is fn (
  (valid : Boolean, pages : List ((Int, Int, Int, Int), Int, List Int))
) -> List ((Int, Int, Int, Int), Int, List Int)
  empty : List ((Int, Int, Int, Int), Int, List Int) is Empty
  valid
    false then empty
    true then pages

pub private-slot-pages is fn (
  width : Int, records : List List Int
) -> List ((Int, Int, Int, Int), Int, List Int)
  empty : List ((Int, Int, Int, Int), Int, List Int) is Empty
  complete-inventory (records fold (true, empty) { state, record } read-inventory (state, (width, record)))

match-image-page is fn (
  (remaining : List ((Int, Int, Int, Int), Int, List Int), valid : Boolean), expected : ((Int, Int, Int, Int), Int, List Int)
) -> (List ((Int, Int, Int, Int), Int, List Int), Boolean)
  remaining
    Empty then (remaining, false)
    Entry (row, rest) then (rest, valid and (row = expected))

last-image-page? is fn (
  (remaining : List ((Int, Int, Int, Int), Int, List Int), valid : Boolean), expected : ((Int, Int, Int, Int), Int, List Int)
) -> Boolean
  remaining
    Empty then false
    Entry (row, rest) then valid and ((row = expected) and (empty? rest))

match-current-page? is fn (
  (key : (Int, Int, Int, Int), data : List Int),
  (last : Int, prior : List ((Int, Int, Int, Int), Int, List Int), observed : List ((Int, Int, Int, Int), Int, List Int))
) -> Boolean
  remaining is prior fold (observed, true) { state, page } match-image-page (state, page)
  last-image-page? (remaining, (key, last, data))

image-budget? is fn (
  (count : Int, next : Int, stop : Int, slots : Int), (reported : Int, last : Int)
) -> Boolean
  same is (count = reported) and (next = (last + 1))
  same and ((next <= stop) and (slots >= 0))

# TK-DEC-639. A missing read can also mean zero fill, a staged
# change, completion or a lost reader. Never infer success from it.
pub PrivateImageStep is Enum (ImageDiscarded, ImageUnavailable, ReadImageFile, FillImageZeros, ObserveImagePage, ObserveImageStorage)

# Only segment-piece constructs an available part. Its source flag
# distinguishes a zero interval from an actual file request.
image-piece-step is fn (
  (tag : Int, object : Int, description : Int, index : Int, used : Int, count : Int, zero : Boolean)
) -> PrivateImageStep
  zero
    true then FillImageZeros
    false then ReadImageFile

image-inventory-step is fn (
  (session : LoadSession, previous : Optional ((Int, Int, Int, Int), List Int), last : Int),
  (budget : (Int, Int, Int, Int), prior : List ((Int, Int, Int, Int), Int, List Int), live : Record (running : Optional (Int, Int, Int, Int, Int, Int), successor : Optional (Int, Int), files : List (Int, Int, Int)))
) -> PrivateImageStep
  result is load-result (session, live)
  result proposal
    None then ImageUnavailable
    Some proposal then counted-image-step (previous, (budget, prior, last))

counted-image-step is fn (
  previous : Optional ((Int, Int, Int, Int), List Int),
  (budget : (Int, Int, Int, Int), prior : List ((Int, Int, Int, Int), Int, List Int), last : Int)
) -> PrivateImageStep
  previous
    None then ImageUnavailable
    Some page then inventory-step (budget, ((entry-count prior) + 1, last))

inventory-step is fn (budget : (Int, Int, Int, Int), counts : (Int, Int)) -> PrivateImageStep
  image-budget? (budget, counts)
    true then ObserveImageStorage
    false then ImageUnavailable

finished-image-step is fn (
  pages : PageLoad,
  (budget : (Int, Int, Int, Int), prior : List ((Int, Int, Int, Int), Int, List Int), live : Record (running : Optional (Int, Int, Int, Int, Int, Int), successor : Optional (Int, Int), files : List (Int, Int, Int)))
) -> PrivateImageStep
  pages
    NoPageLoad then ImageUnavailable
    LoadingPages fields then image-inventory-step (fields, (budget, prior, live))

building-image-step is fn (
  (pages : PageLoad, budget : (Int, Int, Int, Int), prior : List ((Int, Int, Int, Int), Int, List Int)),
  live : Record (running : Optional (Int, Int, Int, Int, Int, Int), successor : Optional (Int, Int), files : List (Int, Int, Int))
) -> PrivateImageStep
  request is page-load-next (pages, live)
  request part
    Some piece then image-piece-step piece
    None then finished-image-step (pages, (budget, prior, live))

staged-image-step is fn (
  image : PrivateImage, live : Record (running : Optional (Int, Int, Int, Int, Int, Int), successor : Optional (Int, Int), files : List (Int, Int, Int))
) -> PrivateImageStep
  private-image-offer (image, live)
    None then ImageUnavailable
    Some offer then ObserveImagePage

pub private-image-step is fn (
  image : PrivateImage, live : Record (running : Optional (Int, Int, Int, Int, Int, Int), successor : Optional (Int, Int), files : List (Int, Int, Int))
) -> PrivateImageStep
  image
    NoPrivateImage then ImageDiscarded
    BuildingImage fields then building-image-step (fields, live)
    UpdatingImage fields then staged-image-step (image, live)

# TK-DEC-640. The pending file piece already checks the caller,
# successor and exact version list. Export that list with its ticket.
pub private-image-read is fn (
  image : PrivateImage, live : Record (running : Optional (Int, Int, Int, Int, Int, Int), successor : Optional (Int, Int), files : List (Int, Int, Int))
) -> Record (files : List (Int, Int, Int), ticket : Optional (Int, Int, Int, Int, Int))
  empty : List (Int, Int, Int) is Empty
  request is private-image-next (image, live)
  request read
    None then (files is empty, ticket is request read)
    Some ticket then (files is live files, ticket is request read)

pub private-image-zero is fn (
  (image : PrivateImage, live : Record (running : Optional (Int, Int, Int, Int, Int, Int), successor : Optional (Int, Int), files : List (Int, Int, Int))),
  current : ((Int, Int, Int, Int), List Int)
) -> PrivateImage
  ticket : Optional (Int, Int, Int, Int, Int) is None
  bytes : Optional List Int is None
  private-image-step (image, live)
    FillImageZeros then private-image-stage ((image, live), ((ticket is ticket, bytes is bytes), current))
    otherwise NoPrivateImage

complete-image? is fn (
  (session : LoadSession, previous : Optional ((Int, Int, Int, Int), List Int), last : Int),
  (budget : (Int, Int, Int, Int), prior : List ((Int, Int, Int, Int), Int, List Int), observed : List ((Int, Int, Int, Int), Int, List Int))
) -> Boolean
  enough is image-budget? (budget, (entry-count observed, last))
  previous
    None then false
    Some page then enough and (match-current-page? (page, (last, prior, observed)))

observed-image is fn (
  (pages : PageLoad, budget : (Int, Int, Int, Int), prior : List ((Int, Int, Int, Int), Int, List Int)), observed : List ((Int, Int, Int, Int), Int, List Int)
) -> PageLoad
  pages
    NoPageLoad then NoPageLoad
    LoadingPages fields then checked-image (pages, complete-image? (fields, (budget, prior, observed)))

checked-image is fn (pages : PageLoad, accepted : Boolean) -> PageLoad
  accepted
    true then pages
    false then NoPageLoad

pub private-image-handoff is fn (
  (image : PrivateImage, live : Record (running : Optional (Int, Int, Int, Int, Int, Int), successor : Optional (Int, Int), files : List (Int, Int, Int))),
  report : Record (receipt : Optional ((Int, Int, Int, Int), Int, Int, Int), rows : List (Int, Int, Int, Int, Int, Int, Int, Int, Int), pages : List ((Int, Int, Int, Int), Int, List Int))
) -> Record (proposal : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, (Int, Int, Int, Int, Int, Int, Int, Int)), low : Int, high : Int, arguments : List Int, environment : List Int, filename : List Int)
  held is (receipt is report receipt, rows is report rows)
  image
    BuildingImage fields then page-load-handoff ((observed-image (fields, report pages), live), held)
    otherwise no-loaded-program ()

# TK-DEC-643. Describe whole occupied ranges in load order. Each
# range carries its requested read, write and execute decisions.
access-free? is fn (
  prior : List (Int, Int, Boolean, Boolean, Boolean), (low : Int, high : Int)
) -> Boolean
  prior fold true { free, (left, right, read, write, execute) } free and ((right <= low) or (high <= left))

access-row is fn (
  (valid : Boolean, prior : List (Int, Int, Boolean, Boolean, Boolean), width : Int, first : Int, stop : Int),
  (object : Int, description : Int, index : Int, offset : Int, stored : Int, total : Int, start : Int, page : Int, flags : Int)
) -> (Boolean, List (Int, Int, Boolean, Boolean, Boolean), Int, Int, Int)
  low is page-start (start, width)
  high is page-end (start + total, width)
  file is ((word? offset) and (stored >= 0)) and (word? (offset + stored))
  memory is ((word? start) and (total > 0)) and ((stored <= total) and (word? high))
  bits is (flags >= 0) and (flags < 4294967296)
  read is (flags % 8) >= 4
  write is (flags % 4) >= 2
  execute is (flags % 2) = 1
  allowed is bits and (not (write and execute))
  separate is ((high <= first) or (stop <= low)) and (access-free? (prior, (low, high)))
  checked is (valid and (page = width)) and ((file and memory) and (allowed and separate))
  (checked, prior append (low, high, read, write, execute), width, first, stop)

include-stack is fn (
  (valid : Boolean, prior : List (Int, Int, Boolean, Boolean, Boolean), width : Int, first : Int, stop : Int)
) -> List (Int, Int, Boolean, Boolean, Boolean)
  empty : List (Int, Int, Boolean, Boolean, Boolean) is Empty
  valid and (not (empty? prior))
    false then empty
    true then prior append (first, stop, true, true, false)

pub image-access is fn (
  rows : List (Int, Int, Int, Int, Int, Int, Int, Int, Int), (width : Int, first : Int, stop : Int)
) -> List (Int, Int, Boolean, Boolean, Boolean)
  empty : List (Int, Int, Boolean, Boolean, Boolean) is Empty
  aligned is (envelope? (width, stop)) and (reservation? ((width, 0, stop), (first, stop)))
  aligned
    false then empty
    true then include-stack (rows fold (true, empty, width, first, stop) { state, row } access-row (state, row))

# TK-DEC-646. Consume observed slot runs against the checked ranges.
# The cursor retains only the unconsumed part of the current row
# and the rows that follow it. No count generates a list of pages.
SlotCheck is Union
  BadSlots
  CheckingSlots : ((Int, Int, Int), Int, Int, Int, List (Int, Int, Boolean, Boolean, Boolean))

slot-prefix? is fn (
  (low : Int, high : Int, read : Boolean, write : Boolean, execute : Boolean),
  (start : Int, stop : Int, readable : Boolean, writable : Boolean, executable : Boolean)
) -> Boolean
  interval is ((start = low) and (stop > start)) and (stop <= high)
  interval and ((read, write, execute) = (readable, writable, executable))

after-prefix is fn (
  (rows : List (Int, Int, Boolean, Boolean, Boolean), stop : Int),
  (low : Int, high : Int, read : Boolean, write : Boolean, execute : Boolean)
) -> List (Int, Int, Boolean, Boolean, Boolean)
  stop = high
    true then rows
    false then rows prepend (stop, high, read, write, execute)

advance-slots is fn (
  (owner : (Int, Int, Int), width : Int, files : Int, slot : Int, rest : List (Int, Int, Boolean, Boolean, Boolean)),
  (wanted : (Int, Int, Boolean, Boolean, Boolean), start : Int, stop : Int)
) -> SlotCheck
  aligned is (congruent? ((start, 0), width)) and (congruent? ((stop, 0), width))
  next is slot + (units (stop - start, width))
  stack is empty? rest
  within is (stack and (slot >= files)) or ((not stack) and (next <= files))
  (aligned and within) and ((word? start) and (word? stop))
    false then BadSlots
    true then CheckingSlots (owner, width, files, next, after-prefix ((rest, stop), wanted))

consume-slots is fn (
  (owner : (Int, Int, Int), width : Int, files : Int, slot : Int, rows : List (Int, Int, Boolean, Boolean, Boolean)),
  (start : Int, stop : Int, read : Boolean, write : Boolean, execute : Boolean)
) -> SlotCheck
  rows
    Empty then BadSlots
    Entry (wanted, rest) then accept-prefix ((owner, width, files, slot, rest), (wanted, start, stop, slot-prefix? (wanted, (start, stop, read, write, execute))))

accept-prefix is fn (
  cursor : ((Int, Int, Int), Int, Int, Int, List (Int, Int, Boolean, Boolean, Boolean)),
  (wanted : (Int, Int, Boolean, Boolean, Boolean), start : Int, stop : Int, valid : Boolean)
) -> SlotCheck
  valid
    false then BadSlots
    true then advance-slots (cursor, (wanted, start, stop))

held-slots is fn (
  (owner : (Int, Int, Int), width : Int, files : Int, slot : Int, rows : List (Int, Int, Boolean, Boolean, Boolean)),
  (life : Int, generation : Int, ticket : Int, first : Int, low : Int, high : Int, read : Boolean, write : Boolean, execute : Boolean)
) -> SlotCheck
  (owner = (life, generation, ticket)) and (slot = first)
    false then BadSlots
    true then consume-slots ((owner, width, files, slot, rows), (low, high, read, write, execute))

check-slots is fn (
  cursor : SlotCheck, run : (Int, Int, Int, Int, Int, Int, Boolean, Boolean, Boolean)
) -> SlotCheck
  cursor
    BadSlots then BadSlots
    CheckingSlots fields then held-slots (fields, run)

all-slots? is fn (
  (owner : (Int, Int, Int), width : Int, files : Int, slot : Int, rows : List (Int, Int, Boolean, Boolean, Boolean)), stack : Int
) -> Boolean
  (empty? rows) and (slot = (files + stack))

finished-slots? is fn (cursor : SlotCheck, stack : Int) -> Boolean
  cursor
    BadSlots then false
    CheckingSlots fields then all-slots? (fields, stack)

begin-slots is fn (
  (life : Int, generation : Int, first : Int, files : Int),
  (width : Int, stack : Int, rows : List (Int, Int, Boolean, Boolean, Boolean))
) -> SlotCheck
  owner is ((life > 0) and (generation > 0)) and (first > 0)
  counts is (files > 0) and (stack > 0)
  (owner and counts) and (envelope? (width, width))
    false then BadSlots
    true then CheckingSlots ((life, generation, first), width, files, 0, rows)

# The caller supplies the result of image-access, never a layout
# inferred from the storage report.
pub image-backed? is fn (
  (storage : (Int, Int, Int, Int), width : Int, stack : Int),
  (ranges : List (Int, Int, Boolean, Boolean, Boolean), runs : List (Int, Int, Int, Int, Int, Int, Boolean, Boolean, Boolean))
) -> Boolean
  start is begin-slots (storage, (width, stack, ranges))
  finished-slots? (runs fold start { cursor, run } check-slots (cursor, run), stack)

# Pass only the suffix after the last confirmed file piece. Use the
# completed startup facts for identity and target page width.
stack-supply is fn (
  (life : Int, generation : Int, page : Int, main : Int, table : Int, count : Int, initial : Int, bias : Int),
  (used : Int, next : Int, stop : Int, slots : Int)
) -> Optional (Int, Int, Int, Int, Int, Int)
  Some (life, generation, page, next, stop, slots)

proposal-supply is fn (
  (source : (Int, Int, Int, Int, Int, Int), object : Int, description : Int, size : Int, facts : (Int, Int, Int, Int, Int, Int, Int, Int)),
  (pages : PageLoad, budget : (Int, Int, Int, Int), prior : List ((Int, Int, Int, Int), Int, List Int))
) -> Optional (Int, Int, Int, Int, Int, Int)
  stack-supply (facts, budget)

image-supply is fn (
  image : PrivateImage, proposal : ((Int, Int, Int, Int, Int, Int), Int, Int, Int, (Int, Int, Int, Int, Int, Int, Int, Int))
) -> Optional (Int, Int, Int, Int, Int, Int)
  absent : Optional (Int, Int, Int, Int, Int, Int) is None
  image
    BuildingImage fields then proposal-supply (proposal, fields)
    otherwise absent

# TK-DEC-645. Count slots, not pieces. The first page carries the
# first file ticket even when later pieces changed its contents.
file-storage is fn (
  pages : List ((Int, Int, Int, Int), Int, List Int)
) -> Optional (Int, Int, Int, Int)
  missing : Optional (Int, Int, Int, Int) is None
  pages
    Empty then missing
    Entry (front, rest) then first-storage (front, entry-count pages)

first-storage is fn (
  (key : (Int, Int, Int, Int), last : Int, bytes : List Int), count : Int
) -> Optional (Int, Int, Int, Int)
  storage-key (key, count)

storage-key is fn (
  (life : Int, generation : Int, first : Int, base : Int), count : Int
) -> Optional (Int, Int, Int, Int)
  Some (life, generation, first, count)

# TK-DEC-642. Keep the two lists that just matched the placement.
# A failed handoff must not forward any of the supplied rows.
pub private-image-delivery is fn (
  (image : PrivateImage, live : Record (running : Optional (Int, Int, Int, Int, Int, Int), successor : Optional (Int, Int), files : List (Int, Int, Int))),
  report : Record (receipt : Optional ((Int, Int, Int, Int), Int, Int, Int), rows : List (Int, Int, Int, Int, Int, Int, Int, Int, Int), pages : List ((Int, Int, Int, Int), Int, List Int))
) -> Record (loaded : Record (proposal : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, (Int, Int, Int, Int, Int, Int, Int, Int)), low : Int, high : Int, arguments : List Int, environment : List Int, filename : List Int), supply : Optional (Int, Int, Int, Int, Int, Int), files : List (Int, Int, Int), rows : List (Int, Int, Int, Int, Int, Int, Int, Int, Int), storage : Optional (Int, Int, Int, Int))
  absent : Optional (Int, Int, Int, Int, Int, Int) is None
  no-storage : Optional (Int, Int, Int, Int) is None
  no-files : List (Int, Int, Int) is Empty
  no-rows : List (Int, Int, Int, Int, Int, Int, Int, Int, Int) is Empty
  loaded is private-image-handoff ((image, live), report)
  loaded proposal
    None then (loaded is loaded, supply is absent, files is no-files, rows is no-rows, storage is no-storage)
    Some proposal then (loaded is loaded, supply is image-supply (image, proposal), files is live files, rows is report rows, storage is file-storage (report pages))

# TK-DEC-668. Only a completed image can ask for its slot inventory.
# The oldest page key identifies the reservation even when the last
# piece changed that same page.
no-inventory is fn () -> Optional ((Int, Int, Int, Int), Int)
  None

inventory-owner is fn (
  (life : Int, generation : Int, first : Int, base : Int), (count : Int, width : Int)
) -> Optional ((Int, Int, Int, Int), Int)
  (width >= 8) and (width <= 4611686018427387904)
    false then no-inventory ()
    true then Some ((life, generation, first, count), width)

oldest-key is fn ((key : (Int, Int, Int, Int), last : Int, data : List Int)) -> (Int, Int, Int, Int)
  key

inventory-pages is fn (
  (key : (Int, Int, Int, Int), data : List Int), prior : List ((Int, Int, Int, Int), Int, List Int)
) -> Optional ((Int, Int, Int, Int), Int)
  width is entry-count data
  prior
    Empty then inventory-owner (key, (1, width))
    Entry (front, rest) then inventory-owner (oldest-key front, ((entry-count prior) + 1, width))

inventory-tail is fn (
  (session : LoadSession, previous : Optional ((Int, Int, Int, Int), List Int), last : Int), prior : List ((Int, Int, Int, Int), Int, List Int)
) -> Optional ((Int, Int, Int, Int), Int)
  previous
    None then no-inventory ()
    Some page then inventory-pages (page, prior)

retained-inventory is fn (
  (pages : PageLoad, budget : (Int, Int, Int, Int), prior : List ((Int, Int, Int, Int), Int, List Int))
) -> Optional ((Int, Int, Int, Int), Int)
  pages
    NoPageLoad then no-inventory ()
    LoadingPages fields then inventory-tail (fields, prior)

request-inventory is fn (image : PrivateImage) -> Optional ((Int, Int, Int, Int), Int)
  image
    BuildingImage fields then retained-inventory fields
    otherwise no-inventory ()

pub private-image-inventory is fn (
  image : PrivateImage, live : Record (running : Optional (Int, Int, Int, Int, Int, Int), successor : Optional (Int, Int), files : List (Int, Int, Int))
) -> Optional ((Int, Int, Int, Int), Int)
  private-image-step (image, live)
    ObserveImageStorage then request-inventory image
    otherwise no-inventory ()

expected-inventory is fn (
  (life : Int, generation : Int, first : Int, count : Int),
  (width : Int, records : List List Int)
) -> List ((Int, Int, Int, Int), Int, List Int)
  empty : List ((Int, Int, Int, Int), Int, List Int) is Empty
  (entry-count records) = count
    false then empty
    true then matching-inventory ((life, generation, first, count), private-slot-pages (width, records))

matching-inventory is fn (expected : (Int, Int, Int, Int), pages : List ((Int, Int, Int, Int), Int, List Int)) -> List ((Int, Int, Int, Int), Int, List Int)
  empty : List ((Int, Int, Int, Int), Int, List Int) is Empty
  same-slot? (file-storage pages, expected)
    false then empty
    true then pages

decode-inventory is fn (
  (owner : (Int, Int, Int, Int), width : Int), records : List List Int
) -> List ((Int, Int, Int, Int), Int, List Int)
  expected-inventory (owner, (width, records))

requested-pages is fn (
  request : Optional ((Int, Int, Int, Int), Int), records : List List Int
) -> List ((Int, Int, Int, Int), Int, List Int)
  empty : List ((Int, Int, Int, Int), Int, List Int) is Empty
  request
    None then empty
    Some fields then decode-inventory (fields, records)

pub private-image-receive is fn (
  (image : PrivateImage, live : Record (running : Optional (Int, Int, Int, Int, Int, Int), successor : Optional (Int, Int), files : List (Int, Int, Int))),
  report : Record (receipt : Optional ((Int, Int, Int, Int), Int, Int, Int), rows : List (Int, Int, Int, Int, Int, Int, Int, Int, Int), records : List List Int)
) -> Record (loaded : Record (proposal : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, (Int, Int, Int, Int, Int, Int, Int, Int)), low : Int, high : Int, arguments : List Int, environment : List Int, filename : List Int), supply : Optional (Int, Int, Int, Int, Int, Int), files : List (Int, Int, Int), rows : List (Int, Int, Int, Int, Int, Int, Int, Int, Int), storage : Optional (Int, Int, Int, Int))
  request is private-image-inventory (image, live)
  pages is requested-pages (request, report records)
  private-image-delivery ((image, live), (receipt is report receipt, rows is report rows, pages is pages))

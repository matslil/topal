use language (version is v0.1)

# TK-DEC-469. Decode only the 60 bytes inside the inode. Never return
# a disk address for a hole, unwritten range or external node.
pub Mapping is Union
  InvalidExtent
  ExternalTree
  ExtentHole
  UnwrittenExtent
  InitializedBlock : (Int, Int, Int)

Scan is Union
  InvalidScan
  Scanning : (Int, List (Int, Int), Mapping, List (Int, Int, Int))

value is fn ((total : Int, scale : Int)) -> Int
  total

little is fn ((bytes : List Int, start : Int, width : Int)) -> Int
  field is bytes select-index (start .. (start + width))
  value (field fold (0, 1) { (n, scale), b } (n + (scale * b), scale * 256))

run-length is fn (encoded : Int) -> Int
  encoded > 32768
    true then encoded - 32768
    false then encoded

choose is fn (prior : Mapping, (delta : Int, encoded : Int, start : Int, stop : Int)) -> Mapping
  (delta >= 0) and (delta < (stop - start))
    false then prior
    true then covered (delta, encoded, start, stop)

covered is fn ((delta : Int, encoded : Int, start : Int, stop : Int)) -> Mapping
  encoded > 32768
    true then UnwrittenExtent
    false then InitializedBlock (start + delta, start, stop)

keep-run is fn (
  runs : List (Int, Int, Int), (logical : Int, encoded : Int, start : Int, stop : Int)
) -> List (Int, Int, Int)
  encoded > 32768
    true then runs
    false then runs append (logical, start, stop)

# A later entry can invalidate an earlier match. Keep every physical
# interval in this leaf, including unwritten storage.
advance is fn (
  (next : Int, ranges : List (Int, Int), answer : Mapping, runs : List (Int, Int, Int)),
  (logical : Int, encoded : Int, start : Int, floor : Int, blocks : Int, wanted : Int)
) -> Scan
  count is run-length encoded
  stop is start + count
  after is logical + count
  ordered is (next <= logical) and ((count > 0) and (after <= 4294967295))
  bounded is (start >= floor) and ((stop <= blocks) and (stop <= 281474976710656))
  disjoint is ranges fold true { ok, (a, b) } ok and ((stop <= a) or (start >= b))
  ordered and (bounded and disjoint)
    false then InvalidScan
    true then Scanning (after, ranges append (start, stop), choose (answer, (wanted - logical, encoded, start, stop)), keep-run (runs, (logical, encoded, start, stop)))

step is fn (
  scan : Scan, (bytes : List Int, offset : Int, floor : Int, blocks : Int, wanted : Int)
) -> Scan
  logical is little (bytes, offset, 4)
  encoded is little (bytes, offset + 4, 2)
  high is little (bytes, offset + 6, 2)
  physical is (little (bytes, offset + 8, 4)) + (high * 4294967296)
  scan
    InvalidScan then InvalidScan
    Scanning fields then advance (fields, (logical, encoded, physical, floor, blocks, wanted))

result is fn ((next : Int, ranges : List (Int, Int), answer : Mapping, runs : List (Int, Int, Int))) -> Mapping
  answer

leaf is fn (
  (floor : Int, blocks : Int, wanted : Int), (bytes : List Int, entries : Int)
) -> Scan
  empty : List (Int, Int) is Empty
  runs : List (Int, Int, Int) is Empty
  initial is Scanning (0, empty, ExtentHole, runs)
  indices is collect (0 iterate ({ i } i + 1) take-while ({ i } i < entries))
  indices fold initial { state, i } step (state, (bytes, 12 + (12 * i), floor, blocks, wanted))

header is fn (input : (Int, Int, Int), bytes : List Int) -> Scan
  magic is little (bytes, 0, 2)
  entries is little (bytes, 2, 2)
  capacity is little (bytes, 4, 2)
  depth is little (bytes, 6, 2)
  fits is (capacity > 0) and ((capacity <= 4) and (entries <= capacity))
  legal is (depth <= 5) and ((depth = 0) or (entries > 0))
  (magic = 62218) and (fits and legal)
    false then InvalidScan
    true then dispatch (input, (bytes, entries, depth))

dispatch is fn (input : (Int, Int, Int), (bytes : List Int, entries : Int, depth : Int)) -> Scan
  empty : List (Int, Int) is Empty
  runs : List (Int, Int, Int) is Empty
  depth = 0
    true then leaf (input, (bytes, entries))
    false then Scanning (0, empty, ExternalTree, runs)

validate is fn (input : (Int, Int, Int), bytes : List Int) -> Scan
  valid is bytes fold true { ok, b } ok and ((b >= 0) and (b < 256))
  valid
    true then header (input, bytes)
    false then InvalidScan

scan-map is fn ((floor : Int, blocks : Int, wanted : Int), bytes : List Int) -> Scan
  valid is (floor > 0) and ((floor < blocks) and ((wanted >= 0) and (wanted < 4294967295)))
  valid and ((entry-count bytes) = 60)
    false then InvalidScan
    true then validate ((floor, blocks, wanted), bytes)

pub resolve is fn (input : (Int, Int, Int), bytes : List Int) -> Mapping
  scan-map (input, bytes)
    InvalidScan then InvalidExtent
    Scanning fields then result fields

pub initialized is fn (input : (Int, Int, Int), bytes : List Int) -> Optional (Int, Int, Int)
  absent : Optional (Int, Int, Int) is None
  resolve (input, bytes)
    InitializedBlock extent then Some extent
    otherwise absent

# TK-DEC-482. A regular file can end within a block. The Boolean
# selects a physical run only for initialized data. An
# empty interval and zero fill are distinguished by the count.
pub plain-file? is fn (kind : Int, flags : Int) -> Boolean
  compressed is ((flags % 8) >= 4) or ((flags % 1024) >= 512)
  encrypted is (flags % 4096) >= 2048
  extents is (flags % 1048576) >= 524288
  protected is (flags % 4194304) >= 1048576
  inline is (flags % 536870912) >= 268435456
  ordinary is ((kind = 8) and extents) and ((flags >= 0) and (flags < 4294967296))
  ordinary and (not ((compressed or encrypted) or (protected or inline)))

# TK-DEC-493. Every directory reserves all of its physical ranges,
# including unwritten storage. Test the whole leaf before extending
# the chain, even when its first block is usable.
apart? is fn (ranges : List (Int, Int), (start : Int, stop : Int)) -> Boolean
  ranges fold true { ok, (a, b) } ok and ((stop <= a) or (start >= b))

extend-ranges is fn (
  (next : Int, ranges : List (Int, Int), answer : Mapping, directory : List (Int, Int, Int)),
  ancestors : List (Int, Int)
) -> Optional List (Int, Int)
  absent : Optional List (Int, Int) is None
  valid is ranges fold true { ok, interval } ok and (apart? (ancestors, interval))
  answer
    InitializedBlock first then retain-ranges (valid, ancestors concat ranges)
    otherwise absent

retain-ranges is fn (valid : Boolean, ranges : List (Int, Int)) -> Optional List (Int, Int)
  absent : Optional List (Int, Int) is None
  valid
    true then Some ranges
    false then absent

pub directory-ranges is fn (
  (floor : Int, blocks : Int), (bytes : List Int, ancestors : List (Int, Int))
) -> Optional List (Int, Int)
  absent : Optional List (Int, Int) is None
  scan-map ((floor, blocks, 0), bytes)
    InvalidScan then absent
    Scanning fields then extend-ranges (fields, ancestors)

# Never expose a physical address for a hole or an unwritten extent.
without-overlap is fn (
  ranges : List (Int, Int), runs : List (Int, Int, Int)
) -> Optional List (Int, Int, Int)
  absent : Optional List (Int, Int, Int) is None
  valid is runs fold true { ok, (logical, start, stop) } ok and (apart? (ranges, (start, stop)))
  valid
    true then Some runs
    false then absent

file-leaf is fn (
  (next : Int, ranges : List (Int, Int), answer : Mapping, runs : List (Int, Int, Int)),
  reserved : List (Int, Int)
) -> Optional List (Int, Int, Int)
  absent : Optional List (Int, Int, Int) is None
  answer
    ExternalTree then absent
    otherwise without-overlap (reserved, runs)

select-leaf is fn (scan : Scan, reserved : List (Int, Int)) -> Optional List (Int, Int, Int)
  absent : Optional List (Int, Int, Int) is None
  scan
    InvalidScan then absent
    Scanning fields then file-leaf (fields, reserved)

pub member-runs is fn (
  (floor : Int, blocks : Int), (bytes : List Int, directory-map : List Int, ancestors : List (Int, Int))
) -> Optional List (Int, Int, Int)
  absent : Optional List (Int, Int, Int) is None
  directory-ranges ((floor, blocks), (directory-map, ancestors))
    None then absent
    Some reserved then select-leaf (scan-map ((floor, blocks, 0), bytes), reserved)

pub file-runs is fn (
  (floor : Int, blocks : Int), (bytes : List Int, directory-map : List Int)
) -> Optional List (Int, Int, Int)
  empty : List (Int, Int) is Empty
  member-runs ((floor, blocks), (bytes, directory-map, empty))

stored is fn (
  (logical : Int, skip : Int, amount : Int), (physical : Int, start : Int, stop : Int)
) -> Optional (Int, Int, Int, Boolean, Int, Int, Int)
  Some (logical, skip, amount, true, physical, start, stop)

unmapped is fn ((logical : Int, skip : Int, amount : Int)) -> Optional (Int, Int, Int, Boolean, Int, Int, Int)
  Some (logical, skip, amount, false, 0, 0, 0)

window is fn (
  interval : (Int, Int, Int), (found : Boolean, physical : Int, start : Int, stop : Int)
) -> Optional (Int, Int, Int, Boolean, Int, Int, Int)
  found
    true then stored (interval, (physical, start, stop))
    false then unmapped interval

locate is fn (
  prior : (Boolean, Int, Int, Int), (delta : Int, start : Int, stop : Int)
) -> (Boolean, Int, Int, Int)
  (delta >= 0) and (delta < (stop - start))
    false then prior
    true then (true, start + delta, start, stop)

minimum is fn (a : Int, b : Int) -> Int
  a < b
    true then a
    false then b

piece is fn (
  (logical : Int, skip : Int),
  (size : Int, left : Int, runs : List (Int, Int, Int))
) -> Optional (Int, Int, Int, Boolean, Int, Int, Int)
  amount is minimum (left, size - skip)
  answer is runs fold (false, 0, 0, 0) { prior, (base, start, stop) } locate (prior, (logical - base, start, stop))
  window ((logical, skip, amount), answer)

file-block-size? is fn (size : Int) -> Boolean
  sizes is collect (1024 iterate ({ n } n * 2) take-while ({ n } n <= 65536))
  sizes fold false { found, n } found or (n = size)

split-position is fn (
  (position : Int, unit : Int, left : Int), runs : List (Int, Int, Int)
) -> Optional (Int, Int, Int, Boolean, Int, Int, Int)
  absent : Optional (Int, Int, Int, Boolean, Int, Int, Int) is None
  unit = 0
    true then absent
    false then piece (position /% unit, (unit, left, runs))

clip is fn (
  (position : Int, size : Int, left : Int), runs : List (Int, Int, Int)
) -> Optional (Int, Int, Int, Boolean, Int, Int, Int)
  left <= 0
    true then unmapped (0, 0, 0)
    false then split-position ((position, size, left), runs)

pub file-bounds? is fn ((size : Int, kind : Int, length : Int, flags : Int)) -> Boolean
  fits is (length >= 0) and (length <= (size * 4294967295))
  ((file-block-size? size) and fits) and (plain-file? (kind, flags))

# TK-EXT4-DATA-RANGES-001. Preserve logical order and discard physical
# positions. A run can start beyond EOF, including in an empty file.
add-data is fn (
  (prior : List (Int, Int), size : Int, length : Int),
  (logical : Int, first : Int, stop : Int)
) -> List (Int, Int)
  start is logical * size
  limit is minimum (length, start + ((stop - first) * size))
  start < limit
    true then prior append (start, limit)
    false then prior

data-ranges is fn (
  (size : Int, kind : Int, length : Int, flags : Int), runs : Optional List (Int, Int, Int)
) -> Optional List (Int, Int)
  absent : Optional List (Int, Int) is None
  empty : List (Int, Int) is Empty
  runs
    None then absent
    Some rows then Some (rows fold empty { result, row } add-data ((result, size, length), row))

# TK-DEC-675. The file owner supplies only complete, verified runs.
# Project the geometry to logical byte intervals without exposing blocks.
pub retained-data is fn (
  bounds : (Int, Int, Int, Int), runs : List (Int, Int, Int)
) -> Optional List (Int, Int)
  absent : Optional List (Int, Int) is None
  file-bounds? bounds
    false then absent
    true then data-ranges (bounds, Some runs)

pub member-data is fn (
  (limits : (Int, Int), bounds : (Int, Int, Int, Int)),
  input : (List Int, List Int, List (Int, Int))
) -> Optional List (Int, Int)
  absent : Optional List (Int, Int) is None
  file-bounds? bounds
    false then absent
    true then data-ranges (bounds, member-runs (limits, input))

# TK-DEC-623. Each initialized block touched by this one window
# requires a fresh bitmap and data read. Count whole runs at once.
block-index is fn ((quotient : Int, remainder : Int)) -> Int
  quotient

blocks-touched is fn ((size : Int, start : Int, stop : Int)) -> Int
  size = 0
    true then 0
    false then 1 + ((block-index ((stop - 1) /% size)) - (block-index (start /% size)))

run-blocks is fn ((size : Int, position : Int, end : Int), (low : Int, high : Int)) -> Int
  stop is minimum (end, high)
  start is later-position (position, low)
  start < stop
    false then 0
    true then blocks-touched (size, start, stop)

later-position is fn (a : Int, b : Int) -> Int
  a < b
    true then b
    false then a

window-tickets is fn (
  (size : Int, kind : Int, length : Int, flags : Int),
  (position : Int, count : Int, rows : List (Int, Int))
) -> Optional Int
  absent : Optional Int is None
  (position >= 0) and ((count > 0) and (count <= (length - position)))
    false then absent
    true then Some (2 * (rows fold 0 { total, row } total + (run-blocks ((size, position, position + count), row))))

pub member-read-tickets is fn (
  (limits : (Int, Int), bounds : (Int, Int, Int, Int)),
  (input : (List Int, List Int, List (Int, Int)), position : Int, count : Int)
) -> Optional Int
  absent : Optional Int is None
  member-data ((limits, bounds), input)
    None then absent
    Some rows then window-tickets (bounds, (position, count, rows))

pub retained-read-tickets is fn (
  (bounds : (Int, Int, Int, Int), runs : List (Int, Int, Int)),
  (position : Int, count : Int)
) -> Optional Int
  absent : Optional Int is None
  retained-data (bounds, runs)
    None then absent
    Some rows then window-tickets (bounds, (position, count, rows))

# TK-DEC-626. Count piece starts strictly inside an initialized
# portion of one page. A zero stride denotes the empty sequence.
starts-through is fn ((first : Int, stride : Int), position : Int) -> Int
  position < first
    true then 0
    false then starts-from (position - first, stride)

starts-from is fn (distance : Int, stride : Int) -> Int
  stride = 0
    true then 0
    false then 1 + (block-index (distance /% stride))

cuts is fn (series : (Int, Int), (start : Int, stop : Int)) -> Int
  (starts-through (series, stop - 1)) - (starts-through (series, start))

# The previous alignment divides both first and stride. When the
# next alignment does not divide the stride, exactly one parity fits.
align-starts is fn ((first : Int, stride : Int), width : Int) -> (Int, Int)
  width = 0
    true then (0, 0)
    false then filter-starts ((first, stride), ((first % width) = 0, (stride % width) = 0))

filter-starts is fn ((first : Int, stride : Int), (aligned : Boolean, fixed : Boolean)) -> (Int, Int)
  fixed
    true then keep-starts (aligned, (first, stride))
    false then alternate-starts (aligned, (first, stride))

keep-starts is fn (aligned : Boolean, series : (Int, Int)) -> (Int, Int)
  aligned
    true then series
    false then (0, 0)

alternate-starts is fn (aligned : Boolean, (first : Int, stride : Int)) -> (Int, Int)
  aligned
    true then (first, stride * 2)
    false then (first + stride, stride * 2)

page-visits is fn (
  (size : Int, limit : Int, anchor : Int), (start : Int, stop : Int)
) -> Int
  blocks is blocks-touched (size, start, stop)
  boundaries is cuts ((anchor, limit), (start, stop))
  (blocks = 1) or (boundaries = 0)
    true then blocks + boundaries
    false then distinct-visits ((size, limit, anchor), (start, stop, blocks + boundaries))

distinct-visits is fn (
  (size : Int, limit : Int, anchor : Int), (start : Int, stop : Int, combined : Int)
) -> Int
  widths is collect (2 iterate ({ n } n * 2) take-while ({ n } n <= size))
  shared is widths fold (anchor, limit) { prior, width } align-starts (prior, width)
  combined - (cuts (shared, (start, stop)))

later-visits is fn ((size : Int, page : Int, limit : Int), (whole : Int, tail : Int)) -> Int
  partial is partial-visits ((size, limit), tail)
  whole = 0
    true then partial
    false then (whole * (page-visits ((size, limit, 0), (0, page)))) + partial

partial-visits is fn ((size : Int, limit : Int), tail : Int) -> Int
  tail = 0
    true then 0
    false then page-visits ((size, limit, 0), (0, tail))

span-visits is fn (
  (size : Int, page : Int, limit : Int, position : Int), (start : Int, stop : Int)
) -> Int
  page = 0
    true then 0
    false then visits-from ((size, page, limit, position), (start, stop, start - (start % page)))

visits-from is fn (
  (size : Int, page : Int, limit : Int, position : Int), (start : Int, stop : Int, base : Int)
) -> Int
  end is minimum (stop, base + page)
  first is page-visits ((size, limit, later-position (position, base)), (start, end))
  end = stop
    true then first
    false then first + (remaining-visits ((size, page, limit), stop - end))

remaining-visits is fn ((size : Int, page : Int, limit : Int), count : Int) -> Int
  page = 0
    true then 0
    false then later-visits ((size, page, limit), count /% page)

run-visits is fn (
  (size : Int, page : Int, limit : Int, position : Int, end : Int), (low : Int, high : Int)
) -> Int
  start is later-position (position, low)
  stop is minimum (end, high)
  start < stop
    false then 0
    true then span-visits ((size, page, limit, position), (start, stop))

span-inside? is fn (length : Int, (position : Int, count : Int)) -> Boolean
  (position >= 0) and ((count >= 0) and (count <= (length - position)))

span-tickets is fn (
  (size : Int, page : Int, limit : Int, runs : List (Int, Int)),
  (position : Int, count : Int)
) -> Int
  bounds is (size, page, limit, position, position + count)
  2 * (runs fold 0 { n, run } n + (run-visits (bounds, run)))

piece-page? is fn (page : Int) -> Boolean
  (page > 0) and (page < 18446744073709551616)
    false then false
    true then valid-page? page

valid-page? is fn (page : Int) -> Boolean
  powers is collect (1 iterate ({ n } n * 2) take-while ({ n } n <= page))
  powers fold false { found, n } found or (n = page)

piece-tickets is fn (
  (size : Int, kind : Int, length : Int, flags : Int),
  (runs : List (Int, Int), page : Int, limit : Int, spans : List (Int, Int))
) -> Optional Int
  absent : Optional Int is None
  inside is spans fold true { ok, span } ok and (span-inside? (length, span))
  ((piece-page? page) and (limit > 0)) and (inside and (not (empty? spans)))
    false then absent
    true then Some (spans fold 0 { total, span } total + (span-tickets ((size, page, limit, runs), span)))

pub member-piece-tickets is fn (
  (limits : (Int, Int), bounds : (Int, Int, Int, Int)),
  (input : (List Int, List Int, List (Int, Int)), page : Int, limit : Int, spans : List (Int, Int))
) -> Optional Int
  absent : Optional Int is None
  member-data ((limits, bounds), input)
    None then absent
    Some runs then piece-tickets (bounds, (runs, page, limit, spans))

pub retained-piece-tickets is fn (
  (bounds : (Int, Int, Int, Int), runs : List (Int, Int, Int)),
  (page : Int, limit : Int, spans : List (Int, Int))
) -> Optional Int
  absent : Optional Int is None
  retained-data (bounds, runs)
    None then absent
    Some rows then piece-tickets (bounds, (rows, page, limit, spans))

# TK-DEC-669. An index supplies child requests in logical order.
# Reserve every node before the first request can leave this index.
Branches is Union
  InvalidBranches
  ChildList : (List (Int, Int, Int, Int), List (Int, Int))

child-end is fn ((bytes : List Int, offset : Int, entries : Int, limit : Int)) -> Int
  offset < (12 * entries)
    true then little (bytes, offset + 12, 4)
    false then limit

add-child is fn (
  (children : List (Int, Int, Int, Int), used : List (Int, Int)),
  (block : Int, depth : Int, low : Int, high : Int, floor : Int, blocks : Int, limit : Int)
) -> Branches
  ordered is (low < high) and (high <= limit)
  allowed is (block >= floor) and (block < blocks)
  span is (block, block + 1)
  ordered and (allowed and (apart? (used, span)))
    false then InvalidBranches
    true then ChildList (children append (block, depth, low, high), used append span)

read-child is fn (
  prior : Branches, (bytes : List Int, i : Int, entries : Int, depth : Int, floor : Int, blocks : Int, limit : Int)
) -> Branches
  offset is 12 * (i + 1)
  low is little (bytes, offset, 4)
  high is child-end (bytes, offset, entries, limit)
  block is (little (bytes, offset + 4, 4)) + (4294967296 * (little (bytes, offset + 8, 2)))
  prior
    InvalidBranches then InvalidBranches
    ChildList fields then add-child (fields, (block, depth - 1, low, high, floor, blocks, limit))

children is fn (
  (floor : Int, blocks : Int, depth : Int, limit : Int),
  (bytes : List Int, entries : Int, used : List (Int, Int))
) -> Optional (List (Int, Int, Int, Int), List (Int, Int))
  empty : List (Int, Int, Int, Int) is Empty
  absent : Optional (List (Int, Int, Int, Int), List (Int, Int)) is None
  indices is collect (0 iterate ({ i } i + 1) take-while ({ i } i < entries))
  found is indices fold (ChildList (empty, used)) { prior, i } read-child (prior, (bytes, i, entries, depth, floor, blocks, limit))
  found
    InvalidBranches then absent
    ChildList fields then Some fields

node-header? is fn (
  bytes : List Int, (entries : Int, depth : Int, start : Int, limit : Int, at-root : Boolean)
) -> Boolean
  capacity is little (bytes, 4, 2)
  octets is bytes fold true { ok, b } ok and ((b >= 0) and (b < 256))
  form is ((little (bytes, 0, 2)) = 62218) and ((little (bytes, 6, 2)) = depth)
  size is at-root or ((entry-count bytes) = (12 + (12 * capacity)))
  space is (capacity > 0) and ((entries <= capacity) and ((not at-root) or (capacity <= 4)))
  keys is (start >= 0) and ((start < limit) and (limit <= 4294967295))
  first is at-root or ((entries = 0) or ((little (bytes, 12, 4)) = start))
  (octets and form) and ((size and space) and (keys and first))

check-index is fn (
  (floor : Int, blocks : Int, depth : Int, start : Int, limit : Int, at-root : Boolean),
  (bytes : List Int, used : List (Int, Int))
) -> Optional (List (Int, Int, Int, Int), List (Int, Int))
  absent : Optional (List (Int, Int, Int, Int), List (Int, Int)) is None
  entries is little (bytes, 2, 2)
  valid is (floor > 0) and ((floor < blocks) and (blocks <= 281474976710656))
  indexed is (entries > 0) and ((depth > 0) and (depth <= 5))
  correct is node-header? (bytes, (entries, depth, start, limit, at-root))
  (valid and indexed) and correct
    false then absent
    true then children ((floor, blocks, depth, limit), (bytes, entries, used))

pub inode-index is fn (
  (floor : Int, blocks : Int), (bytes : List Int, used : List (Int, Int))
) -> Optional (List (Int, Int, Int, Int), List (Int, Int))
  absent : Optional (List (Int, Int, Int, Int), List (Int, Int)) is None
  (entry-count bytes) = 60
    false then absent
    true then check-index ((floor, blocks, little (bytes, 6, 2), 0, 4294967295, true), (bytes, used))

pub external-index is fn (
  (floor : Int, blocks : Int, depth : Int, start : Int, limit : Int),
  (bytes : List Int, used : List (Int, Int))
) -> Optional (List (Int, Int, Int, Int), List (Int, Int))
  absent : Optional (List (Int, Int, Int, Int), List (Int, Int)) is None
  length is entry-count bytes
  ((length >= 24) and (length <= 65532)) and (depth < 5)
    false then absent
    true then check-index ((floor, blocks, depth, start, limit, false), (bytes, used))

pub ExternalLeaf is Union
  InvalidLeaf
  LeafRuns : (List (Int, Int, Int), List (Int, Int))

finish-leaf is fn (
  (next : Int, ranges : List (Int, Int), answer : Mapping, runs : List (Int, Int, Int)),
  (limit : Int, used : List (Int, Int))
) -> ExternalLeaf
  free is ranges fold true { ok, span } ok and (apart? (used, span))
  (next <= limit) and free
    false then InvalidLeaf
    true then LeafRuns (runs, used concat ranges)

check-leaf is fn (
  (floor : Int, blocks : Int, entries : Int, limit : Int),
  (bytes : List Int, used : List (Int, Int))
) -> ExternalLeaf
  leaf ((floor, blocks, 0), (bytes, entries))
    InvalidScan then InvalidLeaf
    Scanning fields then finish-leaf (fields, (limit, used))

pub external-leaf is fn (
  (floor : Int, blocks : Int, start : Int, limit : Int),
  (bytes : List Int, used : List (Int, Int))
) -> ExternalLeaf
  length is entry-count bytes
  entries is little (bytes, 2, 2)
  valid is (floor > 0) and ((floor < blocks) and (blocks <= 281474976710656))
  fits is (length >= 24) and (length <= 65532)
  correct is node-header? (bytes, (entries, 0, start, limit, false))
  (valid and fits) and correct
    false then InvalidLeaf
    true then check-leaf ((floor, blocks, entries, limit), (bytes, used))

pub file-request-valid? is fn (
  bounds : (Int, Int, Int, Int), (position : Int, count : Int)
) -> Boolean
  request is ((position >= 0) and (position < 9223372036854775808)) and (count >= 0)
  request and (file-bounds? bounds)

# The file owner supplies only a table retained from a complete map.
pub file-window is fn (
  (size : Int, kind : Int, length : Int, flags : Int),
  (position : Int, count : Int, table : Optional List (Int, Int, Int))
) -> Optional (Int, Int, Int, Boolean, Int, Int, Int)
  absent : Optional (Int, Int, Int, Boolean, Int, Int, Int) is None
  ready is file-request-valid? ((size, kind, length, flags), (position, count))
  table
    None then absent
    Some runs then checked-window ((ready, position, size, minimum (count, length - position)), runs)

checked-window is fn (
  (ready : Boolean, position : Int, size : Int, left : Int), runs : List (Int, Int, Int)
) -> Optional (Int, Int, Int, Boolean, Int, Int, Int)
  absent : Optional (Int, Int, Int, Boolean, Int, Int, Int) is None
  ready
    true then clip ((position, size, left), runs)
    false then absent

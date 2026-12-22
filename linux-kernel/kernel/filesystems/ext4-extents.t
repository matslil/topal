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

file-bounds? is fn ((size : Int, kind : Int, length : Int, flags : Int)) -> Boolean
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

# The file owner supplies only the table retained from file-runs.
pub file-window is fn (
  (size : Int, kind : Int, length : Int, flags : Int),
  (position : Int, count : Int, table : Optional List (Int, Int, Int))
) -> Optional (Int, Int, Int, Boolean, Int, Int, Int)
  absent : Optional (Int, Int, Int, Boolean, Int, Int, Int) is None
  request is ((position >= 0) and (position < 9223372036854775808)) and (count >= 0)
  ready is request and (file-bounds? (size, kind, length, flags))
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

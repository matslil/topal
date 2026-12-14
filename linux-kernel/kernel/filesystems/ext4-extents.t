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
  Scanning : (Int, List (Int, Int), Mapping)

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

# A later entry can invalidate an earlier match. Keep every physical
# interval in this leaf, including unwritten storage.
advance is fn (
  (next : Int, ranges : List (Int, Int), answer : Mapping),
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
    true then Scanning (after, ranges append (start, stop), choose (answer, (wanted - logical, encoded, start, stop)))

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

result is fn ((next : Int, ranges : List (Int, Int), answer : Mapping)) -> Mapping
  answer

leaf is fn (
  (floor : Int, blocks : Int, wanted : Int), (bytes : List Int, entries : Int)
) -> Scan
  empty : List (Int, Int) is Empty
  initial is Scanning (0, empty, ExtentHole)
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
  depth = 0
    true then leaf (input, (bytes, entries))
    false then Scanning (0, empty, ExternalTree)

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
plain-file? is fn (kind : Int, flags : Int) -> Boolean
  compressed is ((flags % 8) >= 4) or ((flags % 1024) >= 512)
  encrypted is (flags % 4096) >= 2048
  extents is (flags % 1048576) >= 524288
  protected is (flags % 4194304) >= 1048576
  inline is (flags % 536870912) >= 268435456
  ordinary is ((kind = 8) and extents) and ((flags >= 0) and (flags < 4294967296))
  ordinary and (not ((compressed or encrypted) or (protected or inline)))

apart? is fn (
  (next : Int, ranges : List (Int, Int), answer : Mapping),
  (physical : Int, start : Int, stop : Int)
) -> Boolean
  answer
    InitializedBlock first then ranges fold true { ok, (a, b) } ok and ((stop <= a) or (start >= b))
    otherwise false

outside-root? is fn (
  (floor : Int, blocks : Int, directory-map : List Int), run : (Int, Int, Int)
) -> Boolean
  scan-map ((floor, blocks, 0), directory-map)
    InvalidScan then false
    Scanning fields then apart? (fields, run)

stored is fn (
  (logical : Int, skip : Int, amount : Int), (physical : Int, start : Int, stop : Int)
) -> Optional (Int, Int, Int, Boolean, Int, Int, Int)
  Some (logical, skip, amount, true, physical, start, stop)

unmapped is fn ((logical : Int, skip : Int, amount : Int)) -> Optional (Int, Int, Int, Boolean, Int, Int, Int)
  Some (logical, skip, amount, false, 0, 0, 0)

stored-window is fn (
  (interval : (Int, Int, Int), directory-map : (Int, Int, List Int)), run : (Int, Int, Int)
) -> Optional (Int, Int, Int, Boolean, Int, Int, Int)
  absent : Optional (Int, Int, Int, Boolean, Int, Int, Int) is None
  outside-root? (directory-map, run)
    true then stored (interval, run)
    false then absent

window is fn (
  (interval : (Int, Int, Int), directory-map : (Int, Int, List Int)), answer : Mapping
) -> Optional (Int, Int, Int, Boolean, Int, Int, Int)
  absent : Optional (Int, Int, Int, Boolean, Int, Int, Int) is None
  answer
    InvalidExtent then absent
    ExternalTree then absent
    ExtentHole then unmapped interval
    UnwrittenExtent then unmapped interval
    InitializedBlock run then stored-window ((interval, directory-map), run)

minimum is fn (a : Int, b : Int) -> Int
  a < b
    true then a
    false then b

piece is fn (
  (logical : Int, skip : Int),
  (floor : Int, blocks : Int, size : Int, left : Int, bytes : List Int, directory-map : List Int)
) -> Optional (Int, Int, Int, Boolean, Int, Int, Int)
  amount is minimum (left, size - skip)
  answer is resolve ((floor, blocks, logical), bytes)
  window (((logical, skip, amount), (floor, blocks, directory-map)), answer)

end-window is fn (answer : Mapping) -> Optional (Int, Int, Int, Boolean, Int, Int, Int)
  absent : Optional (Int, Int, Int, Boolean, Int, Int, Int) is None
  answer
    InvalidExtent then absent
    ExternalTree then absent
    otherwise unmapped (0, 0, 0)

file-block-size? is fn (size : Int) -> Boolean
  sizes is collect (1024 iterate ({ n } n * 2) take-while ({ n } n <= 65536))
  sizes fold false { found, n } found or (n = size)

split-position is fn (
  (position : Int, unit : Int), input : (Int, Int, Int, Int, List Int, List Int)
) -> Optional (Int, Int, Int, Boolean, Int, Int, Int)
  absent : Optional (Int, Int, Int, Boolean, Int, Int, Int) is None
  unit = 0
    true then absent
    false then piece (position /% unit, input)

clip is fn (
  (floor : Int, blocks : Int, size : Int, left : Int, position : Int),
  (bytes : List Int, directory-map : List Int)
) -> Optional (Int, Int, Int, Boolean, Int, Int, Int)
  left <= 0
    true then end-window (resolve ((floor, blocks, 0), bytes))
    false then split-position ((position, size), (floor, blocks, size, left, bytes, directory-map))

pub file-window is fn (
  (floor : Int, blocks : Int, size : Int, kind : Int, length : Int, flags : Int),
  (position : Int, count : Int, bytes : List Int, directory-map : List Int)
) -> Optional (Int, Int, Int, Boolean, Int, Int, Int)
  absent : Optional (Int, Int, Int, Boolean, Int, Int, Int) is None
  valid is file-block-size? size
  fits is (length >= 0) and (length <= (size * 4294967295))
  request is ((position >= 0) and (position < 9223372036854775808)) and (count >= 0)
  (valid and fits) and (request and (plain-file? (kind, flags)))
    false then absent
    true then clip ((floor, blocks, size, minimum (count, length - position), position), (bytes, directory-map))

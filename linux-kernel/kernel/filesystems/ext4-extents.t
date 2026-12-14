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
) -> Mapping
  empty : List (Int, Int) is Empty
  initial is Scanning (0, empty, ExtentHole)
  indices is collect (0 iterate ({ i } i + 1) take-while ({ i } i < entries))
  final is indices fold initial { state, i } step (state, (bytes, 12 + (12 * i), floor, blocks, wanted))
  final
    InvalidScan then InvalidExtent
    Scanning fields then result fields

header is fn (input : (Int, Int, Int), bytes : List Int) -> Mapping
  magic is little (bytes, 0, 2)
  entries is little (bytes, 2, 2)
  capacity is little (bytes, 4, 2)
  depth is little (bytes, 6, 2)
  fits is (capacity > 0) and ((capacity <= 4) and (entries <= capacity))
  legal is (depth <= 5) and ((depth = 0) or (entries > 0))
  (magic = 62218) and (fits and legal)
    false then InvalidExtent
    true then dispatch (input, (bytes, entries, depth))

dispatch is fn (input : (Int, Int, Int), (bytes : List Int, entries : Int, depth : Int)) -> Mapping
  depth = 0
    true then leaf (input, (bytes, entries))
    false then ExternalTree

validate is fn (input : (Int, Int, Int), bytes : List Int) -> Mapping
  valid is bytes fold true { ok, b } ok and ((b >= 0) and (b < 256))
  valid
    true then header (input, bytes)
    false then InvalidExtent

pub resolve is fn ((floor : Int, blocks : Int, wanted : Int), bytes : List Int) -> Mapping
  valid is (floor > 0) and ((floor < blocks) and ((wanted >= 0) and (wanted < 4294967295)))
  valid and ((entry-count bytes) = 60)
    false then InvalidExtent
    true then validate ((floor, blocks, wanted), bytes)

pub initialized is fn (input : (Int, Int, Int), bytes : List Int) -> Optional (Int, Int, Int)
  absent : Optional (Int, Int, Int) is None
  resolve (input, bytes)
    InitializedBlock extent then Some extent
    otherwise absent

use language (version is v0.1)
use library checksums (version is v0.1)

# TK-DEC-473. Interpret only plain leaves with file types and metadata
# checksums. The caller supplies the checked inode's checksum seed.
pub Integrity is Enum (InvalidBlock, UnsupportedDirectory, InvalidTail, WrongChecksum, VerifiedLeaf)

valid-size? is fn (size : Int) -> Boolean
  sizes is collect (1024 iterate ({ n } n * 2) take-while ({ n } n <= 65536))
  sizes fold false { found, n } found or (n = size)

plain? is fn (features : Int, flags : Int) -> Boolean
  typed is (features % 4) >= 2
  extra is (features % 8192) >= 4096
  encrypted is (flags % 4096) >= 2048
  indexed is (flags % 8192) >= 4096
  inline is (flags % 536870912) >= 268435456
  folded is (flags % 2147483648) >= 1073741824
  simple is not ((encrypted or indexed) or (inline or folded))
  (typed and (not extra)) and simple

value is fn ((total : Int, scale : Int)) -> Int
  total

little is fn ((bytes : List Int, start : Int, width : Int)) -> Int
  field is bytes select-index (start .. (start + width))
  value (field fold (0, 1) { (n, scale), b } (n + (scale * b), scale * 256))

matches is fn (expected : Int, measured : Int) -> Integrity
  expected = measured
    true then VerifiedLeaf
    false then WrongChecksum

measure is fn ((seed : Int, expected : Int), bytes : List Int) -> Integrity
  checksums crc32c crc32c (seed, bytes)
    None then InvalidBlock
    Some residue then matches (expected, residue)

check-tail is fn ((seed : Int, end : Int, bytes : List Int), tail : List Int) -> Integrity
  octets is tail fold true { ok, b } ok and ((b >= 0) and (b < 256))
  reserved is ((little (tail, 0, 4)) = 0) and ((little (tail, 6, 1)) = 0)
  marker is ((little (tail, 4, 2)) = 12) and ((little (tail, 7, 1)) = 222)
  octets and (reserved and marker)
    false then InvalidTail
    true then measure ((seed, little (tail, 8, 4)), bytes select-index (0 .. end))

check-format is fn ((size : Int, features : Int, flags : Int, seed : Int), bytes : List Int) -> Integrity
  end is size - 12
  plain? (features, flags)
    false then UnsupportedDirectory
    true then check-tail ((seed, end, bytes), bytes select-index (end .. size))

pub inspect is fn ((size : Int, features : Int, flags : Int, seed : Int), bytes : List Int) -> Integrity
  exact is (valid-size? size) and ((entry-count bytes) = size)
  words is ((features >= 0) and (features < 4294967296)) and ((flags >= 0) and (flags < 4294967296))
  exact and words
    false then InvalidBlock
    true then check-format ((size, features, flags, seed), bytes)

# TK-DEC-474. Consume a record area in one forward pass. A row is
# (inode, exclusive byte end, file type hint, name). Retain an empty
# row for each unused slot until the first two positions are checked.
Scan is Union
  InvalidRecord
  Header : (Int, List Int, List (Int, Int, Int, List Int))
  Name : (Int, Int, Int, Int, Int, List Int, List (Int, Int, Int, List Int))
  Skip : (Int, Int, List (Int, Int, Int, List Int))

begin-header is fn (offset : Int, rows : List (Int, Int, Int, List Int)) -> Scan
  empty : List Int is Empty
  Header (offset, empty, rows)

padding is fn ((end : Int, count : Int, rows : List (Int, Int, Int, List Int))) -> Scan
  count = 0
    true then begin-header (end, rows)
    false then Skip (end, count, rows)

slot is fn (
  (inode : Int, end : Int, kind : Int, length : Int, width : Int),
  rows : List (Int, Int, Int, List Int)
) -> Scan
  empty : List Int is Empty
  inode = 0
    true then padding (end, width - 8, rows append (0, end, 0, empty))
    false then Name (inode, end, kind, length, (width - 8) - length, empty, rows)

# A full-block length or a high length bit cannot fit before the
# 12-byte checksum tail, even in a 64 KiB block.
start-record is fn (
  (start : Int, bytes : List Int, rows : List (Int, Int, Int, List Int)),
  (inodes : Int, limit : Int)
) -> Scan
  inode is little (bytes, 0, 4)
  width is little (bytes, 4, 2)
  length is little (bytes, 6, 1)
  kind is little (bytes, 7, 1)
  end is start + width
  aligned is (width >= 12) and ((width % 4) = 0)
  fits is (end <= limit) and ((8 + length) <= width)
  valid is (inode = 0) or ((length > 0) and (kind < 8))
  (aligned and fits) and (valid and (inode <= inodes))
    false then InvalidRecord
    true then slot ((inode, end, kind, length, width), rows)

read-header is fn (
  (start : Int, bytes : List Int, rows : List (Int, Int, Int, List Int)),
  (byte : Int, inodes : Int, limit : Int)
) -> Scan
  fields is bytes append byte
  (entry-count fields) = 8
    false then Header (start, fields, rows)
    true then start-record ((start, fields, rows), (inodes, limit))

read-name is fn (
  (inode : Int, end : Int, kind : Int, left : Int, skip : Int, name : List Int, rows : List (Int, Int, Int, List Int)),
  byte : Int
) -> Scan
  (byte = 0) or (byte = 47)
    true then InvalidRecord
    false then extend ((inode, end, kind, left, skip), (name append byte, rows))

extend is fn (
  (inode : Int, end : Int, kind : Int, left : Int, skip : Int),
  (name : List Int, rows : List (Int, Int, Int, List Int))
) -> Scan
  left = 1
    false then Name (inode, end, kind, left - 1, skip, name, rows)
    true then padding (end, skip, rows append (inode, end, kind, name))

skip-byte is fn ((end : Int, left : Int, rows : List (Int, Int, Int, List Int))) -> Scan
  padding (end, left - 1, rows)

advance is fn (scan : Scan, (byte : Int, inodes : Int, limit : Int)) -> Scan
  scan
    InvalidRecord then InvalidRecord
    Header fields then read-header (fields, (byte, inodes, limit))
    Name fields then read-name (fields, byte)
    Skip fields then skip-byte fields

finished is fn (
  (offset : Int, header : List Int, rows : List (Int, Int, Int, List Int)), limit : Int
) -> Optional List (Int, Int, Int, List Int)
  absent : Optional List (Int, Int, Int, List Int) is None
  (offset = limit) and ((entry-count header) = 0)
    true then Some rows
    false then absent

scan-records is fn ((inodes : Int, limit : Int), bytes : List Int) -> Optional List (Int, Int, Int, List Int)
  absent : Optional List (Int, Int, Int, List Int) is None
  empty : List (Int, Int, Int, List Int) is Empty
  initial is begin-header (0, empty)
  final is bytes fold initial { state, b } advance (state, (b, inodes, limit))
  final
    Header fields then finished (fields, limit)
    otherwise absent

# This projection checks the record layout alone. A caller must
# separately verify the block and root identity before using any name.
pub records is fn (inodes : Int, bytes : List Int) -> Optional List (Int, Int, Int, List Int)
  absent : Optional List (Int, Int, Int, List Int) is None
  limit is entry-count bytes
  size is (limit >= 12) and (limit <= 65524)
  count is (inodes >= 2) and (inodes < 4294967296)
  octets is bytes fold true { ok, b } ok and ((b >= 0) and (b < 256))
  count and (size and octets)
    false then absent
    true then scan-records ((inodes, limit), bytes)

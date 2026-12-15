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
  reserved is ((word (bytes, 20)) = 0) and (zero? (bytes select-index (92 .. (entry-count bytes))))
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
  (signature? bytes) and (checksum? bytes)
    false then absent
    true then layout (dimensions, bytes)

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

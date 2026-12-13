use language (version is v0.1)

# LK-X64-STAT-LAYOUT-001, TK-X64-BOOT-STAT-001. This profile has no
# special device or timestamp payloads. Validate all fields before packing.
unsigned-wide? is fn (value : Int) -> Boolean
  (value >= 0) and (value < 18446744073709551616)

unsigned-narrow? is fn (value : Int) -> Boolean
  (value >= 0) and (value < 4294967296)

nonnegative-signed? is fn (value : Int) -> Boolean
  (value >= 0) and (value < 9223372036854775808)

append-low is fn (bytes : List Int, (rest : Int, low : Int)) -> (List Int, Int)
  (bytes append low, rest)

written is fn (bytes : List Int, rest : Int) -> List Int
  bytes

field is fn (bytes : List Int, (value : Int, width : Int)) -> List Int
  places is collect (0 iterate ({ i } i + 1) take-while ({ i } i < width))
  result is places fold (bytes, value) { (output, rest), i } append-low (output, rest /% 256)
  written result

pack is fn ((device : Int, inode : Int, mode : Int, links : Int, uid : Int, gid : Int, size : Int, preferred : Int, blocks : Int)) -> List Int
  empty : List Int is Empty
  identity is field (field (empty, (device, 8)), (inode, 8))
  kind is field (field (identity, (links, 8)), (mode, 4))
  ownership is field (field (kind, (uid, 4)), (gid, 4))
  padding is field (ownership, (0, 4))
  special is field (padding, (0, 8))
  length is field (special, (size, 8))
  storage is field (field (length, (preferred, 8)), (blocks, 8))
  # The final 72 bytes hold six zero timestamp fields and three reserved words.
  field (storage, (0, 72))

checked-stat is fn ((device : Int, inode : Int, mode : Int, links : Int, uid : Int, gid : Int, size : Int, preferred : Int, blocks : Int)) -> Optional List Int
  absent : Optional List Int is None
  identity is (unsigned-wide? device) and ((unsigned-wide? inode) and (unsigned-wide? links))
  ownership is (unsigned-narrow? mode) and ((unsigned-narrow? uid) and (unsigned-narrow? gid))
  block-size is (preferred > 0) and (nonnegative-signed? preferred)
  storage is block-size and ((nonnegative-signed? size) and (nonnegative-signed? blocks))
  (identity and ownership) and storage
    true then Some (pack (device, inode, mode, links, uid, gid, size, preferred, blocks))
    false then absent

pub encode-boot-stat is fn (attributes : Optional (Int, Int, Int, Int, Int, Int, Int, Int, Int)) -> Optional List Int
  absent : Optional List Int is None
  attributes
    None then absent
    Some fields then checked-stat fields

# TK-X64-STAT-AT-001. Preserve the empty-name decision separately.
direct-stat? is fn (fd : Optional Int) -> Boolean
  fd
    None then false
    Some number then number < 2147483648

# The path mask admits bits 8, 11, 12, 13 and 14 (0x7900).
stat-options is fn (fd : Optional Int, low : Int) -> Optional (Optional Int, Boolean, Boolean, Boolean)
  allow-empty is (low % 8192) >= 4096
  accepted is ((low % 256) = 0) and (((low % 2048) < 512) and (low < 32768))
  direct is direct-stat? fd
  Some (fd, allow-empty, accepted, accepted or (direct and allow-empty))

stat-base? is fn (base : Record (current : Boolean, descriptor : Optional Int)) -> Boolean
  base descriptor
    None then base current
    Some fd then (not (base current)) and ((fd >= 0) and (fd < 4294967296))

pub boot-stat-at is fn (base : Record (current : Boolean, descriptor : Optional Int), flags : Int) -> Optional (Optional Int, Boolean, Boolean, Boolean)
  invalid : Optional (Optional Int, Boolean, Boolean, Boolean) is None
  (stat-base? base) and ((flags >= 0) and (flags < 18446744073709551616))
    false then invalid
    true then stat-options (base descriptor, flags % 4294967296)

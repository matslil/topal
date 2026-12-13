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

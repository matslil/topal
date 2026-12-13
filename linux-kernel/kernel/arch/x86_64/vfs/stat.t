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

# TK-X64-STAT-DELIVERY-001. Keep the error, unavailable observation
# and complete private candidate distinct until the owner responds.
pub StatPreparation is Union
  StatFailure : Int
  StatCandidate : List Int
  NoStatRecord

stat-error? is fn (code : Int) -> Boolean
  name is (code = -2) or ((code = -20) or (code = -36))
  name or ((code = -9) or ((code = -14) or (code = -22)))

stat-failure is fn (code : Int, attributes : Optional (Int, Int, Int, Int, Int, Int, Int, Int, Int)) -> StatPreparation
  attributes
    Some fields then NoStatRecord
    None then checked-failure code

checked-failure is fn (code : Int) -> StatPreparation
  stat-error? code
    true then StatFailure code
    false then NoStatRecord

stat-candidate is fn (encoded : Optional List Int) -> StatPreparation
  encoded
    None then NoStatRecord
    Some bytes then complete-stat bytes

complete-stat is fn (bytes : List Int) -> StatPreparation
  (entry-count bytes) = 144
    true then StatCandidate bytes
    false then NoStatRecord

stat-capacity is fn (fields : (Int, Int, Int, Int, Int, Int, Int, Int, Int), size : Int) -> StatPreparation
  size
    < 0 then NoStatRecord
    < 144 then StatFailure (-14)
    >= 18446744073709551616 then NoStatRecord
    otherwise stat-candidate (checked-stat fields)

pub boot-prepare-stat is fn ((failure : Optional Int, attributes : Optional (Int, Int, Int, Int, Int, Int, Int, Int, Int)), writable : Optional Int) -> StatPreparation
  failure
    Some code then stat-failure (code, attributes)
    None then prepare-local (attributes, writable)

prepare-local is fn (attributes : Optional (Int, Int, Int, Int, Int, Int, Int, Int, Int), writable : Optional Int) -> StatPreparation
  attributes
    None then NoStatRecord
    Some fields then prepare-attributes (fields, writable)

prepare-attributes is fn (fields : (Int, Int, Int, Int, Int, Int, Int, Int, Int), writable : Optional Int) -> StatPreparation
  writable
    None then NoStatRecord
    Some size then stat-capacity (fields, size)

# Supply these bytes only to the transfer owner.
pub boot-stat-transfer is fn (prepared : StatPreparation) -> Optional List Int
  absent : Optional List Int is None
  prepared
    StatCandidate bytes then Some bytes
    otherwise absent

stat-without-output is fn (result : Optional Int) -> Record (number : Optional Int, bytes : Optional List Int)
  absent : Optional List Int is None
  (number is result, bytes is absent)

unconfirmed-stat is fn () -> Record (number : Optional Int, bytes : Optional List Int)
  absent : Optional Int is None
  stat-without-output absent

stat-without-receipt is fn (prepared : StatPreparation) -> Record (number : Optional Int, bytes : Optional List Int)
  prepared
    StatFailure code then stat-without-output (Some code)
    otherwise unconfirmed-stat ()

match-stat is fn (expected : List Int, received : List Int) -> Record (number : Optional Int, bytes : Optional List Int)
  expected = received
    true then (number is Some 0, bytes is Some expected)
    false then unconfirmed-stat ()

stat-with-receipt is fn (prepared : StatPreparation, received : List Int) -> Record (number : Optional Int, bytes : Optional List Int)
  prepared
    StatCandidate bytes then match-stat (bytes, received)
    otherwise unconfirmed-stat ()

pub boot-finish-stat is fn (prepared : StatPreparation, receipt : Optional List Int) -> Record (number : Optional Int, bytes : Optional List Int)
  receipt
    None then stat-without-receipt prepared
    Some received then stat-with-receipt (prepared, received)

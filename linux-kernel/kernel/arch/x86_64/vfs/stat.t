use language (version is v0.1)

# LK-X64-STAT-LAYOUT-001, TK-X64-BOOT-STAT-001. Only the console
# has a special device number. Mounted owners supply their times.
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

stat-header is fn ((device : Int, inode : Int, mode : Int, links : Int, uid : Int, gid : Int, size : Int, preferred : Int, blocks : Int), rdev : Int) -> List Int
  empty : List Int is Empty
  identity is field (field (empty, (device, 8)), (inode, 8))
  kind is field (field (identity, (links, 8)), (mode, 4))
  ownership is field (field (kind, (uid, 4)), (gid, 4))
  padding is field (ownership, (0, 4))
  special is field (padding, (rdev, 8))
  length is field (special, (size, 8))
  field (field (length, (preferred, 8)), (blocks, 8))

stat-fields? is fn ((device : Int, inode : Int, mode : Int, links : Int, uid : Int, gid : Int, size : Int, preferred : Int, blocks : Int), rdev : Int) -> Boolean
  identity is (unsigned-wide? device) and ((unsigned-wide? inode) and (unsigned-wide? links))
  ownership is (unsigned-narrow? mode) and ((unsigned-narrow? uid) and (unsigned-narrow? gid))
  block-size is (preferred > 0) and (nonnegative-signed? preferred)
  storage is block-size and ((nonnegative-signed? size) and (nonnegative-signed? blocks))
  (identity and ownership) and (storage and (unsigned-narrow? rdev))

checked-stat is fn (fields : (Int, Int, Int, Int, Int, Int, Int, Int, Int), rdev : Int) -> Optional List Int
  absent : Optional List Int is None
  # The boot and console profiles keep zero times and reserved words.
  stat-fields? (fields, rdev)
    true then Some (field (stat-header (fields, rdev), (0, 72)))
    false then absent

pub encode-boot-stat is fn (attributes : Optional (Int, Int, Int, Int, Int, Int, Int, Int, Int)) -> Optional List Int
  absent : Optional List Int is None
  attributes
    None then absent
    Some fields then checked-stat (fields, 0)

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

# TK-X64-STAT-LINK-001. Keep the final follow choice even when a
# saved copy error or empty selection will decide the result.
stat-choice is fn ((fd : Optional Int, empty : Boolean, named : Boolean, direct : Boolean), follow : Boolean) -> Optional (Optional Int, Boolean, Boolean, Boolean, Boolean)
  Some (fd, empty, named, direct, follow)

pub boot-linked-stat-at is fn (base : Record (current : Boolean, descriptor : Optional Int), flags : Int) -> Optional (Optional Int, Boolean, Boolean, Boolean, Boolean)
  absent : Optional (Optional Int, Boolean, Boolean, Boolean, Boolean) is None
  boot-stat-at (base, flags)
    None then absent
    Some data then stat-choice (data, (flags % 512) < 256)

pub boot-stat-name is fn () -> Optional (Optional Int, Boolean, Boolean, Boolean, Boolean)
  absent : Optional Int is None
  boot-linked-stat-at ((current is true, descriptor is absent), 0)

pub boot-lstat-name is fn () -> Optional (Optional Int, Boolean, Boolean, Boolean, Boolean)
  absent : Optional Int is None
  boot-linked-stat-at ((current is true, descriptor is absent), 256)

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

stat-capacity is fn ((fields : (Int, Int, Int, Int, Int, Int, Int, Int, Int), rdev : Int, size : Int)) -> StatPreparation
  size
    < 0 then NoStatRecord
    < 144 then StatFailure (-14)
    >= 18446744073709551616 then NoStatRecord
    otherwise stat-candidate (checked-stat (fields, rdev))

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
    Some size then stat-capacity (fields, 0, size)

# TK-X64-MOUNT-STAT-001. A normalized time has signed seconds and
# a nonnegative subsecond fraction even before the epoch.
stat-time? is fn (seconds : Int, nanos : Int) -> Boolean
  signed is (seconds >= -9223372036854775808) and (seconds < 9223372036854775808)
  signed and ((nanos >= 0) and (nanos < 1000000000))

stat-times? is fn ((access : Int, a-ns : Int, modified : Int, m-ns : Int, changed : Int, c-ns : Int)) -> Boolean
  (stat-time? (access, a-ns)) and ((stat-time? (modified, m-ns)) and (stat-time? (changed, c-ns)))

seconds-bits is fn (seconds : Int) -> Int
  seconds < 0
    true then seconds + 18446744073709551616
    false then seconds

append-time is fn (bytes : List Int, (seconds : Int, nanos : Int)) -> List Int
  field (field (bytes, (seconds-bits seconds, 8)), (nanos, 8))

with-times is fn (header : List Int, (access : Int, a-ns : Int, modified : Int, m-ns : Int, changed : Int, c-ns : Int)) -> List Int
  first is append-time (header, (access, a-ns))
  second is append-time (first, (modified, m-ns))
  third is append-time (second, (changed, c-ns))
  field (third, (0, 24))

mounted-header? is fn ((device : Int, inode : Int, mode : Int, links : Int, uid : Int, gid : Int, size : Int, preferred : Int, blocks : Int)) -> Boolean
  visible is (unsigned-narrow? device) and ((inode > 0) and (links > 0))
  visible and (stat-fields? ((device, inode, mode, links, uid, gid, size, preferred, blocks), 0))

mounted-capacity is fn ((fields : (Int, Int, Int, Int, Int, Int, Int, Int, Int), times : (Int, Int, Int, Int, Int, Int)), size : Int) -> StatPreparation
  size
    < 0 then NoStatRecord
    < 144 then StatFailure (-14)
    >= 18446744073709551616 then NoStatRecord
    otherwise complete-stat (with-times (stat-header (fields, 0), times))

prepare-mounted is fn ((fields : (Int, Int, Int, Int, Int, Int, Int, Int, Int), times : (Int, Int, Int, Int, Int, Int)), writable : Optional Int) -> StatPreparation
  writable
    None then NoStatRecord
    Some size then check-mounted ((fields, times), size)

check-mounted is fn ((fields : (Int, Int, Int, Int, Int, Int, Int, Int, Int), times : (Int, Int, Int, Int, Int, Int)), size : Int) -> StatPreparation
  (mounted-header? fields) and (stat-times? times)
    false then NoStatRecord
    true then mounted-capacity ((fields, times), size)

mount-failure is fn (failure : Optional Int) -> StatPreparation
  failure
    None then NoStatRecord
    Some code then mount-error code

mount-error is fn (code : Int) -> StatPreparation
  code = -40
    true then StatFailure code
    false then checked-failure code

mount-selection is fn ((failure : Optional Int, writable : Optional Int), attributes : ((Int, Int, Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int))) -> StatPreparation
  failure
    Some code then NoStatRecord
    None then prepare-mounted (attributes, writable)

pub boot-prepare-mounted-stat is fn ((failure : Optional Int, attributes : Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int))), writable : Optional Int) -> StatPreparation
  attributes
    None then mount-failure failure
    Some data then mount-selection ((failure, writable), data)

# TK-DEC-556. Only a table-confirmed absence can precede the
# destination check with EBADF. A stale serial gives no decision.
range-absent is fn (
  source : Record (missing : Boolean, owner : Optional (Int, Int), reference : Optional (Int, Int))
) -> StatPreparation
  clear is (absent-pair? (source owner)) and (absent-pair? (source reference))
  (source missing) and clear
    true then StatFailure (-9)
    false then NoStatRecord

absent-pair? is fn (value : Optional (Int, Int)) -> Boolean
  value
    None then true
    Some pair then false

range-owner? is fn ((owner : Int, status : Int), (id : Int, serial : Int)) -> Boolean
  ((owner = id) and (id > 0)) and ((serial > 0) and (unsigned-narrow? status))

range-reference? is fn (owner : (Int, Int), reference : Optional (Int, Int)) -> Boolean
  reference
    None then false
    Some pair then range-owner? (owner, pair)

range-source? is fn (
  source : Record (missing : Boolean, owner : Optional (Int, Int), reference : Optional (Int, Int))
) -> Boolean
  source owner
    None then false
    Some owner then (not (source missing)) and (range-reference? (owner, source reference))

slot-stat-type? is fn (
  (device : Int, inode : Int, mode : Int, links : Int, uid : Int, gid : Int, size : Int, preferred : Int, blocks : Int),
  kind : Int
) -> Boolean
  (mode >= kind) and (mode < (kind + 4096))

slot-stat-candidate is fn (
  (live : Boolean, kind : Int, writable : Optional Int),
  (fields : (Int, Int, Int, Int, Int, Int, Int, Int, Int), times : (Int, Int, Int, Int, Int, Int))
) -> StatPreparation
  live and (slot-stat-type? (fields, kind))
    false then NoStatRecord
    true then prepare-mounted ((fields, times), writable)

prepare-slot-stat is fn (
  (source : Record (missing : Boolean, owner : Optional (Int, Int), reference : Optional (Int, Int)),
   attributes : Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int))),
  (kind : Int, writable : Optional Int)
) -> StatPreparation
  attributes
    None then range-absent source
    Some observation then slot-stat-candidate ((range-source? source, kind, writable), observation)

pub boot-prepare-range-stat is fn (
  (source : Record (missing : Boolean, owner : Optional (Int, Int), reference : Optional (Int, Int)),
   attributes : Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int))),
  writable : Optional Int
) -> StatPreparation
  prepare-slot-stat ((source, attributes), (32768, writable))

# TK-DEC-563. The description owner establishes the directory type
# before the adapter checks the record and destination.
pub boot-prepare-directory-stat is fn (
  (source : Record (missing : Boolean, owner : Optional (Int, Int), reference : Optional (Int, Int)),
   attributes : Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int))),
  writable : Optional Int
) -> StatPreparation
  prepare-slot-stat ((source, attributes), (16384, writable))

# TK-DEC-557. Only an admitted slot reaches the regular owner.
# A relative child needs a directory even when the file is readable.
range-slot? is fn (selected : Optional Int, confirmed : Optional Int) -> Boolean
  selected
    None then false
    Some fd then (unsigned-narrow? fd) and (confirmed = (Some fd))

range-base is fn (
  source : Record (missing : Boolean, owner : Optional (Int, Int), reference : Optional (Int, Int))
) -> StatPreparation
  range-source? source
    true then StatFailure (-20)
    false then range-absent source

range-relative is fn (
  source : Record (missing : Boolean, owner : Optional (Int, Int), reference : Optional (Int, Int)),
  attributes : Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int))
) -> StatPreparation
  attributes
    None then range-base source
    Some observation then NoStatRecord

range-selected is fn (
  (direct : Boolean, source : Record (missing : Boolean, owner : Optional (Int, Int), reference : Optional (Int, Int))),
  (attributes : Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int)), writable : Optional Int)
) -> StatPreparation
  direct
    true then boot-prepare-range-stat ((source, attributes), writable)
    false then range-relative (source, attributes)

pub boot-prepare-range-stat-at is fn (
  (choice : Record (descriptor : Optional Int, direct : Boolean),
   source : Record (descriptor : Optional Int, missing : Boolean, owner : Optional (Int, Int), reference : Optional (Int, Int))),
  delivery : (Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int)), Optional Int)
) -> StatPreparation
  slot is (missing is source missing, owner is source owner, reference is source reference)
  range-slot? (choice descriptor, source descriptor)
    false then NoStatRecord
    true then range-selected ((choice direct, slot), delivery)

pub boot-prepare-directory-stat-at is fn (
  (choice : Record (descriptor : Optional Int, direct : Boolean),
   source : Record (descriptor : Optional Int, missing : Boolean, owner : Optional (Int, Int), reference : Optional (Int, Int))),
  (attributes : Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int)), writable : Optional Int)
) -> StatPreparation
  slot is (missing is source missing, owner is source owner, reference is source reference)
  (choice direct) and (range-slot? (choice descriptor, source descriptor))
    false then NoStatRecord
    true then boot-prepare-directory-stat ((slot, attributes), writable)

# TK-X64-CONSOLE-STAT-001, LK-X64-STAT-DEVICE-001. ttyS0 is 4:64.
console-capacity is fn (writable : Optional Int) -> StatPreparation
  fields is (0, 1, 8576, 1, 0, 0, 0, 4096, 0)
  writable
    None then NoStatRecord
    Some size then stat-capacity (fields, 4 * 256 + 64, size)

console-result is fn (direct : Boolean, writable : Optional Int) -> StatPreparation
  direct
    false then StatFailure (-20)
    true then console-capacity writable

pub boot-prepare-console-stat is fn ((choice : Record (missing : Boolean, console : Boolean), direct : Boolean), writable : Optional Int) -> StatPreparation
  (choice missing) = (choice console)
    true then NoStatRecord
    false then console-resolved ((choice missing, direct), writable)

console-resolved is fn ((missing : Boolean, direct : Boolean), writable : Optional Int) -> StatPreparation
  missing
    true then StatFailure (-9)
    false then console-result (direct, writable)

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

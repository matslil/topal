use language (version is v0.1)
use library firmware (version is v0.1)

# TK-LINUX-BOOT-FDT-001. This is the Linux checksum convention for
# the whole flat boot image, independent of property enumeration.
# XOR with the 32-bit polynomial using exact integers. For each run
# of set bits i through j, x % 2^(j+1) - x % 2^i selects those bits.
# x XOR p = x + p - 2 * (x AND p). All divisors are positive constants.
reduce-polynomial is fn (x : Int) -> Int
  # 0x04c11db7 has runs 0-2, 4-5, 7-8, 10-12, 16, 22-23 and 26.
  low is (x % 8) + ((x % 64) - (x % 16))
  middle is ((x % 512) - (x % 128)) + ((x % 8192) - (x % 1024))
  upper is ((x % 131072) - (x % 65536)) + ((x % 16777216) - (x % 4194304))
  high is (x % 134217728) - (x % 67108864)
  (x + 79764919) - (2 * (low + middle + upper + high))

next-bit is fn (value : Int, input : Boolean) -> Int
  high is value >= 2147483648
  shifted is (2 * value) % 4294967296
  high xor input
    true then reduce-polynomial shifted
    false then shifted

remainder is fn ((value : Int, rest : Int)) -> Int
  value

next-byte is fn (value : Int, byte : Int) -> Int
  steps : List Int is Entry (7, Entry (6, Entry (5, Entry (4, Entry (3, Entry (2, Entry (1, Entry (0, Empty))))))))
  result is steps fold (value, byte) { (current, rest), index } (next-bit (current, rest >= 128), (2 * rest) % 256)
  remainder result

checksum is fn (bytes : List Int) -> Int
  bytes fold 4294967295 { value, byte } next-byte (value, byte)

pub fdt-crc is fn (bytes : List Int) -> Optional Int
  absent : Optional Int is None
  valid is bytes fold true { ok, byte } ok and ((byte >= 0) and (byte <= 255))
  valid
    true then Some (checksum bytes)
    false then absent

# The boot owner supplies the previously recorded reference for the
# sanitized image. The fresh calculation never replaces that reference.
pub BootFdt is Union
  NoBootFdt
  MissingFdtEvidence
  InvalidFdt
  ChangedFdt
  BootFdtFile : (Int, List Int)

validated is fn ((id : Int, bytes : List Int)) -> BootFdt
  firmware device-tree decode bytes
    None then InvalidFdt
    Some tree then BootFdtFile (id, bytes)

check-current is fn ((id : Int, bytes : List Int), reference : Int) -> BootFdt
  fdt-crc bytes
    None then InvalidFdt
    Some measured then compare-crc ((id, bytes), measured = reference)

compare-crc is fn (image : (Int, List Int), matches : Boolean) -> BootFdt
  matches
    false then ChangedFdt
    true then validated image

check-reference is fn ((id : Int, bytes : List Int), reference : Optional Int) -> BootFdt
  reference
    None then MissingFdtEvidence
    Some crc then check-fields ((id, bytes), crc)

check-fields is fn ((id : Int, bytes : List Int), crc : Int) -> BootFdt
  (id > 0) and ((crc >= 0) and (crc < 4294967296))
    false then MissingFdtEvidence
    true then check-current ((id, bytes), crc)

pub boot-fdt is fn (id : Int, (reference : Optional Int, current : Optional List Int)) -> BootFdt
  current
    None then NoBootFdt
    Some bytes then check-reference ((id, bytes), reference)

use language (version is v0.1)
use library firmware (version is v0.1)

# TK-LINUX-BOOT-FDT-001. This is the Linux checksum convention for
# the whole flat boot image, independent of property enumeration.
# The shift register is four groups of eight coefficients, most
# significant first. Fold the input into these immutable bits. Only
# the final conversion needs to construct the full numeric residue.
Crc is Union
  Register : (Boolean, Boolean, Boolean, Boolean, Boolean, Boolean, Boolean, Boolean, Boolean, Boolean, Boolean, Boolean, Boolean, Boolean, Boolean, Boolean, Boolean, Boolean, Boolean, Boolean, Boolean, Boolean, Boolean, Boolean, Boolean, Boolean, Boolean, Boolean, Boolean, Boolean, Boolean, Boolean)

shift is fn (
  (b31 : Boolean, b30 : Boolean, b29 : Boolean, b28 : Boolean, b27 : Boolean, b26 : Boolean, b25 : Boolean, b24 : Boolean, b23 : Boolean, b22 : Boolean, b21 : Boolean, b20 : Boolean, b19 : Boolean, b18 : Boolean, b17 : Boolean, b16 : Boolean, b15 : Boolean, b14 : Boolean, b13 : Boolean, b12 : Boolean, b11 : Boolean, b10 : Boolean, b9 : Boolean, b8 : Boolean, b7 : Boolean, b6 : Boolean, b5 : Boolean, b4 : Boolean, b3 : Boolean, b2 : Boolean, b1 : Boolean, b0 : Boolean),
  input : Boolean
) -> Crc
  # The leading coefficient cancels. XOR feedback into positions
  # 26, 23, 22, 16, 12, 11, 10, 8, 7, 5, 4, 2, 1, 0 (0x04c11db7).
  feedback is b31 xor input
  Register (
    b30, b29, b28, b27, b26, b25 xor feedback, b24, b23,
    b22 xor feedback, b21 xor feedback, b20, b19, b18, b17, b16, b15 xor feedback,
    b14, b13, b12, b11 xor feedback, b10 xor feedback, b9 xor feedback, b8, b7 xor feedback,
    b6 xor feedback, b5, b4 xor feedback, b3 xor feedback, b2, b1 xor feedback, b0 xor feedback, feedback
  )

next-bit is fn (value : Crc, input : Boolean) -> Crc
  value
    Register bits then shift (bits, input)

next-byte is fn (value : Crc, byte : Int) -> Crc
  a is next-bit (value, byte >= 128)
  b is next-bit (a, (byte % 128) >= 64)
  c is next-bit (b, (byte % 64) >= 32)
  d is next-bit (c, (byte % 32) >= 16)
  e is next-bit (d, (byte % 16) >= 8)
  f is next-bit (e, (byte % 8) >= 4)
  g is next-bit (f, (byte % 4) >= 2)
  next-bit (g, (byte % 2) = 1)

coefficient is fn (bit : Boolean, weight : Int) -> Int
  bit
    true then weight
    false then 0

octet is fn ((a : Boolean, b : Boolean, c : Boolean, d : Boolean, e : Boolean, f : Boolean, g : Boolean, h : Boolean)) -> Int
  high is ((coefficient (a, 128)) + (coefficient (b, 64))) + ((coefficient (c, 32)) + (coefficient (d, 16)))
  low is ((coefficient (e, 8)) + (coefficient (f, 4))) + ((coefficient (g, 2)) + (coefficient (h, 1)))
  high + low

residue is fn ((b31 : Boolean, b30 : Boolean, b29 : Boolean, b28 : Boolean, b27 : Boolean, b26 : Boolean, b25 : Boolean, b24 : Boolean, b23 : Boolean, b22 : Boolean, b21 : Boolean, b20 : Boolean, b19 : Boolean, b18 : Boolean, b17 : Boolean, b16 : Boolean, b15 : Boolean, b14 : Boolean, b13 : Boolean, b12 : Boolean, b11 : Boolean, b10 : Boolean, b9 : Boolean, b8 : Boolean, b7 : Boolean, b6 : Boolean, b5 : Boolean, b4 : Boolean, b3 : Boolean, b2 : Boolean, b1 : Boolean, b0 : Boolean)) -> Int
  a is octet (b31, b30, b29, b28, b27, b26, b25, b24)
  b is octet (b23, b22, b21, b20, b19, b18, b17, b16)
  c is octet (b15, b14, b13, b12, b11, b10, b9, b8)
  d is octet (b7, b6, b5, b4, b3, b2, b1, b0)
  first-half is (a * 256) + b
  second-half is (c * 256) + d
  (first-half * 65536) + second-half

checksum is fn (bytes : List Int) -> Int
  initial is Register (true, true, true, true, true, true, true, true, true, true, true, true, true, true, true, true, true, true, true, true, true, true, true, true, true, true, true, true, true, true, true, true)
  final is bytes fold initial { state, byte } next-byte (state, byte)
  final
    Register bits then residue bits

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

file-identity is fn ((id : Int, bytes : List Int)) -> Optional (Int, Int)
  size : Int is entry-count bytes
  Some (id, size)

pub fdt-object is fn (file : BootFdt) -> Optional (Int, Int)
  absent : Optional (Int, Int) is None
  file
    BootFdtFile image then file-identity image
    otherwise absent

# The lookup and the access decision must identify the same object as
# the retained bytes. The owner pins all three to one generation.
file-matches? is fn (expected : (Int, Boolean, Int, Int, Int), facts : Optional (Int, Boolean, Int, Int, Int)) -> Boolean
  facts
    None then false
    Some row then row = expected

permitted? is fn (id : Int, access : Optional (Int, Boolean)) -> Boolean
  access
    None then false
    Some decision then decision = (id, true)

checked-backing is fn (
  (id : Int, bytes : List Int),
  (facts : Optional (Int, Boolean, Int, Int, Int), access : Optional (Int, Boolean))
) -> Optional List Int
  absent : Optional List Int is None
  size : Int is entry-count bytes
  matches is file-matches? ((id, false, size, 256, 1), facts)
  matches and (permitted? (id, access))
    true then Some bytes
    false then absent

pub fdt-backing is fn (
  file : BootFdt,
  request : (Optional (Int, Boolean, Int, Int, Int), Optional (Int, Boolean))
) -> Optional List Int
  absent : Optional List Int is None
  file
    BootFdtFile image then checked-backing (image, request)
    otherwise absent

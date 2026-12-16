use language (version is v0.1)

# TK-DEC-456. Raw CRC-32C, least significant bit first. The caller
# supplies the initial register. No complement at either boundary.
Register is Union
  Bits32 : (Boolean, Boolean, Boolean, Boolean, Boolean, Boolean, Boolean, Boolean, Boolean, Boolean, Boolean, Boolean, Boolean, Boolean, Boolean, Boolean, Boolean, Boolean, Boolean, Boolean, Boolean, Boolean, Boolean, Boolean, Boolean, Boolean, Boolean, Boolean, Boolean, Boolean, Boolean, Boolean)

initial is fn (seed : Int) -> Register
  Bits32 (
    (seed % 2) >= 1, (seed % 4) >= 2, (seed % 8) >= 4, (seed % 16) >= 8,
    (seed % 32) >= 16, (seed % 64) >= 32, (seed % 128) >= 64, (seed % 256) >= 128,
    (seed % 512) >= 256, (seed % 1024) >= 512, (seed % 2048) >= 1024, (seed % 4096) >= 2048,
    (seed % 8192) >= 4096, (seed % 16384) >= 8192, (seed % 32768) >= 16384, (seed % 65536) >= 32768,
    (seed % 131072) >= 65536, (seed % 262144) >= 131072, (seed % 524288) >= 262144, (seed % 1048576) >= 524288,
    (seed % 2097152) >= 1048576, (seed % 4194304) >= 2097152, (seed % 8388608) >= 4194304, (seed % 16777216) >= 8388608,
    (seed % 33554432) >= 16777216, (seed % 67108864) >= 33554432, (seed % 134217728) >= 67108864, (seed % 268435456) >= 134217728,
    (seed % 536870912) >= 268435456, (seed % 1073741824) >= 536870912, (seed % 2147483648) >= 1073741824, (seed % 4294967296) >= 2147483648
  )

# Zero padding has eight clear input bits. Avoid the eight remainder
# calculations while still advancing the register for every octet.
input-bits is fn (byte : Int) -> (Boolean, Boolean, Boolean, Boolean, Boolean, Boolean, Boolean, Boolean)
  byte = 0
    true then (false, false, false, false, false, false, false, false)
    false then (
      (byte % 2) >= 1, (byte % 4) >= 2, (byte % 8) >= 4, (byte % 16) >= 8,
      (byte % 32) >= 16, (byte % 64) >= 32, (byte % 128) >= 64, byte >= 128
    )

# Eight successive shifts by one with feedback polynomial 0x82F63B78.
# f0..f7 are the low bit xor the next input bit at each shift.
# Output bit i starts with b(i+8) or zero. Include fj when bit
# i+7-j of the polynomial is set. Pairs share adjacent xor terms.
step is fn (
  (b0 : Boolean, b1 : Boolean, b2 : Boolean, b3 : Boolean, b4 : Boolean, b5 : Boolean, b6 : Boolean, b7 : Boolean, b8 : Boolean, b9 : Boolean, b10 : Boolean, b11 : Boolean, b12 : Boolean, b13 : Boolean, b14 : Boolean, b15 : Boolean, b16 : Boolean, b17 : Boolean, b18 : Boolean, b19 : Boolean, b20 : Boolean, b21 : Boolean, b22 : Boolean, b23 : Boolean, b24 : Boolean, b25 : Boolean, b26 : Boolean, b27 : Boolean, b28 : Boolean, b29 : Boolean, b30 : Boolean, b31 : Boolean),
  (i0 : Boolean, i1 : Boolean, i2 : Boolean, i3 : Boolean, i4 : Boolean, i5 : Boolean, i6 : Boolean, i7 : Boolean)
) -> Register
  f0 is b0 xor i0
  f1 is b1 xor i1
  pair0 is f0 xor f1
  f2 is b2 xor i2
  f3 is b3 xor i3
  pair2 is f2 xor f3
  f4 is (b4 xor i4) xor f0
  f5 is (b5 xor i5) xor pair0
  pair4 is f4 xor f5
  f6 is ((b6 xor i6) xor pair0) xor f2
  f7 is ((b7 xor i7) xor pair0) xor pair2
  pair6 is f6 xor f7
  Bits32 (
    (((b8 xor f1) xor pair2) xor f4), (((b9 xor f0) xor pair2) xor pair4),
    ((((b10 xor pair0) xor f3) xor pair4) xor f6), ((((b11 xor f1) xor f2) xor pair4) xor pair6),
    ((((b12 xor f0) xor pair2) xor f5) xor pair6), ((((b13 xor pair0) xor f3) xor f4) xor pair6),
    ((((b14 xor pair0) xor f2) xor pair4) xor f7), ((((b15 xor f1) xor pair2) xor f5) xor f6),
    (((b16 xor pair2) xor f4) xor pair6), (((b17 xor f3) xor pair4) xor f7),
    (((b18 xor f0) xor pair4) xor f6), (((b19 xor pair0) xor f5) xor pair6),
    (((b20 xor f1) xor f2) xor pair6), (((b21 xor f0) xor pair2) xor f7),
    (((b22 xor pair0) xor f3) xor f4), (((b23 xor pair0) xor f2) xor pair4),
    ((((b24 xor pair0) xor pair2) xor f5) xor f6), ((((b25 xor f1) xor pair2) xor f4) xor pair6),
    ((((b26 xor f0) xor pair2) xor pair4) xor f7), ((((b27 xor f1) xor f3) xor pair4) xor f6),
    (((b28 xor f2) xor pair4) xor pair6), (((b29 xor f3) xor f5) xor pair6),
    ((b30 xor f4) xor pair6), ((b31 xor f5) xor f7),
    (f0 xor f6), (f1 xor f7),
    f2, f3,
    f4, f5,
    f6, f7
  )

update is fn (state : Register, byte : Int) -> Register
  state
    Bits32 bits then step (bits, input-bits byte)

weight is fn (set : Boolean, amount : Int) -> Int
  set
    true then amount
    false then 0

octet is fn ((a : Boolean, b : Boolean, c : Boolean, d : Boolean, e : Boolean, f : Boolean, g : Boolean, h : Boolean)) -> Int
  low is ((weight (a, 1)) + (weight (b, 2))) + ((weight (c, 4)) + (weight (d, 8)))
  high is ((weight (e, 16)) + (weight (f, 32))) + ((weight (g, 64)) + (weight (h, 128)))
  low + high

residue is fn ((b0 : Boolean, b1 : Boolean, b2 : Boolean, b3 : Boolean, b4 : Boolean, b5 : Boolean, b6 : Boolean, b7 : Boolean, b8 : Boolean, b9 : Boolean, b10 : Boolean, b11 : Boolean, b12 : Boolean, b13 : Boolean, b14 : Boolean, b15 : Boolean, b16 : Boolean, b17 : Boolean, b18 : Boolean, b19 : Boolean, b20 : Boolean, b21 : Boolean, b22 : Boolean, b23 : Boolean, b24 : Boolean, b25 : Boolean, b26 : Boolean, b27 : Boolean, b28 : Boolean, b29 : Boolean, b30 : Boolean, b31 : Boolean)) -> Int
  a is octet (b0, b1, b2, b3, b4, b5, b6, b7)
  b is octet (b8, b9, b10, b11, b12, b13, b14, b15)
  c is octet (b16, b17, b18, b19, b20, b21, b22, b23)
  d is octet (b24, b25, b26, b27, b28, b29, b30, b31)
  (a + (b * 256)) + ((c * 65536) + (d * 16777216))

accumulate is fn (seed : Int, bytes : List Int) -> Int
  final is bytes fold (initial seed) { prior, byte } update (prior, byte)
  final
    Bits32 bits then residue bits

pub crc32c is fn (seed : Int, bytes : List Int) -> Optional Int
  absent : Optional Int is None
  valid is (seed >= 0) and (seed < 4294967296)
  accepted is bytes fold valid { ok, b } ok and ((b >= 0) and (b < 256))
  accepted
    false then absent
    true then Some (accumulate (seed, bytes))

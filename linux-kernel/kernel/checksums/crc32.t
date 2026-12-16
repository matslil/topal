use language (version is v0.1)

# TK-DEC-514. The public seed is the previous complemented result.
State is Union
  Register : (Boolean, Boolean, Boolean, Boolean, Boolean, Boolean, Boolean, Boolean, Boolean, Boolean, Boolean, Boolean, Boolean, Boolean, Boolean, Boolean, Boolean, Boolean, Boolean, Boolean, Boolean, Boolean, Boolean, Boolean, Boolean, Boolean, Boolean, Boolean, Boolean, Boolean, Boolean, Boolean)

initial is fn (value : Int) -> State
  Register (
    (value % 2) >= 1, (value % 4) >= 2, (value % 8) >= 4, (value % 16) >= 8,
    (value % 32) >= 16, (value % 64) >= 32, (value % 128) >= 64, (value % 256) >= 128,
    (value % 512) >= 256, (value % 1024) >= 512, (value % 2048) >= 1024, (value % 4096) >= 2048,
    (value % 8192) >= 4096, (value % 16384) >= 8192, (value % 32768) >= 16384, (value % 65536) >= 32768,
    (value % 131072) >= 65536, (value % 262144) >= 131072, (value % 524288) >= 262144, (value % 1048576) >= 524288,
    (value % 2097152) >= 1048576, (value % 4194304) >= 2097152, (value % 8388608) >= 4194304, (value % 16777216) >= 8388608,
    (value % 33554432) >= 16777216, (value % 67108864) >= 33554432, (value % 134217728) >= 67108864, (value % 268435456) >= 134217728,
    (value % 536870912) >= 268435456, (value % 1073741824) >= 536870912, (value % 2147483648) >= 1073741824, (value % 4294967296) >= 2147483648
  )

inputs is fn (byte : Int) -> (Boolean, Boolean, Boolean, Boolean, Boolean, Boolean, Boolean, Boolean)
  byte = 0
    true then (false, false, false, false, false, false, false, false)
    false then (
      (byte % 2) >= 1, (byte % 4) >= 2, (byte % 8) >= 4, (byte % 16) >= 8,
      (byte % 32) >= 16, (byte % 64) >= 32, (byte % 128) >= 64, (byte % 256) >= 128
    )

# Expand eight right shifts with reflected feedback 0xedb88320.
# At shift j the feedback is input j xor the current low bit.
# Only tap 5 can feed a later low bit within this byte. Result
# bit i includes feedback j for each set tap at i + 7 - j.
advance is fn (
  (b0 : Boolean, b1 : Boolean, b2 : Boolean, b3 : Boolean, b4 : Boolean, b5 : Boolean, b6 : Boolean, b7 : Boolean, b8 : Boolean, b9 : Boolean, b10 : Boolean, b11 : Boolean, b12 : Boolean, b13 : Boolean, b14 : Boolean, b15 : Boolean, b16 : Boolean, b17 : Boolean, b18 : Boolean, b19 : Boolean, b20 : Boolean, b21 : Boolean, b22 : Boolean, b23 : Boolean, b24 : Boolean, b25 : Boolean, b26 : Boolean, b27 : Boolean, b28 : Boolean, b29 : Boolean, b30 : Boolean, b31 : Boolean),
  (i0 : Boolean, i1 : Boolean, i2 : Boolean, i3 : Boolean, i4 : Boolean, i5 : Boolean, i6 : Boolean, i7 : Boolean)
) -> State
  f0 is (b0 xor i0)
  f1 is (b1 xor i1)
  f2 is (b2 xor i2)
  f3 is (b3 xor i3)
  f4 is (b4 xor i4)
  f5 is (b5 xor i5)
  f6 is ((b6 xor i6) xor f0)
  f7 is ((b7 xor i7) xor f1)
  Register (
    (b8 xor f2), ((b9 xor f0) xor f3),
    (((b10 xor f0) xor f1) xor f4), (((b11 xor f1) xor f2) xor f5),
    (((b12 xor f2) xor f3) xor f6), (((b13 xor f3) xor f4) xor f7),
    ((b14 xor f4) xor f5), ((b15 xor f5) xor f6),
    (((b16 xor f0) xor f6) xor f7), ((b17 xor f1) xor f7),
    (b18 xor f2), (b19 xor f3),
    ((b20 xor f0) xor f4), (((b21 xor f0) xor f1) xor f5),
    ((((b22 xor f0) xor f1) xor f2) xor f6), ((((b23 xor f1) xor f2) xor f3) xor f7),
    ((((b24 xor f0) xor f2) xor f3) xor f4), (((((b25 xor f0) xor f1) xor f3) xor f4) xor f5),
    (((((b26 xor f1) xor f2) xor f4) xor f5) xor f6), ((((((b27 xor f0) xor f2) xor f3) xor f5) xor f6) xor f7),
    ((((((b28 xor f0) xor f1) xor f3) xor f4) xor f6) xor f7), (((((b29 xor f1) xor f2) xor f4) xor f5) xor f7),
    (((((b30 xor f0) xor f2) xor f3) xor f5) xor f6), ((((((b31 xor f0) xor f1) xor f3) xor f4) xor f6) xor f7),
    (((((f0 xor f1) xor f2) xor f4) xor f5) xor f7), ((((f1 xor f2) xor f3) xor f5) xor f6),
    ((((f2 xor f3) xor f4) xor f6) xor f7), (((f3 xor f4) xor f5) xor f7),
    ((f4 xor f5) xor f6), ((f5 xor f6) xor f7),
    (f6 xor f7), f7
  )

update is fn (state : State, byte : Int) -> State
  state
    Register bits then advance (bits, inputs byte)

weight is fn (bit : Boolean, value : Int) -> Int
  bit
    true then value
    false then 0

number is fn ((b0 : Boolean, b1 : Boolean, b2 : Boolean, b3 : Boolean, b4 : Boolean, b5 : Boolean, b6 : Boolean, b7 : Boolean, b8 : Boolean, b9 : Boolean, b10 : Boolean, b11 : Boolean, b12 : Boolean, b13 : Boolean, b14 : Boolean, b15 : Boolean, b16 : Boolean, b17 : Boolean, b18 : Boolean, b19 : Boolean, b20 : Boolean, b21 : Boolean, b22 : Boolean, b23 : Boolean, b24 : Boolean, b25 : Boolean, b26 : Boolean, b27 : Boolean, b28 : Boolean, b29 : Boolean, b30 : Boolean, b31 : Boolean)) -> Int
  part0 is ((weight (b0, 1)) + (weight (b1, 2))) + ((weight (b2, 4)) + (weight (b3, 8)))
  part1 is ((weight (b4, 16)) + (weight (b5, 32))) + ((weight (b6, 64)) + (weight (b7, 128)))
  part2 is ((weight (b8, 256)) + (weight (b9, 512))) + ((weight (b10, 1024)) + (weight (b11, 2048)))
  part3 is ((weight (b12, 4096)) + (weight (b13, 8192))) + ((weight (b14, 16384)) + (weight (b15, 32768)))
  part4 is ((weight (b16, 65536)) + (weight (b17, 131072))) + ((weight (b18, 262144)) + (weight (b19, 524288)))
  part5 is ((weight (b20, 1048576)) + (weight (b21, 2097152))) + ((weight (b22, 4194304)) + (weight (b23, 8388608)))
  part6 is ((weight (b24, 16777216)) + (weight (b25, 33554432))) + ((weight (b26, 67108864)) + (weight (b27, 134217728)))
  part7 is ((weight (b28, 268435456)) + (weight (b29, 536870912))) + ((weight (b30, 1073741824)) + (weight (b31, 2147483648)))
  low is (part0 + part1) + (part2 + part3)
  high is (part4 + part5) + (part6 + part7)
  4294967295 - (low + high)

calculate is fn (prior : Int, bytes : List Int) -> Int
  final is bytes fold (initial (4294967295 - prior)) { state, byte } update (state, byte)
  final
    Register bits then number bits

pub crc32 is fn (prior : Int, bytes : List Int) -> Optional Int
  absent : Optional Int is None
  valid is (prior >= 0) and (prior < 4294967296)
  accepted is bytes fold valid { ok, b } ok and ((b >= 0) and (b < 256))
  accepted
    false then absent
    true then Some (calculate (prior, bytes))

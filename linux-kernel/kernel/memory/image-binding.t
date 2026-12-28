use language (version is v0.1, features is (systems))

# TK-DEC-659, TK-DEC-663. Retain the first assignment and requested rights together.
# The current provider observation is independent of these saved words.
both is fn ((a : Boolean, b : Boolean)) -> Boolean
  a
    true then b
    false then false

issued is fn ((first : Nat, slot : Nat, page : Nat)) -> Boolean
  slot = 0
    true then page = first
    false then page >= (first + slot)

geometry is fn ((base : Nat, width : Nat)) -> Boolean
  extent is both (width >= 8, width <= 4611686018427387904)
  extent
    false then false
    true then aligned (base, width)

aligned is fn ((base : Nat, width : Nat)) -> Boolean
  width = 0
    true then false
    false then both (both ((9223372036854775808 % width) = 0, (base % width) = 0), (base + width) < 18446744073709551616)

read is fn ((region : KernelByteRegion, offset : Nat, expected : Nat)) -> Boolean
  region unsigned load (offset-bytes is offset, byte-count is 8, byte-order is little-endian)
    Some value then value = expected
    None then false

write is fn ((region : KernelByteRegion, offset : Nat, value : Nat)) -> Boolean
  region unsigned store (offset-bytes is offset, byte-count is 8, byte-order is little-endian, value is value)

matches is fn ((region : KernelByteRegion, life : Nat, generation : Nat, first : Nat, slot : Nat, page : Nat, base : Nat, provider : Nat, grant : Nat, last : Nat, readable : Nat, writable : Nat, executable : Nat)) -> Boolean
  process is both (read (region, 0, life), read (region, 8, generation))
  reservation is both (read (region, 16, first), read (region, 24, slot))
  placement is both (read (region, 32, page), read (region, 40, base))
  binding is both (read (region, 48, provider), read (region, 56, grant))
  same is both (both (process, reservation), both (placement, binding))
  extent is both (read (region, 64, last), read (region, 72, readable))
  access is both (read (region, 80, writable), read (region, 88, executable))
  both (same, both (extent, access))

store is fn ((region : KernelByteRegion, life : Nat, generation : Nat, first : Nat, slot : Nat, page : Nat, base : Nat, provider : Nat, grant : Nat, last : Nat, readable : Nat, writable : Nat, executable : Nat)) -> Boolean
  process is both (write (region, 0, life), write (region, 8, generation))
  reservation is both (write (region, 16, first), write (region, 24, slot))
  placement is both (write (region, 32, page), write (region, 40, base))
  binding is both (write (region, 48, provider), write (region, 56, grant))
  saved is both (both (process, reservation), both (placement, binding))
  extent is both (write (region, 64, last), write (region, 72, readable))
  access is both (write (region, 80, writable), write (region, 88, executable))
  both (saved, both (extent, access))

assign is fn ((region : KernelByteRegion, life : Nat, generation : Nat, first : Nat, slot : Nat, page : Nat, base : Nat, provider : Nat, grant : Nat, last : Nat, readable : Nat, writable : Nat, executable : Nat)) -> Boolean
  matches (region, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0)
    false then false
    true then store (region, life, generation, first, slot, page, base, provider, grant, last, readable, writable, executable)

inspect is fn ((region : KernelByteRegion, operation : Nat, valid : Boolean)) -> Boolean
  both (valid, operation = 2)
    true then store (region, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0)
    false then both (valid, operation = 1)

dispatch is fn ((region : KernelByteRegion, operation : Nat, life : Nat, generation : Nat, first : Nat, slot : Nat, page : Nat, base : Nat, provider : Nat, grant : Nat, last : Nat, readable : Nat, writable : Nat, executable : Nat)) -> Boolean
  operation = 0
    true then assign (region, life, generation, first, slot, page, base, provider, grant, last, readable, writable, executable)
    false then inspect (region, operation, matches (region, life, generation, first, slot, page, base, provider, grant, last, readable, writable, executable))

pub image-binding is fn ((region : KernelByteRegion, operation : Nat, life : Nat, generation : Nat, first : Nat, slot : Nat, page : Nat, base : Nat, provider : Nat, grant : Nat, last : Nat, readable : Nat, writable : Nat, executable : Nat, instance : Nat, current : Nat)) -> Boolean
  shape is both ((region byte count) = 96, geometry (base, last + 1))
  owner is both (life > 0, generation > 0)
  sequence is both (first > 0, issued (first, slot, page))
  live is both (provider > 0, grant > 0)
  same is both (provider = instance, grant = current)
  rights is both (readable <= 1, (writable + executable) <= 1)
  both (both (shape, owner), both (sequence, both (rights, both (live, same))))
    false then false
    true then dispatch (region, operation, life, generation, first, slot, page, base, provider, grant, last, readable, writable, executable)

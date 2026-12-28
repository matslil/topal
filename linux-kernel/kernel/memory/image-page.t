use language (version is v0.1, features is (systems))

# TK-DEC-653. One borrowed application page, without the staging header.
# The owner holds the binding and orders the complete page operations.
both is fn ((left : Boolean, right : Boolean)) -> Boolean
  left
    true then right
    false then false

bound is fn ((provider : Nat, grant : Nat, instance : Nat, current : Nat)) -> Boolean
  live is both (provider > 0, grant > 0)
  both (live, both (provider = instance, grant = current))

contained is fn ((region : KernelByteRegion, width : Nat, offset : Nat)) -> Boolean
  size is region byte count
  limit is both (width >= 8, width <= 4611686018427387904)
  word is both ((offset % 8) = 0, (offset + 8) <= width)
  width = 0
    true then false
    false then both (both (size = width, limit), both (word, (9223372036854775808 % width) = 0))

matches is fn ((region : KernelByteRegion, offset : Nat, value : Nat)) -> Boolean
  region unsigned load (offset-bytes is offset, byte-count is 8, byte-order is little-endian)
    Some stored then stored = value
    None then false

write is fn ((region : KernelByteRegion, offset : Nat, value : Nat)) -> Boolean
  region unsigned store (offset-bytes is offset, byte-count is 8, byte-order is little-endian, value is value)

clear is fn ((region : KernelByteRegion, offset : Nat, prior : Nat, value : Nat)) -> Boolean
  both (prior = 0, value = 0)
    true then write (region, offset, 0)
    false then false

compare is fn ((region : KernelByteRegion, offset : Nat, prior : Nat, value : Nat)) -> Boolean
  prior = 0
    true then matches (region, offset, value)
    false then false

replace is fn ((region : KernelByteRegion, offset : Nat, prior : Nat, value : Nat)) -> Boolean
  matches (region, offset, prior)
    true then write (region, offset, value)
    false then false

change is fn ((region : KernelByteRegion, operation : Nat, offset : Nat, prior : Nat, value : Nat)) -> Boolean
  operation = 0
    true then clear (region, offset, prior, value)
    false then replace (region, offset, prior, value)

dispatch is fn ((region : KernelByteRegion, operation : Nat, offset : Nat, prior : Nat, value : Nat)) -> Boolean
  operation = 1
    true then compare (region, offset, prior, value)
    false then change (region, operation, offset, prior, value)

pub image-page is fn ((region : KernelByteRegion, operation : Nat, provider : Nat, grant : Nat, instance : Nat, current : Nat, last : Nat, offset : Nat, prior : Nat, value : Nat)) -> Boolean
  same is bound (provider, grant, instance, current)
  both (both (operation <= 2, same), contained (region, last + 1, offset))
    false then false
    true then dispatch (region, operation, offset, prior, value)

use language (version is v0.1, features is (systems))

# TK-LINUX-ELF-SLOT-BYTES-001. One exclusive private staging record.
# No part of the header belongs to the page presented to an application.
both is fn ((left : Boolean, right : Boolean)) -> Boolean
  left
    true then right
    false then false

matches is fn ((region : KernelByteRegion, offset : Nat, expected : Nat)) -> Boolean
  region unsigned load (offset-bytes is offset, byte-count is 8, byte-order is little-endian)
    Some value then value = expected
    None then false

write is fn ((region : KernelByteRegion, offset : Nat, value : Nat)) -> Boolean
  region unsigned store (offset-bytes is offset, byte-count is 8, byte-order is little-endian, value is value)

identity is fn ((region : KernelByteRegion, life : Nat, generation : Nat, first : Nat, slot : Nat, page : Nat, base : Nat)) -> Boolean
  owner is both (matches (region, 0, life), matches (region, 8, generation))
  reservation is both (matches (region, 16, first), matches (region, 24, slot))
  key is both (matches (region, 32, page), matches (region, 40, base))
  both (owner, both (reservation, key))

header is fn ((region : KernelByteRegion, life : Nat, generation : Nat, first : Nat, slot : Nat, page : Nat, base : Nat, ticket : Nat)) -> Boolean
  owner is both (write (region, 0, life), write (region, 8, generation))
  reservation is both (write (region, 16, first), write (region, 24, slot))
  key is both (write (region, 32, page), write (region, 40, base))
  progress is both (write (region, 48, ticket), write (region, 56, 0))
  both (both (owner, reservation), both (key, progress))

successor is fn ((region : KernelByteRegion, ticket : Nat)) -> Boolean
  region unsigned load (offset-bytes is 48, byte-count is 8, byte-order is little-endian)
    Some prior then (prior + 1) = ticket
    None then false

blank is fn (region : KernelByteRegion) -> Boolean
  clear is identity (region, 0, 0, 0, 0, 0, 0)
  both (clear, both (matches (region, 48, 0), matches (region, 56, 0)))

advance is fn ((region : KernelByteRegion, held : Boolean, width : Nat, ticket : Nat)) -> Boolean
  ready is both (matches (region, 56, width * 2), successor (region, ticket))
  both (held, ready)
    true then both (write (region, 48, ticket), write (region, 56, 0))
    false then false

claim is fn ((region : KernelByteRegion, life : Nat, generation : Nat, first : Nat, slot : Nat, page : Nat, base : Nat)) -> Boolean
  blank region
    true then header (region, life, generation, first, slot, page, base, page)
    false then false

begin is fn ((region : KernelByteRegion, life : Nat, generation : Nat, first : Nat, slot : Nat, page : Nat, base : Nat, width : Nat, ticket : Nat)) -> Boolean
  ticket = page
    true then claim (region, life, generation, first, slot, page, base)
    false then advance (region, identity (region, life, generation, first, slot, page, base), width, ticket)

store-word is fn ((region : KernelByteRegion, offset : Nat, value : Nat)) -> Boolean
  write (region, 64 + offset, value)
    true then write (region, 56, offset + 8)
    false then false

prior-valid is fn ((fresh : Boolean, prior : Nat)) -> Boolean
  fresh
    true then prior = 0
    false then true

replace is fn ((region : KernelByteRegion, fresh : Boolean, offset : Nat, prior : Nat, value : Nat)) -> Boolean
  valid is prior-valid (fresh, prior)
  same is both (matches (region, 56, offset), matches (region, 64 + offset, prior))
  both (valid, same)
    false then false
    true then store-word (region, offset, value)

verify is fn ((region : KernelByteRegion, width : Nat, offset : Nat, value : Nat)) -> Boolean
  cursor is width + offset
  both (matches (region, 56, cursor), matches (region, 64 + offset, value))
    true then write (region, 56, cursor + 8)
    false then false

erase-position is fn ((width : Nat, offset : Nat, cursor : Nat)) -> Boolean
  offset = 0
    true then both (cursor <= (width * 2), (cursor % 8) = 0)
    false then cursor = ((width * 2) + offset)

erasing is fn ((region : KernelByteRegion, width : Nat, offset : Nat)) -> Boolean
  region unsigned load (offset-bytes is 56, byte-count is 8, byte-order is little-endian)
    None then false
    Some cursor then erase-position (width, offset, cursor)

erase-progress is fn ((region : KernelByteRegion, width : Nat, next : Nat)) -> Boolean
  next = width
    true then header (region, 0, 0, 0, 0, 0, 0, 0)
    false then write (region, 56, (width * 2) + next)

erase is fn ((region : KernelByteRegion, width : Nat, offset : Nat)) -> Boolean
  erasing (region, width, offset)
    false then false
    true then clear-word (region, width, offset)

clear-word is fn ((region : KernelByteRegion, width : Nat, offset : Nat)) -> Boolean
  write (region, 64 + offset, 0)
    false then false
    true then erase-progress (region, width, offset + 8)

erase-request is fn ((region : KernelByteRegion, operation : Nat, width : Nat, offset : Nat, value : Nat)) -> Boolean
  both (operation = 4, value = 0)
    true then erase (region, width, offset)
    false then false

compare-or-erase is fn ((region : KernelByteRegion, operation : Nat, width : Nat, offset : Nat, value : Nat)) -> Boolean
  operation = 3
    true then both (matches (region, 56, width * 2), matches (region, 64 + offset, value))
    false then erase-request (region, operation, width, offset, value)

inspect is fn ((region : KernelByteRegion, operation : Nat, width : Nat, offset : Nat, value : Nat)) -> Boolean
  operation = 2
    true then verify (region, width, offset, value)
    false then compare-or-erase (region, operation, width, offset, value)

change is fn ((region : KernelByteRegion, operation : Nat, fresh : Boolean, width : Nat, offset : Nat, prior : Nat, value : Nat)) -> Boolean
  operation = 1
    true then replace (region, fresh, offset, prior, value)
    false then check-prior (region, operation, width, offset, prior, value)

check-prior is fn ((region : KernelByteRegion, operation : Nat, width : Nat, offset : Nat, prior : Nat, value : Nat)) -> Boolean
  prior = 0
    true then inspect (region, operation, width, offset, value)
    false then false

geometry is fn ((region : KernelByteRegion, base : Nat, width : Nat, offset : Nat)) -> Boolean
  size is region byte count
  extent is both (width >= 8, width <= 4611686018427387904)
  shape is both (size = (64 + width), multiple (9223372036854775808, width))
  address is both (multiple (base, width), (base + width) < 18446744073709551616)
  word is both (offset < width, (offset % 8) = 0)
  both (both (extent, shape), both (address, word))

multiple is fn ((value : Nat, width : Nat)) -> Boolean
  width = 0
    true then false
    false then (value % width) = 0

possible is fn ((first : Nat, slot : Nat, page : Nat)) -> Boolean
  slot = 0
    true then page = first
    false then page >= (first + slot)

issued is fn ((life : Nat, generation : Nat, first : Nat, slot : Nat, page : Nat, ticket : Nat)) -> Boolean
  owner is both (life > 0, generation > 0)
  sequence is both (first > 0, page <= ticket)
  both (owner, both (sequence, possible (first, slot, page)))

dispatch is fn ((region : KernelByteRegion, operation : Nat, life : Nat, generation : Nat, first : Nat, slot : Nat, page : Nat, base : Nat, width : Nat, ticket : Nat, offset : Nat, prior : Nat, value : Nat)) -> Boolean
  held is identity (region, life, generation, first, slot, page, base)
  current is both (held, matches (region, 48, ticket))
  starting is both (offset = 0, both (prior = 0, value = 0))
  operation = 0
    true then start (region, starting, life, generation, first, slot, page, base, width, ticket)
    false then update (region, current, operation, page = ticket, width, offset, prior, value)

start is fn ((region : KernelByteRegion, valid : Boolean, life : Nat, generation : Nat, first : Nat, slot : Nat, page : Nat, base : Nat, width : Nat, ticket : Nat)) -> Boolean
  valid
    true then begin (region, life, generation, first, slot, page, base, width, ticket)
    false then false

update is fn ((region : KernelByteRegion, current : Boolean, operation : Nat, fresh : Boolean, width : Nat, offset : Nat, prior : Nat, value : Nat)) -> Boolean
  current
    true then change (region, operation, fresh, width, offset, prior, value)
    false then false

# The inclusive last byte supplies a provably positive divisor.
pub image-slot is fn ((region : KernelByteRegion, operation : Nat, life : Nat, generation : Nat, first : Nat, slot : Nat, page : Nat, base : Nat, last : Nat, ticket : Nat, offset : Nat, prior : Nat, value : Nat)) -> Boolean
  width is last + 1
  label is issued (life, generation, first, slot, page, ticket)
  both (label, geometry (region, base, width, offset))
    false then false
    true then dispatch (region, operation, life, generation, first, slot, page, base, width, ticket, offset, prior, value)

use language (version is v0.1)
use library checksums (version is v0.1)
use library filesystems (version is v0.1)

# TK-EXT4-PRIMARY-001. A preliminary geometry observation authorizes
# no mount. Retain the source and feature words for the next checks.
pub Primary is Union
  UnavailablePrimary
  DifferentFormat
  UnknownPrimaryAlgorithm
  BadPrimaryChecksum
  InvalidGeometry
  UnsupportedLayout
  PrimaryGeometry : ((Int, Int, Int, Int, Int, Int), Int, Int, Int, Int, Int, Int, Int, Int, Int, Int, Int, Int)
  ChecksummedGeometry : (((Int, Int, Int, Int, Int, Int), Int, Int, Int, Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int, Int, (Int, Int, Int, Int, Int, Int))

pub primary-read is fn (ticket : Int, space : Int) -> (Int, Int, Int, Int)
  (ticket, 1024, 1024, space)

value is fn ((total : Int, scale : Int)) -> Int
  total

little is fn ((bytes : List Int, start : Int, width : Int)) -> Int
  field is bytes select-index (start .. (start + width))
  value (field fold (0, 1) { (n, scale), b } (n + (scale * b), scale * 256))

word is fn (bytes : List Int, start : Int) -> Int
  little (bytes, start, 4)

quotient is fn ((whole : Int, remainder : Int)) -> Int
  whole

divide is fn (value : Int, divisor : Int) -> Int
  divisor = 0
    true then 0
    false then quotient (value /% divisor)

# The caller has checked that the exponent is at most six.
block-size is fn (exponent : Int) -> Int
  steps is collect (0 iterate ({ i } i + 1) take-while ({ i } i < exponent))
  steps fold 1024 { size, step } size * 2

power? is fn (value : Int) -> Boolean
  powers is collect (1 iterate ({ i } i * 2) take-while ({ i } i <= value))
  powers fold false { found, n } found or (n = value)

inode-size is fn (bytes : List Int) -> Int
  (word (bytes, 76)) = 0
    true then 128
    false then little (bytes, 88, 2)

first-ordinary is fn (bytes : List Int) -> Int
  (word (bytes, 76)) = 0
    true then 11
    false then word (bytes, 84)

descriptor-size is fn (bytes : List Int, wide : Boolean) -> Int
  wide
    true then little (bytes, 254, 2)
    false then 32

block-count is fn (bytes : List Int, wide : Boolean) -> Int
  low is word (bytes, 4)
  wide
    true then low + ((word (bytes, 336)) * 4294967296)
    false then low

units-fit? is fn (size : Int, unit : Int) -> Boolean
  unit = 0
    true then false
    false then (unit > 0) and ((size % unit) = 0)

storage? is fn (
  (device : Int, generation : Int, base : Int, length : Int, unit : Int, limit : Int),
  (blocks : Int, size : Int, first : Int)
) -> Boolean
  bytes is blocks * size
  fits is (bytes >= 2048) and (bytes <= length)
  initial is ((size = 1024) and (first = 1)) or ((size > 1024) and (first = 0))
  (fits and initial) and ((first < blocks) and (units-fit? (size, unit)))

records? is fn (
  (size : Int, inode : Int, descriptor : Int), (wide : Boolean, per-group : Int)
) -> Boolean
  inode-ok is (inode >= 128) and ((inode <= size) and (power? inode))
  desc-ok is ((not wide) or (descriptor >= 64)) and ((descriptor <= 1024) and (power? descriptor))
  count-ok is (per-group >= (divide (size, inode))) and (per-group <= (size * 8))
  inode-ok and (desc-ok and count-ok)

groups? is fn (
  (bytes : List Int, size : Int, span : Int),
  (groups : Int, per-group : Int, descriptor : Int)
) -> Boolean
  one-unit is (word (bytes, 24)) = (word (bytes, 28))
  one-bitmap is (span > 0) and (span <= (size * 8))
  clusters is one-unit and ((word (bytes, 36)) = span)
  bounded is (groups > 0) and (groups <= (4294967296 - (divide (size, descriptor))))
  exact is (groups * per-group) = (word (bytes, 0))
  (one-bitmap and clusters) and (bounded and exact)

geometry is fn (
  (region : (Int, Int, Int, Int, Int, Int), ticket : Int, bytes : List Int, size : Int),
  (compatible : Int, incompatible : Int, readonly : Int)
) -> Primary
  wide is (incompatible % 256) >= 128
  blocks is block-count (bytes, wide)
  first is word (bytes, 20)
  span is word (bytes, 32)
  per-group is word (bytes, 40)
  inode is inode-size bytes
  descriptor is descriptor-size (bytes, wide)
  groups is divide (((blocks - first) + span) - 1, span)
  storage is storage? (region, (blocks, size, first))
  records is records? ((size, inode, descriptor), (wide, per-group))
  consistent is groups? ((bytes, size, span), (groups, per-group, descriptor))
  (storage and records) and (consistent and ((first-ordinary bytes) >= 11))
    false then InvalidGeometry
    true then PrimaryGeometry (region, ticket, size, blocks, first, groups, span, per-group, inode, descriptor, compatible, incompatible, readonly)

ordinary is fn (
  (region : (Int, Int, Int, Int, Int, Int), ticket : Int, bytes : List Int), exponent : Int
) -> Primary
  readonly is word (bytes, 100)
  (readonly % 1024) >= 512
    true then UnsupportedLayout
    false then geometry ((region, ticket, bytes, block-size exponent), (word (bytes, 92), word (bytes, 96), readonly))

layout is fn ((region : (Int, Int, Int, Int, Int, Int), ticket : Int, bytes : List Int)) -> Primary
  # Geometry ends with the high block count at offsets 336..339.
  # Keep the original record for integrity, seed and reserved inode checks.
  fields is bytes select-index (0 .. 340)
  exponent is word (fields, 24)
  exponent > 6
    true then InvalidGeometry
    false then ordinary ((region, ticket, fields), exponent)

# TK-DEC-458. Only later metadata uses this seed. Preserve an
# explicit zero, otherwise compute the residue of the UUID alone.
metadata-seed is fn (bytes : List Int) -> Optional Int
  ((word (bytes, 96)) % 16384) >= 8192
    true then Some (word (bytes, 624))
    false then checksums crc32c crc32c (4294967295, bytes select-index (104 .. 120))

# TK-DEC-479. First ordinary inode and the journal, user quota,
# group quota, project quota and orphan file inode numbers.
member-bounds is fn (bytes : List Int) -> (Int, Int, Int, Int, Int, Int)
  special is bytes select-index (576 .. 644)
  (first-ordinary bytes, word (bytes, 224), word (special, 0), word (special, 4), word (special, 44), word (special, 64))

attach-seed is fn (
  facts : ((Int, Int, Int, Int, Int, Int), Int, Int, Int, Int, Int, Int, Int, Int, Int, Int, Int, Int),
  (seed : Optional Int, creator : Int, reserved : Int, bounds : (Int, Int, Int, Int, Int, Int))
) -> Primary
  seed
    None then UnavailablePrimary
    Some value then ChecksummedGeometry (facts, value, creator, reserved, bounds)

checked-layout is fn (result : Primary, bytes : List Int) -> Primary
  result
    PrimaryGeometry facts then attach-seed (facts, (metadata-seed bytes, word (bytes, 72), little (bytes, 206, 2), member-bounds bytes))
    otherwise result

inode-count is fn (
  (region : (Int, Int, Int, Int, Int, Int), ticket : Int, size : Int, blocks : Int, first : Int, groups : Int, span : Int, per-group : Int, inode : Int, descriptor : Int, compatible : Int, incompatible : Int, readonly : Int)
) -> Int
  groups * per-group

member-range? is fn (
  (first : Int, journal : Int, user : Int, group : Int, project : Int, orphan : Int),
  (number : Int, count : Int)
) -> Boolean
  quota is (number = user) or ((number = group) or (number = project))
  internal is quota or ((number = journal) or (number = orphan))
  ((number >= first) and (number <= count)) and (not internal)

ordinary-number? is fn (
  (facts : ((Int, Int, Int, Int, Int, Int), Int, Int, Int, Int, Int, Int, Int, Int, Int, Int, Int, Int), seed : Int, creator : Int, reserved : Int, bounds : (Int, Int, Int, Int, Int, Int)),
  number : Int
) -> Boolean
  member-range? (bounds, (number, inode-count facts))

pub ordinary-inode? is fn (primary : Primary, number : Int) -> Boolean
  primary
    ChecksummedGeometry info then ordinary-number? (info, number)
    otherwise false

# TK-EXT4-CHECKSUM-001. The primary residue covers all 1020 bytes
# before the stored word, including the UUID and the explicit seed.
compare-primary is fn (
  (region : (Int, Int, Int, Int, Int, Int), ticket : Int, bytes : List Int), measured : Int
) -> Primary
  measured = (word (bytes, 1020))
    false then BadPrimaryChecksum
    true then checked-layout (layout (region, ticket, bytes), bytes)

measure-primary is fn ((region : (Int, Int, Int, Int, Int, Int), ticket : Int, bytes : List Int)) -> Primary
  checksums crc32c crc32c (4294967295, bytes select-index (0 .. 1020))
    None then UnavailablePrimary
    Some measured then compare-primary ((region, ticket, bytes), measured)

algorithm is fn ((region : (Int, Int, Int, Int, Int, Int), ticket : Int, bytes : List Int)) -> Primary
  (little (bytes, 373, 1)) = 1
    true then measure-primary (region, ticket, bytes)
    false then UnknownPrimaryAlgorithm

integrity is fn ((region : (Int, Int, Int, Int, Int, Int), ticket : Int, bytes : List Int)) -> Primary
  ((word (bytes, 100)) % 2048) >= 1024
    true then algorithm (region, ticket, bytes)
    false then layout (region, ticket, bytes)

identify is fn ((region : (Int, Int, Int, Int, Int, Int), ticket : Int, bytes : List Int)) -> Primary
  (little (bytes, 56, 2)) = 61267
    true then integrity (region, ticket, bytes)
    false then DifferentFormat

validate is fn ((region : (Int, Int, Int, Int, Int, Int), ticket : Int, bytes : List Int)) -> Primary
  valid is bytes fold true { ok, b } ok and ((b >= 0) and (b < 256))
  valid
    true then identify (region, ticket, bytes)
    false then UnavailablePrimary

inspect is fn (
  (region : (Int, Int, Int, Int, Int, Int), ticket : Int),
  (observed : (Int, Int, Int, Int, Int, Int), serial : Int, offset : Int, count : Int, bytes : List Int)
) -> Primary
  same is (region = observed) and ((ticket > 0) and (ticket = serial))
  primary is (offset = 1024) and (count = 1024)
  same and (primary and ((entry-count bytes) = count))
    true then validate (region, ticket, bytes)
    false then UnavailablePrimary

from-volume is fn (
  (region : (Int, Int, Int, Int, Int, Int), ticket : Int),
  delivery : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, List Int)
) -> Primary
  delivery
    None then UnavailablePrimary
    Some observed then inspect ((region, ticket), observed)

pub primary-geometry is fn (
  (region : Optional (Int, Int, Int, Int, Int, Int), ticket : Int),
  delivery : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, List Int)
) -> Primary
  region
    None then UnavailablePrimary
    Some selected then from-volume ((selected, ticket), delivery)

# TK-DEC-459. The ordinary table starts one block after the primary.
# Keep the seed private to the calculation and send only a read range.
Selection is Union
  NoSelection
  DistributedTable
  SelectedRange : ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int), Int)

choose-range is fn (valid : Boolean, candidate : Selection) -> Selection
  valid
    true then candidate
    false then NoSelection

group-range is fn (
  (region : (Int, Int, Int, Int, Int, Int), prior : Int, size : Int, blocks : Int, first : Int, groups : Int, span : Int, per-group : Int, inode : Int, width : Int, compatible : Int, incompatible : Int, readonly : Int),
  (seed : Int, group : Int, ticket : Int, space : Int)
) -> Selection
  start is (first + 1) * size
  fits is (start + (groups * width)) <= (blocks * size)
  index-ok is (group >= 0) and ((group < groups) and (group < 4294967296))
  fresh is (ticket > 0) and (not (ticket = prior))
  valid is (index-ok and fresh) and (fits and (width <= space))
  request is (ticket, start + (group * width), width, space)
  (incompatible % 32) < 16
    false then DistributedTable
    true then choose-range (valid, SelectedRange (region, request, seed))

select-group is fn (
  (facts : ((Int, Int, Int, Int, Int, Int), Int, Int, Int, Int, Int, Int, Int, Int, Int, Int, Int, Int), seed : Int, creator : Int, reserved : Int, bounds : (Int, Int, Int, Int, Int, Int)),
  (group : Int, ticket : Int, space : Int)
) -> Selection
  group-range (facts, (seed, group, ticket, space))

selection is fn (primary : Primary, input : (Int, Int, Int)) -> Selection
  primary
    ChecksummedGeometry verified then select-group (verified, input)
    otherwise NoSelection

read-range is fn (
  (region : (Int, Int, Int, Int, Int, Int), request : (Int, Int, Int, Int), seed : Int)
) -> Optional ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int))
  Some (region, request)

selected-request is fn (selected : Selection) -> Optional ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int))
  absent : Optional ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int)) is None
  selected
    SelectedRange found then read-range found
    otherwise absent

pub descriptor-read is fn (
  primary : Primary, input : (Int, Int, Int)
) -> Optional ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int))
  selected-request (selection (primary, input))

# TK-DEC-460. Bind the exact observation to the source used to
# calculate the metadata seed. A checksum never grants authority.
pub Descriptor is Union
  UnavailableDescriptor
  UnsupportedDescriptorLayout
  BadDescriptorChecksum
  ChecksummedDescriptor : (Primary, Int, Int, List Int)

little-word is fn (number : Int) -> List Int
  empty : List Int is Empty
  a is number % 256
  b is (divide (number, 256)) % 256
  c is (divide (number, 65536)) % 256
  d is (divide (number, 16777216)) % 256
  (((empty append a) append b) append c) append d

measure-group is fn (
  (primary : Primary, group : Int),
  (seed : Int, ticket : Int, bytes : List Int)
) -> Descriptor
  prefix is (little-word group) concat (bytes select-index (0 .. 30))
  data is ((prefix append 0) append 0) concat (bytes select-index (32 .. (entry-count bytes)))
  measured is checksums crc32c crc32c (seed, data)
  check-group ((primary, group, ticket, bytes), measured)

check-group is fn (
  (primary : Primary, group : Int, ticket : Int, bytes : List Int), measured : Optional Int
) -> Descriptor
  measured
    None then UnavailableDescriptor
    Some residue then compare-group ((primary, group, ticket, bytes), residue)

compare-group is fn (
  (primary : Primary, group : Int, ticket : Int, bytes : List Int), residue : Int
) -> Descriptor
  (residue % 65536) = (little (bytes, 30, 2))
    false then BadDescriptorChecksum
    true then ChecksummedDescriptor (primary, group, ticket, bytes)

exact-record? is fn (
  (ticket : Int, start : Int, width : Int, space : Int),
  (serial : Int, offset : Int, count : Int, length : Int)
) -> Boolean
  (ticket = serial) and ((start = offset) and ((width = count) and (count = length)))

# A descriptor and an inode make the same demand on a delivery.
# Check the range and the actual length before traversing the bytes.
received is fn (
  (seed : Int, ticket : Int, bytes : List Int)
) -> Optional (Int, Int, List Int)
  absent : Optional (Int, Int, List Int) is None
  valid is bytes fold true { ok, b } ok and ((b >= 0) and (b < 256))
  valid
    false then absent
    true then Some (seed, ticket, bytes)

match-record is fn (
  (region : (Int, Int, Int, Int, Int, Int), request : (Int, Int, Int, Int), seed : Int),
  (observed : (Int, Int, Int, Int, Int, Int), serial : Int, offset : Int, count : Int, bytes : List Int)
) -> Optional (Int, Int, List Int)
  absent : Optional (Int, Int, List Int) is None
  matches is exact-record? (request, (serial, offset, count, entry-count bytes))
  (region = observed) and matches
    false then absent
    true then received (seed, serial, bytes)

from-group is fn (
  (primary : Primary, group : Int, delivery : ((Int, Int, Int, Int, Int, Int), Int, Int, Int, List Int)),
  expected : ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int), Int)
) -> Descriptor
  match-record (expected, delivery)
    None then UnavailableDescriptor
    Some matched then measure-group ((primary, group), matched)

from-selection is fn (
  (primary : Primary, group : Int, delivery : ((Int, Int, Int, Int, Int, Int), Int, Int, Int, List Int)), selected : Selection
) -> Descriptor
  selected
    NoSelection then UnavailableDescriptor
    DistributedTable then UnsupportedDescriptorLayout
    SelectedRange expected then from-group ((primary, group, delivery), expected)

pub group-descriptor is fn (
  (primary : Primary, group : Int, ticket : Int, space : Int), delivery : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, List Int)
) -> Descriptor
  delivery
    None then UnavailableDescriptor
    Some observed then from-selection ((primary, group, observed), selection (primary, (group, ticket, space)))

# TK-DEC-462. Keep the table observation without granting access to
# any device. The tuple carries the region, two tickets and group,
# start in bytes and slot dimensions, then filesystem context.
pub InodeTable is Union
  UnavailableTable
  UnsupportedTable
  InvalidTable
  ReadyTable : ((Int, Int, Int, Int, Int, Int), (Int, Int, Int), (Int, Int, Int), (Int, Int, Int, Int))

pointer is fn (bytes : List Int, field : Int) -> Int
  low is word (bytes, field)
  (entry-count bytes) >= 64
    true then low + ((word (bytes, field + 32)) * 4294967296)
    false then low

# Both the group and the table use exclusive ends.
bitmap? is fn (block : Int, (lower : Int, upper : Int, start : Int, stop : Int)) -> Boolean
  inside is (block >= lower) and (block < upper)
  inside and ((block < start) or (block >= stop))

separate? is fn (
  (bitmap : Int, allocation : Int, start : Int, count : Int),
  (lower : Int, upper : Int, metadata-end : Int)
) -> Boolean
  stop is start + count
  fits is ((start >= lower) and (stop <= upper)) and (count > 0)
  limits is (lower, upper, start, stop)
  independent is (not (bitmap = allocation)) and ((bitmap? (bitmap, limits)) and (bitmap? (allocation, limits)))
  later is (bitmap >= metadata-end) and ((allocation >= metadata-end) and (start >= metadata-end))
  fits and (independent and later)

group-limits is fn (
  (first : Int, span : Int, blocks : Int, group : Int),
  (flexible : Boolean, metadata-end : Int)
) -> (Int, Int, Int)
  start is first + (group * span)
  flexible
    true then (first, blocks, metadata-end)
    false then (start, group-end (start + span, blocks), metadata-end)

group-end is fn (stop : Int, blocks : Int) -> Int
  stop <= blocks
    true then stop
    false then blocks

locate-table is fn (
  (region : (Int, Int, Int, Int, Int, Int), prior : Int, size : Int, blocks : Int, first : Int, groups : Int, span : Int, per-group : Int, inode : Int, width : Int, compatible : Int, incompatible : Int, readonly : Int),
  (seed : Int, reserved : Int, group : Int, ticket : Int, bytes : List Int)
) -> InodeTable
  descriptors is divide (((groups * width) + size) - 1, size)
  metadata-end is ((first + 1) + descriptors) + reserved
  flexible is (incompatible % 1024) >= 512
  limits is group-limits ((first, span, blocks, group), (flexible, metadata-end))
  total is per-group * inode
  start is pointer (bytes, 8)
  ranges is (pointer (bytes, 0), pointer (bytes, 4), start, divide (total, size))
  valid is (reserved <= (divide (size, 4))) and (units-fit? (total, size))
  valid and (separate? (ranges, limits))
    false then InvalidTable
    true then ReadyTable (region, (prior, ticket, group), (start * size, per-group, inode), (size, incompatible, readonly, seed))

table-layout is fn (
  (facts : ((Int, Int, Int, Int, Int, Int), Int, Int, Int, Int, Int, Int, Int, Int, Int, Int, Int, Int), seed : Int, creator : Int, reserved : Int, bounds : (Int, Int, Int, Int, Int, Int)),
  (group : Int, ticket : Int, bytes : List Int)
) -> InodeTable
  initialized is ((little (bytes, 18, 2)) % 2) = 0
  (creator = 0) and initialized
    false then UnsupportedTable
    true then locate-table (facts, (seed, reserved, group, ticket, bytes))

descriptor-table is fn (
  (primary : Primary, group : Int, ticket : Int, bytes : List Int)
) -> InodeTable
  primary
    ChecksummedGeometry verified then table-layout (verified, (group, ticket, bytes))
    otherwise UnavailableTable

pub inode-table is fn (descriptor : Descriptor) -> InodeTable
  descriptor
    ChecksummedDescriptor observed then descriptor-table observed
    otherwise UnavailableTable

# TK-DEC-463. A slot belongs to one table. Use the one-based
# inode number only after establishing its group-relative position.
slot-range is fn (
  (prior : Int, descriptor : Int, group : Int),
  (start : Int, count : Int, width : Int, number : Int, ticket : Int, space : Int)
) -> Optional (Int, Int, Int, Int)
  absent : Optional (Int, Int, Int, Int) is None
  index is (number - 1) - (group * count)
  inside is (number > 0) and ((index >= 0) and (index < count))
  fresh is (ticket > 0) and ((not (ticket = prior)) and (not (ticket = descriptor)))
  inside and (fresh and (width <= space))
    false then absent
    true then Some (ticket, start + (width * index), width, space)

slot-request is fn (
  (start : Int, count : Int, width : Int),
  (identity : (Int, Int, Int), number : Int, ticket : Int, space : Int)
) -> Optional (Int, Int, Int, Int)
  slot-range (identity, (start, count, width, number, ticket, space))

slot-selection is fn (
  (region : (Int, Int, Int, Int, Int, Int), request : Optional (Int, Int, Int, Int)),
  (size : Int, incompatible : Int, readonly : Int, seed : Int)
) -> Selection
  request
    None then NoSelection
    Some chosen then SelectedRange (region, chosen, seed)

table-slot is fn (
  (region : (Int, Int, Int, Int, Int, Int), identity : (Int, Int, Int), slots : (Int, Int, Int), context : (Int, Int, Int, Int)),
  (number : Int, ticket : Int, space : Int)
) -> Selection
  slot-selection ((region, slot-request (slots, (identity, number, ticket, space))), context)

inode-selection is fn (table : InodeTable, input : (Int, Int, Int)) -> Selection
  table
    ReadyTable fields then table-slot (fields, input)
    otherwise NoSelection

pub inode-read is fn (
  table : InodeTable, input : (Int, Int, Int)
) -> Optional ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int))
  selected-request (inode-selection (table, input))

# TK-DEC-464. Carry the original slot and its own metadata seed.
pub Inode is Union
  UnavailableInode
  InvalidInodeExtension
  BadInodeChecksum
  ChecksummedInode : (InodeTable, Int, Int, Int, List Int)

extra-size is fn (bytes : List Int) -> Int
  (entry-count bytes) = 128
    true then 0
    false then little (bytes, 128, 2)

# A missing high field leaves the bytes at 130 and 131 intact.
inode-data is fn (bytes : List Int, high : Boolean) -> List Int
  prefix is bytes select-index (0 .. 124)
  cleared is (prefix append 0) append 0
  high
    false then cleared concat (bytes select-index (126 .. (entry-count bytes)))
    true then clear-high (cleared concat (bytes select-index (126 .. 130)), bytes)

clear-high is fn (prefix : List Int, bytes : List Int) -> List Int
  ((prefix append 0) append 0) concat (bytes select-index (132 .. (entry-count bytes)))

inode-match? is fn (bytes : List Int, (residue : Int, high : Boolean)) -> Boolean
  low is (little (bytes, 124, 2)) = (residue % 65536)
  high
    false then low
    true then low and ((little (bytes, 130, 2)) = (divide (residue, 65536)))

compare-inode is fn (
  (table : InodeTable, number : Int, ticket : Int, seed : Int, bytes : List Int),
  (residue : Int, high : Boolean)
) -> Inode
  inode-match? (bytes, (residue, high))
    false then BadInodeChecksum
    true then ChecksummedInode (table, number, ticket, seed, bytes)

measure-inode is fn (
  (table : InodeTable, number : Int, ticket : Int, bytes : List Int),
  (seed : Int, high : Boolean)
) -> Inode
  checksums crc32c crc32c (seed, inode-data (bytes, high))
    None then UnavailableInode
    Some residue then compare-inode ((table, number, ticket, seed, bytes), (residue, high))

seed-inode is fn (
  (table : InodeTable, number : Int, ticket : Int, bytes : List Int),
  (initial : Int, extra : Int)
) -> Inode
  prefix is (little-word number) concat (bytes select-index (100 .. 104))
  checksums crc32c crc32c (initial, prefix)
    None then UnavailableInode
    Some seed then measure-inode ((table, number, ticket, bytes), (seed, extra >= 4))

inspect-slot is fn (
  (table : InodeTable, number : Int), (initial : Int, ticket : Int, bytes : List Int)
) -> Inode
  extra is extra-size bytes
  valid is ((extra % 4) = 0) and ((128 + extra) <= (entry-count bytes))
  valid
    false then InvalidInodeExtension
    true then seed-inode ((table, number, ticket, bytes), (initial, extra))

from-slot is fn (
  (table : InodeTable, number : Int, delivery : ((Int, Int, Int, Int, Int, Int), Int, Int, Int, List Int)),
  expected : ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int), Int)
) -> Inode
  match-record (expected, delivery)
    None then UnavailableInode
    Some matched then inspect-slot ((table, number), matched)

from-table is fn (
  (table : InodeTable, number : Int, observed : ((Int, Int, Int, Int, Int, Int), Int, Int, Int, List Int)), selected : Selection
) -> Inode
  selected
    SelectedRange expected then from-slot ((table, number, observed), expected)
    otherwise UnavailableInode

pub inode-record is fn (
  (table : InodeTable, number : Int, ticket : Int, space : Int), delivery : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, List Int)
) -> Inode
  delivery
    None then UnavailableInode
    Some observed then from-table ((table, number, observed), inode-selection (table, (number, ticket, space)))

# TK-DEC-465. Root identity and preliminary directory dimensions.
# Keep the checked inode with mode, links, bytes, 512-byte sectors,
# flags and generation. No directory contents have been read yet.
pub Root is Union
  UnavailableRoot
  InvalidRoot
  DirectoryRoot : (Inode, Int, Int, Int, Int, Int, Int)

directory-size is fn (bytes : List Int, incompatible : Int) -> Int
  low is word (bytes, 4)
  (incompatible % 32768) >= 16384
    false then low
    true then low + ((word (bytes, 108)) * 4294967296)

sector-count is fn (count : Int, (flags : Int, size : Int)) -> Int
  (flags % 524288) >= 262144
    true then count * (divide (size, 512))
    false then count

inode-sectors is fn (bytes : List Int, (readonly : Int, size : Int, flags : Int)) -> Int
  low is word (bytes, 28)
  high is little (bytes, 116, 2)
  (readonly % 16) >= 8
    false then low
    true then sector-count (low + (high * 4294967296), (flags, size))

root-fields is fn (
  (inode : Inode, bytes : List Int),
  (size : Int, incompatible : Int, readonly : Int, initial : Int)
) -> Root
  mode is little (bytes, 0, 2)
  links is little (bytes, 26, 2)
  flags is word (bytes, 32)
  length is directory-size (bytes, incompatible)
  sectors is inode-sectors (bytes, (readonly, size, flags))
  directory is (mode >= 16384) and (mode < 20480)
  positive is (length > 0) and (length < 9223372036854775808)
  (directory and positive) and ((links > 0) and (sectors > 0))
    false then InvalidRoot
    true then DirectoryRoot (inode, mode, links, length, sectors, flags, word (bytes, 100))

root-context is fn (
  (inode : Inode, number : Int, bytes : List Int), (region : (Int, Int, Int, Int, Int, Int), identity : (Int, Int, Int), slots : (Int, Int, Int), context : (Int, Int, Int, Int))
) -> Root
  number = 2
    false then InvalidRoot
    true then root-fields ((inode, bytes), context)

root-table is fn (
  inode : Inode, (table : InodeTable, number : Int, ticket : Int, seed : Int, bytes : List Int)
) -> Root
  table
    ReadyTable fields then root-context ((inode, number, bytes), fields)
    otherwise UnavailableRoot

pub root-directory is fn (inode : Inode) -> Root
  inode
    ChecksummedInode observed then root-table (inode, observed)
    otherwise UnavailableRoot

# TK-DEC-466. Only the inode bitmap bytes covered by the checksum
# belong to this request. Leave the block padding to the block reader.
pub InodeMap is Union
  UnavailableMap
  BadBitmapChecksum
  CheckedMap : (Descriptor, InodeTable, Int, List Int)

bitmap-length is fn ((start : Int, count : Int, width : Int)) -> Int
  (count % 8) = 0
    true then divide (count, 8)
    false then 0

fresh-ticket? is fn ((prior : Int, descriptor : Int, group : Int), ticket : Int) -> Boolean
  (ticket > 0) and ((not (ticket = prior)) and (not (ticket = descriptor)))

bitmap-range is fn (
  (region : (Int, Int, Int, Int, Int, Int), block : Int, length : Int, ticket : Int, space : Int),
  (size : Int, incompatible : Int, readonly : Int, seed : Int)
) -> Selection
  request is (ticket, block * size, length, space)
  (length > 0) and (length <= space)
    true then SelectedRange (region, request, seed)
    false then NoSelection

bitmap-location is fn (
  (region : (Int, Int, Int, Int, Int, Int), identity : (Int, Int, Int), slots : (Int, Int, Int), context : (Int, Int, Int, Int)),
  (block : Int, ticket : Int, space : Int)
) -> Selection
  fresh-ticket? (identity, ticket)
    false then NoSelection
    true then bitmap-range ((region, block, bitmap-length slots, ticket, space), context)

bitmap-plan is fn (
  table : InodeTable, (bytes : List Int, ticket : Int, space : Int)
) -> Selection
  table
    ReadyTable fields then bitmap-location (fields, (pointer (bytes, 4), ticket, space))
    otherwise NoSelection

bitmap-selection is fn (
  (primary : Primary, group : Int, serial : Int, bytes : List Int),
  (table : InodeTable, ticket : Int, space : Int)
) -> Selection
  bitmap-plan (table, (bytes, ticket, space))

pub inode-bitmap-read is fn (
  descriptor : Descriptor, (ticket : Int, space : Int)
) -> Optional ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int))
  absent : Optional ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int)) is None
  descriptor
    ChecksummedDescriptor row then selected-request (bitmap-selection (row, (inode-table descriptor, ticket, space)))
    otherwise absent

bitmap-match? is fn (bytes : List Int, residue : Int) -> Boolean
  low is (little (bytes, 26, 2)) = (residue % 65536)
  (entry-count bytes) >= 60
    false then low
    true then low and ((little (bytes, 58, 2)) = (divide (residue, 65536)))

compare-bitmap is fn (
  (descriptor : Descriptor, table : InodeTable, ticket : Int, bitmap : List Int),
  (row : List Int, residue : Int)
) -> InodeMap
  bitmap-match? (row, residue)
    false then BadBitmapChecksum
    true then CheckedMap (descriptor, table, ticket, bitmap)

measure-bitmap is fn (
  (descriptor : Descriptor, table : InodeTable, row : List Int),
  (seed : Int, ticket : Int, bitmap : List Int)
) -> InodeMap
  checksums crc32c crc32c (seed, bitmap)
    None then UnavailableMap
    Some residue then compare-bitmap ((descriptor, table, ticket, bitmap), (row, residue))

bitmap-receipt is fn (
  (descriptor : Descriptor, table : InodeTable, row : List Int, delivery : ((Int, Int, Int, Int, Int, Int), Int, Int, Int, List Int)),
  expected : ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int), Int)
) -> InodeMap
  match-record (expected, delivery)
    None then UnavailableMap
    Some matched then measure-bitmap ((descriptor, table, row), matched)

from-bitmap is fn (
  (primary : Primary, group : Int, serial : Int, bytes : List Int),
  (source : Descriptor, table : InodeTable, ticket : Int, space : Int, delivery : ((Int, Int, Int, Int, Int, Int), Int, Int, Int, List Int))
) -> InodeMap
  bitmap-plan (table, (bytes, ticket, space))
    SelectedRange expected then bitmap-receipt ((source, table, bytes, delivery), expected)
    otherwise UnavailableMap

bitmap-source is fn (
  (descriptor : Descriptor, ticket : Int, space : Int), delivery : ((Int, Int, Int, Int, Int, Int), Int, Int, Int, List Int)
) -> InodeMap
  descriptor
    ChecksummedDescriptor row then from-bitmap (row, (descriptor, inode-table descriptor, ticket, space, delivery))
    otherwise UnavailableMap

pub inode-bitmap is fn (
  (descriptor : Descriptor, ticket : Int, space : Int), delivery : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, List Int)
) -> InodeMap
  delivery
    None then UnavailableMap
    Some observed then bitmap-source ((descriptor, ticket, space), observed)

# TK-DEC-467. Unknown, free and allocated are distinct observations.
# Bits within each byte run from the low bit to the high bit.
bit-weight is fn (position : Int) -> Int
  steps is collect (0 iterate ({ i } i + 1) take-while ({ i } i < position))
  steps fold 1 { power, step } power * 2

bit-set? is fn (bytes : List Int, index : Int) -> Boolean
  mask is bit-weight (index % 8)
  byte is little (bytes, divide (index, 8), 1)
  ((divide (byte, mask)) % 2) = 1

inode-bit is fn (
  (prior : Int, serial : Int, group : Int),
  (number : Int, bitmap : List Int)
) -> Optional Boolean
  absent : Optional Boolean is None
  count is (entry-count bitmap) * 8
  index is (number - 1) - (group * count)
  (index >= 0) and (index < count)
    false then absent
    true then Some (bit-set? (bitmap, index))

in-table is fn (
  (region : (Int, Int, Int, Int, Int, Int), identity : (Int, Int, Int), slots : (Int, Int, Int), context : (Int, Int, Int, Int)),
  (number : Int, bitmap : List Int)
) -> Optional Boolean
  absent : Optional Boolean is None
  (bitmap-length slots) = (entry-count bitmap)
    false then absent
    true then inode-bit (identity, (number, bitmap))

allocated is fn (
  (descriptor : Descriptor, table : InodeTable, serial : Int, bitmap : List Int), number : Int
) -> Optional Boolean
  absent : Optional Boolean is None
  table
    ReadyTable fields then in-table (fields, (number, bitmap))
    otherwise absent

pub inode-allocated? is fn (observation : InodeMap, number : Int) -> Optional Boolean
  absent : Optional Boolean is None
  observation
    CheckedMap info then allocated (info, number)
    otherwise absent

known-set? is fn (answer : Optional Boolean) -> Boolean
  answer
    None then false
    Some present then present

slot-table is fn (
  (descriptor : Descriptor, table : InodeTable, serial : Int, bitmap : List Int), (ticket : Int, present : Boolean)
) -> InodeTable
  present and (not (ticket = serial))
    true then table
    false then UnavailableTable

allocated-table is fn (observation : InodeMap, (number : Int, ticket : Int)) -> InodeTable
  observation
    CheckedMap info then slot-table (info, (ticket, known-set? (allocated (info, number))))
    otherwise UnavailableTable

pub allocated-read is fn (
  observation : InodeMap, (number : Int, ticket : Int, space : Int)
) -> Optional ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int))
  inode-read (allocated-table (observation, (number, ticket)), (number, ticket, space))

pub allocated-inode is fn (
  (observation : InodeMap, number : Int, ticket : Int, space : Int),
  delivery : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, List Int)
) -> Inode
  table is allocated-table (observation, (number, ticket))
  inode-record ((table, number, ticket, space), delivery)

# TK-DEC-468. Fix both requests to inode 2 and preserve the map
# that selected this directory for subsequent block mapping.
pub root-read is fn (
  observation : InodeMap, (ticket : Int, space : Int)
) -> Optional ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int))
  allocated-read (observation, (2, ticket, space))

pub RootEntry is Union
  UnavailableRootEntry
  AllocatedDirectory : (InodeMap, Root)

# TK-DEC-506. Iteration and independent name queries cannot establish
# a missing component for an open, even on the same directory.
WalkQuery is Union
  ListingNames
  ExactName : List Int
  StatName : (List Int, (Int, List Int, Boolean, Int))
  OpeningName : (List Int, (Int, Optional List Int, Int, Boolean, Boolean, Boolean, Int))
  OpeningDirectory : (Optional List Int, (Int, Optional List Int, Int, Boolean, Boolean, Boolean, Int))

# TK-DEC-682. The directory supplies ticket history, size, flags, inode
# seed and bytes. The scan owns (first ticket, group count, space),
# disjoint physical reservations and the verified descriptor rows.
pub GroupScan is Union
  InvalidGroups
  GroupRows : (Primary, (Int, Int, Int, Int), (Int, Int, Int, List Int), (Int, Int, Int), List (Int, Int), List (Int, List Int))

# TK-DEC-693, TK-DEC-703. The saved path holds metadata reservations
# and all ancestor ranges. Only the current directory and query
# change when a checked child inherits this complete scan.
GroupContext is Union
  SavedContext : (Optional ((((Int, Int, Int, Int, Int, Int), Int, Int, Int, Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int, Int, (Int, Int, Int, Int, Int, Int)), (Int, Int, Int, Int), (Int, Int, Int, List Int)), (Int, Int, Int), List (Int, List Int))

WalkGroups is Union
  SavedRows : (GroupContext, (Int, Int, List Int, List (Int, Int), List Int), WalkQuery)

save-rows is fn (
  (primary : Primary, tickets : (Int, Int, Int, Int), directory : (Int, Int, Int, List Int), grant : (Int, Int, Int), path : (Int, Int, List Int, List (Int, Int), List Int), rows : List (Int, List Int)), query : WalkQuery
) -> WalkGroups
  absent : Optional ((((Int, Int, Int, Int, Int, Int), Int, Int, Int, Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int, Int, (Int, Int, Int, Int, Int, Int)), (Int, Int, Int, Int), (Int, Int, Int, List Int)) is None
  primary
    ChecksummedGeometry info then SavedRows (SavedContext (Some (info, tickets, directory), grant, rows), path, query)
    otherwise SavedRows (SavedContext (absent, grant, rows), path, query)

restore-rows is fn (
  (info : (((Int, Int, Int, Int, Int, Int), Int, Int, Int, Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int, Int, (Int, Int, Int, Int, Int, Int)), tickets : (Int, Int, Int, Int), directory : (Int, Int, Int, List Int)),
  (grant : (Int, Int, Int), ranges : List (Int, Int), rows : List (Int, List Int))
) -> GroupScan
  GroupRows (ChecksummedGeometry info, tickets, directory, grant, ranges, rows)

context-scan is fn (
  (snapshot : Optional ((((Int, Int, Int, Int, Int, Int), Int, Int, Int, Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int, Int, (Int, Int, Int, Int, Int, Int)), (Int, Int, Int, Int), (Int, Int, Int, List Int)), grant : (Int, Int, Int), rows : List (Int, List Int)),
  ranges : List (Int, Int)
) -> GroupScan
  snapshot
    None then InvalidGroups
    Some fields then restore-rows (fields, (grant, ranges, rows))

stored-rows is fn (
  (context : GroupContext, path : (Int, Int, List Int, List (Int, Int), List Int), query : WalkQuery)
) -> GroupScan
  context
    SavedContext fields then context-scan (fields, ancestor-ranges path)

walk-scan is fn (saved : WalkGroups) -> GroupScan
  saved
    SavedRows fields then stored-rows fields

# TK-DEC-698. A directory and its later inode selection share
# one request, including the original spelling and access flags.
stored-query is fn (
  (context : GroupContext, path : (Int, Int, List Int, List (Int, Int), List Int), query : WalkQuery)
) -> WalkQuery
  query

group-query is fn (saved : WalkGroups) -> WalkQuery
  saved
    SavedRows fields then stored-query fields

stored-group-path is fn (
  (context : GroupContext, path : (Int, Int, List Int, List (Int, Int), List Int), query : WalkQuery)
) -> (Int, Int, List Int, List (Int, Int), List Int)
  path

group-path is fn (saved : WalkGroups) -> (Int, Int, List Int, List (Int, Int), List Int)
  saved
    SavedRows fields then stored-group-path fields

# TK-DEC-694. Keep one checked descriptor and bitmap, together with
# their table. There is no path from raw directory bytes to a saved map.
WalkMap is Union
  NoWalkMap
  SavedBitmap : (Optional ((((Int, Int, Int, Int, Int, Int), Int, Int, Int, Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int, Int, (Int, Int, Int, Int, Int, Int)), Int, Int, List Int, Int, List Int), InodeTable)

save-map-row is fn (
  (primary : Primary, group : Int, serial : Int, row : List Int),
  (table : InodeTable, ticket : Int, bitmap : List Int)
) -> WalkMap
  primary
    ChecksummedGeometry info then SavedBitmap (Some (info, group, serial, row, ticket, bitmap), table)
    otherwise NoWalkMap

save-checked-map is fn (
  (descriptor : Descriptor, table : InodeTable, ticket : Int, bitmap : List Int)
) -> WalkMap
  descriptor
    ChecksummedDescriptor row then save-map-row (row, (table, ticket, bitmap))
    otherwise NoWalkMap

save-map is fn (observation : InodeMap) -> WalkMap
  observation
    CheckedMap fields then save-checked-map fields
    otherwise NoWalkMap

restore-map is fn (
  (info : (((Int, Int, Int, Int, Int, Int), Int, Int, Int, Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int, Int, (Int, Int, Int, Int, Int, Int)), group : Int, serial : Int, row : List Int, ticket : Int, bitmap : List Int),
  table : InodeTable
) -> InodeMap
  descriptor is ChecksummedDescriptor (ChecksummedGeometry info, group, serial, row)
  CheckedMap (descriptor, table, ticket, bitmap)

stored-map is fn (
  (snapshot : Optional ((((Int, Int, Int, Int, Int, Int), Int, Int, Int, Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int, Int, (Int, Int, Int, Int, Int, Int)), Int, Int, List Int, Int, List Int), table : InodeTable)
) -> InodeMap
  snapshot
    None then UnavailableMap
    Some fields then restore-map (fields, table)

walk-map is fn (saved : WalkMap) -> InodeMap
  saved
    NoWalkMap then UnavailableMap
    SavedBitmap fields then stored-map fields

# TK-DEC-494. Each child retains the same allocation observation as
# its parent. The path names the current and parent inodes, all visited
# numbers including this directory, and ranges of ancestors only.
# The current directory still owns its checked inode and extent map.
# TK-DEC-499. The last path field is the selected relative directory
# prefix, empty at the root and ending in a slash below it.
WalkEntry is Union
  GroupedDirectory : WalkGroups
  GroupedMember : (WalkGroups, WalkMap)
  DirectoryAt : (WalkMap, Root, (Int, Int, List Int, List (Int, Int), List Int), WalkQuery)

directory-path is fn (
  (observation : WalkMap, directory : Root, path : (Int, Int, List Int, List (Int, Int), List Int), query : WalkQuery)
) -> (Int, Int, List Int, List (Int, Int), List Int)
  path

stat-name is fn ((name : List Int, request : (Int, List Int, Boolean, Int))) -> Optional List Int
  Some name

opening-name is fn (
  (name : List Int, request : (Int, Optional List Int, Int, Boolean, Boolean, Boolean, Int))
) -> Optional List Int
  Some name

query-name is fn (query : WalkQuery) -> Optional List Int
  absent : Optional List Int is None
  query
    ListingNames then absent
    OpeningDirectory fields then absent
    ExactName name then Some name
    StatName fields then stat-name fields
    OpeningName fields then opening-name fields

directory-query is fn (
  (observation : WalkMap, directory : Root, path : (Int, Int, List Int, List (Int, Int), List Int), query : WalkQuery)
) -> WalkQuery
  query

group-member-query is fn ((scan : WalkGroups, observation : WalkMap)) -> WalkQuery
  group-query scan

entry-query is fn (entry : WalkEntry) -> WalkQuery
  entry
    DirectoryAt fields then directory-query fields
    GroupedDirectory fields then group-query fields
    GroupedMember fields then group-member-query fields

group-member-path is fn ((scan : WalkGroups, observation : WalkMap)) -> (Int, Int, List Int, List (Int, Int), List Int)
  group-path scan

entry-path is fn (entry : WalkEntry) -> (Int, Int, List Int, List (Int, Int), List Int)
  entry
    DirectoryAt fields then directory-path fields
    GroupedDirectory scan then group-path scan
    GroupedMember fields then group-member-path fields

anchor-pair is fn (
  (current : Int, parent : Int, visited : List Int, ranges : List (Int, Int), prefix : List Int)
) -> (Int, Int)
  (current, parent)

ancestor-ranges is fn (
  (current : Int, parent : Int, visited : List Int, ranges : List (Int, Int), prefix : List Int)
) -> List (Int, Int)
  ranges

directory-prefix is fn (
  (current : Int, parent : Int, visited : List Int, ranges : List (Int, Int), prefix : List Int)
) -> List Int
  prefix

root-entry is fn (observation : InodeMap, directory : Root) -> RootEntry
  directory
    DirectoryRoot facts then AllocatedDirectory (observation, directory)
    otherwise UnavailableRootEntry

pub allocated-root is fn (
  (observation : InodeMap, ticket : Int, space : Int), delivery : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, List Int)
) -> RootEntry
  inode is allocated-inode ((observation, 2, ticket, space), delivery)
  root-entry (observation, root-directory inode)

# TK-DEC-720. Only the exact checksummed delivery may supply a
# condition for read-only root preparation. Inspection stays separate.
pub RootCondition is Enum (UnverifiedSuperblock, UncleanVolume, UnsupportedVolume, InconsistentInternals, CleanSuperblock)

remove-feature is fn (flags : Int, bit : Int) -> Int
  flags >= bit
    true then flags - bit
    false then flags

# Subtract each allowed power of two once, in descending order.
known-features? is fn (flags : Int, allowed : List Int) -> Boolean
  rest is allowed fold flags { left, bit } remove-feature (left, bit)
  rest = 0

root-features? is fn ((compatible : Int, incompatible : Int, readonly : Int)) -> Boolean
  empty : List Int is Empty
  compat is empty append 4096 append 32 append 16 append 8 append 4
  incompat is empty append 8192 append 512 append 128 append 64 append 2
  ro is empty append 4096 append 1024 append 64 append 32 append 8 append 2 append 1
  typed is (incompatible % 4) >= 2
  extents is (incompatible % 128) >= 64
  supported is (known-features? (compatible, compat)) and (known-features? (incompatible, incompat))
  (typed and extents) and (supported and (known-features? (readonly, ro)))

internal-inodes? is fn (
  (first : Int, journal : Int, user : Int, group : Int, project : Int, orphan : Int),
  (compatible : Int, count : Int)
) -> Boolean
  declared is (compatible % 8) >= 4
  journal-ok is (declared and (journal = 8)) or ((not declared) and (journal = 0))
  tracked is (compatible % 8192) >= 4096
  ordinary is (orphan >= first) and (orphan <= count)
  orphan-ok is (tracked and ordinary) or ((not tracked) and (orphan = 0))
  quotas is (user = 0) and ((group = 0) and (project = 0))
  (first <= count) and (quotas and (journal-ok and orphan-ok))

root-internals is fn (bytes : List Int, compatible : Int) -> RootCondition
  identity is bytes select-index (208 .. 224)
  local is identity fold true { ok, b } ok and (b = 0)
  internal is internal-inodes? (member-bounds bytes, (compatible, word (bytes, 0)))
  (local and ((word (bytes, 228)) = 0)) and internal
    true then CleanSuperblock
    false then InconsistentInternals

root-format is fn (bytes : List Int, features : (Int, Int, Int)) -> RootCondition
  linux is ((word (bytes, 72)) = 0) and ((word (bytes, 76)) = 1)
  linux and (root-features? features)
    false then UnsupportedVolume
    true then root-internals (bytes, word (bytes, 92))

root-state is fn (bytes : List Int) -> RootCondition
  incompatible is word (bytes, 96)
  readonly is word (bytes, 100)
  clean is ((little (bytes, 58, 2)) = 1) and ((word (bytes, 232)) = 0)
  replay is (incompatible % 8) >= 4
  orphans is (readonly % 131072) >= 65536
  clean and (not (replay or orphans))
    false then UncleanVolume
    true then root-format (bytes, (word (bytes, 92), incompatible, readonly))

condition-of is fn (
  primary : Primary, (region : (Int, Int, Int, Int, Int, Int), ticket : Int, offset : Int, count : Int, bytes : List Int)
) -> RootCondition
  primary
    ChecksummedGeometry info then root-state bytes
    otherwise UnverifiedSuperblock

pub root-condition is fn (
  source : (Optional (Int, Int, Int, Int, Int, Int), Int),
  delivery : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, List Int)
) -> RootCondition
  delivery
    None then UnverifiedSuperblock
    Some fields then condition-of (primary-geometry (source, delivery), fields)

# TK-DEC-539. The next record retains the checked predecessor.
# Each step spends one ticket regardless of its transfer count.
RootRecord is Union
  NeedPrimary
  NeedDescriptor : Primary
  NeedInodeMap : Descriptor
  NeedRootSlot : InodeMap

pub RootLoad is Union
  RefusedRootLoad
  ReadingRoot : (RootRecord, (Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int))
  MissingRootRead
  UnusableMetadata
  CancelledRootLoad
  LoadedRoot : ((Int, Int, Int, Int, Int, Int), RootEntry)

pub RootLoadPhase is Enum (LoadRefused, LoadingMetadata, LoadReadFailure, MetadataUnavailable, LoadCancelled, RootReady)

pub root-load-phase is fn (load : RootLoad) -> RootLoadPhase
  load
    RefusedRootLoad then LoadRefused
    ReadingRoot data then LoadingMetadata
    MissingRootRead then LoadReadFailure
    UnusableMetadata then MetadataUnavailable
    CancelledRootLoad then LoadCancelled
    LoadedRoot data then RootReady

begin-root-load is fn (
  (device : Int, generation : Int, base : Int, length : Int, unit : Int, limit : Int),
  (first : Int, stop : Int, space : Int)
) -> RootLoad
  region is (device, generation, base, length, unit, limit)
  current is (device > 0) and (generation > 0)
  aligned is (units-fit? (base, unit)) and (units-fit? (length, unit))
  fits is (base >= 0) and ((length >= 2048) and (limit >= unit))
  grant is (first > 0) and (((stop - first) >= 4) and (space >= 1024))
  (current and aligned) and (fits and grant)
    false then RefusedRootLoad
    true then ReadingRoot (NeedPrimary, region, primary-read (first, space))

pub root-load is fn (volume : Optional (Int, Int, Int, Int, Int, Int), grant : (Int, Int, Int)) -> RootLoad
  volume
    None then RefusedRootLoad
    Some region then begin-root-load (region, grant)

# TK-DEC-540. Publish the exact request retained at admission.
load-selection is fn (
  (record : RootRecord, region : (Int, Int, Int, Int, Int, Int), request : (Int, Int, Int, Int))
) -> Optional ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int))
  Some (region, request)

pub root-load-request is fn (
  load : RootLoad
) -> Optional ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int))
  absent : Optional ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int)) is None
  load
    ReadingRoot data then load-selection data
    otherwise absent

pending-root is fn (
  record : RootRecord, (region : (Int, Int, Int, Int, Int, Int), request : (Int, Int, Int, Int))
) -> RootLoad
  ReadingRoot (record, region, request)

next-root-read is fn (
  record : RootRecord, selected : Optional ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int))
) -> RootLoad
  selected
    None then UnusableMetadata
    Some fields then pending-root (record, fields)

after-primary is fn (primary : Primary, (ticket : Int, space : Int)) -> RootLoad
  next-root-read (NeedDescriptor primary, descriptor-read (primary, (0, ticket, space)))

after-descriptor is fn (descriptor : Descriptor, grant : (Int, Int)) -> RootLoad
  next-root-read (NeedInodeMap descriptor, inode-bitmap-read (descriptor, grant))

after-inode-map is fn (observation : InodeMap, grant : (Int, Int)) -> RootLoad
  next-root-read (NeedRootSlot observation, root-read (observation, grant))

finish-root-load is fn (entry : RootEntry, region : (Int, Int, Int, Int, Int, Int)) -> RootLoad
  entry
    UnavailableRootEntry then UnusableMetadata
    AllocatedDirectory data then LoadedRoot (region, entry)

read-root-record is fn (
  (record : RootRecord, region : (Int, Int, Int, Int, Int, Int), ticket : Int, space : Int, fields : ((Int, Int, Int, Int, Int, Int), Int, Int, Int, List Int))
) -> RootLoad
  reply is Some fields
  grant is (ticket + 1, space)
  record
    NeedPrimary then after-primary (primary-geometry ((Some region, ticket), reply), grant)
    NeedDescriptor primary then after-descriptor (group-descriptor ((primary, 0, ticket, space), reply), grant)
    NeedInodeMap descriptor then after-inode-map (inode-bitmap ((descriptor, ticket, space), reply), grant)
    NeedRootSlot observation then finish-root-load (allocated-root ((observation, ticket, space), reply), region)

# Finish checking the report before entering a metadata decoder.
RootUpdate is Union
  KeepRootLoad : RootLoad
  DecodeRoot : (RootRecord, (Int, Int, Int, Int, Int, Int), Int, Int, ((Int, Int, Int, Int, Int, Int), Int, Int, Int, List Int))

root-capacity is fn ((ticket : Int, offset : Int, count : Int, space : Int)) -> Int
  space

check-root-reply is fn (
  (record : RootRecord, region : (Int, Int, Int, Int, Int, Int), request : (Int, Int, Int, Int)),
  (source : (Int, Int, Int, Int, Int, Int), ticket : Int, offset : Int, count : Int, bytes : List Int)
) -> RootUpdate
  exact is exact-record? (request, (ticket, offset, count, entry-count bytes))
  (region = source) and exact
    false then KeepRootLoad UnusableMetadata
    true then DecodeRoot (record, region, ticket, root-capacity request, (source, ticket, offset, count, bytes))

root-load-delivery is fn (
  (record : RootRecord, region : (Int, Int, Int, Int, Int, Int), request : (Int, Int, Int, Int)),
  delivered : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, List Int)
) -> RootUpdate
  delivered
    None then KeepRootLoad MissingRootRead
    Some fields then check-root-reply ((record, region, request), fields)

waiting-root is fn (
  load : RootLoad, delivered : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, List Int)
) -> RootLoad
  delivered
    None then load
    Some fields then MissingRootRead

root-progress is fn (
  (record : RootRecord, region : (Int, Int, Int, Int, Int, Int), request : (Int, Int, Int, Int)),
  report : Record (waiting : Boolean, delivered : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, List Int))
) -> RootUpdate
  data is (record, region, request)
  report waiting
    true then KeepRootLoad (waiting-root (ReadingRoot data, report delivered))
    false then root-load-delivery (data, report delivered)

root-update is fn (
  load : RootLoad,
  report : Record (waiting : Boolean, delivered : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, List Int))
) -> RootUpdate
  load
    ReadingRoot data then root-progress (data, report)
    otherwise KeepRootLoad load

pub root-load-return is fn (
  load : RootLoad,
  report : Record (waiting : Boolean, delivered : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, List Int))
) -> RootLoad
  root-update (load, report)
    KeepRootLoad result then result
    DecodeRoot data then read-root-record data

pub cancel-root-load is fn (load : RootLoad) -> RootLoad
  load
    ReadingRoot data then CancelledRootLoad
    otherwise load

current-entry is fn (
  (region : (Int, Int, Int, Int, Int, Int), entry : RootEntry), source : (Int, Int, Int, Int, Int, Int)
) -> RootEntry
  source = region
    true then entry
    false then UnavailableRootEntry

entry-on is fn (load : RootLoad, source : (Int, Int, Int, Int, Int, Int)) -> RootEntry
  load
    LoadedRoot fields then current-entry (fields, source)
    otherwise UnavailableRootEntry

pub loaded-root is fn (load : RootLoad, volume : Optional (Int, Int, Int, Int, Int, Int)) -> RootEntry
  volume
    None then UnavailableRootEntry
    Some source then entry-on (load, source)

# TK-DEC-681. Fixed reservations precede any movable metadata.
copy-power? is fn (group : Int) -> Boolean
  threes is collect (3 iterate ({ i } i * 3) take-while ({ i } i <= group))
  fives is collect (5 iterate ({ i } i * 5) take-while ({ i } i <= group))
  sevens is collect (7 iterate ({ i } i * 7) take-while ({ i } i <= group))
  powers is threes concat fives concat sevens
  powers fold false { found, n } found or (group = n)

has-copy? is fn (group : Int, readonly : Int) -> Boolean
  (group <= 1) or ((readonly % 2) = 0)
    true then true
    false then copy-power? group

fixed-blocks is fn ((group : Int, readonly : Int), (groups : Int, size : Int, width : Int, reserved : Int)) -> Int
  has-copy? (group, readonly)
    false then 0
    true then (1 + (divide (((groups * width) + size) - 1, size))) + reserved

group-bounds is fn (
  (region : (Int, Int, Int, Int, Int, Int), prior : Int, size : Int, blocks : Int, first : Int, groups : Int, span : Int, per-group : Int, inode : Int, width : Int, compatible : Int, incompatible : Int, readonly : Int),
  (group : Int, reserved : Int)
) -> Optional (Int, Int, Int)
  absent : Optional (Int, Int, Int) is None
  start is first + (group * span)
  stop is group-end (start + span, blocks)
  floor is start + (fixed-blocks ((group, readonly), (groups, size, width, reserved)))
  ordinary is ((incompatible % 32) < 16) and ((compatible % 1024) < 512)
  valid is (group >= 0) and ((group < groups) and (floor <= stop))
  ordinary and (valid and (reserved <= (divide (size, 4))))
    false then absent
    true then Some (start, stop, floor)

checked-bounds is fn (
  (facts : ((Int, Int, Int, Int, Int, Int), Int, Int, Int, Int, Int, Int, Int, Int, Int, Int, Int, Int), seed : Int, creator : Int, reserved : Int, bounds : (Int, Int, Int, Int, Int, Int)),
  group : Int
) -> Optional (Int, Int, Int)
  group-bounds (facts, (group, reserved))

pub group-interval is fn (primary : Primary, group : Int) -> Optional (Int, Int, Int)
  absent : Optional (Int, Int, Int) is None
  primary
    ChecksummedGeometry verified then checked-bounds (verified, group)
    otherwise absent

clear-interval? is fn (ranges : List (Int, Int), (start : Int, stop : Int)) -> Boolean
  ranges fold true { ok, (a, b) } ok and ((b <= start) or (a >= stop))

with-prefix is fn (ranges : List (Int, Int), (start : Int, floor : Int)) -> Optional List (Int, Int)
  start = floor
    true then Some ranges
    false then add-prefix (ranges, (start, floor))

add-prefix is fn (ranges : List (Int, Int), prefix : (Int, Int)) -> Optional List (Int, Int)
  absent : Optional List (Int, Int) is None
  clear-interval? (ranges, prefix)
    false then absent
    true then Some (ranges append prefix)

append-metadata is fn (
  ranges : List (Int, Int), (bitmap : Int, allocation : Int, table : Int, count : Int)
) -> Optional List (Int, Int)
  absent : Optional List (Int, Int) is None
  blocks is (bitmap, bitmap + 1)
  inodes is (allocation, allocation + 1)
  slots is (table, table + count)
  clear is (clear-interval? (ranges, blocks)) and (clear-interval? (ranges, inodes))
  clear and (clear-interval? (ranges, slots))
    false then absent
    true then Some (ranges append blocks append inodes append slots)

row-limits is fn ((start : Int, stop : Int, floor : Int), (first : Int, blocks : Int, incompatible : Int)) -> (Int, Int, Int)
  (incompatible % 1024) >= 512
    true then (first, blocks, first)
    false then (start, stop, first)

fixed-prefix is fn ((start : Int, stop : Int, floor : Int)) -> (Int, Int)
  (start, floor)

reserve-row is fn (
  (region : (Int, Int, Int, Int, Int, Int), prior : Int, size : Int, blocks : Int, first : Int, groups : Int, span : Int, per-group : Int, inode : Int, width : Int, compatible : Int, incompatible : Int, readonly : Int),
  (interval : (Int, Int, Int), ranges : List (Int, Int), row : List Int)
) -> Optional List (Int, Int)
  absent : Optional List (Int, Int) is None
  limits is row-limits (interval, (first, blocks, incompatible))
  metadata is (pointer (row, 0), pointer (row, 4), pointer (row, 8), divide (per-group * inode, size))
  valid is (units-fit? (per-group * inode, size)) and (separate? (metadata, limits))
  with-prefix (ranges, fixed-prefix interval)
    None then absent
    Some seen then checked-ranges ((seen, metadata), valid)

checked-ranges is fn (
  (ranges : List (Int, Int), metadata : (Int, Int, Int, Int)), valid : Boolean
) -> Optional List (Int, Int)
  absent : Optional List (Int, Int) is None
  valid
    false then absent
    true then append-metadata (ranges, metadata)

row-ranges is fn (
  (facts : ((Int, Int, Int, Int, Int, Int), Int, Int, Int, Int, Int, Int, Int, Int, Int, Int, Int, Int), seed : Int, creator : Int, reserved : Int, bounds : (Int, Int, Int, Int, Int, Int)),
  (group : Int, ranges : List (Int, Int), row : List Int)
) -> Optional List (Int, Int)
  absent : Optional List (Int, Int) is None
  group-bounds (facts, (group, reserved))
    None then absent
    Some interval then reserve-row (facts, (interval, ranges, row))

store-group is fn (
  (primary : Primary, tickets : (Int, Int, Int, Int), directory : (Int, Int, Int, List Int), grant : (Int, Int, Int), ranges : List (Int, Int), rows : List (Int, List Int)),
  (serial : Int, row : List Int, reserved : Optional List (Int, Int))
) -> GroupScan
  reserved
    None then InvalidGroups
    Some updated then GroupRows (primary, tickets, directory, grant, updated, rows append (serial, row))

record-group is fn (
  (primary : Primary, tickets : (Int, Int, Int, Int), directory : (Int, Int, Int, List Int), grant : (Int, Int, Int), ranges : List (Int, Int), rows : List (Int, List Int)),
  (serial : Int, row : List Int)
) -> GroupScan
  state is (primary, tickets, directory, grant, ranges, rows)
  primary
    ChecksummedGeometry info then store-group (state, (serial, row, row-ranges (info, (entry-count rows, ranges, row))))
    otherwise InvalidGroups

scan-grant? is fn (tickets : (Int, Int, Int, Int), (ticket : Int, stop : Int, groups : Int)) -> Boolean
  end is (ticket + groups) - 1
  fresh is (initial-tickets tickets) fold true { ok, t } ok and ((t < ticket) or (t >= end))
  fresh and ((ticket > 0) and (end <= stop))

GroupOrigin is Union
  RootGroups : (Primary, Int, List Int, Int, Int, (Int, Int, Int, List Int), (Int, Int, Int))

open-groups is fn (
  (primary : Primary, serial : Int, row : List Int, directory : (Int, Int, Int, List Int), tickets : (Int, Int, Int, Int), groups : Int, width : Int),
  (ticket : Int, stop : Int, space : Int)
) -> GroupScan
  ranges : List (Int, Int) is Empty
  rows : List (Int, List Int) is Empty
  (space >= width) and (scan-grant? (tickets, (ticket, stop, groups)))
    false then InvalidGroups
    true then record-group ((primary, tickets, directory, (ticket, groups, space), ranges, rows), (serial, row))

admit-groups is fn (
  (primary : Primary, serial : Int, row : List Int, allocation : Int, slot : Int, directory : (Int, Int, Int, List Int), grant : (Int, Int, Int)),
  (prior : Int, groups : Int, width : Int)
) -> GroupScan
  open-groups ((primary, serial, row, directory, (prior, serial, allocation, slot), groups, width), grant)

first-group is fn (
  (region : (Int, Int, Int, Int, Int, Int), prior : Int, size : Int, blocks : Int, first : Int, groups : Int, span : Int, per-group : Int, inode : Int, width : Int, compatible : Int, incompatible : Int, readonly : Int),
  origin : GroupOrigin
) -> GroupScan
  ((span % 8) = 0) and ((incompatible % 128) >= 64)
    false then InvalidGroups
    true then checked-origin (origin, (prior, groups, width))

checked-origin is fn (origin : GroupOrigin, context : (Int, Int, Int)) -> GroupScan
  origin
    RootGroups data then admit-groups (data, context)

scan-primary is fn (
  (facts : ((Int, Int, Int, Int, Int, Int), Int, Int, Int, Int, Int, Int, Int, Int, Int, Int, Int, Int), seed : Int, creator : Int, reserved : Int, bounds : (Int, Int, Int, Int, Int, Int)),
  (group : Int, origin : GroupOrigin)
) -> GroupScan
  (creator = 0) and (group = 0)
    true then first-group (facts, origin)
    false then InvalidGroups

scan-descriptor is fn (
  (primary : Primary, group : Int, serial : Int, row : List Int),
  (allocation : Int, slot : Int, directory : (Int, Int, Int, List Int), grant : (Int, Int, Int))
) -> GroupScan
  origin is RootGroups (primary, serial, row, allocation, slot, directory, grant)
  primary
    ChecksummedGeometry info then scan-primary (info, (group, origin))
    otherwise InvalidGroups

scan-observation is fn (
  (descriptor : Descriptor, table : InodeTable, allocation : Int, bitmap : List Int),
  (slot : Int, directory : (Int, Int, Int, List Int), grant : (Int, Int, Int))
) -> GroupScan
  descriptor
    ChecksummedDescriptor row then scan-descriptor (row, (allocation, slot, directory, grant))
    otherwise InvalidGroups

scan-slot is fn (
  (table : InodeTable, number : Int, slot : Int, seed : Int, bytes : List Int),
  (observation : InodeMap, length : Int, flags : Int, grant : (Int, Int, Int))
) -> GroupScan
  observation
    CheckedMap info then scan-observation (info, (slot, (length, flags, seed, bytes), grant))
    otherwise InvalidGroups

scan-directory is fn (
  (inode : Inode, mode : Int, links : Int, length : Int, sectors : Int, flags : Int, generation : Int),
  (observation : InodeMap, grant : (Int, Int, Int))
) -> GroupScan
  inode
    ChecksummedInode info then scan-slot (info, (observation, length, flags, grant))
    otherwise InvalidGroups

scan-entry is fn ((observation : InodeMap, directory : Root), grant : (Int, Int, Int)) -> GroupScan
  directory
    DirectoryRoot info then scan-directory (info, (observation, grant))
    otherwise InvalidGroups

pub group-scan is fn (entry : RootEntry, grant : (Int, Int, Int)) -> GroupScan
  entry
    AllocatedDirectory fields then scan-entry (fields, grant)
    otherwise InvalidGroups

scan-input is fn ((ticket : Int, groups : Int, space : Int), group : Int) -> (Int, Int, Int)
  (group, (ticket + group) - 1, space)

scan-selection is fn ((primary : Primary, tickets : (Int, Int, Int, Int), directory : (Int, Int, Int, List Int), grant : (Int, Int, Int), ranges : List (Int, Int), rows : List (Int, List Int))) -> Selection
  selection (primary, scan-input (grant, entry-count rows))

pub group-scan-read is fn (scan : GroupScan) -> Optional ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int))
  absent : Optional ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int)) is None
  scan
    InvalidGroups then absent
    GroupRows fields then selected-request (scan-selection fields)

group-count is fn ((ticket : Int, groups : Int, space : Int)) -> Int
  groups

scan-complete? is fn ((primary : Primary, tickets : (Int, Int, Int, Int), directory : (Int, Int, Int, List Int), grant : (Int, Int, Int), ranges : List (Int, Int), rows : List (Int, List Int))) -> Boolean
  (entry-count rows) = (group-count grant)

pub groups-ready? is fn (scan : GroupScan) -> Boolean
  scan
    InvalidGroups then false
    GroupRows fields then scan-complete? fields

received-row is fn (
  (primary : Primary, group : Int, serial : Int, row : List Int), scan : GroupScan
) -> GroupScan
  scan
    InvalidGroups then InvalidGroups
    GroupRows fields then record-group (fields, (serial, row))

receive-group is fn (
  (primary : Primary, tickets : (Int, Int, Int, Int), directory : (Int, Int, Int, List Int), grant : (Int, Int, Int), ranges : List (Int, Int), rows : List (Int, List Int)),
  reply : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, List Int)
) -> GroupScan
  fields is (primary, tickets, directory, grant, ranges, rows)
  reply
    None then InvalidGroups
    Some observed then add-group (GroupRows fields, from-selection ((primary, entry-count rows, observed), scan-selection fields))

add-group is fn (scan : GroupScan, descriptor : Descriptor) -> GroupScan
  descriptor
    ChecksummedDescriptor row then received-row (row, scan)
    otherwise InvalidGroups

pub group-scan-return is fn (scan : GroupScan, reply : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, List Int)) -> GroupScan
  scan
    InvalidGroups then InvalidGroups
    GroupRows fields then receive-group (fields, reply)

# TK-DEC-721. Keep one partition and ticket interval from the
# superblock through the last descriptor. Never import a prior load.
pub RootPreparation is Union
  NoRootGrant
  PreparingInode : (RootLoad, (Int, Int, Int))
  RejectedPrimary : RootCondition
  PreparingGroups : ((Int, Int, Int, Int, Int, Int), GroupScan, (Int, Int, Int))
  FailedPreparation
  CancelledPreparation
  PreparedDirectory : ((Int, Int, Int, Int, Int, Int), GroupScan, (Int, Int, Int))

pub PreparationPhase is Enum (PreparationRefused, ReadingRootInode, PrimaryRefused, ReadingGroups, PreparationFailed, PreparationCancelled, DirectoryPrepared)

pub root-preparation-phase is fn (state : RootPreparation) -> PreparationPhase
  state
    NoRootGrant then PreparationRefused
    PreparingInode data then ReadingRootInode
    RejectedPrimary reason then PrimaryRefused
    PreparingGroups data then ReadingGroups
    FailedPreparation then PreparationFailed
    CancelledPreparation then PreparationCancelled
    PreparedDirectory data then DirectoryPrepared

prepare-groups is fn (
  (region : (Int, Int, Int, Int, Int, Int), grant : (Int, Int, Int)), scan : GroupScan
) -> RootPreparation
  groups-ready? scan
    true then PreparedDirectory (region, scan, grant)
    false then pending-groups (region, scan, grant)

pending-groups is fn (
  (region : (Int, Int, Int, Int, Int, Int), scan : GroupScan, grant : (Int, Int, Int))
) -> RootPreparation
  group-scan-read scan
    None then FailedPreparation
    Some request then PreparingGroups (region, scan, grant)

prepare-entry is fn (
  (region : (Int, Int, Int, Int, Int, Int), entry : RootEntry), grant : (Int, Int, Int)
) -> RootPreparation
  prepare-groups ((region, grant), group-scan (entry, grant))

prepare-load is fn (load : RootLoad, grant : (Int, Int, Int)) -> RootPreparation
  load
    RefusedRootLoad then NoRootGrant
    ReadingRoot data then PreparingInode (load, grant)
    LoadedRoot data then prepare-entry (data, grant)
    otherwise FailedPreparation

pub prepare-root is fn (
  volume : Optional (Int, Int, Int, Int, Int, Int), (first : Int, stop : Int, space : Int)
) -> RootPreparation
  prepare-load (root-load (volume, (first, stop, space)), (first + 4, stop, space))

# TK-DEC-725. A board hands off one partition with its exact
# remaining interval. Do not supply another ticket or capacity.
prepare-selection is fn (
  (region : (Int, Int, Int, Int, Int, Int), first : Int, stop : Int, space : Int)
) -> RootPreparation
  prepare-root (Some region, (first, stop, space))

pub prepare-selected-root is fn (
  selection : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int)
) -> RootPreparation
  selection
    None then NoRootGrant
    Some fields then prepare-selection fields

preparing-record is fn (
  (load : RootLoad, grant : (Int, Int, Int))
) -> Optional ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int))
  root-load-request load

preparing-row is fn (
  (region : (Int, Int, Int, Int, Int, Int), scan : GroupScan, grant : (Int, Int, Int))
) -> Optional ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int))
  group-scan-read scan

pub root-preparation-request is fn (
  state : RootPreparation
) -> Optional ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int))
  absent : Optional ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int)) is None
  state
    PreparingInode data then preparing-record data
    PreparingGroups data then preparing-row data
    otherwise absent

enough-rows? is fn (
  (region : (Int, Int, Int, Int, Int, Int), ticket : Int, size : Int, blocks : Int, first : Int, groups : Int, span : Int, per-group : Int, inode : Int, descriptor : Int, compatible : Int, incompatible : Int, readonly : Int),
  (start : Int, stop : Int, space : Int)
) -> Boolean
  ((start + groups) - 1) <= stop

room-for-scan? is fn (
  (facts : ((Int, Int, Int, Int, Int, Int), Int, Int, Int, Int, Int, Int, Int, Int, Int, Int, Int, Int), seed : Int, creator : Int, reserved : Int, bounds : (Int, Int, Int, Int, Int, Int)),
  grant : (Int, Int, Int)
) -> Boolean
  enough-rows? (facts, grant)

scan-budget? is fn (primary : Primary, grant : (Int, Int, Int)) -> Boolean
  primary
    ChecksummedGeometry info then room-for-scan? (info, grant)
    otherwise false

prepare-descriptor is fn (
  (primary : Primary, ticket : Int, space : Int), grant : (Int, Int, Int)
) -> RootPreparation
  scan-budget? (primary, grant)
    false then NoRootGrant
    true then prepare-load (after-primary (primary, (ticket + 1, space)), grant)

prepare-primary is fn (
  (primary : Primary, ticket : Int, space : Int),
  (fields : ((Int, Int, Int, Int, Int, Int), Int, Int, Int, List Int), grant : (Int, Int, Int))
) -> RootPreparation
  condition is condition-of (primary, fields)
  condition
    CleanSuperblock then prepare-descriptor ((primary, ticket, space), grant)
    otherwise RejectedPrimary condition

prepare-record is fn (
  (record : RootRecord, region : (Int, Int, Int, Int, Int, Int), ticket : Int, space : Int, fields : ((Int, Int, Int, Int, Int, Int), Int, Int, Int, List Int)),
  grant : (Int, Int, Int)
) -> RootPreparation
  record
    NeedPrimary then prepare-primary ((inspect ((region, ticket), fields), ticket, space), (fields, grant))
    otherwise prepare-load (read-root-record (record, region, ticket, space, fields), grant)

prepare-inode-return is fn (
  (load : RootLoad, grant : (Int, Int, Int)),
  report : Record (waiting : Boolean, delivered : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, List Int))
) -> RootPreparation
  root-update (load, report)
    KeepRootLoad result then prepare-load (result, grant)
    DecodeRoot data then prepare-record (data, grant)

wait-for-group is fn (
  state : RootPreparation, delivered : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, List Int)
) -> RootPreparation
  delivered
    None then state
    Some fields then FailedPreparation

after-group is fn ((ticket : Int, stop : Int, space : Int)) -> (Int, Int, Int)
  (ticket + 1, stop, space)

prepare-group-return is fn (
  (region : (Int, Int, Int, Int, Int, Int), scan : GroupScan, grant : (Int, Int, Int)),
  report : Record (waiting : Boolean, delivered : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, List Int))
) -> RootPreparation
  report waiting
    false then prepare-groups ((region, after-group grant), group-scan-return (scan, report delivered))
    true then wait-for-group (PreparingGroups (region, scan, grant), report delivered)

pub root-preparation-return is fn (
  state : RootPreparation,
  report : Record (waiting : Boolean, delivered : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, List Int))
) -> RootPreparation
  state
    PreparingInode data then prepare-inode-return (data, report)
    PreparingGroups data then prepare-group-return (data, report)
    otherwise state

pub cancel-root-preparation is fn (state : RootPreparation) -> RootPreparation
  state
    PreparingInode data then CancelledPreparation
    PreparingGroups data then CancelledPreparation
    otherwise state

prepared-on is fn (
  (region : (Int, Int, Int, Int, Int, Int), scan : GroupScan, grant : (Int, Int, Int)), source : (Int, Int, Int, Int, Int, Int)
) -> GroupScan
  source = region
    true then scan
    false then InvalidGroups

prepared-at is fn (state : RootPreparation, source : (Int, Int, Int, Int, Int, Int)) -> GroupScan
  state
    PreparedDirectory data then prepared-on (data, source)
    otherwise InvalidGroups

pub prepared-groups is fn (
  state : RootPreparation, source : Optional (Int, Int, Int, Int, Int, Int)
) -> GroupScan
  source
    None then InvalidGroups
    Some region then prepared-at (state, region)

# TK-DEC-726, TK-DEC-760. Both the next read and final release need
# the original assignment. Only a complete scan can release a root.
assigned-rows? is fn (
  (primary : Primary, tickets : (Int, Int, Int, Int), directory : (Int, Int, Int, List Int), grant : (Int, Int, Int), ranges : List (Int, Int), rows : List (Int, List Int)),
  (first : Int, stop : Int, space : Int, remaining : (Int, Int, Int))
) -> Boolean
  count is entry-count rows
  groups is group-count grant
  next is (first + 3) + count
  initial is tickets = (first, first + 1, first + 2, first + 3)
  scan is (count > 0) and (grant = (first + 4, groups, space))
  progress is count <= groups
  tail is (((first + 3) + groups) <= stop) and (remaining = (next, stop, space))
  (initial and scan) and (progress and tail)

assigned-scan? is fn (scan : GroupScan, bounds : (Int, Int, Int, (Int, Int, Int))) -> Boolean
  scan
    InvalidGroups then false
    GroupRows fields then assigned-rows? (fields, bounds)

selected-groups is fn (
  (region : (Int, Int, Int, Int, Int, Int), scan : GroupScan, remaining : (Int, Int, Int)),
  (source : (Int, Int, Int, Int, Int, Int), first : Int, stop : Int, space : Int)
) -> GroupScan
  (region = source) and (assigned-scan? (scan, (first, stop, space, remaining)))
    true then scan
    false then InvalidGroups

completed-groups is fn (scan : GroupScan) -> GroupScan
  groups-ready? scan
    true then scan
    false then InvalidGroups

assigned-groups is fn (
  state : RootPreparation, selected : ((Int, Int, Int, Int, Int, Int), Int, Int, Int)
) -> GroupScan
  state
    PreparedDirectory data then completed-groups (selected-groups (data, selected))
    otherwise InvalidGroups

pub selected-root-groups is fn (
  state : RootPreparation, selection : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int)
) -> GroupScan
  selection
    None then InvalidGroups
    Some fields then assigned-groups (state, fields)

# The inode loader keeps its partition with the request. Its saved
# tail starts after the four fixed tickets until the group scan begins.
assigned-record is fn (
  (record : RootRecord, region : (Int, Int, Int, Int, Int, Int), request : (Int, Int, Int, Int)),
  (source : (Int, Int, Int, Int, Int, Int), grant : (Int, Int, Int), expected : (Int, Int, Int))
) -> Optional ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int))
  absent : Optional ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int)) is None
  (region = source) and (grant = expected)
    true then Some (region, request)
    false then absent

assigned-inode-read is fn (
  (load : RootLoad, grant : (Int, Int, Int)),
  (source : (Int, Int, Int, Int, Int, Int), first : Int, stop : Int, space : Int)
) -> Optional ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int))
  absent : Optional ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int)) is None
  load
    ReadingRoot data then assigned-record (data, (source, grant, (first + 4, stop, space)))
    otherwise absent

assigned-root-read is fn (
  state : RootPreparation, selected : ((Int, Int, Int, Int, Int, Int), Int, Int, Int)
) -> Optional ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int))
  absent : Optional ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int)) is None
  state
    PreparingInode data then assigned-inode-read (data, selected)
    PreparingGroups data then group-scan-read (selected-groups (data, selected))
    otherwise absent

pub selected-root-request is fn (
  state : RootPreparation, selection : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int)
) -> Optional ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int))
  absent : Optional ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int)) is None
  selection
    None then absent
    Some fields then assigned-root-read (state, fields)

# TK-DEC-470. This mapping is a candidate for an allocation check.
# Keep the four read tickets, group dimensions, local metadata ranges,
# both checksum seeds and the logical and physical addresses together.
# TK-DEC-473 keeps the incompatible feature word and total inode
# count at the end of the layout for the directory decoder.
# TK-DEC-839. A scan supplies its own bitmap, excluded descriptor
# tickets and reservations. The rest of the block plan is common.
BlockPlacement is Union
  LocalMetadata : (Int, Int, Int, Int)
  ScannedMetadata : ((Int, Int, Int), List (Int, Int))

pub BlockPlan is Union
  NoRootBlock
  MappedRootBlock : ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int, Int), BlockPlacement, (Int, Int, Int, Int), (Int, Int, Int, Int))

outside-metadata? is fn (
  (physical : Int, start : Int, stop : Int),
  (bitmap : Int, allocation : Int, table : Int, end : Int)
) -> Boolean
  clear is ((bitmap < start) or (bitmap >= stop)) and ((allocation < start) or (allocation >= stop))
  clear and ((end <= start) or (table >= stop))

block-high is fn (row : List Int) -> Int
  (entry-count row) >= 58
    false then -1
    true then little (row, 56, 2)

local-run is fn (
  (region : (Int, Int, Int, Int, Int, Int), tickets : (Int, Int, Int, Int), layout : (Int, Int, Int, Int, Int, Int, Int), metadata : (Int, Int, Int, Int), checks : (Int, Int, Int, Int), length : Int, flags : Int, logical : Int),
  (physical : Int, start : Int, stop : Int)
) -> BlockPlan
  local is stop <= (group-limit layout)
  local and (outside-metadata? ((physical, start, stop), metadata))
    false then NoRootBlock
    true then MappedRootBlock (region, tickets, layout, LocalMetadata metadata, checks, (length, flags, logical, physical))

RootLayout is Union
  NoLayout
  ReadyLayout : (((Int, Int, Int, Int, Int, Int), (Int, Int, Int), (Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int), (Int, Int, Int), Int), (Int, Int, Int, Int, Int, List Int))

select-run is fn (
  (region : (Int, Int, Int, Int, Int, Int), prior : Int, size : Int, blocks : Int, first : Int, groups : Int, span : Int, per-group : Int, inode : Int, width : Int, compatible : Int, incompatible : Int, readonly : Int),
  (seed : Int, reserved : Int, serial : Int, row : List Int, allocation : Int, directory : (Int, Int, Int, Int, Int, List Int))
) -> RootLayout
  descriptors is divide (((groups * width) + size) - 1, size)
  floor is ((first + 1) + descriptors) + reserved
  limit is group-end (first + span, blocks)
  table is pointer (row, 8)
  ranges is (pointer (row, 0), pointer (row, 4), table, divide (per-group * inode, size))
  valid is (span % 8) = 0
  extents is (incompatible % 128) >= 64
  local is separate? (ranges, (first, limit, floor))
  isolated is (groups = 1) or ((incompatible % 1024) < 512)
  (valid and isolated) and (extents and local)
    false then NoLayout
    true then ReadyLayout ((region, (prior, serial, allocation), (size, first, limit, span, floor, incompatible, groups * per-group), ranges, (seed, little (row, 24, 2), block-high row), blocks), directory)

inode-run is fn (
  (region : (Int, Int, Int, Int, Int, Int), history : (Int, Int, Int), layout : (Int, Int, Int, Int, Int, Int, Int), ranges : (Int, Int, Int, Int), residues : (Int, Int, Int), blocks : Int),
  (logical : Int, length : Int, flags : Int, ticket : Int, initial : Int, bytes : List Int)
) -> BlockPlan
  address is extent-address (layout, (blocks, logical, length, flags, bytes))
  address
    None then NoRootBlock
    Some extent then local-run ((region, four (history, ticket), layout, table-end ranges, four (residues, initial), length, flags, logical), extent)

group-limit is fn ((size : Int, first : Int, limit : Int, span : Int, floor : Int, features : Int, inodes : Int)) -> Int
  limit

table-end is fn ((bitmap : Int, allocation : Int, start : Int, count : Int)) -> (Int, Int, Int, Int)
  (bitmap, allocation, start, start + count)

four is fn ((a : Int, b : Int, c : Int), d : Int) -> (Int, Int, Int, Int)
  (a, b, c, d)

extent-address is fn (
  (size : Int, first : Int, limit : Int, span : Int, floor : Int, features : Int, inodes : Int),
  (blocks : Int, logical : Int, length : Int, flags : Int, bytes : List Int)
) -> Optional (Int, Int, Int)
  absent : Optional (Int, Int, Int) is None
  extents is (flags % 1048576) >= 524288
  inline is (flags % 536870912) >= 268435456
  fits is (units-fit? (length, size)) and ((logical * size) < length)
  fits and (extents and (not inline))
    false then absent
    true then filesystems ext4-extents initialized ((floor, blocks, logical), bytes select-index (40 .. 100))

primary-run is fn (
  (facts : ((Int, Int, Int, Int, Int, Int), Int, Int, Int, Int, Int, Int, Int, Int, Int, Int, Int, Int), seed : Int, creator : Int, reserved : Int, bounds : (Int, Int, Int, Int, Int, Int)),
  (serial : Int, row : List Int, allocation : Int, directory : (Int, Int, Int, Int, Int, List Int))
) -> RootLayout
  select-run (facts, (seed, reserved, serial, row, allocation, directory))

verified-run is fn (
  primary : Primary, context : (Int, List Int, Int, (Int, Int, Int, Int, Int, List Int))
) -> RootLayout
  primary
    ChecksummedGeometry verified then primary-run (verified, context)
    otherwise NoLayout

descriptor-run is fn (
  (primary : Primary, group : Int, serial : Int, row : List Int),
  (allocation : Int, directory : (Int, Int, Int, Int, Int, List Int))
) -> RootLayout
  initialized is ((little (row, 18, 2)) % 4) < 2
  (group = 0) and initialized
    false then NoLayout
    true then verified-run (primary, (serial, row, allocation, directory))

map-run is fn (
  (descriptor : Descriptor, table : InodeTable, serial : Int, bitmap : List Int),
  directory : (Int, Int, Int, Int, Int, List Int)
) -> RootLayout
  descriptor
    ChecksummedDescriptor row then descriptor-run (row, (serial, directory))
    otherwise NoLayout

record-run is fn (
  (table : InodeTable, number : Int, ticket : Int, seed : Int, bytes : List Int),
  (observation : InodeMap, logical : Int, length : Int, flags : Int)
) -> RootLayout
  observation
    CheckedMap info then map-run (info, (logical, length, flags, ticket, seed, bytes))
    otherwise NoLayout

directory-run is fn (
  (inode : Inode, mode : Int, links : Int, length : Int, sectors : Int, flags : Int, generation : Int),
  (observation : InodeMap, logical : Int)
) -> RootLayout
  inode
    ChecksummedInode record then record-run (record, (observation, logical, length, flags))
    otherwise NoLayout

entry-run is fn ((observation : InodeMap, directory : Root), logical : Int) -> RootLayout
  directory
    DirectoryRoot info then directory-run (info, (observation, logical))
    otherwise NoLayout

resolve-layout is fn ((context : ((Int, Int, Int, Int, Int, Int), (Int, Int, Int), (Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int), (Int, Int, Int), Int), directory : (Int, Int, Int, Int, Int, List Int))) -> BlockPlan
  inode-run (context, directory)

entry-block is fn ((observation : InodeMap, directory : Root), logical : Int) -> BlockPlan
  entry-run ((observation, directory), logical)
    NoLayout then NoRootBlock
    ReadyLayout data then resolve-layout data

walk-block is fn (
  (observation : WalkMap, directory : Root, path : (Int, Int, List Int, List (Int, Int), List Int), query : WalkQuery), logical : Int
) -> BlockPlan
  entry-block ((walk-map observation, directory), logical)

pub root-block is fn (entry : RootEntry, logical : Int) -> BlockPlan
  entry
    AllocatedDirectory fields then entry-block (fields, logical)
    otherwise NoRootBlock

# TK-DEC-683. The full-volume extent check uses the primary floor.
# All fixed and movable reservations are checked again against the
# selected run before selecting the physical group's bitmap.
group-source is fn ((ticket : Int, groups : Int, space : Int), bitmap : Int) -> (Int, Int, Int)
  (bitmap, ticket, (ticket + groups) - 1)

group-candidate is fn (
  (region : (Int, Int, Int, Int, Int, Int), tickets : (Int, Int, Int, Int), layout : (Int, Int, Int, Int, Int, Int, Int), grant : (Int, Int, Int), seed : Int, initial : Int, mapping : (Int, Int, Int, Int), ranges : List (Int, Int)),
  (bitmap : Int, low : Int, high : Int, flags : Int)
) -> BlockPlan
  (flags % 4) >= 2
    true then NoRootBlock
    false then MappedRootBlock (region, tickets, layout, ScannedMetadata (group-source (grant, bitmap), ranges), (seed, low, high, initial), mapping)

group-layout is fn (
  (size : Int, first : Int, blocks : Int, span : Int, floor : Int, features : Int, inodes : Int),
  group : Int
) -> (Int, Int, Int, Int, Int, Int, Int)
  start is first + (group * span)
  (size, start, group-end (start + span, blocks), span, floor, features, inodes)

physical-group is fn (
  (size : Int, first : Int, blocks : Int, span : Int, floor : Int, features : Int, inodes : Int),
  physical : Int
) -> Int
  divide (physical - first, span)

# TK-DEC-685. The same row supplies the two bitmap locations.
descriptor-at is fn (
  (index : Int, answer : Optional (Int, List Int)), (wanted : Int, row : (Int, List Int))
) -> (Int, Optional (Int, List Int))
  index = wanted
    true then (index + 1, Some row)
    false then (index + 1, answer)

scan-row is fn (rows : List (Int, List Int), group : Int) -> (Int, Optional (Int, List Int))
  absent : Optional (Int, List Int) is None
  rows fold (0, absent) { state, row } descriptor-at (state, (group, row))

# Select by the inode group, independently of the physical group
# holding its bitmap or the directory's last data block.
inode-group is fn (
  (region : (Int, Int, Int, Int, Int, Int), prior : Int, size : Int, blocks : Int, first : Int, groups : Int, span : Int, per-group : Int, inode : Int, width : Int, compatible : Int, incompatible : Int, readonly : Int),
  number : Int
) -> Int
  divide (number - 1, per-group)

row-descriptor is fn (
  (primary : Primary, group : Int), (serial : Int, row : List Int)
) -> Descriptor
  ChecksummedDescriptor (primary, group, serial, row)

retained-descriptor is fn (
  (primary : Primary, group : Int), (count : Int, selected : Optional (Int, List Int))
) -> Descriptor
  selected
    None then UnavailableDescriptor
    Some row then row-descriptor ((primary, group), row)

inode-descriptor is fn (
  (facts : ((Int, Int, Int, Int, Int, Int), Int, Int, Int, Int, Int, Int, Int, Int, Int, Int, Int, Int), seed : Int, creator : Int, reserved : Int, bounds : (Int, Int, Int, Int, Int, Int)),
  (primary : Primary, rows : List (Int, List Int), number : Int)
) -> Descriptor
  group is inode-group (facts, number)
  ordinary-inode? (primary, number)
    false then UnavailableDescriptor
    true then retained-descriptor ((primary, group), scan-row (rows, group))

scan-ticket? is fn ((first : Int, groups : Int, space : Int), ticket : Int) -> Boolean
  (ticket >= first) and (ticket < ((first + groups) - 1))

scan-inode is fn (
  (primary : Primary, tickets : (Int, Int, Int, Int), directory : (Int, Int, Int, List Int), grant : (Int, Int, Int), ranges : List (Int, Int), rows : List (Int, List Int)),
  (number : Int, ticket : Int)
) -> Descriptor
  complete is (entry-count rows) = (group-count grant)
  fresh is (next-ticket? (tickets, ticket)) and (not (scan-ticket? (grant, ticket)))
  complete and fresh
    false then UnavailableDescriptor
    true then scan-ordinary ((primary, rows), number)

scan-ordinary is fn (
  (primary : Primary, rows : List (Int, List Int)), number : Int
) -> Descriptor
  primary
    ChecksummedGeometry info then inode-descriptor (info, (primary, rows, number))
    otherwise UnavailableDescriptor

scanned-inode is fn (scan : GroupScan, input : (Int, Int)) -> Descriptor
  scan
    InvalidGroups then UnavailableDescriptor
    GroupRows fields then scan-inode (fields, input)

pub scanned-inode-map-read is fn (
  scan : GroupScan, (number : Int, ticket : Int, space : Int)
) -> Optional ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int))
  inode-bitmap-read (scanned-inode (scan, (number, ticket)), (ticket, space))

bitmap-fields is fn ((serial : Int, row : List Int)) -> (Int, Int, Int, Int)
  (pointer (row, 0), little (row, 24, 2), block-high row, little (row, 18, 2))

selected-group is fn (
  (region : (Int, Int, Int, Int, Int, Int), tickets : (Int, Int, Int, Int), layout : (Int, Int, Int, Int, Int, Int, Int), grant : (Int, Int, Int), seed : Int, initial : Int, mapping : (Int, Int, Int, Int), ranges : List (Int, Int)),
  (count : Int, selected : Optional (Int, List Int))
) -> BlockPlan
  context is (region, tickets, layout, grant, seed, initial, mapping, ranges)
  selected
    None then NoRootBlock
    Some record then group-candidate (context, bitmap-fields record)

group-run is fn (
  (region : (Int, Int, Int, Int, Int, Int), tickets : (Int, Int, Int, Int), volume : (Int, Int, Int, Int, Int, Int, Int), grant : (Int, Int, Int), ranges : List (Int, Int), rows : List (Int, List Int), seed : Int, initial : Int, length : Int, flags : Int, logical : Int),
  (physical : Int, start : Int, stop : Int)
) -> BlockPlan
  group is physical-group (volume, physical)
  layout is group-layout (volume, group)
  mapping is (length, flags, logical, physical)
  selected is scan-row (rows, group)
  context is (region, tickets, layout, grant, seed, initial, mapping, ranges)
  clear-interval? (ranges, (start, stop))
    false then NoRootBlock
    true then selected-group (context, selected)

group-extent is fn (
  (region : (Int, Int, Int, Int, Int, Int), tickets : (Int, Int, Int, Int), volume : (Int, Int, Int, Int, Int, Int, Int), grant : (Int, Int, Int), ranges : List (Int, Int), rows : List (Int, List Int), seed : Int, logical : Int, blocks : Int),
  (length : Int, flags : Int, initial : Int, bytes : List Int)
) -> BlockPlan
  extent-address (volume, (blocks, logical, length, flags, bytes))
    None then NoRootBlock
    Some run then group-run ((region, tickets, volume, grant, ranges, rows, seed, initial, length, flags, logical), run)

# TK-DEC-689. Both root and file reads must use every reservation
# and a complete descriptor set from the same volume.
ScannedVolume is Union
  NoVolume
  CompleteVolume : ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int), List (Int, Int), List (Int, List Int), Int, Int, (Int, Int, Int, List Int))

group-volume is fn (
  (region : (Int, Int, Int, Int, Int, Int), prior : Int, size : Int, blocks : Int, first : Int, groups : Int, span : Int, per-group : Int, inode : Int, width : Int, compatible : Int, incompatible : Int, readonly : Int),
  (tickets : (Int, Int, Int, Int), directory : (Int, Int, Int, List Int), grant : (Int, Int, Int), ranges : List (Int, Int), rows : List (Int, List Int), seed : Int, reserved : Int)
) -> ScannedVolume
  floor is first + (fixed-blocks ((0, readonly), (groups, size, width, reserved)))
  volume is (size, first, blocks, span, floor, incompatible, groups * per-group)
  (entry-count rows) = groups
    false then NoVolume
    true then CompleteVolume (region, tickets, volume, grant, ranges, rows, seed, blocks, directory)

group-geometry is fn (
  (facts : ((Int, Int, Int, Int, Int, Int), Int, Int, Int, Int, Int, Int, Int, Int, Int, Int, Int, Int), seed : Int, creator : Int, reserved : Int, bounds : (Int, Int, Int, Int, Int, Int)),
  (tickets : (Int, Int, Int, Int), directory : (Int, Int, Int, List Int), grant : (Int, Int, Int), ranges : List (Int, Int), rows : List (Int, List Int))
) -> ScannedVolume
  group-volume (facts, (tickets, directory, grant, ranges, rows, seed, reserved))

volume-from-rows is fn (
  (primary : Primary, tickets : (Int, Int, Int, Int), directory : (Int, Int, Int, List Int), grant : (Int, Int, Int), ranges : List (Int, Int), rows : List (Int, List Int))
) -> ScannedVolume
  primary
    ChecksummedGeometry info then group-geometry (info, (tickets, directory, grant, ranges, rows))
    otherwise NoVolume

scan-volume is fn (scan : GroupScan) -> ScannedVolume
  scan
    InvalidGroups then NoVolume
    GroupRows fields then volume-from-rows fields

scanned-block is fn (
  (region : (Int, Int, Int, Int, Int, Int), tickets : (Int, Int, Int, Int), volume : (Int, Int, Int, Int, Int, Int, Int), grant : (Int, Int, Int), ranges : List (Int, Int), rows : List (Int, List Int), seed : Int, blocks : Int, directory : (Int, Int, Int, List Int)),
  logical : Int
) -> BlockPlan
  group-extent ((region, tickets, volume, grant, ranges, rows, seed, logical, blocks), directory)

pub grouped-root-block is fn (scan : GroupScan, logical : Int) -> BlockPlan
  scan-volume scan
    NoVolume then NoRootBlock
    CompleteVolume fields then scanned-block (fields, logical)

# TK-DEC-471. A full bitmap block has three distinct boundaries.
# The group span determines checksum coverage, the actual group end
# starts the padding, and the filesystem block ends the delivery.
pub BlockAllocation is Union
  UnavailableBlockMap
  BadBlockChecksum
  InvalidBlockBitmap
  FreeRootBlock
  AllocatedRootBlock : (BlockPlan, Int)

block-size-of is fn ((size : Int, first : Int, limit : Int, span : Int, floor : Int, features : Int, inodes : Int)) -> Int
  size

bitmap-location is fn ((bitmap : Int, allocation : Int, start : Int, stop : Int)) -> Int
  bitmap

block-seed is fn ((seed : Int, low : Int, high : Int, initial : Int)) -> Int
  seed

next-ticket? is fn (
  (primary : Int, descriptor : Int, allocation : Int, inode : Int), ticket : Int
) -> Boolean
  fresh is (not (ticket = allocation)) and (not (ticket = inode))
  early is (ticket = primary) or (ticket = descriptor)
  (ticket > 0) and (fresh and (not early))

full-block is fn (
  (region : (Int, Int, Int, Int, Int, Int), tickets : (Int, Int, Int, Int), size : Int),
  (number : Int, seed : Int, ticket : Int, space : Int)
) -> Selection
  valid is (space >= size) and (next-ticket? (tickets, ticket))
  choose-range (valid, SelectedRange (region, (ticket, number * size, size, space), seed))

# Both requests exclude every descriptor ticket, including those
# used to locate metadata outside the selected physical group.
group-request is fn (
  (bitmap : Int, first : Int, end : Int),
  (region : (Int, Int, Int, Int, Int, Int), tickets : (Int, Int, Int, Int), size : Int, checks : (Int, Int, Int, Int), mapping : (Int, Int, Int, Int), ticket : Int, space : Int, data : Boolean)
) -> Selection
  (ticket >= first) and (ticket < end)
    true then NoSelection
    false then block-request-kind ((region, tickets, size, ticket, space), (checks, mapping, bitmap, data))

block-request-kind is fn (
  (region : (Int, Int, Int, Int, Int, Int), tickets : (Int, Int, Int, Int), size : Int, ticket : Int, space : Int),
  (checks : (Int, Int, Int, Int), mapping : (Int, Int, Int, Int), bitmap : Int, data : Boolean)
) -> Selection
  data
    false then full-block ((region, tickets, size), (bitmap, block-seed checks, ticket, space))
    true then full-block ((region, tickets, size), (physical-block mapping, inode-initial checks, ticket, space))

grouped-selection is fn (
  (source : (Int, Int, Int), ranges : List (Int, Int)),
  (region : (Int, Int, Int, Int, Int, Int), tickets : (Int, Int, Int, Int), size : Int, checks : (Int, Int, Int, Int), mapping : (Int, Int, Int, Int), ticket : Int, space : Int, data : Boolean)
) -> Selection
  group-request (source, (region, tickets, size, checks, mapping, ticket, space, data))

block-selection is fn (
  (region : (Int, Int, Int, Int, Int, Int), tickets : (Int, Int, Int, Int), layout : (Int, Int, Int, Int, Int, Int, Int), placement : BlockPlacement, checks : (Int, Int, Int, Int), mapping : (Int, Int, Int, Int)),
  (ticket : Int, space : Int, data : Boolean)
) -> Selection
  size is block-size-of layout
  placement
    LocalMetadata metadata then block-request-kind ((region, tickets, size, ticket, space), (checks, mapping, bitmap-location metadata, data))
    ScannedMetadata fields then grouped-selection (fields, (region, tickets, size, checks, mapping, ticket, space, data))

select-bitmap is fn (plan : BlockPlan, (ticket : Int, space : Int)) -> Selection
  plan
    MappedRootBlock fields then block-selection (fields, (ticket, space, false))
    otherwise NoSelection

pub block-bitmap-read is fn (
  plan : BlockPlan, input : (Int, Int)
) -> Optional ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int))
  selected-request (select-bitmap (plan, input))

# Check a half-open range using at most two partial bytes. All bits
# above a short last group's end must also be set in its last byte.
bits-in-byte? is fn (bytes : List Int, (index : Int, start : Int, stop : Int)) -> Boolean
  value is little (bytes, index, 1)
  end is bit-weight stop
  end = 0
    true then false
    false then (value % end) >= (end - (bit-weight start))

full-range? is fn (bytes : List Int, (start : Int, stop : Int)) -> Boolean
  first is divide (start, 8)
  last is divide (stop - 1, 8)
  upper is ((stop - 1) % 8) + 1
  first = last
    true then bits-in-byte? (bytes, (first, start % 8, upper))
    false then multiple-bytes? (bytes, (first, last, start % 8, upper))

multiple-bytes? is fn (
  bytes : List Int, (first : Int, last : Int, lower : Int, upper : Int)
) -> Boolean
  left is bits-in-byte? (bytes, (first, lower, 8))
  right is bits-in-byte? (bytes, (last, 0, upper))
  middle is bytes select-index ((first + 1) .. last)
  whole is middle fold true { ok, b } ok and (b = 255)
  left and (right and whole)

padding? is fn (bytes : List Int, (used : Int, capacity : Int)) -> Boolean
  used = capacity
    true then true
    false then full-range? (bytes, (used, capacity))

local-bits? is fn (
  (bytes : List Int, first : Int), (bitmap : Int, allocation : Int, start : Int, stop : Int)
) -> Boolean
  maps is (bit-set? (bytes, bitmap - first)) and (bit-set? (bytes, allocation - first))
  maps and (full-range? (bytes, (start - first, stop - first)))

structure? is fn (
  (size : Int, first : Int, limit : Int, span : Int, floor : Int, features : Int, inodes : Int),
  (bytes : List Int, metadata : (Int, Int, Int, Int))
) -> Boolean
  trailing is padding? (bytes, (limit - first, span))
  primary is full-range? (bytes, (0, floor - first))
  trailing and (primary and (local-bits? ((bytes, first), metadata)))

block-index is fn (
  (size : Int, first : Int, limit : Int, span : Int, floor : Int, features : Int, inodes : Int), (length : Int, flags : Int, logical : Int, physical : Int)
) -> Int
  physical - first

coverage is fn ((size : Int, first : Int, limit : Int, span : Int, floor : Int, features : Int, inodes : Int)) -> Int
  divide (span, 8)

block-match? is fn ((seed : Int, low : Int, high : Int, initial : Int), residue : Int) -> Boolean
  upper is (high = (-1)) or (high = (divide (residue, 65536)))
  upper and (low = (residue % 65536))

allocated-block is fn (
  plan : BlockPlan, (ticket : Int, index : Int, bytes : List Int)
) -> BlockAllocation
  bit-set? (bytes, index)
    false then FreeRootBlock
    true then AllocatedRootBlock (plan, ticket)

# A flexible group's bitmap describes all metadata physically
# present here. Tables may straddle the group boundary.
reserved-bits? is fn (
  (bytes : List Int, first : Int, limit : Int), (start : Int, stop : Int)
) -> Boolean
  (stop <= first) or (start >= limit)
    true then true
    false then full-range? (bytes, ((clipped-start (start, first)) - first, (group-end (stop, limit)) - first))

clipped-start is fn (start : Int, first : Int) -> Int
  start >= first
    true then start
    false then first

grouped-structure? is fn (
  (size : Int, first : Int, limit : Int, span : Int, floor : Int, features : Int, inodes : Int),
  (bytes : List Int, ranges : List (Int, Int))
) -> Boolean
  reserved is ranges fold true { ok, interval } ok and (reserved-bits? ((bytes, first, limit), interval))
  reserved and (padding? (bytes, (limit - first, span)))

grouped-bitmap? is fn (
  (source : (Int, Int, Int), ranges : List (Int, Int)),
  (layout : (Int, Int, Int, Int, Int, Int, Int), prefix : List Int)
) -> Boolean
  grouped-structure? (layout, (prefix, ranges))

placed-bitmap? is fn (
  (region : (Int, Int, Int, Int, Int, Int), tickets : (Int, Int, Int, Int), layout : (Int, Int, Int, Int, Int, Int, Int), placement : BlockPlacement, checks : (Int, Int, Int, Int), mapping : (Int, Int, Int, Int)),
  prefix : List Int
) -> Boolean
  placement
    LocalMetadata metadata then structure? (layout, (prefix, metadata))
    ScannedMetadata fields then grouped-bitmap? (fields, (layout, prefix))

bitmap-structure? is fn (plan : BlockPlan, prefix : List Int) -> Boolean
  plan
    NoRootBlock then false
    MappedRootBlock fields then placed-bitmap? (fields, prefix)

checked-bits is fn (
  (checks : (Int, Int, Int, Int), index : Int),
  (plan : BlockPlan, ticket : Int, bytes : List Int, prefix : List Int, residue : Int)
) -> BlockAllocation
  block-match? (checks, residue)
    false then BadBlockChecksum
    true then valid-bits ((plan, ticket, bytes, prefix), index)

# Metadata and the selected bit must be inside the checked prefix.
# Inspect all remaining bytes once. The last group's partial byte
# is still in the prefix and needs a separate padding check.
valid-bits is fn (
  (plan : BlockPlan, ticket : Int, bytes : List Int, prefix : List Int), index : Int
) -> BlockAllocation
  suffix is bytes select-index ((entry-count prefix) .. (entry-count bytes))
  filled is suffix fold true { ok, b } ok and (b = 255)
  filled and (bitmap-structure? (plan, prefix))
    false then InvalidBlockBitmap
    true then allocated-block (plan, (ticket, index, prefix))

measure-block-map is fn (
  (layout : (Int, Int, Int, Int, Int, Int, Int), checks : (Int, Int, Int, Int), mapping : (Int, Int, Int, Int)),
  (plan : BlockPlan, seed : Int, ticket : Int, bytes : List Int)
) -> BlockAllocation
  prefix is bytes select-index (0 .. (coverage layout))
  checksums crc32c crc32c (seed, prefix)
    None then UnavailableBlockMap
    Some residue then checked-bits ((checks, block-index (layout, mapping)), (plan, ticket, bytes, prefix, residue))

mapped-receipt is fn (
  (region : (Int, Int, Int, Int, Int, Int), tickets : (Int, Int, Int, Int), layout : (Int, Int, Int, Int, Int, Int, Int), placement : BlockPlacement, checks : (Int, Int, Int, Int), mapping : (Int, Int, Int, Int)),
  (plan : BlockPlan, seed : Int, ticket : Int, bytes : List Int)
) -> BlockAllocation
  measure-block-map ((layout, checks, mapping), (plan, seed, ticket, bytes))

block-receipt is fn (
  plan : BlockPlan, (seed : Int, ticket : Int, bytes : List Int)
) -> BlockAllocation
  plan
    NoRootBlock then UnavailableBlockMap
    MappedRootBlock fields then mapped-receipt (fields, (plan, seed, ticket, bytes))

matched-block is fn (
  selection : Selection, delivery : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, List Int)
) -> Optional (Int, Int, List Int)
  absent : Optional (Int, Int, List Int) is None
  selection
    SelectedRange expected then delivered-block (expected, delivery)
    otherwise absent

delivered-block is fn (
  expected : ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int), Int),
  delivery : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, List Int)
) -> Optional (Int, Int, List Int)
  absent : Optional (Int, Int, List Int) is None
  delivery
    None then absent
    Some observed then match-record (expected, observed)

pub block-bitmap is fn (
  (plan : BlockPlan, ticket : Int, space : Int),
  delivery : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, List Int)
) -> BlockAllocation
  selection is select-bitmap (plan, (ticket, space))
  matched-block (selection, delivery)
    None then UnavailableBlockMap
    Some info then block-receipt (plan, info)

# TK-DEC-472. The allocation selects one complete directory block.
# Keep both new tickets with the original mapping for the directory
# decoder. No name or inode from this block is available yet.
pub DirectoryBlock is Union
  UnavailableDirectoryBlock
  ObservedDirectoryBlock : (BlockAllocation, Int, List Int)

physical-block is fn ((length : Int, flags : Int, logical : Int, physical : Int)) -> Int
  physical

inode-initial is fn ((seed : Int, low : Int, high : Int, initial : Int)) -> Int
  initial

allocation-range is fn (
  (plan : BlockPlan, serial : Int), (ticket : Int, space : Int)
) -> Selection
  serial = ticket
    true then NoSelection
    false then data-range (plan, (ticket, space))

data-range is fn (plan : BlockPlan, (ticket : Int, space : Int)) -> Selection
  plan
    MappedRootBlock fields then block-selection (fields, (ticket, space, true))
    otherwise NoSelection

directory-selection is fn (allocation : BlockAllocation, input : (Int, Int)) -> Selection
  allocation
    AllocatedRootBlock known then allocation-range (known, input)
    otherwise NoSelection

pub directory-block-read is fn (
  allocation : BlockAllocation, input : (Int, Int)
) -> Optional ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int))
  selected-request (directory-selection (allocation, input))

directory-bytes is fn (
  allocation : BlockAllocation, (seed : Int, ticket : Int, bytes : List Int)
) -> DirectoryBlock
  ObservedDirectoryBlock (allocation, ticket, bytes)

pub directory-block is fn (
  (allocation : BlockAllocation, ticket : Int, space : Int),
  delivery : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, List Int)
) -> DirectoryBlock
  selection is directory-selection (allocation, (ticket, space))
  matched-block (selection, delivery)
    None then UnavailableDirectoryBlock
    Some info then directory-bytes (allocation, info)

# TK-DEC-475. Project only facts from this delivery into the plain
# directory decoder. Keep the delivery with the resulting block page.
pub RootListing is Union
  UnavailableListing
  ListedRootBlock : (DirectoryBlock, List (Int, Int, Int, List Int))

LeafInput is Union
  NoLeaf
  ReadyLeaf : ((Int, Int, Int, Int), (Int, Int, List Int))

leaf-fields is fn (
  (size : Int, first : Int, limit : Int, span : Int, floor : Int, features : Int, inodes : Int),
  (flags : Int, logical : Int, initial : Int, bytes : List Int)
) -> LeafInput
  ReadyLeaf ((size, features, flags, initial), (inodes, logical, bytes))

leaf-position is fn (
  (length : Int, flags : Int, logical : Int, physical : Int),
  (layout : (Int, Int, Int, Int, Int, Int, Int), initial : Int, bytes : List Int)
) -> LeafInput
  leaf-fields (layout, (flags, logical, initial, bytes))

leaf-context is fn (
  (region : (Int, Int, Int, Int, Int, Int), tickets : (Int, Int, Int, Int), layout : (Int, Int, Int, Int, Int, Int, Int), placement : BlockPlacement, checks : (Int, Int, Int, Int), mapping : (Int, Int, Int, Int)), bytes : List Int
) -> LeafInput
  leaf-position (mapping, (layout, inode-initial checks, bytes))

leaf-allocation is fn ((plan : BlockPlan, ticket : Int), bytes : List Int) -> LeafInput
  plan
    MappedRootBlock fields then leaf-context (fields, bytes)
    otherwise NoLeaf

leaf-record is fn ((allocation : BlockAllocation, ticket : Int, bytes : List Int)) -> LeafInput
  allocation
    AllocatedRootBlock known then leaf-allocation (known, bytes)
    otherwise NoLeaf

directory-input is fn (block : DirectoryBlock) -> LeafInput
  block
    ObservedDirectoryBlock observed then leaf-record observed
    otherwise NoLeaf

read-leaf is fn (
  (context : (Int, Int, Int, Int), source : (Int, Int, List Int))
) -> Optional List (Int, Int, Int, List Int)
  filesystems ext4-directory first-entries (context, source)

listing is fn (block : DirectoryBlock, result : Optional List (Int, Int, Int, List Int)) -> RootListing
  result
    None then UnavailableListing
    Some rows then ListedRootBlock (block, rows)

pub root-listing is fn (block : DirectoryBlock) -> RootListing
  directory-input block
    NoLeaf then UnavailableListing
    ReadyLeaf fields then listing (block, read-leaf fields)

listed is fn ((block : DirectoryBlock, rows : List (Int, Int, Int, List Int))) -> Optional List (Int, Int, Int, List Int)
  Some rows

pub root-rows is fn (page : RootListing) -> Optional List (Int, Int, Int, List Int)
  absent : Optional List (Int, Int, Int, List Int) is None
  page
    UnavailableListing then absent
    ListedRootBlock observed then listed observed

# TK-DEC-829. Both stages use the same mapping. Only a checked
# allocation can move the walk to data and supply its bitmap ticket.
BlockStage is Union
  NeedMap
  NeedData : Int

# TK-DEC-477. A walk retains its next read and all the earlier
# tickets. One walk owns one copy of its directory, whether waiting
# for a response, moving to the next block or holding a final listing.
WalkRead is Union
  WaitingBlock : (BlockPlan, BlockStage)
  NextBlock
  AtEnd
  DirectoryReady
  Searched : (List Int, (Boolean, Int, Int))

data-action is fn ((plan : BlockPlan, serial : Int)) -> WalkRead
  WaitingBlock (plan, NeedData serial)

# TK-DEC-718. Only the checked root assigns interior blocks.
# Reserve them before the first leaf pointer can be accepted.
WalkIndex is Union
  LeafSequence
  InteriorBlocks : (List (Int, Int, Int), List Int)

pub RootWalk is Union
  UnavailableWalk
  DirectoryWalk : (WalkEntry, Int, Int, List Int, List (Int, Int, Int, List Int), WalkIndex, WalkRead)

# Later reads must also be distinct from the original root inode
# read. Retain all four metadata tickets from the first block plan.
initial-tickets is fn ((primary : Int, descriptor : Int, bitmap : Int, inode : Int)) -> List Int
  empty : List Int is Empty
  empty append primary append descriptor append bitmap append inode

local-history is fn (tickets : (Int, Int, Int, Int), prior : List Int) -> List Int
  (entry-count prior) = 0
    true then initial-tickets tickets
    false then prior

walk-history is fn (
  (region : (Int, Int, Int, Int, Int, Int), tickets : (Int, Int, Int, Int), layout : (Int, Int, Int, Int, Int, Int, Int), placement : BlockPlacement, checks : (Int, Int, Int, Int), mapping : (Int, Int, Int, Int)),
  prior : List Int
) -> List Int
  placement
    LocalMetadata metadata then local-history (tickets, prior)
    ScannedMetadata fields then prior

walk-plan is fn (
  (entry : WalkEntry, logical : Int, length : Int, tickets : List Int, starts : List (Int, Int, Int, List Int), index : WalkIndex),
  plan : BlockPlan
) -> RootWalk
  plan
    MappedRootBlock fields then DirectoryWalk (entry, logical, length, walk-history (fields, tickets), starts, index, WaitingBlock (plan, NeedMap))
    otherwise UnavailableWalk

walk-features is fn (
  (region : (Int, Int, Int, Int, Int, Int), ticket : Int, size : Int, blocks : Int, first : Int, groups : Int, span : Int, per-group : Int, width : Int, descriptor : Int, compatible : Int, incompatible : Int, readonly : Int)
) -> Optional (Int, Int, Int)
  Some (size, compatible, incompatible)

walk-primary is fn (
  (facts : ((Int, Int, Int, Int, Int, Int), Int, Int, Int, Int, Int, Int, Int, Int, Int, Int, Int, Int), seed : Int, creator : Int, reserved : Int, bounds : (Int, Int, Int, Int, Int, Int))
) -> Optional (Int, Int, Int)
  walk-features facts

walk-descriptor is fn ((primary : Primary, group : Int, serial : Int, row : List Int)) -> Optional (Int, Int, Int)
  walk-group-format primary

walk-group-format is fn (primary : Primary) -> Optional (Int, Int, Int)
  absent : Optional (Int, Int, Int) is None
  primary
    ChecksummedGeometry info then walk-primary info
    otherwise absent

walk-table is fn ((descriptor : Descriptor, table : InodeTable, serial : Int, bitmap : List Int)) -> Optional (Int, Int, Int)
  absent : Optional (Int, Int, Int) is None
  descriptor
    ChecksummedDescriptor row then walk-descriptor row
    otherwise absent

walk-format is fn (observation : InodeMap) -> Optional (Int, Int, Int)
  absent : Optional (Int, Int, Int) is None
  observation
    CheckedMap info then walk-table info
    otherwise absent

supported-walk? is fn (
  (size : Int, compatible : Int, incompatible : Int), (length : Int, flags : Int, query : Optional List Int)
) -> Boolean
  query
    None then filesystems ext4-directory linear? ((size, compatible, incompatible), (length, flags))
    Some name then filesystems ext4-directory search-format? ((size, compatible, incompatible), (length, flags, name))

supported-size? is fn (
  (size : Int, compatible : Int, incompatible : Int), (length : Int, flags : Int, query : Optional List Int)
) -> Boolean
  valid is supported-walk? ((size, compatible, incompatible), (length, flags, query))
  valid and (units-fit? (length, size))

walk-size is fn (
  (inode : Inode, mode : Int, links : Int, length : Int, sectors : Int, flags : Int, generation : Int),
  (size : Int, compatible : Int, incompatible : Int, query : Optional List Int)
) -> Optional Int
  absent : Optional Int is None
  supported-size? ((size, compatible, incompatible), (length, flags, query))
    true then Some length
    false then absent

walk-length is fn (
  (directory : Root, query : Optional List Int), (size : Int, compatible : Int, incompatible : Int)
) -> Optional Int
  absent : Optional Int is None
  directory
    DirectoryRoot info then walk-size (info, (size, compatible, incompatible, query))
    otherwise absent

walk-origin is fn ((observation : InodeMap, directory : Root), query : Optional List Int) -> Optional Int
  absent : Optional Int is None
  walk-format observation
    None then absent
    Some facts then walk-length ((directory, query), facts)

root-path is fn (number : Int, ranges : List (Int, Int)) -> (Int, Int, List Int, List (Int, Int), List Int)
  empty : List Int is Empty
  (number, number, empty append number, ranges, empty)

begin-walk is fn ((observation : InodeMap, directory : Root), query : WalkQuery) -> RootWalk
  tickets : List Int is Empty
  rows : List (Int, Int, Int, List Int) is Empty
  ranges : List (Int, Int) is Empty
  entry is DirectoryAt (save-map observation, directory, root-path (2, ranges), query)
  walk-origin ((observation, directory), query-name query)
    None then UnavailableWalk
    Some size then walk-plan ((entry, 0, size, tickets, rows, LeafSequence), entry-block ((observation, directory), 0))

query-root is fn (entry : RootEntry, query : WalkQuery) -> RootWalk
  entry
    AllocatedDirectory fields then begin-walk (fields, query)
    otherwise UnavailableWalk

# TK-DEC-706. Validate the directory and its new query before
# resolving a block. A relative link can retain this same start.
WalkStart is Union
  NoWalkStart
  ReadyDirectory : (WalkEntry, Int)

check-group-start is fn (
  (scan : WalkGroups, features : (Int, Int, Int)),
  (length : Int, flags : Int, initial : Int, bytes : List Int)
) -> WalkStart
  supported-size? (features, (length, flags, query-name (group-query scan)))
    false then NoWalkStart
    true then ReadyDirectory (GroupedDirectory scan, length)

group-start is fn (
  (primary : Primary, tickets : (Int, Int, Int, Int), directory : (Int, Int, Int, List Int), grant : (Int, Int, Int), path : (Int, Int, List Int, List (Int, Int), List Int), rows : List (Int, List Int)),
  query : WalkQuery
) -> WalkStart
  scan is save-rows ((primary, tickets, directory, grant, path, rows), query)
  walk-group-format primary
    None then NoWalkStart
    Some features then check-group-start ((scan, features), directory)

first-block is fn ((entry : WalkEntry, length : Int), history : List Int) -> RootWalk
  rows : List (Int, Int, Int, List Int) is Empty
  resume-block (entry, 0, length, history, rows, LeafSequence)

# TK-DEC-684, TK-DEC-703. Start with the root and descriptor
# tickets once. Each descent keeps the previous walk's history.
grouped-walk is fn (
  (primary : Primary, tickets : (Int, Int, Int, Int), directory : (Int, Int, Int, List Int), grant : (Int, Int, Int), path : (Int, Int, List Int, List (Int, Int), List Int), rows : List (Int, List Int)),
  (query : WalkQuery, history : List Int)
) -> RootWalk
  group-start ((primary, tickets, directory, grant, path, rows), query)
    NoWalkStart then UnavailableWalk
    ReadyDirectory origin then first-block (origin, history)

grouped-query is fn (scan : GroupScan, query : WalkQuery) -> RootWalk
  scan
    InvalidGroups then UnavailableWalk
    GroupRows fields then checked-grouped-walk (fields, query)

checked-grouped-walk is fn (
  (primary : Primary, tickets : (Int, Int, Int, Int), directory : (Int, Int, Int, List Int), grant : (Int, Int, Int), ranges : List (Int, Int), rows : List (Int, List Int)),
  query : WalkQuery
) -> RootWalk
  fields is (primary, tickets, directory, grant, ranges, rows)
  scan-complete? fields
    false then UnavailableWalk
    true then grouped-walk ((primary, tickets, directory, grant, root-path (2, ranges), rows), (query, descriptor-tickets (tickets, rows)))

pub grouped-root-walk is fn (scan : GroupScan) -> RootWalk
  grouped-query (scan, ListingNames)

# TK-DEC-687. Exact searches keep the name until every block passes.
pub grouped-root-search is fn (scan : GroupScan, name : List Int) -> RootWalk
  grouped-query (scan, ExactName name)

pub root-walk is fn (entry : RootEntry) -> RootWalk
  query-root (entry, ListingNames)

pub root-search is fn (entry : RootEntry, name : List Int) -> RootWalk
  query-root (entry, ExactName name)

walk-request is fn (
  (entry : WalkEntry, logical : Int, length : Int, tickets : List Int, starts : List (Int, Int, Int, List Int), index : WalkIndex, action : WalkRead),
  (ticket : Int, space : Int)
) -> Selection
  tickets contains-entry ticket
    true then NoSelection
    false then current-read (action, (ticket, space))

block-request is fn ((plan : BlockPlan, stage : BlockStage), input : (Int, Int)) -> Selection
  stage
    NeedMap then select-bitmap (plan, input)
    NeedData serial then allocation-range ((plan, serial), input)

current-read is fn (action : WalkRead, input : (Int, Int)) -> Selection
  action
    WaitingBlock pending then block-request (pending, input)
    otherwise NoSelection

pub root-walk-read is fn (
  walk : RootWalk, input : (Int, Int)
) -> Optional ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int))
  walk
    DirectoryWalk pending then selected-request (walk-request (pending, input))
    otherwise selected-request NoSelection

after-map is fn (
  (entry : WalkEntry, logical : Int, length : Int, tickets : List Int, starts : List (Int, Int, Int, List Int), index : WalkIndex),
  result : BlockAllocation
) -> RootWalk
  result
    AllocatedRootBlock checked then DirectoryWalk (entry, logical, length, tickets, starts, index, data-action checked)
    otherwise UnavailableWalk

# The search consumes the same verified starts as the iterator.
# Drop them at EOF and retain only the result for this name.
finish-search is fn (
  (entry : WalkEntry, next : Int, length : Int, tickets : List Int, name : List Int),
  result : Optional (Boolean, Int, Int)
) -> RootWalk
  empty : List (Int, Int, Int, List Int) is Empty
  result
    None then UnavailableWalk
    Some found then DirectoryWalk (entry, next, length, tickets, empty, LeafSequence, Searched (name, found))

# TK-DEC-509. This read belongs exclusively to the opening request.
# Keep its rows private until the owner confirms that request.
listing-end is fn (query : WalkQuery) -> WalkRead
  query
    OpeningDirectory fields then DirectoryReady
    otherwise AtEnd

finish-walk is fn (
  (entry : WalkEntry, next : Int, length : Int, tickets : List Int),
  rows : List (Int, Int, Int, List Int)
) -> RootWalk
  query is entry-query entry
  query-name query
    None then DirectoryWalk (entry, next, length, tickets, filesystems ext4-directory with-cookies (rows, length), LeafSequence, listing-end query)
    Some name then finish-search ((entry, next, length, tickets, name), filesystems ext4-directory search-starts (rows, name))

all-referenced? is fn ((ranges : List (Int, Int, Int), seen : List Int), last : Int) -> Boolean
  (entry-count seen) = last

walk-covered? is fn (index : WalkIndex, last : Int) -> Boolean
  index
    LeafSequence then true
    InteriorBlocks blocks then all-referenced? (blocks, last)

finish-covered is fn (
  (entry : WalkEntry, next : Int, length : Int, tickets : List Int),
  (rows : List (Int, Int, Int, List Int), covered : Boolean)
) -> RootWalk
  covered
    false then UnavailableWalk
    true then finish-walk ((entry, next, length, tickets), rows)

advance-walk is fn (
  (entry : WalkEntry, logical : Int, length : Int, tickets : List Int, size : Int),
  (rows : List (Int, Int, Int, List Int), index : WalkIndex)
) -> RootWalk
  next is logical + 1
  (next * size) = length
    false then DirectoryWalk (entry, next, length, tickets, rows, index, NextBlock)
    true then finish-covered ((entry, next, length, tickets), (rows, walk-covered? (index, logical)))

after-leaf is fn (
  (entry : WalkEntry, logical : Int, length : Int, tickets : List Int, size : Int),
  (rows : Optional List (Int, Int, Int, List Int), index : WalkIndex)
) -> RootWalk
  rows
    None then UnavailableWalk
    Some active then advance-walk ((entry, logical, length, tickets, size), (active, index))

reserve-interiors is fn (ranges : List (Int, Int, Int)) -> WalkIndex
  empty : List Int is Empty
  ranges
    Empty then LeafSequence
    Entry (first, rest) then InteriorBlocks (ranges, ranges fold empty { seen, (number, low, high) } seen append number)

after-index-root is fn (
  (entry : WalkEntry, logical : Int, length : Int, tickets : List Int, size : Int),
  (pair : (Int, Int), bytes : List Int, checked : Optional List (Int, Int, Int))
) -> RootWalk
  checked
    None then UnavailableWalk
    Some ranges then after-leaf ((entry, logical, length, tickets, size), (filesystems ext4-directory index-starts (pair, bytes), reserve-interiors ranges))

PageRole is Union
  IndexRootPage
  InteriorPage : (Int, Int)
  NamePage

select-interior is fn (
  (logical : Int, prior : (Boolean, Int, Int)), (number : Int, low : Int, high : Int)
) -> (Boolean, Int, Int)
  number = logical
    true then (true, low, high)
    false then prior

selected-role is fn ((found : Boolean, low : Int, high : Int)) -> PageRole
  found
    true then InteriorPage (low, high)
    false then NamePage

interior-at is fn ((ranges : List (Int, Int, Int), seen : List Int), logical : Int) -> PageRole
  selected-role (ranges fold (false, 0, 0) { prior, row } select-interior ((logical, prior), row))

page-role is fn (index : WalkIndex, (logical : Int, flags : Int)) -> PageRole
  index
    LeafSequence then first-role (logical, flags)
    InteriorBlocks blocks then interior-at (blocks, logical)

first-role is fn (logical : Int, flags : Int) -> PageRole
  (logical = 0) and (flags = 528384)
    true then IndexRootPage
    false then NamePage

after-interior is fn (
  (entry : WalkEntry, logical : Int, length : Int, tickets : List Int, size : Int, rows : List (Int, Int, Int, List Int)),
  (ranges : List (Int, Int, Int), result : Optional List Int)
) -> RootWalk
  result
    None then UnavailableWalk
    Some seen then advance-walk ((entry, logical, length, tickets, size), (rows, InteriorBlocks (ranges, seen)))

check-interior is fn (
  (entry : WalkEntry, logical : Int, length : Int, tickets : List Int, size : Int, rows : List (Int, Int, Int, List Int), seed : Int, bytes : List Int, low : Int, high : Int),
  (ranges : List (Int, Int, Int), seen : List Int)
) -> RootWalk
  result is filesystems ext4-directory indirect-node ((size, length, seed, bytes), (low, high, seen))
  after-interior ((entry, logical, length, tickets, size, rows), (ranges, result))

walk-interior is fn (
  (entry : WalkEntry, logical : Int, length : Int, tickets : List Int, size : Int, rows : List (Int, Int, Int, List Int), seed : Int, bytes : List Int, index : WalkIndex),
  (low : Int, high : Int)
) -> RootWalk
  index
    LeafSequence then UnavailableWalk
    InteriorBlocks blocks then check-interior ((entry, logical, length, tickets, size, rows, seed, bytes, low, high), blocks)

walk-page is fn (
  (entry : WalkEntry, logical : Int, length : Int, tickets : List Int, starts : List (Int, Int, Int, List Int), index : WalkIndex),
  (size : Int, features : Int, flags : Int, seed : Int, inodes : Int, bytes : List Int)
) -> RootWalk
  state is (entry, logical, length, tickets, size)
  pair is anchor-pair (entry-path entry)
  context is (size, features, flags, seed)
  layout is (size, length, seed, inodes)
  input is (inodes, logical, length, bytes, pair, starts)
  page-role (index, (logical, flags))
    IndexRootPage then after-index-root (state, (pair, bytes, filesystems ext4-directory walk-index (layout, (pair, bytes, entry-count starts, features))))
    InteriorPage bounds then walk-interior ((entry, logical, length, tickets, size, starts, seed, bytes, index), bounds)
    NamePage then after-leaf (state, (filesystems ext4-directory append-walk (context, input), index))

walk-delivery is fn (
  (entry : WalkEntry, logical : Int, length : Int, tickets : List Int, starts : List (Int, Int, Int, List Int), index : WalkIndex, inodes : Int, bytes : List Int),
  (size : Int, features : Int, flags : Int, seed : Int)
) -> RootWalk
  walk-page ((entry, logical, length, tickets, starts, index), (size, features, flags, seed, inodes, bytes))

walk-source is fn (
  (entry : WalkEntry, expected : Int, length : Int, tickets : List Int, starts : List (Int, Int, Int, List Int), index : WalkIndex, context : (Int, Int, Int, Int)),
  (inodes : Int, logical : Int, bytes : List Int)
) -> RootWalk
  logical = expected
    false then UnavailableWalk
    true then walk-delivery ((entry, logical, length, tickets, starts, index, inodes, bytes), context)

walk-leaf is fn (
  (entry : WalkEntry, logical : Int, length : Int, tickets : List Int, starts : List (Int, Int, Int, List Int), index : WalkIndex),
  (context : (Int, Int, Int, Int), source : (Int, Int, List Int))
) -> RootWalk
  walk-source ((entry, logical, length, tickets, starts, index, context), source)

after-data is fn (
  (entry : WalkEntry, logical : Int, length : Int, tickets : List Int, starts : List (Int, Int, Int, List Int), index : WalkIndex),
  leaf : LeafInput
) -> RootWalk
  leaf
    NoLeaf then UnavailableWalk
    ReadyLeaf fields then walk-leaf ((entry, logical, length, tickets, starts, index), fields)

walk-block-reply is fn (
  (plan : BlockPlan, stage : BlockStage),
  (entry : WalkEntry, logical : Int, length : Int, tickets : List Int, starts : List (Int, Int, Int, List Int), index : WalkIndex, seed : Int, ticket : Int, bytes : List Int)
) -> RootWalk
  state is (entry, logical, length, tickets append ticket, starts, index)
  stage
    NeedMap then after-map (state, block-receipt (plan, (seed, ticket, bytes)))
    NeedData serial then after-data (state, leaf-allocation ((plan, serial), bytes))

consume-walk is fn (
  (entry : WalkEntry, logical : Int, length : Int, tickets : List Int, starts : List (Int, Int, Int, List Int), index : WalkIndex, action : WalkRead),
  (seed : Int, ticket : Int, bytes : List Int)
) -> RootWalk
  action
    WaitingBlock pending then walk-block-reply (pending, (entry, logical, length, tickets, starts, index, seed, ticket, bytes))
    otherwise UnavailableWalk

accept-walk is fn (
  (entry : WalkEntry, logical : Int, length : Int, tickets : List Int, starts : List (Int, Int, Int, List Int), index : WalkIndex, action : WalkRead),
  (input : (Int, Int), delivery : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, List Int))
) -> RootWalk
  pending is (entry, logical, length, tickets, starts, index, action)
  selection is walk-request (pending, input)
  matched-block (selection, delivery)
    None then UnavailableWalk
    Some reply then consume-walk (pending, reply)

# Leave the decoder before entering the extent lookup for the next
# block. The intermediate position is internal to one return.
resume-block is fn (
  (entry : WalkEntry, logical : Int, length : Int, tickets : List Int, starts : List (Int, Int, Int, List Int), index : WalkIndex)
) -> RootWalk
  entry
    DirectoryAt fields then walk-plan ((entry, logical, length, tickets, starts, index), walk-block (fields, logical))
    GroupedDirectory scan then walk-plan ((entry, logical, length, tickets, starts, index), grouped-root-block (walk-scan scan, logical))
    GroupedMember fields then UnavailableWalk

resume-position is fn (
  (entry : WalkEntry, logical : Int, length : Int, tickets : List Int, rows : List (Int, Int, Int, List Int), index : WalkIndex, action : WalkRead)
) -> RootWalk
  action
    NextBlock then resume-block (entry, logical, length, tickets, rows, index)
    otherwise DirectoryWalk (entry, logical, length, tickets, rows, index, action)

resume-walk is fn (walk : RootWalk) -> RootWalk
  walk
    DirectoryWalk fields then resume-position fields
    otherwise walk

pub root-walk-return is fn (
  (walk : RootWalk, ticket : Int, space : Int),
  delivery : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, List Int)
) -> RootWalk
  walk
    DirectoryWalk pending then resume-walk (accept-walk (pending, ((ticket, space), delivery)))
    otherwise UnavailableWalk

walk-rows is fn (
  (entry : WalkEntry, logical : Int, length : Int, tickets : List Int, rows : List (Int, Int, Int, List Int), index : WalkIndex, action : WalkRead)
) -> Optional List (Int, Int, Int, List Int)
  absent : Optional List (Int, Int, Int, List Int) is None
  action
    AtEnd then Some rows
    otherwise absent

pub root-walk-rows is fn (walk : RootWalk) -> Optional List (Int, Int, Int, List Int)
  absent : Optional List (Int, Int, Int, List Int) is None
  walk
    DirectoryWalk fields then walk-rows fields
    otherwise absent

# Distinguish an invalid walk from an unfinished walk without
# exposing intermediate names, inode bytes or the current allocation.
pub root-walk-failed? is fn (walk : RootWalk) -> Boolean
  walk
    UnavailableWalk then true
    otherwise false

# TK-DEC-480. Keep the name, hint and directory with the selected
# number. A miss is meaningful only on a complete linear walk.
pub RootLookup is Union
  UnavailableLookup
  MissingMember
  AwaitingMemberMap : (WalkGroups, List Int, List Int, Int, Int)
  SelectedMember : (WalkEntry, List Int, List Int, Int, Int)

ordinary-group? is fn ((primary : Primary, group : Int, serial : Int, row : List Int), number : Int) -> Boolean
  ordinary-inode? (primary, number)

ordinary-map? is fn (
  (descriptor : Descriptor, table : InodeTable, serial : Int, bitmap : List Int), number : Int
) -> Boolean
  descriptor
    ChecksummedDescriptor row then ordinary-group? (row, number)
    otherwise false

member-map is fn (observation : InodeMap, number : Int) -> InodeMap
  observation
    CheckedMap info then eligible-map (observation, (ordinary-map? (info, number), number))
    otherwise UnavailableMap

eligible-map is fn (observation : InodeMap, (ordinary : Boolean, number : Int)) -> InodeMap
  ordinary and (known-set? (inode-allocated? (observation, number)))
    true then observation
    false then UnavailableMap

unvisited-map is fn (
  (observation : WalkMap, directory : Root, path : (Int, Int, List Int, List (Int, Int), List Int), query : WalkQuery), number : Int
) -> InodeMap
  visited? (path, number)
    true then UnavailableMap
    false then member-map (walk-map observation, number)

visited? is fn (
  (current : Int, parent : Int, visited : List Int, ranges : List (Int, Int), prefix : List Int), number : Int
) -> Boolean
  visited contains-entry number

selected-map is fn (entry : WalkEntry, number : Int) -> InodeMap
  entry
    DirectoryAt fields then unvisited-map (fields, number)
    GroupedDirectory fields then UnavailableMap
    GroupedMember fields then grouped-member-map (fields, number)

grouped-member-map is fn ((scan : WalkGroups, observation : WalkMap), number : Int) -> InodeMap
  member-map (walk-map observation, number)

selected-member is fn (
  (entry : WalkEntry, tickets : List Int, name : List Int, number : Int, hint : Int),
  observation : InodeMap
) -> RootLookup
  observation
    CheckedMap info then SelectedMember (entry, tickets, name, number, hint)
    otherwise UnavailableLookup

choose-member is fn (
  (entry : WalkEntry, tickets : List Int, name : List Int), (found : Boolean, number : Int, hint : Int)
) -> RootLookup
  found
    false then MissingMember
    true then selected-member ((entry, tickets, name, number, hint), selected-map (entry, number))

# TK-DEC-686, TK-DEC-703. The first descriptor is already among
# the four root observations. Add each further row exactly once.
descriptor-tickets is fn (
  (prior : Int, descriptor : Int, allocation : Int, slot : Int), rows : List (Int, List Int)
) -> List Int
  initial is initial-tickets (prior, descriptor, allocation, slot)
  rows fold initial { seen, (serial, row) } append-descriptor (seen, (descriptor, serial))

append-descriptor is fn (seen : List Int, (first : Int, serial : Int)) -> List Int
  first = serial
    true then seen
    false then seen append serial

group-hit is fn (
  (primary : Primary, tickets : (Int, Int, Int, Int), directory : (Int, Int, Int, List Int), grant : (Int, Int, Int), ranges : List (Int, Int), rows : List (Int, List Int)),
  (scan : WalkGroups, history : List Int, name : List Int, number : Int, hint : Int)
) -> RootLookup
  descriptor is scan-ordinary ((primary, rows), number)
  inode-table descriptor
    ReadyTable fields then AwaitingMemberMap (scan, history, name, number, hint)
    otherwise UnavailableLookup

choose-grouped is fn (
  (scan : WalkGroups, tickets : List Int, name : List Int), (found : Boolean, number : Int, hint : Int)
) -> RootLookup
  found
    false then MissingMember
    true then checked-group-hit (scan, (tickets, name, number, hint))

checked-group-hit is fn (
  scan : WalkGroups, (tickets : List Int, name : List Int, number : Int, hint : Int)
) -> RootLookup
  visited? (group-path scan, number)
    true then UnavailableLookup
    false then unvisited-group-hit (walk-scan scan, (scan, tickets, name, number, hint))

unvisited-group-hit is fn (
  source : GroupScan, (scan : WalkGroups, tickets : List Int, name : List Int, number : Int, hint : Int)
) -> RootLookup
  source
    InvalidGroups then UnavailableLookup
    GroupRows fields then group-hit (fields, (scan, tickets, name, number, hint))

lookup-grouped is fn (
  (scan : WalkGroups, tickets : List Int, name : List Int), result : Optional (Boolean, Int, Int)
) -> RootLookup
  result
    None then UnavailableLookup
    Some found then choose-grouped ((scan, tickets, name), found)

member-map-descriptor is fn (
  (scan : WalkGroups, tickets : List Int, number : Int), ticket : Int
) -> Descriptor
  tickets contains-entry ticket
    true then UnavailableDescriptor
    false then scanned-inode (walk-scan scan, (number, ticket))

member-map-request is fn (
  (scan : WalkGroups, tickets : List Int, name : List Int, number : Int, hint : Int),
  (ticket : Int, space : Int)
) -> Optional ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int))
  descriptor is member-map-descriptor ((scan, tickets, number), ticket)
  inode-bitmap-read (descriptor, (ticket, space))

pub member-map-read is fn (
  lookup : RootLookup, input : (Int, Int)
) -> Optional ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int))
  absent : Optional ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int)) is None
  lookup
    AwaitingMemberMap fields then member-map-request (fields, input)
    otherwise absent

receive-member-map is fn (
  (scan : WalkGroups, tickets : List Int, name : List Int, number : Int, hint : Int),
  (ticket : Int, space : Int, reply : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, List Int))
) -> RootLookup
  descriptor is member-map-descriptor ((scan, tickets, number), ticket)
  observed is inode-bitmap ((descriptor, ticket, space), reply)
  checked is member-map (observed, number)
  entry is GroupedMember (scan, save-map checked)
  selected-member ((entry, tickets append ticket, name, number, hint), checked)

pub member-map-return is fn (
  (lookup : RootLookup, ticket : Int, space : Int), reply : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, List Int)
) -> RootLookup
  lookup
    AwaitingMemberMap fields then receive-member-map (fields, (ticket, space, reply))
    otherwise UnavailableLookup

lookup-complete is fn (
  (entry : WalkEntry, tickets : List Int, rows : List (Int, Int, Int, List Int)), name : List Int
) -> RootLookup
  result is filesystems ext4-directory component (rows, name)
  entry
    GroupedDirectory scan then lookup-grouped ((scan, tickets, name), result)
    GroupedMember fields then UnavailableLookup
    DirectoryAt fields then lookup-local ((entry, tickets, name), result)

lookup-local is fn (
  (entry : WalkEntry, tickets : List Int, name : List Int), result : Optional (Boolean, Int, Int)
) -> RootLookup
  result
    None then UnavailableLookup
    Some found then choose-member ((entry, tickets, name), found)

lookup-walk is fn (
  (entry : WalkEntry, logical : Int, length : Int, tickets : List Int, rows : List (Int, Int, Int, List Int), index : WalkIndex, action : WalkRead),
  name : List Int
) -> RootLookup
  action
    AtEnd then lookup-complete ((entry, tickets, rows), name)
    otherwise UnavailableLookup

pub lookup-root is fn (walk : RootWalk, name : List Int) -> RootLookup
  walk
    DirectoryWalk fields then lookup-walk (fields, name)
    otherwise UnavailableLookup

select-search is fn (
  (entry : WalkEntry, tickets : List Int), (name : List Int, result : (Boolean, Int, Int))
) -> RootLookup
  entry
    GroupedDirectory scan then choose-grouped ((scan, tickets, name), result)
    otherwise choose-member ((entry, tickets, name), result)

completed-search is fn (
  (entry : WalkEntry, logical : Int, length : Int, tickets : List Int, rows : List (Int, Int, Int, List Int), index : WalkIndex, action : WalkRead)
) -> RootLookup
  action
    Searched result then select-search ((entry, tickets), result)
    otherwise UnavailableLookup

pub search-result is fn (walk : RootWalk) -> RootLookup
  walk
    DirectoryWalk fields then completed-search fields
    otherwise UnavailableLookup

pub member-found? is fn (lookup : RootLookup) -> Optional Boolean
  absent : Optional Boolean is None
  lookup
    UnavailableLookup then absent
    AwaitingMemberMap fields then absent
    MissingMember then Some false
    SelectedMember fields then Some true

member-table is fn (
  (entry : WalkEntry, tickets : List Int, number : Int), ticket : Int
) -> InodeTable
  observation is selected-map (entry, number)
  tickets contains-entry ticket
    true then UnavailableTable
    false then allocated-table (observation, (number, ticket))

member-slot is fn (
  (entry : WalkEntry, tickets : List Int, name : List Int, number : Int, hint : Int),
  (ticket : Int, space : Int)
) -> Selection
  table is member-table ((entry, tickets, number), ticket)
  inode-selection (table, (number, ticket, space))

pub member-read is fn (
  lookup : RootLookup, input : (Int, Int)
) -> Optional ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int))
  lookup
    SelectedMember fields then selected-request (member-slot (fields, input))
    otherwise selected-request NoSelection

# TK-DEC-481. Verify the mode independently of the directory hint.
# A Linux mode's high nibble is its DT_* type.
known-kind? is fn (kind : Int) -> Boolean
  special is ((kind = 1) or (kind = 2)) or ((kind = 6) or (kind = 12))
  ordinary is (kind = 4) or ((kind = 8) or (kind = 10))
  special or ordinary

member-length is fn (bytes : List Int, (kind : Int, incompatible : Int)) -> Int
  kind = 8
    true then (word (bytes, 4)) + ((word (bytes, 108)) * 4294967296)
    false then directory-size (bytes, incompatible)

member-fields is fn (
  bytes : List Int, (size : Int, incompatible : Int, readonly : Int, seed : Int)
) -> Optional (Int, Int, Int, Int, Int, Int)
  absent : Optional (Int, Int, Int, Int, Int, Int) is None
  mode is little (bytes, 0, 2)
  kind is divide (mode, 4096)
  links is little (bytes, 26, 2)
  flags is word (bytes, 32)
  length is member-length (bytes, (kind, incompatible))
  active is (links > 0) and (known-kind? kind)
  attribute is (flags % 4194304) >= 2097152
  active and ((not attribute) and (length < 9223372036854775808))
    false then absent
    true then Some (kind, mode, links, length, flags, word (bytes, 100))

member-layout is fn (
  (region : (Int, Int, Int, Int, Int, Int), identity : (Int, Int, Int), slots : (Int, Int, Int), context : (Int, Int, Int, Int)),
  bytes : List Int
) -> Optional (Int, Int, Int, Int, Int, Int)
  member-fields (bytes, context)

member-info is fn (
  (table : InodeTable, number : Int, ticket : Int, seed : Int, bytes : List Int)
) -> Optional (Int, Int, Int, Int, Int, Int)
  absent : Optional (Int, Int, Int, Int, Int, Int) is None
  table
    ReadyTable fields then member-layout (fields, bytes)
    otherwise absent

# This projection checks metadata only. It does not establish allocation.
pub inode-summary is fn (inode : Inode) -> Optional (Int, Int, Int, Int, Int, Int)
  absent : Optional (Int, Int, Int, Int, Int, Int) is None
  inode
    ChecksummedInode fields then member-info fields
    otherwise absent

# TK-DEC-498. The short form stores bytes in place of a block map.
# Only no-dump and no-atime may be set. Reject both halves of a
# nonzero sector count or external attribute block.
short-link? is fn (bytes : List Int) -> Boolean
  kind is divide (little (bytes, 0, 2), 4096)
  live is (kind = 10) and ((little (bytes, 26, 2)) > 0)
  flags is word (bytes, 32)
  allowed is (flags < 256) and ((flags % 64) = 0)
  low is ((word (bytes, 28)) = 0) and ((word (bytes, 104)) = 0)
  high is ((word (bytes, 116)) = 0) and ((word (bytes, 108)) = 0)
  (live and allowed) and (low and high)

short-text is fn (bytes : List Int, length : Int) -> Optional List Int
  absent : Optional List Int is None
  stop is 40 + length
  text is bytes select-index (40 .. stop)
  (not (text contains-entry 0)) and ((little (bytes, stop, 1)) = 0)
    true then Some text
    false then absent

link-record is fn (
  (table : InodeTable, number : Int, ticket : Int, seed : Int, bytes : List Int)
) -> Optional List Int
  absent : Optional List Int is None
  length is word (bytes, 4)
  (short-link? bytes) and ((length > 0) and (length < 60))
    true then short-text (bytes, length)
    false then absent

pub inode-link is fn (inode : Inode) -> Optional List Int
  absent : Optional List Int is None
  inode
    ChecksummedInode fields then link-record fields
    otherwise absent

# TK-DEC-697. A checked target retains one allocation and the
# origin that selected it. A pending lookup cannot describe a file.
# TK-DEC-831. Both origins use the same path and query fields.
MemberSite is Union
  LocalSite : Root
  GroupedSite : GroupContext

MemberRecord is Union
  ChosenMember : (MemberSite, (Int, Int, List Int, List (Int, Int), List Int), WalkQuery, WalkMap, List Int, List Int, Int, Int)

pub MemberTarget is Union
  UnavailableTarget
  VerifiedTarget : (MemberRecord, Inode, (Int, Int, Int, Int, Int, Int))

save-site is fn (
  (site : MemberSite, path : (Int, Int, List Int, List (Int, Int), List Int), query : WalkQuery, observation : WalkMap),
  (tickets : List Int, name : List Int, number : Int, hint : Int, inode : Inode, facts : (Int, Int, Int, Int, Int, Int))
) -> MemberTarget
  observation
    NoWalkMap then UnavailableTarget
    SavedBitmap fields then VerifiedTarget (ChosenMember (site, path, query, observation, tickets, name, number, hint), inode, facts)

local-site is fn (
  (observation : WalkMap, directory : Root, path : (Int, Int, List Int, List (Int, Int), List Int), query : WalkQuery),
  (tickets : List Int, name : List Int, number : Int, hint : Int, inode : Inode, facts : (Int, Int, Int, Int, Int, Int))
) -> MemberTarget
  save-site ((LocalSite directory, path, query, observation), (tickets, name, number, hint, inode, facts))

grouped-site is fn (
  (context : GroupContext, path : (Int, Int, List Int, List (Int, Int), List Int), query : WalkQuery),
  (observation : WalkMap, tickets : List Int, name : List Int, number : Int, hint : Int, inode : Inode, facts : (Int, Int, Int, Int, Int, Int))
) -> MemberTarget
  save-site ((GroupedSite context, path, query, observation), (tickets, name, number, hint, inode, facts))

group-site is fn (
  (scan : WalkGroups, observation : WalkMap),
  (tickets : List Int, name : List Int, number : Int, hint : Int, inode : Inode, facts : (Int, Int, Int, Int, Int, Int))
) -> MemberTarget
  scan
    SavedRows fields then grouped-site (fields, (observation, tickets, name, number, hint, inode, facts))

selected-site is fn (
  (entry : WalkEntry, tickets : List Int, name : List Int, number : Int, hint : Int),
  (inode : Inode, facts : (Int, Int, Int, Int, Int, Int))
) -> MemberTarget
  selected is (tickets, name, number, hint, inode, facts)
  entry
    DirectoryAt fields then local-site (fields, selected)
    GroupedMember fields then group-site (fields, selected)
    GroupedDirectory fields then UnavailableTarget

verified-target is fn ((lookup : RootLookup, inode : Inode), result : Optional (Int, Int, Int, Int, Int, Int)) -> MemberTarget
  lookup
    SelectedMember fields then summarized-target (fields, (inode, result))
    otherwise UnavailableTarget

summarized-target is fn (
  (entry : WalkEntry, tickets : List Int, name : List Int, number : Int, hint : Int),
  (inode : Inode, result : Optional (Int, Int, Int, Int, Int, Int))
) -> MemberTarget
  result
    None then UnavailableTarget
    Some facts then selected-site ((entry, tickets, name, number, hint), (inode, facts))

site-entry is fn (
  (site : MemberSite, path : (Int, Int, List Int, List (Int, Int), List Int), query : WalkQuery, observation : WalkMap)
) -> WalkEntry
  site
    LocalSite directory then DirectoryAt (observation, directory, path, query)
    GroupedSite context then GroupedMember (SavedRows (context, path, query), observation)

selected-record is fn (
  (site : MemberSite, path : (Int, Int, List Int, List (Int, Int), List Int), query : WalkQuery, observation : WalkMap,
   tickets : List Int, name : List Int, number : Int, hint : Int)
) -> RootLookup
  SelectedMember (site-entry (site, path, query, observation), tickets, name, number, hint)

stored-lookup is fn (record : MemberRecord) -> RootLookup
  record
    ChosenMember fields then selected-record fields

member-inode is fn (
  (entry : WalkEntry, tickets : List Int, name : List Int, number : Int, hint : Int),
  (ticket : Int, space : Int, delivery : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, List Int))
) -> Inode
  table is member-table ((entry, tickets, number), ticket)
  inode-record ((table, number, ticket, space), delivery)

read-member is fn (
  (lookup : RootLookup, ticket : Int, space : Int),
  delivery : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, List Int)
) -> Inode
  lookup
    SelectedMember fields then member-inode (fields, (ticket, space, delivery))
    otherwise UnavailableInode

pub member-target is fn (
  (lookup : RootLookup, ticket : Int, space : Int),
  delivery : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, List Int)
) -> MemberTarget
  inode is read-member ((lookup, ticket, space), delivery)
  verified-target ((lookup, inode), inode-summary inode)

# TK-DEC-541. One retained walk supplies the pending directory, the
# exact result at EOF and the original request on a delegated miss.
# Never copy the directory into each alternative of the next action.
ComponentPart is Enum (SearchBlocks, FetchMemberMap, FetchMember)

ComponentAction is Union
  PendingComponent : (ComponentPart, Int, (Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int))
  AbsentComponent
  LoadedComponent : (Inode, (Int, Int, Int, Int, Int, Int), (Int, Int, Int))

pub ComponentLoad is Union
  UnusableComponent
  MissingComponentRead
  CancelledComponent
  TrackedComponent : (RootWalk, ComponentAction)

pub ComponentPhase is Enum (ComponentUnavailable, ComponentReadFailed, ComponentCancelled, SearchingDirectory, ReadingComponentMap, ReadingComponentInode, ComponentMissing, ComponentReady)

pending-phase is fn (
  (part : ComponentPart, stop : Int, region : (Int, Int, Int, Int, Int, Int), request : (Int, Int, Int, Int))
) -> ComponentPhase
  part
    SearchBlocks then SearchingDirectory
    FetchMemberMap then ReadingComponentMap
    FetchMember then ReadingComponentInode

tracked-phase is fn ((walk : RootWalk, action : ComponentAction)) -> ComponentPhase
  action
    PendingComponent fields then pending-phase fields
    AbsentComponent then ComponentMissing
    LoadedComponent fields then ComponentReady

pub component-phase is fn (load : ComponentLoad) -> ComponentPhase
  load
    UnusableComponent then ComponentUnavailable
    MissingComponentRead then ComponentReadFailed
    CancelledComponent then ComponentCancelled
    TrackedComponent fields then tracked-phase fields

pending-component is fn (
  (walk : RootWalk, part : ComponentPart, stop : Int),
  (region : (Int, Int, Int, Int, Int, Int), request : (Int, Int, Int, Int))
) -> ComponentLoad
  TrackedComponent (walk, PendingComponent (part, stop, region, request))

schedule-component is fn (
  (walk : RootWalk, part : ComponentPart, stop : Int),
  selection : Optional ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int))
) -> ComponentLoad
  selection
    None then UnusableComponent
    Some fields then pending-component ((walk, part, stop), fields)

schedule-block is fn (walk : RootWalk, (ticket : Int, stop : Int, space : Int)) -> ComponentLoad
  (ticket > 0) and (ticket < stop)
    false then UnusableComponent
    true then schedule-component ((walk, SearchBlocks, stop), root-walk-read (walk, (ticket, space)))

start-component is fn (
  (entry : WalkEntry, logical : Int, length : Int, tickets : List Int, rows : List (Int, Int, Int, List Int), index : WalkIndex, action : WalkRead),
  grant : (Int, Int, Int)
) -> ComponentLoad
  query-name (entry-query entry)
    None then UnusableComponent
    Some name then schedule-block (DirectoryWalk (entry, logical, length, tickets, rows, index, action), grant)

pub component-load is fn (walk : RootWalk, grant : (Int, Int, Int)) -> ComponentLoad
  walk
    UnavailableWalk then UnusableComponent
    DirectoryWalk fields then start-component (fields, grant)

pending-request is fn (
  (part : ComponentPart, stop : Int, region : (Int, Int, Int, Int, Int, Int), request : (Int, Int, Int, Int))
) -> Optional ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int))
  Some (region, request)

tracked-request is fn (
  (walk : RootWalk, action : ComponentAction)
) -> Optional ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int))
  absent : Optional ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int)) is None
  action
    PendingComponent fields then pending-request fields
    otherwise absent

pub component-request is fn (load : ComponentLoad) -> Optional ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int))
  absent : Optional ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int)) is None
  load
    TrackedComponent fields then tracked-request fields
    otherwise absent

schedule-member is fn (
  (walk : RootWalk, lookup : RootLookup), (ticket : Int, stop : Int, space : Int)
) -> ComponentLoad
  ticket < stop
    false then UnusableComponent
    true then schedule-component ((walk, FetchMember, stop), member-read (lookup, (ticket, space)))

# TK-DEC-688. A grouped hit needs its own allocation read before
# the slot. Keep the search and use its exact result for both reads.
schedule-member-map is fn (
  (walk : RootWalk, lookup : RootLookup), (ticket : Int, stop : Int, space : Int)
) -> ComponentLoad
  ticket < stop
    false then UnusableComponent
    true then schedule-component ((walk, FetchMemberMap, stop), member-map-read (lookup, (ticket, space)))

# A miss needs no inode ticket. An unavailable lookup can proceed
# only if the walk still selects another bitmap or directory block.
after-search-block is fn (walk : RootWalk, grant : (Int, Int, Int)) -> ComponentLoad
  lookup is search-result walk
  lookup
    MissingMember then TrackedComponent (walk, AbsentComponent)
    SelectedMember fields then schedule-member ((walk, lookup), grant)
    UnavailableLookup then schedule-block (walk, grant)
    AwaitingMemberMap fields then schedule-member-map ((walk, lookup), grant)

finish-component is fn ((walk : RootWalk, remaining : (Int, Int, Int)), inode : Inode) -> ComponentLoad
  inode-summary inode
    None then UnusableComponent
    Some facts then TrackedComponent (walk, LoadedComponent (inode, facts, remaining))

# Carry the original EOF position and name result into the slot
# phase. Only the verified map and ticket history have changed.
allocated-search is fn (
  (prior : WalkEntry, logical : Int, length : Int, history : List Int, rows : List (Int, Int, Int, List Int), index : WalkIndex, action : WalkRead),
  (entry : WalkEntry, tickets : List Int)
) -> RootWalk
  DirectoryWalk (entry, logical, length, tickets, rows, index, action)

mapped-search is fn (
  walk : RootWalk, (entry : WalkEntry, tickets : List Int, name : List Int, number : Int, hint : Int)
) -> RootWalk
  walk
    UnavailableWalk then UnavailableWalk
    DirectoryWalk prior then allocated-search (prior, (entry, tickets))

allocated-component is fn (
  (walk : RootWalk, grant : (Int, Int, Int)), lookup : RootLookup
) -> ComponentLoad
  lookup
    SelectedMember selected then schedule-member ((mapped-search (walk, selected), lookup), grant)
    otherwise UnusableComponent

decode-component is fn (
  (walk : RootWalk, part : ComponentPart, ticket : Int, stop : Int, space : Int),
  delivery : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, List Int)
) -> ComponentLoad
  part
    SearchBlocks then after-search-block (root-walk-return ((walk, ticket, space), delivery), (ticket + 1, stop, space))
    FetchMemberMap then allocated-component ((walk, (ticket + 1, stop, space)), member-map-return ((search-result walk, ticket, space), delivery))
    FetchMember then finish-component ((walk, (ticket + 1, stop, space)), read-member ((search-result walk, ticket, space), delivery))

check-component-reply is fn (
  (walk : RootWalk, part : ComponentPart, stop : Int, region : (Int, Int, Int, Int, Int, Int), request : (Int, Int, Int, Int)),
  (source : (Int, Int, Int, Int, Int, Int), ticket : Int, offset : Int, count : Int, bytes : List Int)
) -> ComponentLoad
  exact is exact-record? (request, (ticket, offset, count, entry-count bytes))
  (region = source) and exact
    false then UnusableComponent
    true then decode-component ((walk, part, ticket, stop, root-capacity request), Some (source, ticket, offset, count, bytes))

completed-component is fn (
  (walk : RootWalk, part : ComponentPart, stop : Int, region : (Int, Int, Int, Int, Int, Int), request : (Int, Int, Int, Int)),
  delivery : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, List Int)
) -> ComponentLoad
  delivery
    None then MissingComponentRead
    Some fields then check-component-reply ((walk, part, stop, region, request), fields)

waiting-component is fn (
  load : ComponentLoad, delivery : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, List Int)
) -> ComponentLoad
  delivery
    None then load
    Some fields then MissingComponentRead

pending-report is fn (
  (walk : RootWalk, report : Record (waiting : Boolean, delivered : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, List Int))),
  (part : ComponentPart, stop : Int, region : (Int, Int, Int, Int, Int, Int), request : (Int, Int, Int, Int))
) -> ComponentLoad
  report waiting
    true then waiting-component (TrackedComponent (walk, PendingComponent (part, stop, region, request)), report delivered)
    false then completed-component ((walk, part, stop, region, request), report delivered)

component-progress is fn (
  (walk : RootWalk, action : ComponentAction),
  report : Record (waiting : Boolean, delivered : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, List Int))
) -> ComponentLoad
  action
    PendingComponent fields then pending-report ((walk, report), fields)
    otherwise TrackedComponent (walk, action)

pub component-return is fn (
  load : ComponentLoad,
  report : Record (waiting : Boolean, delivered : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, List Int))
) -> ComponentLoad
  load
    TrackedComponent fields then component-progress (fields, report)
    otherwise load

pub cancel-component is fn (load : ComponentLoad) -> ComponentLoad
  component-request load
    Some fields then CancelledComponent
    None then load

# A checked inode belongs to the completed search still held here.
# Reuse its member identity without another read or caller input.
component-record is fn (
  lookup : RootLookup, (inode : Inode, facts : (Int, Int, Int, Int, Int, Int), remaining : (Int, Int, Int))
) -> MemberTarget
  verified-target ((lookup, inode), Some facts)

tracked-target is fn ((walk : RootWalk, action : ComponentAction)) -> MemberTarget
  action
    LoadedComponent fields then component-record (search-result walk, fields)
    otherwise UnavailableTarget

pub component-target is fn (load : ComponentLoad) -> MemberTarget
  load
    TrackedComponent fields then tracked-target fields
    otherwise UnavailableTarget

tracked-miss is fn ((walk : RootWalk, action : ComponentAction)) -> RootWalk
  action
    AbsentComponent then walk
    otherwise UnavailableWalk

pub component-miss is fn (load : ComponentLoad) -> RootWalk
  load
    TrackedComponent fields then tracked-miss fields
    otherwise UnavailableWalk

named-target is fn (
  (entry : WalkEntry, tickets : List Int, name : List Int, number : Int, hint : Int),
  facts : (Int, Int, Int, Int, Int, Int)
) -> Optional (List Int, Int, Int, (Int, Int, Int, Int, Int, Int))
  Some (name, number, hint, facts)

target-fields is fn (
  (record : MemberRecord, inode : Inode, facts : (Int, Int, Int, Int, Int, Int))
) -> Optional (List Int, Int, Int, (Int, Int, Int, Int, Int, Int))
  absent : Optional (List Int, Int, Int, (Int, Int, Int, Int, Int, Int)) is None
  stored-lookup record
    SelectedMember selected then named-target (selected, facts)
    otherwise absent

pub target-info is fn (target : MemberTarget) -> Optional (List Int, Int, Int, (Int, Int, Int, Int, Int, Int))
  absent : Optional (List Int, Int, Int, (Int, Int, Int, Int, Int, Int)) is None
  target
    UnavailableTarget then absent
    VerifiedTarget fields then target-fields fields

# TK-DEC-499. Two names for the same inode have distinct suffixes.
selected-path is fn (
  (entry : WalkEntry, tickets : List Int, name : List Int, number : Int, hint : Int)
) -> Optional List Int
  Some ((directory-prefix (entry-path entry)) concat name)

verified-path is fn (
  (record : MemberRecord, inode : Inode, facts : (Int, Int, Int, Int, Int, Int))
) -> Optional List Int
  absent : Optional List Int is None
  stored-lookup record
    SelectedMember fields then selected-path fields
    otherwise absent

pub target-path is fn (target : MemberTarget) -> Optional List Int
  absent : Optional List Int is None
  target
    VerifiedTarget fields then verified-path fields
    otherwise absent

# TK-DEC-483. Build the layout from the same directory lookup and
# checked target inode. Only the name lookup supplies earlier tickets.
FileSource is Union
  NoFileSource
  FileOrigin : (RootLayout, (List Int, List (Int, Int)), List Int)
  GroupedFile : (ScannedVolume, List Int, Int, Int, Int, List Int)

parent-bytes is fn (
  (table : InodeTable, number : Int, ticket : Int, seed : Int, bytes : List Int)
) -> List Int
  bytes select-index (40 .. 100)

parent-record is fn (
  (inode : Inode, mode : Int, links : Int, length : Int, sectors : Int, flags : Int, generation : Int)
) -> List Int
  empty : List Int is Empty
  inode
    ChecksummedInode fields then parent-bytes fields
    otherwise empty

parent-map is fn (
  (observation : WalkMap, directory : Root, path : (Int, Int, List Int, List (Int, Int), List Int), query : WalkQuery)
) -> List Int
  empty : List Int is Empty
  directory
    DirectoryRoot fields then parent-record fields
    otherwise empty

containing-map is fn (entry : WalkEntry) -> List Int
  empty : List Int is Empty
  entry
    DirectoryAt fields then parent-map fields
    otherwise empty

file-groups is fn (
  (scan : WalkGroups, observation : WalkMap), (tickets : List Int, length : Int, flags : Int, seed : Int, bytes : List Int)
) -> FileSource
  GroupedFile (scan-volume (walk-scan scan), tickets, length, flags, seed, bytes select-index (40 .. 100))

local-file-source is fn (
  (table : InodeTable, number : Int, ticket : Int, seed : Int, bytes : List Int),
  (entry : WalkEntry, tickets : List Int, length : Int, flags : Int)
) -> FileSource
  observation is selected-map (entry, number)
  layout is record-run ((table, number, ticket, seed, bytes), (observation, 0, length, flags))
  FileOrigin (layout, (containing-map entry, ancestor-ranges (entry-path entry)), tickets)

member-source is fn (
  (table : InodeTable, number : Int, ticket : Int, seed : Int, bytes : List Int),
  (entry : WalkEntry, tickets : List Int, length : Int, flags : Int)
) -> FileSource
  entry
    DirectoryAt fields then local-file-source ((table, number, ticket, seed, bytes), (entry, tickets, length, flags))
    GroupedMember fields then file-groups (fields, (tickets, length, flags, seed, bytes))
    GroupedDirectory fields then NoFileSource

file-record is fn (
  (table : InodeTable, number : Int, ticket : Int, seed : Int, bytes : List Int),
  (entry : WalkEntry, tickets : List Int, expected : Int, length : Int, flags : Int)
) -> FileSource
  (number = expected) and (not (tickets contains-entry ticket))
    false then NoFileSource
    true then member-source ((table, number, ticket, seed, bytes), (entry, tickets append ticket, length, flags))

file-member is fn (
  (entry : WalkEntry, tickets : List Int, name : List Int, number : Int, hint : Int),
  (inode : Inode, length : Int, flags : Int)
) -> FileSource
  inode
    ChecksummedInode fields then file-record (fields, (entry, tickets, number, length, flags))
    otherwise NoFileSource

file-lookup is fn (
  (lookup : RootLookup, inode : Inode),
  (kind : Int, mode : Int, links : Int, length : Int, flags : Int, generation : Int)
) -> FileSource
  kind = 8
    false then NoFileSource
    true then regular-lookup (lookup, (inode, length, flags))

regular-lookup is fn (lookup : RootLookup, (inode : Inode, length : Int, flags : Int)) -> FileSource
  lookup
    SelectedMember fields then file-member (fields, (inode, length, flags))
    otherwise NoFileSource

file-origin is fn (
  (record : MemberRecord, inode : Inode, facts : (Int, Int, Int, Int, Int, Int))
) -> FileSource
  file-lookup ((stored-lookup record, inode), facts)

file-source is fn (target : MemberTarget) -> FileSource
  target
    VerifiedTarget fields then file-origin fields
    otherwise NoFileSource

# TK-DEC-830. Keep one volume, ticket history and inode geometry
# for every extent. Only the source of block allocation varies.
FilePlacement is Union
  LocalFileBlocks : ((Int, Int, Int, Int), (Int, Int, Int))
  ScannedFileBlocks : ((Int, Int, Int), List (Int, Int), List (Int, List Int), Int)

FileBlocks is Union
  StoredFileBlocks : ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int, Int), Int, Int, Int, FilePlacement)

FileMap is Union
  RetainedMap : (FileBlocks, (Int, Int, Int, Int), List (Int, Int, Int))

# Each piece retains the original target, all consumed tickets, the
# absolute position and the remaining request including this piece.
FileCursor is Union
  ReadingMember : (MemberTarget, List Int, Int, Int, FileMap)

pub FileRead is Union
  UnavailableFileRead
  WaitingFile : (FileCursor, Int, Int, WalkRead)
  FilePiece : (FileCursor, List Int)

# TK-DEC-621. The direct reader and the loader share the cursor and
# the next action. Only a direct caller needs the public FileRead.
FileLoadAction is Union
  LoadBlock : (Int, Int, WalkRead)
  OfferBytes : List Int

FileStep is Union
  NoFileStep
  FileStepAt : (FileCursor, FileLoadAction)

waiting-file is fn (cursor : FileCursor, (skip : Int, amount : Int, action : WalkRead)) -> FileRead
  WaitingFile (cursor, skip, amount, action)

observed-action is fn ((cursor : FileCursor, action : FileLoadAction)) -> FileRead
  action
    LoadBlock fields then waiting-file (cursor, fields)
    OfferBytes bytes then FilePiece (cursor, bytes)

observed-step is fn (step : FileStep) -> FileRead
  step
    NoFileStep then UnavailableFileRead
    FileStepAt fields then observed-action fields

piece-plan is fn (
  (cursor : FileCursor, skip : Int, amount : Int),
  plan : BlockPlan
) -> FileStep
  plan
    MappedRootBlock fields then FileStepAt (cursor, LoadBlock (skip, amount, WaitingBlock (plan, NeedMap)))
    otherwise NoFileStep

file-piece is fn (
  (storage : FileBlocks, cursor : FileCursor),
  (logical : Int, skip : Int, amount : Int, stored : Boolean, physical : Int, start : Int, stop : Int)
) -> FileStep
  stored
    false then FileStepAt (cursor, OfferBytes (zeros amount))
    true then piece-plan ((cursor, skip, amount), file-block (storage, (logical, physical, start, stop)))

zeros is fn (amount : Int) -> List Int
  empty : List Int is Empty
  indices is collect (0 iterate ({ i } i + 1) take-while ({ i } i < amount))
  indices fold empty { result, i } result prepend 0

# TK-DEC-696. Pin the storage layout before choosing the decoder.
# The data cursor and every external child use the same volume.
FileWindow is Union
  NoWindow
  PreparedWindow : (FileBlocks, (Int, Int), (Int, Int, Int, Int), List Int, (List Int, List (Int, Int)), List Int)

StartPiece is Union
  NoPiece
  StartReading : (MemberTarget, List Int, Int, Int, FileMap)

file-floor is fn ((size : Int, first : Int, limit : Int, span : Int, floor : Int, features : Int, inodes : Int)) -> Int
  floor

map-file is fn (
  (region : (Int, Int, Int, Int, Int, Int), history : (Int, Int, Int), layout : (Int, Int, Int, Int, Int, Int, Int), ranges : (Int, Int, Int, Int), residues : (Int, Int, Int), blocks : Int),
  (record : (Int, Int, Int, Int, Int, List Int), containing : (List Int, List (Int, Int)), tickets : List Int)
) -> FileWindow
  context is (region, history, layout, table-end ranges, residues)
  file-location ((context, blocks, containing, tickets), record)

file-location is fn (
  (context : ((Int, Int, Int, Int, Int, Int), (Int, Int, Int), (Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int), (Int, Int, Int)), blocks : Int, containing : (List Int, List (Int, Int)), tickets : List Int),
  (logical : Int, length : Int, flags : Int, ticket : Int, initial : Int, bytes : List Int)
) -> FileWindow
  file-plan (context, (blocks, containing, tickets, length, flags, ticket, initial, bytes))

file-plan is fn (
  (region : (Int, Int, Int, Int, Int, Int), history : (Int, Int, Int), layout : (Int, Int, Int, Int, Int, Int, Int), metadata : (Int, Int, Int, Int), residues : (Int, Int, Int)),
  (blocks : Int, containing : (List Int, List (Int, Int)), tickets : List Int, length : Int, flags : Int, ticket : Int, initial : Int, bytes : List Int)
) -> FileWindow
  placement is LocalFileBlocks (metadata, residues)
  storage is StoredFileBlocks (region, four (history, ticket), layout, initial, length, flags, placement)
  bounds is (block-size-of layout, 8, length, flags)
  PreparedWindow (storage, (file-floor layout, blocks), bounds, bytes select-index (40 .. 100), containing, tickets)

file-address is fn (
  (context : ((Int, Int, Int, Int, Int, Int), (Int, Int, Int), (Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int), (Int, Int, Int), Int), record : (Int, Int, Int, Int, Int, List Int)),
  (containing : (List Int, List (Int, Int)), tickets : List Int)
) -> FileWindow
  map-file (context, (record, containing, tickets))

open-piece is fn ((layout : RootLayout, containing : (List Int, List (Int, Int)), tickets : List Int)) -> FileWindow
  layout
    NoLayout then NoWindow
    ReadyLayout data then file-address (data, (containing, tickets))

prepare-file is fn (source : FileSource) -> FileWindow
  source
    FileOrigin fields then open-piece fields
    GroupedFile fields then grouped-window fields
    otherwise NoWindow

member-extents is fn (
  (limits : (Int, Int), bytes : List Int), (directory-map : List Int, ranges : List (Int, Int))
) -> Optional List (Int, Int, Int)
  filesystems ext4-extents member-runs (limits, (bytes, directory-map, ranges))

# Keep the selected volume private to the checked run table. Both
# formats validate the entire file leaf against its containing directory.
FileLeaf is Union
  NoFileLeaf
  VerifiedLeaf : (FileBlocks, (Int, Int, Int, Int), List (Int, Int, Int), List Int)

verify-leaf is fn (
  (storage : FileBlocks, bounds : (Int, Int, Int, Int), tickets : List Int),
  extents : Optional List (Int, Int, Int)
) -> FileLeaf
  extents
    None then NoFileLeaf
    Some runs then VerifiedLeaf (storage, bounds, runs, tickets)

window-leaf is fn (
  (storage : FileBlocks, limits : (Int, Int), bounds : (Int, Int, Int, Int), bytes : List Int, containing : (List Int, List (Int, Int)), tickets : List Int)
) -> FileLeaf
  verify-leaf ((storage, bounds, tickets), member-extents ((limits, bytes), containing))

directory-extents is fn ((length : Int, flags : Int, seed : Int, bytes : List Int)) -> List Int
  bytes select-index (40 .. 100)

volume-window is fn (
  (region : (Int, Int, Int, Int, Int, Int), tickets : (Int, Int, Int, Int), volume : (Int, Int, Int, Int, Int, Int, Int), grant : (Int, Int, Int), ranges : List (Int, Int), rows : List (Int, List Int), seed : Int, blocks : Int, directory : (Int, Int, Int, List Int)),
  (initial : Int, history : List Int, length : Int, flags : Int, bytes : List Int)
) -> FileWindow
  placement is ScannedFileBlocks (grant, ranges, rows, seed)
  storage is StoredFileBlocks (region, tickets, volume, initial, length, flags, placement)
  bounds is (block-size-of volume, 8, length, flags)
  limits is (file-floor volume, blocks)
  containing is (directory-extents directory, ranges)
  PreparedWindow (storage, limits, bounds, bytes, containing, history)

grouped-window is fn (
  (checked : ScannedVolume, tickets : List Int, length : Int, flags : Int, initial : Int, bytes : List Int)
) -> FileWindow
  checked
    NoVolume then NoWindow
    CompleteVolume fields then volume-window (fields, (initial, tickets, length, flags, bytes))

file-leaf is fn (source : FileSource) -> FileLeaf
  prepare-file source
    NoWindow then NoFileLeaf
    PreparedWindow fields then window-leaf fields

start-piece is fn (
  (storage : FileBlocks, bounds : (Int, Int, Int, Int), runs : List (Int, Int, Int), tickets : List Int),
  (target : MemberTarget, position : Int, count : Int)
) -> StartPiece
  StartReading (target, tickets, position, count, RetainedMap (storage, bounds, runs))

first-piece is fn (leaf : FileLeaf, (target : MemberTarget, position : Int, count : Int)) -> StartPiece
  leaf
    NoFileLeaf then NoPiece
    VerifiedLeaf fields then start-piece (fields, (target, position, count))

local-file-run is fn (
  (metadata : (Int, Int, Int, Int), residues : (Int, Int, Int)),
  (region : (Int, Int, Int, Int, Int, Int), tickets : (Int, Int, Int, Int), layout : (Int, Int, Int, Int, Int, Int, Int), initial : Int, length : Int, flags : Int, logical : Int, run : (Int, Int, Int))
) -> BlockPlan
  local-run ((region, tickets, layout, metadata, four (residues, initial), length, flags, logical), run)

grouped-file-run is fn (
  (grant : (Int, Int, Int), ranges : List (Int, Int), rows : List (Int, List Int), seed : Int),
  (region : (Int, Int, Int, Int, Int, Int), tickets : (Int, Int, Int, Int), volume : (Int, Int, Int, Int, Int, Int, Int), initial : Int, length : Int, flags : Int, logical : Int, run : (Int, Int, Int))
) -> BlockPlan
  group-run ((region, tickets, volume, grant, ranges, rows, seed, initial, length, flags, logical), run)

stored-file-run is fn (
  (region : (Int, Int, Int, Int, Int, Int), tickets : (Int, Int, Int, Int), layout : (Int, Int, Int, Int, Int, Int, Int), initial : Int, length : Int, flags : Int, placement : FilePlacement),
  (logical : Int, physical : Int, start : Int, stop : Int)
) -> BlockPlan
  request is (region, tickets, layout, initial, length, flags, logical, (physical, start, stop))
  placement
    LocalFileBlocks fields then local-file-run (fields, request)
    ScannedFileBlocks fields then grouped-file-run (fields, request)

file-block is fn (storage : FileBlocks, extent : (Int, Int, Int, Int)) -> BlockPlan
  storage
    StoredFileBlocks fields then stored-file-run (fields, extent)

read-window is fn (
  (storage : FileBlocks, bounds : (Int, Int, Int, Int), runs : List (Int, Int, Int)),
  (cursor : FileCursor, position : Int, count : Int)
) -> FileStep
  filesystems ext4-extents file-window (bounds, (position, count, Some runs))
    None then NoFileStep
    Some result then file-piece ((storage, cursor), result)

begin-file is fn (
  (target : MemberTarget, tickets : List Int, position : Int, count : Int, retained : FileMap)
) -> FileStep
  cursor is ReadingMember (target, tickets, position, count, retained)
  retained
    RetainedMap fields then read-window (fields, (cursor, position, count))

read-piece is fn (next : StartPiece) -> FileStep
  next
    NoPiece then NoFileStep
    StartReading fields then begin-file fields

start-file-step is fn (target : MemberTarget, (position : Int, count : Int)) -> FileStep
  leaf is file-leaf (file-source target)
  read-piece (first-piece (leaf, (target, position, count)))

pub file-read is fn (target : MemberTarget, request : (Int, Int)) -> FileRead
  observed-step (start-file-step (target, request))

# TK-DEC-671. Retain the member, the requested interval and the
# original layout across every bitmap and external block receipt.
IndexPurpose is Union
  ReadInterval : (Int, Int)
  MapDescription : Int

IndexedSource is Union
  IndexOrigin : (MemberTarget, IndexPurpose, FileBlocks, (Int, Int, Int, Int))

# TK-DEC-838. Keep the member and geometry once. Only a completed
# interval has a file action. A map alone has no read authority.
IndexProgress is Union
  LoadingIndex : (IndexPurpose, List Int, ((Int, Int, Int, Int), List (Int, Int, Int, Int), List (Int, Int), List (Int, Int, Int)), WalkRead)
  IndexComplete : (List Int, Int, Int, List (Int, Int, Int), FileLoadAction)
  IndexMapped : (List (Int, Int, Int), Int)

pub IndexedFile is Union
  InvalidIndexedFile
  IndexedMember : (MemberTarget, FileBlocks, (Int, Int, Int, Int), IndexProgress)

finish-indexed-map is fn (
  (target : MemberTarget, purpose : IndexPurpose, storage : FileBlocks, bounds : (Int, Int, Int, Int)),
  (tickets : List Int, runs : List (Int, Int, Int))
) -> IndexedFile
  purpose
    MapDescription id then IndexedMember (target, storage, bounds, IndexMapped (runs, id))
    ReadInterval interval then read-indexed-map ((target, tickets, RetainedMap (storage, bounds, runs)), interval)

read-indexed-map is fn (
  (target : MemberTarget, tickets : List Int, retained : FileMap),
  (position : Int, count : Int)
) -> IndexedFile
  begin-file (target, tickets, position, count, retained)
    NoFileStep then InvalidIndexedFile
    FileStepAt fields then retain-index-action fields

retain-index-action is fn ((cursor : FileCursor, action : FileLoadAction)) -> IndexedFile
  cursor
    ReadingMember fields then retain-index-cursor (fields, action)

retain-index-cursor is fn (
  (target : MemberTarget, tickets : List Int, position : Int, count : Int, retained : FileMap), action : FileLoadAction
) -> IndexedFile
  retained
    RetainedMap fields then retain-index-runs (fields, (target, tickets, position, count, action))

retain-index-runs is fn (
  (storage : FileBlocks, bounds : (Int, Int, Int, Int), runs : List (Int, Int, Int)),
  (target : MemberTarget, tickets : List Int, position : Int, count : Int, action : FileLoadAction)
) -> IndexedFile
  IndexedMember (target, storage, bounds, IndexComplete (tickets, position, count, runs, action))

indexed-step is fn (
  (target : MemberTarget, storage : FileBlocks, bounds : (Int, Int, Int, Int)),
  (tickets : List Int, position : Int, count : Int, runs : List (Int, Int, Int), action : FileLoadAction)
) -> FileStep
  FileStepAt (ReadingMember (target, tickets, position, count, RetainedMap (storage, bounds, runs)), action)

index-plan is fn (
  storage : FileBlocks,
  (block : Int, depth : Int, low : Int, high : Int)
) -> BlockPlan
  file-block (storage, (low, block, block, block + 1))

select-index-node is fn (
  (target : MemberTarget, purpose : IndexPurpose, storage : FileBlocks, bounds : (Int, Int, Int, Int)),
  (tickets : List Int, tree : ((Int, Int, Int, Int), List (Int, Int, Int, Int), List (Int, Int), List (Int, Int, Int)), child : (Int, Int, Int, Int))
) -> IndexedFile
  plan is index-plan (storage, child)
  pending is LoadingIndex (purpose, tickets, tree, WaitingBlock (plan, NeedMap))
  plan
    MappedRootBlock fields then IndexedMember (target, storage, bounds, pending)
    NoRootBlock then InvalidIndexedFile

index-step is fn (
  (source : IndexedSource, tickets : List Int),
  (geometry : (Int, Int, Int, Int), pending : List (Int, Int, Int, Int), used : List (Int, Int), runs : List (Int, Int, Int))
) -> IndexedFile
  tree is (geometry, pending, used, runs)
  source
    IndexOrigin fields then route-index (fields, (tickets, tree, pending, runs))

route-index is fn (
  (target : MemberTarget, purpose : IndexPurpose, storage : FileBlocks, bounds : (Int, Int, Int, Int)),
  (tickets : List Int, tree : ((Int, Int, Int, Int), List (Int, Int, Int, Int), List (Int, Int), List (Int, Int, Int)), pending : List (Int, Int, Int, Int), runs : List (Int, Int, Int))
) -> IndexedFile
  fields is (target, purpose, storage, bounds)
  pending
    Empty then finish-indexed-map (fields, (tickets, runs))
    Entry (child, more) then select-index-node (fields, (tickets, tree, child))

index-metadata is fn (
  (bitmap : Int, allocation : Int, table : Int, end : Int), ranges : List (Int, Int)
) -> List (Int, Int)
  ranges append (bitmap, bitmap + 1) append (allocation, allocation + 1) append (table, end)

# A local layout reserves its two bitmaps and table here. The
# scanned directory already includes every group's reservations.
local-index-ranges is fn (
  (metadata : (Int, Int, Int, Int), residues : (Int, Int, Int)),
  ranges : List (Int, Int)
) -> List (Int, Int)
  index-metadata (metadata, ranges)

stored-index-bounds is fn (
  (region : (Int, Int, Int, Int, Int, Int), tickets : (Int, Int, Int, Int), layout : (Int, Int, Int, Int, Int, Int, Int), initial : Int, length : Int, flags : Int, placement : FilePlacement),
  ranges : List (Int, Int)
) -> ((Int, Int, Int, Int), List (Int, Int))
  geometry is (file-floor layout, group-limit layout, block-size-of layout, initial)
  placement
    LocalFileBlocks fields then (geometry, local-index-ranges (fields, ranges))
    ScannedFileBlocks fields then (geometry, ranges)

index-bounds is fn (storage : FileBlocks, ranges : List (Int, Int)) -> ((Int, Int, Int, Int), List (Int, Int))
  storage
    StoredFileBlocks fields then stored-index-bounds (fields, ranges)

start-index is fn (
  (source : IndexedSource, tickets : List Int, bytes : List Int),
  (geometry : (Int, Int, Int, Int), blocked : List (Int, Int))
) -> IndexedFile
  filesystems ext4-tree tree-begin (geometry, (bytes, blocked))
    InvalidTree then InvalidIndexedFile
    Walking fields then index-step ((source, tickets), fields)

index-directory is fn (
  (source : IndexedSource, tickets : List Int, storage : FileBlocks, bytes : List Int),
  (limits : (Int, Int), containing : (List Int, List (Int, Int)))
) -> IndexedFile
  filesystems ext4-extents directory-ranges (limits, containing)
    None then InvalidIndexedFile
    Some ranges then start-index ((source, tickets, bytes), index-bounds (storage, ranges))

index-file is fn (
  (storage : FileBlocks, limits : (Int, Int), bounds : (Int, Int, Int, Int), bytes : List Int, containing : (List Int, List (Int, Int)), tickets : List Int),
  (target : MemberTarget, position : Int, count : Int)
) -> IndexedFile
  source is IndexOrigin (target, ReadInterval (position, count), storage, bounds)
  filesystems ext4-extents file-request-valid? (bounds, (position, count))
    false then InvalidIndexedFile
    true then index-directory ((source, tickets, storage, bytes), (limits, containing))

pub indexed-file is fn (target : MemberTarget, (position : Int, count : Int)) -> IndexedFile
  prepare-file (file-source target)
    NoWindow then InvalidIndexedFile
    PreparedWindow fields then index-file (fields, (target, position, count))

index-selection is fn (
  (purpose : IndexPurpose, tickets : List Int, tree : ((Int, Int, Int, Int), List (Int, Int, Int, Int), List (Int, Int), List (Int, Int, Int)), action : WalkRead),
  (ticket : Int, space : Int)
) -> Selection
  tickets contains-entry ticket
    true then NoSelection
    false then current-read (action, (ticket, space))

member-index-selection is fn (
  (target : MemberTarget, storage : FileBlocks, bounds : (Int, Int, Int, Int), progress : IndexProgress), input : (Int, Int)
) -> Selection
  progress
    LoadingIndex fields then index-selection (fields, input)
    otherwise NoSelection

pub index-request is fn (state : IndexedFile, input : (Int, Int)) -> Optional ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int))
  state
    IndexedMember fields then selected-request (member-index-selection (fields, input))
    InvalidIndexedFile then selected-request NoSelection

allocated-index-node is fn (
  (target : MemberTarget, purpose : IndexPurpose, storage : FileBlocks, bounds : (Int, Int, Int, Int)),
  (tickets : List Int, tree : ((Int, Int, Int, Int), List (Int, Int, Int, Int), List (Int, Int), List (Int, Int, Int)), action : WalkRead)
) -> IndexedFile
  IndexedMember (target, storage, bounds, LoadingIndex (purpose, tickets, tree, action))

await-index-node is fn (
  source : IndexedSource,
  (tickets : List Int, tree : ((Int, Int, Int, Int), List (Int, Int, Int, Int), List (Int, Int), List (Int, Int, Int)), action : WalkRead)
) -> IndexedFile
  source
    IndexOrigin fields then allocated-index-node (fields, (tickets, tree, action))

index-allocated is fn (
  (source : IndexedSource, tickets : List Int, tree : ((Int, Int, Int, Int), List (Int, Int, Int, Int), List (Int, Int), List (Int, Int, Int))), allocation : BlockAllocation
) -> IndexedFile
  allocation
    AllocatedRootBlock fields then await-index-node (source, (tickets, tree, data-action fields))
    otherwise InvalidIndexedFile

index-physical-block is fn (
  (region : (Int, Int, Int, Int, Int, Int), early : (Int, Int, Int, Int), layout : (Int, Int, Int, Int, Int, Int, Int), placement : BlockPlacement, checks : (Int, Int, Int, Int), mapping : (Int, Int, Int, Int))
) -> Int
  physical-block mapping

resume-index is fn (
  (source : IndexedSource, tickets : List Int, tree : ((Int, Int, Int, Int), List (Int, Int, Int, Int), List (Int, Int), List (Int, Int, Int)), bytes : List Int),
  block : Int
) -> IndexedFile
  filesystems ext4-tree tree-resume (tree, (block, bytes))
    InvalidTree then InvalidIndexedFile
    Walking fields then index-step ((source, tickets), fields)

index-node is fn (
  (source : IndexedSource, tickets : List Int, tree : ((Int, Int, Int, Int), List (Int, Int, Int, Int), List (Int, Int), List (Int, Int, Int)), bytes : List Int), (plan : BlockPlan, serial : Int)
) -> IndexedFile
  plan
    MappedRootBlock fields then resume-index ((source, tickets, tree, bytes), index-physical-block fields)
    NoRootBlock then InvalidIndexedFile

index-block-reply is fn (
  (plan : BlockPlan, stage : BlockStage),
  (source : IndexedSource, tickets : List Int, tree : ((Int, Int, Int, Int), List (Int, Int, Int, Int), List (Int, Int), List (Int, Int, Int)), seed : Int, ticket : Int, bytes : List Int)
) -> IndexedFile
  history is tickets append ticket
  stage
    NeedMap then index-allocated ((source, history, tree), block-receipt (plan, (seed, ticket, bytes)))
    NeedData serial then index-node ((source, history, tree, bytes), (plan, serial))

index-receipt is fn (
  (source : IndexedSource, tickets : List Int, tree : ((Int, Int, Int, Int), List (Int, Int, Int, Int), List (Int, Int), List (Int, Int, Int)), action : WalkRead),
  (seed : Int, ticket : Int, bytes : List Int)
) -> IndexedFile
  action
    WaitingBlock pending then index-block-reply (pending, (source, tickets, tree, seed, ticket, bytes))
    otherwise InvalidIndexedFile

index-answer is fn (
  (purpose : IndexPurpose, tickets : List Int, tree : ((Int, Int, Int, Int), List (Int, Int, Int, Int), List (Int, Int), List (Int, Int, Int)), action : WalkRead),
  (target : MemberTarget, storage : FileBlocks, bounds : (Int, Int, Int, Int), input : (Int, Int), delivery : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, List Int))
) -> IndexedFile
  source is IndexOrigin (target, purpose, storage, bounds)
  matched-block (index-selection ((purpose, tickets, tree, action), input), delivery)
    None then InvalidIndexedFile
    Some receipt then index-receipt ((source, tickets, tree, action), receipt)

member-index-return is fn (
  (target : MemberTarget, storage : FileBlocks, bounds : (Int, Int, Int, Int), progress : IndexProgress),
  (input : (Int, Int), delivery : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, List Int))
) -> IndexedFile
  progress
    LoadingIndex fields then index-answer (fields, (target, storage, bounds, input, delivery))
    otherwise InvalidIndexedFile

pub index-return is fn (
  (state : IndexedFile, ticket : Int, space : Int), delivery : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, List Int)
) -> IndexedFile
  state
    IndexedMember fields then member-index-return (fields, ((ticket, space), delivery))
    InvalidIndexedFile then InvalidIndexedFile

member-index-read is fn (
  (target : MemberTarget, storage : FileBlocks, bounds : (Int, Int, Int, Int), progress : IndexProgress)
) -> FileRead
  progress
    IndexComplete fields then observed-step (indexed-step ((target, storage, bounds), fields))
    otherwise UnavailableFileRead

pub indexed-read is fn (state : IndexedFile) -> FileRead
  state
    IndexedMember fields then member-index-read fields
    InvalidIndexedFile then UnavailableFileRead

pending-file is fn (
  (target : MemberTarget, tickets : List Int, position : Int, count : Int, retained : FileMap),
  (action : WalkRead, ticket : Int, space : Int)
) -> Selection
  tickets contains-entry ticket
    true then NoSelection
    false then current-read (action, (ticket, space))

file-selection is fn (
  (cursor : FileCursor, skip : Int, amount : Int, action : WalkRead),
  (ticket : Int, space : Int)
) -> Selection
  cursor
    ReadingMember fields then pending-file (fields, (action, ticket, space))

pub file-request is fn (
  state : FileRead, input : (Int, Int)
) -> Optional ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int))
  state
    WaitingFile fields then selected-request (file-selection (fields, input))
    otherwise selected-request NoSelection

after-file-map is fn (
  (cursor : FileCursor, skip : Int, amount : Int),
  allocation : BlockAllocation
) -> FileStep
  allocation
    AllocatedRootBlock fields then FileStepAt (cursor, LoadBlock (skip, amount, data-action fields))
    otherwise NoFileStep

file-block-reply is fn (
  (plan : BlockPlan, stage : BlockStage),
  (cursor : FileCursor, skip : Int, amount : Int, seed : Int, ticket : Int, bytes : List Int)
) -> FileStep
  stage
    NeedMap then after-file-map ((cursor, skip, amount), block-receipt (plan, (seed, ticket, bytes)))
    NeedData serial then FileStepAt (cursor, OfferBytes (bytes select-index (skip .. (skip + amount))))

accept-file-block is fn (
  (target : MemberTarget, tickets : List Int, position : Int, count : Int, retained : FileMap),
  (skip : Int, amount : Int, action : WalkRead, seed : Int, ticket : Int, bytes : List Int)
) -> FileStep
  cursor is ReadingMember (target, tickets append ticket, position, count, retained)
  action
    WaitingBlock pending then file-block-reply (pending, (cursor, skip, amount, seed, ticket, bytes))
    otherwise NoFileStep

file-receipt is fn (
  (cursor : FileCursor, skip : Int, amount : Int, action : WalkRead),
  (seed : Int, ticket : Int, bytes : List Int)
) -> FileStep
  cursor
    ReadingMember fields then accept-file-block (fields, (skip, amount, action, seed, ticket, bytes))

await-file is fn (
  (cursor : FileCursor, skip : Int, amount : Int, action : WalkRead),
  (input : (Int, Int), delivery : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, List Int))
) -> FileStep
  pending is (cursor, skip, amount, action)
  selection is file-selection (pending, input)
  matched-block (selection, delivery)
    None then NoFileStep
    Some result then file-receipt (pending, result)

pub file-return is fn (
  (state : FileRead, ticket : Int, space : Int),
  delivery : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, List Int)
) -> FileRead
  state
    WaitingFile fields then observed-step (await-file (fields, ((ticket, space), delivery)))
    otherwise UnavailableFileRead

cursor-result is fn ((cursor : FileCursor, bytes : List Int)) -> Optional (Int, List Int)
  cursor
    ReadingMember fields then file-result (fields, bytes)

file-result is fn (
  (target : MemberTarget, tickets : List Int, position : Int, count : Int, retained : FileMap), bytes : List Int
) -> Optional (Int, List Int)
  Some (position, bytes)

pub file-bytes is fn (state : FileRead) -> Optional (Int, List Int)
  absent : Optional (Int, List Int) is None
  state
    FilePiece fields then cursor-result fields
    otherwise absent

pub file-failed? is fn (state : FileRead) -> Boolean
  state
    UnavailableFileRead then true
    otherwise false

# TK-DEC-484. The storage owner asks for another piece only after
# consuming this one. End of request and EOF both return an empty
# piece once. Advancing a failed, pending or empty result is invalid.
remaining-file is fn (
  (target : MemberTarget, tickets : List Int, position : Int, count : Int, retained : FileMap),
  amount : Int
) -> StartPiece
  (amount > 0) and (amount <= count)
    false then NoPiece
    true then StartReading (target, tickets, position + amount, count - amount, retained)

after-piece is fn ((cursor : FileCursor, bytes : List Int)) -> StartPiece
  cursor
    ReadingMember fields then remaining-file (fields, entry-count bytes)

continuation is fn (state : FileRead) -> StartPiece
  state
    FilePiece fields then after-piece fields
    otherwise NoPiece

pub file-next is fn (state : FileRead) -> FileRead
  observed-step (read-piece (continuation state))

# An owner assembling several pieces can confirm each one before
# proceeding. This receipt is local to the backing, not a user copy.
confirmed-piece? is fn (
  offered : Optional (Int, List Int), expected : (Int, List Int)
) -> Boolean
  offered
    None then false
    Some actual then actual = expected

pub file-accept is fn (state : FileRead, expected : (Int, List Int)) -> FileRead
  confirmed-piece? (file-bytes state, expected)
    false then UnavailableFileRead
    true then file-next state

# TK-EXT4-RANGE-001. Derive the view from the checked inode and its
# partition. The read grant and lifetime of the view belong to the owner.
partition-view is fn (
  (device : Int, media : Int, base : Int, span : Int, unit : Int, limit : Int),
  (number : Int, generation : Int, length : Int, mode : Int, links : Int)
) -> Optional (Int, Int, Int, Int, Int, Int, Int, Int, Int)
  Some (device, media, base, span, number, generation, length, mode % 4096, links)

table-view is fn (
  (region : (Int, Int, Int, Int, Int, Int), identity : (Int, Int, Int), slots : (Int, Int, Int), context : (Int, Int, Int, Int)),
  facts : (Int, Int, Int, Int, Int)
) -> Optional (Int, Int, Int, Int, Int, Int, Int, Int, Int)
  partition-view (region, facts)

inode-view is fn (
  (table : InodeTable, number : Int, ticket : Int, seed : Int, bytes : List Int),
  (generation : Int, length : Int, mode : Int, links : Int)
) -> Optional (Int, Int, Int, Int, Int, Int, Int, Int, Int)
  absent : Optional (Int, Int, Int, Int, Int, Int, Int, Int, Int) is None
  table
    ReadyTable fields then table-view (fields, (number, generation, length, mode, links))
    otherwise absent

observed-view is fn (
  (inode : Inode, expected : Int),
  (kind : Int, mode : Int, links : Int, length : Int, flags : Int, generation : Int)
) -> Optional (Int, Int, Int, Int, Int, Int, Int, Int, Int)
  absent : Optional (Int, Int, Int, Int, Int, Int, Int, Int, Int) is None
  supported is (kind = 4) or (filesystems ext4-extents plain-file? (kind, flags))
  (kind = expected) and supported
    false then absent
    true then checked-view (inode, (generation, length, mode, links))

checked-view is fn (
  inode : Inode, fields : (Int, Int, Int, Int)
) -> Optional (Int, Int, Int, Int, Int, Int, Int, Int, Int)
  absent : Optional (Int, Int, Int, Int, Int, Int, Int, Int, Int) is None
  inode
    ChecksummedInode record then inode-view (record, fields)
    otherwise absent

target-view is fn (
  (record : MemberRecord, inode : Inode, facts : (Int, Int, Int, Int, Int, Int)), expected : Int
) -> Optional (Int, Int, Int, Int, Int, Int, Int, Int, Int)
  observed-view ((inode, expected), facts)

pub member-view is fn (target : MemberTarget) -> Optional (Int, Int, Int, Int, Int, Int, Int, Int, Int)
  absent : Optional (Int, Int, Int, Int, Int, Int, Int, Int, Int) is None
  target
    VerifiedTarget fields then target-view (fields, 8)
    otherwise absent

pub directory-view is fn (target : MemberTarget) -> Optional (Int, Int, Int, Int, Int, Int, Int, Int, Int)
  absent : Optional (Int, Int, Int, Int, Int, Int, Int, Int, Int) is None
  target
    VerifiedTarget fields then target-view (fields, 4)
    otherwise absent

matching-view? is fn (
  actual : Optional (Int, Int, Int, Int, Int, Int, Int, Int, Int),
  wanted : (Int, Int, Int, Int, Int, Int, Int, Int, Int)
) -> Boolean
  actual
    None then false
    Some view then view = wanted

start-range is fn (
  target : MemberTarget,
  (wanted : (Int, Int, Int, Int, Int, Int, Int, Int, Int), offset : Int, amount : Int)
) -> FileStep
  (amount > 0) and (matching-view? (member-view target, wanted))
    false then NoFileStep
    true then start-file-step (target, (offset, amount))

pub range-read is fn (
  target : MemberTarget, request : Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int)
) -> FileRead
  request
    None then UnavailableFileRead
    Some window then observed-step (start-range (target, window))

view-piece is fn (
  (target : MemberTarget, tickets : List Int, position : Int, count : Int, retained : FileMap),
  bytes : List Int
) -> Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, List Int)
  absent : Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, List Int) is None
  member-view target
    None then absent
    Some view then Some (view, position, bytes)

cursor-piece is fn (
  (cursor : FileCursor, bytes : List Int)
) -> Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, List Int)
  cursor
    ReadingMember fields then view-piece (fields, bytes)

pub range-piece is fn (state : FileRead) -> Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, List Int)
  absent : Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, List Int) is None
  state
    FilePiece fields then cursor-piece fields
    otherwise absent

# TK-DEC-542. Retain one file cursor across reader reports and VFS
# pieces. Only the VFS assembles the bytes and commits the position.
pub FileLoad is Union
  NoFileLoad
  FailedFileLoad
  CancelledFileLoad
  FinishedFileLoad
  ActiveFileLoad : (FileCursor, FileLoadAction, Int, Int, Int, Optional (Int, Int, Int))

pub FileLoadPhase is Enum (FileLoadUnavailable, FileLoadReadFailed, FileLoadCancelled, FileLoadWaiting, FileLoadOffering, FileLoadComplete)

active-file-phase is fn ((cursor : FileCursor, action : FileLoadAction, ticket : Int, stop : Int, space : Int, origin : Optional (Int, Int, Int))) -> FileLoadPhase
  action
    LoadBlock fields then FileLoadWaiting
    OfferBytes bytes then FileLoadOffering

pub file-load-phase is fn (load : FileLoad) -> FileLoadPhase
  load
    NoFileLoad then FileLoadUnavailable
    FailedFileLoad then FileLoadReadFailed
    CancelledFileLoad then FileLoadCancelled
    FinishedFileLoad then FileLoadComplete
    ActiveFileLoad fields then active-file-phase fields

schedule-file-block is fn (
  (cursor : FileCursor, skip : Int, amount : Int, action : WalkRead),
  (ticket : Int, stop : Int, space : Int, origin : Optional (Int, Int, Int))
) -> FileLoad
  file-selection ((cursor, skip, amount, action), (ticket, space))
    SelectedRange fields then ActiveFileLoad (cursor, LoadBlock (skip, amount, action), ticket, stop, space, origin)
    otherwise NoFileLoad

available-file-block is fn (
  (cursor : FileCursor, ticket : Int, stop : Int, space : Int, origin : Optional (Int, Int, Int)),
  (skip : Int, amount : Int, action : WalkRead)
) -> FileLoad
  ticket < stop
    false then NoFileLoad
    true then schedule-file-block ((cursor, skip, amount, action), (ticket, stop, space, origin))

schedule-action is fn (
  (cursor : FileCursor, action : FileLoadAction),
  (ticket : Int, stop : Int, space : Int, origin : Optional (Int, Int, Int))
) -> FileLoad
  action
    LoadBlock fields then available-file-block ((cursor, ticket, stop, space, origin), fields)
    OfferBytes bytes then ActiveFileLoad (cursor, action, ticket, stop, space, origin)

schedule-file is fn (state : FileStep, grant : (Int, Int, Int, Optional (Int, Int, Int))) -> FileLoad
  state
    NoFileStep then NoFileLoad
    FileStepAt fields then schedule-action (fields, grant)

within-file? is fn (
  (device : Int, generation : Int, base : Int, span : Int, number : Int, version : Int, size : Int, mode : Int, links : Int),
  (offset : Int, amount : Int)
) -> Boolean
  (offset >= 0) and ((amount > 0) and (amount <= (size - offset)))

start-file-load is fn (
  (target : MemberTarget, ticket : Int, stop : Int, space : Int, origin : Optional (Int, Int, Int)),
  (view : (Int, Int, Int, Int, Int, Int, Int, Int, Int), offset : Int, amount : Int)
) -> FileLoad
  grant is (ticket > 0) and ((ticket <= stop) and (space >= 0))
  grant and (within-file? (view, (offset, amount)))
    false then NoFileLoad
    true then schedule-file (start-range (target, (view, offset, amount)), (ticket, stop, space, origin))

pub file-load is fn (
  (target : MemberTarget, request : Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int)),
  (ticket : Int, stop : Int, space : Int)
) -> FileLoad
  origin : Optional (Int, Int, Int) is None
  request
    None then NoFileLoad
    Some window then start-file-load ((target, ticket, stop, space, origin), window)

# TK-DEC-672. Spend tickets on the external map first. After the
# last node hand the same step and remaining grant to the file owner.
pub IndexLoad is Union
  PendingIndex : (IndexedFile, Int, Int, Int, Optional (Int, Int, Int))
  EndIndex : FileLoad
  MappedOpen : (MemberTarget, FileMap, Int, Int, Int, Int)

complete-open-map is fn (
  (runs : List (Int, Int, Int), id : Int),
  (target : MemberTarget, storage : FileBlocks, bounds : (Int, Int, Int, Int), ticket : Int, stop : Int, space : Int)
) -> IndexLoad
  MappedOpen (target, RetainedMap (storage, bounds, runs), id, ticket, stop, space)

schedule-index-member is fn (
  (target : MemberTarget, storage : FileBlocks, bounds : (Int, Int, Int, Int), progress : IndexProgress),
  (ticket : Int, stop : Int, space : Int, origin : Optional (Int, Int, Int))
) -> IndexLoad
  grant is (ticket, stop, space, origin)
  progress
    LoadingIndex fields then wait-index (IndexedMember (target, storage, bounds, progress), grant)
    IndexMapped fields then complete-open-map (fields, (target, storage, bounds, ticket, stop, space))
    IndexComplete fields then EndIndex (schedule-file (indexed-step ((target, storage, bounds), fields), grant))

schedule-index is fn (
  state : IndexedFile, grant : (Int, Int, Int, Optional (Int, Int, Int))
) -> IndexLoad
  state
    InvalidIndexedFile then EndIndex NoFileLoad
    IndexedMember fields then schedule-index-member (fields, grant)

wait-index is fn (state : IndexedFile, (ticket : Int, stop : Int, space : Int, origin : Optional (Int, Int, Int))) -> IndexLoad
  ticket < stop
    false then EndIndex NoFileLoad
    true then admit-index (state, (ticket, stop, space, origin))

admit-index is fn (state : IndexedFile, (ticket : Int, stop : Int, space : Int, origin : Optional (Int, Int, Int))) -> IndexLoad
  index-request (state, (ticket, space))
    None then EndIndex NoFileLoad
    Some request then PendingIndex (state, ticket, stop, space, origin)

begin-index-load is fn (
  (target : MemberTarget, ticket : Int, stop : Int, space : Int),
  (view : (Int, Int, Int, Int, Int, Int, Int, Int, Int), offset : Int, amount : Int)
) -> IndexLoad
  origin : Optional (Int, Int, Int) is None
  grant is (ticket > 0) and ((ticket < stop) and (space >= 0))
  correct is matching-view? (member-view target, view)
  (grant and correct) and (within-file? (view, (offset, amount)))
    false then EndIndex NoFileLoad
    true then schedule-index (indexed-file (target, (offset, amount)), (ticket, stop, space, origin))

pub index-load is fn (
  (target : MemberTarget, request : Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int)),
  (ticket : Int, stop : Int, space : Int)
) -> IndexLoad
  request
    None then EndIndex NoFileLoad
    Some window then begin-index-load ((target, ticket, stop, space), window)

scheduled-index-request is fn (
  (state : IndexedFile, ticket : Int, stop : Int, space : Int, origin : Optional (Int, Int, Int))
) -> Optional ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int))
  index-request (state, (ticket, space))

pub index-load-request is fn (load : IndexLoad) -> Optional ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int))
  absent : Optional ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int)) is None
  load
    PendingIndex fields then scheduled-index-request fields
    otherwise absent

accept-index-report is fn (
  (state : IndexedFile, ticket : Int, stop : Int, space : Int, origin : Optional (Int, Int, Int)),
  report : Record (waiting : Boolean, delivered : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, List Int))
) -> IndexLoad
  report waiting
    true then EndIndex FailedFileLoad
    false then schedule-index (index-return ((state, ticket, space), report delivered), (ticket + 1, stop, space, origin))

pub index-load-return is fn (
  load : IndexLoad, report : Record (waiting : Boolean, delivered : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, List Int))
) -> IndexLoad
  load
    PendingIndex fields then check-index-report (fields, report)
    otherwise load

check-index-report is fn (
  (state : IndexedFile, ticket : Int, stop : Int, space : Int, origin : Optional (Int, Int, Int)),
  report : Record (waiting : Boolean, delivered : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, List Int))
) -> IndexLoad
  prior is (state, ticket, stop, space, origin)
  report delivered
    None then wait-for-index (prior, report waiting)
    Some delivery then accept-index-report (prior, report)

wait-for-index is fn (
  (state : IndexedFile, ticket : Int, stop : Int, space : Int, origin : Optional (Int, Int, Int)), waiting : Boolean
) -> IndexLoad
  waiting
    true then PendingIndex (state, ticket, stop, space, origin)
    false then EndIndex FailedFileLoad

pub cancel-index-load is fn (load : IndexLoad) -> IndexLoad
  load
    PendingIndex fields then EndIndex CancelledFileLoad
    otherwise load

pub index-load-file is fn (load : IndexLoad) -> FileLoad
  load
    EndIndex result then result
    otherwise NoFileLoad

selected-file-block is fn (
  (cursor : FileCursor, ticket : Int, space : Int), (skip : Int, amount : Int, action : WalkRead)
) -> Selection
  file-selection ((cursor, skip, amount, action), (ticket, space))

scheduled-file-request is fn (
  (cursor : FileCursor, action : FileLoadAction, ticket : Int, stop : Int, space : Int, origin : Optional (Int, Int, Int))
) -> Optional ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int))
  action
    LoadBlock fields then selected-request (selected-file-block ((cursor, ticket, space), fields))
    OfferBytes bytes then selected-request NoSelection

pub file-load-request is fn (load : FileLoad) -> Optional ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int))
  absent : Optional ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int)) is None
  load
    ActiveFileLoad fields then scheduled-file-request fields
    otherwise absent

scheduled-file-piece is fn (
  (cursor : FileCursor, action : FileLoadAction, ticket : Int, stop : Int, space : Int, origin : Optional (Int, Int, Int))
) -> Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, List Int)
  absent : Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, List Int) is None
  action
    LoadBlock fields then absent
    OfferBytes bytes then cursor-piece (cursor, bytes)

pub file-load-piece is fn (load : FileLoad) -> Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, List Int)
  absent : Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, List Int) is None
  load
    ActiveFileLoad fields then scheduled-file-piece fields
    otherwise absent

file-without-delivery is fn (load : FileLoad, waiting : Boolean) -> FileLoad
  waiting
    true then load
    false then FailedFileLoad

file-with-delivery is fn (
  (cursor : FileCursor, ticket : Int, stop : Int, space : Int, origin : Optional (Int, Int, Int), report : Record (waiting : Boolean, delivered : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, List Int))),
  (skip : Int, amount : Int, action : WalkRead)
) -> FileLoad
  pending is (cursor, skip, amount, action)
  report waiting
    true then FailedFileLoad
    false then schedule-file (await-file (pending, ((ticket, space), report delivered)), (ticket + 1, stop, space, origin))

scheduled-file-report is fn (
  (cursor : FileCursor, ticket : Int, stop : Int, space : Int, origin : Optional (Int, Int, Int), report : Record (waiting : Boolean, delivered : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, List Int))),
  (skip : Int, amount : Int, action : WalkRead)
) -> FileLoad
  pending is (skip, amount, action)
  report delivered
    None then file-without-delivery (ActiveFileLoad (cursor, LoadBlock pending, ticket, stop, space, origin), report waiting)
    Some bytes then file-with-delivery ((cursor, ticket, stop, space, origin, report), pending)

active-file-report is fn (
  (cursor : FileCursor, action : FileLoadAction, ticket : Int, stop : Int, space : Int, origin : Optional (Int, Int, Int)),
  report : Record (waiting : Boolean, delivered : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, List Int))
) -> FileLoad
  action
    LoadBlock fields then scheduled-file-report ((cursor, ticket, stop, space, origin, report), fields)
    OfferBytes bytes then NoFileLoad

pub file-load-return is fn (
  load : FileLoad,
  report : Record (waiting : Boolean, delivered : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, List Int))
) -> FileLoad
  load
    ActiveFileLoad fields then active-file-report (fields, report)
    otherwise load

same-remainder? is fn (
  (target : MemberTarget, offset : Int, amount : Int),
  (view : (Int, Int, Int, Int, Int, Int, Int, Int, Int), start : Int, count : Int)
) -> Boolean
  ((amount > 0) and ((offset = start) and (amount = count))) and (matching-view? (member-view target, view))

finish-file-load is fn (amount : Int) -> FileLoad
  amount = 0
    true then FinishedFileLoad
    false then NoFileLoad

continue-file-load is fn (
  (target : MemberTarget, tickets : List Int, offset : Int, amount : Int, retained : FileMap),
  (grant : (Int, Int, Int, Optional (Int, Int, Int)), window : ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int))
) -> FileLoad
  same-remainder? ((target, offset, amount), window)
    false then NoFileLoad
    true then schedule-file (begin-file (target, tickets, offset, amount, retained), grant)

resume-file-load is fn (
  (target : MemberTarget, tickets : List Int, offset : Int, amount : Int, retained : FileMap),
  (grant : (Int, Int, Int, Optional (Int, Int, Int)), remaining : Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int))
) -> FileLoad
  remaining
    None then finish-file-load amount
    Some window then continue-file-load ((target, tickets, offset, amount, retained), (grant, window))

advance-file-load is fn (
  (cursor : FileCursor, bytes : List Int),
  (grant : (Int, Int, Int, Optional (Int, Int, Int)), remaining : Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int))
) -> FileLoad
  after-piece (cursor, bytes)
    NoPiece then NoFileLoad
    StartReading fields then resume-file-load (fields, (grant, remaining))

expected-file-piece? is fn (
  expected : ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, List Int),
  receipt : Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, List Int)
) -> Boolean
  receipt
    None then false
    Some observed then expected = observed

accepted-file-piece? is fn (
  offered : Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, List Int),
  receipt : Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, List Int)
) -> Boolean
  offered
    None then false
    Some expected then expected-file-piece? (expected, receipt)

accept-file-offer is fn (
  (cursor : FileCursor, bytes : List Int, grant : (Int, Int, Int, Optional (Int, Int, Int))),
  (receipt : Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, List Int), remaining : Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int))
) -> FileLoad
  accepted-file-piece? (cursor-piece (cursor, bytes), receipt)
    false then NoFileLoad
    true then advance-file-load ((cursor, bytes), (grant, remaining))

accept-file-load is fn (
  (cursor : FileCursor, action : FileLoadAction, ticket : Int, stop : Int, space : Int, origin : Optional (Int, Int, Int)),
  (receipt : Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, List Int), remaining : Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int))
) -> FileLoad
  action
    LoadBlock fields then NoFileLoad
    OfferBytes bytes then accept-file-offer ((cursor, bytes, (ticket, stop, space, origin)), (receipt, remaining))

# The direct inode interface has no description in its receipt.
accept-direct-file is fn (
  (cursor : FileCursor, action : FileLoadAction, ticket : Int, stop : Int, space : Int, origin : Optional (Int, Int, Int)),
  report : (Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, List Int), Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int))
) -> FileLoad
  origin
    None then accept-file-load ((cursor, action, ticket, stop, space, origin), report)
    Some key then NoFileLoad

pub file-load-accept is fn (
  load : FileLoad,
  (receipt : Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, List Int), remaining : Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int))
) -> FileLoad
  load
    ActiveFileLoad fields then accept-direct-file (fields, (receipt, remaining))
    otherwise load

pub cancel-file-load is fn (load : FileLoad) -> FileLoad
  load
    ActiveFileLoad fields then CancelledFileLoad
    otherwise load

# TK-DEC-549. Only a successful step on the matching open can
# acknowledge the private VFS assembly. A terminal load never replies.
pub FileCollection is Union
  CollectionStep : (FileLoad, (Optional (Int, Int, Int), Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, List Int), Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int)))
  FinalCollection : (MemberTarget, FileMap, Int, Int, Int, (Int, Int, Int), Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, List Int))

unconfirmed-file is fn (load : FileLoad) -> FileCollection
  key : Optional (Int, Int, Int) is None
  receipt : Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, List Int) is None
  remaining : Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int) is None
  CollectionStep (load, (key, receipt, remaining))

# TK-DEC-674. Keep the member and its complete map together. The
# exhausted byte interval, action and per-window tickets end here.
final-cursor is fn (
  (target : MemberTarget, tickets : List Int, offset : Int, amount : Int, retained : FileMap),
  (ticket : Int, stop : Int, space : Int, key : (Int, Int, Int), receipt : Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, List Int))
) -> FileCollection
  FinalCollection (target, retained, ticket, stop, space, key, receipt)

finish-collection is fn (
  cursor : FileCursor,
  grant : (Int, Int, Int, (Int, Int, Int), Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, List Int))
) -> FileCollection
  cursor
    ReadingMember fields then final-cursor (fields, grant)

matches-file-origin? is fn (key : (Int, Int, Int), origin : Optional (Int, Int, Int)) -> Boolean
  origin
    None then false
    Some original then key = original

collected-file-step is fn (
  next : FileLoad,
  (cursor : FileCursor, ticket : Int, stop : Int, space : Int, key : (Int, Int, Int), receipt : Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, List Int), remaining : Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int))
) -> FileCollection
  next
    ActiveFileLoad fields then CollectionStep (next, (Some key, receipt, remaining))
    FinishedFileLoad then finish-collection (cursor, (ticket, stop, space, key, receipt))
    otherwise unconfirmed-file next

collect-identified-file is fn (
  (cursor : FileCursor, action : FileLoadAction, ticket : Int, stop : Int, space : Int, origin : Optional (Int, Int, Int)),
  (key : (Int, Int, Int), receipt : Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, List Int), remaining : Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int))
) -> FileCollection
  active is (cursor, action, ticket, stop, space, origin)
  matches-file-origin? (key, origin)
    false then unconfirmed-file NoFileLoad
    true then collected-file-step (accept-file-load (active, (receipt, remaining)), (cursor, ticket, stop, space, key, receipt, remaining))

collect-active-file is fn (
  (cursor : FileCursor, action : FileLoadAction, ticket : Int, stop : Int, space : Int, origin : Optional (Int, Int, Int)),
  (supplied : Optional (Int, Int, Int), receipt : Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, List Int), remaining : Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int))
) -> FileCollection
  supplied
    None then unconfirmed-file NoFileLoad
    Some key then collect-identified-file ((cursor, action, ticket, stop, space, origin), (key, receipt, remaining))

pub file-load-collect is fn (
  load : FileLoad, report : (Optional (Int, Int, Int), Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, List Int), Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int))
) -> FileCollection
  load
    ActiveFileLoad fields then collect-active-file (fields, report)
    otherwise unconfirmed-file load

step-file-load is fn (
  (load : FileLoad, report : (Optional (Int, Int, Int), Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, List Int), Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int)))
) -> FileLoad
  load

pub file-collected-load is fn (collection : FileCollection) -> FileLoad
  collection
    CollectionStep fields then step-file-load fields
    FinalCollection fields then FinishedFileLoad

step-file-report is fn (
  (load : FileLoad, report : (Optional (Int, Int, Int), Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, List Int), Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int)))
) -> (Optional (Int, Int, Int), Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, List Int), Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int))
  report

final-file-report is fn (
  (target : MemberTarget, retained : FileMap, ticket : Int, stop : Int, space : Int, key : (Int, Int, Int), receipt : Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, List Int))
) -> (Optional (Int, Int, Int), Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, List Int), Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int))
  remaining : Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int) is None
  (Some key, receipt, remaining)

pub file-collection-reply is fn (collection : FileCollection) -> (Optional (Int, Int, Int), Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, List Int), Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int))
  collection
    CollectionStep fields then step-file-report fields
    FinalCollection fields then final-file-report fields

# TK-DEC-494. Only an independently granted directory view can start
# another walk. Derive the child, its parent and its history from the
# completed lookup. The caller cannot supply a new allocation map.
Descent is Union
  NoDescent
  SelectedDirectory : (WalkEntry, InodeMap, Root, Int, List Int, List Int)

child-context is fn (
  (region : (Int, Int, Int, Int, Int, Int), identity : (Int, Int, Int), slots : (Int, Int, Int), context : (Int, Int, Int, Int)),
  (inode : Inode, bytes : List Int)
) -> Root
  root-fields ((inode, bytes), context)

child-record is fn (
  (table : InodeTable, number : Int, ticket : Int, seed : Int, bytes : List Int),
  (parent : WalkEntry, tickets : List Int, expected : Int, name : List Int)
) -> Descent
  selected is selected-map (parent, expected)
  inode is ChecksummedInode (table, number, ticket, seed, bytes)
  valid is (number = expected) and (not (tickets contains-entry ticket))
  valid
    false then NoDescent
    true then child-table (table, (parent, selected, number, tickets append ticket, name, inode, bytes))

child-table is fn (
  table : InodeTable, (parent : WalkEntry, selected : InodeMap, number : Int, tickets : List Int, name : List Int, inode : Inode, bytes : List Int)
) -> Descent
  table
    ReadyTable fields then SelectedDirectory (parent, selected, child-context (fields, (inode, bytes)), number, tickets, name)
    otherwise NoDescent

child-member is fn (
  (parent : WalkEntry, tickets : List Int, name : List Int, number : Int, hint : Int), inode : Inode
) -> Descent
  inode
    ChecksummedInode fields then child-record (fields, (parent, tickets, number, name))
    otherwise NoDescent

child-lookup is fn (
  (record : MemberRecord, inode : Inode, facts : (Int, Int, Int, Int, Int, Int))
) -> Descent
  stored-lookup record
    SelectedMember fields then child-member (fields, inode)
    otherwise NoDescent

permitted-child is fn (
  target : MemberTarget, wanted : (Int, Int, Int, Int, Int, Int, Int, Int, Int)
) -> Descent
  matching-view? (directory-view target, wanted)
    false then NoDescent
    true then selected-child target

selected-child is fn (target : MemberTarget) -> Descent
  target
    VerifiedTarget fields then child-lookup fields
    otherwise NoDescent

child-path is fn (
  (current : Int, parent : Int, visited : List Int, older : List (Int, Int), prefix : List Int),
  (number : Int, ranges : List (Int, Int), name : List Int)
) -> (Int, Int, List Int, List (Int, Int), List Int)
  (number, current, visited append number, ranges, (prefix concat name) append 47)

check-child is fn (
  (parent : WalkEntry, observation : InodeMap, directory : Root, number : Int, tickets : List Int, name : List Int),
  (bounds : (Int, Int), ranges : List (Int, Int), size : Int, plan : BlockPlan, query : WalkQuery)
) -> RootWalk
  empty : List (Int, Int, Int, List Int) is Empty
  path is child-path (entry-path parent, (number, ranges, name))
  entry is DirectoryAt (save-map observation, directory, path, query)
  filesystems ext4-extents directory-ranges (bounds, (containing-map entry, ranges))
    None then UnavailableWalk
    Some checked then walk-plan ((entry, 0, size, tickets, empty, LeafSequence), plan)

reserve-parent is fn (
  (parent : WalkEntry, observation : InodeMap, directory : Root, number : Int, tickets : List Int, name : List Int),
  (bounds : (Int, Int), size : Int, plan : BlockPlan, query : WalkQuery)
) -> RootWalk
  child is (parent, observation, directory, number, tickets, name)
  prior is ancestor-ranges (entry-path parent)
  filesystems ext4-extents directory-ranges (bounds, (containing-map parent, prior))
    None then UnavailableWalk
    Some ranges then check-child (child, (bounds, ranges, size, plan, query))

plan-local-child is fn (
  (region : (Int, Int, Int, Int, Int, Int), early : (Int, Int, Int, Int), layout : (Int, Int, Int, Int, Int, Int, Int), placement : BlockPlacement, checks : (Int, Int, Int, Int), mapping : (Int, Int, Int, Int)),
  (parent : WalkEntry, observation : InodeMap, directory : Root, number : Int, tickets : List Int, name : List Int, size : Int, plan : BlockPlan, query : WalkQuery)
) -> RootWalk
  child is (parent, observation, directory, number, tickets, name)
  placement
    LocalMetadata metadata then reserve-parent (child, ((file-floor layout, group-limit layout), size, plan, query))
    ScannedMetadata fields then UnavailableWalk

plan-child is fn (
  (parent : WalkEntry, observation : InodeMap, directory : Root, number : Int, tickets : List Int, name : List Int),
  (size : Int, plan : BlockPlan, query : WalkQuery)
) -> RootWalk
  plan
    MappedRootBlock fields then plan-local-child (fields, (parent, observation, directory, number, tickets, name, size, plan, query))
    otherwise UnavailableWalk

# TK-DEC-703. Only a granted directory supplies its own inode
# seed and map. Keep the parent scan's geometry and descriptors.
child-image is fn (
  (table : InodeTable, number : Int, ticket : Int, seed : Int, bytes : List Int), (length : Int, flags : Int)
) -> Optional (Int, Int, Int, List Int)
  Some (length, flags, seed, bytes)

child-directory-image is fn (
  (inode : Inode, mode : Int, links : Int, length : Int, sectors : Int, flags : Int, generation : Int)
) -> Optional (Int, Int, Int, List Int)
  absent : Optional (Int, Int, Int, List Int) is None
  inode
    ChecksummedInode fields then child-image (fields, (length, flags))
    otherwise absent

checked-child-image is fn (directory : Root) -> Optional (Int, Int, Int, List Int)
  absent : Optional (Int, Int, Int, List Int) is None
  directory
    DirectoryRoot fields then child-directory-image fields
    otherwise absent

# Verify even the runs beyond the first request. Store the parent
# ranges only. The child itself must remain readable.
checked-child-ranges is fn (
  (bounds : (Int, Int), child : List Int), ranges : List (Int, Int)
) -> Optional List (Int, Int)
  absent : Optional List (Int, Int) is None
  filesystems ext4-extents directory-ranges (bounds, (child, ranges))
    None then absent
    Some checked then Some ranges

volume-child-ranges is fn (
  (region : (Int, Int, Int, Int, Int, Int), tickets : (Int, Int, Int, Int), volume : (Int, Int, Int, Int, Int, Int, Int), grant : (Int, Int, Int), ranges : List (Int, Int), rows : List (Int, List Int), seed : Int, blocks : Int, directory : (Int, Int, Int, List Int)),
  child : List Int
) -> Optional List (Int, Int)
  absent : Optional List (Int, Int) is None
  bounds is (file-floor volume, blocks)
  filesystems ext4-extents directory-ranges (bounds, (directory-extents directory, ranges))
    None then absent
    Some reserved then checked-child-ranges ((bounds, child), reserved)

group-child-ranges is fn (scan : GroupScan, child : List Int) -> Optional List (Int, Int)
  absent : Optional List (Int, Int) is None
  scan-volume scan
    NoVolume then absent
    CompleteVolume fields then volume-child-ranges (fields, child)

walk-child-rows is fn (
  (primary : Primary, tickets : (Int, Int, Int, Int), directory : (Int, Int, Int, List Int), grant : (Int, Int, Int), ranges : List (Int, Int), rows : List (Int, List Int)),
  (child : (Int, Int, Int, List Int), path : (Int, Int, List Int, List (Int, Int), List Int), query : WalkQuery, history : List Int)
) -> RootWalk
  grouped-walk ((primary, tickets, child, grant, path, rows), (query, history))

walk-group-child is fn (
  scan : GroupScan, (child : (Int, Int, Int, List Int), path : (Int, Int, List Int, List (Int, Int), List Int), query : WalkQuery, history : List Int)
) -> RootWalk
  scan
    InvalidGroups then UnavailableWalk
    GroupRows fields then walk-child-rows (fields, (child, path, query, history))

plan-group-child is fn (
  (saved : WalkGroups, number : Int, tickets : List Int, name : List Int, query : WalkQuery),
  child : (Int, Int, Int, List Int)
) -> RootWalk
  scan is walk-scan saved
  group-child-ranges (scan, directory-extents child)
    None then UnavailableWalk
    Some reserved then walk-group-child (scan, (child, child-path (group-path saved, (number, reserved, name)), query, tickets))

start-group-child is fn (
  (saved : WalkGroups, observation : WalkMap),
  (directory : Root, number : Int, tickets : List Int, name : List Int, query : WalkQuery)
) -> RootWalk
  checked-child-image directory
    None then UnavailableWalk
    Some child then plan-group-child ((saved, number, tickets, name, query), child)

route-child is fn (
  (parent : WalkEntry, observation : InodeMap, directory : Root, number : Int, tickets : List Int, name : List Int),
  (size : Int, query : WalkQuery)
) -> RootWalk
  child is (parent, observation, directory, number, tickets, name)
  parent
    DirectoryAt fields then plan-child (child, (size, entry-block ((observation, directory), 0), query))
    GroupedMember fields then start-group-child (fields, (directory, number, tickets, name, query))
    GroupedDirectory fields then UnavailableWalk

start-child is fn (
  (parent : WalkEntry, observation : InodeMap, directory : Root, number : Int, tickets : List Int, name : List Int),
  query : WalkQuery
) -> RootWalk
  child is (parent, observation, directory, number, tickets, name)
  walk-origin ((observation, directory), query-name query)
    None then UnavailableWalk
    Some size then route-child (child, (size, query))

descend is fn (candidate : Descent, query : WalkQuery) -> RootWalk
  candidate
    NoDescent then UnavailableWalk
    SelectedDirectory fields then start-child (fields, query)

# TK-DEC-497. Choose the child operation independently of the parent.
# Both operations require the grant for this exact directory view.
begin-child is fn (
  target : MemberTarget, (granted : Optional (Int, Int, Int, Int, Int, Int, Int, Int, Int), query : WalkQuery)
) -> RootWalk
  granted
    None then UnavailableWalk
    Some view then descend (permitted-child (target, view), query)

pub member-walk is fn (
  target : MemberTarget, granted : Optional (Int, Int, Int, Int, Int, Int, Int, Int, Int)
) -> RootWalk
  begin-child (target, (granted, ListingNames))

pub member-search is fn (
  target : MemberTarget, (granted : Optional (Int, Int, Int, Int, Int, Int, Int, Int, Int), name : List Int)
) -> RootWalk
  begin-child (target, (granted, ExactName name))

# TK-DEC-504. Match the root grant to the allocated directory itself.
# It has no member name or parent lookup.
root-version is fn (
  (inode : Inode, mode : Int, links : Int, length : Int, sectors : Int, flags : Int, generation : Int)
) -> Optional (Int, Int, Int, Int, Int, Int, Int, Int, Int)
  checked-view (inode, (generation, length, mode, links))

allocated-version is fn (
  (observation : InodeMap, directory : Root)
) -> Optional (Int, Int, Int, Int, Int, Int, Int, Int, Int)
  absent : Optional (Int, Int, Int, Int, Int, Int, Int, Int, Int) is None
  directory
    DirectoryRoot fields then root-version fields
    otherwise absent

pub root-view is fn (entry : RootEntry) -> Optional (Int, Int, Int, Int, Int, Int, Int, Int, Int)
  absent : Optional (Int, Int, Int, Int, Int, Int, Int, Int, Int) is None
  entry
    AllocatedDirectory fields then allocated-version fields
    otherwise absent

# TK-DEC-698. The scan starts from checked inode 2 and keeps its
# original bytes, size and region. No second root is supplied.
scanned-directory-version is fn (
  (region : (Int, Int, Int, Int, Int, Int), number : Int), (length : Int, flags : Int, seed : Int, bytes : List Int)
) -> Optional (Int, Int, Int, Int, Int, Int, Int, Int, Int)
  partition-view (region, (number, word (bytes, 100), length, little (bytes, 0, 2), little (bytes, 26, 2)))

volume-root-view is fn (
  (region : (Int, Int, Int, Int, Int, Int), tickets : (Int, Int, Int, Int), volume : (Int, Int, Int, Int, Int, Int, Int), grant : (Int, Int, Int), ranges : List (Int, Int), rows : List (Int, List Int), seed : Int, blocks : Int, directory : (Int, Int, Int, List Int))
) -> Optional (Int, Int, Int, Int, Int, Int, Int, Int, Int)
  scanned-directory-version ((region, 2), directory)

pub grouped-root-view is fn (scan : GroupScan) -> Optional (Int, Int, Int, Int, Int, Int, Int, Int, Int)
  absent : Optional (Int, Int, Int, Int, Int, Int, Int, Int, Int) is None
  scan-volume scan
    NoVolume then absent
    CompleteVolume fields then volume-root-view fields

next-component is fn (
  (owner : Int, id : Int, required : Boolean, follow : Boolean, remaining : Int, tail : List Int)
) -> Optional List Int
  filesystems ext4-directory next-name tail

search-name is fn (
  route : Optional (Int, Int, Boolean, Boolean, Int, List Int)
) -> Optional List Int
  absent : Optional List Int is None
  route
    None then absent
    Some fields then next-component fields

open-root-name is fn (
  (entry : RootEntry, expected : (Int, Optional List Int, Int, Boolean, Boolean, Boolean, Int)), name : Optional List Int
) -> RootWalk
  name
    None then UnavailableWalk
    Some component then query-root (entry, OpeningName (component, expected))

permitted-root-component is fn (
  (view : Optional (Int, Int, Int, Int, Int, Int, Int, Int, Int), request : Optional (Int, Optional List Int, Int, Boolean, Boolean, Boolean, Int)),
  (expected : (Int, Optional List Int, Int, Boolean, Boolean, Boolean, Int), allowed : (Int, Int, Int, Int, Int, Int, Int, Int, Int))
) -> Optional List Int
  absent : Optional List Int is None
  empty : List Int is Empty
  matching-view? (view, allowed)
    false then absent
    true then search-name (filesystems ext4-directory open-route ((empty, request), expected))

granted-root is fn (
  (entry : RootEntry, request : Optional (Int, Optional List Int, Int, Boolean, Boolean, Boolean, Int)),
  (expected : (Int, Optional List Int, Int, Boolean, Boolean, Boolean, Int), allowed : (Int, Int, Int, Int, Int, Int, Int, Int, Int))
) -> RootWalk
  name is permitted-root-component ((root-view entry, request), (expected, allowed))
  open-root-name ((entry, expected), name)

pub open-root is fn (
  entry : RootEntry,
  (request : Optional (Int, Optional List Int, Int, Boolean, Boolean, Boolean, Int),
   grant : Optional ((Int, Optional List Int, Int, Boolean, Boolean, Boolean, Int), (Int, Int, Int, Int, Int, Int, Int, Int, Int)))
) -> RootWalk
  grant
    None then UnavailableWalk
    Some permission then granted-root ((entry, request), permission)

granted-grouped-root is fn (
  (scan : GroupScan, request : Optional (Int, Optional List Int, Int, Boolean, Boolean, Boolean, Int)),
  (expected : (Int, Optional List Int, Int, Boolean, Boolean, Boolean, Int), allowed : (Int, Int, Int, Int, Int, Int, Int, Int, Int))
) -> RootWalk
  name is permitted-root-component ((grouped-root-view scan, request), (expected, allowed))
  name
    None then UnavailableWalk
    Some component then grouped-query (scan, OpeningName (component, expected))

pub grouped-root-open is fn (
  scan : GroupScan,
  (request : Optional (Int, Optional List Int, Int, Boolean, Boolean, Boolean, Int),
   grant : Optional ((Int, Optional List Int, Int, Boolean, Boolean, Boolean, Int), (Int, Int, Int, Int, Int, Int, Int, Int, Int)))
) -> RootWalk
  grant
    None then UnavailableWalk
    Some permission then granted-grouped-root ((scan, request), permission)

# TK-DEC-722. Start a delegated lookup with only the unused tickets.
preparation-budget is fn (
  (region : (Int, Int, Int, Int, Int, Int), scan : GroupScan, grant : (Int, Int, Int))
) -> (Int, Int, Int)
  grant

start-prepared is fn (state : RootPreparation, walk : RootWalk) -> ComponentLoad
  state
    PreparedDirectory data then component-load (walk, preparation-budget data)
    otherwise UnusableComponent

pub prepared-root-open is fn (
  (state : RootPreparation, source : Optional (Int, Int, Int, Int, Int, Int)),
  (request : Optional (Int, Optional List Int, Int, Boolean, Boolean, Boolean, Int),
   permission : Optional ((Int, Optional List Int, Int, Boolean, Boolean, Boolean, Int), (Int, Int, Int, Int, Int, Int, Int, Int, Int)))
) -> ComponentLoad
  selected is prepared-groups (state, source)
  start-prepared (state, grouped-root-open (selected, (request, permission)))

# TK-DEC-727. The board path also confirms the original ticket
# assignment before granting the component reader any of its tail.
pub selected-root-open is fn (
  (state : RootPreparation, selection : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int)),
  (request : Optional (Int, Optional List Int, Int, Boolean, Boolean, Boolean, Int),
   permission : Optional ((Int, Optional List Int, Int, Boolean, Boolean, Boolean, Int), (Int, Int, Int, Int, Int, Int, Int, Int, Int)))
) -> ComponentLoad
  selected is selected-root-groups (state, selection)
  start-prepared (state, grouped-root-open (selected, (request, permission)))

# TK-DEC-728/816. Keep the assigned start separate from the cursor.
# Readers consume prefixes without changing the board selection.
pub RootSession is Union
  NoRootSession
  RetainedRoot : (Int, (Int, Int, Int, Int, Int, Int), GroupScan, (Int, Int, Int, Int))

session-interval is fn (
  (region : (Int, Int, Int, Int, Int, Int), start : Int, stop : Int, space : Int),
  (next : Int, end : Int, capacity : Int)
) -> (Int, Int, Int, Int)
  (start, next, stop, space)

retain-directory is fn (
  (region : (Int, Int, Int, Int, Int, Int), scan : GroupScan, grant : (Int, Int, Int)),
  (mount : Int, selected : ((Int, Int, Int, Int, Int, Int), Int, Int, Int))
) -> RootSession
  checked is completed-groups (selected-groups ((region, scan, grant), selected))
  (mount > 0) and (has-directory? checked)
    false then NoRootSession
    true then RetainedRoot (mount, region, scan, session-interval (selected, grant))

pub root-session is fn (
  (state : RootPreparation, selected : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int)), mount : Int
) -> RootSession
  selected
    None then NoRootSession
    Some fields then retain-prepared (state, (mount, fields))

has-directory? is fn (scan : GroupScan) -> Boolean
  grouped-root-view scan
    None then false
    Some view then true

retain-prepared is fn (
  state : RootPreparation, owner : (Int, ((Int, Int, Int, Int, Int, Int), Int, Int, Int))
) -> RootSession
  state
    PreparedDirectory data then retain-directory (data, owner)
    otherwise NoRootSession

session-selection is fn (
  region : (Int, Int, Int, Int, Int, Int), (start : Int, next : Int, stop : Int, space : Int)
) -> ((Int, Int, Int, Int, Int, Int), Int, Int, Int)
  (region, start, stop, space)

session-at is fn (
  (mount : Int, region : (Int, Int, Int, Int, Int, Int), scan : GroupScan, grant : (Int, Int, Int, Int)),
  (owner : Int, source : ((Int, Int, Int, Int, Int, Int), Int, Int, Int))
) -> RootSession
  expected is session-selection (region, grant)
  (mount = owner) and (expected = source)
    false then NoRootSession
    true then RetainedRoot (mount, region, scan, grant)

check-session is fn (state : RootSession, current : (Int, ((Int, Int, Int, Int, Int, Int), Int, Int, Int))) -> RootSession
  state
    NoRootSession then NoRootSession
    RetainedRoot data then session-at (data, current)

live-session is fn (state : RootSession, (mount : Int, source : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int))) -> RootSession
  source
    None then NoRootSession
    Some selected then check-session (state, (mount, selected))

session-tail is fn ((start : Int, next : Int, stop : Int, space : Int)) -> (Int, Int, Int)
  (next, stop, space)

session-grant is fn (
  (mount : Int, region : (Int, Int, Int, Int, Int, Int), scan : GroupScan, grant : (Int, Int, Int, Int))
) -> Optional (Int, Int, Int)
  Some (session-tail grant)

pub root-session-grant is fn (
  state : RootSession, current : (Int, Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int))
) -> Optional (Int, Int, Int)
  absent : Optional (Int, Int, Int) is None
  live-session (state, current)
    NoRootSession then absent
    RetainedRoot data then session-grant data

pub RootIssue is Union
  RefusedRootIssue : RootSession
  IssuedRootRead : (RootSession, ComponentLoad)

issue-prefix is fn (
  (mount : Int, region : (Int, Int, Int, Int, Int, Int), scan : GroupScan, walk : RootWalk, first : Int, end : Int),
  (start : Int, next : Int, stop : Int, space : Int)
) -> RootIssue
  state is RetainedRoot (mount, region, scan, (start, next, stop, space))
  (first = next) and ((first < end) and (end <= stop))
    false then RefusedRootIssue state
    true then confirm-issue ((state, RetainedRoot (mount, region, scan, (start, end, stop, space))), component-load (walk, (first, end, space)))

confirm-issue is fn ((state : RootSession, successor : RootSession), load : ComponentLoad) -> RootIssue
  component-request load
    None then RefusedRootIssue state
    Some request then IssuedRootRead (successor, load)

session-open is fn (
  (mount : Int, region : (Int, Int, Int, Int, Int, Int), scan : GroupScan, grant : (Int, Int, Int, Int)),
  (first : Int, end : Int, request : (Int, Optional List Int, Int, Boolean, Boolean, Boolean, Int),
   permission : Optional ((Int, Optional List Int, Int, Boolean, Boolean, Boolean, Int), (Int, Int, Int, Int, Int, Int, Int, Int, Int)))
) -> RootIssue
  walk is grouped-root-open (scan, (Some request, permission))
  issue-prefix ((mount, region, scan, walk, first, end), grant)

open-on-mount is fn (
  (state : RootSession, source : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int), first : Int, end : Int,
   permission : Optional ((Int, Optional List Int, Int, Boolean, Boolean, Boolean, Int), (Int, Int, Int, Int, Int, Int, Int, Int, Int))),
  (mount : Int, path : Optional List Int, proposal : Int, write : Boolean, directory : Boolean, follow : Boolean, links : Int)
) -> RootIssue
  request is (mount, path, proposal, write, directory, follow, links)
  live-session (state, (mount, source))
    NoRootSession then RefusedRootIssue state
    RetainedRoot data then session-open (data, (first, end, request, permission))

pub root-session-open is fn (
  (state : RootSession, source : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int), first : Int, end : Int),
  (request : Optional (Int, Optional List Int, Int, Boolean, Boolean, Boolean, Int),
   permission : Optional ((Int, Optional List Int, Int, Boolean, Boolean, Boolean, Int), (Int, Int, Int, Int, Int, Int, Int, Int, Int)))
) -> RootIssue
  request
    None then RefusedRootIssue state
    Some intent then open-on-mount ((state, source, first, end, permission), intent)

remaining-session is fn ((state : RootSession, load : ComponentLoad)) -> RootSession
  state

pub root-issue-session is fn (issue : RootIssue) -> RootSession
  issue
    RefusedRootIssue state then state
    IssuedRootRead data then remaining-session data

# TK-DEC-818. A pending component stays with its successor session.
# Its byte request alone cannot distinguish overlapping assignments.
issued-load is fn (
  (state : RootSession, load : ComponentLoad),
  current : (Int, Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int))
) -> ComponentLoad
  live-session (state, current)
    NoRootSession then UnusableComponent
    RetainedRoot fields then load

root-issue-load is fn (
  issue : RootIssue, current : (Int, Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int))
) -> ComponentLoad
  issue
    RefusedRootIssue state then UnusableComponent
    IssuedRootRead data then issued-load (data, current)

pub root-issue-request is fn (
  issue : RootIssue, current : (Int, Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int))
) -> Optional ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int))
  component-request (root-issue-load (issue, current))

pub root-issue-phase is fn (
  issue : RootIssue, current : (Int, Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int))
) -> ComponentPhase
  component-phase (root-issue-load (issue, current))

pub root-issue-result is fn (
  issue : RootIssue, current : (Int, Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int))
) -> ComponentLoad
  load is root-issue-load (issue, current)
  component-request load
    None then load
    Some request then UnusableComponent

cancel-issued is fn ((state : RootSession, load : ComponentLoad)) -> RootIssue
  IssuedRootRead (state, cancel-component load)

pub cancel-root-issue is fn (issue : RootIssue) -> RootIssue
  issue
    RefusedRootIssue state then issue
    IssuedRootRead data then cancel-issued data

issued-report is fn (
  (state : RootSession, load : ComponentLoad),
  (current : (Int, Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int)),
   report : Record (waiting : Boolean, delivered : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, List Int)))
) -> RootIssue
  live-session (state, current)
    NoRootSession then cancel-issued (state, load)
    RetainedRoot fields then IssuedRootRead (state, component-return (load, report))

pub root-issue-return is fn (
  (issue : RootIssue, current : (Int, Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int))),
  report : Record (waiting : Boolean, delivered : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, List Int))
) -> RootIssue
  issue
    RefusedRootIssue state then issue
    IssuedRootRead data then issued-report (data, (current, report))

# TK-DEC-729. Draw a new prefix only when the old tail cannot
# cover the next operation. Other consumers may have moved first.
session-proposal is fn (
  (device : Int, generation : Int, base : Int, length : Int, unit : Int, limit : Int),
  (first : Int, end : Int, stop : Int)
) -> Optional (Int, Int, Int, Int, Int)
  Some (device, generation, first, end, stop)

session-shortfall is fn (
  (next : Int, previous : Int, space : Int),
  (region : (Int, Int, Int, Int, Int, Int), first : Int, stop : Int, count : Int)
) -> Optional (Int, Int, Int, Int, Int)
  absent : Optional (Int, Int, Int, Int, Int) is None
  short is (count > 0) and ((previous - next) < count)
  end is first + count
  short and ((previous <= first) and (end <= stop))
    false then absent
    true then session-proposal (region, (first, end, stop))

replacement-prefix is fn (
  (mount : Int, region : (Int, Int, Int, Int, Int, Int), scan : GroupScan, grant : (Int, Int, Int, Int)),
  (first : Int, stop : Int, count : Int)
) -> Optional (Int, Int, Int, Int, Int)
  session-shortfall (session-tail grant, (region, first, stop, count))

pub root-session-reservation is fn (
  (state : RootSession, current : (Int, Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int))), proposal : (Int, Int, Int)
) -> Optional (Int, Int, Int, Int, Int)
  absent : Optional (Int, Int, Int, Int, Int) is None
  live-session (state, current)
    NoRootSession then absent
    RetainedRoot data then replacement-prefix (data, proposal)

replacement-grant is fn (
  (start : Int, next : Int, previous : Int, space : Int), (device : Int, generation : Int, first : Int, end : Int, stop : Int)
) -> (Int, Int, Int, Int)
  (first, first, end, space)

renew-session is fn (
  (mount : Int, region : (Int, Int, Int, Int, Int, Int), scan : GroupScan, grant : (Int, Int, Int, Int)),
  (proposal : (Int, Int, Int), receipt : (Int, Int, Int, Int, Int))
) -> RootSession
  data is (mount, region, scan, grant)
  replacement-prefix (data, proposal)
    None then RetainedRoot data
    Some expected then confirm-session (data, (expected, receipt))

confirm-session is fn (
  (mount : Int, region : (Int, Int, Int, Int, Int, Int), scan : GroupScan, grant : (Int, Int, Int, Int)),
  (expected : (Int, Int, Int, Int, Int), receipt : (Int, Int, Int, Int, Int))
) -> RootSession
  expected = receipt
    false then RetainedRoot (mount, region, scan, grant)
    true then RetainedRoot (mount, region, scan, replacement-grant (grant, receipt))

renew-current is fn (
  (state : RootSession, current : (Int, Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int))),
  (proposal : (Int, Int, Int), receipt : (Int, Int, Int, Int, Int))
) -> RootSession
  live-session (state, current)
    NoRootSession then state
    RetainedRoot data then renew-session (data, (proposal, receipt))

pub root-session-renew is fn (
  (state : RootSession, current : (Int, Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int))),
  (proposal : (Int, Int, Int), receipt : Optional (Int, Int, Int, Int, Int))
) -> RootSession
  receipt
    None then state
    Some approved then renew-current ((state, current), (proposal, approved))

# TK-DEC-820. Derive the range once from the driver's actual supply.
# Keep the session with that request until both selections are known.
pub RootRenewal is Union
  NoRootRenewal : (RootSession, (Int, Int, Int, Int))
  ReservingRoot : (RootSession, Int, Int, Int, Int, Int)

plan-renewal is fn (
  (state : RootSession, supply : (Int, Int, Int, Int)),
  (device : Int, generation : Int, first : Int, end : Int, stop : Int)
) -> RootRenewal
  supply = (device, generation, first, stop)
    false then NoRootRenewal (state, supply)
    true then ReservingRoot (state, device, generation, first, end, stop)

pub root-renewal is fn (
  (state : RootSession, current : (Int, Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int)), count : Int),
  (device : Int, generation : Int, first : Int, stop : Int)
) -> RootRenewal
  supply is (device, generation, first, stop)
  root-session-reservation ((state, current), (first, stop, count))
    None then NoRootRenewal (state, supply)
    Some request then plan-renewal ((state, supply), request)

skip-renewal is fn (
  (state : RootSession, supply : (Int, Int, Int, Int))
) -> ((Int, Int, Int, Int), Optional (Int, Int, Int, Int, Int))
  missing : Optional (Int, Int, Int, Int, Int) is None
  (supply, missing)

planned-renewal is fn (
  (state : RootSession, device : Int, generation : Int, first : Int, end : Int, stop : Int)
) -> ((Int, Int, Int, Int), Optional (Int, Int, Int, Int, Int))
  ((device, generation, first, stop), Some (device, generation, first, end, stop))

pub root-renewal-request is fn (
  plan : RootRenewal
) -> ((Int, Int, Int, Int), Optional (Int, Int, Int, Int, Int))
  plan
    NoRootRenewal data then skip-renewal data
    ReservingRoot data then planned-renewal data

# TK-DEC-833. Retain the assignment start even after the mount has
# spent some or all of its tickets. The board checks it before splitting.
retained-selection is fn (
  (mount : Int, region : (Int, Int, Int, Int, Int, Int), scan : GroupScan, grant : (Int, Int, Int, Int))
) -> Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int)
  Some (session-selection (region, grant))

renewal-selection is fn (
  (state : RootSession, device : Int, generation : Int, first : Int, end : Int, stop : Int)
) -> Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int)
  missing : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int) is None
  state
    NoRootSession then missing
    RetainedRoot fields then retained-selection fields

pub root-renewal-order is fn (
  plan : RootRenewal
) -> Record (previous : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int), request : ((Int, Int, Int, Int), Optional (Int, Int, Int, Int, Int)))
  missing : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int) is None
  request is root-renewal-request plan
  plan
    NoRootRenewal fields then (previous is missing, request is request)
    ReservingRoot fields then (previous is renewal-selection fields, request is request)

unchanged-root is fn ((state : RootSession, supply : (Int, Int, Int, Int))) -> RootSession
  state

# TK-DEC-822. Give open and stat the exact confirmed prefix. Even a
# valid former selection must not let a failed renewal start a lookup.
RootPrefix is Union
  NoRootPrefix : RootSession
  ReservedRootPrefix : (RootSession, Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int), Int, Int)

matched-prefix is fn (
  (state : RootSession, candidate : RootSession, replacement : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int), first : Int, end : Int),
  (next : Int, stop : Int, space : Int)
) -> RootPrefix
  (next, stop) = (first, end)
    false then NoRootPrefix state
    true then ReservedRootPrefix (candidate, replacement, first, end)

checked-renewal is fn (
  (state : RootSession, candidate : RootSession, first : Int, end : Int),
  (mount : Int, replacement : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int))
) -> RootPrefix
  root-session-grant (candidate, (mount, replacement))
    None then NoRootPrefix state
    Some grant then matched-prefix ((state, candidate, replacement, first, end), grant)

confirm-renewal is fn (
  (state : RootSession, device : Int, generation : Int, first : Int, end : Int, stop : Int),
  (mount : Int, allocation : Record (previous : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int),
    replacement : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int),
    remaining : (Int, Int, Int, Int), receipt : Optional (Int, Int, Int, Int, Int)))
) -> RootPrefix
  # root-session-renew recomputes and compares the full receipt
  # using this retained range and the original session.
  advanced is (allocation remaining) = (device, generation, end, stop)
  needed is (first, stop, end - first)
  candidate is root-session-renew ((state, (mount, allocation previous)), (needed, allocation receipt))
  advanced
    false then NoRootPrefix state
    true then checked-renewal ((state, candidate, first, end), (mount, allocation replacement))

root-renewal-prefix is fn (
  (plan : RootRenewal, mount : Int),
  report : Record (previous : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int),
    replacement : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int),
    remaining : (Int, Int, Int, Int), receipt : Optional (Int, Int, Int, Int, Int))
) -> RootPrefix
  plan
    NoRootRenewal data then NoRootPrefix (unchanged-root data)
    ReservingRoot data then confirm-renewal (data, (mount, report))

renewal-session is fn (
  (state : RootSession, selected : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int), first : Int, end : Int)
) -> RootSession
  state

pub root-renewal-session is fn (
  (plan : RootRenewal, mount : Int),
  report : Record (previous : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int),
    replacement : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int),
    remaining : (Int, Int, Int, Int), receipt : Optional (Int, Int, Int, Int, Int))
) -> RootSession
  root-renewal-prefix ((plan, mount), report)
    NoRootPrefix state then state
    ReservedRootPrefix data then renewal-session data

pub root-renewal-open is fn (
  (plan : RootRenewal, mount : Int, report : Record (previous : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int),
    replacement : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int),
    remaining : (Int, Int, Int, Int), receipt : Optional (Int, Int, Int, Int, Int))),
  authorization : (Optional (Int, Optional List Int, Int, Boolean, Boolean, Boolean, Int),
    Optional ((Int, Optional List Int, Int, Boolean, Boolean, Boolean, Int), (Int, Int, Int, Int, Int, Int, Int, Int, Int)))
) -> RootIssue
  root-renewal-prefix ((plan, mount), report)
    NoRootPrefix state then RefusedRootIssue state
    ReservedRootPrefix data then root-session-open (data, authorization)

# Only the selected member supplies the path and directory. A missing
# next component must never turn this request into a listing.
open-child-name is fn (
  (target : MemberTarget, allowed : (Int, Int, Int, Int, Int, Int, Int, Int, Int),
   expected : (Int, Optional List Int, Int, Boolean, Boolean, Boolean, Int)), name : Optional List Int
) -> RootWalk
  name
    None then UnavailableWalk
    Some component then begin-child (target, (Some allowed, OpeningName (component, expected)))

granted-directory is fn (
  (target : MemberTarget, path : List Int, request : Optional (Int, Optional List Int, Int, Boolean, Boolean, Boolean, Int)),
  (expected : (Int, Optional List Int, Int, Boolean, Boolean, Boolean, Int), allowed : (Int, Int, Int, Int, Int, Int, Int, Int, Int))
) -> RootWalk
  route is filesystems ext4-directory open-route ((path, request), expected)
  open-child-name ((target, allowed, expected), search-name route)

open-directory-path is fn (
  (target : MemberTarget, request : Optional (Int, Optional List Int, Int, Boolean, Boolean, Boolean, Int),
   permission : ((Int, Optional List Int, Int, Boolean, Boolean, Boolean, Int), (Int, Int, Int, Int, Int, Int, Int, Int, Int))),
  path : Optional List Int
) -> RootWalk
  path
    None then UnavailableWalk
    Some selected then granted-directory ((target, selected, request), permission)

pub open-child is fn (
  target : MemberTarget,
  (request : Optional (Int, Optional List Int, Int, Boolean, Boolean, Boolean, Int),
   grant : Optional ((Int, Optional List Int, Int, Boolean, Boolean, Boolean, Int), (Int, Int, Int, Int, Int, Int, Int, Int, Int)))
) -> RootWalk
  grant
    None then UnavailableWalk
    Some permission then open-directory-path ((target, request, permission), target-path target)

# TK-DEC-509. The caller grants reading the selected directory. A
# request naming a member can never be used to list the mount itself.
list-mount is fn (
  (entry : RootEntry, request : Optional (Int, Optional List Int, Int, Boolean, Boolean, Boolean, Int)),
  (expected : (Int, Optional List Int, Int, Boolean, Boolean, Boolean, Int), allowed : (Int, Int, Int, Int, Int, Int, Int, Int, Int))
) -> RootWalk
  mount : Optional List Int is None
  matching-view? (root-view entry, allowed)
    false then UnavailableWalk
    true then list-allocated ((entry, mount, expected), filesystems ext4-directory listing-id ((mount, request), expected))

list-allocated is fn (
  (entry : RootEntry, mount : Optional List Int, expected : (Int, Optional List Int, Int, Boolean, Boolean, Boolean, Int)),
  selected : Optional Int
) -> RootWalk
  selected
    None then UnavailableWalk
    Some id then query-root (entry, OpeningDirectory (mount, expected))

pub open-root-listing is fn (
  entry : RootEntry,
  (request : Optional (Int, Optional List Int, Int, Boolean, Boolean, Boolean, Int),
   grant : Optional ((Int, Optional List Int, Int, Boolean, Boolean, Boolean, Int), (Int, Int, Int, Int, Int, Int, Int, Int, Int)))
) -> RootWalk
  grant
    None then UnavailableWalk
    Some permission then list-mount ((entry, request), permission)

# TK-DEC-707. Only a request for the mount itself can list the root.
# Recheck the root version and the entire delegated request first.
list-grouped-mount is fn (
  (scan : GroupScan, request : Optional (Int, Optional List Int, Int, Boolean, Boolean, Boolean, Int)),
  (expected : (Int, Optional List Int, Int, Boolean, Boolean, Boolean, Int), allowed : (Int, Int, Int, Int, Int, Int, Int, Int, Int))
) -> RootWalk
  mount : Optional List Int is None
  matching-view? (grouped-root-view scan, allowed)
    false then UnavailableWalk
    true then list-scanned ((scan, mount, expected), filesystems ext4-directory listing-id ((mount, request), expected))

list-scanned is fn (
  (scan : GroupScan, mount : Optional List Int, expected : (Int, Optional List Int, Int, Boolean, Boolean, Boolean, Int)),
  selected : Optional Int
) -> RootWalk
  selected
    None then UnavailableWalk
    Some id then grouped-query (scan, OpeningDirectory (mount, expected))

pub grouped-root-listing is fn (
  scan : GroupScan,
  (request : Optional (Int, Optional List Int, Int, Boolean, Boolean, Boolean, Int),
   grant : Optional ((Int, Optional List Int, Int, Boolean, Boolean, Boolean, Int), (Int, Int, Int, Int, Int, Int, Int, Int, Int)))
) -> RootWalk
  grant
    None then UnavailableWalk
    Some permission then list-grouped-mount ((scan, request), permission)

list-child is fn (
  (target : MemberTarget, path : List Int, request : Optional (Int, Optional List Int, Int, Boolean, Boolean, Boolean, Int)),
  (expected : (Int, Optional List Int, Int, Boolean, Boolean, Boolean, Int), allowed : (Int, Int, Int, Int, Int, Int, Int, Int, Int))
) -> RootWalk
  filesystems ext4-directory listing-id ((Some path, request), expected)
    None then UnavailableWalk
    Some id then begin-child (target, (Some allowed, OpeningDirectory (Some path, expected)))

list-selected is fn (
  (target : MemberTarget, request : Optional (Int, Optional List Int, Int, Boolean, Boolean, Boolean, Int),
   permission : ((Int, Optional List Int, Int, Boolean, Boolean, Boolean, Int), (Int, Int, Int, Int, Int, Int, Int, Int, Int))),
  path : Optional List Int
) -> RootWalk
  path
    None then UnavailableWalk
    Some selected then list-child ((target, selected, request), permission)

pub open-child-listing is fn (
  target : MemberTarget,
  (request : Optional (Int, Optional List Int, Int, Boolean, Boolean, Boolean, Int),
   grant : Optional ((Int, Optional List Int, Int, Boolean, Boolean, Boolean, Int), (Int, Int, Int, Int, Int, Int, Int, Int, Int)))
) -> RootWalk
  grant
    None then UnavailableWalk
    Some permission then list-selected ((target, request, permission), target-path target)

# TK-DEC-500. Carry the exact selected suffix, inode version and full
# target together. Only the VFS applies capacity and confirms delivery.
pub MemberLink is Union
  NoMemberLink
  ShortLink : (List Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int), List Int)

store-link is fn (
  (suffix : List Int, text : List Int), view : Optional (Int, Int, Int, Int, Int, Int, Int, Int, Int)
) -> MemberLink
  view
    None then NoMemberLink
    Some version then ShortLink (suffix, version, text)

link-version is fn (
  (suffix : List Int, inode : Inode), (kind : Int, mode : Int, links : Int, length : Int, flags : Int, generation : Int)
) -> MemberLink
  inode-link inode
    None then NoMemberLink
    Some text then store-link ((suffix, text), checked-view (inode, (generation, length, mode, links)))

selected-link is fn (
  (record : MemberRecord, inode : Inode, facts : (Int, Int, Int, Int, Int, Int)), path : Optional List Int
) -> MemberLink
  path
    None then NoMemberLink
    Some suffix then link-version ((suffix, inode), facts)

pub member-link is fn (target : MemberTarget) -> MemberLink
  target
    VerifiedTarget fields then selected-link (fields, verified-path fields)
    otherwise NoMemberLink

link-identity is fn (
  (suffix : List Int, version : (Int, Int, Int, Int, Int, Int, Int, Int, Int), text : List Int)
) -> Optional (List Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int))
  Some (suffix, version)

pub link-view is fn (link : MemberLink) -> Optional (List Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int))
  absent : Optional (List Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int)) is None
  link
    NoMemberLink then absent
    ShortLink fields then link-identity fields

granted-text is fn (
  (suffix : List Int, version : (Int, Int, Int, Int, Int, Int, Int, Int, Int), text : List Int),
  (owner : Int, key : List Int, grant : (Int, List Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int)))
) -> Optional List Int
  absent : Optional List Int is None
  (key = suffix) and (grant = (owner, suffix, version))
    false then absent
    true then Some text

link-text is fn (
  link : MemberLink, (owner : Int, key : List Int, grant : (Int, List Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int)))
) -> Optional List Int
  absent : Optional List Int is None
  link
    NoMemberLink then absent
    ShortLink fields then granted-text (fields, (owner, key, grant))

answer-link is fn (
  request : (Int, List Int, Int, Int), text : Optional List Int
) -> Optional ((Int, List Int, Int, Int), Int, Optional List Int, Optional (Int, Int, Int))
  absent : Optional ((Int, List Int, Int, Int), Int, Optional List Int, Optional (Int, Int, Int)) is None
  no-file : Optional (Int, Int, Int) is None
  text
    None then absent
    Some bytes then Some (request, 0, Some bytes, no-file)

read-link is fn (
  (link : MemberLink, grant : (Int, List Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int))),
  (owner : Int, key : List Int, remaining : Int, capacity : Int)
) -> Optional ((Int, List Int, Int, Int), Int, Optional List Int, Optional (Int, Int, Int))
  absent : Optional ((Int, List Int, Int, Int), Int, Optional List Int, Optional (Int, Int, Int)) is None
  (owner > 0) and ((remaining >= 0) and (capacity > 0))
    false then absent
    true then answer-link ((owner, key, remaining, capacity), link-text (link, (owner, key, grant)))

requested-link is fn (
  (link : MemberLink, grant : (Int, List Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int))),
  request : Optional (Int, List Int, Int, Int)
) -> Optional ((Int, List Int, Int, Int), Int, Optional List Int, Optional (Int, Int, Int))
  absent : Optional ((Int, List Int, Int, Int), Int, Optional List Int, Optional (Int, Int, Int)) is None
  request
    None then absent
    Some pending then read-link ((link, grant), pending)

pub link-reply is fn (
  link : MemberLink,
  (granted : Optional (Int, List Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int)), request : Optional (Int, List Int, Int, Int))
) -> Optional ((Int, List Int, Int, Int), Int, Optional List Int, Optional (Int, Int, Int))
  absent : Optional ((Int, List Int, Int, Int), Int, Optional List Int, Optional (Int, Int, Int)) is None
  granted
    None then absent
    Some grant then requested-link ((link, grant), request)

# TK-DEC-512. Preserve the checked request and the boundary between
# the replacement name and the original, unconsumed separators.
LinkStep is Union
  Followed : ((Int, Optional List Int, Int, Boolean, Boolean, Boolean, Int), List Int, List Int)

# TK-DEC-707. Both forms of listing retain the checked region,
# current inode number, decoding context and directory image.
DirectoryImage is Union
  NoDirectoryImage
  ListedDirectory : ((Int, Int, Int, Int, Int, Int), Int, (Int, Int, Int, Int), (Int, Int, Int, List Int))

# TK-DEC-501. Keep the two views for the range owner. A selection
# alone never supplies a reference or changes the descriptor table.
pub MemberOpen is Union
  NoMemberOpen
  MemberNotDirectory
  MemberLinkLimit
  MemberFile : (MemberTarget, Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int, Int, Int, Int))
  MemberListing : (Int, List (Int, Int, Int, List Int), Int, DirectoryImage)
  MemberRedirect : (WalkEntry, Int, List Int, (Int, Optional List Int, Int, Boolean, Boolean, Boolean, Int), LinkStep)
  MemberAbsolute : (List Int, LinkStep)

regular-open is fn (
  (target : MemberTarget, id : Int, required : Boolean, allowed : (Int, Int, Int, Int, Int, Int, Int, Int, Int)),
  observed : (Int, Int, Int, Int, Int, Int, Int, Int, Int)
) -> MemberOpen
  observed = allowed
    false then NoMemberOpen
    true then regular-intent (target, (id, observed, allowed, required))

regular-intent is fn (
  target : MemberTarget,
  (id : Int, observed : (Int, Int, Int, Int, Int, Int, Int, Int, Int), allowed : (Int, Int, Int, Int, Int, Int, Int, Int, Int), required : Boolean)
) -> MemberOpen
  required
    true then MemberNotDirectory
    false then MemberFile (target, id, observed, allowed)

# TK-DEC-505. A separator requires a directory and forces traversal
# of this link. Keep the final follow flag for the remaining name.
open-kind is fn (
  (target : MemberTarget, allowed : (Int, Int, Int, Int, Int, Int, Int, Int, Int),
   expected : (Int, Optional List Int, Int, Boolean, Boolean, Boolean, Int)),
  (owner : Int, id : Int, required : Boolean, follow : Boolean, remaining : Int, tail : List Int)
) -> MemberOpen
  member-view target
    Some view then regular-open ((target, id, required or (not (empty? tail)), allowed), view)
    None then open-link ((target, allowed, expected, tail), member-link target)

open-selected is fn (
  (target : MemberTarget, allowed : (Int, Int, Int, Int, Int, Int, Int, Int, Int),
   expected : (Int, Optional List Int, Int, Boolean, Boolean, Boolean, Int)),
  route : Optional (Int, Int, Boolean, Boolean, Int, List Int)
) -> MemberOpen
  route
    None then NoMemberOpen
    Some actual then open-kind ((target, allowed, expected), actual)

open-granted is fn (
  (target : MemberTarget, path : List Int, request : Optional (Int, Optional List Int, Int, Boolean, Boolean, Boolean, Int)),
  (expected : (Int, Optional List Int, Int, Boolean, Boolean, Boolean, Int), allowed : (Int, Int, Int, Int, Int, Int, Int, Int, Int))
) -> MemberOpen
  open-selected ((target, allowed, expected), filesystems ext4-directory open-route ((path, request), expected))

pub member-open is fn (
  target : MemberTarget,
  (request : Optional (Int, Optional List Int, Int, Boolean, Boolean, Boolean, Int),
   grant : Optional ((Int, Optional List Int, Int, Boolean, Boolean, Boolean, Int), (Int, Int, Int, Int, Int, Int, Int, Int, Int)))
) -> MemberOpen
  grant
    None then NoMemberOpen
    Some permission then open-path ((target, request, permission), target-path target)

open-path is fn (
  (target : MemberTarget, request : Optional (Int, Optional List Int, Int, Boolean, Boolean, Boolean, Int),
   permission : ((Int, Optional List Int, Int, Boolean, Boolean, Boolean, Int), (Int, Int, Int, Int, Int, Int, Int, Int, Int))),
  path : Optional List Int
) -> MemberOpen
  path
    None then NoMemberOpen
    Some suffix then open-granted ((target, suffix, request), permission)

# TK-DEC-546. Retain the target with the description. Only the
# proposal and the observed and granted views cross to the VFS.
file-backing is fn (
  (target : MemberTarget, id : Int, observed : (Int, Int, Int, Int, Int, Int, Int, Int, Int), allowed : (Int, Int, Int, Int, Int, Int, Int, Int, Int))
) -> (Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int, Int, Int, Int))
  (id, observed, allowed)

pub open-backing is fn (
  result : MemberOpen
) -> Optional (Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int, Int, Int, Int))
  absent : Optional (Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int, Int, Int, Int)) is None
  result
    MemberFile fields then Some (file-backing fields)
    otherwise absent

open-id is fn (
  (id : Int, observed : (Int, Int, Int, Int, Int, Int, Int, Int, Int), allowed : (Int, Int, Int, Int, Int, Int, Int, Int, Int))
) -> Optional Int
  Some id

pub open-outcome is fn (
  result : MemberOpen, (exhausted : Int, not-directory : Int)
) -> Record (copy-error : Optional Int, no-slot : Boolean, lookup-error : Optional Int, selected : Optional Int)
  absent : Optional Int is None
  outcome is (copy-error is absent, no-slot is false, lookup-error is absent, selected is absent)
  result
    MemberNotDirectory then outcome with (lookup-error is Some not-directory)
    MemberLinkLimit then outcome with (lookup-error is Some exhausted)
    MemberFile fields then outcome with (selected is open-id (file-backing fields))
    MemberListing selection then outcome with (selected is listing-id selection)
    otherwise outcome

start-open-window is fn (
  (target : MemberTarget, id : Int, view : (Int, Int, Int, Int, Int, Int, Int, Int, Int), offset : Int, amount : Int),
  (ticket : Int, stop : Int, space : Int)
) -> FileLoad
  origin is Some (id, offset, amount)
  start-file-load ((target, ticket, stop, space, origin), (view, offset, amount))

matches-open-window? is fn (
  (id : Int, observed : (Int, Int, Int, Int, Int, Int, Int, Int, Int), allowed : (Int, Int, Int, Int, Int, Int, Int, Int, Int)),
  (owner : Int, view : (Int, Int, Int, Int, Int, Int, Int, Int, Int))
) -> Boolean
  same is (id > 0) and (id = owner)
  same and ((view = observed) and (view = allowed))

load-open-window is fn (
  (target : MemberTarget, id : Int, observed : (Int, Int, Int, Int, Int, Int, Int, Int, Int), allowed : (Int, Int, Int, Int, Int, Int, Int, Int, Int)),
  (owner : Int, view : (Int, Int, Int, Int, Int, Int, Int, Int, Int), offset : Int, amount : Int, grant : (Int, Int, Int))
) -> FileLoad
  matches-open-window? ((id, observed, allowed), (owner, view))
    false then NoFileLoad
    true then start-open-window ((target, id, view, offset, amount), grant)

requested-open-load is fn (
  (result : MemberOpen, grant : (Int, Int, Int)),
  (owner : Int, view : (Int, Int, Int, Int, Int, Int, Int, Int, Int), offset : Int, amount : Int)
) -> FileLoad
  result
    MemberFile fields then load-open-window (fields, (owner, view, offset, amount, grant))
    otherwise NoFileLoad

# TK-DEC-690. Project only the initialized logical intervals from
# the same checked leaf used to read the opened member.
data-leaf is fn (
  (storage : FileBlocks, bounds : (Int, Int, Int, Int), runs : List (Int, Int, Int), tickets : List Int)
) -> Optional List (Int, Int)
  filesystems ext4-extents retained-data (bounds, runs)

data-map is fn (leaf : FileLeaf) -> Optional List (Int, Int)
  absent : Optional List (Int, Int) is None
  leaf
    NoFileLeaf then absent
    VerifiedLeaf fields then data-leaf fields

bind-data is fn (
  (id : Int, view : (Int, Int, Int, Int, Int, Int, Int, Int, Int)), ranges : Optional List (Int, Int)
) -> Optional (Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int), List (Int, Int))
  absent : Optional (Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int), List (Int, Int)) is None
  ranges
    None then absent
    Some rows then Some (id, view, rows)

granted-file? is fn (
  target : MemberTarget, (id : Int, observed : (Int, Int, Int, Int, Int, Int, Int, Int, Int), allowed : (Int, Int, Int, Int, Int, Int, Int, Int, Int))
) -> Boolean
  (id > 0) and ((observed = allowed) and (matching-view? (member-view target, observed)))

file-data is fn (
  (target : MemberTarget, id : Int, observed : (Int, Int, Int, Int, Int, Int, Int, Int, Int), allowed : (Int, Int, Int, Int, Int, Int, Int, Int, Int)),
  cache-clear : Boolean
) -> Optional (Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int), List (Int, Int))
  absent : Optional (Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int), List (Int, Int)) is None
  cache-clear and (granted-file? (target, (id, observed, allowed)))
    false then absent
    true then bind-data ((id, observed), data-map (file-leaf (file-source target)))

pub open-data-ranges is fn (
  result : MemberOpen, cache-clear : Boolean
) -> Optional (Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int), List (Int, Int))
  absent : Optional (Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int), List (Int, Int)) is None
  result
    MemberFile fields then file-data (fields, cache-clear)
    otherwise absent

# TK-DEC-554. The effective time boundary can differ from the
# original extension length used to authenticate the inode.
time-boundary is fn (bytes : List Int) -> Int
  extra is extra-size bytes
  ((entry-count bytes) > 128) and (extra = 0)
    true then 160
    false then 128 + extra

signed-seconds is fn (value : Int) -> Int
  value >= 2147483648
    true then value - 4294967296
    false then value

time-extension is fn (bytes : List Int, (limit : Int, extension : Int)) -> Int
  (extension + 4) <= limit
    true then word (bytes, extension)
    false then 0

inode-time is fn (bytes : List Int, (limit : Int, base : Int, extension : Int)) -> (Int, Int)
  seconds is signed-seconds (word (bytes, base))
  extra is time-extension (bytes, (limit, extension))
  (seconds + ((extra % 4) * 4294967296), divide (extra, 4))

access-and-modification is fn ((access : Int, a-ns : Int), (modified : Int, m-ns : Int)) -> (Int, Int, Int, Int)
  (access, a-ns, modified, m-ns)

inode-times is fn (
  (access : Int, a-ns : Int, modified : Int, m-ns : Int), (changed : Int, c-ns : Int)
) -> Optional (Int, Int, Int, Int, Int, Int)
  absent : Optional (Int, Int, Int, Int, Int, Int) is None
  (a-ns < 1000000000) and ((m-ns < 1000000000) and (c-ns < 1000000000))
    false then absent
    true then Some (access, a-ns, modified, m-ns, changed, c-ns)

stat-inode is fn (
  (bytes : List Int, id : Int, view : (Int, Int, Int, Int, Int, Int, Int, Int, Int)),
  (size : Int, incompatible : Int, readonly : Int, seed : Int)
) -> Optional (Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int))
  absent : Optional (Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int)) is None
  uid is (little (bytes, 2, 2)) + ((little (bytes, 120, 2)) * 65536)
  gid is (little (bytes, 24, 2)) + ((little (bytes, 122, 2)) * 65536)
  sectors is inode-sectors (bytes, (readonly, size, word (bytes, 32)))
  limit is time-boundary bytes
  first is access-and-modification (inode-time (bytes, (limit, 8, 140)), inode-time (bytes, (limit, 16, 136)))
  times is inode-times (first, inode-time (bytes, (limit, 12, 132)))
  (uid < 4294967295) and (gid < 4294967295)
    false then absent
    true then bind-stat ((id, view, (uid, gid, size, sectors)), times)

bind-stat is fn (
  (id : Int, view : (Int, Int, Int, Int, Int, Int, Int, Int, Int), storage : (Int, Int, Int, Int)), times : Optional (Int, Int, Int, Int, Int, Int)
) -> Optional (Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int))
  absent : Optional (Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int)) is None
  times
    None then absent
    Some stamps then Some (id, view, storage, stamps)

stat-table is fn (
  (region : (Int, Int, Int, Int, Int, Int), identity : (Int, Int, Int), slots : (Int, Int, Int), context : (Int, Int, Int, Int)),
  selection : (List Int, Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int))
) -> Optional (Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int))
  stat-inode (selection, context)

stat-record is fn (
  (table : InodeTable, number : Int, ticket : Int, seed : Int, bytes : List Int),
  (id : Int, view : (Int, Int, Int, Int, Int, Int, Int, Int, Int))
) -> Optional (Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int))
  absent : Optional (Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int)) is None
  table
    ReadyTable fields then stat-table (fields, (bytes, id, view))
    otherwise absent

stat-target is fn (
  (record : MemberRecord, inode : Inode, facts : (Int, Int, Int, Int, Int, Int)),
  selection : (Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int))
) -> Optional (Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int))
  stat-checked-inode (inode, selection)

stat-checked-inode is fn (
  inode : Inode, selection : (Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int))
) -> Optional (Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int))
  absent : Optional (Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int)) is None
  inode
    ChecksummedInode fields then stat-record (fields, selection)
    otherwise absent

# TK-DEC-561. A terminal mount has no relative component. Keep its
# identity separate from both a description and a named member.
root-stat-reply is fn (
  (owner : Int, view : (Int, Int, Int, Int, Int, Int, Int, Int, Int), storage : (Int, Int, Int, Int), times : (Int, Int, Int, Int, Int, Int))
) -> Optional ((Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int)), (Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int))
  Some ((owner, view), storage, times)

# TK-DEC-716. Only a selected volume can explain an index
# flag. A listing supplies no index format and stays plain.
directory-stat-flags? is fn (
  (length : Int, flags : Int), format : Optional (Int, Int, Int)
) -> Boolean
  format
    None then flags = 524288
    Some features then (flags = 524288) or (filesystems ext4-directory indexed-directory? (features, (length, flags)))

root-stat-fields is fn (
  (inode : Inode, mode : Int, links : Int, length : Int, sectors : Int, flags : Int, generation : Int),
  (selection : (Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int)), format : Optional (Int, Int, Int))
) -> Optional ((Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int)), (Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int))
  absent : Optional ((Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int)), (Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int)) is None
  directory-stat-flags? ((length, flags), format)
    false then absent
    true then root-stat-result (stat-checked-inode (inode, selection))

root-stat-result is fn (attributes : Optional (Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int))) -> Optional ((Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int)), (Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int))
  absent : Optional ((Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int)), (Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int)) is None
  attributes
    None then absent
    Some fields then root-stat-reply fields

root-stat-entry is fn (
  (observation : InodeMap, directory : Root), selection : (Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int))
) -> Optional ((Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int)), (Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int))
  absent : Optional ((Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int)), (Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int)) is None
  directory
    DirectoryRoot fields then root-stat-fields (fields, (selection, walk-format observation))
    otherwise absent

# TK-DEC-711. Select the same stable positive mount and exact
# root identity for either source. A missing view always fails.
root-stat-granted is fn (
  (view : Optional (Int, Int, Int, Int, Int, Int, Int, Int, Int), pending : Optional Int, stable : Boolean),
  (owner : Int, allowed : (Int, Int, Int, Int, Int, Int, Int, Int, Int))
) -> Optional (Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int))
  absent : Optional (Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int)) is None
  same is (owner > 0) and (pending = (Some owner))
  (stable and same) and (matching-view? (view, allowed))
    false then absent
    true then Some (owner, allowed)

root-stat-permission is fn (
  (view : Optional (Int, Int, Int, Int, Int, Int, Int, Int, Int), pending : Optional Int),
  (grant : Optional (Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int)), stable : Boolean)
) -> Optional (Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int))
  absent : Optional (Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int)) is None
  grant
    None then absent
    Some allowed then root-stat-granted ((view, pending, stable), allowed)

root-stat-selected is fn (
  entry : RootEntry, selection : (Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int))
) -> Optional ((Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int)), (Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int))
  absent : Optional ((Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int)), (Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int)) is None
  entry
    AllocatedDirectory fields then root-stat-entry (fields, selection)
    otherwise absent

pub mounted-root-stat is fn (
  (entry : RootEntry, pending : Optional Int),
  (grant : Optional (Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int)), stable : Boolean)
) -> Optional ((Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int)), (Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int))
  absent : Optional ((Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int)), (Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int)) is None
  root-stat-permission ((root-view entry, pending), (grant, stable))
    None then absent
    Some selection then root-stat-selected (entry, selection)

pub grouped-mounted-root-stat is fn (
  (scan : GroupScan, pending : Optional Int),
  (grant : Optional (Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int)), stable : Boolean)
) -> Optional ((Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int)), (Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int))
  absent : Optional ((Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int)), (Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int)) is None
  root-stat-permission ((grouped-root-view scan, pending), (grant, stable))
    None then absent
    Some selection then scanned-root-stat (scan, selection)

observed-scan-stat is fn (
  (primary : Primary, tickets : (Int, Int, Int, Int), directory : (Int, Int, Int, List Int), grant : (Int, Int, Int), ranges : List (Int, Int), rows : List (Int, List Int)),
  owner : Int
) -> Optional ((Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int)), (Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int))
  image is primary-directory-image (primary, (2, directory))
  directory-image-stat (image, (owner, walk-group-format primary))

scanned-root-stat is fn (
  scan : GroupScan, (owner : Int, allowed : (Int, Int, Int, Int, Int, Int, Int, Int, Int))
) -> Optional ((Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int)), (Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int))
  absent : Optional ((Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int)), (Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int)) is None
  scan
    InvalidGroups then absent
    GroupRows fields then observed-scan-stat (fields, owner)

file-stat is fn (
  (target : MemberTarget, id : Int, observed : (Int, Int, Int, Int, Int, Int, Int, Int, Int), allowed : (Int, Int, Int, Int, Int, Int, Int, Int, Int)),
  stable : Boolean
) -> Optional (Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int))
  absent : Optional (Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int)) is None
  stable and (granted-file? (target, (id, observed, allowed)))
    false then absent
    true then selected-stat (target, (id, observed))

selected-stat is fn (
  target : MemberTarget, selection : (Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int))
) -> Optional (Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int))
  absent : Optional (Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int)) is None
  target
    VerifiedTarget fields then stat-target (fields, selection)
    otherwise absent

pub open-stat is fn (
  result : MemberOpen, stable : Boolean
) -> Optional (Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int))
  absent : Optional (Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int)) is None
  result
    MemberFile fields then file-stat (fields, stable)
    otherwise absent

pub open-file-load is fn (
  (result : MemberOpen, request : Optional (Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int)),
  grant : (Int, Int, Int)
) -> FileLoad
  request
    None then NoFileLoad
    Some window then requested-open-load ((result, grant), window)

# TK-DEC-673. Choose the decoder from the retained inode. A bad
# index cannot become a hole. Keep the provider key across the walk.
schedule-member-window is fn (
  (storage : FileBlocks, limits : (Int, Int), bounds : (Int, Int, Int, Int), bytes : List Int, containing : (List Int, List (Int, Int)), tickets : List Int),
  (target : MemberTarget, offset : Int, amount : Int, grant : (Int, Int, Int, Optional (Int, Int, Int)))
) -> IndexLoad
  fields is (storage, limits, bounds, bytes, containing, tickets)
  selection is (target, offset, amount)
  (little (bytes, 6, 2)) = 0
    true then EndIndex (schedule-file (read-piece (first-piece (window-leaf fields, selection)), grant))
    false then schedule-index (index-file (fields, selection), grant)

prepare-member-load is fn (
  (target : MemberTarget, id : Int, offset : Int, amount : Int),
  (ticket : Int, stop : Int, space : Int)
) -> IndexLoad
  grant is (ticket, stop, space, Some (id, offset, amount))
  prepare-file (file-source target)
    NoWindow then EndIndex NoFileLoad
    PreparedWindow fields then schedule-member-window (fields, (target, offset, amount, grant))

admit-member-load is fn (
  (target : MemberTarget, id : Int, observed : (Int, Int, Int, Int, Int, Int, Int, Int, Int), allowed : (Int, Int, Int, Int, Int, Int, Int, Int, Int)),
  (owner : Int, view : (Int, Int, Int, Int, Int, Int, Int, Int, Int), offset : Int, amount : Int, ticket : Int, stop : Int, space : Int)
) -> IndexLoad
  matched is matches-open-window? ((id, observed, allowed), (owner, view))
  correct is (matching-view? (member-view target, view)) and (within-file? (view, (offset, amount)))
  grant is (ticket > 0) and ((ticket <= stop) and (space >= 0))
  matched and (correct and grant)
    false then EndIndex NoFileLoad
    true then prepare-member-load ((target, id, offset, amount), (ticket, stop, space))

requested-member-load is fn (
  (result : MemberOpen, ticket : Int, stop : Int, space : Int),
  (owner : Int, view : (Int, Int, Int, Int, Int, Int, Int, Int, Int), offset : Int, amount : Int)
) -> IndexLoad
  result
    MemberFile fields then admit-member-load (fields, (owner, view, offset, amount, ticket, stop, space))
    otherwise EndIndex NoFileLoad

pub open-member-load is fn (
  (result : MemberOpen, request : Optional (Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int)),
  (ticket : Int, stop : Int, space : Int)
) -> IndexLoad
  request
    None then EndIndex NoFileLoad
    Some window then requested-member-load ((result, ticket, stop, space), window)

# TK-DEC-550. Only the VFS selects the start and length of a new
# request. The final collection retains the backing and ticket bounds.
collected-owner is fn ((id : Int, offset : Int, amount : Int)) -> Int
  id

# TK-DEC-674. The grant's lower bound excludes all earlier windows.
# Recover the independent lookup exclusions for the new cursor.
local-file-tickets is fn (
  (layout : RootLayout, containing : (List Int, List (Int, Int)), tickets : List Int)
) -> List Int
  tickets

# TK-DEC-691. The original slot and bitmap tickets still belong
# to the retained member after a grouped read completes.
grouped-file-tickets is fn (
  (checked : ScannedVolume, tickets : List Int, length : Int, flags : Int, initial : Int, bytes : List Int)
) -> Optional List Int
  absent : Optional List Int is None
  checked
    NoVolume then absent
    CompleteVolume fields then Some tickets

# TK-DEC-700. Both a new storage grant and a read from a retained
# map must exclude the same original search, including the slot.
file-search-tickets is fn (source : FileSource) -> Optional List Int
  absent : Optional List Int is None
  source
    NoFileSource then absent
    FileOrigin fields then Some (local-file-tickets fields)
    GroupedFile fields then grouped-file-tickets fields

resume-member-map is fn (
  history : Optional List Int,
  (target : MemberTarget, retained : FileMap, offset : Int, amount : Int, grant : (Int, Int, Int, Optional (Int, Int, Int)))
) -> FileLoad
  history
    None then NoFileLoad
    Some tickets then schedule-file (begin-file (target, tickets, offset, amount, retained), grant)

restart-member-map is fn (
  (target : MemberTarget, retained : FileMap),
  (view : (Int, Int, Int, Int, Int, Int, Int, Int, Int), offset : Int, amount : Int, grant : (Int, Int, Int, Optional (Int, Int, Int)))
) -> FileLoad
  (matching-view? (member-view target, view)) and (within-file? (view, (offset, amount)))
    false then NoFileLoad
    true then resume-member-map (file-search-tickets (file-source target), (target, retained, offset, amount, grant))

# TK-DEC-675. Resolve the map without requesting any file bytes.
# The same tree traversal checks all metadata before a seek or read.
decode-open-map is fn (
  (storage : FileBlocks, limits : (Int, Int), bounds : (Int, Int, Int, Int), bytes : List Int, containing : (List Int, List (Int, Int)), tickets : List Int),
  (target : MemberTarget, id : Int)
) -> IndexedFile
  source is IndexOrigin (target, MapDescription id, storage, bounds)
  (little (bytes, 6, 2)) = 0
    true then finish-leaf-map ((target, id, storage, bounds), member-extents ((limits, bytes), containing))
    false then index-directory ((source, tickets, storage, bytes), (limits, containing))

finish-leaf-map is fn (
  (target : MemberTarget, id : Int, storage : FileBlocks, bounds : (Int, Int, Int, Int)),
  supplied : Optional List (Int, Int, Int)
) -> IndexedFile
  supplied
    None then InvalidIndexedFile
    Some runs then IndexedMember (target, storage, bounds, IndexMapped (runs, id))

check-map-geometry is fn (
  (storage : FileBlocks, limits : (Int, Int), bounds : (Int, Int, Int, Int), bytes : List Int, containing : (List Int, List (Int, Int)), tickets : List Int),
  (target : MemberTarget, id : Int)
) -> IndexedFile
  filesystems ext4-extents file-bounds? bounds
    false then InvalidIndexedFile
    true then decode-open-map ((storage, limits, bounds, bytes, containing, tickets), (target, id))

member-map-source is fn (
  window : FileWindow, (target : MemberTarget, id : Int)
) -> IndexedFile
  window
    NoWindow then InvalidIndexedFile
    PreparedWindow fields then check-map-geometry (fields, (target, id))

granted-open-map is fn (
  (target : MemberTarget, id : Int, observed : (Int, Int, Int, Int, Int, Int, Int, Int, Int), allowed : (Int, Int, Int, Int, Int, Int, Int, Int, Int)),
  (ticket : Int, stop : Int, space : Int)
) -> IndexLoad
  origin : Optional (Int, Int, Int) is None
  valid is (ticket > 0) and ((ticket <= stop) and (space >= 0))
  valid and (granted-file? (target, (id, observed, allowed)))
    false then EndIndex NoFileLoad
    true then schedule-index (member-map-source (prepare-file (file-source target), (target, id)), (ticket, stop, space, origin))

pub open-member-map is fn (result : MemberOpen, grant : (Int, Int, Int)) -> IndexLoad
  result
    MemberFile fields then granted-open-map (fields, grant)
    otherwise EndIndex NoFileLoad

collected-map is fn (
  (target : MemberTarget, retained : FileMap, ticket : Int, stop : Int, space : Int, key : (Int, Int, Int), receipt : Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, List Int))
) -> IndexLoad
  MappedOpen (target, retained, collected-owner key, ticket, stop, space)

pub file-collection-map is fn (collection : FileCollection) -> IndexLoad
  collection
    FinalCollection fields then collected-map fields
    otherwise EndIndex NoFileLoad

mapped-ranges is fn (
  (storage : FileBlocks, bounds : (Int, Int, Int, Int), runs : List (Int, Int, Int))
) -> Optional List (Int, Int)
  filesystems ext4-extents retained-data (bounds, runs)

project-data is fn (
  (id : Int, retained : FileMap), view : (Int, Int, Int, Int, Int, Int, Int, Int, Int)
) -> Optional (Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int), List (Int, Int))
  retained
    RetainedMap fields then bind-data ((id, view), mapped-ranges fields)

mapped-data is fn (
  (target : MemberTarget, retained : FileMap, id : Int, ticket : Int, stop : Int, space : Int)
) -> Optional (Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int), List (Int, Int))
  absent : Optional (Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int), List (Int, Int)) is None
  member-view target
    None then absent
    Some view then project-data ((id, retained), view)

pub mapped-data-ranges is fn (
  load : IndexLoad, cache-clear : Boolean
) -> Optional (Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int), List (Int, Int))
  absent : Optional (Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int), List (Int, Int)) is None
  cache-clear
    false then absent
    true then available-map-data load

available-map-data is fn (load : IndexLoad) -> Optional (Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int), List (Int, Int))
  absent : Optional (Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int), List (Int, Int)) is None
  load
    MappedOpen fields then mapped-data fields
    otherwise absent

next-open-window is fn (
  (target : MemberTarget, retained : FileMap, id : Int, ticket : Int, stop : Int, space : Int),
  (owner : Int, view : (Int, Int, Int, Int, Int, Int, Int, Int, Int), offset : Int, amount : Int)
) -> FileLoad
  same is (id > 0) and (id = owner)
  valid is (ticket > 0) and ((ticket <= stop) and (space >= 0))
  same and valid
    false then NoFileLoad
    true then restart-member-map ((target, retained), (view, offset, amount, (ticket, stop, space, Some (id, offset, amount))))

requested-mapped-load is fn (
  load : IndexLoad,
  window : (Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int)
) -> FileLoad
  load
    MappedOpen fields then next-open-window (fields, window)
    otherwise NoFileLoad

pub mapped-file-load is fn (
  load : IndexLoad,
  request : Optional (Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int)
) -> FileLoad
  request
    None then NoFileLoad
    Some window then requested-mapped-load (load, window)

# A confirmed read already carries the complete map. Reuse the
# mapped-window checks without constructing an index request.
collected-window is fn (
  (target : MemberTarget, retained : FileMap, ticket : Int, stop : Int, space : Int, key : (Int, Int, Int), receipt : Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, List Int)),
  request : Optional (Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int)
) -> FileLoad
  request
    None then NoFileLoad
    Some window then next-open-window ((target, retained, collected-owner key, ticket, stop, space), window)

pub file-collection-next is fn (
  collection : FileCollection,
  request : Optional (Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int)
) -> FileLoad
  collection
    FinalCollection fields then collected-window (fields, request)
    otherwise NoFileLoad

# TK-DEC-502. One expansion consumes one allowance. The caller must
# obtain a fresh decision for the member selected by the new search.
open-link is fn (
  (target : MemberTarget, allowed : (Int, Int, Int, Int, Int, Int, Int, Int, Int),
   expected : (Int, Optional List Int, Int, Boolean, Boolean, Boolean, Int), tail : List Int),
  link : MemberLink
) -> MemberOpen
  link
    NoMemberLink then NoMemberOpen
    ShortLink fields then link-intent ((target, allowed, expected, tail), fields)

link-intent is fn (
  (target : MemberTarget, allowed : (Int, Int, Int, Int, Int, Int, Int, Int, Int),
   expected : (Int, Optional List Int, Int, Boolean, Boolean, Boolean, Int), tail : List Int),
  (suffix : List Int, version : (Int, Int, Int, Int, Int, Int, Int, Int, Int), text : List Int)
) -> MemberOpen
  version = allowed
    false then NoMemberOpen
    true then link-choice ((target, text, tail), expected)

link-choice is fn (
  (target : MemberTarget, text : List Int, tail : List Int),
  (owner : Int, path : Optional List Int, id : Int, write : Boolean, required : Boolean, follow : Boolean, remaining : Int)
) -> MemberOpen
  prior is (owner, path, id, write, required, follow, remaining)
  follow or (not (empty? tail))
    false then refuse-final required
    true then expand-link ((target, remaining), Followed (prior, text, tail))

refuse-final is fn (required : Boolean) -> MemberOpen
  required
    true then MemberNotDirectory
    false then MemberLinkLimit

expand-link is fn ((target : MemberTarget, remaining : Int), step : LinkStep) -> MemberOpen
  remaining = 0
    true then MemberLinkLimit
    false then expand-target (target, step)

# TK-DEC-565. Both operations restart at the containing directory
# and keep the link inode ticket. Their requests remain distinct.
LinkOrigin is Union
  NoLinkOrigin
  LinkParent : (WalkEntry, List Int)

expand-target is fn (target : MemberTarget, step : LinkStep) -> MemberOpen
  link-origin target
    NoLinkOrigin then NoMemberOpen
    LinkParent parent then restart-search (parent, step)

link-origin is fn (target : MemberTarget) -> LinkOrigin
  target
    VerifiedTarget fields then link-lookup fields
    otherwise NoLinkOrigin

link-lookup is fn (
  (record : MemberRecord, inode : Inode, facts : (Int, Int, Int, Int, Int, Int))
) -> LinkOrigin
  stored-lookup record
    SelectedMember fields then link-history (fields, inode)
    otherwise NoLinkOrigin

link-history is fn (
  (entry : WalkEntry, tickets : List Int, name : List Int, number : Int, hint : Int),
  inode : Inode
) -> LinkOrigin
  inode
    ChecksummedInode fields then link-ticket (fields, (entry, tickets, number))
    otherwise NoLinkOrigin

link-ticket is fn (
  (table : InodeTable, number : Int, ticket : Int, seed : Int, bytes : List Int),
  (entry : WalkEntry, tickets : List Int, expected : Int)
) -> LinkOrigin
  (number = expected) and (not (tickets contains-entry ticket))
    false then NoLinkOrigin
    true then LinkParent (entry, tickets append ticket)

restart-search is fn ((entry : WalkEntry, tickets : List Int), step : LinkStep) -> MemberOpen
  step
    Followed fields then restart-kind ((entry, tickets), fields)

restart-kind is fn (
  (entry : WalkEntry, tickets : List Int),
  (prior : (Int, Optional List Int, Int, Boolean, Boolean, Boolean, Int), text : List Int, tail : List Int)
) -> MemberOpen
  text
    Empty then NoMemberOpen
    Entry (first, rest) then restart-at ((entry, tickets, first), (prior, text, tail))

restart-at is fn (
  (entry : WalkEntry, tickets : List Int, first : Int),
  (prior : (Int, Optional List Int, Int, Boolean, Boolean, Boolean, Int), text : List Int, tail : List Int)
) -> MemberOpen
  first = 47
    true then MemberAbsolute (tickets, Followed (prior, text, tail))
    false then restart-relative (entry, (tickets, prior, text, tail))

# TK-DEC-706. Restart in the containing directory. The link's
# allocation map belongs to that member only. A grouped replacement
# must select its own bitmap, even in the same inode group.
restart-group-rows is fn (
  (primary : Primary, tickets : (Int, Int, Int, Int), directory : (Int, Int, Int, List Int), grant : (Int, Int, Int), ranges : List (Int, Int), rows : List (Int, List Int)),
  (path : (Int, Int, List Int, List (Int, Int), List Int), query : WalkQuery)
) -> WalkStart
  group-start ((primary, tickets, directory, grant, path, rows), query)

restart-group is fn ((saved : WalkGroups, observation : WalkMap), query : WalkQuery) -> WalkStart
  walk-scan saved
    InvalidGroups then NoWalkStart
    GroupRows fields then restart-group-rows (fields, (group-path saved, query))

restart-local is fn (
  (observation : WalkMap, directory : Root, path : (Int, Int, List Int, List (Int, Int), List Int), previous : WalkQuery),
  query : WalkQuery
) -> WalkStart
  walk-origin ((walk-map observation, directory), query-name query)
    None then NoWalkStart
    Some size then ReadyDirectory (DirectoryAt (observation, directory, path, query), size)

restart-directory is fn (entry : WalkEntry, query : WalkQuery) -> WalkStart
  entry
    DirectoryAt fields then restart-local (fields, query)
    GroupedMember fields then restart-group (fields, query)
    GroupedDirectory scan then NoWalkStart

restart-relative is fn (
  entry : WalkEntry,
  (tickets : List Int, prior : (Int, Optional List Int, Int, Boolean, Boolean, Boolean, Int), text : List Int, tail : List Int)
) -> MemberOpen
  replacement is (directory-prefix (entry-path entry)) concat text
  request is redirect-to (prior, replacement concat tail)
  step is Followed (prior, replacement, tail)
  filesystems ext4-directory relative-name text
    None then NoMemberOpen
    Some name then restart-name (restart-directory (entry, OpeningName (name, request)), (tickets, request, step))

redirect-to is fn (
  (owner : Int, path : Optional List Int, id : Int, write : Boolean, required : Boolean, follow : Boolean, remaining : Int),
  suffix : List Int
) -> (Int, Optional List Int, Int, Boolean, Boolean, Boolean, Int)
  (owner, Some suffix, id, false, required, follow, remaining - 1)

restart-name is fn (
  start : WalkStart, (tickets : List Int, request : (Int, Optional List Int, Int, Boolean, Boolean, Boolean, Int), step : LinkStep)
) -> MemberOpen
  start
    NoWalkStart then NoMemberOpen
    ReadyDirectory origin then redirect-directory (origin, (tickets, request, step))

redirect-directory is fn (
  (entry : WalkEntry, size : Int), (tickets : List Int, request : (Int, Optional List Int, Int, Boolean, Boolean, Boolean, Int), step : LinkStep)
) -> MemberOpen
  MemberRedirect (entry, size, tickets, request, step)

# Resolve the first block only when the caller resumes the search.
redirect-walk is fn (
  (entry : WalkEntry, size : Int, tickets : List Int, request : (Int, Optional List Int, Int, Boolean, Boolean, Boolean, Int), step : LinkStep)
) -> RootWalk
  first-block ((entry, size), tickets)

pub open-search is fn (result : MemberOpen) -> RootWalk
  result
    MemberRedirect fields then redirect-walk fields
    otherwise UnavailableWalk

redirect-request is fn (
  (entry : WalkEntry, size : Int, tickets : List Int, request : (Int, Optional List Int, Int, Boolean, Boolean, Boolean, Int), step : LinkStep)
) -> Optional (Int, Optional List Int, Int, Boolean, Boolean, Boolean, Int)
  Some request

pub open-redirect is fn (result : MemberOpen) -> Optional (Int, Optional List Int, Int, Boolean, Boolean, Boolean, Int)
  absent : Optional (Int, Optional List Int, Int, Boolean, Boolean, Boolean, Int) is None
  result
    MemberRedirect fields then redirect-request fields
    otherwise absent

# TK-DEC-544. Read the opening request from the checked selection.
# The access decision never supplies the request it is checked against.
selected-opening is fn (
  name : List Int, (searched : List Int, request : (Int, Optional List Int, Int, Boolean, Boolean, Boolean, Int))
) -> Optional (Int, Optional List Int, Int, Boolean, Boolean, Boolean, Int)
  absent : Optional (Int, Optional List Int, Int, Boolean, Boolean, Boolean, Int) is None
  name = searched
    true then Some request
    false then absent

member-opening is fn (
  (entry : WalkEntry, tickets : List Int, name : List Int, number : Int, hint : Int)
) -> Optional (Int, Optional List Int, Int, Boolean, Boolean, Boolean, Int)
  absent : Optional (Int, Optional List Int, Int, Boolean, Boolean, Boolean, Int) is None
  entry-query entry
    OpeningName fields then selected-opening (name, fields)
    otherwise absent

target-opening is fn (
  (record : MemberRecord, inode : Inode, facts : (Int, Int, Int, Int, Int, Int))
) -> Optional (Int, Optional List Int, Int, Boolean, Boolean, Boolean, Int)
  absent : Optional (Int, Optional List Int, Int, Boolean, Boolean, Boolean, Int) is None
  stored-lookup record
    SelectedMember fields then member-opening fields
    otherwise absent

target-delegation is fn (target : MemberTarget) -> Optional (Int, Optional List Int, Int, Boolean, Boolean, Boolean, Int)
  absent : Optional (Int, Optional List Int, Int, Boolean, Boolean, Boolean, Int) is None
  target
    VerifiedTarget fields then target-opening fields
    otherwise absent

pub component-delegation is fn (load : ComponentLoad) -> Optional (Int, Optional List Int, Int, Boolean, Boolean, Boolean, Int)
  target-delegation (component-target load)

pub component-open is fn (
  load : ComponentLoad,
  grant : Optional ((Int, Optional List Int, Int, Boolean, Boolean, Boolean, Int), (Int, Int, Int, Int, Int, Int, Int, Int, Int))
) -> MemberOpen
  target is component-target load
  member-open (target, (target-delegation target, grant))

# TK-DEC-731. Keep the unspent part of this lookup's range beside
# its regular file. Only a granted file can start a provider read.
pub ComponentFile is Union
  NoComponentFile
  OpenedComponent : (MemberOpen, (Int, Int, Int))

file-with-tail is fn (
  opening : MemberOpen, (inode : Inode, facts : (Int, Int, Int, Int, Int, Int), remaining : (Int, Int, Int))
) -> ComponentFile
  opening
    MemberFile fields then OpenedComponent (opening, remaining)
    otherwise NoComponentFile

completed-file is fn ((walk : RootWalk, action : ComponentAction), opening : MemberOpen) -> ComponentFile
  action
    LoadedComponent fields then file-with-tail (opening, fields)
    otherwise NoComponentFile

pub component-file is fn (
  load : ComponentLoad,
  grant : Optional ((Int, Optional List Int, Int, Boolean, Boolean, Boolean, Int), (Int, Int, Int, Int, Int, Int, Int, Int, Int))
) -> ComponentFile
  load
    TrackedComponent data then completed-file (data, component-open (load, grant))
    otherwise NoComponentFile

retained-opening is fn ((opening : MemberOpen, remaining : (Int, Int, Int))) -> MemberOpen
  opening

pub component-file-open is fn (file : ComponentFile) -> MemberOpen
  file
    NoComponentFile then NoMemberOpen
    OpenedComponent data then retained-opening data

first-member-load is fn (
  (opening : MemberOpen, remaining : (Int, Int, Int)),
  request : Optional (Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int)
) -> IndexLoad
  open-member-load ((opening, request), remaining)

pub component-file-load is fn (
  file : ComponentFile, request : Optional (Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int)
) -> IndexLoad
  file
    NoComponentFile then EndIndex NoFileLoad
    OpenedComponent data then first-member-load (data, request)

# TK-DEC-823. Keep the issuing selection with the file, without
# retaining a second spendable copy of the mount's successor.
pub RootFile is Union
  NoRootFile
  GrantedRootFile : ((Int, ((Int, Int, Int, Int, Int, Int), Int, Int, Int)), ComponentFile)

retain-root-file is fn (
  file : ComponentFile, owner : (Int, ((Int, Int, Int, Int, Int, Int), Int, Int, Int))
) -> RootFile
  file
    NoComponentFile then NoRootFile
    OpenedComponent fields then GrantedRootFile (owner, file)

pub root-issue-file is fn (
  (issue : RootIssue, mount : Int, source : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int)),
  grant : Optional ((Int, Optional List Int, Int, Boolean, Boolean, Boolean, Int), (Int, Int, Int, Int, Int, Int, Int, Int, Int))
) -> RootFile
  result is root-issue-result (issue, (mount, source))
  source
    None then NoRootFile
    Some selection then retain-root-file (component-file (result, grant), (mount, selection))

file-mount? is fn (
  owner : (Int, ((Int, Int, Int, Int, Int, Int), Int, Int, Int)),
  (mount : Int, source : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int))
) -> Boolean
  source
    None then false
    Some selection then owner = (mount, selection)

granted-opening is fn (
  (owner : (Int, ((Int, Int, Int, Int, Int, Int), Int, Int, Int)), file : ComponentFile),
  current : (Int, Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int))
) -> MemberOpen
  file-mount? (owner, current)
    false then NoMemberOpen
    true then component-file-open file

root-file-opening is fn (
  file : RootFile, current : (Int, Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int))
) -> MemberOpen
  file
    NoRootFile then NoMemberOpen
    GrantedRootFile fields then granted-opening (fields, current)

pub root-file-backing is fn (
  file : RootFile, current : (Int, Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int))
) -> Optional (Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int, Int, Int, Int))
  open-backing (root-file-opening (file, current))

pub root-file-outcome is fn (
  (file : RootFile, current : (Int, Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int))), errors : (Int, Int)
) -> Record (copy-error : Optional Int, no-slot : Boolean, lookup-error : Optional Int, selected : Optional Int)
  open-outcome (root-file-opening (file, current), errors)

pub RootRead is Union
  NoRootRead
  ReadingRootFile : ((Int, ((Int, Int, Int, Int, Int, Int), Int, Int, Int)), IndexLoad)

read-granted-file is fn (
  (owner : (Int, ((Int, Int, Int, Int, Int, Int), Int, Int, Int)), file : ComponentFile),
  (current : (Int, Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int)),
    request : Optional (Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int))
) -> RootRead
  file-mount? (owner, current)
    false then NoRootRead
    true then ReadingRootFile (owner, component-file-load (file, request))

pub root-file-read is fn (
  (file : RootFile, current : (Int, Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int))),
  request : Optional (Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int)
) -> RootRead
  file
    NoRootFile then NoRootRead
    GrantedRootFile fields then read-granted-file (fields, (current, request))

bound-read is fn (
  (owner : (Int, ((Int, Int, Int, Int, Int, Int), Int, Int, Int)), load : IndexLoad),
  current : (Int, Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int))
) -> IndexLoad
  file-mount? (owner, current)
    false then EndIndex NoFileLoad
    true then load

current-read is fn (
  read : RootRead, current : (Int, Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int))
) -> IndexLoad
  read
    NoRootRead then EndIndex NoFileLoad
    ReadingRootFile fields then bound-read (fields, current)

pub root-read-request is fn (
  read : RootRead, current : (Int, Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int))
) -> Optional ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int))
  load is current-read (read, current)
  load
    PendingIndex fields then index-load-request load
    otherwise file-load-request (index-load-file load)

pub root-read-phase is fn (
  read : RootRead, current : (Int, Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int))
) -> FileLoadPhase
  load is current-read (read, current)
  load
    PendingIndex fields then FileLoadWaiting
    otherwise file-load-phase (index-load-file load)

pub root-read-piece is fn (
  read : RootRead, current : (Int, Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int))
) -> Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, List Int)
  file-load-piece (index-load-file (current-read (read, current)))

cancel-root-load is fn (load : IndexLoad) -> IndexLoad
  load
    EndIndex file then EndIndex (cancel-file-load file)
    otherwise cancel-index-load load

cancel-bound-read is fn (
  (owner : (Int, ((Int, Int, Int, Int, Int, Int), Int, Int, Int)), load : IndexLoad)
) -> RootRead
  ReadingRootFile (owner, cancel-root-load load)

pub cancel-root-read is fn (read : RootRead) -> RootRead
  read
    NoRootRead then read
    ReadingRootFile fields then cancel-bound-read fields

# TK-DEC-844. Recheck ownership without submitting a storage report.
# An offer to the VFS has no pending storage request.
recheck-bound-read is fn (
  (owner : (Int, ((Int, Int, Int, Int, Int, Int), Int, Int, Int)), load : IndexLoad),
  current : (Int, Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int))
) -> RootRead
  file-mount? (owner, current)
    false then cancel-bound-read (owner, load)
    true then ReadingRootFile (owner, load)

pub root-read-recheck is fn (
  read : RootRead, current : (Int, Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int))
) -> RootRead
  read
    NoRootRead then read
    ReadingRootFile fields then recheck-bound-read (fields, current)

advance-root-load is fn (
  load : IndexLoad,
  report : Record (waiting : Boolean, delivered : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, List Int))
) -> IndexLoad
  load
    EndIndex file then EndIndex (file-load-return (file, report))
    otherwise index-load-return (load, report)

bound-read-report is fn (
  (owner : (Int, ((Int, Int, Int, Int, Int, Int), Int, Int, Int)), load : IndexLoad),
  (current : (Int, Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int)),
    report : Record (waiting : Boolean, delivered : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, List Int)))
) -> RootRead
  file-mount? (owner, current)
    false then cancel-bound-read (owner, load)
    true then ReadingRootFile (owner, advance-root-load (load, report))

pub root-read-return is fn (
  (read : RootRead, current : (Int, Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int))),
  report : Record (waiting : Boolean, delivered : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, List Int))
) -> RootRead
  read
    NoRootRead then read
    ReadingRootFile fields then bound-read-report (fields, (current, report))

# TK-DEC-824. Check the assignment on both sides of VFS collection.
# Neither the continuation nor the retained map escapes this binding.
pub RootCollection is Union
  NoRootCollection
  UncollectedRootFile : RootRead
  CollectedRootFile : ((Int, ((Int, Int, Int, Int, Int, Int), Int, Int, Int)), FileCollection)

# TK-DEC-856. Keep even a pending index walk. Projecting it to a
# FileLoad before the last index block would discard its cursor.
pub root-retain-read is fn (read : RootRead) -> RootCollection
  read
    NoRootRead then NoRootCollection
    ReadingRootFile fields then UncollectedRootFile read

# TK-DEC-845. A staged offer retains the checked cursor and mount.
# It has neither a receipt nor the map for a subsequent window.
stage-root-offer is fn (
  (owner : (Int, ((Int, Int, Int, Int, Int, Int), Int, Int, Int)), load : IndexLoad),
  current : (Int, Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int))
) -> RootCollection
  selected is bound-read ((owner, load), current)
  file is index-load-file selected
  file-load-piece file
    None then NoRootCollection
    Some piece then CollectedRootFile (owner, unconfirmed-file file)

pub root-read-offer is fn (
  read : RootRead, current : (Int, Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int))
) -> RootCollection
  read
    NoRootRead then NoRootCollection
    ReadingRootFile fields then stage-root-offer (fields, current)

collect-bound-read is fn (
  (owner : (Int, ((Int, Int, Int, Int, Int, Int), Int, Int, Int)), load : IndexLoad),
  (current : (Int, Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int)),
    report : (Optional (Int, Int, Int), Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, List Int), Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int)))
) -> RootCollection
  file-mount? (owner, current)
    false then CollectedRootFile (owner, unconfirmed-file (index-load-file (cancel-root-load load)))
    true then CollectedRootFile (owner, file-load-collect (index-load-file load, report))

pub root-read-collect is fn (
  (read : RootRead, current : (Int, Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int))),
  report : (Optional (Int, Int, Int), Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, List Int), Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int))
) -> RootCollection
  read
    NoRootRead then NoRootCollection
    ReadingRootFile fields then collect-bound-read (fields, (current, report))

bound-collection is fn (
  (owner : (Int, ((Int, Int, Int, Int, Int, Int), Int, Int, Int)), collection : FileCollection),
  current : (Int, Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int))
) -> FileCollection
  file-mount? (owner, current)
    false then unconfirmed-file NoFileLoad
    true then collection

pub root-collection-reply is fn (
  collection : RootCollection, current : (Int, Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int))
) -> (Optional (Int, Int, Int), Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, List Int), Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int))
  collection
    CollectedRootFile fields then file-collection-reply (bound-collection (fields, current))
    otherwise file-collection-reply (unconfirmed-file NoFileLoad)

resume-bound-read is fn (
  (owner : (Int, ((Int, Int, Int, Int, Int, Int), Int, Int, Int)), collection : FileCollection),
  current : (Int, Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int))
) -> RootRead
  file-mount? (owner, current)
    false then NoRootRead
    true then ReadingRootFile (owner, EndIndex (file-collected-load collection))

pub root-collection-read is fn (
  collection : RootCollection, current : (Int, Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int))
) -> RootRead
  collection
    NoRootCollection then NoRootRead
    UncollectedRootFile read then root-read-recheck (read, current)
    CollectedRootFile fields then resume-bound-read (fields, current)

pub root-collection-request is fn (
  collection : RootCollection, current : (Int, Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int))
) -> Optional ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int))
  root-read-request (root-collection-read (collection, current), current)

# Never submit a late storage report as a response to a VFS offer.
# A lost assignment must still retire the prior reader or receipt.
keep-confirmation is fn (collection : RootCollection, checked : RootRead) -> RootCollection
  checked
    NoRootRead then NoRootCollection
    ReadingRootFile fields then collection

idle-collection is fn (collection : RootCollection, checked : RootRead) -> RootCollection
  collection
    CollectedRootFile fields then keep-confirmation (collection, checked)
    otherwise root-retain-read checked

pub root-collection-return is fn (
  (collection : RootCollection, current : (Int, Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int))),
  report : Record (waiting : Boolean, delivered : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, List Int))
) -> RootCollection
  read is root-collection-read (collection, current)
  root-read-request (read, current)
    None then idle-collection (collection, read)
    Some request then root-retain-read (root-read-return ((read, current), report))

# TK-DEC-825. Count the whole next window before spending any of
# the file's tail. The mount may still own other lookup tickets.
selection-region is fn (
  (region : (Int, Int, Int, Int, Int, Int), start : Int, stop : Int, space : Int)
) -> (Int, Int, Int, Int, Int, Int)
  region

file-region is fn (
  (mount : Int, selection : ((Int, Int, Int, Int, Int, Int), Int, Int, Int))
) -> (Int, Int, Int, Int, Int, Int)
  selection-region selection

bound-window-budget is fn (
  (owner : (Int, ((Int, Int, Int, Int, Int, Int), Int, Int, Int)), collection : FileCollection),
  (current : (Int, Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int)),
    request : Optional (Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int))
) -> Optional (Int, Int, Int, Int, Int)
  active is bound-collection ((owner, collection), current)
  mapped-file-budget (file-collection-map active, (Some (file-region owner), request))

pub root-collection-budget is fn (
  (collection : RootCollection, current : (Int, Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int))),
  request : Optional (Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int)
) -> Optional (Int, Int, Int, Int, Int)
  absent : Optional (Int, Int, Int, Int, Int) is None
  collection
    CollectedRootFile fields then bound-window-budget (fields, (current, request))
    otherwise absent

funded-window? is fn ((id : Int, next : Int, stop : Int, space : Int, count : Int)) -> Boolean
  count <= (stop - next)

can-fund-window? is fn (budget : Optional (Int, Int, Int, Int, Int)) -> Boolean
  budget
    None then false
    Some fields then funded-window? fields

next-bound-read is fn (
  (owner : (Int, ((Int, Int, Int, Int, Int, Int), Int, Int, Int)), collection : FileCollection),
  (current : (Int, Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int)),
    request : Optional (Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int))
) -> RootRead
  can-fund-window? (bound-window-budget ((owner, collection), (current, request)))
    false then NoRootRead
    true then ReadingRootFile (owner, EndIndex (file-collection-next (collection, request)))

pub root-collection-next is fn (
  (collection : RootCollection, current : (Int, Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int))),
  request : Optional (Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int)
) -> RootRead
  collection
    CollectedRootFile fields then next-bound-read (fields, (current, request))
    otherwise NoRootRead

next-component-load is fn (
  next : RootWalk, (inode : Inode, facts : (Int, Int, Int, Int, Int, Int), remaining : (Int, Int, Int))
) -> ComponentLoad
  component-load (next, remaining)

continue-component is fn ((walk : RootWalk, action : ComponentAction), next : RootWalk) -> ComponentLoad
  action
    LoadedComponent fields then next-component-load (next, fields)
    otherwise UnusableComponent

resume-component is fn (load : ComponentLoad, next : RootWalk) -> ComponentLoad
  load
    TrackedComponent fields then continue-component (fields, next)
    otherwise UnusableComponent

# TK-DEC-558. Keep metadata requests separate from opens. The
# directory owner grants a traversal, never a descriptor proposal.
stat-next is fn (tail : Optional List Int) -> Optional List Int
  absent : Optional List Int is None
  tail
    None then absent
    Some bytes then filesystems ext4-directory next-name bytes

stat-start is fn (
  (entry : RootEntry, expected : (Int, List Int, Boolean, Int)), name : Optional List Int
) -> RootWalk
  name
    None then UnavailableWalk
    Some component then query-root (entry, StatName (component, expected))

permitted-stat-component is fn (
  (view : Optional (Int, Int, Int, Int, Int, Int, Int, Int, Int), request : Optional (Int, List Int, Boolean, Int)),
  (expected : (Int, List Int, Boolean, Int), allowed : (Int, Int, Int, Int, Int, Int, Int, Int, Int))
) -> Optional List Int
  absent : Optional List Int is None
  empty : List Int is Empty
  matching-view? (view, allowed)
    false then absent
    true then stat-next (filesystems ext4-directory stat-tail ((empty, request), expected))

stat-granted-root is fn (
  (entry : RootEntry, request : Optional (Int, List Int, Boolean, Int)),
  (expected : (Int, List Int, Boolean, Int), allowed : (Int, Int, Int, Int, Int, Int, Int, Int, Int))
) -> RootWalk
  name is permitted-stat-component ((root-view entry, request), (expected, allowed))
  stat-start ((entry, expected), name)

pub stat-root is fn (
  entry : RootEntry,
  (request : Optional (Int, List Int, Boolean, Int),
   grant : Optional ((Int, List Int, Boolean, Int), (Int, Int, Int, Int, Int, Int, Int, Int, Int)))
) -> RootWalk
  grant
    None then UnavailableWalk
    Some permission then stat-granted-root ((entry, request), permission)

# TK-DEC-699. Bind the same metadata decision to the completed
# group scan. Keep the query until the member or miss is known.
stat-granted-group is fn (
  (scan : GroupScan, request : Optional (Int, List Int, Boolean, Int)),
  (expected : (Int, List Int, Boolean, Int), allowed : (Int, Int, Int, Int, Int, Int, Int, Int, Int))
) -> RootWalk
  name is permitted-stat-component ((grouped-root-view scan, request), (expected, allowed))
  name
    None then UnavailableWalk
    Some component then grouped-query (scan, StatName (component, expected))

pub grouped-root-stat is fn (
  scan : GroupScan,
  (request : Optional (Int, List Int, Boolean, Int),
   grant : Optional ((Int, List Int, Boolean, Int), (Int, Int, Int, Int, Int, Int, Int, Int, Int)))
) -> RootWalk
  grant
    None then UnavailableWalk
    Some permission then stat-granted-group ((scan, request), permission)

# TK-DEC-730. A metadata search consumes its own prefix of the
# same mount supply. It carries no descriptor proposal.
session-stat is fn (
  (mount : Int, region : (Int, Int, Int, Int, Int, Int), scan : GroupScan, grant : (Int, Int, Int, Int)),
  (first : Int, end : Int, request : (Int, List Int, Boolean, Int),
   permission : Optional ((Int, List Int, Boolean, Int), (Int, Int, Int, Int, Int, Int, Int, Int, Int)))
) -> RootIssue
  walk is grouped-root-stat (scan, (Some request, permission))
  issue-prefix ((mount, region, scan, walk, first, end), grant)

stat-on-mount is fn (
  (state : RootSession, source : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int), first : Int, end : Int,
   permission : Optional ((Int, List Int, Boolean, Int), (Int, Int, Int, Int, Int, Int, Int, Int, Int))),
  (mount : Int, path : List Int, follow : Boolean, links : Int)
) -> RootIssue
  live-session (state, (mount, source))
    NoRootSession then RefusedRootIssue state
    RetainedRoot data then session-stat (data, (first, end, (mount, path, follow, links), permission))

pub root-session-stat is fn (
  (state : RootSession, source : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int), first : Int, end : Int),
  (request : Optional (Int, List Int, Boolean, Int),
   permission : Optional ((Int, List Int, Boolean, Int), (Int, Int, Int, Int, Int, Int, Int, Int, Int)))
) -> RootIssue
  request
    None then RefusedRootIssue state
    Some intent then stat-on-mount ((state, source, first, end, permission), intent)

pub root-renewal-stat is fn (
  (plan : RootRenewal, mount : Int, report : Record (previous : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int),
    replacement : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int),
    remaining : (Int, Int, Int, Int), receipt : Optional (Int, Int, Int, Int, Int))),
  authorization : (Optional (Int, List Int, Boolean, Int),
    Optional ((Int, List Int, Boolean, Int), (Int, Int, Int, Int, Int, Int, Int, Int, Int)))
) -> RootIssue
  root-renewal-prefix ((plan, mount), report)
    NoRootPrefix state then RefusedRootIssue state
    ReservedRootPrefix data then root-session-stat (data, authorization)

stat-searched is fn (
  (name : List Int, request : (Int, List Int, Boolean, Int)),
  (searched : List Int, found : (Boolean, Int, Int))
) -> Optional (Int, List Int, Boolean, Int)
  absent : Optional (Int, List Int, Boolean, Int) is None
  name = searched
    true then Some request
    false then absent

stat-query is fn (query : WalkQuery, result : (List Int, (Boolean, Int, Int))) -> Optional (Int, List Int, Boolean, Int)
  absent : Optional (Int, List Int, Boolean, Int) is None
  query
    StatName fields then stat-searched (fields, result)
    otherwise absent

stat-walk-request is fn (
  (entry : WalkEntry, logical : Int, length : Int, tickets : List Int, rows : List (Int, Int, Int, List Int), index : WalkIndex, action : WalkRead)
) -> Optional (Int, List Int, Boolean, Int)
  absent : Optional (Int, List Int, Boolean, Int) is None
  action
    Searched result then stat-query (entry-query entry, result)
    otherwise absent

stat-search is fn (walk : RootWalk) -> Optional (Int, List Int, Boolean, Int)
  absent : Optional (Int, List Int, Boolean, Int) is None
  walk
    DirectoryWalk fields then stat-walk-request fields
    otherwise absent

stat-finished is fn ((walk : RootWalk, action : ComponentAction)) -> Optional (Int, List Int, Boolean, Int)
  absent : Optional (Int, List Int, Boolean, Int) is None
  action
    PendingComponent fields then absent
    otherwise stat-search walk

pub component-stat-request is fn (load : ComponentLoad) -> Optional (Int, List Int, Boolean, Int)
  absent : Optional (Int, List Int, Boolean, Int) is None
  load
    TrackedComponent fields then stat-finished fields
    otherwise absent

stat-remaining is fn (
  (load : ComponentLoad, expected : (Int, List Int, Boolean, Int)), path : Optional List Int
) -> Optional List Int
  absent : Optional List Int is None
  path
    None then absent
    Some prefix then filesystems ext4-directory stat-tail ((prefix, component-stat-request load), expected)

stat-child is fn (
  (target : MemberTarget, expected : (Int, List Int, Boolean, Int), allowed : (Int, Int, Int, Int, Int, Int, Int, Int, Int)),
  name : Optional List Int
) -> RootWalk
  name
    None then UnavailableWalk
    Some component then begin-child (target, (Some allowed, StatName (component, expected)))

stat-descent is fn (
  load : ComponentLoad,
  (expected : (Int, List Int, Boolean, Int), allowed : (Int, Int, Int, Int, Int, Int, Int, Int, Int))
) -> ComponentLoad
  target is component-target load
  tail is stat-remaining ((load, expected), target-path target)
  resume-component (load, stat-child ((target, expected, allowed), stat-next tail))

pub component-stat-descend is fn (
  load : ComponentLoad,
  grant : Optional ((Int, List Int, Boolean, Int), (Int, Int, Int, Int, Int, Int, Int, Int, Int))
) -> ComponentLoad
  grant
    None then UnusableComponent
    Some permission then stat-descent (load, permission)

# TK-DEC-559. Only the matching retained request can supply an
# application error. Keep it with the inode facts on success.
pub PathStat is Union
  UnavailablePathStat
  MissingStatMember
  StatBaseFile
  NamedStatMember : ((Int, List Int, Boolean, Int), Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int))

# TK-DEC-560. The view holds only the low twelve mode bits.
allocated-directory? is fn ((uid : Int, gid : Int, preferred : Int, sectors : Int)) -> Boolean
  sectors > 0

named-stat is fn (
  (request : (Int, List Int, Boolean, Int), kind : Int),
  (owner : Int, view : (Int, Int, Int, Int, Int, Int, Int, Int, Int), storage : (Int, Int, Int, Int), times : (Int, Int, Int, Int, Int, Int))
) -> PathStat
  ((kind = 8) or (kind = 10)) or ((kind = 4) and (allocated-directory? storage))
    false then UnavailablePathStat
    true then NamedStatMember (request, kind, view, storage, times)

stat-member-fields is fn (
  identity : ((Int, List Int, Boolean, Int), Int),
  result : Optional (Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int))
) -> PathStat
  result
    None then UnavailablePathStat
    Some fields then named-stat (identity, fields)

stat-member is fn (
  (target : MemberTarget, kind : Int, view : (Int, Int, Int, Int, Int, Int, Int, Int, Int)),
  (owner : Int, path : List Int, follow : Boolean, remaining : Int)
) -> PathStat
  request is (owner, path, follow, remaining)
  stat-member-fields ((request, kind), selected-stat (target, (owner, view)))

stat-terminal is fn (
  (target : MemberTarget, request : (Int, List Int, Boolean, Int), view : (Int, Int, Int, Int, Int, Int, Int, Int, Int)),
  (tail : List Int, grant : Optional (Int, Int, Int, Int, Int, Int, Int, Int, Int))
) -> PathStat
  grant
    None then stat-trailing tail
    Some allowed then stat-final ((target, request, view), (empty? tail) and (view = allowed))

stat-trailing is fn (tail : List Int) -> PathStat
  tail
    Empty then UnavailablePathStat
    otherwise StatBaseFile

stat-final is fn (
  (target : MemberTarget, request : (Int, List Int, Boolean, Int), view : (Int, Int, Int, Int, Int, Int, Int, Int, Int)),
  allowed : Boolean
) -> PathStat
  allowed
    false then UnavailablePathStat
    true then stat-member ((target, 8, view), request)

stat-directory-inode? is fn (target : MemberTarget) -> Boolean
  target
    UnavailableTarget then false
    VerifiedTarget fields then stat-directory-facts? fields

stat-directory-facts? is fn ((record : MemberRecord, inode : Inode, facts : (Int, Int, Int, Int, Int, Int))) -> Boolean
  record
    ChosenMember fields then stat-directory-profile? (facts, member-format fields)

member-format is fn (
  (site : MemberSite, path : (Int, Int, List Int, List (Int, Int), List Int), query : WalkQuery, observation : WalkMap,
   tickets : List Int, name : List Int, number : Int, hint : Int)
) -> Optional (Int, Int, Int)
  walk-format (walk-map observation)

stat-directory-profile? is fn (
  (kind : Int, mode : Int, links : Int, length : Int, flags : Int, generation : Int), format : Optional (Int, Int, Int)
) -> Boolean
  (kind = 4) and ((length > 0) and (directory-stat-flags? ((length, flags), format)))

# TK-DEC-564. Only a terminal no-follow request can observe a link.
# The checked member supplies the name, version and complete short text.
stat-link-match? is fn (
  (suffix : List Int, version : (Int, Int, Int, Int, Int, Int, Int, Int, Int), text : List Int),
  allowed : (Int, Int, Int, Int, Int, Int, Int, Int, Int)
) -> Boolean
  version = allowed

stat-link-end? is fn (
  (link : MemberLink, allowed : (Int, Int, Int, Int, Int, Int, Int, Int, Int)),
  (owner : Int, path : List Int, follow : Boolean, remaining : Int)
) -> Boolean
  link
    NoMemberLink then false
    ShortLink fields then (not follow) and (stat-link-match? (fields, allowed))

stat-nonfile is fn (
  (target : MemberTarget, request : (Int, List Int, Boolean, Int), tail : List Int),
  grant : Optional (Int, Int, Int, Int, Int, Int, Int, Int, Int)
) -> PathStat
  grant
    None then UnavailablePathStat
    Some allowed then stat-nonfile-end ((target, request, tail), allowed)

stat-nonfile-end is fn (
  (target : MemberTarget, request : (Int, List Int, Boolean, Int), tail : List Int),
  allowed : (Int, Int, Int, Int, Int, Int, Int, Int, Int)
) -> PathStat
  stat-directory-inode? target
    true then stat-directory-end ((target, request, tail), allowed)
    false then stat-link-end ((target, request, tail), allowed)

stat-link-end is fn (
  (target : MemberTarget, request : (Int, List Int, Boolean, Int), tail : List Int),
  allowed : (Int, Int, Int, Int, Int, Int, Int, Int, Int)
) -> PathStat
  (empty? tail) and (stat-link-end? ((member-link target, allowed), request))
    false then UnavailablePathStat
    true then stat-member ((target, 10, allowed), request)

stat-directory-end is fn (
  (target : MemberTarget, request : (Int, List Int, Boolean, Int), tail : List Int),
  allowed : (Int, Int, Int, Int, Int, Int, Int, Int, Int)
) -> PathStat
  finished is tail fold true { accepted, byte } accepted and (byte = 47)
  same is matching-view? (directory-view target, allowed)
  finished and same
    false then UnavailablePathStat
    true then stat-member ((target, 4, allowed), request)

stat-kind is fn (
  (target : MemberTarget, request : (Int, List Int, Boolean, Int), tail : List Int, grant : Optional (Int, Int, Int, Int, Int, Int, Int, Int, Int)),
  view : Optional (Int, Int, Int, Int, Int, Int, Int, Int, Int)
) -> PathStat
  view
    None then stat-nonfile ((target, request, tail), grant)
    Some fields then stat-terminal ((target, request, fields), (tail, grant))

stat-resolved is fn (
  (target : MemberTarget, request : (Int, List Int, Boolean, Int), grant : Optional (Int, Int, Int, Int, Int, Int, Int, Int, Int)),
  tail : Optional List Int
) -> PathStat
  tail
    None then UnavailablePathStat
    Some suffix then stat-kind ((target, request, suffix, grant), member-view target)

stat-missed is fn (
  query : Optional List Int, grant : Optional (Int, Int, Int, Int, Int, Int, Int, Int, Int)
) -> PathStat
  grant
    Some fields then UnavailablePathStat
    None then stat-matched-miss query

stat-matched-miss is fn (query : Optional List Int) -> PathStat
  query
    None then UnavailablePathStat
    Some path then MissingStatMember

stat-result is fn (
  (load : ComponentLoad, request : (Int, List Int, Boolean, Int)),
  grant : Optional (Int, Int, Int, Int, Int, Int, Int, Int, Int)
) -> PathStat
  empty : List Int is Empty
  target is component-target load
  component-phase load
    ComponentMissing then stat-missed (stat-remaining ((load, request), Some empty), grant)
    ComponentReady then stat-resolved ((target, request, grant), stat-remaining ((load, request), target-path target))
    otherwise UnavailablePathStat

stat-stable is fn (
  (load : ComponentLoad, request : (Int, List Int, Boolean, Int)),
  (grant : Optional (Int, Int, Int, Int, Int, Int, Int, Int, Int), stable : Boolean)
) -> PathStat
  stable
    false then UnavailablePathStat
    true then stat-result ((load, request), grant)

pub component-stat is fn (
  (load : ComponentLoad, pending : Optional (Int, List Int, Boolean, Int)),
  confirmation : (Optional (Int, Int, Int, Int, Int, Int, Int, Int, Int), Boolean)
) -> PathStat
  pending
    None then UnavailablePathStat
    Some request then stat-stable ((load, request), confirmation)

pub path-stat-fields is fn (
  result : PathStat
) -> Optional ((Int, List Int, Boolean, Int), Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int))
  absent : Optional ((Int, List Int, Boolean, Int), Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int)) is None
  result
    NamedStatMember fields then Some fields
    otherwise absent

pub path-stat-error is fn (result : PathStat, (missing : Int, not-directory : Int)) -> Optional Int
  absent : Optional Int is None
  result
    MissingStatMember then Some missing
    StatBaseFile then Some not-directory
    otherwise absent

# TK-DEC-573. Retain the completed lookup and its ticket history only
# for a confirmed private program reference. No descriptor proposal.
pub ProgramFile is Union
  NoProgramFile
  PrivateProgram : (MemberTarget, Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int, Int, Int, Int))

regular-program is fn (
  (target : MemberTarget, id : Int, allowed : (Int, Int, Int, Int, Int, Int, Int, Int, Int)),
  (query : (Int, List Int, Boolean, Int), kind : Int, view : (Int, Int, Int, Int, Int, Int, Int, Int, Int), storage : (Int, Int, Int, Int), times : (Int, Int, Int, Int, Int, Int))
) -> ProgramFile
  (kind = 8) and (granted-file? (target, (id, view, allowed)))
    false then NoProgramFile
    true then PrivateProgram (target, id, view, allowed)

checked-program is fn (
  (target : MemberTarget, id : Int, allowed : (Int, Int, Int, Int, Int, Int, Int, Int, Int)), result : PathStat
) -> ProgramFile
  result
    NamedStatMember fields then regular-program ((target, id, allowed), fields)
    otherwise NoProgramFile

program-query? is fn ((owner : Int, path : List Int, follow : Boolean, remaining : Int)) -> Boolean
  follow

confirm-program is fn (
  (load : ComponentLoad, stable : Boolean),
  (query : (Int, List Int, Boolean, Int), id : Int, allowed : (Int, Int, Int, Int, Int, Int, Int, Int, Int))
) -> ProgramFile
  stable and (program-query? query)
    false then NoProgramFile
    true then checked-program ((component-target load, id, allowed), component-stat ((load, Some query), (Some allowed, stable)))

pub component-program-file is fn (
  load : ComponentLoad,
  (grant : Optional ((Int, List Int, Boolean, Int), Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int)), stable : Boolean)
) -> ProgramFile
  grant
    None then NoProgramFile
    Some decision then confirm-program ((load, stable), decision)

read-program is fn (
  (program : ProgramFile, grant : (Int, Int, Int)),
  (id : Int, view : (Int, Int, Int, Int, Int, Int, Int, Int, Int), offset : Int, amount : Int)
) -> FileLoad
  program
    NoProgramFile then NoFileLoad
    PrivateProgram fields then load-open-window (fields, (id, view, offset, amount, grant))

pub program-file-load is fn (
  (program : ProgramFile, request : Optional (Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int)),
  grant : (Int, Int, Int)
) -> FileLoad
  request
    None then NoFileLoad
    Some window then read-program ((program, grant), window)

# TK-DEC-597, TK-DEC-598, TK-DEC-614. Retain every original interval
# separately from the active cursor. A second file can join after a read.
ProgramMap is Union
  InitialProgramMap
  VerifiedProgramMap : FileMap

pub ProgramBacking is Union
  NoProgramBacking
  PrivateBacking : (MemberTarget, Int, Int, List (Int, Int), Int, Int, Int, ProgramMap)

pub ProgramStorage is Union
  NoProgramStorage
  StoredProgram : (ProgramBacking, ProgramBacking)
  ServingProgram : (FileCollection, (Int, Int, Int, Int, Int), List (Int, Int), ProgramBacking)

# TK-DEC-619. A window loop can retain the private files between reads
# without carrying a loader, an unconfirmed receipt or a pending ticket.
pub IdleProgram is Union
  NoIdleProgram
  IdleFiles : (ProgramBacking, ProgramBacking)

pub program-storage-idle is fn (storage : ProgramStorage) -> IdleProgram
  storage
    StoredProgram files then IdleFiles files
    otherwise NoIdleProgram

pub program-idle-storage is fn (idle : IdleProgram) -> ProgramStorage
  idle
    IdleFiles files then StoredProgram files
    otherwise NoProgramStorage

# TK-DEC-620. An active transfer cannot supply the files for a new
# window. Preserve the entire collection until the VFS confirms it.
pub ProgramTransfer is Union
  NoProgramTransfer
  TransferringProgram : (FileCollection, (Int, Int, Int, Int, Int), List (Int, Int), ProgramBacking)

pub program-storage-transfer is fn (storage : ProgramStorage) -> ProgramTransfer
  storage
    ServingProgram fields then TransferringProgram fields
    otherwise NoProgramTransfer

pub program-transfer-storage is fn (transfer : ProgramTransfer) -> ProgramStorage
  transfer
    TransferringProgram fields then ServingProgram fields
    otherwise NoProgramStorage

pub program-storage-absent? is fn (storage : ProgramStorage) -> Boolean
  storage
    NoProgramStorage then true
    otherwise false

# TK-DEC-609. Compare the whole grant with the same history the file
# reader uses. A second walk may have spent tickets in a different range.
outside-search? is fn (tickets : List Int, (first : Int, stop : Int)) -> Boolean
  tickets fold true { clear, ticket } clear and ((ticket < first) or (ticket >= stop))

fresh-program-grant? is fn (target : MemberTarget, interval : (Int, Int)) -> Boolean
  file-search-tickets (file-source target)
    None then false
    Some tickets then outside-search? (tickets, interval)

store-program is fn (
  (target : MemberTarget, id : Int, observed : (Int, Int, Int, Int, Int, Int, Int, Int, Int), allowed : (Int, Int, Int, Int, Int, Int, Int, Int, Int)),
  (object : Int, first : Int, stop : Int, space : Int)
) -> ProgramStorage
  grant is ((object > 0) and (first > 0)) and ((first <= stop) and (space >= 0))
  history : List (Int, Int) is Entry ((first, stop), Empty)
  (grant and (granted-file? (target, (id, observed, allowed)))) and (fresh-program-grant? (target, (first, stop)))
    false then NoProgramStorage
    true then StoredProgram (PrivateBacking (target, object, id, history, first, stop, space, InitialProgramMap), NoProgramBacking)

pub program-storage is fn (program : ProgramFile, grant : (Int, Int, Int, Int)) -> ProgramStorage
  program
    NoProgramFile then NoProgramStorage
    PrivateProgram fields then store-program (fields, grant)

only-backing is fn ((file : ProgramBacking, peer : ProgramBacking)) -> ProgramBacking
  peer
    NoProgramBacking then file
    otherwise NoProgramBacking

single-backing is fn (storage : ProgramStorage) -> ProgramBacking
  storage
    StoredProgram files then only-backing files
    otherwise NoProgramBacking

backing-version is fn (
  (device : Int, generation : Int, base : Int, span : Int, number : Int, version : Int, size : Int, mode : Int, links : Int)
) -> (Int, Int, Int, Int, Int, Int)
  (device, generation, base, span, number, version)

compatible-backing? is fn (
  (same : Boolean, view : (Int, Int, Int, Int, Int, Int, Int, Int, Int)),
  observed : Optional (Int, Int, Int, Int, Int, Int, Int, Int, Int)
) -> Boolean
  observed
    None then false
    Some other then (view = other) or (not (same or ((backing-version view) = (backing-version other))))

compatible-targets? is fn (
  (same : Boolean, peer : MemberTarget), actual : Optional (Int, Int, Int, Int, Int, Int, Int, Int, Int)
) -> Boolean
  actual
    None then false
    Some view then compatible-backing? ((same, view), member-view peer)

separate-grants? is fn ((first : Int, stop : Int), (start : Int, end : Int)) -> Boolean
  empty is (first = stop) or (start = end)
  empty or ((stop <= start) or (end <= first))

outside-grants? is fn (history : List (Int, Int), interval : (Int, Int)) -> Boolean
  history fold true { clear, prior } clear and (separate-grants? (prior, interval))

independent-grants? is fn (
  (target : MemberTarget, object : Int, id : Int, grants : List (Int, Int), next : Int, stop : Int, space : Int, mapping : ProgramMap),
  (peer : MemberTarget, other : Int, description : Int, history : List (Int, Int), current : Int, end : Int, capacity : Int, other-map : ProgramMap)
) -> Boolean
  separate is grants fold true { ok, interval } ok and (outside-grants? (history, interval))
  left is grants fold true { ok, interval } ok and (fresh-program-grant? (peer, interval))
  right is history fold true { ok, interval } ok and (fresh-program-grant? (target, interval))
  fresh is left and right
  ((not (id = description)) and (separate and fresh)) and (compatible-targets? ((object = other, peer), member-view target))

independent-peer? is fn (
  (target : MemberTarget, object : Int, id : Int, grants : List (Int, Int), next : Int, stop : Int, space : Int, mapping : ProgramMap),
  peer : ProgramBacking
) -> Boolean
  peer
    NoProgramBacking then false
    PrivateBacking other then independent-grants? ((target, object, id, grants, next, stop, space, mapping), other)

independent-files? is fn (file : ProgramBacking, peer : ProgramBacking) -> Boolean
  file
    NoProgramBacking then false
    PrivateBacking fields then independent-peer? (fields, peer)

pub program-storage-pair is fn (main : ProgramStorage, interpreter : ProgramStorage) -> ProgramStorage
  file is single-backing main
  peer is single-backing interpreter
  independent-files? (file, peer)
    false then NoProgramStorage
    true then StoredProgram (file, peer)

# TK-DEC-612. The last selected backing comes first after a window.
# Keep the format owner's order and compare every field of each pin.
stored-program-view is fn (
  (target : MemberTarget, object : Int, id : Int, grants : List (Int, Int), next : Int, stop : Int, space : Int, mapping : ProgramMap)
) -> Optional (Int, Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int))
  none : Optional (Int, Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int)) is None
  member-view target
    None then none
    Some view then Some (object, id, view)

stored-program-size is fn (
  (device : Int, media : Int, base : Int, span : Int, inode : Int, generation : Int, size : Int, mode : Int, links : Int)
) -> Int
  size

stored-version is fn (
  (object : Int, id : Int, view : (Int, Int, Int, Int, Int, Int, Int, Int, Int))
) -> (Int, Int, Int)
  (object, id, stored-program-size view)

distinct-versions? is fn ((object : Int, id : Int, size : Int), (other : Int, description : Int, length : Int)) -> Boolean
  not (id = description)

one-program-view? is fn (
  views : List (Int, Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int)),
  row : (Int, Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int))
) -> Boolean
  views
    Empty then false
    Entry (first, rest) then (first = row) and (empty? rest)

two-program-views? is fn (
  views : List (Int, Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int)),
  (row : (Int, Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int)), peer : (Int, Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int)))
) -> Boolean
  views
    Empty then false
    Entry (first, rest) then (first = row) and (one-program-view? (rest, peer))

both-program-versions is fn (
  (row : (Int, Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int)), peer : (Int, Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int))),
  (views : List (Int, Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int)), versions : List (Int, Int, Int))
) -> List (Int, Int, Int)
  missing : List (Int, Int, Int) is Empty
  initial is stored-version row
  original is missing append initial
  additional is stored-version peer
  forward is (two-program-views? (views, (row, peer))) and (versions = (original append additional))
  backward is (two-program-views? (views, (peer, row))) and (versions = (original prepend additional))
  (distinct-versions? (initial, additional)) and (forward or backward)
    false then missing
    true then versions

second-program-version is fn (
  (row : (Int, Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int)), second : Optional (Int, Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int))),
  current : (List (Int, Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int)), List (Int, Int, Int))
) -> List (Int, Int, Int)
  missing : List (Int, Int, Int) is Empty
  second
    None then missing
    Some peer then both-program-versions ((row, peer), current)

single-program-version is fn (
  row : (Int, Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int)),
  (views : List (Int, Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int)), versions : List (Int, Int, Int))
) -> List (Int, Int, Int)
  missing : List (Int, Int, Int) is Empty
  (one-program-view? (views, row)) and (versions = (missing append (stored-version row)))
    false then missing
    true then versions

stored-program-versions is fn (
  (row : (Int, Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int)), peer : ProgramBacking),
  current : (List (Int, Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int)), List (Int, Int, Int))
) -> List (Int, Int, Int)
  peer
    NoProgramBacking then single-program-version (row, current)
    PrivateBacking fields then second-program-version ((row, stored-program-view fields), current)

first-program-version is fn (
  (observed : Optional (Int, Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int)), peer : ProgramBacking),
  current : (List (Int, Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int)), List (Int, Int, Int))
) -> List (Int, Int, Int)
  missing : List (Int, Int, Int) is Empty
  observed
    None then missing
    Some row then stored-program-versions ((row, peer), current)

idle-program-versions is fn (
  (file : ProgramBacking, peer : ProgramBacking),
  current : (List (Int, Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int)), List (Int, Int, Int))
) -> List (Int, Int, Int)
  missing : List (Int, Int, Int) is Empty
  file
    NoProgramBacking then missing
    PrivateBacking fields then first-program-version ((stored-program-view fields, peer), current)

pub program-idle-versions is fn (
  idle : IdleProgram,
  current : (List (Int, Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int)), List (Int, Int, Int))
) -> List (Int, Int, Int)
  missing : List (Int, Int, Int) is Empty
  idle
    IdleFiles files then idle-program-versions (files, current)
    otherwise missing

pub program-storage-versions is fn (
  storage : ProgramStorage,
  current : (List (Int, Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int)), List (Int, Int, Int))
) -> List (Int, Int, Int)
  program-idle-versions (program-storage-idle storage, current)

# TK-DEC-677. The private file supplies its own target and grant.
# Keep the peer, original grant history and reader order until the
# metadata transfer and the new version observation both agree.
pub ProgramIndex is Union
  NoProgramIndex
  PreparingIndex : (IndexLoad, Int, List (Int, Int), ProgramBacking, List (Int, Int, Int))

pub ProgramIndexPhase is Enum (ProgramIndexUnavailable, ProgramIndexWaiting, ProgramIndexFailed, ProgramIndexCancelled, ProgramIndexReady)

prepare-program-map is fn (
  (target : MemberTarget, mapping : ProgramMap, id : Int),
  (next : Int, stop : Int, space : Int)
) -> IndexLoad
  origin : Optional (Int, Int, Int) is None
  mapping
    VerifiedProgramMap retained then MappedOpen (target, retained, id, next, stop, space)
    InitialProgramMap then schedule-index (member-map-source (prepare-file (file-source target), (target, id)), (next, stop, space, origin))

select-program-index is fn (
  (target : MemberTarget, object : Int, id : Int, grants : List (Int, Int), next : Int, stop : Int, space : Int, mapping : ProgramMap),
  (key : (Int, Int), peer : ProgramBacking, versions : List (Int, Int, Int))
) -> ProgramIndex
  (object, id) = key
    false then NoProgramIndex
    true then PreparingIndex (prepare-program-map ((target, mapping, id), (next, stop, space)), object, grants, peer, versions)

backing-index is fn (
  file : ProgramBacking, (key : (Int, Int), peer : ProgramBacking, versions : List (Int, Int, Int))
) -> ProgramIndex
  file
    NoProgramBacking then NoProgramIndex
    PrivateBacking fields then select-program-index (fields, (key, peer, versions))

start-program-index is fn (
  (file : ProgramBacking, peer : ProgramBacking), (key : (Int, Int), versions : List (Int, Int, Int))
) -> ProgramIndex
  first is backing-index (file, (key, peer, versions))
  first
    NoProgramIndex then backing-index (peer, (key, file, versions))
    PreparingIndex fields then first

verified-program-index is fn (
  idle : IdleProgram, (key : (Int, Int), versions : List (Int, Int, Int))
) -> ProgramIndex
  idle
    NoIdleProgram then NoProgramIndex
    IdleFiles files then start-program-index (files, (key, versions))

pub program-idle-index is fn (
  (idle : IdleProgram, current : (List (Int, Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int)), List (Int, Int, Int))),
  key : (Int, Int)
) -> ProgramIndex
  versions is program-idle-versions (idle, current)
  empty? versions
    true then NoProgramIndex
    false then verified-program-index (idle, (key, versions))

private-index is fn (
  (load : IndexLoad, object : Int, grants : List (Int, Int), peer : ProgramBacking, versions : List (Int, Int, Int))
) -> IndexLoad
  load

program-index-load is fn (index : ProgramIndex) -> IndexLoad
  index
    NoProgramIndex then EndIndex NoFileLoad
    PreparingIndex fields then private-index fields

stopped-index-phase is fn (result : FileLoad) -> ProgramIndexPhase
  result
    FailedFileLoad then ProgramIndexFailed
    CancelledFileLoad then ProgramIndexCancelled
    otherwise ProgramIndexUnavailable

pub program-index-phase is fn (index : ProgramIndex) -> ProgramIndexPhase
  program-index-load index
    PendingIndex fields then ProgramIndexWaiting
    MappedOpen fields then ProgramIndexReady
    EndIndex result then stopped-index-phase result

pub program-index-request is fn (index : ProgramIndex) -> Optional ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int))
  index-load-request (program-index-load index)

reply-program-index is fn (
  (load : IndexLoad, object : Int, grants : List (Int, Int), peer : ProgramBacking, versions : List (Int, Int, Int)),
  report : Record (waiting : Boolean, delivered : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, List Int))
) -> ProgramIndex
  PreparingIndex (index-load-return (load, report), object, grants, peer, versions)

pub program-index-return is fn (
  index : ProgramIndex,
  report : Record (waiting : Boolean, delivered : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, List Int))
) -> ProgramIndex
  index
    NoProgramIndex then NoProgramIndex
    PreparingIndex fields then reply-program-index (fields, report)

stop-program-index is fn (
  (load : IndexLoad, object : Int, grants : List (Int, Int), peer : ProgramBacking, versions : List (Int, Int, Int))
) -> ProgramIndex
  PreparingIndex (cancel-index-load load, object, grants, peer, versions)

pub cancel-program-index is fn (index : ProgramIndex) -> ProgramIndex
  index
    NoProgramIndex then NoProgramIndex
    PreparingIndex fields then stop-program-index fields

mapped-program-files is fn (
  (target : MemberTarget, retained : FileMap, id : Int, next : Int, stop : Int, space : Int),
  (object : Int, grants : List (Int, Int), peer : ProgramBacking)
) -> IdleProgram
  IdleFiles (PrivateBacking (target, object, id, grants, next, stop, space, VerifiedProgramMap retained), peer)

index-files is fn (load : IndexLoad, (object : Int, grants : List (Int, Int), peer : ProgramBacking)) -> IdleProgram
  load
    MappedOpen fields then mapped-program-files (fields, (object, grants, peer))
    otherwise NoIdleProgram

finish-program-index is fn (
  (load : IndexLoad, object : Int, grants : List (Int, Int), peer : ProgramBacking, versions : List (Int, Int, Int)),
  current : (List (Int, Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int)), List (Int, Int, Int))
) -> IdleProgram
  idle is index-files (load, (object, grants, peer))
  (not (empty? versions)) and ((program-idle-versions (idle, current)) = versions)
    false then NoIdleProgram
    true then idle

pub program-index-finish is fn (
  index : ProgramIndex,
  current : (List (Int, Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int)), List (Int, Int, Int))
) -> IdleProgram
  index
    NoProgramIndex then NoIdleProgram
    PreparingIndex fields then finish-program-index (fields, current)

# TK-DEC-624. Count from the retained target before choosing a grant.
# The current interval may already be exhausted after inspection.
FileDemand is Union
  OneWindow : (Int, Int)
  SplitSpans : (Int, Int, List (Int, Int))

one-window-demand is fn (
  (limits : (Int, Int), bounds : (Int, Int, Int, Int), input : (List Int, List Int, List (Int, Int))),
  (position : Int, count : Int)
) -> Optional Int
  filesystems ext4-extents member-read-tickets ((limits, bounds), (input, position, count))

split-demand is fn (
  (limits : (Int, Int), bounds : (Int, Int, Int, Int), input : (List Int, List Int, List (Int, Int))),
  (page : Int, limit : Int, spans : List (Int, Int))
) -> Optional Int
  filesystems ext4-extents member-piece-tickets ((limits, bounds), (input, page, limit, spans))

leaf-demand is fn (
  (limits : (Int, Int), bounds : (Int, Int, Int, Int), bytes : List Int, wanted : FileDemand),
  (directory-map : List Int, ancestors : List (Int, Int))
) -> Optional Int
  input is (limits, bounds, (bytes, directory-map, ancestors))
  wanted
    OneWindow request then one-window-demand (input, request)
    SplitSpans requests then split-demand (input, requests)

file-demand is fn (
  (storage : FileBlocks, limits : (Int, Int), bounds : (Int, Int, Int, Int), bytes : List Int, containing : (List Int, List (Int, Int)), tickets : List Int),
  wanted : FileDemand
) -> Optional Int
  leaf-demand ((limits, bounds, bytes, wanted), containing)

target-demand is fn (target : MemberTarget, window : FileDemand) -> Optional Int
  absent : Optional Int is None
  prepare-file (file-source target)
    NoWindow then absent
    PreparedWindow fields then file-demand (fields, window)

# TK-DEC-676. Use the complete map of this pinned file after the
# first collection. Demand excludes the metadata already checked.
mapped-demand is fn (
  (storage : FileBlocks, bounds : (Int, Int, Int, Int), runs : List (Int, Int, Int)),
  window : FileDemand
) -> Optional Int
  window
    OneWindow request then filesystems ext4-extents retained-read-tickets ((bounds, runs), request)
    SplitSpans requests then filesystems ext4-extents retained-piece-tickets ((bounds, runs), requests)

map-demand is fn (retained : FileMap, window : FileDemand) -> Optional Int
  retained
    RetainedMap fields then mapped-demand (fields, window)

# TK-DEC-736. A later descriptor read keeps the complete map but
# must check allocation again for every initialized block.
stored-file-region is fn (
  (region : (Int, Int, Int, Int, Int, Int), tickets : (Int, Int, Int, Int), layout : (Int, Int, Int, Int, Int, Int, Int), initial : Int, length : Int, flags : Int, placement : FilePlacement)
) -> (Int, Int, Int, Int, Int, Int)
  region

storage-region is fn (
  (storage : FileBlocks, bounds : (Int, Int, Int, Int), runs : List (Int, Int, Int))
) -> (Int, Int, Int, Int, Int, Int)
  storage
    StoredFileBlocks fields then stored-file-region fields

map-region is fn (retained : FileMap) -> (Int, Int, Int, Int, Int, Int)
  retained
    RetainedMap fields then storage-region fields

on-region? is fn (retained : FileMap, current : Optional (Int, Int, Int, Int, Int, Int)) -> Boolean
  current
    None then false
    Some region then (map-region retained) = region

window-space? is fn ((size : Int, kind : Int, length : Int, flags : Int), space : Int) -> Boolean
  space >= size

window-budget is fn (
  (id : Int, next : Int, stop : Int, space : Int, bounds : (Int, Int, Int, Int)), count : Int
) -> Optional (Int, Int, Int, Int, Int)
  absent : Optional (Int, Int, Int, Int, Int) is None
  (count = 0) or (window-space? (bounds, space))
    false then absent
    true then Some (id, next, stop, space, count)

measure-map is fn (
  (storage : FileBlocks, bounds : (Int, Int, Int, Int), runs : List (Int, Int, Int)),
  (id : Int, next : Int, stop : Int, space : Int, offset : Int, amount : Int)
) -> Optional (Int, Int, Int, Int, Int)
  absent : Optional (Int, Int, Int, Int, Int) is None
  filesystems ext4-extents retained-read-tickets ((bounds, runs), (offset, amount))
    None then absent
    Some count then window-budget ((id, next, stop, space, bounds), count)

mapped-window-budget is fn (
  (target : MemberTarget, retained : FileMap, id : Int, next : Int, stop : Int, space : Int),
  (owner : Int, view : (Int, Int, Int, Int, Int, Int, Int, Int, Int), offset : Int, amount : Int)
) -> Optional (Int, Int, Int, Int, Int)
  absent : Optional (Int, Int, Int, Int, Int) is None
  same is ((id > 0) and (id = owner)) and (matching-view? (member-view target, view))
  valid is (next > 0) and ((next <= stop) and (space >= 0))
  same and valid
    false then absent
    true then retained-budget (retained, (id, next, stop, space, offset, amount))

retained-budget is fn (
  retained : FileMap, request : (Int, Int, Int, Int, Int, Int)
) -> Optional (Int, Int, Int, Int, Int)
  retained
    RetainedMap fields then measure-map (fields, request)

current-file-budget is fn (
  (target : MemberTarget, retained : FileMap, id : Int, next : Int, stop : Int, space : Int),
  (current : Optional (Int, Int, Int, Int, Int, Int), request : Optional (Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int))
) -> Optional (Int, Int, Int, Int, Int)
  absent : Optional (Int, Int, Int, Int, Int) is None
  on-region? (retained, current)
    false then absent
    true then requested-budget ((target, retained, id, next, stop, space), request)

requested-budget is fn (
  (target : MemberTarget, retained : FileMap, id : Int, next : Int, stop : Int, space : Int),
  request : Optional (Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int)
) -> Optional (Int, Int, Int, Int, Int)
  absent : Optional (Int, Int, Int, Int, Int) is None
  request
    None then absent
    Some window then mapped-window-budget ((target, retained, id, next, stop, space), window)

pub mapped-file-budget is fn (
  load : IndexLoad,
  (current : Optional (Int, Int, Int, Int, Int, Int), request : Optional (Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int))
) -> Optional (Int, Int, Int, Int, Int)
  absent : Optional (Int, Int, Int, Int, Int) is None
  load
    MappedOpen fields then current-file-budget (fields, (current, request))
    otherwise absent

# TK-DEC-737. The plan holds the map and exact provider request
# until the owner returns the device reservation, if one is needed.
pub FileReadPlan is Union
  NoFileReadPlan
  PlannedFileRead : (MemberTarget, FileMap, Int, Int, Int, Int, (Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int), Optional (Int, Int, Int, Int, Int))

plan-with-grant is fn (
  (target : MemberTarget, retained : FileMap, id : Int, next : Int, stop : Int, space : Int),
  (request : (Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int), count : Int, expected : Optional (Int, Int, Int, Int, Int))
) -> FileReadPlan
  fresh-program-grant? (target, (next, next + count))
    false then NoFileReadPlan
    true then PlannedFileRead (target, retained, id, next, stop, space, request, expected)

use-reservation is fn (
  (target : MemberTarget, retained : FileMap, id : Int, space : Int, request : (Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int)),
  (device : Int, generation : Int, first : Int, end : Int, limit : Int)
) -> FileReadPlan
  expected is Some (device, generation, first, end, limit)
  plan-with-grant ((target, retained, id, first, end, space), (request, end - first, expected))

replace-file-grant is fn (
  (target : MemberTarget, retained : FileMap, id : Int, space : Int, request : (Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int)),
  proposed : Optional (Int, Int, Int, Int, Int)
) -> FileReadPlan
  proposed
    None then NoFileReadPlan
    Some bounds then use-reservation ((target, retained, id, space, request), bounds)

cover-file-window is fn (
  (target : MemberTarget, retained : FileMap, request : (Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int), first : Int, limit : Int),
  (id : Int, next : Int, stop : Int, space : Int, count : Int)
) -> FileReadPlan
  absent : Optional (Int, Int, Int, Int, Int) is None
  count <= (stop - next)
    true then plan-with-grant ((target, retained, id, next, stop, space), (request, count, absent))
    false then replace-file-grant ((target, retained, id, space, request), session-shortfall ((next, stop, space), (map-region retained, first, limit, count)))

measure-file-window is fn (
  (target : MemberTarget, retained : FileMap, id : Int, next : Int, stop : Int, space : Int),
  (current : Optional (Int, Int, Int, Int, Int, Int), request : (Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int), first : Int, limit : Int)
) -> FileReadPlan
  budget is current-file-budget ((target, retained, id, next, stop, space), (current, Some request))
  budget
    None then NoFileReadPlan
    Some fields then cover-file-window ((target, retained, request, first, limit), fields)

plan-file-window is fn (
  load : IndexLoad,
  (current : Optional (Int, Int, Int, Int, Int, Int), request : (Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int), first : Int, limit : Int)
) -> FileReadPlan
  load
    MappedOpen fields then measure-file-window (fields, (current, request, first, limit))
    otherwise NoFileReadPlan

pub mapped-file-plan is fn (
  (load : IndexLoad, current : Optional (Int, Int, Int, Int, Int, Int)),
  (request : Optional (Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int), first : Int, limit : Int)
) -> FileReadPlan
  request
    None then NoFileReadPlan
    Some window then plan-file-window (load, (current, window, first, limit))

file-plan-request is fn (
  (target : MemberTarget, retained : FileMap, id : Int, next : Int, stop : Int, space : Int, request : (Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int), expected : Optional (Int, Int, Int, Int, Int))
) -> Optional (Int, Int, Int, Int, Int)
  expected

pub file-plan-reservation is fn (plan : FileReadPlan) -> Optional (Int, Int, Int, Int, Int)
  absent : Optional (Int, Int, Int, Int, Int) is None
  plan
    NoFileReadPlan then absent
    PlannedFileRead fields then file-plan-request fields

matches-reservation? is fn (
  expected : Optional (Int, Int, Int, Int, Int), receipt : Optional (Int, Int, Int, Int, Int)
) -> Boolean
  expected
    None then no-reservation? receipt
    Some proposed then queue-confirmed? (proposed, receipt)

no-reservation? is fn (receipt : Optional (Int, Int, Int, Int, Int)) -> Boolean
  receipt
    None then true
    Some actual then false

start-planned-file is fn (
  (target : MemberTarget, retained : FileMap, id : Int, next : Int, stop : Int, space : Int, request : (Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int), expected : Optional (Int, Int, Int, Int, Int)),
  (current : Optional (Int, Int, Int, Int, Int, Int), receipt : Optional (Int, Int, Int, Int, Int))
) -> FileLoad
  (on-region? (retained, current)) and (matches-reservation? (expected, receipt))
    false then NoFileLoad
    true then next-open-window ((target, retained, id, next, stop, space), request)

pub file-plan-load is fn (
  plan : FileReadPlan,
  (current : Optional (Int, Int, Int, Int, Int, Int), receipt : Optional (Int, Int, Int, Int, Int))
) -> FileLoad
  plan
    NoFileReadPlan then NoFileLoad
    PlannedFileRead fields then start-planned-file (fields, (current, receipt))

# TK-DEC-826. Only the file changes volumes. The issuing session
# still owns every unused ticket beyond the file's lookup prefix.
pub RootFileRenewal is Union
  NoFileRenewal : (Int, Int, Int, Int)
  ReservingRootFile : ((Int, ((Int, Int, Int, Int, Int, Int), Int, Int, Int)), FileReadPlan, (Int, Int, Int, Int))

after-assignment? is fn (
  (region : (Int, Int, Int, Int, Int, Int), start : Int, stop : Int, space : Int), first : Int
) -> Boolean
  first >= stop

reserve-file-range is fn (
  (mount : Int, selection : ((Int, Int, Int, Int, Int, Int), Int, Int, Int), plan : FileReadPlan, supply : (Int, Int, Int, Int)),
  (device : Int, generation : Int, first : Int, end : Int, limit : Int)
) -> RootFileRenewal
  same is supply = (device, generation, first, limit)
  same and (after-assignment? (selection, first))
    false then NoFileRenewal supply
    true then ReservingRootFile ((mount, selection), plan, supply)

reserve-mapped-file is fn (
  (mount : Int, selection : ((Int, Int, Int, Int, Int, Int), Int, Int, Int)),
  (plan : FileReadPlan, supply : (Int, Int, Int, Int))
) -> RootFileRenewal
  file-plan-reservation plan
    None then NoFileRenewal supply
    Some bounds then reserve-file-range ((mount, selection, plan, supply), bounds)

plan-bound-window is fn (
  (owner : (Int, ((Int, Int, Int, Int, Int, Int), Int, Int, Int)), collection : FileCollection),
  (current : (Int, Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int)),
    request : Optional (Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int),
    supply : (Int, Int, Int, Int))
) -> RootFileRenewal
  active is bound-collection ((owner, collection), current)
  selected is (file-collection-map active, Some (file-region owner), request)
  reserve-mapped-file (owner, (plan-from-supply (selected, supply), supply))

plan-from-supply is fn (
  (load : IndexLoad, region : Optional (Int, Int, Int, Int, Int, Int),
    request : Optional (Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int)),
  (device : Int, generation : Int, first : Int, limit : Int)
) -> FileReadPlan
  mapped-file-plan ((load, region), (request, first, limit))

pub root-file-renewal is fn (
  (collection : RootCollection, current : (Int, Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int))),
  (request : Optional (Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int), supply : (Int, Int, Int, Int))
) -> RootFileRenewal
  collection
    CollectedRootFile fields then plan-bound-window (fields, (current, request, supply))
    otherwise NoFileRenewal supply

file-renewal-request is fn (
  (owner : (Int, ((Int, Int, Int, Int, Int, Int), Int, Int, Int)), plan : FileReadPlan, supply : (Int, Int, Int, Int))
) -> ((Int, Int, Int, Int), Optional (Int, Int, Int, Int, Int))
  (supply, file-plan-reservation plan)

pub root-file-renewal-request is fn (
  plan : RootFileRenewal
) -> ((Int, Int, Int, Int), Optional (Int, Int, Int, Int, Int))
  absent : Optional (Int, Int, Int, Int, Int) is None
  plan
    NoFileRenewal supply then (supply, absent)
    ReservingRootFile fields then file-renewal-request fields

# TK-DEC-833. A file can already have a different volume from the mount.
owner-selection is fn (
  (mount : Int, selection : ((Int, Int, Int, Int, Int, Int), Int, Int, Int))
) -> Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int)
  Some selection

file-renewal-selection is fn (
  (owner : (Int, ((Int, Int, Int, Int, Int, Int), Int, Int, Int)), plan : FileReadPlan, supply : (Int, Int, Int, Int))
) -> Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int)
  owner-selection owner

pub root-file-renewal-order is fn (
  plan : RootFileRenewal
) -> Record (previous : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int), request : ((Int, Int, Int, Int), Optional (Int, Int, Int, Int, Int)))
  missing : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int) is None
  request is root-file-renewal-request plan
  plan
    NoFileRenewal supply then (previous is missing, request is request)
    ReservingRootFile fields then (previous is file-renewal-selection fields, request is request)

renewed-assignment is fn (
  (region : (Int, Int, Int, Int, Int, Int), start : Int, stop : Int, space : Int),
  (first : Int, end : Int)
) -> ((Int, Int, Int, Int, Int, Int), Int, Int, Int)
  (region, first, end, space)

renewed-owner is fn (
  (mount : Int, selection : ((Int, Int, Int, Int, Int, Int), Int, Int, Int)),
  (first : Int, end : Int)
) -> (Int, ((Int, Int, Int, Int, Int, Int), Int, Int, Int))
  (mount, renewed-assignment (selection, (first, end)))

check-file-renewal is fn (
  (owner : (Int, ((Int, Int, Int, Int, Int, Int), Int, Int, Int)), plan : FileReadPlan, mount : Int,
    report : Record (previous : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int),
      replacement : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int),
      remaining : (Int, Int, Int, Int), receipt : Optional (Int, Int, Int, Int, Int))),
  (device : Int, generation : Int, first : Int, end : Int, limit : Int)
) -> RootRead
  next is renewed-owner (owner, (first, end))
  prior is file-mount? (owner, (mount, report previous))
  current is file-mount? (next, (mount, report replacement))
  advanced is (report remaining) = (device, generation, end, limit)
  # file-plan-load also checks the exact receipt and retained map.
  prior and (current and advanced)
    false then NoRootRead
    true then ReadingRootFile (next, EndIndex (file-plan-load (plan, (Some (file-region next), report receipt))))

confirm-file-renewal is fn (
  (owner : (Int, ((Int, Int, Int, Int, Int, Int), Int, Int, Int)), plan : FileReadPlan, supply : (Int, Int, Int, Int)),
  (mount : Int, report : Record (previous : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int),
    replacement : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int),
    remaining : (Int, Int, Int, Int), receipt : Optional (Int, Int, Int, Int, Int)))
) -> RootRead
  file-plan-reservation plan
    None then NoRootRead
    Some bounds then check-file-renewal ((owner, plan, mount, report), bounds)

pub root-renewal-read is fn (
  (plan : RootFileRenewal, mount : Int),
  report : Record (previous : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int),
    replacement : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int),
    remaining : (Int, Int, Int, Int), receipt : Optional (Int, Int, Int, Int, Int))
) -> RootRead
  plan
    NoFileRenewal supply then NoRootRead
    ReservingRootFile fields then confirm-file-renewal (fields, (mount, report))

program-demand is fn ((target : MemberTarget, mapping : ProgramMap), window : FileDemand) -> Optional Int
  mapping
    InitialProgramMap then target-demand (target, window)
    VerifiedProgramMap retained then map-demand (retained, window)

backing-demand is fn (
  (target : MemberTarget, object : Int, id : Int, grants : List (Int, Int), next : Int, stop : Int, space : Int, mapping : ProgramMap),
  (wanted : (Int, Int), window : FileDemand)
) -> Optional (Int, Int, Int, Int, Int)
  absent : Optional (Int, Int, Int, Int, Int) is None
  (object, id) = wanted
    false then absent
    true then demand-result ((object, id, next, stop), program-demand ((target, mapping), window))

demand-result is fn (
  (object : Int, id : Int, next : Int, stop : Int), required : Optional Int
) -> Optional (Int, Int, Int, Int, Int)
  absent : Optional (Int, Int, Int, Int, Int) is None
  required
    None then absent
    Some count then Some (object, id, next, stop, count)

selected-demand is fn (
  backing : ProgramBacking, (key : (Int, Int), window : FileDemand)
) -> Optional (Int, Int, Int, Int, Int)
  absent : Optional (Int, Int, Int, Int, Int) is None
  backing
    NoProgramBacking then absent
    PrivateBacking fields then backing-demand (fields, (key, window))

idle-demand is fn (
  (file : ProgramBacking, peer : ProgramBacking), (key : (Int, Int), window : FileDemand)
) -> Optional (Int, Int, Int, Int, Int)
  result is selected-demand (file, (key, window))
  result
    Some found then result
    None then selected-demand (peer, (key, window))

pub program-idle-demand is fn (
  (idle : IdleProgram, current : (List (Int, Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int)), List (Int, Int, Int))),
  request : ((Int, Int), (Int, Int))
) -> Optional (Int, Int, Int, Int, Int)
  absent : Optional (Int, Int, Int, Int, Int) is None
  empty? (program-idle-versions (idle, current))
    true then absent
    false then observed-demand (idle, request)

observed-demand is fn (idle : IdleProgram, (key : (Int, Int), window : (Int, Int))) -> Optional (Int, Int, Int, Int, Int)
  retained-demand (idle, (key, OneWindow window))

retained-demand is fn (idle : IdleProgram, (key : (Int, Int), window : FileDemand)) -> Optional (Int, Int, Int, Int, Int)
  absent : Optional (Int, Int, Int, Int, Int) is None
  idle
    NoIdleProgram then absent
    IdleFiles files then idle-demand (files, (key, window))

# TK-DEC-615. A later grant can replace an idle interval, even if
# the last metadata read left too few tickets for the next window.
unused-interval? is fn (
  (target : MemberTarget, object : Int, id : Int, grants : List (Int, Int), next : Int, stop : Int, space : Int, mapping : ProgramMap),
  interval : (Int, Int)
) -> Boolean
  (fresh-program-grant? (target, interval)) and (outside-grants? (grants, interval))

clear-of-file? is fn (file : ProgramBacking, interval : (Int, Int)) -> Boolean
  file
    NoProgramBacking then true
    PrivateBacking fields then unused-interval? (fields, interval)

renew-backing is fn (
  (target : MemberTarget, object : Int, id : Int, grants : List (Int, Int), next : Int, stop : Int, space : Int, mapping : ProgramMap),
  (owner : (Int, Int), remaining : (Int, Int), interval : (Int, Int))
) -> ProgramBacking
  ((object, id) = owner) and ((next, stop) = remaining)
    false then NoProgramBacking
    true then with-grant ((target, object, id, grants, space, mapping), interval)

with-grant is fn (
  (target : MemberTarget, object : Int, id : Int, grants : List (Int, Int), space : Int, mapping : ProgramMap),
  (first : Int, stop : Int)
) -> ProgramBacking
  history is grants append (first, stop)
  PrivateBacking (target, object, id, history, first, stop, space, mapping)

replace-grant is fn (file : ProgramBacking, proposal : ((Int, Int), (Int, Int), (Int, Int))) -> ProgramBacking
  file
    NoProgramBacking then NoProgramBacking
    PrivateBacking fields then renew-backing (fields, proposal)

renew-other is fn (file : ProgramBacking, renewed : ProgramBacking) -> IdleProgram
  renewed
    NoProgramBacking then NoIdleProgram
    PrivateBacking fields then IdleFiles (file, renewed)

renew-one is fn (
  (file : ProgramBacking, peer : ProgramBacking),
  proposal : ((Int, Int), (Int, Int), (Int, Int))
) -> IdleProgram
  renewed is replace-grant (file, proposal)
  renewed
    PrivateBacking fields then IdleFiles (renewed, peer)
    NoProgramBacking then renew-other (file, replace-grant (peer, proposal))

positive-grant? is fn ((first : Int, stop : Int)) -> Boolean
  (first > 0) and (first < stop)

renew-files is fn (
  (file : ProgramBacking, peer : ProgramBacking),
  (owner : (Int, Int), remaining : (Int, Int), interval : (Int, Int))
) -> IdleProgram
  free is (clear-of-file? (file, interval)) and (clear-of-file? (peer, interval))
  (positive-grant? interval) and free
    false then NoIdleProgram
    true then renew-one ((file, peer), (owner, remaining, interval))

renew-verified is fn (
  (idle : IdleProgram, current : (List (Int, Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int)), List (Int, Int, Int))),
  proposal : ((Int, Int), (Int, Int), (Int, Int))
) -> IdleProgram
  empty? (program-idle-versions (idle, current))
    true then NoIdleProgram
    false then replace-idle-grant (idle, proposal)

replace-idle-grant is fn (idle : IdleProgram, proposal : ((Int, Int), (Int, Int), (Int, Int))) -> IdleProgram
  idle
    NoIdleProgram then NoIdleProgram
    IdleFiles files then renew-files (files, proposal)

pub program-storage-renew is fn (
  (storage : ProgramStorage, current : (List (Int, Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int)), List (Int, Int, Int))),
  proposal : ((Int, Int), (Int, Int), (Int, Int))
) -> ProgramStorage
  program-idle-storage (renew-verified ((program-storage-idle storage, current), proposal))

# TK-DEC-622. A grant changes neither the views nor the peer's
# cursor. The second check sees both histories and the first grant.
renewal-description is fn ((owner : (Int, Int), remaining : (Int, Int), interval : (Int, Int))) -> Int
  description-number owner

description-number is fn ((object : Int, id : Int)) -> Int
  id

pub program-idle-renew-pair is fn (
  (idle : IdleProgram, current : (List (Int, Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int)), List (Int, Int, Int))),
  (left : ((Int, Int), (Int, Int), (Int, Int)), right : ((Int, Int), (Int, Int), (Int, Int)))
) -> IdleProgram
  (renewal-description left) = (renewal-description right)
    true then NoIdleProgram
    false then replace-idle-grant (renew-verified ((idle, current), left), right)

# TK-DEC-625. A short grant is retired in full. An adequate one,
# including a zero-ticket hole, consumes none of the new interval.
replacement-size is fn ((object : Int, id : Int, next : Int, stop : Int, count : Int)) -> Int
  count <= (stop - next)
    true then 0
    false then count

cover-window is fn (
  (idle : IdleProgram, first : Int, end : Int),
  (object : Int, id : Int, next : Int, stop : Int, count : Int)
) -> IdleProgram
  first = end
    true then idle
    false then replace-idle-grant (idle, ((object, id), (next, stop), (first, end)))

# TK-DEC-630. Report only a fully assigned prefix. Keep the proposed
# grants and version order until the owner confirms the reservation.
pub ProgramAllocation is Union
  NoProgramAllocation
  ProposedAllocation : (IdleProgram, (Int, Int, Int), List (Int, Int, Int))

propose-allocation is fn (
  idle : IdleProgram, (bounds : (Int, Int, Int), versions : List (Int, Int, Int))
) -> ProgramAllocation
  idle
    NoIdleProgram then NoProgramAllocation
    IdleFiles files then ProposedAllocation (idle, bounds, versions)

allocation-files is fn ((idle : IdleProgram, bounds : (Int, Int, Int), versions : List (Int, Int, Int))) -> IdleProgram
  idle

covered-files is fn (allocation : ProgramAllocation) -> IdleProgram
  allocation
    NoProgramAllocation then NoIdleProgram
    ProposedAllocation fields then allocation-files fields

cover-windows is fn (
  (idle : IdleProgram, first : Int, stop : Int, versions : List (Int, Int, Int)),
  (left : (Int, Int, Int, Int, Int), right : (Int, Int, Int, Int, Int))
) -> ProgramAllocation
  middle is first + (replacement-size left)
  end is middle + (replacement-size right)
  (first > 0) and (end <= stop)
    false then NoProgramAllocation
    true then propose-allocation (cover-window ((cover-window ((idle, first, middle), left), middle, end), right), ((first, end, stop), versions))

cover-peer is fn (
  (idle : IdleProgram, first : Int, stop : Int, versions : List (Int, Int, Int), left : (Int, Int, Int, Int, Int)),
  right : Optional (Int, Int, Int, Int, Int)
) -> ProgramAllocation
  right
    None then NoProgramAllocation
    Some other then cover-windows ((idle, first, stop, versions), (left, other))

cover-first is fn (
  (idle : IdleProgram, first : Int, stop : Int, versions : List (Int, Int, Int), peer : ((Int, Int), (Int, Int))),
  left : Optional (Int, Int, Int, Int, Int)
) -> IdleProgram
  left
    None then NoIdleProgram
    Some wanted then covered-files (cover-peer ((idle, first, stop, versions, wanted), observed-demand (idle, peer)))

window-description is fn ((owner : (Int, Int), window : (Int, Int))) -> Int
  description-number owner

pub program-idle-cover-pair is fn (
  (idle : IdleProgram, current : (List (Int, Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int)), List (Int, Int, Int))),
  (left : ((Int, Int), (Int, Int)), right : ((Int, Int), (Int, Int)), first : Int, stop : Int)
) -> IdleProgram
  versions is program-idle-versions (idle, current)
  (empty? versions) or ((window-description left) = (window-description right))
    true then NoIdleProgram
    false then cover-first ((idle, first, stop, versions, right), observed-demand (idle, left))

# TK-DEC-628. Match both optional files against the entire ordered
# observation. The two maps may be in the opposite storage order.
span-version is fn (
  (object : Int, id : Int, size : Int, page : Int, limit : Int, spans : List (Int, Int))
) -> (Int, Int, Int)
  (object, id, size)

span-rules is fn (
  (object : Int, id : Int, size : Int, page : Int, limit : Int, spans : List (Int, Int))
) -> (Int, Int)
  (page, limit)

span-demand is fn (
  idle : IdleProgram,
  (object : Int, id : Int, size : Int, page : Int, limit : Int, spans : List (Int, Int))
) -> Optional (Int, Int, Int, Int, Int)
  retained-demand (idle, ((object, id), SplitSpans (page, limit, spans)))

cover-single is fn (
  (idle : IdleProgram, first : Int, stop : Int, versions : List (Int, Int, Int)), row : (Int, Int, Int, Int, Int)
) -> ProgramAllocation
  end is first + (replacement-size row)
  end <= stop
    false then NoProgramAllocation
    true then propose-allocation (cover-window ((idle, first, end), row), ((first, end, stop), versions))

cover-direct is fn (
  (idle : IdleProgram, first : Int, stop : Int, versions : List (Int, Int, Int)),
  demand : Optional (Int, Int, Int, Int, Int)
) -> ProgramAllocation
  demand
    None then NoProgramAllocation
    Some row then cover-single ((idle, first, stop, versions), row)

cover-both is fn (
  (idle : IdleProgram, first : Int, stop : Int, versions : List (Int, Int, Int), peer : (Int, Int, Int, Int, Int, List (Int, Int))),
  demand : Optional (Int, Int, Int, Int, Int)
) -> ProgramAllocation
  demand
    None then NoProgramAllocation
    Some row then cover-peer ((idle, first, stop, versions, row), span-demand (idle, peer))

cover-matching is fn (
  (idle : IdleProgram, first : Int, stop : Int, versions : List (Int, Int, Int)),
  (main : (Int, Int, Int, Int, Int, List (Int, Int)), peer : (Int, Int, Int, Int, Int, List (Int, Int)))
) -> ProgramAllocation
  empty : List (Int, Int, Int) is Empty
  expected is empty append (span-version main) append (span-version peer)
  (expected = versions) and ((span-rules main) = (span-rules peer))
    false then NoProgramAllocation
    true then cover-both ((idle, first, stop, versions, peer), span-demand (idle, main))

cover-plan is fn (
  (idle : IdleProgram, first : Int, stop : Int, versions : List (Int, Int, Int)),
  (main : (Int, Int, Int, Int, Int, List (Int, Int)), peer : Optional (Int, Int, Int, Int, Int, List (Int, Int)))
) -> ProgramAllocation
  peer
    None then cover-main ((idle, first, stop, versions), main)
    Some other then cover-matching ((idle, first, stop, versions), (main, other))

cover-main is fn (
  (idle : IdleProgram, first : Int, stop : Int, versions : List (Int, Int, Int)),
  main : (Int, Int, Int, Int, Int, List (Int, Int))
) -> ProgramAllocation
  empty : List (Int, Int, Int) is Empty
  versions = (empty append (span-version main))
    false then NoProgramAllocation
    true then cover-direct ((idle, first, stop, versions), span-demand (idle, main))

cover-sources is fn (
  (idle : IdleProgram, first : Int, stop : Int, versions : List (Int, Int, Int)),
  sources : Record (main : Optional (Int, Int, Int, Int, Int, List (Int, Int)), interpreter : Optional (Int, Int, Int, Int, Int, List (Int, Int)))
) -> ProgramAllocation
  sources main
    None then NoProgramAllocation
    Some main then cover-plan ((idle, first, stop, versions), (main, sources interpreter))

pub program-idle-allocate-spans is fn (
  (idle : IdleProgram, current : (List (Int, Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int)), List (Int, Int, Int))),
  (sources : Record (main : Optional (Int, Int, Int, Int, Int, List (Int, Int)), interpreter : Optional (Int, Int, Int, Int, Int, List (Int, Int))), first : Int, stop : Int)
) -> ProgramAllocation
  (first > 0) and (first <= stop)
    false then NoProgramAllocation
    true then cover-sources ((idle, first, stop, program-idle-versions (idle, current)), sources)

allocation-interval is fn ((idle : IdleProgram, bounds : (Int, Int, Int), versions : List (Int, Int, Int))) -> Optional (Int, Int, Int)
  Some bounds

pub program-allocation-interval is fn (allocation : ProgramAllocation) -> Optional (Int, Int, Int)
  absent : Optional (Int, Int, Int) is None
  allocation
    NoProgramAllocation then absent
    ProposedAllocation fields then allocation-interval fields

reservation-matches? is fn (observed : Optional (Int, Int, Int), bounds : (Int, Int, Int)) -> Boolean
  observed
    None then false
    Some reserved then reserved = bounds

allocation-current? is fn (
  (idle : IdleProgram, bounds : (Int, Int, Int), versions : List (Int, Int, Int)),
  current : (List (Int, Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int)), List (Int, Int, Int))
) -> Boolean
  (not (empty? versions)) and ((program-idle-versions (idle, current)) = versions)

confirm-allocation is fn (
  (idle : IdleProgram, bounds : (Int, Int, Int), versions : List (Int, Int, Int)),
  (current : (List (Int, Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int)), List (Int, Int, Int)), observed : Optional (Int, Int, Int))
) -> IdleProgram
  (reservation-matches? (observed, bounds)) and (allocation-current? ((idle, bounds, versions), current))
    false then NoIdleProgram
    true then idle

pub program-allocation-confirm is fn (
  allocation : ProgramAllocation,
  reply : ((List (Int, Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int)), List (Int, Int, Int)), Optional (Int, Int, Int))
) -> IdleProgram
  allocation
    NoProgramAllocation then NoIdleProgram
    ProposedAllocation fields then confirm-allocation (fields, reply)

# TK-DEC-633. Use only checked file views to select a single queue.
view-device is fn (
  (device : Int, media : Int, base : Int, span : Int, inode : Int, generation : Int, size : Int, mode : Int, links : Int)
) -> (Int, Int)
  (device, media)

program-device is fn (
  (object : Int, id : Int, view : (Int, Int, Int, Int, Int, Int, Int, Int, Int))
) -> (Int, Int)
  view-device view

queue-interval is fn (
  (device : Int, media : Int), (first : Int, end : Int, stop : Int)
) -> Optional (Int, Int, Int, Int, Int)
  Some (device, media, first, end, stop)

shared-queue is fn (
  (first : (Int, Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int)), rest : List (Int, Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int))),
  bounds : (Int, Int, Int)
) -> Optional (Int, Int, Int, Int, Int)
  absent : Optional (Int, Int, Int, Int, Int) is None
  source is program-device first
  shared is rest fold true { ok, row } ok and ((program-device row) = source)
  shared
    false then absent
    true then queue-interval (source, bounds)

queue-views is fn (
  views : List (Int, Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int)), bounds : (Int, Int, Int)
) -> Optional (Int, Int, Int, Int, Int)
  absent : Optional (Int, Int, Int, Int, Int) is None
  views
    Empty then absent
    Entry (first, rest) then shared-queue ((first, rest), bounds)

queue-request is fn (
  (idle : IdleProgram, bounds : (Int, Int, Int), order : List (Int, Int, Int)),
  (views : List (Int, Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int)), versions : List (Int, Int, Int))
) -> Optional (Int, Int, Int, Int, Int)
  absent : Optional (Int, Int, Int, Int, Int) is None
  allocation-current? ((idle, bounds, order), (views, versions))
    false then absent
    true then queue-views (views, bounds)

pub program-allocation-request is fn (
  allocation : ProgramAllocation,
  current : (List (Int, Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int)), List (Int, Int, Int))
) -> Optional (Int, Int, Int, Int, Int)
  absent : Optional (Int, Int, Int, Int, Int) is None
  allocation
    NoProgramAllocation then absent
    ProposedAllocation fields then queue-request (fields, current)

queue-confirmed? is fn (
  expected : (Int, Int, Int, Int, Int), receipt : Optional (Int, Int, Int, Int, Int)
) -> Boolean
  receipt
    None then false
    Some observed then observed = expected

queue-accepted? is fn (
  requested : Optional (Int, Int, Int, Int, Int), receipt : Optional (Int, Int, Int, Int, Int)
) -> Boolean
  requested
    None then false
    Some expected then queue-confirmed? (expected, receipt)

pub program-allocation-accept is fn (
  allocation : ProgramAllocation,
  (current : (List (Int, Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int)), List (Int, Int, Int)), receipt : Optional (Int, Int, Int, Int, Int))
) -> IdleProgram
  queue-accepted? (program-allocation-request (allocation, current), receipt)
    false then NoIdleProgram
    true then covered-files allocation

pub program-idle-cover-spans is fn (
  (idle : IdleProgram, current : (List (Int, Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int)), List (Int, Int, Int))),
  (sources : Record (main : Optional (Int, Int, Int, Int, Int, List (Int, Int)), interpreter : Optional (Int, Int, Int, Int, Int, List (Int, Int))), first : Int, stop : Int)
) -> IdleProgram
  covered-files (program-idle-allocate-spans ((idle, current), (sources, first, stop)))

# TK-DEC-680. Reserve only the blocks needed for this metadata
# read. Keep the full format ticket even when the file is short.
pub MetadataAllocation is Union
  NoMetadataAllocation
  PendingMetadata : ((Int, Int, Int, Int, Int), ProgramAllocation)

private-count is fn (size : Int, (offset : Int, count : Int)) -> Int
  count < (size - offset)
    true then count
    false then size - offset

metadata-demand is fn (
  (idle : IdleProgram, selected : Int, description : Int, size : Int),
  (tag : Int, object : Int, id : Int, offset : Int, count : Int)
) -> Optional (Int, Int, Int, Int, Int)
  absent : Optional (Int, Int, Int, Int, Int) is None
  amount is private-count (size, (offset, count))
  matches is (selected = object) and (description = id)
  matches and ((offset >= 0) and (amount > 0))
    false then absent
    true then observed-demand (idle, ((object, id), (offset, amount)))

metadata-window is fn (
  (idle : IdleProgram, issued : (Int, Int, Int, Int, Int)),
  (object : Int, id : Int, size : Int)
) -> Optional (Int, Int, Int, Int, Int)
  metadata-demand ((idle, object, id, size), issued)

metadata-offer is fn (
  (idle : IdleProgram, first : Int, stop : Int, issued : (Int, Int, Int, Int, Int)),
  versions : List (Int, Int, Int)
) -> MetadataAllocation
  versions
    Empty then NoMetadataAllocation
    Entry (main, rest) then selected-metadata ((idle, first, stop, versions), (issued, rest fold main { prior, row } row))

selected-metadata is fn (
  (idle : IdleProgram, first : Int, stop : Int, versions : List (Int, Int, Int)),
  (issued : (Int, Int, Int, Int, Int), selected : (Int, Int, Int))
) -> MetadataAllocation
  demand is metadata-window ((idle, issued), selected)
  allocation is cover-direct ((idle, first, stop, versions), demand)
  allocation
    NoProgramAllocation then NoMetadataAllocation
    ProposedAllocation fields then PendingMetadata (issued, allocation)

pub program-idle-allocate-read is fn (
  (idle : IdleProgram, views : List (Int, Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int))),
  (read : Record (ticket : Optional (Int, Int, Int, Int, Int), versions : List (Int, Int, Int)), first : Int, stop : Int)
) -> MetadataAllocation
  (first > 0) and (first <= stop)
    false then NoMetadataAllocation
    true then allocate-metadata ((idle, first, stop, program-idle-versions (idle, (views, read versions))), read ticket)

allocate-metadata is fn (
  (idle : IdleProgram, first : Int, stop : Int, versions : List (Int, Int, Int)),
  ticket : Optional (Int, Int, Int, Int, Int)
) -> MetadataAllocation
  ticket
    None then NoMetadataAllocation
    Some issued then metadata-offer ((idle, first, stop, issued), versions)

matching-metadata is fn (
  (issued : (Int, Int, Int, Int, Int), allocation : ProgramAllocation),
  ticket : Optional (Int, Int, Int, Int, Int)
) -> ProgramAllocation
  ticket
    None then NoProgramAllocation
    Some observed then checked-metadata (allocation, issued = observed)

checked-metadata is fn (allocation : ProgramAllocation, matches : Boolean) -> ProgramAllocation
  matches
    true then allocation
    false then NoProgramAllocation

metadata-allocation is fn (
  offer : MetadataAllocation, ticket : Optional (Int, Int, Int, Int, Int)
) -> ProgramAllocation
  offer
    NoMetadataAllocation then NoProgramAllocation
    PendingMetadata fields then matching-metadata (fields, ticket)

pub program-read-reservation is fn (
  offer : MetadataAllocation, (views : List (Int, Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int)), read : Record (ticket : Optional (Int, Int, Int, Int, Int), versions : List (Int, Int, Int)))
) -> Optional (Int, Int, Int, Int, Int)
  program-allocation-request (metadata-allocation (offer, read ticket), (views, read versions))

pub program-read-accept is fn (
  offer : MetadataAllocation,
  (views : List (Int, Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int)), read : Record (ticket : Optional (Int, Int, Int, Int, Int), versions : List (Int, Int, Int)), receipt : Optional (Int, Int, Int, Int, Int))
) -> IdleProgram
  program-allocation-accept (metadata-allocation (offer, read ticket), ((views, read versions), receipt))

program-count is fn (
  (device : Int, generation : Int, base : Int, span : Int, number : Int, version : Int, size : Int, mode : Int, links : Int),
  (offset : Int, count : Int)
) -> Int
  private-count (size, (offset, count))

program-window? is fn (
  (tag : Int, object : Int, description : Int, offset : Int, count : Int),
  (selected : Int, id : Int, owner : Int, view : (Int, Int, Int, Int, Int, Int, Int, Int, Int), start : Int, amount : Int)
) -> Boolean
  same is (object = selected) and ((description = id) and (id = owner))
  same and ((offset = start) and (amount = (program-count (view, (offset, count)))))

program-window-load is fn (
  (target : MemberTarget, mapping : ProgramMap, id : Int, view : (Int, Int, Int, Int, Int, Int, Int, Int, Int), offset : Int, amount : Int),
  (next : Int, stop : Int, space : Int)
) -> FileLoad
  mapping
    InitialProgramMap then start-open-window ((target, id, view, offset, amount), (next, stop, space))
    VerifiedProgramMap retained then next-open-window ((target, retained, id, next, stop, space), (id, view, offset, amount))

begin-program-read is fn (
  (target : MemberTarget, object : Int, id : Int, grants : List (Int, Int), next : Int, stop : Int, space : Int, mapping : ProgramMap, peer : ProgramBacking, ticket : (Int, Int, Int, Int, Int)),
  (owner : Int, view : (Int, Int, Int, Int, Int, Int, Int, Int, Int), offset : Int, amount : Int)
) -> ProgramTransfer
  valid is program-window? (ticket, (object, id, owner, view, offset, amount))
  valid
    false then NoProgramTransfer
    true then serving-program (program-window-load ((target, mapping, id, view, offset, amount), (next, stop, space)), (ticket, grants, peer))

serving-program is fn (load : FileLoad, (ticket : (Int, Int, Int, Int, Int), grants : List (Int, Int), peer : ProgramBacking)) -> ProgramTransfer
  load
    NoFileLoad then NoProgramTransfer
    otherwise TransferringProgram (unconfirmed-file load, ticket, grants, peer)

requested-program-read is fn (
  (target : MemberTarget, object : Int, id : Int, grants : List (Int, Int), next : Int, stop : Int, space : Int, mapping : ProgramMap),
  (peer : ProgramBacking, ticket : (Int, Int, Int, Int, Int), request : Optional (Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int))
) -> ProgramTransfer
  request
    None then NoProgramTransfer
    Some window then begin-program-read ((target, object, id, grants, next, stop, space, mapping, peer, ticket), window)

backing-owner? is fn (
  (target : MemberTarget, object : Int, id : Int, grants : List (Int, Int), next : Int, stop : Int, space : Int, mapping : ProgramMap),
  (tag : Int, selected : Int, owner : Int, offset : Int, amount : Int)
) -> Boolean
  id = owner

select-backing is fn (
  (file : ProgramBacking, peer : ProgramBacking),
  (ticket : (Int, Int, Int, Int, Int), request : Optional (Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int))
) -> ProgramTransfer
  file
    NoProgramBacking then NoProgramTransfer
    PrivateBacking fields then dispatch-program-read ((file, peer, backing-owner? (fields, ticket)), (ticket, request))

dispatch-program-read is fn (
  (file : ProgramBacking, peer : ProgramBacking, selected : Boolean),
  (ticket : (Int, Int, Int, Int, Int), request : Optional (Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int))
) -> ProgramTransfer
  selected
    true then selected-program-read ((file, peer), (ticket, request))
    false then selected-program-read ((peer, file), (ticket, request))

selected-program-read is fn (
  (file : ProgramBacking, peer : ProgramBacking),
  (ticket : (Int, Int, Int, Int, Int), request : Optional (Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int))
) -> ProgramTransfer
  file
    NoProgramBacking then NoProgramTransfer
    PrivateBacking fields then requested-program-read (fields, (peer, ticket, request))

idle-program-read is fn (
  (idle : IdleProgram, ticket : (Int, Int, Int, Int, Int)),
  request : Optional (Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int)
) -> ProgramTransfer
  idle
    IdleFiles files then select-backing (files, (ticket, request))
    otherwise NoProgramTransfer

pending-program-read is fn (
  (idle : IdleProgram, ticket : Optional (Int, Int, Int, Int, Int)),
  request : Optional (Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int)
) -> ProgramTransfer
  ticket
    None then NoProgramTransfer
    Some original then idle-program-read ((idle, original), request)

start-program-transfer is fn (
  idle : IdleProgram,
  (answer : Record (ticket : Optional (Int, Int, Int, Int, Int), bytes : Optional List Int), request : Optional (Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int))
) -> ProgramTransfer
  answer bytes
    None then pending-program-read ((idle, answer ticket), request)
    Some bytes then NoProgramTransfer

pub program-storage-start is fn (
  storage : ProgramStorage,
  (answer : Record (ticket : Optional (Int, Int, Int, Int, Int), bytes : Optional List Int), request : Optional (Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int))
) -> ProgramStorage
  program-transfer-storage (start-program-transfer (program-storage-idle storage, (answer, request)))

program-collection is fn ((collection : FileCollection, ticket : (Int, Int, Int, Int, Int), grants : List (Int, Int), peer : ProgramBacking)) -> FileCollection
  collection

stored-collection is fn (storage : ProgramStorage) -> FileCollection
  storage
    ServingProgram fields then program-collection fields
    otherwise unconfirmed-file NoFileLoad

pub program-storage-load is fn (storage : ProgramStorage) -> FileLoad
  file-collected-load (stored-collection storage)

return-program-block is fn (
  (collection : FileCollection, ticket : (Int, Int, Int, Int, Int), grants : List (Int, Int), peer : ProgramBacking),
  report : Record (waiting : Boolean, delivered : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, List Int))
) -> ProgramTransfer
  serving-program (file-load-return (file-collected-load collection, report), (ticket, grants, peer))

pub program-storage-return is fn (
  storage : ProgramStorage,
  report : Record (waiting : Boolean, delivered : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, List Int))
) -> ProgramStorage
  storage
    ServingProgram fields then program-transfer-storage (return-program-block (fields, report))
    otherwise NoProgramStorage

# TK-DEC-616. Only the active load changes between deliveries. Keep
# the peer and grant history outside the fold, including on failure.
pub ProgramDeliveries is Union
  ReturnedBlocks : (ProgramStorage, Optional ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int)))

# TK-DEC-618. Keep both observations with the result of this window.
# A pending request alone never establishes that a delivery succeeded.
pub ProgramWindow is Union
  ProgramWindowResult : (ProgramTransfer, Optional ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int)), Optional ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int)))

restore-program-load is fn (
  (load : FileLoad, prior : Optional ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int))),
  (initial : Optional ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int)), ticket : (Int, Int, Int, Int, Int), grants : List (Int, Int), peer : ProgramBacking)
) -> ProgramWindow
  ProgramWindowResult (serving-program (load, (ticket, grants, peer)), initial, prior)

apply-program-deliveries is fn (
  (collection : FileCollection, ticket : (Int, Int, Int, Int, Int), grants : List (Int, Int), peer : ProgramBacking),
  deliveries : List ((Int, Int, Int, Int, Int, Int), Int, Int, Int, List Int)
) -> ProgramWindow
  absent : Optional ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int)) is None
  first is file-collected-load collection
  initial is (first, absent)
  result is deliveries fold initial { (load, prior), delivery } (file-load-return (load, (waiting is false, delivered is Some delivery)), file-load-request load)
  restore-program-load (result, (file-load-request first, ticket, grants, peer))

window-deliveries is fn (
  (transfer : ProgramTransfer, initial : Optional ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int)), prior : Optional ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int)))
) -> ProgramDeliveries
  ReturnedBlocks (program-transfer-storage transfer, prior)

program-deliveries is fn (window : ProgramWindow) -> ProgramDeliveries
  window
    ProgramWindowResult fields then window-deliveries fields

nonempty-program-deliveries is fn (
  storage : ProgramStorage,
  deliveries : List ((Int, Int, Int, Int, Int, Int), Int, Int, Int, List Int)
) -> ProgramDeliveries
  absent : Optional ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int)) is None
  storage
    ServingProgram fields then program-deliveries (apply-program-deliveries (fields, deliveries))
    otherwise ReturnedBlocks (NoProgramStorage, absent)

pub program-storage-deliveries is fn (
  storage : ProgramStorage,
  deliveries : List ((Int, Int, Int, Int, Int, Int), Int, Int, Int, List Int)
) -> ProgramDeliveries
  absent : Optional ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int)) is None
  empty? deliveries
    true then ReturnedBlocks (storage, absent)
    false then nonempty-program-deliveries (storage, deliveries)

delivered-storage is fn ((storage : ProgramStorage, prior : Optional ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int)))) -> ProgramStorage
  storage

pub program-delivery-storage is fn (result : ProgramDeliveries) -> ProgramStorage
  result
    ReturnedBlocks fields then delivered-storage fields

delivered-request is fn (
  (storage : ProgramStorage, prior : Optional ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int)))
) -> Optional ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int))
  prior

pub program-delivery-request is fn (result : ProgramDeliveries) -> Optional ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int))
  result
    ReturnedBlocks fields then delivered-request fields

pub program-idle-window is fn (
  idle : IdleProgram,
  (answer : Record (ticket : Optional (Int, Int, Int, Int, Int), bytes : Optional List Int),
   request : Optional (Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int),
   deliveries : List ((Int, Int, Int, Int, Int, Int), Int, Int, Int, List Int))
) -> ProgramWindow
  absent : Optional ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int)) is None
  start-program-transfer (idle, (answer, request))
    NoProgramTransfer then ProgramWindowResult (NoProgramTransfer, absent, absent)
    TransferringProgram fields then apply-program-deliveries (fields, deliveries)

pub program-storage-window is fn (
  storage : ProgramStorage,
  (answer : Record (ticket : Optional (Int, Int, Int, Int, Int), bytes : Optional List Int),
   request : Optional (Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int),
   deliveries : List ((Int, Int, Int, Int, Int, Int), Int, Int, Int, List Int))
) -> ProgramWindow
  program-idle-window (program-storage-idle storage, (answer, request, deliveries))

window-transfer is fn (
  (transfer : ProgramTransfer, initial : Optional ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int)), prior : Optional ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int)))
) -> ProgramTransfer
  transfer

pub program-window-transfer is fn (window : ProgramWindow) -> ProgramTransfer
  window
    ProgramWindowResult fields then window-transfer fields

pub program-window-storage is fn (window : ProgramWindow) -> ProgramStorage
  program-transfer-storage (program-window-transfer window)

transfer-collection is fn (transfer : ProgramTransfer) -> FileCollection
  transfer
    TransferringProgram fields then program-collection fields
    otherwise unconfirmed-file NoFileLoad

window-report is fn (
  (transfer : ProgramTransfer, initial : Optional ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int)), prior : Optional ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int)))
) -> Record (initial : Optional ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int)), prior : Optional ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int)), piece : Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, List Int))
  (initial is initial, prior is prior, piece is file-load-piece (file-collected-load (transfer-collection transfer)))

pub program-window-report is fn (
  window : ProgramWindow
) -> Record (initial : Optional ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int)), prior : Optional ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int)), piece : Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, List Int))
  window
    ProgramWindowResult fields then window-report fields

collect-program-piece is fn (
  (collection : FileCollection, ticket : (Int, Int, Int, Int, Int), grants : List (Int, Int), peer : ProgramBacking),
  report : (Optional (Int, Int, Int), Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, List Int), Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int))
) -> ProgramTransfer
  TransferringProgram (file-load-collect (file-collected-load collection, report), ticket, grants, peer)

pub program-transfer-collect is fn (
  transfer : ProgramTransfer,
  report : (Optional (Int, Int, Int), Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, List Int), Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int))
) -> ProgramTransfer
  transfer
    TransferringProgram fields then collect-program-piece (fields, report)
    otherwise NoProgramTransfer

pub program-storage-collect is fn (
  storage : ProgramStorage,
  report : (Optional (Int, Int, Int), Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, List Int), Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int))
) -> ProgramStorage
  program-transfer-storage (program-transfer-collect (program-storage-transfer storage, report))

pub program-transfer-reply is fn (
  transfer : ProgramTransfer
) -> (Optional (Int, Int, Int), Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, List Int), Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int))
  file-collection-reply (transfer-collection transfer)

pub program-storage-reply is fn (
  storage : ProgramStorage
) -> (Optional (Int, Int, Int), Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, List Int), Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int))
  file-collection-reply (stored-collection storage)

program-suffix? is fn (
  (id : Int, offset : Int, amount : Int, data : List Int),
  (view : (Int, Int, Int, Int, Int, Int, Int, Int, Int), start : Int, bytes : List Int)
) -> Boolean
  at is start - offset
  exact is (amount = (entry-count data)) and ((at >= 0) and ((at + (entry-count bytes)) = amount))
  exact
    false then false
    true then (data select-index (at .. amount)) = bytes

program-delivered? is fn (
  (id : Int, offset : Int, amount : Int),
  (data : List Int, receipt : Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, List Int))
) -> Boolean
  receipt
    None then false
    Some piece then program-suffix? ((id, offset, amount, data), piece)

resume-program is fn (
  (target : MemberTarget, retained : FileMap, next : Int, stop : Int, space : Int, key : (Int, Int, Int), receipt : Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, List Int)),
  (object : Int, data : List Int, grants : List (Int, Int), peer : ProgramBacking)
) -> IdleProgram
  program-delivered? (key, (data, receipt))
    false then NoIdleProgram
    true then IdleFiles (PrivateBacking (target, object, collected-owner key, grants, next, stop, space, VerifiedProgramMap retained), peer)

completed-program is fn (
  (collection : FileCollection, data : List Int, grants : List (Int, Int), peer : ProgramBacking),
  (tag : Int, object : Int, id : Int, offset : Int, count : Int)
) -> IdleProgram
  collection
    FinalCollection fields then resume-program (fields, (object, data, grants, peer))
    otherwise NoIdleProgram

confirm-program-ticket is fn (
  (collection : FileCollection, ticket : (Int, Int, Int, Int, Int), grants : List (Int, Int), peer : ProgramBacking), (observed : (Int, Int, Int, Int, Int), data : List Int)
) -> IdleProgram
  ticket = observed
    false then NoIdleProgram
    true then completed-program ((collection, data, grants, peer), ticket)

confirm-program-answer is fn (
  transfer : ProgramTransfer, (observed : (Int, Int, Int, Int, Int), data : List Int)
) -> IdleProgram
  transfer
    TransferringProgram fields then confirm-program-ticket (fields, (observed, data))
    otherwise NoIdleProgram

confirm-program-bytes is fn (
  (transfer : ProgramTransfer, observed : (Int, Int, Int, Int, Int)), bytes : Optional List Int
) -> IdleProgram
  bytes
    None then NoIdleProgram
    Some data then confirm-program-answer (transfer, (observed, data))

pub program-transfer-finish is fn (
  transfer : ProgramTransfer, answer : Record (ticket : Optional (Int, Int, Int, Int, Int), bytes : Optional List Int)
) -> IdleProgram
  answer ticket
    None then NoIdleProgram
    Some observed then confirm-program-bytes ((transfer, observed), answer bytes)

pub program-idle-finish is fn (
  storage : ProgramStorage, answer : Record (ticket : Optional (Int, Int, Int, Int, Int), bytes : Optional List Int)
) -> IdleProgram
  program-transfer-finish (program-storage-transfer storage, answer)

pub program-storage-finish is fn (
  storage : ProgramStorage, answer : Record (ticket : Optional (Int, Int, Int, Int, Int), bytes : Optional List Int)
) -> ProgramStorage
  program-idle-storage (program-idle-finish (storage, answer))

# TK-DEC-565 and TK-DEC-567. Only the namespace can select the root.
# Keep the prior request, replacement and untouched tail together.
StatLinkStep is Union
  StatFollowed : ((Int, List Int, Boolean, Int), List Int, List Int)

pub StatFollow is Union
  NoStatFollow
  StatLinkLimit
  StatLinkSearch : (ComponentLoad, (Int, List Int, Boolean, Int), StatLinkStep)
  StatLinkAbsolute : (List Int, StatLinkStep)

stat-restarted is fn (
  next : ComponentLoad, (request : (Int, List Int, Boolean, Int), step : StatLinkStep)
) -> StatFollow
  component-request next
    None then NoStatFollow
    Some selection then StatLinkSearch (next, request, step)

stat-restart-name is fn (
  start : WalkStart,
  (load : ComponentLoad, tickets : List Int, request : (Int, List Int, Boolean, Int), step : StatLinkStep)
) -> StatFollow
  start
    NoWalkStart then NoStatFollow
    ReadyDirectory origin then stat-restarted (resume-component (load, first-block (origin, tickets)), (request, step))

stat-redirect-to is fn (
  (owner : Int, path : List Int, follow : Boolean, remaining : Int), suffix : List Int
) -> (Int, List Int, Boolean, Int)
  (owner, suffix, follow, remaining - 1)

stat-relative-link is fn (
  (entry : WalkEntry, tickets : List Int, load : ComponentLoad, prior : (Int, List Int, Boolean, Int), text : List Int, tail : List Int),
  name : Optional List Int
) -> StatFollow
  replacement is (directory-prefix (entry-path entry)) concat text
  request is stat-redirect-to (prior, replacement concat tail)
  step is StatFollowed (prior, replacement, tail)
  name
    None then NoStatFollow
    Some key then stat-restart-name (restart-directory (entry, StatName (key, request)), (load, tickets, request, step))

stat-link-kind is fn (
  (entry : WalkEntry, tickets : List Int),
  (load : ComponentLoad, prior : (Int, List Int, Boolean, Int), text : List Int, tail : List Int)
) -> StatFollow
  text
    Empty then NoStatFollow
    Entry (first, rest) then stat-link-start ((entry, tickets, first), (load, prior, text, tail))

stat-link-start is fn (
  (entry : WalkEntry, tickets : List Int, first : Int),
  (load : ComponentLoad, prior : (Int, List Int, Boolean, Int), text : List Int, tail : List Int)
) -> StatFollow
  first = 47
    true then StatLinkAbsolute (tickets, StatFollowed (prior, text, tail))
    false then stat-relative-link ((entry, tickets, load, prior, text, tail), filesystems ext4-directory relative-name text)

stat-expand-link is fn (
  (load : ComponentLoad, prior : (Int, List Int, Boolean, Int), text : List Int, tail : List Int), origin : LinkOrigin
) -> StatFollow
  origin
    NoLinkOrigin then NoStatFollow
    LinkParent parent then stat-link-kind (parent, (load, prior, text, tail))

stat-link-budget is fn (
  (load : ComponentLoad, text : List Int, tail : List Int),
  (owner : Int, path : List Int, follow : Boolean, remaining : Int)
) -> StatFollow
  prior is (owner, path, follow, remaining)
  remaining = 0
    true then StatLinkLimit
    false then stat-expand-link ((load, prior, text, tail), link-origin (component-target load))

stat-traverse-link is fn (
  (load : ComponentLoad, text : List Int, tail : List Int),
  (owner : Int, path : List Int, follow : Boolean, remaining : Int)
) -> StatFollow
  follow or (not (empty? tail))
    false then NoStatFollow
    true then stat-link-budget ((load, text, tail), (owner, path, follow, remaining))

stat-link-grant is fn (
  (load : ComponentLoad, expected : (Int, List Int, Boolean, Int), allowed : (Int, Int, Int, Int, Int, Int, Int, Int, Int)),
  (suffix : List Int, version : (Int, Int, Int, Int, Int, Int, Int, Int, Int), text : List Int)
) -> StatFollow
  version = allowed
    false then NoStatFollow
    true then stat-link-remainder ((load, text, expected), stat-remaining ((load, expected), Some suffix))

stat-link-remainder is fn (
  (load : ComponentLoad, text : List Int, expected : (Int, List Int, Boolean, Int)),
  remainder : Optional List Int
) -> StatFollow
  remainder
    None then NoStatFollow
    Some tail then stat-traverse-link ((load, text, tail), expected)

stat-link-selection is fn (
  load : ComponentLoad,
  (expected : (Int, List Int, Boolean, Int), allowed : (Int, Int, Int, Int, Int, Int, Int, Int, Int))
) -> StatFollow
  member-link (component-target load)
    NoMemberLink then NoStatFollow
    ShortLink fields then stat-link-grant ((load, expected, allowed), fields)

pub component-stat-follow is fn (
  load : ComponentLoad,
  (grant : Optional ((Int, List Int, Boolean, Int), (Int, Int, Int, Int, Int, Int, Int, Int, Int)), stable : Boolean)
) -> StatFollow
  stable
    false then NoStatFollow
    true then stat-link-authorized (load, grant)

stat-link-authorized is fn (
  load : ComponentLoad, grant : Optional ((Int, List Int, Boolean, Int), (Int, Int, Int, Int, Int, Int, Int, Int, Int))
) -> StatFollow
  grant
    None then NoStatFollow
    Some permission then stat-link-selection (load, permission)

stat-continued-request is fn ((load : ComponentLoad, request : (Int, List Int, Boolean, Int), step : StatLinkStep)) -> Optional (Int, List Int, Boolean, Int)
  Some request

pub stat-follow-request is fn (step : StatFollow) -> Optional (Int, List Int, Boolean, Int)
  absent : Optional (Int, List Int, Boolean, Int) is None
  step
    StatLinkSearch fields then stat-continued-request fields
    otherwise absent

stat-continued-load is fn ((load : ComponentLoad, request : (Int, List Int, Boolean, Int), step : StatLinkStep)) -> ComponentLoad
  load

pub stat-follow-load is fn (step : StatFollow) -> ComponentLoad
  step
    StatLinkSearch fields then stat-continued-load fields
    otherwise UnusableComponent

pub stat-follow-error is fn (step : StatFollow, exhausted : Int) -> Optional Int
  absent : Optional Int is None
  step
    StatLinkLimit then Some exhausted
    otherwise absent

stat-reply is fn (step : StatLinkStep) -> Optional ((Int, List Int, Boolean, Int), List Int, List Int)
  step
    StatFollowed fields then Some fields

stat-relative-reply is fn (
  (load : ComponentLoad, request : (Int, List Int, Boolean, Int), step : StatLinkStep)
) -> Optional ((Int, List Int, Boolean, Int), List Int, List Int)
  stat-reply step

stat-absolute-reply is fn (
  (tickets : List Int, step : StatLinkStep)
) -> Optional ((Int, List Int, Boolean, Int), List Int, List Int)
  stat-reply step

pub stat-continuation is fn (result : StatFollow) -> Optional ((Int, List Int, Boolean, Int), List Int, List Int)
  absent : Optional ((Int, List Int, Boolean, Int), List Int, List Int) is None
  result
    StatLinkSearch fields then stat-relative-reply fields
    StatLinkAbsolute fields then stat-absolute-reply fields
    otherwise absent

# TK-DEC-604. Retain the namespace request before the first block.
# No operation accepts a substitute walk for a completed search.
pub ProgramSearch is Union
  NoProgramSearch
  SearchingProgram : (ComponentLoad, (Int, Int, List Int), Int, (Int, List Int, Boolean, Int))

search-origin? is fn ((owner : Int, version : Int, path : List Int)) -> Boolean
  valid is path fold (not (empty? path)) { ok, b } ok and ((b > 0) and (b < 256))
  valid and ((owner > 0) and (version > 0))

search-allowance? is fn ((mount : Int, path : List Int, follow : Boolean, left : Int), initial : Int) -> Boolean
  follow and ((left >= 0) and (left <= initial))

# TK-DEC-701. Check the original namespace identity and delegation
# before asking the selected root for any directory block.
ProgramRequest is Union
  NoProgramRequest
  AdmittedRequest : ((Int, Int, List Int), Int, (Int, List Int, Boolean, Int))

program-request is fn (
  (origin : Optional (Int, Int, List Int), initial : Int, query : (Int, List Int, Boolean, Int))
) -> ProgramRequest
  origin
    None then NoProgramRequest
    Some key then admitted-request (key, initial, query)

admitted-request is fn (
  (origin : (Int, Int, List Int), initial : Int, query : (Int, List Int, Boolean, Int))
) -> ProgramRequest
  (search-origin? origin) and (search-allowance? (query, initial))
    false then NoProgramRequest
    true then AdmittedRequest (origin, initial, query)

requested-search is fn (
  request : Optional (Optional (Int, Int, List Int), Int, (Int, List Int, Boolean, Int))
) -> ProgramRequest
  request
    None then NoProgramRequest
    Some fields then program-request fields

start-program-search is fn (
  (entry : RootEntry, grant : Optional ((Int, List Int, Boolean, Int), (Int, Int, Int, Int, Int, Int, Int, Int, Int)), budget : (Int, Int, Int)),
  (origin : (Int, Int, List Int), initial : Int, query : (Int, List Int, Boolean, Int))
) -> ProgramSearch
  SearchingProgram (component-load (stat-root (entry, (Some query, grant)), budget), origin, initial, query)

pub program-search-begin is fn (
  (entry : RootEntry, request : Optional (Optional (Int, Int, List Int), Int, (Int, List Int, Boolean, Int))),
  (grant : Optional ((Int, List Int, Boolean, Int), (Int, Int, Int, Int, Int, Int, Int, Int, Int)), budget : (Int, Int, Int))
) -> ProgramSearch
  requested-search request
    NoProgramRequest then NoProgramSearch
    AdmittedRequest fields then start-program-search ((entry, grant, budget), fields)

start-grouped-program-search is fn (
  (scan : GroupScan, grant : Optional ((Int, List Int, Boolean, Int), (Int, Int, Int, Int, Int, Int, Int, Int, Int)), budget : (Int, Int, Int)),
  (origin : (Int, Int, List Int), initial : Int, query : (Int, List Int, Boolean, Int))
) -> ProgramSearch
  SearchingProgram (component-load (grouped-root-stat (scan, (Some query, grant)), budget), origin, initial, query)

pub grouped-program-search-begin is fn (
  (scan : GroupScan, request : Optional (Optional (Int, Int, List Int), Int, (Int, List Int, Boolean, Int))),
  (grant : Optional ((Int, List Int, Boolean, Int), (Int, Int, Int, Int, Int, Int, Int, Int, Int)), budget : (Int, Int, Int))
) -> ProgramSearch
  requested-search request
    NoProgramRequest then NoProgramSearch
    AdmittedRequest fields then start-grouped-program-search ((scan, grant, budget), fields)

program-component is fn (
  (load : ComponentLoad, origin : (Int, Int, List Int), initial : Int, query : (Int, List Int, Boolean, Int))
) -> ComponentLoad
  load

pub program-search-load is fn (search : ProgramSearch) -> ComponentLoad
  search
    NoProgramSearch then UnusableComponent
    SearchingProgram fields then program-component fields

search-progress is fn (
  (load : ComponentLoad, origin : (Int, Int, List Int), initial : Int, query : (Int, List Int, Boolean, Int)),
  report : Record (waiting : Boolean, delivered : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, List Int))
) -> ProgramSearch
  SearchingProgram (component-return (load, report), origin, initial, query)

pub program-search-return is fn (
  search : ProgramSearch,
  report : Record (waiting : Boolean, delivered : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, List Int))
) -> ProgramSearch
  search
    NoProgramSearch then NoProgramSearch
    SearchingProgram fields then search-progress (fields, report)

pub program-search-cancel is fn (search : ProgramSearch) -> ProgramSearch
  search
    NoProgramSearch then NoProgramSearch
    SearchingProgram fields then cancel-program-search fields

cancel-program-search is fn (
  (load : ComponentLoad, origin : (Int, Int, List Int), initial : Int, query : (Int, List Int, Boolean, Int))
) -> ProgramSearch
  SearchingProgram (cancel-component load, origin, initial, query)

search-descent is fn (
  (load : ComponentLoad, origin : (Int, Int, List Int), initial : Int, query : (Int, List Int, Boolean, Int)),
  grant : Optional ((Int, List Int, Boolean, Int), (Int, Int, Int, Int, Int, Int, Int, Int, Int))
) -> ProgramSearch
  SearchingProgram (component-stat-descend (load, grant), origin, initial, query)

pub program-search-descend is fn (
  search : ProgramSearch,
  grant : Optional ((Int, List Int, Boolean, Int), (Int, Int, Int, Int, Int, Int, Int, Int, Int))
) -> ProgramSearch
  search
    NoProgramSearch then NoProgramSearch
    SearchingProgram fields then search-descent (fields, grant)

no-search-error is fn () -> Record (request : Optional (Optional (Int, Int, List Int), Int, (Int, List Int, Boolean, Int)), missing : Boolean, not-directory : Boolean, exhausted : Boolean)
  absent : Optional (Optional (Int, Int, List Int), Int, (Int, List Int, Boolean, Int)) is None
  (request is absent, missing is false, not-directory is false, exhausted is false)

search-stat-error is fn (
  (origin : (Int, Int, List Int), initial : Int, query : (Int, List Int, Boolean, Int)), result : PathStat
) -> Record (request : Optional (Optional (Int, Int, List Int), Int, (Int, List Int, Boolean, Int)), missing : Boolean, not-directory : Boolean, exhausted : Boolean)
  absent is no-search-error ()
  report is absent with (request is Some (Some origin, initial, query))
  result
    MissingStatMember then report with (missing is true)
    StatBaseFile then report with (not-directory is true)
    otherwise absent

search-link-error is fn (
  (origin : (Int, Int, List Int), initial : Int, query : (Int, List Int, Boolean, Int)), step : StatFollow
) -> Record (request : Optional (Optional (Int, Int, List Int), Int, (Int, List Int, Boolean, Int)), missing : Boolean, not-directory : Boolean, exhausted : Boolean)
  absent is no-search-error ()
  step
    StatLinkLimit then absent with (request is Some (Some origin, initial, query), exhausted is true)
    otherwise absent

program-search-error is fn (
  (load : ComponentLoad, origin : (Int, Int, List Int), initial : Int, query : (Int, List Int, Boolean, Int)),
  (grant : Optional (Int, Int, Int, Int, Int, Int, Int, Int, Int), stable : Boolean)
) -> Record (request : Optional (Optional (Int, Int, List Int), Int, (Int, List Int, Boolean, Int)), missing : Boolean, not-directory : Boolean, exhausted : Boolean)
  grant
    None then search-stat-error ((origin, initial, query), component-stat ((load, Some query), (grant, stable)))
    Some link then search-link-error ((origin, initial, query), component-stat-follow (load, (Some (query, link), stable)))

pub program-search-failure is fn (
  search : ProgramSearch, confirmation : (Optional (Int, Int, Int, Int, Int, Int, Int, Int, Int), Boolean)
) -> Record (request : Optional (Optional (Int, Int, List Int), Int, (Int, List Int, Boolean, Int)), missing : Boolean, not-directory : Boolean, exhausted : Boolean)
  search
    NoProgramSearch then no-search-error ()
    SearchingProgram fields then program-search-error (fields, confirmation)

# TK-DEC-605. Keep the link reply and the matching continued walk
# together until the namespace has resolved the replacement.
pub ProgramRedirect is Union
  NoProgramRedirect
  RedirectedProgram : (StatFollow, (Int, Int, List Int), Int)

same-program-source? is fn (origin : (Int, Int, List Int), returned : Optional (Int, Int, List Int)) -> Boolean
  returned
    None then false
    Some key then origin = key

same-program-origin? is fn (
  (origin : (Int, Int, List Int), initial : Int),
  (returned : Optional (Int, Int, List Int), budget : Int)
) -> Boolean
  (same-program-source? (origin, returned)) and (initial = budget)

same-program-request? is fn (
  (origin : (Int, Int, List Int), initial : Int, query : (Int, List Int, Boolean, Int)),
  (returned : Optional (Int, Int, List Int), budget : Int, delegated : (Int, List Int, Boolean, Int))
) -> Boolean
  (same-program-origin? ((origin, initial), (returned, budget))) and (query = delegated)

matches-program-request? is fn (
  key : ((Int, Int, List Int), Int, (Int, List Int, Boolean, Int)),
  request : Optional (Optional (Int, Int, List Int), Int, (Int, List Int, Boolean, Int))
) -> Boolean
  request
    None then false
    Some pending then same-program-request? (key, pending)

redirect-program is fn (
  (load : ComponentLoad, origin : (Int, Int, List Int), initial : Int, query : (Int, List Int, Boolean, Int)),
  (pending : Optional (Optional (Int, Int, List Int), Int, (Int, List Int, Boolean, Int)),
   grant : Optional ((Int, List Int, Boolean, Int), (Int, Int, Int, Int, Int, Int, Int, Int, Int)), stable : Boolean)
) -> ProgramRedirect
  matches-program-request? ((origin, initial, query), pending)
    false then NoProgramRedirect
    true then RedirectedProgram (component-stat-follow (load, (grant, stable)), origin, initial)

pub program-search-redirect is fn (
  (search : ProgramSearch, request : Optional (Optional (Int, Int, List Int), Int, (Int, List Int, Boolean, Int))),
  (grant : Optional ((Int, List Int, Boolean, Int), (Int, Int, Int, Int, Int, Int, Int, Int, Int)), stable : Boolean)
) -> ProgramRedirect
  search
    NoProgramSearch then NoProgramRedirect
    SearchingProgram fields then redirect-program (fields, (request, grant, stable))

redirect-reply is fn (
  (step : StatFollow, origin : (Int, Int, List Int), initial : Int)
) -> Optional ((Int, List Int, Boolean, Int), List Int, List Int)
  stat-continuation step

pub program-search-continuation is fn (redirect : ProgramRedirect) -> Optional ((Int, List Int, Boolean, Int), List Int, List Int)
  absent : Optional ((Int, List Int, Boolean, Int), List Int, List Int) is None
  redirect
    NoProgramRedirect then absent
    RedirectedProgram fields then redirect-reply fields

agree-program-link is fn (
  (step : StatFollow, origin : (Int, Int, List Int), initial : Int, query : (Int, List Int, Boolean, Int)),
  request : Optional (Optional (Int, Int, List Int), Int, (Int, List Int, Boolean, Int))
) -> ProgramSearch
  matches-program-request? ((origin, initial, query), request)
    false then NoProgramSearch
    true then SearchingProgram (stat-follow-load step, origin, initial, query)

resume-program-link is fn (
  (step : StatFollow, origin : (Int, Int, List Int), initial : Int),
  request : Optional (Optional (Int, Int, List Int), Int, (Int, List Int, Boolean, Int))
) -> ProgramSearch
  stat-follow-request step
    None then NoProgramSearch
    Some query then agree-program-link ((step, origin, initial, query), request)

pub program-search-resume is fn (
  redirect : ProgramRedirect,
  request : Optional (Optional (Int, Int, List Int), Int, (Int, List Int, Boolean, Int))
) -> ProgramSearch
  redirect
    NoProgramRedirect then NoProgramSearch
    RedirectedProgram fields then resume-program-link (fields, request)

pub component-descend is fn (
  load : ComponentLoad,
  grant : Optional ((Int, Optional List Int, Int, Boolean, Boolean, Boolean, Int), (Int, Int, Int, Int, Int, Int, Int, Int, Int))
) -> ComponentLoad
  target is component-target load
  child is open-child (target, (target-delegation target, grant))
  resume-component (load, child)

pub component-follow is fn (
  load : ComponentLoad,
  grant : Optional ((Int, Optional List Int, Int, Boolean, Boolean, Boolean, Int), (Int, Int, Int, Int, Int, Int, Int, Int, Int))
) -> ComponentLoad
  resume-component (load, open-search (component-open (load, grant)))

relative-step is fn (
  (entry : WalkEntry, size : Int, tickets : List Int, request : (Int, Optional List Int, Int, Boolean, Boolean, Boolean, Int), step : LinkStep)
) -> LinkStep
  step

absolute-step is fn ((tickets : List Int, step : LinkStep)) -> LinkStep
  step

step-reply is fn (step : LinkStep) -> Optional ((Int, Optional List Int, Int, Boolean, Boolean, Boolean, Int), List Int, List Int)
  step
    Followed fields then Some fields

pub open-continuation is fn (
  result : MemberOpen
) -> Optional ((Int, Optional List Int, Int, Boolean, Boolean, Boolean, Int), List Int, List Int)
  absent : Optional ((Int, Optional List Int, Int, Boolean, Boolean, Boolean, Int), List Int, List Int) is None
  result
    MemberRedirect fields then step-reply (relative-step fields)
    MemberAbsolute fields then step-reply (absolute-step fields)
    otherwise absent

# TK-DEC-513. Only a fresh, authorized root walk supplies the new
# directory state. Retain the earlier reads even across a mount change.
retain-reads is fn (
  prior : List Int,
  (entry : WalkEntry, logical : Int, length : Int, tickets : List Int, rows : List (Int, Int, Int, List Int), index : WalkIndex, action : WalkRead)
) -> RootWalk
  DirectoryWalk (entry, logical, length, prior concat tickets, rows, index, action)

carry-reads is fn (prior : List Int, fresh : RootWalk) -> RootWalk
  fresh
    UnavailableWalk then UnavailableWalk
    DirectoryWalk fields then retain-reads (prior, fields)

# The owner supplies the destination chosen by namespace-resume-stat.
# A pinned link in that view can consume more than one expansion in total.
same-stat-intent? is fn (
  (mount : Int, original : List Int, follow : Boolean, limit : Int),
  (owner : Int, path : List Int, following : Boolean, left : Int)
) -> Boolean
  (follow = following) and ((left >= 0) and (left < limit))

stat-restart-intent? is fn (
  (prior : (Int, List Int, Boolean, Int), replacement : List Int, tail : List Int),
  next : (Int, List Int, Boolean, Int)
) -> Boolean
  same-stat-intent? (prior, next)

stat-restart-allowed? is fn (step : StatLinkStep, next : (Int, List Int, Boolean, Int)) -> Boolean
  step
    StatFollowed fields then stat-restart-intent? (fields, next)

# TK-DEC-708. The namespace selects one destination. An incomplete
# scan cannot restart from the allocated root on its own.
RestartSite is Union
  AllocatedSite : RootEntry
  ScannedSite : GroupScan

stat-at-site is fn (
  (site : RestartSite, request : Optional (Int, List Int, Boolean, Int)),
  permission : ((Int, List Int, Boolean, Int), (Int, Int, Int, Int, Int, Int, Int, Int, Int))
) -> RootWalk
  site
    AllocatedSite entry then stat-granted-root ((entry, request), permission)
    ScannedSite scan then stat-granted-group ((scan, request), permission)

stat-restart-granted is fn (
  (site : RestartSite, request : Optional (Int, List Int, Boolean, Int), tickets : List Int, step : StatLinkStep),
  (expected : (Int, List Int, Boolean, Int), allowed : (Int, Int, Int, Int, Int, Int, Int, Int, Int))
) -> RootWalk
  stat-restart-allowed? (step, expected)
    false then UnavailableWalk
    true then carry-reads (tickets, stat-at-site ((site, request), (expected, allowed)))

stat-restart-absolute is fn (
  (tickets : List Int, step : StatLinkStep),
  (site : RestartSite, request : Optional (Int, List Int, Boolean, Int),
   grant : Optional ((Int, List Int, Boolean, Int), (Int, Int, Int, Int, Int, Int, Int, Int, Int)))
) -> RootWalk
  grant
    None then UnavailableWalk
    Some permission then stat-restart-granted ((site, request, tickets, step), permission)

stat-restart-site is fn (
  (source : StatFollow, site : RestartSite),
  (request : Optional (Int, List Int, Boolean, Int),
   grant : Optional ((Int, List Int, Boolean, Int), (Int, Int, Int, Int, Int, Int, Int, Int, Int)))
) -> RootWalk
  source
    StatLinkAbsolute fields then stat-restart-absolute (fields, (site, request, grant))
    otherwise UnavailableWalk

pub stat-restart-root is fn (
  (source : StatFollow, entry : RootEntry),
  (request : Optional (Int, List Int, Boolean, Int),
   grant : Optional ((Int, List Int, Boolean, Int), (Int, Int, Int, Int, Int, Int, Int, Int, Int)))
) -> RootWalk
  stat-restart-site ((source, AllocatedSite entry), (request, grant))

pub stat-restart-grouped-root is fn (
  (source : StatFollow, scan : GroupScan),
  (request : Optional (Int, List Int, Boolean, Int),
   grant : Optional ((Int, List Int, Boolean, Int), (Int, Int, Int, Int, Int, Int, Int, Int, Int)))
) -> RootWalk
  stat-restart-site ((source, ScannedSite scan), (request, grant))

# TK-DEC-606, TK-DEC-709. A return to the process root can select a different
# mount. Only the namespace can supply its new delegation.
restart-program-root is fn (
  (source : StatFollow, origin : (Int, Int, List Int), initial : Int),
  (site : RestartSite, request : Optional (Optional (Int, Int, List Int), Int, (Int, List Int, Boolean, Int)),
   grant : Optional ((Int, List Int, Boolean, Int), (Int, Int, Int, Int, Int, Int, Int, Int, Int)), budget : (Int, Int, Int))
) -> ProgramSearch
  request
    None then NoProgramSearch
    Some pending then restart-program-request ((source, origin, initial, site, grant, budget), pending)

restart-program-request is fn (
  (source : StatFollow, origin : (Int, Int, List Int), initial : Int, site : RestartSite,
   grant : Optional ((Int, List Int, Boolean, Int), (Int, Int, Int, Int, Int, Int, Int, Int, Int)), budget : (Int, Int, Int)),
  (returned : Optional (Int, Int, List Int), allowance : Int, query : (Int, List Int, Boolean, Int))
) -> ProgramSearch
  same-program-origin? ((origin, initial), (returned, allowance))
    false then NoProgramSearch
    true then SearchingProgram (component-load (stat-restart-site ((source, site), (Some query, grant)), budget), origin, initial, query)

restart-program-at is fn (
  (redirect : ProgramRedirect, site : RestartSite, request : Optional (Optional (Int, Int, List Int), Int, (Int, List Int, Boolean, Int))),
  (grant : Optional ((Int, List Int, Boolean, Int), (Int, Int, Int, Int, Int, Int, Int, Int, Int)), budget : (Int, Int, Int))
) -> ProgramSearch
  redirect
    NoProgramRedirect then NoProgramSearch
    RedirectedProgram fields then restart-program-root (fields, (site, request, grant, budget))

pub program-search-restart is fn (
  (redirect : ProgramRedirect, entry : RootEntry, request : Optional (Optional (Int, Int, List Int), Int, (Int, List Int, Boolean, Int))),
  (grant : Optional ((Int, List Int, Boolean, Int), (Int, Int, Int, Int, Int, Int, Int, Int, Int)), budget : (Int, Int, Int))
) -> ProgramSearch
  restart-program-at ((redirect, AllocatedSite entry, request), (grant, budget))

pub grouped-program-search-restart is fn (
  (redirect : ProgramRedirect, scan : GroupScan, request : Optional (Optional (Int, Int, List Int), Int, (Int, List Int, Boolean, Int))),
  (grant : Optional ((Int, List Int, Boolean, Int), (Int, Int, Int, Int, Int, Int, Int, Int, Int)), budget : (Int, Int, Int))
) -> ProgramSearch
  restart-program-at ((redirect, ScannedSite scan, request), (grant, budget))

checked-search-member is fn (
  (load : ComponentLoad, origin : (Int, Int, List Int), initial : Int, query : (Int, List Int, Boolean, Int)),
  (request : Optional (Optional (Int, Int, List Int), Int, (Int, List Int, Boolean, Int)),
   grant : Optional (Int, Int, Int, Int, Int, Int, Int, Int, Int), stable : Boolean)
) -> PathStat
  matches-program-request? ((origin, initial, query), request)
    false then UnavailablePathStat
    true then component-stat ((load, Some query), (grant, stable))

pub program-search-member is fn (
  (search : ProgramSearch, request : Optional (Optional (Int, Int, List Int), Int, (Int, List Int, Boolean, Int))),
  (grant : Optional (Int, Int, Int, Int, Int, Int, Int, Int, Int), stable : Boolean)
) -> Optional ((Int, List Int, Boolean, Int), Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int))
  search
    NoProgramSearch then path-stat-fields UnavailablePathStat
    SearchingProgram fields then path-stat-fields (checked-search-member (fields, (request, grant, stable)))

# TK-DEC-608. The mount confirms the idle VFS reader independently.
# Derive the target and its ticket history only from the retained walk.
storage-confirmed? is fn (
  expected : (Int, Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int)),
  confirmed : Optional (Int, Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int))
) -> Boolean
  confirmed
    None then false
    Some key then expected = key

bind-program-storage is fn (
  (load : ComponentLoad, origin : (Int, Int, List Int), query : (Int, List Int, Boolean, Int),
   grant : Record (confirmed : Optional (Int, Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int)), stable : Boolean, first : Int, stop : Int, capacity : Int)),
  (returned : Optional (Int, Int, List Int), delegated : (Int, List Int, Boolean, Int), object : Int, id : Int, view : (Int, Int, Int, Int, Int, Int, Int, Int, Int))
) -> ProgramStorage
  selected is (same-program-source? (origin, returned)) and (query = delegated)
  confirmed is storage-confirmed? ((object, id, view), grant confirmed)
  selected and confirmed
    false then NoProgramStorage
    true then program-storage (component-program-file (load, (Some (query, id, view), grant stable)), (object, grant first, grant stop, grant capacity))

acquire-program-storage is fn (
  (load : ComponentLoad, origin : (Int, Int, List Int), initial : Int, query : (Int, List Int, Boolean, Int)),
  (request : Optional (Optional (Int, Int, List Int), Int, (Int, List Int, Boolean, Int)),
   reader : (Optional (Int, Int, List Int), (Int, List Int, Boolean, Int), Int, Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int)),
   grant : Record (confirmed : Optional (Int, Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int)), stable : Boolean, first : Int, stop : Int, capacity : Int))
) -> ProgramStorage
  matches-program-request? ((origin, initial, query), request)
    false then NoProgramStorage
    true then bind-program-storage ((load, origin, query, grant), reader)

storage-reader is fn (
  (search : ProgramSearch, request : Optional (Optional (Int, Int, List Int), Int, (Int, List Int, Boolean, Int))),
  (reader : (Optional (Int, Int, List Int), (Int, List Int, Boolean, Int), Int, Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int)),
   grant : Record (confirmed : Optional (Int, Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int)), stable : Boolean, first : Int, stop : Int, capacity : Int))
) -> ProgramStorage
  search
    NoProgramSearch then NoProgramStorage
    SearchingProgram fields then acquire-program-storage (fields, (request, reader, grant))

pub program-search-storage is fn (
  (search : ProgramSearch, request : Optional (Optional (Int, Int, List Int), Int, (Int, List Int, Boolean, Int))),
  (reader : Optional (Optional (Int, Int, List Int), (Int, List Int, Boolean, Int), Int, Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int)),
   grant : Record (confirmed : Optional (Int, Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int)), stable : Boolean, first : Int, stop : Int, capacity : Int))
) -> ProgramStorage
  reader
    None then NoProgramStorage
    Some observed then storage-reader ((search, request), (observed, grant))

# TK-DEC-610. The interpreter request belongs to the file which
# supplied its spelling. Keep the main grant at its current position.
attachment-owner? is fn (
  (target : MemberTarget, object : Int, id : Int, grants : List (Int, Int), next : Int, stop : Int, space : Int, mapping : ProgramMap),
  (source : Int, description : Int)
) -> Boolean
  (object = source) and (id = description)

attachment-file? is fn (
  (device : Int, generation : Int, base : Int, span : Int, number : Int, version : Int, size : Int, mode : Int, links : Int),
  (length : Int, permissions : Int)
) -> Boolean
  (size = length) and (mode = permissions)

attachment-key? is fn (
  (source : Int, description : Int, spelling : List Int, selected : Int, length : Int, permissions : Int, other : Int),
  (main : ProgramBacking, origin : Optional (Int, Int, List Int), object : Int, id : Int, view : (Int, Int, Int, Int, Int, Int, Int, Int, Int))
) -> Boolean
  named is same-program-source? ((source, description, spelling), origin)
  interpreter is (selected = object) and (other = id)
  matches is (named and interpreter) and (attachment-file? (view, (length, permissions)))
  main
    NoProgramBacking then false
    PrivateBacking fields then matches and (attachment-owner? (fields, (source, description)))

attachment-reader? is fn (
  (main : ProgramBacking, key : (Int, Int, List Int, Int, Int, Int, Int)),
  (origin : Optional (Int, Int, List Int), query : (Int, List Int, Boolean, Int), object : Int, id : Int, view : (Int, Int, Int, Int, Int, Int, Int, Int, Int))
) -> Boolean
  attachment-key? (key, (main, origin, object, id, view))

attachment-selection? is fn (
  (main : ProgramBacking, key : (Int, Int, List Int, Int, Int, Int, Int)),
  reader : Optional (Optional (Int, Int, List Int), (Int, List Int, Boolean, Int), Int, Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int))
) -> Boolean
  reader
    None then false
    Some observed then attachment-reader? ((main, key), observed)

attachment-ready? is fn (
  (main : ProgramStorage, retained : Optional (Int, Int, List Int, Int, Int, Int, Int)),
  reader : Optional (Optional (Int, Int, List Int), (Int, List Int, Boolean, Int), Int, Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int))
) -> Boolean
  retained
    None then false
    Some key then attachment-selection? ((single-backing main, key), reader)

pub program-search-attach is fn (
  (main : ProgramStorage, retained : Optional (Int, Int, List Int, Int, Int, Int, Int)),
  (search : ProgramSearch, request : Optional (Optional (Int, Int, List Int), Int, (Int, List Int, Boolean, Int)),
   reader : Optional (Optional (Int, Int, List Int), (Int, List Int, Boolean, Int), Int, Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int)),
   grant : Record (confirmed : Optional (Int, Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int)), stable : Boolean, first : Int, stop : Int, capacity : Int))
) -> ProgramStorage
  attachment-ready? ((main, retained), reader)
    false then NoProgramStorage
    true then program-storage-pair (main, program-search-storage ((search, request), (reader, grant)))

same-opening? is fn (
  (mount : Int, path : Optional List Int, id : Int, write : Boolean, required : Boolean, follow : Boolean, limit : Int),
  (owner : Int, name : Optional List Int, proposal : Int, writing : Boolean, directory : Boolean, following : Boolean, left : Int)
) -> Boolean
  flags is (id, write, required, follow) = (proposal, writing, directory, following)
  flags and ((left >= 0) and (left < limit))

continued-request? is fn (
  (prior : (Int, Optional List Int, Int, Boolean, Boolean, Boolean, Int), text : List Int, tail : List Int),
  next : (Int, Optional List Int, Int, Boolean, Boolean, Boolean, Int)
) -> Boolean
  same-opening? (prior, next)

continued-open? is fn (
  step : LinkStep, next : (Int, Optional List Int, Int, Boolean, Boolean, Boolean, Int)
) -> Boolean
  step
    Followed fields then continued-request? (fields, next)

# The VFS selects the destination. A pinned link in that view may
# spend more of the original allowance before the second delegation.
# TK-DEC-708. A missing suffix selects a listing on the same
# authorized destination. A present suffix starts a name search.
open-at-site is fn (
  (site : RestartSite, request : Optional (Int, Optional List Int, Int, Boolean, Boolean, Boolean, Int)),
  permission : ((Int, Optional List Int, Int, Boolean, Boolean, Boolean, Int), (Int, Int, Int, Int, Int, Int, Int, Int, Int))
) -> RootWalk
  site
    AllocatedSite entry then granted-root ((entry, request), permission)
    ScannedSite scan then granted-grouped-root ((scan, request), permission)

list-at-site is fn (
  (site : RestartSite, request : Optional (Int, Optional List Int, Int, Boolean, Boolean, Boolean, Int)),
  permission : ((Int, Optional List Int, Int, Boolean, Boolean, Boolean, Int), (Int, Int, Int, Int, Int, Int, Int, Int, Int))
) -> RootWalk
  site
    AllocatedSite entry then list-mount ((entry, request), permission)
    ScannedSite scan then list-grouped-mount ((scan, request), permission)

restart-granted is fn (
  (site : RestartSite, request : Optional (Int, Optional List Int, Int, Boolean, Boolean, Boolean, Int),
   allowed : (Int, Int, Int, Int, Int, Int, Int, Int, Int)),
  (owner : Int, path : Optional List Int, id : Int, write : Boolean, required : Boolean, follow : Boolean, remaining : Int)
) -> RootWalk
  expected is (owner, path, id, write, required, follow, remaining)
  path
    None then list-at-site ((site, request), (expected, allowed))
    Some name then open-at-site ((site, request), (expected, allowed))

restart-authorized is fn (
  (site : RestartSite, request : Optional (Int, Optional List Int, Int, Boolean, Boolean, Boolean, Int),
   expected : (Int, Optional List Int, Int, Boolean, Boolean, Boolean, Int), allowed : (Int, Int, Int, Int, Int, Int, Int, Int, Int)),
  (tickets : List Int, step : LinkStep)
) -> RootWalk
  continued-open? (step, expected)
    false then UnavailableWalk
    true then carry-reads (tickets, restart-granted ((site, request, allowed), expected))

restart-absolute is fn (
  (source : MemberOpen, site : RestartSite, request : Optional (Int, Optional List Int, Int, Boolean, Boolean, Boolean, Int)),
  (expected : (Int, Optional List Int, Int, Boolean, Boolean, Boolean, Int), allowed : (Int, Int, Int, Int, Int, Int, Int, Int, Int))
) -> RootWalk
  source
    MemberAbsolute fields then restart-authorized ((site, request, expected, allowed), fields)
    otherwise UnavailableWalk

restart-site is fn (
  (source : MemberOpen, site : RestartSite),
  (request : Optional (Int, Optional List Int, Int, Boolean, Boolean, Boolean, Int),
   grant : Optional ((Int, Optional List Int, Int, Boolean, Boolean, Boolean, Int), (Int, Int, Int, Int, Int, Int, Int, Int, Int)))
) -> RootWalk
  grant
    None then UnavailableWalk
    Some permission then restart-absolute ((source, site, request), permission)

pub restart-root is fn (
  (source : MemberOpen, entry : RootEntry),
  (request : Optional (Int, Optional List Int, Int, Boolean, Boolean, Boolean, Int),
   grant : Optional ((Int, Optional List Int, Int, Boolean, Boolean, Boolean, Int), (Int, Int, Int, Int, Int, Int, Int, Int, Int)))
) -> RootWalk
  restart-site ((source, AllocatedSite entry), (request, grant))

pub restart-grouped-root is fn (
  (source : MemberOpen, scan : GroupScan),
  (request : Optional (Int, Optional List Int, Int, Boolean, Boolean, Boolean, Int),
   grant : Optional ((Int, Optional List Int, Int, Boolean, Boolean, Boolean, Int), (Int, Int, Int, Int, Int, Int, Int, Int, Int)))
) -> RootWalk
  restart-site ((source, ScannedSite scan), (request, grant))

# TK-DEC-506. Only finish-search creates Searched, after the last
# verified block. Keep the query identity until that point. A plain
# MissingMember has already lost the distinction between operations.
missing-name is fn (
  (name : List Int, request : (Int, Optional List Int, Int, Boolean, Boolean, Boolean, Int)),
  (searched : List Int, found : (Boolean, Int, Int))
) -> Optional (Int, Optional List Int, Int, Boolean, Boolean, Boolean, Int)
  absent : Optional (Int, Optional List Int, Int, Boolean, Boolean, Boolean, Int) is None
  (name = searched) and (found = (false, 0, 0))
    false then absent
    true then Some request

missing-query is fn (
  query : WalkQuery, result : (List Int, (Boolean, Int, Int))
) -> Optional (Int, Optional List Int, Int, Boolean, Boolean, Boolean, Int)
  absent : Optional (Int, Optional List Int, Int, Boolean, Boolean, Boolean, Int) is None
  query
    OpeningName fields then missing-name (fields, result)
    otherwise absent

missing-request is fn (
  (entry : WalkEntry, logical : Int, length : Int, tickets : List Int, rows : List (Int, Int, Int, List Int), index : WalkIndex, action : WalkRead)
) -> Optional (Int, Optional List Int, Int, Boolean, Boolean, Boolean, Int)
  absent : Optional (Int, Optional List Int, Int, Boolean, Boolean, Boolean, Int) is None
  action
    Searched result then missing-query (entry-query entry, result)
    otherwise absent

pub missed-open is fn (walk : RootWalk) -> Optional (Int, Optional List Int, Int, Boolean, Boolean, Boolean, Int)
  absent : Optional (Int, Optional List Int, Int, Boolean, Boolean, Boolean, Int) is None
  walk
    DirectoryWalk fields then missing-request fields
    otherwise absent

# TK-DEC-507. The serialized owner supplies the still pending request,
# the description proposed by the slot plan and the target's ENOENT.
# Neither a stale delegation nor a partial lookup reports an error.
miss-proposal? is fn (
  (owner : Int, id : Int, required : Boolean, follow : Boolean, remaining : Int, suffix : List Int),
  proposed : Optional Int
) -> Boolean
  proposed
    None then false
    Some number then number = id

same-miss? is fn (
  (request : Optional (Int, Optional List Int, Int, Boolean, Boolean, Boolean, Int), proposed : Optional Int),
  expected : (Int, Optional List Int, Int, Boolean, Boolean, Boolean, Int)
) -> Boolean
  empty : List Int is Empty
  filesystems ext4-directory open-route ((empty, request), expected)
    None then false
    Some fields then miss-proposal? (fields, proposed)

miss-error is fn (
  checked : Optional (Int, Optional List Int, Int, Boolean, Boolean, Boolean, Int),
  (request : Optional (Int, Optional List Int, Int, Boolean, Boolean, Boolean, Int), proposed : Optional Int, missing : Int)
) -> Optional Int
  absent : Optional Int is None
  checked
    None then absent
    Some expected then confirmed-miss (same-miss? ((request, proposed), expected), missing)

confirmed-miss is fn (same : Boolean, missing : Int) -> Optional Int
  absent : Optional Int is None
  same and (missing < 0)
    false then absent
    true then Some missing

pub open-miss is fn (
  walk : RootWalk,
  pending : (Optional (Int, Optional List Int, Int, Boolean, Boolean, Boolean, Int), Optional Int, Int)
) -> Record (copy-error : Optional Int, no-slot : Boolean, lookup-error : Optional Int, selected : Optional Int)
  absent : Optional Int is None
  failure is miss-error (missed-open walk, pending)
  (copy-error is absent, no-slot is false, lookup-error is failure, selected is absent)

# TK-DEC-510. Recheck the retained path and request against the
# outstanding delegation before exposing either rows or a proposal.
listing-owner is fn (
  (owner : Int, path : Optional List Int, id : Int, write : Boolean, required : Boolean, follow : Boolean, budget : Int)
) -> Int
  owner

# TK-DEC-707. Project the checked local table or the saved scan
# to the same observation. No read ticket or allocation is invented.
listing-table is fn (
  (region : (Int, Int, Int, Int, Int, Int), identity : (Int, Int, Int), slots : (Int, Int, Int), context : (Int, Int, Int, Int)),
  (number : Int, image : (Int, Int, Int, List Int))
) -> DirectoryImage
  ListedDirectory (region, number, context, image)

listing-record is fn (
  (table : InodeTable, number : Int, ticket : Int, seed : Int, bytes : List Int),
  (length : Int, flags : Int)
) -> DirectoryImage
  table
    ReadyTable fields then listing-table (fields, (number, (length, flags, seed, bytes)))
    otherwise NoDirectoryImage

listing-fields is fn (
  (inode : Inode, mode : Int, links : Int, length : Int, sectors : Int, flags : Int, generation : Int)
) -> DirectoryImage
  inode
    ChecksummedInode fields then listing-record (fields, (length, flags))
    otherwise NoDirectoryImage

listing-directory is fn (
  (observation : WalkMap, directory : Root, path : (Int, Int, List Int, List (Int, Int), List Int), query : WalkQuery)
) -> DirectoryImage
  directory
    DirectoryRoot fields then listing-fields fields
    otherwise NoDirectoryImage

listing-geometry is fn (
  (region : (Int, Int, Int, Int, Int, Int), ticket : Int, size : Int, blocks : Int, first : Int, groups : Int, span : Int, per-group : Int, width : Int, descriptor : Int, compatible : Int, incompatible : Int, readonly : Int),
  (seed : Int, number : Int, image : (Int, Int, Int, List Int))
) -> DirectoryImage
  ListedDirectory (region, number, (size, incompatible, readonly, seed), image)

listing-primary is fn (
  (facts : ((Int, Int, Int, Int, Int, Int), Int, Int, Int, Int, Int, Int, Int, Int, Int, Int, Int, Int), seed : Int, creator : Int, reserved : Int, bounds : (Int, Int, Int, Int, Int, Int)),
  (number : Int, image : (Int, Int, Int, List Int))
) -> DirectoryImage
  listing-geometry (facts, (seed, number, image))

group-directory-image is fn (
  (primary : Primary, tickets : (Int, Int, Int, Int), directory : (Int, Int, Int, List Int), grant : (Int, Int, Int), ranges : List (Int, Int), rows : List (Int, List Int)),
  current : Int
) -> DirectoryImage
  primary-directory-image (primary, (current, directory))

primary-directory-image is fn (
  primary : Primary, selection : (Int, (Int, Int, Int, List Int))
) -> DirectoryImage
  primary
    ChecksummedGeometry info then listing-primary (info, selection)
    otherwise NoDirectoryImage

scan-directory-image is fn (scan : GroupScan, number : Int) -> DirectoryImage
  scan
    InvalidGroups then NoDirectoryImage
    GroupRows fields then group-directory-image (fields, number)

listing-scan is fn (saved : WalkGroups, (current : Int, parent : Int)) -> DirectoryImage
  scan-directory-image (walk-scan saved, current)

listing-inode is fn (entry : WalkEntry) -> DirectoryImage
  entry
    DirectoryAt fields then listing-directory fields
    GroupedDirectory saved then listing-scan (saved, anchor-pair (group-path saved))
    GroupedMember fields then NoDirectoryImage

listing-selection is fn (
  (id : Optional Int, proposed : Optional Int, owner : Int, directory : DirectoryImage),
  rows : List (Int, Int, Int, List Int)
) -> MemberOpen
  id
    None then NoMemberOpen
    Some number then matched-listing (proposed = (Some number), (number, rows, owner, directory))

matched-listing is fn (
  same : Boolean, (id : Int, rows : List (Int, Int, Int, List Int), owner : Int, directory : DirectoryImage)
) -> MemberOpen
  same
    true then MemberListing (id, rows, owner, directory)
    false then NoMemberOpen

confirm-listing is fn (
  (path : Optional List Int, expected : (Int, Optional List Int, Int, Boolean, Boolean, Boolean, Int)),
  (request : Optional (Int, Optional List Int, Int, Boolean, Boolean, Boolean, Int), proposed : Optional Int,
   rows : List (Int, Int, Int, List Int), directory : DirectoryImage)
) -> MemberOpen
  selected is filesystems ext4-directory listing-id ((path, request), expected)
  listing-selection ((selected, proposed, listing-owner expected, directory), rows)

listing-query is fn (
  (entry : WalkEntry, rows : List (Int, Int, Int, List Int)),
  (request : Optional (Int, Optional List Int, Int, Boolean, Boolean, Boolean, Int), proposed : Optional Int)
) -> MemberOpen
  entry-query entry
    OpeningDirectory fields then confirm-listing (fields, (request, proposed, rows, listing-inode entry))
    otherwise NoMemberOpen

completed-listing is fn (
  (entry : WalkEntry, logical : Int, length : Int, tickets : List Int, rows : List (Int, Int, Int, List Int), index : WalkIndex, action : WalkRead),
  pending : (Optional (Int, Optional List Int, Int, Boolean, Boolean, Boolean, Int), Optional Int)
) -> MemberOpen
  action
    DirectoryReady then listing-query ((entry, rows), pending)
    otherwise NoMemberOpen

pub listing-open is fn (
  walk : RootWalk, pending : (Optional (Int, Optional List Int, Int, Boolean, Boolean, Boolean, Int), Optional Int)
) -> MemberOpen
  walk
    DirectoryWalk fields then completed-listing (fields, pending)
    otherwise NoMemberOpen

listing-id is fn ((id : Int, rows : List (Int, Int, Int, List Int), owner : Int, directory : DirectoryImage)) -> Optional Int
  Some id

listing-rows is fn (
  (id : Int, rows : List (Int, Int, Int, List Int), owner : Int, directory : DirectoryImage)
) -> Optional List (Int, Int, Int, List Int)
  Some rows

pub open-rows is fn (result : MemberOpen) -> Optional List (Int, Int, Int, List Int)
  absent : Optional List (Int, Int, Int, List Int) is None
  result
    MemberListing fields then listing-rows fields
    otherwise absent

# TK-DEC-562. The completed walk supplies both the directory inode
# and its immutable listing. A row alone cannot identify the volume.
listing-stat-bind is fn (
  (id : Int, rows : List (Int, Int, Int, List Int)), observation : Optional ((Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int)), (Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int))
) -> Optional (Int, List (Int, Int, Int, List Int), ((Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int)), (Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int)))
  absent : Optional (Int, List (Int, Int, Int, List Int), ((Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int)), (Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int))) is None
  observation
    None then absent
    Some fields then Some (id, rows, fields)

image-stat-view is fn (
  (owner : Int, context : (Int, Int, Int, Int), bytes : List Int),
  view : Optional (Int, Int, Int, Int, Int, Int, Int, Int, Int)
) -> Optional ((Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int)), (Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int))
  absent : Optional ((Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int)), (Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int)) is None
  view
    None then absent
    Some version then root-stat-result (stat-inode ((bytes, owner, version), context))

image-stat-inode is fn (
  (region : (Int, Int, Int, Int, Int, Int), number : Int, context : (Int, Int, Int, Int), owner : Int, format : Optional (Int, Int, Int)),
  (length : Int, flags : Int, seed : Int, bytes : List Int)
) -> Optional ((Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int)), (Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int))
  absent : Optional ((Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int)), (Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int)) is None
  directory-stat-flags? ((length, flags), format)
    false then absent
    true then image-stat-view ((owner, context, bytes), scanned-directory-version ((region, number), (length, flags, seed, bytes)))

image-stat-fields is fn (
  (region : (Int, Int, Int, Int, Int, Int), number : Int, context : (Int, Int, Int, Int), image : (Int, Int, Int, List Int)),
  (owner : Int, format : Optional (Int, Int, Int))
) -> Optional ((Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int)), (Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int))
  image-stat-inode ((region, number, context, owner, format), image)

directory-image-stat is fn (
  directory : DirectoryImage, selection : (Int, Optional (Int, Int, Int))
) -> Optional ((Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int)), (Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int))
  absent : Optional ((Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int)), (Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int)) is None
  directory
    ListedDirectory fields then image-stat-fields (fields, selection)
    NoDirectoryImage then absent

listing-stat-inode is fn (
  (id : Int, rows : List (Int, Int, Int, List Int), owner : Int, directory : DirectoryImage)
) -> Optional (Int, List (Int, Int, Int, List Int), ((Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int)), (Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int)))
  plain : Optional (Int, Int, Int) is None
  listing-stat-bind ((id, rows), directory-image-stat (directory, (owner, plain)))

pub listing-stat is fn (result : MemberOpen, stable : Boolean) -> Optional (Int, List (Int, Int, Int, List Int), ((Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int)), (Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int)))
  absent : Optional (Int, List (Int, Int, Int, List Int), ((Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int)), (Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int))) is None
  stable
    false then absent
    true then stable-listing-stat result

stable-listing-stat is fn (result : MemberOpen) -> Optional (Int, List (Int, Int, Int, List Int), ((Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int)), (Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int)))
  absent : Optional (Int, List (Int, Int, Int, List Int), ((Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int)), (Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int))) is None
  result
    MemberListing fields then listing-stat-inode fields
    otherwise absent

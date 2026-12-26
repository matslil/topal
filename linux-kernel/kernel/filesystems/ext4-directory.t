use language (version is v0.1)
use library checksums (version is v0.1)

# TK-DEC-473. Interpret only plain leaves with file types and metadata
# checksums. The caller supplies the checked inode's checksum seed.
pub Integrity is Enum (InvalidBlock, UnsupportedDirectory, InvalidTail, WrongChecksum, VerifiedLeaf)

valid-size? is fn (size : Int) -> Boolean
  sizes is collect (1024 iterate ({ n } n * 2) take-while ({ n } n <= 65536))
  sizes fold false { found, n } found or (n = size)

typed-entries? is fn (features : Int) -> Boolean
  typed is (features % 4) >= 2
  extra is (features % 8192) >= 4096
  typed and (not extra)

plain? is fn (features : Int, flags : Int) -> Boolean
  encrypted is (flags % 4096) >= 2048
  indexed is (flags % 8192) >= 4096
  inline is (flags % 536870912) >= 268435456
  folded is (flags % 2147483648) >= 1073741824
  simple is not ((encrypted or indexed) or (inline or folded))
  (typed-entries? features) and simple

# A single plain block may still be read in hash order.
pub linear? is fn (
  (size : Int, compatible : Int, incompatible : Int), (length : Int, flags : Int)
) -> Boolean
  indexing is (compatible % 64) >= 32
  hashed is (size = length) and indexing
  (not hashed) and (plain? (incompatible, flags))

value is fn ((total : Int, scale : Int)) -> Int
  total

little is fn ((bytes : List Int, start : Int, width : Int)) -> Int
  field is bytes select-index (start .. (start + width))
  value (field fold (0, 1) { (n, scale), b } (n + (scale * b), scale * 256))

# Keep the exact prefix covered by CRC-32C for the record scan.
CheckedLeaf is Union
  RejectedLeaf : Integrity
  AcceptedLeaf : List Int

matches is fn ((expected : Int, measured : Int), bytes : List Int) -> CheckedLeaf
  expected = measured
    true then AcceptedLeaf bytes
    false then RejectedLeaf WrongChecksum

measure is fn ((seed : Int, expected : Int), bytes : List Int) -> CheckedLeaf
  checksums crc32c crc32c (seed, bytes)
    None then RejectedLeaf InvalidBlock
    Some residue then matches ((expected, residue), bytes)

check-tail is fn ((seed : Int, end : Int, bytes : List Int), tail : List Int) -> CheckedLeaf
  octets is tail fold true { ok, b } ok and ((b >= 0) and (b < 256))
  reserved is ((little (tail, 0, 4)) = 0) and ((little (tail, 6, 1)) = 0)
  marker is ((little (tail, 4, 2)) = 12) and ((little (tail, 7, 1)) = 222)
  octets and (reserved and marker)
    false then RejectedLeaf InvalidTail
    true then measure ((seed, little (tail, 8, 4)), bytes select-index (0 .. end))

# Only data leaves use this tail. Both callers check the block
# length and their own inode format before selecting this reader.
leaf-tail is fn ((size : Int, seed : Int), bytes : List Int) -> CheckedLeaf
  end is size - 12
  check-tail ((seed, end, bytes), bytes select-index (end .. size))

check-format is fn ((size : Int, features : Int, flags : Int, seed : Int), bytes : List Int) -> CheckedLeaf
  plain? (features, flags)
    false then RejectedLeaf UnsupportedDirectory
    true then leaf-tail ((size, seed), bytes)

checked-leaf is fn ((size : Int, features : Int, flags : Int, seed : Int), bytes : List Int) -> CheckedLeaf
  exact is (valid-size? size) and ((entry-count bytes) = size)
  words is ((features >= 0) and (features < 4294967296)) and ((flags >= 0) and (flags < 4294967296))
  exact and words
    false then RejectedLeaf InvalidBlock
    true then check-format ((size, features, flags, seed), bytes)

pub inspect is fn (context : (Int, Int, Int, Int), bytes : List Int) -> Integrity
  checked-leaf (context, bytes)
    RejectedLeaf reason then reason
    AcceptedLeaf body then VerifiedLeaf

# TK-DEC-474. Consume a record area in one forward pass. A row is
# (inode, exclusive byte end, file type hint, name). Retain an empty
# row for each unused slot until the first two positions are checked.
Scan is Union
  InvalidRecord
  Header : (Int, List Int, List (Int, Int, Int, List Int))
  Name : (Int, Int, Int, Int, Int, List Int, List (Int, Int, Int, List Int))
  Skip : (Int, Int, List (Int, Int, Int, List Int))

begin-header is fn (offset : Int, rows : List (Int, Int, Int, List Int)) -> Scan
  empty : List Int is Empty
  Header (offset, empty, rows)

padding is fn ((end : Int, count : Int, rows : List (Int, Int, Int, List Int))) -> Scan
  count = 0
    true then begin-header (end, rows)
    false then Skip (end, count, rows)

slot is fn (
  (inode : Int, end : Int, kind : Int, length : Int, width : Int),
  rows : List (Int, Int, Int, List Int)
) -> Scan
  empty : List Int is Empty
  inode = 0
    true then padding (end, width - 8, rows append (0, end, 0, empty))
    false then Name (inode, end, kind, length, (width - 8) - length, empty, rows)

# A full-block length or a high length bit cannot fit before the
# 12-byte checksum tail, even in a 64 KiB block.
start-record is fn (
  (start : Int, bytes : List Int, rows : List (Int, Int, Int, List Int)),
  (inodes : Int, limit : Int)
) -> Scan
  inode is little (bytes, 0, 4)
  width is little (bytes, 4, 2)
  length is little (bytes, 6, 1)
  kind is little (bytes, 7, 1)
  end is start + width
  aligned is (width >= 12) and ((width % 4) = 0)
  fits is (end <= limit) and ((8 + length) <= width)
  valid is (inode = 0) or ((length > 0) and (kind < 8))
  (aligned and fits) and (valid and (inode <= inodes))
    false then InvalidRecord
    true then slot ((inode, end, kind, length, width), rows)

read-header is fn (
  (start : Int, bytes : List Int, rows : List (Int, Int, Int, List Int)),
  (byte : Int, inodes : Int, limit : Int)
) -> Scan
  fields is bytes append byte
  (entry-count fields) = 8
    false then Header (start, fields, rows)
    true then start-record ((start, fields, rows), (inodes, limit))

read-name is fn (
  (inode : Int, end : Int, kind : Int, left : Int, skip : Int, name : List Int, rows : List (Int, Int, Int, List Int)),
  byte : Int
) -> Scan
  (byte = 0) or (byte = 47)
    true then InvalidRecord
    false then extend ((inode, end, kind, left, skip), (name append byte, rows))

extend is fn (
  (inode : Int, end : Int, kind : Int, left : Int, skip : Int),
  (name : List Int, rows : List (Int, Int, Int, List Int))
) -> Scan
  left = 1
    false then Name (inode, end, kind, left - 1, skip, name, rows)
    true then padding (end, skip, rows append (inode, end, kind, name))

skip-byte is fn ((end : Int, left : Int, rows : List (Int, Int, Int, List Int))) -> Scan
  padding (end, left - 1, rows)

advance is fn (scan : Scan, (byte : Int, inodes : Int, limit : Int)) -> Scan
  scan
    InvalidRecord then InvalidRecord
    Header fields then read-header (fields, (byte, inodes, limit))
    Name fields then read-name (fields, byte)
    Skip fields then skip-byte fields

finished is fn (
  (offset : Int, header : List Int, rows : List (Int, Int, Int, List Int)), limit : Int
) -> Optional List (Int, Int, Int, List Int)
  absent : Optional List (Int, Int, Int, List Int) is None
  (offset = limit) and ((entry-count header) = 0)
    true then Some rows
    false then absent

scan-records is fn ((inodes : Int, limit : Int), bytes : List Int) -> Optional List (Int, Int, Int, List Int)
  absent : Optional List (Int, Int, Int, List Int) is None
  empty : List (Int, Int, Int, List Int) is Empty
  initial is begin-header (0, empty)
  final is bytes fold initial { state, b } advance (state, (b, inodes, limit))
  final
    Header fields then finished (fields, limit)
    otherwise absent

# Both callers establish the octet range. The full leaf check does
# this inside crc32c before it can return a checksum.
bounded-records is fn (inodes : Int, bytes : List Int) -> Optional List (Int, Int, Int, List Int)
  absent : Optional List (Int, Int, Int, List Int) is None
  limit is entry-count bytes
  size is (limit >= 12) and (limit <= 65524)
  count is (inodes >= 2) and (inodes < 4294967296)
  count and size
    false then absent
    true then scan-records ((inodes, limit), bytes)

# This projection checks the record layout alone. A caller must
# separately verify the block and root identity before using any name.
pub records is fn (inodes : Int, bytes : List Int) -> Optional List (Int, Int, Int, List Int)
  absent : Optional List (Int, Int, Int, List Int) is None
  octets is bytes fold true { ok, b } ok and ((b >= 0) and (b < 256))
  octets
    false then absent
    true then bounded-records (inodes, bytes)

# TK-DEC-492. The walk supplies both inode numbers. Check the two
# leading names on each continuation as well as on the first block.
anchor? is fn (
  (inode : Int, offset : Int, kind : Int, name : List Int), (expected : Int, parent : Boolean)
) -> Boolean
  empty : List Int is Empty
  dot is empty append 46
  here is (not parent) and (name = dot)
  above is parent and (name = (dot append 46))
  directory is (kind = 0) or (kind = 2)
  ((inode > 0) and (inode = expected)) and (directory and (here or above))

parent? is fn (rows : List (Int, Int, Int, List Int), number : Int) -> Boolean
  rows
    Empty then false
    Entry (row, rest) then anchor? (row, (number, true))

anchors? is fn (rows : List (Int, Int, Int, List Int), (current : Int, parent : Int)) -> Boolean
  rows
    Empty then false
    Entry (row, rest) then (anchor? (row, (current, false))) and (parent? (rest, parent))

anchored is fn (
  result : Optional List (Int, Int, Int, List Int), pair : (Int, Int)
) -> Optional List (Int, Int, Int, List Int)
  absent : Optional List (Int, Int, Int, List Int) is None
  result
    None then absent
    Some rows then checked-anchors (rows, anchors? (rows, pair))

checked-anchors is fn (
  rows : List (Int, Int, Int, List Int), valid : Boolean
) -> Optional List (Int, Int, Int, List Int)
  absent : Optional List (Int, Int, Int, List Int) is None
  valid
    true then Some rows
    false then absent

keep-name is fn (
  (position : Int, rows : List (Int, Int, Int, List Int), valid : Boolean),
  (inode : Int, end : Int, kind : Int, name : List Int)
) -> (Int, List (Int, Int, Int, List Int), Boolean)
  unique is rows fold true { ok, (other, stop, hint, key) } ok and (not (key = name))
  next is rows append (inode, end, kind, name)
  (position + 1, next, valid and unique)

# Never let a discarded slot move a later dot into either position.
include-slot is fn (
  (position : Int, rows : List (Int, Int, Int, List Int), valid : Boolean),
  (inode : Int, end : Int, kind : Int, name : List Int)
) -> (Int, List (Int, Int, Int, List Int), Boolean)
  inode = 0
    true then (position + 1, rows, valid and (position >= 2))
    false then keep-name ((position, rows, valid), (inode, end, kind, name))

complete-root is fn ((count : Int, rows : List (Int, Int, Int, List Int), valid : Boolean)) -> Optional List (Int, Int, Int, List Int)
  absent : Optional List (Int, Int, Int, List Int) is None
  valid and (count >= 2)
    false then absent
    true then Some rows

first-rows is fn (slots : List (Int, Int, Int, List Int)) -> Optional List (Int, Int, Int, List Int)
  empty : List (Int, Int, Int, List Int) is Empty
  final is slots fold (0, empty, true) { state, slot } include-slot (state, slot)
  complete-root final

checked-rows is fn (inodes : Int, bytes : List Int) -> Optional List (Int, Int, Int, List Int)
  absent : Optional List (Int, Int, Int, List Int) is None
  bounded-records (inodes, bytes)
    None then absent
    Some slots then first-rows slots

first-block is fn (
  context : (Int, Int, Int, Int), (inodes : Int, bytes : List Int)
) -> Optional List (Int, Int, Int, List Int)
  absent : Optional List (Int, Int, Int, List Int) is None
  checked-leaf (context, bytes)
    AcceptedLeaf body then checked-rows (inodes, body)
    otherwise absent

pub first-entries is fn (
  context : (Int, Int, Int, Int), (inodes : Int, logical : Int, bytes : List Int)
) -> Optional List (Int, Int, Int, List Int)
  absent : Optional List (Int, Int, Int, List Int) is None
  logical = 0
    false then absent
    true then anchored (first-block (context, (inodes, bytes)), (2, 2))

# TK-DEC-713. An index root has two dot records, an embedded
# table and a separate checksum tail. It is never a plain leaf.
index-anchor? is fn (
  (bytes : List Int, number : Int, span : Int), (start : Int, width : Int)
) -> Boolean
  kind is little (bytes, start + 7, 1)
  directory is (kind = 0) or (kind = 2)
  identity is ((little (bytes, start, 4)) = number) and ((little (bytes, start + 4, 2)) = span)
  name is ((little (bytes, start + 6, 1)) = width) and ((little (bytes, start + 8, 1)) = 46)
  dots is (width = 1) or ((little (bytes, start + 9, 1)) = 46)
  (identity and directory) and (name and dots)

index-header? is fn (
  (bytes : List Int, size : Int, inodes : Int, depth : Int), (current : Int, parent : Int)
) -> Boolean
  here is (current >= 2) and (current <= inodes)
  above is (parent >= 2) and (parent <= inodes)
  first is index-anchor? ((bytes, current, 12), (0, 1))
  second is index-anchor? ((bytes, parent, size - 12), (12, 2))
  reserved is ((little (bytes, 24, 4)) = 0) and ((little (bytes, size - 8, 4)) = 0)
  format is ((little (bytes, 28, 1)) <= 2) and ((little (bytes, 29, 3)) = (8 + (depth * 256)))
  ((here and above) and (first and second)) and (reserved and format)

# TK-DEC-717. The first slot inherits its lower boundary.
# Only odd continuation boundaries can be repeated.
ordered-bound? is fn (prior : Int, bound : Int) -> Boolean
  (bound > prior) or ((bound = prior) and ((bound % 2) = 1))

fresh-child? is fn ((size : Int, length : Int), (block : Int, seen : List Int)) -> Boolean
  fits is (block > 0) and ((block < 268435456) and ((block * size) < length))
  fits and (not (seen contains-entry block))

index-child is fn (
  (prior : Int, seen : List Int, valid : Boolean), (bytes : List Int, offset : Int, extent : (Int, Int))
) -> (Int, List Int, Boolean)
  bound is little (bytes, offset, 4)
  block is little (bytes, offset + 4, 4)
  fresh is fresh-child? (extent, (block, seen))
  (bound, seen append block, valid and ((ordered-bound? (prior, bound)) and fresh))

index-result is fn ((prior : Int, seen : List Int, valid : Boolean), upper : Int) -> Optional List Int
  absent : Optional List Int is None
  valid and (ordered-bound? (prior, upper))
    true then Some seen
    false then absent

index-children is fn (
  (bytes : List Int, base : Int, end : Int, extent : (Int, Int)), (lower : Int, upper : Int, seen : List Int)
) -> Optional List Int
  first is little (bytes, base + 4, 4)
  initial is (lower, seen append first, fresh-child? (extent, (first, seen)))
  offsets is collect ((base + 8) iterate ({ p } p + 8) take-while ({ p } p < end))
  index-result (offsets fold initial { state, p } index-child (state, (bytes, p, extent)), upper)

index-checksum? is fn ((bytes : List Int, size : Int, seed : Int), end : Int) -> Boolean
  prefix is bytes select-index (0 .. end)
  none : List Int is Empty
  word is none append 0 append 0 append 0 append 0
  checksums crc32c crc32c (seed, prefix concat word concat word)
    None then false
    Some residue then residue = (little (bytes, size - 4, 4))

index-table? is fn (
  (size : Int, seed : Int, bytes : List Int), (base : Int, count : Int)
) -> Boolean
  limit is little (bytes, base, 2)
  exact is ((limit * 8) + base + 8) = size
  exact and ((count > 0) and (count <= limit))
    false then false
    true then index-checksum? ((bytes, size, seed), base + (8 * count))

index-block? is fn (size : Int, bytes : List Int) -> Boolean
  width is (valid-size? size) and ((entry-count bytes) = size)
  octets is bytes fold true { ok, b } ok and ((b >= 0) and (b < 256))
  width and octets

whole-directory? is fn (size : Int, length : Int) -> Boolean
  size = 0
    true then false
    false then (length >= (2 * size)) and ((length % size) = 0)

index-root is fn (
  (size : Int, length : Int, seed : Int, inodes : Int), (pair : (Int, Int), bytes : List Int, depth : Int)
) -> Optional List Int
  absent : Optional List Int is None
  addresses is (inodes >= 2) and (inodes < 4294967296)
  (index-block? (size, bytes)) and (addresses and (whole-directory? (size, length)))
    false then absent
    true then root-table ((size, length, seed, bytes), (index-header? ((bytes, size, inodes, depth), pair), depth))

# Each interior slot in the root accounts for one node plus
# between one and (size - 16) / 8 leaves.
root-coverage? is fn ((size : Int, length : Int), (depth : Int, count : Int)) -> Boolean
  depth = 0
    true then length = ((1 + count) * size)
    false then (length >= ((1 + (2 * count)) * size)) and ((8 * (length - size)) <= (count * (size - 8) * size))

root-table is fn (
  (size : Int, length : Int, seed : Int, bytes : List Int), (header : Boolean, depth : Int)
) -> Optional List Int
  absent : Optional List Int is None
  empty : List Int is Empty
  count is little (bytes, 34, 2)
  fits is root-coverage? ((size, length), (depth, count))
  (header and fits) and (index-table? ((size, seed, bytes), (32, count)))
    false then absent
    true then index-children ((bytes, 32, 32 + (8 * count), (size, length)), (0, 4294967296, empty))

pub direct-index? is fn (
  layout : (Int, Int, Int, Int), (pair : (Int, Int), bytes : List Int)
) -> Boolean
  index-root (layout, (pair, bytes, 0))
    None then false
    Some blocks then true

index-bound is fn ((bytes : List Int, end : Int), p : Int) -> Int
  p = 32
    true then 0
    false then index-next ((bytes, end), p)

index-next is fn ((bytes : List Int, end : Int), p : Int) -> Int
  p = end
    true then 4294967296
    false then little (bytes, p, 4)

index-range is fn ((bytes : List Int, end : Int), p : Int) -> (Int, Int, Int)
  lower is index-bound ((bytes, end), p)
  upper is index-next ((bytes, end), p + 8)
  (little (bytes, p + 4, 4), lower, upper)

pub indirect-root is fn (
  layout : (Int, Int, Int, Int), (pair : (Int, Int), bytes : List Int)
) -> Optional List (Int, Int, Int)
  absent : Optional List (Int, Int, Int) is None
  index-root (layout, (pair, bytes, 1))
    None then absent
    Some blocks then root-ranges (bytes, blocks)

root-ranges is fn (bytes : List Int, blocks : List Int) -> Optional List (Int, Int, Int)
  empty : List (Int, Int, Int) is Empty
  end is 32 + (8 * (entry-count blocks))
  offsets is collect (32 iterate ({ p } p + 8) take-while ({ p } p < end))
  ranges is offsets fold empty { rows, p } rows append (index-range ((bytes, end), p))
  Some ranges

interior-span is fn (size : Int) -> Int
  size = 65536
    true then 65535
    false then size

interior-table is fn (
  (size : Int, length : Int, seed : Int, bytes : List Int), range : (Int, Int, List Int)
) -> Optional List Int
  absent : Optional List Int is None
  span is interior-span size
  header is ((little (bytes, 0, 4)) = 0) and ((little (bytes, 4, 4)) = span)
  reserved is (little (bytes, size - 8, 4)) = 0
  count is little (bytes, 10, 2)
  (header and reserved) and (index-table? ((size, seed, bytes), (8, count)))
    false then absent
    true then index-children ((bytes, 8, 8 + (8 * count), (size, length)), range)

# The walk selects the range from the verified root and threads
# the complete reservation list through successive interior blocks.
pub indirect-node is fn (
  (size : Int, length : Int, seed : Int, bytes : List Int), range : (Int, Int, List Int)
) -> Optional List Int
  absent : Optional List Int is None
  (index-block? (size, bytes)) and (whole-directory? (size, length))
    false then absent
    true then interior-table ((size, length, seed, bytes), range)

# TK-DEC-476. Keep active starts until the next live entry or EOF
# supplies the continuation. Even an unused slot moves the position.
start-slot is fn (
  (state : (Int, List (Int, Int, Int, List Int), Boolean), base : Int, start : Int),
  (inode : Int, end : Int, kind : Int, name : List Int)
) -> ((Int, List (Int, Int, Int, List Int), Boolean), Int, Int)
  next is include-slot (state, (inode, base + start, kind, name))
  (next, base, end)

started is fn (
  (result : (Int, List (Int, Int, Int, List Int), Boolean), base : Int, end : Int)
) -> Optional List (Int, Int, Int, List Int)
  complete-root result

accept-slots is fn (
  (base : Int, prior : List (Int, Int, Int, List Int)), slots : List (Int, Int, Int, List Int)
) -> Optional List (Int, Int, Int, List Int)
  count : Int is entry-count prior
  initial is ((count, prior, true), base, 0)
  started (slots fold initial { state, slot } start-slot (state, slot))

add-body is fn (
  (base : Int, inodes : Int, prior : List (Int, Int, Int, List Int)), body : List Int
) -> Optional List (Int, Int, Int, List Int)
  absent : Optional List (Int, Int, Int, List Int) is None
  bounded-records (inodes, body)
    None then absent
    Some slots then accept-slots ((base, prior), slots)

# Only the walk knows the required next logical number and file size.
# These intermediate offsets are never directory cookies.
pub append-linear is fn (
  (context : (Int, Int, Int, Int), inodes : Int, logical : Int, bytes : List Int),
  prior : List (Int, Int, Int, List Int)
) -> Optional List (Int, Int, Int, List Int)
  append-directory ((context, inodes, logical, bytes), ((2, 2), prior))

pub append-directory is fn (
  (context : (Int, Int, Int, Int), inodes : Int, logical : Int, bytes : List Int),
  (pair : (Int, Int), prior : List (Int, Int, Int, List Int))
) -> Optional List (Int, Int, Int, List Int)
  absent : Optional List (Int, Int, Int, List Int) is None
  base : Int is logical * (entry-count bytes)
  count is entry-count prior
  first is (logical = 0) and (count = 0)
  later is (logical > 0) and (count >= 2)
  first or later
    false then absent
    true then anchored (append-checked ((context, bytes), (base, inodes, prior)), pair)

append-checked is fn (
  (context : (Int, Int, Int, Int), bytes : List Int),
  input : (Int, Int, List (Int, Int, Int, List Int))
) -> Optional List (Int, Int, Int, List Int)
  append-body (checked-leaf (context, bytes), input)

append-body is fn (
  leaf : CheckedLeaf, input : (Int, Int, List (Int, Int, Int, List Int))
) -> Optional List (Int, Int, Int, List Int)
  absent : Optional List (Int, Int, Int, List Int) is None
  leaf
    RejectedLeaf reason then absent
    AcceptedLeaf body then add-body (input, body)

# TK-DEC-714. Only the two anchor records survive the index
# check. Their starts are private to the pending name search.
pub index-starts is fn (
  (current : Int, parent : Int), bytes : List Int
) -> Optional List (Int, Int, Int, List Int)
  empty : List Int is Empty
  rows : List (Int, Int, Int, List Int) is Empty
  dot is empty append 46
  here is (current, 0, little (bytes, 7, 1), dot)
  above is (parent, 12, little (bytes, 19, 1), dot append 46)
  Some (rows append here append above)

# TK-DEC-718. An empty set of interior ranges denotes a complete
# direct root. A nonempty set fixes the role of each interior block.
pub walk-index is fn (
  layout : (Int, Int, Int, Int), (pair : (Int, Int), bytes : List Int, count : Int, features : Int)
) -> Optional List (Int, Int, Int)
  absent : Optional List (Int, Int, Int) is None
  ((typed-entries? features) and (count = 0)) and ((entry-count bytes) >= 32)
    true then root-depth (layout, (pair, bytes))
    false then absent

root-depth is fn (
  layout : (Int, Int, Int, Int), (pair : (Int, Int), bytes : List Int)
) -> Optional List (Int, Int, Int)
  (little (bytes, 30, 1)) = 1
    true then indirect-root (layout, (pair, bytes))
    false then direct-ranges (direct-index? (layout, (pair, bytes)))

direct-ranges is fn (valid : Boolean) -> Optional List (Int, Int, Int)
  absent : Optional List (Int, Int, Int) is None
  empty : List (Int, Int, Int) is Empty
  valid
    true then Some empty
    false then absent

index-leaf is fn (
  (size : Int, length : Int, seed : Int, inodes : Int),
  (logical : Int, pair : (Int, Int), prior : List (Int, Int, Int, List Int), bytes : List Int, features : Int)
) -> Optional List (Int, Int, Int, List Int)
  absent : Optional List (Int, Int, Int, List Int) is None
  valid is (typed-entries? features) and ((valid-size? size) and ((entry-count bytes) = size))
  inside is (logical > 0) and ((logical * size) < length)
  (valid and inside) and (anchors? (prior, pair))
    false then absent
    true then append-body (leaf-tail ((size, seed), bytes), (logical * size, inodes, prior))

# The owner consumes index roots and interior blocks separately.
pub append-walk is fn (
  (size : Int, features : Int, flags : Int, seed : Int),
  (inodes : Int, logical : Int, length : Int, bytes : List Int, pair : (Int, Int), prior : List (Int, Int, Int, List Int))
) -> Optional List (Int, Int, Int, List Int)
  context is (size, features, flags, seed)
  flags = 528384
    false then append-directory ((context, inodes, logical, bytes), (pair, prior))
    true then index-leaf ((size, length, seed, inodes), (logical, pair, prior, bytes, features))

# The record scan has already restricted every active type to 0..7.
linux-type is fn (kind : Int) -> Int
  empty : List Int is Empty
  types is empty append 0 append 8 append 4 append 2 append 6 append 1 append 12 append 10
  selected is types select-index (kind .. (kind + 1))
  selected fold 0 { previous, code } code

# Carry the previous row until a successor supplies its cookie.
emit is fn (
  (rows : List (Int, Int, Int, List Int), inode : Int, kind : Int, name : List Int),
  cookie : Int
) -> List (Int, Int, Int, List Int)
  inode = 0
    true then rows
    false then rows append (inode, cookie, linux-type kind, name)

remember is fn (
  previous : (List (Int, Int, Int, List Int), Int, Int, List Int),
  (inode : Int, start : Int, kind : Int, name : List Int)
) -> (List (Int, Int, Int, List Int), Int, Int, List Int)
  (emit (previous, start), inode, kind, name)

# The owner supplies a complete sequence of starts and the inode size.
pub with-cookies is fn (starts : List (Int, Int, Int, List Int), length : Int) -> List (Int, Int, Int, List Int)
  empty : List (Int, Int, Int, List Int) is Empty
  name : List Int is Empty
  final is starts fold (empty, 0, 0, name) { state, row } remember (state, row)
  emit (final, length)

# TK-DEC-480. Look up an ordinary component by exact bytes. The
# containing mount and path walker own dot and dot-dot.
ordinary-component? is fn (name : List Int) -> Boolean
  empty : List Int is Empty
  dot is empty append 46
  special is (name = dot) or (name = (dot append 46))
  length is entry-count name
  size is (length > 0) and (length <= 255)
  valid is name fold true { ok, b } ok and (((b > 0) and (b < 256)) and (not (b = 47)))
  (size and valid) and (not special)

find-name is fn (
  (hits : Int, number : Int, hint : Int, wanted : List Int),
  (inode : Int, cookie : Int, kind : Int, name : List Int)
) -> (Int, Int, Int, List Int)
  wanted = name
    true then (hits + 1, inode, kind, wanted)
    false then (hits, number, hint, wanted)

unique-match is fn (
  (hits : Int, number : Int, hint : Int, wanted : List Int)
) -> Optional (Boolean, Int, Int)
  absent : Optional (Boolean, Int, Int) is None
  hits <= 1
    true then Some (hits = 1, number, hint)
    false then absent

# On the completed listing a genuine miss is Some (false, 0, 0).
pub component is fn (
  rows : List (Int, Int, Int, List Int), name : List Int
) -> Optional (Boolean, Int, Int)
  absent : Optional (Boolean, Int, Int) is None
  ordinary-component? name
    false then absent
    true then unique-match (rows fold (0, 0, 0, name) { state, row } find-name (state, row))

# TK-DEC-495. A filesystem can support indexing without an index
# in this inode. Only iteration needs the one-block hash-order test.
pub searchable? is fn ((features : Int, flags : Int), name : List Int) -> Boolean
  words is ((features >= 0) and (features < 4294967296)) and ((flags >= 0) and (flags < 4294967296))
  words and ((plain? (features, flags)) and (ordinary-component? name))

# TK-DEC-716. Metadata needs the checked inode and its volume
# format. Search also bounds the supported tree depth below.
pub indexed-directory? is fn (
  (size : Int, compatible : Int, features : Int), (length : Int, flags : Int)
) -> Boolean
  words is ((compatible >= 0) and (compatible < 4294967296)) and ((features >= 0) and (features < 4294967296))
  enabled is (compatible % 64) >= 32
  format is words and (enabled and (typed-entries? features))
  indexed is (format and (flags = 528384)) and (valid-size? size)
  indexed and (whole-directory? (size, length))

# Keep plain search and directory listing eligibility unchanged.
# A full root has (size - 40) / 8 slots. Each can name one
# interior block with (size - 16) / 8 leaves.
pub search-format? is fn (
  (size : Int, compatible : Int, features : Int), (length : Int, flags : Int, name : List Int)
) -> Boolean
  format is (size, compatible, features)
  bounded is ((length - size) * 64) <= (size * (size - 40) * (size - 8))
  flags = 528384
    false then searchable? ((features, flags), name)
    true then (indexed-directory? (format, (length, flags))) and (bounded and (ordinary-component? name))

search-hint is fn ((found : Boolean, number : Int, hint : Int)) -> Optional (Boolean, Int, Int)
  absent : Optional (Boolean, Int, Int) is None
  (hint >= 0) and (hint < 8)
    false then absent
    true then Some (found, number, linux-type hint)

# The walk supplies checked starts with ext4 hints. A returned
# lookup carries the Linux hint but no directory position.
pub search-starts is fn (
  starts : List (Int, Int, Int, List Int), name : List Int
) -> Optional (Boolean, Int, Int)
  absent : Optional (Boolean, Int, Int) is None
  component (starts, name)
    None then absent
    Some result then search-hint result

# TK-DEC-503. The stored path comes from checked member names.
# Count consumed input bytes so all separators after the selected
# member survive. Only a repeated separator inside the match is skipped.
consume-path is fn (
  (pending : List Int, used : Int, slash : Boolean, valid : Boolean), byte : Int
) -> (List Int, Int, Boolean, Boolean)
  ok is valid and ((byte > 0) and (byte <= 255))
  pending
    Empty then (pending, used, slash, ok)
    Entry (next, rest) then path-byte ((pending, used, slash, ok), (byte, next, rest))

path-byte is fn (
  (pending : List Int, used : Int, slash : Boolean, valid : Boolean),
  (byte : Int, next : Int, rest : List Int)
) -> (List Int, Int, Boolean, Boolean)
  slash and (byte = 47)
    true then (pending, used + 1, true, valid)
    false then (rest, used + 1, byte = 47, valid and (byte = next))

boundary? is fn (tail : List Int) -> Boolean
  tail
    Empty then true
    Entry (byte, rest) then byte = 47

remaining-path is fn (
  bytes : List Int, (pending : List Int, used : Int, slash : Boolean, valid : Boolean)
) -> Optional List Int
  absent : Optional List Int is None
  tail is bytes select-index (used .. (entry-count bytes))
  complete is (empty? pending) and (not slash)
  (valid and complete) and ((used = 0) or (boundary? tail))
    false then absent
    true then Some tail

relative? is fn (bytes : List Int) -> Boolean
  bytes
    Empty then false
    Entry (byte, rest) then not (byte = 47)

after-path is fn (bytes : List Int, selected : List Int) -> Optional List Int
  zero : Int is 0
  state is bytes fold (selected, zero, false, relative? bytes) { current, byte } consume-path (current, byte)
  remaining-path (bytes, state)

# Locate just the next name. A later dot, long name or missing
# component must not decide the result of an earlier lookup.
name-span is fn ((start : Int, width : Int, done : Boolean), byte : Int) -> (Int, Int, Boolean)
  done or ((width > 0) and (byte = 47))
    true then (start, width, true)
    false then scan-name ((start, width), byte)

scan-name is fn ((start : Int, width : Int), byte : Int) -> (Int, Int, Boolean)
  byte = 47
    true then (start + 1, width, false)
    false then (start, width + 1, false)

span-name is fn (bytes : List Int, (start : Int, width : Int, done : Boolean)) -> Optional List Int
  absent : Optional List Int is None
  name is bytes select-index (start .. (start + width))
  ordinary-component? name
    false then absent
    true then Some name

pub next-name is fn (bytes : List Int) -> Optional List Int
  zero : Int is 0
  span is bytes fold (zero, zero, false) { state, byte } name-span (state, byte)
  span-name (bytes, span)

pub relative-name is fn (bytes : List Int) -> Optional List Int
  absent : Optional List Int is None
  relative? bytes
    false then absent
    true then next-name bytes

# TK-DEC-558. A metadata query has no proposed description or
# access mode. Compare the original spelling before consuming a prefix.
stat-suffix is fn (
  (owner : Int, path : List Int, follow : Boolean, remaining : Int),
  (expected : Int, suffix : List Int, choice : Boolean, budget : Int, selected : List Int)
) -> Optional List Int
  absent : Optional List Int is None
  same is (owner = expected) and (path = suffix)
  policy is (follow = choice) and (remaining = budget)
  (same and policy) and ((owner > 0) and (remaining >= 0))
    false then absent
    true then after-path (path, selected)

stat-prefix is fn (
  (selected : List Int, request : (Int, List Int, Boolean, Int)),
  (owner : Int, suffix : List Int, follow : Boolean, budget : Int)
) -> Optional List Int
  stat-suffix (request, (owner, suffix, follow, budget, selected))

pub stat-tail is fn (
  (selected : List Int, request : Optional (Int, List Int, Boolean, Int)),
  expected : (Int, List Int, Boolean, Int)
) -> Optional List Int
  absent : Optional List Int is None
  request
    None then absent
    Some fields then stat-prefix ((selected, fields), expected)

same-suffix? is fn (expected : Optional List Int, path : List Int) -> Boolean
  expected
    None then false
    Some bytes then bytes = path

route-path is fn (
  (path : List Int, expected : Optional List Int, selected : List Int),
  (owner : Int, id : Int, required : Boolean, follow : Boolean, remaining : Int)
) -> Optional (Int, Int, Boolean, Boolean, Int, List Int)
  absent : Optional (Int, Int, Boolean, Boolean, Int, List Int) is None
  same-suffix? (expected, path)
    false then absent
    true then route-tail (after-path (path, selected), (owner, id, required, follow, remaining))

route-tail is fn (
  tail : Optional List Int, (owner : Int, id : Int, required : Boolean, follow : Boolean, remaining : Int)
) -> Optional (Int, Int, Boolean, Boolean, Int, List Int)
  absent : Optional (Int, Int, Boolean, Boolean, Int, List Int) is None
  tail
    None then absent
    Some bytes then Some (owner, id, required, follow, remaining, bytes)

route-name is fn (
  (path : Optional List Int, expected : Optional List Int, selected : List Int),
  settings : (Int, Int, Boolean, Boolean, Int)
) -> Optional (Int, Int, Boolean, Boolean, Int, List Int)
  absent : Optional (Int, Int, Boolean, Boolean, Int, List Int) is None
  path
    None then absent
    Some bytes then route-path ((bytes, expected, selected), settings)

matching-open? is fn (
  (owner : Int, id : Int, write : Boolean, required : Boolean, follow : Boolean, remaining : Int),
  fields : (Int, Int, Boolean, Boolean, Boolean, Int)
) -> Boolean
  valid is ((owner > 0) and (id > 0)) and ((remaining >= 0) and (not write))
  valid and ((owner, id, write, required, follow, remaining) = fields)

route-request is fn (
  (selected : List Int, expected : Optional List Int, fields : (Int, Int, Boolean, Boolean, Boolean, Int)),
  (owner : Int, path : Optional List Int, id : Int, write : Boolean, required : Boolean, follow : Boolean, remaining : Int)
) -> Optional (Int, Int, Boolean, Boolean, Int, List Int)
  absent : Optional (Int, Int, Boolean, Boolean, Int, List Int) is None
  matching-open? ((owner, id, write, required, follow, remaining), fields)
    false then absent
    true then route-name ((path, expected, selected), (owner, id, required, follow, remaining))

pub open-route is fn (
  (selected : List Int, request : Optional (Int, Optional List Int, Int, Boolean, Boolean, Boolean, Int)),
  (owner : Int, expected : Optional List Int, id : Int, write : Boolean, required : Boolean, follow : Boolean, remaining : Int)
) -> Optional (Int, Int, Boolean, Boolean, Int, List Int)
  absent : Optional (Int, Int, Boolean, Boolean, Int, List Int) is None
  fields is (owner, id, write, required, follow, remaining)
  request
    None then absent
    Some actual then route-request ((selected, expected, fields), actual)

# TK-DEC-508. Only an absent suffix denotes the delegated mount.
# Even an empty byte list is a different request.
confirmed-id is fn (valid : Boolean, id : Int) -> Optional Int
  absent : Optional Int is None
  valid
    true then Some id
    false then absent

no-suffix? is fn (path : Optional List Int) -> Boolean
  path
    None then true
    Some bytes then false

mount-id is fn (
  (owner : Int, path : Optional List Int, id : Int, write : Boolean, required : Boolean, follow : Boolean, remaining : Int),
  (mount : Int, key : Optional List Int, proposal : Int, writing : Boolean, directory : Boolean, final : Boolean, budget : Int)
) -> Optional Int
  same is matching-open? ((owner, id, write, required, follow, remaining), (mount, proposal, writing, directory, final, budget))
  confirmed-id (same and ((no-suffix? path) and (no-suffix? key)), id)

mounted-id is fn (
  request : Optional (Int, Optional List Int, Int, Boolean, Boolean, Boolean, Int),
  expected : (Int, Optional List Int, Int, Boolean, Boolean, Boolean, Int)
) -> Optional Int
  absent : Optional Int is None
  request
    None then absent
    Some actual then mount-id (actual, expected)

# A directory can be the last component with or without a trailing
# slash. Never discard an unsupported component after it.
at-directory is fn (
  (owner : Int, id : Int, required : Boolean, follow : Boolean, remaining : Int, tail : List Int)
) -> Optional Int
  complete is tail fold true { ok, byte } ok and (byte = 47)
  confirmed-id (complete, id)

child-id is fn (route : Optional (Int, Int, Boolean, Boolean, Int, List Int)) -> Optional Int
  absent : Optional Int is None
  route
    None then absent
    Some fields then at-directory fields

pub listing-id is fn (
  (selected : Optional List Int, request : Optional (Int, Optional List Int, Int, Boolean, Boolean, Boolean, Int)),
  expected : (Int, Optional List Int, Int, Boolean, Boolean, Boolean, Int)
) -> Optional Int
  selected
    None then mounted-id (request, expected)
    Some path then child-id (open-route ((path, request), expected))

use language (version is v0.1)
# LK-DT-001, LK-DT-002. Interpret one immutable version 17 compatible blob.
# Offsets and sizes use exact integers. Data carries no device authority.

number is fn ((bytes : List Int, start : Int, count : Int)) -> Int
  (bytes select-index (start .. (start + count))) fold 0 { n, byte } (n * 256) + byte

cell is fn (bytes : List Int, start : Int) -> Int
  number (bytes, start, 4)

valid-header? is fn (bytes : List Int) -> Boolean
  (entry-count bytes) >= 72
    true then header-fields? bytes
    false then false

header-fields? is fn (bytes : List Int) -> Boolean
  total is entry-count bytes
  structure is cell (bytes, 8)
  strings is cell (bytes, 12)
  reserve is cell (bytes, 16)
  names is cell (bytes, 32)
  size is cell (bytes, 36)
  identity is ((cell (bytes, 0)) = 3490578157) and ((cell (bytes, 4)) = total)
  version is cell (bytes, 20)
  oldest is cell (bytes, 24)
  revision is ((version = 17) and (oldest = 16)) or ((version > 17) and ((oldest = 16) or (oldest = 17)))
  aligned is ((reserve % 8) = 0) and (((structure % 4) = 0) and ((size % 4) = 0))
  ordered is ((40 <= reserve) and ((reserve + 16) <= structure)) and ((size >= 16) and ((structure + size) <= strings))
  geometry is (aligned and ordered) and ((strings + names) <= total)
  (identity and revision) and geometry

# A terminator ends the reservation list. A free gap before the structure
# may still contain bytes, including extra slots reserved by the producer.
reservation is fn ((ranges : List (Int, Int), address : Int, size : Int)) -> (List (Int, Int), Boolean, Boolean)
  limit is address + size
  distinct is ranges fold true { ok, (base, count) } ok and ((limit <= base) or ((base + count) <= address))
  (address = 0) and (size = 0)
    true then (ranges, true, true)
    false then (ranges append (address, size), false, (distinct and (size > 0)) and (limit <= 18446744073709551616))

reserve-step is fn ((bytes : List Int, at : Int, ranges : List (Int, Int), done : Boolean, valid : Boolean)) -> (List (Int, Int), Boolean, Boolean)
  done or (not valid)
    true then (ranges, done, valid)
    false then reservation (ranges, number (bytes, at, 8), number (bytes, at + 8, 8))

reservations is fn ((bytes : List Int, start : Int, limit : Int)) -> (List (Int, Int), Boolean, Boolean)
  offsets is collect (start iterate ({ i } i + 16) take-while ({ i } (i + 16) <= limit))
  empty-ranges : List (Int, Int) is Empty
  offsets fold (empty-ranges, false, true) { (ranges, done, valid), at } reserve-step (bytes, at, ranges, done, valid)

prefix-step is fn ((count : Int, found : Boolean, byte : Int, separator : Int)) -> (Int, Boolean)
  found or (byte = separator)
    true then (count, true)
    false then (count + 1, false)

prefix-size is fn ((count : Int, found : Boolean)) -> Int
  count

before is fn (bytes : List Int, separator : Int) -> Int
  end is bytes fold (0, false) { (count, found), byte } prefix-step (count, found, byte, separator)
  prefix-size end

letter? is fn (byte : Int) -> Boolean
  ((65 <= byte) and (byte <= 90)) or ((97 <= byte) and (byte <= 122))

ordinary? is fn (byte : Int) -> Boolean
  digit is (48 <= byte) and (byte <= 57)
  alphanumeric is (letter? byte) or digit
  punctuation is ((43 <= byte) and (byte <= 46)) or (byte = 95)
  alphanumeric or punctuation

drop-separator is fn (unit : List Int) -> List Int
  unit
    Empty then unit
    Entry (at, tail) then tail

valid-node? is fn (name : List Int) -> Boolean
  size is entry-count name
  split is before (name, 64)
  unit is name select-index (split .. size)
  tail is drop-separator unit
  base is name select-index (0 .. split)
  good-base is base fold true { ok, byte } ok and (ordinary? byte)
  good-unit is tail fold true { ok, byte } ok and (ordinary? byte)
  prefix is (letter? (first-or-negative name)) and (split <= 31)
  address is (split = size) or ((split + 1) < size)
  (prefix and good-base) and (address and good-unit)

valid-key? is fn (name : List Int) -> Boolean
  valid is name fold true { ok, byte } ok and ((ordinary? byte) or ((byte = 35) or (byte = 63)))
  (valid and ((entry-count name) > 0)) and ((entry-count name) <= 31)

aligned-end is fn (limit : Int) -> Int
  limit + ((4 - (limit % 4)) % 4)

padded? is fn ((block : List Int, limit : Int, next : Int)) -> Boolean
  next <= ((entry-count block) - 4)
    true then (block select-index (limit .. next)) fold true { ok, byte } ok and (byte = 0)
    false then false

# Each node is (structure offset, parent offset, full name). A root has
# parent -1. Each property is (node offset, name bytes, value bytes).
# Closing a child ends its parent's property phase, even across NOPs.
Walk is Union
  Invalid
  Cursor : Record (next : Int, stack : List Int, closed : Boolean, nodes : List (Int, Int, List Int), properties : List (Int, List Int, List Int))

first-or-negative is fn (stack : List Int) -> Int
  first stack
    Some id then id
    None then -1

open-node is fn (s : Record (next : Int, stack : List Int, closed : Boolean, nodes : List (Int, Int, List Int), properties : List (Int, List Int, List Int)), block : List Int) -> Walk
  start is (s next) + 4
  suffix is block select-index (start .. (entry-count block))
  length is before (suffix, 0)
  name is suffix select-index (0 .. length)
  end is start + length + 1
  next is aligned-end end
  parent is first-or-negative (s stack)
  duplicate is (s nodes) fold false { found, (id, p, n) } found or ((p = parent) and (n = name))
  is-root is ((parent = -1) and (empty? (s nodes))) and (length = 0)
  child is (parent >= 0) and (valid-node? name)
  ((is-root or child) and (not duplicate)) and (padded? (block, end, next))
    true then Cursor (s with (next is next, stack is (s stack) prepend (s next), closed is false, nodes is (s nodes) append (s next, parent, name)))
    false then Invalid

close-node is fn (s : Record (next : Int, stack : List Int, closed : Boolean, nodes : List (Int, Int, List Int), properties : List (Int, List Int, List Int))) -> Walk
  s stack
    Empty then Invalid
    Entry (id, tail) then Cursor (s with (next is (s next) + 4, stack is tail, closed is true))

property is fn ((s : Record (next : Int, stack : List Int, closed : Boolean, nodes : List (Int, Int, List Int), properties : List (Int, List Int, List Int)), block : List Int, strings : List Int)) -> Walk
  key is cell (block, (s next) + 8)
  start is (s next) + 12
  end is start + (cell (block, (s next) + 4))
  next is aligned-end end
  (key < (entry-count strings)) and (padded? (block, end, next))
    true then named-property (s, strings select-index (key .. (entry-count strings)), block select-index (start .. end), next)
    false then Invalid

named-property is fn ((s : Record (next : Int, stack : List Int, closed : Boolean, nodes : List (Int, Int, List Int), properties : List (Int, List Int, List Int)), suffix : List Int, data : List Int, next : Int)) -> Walk
  length is before (suffix, 0)
  name is suffix select-index (0 .. length)
  owner is first-or-negative (s stack)
  duplicate is (s properties) fold false { found, (id, n, previous) } found or ((id = owner) and (name = n))
  valid is ((length < (entry-count suffix)) and (valid-key? name)) and (not duplicate)
  valid
    true then Cursor (s with (next is next, properties is (s properties) append (owner, name, data)))
    false then Invalid

token is fn ((s : Record (next : Int, stack : List Int, closed : Boolean, nodes : List (Int, Int, List Int), properties : List (Int, List Int, List Int)), block : List Int, strings : List Int, at : Int)) -> Walk
  at = (s next)
    true then dispatch (s, block, strings)
    false then Cursor s

dispatch is fn ((s : Record (next : Int, stack : List Int, closed : Boolean, nodes : List (Int, Int, List Int), properties : List (Int, List Int, List Int)), block : List Int, strings : List Int)) -> Walk
  cell (block, s next)
    = 1 then open-node (s, block)
    = 2 then close-node s
    = 3 then admit-property (s, block, strings)
    = 4 then Cursor (s with (next is (s next) + 4))
    otherwise Invalid

admit-property is fn ((s : Record (next : Int, stack : List Int, closed : Boolean, nodes : List (Int, Int, List Int), properties : List (Int, List Int, List Int)), block : List Int, strings : List Int)) -> Walk
  owner is (not (empty? (s stack))) and (not (s closed))
  owner and (((s next) + 12) <= ((entry-count block) - 4))
    true then property (s, block, strings)
    false then Invalid

step is fn ((walk : Walk, block : List Int, strings : List Int, at : Int)) -> Walk
  walk
    Invalid then Invalid
    Cursor s then token (s, block, strings, at)

finish is fn ((s : Record (next : Int, stack : List Int, closed : Boolean, nodes : List (Int, Int, List Int), properties : List (Int, List Int, List Int)), end : Int, cpu : Int, ranges : List (Int, Int))) -> Optional (Int, List (Int, Int), List (Int, Int, List Int), List (Int, List Int, List Int))
  absent : Optional (Int, List (Int, Int), List (Int, Int, List Int), List (Int, List Int, List Int)) is None
  ((s next) = end) and ((empty? (s stack)) and (not (empty? (s nodes))))
    true then Some (cpu, ranges, s nodes, s properties)
    false then absent

walk-tree is fn ((block : List Int, strings : List Int, cpu : Int, ranges : List (Int, Int))) -> Optional (Int, List (Int, Int), List (Int, Int, List Int), List (Int, List Int, List Int))
  stack : List Int is Empty
  nodes : List (Int, Int, List Int) is Empty
  properties : List (Int, List Int, List Int) is Empty
  start is Cursor (next is 0, stack is stack, closed is false, nodes is nodes, properties is properties)
  end is (entry-count block) - 4
  offsets is collect (0 iterate ({ i } i + 4) take-while ({ i } i < end))
  state is offsets fold start { s, at } step (s, block, strings, at)
  absent : Optional (Int, List (Int, Int), List (Int, Int, List Int), List (Int, List Int, List Int)) is None
  state
    Invalid then absent
    Cursor s then finish (s, end, cpu, ranges)

blocks is fn (bytes : List Int, (ranges : List (Int, Int), done : Boolean, valid : Boolean)) -> Optional (Int, List (Int, Int), List (Int, Int, List Int), List (Int, List Int, List Int))
  structure is cell (bytes, 8)
  strings is cell (bytes, 12)
  end is structure + (cell (bytes, 36))
  limit is strings + (cell (bytes, 32))
  names is (limit = strings) or ((number (bytes, limit - 1, 1)) = 0)
  absent : Optional (Int, List (Int, Int), List (Int, Int, List Int), List (Int, List Int, List Int)) is None
  ((valid and done) and names) and ((cell (bytes, end - 4)) = 9)
    true then walk-tree (bytes select-index (structure .. end), bytes select-index (strings .. limit), cell (bytes, 28), ranges)
    false then absent

pub decode is fn (bytes : List Int) -> Optional (Int, List (Int, Int), List (Int, Int, List Int), List (Int, List Int, List Int))
  octets is bytes fold true { ok, byte } ok and ((byte >= 0) and (byte <= 255))
  absent : Optional (Int, List (Int, Int), List (Int, Int, List Int), List (Int, List Int, List Int)) is None
  octets and (valid-header? bytes)
    true then blocks (bytes, reservations (bytes, cell (bytes, 16), cell (bytes, 8)))
    false then absent

# LK-DT-002. Interpret selected properties after structural validation.
# Only ASCII literals supplied by this module pass through this conversion.
literal is fn (text : String) -> List Int
  empty : List Int is Empty
  (unicode-scalar-characters text) fold empty { result, c } result append (unicode-scalar-value c)

lookup-step is fn ((previous : Optional List Int, matches : Boolean, value : List Int)) -> Optional List Int
  matches
    true then Some value
    false then previous

lookup is fn ((properties : List (Int, List Int, List Int), owner : Int, key : List Int)) -> Optional List Int
  absent : Optional List Int is None
  properties fold absent { previous, (id, name, data) } lookup-step (previous, (id = owner) and (name = key), data)

printable? is fn (byte : Int) -> Boolean
  (32 <= byte) and (byte <= 126)

status-value is fn (bytes : List Int) -> Optional Boolean
  absent : Optional Boolean is None
  okay is bytes = ((literal "okay") append 0)
  ok is bytes = ((literal "ok") append 0)
  end is before (bytes, 0)
  text is bytes select-index (0 .. end)
  valid is text fold true { good, byte } good and (printable? byte)
  (valid and (end > 0)) and ((end + 1) = (entry-count bytes))
    true then Some (okay or ok)
    false then absent

availability is fn (status : Optional List Int) -> Optional Boolean
  status
    None then Some true
    Some bytes then status-value bytes

# Rank zero is the first, most specific identifier. Never return a
# matching prefix when any later identifier in the list is malformed.
string-step is fn ((rows : List (Int, List Int), word : List Int, valid : Boolean, byte : Int)) -> (List (Int, List Int), List Int, Boolean)
  blank : List Int is Empty
  byte = 0
    true then (rows append (entry-count rows, word), blank, valid and (not (empty? word)))
    false then (rows, word append byte, valid and (printable? byte))

complete-list is fn ((rows : List (Int, List Int), word : List Int, valid : Boolean)) -> Optional List (Int, List Int)
  absent : Optional List (Int, List Int) is None
  (valid and (empty? word)) and (not (empty? rows))
    true then Some rows
    false then absent

compatibility is fn (value : Optional List Int) -> Optional List (Int, List Int)
  rows : List (Int, List Int) is Empty
  word : List Int is Empty
  value
    None then Some rows
    Some bytes then complete-list (bytes fold (rows, word, true) { (r, w, good), byte } string-step (r, w, good, byte))

# LK-DT-002. Decode addresses in parent bus coordinates only. These are
# descriptions, including for unavailable nodes. They cannot be used for I/O.
width is fn (value : Optional List Int, fallback : Int) -> Int
  value
    None then fallback
    Some bytes then width-cell bytes

width-cell is fn (bytes : List Int) -> Int
  (entry-count bytes) = 4
    true then cell (bytes, 0)
    false then -1

extent is fn ((bytes : List Int, at : Int, count : Int)) -> Optional Int
  omitted : Optional Int is None
  count = 0
    true then omitted
    false then Some (number (bytes, at, count))

# Cell widths give a positive stride. Count complete groups from the
# end and prepend their starts to preserve property order. A partial
# group invalidates the whole property, including any complete entries.
offset-step is fn ((end : Int, used : Int, starts : List Int, stride : Int)) -> (Int, Int, List Int)
  (used + 1) = stride
    true then (end - stride, 0, starts prepend (end - stride))
    false then (end, used + 1, starts)

complete-offsets is fn ((end : Int, used : Int, starts : List Int)) -> Optional List Int
  absent : Optional List Int is None
  (end = 0) and (used = 0)
    true then Some starts
    false then absent

entry-offsets is fn ((bytes : List Int, stride : Int)) -> Optional List Int
  empty : List Int is Empty
  length : Int is entry-count bytes
  offsets is bytes fold (length, 0, empty) { (end, used, starts), byte } offset-step (end, used, starts, stride)
  complete-offsets offsets

entries is fn ((bytes : List Int, address : Int, size : Int)) -> Optional List (Int, Optional Int)
  stride is address + size
  absent : Optional List (Int, Optional Int) is None
  starts is entry-offsets (bytes, stride)
  starts
    None then absent
    Some offsets then whole-entries (offsets, bytes, address, size)

whole-entries is fn ((starts : List Int, bytes : List Int, address : Int, size : Int)) -> Optional List (Int, Optional Int)
  absent : Optional List (Int, Optional Int) is None
  empty : List (Int, Optional Int) is Empty
  empty? starts
    true then absent
    false then Some (starts fold empty { result, at } result append (number (bytes, at, address), extent (bytes, at + address, size)))

bus-entries is fn ((bytes : List Int, parent : Int, properties : List (Int, List Int, List Int))) -> Optional List (Int, Optional Int)
  address is width (lookup (properties, parent, literal "#address-cells"), 2)
  size is width (lookup (properties, parent, literal "#size-cells"), 1)
  supported is ((1 <= address) and (address <= 2)) and ((0 <= size) and (size <= 2))
  absent : Optional List (Int, Optional Int) is None
  (parent >= 0) and supported
    true then entries (bytes, address * 4, size * 4)
    false then absent

registers is fn ((id : Int, parent : Int, properties : List (Int, List Int, List Int))) -> Optional List (Int, Optional Int)
  empty : List (Int, Optional Int) is Empty
  lookup (properties, id, literal "reg")
    None then Some empty
    Some bytes then bus-entries (bytes, parent, properties)

# LK-DT-002. A window is (child start, child exclusive end, parent start).
# Validate both address spaces and the whole set before using any entry.
address-limit is fn (count : Int) -> Int
  count
    = 1 then 4294967296
    = 2 then 18446744073709551616
    otherwise 0

simple-bus? is fn (ids : Optional List (Int, List Int)) -> Boolean
  key is literal "simple-bus"
  ids
    None then false
    Some rows then rows fold false { found, (rank, name) } found or (name = key)

add-window is fn ((previous : Optional List (Int, Int, Int), child : Int, destination : Int, size : Int, local-limit : Int, outer-limit : Int)) -> Optional List (Int, Int, Int)
  absent : Optional List (Int, Int, Int) is None
  valid is (size > 0) and (((child + size) <= local-limit) and ((destination + size) <= outer-limit))
  previous
    None then absent
    Some rows then disjoint-window (rows, child, child + size, destination, valid)

disjoint-window is fn ((rows : List (Int, Int, Int), start : Int, end : Int, destination : Int, valid : Boolean)) -> Optional List (Int, Int, Int)
  disjoint is rows fold valid { ok, (lo, hi, base) } ok and ((end <= lo) or (hi <= start))
  absent : Optional List (Int, Int, Int) is None
  disjoint
    true then Some (rows append (start, end, destination))
    false then absent

window-step is fn ((previous : Optional List (Int, Int, Int), bytes : List Int, at : Int, child : Int, parent : Int, size : Int)) -> Optional List (Int, Int, Int)
  local is number (bytes, at, child * 4)
  outer is number (bytes, at + (child * 4), parent * 4)
  length is number (bytes, at + ((child + parent) * 4), size * 4)
  add-window (previous, local, outer, length, address-limit child, address-limit parent)

windows is fn ((bytes : List Int, child : Int, parent : Int, size : Int)) -> Optional List (Int, Int, Int)
  stride is (child + parent + size) * 4
  rows : List (Int, Int, Int) is Empty
  absent : Optional List (Int, Int, Int) is None
  entry-offsets (bytes, stride)
    None then absent
    Some offsets then offsets fold (Some rows) { previous, at } window-step (previous, bytes, at, child, parent, size)

bus-map is fn ((bytes : List Int, owner : Int, parent : Int, child : Int, properties : List (Int, List Int, List Int))) -> Optional List (Int, Int, Int)
  ids is compatibility (lookup (properties, owner, literal "compatible"))
  outer is width (lookup (properties, parent, literal "#address-cells"), 2)
  size is width (lookup (properties, owner, literal "#size-cells"), 1)
  widths is ((address-limit child) > 0) and ((address-limit outer) > 0)
  lengths is (size = 1) or (size = 2)
  absent : Optional List (Int, Int, Int) is None
  ((simple-bus? ids) and widths) and lengths
    true then windows (bytes, child, outer, size)
    false then absent

# Parent-first node order becomes child-first here. A single fold can
# follow every ancestor without recursion, even for an empty identity map.
space is fn ((id : Int, parent : Int, properties : List (Int, List Int, List Int))) -> (Int, Int, Int, Optional List (Int, Int, Int))
  child is width (lookup (properties, id, literal "#address-cells"), 2)
  absent : Optional List (Int, Int, Int) is None
  lookup (properties, id, literal "ranges")
    None then (id, parent, address-limit child, absent)
    Some bytes then (id, parent, address-limit child, bus-map (bytes, id, parent, child, properties))

resolve-window is fn ((previous : Optional Int, at : Int, size : Int, lo : Int, hi : Int, base : Int)) -> Optional Int
  (lo <= at) and ((at + size) <= hi)
    true then Some (base + (at - lo))
    false then previous

cross is fn ((windows : List (Int, Int, Int), at : Int, size : Int)) -> Optional Int
  absent : Optional Int is None
  empty? windows
    true then Some at
    false then windows fold absent { result, (lo, hi, base) } resolve-window (result, at, size, lo, hi, base)

translate is fn ((mapping : Optional List (Int, Int, Int), at : Int, size : Int)) -> Optional Int
  absent : Optional Int is None
  mapping
    None then absent
    Some rows then cross (rows, at, size)

within is fn ((parent : Int, limit : Int, mapping : Optional List (Int, Int, Int), at : Int, size : Int)) -> Optional Int
  absent : Optional Int is None
  (at + size) <= limit
    true then move-up (parent, mapping, at, size)
    false then absent

move-up is fn ((parent : Int, mapping : Optional List (Int, Int, Int), at : Int, size : Int)) -> Optional Int
  parent = -1
    true then Some at
    false then translate (mapping, at, size)

ancestor is fn ((wanted : Int, value : Optional Int, id : Int, parent : Int, limit : Int, mapping : Optional List (Int, Int, Int), size : Int)) -> (Int, Optional Int)
  wanted = id
    true then (parent, advance (value, parent, limit, mapping, size))
    false then (wanted, value)

advance is fn ((value : Optional Int, parent : Int, limit : Int, mapping : Optional List (Int, Int, Int), size : Int)) -> Optional Int
  value
    None then value
    Some at then within (parent, limit, mapping, at, size)

root-result is fn ((wanted : Int, value : Optional Int)) -> Optional Int
  absent : Optional Int is None
  wanted = -1
    true then value
    false then absent

to-root is fn ((spaces : List (Int, Int, Int, Optional List (Int, Int, Int)), parent : Int, local : Int, size : Int)) -> Optional Int
  absent : Optional Int is None
  (size > 0) and (parent >= 0)
    true then root-result (spaces fold (parent, Some local) { (wanted, value), (id, p, limit, mapping) } ancestor (wanted, value, id, p, limit, mapping, size))
    false then absent

region is fn ((spaces : List (Int, Int, Int, Optional List (Int, Int, Int)), parent : Int, local : Int, length : Optional Int)) -> (Int, Optional Int, Optional Int)
  length
    None then (local, length, length)
    Some size then (local, length, to-root (spaces, parent, local, size))

regions is fn ((spaces : List (Int, Int, Int, Optional List (Int, Int, Int)), parent : Int, local : Optional List (Int, Optional Int))) -> Optional List (Int, Optional Int, Optional Int)
  empty : List (Int, Optional Int, Optional Int) is Empty
  absent : Optional List (Int, Optional Int, Optional Int) is None
  local
    None then absent
    Some rows then Some (rows fold empty { result, (at, length) } result append (region (spaces, parent, at, length)))

node-info is fn ((id : Int, parent : Int, properties : List (Int, List Int, List Int), spaces : List (Int, Int, Int, Optional List (Int, Int, Int)))) -> (Int, Optional Boolean, Optional List (Int, List Int), Optional List (Int, Optional Int, Optional Int))
  status is lookup (properties, id, literal "status")
  compatible is lookup (properties, id, literal "compatible")
  (id, availability status, compatibility compatible, regions (spaces, parent, registers (id, parent, properties)))

pub describe is fn ((cpu : Int, ranges : List (Int, Int), nodes : List (Int, Int, List Int), properties : List (Int, List Int, List Int))) -> List (Int, Optional Boolean, Optional List (Int, List Int), Optional List (Int, Optional Int, Optional Int))
  empty : List (Int, Optional Boolean, Optional List (Int, List Int), Optional List (Int, Optional Int, Optional Int)) is Empty
  initial : List (Int, Int, Int, Optional List (Int, Int, Int)) is Empty
  spaces is nodes fold initial { result, (id, parent, name) } result prepend (space (id, parent, properties))
  nodes fold empty { results, (id, parent, name) } results append (node-info (id, parent, properties, spaces))

# LK-DT-002. Index the whole tree first so consumers may precede their
# providers. An equal legacy linux,phandle on the same node is an alias.
add-handle is fn ((rows : List (Int, Int), handle : Int, owner : Int)) -> Optional List (Int, Int)
  valid is (0 < handle) and (handle < 4294967295)
  unique is rows fold valid { ok, (value, node) } ok and ((handle = value) = (node = owner))
  known is rows fold false { found, (value, node) } found or (handle = value)
  absent : Optional List (Int, Int) is None
  unique
    true then Some (insert-handle (rows, handle, owner, known))
    false then absent

insert-handle is fn ((rows : List (Int, Int), handle : Int, owner : Int, known : Boolean)) -> List (Int, Int)
  known
    true then rows
    false then rows append (handle, owner)

index-handle is fn ((previous : Optional List (Int, Int), owner : Int, bytes : List Int)) -> Optional List (Int, Int)
  previous
    None then previous
    Some rows then add-handle (rows, width-cell bytes, owner)

handle-step is fn ((previous : Optional List (Int, Int), owner : Int, bytes : List Int, selected : Boolean)) -> Optional List (Int, Int)
  selected
    true then index-handle (previous, owner, bytes)
    false then previous

handle-index is fn (properties : List (Int, List Int, List Int)) -> Optional List (Int, Int)
  key is literal "phandle"
  legacy is literal "linux,phandle"
  empty : List (Int, Int) is Empty
  properties fold (Some empty) { previous, (owner, name, bytes) } handle-step (previous, owner, bytes, (name = key) or (name = legacy))

choose-id is fn ((previous : Int, node : Int, matches : Boolean)) -> Int
  matches
    true then node
    false then previous

# Only read argument cells after the provider's count has been checked
# against the remaining bytes. The counter never controls an unchecked loop.
arguments is fn ((bytes : List Int, start : Int, end : Int)) -> List Int
  offsets is collect (start iterate ({ i } i + 4) take-while ({ i } i < end))
  empty : List Int is Empty
  offsets fold empty { result, i } result append (cell (bytes, i))

# A stopped list never publishes a matching prefix. Offset is measured
# in bytes from the start of this one consumer property.
ReferenceWalk is Union
  Failed : (Int, String)
  Reading : (Int, List (Int, Int, List Int))

read-reference is fn ((rows : List (Int, Int, List Int), bytes : List Int, at : Int, handles : List (Int, Int), properties : List (Int, List Int, List Int), key : List Int)) -> ReferenceWalk
  handle is cell (bytes, at)
  provider is handles fold -1 { previous, (value, node) } choose-id (previous, node, value = handle)
  (handle > 0) and (handle < 4294967295)
    true then read-provider (rows, bytes, at, handle, provider, properties, key)
    false then Failed (at, "invalid-handle")

read-provider is fn ((rows : List (Int, Int, List Int), bytes : List Int, at : Int, handle : Int, provider : Int, properties : List (Int, List Int, List Int), key : List Int)) -> ReferenceWalk
  provider >= 0
    true then read-count (rows, bytes, at, handle, provider, lookup (properties, provider, key))
    false then Failed (at, "missing-provider")

read-count is fn ((rows : List (Int, Int, List Int), bytes : List Int, at : Int, handle : Int, provider : Int, value : Optional List Int)) -> ReferenceWalk
  value
    None then Failed (at, "missing-count")
    Some field then read-arguments (rows, bytes, at, handle, provider, width-cell field)

read-arguments is fn ((rows : List (Int, Int, List Int), bytes : List Int, at : Int, handle : Int, provider : Int, count : Int)) -> ReferenceWalk
  start is at + 4
  end is start + (count * 4)
  count >= 0
    true then checked-arguments (rows, bytes, at, handle, provider, end)
    false then Failed (at, "invalid-count")

checked-arguments is fn ((rows : List (Int, Int, List Int), bytes : List Int, at : Int, handle : Int, provider : Int, end : Int)) -> ReferenceWalk
  end <= (entry-count bytes)
    true then Reading (end, rows append (handle, provider, arguments (bytes, at + 4, end)))
    false then Failed (at, "truncated-arguments")

reference-step is fn ((state : ReferenceWalk, bytes : List Int, at : Int, handles : List (Int, Int), properties : List (Int, List Int, List Int), key : List Int)) -> ReferenceWalk
  state
    Failed error then state
    Reading cursor then visit-reference (cursor, (bytes, at, handles, properties, key))

visit-reference is fn ((next : Int, rows : List (Int, Int, List Int)), (bytes : List Int, at : Int, handles : List (Int, Int), properties : List (Int, List Int, List Int), key : List Int)) -> ReferenceWalk
  next = at
    true then read-reference (rows, bytes, at, handles, properties, key)
    false then Reading (next, rows)

reference-list is fn ((bytes : List Int, handles : List (Int, Int), properties : List (Int, List Int, List Int), key : List Int)) -> (Optional (Int, String), List (Int, Int, List Int))
  size is entry-count bytes
  offsets is collect (0 iterate ({ i } i + 4) take-while ({ i } (i + 4) <= size))
  empty : List (Int, Int, List Int) is Empty
  state is offsets fold (Reading (0, empty)) { s, at } reference-step (s, bytes, at, handles, properties, key)
  state
    Failed error then (Some error, empty)
    Reading cursor then complete-references (cursor, size)

complete-references is fn ((end : Int, rows : List (Int, Int, List Int)), size : Int) -> (Optional (Int, String), List (Int, Int, List Int))
  empty : List (Int, Int, List Int) is Empty
  size = end
    true then nonempty-references rows
    false then (Some (end, "partial-cell"), empty)

nonempty-references is fn (rows : List (Int, Int, List Int)) -> (Optional (Int, String), List (Int, Int, List Int))
  none : Optional (Int, String) is None
  empty? rows
    true then (Some (0, "empty-list"), rows)
    false then (none, rows)

# Only named bindings select a cell-count property. Unknown properties
# remain opaque even when their first cell happens to equal a phandle.
argument-key is fn ((name : List Int, bindings : List (List Int, List Int))) -> List Int
  empty : List Int is Empty
  bindings fold empty { previous, (consumer, key) } choose-key (previous, key, consumer = name)

choose-key is fn ((previous : List Int, key : List Int, matches : Boolean)) -> List Int
  matches
    true then key
    false then previous

connect is fn ((result : List (Int, List Int, (Optional (Int, String), List (Int, Int, List Int))), owner : Int, name : List Int, bytes : List Int, key : List Int, index : Optional List (Int, Int), properties : List (Int, List Int, List Int))) -> List (Int, List Int, (Optional (Int, String), List (Int, Int, List Int)))
  empty? key
    true then result
    false then result append (owner, name, resolve (index, properties, bytes, key))

resolve is fn ((index : Optional List (Int, Int), properties : List (Int, List Int, List Int), bytes : List Int, key : List Int)) -> (Optional (Int, String), List (Int, Int, List Int))
  empty : List (Int, Int, List Int) is Empty
  index
    None then (Some (0, "invalid-index"), empty)
    Some handles then reference-list (bytes, handles, properties, key)

pub references is fn ((cpu : Int, ranges : List (Int, Int), nodes : List (Int, Int, List Int), properties : List (Int, List Int, List Int))) -> (Optional List (Int, Int), List (Int, List Int, (Optional (Int, String), List (Int, Int, List Int))))
  index is handle-index properties
  initial : List (List Int, List Int) is Empty
  clocks is initial append (literal "clocks", literal "#clock-cells")
  resets is clocks append (literal "resets", literal "#reset-cells")
  bindings is resets append (literal "power-domains", literal "#power-domain-cells")
  empty : List (Int, List Int, (Optional (Int, String), List (Int, Int, List Int))) is Empty
  links is properties fold empty { result, (owner, name, bytes) } connect (result, owner, name, bytes, argument-key (name, bindings), index, properties)
  (index, links)

# TK-DRIVER-FIXED-CLOCK-001. A rate is a description, never an observed
# service. The owner offset links it to references in this same tree.
pub FixedClock is Union
  OtherBinding
  MixedClockIdentifiers
  MissingClockCells
  InvalidClockCells
  MissingFrequency
  InvalidFrequency
  InvalidAccuracy
  InvalidOutputName
  UnsupportedClockProperty
  FixedRate : (Int, Optional Int, Optional List Int)

clock-fields is fn (properties : List (Int, List Int, List Int), owner : Int) -> Boolean
  empty : List List Int is Empty
  identity is ((empty append (literal "compatible")) append (literal "status")) append (literal "phandle")
  basic is (identity append (literal "linux,phandle")) append (literal "#clock-cells")
  rate is (basic append (literal "clock-frequency")) append (literal "clock-accuracy")
  allowed is rate append (literal "clock-output-names")
  properties fold true { good, (id, name, data) } good and ((not (id = owner)) or (allowed contains-entry name))

finish-clock is fn ((frequency : Int, accuracy : Optional Int, name : Optional List Int, fields : Boolean)) -> FixedClock
  fields
    true then FixedRate (frequency, accuracy, name)
    false then UnsupportedClockProperty

clock-name is fn ((frequency : Int, accuracy : Optional Int, names : Optional List (Int, List Int), fields : Boolean)) -> FixedClock
  names
    None then InvalidOutputName
    Some rows then clock-output (frequency, accuracy, rows, fields)

clock-output is fn ((frequency : Int, accuracy : Optional Int, rows : List (Int, List Int), fields : Boolean)) -> FixedClock
  absent : Optional List Int is None
  name is rows fold absent { previous, (rank, word) } Some word
  (entry-count rows) <= 1
    true then finish-clock (frequency, accuracy, name, fields)
    false then InvalidOutputName

clock-accuracy is fn ((frequency : Int, accuracy : Optional List Int, names : Optional List Int, fields : Boolean)) -> FixedClock
  absent : Optional Int is None
  accuracy
    None then clock-name (frequency, absent, compatibility names, fields)
    Some bytes then checked-accuracy (frequency, bytes, names, fields)

checked-accuracy is fn ((frequency : Int, bytes : List Int, names : Optional List Int, fields : Boolean)) -> FixedClock
  (entry-count bytes) = 4
    true then clock-name (frequency, Some (cell (bytes, 0)), compatibility names, fields)
    false then InvalidAccuracy

clock-frequency is fn ((bytes : List Int, accuracy : Optional List Int, names : Optional List Int, fields : Boolean)) -> FixedClock
  size is entry-count bytes
  (size = 4) or (size = 8)
    true then clock-accuracy (number (bytes, 0, size), accuracy, names, fields)
    false then InvalidFrequency

clock-cells is fn ((count : List Int, frequency : Optional List Int, accuracy : Optional List Int, names : Optional List Int, fields : Boolean)) -> FixedClock
  (width-cell count) = 0
    true then required-rate (frequency, accuracy, names, fields)
    false then InvalidClockCells

required-rate is fn ((frequency : Optional List Int, accuracy : Optional List Int, names : Optional List Int, fields : Boolean)) -> FixedClock
  frequency
    None then MissingFrequency
    Some bytes then clock-frequency (bytes, accuracy, names, fields)

fixed-provider is fn ((owner : Int, properties : List (Int, List Int, List Int))) -> FixedClock
  cells is lookup (properties, owner, literal "#clock-cells")
  frequency is lookup (properties, owner, literal "clock-frequency")
  accuracy is lookup (properties, owner, literal "clock-accuracy")
  names is lookup (properties, owner, literal "clock-output-names")
  cells
    None then MissingClockCells
    Some bytes then clock-cells (bytes, frequency, accuracy, names, clock-fields (properties, owner))

unique-clock is fn ((owner : Int, properties : List (Int, List Int, List Int), count : Int)) -> FixedClock
  count = 1
    true then fixed-provider (owner, properties)
    false then MixedClockIdentifiers

matching-clock is fn ((owner : Int, identifiers : List (Int, List Int), properties : List (Int, List Int, List Int))) -> FixedClock
  fixed is literal "fixed-clock"
  matches is identifiers fold false { found, (rank, item) } found or (item = fixed)
  matches
    true then unique-clock (owner, properties, entry-count identifiers)
    false then OtherBinding

pub fixed-clock is fn ((properties : List (Int, List Int, List Int), owner : Int)) -> FixedClock
  compatibility (lookup (properties, owner, literal "compatible"))
    None then OtherBinding
    Some identifiers then matching-clock (owner, identifiers, properties)

# Keep the public decision typed. Only the hosted report transports
# failure names as text, with no rate on failure.
clock-error is fn (owner : Int, reason : String) -> (Int, Optional String, Optional (Int, Optional Int, Optional List Int))
  absent : Optional (Int, Optional Int, Optional List Int) is None
  (owner, Some reason, absent)

clock-row is fn ((rows : List (Int, Optional String, Optional (Int, Optional Int, Optional List Int)), owner : Int, result : FixedClock)) -> List (Int, Optional String, Optional (Int, Optional Int, Optional List Int))
  good : Optional String is None
  result
    OtherBinding then rows
    MixedClockIdentifiers then rows append (clock-error (owner, "mixed-identifiers"))
    MissingClockCells then rows append (clock-error (owner, "missing-clock-cells"))
    InvalidClockCells then rows append (clock-error (owner, "invalid-clock-cells"))
    MissingFrequency then rows append (clock-error (owner, "missing-frequency"))
    InvalidFrequency then rows append (clock-error (owner, "invalid-frequency"))
    InvalidAccuracy then rows append (clock-error (owner, "invalid-accuracy"))
    InvalidOutputName then rows append (clock-error (owner, "invalid-output-name"))
    UnsupportedClockProperty then rows append (clock-error (owner, "unsupported-property"))
    FixedRate rate then rows append (owner, good, Some rate)

clock-report is fn ((cpu : Int, ranges : List (Int, Int), nodes : List (Int, Int, List Int), properties : List (Int, List Int, List Int))) -> List (Int, Optional String, Optional (Int, Optional Int, Optional List Int))
  empty : List (Int, Optional String, Optional (Int, Optional Int, Optional List Int)) is Empty
  nodes fold empty { rows, (owner, parent, name) } clock-row (rows, owner, fixed-clock (properties, owner))

# TK-DRIVER-CLOCK-SELECTION-001. Validate the complete ancestry before
# selecting providers. The local view remains unchanged for diagnostics.
include-node is fn ((ids : List Int, owner : Int, accepted : Boolean)) -> List Int
  accepted
    true then ids append owner
    false then ids

available-node is fn ((ids : List Int, owner : Int, status : Optional Boolean)) -> List Int
  status
    None then ids
    Some enabled then include-node (ids, owner, enabled)

active-nodes is fn ((cpu : Int, ranges : List (Int, Int), nodes : List (Int, Int, List Int), properties : List (Int, List Int, List Int)), views : List (Int, Optional Boolean, Optional List (Int, List Int), Optional List (Int, Optional Int, Optional Int))) -> List Int
  empty : List Int is Empty
  local is views fold empty { ids, (owner, status, names, spans) } available-node (ids, owner, status)
  nodes fold empty { ids, (owner, parent, name) } include-node (ids, owner, (local contains-entry owner) and ((parent = -1) or (ids contains-entry parent)))

clock-source is fn ((ids : List Int, owner : Int, rate : Optional (Int, Optional Int, Optional List Int), active : List Int)) -> List Int
  rate
    None then ids
    Some description then include-node (ids, owner, active contains-entry owner)

# A later valid request cannot restore a rejected selection.
select-clock is fn ((previous : Optional List Int, provider : Int, arguments : List Int, sources : List Int)) -> Optional List Int
  absent : Optional List Int is None
  previous
    None then absent
    Some ids then append-clock (ids, provider, (empty? arguments) and (sources contains-entry provider))

append-clock is fn ((ids : List Int, provider : Int, valid : Boolean)) -> Optional List Int
  absent : Optional List Int is None
  valid
    true then Some (ids append provider)
    false then absent

select-clocks is fn ((enabled : Boolean, sources : List Int), (issue : Optional (Int, String), links : List (Int, Int, List Int))) -> Optional List Int
  absent : Optional List Int is None
  issue
    Some error then absent
    None then select-links (links, sources, enabled and (not (empty? links)))

select-links is fn ((links : List (Int, Int, List Int), sources : List Int, valid : Boolean)) -> Optional List Int
  absent : Optional List Int is None
  empty : List Int is Empty
  valid
    false then absent
    true then links fold (Some empty) { previous, (handle, provider, args) } select-clock (previous, provider, args, sources)

add-clock-plan is fn ((plans : List (Int, Optional List Int), owner : Int, selected : Boolean, result : (Optional (Int, String), List (Int, Int, List Int)), active : List Int, sources : List Int)) -> List (Int, Optional List Int)
  selected
    true then plans append (owner, select-clocks ((active contains-entry owner, sources), result))
    false then plans

# resolve marks every binding failed when the tree-wide index is invalid.
fixed-clock-plans is fn ((index : Optional List (Int, Int), bindings : List (Int, List Int, (Optional (Int, String), List (Int, Int, List Int)))), (active : List Int, clocks : List (Int, Optional String, Optional (Int, Optional Int, Optional List Int)))) -> List (Int, Optional List Int)
  empty : List Int is Empty
  sources is clocks fold empty { ids, (owner, error, rate) } clock-source (ids, owner, rate, active)
  key is literal "clocks"
  none : List (Int, Optional List Int) is Empty
  bindings fold none { plans, (owner, name, result) } add-clock-plan (plans, owner, name = key, result, active, sources)

# Keep all input tables tied to the same validated tree.
pub board-report is fn (tree : (Int, List (Int, Int), List (Int, Int, List Int), List (Int, List Int, List Int))) -> ((Int, List (Int, Int), List (Int, Int, List Int), List (Int, List Int, List Int)), List (Int, Optional Boolean, Optional List (Int, List Int), Optional List (Int, Optional Int, Optional Int)), (Optional List (Int, Int), List (Int, List Int, (Optional (Int, String), List (Int, Int, List Int)))), List (Int, Optional String, Optional (Int, Optional Int, Optional List Int)), List (Int, Optional List Int))
  views is describe tree
  links is references tree
  clocks is clock-report tree
  active is active-nodes (tree, views)
  plans is fixed-clock-plans (links, (active, clocks))
  (tree, views, links, clocks, plans)

# TK-FIRMWARE-FILE-001. One immutable tree below the VFS mount.
# These values identify entries in this snapshot. They grant no authority.
pub FirmwareEntry is Union
  TreeDirectory : Int
  TreeProperty : (Int, List Int, List Int)
  TreeUnavailable
  TreeMissing
  TreeNotDirectory
  TreeInvalidName
  TreeConflict

pub FirmwareRead is Union
  FileBytes : (Int, List Int)
  InvalidInterval
  NotProperty

component? is fn (name : List Int) -> Boolean
  length is entry-count name
  size is (length > 0) and (length <= 255)
  ordinary is (not (name = (literal "."))) and (not (name = (literal "..")))
  clean is name fold true { ok, b } ok and (((b > 0) and (b <= 255)) and (not (b = 47)))
  (size and ordinary) and clean

directory-entry is fn (child : Int) -> FirmwareEntry
  child >= 0
    true then TreeDirectory child
    false then TreeMissing

file-entry is fn ((owner : Int, key : List Int, child : Int, bytes : List Int)) -> FirmwareEntry
  child >= 0
    true then TreeConflict
    false then TreeProperty (owner, key, bytes)

child-of is fn ((nodes : List (Int, Int, List Int), properties : List (Int, List Int, List Int), owner : Int, key : List Int)) -> FirmwareEntry
  component? key
    true then find-child (nodes, properties, owner, key)
    false then TreeInvalidName

# Decode guarantees unique sibling names, including the sole unnamed root.
matching-node is fn ((previous : Int, id : Int, matches : Boolean)) -> Int
  matches
    true then id
    false then previous

node-offset is fn ((nodes : List (Int, Int, List Int), owner : Int, key : List Int)) -> Int
  nodes fold -1 { previous, (id, parent, name) } matching-node (previous, id, (parent = owner) and (name = key))

find-child is fn ((nodes : List (Int, Int, List Int), properties : List (Int, List Int, List Int), owner : Int, key : List Int)) -> FirmwareEntry
  child is node-offset (nodes, owner, key)
  lookup (properties, owner, key)
    None then directory-entry child
    Some bytes then file-entry (owner, key, child, bytes)

descend is fn ((nodes : List (Int, Int, List Int), properties : List (Int, List Int, List Int), entry : FirmwareEntry, key : List Int)) -> FirmwareEntry
  entry
    TreeDirectory owner then child-of (nodes, properties, owner, key)
    TreeProperty fields then TreeNotDirectory
    otherwise entry

walk-files is fn ((cpu : Int, ranges : List (Int, Int), nodes : List (Int, Int, List Int), properties : List (Int, List Int, List Int)), components : List List Int) -> FirmwareEntry
  empty : List Int is Empty
  offset is node-offset (nodes, -1, empty)
  offset >= 0
    true then components fold (TreeDirectory offset) { entry, key } descend (nodes, properties, entry, key)
    false then TreeUnavailable

pub firmware-lookup is fn (tree : Optional (Int, List (Int, Int), List (Int, Int, List Int), List (Int, List Int, List Int)), components : List List Int) -> FirmwareEntry
  tree
    None then TreeUnavailable
    Some data then walk-files (data, components)

read-interval is fn (bytes : List Int, (position : Int, count : Int)) -> FirmwareRead
  (position >= 0) and (count >= 0)
    true then FileBytes (entry-count bytes, bytes select-index (position .. (position + count)))
    false then InvalidInterval

read-bytes is fn ((owner : Int, name : List Int, bytes : List Int), interval : (Int, Int)) -> FirmwareRead
  read-interval (bytes, interval)

pub firmware-read is fn ((entry : FirmwareEntry, position : Int, count : Int)) -> FirmwareRead
  entry
    TreeProperty fields then read-bytes (fields, (position, count))
    otherwise NotProperty

# TK-VFS-FIRMWARE-NAMESPACE-001. A missing property is distinct from
# an existing flag with an empty value.
pub firmware-read-indexed is fn (property : Optional List Int, interval : (Int, Int)) -> FirmwareRead
  property
    Some bytes then read-interval (bytes, interval)
    None then NotProperty

# TK-FIRMWARE-DIRECTORY-001. A row is (node, name, optional byte count).
# Directories have no byte count. A flag property has a count of zero.
pub FirmwareDirectory is Union
  DirectoryEntries : (Int, List (Int, List Int, Optional Int))
  DirectoryFailure : FirmwareEntry

include-component is fn ((names : List List Int, key : List Int, selected : Boolean)) -> List List Int
  selected
    true then names append key
    false then names

append-property is fn ((owner : Int, rows : List (Int, List Int, Optional Int)), (id : Int, name : List Int, bytes : List Int)) -> FirmwareDirectory
  length : Int is entry-count bytes
  DirectoryEntries (owner, rows append (id, name, Some length))

append-entry is fn ((owner : Int, rows : List (Int, List Int, Optional Int)), (key : List Int, entry : FirmwareEntry)) -> FirmwareDirectory
  absent : Optional Int is None
  entry
    TreeDirectory id then DirectoryEntries (owner, rows append (id, key, absent))
    TreeProperty fields then append-property ((owner, rows), fields)
    otherwise DirectoryFailure entry

# Resolve each candidate with the lookup rules. A failed lookup discards
# the whole prefix and determines the result for all remaining names.
add-name is fn ((state : FirmwareDirectory, nodes : List (Int, Int, List Int), properties : List (Int, List Int, List Int), owner : Int, key : List Int)) -> FirmwareDirectory
  state
    DirectoryFailure reason then state
    DirectoryEntries data then append-entry (data, (key, child-of (nodes, properties, owner, key)))

list-contents is fn ((nodes : List (Int, Int, List Int), properties : List (Int, List Int, List Int), owner : Int)) -> FirmwareDirectory
  none : List List Int is Empty
  files is properties fold none { names, (id, name, bytes) } include-component (names, name, id = owner)
  keys is nodes fold files { names, (id, parent, name) } include-component (names, name, parent = owner)
  empty : List (Int, List Int, Optional Int) is Empty
  keys fold (DirectoryEntries (owner, empty)) { state, key } add-name (state, nodes, properties, owner, key)

directory-of is fn ((cpu : Int, ranges : List (Int, Int), nodes : List (Int, Int, List Int), properties : List (Int, List Int, List Int)), entry : FirmwareEntry) -> FirmwareDirectory
  entry
    TreeDirectory owner then list-contents (nodes, properties, owner)
    TreeProperty fields then DirectoryFailure TreeNotDirectory
    otherwise DirectoryFailure entry

pub firmware-list is fn (tree : Optional (Int, List (Int, Int), List (Int, Int, List Int), List (Int, List Int, List Int)), components : List List Int) -> FirmwareDirectory
  tree
    None then DirectoryFailure TreeUnavailable
    Some data then directory-of (data, walk-files (data, components))

# The hosted interpreter takes text. Use exactly three decimal digits per
# octet. The same range check applies to programmatic callers of decode.
decimal-step is fn ((values : List Int, n : Int, count : Int, digit : Int)) -> (List Int, Int, Int)
  count = 2
    true then (values append (n * 10 + digit), 0, 0)
    false then (values, n * 10 + digit, count + 1)

input-step is fn ((values : List Int, n : Int, count : Int, c : Character)) -> (List Int, Int, Int)
  ascii-decimal-digit c
    Some digit then decimal-step (values, n, count, digit)
    None then (values append 256, 0, 0)

from-input is fn ((values : List Int, n : Int, count : Int)) -> Optional (Int, List (Int, Int), List (Int, Int, List Int), List (Int, List Int, List Int))
  absent : Optional (Int, List (Int, Int), List (Int, Int, List Int), List (Int, List Int, List Int)) is None
  count = 0
    true then decode values
    false then absent

decode-input is fn (text : String) -> Optional (Int, List (Int, Int), List (Int, Int, List Int), List (Int, List Int, List Int))
  octets : List Int is Empty
  data is (collect (characters text)) fold (octets, 0, 0) { (values, n, count), c } input-step (values, n, count, c)
  from-input data

solve is fn (text : String) -> Optional ((Int, List (Int, Int), List (Int, Int, List Int), List (Int, List Int, List Int)), List (Int, Optional Boolean, Optional List (Int, List Int), Optional List (Int, Optional Int, Optional Int)), (Optional List (Int, Int), List (Int, List Int, (Optional (Int, String), List (Int, Int, List Int)))), List (Int, Optional String, Optional (Int, Optional Int, Optional List Int)), List (Int, Optional List Int))
  absent : Optional ((Int, List (Int, Int), List (Int, Int, List Int), List (Int, List Int, List Int)), List (Int, Optional Boolean, Optional List (Int, List Int), Optional List (Int, Optional Int, Optional Int)), (Optional List (Int, Int), List (Int, List Int, (Optional (Int, String), List (Int, Int, List Int)))), List (Int, Optional String, Optional (Int, Optional Int, Optional List Int)), List (Int, Optional List Int)) is None
  decode-input text
    None then absent
    Some tree then Some (board-report tree)

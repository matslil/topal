use language (version is v0.1)
use library checksums (version is v0.1)
use library filesystems (version is v0.1)

# TK-DEC-670. The caller retains the file and storage grants. Only
# completed trees expose the initialized runs and physical exclusions.
pub Tree is Union
  InvalidTree
  Walking : ((Int, Int, Int, Int), List (Int, Int, Int, Int), List (Int, Int), List (Int, Int, Int))

open-index is fn (
  (floor : Int, blocks : Int, width : Int, seed : Int),
  (pending : List (Int, Int, Int, Int), used : List (Int, Int))
) -> Tree
  empty : List (Int, Int, Int) is Empty
  Walking ((floor, blocks, width, seed), pending, used, empty)

prepare is fn (
  (floor : Int, blocks : Int, width : Int, seed : Int), input : (List Int, List (Int, Int))
) -> Tree
  filesystems ext4-extents inode-index ((floor, blocks), input)
    None then InvalidTree
    Some fields then open-index ((floor, blocks, width, seed), fields)

pub tree-begin is fn (
  (floor : Int, blocks : Int, width : Int, seed : Int), (bytes : List Int, reserved : List (Int, Int))
) -> Tree
  widths is collect (1024 iterate ({ n } n * 2) take-while ({ n } n <= 65536))
  size is widths fold false { found, n } found or (n = width)
  current is (seed >= 0) and (seed < 4294967296)
  valid is reserved fold true { ok, (low, high) } ok and ((low >= 0) and ((low < high) and (high <= blocks)))
  (size and current) and valid
    false then InvalidTree
    true then prepare ((floor, blocks, width, seed), (bytes, reserved))

# A request names the exact block and its logical interval. It does
# not replace the storage owner's independent transfer identity.
ask is fn (
  (floor : Int, blocks : Int, width : Int, seed : Int),
  (block : Int, depth : Int, low : Int, high : Int)
) -> (Int, Int, Int, Int, Int)
  (block, width, depth, low, high)

next-node is fn (
  (context : (Int, Int, Int, Int), pending : List (Int, Int, Int, Int), used : List (Int, Int), runs : List (Int, Int, Int))
) -> Optional (Int, Int, Int, Int, Int)
  absent : Optional (Int, Int, Int, Int, Int) is None
  pending
    Empty then absent
    Entry (child, rest) then Some (ask (context, child))

pub tree-request is fn (tree : Tree) -> Optional (Int, Int, Int, Int, Int)
  absent : Optional (Int, Int, Int, Int, Int) is None
  tree
    InvalidTree then absent
    Walking fields then next-node fields

# The tail follows the declared capacity, even for an underfull node.
value is fn ((total : Int, scale : Int)) -> Int
  total

little is fn ((bytes : List Int, start : Int, width : Int)) -> Int
  field is bytes select-index (start .. (start + width))
  value (field fold (0, 1) { (n, scale), b } (n + (scale * b), scale * 256))

verify is fn ((seed : Int, expected : Int), prefix : List Int) -> List Int
  empty : List Int is Empty
  measured is checksums crc32c crc32c (seed, prefix)
  measured
    None then empty
    Some residue then verified (residue = expected, prefix)

verified is fn (same : Boolean, bytes : List Int) -> List Int
  empty : List Int is Empty
  same
    true then bytes
    false then empty

covered is fn ((width : Int, seed : Int), bytes : List Int) -> List Int
  empty : List Int is Empty
  tail is 12 + (12 * (little (bytes, 4, 2)))
  (tail >= 24) and ((tail + 4) <= width)
    false then empty
    true then verify ((seed, little (bytes, tail, 4)), bytes select-index (0 .. tail))

checked is fn ((width : Int, seed : Int), bytes : List Int) -> List Int
  empty : List Int is Empty
  octets is bytes fold true { ok, b } ok and ((b >= 0) and (b < 256))
  ((entry-count bytes) = width) and octets
    false then empty
    true then covered ((width, seed), bytes)

append-leaf is fn (
  (context : (Int, Int, Int, Int), rest : List (Int, Int, Int, Int), runs : List (Int, Int, Int)),
  (more : List (Int, Int, Int), used : List (Int, Int))
) -> Tree
  combined is more fold runs { prior, run } prior append run
  Walking (context, rest, used, combined)

prepend-children is fn (
  (context : (Int, Int, Int, Int), rest : List (Int, Int, Int, Int), runs : List (Int, Int, Int)),
  (children : List (Int, Int, Int, Int), used : List (Int, Int))
) -> Tree
  pending is rest fold children { prior, child } prior append child
  Walking (context, pending, used, runs)

consume-leaf is fn (
  (bounds : (Int, Int, Int, Int), bytes : List Int, used : List (Int, Int)),
  next : ((Int, Int, Int, Int), List (Int, Int, Int, Int), List (Int, Int, Int))
) -> Tree
  filesystems ext4-extents external-leaf (bounds, (bytes, used))
    InvalidLeaf then InvalidTree
    LeafRuns fields then append-leaf (next, fields)

consume-index is fn (
  (bounds : (Int, Int, Int, Int, Int), bytes : List Int, used : List (Int, Int)),
  next : ((Int, Int, Int, Int), List (Int, Int, Int, Int), List (Int, Int, Int))
) -> Tree
  filesystems ext4-extents external-index (bounds, (bytes, used))
    None then InvalidTree
    Some fields then prepend-children (next, fields)

dispatch is fn (
  (floor : Int, blocks : Int, depth : Int, low : Int, high : Int),
  (bytes : List Int, used : List (Int, Int), next : ((Int, Int, Int, Int), List (Int, Int, Int, Int), List (Int, Int, Int)))
) -> Tree
  depth = 0
    true then consume-leaf (((floor, blocks, low, high), bytes, used), next)
    false then consume-index (((floor, blocks, depth, low, high), bytes, used), next)

node-facts is fn (
  (floor : Int, blocks : Int, width : Int, seed : Int),
  (block : Int, depth : Int, low : Int, high : Int)
) -> (Int, Int, Int, Int, Int)
  (floor, blocks, depth, low, high)

check-block is fn (
  (floor : Int, blocks : Int, width : Int, seed : Int), bytes : List Int
) -> List Int
  checked ((width, seed), bytes)

consume is fn (
  (context : (Int, Int, Int, Int), rest : List (Int, Int, Int, Int), used : List (Int, Int), runs : List (Int, Int, Int)),
  (child : (Int, Int, Int, Int), data : List Int)
) -> Tree
  bytes is check-block (context, data)
  empty? bytes
    true then InvalidTree
    false then dispatch (node-facts (context, child), (bytes, used, (context, rest, runs)))

accept is fn (
  (context : (Int, Int, Int, Int), pending : List (Int, Int, Int, Int), used : List (Int, Int), runs : List (Int, Int, Int)),
  data : List Int
) -> Tree
  pending
    Empty then InvalidTree
    Entry (child, rest) then consume ((context, rest, used, runs), (child, data))

take-node is fn (tree : Tree, data : List Int) -> Tree
  tree
    InvalidTree then InvalidTree
    Walking fields then accept (fields, data)

match-reply is fn (
  (tree : Tree, expected : (Int, Int, Int, Int, Int)), (received : (Int, Int, Int, Int, Int), data : List Int)
) -> Tree
  expected = received
    false then InvalidTree
    true then take-node (tree, data)

reply is fn (
  tree : Tree, answer : ((Int, Int, Int, Int, Int), List Int)
) -> Tree
  tree-request tree
    None then InvalidTree
    Some expected then match-reply ((tree, expected), answer)

pub tree-advance is fn (
  tree : Tree, answer : Optional ((Int, Int, Int, Int, Int), List Int)
) -> Tree
  answer
    None then InvalidTree
    Some fields then reply (tree, fields)

# TK-DEC-671. Only the file owner retains this continuation. It
# supplies the observed block and width from the matched transfer.
# No part of this pure transition authorizes filesystem access.
observed-child is fn (
  (block : Int, width : Int, depth : Int, low : Int, high : Int),
  (physical : Int, bytes : List Int)
) -> ((Int, Int, Int, Int, Int), List Int)
  ((physical, entry-count bytes, depth, low, high), bytes)

pub tree-resume is fn (
  fields : ((Int, Int, Int, Int), List (Int, Int, Int, Int), List (Int, Int), List (Int, Int, Int)),
  observation : (Int, List Int)
) -> Tree
  next-node fields
    None then InvalidTree
    Some expected then match-reply ((Walking fields, expected), observed-child (expected, observation))

finished-runs is fn (
  (context : (Int, Int, Int, Int), pending : List (Int, Int, Int, Int), used : List (Int, Int), runs : List (Int, Int, Int))
) -> Optional List (Int, Int, Int)
  absent : Optional List (Int, Int, Int) is None
  empty? pending
    false then absent
    true then Some runs

pub tree-runs is fn (tree : Tree) -> Optional List (Int, Int, Int)
  absent : Optional List (Int, Int, Int) is None
  tree
    InvalidTree then absent
    Walking fields then finished-runs fields

finished-ranges is fn (
  (context : (Int, Int, Int, Int), pending : List (Int, Int, Int, Int), used : List (Int, Int), runs : List (Int, Int, Int))
) -> Optional List (Int, Int)
  absent : Optional List (Int, Int) is None
  empty? pending
    false then absent
    true then Some used

pub tree-ranges is fn (tree : Tree) -> Optional List (Int, Int)
  absent : Optional List (Int, Int) is None
  tree
    InvalidTree then absent
    Walking fields then finished-ranges fields

use language (version is v0.1)

# TK-LINUX-FIRMWARE-DIRECTORY-001. Match entries in one retained tree.
# Each remaining VFS row is (key offset, name, inode, cookie).
FirmwareBinding is Union
  Matching : (List (Int, List Int, Int, Int), List (Int, Int, Int, List Int))
  Mismatch

firmware-kind is fn (length : Optional Int) -> Int
  length
    None then 4
    Some count then 8

literal-dot is fn (parent : Boolean) -> List Int
  empty : List Int is Empty
  dot is empty append 46
  parent
    true then dot append 46
    false then dot

# Only the first two names can share an inode when the namespace
# parent is the directory itself. A cookie must resume unambiguously.
distinct-object? is fn ((inode : Int, cookie : Int, name : List Int), (previous : Int, resume : Int, kind : Int, key : List Int)) -> Boolean
  dots is (key = (literal-dot false)) and (name = (literal-dot true))
  different is (not (key = name)) and (not (resume = cookie))
  different and (dots or (not (previous = inode)))

match-object is fn ((rows : List (Int, Int, Int, List Int), rest : List (Int, List Int, Int, Int), target : Int, name : List Int, kind : Int), (id : Int, key : List Int, inode : Int, cookie : Int)) -> FirmwareBinding
  same is (target = id) and (name = key)
  unique is rows fold true { ok, previous } ok and (distinct-object? ((inode, cookie, name), previous))
  (same and (inode > 0)) and unique
    true then Matching (rest, rows append (inode, cookie, kind, name))
    false then Mismatch

take-object is fn ((remaining : List (Int, List Int, Int, Int), rows : List (Int, Int, Int, List Int)), (target : Int, name : List Int, length : Optional Int)) -> FirmwareBinding
  remaining
    Empty then Mismatch
    Entry (item, rest) then match-object ((rows, rest, target, name, firmware-kind length), item)

bind-object is fn (state : FirmwareBinding, entry : (Int, List Int, Optional Int)) -> FirmwareBinding
  state
    Matching data then take-object (data, entry)
    Mismatch then Mismatch

finish-objects is fn (remaining : List (Int, List Int, Int, Int), rows : List (Int, Int, Int, List Int)) -> Optional List (Int, Int, Int, List Int)
  absent : Optional List (Int, Int, Int, List Int) is None
  empty? remaining
    true then Some rows
    false then absent

bind-listing is fn ((owner : Int, entries : List (Int, List Int, Optional Int), identities : List (Int, List Int, Int, Int))) -> Optional List (Int, Int, Int, List Int)
  absent : Optional List (Int, Int, Int, List Int) is None
  directory : Optional Int is None
  empty : List (Int, Int, Int, List Int) is Empty
  parent is entries prepend (owner, literal-dot true, directory)
  all is parent prepend (owner, literal-dot false, directory)
  result is all fold (Matching (identities, empty)) { state, entry } bind-object (state, entry)
  result
    Mismatch then absent
    Matching data then finish-objects data

pub firmware-dirents is fn ((owner : Int, entries : List (Int, List Int, Optional Int)), (expected : Int, identities : List (Int, List Int, Int, Int))) -> Optional List (Int, Int, Int, List Int)
  absent : Optional List (Int, Int, Int, List Int) is None
  (owner >= 0) and (owner = expected)
    true then bind-listing (owner, entries, identities)
    false then absent

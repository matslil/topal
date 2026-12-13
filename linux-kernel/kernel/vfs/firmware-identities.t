use language (version is v0.1)

# TK-VFS-FIRMWARE-IDENTITY-001. A retained index has a namespace parent,
# directories (id, parent, name, inode) and files (owner, key, inode, bytes).
pub FirmwareIndex is Union
  Indexed : (Int, List (Int, Int, List Int, Int), List (Int, List Int, Int, List Int))
  NoIndex

number-objects is fn ((nodes : List (Int, Int, List Int), properties : List (Int, List Int, List Int)), (base : Int, parent : Int)) -> FirmwareIndex
  directories : List (Int, Int, List Int, Int) is Empty
  files : List (Int, List Int, Int, List Int) is Empty
  dirs is nodes fold directories { rows, (id, p, name) } rows append (id, p, name, base + (entry-count rows))
  start is base + (entry-count dirs)
  props is properties fold files { rows, (owner, key, data) } rows append (owner, key, start + (entry-count rows), data)
  Indexed (parent, dirs, props)

index-snapshot is fn ((cpu : Int, ranges : List (Int, Int), nodes : List (Int, Int, List Int), properties : List (Int, List Int, List Int)), (base : Int, limit : Int, parent : Int)) -> FirmwareIndex
  end is (base + (entry-count nodes)) + (entry-count properties)
  fits is ((base > 0) and (not (empty? nodes))) and (end <= limit)
  parent-valid is (parent <= base) or (parent >= limit)
  fits and ((parent > 0) and parent-valid)
    true then number-objects ((nodes, properties), (base, parent))
    false then NoIndex

# Only use with validated decoder output and a reservation held by the VFS.
pub firmware-identities is fn (tree : Optional (Int, List (Int, Int), List (Int, Int, List Int), List (Int, List Int, List Int)), reservation : (Int, Int, Int)) -> FirmwareIndex
  tree
    None then NoIndex
    Some data then index-snapshot (data, reservation)

file-number is fn ((owner : Int, key : List Int, inode : Int, data : List Int)) -> Optional Int
  Some inode

find-file is fn ((parent : Int, dirs : List (Int, Int, List Int, Int), files : List (Int, List Int, Int, List Int)), (owner : Int, key : List Int)) -> Optional Int
  absent : Optional Int is None
  matches is files select { (id, name, inode, data) } (owner = id) and (key = name)
  first matches
    None then absent
    Some row then file-number row

pub property-inode is fn (index : FirmwareIndex, key : (Int, List Int)) -> Optional Int
  absent : Optional Int is None
  index
    NoIndex then absent
    Indexed data then find-file (data, key)

find-directory is fn (dirs : List (Int, Int, List Int, Int), owner : Int) -> Optional (Int, Int, List Int, Int)
  matches is dirs select { (id, p, name, inode) } id = owner
  first matches

directory-number is fn ((id : Int, parent : Int, name : List Int, inode : Int)) -> Int
  inode

# Zero is outside every reservation. Only the root has parent offset -1.
parent-number is fn (dirs : List (Int, Int, List Int, Int), (parent : Int, external : Int)) -> Int
  find-directory (dirs, parent)
    Some data then directory-number data
    None then external-parent (parent, external)

external-parent is fn (parent : Int, external : Int) -> Int
  parent = -1
    true then external
    false then 0

add-identity is fn (rows : List (Int, List Int, Int, Int), (visible : Boolean, id : Int, name : List Int, inode : Int)) -> List (Int, List Int, Int, Int)
  visible
    true then rows append (id, name, inode, (entry-count rows) + 1)
    false then rows

listing-identities is fn ((external : Int, dirs : List (Int, Int, List Int, Int), files : List (Int, List Int, Int, List Int)), owner : Int) -> Optional List (Int, List Int, Int, Int)
  absent : Optional List (Int, List Int, Int, Int) is None
  find-directory (dirs, owner)
    None then absent
    Some row then include-parent (row, (external, dirs, files))

include-parent is fn ((owner : Int, p : Int, name : List Int, inode : Int), (external : Int, dirs : List (Int, Int, List Int, Int), files : List (Int, List Int, Int, List Int))) -> Optional List (Int, List Int, Int, Int)
  absent : Optional List (Int, List Int, Int, Int) is None
  parent is parent-number (dirs, (p, external))
  parent > 0
    true then visible-identities ((owner, inode, parent), (dirs, files))
    false then absent

visible-identities is fn ((owner : Int, inode : Int, parent : Int), (dirs : List (Int, Int, List Int, Int), files : List (Int, List Int, Int, List Int))) -> Optional List (Int, List Int, Int, Int)
  empty : List Int is Empty
  dot is empty append 46
  none : List (Int, List Int, Int, Int) is Empty
  here is none append (owner, dot, inode, 1)
  both is here append (owner, dot append 46, parent, 2)
  props is files fold both { rows, (id, key, number, data) } add-identity (rows, (id = owner, id, key, number))
  all is dirs fold props { rows, (id, p, name, number) } add-identity (rows, (p = owner, id, name, number))
  Some all

pub directory-identities is fn (index : FirmwareIndex, owner : Int) -> Optional List (Int, List Int, Int, Int)
  absent : Optional List (Int, List Int, Int, Int) is None
  index
    NoIndex then absent
    Indexed data then listing-identities (data, owner)

# TK-VFS-FIRMWARE-NAMESPACE-001. A subtree is a candidate for the VFS
# validator. Only the name of its otherwise unnamed root is supplied.
visible-name is fn ((parent : Int, name : List Int, mount-name : List Int)) -> List Int
  parent = -1
    true then mount-name
    false then name

add-directory is fn ((rows : List (Int, Int, List Int, Boolean, Boolean, Int, Int), external : Int, dirs : List (Int, Int, List Int, Int), files : List (Int, List Int, Int, List Int), mount-name : List Int, directory-mode : Int, file-mode : Int), (id : Int, parent : Int, name : List Int, inode : Int)) -> List (Int, Int, List Int, Boolean, Boolean, Int, Int)
  above is parent-number (dirs, (parent, external))
  key is visible-name (parent, name, mount-name)
  directory is rows append (inode, above, key, true, false, 0, directory-mode)
  properties is files select { (owner, label, number, data) } owner = id
  properties fold directory { result, (owner, label, number, data) } result append (number, inode, label, false, false, entry-count data, file-mode)

subtree is fn ((external : Int, dirs : List (Int, Int, List Int, Int), files : List (Int, List Int, Int, List Int)), (mount-name : List Int, directory-mode : Int, file-mode : Int)) -> Optional (Int, List (Int, Int, List Int, Boolean, Boolean, Int, Int))
  empty : List (Int, Int, List Int, Boolean, Boolean, Int, Int) is Empty
  rows is dirs fold empty { result, dir } add-directory ((result, external, dirs, files, mount-name, directory-mode, file-mode), dir)
  Some (external, rows)

pub firmware-subtree is fn (index : FirmwareIndex, view : (List Int, Int, Int)) -> Optional (Int, List (Int, Int, List Int, Boolean, Boolean, Int, Int))
  absent : Optional (Int, List (Int, Int, List Int, Boolean, Boolean, Int, Int)) is None
  index
    NoIndex then absent
    Indexed data then subtree (data, view)

property-data is fn ((owner : Int, name : List Int, inode : Int, bytes : List Int), size : Int) -> Optional (Int, List Int)
  absent : Optional (Int, List Int) is None
  size = (entry-count bytes)
    true then Some (inode, bytes)
    false then absent

observed-file is fn ((external : Int, dirs : List (Int, Int, List Int, Int), files : List (Int, List Int, Int, List Int)), (inode : Int, directory : Boolean, size : Int, mode : Int, links : Int)) -> Optional (Int, List Int)
  absent : Optional (Int, List Int) is None
  matches is files select { (owner, name, number, bytes) } ((number = inode) and (not directory)) and (links = 1)
  first matches
    Some row then property-data (row, size)
    None then absent

property-for is fn (index : FirmwareIndex, facts : (Int, Boolean, Int, Int, Int)) -> Optional (Int, List Int)
  absent : Optional (Int, List Int) is None
  index
    NoIndex then absent
    Indexed data then observed-file (data, facts)

# The owner supplies authorized metadata from this exact retained view.
pub indexed-member is fn (index : FirmwareIndex, metadata : Optional (Int, Boolean, Int, Int, Int)) -> Optional (Int, List Int)
  absent : Optional (Int, List Int) is None
  metadata
    None then absent
    Some facts then property-for (index, facts)

# The direct property reader and the file owner use the same validated row.
member-data is fn ((inode : Int, bytes : List Int)) -> Optional List Int
  Some bytes

pub indexed-property is fn (index : FirmwareIndex, metadata : Optional (Int, Boolean, Int, Int, Int)) -> Optional List Int
  absent : Optional List Int is None
  indexed-member (index, metadata)
    None then absent
    Some member then member-data member

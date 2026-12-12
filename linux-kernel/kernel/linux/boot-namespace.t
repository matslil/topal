use language (version is v0.1)

# TK-LINUX-BOOT-NAMESPACE-001. Only this binding declares the starting
# names. The backing owner supplies the complete immutable member size.
pub boot-objects is fn (member-size : Int, temporary : Boolean) -> List (Int, Int, List Int, Boolean, Boolean, Int, Int)
  empty : List Int is Empty
  bin : List Int is Entry (98, Entry (105, Entry (110, Empty)))
  busybox : List Int is Entry (98, Entry (117, Entry (115, Entry (121, Entry (98, Entry (111, Entry (120, Empty)))))))
  tmp : List Int is Entry (116, Entry (109, Entry (112, Empty)))
  none : List (Int, Int, List Int, Boolean, Boolean, Int, Int) is Empty
  root-row is none append (3, 3, empty, true, false, 0, 493)
  directories is root-row append (4, 3, bin, true, false, 0, 493)
  archive is directories append (5, 4, busybox, false, false, member-size, 493)
  temporary
    true then archive append (6, 3, tmp, true, true, 0, 1023)
    false then archive

# Local objects in this boot view belong to root on device 1.
mode-bits is fn (directory : Boolean, permissions : Int) -> Int
  directory
    true then 16384 + permissions
    false then 32768 + permissions

local-metadata is fn ((inode : Int, directory : Boolean, size : Int, permissions : Int, links : Int)) -> Optional (Int, Int, Int, Int, Int, Int, Int)
  Some (1, inode, mode-bits (directory, permissions), links, 0, 0, size)

pub boot-metadata is fn (facts : Optional (Int, Boolean, Int, Int, Int)) -> Optional (Int, Int, Int, Int, Int, Int, Int)
  absent : Optional (Int, Int, Int, Int, Int, Int, Int) is None
  facts
    None then absent
    Some data then local-metadata data

file-kind is fn (directory : Boolean) -> Int
  directory
    true then 4
    false then 8

boot-rows is fn ((owner : Int, parent : Int, entries : List (Int, Boolean, List Int))) -> Optional List (Int, Int, Int, List Int)
  empty : List (Int, Int, Int, List Int) is Empty
  dot : List Int is Entry (46, Empty)
  here is empty append (owner, 1, 4, dot)
  both is here append (parent, 2, 4, dot append 46)
  all is entries fold both { rows, (inode, directory, name) } rows append (inode, (entry-count rows) + 1, file-kind directory, name)
  Some all

pub boot-dirents is fn (children : Optional (Int, Int, List (Int, Boolean, List Int))) -> Optional List (Int, Int, Int, List Int)
  absent : Optional List (Int, Int, Int, List Int) is None
  children
    None then absent
    Some data then boot-rows data

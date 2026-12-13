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

# TK-VFS-FIRMWARE-NAMESPACE-001. Convert only this module's ASCII labels.
system-label is fn (text : String) -> List Int
  empty : List Int is Empty
  (unicode-scalar-characters text) fold empty { result, c } result append (unicode-scalar-value c)

pub system-tree-view is fn (directory-mode : Int, file-mode : Int) -> (List Int, Int, Int)
  (system-label "base", directory-mode, file-mode)

# TK-LINUX-DEVICE-TREE-LINK-001. The mount and the publication of
# an entry within the mount are independent observations.
pub boot-with-procfs is fn (boot : List (Int, Int, List Int, Boolean, Boolean, Int, Int), owner : Int) -> List (Int, Int, List Int, Boolean, Boolean, Int, Int)
  boot append (owner, 3, system-label "proc", true, true, 0, 365)

proc-link-name is fn () -> List Int
  system-label "device-tree"

proc-link-text is fn () -> List Int
  system-label "/sys/firmware/devicetree/base"

pub boot-device-tree-link is fn (owner : Int, published-root : Optional Int) -> Optional (Int, List Int, List Int, Int, List Int)
  absent : Optional (Int, List Int, List Int, Int, List Int) is None
  published-root
    None then absent
    Some root-id then Some (owner, system-label "/proc", proc-link-name (), root-id, proc-link-text ())

pub boot-link-budget is fn () -> Int
  40

pub boot-link-options is fn (follow-final : Boolean) -> (Boolean, Int)
  (follow-final, boot-link-budget ())

# TK-LINUX-BOOT-FDT-001. A flat boot image can exist without any
# devicetree directory. Use the same read-only ancestors in both views.
pub boot-with-sysfs is fn ((boot : List (Int, Int, List Int, Boolean, Boolean, Int, Int), sys : Int, firmware : Int)) -> List (Int, Int, List Int, Boolean, Boolean, Int, Int)
  system is boot append (sys, 3, system-label "sys", true, false, 0, 365)
  system append (firmware, sys, system-label "firmware", true, false, 0, 365)

# The firmware index supplies the last parent's identity.
# The VFS must validate the entire result.
join-system-tree is fn ((boot : List (Int, Int, List Int, Boolean, Boolean, Int, Int), sys : Int, firmware : Int), (parent : Int, rows : List (Int, Int, List Int, Boolean, Boolean, Int, Int))) -> Optional List (Int, Int, List Int, Boolean, Boolean, Int, Int)
  absent : Optional List (Int, Int, List Int, Boolean, Boolean, Int, Int) is None
  devices is boot-with-sysfs (boot, sys, firmware)
  prefix is devices append (parent, firmware, system-label "devicetree", true, false, 0, 365)
  empty? rows
    true then absent
    false then Some (rows fold prefix { result, row } result append row)

pub boot-with-firmware is fn (prefix : (List (Int, Int, List Int, Boolean, Boolean, Int, Int), Int, Int), subtree : Optional (Int, List (Int, Int, List Int, Boolean, Boolean, Int, Int))) -> Optional List (Int, Int, List Int, Boolean, Boolean, Int, Int)
  absent : Optional List (Int, Int, List Int, Boolean, Boolean, Int, Int) is None
  subtree
    None then absent
    Some data then join-system-tree (prefix, data)

# Attach under the two reserved directories only. The namespace owner
# must reject collisions in the complete candidate before publication.
join-fdt is fn (
  (rows : List (Int, Int, List Int, Boolean, Boolean, Int, Int), sys : Int, firmware : Int),
  (id : Int, size : Int)
) -> Optional List (Int, Int, List Int, Boolean, Boolean, Int, Int)
  absent : Optional List (Int, Int, List Int, Boolean, Boolean, Int, Int) is None
  system is (sys, 3, system-label "sys", true, false, 0, 365)
  parent is (firmware, sys, system-label "firmware", true, false, 0, 365)
  has-system is rows fold false { found, row } found or (row = system)
  has-parent is rows fold false { found, row } found or (row = parent)
  (has-system and has-parent) and ((id > 0) and (size > 0))
    false then absent
    true then Some (rows append (id, firmware, system-label "fdt", false, false, size, 256))

pub boot-with-fdt is fn (
  candidate : Optional List (Int, Int, List Int, Boolean, Boolean, Int, Int),
  (sys : Int, firmware : Int, file : Optional (Int, Int))
) -> Optional List (Int, Int, List Int, Boolean, Boolean, Int, Int)
  file
    None then candidate
    Some data then attach-fdt (candidate, (sys, firmware, data))

attach-fdt is fn (
  candidate : Optional List (Int, Int, List Int, Boolean, Boolean, Int, Int),
  (sys : Int, firmware : Int, file : (Int, Int))
) -> Optional List (Int, Int, List Int, Boolean, Boolean, Int, Int)
  candidate
    None then candidate
    Some rows then join-fdt ((rows, sys, firmware), file)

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

# TK-LINUX-BOOT-STAT-001. Count allocated 512-byte units only for
# this dense immutable boot profile. A sparse owner supplies its own.
units is fn (whole : Int, remainder : Int) -> Int
  whole

boot-storage is fn ((device : Int, inode : Int, mode : Int, links : Int, uid : Int, gid : Int, size : Int), preferred : Int) -> Optional (Int, Int, Int, Int, Int, Int, Int, Int, Int)
  absent : Optional (Int, Int, Int, Int, Int, Int, Int, Int, Int) is None
  blocks is units ((size + 511) /% 512)
  (size >= 0) and (preferred > 0)
    true then Some (device, inode, mode, links, uid, gid, size, preferred, blocks)
    false then absent

pub boot-stat is fn (facts : Optional (Int, Boolean, Int, Int, Int), preferred : Int) -> Optional (Int, Int, Int, Int, Int, Int, Int, Int, Int)
  absent : Optional (Int, Int, Int, Int, Int, Int, Int, Int, Int) is None
  boot-metadata facts
    None then absent
    Some fields then boot-storage (fields, preferred)

# TK-LINUX-MOUNT-STAT-001. A positive owner reply binds the selected
# facts, filesystem attributes and all three times in one observation.
# Keep the six time fields in access, modification, change order.
mounted-fields is fn ((mode : Int, count : Int, size : Int, times : (Int, Int, Int, Int, Int, Int)), (device : Int, inode : Int, uid : Int, gid : Int, preferred : Int, blocks : Int)) -> Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int))
  absent : Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int)) is None
  valid is (inode > 0) and ((count > 0) and (size >= 0))
  valid and ((preferred > 0) and (blocks >= 0))
    true then Some ((device, inode, mode, count, uid, gid, size, preferred, blocks), times)
    false then absent

proc-stat-match is fn ((parent : Int, key : List Int, text : List Int), (claim : (Int, List Int, List Int), allowed : Boolean, fields : (Int, Int, Int, Int, Int, Int), times : (Int, Int, Int, Int, Int, Int))) -> Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int))
  absent : Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int)) is None
  matches is (parent > 0) and (claim = (parent, key, text))
  published is (key = (proc-link-name ())) and (text = (proc-link-text ()))
  # S_IFLNK and 0777. The stored text excludes the terminator.
  allowed and (matches and published)
    true then mounted-fields ((41471, 1, entry-count text, times), fields)
    false then absent

pub boot-proc-stat is fn (selected : Optional (Int, List Int, List Int), report : Optional ((Int, List Int, List Int), Boolean, (Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int))) -> Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int))
  absent : Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int)) is None
  selected
    None then absent
    Some link then proc-stat-owner (link, report)

proc-stat-owner is fn (link : (Int, List Int, List Int), report : Optional ((Int, List Int, List Int), Boolean, (Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int))) -> Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int))
  absent : Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int)) is None
  report
    None then absent
    Some reply then proc-stat-match (link, reply)

reported-inode is fn ((device : Int, inode : Int, uid : Int, gid : Int, preferred : Int, blocks : Int)) -> Int
  inode

sysfs-stat-match is fn ((id : Int, directory : Boolean, size : Int, permissions : Int, count : Int), (claim : (Int, Boolean, Int, Int, Int), allowed : Boolean, fields : (Int, Int, Int, Int, Int, Int), times : (Int, Int, Int, Int, Int, Int))) -> Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int))
  absent : Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int)) is None
  matches is (id = (reported-inode fields)) and (claim = (id, directory, size, permissions, count))
  mode-ok is (permissions >= 0) and (permissions < 4096)
  kind-ok is (directory and ((size = 0) and (count >= 2))) or ((not directory) and (count = 1))
  (allowed and matches) and (mode-ok and kind-ok)
    true then mounted-fields ((mode-bits (directory, permissions), count, size, times), fields)
    false then absent

sysfs-stat-owner is fn (row : (Int, Boolean, Int, Int, Int), report : Optional ((Int, Boolean, Int, Int, Int), Boolean, (Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int))) -> Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int))
  absent : Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int)) is None
  report
    None then absent
    Some reply then sysfs-stat-match (row, reply)

pub boot-sysfs-stat is fn (selected : Optional (Int, Boolean, Int, Int, Int), report : Optional ((Int, Boolean, Int, Int, Int), Boolean, (Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int))) -> Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int))
  absent : Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int)) is None
  selected
    None then absent
    Some row then sysfs-stat-owner (row, report)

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

# TK-LINUX-BOOT-CWD-001. Linux puts the directory's own entry first.
dot-object is fn ((inode : Int, cookie : Int, kind : Int, name : List Int)) -> Optional Int
  missing : Optional Int is None
  dot : List Int is Entry (46, Empty)
  ((inode > 0) and (cookie = 1)) and ((kind = 4) and (name = dot))
    true then Some inode
    false then missing

first-object is fn (rows : List (Int, Int, Int, List Int)) -> Optional Int
  missing : Optional Int is None
  first rows
    None then missing
    Some row then dot-object row

# Accept only the directory owner's checked listing for this reference.
pub boot-directory-object is fn (observed : Optional List (Int, Int, Int, List Int)) -> Optional Int
  missing : Optional Int is None
  observed
    None then missing
    Some rows then first-object rows

# The VFS supplies the absolute name without NUL.
pub CwdReply is Union
  CurrentName : (Int, List Int)
  NameTooLarge
  NameRefused
  NameUnavailable

received-name? is fn (length : Int, confirmation : Optional Int) -> Boolean
  confirmation
    None then false
    Some count then count = length

delivered-name is fn (name : List Int, confirmation : Optional Int) -> CwdReply
  length is entry-count name
  received-name? (length, confirmation)
    true then CurrentName (length, name)
    false then NameRefused

# TK-LINUX-CWD-DELIVERY-001. Count the terminator in the exact sum.
pub boot-cwd-fits? is fn ((length : Int, size : Int)) -> Boolean
  (length + 1) <= size

checked-name is fn (path : List Int, (capacity : Int, confirmation : Optional Int)) -> CwdReply
  boot-cwd-fits? (entry-count path, capacity)
    false then NameTooLarge
    true then delivered-name (path append 0, confirmation)

pub boot-getcwd is fn (path : Optional List Int, transfer : (Int, Optional Int)) -> CwdReply
  path
    None then NameUnavailable
    Some bytes then checked-name (bytes, transfer)

# TK-VFS-CWD-CALL-001. A known permission denial in the boot profile.
pub boot-cwd-denied is fn () -> Int
  -13

# Accept only rows checked together with the live directory reference.
cwd-identity is fn ((owner : Int, serial : Int, rows : List (Int, Int, Int, List Int))) -> Optional (Int, Int, Int)
  absent : Optional (Int, Int, Int) is None
  first-object rows
    None then absent
    Some id then Some (owner, serial, id)

pub boot-cwd-identity is fn (observed : Optional (Int, Int, List (Int, Int, Int, List Int))) -> Optional (Int, Int, Int)
  absent : Optional (Int, Int, Int) is None
  observed
    None then absent
    Some data then cwd-identity data

# TK-LINUX-CWD-DELIVERY-001. Select the requested name before asking
# the delivery owner about writable capacity. Both counts are decoded.
pub CwdNamePlan is Union
  NameFailure : Int
  NamePending : List Int
  NameUnknown

pub CwdOffer is Union
  CwdError : Int
  CwdBytes : List Int
  CwdUnconfirmed

cwd-size-check is fn (length : Int, size : Int) -> Optional Int
  absent : Optional Int is None
  boot-cwd-fits? (length, size)
    true then absent
    false then Some -34

pub boot-cwd-size-error is fn (length : Int, size : Int) -> Optional Int
  boot-cwd-fits? (length, 4096)
    false then Some -36
    true then cwd-size-check (length, size)

requested-name is fn (path : List Int, size : Int) -> CwdNamePlan
  boot-cwd-size-error (entry-count path, size)
    Some code then NameFailure code
    None then NamePending (path append 0)

select-name is fn (path : List Int, size : Optional Int) -> CwdNamePlan
  size
    None then NameUnknown
    Some count then requested-name (path, count)

# Only a derived absolute cwd name enters here.
pub boot-cwd-plan is fn (path : Optional List Int, size : Optional Int) -> CwdNamePlan
  path
    None then NameUnknown
    Some bytes then select-name (bytes, size)

cwd-length is fn (bytes : List Int) -> Optional Int
  length : Int is entry-count bytes
  Some length

pub boot-cwd-required is fn (plan : CwdNamePlan) -> Optional Int
  absent : Optional Int is None
  plan
    NamePending bytes then cwd-length bytes
    otherwise absent

checked-writable is fn (bytes : List Int, capacity : Int) -> CwdOffer
  capacity < (entry-count bytes)
    true then CwdError -14
    false then CwdBytes bytes

writable-name is fn (bytes : List Int, available : Optional Int) -> CwdOffer
  available
    None then CwdUnconfirmed
    Some capacity then checked-writable (bytes, capacity)

pub boot-cwd-offer is fn (plan : CwdNamePlan, available : Optional Int) -> CwdOffer
  plan
    NameFailure code then CwdError code
    NamePending bytes then writable-name (bytes, available)
    NameUnknown then CwdUnconfirmed

pub boot-cwd-transfer is fn (offer : CwdOffer) -> Optional List Int
  absent : Optional List Int is None
  offer
    CwdBytes bytes then Some bytes
    otherwise absent

cwd-failed is fn (offer : CwdOffer) -> Optional Int
  absent : Optional Int is None
  offer
    CwdError code then Some code
    otherwise absent

cwd-copied is fn (expected : List Int, copied : List Int) -> Optional Int
  absent : Optional Int is None
  expected = copied
    true then cwd-length expected
    false then absent

cwd-delivered is fn (offer : CwdOffer, copied : List Int) -> Optional Int
  absent : Optional Int is None
  offer
    CwdBytes expected then cwd-copied (expected, copied)
    otherwise absent

pub boot-cwd-result is fn (offer : CwdOffer, receipt : Optional List Int) -> Optional Int
  receipt
    None then cwd-failed offer
    Some copied then cwd-delivered (offer, copied)

use language (version is v0.1)

# TK-LINUX-BOOT-NAMESPACE-001. Only this binding declares the starting
# names. The backing owner supplies the complete immutable member size.
bin-name is fn () -> List Int
  system-label "bin"

member-name is fn () -> List Int
  system-label "busybox"

# TK-LINUX-EXEC-NAME-001. Derive the admitted spelling from the same
# components used for lookup. The limit includes the terminator.
pub boot-exec-name is fn () -> (List Int, Int)
  slash is system-label "/"
  absolute is (slash concat (bin-name ())) concat (slash concat (member-name ()))
  (absolute, 256)

pub boot-objects is fn (member-size : Int, temporary : Boolean) -> List (Int, Int, List Int, Boolean, Boolean, Int, Int)
  empty : List Int is Empty
  bin is bin-name ()
  busybox is member-name ()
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

pub boot-proc-path is fn () -> List Int
  system-label "/proc"

pub boot-device-tree-link is fn (owner : Int, published-root : Optional Int) -> Optional (Int, List Int, List Int, Int, List Int)
  absent : Optional (Int, List Int, List Int, Int, List Int) is None
  published-root
    None then absent
    Some root-id then Some (owner, boot-proc-path (), proc-link-name (), root-id, proc-link-text ())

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

# TK-LINUX-PROC-DIRECTORY-001. Rows are in enumeration order. The
# namespace object is independent of every inode visible in this mount.
pub ProcRoot is Union
  NoProcRoot
  ProcRows : (Int, Int, List (Int, Int, Int, List Int), Optional (Int, Int))

proc-order-step is fn ((pending : List Int, order : Int), byte : Int) -> (List Int, Int)
  pending
    Empty then (pending, order)
    Entry (previous, rest) then proc-order-byte ((rest, order), (previous, byte))

proc-order-byte is fn ((rest : List Int, order : Int), (previous : Int, byte : Int)) -> (List Int, Int)
  order = 0
    true then (rest, byte - previous)
    false then (rest, order)

proc-increasing? is fn ((rest : List Int, order : Int)) -> Boolean
  (empty? rest) and (order > 0)

proc-after? is fn (previous : List Int, name : List Int) -> Boolean
  (entry-count previous) = (entry-count name)
    true then proc-increasing? (name fold (previous, 0) { state, b } proc-order-step (state, b))
    false then (entry-count previous) < (entry-count name)

proc-name? is fn (name : List Int) -> Boolean
  valid is name fold true { ok, b } ok and ((b > 0) and ((b < 256) and (not (b = 47))))
  numeric is name fold true { ok, b } ok and ((48 <= b) and (b <= 57))
  dots is (name = (system-label ".")) or (name = (system-label ".."))
  special is (name = (system-label "self")) or (name = (system-label "thread-self"))
  (valid and ((entry-count name) <= 255)) and (not (numeric or (dots or special)))

proc-inode? is fn (used : List Int, inode : Int) -> Boolean
  ((inode > 1) and (inode < 4294967296)) and (not (used contains-entry inode))

# Dot entries have positions 0 and 1. The last registration resumes
# at the first special link, even when the caller's page ends there.
proc-next is fn (index : Int, last : Int) -> Int
  index = last
    true then 256
    false then index + 1

proc-registration is fn ((rows : List (Int, Int, Int, List Int), used : List Int, previous : List Int, valid : Boolean, last : Int, observed : Optional Int), (inode : Int, kind : Int, name : List Int)) -> (List (Int, Int, Int, List Int), List Int, List Int, Boolean, Int, Optional Int)
  permitted is (kind = 4) or ((kind = 8) or (kind = 10))
  link is name = (proc-link-name ())
  accepted is (proc-inode? (used, inode)) and (permitted and ((not link) or (kind = 10)))
  ordered is (proc-after? (previous, name)) and (proc-name? name)
  cookie is proc-next (entry-count rows, last)
  next is rows append (inode, cookie, kind, name)
  checked is valid and (accepted and ordered)
  link
    true then (next, used append inode, name, checked, last, Some inode)
    false then (next, used append inode, name, checked, last, observed)

# TK-LINUX-PROC-PUBLICATION-001. A link has a visible procfs inode
# and a separately verified object at the target of the link.
proc-published? is fn ((inode : Int, target : Int), observed : Optional Int) -> Boolean
  (target > 0) and (observed = (Some inode))

proc-link-valid? is fn (link : Optional (Int, Int), observed : Optional Int) -> Boolean
  absent : Optional Int is None
  link
    None then observed = absent
    Some pair then proc-published? (pair, observed)

proc-digits is fn (pid : Int) -> List Int
  empty : List Int is Empty
  parts is collect (pid iterate ({ i } units (i /% 10)) take-while ({ i } i > 0))
  parts fold empty { result, part } result prepend (48 + (part % 10))

# Keep the last link or process pending until its successor is known.
proc-pending is fn ((previous : Int, inode : Int), next : Int) -> (Int, Int, Int, List Int)
  previous = 0
    true then (inode, 258 + next, 10, system-label "thread-self")
    false then (inode, 258 + next, 4, proc-digits previous)

proc-process is fn ((rows : List (Int, Int, Int, List Int), used : List Int, previous : Int, pending : Int, limit : Int, valid : Boolean), (pid : Int, inode : Int)) -> (List (Int, Int, Int, List Int), List Int, Int, Int, Int, Boolean)
  ordered is (pid > previous) and (pid < limit)
  valid and (ordered and (proc-inode? (used, inode)))
    false then (rows, used, previous, pending, limit, false)
    true then (rows append (proc-pending ((previous, pending), pid)), used append inode, pid, inode, limit, true)

proc-end is fn ((owner : Int, generation : Int, link : Optional (Int, Int)), (rows : List (Int, Int, Int, List Int), used : List Int, previous : Int, pending : Int, limit : Int, valid : Boolean)) -> ProcRoot
  valid
    false then NoProcRoot
    true then ProcRows (owner, generation, rows append (proc-pending ((previous, pending), limit)), link)

proc-groups is fn ((owner : Int, generation : Int, limit : Int, link : Optional (Int, Int), process-link : Int, thread-link : Int, groups : List (Int, Int)), (rows : List (Int, Int, Int, List Int), used : List Int, previous : List Int, valid : Boolean, last : Int, observed : Optional Int)) -> ProcRoot
  prefix is rows append (process-link, 257, 10, system-label "self")
  initial is (prefix, used, 0, thread-link, limit, valid and (proc-link-valid? (link, observed)))
  result is groups fold initial { state, pair } proc-process (state, pair)
  proc-end ((owner, generation, link), result)

proc-prefix is fn ((owner : Int, generation : Int, limit : Int, link : Optional (Int, Int)), (fixed : List (Int, Int, List Int), process-link : Int, thread-link : Int, groups : List (Int, Int))) -> ProcRoot
  empty : List (Int, Int, Int, List Int) is Empty
  none : List Int is Empty
  absent : Optional Int is None
  dot is empty append (1, 1, 4, system-label ".")
  dots is dot append (1, 2, 4, system-label "..")
  seen is none append process-link
  valid is (proc-inode? (none, process-link)) and (proc-inode? (seen, thread-link))
  last : Int is (entry-count fixed) + 1
  initial is (dots, seen append thread-link, none, valid, last, absent)
  result is fixed fold initial { state, row } proc-registration (state, row)
  proc-groups ((owner, generation, limit, link, process-link, thread-link, groups), result)

pub boot-proc-root is fn ((owner : Int, generation : Int, limit : Int, link : Optional (Int, Int)), (fixed : List (Int, Int, List Int), process-link : Int, thread-link : Int, groups : List (Int, Int))) -> ProcRoot
  identity is (owner > 0) and (generation > 0)
  counts is (not (empty? fixed)) and ((entry-count fixed) <= 254)
  identity and (counts and ((limit > 1) and (limit <= 4194304)))
    true then proc-prefix ((owner, generation, limit, link), (fixed, process-link, thread-link, groups))
    false then NoProcRoot

proc-entries is fn ((owner : Int, generation : Int, rows : List (Int, Int, Int, List Int), link : Optional (Int, Int))) -> Optional List (Int, Int, Int, List Int)
  Some rows

pub boot-proc-rows is fn (view : ProcRoot) -> Optional List (Int, Int, Int, List Int)
  absent : Optional List (Int, Int, Int, List Int) is None
  view
    NoProcRoot then absent
    ProcRows data then proc-entries data

# TK-LINUX-PROC-PUBLICATION-001. Use the same retained view for
# mount attachment, VFS link binding and stat of the link itself.
proc-attach is fn ((owner : Int, generation : Int, rows : List (Int, Int, Int, List Int), link : Optional (Int, Int)), (current : Int, candidate : Optional List (Int, Int, List Int, Boolean, Boolean, Int, Int))) -> Optional List (Int, Int, List Int, Boolean, Boolean, Int, Int)
  absent : Optional List (Int, Int, List Int, Boolean, Boolean, Int, Int) is None
  current = generation
    true then proc-append (owner, candidate)
    false then absent

proc-append is fn (owner : Int, candidate : Optional List (Int, Int, List Int, Boolean, Boolean, Int, Int)) -> Optional List (Int, Int, List Int, Boolean, Boolean, Int, Int)
  candidate
    Some rows then Some (boot-with-procfs (rows, owner))
    None then candidate

pub boot-proc-attach is fn (view : ProcRoot, input : (Int, Optional List (Int, Int, List Int, Boolean, Boolean, Int, Int))) -> Optional List (Int, Int, List Int, Boolean, Boolean, Int, Int)
  absent : Optional List (Int, Int, List Int, Boolean, Boolean, Int, Int) is None
  view
    NoProcRoot then absent
    ProcRows data then proc-attach (data, input)

proc-target is fn (owner : Int, (inode : Int, target : Int)) -> Optional (Int, List Int, List Int, Int, List Int)
  boot-device-tree-link (owner, Some target)

proc-binding is fn ((owner : Int, generation : Int, rows : List (Int, Int, Int, List Int), link : Optional (Int, Int))) -> Optional (Int, List Int, List Int, Int, List Int)
  absent : Optional (Int, List Int, List Int, Int, List Int) is None
  link
    None then absent
    Some pair then proc-target (owner, pair)

pub boot-proc-binding is fn (view : ProcRoot) -> Optional (Int, List Int, List Int, Int, List Int)
  absent : Optional (Int, List Int, List Int, Int, List Int) is None
  view
    NoProcRoot then absent
    ProcRows data then proc-binding data

proc-link-fields is fn ((owner : Int, pair : (Int, Int)), (claim : (Int, List Int, List Int), allowed : Boolean, fields : (Int, Int, Int, Int, Int, Int), times : (Int, Int, Int, Int, Int, Int))) -> Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int))
  absent : Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int)) is None
  proc-published? (pair, Some (reported-inode fields))
    true then proc-stat-match ((owner, proc-link-name (), proc-link-text ()), (claim, allowed, fields, times))
    false then absent

proc-link-reply is fn ((owner : Int, link : Optional (Int, Int)), report : ((Int, List Int, List Int), Boolean, (Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int))) -> Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int))
  absent : Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int)) is None
  link
    None then absent
    Some pair then proc-link-fields ((owner, pair), report)

proc-link-selection is fn ((owner : Int, generation : Int, rows : List (Int, Int, Int, List Int), link : Optional (Int, Int)), (current : Int, selected : Optional (Int, List Int, List Int), report : ((Int, List Int, List Int), Boolean, (Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int)))) -> Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int))
  absent : Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int)) is None
  (current = generation) and (proc-link-selected? (owner, selected))
    true then proc-link-reply ((owner, link), report)
    false then absent

proc-link-selected? is fn (owner : Int, selected : Optional (Int, List Int, List Int)) -> Boolean
  selected
    None then false
    Some link then link = (owner, proc-link-name (), proc-link-text ())

proc-link-observation is fn (data : (Int, Int, List (Int, Int, Int, List Int), Optional (Int, Int)), (current : Int, selected : Optional (Int, List Int, List Int), report : Optional ((Int, List Int, List Int), Boolean, (Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int)))) -> Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int))
  absent : Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int)) is None
  report
    None then absent
    Some reply then proc-link-selection (data, (current, selected, reply))

pub boot-proc-link-stat is fn (view : ProcRoot, input : (Int, Optional (Int, List Int, List Int), Optional ((Int, List Int, List Int), Boolean, (Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int)))) -> Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int))
  absent : Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int)) is None
  view
    NoProcRoot then absent
    ProcRows data then proc-link-observation (data, input)

# TK-LINUX-PROC-OPEN-001. A positive reply confirms the exact mount,
# generation, description proposal and access intent for this lookup.
pub ProcOpen is Union
  UnconfirmedProc
  ProcWrite
  ProcRead : (Int, Int, Int, List (Int, Int, Int, List Int))

proc-admit is fn ((owner : Int, generation : Int, id : Int, rows : List (Int, Int, Int, List Int), write : Boolean), (mount : Int, epoch : Int, proposal : Int, intent : Boolean, allowed : Boolean)) -> ProcOpen
  bound is (owner = mount) and (generation = epoch)
  same is (id = proposal) and (write = intent)
  allowed and (bound and same)
    false then UnconfirmedProc
    true then proc-mode ((owner, generation, id, rows), write)

proc-mode is fn (data : (Int, Int, Int, List (Int, Int, Int, List Int)), write : Boolean) -> ProcOpen
  write
    true then ProcWrite
    false then ProcRead data

proc-request is fn ((owner : Int, generation : Int, rows : List (Int, Int, Int, List Int), report : Optional (Int, Int, Int, Boolean, Boolean)), (mount : Int, suffix : Optional List Int, id : Int, write : Boolean, required : Boolean, follow : Boolean, remaining : Int)) -> ProcOpen
  budget is (remaining >= 0) and (remaining <= (boot-link-budget ()))
  here is (mount = owner) and ((id > 0) and budget)
  suffix
    Some bytes then UnconfirmedProc
    None then proc-reply ((owner, generation, id, rows, write), (here, report))

proc-reply is fn (data : (Int, Int, Int, List (Int, Int, Int, List Int), Boolean), (here : Boolean, report : Optional (Int, Int, Int, Boolean, Boolean))) -> ProcOpen
  here
    false then UnconfirmedProc
    true then proc-reported (data, report)

proc-reported is fn (data : (Int, Int, Int, List (Int, Int, Int, List Int), Boolean), report : Optional (Int, Int, Int, Boolean, Boolean)) -> ProcOpen
  report
    None then UnconfirmedProc
    Some reply then proc-admit (data, reply)

proc-delegated is fn ((owner : Int, generation : Int, rows : List (Int, Int, Int, List Int), link : Optional (Int, Int)), (request : Optional (Int, Optional List Int, Int, Boolean, Boolean, Boolean, Int), report : Optional (Int, Int, Int, Boolean, Boolean))) -> ProcOpen
  request
    None then UnconfirmedProc
    Some data then proc-request ((owner, generation, rows, report), data)

pub boot-proc-open is fn (view : ProcRoot, (request : Optional (Int, Optional List Int, Int, Boolean, Boolean, Boolean, Int), report : Optional (Int, Int, Int, Boolean, Boolean))) -> ProcOpen
  view
    NoProcRoot then UnconfirmedProc
    ProcRows data then proc-delegated (data, (request, report))

proc-open-id is fn ((owner : Int, generation : Int, id : Int, rows : List (Int, Int, Int, List Int))) -> Optional Int
  Some id

pub boot-proc-selection is fn (result : ProcOpen) -> Optional Int
  absent : Optional Int is None
  result
    ProcRead data then proc-open-id data
    otherwise absent

proc-read-rows is fn ((owner : Int, generation : Int, id : Int, rows : List (Int, Int, Int, List Int))) -> Optional List (Int, Int, Int, List Int)
  Some rows

pub boot-proc-listing is fn (result : ProcOpen) -> Optional List (Int, Int, Int, List Int)
  absent : Optional List (Int, Int, Int, List Int) is None
  result
    ProcRead data then proc-read-rows data
    otherwise absent

proc-open-error is fn (result : ProcOpen, directory-write : Int) -> Optional Int
  absent : Optional Int is None
  result
    ProcWrite then Some directory-write
    otherwise absent

pub boot-proc-outcome is fn (result : ProcOpen, directory-write : Int) -> Record (copy-error : Optional Int, no-slot : Boolean, lookup-error : Optional Int, selected : Optional Int)
  absent : Optional Int is None
  (copy-error is absent, no-slot is false, lookup-error is proc-open-error (result, directory-write), selected is boot-proc-selection result)

# Match every row from the directory owner, including its non-linear
# cookies. A dot inode alone cannot identify the mounted directory.
proc-check-row is fn ((pending : List (Int, Int, Int, List Int), valid : Boolean), row : (Int, Int, Int, List Int)) -> (List (Int, Int, Int, List Int), Boolean)
  pending
    Empty then (pending, false)
    Entry (item, rest) then (rest, valid and (item = row))

proc-complete? is fn ((pending : List (Int, Int, Int, List Int), valid : Boolean)) -> Boolean
  valid and (empty? pending)

proc-identity is fn ((owner : Int, id : Int, rows : List (Int, Int, Int, List Int)), (observed : Int, serial : Int, actual : List (Int, Int, Int, List Int))) -> Optional (Int, Int, Int)
  absent : Optional (Int, Int, Int) is None
  matches is (id = observed) and (serial > 0)
  checked is actual fold (rows, matches) { state, row } proc-check-row (state, row)
  proc-complete? checked
    true then Some (id, serial, owner)
    false then absent

proc-observation is fn ((owner : Int, generation : Int, id : Int, rows : List (Int, Int, Int, List Int)), (current : Int, observation : Optional (Int, Int, List (Int, Int, Int, List Int)))) -> Optional (Int, Int, Int)
  absent : Optional (Int, Int, Int) is None
  generation = current
    true then proc-reference ((owner, id, rows), observation)
    false then absent

proc-reference is fn (data : (Int, Int, List (Int, Int, Int, List Int)), observation : Optional (Int, Int, List (Int, Int, Int, List Int))) -> Optional (Int, Int, Int)
  absent : Optional (Int, Int, Int) is None
  observation
    None then absent
    Some reply then proc-identity (data, reply)

pub boot-proc-identity is fn (result : ProcOpen, reply : (Int, Optional (Int, Int, List (Int, Int, Int, List Int)))) -> Optional (Int, Int, Int)
  absent : Optional (Int, Int, Int) is None
  result
    ProcRead data then proc-observation (data, reply)
    otherwise absent

# TK-LINUX-PROC-ROOT-STAT-001. Count dot entries and registered
# directories separately from the visible process directories.
proc-count-row is fn ((base : Int, visible : Int), (inode : Int, cookie : Int, kind : Int, name : List Int)) -> (Int, Int)
  kind = 4
    false then (base, visible)
    true then proc-count-directory ((base, visible), cookie)

proc-count-directory is fn ((base : Int, visible : Int), cookie : Int) -> (Int, Int)
  cookie <= 256
    true then (base + 1, visible)
    false then (base, visible + 1)

proc-root-inode? is fn ((device : Int, inode : Int, uid : Int, gid : Int, preferred : Int, blocks : Int)) -> Boolean
  (inode = 1) and ((preferred = 1024) and (blocks = 0))

proc-root-reply is fn ((owner : Int, generation : Int, base : Int, visible : Int), (mount : Int, epoch : Int, allowed : Boolean, processes : Int, fields : (Int, Int, Int, Int, Int, Int), times : (Int, Int, Int, Int, Int, Int))) -> Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int))
  absent : Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int)) is None
  same is (owner = mount) and (generation = epoch)
  complete is (processes >= visible) and (processes <= 2147483647)
  allowed and (same and (complete and (proc-root-inode? fields)))
    true then mounted-fields ((16749, base + processes, 0, times), fields)
    false then absent

proc-root-counts is fn ((owner : Int, generation : Int), (base : Int, visible : Int)) -> (Int, Int, Int, Int)
  (owner, generation, base, visible)

proc-root-read is fn ((owner : Int, generation : Int, rows : List (Int, Int, Int, List Int)), reply : (Int, Int, Boolean, Int, (Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int))) -> Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int))
  counts is rows fold (0, 0) { state, row } proc-count-row (state, row)
  proc-root-reply (proc-root-counts ((owner, generation), counts), reply)

proc-root-selection is fn ((owner : Int, generation : Int, rows : List (Int, Int, Int, List Int), link : Optional (Int, Int)), (current : Int, selected : Optional Int, report : Optional (Int, Int, Boolean, Int, (Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int)))) -> Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int))
  absent : Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int)) is None
  (current = generation) and (selected = (Some owner))
    false then absent
    true then proc-root-report ((owner, generation, rows), report)

proc-root-report is fn (source : (Int, Int, List (Int, Int, Int, List Int)), report : Optional (Int, Int, Boolean, Int, (Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int))) -> Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int))
  absent : Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int)) is None
  report
    None then absent
    Some reply then proc-root-read (source, reply)

pub boot-proc-root-stat is fn (view : ProcRoot, input : (Int, Optional Int, Optional (Int, Int, Boolean, Int, (Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int)))) -> Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int))
  absent : Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int)) is None
  view
    NoProcRoot then absent
    ProcRows data then proc-root-selection (data, input)

# TK-LINUX-PROC-TASK-LINK-001. A visible directory name and the
# active process observation must agree within one retained generation.
pub ProcCaller is Union
  UnknownCaller
  ActiveCaller : (Int, Int, Int, Int)

proc-visible? is fn (name : List Int, (inode : Int, cookie : Int, kind : Int, bytes : List Int)) -> Boolean
  (kind = 4) and ((cookie > 258) and (name = bytes))

proc-caller is fn ((owner : Int, generation : Int, rows : List (Int, Int, Int, List Int)), (pid : Int, thread : Int, parent : Int)) -> ProcCaller
  initial is (pid = 1) and (parent = 0)
  child is ((pid > 1) and (pid < 4194304)) and (parent = 1)
  (pid = thread) and (initial or child)
    false then UnknownCaller
    true then proc-active ((owner, generation, pid, thread), rows)

proc-active is fn ((owner : Int, generation : Int, pid : Int, thread : Int), rows : List (Int, Int, Int, List Int)) -> ProcCaller
  name is proc-digits pid
  visible is rows fold false { found, row } found or (proc-visible? (name, row))
  visible
    true then ActiveCaller (owner, generation, pid, thread)
    false then UnknownCaller

proc-current is fn ((owner : Int, generation : Int, rows : List (Int, Int, Int, List Int), link : Optional (Int, Int)), (current : Int, ids : Optional (Int, Int, Int))) -> ProcCaller
  current = generation
    false then UnknownCaller
    true then proc-ids ((owner, generation, rows), ids)

proc-ids is fn (data : (Int, Int, List (Int, Int, Int, List Int)), ids : Optional (Int, Int, Int)) -> ProcCaller
  ids
    None then UnknownCaller
    Some active then proc-caller (data, active)

pub boot-proc-caller is fn (view : ProcRoot, input : (Int, Optional (Int, Int, Int))) -> ProcCaller
  view
    NoProcRoot then UnknownCaller
    ProcRows data then proc-current (data, input)

proc-link-bytes is fn (request : (Int, List Int, Int, Int), bytes : List Int) -> Optional ((Int, List Int, Int, Int), Int, Optional List Int, Optional (Int, Int, Int))
  absent : Optional (Int, Int, Int) is None
  Some (request, 0, Some bytes, absent)

proc-identity-link is fn ((request : (Int, List Int, Int, Int), suffix : List Int), (pid : Int, thread : Int)) -> Optional ((Int, List Int, Int, Int), Int, Optional List Int, Optional (Int, Int, Int))
  suffix = (system-label "self")
    true then proc-link-bytes (request, proc-digits pid)
    false then proc-thread-link ((request, suffix), (pid, thread))

proc-thread-link is fn ((request : (Int, List Int, Int, Int), suffix : List Int), (pid : Int, thread : Int)) -> Optional ((Int, List Int, Int, Int), Int, Optional List Int, Optional (Int, Int, Int))
  absent : Optional ((Int, List Int, Int, Int), Int, Optional List Int, Optional (Int, Int, Int)) is None
  suffix = (system-label "thread-self")
    true then proc-link-bytes (request, ((proc-digits pid) concat (system-label "/task/")) concat (proc-digits thread))
    false then absent

# An intermediate self link spends one expansion. The final exe
# link names a file from the original namespace, never caller text.
proc-exe is fn ((active : (Int, Int, Int, Int), request : (Int, List Int, Int, Int), spent : Int), (owner : Int, generation : Int, pid : Int, thread : Int, object : Int, size : Int, allowed : Boolean)) -> Optional ((Int, List Int, Int, Int), Int, Optional List Int, Optional (Int, Int, Int))
  absent : Optional ((Int, List Int, Int, Int), Int, Optional List Int, Optional (Int, Int, Int)) is None
  no-text : Optional List Int is None
  same is active = (owner, generation, pid, thread)
  (same and allowed) and ((object > 0) and (size > 0))
    true then Some (request, spent, no-text, Some (object, size, 4096))
    false then absent

proc-exe-reply is fn ((active : (Int, Int, Int, Int), request : (Int, List Int, Int, Int), spent : Int), (remaining : Int, image : Optional (Int, Int, Int, Int, Int, Int, Boolean))) -> Optional ((Int, List Int, Int, Int), Int, Optional List Int, Optional (Int, Int, Int))
  image
    None then proc-exe-limit (request, (spent, remaining))
    Some report then proc-confirm-exe ((active, request, spent), (remaining, report))

proc-exe-limit is fn (request : (Int, List Int, Int, Int), (spent : Int, remaining : Int)) -> Optional ((Int, List Int, Int, Int), Int, Optional List Int, Optional (Int, Int, Int))
  absent : Optional ((Int, List Int, Int, Int), Int, Optional List Int, Optional (Int, Int, Int)) is None
  no-text : Optional List Int is None
  no-file : Optional (Int, Int, Int) is None
  spent > remaining
    true then Some (request, spent, no-text, no-file)
    false then absent

proc-confirm-exe is fn ((active : (Int, Int, Int, Int), request : (Int, List Int, Int, Int), spent : Int), (remaining : Int, report : (Int, Int, Int, Int, Int, Int, Boolean))) -> Optional ((Int, List Int, Int, Int), Int, Optional List Int, Optional (Int, Int, Int))
  absent : Optional ((Int, List Int, Int, Int), Int, Optional List Int, Optional (Int, Int, Int)) is None
  spent <= remaining
    true then proc-exe ((active, request, spent), report)
    false then absent

proc-link-name-choice is fn ((owner : Int, generation : Int, pid : Int, thread : Int), (request : (Int, List Int, Int, Int), suffix : List Int, remaining : Int, image : Optional (Int, Int, Int, Int, Int, Int, Boolean))) -> Optional ((Int, List Int, Int, Int), Int, Optional List Int, Optional (Int, Int, Int))
  via-self is (suffix = (system-label "self/exe")) or (suffix = (system-label "thread-self/exe"))
  active is (owner, generation, pid, thread)
  via-self
    true then proc-exe-reply ((active, request, 1), (remaining, image))
    false then proc-direct-name ((active, pid, thread), (request, suffix, remaining, image))

proc-direct-name is fn ((active : (Int, Int, Int, Int), pid : Int, thread : Int), (request : (Int, List Int, Int, Int), suffix : List Int, remaining : Int, image : Optional (Int, Int, Int, Int, Int, Int, Boolean))) -> Optional ((Int, List Int, Int, Int), Int, Optional List Int, Optional (Int, Int, Int))
  suffix = ((proc-digits pid) concat (system-label "/exe"))
    true then proc-exe-reply ((active, request, 0), (remaining, image))
    false then proc-special-name ((request, suffix, pid, thread), image)

proc-special-name is fn ((request : (Int, List Int, Int, Int), suffix : List Int, pid : Int, thread : Int), image : Optional (Int, Int, Int, Int, Int, Int, Boolean)) -> Optional ((Int, List Int, Int, Int), Int, Optional List Int, Optional (Int, Int, Int))
  absent : Optional ((Int, List Int, Int, Int), Int, Optional List Int, Optional (Int, Int, Int)) is None
  image
    None then proc-identity-link ((request, suffix), (pid, thread))
    Some report then absent

proc-task-request is fn ((active : (Int, Int, Int, Int), image : Optional (Int, Int, Int, Int, Int, Int, Boolean)), (mount : Int, suffix : List Int, remaining : Int, capacity : Int)) -> Optional ((Int, List Int, Int, Int), Int, Optional List Int, Optional (Int, Int, Int))
  absent : Optional ((Int, List Int, Int, Int), Int, Optional List Int, Optional (Int, Int, Int)) is None
  bounded is (remaining >= 0) and (remaining <= (boot-link-budget ()))
  bounded and ((capacity > 0) and (proc-task-owner (active, mount)))
    true then proc-link-name-choice (active, ((mount, suffix, remaining, capacity), suffix, remaining, image))
    false then absent

proc-task-owner is fn ((owner : Int, generation : Int, pid : Int, thread : Int), mount : Int) -> Boolean
  owner = mount

proc-task-selection is fn (active : (Int, Int, Int, Int), (request : Optional (Int, List Int, Int, Int), image : Optional (Int, Int, Int, Int, Int, Int, Boolean))) -> Optional ((Int, List Int, Int, Int), Int, Optional List Int, Optional (Int, Int, Int))
  absent : Optional ((Int, List Int, Int, Int), Int, Optional List Int, Optional (Int, Int, Int)) is None
  request
    None then absent
    Some pending then proc-task-request ((active, image), pending)

pub boot-proc-task-link is fn (caller : ProcCaller, input : (Optional (Int, List Int, Int, Int), Optional (Int, Int, Int, Int, Int, Int, Boolean))) -> Optional ((Int, List Int, Int, Int), Int, Optional List Int, Optional (Int, Int, Int))
  absent : Optional ((Int, List Int, Int, Int), Int, Optional List Int, Optional (Int, Int, Int)) is None
  caller
    UnknownCaller then absent
    ActiveCaller active then proc-task-selection (active, input)

# TK-LINUX-PROC-IMAGE-001. The access decision identifies a single
# observation. Only the running image supplies the file and length.
proc-image-decision is fn (
  (life : Int, generation : Int, pid : Int, thread : Int, object : Int, size : Int),
  (owner : Int, current : Int, mount : Int, epoch : Int, group : Int, tid : Int, allowed : Boolean)
) -> Optional (Int, Int, Int, Int, Int, Int, Boolean)
  absent : Optional (Int, Int, Int, Int, Int, Int, Boolean) is None
  same is (life, generation, pid, thread) = (owner, current, group, tid)
  same and allowed
    true then Some (mount, epoch, pid, thread, object, size, allowed)
    false then absent

proc-image-access is fn (
  identity : (Int, Int, Int, Int, Int, Int),
  access : Optional (Int, Int, Int, Int, Int, Int, Boolean)
) -> Optional (Int, Int, Int, Int, Int, Int, Boolean)
  absent : Optional (Int, Int, Int, Int, Int, Int, Boolean) is None
  access
    None then absent
    Some decision then proc-image-decision (identity, decision)

# Missing observations must not select an unrelated task link.
proc-authorized-link is fn (
  (caller : ProcCaller, request : Optional (Int, List Int, Int, Int)),
  report : Optional (Int, Int, Int, Int, Int, Int, Boolean)
) -> Optional ((Int, List Int, Int, Int), Int, Optional List Int, Optional (Int, Int, Int))
  absent : Optional ((Int, List Int, Int, Int), Int, Optional List Int, Optional (Int, Int, Int)) is None
  report
    None then absent
    Some confirmed then boot-proc-task-link (caller, (request, Some confirmed))

pub boot-proc-image-link is fn (
  (caller : ProcCaller, request : Optional (Int, List Int, Int, Int)),
  (running : Optional (Int, Int, Int, Int, Int, Int), access : Optional (Int, Int, Int, Int, Int, Int, Boolean))
) -> Optional ((Int, List Int, Int, Int), Int, Optional List Int, Optional (Int, Int, Int))
  absent : Optional ((Int, List Int, Int, Int), Int, Optional List Int, Optional (Int, Int, Int)) is None
  running
    None then absent
    Some identity then proc-authorized-link ((caller, request), proc-image-access (identity, access))

# TK-LINUX-PROC-AUXV-001. A task entry and a group entry can refer
# to the same image but need distinct access decisions and inodes.
pub ProcAuxv is Union
  UnknownAuxv
  AuxvLinkLimit
  AuxvNotDirectory
  AuxvTarget : (Int, Int, Int, Int, Int, Boolean)
  AuxvReady : (Int, Int, List Int)

auxv-regular is fn (required : Boolean, target : (Int, Int, Int, Int, Int, Boolean)) -> ProcAuxv
  required
    true then AuxvNotDirectory
    false then AuxvTarget target

auxv-path is fn (
  (mount : Int, epoch : Int, pid : Int, tid : Int),
  (suffix : List Int, id : Int, required : Boolean, remaining : Int)
) -> ProcAuxv
  group is proc-digits pid
  file is system-label "/auxv"
  task is ((system-label "/task/") concat (proc-digits tid)) concat file
  group-link is suffix = (system-label "self/auxv")
  explicit is suffix = (group concat task)
  via-self is suffix = ((system-label "self") concat task)
  via-thread is suffix = (system-label "thread-self/auxv")
  linked is group-link or (via-self or via-thread)
  thread is explicit or (via-self or via-thread)
  direct is explicit or (suffix = (group concat file))
  (direct or linked)
    false then UnknownAuxv
    true then auxv-budget ((linked, remaining, required), (mount, epoch, pid, tid, id, thread))

auxv-budget is fn (
  (linked : Boolean, remaining : Int, required : Boolean),
  target : (Int, Int, Int, Int, Int, Boolean)
) -> ProcAuxv
  linked and (remaining = 0)
    true then AuxvLinkLimit
    false then auxv-regular (required, target)

auxv-request is fn (
  (mount : Int, epoch : Int, pid : Int, tid : Int),
  (owner : Int, suffix : Optional List Int, id : Int, write : Boolean, required : Boolean, follow : Boolean, remaining : Int)
) -> ProcAuxv
  # The last component is a regular file for both follow choices.
  budget is (remaining >= 0) and (remaining <= (boot-link-budget ()))
  ok is ((mount = owner) and (id > 0)) and (budget and (not write))
  suffix
    None then UnknownAuxv
    Some name then auxv-valid ((mount, epoch, pid, tid), (ok, name, id, required, remaining))

auxv-valid is fn (
  active : (Int, Int, Int, Int),
  (ok : Boolean, name : List Int, id : Int, required : Boolean, remaining : Int)
) -> ProcAuxv
  ok
    false then UnknownAuxv
    true then auxv-path (active, (name, id, required, remaining))

auxv-current is fn (
  caller : ProcCaller,
  request : (Int, Optional List Int, Int, Boolean, Boolean, Boolean, Int)
) -> ProcAuxv
  caller
    UnknownCaller then UnknownAuxv
    ActiveCaller active then auxv-request (active, request)

pub boot-proc-auxv is fn (
  caller : ProcCaller,
  delegated : Optional (Int, Optional List Int, Int, Boolean, Boolean, Boolean, Int)
) -> ProcAuxv
  delegated
    None then UnknownAuxv
    Some request then auxv-current (caller, request)

pub boot-proc-auxv-target is fn (selection : ProcAuxv) -> Optional (Int, Int, Int, Int, Int, Boolean)
  absent : Optional (Int, Int, Int, Int, Int, Boolean) is None
  selection
    AuxvTarget target then Some target
    otherwise absent

auxv-bytes is fn (
  (life : Int, generation : Int, id : Int, object : Int),
  (owner : Int, version : Int, bytes : List Int)
) -> ProcAuxv
  same is (life, generation) = (owner, version)
  same and (not (empty? bytes))
    true then AuxvReady (id, object, bytes)
    false then UnknownAuxv

auxv-saved is fn (binding : (Int, Int, Int, Int), saved : Optional (Int, Int, List Int)) -> ProcAuxv
  saved
    None then UnknownAuxv
    Some data then auxv-bytes (binding, data)

auxv-access is fn (
  (target : (Int, Int, Int, Int, Int, Boolean), life : Int, generation : Int, id : Int, saved : Optional (Int, Int, List Int)),
  (reported : (Int, Int, Int, Int, Int, Boolean), decision : (Int, Int, Int, Boolean))
) -> ProcAuxv
  target = reported
    false then UnknownAuxv
    true then auxv-decision ((life, generation, id, saved), decision)

auxv-decision is fn (
  (life : Int, generation : Int, id : Int, saved : Optional (Int, Int, List Int)),
  (owner : Int, version : Int, object : Int, allowed : Boolean)
) -> ProcAuxv
  same is (owner, version) = (life, generation)
  (object > 0) and (allowed and same)
    true then auxv-saved ((life, generation, id, object), saved)
    false then UnknownAuxv

auxv-identity is fn (
  (mount : Int, epoch : Int, pid : Int, tid : Int, id : Int, task : Boolean),
  (running : (Int, Int, Int, Int, Int, Int), access : Optional ((Int, Int, Int, Int, Int, Boolean), (Int, Int, Int, Boolean)), saved : Optional (Int, Int, List Int))
) -> ProcAuxv
  target is (mount, epoch, pid, tid, id, task)
  auxv-running (running, (target, pid, tid, id, access, saved))

auxv-running is fn (
  (life : Int, generation : Int, group : Int, thread : Int, file : Int, length : Int),
  (target : (Int, Int, Int, Int, Int, Boolean), pid : Int, tid : Int, id : Int, access : Optional ((Int, Int, Int, Int, Int, Boolean), (Int, Int, Int, Boolean)), saved : Optional (Int, Int, List Int))
) -> ProcAuxv
  ((group, thread) = (pid, tid)) and ((file > 0) and (length > 0))
    false then UnknownAuxv
    true then auxv-report ((target, life, generation, id, saved), access)

auxv-report is fn (
  binding : ((Int, Int, Int, Int, Int, Boolean), Int, Int, Int, Optional (Int, Int, List Int)),
  access : Optional ((Int, Int, Int, Int, Int, Boolean), (Int, Int, Int, Boolean))
) -> ProcAuxv
  access
    None then UnknownAuxv
    Some report then auxv-access (binding, report)

auxv-image is fn (
  target : (Int, Int, Int, Int, Int, Boolean),
  (running : Optional (Int, Int, Int, Int, Int, Int), access : Optional ((Int, Int, Int, Int, Int, Boolean), (Int, Int, Int, Boolean)), saved : Optional (Int, Int, List Int))
) -> ProcAuxv
  running
    None then UnknownAuxv
    Some identity then auxv-identity (target, (identity, access, saved))

# TK-LINUX-PROC-AUXV-001. A path error precedes access and acquisition.
# Preserve it through completion only in the absence of an access reply.
auxv-early is fn (
  failure : ProcAuxv,
  access : Optional ((Int, Int, Int, Int, Int, Boolean), (Int, Int, Int, Boolean))
) -> ProcAuxv
  access
    None then failure
    Some reply then UnknownAuxv

pub boot-proc-auxv-open is fn (
  selection : ProcAuxv,
  (running : Optional (Int, Int, Int, Int, Int, Int), access : Optional ((Int, Int, Int, Int, Int, Boolean), (Int, Int, Int, Boolean)), saved : Optional (Int, Int, List Int))
) -> ProcAuxv
  selection
    AuxvTarget target then auxv-image (target, (running, access, saved))
    AuxvLinkLimit then auxv-early (selection, access)
    AuxvNotDirectory then auxv-early (selection, access)
    otherwise UnknownAuxv

pub boot-proc-auxv-file is fn (selection : ProcAuxv) -> Optional (Int, Int, List Int)
  absent : Optional (Int, Int, List Int) is None
  selection
    AuxvReady data then Some data
    otherwise absent

auxv-description is fn ((id : Int, object : Int, bytes : List Int)) -> Optional Int
  Some id

pub boot-proc-auxv-outcome is fn (
  selection : ProcAuxv, (limit : Int, not-directory : Int)
) -> Record (copy-error : Optional Int, no-slot : Boolean, lookup-error : Optional Int, selected : Optional Int)
  absent : Optional Int is None
  result is (copy-error is absent, no-slot is false, lookup-error is absent, selected is absent)
  selection
    AuxvLinkLimit then result with (lookup-error is Some limit)
    AuxvNotDirectory then result with (lookup-error is Some not-directory)
    AuxvReady data then result with (selected is auxv-description data)
    otherwise result

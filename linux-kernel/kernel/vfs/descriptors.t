use language (version is v0.1)

# TK-VFS-DESCRIPTOR-001. A serialized process owner supplies the table.
# Occupied rows are (slot, description, serial, close-on-exec), in slot
# order. Each description retains (identity, next serial, opaque status).
pub DescriptorTable is Union
  Slots : (Int, Int, List (Int, Int, Int, Boolean), List (Int, Int, Int))
  RetiredTable

pub SlotReply is Union
  Assigned : (Int, Int, Int)
  KeptSlot : Int
  FlagChanged
  SlotClosed
  ImageRetained
  ImageReplaced
  TableReleased
  BadDescriptor
  BadArgument
  NoFreeSlot
  OwnerMismatch
  NoTable
  NoOpenRequest
  CheckOnly : Int
  SlotFlag : Boolean
  DescriptionStatus : Int
  CapacityRequest : (Int, Int)
  InvalidControlWords

# Keep both the proposed and original tables until confirmation.
# Each release is (slot, description, serial, final reference).
pub SlotPlan is Union
  Proposal : (DescriptorTable, SlotReply, List (Int, Int, Int, Boolean), DescriptorTable)

pub slots-empty is fn (limit : Int) -> DescriptorTable
  no-rows : List (Int, Int, Int, Boolean) is Empty
  descriptions : List (Int, Int, Int) is Empty
  limit > 0
    true then Slots (limit, 1, no-rows, descriptions)
    false then RetiredTable

proposal-state is fn ((table : DescriptorTable, reply : SlotReply, releases : List (Int, Int, Int, Boolean), original : DescriptorTable)) -> DescriptorTable
  table

proposal-reply is fn ((table : DescriptorTable, reply : SlotReply, releases : List (Int, Int, Int, Boolean), original : DescriptorTable)) -> SlotReply
  reply

proposal-releases is fn ((table : DescriptorTable, reply : SlotReply, releases : List (Int, Int, Int, Boolean), original : DescriptorTable)) -> List (Int, Int, Int, Boolean)
  releases

proposal-origin is fn ((table : DescriptorTable, reply : SlotReply, releases : List (Int, Int, Int, Boolean), original : DescriptorTable)) -> DescriptorTable
  original

pub slots-state is fn (plan : SlotPlan) -> DescriptorTable
  plan
    Proposal data then proposal-state data

pub slots-reply is fn (plan : SlotPlan) -> SlotReply
  plan
    Proposal data then proposal-reply data

pub slots-releases is fn (plan : SlotPlan) -> List (Int, Int, Int, Boolean)
  plan
    Proposal data then proposal-releases data

no-releases is fn (table : DescriptorTable, reply : SlotReply) -> SlotPlan
  no-rows : List (Int, Int, Int, Boolean) is Empty
  Proposal (table, reply, no-rows, table)

find-slot is fn ((limit : Int, next : Int, rows : List (Int, Int, Int, Boolean), descriptions : List (Int, Int, Int)), fd : Int) -> Optional (Int, Int, Int, Boolean)
  matches is rows select { (slot, id, serial, flag) } slot = fd
  first matches

pub slots-entry is fn (table : DescriptorTable, fd : Int) -> Optional (Int, Int, Int, Boolean)
  missing : Optional (Int, Int, Int, Boolean) is None
  table
    RetiredTable then missing
    Slots data then find-slot (data, fd)

reference is fn ((fd : Int, id : Int, serial : Int, flag : Boolean)) -> Optional (Int, Int)
  Some (id, serial)

pub slots-reference is fn (table : DescriptorTable, fd : Int) -> Optional (Int, Int)
  missing : Optional (Int, Int) is None
  slots-entry (table, fd)
    None then missing
    Some row then reference row

slot-flag is fn ((fd : Int, id : Int, serial : Int, flag : Boolean)) -> Optional Boolean
  Some flag

pub slots-flag is fn (table : DescriptorTable, fd : Int) -> Optional Boolean
  missing : Optional Boolean is None
  slots-entry (table, fd)
    None then missing
    Some row then slot-flag row

select-status is fn ((wanted : Int, previous : Optional Int), (owner : Int, next : Int, status : Int)) -> Optional Int
  owner = wanted
    true then Some status
    false then previous

status-of is fn (descriptions : List (Int, Int, Int), (fd : Int, id : Int, serial : Int, flag : Boolean)) -> Optional Int
  missing : Optional Int is None
  descriptions fold missing { previous, row } select-status ((id, previous), row)

live-status is fn ((limit : Int, next : Int, rows : List (Int, Int, Int, Boolean), descriptions : List (Int, Int, Int)), fd : Int) -> Optional Int
  missing : Optional Int is None
  find-slot ((limit, next, rows, descriptions), fd)
    None then missing
    Some row then status-of (descriptions, row)

pub slots-status is fn (table : DescriptorTable, fd : Int) -> Optional Int
  missing : Optional Int is None
  table
    RetiredTable then missing
    Slots data then live-status (data, fd)

# Only the occupied prefix starting at the lower bound advances the
# candidate. Later slots cannot fill a gap in an ordered table.
advance is fn (candidate : Int, slot : Int) -> Int
  slot = candidate
    true then candidate + 1
    false then candidate

lowest is fn (rows : List (Int, Int, Int, Boolean), minimum : Int) -> Int
  rows fold minimum { candidate, (slot, id, serial, flag) } advance (candidate, slot)

insert is fn (rows : List (Int, Int, Int, Boolean), (fd : Int, id : Int, serial : Int, flag : Boolean)) -> List (Int, Int, Int, Boolean)
  earlier is rows select { (f, i, s, c) } f < fd
  later is rows select { (f, i, s, c) } f > fd
  prefix is earlier append (fd, id, serial, flag)
  later fold prefix { result, row } result append row

has-owner? is fn (rows : List (Int, Int, Int, Boolean), owner : Int) -> Boolean
  rows fold false { found, (f, i, s, c) } found or (i = owner)

# A surviving alias or a later release of this description precludes
# finality, including replacement by another alias of the same object.
release-row is fn ((kept : List (Int, Int, Int, Boolean), removed : List (Int, Int, Int, Boolean)), (fd : Int, id : Int, serial : Int, flag : Boolean)) -> (Int, Int, Int, Boolean)
  later is removed fold false { found, (f, i, s, c) } found or ((f > fd) and (i = id))
  (fd, id, serial, not (later or (has-owner? (kept, id))))

releases-for is fn (kept : List (Int, Int, Int, Boolean), removed : List (Int, Int, Int, Boolean)) -> List (Int, Int, Int, Boolean)
  no-rows : List (Int, Int, Int, Boolean) is Empty
  removed fold no-rows { result, row } result append (release-row ((kept, removed), row))

keep-description is fn ((kept : List (Int, Int, Int, Boolean), live : List (Int, Int, Int)), (owner : Int, serial : Int, status : Int)) -> List (Int, Int, Int)
  has-owner? (kept, owner)
    true then live append (owner, serial, status)
    false then live

change is fn ((limit : Int, next : Int, kept : List (Int, Int, Int, Boolean), descriptions : List (Int, Int, Int)), (reply : SlotReply, removed : List (Int, Int, Int, Boolean), original : DescriptorTable)) -> SlotPlan
  none : List (Int, Int, Int) is Empty
  live is descriptions fold none { result, description } keep-description ((kept, result), description)
  Proposal (Slots (limit, next, kept, live), reply, releases-for (kept, removed), original)

# TK-VFS-DESCRIPTION-STATUS-001. A missing status permits the capacity
# check before a write denial but can never publish a new description.
propose-description is fn ((limit : Int, next : Int, rows : List (Int, Int, Int, Boolean), descriptions : List (Int, Int, Int)), (fd : Int, flag : Boolean, status : Int)) -> SlotPlan
  original is Slots (limit, next, rows, descriptions)
  empty : List (Int, Int, Int, Boolean) is Empty
  status >= 0
    true then Proposal (Slots (limit, next + 1, insert (rows, (fd, next, 1, flag)), descriptions append (next, 2, status)), Assigned (fd, next, 1), empty, original)
    false then no-releases (original, BadArgument)

available is fn ((limit : Int, next : Int, rows : List (Int, Int, Int, Boolean), descriptions : List (Int, Int, Int)), (fd : Int, flag : Boolean, status : Optional Int)) -> SlotPlan
  data is (limit, next, rows, descriptions)
  status
    None then no-releases (Slots data, CheckOnly next)
    Some value then propose-description (data, (fd, flag, value))

new-description is fn ((limit : Int, next : Int, rows : List (Int, Int, Int, Boolean), descriptions : List (Int, Int, Int)), (flag : Boolean, status : Optional Int)) -> SlotPlan
  fd is lowest (rows, 0)
  data is (limit, next, rows, descriptions)
  fd < limit
    true then available (data, (fd, flag, status))
    false then no-releases (Slots data, NoFreeSlot)

request-description is fn (table : DescriptorTable, request : (Boolean, Optional Int)) -> SlotPlan
  table
    RetiredTable then no-releases (table, NoTable)
    Slots data then new-description (data, request)

# This proposes a slot. The backing owner must actually open it before commit.
pub slots-open is fn (table : DescriptorTable, (flag : Boolean, status : Int)) -> SlotPlan
  request-description (table, (flag, Some status))

# TK-VFS-OPEN-001. A copy failure cannot request a slot, even if available.
pub slots-open-path is fn ((table : DescriptorTable, status : Optional Int), (copied : Boolean, flag : Boolean)) -> SlotPlan
  copied
    false then no-releases (table, NoOpenRequest)
    true then request-description (table, (flag, status))

close-slot is fn ((limit : Int, next : Int, rows : List (Int, Int, Int, Boolean), descriptions : List (Int, Int, Int)), fd : Int) -> SlotPlan
  removed is rows select { (f, i, s, c) } f = fd
  kept is rows select { (f, i, s, c) } not (f = fd)
  empty? removed
    true then no-releases (Slots (limit, next, rows, descriptions), BadDescriptor)
    false then change ((limit, next, kept, descriptions), (SlotClosed, removed, Slots (limit, next, rows, descriptions)))

pub slots-close is fn (table : DescriptorTable, fd : Int) -> SlotPlan
  table
    RetiredTable then no-releases (table, NoTable)
    Slots data then close-slot (data, fd)

mark is fn ((limit : Int, next : Int, rows : List (Int, Int, Int, Boolean), descriptions : List (Int, Int, Int)), (fd : Int, id : Int, serial : Int, flag : Boolean)) -> SlotPlan
  updated is insert (rows, (fd, id, serial, flag))
  empty : List (Int, Int, Int, Boolean) is Empty
  Proposal (Slots (limit, next, updated, descriptions), FlagChanged, empty, Slots (limit, next, rows, descriptions))

set-flag is fn ((table : DescriptorTable, flag : Boolean), (fd : Int, id : Int, serial : Int, old : Boolean)) -> SlotPlan
  table
    RetiredTable then no-releases (table, NoTable)
    Slots data then mark (data, (fd, id, serial, flag))

pub slots-set-flag is fn (table : DescriptorTable, (fd : Int, flag : Boolean)) -> SlotPlan
  slots-entry (table, fd)
    None then no-releases (table, BadDescriptor)
    Some row then set-flag ((table, flag), row)

filter-image is fn ((limit : Int, next : Int, rows : List (Int, Int, Int, Boolean), descriptions : List (Int, Int, Int)), success : Boolean) -> SlotPlan
  kept is rows select { (f, i, s, c) } not c
  removed is rows select { (f, i, s, c) } c
  success
    true then change ((limit, next, kept, descriptions), (ImageReplaced, removed, Slots (limit, next, rows, descriptions)))
    false then no-releases (Slots (limit, next, rows, descriptions), ImageRetained)

pub slots-exec is fn (table : DescriptorTable, success : Boolean) -> SlotPlan
  table
    RetiredTable then no-releases (table, NoTable)
    Slots data then filter-image (data, success)

release-table is fn ((limit : Int, next : Int, rows : List (Int, Int, Int, Boolean), descriptions : List (Int, Int, Int))) -> SlotPlan
  no-rows : List (Int, Int, Int, Boolean) is Empty
  Proposal (RetiredTable, TableReleased, releases-for (no-rows, rows), Slots (limit, next, rows, descriptions))

pub slots-retire is fn (table : DescriptorTable) -> SlotPlan
  table
    RetiredTable then no-releases (table, NoTable)
    Slots data then release-table data

# Reserve the next serial on the same description, even if the target
# already aliases it. The table still owns all old references until commit.
bump is fn ((descriptions : List (Int, Int, Int), chosen : Int, wanted : Int), (owner : Int, next : Int, status : Int)) -> (List (Int, Int, Int), Int)
  owner = wanted
    true then (descriptions append (owner, next + 1, status), next)
    false then (descriptions append (owner, next, status), chosen)

install-alias is fn ((limit : Int, next : Int, rows : List (Int, Int, Int, Boolean), fd : Int, owner : Int, flag : Boolean, original : DescriptorTable), (descriptions : List (Int, Int, Int), serial : Int)) -> SlotPlan
  removed is rows select { (f, i, s, c) } f = fd
  kept is insert (rows, (fd, owner, serial, flag))
  serial > 1
    true then change ((limit, next, kept, descriptions), (Assigned (fd, owner, serial), removed, original))
    false then no-releases (original, OwnerMismatch)

new-alias is fn ((limit : Int, next : Int, rows : List (Int, Int, Int, Boolean), descriptions : List (Int, Int, Int)), (owner : Int, fd : Int, flag : Boolean)) -> SlotPlan
  none : List (Int, Int, Int) is Empty
  updated is descriptions fold (none, 0) { (result, chosen), row } bump ((result, chosen, owner), row)
  original is Slots (limit, next, rows, descriptions)
  install-alias ((limit, next, rows, fd, owner, flag, original), updated)

automatic is fn ((limit : Int, next : Int, rows : List (Int, Int, Int, Boolean), descriptions : List (Int, Int, Int)), (owner : Int, minimum : Int, flag : Boolean)) -> SlotPlan
  data is (limit, next, rows, descriptions)
  fd is lowest (rows, minimum)
  fd < limit
    true then new-alias (data, (owner, fd, flag))
    false then no-releases (Slots data, NoFreeSlot)

bad-target is fn (automatic-slot : Boolean) -> SlotReply
  automatic-slot
    true then BadArgument
    false then BadDescriptor

valid-target is fn ((limit : Int, next : Int, rows : List (Int, Int, Int, Boolean), descriptions : List (Int, Int, Int)), (owner : Int, target : Int, automatic-slot : Boolean, flag : Boolean)) -> SlotPlan
  data is (limit, next, rows, descriptions)
  automatic-slot
    true then automatic (data, (owner, target, flag))
    false then new-alias (data, (owner, target, flag))

target-slot is fn ((limit : Int, next : Int, rows : List (Int, Int, Int, Boolean), descriptions : List (Int, Int, Int)), (owner : Int, target : Int, automatic-slot : Boolean, flag : Boolean)) -> SlotPlan
  data is (limit, next, rows, descriptions)
  (target >= 0) and (target < limit)
    true then valid-target (data, (owner, target, automatic-slot, flag))
    false then no-releases (Slots data, bad-target automatic-slot)

alias-from is fn ((table : DescriptorTable, target : Int, automatic-slot : Boolean, flag : Boolean), (source : Int, owner : Int, serial : Int, old : Boolean)) -> SlotPlan
  table
    RetiredTable then no-releases (table, NoTable)
    Slots data then target-slot (data, (owner, target, automatic-slot, flag))

alias is fn (table : DescriptorTable, (source : Int, target : Int, automatic-slot : Boolean, flag : Boolean)) -> SlotPlan
  slots-entry (table, source)
    None then no-releases (table, BadDescriptor)
    Some row then alias-from ((table, target, automatic-slot, flag), row)

pub slots-duplicate is fn (table : DescriptorTable, (source : Int, minimum : Int, flag : Boolean)) -> SlotPlan
  alias (table, (source, minimum, true, flag))

same-slot is fn (table : DescriptorTable, fd : Int) -> SlotPlan
  slots-entry (table, fd)
    None then no-releases (table, BadDescriptor)
    Some row then no-releases (table, KeptSlot fd)

pub slots-replace is fn (table : DescriptorTable, (source : Int, target : Int)) -> SlotPlan
  source = target
    true then same-slot (table, source)
    false then alias (table, (source, target, false, false))

pub slots-replace-distinct is fn (table : DescriptorTable, (source : Int, target : Int, flag : Boolean)) -> SlotPlan
  source = target
    true then no-releases (table, BadArgument)
    false then alias (table, (source, target, false, flag))

# Owner replies are values from this operation only. An absent release
# outcome poisons the whole report, even if later releases succeed.
pub SlotReport is Union
  Recorded : (Optional (Int, Int), List (Int, Int, Int, Boolean))
  InvalidReport

pub slots-report is fn (acquired : Optional (Int, Int)) -> SlotReport
  empty : List (Int, Int, Int, Boolean) is Empty
  Recorded (acquired, empty)

record is fn ((acquired : Optional (Int, Int), seen : List (Int, Int, Int, Boolean)), (fd : Int, owner : Int, serial : Int, last : Boolean)) -> SlotReport
  Recorded (acquired, seen append (fd, owner, serial, last))

record-reference is fn ((report : SlotReport, fd : Int, last : Boolean), (owner : Int, serial : Int)) -> SlotReport
  report
    InvalidReport then InvalidReport
    Recorded data then record (data, (fd, owner, serial, last))

record-outcome is fn ((report : SlotReport, fd : Int, last : Boolean), previous : Optional (Int, Int)) -> SlotReport
  previous
    None then InvalidReport
    Some pair then record-reference ((report, fd, last), pair)

pub slots-note is fn (report : SlotReport, (fd : Int, previous : Optional (Int, Int), outcome : Optional Boolean)) -> SlotReport
  outcome
    None then InvalidReport
    Some last then record-outcome ((report, fd, last), previous)

assigned-pair is fn ((fd : Int, owner : Int, serial : Int)) -> Optional (Int, Int)
  Some (owner, serial)

# Only a fresh description starts with serial one.
opening is fn ((fd : Int, owner : Int, serial : Int)) -> Optional Int
  absent : Optional Int is None
  serial = 1
    true then Some owner
    false then absent

pub slots-opening is fn (plan : SlotPlan) -> Optional Int
  absent : Optional Int is None
  slots-reply plan
    Assigned data then opening data
    CheckOnly id then Some id
    otherwise absent

expected-reference is fn (reply : SlotReply) -> Optional (Int, Int)
  absent : Optional (Int, Int) is None
  reply
    Assigned data then assigned-pair data
    otherwise absent

match-row is fn ((left : List (Int, Int, Int, Boolean), same : Boolean), row : (Int, Int, Int, Boolean)) -> (List (Int, Int, Int, Boolean), Boolean)
  left
    Empty then (left, false)
    Entry (head, rest) then (rest, same and (head = row))

complete? is fn ((left : List (Int, Int, Int, Boolean), same : Boolean)) -> Boolean
  same and (empty? left)

same-rows? is fn (left : List (Int, Int, Int, Boolean), right : List (Int, Int, Int, Boolean)) -> Boolean
  checks is right fold (left, true) { state, row } match-row (state, row)
  complete? checks

same-table? is fn ((limit : Int, next : Int, rows : List (Int, Int, Int, Boolean), descriptions : List (Int, Int, Int)), (bound : Int, fresh : Int, previous : List (Int, Int, Int, Boolean), saved : List (Int, Int, Int))) -> Boolean
  header is (limit = bound) and (next = fresh)
  header and ((descriptions = saved) and (same-rows? (rows, previous)))

still-live? is fn (current : DescriptorTable, saved : (Int, Int, List (Int, Int, Int, Boolean), List (Int, Int, Int))) -> Boolean
  current
    RetiredTable then false
    Slots data then same-table? (data, saved)

matches-origin? is fn (current : DescriptorTable, original : DescriptorTable) -> Boolean
  original
    RetiredTable then false
    Slots data then still-live? (current, data)

current-plan? is fn (current : DescriptorTable, plan : SlotPlan) -> Boolean
  plan
    Proposal data then matches-origin? (current, proposal-origin data)

same-pair? is fn (expected : (Int, Int), acquired : Optional (Int, Int)) -> Boolean
  acquired
    None then false
    Some pair then pair = expected

no-pair? is fn (acquired : Optional (Int, Int)) -> Boolean
  acquired
    None then true
    Some pair then false

same-reference? is fn (expected : Optional (Int, Int), acquired : Optional (Int, Int)) -> Boolean
  expected
    None then no-pair? acquired
    Some pair then same-pair? (pair, acquired)

confirmed? is fn (plan : SlotPlan, (acquired : Optional (Int, Int), seen : List (Int, Int, Int, Boolean))) -> Boolean
  matched is same-reference? (expected-reference (slots-reply plan), acquired)
  slots-reply plan
    CheckOnly id then false
    otherwise matched and (same-rows? (slots-releases plan, seen))

finish-report is fn ((original : DescriptorTable, plan : SlotPlan), verified : Boolean) -> SlotPlan
  verified
    true then plan
    false then no-releases (original, OwnerMismatch)

# The caller holds the originals until all description and table
# changes can be published together. A rejection releases nothing.
pub slots-finish is fn (original : DescriptorTable, (plan : SlotPlan, report : SlotReport)) -> SlotPlan
  report
    InvalidReport then no-releases (original, OwnerMismatch)
    Recorded data then finish-report ((original, plan), (current-plan? (original, plan)) and (confirmed? (plan, data)))

# TK-VFS-EXEC-COPY-001. Keep the table and generation from the copy
# together. Only the proposed releases are needed by description owners.
pub ImagePreparation is Union
  NoImageDecision
  ImageCopy : (DescriptorTable, Int, Boolean)

prepare-copy is fn (table : DescriptorTable, (generation : Int, filter : Optional Boolean)) -> ImagePreparation
  filter
    None then NoImageDecision
    Some replace then ImageCopy (table, generation, replace)

pub slots-prepare-image is fn (table : DescriptorTable, (generation : Optional Int, filter : Optional Boolean)) -> ImagePreparation
  generation
    None then NoImageDecision
    Some active then prepare-copy (table, (active, filter))

pending-releases is fn ((saved : DescriptorTable, generation : Int, replace : Boolean)) -> List (Int, Int, Int, Boolean)
  slots-releases (slots-exec (saved, replace))

pub slots-image-releases is fn (prepared : ImagePreparation) -> List (Int, Int, Int, Boolean)
  none : List (Int, Int, Int, Boolean) is Empty
  prepared
    NoImageDecision then none
    ImageCopy data then pending-releases data

check-generation is fn (
  (current : DescriptorTable, active : Int, report : SlotReport),
  (saved : DescriptorTable, generation : Int, replace : Boolean)
) -> SlotPlan
  active = generation
    false then no-releases (current, OwnerMismatch)
    true then slots-finish (current, (slots-exec (saved, replace), report))

check-image is fn (
  (current : DescriptorTable, active : Int, report : SlotReport),
  prepared : ImagePreparation
) -> SlotPlan
  prepared
    NoImageDecision then no-releases (current, OwnerMismatch)
    ImageCopy data then check-generation ((current, active, report), data)

pub slots-finish-image is fn (
  current : DescriptorTable,
  (prepared : ImagePreparation, generation : Optional Int, report : SlotReport)
) -> SlotPlan
  generation
    None then no-releases (current, OwnerMismatch)
    Some active then check-image ((current, active, report), prepared)

# TK-VFS-PROCESS-IMAGE-001. Lifetime and generation are opaque owner
# labels. Keep process, thread, immutable file and byte count with them.
pub ProcessImage is Union
  NoProcessImage
  RunningImage : (Int, Int, Int, Int, Int, Int)
  StartingImage : ((Int, Int, Int, Int, Int, Int), Int)
  StartingProgram : (Int, Int, Int, Int, Int, Int)
  InstallingProgram : ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int))
  StartingLaunch : ((Int, Int, Int, Int, Int, Int), ((Int, Int, Int, Int, Int), Int, Int), List Int)
  RunningLaunch : ((Int, Int, Int, Int, Int, Int), List Int)
  EndedImage

match-member is fn (
  (life : Int, generation : Int, pid : Int, thread : Int, object : Int, size : Int),
  (found : Int, directory : Boolean, length : Int, mode : Int, links : Int)
) -> ProcessImage
  file is ((object > 0) and (object = found)) and (not directory)
  bytes is (size > 0) and (size = length)
  (file and bytes) and ((pid > 0) and (thread > 0))
    true then RunningImage (life, generation, pid, thread, object, size)
    false then NoProcessImage

admitted-member is fn (identity : (Int, Int, Int, Int, Int, Int), metadata : Optional (Int, Boolean, Int, Int, Int)) -> ProcessImage
  metadata
    None then NoProcessImage
    Some row then match-member (identity, row)

# The running owner has independently confirmed admission and startup.
pub slots-running-image is fn (active : Optional (Int, Int, Int, Int, Int, Int), metadata : Optional (Int, Boolean, Int, Int, Int)) -> ProcessImage
  active
    None then NoProcessImage
    Some identity then admitted-member (identity, metadata)

launch-image is fn ((identity : (Int, Int, Int, Int, Int, Int), bytes : List Int)) -> Optional (Int, Int, Int, Int, Int, Int)
  Some identity

pub slots-executable is fn (image : ProcessImage) -> Optional (Int, Int, Int, Int, Int, Int)
  absent : Optional (Int, Int, Int, Int, Int, Int) is None
  image
    RunningImage identity then Some identity
    RunningLaunch data then launch-image data
    otherwise absent

pub Replacement is Union
  NoReplacement
  PendingReplacement : ((Int, Int, Int, Int, Int, Int), ImagePreparation)

prepare-running is fn (
  (life : Int, generation : Int, pid : Int, thread : Int, object : Int, size : Int),
  (table : DescriptorTable, copy : Optional Boolean)
) -> Replacement
  saved is (life, generation, pid, thread, object, size)
  PendingReplacement (saved, slots-prepare-image (table, (Some generation, copy)))

pub slots-prepare-replacement is fn (image : ProcessImage, (table : DescriptorTable, copy : Optional Boolean)) -> Replacement
  image
    RunningImage identity then prepare-running (identity, (table, copy))
    otherwise NoReplacement

# TK-X64-EXEC-REQUEST-001. Recheck the whole owner observation before
# the first proposed release. An earlier copy cannot be rebound.
matching-copy is fn (
  (current : (Int, Int, Int, Int, Int, Int), table : DescriptorTable),
  (saved : (Int, Int, Int, Int, Int, Int), replace : Boolean)
) -> Replacement
  current = saved
    true then prepare-running (current, (table, Some replace))
    false then NoReplacement

active-replacement is fn (
  (current : (Int, Int, Int, Int, Int, Int), table : DescriptorTable),
  decision : Optional ((Int, Int, Int, Int, Int, Int), Boolean)
) -> Replacement
  decision
    None then NoReplacement
    Some copy then matching-copy ((current, table), copy)

pub slots-prepare-exec is fn (
  (image : ProcessImage, table : DescriptorTable),
  decision : Optional ((Int, Int, Int, Int, Int, Int), Boolean)
) -> Replacement
  image
    RunningImage current then active-replacement ((current, table), decision)
    otherwise NoReplacement

replacement-drops is fn ((saved : (Int, Int, Int, Int, Int, Int), prepared : ImagePreparation)) -> List (Int, Int, Int, Boolean)
  slots-image-releases prepared

pub slots-replacement-releases is fn (pending : Replacement) -> List (Int, Int, Int, Boolean)
  empty : List (Int, Int, Int, Boolean) is Empty
  pending
    NoReplacement then empty
    PendingReplacement data then replacement-drops data

# Adopt both projections together. A rejection releases nothing.
pub ImageOutcome is Union
  ImageDecision : (ProcessImage, SlotPlan)

result-image is fn ((image : ProcessImage, plan : SlotPlan)) -> ProcessImage
  image

result-slots is fn ((image : ProcessImage, plan : SlotPlan)) -> SlotPlan
  plan

pub slots-result-image is fn (outcome : ImageOutcome) -> ProcessImage
  outcome
    ImageDecision data then result-image data

pub slots-result-plan is fn (outcome : ImageOutcome) -> SlotPlan
  outcome
    ImageDecision data then result-slots data

reject-replacement is fn (image : ProcessImage, current : DescriptorTable) -> ImageOutcome
  ImageDecision (image, no-releases (current, OwnerMismatch))

# The owner decision names the admitted target and a fresh generation.
consume-image is fn (
  (identity : (Int, Int, Int, Int, Int, Int), current : DescriptorTable, plan : SlotPlan),
  (owner : Int, old : Int, target : Int, length : Int, fresh : Int)
) -> ImageOutcome
  advance-image (identity, (current, plan, owner, old, target, length, fresh))

advance-image is fn (
  (life : Int, generation : Int, pid : Int, thread : Int, object : Int, size : Int),
  (current : DescriptorTable, plan : SlotPlan, owner : Int, old : Int, target : Int, length : Int, fresh : Int)
) -> ImageOutcome
  same is (life, generation, object, size) = (owner, old, target, length)
  same and (not (fresh = generation))
    true then ImageDecision (StartingImage ((life, generation, pid, thread, object, size), fresh), plan)
    false then reject-replacement (RunningImage (life, generation, pid, thread, object, size), current)

check-replacement is fn (
  (identity : (Int, Int, Int, Int, Int, Int), current : DescriptorTable, report : SlotReport, decision : Optional (Int, Int, Int, Int, Int)),
  (saved : (Int, Int, Int, Int, Int, Int), prepared : ImagePreparation)
) -> ImageOutcome
  identity = saved
    false then reject-replacement (RunningImage identity, current)
    true then confirm-replacement (identity, (current, prepared, report, decision))

confirm-replacement is fn (
  (life : Int, generation : Int, pid : Int, thread : Int, object : Int, size : Int),
  (current : DescriptorTable, prepared : ImagePreparation, report : SlotReport, decision : Optional (Int, Int, Int, Int, Int))
) -> ImageOutcome
  plan is slots-finish-image (current, (prepared, Some generation, report))
  identity is (life, generation, pid, thread, object, size)
  slots-reply plan
    ImageReplaced then authorize-image ((identity, current, plan), decision)
    otherwise ImageDecision (RunningImage identity, plan)

authorize-image is fn (
  (identity : (Int, Int, Int, Int, Int, Int), current : DescriptorTable, plan : SlotPlan),
  decision : Optional (Int, Int, Int, Int, Int)
) -> ImageOutcome
  decision
    None then reject-replacement (RunningImage identity, current)
    Some receipt then consume-image ((identity, current, plan), receipt)

finish-running is fn (
  identity : (Int, Int, Int, Int, Int, Int),
  (current : DescriptorTable, pending : Replacement, report : SlotReport, decision : Optional (Int, Int, Int, Int, Int))
) -> ImageOutcome
  pending
    NoReplacement then reject-replacement (RunningImage identity, current)
    PendingReplacement data then check-replacement ((identity, current, report, decision), data)

pub slots-finish-replacement is fn (
  (image : ProcessImage, current : DescriptorTable),
  (pending : Replacement, report : SlotReport, decision : Optional (Int, Int, Int, Int, Int))
) -> ImageOutcome
  image
    RunningImage identity then finish-running (identity, (current, pending, report, decision))
    otherwise reject-replacement (image, current)

# TK-VFS-EXEC-STARTUP-001. Only the waiting state relates the consumed
# copy to the successor. Neither image is available for lookup here.
pub slots-startup-transition is fn (image : ProcessImage) -> Optional ((Int, Int, Int, Int, Int, Int), Int)
  absent : Optional ((Int, Int, Int, Int, Int, Int), Int) is None
  image
    StartingImage transition then Some transition
    otherwise absent

check-startup is fn (
  (life : Int, generation : Int, pid : Int, thread : Int, object : Int, size : Int),
  (fresh : Int, owner : Int, expected : Int, success : Boolean)
) -> ProcessImage
  (life = owner) and (fresh = expected)
    false then StartingImage ((life, generation, pid, thread, object, size), fresh)
    true then started-image ((life, fresh, pid, thread, object, size), success)

finish-startup is fn (
  (identity : (Int, Int, Int, Int, Int, Int), fresh : Int),
  (owner : Int, expected : Int, success : Boolean)
) -> ProcessImage
  check-startup (identity, (fresh, owner, expected, success))

started-image is fn (identity : (Int, Int, Int, Int, Int, Int), success : Boolean) -> ProcessImage
  success
    true then RunningImage identity
    false then EndedImage

pub slots-confirm-startup is fn (image : ProcessImage, receipt : (Int, Int, Boolean)) -> ProcessImage
  image
    StartingImage identity then finish-startup (identity, receipt)
    StartingProgram next then confirm-program (next, receipt)
    otherwise image

# TK-VFS-PROGRAM-IMAGE-001. The target need not be the old program.
# Carry its description through approval even if the object is unchanged.
pub ProgramChange is Union
  NoProgramChange
  PendingProgram : (((Int, Int, Int, Int, Int, Int), Int, Int, Int, Int), ImagePreparation)

valid-source? is fn (
  (life : Int, generation : Int, pid : Int, tid : Int, object : Int, size : Int),
  fresh : Int
) -> Boolean
  labels is (life > 0) and (generation > 0)
  process is (pid > 0) and (tid > 0)
  file is (object > 0) and (size > 0)
  (labels and process) and (file and ((fresh > 0) and (not (fresh = generation))))

program-generation is fn ((life : Int, generation : Int, pid : Int, tid : Int, object : Int, size : Int)) -> Int
  generation

program-change is fn (
  (image : ProcessImage, table : DescriptorTable),
  (source : (Int, Int, Int, Int, Int, Int), object : Int, description : Int, size : Int, fresh : Int)
) -> ProgramChange
  key is (source, object, description, size, fresh)
  program-current? (image, key)
    false then NoProgramChange
    true then PendingProgram (key, slots-prepare-image (table, (Some (program-generation source), Some true)))

pub slots-prepare-program is fn (
  (image : ProcessImage, table : DescriptorTable),
  entry : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, Int)
) -> ProgramChange
  entry
    None then NoProgramChange
    Some key then program-change ((image, table), key)

program-releases is fn (
  (key : ((Int, Int, Int, Int, Int, Int), Int, Int, Int, Int), prepared : ImagePreparation)
) -> List (Int, Int, Int, Boolean)
  slots-image-releases prepared

pub slots-program-releases is fn (pending : ProgramChange) -> List (Int, Int, Int, Boolean)
  none : List (Int, Int, Int, Boolean) is Empty
  pending
    NoProgramChange then none
    PendingProgram data then program-releases data

# The process owner confirms the thread-group transition before this
# image can run. Both IDs in the successor are the process ID.
wait-program is fn (
  (life : Int, generation : Int, pid : Int, tid : Int, old : Int, length : Int),
  (object : Int, size : Int, fresh : Int, plan : SlotPlan)
) -> ImageOutcome
  ImageDecision (StartingProgram (life, fresh, pid, pid, object, size), plan)

apply-program is fn (
  (image : ProcessImage, table : DescriptorTable, prepared : ImagePreparation, report : SlotReport),
  (source : (Int, Int, Int, Int, Int, Int), object : Int, description : Int, size : Int, fresh : Int)
) -> ImageOutcome
  plan is slots-finish-image (table, (prepared, Some (program-generation source), report))
  slots-reply plan
    ImageReplaced then wait-program (source, (object, size, fresh, plan))
    otherwise reject-replacement (image, table)

authorize-program is fn (
  (image : ProcessImage, table : DescriptorTable, report : SlotReport, approved : ((Int, Int, Int, Int, Int, Int), Int, Int, Int, Int)),
  (key : ((Int, Int, Int, Int, Int, Int), Int, Int, Int, Int), prepared : ImagePreparation)
) -> ImageOutcome
  (key = approved) and (program-current? (image, key))
    false then reject-replacement (image, table)
    true then apply-program ((image, table, prepared, report), key)

program-current? is fn (
  image : ProcessImage,
  (source : (Int, Int, Int, Int, Int, Int), object : Int, description : Int, size : Int, fresh : Int)
) -> Boolean
  target is ((object > 0) and (description > 0)) and (size > 0)
  slots-executable image
    Some current then (source = current) and (target and (valid-source? (source, fresh)))
    None then false

finish-program is fn (
  (image : ProcessImage, table : DescriptorTable, report : SlotReport, pending : ProgramChange),
  approved : ((Int, Int, Int, Int, Int, Int), Int, Int, Int, Int)
) -> ImageOutcome
  pending
    NoProgramChange then reject-replacement (image, table)
    PendingProgram data then authorize-program ((image, table, report, approved), data)

pub slots-finish-program is fn (
  (image : ProcessImage, table : DescriptorTable),
  (pending : ProgramChange, report : SlotReport, approved : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, Int))
) -> ImageOutcome
  approved
    None then reject-replacement (image, table)
    Some key then finish-program ((image, table, report, pending), key)

confirm-program is fn (
  (life : Int, generation : Int, pid : Int, tid : Int, object : Int, size : Int),
  (owner : Int, expected : Int, success : Boolean)
) -> ProcessImage
  identity is (life, generation, pid, tid, object, size)
  (life = owner) and (generation = expected)
    false then StartingProgram identity
    true then started-image (identity, success)

# TK-DEC-656. Prepare against an independent construction key. A
# program key alone cannot distinguish retries of the same image.
pub Installation is Union
  NoInstallation
  PendingInstallation : (ProgramChange, (Int, Int, Int, Int, Int))

installation-id? is fn (value : Int) -> Boolean
  (value > 0) and (value < 18446744073709551616)

program-lifetime is fn ((life : Int, generation : Int, pid : Int, tid : Int, object : Int, size : Int)) -> Int
  life

installation-owner? is fn (
  (owner : Int, expected : Int, first : Int, provider : Int, construction : Int),
  (source : (Int, Int, Int, Int, Int, Int), fresh : Int)
) -> Boolean
  same is (owner, expected) = (program-lifetime source, fresh)
  process is (installation-id? owner) and (installation-id? expected)
  space is (installation-id? provider) and (installation-id? construction)
  (same and process) and ((installation-id? first) and space)

prepare-installation is fn (
  (image : ProcessImage, table : DescriptorTable, space : (Int, Int, Int, Int, Int)),
  (source : (Int, Int, Int, Int, Int, Int), object : Int, description : Int, size : Int, fresh : Int)
) -> Installation
  key is (source, object, description, size, fresh)
  (installation-owner? (space, (source, fresh))) and (program-current? (image, key))
    false then NoInstallation
    true then PendingInstallation (program-change ((image, table), key), space)

pub slots-prepare-installation is fn (
  (image : ProcessImage, table : DescriptorTable),
  (proposal : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, Int), space : (Int, Int, Int, Int, Int))
) -> Installation
  proposal
    None then NoInstallation
    Some key then prepare-installation ((image, table, space), key)

installation-releases is fn ((change : ProgramChange, space : (Int, Int, Int, Int, Int))) -> List (Int, Int, Int, Boolean)
  slots-program-releases change

pub slots-installation-releases is fn (pending : Installation) -> List (Int, Int, Int, Boolean)
  empty : List (Int, Int, Int, Boolean) is Empty
  pending
    NoInstallation then empty
    PendingInstallation fields then installation-releases fields

# Only a successful program transition may consume the old table.
# A failed replay can itself return a waiting image as the original.
bind-installation is fn (
  result : ImageOutcome, (image : ProcessImage, table : DescriptorTable, space : (Int, Int, Int, Int, Int))
) -> ImageOutcome
  plan is slots-result-plan result
  slots-reply plan
    ImageReplaced then bind-waiting ((slots-result-image result, plan), (image, table, space))
    otherwise result

bind-waiting is fn (
  (image : ProcessImage, plan : SlotPlan), (original : ProcessImage, table : DescriptorTable, space : (Int, Int, Int, Int, Int))
) -> ImageOutcome
  image
    StartingProgram next then ImageDecision (InstallingProgram (next, space), plan)
    otherwise reject-replacement (original, table)

same-construction? is fn (space : (Int, Int, Int, Int, Int), observed : Optional (Int, Int, Int, Int, Int)) -> Boolean
  observed
    None then false
    Some key then space = key

finish-installation is fn (
  (change : ProgramChange, space : (Int, Int, Int, Int, Int)),
  (image : ProcessImage, table : DescriptorTable, report : SlotReport, approved : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, Int), observed : Optional (Int, Int, Int, Int, Int))
) -> ImageOutcome
  same-construction? (space, observed)
    false then reject-replacement (image, table)
    true then bind-installation (slots-finish-program ((image, table), (change, report, approved)), (image, table, space))

pub slots-finish-installation is fn (
  (image : ProcessImage, table : DescriptorTable),
  (pending : Installation, report : SlotReport, approved : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, Int), observed : Optional (Int, Int, Int, Int, Int))
) -> ImageOutcome
  pending
    NoInstallation then reject-replacement (image, table)
    PendingInstallation fields then finish-installation (fields, (image, table, report, approved, observed))

confirm-installation is fn (
  (next : (Int, Int, Int, Int, Int, Int), space : (Int, Int, Int, Int, Int)),
  (observed : (Int, Int, Int, Int, Int), success : Boolean)
) -> ProcessImage
  space = observed
    false then InstallingProgram (next, space)
    true then started-image (next, success)

pub slots-confirm-installation is fn (
  image : ProcessImage, receipt : ((Int, Int, Int, Int, Int), Boolean)
) -> ProcessImage
  image
    InstallingProgram fields then confirm-installation (fields, receipt)
    otherwise image

# TK-DEC-658. Never accept a separate entry or vector after commit.
# Keep the layout opaque here. The target checks positions, encoding
# and backing before it supplies an approved launch.
launch-payload? is fn ((initial : Int, position : Int, bytes : List Int)) -> Boolean
  valid is bytes fold true { ok, byte } ok and ((byte >= 0) and (byte <= 255))
  valid and ((not (empty? bytes)) and ((initial >= 0) and (position >= 0)))

waiting-launch is fn (
  (next : (Int, Int, Int, Int, Int, Int), space : (Int, Int, Int, Int, Int)),
  (initial : Int, position : Int, bytes : List Int)
) -> ProcessImage
  StartingLaunch (next, (space, initial, position), bytes)

attach-launch is fn (
  (image : ProcessImage, table : DescriptorTable, result : ImageOutcome),
  data : (Int, Int, List Int)
) -> ImageOutcome
  plan is slots-result-plan result
  slots-reply plan
    ImageReplaced then complete-launch ((image, table, plan), (slots-result-image result, data))
    otherwise result

complete-launch is fn (
  (image : ProcessImage, table : DescriptorTable, plan : SlotPlan),
  (next : ProcessImage, data : (Int, Int, List Int))
) -> ImageOutcome
  next
    InstallingProgram fields then ImageDecision (waiting-launch (fields, data), plan)
    otherwise reject-replacement (image, table)

commit-launch is fn (
  (image : ProcessImage, table : DescriptorTable, pending : Installation, report : SlotReport),
  (key : ((Int, Int, Int, Int, Int, Int), Int, Int, Int, Int), space : (Int, Int, Int, Int, Int), initial : Int, position : Int, bytes : List Int)
) -> ImageOutcome
  launch-payload? (initial, position, bytes)
    false then reject-replacement (image, table)
    true then attach-launch ((image, table, slots-finish-installation ((image, table), (pending, report, Some key, Some space))), (initial, position, bytes))

pub slots-finish-launch is fn (
  (image : ProcessImage, table : DescriptorTable),
  (pending : Installation, report : SlotReport, approved : Optional (((Int, Int, Int, Int, Int, Int), Int, Int, Int, Int), (Int, Int, Int, Int, Int), Int, Int, List Int))
) -> ImageOutcome
  approved
    None then reject-replacement (image, table)
    Some fields then commit-launch ((image, table, pending, report), fields)

launch-request is fn (
  (next : (Int, Int, Int, Int, Int, Int), request : ((Int, Int, Int, Int, Int), Int, Int), bytes : List Int)
) -> Optional ((Int, Int, Int, Int, Int), Int, Int)
  Some request

pub slots-launch-request is fn (image : ProcessImage) -> Optional ((Int, Int, Int, Int, Int), Int, Int)
  absent : Optional ((Int, Int, Int, Int, Int), Int, Int) is None
  image
    StartingLaunch fields then launch-request fields
    otherwise absent

publish-launch is fn (next : (Int, Int, Int, Int, Int, Int), (bytes : List Int, success : Boolean)) -> ProcessImage
  success
    false then EndedImage
    true then RunningLaunch (next, bytes)

confirm-launch is fn (
  (next : (Int, Int, Int, Int, Int, Int), request : ((Int, Int, Int, Int, Int), Int, Int), bytes : List Int),
  (observed : ((Int, Int, Int, Int, Int), Int, Int), success : Boolean)
) -> ProcessImage
  request = observed
    false then StartingLaunch (next, request, bytes)
    true then publish-launch (next, (bytes, success))

pub slots-confirm-launch is fn (
  image : ProcessImage, receipt : (((Int, Int, Int, Int, Int), Int, Int), Boolean)
) -> ProcessImage
  image
    StartingLaunch fields then confirm-launch (fields, receipt)
    otherwise image

launch-vector is fn (
  (life : Int, generation : Int, pid : Int, thread : Int, object : Int, size : Int), bytes : List Int
) -> Optional (Int, Int, List Int)
  Some (life, generation, bytes)

pub slots-launch-auxv is fn (image : ProcessImage) -> Optional (Int, Int, List Int)
  absent : Optional (Int, Int, List Int) is None
  image
    RunningLaunch fields then launch-vector fields
    otherwise absent

# TK-VFS-DESCRIPTOR-CONTROL-001. A valid request selects exactly one
# action. Inspect the live row before interpreting the action fields.
count-choice is fn (selected : Boolean) -> Int
  selected
    true then 1
    false then 0

flag-count is fn (change : Optional Boolean) -> Int
  change
    None then 0
    Some flag then 1

alias-count is fn (duplicate : Optional (Int, Boolean)) -> Int
  duplicate
    None then 0
    Some pair then 1

control-alias is fn ((table : DescriptorTable, fd : Int), (minimum : Int, flag : Boolean)) -> SlotPlan
  slots-duplicate (table, (fd, minimum, flag))

control-change is fn ((table : DescriptorTable, fd : Int), change : Optional Boolean) -> SlotPlan
  change
    None then no-releases (table, BadArgument)
    Some flag then slots-set-flag (table, (fd, flag))

control-update is fn ((table : DescriptorTable, fd : Int), (change : Optional Boolean, duplicate : Optional (Int, Boolean))) -> SlotPlan
  duplicate
    None then control-change ((table, fd), change)
    Some pair then control-alias ((table, fd), pair)

control-status is fn (table : DescriptorTable, fd : Int) -> SlotPlan
  slots-status (table, fd)
    None then no-releases (table, OwnerMismatch)
    Some value then no-releases (table, DescriptionStatus value)

control-read is fn ((table : DescriptorTable, fd : Int, id : Int, serial : Int), status : Boolean) -> SlotPlan
  status
    true then control-status (table, fd)
    false then no-releases (table, CapacityRequest (id, serial))

control-observe is fn ((table : DescriptorTable, fd : Int, id : Int, serial : Int, flag : Boolean), (read : Boolean, status : Boolean)) -> SlotPlan
  read
    true then no-releases (table, SlotFlag flag)
    false then control-read ((table, fd, id, serial), status)

control-action is fn ((table : DescriptorTable, fd : Int, id : Int, serial : Int, flag : Boolean), (read : Boolean, status : Boolean, capacity : Boolean, change : Optional Boolean, duplicate : Optional (Int, Boolean))) -> SlotPlan
  reads is ((count-choice read) + (count-choice status)) + (count-choice capacity)
  writes is (flag-count change) + (alias-count duplicate)
  (reads + writes) = 1
    false then no-releases (table, BadArgument)
    true then control-selected ((table, fd, id, serial, flag), (reads, read, status, change, duplicate))

control-selected is fn ((table : DescriptorTable, fd : Int, id : Int, serial : Int, flag : Boolean), (reads : Int, read : Boolean, status : Boolean, change : Optional Boolean, duplicate : Optional (Int, Boolean))) -> SlotPlan
  reads = 1
    true then control-observe ((table, fd, id, serial, flag), (read, status))
    false then control-update ((table, fd), (change, duplicate))

control-live is fn ((table : DescriptorTable, actions : (Boolean, Boolean, Boolean, Optional Boolean, Optional (Int, Boolean))), (fd : Int, id : Int, serial : Int, flag : Boolean)) -> SlotPlan
  control-action ((table, fd, id, serial, flag), actions)

control-slot is fn ((table : DescriptorTable, fd : Int), actions : (Boolean, Boolean, Boolean, Optional Boolean, Optional (Int, Boolean))) -> SlotPlan
  slots-entry (table, fd)
    None then no-releases (table, BadDescriptor)
    Some row then control-live ((table, actions), row)

pub slots-control is fn (table : DescriptorTable, request : Record (descriptor : Optional Int, read-flag : Boolean, write-flag : Optional Boolean, read-status : Boolean, duplicate : Optional (Int, Boolean), capacity : Boolean)) -> SlotPlan
  request descriptor
    None then no-releases (table, InvalidControlWords)
    Some fd then control-slot ((table, fd), (request read-flag, request read-status, request capacity, request write-flag, request duplicate))

# A missing decoded number represents an invalid input word. A live
# source and replacement target still need the ordinary owner checks.
pub slots-close-selected is fn (table : DescriptorTable, selected : Optional Int) -> SlotPlan
  selected
    None then no-releases (table, InvalidControlWords)
    Some fd then slots-close (table, fd)

pub slots-copy-selected is fn (table : DescriptorTable, selected : Optional Int) -> SlotPlan
  selected
    None then no-releases (table, InvalidControlWords)
    Some fd then slots-duplicate (table, (fd, 0, false))

replace-ordinary is fn ((table : DescriptorTable, source : Int, target : Int), flag : Boolean) -> SlotPlan
  flag
    true then no-releases (table, BadArgument)
    false then slots-replace (table, (source, target))

replace-with-flag is fn ((table : DescriptorTable, source : Int, target : Int), (distinct : Boolean, flag : Boolean)) -> SlotPlan
  distinct
    true then slots-replace-distinct (table, (source, target, flag))
    false then replace-ordinary ((table, source, target), flag)

replace-selected is fn ((table : DescriptorTable, source : Int, target : Int), (distinct : Boolean, close : Optional Boolean)) -> SlotPlan
  close
    None then no-releases (table, BadArgument)
    Some flag then replace-with-flag ((table, source, target), (distinct, flag))

pub slots-replace-selected is fn (table : DescriptorTable, request : Record (source : Optional Int, target : Int, distinct : Boolean, close : Optional Boolean)) -> SlotPlan
  request source
    None then no-releases (table, InvalidControlWords)
    Some fd then replace-selected ((table, fd, request target), (request distinct, request close))

# TK-VFS-DESCRIPTOR-RESULT-001. The provider owns the result encoding.
profile-limit? is fn ((limit : Int, next : Int, rows : List (Int, Int, Int, Boolean), descriptions : List (Int, Int, Int)), expected : Int) -> Boolean
  limit = expected

profile-table? is fn (current : DescriptorTable, expected : Int) -> Boolean
  current
    RetiredTable then false
    Slots data then profile-limit? (data, expected)

flag-number is fn (flag : Boolean, bit : Int) -> Optional Int
  flag
    true then Some bit
    false then Some 0

checked-number is fn ((value : Int, maximum : Int), status : Int) -> Optional Int
  missing : Optional Int is None
  (status >= 0) and (status <= maximum)
    true then Some value
    false then missing

assigned-number is fn ((table : DescriptorTable, maximum : Int), (slot : Int, description : Int, serial : Int)) -> Optional Int
  missing : Optional Int is None
  slots-status (table, slot)
    None then missing
    Some status then checked-number ((slot, maximum), status)

result-number is fn (finished : SlotPlan, codes : Record (limit : Int, last-status : Int, close-bit : Int, bad-descriptor : Int, bad-argument : Int, exhausted : Int)) -> Optional Int
  missing : Optional Int is None
  slots-reply finished
    Assigned data then assigned-number ((slots-state finished, codes last-status), data)
    KeptSlot fd then Some fd
    FlagChanged then Some 0
    SlotClosed then Some 0
    SlotFlag flag then flag-number (flag, codes close-bit)
    DescriptionStatus value then checked-number ((value, codes last-status), value)
    BadDescriptor then Some (codes bad-descriptor)
    BadArgument then Some (codes bad-argument)
    NoFreeSlot then Some (codes exhausted)
    otherwise missing

# A delegated action or a lifecycle transition has no descriptor return.
# In particular, do not release an exec-filtered slot through this path.
pub SlotCompletion is Union
  ReturnedSlot : (DescriptorTable, Int)
  WithheldSlot : DescriptorTable

returned-table is fn ((table : DescriptorTable, value : Int)) -> DescriptorTable
  table

returned-number is fn ((table : DescriptorTable, value : Int)) -> Optional Int
  Some value

pub slots-return-state is fn (completion : SlotCompletion) -> DescriptorTable
  completion
    ReturnedSlot data then returned-table data
    WithheldSlot current then current

pub slots-return-value is fn (completion : SlotCompletion) -> Optional Int
  missing : Optional Int is None
  completion
    ReturnedSlot data then returned-number data
    WithheldSlot current then missing

complete-return is fn ((current : DescriptorTable, finished : SlotPlan), number : Optional Int) -> SlotCompletion
  number
    None then WithheldSlot current
    Some value then ReturnedSlot (slots-state finished, value)

confirmed-result is fn ((current : DescriptorTable, finished : SlotPlan), codes : Record (limit : Int, last-status : Int, close-bit : Int, bad-descriptor : Int, bad-argument : Int, exhausted : Int)) -> SlotCompletion
  number is result-number (finished, codes)
  complete-return ((current, finished), number)

pub slots-return is fn ((current : DescriptorTable, plan : SlotPlan, report : SlotReport), codes : Record (limit : Int, last-status : Int, close-bit : Int, bad-descriptor : Int, bad-argument : Int, exhausted : Int)) -> SlotCompletion
  profile-table? (current, codes limit)
    false then WithheldSlot current
    true then confirmed-result ((current, slots-finish (current, (plan, report))), codes)

# TK-DEC-733. A missing owner report cannot confirm an operation
# with no acquisition. Preserve the difference from a valid close.
pub slots-range-report is fn (
  report : Record (valid : Boolean, acquired : Optional (Int, Int), releases : List (Int, Int, Int, Boolean))
) -> SlotReport
  report valid
    false then InvalidReport
    true then Recorded (report acquired, report releases)

returned-alias? is fn ((fd : Int, owner : Int, serial : Int), value : Optional Int) -> Boolean
  (serial > 1) and (value = (Some fd))

returned-edit? is fn (reply : SlotReply, value : Optional Int) -> Boolean
  reply
    Assigned fields then returned-alias? (fields, value)
    SlotClosed then value = (Some 0)
    otherwise false

pub slots-range-confirm is fn (
  plan : SlotPlan, completion : SlotCompletion
) -> Record (valid : Boolean, acquired : Optional (Int, Int), releases : List (Int, Int, Int, Boolean))
  absent : Optional (Int, Int) is None
  rows : List (Int, Int, Int, Boolean) is Empty
  same is matches-origin? (slots-return-state completion, slots-state plan)
  reply is slots-reply plan
  same and (returned-edit? (reply, slots-return-value completion))
    false then (valid is false, acquired is absent, releases is rows)
    true then (valid is true, acquired is expected-reference reply, releases is slots-releases plan)

# TK-VFS-OPEN-RESULT-001. A read may fail after slot selection.
# On any failure keep the current table and require an empty receipt.
number-count is fn (value : Optional Int) -> Int
  value
    None then 0
    Some n then 1

one-outcome? is fn (outcome : Record (copy-error : Optional Int, no-slot : Boolean, lookup-error : Optional Int, selected : Optional Int)) -> Boolean
  early is (number-count (outcome copy-error)) + (count-choice (outcome no-slot))
  late is (number-count (outcome lookup-error)) + (number-count (outcome selected))
  (early + late) = 1

nothing-changed? is fn ((acquired : Optional (Int, Int), seen : List (Int, Int, Int, Boolean))) -> Boolean
  (no-pair? acquired) and (empty? seen)

empty-report? is fn (report : SlotReport) -> Boolean
  report
    InvalidReport then false
    Recorded data then nothing-changed? data

# Only a fresh assignment or a capacity check can reach lookup.
path-failure is fn (plan : SlotPlan, outcome : Record (copy-error : Optional Int, no-slot : Boolean, lookup-error : Optional Int, selected : Optional Int)) -> Optional Int
  slots-opening plan
    Some id then outcome lookup-error
    None then early-failure (slots-reply plan, outcome copy-error)

early-failure is fn (reply : SlotReply, failure : Optional Int) -> Optional Int
  absent : Optional Int is None
  reply
    NoOpenRequest then failure
    otherwise absent

refuse-open is fn ((current : DescriptorTable, report : SlotReport), failure : Optional Int) -> SlotCompletion
  failure
    None then WithheldSlot current
    Some code then rejected-name ((current, report), code)

rejected-name is fn ((current : DescriptorTable, report : SlotReport), code : Int) -> SlotCompletion
  (code < 0) and (empty-report? report)
    true then ReturnedSlot (current, code)
    false then WithheldSlot current

# The descriptor owner confirms both exhaustion and fresh acquisitions.
finish-open? is fn (plan : SlotPlan, outcome : Record (copy-error : Optional Int, no-slot : Boolean, lookup-error : Optional Int, selected : Optional Int)) -> Boolean
  slots-reply plan
    NoFreeSlot then outcome no-slot
    Assigned data then matching-open? (opening data, outcome selected)
    otherwise false

matching-open? is fn (proposed : Optional Int, selected : Optional Int) -> Boolean
  proposed
    None then false
    Some id then selected-id? (id, selected)

selected-id? is fn (id : Int, selected : Optional Int) -> Boolean
  selected
    None then false
    Some actual then actual = id

path-result is fn ((current : DescriptorTable, plan : SlotPlan, report : SlotReport), (single : Boolean, limit : Int, failure : Optional Int)) -> SlotCompletion
  valid is single and (profile-table? (current, limit))
  valid and (current-plan? (current, plan))
    false then WithheldSlot current
    true then refuse-open ((current, report), failure)

pub slots-open-return is fn ((current : DescriptorTable, plan : SlotPlan, report : SlotReport), (outcome : Record (copy-error : Optional Int, no-slot : Boolean, lookup-error : Optional Int, selected : Optional Int), codes : Record (limit : Int, last-status : Int, close-bit : Int, bad-descriptor : Int, bad-argument : Int, exhausted : Int))) -> SlotCompletion
  single is one-outcome? outcome
  single and (finish-open? (plan, outcome))
    true then slots-return ((current, plan, report), codes)
    false then path-result ((current, plan, report), (single, codes limit, path-failure (plan, outcome)))

# TK-DEC-547. A fresh open must have returned this assignment and the
# complete proposed table, including slot flags and description status.
returned-open is fn (
  (fd : Int, owner : Int, serial : Int), completion : SlotCompletion
) -> Optional (Int, Int)
  missing : Optional (Int, Int) is None
  same is (slots-return-value completion) = (Some fd)
  fresh is (fd >= 0) and ((owner > 0) and (serial = 1))
  live is slots-reference (slots-return-state completion, fd)
  (fresh and same) and (same-pair? ((owner, serial), live))
    false then missing
    true then live

pub slots-open-reference is fn (plan : SlotPlan, completion : SlotCompletion) -> Optional (Int, Int)
  missing : Optional (Int, Int) is None
  matches is matches-origin? (slots-return-state completion, slots-state plan)
  matches and (empty? (slots-releases plan))
    false then missing
    true then fresh-reference (slots-reply plan, completion)

fresh-reference is fn (reply : SlotReply, completion : SlotCompletion) -> Optional (Int, Int)
  missing : Optional (Int, Int) is None
  reply
    Assigned fields then returned-open (fields, completion)
    otherwise missing

# TK-VFS-OPENAT-BASE-001. Use the original table for the entire lookup.
pub slots-base-reference is fn (table : DescriptorTable, requested : Optional Int) -> Optional (Int, Int)
  missing : Optional (Int, Int) is None
  requested
    None then missing
    Some fd then slots-reference (table, fd)

base-observation? is fn (reference : Optional (Int, Int), object : Optional Int) -> Boolean
  object
    None then no-pair? reference
    Some id then (id > 0) and (not (no-pair? reference))

active-table? is fn (table : DescriptorTable) -> Boolean
  table
    RetiredTable then false
    Slots data then true

pub slots-base-response is fn ((table : DescriptorTable, requested : Optional Int), (reference : Optional (Int, Int), object : Optional Int)) -> Record (descriptor : Optional Int, object : Optional Int)
  absent : Optional Int is None
  expected is slots-base-reference (table, requested)
  same is (active-table? table) and (same-reference? (expected, reference))
  same and (base-observation? (reference, object))
    true then (descriptor is requested, object is object)
    false then (descriptor is absent, object is absent)

# TK-VFS-DESCRIPTOR-HANDOFF-001. Discard every provisional assignment
# on the first failure. Never expose the prefix as a completed table.
pub SlotHandoff is Union
  InstalledSlots : DescriptorTable
  OriginalSlots : DescriptorTable

PendingSlots is Union
  Installing : (DescriptorTable, List (Int, Int))
  InstallFailed

pristine? is fn ((limit : Int, next : Int, rows : List (Int, Int, Int, Boolean), descriptions : List (Int, Int, Int)), expected : Int) -> Boolean
  fresh is (next = 1) and ((empty? rows) and (empty? descriptions))
  fresh and (limit = expected)

handoff-ready? is fn (original : DescriptorTable, limit : Int) -> Boolean
  original
    RetiredTable then false
    Slots data then pristine? (data, limit)

adopt-reference is fn ((table : DescriptorTable, status : Int), (pair : (Int, Int), rest : List (Int, Int))) -> PendingSlots
  plan is slots-open (table, (false, status))
  checked is slots-finish (table, (plan, slots-report (Some pair)))
  slots-reply checked
    Assigned row then Installing (slots-state checked, rest)
    otherwise InstallFailed

adopt-next is fn ((table : DescriptorTable, receipts : List (Int, Int)), status : Int) -> PendingSlots
  receipts
    Empty then InstallFailed
    Entry (pair, rest) then adopt-reference ((table, status), (pair, rest))

adopt-status is fn (pending : PendingSlots, status : Int) -> PendingSlots
  pending
    InstallFailed then InstallFailed
    Installing data then adopt-next (data, status)

adopt-all is fn (original : DescriptorTable, (statuses : List Int, receipts : List (Int, Int))) -> SlotHandoff
  start is Installing (original, receipts)
  final is statuses fold start { pending, word } adopt-status (pending, word)
  final
    InstallFailed then OriginalSlots original
    Installing data then install-complete (original, data)

install-complete is fn (original : DescriptorTable, (table : DescriptorTable, rest : List (Int, Int))) -> SlotHandoff
  empty? rest
    true then InstalledSlots table
    false then OriginalSlots original

pub slots-handoff is fn ((original : DescriptorTable, limit : Int), (statuses : List Int, receipts : List (Int, Int))) -> SlotHandoff
  count is entry-count statuses
  enough is (count > 0) and (count <= limit)
  valid is enough and (count = (entry-count receipts))
  valid and (handoff-ready? (original, limit))
    true then adopt-all (original, (statuses, receipts))
    false then OriginalSlots original

pub slots-after-handoff is fn (result : SlotHandoff) -> DescriptorTable
  result
    OriginalSlots original then original
    InstalledSlots table then table

pub slots-handoff-reference is fn (result : SlotHandoff, fd : Int) -> Optional (Int, Int)
  absent : Optional (Int, Int) is None
  result
    OriginalSlots original then absent
    InstalledSlots table then slots-reference (table, fd)

# TK-VFS-INHERITED-OBSERVATION-001. Retain the initial identities and
# statuses, never the old slot references, for this table's lifetime.
inherited-rows is fn ((limit : Int, next : Int, rows : List (Int, Int, Int, Boolean), descriptions : List (Int, Int, Int)), expected : Int) -> List (Int, Int)
  empty : List (Int, Int) is Empty
  limit = expected
    false then empty
    true then descriptions fold empty { result, (id, fresh, status) } result append (id, status)

installed-owners is fn (table : DescriptorTable, expected : Int) -> List (Int, Int)
  empty : List (Int, Int) is Empty
  table
    RetiredTable then empty
    Slots data then inherited-rows (data, expected)

pub slots-inherited-descriptions is fn (result : SlotHandoff, expected : Int) -> List (Int, Int)
  empty : List (Int, Int) is Empty
  result
    OriginalSlots original then empty
    InstalledSlots table then installed-owners (table, expected)

unobserved is fn (missing : Boolean) -> Record (missing : Boolean, owner : Optional (Int, Int))
  absent : Optional (Int, Int) is None
  (missing is missing, owner is absent)

live-owner is fn ((id : Int, serial : Int), status : Optional Int) -> Record (missing : Boolean, owner : Optional (Int, Int))
  status
    None then unobserved false
    Some word then (missing is false, owner is Some (id, word))

observed-owner is fn ((table : DescriptorTable, fd : Int), seen : Optional (Int, Int)) -> Record (missing : Boolean, owner : Optional (Int, Int))
  seen
    None then unobserved true
    Some pair then live-owner (pair, slots-status (table, fd))

selected-owner is fn (table : DescriptorTable, (selected : Optional Int, seen : Optional (Int, Int))) -> Record (missing : Boolean, owner : Optional (Int, Int))
  selected
    None then unobserved false
    Some fd then observed-owner ((table, fd), seen)

pub slots-observe-description is fn ((table : DescriptorTable, limit : Int), (selected : Optional Int, seen : Optional (Int, Int))) -> Record (missing : Boolean, owner : Optional (Int, Int))
  matches is same-reference? (slots-base-reference (table, selected), seen)
  (profile-table? (table, limit)) and matches
    false then unobserved false
    true then selected-owner (table, (selected, seen))

# Forward only a confirmed live serial for either a seek or a read.
pub slots-seek-source is fn ((table : DescriptorTable, limit : Int), (selected : Optional Int, seen : Optional (Int, Int))) -> Record (missing : Boolean, owner : Optional (Int, Int), reference : Optional (Int, Int))
  absent : Optional (Int, Int) is None
  result is slots-observe-description ((table, limit), (selected, seen))
  result owner
    None then (missing is result missing, owner is absent, reference is absent)
    Some pair then (missing is false, owner is Some pair, reference is seen)

# A read also carries the descriptor selected by the decoded arguments.
pub slots-io-source is fn ((table : DescriptorTable, limit : Int), (selected : Optional Int, seen : Optional (Int, Int))) -> Record (descriptor : Optional Int, missing : Boolean, owner : Optional (Int, Int), reference : Optional (Int, Int))
  observed is slots-seek-source ((table, limit), (selected, seen))
  (descriptor is selected, missing is observed missing, owner is observed owner, reference is observed reference)

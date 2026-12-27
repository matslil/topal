use language (version is v0.1)

# TK-VFS-IMMUTABLE-READ-001. One serialized owner, one immutable backing.
# The owner retains only the returned state. Numbers carry no authority.
# Fields are description, metadata, bytes, position, next serial, live
# serials, signed offset maximum and transfer quantum.
pub FileDescription is Union
  LiveFile : (Int, (Int, Boolean, Int, Int, Int), List Int, Int, Int, List Int, Int, Int)
  InactiveFile

pub FileReply is Union
  FileReference : (Int, Int)
  # FileData reports the read offset, returned bytes and shared position.
  FileData : (Int, List Int, Int)
  FilePosition : Int
  FileClosed
  FileReleased
  InvalidBacking
  NoFileReference
  InvalidFileInterval
  InvalidFileSeek
  TransferRefused
  NoFileExtent
  UnconfirmedFileRead

pub FileTransition is Union
  FileResult : (FileDescription, FileReply)

extract-state is fn ((state : FileDescription, reply : FileReply)) -> FileDescription
  state

extract-reply is fn ((state : FileDescription, reply : FileReply)) -> FileReply
  reply

pub file-state is fn (result : FileTransition) -> FileDescription
  result
    FileResult data then extract-state data

pub file-reply is fn (result : FileTransition) -> FileReply
  result
    FileResult data then extract-reply data

# TK-VFS-SNAPSHOT-FILE-001. Validate the entire backing before selecting
# the reported length. Only the snapshot entry point can request zero
# for a nonempty backing.
reported-size is fn (snapshot : Boolean, length : Int) -> Int
  snapshot
    true then 0
    false then length

file-size is fn ((object : Int, directory : Boolean, size : Int, mode : Int, links : Int)) -> Int
  size

start-file is fn ((id : Int, maximum : Int, quantum : Int, bytes : List Int, snapshot : Boolean), (object : Int, directory : Boolean, size : Int, mode : Int, links : Int)) -> FileTransition
  empty : List Int is Empty
  regular is ((object > 0) and (not directory)) and (links = 1)
  mode-fits is (mode >= 0) and (mode < 4096)
  valid is bytes fold (regular and mode-fits) { ok, b } ok and ((b >= 0) and (b <= 255))
  length is (size = (entry-count bytes)) and (size <= maximum)
  facts is (object, directory, reported-size (snapshot, size), mode, links)
  (valid and length) and ((id > 0) and (quantum > 0))
    true then FileResult (LiveFile (id, facts, bytes, 0, 2, empty append 1, maximum, quantum), FileReference (id, 1))
    false then FileResult (InactiveFile, InvalidBacking)

open-backing is fn ((id : Int, maximum : Int, quantum : Int), (facts : (Int, Boolean, Int, Int, Int), contents : Optional List Int)) -> FileTransition
  contents
    None then FileResult (InactiveFile, InvalidBacking)
    Some bytes then start-file ((id, maximum, quantum, bytes, false), facts)

# Caller has checked read access and pinned both inputs to the same view.
pub file-open is fn ((id : Int, maximum : Int, quantum : Int), (metadata : Optional (Int, Boolean, Int, Int, Int), contents : Optional List Int)) -> FileTransition
  metadata
    None then FileResult (InactiveFile, InvalidBacking)
    Some facts then open-backing ((id, maximum, quantum), (facts, contents))

start-snapshot is fn ((maximum : Int, quantum : Int), (id : Int, object : Int, bytes : List Int)) -> FileTransition
  empty? bytes
    true then FileResult (InactiveFile, InvalidBacking)
    false then start-file ((id, maximum, quantum, bytes, true), (object, false, entry-count bytes, 256, 1))

# The authorizing owner supplies one description, object and payload.
pub file-open-snapshot is fn (limits : (Int, Int), selected : Optional (Int, Int, List Int)) -> FileTransition
  selected
    None then FileResult (InactiveFile, NoFileReference)
    Some data then start-snapshot (limits, data)

ReadCheck is Union
  ConfirmLength : Optional Int
  CheckCapacity : Optional Int
  SnapshotCapacity : Optional Int

FileAction is Union
  ShareFile
  ReleaseFile
  ReadFile : (Optional Int, Int, ReadCheck)
  SeekStart : Int
  SeekCurrent : Int
  SeekEnd : Int
  SeekData : Int
  SeekHole : Int
  UnsupportedSeek

release is fn ((id : Int, facts : (Int, Boolean, Int, Int, Int), bytes : List Int, position : Int, next : Int, live : List Int, maximum : Int, quantum : Int), serial : Int) -> FileTransition
  remaining is live select { item } not (item = serial)
  empty? remaining
    true then FileResult (InactiveFile, FileReleased)
    false then FileResult (LiveFile (id, facts, bytes, position, next, remaining, maximum, quantum), FileClosed)

smaller is fn (a : Int, b : Int) -> Int
  a < b
    true then a
    false then b

# TK-VFS-READ-COUNT-001. The owner checks the complete interval first.
# Each input here is nonnegative. Subtraction is exact, even past EOF.
pub file-read-size is fn ((size : Int, offset : Int, count : Int, limit : Int)) -> Int
  remaining is size - offset
  remaining > 0
    true then smaller (smaller (count, limit), remaining)
    false then 0

confirmed-length? is fn (amount : Int, confirmation : Optional Int) -> Boolean
  confirmation
    None then false
    Some delivered then delivered = amount

fits-capacity? is fn (amount : Int, capacity : Optional Int) -> Boolean
  capacity
    None then false
    Some available then available >= amount

confirmed? is fn (amount : Int, check : ReadCheck) -> Boolean
  check
    ConfirmLength length then confirmed-length? (amount, length)
    CheckCapacity capacity then fits-capacity? (amount, capacity)
    SnapshotCapacity capacity then fits-capacity? (amount, capacity)

capacity-refusal is fn (capacity : Optional Int) -> FileReply
  capacity
    None then UnconfirmedFileRead
    Some available then measured-refusal available

measured-refusal is fn (available : Int) -> FileReply
  available < 0
    true then UnconfirmedFileRead
    false then TransferRefused

read-refusal is fn (check : ReadCheck) -> FileReply
  check
    ConfirmLength length then TransferRefused
    CheckCapacity capacity then capacity-refusal capacity
    SnapshotCapacity capacity then capacity-refusal capacity

# A positional operation never installs an offset into the description.
after-read is fn ((sequential : Boolean, position : Int, amount : Int)) -> Int
  sequential
    true then position + amount
    false then position

delivered is fn ((id : Int, facts : (Int, Boolean, Int, Int, Int), bytes : List Int, position : Int, next : Int, live : List Int, maximum : Int, quantum : Int), (sequential : Boolean, offset : Int, amount : Int)) -> FileTransition
  data is bytes select-index (offset .. (offset + amount))
  changed is after-read (sequential, position, amount)
  state is LiveFile (id, facts, bytes, changed, next, live, maximum, quantum)
  FileResult (state, FileData (offset, data, changed))

nonempty is fn (row : (Int, (Int, Boolean, Int, Int, Int), List Int, Int, Int, List Int, Int, Int), (sequential : Boolean, offset : Int, amount : Int, confirmation : ReadCheck)) -> FileTransition
  confirmed? (amount, confirmation)
    false then FileResult (LiveFile row, read-refusal confirmation)
    true then delivered (row, (sequential, offset, amount))

complete is fn ((id : Int, facts : (Int, Boolean, Int, Int, Int), bytes : List Int, position : Int, next : Int, live : List Int, maximum : Int, quantum : Int), (sequential : Boolean, offset : Int, amount : Int, confirmation : ReadCheck)) -> FileTransition
  empty : List Int is Empty
  row is (id, facts, bytes, position, next, live, maximum, quantum)
  offered is offered-size ((file-size facts, amount), confirmation)
  amount = 0
    true then FileResult (LiveFile row, FileData (offset, empty, position))
    false then nonempty (row, (sequential, offset, offered, confirmation))

# TK-VFS-IMMUTABLE-WINDOW-001. A positional view of retained metadata.
# No application destination, shared position change or reference grant.
window-data is fn (
  (bytes : List Int, maximum : Int, limit : Int),
  (offset : Int, count : Int)
) -> Optional List Int
  absent : Optional List Int is None
  bounded is (limit > 0) and (count <= limit)
  bounded and (file-advance-fits? (offset, count, maximum))
    false then absent
    true then window-slice ((bytes, limit), (offset, count))

window-slice is fn ((bytes : List Int, limit : Int), (offset : Int, count : Int)) -> Optional List Int
  empty : List Int is Empty
  amount is file-read-size (entry-count bytes, offset, count, limit)
  amount = 0
    true then Some empty
    false then Some (bytes select-index (offset .. (offset + amount)))

window-file is fn (
  (id : Int, facts : (Int, Boolean, Int, Int, Int), bytes : List Int, position : Int, next : Int, live : List Int, maximum : Int, quantum : Int),
  (reference : (Int, Int), limit : Int, request : (Int, Int, Int, Int, Int))
) -> Optional List Int
  absent : Optional List Int is None
  selected is window-reference? ((id, live), reference)
  regular is (file-size facts) = (entry-count bytes)
  selected and regular
    false then absent
    true then window-match ((id, file-object facts, bytes, maximum, limit), request)

window-reference? is fn ((id : Int, live : List Int), (owner : Int, serial : Int)) -> Boolean
  live-reference? (id, live, owner, serial)

window-match is fn (
  (id : Int, actual : Optional Int, bytes : List Int, maximum : Int, limit : Int),
  (tag : Int, object : Int, description : Int, offset : Int, count : Int)
) -> Optional List Int
  absent : Optional List Int is None
  (id = description) and (actual = (Some object))
    false then absent
    true then window-data ((bytes, maximum, limit), (offset, count))

window-request is fn (
  state : FileDescription, (reference : (Int, Int), limit : Int, ticket : (Int, Int, Int, Int, Int))
) -> Optional List Int
  absent : Optional List Int is None
  state
    InactiveFile then absent
    LiveFile row then window-file (row, (reference, limit, ticket))

pub file-window is fn (
  state : FileDescription, (reference : (Int, Int), limit : Int, ticket : Optional (Int, Int, Int, Int, Int))
) -> Record (ticket : Optional (Int, Int, Int, Int, Int), bytes : Optional List Int)
  absent : Optional List Int is None
  ticket
    None then (ticket is ticket, bytes is absent)
    Some request then (ticket is ticket, bytes is window-request (state, (reference, limit, request)))

# TK-VFS-IMMUTABLE-SEEK-001. The addition can require one more bit
# than either argument. The same predicate admits a full read interval.
distance-fits? is fn ((origin : Int, amount : Int, maximum : Int)) -> Boolean
  amount >= 0
    true then (origin + amount) <= maximum
    false then false

pub file-advance-fits? is fn ((origin : Int, amount : Int, maximum : Int)) -> Boolean
  origin >= 0
    true then distance-fits? (origin, amount, maximum)
    false then false

pub file-retreat-fits? is fn ((origin : Int, amount : Int)) -> Boolean
  amount >= 0
    true then amount <= origin
    false then false

seek-fits? is fn ((origin : Int, delta : Int, maximum : Int)) -> Boolean
  delta < 0
    true then file-retreat-fits? (origin, 0 - delta)
    false then file-advance-fits? (origin, delta, maximum)

seek-to is fn ((id : Int, facts : (Int, Boolean, Int, Int, Int), bytes : List Int, position : Int, next : Int, live : List Int, maximum : Int, quantum : Int), (origin : Int, delta : Int)) -> FileTransition
  target is origin + delta
  seek-fits? (origin, delta, maximum)
    true then FileResult (LiveFile (id, facts, bytes, target, next, live, maximum, quantum), FilePosition target)
    false then FileResult (LiveFile (id, facts, bytes, position, next, live, maximum, quantum), InvalidFileSeek)

# TK-VFS-IMMUTABLE-EXTENT-001. Every retained byte is data.
pub file-extent-present? is fn ((offset : Int, length : Int)) -> Boolean
  offset >= 0
    true then offset < length
    false then false

extent-target is fn ((offset : Int, length : Int, hole : Boolean)) -> Int
  hole
    true then length
    false then offset

seek-extent is fn (row : (Int, (Int, Boolean, Int, Int, Int), List Int, Int, Int, List Int, Int, Int), (offset : Int, length : Int, hole : Boolean)) -> FileTransition
  file-extent-present? (offset, length)
    false then FileResult (LiveFile row, NoFileExtent)
    true then seek-to (row, (0, extent-target (offset, length, hole)))

# Only a nonempty snapshot can offer data at reported size zero.
# Preserve the positive amount at zero capacity so the existing check
# reports refusal. A shorter offer still needs an exact byte receipt.
snapshot-prefix is fn (amount : Int, capacity : Optional Int) -> Int
  capacity
    None then amount
    Some limit then positive-prefix (amount, limit)

positive-prefix is fn (amount : Int, limit : Int) -> Int
  limit > 0
    true then smaller (amount, limit)
    false then amount

offered-size is fn ((size : Int, amount : Int), check : ReadCheck) -> Int
  size = 0
    true then snapshot-amount (amount, check)
    false then amount

snapshot-amount is fn (amount : Int, check : ReadCheck) -> Int
  check
    CheckCapacity capacity then snapshot-prefix (amount, capacity)
    SnapshotCapacity capacity then snapshot-prefix (amount, capacity)
    ConfirmLength length then amount

# TK-VFS-SNAPSHOT-TRANSFER-001. A generated file can supply several
# bounded pieces to one call. Its logical count still ends at EOF.
read-amount is fn ((length : Int, offset : Int, count : Int, quantum : Int), check : ReadCheck) -> Int
  check
    SnapshotCapacity capacity then file-read-size (length, offset, count, length)
    otherwise file-read-size (length, offset, count, quantum)

# Validate the full interval even when a short read or EOF will follow.
read-bytes is fn ((id : Int, facts : (Int, Boolean, Int, Int, Int), bytes : List Int, position : Int, next : Int, live : List Int, maximum : Int, quantum : Int), (sequential : Boolean, offset : Int, count : Int, confirmation : ReadCheck)) -> FileTransition
  row is (id, facts, bytes, position, next, live, maximum, quantum)
  file-advance-fits? (offset, count, maximum)
    false then FileResult (LiveFile row, InvalidFileInterval)
    true then complete (row, (sequential, offset, read-amount ((entry-count bytes, offset, count, quantum), confirmation), confirmation))

choose-position is fn ((id : Int, facts : (Int, Boolean, Int, Int, Int), bytes : List Int, position : Int, next : Int, live : List Int, maximum : Int, quantum : Int), (supplied : Optional Int, count : Int, confirmation : ReadCheck)) -> FileTransition
  row is (id, facts, bytes, position, next, live, maximum, quantum)
  supplied
    None then read-bytes (row, (true, position, count, confirmation))
    Some offset then read-bytes (row, (false, offset, count, confirmation))

apply-live is fn ((id : Int, facts : (Int, Boolean, Int, Int, Int), bytes : List Int, position : Int, next : Int, live : List Int, maximum : Int, quantum : Int), (serial : Int, action : FileAction)) -> FileTransition
  row is (id, facts, bytes, position, next, live, maximum, quantum)
  action
    ShareFile then FileResult (LiveFile (id, facts, bytes, position, next + 1, live append next, maximum, quantum), FileReference (id, next))
    ReleaseFile then release (row, serial)
    ReadFile request then choose-position (row, request)
    SeekStart delta then seek-to (row, (0, delta))
    SeekCurrent delta then seek-to (row, (position, delta))
    SeekEnd delta then seek-to (row, (file-size facts, delta))
    SeekData offset then seek-extent (row, (offset, file-size facts, false))
    SeekHole offset then seek-extent (row, (offset, file-size facts, true))
    UnsupportedSeek then FileResult (LiveFile row, InvalidFileSeek)

live-reference? is fn ((id : Int, live : List Int, owner : Int, serial : Int)) -> Boolean
  (owner = id) and (live contains-entry serial)

act is fn ((id : Int, facts : (Int, Boolean, Int, Int, Int), bytes : List Int, position : Int, next : Int, live : List Int, maximum : Int, quantum : Int), (owner : Int, serial : Int, action : FileAction)) -> FileTransition
  row is (id, facts, bytes, position, next, live, maximum, quantum)
  live-reference? (id, live, owner, serial)
    false then FileResult (LiveFile row, NoFileReference)
    true then apply-live (row, (serial, action))

apply-action is fn ((state : FileDescription, action : FileAction), (owner : Int, serial : Int)) -> FileTransition
  state
    InactiveFile then FileResult (state, NoFileReference)
    LiveFile row then act (row, (owner, serial, action))

# TK-VFS-IMMUTABLE-METADATA-001. Observe only this retained description.
observe-file is fn ((id : Int, facts : (Int, Boolean, Int, Int, Int), bytes : List Int, position : Int, next : Int, live : List Int, maximum : Int, quantum : Int), (owner : Int, serial : Int)) -> Optional (Int, Boolean, Int, Int, Int)
  absent : Optional (Int, Boolean, Int, Int, Int) is None
  live-reference? (id, live, owner, serial)
    true then Some facts
    false then absent

pub file-metadata is fn (state : FileDescription, reference : (Int, Int)) -> Optional (Int, Boolean, Int, Int, Int)
  absent : Optional (Int, Boolean, Int, Int, Int) is None
  state
    InactiveFile then absent
    LiveFile row then observe-file (row, reference)

# TK-X64-ELF-LOAD-INPUT-001. Bind the length to the live description
# that supplies positional views. A reported snapshot size may differ.
measured-file is fn (
  (id : Int, facts : (Int, Boolean, Int, Int, Int), bytes : List Int, position : Int, next : Int, live : List Int, maximum : Int, quantum : Int),
  reference : (Int, Int)
) -> Optional (Int, Int, Int)
  absent : Optional (Int, Int, Int) is None
  current is window-reference? ((id, live), reference)
  current and ((file-size facts) = (entry-count bytes))
    false then absent
    true then measured-size (id, facts)

measured-size is fn (id : Int, (object : Int, directory : Boolean, size : Int, mode : Int, links : Int)) -> Optional (Int, Int, Int)
  Some (object, id, size)

pub file-version-size is fn (state : FileDescription, reference : (Int, Int)) -> Optional (Int, Int, Int)
  absent : Optional (Int, Int, Int) is None
  state
    InactiveFile then absent
    LiveFile row then measured-file (row, reference)

pub file-duplicate is fn (state : FileDescription, reference : (Int, Int)) -> FileTransition
  apply-action ((state, ShareFile), reference)

pub file-close is fn (state : FileDescription, reference : (Int, Int)) -> FileTransition
  apply-action ((state, ReleaseFile), reference)

# The target selects an origin. All routes check the reference first.
pub file-seek-start is fn (state : FileDescription, (reference : (Int, Int), delta : Int)) -> FileTransition
  apply-action ((state, SeekStart delta), reference)

pub file-seek-current is fn (state : FileDescription, (reference : (Int, Int), delta : Int)) -> FileTransition
  apply-action ((state, SeekCurrent delta), reference)

pub file-seek-end is fn (state : FileDescription, (reference : (Int, Int), delta : Int)) -> FileTransition
  apply-action ((state, SeekEnd delta), reference)

pub file-seek-data is fn (state : FileDescription, (reference : (Int, Int), offset : Int)) -> FileTransition
  apply-action ((state, SeekData offset), reference)

pub file-seek-hole is fn (state : FileDescription, (reference : (Int, Int), offset : Int)) -> FileTransition
  apply-action ((state, SeekHole offset), reference)

pub file-unsupported-seek is fn (state : FileDescription, reference : (Int, Int)) -> FileTransition
  apply-action ((state, UnsupportedSeek), reference)

negative-offset? is fn (supplied : Optional Int) -> Boolean
  supplied
    None then false
    Some offset then offset < 0

checked-read is fn (state : FileDescription, (reference : (Int, Int), supplied : Optional Int, count : Int, check : ReadCheck)) -> FileTransition
  negative-offset? supplied
    true then FileResult (state, InvalidFileInterval)
    false then apply-action ((state, ReadFile (supplied, count, check)), reference)

# No supplied offset means a sequential read. Confirmation models delivery.
pub file-read is fn (state : FileDescription, (reference : (Int, Int), supplied : Optional Int, count : Int, confirmation : Optional Int)) -> FileTransition
  checked-read (state, (reference, supplied, count, ConfirmLength confirmation))

# TK-VFS-DESCRIPTOR-OWNERS-001. A missing slot never selects a default
# reference. Resolve before checking a sequential request or delivering data.
pub file-open-slot is fn ((proposed : Optional Int, maximum : Int, quantum : Int), backing : (Optional (Int, Boolean, Int, Int, Int), Optional List Int)) -> FileTransition
  proposed
    None then FileResult (InactiveFile, NoFileReference)
    Some id then file-open ((id, maximum, quantum), backing)

pub file-copy-slot is fn (state : FileDescription, selected : Optional (Int, Int)) -> FileTransition
  selected
    None then FileResult (state, NoFileReference)
    Some pair then file-duplicate (state, pair)

pub file-close-slot is fn (state : FileDescription, selected : Optional (Int, Int)) -> FileTransition
  selected
    None then FileResult (state, NoFileReference)
    Some pair then file-close (state, pair)

pub file-read-slot is fn (state : FileDescription, (selected : Optional (Int, Int), count : Int, confirmation : Optional Int)) -> FileTransition
  sequential : Optional Int is None
  selected
    None then FileResult (state, NoFileReference)
    Some pair then file-read (state, (pair, sequential, count, confirmation))

acquired-reference is fn (reply : FileReply) -> Optional (Int, Int)
  missing : Optional (Int, Int) is None
  reply
    FileReference pair then Some pair
    otherwise missing

pub file-acquired is fn (transition : FileTransition) -> Optional (Int, Int)
  acquired-reference (file-reply transition)

released-reference is fn (reply : FileReply) -> Optional Boolean
  missing : Optional Boolean is None
  reply
    FileClosed then Some false
    FileReleased then Some true
    otherwise missing

pub file-release-outcome is fn (transition : FileTransition) -> Optional Boolean
  released-reference (file-reply transition)

# TK-VFS-OPENAT-BASE-001. A regular file can be a live but unsuitable base.
file-object is fn ((id : Int, directory : Boolean, size : Int, mode : Int, links : Int)) -> Optional Int
  Some id

observed-object is fn (facts : Optional (Int, Boolean, Int, Int, Int)) -> Optional Int
  missing : Optional Int is None
  facts
    None then missing
    Some row then file-object row

# TK-VFS-STAT-AT-001. Keep the complete owner observation for empty names.
pub file-slot-metadata is fn (state : FileDescription, selected : Optional (Int, Int)) -> Optional (Int, Boolean, Int, Int, Int)
  missing : Optional (Int, Boolean, Int, Int, Int) is None
  selected
    None then missing
    Some reference then file-metadata (state, reference)

pub file-object-slot is fn (state : FileDescription, selected : Optional (Int, Int)) -> Optional Int
  observed-object (file-slot-metadata (state, selected))

# TK-VFS-DESCRIPTOR-HANDOFF-001. The sole prelude owner offers its
# existing description. Only the table's matching confirmation moves it.
pub FileHandoff is Union
  RetainedFile : FileDescription
  OfferedFile : (FileDescription, Int)

handoff-object? is fn (actual : (Int, Boolean, Int, Int, Int), expected : Optional (Int, Boolean, Int, Int, Int)) -> Boolean
  expected
    None then false
    Some row then row = actual

handoff-file? is fn ((id : Int, facts : (Int, Boolean, Int, Int, Int), bytes : List Int, position : Int, next : Int, live : List Int, maximum : Int, quantum : Int), (owner : Int, serial : Int, expected : Optional (Int, Boolean, Int, Int, Int))) -> Boolean
  initial is ((next = 2) and (serial = 1)) and ((entry-count live) = 1)
  current is live-reference? (id, live, owner, serial)
  (initial and current) and (handoff-object? (facts, expected))

sole-file? is fn ((state : FileDescription, expected : Optional (Int, Boolean, Int, Int, Int)), (owner : Int, serial : Int)) -> Boolean
  state
    InactiveFile then false
    LiveFile row then handoff-file? (row, (owner, serial, expected))

pub file-prepare-handoff is fn ((state : FileDescription, reference : (Int, Int)), (target : Int, expected : Optional (Int, Boolean, Int, Int, Int))) -> FileHandoff
  (target > 0) and (sole-file? ((state, expected), reference))
    true then OfferedFile (state, target)
    false then RetainedFile state

offered-reference is fn ((state : FileDescription, target : Int)) -> Optional (Int, Int)
  Some (target, 1)

pub file-handoff-reference is fn (handoff : FileHandoff) -> Optional (Int, Int)
  absent : Optional (Int, Int) is None
  handoff
    RetainedFile state then absent
    OfferedFile data then offered-reference data

move-description is fn ((id : Int, facts : (Int, Boolean, Int, Int, Int), bytes : List Int, position : Int, next : Int, live : List Int, maximum : Int, quantum : Int), target : Int) -> FileDescription
  LiveFile (target, facts, bytes, position, next, live, maximum, quantum)

move-file is fn (state : FileDescription, target : Int) -> FileDescription
  state
    InactiveFile then state
    LiveFile row then move-description (row, target)

match-offer is fn ((state : FileDescription, target : Int), pair : (Int, Int)) -> FileDescription
  pair = (target, 1)
    true then move-file (state, target)
    false then state

finish-offer is fn ((state : FileDescription, target : Int), confirmed : Optional (Int, Int)) -> FileDescription
  confirmed
    None then state
    Some pair then match-offer ((state, target), pair)

pub file-finish-handoff is fn (handoff : FileHandoff, confirmed : Optional (Int, Int)) -> FileDescription
  handoff
    RetainedFile state then state
    OfferedFile data then finish-offer (data, confirmed)

# Require a single choice before asking the owner to change position.
SeekChoice is Union
  NoChoice
  Chosen : FileAction
  Conflicting

add-choice is fn (choices : SeekChoice, action : FileAction) -> SeekChoice
  choices
    NoChoice then Chosen action
    otherwise Conflicting

include-seek is fn (choices : SeekChoice, (selected : Boolean, action : FileAction)) -> SeekChoice
  selected
    true then add-choice (choices, action)
    false then choices

select-seek is fn (request : Record (reference : Optional (Int, Int), offset : Int, start : Boolean, current : Boolean, end : Boolean, data : Boolean, hole : Boolean)) -> SeekChoice
  offset is request offset
  a is include-seek (NoChoice, (request start, SeekStart offset))
  b is include-seek (a, (request current, SeekCurrent offset))
  c is include-seek (b, (request end, SeekEnd offset))
  d is include-seek (c, (request data, SeekData offset))
  include-seek (d, (request hole, SeekHole offset))

apply-selected-seek is fn (state : FileDescription, (reference : (Int, Int), selected : SeekChoice)) -> FileTransition
  selected
    Chosen action then apply-action ((state, action), reference)
    otherwise FileResult (state, NoFileReference)

pub file-seek-slot is fn (state : FileDescription, request : Record (reference : Optional (Int, Int), offset : Int, start : Boolean, current : Boolean, end : Boolean, data : Boolean, hole : Boolean)) -> FileTransition
  request reference
    None then FileResult (state, NoFileReference)
    Some pair then apply-selected-seek (state, (pair, select-seek request))

seek-report is fn (reply : FileReply) -> Record (position : Optional Int, invalid : Boolean, no-extent : Boolean)
  missing : Optional Int is None
  reply
    FilePosition value then (position is Some value, invalid is false, no-extent is false)
    InvalidFileSeek then (position is missing, invalid is true, no-extent is false)
    NoFileExtent then (position is missing, invalid is false, no-extent is true)
    otherwise (position is missing, invalid is false, no-extent is false)

pub file-seek-outcome is fn (transition : FileTransition) -> Record (position : Optional Int, invalid : Boolean, no-extent : Boolean)
  seek-report (file-reply transition)

# TK-VFS-IMMUTABLE-DELIVERY-001. A prepared transition is private to
# one serialized call. Only file-finish-read returns its committed state.
pub FileReadStage is Union
  StagedRead : (FileDescription, FileTransition, Optional (Int, Int), Optional Int, Int)

pub FileReadCompletion is Union
  CompletedRead : (FileTransition, Optional (Int, Int), Optional Int, Int)

proposed-read is fn (state : FileDescription, (request : Record (reference : Optional (Int, Int), offset : Optional Int, count : Int), capacity : Optional Int)) -> FileTransition
  request reference
    None then FileResult (state, NoFileReference)
    Some pair then checked-read (state, (pair, request offset, request count, CheckCapacity capacity))

pub file-prepare-read is fn (state : FileDescription, (request : Record (reference : Optional (Int, Int), offset : Optional Int, count : Int), capacity : Optional Int)) -> FileReadStage
  proposed is proposed-read (state, (request, capacity))
  StagedRead (state, proposed, request reference, request offset, request count)

read-payload is fn ((offset : Int, data : List Int, position : Int)) -> Optional List Int
  Some data

reply-bytes is fn (reply : FileReply) -> Optional List Int
  absent : Optional List Int is None
  reply
    FileData result then read-payload result
    otherwise absent

read-bytes-of is fn (transition : FileTransition) -> Optional List Int
  reply-bytes (file-reply transition)

nonempty-transfer is fn (data : List Int) -> Optional List Int
  absent : Optional List Int is None
  empty? data
    true then absent
    false then Some data

read-transfer is fn ((original : FileDescription, proposed : FileTransition, reference : Optional (Int, Int), supplied : Optional Int, count : Int)) -> Optional List Int
  absent : Optional List Int is None
  read-bytes-of proposed
    None then absent
    Some data then nonempty-transfer data

pub file-read-transfer is fn (stage : FileReadStage) -> Optional List Int
  stage
    StagedRead pair then read-transfer pair

same-bytes? is fn (data : List Int, receipt : Optional List Int) -> Boolean
  receipt
    None then false
    Some copied then copied = data

no-transfer? is fn (receipt : Optional List Int) -> Boolean
  receipt
    None then true
    Some copied then false

read-confirmed? is fn (offered : Optional List Int, receipt : Optional List Int) -> Boolean
  offered
    None then no-transfer? receipt
    Some data then same-bytes? (data, receipt)

finish-read is fn ((original : FileDescription, proposed : FileTransition, reference : Optional (Int, Int), supplied : Optional Int, count : Int), confirmed : Boolean) -> FileReadCompletion
  confirmed
    true then CompletedRead (proposed, reference, supplied, count)
    false then CompletedRead (FileResult (original, UnconfirmedFileRead), reference, supplied, count)

pub file-finish-read is fn (stage : FileReadStage, receipt : Optional List Int) -> FileReadCompletion
  confirmed is read-confirmed? (file-read-transfer stage, receipt)
  stage
    StagedRead pair then finish-read (pair, confirmed)

completed-transition is fn ((transition : FileTransition, reference : Optional (Int, Int), supplied : Optional Int, count : Int)) -> FileTransition
  transition

pub file-completed-read is fn (completion : FileReadCompletion) -> FileTransition
  completion
    CompletedRead values then completed-transition values

read-disposition is fn (reply : FileReply) -> Record (bytes : Optional List Int, invalid : Boolean, refused : Boolean, untouched : Boolean)
  absent : Optional List Int is None
  reply
    InvalidFileInterval then (bytes is absent, invalid is true, refused is false, untouched is false)
    TransferRefused then (bytes is absent, invalid is false, refused is true, untouched is false)
    NoFileReference then (bytes is absent, invalid is false, refused is false, untouched is true)
    otherwise (bytes is reply-bytes reply, invalid is false, refused is false, untouched is false)

read-outcome is fn (transition : FileTransition) -> Record (bytes : Optional List Int, invalid : Boolean, refused : Boolean, untouched : Boolean)
  read-disposition (file-reply transition)

bound-read is fn ((transition : FileTransition, reference : Optional (Int, Int), supplied : Optional Int, count : Int)) -> Record (reference : Optional (Int, Int), offset : Optional Int, count : Int, bytes : Optional List Int, invalid : Boolean, refused : Boolean, untouched : Boolean)
  result is read-outcome transition
  (reference is reference, offset is supplied, count is count, bytes is result bytes, invalid is result invalid, refused is result refused, untouched is result untouched)

pub file-read-outcome is fn (completion : FileReadCompletion) -> Record (reference : Optional (Int, Int), offset : Optional Int, count : Int, bytes : Optional List Int, invalid : Boolean, refused : Boolean, untouched : Boolean)
  completion
    CompletedRead values then bound-read values

# TK-X64-DIRECTORY-IO-001. Confirm regular-file identity before
# rejecting a directory iteration request.
pub file-io-reference is fn (state : FileDescription, selected : Optional (Int, Int)) -> Optional (Int, Int)
  missing : Optional (Int, Int) is None
  file-slot-metadata (state, selected)
    None then missing
    Some facts then selected

# TK-VFS-SNAPSHOT-TRANSFER-001. A generated snapshot is the only
# description with a nonempty backing and a zero reported length.
# The transfer owner sees pieces. The private proposal is for one call.
pub SnapshotReadStage is Union
  SnapshotOffer : (FileReadStage, List (Int, List Int))

pub SnapshotReadCompletion is Union
  SnapshotResult : (FileReadStage, Boolean, List (Int, Int))

pub SnapshotPublication is Union
  PublishedRead : (FileTransition, Optional Int)

snapshot-quantum is fn (
  (id : Int, facts : (Int, Boolean, Int, Int, Int), bytes : List Int, position : Int, next : Int, live : List Int, maximum : Int, quantum : Int)
) -> Int
  ((file-size facts) = 0) and (not (empty? bytes))
    true then quantum
    false then 0

snapshot-limit is fn (state : FileDescription) -> Int
  state
    InactiveFile then 0
    LiveFile row then snapshot-quantum row

snapshot-read is fn (
  (state : FileDescription, quantum : Int),
  (request : Record (reference : Optional (Int, Int), offset : Optional Int, count : Int), capacity : Optional Int)
) -> FileTransition
  quantum > 0
    false then FileResult (state, NoFileReference)
    true then snapshot-request (state, (request reference, request offset, request count, capacity))

snapshot-request is fn (
  state : FileDescription,
  (reference : Optional (Int, Int), offset : Optional Int, count : Int, capacity : Optional Int)
) -> FileTransition
  reference
    None then FileResult (state, NoFileReference)
    Some pair then checked-read (state, (pair, offset, count, SnapshotCapacity capacity))

snapshot-piece is fn (data : List Int, (at : Int, quantum : Int, size : Int)) -> (Int, List Int)
  (at, data select-index (at .. (smaller (at + quantum, size))))

snapshot-pieces is fn (data : List Int, quantum : Int) -> List (Int, List Int)
  empty : List (Int, List Int) is Empty
  size : Int is entry-count data
  indices is collect (0 iterate ({ i } i + 1) take-while ({ i } (i * quantum) < size))
  indices fold empty { result, i } result append (snapshot-piece (data, (i * quantum, quantum, size)))

snapshot-offer is fn (data : Optional List Int, quantum : Int) -> List (Int, List Int)
  empty : List (Int, List Int) is Empty
  data
    None then empty
    Some bytes then snapshot-pieces (bytes, quantum)

pub file-prepare-snapshot is fn (
  state : FileDescription,
  (request : Record (reference : Optional (Int, Int), offset : Optional Int, count : Int), capacity : Optional Int)
) -> SnapshotReadStage
  quantum is snapshot-limit state
  proposed is snapshot-read ((state, quantum), (request, capacity))
  staged is StagedRead (state, proposed, request reference, request offset, request count)
  SnapshotOffer (staged, snapshot-offer (read-bytes-of proposed, quantum))

offered-pieces is fn ((stage : FileReadStage, pieces : List (Int, List Int))) -> List (Int, List Int)
  pieces

pub file-snapshot-transfer is fn (stage : SnapshotReadStage) -> List (Int, List Int)
  stage
    SnapshotOffer data then offered-pieces data

snapshot-result is fn (stage : FileReadStage, confirmed : Boolean) -> FileReadCompletion
  stage
    StagedRead data then finish-read (data, confirmed)

snapshot-sizes is fn (pieces : List (Int, List Int), confirmed : Boolean) -> List (Int, Int)
  empty : List (Int, Int) is Empty
  confirmed
    false then empty
    true then pieces fold empty { result, (at, bytes) } result append (at, entry-count bytes)

finish-snapshot is fn (
  (stage : FileReadStage, offered : List (Int, List Int)),
  receipt : List (Int, List Int)
) -> SnapshotReadCompletion
  confirmed is offered = receipt
  SnapshotResult (stage, confirmed, snapshot-sizes (offered, confirmed))

pub file-finish-snapshot is fn (stage : SnapshotReadStage, receipt : List (Int, List Int)) -> SnapshotReadCompletion
  stage
    SnapshotOffer data then finish-snapshot (data, receipt)

completed-snapshot is fn ((transition : FileTransition, value : Optional Int)) -> FileTransition
  transition

pub file-completed-snapshot is fn (result : SnapshotPublication) -> FileTransition
  result
    PublishedRead data then completed-snapshot data

snapshot-value is fn ((transition : FileTransition, value : Optional Int)) -> Optional Int
  value

pub file-snapshot-value is fn (result : SnapshotPublication) -> Optional Int
  result
    PublishedRead data then snapshot-value data

snapshot-count is fn (bytes : List Int) -> Optional Int
  size : Int is entry-count bytes
  Some size

snapshot-length is fn (data : Optional List Int) -> Optional Int
  absent : Optional Int is None
  data
    None then absent
    Some bytes then snapshot-count bytes

snapshot-outcome is fn (
  (stage : FileReadStage, confirmed : Boolean, lengths : List (Int, Int))
) -> Record (reference : Optional (Int, Int), offset : Optional Int, count : Int, amount : Optional Int, pieces : List (Int, Int), invalid : Boolean, refused : Boolean, untouched : Boolean)
  result is file-read-outcome (snapshot-result (stage, confirmed))
  (reference is result reference, offset is result offset, count is result count, amount is snapshot-length (result bytes), pieces is lengths, invalid is result invalid, refused is result refused, untouched is result untouched)

pub file-snapshot-outcome is fn (result : SnapshotReadCompletion) -> Record (reference : Optional (Int, Int), offset : Optional Int, count : Int, amount : Optional Int, pieces : List (Int, Int), invalid : Boolean, refused : Boolean, untouched : Boolean)
  result
    SnapshotResult data then snapshot-outcome data

# TK-VFS-SNAPSHOT-PUBLICATION-001. A receipt proves the offered bytes
# in this model. The adapter must also agree to return their full count.
same-read-reference? is fn (expected : Optional (Int, Int), actual : Optional (Int, Int)) -> Boolean
  expected
    None then absent-reference? actual
    Some pair then same-reference? (pair, actual)

absent-reference? is fn (actual : Optional (Int, Int)) -> Boolean
  actual
    None then true
    Some pair then false

same-reference? is fn (expected : (Int, Int), actual : Optional (Int, Int)) -> Boolean
  actual
    None then false
    Some pair then pair = expected

no-snapshot-data? is fn (value : Optional Int, untouched : Boolean) -> Boolean
  value
    None then true
    Some number then (number < 0) or (untouched and (number = 0))

snapshot-accepted? is fn ((expected : Optional Int, value : Optional Int, untouched : Boolean)) -> Boolean
  expected
    None then no-snapshot-data? (value, untouched)
    Some amount then confirmed-length? (amount, value)

publish-snapshot is fn (
  (stage : FileReadStage, confirmed : Boolean, lengths : List (Int, Int)),
  (accepted : Boolean, value : Optional Int)
) -> SnapshotPublication
  absent : Optional Int is None
  proposed is file-completed-read (snapshot-result (stage, confirmed and accepted))
  file-reply proposed
    UnconfirmedFileRead then PublishedRead (proposed, absent)
    otherwise PublishedRead (proposed, value)

pub file-publish-snapshot is fn (
  pending : SnapshotReadCompletion,
  checked : Record (reference : Optional (Int, Int), offset : Optional Int, count : Int, amount : Optional Int, pieces : List (Int, Int), invalid : Boolean, refused : Boolean, untouched : Boolean, value : Optional Int)
) -> SnapshotPublication
  expected is file-snapshot-outcome pending
  value is checked value
  owner is same-read-reference? (expected reference, checked reference)
  request is ((expected offset) = (checked offset)) and ((expected count) = (checked count))
  transfer is ((expected amount) = (checked amount)) and ((expected pieces) = (checked pieces))
  failed is ((expected invalid) = (checked invalid)) and ((expected refused) = (checked refused))
  status is failed and ((expected untouched) = (checked untouched))
  matches is (owner and request) and (transfer and status)
  accepted is matches and (snapshot-accepted? (expected amount, value, expected untouched))
  pending
    SnapshotResult data then publish-snapshot (data, (accepted, value))

# TK-VFS-RETAINED-FILE-001. A private regular file owned by one
# serialized operation. No slot or application read is granted.
pub FileRetention is Union
  NoRetention
  HoldingFile : ((Int, Int, List Int, Int, Int, Int, Int), FileDescription, (Int, Int))
  RetentionReleased

retained-state is fn (
  selection : (Int, Int, List Int, Int, Int, Int, Int), result : FileTransition
) -> FileRetention
  file-acquired result
    None then NoRetention
    Some ref then HoldingFile (selection, file-state result, ref)

# Within one immutable namespace, two opens of one object must agree.
consistent-object? is fn (
  (original : (Int, Boolean, Int, Int, Int), before : List Int),
  (selected : Int, facts : (Int, Boolean, Int, Int, Int), data : List Int)
) -> Boolean
  (file-object original) = (Some selected)
    true then (original = facts) and (before = data)
    false then true

retain-choice is fn (
  (object : Int, version : Int, name : List Int, selected : Int, size : Int, mode : Int, description : Int),
  (original : (Int, Boolean, Int, Int, Int), before : List Int, facts : (Int, Boolean, Int, Int, Int), data : List Int, maximum : Int, quantum : Int)
) -> FileRetention
  origin is ((file-object original) = (Some object)) and (not (description = version))
  target is facts = (selected, false, size, mode, 1)
  valid is name fold (not (empty? name)) { ok, b } ok and ((b > 0) and (b <= 255))
  same is consistent-object? ((original, before), (selected, facts, data))
  (origin and target) and (valid and same)
    false then NoRetention
    true then retained-state ((object, version, name, selected, size, mode, description), start-file ((description, maximum, quantum, data, false), facts))

retain-bytes is fn (
  (selection : (Int, Int, List Int, Int, Int, Int, Int), original : (Int, Boolean, Int, Int, Int), before : List Int, facts : (Int, Boolean, Int, Int, Int)),
  (contents : Optional List Int, maximum : Int, quantum : Int)
) -> FileRetention
  contents
    None then NoRetention
    Some data then retain-choice (selection, (original, before, facts, data, maximum, quantum))

retain-metadata is fn (
  (selection : (Int, Int, List Int, Int, Int, Int, Int), original : (Int, Boolean, Int, Int, Int), before : List Int),
  source : Record (reference : (Int, Int), selection : Optional (Int, Int, List Int, Int, Int, Int, Int), metadata : Optional (Int, Boolean, Int, Int, Int), bytes : Optional List Int, maximum : Int, quantum : Int)
) -> FileRetention
  source metadata
    None then NoRetention
    Some facts then retain-bytes ((selection, original, before, facts), (source bytes, source maximum, source quantum))

origin-version? is fn (
  (object : Int, version : Int, name : List Int, selected : Int, size : Int, mode : Int, description : Int),
  id : Int
) -> Boolean
  version = id

retain-live is fn (
  (id : Int, original : (Int, Boolean, Int, Int, Int), before : List Int, position : Int, next : Int, live : List Int, maximum : Int, quantum : Int),
  (selection : (Int, Int, List Int, Int, Int, Int, Int), source : Record (reference : (Int, Int), selection : Optional (Int, Int, List Int, Int, Int, Int, Int), metadata : Optional (Int, Boolean, Int, Int, Int), bytes : Optional List Int, maximum : Int, quantum : Int))
) -> FileRetention
  current is (origin-version? (selection, id)) and (window-reference? ((id, live), source reference))
  current and ((file-size original) = (entry-count before))
    false then NoRetention
    true then retain-metadata ((selection, original, before), source)

retain-origin is fn (
  origin : FileDescription,
  (selection : (Int, Int, List Int, Int, Int, Int, Int), source : Record (reference : (Int, Int), selection : Optional (Int, Int, List Int, Int, Int, Int, Int), metadata : Optional (Int, Boolean, Int, Int, Int), bytes : Optional List Int, maximum : Int, quantum : Int))
) -> FileRetention
  origin
    InactiveFile then NoRetention
    LiveFile row then retain-live (row, (selection, source))

# The owner provides the authorized selection and backing from one view.
pub file-retain is fn (
  origin : FileDescription,
  source : Record (reference : (Int, Int), selection : Optional (Int, Int, List Int, Int, Int, Int, Int), metadata : Optional (Int, Boolean, Int, Int, Int), bytes : Optional List Int, maximum : Int, quantum : Int)
) -> FileRetention
  source selection
    None then NoRetention
    Some key then retain-origin (origin, (key, source))

held-key is fn (
  (key : (Int, Int, List Int, Int, Int, Int, Int), state : FileDescription, reference : (Int, Int))
) -> Optional (Int, Int, List Int, Int, Int, Int, Int)
  Some key

pub file-retained-key is fn (hold : FileRetention) -> Optional (Int, Int, List Int, Int, Int, Int, Int)
  absent : Optional (Int, Int, List Int, Int, Int, Int, Int) is None
  hold
    HoldingFile data then held-key data
    otherwise absent

held-window is fn (
  (key : (Int, Int, List Int, Int, Int, Int, Int), state : FileDescription, reference : (Int, Int)),
  (limit : Int, ticket : Optional (Int, Int, Int, Int, Int))
) -> Record (selection : Optional (Int, Int, List Int, Int, Int, Int, Int), ticket : Optional (Int, Int, Int, Int, Int), bytes : Optional List Int)
  answer is file-window (state, (reference, limit, ticket))
  (selection is Some key, ticket is answer ticket, bytes is answer bytes)

pub file-retained-window is fn (
  hold : FileRetention, (limit : Int, ticket : Optional (Int, Int, Int, Int, Int))
) -> Record (selection : Optional (Int, Int, List Int, Int, Int, Int, Int), ticket : Optional (Int, Int, Int, Int, Int), bytes : Optional List Int)
  absent : Optional List Int is None
  hold
    HoldingFile data then held-window (data, (limit, ticket))
    otherwise (selection is file-retained-key hold, ticket is ticket, bytes is absent)

release-held is fn (
  (key : (Int, Int, List Int, Int, Int, Int, Int), state : FileDescription, reference : (Int, Int))
) -> FileRetention
  file-reply (file-close (state, reference))
    FileReleased then RetentionReleased
    otherwise HoldingFile (key, state, reference)

pub file-release-retained is fn (hold : FileRetention) -> FileRetention
  hold
    HoldingFile data then release-held data
    otherwise NoRetention

# TK-VFS-MAIN-FILE-001. The calling image and spelling are opaque
# context for the process owner. Keep its file reference private.
pub MainFile is Union
  NoMainFile
  HoldingMain : (((Int, Int, Int, Int, Int, Int), List Int, Int, Int, Int, Int), FileDescription, (Int, Int))
  MainReleased

main-state is fn (
  key : ((Int, Int, Int, Int, Int, Int), List Int, Int, Int, Int, Int), result : FileTransition
) -> MainFile
  file-acquired result
    None then NoMainFile
    Some ref then HoldingMain (key, file-state result, ref)

main-backing is fn (
  (source : (Int, Int, Int, Int, Int, Int), name : List Int, object : Int, size : Int, mode : Int, description : Int),
  (facts : (Int, Boolean, Int, Int, Int), contents : Optional List Int, id : Int, maximum : Int, quantum : Int)
) -> MainFile
  selected is (description = id) and (facts = (object, false, size, mode, 1))
  valid is name fold (not (empty? name)) { ok, b } ok and ((b > 0) and (b <= 255))
  selected and valid
    false then NoMainFile
    true then main-state ((source, name, object, size, mode, description), open-backing ((id, maximum, quantum), (facts, contents)))

main-metadata is fn (
  key : ((Int, Int, Int, Int, Int, Int), List Int, Int, Int, Int, Int),
  backing : Record (description : Int, metadata : Optional (Int, Boolean, Int, Int, Int), bytes : Optional List Int, maximum : Int, quantum : Int)
) -> MainFile
  backing metadata
    None then NoMainFile
    Some facts then main-backing (key, (facts, backing bytes, backing description, backing maximum, backing quantum))

pub file-open-main is fn (
  approved : Optional ((Int, Int, Int, Int, Int, Int), List Int, Int, Int, Int, Int),
  backing : Record (description : Int, metadata : Optional (Int, Boolean, Int, Int, Int), bytes : Optional List Int, maximum : Int, quantum : Int)
) -> MainFile
  approved
    None then NoMainFile
    Some key then main-metadata (key, backing)

main-key is fn (
  (key : ((Int, Int, Int, Int, Int, Int), List Int, Int, Int, Int, Int), state : FileDescription, ref : (Int, Int))
) -> Optional ((Int, Int, Int, Int, Int, Int), List Int, Int, Int, Int, Int)
  Some key

pub file-main-key is fn (main : MainFile) -> Optional ((Int, Int, Int, Int, Int, Int), List Int, Int, Int, Int, Int)
  absent : Optional ((Int, Int, Int, Int, Int, Int), List Int, Int, Int, Int, Int) is None
  main
    HoldingMain data then main-key data
    otherwise absent

main-window is fn (
  (key : ((Int, Int, Int, Int, Int, Int), List Int, Int, Int, Int, Int), state : FileDescription, ref : (Int, Int)),
  (limit : Int, ticket : Optional (Int, Int, Int, Int, Int))
) -> Record (ticket : Optional (Int, Int, Int, Int, Int), bytes : Optional List Int)
  file-window (state, (ref, limit, ticket))

pub file-main-window is fn (
  main : MainFile, (limit : Int, ticket : Optional (Int, Int, Int, Int, Int))
) -> Record (ticket : Optional (Int, Int, Int, Int, Int), bytes : Optional List Int)
  absent : Optional List Int is None
  main
    HoldingMain data then main-window (data, (limit, ticket))
    otherwise (ticket is ticket, bytes is absent)

main-interpreter is fn (
  (key : ((Int, Int, Int, Int, Int, Int), List Int, Int, Int, Int, Int), state : FileDescription, ref : (Int, Int)),
  peer : Record (selection : Optional (Int, Int, List Int, Int, Int, Int, Int), metadata : Optional (Int, Boolean, Int, Int, Int), bytes : Optional List Int, maximum : Int, quantum : Int)
) -> FileRetention
  file-retain (state, (reference is ref, selection is peer selection, metadata is peer metadata, bytes is peer bytes, maximum is peer maximum, quantum is peer quantum))

pub file-main-interpreter is fn (
  main : MainFile,
  peer : Record (selection : Optional (Int, Int, List Int, Int, Int, Int, Int), metadata : Optional (Int, Boolean, Int, Int, Int), bytes : Optional List Int, maximum : Int, quantum : Int)
) -> FileRetention
  main
    HoldingMain data then main-interpreter (data, peer)
    otherwise NoRetention

release-main is fn (
  (key : ((Int, Int, Int, Int, Int, Int), List Int, Int, Int, Int, Int), state : FileDescription, ref : (Int, Int))
) -> MainFile
  file-reply (file-close (state, ref))
    FileReleased then MainReleased
    otherwise HoldingMain (key, state, ref)

pub file-release-main is fn (main : MainFile) -> MainFile
  main
    HoldingMain data then release-main data
    otherwise NoMainFile

# TK-VFS-RANGE-READ-001. The serialized owner pins the view and supplies
# a separate grant. The storage and object labels detect mismatches.
pub RangeDescription is Union
  NoRangeFile
  LiveRange : (Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int, List Int, Int, Int)

pub RangeTransition is Union
  RangeResult : (RangeDescription, FileReply)

range-description is fn ((state : RangeDescription, reply : FileReply)) -> RangeDescription
  state

range-result is fn ((state : RangeDescription, reply : FileReply)) -> FileReply
  reply

pub range-state is fn (result : RangeTransition) -> RangeDescription
  result
    RangeResult fields then range-description fields

pub range-reply is fn (result : RangeTransition) -> FileReply
  result
    RangeResult fields then range-result fields

valid-member-view? is fn (
  (device : Int, media : Int, base : Int, span : Int, object : Int, generation : Int, size : Int, mode : Int, links : Int)
) -> Boolean
  partition is ((device > 0) and (media > 0)) and ((base >= 0) and (span > 0))
  member is ((object > 0) and (generation >= 0)) and (links > 0)
  (partition and member) and ((size >= 0) and ((mode >= 0) and (mode < 4096)))

start-range is fn (
  (id : Int, maximum : Int, quantum : Int),
  view : (Int, Int, Int, Int, Int, Int, Int, Int, Int)
) -> RangeTransition
  live : List Int is Empty
  fits is (valid-member-view? view) and ((range-size view) <= maximum)
  ((id > 0) and (quantum > 0)) and fits
    false then RangeResult (NoRangeFile, InvalidBacking)
    true then RangeResult (LiveRange (id, view, 0, 2, live append 1, maximum, quantum), FileReference (id, 1))

open-range is fn (
  (limits : (Int, Int, Int), view : (Int, Int, Int, Int, Int, Int, Int, Int, Int)),
  granted : Optional (Int, Int, Int, Int, Int, Int, Int, Int, Int)
) -> RangeTransition
  granted
    None then RangeResult (NoRangeFile, NoFileReference)
    Some allowed then authorize-range (limits, (view, allowed))

authorize-range is fn (
  limits : (Int, Int, Int),
  (view : (Int, Int, Int, Int, Int, Int, Int, Int, Int), allowed : (Int, Int, Int, Int, Int, Int, Int, Int, Int))
) -> RangeTransition
  view = allowed
    false then RangeResult (NoRangeFile, NoFileReference)
    true then start-range (limits, view)

pub range-open is fn (
  limits : (Int, Int, Int),
  (observed : Optional (Int, Int, Int, Int, Int, Int, Int, Int, Int), granted : Optional (Int, Int, Int, Int, Int, Int, Int, Int, Int))
) -> RangeTransition
  observed
    None then RangeResult (NoRangeFile, InvalidBacking)
    Some view then open-range ((limits, view), granted)

change-range is fn (
  (id : Int, view : (Int, Int, Int, Int, Int, Int, Int, Int, Int), position : Int, next : Int, live : List Int, maximum : Int, quantum : Int),
  (owner : Int, serial : Int, share : Boolean)
) -> RangeTransition
  current is LiveRange (id, view, position, next, live, maximum, quantum)
  remaining is live select { item } not (item = serial)
  live-reference? (id, live, owner, serial)
    false then RangeResult (current, NoFileReference)
    true then update-range ((id, view, position, next, live, maximum, quantum), (share, remaining))

update-range is fn (
  (id : Int, view : (Int, Int, Int, Int, Int, Int, Int, Int, Int), position : Int, next : Int, live : List Int, maximum : Int, quantum : Int),
  (share : Boolean, remaining : List Int)
) -> RangeTransition
  share
    true then RangeResult (LiveRange (id, view, position, next + 1, live append next, maximum, quantum), FileReference (id, next))
    false then close-range (LiveRange (id, view, position, next, remaining, maximum, quantum), remaining)

close-range is fn (state : RangeDescription, remaining : List Int) -> RangeTransition
  empty? remaining
    true then RangeResult (NoRangeFile, FileReleased)
    false then RangeResult (state, FileClosed)

pub range-duplicate is fn (state : RangeDescription, (owner : Int, serial : Int)) -> RangeTransition
  state
    NoRangeFile then RangeResult (state, NoFileReference)
    LiveRange fields then change-range (fields, (owner, serial, true))

pub range-close is fn (state : RangeDescription, (owner : Int, serial : Int)) -> RangeTransition
  state
    NoRangeFile then RangeResult (state, NoFileReference)
    LiveRange fields then change-range (fields, (owner, serial, false))

# TK-DEC-486. Hold one serialized description until the caller confirms
# delivery. The original state survives all partial and failed reads.
pub RangeStage is Union
  NoRangeTransfer : (RangeDescription, FileReply)
  ReadingRange : (RangeDescription, Boolean, Int, Int, List Int)

range-size is fn (
  (device : Int, media : Int, base : Int, span : Int, object : Int, generation : Int, size : Int, mode : Int, links : Int)
) -> Int
  size

range-capacity is fn (
  (state : RangeDescription, sequential : Boolean, offset : Int, amount : Int),
  capacity : Optional Int
) -> RangeStage
  empty : List Int is Empty
  fits-capacity? (amount, capacity)
    false then NoRangeTransfer (state, capacity-refusal capacity)
    true then ReadingRange (state, sequential, offset, amount, empty)

range-count is fn (
  (state : RangeDescription, position : Int, sequential : Boolean, offset : Int),
  (amount : Int, capacity : Optional Int)
) -> RangeStage
  empty : List Int is Empty
  amount = 0
    true then NoRangeTransfer (state, FileData (offset, empty, position))
    false then range-capacity ((state, sequential, offset, amount), capacity)

range-interval is fn (
  (state : RangeDescription, position : Int, size : Int, maximum : Int, quantum : Int),
  (sequential : Boolean, offset : Int, count : Int, capacity : Optional Int)
) -> RangeStage
  file-advance-fits? (offset, count, maximum)
    false then NoRangeTransfer (state, InvalidFileInterval)
    true then range-count ((state, position, sequential, offset), (file-read-size (size, offset, count, quantum), capacity))

choose-range is fn (
  (state : RangeDescription, position : Int, size : Int, maximum : Int, quantum : Int),
  (supplied : Optional Int, count : Int, capacity : Optional Int)
) -> RangeStage
  source is (state, position, size, maximum, quantum)
  supplied
    None then range-interval (source, (true, position, count, capacity))
    Some offset then range-interval (source, (false, offset, count, capacity))

selected-range is fn (
  (id : Int, view : (Int, Int, Int, Int, Int, Int, Int, Int, Int), position : Int, next : Int, live : List Int, maximum : Int, quantum : Int),
  (reference : (Int, Int), supplied : Optional Int, count : Int, capacity : Optional Int)
) -> RangeStage
  state is LiveRange (id, view, position, next, live, maximum, quantum)
  range-reference? ((id, live), reference)
    false then NoRangeTransfer (state, NoFileReference)
    true then choose-range ((state, position, range-size view, maximum, quantum), (supplied, count, capacity))

range-reference? is fn ((id : Int, live : List Int), (owner : Int, serial : Int)) -> Boolean
  live-reference? (id, live, owner, serial)

# TK-VFS-RANGE-SEEK-001. A seek changes only the shared position.
# The owner serializes it with delivery and keeps the original until
# the adapter confirms the result. The view alone cannot locate holes.
move-range is fn (
  (id : Int, view : (Int, Int, Int, Int, Int, Int, Int, Int, Int), position : Int, next : Int, live : List Int, maximum : Int, quantum : Int),
  (origin : Int, delta : Int)
) -> RangeTransition
  target is origin + delta
  seek-fits? (origin, delta, maximum)
    false then RangeResult (LiveRange (id, view, position, next, live, maximum, quantum), InvalidFileSeek)
    true then RangeResult (LiveRange (id, view, target, next, live, maximum, quantum), FilePosition target)

seek-range is fn (
  (id : Int, view : (Int, Int, Int, Int, Int, Int, Int, Int, Int), position : Int, next : Int, live : List Int, maximum : Int, quantum : Int),
  action : FileAction
) -> RangeTransition
  row is (id, view, position, next, live, maximum, quantum)
  action
    SeekStart delta then move-range (row, (0, delta))
    SeekCurrent delta then move-range (row, (position, delta))
    SeekEnd delta then move-range (row, (range-size view, delta))
    otherwise RangeResult (LiveRange row, NoFileReference)

apply-range-seek is fn (state : RangeDescription, action : FileAction) -> RangeTransition
  state
    NoRangeFile then RangeResult (state, NoFileReference)
    LiveRange fields then seek-range (fields, action)

selected-range-seek is fn (state : RangeDescription, selected : SeekChoice) -> RangeTransition
  selected
    Chosen action then apply-range-seek (state, action)
    otherwise RangeResult (state, NoFileReference)

pub range-seek-slot is fn (
  state : RangeDescription,
  request : Record (reference : Optional (Int, Int), offset : Int, start : Boolean, current : Boolean, end : Boolean, data : Boolean, hole : Boolean)
) -> RangeTransition
  range-io-reference (state, request reference)
    None then RangeResult (state, NoFileReference)
    Some pair then selected-range-seek (state, select-seek request)

pub range-seek-outcome is fn (transition : RangeTransition) -> Record (position : Optional Int, invalid : Boolean, no-extent : Boolean)
  seek-report (range-reply transition)

prepare-range is fn (
  state : RangeDescription, request : ((Int, Int), Optional Int, Int, Optional Int)
) -> RangeStage
  state
    NoRangeFile then NoRangeTransfer (state, NoFileReference)
    LiveRange fields then selected-range (fields, request)

pub range-prepare is fn (
  state : RangeDescription,
  (reference : (Int, Int), supplied : Optional Int, count : Int, capacity : Optional Int)
) -> RangeStage
  negative-offset? supplied
    true then NoRangeTransfer (state, InvalidFileInterval)
    false then prepare-range (state, (reference, supplied, count, capacity))

range-window is fn (
  (id : Int, view : (Int, Int, Int, Int, Int, Int, Int, Int, Int), position : Int, next : Int, live : List Int, maximum : Int, quantum : Int),
  (offset : Int, remaining : Int)
) -> Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int)
  absent : Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int) is None
  remaining > 0
    true then Some (view, offset, remaining)
    false then absent

remaining-range is fn (
  (state : RangeDescription, sequential : Boolean, offset : Int, amount : Int, data : List Int)
) -> Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int)
  absent : Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int) is None
  collected is entry-count data
  state
    NoRangeFile then absent
    LiveRange fields then range-window (fields, (offset + collected, amount - collected))

pub range-request is fn (stage : RangeStage) -> Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int)
  absent : Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int) is None
  stage
    ReadingRange fields then remaining-range fields
    otherwise absent

checked-piece is fn (
  (view : (Int, Int, Int, Int, Int, Int, Int, Int, Int), offset : Int, remaining : Int),
  (source : (Int, Int, Int, Int, Int, Int, Int, Int, Int), start : Int, bytes : List Int)
) -> Optional List Int
  absent : Optional List Int is None
  matching is (view = source) and (start = offset)
  length is (not (empty? bytes)) and ((entry-count bytes) <= remaining)
  bytes fold (matching and length) { ok, b } ok and ((b >= 0) and (b <= 255))
    true then Some bytes
    false then absent

received-piece is fn (
  request : Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int),
  piece : ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, List Int)
) -> Optional List Int
  absent : Optional List Int is None
  request
    None then absent
    Some window then checked-piece (window, piece)

range-piece is fn (
  stage : RangeStage,
  incoming : Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, List Int)
) -> Optional List Int
  absent : Optional List Int is None
  incoming
    None then absent
    Some piece then received-piece (range-request stage, piece)

append-range is fn (
  (state : RangeDescription, sequential : Boolean, offset : Int, amount : Int, data : List Int),
  checked : Optional List Int
) -> RangeStage
  checked
    None then NoRangeTransfer (state, InvalidBacking)
    Some bytes then ReadingRange (state, sequential, offset, amount, data concat bytes)

unexpected-range is fn ((state : RangeDescription, reply : FileReply)) -> RangeStage
  NoRangeTransfer (state, InvalidBacking)

pub range-receive is fn (
  stage : RangeStage, incoming : Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, List Int)
) -> RangeStage
  stage
    NoRangeTransfer fields then unexpected-range fields
    ReadingRange fields then append-range (fields, range-piece (stage, incoming))

range-offer is fn (
  (state : RangeDescription, sequential : Boolean, offset : Int, amount : Int, data : List Int)
) -> Optional List Int
  absent : Optional List Int is None
  (entry-count data) = amount
    true then nonempty-transfer data
    false then absent

pub range-transfer is fn (stage : RangeStage) -> Optional List Int
  absent : Optional List Int is None
  stage
    NoRangeTransfer fields then absent
    ReadingRange fields then range-offer fields

commit-range is fn (
  (id : Int, view : (Int, Int, Int, Int, Int, Int, Int, Int, Int), position : Int, next : Int, live : List Int, maximum : Int, quantum : Int),
  (sequential : Boolean, offset : Int, data : List Int)
) -> RangeTransition
  changed is after-read (sequential, position, entry-count data)
  state is LiveRange (id, view, changed, next, live, maximum, quantum)
  RangeResult (state, FileData (offset, data, changed))

publish-range is fn (
  state : RangeDescription, delivery : (Boolean, Int, List Int)
) -> RangeTransition
  state
    NoRangeFile then RangeResult (state, NoFileReference)
    LiveRange fields then commit-range (fields, delivery)

finish-range is fn (
  (state : RangeDescription, sequential : Boolean, offset : Int, amount : Int, data : List Int),
  receipt : Optional List Int
) -> RangeTransition
  complete is (amount > 0) and ((entry-count data) = amount)
  complete and (same-bytes? (data, receipt))
    false then RangeResult (state, UnconfirmedFileRead)
    true then publish-range (state, (sequential, offset, data))

finish-untouched is fn ((state : RangeDescription, reply : FileReply), receipt : Optional List Int) -> RangeTransition
  no-transfer? receipt
    true then RangeResult (state, reply)
    false then RangeResult (state, UnconfirmedFileRead)

pub range-finish is fn (stage : RangeStage, receipt : Optional List Int) -> RangeTransition
  stage
    NoRangeTransfer fields then finish-untouched (fields, receipt)
    ReadingRange fields then finish-range (fields, receipt)

# TK-VFS-RANGE-DESCRIPTOR-001. Use the same acquisition and release
# reports as the dense owner. The table must accept each transition.
pub range-open-slot is fn (
  (proposed : Optional Int, maximum : Int, quantum : Int),
  views : (Optional (Int, Int, Int, Int, Int, Int, Int, Int, Int), Optional (Int, Int, Int, Int, Int, Int, Int, Int, Int))
) -> RangeTransition
  proposed
    None then RangeResult (NoRangeFile, NoFileReference)
    Some id then range-open ((id, maximum, quantum), views)

# TK-DEC-501. A delegated selection must still name this proposal.
range-member is fn (
  (proposed : Optional Int, maximum : Int, quantum : Int),
  (id : Int, observed : (Int, Int, Int, Int, Int, Int, Int, Int, Int), allowed : (Int, Int, Int, Int, Int, Int, Int, Int, Int))
) -> RangeTransition
  proposed = (Some id)
    false then RangeResult (NoRangeFile, NoFileReference)
    true then range-open ((id, maximum, quantum), (Some observed, Some allowed))

pub range-open-member is fn (
  limits : (Optional Int, Int, Int),
  backing : Optional (Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int, Int, Int, Int))
) -> RangeTransition
  backing
    None then RangeResult (NoRangeFile, NoFileReference)
    Some selection then range-member (limits, selection)

pub range-copy-slot is fn (state : RangeDescription, selected : Optional (Int, Int)) -> RangeTransition
  selected
    None then RangeResult (state, NoFileReference)
    Some reference then range-duplicate (state, reference)

pub range-close-slot is fn (state : RangeDescription, selected : Optional (Int, Int)) -> RangeTransition
  selected
    None then RangeResult (state, NoFileReference)
    Some reference then range-close (state, reference)

pub range-acquired is fn (transition : RangeTransition) -> Optional (Int, Int)
  acquired-reference (range-reply transition)

pub range-released is fn (transition : RangeTransition) -> Optional Boolean
  released-reference (range-reply transition)

range-metadata is fn (
  (device : Int, media : Int, base : Int, span : Int, object : Int, generation : Int, size : Int, mode : Int, links : Int)
) -> Optional (Int, Boolean, Int, Int, Int)
  Some (object, false, size, mode, links)

observe-range is fn (
  (id : Int, view : (Int, Int, Int, Int, Int, Int, Int, Int, Int), position : Int, next : Int, live : List Int, maximum : Int, quantum : Int),
  reference : (Int, Int)
) -> Optional (Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int))
  absent : Optional (Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int)) is None
  range-reference? ((id, live), reference)
    false then absent
    true then Some (id, view)

selected-view is fn (
  state : RangeDescription, reference : (Int, Int)
) -> Optional (Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int))
  absent : Optional (Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int)) is None
  state
    NoRangeFile then absent
    LiveRange fields then observe-range (fields, reference)

range-slot-view is fn (
  state : RangeDescription, selected : Optional (Int, Int)
) -> Optional (Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int))
  absent : Optional (Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int)) is None
  selected
    None then absent
    Some reference then selected-view (state, reference)

selected-metadata is fn (
  (id : Int, view : (Int, Int, Int, Int, Int, Int, Int, Int, Int))
) -> Optional (Int, Boolean, Int, Int, Int)
  range-metadata view

pub range-slot-metadata is fn (
  state : RangeDescription, selected : Optional (Int, Int)
) -> Optional (Int, Boolean, Int, Int, Int)
  absent : Optional (Int, Boolean, Int, Int, Int) is None
  range-slot-view (state, selected)
    None then absent
    Some fields then selected-metadata fields

pub range-io-reference is fn (state : RangeDescription, selected : Optional (Int, Int)) -> Optional (Int, Int)
  absent : Optional (Int, Int) is None
  range-slot-view (state, selected)
    None then absent
    Some facts then selected

# TK-DEC-555. The mount supplies the visible device. The retained
# storage number belongs to the provider and stays private.
stat-attributes is fn (
  (storage : Int, media : Int, base : Int, span : Int, object : Int, generation : Int, size : Int, mode : Int, links : Int),
  (kind : Int, device : Int, uid : Int, gid : Int, preferred : Int, blocks : Int, times : (Int, Int, Int, Int, Int, Int))
) -> Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int))
  Some ((device, object, (kind * 4096) + mode, links, uid, gid, size, preferred, blocks), times)

stat-ownership is fn (
  (kind : Int, device : Int, user : Int, group : Int, view : (Int, Int, Int, Int, Int, Int, Int, Int, Int), times : (Int, Int, Int, Int, Int, Int)),
  (uid : Int, gid : Int, preferred : Int, blocks : Int)
) -> Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int))
  absent : Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int)) is None
  same is (uid = user) and (gid = group)
  ids is ((uid >= 0) and (uid < 4294967295)) and ((gid >= 0) and (gid < 4294967295))
  same and ids
    false then absent
    true then stat-attributes (view, (kind, device, uid, gid, preferred, blocks, times))

stat-mount is fn (
  (owner : Int, expected : (Int, Int, Int, Int, Int, Int, Int, Int, Int), device : Int, user : Int, group : Int),
  (id : Int, view : (Int, Int, Int, Int, Int, Int, Int, Int, Int), storage : (Int, Int, Int, Int), times : (Int, Int, Int, Int, Int, Int))
) -> Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int))
  absent : Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int)) is None
  stat-matches? ((owner, expected), (id, view))
    false then absent
    true then stat-ownership ((8, device, user, group, view, times), storage)

stat-matches? is fn (
  (owner : Int, expected : (Int, Int, Int, Int, Int, Int, Int, Int, Int)),
  (id : Int, view : (Int, Int, Int, Int, Int, Int, Int, Int, Int))
) -> Boolean
  (owner = id) and (expected = view)

stat-pinned? is fn (
  pinned : Optional (Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int)),
  selection : (Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int))
) -> Boolean
  pinned
    None then false
    Some key then stat-matches? (key, selection)

stat-owner is fn (
  (pinned : Optional (Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int)), mount : Optional (Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int, Int)),
  (id : Int, view : (Int, Int, Int, Int, Int, Int, Int, Int, Int), storage : (Int, Int, Int, Int), times : (Int, Int, Int, Int, Int, Int))
) -> Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int))
  absent : Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int)) is None
  stat-pinned? (pinned, (id, view))
    false then absent
    true then confirmed-stat (mount, (id, view, storage, times))

confirmed-stat is fn (
  mount : Optional (Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int, Int),
  observation : (Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int))
) -> Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int))
  absent : Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int)) is None
  mount
    None then absent
    Some permission then stat-mount (permission, observation)

pub range-slot-stat is fn (
  (state : RangeDescription, reference : Optional (Int, Int)),
  (observation : Optional (Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int)),
   mount : Optional (Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int, Int))
) -> Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int))
  absent : Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int)) is None
  observation
    None then absent
    Some facts then stat-owner ((range-slot-view (state, reference), mount), facts)

# TK-DEC-559. The complete delegation replaces the description key
# for a pathname. Both routes use the same visible IDs and fields.
same-stat-path? is fn (
  (owner : Int, path : List Int, follow : Boolean, remaining : Int),
  (mount : Int, expected : List Int, choice : Boolean, budget : Int)
) -> Boolean
  valid is (owner > 0) and ((remaining >= 0) and (not (empty? path)))
  policy is (follow = choice) and (remaining = budget)
  (valid and policy) and ((owner = mount) and (path = expected))

# TK-DEC-564. The retained search checked the inode-resident text.
# Only a terminal no-follow selection can expose that link's fields.
link-path-byte is fn ((valid : Boolean, terminal : Boolean), byte : Int) -> (Boolean, Boolean)
  (valid and ((byte > 0) and (byte < 256)), not (byte = 47))

stat-link-request? is fn (
  (owner : Int, path : List Int, follow : Boolean, remaining : Int),
  (length : Int, storage : (Int, Int, Int, Int))
) -> Boolean
  name is path fold (true, false) { state, byte } link-path-byte (state, byte)
  short is (length > 0) and (length < 60)
  ((not follow) and (name = (true, true))) and (short and (stat-link-storage? storage))

stat-link-storage? is fn ((uid : Int, gid : Int, preferred : Int, blocks : Int)) -> Boolean
  blocks = 0

stat-path-kind? is fn (
  (kind : Int, query : (Int, List Int, Boolean, Int)), (length : Int, storage : (Int, Int, Int, Int))
) -> Boolean
  kind = 10
    true then stat-link-request? (query, (length, storage))
    false then (kind = 8) or (kind = 4)

# TK-DEC-560. The inode and grant must agree on the file type
# independently of the twelve permission and special bits in the view.
stat-path-fields is fn (
  (query : (Int, List Int, Boolean, Int), kind : Int, view : (Int, Int, Int, Int, Int, Int, Int, Int, Int), storage : (Int, Int, Int, Int), times : (Int, Int, Int, Int, Int, Int)),
  (expected : (Int, List Int, Boolean, Int), required : Int, allowed : (Int, Int, Int, Int, Int, Int, Int, Int, Int), device : Int, user : Int, group : Int)
) -> Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int))
  absent : Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int)) is None
  same is (view = allowed) and (same-stat-path? (query, expected))
  supported is (kind = required) and (stat-path-kind? ((kind, query), (range-size view, storage)))
  supported and (same and (valid-member-view? view))
    false then absent
    true then stat-ownership ((kind, device, user, group, view, times), storage)

stat-path-confirmed is fn (
  observation : ((Int, List Int, Boolean, Int), Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int)),
  grant : Optional ((Int, List Int, Boolean, Int), Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int, Int)
) -> Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int))
  absent : Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int)) is None
  grant
    None then absent
    Some permission then stat-path-fields (observation, permission)

pub range-path-stat is fn (
  observation : Optional ((Int, List Int, Boolean, Int), Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int)),
  grant : Optional ((Int, List Int, Boolean, Int), Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int, Int)
) -> Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int))
  absent : Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int)) is None
  observation
    None then absent
    Some supplied then stat-path-confirmed (supplied, grant)

# TK-DEC-569. The mount supplies a stable VFS identity. The inode
# number in its storage view is local to that volume.
pub RangeMember is Union
  NoRangeMember
  PinnedMember : ((Int, Int, List Int), (Int, List Int, Boolean, Int), Int, Boolean, (Int, Int, Int, Int, Int, Int, Int, Int, Int))

search-member-facts is fn (
  (origin : (Int, Int, List Int), query : (Int, List Int, Boolean, Int), object : Int, directory : Boolean),
  (device : Int, media : Int, base : Int, span : Int, inode : Int, generation : Int, size : Int, mode : Int, links : Int)
) -> Optional (Optional (Int, Int, List Int), (Int, List Int, Boolean, Int), Int, Boolean, Int, Int)
  Some (Some origin, query, object, directory, size, mode)

member-choice is fn (
  (origin : (Int, Int, List Int), query : (Int, List Int, Boolean, Int), object : Int, directory : Boolean, view : (Int, Int, Int, Int, Int, Int, Int, Int, Int))
) -> Optional (Optional (Int, Int, List Int), (Int, List Int, Boolean, Int), Int, Boolean, Int, Int)
  search-member-facts ((origin, query, object, directory), view)

pub range-member-choice is fn (
  member : RangeMember
) -> Optional (Optional (Int, Int, List Int), (Int, List Int, Boolean, Int), Int, Boolean, Int, Int)
  absent : Optional (Optional (Int, Int, List Int), (Int, List Int, Boolean, Int), Int, Boolean, Int, Int) is None
  member
    NoRangeMember then absent
    PinnedMember fields then member-choice fields

search-member-kind? is fn (
  (kind : Int, size : Int), (uid : Int, gid : Int, preferred : Int, sectors : Int)
) -> Boolean
  (kind = 8) or ((kind = 4) and ((size > 0) and (sectors > 0)))

search-member-path? is fn ((owner : Int, path : List Int, follow : Boolean, remaining : Int), kind : Int) -> Boolean
  name is path fold (true, false) { state, byte } link-path-byte (state, byte)
  follow and ((name = (true, true)) or ((kind = 4) and (name = (true, false))))

search-member-match is fn (
  (query : (Int, List Int, Boolean, Int), kind : Int, view : (Int, Int, Int, Int, Int, Int, Int, Int, Int), storage : (Int, Int, Int, Int), times : (Int, Int, Int, Int, Int, Int)),
  (origin : Optional (Int, Int, List Int), expected : (Int, List Int, Boolean, Int), required : Int, allowed : (Int, Int, Int, Int, Int, Int, Int, Int, Int), object : Int)
) -> RangeMember
  request is (same-stat-path? (query, expected)) and (search-member-path? (query, kind))
  backing is (kind = required) and ((view = allowed) and (valid-member-view? view))
  valid is (object > 0) and (search-member-kind? ((kind, range-size view), storage))
  (request and backing) and valid
    false then NoRangeMember
    true then search-member-origin (origin, (query, object, kind = 4, view))

search-member-origin is fn (
  origin : Optional (Int, Int, List Int),
  (query : (Int, List Int, Boolean, Int), object : Int, directory : Boolean, view : (Int, Int, Int, Int, Int, Int, Int, Int, Int))
) -> RangeMember
  origin
    None then NoRangeMember
    Some key then PinnedMember (key, query, object, directory, view)

search-member-grant is fn (
  observation : ((Int, List Int, Boolean, Int), Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int)),
  grant : Optional (Optional (Int, Int, List Int), (Int, List Int, Boolean, Int), Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int), Int)
) -> RangeMember
  grant
    None then NoRangeMember
    Some fields then search-member-match (observation, fields)

pub range-pin-member is fn (
  observation : Optional ((Int, List Int, Boolean, Int), Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int)),
  grant : Optional (Optional (Int, Int, List Int), (Int, List Int, Boolean, Int), Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int), Int)
) -> RangeMember
  observation
    None then NoRangeMember
    Some fields then search-member-grant (fields, grant)

pub range-search-member is fn (
  observation : Optional ((Int, List Int, Boolean, Int), Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int)),
  grant : Optional (Optional (Int, Int, List Int), (Int, List Int, Boolean, Int), Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int), Int)
) -> Optional (Optional (Int, Int, List Int), (Int, List Int, Boolean, Int), Int, Boolean, Int, Int)
  range-member-choice (range-pin-member (observation, grant))

# TK-DEC-489. Both application reads and private windows use the
# same positional range call and provider confirmation.
pub RangeCall is Union
  PendingRange : (RangeDescription, RangeStage, Optional (Int, Int), Optional Int, Int)

# TK-DEC-571, TK-DEC-607. Only the approved opening and a matching owner report
# can turn the retained mount selection into a private reference.
# Keep the selection alongside the live slot through retirement.
pub RangeMain is Union
  NoRangeMain
  HoldingRangeMain : (((Int, Int, Int, Int, Int, Int), List Int, Int, Int, Int, Int), RangeDescription, (Int, Int), RangeMember)
  ReadingMain : (((Int, Int, Int, Int, Int, Int), List Int, Int, Int, Int, Int), RangeDescription, (Int, Int), RangeMember, (Int, Int, Int, Int, Int), RangeCall)
  RangeMainReleased

hold-range-main is fn (
  (key : ((Int, Int, Int, Int, Int, Int), List Int, Int, Int, Int, Int), member : RangeMember), opened : RangeTransition
) -> RangeMain
  range-acquired opened
    None then NoRangeMain
    Some reference then HoldingRangeMain (key, range-state opened, reference, member)

main-origin? is fn (
  (life : Int, generation : Int, pid : Int, tid : Int, image : Int, length : Int),
  (origin : (Int, Int, List Int), name : List Int)
) -> Boolean
  valid is name fold (not (empty? name)) { ok, b } ok and ((b > 0) and (b < 256))
  same is origin = (life, generation, name)
  (valid and same) and ((life > 0) and (generation > 0))

main-view? is fn (
  (device : Int, media : Int, base : Int, span : Int, inode : Int, generation : Int, size : Int, mode : Int, links : Int),
  (length : Int, permissions : Int)
) -> Boolean
  (size = length) and (mode = permissions)

bind-range-main is fn (
  (source : (Int, Int, Int, Int, Int, Int), name : List Int, object : Int, size : Int, mode : Int, description : Int),
  (origin : (Int, Int, List Int), number : Int, view : (Int, Int, Int, Int, Int, Int, Int, Int, Int), maximum : Int, capacity : Int, member : RangeMember)
) -> RangeMain
  key is (source, name, object, size, mode, description)
  matches is (object = number) and (main-view? (view, (size, mode)))
  (main-origin? (source, (origin, name))) and matches
    false then NoRangeMain
    true then hold-range-main ((key, member), start-range ((description, maximum, capacity), view))

confirmed-main? is fn (
  key : ((Int, Int, Int, Int, Int, Int), List Int, Int, Int, Int, Int),
  confirmed : Optional ((Int, Int, Int, Int, Int, Int), List Int, Int, Int, Int, Int)
) -> Boolean
  confirmed
    None then false
    Some approval then approval = key

confirm-range-main is fn (
  (origin : (Int, Int, List Int), query : (Int, List Int, Boolean, Int), object : Int, directory : Boolean, view : (Int, Int, Int, Int, Int, Int, Int, Int, Int)),
  (key : ((Int, Int, Int, Int, Int, Int), List Int, Int, Int, Int, Int), expected : (Int, List Int, Boolean, Int), allowed : (Int, Int, Int, Int, Int, Int, Int, Int, Int), maximum : Int, capacity : Int)
) -> RangeMain
  member is PinnedMember (origin, query, object, directory, view)
  (not directory) and ((query = expected) and (view = allowed))
    false then NoRangeMain
    true then bind-range-main (key, (origin, object, view, maximum, capacity, member))

select-range-main is fn (
  (member : RangeMember, key : ((Int, Int, Int, Int, Int, Int), List Int, Int, Int, Int, Int)),
  owner : Record (confirmed : Optional ((Int, Int, Int, Int, Int, Int), List Int, Int, Int, Int, Int), query : (Int, List Int, Boolean, Int), view : (Int, Int, Int, Int, Int, Int, Int, Int, Int), maximum : Int, capacity : Int)
) -> RangeMain
  selected is (key, owner query, owner view, owner maximum, owner capacity)
  confirmed-main? (key, owner confirmed)
    false then NoRangeMain
    true then approved-range-main (member, selected)

approved-range-main is fn (
  member : RangeMember,
  selected : (((Int, Int, Int, Int, Int, Int), List Int, Int, Int, Int, Int), (Int, List Int, Boolean, Int), (Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int)
) -> RangeMain
  member
    NoRangeMember then NoRangeMain
    PinnedMember fields then confirm-range-main (fields, selected)

pub range-open-main is fn (
  (member : RangeMember, approved : Optional ((Int, Int, Int, Int, Int, Int), List Int, Int, Int, Int, Int)),
  owner : Record (confirmed : Optional ((Int, Int, Int, Int, Int, Int), List Int, Int, Int, Int, Int), query : (Int, List Int, Boolean, Int), view : (Int, Int, Int, Int, Int, Int, Int, Int, Int), maximum : Int, capacity : Int)
) -> RangeMain
  approved
    None then NoRangeMain
    Some key then select-range-main ((member, key), owner)

held-range-key is fn (
  (key : ((Int, Int, Int, Int, Int, Int), List Int, Int, Int, Int, Int), state : RangeDescription, reference : (Int, Int), member : RangeMember)
) -> Optional ((Int, Int, Int, Int, Int, Int), List Int, Int, Int, Int, Int)
  Some key

idle-main is fn (
  (key : ((Int, Int, Int, Int, Int, Int), List Int, Int, Int, Int, Int), state : RangeDescription, reference : (Int, Int), member : RangeMember, ticket : (Int, Int, Int, Int, Int), call : RangeCall)
) -> RangeMain
  HoldingRangeMain (key, state, reference, member)

pub range-main-stop is fn (main : RangeMain) -> RangeMain
  main
    ReadingMain fields then idle-main fields
    otherwise main

pub range-main-key is fn (main : RangeMain) -> Optional ((Int, Int, Int, Int, Int, Int), List Int, Int, Int, Int, Int)
  absent : Optional ((Int, Int, Int, Int, Int, Int), List Int, Int, Int, Int, Int) is None
  range-main-stop main
    HoldingRangeMain fields then held-range-key fields
    otherwise absent

release-range-main is fn (
  (key : ((Int, Int, Int, Int, Int, Int), List Int, Int, Int, Int, Int), state : RangeDescription, reference : (Int, Int), member : RangeMember)
) -> RangeMain
  range-reply (range-close (state, reference))
    FileReleased then RangeMainReleased
    otherwise HoldingRangeMain (key, state, reference, member)

pub range-release-main is fn (main : RangeMain) -> RangeMain
  range-main-stop main
    HoldingRangeMain fields then release-range-main fields
    otherwise NoRangeMain

# TK-DEC-574. Keep the name from the program table separate from
# the main file name and the last query sent to the mount.
pub RangeRetention is Union
  NoRangeRetention
  HoldingRangeFile : ((Int, Int, List Int, Int, Int, Int, Int), RangeDescription, (Int, Int), RangeMember)
  ReadingRetained : ((Int, Int, List Int, Int, Int, Int, Int), RangeDescription, (Int, Int), RangeMember, (Int, Int, Int, Int, Int), RangeCall)
  RangeRetentionReleased

range-version is fn (
  (device : Int, media : Int, base : Int, span : Int, inode : Int, generation : Int, size : Int, mode : Int, links : Int)
) -> (Int, Int, Int, Int, Int, Int)
  (device, media, base, span, inode, generation)

consistent-range? is fn (
  (object : Int, selected : Int, description : Int, view : (Int, Int, Int, Int, Int, Int, Int, Int, Int)),
  original : Optional (Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int))
) -> Boolean
  original
    None then false
    Some fields then same-range-version? ((object = selected, description, view), fields)

same-range-version? is fn (
  (same : Boolean, description : Int, view : (Int, Int, Int, Int, Int, Int, Int, Int, Int)),
  (id : Int, before : (Int, Int, Int, Int, Int, Int, Int, Int, Int))
) -> Boolean
  shared is same or ((range-version before) = (range-version view))
  (description = id) and ((not shared) or (before = view))

retain-range-opened is fn (
  (key : (Int, Int, List Int, Int, Int, Int, Int), member : RangeMember), opened : RangeTransition
) -> RangeRetention
  range-acquired opened
    None then NoRangeRetention
    Some reference then HoldingRangeFile (key, range-state opened, reference, member)

retain-range-source is fn (
  (main : ((Int, Int, Int, Int, Int, Int), List Int, Int, Int, Int, Int), state : RangeDescription, reference : (Int, Int), primary : RangeMember),
  (key : (Int, Int, List Int, Int, Int, Int, Int), object : Int, version : Int, selected : Int, description : Int, view : (Int, Int, Int, Int, Int, Int, Int, Int, Int), maximum : Int, capacity : Int, member : RangeMember)
) -> RangeRetention
  current is (main-ticket? (main, (object, version))) and (not (description = version))
  same is consistent-range? ((object, selected, version, view), selected-view (state, reference))
  current and same
    false then NoRangeRetention
    true then retain-range-opened ((key, member), start-range ((description, maximum, capacity), view))

retain-range-idle is fn (
  main : RangeMain,
  (key : (Int, Int, List Int, Int, Int, Int, Int), object : Int, version : Int, selected : Int, description : Int, view : (Int, Int, Int, Int, Int, Int, Int, Int, Int), maximum : Int, capacity : Int, member : RangeMember)
) -> RangeRetention
  main
    HoldingRangeMain fields then retain-range-source (fields, (key, object, version, selected, description, view, maximum, capacity, member))
    otherwise NoRangeRetention

retain-range-choice is fn (
  (object : Int, version : Int, name : List Int, selected : Int, size : Int, mode : Int, description : Int),
  (main : RangeMain, origin : (Int, Int, List Int), number : Int, view : (Int, Int, Int, Int, Int, Int, Int, Int, Int), maximum : Int, capacity : Int, member : RangeMember)
) -> RangeRetention
  key is (object, version, name, selected, size, mode, description)
  valid is name fold (not (empty? name)) { ok, b } ok and ((b > 0) and (b < 256))
  source is valid and (origin = (object, version, name))
  target is (number = selected) and (main-view? (view, (size, mode)))
  source and target
    false then NoRangeRetention
    true then retain-range-idle (main, (key, object, version, selected, description, view, maximum, capacity, member))

retain-range-member is fn (
  (origin : (Int, Int, List Int), query : (Int, List Int, Boolean, Int), number : Int, directory : Boolean, view : (Int, Int, Int, Int, Int, Int, Int, Int, Int)),
  (main : RangeMain, key : (Int, Int, List Int, Int, Int, Int, Int), expected : (Int, List Int, Boolean, Int), allowed : (Int, Int, Int, Int, Int, Int, Int, Int, Int), maximum : Int, capacity : Int)
) -> RangeRetention
  member is PinnedMember (origin, query, number, directory, view)
  (not directory) and ((query = expected) and (view = allowed))
    false then NoRangeRetention
    true then retain-range-choice (key, (main, origin, number, view, maximum, capacity, member))

confirmed-retention? is fn (
  key : (Int, Int, List Int, Int, Int, Int, Int), confirmed : Optional (Int, Int, List Int, Int, Int, Int, Int)
) -> Boolean
  confirmed
    None then false
    Some choice then key = choice

retain-range-pin is fn (
  member : RangeMember,
  (main : RangeMain, key : (Int, Int, List Int, Int, Int, Int, Int), query : (Int, List Int, Boolean, Int), view : (Int, Int, Int, Int, Int, Int, Int, Int, Int), maximum : Int, capacity : Int)
) -> RangeRetention
  member
    NoRangeMember then NoRangeRetention
    PinnedMember fields then retain-range-member (fields, (main, key, query, view, maximum, capacity))

retain-range-confirmed is fn (
  (main : RangeMain, member : RangeMember, key : (Int, Int, List Int, Int, Int, Int, Int)),
  owner : Record (confirmed : Optional (Int, Int, List Int, Int, Int, Int, Int), query : (Int, List Int, Boolean, Int), view : (Int, Int, Int, Int, Int, Int, Int, Int, Int), maximum : Int, capacity : Int)
) -> RangeRetention
  confirmed-retention? (key, owner confirmed)
    false then NoRangeRetention
    true then retain-range-pin (member, (main, key, owner query, owner view, owner maximum, owner capacity))

pub range-retain is fn (
  (main : RangeMain, member : RangeMember, approved : Optional (Int, Int, List Int, Int, Int, Int, Int)),
  owner : Record (confirmed : Optional (Int, Int, List Int, Int, Int, Int, Int), query : (Int, List Int, Boolean, Int), view : (Int, Int, Int, Int, Int, Int, Int, Int, Int), maximum : Int, capacity : Int)
) -> RangeRetention
  approved
    None then NoRangeRetention
    Some key then retain-range-confirmed ((main, member, key), owner)

retained-range-key is fn (
  (key : (Int, Int, List Int, Int, Int, Int, Int), state : RangeDescription, reference : (Int, Int), member : RangeMember)
) -> Optional (Int, Int, List Int, Int, Int, Int, Int)
  Some key

idle-retained is fn (
  (key : (Int, Int, List Int, Int, Int, Int, Int), state : RangeDescription, reference : (Int, Int), member : RangeMember, ticket : (Int, Int, Int, Int, Int), call : RangeCall)
) -> RangeRetention
  HoldingRangeFile (key, state, reference, member)

pub range-retained-stop is fn (hold : RangeRetention) -> RangeRetention
  hold
    ReadingRetained fields then idle-retained fields
    otherwise hold

pub range-retained-key is fn (hold : RangeRetention) -> Optional (Int, Int, List Int, Int, Int, Int, Int)
  absent : Optional (Int, Int, List Int, Int, Int, Int, Int) is None
  range-retained-stop hold
    HoldingRangeFile fields then retained-range-key fields
    otherwise absent

release-range-retained is fn (
  (key : (Int, Int, List Int, Int, Int, Int, Int), state : RangeDescription, reference : (Int, Int), member : RangeMember)
) -> RangeRetention
  range-reply (range-close (state, reference))
    FileReleased then RangeRetentionReleased
    otherwise HoldingRangeFile (key, state, reference, member)

pub range-release-retained is fn (hold : RangeRetention) -> RangeRetention
  range-retained-stop hold
    HoldingRangeFile fields then release-range-retained fields
    otherwise NoRangeRetention

# TK-DEC-561. Only an observed external directory can select the
# mount itself. Its inode belongs to the filesystem owner.
directory-stat-visible is fn (
  (key : (Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int)), storage : (Int, Int, Int, Int), times : (Int, Int, Int, Int, Int, Int)),
  (expected : Int, allowed : (Int, Int, Int, Int, Int, Int, Int, Int, Int), device : Int, user : Int, group : Int)
) -> Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int))
  absent : Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int)) is None
  same is (expected > 0) and (stat-matches? ((expected, allowed), key))
  same and (valid-member-view? allowed)
    false then absent
    true then stat-ownership ((4, device, user, group, allowed, times), storage)

root-stat-confirmed is fn (
  (pending : Optional Int, observation : ((Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int)), (Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int))),
  (owner : Int, allowed : (Int, Int, Int, Int, Int, Int, Int, Int, Int), device : Int, user : Int, group : Int)
) -> Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int))
  absent : Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int)) is None
  pending = (Some owner)
    false then absent
    true then directory-stat-visible (observation, (owner, allowed, device, user, group))

root-stat-mount is fn (
  selection : (Optional Int, ((Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int)), (Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int))), grant : Optional (Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int, Int)
) -> Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int))
  absent : Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int)) is None
  grant
    None then absent
    Some permission then root-stat-confirmed (selection, permission)

pub range-root-stat is fn (
  pending : Optional Int,
  (observation : Optional ((Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int)), (Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int)), grant : Optional (Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int, Int))
) -> Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int))
  absent : Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int)) is None
  observation
    None then absent
    Some fields then root-stat-mount ((pending, fields), grant)

# TK-DEC-562. The directory owner has already checked the live
# pair and listing. The same view still needs a mount confirmation.
listed-stat-mount is fn (
  facts : ((Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int)), (Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int)), grant : Optional (Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int, Int)
) -> Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int))
  absent : Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int)) is None
  grant
    None then absent
    Some permission then directory-stat-visible (facts, permission)

pub range-directory-stat is fn (
  observation : Optional ((Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int)), (Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int)), grant : Optional (Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int, Int)
) -> Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int))
  absent : Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int)) is None
  observation
    None then absent
    Some fields then listed-stat-mount (fields, grant)

# TK-DEC-547. Keep the candidate only after both owners have confirmed
# the same first reference. Duplicates and closes have their own rules.
installed-range is fn (transition : RangeTransition, (id : Int, serial : Int)) -> RangeDescription
  state is range-state transition
  expected is (id, serial)
  fresh is (id > 0) and (serial = 1)
  acquired is same-reference? (expected, range-acquired transition)
  live is range-io-reference (state, Some expected)
  (fresh and acquired) and (same-reference? (expected, live))
    true then state
    false then NoRangeFile

pub range-installed is fn (transition : RangeTransition, confirmed : Optional (Int, Int)) -> RangeDescription
  confirmed
    None then NoRangeFile
    Some reference then installed-range (transition, reference)

# TK-DEC-732. One entry per installed description. Other providers
# may hold intervening identities. Closing never lowers the last id.
pub RangeFiles is Union
  RangeOwners : (Int, List (Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int, List Int, Int, Int))

pub RangeUpdate is Union
  UnchangedRanges : RangeFiles
  ChangedRanges : RangeFiles

pub empty-ranges is fn () -> RangeFiles
  rows : List (Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int, List Int, Int, Int) is Empty
  RangeOwners (0, rows)

pub ranges-changed? is fn (update : RangeUpdate) -> Boolean
  update
    UnchangedRanges files then false
    ChangedRanges files then true

pub ranges-result is fn (update : RangeUpdate) -> RangeFiles
  update
    UnchangedRanges files then files
    ChangedRanges files then files

find-range is fn (
  (prior : RangeDescription, reference : (Int, Int)),
  (id : Int, view : (Int, Int, Int, Int, Int, Int, Int, Int, Int), position : Int, next : Int, live : List Int, maximum : Int, quantum : Int)
) -> RangeDescription
  range-reference? ((id, live), reference)
    false then prior
    true then LiveRange (id, view, position, next, live, maximum, quantum)

find-owner is fn (
  (last : Int, rows : List (Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int, List Int, Int, Int)),
  reference : (Int, Int)
) -> RangeDescription
  rows fold NoRangeFile { prior, row } find-range ((prior, reference), row)

range-owner is fn (files : RangeFiles, reference : (Int, Int)) -> RangeDescription
  files
    RangeOwners data then find-owner (data, reference)

pub ranges-file is fn (files : RangeFiles, selected : Optional (Int, Int)) -> RangeDescription
  selected
    None then NoRangeFile
    Some reference then range-owner (files, reference)

append-owner is fn (
  (last : Int, rows : List (Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int, List Int, Int, Int)),
  (id : Int, view : (Int, Int, Int, Int, Int, Int, Int, Int, Int), position : Int, next : Int, live : List Int, maximum : Int, quantum : Int)
) -> RangeUpdate
  row is (id, view, position, next, live, maximum, quantum)
  id > last
    false then UnchangedRanges (RangeOwners (last, rows))
    true then ChangedRanges (RangeOwners (id, rows append row))

install-range is fn (files : RangeFiles, state : RangeDescription) -> RangeUpdate
  state
    NoRangeFile then UnchangedRanges files
    LiveRange row then add-owner (files, row)

add-owner is fn (
  files : RangeFiles, row : (Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int, List Int, Int, Int)
) -> RangeUpdate
  files
    RangeOwners data then append-owner (data, row)

pub ranges-install is fn (
  files : RangeFiles, (transition : RangeTransition, confirmed : Optional (Int, Int))
) -> RangeUpdate
  install-range (files, range-installed (transition, confirmed))

# TK-DEC-733. The caller retains the original table while the file
# owners acquire an alias and then close any displaced references.
pub RangeEdit is Union
  NoRangeEdit : RangeFiles
  EditingRanges : (RangeFiles, RangeFiles, Optional (Int, Int), List (Int, Int, Int, Boolean))

owner-number is fn (
  (id : Int, view : (Int, Int, Int, Int, Int, Int, Int, Int, Int), position : Int, next : Int, live : List Int, maximum : Int, quantum : Int)
) -> Int
  id

keep-range is fn (
  (last : Int, rows : List (Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int, List Int, Int, Int)),
  (id : Int, replacement : RangeDescription)
) -> RangeFiles
  others is rows select { row } not ((owner-number row) = id)
  replacement
    NoRangeFile then RangeOwners (last, others)
    LiveRange row then RangeOwners (last, others append row)

replace-range is fn (files : RangeFiles, (id : Int, replacement : RangeDescription)) -> RangeFiles
  files
    RangeOwners data then keep-range (data, (id, replacement))

drop-reference is fn (
  files : RangeFiles, (fd : Int, id : Int, serial : Int, final : Boolean)
) -> RangeUpdate
  pair is (id, serial)
  closed is range-close (range-owner (files, pair), pair)
  (fd >= 0) and ((range-released closed) = (Some final))
    false then UnchangedRanges files
    true then ChangedRanges (replace-range (files, (id, range-state closed)))

drop-next is fn (prior : RangeUpdate, row : (Int, Int, Int, Boolean)) -> RangeUpdate
  prior
    UnchangedRanges files then prior
    ChangedRanges files then drop-reference (files, row)

prepare-releases is fn (
  (original : RangeFiles, files : RangeFiles, acquired : Optional (Int, Int)), releases : List (Int, Int, Int, Boolean)
) -> RangeEdit
  start is ChangedRanges files
  done is releases fold start { prior, row } drop-next (prior, row)
  done
    UnchangedRanges partial then NoRangeEdit original
    ChangedRanges updated then EditingRanges (original, updated, acquired, releases)

prepare-copy is fn (
  (files : RangeFiles, releases : List (Int, Int, Int, Boolean)), (id : Int, serial : Int)
) -> RangeEdit
  pair is (id, serial)
  shared is range-duplicate (range-owner (files, pair), pair)
  range-acquired shared
    None then NoRangeEdit files
    Some reference then prepare-releases ((files, replace-range (files, (id, range-state shared)), Some reference), releases)

prepare-closes is fn (files : RangeFiles, releases : List (Int, Int, Int, Boolean)) -> RangeEdit
  absent : Optional (Int, Int) is None
  empty? releases
    true then NoRangeEdit files
    false then prepare-releases ((files, files, absent), releases)

pub ranges-prepare is fn (
  files : RangeFiles, (source : Optional (Int, Int), releases : List (Int, Int, Int, Boolean))
) -> RangeEdit
  source
    None then prepare-closes (files, releases)
    Some pair then prepare-copy ((files, releases), pair)

edit-report is fn (
  (original : RangeFiles, files : RangeFiles, acquired : Optional (Int, Int), releases : List (Int, Int, Int, Boolean))
) -> Record (valid : Boolean, acquired : Optional (Int, Int), releases : List (Int, Int, Int, Boolean))
  (valid is true, acquired is acquired, releases is releases)

pub ranges-report is fn (edit : RangeEdit) -> Record (valid : Boolean, acquired : Optional (Int, Int), releases : List (Int, Int, Int, Boolean))
  absent : Optional (Int, Int) is None
  rows : List (Int, Int, Int, Boolean) is Empty
  edit
    NoRangeEdit files then (valid is false, acquired is absent, releases is rows)
    EditingRanges data then edit-report data

match-release is fn (
  (left : List (Int, Int, Int, Boolean), valid : Boolean), row : (Int, Int, Int, Boolean)
) -> (List (Int, Int, Int, Boolean), Boolean)
  left
    Empty then (left, false)
    Entry (head, rest) then (rest, valid and (head = row))

all-released? is fn ((left : List (Int, Int, Int, Boolean), valid : Boolean)) -> Boolean
  valid and (empty? left)

finish-edit is fn (
  (original : RangeFiles, files : RangeFiles, acquired : Optional (Int, Int), releases : List (Int, Int, Int, Boolean)),
  confirmation : Record (valid : Boolean, acquired : Optional (Int, Int), releases : List (Int, Int, Int, Boolean))
) -> RangeUpdate
  matched is (confirmation releases) fold (releases, true) { prior, row } match-release (prior, row)
  same is same-read-reference? (acquired, confirmation acquired)
  (confirmation valid) and (same and (all-released? matched))
    false then UnchangedRanges original
    true then ChangedRanges files

pub ranges-finish is fn (
  edit : RangeEdit, confirmation : Record (valid : Boolean, acquired : Optional (Int, Int), releases : List (Int, Int, Int, Boolean))
) -> RangeUpdate
  edit
    NoRangeEdit files then UnchangedRanges files
    EditingRanges data then finish-edit (data, confirmation)

# TK-DEC-489. Preserve the decoded invocation through every provider
# piece. The proposed transition stays private until target acceptance.
pub RangeReceipt is Union
  CheckedRange : (RangeDescription, RangeTransition, Optional (Int, Int), Optional Int, Int)

requested-range is fn (
  state : RangeDescription,
  (request : Record (reference : Optional (Int, Int), offset : Optional Int, count : Int), capacity : Optional Int)
) -> RangeStage
  request reference
    None then NoRangeTransfer (state, NoFileReference)
    Some pair then range-prepare (state, (pair, request offset, request count, capacity))

pub range-call is fn (
  state : RangeDescription,
  (request : Record (reference : Optional (Int, Int), offset : Optional Int, count : Int), capacity : Optional Int)
) -> RangeCall
  stage is requested-range (state, (request, capacity))
  PendingRange (state, stage, request reference, request offset, request count)

pending-stage is fn (
  (state : RangeDescription, stage : RangeStage, reference : Optional (Int, Int), supplied : Optional Int, count : Int)
) -> RangeStage
  stage

call-stage is fn (call : RangeCall) -> RangeStage
  call
    PendingRange fields then pending-stage fields

pub range-call-request is fn (call : RangeCall) -> Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int)
  range-request (call-stage call)

# TK-DEC-545. The live reference was checked before ReadingRange.
# Aliases share the description. A new open of the same view does not.
provider-key is fn (
  (id : Int, view : (Int, Int, Int, Int, Int, Int, Int, Int, Int), position : Int, next : Int, live : List Int, maximum : Int, quantum : Int),
  (offset : Int, amount : Int)
) -> Optional (Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int)
  absent : Optional (Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int) is None
  amount > 0
    false then absent
    true then Some (id, view, offset, amount)

assembly-key is fn (
  (state : RangeDescription, sequential : Boolean, offset : Int, amount : Int, data : List Int)
) -> Optional (Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int)
  absent : Optional (Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int) is None
  state
    NoRangeFile then absent
    LiveRange fields then provider-key (fields, (offset, amount))

initial-provider is fn (
  (state : RangeDescription, sequential : Boolean, offset : Int, amount : Int, data : List Int)
) -> Optional (Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int)
  absent : Optional (Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int) is None
  empty? data
    false then absent
    true then assembly-key (state, sequential, offset, amount, data)

pub range-provider-request is fn (call : RangeCall) -> Optional (Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int)
  absent : Optional (Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int) is None
  call-stage call
    NoRangeTransfer fields then absent
    ReadingRange fields then initial-provider fields

pub range-call-transfer is fn (call : RangeCall) -> Optional List Int
  range-transfer (call-stage call)

collect-range is fn (
  (state : RangeDescription, stage : RangeStage, reference : Optional (Int, Int), supplied : Optional Int, count : Int),
  incoming : Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, List Int)
) -> RangeCall
  PendingRange (state, range-receive (stage, incoming), reference, supplied, count)

pub range-call-receive is fn (
  call : RangeCall, incoming : Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, List Int)
) -> RangeCall
  call
    PendingRange fields then collect-range (fields, incoming)

# TK-DEC-543. Only an accepted addition to the private assembly
# leaves a ReadingRange. A missing next window alone is ambiguous.
pub RangeCollection is Union
  CollectedRange : (RangeCall, Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, List Int))

pub range-call-collect is fn (
  call : RangeCall, incoming : Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, List Int)
) -> RangeCollection
  absent : Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, List Int) is None
  updated is range-call-receive (call, incoming)
  call-stage updated
    ReadingRange fields then CollectedRange (updated, incoming)
    NoRangeTransfer fields then CollectedRange (updated, absent)

collected-call is fn (
  (call : RangeCall, accepted : Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, List Int))
) -> RangeCall
  call

pub range-collected-call is fn (collection : RangeCollection) -> RangeCall
  collection
    CollectedRange fields then collected-call fields

collected-report is fn (
  (call : RangeCall, accepted : Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, List Int))
) -> (Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, List Int), Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int))
  (accepted, range-call-request call)

pub range-collection-report is fn (
  collection : RangeCollection
) -> (Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, List Int), Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int))
  collection
    CollectedRange fields then collected-report fields

# TK-DEC-548. Expose the report first. Return the updated call only
# through the operation that checks the provider's reply.
pub RangeProposal is Union
  AwaitingProvider : RangeCollection

provider-origin is fn (
  (id : Int, view : (Int, Int, Int, Int, Int, Int, Int, Int, Int), position : Int, next : Int, live : List Int, maximum : Int, quantum : Int),
  (offset : Int, amount : Int)
) -> Optional (Int, Int, Int)
  Some (id, offset, amount)

assembly-origin is fn (
  (state : RangeDescription, sequential : Boolean, offset : Int, amount : Int, data : List Int)
) -> Optional (Int, Int, Int)
  absent : Optional (Int, Int, Int) is None
  state
    NoRangeFile then absent
    LiveRange fields then provider-origin (fields, (offset, amount))

range-proposal-origin is fn (stage : RangeStage) -> Optional (Int, Int, Int)
  absent : Optional (Int, Int, Int) is None
  stage
    NoRangeTransfer fields then absent
    ReadingRange fields then assembly-origin fields

pub range-provider-collect is fn (
  call : RangeCall, incoming : Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, List Int)
) -> RangeProposal
  AwaitingProvider (range-call-collect (call, incoming))

proposal-report is fn (
  (call : RangeCall, accepted : Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, List Int))
) -> (Optional (Int, Int, Int), Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, List Int), Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int))
  (range-proposal-origin (call-stage call), accepted, range-call-request call)

collected-proposal is fn (collection : RangeCollection) -> (Optional (Int, Int, Int), Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, List Int), Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int))
  collection
    CollectedRange fields then proposal-report fields

pub range-provider-report is fn (proposal : RangeProposal) -> (Optional (Int, Int, Int), Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, List Int), Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int))
  proposal
    AwaitingProvider collection then collected-proposal collection

matches-start? is fn (key : (Int, Int, Int), expected : Optional (Int, Int, Int)) -> Boolean
  expected
    None then false
    Some start then key = start

same-start? is fn (expected : Optional (Int, Int, Int), observed : Optional (Int, Int, Int)) -> Boolean
  observed
    None then false
    Some key then matches-start? (key, expected)

matches-collected? is fn (piece : ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, List Int), expected : Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, List Int)) -> Boolean
  expected
    None then false
    Some original then piece = original

same-collected? is fn (expected : Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, List Int), observed : Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, List Int)) -> Boolean
  observed
    None then false
    Some piece then matches-collected? (piece, expected)

matches-next? is fn (window : ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int), expected : Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int)) -> Boolean
  expected
    None then false
    Some original then window = original

finished-window? is fn (window : Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int)) -> Boolean
  window
    None then true
    Some more then false

same-next? is fn (expected : Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int), observed : Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int)) -> Boolean
  observed
    None then finished-window? expected
    Some window then matches-next? (window, expected)

agreed-proposal? is fn (
  (origin : Optional (Int, Int, Int), accepted : Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, List Int), remaining : Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int)),
  (key : Optional (Int, Int, Int), received : Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, List Int), following : Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int))
) -> Boolean
  same is (same-start? (origin, key)) and (same-collected? (accepted, received))
  same and (same-next? (remaining, following))

reject-call is fn (call : RangeCall) -> RangeCall
  absent : Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, List Int) is None
  range-call-receive (call, absent)

advance-proposal is fn (
  collection : RangeCollection,
  confirmed : (Optional (Int, Int, Int), Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, List Int), Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int))
) -> RangeCall
  call is range-collected-call collection
  agreed-proposal? (collected-proposal collection, confirmed)
    true then call
    false then reject-call call

pub range-provider-advance is fn (
  proposal : RangeProposal,
  confirmed : (Optional (Int, Int, Int), Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, List Int), Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int))
) -> RangeCall
  proposal
    AwaitingProvider collection then advance-proposal (collection, confirmed)

# TK-DEC-572, TK-DEC-575. The caller authorized one positional read.
# Check space for the actual result before admitting the range call.
private-window-fits? is fn (
  (id : Int, view : (Int, Int, Int, Int, Int, Int, Int, Int, Int), position : Int, next : Int, live : List Int, maximum : Int, capacity : Int),
  (offset : Int, count : Int, limit : Int)
) -> Boolean
  bounded is (limit > 0) and (count <= limit)
  fits is file-advance-fits? (offset, count, maximum)
  (bounded and fits) and ((file-read-size (range-size view, offset, count, limit)) <= capacity)

private-window-available? is fn (state : RangeDescription, interval : (Int, Int, Int)) -> Boolean
  state
    NoRangeFile then false
    LiveRange fields then private-window-fits? (fields, interval)

private-window-call is fn (
  (state : RangeDescription, reference : (Int, Int)), (offset : Int, count : Int, limit : Int)
) -> RangeCall
  request is (reference is Some reference, offset is Some offset, count is count)
  range-call (state, (request, Some limit))

main-ticket? is fn (
  (source : (Int, Int, Int, Int, Int, Int), name : List Int, object : Int, size : Int, mode : Int, id : Int),
  (number : Int, description : Int)
) -> Boolean
  (object = number) and (id = description)

start-main-window is fn (
  (key : ((Int, Int, Int, Int, Int, Int), List Int, Int, Int, Int, Int), state : RangeDescription, reference : (Int, Int), member : RangeMember),
  (limit : Int, tag : Int, object : Int, id : Int, offset : Int, count : Int)
) -> RangeMain
  interval is (offset, count, limit)
  (main-ticket? (key, (object, id))) and (private-window-available? (state, interval))
    false then HoldingRangeMain (key, state, reference, member)
    true then ReadingMain (key, state, reference, member, (tag, object, id, offset, count), private-window-call ((state, reference), interval))

apply-main-ticket is fn (
  (main : RangeMain, limit : Int), (tag : Int, object : Int, id : Int, offset : Int, count : Int)
) -> RangeMain
  main
    HoldingRangeMain held then start-main-window (held, (limit, tag, object, id, offset, count))
    otherwise range-main-stop main

pub range-main-window is fn (
  main : RangeMain, (limit : Int, ticket : Optional (Int, Int, Int, Int, Int))
) -> RangeMain
  ticket
    None then range-main-stop main
    Some request then apply-main-ticket ((main, limit), request)

main-read-call is fn (
  (key : ((Int, Int, Int, Int, Int, Int), List Int, Int, Int, Int, Int), state : RangeDescription, reference : (Int, Int), member : RangeMember, ticket : (Int, Int, Int, Int, Int), call : RangeCall)
) -> RangeCall
  call

pub range-main-request is fn (main : RangeMain) -> Optional (Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int)
  absent : Optional (Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int) is None
  main
    ReadingMain fields then range-provider-request (main-read-call fields)
    otherwise absent

missing-window-report is fn (
  piece : Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, List Int)
) -> (Optional (Int, Int, Int), Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, List Int), Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int))
  origin : Optional (Int, Int, Int) is None
  missing : Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, List Int) is None
  remaining : Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int) is None
  (origin, missing, remaining)

pub range-main-report is fn (
  main : RangeMain, piece : Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, List Int)
) -> (Optional (Int, Int, Int), Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, List Int), Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int))
  main
    ReadingMain fields then range-provider-report (range-provider-collect (main-read-call fields, piece))
    otherwise missing-window-report piece

advance-main-window is fn (
  (key : ((Int, Int, Int, Int, Int, Int), List Int, Int, Int, Int, Int), state : RangeDescription, reference : (Int, Int), member : RangeMember, ticket : (Int, Int, Int, Int, Int), call : RangeCall),
  (piece : Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, List Int), confirmation : (Optional (Int, Int, Int), Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, List Int), Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int)))
) -> RangeMain
  proposal is range-provider-collect (call, piece)
  ReadingMain (key, state, reference, member, ticket, range-provider-advance (proposal, confirmation))

pub range-main-advance is fn (
  (main : RangeMain, piece : Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, List Int)),
  confirmation : (Optional (Int, Int, Int), Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, List Int), Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int))
) -> RangeMain
  main
    ReadingMain fields then advance-main-window (fields, (piece, confirmation))
    otherwise main

empty-window-answer is fn ((state : RangeDescription, reply : FileReply)) -> Optional List Int
  reply-bytes reply

private-window-bytes is fn (call : RangeCall) -> Optional List Int
  call-stage call
    NoRangeTransfer fields then empty-window-answer fields
    ReadingRange fields then range-offer fields

main-answer is fn (
  (key : ((Int, Int, Int, Int, Int, Int), List Int, Int, Int, Int, Int), state : RangeDescription, reference : (Int, Int), member : RangeMember, ticket : (Int, Int, Int, Int, Int), call : RangeCall)
) -> Record (ticket : Optional (Int, Int, Int, Int, Int), bytes : Optional List Int)
  (ticket is Some ticket, bytes is private-window-bytes call)

pub range-main-answer is fn (main : RangeMain) -> Record (ticket : Optional (Int, Int, Int, Int, Int), bytes : Optional List Int)
  absent : Optional (Int, Int, Int, Int, Int) is None
  missing : Optional List Int is None
  main
    ReadingMain fields then main-answer fields
    otherwise (ticket is absent, bytes is missing)

# The interpreter reader also needs the entire selection on reply.
retained-ticket? is fn (
  (object : Int, version : Int, name : List Int, selected : Int, size : Int, mode : Int, id : Int),
  (number : Int, description : Int)
) -> Boolean
  (selected = number) and (id = description)

start-retained-window is fn (
  (key : (Int, Int, List Int, Int, Int, Int, Int), state : RangeDescription, reference : (Int, Int), member : RangeMember),
  (limit : Int, tag : Int, object : Int, id : Int, offset : Int, count : Int)
) -> RangeRetention
  interval is (offset, count, limit)
  (retained-ticket? (key, (object, id))) and (private-window-available? (state, interval))
    false then HoldingRangeFile (key, state, reference, member)
    true then ReadingRetained (key, state, reference, member, (tag, object, id, offset, count), private-window-call ((state, reference), interval))

apply-retained-ticket is fn (
  (hold : RangeRetention, limit : Int), (tag : Int, object : Int, id : Int, offset : Int, count : Int)
) -> RangeRetention
  hold
    HoldingRangeFile held then start-retained-window (held, (limit, tag, object, id, offset, count))
    otherwise range-retained-stop hold

pub range-retained-window is fn (
  hold : RangeRetention, (limit : Int, ticket : Optional (Int, Int, Int, Int, Int))
) -> RangeRetention
  ticket
    None then range-retained-stop hold
    Some request then apply-retained-ticket ((hold, limit), request)

retained-read-call is fn (
  (key : (Int, Int, List Int, Int, Int, Int, Int), state : RangeDescription, reference : (Int, Int), member : RangeMember, ticket : (Int, Int, Int, Int, Int), call : RangeCall)
) -> RangeCall
  call

pub range-retained-request is fn (hold : RangeRetention) -> Optional (Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int)
  absent : Optional (Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int) is None
  hold
    ReadingRetained fields then range-provider-request (retained-read-call fields)
    otherwise absent

pub range-retained-report is fn (
  hold : RangeRetention, piece : Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, List Int)
) -> (Optional (Int, Int, Int), Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, List Int), Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int))
  hold
    ReadingRetained fields then range-provider-report (range-provider-collect (retained-read-call fields, piece))
    otherwise missing-window-report piece

advance-retained-window is fn (
  (key : (Int, Int, List Int, Int, Int, Int, Int), state : RangeDescription, reference : (Int, Int), member : RangeMember, ticket : (Int, Int, Int, Int, Int), call : RangeCall),
  (piece : Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, List Int), confirmation : (Optional (Int, Int, Int), Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, List Int), Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int)))
) -> RangeRetention
  proposal is range-provider-collect (call, piece)
  ReadingRetained (key, state, reference, member, ticket, range-provider-advance (proposal, confirmation))

pub range-retained-advance is fn (
  (hold : RangeRetention, piece : Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, List Int)),
  confirmation : (Optional (Int, Int, Int), Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, List Int), Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int))
) -> RangeRetention
  hold
    ReadingRetained fields then advance-retained-window (fields, (piece, confirmation))
    otherwise hold

retained-answer is fn (
  (key : (Int, Int, List Int, Int, Int, Int, Int), state : RangeDescription, reference : (Int, Int), member : RangeMember, ticket : (Int, Int, Int, Int, Int), call : RangeCall)
) -> Record (selection : Optional (Int, Int, List Int, Int, Int, Int, Int), ticket : Optional (Int, Int, Int, Int, Int), bytes : Optional List Int)
  (selection is Some key, ticket is Some ticket, bytes is private-window-bytes call)

pub range-retained-answer is fn (hold : RangeRetention) -> Record (selection : Optional (Int, Int, List Int, Int, Int, Int, Int), ticket : Optional (Int, Int, Int, Int, Int), bytes : Optional List Int)
  absent : Optional (Int, Int, Int, Int, Int) is None
  missing : Optional List Int is None
  hold
    ReadingRetained fields then retained-answer fields
    otherwise (selection is range-retained-key hold, ticket is absent, bytes is missing)

# TK-DEC-584. Acquire the second description here so the original
# reference cannot be replaced between selection and dispatch.
pub ProgramRanges is Union
  NoProgramRanges
  PrivateRanges : (RangeMain, RangeRetention)

pub range-program-direct is fn (main : RangeMain) -> ProgramRanges
  main
    HoldingRangeMain fields then PrivateRanges (main, NoRangeRetention)
    otherwise NoProgramRanges

pub range-program-pair is fn (
  (main : RangeMain, member : RangeMember, approved : Optional (Int, Int, List Int, Int, Int, Int, Int)),
  owner : Record (confirmed : Optional (Int, Int, List Int, Int, Int, Int, Int), query : (Int, List Int, Boolean, Int), view : (Int, Int, Int, Int, Int, Int, Int, Int, Int), maximum : Int, capacity : Int)
) -> ProgramRanges
  held is range-retain ((main, member, approved), owner)
  held
    HoldingRangeFile fields then PrivateRanges (main, held)
    otherwise NoProgramRanges

# TK-DEC-601. Attach from the current answer without a second copy
# of the main handle. The format owner interprets the ticket and data.
attachment-ticket? is fn (
  received : Optional (Int, Int, Int, Int, Int), approved : Optional (Int, Int, Int, Int, Int)
) -> Boolean
  received
    None then false
    Some ticket then matches-read-ticket? (ticket, approved)

matches-read-ticket? is fn (ticket : (Int, Int, Int, Int, Int), approved : Optional (Int, Int, Int, Int, Int)) -> Boolean
  approved
    None then false
    Some expected then ticket = expected

attachment-bytes? is fn (received : Optional List Int, approved : Optional List Int) -> Boolean
  received
    None then false
    Some bytes then (not (empty? bytes)) and (same-bytes? (bytes, approved))

attachment-answer? is fn (
  actual : Record (ticket : Optional (Int, Int, Int, Int, Int), bytes : Optional List Int),
  accepted : Record (ticket : Optional (Int, Int, Int, Int, Int), bytes : Optional List Int)
) -> Boolean
  (attachment-ticket? (actual ticket, accepted ticket)) and (attachment-bytes? (actual bytes, accepted bytes))

attachment-main is fn (
  (main : RangeMain, held : RangeRetention),
  accepted : Record (ticket : Optional (Int, Int, Int, Int, Int), bytes : Optional List Int)
) -> RangeMain
  held
    NoRangeRetention then completed-main (main, attachment-answer? (range-main-answer main, accepted))
    otherwise NoRangeMain

completed-main is fn (main : RangeMain, same : Boolean) -> RangeMain
  same
    true then range-main-stop main
    false then NoRangeMain

attached-main is fn (
  files : ProgramRanges, accepted : Record (ticket : Optional (Int, Int, Int, Int, Int), bytes : Optional List Int)
) -> RangeMain
  files
    NoProgramRanges then NoRangeMain
    PrivateRanges readers then attachment-main (readers, accepted)

pub range-program-attach is fn (
  (files : ProgramRanges, member : RangeMember, approved : Optional (Int, Int, List Int, Int, Int, Int, Int)),
  (accepted : Record (ticket : Optional (Int, Int, Int, Int, Int), bytes : Optional List Int), owner : Record (confirmed : Optional (Int, Int, List Int, Int, Int, Int, Int), query : (Int, List Int, Boolean, Int), view : (Int, Int, Int, Int, Int, Int, Int, Int, Int), maximum : Int, capacity : Int))
) -> ProgramRanges
  range-program-pair ((attached-main (files, accepted), member, approved), owner)

reader-keys is fn (
  (main : RangeMain, held : RangeRetention)
) -> Record (main : Optional ((Int, Int, Int, Int, Int, Int), List Int, Int, Int, Int, Int), retained : Optional (Int, Int, List Int, Int, Int, Int, Int))
  (main is range-main-key main, retained is range-retained-key held)

pub range-program-keys is fn (
  files : ProgramRanges
) -> Record (main : Optional ((Int, Int, Int, Int, Int, Int), List Int, Int, Int, Int, Int), retained : Optional (Int, Int, List Int, Int, Int, Int, Int))
  files
    NoProgramRanges then reader-keys (NoRangeMain, NoRangeRetention)
    PrivateRanges readers then reader-keys readers

stop-readers is fn ((main : RangeMain, held : RangeRetention)) -> ProgramRanges
  PrivateRanges (range-main-stop main, range-retained-stop held)

pub range-program-stop is fn (files : ProgramRanges) -> ProgramRanges
  files
    NoProgramRanges then NoProgramRanges
    PrivateRanges readers then stop-readers readers

pub ProgramClose is Union
  ProgramCloseResults : (RangeMain, RangeRetention)

release-readers is fn ((main : RangeMain, held : RangeRetention)) -> ProgramClose
  ProgramCloseResults (range-release-main main, range-release-retained held)

pub range-program-release is fn (files : ProgramRanges) -> ProgramClose
  files
    NoProgramRanges then ProgramCloseResults (NoRangeMain, NoRangeRetention)
    PrivateRanges readers then release-readers readers

pub range-program-closed-keys is fn (
  result : ProgramClose
) -> Record (main : Optional ((Int, Int, Int, Int, Int, Int), List Int, Int, Int, Int, Int), retained : Optional (Int, Int, List Int, Int, Int, Int, Int))
  result
    ProgramCloseResults readers then reader-keys readers

reading-main? is fn (main : RangeMain) -> Boolean
  main
    ReadingMain fields then true
    otherwise false

reading-retained? is fn (held : RangeRetention) -> Boolean
  held
    ReadingRetained fields then true
    otherwise false

# TK-DEC-607. A grant must name the actual private description. Keep
# the last mount query even after the name window has been retired.
private-view? is fn (
  expected : (Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int)),
  actual : Optional (Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int))
) -> Boolean
  actual
    None then false
    Some observed then expected = observed

live-pin is fn (
  (origin : (Int, Int, List Int), query : (Int, List Int, Boolean, Int), object : Int, directory : Boolean, view : (Int, Int, Int, Int, Int, Int, Int, Int, Int)),
  (id : Int, actual : Optional (Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int)))
) -> RangeMember
  (not directory) and (private-view? ((id, view), actual))
    false then NoRangeMember
    true then PinnedMember (origin, query, object, directory, view)

private-pin is fn (
  (state : RangeDescription, id : Int), (slot : (Int, Int), member : RangeMember)
) -> RangeMember
  member
    NoRangeMember then NoRangeMember
    PinnedMember fields then live-pin (fields, (id, selected-view (state, slot)))

main-pin is fn (
  (key : ((Int, Int, Int, Int, Int, Int), List Int, Int, Int, Int, Int), state : RangeDescription, reference : (Int, Int), member : RangeMember),
  id : Int
) -> RangeMember
  private-pin ((state, id), (reference, member))

retained-pin is fn (
  (key : (Int, Int, List Int, Int, Int, Int, Int), state : RangeDescription, reference : (Int, Int), member : RangeMember),
  id : Int
) -> RangeMember
  private-pin ((state, id), (reference, member))

select-private-pin is fn (main : RangeMember, (held : RangeRetention, id : Int)) -> RangeMember
  main
    NoRangeMember then select-retained-pin (held, id)
    otherwise main

select-retained-pin is fn (held : RangeRetention, id : Int) -> RangeMember
  held
    HoldingRangeFile fields then retained-pin (fields, id)
    otherwise NoRangeMember

idle-private-pin is fn (main : RangeMain, (held : RangeRetention, id : Int)) -> RangeMember
  main
    HoldingRangeMain fields then select-private-pin (main-pin (fields, id), (held, id))
    otherwise NoRangeMember

reader-pin is fn ((main : RangeMain, held : RangeRetention), id : Int) -> RangeMember
  reading-retained? held
    true then NoRangeMember
    false then idle-private-pin (main, (held, id))

provider-binding is fn (
  (origin : (Int, Int, List Int), query : (Int, List Int, Boolean, Int), object : Int, directory : Boolean, view : (Int, Int, Int, Int, Int, Int, Int, Int, Int)),
  id : Int
) -> Optional (Optional (Int, Int, List Int), (Int, List Int, Boolean, Int), Int, Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int))
  Some (Some origin, query, object, id, view)

provider-pin is fn (member : RangeMember, id : Int) -> Optional (Optional (Int, Int, List Int), (Int, List Int, Boolean, Int), Int, Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int))
  absent : Optional (Optional (Int, Int, List Int), (Int, List Int, Boolean, Int), Int, Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int)) is None
  member
    NoRangeMember then absent
    PinnedMember fields then provider-binding (fields, id)

pub range-program-provider is fn (
  files : ProgramRanges, id : Int
) -> Optional (Optional (Int, Int, List Int), (Int, List Int, Boolean, Int), Int, Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int))
  files
    NoProgramRanges then provider-pin (NoRangeMember, id)
    PrivateRanges readers then provider-pin (reader-pin (readers, id), id)

# TK-DEC-611. Snapshot all the idle readers together, in file order.
# A pending or completed window still belongs to its consumer.
append-private-view is fn (
  (origin : (Int, Int, List Int), query : (Int, List Int, Boolean, Int), object : Int, directory : Boolean, view : (Int, Int, Int, Int, Int, Int, Int, Int, Int)),
  (expected : Int, id : Int, size : Int, mode : Int, prior : List (Int, Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int)))
) -> List (Int, Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int))
  empty : List (Int, Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int)) is Empty
  (object = expected) and (main-view? (view, (size, mode)))
    false then empty
    true then prior append (object, id, view)

private-reader-view is fn (
  member : RangeMember,
  expected : (Int, Int, Int, Int, List (Int, Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int)))
) -> List (Int, Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int))
  empty : List (Int, Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int)) is Empty
  member
    NoRangeMember then empty
    PinnedMember fields then append-private-view (fields, expected)

primary-reader-view is fn (
  (source : (Int, Int, Int, Int, Int, Int), name : List Int, object : Int, size : Int, mode : Int, id : Int),
  (state : RangeDescription, reference : (Int, Int), member : RangeMember)
) -> List (Int, Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int))
  empty : List (Int, Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int)) is Empty
  private-reader-view (private-pin ((state, id), (reference, member)), (object, id, size, mode, empty))

peer-reader-view is fn (
  (source : Int, description : Int, name : List Int, object : Int, size : Int, mode : Int, id : Int),
  (state : RangeDescription, reference : (Int, Int), member : RangeMember, prior : List (Int, Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int)))
) -> List (Int, Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int))
  private-reader-view (private-pin ((state, id), (reference, member)), (object, id, size, mode, prior))

additional-view is fn (
  (key : (Int, Int, List Int, Int, Int, Int, Int), state : RangeDescription, reference : (Int, Int), member : RangeMember),
  prior : List (Int, Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int))
) -> List (Int, Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int))
  peer-reader-view (key, (state, reference, member, prior))

idle-reader-views is fn (
  (key : ((Int, Int, Int, Int, Int, Int), List Int, Int, Int, Int, Int), state : RangeDescription, reference : (Int, Int), member : RangeMember),
  held : RangeRetention
) -> List (Int, Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int))
  prior is primary-reader-view (key, (state, reference, member))
  empty? prior
    true then prior
    false then remaining-reader-views (held, prior)

remaining-reader-views is fn (
  held : RangeRetention, prior : List (Int, Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int))
) -> List (Int, Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int))
  empty : List (Int, Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int)) is Empty
  held
    NoRangeRetention then prior
    HoldingRangeFile fields then additional-view (fields, prior)
    otherwise empty

reader-views is fn ((main : RangeMain, held : RangeRetention)) -> List (Int, Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int))
  empty : List (Int, Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int)) is Empty
  main
    HoldingRangeMain fields then idle-reader-views (fields, held)
    otherwise empty

pub range-program-views is fn (files : ProgramRanges) -> List (Int, Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int))
  empty : List (Int, Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int)) is Empty
  files
    NoProgramRanges then empty
    PrivateRanges readers then reader-views readers

# TK-DEC-617. Storage may use the keys only together with the complete
# idle view set. The consumer of a pending window can still ask for its
# keys separately without retiring that window.
pub range-program-observation is fn (
  files : ProgramRanges
) -> Record (keys : Record (main : Optional ((Int, Int, Int, Int, Int, Int), List Int, Int, Int, Int, Int), retained : Optional (Int, Int, List Int, Int, Int, Int, Int)), views : List (Int, Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int)))
  current is range-program-views files
  empty? current
    true then (keys is range-program-keys NoProgramRanges, views is current)
    false then (keys is range-program-keys files, views is current)

select-reader is fn (
  (main : RangeMain, held : RangeRetention), request : (Int, Optional (Int, Int, Int, Int, Int))
) -> ProgramRanges
  # Distinct description identities make the two ticket checks exclusive.
  (reading-main? main) or (reading-retained? held)
    true then stop-readers (main, held)
    false then PrivateRanges (range-main-window (main, request), range-retained-window (held, request))

pub range-program-window is fn (
  files : ProgramRanges, request : (Int, Optional (Int, Int, Int, Int, Int))
) -> ProgramRanges
  files
    NoProgramRanges then NoProgramRanges
    PrivateRanges readers then select-reader (readers, request)

# TK-DEC-641. A program image needs the whole piece even at EOF.
image-interval? is fn (
  versions : List (Int, Int, Int), (tag : Int, object : Int, id : Int, offset : Int, count : Int)
) -> Boolean
  selected is versions fold false { found, (number, description, size) } found or (((object, id) = (number, description)) and (file-advance-fits? (offset, count, size)))
  selected and ((tag > 0) and (count > 0))

image-read? is fn (versions : List (Int, Int, Int), supplied : Optional (Int, Int, Int, Int, Int)) -> Boolean
  supplied
    None then false
    Some ticket then image-interval? (versions, ticket)

image-versions is fn (files : ProgramRanges) -> List (Int, Int, Int)
  empty : List (Int, Int, Int) is Empty
  views is range-program-views files
  views fold empty { prior, (object, id, view) } prior append (object, id, range-size view)

pub range-program-image-read is fn (
  (files : ProgramRanges, limit : Int),
  request : Record (files : List (Int, Int, Int), ticket : Optional (Int, Int, Int, Int, Int))
) -> ProgramRanges
  versions is image-versions files
  (versions = (request files)) and (image-read? (versions, request ticket))
    false then range-program-stop files
    true then range-program-window (files, (limit, request ticket))

reader-request is fn ((main : RangeMain, held : RangeRetention)) -> Optional (Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int)
  reading-main? main
    true then range-main-request main
    false then range-retained-request held

pub range-program-request is fn (files : ProgramRanges) -> Optional (Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int)
  files
    NoProgramRanges then range-main-request NoRangeMain
    PrivateRanges readers then reader-request readers

reader-report is fn (
  (main : RangeMain, held : RangeRetention), piece : Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, List Int)
) -> (Optional (Int, Int, Int), Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, List Int), Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int))
  reading-main? main
    true then range-main-report (main, piece)
    false then range-retained-report (held, piece)

pub range-program-report is fn (
  files : ProgramRanges, piece : Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, List Int)
) -> (Optional (Int, Int, Int), Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, List Int), Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int))
  files
    NoProgramRanges then missing-window-report piece
    PrivateRanges readers then reader-report (readers, piece)

advance-reader is fn (
  (main : RangeMain, held : RangeRetention),
  (piece : Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, List Int), confirmation : (Optional (Int, Int, Int), Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, List Int), Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int)))
) -> ProgramRanges
  reading-main? main
    true then PrivateRanges (range-main-advance ((main, piece), confirmation), held)
    false then PrivateRanges (main, range-retained-advance ((held, piece), confirmation))

pub range-program-advance is fn (
  (files : ProgramRanges, piece : Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, List Int)),
  confirmation : (Optional (Int, Int, Int), Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, List Int), Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int))
) -> ProgramRanges
  files
    NoProgramRanges then NoProgramRanges
    PrivateRanges readers then advance-reader (readers, (piece, confirmation))

reader-answer is fn ((main : RangeMain, held : RangeRetention)) -> Record (ticket : Optional (Int, Int, Int, Int, Int), bytes : Optional List Int)
  other is range-retained-answer held
  reading-main? main
    true then range-main-answer main
    false then (ticket is other ticket, bytes is other bytes)

pub range-program-answer is fn (files : ProgramRanges) -> Record (ticket : Optional (Int, Int, Int, Int, Int), bytes : Optional List Int)
  files
    NoProgramRanges then range-main-answer NoRangeMain
    PrivateRanges readers then reader-answer readers

# TK-DEC-667. Keep the original loader ticket with the VFS operation
# across provider pieces. Stopping always returns both private references.
pub ImageRead is Union
  FailedImageRead : ProgramRanges
  ReadingImage : (ProgramRanges, List (Int, Int, Int), (Int, Int, Int, Int, Int))
  ReceivedImage : (ProgramRanges, (Int, Int, Int, Int, Int), List Int)

abort-image is fn (files : ProgramRanges) -> ImageRead
  FailedImageRead (range-program-stop files)

start-image-read is fn (
  files : ProgramRanges, (versions : List (Int, Int, Int), ticket : (Int, Int, Int, Int, Int))
) -> ImageRead
  range-program-request files
    None then abort-image files
    Some request then ReadingImage (files, versions, ticket)

pub image-read-begin is fn (
  (files : ProgramRanges, limit : Int),
  request : Record (files : List (Int, Int, Int), ticket : Optional (Int, Int, Int, Int, Int))
) -> ImageRead
  current is range-program-image-read ((files, limit), request)
  request ticket
    None then abort-image current
    Some ticket then start-image-read (current, (request files, ticket))

reading-files is fn ((files : ProgramRanges, versions : List (Int, Int, Int), ticket : (Int, Int, Int, Int, Int))) -> ProgramRanges
  files

received-files is fn ((files : ProgramRanges, ticket : (Int, Int, Int, Int, Int), bytes : List Int)) -> ProgramRanges
  files

pub image-read-stop is fn (read : ImageRead) -> ProgramRanges
  read
    FailedImageRead files then files
    ReadingImage fields then range-program-stop (reading-files fields)
    ReceivedImage fields then received-files fields

active-image-files is fn (read : ImageRead) -> ProgramRanges
  read
    ReadingImage fields then reading-files fields
    otherwise NoProgramRanges

pub image-read-request is fn (read : ImageRead) -> Optional (Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int)
  range-program-request (active-image-files read)

pub image-read-report is fn (read : ImageRead, piece : Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, List Int)) -> (Optional (Int, Int, Int), Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, List Int), Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int))
  range-program-report (active-image-files read, piece)

# A provider starts only once. The existing call, not the initial
# dispatch, knows whether the confirmed prefix needs another piece.
remaining-interpreter is fn (held : RangeRetention) -> Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int)
  absent : Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int) is None
  held
    ReadingRetained fields then range-call-request (retained-read-call fields)
    otherwise absent

remaining-reader is fn ((main : RangeMain, held : RangeRetention)) -> Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int)
  main
    ReadingMain fields then range-call-request (main-read-call fields)
    otherwise remaining-interpreter held

image-remaining is fn (files : ProgramRanges) -> Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int)
  absent : Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int) is None
  files
    NoProgramRanges then absent
    PrivateRanges readers then remaining-reader readers

pub image-read-remaining is fn (read : ImageRead) -> Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int)
  image-remaining (active-image-files read)

complete-image-read is fn (
  (files : ProgramRanges, versions : List (Int, Int, Int), bytes : List Int),
  (tag : Int, object : Int, description : Int, offset : Int, count : Int)
) -> ImageRead
  idle is range-program-stop files
  (versions = (image-versions idle)) and (count = (entry-count bytes))
    false then FailedImageRead idle
    true then ReceivedImage (idle, (tag, object, description, offset, count), bytes)

finish-image-read is fn (
  (files : ProgramRanges, versions : List (Int, Int, Int), ticket : (Int, Int, Int, Int, Int)), bytes : Optional List Int
) -> ImageRead
  bytes
    None then abort-image files
    Some data then complete-image-read ((files, versions, data), ticket)

retain-image-read is fn (
  (files : ProgramRanges, versions : List (Int, Int, Int), ticket : (Int, Int, Int, Int, Int)), answer : Record (ticket : Optional (Int, Int, Int, Int, Int), bytes : Optional List Int)
) -> ImageRead
  image-remaining files
    None then finish-image-read ((files, versions, ticket), answer bytes)
    Some request then ReadingImage (files, versions, ticket)

advance-image-read is fn (
  (files : ProgramRanges, versions : List (Int, Int, Int), ticket : (Int, Int, Int, Int, Int)), (piece : Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, List Int), confirmed : (Optional (Int, Int, Int), Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, List Int), Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int)))
) -> ImageRead
  next is range-program-advance ((files, piece), confirmed)
  answer is range-program-answer next
  matches-read-ticket? (ticket, answer ticket)
    false then abort-image next
    true then retain-image-read ((next, versions, ticket), answer)

pub image-read-advance is fn (
  (read : ImageRead, piece : Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, List Int)),
  confirmed : (Optional (Int, Int, Int), Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, List Int), Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int))
) -> ImageRead
  read
    ReadingImage fields then advance-image-read (fields, (piece, confirmed))
    otherwise FailedImageRead (image-read-stop read)

received-image-answer is fn (
  (files : ProgramRanges, ticket : (Int, Int, Int, Int, Int), bytes : List Int)
) -> Record (ticket : Optional (Int, Int, Int, Int, Int), bytes : Optional List Int)
  (ticket is Some ticket, bytes is Some bytes)

pub image-read-answer is fn (read : ImageRead) -> Record (ticket : Optional (Int, Int, Int, Int, Int), bytes : Optional List Int)
  read
    FailedImageRead files then range-program-answer NoProgramRanges
    ReadingImage fields then range-program-answer (reading-files fields)
    ReceivedImage fields then received-image-answer fields

# TK-DEC-585. Never attach the second file's selection to main bytes.
interpreter-answer is fn (
  (main : RangeMain, held : RangeRetention)
) -> Record (selection : Optional (Int, Int, List Int, Int, Int, Int, Int), ticket : Optional (Int, Int, Int, Int, Int), bytes : Optional List Int)
  range-retained-answer held

pub range-program-interpreter is fn (
  files : ProgramRanges
) -> Record (selection : Optional (Int, Int, List Int, Int, Int, Int, Int), ticket : Optional (Int, Int, Int, Int, Int), bytes : Optional List Int)
  files
    NoProgramRanges then range-retained-answer NoRangeRetention
    PrivateRanges readers then interpreter-answer readers

confirm-range is fn (
  (state : RangeDescription, stage : RangeStage, reference : Optional (Int, Int), supplied : Optional Int, count : Int),
  receipt : Optional List Int
) -> RangeReceipt
  CheckedRange (state, range-finish (stage, receipt), reference, supplied, count)

pub range-confirm is fn (call : RangeCall, receipt : Optional List Int) -> RangeReceipt
  call
    PendingRange fields then confirm-range (fields, receipt)

range-report is fn (
  (state : RangeDescription, proposed : RangeTransition, reference : Optional (Int, Int), supplied : Optional Int, count : Int)
) -> Record (reference : Optional (Int, Int), offset : Optional Int, count : Int, bytes : Optional List Int, invalid : Boolean, refused : Boolean, untouched : Boolean)
  result is read-disposition (range-reply proposed)
  (reference is reference, offset is supplied, count is count, bytes is result bytes, invalid is result invalid, refused is result refused, untouched is result untouched)

pub range-outcome is fn (
  pending : RangeReceipt
) -> Record (reference : Optional (Int, Int), offset : Optional Int, count : Int, bytes : Optional List Int, invalid : Boolean, refused : Boolean, untouched : Boolean)
  pending
    CheckedRange fields then range-report fields

# TK-DEC-490. A byte receipt alone cannot commit the proposed position.
pub RangePublication is Union
  PublishedRange : (RangeDescription, Optional Int)

published-owner is fn ((state : RangeDescription, value : Optional Int)) -> RangeDescription
  state

published-value is fn ((state : RangeDescription, value : Optional Int)) -> Optional Int
  value

pub range-published-state is fn (result : RangePublication) -> RangeDescription
  result
    PublishedRange fields then published-owner fields

pub range-published-value is fn (result : RangePublication) -> Optional Int
  result
    PublishedRange fields then published-value fields

range-value? is fn (
  result : Record (reference : Optional (Int, Int), offset : Optional Int, count : Int, bytes : Optional List Int, invalid : Boolean, refused : Boolean, untouched : Boolean),
  number : Int
) -> Boolean
  immediate is (result untouched) and (absent-reference? (result reference))
  error is (result invalid) or (result refused)
  result bytes
    Some bytes then (entry-count bytes) = number
    None then (immediate and (number <= 0)) or (error and (number < 0))

checked-range? is fn (
  expected : Record (reference : Optional (Int, Int), offset : Optional Int, count : Int, bytes : Optional List Int, invalid : Boolean, refused : Boolean, untouched : Boolean),
  checked : Record (reference : Optional (Int, Int), offset : Optional Int, count : Int, bytes : Optional List Int, invalid : Boolean, refused : Boolean, untouched : Boolean, value : Optional Int)
) -> Boolean
  owner is same-read-reference? (expected reference, checked reference)
  request is ((expected offset) = (checked offset)) and ((expected count) = (checked count))
  bytes is read-confirmed? (expected bytes, checked bytes)
  failed is ((expected invalid) = (checked invalid)) and ((expected refused) = (checked refused))
  flags is failed and ((expected untouched) = (checked untouched))
  same is (owner and request) and (bytes and flags)
  checked value
    None then false
    Some number then same and (range-value? (expected, number))

publish-call is fn (
  (state : RangeDescription, proposed : RangeTransition, reference : Optional (Int, Int), supplied : Optional Int, count : Int),
  (accepted : Boolean, value : Optional Int)
) -> RangePublication
  absent : Optional Int is None
  accepted
    false then PublishedRange (state, absent)
    true then PublishedRange (range-state proposed, value)

pub range-publish is fn (
  pending : RangeReceipt,
  checked : Record (reference : Optional (Int, Int), offset : Optional Int, count : Int, bytes : Optional List Int, invalid : Boolean, refused : Boolean, untouched : Boolean, value : Optional Int)
) -> RangePublication
  accepted is checked-range? (range-outcome pending, checked)
  pending
    CheckedRange fields then publish-call (fields, (accepted, checked value))

# TK-DEC-734. The table selects a live reference. Keep the saved
# description through transfer, then check it against the current one.
pub ranges-call is fn (
  files : RangeFiles,
  (request : Record (reference : Optional (Int, Int), offset : Optional Int, count : Int), capacity : Optional Int)
) -> RangeCall
  range-call (ranges-file (files, request reference), (request, capacity))

# TK-DEC-848. Keep the target's invocation with the private call.
# Its contents never enter a storage request or confirmation.
pub ranges-start is fn (
  (files : RangeFiles, capacity : Optional Int),
  (invocation : (Context : Type), request : Record (reference : Optional (Int, Int), offset : Optional Int, count : Int))
) -> (Context, RangeCall)
  (invocation, ranges-call (files, (request, capacity)))

pub ranges-window is fn (
  (invocation : (Context : Type), call : RangeCall)
) -> Optional (Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int)
  range-provider-request call

pub ranges-propose is fn (
  (invocation : (Context : Type), call : RangeCall),
  incoming : Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, List Int)
) -> (Context, RangeProposal)
  (invocation, range-provider-collect (call, incoming))

pub ranges-piece-report is fn (
  (invocation : (Context : Type), proposal : RangeProposal)
) -> (Optional (Int, Int, Int), Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, List Int), Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int))
  range-provider-report proposal

pub ranges-advance is fn (
  (invocation : (Context : Type), proposal : RangeProposal),
  confirmed : (Optional (Int, Int, Int), Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, List Int), Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int))
) -> (Context, RangeCall)
  (invocation, range-provider-advance (proposal, confirmed))

# TK-DEC-849. Keep the final piece as well as the assembled bytes.
# Only a completed, confirmed read may be checked again for delivery.
pub RangeDelivery is Union
  AwaitingPiece : RangeCall
  RefusedDelivery : RangeCall
  FinalDelivery : RangeProposal

final-delivery is fn (call : RangeCall, proposal : RangeProposal) -> RangeDelivery
  range-call-transfer call
    None then RefusedDelivery (reject-call call)
    Some bytes then FinalDelivery proposal

pub ranges-hold is fn (
  (invocation : (Context : Type), proposal : RangeProposal),
  confirmed : (Optional (Int, Int, Int), Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, List Int), Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int))
) -> (Context, RangeDelivery)
  call is range-provider-advance (proposal, confirmed)
  (invocation, final-delivery (call, proposal))

# TK-DEC-851. Only a fresh nonempty request starts the provider.
# Keep partial calls private until their existing loader finishes.
pub ranges-await is fn (
  (invocation : (Context : Type), call : RangeCall)
) -> (Context, RangeDelivery)
  range-provider-request call
    None then (invocation, RefusedDelivery (reject-call call))
    Some request then (invocation, AwaitingPiece call)

pub ranges-progress is fn (
  (invocation : (Context : Type), delivery : RangeDelivery)
) -> Record (waiting : Boolean, ready : Boolean)
  delivery
    AwaitingPiece call then (waiting is true, ready is false)
    RefusedDelivery failed then (waiting is false, ready is false)
    FinalDelivery proposal then (waiting is false, ready is true)

# TK-DEC-854. A match after a prefix confirms the original window.
# Only an empty assembly may release a request for a new cursor.
pub ranges-delivery-window is fn (
  (invocation : (Context : Type), delivery : RangeDelivery)
) -> Optional (Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int)
  absent : Optional (Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int) is None
  delivery
    AwaitingPiece call then range-provider-request call
    otherwise absent

proposal-call is fn (proposal : RangeProposal) -> RangeCall
  proposal
    AwaitingProvider collection then range-collected-call collection

same-window? is fn (
  observed : Optional (Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int),
  expected : (Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int)
) -> Boolean
  observed
    None then false
    Some window then window = expected

matches-window? is fn (
  call : RangeCall, expected : (Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int)
) -> Boolean
  call-stage call
    NoRangeTransfer fields then false
    ReadingRange fields then same-window? (assembly-key fields, expected)

pub ranges-for-window? is fn (
  (invocation : (Context : Type), delivery : RangeDelivery),
  expected : (Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int)
) -> Boolean
  delivery
    RefusedDelivery failed then false
    AwaitingPiece call then matches-window? (call, expected)
    FinalDelivery proposal then matches-window? (proposal-call proposal, expected)

receiving-call is fn (delivery : RangeDelivery) -> RangeCall
  delivery
    AwaitingPiece call then call
    RefusedDelivery failed then failed
    FinalDelivery proposal then reject-call (proposal-call proposal)

pub ranges-submit is fn (
  (invocation : (Context : Type), delivery : RangeDelivery),
  incoming : Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, List Int)
) -> (Context, RangeProposal)
  ranges-propose ((invocation, receiving-call delivery), incoming)

pub ranges-continue is fn (
  (invocation : (Context : Type), proposal : RangeProposal),
  confirmed : (Optional (Int, Int, Int), Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, List Int), Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int))
) -> (Context, RangeDelivery)
  call is range-provider-advance (proposal, confirmed)
  range-call-request call
    Some window then (invocation, AwaitingPiece call)
    None then (invocation, final-delivery (call, proposal))

pub ranges-recheck is fn (
  (invocation : (Context : Type), delivery : RangeDelivery),
  current : (Optional (Int, Int, Int), Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, List Int), Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int))
) -> (Context, RangeCall)
  delivery
    AwaitingPiece call then (invocation, reject-call call)
    RefusedDelivery failed then (invocation, failed)
    FinalDelivery proposal then (invocation, range-provider-advance (proposal, current))

same-open? is fn (
  (id : Int, view : (Int, Int, Int, Int, Int, Int, Int, Int, Int), position : Int, next : Int, live : List Int, maximum : Int, quantum : Int),
  (owner : Int, version : (Int, Int, Int, Int, Int, Int, Int, Int, Int), offset : Int, fresh : Int, serials : List Int, bound : Int, limit : Int)
) -> Boolean
  file is (id = owner) and (view = version)
  references is (next = fresh) and (live = serials)
  limits is (maximum = bound) and (quantum = limit)
  (file and references) and (limits and (position = offset))

matches-open? is fn (
  saved : (Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int, List Int, Int, Int),
  current : RangeDescription
) -> Boolean
  current
    NoRangeFile then false
    LiveRange row then same-open? (saved, row)

same-description? is fn (original : RangeDescription, current : RangeDescription) -> Boolean
  original
    NoRangeFile then false
    LiveRange saved then matches-open? (saved, current)

# TK-DEC-846. Recheck the issuing description before a copy as well
# as at publication. An alias can have the same position and bytes.
current-transfer is fn (
  (files : RangeFiles, request : Record (reference : Optional (Int, Int), offset : Optional Int, count : Int)),
  (original : RangeDescription, stage : RangeStage, reference : Optional (Int, Int), supplied : Optional Int, count : Int)
) -> Optional List Int
  absent : Optional List Int is None
  selected is same-read-reference? (reference, request reference)
  interval is (supplied = (request offset)) and (count = (request count))
  live is same-description? (original, ranges-file (files, reference))
  selected and (interval and live)
    false then absent
    true then range-transfer stage

pub ranges-transfer is fn (
  (files : RangeFiles, call : RangeCall),
  request : Record (reference : Optional (Int, Int), offset : Optional Int, count : Int)
) -> Optional List Int
  call
    PendingRange fields then current-transfer ((files, request), fields)

pub RangeReadResult is Union
  ReadRanges : (RangeFiles, Optional Int)

read-files is fn ((files : RangeFiles, value : Optional Int)) -> RangeFiles
  files

read-number is fn ((files : RangeFiles, value : Optional Int)) -> Optional Int
  value

pub ranges-after-read is fn (result : RangeReadResult) -> RangeFiles
  result
    ReadRanges data then read-files data

pub ranges-read-value is fn (result : RangeReadResult) -> Optional Int
  result
    ReadRanges data then read-number data

apply-read is fn (
  (files : RangeFiles, original : RangeDescription, publication : RangePublication),
  (id : Int, serial : Int)
) -> RangeReadResult
  absent : Optional Int is None
  next is range-published-state publication
  reference is (id, serial)
  same is same-description? (original, range-owner (files, reference))
  live is same-reference? (reference, range-io-reference (next, Some reference))
  value is range-published-value publication
  (same and live) and (not (value = absent))
    false then ReadRanges (files, absent)
    true then ReadRanges (replace-range (files, (id, next)), value)

publish-read is fn (
  (files : RangeFiles, publication : RangePublication),
  (original : RangeDescription, proposed : RangeTransition, reference : Optional (Int, Int), supplied : Optional Int, count : Int)
) -> RangeReadResult
  reference
    None then ReadRanges (files, range-published-value publication)
    Some pair then apply-read ((files, original, publication), pair)

pub ranges-publish-read is fn (
  (files : RangeFiles, pending : RangeReceipt),
  checked : Record (reference : Optional (Int, Int), offset : Optional Int, count : Int, bytes : Optional List Int, invalid : Boolean, refused : Boolean, untouched : Boolean, value : Optional Int)
) -> RangeReadResult
  publication is range-publish (pending, checked)
  pending
    CheckedRange fields then publish-read ((files, publication), fields)

# TK-VFS-RANGE-EXTENT-001. A missing reference means the owner cannot
# decide. A live reference without a position means the search missed.
pub RangeExtent is Union
  NoRangeExtent : RangeDescription
  SearchedRange : (RangeDescription, ((Int, Int), Int, Boolean, Int, Optional Int))

# Start the hole candidate at the requested byte and the data candidate
# at EOF. Touching data intervals extend the same hole search.
next-hole is fn ((candidate : Int, start : Int, stop : Int)) -> Int
  (start <= candidate) and (candidate < stop)
    true then stop
    false then candidate

later-byte is fn (offset : Int, start : Int) -> Int
  offset < start
    true then start
    false then offset

next-data is fn ((offset : Int, start : Int, stop : Int, candidate : Int)) -> Int
  offset < stop
    false then candidate
    true then smaller (candidate, later-byte (offset, start))

scan-extent is fn (
  (valid : Boolean, previous : Int, candidate : Int),
  (offset : Int, hole : Boolean, size : Int, start : Int, stop : Int)
) -> (Boolean, Int, Int)
  ordered is (previous <= start) and ((start < stop) and (stop <= size))
  hole
    true then (valid and ordered, stop, next-hole (candidate, start, stop))
    false then (valid and ordered, stop, next-data (offset, start, stop, candidate))

extent-position is fn ((offset : Int, hole : Boolean, size : Int, candidate : Int)) -> Optional Int
  absent : Optional Int is None
  (file-extent-present? (offset, size)) and (hole or (candidate < size))
    true then Some candidate
    false then absent

finish-search is fn (
  (state : RangeDescription, reference : (Int, Int), offset : Int, hole : Boolean, size : Int),
  (valid : Boolean, previous : Int, candidate : Int)
) -> RangeExtent
  valid
    false then NoRangeExtent state
    true then SearchedRange (state, (reference, offset, hole, size, extent-position (offset, hole, size, candidate)))

initial-candidate is fn ((offset : Int, hole : Boolean, size : Int)) -> Int
  hole
    true then offset
    false then size

search-intervals is fn (
  (state : RangeDescription, reference : (Int, Int), offset : Int, hole : Boolean),
  (size : Int, rows : List (Int, Int))
) -> RangeExtent
  first is initial-candidate (offset, hole, size)
  result is rows fold (true, 0, first) { prior, (start, stop) } scan-extent (prior, (offset, hole, size, start, stop))
  finish-search ((state, reference, offset, hole, size), result)

select-extent is fn (
  (state : RangeDescription, reference : (Int, Int), action : FileAction),
  (size : Int, rows : List (Int, Int))
) -> RangeExtent
  action
    SeekData offset then search-intervals ((state, reference, offset, false), (size, rows))
    SeekHole offset then search-intervals ((state, reference, offset, true), (size, rows))
    otherwise NoRangeExtent state

match-extent-map is fn (
  (id : Int, view : (Int, Int, Int, Int, Int, Int, Int, Int, Int), position : Int, next : Int, live : List Int, maximum : Int, quantum : Int),
  (reference : (Int, Int), action : FileAction, owner : Int, supplied : (Int, Int, Int, Int, Int, Int, Int, Int, Int), rows : List (Int, Int))
) -> RangeExtent
  state is LiveRange (id, view, position, next, live, maximum, quantum)
  same is (owner = id) and (view = supplied)
  same and (range-reference? ((id, live), reference))
    false then NoRangeExtent state
    true then select-extent ((state, reference, action), (range-size view, rows))

live-extent is fn (
  (state : RangeDescription, reference : (Int, Int), action : FileAction),
  (owner : Int, view : (Int, Int, Int, Int, Int, Int, Int, Int, Int), rows : List (Int, Int))
) -> RangeExtent
  state
    NoRangeFile then NoRangeExtent state
    LiveRange fields then match-extent-map (fields, (reference, action, owner, view, rows))

checked-extent is fn (
  (state : RangeDescription, reference : (Int, Int), selected : SeekChoice),
  supplied : (Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int), List (Int, Int))
) -> RangeExtent
  selected
    Chosen action then live-extent ((state, reference, action), supplied)
    otherwise NoRangeExtent state

extent-owner is fn (
  (state : RangeDescription, reference : Optional (Int, Int), selected : SeekChoice),
  supplied : (Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int), List (Int, Int))
) -> RangeExtent
  reference
    None then NoRangeExtent state
    Some pair then checked-extent ((state, pair, selected), supplied)

pub range-extent-slot is fn (
  state : RangeDescription,
  (request : Record (reference : Optional (Int, Int), offset : Int, start : Boolean, current : Boolean, end : Boolean, data : Boolean, hole : Boolean),
   supplied : Optional (Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int), List (Int, Int)))
) -> RangeExtent
  supplied
    None then NoRangeExtent state
    Some ranges then extent-owner ((state, request reference, select-seek request), ranges)

extent-fields is fn (
  (reference : (Int, Int), offset : Int, hole : Boolean, size : Int, position : Optional Int)
) -> Record (reference : Optional (Int, Int), offset : Int, hole : Boolean, size : Int, position : Optional Int)
  (reference is Some reference, offset is offset, hole is hole, size is size, position is position)

extent-report is fn (
  (state : RangeDescription, result : ((Int, Int), Int, Boolean, Int, Optional Int))
) -> Record (reference : Optional (Int, Int), offset : Int, hole : Boolean, size : Int, position : Optional Int)
  extent-fields result

pub range-extent-report is fn (
  pending : RangeExtent
) -> Record (reference : Optional (Int, Int), offset : Int, hole : Boolean, size : Int, position : Optional Int)
  absent : Optional (Int, Int) is None
  missing : Optional Int is None
  pending
    NoRangeExtent state then (reference is absent, offset is 0, hole is false, size is 0, position is missing)
    SearchedRange fields then extent-report fields

withheld-extent is fn (state : RangeDescription) -> RangePublication
  absent : Optional Int is None
  PublishedRange (state, absent)

publish-extent is fn (
  (state : RangeDescription, value : Int),
  (reference : (Int, Int), offset : Int, hole : Boolean, size : Int, position : Optional Int)
) -> RangePublication
  (position = (Some value)) and (value >= 0)
    true then PublishedRange (range-state (apply-range-seek (state, SeekStart value)), Some value)
    false then publish-miss (state, (position, value))

publish-miss is fn (state : RangeDescription, (position : Optional Int, value : Int)) -> RangePublication
  absent : Optional Int is None
  (position = absent) and (value < 0)
    true then PublishedRange (state, Some value)
    false then withheld-extent state

confirm-extent is fn (
  (state : RangeDescription, result : ((Int, Int), Int, Boolean, Int, Optional Int)),
  (matches : Boolean, value : Optional Int)
) -> RangePublication
  value
    None then withheld-extent state
    Some number then publish-matched-extent ((state, result), (matches, number))

publish-matched-extent is fn (
  (state : RangeDescription, result : ((Int, Int), Int, Boolean, Int, Optional Int)),
  (matches : Boolean, value : Int)
) -> RangePublication
  matches
    true then publish-extent ((state, value), result)
    false then withheld-extent state

pub range-extent-publish is fn (
  pending : RangeExtent,
  checked : Record (reference : Optional (Int, Int), offset : Int, hole : Boolean, size : Int, position : Optional Int, value : Optional Int)
) -> RangePublication
  expected is range-extent-report pending
  owner is same-read-reference? (expected reference, checked reference)
  request is ((expected offset) = (checked offset)) and ((expected hole) = (checked hole))
  answer is ((expected size) = (checked size)) and ((expected position) = (checked position))
  matches is owner and (request and answer)
  pending
    NoRangeExtent state then withheld-extent state
    SearchedRange fields then confirm-extent (fields, (matches, checked value))

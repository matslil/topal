use language (version is v0.1)

# TK-VFS-DIRECTORY-001. A span holds the first index, exclusive end
# and complete byte count. The adapter owns the native representation.
pub DirectoryPlan is Union
  RecordSpan : (Int, Int, Int)
  DirectoryEnd
  ShortRequest
  ShortStaging
  InvalidDirectoryInput

# TK-VFS-DIRECTORY-PREDICATES-001. Count complete records using exact sums.
within-limits? is fn ((total : Int, requested : Int, staging : Int)) -> Boolean
  total <= requested
    true then total <= staging
    false then false

positive-record-fits? is fn ((used : Int, width : Int, requested : Int, staging : Int)) -> Boolean
  width > 0
    false then false
    true then within-limits? (used + width, requested, staging)

pub directory-fits? is fn ((used : Int, width : Int, requested : Int, staging : Int)) -> Boolean
  used >= 0
    false then false
    true then positive-record-fits? (used, width, requested, staging)

# A later, smaller record cannot fill a gap left by an earlier record.
extend-span is fn ((next : Int, used : Int, scanning : Boolean, width : Int, requested : Int, staging : Int)) -> (Int, Int, Boolean)
  scanning and (directory-fits? (used, width, requested, staging))
    true then (next + 1, used + width, true)
    false then (next, used, false)

finish-span is fn (start : Int, (next : Int, used : Int, scanning : Boolean)) -> DirectoryPlan
  RecordSpan (start, next, used)

plan-prefix is fn ((rest : List Int, start : Int, first : Int, requested : Int, staging : Int)) -> DirectoryPlan
  initial is (start + 1, first, true)
  span is rest fold initial { (next, used, scanning), width } extend-span (next, used, scanning, width, requested, staging)
  finish-span (start, span)

check-staging is fn ((rest : List Int, start : Int, first : Int, requested : Int, staging : Int)) -> DirectoryPlan
  directory-fits? (0, first, requested, staging)
    true then plan-prefix (rest, start, first, requested, staging)
    false then ShortStaging

check-request is fn ((rest : List Int, start : Int, first : Int, requested : Int, staging : Int)) -> DirectoryPlan
  first > requested
    true then ShortRequest
    false then check-staging (rest, start, first, requested, staging)

plan-suffix is fn ((remaining : List Int, start : Int, requested : Int, staging : Int)) -> DirectoryPlan
  remaining
    Empty then DirectoryEnd
    Entry (first, rest) then check-request (rest, start, first, requested, staging)

pub plan-directory is fn ((widths : List Int, start : Int, requested : Int, staging : Int)) -> DirectoryPlan
  count : Int is entry-count widths
  position-ok is (start >= 0) and (start <= count)
  space-ok is (requested >= 0) and (staging >= 0)
  widths-ok is widths fold true { ok, width } ok and (width > 0)
  (position-ok and space-ok) and widths-ok
    true then plan-suffix (widths select-index (start .. count), start, requested, staging)
    false then InvalidDirectoryInput

pub DirectoryAttempt is Union
  Advanced : (DirectoryPlan, Int)
  Retained : (DirectoryPlan, Int)

transfer-span is fn ((start : Int, next : Int, used : Int), complete : Boolean) -> DirectoryAttempt
  plan is RecordSpan (start, next, used)
  complete
    true then Advanced (plan, next)
    false then Retained (plan, start)

complete-plan is fn (plan : DirectoryPlan, (start : Int, complete : Boolean)) -> DirectoryAttempt
  plan
    RecordSpan span then transfer-span (span, complete)
    otherwise Retained (plan, start)

# Model a single serialized attempt. The caller retains the snapshot
# and supplies the transfer observation. This computes no native effects.
pub directory-step is fn ((widths : List Int, start : Int, requested : Int, staging : Int, complete : Boolean)) -> DirectoryAttempt
  plan is plan-directory (widths, start, requested, staging)
  complete-plan (plan, (start, complete))

# TK-VFS-DIRECTORY-RESUME-001. Count every match in the retained
# listing, including any duplicate after the last returned record.
visit-cookie is fn ((index : Int, hits : Int, position : Int, wanted : Int, cookie : Int)) -> (Int, Int, Int)
  next is index + 1
  cookie = wanted
    true then (next, hits + 1, next)
    false then (next, hits, position)

unique-position is fn ((count : Int, hits : Int, position : Int)) -> Optional Int
  missing : Optional Int is None
  hits = 1
    true then Some position
    false then missing

pub directory-resume is fn (cookies : List Int, wanted : Int) -> Optional Int
  result is cookies fold (0, 0, 0) { (index, hits, position), cookie } visit-cookie (index, hits, position, wanted, cookie)
  unique-position result

# TK-VFS-DIRECTORY-DESCRIPTION-001. A serialized owner retains one
# snapshot and resolves each slot to (description identity, serial).
# The state holds identity, widths, shared index, next serial and live serials.
pub DirectoryDescription is Union
  LiveDirectory : (Int, List Int, Int, Int, List Int)
  InactiveDirectory

pub DirectoryReply is Union
  DirectoryReference : (Int, Int)
  DirectoryRead : DirectoryAttempt
  ReferenceClosed
  DirectoryReleased
  NoDirectoryReference
  StaleDirectoryPlan
  InvalidSnapshot

pub DirectoryTransition is Union
  DirectoryResult : (DirectoryDescription, DirectoryReply)

pub directory-open is fn (identity : Int, widths : List Int) -> DirectoryTransition
  empty : List Int is Empty
  valid is widths fold (identity > 0) { ok, width } ok and (width > 0)
  valid
    true then DirectoryResult (LiveDirectory (identity, widths, 0, 2, empty append 1), DirectoryReference (identity, 1))
    false then DirectoryResult (InactiveDirectory, InvalidSnapshot)

extract-state is fn ((state : DirectoryDescription, reply : DirectoryReply)) -> DirectoryDescription
  state

extract-reply is fn ((state : DirectoryDescription, reply : DirectoryReply)) -> DirectoryReply
  reply

pub directory-state is fn (result : DirectoryTransition) -> DirectoryDescription
  result
    DirectoryResult pair then extract-state pair

pub directory-reply is fn (result : DirectoryTransition) -> DirectoryReply
  result
    DirectoryResult pair then extract-reply pair

DirectoryAction is Union
  SharePosition
  ReleasePosition
  ReadPosition : (Int, Int, Boolean)

release-position is fn ((identity : Int, widths : List Int, index : Int, next : Int, active : List Int), serial : Int) -> DirectoryTransition
  remaining is active select { item } not (item = serial)
  empty? remaining
    true then DirectoryResult (InactiveDirectory, DirectoryReleased)
    false then DirectoryResult (LiveDirectory (identity, widths, index, next, remaining), ReferenceClosed)

position-after is fn ((plan : DirectoryPlan, index : Int)) -> Int
  index

apply-attempt is fn ((identity : Int, widths : List Int, index : Int, next : Int, active : List Int), attempt : DirectoryAttempt) -> DirectoryTransition
  attempt
    Advanced data then DirectoryResult (LiveDirectory (identity, widths, position-after data, next, active), DirectoryRead attempt)
    Retained data then DirectoryResult (LiveDirectory (identity, widths, index, next, active), DirectoryRead attempt)

read-position is fn ((identity : Int, widths : List Int, index : Int, next : Int, active : List Int), (requested : Int, staging : Int, complete : Boolean)) -> DirectoryTransition
  attempt is directory-step (widths, index, requested, staging, complete)
  apply-attempt ((identity, widths, index, next, active), attempt)

change-position is fn ((identity : Int, widths : List Int, index : Int, next : Int, active : List Int), (serial : Int, action : DirectoryAction)) -> DirectoryTransition
  action
    SharePosition then DirectoryResult (LiveDirectory (identity, widths, index, next + 1, active append next), DirectoryReference (identity, next))
    ReleasePosition then release-position ((identity, widths, index, next, active), serial)
    ReadPosition request then read-position ((identity, widths, index, next, active), request)

live-reference? is fn ((identity : Int, active : List Int, owner : Int, serial : Int)) -> Boolean
  (owner = identity) and (active contains-entry serial)

check-reference is fn ((identity : Int, widths : List Int, index : Int, next : Int, active : List Int), (owner : Int, serial : Int, action : DirectoryAction)) -> DirectoryTransition
  row is (identity, widths, index, next, active)
  live-reference? (identity, active, owner, serial)
    true then change-position (row, (serial, action))
    false then DirectoryResult (LiveDirectory row, NoDirectoryReference)

apply-reference is fn ((state : DirectoryDescription, action : DirectoryAction), (owner : Int, serial : Int)) -> DirectoryTransition
  state
    InactiveDirectory then DirectoryResult (state, NoDirectoryReference)
    LiveDirectory row then check-reference (row, (owner, serial, action))

pub directory-duplicate is fn (state : DirectoryDescription, reference : (Int, Int)) -> DirectoryTransition
  apply-reference ((state, SharePosition), reference)

pub directory-close is fn (state : DirectoryDescription, reference : (Int, Int)) -> DirectoryTransition
  apply-reference ((state, ReleasePosition), reference)

pub directory-read is fn (state : DirectoryDescription, (reference : (Int, Int), request : (Int, Int, Boolean))) -> DirectoryTransition
  apply-reference ((state, ReadPosition request), reference)

# TK-VFS-DIRECTORY-TRANSFER-001. A preparation records the open identity,
# reference, shared index and both capacities. It holds no live authority.
pub DirectoryPreparation is Union
  PreparedDirectory : (Int, Int, Int, Int, Int, DirectoryPlan)
  MissingDirectoryReference

prepare-live is fn ((identity : Int, widths : List Int, index : Int, next : Int, active : List Int), (owner : Int, serial : Int, requested : Int, staging : Int)) -> DirectoryPreparation
  live-reference? (identity, active, owner, serial)
    true then PreparedDirectory (identity, serial, index, requested, staging, plan-directory (widths, index, requested, staging))
    false then MissingDirectoryReference

pub directory-prepare is fn (state : DirectoryDescription, (owner : Int, serial : Int, requested : Int, staging : Int)) -> DirectoryPreparation
  state
    InactiveDirectory then MissingDirectoryReference
    LiveDirectory row then prepare-live (row, (owner, serial, requested, staging))

plan-span is fn ((owner : Int, serial : Int, start : Int, requested : Int, staging : Int, plan : DirectoryPlan)) -> Optional (Int, Int, Int)
  absent : Optional (Int, Int, Int) is None
  plan
    RecordSpan span then Some span
    otherwise absent

pub directory-span is fn (prepared : DirectoryPreparation) -> Optional (Int, Int, Int)
  absent : Optional (Int, Int, Int) is None
  prepared
    MissingDirectoryReference then absent
    PreparedDirectory data then plan-span data

pub directory-complete? is fn ((size : Int, count : Int)) -> Boolean
  size > 0
    true then count = size
    false then false

matches-count? is fn ((start : Int, end : Int, size : Int), confirmation : Optional Int) -> Boolean
  confirmation
    Some count then directory-complete? (size, count)
    None then false

confirmed? is fn (plan : DirectoryPlan, confirmation : Optional Int) -> Boolean
  plan
    RecordSpan span then matches-count? (span, confirmation)
    otherwise false

finish-current is fn ((identity : Int, widths : List Int, index : Int, next : Int, active : List Int), (start : Int, requested : Int, staging : Int, expected : DirectoryPlan, confirmation : Optional Int)) -> DirectoryTransition
  row is (identity, widths, index, next, active)
  current is plan-directory (widths, index, requested, staging)
  (start = index) and (current = expected)
    true then apply-attempt (row, complete-plan (current, (index, confirmed? (current, confirmation))))
    false then DirectoryResult (LiveDirectory row, StaleDirectoryPlan)

finish-live is fn ((identity : Int, widths : List Int, index : Int, next : Int, active : List Int), (owner : Int, serial : Int, start : Int, requested : Int, staging : Int, plan : DirectoryPlan, confirmation : Optional Int)) -> DirectoryTransition
  row is (identity, widths, index, next, active)
  live-reference? (identity, active, owner, serial)
    true then finish-current (row, (start, requested, staging, plan, confirmation))
    false then DirectoryResult (LiveDirectory row, NoDirectoryReference)

finish-prepared is fn ((state : DirectoryDescription, confirmation : Optional Int), (owner : Int, serial : Int, start : Int, requested : Int, staging : Int, plan : DirectoryPlan)) -> DirectoryTransition
  state
    InactiveDirectory then DirectoryResult (state, NoDirectoryReference)
    LiveDirectory row then finish-live (row, (owner, serial, start, requested, staging, plan, confirmation))

pub directory-finish is fn (state : DirectoryDescription, (prepared : DirectoryPreparation, confirmation : Optional Int)) -> DirectoryTransition
  prepared
    MissingDirectoryReference then DirectoryResult (state, NoDirectoryReference)
    PreparedDirectory data then finish-prepared ((state, confirmation), data)

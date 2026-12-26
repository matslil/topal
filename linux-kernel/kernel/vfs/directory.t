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

# TK-VFS-DIRECTORY-WINDOW-001. The step has already checked this width.
try-record is fn ((seen : Int, next : Int, used : Int, width : Int, requested : Int, staging : Int)) -> (Int, Int, Int, Boolean, Boolean, Boolean)
  directory-fits? (used, width, requested, staging)
    true then (seen, seen, used + width, true, true, false)
    false then (seen, next, used, false, true, (used = 0) and (width > requested))

# Stop extending at the first gap. Even skipped entries must be valid.
visit-width is fn ((index : Int, next : Int, used : Int, scanning : Boolean, valid : Boolean, short : Boolean, width : Int, start : Int, requested : Int, staging : Int)) -> (Int, Int, Int, Boolean, Boolean, Boolean)
  seen is index + 1
  positive is valid and (width > 0)
  (positive and scanning) and (index >= start)
    true then try-record (seen, next, used, width, requested, staging)
    false then (seen, next, used, scanning, positive, short)

finish-window is fn (start : Int, (seen : Int, next : Int, used : Int, scanning : Boolean, valid : Boolean, short : Boolean)) -> (Int, Int, Boolean, Boolean, Boolean)
  valid and (start <= seen)
    true then (next, used, true, start = seen, short)
    false then (start, 0, false, false, false)

pub directory-window is fn ((widths : List Int, start : Int, requested : Int, staging : Int)) -> (Int, Int, Boolean, Boolean, Boolean)
  allowed is (start >= 0) and ((requested >= 0) and (staging >= 0))
  initial is (0, start, 0, true, allowed, false)
  scan is widths fold initial { (index, next, used, scanning, valid, short), width } visit-width (index, next, used, scanning, valid, short, width, start, requested, staging)
  finish-window (start, scan)

short-window is fn (short : Boolean) -> DirectoryPlan
  short
    true then ShortRequest
    false then ShortStaging

empty-window is fn (eof : Boolean, short : Boolean) -> DirectoryPlan
  eof
    true then DirectoryEnd
    false then short-window short

valid-window is fn ((start : Int, next : Int, used : Int, eof : Boolean, short : Boolean)) -> DirectoryPlan
  used > 0
    true then RecordSpan (start, next, used)
    false then empty-window (eof, short)

window-plan is fn (start : Int, (next : Int, used : Int, valid : Boolean, eof : Boolean, short : Boolean)) -> DirectoryPlan
  valid
    true then valid-window (start, next, used, eof, short)
    false then InvalidDirectoryInput

pub plan-directory is fn ((widths : List Int, start : Int, requested : Int, staging : Int)) -> DirectoryPlan
  window-plan (start, directory-window (widths, start, requested, staging))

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

# TK-VFS-DIRECTORY-LISTING-001. The target measures opaque ordered
# (object, cookie, kind, component bytes) rows before the owner opens them.
pub DirectoryListing is Union
  WidthsOnly : List Int
  MeasuredEntries : (List (Int, Int, Int, List Int), List Int)

measured-widths is fn ((rows : List (Int, Int, Int, List Int), widths : List Int)) -> List Int
  widths

listing-widths is fn (listing : DirectoryListing) -> List Int
  listing
    WidthsOnly widths then widths
    MeasuredEntries data then measured-widths data

# Compare the typed rows in order. The hosted compiler supports equality
# for one such row but not a List of these four-field tuples.
compare-row is fn ((remaining : List (Int, Int, Int, List Int), same : Boolean), row : (Int, Int, Int, List Int)) -> (List (Int, Int, Int, List Int), Boolean)
  remaining
    Empty then (remaining, false)
    Entry (first, rest) then (rest, same and (first = row))

all-matched? is fn ((remaining : List (Int, Int, Int, List Int), same : Boolean)) -> Boolean
  same and (empty? remaining)

same-entries? is fn ((rows : List (Int, Int, Int, List Int), widths : List Int), (saved : List (Int, Int, Int, List Int), expected : List Int)) -> Boolean
  result is rows fold (saved, widths = expected) { comparison, row } compare-row (comparison, row)
  all-matched? result

matches-entries? is fn (listing : DirectoryListing, saved : (List (Int, Int, Int, List Int), List Int)) -> Boolean
  listing
    WidthsOnly widths then false
    MeasuredEntries data then same-entries? (data, saved)

matches-widths? is fn (listing : DirectoryListing, saved : List Int) -> Boolean
  listing
    WidthsOnly widths then widths = saved
    MeasuredEntries data then false

same-listing? is fn (listing : DirectoryListing, saved : DirectoryListing) -> Boolean
  saved
    WidthsOnly widths then matches-widths? (listing, widths)
    MeasuredEntries data then matches-entries? (listing, data)

# TK-VFS-DIRECTORY-DESCRIPTION-001. A serialized owner retains one
# snapshot and resolves each slot to (description identity, serial).
# The state holds identity, listing, shared index, next serial and live serials.
pub DirectoryDescription is Union
  LiveDirectory : (Int, DirectoryListing, Int, Int, List Int)
  InactiveDirectory

pub DirectoryReply is Union
  DirectoryReference : (Int, Int)
  DirectoryRead : DirectoryAttempt
  ReferenceClosed
  DirectoryReleased
  NoDirectoryReference
  StaleDirectoryPlan
  InvalidDirectoryWindow
  InvalidSnapshot

pub DirectoryTransition is Union
  DirectoryResult : (DirectoryDescription, DirectoryReply)

open-description is fn (identity : Int, listing : DirectoryListing) -> DirectoryTransition
  empty : List Int is Empty
  widths is listing-widths listing
  valid is widths fold (identity > 0) { ok, width } ok and (width > 0)
  valid
    true then DirectoryResult (LiveDirectory (identity, listing, 0, 2, empty append 1), DirectoryReference (identity, 1))
    false then DirectoryResult (InactiveDirectory, InvalidSnapshot)

pub directory-open is fn (identity : Int, widths : List Int) -> DirectoryTransition
  open-description (identity, WidthsOnly widths)

open-measured is fn (identity : Int, (rows : List (Int, Int, Int, List Int), widths : List Int)) -> DirectoryTransition
  (entry-count rows) = (entry-count widths)
    true then open-description (identity, MeasuredEntries (rows, widths))
    false then DirectoryResult (InactiveDirectory, InvalidSnapshot)

pub directory-open-listing is fn (identity : Int, listing : Optional (List (Int, Int, Int, List Int), List Int)) -> DirectoryTransition
  listing
    None then DirectoryResult (InactiveDirectory, InvalidSnapshot)
    Some data then open-measured (identity, data)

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

release-position is fn ((identity : Int, listing : DirectoryListing, index : Int, next : Int, active : List Int), serial : Int) -> DirectoryTransition
  remaining is active select { item } not (item = serial)
  empty? remaining
    true then DirectoryResult (InactiveDirectory, DirectoryReleased)
    false then DirectoryResult (LiveDirectory (identity, listing, index, next, remaining), ReferenceClosed)

position-after is fn ((plan : DirectoryPlan, index : Int)) -> Int
  index

apply-attempt is fn ((identity : Int, listing : DirectoryListing, index : Int, next : Int, active : List Int), attempt : DirectoryAttempt) -> DirectoryTransition
  attempt
    Advanced data then DirectoryResult (LiveDirectory (identity, listing, position-after data, next, active), DirectoryRead attempt)
    Retained data then DirectoryResult (LiveDirectory (identity, listing, index, next, active), DirectoryRead attempt)

read-position is fn ((identity : Int, listing : DirectoryListing, index : Int, next : Int, active : List Int), (requested : Int, staging : Int, complete : Boolean)) -> DirectoryTransition
  attempt is directory-step (listing-widths listing, index, requested, staging, complete)
  apply-attempt ((identity, listing, index, next, active), attempt)

change-position is fn ((identity : Int, listing : DirectoryListing, index : Int, next : Int, active : List Int), (serial : Int, action : DirectoryAction)) -> DirectoryTransition
  action
    SharePosition then DirectoryResult (LiveDirectory (identity, listing, index, next + 1, active append next), DirectoryReference (identity, next))
    ReleasePosition then release-position ((identity, listing, index, next, active), serial)
    ReadPosition request then read-position ((identity, listing, index, next, active), request)

live-reference? is fn ((identity : Int, active : List Int, owner : Int, serial : Int)) -> Boolean
  (owner = identity) and (active contains-entry serial)

# TK-VFS-CWD-001. Observe a reference against the complete measured
# listing for the same object. The index does not affect its identity.
verified-rows is fn (listing : DirectoryListing, (rows : List (Int, Int, Int, List Int), widths : List Int)) -> Optional List (Int, Int, Int, List Int)
  missing : Optional List (Int, Int, Int, List Int) is None
  matches-entries? (listing, (rows, widths))
    true then Some rows
    false then missing

observe-listing is fn ((identity : Int, listing : DirectoryListing, index : Int, next : Int, active : List Int), (owner : Int, serial : Int, expected : (List (Int, Int, Int, List Int), List Int))) -> Optional List (Int, Int, Int, List Int)
  missing : Optional List (Int, Int, Int, List Int) is None
  live-reference? (identity, active, owner, serial)
    true then verified-rows (listing, expected)
    false then missing

check-listing is fn ((state : DirectoryDescription, expected : (List (Int, Int, Int, List Int), List Int)), (owner : Int, serial : Int)) -> Optional List (Int, Int, Int, List Int)
  missing : Optional List (Int, Int, Int, List Int) is None
  state
    InactiveDirectory then missing
    LiveDirectory data then observe-listing (data, (owner, serial, expected))

pub directory-observe is fn (state : DirectoryDescription, (reference : (Int, Int), expected : Optional (List (Int, Int, Int, List Int), List Int))) -> Optional List (Int, Int, Int, List Int)
  missing : Optional List (Int, Int, Int, List Int) is None
  expected
    None then missing
    Some listing then check-listing ((state, listing), reference)

check-reference is fn ((identity : Int, listing : DirectoryListing, index : Int, next : Int, active : List Int), (owner : Int, serial : Int, action : DirectoryAction)) -> DirectoryTransition
  row is (identity, listing, index, next, active)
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

# TK-VFS-DIRECTORY-WINDOW-OWNER-001. Only the owner retains the reference.
pub DirectoryRequest is Union
  WindowRequest : (Int, Int, DirectoryListing, Int, Int, Int)
  NoWindowReference

request-live is fn ((identity : Int, listing : DirectoryListing, index : Int, next : Int, active : List Int), (owner : Int, serial : Int, requested : Int, staging : Int)) -> DirectoryRequest
  live-reference? (identity, active, owner, serial)
    true then WindowRequest (identity, serial, listing, index, requested, staging)
    false then NoWindowReference

pub directory-request is fn (state : DirectoryDescription, inputs : (Int, Int, Int, Int)) -> DirectoryRequest
  state
    InactiveDirectory then NoWindowReference
    LiveDirectory row then request-live (row, inputs)

word-count? is fn (count : Int) -> Boolean
  (count >= 0) and (count < 18446744073709551616)

# Only the bounded transport limits the number and width of records.
bounded-window? is fn ((widths : List Int, start : Int, requested : Int, staging : Int)) -> Boolean
  count is entry-count widths
  position is (start >= 0) and (start <= count)
  limits is (word-count? requested) and (word-count? staging)
  valid is widths fold (count <= 64) { ok, width } ok and ((width > 0) and (width <= 65535))
  (position and limits) and valid

bounded-input is fn ((owner : Int, serial : Int, listing : DirectoryListing, start : Int, requested : Int, staging : Int)) -> Optional (List Int, Int, Int, Int)
  absent : Optional (List Int, Int, Int, Int) is None
  input is (listing-widths listing, start, requested, staging)
  bounded-window? input
    true then Some input
    false then absent

pub directory-window-input is fn (request : DirectoryRequest) -> Optional (List Int, Int, Int, Int)
  absent : Optional (List Int, Int, Int, Int) is None
  request
    NoWindowReference then absent
    WindowRequest data then bounded-input data

# TK-VFS-DIRECTORY-TRANSFER-001. Retain the listing through completion.
pub DirectoryPreparation is Union
  PreparedDirectory : (Int, Int, DirectoryListing, Int, Int, Int, DirectoryPlan)
  MissingDirectoryReference
  StaleDirectoryRequest
  RejectedDirectoryWindow

prepare-resolved is fn ((owner : Int, serial : Int, listing : DirectoryListing, start : Int, requested : Int, staging : Int)) -> DirectoryPreparation
  plan is plan-directory (listing-widths listing, start, requested, staging)
  PreparedDirectory (owner, serial, listing, start, requested, staging, plan)

pub directory-prepare is fn (state : DirectoryDescription, inputs : (Int, Int, Int, Int)) -> DirectoryPreparation
  directory-request (state, inputs)
    NoWindowReference then MissingDirectoryReference
    WindowRequest data then prepare-resolved data

# Check maximality independently of the scan. All widths are positive.
prefix-stops? is fn (suffix : List Int, (size : Int, requested : Int, staging : Int, short : Boolean)) -> Boolean
  suffix
    Empty then not short
    Entry (width, rest) then (not (within-limits? (size + width, requested, staging))) and (short = ((size = 0) and (width > requested)))

exact-prefix? is fn ((widths : List Int, start : Int, requested : Int, staging : Int), (end : Int, used : Int, short : Boolean)) -> Boolean
  selected is widths select-index (start .. end)
  size is selected fold 0 { total, width } total + width
  suffix is widths select-index (end .. (entry-count widths))
  fits is (size = used) and (within-limits? (size, requested, staging))
  fits and (prefix-stops? (suffix, (size, requested, staging, short)))

matches-window? is fn ((widths : List Int, start : Int, requested : Int, staging : Int), (end : Int, used : Int, valid : Boolean, eof : Boolean, short : Boolean)) -> Boolean
  count is entry-count widths
  bounds is (start <= end) and (end <= count)
  flags is valid and (eof = (start = count))
  (flags and bounds) and (bounded-window? (widths, start, requested, staging))
    true then exact-prefix? ((widths, start, requested, staging), (end, used, short))
    false then false

check-window is fn ((owner : Int, serial : Int, listing : DirectoryListing, start : Int, requested : Int, staging : Int), result : (Int, Int, Boolean, Boolean, Boolean)) -> DirectoryPreparation
  matches-window? ((listing-widths listing, start, requested, staging), result)
    true then PreparedDirectory (owner, serial, listing, start, requested, staging, window-plan (start, result))
    false then RejectedDirectoryWindow

accept-result is fn ((owner : Int, serial : Int, listing : DirectoryListing, start : Int, requested : Int, staging : Int), result : Optional (Int, Int, Boolean, Boolean, Boolean)) -> DirectoryPreparation
  result
    None then RejectedDirectoryWindow
    Some fields then check-window ((owner, serial, listing, start, requested, staging), fields)

accept-matching is fn ((saved : DirectoryListing, index : Int, result : Optional (Int, Int, Boolean, Boolean, Boolean)), (owner : Int, serial : Int, listing : DirectoryListing, start : Int, requested : Int, staging : Int)) -> DirectoryPreparation
  (start = index) and (same-listing? (listing, saved))
    false then StaleDirectoryRequest
    true then accept-result ((owner, serial, listing, start, requested, staging), result)

recheck-request is fn ((state : DirectoryDescription, result : Optional (Int, Int, Boolean, Boolean, Boolean)), (owner : Int, serial : Int, listing : DirectoryListing, start : Int, requested : Int, staging : Int)) -> DirectoryPreparation
  current is directory-request (state, (owner, serial, requested, staging))
  current
    NoWindowReference then MissingDirectoryReference
    WindowRequest data then accept-matching ((listing, start, result), data)

pub directory-accept-window is fn (state : DirectoryDescription, (request : DirectoryRequest, result : Optional (Int, Int, Boolean, Boolean, Boolean))) -> DirectoryPreparation
  request
    NoWindowReference then MissingDirectoryReference
    WindowRequest data then recheck-request ((state, result), data)

plan-span is fn ((owner : Int, serial : Int, listing : DirectoryListing, start : Int, requested : Int, staging : Int, plan : DirectoryPlan)) -> Optional (Int, Int, Int)
  absent : Optional (Int, Int, Int) is None
  plan
    RecordSpan span then Some span
    otherwise absent

pub directory-span is fn (prepared : DirectoryPreparation) -> Optional (Int, Int, Int)
  absent : Optional (Int, Int, Int) is None
  prepared
    PreparedDirectory data then plan-span data
    otherwise absent

# Recheck the whole preparation, including entries outside the span.
staging-page is fn ((rows : List (Int, Int, Int, List Int), widths : List Int), (start : Int, end : Int, size : Int)) -> Optional (List (Int, Int, Int, List Int), List Int, Int, Int, Int)
  Some (rows, widths, start, end, size)

staging-rows is fn (listing : DirectoryListing, span : (Int, Int, Int)) -> Optional (List (Int, Int, Int, List Int), List Int, Int, Int, Int)
  absent : Optional (List (Int, Int, Int, List Int), List Int, Int, Int, Int) is None
  listing
    WidthsOnly widths then absent
    MeasuredEntries data then staging-page (data, span)

staging-span is fn (listing : DirectoryListing, plan : DirectoryPlan) -> Optional (List (Int, Int, Int, List Int), List Int, Int, Int, Int)
  absent : Optional (List (Int, Int, Int, List Int), List Int, Int, Int, Int) is None
  plan
    RecordSpan span then staging-rows (listing, span)
    otherwise absent

compare-prepared is fn ((saved : DirectoryListing, index : Int, expected : DirectoryPlan), (owner : Int, serial : Int, listing : DirectoryListing, start : Int, requested : Int, staging : Int, plan : DirectoryPlan)) -> DirectoryPreparation
  ((start = index) and (plan = expected)) and (same-listing? (listing, saved))
    true then PreparedDirectory (owner, serial, listing, start, requested, staging, plan)
    false then StaleDirectoryRequest

recheck-prepared is fn (state : DirectoryDescription, (owner : Int, serial : Int, listing : DirectoryListing, start : Int, requested : Int, staging : Int, plan : DirectoryPlan)) -> DirectoryPreparation
  current is directory-prepare (state, (owner, serial, requested, staging))
  current
    PreparedDirectory data then compare-prepared ((listing, start, plan), data)
    otherwise current

current-preparation is fn (state : DirectoryDescription, prepared : DirectoryPreparation) -> DirectoryPreparation
  prepared
    PreparedDirectory data then recheck-prepared (state, data)
    otherwise prepared

staging-current is fn ((owner : Int, serial : Int, listing : DirectoryListing, start : Int, requested : Int, staging : Int, plan : DirectoryPlan)) -> Optional (List (Int, Int, Int, List Int), List Int, Int, Int, Int)
  staging-span (listing, plan)

pub directory-staging is fn (state : DirectoryDescription, prepared : DirectoryPreparation) -> Optional (List (Int, Int, Int, List Int), List Int, Int, Int, Int)
  absent : Optional (List (Int, Int, Int, List Int), List Int, Int, Int, Int) is None
  current-preparation (state, prepared)
    PreparedDirectory data then staging-current data
    otherwise absent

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

finish-prepared is fn ((state : DirectoryDescription, confirmation : Optional Int), (owner : Int, serial : Int, saved : DirectoryListing, start : Int, requested : Int, staging : Int, plan : DirectoryPlan)) -> DirectoryTransition
  state
    InactiveDirectory then DirectoryResult (state, NoDirectoryReference)
    LiveDirectory row then apply-attempt (row, complete-plan (plan, (start, confirmed? (plan, confirmation))))

pub directory-finish is fn (state : DirectoryDescription, (prepared : DirectoryPreparation, confirmation : Optional Int)) -> DirectoryTransition
  current-preparation (state, prepared)
    MissingDirectoryReference then DirectoryResult (state, NoDirectoryReference)
    StaleDirectoryRequest then DirectoryResult (state, StaleDirectoryPlan)
    RejectedDirectoryWindow then DirectoryResult (state, InvalidDirectoryWindow)
    PreparedDirectory data then finish-prepared ((state, confirmation), data)

# TK-VFS-DESCRIPTOR-OWNERS-001. Only a measured listing can be opened
# through this interface. The reference remains independent of the slot.
pub directory-open-slot is fn (proposed : Optional Int, listing : Optional (List (Int, Int, Int, List Int), List Int)) -> DirectoryTransition
  proposed
    None then DirectoryResult (InactiveDirectory, NoDirectoryReference)
    Some id then directory-open-listing (id, listing)

pub directory-copy-slot is fn (state : DirectoryDescription, selected : Optional (Int, Int)) -> DirectoryTransition
  selected
    None then DirectoryResult (state, NoDirectoryReference)
    Some pair then directory-duplicate (state, pair)

pub directory-close-slot is fn (state : DirectoryDescription, selected : Optional (Int, Int)) -> DirectoryTransition
  selected
    None then DirectoryResult (state, NoDirectoryReference)
    Some pair then directory-close (state, pair)

pub directory-read-slot is fn (state : DirectoryDescription, (selected : Optional (Int, Int), request : (Int, Int, Boolean))) -> DirectoryTransition
  selected
    None then DirectoryResult (state, NoDirectoryReference)
    Some pair then directory-read (state, (pair, request))

pub directory-acquired is fn (transition : DirectoryTransition) -> Optional (Int, Int)
  missing : Optional (Int, Int) is None
  directory-reply transition
    DirectoryReference pair then Some pair
    otherwise missing

pub directory-release-outcome is fn (transition : DirectoryTransition) -> Optional Boolean
  missing : Optional Boolean is None
  directory-reply transition
    ReferenceClosed then Some false
    DirectoryReleased then Some true
    otherwise missing

# TK-VFS-OPENAT-BASE-001. Do not advance the directory during lookup.
pub directory-observe-slot is fn (state : DirectoryDescription, (selected : Optional (Int, Int), expected : Optional (List (Int, Int, Int, List Int), List Int))) -> Optional List (Int, Int, Int, List Int)
  absent : Optional List (Int, Int, Int, List Int) is None
  selected
    None then absent
    Some reference then directory-observe (state, (reference, expected))

# TK-X64-DIRECTORY-IO-001. A live measured description can confirm
# its type without changing the shared index.
measured-directory? is fn (listing : DirectoryListing) -> Boolean
  listing
    WidthsOnly widths then false
    MeasuredEntries entries then true

directory-pair is fn ((identity : Int, listing : DirectoryListing, index : Int, next : Int, active : List Int), (owner : Int, serial : Int)) -> Optional (Int, Int)
  missing : Optional (Int, Int) is None
  (measured-directory? listing) and (live-reference? (identity, active, owner, serial))
    false then missing
    true then Some (owner, serial)

confirm-directory is fn (state : DirectoryDescription, pair : (Int, Int)) -> Optional (Int, Int)
  missing : Optional (Int, Int) is None
  state
    InactiveDirectory then missing
    LiveDirectory row then directory-pair (row, pair)

pub directory-io-reference is fn (state : DirectoryDescription, selected : Optional (Int, Int)) -> Optional (Int, Int)
  missing : Optional (Int, Int) is None
  selected
    None then missing
    Some pair then confirm-directory (state, pair)

# TK-VFS-DIRECTORY-DELIVERY-001. Keep slot resolution and the final
# position in the owner. The target supplies only the complete count.
prepare-reference is fn ((state : DirectoryDescription, count : Int, staging : Int), (owner : Int, serial : Int)) -> DirectoryPreparation
  directory-prepare (state, (owner, serial, count, staging))

pub directory-prepare-slot is fn (state : DirectoryDescription, (request : Record (reference : Optional (Int, Int), count : Int), staging : Int)) -> DirectoryPreparation
  directory-io-reference (state, request reference)
    None then MissingDirectoryReference
    Some pair then prepare-reference ((state, request count, staging), pair)

without-span is fn (ended : Boolean, short : Boolean) -> Record (span : Optional Int, advanced : Boolean, ended : Boolean, short : Boolean)
  absent : Optional Int is None
  (span is absent, advanced is false, ended is ended, short is short)

span-result is fn ((start : Int, end : Int, size : Int), (index : Int, advanced : Boolean)) -> Record (span : Optional Int, advanced : Boolean, ended : Boolean, short : Boolean)
  consistent is (advanced and (end = index)) or ((not advanced) and (start = index))
  consistent and ((end > start) and (size > 0))
    false then without-span (false, false)
    true then (span is Some size, advanced is advanced, ended is false, short is false)

attempt-result is fn ((plan : DirectoryPlan, index : Int), advanced : Boolean) -> Record (span : Optional Int, advanced : Boolean, ended : Boolean, short : Boolean)
  plan
    RecordSpan span then span-result (span, (index, advanced))
    DirectoryEnd then without-span (not advanced, false)
    ShortRequest then without-span (false, not advanced)
    otherwise without-span (false, false)

read-completion is fn (attempt : DirectoryAttempt) -> Record (span : Optional Int, advanced : Boolean, ended : Boolean, short : Boolean)
  attempt
    Advanced data then attempt-result (data, true)
    Retained data then attempt-result (data, false)

pub directory-completion is fn (transition : DirectoryTransition) -> Record (span : Optional Int, advanced : Boolean, ended : Boolean, short : Boolean)
  directory-reply transition
    DirectoryRead attempt then read-completion attempt
    otherwise without-span (false, false)

# TK-VFS-CWD-CALL-001. Keep the reference with the observed rows.
# The shared cursor is neither an input to identity nor an output here.
bound-listing is fn ((owner : Int, serial : Int), observed : Optional List (Int, Int, Int, List Int)) -> Optional (Int, Int, List (Int, Int, Int, List Int))
  missing : Optional (Int, Int, List (Int, Int, Int, List Int)) is None
  observed
    None then missing
    Some rows then Some (owner, serial, rows)

pub directory-cwd-observation is fn (state : DirectoryDescription, (selected : Optional (Int, Int), expected : Optional (List (Int, Int, Int, List Int), List Int))) -> Optional (Int, Int, List (Int, Int, Int, List Int))
  missing : Optional (Int, Int, List (Int, Int, Int, List Int)) is None
  selected
    None then missing
    Some pair then bound-listing (pair, directory-observe (state, (pair, expected)))

# TK-DEC-562. Keep the table selection with the live observation
# while comparing every retained row, even beyond the current page.
listed-stat-fields is fn (
  (id : Int, rows : List (Int, Int, Int, List Int), facts : ((Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int)), (Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int))),
  (owner : Int, serial : Int, observed : List (Int, Int, Int, List Int))
) -> Optional ((Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int)), (Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int))
  absent : Optional ((Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int)), (Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int)) is None
  same is ((id > 0) and (id = owner)) and (serial > 0)
  result is rows fold (observed, same) { comparison, row } compare-row (comparison, row)
  all-matched? result
    false then absent
    true then Some facts

listed-stat-reference is fn (
  (selected : Optional (Int, Int), observation : (Int, List (Int, Int, Int, List Int), ((Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int)), (Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int)))),
  (owner : Int, serial : Int, rows : List (Int, Int, Int, List Int))
) -> Optional ((Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int)), (Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int))
  absent : Optional ((Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int)), (Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int)) is None
  selected
    None then absent
    Some pair then listed-stat-selected ((observation, (owner, serial, rows)), pair = (owner, serial))

listed-stat-selected is fn (
  (observation : (Int, List (Int, Int, Int, List Int), ((Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int)), (Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int))), cursor : (Int, Int, List (Int, Int, Int, List Int))), same : Boolean
) -> Optional ((Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int)), (Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int))
  absent : Optional ((Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int)), (Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int)) is None
  same
    false then absent
    true then listed-stat-fields (observation, cursor)

listed-stat-observed is fn (
  (selected : Optional (Int, Int), cursor : Optional (Int, Int, List (Int, Int, Int, List Int))),
  observation : (Int, List (Int, Int, Int, List Int), ((Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int)), (Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int)))
) -> Optional ((Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int)), (Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int))
  absent : Optional ((Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int)), (Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int)) is None
  cursor
    None then absent
    Some confirmed then listed-stat-reference ((selected, observation), confirmed)

pub directory-stat-observation is fn (
  (selected : Optional (Int, Int), cursor : Optional (Int, Int, List (Int, Int, Int, List Int))),
  observation : Optional (Int, List (Int, Int, Int, List Int), ((Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int)), (Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int)))
) -> Optional ((Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int)), (Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int))
  absent : Optional ((Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int)), (Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int)) is None
  observation
    None then absent
    Some fields then listed-stat-observed ((selected, cursor), fields)

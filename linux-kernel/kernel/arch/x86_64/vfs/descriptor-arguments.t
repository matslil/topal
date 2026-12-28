use language (version is v0.1)

# TK-X64-DESCRIPTOR-ARGUMENTS-001. A model input is a register image.
word? is fn (value : Int) -> Boolean
  (value >= 0) and (value < 18446744073709551616)

low-word is fn (value : Int) -> Int
  value % 4294967296

pub decode-descriptor is fn (word : Int) -> Optional Int
  absent : Optional Int is None
  word? word
    true then Some (low-word word)
    false then absent

# These predicates operate on words after the register-domain check.
pub dup3-flags? is fn (flags : Int) -> Boolean
  low is low-word flags
  low = 0
    true then true
    false then low = 524288

different? is fn (source : Int, target : Int) -> Boolean
  (low-word source) = (low-word target)
    true then false
    false then true

pub dup3-valid? is fn ((source : Int, target : Int, flags : Int)) -> Boolean
  dup3-flags? flags
    true then different? (source, target)
    false then false

invalid-words is fn () -> Record (source : Optional Int, target : Int, distinct : Boolean, close : Optional Boolean)
  no-source : Optional Int is None
  no-flag : Optional Boolean is None
  (source is no-source, target is 0, distinct is false, close is no-flag)

pub decode-dup2 is fn (source : Int, target : Int) -> Record (source : Optional Int, target : Int, distinct : Boolean, close : Optional Boolean)
  (word? source) and (word? target)
    false then invalid-words ()
    true then (source is Some (low-word source), target is low-word target, distinct is false, close is Some false)

dup3-flag is fn ((source : Int, target : Int, flags : Int)) -> Optional Boolean
  absent : Optional Boolean is None
  dup3-valid? (source, target, flags)
    false then absent
    true then Some ((low-word flags) = 524288)

pub decode-dup3 is fn ((source : Int, target : Int, flags : Int)) -> Record (source : Optional Int, target : Int, distinct : Boolean, close : Optional Boolean)
  ((word? source) and (word? target)) and (word? flags)
    false then invalid-words ()
    true then (source is Some (low-word source), target is low-word target, distinct is true, close is dup3-flag (source, target, flags))

# TK-X64-DESCRIPTOR-RESULT-001. Native signed results for the bounded profile.
pub descriptor-results is fn () -> Record (limit : Int, last-status : Int, close-bit : Int, bad-descriptor : Int, bad-argument : Int, exhausted : Int)
  (limit is 16, last-status is 4294967295, close-bit is 1, bad-descriptor is -9, bad-argument is -22, exhausted is -24)

# TK-X64-DESCRIPTOR-HANDOFF-001. Input, output, error and the
# already reopened executable. The capacity comes from descriptor-results.
standard-streams is fn () -> List (Int, Int)
  empty : List (Int, Int) is Empty
  empty append (1, 0) append (2, 1) append (3, 1)

initial-descriptions is fn () -> List (Int, Int)
  (standard-streams ()) append (4, 32768)

pub descriptor-inheritance is fn () -> Record (file-slot : Int, file-owner : Int, statuses : List Int)
  empty : List Int is Empty
  words is (initial-descriptions ()) fold empty { result, (id, status) } result append status
  (file-slot is 3, file-owner is 4, statuses is words)

pub descriptor-inherited-owners is fn (streams : List (Int, Int), member : Optional (Int, Int)) -> List (Int, Int)
  empty : List (Int, Int) is Empty
  member
    None then empty
    Some pair then streams append pair

# TK-X64-CONSOLE-STAT-001. A number reused by another owner grants
# no console identity. Unknown and non-console owners stay unselected.
pub descriptor-console is fn (initial : List (Int, Int), observed : Record (missing : Boolean, owner : Optional (Int, Int))) -> Record (missing : Boolean, console : Boolean)
  ready is initial = (initial-descriptions ())
  valid is ready and (not (observed missing))
  observed owner
    None then (missing is ready and (observed missing), console is false)
    Some pair then (missing is false, console is valid and ((standard-streams ()) contains-entry pair))

# TK-X64-DESCRIPTOR-SEEK-001. Descriptor and selector are unsigned
# native ints. Only the displacement uses every bit of its register.
pub DescriptorSeek is Union
  SeekError : Int
  SeekOwner : ((Int, Int), Int, Int)
  SeekUnavailable

signed-offset is fn (word : Int) -> Int
  word > 9223372036854775807
    true then word - 18446744073709551616
    false then word

admitted-seek is fn ((stream : Boolean, reference : (Int, Int)), (offset : Int, mode : Int)) -> DescriptorSeek
  stream
    true then SeekError -29
    false then SeekOwner (reference, signed-offset offset, mode)

select-seek-mode is fn (target : (Boolean, (Int, Int)), (offset : Int, mode : Int)) -> DescriptorSeek
  mode > 4
    true then SeekError -22
    false then admitted-seek (target, (offset, mode))

# Keep confirmed absence separate from an unverified profile or stale pair.
DescriptorEndpoint is Union
  MissingEndpoint
  UnknownEndpoint
  LiveEndpoint : ((Int, Int), Int, Boolean)

matching-endpoint is fn ((id : Int, status : Int), (owner : Int, serial : Int)) -> DescriptorEndpoint
  valid is (id > 4) or ((initial-descriptions ()) contains-entry (id, status))
  pair is (owner = id) and (serial > 0)
  valid and pair
    false then UnknownEndpoint
    true then LiveEndpoint ((owner, serial), status, (standard-streams ()) contains-entry (id, status))

absent-endpoint is fn (missing : Boolean) -> DescriptorEndpoint
  missing
    true then MissingEndpoint
    false then UnknownEndpoint

unselected-endpoint is fn (missing : Boolean, owner : Optional (Int, Int)) -> DescriptorEndpoint
  owner
    Some pair then UnknownEndpoint
    None then absent-endpoint missing

referenced-endpoint is fn (owner : Optional (Int, Int), reference : (Int, Int)) -> DescriptorEndpoint
  owner
    None then UnknownEndpoint
    Some pair then matching-endpoint (pair, reference)

observed-endpoint is fn (source : Record (missing : Boolean, owner : Optional (Int, Int), reference : Optional (Int, Int))) -> DescriptorEndpoint
  source reference
    None then unselected-endpoint (source missing, source owner)
    Some pair then referenced-endpoint (source owner, pair)

consistent-endpoint? is fn (source : Record (missing : Boolean, owner : Optional (Int, Int), reference : Optional (Int, Int))) -> Boolean
  source reference
    None then true
    Some pair then not (source missing)

descriptor-endpoint is fn (initial : List (Int, Int), source : Record (missing : Boolean, owner : Optional (Int, Int), reference : Optional (Int, Int))) -> DescriptorEndpoint
  (initial = (initial-descriptions ())) and (consistent-endpoint? source)
    false then UnknownEndpoint
    true then observed-endpoint source

live-seek is fn ((reference : (Int, Int), status : Int, stream : Boolean), words : (Int, Int)) -> DescriptorSeek
  select-seek-mode ((stream, reference), words)

endpoint-seek is fn (endpoint : DescriptorEndpoint, words : (Int, Int)) -> DescriptorSeek
  endpoint
    UnknownEndpoint then SeekUnavailable
    MissingEndpoint then SeekError -9
    LiveEndpoint data then live-seek (data, words)

pub descriptor-seek is fn ((initial : List (Int, Int), source : Record (missing : Boolean, owner : Optional (Int, Int), reference : Optional (Int, Int))), (offset : Int, mode : Int)) -> DescriptorSeek
  (word? offset) and (word? mode)
    false then SeekUnavailable
    true then endpoint-seek (descriptor-endpoint (initial, source), (offset, low-word mode))

seek-request is fn ((reference : (Int, Int), offset : Int, mode : Int)) -> Record (reference : Optional (Int, Int), offset : Int, start : Boolean, current : Boolean, end : Boolean, data : Boolean, hole : Boolean)
  (reference is Some reference, offset is offset, start is mode = 0, current is mode = 1, end is mode = 2, data is mode = 3, hole is mode = 4)

pub descriptor-seek-request is fn (plan : DescriptorSeek) -> Record (reference : Optional (Int, Int), offset : Int, start : Boolean, current : Boolean, end : Boolean, data : Boolean, hole : Boolean)
  absent : Optional (Int, Int) is None
  plan
    SeekOwner values then seek-request values
    otherwise (reference is absent, offset is 0, start is false, current is false, end is false, data is false, hole is false)

seek-position is fn ((reference : (Int, Int), offset : Int, mode : Int), position : Int) -> Boolean
  fits is (position >= 0) and (position <= 9223372036854775807)
  direct is (mode = 0) or (mode = 3)
  absolute is (not direct) or (position = offset)
  hole is (not (mode = 4)) or ((offset >= 0) and (position > offset))
  (fits and absolute) and hole

checked-position is fn (request : ((Int, Int), Int, Int), (value : Int, failed : Boolean)) -> Optional Int
  absent : Optional Int is None
  (not failed) and (seek-position (request, value))
    true then Some value
    false then absent

seek-errno is fn (extent : Boolean) -> Optional Int
  extent
    true then Some -6
    false then Some -22

seek-failure is fn (extent : Boolean, (invalid : Boolean, missing : Boolean)) -> Optional Int
  absent : Optional Int is None
  (extent = missing) and (not (invalid = missing))
    true then seek-errno extent
    false then absent

owner-seek-result is fn ((reference : (Int, Int), offset : Int, mode : Int), result : Record (position : Optional Int, invalid : Boolean, no-extent : Boolean)) -> Optional Int
  extent is mode >= 3
  result position
    Some position then checked-position ((reference, offset, mode), (position, (result invalid) or (result no-extent)))
    None then seek-failure (extent, (result invalid, result no-extent))

unclaimed-error is fn (error : Int, claimed : Boolean) -> Optional Int
  absent : Optional Int is None
  claimed
    true then absent
    false then Some error

early-seek-result is fn (error : Int, result : Record (position : Optional Int, invalid : Boolean, no-extent : Boolean)) -> Optional Int
  absent : Optional Int is None
  result position
    Some value then absent
    None then unclaimed-error (error, (result invalid) or (result no-extent))

pub descriptor-seek-result is fn (plan : DescriptorSeek, result : Record (position : Optional Int, invalid : Boolean, no-extent : Boolean)) -> Optional Int
  absent : Optional Int is None
  plan
    SeekUnavailable then absent
    SeekError error then early-seek-result (error, result)
    SeekOwner request then owner-seek-result (request, result)

# TK-X64-RANGE-EXTENT-001. A hole can begin at the requested byte.
# The next data can be later. Keep the dense owner's checks separate.
extent-found is fn (
  (inside : Boolean, offset : Int, hole : Boolean, size : Int), position : Int
) -> Optional Int
  absent : Optional Int is None
  end is (position < size) or (hole and (position = size))
  inside and ((position >= offset) and end)
    true then Some position
    false then absent

extent-miss is fn (inside : Boolean, hole : Boolean) -> Optional Int
  absent : Optional Int is None
  inside and hole
    true then absent
    false then seek-errno true

extent-result is fn (
  (offset : Int, hole : Boolean, size : Int), position : Optional Int
) -> Optional Int
  inside is (offset >= 0) and (offset < size)
  position
    None then extent-miss (inside, hole)
    Some value then extent-found ((inside, offset, hole, size), value)

match-extent is fn (
  (expected : (Int, Int), start : Int, mode : Int),
  (reference : (Int, Int), offset : Int, hole : Boolean, size : Int, position : Optional Int)
) -> Optional Int
  absent : Optional Int is None
  source is (reference = expected) and (offset = start)
  choice is ((mode = 3) and (not hole)) or ((mode = 4) and hole)
  fits is (size >= 0) and (size <= 9223372036854775807)
  (source and choice) and fits
    true then extent-result ((offset, hole, size), position)
    false then absent

admit-extent is fn (
  plan : DescriptorSeek, result : ((Int, Int), Int, Boolean, Int, Optional Int)
) -> Optional Int
  absent : Optional Int is None
  plan
    SeekOwner request then match-extent (request, result)
    otherwise absent

extent-value is fn (
  plan : DescriptorSeek,
  result : Record (reference : Optional (Int, Int), offset : Int, hole : Boolean, size : Int, position : Optional Int)
) -> Optional Int
  absent : Optional Int is None
  result reference
    None then absent
    Some pair then admit-extent (plan, (pair, result offset, result hole, result size, result position))

pub descriptor-extent-return is fn (
  plan : DescriptorSeek,
  result : Record (reference : Optional (Int, Int), offset : Int, hole : Boolean, size : Int, position : Optional Int)
) -> Record (reference : Optional (Int, Int), offset : Int, hole : Boolean, size : Int, position : Optional Int, value : Optional Int)
  value is extent-value (plan, result)
  (reference is result reference, offset is result offset, hole is result hole, size is result size, position is result position, value is value)

# TK-X64-DESCRIPTOR-READ-001. A negative signed pread64 offset
# terminates admission before exposing a slot number to the caller.
pub ReadArguments is Union
  ReadWords : (Int, Int, Int, Optional Int)
  NegativeReadOffset
  InvalidReadWords

positional-read is fn ((fd : Int, candidate : Int, count : Int), word : Int) -> ReadArguments
  (signed-offset word) < 0
    true then NegativeReadOffset
    false then ReadWords (fd, candidate, count, Some word)

read-at is fn (words : (Int, Int, Int), word : Int) -> ReadArguments
  word? word
    false then InvalidReadWords
    true then positional-read (words, word)

read-words is fn ((fd : Int, candidate : Int, count : Int), supplied : Optional Int) -> ReadArguments
  supplied
    None then ReadWords (fd, candidate, count, supplied)
    Some word then read-at ((fd, candidate, count), word)

pub decode-read is fn ((descriptor : Int, candidate : Int, count : Int, supplied : Optional Int)) -> ReadArguments
  valid is (word? descriptor) and ((word? candidate) and (word? count))
  valid
    false then InvalidReadWords
    true then read-words ((low-word descriptor, candidate, count), supplied)

read-slot is fn ((fd : Int, candidate : Int, count : Int, supplied : Optional Int)) -> Optional Int
  Some fd

pub read-descriptor is fn (args : ReadArguments) -> Optional Int
  absent : Optional Int is None
  args
    ReadWords words then read-slot words
    otherwise absent

# LK-X64-READ-RANGE-002 through 004. Unsigned words after decoding.
# Compare the exact sum with the four-level limit, 2^47 minus one page.
pub read-range-fits? is fn ((candidate : Int, count : Int)) -> Boolean
  (candidate + count) <= 140737488351232

pub DescriptorRead is Union
  ImmediateRead : Int
  InputRead : ((Int, Int), Int)
  OwnerRead : ((Int, Int), Optional Int, Int)
  ReadUnavailable

stream-input is fn (reference : (Int, Int), count : Int) -> DescriptorRead
  count = 0
    true then ImmediateRead 0
    false then InputRead (reference, count)

read-target is fn ((reference : (Int, Int), stream : Boolean), (count : Int, supplied : Optional Int)) -> DescriptorRead
  stream
    true then stream-input (reference, count)
    false then OwnerRead (reference, supplied, count)

read-range is fn ((reference : (Int, Int), stream : Boolean), (candidate : Int, count : Int, supplied : Optional Int)) -> DescriptorRead
  read-range-fits? (candidate, count)
    false then ImmediateRead -14
    true then read-target ((reference, stream), (count, supplied))

read-access is fn ((reference : (Int, Int), status : Int, stream : Boolean), request : (Int, Int, Optional Int)) -> DescriptorRead
  access is status % 4
  readable is (access = 0) or (access = 2)
  readable
    false then ImmediateRead -9
    true then read-range ((reference, stream), request)

positional-stream? is fn (stream : Boolean, supplied : Optional Int) -> Boolean
  supplied
    None then false
    Some offset then stream

live-read is fn ((reference : (Int, Int), status : Int, stream : Boolean), (candidate : Int, count : Int, supplied : Optional Int)) -> DescriptorRead
  positional-stream? (stream, supplied)
    true then ImmediateRead -29
    false then read-access ((reference, status, stream), (candidate, count, supplied))

endpoint-read is fn (endpoint : DescriptorEndpoint, (fd : Int, candidate : Int, count : Int, supplied : Optional Int)) -> DescriptorRead
  endpoint
    UnknownEndpoint then ReadUnavailable
    MissingEndpoint then ImmediateRead -9
    LiveEndpoint data then live-read (data, (candidate, count, supplied))

matches-observation? is fn (expected : Int, observed : Optional Int) -> Boolean
  observed
    None then false
    Some fd then fd = expected

selected-read is fn ((fd : Int, candidate : Int, count : Int, supplied : Optional Int), (initial : List (Int, Int), source : Record (descriptor : Optional Int, missing : Boolean, owner : Optional (Int, Int), reference : Optional (Int, Int)))) -> DescriptorRead
  observation is (missing is source missing, owner is source owner, reference is source reference)
  matches-observation? (fd, source descriptor)
    false then ReadUnavailable
    true then endpoint-read (descriptor-endpoint (initial, observation), (fd, candidate, count, supplied))

pub descriptor-read is fn (args : ReadArguments, (initial : List (Int, Int), source : Record (descriptor : Optional Int, missing : Boolean, owner : Optional (Int, Int), reference : Optional (Int, Int)))) -> DescriptorRead
  args
    InvalidReadWords then ReadUnavailable
    NegativeReadOffset then ImmediateRead -22
    ReadWords words then selected-read (words, (initial, source))

read-command is fn ((reference : (Int, Int), supplied : Optional Int, count : Int)) -> Record (reference : Optional (Int, Int), offset : Optional Int, count : Int)
  (reference is Some reference, offset is supplied, count is count)

pub descriptor-read-request is fn (plan : DescriptorRead) -> Record (reference : Optional (Int, Int), offset : Optional Int, count : Int)
  absent : Optional (Int, Int) is None
  sequential : Optional Int is None
  plan
    OwnerRead values then read-command values
    otherwise (reference is absent, offset is sequential, count is 0)

# TK-DEC-491. The VFS owner and target result use the same quantum.
read-quantum is fn () -> Int
  256

pub descriptor-read-open is fn (proposed : Optional Int) -> (Optional Int, Int, Int)
  (proposed, 9223372036854775807, read-quantum ())

# A missing result and a successful zero-byte read are distinct.
owner-read-count is fn ((reference : (Int, Int), supplied : Optional Int, count : Int), bytes : List Int) -> Optional Int
  absent : Optional Int is None
  size : Int is entry-count bytes
  (size <= count) and (size <= (read-quantum ()))
    true then Some size
    false then absent

read-errno is fn (invalid : Boolean) -> Optional Int
  invalid
    true then Some -22
    false then Some -14

read-error is fn (invalid : Boolean, refused : Boolean) -> Optional Int
  absent : Optional Int is None
  invalid = refused
    true then absent
    false then read-errno invalid

read-success is fn (request : ((Int, Int), Optional Int, Int), (bytes : List Int, failed : Boolean)) -> Optional Int
  absent : Optional Int is None
  failed
    true then absent
    false then owner-read-count (request, bytes)

read-reply is fn (request : ((Int, Int), Optional Int, Int), result : Record (bytes : Optional List Int, invalid : Boolean, refused : Boolean, untouched : Boolean)) -> Optional Int
  result bytes
    None then read-error (result invalid, result refused)
    Some bytes then read-success (request, (bytes, (result invalid) or (result refused)))

owner-read-result is fn (request : ((Int, Int), Optional Int, Int), result : Record (bytes : Optional List Int, invalid : Boolean, refused : Boolean, untouched : Boolean)) -> Optional Int
  absent : Optional Int is None
  result untouched
    true then absent
    false then read-reply (request, result)

immediate-read-result is fn (number : Int, result : Record (bytes : Optional List Int, invalid : Boolean, refused : Boolean, untouched : Boolean)) -> Optional Int
  absent : Optional Int is None
  claimed is (not (result untouched)) or ((result invalid) or (result refused))
  result bytes
    Some bytes then absent
    None then unclaimed-error (number, claimed)

read-result is fn (plan : DescriptorRead, result : Record (bytes : Optional List Int, invalid : Boolean, refused : Boolean, untouched : Boolean)) -> Optional Int
  absent : Optional Int is None
  plan
    ImmediateRead number then immediate-read-result (number, result)
    OwnerRead values then owner-read-result (values, result)
    otherwise absent

same-read-pair? is fn (reference : Optional (Int, Int), actual : Optional (Int, Int)) -> Boolean
  reference
    None then no-read-pair? actual
    Some pair then matches-read-pair? (pair, actual)

no-read-pair? is fn (actual : Optional (Int, Int)) -> Boolean
  actual
    None then true
    Some pair then false

matches-read-pair? is fn (expected : (Int, Int), actual : Optional (Int, Int)) -> Boolean
  actual
    None then false
    Some pair then pair = expected

same-read-offset? is fn (supplied : Optional Int, actual : Optional Int) -> Boolean
  supplied
    None then sequential-read? actual
    Some offset then matches-observation? (offset, actual)

sequential-read? is fn (actual : Optional Int) -> Boolean
  actual
    None then true
    Some offset then false

pub descriptor-read-result is fn (plan : DescriptorRead, result : Record (reference : Optional (Int, Int), offset : Optional Int, count : Int, bytes : Optional List Int, invalid : Boolean, refused : Boolean, untouched : Boolean)) -> Optional Int
  absent : Optional Int is None
  request is descriptor-read-request plan
  referenced is same-read-pair? (request reference, result reference)
  positioned is same-read-offset? (request offset, result offset)
  reply is (bytes is result bytes, invalid is result invalid, refused is result refused, untouched is result untouched)
  (referenced and positioned) and ((request count) = (result count))
    false then absent
    true then read-result (plan, reply)

# TK-X64-RANGE-READ-001. Return the report used for this decision.
# The owner still holds the old position until publication.
pub descriptor-read-return is fn (
  plan : DescriptorRead,
  result : Record (reference : Optional (Int, Int), offset : Optional Int, count : Int, bytes : Optional List Int, invalid : Boolean, refused : Boolean, untouched : Boolean)
) -> Record (reference : Optional (Int, Int), offset : Optional Int, count : Int, bytes : Optional List Int, invalid : Boolean, refused : Boolean, untouched : Boolean, value : Optional Int)
  value is descriptor-read-result (plan, result)
  (reference is result reference, offset is result offset, count is result count, bytes is result bytes, invalid is result invalid, refused is result refused, untouched is result untouched, value is value)

# TK-X64-SNAPSHOT-READ-001. A short piece can only end a transfer.
# The owner already checked the bytes against the original proposal.
snapshot-step is fn (
  (next : Int, full : Boolean, valid : Boolean), (at : Int, length : Int)
) -> (Int, Boolean, Boolean)
  ordered is (at = next) and (full and valid)
  fits is (length > 0) and (length <= 256)
  (next + length, length = 256, ordered and fits)

snapshot-total is fn (
  (next : Int, full : Boolean, valid : Boolean), (amount : Int, count : Int)
) -> Optional Int
  absent : Optional Int is None
  valid and ((next = amount) and (amount <= count))
    true then Some amount
    false then absent

snapshot-amount is fn (
  (amount : Int, count : Int), (pieces : List (Int, Int), claimed : Boolean)
) -> Optional Int
  progress is pieces fold (0, true, claimed) { state, piece } snapshot-step (state, piece)
  snapshot-total (progress, (amount, count))

snapshot-error is fn (
  plan : DescriptorRead,
  (allowed : Boolean, invalid : Boolean, refused : Boolean, untouched : Boolean)
) -> Optional Int
  absent : Optional Int is None
  missing : Optional List Int is None
  reply is (bytes is missing, invalid is invalid, refused is refused, untouched is untouched)
  allowed
    true then read-result (plan, reply)
    false then absent

pub descriptor-snapshot-result is fn (
  plan : DescriptorRead,
  result : Record (reference : Optional (Int, Int), offset : Optional Int, count : Int, amount : Optional Int, pieces : List (Int, Int), invalid : Boolean, refused : Boolean, untouched : Boolean)
) -> Optional Int
  request is descriptor-read-request plan
  referenced is same-read-pair? (request reference, result reference)
  positioned is same-read-offset? (request offset, result offset)
  matches is (referenced and positioned) and ((request count) = (result count))
  owner is not (no-read-pair? (request reference))
  failed is (result untouched) or ((result invalid) or (result refused))
  allowed is matches and (empty? (result pieces))
  result amount
    None then snapshot-error (plan, (allowed, result invalid, result refused, result untouched))
    Some amount then snapshot-amount ((amount, request count), (result pieces, (owner and matches) and (not failed)))

# Return the exact report used for the target decision to the file owner.
pub descriptor-snapshot-return is fn (
  plan : DescriptorRead,
  result : Record (reference : Optional (Int, Int), offset : Optional Int, count : Int, amount : Optional Int, pieces : List (Int, Int), invalid : Boolean, refused : Boolean, untouched : Boolean)
) -> Record (reference : Optional (Int, Int), offset : Optional Int, count : Int, amount : Optional Int, pieces : List (Int, Int), invalid : Boolean, refused : Boolean, untouched : Boolean, value : Optional Int)
  value is descriptor-snapshot-result (plan, result)
  (reference is result reference, offset is result offset, count is result count, amount is result amount, pieces is result pieces, invalid is result invalid, refused is result refused, untouched is result untouched, value is value)

# TK-X64-DIRECTORY-IO-001. A byte read never enumerates entries.
# Both words have already passed numerical admission. The supplied
# positional interval must also fit the signed file-offset domain.
pub directory-interval-fits? is fn ((offset : Int, count : Int)) -> Boolean
  (offset + count) <= 9223372036854775807

directory-at is fn (offset : Int, count : Int) -> Optional Int
  directory-interval-fits? (offset, count)
    false then Some -22
    true then Some -21

directory-bytes is fn (supplied : Optional Int, count : Int) -> Optional Int
  supplied
    None then Some -21
    Some offset then directory-at (offset, count)

inherited-pair? is fn ((owner : Int, serial : Int)) -> Boolean
  owner <= 4

directory-byte-result is fn ((reference : (Int, Int), supplied : Optional Int, count : Int), confirmed : Optional (Int, Int)) -> Optional Int
  absent : Optional Int is None
  (not (inherited-pair? reference)) and (matches-read-pair? (reference, confirmed))
    false then absent
    true then directory-bytes (supplied, count)

pub descriptor-directory-read-result is fn (plan : DescriptorRead, confirmed : Optional (Int, Int)) -> Optional Int
  absent : Optional Int is None
  plan
    ImmediateRead number then unclaimed-error (number, not (no-read-pair? confirmed))
    OwnerRead request then directory-byte-result (request, confirmed)
    otherwise absent

# LK-X64-DIRECTORY-IO-001. Both getdents64 arguments here are unsigned int.
pub ListingArguments is Union
  InvalidListingWords
  ListingWords : (Int, Int)

pub decode-listing is fn (descriptor : Int, count : Int) -> ListingArguments
  (word? descriptor) and (word? count)
    false then InvalidListingWords
    true then ListingWords (low-word descriptor, low-word count)

listing-slot is fn ((descriptor : Int, count : Int)) -> Optional Int
  Some descriptor

pub listing-descriptor is fn (args : ListingArguments) -> Optional Int
  absent : Optional Int is None
  args
    InvalidListingWords then absent
    ListingWords words then listing-slot words

pub ListingSelection is Union
  ListingFailure : Int
  ListingOwner : ((Int, Int), Int)
  UnknownListing

# getdents64 and fchdir share descriptor and inherited type checks.
DirectorySlot is Union
  SlotError : Int
  SlotOwner : (Int, Int)
  SlotUnknown

live-directory-slot is fn ((reference : (Int, Int), status : Int, stream : Boolean)) -> DirectorySlot
  inherited-pair? reference
    true then SlotError -20
    false then SlotOwner reference

directory-endpoint is fn (endpoint : DescriptorEndpoint) -> DirectorySlot
  endpoint
    UnknownEndpoint then SlotUnknown
    MissingEndpoint then SlotError -9
    LiveEndpoint data then live-directory-slot data

directory-slot is fn (fd : Int, (initial : List (Int, Int), source : Record (descriptor : Optional Int, missing : Boolean, owner : Optional (Int, Int), reference : Optional (Int, Int)))) -> DirectorySlot
  observation is (missing is source missing, owner is source owner, reference is source reference)
  matches-observation? (fd, source descriptor)
    false then SlotUnknown
    true then directory-endpoint (descriptor-endpoint (initial, observation))

selected-listing is fn ((fd : Int, count : Int), (initial : List (Int, Int), source : Record (descriptor : Optional Int, missing : Boolean, owner : Optional (Int, Int), reference : Optional (Int, Int)))) -> ListingSelection
  directory-slot (fd, (initial, source))
    SlotUnknown then UnknownListing
    SlotError code then ListingFailure code
    SlotOwner reference then ListingOwner (reference, count)

pub descriptor-listing is fn (args : ListingArguments, (initial : List (Int, Int), source : Record (descriptor : Optional Int, missing : Boolean, owner : Optional (Int, Int), reference : Optional (Int, Int)))) -> ListingSelection
  args
    InvalidListingWords then UnknownListing
    ListingWords words then selected-listing (words, (initial, source))

listing-pair is fn ((reference : (Int, Int), count : Int)) -> Optional (Int, Int)
  Some reference

pub listing-reference is fn (plan : ListingSelection) -> Optional (Int, Int)
  missing : Optional (Int, Int) is None
  plan
    ListingOwner data then listing-pair data
    otherwise missing

pub ListingCall is Union
  ListingError : Int
  ListingReady : ((Int, Int), Int)
  ListingUnavailable

measured-listing is fn (data : ((Int, Int), Int), measured : Boolean) -> ListingCall
  measured
    true then ListingReady data
    false then ListingUnavailable

resolve-listing is fn ((reference : (Int, Int), count : Int), (file : Optional (Int, Int), directory : Optional (Int, Int))) -> ListingCall
  regular is (matches-read-pair? (reference, file)) and (no-read-pair? directory)
  measured is (matches-read-pair? (reference, directory)) and (no-read-pair? file)
  regular
    true then ListingError -20
    false then measured-listing ((reference, count), measured)

early-listing is fn (code : Int, (file : Optional (Int, Int), directory : Optional (Int, Int))) -> ListingCall
  (no-read-pair? file) and (no-read-pair? directory)
    true then ListingError code
    false then ListingUnavailable

pub confirm-listing is fn (plan : ListingSelection, observations : (Optional (Int, Int), Optional (Int, Int))) -> ListingCall
  plan
    ListingFailure code then early-listing (code, observations)
    ListingOwner data then resolve-listing (data, observations)
    UnknownListing then ListingUnavailable

listing-command is fn ((reference : (Int, Int), count : Int)) -> Record (reference : Optional (Int, Int), count : Int)
  (reference is Some reference, count is count)

pub listing-request is fn (plan : ListingCall) -> Record (reference : Optional (Int, Int), count : Int)
  missing : Optional (Int, Int) is None
  plan
    ListingReady data then listing-command data
    otherwise (reference is missing, count is 0)

pub descriptor-listing-error is fn (plan : ListingCall) -> Optional Int
  absent : Optional Int is None
  plan
    ListingError code then Some code
    otherwise absent

# LK-X64-CWD-001. A valid slot only identifies an open description.
# Require its current owner and serial with the directory identity.
unknown-cwd is fn () -> Record (object : Optional Int, error : Optional Int)
  absent : Optional Int is None
  (object is absent, error is absent)

failed-cwd is fn (code : Int) -> Record (object : Optional Int, error : Optional Int)
  absent : Optional Int is None
  (object is absent, error is Some code)

early-cwd is fn (code : Int, (file : Optional (Int, Int), directory : Optional (Int, Int, Int))) -> Record (object : Optional Int, error : Optional Int)
  directory
    Some data then unknown-cwd ()
    None then unclaimed-cwd (code, file)

unclaimed-cwd is fn (code : Int, file : Optional (Int, Int)) -> Record (object : Optional Int, error : Optional Int)
  no-read-pair? file
    true then failed-cwd code
    false then unknown-cwd ()

observed-cwd is fn ((reference : (Int, Int), file : Optional (Int, Int)), (owner : Int, serial : Int, object : Int)) -> Record (object : Optional Int, error : Optional Int)
  absent : Optional Int is None
  agrees is ((owner, serial) = reference) and (object > 0)
  agrees and (no-read-pair? file)
    true then (object is Some object, error is absent)
    false then unknown-cwd ()

regular-cwd is fn (reference : (Int, Int), file : Optional (Int, Int)) -> Record (object : Optional Int, error : Optional Int)
  matches-read-pair? (reference, file)
    true then failed-cwd -20
    false then unknown-cwd ()

owned-cwd is fn (reference : (Int, Int), (file : Optional (Int, Int), directory : Optional (Int, Int, Int))) -> Record (object : Optional Int, error : Optional Int)
  directory
    Some data then observed-cwd ((reference, file), data)
    None then regular-cwd (reference, file)

resolved-cwd is fn (slot : DirectorySlot, reports : (Optional (Int, Int), Optional (Int, Int, Int))) -> Record (object : Optional Int, error : Optional Int)
  slot
    SlotUnknown then unknown-cwd ()
    SlotError code then early-cwd (code, reports)
    SlotOwner reference then owned-cwd (reference, reports)

pub descriptor-cwd is fn ((word : Int, initial : List (Int, Int), source : Record (descriptor : Optional Int, missing : Boolean, owner : Optional (Int, Int), reference : Optional (Int, Int))), reports : (Optional (Int, Int), Optional (Int, Int, Int))) -> Record (object : Optional Int, error : Optional Int)
  decode-descriptor word
    None then unknown-cwd ()
    Some fd then resolved-cwd (directory-slot (fd, (initial, source)), reports)

# LK-X64-CWD-001. Native getcwd takes unsigned long, unlike getdents64.
pub decode-cwd-size is fn (word : Int) -> Optional Int
  missing : Optional Int is None
  word? word
    false then missing
    true then Some word

# TK-X64-READLINK-001. Both calls take a signed int capacity.
link-capacity is fn (low : Int) -> Int
  low >= 2147483648
    true then low - 4294967296
    false then low

pub decode-link-size is fn (word : Int) -> Optional Int
  absent : Optional Int is None
  word? word
    false then absent
    true then Some (link-capacity (low-word word))

# TK-X64-OPEN-LINK-001. The same loop error applies to both calls.
pub link-loop-error is fn () -> Int
  -40

pub link-read-errors is fn () -> Record (inaccessible : Int, too-long : Int, missing : Int, invalid-base : Int, not-directory : Int, invalid : Int, exhausted : Int)
  (inaccessible is -14, too-long is -36, missing is -2, invalid-base is -9, not-directory is -20, invalid is -22, exhausted is link-loop-error ())

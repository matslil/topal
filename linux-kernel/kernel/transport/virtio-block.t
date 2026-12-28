use language (version is v0.1)
use library drivers (version is v0.1)

# TK-VIRTIO-BLOCK-001. Capacity and partition boundaries use
# protocol sectors. The logical block size and queue limit use bytes.
session? is fn ((device : Int, generation : Int, sectors : Int, unit : Int, limit : Int)) -> Boolean
  identity is (device > 0) and (generation > 0)
  capacity is (sectors > 0) and (sectors < 18446744073709551616)
  alignment is (unit > 0) and ((unit % 512) = 0)
  transfer is (limit >= unit) and (limit < 4294967296)
  (identity and capacity) and (alignment and transfer)

aligned? is fn ((base : Int, length : Int, unit : Int)) -> Boolean
  unit = 0
    true then false
    false then ((base % unit) = 0) and ((length % unit) = 0)

pub virtio-partition is fn (
  (device : Int, generation : Int, sectors : Int, unit : Int, limit : Int),
  (source : Int, observed : Int, start : Int, count : Int)
) -> Optional (Int, Int, Int, Int, Int, Int)
  absent : Optional (Int, Int, Int, Int, Int, Int) is None
  current is (device = source) and (generation = observed)
  valid is session? (device, generation, sectors, unit, limit)
  extent is (count > 0) and (drivers block-read block-range? (start, count, sectors))
  base is start * 512
  bytes is count * 512
  (current and valid) and (extent and (aligned? (base, bytes, unit)))
    false then absent
    true then Some (device, generation, base, bytes, unit, limit)

quotient is fn ((whole : Int, remainder : Int)) -> Int
  whole

# The identity and ticket remain private to the queue owner.
# Only the last two fields change units at this boundary.
sector-range is fn (
  (device : Int, generation : Int, ticket : Int, start : Int, length : Int)
) -> Optional (Int, Int, Int, Int, Int)
  absent : Optional (Int, Int, Int, Int, Int) is None
  sector is quotient (start /% 512)
  count is quotient (length /% 512)
  identity is (device > 0) and ((generation > 0) and (ticket > 0))
  size is (length > 0) and (length < 4294967296)
  extent is drivers block-read block-range? (sector, count, 18446744073709551615)
  (identity and size) and (extent and (aligned? (start, length, 512)))
    true then Some (device, generation, ticket, sector, count)
    false then absent

pub virtio-read is fn (request : Optional (Int, Int, Int, Int, Int)) -> Optional (Int, Int, Int, Int, Int)
  absent : Optional (Int, Int, Int, Int, Int) is None
  request
    None then absent
    Some key then sector-range key

# A receipt is a queue owner's observation, never device authority.
unmatched is fn () -> Record (checked : Optional (Int, Int, Int, Int, Int), status : Optional Int, data : List Int)
  missing : Optional (Int, Int, Int, Int, Int) is None
  unknown : Optional Int is None
  empty : List Int is Empty
  (checked is missing, status is unknown, data is empty)

returned-bytes is fn (status : Optional Int, data : List Int) -> List Int
  empty : List Int is Empty
  status
    None then empty
    Some code then success-bytes (code, data)

success-bytes is fn (code : Int, data : List Int) -> List Int
  empty : List Int is Empty
  code = 0
    true then data
    false then empty

confirm is fn (
  (requested : Optional (Int, Int, Int, Int, Int), expected : (Int, Int, Int, Int, Int)),
  (actual : (Int, Int, Int, Int, Int), status : Optional Int, data : List Int)
) -> Record (checked : Optional (Int, Int, Int, Int, Int), status : Optional Int, data : List Int)
  expected = actual
    false then unmatched ()
    true then (checked is requested, status is status, data is returned-bytes (status, data))

received is fn (
  (requested : Optional (Int, Int, Int, Int, Int), expected : (Int, Int, Int, Int, Int)),
  (completed : Optional (Int, Int, Int, Int, Int), status : Optional Int, data : List Int)
) -> Record (checked : Optional (Int, Int, Int, Int, Int), status : Optional Int, data : List Int)
  completed
    None then unmatched ()
    Some actual then confirm ((requested, expected), (actual, status, data))

pub virtio-return is fn (
  (requested : Optional (Int, Int, Int, Int, Int), completed : Optional (Int, Int, Int, Int, Int)),
  (status : Optional Int, data : List Int)
) -> Record (checked : Optional (Int, Int, Int, Int, Int), status : Optional Int, data : List Int)
  virtio-read requested
    None then unmatched ()
    Some expected then received ((requested, expected), (completed, status, data))

# TK-DEC-518. Only the header bytes are device-readable. The owner
# retains both keys privately and reserves the entire writable part.
pub BlockCommand is Union
  NoCommand
  ReadSectors : ((Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int))
  GetIdentity : (Int, Int, Int)

allowed? is fn (
  (source : Int, observed : Int, ticket : Int, sector : Int, count : Int),
  (device : Int, generation : Int, capacity : Int, unit : Int, limit : Int, space : Int)
) -> Boolean
  start is sector * 512
  length is count * 512
  valid is session? (device, generation, capacity, unit, limit)
  current is (device = source) and (generation = observed)
  fits is (length <= limit) and ((length + 1) <= space)
  disk is drivers block-read block-range? (sector, count, capacity)
  (valid and current) and (fits and (disk and (aligned? (start, length, unit))))

admit-read is fn (
  (device : Int, generation : Int, capacity : Int, unit : Int, limit : Int),
  (space : Int, request : (Int, Int, Int, Int, Int), key : (Int, Int, Int, Int, Int))
) -> BlockCommand
  allowed? (key, (device, generation, capacity, unit, limit, space))
    false then NoCommand
    true then ReadSectors (request, key)

pub read-command is fn (
  (session : (Int, Int, Int, Int, Int), space : Int), requested : Optional (Int, Int, Int, Int, Int)
) -> BlockCommand
  requested
    None then NoCommand
    Some request then planned (request, (session, space))

planned is fn (
  request : (Int, Int, Int, Int, Int), (session : (Int, Int, Int, Int, Int), space : Int)
) -> BlockCommand
  sector-range request
    None then NoCommand
    Some key then admit-read (session, (space, request, key))

little-word is fn (value : Int) -> List Int
  empty : List Int is Empty
  a is value % 256
  b is (quotient (value /% 256)) % 256
  c is (quotient (value /% 65536)) % 256
  d is (quotient (value /% 16777216)) % 256
  empty append a append b append c append d

header is fn (kind : Int, sector : Int) -> List Int
  words is (little-word kind) concat (little-word 0)
  high is quotient (sector /% 4294967296)
  words concat (little-word sector) concat (little-word high)

read-fields is fn ((device : Int, generation : Int, ticket : Int, sector : Int, count : Int)) -> Optional ((Int, Int, Int, Int, Int), List Int, Int)
  Some ((device, generation, ticket, sector, count), header (0, sector), (count * 512) + 1)

sector-key is fn ((request : (Int, Int, Int, Int, Int), key : (Int, Int, Int, Int, Int))) -> (Int, Int, Int, Int, Int)
  key

pub command-frame is fn (command : BlockCommand) -> Optional ((Int, Int, Int, Int, Int), List Int, Int)
  absent : Optional ((Int, Int, Int, Int, Int), List Int, Int) is None
  command
    NoCommand then absent
    ReadSectors details then read-fields (sector-key details)
    GetIdentity owner then Some (identity-key owner, header (8, 0), 21)

# TK-DEC-519. A short used prefix cannot cover the final status.
# Do not inspect any byte unless the exact writable part is present.
response is fn (size : Int, (used : Int, bytes : List Int)) -> (Optional Int, List Int)
  missing : Optional Int is None
  empty : List Int is Empty
  (used = (size + 1)) and ((entry-count bytes) = used)
    false then (missing, empty)
    true then split-response (size, bytes)

split-response is fn (size : Int, bytes : List Int) -> (Optional Int, List Int)
  empty : List Int is Empty
  code is bytes fold (-1) { previous, byte } byte
  code = 0
    true then (Some 0, bytes select-index (0 .. size))
    false then (Some code, empty)

read-size is fn ((device : Int, generation : Int, ticket : Int, start : Int, length : Int)) -> Int
  length

matches? is fn (observed : Optional (Int, Int, Int, Int, Int), key : (Int, Int, Int, Int, Int)) -> Boolean
  observed
    None then false
    Some actual then actual = key

read-reply is fn (
  (request : (Int, Int, Int, Int, Int), key : (Int, Int, Int, Int, Int)),
  (observed : Optional (Int, Int, Int, Int, Int), used : Int, bytes : List Int)
) -> Record (checked : Optional (Int, Int, Int, Int, Int), status : Optional Int, data : List Int)
  matches? (observed, key)
    false then unmatched ()
    true then virtio-return ((Some request, observed), response (read-size request, (used, bytes)))

pub returned-read is fn (
  (command : BlockCommand, observed : Optional (Int, Int, Int, Int, Int)),
  (used : Int, bytes : List Int)
) -> Record (checked : Optional (Int, Int, Int, Int, Int), status : Optional Int, data : List Int)
  command
    ReadSectors details then read-reply (details, (observed, used, bytes))
    otherwise unmatched ()

# TK-DEC-520. Count zero distinguishes this private key from any
# sector read. A short identifier needs a freshly cleared field.
identity-key is fn ((device : Int, generation : Int, ticket : Int)) -> (Int, Int, Int, Int, Int)
  (device, generation, ticket, 0, 0)

pub identity-command is fn (
  (device : Int, generation : Int, sectors : Int, unit : Int, limit : Int),
  (ticket : Int, space : Int)
) -> BlockCommand
  valid is session? (device, generation, sectors, unit, limit)
  valid and ((ticket > 0) and (space >= 21))
    true then GetIdentity (device, generation, ticket)
    false then NoCommand

pub identity-buffer is fn (command : BlockCommand) -> Optional List Int
  absent : Optional List Int is None
  word is little-word 0
  field is word concat word concat word concat word concat word
  command
    GetIdentity owner then Some (field append 255)
    otherwise absent

pub IdentityReply is Union
  NoIdentityReply
  InvalidIdentity
  IdentityIoError
  UnsupportedIdentity
  DeviceIdentity : (Int, Int, Int, List Int)

serial-byte is fn (
  (name : List Int, padding : Boolean, valid : Boolean), byte : Int
) -> (List Int, Boolean, Boolean)
  byte = 0
    true then (name, true, valid)
    false then (name append byte, padding, valid and ((not padding) and ((byte > 0) and (byte < 128))))

serial-result is fn (
  (device : Int, generation : Int, ticket : Int), (name : List Int, padding : Boolean, valid : Boolean)
) -> IdentityReply
  valid
    true then DeviceIdentity (device, generation, ticket, name)
    false then InvalidIdentity

identity-error is fn (code : Int) -> IdentityReply
  code = 2
    true then UnsupportedIdentity
    false then InvalidIdentity

decode-identity is fn (owner : (Int, Int, Int), (code : Int, bytes : List Int)) -> IdentityReply
  empty : List Int is Empty
  code = 0
    true then serial-result (owner, bytes fold (empty, false, true) { state, b } serial-byte (state, b))
    false then device-error code

device-error is fn (code : Int) -> IdentityReply
  code = 1
    true then IdentityIoError
    false then identity-error code

identity-result is fn (owner : (Int, Int, Int), (status : Optional Int, data : List Int)) -> IdentityReply
  status
    None then InvalidIdentity
    Some code then decode-identity (owner, (code, data))

identity-reply is fn (
  owner : (Int, Int, Int), (observed : Optional (Int, Int, Int, Int, Int), used : Int, bytes : List Int)
) -> IdentityReply
  matches? (observed, identity-key owner)
    false then NoIdentityReply
    true then identity-result (owner, response (20, (used, bytes)))

pub returned-identity is fn (
  (command : BlockCommand, observed : Optional (Int, Int, Int, Int, Int)),
  (used : Int, bytes : List Int)
) -> IdentityReply
  command
    GetIdentity owner then identity-reply (owner, (observed, used, bytes))
    otherwise NoIdentityReply

pub identity-observation is fn (reply : IdentityReply) -> Optional (Int, Int, Int, List Int)
  absent : Optional (Int, Int, Int, List Int) is None
  reply
    DeviceIdentity fields then Some fields
    otherwise absent

# TK-DEC-525. Consume the session projection directly. Missing
# readiness must never fall back to an earlier disk's geometry.
pub session-identity is fn (
  session : Optional (Int, Int, Int, Int, Int), request : (Int, Int)
) -> BlockCommand
  session
    None then NoCommand
    Some current then identity-command (current, request)

pub session-read is fn (
  (session : Optional (Int, Int, Int, Int, Int), space : Int),
  requested : Optional (Int, Int, Int, Int, Int)
) -> BlockCommand
  session
    None then NoCommand
    Some current then read-command ((current, space), requested)

# TK-DEC-526. Queue zero has one outstanding chain. Keep the
# completed count at full precision across both ring wrap points.
Cursor is Union
  Position : ((Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int), Int, Optional (Int, Int, Int, Int))

ReturnPolicy is Union
  WholeReturn
  TrackReturn : ((Int, Int, Int, Int), Int, Int)

Order is Union
  Reserved : (Cursor, BlockCommand, ReturnPolicy)

policy-of is fn ((cursor : Cursor, command : BlockCommand, policy : ReturnPolicy)) -> ReturnPolicy
  policy

return-policy is fn (order : Order) -> ReturnPolicy
  order
    Reserved fields then policy-of fields

ReturnStep is Enum (SignalStep, CheckBeforeWait, CheckBeforeControl, ControlStep, IndexStep, HeadStep, LengthStep, ResumeStep, TableStep, AvailableStep, HeaderStep, ReplyStep, RearmStep, CopyStep)

# TK-DEC-789. Retire rings before the table and the table before
# the request buffers it can reference. Preserve the failed step.
pub CleanupStep is Enum (MaskSignals, RequestReset, CheckReset, DrainAccess, SettleRequest, ReleaseUsed, ReleaseAvailable, ReleaseTable, ReleaseReply, ReleaseHeader)

pub ReleaseStep is Enum (CheckOwner, ReturnToCpu, DetachReferences, FreeAllocation)

# Keep the order once, independent of the current progress. Only a
# reclaimed submission holds returned bytes.
Progress is Union
  AwaitingPublication
  BuildingFields : ((Int, Int, Int, Int), Int, Int, Int)
  CheckingFlags : (Int, Int, Int, Int)
  SendingNotice : (Int, Int, Int, Int)
  Collecting : (ReturnStep, Int)
  AwaitingCompletion
  AwaitingReturn
  Returned : List Int
  Malformed
  Closing
  Retiring : (Boolean, Int, Int, CleanupStep)
  CleanupFailed : (Boolean, Int, Int, CleanupStep)
  Releasing : ((Boolean, Int, Int, CleanupStep), ReleaseStep)
  ReleaseFailed : ((Boolean, Int, Int, CleanupStep), ReleaseStep)

pub BlockPort is Union
  NoPort
  IdlePort : Cursor
  HeldPort : (Order, Progress)
  StoppedPort

pub PortPhase is Enum (Unavailable, Idle, Prepared, Building, Published, Notifying, Completing, Posted, Used, Replied, Broken, Draining, Stopped)

cleanup-phase is fn ((broken : Boolean, remaining : Int, index : Int, step : CleanupStep)) -> PortPhase
  broken
    true then Broken
    false then Draining

release-cursor is fn ((cursor : (Boolean, Int, Int, CleanupStep), step : ReleaseStep)) -> (Boolean, Int, Int, CleanupStep)
  cursor

held-phase is fn ((order : Order, progress : Progress)) -> PortPhase
  progress
    AwaitingPublication then Prepared
    BuildingFields data then Building
    CheckingFlags controls then Published
    SendingNotice controls then Notifying
    Collecting data then Completing
    AwaitingCompletion then Posted
    AwaitingReturn then Used
    Returned bytes then Replied
    Malformed then Broken
    Closing then Draining
    Retiring fields then cleanup-phase fields
    CleanupFailed fields then cleanup-phase fields
    Releasing fields then cleanup-phase (release-cursor fields)
    ReleaseFailed fields then cleanup-phase (release-cursor fields)

pub port-phase is fn (port : BlockPort) -> PortPhase
  port
    NoPort then Unavailable
    IdlePort cursor then Idle
    HeldPort data then held-phase data
    StoppedPort then Stopped

Reservation is Union
  Inactive
  Current : Order

at-phase is fn ((order : Order, progress : Progress), wanted : PortPhase) -> Reservation
  (held-phase (order, progress)) = wanted
    true then Current order
    false then Inactive

order-at is fn (port : BlockPort, wanted : PortPhase) -> Reservation
  port
    HeldPort data then at-phase (data, wanted)
    otherwise Inactive

Reply is Union
  NoReply
  ReadyReply : (Order, List Int)

returned-order is fn ((order : Order, progress : Progress)) -> Reply
  progress
    Returned bytes then ReadyReply (order, bytes)
    otherwise NoReply

reply-at is fn (port : BlockPort) -> Reply
  port
    HeldPort data then returned-order data
    otherwise NoReply

power-of-two? is fn (size : Int, ceiling : Int) -> Boolean
  sizes is collect (1 iterate ({ n } n * 2) take-while ({ n } n <= ceiling))
  sizes fold false { found, n } found or (n = size)

depth? is fn (size : Int) -> Boolean
  (size >= 4) and (power-of-two? (size, 32768))

layout-fits? is fn (
  (device : Int, lifetime : Int, sectors : Int, unit : Int, maximum : Int),
  (revision : Int, size : Int, segment : Int, slots : Int, space : Int)
) -> Boolean
  current is (revision >= 0) and (revision < 256)
  bounds is (segment >= 20) and (segment < 4294967296)
  count is (slots > 0) and ((slots + 2) <= size)
  payload is (maximum <= (segment * slots)) and ((maximum + 1) <= space)
  logical is (unit >= 512) and (power-of-two? (unit, 2147483648))
  disk is logical and (aligned? (sectors * 512, maximum, unit))
  (current and (depth? size)) and ((bounds and count) and (payload and disk))

fresh-port is fn (
  (session : (Int, Int, Int, Int, Int), budget : (Int, Int, Int, Int, Int)),
  binding : Optional (Int, Int, Int, Int)
) -> BlockPort
  (session? session) and (layout-fits? (session, budget))
    false then NoPort
    true then IdlePort (Position (session, budget, 0, binding))

pub open-port is fn (
  layout : Optional ((Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int)), (available : Int, used : Int)
) -> BlockPort
  (available = 0) and (used = 0)
    false then NoPort
    true then initial-port layout

initial-port is fn (
  layout : Optional ((Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int))
) -> BlockPort
  unbound : Optional (Int, Int, Int, Int) is None
  layout
    None then NoPort
    Some fields then fresh-port (fields, unbound)

# TK-DEC-812. Bind queue storage before taking the first command.
# Only the header and reply labels change between submissions.
valid-controls? is fn ((domain : Int, table : Int, available : Int, used : Int)) -> Boolean
  distinct is not ((table = available) or ((table = used) or (available = used)))
  live is ((domain > 0) and (table > 0)) and ((available > 0) and (used > 0))
  distinct and live

installed-port is fn (
  (session : (Int, Int, Int, Int, Int), budget : (Int, Int, Int, Int, Int), controls : (Int, Int, Int, Int)),
  (available : Int, used : Int)
) -> BlockPort
  ((available = 0) and (used = 0)) and (valid-controls? controls)
    false then NoPort
    true then fresh-port ((session, budget), Some controls)

pub open-installed-port is fn (
  installation : Optional ((Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int), (Int, Int, Int, Int)),
  indices : (Int, Int)
) -> BlockPort
  installation
    None then NoPort
    Some fields then installed-port (fields, indices)

room is fn ((revision : Int, entries : Int, segment : Int, slots : Int, space : Int)) -> Int
  space

reserve is fn (cursor : Cursor, command : BlockCommand) -> BlockPort
  command
    NoCommand then IdlePort cursor
    otherwise HeldPort (Reserved (cursor, command, WholeReturn), AwaitingPublication)

prepare-read is fn (
  (session : (Int, Int, Int, Int, Int), budget : (Int, Int, Int, Int, Int), completed : Int, binding : Optional (Int, Int, Int, Int)),
  requested : Optional (Int, Int, Int, Int, Int)
) -> BlockPort
  cursor is Position (session, budget, completed, binding)
  reserve (cursor, read-command ((session, room budget), requested))

queue-read is fn (cursor : Cursor, requested : Optional (Int, Int, Int, Int, Int)) -> BlockPort
  cursor
    Position data then prepare-read (data, requested)

pub reserve-read is fn (port : BlockPort, requested : Optional (Int, Int, Int, Int, Int)) -> BlockPort
  port
    IdlePort cursor then queue-read (cursor, requested)
    otherwise port

prepare-identity is fn (
  (session : (Int, Int, Int, Int, Int), budget : (Int, Int, Int, Int, Int), completed : Int, binding : Optional (Int, Int, Int, Int)),
  ticket : Int
) -> BlockPort
  cursor is Position (session, budget, completed, binding)
  reserve (cursor, identity-command (session, (ticket, room budget)))

queue-identity is fn (cursor : Cursor, ticket : Int) -> BlockPort
  cursor
    Position data then prepare-identity (data, ticket)

pub reserve-identity is fn (port : BlockPort, ticket : Int) -> BlockPort
  port
    IdlePort cursor then queue-identity (cursor, ticket)
    otherwise port

# TK-DEC-724. The identity request must belong to this session,
# including its negotiated transfer geometry.
cursor-session is fn (
  (session : (Int, Int, Int, Int, Int), budget : (Int, Int, Int, Int, Int), completed : Int, binding : Optional (Int, Int, Int, Int))
) -> (Int, Int, Int, Int, Int)
  session

current-session is fn (cursor : Cursor) -> (Int, Int, Int, Int, Int)
  cursor
    Position data then cursor-session data

selected-inquiry is fn (port : BlockPort, (session : (Int, Int, Int, Int, Int), ticket : Int)) -> BlockPort
  port
    IdlePort cursor then match-inquiry (cursor, (session, ticket))
    otherwise port

match-inquiry is fn (cursor : Cursor, (session : (Int, Int, Int, Int, Int), ticket : Int)) -> BlockPort
  session = (current-session cursor)
    false then IdlePort cursor
    true then queue-identity (cursor, ticket)

pub selected-identity is fn (
  port : BlockPort, selection : Optional ((Int, Int, Int, Int, Int), Int)
) -> BlockPort
  selection
    None then port
    Some fields then selected-inquiry (port, fields)

held is fn ((cursor : Cursor, command : BlockCommand, policy : ReturnPolicy)) -> BlockCommand
  command

retained is fn (order : Order) -> BlockCommand
  order
    Reserved fields then held fields

pub port-frame is fn (port : BlockPort) -> Optional ((Int, Int, Int, Int, Int), List Int, Int)
  absent : Optional ((Int, Int, Int, Int, Int), List Int, Int) is None
  order-at (port, Prepared)
    Current order then command-frame (retained order)
    otherwise absent

pub port-identity-buffer is fn (port : BlockPort) -> Optional List Int
  absent : Optional List Int is None
  order-at (port, Prepared)
    Current order then identity-buffer (retained order)
    otherwise absent

indices is fn (completed : Int, entries : Int) -> (Int, Int, Int)
  entries = 0
    true then (-1, -1, -1)
    false then (completed % entries, completed % 65536, (completed + 1) % 65536)

pub ring-position is fn (completed : Int, size : Int) -> Optional (Int, Int, Int)
  absent : Optional (Int, Int, Int) is None
  (completed >= 0) and (depth? size)
    false then absent
    true then Some (indices (completed, size))

# TK-DEC-527. The ordinal belongs to the owner. The device sees only
# the next available index and the head in the selected slot.
submission is fn (
  (device : Int, lifetime : Int, sectors : Int, unit : Int, maximum : Int),
  (revision : Int, completed : Int)
) -> (Int, Int, Int, Int)
  (device, lifetime, revision, completed + 1)

data-size is fn ((request : (Int, Int, Int, Int, Int), key : (Int, Int, Int, Int, Int))) -> Int
  read-size request

payload is fn (command : BlockCommand) -> Int
  command
    GetIdentity owner then 20
    ReadSectors details then data-size details
    NoCommand then 0

parts is fn ((full : Int, remainder : Int), segment : Int) -> (Int, Int, Int)
  (full, segment, remainder + 1)

split-payload is fn (length : Int, segment : Int) -> (Int, Int, Int)
  segment = 0
    true then (0, 0, 0)
    false then parts ((length - 1) /% segment, segment)

available-entry is fn ((slot : Int, previous : Int, next : Int)) -> (Int, Int, Int)
  (slot, next, 0)

order-fields is fn (
  (session : (Int, Int, Int, Int, Int), completed : Int, length : Int),
  (revision : Int, size : Int, segment : Int, slots : Int, space : Int)
) -> ((Int, Int, Int, Int), (Int, Int, Int), (Int, Int, Int))
  token is submission (session, (revision, completed))
  entry is available-entry (indices (completed, size))
  (token, entry, split-payload (length, segment))

cursor-order is fn (
  (session : (Int, Int, Int, Int, Int), budget : (Int, Int, Int, Int, Int), completed : Int, binding : Optional (Int, Int, Int, Int)),
  command : BlockCommand
) -> ((Int, Int, Int, Int), (Int, Int, Int), (Int, Int, Int))
  order-fields ((session, completed, payload command), budget)

describe is fn (
  (cursor : Cursor, command : BlockCommand, policy : ReturnPolicy)
) -> ((Int, Int, Int, Int), (Int, Int, Int), (Int, Int, Int))
  cursor
    Position data then cursor-order (data, command)

proposal is fn (order : Order) -> ((Int, Int, Int, Int), (Int, Int, Int), (Int, Int, Int))
  order
    Reserved fields then describe fields

pub Publication is Union
  NoPublication
  PublishChain : ((Int, Int, Int, Int), (Int, Int, Int), (Int, Int, Int))

pub port-plan is fn (port : BlockPort) -> Publication
  order-at (port, Prepared)
    Current order then PublishChain (proposal order)
    otherwise NoPublication

# TK-DEC-770. Request fresh, zeroed header and reply storage. Keep
# the token, domain and command key with both (size, alignment) pairs.
pub BufferRequest is Union
  NoBuffers
  RequestBuffers : ((Int, Int, Int, Int), Int, (Int, Int, Int, Int, Int), (Int, Int), (Int, Int))

# TK-DEC-863. The provider needs the two extents together. Retain the
# full request at the port for the independent supply check.
message-owner is fn (
  (device : Int, lifetime : Int, revision : Int, ordinal : Int), domain : Int
) -> (Int, Int, Int)
  (device, lifetime, domain)

message-parts is fn (
  (token : (Int, Int, Int, Int), domain : Int, key : (Int, Int, Int, Int, Int), header : (Int, Int), reply : (Int, Int))
) -> Optional ((Int, Int, Int), List (Int, Int))
  empty : List (Int, Int) is Empty
  Some (message-owner (token, domain), empty append header append reply)

pub message-allocation is fn (request : BufferRequest) -> Optional ((Int, Int, Int), List (Int, Int))
  absent : Optional ((Int, Int, Int), List (Int, Int)) is None
  request
    NoBuffers then absent
    RequestBuffers fields then message-parts fields

buffer-sizes is fn (
  (token : (Int, Int, Int, Int), domain : Int),
  (key : (Int, Int, Int, Int, Int), bytes : List Int, writable : Int)
) -> BufferRequest
  domain > 0
    false then NoBuffers
    true then RequestBuffers (token, domain, key, (entry-count bytes, 8), (writable, 1))

order-buffers is fn (
  (token : (Int, Int, Int, Int), entry : (Int, Int, Int), shape : (Int, Int, Int)),
  (domain : Int, frame : Optional ((Int, Int, Int, Int, Int), List Int, Int))
) -> BufferRequest
  frame
    None then NoBuffers
    Some fields then buffer-sizes ((token, domain), fields)

pub port-buffers is fn (port : BlockPort, domain : Int) -> BufferRequest
  order-at (port, Prepared)
    Inactive then NoBuffers
    Current order then request-buffers (order, domain)

cursor-binding is fn (
  (session : (Int, Int, Int, Int, Int), budget : (Int, Int, Int, Int, Int), completed : Int, binding : Optional (Int, Int, Int, Int))
) -> Optional (Int, Int, Int, Int)
  binding

reserved-binding is fn ((cursor : Cursor, command : BlockCommand, policy : ReturnPolicy)) -> Optional (Int, Int, Int, Int)
  cursor
    Position data then cursor-binding data

order-binding is fn (order : Order) -> Optional (Int, Int, Int, Int)
  order
    Reserved fields then reserved-binding fields

same-domain? is fn ((domain : Int, table : Int, available : Int, used : Int), requested : Int) -> Boolean
  domain = requested

accepts-domain? is fn (order : Order, domain : Int) -> Boolean
  order-binding order
    None then true
    Some controls then same-domain? (controls, domain)

request-buffers is fn (order : Order, domain : Int) -> BufferRequest
  accepts-domain? (order, domain)
    false then NoBuffers
    true then order-buffers (proposal order, (domain, command-frame (retained order)))

# TK-DEC-771. Keep the installation and the provider's original
# request together. Labels describe observations, never addresses.
pub BufferSupply is Union
  NoSupply
  Supplied : ((Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int), (Int, Int, Int, Int), BufferRequest, Int, Int)

fresh-label? is fn (label : Int, (table : Int, available : Int, used : Int)) -> Boolean
  (label > 0) and (not ((label = table) or ((label = available) or (label = used))))

distinct-storage? is fn (
  (domain : Int, table : Int, available : Int, used : Int), (message : Int, reply : Int)
) -> Boolean
  controls is (table, available, used)
  fresh is (fresh-label? (message, controls)) and (fresh-label? (reply, controls))
  (valid-controls? (domain, table, available, used)) and (fresh and (not (message = reply)))

reported-supply is fn (
  (session : (Int, Int, Int, Int, Int), budget : (Int, Int, Int, Int, Int), controls : (Int, Int, Int, Int)),
  (request : BufferRequest, message : Int, reply : Int)
) -> BufferSupply
  Supplied (session, budget, controls, request, message, reply)

pub buffer-supply is fn (
  installation : Optional ((Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int), (Int, Int, Int, Int)),
  (request : BufferRequest, message : Int, reply : Int)
) -> BufferSupply
  installation
    None then NoSupply
    Some fields then reported-supply (fields, (request, message, reply))

Construction is Union
  NoConstruction
  Construct : (Order, Int, Int, Int, Int, Int, Int)

same-buffers? is fn (
  expected : ((Int, Int, Int, Int), Int, (Int, Int, Int, Int, Int), (Int, Int), (Int, Int)),
  observed : BufferRequest
) -> Boolean
  observed
    NoBuffers then false
    RequestBuffers actual then actual = expected

matching-buffers? is fn (expected : BufferRequest, observed : BufferRequest) -> Boolean
  expected
    NoBuffers then false
    RequestBuffers fields then same-buffers? (fields, observed)

cursor-layout is fn (
  (session : (Int, Int, Int, Int, Int), budget : (Int, Int, Int, Int, Int), completed : Int, binding : Optional (Int, Int, Int, Int))
) -> ((Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int))
  (session, budget)

reserved-layout is fn (
  (cursor : Cursor, command : BlockCommand, policy : ReturnPolicy)
) -> ((Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int))
  cursor
    Position data then cursor-layout data

order-layout is fn (order : Order) -> ((Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int))
  order
    Reserved fields then reserved-layout fields

matching-installation? is fn (order : Order, controls : (Int, Int, Int, Int)) -> Boolean
  order-binding order
    None then true
    Some expected then expected = controls

construction is fn (
  order : Order,
  (session : (Int, Int, Int, Int, Int), budget : (Int, Int, Int, Int, Int), controls : (Int, Int, Int, Int),
    request : BufferRequest, message : Int, reply : Int)
) -> Construction
  distinct is distinct-storage? (controls, (message, reply))
  (distinct and (matching-installation? (order, controls))) and ((order-layout order) = (session, budget))
    false then NoConstruction
    true then check-receipt ((order, request, message, reply), controls)

check-receipt is fn (
  (order : Order, request : BufferRequest, message : Int, reply : Int),
  (domain : Int, table : Int, available : Int, used : Int)
) -> Construction
  wanted is order-buffers (proposal order, (domain, command-frame (retained order)))
  matching-buffers? (wanted, request)
    false then NoConstruction
    true then Construct (order, table, available, message, reply, domain, used)

supplied-order is fn (order : Order, supply : BufferSupply) -> Construction
  supply
    NoSupply then NoConstruction
    Supplied data then construction (order, data)

construction-at is fn (port : BlockPort, supply : BufferSupply) -> Construction
  order-at (port, Prepared)
    Inactive then NoConstruction
    Current order then supplied-order (order, supply)

# Each store is (buffer, offset, width, value). The fresh reply is
# already zeroed. Initialize the final status to a non-success value.
initial-stores is fn (
  (message : Int, reply : Int), (kind : Int, sector : Int, size : Int)
) -> List (Int, Int, Int, Int)
  empty : List (Int, Int, Int, Int) is Empty
  words is empty append (message, 0, 4, kind) append (message, 4, 4, 0)
  words append (message, 8, 8, sector) append (reply, size, 1, 255)

read-stores is fn (
  labels : (Int, Int), (device : Int, generation : Int, ticket : Int, sector : Int, count : Int)
) -> List (Int, Int, Int, Int)
  initial-stores (labels, (0, sector, count * 512))

command-stores is fn ((order : Order, table : Int, available : Int, message : Int, reply : Int, domain : Int, used : Int)) -> List (Int, Int, Int, Int)
  empty : List (Int, Int, Int, Int) is Empty
  retained order
    NoCommand then empty
    GetIdentity owner then initial-stores ((message, reply), (8, 0, 20))
    ReadSectors details then read-stores ((message, reply), sector-key details)

pub port-stores is fn (port : BlockPort, supply : BufferSupply) -> List (Int, Int, Int, Int)
  empty : List (Int, Int, Int, Int) is Empty
  construction-at (port, supply)
    NoConstruction then empty
    Construct data then command-stores data

# TK-DEC-763. Bind the reference at the table offset through the
# buffer provider. Only the eight bytes at offset + 8 are ordinary data.
pub DirectDescriptor is Union
  NoDescriptor
  HeaderDescriptor : (Int, Int, Int, List Int)
  ReplyDescriptor : (Int, Int, Int, List Int)

little-half is fn (value : Int) -> List Int
  empty : List Int is Empty
  empty append (value % 256) append (quotient (value /% 256))

descriptor-fields is fn ((length : Int, flags : Int, next : Int)) -> List Int
  (little-word length) concat (little-half flags) concat (little-half next)

# TK-DEC-772. Use one selection of offset, target span, flags and
# successor for both the encoded bytes and the provider operations.
data-descriptor is fn ((index : Int, segment : Int, length : Int)) -> (Int, Int, Int, Int, Int)
  offset is (index - 1) * segment
  (16 * index, offset, length, 3, index + 1)

reply-descriptor is fn ((full : Int, segment : Int, last : Int), index : Int) -> (Int, Int, Int, Int, Int)
  index <= full
    true then data-descriptor (index, segment, segment)
    false then final-descriptor ((full, segment, last), index)

final-descriptor is fn ((full : Int, segment : Int, last : Int), index : Int) -> (Int, Int, Int, Int, Int)
  index = (full + 1)
    true then data-descriptor (index, segment, last)
    false then (16 * index, (full * segment) + last, 1, 2, 0)

chain-entry is fn ((full : Int, segment : Int, last : Int), index : Int) -> (Int, Int, Int, Int, Int)
  index = 0
    true then (0, 0, 16, 1, 1)
    false then reply-descriptor ((full, segment, last), index)

encoded-entry is fn ((base : Int, offset : Int, length : Int, flags : Int, next : Int)) -> DirectDescriptor
  fields is descriptor-fields (length, flags, next)
  base = 0
    true then HeaderDescriptor (base, offset, length, fields)
    false then ReplyDescriptor (base, offset, length, fields)

in-chain? is fn (shape : (Int, Int, Int), index : Int) -> Boolean
  (index >= 0) and (index <= (status-index shape))

choose-descriptor is fn (
  (token : (Int, Int, Int, Int), entry : (Int, Int, Int), shape : (Int, Int, Int)),
  (expected : (Int, Int, Int, Int), index : Int)
) -> DirectDescriptor
  (expected = token) and (in-chain? (shape, index))
    true then encoded-entry (chain-entry (shape, index))
    false then NoDescriptor

status-index is fn ((full : Int, segment : Int, last : Int)) -> Int
  full + 2

pub port-descriptor is fn (
  port : BlockPort, selection : ((Int, Int, Int, Int), Int)
) -> DirectDescriptor
  port-plan port
    NoPublication then NoDescriptor
    PublishChain fields then choose-descriptor (fields, selection)

# The first tuple requests a private eight-byte reference and names
# the full target length. Only the three following fields are integers.
pub DescriptorStores is Union
  NoStores
  StoreDescriptor : ((Int, Int, Int, Int, Int, Int), List (Int, Int, Int, Int))

bind-entry is fn (
  (table : Int, message : Int, reply : Int), (base : Int, offset : Int, length : Int, flags : Int, next : Int)
) -> DescriptorStores
  empty : List (Int, Int, Int, Int) is Empty
  size is empty append (table, base + 8, 4, length)
  stores is size append (table, base + 12, 2, flags) append (table, base + 14, 2, next)
  base = 0
    true then StoreDescriptor ((table, base, message, offset, 8, length), stores)
    false then StoreDescriptor ((table, base, reply, offset, 8, length), stores)

bind-part is fn (
  (token : (Int, Int, Int, Int), entry : (Int, Int, Int), shape : (Int, Int, Int)),
  (table : Int, message : Int, reply : Int, index : Int)
) -> DescriptorStores
  in-chain? (shape, index)
    false then NoStores
    true then bind-entry ((table, message, reply), chain-entry (shape, index))

bound-entry is fn (
  (order : Order, table : Int, available : Int, message : Int, reply : Int, domain : Int, used : Int), index : Int
) -> DescriptorStores
  bind-part (proposal order, (table, message, reply, index))

pub port-binding is fn (port : BlockPort, (supply : BufferSupply, index : Int)) -> DescriptorStores
  construction-at (port, supply)
    NoConstruction then NoStores
    Construct data then bound-entry (data, index)

# TK-DEC-764. The head and the index are separate 16-bit stores.
# The provider must order the descriptor and head before the index.
available-slot is fn (slot : Int) -> Int
  4 + (slot * 2)

available-fields is fn ((slot : Int, next : Int, head : Int)) -> (Int, List Int, Int, List Int)
  (available-slot slot, little-half head, 2, little-half next)

slot-stores is fn (available : Int, (slot : Int, next : Int, head : Int)) -> List (Int, Int, Int, Int)
  empty : List (Int, Int, Int, Int) is Empty
  empty append (available, available-slot slot, 2, head) append (available, 2, 2, next)

chain-stores is fn (
  available : Int, (token : (Int, Int, Int, Int), entry : (Int, Int, Int), shape : (Int, Int, Int))
) -> List (Int, Int, Int, Int)
  slot-stores (available, entry)

available-stores is fn (
  (order : Order, table : Int, available : Int, message : Int, reply : Int, domain : Int, used : Int)
) -> List (Int, Int, Int, Int)
  chain-stores (available, proposal order)

pub port-available-stores is fn (port : BlockPort, supply : BufferSupply) -> List (Int, Int, Int, Int)
  empty : List (Int, Int, Int, Int) is Empty
  construction-at (port, supply)
    NoConstruction then empty
    Construct data then available-stores data

# TK-DEC-774. A provider can apply the request one checked operation
# at a time. Never materialize the whole chain to find the next field.
pub QueueOperation is Union
  NoOperation
  ConfirmOwnership
  StoreInteger : (Int, Int, Int, Int)
  BindSpan : (Int, Int, Int, Int, Int, Int)
  PrepareHeader : Int
  PrepareReply : Int
  PrepareTable : Int
  OrderHead : Int
  PrepareAvailable : Int
  ConfirmSignal
  ConfirmConfiguration : Boolean
  ReturnUsed : Int
  ReadUsedIndex : (Int, Int, Int)
  ReadUsedHead : (Int, Int, Int)
  ReadUsedLength : (Int, Int, Int)
  ReturnTable : Int
  ReturnAvailable : Int
  ReturnHeader : Int
  ReturnReply : Int
  PrepareUsed : Int
  CopyReply : (Int, Int)

pub QueueWork is Union
  NoWork
  Perform : ((Int, Int, Int, Int), (Int, Int, Int, Int, Int), (Int, Int, Int, Int), Int, Int, Int, QueueOperation)

begin-fields is fn (
  (order : Order, table : Int, available : Int, message : Int, reply : Int, domain : Int, used : Int)
) -> BlockPort
  HeldPort (order, BuildingFields ((domain, table, available, used), message, reply, 0))

unbound-construction is fn (port : BlockPort, supply : BufferSupply) -> BlockPort
  construction-at (port, supply)
    NoConstruction then port
    Construct data then begin-fields data

# Whole publication and untracked completion cannot confirm the
# installed queue. Keep those paths for the original unbound port.
unbound-order is fn (port : BlockPort) -> Reservation
  order-at (port, Prepared)
    Inactive then Inactive
    Current order then check-unbound order

check-unbound is fn (order : Order) -> Reservation
  order-binding order
    None then Current order
    Some controls then Inactive

pub port-begin is fn (port : BlockPort, supply : BufferSupply) -> BlockPort
  unbound-order port
    Inactive then port
    Current order then unbound-construction (port, supply)

# TK-DEC-779. Select the completion protocol before any store.
track-reservation is fn (
  (cursor : Cursor, command : BlockCommand, previous : ReturnPolicy), policy : ReturnPolicy
) -> Order
  Reserved (cursor, command, policy)

track-order is fn (order : Order, policy : ReturnPolicy) -> Order
  order
    Reserved fields then track-reservation (fields, policy)

begin-ordered is fn (
  (order : Order, table : Int, available : Int, message : Int, reply : Int, domain : Int, used : Int)
) -> BlockPort
  tracked is track-order (order, TrackReturn ((domain, table, available, used), message, reply))
  begin-fields (tracked, table, available, message, reply, domain, used)

pub port-begin-ordered is fn (port : BlockPort, supply : BufferSupply) -> BlockPort
  construction-at (port, supply)
    NoConstruction then port
    Construct data then begin-ordered data

select-store is fn (
  (remaining : Int, selected : Optional (Int, Int, Int, Int)), field : (Int, Int, Int, Int)
) -> (Int, Optional (Int, Int, Int, Int))
  remaining = 0
    true then (-1, Some field)
    false then (remaining - 1, selected)

selected-store is fn ((remaining : Int, selected : Optional (Int, Int, Int, Int))) -> QueueOperation
  selected
    None then NoOperation
    Some field then StoreInteger field

integer-operation is fn (stores : List (Int, Int, Int, Int), index : Int) -> QueueOperation
  absent : Optional (Int, Int, Int, Int) is None
  selected-store (stores fold (index, absent) { state, field } select-store (state, field))

descriptor-operation is fn (
  (binding : (Int, Int, Int, Int, Int, Int), stores : List (Int, Int, Int, Int)), field : Int
) -> QueueOperation
  field = 0
    true then BindSpan binding
    false then integer-operation (stores, field - 1)

table-operation is fn (
  (order : Order, table : Int, available : Int, message : Int, reply : Int, domain : Int, used : Int),
  (index : Int, field : Int)
) -> QueueOperation
  bound-entry ((order, table, available, message, reply, domain, used), index)
    NoStores then NoOperation
    StoreDescriptor fields then descriptor-operation (fields, field)

publish-operation is fn (
  (order : Order, table : Int, available : Int, message : Int, reply : Int, domain : Int, used : Int),
  index : Int
) -> QueueOperation
  index
    = 0 then PrepareHeader message
    = 1 then PrepareReply reply
    = 2 then PrepareTable table
    = 3 then integer-operation (chain-stores (available, proposal order), 0)
    = 4 then OrderHead available
    = 5 then integer-operation (chain-stores (available, proposal order), 1)
    = 6 then PrepareAvailable available
    otherwise NoOperation

descriptor-count is fn (
  (token : (Int, Int, Int, Int), entry : (Int, Int, Int), shape : (Int, Int, Int))
) -> Int
  (status-index shape) + 1

operation-at is fn (
  (order : Order, table : Int, available : Int, message : Int, reply : Int, domain : Int, used : Int),
  index : Int
) -> QueueOperation
  data is (order, table, available, message, reply, domain, used)
  publication is 5 + (4 * (descriptor-count (proposal order)))
  index
    = 0 then ConfirmOwnership
    < 5 then integer-operation (command-stores data, index - 1)
    < publication then table-operation (data, (index - 5) /% 4)
    otherwise publish-operation (data, index - publication)

requested-work is fn (
  (order : Order, message : Int, reply : Int, index : Int),
  (domain : Int, table : Int, available : Int, used : Int)
) -> QueueWork
  action is operation-at ((order, table, available, message, reply, domain, used), index)
  completion-key (retained order)
    None then NoWork
    Some key then Perform (private-key (proposal order), key, (domain, table, available, used), message, reply, index, action)

installed? is fn (
  (order : Order, controls : (Int, Int, Int, Int)),
  (session : (Int, Int, Int, Int, Int), budget : (Int, Int, Int, Int, Int), current : (Int, Int, Int, Int))
) -> Boolean
  (controls = current) and ((order-layout order) = (session, budget))

checked-work is fn (
  (order : Order, installation : ((Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int), (Int, Int, Int, Int))),
  (controls : (Int, Int, Int, Int), message : Int, reply : Int, index : Int)
) -> QueueWork
  installed? ((order, controls), installation)
    false then NoWork
    true then requested-work ((order, message, reply, index), controls)

building-work is fn (
  (order : Order, progress : Progress), installation : ((Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int), (Int, Int, Int, Int))
) -> QueueWork
  progress
    BuildingFields fields then checked-work ((order, installation), fields)
    otherwise NoWork

active-work is fn (
  port : BlockPort, installation : ((Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int), (Int, Int, Int, Int))
) -> QueueWork
  port
    HeldPort data then building-work (data, installation)
    otherwise NoWork

pub port-work is fn (
  port : BlockPort, installation : Optional ((Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int), (Int, Int, Int, Int))
) -> QueueWork
  installation
    None then NoWork
    Some current then active-work (port, current)

advance-work is fn (
  order : Order,
  (token : (Int, Int, Int, Int), key : (Int, Int, Int, Int, Int), controls : (Int, Int, Int, Int),
    message : Int, reply : Int, index : Int, action : QueueOperation)
) -> BlockPort
  action
    NoOperation then HeldPort (order, Malformed)
    PrepareAvailable label then HeldPort (order, CheckingFlags controls)
    otherwise HeldPort (order, BuildingFields (controls, message, reply, index + 1))

reported-work is fn (
  (port : BlockPort, order : Order, expected : QueueWork, success : Boolean),
  (token : (Int, Int, Int, Int), key : (Int, Int, Int, Int, Int), controls : (Int, Int, Int, Int),
    message : Int, reply : Int, index : Int, action : QueueOperation)
) -> BlockPort
  observed is Perform (token, key, controls, message, reply, index, action)
  same-order? (order, token)
    false then port
    true then accept-work (order, (expected, success and (expected = observed)))

accept-work is fn (order : Order, (expected : QueueWork, matches : Boolean)) -> BlockPort
  matches
    false then HeldPort (order, Malformed)
    true then advance-expected (order, expected)

advance-expected is fn (order : Order, expected : QueueWork) -> BlockPort
  expected
    NoWork then HeldPort (order, Malformed)
    Perform data then advance-work (order, data)

confirm-work is fn (
  (port : BlockPort, order : Order, expected : QueueWork), (observed : QueueWork, success : Boolean)
) -> BlockPort
  expected
    NoWork then HeldPort (order, Malformed)
    otherwise confirm-current ((port, order, expected, success), observed)

confirm-current is fn (
  (port : BlockPort, order : Order, expected : QueueWork, success : Boolean), observed : QueueWork
) -> BlockPort
  observed
    NoWork then HeldPort (order, Malformed)
    Perform data then reported-work ((port, order, expected, success), data)

pub port-confirm is fn (
  port : BlockPort,
  (installation : Optional ((Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int), (Int, Int, Int, Int)),
    observed : QueueWork, success : Boolean)
) -> BlockPort
  order-at (port, Building)
    Inactive then port
    Current order then confirm-work ((port, order, port-work (port, installation)), (observed, success))

# TK-DEC-776. A provider observation of flags must follow index
# visibility. No completion or CPU buffer authority follows from it.
pub QueueNotice is Union
  NoNotice
  ReadSuppression : ((Int, Int, Int, Int), Int, Int, Int, Int)
  NotifyQueue : ((Int, Int, Int, Int), Int, Int)

select-notice is fn (
  (order : Order, sending : Boolean), (domain : Int, table : Int, available : Int, used : Int)
) -> QueueNotice
  token is private-key (proposal order)
  sending
    false then ReadSuppression (token, domain, used, 0, 2)
    true then NotifyQueue (token, domain, 0)

current-notice is fn (
  (order : Order, controls : (Int, Int, Int, Int), sending : Boolean),
  current : ((Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int), (Int, Int, Int, Int))
) -> QueueNotice
  installed? ((order, controls), current)
    false then NoNotice
    true then select-notice ((order, sending), controls)

held-notice is fn (
  (order : Order, progress : Progress),
  current : ((Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int), (Int, Int, Int, Int))
) -> QueueNotice
  progress
    CheckingFlags controls then current-notice ((order, controls, false), current)
    SendingNotice controls then current-notice ((order, controls, true), current)
    otherwise NoNotice

installed-notice is fn (
  port : BlockPort, current : ((Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int), (Int, Int, Int, Int))
) -> QueueNotice
  port
    HeldPort data then held-notice (data, current)
    otherwise NoNotice

pub port-notice is fn (
  port : BlockPort, installation : Optional ((Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int), (Int, Int, Int, Int))
) -> QueueNotice
  installation
    None then NoNotice
    Some current then installed-notice (port, current)

# TK-DEC-777. Only the notification step selects a transport write.
pub notice-request is fn (notice : QueueNotice) -> Optional ((Int, Int, Int, Int), Int, Int)
  absent : Optional ((Int, Int, Int, Int), Int, Int) is None
  notice
    NotifyQueue request then Some request
    otherwise absent

suppression is fn (
  (order : Order, controls : (Int, Int, Int, Int)), bytes : List Int
) -> BlockPort
  empty : List Int is Empty
  bytes = (empty append 0 append 0)
    true then HeldPort (order, SendingNotice controls)
    false then finish-notice (order, bytes = (empty append 1 append 0))

finish-notice is fn (order : Order, accepted : Boolean) -> BlockPort
  accepted
    false then HeldPort (order, Malformed)
    true then wait-completion order

wait-completion is fn (order : Order) -> BlockPort
  return-policy order
    WholeReturn then HeldPort (order, AwaitingCompletion)
    TrackReturn fields then HeldPort (order, Collecting (SignalStep, 0))

notice-result is fn ((order : Order, progress : Progress), bytes : List Int) -> BlockPort
  progress
    CheckingFlags controls then suppression ((order, controls), bytes)
    SendingNotice controls then finish-notice (order, (entry-count bytes) = 0)
    otherwise HeldPort (order, progress)

flag-token is fn ((token : (Int, Int, Int, Int), domain : Int, used : Int, offset : Int, width : Int)) -> (Int, Int, Int, Int)
  token

notice-token is fn ((token : (Int, Int, Int, Int), domain : Int, queue : Int)) -> (Int, Int, Int, Int)
  token

unrelated-notice? is fn (order : Order, observed : QueueNotice) -> Boolean
  observed
    NoNotice then false
    ReadSuppression fields then not (same-order? (order, flag-token fields))
    NotifyQueue fields then not (same-order? (order, notice-token fields))

check-notice is fn (
  (order : Order, progress : Progress), (expected : QueueNotice, observed : QueueNotice, bytes : List Int, success : Boolean)
) -> BlockPort
  pending is held-phase (order, progress)
  (pending = Published) or (pending = Notifying)
    false then HeldPort (order, progress)
    true then resolve-pending ((order, progress), (expected, observed, bytes, success))

resolve-pending is fn (
  (order : Order, progress : Progress), (expected : QueueNotice, observed : QueueNotice, bytes : List Int, success : Boolean)
) -> BlockPort
  expected
    NoNotice then HeldPort (order, Malformed)
    otherwise resolve-current ((order, progress), (unrelated-notice? (order, observed), success and (expected = observed), bytes))

resolve-current is fn (
  (order : Order, progress : Progress), (unrelated : Boolean, valid : Boolean, bytes : List Int)
) -> BlockPort
  unrelated
    true then HeldPort (order, progress)
    false then apply-notice ((order, progress), (valid, bytes))

apply-notice is fn ((order : Order, progress : Progress), (valid : Boolean, bytes : List Int)) -> BlockPort
  valid
    false then HeldPort (order, Malformed)
    true then notice-result ((order, progress), bytes)

pub port-resolve is fn (
  port : BlockPort,
  (installation : Optional ((Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int), (Int, Int, Int, Int)),
    observed : QueueNotice, bytes : List Int, success : Boolean)
) -> BlockPort
  port
    HeldPort data then check-notice (data, (port-notice (port, installation), observed, bytes, success))
    otherwise port

pub ring-update is fn (completed : Int, size : Int) -> Optional (Int, List Int, Int, List Int)
  absent : Optional (Int, List Int, Int, List Int) is None
  ring-position (completed, size)
    None then absent
    Some position then Some (available-fields (available-entry position))

publish-fields is fn (
  (token : (Int, Int, Int, Int), entry : (Int, Int, Int), shape : (Int, Int, Int)),
  expected : (Int, Int, Int, Int)
) -> Optional (Int, (Int, List Int, Int, List Int))
  absent : Optional (Int, (Int, List Int, Int, List Int)) is None
  token = expected
    true then Some ((status-index shape) + 1, available-fields entry)
    false then absent

pub port-publication is fn (
  port : BlockPort, token : (Int, Int, Int, Int)
) -> Optional (Int, (Int, List Int, Int, List Int))
  absent : Optional (Int, (Int, List Int, Int, List Int)) is None
  port-plan port
    NoPublication then absent
    PublishChain fields then publish-fields (fields, token)

posted? is fn (
  (token : (Int, Int, Int, Int), entry : (Int, Int, Int), shape : (Int, Int, Int)),
  (observed : (Int, Int, Int, Int), actual : (Int, Int, Int), split : (Int, Int, Int))
) -> Boolean
  (token = observed) and ((entry = actual) and (shape = split))

confirm-publication is fn (
  order : Order, observed : ((Int, Int, Int, Int), (Int, Int, Int), (Int, Int, Int))
) -> BlockPort
  posted? (proposal order, observed)
    false then HeldPort (order, Malformed)
    true then HeldPort (order, AwaitingCompletion)

published is fn (
  order : Order, observed : ((Int, Int, Int, Int), (Int, Int, Int), (Int, Int, Int))
) -> BlockPort
  same-order? (order, private-key observed)
    false then HeldPort (order, AwaitingPublication)
    true then confirm-publication (order, observed)

pub port-posted is fn (
  port : BlockPort, observed : ((Int, Int, Int, Int), (Int, Int, Int), (Int, Int, Int))
) -> BlockPort
  unbound-order port
    Current order then published (order, observed)
    otherwise port

private-key is fn (
  (token : (Int, Int, Int, Int), entry : (Int, Int, Int), shape : (Int, Int, Int))
) -> (Int, Int, Int, Int)
  token

same-order? is fn (order : Order, token : (Int, Int, Int, Int)) -> Boolean
  (private-key (proposal order)) = token

written-length is fn (order : Order) -> Int
  (payload (retained order)) + 1

checked-entry is fn (order : Order, valid : Boolean) -> BlockPort
  valid
    false then HeldPort (order, Malformed)
    true then HeldPort (order, AwaitingReturn)

used-slot is fn (
  (order : Order, slot : Int), report : Optional (Int, Int, Int)
) -> BlockPort
  report
    None then HeldPort (order, Malformed)
    Some entry then checked-entry (order, entry = (slot, 0, written-length order))

progress is fn (
  (order : Order, slot : Int, next : Int),
  (index : Int, report : Optional (Int, Int, Int))
) -> BlockPort
  index = next
    false then HeldPort (order, Malformed)
    true then used-slot ((order, slot), report)

observe is fn (
  (slot : Int, next : Int, head : Int),
  (order : Order, index : Int, report : Optional (Int, Int, Int))
) -> BlockPort
  index = ((next + 65535) % 65536)
    true then HeldPort (order, AwaitingCompletion)
    false then progress ((order, slot, next), (index, report))

check-index is fn (
  (expected : (Int, Int, Int, Int), entry : (Int, Int, Int), shape : (Int, Int, Int)),
  (order : Order, token : (Int, Int, Int, Int), index : Int, report : Optional (Int, Int, Int))
) -> BlockPort
  token = expected
    false then HeldPort (order, AwaitingCompletion)
    true then observe (entry, (order, index, report))

pub port-used is fn (
  port : BlockPort, (token : (Int, Int, Int, Int), index : Int, report : Optional (Int, Int, Int))
) -> BlockPort
  order-at (port, Posted)
    Current order then check-index (proposal order, (order, token, index, report))
    otherwise port

# TK-DEC-765. Only an observed advance selects the used entry.
# Check exact little-endian bytes without truncating malformed fields.
pub UsedStep is Union
  NoUsedStep
  WaitForUsed
  InvalidUsedIndex
  ReadUsedEntry : (Int, Int)

index-step is fn (
  (slot : Int, next : Int, head : Int), bytes : List Int
) -> UsedStep
  bytes = (little-half next)
    true then ReadUsedEntry (used-offset (slot, next, head), 8)
    false then previous-index (next, bytes)

previous-index is fn (next : Int, bytes : List Int) -> UsedStep
  bytes = (little-half ((next + 65535) % 65536))
    true then WaitForUsed
    false then InvalidUsedIndex

posted-index is fn (
  (expected : (Int, Int, Int, Int), entry : (Int, Int, Int), shape : (Int, Int, Int)),
  (token : (Int, Int, Int, Int), offset : Int, bytes : List Int)
) -> UsedStep
  expected = token
    false then NoUsedStep
    true then located-index (entry, (offset, bytes))

located-index is fn (
  entry : (Int, Int, Int), (offset : Int, bytes : List Int)
) -> UsedStep
  offset = 2
    false then InvalidUsedIndex
    true then index-step (entry, bytes)

pub port-used-index is fn (
  port : BlockPort, sample : ((Int, Int, Int, Int), Int, List Int)
) -> UsedStep
  order-at (port, Posted)
    Current order then posted-index (proposal order, sample)
    otherwise NoUsedStep

match-entry is fn (
  (order : Order, expected : (Int, Int)), (offset : Int, bytes : List Int)
) -> BlockPort
  fields is (little-word 0) concat (little-word (written-length order))
  located is (offset, entry-count bytes) = expected
  checked-entry (order, located and (bytes = fields))

used-entry is fn (
  (order : Order, expected : (Int, Int)), report : Optional (Int, List Int)
) -> BlockPort
  report
    None then HeldPort (order, Malformed)
    Some field then match-entry ((order, expected), field)

apply-index is fn (
  order : Order, (sample : ((Int, Int, Int, Int), Int, List Int), report : Optional (Int, List Int))
) -> BlockPort
  posted-index (proposal order, sample)
    ReadUsedEntry position then used-entry ((order, position), report)
    InvalidUsedIndex then HeldPort (order, Malformed)
    otherwise HeldPort (order, AwaitingCompletion)

pub port-used-fields is fn (
  port : BlockPort, fields : (((Int, Int, Int, Int), Int, List Int), Optional (Int, List Int))
) -> BlockPort
  order-at (port, Posted)
    Current order then apply-index (order, fields)
    otherwise port

# TK-DEC-528. A used entry establishes the count only. A separate
# owner observation returns the bytes for this exact submission.
copied is fn (order : Order, bytes : List Int) -> BlockPort
  expected is written-length order
  (entry-count bytes) = expected
    false then HeldPort (order, Malformed)
    true then HeldPort (order, Returned bytes)

reclaimed is fn (order : Order, (token : (Int, Int, Int, Int), bytes : List Int)) -> BlockPort
  same-order? (order, token)
    false then HeldPort (order, AwaitingReturn)
    true then copied (order, bytes)

pub port-reclaimed is fn (port : BlockPort, receipt : ((Int, Int, Int, Int), List Int)) -> BlockPort
  order-at (port, Used)
    Current order then reclaimed (order, receipt)
    otherwise port

# TK-DEC-779. Keep the provider's control and message identities
# until the last byte is copied. A signal alone proves no progress.
ring-entry is fn (
  (token : (Int, Int, Int, Int), entry : (Int, Int, Int), shape : (Int, Int, Int))
) -> (Int, Int, Int)
  entry

used-offset is fn ((slot : Int, next : Int, head : Int)) -> Int
  4 + (slot * 8)

collection-action is fn (
  (order : Order, step : ReturnStep, message : Int, reply : Int),
  (domain : Int, table : Int, available : Int, used : Int)
) -> QueueOperation
  offset is used-offset (ring-entry (proposal order))
  step
    SignalStep then ConfirmSignal
    CheckBeforeWait then ConfirmConfiguration false
    CheckBeforeControl then ConfirmConfiguration true
    ControlStep then ReturnUsed used
    IndexStep then ReadUsedIndex (used, 2, 2)
    HeadStep then ReadUsedHead (used, offset, 4)
    LengthStep then ReadUsedLength (used, offset + 4, 4)
    ResumeStep then PrepareUsed used
    TableStep then ReturnTable table
    AvailableStep then ReturnAvailable available
    HeaderStep then ReturnHeader message
    ReplyStep then ReturnReply reply
    RearmStep then PrepareUsed used
    CopyStep then CopyReply (reply, written-length order)

tracked-work is fn (
  (controls : (Int, Int, Int, Int), message : Int, reply : Int),
  (order : Order, step : ReturnStep, index : Int, current : ((Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int), (Int, Int, Int, Int)))
) -> QueueWork
  installed? ((order, controls), current)
    false then NoWork
    true then collection-work ((order, step, index), (controls, message, reply))

collection-work is fn (
  (order : Order, step : ReturnStep, index : Int), (controls : (Int, Int, Int, Int), message : Int, reply : Int)
) -> QueueWork
  action is collection-action ((order, step, message, reply), controls)
  completion-key (retained order)
    None then NoWork
    Some key then Perform (private-key (proposal order), key, controls, message, reply, index, action)

pending-work is fn (
  (order : Order, current : ((Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int), (Int, Int, Int, Int))),
  (step : ReturnStep, index : Int)
) -> QueueWork
  return-policy order
    WholeReturn then NoWork
    TrackReturn fields then tracked-work (fields, (order, step, index, current))

collecting-work is fn (
  (order : Order, progress : Progress), current : ((Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int), (Int, Int, Int, Int))
) -> QueueWork
  progress
    Collecting cursor then pending-work ((order, current), cursor)
    otherwise NoWork

installed-collection is fn (
  port : BlockPort, current : ((Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int), (Int, Int, Int, Int))
) -> QueueWork
  port
    HeldPort data then collecting-work (data, current)
    otherwise NoWork

pub port-collection is fn (
  port : BlockPort, installation : Optional ((Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int), (Int, Int, Int, Int))
) -> QueueWork
  installation
    None then NoWork
    Some current then installed-collection (port, current)

# TK-DEC-782. A later signal wait on the same submission has a
# different operation number, even though its PCI field is unchanged.
pub signal-buffers? is fn (
  controls : (Int, Int, Int, Int), (queue : Int, message : Int, reply : Int, index : Int)
) -> Boolean
  ((queue = 0) and (index >= 0)) and (distinct-storage? (controls, (message, reply)))

pending-signal is fn (
  (token : (Int, Int, Int, Int), key : (Int, Int, Int, Int, Int), controls : (Int, Int, Int, Int),
    message : Int, reply : Int, index : Int, action : QueueOperation)
) -> Optional ((Int, Int, Int, Int), (Int, Int, Int, Int), (Int, Int, Int, Int))
  absent : Optional ((Int, Int, Int, Int), (Int, Int, Int, Int), (Int, Int, Int, Int)) is None
  action
    ConfirmSignal then Some (token, controls, (0, message, reply, index))
    otherwise absent

pub signal-request is fn (work : QueueWork) -> Optional ((Int, Int, Int, Int), (Int, Int, Int, Int), (Int, Int, Int, Int))
  absent : Optional ((Int, Int, Int, Int), (Int, Int, Int, Int), (Int, Int, Int, Int)) is None
  work
    NoWork then absent
    Perform data then pending-signal data

# TK-DEC-787. A recheck receipt also identifies the queue indication
# held across the check. A successful empty action cannot replace it.
pending-check is fn (
  (token : (Int, Int, Int, Int), key : (Int, Int, Int, Int, Int), controls : (Int, Int, Int, Int),
    message : Int, reply : Int, index : Int, action : QueueOperation)
) -> Optional ((Int, Int, Int, Int), (Int, Int, Int, Int), (Int, Int, Int, Int), Boolean)
  absent : Optional ((Int, Int, Int, Int), (Int, Int, Int, Int), (Int, Int, Int, Int), Boolean) is None
  action
    ConfirmConfiguration queue then Some (token, controls, (0, message, reply, index), queue)
    otherwise absent

pub recheck-request is fn (work : QueueWork) -> Optional ((Int, Int, Int, Int), (Int, Int, Int, Int), (Int, Int, Int, Int), Boolean)
  absent : Optional ((Int, Int, Int, Int), (Int, Int, Int, Int), (Int, Int, Int, Int), Boolean) is None
  work
    NoWork then absent
    Perform data then pending-check data

same-check? is fn (
  expected : ((Int, Int, Int, Int), (Int, Int, Int, Int), (Int, Int, Int, Int), Boolean), receipt : Optional ((Int, Int, Int, Int), (Int, Int, Int, Int), (Int, Int, Int, Int), Boolean)
) -> Boolean
  receipt
    None then false
    Some fields then fields = expected

checked-work? is fn (
  work : QueueWork, receipt : Optional ((Int, Int, Int, Int), (Int, Int, Int, Int), (Int, Int, Int, Int), Boolean)
) -> Boolean
  recheck-request work
    None then false
    Some expected then same-check? (expected, receipt)

continue-collection is fn (
  (order : Order, index : Int), (next : ReturnStep, valid : Boolean)
) -> BlockPort
  valid
    false then HeldPort (order, Malformed)
    true then HeldPort (order, Collecting (next, index + 1))

collection-index is fn ((order : Order, index : Int), bytes : List Int) -> BlockPort
  index-step (ring-entry (proposal order), bytes)
    WaitForUsed then continue-collection ((order, index), (ResumeStep, true))
    ReadUsedEntry position then continue-collection ((order, index), (HeadStep, true))
    otherwise HeldPort (order, Malformed)

apply-collection is fn (
  (order : Order, bytes : List Int), (step : ReturnStep, index : Int)
) -> BlockPort
  cursor is (order, index)
  none : List Int is Empty
  empty is bytes = none
  step
    SignalStep then continue-collection (cursor, (ControlStep, empty))
    CheckBeforeWait then HeldPort (order, Malformed)
    CheckBeforeControl then HeldPort (order, Malformed)
    ControlStep then continue-collection (cursor, (IndexStep, empty))
    IndexStep then collection-index (cursor, bytes)
    HeadStep then continue-collection (cursor, (LengthStep, bytes = (little-word 0)))
    LengthStep then continue-collection (cursor, (TableStep, bytes = (little-word (written-length order))))
    ResumeStep then continue-collection (cursor, (SignalStep, empty))
    TableStep then continue-collection (cursor, (AvailableStep, empty))
    AvailableStep then continue-collection (cursor, (HeaderStep, empty))
    HeaderStep then continue-collection (cursor, (ReplyStep, empty))
    ReplyStep then continue-collection (cursor, (RearmStep, empty))
    RearmStep then continue-collection (cursor, (CopyStep, empty))
    CopyStep then copied (order, bytes)

work-token is fn (
  (token : (Int, Int, Int, Int), key : (Int, Int, Int, Int, Int), controls : (Int, Int, Int, Int),
    message : Int, reply : Int, index : Int, action : QueueOperation)
) -> (Int, Int, Int, Int)
  token

other-work? is fn (order : Order, observed : QueueWork) -> Boolean
  observed
    NoWork then false
    Perform data then not (same-order? (order, work-token data))

# TK-DEC-783. A configuration indication and a queue indication
# can share one observation. Keep the queue bit through revalidation.
ReturnEvidence is Union
  CompletedAction : (List Int, Boolean)
  SampledSignal : Optional (Boolean, Boolean)
  Rechecked : Boolean

signal-step is fn ((queue : Boolean, changed : Boolean)) -> ReturnStep
  (queue, changed)
    = (false, false) then SignalStep
    = (true, false) then ControlStep
    = (false, true) then CheckBeforeWait
    otherwise CheckBeforeControl

apply-signal is fn (
  (order : Order, indications : Optional (Boolean, Boolean)), (step : ReturnStep, index : Int)
) -> BlockPort
  indications
    None then HeldPort (order, Malformed)
    Some flags then continue-collection ((order, index), (signal-step flags, step = SignalStep))

apply-action is fn ((order : Order, cursor : (ReturnStep, Int)), (bytes : List Int, success : Boolean)) -> BlockPort
  success
    false then HeldPort (order, Malformed)
    true then apply-collection ((order, bytes), cursor)

apply-check is fn (
  (order : Order, valid : Boolean), (step : ReturnStep, index : Int)
) -> BlockPort
  step
    CheckBeforeWait then continue-collection ((order, index), (SignalStep, valid))
    CheckBeforeControl then continue-collection ((order, index), (ControlStep, valid))
    otherwise HeldPort (order, Malformed)

matching-evidence is fn (
  (order : Order, cursor : (ReturnStep, Int)), evidence : ReturnEvidence
) -> BlockPort
  evidence
    CompletedAction data then apply-action ((order, cursor), data)
    SampledSignal bits then apply-signal ((order, bits), cursor)
    Rechecked valid then apply-check ((order, valid), cursor)

match-collection is fn (
  (order : Order, cursor : (ReturnStep, Int)), (expected : QueueWork, observed : QueueWork, evidence : ReturnEvidence)
) -> BlockPort
  other-work? (order, observed)
    true then HeldPort (order, Collecting cursor)
    false then accept-collection ((order, cursor), (evidence, observed = expected))

accept-collection is fn (
  (order : Order, cursor : (ReturnStep, Int)), (evidence : ReturnEvidence, matches : Boolean)
) -> BlockPort
  matches
    false then HeldPort (order, Malformed)
    true then matching-evidence ((order, cursor), evidence)

check-collection is fn (
  (order : Order, progress : Progress), (expected : QueueWork, observed : QueueWork, evidence : ReturnEvidence)
) -> BlockPort
  progress
    Collecting cursor then confirm-collection ((order, cursor), (expected, observed, evidence))
    otherwise HeldPort (order, progress)

confirm-collection is fn (
  (order : Order, cursor : (ReturnStep, Int)), (expected : QueueWork, observed : QueueWork, evidence : ReturnEvidence)
) -> BlockPort
  expected
    NoWork then HeldPort (order, Malformed)
    otherwise match-collection ((order, cursor), (expected, observed, evidence))

pub port-collected is fn (
  port : BlockPort,
  (installation : Optional ((Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int), (Int, Int, Int, Int)),
    observed : QueueWork, bytes : List Int, success : Boolean)
) -> BlockPort
  port
    HeldPort data then check-collection (data, (port-collection (port, installation), observed, CompletedAction (bytes, success)))
    otherwise port

pub port-rechecked is fn (
  port : BlockPort,
  (installation : Optional ((Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int), (Int, Int, Int, Int)),
    observed : QueueWork, receipt : Optional ((Int, Int, Int, Int), (Int, Int, Int, Int), (Int, Int, Int, Int), Boolean))
) -> BlockPort
  port
    HeldPort data then check-collection (data, (port-collection (port, installation), observed, Rechecked (checked-work? (observed, receipt))))
    otherwise port

pub port-signalled is fn (
  port : BlockPort,
  (installation : Optional ((Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int), (Int, Int, Int, Int)),
    observed : QueueWork, indications : Optional (Boolean, Boolean))
) -> BlockPort
  port
    HeldPort data then check-collection (data, (port-collection (port, installation), observed, SampledSignal indications))
    otherwise port

completion-key is fn (command : BlockCommand) -> Optional (Int, Int, Int, Int, Int)
  absent : Optional (Int, Int, Int, Int, Int) is None
  command
    NoCommand then absent
    GetIdentity owner then Some (identity-key owner)
    ReadSectors details then Some (sector-key details)

read-result is fn (
  (order : Order, bytes : List Int)
) -> Record (checked : Optional (Int, Int, Int, Int, Int), status : Optional Int, data : List Int)
  command is retained order
  returned-read ((command, completion-key command), (entry-count bytes, bytes))

pub port-read is fn (
  port : BlockPort
) -> Record (checked : Optional (Int, Int, Int, Int, Int), status : Optional Int, data : List Int)
  reply-at port
    ReadyReply reply then read-result reply
    otherwise unmatched ()

serial-result-from-port is fn ((order : Order, bytes : List Int)) -> IdentityReply
  command is retained order
  returned-identity ((command, completion-key command), (entry-count bytes, bytes))

pub port-identity is fn (port : BlockPort) -> IdentityReply
  reply-at port
    ReadyReply reply then serial-result-from-port reply
    otherwise NoIdentityReply

inquiry-owner is fn (
  (device : Int, generation : Int, sectors : Int, unit : Int, maximum : Int), ticket : Int
) -> (Int, Int, Int)
  (device, generation, ticket)

same-inquiry? is fn (
  (cursor : Cursor, command : BlockCommand, policy : ReturnPolicy), (session : (Int, Int, Int, Int, Int), ticket : Int)
) -> Boolean
  command
    GetIdentity owner then (session = (current-session cursor)) and (owner = (inquiry-owner (session, ticket)))
    otherwise false

check-inquiry is fn (order : Order, selection : ((Int, Int, Int, Int, Int), Int)) -> Boolean
  order
    Reserved fields then same-inquiry? (fields, selection)

identified-session is fn (
  session : (Int, Int, Int, Int, Int), reply : IdentityReply
) -> Optional ((Int, Int, Int, Int, Int), (Int, Int, Int, List Int))
  absent : Optional ((Int, Int, Int, Int, Int), (Int, Int, Int, List Int)) is None
  reply
    DeviceIdentity fields then Some (session, fields)
    otherwise absent

inquiry-reply is fn (
  (order : Order, bytes : List Int), (session : (Int, Int, Int, Int, Int), ticket : Int)
) -> Optional ((Int, Int, Int, Int, Int), (Int, Int, Int, List Int))
  absent : Optional ((Int, Int, Int, Int, Int), (Int, Int, Int, List Int)) is None
  check-inquiry (order, (session, ticket))
    false then absent
    true then identified-session (session, serial-result-from-port (order, bytes))

checked-inquiry is fn (
  port : BlockPort, selection : ((Int, Int, Int, Int, Int), Int)
) -> Optional ((Int, Int, Int, Int, Int), (Int, Int, Int, List Int))
  absent : Optional ((Int, Int, Int, Int, Int), (Int, Int, Int, List Int)) is None
  reply-at port
    ReadyReply reply then inquiry-reply (reply, selection)
    otherwise absent

pub selected-identity-reply is fn (
  port : BlockPort, selection : Optional ((Int, Int, Int, Int, Int), Int)
) -> Optional ((Int, Int, Int, Int, Int), (Int, Int, Int, List Int))
  absent : Optional ((Int, Int, Int, Int, Int), (Int, Int, Int, List Int)) is None
  selection
    None then absent
    Some fields then checked-inquiry (port, fields)

increment is fn (
  (session : (Int, Int, Int, Int, Int), budget : (Int, Int, Int, Int, Int), completed : Int, binding : Optional (Int, Int, Int, Int))
) -> BlockPort
  IdlePort (Position (session, budget, completed + 1, binding))

advance is fn ((cursor : Cursor, command : BlockCommand, policy : ReturnPolicy)) -> BlockPort
  cursor
    Position data then increment data

release is fn (order : Order) -> BlockPort
  order
    Reserved fields then advance fields

consume is fn ((order : Order, bytes : List Int), token : (Int, Int, Int, Int)) -> BlockPort
  same-order? (order, token)
    false then HeldPort (order, Returned bytes)
    true then release order

pub port-consumed is fn (port : BlockPort, token : (Int, Int, Int, Int)) -> BlockPort
  reply-at port
    ReadyReply reply then consume (reply, token)
    otherwise port

# TK-DEC-748. Return the successor and the serial together. An
# unrelated receipt cannot take an outstanding order off the port.
pub InquiryReturn is Union
  NoInquiryReply : BlockPort
  ConsumedInquiry : (BlockPort, ((Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int), (Int, Int, Int, List Int)))

return-serial is fn (
  (session : (Int, Int, Int, Int, Int), budget : (Int, Int, Int, Int, Int), completed : Int, binding : Optional (Int, Int, Int, Int)),
  reply : IdentityReply
) -> InquiryReturn
  next is increment (session, budget, completed, binding)
  reply
    DeviceIdentity fields then ConsumedInquiry (next, (session, budget, fields))
    otherwise NoInquiryReply next

consume-serial is fn ((cursor : Cursor, command : BlockCommand, policy : ReturnPolicy), bytes : List Int) -> InquiryReturn
  returned is serial-result-from-port (Reserved (cursor, command, policy), bytes)
  cursor
    Position data then return-serial (data, returned)

release-inquiry is fn (order : Order, bytes : List Int) -> InquiryReturn
  order
    Reserved fields then consume-serial (fields, bytes)

match-return is fn (
  (order : Order, bytes : List Int), (selection : ((Int, Int, Int, Int, Int), Int), token : (Int, Int, Int, Int))
) -> InquiryReturn
  (check-inquiry (order, selection)) and (same-order? (order, token))
    false then NoInquiryReply (HeldPort (order, Returned bytes))
    true then release-inquiry (order, bytes)

consume-selected is fn (
  port : BlockPort, confirmation : (((Int, Int, Int, Int, Int), Int), (Int, Int, Int, Int))
) -> InquiryReturn
  reply-at port
    ReadyReply data then match-return (data, confirmation)
    otherwise NoInquiryReply port

pub inquiry-return is fn (
  port : BlockPort, (selection : Optional ((Int, Int, Int, Int, Int), Int), token : (Int, Int, Int, Int))
) -> InquiryReturn
  selection
    None then NoInquiryReply port
    Some fields then consume-selected (port, (fields, token))

# TK-DEC-813. Recheck the whole installation at owner boundaries.
# A cursor opened with the layout alone carries no such evidence.
position-matches? is fn (
  (session : (Int, Int, Int, Int, Int), budget : (Int, Int, Int, Int, Int), completed : Int, binding : Optional (Int, Int, Int, Int)),
  current : ((Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int), (Int, Int, Int, Int))
) -> Boolean
  binding
    None then false
    Some controls then current = (session, budget, controls)

cursor-matches? is fn (
  cursor : Cursor, current : ((Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int), (Int, Int, Int, Int))
) -> Boolean
  cursor
    Position data then position-matches? (data, current)

reserved-cursor is fn ((cursor : Cursor, command : BlockCommand, policy : ReturnPolicy)) -> Cursor
  cursor

held-cursor is fn ((order : Order, progress : Progress)) -> Cursor
  order
    Reserved fields then reserved-cursor fields

port-matches? is fn (
  port : BlockPort, current : ((Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int), (Int, Int, Int, Int))
) -> Boolean
  port
    IdlePort cursor then cursor-matches? (cursor, current)
    HeldPort fields then cursor-matches? (held-cursor fields, current)
    otherwise false

on-installation? is fn (
  port : BlockPort, installation : Optional ((Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int), (Int, Int, Int, Int))
) -> Boolean
  installation
    None then false
    Some current then port-matches? (port, current)

pub installed-inquiry-return is fn (
  port : BlockPort,
  (installation : Optional ((Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int), (Int, Int, Int, Int)),
    selection : Optional ((Int, Int, Int, Int, Int), Int), token : (Int, Int, Int, Int))
) -> InquiryReturn
  on-installation? (port, installation)
    false then NoInquiryReply port
    true then inquiry-return (port, (selection, token))

reusable-port is fn (
  (port : BlockPort, observation : ((Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int), (Int, Int, Int, List Int)))
) -> BlockPort
  port

pub inquiry-port is fn (result : InquiryReturn) -> BlockPort
  result
    NoInquiryReply port then port
    ConsumedInquiry data then reusable-port data

serial-report is fn (
  (port : BlockPort, observation : ((Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int), (Int, Int, Int, List Int)))
) -> Optional ((Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int), (Int, Int, Int, List Int))
  Some observation

pub inquiry-observation is fn (
  result : InquiryReturn
) -> Optional ((Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int), (Int, Int, Int, List Int))
  absent : Optional ((Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int), (Int, Int, Int, List Int)) is None
  result
    NoInquiryReply port then absent
    ConsumedInquiry data then serial-report data

# TK-DEC-529. Stop admitting work immediately. Preserve the order
# while its owner handles the request and drains the submission.
close-order is fn ((order : Order, progress : Progress)) -> BlockPort
  progress
    Malformed then HeldPort (order, Malformed)
    Retiring fields then HeldPort (order, progress)
    CleanupFailed fields then HeldPort (order, progress)
    Releasing fields then HeldPort (order, progress)
    ReleaseFailed fields then HeldPort (order, progress)
    otherwise HeldPort (order, Closing)

pub close-port is fn (port : BlockPort) -> BlockPort
  port
    IdlePort cursor then StoppedPort
    HeldPort data then close-order data
    otherwise port

drain-order is fn ((order : Order, progress : Progress)) -> Reservation
  progress
    Closing then Current order
    Malformed then Current order
    Retiring fields then Current order
    CleanupFailed fields then Current order
    Releasing fields then Current order
    ReleaseFailed fields then Current order
    otherwise Inactive

closing-order is fn (port : BlockPort) -> Reservation
  port
    HeldPort data then drain-order data
    otherwise Inactive

drain-keys is fn (order : Order) -> Optional ((Int, Int, Int, Int), (Int, Int, Int, Int, Int))
  absent : Optional ((Int, Int, Int, Int), (Int, Int, Int, Int, Int)) is None
  completion-key (retained order)
    None then absent
    Some key then Some (private-key (proposal order), key)

pub port-drain is fn (port : BlockPort) -> Optional ((Int, Int, Int, Int), (Int, Int, Int, Int, Int))
  absent : Optional ((Int, Int, Int, Int), (Int, Int, Int, Int, Int)) is None
  closing-order port
    Current order then drain-keys order
    otherwise absent

abort-transfer is fn (
  (request : (Int, Int, Int, Int, Int), key : (Int, Int, Int, Int, Int)), broken : Boolean
) -> Optional ((Int, Int, Int, Int, Int), Boolean)
  Some (request, broken)

abort-command is fn (command : BlockCommand, broken : Boolean) -> Optional ((Int, Int, Int, Int, Int), Boolean)
  absent : Optional ((Int, Int, Int, Int, Int), Boolean) is None
  command
    ReadSectors details then abort-transfer (details, broken)
    otherwise absent

pub port-abort is fn (port : BlockPort) -> Optional ((Int, Int, Int, Int, Int), Boolean)
  absent : Optional ((Int, Int, Int, Int, Int), Boolean) is None
  closing-order port
    Current order then abort-command (retained order, (port-phase port) = Broken)
    otherwise absent

aggregate-stop? is fn (order : Order, token : (Int, Int, Int, Int)) -> Boolean
  return-policy order
    WholeReturn then same-order? (order, token)
    TrackReturn fields then false

draining? is fn (port : BlockPort, token : (Int, Int, Int, Int)) -> Boolean
  closing-order port
    Current order then aggregate-stop? (order, token)
    otherwise false

pub port-stopped is fn (
  port : BlockPort, (token : (Int, Int, Int, Int), handled : Boolean, quiescent : Boolean, reclaimed : Boolean)
) -> BlockPort
  (draining? (port, token)) and (handled and (quiescent and reclaimed))
    false then port
    true then StoppedPort

# TK-DEC-789. The owner uses the original binding even after losing
# a discovery record or rejecting the current installation.
pub QueueCleanup is Union
  NoCleanup
  Clean : ((Int, Int, Int, Int), (Int, Int, Int, Int, Int), (Int, Int, Int, Int), Int, Int, Boolean, Int, Int, CleanupStep)

begin-cleanup is fn ((order : Order, progress : Progress), polls : Int) -> BlockPort
  progress
    Closing then HeldPort (order, Retiring (false, polls, 0, MaskSignals))
    Malformed then HeldPort (order, Retiring (true, polls, 0, MaskSignals))
    otherwise HeldPort (order, progress)

ordered-cleanup is fn ((order : Order, progress : Progress), polls : Int) -> BlockPort
  return-policy order
    WholeReturn then HeldPort (order, progress)
    TrackReturn fields then begin-cleanup ((order, progress), polls)

pub port-retire is fn (port : BlockPort, polls : Int) -> BlockPort
  polls > 0
    false then port
    true then start-cleanup (port, polls)

start-cleanup is fn (port : BlockPort, polls : Int) -> BlockPort
  port
    HeldPort data then ordered-cleanup (data, polls)
    otherwise port

cleanup-work is fn (
  (token : (Int, Int, Int, Int), key : (Int, Int, Int, Int, Int), controls : (Int, Int, Int, Int), message : Int, reply : Int),
  (broken : Boolean, remaining : Int, index : Int, step : CleanupStep)
) -> QueueCleanup
  Clean (token, key, controls, message, reply, broken, remaining, index, step)

cleanup-buffers is fn (
  (order : Order, cursor : (Boolean, Int, Int, CleanupStep), key : (Int, Int, Int, Int, Int)),
  (controls : (Int, Int, Int, Int), message : Int, reply : Int)
) -> QueueCleanup
  cleanup-work ((private-key (proposal order), key, controls, message, reply), cursor)

cleanup-key is fn (
  (order : Order, cursor : (Boolean, Int, Int, CleanupStep)), key : (Int, Int, Int, Int, Int)
) -> QueueCleanup
  return-policy order
    WholeReturn then NoCleanup
    TrackReturn fields then cleanup-buffers ((order, cursor, key), fields)

cleanup-at is fn (order : Order, cursor : (Boolean, Int, Int, CleanupStep)) -> QueueCleanup
  completion-key (retained order)
    None then NoCleanup
    Some key then cleanup-key ((order, cursor), key)

cleanup-observation is fn ((order : Order, progress : Progress), failed : Boolean) -> QueueCleanup
  progress
    Retiring data then selected-cleanup ((order, data), not failed)
    CleanupFailed data then selected-cleanup ((order, data), failed)
    ReleaseFailed data then selected-cleanup ((order, release-cursor data), failed)
    otherwise NoCleanup

selected-cleanup is fn ((order : Order, cursor : (Boolean, Int, Int, CleanupStep)), wanted : Boolean) -> QueueCleanup
  wanted
    true then cleanup-at (order, cursor)
    false then NoCleanup

pub port-cleanup is fn (port : BlockPort) -> QueueCleanup
  port
    HeldPort data then cleanup-observation (data, false)
    otherwise NoCleanup

pub port-cleanup-failure is fn (port : BlockPort) -> QueueCleanup
  port
    HeldPort data then cleanup-observation (data, true)
    otherwise NoCleanup

# TK-DEC-790. Index zero is the write. Numbered reads have their
# own identities so the write cannot stand in for reset completion.
reset-selection is fn (
  (token : (Int, Int, Int, Int), key : (Int, Int, Int, Int, Int), controls : (Int, Int, Int, Int), message : Int, reply : Int,
    broken : Boolean, remaining : Int, index : Int, step : CleanupStep)
) -> Optional ((Int, Int, Int, Int), (Int, Int, Int, Int, Int), (Int, Int, Int, Int), (Int, Int, Int, Int), Boolean, Int)
  absent : Optional ((Int, Int, Int, Int), (Int, Int, Int, Int, Int), (Int, Int, Int, Int), (Int, Int, Int, Int), Boolean, Int) is None
  write is (step = RequestReset) and (index = 0)
  read is (step = CheckReset) and (index > 0)
  (write or read) and (remaining > 0)
    false then absent
    true then Some (token, key, controls, (0, message, reply, index), broken, remaining)

pub reset-request is fn (work : QueueCleanup) -> Optional ((Int, Int, Int, Int), (Int, Int, Int, Int, Int), (Int, Int, Int, Int), (Int, Int, Int, Int), Boolean, Int)
  absent : Optional ((Int, Int, Int, Int), (Int, Int, Int, Int, Int), (Int, Int, Int, Int), (Int, Int, Int, Int), Boolean, Int) is None
  work
    NoCleanup then absent
    Clean fields then reset-selection fields

reset-value is fn (
  (observed : ((Int, Int, Int, Int), (Int, Int, Int, Int, Int), (Int, Int, Int, Int), (Int, Int, Int, Int), Boolean, Int), value : Int), expected : ((Int, Int, Int, Int), (Int, Int, Int, Int, Int), (Int, Int, Int, Int), (Int, Int, Int, Int), Boolean, Int)
) -> Optional Int
  absent : Optional Int is None
  observed = expected
    false then absent
    true then Some value

reset-byte is fn (
  expected : ((Int, Int, Int, Int), (Int, Int, Int, Int, Int), (Int, Int, Int, Int), (Int, Int, Int, Int), Boolean, Int), receipt : Optional (((Int, Int, Int, Int), (Int, Int, Int, Int, Int), (Int, Int, Int, Int), (Int, Int, Int, Int), Boolean, Int), Int)
) -> Optional Int
  absent : Optional Int is None
  receipt
    None then absent
    Some data then reset-value (data, expected)

checked-reset is fn (
  work : QueueCleanup, receipt : Optional (((Int, Int, Int, Int), (Int, Int, Int, Int, Int), (Int, Int, Int, Int), (Int, Int, Int, Int), Boolean, Int), Int)
) -> Optional Int
  absent : Optional Int is None
  reset-request work
    None then absent
    Some expected then reset-byte (expected, receipt)

CleanupEvidence is Union
  ActionDone : Boolean
  ResetStatus : Optional Int
  RequestSettled : Boolean

ReleaseMode is Enum (WholeAction, IndividualSteps)

release-role is fn ((order : Order, mode : ReleaseMode), cursor : (Boolean, Int, Int, CleanupStep)) -> BlockPort
  mode
    IndividualSteps then HeldPort (order, Releasing (cursor, CheckOwner))
    WholeAction then HeldPort (order, Retiring cursor)

cleanup-action is fn ((broken : Boolean, remaining : Int, index : Int, step : CleanupStep), (order : Order, mode : ReleaseMode)) -> BlockPort
  step
    MaskSignals then HeldPort (order, Retiring (broken, remaining, 0, RequestReset))
    DrainAccess then HeldPort (order, Retiring (broken, remaining, index, SettleRequest))
    SettleRequest then release-role ((order, mode), (broken, remaining, index, ReleaseUsed))
    ReleaseUsed then release-role ((order, mode), (broken, remaining, index, ReleaseAvailable))
    ReleaseAvailable then release-role ((order, mode), (broken, remaining, index, ReleaseTable))
    ReleaseTable then release-role ((order, mode), (broken, remaining, index, ReleaseReply))
    ReleaseReply then release-role ((order, mode), (broken, remaining, index, ReleaseHeader))
    ReleaseHeader then StoppedPort
    otherwise HeldPort (order, CleanupFailed (broken, remaining, index, step))

reset-result is fn (
  (broken : Boolean, remaining : Int, index : Int, step : CleanupStep), (order : Order, value : Int)
) -> BlockPort
  busy is ((value > 0) and (value < 256)) and (remaining > 1)
  (step, value = 0, busy)
    = (RequestReset, true, false) then HeldPort (order, Retiring (broken, remaining, 1, CheckReset))
    = (CheckReset, true, false) then HeldPort (order, Retiring (broken, remaining - 1, index, DrainAccess))
    = (CheckReset, false, true) then HeldPort (order, Retiring (broken, remaining - 1, index + 1, CheckReset))
    otherwise HeldPort (order, CleanupFailed (broken, remaining, index, step))

cleanup-status is fn (
  (order : Order, cursor : (Boolean, Int, Int, CleanupStep)), status : Optional Int
) -> BlockPort
  status
    None then HeldPort (order, CleanupFailed cursor)
    Some value then reset-result (cursor, (order, value))

confirmed-cleanup is fn (
  (order : Order, cursor : (Boolean, Int, Int, CleanupStep)), success : Boolean
) -> BlockPort
  success
    false then HeldPort (order, CleanupFailed cursor)
    true then cleanup-action (cursor, (order, WholeAction))

settled-request is fn (
  (order : Order, success : Boolean), (broken : Boolean, remaining : Int, index : Int, step : CleanupStep)
) -> BlockPort
  cursor is (broken, remaining, index, step)
  success and (step = SettleRequest)
    true then cleanup-action (cursor, (order, IndividualSteps))
    false then HeldPort (order, CleanupFailed cursor)

apply-cleanup is fn (
  (order : Order, cursor : (Boolean, Int, Int, CleanupStep)), evidence : CleanupEvidence
) -> BlockPort
  evidence
    ActionDone success then confirmed-cleanup ((order, cursor), success)
    ResetStatus status then cleanup-status ((order, cursor), status)
    RequestSettled success then settled-request ((order, success), cursor)

match-cleanup is fn (
  (order : Order, cursor : (Boolean, Int, Int, CleanupStep)), (observed : QueueCleanup, evidence : CleanupEvidence)
) -> BlockPort
  observed = (cleanup-at (order, cursor))
    false then HeldPort (order, Retiring cursor)
    true then apply-cleanup ((order, cursor), evidence)

accept-cleanup is fn (
  (order : Order, progress : Progress), (observed : QueueCleanup, evidence : CleanupEvidence)
) -> BlockPort
  progress
    Retiring cursor then match-cleanup ((order, cursor), (observed, evidence))
    otherwise HeldPort (order, progress)

pub port-cleaned is fn (port : BlockPort, (observed : QueueCleanup, success : Boolean)) -> BlockPort
  port
    HeldPort data then accept-cleanup (data, (observed, ActionDone success))
    otherwise port

pub port-reset is fn (
  port : BlockPort, (observed : QueueCleanup, receipt : Optional (((Int, Int, Int, Int), (Int, Int, Int, Int, Int), (Int, Int, Int, Int), (Int, Int, Int, Int), Boolean, Int), Int))
) -> BlockPort
  port
    HeldPort data then accept-cleanup (data, (observed, ResetStatus (checked-reset (observed, receipt))))
    otherwise port

# TK-DEC-862. Use the existing release order. Within a role require
# the provider to account for CPU access, references and storage.
pub ReleaseWork is Union
  NoRelease
  ReleaseBuffer : (QueueCleanup, Int, ReleaseStep)

pub ReleaseReceipt is Enum (CpuOwned, DeviceOwned, CpuReturned, ReferencesRemoved, AllocationFreed, ReleaseRefused)

pub cpu-owned : ReleaseReceipt is CpuOwned
pub device-owned : ReleaseReceipt is DeviceOwned
pub cpu-returned : ReleaseReceipt is CpuReturned
pub references-removed : ReleaseReceipt is ReferencesRemoved
pub allocation-freed : ReleaseReceipt is AllocationFreed
pub release-refused : ReleaseReceipt is ReleaseRefused

# Use the exact labels that entered TrackReturn, even after withdrawal.
release-label is fn (
  (domain : Int, table : Int, available : Int, used : Int), (header : Int, reply : Int, role : CleanupStep)
) -> Int
  role
    ReleaseUsed then used
    ReleaseAvailable then available
    ReleaseTable then table
    ReleaseReply then reply
    ReleaseHeader then header
    otherwise 0

release-target is fn (
  (token : (Int, Int, Int, Int), key : (Int, Int, Int, Int, Int), controls : (Int, Int, Int, Int), header : Int, reply : Int,
    broken : Boolean, remaining : Int, index : Int, role : CleanupStep)
) -> ((Int, Int, Int), Int)
  (message-owner (token, buffer-domain controls), release-label (controls, (header, reply, role)))

allocation-key is fn (work : QueueCleanup) -> Optional ((Int, Int, Int), Int)
  absent : Optional ((Int, Int, Int), Int) is None
  work
    NoCleanup then absent
    Clean fields then Some (release-target fields)

allocation-label is fn ((owner : (Int, Int, Int), label : Int)) -> Int
  label

target-label is fn (work : QueueCleanup) -> Int
  allocation-key work
    None then 0
    Some key then allocation-label key

release-at is fn (order : Order, (cursor : (Boolean, Int, Int, CleanupStep), step : ReleaseStep)) -> ReleaseWork
  work is cleanup-at (order, cursor)
  label is target-label work
  label > 0
    false then NoRelease
    true then ReleaseBuffer (work, label, step)

selected-release is fn (
  (order : Order, state : ((Boolean, Int, Int, CleanupStep), ReleaseStep)), wanted : Boolean
) -> ReleaseWork
  wanted
    true then release-at (order, state)
    false then NoRelease

release-observation is fn ((order : Order, progress : Progress), failed : Boolean) -> ReleaseWork
  progress
    Releasing state then selected-release ((order, state), not failed)
    ReleaseFailed state then selected-release ((order, state), failed)
    otherwise NoRelease

pub port-release is fn (port : BlockPort) -> ReleaseWork
  port
    HeldPort data then release-observation (data, false)
    otherwise NoRelease

pub port-release-failure is fn (port : BlockPort) -> ReleaseWork
  port
    HeldPort data then release-observation (data, true)
    otherwise NoRelease

# Select once at settlement. Only this provider's final confirmation
# for a label can invoke the existing transition to the next role.
pub port-settled is fn (port : BlockPort, (observed : QueueCleanup, success : Boolean)) -> BlockPort
  port
    HeldPort data then accept-cleanup (data, (observed, RequestSettled success))
    otherwise port

# TK-DEC-863. Only the exact final confirmation retires a reservation.
# Derive its key from the held port before advancing to the next role.
keep-slot is fn (port : BlockPort) -> (BlockPort, Optional ((Int, Int, Int), Int))
  absent : Optional ((Int, Int, Int), Int) is None
  (port, absent)

advance-release is fn (
  (order : Order, cursor : (Boolean, Int, Int, CleanupStep), step : ReleaseStep), receipt : ReleaseReceipt
) -> (BlockPort, Optional ((Int, Int, Int), Int))
  (step, receipt)
    = (CheckOwner, CpuOwned) then keep-slot (HeldPort (order, Releasing (cursor, DetachReferences)))
    = (CheckOwner, DeviceOwned) then keep-slot (HeldPort (order, Releasing (cursor, ReturnToCpu)))
    = (ReturnToCpu, CpuReturned) then keep-slot (HeldPort (order, Releasing (cursor, DetachReferences)))
    = (DetachReferences, ReferencesRemoved) then keep-slot (HeldPort (order, Releasing (cursor, FreeAllocation)))
    = (FreeAllocation, AllocationFreed) then (cleanup-action (cursor, (order, IndividualSteps)), allocation-key (cleanup-at (order, cursor)))
    otherwise keep-slot (HeldPort (order, ReleaseFailed (cursor, step)))

match-release is fn (
  (order : Order, observed : ReleaseWork, receipt : ReleaseReceipt),
  (cursor : (Boolean, Int, Int, CleanupStep), step : ReleaseStep)
) -> (BlockPort, Optional ((Int, Int, Int), Int))
  (not (observed = NoRelease)) and (observed = (release-at (order, (cursor, step))))
    false then keep-slot (HeldPort (order, Releasing (cursor, step)))
    true then advance-release ((order, cursor, step), receipt)

accept-release is fn ((order : Order, progress : Progress), (observed : ReleaseWork, receipt : ReleaseReceipt)) -> (BlockPort, Optional ((Int, Int, Int), Int))
  progress
    Releasing state then match-release ((order, observed, receipt), state)
    otherwise keep-slot (HeldPort (order, progress))

pub release-return is fn (port : BlockPort, (observed : ReleaseWork, receipt : ReleaseReceipt)) -> (BlockPort, Optional ((Int, Int, Int), Int))
  port
    HeldPort data then accept-release (data, (observed, receipt))
    otherwise keep-slot port

released-port is fn ((port : BlockPort, confirmation : Optional ((Int, Int, Int), Int))) -> BlockPort
  port

pub port-released is fn (port : BlockPort, (observed : ReleaseWork, receipt : ReleaseReceipt)) -> BlockPort
  released-port (release-return (port, (observed, receipt)))

# TK-DEC-531. Keep the selection for the entire logical read.
# Only a finished reader can return the port after admission.
ReadRange is Union
  ChosenRange : ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int))
  OrderedRange : ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int))

pub ReaderResult is Union
  UnrelatedRead
  Receiving
  Received : List Int
  FailedRead
  UnsupportedTransfer
  InvalidTransfer
  CancelledRead

ReadProgress is Union
  DeclinedRead
  ActiveRead : (ReadRange, List Int)
  FinishedRead : (ReadRange, ReaderResult)

pub BlockReader is Union
  Reader : (BlockPort, ReadProgress)

decline is fn (port : BlockPort) -> BlockReader
  Reader (port, DeclinedRead)

finish-read is fn (port : BlockPort, (range : ReadRange, answer : ReaderResult)) -> BlockReader
  Reader (port, FinishedRead (range, answer))

reader-state is fn ((port : BlockPort, state : ReadProgress)) -> ReadProgress
  state

read-progress is fn (reader : BlockReader) -> ReadProgress
  reader
    Reader fields then reader-state fields

held-port is fn ((port : BlockPort, state : ReadProgress)) -> BlockPort
  port

reader-port is fn (reader : BlockReader) -> BlockPort
  reader
    Reader fields then held-port fields

selected is fn (range : ReadRange) -> Optional ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int))
  range
    ChosenRange fields then Some fields
    OrderedRange fields then Some fields

read-label is fn (
  (device : Int, lifetime : Int, base : Int, size : Int, unit : Int, maximum : Int),
  (ticket : Int, offset : Int, count : Int, space : Int)
) -> (Int, Int, Int)
  (device, lifetime, ticket)

label is fn (range : ReadRange) -> (Int, Int, Int)
  range
    ChosenRange fields then read-label fields
    OrderedRange fields then read-label fields

matches-region? is fn (
  (device : Int, lifetime : Int, sectors : Int, unit : Int, maximum : Int),
  (source : Int, epoch : Int, base : Int, size : Int, alignment : Int, limit : Int)
) -> Boolean
  same is (device = source) and (lifetime = epoch)
  geometry is (unit = alignment) and (maximum = limit)
  (same and geometry) and (drivers block-read block-range? (base, size, sectors * 512))

empty-read is fn (port : BlockPort, range : ReadRange) -> BlockReader
  window is drivers block-read selected-read (selected range)
  empty : List Int is Empty
  drivers block-read block-delivery (window, label range)
    None then decline port
    Some delivery then finish-read (port, (range, Received empty))

begin-read is fn (port : BlockPort, range : ReadRange) -> BlockReader
  first is drivers block-read block-piece (selected range, 0)
  reserved is reserve-read (port, drivers block-read block-request first)
  empty : List Int is Empty
  port-phase reserved
    Prepared then Reader (reserved, ActiveRead (range, empty))
    otherwise empty-read (port, range)

admitted-range is fn (
  binding : Optional (Int, Int, Int, Int), fields : ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int))
) -> ReadRange
  binding
    None then ChosenRange fields
    Some controls then OrderedRange fields

admit-range is fn (
  (session : (Int, Int, Int, Int, Int), budget : (Int, Int, Int, Int, Int), completed : Int, binding : Optional (Int, Int, Int, Int)),
  (region : (Int, Int, Int, Int, Int, Int), request : (Int, Int, Int, Int))
) -> BlockReader
  position is (session, budget, completed, binding)
  port is IdlePort (Position position)
  matches-region? (session, region)
    false then decline port
    true then begin-read (port, admitted-range (binding, (region, request)))

choose-read is fn (
  cursor : Cursor, selection : ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int))
) -> BlockReader
  cursor
    Position data then admit-range (data, selection)

start-reader is fn (
  port : BlockPort, selection : ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int))
) -> BlockReader
  port
    IdlePort cursor then choose-read (cursor, selection)
    otherwise decline port

pub selected-reader is fn (
  port : BlockPort, selection : Optional ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int))
) -> BlockReader
  selection
    None then decline port
    Some fields then start-reader (port, fields)

# TK-DEC-780. Set the policy at admission. A new prepared command
# on the same logical read must still use all completion steps.
ordered-range is fn (range : ReadRange) -> ReadRange
  range
    ChosenRange fields then OrderedRange fields
    otherwise range

require-collection is fn (port : BlockPort, (range : ReadRange, prefix : List Int)) -> BlockReader
  Reader (port, ActiveRead (ordered-range range, prefix))

pub ordered-reader is fn (
  port : BlockPort, selection : Optional ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int))
) -> BlockReader
  reader is selected-reader (port, selection)
  read-progress reader
    ActiveRead data then require-collection (reader-port reader, data)
    otherwise reader

pub installed-reader is fn (
  port : BlockPort,
  (installation : Optional ((Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int), (Int, Int, Int, Int)),
    selection : Optional ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int)))
) -> BlockReader
  on-installation? (port, installation)
    false then decline port
    true then ordered-reader (port, selection)

# A filesystem can select a relative range before its backing region
# is available. The same admission checks apply in either order.
pub region-reader is fn (
  port : BlockPort, (region : Optional (Int, Int, Int, Int, Int, Int), request : (Int, Int, Int, Int))
) -> BlockReader
  region
    None then decline port
    Some facts then start-reader (port, (facts, request))

pub refused-port is fn (reader : BlockReader) -> BlockPort
  read-progress reader
    DeclinedRead then reader-port reader
    otherwise NoPort

active-reader-port is fn ((port : BlockPort, state : ReadProgress)) -> BlockPort
  state
    ActiveRead data then port
    otherwise NoPort

active-port is fn (reader : BlockReader) -> BlockPort
  reader
    Reader fields then active-reader-port fields

pub reader-phase is fn (reader : BlockReader) -> PortPhase
  port-phase (active-port reader)

pub reader-frame is fn (reader : BlockReader) -> Optional ((Int, Int, Int, Int, Int), List Int, Int)
  port-frame (active-port reader)

pub reader-plan is fn (reader : BlockReader) -> Publication
  port-plan (active-port reader)

pub reader-buffers is fn (reader : BlockReader, domain : Int) -> BufferRequest
  port-buffers (active-port reader, domain)

pub reader-stores is fn (reader : BlockReader, supply : BufferSupply) -> List (Int, Int, Int, Int)
  port-stores (active-port reader, supply)

pub reader-binding is fn (reader : BlockReader, (supply : BufferSupply, index : Int)) -> DescriptorStores
  port-binding (active-port reader, (supply, index))

pub reader-available-stores is fn (reader : BlockReader, supply : BufferSupply) -> List (Int, Int, Int, Int)
  port-available-stores (active-port reader, supply)

pub reader-descriptor is fn (
  reader : BlockReader, selection : ((Int, Int, Int, Int), Int)
) -> DirectDescriptor
  port-descriptor (active-port reader, selection)

pub reader-publication is fn (
  reader : BlockReader, token : (Int, Int, Int, Int)
) -> Optional (Int, (Int, List Int, Int, List Int))
  port-publication (active-port reader, token)

owned-answer is fn (range : ReadRange, (answer : ReaderResult, current : (Int, Int, Int))) -> ReaderResult
  (label range) = current
    true then answer
    false then UnrelatedRead

pending-answer is fn ((range : ReadRange, prefix : List Int), current : (Int, Int, Int)) -> ReaderResult
  owned-answer (range, (Receiving, current))

finished-answer is fn (
  (range : ReadRange, answer : ReaderResult), current : (Int, Int, Int)
) -> ReaderResult
  owned-answer (range, (answer, current))

pub reader-result is fn (reader : BlockReader, current : (Int, Int, Int)) -> ReaderResult
  read-progress reader
    DeclinedRead then UnrelatedRead
    ActiveRead data then pending-answer (data, current)
    FinishedRead data then finished-answer (data, current)

return-port is fn (
  (range : ReadRange, answer : ReaderResult), (port : BlockPort, current : (Int, Int, Int))
) -> BlockPort
  (label range) = current
    true then port
    false then NoPort

pub reader-consumed is fn (reader : BlockReader, current : (Int, Int, Int)) -> BlockPort
  read-progress reader
    FinishedRead data then return-port (data, (reader-port reader, current))
    otherwise NoPort

# TK-DEC-532. The owner supplies observations. The driver selects
# each next window and consumes the matching reply exactly once.
pub ReaderEvent is Union
  PublishedRead : ((Int, Int, Int, Int), (Int, Int, Int), (Int, Int, Int))
  ObservedRead : ((Int, Int, Int, Int), Int, Optional (Int, Int, Int))
  ObservedFields : (((Int, Int, Int, Int), Int, List Int), Optional (Int, List Int))
  ReclaimedRead : ((Int, Int, Int, Int), List Int)

pub reader-posted is fn (
  receipt : ((Int, Int, Int, Int), (Int, Int, Int), (Int, Int, Int))
) -> ReaderEvent
  PublishedRead receipt

pub reader-used is fn (
  report : ((Int, Int, Int, Int), Int, Optional (Int, Int, Int))
) -> ReaderEvent
  ObservedRead report

# TK-DEC-766. Keep the two control observations on the current port.
pub reader-used-index is fn (
  reader : BlockReader, sample : ((Int, Int, Int, Int), Int, List Int)
) -> UsedStep
  port-used-index (active-port reader, sample)

pub reader-used-fields is fn (
  sample : ((Int, Int, Int, Int), Int, List Int), entry : Optional (Int, List Int)
) -> ReaderEvent
  ObservedFields (sample, entry)

pub reader-reclaimed is fn (receipt : ((Int, Int, Int, Int), List Int)) -> ReaderEvent
  ReclaimedRead receipt

observe-port is fn (port : BlockPort, event : ReaderEvent) -> BlockPort
  event
    PublishedRead receipt then port-posted (port, receipt)
    ObservedRead report then port-used (port, report)
    ObservedFields fields then port-used-fields (port, fields)
    ReclaimedRead receipt then port-reclaimed (port, receipt)

request-count is fn ((ticket : Int, offset : Int, count : Int, space : Int)) -> Int
  count

requested-size is fn (
  (region : (Int, Int, Int, Int, Int, Int), request : (Int, Int, Int, Int))
) -> Int
  request-count request

range-size is fn (range : ReadRange) -> Int
  range
    ChosenRange fields then requested-size fields
    OrderedRange fields then requested-size fields

more is fn ((port : BlockPort, range : ReadRange), gathered : List Int) -> BlockReader
  next is drivers block-read block-piece (selected range, entry-count gathered)
  reserved is reserve-read (port, drivers block-read block-request next)
  port-phase reserved
    Prepared then Reader (reserved, ActiveRead (range, gathered))
    otherwise finish-read (port, (range, InvalidTransfer))

received-piece is fn ((port : BlockPort, range : ReadRange), gathered : List Int) -> BlockReader
  (entry-count gathered) = (range-size range)
    true then finish-read (port, (range, Received gathered))
    false then more ((port, range), gathered)

accept-piece is fn (
  (order : Order, bytes : List Int), (range : ReadRange, prefix : List Int)
) -> BlockReader
  piece is drivers block-read block-piece (selected range, entry-count prefix)
  completed is drivers block-read block-complete (piece, read-result (order, bytes))
  free is release order
  drivers block-read block-result (completed, label range)
    ReadBytes part then received-piece ((free, range), prefix concat part)
    ReadIoError then finish-read (free, (range, FailedRead))
    UnsupportedRead then finish-read (free, (range, UnsupportedTransfer))
    otherwise finish-read (free, (range, InvalidTransfer))

waiting-read is fn (port : BlockPort, (range : ReadRange, prefix : List Int)) -> BlockReader
  port-phase port
    Broken then finish-read (port, (range, InvalidTransfer))
    otherwise Reader (port, ActiveRead (range, prefix))

# TK-DEC-775. Construction never delivers bytes. A broken submission
# ends the entire read even if an earlier transfer filled its prefix.
begin-range is fn ((port : BlockPort, supply : BufferSupply), (range : ReadRange, prefix : List Int)) -> BlockReader
  range
    OrderedRange fields then waiting-read (port-begin-ordered (port, supply), (range, prefix))
    ChosenRange fields then waiting-read (port-begin (port, supply), (range, prefix))

pub reader-begin is fn (reader : BlockReader, supply : BufferSupply) -> BlockReader
  read-progress reader
    ActiveRead data then begin-range ((reader-port reader, supply), data)
    otherwise reader

pub reader-work is fn (
  reader : BlockReader, installation : Optional ((Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int), (Int, Int, Int, Int))
) -> QueueWork
  port-work (active-port reader, installation)

pub reader-confirm is fn (
  reader : BlockReader,
  (installation : Optional ((Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int), (Int, Int, Int, Int)),
    observed : QueueWork, success : Boolean)
) -> BlockReader
  read-progress reader
    ActiveRead data then waiting-read (port-confirm (reader-port reader, (installation, observed, success)), data)
    otherwise reader

pub reader-notice is fn (
  reader : BlockReader, installation : Optional ((Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int), (Int, Int, Int, Int))
) -> QueueNotice
  port-notice (active-port reader, installation)

pub reader-resolve is fn (
  reader : BlockReader,
  (installation : Optional ((Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int), (Int, Int, Int, Int)),
    observed : QueueNotice, bytes : List Int, success : Boolean)
) -> BlockReader
  read-progress reader
    ActiveRead data then waiting-read (port-resolve (reader-port reader, (installation, observed, bytes, success)), data)
    otherwise reader

observed-port is fn (port : BlockPort, (range : ReadRange, prefix : List Int)) -> BlockReader
  reply-at port
    ReadyReply reply then accept-piece (reply, (range, prefix))
    NoReply then waiting-read (port, (range, prefix))

pub reader-collection is fn (
  reader : BlockReader, installation : Optional ((Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int), (Int, Int, Int, Int))
) -> QueueWork
  port-collection (active-port reader, installation)

pub reader-signalled is fn (
  reader : BlockReader,
  (installation : Optional ((Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int), (Int, Int, Int, Int)),
    observed : QueueWork, indications : Optional (Boolean, Boolean))
) -> BlockReader
  read-progress reader
    ActiveRead data then waiting-read (port-signalled (reader-port reader, (installation, observed, indications)), data)
    otherwise reader

pub reader-rechecked is fn (
  reader : BlockReader,
  (installation : Optional ((Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int), (Int, Int, Int, Int)),
    observed : QueueWork, receipt : Optional ((Int, Int, Int, Int), (Int, Int, Int, Int), (Int, Int, Int, Int), Boolean))
) -> BlockReader
  read-progress reader
    ActiveRead data then waiting-read (port-rechecked (reader-port reader, (installation, observed, receipt)), data)
    otherwise reader

pub reader-collected is fn (
  reader : BlockReader,
  (installation : Optional ((Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int), (Int, Int, Int, Int)),
    observed : QueueWork, bytes : List Int, success : Boolean)
) -> BlockReader
  read-progress reader
    ActiveRead data then observed-port (port-collected (reader-port reader, (installation, observed, bytes, success)), data)
    otherwise reader

aggregate-progress is fn ((range : ReadRange, prefix : List Int)) -> ReadProgress
  range
    ChosenRange fields then ActiveRead (range, prefix)
    OrderedRange fields then DeclinedRead

aggregate-read is fn (reader : BlockReader) -> ReadProgress
  read-progress reader
    ActiveRead data then aggregate-progress data
    otherwise DeclinedRead

pub reader-event is fn (reader : BlockReader, event : ReaderEvent) -> BlockReader
  aggregate-read reader
    ActiveRead data then observed-port (observe-port (reader-port reader, event), data)
    otherwise reader

# TK-DEC-538. Each receipt retains its own submission identity.
# Only a reclaimed port can have a reply. A malformed port ignores
# later observations, so the byte reader needs just the final state.
pub reader-transfer is fn (
  reader : BlockReader,
  (publication : ((Int, Int, Int, Int), (Int, Int, Int), (Int, Int, Int)),
   control : ((Int, Int, Int, Int), Int, Optional (Int, Int, Int)),
   buffer : ((Int, Int, Int, Int), List Int))
) -> BlockReader
  transfer-read (reader, (publication, ObservedRead control, buffer))

# TK-DEC-767. The control evidence may still be in the original
# ring representation. Only a control event belongs between these receipts.
pub reader-ring-transfer is fn (
  reader : BlockReader,
  (publication : ((Int, Int, Int, Int), (Int, Int, Int), (Int, Int, Int)),
   control : (((Int, Int, Int, Int), Int, List Int), Optional (Int, List Int)),
   buffer : ((Int, Int, Int, Int), List Int))
) -> BlockReader
  transfer-read (reader, (publication, ObservedFields control, buffer))

transfer-read is fn (
  reader : BlockReader,
  (publication : ((Int, Int, Int, Int), (Int, Int, Int), (Int, Int, Int)),
   control : ReaderEvent,
   buffer : ((Int, Int, Int, Int), List Int))
) -> BlockReader
  receipts is (publication, control, buffer)
  aggregate-read reader
    ActiveRead data then observed-port (transfer-events (reader-port reader, receipts), data)
    otherwise reader

transfer-events is fn (
  port : BlockPort,
  (publication : ((Int, Int, Int, Int), (Int, Int, Int), (Int, Int, Int)),
   control : ReaderEvent,
   buffer : ((Int, Int, Int, Int), List Int))
) -> BlockPort
  port-phase port
    Prepared then port-reclaimed (observe-port (port-posted (port, publication), control), buffer)
    otherwise port

delivered-bytes is fn (
  (region : (Int, Int, Int, Int, Int, Int), bytes : List Int),
  (ticket : Int, offset : Int, count : Int, space : Int)
) -> Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, List Int)
  Some (region, ticket, offset, count, bytes)

delivery is fn (
  (region : (Int, Int, Int, Int, Int, Int), request : (Int, Int, Int, Int)), bytes : List Int
) -> Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, List Int)
  delivered-bytes ((region, bytes), request)

deliver is fn (
  range : ReadRange, bytes : List Int
) -> Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, List Int)
  range
    ChosenRange fields then delivery (fields, bytes)
    OrderedRange fields then delivery (fields, bytes)

answer-delivery is fn (
  range : ReadRange, answer : ReaderResult
) -> Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, List Int)
  absent : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, List Int) is None
  answer
    Received bytes then deliver (range, bytes)
    otherwise absent

deliver-answer is fn (
  (range : ReadRange, answer : ReaderResult), current : (Int, Int, Int)
) -> Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, List Int)
  answer-delivery (range, owned-answer (range, (answer, current)))

pub reader-delivery is fn (
  reader : BlockReader, current : (Int, Int, Int)
) -> Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, List Int)
  absent : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, List Int) is None
  read-progress reader
    FinishedRead data then deliver-answer (data, current)
    otherwise absent

# TK-DEC-533. Cancellation belongs to the whole selected read.
# Return its draining port only after the owner accepts the failure.
cancel-matched is fn (
  (range : ReadRange, prefix : List Int), (port : BlockPort, matches : Boolean)
) -> BlockReader
  matches
    false then Reader (port, ActiveRead (range, prefix))
    true then finish-read (close-port port, (range, CancelledRead))

cancel-current is fn (
  (range : ReadRange, prefix : List Int), (port : BlockPort, current : (Int, Int, Int))
) -> BlockReader
  cancel-matched ((range, prefix), (port, (label range) = current))

pub reader-cancel is fn (reader : BlockReader, current : (Int, Int, Int)) -> BlockReader
  read-progress reader
    ActiveRead data then cancel-current (data, (reader-port reader, current))
    otherwise reader

# TK-DEC-536. A scheduler retains its selection through consumption.
# A ticket alone cannot distinguish two views of the same disk.
same-selection? is fn (
  (region : (Int, Int, Int, Int, Int, Int), request : (Int, Int, Int, Int)),
  (source : (Int, Int, Int, Int, Int, Int), observed : (Int, Int, Int, Int))
) -> Boolean
  (region = source) and (request = observed)

matches-selection? is fn (
  request : ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int)),
  selection : Optional ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int))
) -> Boolean
  selection
    None then false
    Some fields then same-selection? (request, fields)

selected-by? is fn (
  range : ReadRange, selection : Optional ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int))
) -> Boolean
  range
    ChosenRange fields then matches-selection? (fields, selection)
    OrderedRange fields then matches-selection? (fields, selection)

# TK-DEC-792. A scheduler retains the entire selection. Even the
# same ticket in another view cannot cancel the pending read.
withdraw-range is fn (
  (range : ReadRange, prefix : List Int),
  (port : BlockPort, selection : Optional ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int)))
) -> BlockReader
  cancel-matched ((range, prefix), (port, selected-by? (range, selection)))

pub reader-withdraw is fn (
  reader : BlockReader, selection : Optional ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int))
) -> BlockReader
  read-progress reader
    ActiveRead data then withdraw-range (data, (reader-port reader, selection))
    otherwise reader

# TK-DEC-836. After board withdrawal use the pair retained at admission.
pub installed-withdraw is fn (
  reader : BlockReader,
  (installation : Optional ((Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int), (Int, Int, Int, Int)),
    selection : Optional ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int)))
) -> BlockReader
  on-installation? (reader-port reader, installation)
    false then reader
    true then reader-withdraw (reader, selection)

empty-report is fn (
  waiting : Boolean
) -> Record (waiting : Boolean, delivered : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, List Int))
  absent : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, List Int) is None
  (waiting is waiting, delivered is absent)

active-selection? is fn (
  (range : ReadRange, prefix : List Int), selection : Optional ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int))
) -> Boolean
  selected-by? (range, selection)

# TK-DEC-837. A new observation can invalidate the read. Only the
# original owner may withdraw it. Never take a result during this check.
keep-state? is fn (
  (port : BlockPort, state : ReadProgress),
  (installation : Optional ((Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int), (Int, Int, Int, Int)),
    selection : Optional ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int)))
) -> Boolean
  state
    ActiveRead data then (active-selection? (data, selection)) and (on-installation? (port, installation))
    otherwise true

keep-reader? is fn (
  reader : BlockReader,
  current : (Optional ((Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int), (Int, Int, Int, Int)), Optional ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int)))
) -> Boolean
  reader
    Reader fields then keep-state? (fields, current)

pub installed-recheck is fn (
  (reader : BlockReader, retained : (Optional ((Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int), (Int, Int, Int, Int)), Optional ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int)))),
  current : (Optional ((Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int), (Int, Int, Int, Int)), Optional ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int)))
) -> BlockReader
  keep-reader? (reader, current)
    true then reader
    false then installed-withdraw (reader, retained)

pub reader-report is fn (
  reader : BlockReader, selection : Optional ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int))
) -> Record (waiting : Boolean, delivered : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, List Int))
  handoff-report (reader-handoff (reader, selection))

pub reader-acknowledged is fn (
  reader : BlockReader, selection : Optional ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int))
) -> BlockPort
  handoff-port (reader-handoff (reader, selection))

# Take only an actual cleanup obligation. A normal device reply,
# including an I/O error, stays on the ordinary handoff path.
take-cleanup is fn (port : BlockPort) -> BlockPort
  port-cleanup port
    NoCleanup then NoPort
    Clean fields then port

pub reader-retirement is fn (
  reader : BlockReader, (selection : Optional ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int)), polls : Int)
) -> BlockPort
  take-cleanup (port-retire (reader-acknowledged (reader, selection), polls))

pub installed-retirement is fn (
  (reader : BlockReader, polls : Int),
  (installation : Optional ((Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int), (Int, Int, Int, Int)),
    selection : Optional ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int)))
) -> BlockPort
  on-installation? (reader-port reader, installation)
    false then NoPort
    true then reader-retirement (reader, (selection, polls))

# TK-DEC-757. Collect the report and its port with one selection.
# A waiting owner keeps the reader until the next observation.
# TK-DEC-840. Retain the full range until release. A delivery
# omits the allowance and a terminal error has no delivery.
pub ReaderHandoff is Union
  NoReadHandoff
  WaitingHandoff
  CollectedRead : (ReadRange, ReaderResult, BlockPort)
  ConsumedRead : BlockPort

pending-handoff is fn (matches : Boolean) -> ReaderHandoff
  matches
    false then NoReadHandoff
    true then WaitingHandoff

finished-handoff is fn (
  (range : ReadRange, answer : ReaderResult),
  (port : BlockPort, selection : Optional ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int)))
) -> ReaderHandoff
  selected-by? (range, selection)
    false then NoReadHandoff
    true then CollectedRead (range, answer, port)

pub reader-handoff is fn (
  reader : BlockReader, selection : Optional ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int))
) -> ReaderHandoff
  read-progress reader
    DeclinedRead then NoReadHandoff
    ActiveRead data then pending-handoff (active-selection? (data, selection))
    FinishedRead data then finished-handoff (data, (reader-port reader, selection))

# Keep the reader with its owner on a mismatch. A broken port
# still needs its original drain operation even if the board changed.
pub installed-handoff is fn (
  reader : BlockReader,
  (installation : Optional ((Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int), (Int, Int, Int, Int)),
    selection : Optional ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int)))
) -> ReaderHandoff
  on-installation? (reader-port reader, installation)
    false then NoReadHandoff
    true then reader-handoff (reader, selection)

release-collected is fn (
  (range : ReadRange, answer : ReaderResult, port : BlockPort),
  (installation : Optional ((Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int), (Int, Int, Int, Int)),
    selection : Optional ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int)))
) -> ReaderHandoff
  on-installation? (port, installation)
    false then NoReadHandoff
    true then finished-handoff ((range, answer), (port, selection))

pub installed-release is fn (
  result : ReaderHandoff,
  (installation : Optional ((Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int), (Int, Int, Int, Int)),
    selection : Optional ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int)))
) -> ReaderHandoff
  result
    CollectedRead data then release-collected (data, (installation, selection))
    otherwise NoReadHandoff

pub handoff-terminal? is fn (result : ReaderHandoff) -> Boolean
  result
    CollectedRead data then true
    otherwise false

collected-report is fn (
  (range : ReadRange, answer : ReaderResult, port : BlockPort)
) -> Record (waiting : Boolean, delivered : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, List Int))
  (waiting is false, delivered is answer-delivery (range, answer))

pub handoff-report is fn (
  result : ReaderHandoff
) -> Record (waiting : Boolean, delivered : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, List Int))
  result
    NoReadHandoff then empty-report false
    WaitingHandoff then empty-report true
    CollectedRead data then collected-report data
    ConsumedRead port then empty-report false

collected-port is fn ((range : ReadRange, answer : ReaderResult, port : BlockPort)) -> BlockPort
  port

pub handoff-port is fn (result : ReaderHandoff) -> BlockPort
  result
    CollectedRead data then collected-port data
    ConsumedRead port then port
    otherwise NoPort

# TK-DEC-843. After applying a checked reply, carry the port forward
# without retaining its payload or a second releasable report.
pub handoff-consumed is fn (result : ReaderHandoff) -> ReaderHandoff
  result
    CollectedRead data then ConsumedRead (collected-port data)
    otherwise result

# TK-DEC-859. Keep the original admission with the ordered reader.
# The current pair is an observation, never a new admission.
pub ReadSession is Union
  InstalledRead : (BlockReader, Optional ((Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int), (Int, Int, Int, Int)), Optional ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int)))

pub read-session is fn (
  port : BlockPort, (installed : Optional ((Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int), (Int, Int, Int, Int)), selection : Optional ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int)))
) -> ReadSession
  reader is installed-reader (port, (installed, selection))
  InstalledRead (reader, installed, selection)

session-owner is fn (
  (reader : BlockReader, installed : Optional ((Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int), (Int, Int, Int, Int)), selection : Optional ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int)))
) -> BlockReader
  reader

pub session-refused is fn (session : ReadSession) -> BlockPort
  session
    InstalledRead fields then refused-port (session-owner fields)

private-handoff is fn (
  (reader : BlockReader, installed : Optional ((Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int), (Int, Int, Int, Int)), selection : Optional ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int)))
) -> ReaderHandoff
  installed-handoff (reader, (installed, selection))

pub session-handoff is fn (session : ReadSession) -> ReaderHandoff
  session
    InstalledRead fields then private-handoff fields

buffer-domain is fn ((domain : Int, table : Int, available : Int, used : Int)) -> Int
  domain

session-domain is fn (
  (device : (Int, Int, Int, Int, Int), budget : (Int, Int, Int, Int, Int), controls : (Int, Int, Int, Int))
) -> Int
  buffer-domain controls

session-buffers is fn (
  port : BlockPort, installed : Optional ((Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int), (Int, Int, Int, Int))
) -> BufferRequest
  installed
    None then NoBuffers
    Some fields then port-buffers (port, session-domain fields)

poll-installed is fn (
  (reader : BlockReader, installed : Optional ((Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int), (Int, Int, Int, Int)), selection : Optional ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int))),
  current : (Optional ((Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int), (Int, Int, Int, Int)), Optional ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int)))
) -> (ReadSession, BufferRequest, QueueWork, QueueNotice, QueueWork)
  checked is installed-recheck ((reader, (installed, selection)), current)
  next is InstalledRead (checked, installed, selection)
  # TK-DEC-859. Only one proposal can be current. Select it from
  # the rechecked reader and keep the successor in every outcome.
  port is active-port checked
  port-phase port
    Prepared then (next, session-buffers (port, installed), NoWork, NoNotice, NoWork)
    Building then (next, NoBuffers, port-work (port, installed), NoNotice, NoWork)
    Published then (next, NoBuffers, NoWork, port-notice (port, installed), NoWork)
    Notifying then (next, NoBuffers, NoWork, port-notice (port, installed), NoWork)
    Completing then (next, NoBuffers, NoWork, NoNotice, port-collection (port, installed))
    otherwise (next, NoBuffers, NoWork, NoNotice, NoWork)

pub session-poll is fn (
  session : ReadSession, current : (Optional ((Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int), (Int, Int, Int, Int)), Optional ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int)))
) -> (ReadSession, BufferRequest, QueueWork, QueueNotice, QueueWork)
  session
    InstalledRead fields then poll-installed (fields, current)

# No aggregate publication or completion receipts enter this path.
pub SessionReceipt is Union
  BufferReceipt : BufferSupply
  PublicationReceipt : (QueueWork, Boolean)
  NoticeReceipt : (QueueNotice, List Int, Boolean)
  CollectionReceipt : (QueueWork, List Int, Boolean)
  SignalReceipt : (QueueWork, Optional (Boolean, Boolean))
  ConfigurationReceipt : (QueueWork, Optional ((Int, Int, Int, Int), (Int, Int, Int, Int), (Int, Int, Int, Int), Boolean))

pub session-supply is fn (supply : BufferSupply) -> SessionReceipt
  BufferReceipt supply

pub session-publication is fn (work : QueueWork, success : Boolean) -> SessionReceipt
  PublicationReceipt (work, success)

pub session-notice is fn (report : (QueueNotice, List Int, Boolean)) -> SessionReceipt
  NoticeReceipt report

pub session-collection is fn (report : (QueueWork, List Int, Boolean)) -> SessionReceipt
  CollectionReceipt report

pub session-signal is fn (work : QueueWork, indications : Optional (Boolean, Boolean)) -> SessionReceipt
  SignalReceipt (work, indications)

pub session-configuration is fn (
  work : QueueWork, receipt : Optional ((Int, Int, Int, Int), (Int, Int, Int, Int), (Int, Int, Int, Int), Boolean)
) -> SessionReceipt
  ConfigurationReceipt (work, receipt)

session-published is fn (
  (reader : BlockReader, installed : Optional ((Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int), (Int, Int, Int, Int))),
  (work : QueueWork, success : Boolean)
) -> BlockReader
  reader-confirm (reader, (installed, work, success))

session-notified is fn (
  (reader : BlockReader, installed : Optional ((Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int), (Int, Int, Int, Int))),
  (notice : QueueNotice, bytes : List Int, success : Boolean)
) -> BlockReader
  reader-resolve (reader, (installed, notice, bytes, success))

session-collected is fn (
  (reader : BlockReader, installed : Optional ((Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int), (Int, Int, Int, Int))),
  (work : QueueWork, bytes : List Int, success : Boolean)
) -> BlockReader
  reader-collected (reader, (installed, work, bytes, success))

session-signalled is fn (
  (reader : BlockReader, installed : Optional ((Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int), (Int, Int, Int, Int))),
  (work : QueueWork, indications : Optional (Boolean, Boolean))
) -> BlockReader
  reader-signalled (reader, (installed, work, indications))

session-rechecked is fn (
  (reader : BlockReader, installed : Optional ((Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int), (Int, Int, Int, Int))),
  (work : QueueWork, receipt : Optional ((Int, Int, Int, Int), (Int, Int, Int, Int), (Int, Int, Int, Int), Boolean))
) -> BlockReader
  reader-rechecked (reader, (installed, work, receipt))

apply-session is fn (
  (reader : BlockReader, installed : Optional ((Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int), (Int, Int, Int, Int))),
  receipt : SessionReceipt
) -> BlockReader
  owner is (reader, installed)
  receipt
    BufferReceipt supply then reader-begin (reader, supply)
    PublicationReceipt fields then session-published (owner, fields)
    NoticeReceipt fields then session-notified (owner, fields)
    CollectionReceipt fields then session-collected (owner, fields)
    SignalReceipt fields then session-signalled (owner, fields)
    ConfigurationReceipt fields then session-rechecked (owner, fields)

return-installed is fn (
  (reader : BlockReader, installed : Optional ((Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int), (Int, Int, Int, Int)), selection : Optional ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int))),
  (receipt : SessionReceipt, current : (Optional ((Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int), (Int, Int, Int, Int)), Optional ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int))))
) -> ReadSession
  checked is installed-recheck ((reader, (installed, selection)), current)
  next is apply-session ((checked, installed), receipt)
  InstalledRead (next, installed, selection)

pub session-return is fn (
  (session : ReadSession, receipt : SessionReceipt),
  current : (Optional ((Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int), (Int, Int, Int, Int)), Optional ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int)))
) -> ReadSession
  session
    InstalledRead fields then return-installed (fields, (receipt, current))

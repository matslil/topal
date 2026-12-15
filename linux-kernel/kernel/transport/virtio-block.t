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
  Position : ((Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int), Int)

pub BlockPort is Union
  NoPort
  IdlePort : Cursor
  PreparedPort : (Cursor, BlockCommand)

pub PortPhase is Enum (Unavailable, Idle, Prepared)

pub port-phase is fn (port : BlockPort) -> PortPhase
  port
    NoPort then Unavailable
    IdlePort cursor then Idle
    PreparedPort order then Prepared

depth? is fn (size : Int) -> Boolean
  sizes is collect (4 iterate ({ n } n * 2) take-while ({ n } n <= 32768))
  sizes fold false { found, n } found or (n = size)

layout-fits? is fn (
  (device : Int, lifetime : Int, sectors : Int, unit : Int, maximum : Int),
  (revision : Int, size : Int, segment : Int, slots : Int, space : Int)
) -> Boolean
  current is (revision >= 0) and (revision < 256)
  bounds is (segment >= 20) and (segment < 4294967296)
  count is (slots > 0) and ((slots + 2) <= size)
  payload is (maximum <= (segment * slots)) and ((maximum + 1) <= space)
  disk is aligned? (sectors * 512, maximum, unit)
  (current and (depth? size)) and ((bounds and count) and (payload and disk))

fresh-port is fn (
  (session : (Int, Int, Int, Int, Int), budget : (Int, Int, Int, Int, Int))
) -> BlockPort
  (session? session) and (layout-fits? (session, budget))
    false then NoPort
    true then IdlePort (Position (session, budget, 0))

pub open-port is fn (
  layout : Optional ((Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int)), (available : Int, used : Int)
) -> BlockPort
  (available = 0) and (used = 0)
    false then NoPort
    true then initial-port layout

initial-port is fn (
  layout : Optional ((Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int))
) -> BlockPort
  layout
    None then NoPort
    Some fields then fresh-port fields

room is fn ((revision : Int, entries : Int, segment : Int, slots : Int, space : Int)) -> Int
  space

reserve is fn (cursor : Cursor, command : BlockCommand) -> BlockPort
  command
    NoCommand then IdlePort cursor
    otherwise PreparedPort (cursor, command)

prepare-read is fn (
  (session : (Int, Int, Int, Int, Int), budget : (Int, Int, Int, Int, Int), completed : Int),
  requested : Optional (Int, Int, Int, Int, Int)
) -> BlockPort
  cursor is Position (session, budget, completed)
  reserve (cursor, read-command ((session, room budget), requested))

queue-read is fn (cursor : Cursor, requested : Optional (Int, Int, Int, Int, Int)) -> BlockPort
  cursor
    Position data then prepare-read (data, requested)

pub reserve-read is fn (port : BlockPort, requested : Optional (Int, Int, Int, Int, Int)) -> BlockPort
  port
    IdlePort cursor then queue-read (cursor, requested)
    otherwise port

prepare-identity is fn (
  (session : (Int, Int, Int, Int, Int), budget : (Int, Int, Int, Int, Int), completed : Int), ticket : Int
) -> BlockPort
  cursor is Position (session, budget, completed)
  reserve (cursor, identity-command (session, (ticket, room budget)))

queue-identity is fn (cursor : Cursor, ticket : Int) -> BlockPort
  cursor
    Position data then prepare-identity (data, ticket)

pub reserve-identity is fn (port : BlockPort, ticket : Int) -> BlockPort
  port
    IdlePort cursor then queue-identity (cursor, ticket)
    otherwise port

retained is fn ((cursor : Cursor, command : BlockCommand)) -> BlockCommand
  command

pub port-frame is fn (port : BlockPort) -> Optional ((Int, Int, Int, Int, Int), List Int, Int)
  absent : Optional ((Int, Int, Int, Int, Int), List Int, Int) is None
  port
    PreparedPort order then command-frame (retained order)
    otherwise absent

pub port-identity-buffer is fn (port : BlockPort) -> Optional List Int
  absent : Optional List Int is None
  port
    PreparedPort order then identity-buffer (retained order)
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

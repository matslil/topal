use language (version is v0.1)
use library board (version is v0.1)
use library checksums (version is v0.1)
use library drivers (version is v0.1)
use library filesystems (version is v0.1)
use library startup (version is v0.1)
use library transport (version is v0.1)
use library vfs (version is v0.1)

# TK-EXT4-ROOT-SESSION-001, TK-DEC-861. One invented block group,
# one regular file. Build the fields independently of the decoders.
ascii is fn (text : String) -> List Int
  empty : List Int is Empty
  (unicode-scalar-characters text) fold empty { bytes, c } bytes append (unicode-scalar-value c)

high is fn ((quotient : Int, remainder : Int)) -> Int
  quotient

short is fn (value : Int) -> List Int
  empty : List Int is Empty
  empty append (value % 256) append (high (value /% 256))

word is fn (value : Int) -> List Int
  (short (value % 65536)) concat (short (high (value /% 65536)))

fill is fn (value : Int) -> List Int
  empty : List Int is Empty
  times is collect (0 iterate ({ i } i + 1) take-while ({ i } i < 10))
  times fold (empty append value) { bytes, i } bytes concat bytes

place is fn (bytes : List Int, (at : Int, field : List Int)) -> List Int
  before is bytes select-index (0 .. at)
  after is bytes select-index ((at + (entry-count field)) .. (entry-count bytes))
  (before concat field) concat after

fields is fn (bytes : List Int, rows : List (Int, Int)) -> List Int
  rows fold bytes { data, (at, value) } place (data, (at, short value))

empty : List (Int, Int) is Empty
none : List Int is Empty

# TK-DEC-739/740. Feed one function's configuration words in walk order.
# Gateway, notification, block, interrupt and common regions share BAR 4.
pci-owner is (7, 3, 0, 0, 3, 0)
config-head is empty append (0, 272767732) append (4, 1048576) append (12, 8388608) append (52, 152)
gateway is config-head append (152, 99345) append (132, 85225481)
notification is gateway append (112, 34889737) append (116, 4) append (120, 12288) append (124, 4096) append (128, 4)
block-region is notification append (96, 68177929) append (100, 4) append (104, 8192) append (108, 4096)
interrupt is block-region append (80, 51396617) append (84, 4) append (88, 4096) append (92, 4096)
regions is interrupt append (64, 17825801) append (68, 4) append (72, 0) append (76, 4096)
walk is transport virtio-pci block-start pci-owner
walked is regions fold walk { state, (at, value) } transport virtio-pci pci-receive (state, (pci-owner, at, value))
pci-layout is transport virtio-pci block-layout (walked, (pci-owner, empty append (4, 16384)))
controller is transport virtio-pci block-controller (pci-layout, pci-owner)
queue is transport virtio-pci block-queue-source (pci-layout, (pci-owner, 1, 0, 1023, 256, 0))
site is transport virtio-pci running-site (pci-layout, pci-owner)
stale-site is transport virtio-pci running-site (pci-layout, (7, 4, 0, 0, 3, 0))

# TK-DEC-798/801. Invent the observations independently of the selected
# fields. The common byte at 20 and the device word at 20 are distinct.
source is (7, 3, 0, 0, 3, 0, 4096)
common : Function is { (step, delta, width, write, value) } (source, step, (132, 4, 0, 4096, delta, width), write, value)
device : Function is { (step, delta, value) } (source, step, (132, 4, 8192, 4096, delta, 4), false, value)
reports : List ((Int, Int, Int, Int, Int, Int, Int), Int, (Int, Int, Int, Int, Int, Int), Boolean, Int) is Empty
ack is reports append (common (1, 20, 1, false, 0)) append (common (2, 20, 1, true, 1)) append (common (3, 20, 1, false, 1))
driver is ack append (common (4, 20, 1, true, 3)) append (common (5, 20, 1, false, 3))
low is driver append (common (6, 0, 4, true, 0)) append (common (7, 4, 4, false, 4164))
offered is low append (common (8, 0, 4, true, 1)) append (common (9, 4, 4, false, 5))
choose is offered append (common (10, 8, 4, true, 0)) append (common (11, 12, 4, true, 68))
chosen is choose append (common (12, 8, 4, true, 1)) append (common (13, 12, 4, true, 1))
features is chosen append (common (14, 20, 1, true, 11)) append (common (15, 20, 1, false, 11))
negotiate : Function is { rows } board q35-storage storage-negotiation (false, transport virtio-pci feature-sample (pci-layout, (pci-owner, rows)))
features-ok is negotiate features
generation is reports append (common (16, 20, 1, false, 11)) append (common (17, 21, 1, false, 42))
select-queue is generation append (common (18, 18, 2, false, 1)) append (common (19, 22, 2, true, 0))
entries is select-queue append (common (20, 22, 2, false, 0)) append (common (21, 24, 2, false, 256))
disabled is entries append (common (22, 28, 2, false, 0)) append (common (23, 30, 2, false, 1023))
capacity is disabled append (device (24, 0, 25165824)) append (device (25, 4, 0))
geometry-read is capacity append (device (26, 12, 254)) append (device (27, 20, 512))
at-generation : Function is { revision } geometry-read append (common (28, 21, 1, false, revision))
inspect : Function is { rows } board q35-storage storage-survey (features-ok, rows)
survey is inspect ((at-generation 42) append (common (29, 20, 1, false, 11)))

# TK-DEC-809/810. A prepared buffer becomes part of the confirmed
# prefix only when the owner returns its exact reference.
resources is (4096, 513, 9)
domain is (7, 3, 42, 0, 256, 9)
table is ((domain, 1, 4096, 16), 31)
available is ((domain, 2, 518, 2), 32)
used is ((domain, 3, 2054, 4), 33)
acquire-parts is board q35-storage storage-publication
prepare-part is board q35-storage publication-prepared
record-reference is board q35-storage publication-received
reference-for : Function is { (kind, label, offset) } Some (source, (domain, kind, label, 0), (132, 4, 0, 4096, offset, 8))
initial-parts is acquire-parts (survey, resources)
prepared-table is prepare-part (initial-parts, (table, true, true))
one-part is record-reference (prepared-table, (reference-for (1, 31, 32), true))
prepared-ring is prepare-part (one-part, (available, true, true))
two-parts is record-reference (prepared-ring, (reference-for (2, 32, 40), true))
prepared-used is prepare-part (two-parts, (used, true, true))
used-reference is reference-for (3, 33, 48)
published-parts is record-reference (prepared-used, (used-reference, true))
misplaced is record-reference (prepared-used, (reference-for (3, 33, 40), true))
late-reference is record-reference (misplaced, (used-reference, true))

# TK-DEC-805. Bind every activation observation to the original
# limits and labels, including the last status read.
activate is board q35-storage published-activation
observe is board q35-storage activation-received
result is board q35-storage activated-storage
binding is (42, 4096, 513, (9, 31, 32, 33))
enabling is activate published-parts
check-owner is reports append (common (31, 20, 1, false, 11)) append (common (32, 21, 1, false, 42))
check-size is check-owner append (common (33, 22, 2, false, 0)) append (common (34, 24, 2, false, 256))
enable is check-size append (common (35, 28, 2, false, 0)) append (common (36, 28, 2, true, 1))
enabled is enable append (common (37, 28, 2, false, 1)) append (common (38, 22, 2, false, 0))
stable is enabled append (common (39, 24, 2, false, 256)) append (common (40, 21, 1, false, 42))
start-driver is stable append (common (41, 20, 1, false, 11)) append (common (42, 20, 1, true, 15))
started-driver is start-driver append (common (43, 20, 1, false, 15)) append (common (44, 22, 2, false, 0))
active is started-driver append (common (45, 24, 2, false, 256)) append (common (46, 28, 2, false, 1))
almost is active append (common (47, 21, 1, false, 42))
pending-status is almost fold enabling { state, row } observe (state, (binding, row))
final-status is common (48, 20, 1, false, 15)
present is result (observe (pending-status, (binding, final-status)))
gone is result (observe (pending-status, ((42, 4096, 513, (9, 31, 32, 34)), final-status)))
# One identity command, 34 GPT sectors and 13 tickets for ext4.
reservation is board q35-storage reserve-startup (present, ((7, 3, 1, 51), 128, 13, 4096))
remaining is board q35-storage storage-remaining reservation
overlap is drivers block-tickets reserve-on-device (remaining, Some (7, 3, 45, 50, 51))
installed is board q35-storage storage-installation
inquiry is board q35-storage storage-inquiry reservation
hardware is installed (reservation, present)

# TK-DEC-777/782. These reports come from the provider side of the
# comparison. Construct their keys independently of the polled work.
authority is (reservation, present)
line is transport virtio-pci block-interrupt (pci-layout, Some (pci-owner, false, 1023))
notice-key is transport virtio-block notice-request
signal-key is transport virtio-block signal-request
recheck is transport virtio-block recheck-request
transaction is board q35-storage storage-notification
confirm-write is board q35-storage storage-notified?
select-byte is board q35-storage storage-interrupt
indications is board q35-storage storage-indications
select-reads is board q35-storage storage-reads
confirm-reads is board q35-storage storage-rechecked
write-report : Function is { i } Some ((7, 3, 42, i), 9, source, (132, 4, 12288, 4096, 4092, 2), 0)
notified? : Function is { owner, notice, i } confirm-write (owner, (notice-key notice, write-report i))
controls is (9, 31, 32, 33)
binding-at : Function is { i, action } (0, 32 + (2 * i), 33 + (2 * i), action)
signal-report : Function is { i, action } ((7, 3, 42, i), controls, binding-at (i, action), source, (132, 4, 4096, 4096, 0, 1))
sample-byte : Function is { owner, work, (i, action, value) } indications (owner, (signal-key work, line, signal-report (i, action), none append value))

# TK-DEC-788. A running sample starts with status 15 and the enabled
# queue. It contains neither the startup selector write nor another
# read of the interrupt byte. Supply the closing generation separately.
common-value : Function is { at, width, value } (132, 4, 0, 4096, at, width, value)
device-value : Function is { at, value } (132, 4, 8192, 4096, at, 4, value)
no-reads : List (Int, Int, Int, Int, Int, Int, Int) is Empty
ready-byte is common-value (20, 1, 15)
revision is no-reads append ready-byte append (common-value (21, 1, 42))
selected-queue is revision append (common-value (18, 2, 1)) append (common-value (22, 2, 0))
running is selected-queue append (common-value (24, 2, 256)) append (common-value (28, 2, 1))
current-queue is running append (common-value (30, 2, 1023))
extent is current-queue append (device-value (0, 25165824)) append (device-value (4, 0))
current-disk is extent append (device-value (12, 254)) append (device-value (20, 512))
snapshot : Function is { closing } current-disk append (common-value (21, 1, closing)) append ready-byte
observed-key : Function is { i, action, pending } ((7, 3, 42, i), controls, binding-at (i, action), pending)
sample-fields : Function is { owner, work, (i, action, pending, closing) } confirm-reads (owner, (recheck work, site, (observed-key (i, action, pending), source, snapshot closing)))

# TK-DEC-859/860. Poll and accept each observation separately.
# Each poll returns the session that must consume the receipt.
QueueObservation is Union
  Supply : Int
  Publish
  Notice : Int
  Notify : Int
  Signal : (Int, Int, Int)
  Configuration : (Int, Int, Boolean, Int)
  Collect : List Int

# Project the single poll result. Keep the queue's returned state
# even when there is no proposal for the requested observation.
installation : Function is { (hardware, selection) } hardware
next : Function is { (state, buffers, publish, notice, collect) } state
need : Function is { (state, buffers, publish, notice, collect) } buffers
work : Function is { (state, buffers, publish, notice, collect) } publish
flags : Function is { (state, buffers, publish, notice, collect) } notice
reply : Function is { (state, buffers, publish, notice, collect) } collect
access is startup volume-read access
submit is startup volume-read accept
poll is transport virtio-block session-poll
provide is transport virtio-block buffer-supply
supplied is transport virtio-block session-supply
published-field is transport virtio-block session-publication
suppression is transport virtio-block session-notice
signalled is transport virtio-block session-signal
checked is transport virtio-block session-configuration
collected is transport virtio-block session-collection

selected : Function is { (hardware, request) } request
call-of : Function is { (pending, session) } pending
owner-of : Function is { (pending, session) } session
open is transport virtio-block read-session
hold is transport virtio-block session-handoff
complete is startup volume-read complete
port is transport virtio-block handoff-port
phase is transport virtio-block port-phase
terminal is transport virtio-block handoff-terminal?
drain is transport virtio-block port-drain
answer is transport virtio-block handoff-report

# A client pairs the current grant calculation with its receipt handler.
# Root and lookup retain their metadata cursor until a checked handoff.
# File delivery must also retain its successor on every receipt.
receive is transport virtio-block session-return
table-access is board q35-storage discovery-access
receive-page : Function is { (state, session, receipt), current } (state, receive ((session, receipt), table-access (state, current)))
for-device : Function is { (state, storage) } (reservation, storage)
for-mount : Function is { (volume, storage, mount) } (reservation, storage)
discovery is (check is table-access, commit is receive-page, owner is for-device)
prepare-access is startup root preparation-access
receive-root : Function is { (state, session, receipt), current } (state, receive ((session, receipt), prepare-access (state, current)))
lookup-access : Function is { issue, (volume, storage, mount) } startup root lookup-access ((volume, storage), (issue, mount))
receive-lookup : Function is { (issue, session, receipt), current } (issue, receive ((session, receipt), lookup-access (issue, current)))
preparation is (check is prepare-access, commit is receive-root, owner is for-device)
search is (check is lookup-access, commit is receive-lookup, owner is for-mount)
delivery-client is (check is access, commit is submit, owner is for-mount)

advance-queue is fn (
  (pending : (Pending : Type), session : (Session : Type)),
  (client : Record (check : Function, commit : Function, owner : Function), current : (Board : Type), at-return : Board, observation : QueueObservation)
) -> (Pending, Session)
  admitted is (client check) (pending, current)
  send is client commit
  turn is poll (session, admitted)
  state is next turn
  observation
    Supply label then send ((pending, state, supplied (provide (installation admitted, (need turn, label, label + 1)))), at-return)
    Publish then send ((pending, state, published-field (work turn, true)), at-return)
    Notice value then send ((pending, state, suppression (flags turn, short value, true)), at-return)
    Notify i then send ((pending, state, suppression (flags turn, none, notified? ((client owner) at-return, flags turn, i))), at-return)
    Signal sample then send ((pending, state, signalled (reply turn, sample-byte ((client owner) at-return, reply turn, sample))), at-return)
    Configuration data then send ((pending, state, checked (reply turn, sample-fields ((client owner) at-return, reply turn, data))), at-return)
    Collect bytes then send ((pending, state, collected (reply turn, bytes, true)), at-return)

# These inputs describe a single outstanding chain with head zero.
# Each sector has its own token, buffer pair and used index.
publish-chain is fn (initial : (State : Type), (step : Function, index : Int)) -> State
  start is step (initial, Supply (32 + (2 * index)))
  fields is collect (0 iterate ({ i } i + 1) take-while ({ i } i < 24))
  fields fold start { owner, i } step (owner, Publish)

# Exercise the queue write for identity and the final data sector.
# The other submissions observe suppression and skip that write.
notify-chain is fn (published : (State : Type), (step : Function, index : Int)) -> State
  (index = 1) or (index = 50)
    false then step (published, Notice 1)
    true then step (step (published, Notice 0), Notify index)

transfer-events is fn (
  initial : (State : Type), (step : Function, index : Int, bytes : List Int)
) -> State
  published is publish-chain (initial, (step, index))
  posted is notify-chain (published, (step, index))
  empty : List QueueObservation is Empty
  notified is empty append (Signal (index, 0, 3)) append (Configuration (index, 1, true, 42))
  # Control, used index, head, written count including status.
  used is notified append (Collect none) append (Collect (short index)) append (Collect (word 0)) append (Collect (word ((entry-count bytes) + 1)))
  # Table, available ring, header, reply, rearm and copied data.
  returned is used append (Collect none) append (Collect none) append (Collect none)
  events is returned append (Collect none) append (Collect none) append (Collect (bytes append 0))
  events fold posted { owner, event } step (owner, event)

sector is fn (
  (pending : (Pending : Type), session : (Session : Type)),
  (client : Record (check : Function, commit : Function, owner : Function), current : (Board : Type), index : Int, bytes : List Int)
) -> (Pending, Session)
  update : Function is { pair, event } advance-queue (pair, (client, current, current, event))
  transfer-events ((pending, session), (update, index, bytes))

# A 1 KiB block, 64 inodes, 57 actual blocks after the boot block.
# Store the independently computed CRC-32C values with each structure.
zeros is fill 0
uuid is ascii "Topal ext4 test!"
counts is empty append (0, 64) append (4, 58) append (20, 1)
geometry is counts append (32, 64) append (36, 64) append (40, 64)
clean is geometry append (56, 61267) append (58, 1) append (76, 1)
layout is clean append (84, 11) append (88, 256) append (96, 66) append (100, 1024) append (373, 1)
primary is place (fields (zeros, layout), (104, uuid))
header is place (primary, (1020, word 1133523012))

# Set blocks 1..4, 8..23, 25, 26 and all padding from 58.
# Reserve inodes 1..10 and allocate inode 13.
used-blocks is none append 143 append 255 append 127 append 3 append 0 append 0 append 0 append 254
bitmap is used-blocks concat ((fill 255) select-index (8 .. 1024))
allocated is (short 5119) concat (zeros select-index (0 .. 6))
locations is empty append (0, 3) append (4, 4) append (8, 8) append (18, 4)
checks is locations append (24, 59745) append (26, 1411) append (30, 2289)
descriptor is fields (zeros select-index (0 .. 32), checks)

# The extent header has one initialized block, four slots and depth zero.
inode is fn (
  (mode : Int, length : Int, links : Int, block : Int),
  (generation : Int, lower : Int, upper : Int)
) -> List Int
  empty : List (Int, Int) is Empty
  basic is empty append (0, mode) append (4, length) append (26, links) append (28, 2) append (34, 8)
  extent is basic append (40, 62218) append (42, 1) append (44, 4) append (56, 1) append (60, block)
  all is extent append (100, generation) append (124, lower) append (128, 32) append (130, upper)
  fields ((fill 0) select-index (0 .. 256), all)

root-inode : List Int is inode ((16877, 1024, 2, 25), (8, 9500, 14125))
member : List Int is inode ((33188, 3, 1, 26), (9, 14269, 64497))
name is ascii "q35"
dot is empty append (0, 2) append (4, 12) append (6, 513)
parent is dot append (12, 2) append (16, 12) append (18, 514)
regular is parent append (24, 13) append (28, 988) append (30, 259)
tail is regular append (1016, 12) append (1018, 56832)
dots is place (place (fields (zeros, tail), (8, ascii ".")), (20, ascii ".."))
directory is place (place (dots, (32, name)), (1020, word 1309391561))
contents is place (zeros, (0, ascii "Q35!"))

take-port is transport virtio-block handoff-consumed
successor-of : Function is { (state, held) } port (take-port held)
begin : Function is { channel, admitted } poll (open (channel, admitted), admitted)

# Identification uses a 20-byte serial field instead of a block range.
# Use the same ordered events with the port's identity operations.
buffers-for is transport virtio-block port-buffers
id-begin is transport virtio-block port-begin-ordered
id-store is transport virtio-block port-work
id-confirm is transport virtio-block port-confirm
id-notice is transport virtio-block port-notice
id-resolve is transport virtio-block port-resolve
id-work is transport virtio-block port-collection
id-signal is transport virtio-block port-signalled
id-check is transport virtio-block port-rechecked
id-reply is transport virtio-block port-collected
identify is fn (
  channel : (Port : Type), (active : (Installation : Type), observation : QueueObservation)
) -> Port
  observation
    Supply label then id-begin (channel, provide (active, (buffers-for (channel, 9), label, label + 1)))
    Publish then id-confirm (channel, (active, id-store (channel, active), true))
    Notice value then id-resolve (channel, (active, id-notice (channel, active), short value, true))
    Notify i then id-resolve (channel, (active, id-notice (channel, active), none, notified? (authority, id-notice (channel, active), i)))
    Signal sample then id-signal (channel, (active, id-work (channel, active), sample-byte (authority, id-work (channel, active), sample)))
    Configuration data then id-check (channel, (active, id-work (channel, active), sample-fields (authority, id-work (channel, active), data)))
    Collect bytes then id-reply (channel, (active, id-work (channel, active), bytes, true))

# Only a checked report can move the GPT cursor. Confirm the full disk,
# ticket and byte range independently at every page, even blank ones.
finish-table is startup root complete-discovery
page is fn (
  (attempt : (Attempt : Type), channel : (Port : Type), verified : Boolean),
  (scan : (Scan : Type), storage : (Storage : Type), index : Int, bytes : List Int)
) -> (Attempt, Port, Boolean)
  board-state is (scan, storage)
  turn is begin (channel, table-access (attempt, board-state))
  transfer is sector ((attempt, next turn), (discovery, board-state, index, bytes))
  result is finish-table (hold (owner-of transfer), (scan, storage, call-of transfer))
  source is (7, 3, 0, 12884901888, 512, 512)
  expected is Some (source, index, (index - 2) * 512, 512, bytes)
  report is answer (owner-of result)
  exact is (not (report waiting)) and ((report delivered) = expected)
  (call-of result, successor-of result, verified and exact)

cursor : Function is { (attempt, port, verified) } attempt
after-table : Function is { (attempt, port, verified) } port
pages-match : Function is { (attempt, port, verified) } verified
table-phase is drivers gpt discovery-phase
handoff is drivers gpt discovery-handoff
origin is board q35-storage scan-source

# A protective MBR, 92-byte primary header and 128 entries. Partition
# one occupies 2048..6143. Slot 128 occupies 8192..9215, inclusive.
blank is zeros select-index (0 .. 512)
protective is place (place (blank, (450, short 238)), (454, (word 1) concat (word 25165823)))
mbr is place (protective, (510, short 43605))
primary-layout is empty append (12, 92) append (24, 1) append (40, 256) append (56, 3) append (72, 2) append (80, 128) append (84, 128)
magic is place (blank, (0, (ascii "EFI PART") concat (word 65536)))
bounds is place (place (fields (magic, primary-layout), (32, word 25165823)), (48, word 25165566))
gpt-header is place (place (bounds, (88, word 2838839569)), (16, word 556258383))
first-page is fields (blank, empty append (0, 1) append (16, 21) append (32, 2048) append (40, 6143))
last-page is fields (blank, empty append (384, 1) append (400, 22) append (416, 8192) append (424, 9215))

initial-port is transport virtio-block open-installed-port (hardware, (0, 0))
order is transport virtio-block selected-identity (initial-port, inquiry)
tag is (7, 3, 42, 1)
serial is (ascii "topal-root") concat (zeros select-index (0 .. 10))
identity-step : Function is { channel, event } identify (channel, (installed (reservation, present), event))
id-complete is transfer-events (order, (identity-step, 1, serial))
confirm-id is transport virtio-block installed-inquiry-return
observe-id is transport virtio-block inquiry-observation
port-of-id is transport virtio-block inquiry-port
identified is confirm-id (id-complete, (installed (reservation, present), inquiry, tag))
identity is observe-id identified
scan is board q35-storage begin-scan ((reservation, present), identity)
funding is board q35-storage current-table (scan, present)
attempt is drivers gpt selected-discovery funding
start-table is (attempt, port-of-id identified, true)
protected is page (start-table, (scan, present, 2, mbr))
described is page (protected, (scan, present, 3, gpt-header))
started is page (described, (scan, present, 4, first-page))
middle is collect (5 iterate ({ i } i + 1) take-while ({ i } i < 35))
before-last is middle fold started { previous, i } page (previous, (scan, present, i, blank))
scanned is page (before-last, (scan, present, 35, last-page))
observed is handoff (cursor scanned, origin (scan, present))
volume is board q35-storage scan-volume ((scan, present), observed)
assignment is board q35-storage current-volume (volume, present)
mount is (3, assignment)
now is (volume, present, 3)
lost is (volume, gone, 3)

# Expected slices for comparison only. Distinct surrounding bytes check
# both the offset and length of reads smaller than a device sector.
record is fn ((ticket : Int, at : Int, size : Int, data : List Int)) -> Record (waiting : Boolean, delivered : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, List Int))
  facts is (7, 3, 1048576, 2097152, 512, 512)
  (waiting is false, delivered is Some (facts, ticket, at, size, data))

# Four preparation requests follow the last GPT entry page.
base is (volume, present)
finish-root is startup root complete-preparation
accept-root : Function is { (state, session) } finish-root (hold session, (volume, present, state))
padding is (fill 171) select-index (0 .. 512)
descriptor-sector is place (padding, (0, descriptor))
allocation-sector is place (padding, (0, allocated))
root-sector is place (padding, (256, root-inode))
member-sector is place (padding, (0, member))

preparing is filesystems ext4 prepare-selected-root assignment
initial-access is prepare-access (preparing, base)
primary-first is begin (after-table scanned, initial-access)
primary-half is sector ((preparing, next primary-first), (preparation, base, 36, header select-index (0 .. 512)))
primary-second is poll (owner-of primary-half, prepare-access (call-of primary-half, base))
primary-ready is (call-of primary-half, next primary-second)
primary-full is sector (primary-ready, (preparation, base, 37, header select-index (512 .. 1024)))
primary-done is accept-root primary-full
super is call-of primary-done

group-turn is begin (successor-of primary-done, prepare-access (super, base))
group-done is accept-root (sector ((super, next group-turn), (preparation, base, 38, descriptor-sector)))
group is call-of group-done
bits-turn is begin (successor-of group-done, prepare-access (group, base))
bits-done is accept-root (sector ((group, next bits-turn), (preparation, base, 39, allocation-sector)))
bits is call-of bits-done
root-turn is begin (successor-of bits-done, prepare-access (bits, base))
root-done is accept-root (sector ((bits, next root-turn), (preparation, base, 40, root-sector)))
prepared is call-of root-done
current-assignment is board q35-storage current-volume base
retained is filesystems ext4 root-session ((prepared, current-assignment), 3)
grant is filesystems ext4 root-session-grant

# Open fd 4, using the proposed description in both grants.
profile is vfs descriptor-arguments descriptor-inheritance ()
codes is vfs descriptor-arguments descriptor-results ()
limit is codes limit
original is vfs descriptors slots-empty limit
streams is empty append (1, 1) append (2, 1) append (3, 1)
receipts is vfs descriptor-arguments descriptor-inherited-owners (streams, Some (4, 1))
done is vfs descriptors slots-handoff ((original, limit), (profile statuses, receipts))
live is vfs descriptors slots-after-handoff done
initial-owners is vfs descriptors slots-inherited-descriptions (done, limit)
nothing : Optional Int is None
files is vfs immutable-file empty-ranges ()
allocate is vfs descriptors slots-open
opening is vfs descriptors slots-opening
prepare is vfs descriptor-arguments descriptor-read-open
acquire is vfs immutable-file range-open-member
acquired is vfs immutable-file range-acquired
report is vfs descriptors slots-report
finish-open is vfs descriptors slots-open-return
reference is vfs descriptors slots-open-reference
returned is vfs descriptors slots-return-state
install is vfs immutable-file ranges-install
updated is vfs immutable-file ranges-result
one-plan is allocate (live, (false, 32768))
one-id is opening one-plan
number is fn (id : Optional Int) -> Int
  id
    None then 0
    Some value then value

intent is (3, Some name, number one-id, false, false, true, 3)
root-view is (7, 3, 1048576, 2097152, 2, 8, 1024, 493, 2)
file-view is (7, 3, 1048576, 2097152, 13, 9, 3, 420, 1)
permitted is (Some intent, Some (intent, root-view))
lookup is filesystems ext4 root-session-open ((retained, assignment, 40, 46), permitted)
# The lookup takes its port from root preparation. Use the same inode
# bitmap at sector 2056, now under the member's own ticket.
finish-lookup is startup root complete-lookup
accept-lookup : Function is { (issue, session) } finish-lookup (hold session, (volume, present, issue, 3))
lookup-first is begin (successor-of root-done, lookup-access (lookup, now))
lookup-half is sector ((lookup, next lookup-first), (search, now, 41, bitmap select-index (0 .. 512)))
lookup-second is poll (owner-of lookup-half, lookup-access (call-of lookup-half, now))
lookup-ready is (call-of lookup-half, next lookup-second)
lookup-done is accept-lookup (sector (lookup-ready, (search, now, 42, bitmap select-index (512 .. 1024))))
mapped is call-of lookup-done

directory-first is begin (successor-of lookup-done, lookup-access (mapped, now))
directory-half is sector ((mapped, next directory-first), (search, now, 43, directory select-index (0 .. 512)))
directory-second is poll (owner-of directory-half, lookup-access (call-of directory-half, now))
directory-ready is (call-of directory-half, next directory-second)
directory-done is accept-lookup (sector (directory-ready, (search, now, 44, directory select-index (512 .. 1024))))
found is call-of directory-done

inode-turn is begin (successor-of directory-done, lookup-access (found, now))
inode-done is accept-lookup (sector ((found, next inode-turn), (search, now, 45, allocation-sector)))
occupied is call-of inode-done
member-turn is begin (successor-of inode-done, lookup-access (occupied, now))
member-done is accept-lookup (sector ((occupied, next member-turn), (search, now, 46, member-sector)))
resolved is call-of member-done
successor is filesystems ext4 root-issue-session resolved
file is filesystems ext4 root-issue-file ((resolved, 3, assignment), Some (intent, file-view))
backing is filesystems ext4 root-file-backing (file, mount)
one-file is acquire (prepare one-id, backing)
errors is vfs descriptor-arguments link-read-errors ()
one-answer is filesystems ext4 root-file-outcome ((file, mount), (errors exhausted, errors not-directory))
one-slot is finish-open ((live, one-plan, report (acquired one-file)), (one-answer, codes))
one-ref is reference (one-plan, one-slot)
one-table is returned one-slot
one-files is updated (install (files, (one-file, one-ref)))

# Duplicate the open file to fd 5, then request eight bytes at zero.
share is vfs descriptors slots-duplicate (one-table, (4, 0, true))
edit is vfs immutable-file ranges-prepare (one-files, (one-ref, vfs descriptors slots-releases share))
owners is vfs descriptors slots-range-report (vfs immutable-file ranges-report edit)
slot is vfs descriptors slots-return ((one-table, share, owners), codes)
confirmed is vfs descriptors slots-range-confirm (share, slot)
share-table is returned slot
share-files is updated (vfs immutable-file ranges-finish (edit, confirmed))

process is (share-table, share-files)
selection is vfs range-read capture (process, (initial-owners, (4, 4096, 8, nothing)))
first is vfs immutable-file ranges-start ((share-files, Some 8), selection)
pending-read is vfs immutable-file ranges-await first
issuing is filesystems ext4-vfs delivery-source (pending-read, mount)
opening-read is filesystems ext4-vfs delivery-start ((file, issuing, pending-read), mount)
reader is filesystems ext4 root-file-read opening-read
# No piece exists yet. Retain the pending cursor until the bitmap arrives.
staged is filesystems ext4 root-retain-read reader
pending is filesystems ext4-vfs drive-delivery ((issuing, pending-read, staged), mount)

# Independent block control. It never advances the ordered reader.
sectors is fn (
  selected : Optional ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int)),
  (ticket : Int, address : Int, bytes : List Int)
) -> Record (waiting : Boolean, delivered : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, List Int))
  window is drivers block-read selected-read selected
  ask is drivers block-read block-request
  project is transport virtio-block virtio-read
  receive is transport virtio-block virtio-return
  consume is drivers block-read block-complete
  left is Some (7, 3, ticket, address, 512)
  right is Some (7, 3, ticket, address + 512, 512)
  part is receive ((ask window, project left), (Some 0, bytes select-index (0 .. 512)))
  next is consume (window, part)
  last is receive ((ask next, project right), (Some 0, bytes select-index (512 .. 1024)))
  complete is consume (next, last)
  (waiting is false, delivered is drivers block-read block-delivery (complete, (7, 3, ticket)))

digest is fn (copy : Optional (Int, List Int)) -> Optional Int
  absent : Optional Int is None
  bytes : Function is { (address, data) } data
  copy
    None then absent
    Some pair then checksums crc32 crc32 (0, bytes pair)

# Continue with the port returned after the member inode.
bitmap-access is access (pending, now)
bitmap-request is selected bitmap-access
initial is open (successor-of member-done, bitmap-access)
map-first is poll (initial, bitmap-access)
map-half is sector ((pending, next map-first), (delivery-client, now, 47, bitmap select-index (0 .. 512)))
map-second is poll (owner-of map-half, access (call-of map-half, now))
map-ready is (call-of map-half, next map-second)
map-full is sector (map-ready, (delivery-client, now, 48, bitmap select-index (512 .. 1024)))
map-handoff is hold (owner-of map-full)
map-complete is complete ((call-of map-full, map-handoff), now)
located is call-of map-complete
successor-port is port (owner-of map-complete)

# Admit file data on the port returned after the bitmap.
data-access is access (located, now)
data-request is selected data-access
reading is open (successor-port, data-access)
data-first is poll (reading, data-access)
data-half is sector ((located, next data-first), (delivery-client, now, 49, contents select-index (0 .. 512)))
data-second is poll (owner-of data-half, access (call-of data-half, now))
data-ready is (call-of data-half, next data-second)
data-full is sector (data-ready, (delivery-client, now, 50, contents select-index (512 .. 1024)))
data-handoff is hold (owner-of data-full)
data-complete is complete ((call-of data-full, data-handoff), now)
finished is call-of data-complete

# Separate outcomes. Loss before the next buffer receipt must
# invalidate the file and retain the second sector's drain key.
lost-map is advance-queue (map-ready, (delivery-client, now, lost, Supply 128))
lost-data is advance-queue (data-ready, (delivery-client, now, lost, Supply 132))
map-stop is hold (owner-of lost-map)
data-stop is hold (owner-of lost-data)
target is (share-table, share-files, finished)
copy is startup volume-read copy-offer (target, now)
actual is (share-table, share-files, copy, finished)
publish is startup volume-read publish
published is publish (actual, now)
refused is publish (actual, lost)
mounted is startup mounted-read offer ((share-table, share-files, mount), finished)

# Observe SEEK_CUR on each descriptor through its current reference.
position is fn ((files : (Files : Type), reference : Optional (Int, Int))) -> Optional Int
  state is vfs immutable-file ranges-file (files, reference)
  request is (reference is reference, offset is 0, start is false, current is true, end is false, data is false, hole is false)
  outcome is vfs immutable-file range-seek-outcome (vfs immutable-file range-seek-slot (state, request))
  outcome position

after-read : Function is { (updated-files, value) } updated-files
read-value : Function is { (updated-files, value) } value
alias is vfs descriptors slots-reference (share-table, 5)
moved is after-read published
unchanged is after-read refused

# Release the original slot first. Its serial must stop working
# immediately. The alias retains the shared offset until the final close.
close is fn (
  (table : (Table : Type), files : (Files : Type)),
  (fd : Int, codes : (Codes : Type))
) -> (Table, Files, Optional Int, List (Int, Int, Int, Boolean))
  drop is vfs descriptors slots-close (table, fd)
  releases is vfs descriptors slots-releases drop
  absent : Optional (Int, Int) is None
  edit is vfs immutable-file ranges-prepare (files, (absent, releases))
  owners is vfs descriptors slots-range-report (vfs immutable-file ranges-report edit)
  result is vfs descriptors slots-return ((table, drop, owners), codes)
  confirmed is vfs descriptors slots-range-confirm (drop, result)
  update is vfs immutable-file ranges-finish (edit, confirmed)
  (vfs descriptors slots-return-state result, vfs immutable-file ranges-result update, vfs descriptors slots-return-value result, releases)

process-of : Function is { (table, files, answer, releases) } (table, files)
files-of : Function is { (table, files, answer, releases) } files
result-of : Function is { (table, files, answer, releases) } (answer, releases)
drop is close ((share-table, moved), (4, codes))
last is close (process-of drop, (5, codes))
lifetime is (
  result-of drop, position (files-of drop, one-ref), position (files-of drop, alias),
  result-of last, position (files-of last, alias)
)

# Independent structural observations also check the selected helpers.
leaf is member select-index (40 .. 100)
tree is filesystems ext4-tree tree-begin ((3, 58, 1024, 794134550), (leaf, empty))
metadata is (
  checksums crc32c crc32c (4294967295, uuid),
  filesystems ext4-directory inspect ((1024, 66, 524288, 1248994160), directory),
  filesystems ext4-extents initialized ((3, 58, 0), leaf),
  filesystems ext4-tree tree-request tree,
  board q35-root root-controller controller,
  transport virtio-config transfer-limit (512, 4096, 254, 513),
  transport virtio-pci interrupt-bits (none append 0),
  drivers gpt discovery-tickets (512, 128), overlap receipt, remaining, assignment
)
ask is filesystems ext4 root-preparation-request
request is filesystems ext4 root-issue-request
opening-steps is (
  ask preparing, ask super, ask group, ask bits, ask prepared,
  filesystems ext4 root-preparation-phase prepared, grant (retained, mount),
  request (lookup, mount), request (mapped, mount), request (found, mount),
  request (occupied, mount), request (resolved, mount),
  grant (successor, mount), backing, one-ref, alias
)
delivery is (
  vfs immutable-file ranges-window first,
  bitmap-request, data-request, selected (access (finished, now)),
  mounted, copy, read-value published, position (moved, one-ref), position (moved, alias),
  startup volume-read copy-offer (target, lost),
  read-value refused, position (unchanged, alias),
  digest copy
)

# Compare the two ordered reports byte for byte with the independent
# sector projection. Only the consumed session feeds the next operation.
offer is startup volume-read copy-offer
map-control is sectors (bitmap-request, (44, 1051648, bitmap))
data-control is sectors (data-request, (45, 1075200, contents))
map-progress is answer (hold (owner-of map-half))
data-progress is answer (hold (owner-of data-half))
ordered is (
  need map-first, map-progress waiting, map-progress delivered,
  offer ((share-table, share-files, call-of map-half), now),
  need map-second, terminal map-handoff, (answer map-handoff) = map-control,
  phase successor-port, terminal (owner-of map-complete),
  need data-first, data-progress waiting, data-progress delivered,
  offer ((share-table, share-files, call-of data-half), now),
  need data-second, terminal data-handoff, (answer data-handoff) = data-control,
  phase (port (owner-of data-complete)), terminal (owner-of data-complete)
)
withdrawal is (
  selected (access (call-of lost-map, now)), phase (port map-stop), drain (port map-stop),
  offer ((share-table, share-files, call-of lost-map), now),
  selected (access (call-of lost-data, now)), phase (port data-stop), drain (port data-stop),
  offer ((share-table, share-files, call-of lost-data), now),
  need (poll (owner-of lost-data, data-access))
)

# The controls describe the requested bytes independently of the queue.
# The port must survive consumption without a second releasable answer.
check-block : Function is { (state, held), expected } ((answer held) = expected, phase (port (take-port held)), terminal (take-port held))
transfers is (
  need primary-first, need primary-second, need group-turn, need bits-turn, need root-turn,
  need lookup-first, need lookup-second, need directory-first, need directory-second,
  need inode-turn, need member-turn
)
slices is (
  check-block (primary-done, record (36, 1024, 1024, header)),
  check-block (group-done, record (37, 2048, 32, descriptor)),
  check-block (bits-done, record (38, 4096, 8, allocated)),
  check-block (root-done, record (39, 8448, 256, root-inode)),
  check-block (lookup-done, record (40, 3072, 1024, bitmap)),
  check-block (directory-done, record (41, 25600, 1024, directory)),
  check-block (inode-done, record (42, 4096, 8, allocated)),
  check-block (member-done, record (43, 11264, 256, member))
)

# Separate outcomes. Preserve a matching live owner on replay. Withdraw
# the original transfer on loss, even if its first sector already arrived.
replayed is finish-root (owner-of primary-done, (volume, present, super))
interrupted is advance-queue (primary-ready, (preparation, base, (volume, gone), Supply 106))
stopped is hold (owner-of interrupted)
ended is finish-root (stopped, (volume, gone, call-of interrupted))
wrong-mount is finish-lookup (owner-of lookup-done, (volume, present, lookup, 4))
# An overlapping grant can authorize the same byte range. It still
# cannot finish preparation on a different reservation.
shorter is board q35-storage reserve-startup (present, ((7, 3, 1, 51), 128, 12, 4096))
other-scan is board q35-storage begin-scan ((shorter, present), identity)
disk is (7, 3, 0, 12884901888, 512, 512)
partition is (disk, 1, (7, 3, 2048, 4096))
other-volume is board q35-storage scan-volume ((other-scan, present), Some (partition, (2, 36, 48, 4096)))
other-board is (other-volume, present)
other-access is board q35-storage volume-access (other-board, ask preparing)
changed is finish-root (owner-of primary-done, (other-volume, present, preparing))

# A complete queue reply with a bad checksum still fails in ext4.
damaged is sector (primary-ready, (preparation, base, 37, zeros select-index (0 .. 512)))
rejected is accept-root damaged
refusals is (
  ask (call-of replayed), phase (port (owner-of replayed)),
  filesystems ext4 root-preparation-phase (call-of ended),
  selected (prepare-access (call-of ended, base)), phase (port (owner-of ended)),
  phase (port stopped), drain (port stopped), need (poll (owner-of interrupted, initial-access)),
  request (call-of wrong-mount, mount), phase (port (owner-of wrong-mount)),
  board q35-storage current-volume other-board, selected other-access,
  selected (prepare-access (preparing, other-board)),
  filesystems ext4 root-preparation-phase (call-of changed), phase (port (owner-of changed)),
  terminal (owner-of rejected), phase (successor-of rejected),
  filesystems ext4 root-preparation-phase (call-of rejected), ask (call-of rejected)
)
# The requested slot exists on page one. Replacing only the last
# page must still withhold it. No identity survives a lost installation.
missing-id is confirm-id (id-complete, (installed (reservation, gone), inquiry, tag))
bad-table is page (before-last, (scan, present, 35, blank))
# Lose the installation between poll and supply on the final page.
# The cancelled scan and the draining transport have different owners.
last-attempt is cursor before-last
scan-board is (scan, present)
last-access is table-access (last-attempt, scan-board)
last-turn is begin (after-table before-last, last-access)
last-ready is (last-attempt, next last-turn)
last-lost is advance-queue (last-ready, (discovery, scan-board, (scan, gone), Supply 102))
last-stop is hold (owner-of last-lost)
cancelled is finish-table (last-stop, (scan, gone, call-of last-lost))
discovered is (
  buffers-for (order, 9), identity, phase (port-of-id identified), observe-id missing-id,
  funding, table-phase (cursor started), handoff (cursor before-last, origin (scan, present)),
  selected (table-access (cursor before-last, (scan, present))),
  selected (table-access (cursor before-last, (scan, gone))),
  pages-match scanned, table-phase (cursor scanned), observed, phase (after-table scanned),
  pages-match bad-table, table-phase (cursor bad-table),
  handoff (cursor bad-table, origin (scan, present)), phase (after-table bad-table),
  table-phase (call-of cancelled), selected (table-access (call-of cancelled, scan-board)),
  phase (port (owner-of cancelled)), phase (port last-stop), drain (port last-stop),
  need (poll (owner-of last-lost, last-access))
)

# TK-DEC-789. If supply was refused, the provider still owns its
# proposed pair. The queue has only the original command to account for.
retire is transport virtio-block port-retire
stop is transport virtio-block port-stopped
cleanup is transport virtio-block port-cleanup
failure is transport virtio-block port-cleanup-failure
cleaned is transport virtio-block port-cleaned
whole : Function is { held, token } (
  cleanup (retire (port held, 2)),
  phase (stop (port held, (token, true, true, false))),
  phase (stop (port held, (token, true, true, true)))
)
directory-lost is advance-queue (directory-ready, (search, now, lost, Supply 120))
directory-stop is hold (owner-of directory-lost)
whole-returns is (
  whole (last-stop, (7, 3, 42, 35)), whole (stopped, (7, 3, 42, 37)),
  whole (directory-stop, (7, 3, 42, 44)), whole (map-stop, (7, 3, 42, 48)),
  whole (data-stop, (7, 3, 42, 50)),
  phase (stop (port data-stop, ((7, 3, 42, 49), true, true, true)))
)

# Separate outcomes at the same five boundaries. Accept the pair,
# then lose admission on the first publication receipt.
withdraw is fn (
  ready : (Pair : Type),
  (client : Record (check : Function, commit : Function, owner : Function), current : (Board : Type), missing : Board, label : Int)
) -> Pair
  tracked is advance-queue (ready, (client, current, current, Supply label))
  advance-queue (tracked, (client, current, missing, Publish))

page-loss is withdraw (last-ready, (discovery, scan-board, (scan, gone), 102))
root-loss is withdraw (primary-ready, (preparation, base, (volume, gone), 106))
directory-loss is withdraw (directory-ready, (search, now, lost, 120))
map-loss is withdraw (map-ready, (delivery-client, now, lost, 128))
data-loss is withdraw (data-ready, (delivery-client, now, lost, 132))
page-end is finish-table (hold (owner-of page-loss), (scan, gone, call-of page-loss))
root-end is finish-root (hold (owner-of root-loss), (volume, gone, call-of root-loss))
directory-end is finish-lookup (hold (owner-of directory-loss), (volume, gone, call-of directory-loss, 3))
clients is (
  table-phase (call-of page-end), phase (port (owner-of page-end)),
  filesystems ext4 root-preparation-phase (call-of root-end), phase (port (owner-of root-end)),
  drain (port directory-stop), request (call-of directory-end, mount), phase (port (owner-of directory-end)),
  offer ((share-table, share-files, call-of map-loss), now),
  offer ((share-table, share-files, call-of data-loss), now)
)

# TK-DEC-790/791. A separate owner retains the original installation
# and gateway solely for cleanup. Without a selected field, do nothing.
select-reset is board q35-storage storage-reset
record-reset is board q35-storage storage-reset-result
reset-key is transport virtio-block reset-request
reset is transport virtio-block port-reset
status is fn (source : (Port : Type), (owner : (Owner : Type), location : (Site : Type), value : Int)) -> Port
  action is cleanup source
  requested is reset-key action
  selection is select-reset (owner, (requested, location))
  byte : List Int is Entry (value, Empty)
  selection
    None then source
    Some observed then reset (source, (action, record-reset (owner, (requested, location, observed, byte))))

confirm : Function is { source } cleaned (source, (cleanup source, true))
mask : Function is { pair } retire (port (hold (owner-of pair)), 2)
sequence is fn (start : (Port : Type), (owner : (Owner : Type), location : (Site : Type))) -> (Port, Port, Port, Port, Port, Port, Port, Port, Port, Port, Port)
  write is confirm start
  first is status (write, (owner, location, 0))
  second is status (first, (owner, location, 1))
  quiesce is status (second, (owner, location, 0))
  settle is confirm quiesce
  used is confirm settle
  available is confirm used
  table is confirm available
  reply is confirm table
  header is confirm reply
  (write, first, second, quiesce, settle, used, available, table, reply, header, confirm header)

outcome : Function is { (write, first, second, quiesce, settle, used, available, table, reply, header, end) } phase end
account : Function is { start } (cleanup start, outcome (sequence (start, (authority, site))))
data-mask is mask data-loss
retired is sequence (data-mask, (authority, site))
tracked-returns is (
  account (mask page-loss), account (mask root-loss), account (mask directory-loss),
  account (mask map-loss),
  (cleanup data-mask, outcome retired)
)
order-of : Function is { (write, first, second, quiesce, settle, used, available, table, reply, header, end) } (
  select-reset (authority, (reset-key (cleanup write), site)),
  cleanup first, cleanup second, cleanup quiesce, cleanup settle, cleanup used,
  cleanup available, cleanup table, cleanup reply, cleanup header, drain end
)

# A stale receipt cannot replace a current action. Exhausting both
# status reads must preserve the failed operation and the original key.
write-reset is confirm data-mask
read-reset is status (write-reset, (authority, site, 0))
last-reset is status (read-reset, (authority, site, 1))
exhausted is status (last-reset, (authority, site, 1))
token is (7, 3, 42, 50)
forced : Function is { source } stop (source, (token, true, true, true))
guards is (
  controller, queue, stale-site, phase (forced data-mask),
  cleanup (status (write-reset, ((reservation, gone), site, 0))) = (cleanup write-reset),
  cleanup (status (write-reset, (authority, stale-site, 0))) = (cleanup write-reset),
  cleanup (cleaned (write-reset, (cleanup data-mask, true))) = (cleanup write-reset),
  cleanup exhausted, failure (retire (forced exhausted, 2)), drain exhausted
)

# Exercise partial setup and failure independently of the read.
required is board q35-storage publication-buffer
proposed is board q35-storage publication-reference
owed is board q35-storage publication-hold
due is board q35-storage activation-field
admission is board q35-storage storage-layout
# A changed generation ends the attempt at step 28. Treat an extra
# report as a separate invalid input, never as the next request.
changed-survey is inspect (at-generation 43)
extra-report is inspect ((at-generation 43) append (common (29, 20, 1, false, 11)))
setup is (
  board q35-storage storage-operation (negotiate chosen),
  board q35-storage storage-field (board q35-storage storage-survey (features-ok, disabled)),
  board q35-storage storage-changed? changed-survey,
  board q35-storage storage-field changed-survey, required (acquire-parts (changed-survey, resources)),
  board q35-storage storage-changed? extra-report, required (acquire-parts (extra-report, resources)),
  required initial-parts, proposed prepared-table,
  required one-part, proposed prepared-ring,
  required two-parts, proposed prepared-used,
  owed misplaced, owed late-reference, due (activate late-reference),
  due enabling, due pending-status, admission (result pending-status),
  admission gone, installed (reservation, gone), hardware
)
(metadata, opening-steps, delivery, lifetime, ordered, withdrawal, transfers, slices, refusals, discovered,
  whole-returns, clients, tracked-returns, order-of retired, guards, setup)

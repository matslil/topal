use language (version is v0.1)
use library board (version is v0.1)
use library drivers (version is v0.1)
use library transport (version is v0.1)

# TK-DEC-859. One synthetic session, starting at an installed queue.
# Only the active phase can have a proposal. No data is read from the
# used ring. Retire the buffers with supplied observations.
# No disk, filesystem, process or live interrupt.
controller is (7, 3, 0, 0, 3, 0, 4096)
field is (132, 4, 12288, 4096, 4092, 2)
queue is Some (controller, ((1, 0, 256, 0), field))
features is (7, 3, 3, 4164, 5, false)
selection is (7, 3, 68, 1, 11)
empty : List (Int, Int) is Empty
words is empty append (0, 25165824) append (4, 0) append (12, 254) append (20, 512)
sample is (7, 3, 11, 42, 42, words)
inputs is (Some controller, queue, features, selection, sample, (4096, 513, 9))
# TK-DEC-863. Only the provider knows the backing storage. The
# numbered slots have independent capacities and start alignments.
device-owner is (7, 3, 9)
no-slots : List (Int, Int, Int) is Empty
one-slot is no-slots append (81, 4096, 16)
two-slots is one-slot append (37, 518, 2)
controls-only is two-slots append (91, 2054, 4)
four-slots is controls-only append (63, 16, 8)
slots is four-slots append (15, 4096, 1)
create-pool is drivers dma-pool open-pool
allocate is drivers dma-pool reserve
remaining-pool : Function is { (pool, claims) } pool
claims-of : Function is { (pool, claims) } claims
live is drivers dma-pool live-claims
give-back is drivers dma-pool released
initial-pool is create-pool (device-owner, (31, 38, slots))

bind-controller is board q35-root root-controller
bind-queue is board q35-root root-queue
identified is bind-controller (Some controller)
chosen is bind-queue (identified, queue)
no-parts : List (((Int, Int, Int, Int, Int, Int), Int, Int, Int), Int) is Empty
population is transport virtio-config pci-population ((identified, features, selection, sample), (chosen, (4096, 513, 9), no-parts))
queue-plan is transport virtio-config queue-allocation
requirements is queue-plan population
parts is allocate (initial-pool, requirements)

# Resolve the labels in reservation order without treating the slot
# numbers as labels. A short batch cannot supply the installation.
control-labels is (claims-of parts) fold (0, 0, 0) { (a, b, c), (label, slot, length, alignment) } (b, c, label)
table-label : Function is { (a, b, c) } a
ring-label : Function is { (a, b, c) } b
used-label : Function is { (a, b, c) } c
domain is (7, 3, 42, 0, 256, 9)
table is ((domain, 1, 4096, 16), table-label control-labels)
ring is ((domain, 2, 518, 2), ring-label control-labels)
used is ((domain, 3, 2054, 4), used-label control-labels)
key is (7, 3, 42, 0, 256, 1)
configure is board q35-storage root-storage
storage is configure (inputs, (table, ring, used, (key, 11), (key, 15)))
other is configure (inputs, (table, ring, ((domain, 3, 2054, 4), 38), (key, 11), (key, 15)))
reservation is board q35-storage reserve-startup (storage, ((7, 3, 1, 16), 4, 5, 4096))
owner is (reservation, storage)
changed is (reservation, other)
installed is board q35-storage storage-installation owner
region is (7, 3, 1048576, 2097152, 512, 512)
request is Some (region, (7, 2048, 1, 4096))
access is (installed, request)
altered is (installed, Some (region, (7, 2048, 1, 4095)))

# Check nonempty, empty, outside and last-byte windows separately.
pending? : Function is { choice } drivers block-read block-pending? (drivers block-read selected-read choice)
at-end is Some (region, (7, 2097152, 0, 4096))
windows is (
  pending? request, pending? at-end, pending? (Some (region, (7, 2097152, 1, 4096))),
  pending? (Some (region, (7, 2097151, 1, 4096)))
)

open is transport virtio-block read-session
poll is transport virtio-block session-poll
accept is transport virtio-block session-return
port is transport virtio-block open-installed-port (installed, (0, 0))
next : Function is { (state, buffers, publish, notice, collect) } state
need : Function is { (state, buffers, publish, notice, collect) } buffers
work : Function is { (state, buffers, publish, notice, collect) } publish
flags : Function is { (state, buffers, publish, notice, collect) } notice
reply : Function is { (state, buffers, publish, notice, collect) } collect
proposals : Function is { (state, buffers, publish, notice, collect) } (buffers, publish, notice, collect)
step : Function is { turn, receipt } poll (accept ((next turn, receipt), access), access)
channel : Function is { turn } transport virtio-block handoff-port (transport virtio-block session-handoff (next turn))
phase : Function is { turn } transport virtio-block port-phase (channel turn)
initial is poll (open (port, access), access)
pair-plan is transport virtio-block message-allocation
messages is pair-plan (need initial)
pair is allocate (remaining-pool parts, messages)
pair-labels is (claims-of pair) fold (0, 0) { (a, b), (label, slot, length, alignment) } (b, label)
supply-for : Function is { (a, b) } transport virtio-block buffer-supply (installed, (need initial, a, b))
supply is supply-for pair-labels
building is step (initial, transport virtio-block session-supply supply)
fields is collect (0 iterate ({ i } i + 1) take-while ({ i } i < 24))
published is fields fold building { turn, i } step (turn, transport virtio-block session-publication (work turn, true))

# TK-DEC-777. Report the two-byte queue index at the retained field.
none : List Int is Empty
notice is transport virtio-block session-notice
notify is step (published, notice (flags published, none append 0 append 0, true))
expected is transport virtio-block notice-request (flags notify)
write is board q35-storage storage-notification (owner, expected)
token is (7, 3, 42, 1)
observed is Some (token, 9, controller, field, 0)
confirmed? : Function is { current } board q35-storage storage-notified? (current, (expected, observed))
sent : Function is { current } step (notify, notice (flags notify, none, confirmed? current))
posted is sent owner
suppressed is step (published, notice (flags published, none append 1 append 0, true))
publication is (
  proposals initial, proposals building, proposals published, proposals notify, write,
  phase (sent changed), proposals posted, proposals suppressed
)

# TK-DEC-782/783. A status byte belongs to a specific numbered wait.
controls is (9, 31, 32, 33)
status is (132, 4, 4096, 4096, 0, 1)
line is Some (controller, field, status)
signal-key is transport virtio-block signal-request
line-request : Function is { turn, current } board q35-storage storage-interrupt (current, (signal-key (reply turn), line))
observed-line : Function is { i } (token, controls, (0, 34, 35, i), controller, status)
bits : Function is { turn, i, value } board q35-storage storage-indications (owner, (signal-key (reply turn), line, observed-line i, none append value))
signal : Function is { turn, i, value } step (turn, transport virtio-block session-signal (reply turn, bits (turn, i, value)))
clear is signal (posted, 0, 0)
queue-only is signal (posted, 0, 1)
configuration is signal (posted, 0, 2)
joint is signal (posted, 0, 3)
stale is signal (clear, 0, 1)
interrupts is (
  line-request (posted, owner), line-request (posted, changed), line-request (clear, owner),
  phase stale, reply queue-only, reply configuration, reply joint
)

# TK-DEC-788. Use separate common and device regions. Check the
# selected fields and every supplied value, including the last status.
blank : List (Int, Int, Int, Int, Int, Int) is Empty
caps is blank append (132, 5, 0, 0, 0, 0) append (112, 2, 4, 12288, 4096, 4)
data is caps append (96, 4, 4, 8192, 4096, 0) append (80, 3, 4, 4096, 4096, 0)
site is Some (controller, data append (64, 1, 4, 0, 4096, 0))
review : Function is { turn } transport virtio-block recheck-request (reply turn)
plan : Function is { turn } board q35-storage storage-reads (owner, (review turn, site))
common : Function is { at, width, value } (132, 4, 0, 4096, at, width, value)
device : Function is { at, value } (132, 4, 8192, 4096, at, 4, value)
reports : List (Int, Int, Int, Int, Int, Int, Int) is Empty
start is reports append (common (20, 1, 15)) append (common (21, 1, 42))
selected is start append (common (18, 2, 1)) append (common (22, 2, 0))
enabled is selected append (common (24, 2, 256)) append (common (28, 2, 1))
capacity is enabled append (common (30, 2, 1023)) append (device (0, 25165824)) append (device (4, 0))
device-words is capacity append (device (12, 254)) append (device (20, 512))
snapshot : Function is { generation } device-words append (common (21, 1, generation)) append (common (20, 1, 15))
report : Function is { active, rows } ((token, controls, (0, 34, 35, 1), active), controller, rows)
check : Function is { turn, seen } board q35-storage storage-rechecked (owner, (review turn, site, seen))
finish : Function is { turn, seen } step (turn, transport virtio-block session-configuration (reply turn, check (turn, seen)))
current is snapshot 42
again is finish (configuration, report (false, current))
ready is finish (joint, report (true, current))
mismatch is finish (joint, report (true, snapshot 43))
cases is (
  plan joint, plan queue-only, reply again, reply ready,
  phase (finish (joint, report (false, current))),
  phase (finish (joint, report (true, device-words))),
  phase mismatch, transport virtio-block port-drain (channel mismatch)
)

# A valid prefix followed by an invalid field must yield no plan.
project is transport virtio-pci running-fields
empty-reads : List (Int, Int, Int) is Empty
prefix is empty-reads append (1, 20, 1)
invalid is (
  project (site, prefix append (3, 0, 1)), project (site, prefix append (4, 20, 1)),
  project (site, prefix append (1, 20, 4)), project (site, prefix append (4, 16, 4)),
  project (Some (controller, data), prefix), project (Some (controller, caps), empty-reads append (4, 0, 4))
)

# Keep the rest of the sample fixed while changing a field, its
# source, the live binding or the notification offset.
old-controller is (7, 2, 0, 0, 3, 0, 4096)
wrong-owner is ((token, controls, (0, 34, 35, 1), true), old-controller, current)
wrong-word is (132, 4, 0, 4096, 20, 4, 512)
wrong-gate is (128, 4, 0, 4096, 20, 1, 15)
wrong-width is (132, 4, 0, 4096, 20, 2, 15)
wrong-offset is (132, 4, 0, 4096, 30, 2, 1022)
replace : Function is { i, row } ((current select-index (0 .. i)) append row) concat (current select-index ((i + 1) .. 13))
accepts : Function is { i, row } check (joint, report (true, replace (i, row)))
rejected is (
  check (joint, wrong-owner), board q35-storage storage-rechecked (changed, (review joint, site, report (true, current))),
  accepts (10, wrong-word), accepts (12, wrong-gate), accepts (12, wrong-width), accepts (6, wrong-offset),
  check (joint, report (true, current append (common (20, 1, 15)))),
  board q35-storage storage-notified? (owner, (expected, Some ((7, 3, 42, 2), 9, controller, field, 0)))
)

withdrawn is poll (next joint, altered)
inactive is (
  proposals (poll (open (port, (installed, at-end)), access)),
  proposals mismatch, proposals withdrawn, phase withdrawn, proposals (poll (next withdrawn, access))
)
# TK-DEC-789/790/791/862. Withdraw the read at two boundaries and
# also retire a broken completion. Retain the original reset owner.
retire is transport virtio-block port-retire
cleanup is transport virtio-block port-cleanup
failure is transport virtio-block port-cleanup-failure
cleaned is transport virtio-block port-cleaned
reset is transport virtio-block port-reset
reset-key is transport virtio-block reset-request
settled is transport virtio-block port-settled
closed is transport virtio-block close-port
drain is transport virtio-block port-drain
state-of is transport virtio-block port-phase
ack : Function is { state } cleaned (state, (cleanup state, true))
mask : Function is { turn } retire (channel turn, 2)
reset-field is (132, 4, 0, 4096, 20, 1)
command is (7, 3, 7, 2052, 1)
reset-report : Function is { i, broken, (header, payload) } ((token, command, controls, (0, header, payload, i), broken, 2), controller, reset-field)
confirm-reset : Function is { state, i, broken, labels } board q35-storage storage-reset-result (
  owner, (reset-key (cleanup state), site, reset-report (i, broken, labels), none append 0)
)
record : Function is { state, i, broken, labels } reset (state, (cleanup state, confirm-reset (state, i, broken, labels)))
quiesce : Function is { turn, broken, labels } record (record (ack (mask turn), 0, broken, labels), 1, broken, labels)
settle : Function is { state } settled (state, (cleanup state, true))
early is poll (next building, altered)
quiet is quiesce (withdrawn, false, (34, 35))
due is ack quiet
first is settle due
before-publish is settle (ack (quiesce (early, false, (34, 35))))
broken-release is settle (ack (quiesce (mismatch, true, (34, 35))))

# Confirm each release separately. A device-held allocation needs its
# own CPU return. No release may substitute for removing references.
offer is transport virtio-block port-release
failed is transport virtio-block port-release-failure
respond is transport virtio-block port-released
cpu is transport virtio-block cpu-owned
held is transport virtio-block device-owned
returned is transport virtio-block cpu-returned
detached is transport virtio-block references-removed
freed is transport virtio-block allocation-freed
refused is transport virtio-block release-refused
answer : Function is { state, value } respond (state, (offer state, value))
regain : Function is { state } answer (answer (state, held), returned)
dispose : Function is { state } answer (answer (state, detached), freed)
device-release : Function is { state } dispose (regain state)
cpu-release : Function is { state } dispose (answer (state, cpu))
used-return is answer (first, held)
used-detach is answer (used-return, returned)
used-free is answer (used-detach, detached)
ring-start is answer (used-free, freed)
table-start is device-release ring-start
reply-start is device-release table-start
header-start is device-release reply-start
stopped is device-release header-start
ordered is (
  offer first, offer used-return, offer used-detach, offer used-free,
  offer ring-start, offer table-start, offer reply-start, offer header-start,
  state-of stopped, drain stopped, offer stopped
)

# Even before publication the used ring can belong to the device.
# Report CPU ownership separately for the other four allocations.
early-ring is device-release before-publish
early-table is cpu-release early-ring
early-reply is cpu-release early-table
early-header is cpu-release early-reply
mixed is (
  offer (answer (early-ring, cpu)), state-of (cpu-release early-header),
  offer broken-release, state-of broken-release, state-of (device-release broken-release)
)

# The port holds all outstanding obligations. A stale step, old role
# or shutdown cause may never advance the current release.
unchanged : Function is { state, old } (offer (respond (state, (offer old, freed)))) = (offer state)
forced : Function is { state } transport virtio-block port-stopped (state, (token, true, true, true))
guards is (
  offer (mask withdrawn), offer quiet, offer due, offer (ack due), cleanup (ack due),
  failure (settle quiet), failure (settled (due, (cleanup due, false))),
  cleanup first, offer (ack first), offer (forced (retire (closed first, 9))),
  unchanged (used-return, first), unchanged (ring-start, used-free), unchanged (first, broken-release),
  unchanged (first, due), offer (respond (stopped, (offer used-free, freed)))
)
lost is answer (regain reply-start, refused)
late is answer (forced (retire (closed lost, 2)), detached)
failures is (
  failed (answer (first, freed)), failed (answer (used-return, detached)),
  failed (answer (used-detach, freed)), failed (answer (used-free, refused)),
  failed lost, failure late, failed late, drain late, offer late, cleanup late,
  state-of late, state-of (answer (broken-release, refused))
)
# Keep the token and queue constant and vary just the provider labels.
# Replaying the first used-ring receipt must leave this owner alone.
replacement is transport virtio-block buffer-supply (installed, (need initial, 97, 52))
replaced is step (initial, transport virtio-block session-supply replacement)
abandoned is poll (next replaced, altered)
alternate is settle (ack (quiesce (abandoned, false, (97, 52))))
replay is respond (alternate, (offer first, held))
new-reply is cpu-release (cpu-release (device-release replay))
new-header is cpu-release new-reply
separate is (
  offer replay, offer new-reply, offer new-header, state-of (cpu-release new-header),
  cleanup (settled (due, (cleanup quiet, true))), drain (settle (mask withdrawn))
)

# A provider confirming a full action still follows the same order.
whole-used is ack due
whole-ring is ack whole-used
whole-table is ack whole-ring
whole-reply is ack whole-table
whole-header is ack whole-reply
whole-end is ack whole-header
whole is (
  cleanup whole-ring, cleanup whole-table, cleanup whole-reply,
  cleanup whole-header, state-of whole-end, drain whole-end
)

# TK-DEC-863. Only unstarted work can request a batch. Keep every
# reservation until the provider confirms the corresponding release.
all-held is remaining-pool pair
advance-part is transport virtio-config queue-installed
batches is (
  requirements, messages, claims-of parts, claims-of pair,
  queue-plan (advance-part (population, table)), pair-plan (need building),
  claims-of (allocate (all-held, messages))
)

# Stop before each of the five roles. Compare the entire original
# pool, including the next label, on every failed reservation.
unchanged-pool? : Function is { pool, batch } ((remaining-pool batch) = pool) and (empty? (claims-of batch))
short? : Function is { pool, request } unchanged-pool? (pool, allocate (pool, request))
inventory : Function is { candidates } create-pool (device-owner, (31, 38, candidates))
no-table is no-slots append (81, 4095, 16)
weak-used is two-slots append (91, 2054, 2)
controls-in : Function is { pool } remaining-pool (allocate (pool, requirements))
limited is controls-in (create-pool (device-owner, (31, 35, slots)))
one-header is Some (device-owner, empty append (16, 8))
shortages is (
  short? (inventory no-table, requirements), short? (inventory one-slot, requirements),
  short? (inventory two-slots, requirements), short? (controls-in (inventory controls-only), messages),
  short? (controls-in (inventory four-slots), messages), short? (inventory weak-used, requirements),
  short? (limited, messages), claims-of (allocate (limited, one-header))
)
one-table is empty append (4096, 16)
for-owner : Function is { source } short? (initial-pool, Some (source, one-table))
invalid-slot : Function is { slot } short? (inventory (slots append slot), requirements)
bad-shape : Function is { shape } short? (initial-pool, Some (device-owner, empty append shape))
invalid-pools is (
  for-owner (8, 3, 9), for-owner (7, 4, 9), for-owner (7, 3, 10),
  invalid-slot (81, 16, 8), invalid-slot (0, 16, 8), invalid-slot (92, 0, 1),
  invalid-slot (92, 16, 3), invalid-slot (92, 18446744073709551616, 1),
  bad-shape (0, 1), bad-shape (1, 0), bad-shape (1, 3),
  short? (initial-pool, pair-plan (need building))
)

# Follow the same provider sequence with its pool. Only the exact
# final step of each role supplies a key to release.
receive is transport virtio-block release-return
port-of : Function is { (state, result) } state
return-key : Function is { (state, result) } result
free-one : Function is { state } receive (state, (offer state, freed))
finish-role : Function is { state } free-one (answer (regain state, detached))
gone-used is free-one used-free
gone-ring is finish-role (port-of gone-used)
gone-table is finish-role (port-of gone-ring)
gone-reply is finish-role (port-of gone-table)
gone-header is finish-role (port-of gone-reply)
after-used is give-back (all-held, return-key gone-used)
after-ring is give-back (after-used, return-key gone-ring)
after-table is give-back (after-ring, return-key gone-table)
after-reply is give-back (after-table, return-key gone-reply)
after-header is give-back (after-reply, return-key gone-header)
held-count : Function is { pool } entry-count (live pool)
retired is (
  return-key gone-used, return-key gone-ring, return-key gone-table, return-key gone-reply, return-key gone-header,
  held-count all-held, held-count after-used, held-count after-ring, held-count after-table,
  held-count after-reply, live after-header, state-of (port-of gone-header)
)
preserved? : Function is { receipt } (give-back (all-held, receipt)) = all-held
denied is (
  return-key (free-one first), return-key (receive (used-free, (offer used-free, refused))),
  return-key (receive (ring-start, (offer used-free, freed))), return-key (free-one stopped),
  preserved? (return-key (free-one first)), preserved? (Some ((8, 3, 9), 33)),
  preserved? (Some ((7, 4, 9), 33)), preserved? (Some ((7, 3, 10), 33)),
  preserved? (Some (device-owner, 36))
)

# The port has stopped. Reuse its provider inventory independently.
again-table is allocate (after-header, Some (device-owner, one-table))
after-replay is give-back (remaining-pool again-table, return-key gone-table)
last-label is allocate (after-replay, one-header)
reused is (
  claims-of again-table, live after-replay, claims-of last-label,
  short? (remaining-pool last-label, Some (device-owner, empty append (513, 1)))
)
(windows, publication, interrupts, cases, invalid, rejected, inactive, ordered, mixed, guards, failures, separate, whole, batches, shortages, invalid-pools, retired, denied, reused)

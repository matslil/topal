use language (version is v0.1)
use library board (version is v0.1)
use library drivers (version is v0.1)
use library transport (version is v0.1)

# TK-DEC-859. One synthetic session, starting at an installed queue.
# Only the active phase can have a proposal. Stop before taking ownership
# of the used ring. No disk, filesystem, process or live interrupt.
controller is (7, 3, 0, 0, 3, 0, 4096)
field is (132, 4, 12288, 4096, 4092, 2)
queue is Some (controller, ((1, 0, 256, 0), field))
features is (7, 3, 3, 4164, 5, false)
selection is (7, 3, 68, 1, 11)
empty : List (Int, Int) is Empty
words is empty append (0, 25165824) append (4, 0) append (12, 254) append (20, 512)
sample is (7, 3, 11, 42, 42, words)
inputs is (Some controller, queue, features, selection, sample, (4096, 513, 9))
domain is (7, 3, 42, 0, 256, 9)
table is ((domain, 1, 4096, 16), 31)
ring is ((domain, 2, 518, 2), 32)
used is ((domain, 3, 2054, 4), 33)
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
supply is transport virtio-block buffer-supply (installed, (need initial, 34, 35))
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
(windows, publication, interrupts, cases, invalid, rejected, inactive)

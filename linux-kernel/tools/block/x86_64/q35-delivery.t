use language (version is v0.1)
use library board (version is v0.1)
use library checksums (version is v0.1)
use library drivers (version is v0.1)
use library filesystems (version is v0.1)
use library startup (version is v0.1)
use library transport (version is v0.1)
use library vfs (version is v0.1)

# TK-DEC-858/860/861. Supply observations to the production board.
# These labels, receipts and partition bounds describe no live device.
checksum is fn ((address : Int, bytes : List Int)) -> Optional Int
  checksums crc32 crc32 (0, bytes)

copy-check is fn (copy : Optional (Int, List Int)) -> Optional Int
  missing : Optional Int is None
  copy
    None then missing
    Some fields then checksum fields

controller is (7, 3, 0, 0, 3, 0, 4096)
queue is Some (controller, ((1, 0, 256, 0), (132, 4, 12288, 4096, 4092, 2)))
features is (7, 3, 3, 4164, 5, false)
acceptance is (7, 3, 68, 1, 11)
empty : List (Int, Int) is Empty
words is empty append (0, 25165824) append (4, 0) append (12, 254) append (20, 512)
sample is (7, 3, 11, 42, 42, words)
inputs is (Some controller, queue, features, acceptance, sample, (4096, 513, 9))
domain is (7, 3, 42, 0, 256, 9)
table is ((domain, 1, 4096, 16), 31)
available is ((domain, 2, 518, 2), 32)
used is ((domain, 3, 2054, 4), 33)
key is (7, 3, 42, 0, 256, 1)
configure is board q35-storage root-storage
present is configure (inputs, (table, available, used, (key, 11), (key, 15)))
gone is configure (inputs, (table, available, used, (key, 11), (key, 11)))
different is ((domain, 3, 2054, 4), 38)
replaced is configure (inputs, (table, available, different, (key, 11), (key, 15)))

# One reservation. Identity uses 1 and discovery consumes [2, 5).
# The filesystem retains [5, 10) and the original 4096-byte capacity.
reservation is board q35-storage reserve-startup (present, ((7, 3, 1, 16), 4, 5, 4096))
remaining is board q35-storage storage-remaining reservation
overlap is drivers block-tickets reserve-on-device (remaining, Some (7, 3, 7, 11, 16))
session is (7, 3, 25165824, 512, 512)
budget is (42, 256, 4096, 254, 513)
none : List Int is Empty
serial is (unicode-scalar-characters "topal-root") fold none { bytes, c } bytes append (unicode-scalar-value c)
identify is board q35-storage begin-scan
scan is identify ((reservation, present), Some (session, budget, (7, 3, 1, serial)))
wrong-identity is identify ((reservation, present), Some (session, budget, (7, 3, 2, serial)))
disk is (7, 3, 0, 12884901888, 512, 512)
partition is (disk, 1, (7, 3, 2048, 4096))
observed is Some (partition, (2, 5, 10, 4096))
choose is board q35-storage scan-volume
volume is choose ((scan, present), observed)
unbound is choose ((wrong-identity, present), observed)
current is board q35-storage current-volume
assignment is current (volume, present)
mount is (3, assignment)
now is (volume, present, 3)
lost is (volume, gone, 3)
other-queue is (volume, replaced, 3)
region is (7, 3, 1048576, 2097152, 512, 512)
grant is board q35-storage volume-access
device is (volume, present)
grants is (
  board q35-root root-controller (Some controller),
  transport virtio-config transfer-limit (512, 4096, 254, 513),
  drivers gpt discovery-tickets (512, 4), overlap receipt, overlap remaining,
  board q35-storage storage-layout present, board q35-storage storage-layout gone,
  board q35-storage storage-layout replaced, remaining,
  assignment, current (unbound, present), current (volume, replaced),
  grant (device, Some (region, (7, 2048, 1, 1))),
  grant (device, Some (region, (4, 2048, 1, 4096))),
  grant (device, Some (region, (10, 2048, 1, 4096))),
  grant (device, Some (region, (5, 2048, 1, 4096))),
  grant (device, Some (region, (9, 2048, 1, 4096)))
)

# Inherit four descriptors. Open the same five-byte file twice.
# Duplicate fd 4 to fd 6. Only those two share an open description.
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
view is (7, 3, 1048576, 2097152, 13, 0, 5, 420, 2)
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
one-file is acquire (prepare one-id, Some (5, view, view))
one-answer is (copy-error is nothing, no-slot is false, lookup-error is nothing, selected is one-id)
one-slot is finish-open ((live, one-plan, report (acquired one-file)), (one-answer, codes))
one-ref is reference (one-plan, one-slot)
one-table is returned one-slot
one-files is updated (install (files, (one-file, one-ref)))
two-plan is allocate (one-table, (true, 32768))
two-id is opening two-plan
two-file is acquire (prepare two-id, Some (6, view, view))
two-answer is (copy-error is nothing, no-slot is false, lookup-error is nothing, selected is two-id)
two-slot is finish-open ((one-table, two-plan, report (acquired two-file)), (two-answer, codes))
two-ref is reference (two-plan, two-slot)
two-table is returned two-slot
two-files is updated (install (one-files, (two-file, two-ref)))
share is vfs descriptors slots-duplicate (two-table, (4, 0, true))
edit is vfs immutable-file ranges-prepare (two-files, (one-ref, vfs descriptors slots-releases share))
owners is vfs descriptors slots-range-report (vfs immutable-file ranges-report edit)
slot is vfs descriptors slots-return ((two-table, share, owners), codes)
confirmed is vfs descriptors slots-range-confirm (share, slot)
share-table is returned slot
share-files is updated (vfs immutable-file ranges-finish (edit, confirmed))

# The file fixture provides a confirmed first byte. Supply the
# second only through the board, block reader and ordered session.
process is (share-table, share-files)
command is vfs range-read request
alias-command is command (process, (initial-owners, (6, 4096, 2, nothing)))
separate-command is command (process, (initial-owners, (5, 4096, 2, nothing)))
selection is vfs range-read capture (process, (initial-owners, (4, 4096, 2, nothing)))
first is vfs immutable-file ranges-start ((share-files, Some 2), selection)
pending-read is vfs immutable-file ranges-await first
issuing is filesystems ext4-vfs delivery-source (pending-read, mount)
head is none append 97 append 98
checked is (share-table, share-files, Some (4096, head), mount)
mounted-finish is startup mounted-read finish
after-read : Function is { (updated-files, value) } updated-files
read-value : Function is { (updated-files, value) } value
begin is vfs immutable-file ranges-call
window is vfs immutable-file range-provider-request
inspect-access is startup volume-read access
review-reader is startup volume-read recheck
consume is startup volume-read complete
part is filesystems ext4 stage ((view, 0, head select-index (0 .. 1)), true)
initial-call is (issuing, pending-read, part)
pending-call is filesystems ext4-vfs drive-delivery (initial-call, mount)
access is inspect-access (pending-call, now)
unrelated is inspect-access (pending-call, (volume, present, 4))
installation : Function is { (hardware, selection) } hardware
read-range : Function is { (hardware, selection) } selection
block is drivers block-read selected-read (read-range access)
installed is installation access
port is transport virtio-block open-installed-port (installed, (0, 0))
call-of : Function is { (call, handoff) } call
held-of : Function is { (call, handoff) } handoff
released is transport virtio-block handoff-terminal?

# A missing or mismatched owner cannot take the port.
reader is transport virtio-block installed-reader (port, access)
check is (pending-call, volume, gone, 3)
other-reader is review-reader ((reader, unrelated), check)
cancelled is review-reader ((reader, access), check)
label is (7, 3, 7)
outcome is transport virtio-block reader-result
take is transport virtio-block installed-handoff
pending-result is take (reader, access)
withheld is consume ((pending-call, pending-result), now)
lost-answer is consume ((pending-call, pending-result), lost)
terminal is take (transport virtio-block reader-cancel (reader, label), access)
wrong-mount is consume ((pending-call, terminal), (volume, present, 4))
accepted is consume ((pending-call, terminal), now)
held-state : Function is { (source, state, root) } state
after-failure is vfs immutable-file ranges-progress (held-state (call-of accepted))
channel is transport virtio-block handoff-port
phase is transport virtio-block port-phase
replayed is consume ((pending-call, held-of accepted), now)
handoff is (
  drivers block-read block-request block,
  inspect-access (initial-call, now),
  access,
  unrelated,
  outcome (reader, label),
  outcome (other-reader, label),
  outcome (cancelled, label),
  inspect-access (call-of withheld, now),
  phase (channel (held-of withheld)),
  inspect-access (call-of lost-answer, now),
  released terminal,
  phase (channel (held-of wrong-mount)),
  (after-failure waiting, after-failure ready),
  read-value (mounted-finish (checked, call-of accepted)),
  phase (channel (held-of accepted)),
  released (held-of accepted),
  phase (channel (held-of replayed)),
  inspect-access (pending-call, other-queue)
)

# Exercise every publication and collection receipt in order.
open-session is transport virtio-block read-session
poll-session is transport virtio-block session-poll
step-session is transport virtio-block session-return
hold-session is transport virtio-block session-handoff
next-session : Function is { (state, buffers, publish, notice, collect) } state
need : Function is { (state, buffers, publish, notice, collect) } buffers
publication : Function is { (state, buffers, publish, notice, collect) } publish
notification : Function is { (state, buffers, publish, notice, collect) } notice
collection : Function is { (state, buffers, publish, notice, collect) } collect
provide is transport virtio-block buffer-supply
supplied is transport virtio-block session-supply
published-field is transport virtio-block session-publication
active-session is open-session (port, access)
first-turn is poll-session (active-session, access)
labels is provide (installed, (need first-turn, 34, 35))
supplied-session is step-session ((next-session first-turn, supplied labels), access)
turns is collect (0 iterate ({ i } i + 1) take-while ({ i } i < 24))
published-session is turns fold supplied-session { state, i } step-session ((state, published-field (publication (poll-session (state, access)), true)), access)
flags-turn is poll-session (published-session, access)
flags is notification flags-turn
suppressed : List Int is Entry (1, Entry (0, Empty))
notice-reply is transport virtio-block session-notice (flags, suppressed, true)
sent-session is step-session ((next-session flags-turn, notice-reply), access)
signal-turn is poll-session (sent-session, access)
signals is transport virtio-pci interrupt-bits (none append 3)
signal-reply is transport virtio-block session-signal (collection signal-turn, signals)
joint-session is step-session ((next-session signal-turn, signal-reply), access)
review-turn is poll-session (joint-session, access)
review-request is transport virtio-block recheck-request (collection review-turn)
review-reply is transport virtio-block session-configuration (collection review-turn, review-request)
receiving0 is step-session ((next-session review-turn, review-reply), access)
# Control, used index, head, length, table, available, header,
# reply and rearm. The four-byte little-endian length is 513.
collected-field is transport virtio-block session-collection
no-bytes : List Int is Empty
used-index : List Int is Entry (1, Entry (0, Empty))
zero-head : List Int is Entry (0, Entry (0, Entry (0, Entry (0, Empty))))
length-word : List Int is Entry (1, Entry (2, Entry (0, Entry (0, Empty))))
empty-fields : List List Int is Empty
used-fields is ((empty-fields append no-bytes) append used-index) append zero-head
seen-fields is ((used-fields append length-word) append no-bytes) append no-bytes
all-fields is ((seen-fields append no-bytes) append no-bytes) append no-bytes
receiving9 is all-fields fold receiving0 { state, data } step-session ((state, collected-field (collection (poll-session (state, access)), data, true)), access)
copy-turn is poll-session (receiving9, access)
pair-bytes : List Int is Entry (98, Entry (99, Empty))
pad is collect (0 iterate ({ i } i + 1) take-while ({ i } i < 8))
zeros is pad fold (none append 0 append 0) { bytes, i } bytes concat bytes
payload is pair-bytes concat (zeros select-index (0 .. 510))
copied-field is collected-field (collection copy-turn, payload append 0, true)

# Copy and publication each require a current board observation.
submit is startup volume-read accept
offer-copy is startup volume-read copy-offer
publish-read is startup volume-read publish
last-field is (pending-call, next-session copy-turn, copied-field)
returned-session is submit (last-field, now)
cancelled-session is submit (last-field, lost)
reclaimed is hold-session (held-of returned-session)
cancelled-handoff is hold-session (held-of cancelled-session)
completion is consume ((call-of returned-session, reclaimed), now)
finished is call-of completion
target is (share-table, share-files, finished)
copy-bytes is offer-copy (target, now)
actual is (share-table, share-files, copy-bytes, finished)
published is publish-read (actual, now)
refused is publish-read (actual, lost)
wrong is publish-read ((share-table, share-files, Some (4097, head), finished), now)
changed is publish-read (actual, other-queue)
delivery is (
  drivers block-read block-request block,
  inspect-access (call-of cancelled-session, now),
  phase (channel cancelled-handoff),
  released reclaimed,
  phase (channel (held-of completion)),
  released (held-of completion),
  inspect-access (finished, now),
  copy-bytes,
  offer-copy (target, lost),
  offer-copy (target, (volume, present, 4)),
  read-value refused,
  window (begin (after-read refused, (alias-command, Some 2))),
  read-value wrong,
  read-value published,
  window (begin (after-read published, (alias-command, Some 2))),
  offer-copy (target, other-queue),
  read-value changed,
  window (begin (after-read changed, (alias-command, Some 2))),
  window (begin (after-read published, (separate-command, Some 2))),
  signals, copy-check copy-bytes
)

(grants, handoff, delivery)

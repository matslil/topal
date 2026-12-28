# Reading a partition on the reference board

[TK-MAP-BLOCK-001 and TK-MAP-VIRTIO-001](linux-to-topal-mapping.md#devices-firmware-and-power)
separate the [device session](topal-kernel-architecture.md#tk-kernel-driver-001--devices-and-drivers)
from filesystem requests. A read of a few filesystem bytes can span
several device transfers. Only the exact requested bytes belong to
the filesystem. Preserve [Linux partition boundaries and virtio sector units](../knowledge/common/driver-frameworks.md#lk-driver-block-001--partition-reads-over-modern-virtio)
throughout.

## TK-BLOCK-READ-001

TK-DEC-450 uses a partition observation of device, generation, base
in bytes, length in bytes, logical alignment and effective transfer
limit in bytes. Its owner has checked the extent against the disk.
All labels, length, alignment and transfer limit are positive. The
base is nonnegative. Both ends must align. Round the transfer limit
down to a whole logical block. Require at least one block.

Accept a fresh ticket, partition-relative offset and count, and the
owner's available result space. Reject negative values, a count beyond
the space or an end beyond the partition. Empty reads through the
exclusive end complete immediately. Use exact arithmetic for all sums.
Plan one transfer at a time. Round the current position down and the
exclusive end up. Trim the aligned request to the effective limit.
Keep device, generation, ticket, absolute byte position and transfer
length together. The queue owner must separately reserve aligned staging
space and serialize the cursor.

TK-DEC-451 requires a completion for that exact transfer. An absent or
different identity cannot advance the cursor. On a matching completion,
distinguish success, I/O failure, unsupported operation and invalid
evidence. Only a successful, complete sequence of octets permits
slicing. Check the entire transfer, including bytes outside the slice.
Retain only the intersection with the requested interval. A failure
after partial success exposes no prefix. Deliver the result only to
the matching device, generation and ticket. Terminal states ignore
further replies.

## TK-BLOCK-TICKETS-001

TK-DEC-631 reserves a consecutive range of [read tickets](#tk-block-read-001)
for a single device lifetime. The owner supplies the device, generation,
next unused ticket and exclusive end of an interval that it controls.
Match the consumer's device and generation. Require positive identities,
a positive first ticket and a nondecreasing interval. Use exact arithmetic
independently of target word size.

The proposed first ticket and exclusive end must match the current
supply exactly. Accept a split anywhere from the first ticket through
the end. On success return those three boundaries as the receipt and
move the next unused ticket to the split. An empty prefix has an
explicit receipt. A full assignment leaves an empty supply. On a
missing proposal, crossed lifetime, stale cursor or invalid boundary
return the supplied state unchanged and no receipt. An invalid supply
remains invalid.

The owner serializes all users of that supply and retains only its
successor, even when the consumer cancels after assignment. It must
check that all files using one reservation belong to that lifetime.
The [ext4 decision](#tk-ext4-program-allocation-001) can then check
the receipt against the proposal for that same request. This pure
step cannot distinguish two owners presenting the same state, prevent
replay of a discarded state or publish a device command.

## TK-BLOCK-PROGRAM-QUEUE-001

TK-DEC-633 binds a [program allocation](#tk-ext4-program-allocation-001)
to a single [ticket supply](#tk-block-tickets-001). Before asking the
driver, check the current views and version order against the proposed
files. Take the device and media generation from the first checked
view. Require the same pair on every file, including a file needing
no new tickets. Use the media generation, independently of inode
generation or mount identity. A mixed pair requires separate device
ownership and cannot use this operation.

Carry that device and generation with the three boundaries through
both request and receipt. The driver applies the same supply and
prefix checks as for an individual reservation. A refusal preserves
the supply and gives no receipt. At confirmation derive the request
again from the allocation and current views. Require an actual receipt
matching all five numbers, even for an empty prefix. Withhold all files
on disagreement. A failed confirmation after a successful reservation
does not undo the driver's advance.

Only callers already controlling the interval may use the shorter
boundary check on its own. The live owner must still protect the
request and receipt, pin the device and serialize the cursor.

## TK-VIRTIO-BLOCK-001

TK-DEC-452 accepts a bound storage session and a partition observation
from the same device generation. Both use sectors for capacity and
partition location. The session supplies the validated logical block
size and a byte limit derived from the queue, segment and staging
constraints. This adapter accepts a positive limit below 2³² bytes
for one transfer. Apply the disk bound in sectors before converting the
partition to bytes. Preserve the protocol's 512-byte unit even for a
4096-byte logical block. Translate only whole, nonempty transfers.
Bind the reply to its original range before returning a byte position
to the portable reader. Preserve the three defined outcomes separately.
Unexpected status or missing status for a returned operation is invalid.

## TK-VIRTIO-PCI-001

TK-DEC-739 walks the [modern PCI capabilities](../knowledge/common/driver-frameworks.md#lk-driver-pci-virtio-002--modern-block-transport)
of one supplied function. Keep its positive device identity and
lifetime with the segment, bus, slot and function. Match every
little-endian dword to the pending offset and original owner.
Check the block identity, status capability flag and normal header
before following the low byte of the list pointer. Use aligned
links in the conventional 256-byte header area starting at byte 64.
Reject a repeated or overlapping structure and an extent past the
end. Count the header dword for unknown non-vendor capabilities and
the full declared extent for vendor capabilities. Reserve the full
twelve bytes of an MSI-X capability without inspecting its payload.

Follow the links in order, even when offsets decrease. Read only
the standard prefix of supported region capabilities and the extra
notification multiplier. Record the gateway position without reading
its data window. Skip unrelated capabilities and reserved BARs.
An invalid word, unsupported identity, mismatched response or extra
input after completion invalidates the walk. A zero link ends the
list. Partial results cannot identify a layout.

This is [source policy](../../docs/systems-profile.md#devices-and-dma)
over observations. A provider must own the function, guarantee a
stable lifetime and serialize the actual transactions. This does
not change the pinned entropy device discovery protocol.

TK-DEC-740 selects a layout for the configuration gateway profile.
Bind the bus owner's supported BAR capacities to the exact function
and lifetime. Reject duplicate or invalid BAR numbers and lengths
outside the positive unsigned 64-bit range. Keep the first usable
instance of each of the five types in list order. Require all four
register regions to fit their BAR and the 32-bit relative gateway
range. Selected regions on the same BAR must be disjoint.

| Region | Alignment in bytes | Minimum bytes |
| --- | ---: | ---: |
| Common through the queue addresses | 4 | 56 |
| Notification without notification data | 2 | 2 |
| Interrupt status | 1 | 1 |
| Block configuration through capacity | 4 | 8 |

Accept a zero notification multiplier or an even power of two.
For queue zero, require an unsigned 16-bit notification offset.
Multiply exactly and check the whole two-byte field against the
selected region. Return only the gateway position, BAR, relative
extent, displacement and width. A register operation still needs
the provider and the appropriate queue phase. Recheck the device
configuration length against negotiated fields before using them.

TK-DEC-786 projects the [running read sequence](#tk-virtio-config-001)
onto the current function's selected regions. Keep the controller
and regions together. Select only the specified common fields and
block words, using each field's own width and region bound. Withhold
the entire list on any invalid selection. Never include the
read-to-clear interrupt region or a notification write. Use the same
regions to resolve the reported notification offset after the sample.
Only the effective notification field must match the installed one.
The provider keeps this layout stable for the function's lifetime.

TK-DEC-781 selects a [single status byte](../knowledge/common/driver-frameworks.md#lk-driver-pci-virtio-003--pci-interrupt-status)
only on evidence that MSI-X is disabled for this function and
lifetime. Require a checked queue-zero notification field in the
same layout. Return the controller, that field and the relative
status field together so the board can match its installation.
Use the gateway, BAR and extent with displacement zero and width
one. Decode the provider's single observation into independent
queue and configuration indications. Reject missing or additional
bytes and reserved bits in this profile. A clear byte supplies
neither indication. Never reread for confirmation. A provider
must serialize this destructive read and retain the result for
both consumers.

TK-DEC-741 binds the selected block configuration extent to the
[Q35 root function](#tk-x64-q35-root-001) before feature negotiation.
Match the whole function observation again. Select segment zero
and the manifest root address. Pass the positive device identity,
lifetime and actual configuration length to [feature selection](#tk-virtio-config-001).
Require the offer and acceptance on that lifetime. Keep the length
with the proposed and accepted features. Use it for both the field
plan and the sample. A short region can contain both capacity words
and still lack a negotiated optional field. Withhold the entire
sample in that case. No device name or disk capacity follows from
PCI selection alone.

TK-DEC-797 binds the [ordered exchange](#tk-virtio-config-001) to
one selected PCI layout. Take the controller, common region and
configuration gateway from the same function and lifetime. Keep
the ordinal and full relative field for every operation. Permit
only byte status access, selector writes, device word reads and
driver word writes. Preserve invalid reports as a failed exchange,
never as a shorter prefix. A relative field alone cannot establish
which operation is due or authorize it.

TK-DEC-800 retains that same site for [queue discovery](#tk-virtio-config-001).
Resolve common and block fields in their respective selected regions.
Require the exact controller, gateway, BAR, base, extent, displacement
and width on return. Operation 19 alone can propose a write, and
only of zero to the common queue selector. Preserve every observation
position, including a failure. Never treat a missing or rejected row
as evidence that the controller supplied a shorter valid sequence.

TK-DEC-808 projects a [prepared part](#tk-virtio-config-001) onto
one [common field](../knowledge/common/driver-frameworks.md#lk-driver-block-005--split-queue-storage)
on the same device lifetime. Retain the controller, queue key,
role, label, buffer offset and complete relative field. A successful
report must match the pending proposal exactly. The provider owns
the representation and any required width decomposition. An
individual access, ordinary integer store or empty report cannot
confirm a reference. This block path uses three separate buffers.
The pinned entropy path retains its single control buffer layout.

TK-DEC-804 resolves [block activation](#tk-virtio-config-001) in the
same common region. Allow byte reads of status and generation and
two-byte reads of selector, size and enable state. The two possible
writes are enable 1 at step 36 and status 15 at step 42. Apply the
same access checks to requests and reports. Retain the complete
controller and field until both match, including the gateway and
region bounds. The configuration owner checks read order and values.
No projected field authorizes access by itself.

TK-DEC-742 checks queue discovery against the same PCI layout
before sizing the transfer. Require a usable notification field
on the reported queue. Keep the controller and configuration extent
with the queue count, selected index, maximum size and enable state.
The [Q35 profile](../labs/qemu/x86_64/manifest.json) expects one
queue, index zero, 256 entries and an initially disabled queue.
Recheck the board address, device, lifetime and length against the
original selection. Plan only against stable limits on that device
and lifetime. Keep the existing separate enable and ready readbacks.
The provider must keep the layout stable throughout that lifetime.

TK-DEC-752 keeps the checked notification field in the same queue
report as the controller and geometry. Retain the gateway position,
BAR number, region start and length, displacement and field width
in the [board assignment](#tk-x64-q35-root-001). Recheck the whole
field before starting or publishing a scan. A zero multiplier can
give the same field for different queue notification offsets. Compare
the effective field in that case. Its presence does not authorize
a register operation.

## TK-VIRTIO-CONFIG-001

TK-DEC-522 selects the read protocol from a modern PCI block
[feature offer](../knowledge/common/driver-frameworks.md#lk-driver-block-003--negotiating-a-storage-session).
The provider has bound a positive device identity and lifetime,
completed reset and observed acknowledgement and driver status
(3). Require version 1. Require the platform access offer to match
the provider's qualified mode. Preserve it when offered. Accept
offered size, segment count, read-only and block size features.
Leave multiqueue, packed rings and indirect descriptors unselected.
The owner confirms the exact selection for the same lifetime and
checks status 11 including feature acceptance. The read-only path
never issues writes, even on a writable disk.

TK-DEC-796 derives the offer and acceptance from an ordered
[feature exchange](../knowledge/common/driver-frameworks.md#lk-driver-block-003--negotiating-a-storage-session)
on one newly reset, exclusively bound function. Start with a
zero status read. Check separate writes and readbacks of 1 and 3.
Select and read the two device words in low then high order.
Use the existing offer policy before proposing any driver word.
Select and write each driver word, then write status 11 and require
an independent read of 11. Never infer acceptance from a write.

Match the device, lifetime, ordinal, common displacement, width,
direction and observed value at each step. A request for a read
has no output value. A write report must confirm the proposed
value. An incomplete history yields at most the next operation.
Invalid histories and reports after completion withhold both the
operation and the result. The provider owns reset, serialized
transactions, fresh reports, error reporting and retirement on
failure. A new attempt requires a new lifetime. These decisions
do not grant device access or establish queue readiness.

TK-DEC-523 plans only the negotiated 32-bit observations. Require
room through the last requested field and tolerate extra space.
Keep the exact offset sequence with the delivered little-endian
words. Reject a changed identity or status. A changed eight-bit PCI
configuration generation discards the entire sample and reports
the need for a new observation. Never retry inside the decoder.
Combine both capacity halves before checking alignment. Require
positive capacity and a power-of-two logical size of at least 512,
defaulting to 512 if absent. Default to one data segment or use
one for a reported zero count, as Linux does. An absent byte limit
leaves the provider and protocol bounds in force. A negotiated
zero byte limit cannot carry a read.

TK-DEC-799 continues the [feature exchange](../step-4-root-block.md#checking-the-feature-exchange)
at operation 16. In the single-queue profile require status 11,
read the initial generation and require one queue. Select zero and
read it back before checking the depth, disabled state and 16-bit
notification offset. Read the device words in negotiated order.
Finish with generation and status. The only output is a two-byte
zero to the queue selector. Match each report to the next ordinal,
region, displacement, width and direction. An incomplete sequence
can request one operation and cannot yield a sample.

On a generation change discard the sample and signal the need for
fresh observations. Extra reports invalidate the attempt. A stable
result supplies generation, depth, notification offset and the
original words together. It still needs geometry, PCI and board
checks before requesting storage. Only the provider can serialize
the selector and establish that the reports are fresh.

TK-DEC-785 checks a [running queue](../knowledge/common/driver-frameworks.md#lk-driver-block-003--negotiating-a-storage-session)
without repeating negotiation or enabling it again. Derive the
read sequence from the selected features, region length and original
device words. Require status 15 and the original generation before
and after the sample. In between, check that the only queue is
selected, unchanged in size and enabled. Obtain its notification
offset and read exactly the negotiated device fields. Match each
region, displacement, width and value in order. Only a complete
match can supply the 16-bit notification offset for separate
[field comparison](#tk-virtio-pci-001). The provider must serialize
queue selection and report fresh, ordered little-endian reads for
the current function and lifetime. Abandon the check on a failed
read or changed prerequisite. No part of a failed sample is reusable.

TK-DEC-524 plans queue zero from an initially disabled split queue.
Reserve two entries for the 16-byte header and status. Cap the
number of data segments by both remaining entries and the device
count. Bound one segment by the device, provider and 32-bit field
limits. Require a single segment to accommodate a 20-byte identity.
Limit data by the segment product, available writable bytes less
one, and 2³² less 17 for the whole chain. Round down to a whole
logical block and require at least one. Keep the unrounded bounds
for checking each request. Represent a split as the number of full
segments before a final nonempty segment, their size and the final
size. A multiple ends with a full segment.

TK-DEC-793 makes `transfer-limit` the queue's single calculation
of that whole-block maximum. Given a block size, segment size,
data slot count and writable space, return zero if one block fails
`transfer-fits?`. Otherwise take the smallest byte budget and round
down. The queue checks the separate identity requirement even when
the product of smaller segments would hold a block. This calculation
alone cannot validate negotiated geometry or authorize a transfer.

TK-DEC-795 checks this same calculation as an isolated
[word count](immutable-file-description.md#tk-vfs-read-count-001).
The result fits a word even when the intermediate segment product
does not. For a nonnegative byte count, subtracting its own
[Euclidean remainder](../../spec/numbers.md#topal-num-int-modulo-001--euclidean-integer-modulo)
cannot make the result negative. Require the exact same local,
prove the divisor nonzero and budget both operations before using
that fact. Keep the evidence separate from driver publication.

TK-DEC-744 derives the [three storage requirements](../knowledge/common/driver-frameworks.md#lk-driver-block-005--split-queue-storage)
from the selected queue depth. Keep device, lifetime, configuration
generation, queue zero, depth and positive translation domain
together. Request the descriptor table, available ring and used
ring in that order. Each request specifies the role, exact usable
bytes and required alignment. A provider can allocate more space
privately. The plan carries no address or allocation authority.

TK-DEC-745 makes the PCI planner return a population in progress.
Offer one part at a time. A receipt records successful publication
for exactly that key, role, byte count and alignment. Keep a distinct
positive buffer label for each receipt. A missing part withholds
enablement. An out-of-order, duplicate, mismatched or extra receipt
invalidates the population. Only the complete sequence can proceed
to the enable readback. A failure cannot authorize buffer reuse.

TK-DEC-807 checks a [prepared buffer](../step-4-root-block.md#checking-a-prepared-buffer)
before proposing publication. Require the exact next requirement,
a fresh positive label and confirmation of zero initialization and
device ownership after preparation. These are separate observations.
Keep the queue key, role, label and offset zero within that part.
The three parts use distinct buffers. Only a subsequent publication
receipt can advance the population. The provider retains the actual
buffer and its ownership on a missing or inconsistent report.

These labels distinguish observations in the hosted model. Only
the [device provider](../../docs/systems-profile.md#devices-and-dma)
can establish actual disjoint storage, zero initialization, ownership,
visibility and publication of each opaque reference. It must keep the
buffers live through use and reclaim them on failure or shutdown.

TK-DEC-525 requires a separate queue enable readback at status 11,
then confirmation of status 15 before exposing the session to
[message selection](#tk-virtio-message-001). Recheck device,
lifetime, queue index, size and configuration generation at both
boundaries. Retain the same limits for the session's entire life.
The owner must close admission on reset, removal or configuration
change and drain outstanding requests before replacing the session.

TK-DEC-803 derives those confirmations from individual common-field
reports for a [published block queue](../step-4-root-block.md#confirming-block-queue-activation).
Reserve ordinals 31 through 48 after the longest possible survey.
Require all three publication receipts before even requesting status.
Verify that the surveyed queue is still disabled, request enablement,
then require readback and the same selector, depth, generation and
accepted status. Only then request DRIVER_OK. Confirm the same queue
and generation between two reads of ready status. Each step matches
ordinal, field, width, direction and value. A mismatch ends this attempt.
The owner must retain the buffers until it can prove quiescence even
when a write succeeded and its subsequent read failed.

The values describe observations and decisions only. The
[device provider](../../docs/systems-profile.md#devices-and-dma)
still owns ordered transactions, visibility and buffer lifetimes.
The PCI rules apply equally to x86-64 and arm64. Other transports
must supply their own generation width and access contract.

## TK-VIRTIO-MESSAGE-001

TK-DEC-518 represents [modern split queue messages](../knowledge/common/driver-frameworks.md#lk-driver-block-002--read-and-identity-messages)
as ordinary values. The queue owner supplies a negotiated session
and available writable space. Before proposing a read, recheck the
byte reader's device, generation, ticket, logical alignment, transfer
limit and disk bounds. Keep its absolute byte key and corresponding
sector key together. Require space for all data and the final status.
Encode a 16-byte header with zero reserved word and the complete
64-bit starting sector. Return the writable size separately. Neither
the private sector key nor the data length occupies header bytes.

TK-DEC-519 compares the queue owner's returned key with the command
before interpreting any reply. A missing or unrelated key leaves
the read pending. For a match require the used length and the copied
byte count to equal the offered writable size. Missing, short or
excess evidence terminates this read as invalid, even if a buffered
byte looks like success. Only status zero supplies the preceding
bytes to the [reader](#tk-block-read-001), which checks every octet
before releasing a slice. Preserve I/O and unsupported errors and
discard all data on any error.

TK-DEC-520 requests identity on a separate positive ticket. Use type
8, sector zero and 21 writable bytes. Reserve the private pair of
zero sector and zero count for this command. Reads always have a
positive count, even at sector zero. Supply the initial identity
buffer with 20 zeros and a status sentinel of 255. Require exact
completion and successful status before removing only trailing NULs.
Reject non-ASCII bytes and nonzero data after padding. Keep the
device, generation and ticket with the result. A failed or missing
identity cannot select a disk.

TK-DEC-521 binds that result to the original PCI observation and
identity ticket before [Q35 selection](#tk-x64-q35-root-001).
Use the same binding and session for the whole disk and the verified
partition. No read is implied by identifying a disk.

These decisions apply above the device provider on either x86-64
or arm64. The owner must reserve independent header and writable
storage, initialize status to 255 before each use, preserve the
command until completion and retire it exactly once. It must reclaim
ownership before supplying copied bytes and invalidate outstanding
commands on reset. A pure value grants no authority. Live negotiation,
publication, ordering, cancellation, reclamation and other queue
formats remain outside these comparisons.

## TK-VIRTIO-PORT-001

TK-DEC-526 gives the initial root reader a serialized
[split queue](../knowledge/common/driver-frameworks.md#lk-driver-block-004--associating-split-queue-completions).
Use one current state per lifetime. Open only on a fresh ready queue
with both indices zero. Retain the session, configuration generation,
depth, segment bounds and writable space together. Recheck the
power-of-two constraints on depth and logical block size at this
boundary. Admit an identity or read command only when idle. Hold the
complete command, including the original reader ticket, across every
subsequent transition.

For completed count N, use slot N modulo depth and head zero for
the one chain. Distinguish the old index N modulo 65536 from the
next index (N + 1) modulo 65536. The private owner identifies this
submission by device, lifetime, configuration generation and full
ordinal N + 1. This ordinal can distinguish successive transfers
of one read even when they share a ticket. It never goes on the
wire. The owner must use a fresh lifetime when restarting a queue.

TK-DEC-812 binds an [installed port](../step-4-root-block.md#keeping-the-installation-between-commands)
to the domain and three distinct positive queue labels supplied
at opening. Require both indices zero and the same session and
budget checks as for an unbound port. Keep the binding through
refusals, inquiry consumption, each sector window, empty reads and
completed device errors. Select buffers only in that domain and
require all three labels in their original roles before construction.
Use ordered completion for every command on this port. Neither a
whole publication receipt nor an untracked construction can replace
those steps. Other owners may still open an unbound port when they
establish publication and completion separately. The binding is
evidence about provider observations. Exclusive access and actual
buffer identity remain obligations of the device provider.

TK-DEC-813 checks the [current installation at handoff](../step-4-root-block.md#matching-the-port-at-handoff).
For a bound inquiry or logical read, compare the complete session,
queue budget and ordered set of control labels again before taking
the result. This check covers the interval between the last copy
and consumption. An unbound port cannot establish a match. On loss
or mismatch withhold the observation and leave the original state
with its owner. On a match require the usual inquiry key or full
reader selection. Retain the actual successor even when a read
failed and requires retirement. Only take a terminal result once.

TK-DEC-527 proposes the header, writable size and segment split
from the retained command. Move to outstanding only on confirmation
of that proposal after publication. Ignore another submission's
receipt. A receipt for the current submission with a different
slot, index, head or segment split closes admission for recovery.
The owner tags each observation of the used ring with the private
submission identity. A different identity cannot advance the operation.
An unchanged used index leaves the command outstanding, regardless
of any old slot contents. Only one step is possible. Require the
expected slot, chain head and complete writable length. A matching
observation with impossible progress or malformed completion stops
the queue. Do not select any payload in that state.

TK-DEC-763 selects each [direct descriptor](../knowledge/common/driver-frameworks.md#lk-driver-block-006--direct-descriptors)
from the prepared order and matching private token. Start at header
index zero, continue through the exact data split and end with the
one-byte status. A full last segment needs no empty successor.
Each selection gives the table byte offset, buffer role, offset and
length within that buffer and the eight bytes after the reference.
Keep the header and writable reply in distinct buffers. Within the
reply, the status immediately follows the last data byte.

The [provider](../../docs/systems-profile.md#devices-and-dma) must
bind each reference from a compatible CPU-owned buffer, validate
the entire selected span and preserve device and domain identity.
No address is a source value. These fields authorize no access.
Reject indices outside the chain and stop selecting fields after
publication, cancellation or failure.

TK-DEC-769 checks the two parts of such a binding against the
[declared buffers](../../src/topal-semantics/src/systems.rs).
The table must accommodate an aligned eight-byte field. The other
buffer must contain the entire nonempty descriptor span, including
the case of a one-byte status at its last offset. Check both
identities and the shared device and translation domain. Check
integer fields against the buffer's guaranteed alignment, size and
the width of the value. These tests of layout cannot prove allocation
freshness, physical separation, authority or publication order.

The [alignment](../../docs/layouts.md) constrains the start of the
buffer. Its usable extent stops at the requested byte count. For
example, the [used ring](../knowledge/common/driver-frameworks.md#lk-driver-block-005--split-queue-storage)
needs 2054 bytes aligned to four bytes. A provider can reserve
additional space privately. No field may extend into that space.

TK-DEC-770 requests two fresh zeroed buffers from the provider
while the order is prepared. Carry the submission token, positive
translation domain and entire command key with both requirements.
The device reads the 16-byte header. Request eight-byte alignment
so the CPU can construct the sector field as one integer. The device
writes the reply, including its final status byte. Byte alignment
suffices for that buffer. Use the same rule for each transfer of
a logical read. The queue owner must supply the actual domain and
keep both labels separate from all live storage.

TK-DEC-771 pairs a provider's original request and two positive
buffer labels with the current installation. Before returning any
stores, compare the session and queue bounds with the prepared
order. Recompute the request in the installed domain. Compare
the whole receipt, including the ticket, sector and ordinal.
The three control labels and two message labels must all differ.
The domain and buffer labels occupy separate namespaces.

Propose the header type, reserved word and sector as little-endian
integer stores of widths four, four and eight. Set the status byte
to 255 before publication. Require a freshly cleared identity field
even when the previous command also requested identity. The owner
must use the actual current installation, serialize access and
prove disjoint CPU-owned memory for every operation.

TK-DEC-772 uses the same chain selection for descriptor bytes and
provider operations. Select the table, header or reply by label.
Give the provider the table offset, target offset, eight-byte
reference width and complete span. Follow each binding with
the length, flags and successor. Only after constructing every
descriptor may the provider apply the two available-ring stores.
The source selectors are repeatable observations. The owner must
track completion and enforce the ordering and visibility rules.

TK-DEC-774 gives the serialized owner an incremental publication
path. On a matching supply, retain the order and all five buffer
labels with the domain and a zero-based operation number. While
building, offer only the current operation. Recheck the installation
on selection and acknowledgement. The whole-chain receipt used
by providers that already completed publication cannot advance
a construction in progress.

First require the provider to confirm exclusive CPU access to
the fresh header and reply, descriptor table and available ring.
Require the used ring to be ready for device writes. An installation
receipt alone establishes none of these facts. In particular,
the owner cannot infer CPU ownership from an idle queue.
After the four message stores, apply each descriptor's private
reference binding and three integer stores in order. Prepare
header and reply before the table. Write the available head,
require visibility of the table and head before the index store,
then require device visibility of the available ring. Only the
last confirmation establishes publication. Notification and
completion remain separate.

Keep the submission, command key, buffer identities, operation
number and exact action together in the provider receipt. Ignore
a different submission on the same live installation. A failure,
missing installation or inconsistent receipt for this submission
breaks the queue. Close or failure retains the original drain key.
The owner must keep the actual capabilities and completed prefix
through recovery. Immutable receipts cannot revoke a copied state,
authenticate a provider or prove that a hardware operation happened.

TK-DEC-776 separates the published chain from the wait for
completion. After incremental publication require one ordered
[suppression observation](../knowledge/common/driver-frameworks.md#lk-driver-block-008--available-buffer-notification)
from the installed used ring. Only an authorized provider with a
valid observation mechanism can supply this evidence. A published
chain grants no CPU access to a device-owned buffer.

Require offset zero and two little-endian bytes. On one, skip
notification. On zero, await a successful queue-zero notification.
Hold the submission and installation through both decisions.
Reject a malformed report or changed installation for the current
order. A different token on a live installation leaves the decision
pending. Only after resolving notification may the owner consume
completion evidence. Providers reporting a whole publication
through the older receipt must already have resolved notification.

TK-DEC-779 lets the owner require individual completion operations
when it starts construction. Retain the command, domain, three queue
labels and both message labels until release. Once selected, the
aggregate control and payload receipts cannot advance this order.
Resolve notification first. For every completion operation compare
the current installation and the whole receipt, including the
submission, command, five labels, operation number and action.
Ignore another submission only while this installation remains
current. Reject a failed or inconsistent report for this submission.

Require an acknowledged queue signal and a separate return of the
used ring to CPU ownership. Check its [two-byte index](../knowledge/common/driver-frameworks.md#lk-driver-block-007--split-ring-fields)
first. At an unchanged index prepare that ring for the device again
before waiting for another signal. Keep increasing the receipt
number. No step polls or retries on its own. On a single advance
check the head and writable count as separate four-byte fields
at the selected slot. Reject any other advance.

Only then accept separate ownership returns for the table,
available ring, header and reply. Prepare the used ring again and
require an exact copy of the CPU-owned reply including status.
No other operation carries bytes except the three field reads.
Until that copy, withhold all data. Keep the original drain key
on cancellation or failure. As required by the [systems profile](../../docs/systems-profile.md#devices-and-dma),
the provider needs bounded signal handling, exclusive ownership
and visibility for each return, including a spurious signal.
This policy cannot by itself establish any of those prerequisites.

TK-DEC-783 retains both [interrupt indications](#tk-x64-q35-root-001)
when the owner supplies a sampled signal. Require the exact signal
receipt and current installation. A clear sample starts a new
numbered wait. A queue indication alone requests return of the
used ring. On a configuration indication require a separate
confirmation that the original configuration and installation
are still valid. Keep any queue indication through this check.
With that indication, request return of the used ring after
confirmation. Otherwise start another numbered wait. The owner
must revalidate the original stable configuration, including its
generation and feature-dependent fields. An unchanged generation
alone is insufficient. A changed or unverifiable configuration
breaks the order and leaves the original drain obligation.

TK-DEC-787 binds that separate confirmation to the submission token,
installation labels, queue, request buffers, operation number and
saved queue indication. Only a pending configuration operation
exposes this request. Require a matching receipt and the current
installation at the port or byte reader. A generic successful action
with empty bytes cannot discharge the configuration obligation.
Missing or mismatched evidence for the current operation retains
the drain key and withholds any prefix already read. As with other
collection work, ignore an unrelated submission's work while the
installation remains current.

TK-DEC-764 returns the descriptor count and two [available ring fields](../knowledge/common/driver-frameworks.md#lk-driver-block-007--split-ring-fields)
only for the prepared token. Use consecutive descriptors starting
at zero. Write the head to the slot for the current ordinal before
publishing the incremented index at byte two. Both writes use the
same saved position as the publication receipt. The provider owns
visibility, ordering and notification. Calculating the fields alone
cannot advance the port or satisfy the receipt.

TK-DEC-765 takes [used ring observations](../knowledge/common/driver-frameworks.md#lk-driver-block-007--split-ring-fields)
after the provider has made the queue control fields available to
the CPU. First check the token and two index bytes at offset two.
Only one step forward selects an eight-byte entry. Read that field
after the provider has established visibility. Keep the original
index observation and token with the entry. Recheck both against
the posted order when applying it. Ignore a stale token or stale
slot data at an unchanged index. On progress require the exact byte
offset, head and full writable length. A malformed observation for
this order breaks the port and leaves the drain obligation intact.

TK-DEC-528 requires a separate return of buffer ownership before
decoding any copied bytes. Accept exactly the confirmed count for
the same submission. Route identity and read replies through their
[original decoders](#tk-virtio-message-001) using the retained key.
Keep the reply until its owner confirms consumption. Advance the
full count exactly once and only then allow the next request.

TK-DEC-748 consumes the reclaimed identity and returns the successor
port with the observation. Match the session, inquiry ticket and
full submission token before advancing. Preserve the port without
an observation for an unrelated selection, a premature call or a
wrong token. Consume a matched error once and withhold the serial.
For success carry the original queue budget, including configuration
generation, with the session and identity. The [board](#tk-x64-q35-root-001)
requires that budget and the complete session on the reserved
inquiry before offering the first partition scan.

TK-DEC-529 closes admission on cancellation, configuration change,
reset, removal or a broken completion. Discard any undelivered
payload. While an operation exists retain the private submission
identity and original command key for the owner to drain. For a read,
match the original byte request, including start and length, to the
pending transfer. Cancel only that transfer's reader and discard its
entire partial output. Report a broken completion as an invalid reply
even if a cancellation follows. An identity inquiry has no read to
cancel. Require confirmation that the owner handled the affected
request, the device is quiescent and all buffers for that submission
have been reclaimed before forgetting it. Never reuse that queue.
Stopping an idle port closes admission only. It gives no evidence that
the provider has reclaimed the queue itself.

TK-DEC-789 gives an ordered submission a separate
[teardown sequence](../knowledge/common/driver-frameworks.md#lk-driver-pci-virtio-004--stopping-a-live-block-queue).
After cancellation or failure, retain its original device, lifetime,
generation, ordinal, command key, domain and all five buffer labels.
Require a positive finite allowance for status reads. Stop new signal
delivery, request device reset once, and observe status through the
same provider until zero or exhaustion. A write acknowledgement
cannot replace a read. Only then drain outstanding accesses and
callbacks, settle the owner's request, retire the used and available
rings, retire the table and finally retire the reply and header.
Each retirement requires the provider to account for the actual
ownership state, regain exclusive CPU access if necessary, remove
references and release the corresponding allocation exactly once.
The provider must keep the original resources reserved through these
steps even if the current discovery or configuration check fails.

Match the entire pending operation. An unrelated or duplicate
receipt cannot advance it. Failed work, a malformed reset result
or exhausted reads leave the failed step and original drain identity
available for recovery with no automatic retry. Neither a second
close nor the aggregate stop confirmation can discard this evidence.
The aggregate path remains for submissions without ordered buffer
tracking. Serializing actual provider actions and enforcing a time
limit remain owner obligations.

TK-DEC-790 binds each reset result to the original cleanup action.
Only the reset write and status reads expose a request. Carry the
submission, command, controls, queue zero, header, reply, cause of
shutdown and remaining read allowance. Number the write zero and
the status reads from one. Require the exact request with each
reported byte. Even two zero bytes have different meanings here.
An observation for the wrong operation cannot establish reset.

Pure state transitions rely on a serialized owner. They cannot
prove publication, prevent copying an old state, authenticate
hardware observations or establish reclamation by themselves.
The [provider](../../docs/systems-profile.md#devices-and-dma)
must separately enforce visibility and linear ownership on x86-64
and arm64. The [earlier control check](bounded-virtio-used-ring-validation.md)
covers one entropy completion and provides no block I/O evidence.

## TK-VIRTIO-READER-001

The [byte reader](#tk-block-read-001) owns alignment and slicing.
The [port](#tk-virtio-port-001) owns the outstanding command.
One driver operation connects them for the entire requested range.
As with the port, the caller serializes access, pins the selected
region and assigns a fresh positive ticket within the lifetime.

TK-DEC-530 selects the next piece from the original validated region,
request and number of bytes already gathered. Start at zero. A later
piece must start at a transfer boundary measured from the first
aligned device byte, using the rounded transfer limit. Stop at the
requested end. Ask the same byte reader to handle just that piece,
preserving the ticket. Its device request must equal the corresponding
request of the unsplit byte reader. An empty request needs no piece.

TK-DEC-531 admits a selected read on an idle port. Require the device,
lifetime, logical size and transfer limit of the current session.
Check the entire region against disk capacity and the complete read
against the region and result budget before reserving any command.
A valid empty read finishes without consuming a submission ordinal.
A refusal returns the original port unchanged. Once admitted, keep
the original selection and private prefix with the port. Expose only
the current publication proposal and frame to the provider.

TK-DEC-532 passes publication, control and buffer observations through
the existing port transitions. On a matching buffer return, complete
the corresponding piece through the byte reader. Consume that reply
once and immediately reserve the next piece if one remains. On the
final piece deliver only the original region, ticket, relative offset,
count and complete bytes to the matching owner. Never expose a prefix.
Keep the port unavailable to other callers until the owner takes the
result. Preserve I/O failure and unsupported status separately.

TK-DEC-766 permits the reader to take [used ring fields](#tk-virtio-port-001)
directly. Select an entry only on the active transfer. Route the
observed fields through the same port that holds the command and
prefix. Advancing to the next transfer changes the token and slot,
even when head, length and reader ticket are unchanged. A failure
on the second transfer must withhold the bytes of the first.

TK-DEC-533 makes cancellation and broken observations terminal for
the whole operation. Discard gathered bytes and preserve the port's
drain obligation. A complete device error reply can be consumed
normally. A broken port requires the existing drain protocol even
after the reader has accepted the error. A late observation cannot
revive a cancelled operation or change a completed result.

TK-DEC-757 lets the owner collect a report and acknowledge the
same reader in one call. Use a single selection for both decisions.
Only a matching terminal read releases a port. A device error,
broken command or cancellation releases the actual successor with
its remaining obligations and no delivered bytes. While waiting,
keep the reader. A caller with another selection gets neither
data nor the port. The owner still consumes a terminal result once.

TK-DEC-767 accepts the original used index and entry bytes in
`reader-ring-transfer`. Share the publication, control and
reclamation transitions with `reader-transfer`. Apply each
observation only to its own token. On missing progress or a stale
token, retain the actual phase and require the remaining observations
separately. A later receipt cannot supply a missing earlier one.

TK-DEC-538 allows a serialized owner to hand over observations
from one transfer together when it already holds all three records.
Start only with a prepared command. Preserve the separate submission
keys for publication, used entry and buffer return. Apply the same
three port transitions in order. Never infer one receipt from another.
A broken port ignores further observations and only buffer return
can provide bytes. Let the reader inspect the resulting port once.
A stale observation can leave the operation partly advanced. Continue
from that phase through individual events. A broken observation still
requires drain. No receipt in the group can apply to a second command,
which can first become prepared on the last event. The provider must
still establish actual publication, completion and return separately.

TK-DEC-775 lets the reader use [incremental publication](#tk-virtio-port-001)
on each transfer. Keep the range and accumulated prefix private
while building. A new sector needs its own buffer supply even if
the application ticket is unchanged. After the final confirmation,
accept the used fields and ownership return through their ordinary
events. A build failure invalidates the logical read and discards
its prefix. Cancellation still requires the current read owner.
In both cases keep the affected submission for the drain protocol.

TK-DEC-780 selects [ordered completion](#tk-virtio-port-001)
for the entire byte request at admission. Use the same selection,
geometry, bounds and empty-read rules as the aggregate reader.
Every sector window must start with a fresh matching supply.
Withhold both individual and grouped aggregate events even while
the next command is only prepared. Recheck every collection
receipt on the current port. Only the matching final copy can
contribute bytes to the private prefix or finish the read.
Discard the prefix on any failure or cancellation. Keep device
errors distinct from a broken queue. Only a terminal result for
the matching selection can release the successor.

TK-DEC-792 lets the scheduler withdraw an active read by its
complete selection. Match the region, ticket, offset, count and
result allowance before discarding the private prefix. A mismatched
view with the same ticket leaves the original read unchanged.
Withdrawal cannot replace an existing terminal result.

On accepting a cancellation or invalid transfer, use that same
selection to start [ordered retirement](#tk-virtio-port-001) for
the current submission. Preserve the actual sector key, ordinal
and buffers even when the ticket spans several transfers. Release
no cleanup port for a wrong selection, an unfinished read, a normal
device reply or a submission without tracked buffers. If the owner
cannot start retirement it retains the reader and its original
handoff obligations. The owner takes a terminal result once.

TK-DEC-836 binds withdrawal and retirement of an installed
reader to the same [installation and selection](#tk-virtio-port-001)
that admitted it. Retain the original pair when starting the read.
When the board withdraws access, use that retained pair to stop
the read and take cleanup. The replacement installation has no
claim on the earlier port even if it serves the same ticket and
byte range. An absent binding, a changed session, budget or control
buffer, or a different selection leaves the reader unchanged and
releases no cleanup port. Keep the existing rules for an active
read, a terminal result and an outstanding ordered submission.

TK-DEC-840 covers a terminal reply held for later consumption.
Keep the original range, outcome and successor together in
the [handoff](#tk-virtio-port-001). A delivery by itself omits
the result allowance. An error may have no delivery at all.
Distinguish a matching terminal error from an unrelated report.
Before releasing a held reply require the same installation and
the complete request, including the allowance. On mismatch
release neither the bytes nor the port. A rejected release
cannot later become valid. The owner retains the original
obligation for cleanup. A waiting reader stays with its owner.
Consume a terminal reply once, including a device error or a
port requiring drain.

TK-DEC-843 lets the consumer keep just the port after applying
a checked reply. Discard the selection, outcome and backing bytes
from the returned value. Keep the actual port, including any
outstanding drain key. A consumed reply no longer tests as a
terminal report and cannot pass another release check. Dropping
the report again preserves the port. A wait or refusal still
supplies no port. The owner must discard the original reply and
serialize consumption. This transition cannot revoke earlier copies.

TK-DEC-859 keeps the admitted installation and byte selection with
an ordered reader for its lifetime. Start from the caller's current
port. Take the buffer domain from the installation. Before proposing
work and again before accepting a receipt, check the current pair
against the active read. A changed installation or request withdraws
the read with its own admission. Retain the checked successor even
when no work is proposed. Restoring a previous observation cannot
restart a withdrawn reader.

Return the buffer request, publication work, notice and collection
work together. Only the active phase can have a proposal. Each
receipt carries its observed request and goes through the existing
ordered transition. Keep signal and configuration observations
distinct from ordinary collection. Do not infer publication or
completion from the phase, or advance using a replacement request.

On refusal return the unchanged port. For an admitted reader derive
the held handoff from its admission. A terminal handoff still needs
the current release check above before a consumer can use it. The
owner must keep the original obligation for cleanup on a mismatch.
It serializes the operation and retires each prior state once.

These are decisions over immutable values on x86-64 or arm64.
The [device provider](../../docs/systems-profile.md#devices-and-dma)
still owns buffer transfer, memory ordering and actual quiescence.

## TK-X64-Q35-ROOT-001

TK-DEC-453 selects the [manifest](../labs/qemu/x86_64/manifest.json)
root disk at PCI 00:03.0 with serial `topal-root`, 12 GiB and partition
one. Require the device and generation of that board observation to
match the session and the partition. Use the complete serial value
as reported by the identity owner after removing field padding. The second
block device at 00:06.0 supplies the cloud-init seed. It cannot stand
in for the root disk. The board receives already identified modern
virtio block sessions. Neither a device name nor a PCI address grants
authority. The partition start and size come from the partition owner,
never from a guessed offset in the image. Other boards supply their own
selection and transports. The byte reader is independent of both.

TK-DEC-724 assigns one [reserved prefix](#tk-block-tickets-001)
to identification, partition discovery and read-only root preparation.
Require an exact receipt for the device, lifetime, first ticket, split
and supply end. Use the split as the exclusive end of the assignment.
Before selecting identity check the PCI location, session capacity,
space for a logical block and 1024 bytes, and the minimum eight tickets
for identity, three GPT records and four ext4 records. Larger tables
and additional groups must still pass their own budget checks.

Bind the identity command and reclaimed reply to the full negotiated
session and the first ticket. A changed transfer limit alone prevents
use of an earlier reply. Missing or crossed selections leave an idle
port idle and never displace an outstanding order. Require the exact
serial before offering slot one to the [partition scanner](#tk-gpt-discovery-001).
It starts at the next ticket with the same assignment end and capacity.
The owner serializes the reservation and retires it even on failure.

TK-DEC-743 uses the [selected PCI function](#tk-virtio-pci-001)
for that reservation. Take the address from the function observation.
Recheck the original controller, including its configuration length,
and require the same device and lifetime on the request. Use the
ready session for the inquiry and its active layout for the port.
The assignment still needs its own exact receipt and sufficient
table workspace. A queue budget describes the transport buffers
only. Reclaim the identity reply before offering a scan. Keep the
whole negotiated session and the assignment end through that handoff.

TK-DEC-746 puts the [storage startup sequence](../kernel/arch/x86_64/board/q35-storage.t)
in the board source. Accept the PCI function, queue observation,
feature offer and acceptance, configuration sample, provider limits,
three publication receipts and two readbacks. Derive the controller
and apply [configuration and population](#tk-virtio-config-001)
on one path. A caller cannot supply a ready session or transfer
budget separately. Keep the original function, session and port
budget together. A failed stage exposes none of them. These inputs
describe completed observations. Live transactions still require
the serialized provider and its ownership protocol.

TK-DEC-798 starts the same session from the [bound feature
reports](#tk-virtio-pci-001). Check the manifest function before
offering even the first status read. The pending state exposes only
the current field and any proposed output. Completion retains the
original regions and supplies both feature records internally.
Resolve the notification offset in those regions. Require a queue
observation from the same controller, then use the existing sample,
population and readback checks. The ordered path accepts no separate
offer, acceptance, notification field or queue budget. An incomplete
or invalid exchange cannot reserve identity tickets.

TK-DEC-801 uses the [ordered configuration survey](#tk-virtio-config-001)
on the retained controller after feature acceptance. The board
returns the next [bound PCI field](#tk-virtio-pci-001) or a change
indication requiring a new sample. Only the complete sequence can
provide the queue and device observations together. Keep the
confirmed negotiation through publication. Resolve the notification
offset, validate the manifest queue, decode the geometry and require
all three publication receipts and both readbacks as before. No
separate queue, device word list or generation can replace the
observations in this path.

TK-DEC-802 lets the provider ask for each queue buffer before
enablement. Use the same board selection, negotiated features,
sample, provider limits and ordered publication checks as activation.
A valid prefix of zero to two receipts returns the next requirement.
Exactly three return the translation domain and three buffer labels.
A refusal returns neither. The provider retains the survey, limits
and full receipts for the separate activation checks. A label list
alone cannot activate a queue or release storage after failure.

TK-DEC-809 retains the survey and limits from the first allocation
request through [queue publication](../step-4-root-block.md#publishing-the-surveyed-queue).
For each part, request storage, check preparation, then request the
single [PCI reference](#tk-virtio-pci-001). Admit the prepared part
as a receipt only after exact confirmation. Retain all earlier parts
and derive each request from the same configuration. A wrong phase,
failed preparation, absent or mismatched confirmation, or extra
reply ends the attempt. Only the third confirmation can supply the
initial activation state on this path. The provider must serialize
the operations and preserve device ownership through any failure.

TK-DEC-810 keeps [the known buffer obligations](../step-4-root-block.md#retaining-buffers-on-publication-failure)
when the owner stops publication before handing off to activation.
Preserve the exact confirmed prefix separately from any prepared
part whose reference might already be visible. Use the same rule
on refusal and ignore late replies once stopped. Never add a
mismatched report to the trusted history. The provider keeps its own
ownership records, including any allocation or transfer that the
driver cannot confirm. This evidence permits neither reuse nor
continuation and cannot establish quiescence.

TK-DEC-805 starts [ordered activation](../step-4-root-block.md#activating-the-surveyed-q35-queue)
on that survey and publication. Retain the survey, provider limits,
all three receipts and prior observations in the pending state.
Expose one [PCI operation](#tk-virtio-pci-001) together with the
generation, mapping limit, writable space, domain and three labels.
Accept one reply on the same binding and check the full sequence
through [configuration](#tk-virtio-config-001). Only a pending state
can advance. A mismatch or extra reply yields neither another request
nor a session. No separate enable or readiness record enters this path.
Carry the confirmed installation and original notification field into
the identity inquiry. The provider must serialize this exchange and
prevent reuse of earlier states or labels while a reply can arrive.

TK-DEC-806 checks [one complete inquiry](../step-4-root-block.md#from-activation-through-the-first-interrupt)
on the installation obtained from those operations. Use it for
buffer publication, notification and interrupt selection. When the
interrupt reports both a used buffer and a configuration change,
recheck the original device words and queue before collecting the
reply. Require delivery of the identity bytes before partition
discovery and consume the inquiry result once.

TK-DEC-811 follows [the same published queue through discovery](../step-4-root-block.md#from-queue-publication-to-a-partition).
Reserve the table and filesystem allowance before the inquiry.
Use its returned port and the [ordered reader](#tk-virtio-reader-001)
for each [primary GPT request](#tk-gpt-discovery-001). Keep the
original installation for every publication, notification and
interrupt. Give each submission its own data buffers. Advance
discovery and return the port only on the matching complete reply.
Require the current assignment again before publishing the region
with its remaining tickets.

TK-DEC-747 derives the root ticket request from the retained function
and session, a serialized [supply](#tk-block-tickets-001), requested
ticket count and table workspace. Check the same board constraints
as inquiry admission before the split. Invalid input leaves the
supply unchanged. On success retain the exact receipt and original
storage and advance the supply immediately. Later failures cannot
return issued tickets to the supply. Derive the inquiry and the
port layout from the same assignment.

TK-DEC-755 lets the board reserve one inquiry, the
[maximum table reads](#tk-gpt-discovery-001) for a declared
entry limit and an explicit allowance for filesystem reads.
Use the logical block size from the confirmed session. Require at
least four filesystem tickets, enough for the first group. Larger
filesystems still need space for all their group descriptors.
Apply the same supply, lifetime and workspace checks as a manual
reservation. Keep the table limit with the assignment. Any refusal
preserves the original supply.

TK-DEC-756 returns the funded slot limit together with the scan
request for [discovery](#tk-gpt-discovery-001). A manual assignment
still requires the owner to supply its limit separately. At volume
selection check that the number of tickets spent since the table
started fits the funded limit on this disk. A shorter table leaves
its unused tickets available for the filesystem. The scanner still
checks the exact count and checksum. The board cannot infer the
count from the number of pages alone.

TK-DEC-749 retains the board plan across the [GPT scan](#tk-gpt-discovery-001).
Match the identity reply to the reserved session and budget before
forming the plan. Check the current controller, session and full
queue budget against the assignment before starting and publishing.
Withhold both operations after loss of readiness or replacement.
Continue on the port returned with the identity. Its next submission
is number two, even though the partition scanner starts a new read.
Carry the unspent part of the same ticket interval into the partition.

TK-DEC-750 retains the positive translation domain and three
ordered publication labels with the assignment. Recheck all
four values at the same boundaries as the queue budget. A new
domain, a replacement buffer or a role swap invalidates the old
assignment even with identical limits. The provider must assign
fresh identities and serialize replacement. The labels convey
no addresses or ownership.

TK-DEC-751 keeps both [accepted feature words](#tk-virtio-config-001)
alongside the buffer identities. Compare them on scan entry and
partition publication. A different read-only setting or platform
access mode invalidates the assignment even when the queue has
the same capacity and limits. Differences in unselected offer
bits have no effect. The provider still owns lifetime changes.

TK-DEC-784 retains the complete ordered [configuration sample](#tk-virtio-config-001)
with the accepted features, generation, control buffers and
notification field. Save the original device words after successful
startup and compare them as part of the assignment at every use.
The provider's mapping limit can hide a change to the device's
segment size. Queue depth can hide a change to the device's
segment count. Even zero and one can give the same effective count.
Equal transfer limits therefore cannot establish an unchanged
device configuration.

TK-DEC-753 gives the [board](../kernel/arch/x86_64/board/q35-storage.t)
one scan value. Admit it only after matching the assignment, current
storage and consumed identity. Retain the assignment, evidence for the
root plan and starting request together. A failed admission has no
start request, table source or selected volume. For both table handoff
and partition selection derive the plan from that evidence and recheck
current storage against the retained assignment. The caller supplies
the current storage and the scanner result. It cannot substitute a
separately chosen plan or session through this interface. The provider
must still serialize observations and retire completed attempts.

TK-DEC-725 rechecks the identified session when publishing a primary
partition. Select the same whole disk and slot one. Validate the
returned disk, slot and sector extent through the existing root binding.
Require the [table handoff](#tk-gpt-discovery-001) to carry the
assigned first table ticket, exclusive split and byte budget. The
cursor must have passed at least three reads without crossing the
split. The scanner owns the exact entry count and page calculation.
Only the serialized owner may supply the actual completed scan for
this attempt. These values cannot authenticate an invented completion.

TK-DEC-762 rechecks the queue at each earlier read as well. Use
`current-table` with the original scan and the current storage
observation. Require the device, queue, budget, negotiated features,
notification binding and buffer identities saved with the assignment.
Only a funded scan on that queue returns the original table selection
and entry limit for [GPT](#tk-gpt-discovery-001). A fresh observation
can withdraw the selection. It cannot replace the original grant.

TK-DEC-814 retains the [selected volume and queue](../step-4-root-block.md#keeping-the-partition-with-the-board-assignment)
in one board value. Construct it through the same partition checks
on the completed scan and preserve the original assignment. Provide
the region and remaining grant to [root preparation](#tk-ext4-root-prepare-001)
only while that assignment is current. For a metadata request check
the whole region, ticket interval and result allowance and require
a nonempty valid [block request](#tk-block-read-001). Return the
installation and request together for the [installed reader](#tk-virtio-port-001).
Withhold both on failure. Repeat the check at handoff. The filesystem
selects and advances the exact ticket. The owner must use its current
selection, serialize submissions and retire any outstanding read
if the board withdraws the volume.

TK-DEC-817 lets the serialized owner renew a [retained mount](#tk-ext4-root-session-001)
on that same queue. Pair the current volume with the latest device
supply and the filesystem proposal. Check the original installation,
device lifetime and supply limit. The new interval must start at
the current supply cursor, at or beyond the previous volume end,
and contain at least one ticket. Other users may have advanced the
supply in the meantime.

Use the [driver](#tk-block-tickets-001) to reserve the prefix once.
Return its successor supply, exact receipt and a volume covering only
the reserved tickets. Keep the original board assignment, partition
and byte allowance. A refusal leaves the supply unchanged and gives
neither a receipt nor a replacement volume. Confirm the receipt on
the original filesystem session against the still current selection.
Before using the pair, check the successor session against the new
volume. Always retain the driver's successor, even if confirmation
fails. Do not recover tickets from a discarded volume.

TK-DEC-821 supplies the [mount renewal report](#tk-ext4-root-session-001)
from one board reservation. Retain the previous selection alongside
the replacement, which carries the same installation. Recheck that
installation against one current queue observation. On a match
report both selections. Otherwise withhold both. Report the driver's
remaining supply and receipt in either case. A rejected reservation
has neither selection nor a receipt and keeps the original supply.

TK-DEC-827 checks the driver's current supply again at submission
of a retained [mount](#tk-ext4-root-session-001) or
[file](#tk-ext4-file-renew-001) reservation. The supply in the
order records what the filesystem observed while planning. A
different reader can take a prefix before the order reaches the
board. Compare the device, generation, next ticket and limit with
the current supply held by the serialized owner.

On disagreement return that current supply unchanged and issue
no receipt or volume. Even a proposal that fits the current supply
cannot repair a crossed order. On agreement apply the ordinary
volume and driver checks. The owner must use the successor for
the next submission, including a request from a different reader.
This comparison cannot detect replay of both the order and an old
copy of the driver's state.

TK-DEC-832 starts one sequence of orders from the supply left by
the storage assignment. Keep the assignment with the latest result.
Give every participating device consumer the same serialized owner.
Submit a [device prefix](#tk-block-tickets-001) or a planned volume
order against that result. The current storage must still match.
For a volume require the exact original assignment, including its
startup receipt, space and table limit. A renewed volume retains
that assignment.

Each decision replaces the previous result. A device receipt alone
cannot release a volume. A refusal keeps the current cursor and
clears the last receipt and volume. Take the reservation for a
successful order separately from the state for the next submission.
A late confirmation, withdrawal or failure can affect use of the
reservation but cannot replace the latest supply. Start only once
and retain only the successor. This pure sequence still requires
serialization and cannot detect reuse of a discarded state.

TK-DEC-833 binds a planned volume order to the selection that
needs more tickets. The [mount](#tk-ext4-root-session-001) or
[file](#tk-ext4-file-renew-001) supplies the original partition,
assignment start, exclusive end and capacity with the driver
request. Take these fields from the retained plan. The advancing
filesystem cursor can differ from the assignment start. A declined
plan supplies neither a selection nor a proposal.

Before spending tickets match that selection against the volume
being renewed. Two volumes with the same startup assignment and
current device supply can have different intervals. A missing or
changed selection leaves the supply unchanged and releases no
volume or receipt. Still check the queue and supply at submission
and both selections at confirmation.

TK-DEC-834 connects the [renewed mount](#tk-ext4-root-session-001)
and [installed reader](#tk-virtio-port-001) in x86-64 startup.
Give startup the retained renewal plan, the latest order state
and the board volume and storage observation. Derive the entire
order from the plan. Keep the returned order state on either
outcome. The owner still retains the plan for a single confirmation.

For an issued lookup use one observation to obtain the volume,
ask the filesystem for the pending request on that mount, and
check that request against the same board volume. Release the
installation and request together or neither. Use the same
calculation again at handoff with the then-current observation.
Keep the port and lookup with their owners throughout.

TK-DEC-835 applies the same handoff to a [file renewal](#tk-ext4-file-renew-001).
The directory may have changed volumes since opening the file.
Use the selection retained in the file plan when submitting its
order. A directory grant on the same queue cannot replace that
selection. Preserve the current order state on refusal and the
new cursor after acceptance. The owner confirms the file plan once
with the board report and keeps the directory's grant separate.

For each pending file read, derive the selection from the observed
volume and check the read against that selection and mount. Supply
the resulting request to the board with the same observation. Only
the matching volume can release the installation and request pair.
Recheck at handoff, including when a second block needs another
allocation check on the same partition.

TK-DEC-837 checks a pending read when its owner observes a board
or mount change. Retain the access pair from admission. Obtain
the current pair from the same lookup or file read and the new
observation. Keep the reader if its installation and request are
still current. Otherwise [withdraw](#tk-virtio-reader-001) using
only the retained pair. A caller holding another operation's pair
cannot cancel this read. Rechecking cannot consume a terminal
reply or release a port. Continue to require a fresh observation
at handoff and keep the original pair for cleanup.

TK-DEC-841 applies the [delayed release](#tk-virtio-reader-001)
to a pending lookup or file request. Derive access again from
the current board observation and the same filesystem operation.
Supply that pair to the transport before using the report or
successor. Only the matching terminal result can supply either.
Keep the original reader until the owner commits the transition
or takes responsibility for withdrawal and cleanup.

TK-DEC-842 joins that release to the [lookup transition](#tk-ext4-root-session-001).
Give startup the held reply and the current operation, mount,
volume and storage together. Return the updated issue and checked
handoff together. Only a terminal handoff supplies a storage report
and its successor port. Treat a withheld handoff as a wait with
no bytes. This keeps a valid lookup pending on a foreign reply,
while the filesystem still cancels work on a lost assignment.
A matching device failure ends the read and returns its real port.
Retain only the new issue. A subsequent request has its own ticket,
so replaying the old reply against that request releases nothing.
The owner still serializes transitions and drains withdrawn work.

TK-DEC-844 completes a [mounted file read](#tk-ext4-root-session-001)
on the same observation used to check the installation and the
requested block. Apply only a matching terminal report. Give the
owner the updated file read and [consumed handoff](#tk-virtio-reader-001).
Take the port from that handoff and any bytes from the file read.
Only the latter can select the permitted part of the block.

On a withheld handoff check the assignment without sending a
storage report. A current file may already be offering bytes to
the VFS. Preserve that offer on a late reply. If its assignment
has disappeared, cancel the pending read or offer even when
there is no matching reply. Keep the outstanding reader for
cleanup and never release an unrelated port.

TK-DEC-858 applies this handoff to a [scheduled delivery](#tk-ext4-root-session-001).
Take the volume and storage observation together. Check the original
mount, assignment and VFS window before requesting access. Use that
same board observation for admission, and retain the admitted pair
with the transport reader. On a later observation derive access again
from the retained delivery. Only the original pair may withdraw it.

At completion rederive access before releasing the held handoff.
Submit a matching terminal report once to the delivery scheduler.
Return the updated delivery alongside the consumed handoff, including
the port on a terminal error. A withheld handoff cannot supply a
report or a port. Recheck the assignment in that case without
collecting a piece, submitting a wait or issuing another request.
The owner keeps the transport reader until it accounts for the port.

TK-DEC-860 takes an [ordered session](#tk-virtio-reader-001)
through the last provider receipt and the [descriptor result](immutable-file-description.md#tk-x64-range-read-001).
Use the admission derived from the scheduled delivery. On a
receipt, derive access again from the delivery and current board
observation. Recheck the file assignment and return the updated
delivery and transport session together. Loss of the volume
withdraws both. Keep the transport obligation even if no file
result is possible. Only the ordinary checked handoff can submit
bytes to the scheduler.

On the resulting delivery take the current volume from the board
again at copy and again at publication. Use the actual mount number
and current descriptor owners. Neither operation accepts a cached
selection, a block report or a new destination. A volume lost after
the copy offer prevents a signed result and position update. It
cannot undo bytes already copied. A withheld result never authorizes
reuse of a port or an earlier delivery.

TK-DEC-768 carries [split ring fields](#tk-virtio-port-001)
through the Q35 inquiry, table and root metadata reads. Bind the
identity result to its own submission before using the returned
port. Preserve that port through each [read](#tk-virtio-reader-001).
The descriptor table starts again at zero for each chain. Both
ring positions continue across the handoffs.

TK-DEC-773 selects the domain and three queue buffer labels in
population order. Return these with the session and queue bounds
only while the original assignment matches the current board
observation. Recheck before using a transfer's [buffer receipt](#tk-virtio-port-001).
A replacement queue requires a new assignment. The owner must
serialize selection with use and check each read against its own
ticket and filesystem grant. Installation identity alone cannot
authorize a read.

TK-DEC-777 joins a [queue notification](#tk-virtio-port-001) to
the [PCI field](#tk-virtio-pci-001) saved with the assignment.
Compare the device, lifetime, configuration generation and domain.
Only queue zero is available. Preserve the full submission token
for acknowledgement. Write the two-byte queue index at the relative
field, independent of the available index, slot or ordinal. Require
the provider report to match the currently selected transaction
before acknowledging success. A stale board or absent transaction
cannot confirm a write.

TK-DEC-782 ties one [INTx observation](#tk-virtio-pci-001)
to a pending [signal step](#tk-virtio-port-001). Retain the
submission token, queue zero, domain, all five buffer labels and collection
operation number. Require the current assignment and match its
controller and notification field to the current checked layout.
The owner must keep the original layout and mode stable through
use. A replacement needs new discovery. Select only the first
byte of the status region on the same gateway.

On receipt, reselect the planned transaction from the current
evidence and compare the entire reported identity before decoding
the recorded byte. This comparison performs no second read.
On queue activity alone the owner may confirm the matching signal
step. A clear byte does not confirm it. A configuration indication
requires revalidation before proceeding, even when accompanied by
queue activity. Retain the queue indication during that check.
On an invalid or expired observation, withhold success and retain
the outstanding order for recovery. The provider owns the bounded
wait and the single destructive observation.

TK-DEC-788 joins the [running read plan](#tk-virtio-config-001)
to a [configuration request](#tk-virtio-port-001) on the current
assignment. Select the [relative fields](#tk-virtio-pci-001) using
the controller and regions from the same layout. At completion
reselect with current evidence. Match the request and controller
and check every reported gateway, BAR, extent, displacement,
width and value in order. Resolve the observed notification offset
through that layout and compare the installed field. Only a full
match returns the operation receipt. Keep the queue installation
current through acceptance. The provider owns fresh observations,
ordering, the stable layout and exclusive access to the selector.
Never replay startup or read the interrupt byte again to complete
the check.

TK-DEC-791 selects one [device status byte](../knowledge/common/driver-frameworks.md#lk-driver-pci-virtio-004--stopping-a-live-block-queue)
for an [ordered reset request](#tk-virtio-port-001). Use the
common configuration at offset 20 through the original gateway.
Require the owner to retain the original installation and stable PCI
layout under exclusive control even after an invalid configuration
sample. Do not select a replacement device. If the owner loses this
access, withhold the transaction and keep the drain obligation.

At index zero the provider reports the byte written. Each positive
index identifies one read of the same field. Before returning a
receipt, compare the complete request, controller and relative field
against the current selection and check the single byte. This policy
performs no read or write. The provider must invalidate the old
session for ordinary I/O, keep its cleanup authority separate and
use a fresh lifetime for any later discovery.

TK-DEC-778 uses the same [publication protocol](#tk-virtio-port-001)
for identity, the last GPT page and all four initial ext4 metadata
reads. Preserve the ordinal and the independent filesystem ticket
across that boundary. Each transfer needs fresh header and reply
storage. The read can advance only after its own notification
decision, matching used entry and return of CPU ownership. The
owner must keep the original assignment live through the sequence.

Keep the partition and unused interval together across the board
boundary. [Root preparation](#tk-ext4-root-prepare-001) takes both
from this selection and checks its own minimum budget. Never supply
a replacement partition offset, new first ticket or larger limit
when the table uses more pages than expected.

The live owners must still discover and bind devices, validate partition
tables and queue limits, assign fresh tickets, transfer and reclaim
buffers, handle reset and cancellation, and discard private bytes on
failure. Removal must close admission and drain transfers before reuse.
The read decision creates no queue, mapping or disk access. Writes,
flush, discard, filesystem mounting and distribution boot remain open.

## TK-GPT-READ-001

TK-DEC-514 supplies the [GPT checksum](../knowledge/common/driver-frameworks.md#lk-driver-gpt-001--locating-the-root-partition).
Use reflected CRC-32 with polynomial `0xedb88320`, initial register
of all ones and complemented output. Take zero for a fresh checksum
or the previous result to continue. Reject a result outside the
unsigned 32-bit range or a non-octet. The [ext4 checksum](#tk-ext4-checksum-001)
uses a different polynomial and seed convention.

TK-DEC-515 begins with a bound, whole-disk [region](#tk-block-read-001),
one-based slot and an owner-supplied entry limit. Keep the device,
generation, capacity and transfer geometry throughout. Accept logical
blocks of 512, 1024, 2048 or 4096 bytes. Request the first 512 bytes
for the protective MBR, then logical block one. Require the MBR
signature and one protective record starting at block one. Reject
hybrid layouts. Take capacity from the session even if the MBR
size predates a resize.

Accept revision 1.0, a 92-byte header, 128-byte entries and a
nonzero disk GUID. Check the signature, reserved field, location,
checksum, declared slot count, requested slot, inclusive usable
interval and space for both arrays and headers before requesting
entries. Reserve at least 16 KiB for each array. A disk may have
grown beyond its advertised alternate header. Keep the original
usable bounds. This reader neither recovers nor repairs a table.

TK-DEC-516 streams the exact entry bytes in logical block order.
Every step requires a fresh positive ticket, enough result space
and the exact [completed read](#tk-ext4-primary-001) on the same
region. A missing, stale or malformed delivery invalidates this
attempt. The owner pins a single disk view and serializes the
requests. Preserve original slot numbers across unused entries
with zero type GUID. For every occupied slot require a distinct,
nonzero partition GUID and a nonempty interval inside usable space.
Reject overlaps, including those unrelated to the requested slot.
Keep selections private until the last byte passes the array CRC.
An empty requested slot leaves the partition unavailable.

TK-DEC-517 converts both start and inclusive length to
[virtio sectors](#tk-virtio-block-001). Recheck the whole region
and slot at publication. The [board owner](#tk-x64-q35-root-001)
selects the bound disk before discovery and checks the resulting
partition again. Only the board chooses the root slot. This split
also admits boards with other enumeration and transport mechanisms.
The result is a location for reading. Filesystem identity, actual
queue ownership, writable mounts and boot require separate evidence.

## TK-GPT-DISCOVERY-001

TK-DEC-534 lets an owner start [one primary scan](#tk-gpt-read-001)
on a pinned disk with a slot, entry limit, fresh ticket interval
`[first, stop)` and reusable result capacity. The owner keeps these
tickets exclusive for this attempt and supplies the current state once
per transition. Require a positive first ticket and space for one
logical block. Reject an empty interval. Fewer than three tickets
cannot cover the protective record, header and at least one entry
page. Report that shortage before offering work. Asking for the
current request observes it without spending a ticket.

TK-DEC-754 sizes that interval before the header is available.
For a supported logical block size and a positive 32-bit entry
limit, count the protective record, primary header and enough
logical reads for the entry limit at 128 bytes per slot. Round
the last page up once. The limit estimates the maximum ticket
demand. Only the checked header determines the actual number
of pages and the next unused ticket.

TK-DEC-535 spends one ticket per completed logical read. While the
reader is waiting, retain the current request. A contradictory report
or a terminal report without bytes ends the attempt. Pass each
delivery through the existing scan's identity, length and format
checks. Once the header is valid, require enough remaining tickets
for every declared entry byte before requesting the first page.
Count the short final page as one read. Keep the requested partition
private until the scan succeeds and recheck the disk and slot on use.
Cancellation stops scheduling. No terminal state accepts late reports.
The owner must still retire any outstanding read through its transport.

TK-DEC-536 lets a consumer use the original selection to collect a
[logical read](#tk-virtio-reader-001). Compare the whole region,
ticket, relative offset, count and result capacity, even if a different
selection would read the same physical bytes. Report waiting only
for an active match. Only a completed success provides a delivery.
Keep detailed failure reasons available through the reader result.
The owner takes the report before acknowledging that same selection.
Return the held port only on an exact finished match, preserving any
drain obligation. A refused start keeps its original port available
through the existing refusal path. A mismatched caller gets neither
bytes nor a port and cannot dispose of the real owner's state.

TK-DEC-537 connects the [board binding](#tk-x64-q35-root-001),
discovery and reader. The owner pins the identified whole disk and
selects the root slot once. For each offered request it starts a
reader on the returned idle port and supplies queue observations.
It collects the report and acknowledges the original request before
using the port for the next one. Only the board can turn a completed
partition into the region used for the [ext4 read](#tk-ext4-primary-001).
Neither partition offsets nor reader tickets come from queue replies.

TK-DEC-758 exercises the full 128-entry limit on one Q35 queue.
With a 512-byte logical unit, keep the same returned port through
the protective record, primary header and 32 entry pages. The
owner must supply a separate publication, completion and buffer
return for every page, including empty ones. Check the last slot
and array checksum before releasing any partition. A complete
table spends 34 read tickets following the identity inquiry.

TK-DEC-761 checks a fresh selection before each read during discovery.
Pass `selected-discovery-request` the same kind of selection as
`selected-discovery`. Match the whole disk, slot, entry limit,
original ticket interval and byte budget. The driver retains the
current ticket. Only the original assignment can select a pending
page, including a partial final page. A missing or changed selection
returns no request and spends no ticket. The owner must still stop
the attempt on loss of readiness and retire outstanding transfers.

TK-DEC-723 lets a board supply one disk, slot and grant to discovery.
Keep the original first ticket alongside the advancing cursor. On
success retain the partition and `(first, next, stop, space)` together.
Only a completed scan for the same disk and slot can return this pair.
The [owner](#tk-block-tickets-001) may continue with `[next, stop)`,
including an empty interval. The result capacity stays unchanged.
A wait consumes nothing, a short final page spends one ticket and
late reports cannot advance the cursor. Neither invalid metadata nor
cancellation produces a partition or a remaining grant. Existing
location-only consumers may still select just the partition.

## TK-EXT4-PRIMARY-001

TK-DEC-454 carries the original partition, ticket, relative start and
length through every transfer. Release a filesystem observation only
for a completed read with a matching owner. Only the original request
identifies the filesystem range. Its last aligned transfer can include
extra bytes or start inside that range.

TK-DEC-455 starts [TK-MAP-FS-001](linux-to-topal-mapping.md#files-io-and-ipc)
with the [primary ext4 record](../knowledge/common/kernel-design.md#lk-core-ext4-001--primary-ext4-geometry)
on the selected partition. Match the region, ticket, offset and count
again before decoding. A stale or incomplete observation supplies no
geometry. Check all 1024 octets and the signature. Derive block size
from the logarithm and combine the high count only when advertised.
Check that the filesystem covers its primary record, fits its partition
and uses whole logical blocks.

For the ordinary non-bigalloc layout check cluster agreement, first
data block, block and inode bitmap capacities, first ordinary inode,
inode size, descriptor size, group count including a partial final
group, and total inodes.
Keep all three feature words alongside the preliminary dimensions.
Do not interpret a bigalloc layout as ordinary groups. The result
cannot authorize a mount. Feature compatibility, addressability,
metadata checksums, journal recovery, descriptor and inode validation
and a stable filesystem view are still required.

## TK-EXT4-CHECKSUM-001

TK-DEC-456 supplies a portable CRC-32C fold over an unsigned 32-bit
initial value and an ordered sequence of octets. Reject malformed input.
An empty sequence preserves the initial value. Continue a second fold
with the first residue to cover concatenated ranges. Follow the
[Linux convention](../knowledge/common/kernel-design.md#lk-core-ext4-002--primary-metadata-checksum)
for bit order and complements.

TK-DEC-457 checks the algorithm and primary checksum after the
[delivery and signature checks](#tk-ext4-primary-001), before relying
on any geometry. Use only bytes from that delivery. A record without
the metadata checksum feature can still describe preliminary geometry.
Keep it distinct from a checksummed record. An unknown algorithm,
checksum mismatch or unavailable calculation cannot supply a geometry
or a seed for further checks.

TK-DEC-458 pairs the original source and dimensions with the seed for
subsequent metadata only on successful checksum and geometry checks.
An explicit zero seed is meaningful. Changes to the seed field, UUID
or other covered bytes require a new primary checksum even when that
field is unused by later checks. A match cannot settle unsupported
features, journal state, outstanding writes or ownership.

## TK-EXT4-DESCRIPTOR-001

TK-DEC-459 locates one [ordinary descriptor](../knowledge/common/kernel-design.md#lk-core-ext4-003--group-descriptor-table)
from the retained checksummed primary. Decline META_BG, unchecked
geometry and invalid group numbers. Require space for a complete
descriptor and a positive ticket distinct from the primary ticket.
Check the entire contiguous table fits the filesystem. Return the
original region and a partition-relative request for the record at
`(first + 1) * block_size + group * descriptor_size`. Ticket allocation
and uniqueness across outstanding requests belong to the caller.

TK-DEC-460 derives the range again from that primary and request.
Check the entire region, ticket, offset, declared count, delivered
length and octets before comparing the descriptor checksum. Retain the
primary, group, ticket and original bytes together on success. Never
take a caller-supplied seed or substitute zeros in the retained bytes.

TK-DEC-461 checks this sequence across the [root reader](#tk-block-read-001).
The transfer may include block padding. Only the exact delivered
descriptor participates in the checksum. These observations confer no
authority. The bitmap and inode table locations, journal state, mount
features and stability of the underlying storage need separate checks.

## TK-EXT4-INODE-001

TK-DEC-462 keeps the creator and descriptor growth reservation with
the [checksummed primary](#tk-ext4-checksum-001). Use only a verified
ordinary descriptor for its group. Select the [Linux layout](../knowledge/common/kernel-design.md#lk-core-ext4-004--inode-tables-and-root-selection)
and decline an unused inode table. Check the entire table and both
bitmaps against the applicable group or filesystem range, excluding
the primary, its descriptor blocks and reservation. Reject overlap
among these three objects and decline a fractional table block.
Retain the source region, previous tickets, group, table byte start,
inode dimensions, block size, feature words and seed together.

TK-DEC-463 accepts a positive one-based inode number in this group,
a positive ticket distinct from the primary and descriptor tickets,
and space for a whole inode. Select exactly one slot. Match the entire
delivery to the recomputed read before interpreting any field. These
checks do not allocate tickets or prove an inode is in use.

TK-DEC-464 verifies the extension boundary and the checksum of the
complete slot. Preserve the inode seed separately for later metadata,
together with the table observation, number, ticket and original bytes.
A missing high checksum field changes the width of the comparison
and which bytes receive zero substitution.

TK-DEC-465 checks root identity, links, directory type, positive size
and allocated sectors. Retain the flags and generation for subsequent
directory interpretation. Exercise the sequence from the selected
root volume through three distinct tickets. This observation cannot
publish a directory. Allocation bitmaps, all other groups and backups,
feature compatibility, recovery, directory contents, stable storage
and live device ownership remain separate obligations.

## TK-EXT4-ALLOCATION-001

TK-DEC-466 derives an [inode bitmap](../knowledge/common/kernel-design.md#lk-core-ext4-005--inode-allocation-bitmap)
request from the descriptor that supplied a usable [table](#tk-ext4-inode-001).
Require a whole number of bitmap bytes and enough destination space.
Use a fresh ticket and the original region. Compute the request again
on receipt. Match all fields and validate every octet before verifying
the checksum at the width carried by that descriptor. Preserve the
descriptor, table, bitmap ticket and bytes together. A failed
verification cannot answer whether any inode is free.

TK-DEC-467 uses the one-based inode number to select a bit only
inside that group. A checked, set bit permits a slot request with
a separate ticket. Refuse an unavailable map, a clear bit and reuse
of the bitmap ticket. Repeat the check on delivery before accepting
the inode. Keep this rule separate from the [raw slot comparison](#tk-ext4-inode-001)
so the latter remains useful for checking the format in isolation.

TK-DEC-468 follows primary, descriptor, bitmap and slot reads on
the selected volume. Fix the number to 2 on both request and delivery.
A valid-looking directory in a free slot cannot supply an allocated
root. Retain the successful map with the directory for subsequent
block mapping. These checks require a stable view to be meaningful
on live storage. They do not prove data block allocation, exclusive
ownership, journal state, mount eligibility or freshness.

TK-DEC-694 retains the [walk's](#tk-ext4-lookup-001) inode
allocation only after the bitmap comparison succeeds. Keep the
checksummed primary, group number, descriptor ticket and bytes,
inode table, bitmap ticket and bytes together. Recover that exact
observation for each slot check and directory continuation.
A missing or invalid observation cannot supply a slot. Keep checking
the inode number, allocation bit, exclusions and request identity
when using the retained observation. A grouped member still uses
its own inode group's bitmap independently of the directory.

## TK-EXT4-ROOT-LOAD-001

TK-DEC-539 schedules [the four metadata reads](#tk-ext4-allocation-001)
for root inode 2 on one immutable partition view. The owner pins the
region and grants four consecutive fresh tickets starting at a positive
number, plus reusable result capacity. Require the complete interval
within the grant's exclusive end before offering the primary read.
Reject missing, unaligned or undersized storage and capacity below
1024 bytes. Check the actual space for each later record once its size
is known. The owner keeps the tickets distinct from other operations
and serializes transitions.

Use the [reader report](#tk-gpt-discovery-001) for the exact selection.
A waiting reader has no delivery and consumes no ticket. Contradictory
reports and completed reads without bytes end the attempt. Only the
[verified primary](#tk-ext4-checksum-001) can select descriptor zero.
Require a valid descriptor and inode table before requesting its bitmap.
Only a verified allocation of inode 2 can select the root slot.
Derive every request and validate every delivery through the existing
per-record checks. Never take a metadata location or checksum seed
from the caller.

TK-DEC-540 retains the exact partition and read request alongside
the checked predecessor. Compute the next selection when accepting
the predecessor. Observing the request or waiting for the rest of
the transfer leaves it unchanged. Before decoding a completion,
match the partition, ticket, offset, declared count and actual length
against that selection. Keep the granted capacity with the request.
The decoder still checks the record against the predecessor and the
filesystem format. This contract uses byte offsets and applies to
either board architecture independently of its queue mechanism.

Only the allocated directory can supply a root entry. Recheck the
complete partition view on use, including transfer geometry. Neither
failure nor cancellation can accept a late report. Cancellation of a
load leaves the owner responsible for retiring outstanding I/O. A
loaded entry is input to block mapping. Mount eligibility and stable
media require separate evidence.

## TK-EXT4-ROOT-PREPARE-001

TK-DEC-759 follows a completed [GPT scan](#tk-gpt-discovery-001)
into read-only root preparation. Carry the returned port across
the boundary and keep its submission numbers separate from the
filesystem tickets. Use the partition and remaining interval together.
When releasing the directory, select the partition again against
current board readiness and require the original assignment.

TK-DEC-815 carries the [installed Q35 queue](../step-4-root-block.md#from-ordered-startup-to-the-ext4-root)
through those reads. Derive each selection from the current volume
and filesystem state. Use the board's checked access pair for both
submission and handoff. Preserve the byte request within each
sector transfer. After the last copy, require the checked directory
and the original volume before retaining a root session. A complete
queue reply alone cannot qualify the inode or supply a session.

TK-DEC-760 checks the current selection before each read as well.
Use `selected-root-request` for a board-selected partition. A missing
or changed selection gives no request. During the four inode reads,
compare the saved partition and the tail starting at `first + 4`.
During the group scan, check the original four tickets and the cursor
after each accepted descriptor. Require space for all groups through
the original exclusive end. The prepared root still requires exactly
one accepted descriptor per group. A refused selection cannot retire
an outstanding transfer. The owner remains responsible for that work.

TK-DEC-720 checks whether the primary permits further read-only root
preparation. Keep the [metadata reader](#tk-ext4-root-load-001) available
for inspection. Derive the condition from the same exact delivery
that passed identity, geometry and metadata checksum checks. A stale
or unverified header supplies no trustworthy recovery information.

With that evidence, require state 1, an empty legacy orphan list and
neither journal recovery nor possible orphan work. Stop on any other
[state](../knowledge/common/kernel-design.md#lk-core-ext4-021--recovery-indicators-at-root-selection).
Accept Linux dynamic revision 1 with typed directory entries, extents
and metadata checksums. Reject bits outside these masks even when
another read-only implementation could ignore them.

| Word | Allowed mask | Included features |
| --- | --- | --- |
| Compatible | `0x103c` | journal, extended attributes, resize inode, directory index, orphan file |
| Incompatible | `0x22c2` | typed entries, extents, 64-bit descriptors, flexible groups, explicit checksum seed |
| Read-only compatible | `0x146b` | sparse copies, large and huge files, directory links, extra inode fields, metadata checksums, read-only |

Require zero external journal UUID and device, and journal inode 8
when declared or zero otherwise. Require an advertised orphan file
in the ordinary inode interval, or zero when absent. Reject nonzero
quota inode fields in this profile. These checks cover declarations
only. They establish neither internal inode contents, stable media,
directory reachability nor permission to mount.

TK-DEC-721 combines that condition, [inode 2](#tk-ext4-root-load-001)
and the [full group scan](#tk-ext4-groups-001) in one request sequence.
The owner supplies a partition, tickets `[first, stop)` and reusable
space. Admit the initial read under the four-record loader rules.
Before selecting descriptor zero, check the condition on the primary
and require room for all `3 + groups` tickets. Reuse descriptor zero
when inode 2 passes. If there is a second group, its descriptor takes
ticket `first + 4`. Otherwise the directory is already prepared.

Allow only a wait without delivery or a complete matching report at
each step. An invalid reply, failed read or cancellation stops the
sequence. Late reports leave terminal results unchanged. The owner
still retires outstanding I/O. Release a complete scan only on the
same partition view, including generation, unit and transfer limit.
Neither a caller-supplied condition nor an independent directory
observation may start this scan.

TK-DEC-722 lets the serialized owner continue from a prepared directory
into the first component of a [delegated open](#tk-ext4-open-001).
Retain the unused part of the grant alongside the scan. Count each
accepted additional descriptor exactly once. A wait spends nothing.
The first possible lookup ticket is `first + 3 + groups`. Preserve
the stop and byte budget. A preparation may finish with no tickets
left. An open from it can issue no read.

Require the current partition again and apply the existing grouped
root decision to the exact request and root view. Pass the resulting
walk and remaining grant directly to the [component reader](#tk-ext4-component-load-001).
The caller cannot supply a different scan or ticket range here.
Keep the final file grant separate. The owner must retire the
preparation on handoff and prevent reuse of immutable snapshots.

TK-DEC-726 releases the scan from a [board selection](#tk-x64-q35-root-001)
only after comparing a current selection with the completed preparation.
Match the complete partition, the original four metadata tickets,
the start and capacity of the additional descriptor reads, the count
of accepted rows and the exact unused interval. In particular, keeping
the partition while changing only the first ticket, end or capacity
cannot release another attempt's result. The driver may fetch the
same sector for several different descriptor slices. Each still
requires its own ticket, completion and acknowledgement. These checks
rely on the owner keeping the disk stable throughout all of those reads.

TK-DEC-727 starts a [delegated open](#tk-ext4-open-001) directly
from the confirmed board assignment. Check the full selection under
TK-DEC-726 before admitting the root walk. The component reader
receives only the unspent tickets held by the preparation. Neither
the current assignment nor permission to search the directory grants
access to the file. Require the exact request and a separate decision
for the verified file version after its inode has been read.

## TK-EXT4-ROOT-SESSION-001

TK-DEC-728 lets the serialized mount owner retain a completed
[root preparation](#tk-ext4-root-prepare-001) for repeated lookups.
Choose either this handoff or the single lookup above. Consume the
preparation once. Require a positive mount identity, the original
board selection and a complete directory view. Keep the verified group
scan, partition and exact remaining interval with its byte capacity.
No directory permission carries over from one request to another.

TK-DEC-816 keeps the start of the assigned interval separate from
the next unused ticket. For a retained mount, supply the current
selection from the [board](#tk-x64-q35-root-001) on every budget
query, open, stat, reservation proposal and confirmation. Compare the
partition, original start, exclusive end and capacity as well as the
mount. Overlapping ranges on the same partition can represent different
assignments. A missing or changed selection withholds the budget, read
or proposal and leaves the session unchanged.

Issuing a prefix advances only the cursor. A confirmed renewal replaces
both bounds with those of the reserved interval and sets the cursor
to its first ticket. The driver's remaining supply has its own end.
The owner must present the new assignment on subsequent calls and
still check the transport installation at submission and handoff.

For each [delegated open](#tk-ext4-open-001), compare the current
partition including generation, alignment and transfer limit. Match
the request's mount to the retained identity. Require the exact
request and root version in the permission. Accept a nonempty prefix
`[first, end)` beginning at the current cursor and contained in the
remaining grant. Give only that prefix to the component reader.

Return the successor session with the reader. A refusal before the
first read leaves the session unchanged. Once the reader requests a
block, retire its whole prefix from the session, even on a later
miss, failure or cancellation. The owner must use only the successor,
keep the mount stable, and finish or drain the outstanding operation
before reusing queue or buffer capacity. Immutable values alone cannot
prevent replay of an old session. A file still needs its own decision.

TK-DEC-818 keeps an issued [component read](#tk-ext4-component-load-001)
with the successor session until the search ends. For both open and
stat, check the current mount and complete selection before exposing
a request, accepting a report or releasing a result. A pending
reader stays private. A ticket in two overlapping grants does not
identify which lookup owns it.

An observation against the wrong owner returns no request or result.
While a read is pending, a report against a missing or changed owner
cancels the lookup, including on a wait. Explicit cancellation works
even after the selection disappears. A later report cannot restart
the operation or change a terminal outcome. Keep the same successor
session throughout. The owner must cancel and drain withdrawn reads,
retain only the latest state and recheck the installation independently.
Release a terminal component only to its matching owner. In particular,
a lost assignment cannot establish a miss or confer file access.

TK-DEC-819 uses the [renewed Q35 volume](#tk-x64-q35-root-001)
for the lookup and a [first file window](#tk-ext4-open-load-001).
Take each lookup request from its current issue. Use the same board
volume and check the installation before submitting the selected
range and before releasing the ordered reply. Only that handoff
supplies the next port and the report to the filesystem. Check the
assignment again on the final result. A directory grant cannot
release the file. The file window needs the exact file grant and
its own unspent tickets from this lookup. Return only the bytes
selected by that window, even when the device returns a full block.

TK-DEC-729 renews a session when its remaining interval cannot cover
the owner's next positive ticket count. Recheck the mount and
partition. Derive the device and generation from that partition
and request a [driver reservation](#tk-block-tickets-001) from the
current device supply. The supply cursor must be at or beyond the
old exclusive end. Other consumers may have advanced it. The entire
count must fit before the supply limit.

At confirmation, repeat the calculation on the current session with
the original supply bounds and count. Require the exact five-field
receipt. On success discard the whole old tail, retain only the new
prefix and preserve the scan and byte capacity. Otherwise keep the
session unchanged. Never roll back an accepted driver reservation,
even when the session refuses its receipt. Keep the reservation,
receipt and successor private to the serialized owner.

TK-DEC-820 binds one renewal to the retained session. Give the
filesystem the current device supply and a count. It derives the
request from that supply, checks the device lifetime and retains
the exact proposal until confirmation. A refusal still passes the
unchanged supply to the driver with no request.

Confirm using the mount and a single report containing the previous
and replacement selections, receipt and remaining device supply.
Require the exact proposed receipt and its corresponding successor
cursor and limit. Check the original session against the previous
selection and the renewed session against the replacement. On any
failure keep the original session and discard the replacement. The
driver's successor remains authoritative even if neither selection
is available. A report never restores a spent prefix.

TK-DEC-822 lets the owner take the confirmation directly into
one open or stat search. Consume the current report in the same
call and keep the prefix private. Use the renewed session, selection
and exact reserved interval for the search. Check that the
confirmed cursor and exclusive end equal the proposal. A failed
or unnecessary renewal returns the old session without a prefix.
It cannot spend even the previous tail.
After confirmation, a refused search keeps the renewed interval
available. Once the first read is issued, retire the entire prefix
as for any other search. Use only one successor.

TK-DEC-730 uses the same prefix allocation for a [stat search](#tk-ext4-stat-path-001)
and a subsequent open. The stat request identifies the mount, suffix,
follow choice and link allowance. Verify its own directory decision.
Keep the stat query on that reader alone. Require another delegation
and permission for an open, even when both searches resolve the same
inode. Never let a reader borrow the next ticket outside its assigned
prefix. A miss or exhausted read authority cannot grant file access.

TK-DEC-731 keeps the unused part of a successful lookup's prefix
with the [regular file opening](#tk-ext4-open-load-001). Derive
the opening and interval from the same completed component. Require
the file decision before reporting backing to the VFS. Preserve
the exact description proposal, observed and granted views and
the original index or leaf map source.

After confirming the description, the owner can start its first
provider window without supplying any additional tickets. Pass the
retained cursor, end and capacity to the member loader. The mount's
successor is never a source of tickets for this window. A successful
open with an empty interval still has a backing. Stored bytes still
require separate allocation and data reads. Retire this handoff after
use and carry any further windows through the existing collection
protocol. Replay prevention and ownership of the description remain
with the serialized caller.

TK-DEC-823 keeps the first file window on its issuing mount.
Take the terminal result directly from the issued lookup. Bind
the granted file to the mount, partition, original assignment
bounds and byte capacity. Keep only the lookup's unused tickets
for storage. The mount's remaining grant stays separate.

Check this binding before releasing the backing or open result,
starting the provider window, selecting a block, accepting a
storage report or offering bytes. An overlapping assignment on
the same partition is insufficient. A mismatched observation
reveals nothing. A report against a missing or changed assignment
cancels active work, including a wait or an outstanding offer.
Keep terminal states stable and discard late replies. Cancellation
does not replace draining outstanding storage operations.

Use the [member loader](#tk-ext4-open-load-001) for both an inode
leaf and an external extent tree. While an index request is pending
only the index consumes the report. Advance to allocation and data
using that loader's remaining tickets. Do not retry a failed index
as a leaf or treat a failed read as a hole.

TK-DEC-824 retains this assignment through the
[collection](#tk-ext4-file-collection-001) and any
[following read](#tk-ext4-file-series-001). Accept a VFS proposal
only against the current assignment. Loss at submission cancels
active work without confirming anything. Check again when returning
the confirmation to the [VFS](immutable-file-description.md#tk-vfs-range-advance-001).
Withhold the entire reply on mismatch, even when the bytes agree.

Return the partial loader or start the next window only on this
same assignment. Keep the grant, backing and map inside the mounted
reader. Only a final confirmation can supply a subsequent window.
The serialized owner must discard a stale collection, retire
outstanding work and resolve publication before the next request.

TK-DEC-845 joins the [mounted offer](#tk-ext4-file-collection-001)
and [VFS confirmation](immutable-file-description.md#tk-vfs-range-advance-001)
in one serialized step. Stage only an actual offer on the current
assignment. It carries the file cursor but no confirmation. While
waiting for storage keep the original read instead. A staged offer
alone cannot authorize the next window.

At collection take the current assignment again. Derive the piece
from the mounted read and let the VFS propose its receipt. Give
that report to the same mounted read. Use only its checked reply to
advance the call. Return the call and collection together so a
partial call retains the exact continuation and a complete call
retains the file map. Never accept a caller-supplied receipt for
this transition. A replacement assignment or a new call starting
at the same suffix cannot confirm the piece.

The owner serializes the whole step under one observation. For a
partial read, resume the returned collection on the current mount
and service any pending storage request before staging another offer.
Keep the final transfer private until copy and publication decisions.
Identical immutable values do not enforce exclusive use or revocation.

For [TK-DEC-849](immutable-file-description.md#tk-vfs-range-advance-001)
retain the final collection with the proposed delivery. Take its
checked reply on the current assignment when accepting the delivery,
when offering the copy and when publishing the result. Never replay
an earlier reply across these observations. Losing the assignment
after a copy prevents publication but cannot undo the copy.

TK-DEC-850 places that last pair of checks in the x86-64 startup
binding. Retain the held VFS delivery and its root collection
together. The caller supplies the current mount and volume selection
alongside the current table and files at each boundary. Take the
reply directly from the retained collection. Neither operation
accepts a separate reply. A matching copy receipt cannot stand in
for an unavailable collection. The serialized caller remains
responsible for keeping the pair together and reporting the current
assignment truthfully.

TK-DEC-852 connects the [pending VFS delivery](immutable-file-description.md#tk-vfs-range-advance-001)
to a staged mounted offer. Use the same assignment throughout
collection. Obtain the piece from the staged cursor, submit the
VFS report to that cursor and apply only its checked reply. Return
the delivery and resulting collection together. Keep the saved
target arguments outside the storage report. For a partial reply
continue with the returned cursor. For a final reply pass the
result directly to the startup binding. On refusal discard it.
An absent root or a missing offer cannot satisfy a pending read.

TK-DEC-853 retains the issuing assignment alongside that delivery
from the first request. A replacement collection can have the same
file view, request and bytes. Check the original mount number,
partition, assigned interval and capacity independently of the
collection at each piece, copy offer and publication. On loss pass
no volume to the filesystem. An absent initial assignment remains
absent. The caller must keep this original source with the delivery
and discard the full operation on loss. A later window after a
valid renewal starts with its own assignment.

TK-DEC-855 binds the [original provider window](immutable-file-description.md#tk-vfs-range-advance-001)
and assignment together before starting the file reader. Derive
the window from the pending VFS delivery. An absent selection,
an invalid mount number or a delivery without a fresh window
cannot establish this source. Pass the file, checked selection and
fresh request together to the [member loader](#tk-ext4-open-load-001).
It still checks the exact open and its grant. After a prefix the
same delivery can continue but cannot start another reader.

Require the saved window as well as the issuing assignment at
collection, copy and publication. A second open on the same volume
or another interval on the same open cannot supply this source.
The portable selection includes neither the target destination
nor the original register values.

TK-DEC-856 keeps one [collection](#tk-ext4-file-collection-001)
from the first storage request through confirmation. Before a
piece is confirmed it may hold the complete reader, including an
unfinished index walk. This state supplies no reply, map, budget
or renewal. A confirmed prefix can itself require more storage.
Use its exact continuation for the next request.

Accept a storage report only for a pending request on the current
assignment. Retain the reader across a wait. Once storage resumes,
drop any prefix receipt and obtain the next confirmation from the
new offer. A late report cannot replace an offer or a completed
collection. A changed assignment cancels active work and withholds
any previous confirmation. Restoring the original selection cannot
revive the returned state. The serialized owner still drains any
outstanding transport operations.

TK-DEC-857 schedules a [pending delivery](immutable-file-description.md#tk-vfs-range-advance-001)
and its reader together. Keep the saved source, VFS delivery and
collection together across storage reports. Expose a storage request
only while that delivery is waiting and its original selection is
current. An outstanding request takes precedence over collection.

In one turn either wait for storage or collect at most one piece.
When a report answers an outstanding request, apply it to the same
collection and make that decision again on its successor. A report
without an outstanding request cannot consume the next offer. A
partial confirmation keeps its returned collection, even when the
next piece needs no storage. A failed reader with neither a request
nor a piece refuses the delivery. Keep a completed result unchanged
on the current assignment. Loss of the saved selection retires the
operation even during a wait. Retire the old state on every turn.

TK-DEC-735 connects this first window to the
[process file collection](immutable-file-description.md#tk-vfs-range-files-001).
Use the same slot proposal for delegation, the granted member and
installation. Select the installed reference through the read adapter.
Only the selected description may supply the provider request.
Confirm the offered piece in both directions before reporting any
bytes for delivery. The copy receipt and target decision determine
the result and shared position independently of storage completion.
The next provider request still needs its own ticket authority.

## TK-EXT4-GROUPS-001

TK-DEC-681 derives a half-open group interval and the first block
beyond its [fixed metadata](../knowledge/common/kernel-design.md#lk-core-ext4-018--group-metadata-placement)
from the checked primary. Clip the last group to the actual block
count. In a group carrying a superblock include one block, the
whole rounded descriptor table and all reserved descriptor blocks.
Decline a truncated prefix, META_BG, sparse_super2 or an unchecked
source. A group without a copy has an empty prefix.

With more than one group, FLEX_BG makes the first descriptor
insufficient to exclude metadata from data reads. Keep the
[local reader](#tk-ext4-block-001) closed in that case, including
its file and index consumers. Reading an inode table alone remains
a distinct observation.

TK-DEC-682 starts the scan with an [allocated root](#tk-ext4-allocation-001).
Reuse its first descriptor. Bind a caller grant of consecutive tickets
and a descriptor byte budget to the remaining groups. Reject a short
grant or a collision with any of the four original tickets. Publish
one exact [descriptor request](#tk-ext4-descriptor-001) at a time,
in group order. An absent, stale or invalid reply invalidates the
scan. Completion requires every descriptor, including groups with
uninitialized bitmaps.

Check each pair of bitmaps and whole inode table against the volume
and, without FLEX_BG, its own group. Retain every nonempty fixed
prefix and all three movable ranges as disjoint half-open intervals.
Check a later prefix against earlier movable metadata too. Retain
each group's bitmap location, checksum halves and initialization
flags separately in group order. Reservation of an uninitialized
object permits no use of its contents. This scan reads no backup
bytes and cannot establish their integrity or a stable device view.

TK-DEC-683 selects an initialized root extent from a complete scan.
Apply the [root map checks](#tk-ext4-block-001) to the whole selected
run against all reservations, including those outside the requested
block's group. Select the descriptor by the physical block's group
number. The bitmap's own location does not determine the group it
describes. Decline an uninitialized block bitmap.

Use the original region and the selected descriptor's bitmap and
checksum. Exclude the four root tickets and all consumed descriptor
tickets from both reads. Keep the existing checksum, whole delivery
and padding checks. In the covered prefix require all reserved
intervals intersecting this physical group, clipped at both ends.
Test the requested block relative to the same group start. Only an
allocated result permits a data request with a distinct ticket.
Retain the inode seed, actual logical position, feature word and
total inode count for the [directory reader](#tk-ext4-directory-001).

TK-DEC-685 keeps the original descriptor bytes and ticket for each
group, in group order, alongside the reservations. Derive the
bitmap fields from this record for both block and inode reads.
Use a complete scan to locate the [ordinary inode](#tk-ext4-lookup-001)
by dividing its number minus one by the checked inodes per group.
An invalid number, internal inode, incomplete scan or uninitialized
inode table yields no bitmap request. Check the original four
tickets and the consumed descriptor range before selecting the
[inode bitmap](#tk-ext4-allocation-001). This is a storage operation.
A pathname lookup also requires a completed directory search and
the full history of tickets used since the scan.

TK-DEC-693 separates an in-progress scan from the snapshot held by
a directory walk. Retain the checked geometry, original tickets,
root inode data, grant, reserved intervals and descriptor rows as
one immutable observation. An incomplete scan cannot start a walk.
Thread the same snapshot through every directory block, member
bitmap and inode selection. Recover the exact checked geometry for
each existing allocation check. The snapshot grants no access and
does not establish that the backing medium is stable.

## TK-EXT4-BLOCK-001

TK-DEC-469 reads the [extent map](../knowledge/common/kernel-design.md#lk-core-ext4-006--extents-and-block-allocation)
of a checked inode. Inspect the complete leaf before returning a
mapping. Distinguish invalid data, a required external node, a hole,
an unwritten run and initialized data. Keep the requested physical
block with the bounds of its run. Require disjoint logical and physical
ranges, correct order in the logical domain, and exact bounds including
the high word. The inode contains at most four such entries.

TK-DEC-470 starts from the [allocated root](#tk-ext4-allocation-001).
Use the inode flags, actual directory length and retained primary
geometry. Exclude the primary metadata span, both bitmaps and the
known inode table from the selected run. The ordinary first-group
reader stops on an unsupported layout or a block in another group.
It cannot infer space from unused bytes at the end of the partition.

TK-DEC-471 checks the block bitmap from that descriptor. Use a fresh
ticket and request the whole filesystem block. Verify the range and
all returned bytes. Check the descriptor checksum fields against the
covered prefix, the padding beyond the group, the local metadata bits
and the selected bit. A cleared bit, an uninitialized bitmap or a
stale result cannot produce a data request.

TK-DEC-472 selects one full directory block only after allocation.
Carry the mapping and both ticket identities through receipt. Neither
a checksum nor a set bit proves exclusive ownership. A live filesystem
also needs the complete metadata exclusion map, journal handling,
supported feature checks and a stable view during the read. No block
observation can publish a directory entry on its own.

TK-DEC-839 shares the region, four metadata tickets, physical
group layout, checksums and extent mapping between the two block
plans. Keep the allocation evidence distinct. The local plan
identifies both bitmaps and its table. The [complete scan](#tk-ext4-groups-001)
identifies the physical group's bitmap, the excluded descriptor
ticket interval and all reserved ranges. Check that interval for
both the bitmap and the data request. Only the local plan can
start the local child walk. This changes the printed Topal plan
inside the kernel, with no change to the storage requests or
Linux application interface.

## TK-EXT4-EXTERNAL-TREE-001

TK-DEC-669 extends the [block decoder](#tk-ext4-block-001) with
separate index and external leaf operations. Use [the pinned extent
layout](../knowledge/common/kernel-design.md#lk-core-ext4-006--extents-and-block-allocation).
Keep the inode-only reader's refusal of an external tree. Never
interpret an index as a sequence of data runs.

An inode index can start above logical block zero. Each child inherits
its starting key and an exclusive limit from the next key or the
parent's limit. The limit at the root is 4294967295. Check every
entry before returning any child. Require the exact expected depth,
at most five at the root. Reject an empty index, a repeated child,
a key outside the inherited range or a child outside the allowed
filesystem blocks. Carry the child block, remaining depth and both
logical boundaries together. Exclude every child block from later
allocations as soon as its index is accepted.

An external node's prefix contains the header and all capacity
slots. Require the first entry of a nonempty node to match its
parent's key. Check the last logical end against the inherited limit.
Keep every allocated physical interval disjoint from all earlier
data, nodes and supplied exclusions, including unwritten storage.
Only initialized runs enter the file table. An empty leaf contributes
no runs. These structural checks alone establish neither a checksum
nor allocation. The caller must retain the inode identity, geometry
and known directory and metadata exclusions.

TK-DEC-670 walks the external tree in logical order, one supplied
block at a time. Retain the checked inode's checksum seed, filesystem
block width, allowed block range, pending children, exclusions and
initialized runs. Prepend newly checked children to the unvisited
siblings. Each step consumes one child and can introduce only children
of smaller depth. Every discovered block stays excluded for the
remainder of this walk. No storage address grants permission to read.

Require the exact pending request and one complete block of octets.
Bound the declared capacity by the block before locating the checksum.
Use CRC32C over the header and every capacity slot with the retained
seed. The checksum and any bytes after it are outside that prefix.
Only a matching receipt can add children or file runs. A missing,
extra, reordered or invalid reply invalidates the walk. While any
requests remain, expose neither initialized runs nor a final allocation
map. A complete walk with no initialized runs is valid.

The storage owner must still check allocation, bind each transfer
to a fresh ticket and preserve one immutable file and device view.
The tree reader alone cannot establish those facts or authorize
file access.

## TK-EXT4-INDEXED-FILE-001

TK-DEC-671 connects an [external tree](#tk-ext4-external-tree-001)
to a [verified regular file](#tk-ext4-file-001). Keep the direct
inode-only path separate. For the ordinary local group, use the
plain file encodings supported by the existing reader. Derive the
block width, group boundaries, checksum seed and extent root from
that member. Reserve both bitmaps, the inode table, all containing
directory runs and all earlier directory ranges. Reject a bad file
interval before issuing any new storage request.

For each pending node start with the regular [allocation check](#tk-ext4-block-001).
Require the matching full bitmap and a set bit before requesting
the node. Check both replies against the selected device, generation,
ticket, byte range and supplied space. Retain every consumed ticket
from lookup through the final data read. Separate the private walk
from its storage requests. The storage owner saves the complete
pending state and resumes it only from a matching block receipt.
No caller-supplied run table can stand in for the completed walk.

Once every child is checked, use the [ordinary file cursor](#tk-ext4-file-001)
with the same member, position, count, geometry and ticket history.
An incomplete walk cannot supply a file piece, including zeros at
a hole or EOF. Keep this explicit reader separate from path lookup
and ELF ticket planning until those owners account for the additional
I/O. An [open map](#tk-ext4-data-ranges-001) may use the same tree
walker with no byte request.

TK-DEC-838 keeps one copy of the verified member, block layout
and file bounds across the three stages of an indexed file.
While walking, retain the purpose, tickets, tree and pending
request. At completion keep either the checked runs and open
description or the checked runs, tickets, interval and validated
file action. Construct the ordinary cursor from that same member
and layout when observing or scheduling the action. Neither
completed result can accept another index receipt. A map alone
cannot produce a file action.

TK-DEC-672 schedules the index checks for a [direct VFS window](#tk-ext4-file-load-001).
Require the matching member view and an exact nonempty range before
starting. Retain the next ticket, exclusive end and block space.
Each bitmap or node needs one usable ticket and a full block of
space. Waiting preserves the request. Missing or contradictory
delivery gives a read failure. A mismatched receipt or exhausted
grant gives an unavailable load. Cancellation discards the pending
index. Terminal results ignore later index reports.

When no index request remains, take the resulting ordinary file
load. Start it with the original file step and the unspent grant,
including the consumed ticket history. The data owner follows
the existing piece confirmation and cancellation rules. The VFS
still verifies the final application transfer. This handoff applies
to a single member. It does not size a program's full set of reads.

TK-DEC-696 extends TK-DEC-671 to regular files selected through a
[complete group scan](#tk-ext4-groups-001). Keep the selected
storage layout, file bounds and lookup history together from the
inode through the last file piece. A local file still uses the
first group's limit and metadata. A grouped file uses the volume
limit, the target inode's checksum seed, every scanned reservation
and the containing directory's runs. An incomplete scan supplies
no storage layout.

For each external child use its physical block to select the
allocation bitmap, even when the child, its parent and its data
lie in different groups. Check the bitmap and node on separate
fresh tickets. Feed the exact physical block from the verified
allocation to the [tree reader](#tk-ext4-external-tree-001).
Retain its exclusions across the whole tree. Check every child,
including those outside the requested window, before offering
any bytes or ranges. A missing allocation, bad checksum or
conflicting reservation invalidates the walk.

A direct interval, [open read](#tk-ext4-open-load-001) and
[map before reading](#tk-ext4-data-ranges-001) now share this
selection. Keep their respective receipt and ticket rules. Once
the map is complete, choose each data bitmap independently from
the same scanned volume. A completed map alone cannot supply
data. The [private program path](#tk-ext4-stat-path-001) has
separate request and grant checks.

## TK-EXT4-DIRECTORY-001

TK-DEC-473 uses [linear directory blocks](../knowledge/common/kernel-design.md#lk-core-ext4-007--linear-directory-blocks)
from the [root block reader](#tk-ext4-block-001). Keep the file type
feature and inode count with the selected block. Require the exact
tail and checksum under the inode seed. Reject missing file types
and the extra directory data format. Leave indexed, inline,
encrypted and casefolded directories to their own decoders. Do not
publish a name or interpret an index as a plain list of entries.

TK-DEC-474 first checks the record sequence as data. Start at offset
zero, advance by the declared stride and stop exactly at the tail.
Use the block length to bound work. Every record must occupy at least
12 bytes. Require room for the name and check all records including
unused slots. An active entry needs a nonempty name with no zero or
slash byte, a supported file type and a valid inode number. Keep names
as bytes. Retain the exclusive end of each slot as an offset in this
block. A type hint cannot establish the target inode's type.

TK-DEC-475 checks the first block of the root. Require the first two
entries to be `.` and `..` for inode 2 with directory or unknown type. Reject any later occurrence.
Reject duplicate active names within the block. Discard unused entries.
A late error invalidates the entire result. Keep the checked block and
its identity with any names. Multiple blocks, global uniqueness, path
lookup, target allocation and Linux directory cookies remain separate
obligations.

## TK-EXT4-ITERATION-001

TK-DEC-476 assembles the [linear root](../knowledge/common/kernel-design.md#lk-core-ext4-008--linear-directory-iteration)
in logical block order. Preserve the start of each active slot relative
to the whole file. Account for all unused slots, gaps at block ends
and wholly unused blocks. Require the two [root anchors](#tk-ext4-directory-001)
in block zero. Check duplicate names across the whole directory and
allow distinct names for the same object. Translate the ext4 type hint
to the Linux directory type. The cookie for a row is the next active
start or the directory length, even when the caller can hold only one
record. No partial sequence is a listing.

TK-DEC-477 retains the allocated root and walks its complete
[block mapping](#tk-ext4-block-001). Require a supported plain
directory. Decline a one-block root with the compatible directory
index feature since the iterator may use hash positions. Obtain each
bitmap and data block with separate tickets, fresh across the entire
walk. Use the same retained root for each logical block. Match a
receipt to the current request and check every leaf under the root
inode seed. A missing block, stale ticket or invalid final record
invalidates the walk. Return rows only at exact EOF. The owner must
still establish a stable, authorized filesystem view.

TK-DEC-478 connects these rows to the
[measured VFS listing](directory-description.md#tk-vfs-directory-listing-001)
and [x86-64 record encoder](x86_64-directory-records.md#tk-x64-dirent-001).
Use the same listing for all pages. Test a rejected transfer, a
short page spanning the block boundary and EOF. Keep storage offsets
out of the internal cursor and preserve target-independent name bytes.
These checks do not authorize a mount or establish target allocation,
permissions, live I/O or copy completion.

TK-DEC-684 makes [one complete group scan](#tk-ext4-groups-001)
the source of every logical block in a linear root listing. Keep
the original inode, descriptor reservations and consumed descriptor
tickets across block boundaries. Select the physical group afresh
for every block, even within a contiguous extent. Retain every
subsequent allocation and data ticket until the walk ends. Apply
TK-DEC-477 including the single-block hash restriction, root anchors,
duplicate checks, cookie calculation and publication only at EOF.
A grouped listing supplies no member or inode allocation decision.

## TK-EXT4-LOOKUP-001

TK-DEC-479 retains the first ordinary inode number and five internal
file numbers from the [checked primary](#tk-ext4-checksum-001).
Use the revision-specific threshold and exclude each internal
number before ordinary slot selection. Do not apply this policy to
the dedicated root reader or the raw inode format checks.

TK-DEC-480 looks up one exact component in a
[complete linear root](#tk-ext4-iteration-001). Require 1 to 255
nonzero octets excluding slash. Leave dot components to the path
walker. Distinguish an absent name from a malformed request,
unavailable listing, reserved target or missing allocation evidence.
Resolve a hit against the same root's inode map. Use the existing
[slot checks](#tk-ext4-allocation-001) and a fresh ticket distinct
from the root and all directory reads. Never select by the directory
cookie or a caller-provided inode number.

TK-DEC-481 rechecks the request on delivery. Require the exact slot,
its own identity-dependent checksum, a live link count and an ordinary
[mode and size](../knowledge/common/kernel-design.md#lk-core-ext4-009--ordinary-directory-targets).
Keep the selected name and hint, root origin, target inode, generation,
mode, links, flags and length together. The mode supplies the actual
type even when the directory hint is unknown or disagrees. This is
metadata evidence. The owner must still check access and stability.
Other groups, symlink contents, file data, mounts, device operations
and publication in the VFS require separate checks.

TK-DEC-686 resolves a component from the [completed grouped listing](#tk-ext4-iteration-001).
Use the same exact-name and miss rules as TK-DEC-480. A hit
requires the [inode bitmap](#tk-ext4-groups-001) for the group
selected by that directory entry. Keep the name, hint, number,
scan and every ticket together. Before verified allocation expose
neither a positive result nor an inode slot. A malformed component,
ineligible inode, uninitialized table, wrong delivery, bad checksum
or clear bit cannot establish absence.

Only a matching, allocated bitmap can supply the ordinary member
reader. Exclude all earlier tickets, including the bitmap ticket,
when requesting and verifying the slot. Apply TK-DEC-481 unchanged.
Retain the original scan with the selected member. Leave grouped
file contents and child traversal unavailable to the local reader.

TK-DEC-697 keeps only a completed selection with a verified
target. Bind one checked inode allocation to the exact directory
origin, ticket history, name, inode number and hint. The local
origin retains the directory, path and query. The grouped origin
retains the complete group scan. Keep the verified inode and
summary with this selection.

TK-DEC-831 stores the [path](#tk-ext4-path-001) and query once
per selected member. Keep the current and parent inode numbers,
visited inodes, reserved ranges and relative prefix together.
Preserve the query kind, original spelling and access flags even
when the path joins components with a single slash. For a local
selection retain the directory. For a grouped selection retain
the checked geometry, directory, tickets, grant and descriptor
rows. Restore the scan with the ranges from that same path.
An absent geometry still gives an invalid scan.

A miss, pending bitmap, unallocated target or grouped directory
without its member observation cannot supply the selection.
Consumers requiring a lookup recover only the selected case, with
the same origin and allocation. This representation adds no new
way to select a member, authorize a request or read a slot.

## TK-EXT4-FILE-001

TK-DEC-482 selects the next [file interval](../knowledge/common/kernel-design.md#lk-core-ext4-010--regular-file-contents)
from a byte position and count. Require a plain regular file with
inode-resident extents. Limit each answer by the request, EOF and
the next filesystem block boundary. A valid zero count or EOF gives
an empty answer. A hole or unwritten extent supplies zeros only
within that interval. Invalid or external mappings are unavailable.

TK-DEC-483 starts from the [verified target](#tk-ext4-lookup-001).
Retain its name, inode, root and earlier tickets. For initialized
data, exclude overlaps with the containing directory's inode-resident
runs as well as [known metadata](#tk-ext4-block-001). Require a
fresh block bitmap receipt and a set allocation bit before asking
for a data block. Match the complete block before exposing only
the selected bytes. A failed transfer cannot supply zeros or EOF.

TK-DEC-484 validates both leaf maps once. Keep at most four initialized
runs. Reject the file if any such run overlaps a directory run, even
when the first requested bytes are elsewhere. Omit unwritten storage
from the retained data addresses. Keep the same target, remaining count
and ticket history across pieces. The owner advances explicitly, at most
one block per piece. For an owner assembling a range, provide a
checked advance that matches the exact piece position and bytes
before selecting another piece. A mismatch or subsequent failure
supplies no more bytes. This check covers local assembly only.
The provider never commits a shared descriptor position. The VFS
owner must establish access, retain a stable view and account for
actual user delivery. These values alone cannot establish global
ownership of filesystem blocks, journal recovery or data integrity.
There is no architecture-specific address or user pointer here.

TK-DEC-689 extends the same cursor to a regular member of a
[grouped root](#tk-ext4-groups-001). Keep the completed scan and
the verified member together. The directory supplies the containing
extent map. The target supplies the file size, representation and
file map. Validate both leaves against the volume bounds and reject
any initialized file run touching a reserved interval or the
containing directory, including runs beyond the requested window.
Keep unwritten storage out of the initialized runs.

For each stored piece use TK-DEC-683 with the file's logical and
physical block. Select the physical group's descriptor even when
the inode, directory and bitmap occupy other groups. Exclude the
complete search history, member bitmap, slot and every consumed
file ticket. Require a fresh checked block allocation and exact
data reply before releasing the clipped bytes. A hole, unwritten
interval or EOF requires no storage request. This path supplies no
permission to open the file. External maps need their own reader.

## TK-EXT4-RANGE-001

TK-DEC-487 derives the [VFS view](immutable-file-description.md#tk-vfs-range-read-001)
from the selected regular inode and its table. Two names for the same
inode can agree. Another partition, generation or inode cannot satisfy
the same request. Require a matching view from the VFS before starting
one [file read](#tk-ext4-file-001). Keep that cursor through any block
boundary. Derive the view on every piece from its retained target.
Never label arbitrary bytes with the requested identity. A waiting or
failed read has no piece to deliver. Provider acceptance and application
delivery are separate observations. Neither confers authority to open
a file or mount a volume.

## TK-EXT4-DATA-RANGES-001

TK-DEC-552 supplies [sparse seek information](../knowledge/common/kernel-design.md#lk-core-ext4-014--sparse-file-positions)
from the same immutable target used for [file reads](#tk-ext4-file-001).
Require the positive description identity, exact observed and granted
view, matching regular target and a stable owner confirmation that no
additional cached data contributes to the map. Withhold the entire
map if any of these is unavailable.

Validate the file representation and complete inode leaf with the
same directory exclusions as a read. Return the description, view
and ordered half-open logical byte intervals of initialized storage.
Clip each interval to file size and omit empty intervals. Keep
adjacent intervals in logical order even if the physical addresses
decrease. Gaps and unwritten runs contribute no data in this profile.
A valid empty list describes no data. A missing map means the search
cannot proceed. Never report a malformed leaf as a sparse file.

The logical intervals give no physical addresses, read grants or
allocation receipts. Searching the completed map consumes no storage
tickets. A subsequent read still checks the selected block's
allocation before using any stored bytes.
The owner must keep the file and cache observation stable for the call.
Live cache tracking remains open.

TK-DEC-675 allows a [regular open](#tk-ext4-open-load-001) to
prepare the map before the first read. Require the original
positive description, both views, the retained target and the
bounded ticket grant. Choose the decoder from the inode. Keep
the map request distinct from a request for bytes. An inode leaf
needs no tickets. An external tree spends a bitmap and a node
ticket per child, with the same checks, waiting and cancellation
as an indexed read. Never request file data or publish a prefix
while preparing the map. Only complete validation supplies a
map, even for an empty file.

The [final collection](#tk-ext4-file-series-001) of a read can
also supply its complete map. Both paths retain the description,
target, map and remaining grant together. Require fresh confirmation
of the cache condition before each projection to logical intervals.
The [VFS](immutable-file-description.md#tk-vfs-range-extent-001)
checks the description, view and live reference before using the
result. A missing map cannot stand for a file with no data.

The owner may start a read from that same pinned map. Use the same
identity, interval, allocation and remaining ticket checks as a
later window. The owner must retire superseded grants and keep
the media stable. The map confers no new access.

TK-DEC-690 uses the [same verified leaf](#tk-ext4-file-001) for
both an open file's data ranges and its byte reads, including a
file selected from a grouped root. Keep the existing description,
view and cache checks. A later extent conflicting with any group's
metadata invalidates the whole range list. A valid file containing
only holes and unwritten extents supplies an empty list. A subsequent
read of initialized storage must still select its own allocation
bitmap. No physical group information crosses the VFS boundary.

TK-DEC-692 permits a grouped regular open to prepare its inode leaf
before any read. Retain the same [complete scan](#tk-ext4-groups-001)
and check the file bounds and every run before returning a map. No
ticket is spent. The first stored read must still exclude all lookup
tickets and verify the allocation bitmap for its physical group.
A group-zero decoder cannot establish allocation for a child
elsewhere on the volume. Route an external index through the
[scanned reader](#tk-ext4-indexed-file-001) before publishing a map.

## TK-EXT4-FILE-DEMAND-001

TK-DEC-623 counts the storage tickets for one [file load](#tk-ext4-file-load-001)
before the owner reserves a grant. Use a nonempty window wholly
inside the file, after clipping by the VFS. Require the complete
inode leaf, containing directory and ancestor exclusions used for
[logical data ranges](#tk-ext4-data-ranges-001). An unavailable
map or invalid window gives no count. A valid window entirely in
a hole or unwritten storage needs zero tickets.

Intersect each initialized byte interval with the window. For a
nonempty intersection `[a, b)` and filesystem block width `w`, the
block count is `floor((b - 1) / w) - floor(a / w) + 1`. Each block
needs a fresh allocation bitmap ticket and a data ticket, including
a partial block. Sum over the validated runs with exact integers.
Do not expand a file length into a list of blocks. Count separate
windows independently, even if they revisit a block.

This is the demand for a successful read in this profile. It excludes
lookup, VFS and [segment tickets](elf-placement.md#tk-linux-elf-page-demand-001).
It cannot establish allocation, grant freshness, block capacity,
media stability or successful delivery. Every actual read still
requires the original selections and receipts.

TK-DEC-624 binds the count to one [idle program file](#tk-ext4-program-idle-001).
Require the [complete current observation](#tk-ext4-program-versions-001)
and select the retained object and description, independently of
storage order. Use the retained target's geometry and both leaves.
The caller supplies only the identity and the proposed byte window.
Return the identity, next ticket, exclusive end and number of tickets
needed for that window. Preserve the count even for an exhausted grant.
An unavailable observation, unknown identity or invalid range gives
no result. Counting changes no cursor. The owner must bind any
[renewal](#tk-ext4-program-renew-001) to the same observation and still
check each request when reading.

TK-DEC-676 keeps the complete map from the last confirmed private
read with that [idle backing](#tk-ext4-program-idle-001). Use
the same map for window demand, [split spans](#tk-ext4-piece-demand-001)
and later reads, even after replacing the ticket grant. Before a
map is available, only a fully validated inode leaf can supply a
count or start a data read. A missing external map gives no count.
Never infer a zero demand from its absence.

The map belongs to the pinned member, object and description.
Retain it with that file through pairing, changes in storage order,
renewal and the final VFS receipt. A partial collection cannot
replace the map. Every initialized read still needs fresh bitmap
and data tickets. Count only those data operations here. Lookup
and map preparation have their own receipts and stay excluded
from future grants.

## TK-EXT4-PIECE-DEMAND-001

TK-DEC-626 counts the [block tickets](#tk-ext4-file-demand-001)
for a nonempty list of file spans, each split into separate reads.
Use the validated data map once. Check every offset and length
against the file, including spans of zero bytes. Count overlapping
spans independently. Require a positive transfer limit and a page
width that is a power of two in the unsigned 64-bit range.

The [ELF placement rule](elf-placement.md#tk-linux-elf-placement-001)
preserves the file offset within a page. Split at every page boundary.
Within each page start a new piece at the beginning of the span or
the page, whichever comes later, and then at every transfer limit.
Passing through a hole or an extent boundary does not restart this
sequence. A zero-length span or zero tail needs no storage tickets.

For each initialized intersection with a span, split the count into
the first page portion, any further whole pages and a last remainder.
In each nonempty portion count the blocks touched, then add one
for every piece boundary strictly inside the portion that falls
inside a block. A boundary at a block start already separates two
blocks. Each resulting block visit costs two tickets, even on a
second visit to the same block.

Count the coincident boundaries by filtering the sequence of piece
starts for alignment to 2, 4 and so on up to the block width. At
each doubling the current stride is either already aligned or its
successive starts alternate between aligned and unaligned. Keep
all, none or every other start accordingly. This takes at most 16
steps for a supported block size. Whole pages have identical counts
because the two widths are powers of two. Use multiplication for
repeated whole pages and exact integers throughout. No list may
grow with the number of blocks, pages or transfer pieces.

The result covers successful reads under this splitting rule. The
owner must keep the same files, page width, spans and limit and
still check grants and actual replies. This count cannot confirm
that a load or allocation will succeed.

## TK-EXT4-FILE-STAT-001

TK-DEC-554 observes [file attributes](../knowledge/common/kernel-design.md#lk-core-ext4-015--regular-file-attributes)
on the retained plain regular member. Require the same positive
description and matching target, observation and grant as for a
[data search](#tk-ext4-data-ranges-001). The owner must confirm a
stable Linux inode with 32-bit IDs, current times and no pending
allocation adjustments. Refuse an unavailable confirmation, unmappable
all-ones user or group, or any invalid nanosecond value.

Return the description identity and complete view with the raw user
and group, preferred block size, allocated sectors and access,
modification and change times. Decode sectors using the checked
filesystem features and inode flags. Keep the checksum's original
extension boundary even when a large inode with zero extra size
uses the expanded time fields. For a short record or partial extension,
each missing time extension contributes zero. Preserve negative seconds.

The observation uses no read tickets. It provides neither a verified
extent map nor permission to access the file. The mount and descriptor
owners must still bind the device, caller identities and live reference.

## TK-EXT4-FILE-LOAD-001

TK-DEC-542 schedules one [range request](#tk-ext4-range-001) from
the [VFS](immutable-file-description.md#tk-vfs-range-read-001).
Require the exact verified file view and a nonempty interval entirely
inside that file. Zero and EOF are already handled by the VFS.
The owner supplies a positive first ticket, an exclusive end at or
above it and nonnegative reusable block capacity. The loader retains
one [file cursor](#tk-ext4-file-001) and its ticket history throughout.
Only a storage request needs an available ticket and full block space.
Holes and unwritten extents can therefore supply a piece even with an
empty ticket interval.

Derive the selection from that cursor and grant. The owner submits
it and supplies [reader reports](#tk-virtio-reader-001) without
choosing a replacement ticket or capacity. Waiting without delivery
preserves the selection. Contradictory or missing delivery is a read
failure. Require a matching complete block before advancing the cursor
and consuming one ticket. A bitmap and its data use separate tickets.
Never turn a failed read into zeros or EOF.

Offer one versioned piece at a time. Before advancing, require the
owner's confirmation of the exact view, offset and bytes accepted
into the private VFS assembly. Also match its next window against the
retained cursor, including the remaining length. Only acceptance of
the final piece with no next window completes the load. Unavailable
selection, a mismatched reply or an out-of-order operation while
active makes the load unavailable. Cancellation discards an outstanding
selection or offer. Terminal states ignore later input. The owner still
retires outstanding I/O, pins the file and mount and decides whether
to publish the [application transfer](immutable-file-description.md#tk-vfs-range-descriptor-001).

TK-DEC-621 shares one internal step between the loader and the direct
[file reader](#tk-ext4-file-001). A successful step holds the cursor
once, alongside either the next block action or the offered bytes.
The direct reader exposes the existing waiting or piece result. The
loader checks its own grant before scheduling a block. For example,
when the final ticket supplies the last initialized block, a following
hole can still supply zeros after the exact receipt. A following
initialized block would require a fresh bitmap ticket. A failed
step supplies neither a request nor a piece on either interface.

## TK-EXT4-OPEN-LOAD-001

TK-DEC-546 retains the verified member target with a successful
[regular file open](#tk-ext4-open-001). Keep the description identity,
observed and granted views together with the lookup, inode and ticket
history used for that open. The public backing report to the VFS
still carries just the identity and the two views.

Start a [file load](#tk-ext4-file-load-001) from that retained open
and an [initial provider request](immutable-file-description.md#tk-vfs-range-provider-001).
Require the same positive description identity and the full nine-field
view, even for two opens of the same inode at the same offset. Select
the target only from the retained open. Use the existing checks on
the target, range, tickets and capacity without repeating the pathname
lookup. A missing request, directory, link step, unresolved open or
mismatch supplies no selection and no file bytes.

The serialized owner associates a backing with a description only
after the table and file owner agree. It keeps both pinned through
the last reference and discards a failed proposal. The request
records a checked decision. Matching numbers alone cannot authorize
a read, pin the media or establish a live reference. This contract
uses no target-specific register layout or queue format.

TK-DEC-673 gives the open owner one entry for both inode leaves and
[external trees](#tk-ext4-indexed-file-001). Check the description,
granted and observed views, retained member, interval and grant
before selecting a block. Use the inode depth only to choose the
decoder. Require that decoder to validate the entire map. Never
retry a rejected map in the other format. A leaf goes straight
to the file loader. Its holes need no ticket. An external map
first spends tickets on the bitmap and node for each child.

Retain the original description, start and amount through waiting,
all metadata requests and all data pieces. The caller takes the
file load when there is no further index request. Only an
[identified receipt](#tk-ext4-file-collection-001) may advance
that load. A direct window still has no description and accepts
only the direct receipt. These rules also apply to equal views
and byte ranges belonging to different opens.

TK-DEC-695 applies this entry point to a grouped regular file
with an [inode leaf](#tk-ext4-file-001). Keep the same open,
view, interval, grant and exclusions used for a local file.
After the complete scan, verify every run against the directory
and volume reservations. A leaf has no pending index request.
Hand the remaining grant to the file loader unchanged. Stored
data requires a fresh ticket for its physical group's bitmap
before a separate ticket for the block. An external tree must use
[the same scan for the index](#tk-ext4-indexed-file-001).

## TK-EXT4-PROGRAM-LOAD-001

TK-DEC-573 binds the first [private program window](exec-input.md#tk-vfs-range-main-window-001)
to the completed [metadata search](#tk-ext4-stat-result-001).
The serialized owner must retain that search through approval and
[acquisition](exec-input.md#tk-vfs-range-main-001). Require a fresh
private grant for the final query, positive description identity
and complete storage view, with the media and metadata still stable.
Recheck the terminal regular member against the query. Final link
following must be enabled. An earlier link, directory, miss, trailing
separator, incomplete search or different query supplies no file.

Keep the verified target and ticket history with that private file.
It supplies no application open result. Require the first provider
request to match the private description and storage view. Use
the [open file checks](#tk-ext4-open-load-001) for range, tickets
and capacity and the [identified collection](#tk-ext4-file-collection-001)
for each piece. Only a final collection can start a [subsequent
window](#tk-ext4-file-series-001) from the remaining ticket grant.
The owner authorizes inspection before the request, consumes the
initial grant once and retires the storage state on release. No
metadata report by itself permits a read.

For a [mounted interpreter](interpreter-file.md#tk-vfs-range-retained-001)
retain its own completed search and private grant. Use its description
for both the first [window](interpreter-file.md#tk-vfs-range-retained-window-001)
and all subsequent collections. Each file keeps its own storage state.
The same block may supply both reads. Require a fresh ticket and
allocation check for each.

## TK-EXT4-PROGRAM-STORAGE-001

TK-DEC-597 keeps the [private file](#tk-ext4-program-load-001) and
its unused block tickets with the storage owner between VFS reads.
At acquisition the owner confirms the mapping from the VFS object
to that private file. Require a positive object and description,
matching observed and granted views, a positive first ticket, an
exclusive stop at or above it and nonnegative block capacity.

Start a nonempty window only on idle storage. Match the pending
[VFS ticket](interpreter-file.md#tk-vfs-program-ranges-001) and
provider request. Require the same object, description and offset,
the complete pinned view and exactly the requested count clipped
at file end. Keep the original unclipped ticket. A completed answer
cannot start another read. The VFS alone handles empty reads and
EOF. Zero fills need no storage transition.

Use the [file loader](#tk-ext4-file-load-001) for block responses
and its [identified collection](#tk-ext4-file-collection-001) for
each VFS receipt. Only the matching transition can acknowledge
that piece. After the last one, wait for the VFS to confirm the
same original ticket and return the assembled byte list. Check the
delivered length and the final acknowledged slice. The VFS retains
and checks all earlier pieces. Never reconstruct the file from the
final slice alone.

Only then return idle storage with the verified target, description,
first unused block ticket, stop and capacity from that final
collection. A crossed window, cancelled transfer, incomplete reply
or mismatched confirmation permits no continuation. Discard failed
storage and retire outstanding work before release. The owner
serializes operations, verifies fresh approvals and media, and
prevents reuse of tickets and superseded values. These computations
perform no I/O and cannot establish those live guarantees.

## TK-EXT4-PROGRAM-DELIVERIES-001

TK-DEC-616 lets the owner apply an ordered list of completed block
deliveries to one [program window](#tk-ext4-program-storage-001).
The result must agree with supplying each delivery in turn to the
single-report operation with waiting false. Keep the ticket, grant
history and other file unchanged. Only the active [file loader](#tk-ext4-file-load-001)
processes reports. For an empty list preserve the entire state,
including any receipt awaiting confirmation.

Return the request immediately before the final delivery, or no
request for an empty list. This observation is independent of whether
that delivery matched. Only the resulting state can supply a piece.
An invalid delivery cannot be repaired by a later one. An extra
delivery while offering a piece invalidates the load. The owner still
checks each request before submission, bounds the list and handles
waiting, cancellation and VFS confirmation separately.

## TK-EXT4-PROGRAM-WINDOW-001

TK-DEC-618 groups the start of one [private read](#tk-ext4-program-storage-001)
and its [completed deliveries](#tk-ext4-program-deliveries-001) in the
storage owner. Take the pending VFS answer, provider request and ordered
reports together. Return the resulting storage and one observation of
the initial block request, the request before the last delivery and
the piece available after all deliveries. The requests describe what
was pending, even when the last report was refused.

An empty list leaves the newly started read intact. A partial batch
can continue from the returned storage. Neither case may invent a
piece. A failed start cannot consume a report or offer bytes. Use the
same checks as the separate operations, including for a completed
answer, a busy owner or an invalid delivery followed by a valid one.
The observation cannot acknowledge a read. The VFS still checks the
piece and confirms the receipt before storage can return to idle.

## TK-EXT4-PROGRAM-IDLE-001

TK-DEC-619 separates the state between [windows](#tk-ext4-program-window-001)
from the state of a running transfer. Only an idle store can supply
the private files for the next window. Preserve both backings in
storage order, including each verified target, object, description,
capacity, remaining tickets and complete grant history. A single
file stays single. An absent, active, failed or cancelled store, an
offered piece and a collection awaiting confirmation supply no idle
files. Converting that failure back to storage must give no store.

The [final receipt](#tk-ext4-program-storage-001) can produce the
idle state directly. Apply all the same ticket, data and collection
checks. A failure cannot recover the files from the start of the
window. The [version comparison](#tk-ext4-program-versions-001)
requires the same current ordered VFS and format observations even
when the caller already has an idle state. Retiring a VFS answer,
keeping media stable and preventing reuse of superseded values
remain separate owner obligations.

## TK-EXT4-PROGRAM-MAP-001

TK-DEC-677 prepares one [idle private file](#tk-ext4-program-idle-001)
for [sizing](#tk-ext4-file-demand-001) and reading. Require the
complete ordered [version observation](#tk-ext4-program-versions-001)
and the selected object and description. Find the backing by both
identities in either storage order. Only storage already acquired
for this private reader may supply the member, block grant and
capacity. An application open or a caller-provided extent table
cannot supply the map.

An existing verified map needs no further metadata requests.
Otherwise use the [open map decoder](#tk-ext4-data-ranges-001).
Charge the bitmap and node for every external child to this file's
grant. Keep the original bounds in the [history](#tk-ext4-program-history-001),
including all tickets spent preparing the map. A leaf inside the
inode spends none. Hold the other file unchanged throughout.

Waiting without delivery preserves the exact request. A crossed,
missing or contradictory report, invalid node, insufficient grant
or cancellation supplies no idle files. The owner retires any
outstanding transfer. Ignore further input after a terminal result.
Only a completed map and a fresh observation matching the original
order and both complete views may return the idle files. Keep the
selected file first internally, with the first unused ticket. The
owner must keep the media stable, serialize transitions and discard
superseded values. Preparation produces no application file data.

## TK-EXT4-PROGRAM-TRANSFER-001

TK-DEC-620 separates the [active transfer](#tk-ext4-program-storage-001)
from the [idle files](#tk-ext4-program-idle-001). An active transfer
keeps the complete collection, original VFS ticket, grant history and
other file. Only a serving store has a transfer. Restoring it must
recover that serving store, including any unconfirmed receipt. A
missing transfer supplies no store, no receipt and no idle files.

Starting a [window](#tk-ext4-program-window-001) directly from idle
files must give the same requests, piece and continuation as starting
from their store. Carry the transfer through collection and compare
the VFS answer before returning to idle. Preserve all rejection and
continuation rules, including a failed last delivery, the empty
[delivery batch](#tk-ext4-program-deliveries-001) on an existing
receipt, a short collection and an answer for the other description.
Changing representation cannot retire a VFS answer or renew a grant.

## TK-EXT4-PROGRAM-PAIR-001

TK-DEC-598 admits a second [private file](#tk-ext4-program-storage-001)
only while holding one idle file. The caller can discover the
interpreter after reading the main file. Keep all earlier ticket
use in force. Each file has an independent verified target, object,
description, block capacity and half-open ticket interval. Reject
overlap between the original intervals, including tickets already
spent on the first file. Empty intervals contribute no tickets.

Require distinct descriptions. As in the [VFS pair](interpreter-file.md#tk-vfs-range-retained-001),
if the two files share an object or the same version of an inode on
the same volume, their complete views must agree. Distinct names
can identify the same file. The owner checks both object mappings
and permissions against the VFS selections before joining them.
Joining cannot establish the namespace mapping or authorize access.

Select by description and check the object, provider and complete
window on that file. Keep the other file idle and unchanged until
the read finishes. Never retry a failed selection on the other file.
On success advance only the selected grant. A failed join or window
provides no usable pair. Do not silently continue with one file.
The owner serializes both readers and also reserves disjoint tickets
for search and any other operations on the same queue.

## TK-EXT4-PROGRAM-VERSIONS-001

TK-DEC-612 reconciles three observations at an idle boundary before
using a program's file versions for a storage-backed load.

1. Take the current ordered object, description and size triples
   from the format owner after its approval and reader checks.
2. Obtain the [full VFS views](interpreter-file.md#tk-vfs-program-views-001)
   from the same readers, with the main file first.
3. Check every object, description and complete view against the
   [idle storage](#tk-ext4-program-storage-001). Require the same
   number of files and the same sizes as the current triples.

The [paired store](#tk-ext4-program-pair-001) keeps the last reader
first. Allow either internal order. The VFS views and current triples
must agree in file order. Distinct descriptions of the same file
still need two rows. On success return the original ordered triples.
A missing, extra, repeated or changed row, no storage or an outstanding
transfer withholds every version. A spent grant still identifies the
file. This check neither consumes tickets nor allocates more.

Repeat the check after a window has been accepted and retired and
before accepting completion, including work with no file reads.
Only the live owner can ensure that all observations are current,
derive from the same transaction, and still have stable media and
permission. Do not use a previous list to recover from a failed check.

## TK-EXT4-PROGRAM-HISTORY-001

TK-DEC-609 checks the [storage grant](#tk-ext4-program-storage-001)
against the ticket history retained by the [file reader](#tk-ext4-file-load-001).
Reject an interval containing any prior ticket, from the original
root observations through the selected file's inode read. Compare
the actual tickets with the inclusive start and exclusive stop.
An empty interval consumes nothing. A gap between observations can
still supply tickets.

On [joining two files](#tk-ext4-program-pair-001), check each original
grant against the other file's history too. Include tickets spent
before the join. A shared observation such as the verified root can
appear in both histories. Neither reader may allocate its ticket.
These checks use one queue's ticket domain. They cannot rule out
reuse by operations outside the two histories. That remains the
live owner's responsibility.

TK-DEC-614 retains the original bounds of **every** block grant
on each private file. The active cursor still has a single next
ticket and exclusive end. Store one half-open interval per grant,
independent of its width. Carry that history through block replies,
VFS confirmation and return to idle. Neither consumption nor
retirement frees an earlier ticket for reuse.

On joining two files compare every interval with the other file's
search and every interval on that file. Check both directions for
the searches. An empty interval contains no ticket. Adjacent grants
and unused gaps between disjoint intervals remain available. Do
not replace the history with a single span across a gap.

TK-DEC-700 applies the same checks to a [grouped metadata
lookup](#tk-ext4-stat-path-001). Obtain the history from the
verified member, just as when restarting a retained file map.
Require the complete group scan. Exclude all four initial tickets,
every additional group descriptor read, every directory block
and bitmap read, the selected inode bitmap and the inode slot.
An unavailable source cannot supply an empty history.

Check the complete interval at acquisition, on joining another
file and on [renewal](#tk-ext4-program-renew-001). Keep the
original file identity and view when calculating demand. The
storage grant permits no change to the volume, description or
provider window.

## TK-EXT4-PROGRAM-RENEW-001

TK-DEC-615 lets the owner supply more block tickets after inspecting
the program tables. The required segment reads may only become known
after the metadata windows have spent their grants. Keep the selected
files and their original pins. Never reopen either pathname to obtain
more tickets.

Use the [idle version check](#tk-ext4-program-versions-001) on the
complete reader set. The owner supplies the object and description
to renew, the exact next ticket and exclusive end still held for
that description, and a new half-open interval. Match the description
independently of which file was read last. Require a positive first
ticket and a strictly greater end. Exclude both lookup histories
and [every grant](#tk-ext4-program-history-001) on both files,
including the whole unused suffix of the grant being replaced.
Gaps remain usable. A direct load checks its one file.

On success retire the entire prior interval, including unused tickets.
Keep the verified target, object, description, capacity, prior bounds,
other file and storage order. Record the new interval and start at its
first ticket. A mismatch, a pending read or an outstanding VFS answer
withholds the whole result. The owner must use only the successful
successor, serialize transitions, check current approvals, bound the
number of grants and reserve tickets against all other queue users.
Renewal itself issues no request and does not guarantee enough
capacity or tickets to complete the remaining reads.

TK-DEC-622 renews both [idle files](#tk-ext4-program-idle-001) in one
operation when the program and interpreter both need new grants.
Check the full views and ordered versions once against the original
pair. Require two different descriptions, even when both refer to the
same inode. Each proposal must match its own object, description and
remaining interval in that pair. Either proposal can come first.

Apply the single-grant exclusions to both intervals. Also exclude the
first new interval from the second. Adjacent intervals remain valid.
Return the pair with both new grants and both histories, or no idle
files at all. Never expose a partially renewed pair. This is a pure
decision over one observation. The queue owner must still reserve
both intervals and serialize the change with other work.

TK-DEC-625 takes two proposed file windows and one owner-supplied
ticket interval. Require two different descriptions under the same
complete idle observation. Compute [both counts](#tk-ext4-file-demand-001)
from those retained files. Use the proposed window order even if
the storage order differs. The interval must have a positive first
ticket and an exclusive end at or above it.

Keep a current grant when it covers the window, including a hole
that needs no tickets. Otherwise replace the grant with the exact
count starting at the first unassigned ticket of the supplied
interval. Retire the entire old grant. A short remaining grant
cannot be combined with part of a new one. Check each replacement
against both search histories and all prior grants. Leave a surplus
suffix with the owner. Never skip a conflicting ticket. A missing
count, invalid interval, collision or shortage withholds both files.

This decision sizes one read on each file. It neither consumes the
read tickets nor promises coverage of later windows. The owner must
reserve assigned tickets against other work before using the result.
All [read checks](#tk-ext4-program-storage-001) still apply.

## TK-EXT4-PROGRAM-SPANS-001

TK-DEC-628 sizes idle block grants for all stored pieces of a fresh
[segment plan](elf-placement.md#tk-linux-elf-file-spans-001).
Require the complete idle views and ordered versions. Match the
main object, description and size first and the interpreter's
second if present. A missing main file, omitted or extra interpreter,
changed order or changed version withholds all storage. Both files
must carry the same page width and piece limit.

Use the [piece count](#tk-ext4-piece-demand-001) on each retained
target. Apply the [same renewal checks](#tk-ext4-program-renew-001)
to the aggregate per file, with the main file first. A direct load
has just one count. Keep sufficient grants, including for files with
only zero lengths. Retire a short grant in full. A refusal at either
file withholds both. The owner still has to reserve the assigned
intervals, keep the same plan and serialize the actual requests.

The inputs describe how much work to cover. They cannot establish
plan identity by themselves. Neither the observation nor this sizing
operation authorizes a read. Check the original file versions, actual
piece tickets and all storage replies throughout delivery.

## TK-EXT4-PROGRAM-ALLOCATION-001

TK-DEC-630 lets the queue owner reserve the exact prefix assigned by
[span sizing](#tk-ext4-program-spans-001). Keep the proposed files,
the original ordered versions and the three ticket boundaries together.
Report the supplied first ticket, the first unassigned ticket and the
supplied exclusive end. The middle boundary comes from the same
calculation that assigns the last grant. Never report any interval
if either file fails, even after a successful first replacement.

An offer of [25, 37) with replacements of six and four tickets reports
(25, 35, 37). Reserve [25, 35) together. The suffix [35, 37) stays with
the owner. If both grants already suffice, report (25, 25, 37) and
reserve nothing. This says nothing about other uses of the suffix.

For confirmation, require an explicit owner observation matching all
three boundaries, even for an empty prefix. Check the complete current
file views against the proposed files and the original version order.
Return the idle files together only on success. A changed order, stale
view, absent observation or changed boundary withholds both files.
The existing sizing interface still returns a proposal for callers
that already control the supplied interval.

These are pure decisions. The owner must bind the observation to the
same live request, serialize reservation against other users and retire
unused reservations on cancellation. Equal numbers alone cannot prove
ownership, freshness, authorization or exclusive access to a queue.

## TK-EXT4-PROGRAM-METADATA-001

TK-DEC-680 reserves block tickets for one
[pending inspection read](elf-files.md#tk-x64-elf-inspection-read-001).
Use the full idle views and ordered versions from the same
observation. The main file alone supplies the first three kinds
of request. With an interpreter attached, the second description
supplies its own header and table. Select the last file in that
verified order, regardless of internal storage order. Match both
the object and the description. Keep the format's tag opaque.

Require a nonnegative offset and a positive count. Clip the count
at the observed file size only for [block demand](#tk-ext4-file-demand-001).
EOF and empty replies remain with the VFS. Preserve the full ticket
for confirmation. A hole can require no blocks. The allocation
cannot establish VFS capacity, read permission or successful I/O.

Keep the existing grant if sufficient. Otherwise use the exact
replacement prefix from a positive half-open ticket interval.
The [history rules](#tk-ext4-program-history-001) apply to both
files, including spent lookup, map and data tickets. Leave the
other grant intact. Require the original request and recheck both
views and ordered versions when requesting and confirming the
[reservation](#tk-ext4-program-allocation-001). Require the exact
device, media generation and three ticket bounds, even for an
empty assignment. A mismatch returns no idle files.

The owner serializes the operation, confirms that the format
request is still current, excludes other queue users from the
reservation and retires abandoned work. It must still give the
unmodified ticket to the [VFS](interpreter-file.md#tk-vfs-program-ranges-001)
and complete the ordinary transfer and receipt checks.

## TK-EXT4-FILE-COLLECTION-001

TK-DEC-549 binds [each piece](#tk-ext4-file-load-001) to the
[open that started the load](#tk-ext4-open-load-001). Keep the
description identity, original offset and selected amount with the
cursor through partial transfers, block changes and sparse pieces.
Only a load from a matching open can confirm a [VFS proposal](immutable-file-description.md#tk-vfs-range-advance-001).
A direct inode read has no such identity.

Keep the two receipt forms separate. Only a direct inode load
may advance from a piece and remaining window alone. Supplying
that shorter receipt to an active open-bound load invalidates it,
even if the bytes and remainder match.

At an offer, check all three original fields before accepting the
piece. Require the exact offered view, offset and bytes, and the
exact remaining window from that same cursor. Return the next
loader state and the confirmation together. A nonfinal piece
requires a successfully scheduled continuation, including an
immediate offer from a hole. A final piece requires completion.

On disagreement, missing evidence or exhausted resources return
no confirmation. An out-of-order report invalidates an active load.
Failed, cancelled and complete loads keep their terminal disposition
and issue no further confirmations. The owner uses only the reply
from the current transition. It must still ensure serialized delivery,
stable media, retirement of outstanding transfers and copy publication.

## TK-EXT4-FILE-SERIES-001

TK-DEC-550 lets one description serve another read from the unused
part of its block ticket grant. Only the [collection](#tk-ext4-file-collection-001)
that confirms the final piece of an open file can start the next
load. Keep the verified target, description identity, first unused
ticket, exclusive stop and block capacity together in that final
collection. The completed loader itself carries no grant. A partial
reply, direct inode read, failure, cancellation or further input to
the terminal state supplies no continuation.

Require a fresh [VFS request](immutable-file-description.md#tk-vfs-range-provider-001)
for that same description. Check its full view and byte range again
against the retained target. Start a fresh file cursor with the
original lookup exclusions. Recheck allocation for initialized data,
even on a second read of the same block. No caller-supplied target,
ticket or capacity can replace the retained values. An empty interval
still permits holes and unwritten extents. EOF needs no load.

The serialized owner consumes the final collection once and supplies
the next request only after resolving publication. A failed copy can
leave the position unchanged and a positional read can select another
offset. Neither restores consumed tickets. Keep the backing pinned and
the grant exclusive across calls. Immutable values alone cannot ensure
single use, exclude overlapping grants or establish a live descriptor.

TK-DEC-674 keeps the complete verified [extent map](#tk-ext4-indexed-file-001)
with the final collection. It applies equally to inode leaves and
external trees. Take the map and backing together from the cursor
that supplied the last accepted piece. The next request can start
anywhere in that file. Never carry the previous range, offer, bytes
or allocation receipt into the new read. Keep the media pinned
and unchanged for the lifetime of the map.

Recover the original lookup and inode ticket exclusions from the
retained member. Tickets spent on metadata and data in earlier
windows of this grant are strictly below its next ticket. Keeping
that lower bound avoids accumulating a list of every read made by
the description. Never reset it, including on a failed application
copy. Reading the same initialized block again needs two fresh
tickets. Reading an already mapped hole needs none.

TK-DEC-691 applies this rule to a [grouped file](#tk-ext4-file-001).
Retain its verified placement and complete map in the final collection.
For each next request from this description recover the original lookup
tickets, including the directory reads, member bitmap and inode slot.
Preserve the remaining grant and redo allocation even when reading the
same block again. Reject a different description, stale view, wrong
piece or already spent grant. A sparse interval still needs no ticket.

## TK-EXT4-FILE-RENEW-001

TK-DEC-736 counts tickets for a new [provider request](immutable-file-description.md#tk-vfs-range-provider-001)
on the [completed file map](#tk-ext4-file-series-001). Require a
positive matching description, the complete file view and the same
partition including the generation, alignment and transfer limit.
Check the entire nonempty byte window against the retained file size.
Report the description, next unused ticket, exclusive end, retained
byte capacity and total ticket count for this window.

Use the [retained map](#tk-ext4-data-ranges-001) to count two reads
for every initialized block touched, including a partial block or a
repeat of the previous request. A hole or unwritten run needs zero.
Require space for a full block if any storage read is needed. A
missing map or invalid request yields no count. This observation
neither spends tickets nor establishes current allocation.

TK-DEC-737 plans one window on this map. Keep the target, map,
description, byte capacity and exact request together. If the unused
interval covers the count, keep it and require no reservation receipt.
This includes sparse reads with zero tickets. Otherwise retire the
short tail on acceptance and request the entire count from the
[device supply](#tk-block-tickets-001). Require the first ticket
at or above the prior exclusive end. The split must fit the current
supply. In either case exclude every original lookup ticket from
the interval the window will use.

Recheck the partition at handoff. Require the exact device, media
generation, first ticket, split and supply limit on a new reservation.
Reject a missing or unexpected receipt. Only then start the
[mapped read](#tk-ext4-file-series-001). A refusal gives no loader.
The serialized owner must retain the original map until acceptance,
retire the plan after one decision and preserve every driver advance,
even on a late refusal. Keep the map and backing pinned. Derive the
next map only from the accepted final collection.

TK-DEC-738 connects the [installed descriptor](#tk-ext4-root-session-001)
to successive windows. After resolving the copy and target result,
select the description again from the current file collection. Derive
the storage request from that position. Use the last final collection
to supply the map. Any fresh reservation must use the current device
supply outside the entire interval already assigned to the mount,
including any unused tickets still held for later lookups. Confirm
the second window in both directions. At EOF return zero without
requesting tickets or issuing another load.

TK-DEC-825 applies the count before starting a later window on the
[mounted reader](#tk-ext4-root-session-001). Check the mount and
the entire current selection before consulting its final collection.
Derive the region, retained map and ticket interval from those
values. Report the description, next ticket, exclusive end, space
and demand only for a valid provider request.

Start directly only when the file interval covers the entire request.
One remaining ticket cannot fund a bitmap and its data. In that case
issue neither read and keep the final collection for renewal. A
zero-ticket range still needs an exact assignment and a valid request.
The mount's own unspent tickets remain available for other lookups.

TK-DEC-826 uses a [volume reservation](#tk-x64-q35-root-001) to
fund a later read when the file is short. Use the same mounted
collection and the driver's current supply. The new interval
must begin at or beyond the end of the **entire** selection
that issued the file, even when the file's own grant ends earlier.
Request all tickets for the window. Keep the provider request
and verified map in the plan. A covered window, stale owner or
unusable supply yields the unchanged supply and no proposal.

At handoff require one board report with both selections, the
exact receipt and the matching successor supply. Check the original
mount and assignment again. The replacement keeps the partition
and byte capacity and covers exactly the reserved prefix. Bind
the new file reader to that replacement. The root session keeps
its own assignment. It cannot spend the file's replacement, and
the file cannot consume the session's unused tickets.

The serialized caller keeps the final collection until acceptance,
consumes the plan once and preserves the driver's successor even
when the board withdraws the volume. A failed confirmation starts
no read. Never resubmit the same accepted reservation.

## TK-EXT4-DESCENT-001

TK-DEC-492 checks the two [leading entries](../knowledge/common/kernel-design.md#lk-core-ext4-011--child-directories)
against the current and parent inode numbers. At the root both are
2. Below it, derive both numbers from the verified traversal. Keep
the physical order and type checks, reject missing or duplicate
names and retain the same pair on continuation blocks. Check every
block using the current directory's own checksum seed.

TK-DEC-493 keeps all physical ranges of ancestor directory leaves,
including unwritten ranges. Require an initialized first block and
disjoint ranges for each new directory. Refuse initialized file data
overlapping any of these ranges, even if a different run supplies
the first requested byte. Keep all existing allocation, group and
metadata checks. This protects the traversed chain only.

TK-DEC-494 starts the next [linear walk](#tk-ext4-iteration-001)
from a [verified member](#tk-ext4-lookup-001). Require a directory
mode, a supported layout and a matching observation from the owner
that grants traversal. Bind the grant to the same partition, object,
generation, size, mode bits and links as the [regular view](#tk-ext4-range-001).
Keep directory and regular observations separate. Retain the checked
allocation map, the ancestor inode numbers and all prior tickets,
including the selected directory's inode ticket. Reject an ordinary
component naming the current directory or any ancestor. Only a
completed walk can start another lookup.

The caller supplies one authorized descent at a time and retains
the stable mount and credentials. This interface cannot interpret
parent traversal, symlinks, mount crossings, indexed directories
or changes to the namespace. No storage observation grants access.

TK-DEC-703 extends these rules to a child of a
[complete group scan](#tk-ext4-groups-001). Start the grouped
root with the metadata reservations and all the root and
descriptor tickets. Carry them once through each lookup. Append
each subsequent ticket as the reader accepts its reply. A child
retains the same geometry, descriptor rows and reservations.
It takes its directory bytes and checksum seed from the granted
member. It cannot supply a new root, allocation or scan.

Before the first child read, check all parent extent ranges
against the existing reservations and add them to the child's
exclusions. Check the entire child map against that set, including
unwritten extents. Use the full volume bounds. Later directory
maps and initialized file data must still exclude all ancestor
and metadata ranges. Check the physical group's bitmap before
each block delivery.

Carry the current and parent inode numbers, every visited
directory and the selected prefix through the grouped search
and inode selection. Check both [leading entries](../knowledge/common/kernel-design.md#lk-core-ext4-011--child-directories)
against those numbers. Reject a hit on any visited directory
before requesting its bitmap. A failed traversal supplies no
lookup or missing-name result.

## TK-EXT4-DIRECTORY-INDEX-001

TK-DEC-713 validates a [direct index root](../knowledge/common/kernel-design.md#lk-core-ext4-019--indexed-directory-search)
on a stable checksummed volume. Require one exact block of
octets, the current and parent inode numbers from the traversal,
the two dot entries with their exact spans and directory or
unknown hints, eight bytes of index information, depth zero
and no extra flags. Accept plain name formats 0 through 2.
Require zero reserved words. Check the inode-seeded CRC over
the active prefix and zeroed tail, excluding unused slots.

Require the exact table capacity and a positive count equal
to the number of blocks after the root. Bound the count before
reading any slot. Accept a permutation of all logical blocks
from one through that count. Reject reserved address bits,
aliases and gaps. After the implicit zero boundary require
increasing unsigned bounds, permitting equal odd continuation
bounds. A complete map allows checking every leaf in logical
order without trusting the index to skip a block. This check
alone supplies no names, lookup result or listing positions.
The one-level extension below uses a separate depth check.
Hash routing and indexed iteration remain separate obligations.

TK-DEC-714 adds a separate [exact search](#tk-ext4-search-001)
for that layout. The volume must support directory indexing and
the typed entry format without extra data. Require precisely
the extents and index inode flags and room for one root and
at least one leaf. Check a single ordinary component before
requesting a block. Keep all existing allocation, checksum,
traversal, ticket, inode and access requirements. Never pass
an index to the linear decoder or retry it as a plain block.

On block zero retain only the verified dot entries at positions
zero and twelve. Require the complete index check above before
the first leaf. Visit every other block in logical order. Each
must supply a [verified leaf](#tk-ext4-directory-001) under
the directory's inode seed. Check names against all preceding
names, including both anchors. Withhold hits and misses until
the full directory passes. Discard all intermediate positions
on completion. Refuse indexed listings and cookies.

The supported view assumes correctly placed names on a stable
volume. An exhaustive search avoids trusting a hash to exclude
a leaf. It can differ from Linux on damaged volumes with valid
checksums and names in the wrong hash ranges. Validation of
name placement and Linux recovery behavior remain open.

TK-DEC-715 applies the same checks to a [grouped descent](#tk-ext4-descent-001).
Use the selected child's full size, own seed, parent identity
and complete extent map. Its index and leaves may occupy different
groups. Keep both sets of allocation reads and all tickets in
the same serialized operation. Match the original byte spelling
for [metadata](#tk-ext4-stat-path-001) or [open](#tk-ext4-path-001)
even when the stored path omits repeated separators. A regular
file behind the child still needs an independent grant and
[fresh data tickets](#tk-ext4-open-load-001).

TK-DEC-717 admits [one interior level](../knowledge/common/kernel-design.md#lk-core-ext4-020--one-interior-directory-level)
through a separate depth-one check. Keep the root anchors, version,
reserved fields, count checks and checksum. Require space for one
or more leaves per interior block and at most the combined table
capacity. Reserve every interior block before accepting a child.
Keep each logical block number with its inherited lower and next
upper boundary, using 2^32 for the last upper boundary.

Require a zero owner, canonical whole-block span, zero name length
and zero type at each interior block. Verify the table at byte eight
and its own checksum. Use the same ordered-boundary rule across
tables as within them. Equality is possible only for odd continuation
boundaries. Each logical pointer must fit 28 bits, be positive,
be within the file and be fresh across all tables. A table check
by itself supplies neither a name nor a complete coverage result.

TK-DEC-718 binds the verified ranges and accumulated logical block
numbers to the same walk as the lookup, including while waiting for
allocation and data. Before reading the root, bound the file by the
maximum number of blocks a full depth-one tree can describe. Use
the actual depth and count for the tighter root check. Reject any
unsupported depth. Continue to forbid indexed iteration.

Visit the entire file in logical order. The root alone assigns
the interior role. Check every other non-root block as a leaf,
including leaves that occur before their referring table. A node
contributes pointers only. Keep the two dot entries and the active
names private until exact EOF. At that point require the number
of distinct reserved pointers, including the root's children, to
equal the number of blocks following the root. Since every pointer
is in range and every block was checked in its assigned role, this
proves complete coverage. Discard the reservations and return only
the exact search result. Missing coverage, a malformed late block
or a duplicate name invalidates the whole walk.

TK-DEC-719 exercises this rule at the [delegated metadata boundary](#tk-ext4-stat-result-001).
A leaf in a different block group can contain the final name
before the last interior read. Wait for the complete walk before
requesting that file's allocation bit or inode. Keep the exact
original spelling through [mount confirmation](immutable-file-description.md#tk-vfs-path-stat-001),
including separators omitted from the stored member path. Use
only the confirmed file attributes for the [x86-64 result](boot-stat.md#tk-x64-mount-stat-001).
The directory blocks, their allocation and their inode supply no
fields of the target record.

## TK-EXT4-SEARCH-001

TK-DEC-495 separates [one exact name](../knowledge/common/kernel-design.md#lk-core-ext4-012--lookup-and-iteration)
from an ordered listing. A plain block-backed inode without the index
flag may be searched even when the filesystem supports directory
indexing. Keep all existing feature, length and format checks.
The plain search refuses indexed inodes. Only the [separate index
path](#tk-ext4-directory-index-001) may handle them, and only on
a filesystem with the feature.
Accept only an [ordinary component](#tk-ext4-lookup-001). Translate
the matched type hint exactly once. Never infer the inode type from it.

TK-DEC-496 binds the root search to that name before requesting a
bitmap. Check [every block](#tk-ext4-iteration-001) and both leading
identities. At exact EOF keep the requested name and its match or
definite miss. Release the intermediate rows. Supply no listing, byte
cookies or second lookup on a search result. Refuse an incomplete
or invalid search. Keep the existing linear iterator and its cookie
restrictions, including the refusal to list one block in hash order.

TK-DEC-497 applies the same search to a [granted child](#tk-ext4-descent-001).
Each descent explicitly selects a new name or a listing. Never inherit
the parent's query. Preserve the checked allocation, ancestor exclusions,
freshness and grant conditions across the transition. A successful
search selects the same inode request as a listing lookup, with the
same tickets and target checks. Neither result grants access. Deeper
indexes, hash cookies and namespace changes remain separate obligations.

TK-DEC-687 binds the [grouped root walk](#tk-ext4-iteration-001)
to one exact component before the first block request. Apply the
same eligibility checks as TK-DEC-495. In particular a single plain
block can answer that search even when the filesystem's directory
index feature prevents a linear listing. Preserve the query across
physical group boundaries. Only after the last block passes may a
miss become definite or a hit request its [inode bitmap](#tk-ext4-lookup-001).
The result supplies neither listing positions nor a second search.

## TK-EXT4-COMPONENT-LOAD-001

TK-DEC-541 connects one pending [exact search](#tk-ext4-search-001)
to the [reader reports](#tk-virtio-reader-001) through the
[selected inode](#tk-ext4-lookup-001). Accept a plain or delegated
name search, including one in a granted child. Refuse a listing,
a completed walk or an unavailable walk. The serialized owner pins
the view, grants consecutive positive tickets up to an exclusive end
and supplies reusable result capacity. Check the bound, history and
capacity before each request. Require a ticket only when a read is
needed. Each complete block consumes one ticket, however many device
transfers it takes. Check all directory blocks before selecting an
inode. With allocation already checked, a hit requires one further
ticket for its exact slot.

Retain the checked predecessor and selection together. The owner
submits that selection and returns a report without supplying a new
ticket or capacity. Waiting without a delivery preserves the request.
Waiting with bytes or completion without bytes ends the operation
as a read failure. Match the complete region, ticket, offset, declared
count and actual length before advancing the corresponding decoder.
Exhaustion, mismatches and invalid metadata cannot establish absence.
Cancellation prevents later reports from advancing the lookup. The
owner must still retire any outstanding read and recover the port.

Only a completed miss retains the walk for the [open owner](#tk-ext4-miss-001).
Preserve the distinction between an independent search and a delegated
request. Only the checked inode supplies a member target. Neither
outcome grants access, spends a descriptor or authorizes another
component. This protocol operates on byte selections on either board.
Queue operation and stable media remain provider obligations.

TK-DEC-688 extends the same loader to a [grouped exact search](#tk-ext4-search-001).
A miss consumes no more tickets. A hit needs a separate allocation
read before the slot. Apply the same report, cancellation, capacity
and ticket rules to this intermediate request. If the grant ends
after the last directory block or after the allocation reply, fail
the hit without issuing another read. Never report a miss for a
clear bit, a damaged bitmap or an exhausted grant.

Retain the checked map, full ticket history and exact match together
at EOF. Derive the slot and the final target from this selection
alone. An independent grouped search carries no open or stat grant.

## TK-EXT4-STAT-PATH-001

TK-DEC-558 carries the [namespace stat delegation](boot-stat.md#tk-vfs-stat-link-001)
through the [component loader](#tk-ext4-component-load-001) without
reserving a descriptor. Retain the positive mount owner, exact relative
suffix, final follow choice and nonnegative link budget in a separate
query. The root grant must match both that request and the allocated
root view. Independent searches, listings and open requests cannot
establish a stat result, even if they find the same inode.

Expose the retained request only for a completed selection or a
confirmed miss on the same component. For descent require a fresh
matching grant for the directory, consume the checked prefix and use
the next ordinary component. Repeated separators between components
are equivalent during traversal. A changed spelling in the grant is
still a different request. Preserve the visited directories, extent
exclusions and remaining ticket interval. Do not follow a link or
turn a missing next component into a listing.

TK-DEC-699 applies TK-DEC-558 to a complete group scan. Use
the [same root view](#tk-ext4-path-001) as the grouped open and
the ordinary stat route check. Store the original query with the
scan. Preserve the mount owner, spelling, follow decision and
link budget through both the inode bitmap and slot reads. Only
a completed target or confirmed miss may return that query. The
root decision and attribute grant remain separate. A missing
allocation is not a missing name.

The [private file reader](#tk-ext4-program-load-001) can use a
terminal regular member selected this way only with its own
matching description and grant. Require final following, stable
media and the exact retained request. Keep the complete ticket
history and physical group checks on the file read. This does
not open an application descriptor or authorize execution.
The [storage owner](#tk-ext4-program-storage-001) must check
its entire grant separately.

## TK-EXT4-STAT-RESULT-001

TK-DEC-559 completes a [retained stat search](#tk-ext4-stat-path-001).
Compare the pending namespace request with the delegation in the
completed search. Require stable media and metadata through the
decision. A cancelled or failed read, an open or independent lookup,
a changed request and an incomplete search all withhold the result.

* At an ordinary regular file with no suffix, require the granted
  view to match the verified target. Use [the same inode fields](#tk-ext4-file-stat-001)
  as the descriptor route. Retain the full request and view for the
  [mount confirmation](immutable-file-description.md#tk-vfs-path-stat-001).
* A verified regular file followed by any separator requires a
  directory and gives `ENOTDIR`. A confirmed missing component gives
  `ENOENT`. Require no attribute grant for either lookup failure.
  An unexpected grant contradicts those outcomes. Use the caller's
  error codes and supply no attributes.

An unhandled representation, link or directory cannot produce a
regular file result. Missing permission evidence supplies no
application error. The live owner must still enforce credentials,
handle denials and keep the pending operation and reply together.

## TK-EXT4-PROGRAM-SEARCH-001

TK-DEC-604 starts a [metadata walk](#tk-ext4-stat-path-001) for a
[mounted program request](interpreter-lookup.md#tk-vfs-search-failure-001).
Retain the original identities, spelling and initial allowance with the
exact delegation before the first block request. Require a present
origin with two positive identities and nonempty pathname bytes,
final following and a remaining allowance between zero and the initial
allowance. Keep the existing root and child traversal checks and
block ticket history. Only the current walk can consume replies.

On stable media a [confirmed miss or regular-file obstruction](#tk-ext4-stat-result-001)
supplies its own outcome with the retained request. Neither accepts
an attribute grant. Report link exhaustion only on a [verified short
link](#tk-ext4-stat-follow-001) with a matching version, a required
follow and zero remaining allowance. A pending, failed, cancelled or
unsupported lookup, an unexpected grant, a changed view or an ordinary
member supplies no failure report. Leave error numbering to the
caller. Never open a descriptor to establish failure.

The owner serializes reads, confirms traversal rights for the current
caller and keeps the namespace, object mapping and medium pinned.
Retaining a request does not authenticate a filesystem or a grant.

TK-DEC-701 also accepts a [complete group scan](#tk-ext4-groups-001)
for the first component. The namespace supplies the same origin,
initial allowance and exact delegated request as for a local
root. Choose one root source at entry. Never retry a failed
grouped request against the local root. The [grouped stat
walk](#tk-ext4-stat-path-001) checks the root permission before
the first bitmap request and keeps the query with the group
descriptors until selection.

Only a checked regular member can proceed to private storage
through [the original binding](#tk-ext4-program-acquire-001).
Require an independent provider confirmation, stable media and
a [fresh interval](#tk-ext4-program-history-001). An incomplete
lookup, free inode or invalid reply provides neither a binding
nor a confirmed miss.

## TK-EXT4-PROGRAM-LINK-001

TK-DEC-605 continues the [program search](#tk-ext4-program-search-001)
when the checked component is a link. Before releasing a [link reply](#tk-ext4-stat-restart-001),
match the pending namespace request against the retained origin,
initial allowance and current delegation. Require a stable grant for
that delegation and the link version. Keep the prior delegation,
replacement and untouched suffix separate for the [namespace](interpreter-lookup.md#tk-vfs-file-search-001).

For a relative target, keep the continued search at the containing
directory with its remaining read tickets. The namespace must agree
on the replacement path, mount, final following and reduced allowance
before the next read. Match the original identities, spelling and
initial allowance again. A failure at the new location belongs only
to the new delegation. Never resume the relative search for an
absolute replacement or a terminal result.

## TK-EXT4-PROGRAM-RESTART-001

TK-DEC-606 handles an [absolute program link](#tk-ext4-program-link-001).
Return the replacement and suffix to the namespace for traversal
from the process root. If the namespace delegates again, require the
same original identities, spelling and initial allowance. The owner
provides a fresh grant for the exact destination and its root version.
Use the [absolute metadata restart](#tk-ext4-stat-restart-001) to
preserve earlier ticket exclusions, final following and a strictly
reduced allowance. The namespace may have consumed additional links.
Never treat the grant alone as a namespace reply.

Before handing a selected member to the [VFS](immutable-file-description.md#tk-vfs-search-member-001),
check the entire pending request against the retained walk. Require
a stable metadata grant for the selected version. Only a verified
member can supply fields for the mount's independent object mapping.
Keep the submitted spelling and main file identity through the
[interpreter permission check](interpreter-lookup.md#tk-x64-elf-search-001).
The live owner still has to pin the mount and validate the grant.

TK-DEC-709 extends a second delegation to a [scanned
mount](#tk-ext4-stat-restart-001). Keep the original program
identity, submitted bytes and initial allowance with the redirect.
Only the namespace can select the new mount, suffix and remaining
allowance. Require the exact new root grant and a complete scan.
Restart the component load with that scan, excluding both the
source reads and the destination metadata tickets. A missing
namespace reply cannot be replaced by a grant. Recheck the new
delegation when reporting the member, even if the two mounts
refer to the same volume.

## TK-EXT4-PROGRAM-ACQUIRE-001

TK-DEC-608 acquires [private storage](#tk-ext4-program-storage-001)
directly from the completed [program search](#tk-ext4-program-search-001).
Require the exact namespace request retained at selection and the
[idle VFS reader](interpreter-file.md#tk-vfs-program-provider-001).
Both must identify the same origin, spelling and final delegation
as the completed walk. Check the initial allowance against the
namespace request. Keep the two readers separate even for aliases.

The storage owner independently confirms the object, description
and complete view and grants a block ticket interval and capacity.
Require stable media and metadata. Recheck the terminal regular file
and build its [private reference](#tk-ext4-program-load-001) from that
walk. A substituted component load, changed query, wrong description,
directory, miss, incomplete search or stale grant supplies no storage.
No application descriptor is involved. The owner must still protect
the media, enforce permission and serialize ticket allocation and
release across searches and readers.

TK-DEC-702 checks this handoff after a [grouped program
search](#tk-ext4-program-search-001). Use the same namespace
choice, permission decision and [idle VFS provider](interpreter-file.md#tk-vfs-program-provider-001)
as for a local file. Keep the original positional ticket across
a [read clipped at EOF](#tk-ext4-program-storage-001). The
provider window covers only the available bytes. Select the
physical group's bitmap and data through the retained scan,
then check the VFS receipt before returning idle storage. The
completed reader must retire its answer before it can supply
another provider binding.

TK-DEC-705 applies the same checks to a file selected after
[grouped directory descent](#tk-ext4-component-continue-001).
Retain the original namespace identities, full pathname and
delegated suffix through every directory grant. Require the
matching final file, provider and stable storage confirmation
before the first private read. A grant for an intermediate
directory cannot supply the file.

The [ticket history](#tk-ext4-program-history-001) includes
each directory's allocation and data reads as well as each
selected inode's bitmap and slot, even if a later read uses
the same physical bitmap. Require a fresh storage interval.
For each data block, select the bitmap by its physical block
group, even when the file's inode belongs to another group.
Keep the original positional request through EOF clipping,
receipt and release.

TK-DEC-710 checks [acquisition after an absolute program
link](#tk-ext4-program-restart-001). Use the same namespace
view before and after the link. Retain the submitted name and
caller for the permission request. Use the final delegation
and regular inode for the mount mapping and provider. Even
on a shared volume, a report for the first mount cannot open
the target. The fresh storage interval must exclude both
the link inode read and every destination descriptor ticket.
Keep this binding through the read, receipt and release.

## TK-EXT4-PROGRAM-ATTACH-001

TK-DEC-610 joins the interpreter's [completed search](#tk-ext4-program-acquire-001)
to the idle storage left by the main file's name read. Require the
current seven-field key from the [attached VFS pair](interpreter-file.md#tk-vfs-program-attach-001).
Its first object and description must identify the sole stored file.
Together with the interpreter spelling they must equal the origin
of the second [provider](interpreter-file.md#tk-vfs-program-provider-001).
Compare the interpreter object, size, mode and description with that
provider. A redirected path may differ from the original spelling.

Acquire the second file using that same provider, namespace request
and independent storage grant. Apply the [pair checks](#tk-ext4-program-pair-001)
to both original intervals and [lookup histories](#tk-ext4-program-history-001).
Preserve the main file's next unused ticket. On any failure return
no pair. Never reopen the main file, retry as a direct program or
discard the owner's cleanup obligations.

The storage transition cannot authenticate the key or observe a
permission change. The caller must take both the key and provider
from the same live pair, retain the original main mapping, keep
the volume stable and serialize outstanding transfers.

## TK-EXT4-STAT-DIRECTORY-001

TK-DEC-560 extends the [stat result](#tk-ext4-stat-result-001) to
[ordinary directory members](../knowledge/common/kernel-design.md#lk-core-ext4-016--directory-attributes).
Require the checked member, stable attribute grant and matching request
used for a regular file. A plain directory requires only the extents
flag, positive length and allocated sectors. Keep the verified type with
the view, including when another type could have identical permissions.
Preserve the inode link count, ownership, size, allocation and times.
No directory listing, read of a child, cursor or descriptor is needed.

An empty remainder or one consisting entirely of separators completes
this lookup. Do not equate an unsupported next name with a terminal
directory. A remaining ordinary component still requires a separate
descent grant. Keep mount-root observations and symbolic links outside
this decision. The [mount owner](immutable-file-description.md#tk-vfs-path-stat-001)
checks the type before constructing the visible mode.

TK-DEC-716 also accepts metadata for a directory with exactly
the extents and index flags. Recover the [volume format](#tk-ext4-directory-index-001)
from the checked member allocation or the selected mount.
Require the indexing feature and typed directory entries without
extra data, at least two blocks and an exact whole-block length.
Keep all ownership, time, identity, stability and allocation checks.
[Mount roots](#tk-ext4-root-stat-001) use the same test for local
and scanned observations.

An inode observation requires no index, leaf or listing read.
Its size need not fit the supported search depth. It cannot certify
the contents, authorize traversal or supply directory cookies.
An open listing retains the plain directory restriction.

## TK-EXT4-STAT-LINK-001

TK-DEC-564 extends the [retained search](#tk-ext4-stat-result-001)
to the [final symbolic link itself](../knowledge/common/kernel-design.md#lk-core-ext4-017--metadata-of-a-short-symbolic-link).
Require the exact pending request, stable grant and view, no remaining
bytes after the selected component, and a final no-follow choice.
Keep the allowance unchanged, even when it is zero. A separator after
the link, another component or a follow request requires a separate
resolution step. None can use the link's own fields or establish
`ENOTDIR` from its type alone.

Use the [short link decoder](#tk-ext4-link-001) on the same verified
inode. A type hint or inode mode alone cannot establish that its text
and storage are supported. Match the retained view and report type
10 with the link's own size, zero sectors and the [inode fields](#tk-ext4-file-stat-001).
No target lookup, new ticket, descriptor or text transfer is involved.
Keep unavailable evidence separate from a confirmed miss. The
[mount](immutable-file-description.md#tk-vfs-path-stat-001) must
confirm the selected object and caller-visible identity.

## TK-EXT4-STAT-FOLLOW-001

TK-DEC-565 continues the [metadata walk](#tk-ext4-stat-path-001)
under the [namespace traversal rule](boot-stat.md#tk-vfs-stat-follow-001).
Use the [checked link](#tk-ext4-link-001) from the completed component.
Require a stable traversal grant covering the full retained request
and link version. Check the original spelling, including every
separator, before computing the remainder. Only an intermediate
link or a final follow choice can consume an expansion. A confirmed
limit error requires this decision and zero remaining expansions.

For relative text, reuse the selected link's containing directory,
its verified prefix, ancestry and previous block exclusions. Retain
all earlier tickets including the matching link inode read. Start
an exact search at block zero for the first ordinary component,
using the remaining interval and capacity of the completed load.
Return the updated request with that search only if a fresh read
is available. A failed, cancelled or incomplete load, changed grant,
unsupported target or unavailable ticket gives no continuation.

Search the replacement text and exact remainder under the same
mount and final follow choice with one fewer expansion. A fresh
observation of the next component must match this request. A
confirmed missing name or a file followed by separators retains
the [ordinary stat error ordering](#tk-ext4-stat-result-001).
Do not treat an absolute target or parent reference as a relative
ordinary name. The owner must resolve such paths separately.

TK-DEC-706 applies this rule and the [open path rules](#tk-ext4-path-001)
to a relative [short link](#tk-ext4-link-001) in a
[grouped directory](#tk-ext4-descent-001). Keep the completed
scan, the containing directory's bytes and seed, the selected
prefix, both directory numbers, visited directories and all
exclusions. Replace only the search query. The link's inode
bitmap proves its selection. It cannot supply the allocation
of a replacement member.

Validate the first relative name against the saved directory
format. Start at its first logical block with a fresh bitmap
read and retain every previous ticket through the link slot.
The new request carries the verified directory prefix, link
text and untouched remainder, with one fewer expansion. Keep
the original request in the reply to the namespace. Require a
fresh decision on the replacement member. An absolute target
continues to require a separate namespace decision.

## TK-EXT4-STAT-RESTART-001

TK-DEC-567 returns a checked [stat expansion](#tk-ext4-stat-follow-001)
to the [original namespace](boot-stat.md#tk-vfs-stat-restart-001).
Keep the exact prior request, replacement and untouched tail separate.
For relative text, include the verified directory prefix and require
agreement between the local search and the new namespace delegation.
For absolute text, keep every byte from the first slash and all previous
read tickets, including the link inode ticket. Produce no local search
or attributes. The namespace can select a local object or a terminal
mount without another component search.

Only the absolute case can start a new [root query](#tk-ext4-stat-path-001).
The serialized owner must use the destination selected by the VFS
and a fresh grant for that exact request and root view. Preserve the
follow choice and require a smaller nonnegative allowance. Further
links in the retained view may have consumed additional expansions.
The destination owner supplies the new read interval and capacity.
Exclude the tickets from both the old search and the destination root
in a shared ticket domain. No continuation authorizes a descriptor,
changes a mount or establishes live permission.

TK-DEC-708 also permits a [complete group scan](#tk-ext4-groups-001)
as the destination of an absolute restart. Bind the new grant to
the scanned root and use its full descriptor set throughout the
new walk. Carry every prior read ticket into the destination in
addition to its own root and descriptor tickets. A partial scan
cannot fall back to a local root. This rule applies to both
metadata and [open requests](#tk-ext4-open-restart-001).

## TK-EXT4-ROOT-STAT-001

TK-DEC-561 observes the [allocated root](#tk-ext4-root-load-001) when
the [namespace](boot-stat.md#tk-vfs-stat-link-001) selects a terminal
external directory. Require the selected positive mount number, the
same number and exact root view in the permission, and stable metadata.
Use the same [plain or indexed inode requirements](#tk-ext4-stat-directory-001)
as for ordinary directory members.
Use the same ownership, sector and time checks as [other inodes](#tk-ext4-file-stat-001).

Keep the mount number and root view together in the reply to the
[mount owner](immutable-file-description.md#tk-vfs-root-stat-001).
The mount itself has no relative name to search. Never substitute an
empty suffix for an absent selection. An incomplete root load, changed
volume, missing grant or unsupported record supplies no reply. No
additional read, listing or open is required.

TK-DEC-711 also accepts the root of a [completed descriptor
scan](#tk-ext4-groups-001). Match the positive mount number
and exact scanned root view against the grant before using
the saved directory image. Decode inode 2 with the checked
primary volume's storage context, applying the same flag,
ownership and time checks as a [retained directory](#tk-ext4-listing-stat-001).
This is a terminal mount selection. It needs no name, read
ticket or directory cookies, even when enumeration is
unsupported. A partial or failed scan supplies no attributes.

TK-DEC-712 checks a terminal scan through the
[namespace](boot-stat.md#tk-vfs-stat-link-001),
[mount owner](immutable-file-description.md#tk-vfs-root-stat-001)
and [x86-64 delivery](boot-stat.md#tk-x64-stat-delivery-001).
Use the selected mount and the owner's visible device. Do not
consume a root observation for a delegated child. Match the
complete view and ownership before preparing any bytes. Require
capacity and confirmation for the full record, including reserved
bytes. When a [resumed lookup](boot-stat.md#tk-vfs-stat-restart-001)
ends at the mount itself, require a new grant even if both mount
names refer to the same volume and inode.

## TK-EXT4-LISTING-STAT-001

TK-DEC-562 keeps the selected mount and checked directory inode
with the rows and description of a [completed directory open](#tk-ext4-open-dir-001).
Take the inode from the walk which produced the listing, including
for a child. Do not recover it from a name, a new search, or the
first row. Equal names and cookies cannot establish a volume or
inode generation.

With stable metadata, return the retained description and ordered
rows with the mount, view and [directory attributes](#tk-ext4-stat-directory-001).
Apply the same inode checks used for the [mount root](#tk-ext4-root-stat-001).
A rejected proposal, unfinished listing, ordinary file or unsupported
directory supplies no directory attributes. This projection requires
no new read or ticket. It cannot establish that the descriptor is live.
The [directory owner](directory-description.md#tk-vfs-directory-stat-001)
must still confirm the reference, listing and grant before delivery.

TK-DEC-707 applies the [listing permission](#tk-ext4-open-dir-001)
to a [scanned root](#tk-ext4-groups-001) and its verified children.
Require the whole scan and an exact root decision for a request
without a suffix. A named member requires a separate decision
for the selected directory. Retain the same cookie restrictions,
including rejection of a single block with the directory index
feature. Keep listing rows private until completion and matching
proposal confirmation.

Keep the checked directory bytes, current inode number, volume
identity and inode decoding context with the listing. For the
grouped walk, obtain that number from the verified path and the
bytes from its current directory. For a local walk take them from
the retained directory inode. A child must not inherit inode 2
or use the first row as evidence of its identity. Apply the same
extents flag check, storage and timestamp decoding as for a
directory attribute request. Only stable metadata can supply
the result. This projection performs no further block reads.

## TK-EXT4-COMPONENT-CONTINUE-001

TK-DEC-544 carries the [component loader](#tk-ext4-component-load-001)
through a [delegated path](#tk-ext4-path-001). When the selected inode
arrives, retain the first unused ticket, exclusive end and capacity
from the same read grant. Derive the delegation from the completed
search. Require the exact searched name and the original opening
query. Independent searches, misses, pending or failed reads and
cancelled loads cannot supply a delegation for this operation.

The owner supplies a separate access decision for the selected
object. Use the retained request to check that decision on a final
[open](#tk-ext4-open-001), descent into a child or relative link
expansion. Never substitute the request in the decision for the
one that authorized the search. Reuse the checked walk and ticket
history. Only the remaining interval can fund a subsequent search.
Exhaustion blocks new reads without invalidating the verified target.

Each transition follows at most one directory or relative link.
Keep the exact suffix and allowance on descent. A relative link
installs the replacement request with the reduced allowance.
An absolute link still needs the [namespace owner](#tk-ext4-open-restart-001).
A failed continuation cannot supply a missing-name result or a
descriptor. The serialized owner still verifies its pending proposal,
pins the mount and retires outstanding reads.

TK-DEC-704 applies [grouped descent](#tk-ext4-descent-001) to
[delegated opens](#tk-ext4-path-001) and [metadata queries](#tk-ext4-stat-path-001).
Require a new directory decision bound to the exact original
request and the checked child. Match the next component using
the verified prefix. Retain the request's spelling, including
repeated separators, and leave the link allowance unchanged.

Keep the remaining ticket interval through the directory bitmap,
directory block, inode bitmap and inode slot. A complete miss
can end the request after the directory block. A hit cannot
supply a completed target until both inode reads have succeeded.
Exhaustion or a missing allocation cannot establish absence.
Only the final member decision can authorize opening the file
or returning its attributes.

## TK-EXT4-LINK-001

TK-DEC-498 reads [short link text](../knowledge/common/kernel-design.md#lk-core-ext4-013--short-symbolic-links)
from a checksummed inode with a live link count and symbolic link mode.
Require zero sectors, no external attribute block and a zero size high
word. Check both halves of each block field. Permit only the no-dump
and no-atime flags in any combination. The first zero in the 60 bytes
starting at offset 40 must be at the declared length, from 1 through
59. Discard that zero and all later bytes. A malformed record or
unsupported representation supplies no text. Do not interpret the
bytes as a block map, a pathname to open or a character encoding.

TK-DEC-499 retains the exact component selected at every [directory
descent](#tk-ext4-descent-001). The root has an empty relative prefix.
Append the selected component and one separator when entering a child.
Append only the final selected name when identifying a target. Derive
the suffix from completed lookups, including a listing lookup, never
from an unchecked path supplied alongside the inode. Keep this identity
separate from the target text. This handles ordinary components only.
Leave redundant separators, dots, mount crossings and intermediate
symbolic links to the path owner.

TK-DEC-500 answers a [delegated link read](proc-directory.md#tk-vfs-link-reply-001)
on one stable mount. Bind the exact suffix, positive mount object
and a separate owner grant for the link's partition, inode, generation,
size, permission bits and link count. Require the same suffix and
mount in the pending request, positive capacity and a nonnegative link
allowance. Echo the request with zero intermediate links consumed and
the full verified text. Supply no local file reference. An unavailable
answer cannot replace a lookup error or become a successful zero count.
The VFS checks the reply, clips the bytes and requires its own access
decision and delivery receipt. A [final link at open](#tk-ext4-open-001)
requires its own decision. Live mount stability, actual permission
checks, longer links, general traversal and native delivery remain open.

## TK-EXT4-OPEN-001

TK-DEC-501 binds one [delegated open](source-boot-open.md#tk-vfs-open-delegation-001)
to a [verified member](#tk-ext4-lookup-001). The serialized owner
retains the directory grants, credentials and stable mount. It supplies
the whole delegation and a separate decision identifying that request
and the nine fields of the object view. Check the positive mount and
proposal, exact suffix, flags, nonnegative allowance and version. The
decision covers this step only. It must authorize reading a regular
file or following and searching from a link when that step is needed.
Only the existing read-only profile is supported here. A missing
or mismatched decision, an unsupported object or a write request
leaves the operation unresolved. Never infer permission from inode mode.

For a supported regular file, either final follow choice and a zero
allowance are valid. A directory requirement gives a non-directory
error. Otherwise retain the proposal and both the observed and
granted views for the [range owner](immutable-file-description.md#tk-vfs-range-descriptor-001).
Require the original slot proposal there as well. The table still
checks the description receipt before publication. Keep the error
numbers and transfer limits with the target adapter.

TK-DEC-502 follows one [relative final link](../knowledge/common/kernel-design.md#lk-core-vfs-002--a-relative-link-at-open)
at a time. With final following disabled, require a non-directory
error for a directory request and a link error otherwise. With
following enabled, exhaustion gives a link error before testing the
destination. For a supported [short link](#tk-ext4-link-001), use
the entire text as one ordinary component. Reuse the containing
directory and its verified ancestor exclusions. Replace the old
query, restart at block zero and retain every earlier ticket,
including the link inode read. Never treat a link as a subdirectory.

Keep the mount, description proposal and flags. Replace only the
last name in the delegated suffix and subtract one from the allowance.
An unfinished search has no file backing or descriptor result. The
next selected member requires its own matching decision. A repeated
link spends the same allowance again. The owner must use the returned
request and walk together. See [successive names](#tk-ext4-path-001)
for intermediate links and separators and [restarts](#tk-ext4-open-restart-001)
for absolute targets. Leave unsupported components and storage forms
pending without a fabricated error.

## TK-EXT4-PATH-001

TK-DEC-503 extends the [single-name open](#tk-ext4-open-001) to
[successive components](../knowledge/common/kernel-design.md#lk-core-vfs-003--continuing-a-delegated-pathname)
of a copied, relative suffix. Require nonempty bytes 1 through 255
and no leading slash. Match a member's verified path from the start
on whole component boundaries. Accept repeated separators between
matched components. Keep the unconsumed suffix byte for byte,
including any leading separators. Only an exact final name has
an empty remainder. Compare the original request and the decision
before interpreting separators. Never accept a differently spelled
grant, even if it would name the same file.

TK-DEC-504 starts an exact search at the allocated root or continues
in a verified child. Bind the independent directory search decision to
the complete request and that directory's [nine fields](#tk-ext4-range-001).
Take only the next ordinary name from the remainder. Require the
same checks on layout, ancestry, allocation and ticket history as
[explicit child search](#tk-ext4-search-001). Repeated separators
use one search decision. No directory transition spends link budget.
An unsupported next component or a directory with no more names
produces no further search. The owner retains the original request
through each ordinary descent.

TK-DEC-505 applies the directory requirement to a selected regular
file whenever any separator follows it. A short link with a remainder
must be followed even if final following is disabled. Expand at its
containing directory, append the exact remainder and search for the
first component of the result. A relative target can itself contain
multiple components. Keep the original flags for the new request,
the same mount and proposal, all earlier tickets and one fewer
expansion. Retain the final link error order from TK-DEC-502 when
there is no remainder. Require a fresh decision after expansion.

The mount owner still pins all state and authorizes each operation.
Never simplify through a dot, parent or absolute target, or treat an
unsupported search as a miss. Use the [directory protocol](#tk-ext4-open-dir-001)
to return an open directory. Return an absolute target to the
[namespace owner](#tk-ext4-open-restart-001) for a new walk.

TK-DEC-698 permits a delegated open to start at a
[fully scanned root](#tk-ext4-groups-001). Derive the root
view from the scanned region and the checked root record that
started the scan. Use the same inode number, generation, size,
permissions and link count as the allocated root. Decline an
incomplete scan. Apply TK-DEC-504 to the entire request and that
view before selecting a block.

Keep the query with the scan through directory reads, member
allocation and the inode slot. A hit can return only the original
open request after checking the matching name and target. Apply
the separate [member decision](#tk-ext4-open-001) before opening
the file. An independent search carries no delegation. A miss
requires a complete search and the original proposal under the
[ordinary miss rules](#tk-ext4-miss-001). No allocation failure
or incomplete read establishes absence. The [next directory](#tk-ext4-component-continue-001)
requires its own decision. A root grant cannot authorize a link.

## TK-EXT4-MISS-001

TK-DEC-506 distinguishes a missing component during an
[open](#tk-ext4-path-001) from an independent search for the same
bytes. Bind the complete authorized request and the selected name
when starting the root or child search. On a relative link restart,
bind the replacement request with its reduced allowance. Carry that
identity through the existing allocation and block checks. Only a
[completed search](#tk-ext4-search-001) with zero matches for that
name can establish absence. A missing intermediate component ends
the operation before later names are examined.

TK-DEC-507 reports the [target's missing-name error](source-boot-open.md#tk-x64-open-result-001)
only for that exact request and the same proposed description.
Require a negative target code. Leave the outcome unresolved on
a hit, an invalid or pending walk, an independent query, a listing,
or a changed request or proposal. The [slot owner](source-boot-open.md#tk-vfs-open-result-001)
still requires the current plan and an empty report. Preserve the
table and discard the proposal. This covers a read-only open on
stable media under one serialized owner. It does not establish
permission, pin a mount, handle creation or turn failed reads into
negative directory entries.

## TK-EXT4-OPEN-DIR-001

TK-DEC-508 distinguishes an open of the mount itself from one of
its members. The [VFS delegation](source-boot-open.md#tk-vfs-open-delegation-001)
for the mount has no suffix. An empty byte list is not that request.
For a member, compare its [verified path](#tk-ext4-path-001) against
the whole relative suffix. Only separators may follow the selected
directory. A remaining name, dot or parent component needs another
step. Require read intent, a positive mount and proposal, nonnegative
link allowance and exact agreement with the decision, including flags
and separator spelling. Neither the directory flag nor the final
follow choice prevents reading an already selected directory.

TK-DEC-509 requires a decision for reading this directory's contents
independently of earlier search decisions. Match its nine fields to
the [allocated root](#tk-ext4-allocation-001) or [verified child](#tk-ext4-descent-001).
Keep the selected path and request with the [linear walk](#tk-ext4-iteration-001).
Only a completed walk for this open can supply the rows. Never turn
it into another lookup or take rows from an unrelated listing. A
failed read, unsupported cookie format or incomplete listing leaves
the operation unresolved. This snapshot implementation does not
assign a Linux open error to a failure encountered during enumeration.

TK-DEC-510 checks the retained selection against the outstanding
request and original slot proposal before offering the rows and the
selected description together. Supply only those rows to the
[target measurement](x86_64-directory-records.md#tk-x64-dirent-001).
Keep widths and representation out of the reader. A different target
can measure the same rows according to its own ABI. Open one
[shared directory description](directory-description.md#tk-vfs-directory-listing-001)
at index zero. Require a matching acquisition in the
[slot result](source-boot-open.md#tk-vfs-open-result-001) before
publishing either state. Retain the checked listing through each
page and advance only after delivery. The owner still serializes
the operation and holds the mount, credentials, rights and storage
stable. Live directory changes, deferred enumeration, hash cookies
and native transfers require separate work.

For a complete group scan, apply the [grouped listing
rule](#tk-ext4-listing-stat-001). Keep the directory's own
checked inode with the rows through descriptor selection.

## TK-EXT4-OPEN-RESTART-001

TK-DEC-512 hands one [link expansion](#tk-ext4-path-001) to the
[namespace owner](source-boot-open.md#tk-vfs-open-restart-001).
Retain the complete checked request, the verified link text and
the remaining bytes separately. Check the link's inode ticket,
version, permission, final follow choice and budget before issuing
the reply. A relative step retains the containing directory's path,
ranges and allocation. Keep the existing local search and return
its replacement prefix to the namespace owner. Both owners must
agree on the request after that single step.

The [grouped relative link rule](#tk-ext4-stat-follow-001)
also applies when an open continues inside a scanned directory.
Retain the proposal, directory requirement and final follow
choice. Only a granted replacement member can supply a file.

Absolute text leaves the containing directory. It supplies neither
a local search nor a description. Keep the read tickets with that
step, including the link inode ticket. TK-DEC-513 carries them
through a fresh root search or listing if the VFS delegates again.
Start from the destination's authorized root, keeping its own
metadata tickets as well. A previous read cannot answer the new
operation. The owner must use the destination selected by the
retained namespace, maintain one ticket domain and serialize all
decisions and reads. Live mount changes, scoped roots and parent
traversal across mount boundaries remain separate obligations.

For a [scanned destination](#tk-ext4-stat-restart-001), retain
the proposal, write intent, directory requirement and final follow
choice. The allowance must decrease. An absent suffix selects the
[grouped mount listing](#tk-ext4-listing-stat-001). A present
suffix must start a valid name search.

# Root storage on the x86-64 reference board

[TK-DEC-450 to 455](design/root-block.md) connect an identified partition
to an ordinary Topal read and a preliminary filesystem observation. This
is hosted evidence with invented contents. No disk or VM was opened.

## Which disk supplies the root

The [manifest](labs/qemu/x86_64/manifest.json) places a 12 GiB disk
at PCI 00:03.0. Its serial is `topal-root`. The seed occupies 00:06.0.
The [two saved Linux inventories](labs/qemu/x86_64/results/verification.json)
identify the root as ext4 on `/dev/vda1`. The rounded size in the report
cannot supply its start or exact extent. The [board comparison](tools/device-tree/test_block_read.py)
checks those records as data. The [selector](kernel/arch/x86_64/board/q35-root.t)
requires matching device and generation observations and partition one.
The seed slot fails even with a matching serial and capacity.

## Following the block capability list

[TK-DEC-739](design/root-block.md#tk-virtio-pci-001) takes a
single function supplied by the bus owner. The [Topal walker](kernel/transport/virtio-pci.t)
asks for offsets 0, 4, 12 and 52, then follows the capability head.
The [synthetic block function](tools/device-tree/test_virtio_pci.py)
links from 152 to 132, 112, 96, 80 and 64. The configuration
gateway at 132 needs no data-window read. The notification region
at 112 needs its multiplier at 128. Only the complete list exposes
the regions in preference order.

The initial source used unsupported decision matchers. The corrected
source matches the field or a checked condition. The hosted compiler
also rejected a test fold with a walk as its accumulator. The fixture
now supplies one observation per call. All five cases passed the two
interpreters and hosted x86-64 at `-O0` and `-O2` under 512 MiB.
This tests neither live PCI access nor the layout of a running VM.

## Selecting the block register regions

[TK-DEC-740](design/root-block.md#tk-virtio-pci-001) selects four
register regions on a synthetic 16 KiB BAR. With gateway 132,
notification base 12288 and multiplier 4, queue zero can use a
reported offset of 1023. The two-byte field starts at displacement
4092. An offset of 1024 would start outside the region. A zero
multiplier permits the same field for every valid offset.

The [comparisons](tools/device-tree/test_virtio_pci.py) check
alignment, minimum sizes, overlap, missing and duplicate BARs,
stale observations, capability preference and 32-bit gateway
limits even when the BAR is larger. All five cases passed both
interpreters and hosted x86-64 at `-O0` and `-O2` under 512 MiB.
The source needed explicit grouping for Boolean operations and
a fold to count matching BARs. These are relative bounds checks.
They do not assign resources, map a BAR or issue a notification.

## Selecting running configuration fields

[TK-DEC-786](design/root-block.md#tk-virtio-pci-001) maps the
[running read sequence](#checking-an-enabled-queue) through the
[selected PCI regions](kernel/transport/virtio-pci.t). Common offset
20 selects the status byte. Device offset 20 selects the four-byte
logical block size only when negotiated. Return the ordered relative
fields together, including the second generation and status reads.
Neither the interrupt status nor a notification write belongs here.

The [PCI comparisons](tools/device-tree/test_virtio_pci.py)
checked all 14 fields in the largest sample. A region ending one
byte early, a different lifetime or a single invalid field withheld
the whole list. The notification check reused the startup calculation,
including the zero multiplier. All 13 PCI cases passed in both
interpreters and hosted x86-64 at `-O0` and `-O2` under 512 MiB.
These tests select relative fields without accessing hardware.

## Selecting the interrupt status byte

[TK-DEC-781](design/root-block.md#tk-virtio-pci-001) selects
the [INTx field](knowledge/common/driver-frameworks.md#lk-driver-pci-virtio-003--pci-interrupt-status)
through `block-interrupt`. The [PCI comparisons](tools/device-tree/test_virtio_pci.py)
used gateway 132, BAR 4 and a 4096-byte region starting at 4096.
An odd base of 4097 with just one byte was also valid. A zero
extent, a byte past the BAR, an invalid notification offset,
a stale lifetime, missing mode evidence or enabled MSI-X
withheld the field.

`interrupt-bits` decoded all four defined combinations from
independent one-byte observations. Three gave both indications.
Missing, overlong, reserved and out-of-byte values gave no
decision. The caller must retain the result of the one read.
Neither the capability list nor this test establishes the
enabled interrupt mode on a real device.

All twelve PCI cases and eleven root-controller regressions
passed both interpreters and hosted x86-64 at `-O0` and `-O2`
under 512 MiB. Lint passed. High-risk self-review covered the
mode evidence, clear-on-read semantics, simultaneous indications
and retention of the original controller and notification field.
All observations were synthetic.

## Selecting the root controller

[TK-DEC-741](design/root-block.md#tk-virtio-pci-001) distinguishes
two modern block functions using the [board addresses](labs/qemu/x86_64/manifest.json).
Both invented walks return valid layouts. Only segment zero at
`00:03.0` supplies a controller. The seed at `00:06.0` cannot
start negotiation even with an offer for its own lifetime.

An eight-byte configuration region can supply both capacity words.
Selecting segment count and logical block size requires fields at
12 and 20. The same eight bytes then admit neither the field plan
nor a sample, even if a caller supplies every word. Exactly 24 bytes
suffice. A changing configuration generation requests a retry.

All four [cases](tools/device-tree/test_virtio_pci_root.py) passed
both interpreters and hosted x86-64 at `-O0` and `-O2` under 512 MiB.
The initial fixture had inconsistent module dependencies across
entry points. The caller now also checks that a missing serial
prevents disk selection and any read message. No device was queried.

## Checking the root queue

[TK-DEC-742](design/root-block.md#tk-virtio-pci-001) ties the
[Q35 queue](kernel/arch/x86_64/board/q35-root.t) to the selected
controller and its configuration extent. A notification at offset
1023 fits the fixture. Offset 1024 prevents a queue plan. A second
queue, wrong size, enabled queue, changed length or seed observation
also fails selection. A stale lifetime or changing configuration
generation prevents planning.

With 256 entries, a 512-byte mapping limit and 1025 writable bytes,
the session permits a 1024-byte transfer after both readbacks.
With 513 bytes it permits one sector. With only 512 bytes there is
no room for the status byte alongside a sector.

The compiler declined equality between optional tuples. The board
now handles absence explicitly and compares the three fields.
All three [queue cases](tools/device-tree/test_virtio_pci_root.py)
passed both interpreters and hosted x86-64 at `-O0` and `-O2`
under 512 MiB. No queue was enabled on hardware.

## Sizing the split queue

[TK-DEC-744](design/root-block.md#tk-virtio-config-001) sizes
the [three parts](knowledge/common/driver-frameworks.md#lk-driver-block-005--split-queue-storage)
for queue zero. With 256 entries the table requires 4096 bytes,
the available ring 518 and the used ring 2054. Reducing the
writable payload space from 65537 to 513 bytes leaves all three
requirements unchanged. The [fixture](tools/device-tree/test_virtio_config.py)
also checks 4 and 32768 entries, unknown roles, absent domains,
a stale lifetime and excessive depth.

The compiler declined the optional result containing nested
three-integer tuples. The planner returns one part at a time
with its role, size and alignment alongside the key. Both the
storage and existing queue cases passed both interpreters and
hosted x86-64 at `-O0` and `-O2` under 512 MiB. No buffer was allocated.

## Requiring the three queue references

[TK-DEC-745](design/root-block.md#tk-virtio-config-001) changes
the [PCI planner](kernel/transport/virtio-config.t) to retain
the pending queue, domain and accepted buffer labels. The
[root fixture](tools/device-tree/test_virtio_pci_root.py)
reports labels 31, 32 and 33 for the table, available ring and
used ring in domain 9. Until all three reports match, even the
expected enable and ready statuses yield no active session.
Changing any key field, reporting the wrong size or alignment,
reusing a label, skipping a role or adding a fourth reference
invalidates the population. A later receipt cannot repair it.

The initial interpreter rejected a parameter containing a nested
union classifier. Destructuring the argument exposed each type.
All 11 PCI root cases, four [configuration cases](tools/device-tree/test_virtio_config.py)
and three [session cases](tools/device-tree/test_virtio_session.py)
passed both interpreters and hosted x86-64 at `-O0` and `-O2`
under 512 MiB. The changed Topal modules passed lint. These
reports are synthetic. Provider ownership, actual buffer
initialization, publication and teardown require separate evidence.

## Locating the feature fields

TK-DEC-797 uses the [selected PCI layout](kernel/transport/virtio-pci.t)
to bind each step to the controller and the complete common field.
The [comparisons](tools/device-tree/test_virtio_pci.py) check all
15 proposals. A status write of zero cannot be requested here.
It would reset the device. An out-of-range selector or driver word,
a write to a device feature word and a read from a selector also
produce no field.

Changing any one of the seven controller components or six field
components invalidates the second report without shifting the third.
Substituting the device configuration region at displacement 20
also fails. The exchange rejects ordinal zero at every position.
High-risk self-review covered the shared gateway, direction,
width, lifetime and position checks. Topal lint and nine PCI cases
passed under 512 MiB in both interpreters and hosted x86-64 at
`-O0` and `-O2`. These field comparisons use synthetic observations.

## Checking the feature exchange

TK-DEC-796 checks the [15 operations](kernel/transport/virtio-config.t)
from confirmed reset through feature acceptance. The [examples](tools/device-tree/test_virtio_negotiation.py)
ask for the next operation after every prefix. At step 9 the second
device word completes the offer. Words 4164 and 5 yield driver words
68 and 1. An offer of 7 for the high word requires a provider with
platform access and yields 3. No partial sequence returns an offer
and acceptance pair. Repeating the final write instead of reading
status also fails.

Topal lint, three exchange tests and all 19 configuration regressions
passed under 512 MiB. Both interpreters and hosted x86-64 at `-O0`
and `-O2` agreed. High-risk self-review covered ordering, word widths,
selectors, unsupported features and refusal of stale status. These
inputs use relative fields. The transport must establish the owner
before submitting a report. Live transactions remain unverified.
The [transfer predicate](../src/topal-compiler/src/systems_word_predicate.rs)
and [whole-block count](../src/topal-compiler/src/systems_word_count.rs)
also passed their isolated LLVM checks with the new source under
1455 MiB. Those checks do not lower the exchange itself.

## Binding the initial queue fields

TK-DEC-800 uses the [same PCI regions](kernel/transport/virtio-pci.t)
for each [discovery request](#discovering-the-disabled-queue) and
its reply. At displacement 20, bar 4 base 0 supplies a single
status byte and base 8192 supplies a four-byte block size. At
displacement 22 the common region accepts one selector write
of zero at step 19 and a separate read at step 20.

The [comparisons](tools/device-tree/test_virtio_pci.py) check every
request and the complete 14-report sequence. Swapping the two bases
at any position fails. Changing any controller or field component
of the selector write fails. A wrong value in the fourth report
keeps that position invalid even with a matching fifth report.
High-risk self-review covered the sole write, read-to-clear exclusion,
widths and bounds. Lint and 11 PCI cases passed under 512 MiB in
both interpreters and hosted x86-64 at `-O0` and `-O2`. No physical
registers were accessed.

## Discovering the disabled queue

TK-DEC-799 starts [queue discovery](kernel/transport/virtio-config.t)
only after feature acceptance. The [Q35 example](tools/device-tree/test_virtio_negotiation.py)
selects queue zero at operation 19 and reads the selector back at
20. The next three reads give depth 256, disabled state and
notification offset 1023. The four negotiated words include both
capacity halves, the segment count and the block size. The final
generation matches 42 and status 11 closes the sample at operation
29. With only capacity the sequence ends at 27. Adding a segment
size to all four words moves the final read to 30.

The tests check the next request at every prefix and withhold the
result until the end. Generation 43 at the second observation
discards the sample and signals a change. Wrong ordinals, widths,
regions, direction or status invalidate the attempt. High-risk
self-review covered selection order, the single permitted write,
generation changes and the negotiated extent. Topal lint, six
negotiation tests and 19 configuration cases passed under 512 MiB
in both interpreters and hosted x86-64 at `-O0` and `-O2`. The two
isolated transfer calculations also passed their LLVM and allocation
checks with the complete configuration source under 1455 MiB. The
survey itself has only hosted evidence from synthetic inputs.

## Renewing an open file after the directory changes volumes

TK-DEC-835 gives [startup](kernel/arch/x86_64/startup/root.t)
the [file plan](design/root-block.md#tk-ext4-file-renew-001)
and current board state. `submit-file-renewal` gets the issuing
volume and ticket proposal from that plan. `file-access` checks
the current mount, file assignment and queue together before
releasing an installation and request to the reader.

The [synthetic case](tools/device-tree/test_q35_mount_renewal.py)
starts on a volume covering tickets 59 through 70. After the four
metadata reads a lookup takes six tickets. Four locate inode 13.
Two supply the first five bytes of a 2048-byte file. After the
receipt, the file has no tickets left and the directory has two.
The directory asks for four, receiving 71 through 74.

The next file request starts at byte 1020 and spans ten bytes.
Both blocks contain data, so each needs a bitmap and a data read.
The order still identifies the original volume. Submitting it with
the directory's new volume leaves ticket 75 available. The file's
own volume gets tickets 75 through 78, in agreement with the
ticket driver. The directory keeps its separate grant. The first
bitmap frame selects sectors 6150 and 6151. Neither prior volume,
a different mount nor exchanged queue buffers can release the pair.

High-risk self-review covered the two simultaneous grants, refusal
without consumption and read ownership. Lint and both interpreters
passed under 512 MiB. The runner then reported `direct child
terminated by signal 15` before confirming a build. Leave
`Q35MountRenewal.test_file_order` paused. The cause and both
compiled results remain unknown. This case supplies fixed ext4
reports and stops at frame selection. It cannot verify submission
or delivery of the ten bytes.

The two directory lookup regressions kept the original four-ticket
startup grant. Both passed in both interpreters and on hosted
x86-64 at `-O0` and `-O2` under 512 MiB.

## From a retained plan to the installed reader

TK-DEC-834 moves two decisions out of the test caller into
[x86-64 startup](kernel/arch/x86_64/startup/root.t).
`submit-renewal` derives the order from the ext4 plan and returns
the board's next order state. Keep that state even on refusal.
The owner serializes orders and retains the plan for confirmation.
`lookup-access` checks the issued lookup against the mount and
current volume, then uses the same storage observation to get the
installation and request together.

The [synthetic comparison](tools/device-tree/test_q35_mount_renewal.py)
checks the reservation against the ticket driver and the request
against ext4. Ticket 65 reads 1024 bytes at volume offset 3072.
The installed reader selects sectors 6150 and 6151. The previous
volume, a different mount, exchanged buffers and a lookup after a
competing reservation each withhold both values. A second renewal
can use ticket 71 after the old volume is refused.

The first directory comparison loaded ext4 as both an application
sibling and a library. The interpreter rejected the distinct
`RootRenewal` types. The [caller](tools/device-tree/published_directory.py)
now imports the shared libraries from a separate root for this case.
The direct lookup still exercises application siblings.
The [mock checks](tools/device-tree/README.md#check-when-the-comparison-stops)
require a fresh caller directory before copying any dependency.
They compare the two caller sources byte for byte and stop on a
different file result before generating any compiler input.
All nine published module checks passed under 512 MiB with tool
calls replaced by mocks.
High-risk self-review covered shared type identity, cursor ownership
and rechecking the installation. Topal lint and both comparisons
passed under 512 MiB in both interpreters and on hosted x86-64 at
`-O0` and `-O2`. These cases stop at the request frame. Submission,
completion and a boot using this path remain unverified.

## Checking the issuing volume before reservation

TK-DEC-833 gives the [board](design/root-block.md#tk-x64-q35-root-001)
the volume that needs more tickets together with the proposed
split. The [filesystem](kernel/filesystems/ext4.t) takes that
selection from the retained session for `root-renewal-order`
and from the file owner for `root-file-renewal-order`. The two
can already hold different volumes. The [Q35 owner](kernel/arch/x86_64/board/q35-storage.t)
checks the selection before calling the ticket driver. It still
checks the complete startup assignment, queue and current supply.
Confirmation still checks both selections and the receipt.

The [mount case](tools/device-tree/test_ext4_root_session.py)
distinguishes three ticket numbers. The assignment begins at 11,
the next lookup could use 21 and renewal would begin at 29.
The order identifies the volume starting at 11. A covered request
or a different mount supplies no selection and no proposal.

In the [board cases](tools/device-tree/test_q35_storage_scan.py)
the valid order reserves 74 through 77. Removing the selection
or changing any one of its nine fields leaves 74 available and
returns neither receipt nor volume. A file order for 88 and 89
fails against the root volume and succeeds against the file
volume on the same queue.

The [mounted lookup](tools/device-tree/test_q35_mount_renewal.py)
uses a second order from the session holding tickets 65 through
68. The original volume, covering 59 through 62, cannot fund
that order. The cursor stays at 71. The correct volume accepts
the same order and the confirmed session receives 71 through 74.
This second renewal checks the ticket state only. It submits no
additional read.

The [unfinished lookup](tools/device-tree/test_ext4_mounted_read.py)
still requests its bitmap on ticket 17. A proposed file grant
cannot produce a backing, previous volume or ticket proposal.
The device cursor stays at 29 and the mount keeps 21 through 24.
The [two-block file](#renewing-an-open-file-after-the-directory-changes-volumes)
now has interpreter evidence for a successful order. Leave the
separate `Ext4MountedWindow.test_fresh_volume` paused.

High-risk self-review covered the retained selection, competing
volumes, supply preservation and confirmation. Lint required the
record result on one line. The interpreter required parentheses
around the first predicate. Both modules then passed lint.
Four board cases, two mounted lookups, three session cases and
the unfinished lookup passed both interpreters and hosted x86-64
at `-O0` and `-O2` under 512 MiB. All inputs were synthetic.

## Keeping the device cursor between orders

TK-DEC-832 gives the [Q35 ticket owner](kernel/arch/x86_64/board/q35-storage.t)
one sequence for [volume renewals](design/root-block.md#tk-x64-q35-root-001)
and [other device reservations](design/root-block.md#tk-block-tickets-001).
Start `storage-orders` once with the startup assignment. Pass the
latest state into `order-device` or `order-volume` and keep its
successor even on refusal. Use `order-result` to plan the next
order. Give the consumer its own `order-reservation` for later
confirmation. A device receipt alone cannot release a volume.

The [competing readers](tools/device-tree/test_q35_storage_scan.py)
start at 74. Another device consumer takes eight tickets. The file
takes 82 and 83. A late mount order and a changed installation
both leave 84 available. The next mount receives 84 through 87.
The file then extends its own volume with 88 and 89. At each
step the board uses the preceding result for the current supply.
It refuses a different startup interval or a missing GPT limit
even when the live queue and next ticket match.

The [mounted lookup](tools/device-tree/test_q35_mount_renewal.py)
reserves tickets 65 through 68. Another consumer advances the
cursor to 71. The earlier receipt still confirms the lookup at
ticket 65, but an order based on its old cursor of 69 fails and
leaves 71 available. A competing prefix taken before submission
instead prevents that lookup. Both the sequence and the direct
driver calculation must give the same receipt and remaining supply
for the original order.

High-risk self-review covered the assignment, ticket boundaries,
queue replacement and late confirmation. The first caller reused
a PCI binding name. The mounted caller needed an explicit ticket
module selection. The native compiler rejected equality on the
pair containing the optional receipt, so the comparison checks
both pairs against the same expected value. Topal lint, five
board cases and two mounted lookups passed. Both interpreters and
hosted x86-64 at `-O0` and `-O2` agreed under 512 MiB. The lookup
stops at a synthetic frame for sectors 6150 and 6151. These checks
cannot establish live serialization or prevent an owner from
reusing an old state.

## Keeping the path and request with the selected inode

TK-DEC-831 gives the [selected inode](design/root-block.md#tk-ext4-lookup-001)
one path and one query. The [reader](kernel/filesystems/ext4.t)
reconstructs the directory from that pair and the local root or
group scan. Previously the local and grouped alternatives each
reserved space for both fields. The inode bitmap, target facts
and ticket history still belong to the same selection. A grouped
directory without a checked member bitmap cannot produce a target.

The [local descent](tools/device-tree/test_ext4_path.py) found
`bin` and refused to reuse ticket 17. In the [grouped open and
stat cases](tools/device-tree/test_ext4_group_path.py), the query
kept `bin//sh` while the selected path advanced from `bin` to
`bin/sh`. A grant for that normalized spelling, the directory
inode or a different access flag could not release the file.
The first available file ticket was 25. The [reservation case](tools/device-tree/test_ext4_group_child.py)
accepted a file on block 151. A second extent overlapping the
root at block 100, the parent at 150 or the inode table at 45
prevented a read even from the first extent. All four cases
passed both interpreters and hosted x86-64 at `-O0` and `-O2`.

The original [exhaustion case](tools/device-tree/test_ext4_mounted_read.py)
passed both interpreters and hosted x86-64 at `-O0` and `-O2`,
including manifests and results. The file spent ticket 21 on the
bitmap and reached `FileLoadUnavailable` without a data request
or byte offer. The mount kept tickets 22 through 24. This closes
the earlier optimized comparison under the original 512 MiB limit
without swap and 60 seconds per invocation. It does not explain
the earlier timeouts or establish behavior on a live mount.

Topal lint and three measurement checks passed. For the separate
[short window](tools/device-tree/README.md#measure-the-mounted-read-llvm-text)
the verified hosted `-O0` LLVM text fell from 16,191,210 bytes at
`12d91be44e4c` to 15,726,355 bytes. The combined input SHA-256 was
`01b7e8657c78288e18590e4ef988259e1c5059fb156b825dbb0702c33db86a00`.
The same 23,512-byte caller digest reproduced both input digests.
Only `filesystems.ext4` changed among the five modules. This
measures compiler output before optimization.

## Keeping one file geometry across allocation groups

TK-DEC-830 gives a retained [file map](kernel/filesystems/ext4.t)
one partition, four original tickets, block geometry, inode checksum
seed, length and flags. The [local reader](design/root-block.md#tk-ext4-indexed-file-001)
adds its bitmap and inode table locations and checksum fields.
The [grouped reader](design/root-block.md#tk-ext4-groups-001) adds
its grant, reserved ranges, descriptor rows and filesystem seed.
Only the selected layout can supply a block. The index and data
readers use the same geometry. Each initialized block still needs
a fresh allocation check in its own group.

The [nested index case](tools/device-tree/test_ext4_groups.py)
reads block 151 in group 2 and block 127 in group 1 before
returning to group 2 for data at block 150. It must refuse all
four consumed tickets and require bitmap 43 on ticket 25.
Returning the valid group 1 bitmap at the expected group 2
address withheld the data request. The correct bitmap allowed
ticket 26 to fetch the block containing `bcde`. The separate
crossing case read `XYZ` and `abc` on opposite sides of the
boundary between blocks 128 and 129. The two interpreters and
hosted builds at `-O0` and `-O2` agreed.

The [local delivery and origin cases](tools/device-tree/test_ext4_indexed_file.py)
also passed in all four modes. The local index still rejected
the descriptor area, both bitmaps, the inode table, directory
data and the first block beyond the group. Each case kept a
valid target observation and issued no request for that child.

With the same compiler, [short grant caller](tools/device-tree/README.md#measure-the-mounted-read-llvm-text)
and four other modules, the combined input SHA-256 was
`fce8893565aa55d42d0794907a4a43864ef8b3b7d5953628913196a288d3688a`.
The 23,512-byte caller had SHA-256
`87f76d9820aef8a1271b122dbb822d01a1cd4977c72c22c34552e5596da98964`.
Using this caller with the modules at `cbe34ef36c4f`, `edefad1d159f`
and this revision reproduced all three input digests. Only
`filesystems.ext4` differed among the five modules.

The verified hosted `-O0` LLVM text fell from 16,494,205 to
16,191,210 bytes. Topal lint passed. Both original [mounted reads](tools/device-tree/test_ext4_mounted_read.py)
passed both interpreters and hosted x86-64 at `-O0` and `-O2`,
including manifests and results. The one-ticket case withheld the
crossing read. With two tickets the crossing read entered
`FileLoadOffering` and the stored window requested the bitmap.
At this stage the [first read with an exhausted grant](#keeping-the-file-on-the-issuing-mount)
passed both interpreters and hosted `-O0` only. Its `-O2`
build timed out. Each comparison kept 512 MiB without swap
and 60 seconds per invocation. These runs do not establish the
cause of the earlier timeouts.

## Sharing the pending block plan

TK-DEC-829 keeps one mapping in each pending [ext4 read](kernel/filesystems/ext4.t).
The old private union reserved space for a plan in the bitmap
alternative and another inside the allocation in the data alternative.
The [directory](design/root-block.md#tk-ext4-iteration-001),
[external index](design/root-block.md#tk-ext4-indexed-file-001) and
[file](design/root-block.md#tk-ext4-file-001) now keep the plan
beside a private stage.

Each starts at the bitmap. Only the successful `AllocatedRootBlock`
branch of the [allocation check](design/root-block.md#tk-ext4-block-001)
supplies the plan and bitmap ticket for the data stage. The request
still checks the full ticket history and excludes the bitmap ticket.
The receiver matches the outstanding request before using the bytes.
No new public entry point supplies either the stage or the ticket.

The [indexed read](tools/device-tree/test_ext4_indexed_file.py)
uses tickets 15 and 16 for directory block 25, 18 and 19 for
index block 32, then 20 and 21 for file block 30. A repeated
bitmap address cannot supply any of these blocks. The data address
cannot supply the file bitmap. The valid path returns `bcde`.
The free-node case keeps block 30 allocated but clears the bit
for 32. No index read follows. Both cases passed both interpreter
modes and the hosted x86-64 builds, manifests and results at
`-O0` and `-O2` under 512 MiB.

The [short grant measurement](tools/device-tree/README.md#measure-the-mounted-read-llvm-text)
kept the caller, compiler and four other modules from
[the previous measurement](#copying-nested-fields-in-the-mounted-reader).
Changing only the ext4 module changed the input SHA-256 to
`d8efcc9c27b90fd6641006f67d3131fc7ada5fb98f1c882353883e4691f88fd0`.
The verified hosted `-O0` LLVM text fell from 17,700,532 to
16,494,205 bytes. Topal lint and three measurement checks passed.
The one-ticket read passed both interpreters and hosted `-O0`.
The `-O2` build still exceeded the 60-second deadline under 512 MiB
at this stage. Both grants later passed with the [shared file geometry](#keeping-one-file-geometry-across-allocation-groups).

## Distinguishing RangeCall from Range Call

The mounted reader passes a VFS `RangeCall` through a function
whose type parameter is named `Call`. The hosted compiler reported
`E-NO-APPLICABLE-OVERLOAD` at `range-provider-collect` even though
the argument had the declared type. Removing all whitespace before
matching the parameter had made the union name indistinguishable
from an application of `Range` to `Call`.

The [compiler model](../src/topal-language/src/compiler_model/function_body_context_member_span.rs)
now keeps the boundary between the collection constructor and
its argument during inference and substitution. The
[regression tests](../src/topal-language/src/compiler_model/tests/models_fundamental_layout_policy_values_as_distinct_nominal_enums.rs)
reproduce the failure without the file reader. They check five
collection prefixes, a real generic range, both spellings in one
pair and rejection of the wrong argument in either direction.
All 290 compiler model tests and two selected code generation tests
passed. This follows the existing union and generic function rules.

## Binding a type name in a packaged call

The [volume adapter](kernel/arch/x86_64/startup/volume-read.t) binds
`Delivery` to the complete delivery triple. The [file bridge](kernel/filesystems/ext4-vfs.t)
binds its own `Delivery` to the pair held inside that triple.
Both interpreters accepted the read. The compiler reported
`E-NO-APPLICABLE-OVERLOAD` at `delivery-selection` because its
packaged argument inherited the outer binding.

The [compiler model](../src/topal-language/src/compiler_model/analyzer_analyze_resolved_call_from.rs)
now applies the same header scope to ordinary and packaged calls.
It removes shadowed names once before matching the arguments.
Repeated uses across fields and operands must still agree, as
required by [source-generic specialization](../spec/compiler.md#topal-compiler-library-generic-001--source-generic-specialization)
and [packaged operands](../spec/functions.md#topal-function-packaged-operand-001--packaged-operand-patterns).
The [regression test](../src/topal-language/src/compiler_model/tests/models_fundamental_layout_policy_values_as_distinct_nominal_enums.rs)
reproduced the diagnostic with just two functions. It checks four
call shapes, a mismatch in each and the caller's Boolean result
alongside the callee's integer. All 320 compiler model tests passed.

## Copying nested fields in the mounted reader

TK-DEC-828 measures the [short grant](#checking-the-whole-mounted-read-before-spending-a-ticket)
for a read across a hole. Each layer of the reader can return
a new tuple, record or union that still contains an earlier
complete value. The [hosted compiler](../src/topal-compiler/src/codegen/generator_new.rs)
can insert that nested value directly. The same check applies
when a union match binds a payload for the debugger.

The [projection check](../src/topal-compiler/src/codegen/ll_value.rs)
requires one source, the same LLVM type, every position in order
and all record labels and display selectors. Changing a field,
combining two sources or joining branches requires reconstruction.
Calls and returns still form the outer tuple or record with
`insertvalue`. Field-wise joins, captured functions and the kernel
library path keep their existing lowering.

The [compiler tests](../src/topal-compiler/src/codegen/hosted_definitions_tests.rs)
cover a record constructed in reverse label order, an unchanged
pair in a union, debug copies and reconstruction. Thirteen selected
compiler tests and five [measurement checks](tools/device-tree/test_ext4_measurement.py)
passed. The [measurement](tools/device-tree/README.md#measure-the-mounted-read-llvm-text)
uses the original caller and five modules. Both measurements verified
the hosted x86-64 `-O0` text and manifest for input SHA-256
`5aad9ea45794651df707536adf2fb1c8fe83744b154178dc90411f1b6b486323`.

| Hosted LLVM text | Before | With nested copies |
|---|---:|---:|
| Bytes | 19,547,735 | 17,700,532 |
| `insertvalue` | 11,050 | 6,320 |
| `extractvalue` | 9,645 | 8,231 |
| `phi` | 1,518 | 1,518 |
| Private `fastcc` definitions | 944 | 944 |
| Source locations | 11,358 | 11,358 |

The compiler sent 1,847,203 fewer bytes to LLVM.
These counts cannot establish a change in executable size or speed.
The one-ticket read passed both interpreters and the hosted `-O0`
build, manifest and result checks under 512 MiB. The `-O2` build
still exceeded 60 seconds at this stage. The [later comparison](#keeping-one-file-geometry-across-allocation-groups)
completed under the same limit.
The separate `Ext4MountedRead.test_assignment` comparison passed
both interpreter modes, both hosted builds, manifests and results
under the same limits. That case checks the file grant and first
bitmap request. It does not cross the hole.

## Checking competing reservations at submission

TK-DEC-827 gives the [Q35 board](kernel/arch/x86_64/board/q35-storage.t)
the [current supply](design/root-block.md#tk-x64-q35-root-001)
separately from the filesystem's planned order. If another reader
has taken tickets, the old order cannot spend them again or
restore the old supply.

The [queue comparison](tools/device-tree/test_q35_storage_scan.py)
starts both readers at ticket 82. The file receives 82 and 83.
The delayed mount order receives no volume. Its refusal preserves
84 as the next ticket. A fresh request takes 84 through 87.
The file and mount then see the same installation. Neither can
submit a request on the other's interval. Changing just the saved
device, generation, cursor or limit also prevents the reservation.

The [ext4 comparison](tools/device-tree/test_q35_mount_renewal.py)
uses an order from the mounted root. A second consumer moves
the cursor from 65 to 67 before submission. The old order cannot
start a lookup. Without that competing allocation the mount can
still request sectors 6150 and 6151 with ticket 65.

The first lookup fixture reused a name from the PCI setup.
Giving the delayed reply its own name resolved the diagnostic.
Topal lint, the competing orders, both board renewal regressions
and the ext4 lookup passed. Both interpreters and hosted x86-64
at `-O0` and `-O2` agreed under 512 MiB. The comparison stops
at a synthetic frame. It cannot establish serialization in a
running kernel or detect an owner presenting two old values.

## Reserving tickets for a mounted file

TK-DEC-826 uses the [mounted file plan](design/root-block.md#tk-ext4-file-renew-001)
when the last [collection](kernel/filesystems/ext4.t) has too few
tickets. The [case](tools/device-tree/test_ext4_mounted_read.py)
ends the file's lookup interval at 22 and its original mount
assignment at 25. Neither 22 nor 24 can start a reservation.
Starting at 25 is valid. In the example another reader has already
advanced the supply to 27. The file receives tickets 27 and 28.
The [driver](kernel/drivers/block-tickets.t) retains 29 through 35.

The bitmap request at byte 44032 appears only under the new
selection. Changing the mount, either selection, the capacity,
the successor supply or the receipt withholds the request.
The original mount still holds 22 through 24 for lookups.
The case uses a synthetic board report around a real ticket
decision. It does not submit a request to a device.

The interpreter rejected a nested tuple parameter containing
`IndexLoad`. Passing the same three fields separately resolved
that diagnostic. Topal lint and both interpreter modes passed.
The runner then reported `direct child terminated by signal 15`
before confirming a build. Leave `Ext4MountedWindow.test_fresh_volume`
paused. The cause and both compiled answers remain unknown.

## Checking the whole mounted read before spending a ticket

TK-DEC-825 applies the [file budget](design/root-block.md#tk-ext4-file-renew-001)
to a [mounted collection](kernel/filesystems/ext4.t).
The [synthetic file](tools/device-tree/test_ext4_mounted_read.py)
has a 1024-byte hole and five initialized bytes in block 150.
The first request ends at the hole boundary and needs no storage.
The next request might cover one zero, all five stored bytes or
one byte on each side of the boundary.

The zero costs no tickets. Both other windows need two tickets,
one for the bitmap and one for the data block. With only ticket
21 left the reader must withhold both the bitmap request and
the leading zero of the crossing window. The mount still owns
tickets 22 through 24. With two tickets left the stored read
can request the bitmap at 44032 and the crossing window can
offer the leading zero. The mount still owns 23 and 24.

Topal lint passed. Both cases agreed in the two interpreter modes
and hosted x86-64 at `-O0`, including the artifact checks. Both
`-O2` builds exceeded 60 seconds under 512 MiB. The first timeout
stopped the batch. The exact grant ran separately. Both optimized
results later passed with the [shared file geometry](#keeping-one-file-geometry-across-allocation-groups).
Live storage remains unverified.

## Reading across a hole with one VFS call

TK-DEC-845 joins the [mounted reader](kernel/filesystems/ext4.t)
to the [VFS call](kernel/vfs/immutable-file.t). The owner stages
an available piece on the current mount. The [collector](kernel/filesystems/ext4-vfs.t)
derives the proposal from the call and the piece, returns it to
the reader and advances the same call with the checked reply.
The owner must keep both returned values together and serialize
the operation. Staging alone gives no receipt.

The [synthetic positional read](tools/device-tree/test_ext4_mount_transfer.py)
requests five bytes at 1022. The two zeros at the end of the hole
require no storage. The call now needs three bytes at 1024 and
has no transfer yet. Ticket 21 requests the bitmap at 44032 and
ticket 22 requests the data at 153600. Confirming `abc` completes
the original request with `00 00 61 62 63`. The mount retains
tickets 23 through 25.

A fresh request for the same three bytes cannot claim the original
request's suffix. Changing the assignment during collection or
staging on the wrong mount also withholds the transfer. Neither
user memory nor a live device participates in this comparison.

Topal lint and both interpreter comparisons passed. The first
hosted build exposed a [compiler type matching error](#distinguishing-rangecall-from-range-call).
After the compiler correction, the unchanged case passed both
interpreters again. The wrapper reported signal 15 before a confirmed
`-O0` build. The cause and both compiled answers are unknown.
Leave `Ext4MountTransfer.test_crossing` paused.

## Confirming mounted bytes with the VFS

TK-DEC-824 keeps the [mount assignment](design/root-block.md#tk-ext4-root-session-001)
on the [ext4 collection](kernel/filesystems/ext4.t).
The collector checks the assignment when accepting a
[VFS proposal](design/immutable-file-description.md#tk-vfs-range-advance-001)
and again before returning the confirmation. The owner uses
the same check for a partial read or the next window of a
completed file. No unbound map or reusable grant is returned.

The [receipt case](tools/device-tree/test_ext4_mounted_read.py)
selects an unwritten extent on inode 141. Lookup consumes
the entire interval from 17 up to but excluding 21. Reading
three zeros at offset 2 needs no more tickets. A changed byte
or description yields no confirmation. A changed mount on
submission cancels the offer. A change at reply time hides
all three fields. Only the matching final collection can offer
the first two zeros for a fresh positional request.

The installed slot case uses an initialized extent and an
ordinary three-byte read on descriptor 4. Description 5
requests offset 0. The expected bytes are `mou`. The two
outcomes use the same copy report. With the original mount the
next request starts at 3 and ends at 5. Changing the assignment
after collection prevents transfer and publication. The next
request still starts at 0.

Topal lint passed. Both interpreter modes agreed on both cases.
Each separate run then reported `direct child terminated by signal 15`
before confirming a build. Leave `Ext4MountedCollection.test_receipt`
and `Ext4MountedSlot.test_publication` paused. The causes and
compiled answers remain unknown. Live I/O, retirement and
serialized use remain unverified.

## Keeping the file on the issuing mount

TK-DEC-823 carries the [mount assignment](design/root-block.md#tk-ext4-root-session-001)
from a completed lookup into the first [ext4 read](kernel/filesystems/ext4.t).
The file retains the mount number and original volume selection.
It receives only the unused part of the issued lookup. The owner
keeps the session's remaining tickets separately. The file exposes
the VFS backing and open outcome only on its own assignment.

The [synthetic cases](tools/device-tree/test_ext4_mounted_read.py)
select inode 141 on mount 7. Four lookup reports consume tickets
17 through 20. The file requests the allocation bitmap at 44032
with ticket 21 and data at 153600 with ticket 22. For a five-byte
file containing `mount`, offset 2 and length 3 select `unt`.
When the lookup ends at 22, the bitmap consumes the final ticket.
The loader cannot borrow ticket 22 from the mount.

An interval starting at 12 instead of 11 covers both file requests
but fails the assignment check. Losing the assignment on a wait,
data report or byte offer cancels the read. A later matching
report cannot revive it. The comparison also separates an explicit
storage failure from cancellation.

Topal lint and the assignment case passed. Both interpreter modes
and hosted x86-64 at `-O0` and `-O2` agreed on that case. The
withdrawal case passed both interpreter modes before the bounded
runner reported `direct child terminated by signal 15`. Neither
build was confirmed. The transient scope was no longer loaded.
The cause and compiled results are unknown. Leave
`Ext4MountedRead.test_withdrawal` paused.

Ticket exhaustion ran separately. Both interpreters and hosted
`-O0` agreed. The `-O2` build exceeded 60 seconds with the original
fixture and again with shared padding. The fixture keeps its original
form. The [later comparison](#keeping-the-path-and-request-with-the-selected-inode)
passed at both optimization levels. Live device behavior remains unverified.

## Opening or inspecting the renewed root

TK-DEC-822 gives [open and stat](kernel/filesystems/ext4.t) a
confirmed prefix directly. The filesystem checks the renewed
cursor and exclusive end against the saved proposal. The caller
supplies the authorization without restating either bound. Choose
one operation and keep its successor. Immutable values still
require a serialized owner to prevent replay.

The [portable cases](tools/device-tree/test_ext4_root_session.py)
compare independent searches from the same starting state. Open
and stat each request ticket 29 and leave the cursor at 34. A
different description proposal fails the permission check and
leaves all five renewed tickets available. A report that repeats
the previous selection without a receipt cannot spend the old
tail. A request that fits the old tail cannot claim an unrelated
renewal either.

The [Q35 case](tools/device-tree/test_q35_mount_renewal.py)
passes the board report into the prefix check. A successful
open consumes tickets 65 through 68 on issue. Withdrawing the
queue before confirmation leaves the cursor at 63 and offers
no read.

The interpreter rejected a tuple result containing the session
type. The final implementation uses a private union and takes
the current report in the same call as the authorization. Topal
lint, the portable search and confirmation comparisons and both
Q35 first-frame comparisons passed under 512 MiB. Both interpreter
modes and hosted x86-64 at `-O0` and `-O2` agreed. High-risk
self-review covered the old tail, the fresh grant and the point
at which a search consumes tickets. Live submission and storage
remain unverified.

## Confirming both volumes on the same queue

TK-DEC-821 connects the [Q35 reservation](kernel/arch/x86_64/board/q35-storage.t)
to the [ext4 renewal plan](kernel/filesystems/ext4.t). The board
retains the previous selection alongside the replacement volume
on the original installation. One observation of the current
queue determines whether to publish both selections. The report
always includes the driver's remaining tickets and receipt.

The [board cases](tools/device-tree/test_q35_storage_scan.py)
start with `[59, 74)` and skip tickets already assigned to another
consumer. They distinguish these outcomes for a request at 82.

| Observation | Previous selection | Replacement | Next driver ticket |
| --- | --- | --- | ---: |
| Same installation | 59–73 | 82–85 | 86 |
| Queue changed before reservation | Absent | Absent | 82 |
| Buffers swapped, domain changed or queue lost after reservation | Absent | Absent | 86 |
| Second reservation on the same queue | 82–85 | 86–89 | 90 |

The [mount comparison](tools/device-tree/test_q35_mount_renewal.py)
passes the filesystem request straight to the board, then passes
the report back to the same plan. In this example the old mount
is exhausted at 63. A refusal leaves the supply at 65. Losing
the queue after reservation leaves the mount unchanged but the
driver at 69. The matching pair permits the first bitmap request
on ticket 65 for sectors 6150 and 6151.

The interpreter rejected a tuple containing the allocation record
as a return type. The board now publishes one record with four
named fields. The comparisons use named functions to inspect and
construct reports. Both modules passed lint. Three board cases,
one ext4 case and both first-frame cases passed both interpreter
modes and hosted x86-64 at `-O0` and `-O2` under 512 MiB. High-risk
self-review covered the shared installation, changed queue and
irreversible driver advance. These are synthetic inputs. The frame
is never submitted.

## Binding a reservation to its mount

TK-DEC-820 moves the choice of renewal bounds into
[ext4](kernel/filesystems/ext4.t). The owner gives `root-renewal`
the session, live mount, count and device supply. It sends
`root-renewal-request` directly to the [driver](kernel/drivers/block-tickets.t).
At confirmation `root-renewal-session` uses that same plan. The
owner cannot change the count or resupply the original bounds.

The [synthetic mount](tools/device-tree/test_ext4_root_session.py)
has four tickets left in `[21, 25)`. Another consumer has advanced
the driver to 29. A request for four needs no renewal. Five takes
`[29, 34)`, eleven reaches the limit of 40 and twelve cannot fit.
The comparison also changes the device, generation, supply cursor
and mount before asking for tickets.

For five tickets the report must give both the previous assignment
and the new one. A missing selection, changed start, expanded grant,
different capacity, missing or mismatched receipt, or inconsistent
driver remainder leaves the mount at 21. The owner still keeps the
driver's actual successor. These cases use invented board selections.
They do not exercise a queue or confirm a live mount.

The first build rejected equality on an optional five-field tuple.
The final code uses the existing receipt check after unpacking the
option. Topal lint and five cases passed under 512 MiB in both
interpreter modes and on hosted x86-64 at `-O0` and `-O2`. High-risk
self-review covered stale selections, exact receipt matching and
preservation of the driver's cursor on refusal.

## From a renewed mount to the first file bytes

TK-DEC-819 joins the [mounted lookup](kernel/filesystems/ext4.t)
to the [installed reader](kernel/transport/virtio-block.t). In the
[hosted example](tools/device-tree/test_q35_mount_renewal.py), the
identity, GPT and four root metadata reports are inputs. The driver
has already reserved tickets 63 and 64 for a different consumer.
The [Q35 owner](kernel/arch/x86_64/board/q35-storage.t) assigns
`[65, 71)` to the mount, which issues the whole range for `hello`.

The comparison starts a fresh installed port. Each submission uses
the port returned by the preceding handoff. The first four reports
stay with the lookup. Only the exact file permission for inode 13
can take the remaining two tickets into the provider read.

| Submission | Ticket | Selection | Relative bytes | Absolute sectors |
| ---: | ---: | --- | --- | --- |
| 1 | 65 | Directory block bitmap | 3072–4095 | 6150–6151 |
| 2 | 66 | Root directory | 25600–26623 | 6194–6195 |
| 3 | 67 | Inode bitmap | 4096–4103 | 6152 |
| 4 | 68 | Inode 13 | 11264–11519 | 6166 |
| 5 | 69 | File block bitmap | 3072–4095 | 6150–6151 |
| 6 | 70 | File data | 26624–27647 | 6196–6197 |

Each frame requires a confirmed notification, queue indication,
ordered collection and an idle port after the copy. A changed queue
at the first handoff must withhold the port and cancel the lookup.
A late good report cannot restart it. Losing the queue after inode
verification must withhold the delegation. The five-byte file starts
with `abcde`. The requested three bytes starting at offset one
must give only `bcd`, even though the block contains further data.

Both interpreter modes passed this six-read comparison under
512 MiB. The runner reported `direct child terminated by signal 15`
after the file result and before confirming the first build.
The cause and compiled results are unknown. Leave
`Q35MountRenewal.test_ordered_window` paused. High-risk self-review
covered all six ticket and sector calculations, the two partial
sector selections, file access and byte bounds. This checks an
offered provider window. Live I/O, delivery to a process and
continuity from startup on one queue remain unverified.

The shorter first-frame case and the [partition comparison](tools/device-tree/test_q35_startup.py)
passed both interpreter modes and hosted x86-64 at `-O0` and
`-O2` under 512 MiB after sharing the ordered transfer helper.
The [separate file window checks](tools/device-tree/test_ext4_root_session.py)
for ticket exhaustion and data delivery also passed all four
modes under 512 MiB with the new issue interface. They use
synthetic file replies without the ordered queue.

## Keeping the lookup with its mount

TK-DEC-818 changes the [ext4 owner](kernel/filesystems/ext4.t)
to keep an issued lookup with its successor session. A pending
component no longer leaves the owner. Every request, report and
result uses the mount and full [current assignment](design/root-block.md#tk-ext4-root-session-001).
The filesystem can still report progress without releasing the reader.
Cancellation never restores tickets.

The [owner comparison](tools/device-tree/test_ext4_root_session.py)
issues `[17, 21)`. A matching wait keeps ticket 17 pending.
Reassigning the same partition from ticket 12 instead of 11 still
covers the requested ticket. A report against that assignment cancels
the operation. The original owner sees no request on a late reply
and still has only `[21, 25)`. The case also checks a missing board,
another mount, a failed read and refusal before the first read.

Topal lint and both interpreter modes passed under 512 MiB.
The [bounded runner](../scripts/run_bounded.py) reported
`direct child terminated by signal 15` after the file result
and before confirming the first hosted build. The cause is unknown.
Leave `Ext4RootSession.test_issue_owner` paused. Both compiled
results for this case remain open.

The separate short-prefix and [Q35 first request](tools/device-tree/test_q35_mount_renewal.py)
comparisons passed both interpreter modes and hosted x86-64 at
`-O0` and `-O2`. The stat reader spent tickets 17 and 18 and
could not borrow 19. A changed end cancelled a valid bitmap reply
without changing the successor budget. The Q35 owner still issued
the expected two-sector request on ticket 65.

The file-grant case checked a withheld pending reader, a changed
assignment at release, and a late report after completion. Both
interpreters passed. The runner again reported `direct child terminated by signal 15`
before the first build confirmation. Leave `Ext4FirstRead.test_file_grant`
paused. The cause and both compiled answers are unknown. The earlier
combined stat and open and second slot read remain paused and their
evidence predates this interface.

Six additional cases for stat access, reuse, renewal, assignment
identity, refusal and bounds passed in both interpreters and both
hosted profiles under 512 MiB. High-risk self-review followed the
assignment through every issue transition, terminal immutability,
the independent file grant and preservation of the session cursor.
These synthetic cases leave live ownership and queue drain open.

## Renewing the volume on the same queue

TK-DEC-817 connects [board renewal](kernel/arch/x86_64/board/q35-storage.t)
to the [driver supply](kernel/drivers/block-tickets.t). The board
checks the installation, original device lifetime and limit before
asking the driver for the next positive prefix. A single reservation
result supplies both the receipt and replacement volume. The owner
keeps the driver's remaining tickets even if the mount loses its
queue before confirming the renewal.

The [board cases](tools/device-tree/test_q35_storage_scan.py) start
with a volume ending at 74. Another user takes tickets through 81.
The next four belong to the replacement volume. A second reservation
starting at 85 overlaps it and fails. Starting at 86 can use the
last four tickets. The checks also cover changed device identities,
limits, buffer labels, missing proposals and lost installations.

The [mount case](tools/device-tree/test_q35_mount_renewal.py) starts
with exactly four metadata tickets. After inode 2 and a separate
two-ticket allocation, the mount requests `[65, 69)`. The first
lookup needs the block bitmap at byte 3072. Relative sector 6 on
the partition starting at 6144 gives absolute sector 6150. A 1024-byte
read covers two sectors. The prior volume and a changed queue must
both withhold the frame.

High-risk self-review followed the supply through both owners,
including the case where the mount cannot confirm a successful
reservation. The comparison supplies synthetic identity, GPT and
metadata reports and uses a fresh installed port to inspect the
frame. It leaves continuous queue operation, submission, delivery
and live filesystem access unverified.

The interpreter rejected a result record containing the volume
union. The board now returns a union with separate projections
for the driver result and the volume. Topal lint passed. Both
interpreter modes and hosted x86-64 at `-O0` and `-O2` passed
the four volume tests and the mount comparison under 512 MiB.

## Checking the assignment on a retained mount

TK-DEC-816 changes the [ext4 session](kernel/filesystems/ext4.t)
to require the [whole selection](design/root-block.md#tk-ext4-root-session-001)
after preparation. The [three-group fixture](tools/device-tree/test_ext4_root_session.py)
starts at ticket 11. Six metadata reads leave the cursor at 17.
Changing only the start to 12, the end to 26 or the allowance to
2048 still covers the requested interval `[17, 21)`. Each change
withholds the budget, open and stat read. The original owner can
still issue ticket 17 for the allocation bitmap at byte 25600.

After that prefix the session retains `[21, 25)`. Presenting the
cursor as the original start fails both reservation and confirmation.
The [driver](kernel/drivers/block-tickets.t) can reserve `[29, 34)`
from a later supply ending at 40. Only the reserved interval can
identify the renewed mount. The cursor advances independently again.

High-risk self-review followed the preparation checks, all five
session operations, prefix consumption and both renewal boundaries.
The first hosted build rejected an inline function call in the
equality test. Naming the expected selection separately resolved
the overload. Topal lint and 13 selected cases passed under 512 MiB
in both interpreter modes and on hosted x86-64 at `-O0` and `-O2`.
The [startup fixture](tools/device-tree/test_q35_startup.py) now
passes the board selection to the budget query. The earlier startup
results below predate that change. The interrupted combined startup,
stat followed by open and second slot read remain paused.

## From ordered startup to the ext4 root

TK-DEC-815 extends the [ordered startup comparison](tools/device-tree/test_q35_startup.py)
from the PCI walk and [three GPT reads](#from-queue-publication-to-a-partition)
through a complete one-group root preparation. The board retains
[the selected partition](#keeping-the-partition-with-the-board-assignment).
Each submission starts with the previous port and uses the board's
current access pair again when taking the result.

| Submission | Ticket | Relative byte range | First sector | Reply including status |
| ---: | ---: | --- | ---: | ---: |
| 5 | 59 | Superblock at 1024, 1024 bytes | 6146 | 1025 |
| 6 | 60 | Descriptor at 2048, 32 bytes | 6148 | 513 |
| 7 | 61 | Allocation bitmap at 4096, 8 bytes | 6152 | 513 |
| 8 | 62 | Inode 2 at 8448, 256 bytes | 6160 | 513 |

The superblock takes two 512-byte data descriptors on a single
command. This adds four steps to the publication sequence. The
last read returns the whole sector but the inode occupies only
its second half. The [filesystem](kernel/filesystems/ext4.t)
retains directory 2 for mount identity 7, with tickets 63 through
73 and 1024 bytes available for the next operation.

Changing the generation in the returned inode without updating its
checksum leaves the port idle but supplies neither a directory nor
a session. Withdrawing board readiness after the copy prevents
handoff. It also prevents retaining a session from otherwise valid
metadata. High-risk self-review followed the domain, all eight
submission numbers, the ticket interval and each aligned transfer.
The host comparison uses invented metadata. It cannot establish
a live mount, media stability or access from a guest process.

Both interpreter modes passed the full sequence under 512 MiB.
The [bounded runner](../scripts/run_bounded.py) reported
`direct child terminated by signal 15` after the file result and
before the first [build confirmation](tools/device-tree/test_compiled_policy.py).
The cause is unknown. Leave this combined case paused. Both hosted
compiler results remain unverified. The separate partition test
passed both interpreter modes and hosted x86-64 at `-O0` and `-O2`
under 512 MiB after the shared transfer helper changed.

## Keeping the partition with the board assignment

TK-DEC-814 adds a volume to the [Q35 board](kernel/arch/x86_64/board/q35-storage.t).
`scan-volume` selects the partition through the existing scan checks.
It preserves the assignment and remaining grant together. The
filesystem obtains its input from `current-volume`. The board pairs
each metadata request with the corresponding installation in
`volume-access` for [admission and handoff](#matching-the-port-at-handoff).

The [comparisons](tools/device-tree/test_q35_storage_scan.py) use
the result of three GPT reads. Ticket 59 can read 1024 bytes at
offset 1024. Ticket 73 can read the last byte. The preceding table
ticket and ticket 74 are outside the grant. An empty read, a byte
beyond the partition, different space or a change to any of the six
region fields yields neither installation nor request. These checks
establish bounds. The filesystem still sequences the individual reads.

Loss of readiness, swapped ring labels, another domain, changed
negotiated features, a different notification location or changed
device limits withdraw the volume. A change to unused feature bits
preserves it. An incomplete or over-budget scan cannot supply one.

High-risk self-review followed the original assignment through
selection and checked both ends of each interval. The interpreter
required the storage observation to be unpacked in the parameter
list. The first caller also reused a PCI binding name. Both were
corrected. The two volume cases passed in both interpreter modes
and hosted x86-64 at `-O0` and `-O2` under 512 MiB. All inputs were
synthetic. Live replacement and media stability remain open.

## Keeping the installation between commands

TK-DEC-812 adds `open-installed-port` to the [block transport](kernel/transport/virtio-block.t).
The older layout contained the geometry and queue budget. A second
queue with exactly those bounds could supply different labels for
the next command. The new port keeps the original domain, table,
available ring and used ring in its cursor, including while idle.

The [port comparison](tools/device-tree/test_virtio_port.py) opens
with domain 9 and labels 31, 32 and 33. A receipt built entirely in
domain 10 works on an unbound port but supplies no construction or
stores on this one. Changing an index, aliasing two labels or leaving
no byte for status prevents opening. Whole publication and untracked
construction keep the installed inquiry pending.

The [reader comparison](tools/device-tree/test_virtio_reader.py)
selects five bytes starting at offset 510. A refused selection and an
empty read leave the first submission available. The general reader
then requires ordered evidence on the installed port. Replacing any
one label or exchanging the two ring roles fails before the first
transfer, between transfers and after success or a device error.
The original installation supplies bytes 11 through 15 on success.
The next command uses submission three even after an error on two.

High-risk self-review followed the cursor through each constructor
and release. The first test caller captured a function value the
hosted compiler could not lower. Binding each synthetic receipt
directly preserved the comparison. The new cases passed both
interpreters and hosted x86-64 at `-O0` and `-O2` under 512 MiB.
This tests decisions over labels. Live storage and exclusive
ownership remain unverified.

## Matching the port at handoff

TK-DEC-813 uses the [installed port](#keeping-the-installation-between-commands)
for [ordered Q35 startup](tools/device-tree/test_q35_startup.py).
The board supplies its current installation when opening the port,
consuming the identity, starting each read and taking the resulting
report and port together. Each table request also uses the current
funded selection. A separate layout or an old queue with the right
limits cannot provide the evidence needed by this path.

Replacing just the used ring after the identity copy leaves the
reply on the port and supplies no observation. Doing so between
reads yields no next frame. Replacing it after the table copy
withholds both the bytes and the idle port. A wrong read ticket
also fails, even on the right installation.

The [logical read comparison](tools/device-tree/test_virtio_reader.py)
checks admission, waiting, successful delivery, device error,
short copy and cancellation. The owner keeps the reader when the
installation no longer matches. On the original installation a short
copy returns a broken port and cancellation returns a draining one,
both with the key for submission two. Neither supplies bytes.

High-risk self-review followed the pending command and the idle
cursor separately. The owner must serialize consumption and keep
the original reader for recovery. No provider or device was run.
Both comparisons passed in directory and file mode and on hosted
x86-64 at `-O0` and `-O2` under 512 MiB.

## From queue publication to a partition

TK-DEC-811 carries a single [synthetic startup](tools/device-tree/test_q35_startup.py)
from the PCI walk through [queue publication](#publishing-the-surveyed-queue)
and the [identity inquiry](#from-activation-through-the-first-interrupt).
It reserves for four GPT slots and 15 filesystem reads up front.
Each sector uses the port returned by the previous submission and
the original queue buffers. The caller supplies separate observations
for publication, notification, interrupt status, used entry, return
of ownership and reply copy.

| Submission | Ticket | Operation | Header and reply labels |
| ---: | ---: | --- | --- |
| 1 | 55 | Identify `topal-root` | 34 and 35 |
| 2 | 56 | Read protective MBR | 36 and 37 |
| 3 | 57 | Read primary GPT header | 38 and 39 |
| 4 | 58 | Read four entries | 40 and 41 |

The [ordered reader](kernel/transport/virtio-block.t) withholds
the port before each 513-byte reply copy. The header alone cannot
publish a region. The [board](kernel/arch/x86_64/board/q35-storage.t)
selects partition one starting at sector 6144 for 4096 sectors.
Tickets 59 through 73 remain available to the filesystem.

Changing the second entry's identifier leaves the requested first
entry intact. The port still completes the read and returns to idle.
Discovery rejects the altered table against the original checksum.
Releasing the final read with the preceding ticket also fails.

High-risk self-review followed the original installation, ticket
and submission numbers and the two independent buffer labels
per command. The inputs are constructed in memory. Device access,
the distribution's actual GPT and mounting ext4 remain unverified.
The comparison passed both interpreters and hosted x86-64 at
`-O0` and `-O2` under 512 MiB.

## Retaining buffers on publication failure

TK-DEC-810 records what the [board](kernel/arch/x86_64/board/q35-storage.t)
knows when publication stops. Before activation takes over,
`stop-publication` closes the attempt. A failed operation does
the same. Use `publication-hold` on that successor to distinguish
the confirmed parts from the one prepared part whose publication
is uncertain. Both keep the original queue key and buffer labels.

For example, after preparing label 33 the owner receives no
confirmation for the used ring. Labels 31 and 32 remain confirmed.
Label 33 stays separate even after a late success. A rejected
preparation cannot supply trusted evidence of another buffer. The
provider must account for its own outstanding work in either case.
Only independent recovery can establish safe reclamation.

High-risk self-review covered all seven stopping points, failed
operations, late replies and repeated stops. Topal lint and five
[board cases](tools/device-tree/test_q35_storage.py) passed under
512 MiB in both interpreters and hosted x86-64 at `-O0` and `-O2`.

## Publishing the surveyed queue

TK-DEC-809 adds a [board path](kernel/arch/x86_64/board/q35-storage.t)
from the completed survey to activation. Start `storage-publication`
with that survey and the provider limits. The state retains the
confirmed prefix. The caller supplies one observation at a time.

| State | Request | Reply |
| --- | --- | --- |
| Buffer due | `publication-buffer` gives the next role, extent and alignment for this queue. | `publication-prepared` checks the reported part, clearing and ownership. |
| Reference due | `publication-reference` identifies the field and the prepared buffer. | `publication-received` checks the complete operation and success indication. |
| Three references published | `published-activation` gives the first activation state. | Follow the [activation sequence](#activating-the-surveyed-q35-queue). |

The [comparison](tools/device-tree/test_q35_storage.py) starts
without an installation list. It alternates those requests and
confirms that the first status read is still unavailable when
the used ring has been prepared. After its publication, the
18 separate activation replies produce the installation used
for identity. The comparison also changes the generation,
reuses either prior label and supplies out-of-order, incomplete
and failed publications. A late success cannot resume a failed
attempt. The provider remains responsible for recovery.

High-risk self-review covered the transition between preparation
and publication, replacement labels, missing evidence and reuse of
the retained survey. Topal lint and 12 board cases passed under
512 MiB in both interpreters and hosted x86-64 at `-O0` and `-O2`.

## Locating the three queue references

TK-DEC-808 binds each [prepared part](#checking-a-prepared-buffer)
to a logical eight-byte field in the [PCI common region](kernel/transport/virtio-pci.t).

| Buffer role | Example label | Buffer offset | Common displacement |
| --- | ---: | ---: | ---: |
| Descriptor table | 31 | 0 | 32 |
| Available ring | 32 | 0 | 40 |
| Used ring | 33 | 0 | 48 |

The [comparisons](tools/device-tree/test_virtio_pci.py) check
a 56-byte region starting at BAR displacement four. The used-ring
field fits exactly. Shortening the region by one byte prevents
publication. A four-byte report cannot complete any reference.
Changing any of the 22 controller, reference and field components
of the available-ring report independently breaks the match.

High-risk self-review covered the gateway, relative bounds, buffer
offset and full-operation confirmation. The driver receives no
device-visible addresses. An x86-64 configuration window and an
arm64 mapped provider must preserve the same logical operation.
Actual provider ordering, mappings and device effects remain open.
Topal lint and all 21 PCI cases passed under 512 MiB in both
interpreters and hosted x86-64 at `-O0` and `-O2`.

## Checking a prepared buffer

TK-DEC-807 separates preparation from publication in
[queue configuration](kernel/transport/virtio-config.t).
For the third part of the example, the provider has received a
request for 2054 usable bytes aligned to four bytes. It reports
that it cleared the part and prepared it for device ownership
under label 33. The reference proposal contains the original
queue key, role 3, label 33 and offset zero. The population still
requires the third publication. Even this last preparation cannot
produce the first activation operation.

The [comparisons](tools/device-tree/test_virtio_activation.py)
exercise all three roles. They vary each member of the queue key,
the length, alignment, role, label, order and both preparation
observations. The interpreter rejected an initial nested parameter
containing the queue union. The function now unpacks the installed
parts directly. High-risk self-review covered the shared part check,
label reuse and the distinction between proposing a reference and
confirming its publication. Only the [device provider](../docs/systems-profile.md#devices-and-dma)
can establish actual ownership, visibility and disjointness.

Topal lint passed. Both interpreters and hosted x86-64 at `-O0`
and `-O2` passed five preparation and activation cases and 19
configuration cases under 512 MiB. Both isolated transfer arithmetic
checks passed LLVM verification under 1,455 MiB.

## From activation through the first interrupt

TK-DEC-806 follows one [hosted application](tools/device-tree/test_q35_storage.py)
from the PCI capability walk to the first partition request. It
obtains the session from the [18 activation replies](#activating-the-surveyed-q35-queue).
The inquiry now exercises [notification](#selecting-the-q35-notification-write),
[interrupt matching](#matching-the-q35-interrupt-to-a-wait) and
[ordered completion](#collecting-one-submission-in-order) on that session.

| Point in the inquiry | Observed result |
| --- | --- |
| Notification | Queue zero, gateway 132, BAR 4, region base 12288, displacement 4092 and width 2. |
| Interrupt | The one-byte field at region base 4096 reports both queue and configuration indications. |
| Recheck | Generation 42, original configuration words, domain 9 and labels 31, 32, 33 still match. |
| Before copying the reply | No identity is available. |
| After the copy | Ticket 55 returns `topal-root`. Discovery starts at 56. A second consumption fails. |

The [board](kernel/arch/x86_64/board/q35-storage.t) and
[port](kernel/transport/virtio-block.t) use the original assignment
through the configuration recheck. High-risk self-review followed
the binding across notification, the joint interrupt and delivery.
The new case and nine related board cases passed both interpreters
and hosted x86-64 at `-O0` and `-O2` under 512 MiB.
The synthetic caller supplies successful visibility and ownership
receipts. Live PCI, DMA and interrupt delivery remain unverified.

## Activating the surveyed Q35 queue

TK-DEC-805 joins the [board](kernel/arch/x86_64/board/q35-storage.t)
to the [activation sequence](#confirming-block-queue-activation).
`storage-activation` takes the completed survey, limits and receipts.
`activation-field` identifies the next operation and the installation
that must answer it. Pass one reply to `activation-received` and
keep its successor. The board rechecks the observations against the
retained survey and publication. Only `activated-storage` on a
completed attempt can pass a session to the ticket owner.

The [comparisons](tools/device-tree/test_q35_storage.py) follow
all 18 requests on generation 42, mapping limit 512, writable
space 1025 and domain 9 with buffer labels 31, 32 and 33. A new
installation with label 41 or one extra byte of writable space
can start its own attempt. Neither can use the original reply.
A status change on the last read leaves tickets 55 through 89
available. A subsequent good reply cannot repair the attempt.
In the successful case ticket 55 identifies `topal-root` and the
first partition request starts at 56.

The compiler gives integer triples a specialized representation.
Nesting one in a list element or optional request failed hosted
compilation. The request keeps generation and the two limits
as separate fields alongside the four installation labels. The
board retains the report history internally. No language change
was needed.

High-risk self-review covered replacement buffers, partial publication,
reset during readback, failure finality and the ticket handoff.
Lint and 25 board comparisons passed under 512 MiB in both
interpreters and hosted x86-64 at `-O0` and `-O2`.
These are decisions over immutable observations. A live provider must
serialize replies and preserve the original buffers through recovery.

## Locating activation fields

TK-DEC-804 uses the [PCI layout](kernel/transport/virtio-pci.t)
retained at negotiation. In the [synthetic example](tools/device-tree/test_virtio_pci.py)
the gateway is at 132, the common region starts at zero in BAR 4
and its length is 4096. Enabling the queue requires both bytes at
28. Setting driver readiness needs only byte 20. No other activation
step can request a write.

High-risk self-review covered the shared feature and activation
location calculation, bounds on each field and the checks on returning
reports. Changing any controller or field component of the enable
write breaks its match. The decoder preserves a rejected position
so the next read cannot stand in for the failed write.

Topal lint and all 19 PCI comparisons passed under 512 MiB in both
interpreters and hosted x86-64 at `-O0` and `-O2`. These comparisons
use invented reports and perform no device transactions.

## Confirming block queue activation

TK-DEC-803 adds a [configuration policy](kernel/transport/virtio-config.t)
for the interval after the third publication receipt. The driver
has accepted the features and still holds all three buffers.
At each prefix it can request one more operation. Only the complete
sequence can produce a session and transfer budget.

| Ordinals | Evidence required in order |
| --- | --- |
| 31–35 | Read status 11, generation, selector zero, depth and disabled state. |
| 36–41 | Write enable 1, read it back, then confirm selector, depth, generation and status 11. |
| 42–48 | Write status 15, read it back, then confirm selector, depth, enable 1, generation and status 15. |

The [comparisons](tools/device-tree/test_virtio_activation.py)
cover every prefix, missing publication, extra or reordered reports,
wrong operations and changes at both readbacks. High-risk self-review
covered the interval after each write, when the device may already
have changed state. A failed check gives no permission to reuse a
buffer. The [provider](../docs/systems-profile.md#devices-and-dma)
still owns ordering, recovery and actual hardware access.

Topal lint passed. Both interpreters and hosted x86-64 at `-O0` and
`-O2` passed three activation, six negotiation and 19 configuration
cases under 512 MiB. The two isolated compiler checks for transfer
size and admissibility passed under 1,455 MiB. They verify arithmetic
and LLVM IR independently of queue activation.

## Requesting storage after the survey

TK-DEC-802 lets the [board](kernel/arch/x86_64/board/q35-storage.t)
request the next buffer using the completed survey, provider limits
and previous receipts. Activation rechecks the full set using the
[same planner](kernel/transport/virtio-config.t). The board cannot
infer enablement or driver readiness from those receipts.

| Confirmed parts | Next requirement | Alignment in bytes |
| ---: | --- | ---: |
| 0 | 4096-byte descriptor table | 16 |
| 1 | 518-byte available ring | 2 |
| 2 | 2054-byte used ring | 4 |
| 3 | No further allocation. Return domain 9 and labels 31, 32, 33. | |

These [cases](tools/device-tree/test_q35_storage.py) use depth 256,
generation 42 and queue zero. Reducing the writable space to 513
bytes still requires the whole table. A generation or domain mismatch,
an unexpected role, reused label, missing sample or fourth receipt
yields neither a request nor installation labels.

High-risk self-review covered the shared planning path, receipt
order, domain changes, partial installation and separate readbacks.
Topal lint passed. Both interpreters and hosted x86-64 at `-O0`
and `-O2` passed 20 Q35 cases, six negotiation cases and 19
configuration cases under 512 MiB. The two isolated transfer
calculations passed LLVM and allocation checks under 1455 MiB
against the updated configuration source. Device allocation,
publication and execution remain unverified.

## From queue selection to the first partition ticket

TK-DEC-801 takes the [retained controller](kernel/arch/x86_64/board/q35-storage.t)
from feature acceptance into [queue discovery](#discovering-the-disabled-queue).
The [Q35 caller](tools/device-tree/test_q35_storage.py) supplies
individual reports through operation 29. It supplies neither a
queue description nor a separate device sample. With matching
publication and readiness observations it obtains the 1024-byte
limit and reserves ticket 55 for identity. Partition discovery
starts at ticket 56 after the matching serial reply.

The board reports a changed generation separately. Partial
negotiation, a missing final status, a stale controller, a crossed
region or an extra report cannot consume a ticket. Depth 128 passes
the transport's power-of-two check but fails the board profile.
Notification offset 1024, zero capacity and a 513-byte block also
withhold the layout. High-risk self-review covered the original
site, order, retention across publication and refusal paths.

Topal lint, four new cases and four feature regressions passed
under 512 MiB in both interpreters and hosted x86-64 at `-O0`
and `-O2`. These checks use synthetic reports. The provider still
owns device access, storage and synchronization.

## From ordered features to partition discovery

TK-DEC-798 connects the [feature fields](#locating-the-feature-fields)
to the [board](kernel/arch/x86_64/board/q35-storage.t). The
[caller](tools/device-tree/test_q35_storage.py) supplies the selected
layout, field reports and the queue observations. It supplies no
aggregate feature record. The board derives the pair, resolves the
notification offset using the retained regions and applies the same
storage checks as [aggregate startup](#starting-the-q35-storage-session).

At offset 1023 the two-byte notification fits. Offset 1024 fails.
The successful path returns a 1024-byte limit and reserves 19 tickets.
The identity command uses ticket 55. After the synthetic `topal-root`
reply, partition discovery begins at 56 with exclusive end 74.
A missing final read, wrong access mode, status rejection, wrong
region, seed function or stale lifetime leaves the supply at 55.
Neither a changed generation nor an early ready report yields storage.

The first hosted build stopped at the controller call. The
[module selection rule](../spec/compiler.md#topal-compiler-library-module-selection-001--selective-source-graph)
requires the application to name each participating module. The
caller now checks the controller, range, transfer limit and command
frame explicitly. Four new tests and ten startup, assignment and
identity regressions passed in both interpreters and hosted x86-64
at `-O0` and `-O2` under 512 MiB. Topal lint passed. High-risk
self-review covered first-operation admission, retained regions,
late failure and supply preservation. No live reset, register access
or storage transfer was performed.

## Starting the Q35 storage session

[TK-DEC-746](design/root-block.md#tk-x64-q35-root-001) moves
the sequence from root controller selection through both readbacks
into the [board module](kernel/arch/x86_64/board/q35-storage.t).
The [caller](tools/device-tree/test_q35_storage.py) supplies
observations and receives one session and budget from the board.
With 1025 writable bytes the session permits two sectors. With
513 bytes it permits one. The original function stays with the
confirmed layout for the subsequent inquiry.

A mismatched function, configuration change, missing notification
field, wrong domain, duplicate label or incorrect readback yields
no layout. A read from a previous lifetime cannot occupy the new
port. The port still accepts an identity request.

The initial comparison expected two modules outside the compiler's
selected calls. Exercising the stale read and the actual port now
selects both modules. All three cases passed both interpreters and
hosted x86-64 at `-O0` and `-O2` under 512 MiB. Inputs remain
synthetic. No device transaction was performed.

## Reserving the root inquiry

[TK-DEC-747](design/root-block.md#tk-x64-q35-root-001) shares
the [board checks](kernel/arch/x86_64/board/q35-root.t) between
the initial ticket proposal and the accepted inquiry. The
[storage owner](kernel/arch/x86_64/board/q35-storage.t) requests
19 tickets from the interval `[55, 90)`. The assignment retains
the original session, queue budget and first ticket 55. The next
consumer starts at 74. Eight tickets suffice for the minimum
assignment. Taking the whole supply prevents a second inquiry.

The [comparisons](tools/device-tree/test_q35_storage.py) reject
stale lifetimes, another device, a failed activation, invalid or
exhausted supplies and insufficient workspace without advancing
the cursor. All five storage cases and four existing [board
cases](tools/device-tree/test_q35_root_plan.py) passed both
interpreters and hosted x86-64 at `-O0` and `-O2` under 512 MiB.
The live owner still has to serialize access to its supply.

## Returning the identity and port

[TK-DEC-748](design/root-block.md#tk-virtio-port-001) returns
the [port](kernel/transport/virtio-block.t) with its consumed
identity. A missing selection, wrong ticket or crossed token
leaves the reply available. A matching error releases the order
without offering a disk. After a successful return, a second
acknowledgement yields no observation.

The [board](kernel/arch/x86_64/board/q35-storage.t) checks the
session and the queue budget against its assignment. The
[comparison](tools/device-tree/test_q35_storage.py) changes each
of those ten fields separately. Only the matching observation
offers the 12 GiB disk, slot one and tickets 56 through 73.
All three cases and four existing [port cases](tools/device-tree/test_virtio_port.py)
passed both interpreters and hosted x86-64 at `-O0` and `-O2`
under 512 MiB. The reports describe synthetic completions.

## Scanning on the returned port

[TK-DEC-749](design/root-block.md#tk-x64-q35-root-001) retains
the [board plan](kernel/arch/x86_64/board/q35-root.t) while the
[scanner](kernel/drivers/gpt.t) requests three sectors. After
identity the [synthetic port](tools/device-tree/test_q35_storage_scan.py)
uses submission numbers 2 through 4 for the protective record,
primary header and entry array. Tickets 56, 57 and 58 belong to
that assignment. The board releases partition one starting at
sector 6144 with length 4096 sectors and tickets `[59, 74)`.

Changing the segment limit from 512 to 1024 preserves the
session's transfer limit. It still invalidates the queue budget.
Neither that change nor loss of readiness permits starting or
publishing the scan. The original fixture reused a PCI binding
name for the GPT request. The corrected two cases and all eight
[storage checks](tools/device-tree/test_q35_storage.py) passed both
interpreters and hosted x86-64 at `-O0` and `-O2` under 512 MiB.
The sectors were invented. No disk image was opened.

## Rejecting replacement buffers

[TK-DEC-750](design/root-block.md#tk-x64-q35-root-001) keeps
the translation domain and three ordered labels from the
[queue population](kernel/transport/virtio-config.t) in the
[board assignment](kernel/arch/x86_64/board/q35-storage.t).
Incomplete and invalid populations yield no labels.

The [comparisons](tools/device-tree/test_q35_storage_scan.py)
replace each buffer individually, exchange two labels or move
all three to another domain. Each replacement makes a valid
queue with unchanged session and budget. None can start the old
scan. Replacing the table or switching domains after the three
reads also prevents publication.

All three scan cases, eight [storage cases](tools/device-tree/test_q35_storage.py)
and two [publication cases](tools/device-tree/test_virtio_pci_root.py)
passed both interpreters and hosted x86-64 at `-O0` and `-O2`
under 512 MiB. The four changed Topal modules passed lint.
The synthetic labels do not establish device ownership or address
translation on a running system.

## Retaining negotiated features

[TK-DEC-751](design/root-block.md#tk-x64-q35-root-001) keeps the
two words from the exact feature acceptance used to start the
[queue](kernel/arch/x86_64/board/q35-storage.t). The board saves
them only after the ready readback. The [scan tests](tools/device-tree/test_q35_storage_scan.py)
change the read-only bit or platform access bit independently.
Each queue supports a fresh assignment with the same limits.
Neither can continue the old assignment. Removing unselected
offer bits leaves both discovery and publication intact.

The interpreter rejected a nested union parameter and the hosted
compiler rejected an optional result carrying the extra feature
pair. Keeping the checked words in the board's existing tuple
preserves the transport interface. All four scan cases passed
both interpreters and hosted x86-64 at `-O0` and `-O2` under
512 MiB. The tests use invented observations.

## Retaining device limits before clipping

[TK-DEC-784](design/root-block.md#tk-x64-q35-root-001) keeps the
validated device words in the [board assignment](kernel/arch/x86_64/board/q35-storage.t).
The [scan comparison](tools/device-tree/test_q35_storage_scan.py)
first reproduced an incorrect match. A device reporting 255 segments
continued an assignment made for 254. Both counts yield 254 usable
segments on this queue. The same ambiguity occurs when mapping limits
clip segment sizes of 2048 and 4096 bytes, or when zero and one both
yield a single usable segment.

The board now rejects all three substitutions. A fresh assignment
can use the changed device. A scan completed under the original
assignment cannot publish a partition after the segment count changes.
All eight scan cases passed in both interpreters and hosted x86-64
at `-O0` and `-O2` under 512 MiB. The observations are synthetic.
The provider still has to observe changes on a running device.

## Retaining the PCI notification field

[TK-DEC-752](design/root-block.md#tk-virtio-pci-001) keeps the
notification field from the [selected PCI queue](kernel/transport/virtio-pci.t)
with the [board assignment](kernel/arch/x86_64/board/q35-storage.t).
The [queue case](tools/device-tree/test_virtio_pci_root.py) expects
gateway 132, BAR 4 and a two-byte field at displacement 4092
in a 4096-byte region starting at 12288.

The [scan cases](tools/device-tree/test_q35_storage_scan.py)
move the field back four bytes or shorten the region by two bytes.
Both replacements still fit and accept fresh assignments. Both
prevent a scan on the original assignment. Moving the field after
the final read also prevents publication. With a zero multiplier,
offsets 0 and 65535 give the same field and the scan can proceed.

All five scan cases, eight storage cases and eleven PCI root cases
passed both interpreters and hosted x86-64 at `-O0` and `-O2`
under 512 MiB. All three changed Topal modules passed lint.
No PCI transaction or device notification was issued.

## Binding a scan to its assignment

[TK-DEC-753](design/root-block.md#tk-x64-q35-root-001) moves
the choice of plan and current session from the caller into the
[Q35 storage module](kernel/arch/x86_64/board/q35-storage.t).
`begin-scan` checks the original assignment, storage and consumed
identity together. The returned value supplies `scan-request`,
`scan-source` and `scan-partition`. The latter two recheck the
current storage independently. Changing it between GPT completion
and publication therefore withholds the volume.

The [comparisons](tools/device-tree/test_q35_storage_scan.py)
start two independent cases at ticket 55 with exclusive ends
63 and 74. Both reach discovery. The completed table for 74
cannot publish against the assignment ending at 63. A premature
identity return, a different first ticket or changed queue at
entry prevents discovery. Supplying the original queue afterwards
does not revive those attempts.

All six scan cases and eight [board cases](tools/device-tree/test_q35_storage.py)
passed both interpreters and hosted x86-64 at `-O0` and `-O2`
under 512 MiB. The board module passed lint. These synthetic checks
leave live serialization and retirement with the provider.

## Sizing a GPT reservation

[TK-DEC-754](design/root-block.md#tk-gpt-discovery-001) lets the
[driver](kernel/drivers/gpt.t) estimate discovery tickets from the
logical block size and entry limit. A 128-slot table needs 34
tickets at 512 bytes and six at 4096 bytes. Count one protective
read and one header read in either case. After the header passes,
the scheduler applies the same rounding to the actual entries left.
Only completed reads advance the cursor.

The [budget check](tools/device-tree/test_gpt_discovery.py) compares
30 combinations, including the largest on-disk count, a short
page and unsupported units. The compiler required an explicit
nonzero divisor check. The interpreter could not resolve the
parameter in a nested match. A separate function adds the two
initial reads. All ten discovery tests passed both interpreters
and hosted x86-64 at `-O0` and `-O2` under 512 MiB. The budget
check itself reads no table.

## Reserving startup tickets

[TK-DEC-755](design/root-block.md#tk-x64-q35-root-001) takes
the logical block size from the [confirmed session](kernel/arch/x86_64/board/q35-storage.t).
`reserve-startup` sets aside one inquiry, the estimated table reads
and an explicit allowance of at least four filesystem reads. The
[board cases](tools/device-tree/test_q35_storage.py) start at 55.
With a 128-slot limit and four filesystem reads, the first unused
supply ticket is 94 for 512-byte blocks and 66 for 4096-byte blocks.
Slot 129 needs an extra page on the smaller unit.

An interval short by one, too little workspace, an invalid slot
limit, fewer than four filesystem reads or loss of the queue
leaves the supply unchanged. Manual reservations have no declared
slot limit. The actual group count still needs checking after the
ext4 primary arrives. All ten storage cases passed both interpreters
and hosted x86-64 at `-O0` and `-O2` under 512 MiB. The board passed lint.

## Preserving the filesystem allowance

[TK-DEC-756](design/root-block.md#tk-x64-q35-root-001) passes
the [board's](kernel/arch/x86_64/board/q35-storage.t) saved
entry limit and table request directly to `selected-discovery`.
The [comparisons](tools/device-tree/test_q35_storage_scan.py)
use the same 19 tickets twice. Four slots leave 15 filesystem
reads. Five slots need a second page and leave 14. A five-slot
header can request entries only under the second limit.

The board also checks the returned cursor. Starting at ticket 56,
only the second budget can accept a cursor of 60. Both can accept
59 after a four-slot table. The deliberately altered cursor tests
the board independently of the GPT decoder. It does not establish
an actual fourth read. All seven scan cases and ten storage cases
passed both interpreters and hosted x86-64 at `-O0` and `-O2`
under 512 MiB. The board passed lint.

## Checking a table assignment during discovery

[TK-DEC-761](design/root-block.md#tk-gpt-discovery-001) checks
the whole assignment before the [GPT driver](kernel/drivers/gpt.t)
returns the next request. The [comparison](tools/device-tree/test_gpt_discovery.py)
uses five slots and tickets 61 through 64. The final request is
128 bytes at offset 2560 with 512 bytes available. It still requires
the original first ticket of 61. A wait keeps that request unchanged.

Varying generation, slot, entry limit, first ticket, exclusive end
or byte budget prevents that read. So do withdrawal of the selection,
failure, cancellation and completion. The selection, page, handoff,
invalid input and cancellation cases passed both interpreters and
hosted x86-64 at `-O0` and `-O2` under 512 MiB. Driver lint passed.

## Rechecking the queue during discovery

[TK-DEC-762](design/root-block.md#tk-x64-q35-root-001) connects
the [board](kernel/arch/x86_64/board/q35-storage.t) to the
[GPT request check](#checking-a-table-assignment-during-discovery).
The board receives the original scan and current storage observation.
It returns no assignment and a zero limit if readiness is lost or
the binding changes. The driver accepts neither as authority to read.

The [board cases](tools/device-tree/test_q35_storage_scan.py)
vary the queue budget, buffer identities, domain, features and
notification location. A manual reservation without an entry limit
also supplies no table. The [full table case](tools/device-tree/test_q35_storage_volume.py)
rechecks all 34 reads. A changed budget after the first page
withholds the next request. Losing readiness before the last page
leaves the reader without a frame, even on the previously valid port.

All seven board cases, the full table and the continuation to inode 2
passed both interpreters and hosted x86-64 at `-O0` and `-O2` under
512 MiB. Board lint passed. The owner still needs a reliable current
observation from the device and must handle changes after submission.

## Scanning 128 slots on one queue

[TK-DEC-758](design/root-block.md#tk-gpt-discovery-001) follows
the [board reservation](kernel/arch/x86_64/board/q35-storage.t)
from the synthetic PCI function through the complete primary table.
The [application](tools/device-tree/test_q35_storage_volume.py)
folds queue observations over the current GPT attempt and returned
port. The fixture supplies submission numbers and data. Topal
selects the reads and consumes each report with its port.

Ticket 55 identifies the disk. Tickets 56 and 57 read the protective
record and header. Entries 1 and 2 occupy the first page. Thirty
blank pages precede slot 128 on the last page. Submission 35 reads
sector 33 with ticket 89. Discovery releases partition one and
tickets `[90, 94)` only after that page. Substituting a blank
last page leaves the root entry intact but fails the checksum.

The initial fixture reused a PCI binding name. The compiler also
needed an explicit ticket module selection and rejected captures
of local function aliases. The final caller checks a further
reservation against the remaining supply, calls the qualified
functions directly and uses folds for the repeated pages. Both
interpreters and hosted x86-64 at `-O0` and `-O2` passed under
512 MiB. This checks invented sectors, without opening a disk.

## From the final GPT page to inode 2

[TK-DEC-759](design/root-block.md#tk-ext4-root-prepare-001) continues
the [128-slot comparison](#scanning-128-slots-on-one-queue) on the port
returned by submission 35. The [application](tools/device-tree/test_q35_storage_volume.py)
supplies bytes for one clean ext4 group. Topal chooses each read,
translates the partition offset and returns the port for the next one.

| Submission | Ticket | Disk sectors | Bytes consumed by ext4 |
| --- | --- | --- | --- |
| 36 | 90 | 6146–6147 | 1024-byte superblock |
| 37 | 91 | 6148 | 32-byte group descriptor |
| 38 | 92 | 6152 | 8-byte inode bitmap |
| 39 | 93 | 6160 | 256-byte root inode in the second half |

The grant ends at 94. The port is idle, no further request is pending
and the original selection releases inode 2. Losing board readiness
or changing the end to 95 withholds the result. Both interpreters and
hosted x86-64 at `-O0` and `-O2` passed under 512 MiB. This checks
synthetic metadata only. It stops before reading directory entries.

## Using ring fields from identity to inode 2

[TK-DEC-768](design/root-block.md#tk-x64-q35-root-001) exercises
all 39 submissions in the [volume comparison](tools/device-tree/test_q35_storage_volume.py)
with [used ring bytes](#checking-the-used-ring-bytes). The identity
reply uses the first entry. The port then passes through 34 GPT
reads and four ext4 reads. These selected offsets are in bytes
relative to their respective rings.

| Submission | Request | Descriptors | Available head offset | Used entry offset | Writable bytes |
| ---: | --- | ---: | ---: | ---: | ---: |
| 1 | Identity | 3 | 4 | 4 | 21 |
| 35 | Last GPT page | 3 | 72 | 276 | 513 |
| 36 | Superblock | 4 | 74 | 284 | 1025 |
| 39 | Inode 2 | 3 | 80 | 308 | 513 |

The superblock needs two 512-byte data descriptors and one status
byte. For the final read, supplying the correct index and inode
with the previous slot at offset 300 breaks the port. The filesystem
receives no directory and the owner retains submission 39, ticket 93
and sector 6160 for recovery. The successful path returns an idle
port and releases the root only for the original assignment.

The first root fixture imported two descriptor helpers under the same
name. Naming the ring helper separately resolved the setup error.
The [port](tools/device-tree/test_virtio_port.py) and
[reader](tools/device-tree/test_virtio_reader.py) suites each passed
all 23 cases. The reader status case checks two replies in separate
workspaces. Both volume cases and the [identity, acknowledgement
and binding controls](tools/device-tree/test_q35_storage.py) also
passed. All 51 cases used both interpreters and hosted x86-64 at
`-O0` and `-O2` under 512 MiB. The checks use invented ring fields
and sectors. Live buffer binding, ordering and I/O remain unverified.

## Checking the installation through inode 2

[TK-DEC-773](design/root-block.md#tk-x64-q35-root-001) obtains
the installation from the original assignment and a current board
observation. The [board comparison](tools/device-tree/test_q35_storage.py)
selects domain 9, table 31, available ring 32 and used ring 33.
Replacing any ring or the table withholds the installation. A
new assignment can select the replacement. Both a missing grant
and a failed readiness observation withhold the installation.

The [volume comparison](tools/device-tree/test_q35_storage_volume.py)
follows the same assignment through the 128-slot GPT scan.
At submission 36, header 104 names sector 6146. Two 512-byte
descriptors point into reply 105. The status occupies its final
byte at offset 1024. The proposed head store uses offset 74
on the available ring. Submission 39 selects header 110, reply
111, sector 6160, status offset 512 and head offset 80.
It refuses submission 36's buffers. A different segment budget
withholds the message, descriptor and available stores.

After giving the stale supply a distinct fixture name, all four
board cases, both volume cases, 28 port cases and 23 reader cases
passed. Each used the directory and file interpreters, hosted
x86-64 at `-O0` and `-O2` and artifact checks under the 512 MiB cap
with swap disabled. Lint passed for the driver and board.

The owner still has to recheck the installation at use, track
the live allocations, enforce the transfer order and retire the
receipt. The comparison makes no device transaction.

## Selecting the Q35 notification write

[TK-DEC-777](design/root-block.md#tk-x64-q35-root-001) takes a
[pending notification](#resolving-notification-after-publication)
from the port and selects the field recorded by the board. The
[identity comparison](tools/device-tree/test_q35_storage.py)
uses submission one, configuration generation 42 and domain 9.
After 24 construction steps and a zero flag word it expects a
two-byte write of queue index zero. The selected PCI function is
00:03.0. The field uses gateway position 132 and BAR 4 at
displacement 4092 within the 4096-byte region starting at 12288.
The receipt identifies the operation. It carries no register readback.

A matching report permits the owner to advance to the used entry,
return the buffer and select the disk for the table scan. Moving
the field before acknowledgement invalidates the report. The port
keeps submission one and identity ticket 55 for recovery.

The second comparison varies all six field components, the token,
function, domain and queue. A missing transaction never succeeds.
Both notification cases and four board regressions passed in both
interpreters and hosted x86-64 at `-O0` and `-O2` under 512 MiB.
Lint passed. The owner must use the pending request, serialize the
write and retain the actual provider result. No register was accessed.

## Matching the Q35 interrupt to a wait

[TK-DEC-782](design/root-block.md#tk-x64-q35-root-001) uses
`signal-request` only at the signal step of [ordered completion](#collecting-one-submission-in-order).
The [board](kernel/arch/x86_64/board/q35-storage.t) selects a
transaction through `storage-interrupt` and compares its receipt
through `storage-indications`. The latter retains both bits from
the [status byte](#selecting-the-interrupt-status-byte). Only
the queue indication alone allows immediate acknowledgement
through `queue-signal?`. Keep both bits for the owner when a
configuration recheck is needed.

The [comparisons](tools/device-tree/test_q35_storage.py) checked
an unchanged used index. The wait advanced from operation zero
to four. The earlier receipt could no longer match. Changing
any of the 25 transaction fields independently withheld both
indications. The board also rejected a shifted notification
field, another function, overlapping regions, a wrong read
width, enabled MSI-X, a nonzero queue and aliased buffers.

The first hosted build rejected a nested integer triple in an
optional request. That triple uses a specialized representation.
The source now includes the queue number with the header, reply
and operation number and checks queue zero explicitly.

All three new cases and 13 board regressions passed both
interpreters and hosted x86-64 at `-O0` and `-O2` under 512 MiB.
Lint passed. High-risk self-review covered the clear-on-read
boundary, the current installation, stale signals and mixed
indications. The tests used synthetic observations only.

## Checking an enabled queue

[TK-DEC-785](design/root-block.md#tk-virtio-config-001) derives
the [running read sequence](kernel/transport/virtio-config.t) from
the saved configuration. Status 11 still belongs to setup. For an
active queue the first and last status must be 15. The two generation
bytes must agree with the saved generation. The queue selector
precedes the queue fields, and the feature choices determine which
device words follow. Only a complete ordered match returns a
notification offset. The PCI owner must check its effective field.

The [comparisons](tools/device-tree/test_virtio_config.py) covered
capacity alone and every optional field, a short region, changes
at every position, missing, reordered and extra reads, and both
ends of the notification offset range. Both interpreters and hosted
x86-64 at `-O0` and `-O2` passed all 18 cases under 512 MiB.
The native compiler lacks direct equality for lists of four-field
records. The driver requires equal lengths and consumes a record
only when it matches the next expected row. One mismatch leaves
at least one row outstanding. These synthetic checks cannot establish
freshness or serialization on a real device.

## Matching a configuration receipt

[TK-DEC-787](design/root-block.md#tk-virtio-port-001) gives a
configuration recheck its own completion path. The
[driver](kernel/transport/virtio-block.t) exposes a request only
for that operation. After validating the configuration, return
the matching receipt with the current installation and original
work through `port-rechecked` or `reader-rechecked`. A configuration
receipt cannot acknowledge the preceding signal. A generic empty
completion, a changed operation number or a different saved queue
indication cannot release the used ring.

The [second-sector checks](tools/device-tree/test_virtio_reader.py)
use synthetic receipts. They confirm that a refused recheck keeps
the prefix private and leaves the original drain identity available.
The [inquiry checks](tools/device-tree/test_q35_storage.py) also
exercise the two different successors and loss of the installation.
Four ordered reader cases and five board interrupt cases passed
in both interpreters and hosted x86-64 at `-O0` and `-O2` under
512 MiB. These checks cover receipt matching, independently of
how a provider obtains fresh device observations.

## Keeping the queue indication through revalidation

[TK-DEC-783](design/root-block.md#tk-virtio-port-001) accepts both
indications from the [same Q35 status observation](#matching-the-q35-interrupt-to-a-wait).
Pass them together through `port-signalled` or `reader-signalled`.
The original aggregate confirmation remains available to an
owner that already established a queue signal with no outstanding
configuration obligation.

| Queue | Configuration | Next operation | After successful revalidation |
| --- | --- | --- | --- |
| Clear | Clear | Wait with a fresh operation number | No recheck |
| Set | Clear | Return used ring | No recheck |
| Clear | Set | Confirm configuration, no queue indication pending | Wait with a fresh operation number |
| Set | Set | Confirm configuration, queue indication pending | Return used ring |

The [Q35 inquiry](tools/device-tree/test_q35_storage.py) supplied
interrupt status three. The comparison now uses a
[running sample](#rechecking-the-running-q35-queue) and checks
the assignment again. Only then did the provider report return
of the used ring. After head zero and
length 21, the serial remained private until all ownership steps
and the final copy completed. The owner consumed the identity
and obtained the first partition scan at ticket 56. This needed
no second read of the interrupt byte.

A missing byte, a mismatched recheck, an expired installation
or a failed recheck broke the order. The [reader](tools/device-tree/test_virtio_reader.py)
applies the same rules to a second sector while holding the prefix.
The owner must still bound waits, repeat real configuration
observations with the required ordering, handle any change and
retain the installation until the outstanding order is drained.

## Stopping the Q35 inquiry after a change

[TK-DEC-791](design/root-block.md#tk-x64-q35-root-001) takes a
[rejected configuration sample](#rechecking-the-running-q35-queue)
through [ordered retirement](#retiring-an-ordered-submission). The
[board](kernel/arch/x86_64/board/q35-storage.t) selects one common
status byte at offset 20 on gateway 132, BAR 4, region start zero.
This is distinct from the read-to-clear interrupt byte and the
four-byte logical size at offset 20 in the device region.

The [inquiry](tools/device-tree/test_q35_storage.py) failed when
the segment count changed. The write of zero, a read of 15 and
a read of zero each required its own controller, field and request.
Reusing the first read during the second failed the pending step
and preserved the original drain identity. On the successful path
ticket 55 remained in the drain key until the final header release.
No serial was delivered. Loss of the original controller prevents
the owner from using the seed or a new installation for reset.

Ten distinct board cases passed in both interpreters and hosted
x86-64 at `-O0` and `-O2` under 512 MiB. Lint passed. These checks
use synthetic reports. They leave live signal masking, PCI reset,
DMA quiescence and actual storage release unverified.

## Rechecking the running Q35 queue

[TK-DEC-788](design/root-block.md#tk-x64-q35-root-001) replaces
the original test's startup replay with observations for the enabled
queue. The [board](kernel/arch/x86_64/board/q35-storage.t) selects
the reads for the current assignment and pending operation. For
the root fixture, seven common fields precede four device words
and two final common fields. Status 15 and generation 42 bracket
the sample. The [PCI decoder](kernel/transport/virtio-pci.t) checks
the gateway and region for each report before the configuration
check compares offsets, widths and values.

The [comparisons](tools/device-tree/test_q35_storage.py) changed
each part of a segment-count report in turn. Even a value of 254
from the wrong region failed. A change to 255 with the original
generation broke the pending inquiry and preserved ticket 55 in the
drain key. A changed notification offset failed when the effective
field moved. With a zero multiplier both offsets selected the same
field and the receipt remained valid.

Only the matching receipt can advance the pending operation. The
provider must still serialize access and produce fresh observations.
All 20 board cases and eight [scan cases](tools/device-tree/test_q35_storage_scan.py)
passed in both interpreters and hosted x86-64 at `-O0` and `-O2`
under 512 MiB. These checks use invented PCI reports and perform
no device I/O.

The board comparison now renders phase names as enum alternatives.
The first hosted inquiry build declined a function capture. The
caller passes the installation explicitly and names both qualified
driver operations. All 18 board cases, four port cases and five
reader cases passed both interpreters and hosted x86-64 at `-O0`
and `-O2` under 512 MiB. Lint passed. High-risk self-review covered
simultaneous indications, fresh wait numbers, release after a
recheck, failed confirmation and cancellation. The evidence is
synthetic. Live interrupt delivery and ownership remain open.

## Checking publication across the partition boundary

[TK-DEC-778](design/root-block.md#tk-x64-q35-root-001) exercises
the [Q35 notification field](#selecting-the-q35-notification-write)
and [incremental publication](#confirming-each-queue-operation)
in the [volume comparison](tools/device-tree/test_q35_storage_volume.py).
Submissions 2 through 34 retain their existing whole-publication
receipts. The other six use 148 individual acknowledgements.

| Submission | Ticket | Selection | Operations | Notification |
| ---: | ---: | --- | ---: | --- |
| 1 | 55 | Identity | 24 | Queue zero |
| 35 | 89 | Last GPT page | 24 | Queue zero |
| 36 | 90 | Superblock | 28 | Queue zero |
| 37 | 91 | Group descriptor | 24 | Suppressed |
| 38 | 92 | Inode bitmap | 24 | Suppressed |
| 39 | 93 | Inode 2 | 24 | Queue zero |

The final GPT page rejects the identity write receipt. On the
last inode read the same PCI field and queue value with the
superblock token cannot complete notification. The filesystem
receives no root and the drain key retains ticket 93 and sector
6160. Returning the previous used slot after a successful
notification independently produces the same recovery obligation.

Under 512 MiB with swap disabled, the table comparison passed
both interpreters and hosted x86-64 at `-O0` and `-O2`.
`Q35StorageVolume.test_root` passed both interpreters and the
`-O0` build, artifact and result checks. The runner reported
signal 15 for its direct child before a confirmed `-O2` build.
The cause and optimized result are unknown. Leave this interrupted
comparison aside. All data and provider receipts were synthetic.

All 34 [port](tools/device-tree/test_virtio_port.py), 25
[reader](tools/device-tree/test_virtio_reader.py) and 13
[board](tools/device-tree/test_q35_storage.py) regressions passed
in both interpreters and hosted x86-64 at both optimization levels
under the same limits. The reader status case checks two replies
in separate workspaces. High-risk self-review covered the order of
ownership transfers, crossed provider receipts, stale installations,
early completion and drain obligations.

## Checking DMA fields against buffer declarations

[TK-DEC-769](design/root-block.md#tk-virtio-port-001) adds layout
checks to the shared [systems model](../src/topal-semantics/src/systems.rs).
The [construction rules](../spec/systems-profile.md#topal-systems-dma-construct-001--cpu-owned-dma-construction)
apply to the full reference and each integer. Subtract the starting
offset from the declared size only after checking the offset.
This keeps the end comparison valid even for a count near the
largest representable integer.

The [layout tests](../src/topal-semantics/src/systems_model_tests_dma.rs)
cover all four integer widths, short and extended buffers, malformed
declarations, offsets, values, identities and domains. A reference at
8184 fits an 8192-byte table. At offset 512 of a 513-byte target
only one byte fits. The initial entropy profile still requires its
two page-sized buffers and exact sequence. Its [authority checks](../src/topal-semantics/src/systems_model_authority.rs)
also check the 32-byte payload span, stores and used-ring reads
against those declarations.

All 267 semantic library tests passed under the 1455 MiB cap
with swap disabled. Package formatting, the new test include and
the Rust file limit passed. Direct rustfmt checks of the authority
include reported the same differences as the previous revision.
This verifies the shared predicates and the existing profile.
The block driver still needs its own live provider.

### Fitting the last field in the used ring

The [Q35 split ring](knowledge/common/driver-frameworks.md#lk-driver-block-005--split-queue-storage)
ends with a two-byte field after a four-byte header and 256
eight-byte entries. The old declaration check required the entire
length to be a multiple of the alignment. It rejected the 2054-byte
buffer before it could check any field.

The [shared model](../src/topal-semantics/src/systems.rs) checks
the start alignment and usable length independently. A four-byte
field fits at 2048. Only two bytes remain at 2052. The byte at
2053 fits and 2054 is already outside. Even an eight-byte field
at offset 2040 lacks a guaranteed eight-byte alignment.

Both new tests reproduced the declaration rejection before the
change. With the correction all 269 semantic library tests passed.
The [initial provider](../spec/systems-profile.md#topal-systems-dma-buffer-001--bounded-cpu-owned-dma-buffers)
still requires the exact two entropy buffers. Shortening the
first request by one byte passes the layout check and fails the
profile check with `E-SYSTEMS-DMA-BUFFER`. This comparison creates
no allocation or device binding.

## From PCI selection to partition discovery

[TK-DEC-743](design/root-block.md#tk-x64-q35-root-001) connects
the [PCI selection](kernel/transport/virtio-pci.t) and
[active layout](kernel/transport/virtio-config.t) to the
[board inquiry](kernel/arch/x86_64/board/q35-root.t).
The inquiry takes its address from the selected function. An
otherwise consistent session and assignment for another lifetime
cannot replace that function. The assignment reserves tickets
55 through 73 and provides 1024 bytes for table preparation.

The [synthetic reply](tools/device-tree/test_virtio_pci_root.py)
returns the serial `topal-root` on ticket 55. After the transport
reclaims the response, the board offers the 12 GiB disk, partition
number one, tickets 56 through 73 and the same table workspace to
the scanner. A wrong serial, mismatched ticket, device failure or
unreclaimed response leaves the scanner without a disk.

Both cases passed. The stage 340 run covered all 19 new PCI cases and
three [existing session cases](tools/device-tree/test_virtio_session.py)
in both interpreters and hosted x86-64 at `-O0` and `-O2` under
512 MiB. The three changed Topal modules passed lint. These
checks stop before a partition read. Live discovery, queue
transactions and a boot from this root disk remain open.

## Reserving tickets on one device

[TK-DEC-631](design/root-block.md#tk-block-tickets-001) keeps an
exclusive interval with one device and generation. The [driver](kernel/drivers/block-tickets.t)
returns the next supply and an optional receipt. The [hosted check](tools/device-tree/README.md#check-block-ticket-reservations)
starts on device 7, generation 3, with [21, 30). Reserving [21, 25)
leaves [25, 30). The same request against that successor leaves it
unchanged and gives no receipt. Assigning zero tickets succeeds even
after the last five are assigned. A separate range split at 2⁶⁴
preserved the following ticket boundary exactly.

All twelve invalid proposals or supplies preserved the input with
no receipt. An initial fixture name conflicted with the numeric
`zero` operation. After renaming it both cases passed both interpreter
modes, hosted x86-64 builds, manifests and exact results at `-O0`
and `-O2` under 512 MiB without swap and 60 seconds per invocation.
Live serialization and device lifetime management remain with the
queue owner.

## Checking the primary before root preparation

[TK-DEC-720](design/root-block.md#tk-ext4-root-prepare-001)
uses the original delivery to distinguish a clean primary from an
unverified header, recovery work, unsupported features and inconsistent
internal inode declarations. The [synthetic cases](tools/device-tree/test_ext4_root_prepare.py)
seal each changed header independently. One negative control changes
the state after sealing. This must yield `UnverifiedSuperblock`, even
though those same state bits with a valid checksum yield `UncleanVolume`.

The clean cases include an internal journal, no journal, a declared
orphan file at the last inode and a minimal feature set. Requests for
replay, a nonzero high byte of the orphan list, and a pending orphan
file each stop the reader. A clean result permits only the next
metadata check. No real volume was classified or repaired.

All six condition comparisons and four existing checks for verification
order, layout and both seed sources passed the directory and single-file
interpreters and hosted x86-64 builds at `-O0` and `-O2` under 512 MiB.

## Preparing the root across all groups

[TK-DEC-721](design/root-block.md#tk-ext4-root-prepare-001)
starts with a partition and a grant. The [comparison](tools/device-tree/test_ext4_root_prepare.py)
uses a three-group filesystem with 1024-byte blocks and 32-byte
descriptors. The loader keeps all offsets relative to the partition.

| Ticket | Byte offset | Count | Record |
| ---: | ---: | ---: | --- |
| 11 | 1024 | 1024 | Primary including the recovery decision |
| 12 | 2048 | 32 | Descriptor zero |
| 13 | 4096 | 8 | Inode bitmap |
| 14 | 8448 | 256 | Directory inode 2 |
| 15 | 2080 | 32 | Descriptor one |
| 16 | 2112 | 32 | Descriptor two |

With an exclusive end of 16 the primary fits but the whole sequence
does not. Stop before ticket 12. With end 17, release the root only
after ticket 16. A separate one-group case needs just tickets 11–14.
The tests also change each partition field individually on release
and try a final descriptor with a valid checksum whose bitmap overlaps
the preceding group's inode table. Both checks protect the handoff
to the directory reader. A caller still needs a stable partition
and authority to read it.

The seven preparation cases and the existing root loader, group scan
and overlap regressions passed both interpreters and hosted x86-64 at
`-O0` and `-O2` under 512 MiB. The first hosted build of the refusal
case exposed unsupported equality on an optional six-field tuple.
The reader now handles absence first and compares the six fields
on a present source. No compiler change was needed.

## Checking the selection before each read

[TK-DEC-760](design/root-block.md#tk-ext4-root-prepare-001) adds
`selected-root-request` to the [reader](kernel/filesystems/ext4.t).
Pass the original preparation and the current board selection. Check
the partition and unchanged grant before returning a request. The
lower-level `root-preparation-request` still describes a saved state.

The [three-group case](tools/device-tree/test_ext4_root_prepare.py)
checks each of the six requests above. It changes the generation,
first ticket, exclusive end or byte budget and withdraws the selection
entirely at the root inode and at both additional descriptors. None
of these changes may expose the next request. Waiting preserves
ticket 16. Cancellation, failure and completion stop selection.

Descriptor zero is already counted when the scan starts. With
`count` accepted descriptors, the cursor must be `first + 3 + count`.
The entire group count must fit below the exclusive end. At release
`groups-ready?` additionally requires equality between the accepted
and advertised counts, preserving the previous completion test.

The [Q35 comparison](tools/device-tree/test_q35_storage_volume.py)
selects the partition again before each of the four reads on the
same queue. Loss of readiness after the primary and a resource change
before the inode each withhold the next read. An initial nested
parameter pattern failed lint. The final implementation separates
the completion check and passes lint. The five preparation cases
and this Q35 comparison passed both interpreters and hosted x86-64
at `-O0` and `-O2` under 512 MiB.

## Opening a name with the remaining root tickets

[TK-DEC-722](design/root-block.md#tk-ext4-root-prepare-001)
keeps the original exclusive end and capacity through the preceding
sequence. The [handoff cases](tools/device-tree/test_ext4_root_prepare.py)
select the first free ticket, 15 for one group and 17 for three.
Waiting before the final descriptor still leaves 17 next. A grant
ending at 17 suffices for preparation alone. An incomplete scan,
a changed transfer limit, an older root version or a changed slot
proposal permits no component request.

The longer case grants tickets 11 through 20. The directory uses
block 100 in group one. The name `hello` refers to inode 141 in
group two. The independent file decision covers that inode alone.

| Ticket | Byte offset | Count | Record |
| ---: | ---: | ---: | --- |
| 17 | 25600 | 1024 | Block bitmap for group one |
| 18 | 102400 | 1024 | Root directory data |
| 19 | 45056 | 8 | Inode bitmap for group two |
| 20 | 49152 | 256 | Inode 141 |

All four handoff cases passed both interpreter modes and hosted
x86-64 at `-O0` and `-O2` under 512 MiB. The opening decision retained
the original request only after the final inode and refused the root
grant in place of a file grant. This comparison ends at file identity.
Descriptor installation, reading file contents and executing an
application are separate steps.

## Loading the allocated root

[TK-DEC-539](design/root-block.md#tk-ext4-root-load-001) puts the
sequence from a pinned partition to inode 2 in the
[ext4 reader](kernel/filesystems/ext4.t). The owner grants tickets
`[11, 15)` and 1024 bytes of reusable result space. For this
[invented volume](tools/device-tree/test_ext4_root_load.py), the
fixture releases a record only if the partition, ticket, offset,
length and result capacity all match.

| Ticket | Byte offset in partition | Bytes | Required observation |
| ---: | ---: | ---: | --- |
| 11 | 1024 | 1024 | Primary metadata checksum and supported geometry |
| 12 | 4096 | 64 | Group zero descriptor, checksum and usable inode table |
| 13 | 12288 | 8 | Valid inode bitmap with the second bit set |
| 14 | 33024 | 256 | Inode 2 with its checksum and directory mode |

After each of the first three records, a waiting report preserved
the exact next request. No root was available. The final inode
gave a directory of 4096 bytes with mode `0755` and two links.
Changing only the device generation or only the transfer limit
withheld that entry. A complete load retains the allocation evidence
needed for the [next block mapping](#mapping-root-data).

The compiler rejected an initial fixture binding named `root` and
two combinations of list element and operation in the report tests.
The fixture now uses `loaded` and applies each pair of reports directly.
An expanded caller with repeated load transitions ended with code 241
after both interpreters and before a confirmed build. The cause remains
unknown. The revised caller folds the fixed records through the same
transition and checks each prefix in its own workspace.

All six [hosted tests](tools/device-tree/README.md#check-the-ext4-root-metadata-sequence)
passed in both interpreter modes and on compiled x86-64 at `-O0`
and `-O2` under 512 MiB with swap disabled. The 17 comparisons
include a primary without metadata checksums and a bad checksum
at each of the four stages. A verified bitmap with a clear bit and
a valid regular file inode both withheld the directory. A later
valid header could not restart a failed or cancelled load.

The Q35 case uses a partition beginning at sector 2048. The
[grouped reader](#from-disk-identity-to-ext4-in-one-application)
withheld the first half of the checked primary at sector 2050.
After sector 2051 it supplied one delivery. The loader verified
the primary and the same queue prepared ticket 12 for sector 2056.
The [earlier six-command comparison](#from-disk-identity-to-ext4-in-one-application)
uses a different partition and a primary without metadata checksums.
It passed again with the updated module, as did the original board
cases with allocated and unallocated inode 2.

High-risk self-review covered the four-ticket boundary, exact
delivery identity, validation order, allocation, directory type
and terminal states. The full loader comparison used direct
synthetic deliveries.

## Following one queue to inode 2

The [Q35 comparison](tools/device-tree/test_ext4_root_load.py)
starts with the loader's first selection. After the primary,
each [ext4 decoder](kernel/filesystems/ext4.t) selects the next
record using its checked predecessor. The [provider](tools/device-tree/test_virtio_message.py)
supplies the submission number and invented bytes. Only the
[reader](design/root-block.md#tk-virtio-reader-001) selects the
sector. Each completed read returns its port to the same owner.

| Submission | Ticket | Sector | Bytes taken from that sector |
| ---: | ---: | ---: | --- |
| 1 | 11 | 2050 | First 512 bytes of the primary, withheld |
| 2 | 11 | 2051 | Last 512 bytes, completing the primary |
| 3 | 12 | 2056 | First 64 bytes for descriptor zero |
| 4 | 13 | 2072 | First eight bytes for the inode bitmap |
| 5 | 14 | 2112 | Last 256 bytes for inode 2 |

Clearing only bit 1 in the inode bitmap and recomputing its
checksum and the descriptor checksum still produced a verified
map. Inode 2 was free. The port was idle after submission 4,
and no fifth frame was available.

The first expectation for the next request was wrong. The
[iterator](design/root-block.md#tk-ext4-iteration-001) declines a
one-block directory on a volume with directory indexing enabled.
This inode has no index flag, so an [exact name search](design/root-block.md#tk-ext4-search-001)
for `bin` can proceed. It refused ticket 14 and requested the 4096-byte
block bitmap at relative offset 8192 with ticket 15. The comparison
ends before any bitmap bytes or directory entries arrive.

An application that also passed each report through the aggregate
loader agreed in both interpreter modes. The bounded comparison
ended with code 241 before a confirmed compiler build. The cause
remains unknown. The revised queue comparison decodes each record
once. The [three board cases](tools/device-tree/README.md#check-the-ext4-root-metadata-sequence)
passed both interpreter modes and compiled x86-64 at `-O0` and
`-O2` under 512 MiB with swap disabled.

### Feeding queue reports to the loader

The [loader comparison](tools/device-tree/test_ext4_root_load.py)
fixes the last three selections to the values checked by the
individual decoders above. The loader selects the primary. It
consumes all five reader reports in order, including the first
wait. Each complete record reaches the decoder only once. The
final delivery contains the upper half of sector 2112. The test
compares all 256 bytes with the original inode.

With ticket 14 the loader reported `RootReady` and supplied the
same directory as the direct records. With only the last ticket
changed to 15 the transport still delivered every byte and returned
an idle port. The loader reported `MetadataUnavailable`, with no
root or further request. Both [hosted cases](tools/device-tree/README.md#check-the-ext4-root-metadata-sequence)
passed both interpreter modes and compiled x86-64 at `-O0` and
`-O2` under the same 512 MiB limit with swap disabled.

### Selecting every read on one queue

[TK-DEC-540](design/root-block.md#tk-ext4-root-load-001) keeps the
pending partition and request with the checked predecessor. One
[hosted caller](tools/device-tree/README.md#check-the-ext4-root-metadata-sequence)
now asks the loader for each selection. It uses that same selection
to start the read, obtain the report and recover the port. The loader
checks the delivery against the retained request before calling the
corresponding decoder. The decoder still verifies the record and
its relationship to earlier metadata.

The primary took two submissions and withheld the first sector. The
descriptor came from sector 2056. Moving the inode bitmap and table in
the descriptor changed both subsequent requests without changing the
caller. All offsets below are relative to the partition. Sector numbers
include its 2048-sector starting offset.

| Layout | Bitmap offset | Bitmap sector | Inode 2 offset | Inode sector | Result |
| --- | ---: | ---: | ---: | ---: | --- |
| Original | 12288 | 2072 | 33024 | 2112 | Directory ready |
| Relocated | 20480 | 2088 | 65792 | 2176 | Same directory |
| Free inode 2 | 12288 | 2072 | No request | No frame | Metadata unavailable |

With the allocation bit cleared and checksums recomputed, the port
was idle after four submissions. The loader exposed no directory.
The [13 tests](tools/device-tree/test_ext4_root_load.py) made 24
comparisons. Both interpreter modes and both x86-64 profiles agreed
under the 512 MiB limit with swap disabled. Each compiled run checked
the source, dependency and executable digests first. Live storage,
journal handling and mount eligibility remain open.

### Compiling the repeated calls

The [hosted emitter](../src/topal-compiler/src/codegen/hosted_definitions.rs)
can use one private LLVM definition for repeated, identical checked
instances of a source-library declaration. It keeps every application,
argument and call in order. It compares copies of the checked functions,
ignoring their generated symbol and resolving calls to helpers already
proved identical. The checked source, types, bindings, spans and evidence
remain intact. Freestanding emission does not install these aliases.

Five focused compiler tests passed, including [three cases](../src/topal-compiler/src/codegen/hosted_definitions_tests.rs)
for call arguments, different identities and changed helper bodies.
High-risk self-review covered the direct private calls and unoptimized
behavior required by `TOPAL-COMPILER-LIBRARY-SOURCE-001` and
`TOPAL-COMPILER-O0-001`, pending request identity, checksums and
allocation before a slot read.

An earlier compiler test build exited with code 241. A joint build
also replaced the [interpreter build](step-4-device-tree.md#hosted-verification)
with an unoptimized one and the directory case overflowed its stack.
With the documented interpreter restored, an earlier hosted build
timed out and another run exited with code 241 after the file result.
Neither exit code establishes its cause. The passing comparisons used
the original per-command deadlines and separate tool builds.

## From disk identity to ext4 in one application

[TK-DEC-538](design/root-block.md#tk-virtio-reader-001) lets the
[reader](kernel/transport/virtio-block.t) accept all three observations
for one prepared transfer together. Each keeps its own submission
identity. The port checks publication, the used entry and the returned
buffer in that order. Only the last transition can produce a reply.
The [comparisons](tools/device-tree/test_virtio_reader.py) confirm
that a stale identity at each stage leaves the reader waiting at that
stage. Partly completed transfers still accept individual events.
An impossible publication, a short used count or a short buffer
retains the broken port. A late return cannot undo cancellation.

The [combined comparison](tools/device-tree/test_virtio_root.py)
uses a single queue and the new [discovery scheduler](#scheduling-partition-discovery).
The provider supplies invented receipts and bytes. It never specifies
the sector or reader ticket in a reply.

| Submission | Reader ticket | Command and result |
| ---: | ---: | --- |
| 1 | 55 | Identify the bound Q35 root disk |
| 2 | 61 | Sector 0 passes the protective record checks |
| 3 | 62 | Sector 1 describes four GPT slots |
| 4 | 63 | Sector 2 selects slot one at sector 6144 after checksum verification |
| 5 | 11 | Sector 6146 supplies half the primary record, with no geometry available |
| 6 | 11 | Sector 6147 completes the record, then the owner receives an idle port |

The observed geometry contains 512 blocks of 4096 bytes on the
selected 2 MiB partition. Both interpreter modes and compiled x86-64
at `-O0` and `-O2` produced the same answers under the 512 MiB cap
with swap disabled. The runner verified source and executable digests.
All five grouped transfer cases passed under the same conditions,
as did the two separate-event comparisons for discovery and ext4.

The first grouped version inspected the reader after every port
transition. Like the earlier ungrouped application, it passed both
interpreters and ended with code 241 before a confirmed build.
The revised reader inspects the final port once. Neither result
establishes why those earlier runs stopped.

High-risk self-review checked the equivalence of the two paths.
Only a prepared command accepts a group. Each port transition checks
its input phase and submission. A broken port ignores later events,
and no intermediate step can start a second command. The [checks](tools/device-tree/README.md#check-observations-for-one-transfer)
establish the source decisions on invented values. Actual device
ownership, ordered access to buffers, mounting and boot remain open.

## Assigning the Q35 identity and table reads

[TK-DEC-724](design/root-block.md#tk-x64-q35-root-001) starts from
one reserved prefix on device 7, generation 3. The [board](kernel/arch/x86_64/board/q35-root.t)
checks the exact driver receipt for `[55, 74)` from supply `[55, 90)`.
The supply advances to 74 immediately. On the [synthetic queue](tools/device-tree/test_q35_root_plan.py),
the [transport](kernel/transport/virtio-block.t) selects identity with
ticket 55 and keeps the five session fields with the reclaimed serial.
Only the matching board observation offers slot one and `[56, 74)`
with 1024 bytes of space to the table reader.

The tests change each receipt field and each session field individually.
They also check an off-by-one ticket shortage, the seed slot, a stale
identity ticket, a different serial and reuse of a reply across different
transfer limits. Missing selection preserves an idle port. An identity
request cannot replace an already posted command.

The three assignment cases and five existing queue and board
regressions passed both interpreters and hosted x86-64 at `-O0`
and `-O2` under 512 MiB. The hosted caller selects the block
range dependency explicitly. Without that reference the first
compiler run stopped at the partition validator.

## Reusing the prepared root for separate opens

[TK-DEC-728](design/root-block.md#tk-ext4-root-session-001) keeps
the verified root in a [session](kernel/filesystems/ext4.t).
The [comparisons](tools/device-tree/test_ext4_root_session.py)
start with mount 7, three groups and tickets 11 through 24. After
the six metadata reads the owner has `[17, 25)` and 1024 bytes of
space. Changing any partition field, changing the mount, or presenting
an incomplete scan withholds that interval.

The first request takes `[17, 21)`. Cancelling it and supplying a
late failure leaves the reader cancelled. The next request cannot
use the first interval again. With a new proposal and permission it
reads the same bitmap at partition offset 25600 using ticket 21.
The second read fails and the successor has no tickets left.
In contrast, an invalid permission, stale source, wrong mount, skipped
ticket, reversed interval or excessive end selects no read and
leaves the owner's interval unchanged.

All four session comparisons passed the directory and single-file
interpreters and hosted x86-64 at `-O0` and `-O2` under 512 MiB.
These are synthetic read decisions. Live serialization, device
stability and publication of descriptors still require evidence.

## Renewing the root ticket range

[TK-DEC-729](design/root-block.md#tk-ext4-root-session-001)
uses the [block allocator](kernel/drivers/block-tickets.t) to
replace a short tail. The [comparison](tools/device-tree/test_ext4_root_session.py)
starts with four tickets left, `[21, 25)`. A request for four
keeps that range. For five, the driver has already advanced to
29 on device 7, generation 3. It assigns `[29, 34)` and keeps
`[34, 40)`. The lookup on the retained directory now starts at
29 with the original 1024-byte capacity. Neither reusing 21 nor
returning the same receipt to the exhausted session works.
Reserving the remaining six tickets advances both exclusive ends
to 40.

The boundary cases include an earlier supply, an insufficient
range, a nonpositive count and a reservation spanning 2⁶⁴.
Changing any one receipt field, changing the partition generation
or returning no receipt preserves the old grant. A driver that
already assigned the prefix still keeps its successor.

All three renewal comparisons passed both interpreter modes and
hosted x86-64 at `-O0` and `-O2` under 512 MiB. The driver and
filesystem ran in the same application on invented supplies.

## Sharing the root between stat and open

[TK-DEC-730](design/root-block.md#tk-ext4-root-session-001)
assigns a [stat search](kernel/filesystems/ext4.t) and an open
separate prefixes of one interval. The [comparisons](tools/device-tree/test_ext4_root_session.py)
use the same three groups and file as the [single lookup](#opening-a-name-with-the-remaining-root-tickets).
The metadata request for `hello` uses tickets 17–20. Only its
completed file grant can supply the attributes of inode 141.
The open requires a fresh directory decision and tickets 21–24.
It can bind description 1 only with the separate file grant.
Neither operation accepts the other's result for the same inode.

A shorter interval ending at 19 covers the directory but leaves
no ticket for the member bitmap. That search supplies no metadata.
The next open takes ticket 19. A reply for the same directory
bitmap on ticket 17 fails. Changing the follow choice, mount or
generation at admission also prevents a stat read.

The admission and short-prefix cases passed both interpreter
modes and hosted x86-64 at `-O0` and `-O2` under 512 MiB.
For `Ext4RootSession.test_stat_then_open` the last confirmed stage
was the successful single-file interpreter result following the
directory result. The bounded runner reported `direct child terminated
by signal 15` before confirming the first compiled build. The cause
is unknown. Both compiled comparisons remain open. Leave this
combined workload paused. The earlier preparation assignment and
single-open cases passed all four modes with the shared fixture.

## Reading the file with the remaining lookup tickets

[TK-DEC-731](design/root-block.md#tk-ext4-root-session-001)
keeps the [completed opening](kernel/filesystems/ext4.t) and
its remaining tickets in one value. The [first read cases](tools/device-tree/test_ext4_root_session.py)
use a single directory lookup and a provider request for description
1, offset 1 and length 3. The mounted owner assigns `[17, 23)` and
keeps `[23, 25)`. The lookup uses 17–20. The separate file grant
covers inode 141, a five-byte regular file. A grant for inode 2 or
a request for description 2 cannot start its read.

| Ticket | Partition byte offset | Bytes | Selection |
| ---: | ---: | ---: | --- |
| 21 | 44032 | 1024 | Group two block bitmap at block 43 |
| 22 | 153600 | 1024 | File block 150 |

With an exclusive end of 22, the bitmap fits but the data block
does not. Ticket 22 belongs to the mount's successor. With an end
of 23 the expected slice of `abcde` is `bcd`. The extra text after
the file in the invented block must stay private. Collection
requires the matching description and range.

The first grant comparison passed both interpreters but stopped
at `tree-begin` in the first hosted build. The member loader covers
both direct and external extent maps. The comparison now includes
the [tree module](kernel/filesystems/ext4-tree.t) explicitly and
checks its refusal of an incomplete tree independently.

With that dependency, all three cases passed the directory and
single-file interpreters and hosted x86-64 at `-O0` and `-O2`
under 512 MiB. The offer contained only `bcd`. A receipt for
description 2 failed and the matching receipt completed the
window. These cases use a synthetic provider request and receipt.
Live descriptor installation, application copy and media access
remain unverified.

## Reading through the installed slot

[TK-DEC-735](design/root-block.md#tk-ext4-root-session-001) uses the
[slot table](kernel/vfs/descriptors.t) after four inherited descriptors.
The [synthetic opening](tools/device-tree/test_ext4_root_session.py)
passes the table's proposal for description 5 into the lookup of
`hello`. The [file grant](kernel/filesystems/ext4.t) for inode 141
and confirmed reference `(5, 1)` install the file in the
[collection](step-4-source-descriptors.md#keeping-several-range-descriptions).

The [x86-64 adapter](kernel/arch/x86_64/vfs/descriptor-arguments.t)
selects slot 4 for a sequential three-byte read. This supplies the
provider with description 5, the file version and the interval
`[0, 3)`. The same two tickets as above supply allocation and data.
The file reader checks the collection receipt and the VFS checks
the reader's reply. Only then does the transfer expose `abc`.

A synthetic copy receipt for `abc` returns 3 and the next request
selects the final two bytes at offset 3. A receipt for `abd`
withholds the result and leaves the next request at offset 0.
Both outcomes and the earlier `bcd` regression passed both
interpreters and hosted x86-64 at `-O0` and `-O2` under 512 MiB.
This checks the next interval only. Renewing the reader, live I/O,
application copy and native execution remain open.

## Counting tickets for the next descriptor read

[TK-DEC-736](design/root-block.md#tk-ext4-file-renew-001) takes a new
provider request and the [map](kernel/filesystems/ext4.t) retained for
that description. The [comparisons](tools/device-tree/test_ext4_file_grant.py)
use initialized data at block 30. Even a single byte needs two tickets.
A read spanning the last byte of block 30 and the first byte of
block 31 needs four. Crossing into unwritten storage from block 31
needs two. An unwritten or absent block alone needs none.

The first comparison exposed a mix-up between two six-field values.
The inode summary describes the file. The local or scanned block map
supplies the partition. The check now compares all six partition
fields after unwrapping the optional observation, since the hosted
compiler cannot compare those optional tuples directly.

All three cases passed both interpreters and hosted x86-64 at
`-O0` and `-O2` under 512 MiB. A changed description, inode
generation, transfer limit or device generation withheld the count.
These cases observe local maps without drawing new tickets.

## Renewing an open file's tickets

[TK-DEC-737](design/root-block.md#tk-ext4-file-renew-001) keeps
the [next request](#counting-tickets-for-the-next-descriptor-read)
with the pinned map until the [driver](kernel/drivers/block-tickets.t)
returns its answer. The first grant `[18, 19)` is one ticket short.
The [reader](kernel/filesystems/ext4.t) asks for `[21, 23)` on
device 7, generation 3. The supply now starts at ticket 23. Reading
the bitmap on 21 and block 30 on 22 yields `cde`. The final
collection retains an empty grant starting at 23. Another read can
ask for `[23, 25)` but cannot start at 22.

An unspent pair `[18, 20)` can instead serve the whole window.
It requires no driver receipt. The original lookup spent ticket
11, so a reservation of `[10, 12)` must fail even though its
first ticket is clear. A stale supply, overlapping tail, short
interval, changed device or mismatched receipt cannot start the read.

The [reservation, refusal and sparse cases](tools/device-tree/test_ext4_file_grant.py)
passed both interpreters and hosted x86-64 at `-O0` and `-O2`
under 512 MiB. A one-byte hole returned a zero byte with no
reservation, storage request, block capacity or unused ticket.
The tests use synthetic device supplies and block contents.

## Following the same descriptor to EOF

[TK-DEC-738](design/root-block.md#tk-ext4-file-renew-001) continues
the [slot 4 read](#reading-through-the-installed-slot). After the
confirmed copy of `abc`, the [comparison](tools/device-tree/test_ext4_root_session.py)
selects the same description from the updated collection. Its next
three-byte request has only two bytes left in the file. The
[retained map](kernel/filesystems/ext4.t) comes from the first
collection. There is no second pathname lookup.

| Tickets | Owner and use |
| --- | --- |
| 17–20 | Directory search and target inode |
| 21–22 | First bitmap and data reads |
| 23–24 | Unspent mount tickets reserved for a later lookup |
| 25–26 | Fresh bitmap and data reads for the suffix |
| 27–29 | Remaining device supply |

The second read must return `de` and advance to offset 5. At EOF
the same descriptor must return zero with no storage or copy request.

The directory and single-file interpreters passed this comparison
under 512 MiB. The [bounded runner](../scripts/run_bounded.py)
reported `direct child terminated by signal 15` before the
[first hosted build confirmation](tools/device-tree/test_compiled_policy.py).
The cause and both hosted results are unknown. Leave this combined
case paused. The separate reservation and first-read results do
not verify this sequence in compiled code.

## Looking up a file on the original queue

[TK-DEC-727](design/root-block.md#tk-ext4-root-prepare-001)
continues the [directory sequence](#from-q35-identity-to-the-prepared-directory).
The [owner](tools/device-tree/test_q35_root_load.py) supplies
the current board selection, an exact request for `hello` and
permission to search from the version of inode 2 on that partition.
The [open path](kernel/filesystems/ext4.t) retains the remaining
part of the assignment. In the [selection checks](tools/device-tree/test_ext4_root_prepare.py),
changing the exclusive end alone invalidates the search. A changed
slot proposal or incomplete preparation likewise selects no read.

| Queue submissions | Ticket | Disk sectors | Data |
| --- | ---: | --- | --- |
| 12 and 13 | 65 | 6194–6195 | Group one block bitmap |
| 14 and 15 | 66 | 6344–6345 | Directory data at block 100 |
| 16 | 67 | 6232 | Group two inode bitmap |
| 17 | 68 | 6240 | Inode 141 |

Each split request uses one ticket across both sectors. The final
inode must supply the verified file identity before a separate file
decision can bind it. File contents, descriptor publication and live
media access require further evidence.

The selection case and four existing open comparisons passed both
interpreters and hosted x86-64 at `-O0` and `-O2` under 512 MiB.
For the combined `Q35RootLoad.test_file` case, the directory and
single-file interpreters confirmed all six additional frames, the
retained request, refusal of the directory grant for the file, the
accepted file identity and an idle final port. The last confirmed
stage was the single-file interpreter result. The bounded runner
reported `direct child terminated by signal 15` before confirmation
of the first compiled build. The cause is unknown. Both compiled
comparisons remain open. Leave this workload paused.

## From Q35 identity to the prepared directory

[TK-DEC-726](design/root-block.md#tk-ext4-root-prepare-001)
continues the [same queue](tools/device-tree/test_q35_root_load.py)
after identity on ticket 55 and GPT on tickets 56–58.
The [reader](kernel/filesystems/ext4.t) accepts the primary only
after both sectors. A valid checksum with recovery requested must
stop at submission 6 with an idle port and no descriptor selection.

| Queue submission | Logical ticket | Sector | Requested bytes within partition |
| ---: | ---: | ---: | --- |
| 5 and 6 | 59 | 6146 and 6147 | 1024 at 1024 |
| 7 | 60 | 6148 | 32 at 2048 |
| 8 | 61 | 6152 | 8 at 4096 |
| 9 | 62 | 6160 | 256 at 8448 |
| 10 | 63 | 6148 | 32 at 2080 |
| 11 | 64 | 6148 | 32 at 2112 |

The three descriptor reads use identical sector contents. The
reader must select different slices and check each group's checksum.
Inode 2 alone cannot release the scan. The [assignment cases](tools/device-tree/test_ext4_root_prepare.py)
also change only the first ticket, end, result capacity or transfer
limit at release. The original owner must still keep the disk stable,
retire prior states and prevent concurrent use.

The assignment, recovery and complete directory comparisons passed
both interpreter modes and hosted x86-64 at `-O0` and `-O2` under
512 MiB. The final queue state was idle. An updated generation
withheld the result. The original selection returned the expected
1024-byte root directory with mode `0755` and two links. All sectors
and queue observations were invented.

## From one reservation to the first ext4 request

[TK-DEC-725](design/root-block.md#tk-x64-q35-root-001) keeps one
[Q35 plan](kernel/arch/x86_64/board/q35-root.t) while the same
queue supplies identity and the partition table. The [caller](tools/device-tree/test_q35_root_load.py)
supplies invented sectors and separate queue receipts. It never
sets the ext4 ticket or partition offset. The table puts slot one
at sector 6144, so the first half of the 1024-byte primary starts at
sector 6146. The earlier discovery comparisons used a separate grant
for that request.

| Table | Assigned tickets | First unused after GPT | Result |
| --- | --- | ---: | --- |
| Four entries | `[55, 74)` | 59 | Primary on ticket 59 |
| Five entries | `[55, 74)` | 60 | Primary on ticket 60 |
| Five entries, damaged final page | `[55, 74)` | Withheld | Idle port, no filesystem request |
| Five entries | `[55, 63)` | 60 | Three tickets left, no filesystem request |

The [board cases](tools/device-tree/test_q35_root_plan.py) check
the current session again at publication. They reject changed budget
fields, a cursor before the minimum table end or beyond the grant,
a crossed slot or lifetime and an extent past the end of the disk.
The [filesystem](kernel/filesystems/ext4.t) accepts the region,
next ticket, end and capacity as one optional value. The original
nested three-integer grant passed the interpreters but the compiler
could not return that shape. Keeping its three fields beside the
region preserves the same all-or-nothing selection.
All four board cases and four queue handoff cases passed both
interpreters and hosted x86-64 at `-O0` and `-O2` under 512 MiB.

## Returning the remaining tickets with a partition

[TK-DEC-723](design/root-block.md#tk-gpt-discovery-001) keeps the
assignment with the completed [scan](kernel/drivers/gpt.t).
The [five-entry case](tools/device-tree/test_gpt_discovery.py)
uses tickets 61 and 62 for the protective record and primary header,
63 for four entries, and 64 for the last 128 bytes. It returns slot
one with `[65, 77)` and the original 2048-byte capacity. Waiting on
the last page or repeating a completion leaves the same cursor.
Changing only the disk transfer limit or the requested slot hides
both the location and the remaining tickets.

Exactly enough tickets leave an empty interval at 65 for 512-byte
blocks and at 64 for 4096-byte blocks. A damaged final page returns
no assignment. All nine discovery tests passed both interpreters
and hosted x86-64 at `-O0` and `-O2` under 512 MiB. The caller still
owns exclusive use of the interval and the pinned device lifetime.

## Scheduling partition discovery

[TK-DEC-534 to 537](design/root-block.md#tk-gpt-discovery-001)
move ticket selection and the decision to continue a primary scan
into the [GPT reader](kernel/drivers/gpt.t). The owner pins a disk
view, supplies one slot and grants an exclusive ticket interval.
The [comparisons](tools/device-tree/test_gpt_discovery.py) use five
128-byte entries starting at logical block four. After the protective
record and header, the first available ticket is 63.

| Logical bytes | Ticket interval | Entry requests in bytes | Outcome |
| ---: | --- | --- | --- |
| 512 | `[61, 64)` | None | One ticket left for two pages |
| 512 | `[61, 65)` | 512 at 2048, 128 at 2560 | Slot one at sector 1024 |
| 4096 | `[61, 64)` | 640 at 16384 | Slot one at sector 8192 |

The [transport](kernel/transport/virtio-block.t) reports progress
against the complete original request. A [second view](tools/device-tree/test_virtio_reader.py)
of the same five physical bytes received neither the result nor
the port. A changed budget also failed. A matching owner received
an idle port after a complete device error, a draining port after
cancellation and a broken port after a short return.

The interpreter rejected an initial parameter that named a tuple
containing the scan type. Destructuring the tuple preserved the
same state within the supported subset. The [128-slot board
case](tools/device-tree/test_gpt_root.py) with 4096-byte blocks
passed the directory interpreter and timed out in the file
interpreter after 60 seconds. The reader now counts complete pages
of zero entries without decoding each empty slot. The original
inputs then passed both interpreters and both compiler profiles
at the same limits. This does not identify the cause of the timeout.

With the first page empty, the next entry still occupied slot five.
Supplying the checksum of that entry alone invalidated the table.
The [board and queue case](tools/device-tree/test_virtio_root.py)
identified the bound disk, issued tickets 61 to 63 for sectors 0
to 2 and selected a 4096-sector partition starting at sector 6144.
The first request for 1024 bytes at relative offset 1024 started
at sector 6146. The synthetic owner supplied publication receipts,
used entries and buffers for each scheduled read.

An initial application combined the new scheduler and the complete
ext4 geometry check. Both interpreter modes passed, then the run
ended with code 241 before a confirmed compiler build. The cause
remains unknown. The board comparison now ends at the first
filesystem request. The [separate comparison](#completing-a-logical-read)
uses the same partition and checks both transfers and the geometry
with explicit GPT tickets. The [later grouped case](#from-disk-identity-to-ext4-in-one-application)
covers the new scheduler and decoding in one compiled run.

For TK-DEC-534 through 537, 35 hosted tests passed in both
interpreter modes and on compiled x86-64 at `-O0` and `-O2` under
the 512 MiB limit with swap disabled. This covers eight discovery,
six scan, three GPT board, thirteen logical reader and five virtio
board cases. A lost test session left four scan results unconfirmed.
All four passed in fresh workspaces. Each executable and its source
dependencies were checked against the compiler manifest.

High-risk self-review covered the exclusive ticket end, slot
numbering, disk lifetime, final checksum, withheld partial results,
cancellation and drain. The [checks](tools/device-tree/README.md#check-partition-discovery)
assume one serialized owner. Live ownership, queue I/O, mounting
and boot still need independent evidence.

## Returning only the selected bytes of a Q35 file

[TK-DEC-844](design/root-block.md#tk-x64-q35-root-001) sends a
checked terminal reply to the [mounted read](kernel/filesystems/ext4.t).
The [startup transition](kernel/arch/x86_64/startup/root.t)
returns that read and the [consumed handoff](#keeping-the-port-after-consuming-the-reply).
Only the read supplies bytes to the VFS. The handoff supplies
the actual port without the block or a second usable reply.

An unaccepted handoff needs a separate assignment check.
While the VFS has an offer, even a wait report would be an
unexpected storage event and would discard the offer.
`root-read-recheck` keeps the read on a current assignment and
cancels active work if the mount or assignment has changed.
It cannot take a report or confirm the VFS copy.

The [file comparison](tools/device-tree/test_q35_mount_renewal.py)
supplies the directory records and allocation map as data.
Ticket 68 requests 1024 bytes from volume offset 30720. After
the queue signal and ordered return, the five-byte file offers
only `ell` from offset 1 of a block beginning with `helloEXTRA`.
The port is idle and the consumed handoff delivers nothing.
Repeating the reply preserves the offer and releases no port.
Presenting it to the earlier bitmap leaves ticket 67 pending.
An I/O error ends the read with an idle port. Changing the queue
during a read or the mount during an offer cancels the work.

High-risk self-review covered the read and offer lifetimes,
window bounds, queue ownership and withheld reports. Startup
and filesystem lint and two mock checks of indexed inputs passed.
Inlining the shared fixtures reproduced the prior indexed access,
indexed release and lookup release callers and expected results.
Both interpreters passed. Leave
`Q35MountRenewal.test_file_completion` paused. The bounded
runner reported signal 15 for its direct child before confirming
the first hosted build. The cause and both compiled answers
are unknown. No device I/O or VFS publication was exercised.

## Returning a Q35 bitmap to the pending lookup

[TK-DEC-842](design/root-block.md#tk-x64-q35-root-001) connects
[startup](kernel/arch/x86_64/startup/root.t) to the
[issued lookup](kernel/filesystems/ext4.t). Pass `complete-lookup`
the held reply and the current operation with its board observation
and mount. Retain the new issue even when there is no port. Take
the port only from the returned handoff. The owner must discard
old states and retain responsibility for any unreleased reader.

The [synthetic comparison](tools/device-tree/test_q35_mount_renewal.py)
starts on the original grant with a two-sector allocation bitmap.
The first fixture supplied the index before returning control of
the used ring. The resulting broken port now has its own check.
After a queue signal and the control return, the successful copy
advances ticket 63 at byte 3072 to ticket 64 at byte 25600 and
returns an idle port. A repeat of the bitmap on the next request
leaves the directory pending and releases no port. A device error
ends the read with an idle port. The malformed order ends it with
a broken port retaining submission 1 and sectors 6150 and 6151.
Losing the assignment cancels the lookup even on a wait. No late
delivery restores it or refunds the four issued tickets.

High-risk self-review covered the difference between withheld
and failed replies, cancellation and retention of the actual
successor. Startup lint and both interpreter modes passed.
Leave `Q35MountRenewal.test_lookup_completion` paused. The
bounded runner reported signal 15 for its direct child before
confirming the first hosted build. The cause, both compiled
results and live device behavior remain unknown.

## Releasing a held lookup or file reply on Q35

[TK-DEC-841](design/root-block.md#tk-x64-q35-root-001) connects
[startup](kernel/arch/x86_64/startup/root.t) to the
[terminal handoff](#rechecking-a-held-reply-before-release).
For a held result use `release-lookup` or `release-file` with
the current volume, queue observation, pending operation and
mount. These use the same access calculation as admission.
Only a terminal release can supply a report and successor.
On a mismatch the owner retains the original reader and its
cleanup obligation. A rejected release cannot be revived.

The [comparisons](tools/device-tree/test_q35_mount_renewal.py)
withdraw the prepared reader before submitting it. There are
no bytes to distinguish a cancelled read from an unrelated
result. Check the terminal decision and the exact drain key.
The directory requests sectors 6150 and 6151 on ticket 63.
The external extent node requests sectors 6208 and 6209 on
ticket 68. Replacing the queue or mount withholds the successor.
The earlier bitmap request cannot claim the node's port.
These cases do not establish device I/O or successful byte
delivery through startup.

The interpreter first rejected a duplicate report name.
The compiler then missed the lookup caller's indirect ticket
driver dependency. The caller now compares the driver and
board remainders directly. Both advance to 67. High-risk
self-review covered mount identity, report ownership and
preserving the outstanding submission on refusal.

Startup lint and both checks of the indexed test input passed.
Inlining the shared setup reproduces the original caller and
assertions. Both cancellation cases and the original indexed
access case passed the directory and file interpreters, hosted
x86-64 builds, artifact checks and result comparisons at
`-O0` and `-O2` under 512 MiB with the usual 60-second
timeout per invocation.

## Keeping the admission with the ordered reader

[TK-DEC-859](design/root-block.md#tk-virtio-reader-001) keeps
the transport reader and its original access pair in a
[`ReadSession`](kernel/transport/virtio-block.t). Give `read-session`
the current port and access pair. Refusal preserves the port.
Retain the first element returned by `session-poll`. The remaining
four elements describe buffer, publication, notification and
collection work. Only one can be active. `session-return` checks
current access again before applying the observed receipt. The
owner must keep the updated session and discard the old one.

The [owner comparison](tools/device-tree/test_read_session.py)
selects one byte at offset 2048 from a partition starting at 1048576.
Ticket 7 selects sector 2052. The installation supplies domain 9.
Changing the used buffer at poll or the byte allowance at return
withdraws the reader. Both retain submission 1 and the original
sector for drain. Restoring access and submitting the earlier
confirmation cannot restart publication.

The reply comparison confirms each of the 24 publication operations.
The flags suppress notification. A joint signal requires a separate
configuration confirmation. After the used index, head, length and
ownership returns, the copy covers 513 bytes including status.
Until the copy the handoff reports a wait. The data begins with
`bc`. Success releases only `b` and an idle port. Status 1 returns
the idle port without data. Changing the allowance at release
withholds the port.

The interpreter rejected the initial result record containing
union fields. A tuple keeps the same observations within the
supported subset. Both cases passed both interpreters and hosted
x86-64 compilation, artifact checks and results at `-O0` and
`-O2` under 512 MiB.

These are synthetic observations over the [block reader](kernel/drivers/block-read.t)
and transport. The comparison performs no queue operations on a
device. Physical ownership, access serialization and actual drain
remain open.

## Keeping the port after consuming the reply

[TK-DEC-843](design/root-block.md#tk-virtio-reader-001) adds
`handoff-consumed` to the [reader](kernel/transport/virtio-block.t).
Use it after applying the checked report. The resulting handoff
holds only the actual successor port. It has no terminal report
left to apply. A second release check cannot produce a port or
bytes from it. Taking the port directly still works, including
after a second call to discard the report.

The [comparisons](tools/device-tree/test_virtio_reader.py) use
two transfers to return five bytes. Both success and a device
error leave the queue idle. A short copy leaves it broken and
cancellation leaves it draining. Both retain submission 2,
ticket 11 and sector 2049. Neither the partial read nor a wrong
selection can produce a port.

High-risk self-review followed the original reader through
completion, withdrawal and drain obligations. This removes
the payload from the successor value. It does not erase any
earlier copies, free device memory or serialize the owner.
Transport lint passed. Both the consumption and delayed release
comparisons passed both interpreters and hosted x86-64 at
`-O0` and `-O2` under 512 MiB, including artifact checks.

## Rechecking a held reply before release

[TK-DEC-840](design/root-block.md#tk-virtio-reader-001) preserves
the exact selection with a terminal [reader handoff](kernel/transport/virtio-block.t).
The delivery carries a count but omits the allowance. A failed
device read has no delivery. Keeping the original range and
outcome with the successor allows `installed-release` to check
the installation and request again after a delay.

The internal `ReaderHandoff` now distinguishes refusal, waiting
and a collected result. The ordinary report and acknowledgement
use the same decision. For a held reply, inspect `handoff-terminal?`
on the release result before consuming its report and port. A
matching error is terminal even with no bytes. A waiting reader
remains with the owner. A rejected release supplies neither
bytes nor a port. Retain the original reader for cleanup.

The [synthetic test](tools/device-tree/test_virtio_reader.py)
uses five bytes crossing two sectors. The same addresses with
allowance six cannot claim them. A different view of the same
bytes, a changed session, budget or control label order, and a
different ticket also fail. Rechecking a rejected result cannot
recover the port. The matching error returns an idle port.
The short copy and cancellation retain their second submission
for drain. High-risk self-review covered the original range,
terminal ownership and cleanup identity. The scheduler still
has to serialize consumption of immutable results.

Topal lint passed. The seventeen release combinations and
seven regression cases passed in both interpreters and hosted
x86-64 at `-O0` and `-O2` under 512 MiB. The regressions cover
both handoffs, waiting, matched and failed reports, installed
retirement and rechecking an active read.

## Collecting a report and its port

[TK-DEC-757](design/root-block.md#tk-virtio-reader-001) lets a
serialized consumer take the [report and acknowledgement](kernel/transport/virtio-block.t)
from one reader and one selection. The [checks](tools/device-tree/test_virtio_reader.py)
cross a sector boundary and try a different ticket and a different
view of the same bytes. Only the exact selection releases the five
bytes and an idle port. A device error releases an idle port with
no bytes. A broken port stays broken. Cancellation after publication
returns the draining port with its original submission and read key.

The directory interpreter rejected a result tuple containing the
report record and port. A named `ReaderHandoff` preserves both fields
of the report with the successor. The new comparison, three report
cases and the combined transfer case passed both interpreters and
hosted x86-64 at `-O0` and `-O2` under 512 MiB.

## Checking both transfers of a logical read

[TK-DEC-766](design/root-block.md#tk-virtio-reader-001) routes
[used fields](#checking-the-used-ring-bytes) through the active
[reader](kernel/transport/virtio-block.t). Both transfers in the
[five-byte comparison](tools/device-tree/test_virtio_reader.py)
use a zero head and a return length of 513. The first entry
starts at byte 4 and the second at byte 12. The two bytes from
the first sector stay private until the second buffer returns.

An earlier token cannot advance the second transfer. At an unchanged
index the reader ignores the stale slot. After progress, a receipt
at offset 4 instead of 12 breaks the operation, discards the prefix
and retains the second transfer to drain. Neither failure nor
cancellation permits a late reply to release any bytes.

Both new cases and four controls passed both interpreters and hosted
x86-64 at `-O0` and `-O2` under 512 MiB. Driver lint passed.
Observations are synthetic and use no device.

## Building both parts of a split read

[TK-DEC-775](design/root-block.md#tk-virtio-reader-001) uses the
[operation sequence](#confirming-each-queue-operation) twice to
obtain five bytes starting two bytes before a sector boundary.
Both transfers have ticket 11. The [reader](tools/device-tree/test_virtio_reader.py)
requires 24 successful operations to publish sector 2048. Only after
the used entry and separate buffer return does it retain bytes 11
and 12 and ask for sector 2049.

The second transfer refuses the first supply. With a new supply
it ignores a late receipt for submission one and remains at
operation 23 until the provider confirms the available ring.
The used entry alone releases no bytes. After ownership returns,
the caller receives bytes 11 through 15 together and an idle port.

Replacing the used ring or refusing the final handoff invalidates
the read. Cancelling for ticket 12 has no effect. Cancelling for
ticket 11 withholds the prefix and preserves submission two for
draining. Both failures also retain submission two, ticket 11 and
sector 2049. Neither a late acknowledgement nor cancellation can
turn the failure into a successful read.

Both construction cases and four used-ring regressions passed
in the directory and file interpreters and hosted x86-64 at
`-O0` and `-O2` under 512 MiB. Lint passed. All receipts, used
fields and sectors were synthetic.

## Sharing the block mapping across allocation groups

[TK-DEC-839](design/root-block.md#tk-ext4-block-001) keeps one
copy of the region, four metadata tickets, group geometry,
checksums and selected block in [BlockPlan](kernel/filesystems/ext4.t).
The printed Topal value now uses `MappedRootBlock` with either
`LocalMetadata` or `ScannedMetadata`. The latter replaces
`GroupedRootBlock`. The requests and Linux application interface
are unchanged.

The [local comparison](tools/device-tree/test_ext4_blocks.py)
checks both bitmap locations and the inode table. The
[three-group case](tools/device-tree/test_ext4_groups.py)
retains all eleven reservations, including the table on blocks
123 through 138 that crosses into group 2. The bitmap at block
43 belongs to group 2 even though it resides in group 0. Tickets
15 and 16 were spent on descriptors. Ticket 17 returns the
bitmap. Ticket 18 requests data block 154 at byte 157,696.
Clearing the bit for block 138 still rejects the entire bitmap.

High-risk self-review covered descriptor ticket exclusions on
both requests, the two checksum seeds, local metadata, scanned
reservations and the first directory block's ticket history.
Only a local plan can supply bounds to the local child walk.
The grouped walk retains its existing history.

With the same [granted caller](#rechecking-a-granted-file-at-an-external-node),
compiler and 14 other modules, verified `-O0` LLVM text fell
from [17,820,213](#sharing-the-indexed-file-layout) to 17,093,443
bytes. Main fell from 833,597 to 817,413 bytes. The build child
peaked at 403,292 KiB. These observations cannot establish which
stage caused the earlier timeouts.

- Input SHA-256 `86853c553b344ee226cf6b530563106c8d39772fb98677ba30fb0c480f39967c`
- Private definitions and main SHA-256 `c3ea71f7831b00193264e4f69a4895d6b5a8bd9d6c8b8b5de837228c73f90bf9`

The unchanged Q35 case passed both interpreters and hosted
x86-64 at `-O0` and `-O2`, including artifact and result checks,
under 512 MiB and 60 seconds per invocation. It stops before
device submission. Lint and [eleven block, directory and file
cases](tools/device-tree/README.md#check-a-root-data-block)
passed. The cases used the same two interpreter modes, hosted
profiles, artifact checks and limits.

## Sharing the indexed file layout

[TK-DEC-838](design/root-block.md#tk-ext4-indexed-file-001) removes
two duplicate member and layout fields from the by-value
representation of [IndexedFile](kernel/filesystems/ext4.t).
The scheduler still holds the whole indexed file while waiting.
The internal union constructors changed. Repository callers
use the request, reply and read functions.

The tree walk keeps its original purpose. A completed interval
still goes through `begin-file`. Only a successful step supplies
the cursor fields and action. The direct reader and scheduler
reconstruct the same step from them. The map-only path retains
the description and runs without a file action. High-risk
self-review covered local and grouped placement, fresh tickets,
the exact interval, grant handoff and late receipts.

The interpreter rejected a tuple result and then an undivided
tuple parameter. The reader now uses the existing `FileStep`
result and binds the pending fields separately.

With the same [granted caller](#rechecking-a-granted-file-at-an-external-node),
compiler and 14 other modules, verified `-O0` LLVM text fell
by 734,222 bytes. The build child peaked at 420,320 KiB.

| Hosted x86-64 LLVM text | Before | Shared layout |
|---|---:|---:|
| Bytes | 18,554,435 | 17,820,213 |
| Main bytes | 896,651 | 833,597 |
| `bound-read-report` bytes | 136,256 | 95,537 |
| `root-read-return` bytes | 109,652 | 77,065 |
| Private definitions | 1,284 | 1,293 |

- Input SHA-256 `75b42fc78941a2cb338f45df36e2ab439b5218f6a7f848002bb30c731401473a`
- Private definitions and main SHA-256 `9b78b9a6dce228a921fe317548ec0537c93f8a054ec6c1e99724f77200669e96`

Lint passed. The Q35 comparison passed both interpreters and
hosted `-O0` including the artifact and result. The `-O2` build
still exceeded the 60-second subprocess deadline under 512 MiB.
The [later block layout](#sharing-the-block-mapping-across-allocation-groups)
passed the same comparison.
The [local comparisons](tools/device-tree/test_ext4_indexed_file.py)
for delivery, mapping, scheduled reads and a sparse file passed
both interpreters and both hosted builds, artifacts and results.
The completed cursor rejected the data bitmap as a late index
reply. The completed map alone supplied no load. The leading
hole remained unavailable until the second leaf was checked.
The empty leaf, invalid receipts and [cross-group map](tools/device-tree/test_ext4_groups.py)
passed the same checks. Inode 141 used bitmap 43 and node 151
on tickets 21 and 22. With the longer grant its data in another
group required bitmap 25 on ticket 23. The shorter grant ended
with the map.

## Rechecking a granted file at an external node

The [Q35 case](tools/device-tree/test_q35_mount_renewal.py)
for [TK-DEC-837](design/root-block.md#tk-x64-q35-root-001) opens
inode 13 with a five-byte read grant. The lookup spends tickets
63 through 66. The file receives the rest of that reservation
through 70. Two tickets remain with the root session.

The allocation reply for ticket 67 admits a read of external
extent block 32. The earlier bitmap access cannot withdraw the
reader for ticket 68. The current observation keeps its frame
for sectors 6208 and 6209. With the original access, a different
mount, the earlier request or exchanged queue buffers each cancel
it. Restoring the observation leaves the frame absent. This
synthetic comparison stops before submission.

Both interpreters and hosted x86-64 at `-O0` agreed under 512 MiB.
The `-O2` build exceeded the 60-second subprocess deadline.
Five [measurement checks](tools/device-tree/test_ext4_measurement.py)
passed. The [same caller and 15 modules](tools/device-tree/README.md#measure-the-granted-file-llvm-text)
produced 18,554,435 bytes of verified unoptimized LLVM text.
The 1,284 private definitions include 135,612 bytes for
`schedule-index` and 109,652 for `root-read-return`.
The main function took 896,651 bytes. The build child peaked
at 420,416 KiB. These sizes alone cannot establish what took
the optimizer's time.

- Input SHA-256 `e4c7de6fdaf6625c647694895722bc72a59c63ad11f64d2022ae989e1e80ffcc`
- Private definitions and main SHA-256 `76d9322e6ca5824b0a540e8099112eef0b6c196803234a18f9b0a1679d9846df`

## Rechecking a pending read when storage changes

TK-DEC-837 separates two questions. Does the [current board
observation](design/root-block.md#tk-x64-q35-root-001) still
admit this active read? Does the caller hold the pair that
started it? The [transport](kernel/transport/virtio-block.t)
checks the current selection and installation first. When either
has changed, only the original pair can cancel the read. A
completed or declined reader stays unchanged. The check never
takes the port or a delivery.

[Startup](kernel/arch/x86_64/startup/root.t) obtains the current
pair again from the lookup or file. The [Q35 comparison](tools/device-tree/test_q35_mount_renewal.py)
keeps ticket 65 through a matching observation. The old volume,
another mount, an outdated issue or exchanged queue buffers each
cancel it. Restoring the original observation cannot revive it.
A file grant offered before lookup finishes supplies no pair.
It can neither start a file read nor cancel the directory read.

The [portable case](tools/device-tree/test_virtio_reader.py)
rechecks the second copy of a split read. A different original
installation or byte range cannot cancel it. A correct original
pair and missing current observation discard the prefix and keep
the second sector's cleanup. A later check leaves successful
bytes, a device error and an invalid transfer unchanged.

The interpreter rejected a binding in the match arm. The compiler
then rejected field access on a call result. Waiting reports and
rechecks now share the selection predicate. High-risk self-review
covered the two observations, terminal states and cleanup ownership.
Both modules passed lint. The portable case, waiting report, installed
handoff and two Q35 cases passed both interpreters and hosted x86-64
at `-O0` and `-O2` under 512 MiB. These cases cover file refusal.
The [granted case](#rechecking-a-granted-file-at-an-external-node)
is separate. Live queue changes remain unverified.

## Checking the installation during reader cleanup

[TK-DEC-836](design/root-block.md#tk-virtio-reader-001) keeps
the initial installation and request together through withdrawal
and cleanup. The scheduler retains the pair supplied to
`installed-reader`. If the board withdraws access, use that pair
with [`installed-withdraw`](kernel/transport/virtio-block.t).
After accepting a terminal failure, use it again with
`installed-retirement` and a positive poll count. A refusal leaves
the reader and its original cleanup obligation with the owner.

The [split read](tools/device-tree/test_virtio_reader.py) spans
sectors 2048 and 2049. At the second copy, changing any of the
14 installation fields or ten request fields prevents withdrawal
and release of the cleanup port. A missing installation, a missing
request and a swap of control labels 31 and 32 do the same.
After the swap is refused, all five bytes can still arrive.

With the original pair, withdrawal discards the first two bytes
and ignores a late copy. Cleanup starts at the second submission
with labels 36 and 37. A short copy retains the broken state.
Neither a completed read nor a device error needs this cleanup.
The linter rejected a nested parameter binding. Pairing the poll
count with the reader kept the original access pair intact.

High-risk self-review covered the original queue, exact range,
partial bytes and terminal cleanup. Topal lint, the new case
and three handoff, withdrawal and retirement regressions passed
under 512 MiB in both interpreters and hosted x86-64 at `-O0`
and `-O2`. These checks use synthetic sectors and buffer labels.
Live queue ownership and device shutdown remain unverified.

## Withdrawing a split read

[TK-DEC-792](design/root-block.md#tk-virtio-reader-001) lets a
scheduler use the exact region and request to withdraw a read.
Call `reader-withdraw` with that selection. After accepting a
terminal failure or cancellation, `reader-retirement` takes the
same selection and a positive status read allowance. It returns
only a port with [ordered cleanup](#retiring-an-ordered-submission)
pending. If unavailable, keep the reader for the original handoff.

The [five-byte comparison](tools/device-tree/test_virtio_reader.py)
crosses a sector boundary. With ticket 11 unchanged, a different
region, offset, count or output allowance cannot cancel the
second copy or release its port. The original owner still receives
all five bytes after a mismatched withdrawal. An accepted withdrawal
discards the prefix and a late copy cannot restore it.

On a short second copy, the [reader](kernel/transport/virtio-block.t)
retains the invalid-transfer result even after withdrawal. The
teardown uses ordinal two, sector 2049, header 36 and reply 37.
The first transfer's buffers do not participate. A complete device
error follows the ordinary handoff and returns an idle port.

Nine reader cases passed in both interpreters and hosted x86-64 at
`-O0` and `-O2` under 512 MiB. Lint passed. The comparisons use
synthetic bytes, reset reports and buffer labels. The actual
scheduler, DMA owner and physical storage remain unverified.

## Collecting both sectors of a read

[TK-DEC-780](design/root-block.md#tk-virtio-reader-001) keeps
the completion choice with the admitted byte range. The
[reader](kernel/transport/virtio-block.t) accepts an ordered
request through `ordered-reader`. Use the usual construction
and notification operations, then `reader-collection` and
`reader-collected` for the eleven [completion operations](#collecting-one-submission-in-order)
on each successful transfer.

The [comparisons](tools/device-tree/test_virtio_reader.py) start
at offset 510 and request five bytes. Copying 513 bytes from buffer
35 retained bytes 11 and 12 and selected sector 2049. The next
head and length were at offsets 12 and 16 of the same used ring.
A late copy from 35 did nothing. Only the exact second copy from
37 with success status released bytes 11 through 15 together.

Both forms of aggregate transfer and individual publication
events left the next sector prepared. A short copy or a changed
available ring broke the queue. Cancellation kept the same drain
key. A device error withheld every byte and returned an idle port.
High-risk self-review covered the second reservation, wrong owners,
failed copies, prefix disposal and release of the original port.

All three ordered cases and 25 reader regressions passed both
interpreters and hosted x86-64 at `-O0` and `-O2` under 512 MiB.
Lint passed. The tests supplied sector bytes and provider reports
as data. Actual ownership transitions remain unverified.

## Submitting the three transfer receipts together

[TK-DEC-767](design/root-block.md#tk-virtio-reader-001) lets an
owner with all three observations pass the original used fields
to `reader-ring-transfer`. The [driver](kernel/transport/virtio-block.t)
uses the same three transitions as the decoded path. It applies the
group only to a prepared transfer. Publication, used observation and
buffer return keep independent tokens.

The [comparisons](tools/device-tree/test_virtio_reader.py) verify
that a stale token at each boundary leaves the command prepared,
posted or used respectively. A repeated group cannot complete a
partially advanced command. Supply the individual remaining event.
A bad second slot discards the first part and preserves the drain key.

The interpreter rejected a tuple classifier containing a named
event. Binding the three parameters individually preserves their
types. Both new cases and the five existing transfer controls passed
both interpreters and hosted x86-64 at `-O0` and `-O2` under 512 MiB.
Driver lint passed. No device or buffer ownership was exercised.

## Completing a logical read

[TK-DEC-530 to 533](design/root-block.md#tk-virtio-reader-001)
put the decision to request another transfer in the
[Topal driver](kernel/transport/virtio-block.t). The filesystem
selects one region and relative range. The driver checks their
full extents against the session and result budget before offering
a command. It keeps one port with the read and one order with
the current queue phase. Only a returned buffer holds reply bytes.

The [byte reader](kernel/drivers/block-read.t) computes the next
piece from the original selection and the gathered length. With a
four-byte unit, a limit of nine bytes rounds down to eight. A
15-byte request at offset six in a region starting at byte 32
therefore has the following [pieces](tools/device-tree/test_block_read.py).

| Bytes gathered | Absolute device range | Selected bytes | Next relative offset |
| ---: | --- | ---: | ---: |
| 0 | 36 through 43 | 6 | 12 |
| 6 | 44 through 51 | 8 | 20 |
| 14 | 52 through 55 | 1 | 21 |

Resuming with eight bytes gathered would skip two bytes of the
second transfer. The reader refuses that position. Each complete
piece goes through the existing byte checks. The caller sees the
original ticket and complete relative range only after the last
piece passes. The port stays with the reader until the same owner
takes its result. A valid empty read consumes no queue position.

The [driver cases](tools/device-tree/test_virtio_reader.py) include
a five-byte read at relative offset 510. Two bytes from the first
sector and three from the second reached the caller in order.
With a 4096-byte logical size and four 1024-byte payload segments,
a two-byte read at relative offset 8190 requested eight sectors
starting at sector 2056. Only the last two data bytes reached the
caller. The 4097th writable byte held the status.

The [combined case](tools/device-tree/test_virtio_root.py) carries
the port that returned the third GPT read into a single ext4
request at offset 1024 for 1024 bytes. The driver selects sectors
6146 and 6147. After sector 6146 no record is available. The final
delivery gives the same preliminary geometry as the [individual
commands](#tracking-a-split-queue-request). The provider supplied
only synthetic publication, used entry and buffer observations.
This earlier fixture coordinates disk identification and the GPT scan.

The [failure comparisons](tools/device-tree/test_virtio_reader.py)
distinguish a complete device error from an incomplete return.
Both withhold the private prefix. The former can return an idle
port. The latter preserves a broken port and its drain keys.
Cancellation after the control observation also keeps those keys
until the owner confirms cleanup. A delayed successful buffer
cannot change the error.

The initial admission and status comparisons ended with code 241
after both interpreter checks and before a confirmed first build.
Changing only the reader representation and then separating device
errors still left an incomplete compiled check. The reports do not
identify the cause. The admission case now folds all 15 invalid
inputs and a control through one calculation. The port holds its
order separately from the phase, and the status checks use separate
workspaces. The original memory and time limits remain in force.

On the revised source, 62 hosted tests passed in both interpreter
modes and compiled x86-64 at `-O0` and `-O2` under a 512 MiB cap
with swap disabled. This covers ten logical reader tests, 16 port
tests, 19 byte reader tests, four board tests, three session tests
and ten message tests. Each compiled run checked the selected
source digests and the executable identity before execution.
Both isolated compiler tests for `block-range?` and `transfer-fits?`
also passed under the approved 1455 MiB cap. They verify the LLVM
and allocation bounds of those two predicates only.

High-risk self-review covered the first unaligned transfer, final
partial unit, session identity, caller isolation, exact returned count,
late events and shutdown. The [comparisons](tools/device-tree/README.md#check-one-logical-read-across-transfers)
operate on immutable data. The provider must still serialize access,
enforce unique tickets and prove actual buffer ownership. Native
resource bounds, live I/O, mounting and boot remain unverified.

## Sizing the header and reply

[TK-DEC-770](design/root-block.md#tk-virtio-port-001) derives two
buffer requests from the same prepared order as the descriptors.
The [comparisons](tools/device-tree/test_virtio_port.py) check
the 16-byte header with alignment eight and these byte-aligned replies.

| Request | Data bytes | Reply bytes |
| --- | ---: | ---: |
| Identity | 20 | 21 |
| Read 17 sectors | 8704 | 8705 |
| Each half of a read across a sector boundary | 512 | 513 |
| Largest sector multiple below 2³² | 4294966784 | 4294966785 |

The two halves keep ticket 11. The ordinal changes from one to two
and the sector changes from 2048 to 2049. The test only compares
sizes for the largest request. It allocates no such reply.

The initial nested optional result passed both interpreters but
the hosted compiler rejected the result shape at `-O0`. The named
`BufferRequest` union now carries either the whole request or
`NoBuffers`. Both interpreters and hosted x86-64 at `-O0` and `-O2`
passed the buffer, descriptor, boundary and reader cases under
512 MiB. The hosted tools were rebuilt from this checkout with
Rust development optimization level two. These checks cover
selection and sizing. They require no live buffer allocation.

## Checking the buffer receipt

[TK-DEC-771](design/root-block.md#tk-virtio-port-001) checks each
receipt before selecting stores. Each result names a buffer, byte
offset, width and integer value. With labels 34 and 35 the
[17-sector comparison](tools/device-tree/test_virtio_port.py)
expects the following operations on fresh zeroed buffers.

| Buffer | Offset | Width | Value |
| ---: | ---: | ---: | ---: |
| 34 | 0 | 4 | 0 |
| 34 | 4 | 4 | 0 |
| 34 | 8 | 8 | 2048 |
| 35 | 8704 | 1 | 255 |

The identity request uses type eight, sector zero and status
offset 20. A single sector at 4294967313 keeps its high word.
Neither request can reuse the other's receipt. Changes to the
domain, ticket, sector, capacity or segment budget, a missing
installation, duplicate or invalid labels and a closed or posted
order all withhold stores. The second transfer of a split read
requires its own receipt even with the same ticket.

The first parameter pattern nested a tuple too deeply. Splitting
the controls and unpacking the receipt at the function boundary
resolved the parser and interpreter diagnostics. The fixture
also needed distinct names for the geometry and report.
All five buffer, boundary and reader selections passed with
both interpreters and hosted x86-64 at `-O0` and `-O2` under
512 MiB. Lint passed. This checks proposals over invented labels.
Live ownership and provider execution remain open.

## Encoding direct block descriptors

[TK-DEC-763](design/root-block.md#tk-virtio-port-001) derives
each [descriptor](knowledge/common/driver-frameworks.md#lk-driver-block-006--direct-descriptors)
from the [port](kernel/transport/virtio-block.t). Select the header
or reply buffer, bind its reference at the table offset and place
the eight encoded bytes after that field. Only a provider holding
the corresponding buffer capabilities can perform those operations.

The [comparisons](tools/device-tree/test_virtio_port.py) independently
pack length, flags and next index. An 8704-byte transfer with a
4096-byte segment limit has the following entries.

| Table offset | Buffer | Buffer offset | Length | Flags | Next |
| ---: | --- | ---: | ---: | ---: | ---: |
| 0 | Header | 0 | 16 | 1 | 1 |
| 16 | Reply | 0 | 4096 | 3 | 2 |
| 32 | Reply | 4096 | 4096 | 3 | 3 |
| 48 | Reply | 8192 | 512 | 3 | 4 |
| 64 | Reply | 8704 | 1 | 2 | 0 |

Other cases cover the 20-byte identity, the largest sector-aligned
payload below 2³² and the final slot in a 32768-entry table. Neither
large case allocates the advertised data. A five-byte read across
a sector boundary needs a new ordinal for the second descriptor chain.
Only the current token can select its fields.

The first comparison needed parentheses around the status index
call. A mismatched session limit correctly refused the reader and
now serves as a negative control. The three descriptor cases and
the publication control passed both interpreters and hosted x86-64
at `-O0` and `-O2` under 512 MiB. Driver lint passed. Live reference
binding and publication remain unverified.

## Binding a direct descriptor

[TK-DEC-772](design/root-block.md#tk-virtio-port-001) takes a
[checked receipt](#checking-the-buffer-receipt) and one index.
The private reference request names the table label and offset,
target label and offset, width and span. For the last 512 data
bytes of the 17-sector request the result is
`(31, 48, 35, 8192, 8, 512)`. At table offsets 56, 60 and 62
store the length 512, flags 3 and successor 4. The next reference
is `(31, 64, 35, 8704, 8, 1)` for the status byte. No integer store
overlaps the eight-byte reference field.

The [comparisons](tools/device-tree/test_virtio_port.py) check
every entry for identity and the 17-sector read. Entry 32767 ends
at byte 524287 of a full table. Entry 32768 is absent. After the
first transfer of a split read the new reply has label 37 and the
head store moves from offset four to six on buffer 32. The index
store at offset two follows it. A stale supply returns no stores.

All six binding, descriptor, reader and available-ring cases
passed both interpreters and hosted x86-64 at `-O0` and `-O2`
under 512 MiB. Lint passed. Live binding, device visibility and
publication remain unverified.

## Confirming each queue operation

[TK-DEC-774](design/root-block.md#tk-virtio-port-001) starts
construction on a prepared port and a matching buffer supply.
The port retains one position. It derives the descriptor and field
by dividing the position after the five opening steps by four.
The owner needs no list of pending descriptors.

| Position for five descriptors | Required observation |
| ---: | --- |
| 0 | CPU ownership of the header, reply, table and available ring, plus a used ring ready for device writes |
| 1 through 4 | Type, reserved word, 64-bit sector, status sentinel |
| 5 through 24 | One binding followed by length, flags and successor for each descriptor |
| 25 through 27 | Header, reply and table prepared in order for the device |
| 28 | Available head stored in the selected slot |
| 29 | Descriptors and head visible before the index update |
| 30 | Available index stored |
| 31 | Available ring prepared and index visible to the device |

The [port checks](tools/device-tree/test_virtio_port.py) compare
all 32 operations for 17 sectors. While building, ordinary posting
and completion reports cannot advance the port. Replaying a step,
skipping one, changing a label or command, losing the installation
or receiving a failure breaks the port with the drain key intact.
Closing during construction also preserves that key.

The identity command takes 24 operations. A failure at the final
handoff withholds publication even after the index store. Recovery
still requires the owner to confirm quiescence and reclamation.
On the successful path the owner consumes the serial reply.
The next submission ignores a late report for the first.

The first fixture reused a name from configuration. The initial
field selector required an unsupported list slice in the compiler
and then a nested union result in the interpreter. The final
selector folds at most four stores with an optional integer tuple.
All four construction cases passed in both interpreters and hosted
x86-64 at `-O0` and `-O2` under 512 MiB. Lint passed.

The [DMA contract](../docs/systems-profile.md#devices-and-dma)
still requires actual ownership, disjointness and visibility.
In particular, activating a queue does not grant CPU access to
device-owned controls. Without evidence for the first operation
the provider must refuse. These invented acknowledgements do not
qualify a live provider, notification, reset or device completion.

## Resolving notification after publication

[TK-DEC-776](design/root-block.md#tk-virtio-port-001) places a
[suppression decision](knowledge/common/driver-frameworks.md#lk-driver-block-008--available-buffer-notification)
between incremental publication and completion. The earlier
whole-chain reports continue to represent completed submission.

| Phase | Current provider request | Successful transition |
| --- | --- | --- |
| Published | Ordered observation of bytes 0 and 1 on used ring 33 in domain 9 | `[1, 0]` goes to Posted. `[0, 0]` goes to Notifying. |
| Notifying | Notify queue zero for the same submission | Posted without a register readback |
| Posted | Separate used index and entry evidence | Used only after a complete match |

The [port checks](tools/device-tree/test_virtio_port.py) refuse
early completion and a second notification. Missing, short,
overlong, reserved and non-byte flag records break the port.
So do an inconsistent action, synthetic notification readback,
failed write or changed installation. The drain key remains
available. In the [split read](tools/device-tree/test_virtio_reader.py)
the first transfer skips notification. The second ignores a delayed
flag report for the first, requests a notification and withholds
the entire read on notification failure.

Four port and three reader cases passed in both interpreters and
hosted x86-64 at `-O0` and `-O2` under 512 MiB. Lint passed.
These observations use synthetic data. A live provider must
order the observation after index publication and prove that
the observation is permitted while device writes remain possible.
No CPU read of a device-owned buffer is authorized by this model.

## Retiring an ordered submission

[TK-DEC-789](design/root-block.md#tk-virtio-port-001) closes a gap
in the [port](kernel/transport/virtio-block.t). In the original
[comparison](tools/device-tree/test_virtio_port.py), three true
flags changed both a cancelled inquiry and a broken inquiry to
`Stopped` and discarded the drain identity. An ordered operation now
retains its original status and key through shutdown. Only the
aggregate path still accepts that form of confirmation.

After cancellation or failure, `port-retire` takes the owner's
positive read allowance. Inspect `port-cleanup` before each action.
Keep the original request and installation together until the last
release. The fixture uses this sequence.

| Action | Required observation |
| --- | --- |
| Mask signals | Provider confirms no new delivery |
| Request device reset | Confirmation of the zero write |
| Check reset | First read returns 15, second returns zero |
| Drain access | Provider has settled all outstanding callbacks and DMA |
| Settle the request | Owner has handled cancellation or failure |
| Retire storage | Separate confirmations for used ring 33, available ring 32, table 31, reply 35 and header 34 |

Use `port-reset` for reset observations and `port-cleaned` for the
other actions. Duplicate and unrelated receipts leave the operation
pending. Failure at any step preserves the failed action in
`port-cleanup-failure` and offers no further work. In particular,
after failure on reply 35 a second close cannot start releasing
the rings again. The owner must enforce the deadline and ensure
that a pending action is issued once.

Twelve port cases passed in both interpreters and hosted x86-64 at
`-O0` and `-O2` under 512 MiB. Lint passed. Synthetic receipts
test the protocol. They cannot establish actual reset or release.

## Distinguishing reset reads from the write

[TK-DEC-790](design/root-block.md#tk-virtio-port-001) requires the
provider to return the exact `reset-request` with its observed byte.
Write number zero carries the original allowance of two reads. The
first read still has both reads available. After a nonzero result
the second read has one left. The [driver](kernel/transport/virtio-block.t)
will not accept a zero from the write as evidence for either read.

The [comparisons](tools/device-tree/test_virtio_port.py) crossed
those receipts and varied the ticket, reply buffer, shutdown cause
and allowance independently. Each mismatch retained the failed
action. The five shutdown cases passed in both interpreters and
hosted x86-64 at `-O0` and `-O2` under 512 MiB. Lint passed.
The reset values are synthetic.

## Collecting one submission in order

[TK-DEC-779](design/root-block.md#tk-virtio-port-001) adds
`port-begin-ordered` for providers reporting each ownership
transition. The same construction and notification decisions
now lead to `Completing`. Only `port-collected` can accept a
receipt there. A provider with aggregate evidence can still
select the original path before construction.

The [identity checks](tools/device-tree/test_virtio_port.py)
compare all eleven operations from `port-collection`. After
the signal, control buffer 33 returns to the CPU. Reads at
offsets 2, 4 and 8 give index one, head zero and length 21.
The table, available ring, header and reply return separately.
Only after preparing buffer 33 again and copying all 21 bytes
from buffer 35 can the owner consume the serial.

An unchanged index requested preparation after the index read
without reading any slot. A new signal at operation four let
the order proceed. Replaying operation zero broke the port.
Changing only the reply label also broke it. A different
submission could neither advance nor fail this order on the
same installation. Changing a control label or configuration
generation invalidated the installation.

All four cases and 34 port regressions passed both interpreters
and hosted x86-64 at `-O0` and `-O2` under 512 MiB. Lint passed.
High-risk self-review
covered receipt identity, aggregate events during collection,
all eleven failure positions, cancellation and retention of
the drain key. The interpreter rejected an initial helper
returning a pair of named types. Keeping the return policy
in the existing reservation uses supported source constructs.
These synthetic reports do not establish device quiescence,
exclusive DMA ownership or live interrupt handling.

## Encoding the available ring

[TK-DEC-764](design/root-block.md#tk-virtio-port-001) returns the
number of [direct descriptors](#encoding-direct-block-descriptors)
and both [ring fields](knowledge/common/driver-frameworks.md#lk-driver-block-007--split-ring-fields)
from one prepared order. The first store writes the chain head
to the current slot. The second publishes the next index. Each
field carries its byte offset and two little-endian bytes. The
owner must keep these writes in order and supply a separate receipt.

The [comparisons](tools/device-tree/test_virtio_port.py) cover 4,
256 and 32768 entries, including slot and index wrap and an ordinal
above 2⁶⁴. They also check descriptor counts for identity and data,
loss of publication after posting and transition to the next slot
on the second piece of a read. Both new cases and three controls
passed both interpreters and hosted x86-64 at `-O0` and `-O2` under
512 MiB. Driver lint passed. The test observes no device writes.

## Checking the used ring bytes

[TK-DEC-765](design/root-block.md#tk-virtio-port-001) compares
the [used fields](knowledge/common/driver-frameworks.md#lk-driver-block-007--split-ring-fields)
with the posted order. Supply the submission token, index offset
and two observed bytes to `port-used-index`. An unchanged index
means wait. Only the next index selects a slot. Supply the original
observation and the entry at that offset to `port-used-fields`.

The [comparisons](tools/device-tree/test_virtio_port.py) vary field
width, byte order, offset, head and returned length. Values outside
the byte range cannot compensate for one another. Stale tokens and
old entries at an unchanged index leave the port posted. A malformed
completion breaks it and retains the token and command to drain.
Even a correct identity entry supplies no serial before reclamation.

The first caller used list constructors without an element type.
The final caller builds observations from a typed empty list. Both
new cases and four controls passed both interpreters and hosted
x86-64 at `-O0` and `-O2` under 512 MiB. Driver lint passed.
These observations assume the provider has synchronized the ring.

## Tracking a split queue request

[TK-DEC-526 to 529](design/root-block.md#tk-virtio-port-001)
connect the [ready session](kernel/transport/virtio-config.t) to a
[serialized queue](kernel/transport/virtio-block.t). A used entry
contains a [chain identifier and length](knowledge/common/driver-frameworks.md#lk-driver-block-004--associating-split-queue-completions).
The port recovers the sector and reader ticket from its retained
command. The owner tags observations with the device, lifetime,
configuration generation and full submission ordinal. Reusing the
same head or wrapping a 16-bit index never resets that ordinal.
The wrap tests check the slot and index arithmetic directly, without
running thousands of transfers. The full ordinal is local to the
owner. It cannot authenticate a device response.

The [combined comparison](tools/device-tree/test_virtio_root.py)
keeps one port from identification through the primary ext4 read.
The synthetic owner supplies the returned length, slot, head and
bytes separately from the expected command frames.

| Ordinal | Slot | Reader ticket | Expected sector | Writable bytes including status |
| ---: | ---: | ---: | --- | ---: |
| 1 | 0 | 55 | Identity inquiry | 21 |
| 2 | 1 | 1 | 0, protective MBR | 513 |
| 3 | 2 | 2 | 1, primary GPT header | 513 |
| 4 | 3 | 3 | 2, four partition entries | 513 |
| 5 | 4 | 11 | 6146, first half of the ext4 record | 513 |
| 6 | 5 | 11 | 6147, second half | 513 |

Both ext4 transfers use ticket 11. An observation bearing ordinal 5
leaves submission 6 pending even if the slot, index, head and count
match. A length of 512 for submission 6 stops admission. The
[reader](kernel/drivers/block-read.t) returns an invalid reply and
discards the first 512 bytes. In the successful case the combined
record yields preliminary geometry and the port returns to idle.

The [port cases](tools/device-tree/test_virtio_port.py) also cover a
cancelled second transfer. Its cancellation carries an absolute byte
position, so a delayed cancellation for the first transfer cannot
discard the second. Closing a port drops an unconsumed reply. The
owner must confirm request handling, quiescence and reclamation for
the current submission before it can retire that port.

One new case initially admitted a 1536-byte logical block through a
directly supplied layout. That size divided the capacity but failed
the configuration reader's power-of-two rule. The port now repeats
that check, preserving the 512-byte and 4096-byte controls.

All 65 hosted cases passed on the revised source under the 512 MiB
cap with swap disabled. They cover 16 port cases, three board cases,
three session cases, 15 configuration cases, ten message cases and
18 reader cases. Each compared directory and file interpretation
with hosted x86-64 at `-O0` and `-O2`, including artifact identity.
The [reader comparison](tools/device-tree/test_block_read.py) also
checks the two saved Linux inventories as data.
The [two compiler tests](../src/topal-compiler/src/systems_word_predicate.rs)
also verified the allocation bounds and LLVM for `block-range?`
and `transfer-fits?` against the updated modules under 1455 MiB.
Those isolated predicates leave the rest of the queue unqualified
for freestanding execution.

The initial hosted caller exposed two limits. The interpreter rejected
a parameter pairing a cursor with a command, and the compiler rejected
a nested optional publication result. The queue uses named `Order` and
`Publication` unions. These forms passed across all four modes. This
change does not extend the language or the supported tool subsets.

High-risk self-review covered the original command, ordinal and
reader identities, index wrap, cancellation and three independent
drain conditions. These [hosted checks](tools/device-tree/README.md#check-one-split-queue-across-requests)
use immutable values. The provider still has to serialize updates,
order publication and device access, manage the buffers, establish
quiescence and revoke old state. No disk, image, VM or device was
used. Boot and native queue operation remain open.

## Compiling the whole-block limit

TK-DEC-795 checks `transfer-limit` from the complete
[queue source](kernel/transport/virtio-config.t) over four unsigned
64-bit arguments. The [count analysis](../src/topal-compiler/src/systems_word_count.rs)
uses [both minima](#bounding-the-smaller-operand) and the zero test
on the block size. Excluding zero from a nonnegative range leaves
only positive divisors. A range spanning both signs cannot support
that inference. For nonnegative `n`,
`n % d` lies between zero and `n` inclusive for any nonzero `d`.
The result of subtracting it lies in that same interval.

The [compiler tests](tools/device-tree/README.md#check-virtio-configuration-and-readiness)
check the unsigned conversion at both ends. Adding the difference
between the largest word and 4294967279 to the limit is safe.
Adding one more fails. The proof also rejects a signed dividend
that can be negative, another local's remainder, an unproven divisor
and an increment of a potentially full word.

| Temporary storage | Bytes |
| --- | ---: |
| Header and four input conversions | 128 |
| Reserve one writable status byte | 256 |
| Check that a complete block fits | 960 |
| Recompute the full 128-bit product | 320 |
| Remainder at 64 bits, 349 allocations of 32 bytes | 11168 |
| Subtract the remainder | 256 |
| Total | 13088 |

Nine count tests and the transfer predicate passed under 1455 MiB
with swap disabled. LLVM verified the x86-64 module before and
after dead code elimination. High-risk self-review covered local
identity, zero exclusion, signed inputs and charging arithmetic at
its original width. The result covers allocation and IR only.
Stack bounds, linkage and execution in the kernel remain open.

## Bounding the smaller operand

TK-DEC-794 extends the [isolated count analysis](../src/topal-compiler/src/systems_word_count.rs)
used for [file reads](step-4-proc-directory.md#compiling-the-shared-read-count).
On the true arm of `x < y`, cap `x` at the upper bound of `y`
minus one. On the false arm, cap `y` at the inclusive upper bound
of `x`. Apply a tighter bound only to the smaller local and retain
the original interval if the intersection is empty. Check both
arms and charge the full product before selecting either value.

Both orders of a 128-bit product and the chain limit passed LLVM
verification. Each uses at most 320 bytes for the multiplication.
Reversing the comparison fails the unsigned result check in both
orders. The equality case rejects a sum one past the largest word.
All seven count checks and the transfer predicate passed under
1455 MiB. High-risk self-review covered the inclusive endpoint,
immutable identities, cache inputs and isolation from the published
profiles. This check alone does not establish a bound for rounding.

## Choosing the largest whole transfer

TK-DEC-793 uses [one calculation](kernel/transport/virtio-config.t)
for the maximum reported by the queue and retained by the session.
The [19 examples](tools/device-tree/test_virtio_config.py) compare
rounding the tightest byte budget with counting whole blocks in
each budget separately. Six 300-byte segments allow 1536 bytes.
With 1024 writable bytes only 512 fit after reserving status.
One more writable byte raises the limit to 1024. With full-width
segment and slot counts, the chain limit still caps one-byte units
at 4294967279 bytes.

Topal lint and ten configuration tests passed under 512 MiB with
swap disabled. Both interpreters and hosted x86-64 at `-O0` and
`-O2` agreed on the limit, fit, queue, budget, chain, storage,
activation, readback, segments and logical sizes. High-risk
self-review checked that admission still needs a 20-byte identity
segment, that zero means no complete block and that a negative slot
count cannot cancel a negative segment size. These checks use
synthetic values and perform no device access.

## Deriving the disk session

[TK-DEC-522 to 525](design/root-block.md#tk-virtio-config-001)
derive a disk session from a negotiated feature selection, a
consistent set of configuration words and two queue observations.
The [manifest](labs/qemu/x86_64/manifest.json) specifies one queue
with 256 entries. The feature words, configuration revision, transfer
limits and replies in these checks are invented. Neither saved boot
inventory establishes the negotiated values.

The [configuration module](kernel/transport/virtio-config.t)
selects only the [supported features](knowledge/common/driver-frameworks.md#lk-driver-block-003--negotiating-a-storage-session).
The [configuration tests](tools/device-tree/test_virtio_config.py)
vary all 32 low feature bits one at a time and cover all eight
layouts of the three optional fields. A disabled or missing feature
cannot justify a read of its field. A changed PCI counter, including
255 followed by zero, discards both halves of capacity and every
optional value. A stale lifetime cannot be repaired by an equal
counter. At activation the driver must observe queue enablement
and then readiness with the same device, lifetime, counter, queue
index and depth.

The [session tests](tools/device-tree/test_virtio_session.py)
connect those observations to identity, Q35 selection and reads.
All 15 configuration cases, three session cases, two board cases
and ten message regressions passed in both interpreter modes and
hosted x86-64 at `-O0` and `-O2` under 512 MiB with swap disabled.

| Logical bytes | Effective segment size | Writable space | Read limit | Observed selection |
| ---: | ---: | ---: | ---: | --- |
| 512 | 512 | 1025 | 1024 | Two segments at sectors 4097 and 4098 supply five requested bytes |
| 4096 | 1024 | 8193 | 4096 | Four segments cover one logical block at sector zero |
| 512 | 4096 | 513 | 512 | Five separate transfers locate and read the primary ext4 record |

The last row uses the [combined comparison](tools/device-tree/test_virtio_root.py).
The available space limits each transfer to one sector after reserving
the status byte. Changing the counter between enablement and readiness
withholds the session. Even an earlier valid serial then yields no
root disk.

The [isolated compiler test](../src/topal-compiler/src/systems_word_predicate.rs)
verifies the same `transfer-fits?` predicate over four unsigned 64-bit
inputs. Its segment product can need 128 bits. The two byte sums count
the status in writable space and the header plus status in the entire
chain. The [numeric runtime](../spec/systems-profile.md#topal-systems-numeric-runtime-001--owned-temporary-numeric-runtime)
bound is 960 bytes for evaluation, 96 for four arguments and 32 for
the header, totaling 1088 bytes. The two compiler tests verified LLVM
under the approved 1455 MiB cap. They leave publication and execution
of a freestanding driver open.

High-risk self-review covered feature gating, lifetime and revision
mix-ups, arithmetic, segmentation and ordering of the two confirmations.
The [hosted checks](tools/device-tree/README.md#check-virtio-configuration-and-readiness)
use source values only. Live discovery, transaction ordering, actual
buffer reservations, reset, cancellation and device access still need
an owning driver. The checks never opened a disk or started a VM.

## Virtio read and identity messages

[TK-DEC-518 to 521](design/root-block.md#tk-virtio-message-001)
connect the [modern split queue message format](knowledge/common/driver-frameworks.md#lk-driver-block-002--read-and-identity-messages)
to the byte reader and Q35 selector. The [transport](kernel/transport/virtio-block.t)
returns the owner's private key, the 16 header bytes and the required
writable length. Only the header would go to the device as input.

| Request | Sector | Writable data bytes | Status offset in writable bytes |
| --- | ---: | ---: | ---: |
| Identify | 0 | 20 | 20 |
| Read a sector | 0 or later | 512 | 512 |
| Read one 4096-byte logical block | Multiple of 8 | 4096 | 4096 |

The [message tests](tools/device-tree/test_virtio_message.py)
compare all header bytes, including a sector with eight distinct
octets. A short capacity, stale generation or misaligned transfer
produces no command. A different completion key leaves the read
pending. A matching key with a short used length fails even if the
copied list includes a zero at the status position. An I/O error
after a successful piece yields no prefix. The identity tests cover
the initial buffer, empty through full-width serials, broken padding,
unsupported operation and confusion with a sector-zero read.

In the [combined comparison](tools/device-tree/test_virtio_root.py),
ticket 55 identifies the synthetic disk. The [board binding](kernel/arch/x86_64/board/q35-root.t)
checks that ticket, the device generation, the serial and the PCI
location. It retains one session for the disk and the partition.
Three replies for sectors 0, 1 and 2 supply the protective record,
header and four GPT slots. Slot one covers sectors 6144 through
10239. The ext4 request at offset 1024 then selects sectors 6146
and 6147. Reporting 512 used bytes for the second 513-byte reply
withholds the primary. With both returns complete, the preliminary
geometry is 512 blocks of 4096 bytes at partition base 3145728.

The [12 new cases](tools/device-tree/README.md#check-virtio-read-and-identity-messages)
and eight existing board and transport cases passed in both
interpreter modes and hosted x86-64 at `-O0` and `-O2` under
512 MiB with swap disabled. The implementation uses flat parameter
patterns and compares present keys after matching the optional
value. The native compiler rejected direct optional tuple equality.
The combined fixture also exposed an unsupported fold over rows
with a GPT state and an unbound session inside a function. It now
passes the session explicitly through three named reads. All inputs
and expected outcomes are synthetic.

High-risk self-review covered range units, status placement, stale
returns, serial padding and preservation of the session. These checks
do not establish live queue ownership. A driver still needs to
negotiate a session, initialize and reclaim its buffers, serialize
completion and handle cancellation and reset. No disk, image, VM or
mount was used. Distribution boot remains unverified.

## Discovering the root partition

The [reference configuration](labs/qemu/x86_64/reference-kernel.config)
enables EFI partition support. Both Linux inventories show slots
1, 14 and 15. The distribution command line also uses a partition
GUID. The [GPT contract](knowledge/common/driver-frameworks.md#lk-driver-gpt-001--locating-the-root-partition)
explains the numbering and units. The following comparisons use
invented tables. They leave the actual image layout unverified.

[TK-DEC-514](design/root-block.md#tk-gpt-read-001) computes
[CRC-32](kernel/checksums/crc32.t) with a fresh seed of zero.
The [comparison](tools/device-tree/test_crc32.py) checks the
standard `123456789` vector, invalid values, split updates and all
40 input and register bits against an independent calculation.
Continuing the checksum across 32 zero-filled pages gave the same
result as a single calculation over 16384 bytes.

TK-DEC-515 first checks the protective MBR, including a protective
entry in the fourth slot and an obsolete size. Hybrid and duplicate
protective entries fail. The [header cases](tools/device-tree/test_gpt.py)
recalculate both valid and invalid layouts with a correct header
checksum. A 128-slot primary array starting at logical block 2
can end just before block 34 on a 512-byte disk, or block 6
on a 4096-byte disk. Moving usable space one block earlier fails.
The alternate end must also leave room for its array and header.

TK-DEC-516 sends the [reader](kernel/drivers/gpt.t) five slots in
two pieces. The [cases](tools/device-tree/test_gpt_read.py)
require a 512-byte read at offset 2048 and a 128-byte read at
2560. No result is available after the first piece. Slot 2 is
unused. Slot 5 spans exactly one block. The reader rejects an
overlap between slots 3 and 5 even when selecting slot 1. Changing
the last byte of slot 5 without updating the checksum withholds
slot 1 too. Reusing an earlier ticket, changing the region or
returning a malformed final piece cannot complete the operation.

The first file caller omitted a direct reference to the checksum
dependency. An explicit one-byte control selects it in both
interpreter modes. The compiler also rejected equality on a nested
optional request. Matching presence and comparing the disk and read
tuples separately preserves every field.

### From a board observation to ext4

TK-DEC-517 ties the [Q35 selector](kernel/arch/x86_64/board/q35-root.t)
to discovery. It checks the original device, generation, capacity,
block size and transfer limit when consuming the result. The seed
device, a different slot or changed session cannot supply the root.

The [board cases](tools/device-tree/test_gpt_root.py) use a 128-slot
array with four occupied slots, including the last. The 512-byte
layout uses 34 transfers and the 4096-byte layout uses six. Each
transfer goes through the byte reader and virtio conversion. The
fixture supplies the expected sector and length independently.

| Logical bytes | Root blocks, inclusive | Start sector | Sector count | Byte base | Byte length |
| ---: | --- | ---: | ---: | ---: | ---: |
| 512 | 2048 through 6143 | 2048 | 4096 | 1048576 | 2097152 |
| 4096 | 256 through 767 | 2048 | 4096 | 1048576 | 2097152 |

The [combined case](tools/device-tree/test_gpt_ext4.py) moved the
root to sectors 4096 through 8191. The [ext4 reader](kernel/filesystems/ext4.t)
requested 1024 bytes at offset 1024. The first transfer at sector
4098 left the primary record unavailable. The second at 4099
completed the read. The decoder reported 512 filesystem blocks of
4096 bytes each on the partition at byte 2097152. Substituting
the whole disk for that partition withheld the observation.

### Cost and verification

Two comparisons ended with code 241 after the interpreter checks
and `-O0` artifact check. Neither recorded a compiled answer. The
cause remains unknown. The [mock checks](tools/device-tree/README.md#check-when-the-comparison-stops)
confirmed that an unsuccessful application result stops the runner
before the next profile.

The first case grouped three 4096-byte headers. Each now runs in
its own application with shared zero padding. The second case
covered the complete 4096-byte board path. Review of the [compiler
runtime](../src/topal-compiler/src/runtime/list_int_range_selection.ll)
showed that each field selection walked the whole input, even for
a short field. The revised reader decodes header fields from a
92-byte prefix and checks the reserved remainder separately. It
scans the type GUIDs in one pass over each array page, retaining
only the 32 location and identity bytes of occupied slots for
decoding. All 16384 bytes still contribute to the checksum.
The complete board comparison passed without changing the inputs,
resource limits or timeout.

High-risk self-review covered read identity, entry order, bounds,
GUID uniqueness, overlap, checksum coverage and conversion to
512-byte sectors. The storage owner must still bound slot counts,
keep the view stable, serialize requests and assign fresh tickets.
These synthetic observations provide no live device, partition
repair, hybrid layout support, filesystem mount or guest boot.

All [20 new cases](tools/device-tree/README.md#check-primary-gpt-discovery)
passed in stages under the 512 MiB wrapper with swap disabled.
The directory and file interpreter results agreed with the expected
answers. Both hosted x86-64 profiles passed the build, artifact
and result checks. Five regressions passed too, covering the board
selection, bound partition reads and both ext4 primary transfers.
The two runner mock tests passed separately.

## Following one read

The [byte reader](kernel/drivers/block-read.t) admits only an in-range
request with room for its result. The [virtio conversion](kernel/transport/virtio-block.t)
uses the [protocol sector](knowledge/common/driver-frameworks.md#lk-driver-block-001--partition-reads-over-modern-virtio).
For an invented partition starting at sector 2048 and a 512-byte
transfer limit, a request for five bytes at offset 510 takes two replies.

| Reply | Absolute byte start | Sector | Bytes kept | Visible result |
| --- | ---: | ---: | --- | --- |
| First | 1048576 | 2048 | 11, 12 | Pending |
| Second | 1049088 | 2049 | 13, 14, 15 | 11, 12, 13, 14, 15 |

Changing any request field leaves the original transfer pending. A
matching I/O error terminates it without returning a prefix. A missing
status, short success or invalid octet yields no bytes. The three-part
comparison returns the original relative start of seven and length of
fourteen after skipping the initial padding and trimming the final part.

The first hosted build rejected a remainder expression because the
nonzero divisor check occurred in another function. Keeping the proof
beside the operation resolved the mismatch. The first sector conversion
also needed a local projection of the integer division pair.

The [isolated compiler test](../src/topal-compiler/src/systems_word_predicate.rs)
verified the LLVM for `block-range?` under
[TOPAL-SYSTEMS-NUMERIC-RUNTIME-001](../spec/systems-profile.md#topal-systems-numeric-runtime-001--owned-temporary-numeric-runtime).
Two unsigned 64-bit inputs can require a 65-bit sum. The compiler
reported 320 bytes for source evaluation, 72 for three arguments and
32 for the header, or 424 bytes in all. This check covers one predicate
on x86-64. It does not publish or execute a freestanding reader.

## Primary ext4 record

The layout decoder shares a 340-byte prefix for its field reads.
The last field it needs is the high block count at offsets 336
through 339. An otherwise ordinary header with only byte 339 set
to one exceeds the partition. Losing that last byte would turn the
rejection into an apparent fit. The [wide count case](tools/device-tree/test_ext4.py)
checks this boundary and a valid high count on a larger partition.
The complete 1024-byte record still supplies octet validation,
the algorithm, checksum, seed and reserved inode numbers.

The [filesystem comparison](tools/device-tree/test_ext4.py) sends the
[primary read](kernel/filesystems/ext4.t) through the board, partition
and transfer modules. With 512-byte logical blocks the two reads start
at sectors 2050 and 2051. With 4096-byte logical blocks one read starts
at sector 2048 and only bytes 1024 through 2047 reach the decoder.
Both return a preliminary layout of 512 blocks of 4096 bytes each,
four groups, 64 inodes per group, 256-byte inodes and 64-byte group
descriptors. The supplied records differ in device geometry. Returning
the right bytes for the wrong region, range or ticket gives no layout.

The [field checks](knowledge/common/kernel-design.md#lk-core-ext4-001--primary-ext4-geometry)
include the original inode layout, a partial last group and a 64-bit
block count. Setting a high count without its feature leaves the low
count unchanged. A different signature, inconsistent dimensions and
a bigalloc layout give separate outcomes. No checksum, feature
compatibility or journal decision follows from the reported geometry.

## Validation and remaining work

The first grouped run stopped with exit code 241 during `test_groups`
after five passing cases. Its report does not identify the cause or
the last tool in that case. The field comparisons now use at most
three complete records in each fresh application. All six group rows
and all six inode and descriptor rows passed in these batches. The
original six-record application remains unverified.

All [18 reader and nine filesystem cases](tools/device-tree/README.md#check-a-root-partition-read)
passed with the same 512 MiB budget and swap disabled. Each comparison
ran through the directory and file interpreters and hosted x86-64
compiler at `-O0` and `-O2`. The isolated compiler test passed against
the final reader with the approved 1455 MiB cap, swap disabled. The
changed Rust file passed its formatting check.

I treated the change as high risk and reviewed unit conversion, end
bounds, stale completions, visibility after failure, provenance and
feature-dependent widths. This was self-review. Live partition
discovery, transport and buffer ownership, cancellation, metadata
integrity, filesystem recovery, writes and mounting remain open.
The [private diagnostic](step-4-status.md#diagnostic-handoff) remains
paused. The comparison depends on no outputs from that operation.

## Primary checksum and metadata seed

TK-DEC-456 through TK-DEC-458 add [integrity checks](design/root-block.md#tk-ext4-checksum-001)
to the [primary reader](kernel/filesystems/ext4.t). The
[Topal fold](kernel/checksums/crc32c.t) matched a separate
[polynomial division](tools/device-tree/test_crc32c.py) for all 32
register bits and eight input bits tested individually, the initial
register, split messages and a 1020-byte sample. The raw residue for
`123456789` from all ones was `0x1CF96D7C`. Invalid octets and initial
values outside the unsigned 32-bit range gave no result.

The [synthetic records](tools/device-tree/test_ext4_integrity.py)
separate the primary calculation from the seed for later metadata.

| Input | Observation |
| --- | --- |
| Valid checksum, UUID `00112233445566778899aabbccddeeff`, explicit seed feature clear | Seed `0xB720167D` even with a nonzero value in the unused field |
| Explicit seed feature set | Preserved `0x89ABCDEF` and zero in separate records |
| Changed seed field, last covered byte or stored checksum | Checksum mismatch |
| Unrecognized algorithm with the checksum feature set | Unknown algorithm |
| Valid checksum for a filesystem exceeding its partition | Invalid geometry |
| Only the first sector delivered, or a stale generation | No primary record |
| Both sectors 2050 and 2051 delivered to the matching request | Geometry, source and UUID-derived seed together |

All [four CRC and ten integrity cases](tools/device-tree/README.md#check-the-primary-checksum-and-metadata-seed)
and the [nine geometry cases](tools/device-tree/README.md#check-a-root-partition-read)
passed in both interpreter modes and both hosted compiler profiles
with a 512 MiB limit and swap disabled. The checks used synthetic
data throughout. The earlier six-record run remains unexplained.

I treated this as high risk and reviewed byte order, checksum coverage,
error precedence, reuse of the delivered bytes and explicit zero handling.
This was self-review. A checksum match cannot establish provenance.
Live I/O, checks on further metadata, recovery and mounting are open.
The [private diagnostic](step-4-status.md#diagnostic-handoff) stays paused.

## Ordinary group descriptors

TK-DEC-459 through TK-DEC-461 use the [primary observation](#primary-checksum-and-metadata-seed)
to select and verify one [group descriptor](design/root-block.md#tk-ext4-descriptor-001).
The [cases](tools/device-tree/README.md#check-a-group-descriptor) use
invented bytes. A large group index costs no simulated disk allocation.

| Geometry or input | Observed outcome |
| --- | --- |
| 1024-byte blocks and 32-byte descriptors | Groups 0 and 2 start at bytes 2048 and 2112 |
| 4096-byte blocks and 64-byte descriptors | Group 63 starts at 8128, group 64 at 8192 |
| First record fits but the second ends past the filesystem | Primary geometry retained, no read even for group 0 |
| META_BG | No read and an unsupported layout on attempted interpretation |
| Wrong region, ticket, offset, count, length or octet domain | No descriptor |
| Changed group number, seed, covered byte or checksum | Checksum mismatch |
| Group `0x01020304` | Matched the independent little-endian prefix and polynomial calculation |

For group 1 on the synthetic Q35 partition, the primary arrived from
sectors 2050 and 2051 under ticket 11. The [reader](kernel/drivers/block-read.t)
selected sector 2056 under ticket 12. It returned 64 bytes at relative
offset 4160. Only bytes 64 through 127 of the sector reached the
[descriptor calculation](kernel/filesystems/ext4.t). The retained
record still includes the original checksum. Pending and failed reads
and delivery to the primary ticket returned no descriptor.

The interpreter rejected a nested parameter pattern. Separating the
parameter groups resolved that error. A missing-delivery fixture
needed an explicit optional type. The corrected 13 descriptor cases
passed in both interpreter modes and both hosted compiler profiles
with a 512 MiB limit. Five shared reader cases also passed under the
same limit (refusal, board, combined, delivery and middle). The
isolated compiler test verified the block range calculation with the
updated reader at 1455 MiB. Both budgets disabled swap.

I treated the change as high risk and reviewed placement, range
matching, checksum width, zero substitution and preservation of the
source record. This was self-review. Live transport, validation of
bitmap and inode table locations, journal state, feature compatibility
and mounting remain open. No disk image or VM was used. The
[private diagnostic](step-4-status.md#diagnostic-handoff) stays paused.

## Selecting the root inode

TK-DEC-462 through TK-DEC-465 carry a [verified descriptor](#ordinary-group-descriptors)
through [table checks and inode selection](design/root-block.md#tk-ext4-inode-001).
The [cases](tools/device-tree/README.md#check-the-inode-table-and-root-directory)
use invented records, including the primary, group descriptor and
inode. The reference checksums use the separate polynomial division
in [test_crc32c.py](tools/device-tree/test_crc32c.py).

The ordinary 4096-byte layout holds 64 inodes of 256 bytes in four
blocks. The table can start at block 124 in the first 128-block group.
Starting at 125 crosses the boundary. The reader also rejected overlap
with either bitmap, the primary, descriptors and reserved space. A
nonzero high word on the table pointer moved the synthetic table
beyond the partition. The flexible layout admitted a table outside
its own group and still rejected one past the filesystem end. An
uninitialized group and a different creator gave no usable table.

| Observation | Result |
| --- | --- |
| Group 0, table at block 8 | Inodes 1, 2 and 64 at relative bytes 32768, 33024 and 48896 |
| Group 1, table at block 136 | Inodes 65 and 128 at bytes 557056 and 573184 |
| Wrong source, stale ticket, mismatched offset or extent, non-octet input | No inode |
| Incorrect number at a matching location, changed generation, wrong seed or changed last byte | Checksum mismatch |
| 256-byte slots with extension sizes 4 and 128 | Both checksum halves checked |
| Extension sizes 6 and 132 | Rejected before checksum comparison |
| 128-byte slot or zero extension | Only low checksum compared, all other slot bytes covered |

For the synthetic Q35 volume, the [reader](kernel/filesystems/ext4.t)
received the primary in sectors 2050 and 2051 under ticket 11 and
group zero in sector 2056 under ticket 12. Ticket 13 selected the
second half of sector 2112. The resulting directory observation
retains inode 2 and reports mode `040755`, two links, 4096 bytes
and eight sectors. The prior ticket and a failed final transfer
returned no root. A regular file, a different inode number, a missing
link count, empty data or zero sectors failed the directory checks.
The size and sector tests independently vary the high fields, units
and feature bits.

The first directory caller bound `root`. Both interpreter modes
accepted the fixture and the compiler rejected that name as a duplicate
at `-O0`. The comparison stopped there. Using `read-root` removes
the collision with the [root namespace](../spec/modules.md#topal-namespace-root-001--executable-root-namespace).
This work does not resolve the tool difference or change the language.

Across these stages all 23 inode, 10 primary integrity and 13 descriptor
cases passed. Each used the directory and file interpreters and hosted
compiler at `-O0` and `-O2`, with a 512 MiB cap and swap disabled.
The descriptor suite ran again after the two readers began sharing
the delivery checks. I treated the change as high risk and reviewed
unit conversions, group bounds, overlaps, source and ticket identity,
checksum width and the order of field validation. This was self-review.

The fixtures do not establish allocation, block mapping or directory
contents. Live I/O, journal recovery, supported features, ownership
and mounting remain open. No disk image or VM was used and the
[private diagnostic](step-4-status.md#diagnostic-handoff) stays paused.

## Checking root allocation

TK-DEC-466 through TK-DEC-468 use the [bitmap](knowledge/common/kernel-design.md#lk-core-ext4-005--inode-allocation-bitmap)
from the [same descriptor](design/root-block.md#tk-ext4-allocation-001)
that supplied the inode table. The bitmap check for 64 slots covers
eight bytes. For `82 01 00 00 00 00 00 80` and seed `0xB720167D`,
independent reflected CRC and the polynomial division in the fixture
gave `0xCBF758E3`. A 32-byte descriptor carries `0x58E3`. A 64-byte
descriptor must match both halves.

The first compact comparison failed because the fixture started from
all ones. I corrected the fixture and both single-bit rejection cases
to use the filesystem seed. The explicit zero seed case also passed.
The comparison refuses a table with a partial final bitmap byte.
This leaves such layouts unsupported.

| Synthetic observation | Allocation answer | Slot read |
| --- | --- | --- |
| Missing or failed verification | Unknown | None |
| Outside the current group | Unknown | None |
| Matching checksum, bit clear | Free | None |
| Matching checksum, bit set | Allocated | Requires fresh ticket and enough space |

The [two board cases](tools/device-tree/README.md#check-a-root-allocation)
reuse the [primary and group reads](#selecting-the-root-inode).
Both request sector 2072 under ticket 13. Only the set bit permits
a request at sector 2112 under ticket 14. The [reader](kernel/filesystems/ext4.t)
preserves the checked bitmap with the resulting directory. With
a clear bit, even an independently supplied complete matching inode
produces no root entry. Tests also check the second group's numbering
and the transition between adjacent bitmap bytes.

A missing bitmap returned an unknown answer. With a verified, set
bit, an ordinary file passed the inode check and failed the directory
check. A changed inode checksum also yielded no root. The interpreter
rejected `Optional (InodeMap, Root)` as an unsupported result type.
The reader now uses the explicit `RootEntry` union to preserve both
observations on success. No language rule or tool changed.

Across these stages all 17 allocation cases and the three repeated
inode cases (board, bounds, generation) passed in both interpreter
modes and both hosted compiler profiles under the 512 MiB limit with
swap disabled. This was a high-risk self-review of bit order, width,
checksum input, provenance and ticket reuse. Live reads, allocation
of data blocks, directory contents, recovery, ownership and mounting
remain open. The [private diagnostic](step-4-status.md#diagnostic-handoff)
stays paused. No disk image or VM was used.

## Checking external extent branches

The [structural decoder](kernel/filesystems/ext4-extents.t) checks
the [whole index](design/root-block.md#tk-ext4-external-tree-001)
before it exposes a child. In one synthetic inode, keys 3 and 9
selected child blocks 32 and 20 in that order. Both blocks were
reserved before either could be requested. A repeated second address
invalidated both requests. A separate depth-five example kept the
high 16 bits of the last possible 48-bit block number.

The [leaf comparison](tools/device-tree/test_ext4_tree.py) supplied
two initialized runs and an unwritten run. All three occupied
physical space. Only two entered the file map. Crossing the parent's
logical end by one block, overlapping a prior allocation or changing
the first key withheld the entire result.

The interpreter resolved the first Boolean name `root` as a scope.
With `at-root` the header tuple contained the expected Boolean. The
compiler declined an optional pair of lists for the leaf. The named
leaf alternatives now distinguish invalid input from an empty map.
All [three structural comparisons](tools/device-tree/README.md#check-external-extent-nodes)
and the 17 existing inode and file comparisons passed both interpreter
modes and the hosted x86-64 builds, manifests and exact results at
`-O0` and `-O2` under 512 MiB. These checks cover the contents of
nodes, without any disk, allocation or checksum evidence.

### Walking the complete external tree

[TK-DEC-670](design/root-block.md#tk-ext4-external-tree-001) keeps
the [walk](kernel/filesystems/ext4-tree.t) separate from the owner
of each transfer. Two branches requested blocks 32, 45, 39, 20
and 41 in that order. The first four replies exposed neither runs
nor allocation ranges. The fifth exposed all six initialized runs
in logical order. The unwritten run at blocks 80 and 81 stayed
reserved. A sixth reply invalidated the result.

The [comparisons](tools/device-tree/test_ext4_tree.py) used 1,024-byte
blocks with full and reduced capacities. Changing the last unused
slot or the checksum failed. A change after the checksum passed.
An out-of-range byte even in that padding failed. The 42 receipt,
sibling and descendant cases also checked every request field, a
wrong seed, a cycle, a reused sibling address, a stale final leaf
and a failed attempt to resume after rejection.

The first caller did not select both dependencies in every mode.
It now compares a seeded CRC and the inode-only decision directly.
The compiler declined concatenating the larger rows and capturing
functions in the status helper. Ordered appends and direct calls
preserved the expected results. All four methods passed directory
and file interpretation, hosted x86-64 builds, manifests and exact
answers at `-O0` and `-O2` under 512 MiB. The supplied blocks were
synthetic. This walk alone cannot establish bitmap allocation or
a stable filesystem view.

### Reading an indexed regular file

The [indexed reader](kernel/filesystems/ext4.t) applies
[TK-DEC-671](design/root-block.md#tk-ext4-indexed-file-001) to an
ordinary verified member. It gets the seed, root and local group
geometry from the same inode and descriptor used by the direct
reader. The owner retains the pending children and file request.
It checks each [allocation](#mapping-root-data) before asking for
the corresponding node. Only a complete tree supplies the ordinary
file cursor. The cursor keeps every earlier ticket.

The [member comparison](tools/device-tree/test_ext4_indexed_file.py)
read inode 13 at ticket 17. Tickets 18 and 19 selected the bitmap
and node 32. Neither ticket could be reused for data. Tickets 20
and 21 selected the bitmap and data block 30. A request at offset
one for ten bytes returned `bcde` from the five-byte file.

A second file used two leaves. Its first read began at 1,022.
Until the second leaf arrived even the leading hole produced no
bytes. Substituting the first leaf for the second invalidated the
walk. With both correct leaves the first piece supplied two zeros.
Only fresh tickets 22 and 23 obtained the following `abcd`.
The end of the six-byte request produced an empty piece at 1,028.

Six checksummed inodes pointed at the descriptor area, either
bitmap, the inode table, directory data or the first block beyond
the group. All six supplied the expected target metadata. None
issued a bitmap request. A free node, stale ticket, wrong device
generation, short block, changed offset, wrong inode seed and
overlapping data also withheld delivery.

The interpreter needed explicit destructuring for the member state.
The compiler declined an intermediate optional tuple. The file
owner now passes a matched receipt directly to the shared comparison.
The sparse example also needed a distinct binding for its second
leaf. All [five indexed methods](tools/device-tree/README.md#check-an-indexed-file-read)
passed both interpreter modes, hosted x86-64 builds, manifests and
exact answers at `-O0` and `-O2` under 512 MiB. The seven tree
methods, 17 inode map methods and original partial file read also
passed. Topal lint passed on all three filesystem modules.

These are synthetic local-group observations. Live device ownership,
external directory maps, multi-group allocation and ELF sizing for
indexed files remain open. The [seek comparison](#seeking-on-an-indexed-file-before-reading)
uses a separate map request.

### Scheduling an indexed VFS window

[TK-DEC-672](design/root-block.md#tk-ext4-indexed-file-001) shares
the finished file step with the [ordinary loader](kernel/filesystems/ext4.t).
The index scheduler takes a verified VFS window and the ticket grant.
It consumes one ticket per accepted bitmap or node. Once the last
node passes, the file loader receives the same cursor and unused
capacity. The caller takes that load when there is no further index
request. Later index reports cannot consume a file data ticket.

The [six-module comparison](tools/device-tree/README.md#schedule-an-indexed-vfs-read)
opened a synthetic 1,027-byte member and asked for ten bytes at
1,022. The [VFS](kernel/vfs/immutable-file.t) requested five bytes.
Tickets 18 and 19 covered the bitmap and node 32. The first piece
held two zeros. The VFS withheld delivery and requested the last
three bytes at 1,024. The original grant had two remaining tickets.
Those covered the bitmap and block 30. After both pieces matched,
the file load completed. A separate exact copy receipt published
the two zeros and `abc`. The positional read left the shared offset
at zero.

The [grant cases](tools/device-tree/test_ext4_indexed_file.py)
checked 22 answers. Waiting preserved both selections. An exhausted
grant, stale generation or crossed reply left no usable load.
Contradictory or missing delivery reported a read failure. A later
receipt could not reverse cancellation.

Both scheduled methods passed directory and file interpretation,
hosted x86-64 builds, manifests and exact results at `-O0` and
`-O2` under 512 MiB. The five direct cases also passed with the
shared step. This covers one member and a synthetic copy receipt.

### Keeping the open description through the index walk

[TK-DEC-673](design/root-block.md#tk-ext4-open-load-001) starts
from the retained open and [VFS provider request](kernel/vfs/immutable-file.t).
The [owner](kernel/filesystems/ext4.t) chooses a decoder for
the member. A depth-zero leaf goes straight to the file load.
For an index, the original description and byte interval stay
with every bitmap and node request through the handoff.

In the [binding comparison](tools/device-tree/test_ext4_indexed_file.py)
two opens requested identical bytes from inode 13. Only the matching
open could start each walk. Waiting for the bitmap and node preserved
the identity. After the data arrived, a direct receipt failed. Changing
the description, starting offset or length in the provider receipt
withheld confirmation. The matching receipt completed the load.
The leaf control used an empty grant for two zeros, then checked
that a separate initialized request started at the allocation bitmap.

The [VFS exchange](tools/device-tree/README.md#schedule-a-read-from-an-open-member)
clipped ten bytes at 1,022 to five. Both pieces kept the key
`(1, 1022, 5)`. The partial call offered neither another initial
request nor a transfer. After the second piece the VFS accepted
the five synthetic bytes. Its copy outcome still named reference
`(1, 1)`, offset 1,022 and the original count of ten.

The three new cases and the two scheduled controls passed both
interpreter modes and hosted x86-64 at `-O0` and `-O2` under
512 MiB with checked manifests. The existing inode-only open
comparison passed separately. Program storage budgets and live
application delivery remain open.

### Reading again from the same verified map

[TK-DEC-674](design/root-block.md#tk-ext4-file-series-001) keeps
the member and its complete map together when the [file owner](kernel/filesystems/ext4.t)
accepts the last piece. A subsequent window uses the first unused
ticket and the original lookup exclusions. It gets a fresh cursor
and checks allocation again. Only the serialized owner can assure
that the backing is still pinned and unchanged.

The [alias comparison](tools/device-tree/README.md#repeat-a-read-through-an-alias)
used one 5-byte file. Tickets 18 and 19 covered the tree, then
20 and 21 covered the bitmap and data for `ab`. A crossed copy
confirmation left the position at zero. With the exact confirmation
the [VFS](kernel/vfs/immutable-file.t) returned two and the alias
started at two. A request for ten clipped to three. Tickets 22 and
23 covered the same bitmap and data block again. Reusing the first
replies failed. The fresh pair delivered `cde` and exhausted the grant.

A separate grant ended immediately after the index walk. The
[sparse case](tools/device-tree/test_ext4_indexed_file.py) read
two zeros at zero. It could not select initialized storage at
1,024 but supplied three zeros from the unwritten extent at 2,048.
An earlier receipt, stale generation, different description or
request beyond EOF could not advance the read.

Both cases, the split provider read, the two original collection
and series cases and the [private program windows](tools/device-tree/test_ext4_storage.py)
passed both interpreter modes, hosted x86-64 at `-O0` and `-O2`
and manifest checks under 512 MiB. The program control exercises
an inode leaf. Indexed ELF demand and delivery remain open.

### Seeking on an indexed file before reading

[TK-DEC-675](design/root-block.md#tk-ext4-data-ranges-001) separates
preparing an open map from supplying a byte interval. The
[storage owner](kernel/filesystems/ext4.t) accepts the open
description and grant. It decodes a leaf immediately or checks
the allocation and contents of every external node. The
[interval projection](kernel/filesystems/ext4-extents.t) requires
the completed map. The owner checks the cache condition separately.
It can also recover the map from the last accepted collection.

The [storage comparison](tools/device-tree/README.md#check-a-map-before-the-first-read)
prepared a 4,099-byte file. Tickets 18 and 19 covered the bitmap
and node. The answer preserved touching ranges `[0, 1024)` and
`[1024, 2048)` in logical order although the second was earlier
on disk. An unwritten extent and a gap contributed no intervals.
The last run clipped to `[4096, 4099)`. Only the later byte
request spent tickets 20 and 21 on the bitmap and block 34.
The final receipt restored the same map with no tickets left.

An unconfirmed cache condition, incomplete walk, crossed ticket,
missing grant, cancellation or wrong inode checksum seed gave no
map. A zero-length file with a valid leaf gave a present empty
map without tickets.

The [x86-64 descriptor adapter](kernel/arch/x86_64/vfs/descriptor-arguments.t)
received synthetic owner observations for description 5. The
[VFS](kernel/vfs/immutable-file.t) checked the reference and the
adapter checked the result before publication.

| Request | Published value |
| --- | --- |
| `SEEK_HOLE` from 100 | 2,048 |
| `SEEK_DATA` from 2,048 | 4,096 |
| `SEEK_DATA` from 4,099 | −6 |
| `SEEK_HOLE` from 4,096 | 4,099 |

The failed data search preserved 4,096. A sequential request for
ten bytes there selected three and began with bitmap ticket 20.
A crossed decision did not publish. A partial map gave no report.

The [four comparisons](tools/device-tree/test_ext4_indexed_file.py)
passed both interpreter modes, hosted x86-64 at `-O0` and `-O2`,
manifests and exact results under 512 MiB. The direct sparse,
grant, unwritten and alias controls passed again. The original
[inode-only series](tools/device-tree/test_ext4_file_load.py)
also passed with four modules. These checks cover the adapter's
decision over fixed values. Native syscall
delivery, live cache observations, media ownership and multi-group
allocation remain open.

## Reserving group headers

[TK-DEC-681](design/root-block.md#tk-ext4-groups-001) separates the
fixed prefix of each group from movable metadata. The
[28-group fixture](tools/device-tree/test_ext4_groups.py) has 64
blocks per group. With 1 KiB blocks, 28 wide descriptors and three
growth blocks, a group with a copy spends six blocks before its
bitmaps. Groups 0, 1, 3, 5, 7, 9, 25 and 27 have copies. Group 2
starts at block 129 and can use it immediately. With dense copies
and growth disabled its first available block is 132.

A truncated copy in the last group, an invalid index, an unchecked
header, a distributed table and explicit backup positions yielded
no bounds. On a two-group flexible volume, inode 2 was allocated
but the local reader declined a data request. It cannot tell
whether block 25 holds the other group's metadata.

Both interpreter modes, hosted x86-64 at `-O0` and `-O2`, manifest
checks and results passed under 512 MiB. The native compiler required
fixed multipliers in the three power sequences.

## Accounting for movable group metadata

[TK-DEC-682](design/root-block.md#tk-ext4-groups-001) retains the
allocated root and spends one ticket for each additional descriptor.
The [three-group case](tools/device-tree/test_ext4_groups.py)
requested 32 bytes at offsets 2,080 and 2,112 with tickets 15
and 16. The scan became ready only after the second reply. It
reserved blocks 25 through 60 in group zero for the other groups,
including the uninitialized last group's metadata. Ordinary groups
required their own local storage.

The checks rejected duplicate and short grants, a short buffer,
missing, repeated, incomplete and crossed replies, a wrong group
checksum, overlapping objects and a table extending beyond the
volume. In the dense layout one table began at block 128. Group
two's backup begins at 129. The second reply invalidated that
scan despite the table fitting within the volume.

All four comparisons passed both interpreter modes, x86-64 builds,
manifest checks and results at `-O0` and `-O2` under 512 MiB. The
reader carries a named origin through the helpers and uses
`directory` for the stored fields. The interpreter resolved
`root` to a scope. Storage grows linearly with group count.
Pairwise interval checking takes quadratic work. These are bounded
synthetic comparisons, without measured distribution performance.

## Reading a root block in another group

[TK-DEC-683](design/root-block.md#tk-ext4-groups-001) uses the complete
[scan](#accounting-for-movable-group-metadata) to select a bitmap by
the physical data block. In this [three-group fixture](tools/device-tree/test_ext4_groups.py)
the middle group's inode table crosses from block 123 through 138.
Blocks 123 to 128 must be set in the middle bitmap and 129 to 138
in the last bitmap. Both bitmaps themselves reside in group zero.

| Group | Physical interval | Bitmap block | Requested data block | Bit index |
| --- | --- | --- | --- | --- |
| 1 | [65, 129) | 25 | 100 | 35 |
| 2 | [129, 186) | 43 | 154 | 25 |

The last bitmap arrived at byte 44,032 on ticket 17. The subsequent
request was for 1,024 bytes at 157,696 on ticket 18. The existing
[directory decoder](kernel/filesystems/ext4-directory.t) returned
`.`, `..`, `bin` and `shell`. Identical directory bytes delivered at
the bitmap offset supplied no listing.

With recomputed checksums, clearing table block 138 or padding bit
for block 186 invalidated the bitmap. Clearing block 154 instead
reported free storage. Checks also cover a damaged checksum,
incomplete scan, uninitialized bitmap, ticket reuse, changed suffix
and attempts to read a table or an extent ending in a backup.
A bounded fold picks the descriptor because the native compiler
does not support slicing a list of these tuples.

All nine comparisons passed both interpreter modes and both hosted
x86-64 profiles with artifact checks under 512 MiB. Five previous
[block cases](tools/device-tree/test_ext4_blocks.py) and the
[indexed member](tools/device-tree/test_ext4_indexed_file.py)
delivery and free-node controls passed again. These inputs exercise
one grouped directory block. The [continuing walk](#crossing-groups-during-a-directory-walk)
uses the same scan across blocks. The [file reader](#reading-data-with-a-complete-group-scan)
also uses that scan. A live device view and a distribution boot remain open.

## Crossing groups during a directory walk

[TK-DEC-684](design/root-block.md#tk-ext4-iteration-001) keeps one
complete scan for a linear root walk. The [contiguous extent](tools/device-tree/test_ext4_groups.py)
starts at block 128. Block 129 belongs to the next group. Tickets
17 through 20 read blocks 25, 128, 43 and 129, in that order. The
first bitmap describes block 128 at bit 63. The second describes
block 129 at bit zero. Tickets from the original scan, first
bitmap and first data delivery were refused on later requests.

The iterator withheld the first three names until the last receipt.
It then returned the five [expected rows](tools/device-tree/test_ext4_iteration.py)
with cookies 12, 36, 1,036, 1,052 and 2,048. A changed last block
invalidated the entire result. An incomplete scan and a single
block with the directory index feature could not start a walk.
At this stage `lookup-root` declined the grouped listing. The
[later lookup](#looking-up-an-inode-in-another-group) checks the
target inode's own allocation bitmap.

All three comparisons passed both interpreter modes, x86-64 builds,
manifest checks and results at `-O0` and `-O2` under 512 MiB.
The [ordinary iterator](tools/device-tree/test_ext4_iteration.py)
walk and hash checks and the [local lookup](tools/device-tree/test_ext4_lookup.py)
name, ticket history and target cases also passed. These observations
cover the synthetic iterator through EOF. Device delivery and
directory publication remain separate.

## Finding the inode bitmap across groups

[TK-DEC-685](design/root-block.md#tk-ext4-groups-001) keeps each
checked descriptor and its ticket in the scan. The block reader
derives the existing allocation fields from those same bytes. With
64 inodes per group, [the boundary cases](tools/device-tree/test_ext4_groups.py)
selected eight bytes on ticket 17.

| Inode numbers | Group | Inode bitmap byte offset |
| --- | --- | --- |
| 11 and 64 | 0 | 4,096 |
| 65 and 128 | 1 | 26,624 |
| 129 and 192 | 2 | 45,056 |

No request was available for a partial scan, reused ticket, short
buffer, reserved or out-of-range inode, the journal at 65 or an
uninitialized last table. Its descriptor still counted towards
the reservations. These are storage selections before name lookup.

Both comparisons and the earlier scan, two-block walk and uninitialized
block bitmap cases passed both interpreter modes, x86-64 builds,
manifest checks and results at `-O0` and `-O2` under 512 MiB.

## Looking up an inode in another group

[TK-DEC-686](design/root-block.md#tk-ext4-lookup-001) takes a name
from a completed grouped listing. The [four member cases](tools/device-tree/test_ext4_groups.py)
passed in both interpreter modes and both hosted x86-64 profiles.
The same listing selected byte 26624 for inode 65 and byte 45056
for inode 141. Only a verified set bit exposed the latter's slot
at byte 49152. Its inode reported a regular file despite the directory
hint. The tests also cover stale tickets and views, incorrect offsets,
damaged bytes, a different inode and an intact bitmap with the bit clear.

A missing name gave a definite negative. A bad component, unfinished
walk or failed allocation check gave no answer. These synthetic replies
exercise metadata selection only. No file data or device was read.

## Searching the grouped root by name

[TK-DEC-687](design/root-block.md#tk-ext4-search-001) binds an
exact component to the walk. A single plain block with the directory
index feature refused a linear listing but located `shell` at inode
141. Neither a second lookup nor a list of positions was available
from that search. An incomplete scan and a slash failed before a read.

On the two-block directory, `bin` on the first block could request its
bitmap only after the second block passed in a different group.
Damaging the second block withheld the result. A search for `Shell`
missed the lowercase entry only at EOF. The [four search cases](tools/device-tree/test_ext4_groups.py)
passed both interpreter modes and hosted x86-64 at `-O0` and `-O2`.
The inputs are synthetic. Indexed inodes and live I/O remain open.

## Loading a component across groups

[TK-DEC-688](design/root-block.md#tk-ext4-component-load-001) takes
one independent search for `shell` through the reader reports. The
[component tests](tools/device-tree/test_ext4_groups.py) give it
1,024 bytes of reusable capacity and tickets 17 through 20.

| Ticket | Read | Byte offset | Byte count |
| --- | --- | --- | --- |
| 17 | Block bitmap for group 1 | 25,600 | 1,024 |
| 18 | Root directory block | 102,400 | 1,024 |
| 19 | Inode bitmap for group 2 | 45,056 | 8 |
| 20 | Inode 141 | 49,152 | 256 |

A case-sensitive miss needed only the first two tickets. A hit with
two or three tickets yielded neither a miss nor a target. Waiting
preserved the bitmap request. Cancellation, a wrong offset, a damaged
map, a valid clear bit and a repeated bitmap in place of the inode
all withheld the target. An independent result carried no stat request
and an independent miss could not supply an open request.

The first interpreter check rejected a tuple parameter containing a
walk entry. Binding its fields separately preserved the transition.
All five cases then passed both interpreter modes and both hosted
x86-64 profiles with artifact checks under 512 MiB. These checks cover
synthetic metadata replies. They leave file contents, delegated grouped
operations and live device handling open.

## Reading data with a complete group scan

[TK-DEC-689](design/root-block.md#tk-ext4-file-001) continues from
the checked member with the same descriptor rows and reserved ranges.
In the [grouped file cases](tools/device-tree/test_ext4_groups.py)
the directory occupies block 100 in group 1. Inode 141 names data
block 150 in group 2. Ticket 21 requests block 43 in group 0, the
bitmap for group 2. Only a verified bit at index 21 permits ticket
22 to request block 150. A ten-byte read at offset one of the
five-byte file returned `bcde`. The bytes `AFTER` beyond EOF remained
private. Zero length and EOF yielded empty pieces.

The reader refused every ticket from 11 through 20, a short buffer,
a wrong bitmap, crossed offsets, stale media and a short data reply.
It also refused a clear bit under a valid checksum and an uninitialized
block bitmap. With the requested first extent intact, a later run
covering the group 1 backup, group 2 inode table or root directory
invalidated the entire read. Each target inode itself still verified.

A continuous extent covering blocks 128 and 129 required two
different bitmaps. Tickets 21 through 24 selected blocks 25, 128,
43 and 129. Reading ten bytes from 1,021 returned `XYZ`, then
`abc` and EOF at 1,027. When the same logical boundary separated
a hole and an unwritten run, a read at 1,022 returned two zeros,
three zeros and EOF. Neither piece requested storage.

All seven comparisons passed both interpreter modes, the hosted
x86-64 builds, artifact checks and results at `-O0` and `-O2` under
512 MiB across this stage. These tests use synthetic blocks and
inode-resident extents. The owner still has to pin the volume and
enforce access.

The [local reader](tools/device-tree/test_ext4_file.py) partial,
sparse and metadata cases and the [external tree delivery](tools/device-tree/test_ext4_indexed_file.py)
passed both interpreter modes and both compiled profiles. The separate
`MemberSchedule.test_leaf` comparison passed both interpreters and
`-O0`. Its `-O2` build exceeded 60 seconds before and after removing
the redundant directory record from the retained file layout.
Separating unused external-read setup preserved the requests and
assertions but also exceeded that build deadline. The original fixture
is retained. The optimized result and cause remain unknown.

## Finding sparse ranges across groups

[TK-DEC-690](design/root-block.md#tk-ext4-data-ranges-001) uses the
same verified extent leaf for file reads and logical data ranges.
The [three grouped cases](tools/device-tree/test_ext4_groups.py)
passed both interpreter modes and both hosted x86-64 profiles.
Two separate grants for inode 141 retained their own description
identities. The results preserved the order of the first two logical
intervals even though their physical blocks were 150 and 127.
The unwritten and missing blocks contributed no data. The last
interval ended at file size, giving `[0, 1024)`, `[1024, 2048)`
and `[4096, 4099)`.

A crossed grant, stale generation or missing cache confirmation
withheld the projection. An extent overlapping the inode bitmap
invalidated both the range list and the read. A valid sparse file
returned an empty range list and ten zero bytes with no request.
Initialized data still needed a fresh bitmap. These synthetic open
decisions exercise the provider. Live cache tracking remains open.

## Reading a grouped file again

[TK-DEC-691](design/root-block.md#tk-ext4-file-series-001) keeps
the verified map and the remaining ticket grant after the last piece
of a read is confirmed. The [grouped file series](tools/device-tree/test_ext4_groups.py)
read `ab` from the start of inode 141 on tickets 21 and 22. The next
request asked for `cde` from the same block. It had to check block
43 again on ticket 23 and read block 150 on ticket 24. A third
request had no grant left.

A mismatched receipt could not start a later read. A changed
description, stale generation, request past EOF or reused bitmap
also failed. In a separate case a hole consumed no tickets. The
next stored read refused ticket 20 because it identified the target
inode slot. With ticket 21 the same read requested the bitmap.

The first two-read caller passed both interpreters and hosted `-O0`
but exceeded 60 seconds during the `-O2` build. A final collection
now passes its map, target, original description and remaining grant
directly to the same window checks. It no longer constructs an
intermediate index loader. With this transition the unchanged
two-read caller passed both interpreter modes and both x86-64 profiles.
The comparison cannot establish why the earlier build timed out.

The identity and hole cases and the [existing single-group series](tools/device-tree/test_ext4_file_load.py)
also passed all four modes. These synthetic provider checks cover
internal read confirmation. They
leave user copies, descriptor publication and media pinning open.

## Preparing a grouped file map before reading

[TK-DEC-692](design/root-block.md#tk-ext4-data-ranges-001) keeps
the verified grouped leaf with the open when the first operation
asks for a map. The [grouped map cases](tools/device-tree/test_ext4_groups.py)
use the same inode 141 as the [direct read](#reading-data-with-a-complete-group-scan).
Map preparation requested no block and offered no bytes. With
cache clearance it reported `[0, 5)`. A read of four bytes at
offset one requested bitmap block 43 on ticket 21 and data
block 150 on ticket 22, then returned `bcde`.

The map accepted a grant beginning at ticket 20 but
the first request for storage refused it because the inode slot
had used that ticket. A crossed open, reversed grant, changed
description, stale generation and a window past EOF also failed.

A hole supplied four zeros with no block space or tickets left.
The later initialized range needed both resources. A run covering
the group 2 inode bitmap invalidated the map even though the
first extent was clear. An external index gave no map and no
request through the local decoder. Both rejected files still
had valid open identities.

All five cases passed both interpreter entry points, the hosted
x86-64 `-O0` build, artifact checks and comparison under 512 MiB.
Each `-O2` build exceeded 60 seconds. No optimized result is
confirmed. The first caller also timed out when the grouped leaf
passed through the external scheduler. It now hands the complete
map directly to the open with the unchanged grant.

Two temporary comparisons narrowed the pending index state and
then separated an unused direct read from the caller. Neither
established an optimized result. With the narrower state, the
[existing grant test](tools/device-tree/test_ext4_indexed_file.py)
`IndexGrants.test_schedule` passed both interpreter modes. The
runner reported signal 15 for its direct child before confirming
the first compiled build. The cause is unknown. The later
regressions in that batch did not run. The shared index state
and original caller setup are restored. External nodes for
grouped files and live storage remain open.

## Sharing a completed group scan

[TK-DEC-693](design/root-block.md#tk-ext4-groups-001) keeps one
snapshot of a completed scan in the walk, the pending inode bitmap
request and the checked member. A private optional tuple holds the
checksummed geometry, root tickets and directory. The descriptor rows,
reservations and grant travel alongside it. Only a complete scan enters
the walk. Restoring those fields uses the same block, bitmap and slot
checks as the original scan.

The [snapshot test](tools/device-tree/test_ext4_groups.py) completes
one prefix with two different final descriptors. Both walks find
`shell` at inode 141. On ticket 19 the first requests the bitmap
at byte 45,056 and the other at 63,488. Both reject the other's reply
even though the bitmap bytes agree. Each matching reply selects the
same inode slot at byte 49,152. The incomplete prefix yields no walk.

The [hosted measurement](tools/device-tree/measure_ext4_queue.py)
uses the original [map caller](#preparing-a-grouped-file-map-before-reading)
and five modules. It checks the source, dependencies, target, profile
and LLVM digest. Only the ext4 module changed between these builds.

| Walk representation | Input SHA-256 | LLVM bytes at `-O0` | Internal fastcc definitions |
| --- | --- | ---: | ---: |
| Full scan at `61c3ea100d64` | `2d1a4f8871b0147a82211e003921ca5ae4bd9e82919cd9327c0a90ebb7a60667` | 15,323,540 | 621 |
| Saved rows | `e480b3be06170a8e484f3c92754b7b49b5ac203743015fe32ac9c2d8a8f61ebd` | 12,690,117 | 627 |

A first layout put the descriptor rows inside the optional tuple.
Both interpreters accepted it but the compiler rejected the classifier.
With the rows alongside the tuple the unchanged first map comparison
passed both interpreters and both hosted x86-64 builds, artifact and
result checks. The identity case still exceeded 60 seconds during its
`-O2` build after passing both interpreters and `-O0`. The text sizes
do not establish a cause or measure executable size.

The new snapshot, two-block listing, exact search across groups
and component loader passed all four modes. The seven [measurement
checks](tools/device-tree/test_ext4_measurement.py) passed, including
a comparison with the executable caller and a missing tree control.
These tests use synthetic blocks and leave live media unverified.

## Sharing checked inode bitmaps

[TK-DEC-694](design/root-block.md#tk-ext4-allocation-001) retains
one checked bitmap observation for a walk entry. Its private tuple
preserves the checksummed primary fields, group, descriptor ticket
and bytes, bitmap ticket and bytes. The table stays attached. The
storage path still selects and verifies the bitmap before forming
this value. A slot lookup still checks the requested number, bit,
history and transfer identity after recovering the observation.
Child and link walks carry the same checked values through their
existing path and access checks.

The [grouped map measurement](tools/device-tree/README.md#measure-the-grouped-map-llvm-text)
on input `0f7e275bc76badf871aa2cdaf2825b6c56657ffe7eae8f876000f8a15f01bf8e`
reported 10,851,996 bytes of verified hosted `-O0` LLVM text and
633 internal fastcc definitions. That is 29.2% less text than
the [original grouped caller](#sharing-a-completed-group-scan)
with the earlier ext4 module. It measures neither runtime memory
nor the cost of the new private tuple on a live filesystem.

The five [grouped map cases](tools/device-tree/test_ext4_groups.py)
that previously exceeded 60 seconds at `-O2` now pass with the
original inputs. They cover the first read, identity, a hole,
conflicting reservations and refusal of an external index. The
same suite checked two walks with different final descriptors,
a free inode and ticket reuse. The unchanged
[local leaf case](tools/device-tree/test_ext4_indexed_file.py)
`MemberSchedule.test_leaf` also passed its optimized comparison.
It checks both a sparse delivery and an allocated read.

Five more local cases checked [ticket history and a clear bit](tools/device-tree/test_ext4_lookup.py),
[relative link restart](tools/device-tree/test_ext4_follow.py),
[stat after a link](tools/device-tree/test_ext4_stat_follow.py)
and [separate opens](tools/device-tree/test_ext4_open.py).
All fourteen cases passed both interpreter entry points, hosted
x86-64 builds, artifact checks and result comparisons at `-O0`
and `-O2` with 512 MiB and 60 seconds per invocation. These tests
use synthetic data. The earlier interrupted index grant comparison
remains unverified.

## Starting a grouped read from an open file

[TK-DEC-695](design/root-block.md#tk-ext4-open-load-001) lets
`open-member-load` use the regular file chosen from a complete group
scan. It checks the description, both views, byte interval and
grant before selecting the source. A valid inode leaf passes through
the same scheduler as a local leaf. The index owner has no pending
request. The file loader retains the description and original
interval for collection.

The [grouped cases](tools/device-tree/test_ext4_groups.py) use
inode 141. Its lookup spent tickets 19 and 20 on the inode bitmap
and slot. With a grant of `[21, 23)`, the first read asks for bitmap
block 43 on ticket 21 and data block 150 on ticket 22. Only the two
requested bytes `ab` reach the offer. A receipt for another open
or a shifted interval fails. The matching receipt completes the read.

A window in a hole returns two zero bytes even with zero space
and no tickets. That grant fails on the first stored block.
An external index for block 151 supplies no data or pending
request. The group-zero path cannot check that node.

The grant test keeps a separate phase comparison for the reused
bitmap and inode tickets, short buffer, crossed open, stale
generation and window beyond EOF. It checks each result against
the confirmed unavailable phase for a missing call. A fresh
request in the same list must differ. The direct control checks
the actual bitmap request.

The first version used six separate calls. Both interpreters and
hosted `-O0` passed. The `-O2` build exceeded 60 seconds. A list
of optional windows and grants passed the interpreters but used
a classifier the compiler did not support. The final fixture
uses one call site for the six refusals and a positive control.
Each row supplies the open identity, generation, offset, first
ticket and space. The end ticket and request length stay fixed.
This comparison does not establish the cause of the timeout.

All four grouped cases passed both interpreter entry points, the
hosted x86-64 builds, artifact checks and result comparisons at
`-O0` and `-O2` under 512 MiB with 60 seconds per invocation.
The [local cases](tools/device-tree/test_ext4_indexed_file.py)
`MemberSchedule.test_leaf` and `MemberSchedule.test_remaining`
passed all four modes. The latter ran separately because the
batch stopped at `MemberSchedule.test_binding`. Its two interpreter
runs and hosted `-O0` comparison passed. Its `-O2` build exceeded
60 seconds. The optimized result and cause remain unknown.
These cases use synthetic data. They do not verify live storage.

## Following external extents across groups

[TK-DEC-696](design/root-block.md#tk-ext4-indexed-file-001) uses
the storage layout from the checked inode for both the external
tree and the final data cursor. The local layout retains its
group boundary and metadata checks. The complete scan instead
supplies the volume bound and all group reservations. Both
include the containing directory's runs. The node checksum uses
the target inode's seed. No data or map is available until the
last child passes.

The [grouped file tests](tools/device-tree/test_ext4_groups.py)
open inode 141 and read four bytes at offset one. Its inode
points to a leaf in group 2. That leaf names data in group 1.
Both bitmaps live in group 0. The checks require these requests
on the same device generation, each for 1,024 bytes.

| Ticket | Block | Purpose |
| ---: | ---: | --- |
| 21 | 43 | Check allocation of the external leaf |
| 22 | 151 | Check the leaf and its checksum |
| 23 | 25 | Check allocation of the first data block |
| 24 | 127 | Read the block and offer `bcde` |

The exact receipt completes the request. An otherwise equal receipt
for a second open fails. Preparing the map with two tickets exposes
the interval `[0, 5)` only after the leaf and a positive cache
check. That grant has no data ticket left. With two more tickets
the first read selects bitmap 25. A free node gets no node request.
A pointer to the group 2 inode bitmap at block 44 fails before
any bitmap request.

The direct reader also followed a two-level tree. Its first
child at block 151 named a leaf at 127. That leaf pointed back
to group 2 at block 150. The six requests were for blocks
43, 151, 25, 127, 43 and 150. The final cursor refused tickets
from both earlier nodes. The inode-only reader refused the tree.
The indexed reader exposed no data after just the first node.

A reply from another bitmap, a reused ticket, a different inode's
node checksum and a shifted node reply each failed. One more case
kept the requested first extent intact and varied the next extent.
Overlap with the inode bitmap, containing directory or child node
invalidated the entire file. A disjoint tail allowed the first
data bitmap request.

All nine grouped index cases passed both interpreter entry points,
hosted x86-64 builds, artifact checks and result comparisons at
`-O0` and `-O2` under 512 MiB with 60 seconds per invocation.
The two earlier [map](#preparing-a-grouped-file-map-before-reading)
and [read](#starting-a-grouped-read-from-an-open-file) cases for
a valid external index now expect a pending bitmap request. Both
still withhold file data. The metadata conflict case keeps the
refusal check for an invalid index. These are synthetic inputs.
Live media and grouped private program admission remain open.

Three grouped regressions covering the inode-only cursor, open
read and prepared map also passed all four modes. The unchanged
[local reader](tools/device-tree/test_ext4_indexed_file.py) passed
delivery, crossed receipts and open map checks in all four modes.
`MemberSchedule.test_binding` passed both interpreters and hosted
`-O0`. Its `-O2` build again exceeded 60 seconds. The optimized
result and cause remain unknown.

## Keeping the selected member with the inode

[TK-DEC-697](design/root-block.md#tk-ext4-lookup-001) retains
one allocation observation and the selected local directory or
complete scan with the ticket history, name, inode number and hint.
Only the selected case with a checked map and inode summary can
form a target. The original slot and bitmap checks still precede
that step. The file, directory, link and stat owners keep their
own access and version checks. A component completing a grouped
read uses the selected entry already attached to the walk.

The [hosted map measurement](tools/device-tree/README.md#measure-the-grouped-map-llvm-text)
used the same caller and five modules on both revisions. Only
the ext4 module changed.

| Representation | Input SHA-256 | LLVM bytes at `-O0` | Internal fastcc definitions |
| --- | --- | ---: | ---: |
| Full lookup at `e6581a2025b8` | `993b06efcdf3a88052b1f4f4abc4464d4c8e78e30c23491a16e9c0034753a95d` | 10,565,785 | 630 |
| Selected member | `ab6c375f95229a45291e0c7734a2b6cefb310b172dc74b91ab4eeca5563fa693` | 9,878,769 | 639 |

The unoptimized LLVM text shrank by 6.5%. The unchanged
[binding case](tools/device-tree/test_ext4_indexed_file.py)
`MemberSchedule.test_binding` passed both interpreters and hosted
x86-64 at `-O0` and `-O2`, including artifact and result checks,
under 512 MiB with the original 60 seconds per invocation. This
closes the earlier optimized comparison. The map measurement
does not identify the cause of the binding timeout or measure
executable size or runtime memory.

Nine [other comparisons](tools/device-tree/README.md#check-external-extent-nodes)
passed all four modes. The grouped cases covered a completed
component, a free inode, a map before reading, a read through
an external node and a two-level tree. The local cases covered
[child descent](tools/device-tree/test_ext4_path.py), a
[relative link](tools/device-tree/test_ext4_follow.py),
[stat through a link](tools/device-tree/test_ext4_stat_follow.py)
and [stat on two opens](tools/device-tree/test_ext4_open.py).
These tests exercise synthetic blocks and grants. They do not
establish stability or permission on a live mount.

## Opening a file at the grouped root

[TK-DEC-698](design/root-block.md#tk-ext4-path-001) takes the
root view from the completed scan. The region and checked inode 2
supply the same nine fields as the original allocated root.
`grouped-root-open` and `open-root` use the same request and
root-grant comparison before choosing a component. The grouped
walk keeps the query with the scan through both inode reads.
The member decision still needs a separate matching grant.

The [delegated cases](tools/device-tree/test_ext4_groups.py)
use mount owner 7, proposed description 1, the suffix `shell`
and a link budget of three. Tickets 17 and 18 check the root
bitmap and directory block. Neither the hit nor the inode bitmap
on ticket 19 supplies a completed open request. The slot on
ticket 20 selects inode 141 and exposes the original request.
A different description and the root's own view both fail as
file grants. The resulting open refuses ticket 20 for its data
bitmap and selects block 43 on ticket 21.

An incomplete scan has no root view. A stale generation, changed
follow choice, extra slash and missing grant all fail to start.
A completed miss for `other` permits `-2` only with the original
proposal. A clear inode bit supplies no backing or missing-name
error.

All four delegated open cases passed both interpreter entry
points and hosted x86-64 at `-O0` and `-O2`, including builds,
artifact checks and results under 512 MiB with 60 seconds per
invocation. These tests use synthetic requests and storage.
They do not qualify a live permission decision or mount.

The five regressions passed all four modes. The
[ordinary component](tools/device-tree/test_ext4_groups.py)
reached the same inode with no open or stat delegation. The
two-block listing and external file read still worked. The
[local root](tools/device-tree/test_ext4_path.py) and
[miss binding](tools/device-tree/test_ext4_miss.py) cases
retained their request and ticket checks.

## Reading metadata at the grouped root

[TK-DEC-699](design/root-block.md#tk-ext4-stat-path-001) shares
the root view and request checks between `stat-root` and
`grouped-root-stat`. The latter keeps the original query with
the complete group scan. The directory hit and the target bitmap
are intermediate observations. The checked slot on ticket 20
allows a separate attribute decision for inode 141.

The [grouped metadata tests](tools/device-tree/test_ext4_groups.py)
use mount owner 7, name `shell` and a link budget of three. A
no-follow query returns a five-byte regular file with mode
`0755`, two sectors and a preferred block size of 1024. It
supplies no open request or private program file. The checks
reject a different follow choice, mount owner, budget or inode,
an incomplete scan, a missing grant and unstable media.
A confirmed miss for `other` returns `-2` only without an
attribute grant. A clear inode bit gives no answer.

A second query requests final following. With a matching
private grant for description 41, the reader selects bitmap
block 43 on ticket 21 and data block 150 on ticket 22. It
returns `abcde` and excludes the trailing bytes. Reusing ticket
20 fails. Description 42 cannot start the read or collect the
answer. The test only reads synthetic data. It does not execute
the file.

All five comparisons and the [local admission and attribute tests](tools/device-tree/test_ext4_path_stat.py)
passed both interpreter modes and both hosted x86-64 profiles
at `-O0` and `-O2`. The local `Ext4PathStat.test_program_file`
also passed both interpreters. The bounded runner then reported
signal 15 for its direct child before confirming the first
compiled build. The cause and both compiled answers remain
unknown. The subsequent grouped open regression did not run
in this batch. The earlier [open results](#opening-a-file-at-the-grouped-root)
cover TK-DEC-698.

## Reserving tickets after a grouped lookup

[TK-DEC-700](design/root-block.md#tk-ext4-program-history-001)
uses the same search history for private storage and for reading
a retained file map. The original tickets come from the verified
file. A missing source or incomplete group scan gives no history
and prevents either operation.

The [grouped storage tests](tools/device-tree/test_ext4_groups.py)
use object 101 and description 41. The first four tickets,
11 through 14, identify the root. Tickets 15 and 16 read the
remaining descriptors. The root bitmap and directory use 17 and
18. The target bitmap and slot use 19 and 20. Each ticket fails
as a one-ticket grant. Starting at 10 and stopping at 12 also
fails because the interval contains 11. Stopping at 11 succeeds,
as does the empty interval at 20.

A second selection of inode 141 shares the first six tickets,
then uses 25 through 28. Descriptions 41 and 42 can join with
adjacent grants [21, 23) and [23, 25) in either order. The pair
rejects an overlap or either reader reusing the other's slot,
even though each grant works on its own. Renewing a single file
preserves the demand of two tickets for five bytes. Neither a
stale size nor reuse of the retired grant can renew the file.

A separate four-ticket grant reads bitmap block 43 and data
block 150 twice. A request for 12 bytes at offset 1 offers
`bcde`. The caller must confirm the original count and those
four bytes. Only then can a new request use tickets 23 and 24
to obtain `ab` from offset 0. Replaying ticket 21 fails.

All four comparisons passed both interpreter modes and both
hosted x86-64 profiles at `-O0` and `-O2`. So did the local
[pair](tools/device-tree/test_ext4_storage_pair.py),
[renewal](tools/device-tree/test_ext4_renewal.py),
[repeated read](tools/device-tree/test_ext4_file_load.py) and
grouped map identity regressions. These checks supply synthetic
VFS answers. The test performs no physical reads.

## Starting a program search at the grouped root

[TK-DEC-701](design/root-block.md#tk-ext4-program-search-001)
connects `grouped-program-search-begin` to the same namespace
request as `program-search-begin`. Both check the origin,
spelling, initial allowance and current follow decision. The
root-specific entry points then start a stat walk. Both keep
the same `ProgramSearch` through the final reply.

The [grouped program tests](tools/device-tree/test_ext4_group_program.py)
start with an invented caller and a two-entry namespace.
A request for `/tmp/shell` reaches mount 7 with the suffix
`shell` and 40 links remaining. The root needs a separate
matching grant. An incomplete scan, absent identity, smaller
initial allowance, wrong view or no-follow delegation cannot
start the read. Tickets 17 through 20 read the directory bitmap,
directory, target bitmap and inode slot. After the last reply
the namespace can observe inode 141. A substituted caller,
changed spelling, revised allowance or unstable medium cannot
supply attributes.

For `/tmp/lost` the checked directory returns the original
request with a missing-name decision. The namespace and startup
caller report `-2` and supply no permission. A clear inode bit
and a cancelled search produce no such decision.

An earlier formulation passed a union containing either root
to a shared function. The directory interpreter rejected that
call with `E-FUNCTION-ARGUMENT-TYPE`. Both interpreters accepted
a second formulation returning a nested optional tuple. The
hosted compiler rejected its result type at `-O0`. The current
private `ProgramRequest` union carries just the admitted request.
The root stays with its own entry point.

The four grouped comparisons, [local request and miss](tools/device-tree/test_ext4_program_search.py)
and plain grouped search passed both interpreter modes and
hosted x86-64 at `-O0` and `-O2`. A syntax tree comparison
matched all 97 existing methods after extracting the shared
[group volume fixture](tools/device-tree/test_ext4_groups.py).
These tests model the request and supplied replies without
accessing a filesystem or executing a guest application.

## Reading a grouped program file through the VFS

[TK-DEC-702](design/root-block.md#tk-ext4-program-acquire-001)
follows the [grouped namespace request](#starting-a-program-search-at-the-grouped-root)
through the VFS choice and the startup permission decision.
The [acquisition checks](tools/device-tree/test_ext4_group_acquire.py)
use the same [provider setup](tools/device-tree/test_ext4_program_acquire.py)
as the local file. Only the starting ticket and exclusive stop
change. The namespace maps inode 141 to object 101. The owner
grants private description 41 for the five-byte file with mode
`0555`. The reader retains the submitted `/tmp/shell` spelling,
the delegation of `shell` to mount 7 and the complete inode view.

An unconfirmed slot, changed caller generation, altered delegation
or unstable medium cannot acquire storage. The root's view
fails even when both the provider and storage confirmation use
it. A grant starting at 20 reuses the slot ticket. A grant
starting at 10 and stopping at 23 includes earlier tickets in
its interior. Both fail.

The VFS submits ticket `(6, 101, 41, 0, 256)`. Its provider
window requests five bytes. The scan selects block 43 on ticket
21 for the allocation bitmap and block 150 on ticket 22 for
data. The VFS confirms exactly `hello` with the original ticket.
The following `TAIL` bytes in the supplied block remain outside
the file. Storage returns to idle. The completed VFS reader
withholds its binding until the caller retires the answer.
Closing the reader releases the main reference.

Both grouped comparisons and the two [local acquisition cases](tools/device-tree/README.md#check-the-main-file-from-lookup-to-storage)
passed both interpreter modes and hosted x86-64 at `-O0` and
`-O2`. These tests use synthetic metadata, permissions and block
replies. They do not execute the file or establish live mount
and device behavior.

## Following a directory across groups

[TK-DEC-703](design/root-block.md#tk-ext4-descent-001) keeps
the completed group scan through a directory change. The
[walker](kernel/filesystems/ext4.t) carries the current directory
and parent numbers, visited directories, selected prefix and
reserved ranges. Each checked child replaces the directory bytes
and checksum seed while retaining the volume geometry and rows.
The initial ticket list includes all root and descriptor reads.
Each subsequent selection extends the list.

The [three-group fixture](tools/device-tree/test_ext4_group_child.py)
reads the root in group 1 and selects `bin` in inode group 2.
Its data block 150 names `sh` in inode group 1. Group 0 holds
all three groups' bitmaps. The file reader checks group 2's
allocation map again before reading block 151. It returns
`hello` and stops before the tail.

The comparisons reject a missing or stale grant, a slash within
a component, ticket reuse, incorrect `.` and `..`, a mismatched
checksum seed, revisiting the current directory or its parent,
and a free target inode. Only a complete miss establishes absence.
A later extent cannot alias the root, the containing directory
or reserved metadata even when the first run would suffice.
The child directory checks include an unwritten overlap.

All nine comparisons passed both interpreter modes and hosted
x86-64 at `-O0` and `-O2`. Local stat descent, grouped root
search, ticket reuse, private storage and the indexed member
comparison passed in the same modes. These checks use synthetic
replies. They do not read a live filesystem or follow links.

## Checking delegated paths across groups

[TK-DEC-704](design/root-block.md#tk-ext4-component-continue-001)
uses the same [child walk](#following-a-directory-across-groups)
for a delegated open and a metadata query. The [path cases](tools/device-tree/test_ext4_group_path.py)
begin with `bin//sh`. Each grant must name that exact request.
The checked target path is `bin/sh`. Spelling the grant that
way fails both at the directory and at the final member.
The two requests remain distinct throughout the walk.

Tickets 17 through 20 select the directory. Tickets 21 through
24 cover its bitmap, block, the selected inode's bitmap and
its slot. The open file reader can check its block bitmap on
25. An interval with exclusive end 24 cannot finish the selection.
A confirmed miss
can end on 22 and report `-2` for the matching stat query.
An unallocated inode leaves the result unavailable.

The longer path `bin//tools///sh` selects two directories using
the same inode bitmap. The second requires a fresh read of that
bitmap and its own grant. Its directory data comes from group 1.
The final metadata reply keeps the original query and allowance.
The inputs are synthetic and use no symlinks.

The seven one-directory cases passed both interpreter modes
and hosted x86-64 at `-O0` and `-O2`. For
`Ext4GroupPath.test_two_directories` both interpreter answers
matched. The [bounded runner](../scripts/run_bounded.py) reported
signal 15 for its direct child before the [first build confirmation](tools/device-tree/test_compiled_policy.py).
The cause and both compiled answers remain unknown. Leave this
comparison paused.

## Binding a program below a grouped directory

[TK-DEC-705](design/root-block.md#tk-ext4-program-acquire-001)
extends the [root file check](#reading-a-grouped-program-file-through-the-vfs)
to `/tmp/bin/sh`. The namespace delegates `bin/sh` to mount 7
with an allowance of 40. The [caller](tools/device-tree/test_ext4_group_acquire.py)
requires a separate decision for `bin` and keeps the original
pathname and delegation through selection of inode 75. The
storage owner rejects a directory, a shortened request, a
crossed confirmation and a separate one-ticket interval for
each of the 14 earlier reads.

Both interpreter modes passed `Ext4GroupAcquire.test_child_binding`.
The [bounded runner](../scripts/run_bounded.py) reported signal
15 for its direct child before the [first build confirmation](tools/device-tree/test_compiled_policy.py).
The cause and both compiled answers remain unknown. Leave this
comparison paused.

The batch stopped before `test_child_read` and the grouped root
controls `test_binding` and `test_read`. The child read still
needs to confirm bitmap and data tickets 25 and 26, block 151,
`hello` with the original 256-byte ticket, no bytes from the tail,
and release after the VFS receipt. The earlier root file results
predate the shared window helper. All inputs are synthetic.
These checks do not execute the selected file.

## Following relative links across groups

[TK-DEC-706](design/root-block.md#tk-ext4-stat-follow-001)
uses a [checked directory](kernel/filesystems/ext4.t) for
both open and stat continuations. A link in a grouped directory
retains the complete group scan and the containing directory's
data, ancestry and reserved ranges. The replacement search drops
the link's inode bitmap. It needs a new member allocation read.

The [fixture](tools/device-tree/test_ext4_group_link.py) puts
`sh` in inode group 1 and `busybox` in group 2. Both names are
in `bin`, whose first block is 150. The request starts as
`bin//sh`. Each interpreter returned `bin/busybox` with two
expansions left. Ticket 25 checks group 2's bitmap again, 26
reads the directory and 27 checks the replacement's inode
bitmap before 28 reads inode 142. Only the matching new grant
supplies the file or metadata.

Both interpreter modes passed `Ext4GroupLink.test_open` and
`Ext4GroupLink.test_stat`. In each comparison the [bounded
runner](../scripts/run_bounded.py) reported signal 15 for its
direct child before the [first build confirmation](tools/device-tree/test_compiled_policy.py).
The cause and both compiled answers for each remain unknown.
Leave these two comparisons paused.

The read history, exact tail, exhausted read interval and
parent component cases passed both interpreter modes and hosted
x86-64 at `-O0` and `-O2`. They cover each earlier ticket from
11 to 24, a replayed bitmap, a reply from a different group,
stale grants and the untouched `///tool` suffix. The local
[stat target](tools/device-tree/test_ext4_stat_follow.py) and
[child open](tools/device-tree/test_ext4_follow.py) regressions
passed in all four modes. All inputs were synthetic.

## Retaining directory attributes across groups

[TK-DEC-707](design/root-block.md#tk-ext4-listing-stat-001)
lets a caller open the scanned mount itself with an exact grant
and no suffix. A child needs its own grant. The [reader](kernel/filesystems/ext4.t)
keeps the inode from the directory that supplied the rows. It
gets the inode number from the checked path on a grouped walk
and the inode record on a local walk. A stable listing can then
answer a metadata request without consuming another ticket.

The [synthetic volume](tools/device-tree/test_ext4_group_listing.py)
puts the root in inode 2 and its directory block in group 1.
The child `bin` uses inode 141 and block 150 in group 2. Both
directories have the same size, mode, link count and generation.
Only the child has UID 65542, GID 131081 and three nonzero
timestamps. Each selected listing supplies its own cookies and
metadata. An unstable observation supplies no attributes.

The cases also check an unfinished scan, an outdated generation,
a changed request or proposal, a present empty suffix, missing
or mismatched grants and private rows. With the directory index
feature enabled, the same single-block directories still support
a name lookup but neither supplies linear cookies.

Both interpreter modes accepted the initial root case. The first
hosted build rejected the `MemberOpen` classifier. The [compiler
parser](../src/topal-language/src/compiler_model/function_body_context_member_span.rs)
reads a leading `List` in a tuple field before trying a named
type. Renaming the private `ListingInode` to `DirectoryImage`
resolved the error without changing the compiler.

All five grouped cases passed both interpreter entry points and
hosted x86-64 at `-O0` and `-O2`. The [local root, child and
independent listing](tools/device-tree/test_ext4_open_directory.py)
and [two-block grouped walk](tools/device-tree/test_ext4_groups.py)
regressions passed in the same four modes. This covers synthetic
observations. Live descriptor ownership and changes on disk remain
open.

## Restarting at a scanned root after an absolute link

[TK-DEC-708](design/root-block.md#tk-ext4-stat-restart-001)
lets the namespace owner supply a scanned root when an absolute
link leads to another ext4 delegation. The [reader](kernel/filesystems/ext4.t)
uses the same intent and allowance checks for both kinds of
destination. Each starts with its own root grant. A scanned
destination contributes its descriptor tickets to the existing
read history. Neither a partial scan nor a stale grant can start
the replacement search.

The [fixture](tools/device-tree/test_ext4_group_restart.py)
models mounts 7 and 8 on one synthetic volume. A lookup
of `shell` at mount 7 reads link inode 141 using ticket 20.
The second scan uses descriptor tickets 50 and 51. Opening
`/other/bin` at the new mount rejects tickets 11 through 20,
50 and 51. Ticket 52 checks the bitmap and 53 reads the page.
The request for inode 11's allocation bitmap still rejects
20 and 50 and accepts 54.

For a metadata request, the intermediate link returns
`//other` and the untouched `//bin` separately. The fresh
request retains the final no-follow choice. A reply carrying
the first mount's bitmap ticket fails. The directory case
uses `/other` and opens the mount itself with the original
proposal. A present empty suffix cannot substitute for the
absent one.

The refusal checks change the proposal, flags, link allowance,
delegation, root version and scan completeness. They include
a matching grant on each changed intent and a valid control.
The grouped comparisons supply namespace decisions directly.
They do not exercise mount changes or read live media.

All five grouped cases passed both interpreter entry points
and hosted x86-64 at `-O0` and `-O2`. The two [local open
regressions](tools/device-tree/test_ext4_restart.py) and the
[local metadata test through the namespace](tools/device-tree/test_ext4_stat_restart.py)
passed in the same four modes.

## Restarting a program search at a scanned root

[TK-DEC-709](design/root-block.md#tk-ext4-program-restart-001)
lets the program loader continue an absolute link on a scanned
mount. Both destination types pass through the same origin
check and [metadata restart](#restarting-at-a-scanned-root-after-an-absolute-link).
The caller must supply a namespace decision as well as a root
grant. The [filesystem](kernel/filesystems/ext4.t) retains the
original spelling and both identifiers across the change.

The [fixture](tools/device-tree/test_ext4_group_program_restart.py)
supplies two delegations on a synthetic volume. The original
`/tmp/shell` selects mount 7 and inode 141. Its link text
`/usr/busybox` takes the search to mount 8. The original
allowance remains 40 and the second delegation has 39 left.
Tickets 52 and 53 check group 1's bitmap and directory block.
Ticket 54 reads group 2's inode bitmap and 55 reads the slot
at byte 49408. Only the new delegation and stable metadata
for inode 142 yield the five-byte regular file's attributes.

The remaining cases check an absent reply, either changed
identifier, a changed spelling or initial allowance, stale and
crossed grants, a partial scan, a changed follow choice and an
unspent expansion. Neither the old read tickets nor the second
scan's descriptor tickets can start the next component. A stale
bitmap reply fails and cancellation remains terminal.

All four grouped cases and the [local interpreter search](tools/device-tree/test_ext4_interpreter_search.py)
regression passed both interpreter entry points and hosted
x86-64 at `-O0` and `-O2`. These synthetic comparisons stop at
selection. They do not execute the selected file.

## Acquiring a program through a second mount

[TK-DEC-710](design/root-block.md#tk-ext4-program-acquire-001)
connects the [scanned restart](#restarting-a-program-search-at-a-scanned-root)
to the [namespace](kernel/vfs/namespace.t) and [private reader](kernel/vfs/immutable-file.t).
The [hosted comparison](tools/device-tree/test_ext4_group_program_mount.py)
uses two names for the same invented volume. The namespace
chooses both delegations, with 40 expansions at `/tmp` and
39 left at `/usr`. The execution permission request retains
`/tmp/shell`. Provider 41 keeps that original name with mount
8, `busybox`, object 101 and inode 142.

The original request or a provider for the old delegation cannot
acquire storage. Intervals covering the source link read or the
second descriptor scan fail. The fresh interval [56, 58) succeeds.
`Ext4GroupProgramMount.test_binding` passed both interpreter
modes and both hosted x86-64 builds, manifests and exact results
at `-O0` and `-O2`.

In `Ext4GroupProgramMount.test_window`, the provider received
a three-byte request for a 256-byte read at offset two. Ticket
56 selected bitmap block 43 and 57 selected block 151. Both
interpreter modes returned `llo` from `helloTAIL` with the
original ticket. The provider was unavailable before retirement,
retained the same binding afterwards and released the main file.

The [bounded runner](../scripts/run_bounded.py) reported signal
15 for its direct child before [confirming the first compiled
build](tools/device-tree/test_compiled_policy.py) of the window
case. The cause and both compiled answers remain unknown. Leave
that comparison paused. These cases use fixed file bytes and a
synthetic approval. Live device and permission checks remain open.

## Reading the scanned mount itself

[TK-DEC-711](design/root-block.md#tk-ext4-root-stat-001)
answers a terminal mount query from the [checked scan](kernel/filesystems/ext4.t).
Both local and grouped roots require stable metadata, a positive
mount selection and an exact version grant. The scanned path uses
the primary volume context and inode 2. It shares the directory
decoder with [open listings](#retaining-directory-attributes-across-groups).
It never opens the directory.

The [fixture](tools/device-tree/test_ext4_group_root_stat.py)
supplies no directory contents. Even though a one-block directory
with the index feature cannot yield linear cookies, the root
observation agrees with the local allocation. It reports UID
74565, GID 144470, 1024 bytes and two sectors. The signed access
time is -1 second with 999999999 nanoseconds. A failed or partial
scan, changed volume or generation, missing or different owner,
unstable metadata, unsupported inode flags, invalid ownership
or an out-of-range timestamp supplies no reply.

The interpreter rejected an initial indented binding as a task
implementation. The final permission predicate checks stability
directly. All five cases, three [local root checks](tools/device-tree/test_ext4_root_load.py)
and the [grouped child listing](tools/device-tree/test_ext4_group_listing.py)
passed both interpreters and hosted x86-64 at `-O0` and `-O2`.
These are synthetic observations before VFS confirmation.

## Delivering a scanned mount stat record

[TK-DEC-712](design/root-block.md#tk-ext4-root-stat-001)
uses the [namespace](kernel/vfs/namespace.t) to distinguish
`/usr` from `/usr/busybox`. The latter delegates the suffix to
mount 8 and cannot use the root observation. The former lets
the [VFS owner](kernel/vfs/immutable-file.t) match the whole
view and both owner IDs. A changed group ID withholds the
record. The device exposed to the caller is `0x12345678`.

The [comparison](tools/device-tree/test_ext4_group_mount_stat.py)
packs an independent [LP64 record](knowledge/x86_64/abi-and-entry.md#lk-x64-stat-layout-001--native-stat-records)
and checks every byte from the [x86-64 encoder](kernel/arch/x86_64/vfs/stat.t).
The negative access time and high owner bits survive. A
143-byte destination gives `-EFAULT` and no bytes. A receipt
with a changed final reserved byte confirms neither output
nor success.

The second case starts at `/disk/shell`. The group scan,
directory lookup, allocation bitmap and inode 141 yield the
absolute link `/usr`. The [resumed lookup](design/boot-stat.md#tk-vfs-stat-restart-001)
ends at mount 8 without a suffix. Both mounts use the same
synthetic volume. The second scan requires its own permission
even for the same root inode. Neither the filesystem nor VFS
accepts the old mount's grant.

Both cases passed in both interpreter modes and hosted x86-64
at `-O0` and `-O2`. These checks use synthetic sectors and copy
receipts. Live media and application memory remain unverified.

## Checking a direct directory index

[TK-DEC-713](design/root-block.md#tk-ext4-directory-index-001)
checks logical block zero before an indexed search can use
the remaining blocks. The [format review](knowledge/common/kernel-design.md#lk-core-ext4-019--indexed-directory-search)
used the pinned 7.2.9 source. The local archive digest agreed
with the [baseline](baseline.md#lk-baseline-001--pinned-upstream-release).
The [decoder](kernel/filesystems/ext4-directory.t) checks the
active prefix and the separate index tail. The owner supplies
the directory's inode seed, length and two traversal identities.

Eight [invented comparisons](tools/device-tree/test_ext4_directory_index.py)
passed both interpreter modes and hosted x86-64 at `-O0` and
`-O2`. A 1024-byte root accepted 123 leaves in reverse logical
order. A 4096-byte child root accepted equal odd continuation
bounds. Changing inactive bytes preserved the result. Changing
an active boundary, the seed or the stored checksum failed.
Malformed dot records, invalid counts, indirect nodes, missing,
duplicate or out-of-range references and decreasing boundaries
also failed. Non-octets in inactive space failed independently
of the checksum.

This is a structural check. It cannot answer a name lookup,
prove the hash placement of names or publish directory cookies.
The uniqueness check compares each pointer against earlier
pointers and has quadratic cost in the active table size.

## Checking one interior directory level

[TK-DEC-717](design/root-block.md#tk-ext4-directory-index-001)
uses the [pinned table layout](knowledge/common/kernel-design.md#lk-core-ext4-020--one-interior-directory-level).
The [decoder](kernel/filesystems/ext4-directory.t) shares pointer,
ordering and checksum checks between both root depths and the
shorter interior header. The root returns the logical number
and two boundaries of each interior block. An earlier result
also returned a redundant list of numbers. Both interpreters
accepted it, but the hosted compiler rejected the result type
at `-O0`. The owner can derive that list from the checked ranges.

Five [synthetic cases](tools/device-tree/test_ext4_indirect_directory.py)
passed both interpreter modes and hosted x86-64 at `-O0` and `-O2`.
In a six-block file the root assigns blocks 4 and 1 the
intervals from zero to 7 and from 7 to 2^32. Block 4 adds
leaves 2 and 3. Block 1 can add leaf 5. Odd continuation at
the boundary passes, while repeated even boundaries, a wrong
parent, an alias of any reserved block and a changed checksum
fail. Changing the first unused byte preserved the checksum.
The cases include 1 KiB and 4 KiB nodes. The 64 KiB span
encoding has source review only.

All eight direct root cases and both search admission cases
also passed in all four modes. This stage checks the tables
in isolation. A complete walk must still establish that each
non-root block is covered exactly once.

## Searching all directly indexed leaves

[TK-DEC-714](design/root-block.md#tk-ext4-directory-index-001)
connects [exact lookup](kernel/filesystems/ext4.t) to the
[index and leaf readers](kernel/filesystems/ext4-directory.t).
The volume has typed entries and directory indexing. Its
three-block directory has both extents and index flags. The
root at physical block 25 points to logical blocks 2 and 1.
The owner verifies the complete table, then reads both leaves
in logical order. The index never supplies ordinary names.

The [fixture](tools/device-tree/test_ext4_index_search.py)
confirms a different block allocation receipt before each page.
A match for `bin` on block 29 cannot select inode 11 until block
30 passes. The later name `shell` selects inode 13 and `Shell`
is absent. The slot request must use a fresh ticket after the
six page and bitmap reads. Neither a listing nor a search for
a different name is available from the completed walk.

A bad index stops before the first leaf. A missing allocation,
changed final checksum, repeated name or extra dot invalidates
the entire result. Feature and flag mismatches, malformed names
and directories beyond direct capacity were ineligible at
this stage. The [one-level walk](#searching-through-interior-directory-blocks)
can now accept a larger file after checking its actual depth.

The linter rejected an initially nested tuple parameter. The
first interpreter run caught an unbound name in a nested
decision. The final caller passes two flat parameter groups
and selects separate root and leaf functions. Ten cases and
seven [plain directory](tools/device-tree/test_ext4_directory.py)
and [search](tools/device-tree/test_ext4_search.py) controls
passed both interpreters and hosted x86-64 at `-O0` and `-O2`.
Topal lint passed. The inputs test coverage and exact name
matching. They do not verify hash assignment, hash cookies,
indirect index nodes or a live mount.

## Crossing groups through an indexed child

[TK-DEC-715](design/root-block.md#tk-ext4-directory-index-001)
follows an [indexed child](tools/device-tree/test_ext4_index_path.py)
after the [root selection](#checking-delegated-paths-across-groups).
The synthetic volume places the index at block 150 in group 2
and its one leaf at block 101 in group 1. Both use the seed
of inode 141. The traversal grant must cover its full 2048 bytes.
The older 1024-byte grant fails.

| Tickets | Selected bytes |
| --- | --- |
| 17 to 20 | Parent directory and inode 141, including both allocation checks |
| 21 and 22 | Group 2 bitmap at block 43 and index at block 150 |
| 23 and 24 | Group 1 bitmap at block 25 and leaf at block 101 |
| 25 and 26 | Group 1 inode bitmap and inode 75 at byte 30208 |
| 27 and 28 | Fresh group 2 bitmap and file contents at block 151 |

`Ext4IndexPath.test_stat` passed both interpreter modes and
hosted x86-64 at `-O0` and `-O2`. The checked name is `bin/sh`
and the grant still requires `bin//sh`. A five-byte regular file
and the original query reached the metadata owner.

In `Ext4IndexPath.test_open_read`, both interpreters confirmed
the open, rejection of old tickets and completion of the five
bytes `hello` from `helloTAIL`. The [bounded runner](../scripts/run_bounded.py)
reported signal 15 for its direct child before the
[comparison](tools/device-tree/test_compiled_policy.py) confirmed
the first compiled build. The cause and both compiled answers
are unknown. The wrong-parent and wrong-leaf-seed cases did
not run. Leave this batch paused.

The existing [plain child stat case](tools/device-tree/test_ext4_group_path.py)
passed separately with the default size and grant in all four modes.
The comparison uses synthetic storage only.

## Reading indexed directory attributes

[TK-DEC-716](design/root-block.md#tk-ext4-stat-directory-001)
checks the indexed inode using the [format of its own volume](kernel/filesystems/ext4.t).
A terminal query on a scanned mount gets this from the same
primary as the root image. A local mount or named child uses
its retained allocation map. A listing cannot assert an
index format.

In the [metadata cases](tools/device-tree/test_ext4_index_stat.py)
the local and scanned roots both report 2048 bytes, four
sectors and the original high owner IDs and signed time. The
1024-byte grant, a changed mount, unstable metadata and a
partial scan cannot supply the record. A missing indexing
feature, 2049-byte length or added encryption flag also
withholds the result. A separate query for `bin///` returns the
indexed directory at inode 11 after its slot read. No case
supplies a directory page.

The first root case passed both interpreters. At `-O0` the
compiler required evidence that the divisor in the whole-block
check was nonzero. The [format predicate](kernel/filesystems/ext4-directory.t)
now checks zero explicitly before applying
[integer modulo](../spec/numbers.md#topal-num-int-modulo-001--euclidean-integer-modulo).
The original [format comparison](tools/device-tree/test_ext4_index_search.py)
distinguished a 125-block metadata query from a direct index
search with only 123 leaf slots in a 1024-byte root. With one
interior level, the search limit has moved to 15,622 blocks.

The five metadata cases, the format comparison and seven
regressions passed in both interpreter modes and hosted x86-64
at `-O0` and `-O2`. Topal lint passed. The inputs are synthetic.
The comparison covers inode metadata independently of reading
the index or listing its contents.

## Searching through interior directory blocks

[TK-DEC-718](design/root-block.md#tk-ext4-directory-index-001)
keeps the [checked interior ranges](#checking-one-interior-directory-level)
on the [same walk](kernel/filesystems/ext4.t) as the exact
component, ticket history and active names. No listing can
select this format. Each search begins with a fresh index state.
The owner discards it along with the rows on completion.

The [six-block example](tools/device-tree/test_ext4_indirect_search.py)
separates logical order, physical placement and index order.
The root names nodes 4 and 2, in that order. The first file
name precedes both nodes in storage. Each page requires an
allocation check against the same bitmap before its read.

| Logical block | Physical block | Contents | Data ticket |
| --- | --- | --- | --- |
| 0 | 25 | Index root | 16 |
| 1 | 29 | `bin` at inode 11 | 18 |
| 2 | 30 | Upper node pointing to 3 | 20 |
| 3 | 31 | `shell` at inode 13 | 22 |
| 4 | 32 | Lower node pointing to 1 and 5 | 24 |
| 5 | 33 | `alias` at inode 13 | 26 |

Until EOF a leaf can be present without a reference. Block 4
can claim both blocks 1 and 5, but cannot claim block 3 again.
If it claims only block 1, every page can pass its own checksum
and still leave block 5 unaccounted for. The walk must reject
that case before releasing a hit or miss. A complete walk can
select the inode with ticket 27.

The interpreter rejected a parameter that nested the directory
entry inside a named tuple. Destructuring the parameters and
selecting the first page from the logical number and flags made
the decision explicit. The compiler rejected a union as the
accumulator for the range search. The final fold records a
match flag and two bounds before choosing a page role.

All ten cases passed both interpreter modes and hosted x86-64
at `-O0` and `-O2`. The two hits selected different inodes and
`Bin` missed. The walk refused incomplete coverage, a shared
leaf, an overlapping boundary, a leaf in place of a node, a
damaged or unallocated node and a duplicate name at EOF.
Topal lint passed on both changed filesystem modules.
Eight regression cases passed in all four modes. They cover
both admission predicates, a direct hit, a damaged root and
late leaf, a plain two-page search, ordinary listing cookies
and an opened child listing across groups.

At 1 KiB the largest supported directory has one root and 123
nodes with 126 leaves each. The admission test checks that bound
and the next block. This does not measure large directory cost.
The scan visits every block and compares new references with prior
ones. The tests do not establish name placement by hash, support
for deeper indexes, directory iteration or live storage.

## Returning stat through a late interior block

[TK-DEC-719](design/root-block.md#tk-ext4-directory-index-001)
checks the [grouped component walk](kernel/filesystems/ext4.t)
through [mount confirmation](kernel/vfs/immutable-file.t) and
the [x86-64 stat encoder](kernel/arch/x86_64/vfs/stat.t).
The [synthetic case](tools/device-tree/test_ext4_indirect_stat.py)
selects inode 141 for `bin`. Its three blocks use the child's
seed. The index at block 150 assigns logical block 2 the
interior role. The leaf at block 101 already contains `sh`,
but the next request must check the allocation of block 152.
Only after that node confirms the leaf can the walk read the
allocation bit and slot for inode 75.

Both interpreter modes confirmed the original `bin//sh`
request and the stored path `bin/sh`. The latter spelling
cannot replace the original in the grant. The 144 bytes match
an independently packed regular file record with length five,
two links, mode 0100555 and device 0x12345678. A 143-byte
destination yields `-EFAULT` without output. Changing just
the last reserved byte in the receipt confirms neither success
nor output.

The [bounded runner](../scripts/run_bounded.py) reported signal
15 for its direct child after both interpreter results and
before the [first compiled build confirmation](tools/device-tree/test_compiled_policy.py).
The cause and both compiled answers are unknown. Leave this
comparison paused. Neither live media nor native application
memory was involved.

The [plain child stat control](tools/device-tree/test_ext4_group_path.py)
passed separately in both interpreter modes and hosted x86-64 at
`-O0` and `-O2` with the original group allocation bits. It
does not exercise the extra node or the final record.

## Mapping root data

[TK-EXT4-BLOCK-001](design/root-block.md#tk-ext4-block-001) starts from
the [allocated directory](#checking-root-allocation). All inputs are
synthetic. The [extent reader](kernel/filesystems/ext4-extents.t)
decodes the 60 bytes inside the inode. TK-DEC-469 keeps a provisional
match until every entry has passed the bounds and overlap checks.
The [leaf cases](tools/device-tree/test_ext4_extents.py) include a
four-entry leaf, unwritten storage, the special length 32768,
high physical bits and an invalid later entry.

TK-DEC-470 limits the [root reader](kernel/filesystems/ext4.t) to
whole directory blocks in ordinary group zero. The primary metadata,
both bitmaps and the inode table must be clear of the entire selected
run. The test with a run starting at block 7 asks for that block.
It fails because block 8 belongs to the table. An extent crossing
from block 127 to 128 also fails even when the requested block is 127.

The first integrated comparison overflowed the directory interpreter's
stack before compilation. Returning the layout before decoding the
leaf kept the same input and limits. An intermediate indented binding
was rejected as a task implementation. A nested branch also gave a
type mismatch at `-O0` after both interpreter comparisons passed.
Separate functions now select the layout and match the primary.
These examples establish no general interpreter stack bound.

### Checking the bitmap

TK-DEC-471 uses the [block bitmap fields](knowledge/common/kernel-design.md#lk-core-ext4-006--extents-and-block-allocation)
of the verified descriptor. The [short group](tools/device-tree/test_ext4_blocks.py)
begins at block 1 and ends before block 58. Block 25 is bit 24.

| Check | Expected observation |
| --- | --- |
| Read under ticket 15 | 1024 bytes at partition offset 3072 |
| Checksum coverage | First eight bytes for a group span of 64 |
| Required padding | Bits 57 through 8191, including the last seven bits of byte 7 |
| Clear bit 24 with both neighbors set and a fresh checksum | Free block |
| Clear a primary, bitmap, table or padding bit and recalculate | Invalid bitmap |
| Supply the correct low checksum with an incorrect high half in a 64-byte descriptor | Bad checksum |

The short descriptor uses only the low checksum. The first compiler
comparison required an explicit zero check on a computed divisor
when comparing a partial byte. An invalid divisor now fails the
check. The interpreter and compiler agreed at the original limits.

### Accepting the bytes

TK-DEC-472 retains the allocation, its ticket and the original
mapping through the last read. A free block has no request and
cannot accept a supplied result. In the 1 KiB example the expected
offset is 25600. The [Q35 example](tools/device-tree/README.md#check-a-root-data-block)
uses 4 KiB blocks with a 512-byte transfer limit. Ticket 15 selects
sectors 2064 through 2071 for the bitmap. Ticket 16 selects sectors
2208 through 2215 for block 20. The first byte of each data sector
is distinct. The interpreter required a literal list to end with
`Empty`. Each marker now starts with a one-byte list followed by
511 zeros. The first fold passed both interpreters. At `-O0` the
compiler rejected the inline sector tuple's `Optional` payload. A
typed helper now supplies each expected sector and ticket, which
the [transport](kernel/transport/virtio-block.t) compares with its
actual request. The middle six replies update just the current
window. The test checks the first and last requests explicitly,
the complete ordered result, partial delivery and the previous owner.

### What the reports establish

Three versions of the combined example stopped with exit code 241.
One retained all intermediate windows. Two used folds. Their reports
only confirm that the case started. The [comparison helper](tools/device-tree/README.md#check-when-the-comparison-stops)
can now report fixed labels after successful comparisons. Six single-file
and seven directory mock cases passed, including a failed compiler,
missing metadata and a wrong reply. The labels omit commands, paths
and payloads.

The split examples share the same allocation result. A test binding
needed a distinct name from the board selection. One bitmap run then
stopped with code 241 after the `-O0` artifact label and before any
result label for that profile. These reports leave the cause unknown.
The helper prints no stage label by default. The three board cases
opt in. See the [diagnostic guidance](../.agents/skills/topal-debug/references/toolchain.md#unexpected-hosted-exit).

The reader now checks metadata and the selected bit against the
already measured prefix. It verifies all remaining padding bytes
separately. This keeps bit lookups in the covered part of the block
and still checks the unused bits in a short last group. The first
board case checks the full bitmap transfer, allocation and data request.
The second case recomputes the same allocation from a complete
bitmap receipt and checks the full data transfer.

The joined case checks both transfers in one application. It carries
the received bitmap through allocation and data selection. The last
data sector completes the 4096-byte observation. All 16 expected
sector numbers, transfer lengths and ticket identities must agree
for both reads to complete.

Across TK-DEC-469 through TK-DEC-472, eight extent cases, 18 block
cases and two earlier inode allocation cases passed in both interpreter
modes and the hosted `-O0` and `-O2` profiles. The 512 MiB limit and
zero swap allowance stayed in force. After narrowing bit lookups, the
rerun included both ends of the padding after the covered prefix, the
partial last byte inside it, the metadata bits and a free block.

This high-risk self-review covered range arithmetic, bit order,
checksum width, delivery identity and reuse of earlier tickets.
A matching bitmap cannot establish exclusive ownership or a stable
view. External nodes, further groups, the complete metadata exclusion
map, supported mount features, journal state, directory checksums,
names and live I/O remain open. No image, VM or private diagnostic
was used.

## Checking the first directory block

[TK-EXT4-DIRECTORY-001](design/root-block.md#tk-ext4-directory-001)
connects the [allocated block](#mapping-root-data) to the [linear
directory decoder](kernel/filesystems/ext4-directory.t). The
[Topal reader](kernel/filesystems/ext4.t) carries the primary feature
word and total inode count with the original mapping. A successful
listing keeps the delivery, including the two new tickets, with its rows.

### Integrity and structure

TK-DEC-473 uses the inode seed to check all bytes preceding the
[12-byte tail](knowledge/common/kernel-design.md#lk-core-ext4-007--linear-directory-blocks).
The [cases](tools/device-tree/test_ext4_directory.py) change each tail
field, the last padding byte, the first byte of `bin` and the inode
number or generation behind the seed. None produces a checked leaf.
The file type feature is required. Extra directory data, indexed,
inline, encrypted and casefolded formats have no plain decoding here.

TK-DEC-474 consumes each slot in order. The record scan accepts a
result only at a record boundary at the exact end of the covered
area. A bad final slot discards every earlier row. The cases include
a 255-byte name, an inode at the 32-bit upper bound, non-UTF-8 names,
a zero byte in the name, padding bytes beyond it and truncated slots.
Unused slots keep their positions but lose their stale name and type.

TK-DEC-475 checks `.` and `..` before removing unused slots.
The first two positions both require inode 2 and a directory or unknown
type hint. Distinct names can designate the same inode. Duplicate
active names fail the whole block, including another `.` or `..`.

### From the partition to names

The [small volume](tools/device-tree/README.md#check-a-linear-root-directory)
uses 1 KiB blocks and 64 inodes. The [board comparison](tools/device-tree/test_ext4_blocks.py)
uses 4 KiB blocks and 256 inodes. Both yield the following invented
rows. Offsets are exclusive byte ends within the directory block.
Type values are storage hints. Linux directory cookies and type
numbers need their own mapping.

| Name | Inode | Type hint | End at 1 KiB | End at 4 KiB |
| --- | ---: | ---: | ---: | ---: |
| `.` | 2 | 2 | 12 | 12 |
| `..` | 2 | 2 | 24 | 24 |
| `bin` | 11 | 2 | 36 | 36 |
| `shell` | 13 | 1 | 1012 | 4084 |

The small case compares the complete delivery as well as the names.
A stale delivery, missing file type feature, wrong seed,
out-of-range inode or cleared allocation bit yields no listing. On
the synthetic board, the first seven data sectors yield no rows.
Sector 2215 supplies the end of the last entry and the checksum.

### Evidence and limits

Two runs of the joined board case ended with code 241 after the
interpreter results and the `-O0` artifact check. Neither recorded
a result for that profile. The cause remains unknown. The
[reporting guidance](../.agents/skills/topal-debug/references/toolchain.md#unexpected-hosted-exit)
keeps the earlier successful standalone case separate.

Source review identified redundant work. The [block reader](kernel/drivers/block-read.t)
now reuses a complete, validated reply when neither edge needs
trimming. The directory scan uses the exact prefix whose octets
and checksum were checked. The standalone record scan still checks
its own octets. The [CRC calculation](kernel/checksums/crc32c.t)
uses eight clear input bits for a zero byte and advances the register
on every byte. The independent [division tests](tools/device-tree/test_crc32c.py)
include eight consecutive zero bytes, alone and followed by `0x80`.

With the same 512 MiB limit, zero swap allowance and per-invocation
deadline, the joined case passed both interpreter entry points and
the hosted `-O0` and `-O2` comparisons. All 16 synthetic replies,
the full 4096-byte block and the original expected names were retained.

All 28 [directory cases](tools/device-tree/README.md#check-a-linear-root-directory)
passed, including the [late error comparison](labs/qemu/x86_64/debugging.md#check-a-missing-root-name).
The four CRC cases and five block reader cases also passed. The
latter checked the middle transfer, partial edges, invalid payloads,
read ownership and delivery through the board mapping.
The [primary read](tools/device-tree/test_ext4.py) and four
[root block regressions](tools/device-tree/test_ext4_blocks.py)
passed as well. They covered logical block selection, bitmap
allocation, delivery identity and all 4096 bytes after the two
transfers. All 42 cases compared both interpreter modes and both
hosted compiler profiles under the same limit.

High-risk self-review covered the source of the checksum seed,
the octet and inode bounds, the positions of both root entries,
duplicate names, incomplete deliveries and rejection of earlier
rows after a late failure. Comparing each new name with every earlier
name can take quadratic work. These examples do not qualify the cost
of a dense 64 KiB block.

The observations leave further blocks, indexed directories, target
inode allocation and type, a stable filesystem view, recovery, real
device reads and mounting unverified. No disk image or VM was used.
The [private diagnostic](step-4-status.md#diagnostic-handoff) remains
paused.

## Walking the linear root

[TK-EXT4-ITERATION-001](design/root-block.md#tk-ext4-iteration-001)
connects a complete root directory to the measured VFS listing. See
the [fixed examples](tools/device-tree/README.md#check-a-linear-root-walk)
for the hosted inputs and [Linux iteration rules](knowledge/common/kernel-design.md#lk-core-ext4-008--linear-directory-iteration)
for the choice of iterator. The earlier [block observation](#checking-the-first-directory-block)
can identify names in a one-block plain leaf even when hash ordering
prevents a linear listing.

### Starts and continuation positions

TK-DEC-476 keeps the absolute start of each active slot. The next
active start closes the previous row. Only the inode length can
close the last one. The [directory reader](kernel/filesystems/ext4-directory.t)
translates all eight ext4 type values without deriving permissions
or target identity from a hint.

| Name | Inode | Slot start | Linux cookie | Linux type | x86-64 width |
| --- | ---: | ---: | ---: | ---: | ---: |
| `.` | 2 | 0 | 12 | 4 | 24 |
| `..` | 2 | 12 | 36 | 4 | 24 |
| `bin` | 11 | 36 | 1036 | 4 | 24 |
| `shell` | 13 | 1036 | 1052 | 8 | 32 |
| `alt` | 13 | 1052 | 2048 | 0 | 24 |

Here `bin` ends at 48. A free slot occupies the rest of the
record area, a checksum tail closes block zero, and block one begins
with a 12-byte free slot. The next visible start is 1036. A second
name for inode 13 carries an unknown hint. Repeating an active name
anywhere, including a later `.` or `..`, invalidates the walk.

### One root throughout

TK-DEC-477 begins with the [allocated root](kernel/filesystems/ext4.t).
The [two-block input](tools/device-tree/test_ext4_iteration.py) maps
the two logical blocks to physical blocks 25 and 29. After tickets
11 through 14 for the initial metadata, the reader selects the
following 1024-byte ranges relative to the partition.

| Ticket | Offset | Selection |
| ---: | ---: | --- |
| 15 | 3072 | Allocation bitmap for block 25 |
| 16 | 25600 | First directory block |
| 17 | 3072 | Allocation bitmap for block 29 |
| 18 | 29696 | Second directory block |

The owner supplies the same ticket and capacity for request and
receipt. The walk recomputes the range from its retained state,
rejects previous tickets and checks each delivery. `root-walk-rows`
returns no listing until the complete sequence succeeds. The caller
can distinguish failure from a pending request with `root-walk-failed?`.
The values alone cannot establish that the caller retained a single
live request or that the storage was stable during both reads.

The one-block control retains a usable mapping for block 25 with
the compatible index feature enabled. The walk declines the linear
request. With the feature clear, the same contents yield three names,
ending with cookie 1024. The two-block case uses the feature with
the inode index flag clear. Removing the allocation for block 29
stops the walk before the second data request. A valid checksum on
a second occurrence of `bin` still leaves every row unavailable.

### Returning the measured pages

TK-DEC-478 passes the resulting rows through the
[VFS directory owner](kernel/vfs/directory.t) and
[x86-64 encoder](kernel/arch/x86_64/vfs/dirent64.t).
The test compares every offered byte to a separately
[packed record](tools/device-tree/test_dirent64.py).

| Request | Expected result | Next VFS index |
| --- | --- | ---: |
| 48 bytes, confirmation of only 47 | Retain the original position | 0 |
| Repeat for 48 bytes | `.` and `..` | 2 |
| 56 bytes | `bin` and `shell` from separate extents | 4 |
| 24 bytes | `alt` | 5 |
| Another 48 bytes | End of directory | 5 |

The first attempt supplied the VFS staging arguments in the wrong
shape. The corrected caller passes both values together to the
staging function and gives the single resulting page to the encoder.
These confirmations are synthetic. They do not establish that a
user process received the bytes.

### Validation

The initial source used a nested parameter pattern the parser
rejected. The compiler required explicit `Int` bindings for the
offset and position used in the fold. The interpreter needed named
union values unpacked as separate parameters. The first two-block
walk also exceeded the interpreter stack. The walk now returns from
the leaf decoder before resolving another extent, preserving the
same block map and inputs. The passing examples establish no general
stack bound.

Two versions of `test_receipt` stopped with code 241 after the file
interpreter result. Neither report confirms the first compiler build
or explains the exit. One version requested the full failed state.
The next asked only whether each walk failed. The final comparison
uses one receiver for a table of returned values, with separate
outcomes for the stale generation, wrong location, wrong count,
reused ticket and a matching control. It checks a missing receipt
separately. No memory, swap or deadline setting changed.

All 16 iteration cases passed, as did the earlier bitmap, block
delivery and first-block listing cases that share the volume fixture.
Each of the 19 cases passed both interpreter entry points and the
hosted `-O0` and `-O2` comparisons under a 512 MiB limit with zero swap.

High-risk self-review covered the choice of iterator, whole-file
offsets, stale and repeated replies, completion of every allocated
block and the encoded records. The retained values assume a trusted
owner. Indexed iteration, target inode checks, stable media, other
groups, a live root mount and user delivery remain unverified. Name
and ticket comparisons still require work proportional to the prior
entries for each insertion. No disk image, guest or private diagnostic
was used.

## Looking up a root member

[TK-EXT4-LOOKUP-001](design/root-block.md#tk-ext4-lookup-001)
uses the [ordinary inode rules](knowledge/common/kernel-design.md#lk-core-ext4-009--ordinary-directory-targets)
for a plain directory on stable media. The
[lookup examples](tools/device-tree/test_ext4_lookup.py) start with
invented bytes. The two-block case uses the same extents as the
[linear walk](#walking-the-linear-root).

TK-DEC-479 keeps the first ordinary number, journal, three quotas and
orphan file number with the checked primary. Revision zero fixes the
threshold at 11. The example for a later revision sets it to 17 and
reserves five other numbers above it. Changing a reservation without
updating the checksum invalidates the primary. The dedicated reader
can still load root inode 2.

TK-DEC-480 looks for the exact bytes of an ordinary component. It accepts
names up to 255 octets and compares non-UTF-8 data as bytes. It refuses 256, empty names, slash,
NUL, out-of-range values and dot components. Only a complete listing can
establish a miss. A duplicate match, free slot or reserved target leaves
the result unavailable. The root's inode bitmap supplies allocation.

| Component | Inode | Hint | Byte offset in the synthetic group |
| --- | ---: | --- | ---: |
| `bin` | 11 | Directory | 10752 |
| `shell` | 13 | Regular | 11264 |
| `alt` | 13 | Unknown | 11264 |
| `Bin` | Absent | — | No request |

The table starts at 8192. Its slots are 256 bytes wide and count
from inode 1. Tickets 11 to 14 belong to the primary, descriptor,
inode map and root inode. Each directory block consumes one bitmap
ticket and one data ticket. The target needs a fresh ticket, 17 in
the one-block example and 19 in the two-block example.

TK-DEC-481 uses the same selection rules when the reply arrives.
The [inode reader](kernel/filesystems/ext4.t) checks the selected
range and the checksum tied to the inode number and generation.
Two names can refer to the same file. Each retains its own hint.
A separate directory example gives `shell` a regular-file hint and
a directory inode with generation 76. The returned type is directory.
An absent name cannot consume that same reply.

The [metadata comparisons](tools/device-tree/test_ext4_inode.py)
cover seven file types. A regular file can use the high size word
without the large-directory feature. Other types require that feature
to count the high word. The upper accepted length is 2⁶³ − 1. A
larger value, zero links, an unknown mode or the attribute inode flag
prevents an ordinary result even with a correct checksum.

### Validation

The original two-block history comparison ended with code 241 after
both interpreter results. The report confirms neither compiler build
and gives no cause. The initial caller wrote out eight separate slot
checks. The revised caller folds over tickets 11 through 19 and
returns nine separate decisions. It checks the short buffer and the
exact accepted request separately. No bound or deadline changed.

For the receipt comparison, each row starts from the same selected
name. The test refuses a different reply ticket, a matching but reused
ticket, slot 11's offset, a short receipt and too little room. A
matching control succeeds. Separate checks refuse a changed byte and
an otherwise valid inode checksum calculated for slot 11.

All 13 [lookup cases](tools/device-tree/README.md#check-a-root-member)
and three inode summary cases passed. The 12 regression cases covered
the primary seed, descriptor order, inode allocation, block reads and
1 KiB and 4 KiB directory listings. Each of the 28 cases passed both
interpreter entry points and the hosted `-O0` and `-O2` comparisons
under a 512 MiB limit with zero swap.

High-risk self-review covered the ordinary range, reserved numbers,
exact byte matching, hard links, stale replies and checksum identity.
The reader assumes a trusted owner and stable inputs. A verified
target grants no access rights. Other groups, file contents, mount
crossings and publication through the VFS remain open. No image,
device, VM or paused diagnostic was used.

## Reading a regular file

[TK-EXT4-FILE-001](design/root-block.md#tk-ext4-file-001) takes a
[verified member](#looking-up-a-root-member), position and count.
The [byte contract](knowledge/common/kernel-design.md#lk-core-ext4-010--regular-file-contents)
applies to a stable, plain regular file. The examples below use
invented inode 13 and 1024-byte blocks in the same group as the root.

### Selecting an interval

TK-DEC-482 uses [the extent decoder](kernel/filesystems/ext4-extents.t).
It checks the entire inode leaf before using a run. The granted count
is the least of the requested count, the remaining file length and
the number of bytes before the next block. The EOF case supplies
nothing, even when the file ends inside an allocated block. A hole
or unwritten run has no data request. A missing external node or bad
map gives no answer.

The [range tests](tools/device-tree/test_ext4_extents.py) place
directory blocks at 25 and 29. A file run covering 28 and 29 is
unavailable even when the requested block is 28. A later overlapping
run also invalidates the first choice. A run covering 26 through 28
is disjoint. The upper logical boundary case selects one
zero at the last byte of a sparse file spanning 2³² − 1 logical
blocks without creating a list of that length.

### Checking the replies

TK-DEC-483 retains the member and tickets while selecting the
[bitmap and data](kernel/filesystems/ext4.t). Ticket 17 selected
the inode. Ticket 18 requests the block bitmap at byte 3072.
Ticket 19 can request data block 30 at byte 30720 only after a
valid bitmap reply. A cleared allocation bit with a valid checksum
cannot satisfy the request. The selection also excludes the known
inode table and a directory inode with a regular-file hint.

The [receipt comparison](tools/device-tree/test_ext4_file.py)
checks an absent receipt, stale generation, wrong location, wrong
count, different ticket, reused directory or bitmap ticket and a
matching control. A correct reply carries the whole block. In
`test_partial`, a five-byte file starts with `abcde` and the rest
of the block starts with `AFTER`. A read of ten bytes at position
1 returns only `bcde`.

### Advancing through the file

TK-DEC-484 retains the checked layout and up to four initialized
file runs in the cursor. The reader checks both leaf maps once.
The caller can ask for another piece only after a nonempty result.
A checked empty result ends the request. Advancing a pending,
failed or empty state fails. The cursor tracks storage progress.
It cannot advance a user's open file description.

| Position and count | Input | Expected pieces |
| --- | --- | --- |
| 1021, 7 | Block 30 ends in `XYZ`, then block 27 starts with `HELLO` | `XYZ`, `HELL`, then empty at 1028 |
| 1022, 12 | Hole, then an unwritten extent, length 1029 | Two zeros, five zeros, then empty at 1029 |
| 1023, 4 | Hole, then a free block in an initialized extent | One zero, then failure |

The first case refuses tickets 11 through 19 on the second block.
It requests the bitmap again with ticket 20 and the data with
ticket 21. The result follows logical order despite the lower
physical address of the second block.

### Toolchain findings

The interpreter first rejected a function with more than two
operands and then a tuple argument. An explicit type on the pair of
maps showed that `root` referred to the session scope. Naming the
directory map explicitly fixed the binding. The hosted compiler
rejected nested optional results. A flat tuple now keeps the
logical block, offset, amount, storage decision and physical run
inside a single optional result. Division has a local zero guard,
including when a rejected block size is present in the caller.

The integrated caller needed separate parameters for named unions.
A named cursor now groups the member and progress. Two earlier
directory interpreter runs overflowed the stack before compilation.
The reader now returns the prepared layout before decoding extents
and retains it for subsequent pieces. Neither change establishes a
general stack bound.

Several early multi-piece checks ended with code 241. The fixed
stage labels confirmed both interpreter results in each of those
comparisons. None confirmed the first compiler build or established
why it stopped. The affected cases included successive versions
of the two-block read, completion, sparse ranges, a late failure
and ticket reuse. The hosted compiler separately rejected a fold
over records carrying a list of bytes and another combining an
integer triple with a union state. The range lookup now folds into
a tuple. The receipt loop selects its fixed data by integer step.

The owner checks both maps once per read and carries their result
forward. The [comparisons](tools/device-tree/README.md#check-a-regular-file-read)
keep the same two blocks and seven-byte request for checking bytes,
tickets and completion. The byte check uses `file-accept` to match
the expected position and bytes before advancing. Incorrect offsets
and changed bytes of equal length must both fail. The mismatch
fixture now appends to a typed empty list after the interpreter
rejected an unbound constructor. The ordinary `file-next` path
exercises completion separately. Both operate only on backing data.
No deadline or resource limit changed.

### Validation and limits

All 12 [extent cases](tools/device-tree/test_ext4_extents.py) and
14 [file cases](tools/device-tree/test_ext4_file.py) passed in stages.
The exact-name and two-block history cases also passed after moving
the shared [lookup fixture](tools/device-tree/test_ext4_lookup.py).
I checked the completion labels for each individual case, including
cases that finished before a later failure in the same batch. All 28
passed both interpreter entry points and the hosted x86-64 compiler
comparisons at `-O0` and `-O2` under a 512 MiB limit with zero swap.

High-risk self-review covered the entire leaf, overlap with directory
and metadata blocks, stale replies, allocation, zero fill, continuity
and stopping at the requested byte. The result assumes an authorized
owner and stable storage. The checks cannot establish global block
ownership or the integrity of ordinary file contents. External nodes,
other groups, live access checks, descriptor publication and user
delivery remain open. No disk image, guest or private diagnostic was
used.

## Delivering a regular file read

TK-DEC-485 adds a [range owner](design/immutable-file-description.md#tk-vfs-range-read-001)
alongside the dense and snapshot owners. The existing dense owner
requires one link and all bytes up front. The new owner retains
the view agreed by the provider and the grant. The two names for
inode 13 can refer to the same view. A duplicate shares
the position through a fresh serial. A closed serial cannot be
reused. The last close drops the view.

TK-DEC-486 checks the [full interval and selected count](design/immutable-file-description.md#tk-vfs-read-count-001).
In the small comparison a request for ten bytes of a five-byte file
selects four. After `ab` the next request starts at 2 and still needs
two bytes. Only after `cd` can the caller offer `abcd`. A receipt
of `cdab` has the right size but leaves the shared position at zero.
An exact receipt moves it to 4. A positional read from 2 still leaves
it at 4. At the x86-64 limit the first 256 bytes of a 257-byte file
fit. The next request for the largest signed count fails before
clipping to the remaining byte.

TK-DEC-487 connects a [checked root member](design/root-block.md#tk-ext4-range-001)
to that owner. The [combined fixture](tools/device-tree/test_ext4_vfs.py)
uses an independent expected grant and receipt. The ordinary case
selects the inode through the name `shell`. The two pending steps for
the allocation bitmap and data block produce no piece. The returned
block starts with `abcdeAFTER`. Only `abcde` belongs to the file.

The positional comparison starts at 1022, two bytes before the end
of a hole. The next three bytes lie in an unwritten extent at 1024.
The first piece cannot be delivered on its own. The complete result
is five zeros and the shared position remains zero. In the stale
case only the inode generation changes. The old grant cannot open
the new observation, the new inode cannot supply the old request,
and the next request on the original description still starts at zero.

### Verification of the file view

The interpreter accepted equality on the two optional views. The
hosted compiler rejected it before producing the first executable.
Open now handles an absent observation and an absent grant separately
and compares the present fields. The interpreter also rejected a
tuple parameter containing a named union. The implementation now
binds those fields explicitly and checks the incoming bytes before
appending them to the private result.

All nine [range cases and three combined cases](tools/device-tree/README.md#check-delivery-from-a-regular-root-member)
passed both interpreter entry points and the hosted x86-64 comparisons
at `-O0` and `-O2`. Four [dense file cases](tools/device-tree/test_immutable_file.py)
covering positions, intervals, quantum and confirmation passed the
directory interpreter and both compiler profiles. Each bounded
comparison ran at 512 MiB with zero swap.

High-risk self-review covered the binding of storage and object
identity to each piece, interval ordering, partial disclosure and
the shared position on failure. The inputs model an authorized
owner, stable storage and an exact copy receipt. Live credentials,
global block ownership, native destination validation and actual
user transfer remain unverified. No guest or disk image was used.

## Walking below the root

[TK-DEC-492 to 494](design/root-block.md#tk-ext4-descent-001) extend
the linear walk one authorized component at a time. The
[synthetic directory](tools/device-tree/test_ext4_descent.py) has
inode 11. Its first two physical entries must name 11 and 2. A
deleted slot before either name fails the check. The root still
requires 2 and 2. The reader checks the child's own checksum and
requires the original pair when appending later blocks.

The [extent reader](kernel/filesystems/ext4-extents.t) checks every
range in the new directory against every ancestor. An initialized
first block at 27 cannot justify a later unwritten range that includes
the root block at 25. An ordinary file can supply zeros from a hole or
an unwritten extent without reading any physical data. Every initialized
run must avoid both the immediate directory and older ancestors.
Intervals that touch only at an endpoint are disjoint.

In the [combined comparison](tools/device-tree/test_ext4_walk.py)
the root lookup of `bin` selects slot 11 at byte 10752. The owner
supplies a separate traversal grant for those partition and inode
facts. The expected sequence after the first six tickets is

| Ticket | Observation | Byte offset in the partition |
| --- | --- | ---: |
| 17 | Inode for `bin` | 10752 |
| 18 | Allocation bitmap | 3072 |
| 19 | Directory block 27 | 27648 |
| 20 | Proposed inode read for `shell` | 11264 |

### Checked compiler types

The [compiler model](../src/topal-language/src/compiler_model/model.rs)
used to copy the alternatives of every nested sum when cloning a
checked type. It now shares an immutable slice per declaration.
Rust callers constructing `CompilerSumType` from a vector convert it
with `.into()`. The [constructor](../src/topal-language/src/compiler_model/collect_interface_sources.rs)
still checks all payloads before installing a declaration.
The [compiler test](../src/topal-language/src/compiler_model/tests/models_fundamental_layout_policy_values_as_distinct_nominal_enums.rs)
checks sharing through two uses of `Change` and both paths to its
nested `Progress` payload. Separate modules still have distinct
nominal identities. The [tag order and representation](../spec/compiler.md#topal-compiler-sum-001--sealed-nominal-sum-lowering)
are unchanged.

The eight selected compiler model tests cover nominal decisions,
nested payloads, contextual products, equality, invalid matches,
module scope, variants and private helpers. Four code generation tests
check the nominal aggregate and its debug information, product rows,
nested lists and a string fold. All twelve passed under the approved
1455 MiB compiler budget with swap disabled.

### Directory walk validation

The first implementation returned a tuple of two named unions. The
interpreter rejected that result and an undestructured tuple parameter.
The reader now binds those fields explicitly. Two root name comparisons
and two child path comparisons ended with code 241 after both interpreter
checks and before the first confirmed compiler build. The cause remains
unknown. Sharing repeated zero padding in the lookup fixtures and
sharing checked sum declarations each left an incomplete comparison.

The [implementation](kernel/filesystems/ext4.t) originally put the
same directory information in separate root and child alternatives.
Each alternative with a payload occupies a distinct slot under
[`TOPAL-COMP-SUM-001`](../src/topal-compiler/se-requirements.md#topal-comp-sum-001--private-nominal-union-and-variant-values).
Using one directory representation left a separate timeout at the
60-second `-O0` build deadline. The walk now stores its directory
once and keeps its progress in the action. Only the end action can
publish cookies or answer a lookup. The full path comparison then
passed both interpreters and both hosted compiler profiles without
changing the deadline or the 512 MiB limit.

The grant, parent, loop and overlap comparisons distinguish a bad
grant, an inconsistent directory and a missing name. With an absent
grant or a changed generation the walk cannot start. A checksummed
block naming inode 13 as its parent fails at receipt. Links back to
either directory are unavailable for ordinary descent. A missing
`Bin` alongside a live `bin` produces a definite miss.

The file cases share the same first block, 30, and ask for one byte
at offset zero. Each checks both the regular view of inode 13 and
the absence of a directory view. The containing directory and its
ancestors come from the completed walk. A later run at 25 overlaps
the root even though it misses the immediate directory. A run at 27
overlaps the immediate directory. A run at 26 is disjoint. Only the
last map should allow a request for the bitmap with ticket 21.

In two early comparisons of all three file maps together both
interpreters passed and the `-O0` artifact matched its manifest.
Each ended with code 241 without a confirmed compiled result.
An isolated case for block 26 ended with the same code after the
interpreter results, before the first confirmed build. The current
file window retains just the containing map and ancestor ranges
for extent validation. The cursor still retains the complete target.
The [three separate comparisons](tools/device-tree/README.md#check-a-child-directory)
use a fresh application for each map. The original combined run
remains unverified.

All 13 new hosted cases and 17 regressions passed in stages under
512 MiB with swap disabled. Each case compared both interpreter
entry points and hosted x86-64 results at `-O0` and `-O2`. The
regressions covered four root directory cases, six extent cases,
four iteration cases including a two-block walk, exact name lookup,
a partial file read and [descriptor publication](step-4-source-descriptors.md#reading-a-regular-root-member-through-a-descriptor).
The final three file cases each verified the regular view and
the expected refusal or exact next request. The final descriptor
comparison still read `ab` and requested the next bytes at offset 2.

I treated this as high risk and reviewed grant matching, ancestor
identity, ticket reuse, reserved intervals, publication only at EOF
and separation of directory and file states. This was self-review.
The checked caller assumes a stable view and an authorized owner.
General path resolution, live permission checks, global allocation,
physical delivery and a mounted root remain open. No image, VM or
private diagnostic was used.

## Searching for one name

The [lookup and iteration rules](knowledge/common/kernel-design.md#lk-core-ext4-012--lookup-and-iteration)
can give different answers about a single directory. The
[synthetic root](tools/device-tree/test_ext4_search.py) has one plain
block. Its filesystem supports indexing, but the inode has no index.
Listing it can require hash order and hash cookies. Finding `bin`
requires neither. [TK-DEC-495 to 497](design/root-block.md#tk-ext4-search-001)
let the caller select that one name before the first request.

The [reader](kernel/filesystems/ext4.t) keeps the checks on allocation,
checksums, both leading entries and every block. Even a match in the
first block of two stays unavailable until the second arrives. A
duplicate in the second block invalidates the search. This is stricter
than a Linux lookup that returns on its first match. At EOF the reader
discards the rows and keeps one answer. A valid miss such as `Bin` is
distinct from an unavailable lookup such as an unallocated target.
The caller cannot get a listing or look up a second name from that answer.

The [child search](tools/device-tree/README.md#check-an-exact-directory-search)
supplies `shell` after selecting `bin`. It must have a separate grant
for the checked child. A missing grant, an old generation or a slash
in the next name prevents descent. Listing that child still requires
hash order. The exact search follows the [same ticket sequence](#walking-below-the-root)
as a linear directory. It refuses tickets 11 through 19 and requests
the slot at byte 11264 with ticket 20.

One case supplies a regular file hint and a valid directory inode for
that slot. The result retains the bytes of `shell`, inode 13 and the
translated hint 8. The checked mode gives type 4. A regular file view
is unavailable. Name lookup supplies no permission to read the file
or enter a directory.

In the first grant comparison, both interpreter results matched.
The run ended with code 241 before a confirmed `-O0` build. The report
does not identify the cause. The revised fixture passes the same four
inputs through one call in a fold and checks each answer in order.
It still checks the directory view and listing refusal separately.
Both interpreter modes and both compiler levels passed with the
original 512 MiB limit and swap disabled.

The [twelve search cases](tools/device-tree/README.md#check-an-exact-directory-search)
passed in stages, including the revised grant case. Five existing
cases also passed under the same limit. These covered refusal to
iterate in hash order, a two-block listing, ordinary lookup and the
child listing and traversal grant. Each comparison checked the
directory and single-file interpreter results, then the artifact
and hosted x86-64 result at `-O0` and `-O2`.

This high-risk change was self-reviewed for grant matching, request
freshness, refusal to publish a partial result and separation of
search and iteration. The [source walkthrough](labs/qemu/x86_64/debugging.md#check-a-missing-root-name)
uses fixed byte lists. Indexed inodes, hash cookies, live permission
decisions and storage remain open. No image, VM or paused diagnostic
was used.

### Scheduling one pathname component

[TK-DEC-541](design/root-block.md#tk-ext4-component-load-001) gives
the [filesystem](kernel/filesystems/ext4.t) responsibility for the
next read after an exact search begins. The owner starts a
`component-load` with that walk, a ticket interval and reusable
capacity. It asks for `component-request` and passes the reader
report to `component-return`. The loader keeps the selected region,
request and checked predecessor. It accepts a waiting report without
data and checks each completed delivery before decoding it.

The [small cases](tools/device-tree/test_ext4_component_load.py)
start with an allocated root. Tickets 11 through 14 have already
been used. For a single block the new requests are as follows.

| Ticket | Byte offset | Count | Purpose |
| ---: | ---: | ---: | --- |
| 15 | 3072 | 1024 | Check allocation of block 25 |
| 16 | 25600 | 1024 | Search the complete directory |
| 17 | 10752 | 256 | Verify inode 11 for `bin` |

With 17 as the exclusive end, the miss for `Bin` was complete.
Only the delegated search retained the original `Bin/shell` request
for `missed-open`. The hit for `bin` needed another ticket. Exhaustion
gave neither a target nor a miss. With 18 as the end, the reader
returned the directory after verifying the selected slot. It retained
1024 bytes of capacity throughout.

For two blocks, finding the name in the first block left the search
pending. Tickets 17 and 18 selected another bitmap read and block
29. The slot request moved to ticket 19. Changing the final checksum
byte prevented the request. A listing, an earlier ticket, insufficient
capacity and an empty interval all failed admission. A changed
generation, ticket, offset, count or length prevented advancement.
Cancellation survived a late reply. A contradictory report and
completion without data both produced a read failure.

A second [granted search](design/root-block.md#tk-ext4-descent-001)
starts from the verified directory. It cannot reuse ticket 17.
Tickets 18 through 20 read the bitmap, child directory at block 27
and inode 13 at offset 11264. The final target retained `bin/shell`,
the regular file mode and the five-byte length. This verifies
metadata only. No file data or process image was loaded.

The first representation kept a directory in each of several
alternatives. The [hosted compiler](../src/topal-compiler/src/codegen/llvm_types_and_runtime.rs)
gives each payload its own fields. The child comparison and the
combined queue comparison both ended with code 241 after the file
interpreter result and before a confirmed `-O0` build. The reports
do not establish a cause. The revised loader keeps one walk and a
separate pending selection, miss or checked inode. Projecting the
target reuses the exact search on the retained walk. It accepts no
new name, inode number or delivery.

All eight [component comparisons](tools/device-tree/README.md#check-the-component-loader)
passed with the revised loader in both interpreter modes and on
hosted x86-64 at `-O0` and `-O2`. A record sealed for inode 13
at the location selected for inode 11 produced neither a target nor
a miss. A completed target survived a late contradictory report.
Each run checked the source, dependencies and fresh executable before
execution under the 512 MiB limit with swap disabled and 60 seconds
per invocation.

### Looking up a stat request without opening the file

[TK-DEC-558](design/root-block.md#tk-ext4-stat-path-001) distinguishes
a [stat query](kernel/filesystems/ext4.t) from an open and from an
independent search. In the [child comparison](tools/device-tree/README.md#check-a-stat-lookup-without-an-open)
the namespace delegates `bin//shell` to owner 7 with no final follow
and a budget of three links. The allocated root and its search grant
select `bin`. Tickets 15 through 17 verify the directory and inode 11.
The next grant selects `shell` with tickets 18 through 20. The checked
path is `bin/shell`. The original spelling survives both selections.
Neither supplies an open request or allocates a descriptor.

The [admission cases](tools/device-tree/test_ext4_path_stat.py)
change the owner, path spelling, final follow decision, budget or
view. Each change prevents traversal. Ending the ticket interval at
18 permits verification of the parent only. A complete miss retains
the stat request. Neither cancellation nor a failed read confirms
the miss.

All four cases passed both interpreter entry points, both hosted
x86-64 builds, artifact checks and results in 252 seconds under
the 512 MiB wrapper.

### Completing a stat search

[TK-DEC-559](design/root-block.md#tk-ext4-stat-result-001) keeps
three decisions separate. The [directory search](#looking-up-a-stat-request-without-opening-the-file)
establishes the name, the inode owner supplies a stable file view and
the [mount owner](design/immutable-file-description.md#tk-vfs-path-stat-001)
confirms which fields are visible. A new request cannot consume the
old observation merely by selecting the same inode.

The [component cases](tools/device-tree/README.md#check-a-stat-result-by-name)
use a five-byte file with two allocated sectors. They compare the
original spelling, complete view and attributes, and withhold the
result for a changed follow decision, stale view, unfinished read or
absent confirmation. The regular file `shell/` requires a directory.
The first missing component in `lost/child` terminates the search
before an inode read. These two outcomes give `ENOTDIR` and `ENOENT`
respectively, with no fields.

The [file owner comparison](tools/device-tree/test_range_file.py)
uses mount 9, storage owner 7, description 11 and encoded device 256.
It obtains identical attributes by name and by descriptor, including
timestamps and allocated sectors. A different owner, spelling, follow
choice, allowance, inode generation or group prevents publication.
The identity-mapping constraint and stable-view requirement still
apply. All three component cases and four file owner cases passed in
both interpreter modes and both hosted builds (`-O0` and `-O2`),
including artifact checks, under the 512 MiB limit. Live credentials,
mount changes and general link resolution remain open.

### Observing a directory member

[TK-DEC-560](design/root-block.md#tk-ext4-stat-directory-001) keeps
the type separate from the permission and special bits through the
[mount decision](design/immutable-file-description.md#tk-vfs-path-stat-001).
The [component comparison](tools/device-tree/README.md#check-a-directory-stat-result)
uses inode 11 in the last available read, ticket 17. Both `bin` and
`bin///` select the same directory with length 1024, two links and
two allocated sectors. Each reply retains its own request spelling.
There is no ticket for reading the directory contents.

A remaining name, including an unresolved dot, cannot give the
directory's attributes. Zero sectors or flags outside this profile
also withhold the result. A missing grant, another view, changed
follow decision or withdrawn stability confirmation gives no fields.
These cases provide no lookup error.

The [mount comparison](tools/device-tree/test_range_file.py) uses a
different directory with three links and the set-group-ID bit. Its
visible mode must be `042755`. A regular-file grant on this directory
or a directory grant on the regular file withholds the record. A
pair of type 10 claims cannot turn these directory fields into
[short link attributes](#observing-a-short-link).

All eight component cases and five mount and file cases passed in
both interpreter modes, both hosted x86-64 builds, artifact checks
and results under the 512 MiB limit. The terminal mount has its own
selection below.

### Reading a private program from the completed search

[TK-DEC-573](design/root-block.md#tk-ext4-program-load-001) retains
the ext4 target behind the [private reference](step-4-runtime-environments.md#acquiring-the-mounted-program).
The [component comparison](tools/device-tree/README.md#check-a-private-program-on-ext4)
uses the original query for `bin//shell` with final following enabled
and three expansions left. No application open proposal exists.
The directory and final inode consume tickets through 20. The
owner confirms private description 41, the query and inode 13.

Ticket 21 selects bitmap block 3. Ticket 22 selects block 30.
The five bytes of `abcde` exclude the adjacent `TAIL`. Only the
receipt for description 41, offset 0 and length 5 can complete
the collection. A later one-byte read at offset 2 uses ticket 23
and checks allocation again. The earlier inode ticket cannot
start the read. A changed description cannot use the collection.

An unconfirmed or changed query, unstable view, incomplete search,
cancelled lookup, wrong generation, zero identity, short block
capacity or out-of-range request supplies no data. Separate cases
cover a completed no-follow query, a directory and a regular inode
with a trailing separator. The storage owner must still keep the
verified member and the description pinned for the same operation.

The four private cases passed in 356 seconds under 512 MiB. Both
interpreter modes and both hosted x86-64 builds, artifact checks
and result comparisons passed at `-O0` and `-O2`. The existing
pathname metadata and application open controls passed again
in 91 and 75 seconds respectively. These inputs consist of
synthetic records, byte lists and receipts.

### Acquiring storage from the program search

[TK-DEC-608](design/root-block.md#tk-ext4-program-acquire-001)
uses the [idle reader's selection](step-4-elf-interpreter.md#keeping-the-mount-selection-with-a-private-reader)
to acquire storage from the completed [ext4 search](kernel/filesystems/ext4.t).
The [hosted main file comparison](tools/device-tree/README.md#check-the-main-file-from-lookup-to-storage)
starts at admission for `/tmp/shell`. It reads the directory and
inode 13, maps the regular file to object 101 and checks a supplied
execution decision before opening private description 41.

The storage grant confirms that object, description and view. A
256-byte prefix ticket requests five bytes from the provider. Tickets
18 and 19 read the allocation bitmap and data block 30. Only
`hello` reaches the VFS. Four more bytes in the block lie beyond
the recorded size. Retirement restores the same binding and release
closes the main reference.

The refusal case changes the search, namespace receipt, reader or
owner grant independently. Even when the reader and grant agree on
the root directory's view, it cannot replace the selected inode.
Missing, stale or inconsistent evidence supplies no storage.
Both cases passed in 251 seconds under 512 MiB with swap disabled.
They checked both interpreter modes and hosted x86-64 builds,
artifacts and results at `-O0` and `-O2`, including 15 refusals.
The owner must enforce live rights, preserve a stable medium and
keep all ticket intervals disjoint.

### Attaching a second search to existing storage

[TK-DEC-610](design/root-block.md#tk-ext4-program-attach-001)
connects the [VFS attachment](step-4-elf-interpreter.md#attaching-to-the-completed-name-read)
to the [ext4 owner](kernel/filesystems/ext4.t). Independent grants
can be valid for files unrelated to the active load. Before joining,
`program-search-attach` checks the main object and description against
idle storage. It checks the original name and both identities against
the second search's origin, and the remaining four fields against the
second provider. The same provider must pass storage acquisition.

The [attachment case](tools/device-tree/README.md#check-the-interpreter-storage-attachment)
uses two descriptions of inode 13. The simulated namespace kept
`/tmp/link` and delegated `shell` with 39 of 40 links remaining.
Changing only the retained name to the final component must fail.
Each other field changes independently too. The first grant spans
[21, 25) and has already consumed 21 and 22. The second spans
[25, 27). Starting from the joined state, description 41 must next
request 23, while description 42 must request 25.

The first directory evaluation rejected a payload name in a multiline
branch. After moving the match into a helper, it rejected an untyped
nested list constructor in the caller. Using the two typed names
directly fixed the fixture. The seven key changes and ten other
refusals passed, including a busy, substituted or already paired
main file, an incomplete search, a changed allowance, missing key
or provider, unstable media and overlapping grants. Both interpreter
modes and the hosted x86-64 builds, manifests and replies at `-O0`
and `-O2` passed in 166 seconds under 512 MiB with swap disabled
and 60 seconds per invocation.

### Reading the interpreter selected by the main file

The [two comparisons](tools/device-tree/README.md#check-the-interpreter-from-name-to-storage)
share five expected VFS requests and responses. In the first,
the x86-64 ELF reader consumes fixed responses and must issue all
five tickets. In the second the reader's current inspection state
supplies each ticket directly to the VFS. Each VFS reply advances
that inspection. The main file is on mount 8. Its three windows
supply an invented 131-byte prefix, one program table row and the name
`/tmp/shell` with its terminator. The caller supplies the main file
metadata, access decisions and those three provider replies.

The [name answer](step-4-elf-interpreter.md#attaching-to-the-completed-name-read)
remains with object 101 and description 41 during lookup. Mount 7
checks inode 13 and maps the 120-byte regular file to object 102.
The [private pair](step-4-elf-interpreter.md#keeping-the-mount-selection-with-a-private-reader)
now owns description 42 for the interpreter. Only that reader can
obtain storage from this completed search.

| Interpreter request | Allocation and data tickets | Bytes from block 30 |
| --- | --- | --- |
| Header at offset 0 | 18 and 19 | 64 header bytes |
| Table at offset 64 | 20 and 21 | 56 zero bytes |

Both cases check the same selection, file order and versions.
In the combined case the ELF reader supplies the search origin
and link budget. It receives the namespace result and the caller's
permission decision. The completed name window and retained VFS
selection must match that decision before the first interpreter
read. Offering the main binding to the interpreter's storage grant
fails. The live versions are `(101, 41, 131)` and `(102, 42, 120)`.
The released keys supply no versions. Neither table contains a
loadable segment. No file is mapped or executed.

The initial combined caller reused two binding names. After renaming
them, both interpreter modes and the hosted `-O0` comparison passed.
The `-O2` build exceeded 60 seconds, even after sharing identical
inode and header bytes. This led to the separate comparisons below.

The two separate cases passed in 179 seconds. The existing storage
window and missing-path controls passed in 176 and 74 seconds.
Each checked both interpreter modes, hosted x86-64 builds, manifests
and results at `-O0` and `-O2` under 512 MiB with swap disabled and
60 seconds per invocation. Three focused compiler tests embedding
the updated VFS source passed for file read size, seek bounds and
dense extents under 1,455 MiB.

After [bounding parser lookahead and rebuilding both tools](#limiting-lookahead-in-large-modules)
the fixed-reply and combined cases passed together in 169 seconds.
The eight-module caller passed directory and file evaluation, then
hosted x86-64 builds, artifact checks and result comparisons at
`-O0` and `-O2`. The builds took 31 and 55 seconds respectively.
Both cases kept the 512 MiB limit, disabled swap and used the same
60-second deadline for each invocation. Only the interpreter file
gets its bytes from ext4 in this comparison.

### Reading both files on one volume

The [single volume comparison](tools/device-tree/README.md#check-both-program-files-on-one-volume)
starts with admission of `/tmp/app`. The process namespace delegates
`app` to mount 7. Both lookups use one verified root and directory
block 25. Each uses its own bitmap, page and inode tickets.

| Name | Lookup tickets | Inode and byte offset | Object and description | Data block |
| --- | --- | --- | --- | --- |
| `/tmp/app` | 15–17 | 13 at 11,264 | 101 and 41 | 27 |
| `/tmp/shell` | 24–26 | 11 at 10,752 | 102 and 42 | 30 |

The [main grant](#acquiring-storage-from-the-program-search)
covers tickets 18 through 23. The 256-byte prefix request yields
131 bytes. Inspection requests the 56-byte row at offset 64 and
the 11-byte name at offset 120. Only the resulting interpreter
request starts the second lookup. The namespace returns the
selected regular file. Both the reader and [storage attachment](#attaching-a-second-search-to-existing-storage)
consume the retained VFS key. Tickets 27 through 30 supply the
interpreter header and table. Each window first checks allocation
and then receives a complete block from the invented volume.

The oracle checks the requests, actual slice lengths, original
tickets, every returned byte and both interpreter selections. It
expects both versions while the files are held and none after
release. Permissions and block replies are supplied. Neither file
contains loadable segments. This cannot demonstrate live disk I/O,
mapping, execution or a guest boot.

The first directory evaluation exceeded 60 seconds. After [sharing
function tables](#sharing-interpreted-function-declarations), both
interpreter results matched. The comparison then exited with code
241 before a confirmed first build. With [smaller checked types](#sharing-checked-modular-declarations)
the same caller reached the same point. Neither exit establishes
its cause. No compiled answer was confirmed in those runs.

Folding just the bitmap, directory and inode replies for each
lookup left another exit of 241 after both interpreter results and
before a confirmed build. The next caller also folded the main
table and name windows, then the interpreter header and table.
Each iteration issues its own VFS request from the current inspection,
uses two fresh block tickets and keeps both the earlier and latest
observations for comparison. An initial record pair failed the
interpreter's fold state check. The caller now carries the inspection,
readers, storage and observations in a tuple and names the fields
after each fold. That version passed both interpreters and the
`-O0` build, artifact and result checks, then exited with code 241
before a confirmed `-O2` build.

The final caller uses one window loop for each file. The first
main window now participates in the same loop. Only the prefix
receives a format decision. A nested decision block failed with
a discarded value, and an inline list constructor failed name
resolution. The caller supplies one zero status for the prefix
and typed empty lists for the table and name.

The expected output, nine module identities and interpreter entry
points were unchanged. A source comparison also checked that the
shared helpers preserve the generated callers and
oracles for both main acquisition cases, the separate interpreter
acquisition and the interleaved reader case.

The two-file case passed in 119 seconds under 512 MiB with swap
disabled and 60 seconds per invocation. Both directory and file
interpretation matched. Both hosted x86-64 builds, the artifact
checks and the results passed at `-O0` and `-O2`. This timing
is a local observation for the entire comparison. The same tools
also passed the attachment case, including all 17 refusals and
both next tickets, in 110 seconds under the same limits.

### Returning both load inputs from one volume

The [second case](tools/device-tree/README.md#check-both-program-files-on-one-volume)
uses the same directory, inode numbers and five request tickets
as the [metadata case](#reading-both-files-on-one-volume). The
table and name use different byte ranges. The main prefix now
holds 187 bytes. Its 112-byte table starts at 64. Row zero names
the 11 bytes at 176 that select `/tmp/shell`. Row one describes
the main file's read-only data. The interpreter has a single row.

| File | Version (object, description, bytes) | Table index | Virtual start | Stored bytes | Memory bytes |
| --- | --- | --- | --- | --- | --- |
| Main | (101, 41, 187) | 1 | 0 | 187 | 300 |
| Interpreter | (102, 42, 120) | 0 | 8192 | 120 | 120 |

After retiring the final answer the caller rechecks the opening
against the current task. The [idle VFS views](step-4-elf-interpreter.md#observing-all-idle-file-views)
come from the actual reader pair. Both grants have spent their last
ticket and the interpreter comes first in storage. The [ext4 check](#checking-idle-storage-against-both-file-versions)
confirms both versions in main-first order. The [format reader](step-4-elf-interpreter.md#confirming-storage-before-returning-load-inputs)
compares those versions with the decoded inputs. Closing the pair
removes the reader versions.

Both cases use invented block data and permission decisions.
Neither maps memory, copies the 113-byte zero tail or runs an
application.

The initial load case passed directory and file interpretation,
the hosted `-O0` build, artifact checks and result. The comparison
then exited with code 241 before a confirmed `-O2` build. The exit
code alone does not establish a cause. The original control did
not start.

The revised fold keeps a list of the observations for each file.
It replaces the fixed slots for the oldest, earlier and latest
replies. For each case a source comparison confirmed that the 15
expected fields for the main file and the 12 for the interpreter
are unchanged. They include every request, reply byte and ticket.

The revised load case and the metadata-only control both passed
directory and file interpretation, hosted x86-64 builds, artifact
checks and results at `-O0` and `-O2`. Together they took 239 seconds
under 512 MiB with swap disabled and 60 seconds per invocation.

### Reading both segments after grant renewal

The [content case](tools/device-tree/README.md#check-segment-reads-after-renewal)
uses the [same two inode records and load rows](#returning-both-load-inputs-from-one-volume).
It supplies both approvals, the five metadata tickets and the
expected format decisions directly. The six modules cover ext4,
its directory and extent helpers, CRC32C, the private VFS readers
and the portable placement and segment policy. The two directory
lookups complete before either file is read. The separate inspection
case checks how the main name initiates the second lookup.

The caller checks the five VFS answers and all their bytes. The
last answer leaves the interpreter first in storage. The main
cursor is at 24 and the interpreter cursor at 31. Both grants
are spent. [Renewal](#renewing-a-grant-without-a-new-lookup)
assigns [31, 33) to description 41 and [33, 35) to description 42.
The [segment policy](design/elf-placement.md#tk-linux-elf-segments-001)
decides which bytes to read.

| Piece ticket | Table row | Source | Block tickets | Logical destination |
| --- | --- | --- | --- | --- |
| 7 | Main 1 | 187 bytes from block 27 | 31, 32 | [4096, 4283) |
| 8 | Main 1 | 113 zeros | None | [4283, 4396) |
| 9 | Interpreter 0 | 120 bytes from block 30 | 33, 34 | [8192, 8312) |

Both stored pieces require a bitmap check followed by their file
block. Each receipt compares the reader bytes with a separate
fixed observation. The zero tail has neither a read ticket nor a
VFS request. Completion requires both current versions. Using
the unretired final answer instead leaves the layout unconfirmed.
The two rows describe read-only data, so even the completed layout
supplies no startup entry. Actual block I/O, memory placement and
application execution remain unverified.

The first caller used separate delivery code for each content
read. Both interpreter modes and the hosted `-O0` comparison
passed. The `-O2` build exceeded 60 seconds. The revised caller
folds both file reads through the same delivery code. The interpreter
treated a nested block as a task implementation, so the optional
zero step now uses individual expressions. The expected observations
still include each file's VFS request, the two block requests and
every returned byte. A source comparison confirmed that sharing
the volume records and delivery helper leaves the generated callers,
dependencies in identity order and expected results unchanged for
the two inspection cases and the interleaved reader case.

The shared read loop passed directory and file interpretation,
hosted x86-64 compilation, artifact checks and result comparisons
at `-O0` and `-O2` in 132 seconds. The limit remained 512 MiB with
swap disabled and 60 seconds per invocation.
The [nine-module load input case](#returning-both-load-inputs-from-one-volume)
also passed with the revised storage owner and shared fixture in
121 seconds under the same limits.

### From program name to segment contents

The [combined comparison](tools/device-tree/README.md#check-both-segments-from-the-original-name)
starts with the name `/tmp/app`. The [x86-64 inspection](#returning-both-load-inputs-from-one-volume)
asks for the main prefix, table and interpreter name. The name reply
leads to the second search on the same volume. Only after both
interpreter replies does the caller retire the final metadata answer
and check the two file versions against ext4.

The caller gives the resulting order and rows directly to the
[placement policy](design/elf-placement.md#tk-linux-elf-program-001).
It renews both grants on the storage returned by inspection and
continues with the same VFS readers. At each content observation
it checks the main approval and both reader keys against the
accepted tables, then compares their versions and views with storage.
The [content checks](#reading-both-segments-after-grant-renewal)
cover the same two file reads and zero tail as the separate case.
An outstanding final reply withholds the layout. After release,
the closed keys give no versions and the same completed plan
again withholds the layout.

This case uses synthetic block replies, permission decisions and
placement offers. The fixture assembles the staged observations
from the original header, table and name fields before content
delivery. The Python comparison checks each returned byte separately.
It checks read-only content. Live storage, actual page contents,
startup and guest execution remain open.

The interpreter first rejected a duplicate request name. With separate
bindings both interpreter modes passed. The hosted compiler rejected
selecting a field directly on the result of a key lookup at `-O0`.
The revised caller names each key set before using it.
With separate byte literals the comparison ended with code 241
after both interpreter results. The version sharing fixed fields also
passed both interpreter modes and ended with code 241. Neither run
confirmed the first build. The exit code does not establish a cause.
Both compiler profiles remain unverified for the combined comparison.

A source check intercepted the three comparisons before staging.
The ten-module case uses exactly the union of the two smaller module
sets in identity order. Its inspection source through the return of
the load rows matches the nine-module case with one additional
newline. All nine content checks and expected observations appear in
both the six-module and ten-module callers.

Before [grouped deliveries](#using-the-same-delivery-operation-for-seven-windows)
the ten-module file caller had 32,595 bytes including the
preamble and library declarations. Using the [input digest format](tools/device-tree/ext4_queue_inputs.py)
on that source and the ten dependencies gives
`e22fd520008c790dd03fdcd07fd28106a30a54803694d9427a90962d71d3fb80`.
The expected output including its final newline has SHA-256
`e0c5343fef09a4792ac0c51199260df76271183c68be7db1afc246b55a662534`.
These identify the comparison for future compiler work.

The six-module content control passed in 133 seconds. The two
nine-module inspection controls passed together in 238 seconds.
Each passed both interpreter modes, hosted x86-64 builds, artifact
checks and results at `-O0` and `-O2`. All comparisons used 512 MiB
without swap and 60 seconds per invocation. High-risk self-review
covered the handoff between owners, stale observations, reader order,
the independent byte checks and the limits of the compiler evidence.

### Comparing the seven-window source and expected output

The [source comparison](tools/device-tree/README.md#compare-the-seven-window-inputs-and-expected-answer)
checks the exact module selection with the same function as the
LLVM measurement. It computes a separate digest for the expected
output. The [checks](tools/device-tree/test_ext4_measurement.py) passed
for the original output digest and missing modules. The latter stopped
before dependency hashing, workspace creation or tool use. The three
mocked measurement checks passed too.

The [two child fixtures](tools/device-tree/README.md#compare-the-child-read-inputs)
also include the changed ext4 source at `3fcf8153da99`. The source
comparison gave these new input digests.

| Caller | SHA-256 |
| --- | --- |
| Publication | `05158978091c9f5608fabc91771caf8c6444a7d18eeb684ef0f4728338ad3001` |
| Retry | `80d099b779f5ca9af83393dca11a2d6fc422eb8b5362d61dbe0bcb8dff4b3201` |

These identify inputs only. Their earlier compiler measurements
remain tied to the older inputs.

### Measuring the combined ext4 caller

The [text measurement](tools/device-tree/README.md#measure-the-combined-ext4-caller)
matched the [ten-module input](#from-program-name-to-segment-contents).
The source, dependency list, profile, target and LLVM digest matched
the hosted artifact manifest under 512 MiB without swap. The compiler
at `7e5c80716900` emitted 61,779,573 bytes of LLVM text at `-O0`.
The 1,362 private `fastcc` definitions and the rest of the module
contained 21,830 `phi`, 38,450 `insertvalue` and 34,550 `extractvalue`
lines. The main function alone used 4,083,469 bytes.

That measurement stopped before assembly and linking. It does not show
which stage ended the earlier comparison. A simulated emission failure
made one compiler call, reported no measurement and left no workspace.
The [publication and retry inputs](#retrying-a-child-read-after-a-failed-copy)
still matched their recorded post-renewal digests in a source check.

### Constructing a nested union inside a branch

The [hosted compiler](../src/topal-compiler/src/codegen/generator_emit_decision_phi.rs)
can [join complete unions](#joining-whole-hosted-unions) that a branch
constructs. It evaluates the selected action once and assembles that
branch's tag and payload before leaving its block. A branch returning
an existing aggregate still supplies that operand. For a payload-free
alternative the previous constant rules apply. The merge requires a
complete operand of the same nominal type from every predecessor.

This applies to ordinary hosted data when an alternative holds another
union directly or inside a tuple. Lists and optional values hold
pointers. A record with field order information prevents the new path.
The [emission tests](../src/topal-compiler/src/codegen/hosted_definitions_tests.rs)
check the location and count of the payload call, the exact incoming
operand, an empty alternative and an inactive record with two order
fields. Top-level tuple decisions still join individual fields.
The freestanding path retains its previous lowering.

With the same [ten modules and caller](#measuring-the-combined-ext4-caller)
the hosted `-O0` measurement gave the following counts. Both outputs
contained 1,362 private `fastcc` definitions and a 4,083,469-byte main
function. The counts measure emitted text only.

| Hosted lowering | LLVM bytes | `phi` lines | `insertvalue` lines | `extractvalue` lines |
| --- | ---: | ---: | ---: | ---: |
| Before | 61,779,573 | 21,830 | 38,450 | 34,550 |
| Construct on the selected branch | 49,763,512 | 3,055 | 14,352 | 13,951 |

All 18 hosted definition tests and four tuple, record and fold controls
passed under the 1,455 MiB compiler budget. The ten-module comparison
still ended with code 241 after both interpreter results and before a
confirmed first build under 512 MiB. The smaller text alone did not
resolve that gap.

### Sharing a hosted source location

A single source span can account for many field reads when the
compiler lowers a large file state. Each read previously requested
its own LLVM `DILocation` definition, even when the fields referred
to the same expression. The [hosted emitter](../src/topal-compiler/src/codegen/generator_new.rs)
now starts an empty location table for each private function and
for the application body. During emission of that function, each
scope and starting byte has one [location](../src/topal-compiler/src/codegen/debug_info.rs).
The source map is fixed. The span end does not contribute to the
line or column. An instruction keeps its location reference even
when another instruction uses the same definition.

The [source location check](../src/topal-compiler/src/codegen/hosted_definitions_tests.rs)
uses a multibyte character before the disputed column. It compares
both line and column, separates adjacent positions and different
scopes, and checks reuse after an intervening position. The next
function gets an empty table. Freestanding emitters do not enable
this table. All 23 focused compiler tests passed.

The [same ten-module measurement](#measuring-the-combined-ext4-caller)
now emitted 21,231,483 bytes, including 14,454 location definitions
occupying 854,441 bytes. The private definition count and all three
instruction counts matched the [preceding measurement](#constructing-a-nested-union-inside-a-branch).
The main function used 4,071,692 bytes with the same 179 calls,
360 joins and 1,127 field insertions.

Together the two changes reduced the LLVM text by 65.6% from the
original measurement. The combined comparison passed both interpreter
modes again under 512 MiB without swap, then ended with code 241
before confirming the first build. The cause remains unknown.
Neither compiled result is verified for the ten-module input.

With the same compiler, the six-module segment content control
passed in 133 seconds and the nine-module load input control in
119 seconds. Both passed the directory and file interpreter checks,
builds, manifest checks and result comparisons at `-O0` and `-O2`
under 512 MiB without swap and 60 seconds per invocation. High-risk
self-review covered evaluation order, inactive alternatives, source
map stability, scope separation and the limits of these controls.

### Using the same delivery operation for seven windows

The [shared caller](tools/device-tree/test_ext4_program_ranges.py)
passes each bitmap and data delivery to the [storage owner](#applying-completed-block-deliveries).
The main file inspection, interpreter inspection and segment reader
all use that operation. The caller still records the bitmap request
before delivery and the data request observed by the reader. VFS
confirmation remains a separate step. The three loops cover five
metadata windows and two content windows. The zero tail issues no
storage request.

A source check intercepted the [combined comparison](#from-program-name-to-segment-contents)
and [LLVM measurement](tools/device-tree/README.md#measure-the-combined-ext4-caller)
before either ran. They supplied identical caller text and the same
ten modules in identity order. The 32,285-byte caller and current
dependencies give input SHA-256
`16d3cc56d75adca62de9b6cac3462887d7ea0f7dfc1607d431b0c9cf2617aa48`.
The expected output digest is unchanged. The manifest comparison
confirmed that input for the hosted `-O0` text measurement.

| Delivery loop | LLVM bytes | Main bytes | Main private calls | Main joins | Main field insertions |
| --- | ---: | ---: | ---: | ---: | ---: |
| In each caller | 21,231,483 | 4,071,692 | 179 | 360 | 1,127 |
| In ext4 | 21,255,418 | 3,756,114 | 173 | 354 | 1,064 |

Both modules had 1,362 private definitions. The main function
shrank while total text grew slightly. Both interpreter modes passed
the complete comparison. The command ended with code 241 before
confirming the first build. The cause remains unknown and both
compiled results for the combined comparison remain open.

The [interleaved comparison](#alternating-the-two-vfs-readers) passed
in 121 seconds. It uses two descriptions of the same inode, returns
to the first description after the second read and rejects a crossed
receipt. It checks that an outstanding answer or active read withholds
both versions and that the pair is available again after retirement.
The six-module segment control passed in 134 seconds and the
nine-module load input control in 123 seconds. All three controls
passed both interpreter modes, hosted x86-64 builds, artifact checks
and results at `-O0` and `-O2`. Each comparison used 512 MiB without
swap and 60 seconds per invocation. High-risk self-review checked
the delivery order, both observations, isolation of the other file
and preservation of every expected byte in the combined case.

### Checking storage against a single reader observation

The [inspection caller](tools/device-tree/test_ext4_program_files.py)
now takes the [reader keys and views together](step-4-elf-interpreter.md#returning-private-keys-and-views-together)
after retiring the last metadata answer. The current main approval,
interpreter retention, ordered versions and ext4 comparison all use
that observation. Renewing the two storage grants does not change
the VFS state.

The [segment caller](tools/device-tree/test_ext4_segment_reads.py)
refreshes the observation before requesting a piece, while its answer
is outstanding, after retirement, after handling the possible zero
tail and at completion. Each check obtains the current approval from
the main key, compares both keys to the inspected files and gives
storage the views from that same observation. An outstanding answer
withholds the whole set. The caller still checks that neither that
observation nor the keys after release can confirm a completed layout.

The source comparison found the same ten modules in identity order
for measurement and execution. Both selected a 32,649-byte caller.
The [input digest](tools/device-tree/ext4_queue_inputs.py) is
`e647e0407870a8e3af5ba845b725e5c04ae15fa5a324565cc634e353e2d14c0d`.
The [expected output digest](#from-program-name-to-segment-contents)
is unchanged. Both interpreter modes passed the complete comparison.
The command ended with code 241 before confirming the first build.
The cause remains unknown. Neither compiled result is confirmed for
this input.

The inspection source through the return of both load inputs matched
the nine-module control. All five later observation sites paired the
views with keys from the same state. The nine content checks and
their expected output matched the six-module control. These source
comparisons took place before staging any modules.

A separate hosted `-O0` emission confirmed the input digest and
fresh LLVM manifest. It produced 21,270,573 bytes of text with
1,363 private definitions. The main function used 3,750,030 bytes
and 166 private calls. This check at `125f3f8d95c9` stopped before LLVM
assembly. It cannot identify the last compiler stage in the executable
comparison.

The nine-module inspection control passed in 122 seconds and the
six-module content control in 133 seconds. Both passed directory and
file interpretation, hosted x86-64 builds, manifest checks and result
comparisons at `-O0` and `-O2`. The limit remained 512 MiB without
swap and 60 seconds per invocation. High-risk self-review covered the
idle state used for renewal, the outstanding reply, fresh approval
checks on each reader transition and the separate release result.

### Verifying LLVM text before publication

`TOPAL-COMP-LLVM-001` requires assembly and verification of every
module. Previously, a request for unoptimized LLVM text could publish
the original text without either step. The [hosted compiler](../src/topal-compiler/src/toolchain.rs)
now runs `llvm-as` and passes its bitcode to `opt` for every output
kind. Verification runs last in the pass list. When there are no
transformations, the compiler publishes the exact original bytes
after verification. A transformed text request publishes the text
from `opt`. Neither request generates an object or links an application.

The [mocked calls](../src/topal-compiler/src/toolchain_llvm_tests.rs)
checked both text forms. Assembly and verification failures stopped
before publication and preserved both prior files for text, object
and executable requests. Both tests and the foreign symbol and source
identity controls passed. The [reader cases](tools/device-tree/test_program_ranges.py)
`test_observation` and `test_provider` passed both interpreter modes,
hosted builds, artifact checks and result comparisons at `-O0` and
`-O2`. These cases exercise executable output.

The [ten-module measurement](tools/device-tree/README.md#measure-the-combined-ext4-caller)
matched the [same input](#checking-storage-against-a-single-reader-observation)
under 512 MiB without swap. The compiler assembled and verified the
module. Its manifest matched the source, dependencies, target, profile
and all 21,270,573 output bytes. The SHA-256 of the 1,363 private
`fastcc` definitions and `topal.main` in file order was
`2294cf890cbf50482193fd3f0346d2b9004f3c7d25b80f895da18af90a93d533`.
The 13,960 field extractions occupied 4,455,939 bytes. This separate
build cannot locate the earlier executable failure or establish a
compiled result for the combined read.

### Formatting field reads after selecting uses

The [compiler](../src/topal-compiler/src/codegen/ll_value.rs) previously
formatted a complete `extractvalue` line for every possible field while
lowering a product or union. Each line repeated the aggregate type,
including on paths that would later discard the line.

The function body now keeps one copy of each projected type. It
reserves the value and source location immediately and records the
position among the other instructions. Hosted emission starts with
uses in those instructions, including debug records and loop inputs.
It follows retained fields back to their parents in reverse definition
order. Only then does it print the selected reads in forward order.
The full renderer still prints every field. This changes temporary
storage in the compiler and leaves the generated representation intact.

The [source tests](../src/topal-compiler/src/codegen/hosted_definitions_tests.rs)
compared the full text and debug nodes against eager instructions.
Four reads of one type shared a single type entry. One read survived
hosted selection. The checks included consecutive reads, a block
boundary and a final read after the last ordinary line. The separate
debug, loop, nested tag, union forwarding and location cases passed,
as did both publication tests.

With the same [ten-module measurement](#verifying-llvm-text-before-publication)
as `142123c7bf23`, the input and function digests matched. The entire
verified module again occupied 21,270,573 bytes with unchanged counts.
The complete read passed directory and file interpretation, then
ended with code 241 without confirming the first build. Neither
compiled result is confirmed. The code does not establish a cause
and matching text does not measure peak memory. Both VFS controls
passed both interpreter modes, hosted builds, manifests and results
at `-O0` and `-O2`. The comparisons retained 512 MiB without swap
and 60 seconds per invocation.

### Keeping complete values for local debug copies

The [hosted compiler](../src/topal-compiler/src/codegen/generator_new.rs)
used to rebuild a local tuple or record field by field even when
the exact value was still available from a call. That work supplied
the debugger's private copy. The call had already returned the
complete value.

The [field check](../src/topal-compiler/src/codegen/ll_value.rs)
now follows every operand back to its projection. It requires the
same aggregate, type and position throughout, including nested
products and every display-order index after the named fields.
A changed field, mixed source, reordered index or field-wise join
requires reconstruction. The check applies only to plain hosted
products. Arguments, return values, control-flow joins, debug
storage, alignment and declarations use the existing rules.

Eight [focused checks](../src/topal-compiler/src/codegen/hosted_definitions_tests.rs)
and [boundary regressions](../src/topal-compiler/src/codegen/tests/emits_target_platform_runtime_and_debug_metadata.rs)
passed in total. A function returned a tuple containing a record
constructed in reverse label order. Its return still built the full
aggregate. The local debug store used that result directly. Reversing
the recorded order indexes required rebuilding the value with both
indexes in the changed order. Mixed, reordered, missing and replaced
tuple fields all refused reuse. The freestanding mode control used
the original reconstruction path in memory. These checks cover
generated text. Live debugger inspection remains unverified.

For the [same ten-module input](#checking-storage-against-a-single-reader-observation),
both `-O0` text builds passed LLVM assembly, verification and manifest
comparison. The [function digest](tools/device-tree/README.md#measure-the-child-read-llvm-text)
with direct debug stores was
`b964cba35c44d5b93059fd8c469a3b4c363348240a07041f5da9fbb38750eda4`.

| Hosted lowering | Module bytes | Main bytes | Main insertions | Module extractions |
| --- | ---: | ---: | ---: | ---: |
| Rebuild the local copy at `5dbe0a75a3f8` | 21,270,573 | 3,750,030 | 1,112 | 13,960 |
| Reuse an exact product | 20,656,485 | 3,150,486 | 892 | 13,897 |

The main function retained 166 private calls and 354 joins. The
module retained 1,363 private definitions and 14,462 source locations.
The byte counts measure LLVM text only. A separate `-O2` text
request for [ordinary subtraction](../examples/language/ordinary-functions.t)
passed with LLVM 22.1.6. The manifest matched the source, empty
dependency list, profile, hosted x86-64 target and output digest.

The full seven-window case passed both interpreter checks. It
ended with code 241 before confirming the `-O0` build. The cause
remains unknown. Neither compiled result is confirmed. Both VFS
controls passed in directory and file mode and at `-O0` and `-O2`,
including manifest and result checks. These comparisons kept the
512 MiB limit without swap and 60 seconds per invocation.

### Borrowing bindings while evaluating arguments

The [hosted call emitter](../src/topal-compiler/src/codegen/generator_emit_expression_remaining.rs)
uses the [same argument traversal](../src/topal-compiler/src/codegen/generator_tail_step.rs)
as a tail step. It used to copy the enclosing map for every call.
In the seven-window caller that map includes all earlier reader,
inspection and storage states. A later argument needs a private map
only when an earlier argument contributes captured values.

The traversal now borrows the map until the first nonempty capture
group with another argument left to evaluate. The [capture visitor](../src/topal-compiler/src/codegen/ll_value.rs)
keeps the existing depth-first order. The final operand cannot supply
captures to another operand in that call. Its result still carries
its own captures.

Six [in-memory checks](../src/topal-compiler/src/codegen/hosted_definitions_tests.rs)
passed. The argument tests compared the identity of the map during
evaluation, including an empty capture group and a nested list that
shadows a name twice. The fourth operand saw the second value through
an optional argument. The outer map retained its original value.
The [capture examples](../src/topal-compiler/src/codegen/tests/embeds_and_validates_canonical_native_serialization.rs),
product fold and debug copy checks also passed within those six.

### Sharing union payloads in the compiler

The [private representation](../src/topal-compiler/src/codegen/ll_value.rs)
previously copied every alternative's payload when a binding moved
into a new environment. The two-file example carries several nested
unions in each fold. A clone now shares an immutable slice of slots
within the emitter. Attaching a function capture separates the changed
copy at every shared union along the selected path. LLVM still sees
the same complete declaration-ordered slots.

Thirteen [selected compiler tests](../src/topal-compiler/src/codegen/hosted_definitions_tests.rs)
passed, including a capture inside two nested unions. The test
observed sharing before attachment, a distinct copy after it, an
unchanged payload-free alternative and the capture only on the
intended value. The emission checks covered initialized inactive
fields, record order, nested tags, whole and field-wise joins,
folds, forwarding and the [function examples](../src/topal-compiler/src/codegen/tests/embeds_and_validates_canonical_native_serialization.rs).

With both [argument borrowing](#borrowing-bindings-while-evaluating-arguments)
and shared slots, the [combined measurement](tools/device-tree/README.md#measure-the-combined-ext4-caller)
matched the input and function digests at [`e590b04ea65b`](#keeping-complete-values-for-local-debug-copies).
The fresh manifest matched all 20,656,485 bytes of verified LLVM
text. All instruction and metadata counts matched.

The seven-window comparison passed directory and file evaluation,
then ended with code 241 without confirming the first build. Both
compiled results remain open. The observation and provider controls
passed both interpreter modes, builds, manifests and executions at
`-O0` and `-O2`. These runs kept 512 MiB without swap and 60 seconds
per invocation.

### Reading the completed compiler resource counter

The [text measurement](tools/device-tree/measure_ext4_queue.py) for
the [shared payload build](#sharing-union-payloads-in-the-compiler)
reported 247,528 KiB for the Linux `RUSAGE_CHILDREN` maximum RSS.
It started with a zero reading and issued one compiler request.
The [mocked calls](tools/device-tree/test_ext4_measurement.py) confirmed
that an earlier positive reading suppresses the resource line and a
failed file digest suppresses all measurements, even when the function
bytes still match. No earlier comparable RSS reading is available.

This observation covers the successful text build only. It cannot
separate the compiler and LLVM tools, establish the total memory in
use at any instant, or explain an exit in the executable comparison.

### Applying the storage window to both files

The [five metadata reads](tools/device-tree/test_ext4_program_files.py)
and [two content reads](tools/device-tree/test_ext4_segment_reads.py)
now use [one storage operation](#observing-a-program-window). It
reports the bitmap request, the request before the data arrived
and the offered piece. The caller still sends the piece to the VFS,
collects the corresponding ext4 receipt and confirms that receipt
before returning either owner to idle. The earlier single-report
controls can still inspect the active load before the bitmap.

The [source and expected output check](tools/device-tree/README.md#compare-the-seven-window-inputs-and-expected-answer)
identified a 32,485-byte caller. Its ten-module input SHA-256 was
`ba7c3fe887c098698ce5fdc076344bc65a00d470483240ce38fb4bbbb7e9f74f`.
The expected output digest matched the [original](#from-program-name-to-segment-contents).
Both interpreter modes produced that answer. The hosted comparison
then stopped with code 241 before confirming the first build. The
cause remains unknown. Neither compiled result is confirmed.

The [text measurement](tools/device-tree/README.md#measure-the-combined-ext4-caller)
matched that input and the complete artifact manifest. The private
functions and main had SHA-256
`8f27eb9aab991476052e12451cfe4730e8cb13e9236bc7de6d196a91e5e27e87`.
The completed child maximum RSS was 249,248 KiB. This counter covers
the text build only.

| Hosted `-O0` observation | [Separate start and deliveries](#sharing-union-payloads-in-the-compiler) | Storage window |
| --- | ---: | ---: |
| Private definitions | 1,363 | 1,368 |
| Calls from main | 166 | 151 |
| Bytes in main | 3,150,486 | 2,992,876 |
| Bytes in the module | 20,656,485 | 20,973,040 |
| `phi` lines | 3,061 | 3,068 |
| `insertvalue` lines | 14,065 | 14,092 |
| `extractvalue` lines | 13,897 | 13,927 |

Moving the operation into storage reduced the caller and increased
the total text. The inputs differ. These counts describe the two
source designs and cannot establish a compiler improvement.

The two nine-module inspection cases passed together in 238 seconds.
They covered the original files without load rows and both files
with read-only rows. Both cases compared all five requests and
replies, including the original interpreter selection and release.
The six-module case passed in 132 seconds. It used supplied inspection
decisions and checked all five earlier replies, both renewed grants,
the two content reads, the 113-byte zero tail and refusal with stale
versions. All three controls passed directory and file evaluation,
hosted x86-64 builds, manifests and results at `-O0` and `-O2`. Every
comparison kept 512 MiB without swap and 60 seconds per invocation.
These controls leave the compiled handoff between inspection and
content unverified.

### Carrying idle files through the seven windows

The [inspection](tools/device-tree/test_ext4_program_files.py) and
[segment](tools/device-tree/test_ext4_segment_reads.py) loops now
carry the [idle files](#retaining-only-idle-files-between-reads)
between windows. Starting a read restores the store from those files.
The next step depends on the idle result of the matching VFS answer.
Checking file versions still requires the current views and approvals.
The outstanding VFS answer must withhold those views even after the
storage side has returned to idle.

The [source check](tools/device-tree/README.md#compare-the-seven-window-inputs-and-expected-answer)
gave 32,844 bytes for the file caller and input SHA-256
`45b69ebddbfb154524231436f5ba0675eb9b3f10429c456cfe890889a75a9532`.
The expected output digest matched the [original](#from-program-name-to-segment-contents).
The [text measurement](tools/device-tree/README.md#measure-the-combined-ext4-caller)
matched that input and the complete hosted `-O0` manifest. The private
functions and main had SHA-256
`c369da1c8e30cf7143c3459390b4145f3fe00b2e6f7e3ade4fca8c5a34587095`.

| Hosted LLVM observation | [Full storage in loops](#applying-the-storage-window-to-both-files) | Idle files in loops |
| --- | ---: | ---: |
| Private definitions | 1,368 | 1,371 |
| Calls from main | 151 | 159 |
| Bytes in main | 2,992,876 | 2,552,967 |
| Bytes in the module | 20,973,040 | 20,364,125 |
| `phi` lines | 3,068 | 3,070 |
| `insertvalue` lines | 14,092 | 14,106 |
| `extractvalue` lines | 13,927 | 13,949 |

The idle representation adds calls but reduces the amount of text
for the caller and the module. The completed child maximum RSS was
246,100 KiB for the text build. This covers neither simultaneous
memory use nor the executable build.

The [complete comparison](tools/device-tree/README.md#check-both-segments-from-the-original-name)
passed both interpreter modes and, for the first time, the hosted
x86-64 `-O0` build, artifact check and result. This checks the
handoff from the original name through five inspection reads to the
two content reads, 113 zero bytes and refusal after release. The
`-O2` compiler invocation exceeded its 60-second deadline. There is
no confirmed optimized artifact or result. The run stopped after
141 seconds under 512 MiB without swap.

The [bounded runner](../scripts/run_bounded.py) reported status 1
for its direct child after the test framework reported the timeout.
The [mocked statuses](../scripts/run_bounded_test.py) check that the
runner distinguishes an ordinary exit from termination by a signal
without changing the return value or launch. Older outer statuses
of 241 lack this distinction. The timeout and the successful
unoptimized comparison do not explain those earlier exits.

The standalone comparisons passed both interpreter modes, both hosted
compiler profiles, manifest checks and result comparisons under the
same limits. The two nine-module inspections, including the load
rows, took 232 seconds together. The six-module content case with
supplied lookup and format decisions took 128 seconds. Neither
standalone case verifies the full optimized handoff.

### Sharing caller bindings during analysis

The [seven windows](#carrying-idle-files-through-the-seven-windows)
use the same reader and storage types in many calls. The checked
compiler model used to copy the caller's entire binding table even
when a call added no facts. [Named calls](../src/topal-language/src/compiler_model/analyzer_analyze_range_observation.rs),
[package fields and anonymous calls](../src/topal-language/src/compiler_model/analyzer_analyze_resolved_call_from.rs)
and [retained captures](../src/topal-language/src/compiler_model/analyzer_analyze_function_value_chain.rs)
now borrow the caller's table until the first local binding. Field
initializers still resolve against the caller. A collection step
installs all its parameter bindings in one private copy, retaining
the same order and the same check for duplicate names.

Seven compiler-model tests passed. The [fold tests](../src/topal-language/src/compiler_model/tests/fold_product_rows_into_int.rs)
include a step that shadows two Boolean bindings with integers. The
caller still sees both Booleans after the fold. A duplicate parameter
is rejected. The other cases check defining-context capture, live
root forwarding, nested functions and the exact facts for packaged
function aggregates and scopes.

With both hosted tools rebuilt, the input, expected output and
private function and main digests matched the [idle comparison](#carrying-idle-files-through-the-seven-windows).
The verified LLVM text still had 20,364,125 bytes and 1,371 private
definitions. The completed child maximum RSS for that text build was
248,688 KiB. Both interpreter modes and the hosted `-O0` build,
manifest and result passed. The `-O2` build again exceeded 60 seconds.
The run ended after 142 seconds under 512 MiB without swap. These
results establish no improvement in elapsed time or peak memory.

### Checking for context selections before following calls

The [capture analysis](../src/topal-language/src/compiler_model/analyzer_analyze_resolved_call_from.rs)
used to follow calls twice for each root data binding, even in a
program without context selections. Every successful search must
eventually reach a [direct selection](../src/topal-language/src/compiler_model/function_body_context_member_span.rs).
The parser needs an `@` token to select a defining-context member.
Selecting live root data requires the identifier `root`.

The [checked model](../src/topal-language/src/compiler_model/analysis_setup.rs)
examines the tokens already supplied to the parser, including every
selected module. Either token keeps both searches. Only their joint
absence rules out these captures. Nested lexical bindings, function
arguments, overload selection and parser diagnostics keep their
existing checks.

Eleven compiler-model checks passed. The [token and capture tests](../src/topal-language/src/compiler_model/tests/models_named_constraint_validation_and_refined_base_operations.rs)
cover comments and strings, similar names, either token in appended
source, live root aliases, direct and transitive capture, unavailable
members and ambiguous overloads. The other cases include module
helpers and the [binding checks](#sharing-caller-bindings-during-analysis).

The [text comparison](tools/device-tree/README.md#measure-the-combined-ext4-caller)
matched the input and function digests and all seven counts in the
[idle comparison](#carrying-idle-files-through-the-seven-windows).
The completed child maximum RSS was 248,644 KiB. One invocation
including the wrapper took 5.5 seconds. The previous text comparison
was still running at 17 seconds. These are individual observations.

The [complete comparison](tools/device-tree/README.md#check-both-segments-from-the-original-name)
passed both interpreter modes, the hosted `-O0` build, the manifest
and the executable result. Before confirmation of the `-O2` build,
the wrapper reported that its direct child terminated on signal 15.
The outer status was 241. This report identifies neither the sender
nor the cause. It contains no timeout result and cannot establish
what happened in the earlier runs. The optimized build, manifest
and executable result remain unverified. Both comparisons kept the
512 MiB limit without swap and 60 seconds per invocation.

### Keeping a transfer through all seven reads

The [inspection](tools/device-tree/test_ext4_program_files.py) and
[content](tools/device-tree/test_ext4_segment_reads.py) loops now
start each window directly from the idle files. Each carries the
[transfer](#holding-only-the-active-transfer) through the VFS
collection, reply and final confirmation. No intermediate conversion
to the full store is needed inside the loop.

The first content observation used to be overwritten by the second
one. Now every version supplied while either answer is outstanding
is appended to one list. The expected list remains empty. This also
prevents a correct refusal on the second file from concealing an
incorrect observation on the first. The separate post-retirement
and release checks remain in place.

The first text build stopped before verification. The [compiler](../src/topal-language/src/compiler_model/analyzer_analyze_application.rs)
supports appending integer triples but does not admit the direct
three-item `concat` expression for those lists. The ordered fold uses
`append`. Both [source checks](tools/device-tree/README.md#compare-the-seven-window-inputs-and-expected-answer)
passed. The file caller had 32,729 bytes and input SHA-256
`2db12c2ffa63d75d483ff915613f1a3e9e9979d452a0a2324b8f5dcb5292da3f`.
The expected output digest matched the [original](#from-program-name-to-segment-contents).

The [text comparison](tools/device-tree/README.md#measure-the-combined-ext4-caller)
matched the input and verified the manifest. The private functions
and main had SHA-256
`6cb92db35aebe8173fbd040d37a7dfc313d5a855efd9d40a8c040d39e968c5fe`.
The completed child maximum RSS for this build was 244,144 KiB.

| Hosted LLVM observation | [Idle files between windows](#carrying-idle-files-through-the-seven-windows) | Active transfer within a window |
| --- | ---: | ---: |
| Private definitions | 1,371 | 1,364 |
| Calls from main | 159 | 156 |
| Bytes in main | 2,552,967 | 2,393,469 |
| Bytes in the module | 20,364,125 | 19,219,359 |
| `phi` lines | 3,070 | 3,069 |
| `insertvalue` lines | 14,106 | 14,095 |
| `extractvalue` lines | 13,949 | 13,925 |

The [seven-window comparison](tools/device-tree/README.md#check-both-segments-from-the-original-name)
passed both interpreter modes and the hosted x86-64 `-O0` build,
manifest and exact result. The bounded runner reported that its direct
child terminated by signal 15 (outer exit 241) before confirmation of
the `-O2` build. The report identifies neither the sender nor the
cause. The optimized build, manifest and result remain unverified.

Both [standalone inspections](tools/device-tree/README.md#check-both-program-files-on-one-volume)
and the separate `Ext4SegmentReads.test_contents` comparison passed
both interpreter modes, both hosted builds, manifests and results at
`-O0` and `-O2`. The latter took 90 seconds across all stages. All
comparisons retained 512 MiB without swap and 60 seconds per invocation.
The files and segment contents are synthetic data. No guest ran.

### Using one file cursor in the seven reads

The [shared step](#sharing-a-cursor-between-file-interfaces) changes
the ext4 dependency. Both [source checks](tools/device-tree/README.md#compare-the-seven-window-inputs-and-expected-answer)
passed. The file caller still had 32,729 bytes and the expected output
digest matched the [original](#from-program-name-to-segment-contents).
The input SHA-256 was
`ea14f42f2f99c05019476d04ef8f05cbba53e871c567ad06e629378ef14a3ca9`.
The [LLVM text comparison](tools/device-tree/README.md#measure-the-combined-ext4-caller)
matched that input and the complete manifest. The private functions
and main had SHA-256
`88a8f640cf497f9692555b8792d15f4583d701dd159798e1782c36440a58c40b`.

The module shrank from [19,219,359 bytes](#keeping-a-transfer-through-all-seven-reads)
to 19,112,987. The 1,364 private definitions, 156 calls from main
and 2,393,469 bytes in main stayed the same. The module had 3,070
`phi`, 14,116 `insertvalue` and 13,931 `extractvalue` lines. The
completed child maximum RSS for the text build was 246,544 KiB.
This comparison measures generated text only.

The [complete comparison](tools/device-tree/README.md#check-both-segments-from-the-original-name)
passed both interpreter modes and the hosted x86-64 `-O0` build,
manifest and exact result. The bounded runner reported that its
direct child terminated by signal 15 (outer exit 241) before the
`-O2` build was confirmed. The report does not establish a cause
or identify the last compiler stage. The optimized build, manifest
and executable result remain open. Both comparisons retained 512 MiB
without swap and 60 seconds per invocation.

### Verifying optimized text for seven reads

The [text comparison](tools/device-tree/README.md#check-optimized-text-for-the-seven-reads)
used the [same input](#using-one-file-cursor-in-the-seven-reads) for
two separate compiler calls. The [compiler](../src/topal-compiler/src/toolchain.rs)
assembles the module and verifies it after the selected passes. For
`-O0` it publishes the original text. For `-O2` it asks LLVM to
publish transformed text. Both stop before object generation.

| Hosted x86-64 check | Verified LLVM bytes | Completed child maximum RSS (KiB) |
| --- | ---: | ---: |
| `-O0` | 19,112,987 | 246,804 |
| `-O2` | 21,493,806 | 246,668 |

Both manifests agreed with the caller, dependencies, target, profile,
[optimization provenance](../src/topal-compiler/src/artifact.rs) and
entire output digest. The unoptimized function digest also matched
the preceding record. The optimized request used
`llvm.default-pipeline/22`. Each call retained 512 MiB without swap
and 60 seconds per invocation. Text sizes and completed child counters
cannot establish the cost or outcome of an executable build.

All eight [source and measurement checks](tools/device-tree/test_ext4_measurement.py)
passed. The new cases check selection of the same caller and modules,
accept transformed text without the original function names and
withhold every count when the optimized pipeline is missing from
the manifest. These checks used synthetic records and mocks.
The separate text builds cannot locate the failure in the earlier
comparison. Optimized executable generation and results remain open.

### Renewing both files before the segment reads

The [two content callers](tools/device-tree/test_ext4_segment_reads.py)
now pass the [idle pair from inspection](#renewing-both-grants-together)
to a single renewal. The main file has exhausted its grant at 24
and the interpreter at 31. The proposals use [31, 33) and [33, 35).
The placement check takes its ordered versions from the renewed
files and the same complete observations. Neither reader can begin
a content window using a partial renewal.

The [source and selection checks](tools/device-tree/README.md#compare-the-seven-window-inputs-and-expected-answer)
passed for the full ten-module case. The file caller had 32,699 bytes
and the input SHA-256 was
`1d4dbece06dc204b1d3662efbf2b94b8b8e56c3e295a609d069886caaf0d4a85`.
The expected output digest matched the [original](#from-program-name-to-segment-contents),
including both pieces and the 113-byte zero tail.

The [six-module control](tools/device-tree/README.md#check-segment-reads-after-renewal)
with supplied lookup and format decisions passed in 84 seconds.
Both interpreter modes, hosted x86-64 builds, manifests and exact
results at `-O0` and `-O2` agreed on all five metadata answers,
the new grants, both content windows and the zero tail.

Both [text measurements](tools/device-tree/README.md#check-optimized-text-for-the-seven-reads)
matched the ten-module input, profile, pipeline and output digest.
The unoptimized private functions and main had SHA-256
`34de84ad5b6fbab48b6847b10ebb222aa774962ef24fff51c256b83a3f2d7c49`.
The 1,367 private definitions and 154 calls from main contributed
to a module with 3,071 `phi`, 14,162 `insertvalue` and 13,952
`extractvalue` lines. Main occupied 2,323,891 bytes.

| Hosted x86-64 text | [Separate renewals](#verifying-optimized-text-for-seven-reads) in bytes | Paired renewal in bytes | Paired renewal completed child maximum RSS (KiB) |
| --- | ---: | ---: | ---: |
| `-O0` | 19,112,987 | 18,938,605 | 243,192 |
| `-O2` | 21,493,806 | 21,340,015 | 243,120 |

These are different source inputs. The sizes describe the generated
text and the counters cover each separate text build only.

The [complete comparison](tools/device-tree/README.md#check-both-segments-from-the-original-name)
passed both interpreter modes and the hosted x86-64 `-O0` build,
manifest and exact result. The bounded runner reported signal 15
for its direct child (outer exit 241) before confirmation of the
`-O2` build. The cause remains unknown. The optimized executable,
manifest and result remain unverified. All comparisons retained
512 MiB without swap and 60 seconds per invocation.

### Sizing both grants for the segment reads

The [earlier callers](https://github.com/matslil/topal/blob/98ff91574612e9fbf29f5f976d29fb5de8a99edd/linux-kernel/tools/device-tree/test_ext4_segment_reads.py)
gave the [idle pair](#sharing-one-ticket-interval-between-two-windows)
one supply of tickets, [31, 35). Each load row in this fixture reads
the whole stored file in one window. The versions give the identities
and lengths in file order. The independent content observations and
the expected ticket numbers play no part in sizing the grants.

The main file needs 187 bytes from block 27 and its interpreter needs
120 bytes from block 30. Both grants are exhausted after inspection.
Each file needs a fresh bitmap check and one data block. The expected
ticket pairs remain 31 and 32, then 33 and 34. The main file also
has 113 bytes of zero fill outside its stored range. They require no
storage tickets. This fixture does not establish a budget for several
windows per file or a live queue reservation.

The [six-module control](tools/device-tree/README.md#check-segment-reads-after-renewal)
passed both interpreter modes, hosted x86-64 builds, manifests and
exact results at `-O0` and `-O2` in 85 seconds.

All three [source and selection checks](tools/device-tree/README.md#compare-the-seven-window-inputs-and-expected-answer)
passed for the ten-module case. The file caller had 32,831 bytes.
The [original expected output](#from-program-name-to-segment-contents)
was unchanged, including the final newline.

| SHA-256 | Digest |
| --- | --- |
| Caller and ordered dependencies | `5422f580f6d9852d5f1c033449df2c9e04fec9f5108e9051154e3d27d0bc42a6` |
| Expected output | `e0c5343fef09a4792ac0c51199260df76271183c68be7db1afc246b55a662534` |
| Unoptimized private functions and main | `0e68b3c2f30d9e6706b5492e1425be54814c6579546efe0305b025c877ec0c37` |

Both [text measurements](tools/device-tree/README.md#check-optimized-text-for-the-seven-reads)
verified the input, profile, pipeline and complete output digest.
The unoptimized module had 1,390 private definitions, 3,096 `phi`,
14,365 `insertvalue` and 14,155 `extractvalue` lines. Main occupied
2,330,237 bytes and made 155 private calls.

| Hosted x86-64 text | Verified LLVM bytes | Completed child maximum RSS (KiB) |
| --- | ---: | ---: |
| `-O0` | 19,208,427 | 255,024 |
| `-O2` | 21,732,009 | 254,924 |

These counters cover the separate text builds only. All comparisons
retained 512 MiB without swap and 60 seconds per invocation.

The [complete comparison](tools/device-tree/README.md#check-both-segments-from-the-original-name)
passed both interpreter modes and the hosted x86-64 `-O0` build,
manifest and exact result. The [bounded runner](../scripts/run_bounded.py)
reported signal 15 for its direct child (outer exit 241) before
confirmation of the `-O2` build. The report identifies neither the
sender nor the cause. The optimized executable, manifest and result
remain unverified.

### Using the same plan to size and read

The [two hosted callers](tools/device-tree/test_ext4_segment_reads.py)
check the last idle files against the observed views and versions
before starting a segment plan. They pass its [stored spans and split
rules](step-4-elf-interpreter.md#returning-the-initial-file-spans)
to the [grant calculation](#sizing-grants-for-all-stored-spans).
They check the renewed files against the same observation. The
original plan then issues each read against the current versions.

The two stored spans cover 187 and 120 bytes, respectively. Neither
crosses a 4,096-byte page or the 256-byte transfer limit. Both
grants are exhausted after inspection. The expected bitmap and
data tickets remain 31 and 32 for the main file and 33 and 34 for
its interpreter. The 113-byte zero tail needs no block ticket.
The [split cases](#sizing-grants-for-all-stored-spans) separately
exercise repeated block visits. These two callers still have one
stored read per file.

The three [source checks](tools/device-tree/README.md#compare-the-seven-window-inputs-and-expected-answer)
and both [profile controls](tools/device-tree/README.md#check-optimized-text-for-the-seven-reads)
passed. The ten-module caller has 32,727 bytes. The [expected output](#sizing-both-grants-for-the-segment-reads)
including the final newline is unchanged.

| SHA-256 | Digest |
| --- | --- |
| Caller and ordered dependencies | `0c4a6dc219fd1ec1093bc5cbe26b113e5cdb099611c8e7955b8be70f0cd00eab` |
| Expected output | `e0c5343fef09a4792ac0c51199260df76271183c68be7db1afc246b55a662534` |
| Unoptimized private functions and main | `d8dbd1305330d5040fd885906e4ed96cdd50334fb97eb4b208d7086b9c1d9acd` |

The [six-module control](tools/device-tree/README.md#check-segment-reads-after-renewal)
passed both interpreter modes and both hosted x86-64 builds,
manifests and exact results at `-O0` and `-O2`. The [ten-module
comparison](tools/device-tree/README.md#check-both-segments-from-the-original-name)
passed both interpreter modes and the `-O0` build, manifest and exact
result. The bounded runner reported signal 15 for its direct child
before confirmation of the `-O2` build. The sender and cause are
unknown. The optimized executable, manifest and result remain
unverified. Both cases used 512 MiB without swap and a 60-second
timeout per invocation.

The [separate text checks](tools/device-tree/README.md#check-optimized-text-for-the-seven-reads)
verified the same ten-module input, profiles, pipelines and output
digests. The unoptimized module had 1,429 private definitions and
3,159 `phi`, 14,441 `insertvalue` and 14,310 `extractvalue` lines.
Main occupied 2,324,359 bytes and made 156 private calls. Each RSS
counter covers only the completed child for that text build.

| Hosted x86-64 text | Verified LLVM bytes | Completed child maximum RSS (KiB) |
| --- | ---: | ---: |
| `-O0` | 19,530,952 | 279,044 |
| `-O2` | 22,175,666 | 278,924 |

### Filling private pages from an ext4 file

The [original six-module comparison](https://github.com/matslil/topal/blob/4afeca9ca622a5d29a25144117dd29313696dddf/linux-kernel/tools/device-tree/test_ext4_private_pages.py)
starts with a component search on the synthetic root. The private
VFS reader and ext4 backing refer to object 101, description 41,
inode 13. The caller supplies the approval and a numeric load row.
The file contains the numbers 0 through 119. Nothing reads a host
file as the payload, maps a page or runs those bytes.

The [admitted page builder](step-4-elf-interpreter.md#sizing-storage-from-the-admitted-page-builder)
reports one file span of 120 bytes, a transfer limit of 64 and
128-byte pages. The grant from the search has no tickets left.
Three new tickets fail. Four suffice for a repeated visit to block
30. Each request comes from the same builder, and each actual reply
passes through the [VFS confirmation](#holding-only-the-active-transfer).
The test rechecks both owners' file views after retiring each reply.

| Piece ticket | File range | Block tickets for bitmap and data | Page base | Bytes within page |
| ---: | --- | --- | ---: | --- |
| 7 | [0, 64) | 21, 22 | 256 | [0, 64) |
| 8 | [64, 120) | 23, 24 | 256 | [64, 120) |
| 9 | Zero fill | None | 256 | [120, 128) |
| 10 | Zero fill | None | 384 | [0, 4) |

The [page comparison](step-4-elf-interpreter.md#building-private-pages)
uses independent expected byte lists. Changing byte 0 at ticket 9
invalidated the entire result even with the correct eight zeros.
The final storage report withheld the proposal before ticket 10.
With the last confirmation it returned the original selection,
startup fields and copied filename. The VFS reader then released.

Two preliminary interpreter checks exposed overlapping names in the
fixture. After renaming them the entire case passed both interpreter
modes, hosted x86-64 builds, manifests and exact results at `-O0`
and `-O2` in 62 seconds under 512 MiB without swap and 60 seconds
per invocation. Format inspection, live I/O, allocation, installation
and process startup remain separate checks.

### Reserving the split reads before page construction

The [seven-module case](tools/device-tree/README.md#check-a-split-read-into-private-pages)
adds the [ticket driver](#reserving-tickets-on-one-device) to the
split read above. It takes the device and generation from the pinned
view. The [allocated range](#confirming-the-assigned-ticket-range)
comes from the page builder's spans and the retained ext4 file.

For supply [21, 30), the driver returned (21, 25, 30). The storage
owner checked that receipt and the current reader before either
read. The same proposal against [25, 30) gave no receipt, preserved
the five remaining tickets and withheld the first page read. A
three-ticket supply gave no proposal even with a receipt from the
successful request.

The two completed reads left the file cursor and its exclusive end
at 25. Reading the first piece again would need two more tickets.
Both zero pieces, the changed-byte refusal, final handoff and release
gave the same answers as before.

An initial check caught a missing empty list in the generated load
rows. With that binding restored, both interpreter modes, hosted
x86-64 builds, manifests and exact results passed at `-O0` and
`-O2` in 64 seconds under 512 MiB without swap and 60 seconds per
invocation. The caller still supplies format and approval decisions,
block contents and page observations. Live queue ownership and
installation remain open.

### Rechecking the first ext4 page at handoff

The [split-read case](tools/device-tree/README.md#check-a-split-read-into-private-pages)
now gives the [private image owner](design/elf-placement.md#tk-linux-elf-private-image-001)
a budget of two slots.
It takes the storage spans from that same image. The two reads supplied
bytes 0 through 119. Ticket 9 confirmed eight zeros at the end of the
page at 256. Ticket 10 confirmed four zeros on the page at 384.

The caller supplied both complete 128-byte pages independently of the
owner's offers. After the last confirmation it changed only the first
byte of the earlier page from 0 to 1. Both keys, last tickets, the
second page, the receipt and the segment row still matched. The owner
withheld the proposal and filename. The original pair returned the
expected entry and `/disk/shell` with its terminating zero. The reader
then closed. The separate checks for a changed byte during ticket 9
and a handoff before ticket 10 still passed.

Both interpreter modes, hosted x86-64 builds, manifests and exact
results passed at `-O0` and `-O2` in 67 seconds under 512 MiB without
swap and 60 seconds per invocation. The observations are synthetic.
This leaves live block reads, frame installation and execution open.

### Keeping both requests from the file read to the page receipt

The [split-read caller](tools/device-tree/test_ext4_private_pages.py)
now uses the [VFS image window](design/interpreter-file.md#tk-vfs-image-window-001)
for each ext4 read. It stops that window and checks the idle storage
against the returned views before it stages the answer. The
[pending write](design/elf-placement.md#tk-linux-elf-image-write-001)
retains the original piece and destination through confirmation.
Each step takes a complete independent 192-byte record. A
continuation also needs the preceding verified record.

The two zero transfers requested read and execute access in slots
zero and one. Tickets 8 and 9 had identical payloads. Supplying
ticket 9 for prior backing withheld the transfer. Supplying ticket 8
as confirmation of ticket 9 discarded the image. The separate final
inventory still detected an altered byte on the earlier page.

Both interpreter modes passed the [seven-module case](tools/device-tree/README.md#check-a-split-read-into-private-pages).
The 512 MiB runner then reported signal 15 for its direct child
before confirming the first compiled build. The cause and both
compiled answers remain unknown. The earlier compiled comparison
above used a different caller. These synthetic checks do not
establish live storage, mapping or application entry.

### Checking the device before the first private read

The [split-read case](tools/device-tree/README.md#check-a-split-read-into-private-pages)
now uses the [same reservation check](#matching-both-files-to-one-device)
as a paired load. The caller passes the checked reader observations
to ext4. The resulting request and the driver's receipt were both
(7, 3, 21, 25, 30). The three-ticket supply produced no request.

The driver separately approved the same prefix for device 7,
generation 4. With that receipt the pinned generation 3 file was
unavailable and the private image issued no read. With the original
receipt both file pieces, zero fills, the full page comparison and
reader release still matched. Both interpreter modes, hosted x86-64
builds, manifests and exact results passed at `-O0` and `-O2` in
68 seconds under 512 MiB without swap and 60 seconds per invocation.
Both device generations and all block responses were synthetic.

### Reading two interpreter windows on ext4

The [storage comparison](tools/device-tree/README.md#check-interpreter-reads-on-ext4)
holds the original on mount 7. A completed ext4 search on mount 8
returns the metadata for `bin//shell`. The caller supplies the approved
interpreter selection and two tickets with the same shape as the
[header and table requests](step-4-elf-interpreter.md#checking-both-files-through-a-mount).
The [VFS](kernel/vfs/immutable-file.t) retains the second file as
object 102 on description 42. The [provider](kernel/filesystems/ext4.t)
checks that identity against the pin and carries the completed
collection into the next read.

| File interval | Allocation block 3 | Data block 30 | Returned bytes |
| --- | --- | --- | --- |
| 0 through 63 | Ticket 21 | Ticket 22 | 0 through 63 |
| 64 through 119 | Ticket 23 | Ticket 24 | 64 through 119 |

The same block contains `TAIL` after the file. Neither reply includes
it. A provider with description 41 cannot start the first read.
The earlier response for ticket 22 cannot satisfy ticket 24, even
for identical block bytes. The exclusive ticket limit of 25 prevents
a third read from that collection.

The [five-module caller](tools/device-tree/test_ext4_interpreter.py)
passed both interpreter modes, hosted x86-64 builds, artifact checks
and result comparisons at `-O0` and `-O2` under 512 MiB with swap
disabled. I checked file identity, ticket reuse and byte boundaries
as high risk. The numbered bytes and block observations are synthetic.
This tests storage delivery separately from ELF interpretation.
It does not establish a live mount or guest execution.

### Keeping storage between private reads

[TK-DEC-597](design/root-block.md#tk-ext4-program-storage-001)
keeps the [verified member](kernel/filesystems/ext4.t) and
unused tickets through each VFS confirmation. The [storage cases](tools/device-tree/README.md#check-private-storage-between-reads)
use a 120-byte file with a four-byte marker outside its extent
of valid data. A request for 256 bytes from offset zero needs
exactly 120 bytes. Confirming a new ticket for 120 bytes would
lose the original request, even with identical contents.

The first window uses block tickets 21 and 22. Only after the
original ticket and bytes agree can a second window at offset
64 use tickets 23 and 24. A delayed block, early or repeated
confirmation, altered description, changed inode generation or
changed final byte list cannot advance the read. The fixture
supplies the provider requests, receipts and assembled answers
independently. The owner still has to pin the live mapping and
retire outstanding transfers.

The original selection comparison printed the storage state for
each rejection. It passed both interpreter checks and exited with
code 241 before a confirmed build. The report does not explain the
exit. The revised caller checks absence directly, includes positive
controls for idle and active storage, and shares the existing padding
with the numbered block. It retains all 17 rejected selections.
All three revised comparisons passed both interpreter modes, hosted
x86-64 builds, artifact checks and result comparisons at `-O0` and
`-O2` in 392 seconds under 512 MiB with swap disabled.

### Applying completed block deliveries

[TK-DEC-616](design/root-block.md#tk-ext4-program-deliveries-001)
keeps the original VFS ticket, grant history and idle peer outside
the [file reader's](kernel/filesystems/ext4.t) loop. Each iteration
uses the request from the current load and passes the completed
delivery through the same transition as one block report. Between
reports the single operation wraps the new load in an unconfirmed
collection and the next step extracts exactly that load. An
unavailable load remains unavailable. Restoring the wrapper only
once at the end therefore preserves the result. An empty list skips
both extraction and reconstruction to preserve any existing receipt.

The [comparison](tools/device-tree/README.md#check-completed-block-deliveries)
starts on ticket 21 for the allocation bitmap. Both the single and
grouped paths then request ticket 22 for block 30 and return bytes
0 through 119. Applying no deliveries to a confirmed collection
preserves its receipt and allows the next read to request ticket 23.
Repeating ticket 21 still reports that 22 was requested, but leaves
no storage. A later correct ticket cannot restore it. An extra block
after a piece and a delivery to idle storage are refused too.

The interpreter rejected a tuple result containing a named union
and an undivided tuple parameter containing a backing. The reader
uses a named result and binds the parameter fields individually.
Both interpreter modes, hosted x86-64 builds, artifact checks and
results at `-O0` and `-O2` passed in 107 seconds under 512 MiB with
swap disabled and 60 seconds per invocation. High-risk self-review
covered receipt preservation, terminal states, the unchanged peer
and the distinction between observing a request and accepting data.
Live submission and cancellation remain with the storage owner.

### Observing a program window

[TK-DEC-618](design/root-block.md#tk-ext4-program-window-001)
lets the [storage owner](kernel/filesystems/ext4.t) start a read and
apply the completed reports as one operation. It uses the existing
start and delivery checks. The caller can still obtain the resulting
storage to continue a partial batch or submit a VFS receipt.

The [comparison](tools/device-tree/README.md#check-a-program-window-and-its-requests)
uses a request for 256 bytes at the start of a 120-byte file. With
no reports, the first block request still asks for the bitmap with
ticket 21. After that bitmap the file asks for block 30 with ticket
22. A continuation with the single-report operation and a batch of
both reports should yield the same 120 bytes. Confirming them leaves
ticket 23 for the next window.

Repeating the bitmap as the last report leaves the observation of
ticket 22 but no piece. A subsequent matching block cannot repair
the failed load. A mismatched provider request prevents even the
first block request. Busy storage and a completed answer also refuse
the start. These are synthetic data checks. They assume an owner that
submits and retires each actual request in order.

The initial combined case passed both interpreter modes, the hosted
x86-64 `-O0` build, manifest and result. The `-O2` build exceeded 60
seconds. The success and refusal cases now use separate callers with
the same observations and limits.

Both cases and the existing [delivery comparison](#applying-completed-block-deliveries)
passed together in 298 seconds. Directory and file evaluation, hosted
x86-64 builds, manifests and results agreed at `-O0` and `-O2` under
512 MiB without swap and 60 seconds per invocation.

### Retaining only idle files between reads

[TK-DEC-619](design/root-block.md#tk-ext4-program-idle-001)
separates the two private file backings from the running transfer.
The [owner](kernel/filesystems/ext4.t) can return an `IdleProgram`
from stored files or from the final matching VFS answer. Its only
payload is the same pair of backings carried by `StoredProgram`.
It has no field for an active cursor or collected receipt. The
original storage interface uses the same completion and version
checks. A failure supplies no store for the next read.

The [single-file case](tools/device-tree/test_ext4_storage.py)
checks that the first request still has ticket 21 after converting
to idle files and back. Neither the active loader nor a collection
awaiting the VFS answer yields idle files. The matching answer
allows ticket 23. A different tag or a shifted 120-byte list fails.

The [pair case](tools/device-tree/test_ext4_storage_pair.py) reads
description 42 first using 25 and 26. The VFS reports both views in
the original order, even though storage now keeps 42 first. The
other description still starts at 21. Replacing its grant with
`[25, 26)` would reuse a spent ticket on 42 and must fail.
Both descriptions name the same synthetic inode. A reply for 41
cannot confirm the read for 42.

The [single-file and original receipt checks](tools/device-tree/README.md#check-idle-files-between-program-windows)
passed together in 173 seconds. The paired comparison and original
version checks passed in 132 seconds. All four passed directory and
file evaluation, both x86-64 builds, manifests and exact results at
`-O0` and `-O2` under 512 MiB without swap and 60 seconds per
invocation. These data comparisons assume the owner retires the old
state and rechecks the VFS readers before continuing.

The [source comparison for the child fixtures](tools/device-tree/README.md#compare-the-child-read-inputs)
includes the same updated ext4 file. It produced these input digests
without running a queue or compiling a caller.

| Caller | SHA-256 |
| --- | --- |
| Publication | `2e3ab2157d4288110291dc0b862163f63b180225bc4705cd193ab25537900190` |
| Retry | `34315f7716f1dafb438d5e52594970016fe95f1d7f0d7766f3f74db758f8f220` |

### Holding only the active transfer

[TK-DEC-620](design/root-block.md#tk-ext4-program-transfer-001)
separates the [active transfer](kernel/filesystems/ext4.t) from the
two idle backings. After a successful start, `ProgramTransfer`
holds the collection, the complete VFS ticket, the grant history and
the other file. This is exactly the payload of `ServingProgram`.
The original storage operations and the direct transition from idle
files use the same selection, delivery fold and final receipt checks.
The window now holds the transfer and two request observations.
Its storage accessor restores the continuation for callers that
still need individual block operations.

The [single-file comparison](tools/device-tree/test_ext4_storage.py)
checked both conversions. A transfer taken from idle storage supplies
no receipt. An active transfer preserves request 21. A collected
receipt survives conversion through storage with all 120 bytes, but
the idle files remain unavailable until the matching VFS answer.
After confirmation the file can use ticket 23. The test rejected
a crossed receipt, a crossed ticket and a short answer.

The first fixture reused a name from the shared setup. The directory
interpreter rejected it before compilation. After the rename the new
test and the three [window and delivery controls](tools/device-tree/README.md#check-a-transfer-through-vfs-confirmation)
passed together in 287 seconds. The controls include empty and partial
batches, failed starts, late replies and an empty batch applied to an
existing receipt.

The [paired transfer and idle control](tools/device-tree/test_ext4_storage_pair.py)
passed together in 120 seconds. Both descriptions name inode 13.
Description 42 used tickets 25 and 26. The result still allowed
description 41 to start at ticket 21 and refused a grant overlapping
the spent interval. Its ticket could not confirm the other file.

All six comparisons passed directory and file evaluation and hosted
x86-64 builds, manifest checks and exact executable results at
`-O0` and `-O2` under 512 MiB without swap and 60 seconds per
invocation. The cases use invented bytes. Live media stability,
submission and retirement remain separate owner obligations.

The [child source comparison](tools/device-tree/README.md#compare-the-child-read-inputs)
gave these new input digests for the same ext4 module. It did not
compile or run either child caller.

| Caller | SHA-256 |
| --- | --- |
| Publication | `86b4a5297a886239f19a8356841a92de6495ea3687e20d7ea786d1049ebafca8` |
| Retry | `0851db6455c59b5f39414ec18230bd01f8fd0bfe9cdfc725416c07833e4e5269` |

### Retaining both storage grants

[TK-DEC-598](design/root-block.md#tk-ext4-program-pair-001)
allows the interpreter to join after the first private read. The
[pair comparison](tools/device-tree/README.md#check-paired-ext4-grants)
uses descriptions 41 and 42 for object 101. The first grant spans
21 through 24. The first read has already consumed 21 and 22 when
the second grant arrives. It cannot use either spent ticket or overlap
at 24. Tickets 25 and 26 can serve the second file. Finishing that
file leaves 23 and 24 available to the first.

The two observations of inode 13 with different sizes are each valid
alone. Their common storage version prevents pairing them even with
distinct object numbers. An active read, reused description, third
file, delayed block or receipt from the other description also fails.
A grant with no tickets contributes no overlap and permits no block
request.

The interpreter rejected an intermediate result classifier containing
two backing unions. Dispatch now returns the storage state directly.
No language change was required. A combined comparison passed both
interpreters and exited with code 241 before a confirmed build.
The cause is unknown. The two smaller cases separate grant admission
from byte delivery. The admission case also checks every proposed
first ticket from 21 through 25 against the original interval.
Both cases passed in 332 seconds under 512 MiB with swap disabled.
Both interpreter modes, hosted x86-64 builds, artifact checks and
results agreed at `-O0` and `-O2`.
The three single-file comparisons passed again on the paired
implementation in 457 seconds with the same limits and checks.

### Excluding both searches from storage grants

[TK-DEC-609](design/root-block.md#tk-ext4-program-history-001)
closes a gap in the [storage owner](kernel/filesystems/ext4.t).
Even with disjoint storage grants, a read on one file could reuse
a ticket from the other file's lookup. The owner now checks the
entire grant against the retained history at acquisition and against
the second history when joining. It checks recorded tickets without
enumerating the proposed interval.

The [two-name case](tools/device-tree/README.md#check-paired-ext4-grants)
starts from the same verified root on mount 8. Both paths lead to
inode 13. The shared observations use tickets 11 through 14.

| Name | Bitmap, directory and inode tickets | Accepted storage interval |
| --- | --- | --- |
| `shell` | 15, 16, 17 | [18, 20) |
| `alt` | 20, 21, 22 | [23, 25) |

The interval [17, 18) is available to `alt` alone. It conflicts with
the last `shell` observation at the join. Likewise, [22, 23) is
available to `shell` alone and conflicts with the last `alt` observation.
A grant ending at 11 includes no root observation, but
extending it to 12 reuses 11. An empty grant at 14 takes no ticket.
The live owner must also account for operations outside these walks.

With the history checks, the paired read through `bin//shell` passed
both interpreter modes and the hosted `-O0` comparison. The `-O2`
build exceeded the 60-second deadline twice, including with a
shorter fixture generating the same numbered bytes in Topal.
The first passing paired cases used the root entry for the same inode.
The data, ticket grants and expected replies are unchanged.
The three paired cases passed in 437 seconds. The nested single-file
case passed in 179 seconds. The five-read storage case passed again
in 172 seconds. Each checked both interpreter modes and hosted
x86-64 builds, manifests and replies at `-O0` and `-O2` under
512 MiB with swap disabled and 60 seconds per invocation.

The [nested case](#limiting-lookahead-in-large-modules) now runs the
same checks through the child directory, including resumption after
the second reader has exhausted its grant. Both use the same numbered
data and reject a crossed description, a changed object and a stale
reply. The lookup histories differ. The nested search spends 15 through
20, so ticket 21 remains the first available storage ticket in that case.
The nested and root cases passed together in 360 seconds. Both
interpreter modes and both hosted x86-64 builds, manifests and
results agreed under 512 MiB with swap disabled and 60 seconds
per invocation.

### Keeping the original ticket intervals

[TK-DEC-614](design/root-block.md#tk-ext4-program-history-001) keeps
the granted intervals with the [storage owner](kernel/filesystems/ext4.t).
The active read still takes tickets from a single cursor. Completing
that read advances the cursor without shortening the recorded interval.
The history costs one pair of bounds per grant. Joining two files
checks each interval on one file against each on the other, plus the
two checks against the opposite lookup history.

The [boundary case](tools/device-tree/README.md#check-paired-ext4-grants)
uses [21, 25) for description 41. Description 42 can hold [18, 21),
[23, 23), [25, 27) or [27, 28). Extending the first proposal to 22
would share one ticket. Extending it to 26 would contain the entire
original grant. Both must fail, including when the owner presents
description 42 first.

The initial caller passed both interpreter checks. The hosted
compiler rejected `prepend` on a list of integer pairs at `-O0`.
The storage owner now uses the typed `Entry` constructor covered by
[the pair list rule](../spec/compiler.md#topal-compiler-list-int-pair-core-001--ordinary-int-pair-lists).
The revised grant case, the two searches and the root read pair
passed both interpreter modes, hosted x86-64 builds, artifact checks
and results at `-O0` and `-O2` in 241 seconds under 512 MiB without
swap. These cases use one grant per file.

### Renewing a grant without a new lookup

[TK-DEC-615](design/root-block.md#tk-ext4-program-renew-001) keeps
the storage target when the next window needs more block tickets.
The [owner](kernel/filesystems/ext4.t) rechecks every idle view and
version. The caller identifies one description and its exact remaining
interval. Only the unused part of the new grant can supply future
reads. The earlier intervals still exclude tickets.

The [single-file case](tools/device-tree/README.md#check-renewal-of-block-tickets)
changes [21, 25) to [27, 29) and then to [30, 34). The next request
uses ticket 30. A second description can take [25, 27) or [29, 30)
but cannot reuse any part of the three intervals. The case checks
busy storage, incomplete observations, a stale cursor, the wrong
owner, invalid bounds and reuse of the last lookup ticket.

The [two searches](#excluding-both-searches-from-storage-grants)
spend different tickets. Renewing the first file with [22, 23)
is possible before the join. It then conflicts with the second
search even after a later renewal. Joining in either order must
fail. If the pair is already together, renewal checks both
searches immediately. These callers supply the VFS observations.
The queue owner still has to reserve all unrelated work.

The interpreter required separate parameter names for the two
backings. It also rejected an `Entry` constructor ending in a
variable. The first grant uses a singleton ending in `Empty`.
Subsequent grants use `append`. Both renewal cases passed directory
and file interpretation, hosted x86-64 builds, artifact checks and
results at `-O0` and `-O2` in 155 seconds under 512 MiB without swap.

### Renewing both grants together

[TK-DEC-622](design/root-block.md#tk-ext4-program-renew-001) lets
the [ext4 owner](kernel/filesystems/ext4.t) replace both grants
from one complete observation. The first replacement preserves
both views and the other description's cursor. The second sees
both original histories and the first new interval. The paired
operation keeps the first replacement private. The
single-file operation uses the same checks and still returns a
storage state.

The [paired example](tools/device-tree/test_ext4_renewal.py) uses
two names for inode 13 and descriptions 41 and 42. The lookups
use tickets 15 through 17 and 20 through 22. Storage holds the
second description first. The new intervals [25, 27) and [27, 29)
are adjacent. The first requests selected the allocation bitmap
with tickets 25 and 27 respectively. A second renewal preserved
both intervals even after moving to [29, 31) and [31, 33).

The [refusal case](tools/device-tree/README.md#check-renewal-of-block-tickets)
withheld both files on a stale cursor, a changed object, incomplete
observations and a collision with either search. It rejected overlapping
new intervals in both orders. A second proposal for description 41
failed even with the cursor that would follow the first proposal.
The valid control returned both files.

The two paired cases and both existing single-grant controls passed
in 234 seconds. Each passed both interpreter modes and the hosted
x86-64 builds, manifests and exact results at `-O0` and `-O2` under
512 MiB without swap and 60 seconds per invocation. These synthetic
observations cannot establish live queue ownership or serialization.

The [child input comparison](tools/device-tree/README.md#compare-the-child-read-inputs)
identified these inputs without building or running either caller.

| Caller | SHA-256 |
| --- | --- |
| Publication | `56d60f26dab7e5ebbaac812f12d3c2e5493eaf75b748b164edb14c562a60fe89` |
| Retry | `18799007d1922b23421141f27c35801439378f2471502707a2b891aaf888fe03` |

### Sharing one ticket interval between two windows

[TK-DEC-625](design/root-block.md#tk-ext4-program-renew-001) uses
the [counts on the retained files](#counting-tickets-against-the-retained-file)
to size replacement grants. The [storage owner](kernel/filesystems/ext4.t)
checks both files against one observation. The first proposed window
gets the first available tickets even if storage holds its file last.
An adequate grant stays in place. A short one retires in full and
remains excluded from future grants.

The [paired cases](tools/device-tree/README.md#check-renewal-of-block-tickets)
use descriptions 41 and 42. Each needs two tickets. With one ticket
left on 41 and none on 42, the interval [25, 30) supplied [25, 27)
and [27, 29). Ticket 29 stayed with the caller. Reversing the windows
reversed the assignments. When 42 already held [23, 25), only 41
needed a replacement. Two adequate grants needed no new tickets.

A supply of three tickets failed. With an earlier grant of [26, 27)
on 42, the second assignment from [23, 27) conflicted and withheld
both files. The same pair accepted [27, 31). The cases also rejected
invalid bounds, an incomplete observation, a repeated description,
a missing file, a range past EOF and reuse of a retired ticket.

Both comparisons passed in 124 seconds, including both interpreter
modes, hosted x86-64 builds, manifests and exact results at `-O0`
and `-O2` under 512 MiB without swap and 60 seconds per invocation.
The caller still owns reservation and serialization with other work.

The [source comparison](tools/device-tree/README.md#compare-the-child-read-inputs)
identified both child inputs without building or running them.

| Caller | Input SHA-256 |
| --- | --- |
| Publication | `239711afb7555f20f540908a9994d462d38586c1d57b2117951a57b5a5d225a5` |
| Retry | `c2f95a1bb7834b824a0d3ace7e6b2b00ccc344ae6ed0aa0c61c7f85061534cd9` |

### Sizing grants for all stored spans

[TK-DEC-628](design/root-block.md#tk-ext4-program-spans-001)
sizes the grants for an entire list of stored spans per file. The
[storage owner](kernel/filesystems/ext4.t) checks both retained files
against the ordered versions, then checks the identity, size and
split rules from the [plan](step-4-elf-interpreter.md#returning-the-initial-file-spans).
It counts [block visits](#counting-block-visits-across-pieces) on each
file's own map. A new interval must cover every required replacement.

The [synthetic cases](tools/device-tree/README.md#check-renewal-of-block-tickets)
use descriptions 41 and 42 of inode 13 in reverse storage order.
The first 120 bytes split into 64 and 56. Description 41 also
revisits bytes 16 through 23 and names an empty span at EOF.
Three bitmap checks and three data reads require [25, 31).
Description 42 needs [31, 35) for two reads. A zero-length
interpreter span lets it keep [23, 25). A direct load needs
only [25, 31).

The cases check both shortages, a collision on the second file,
reuse of a retired ticket, an incomplete view, a missing or extra
file, reversed order, a changed size, a span past EOF, mismatched
page or transfer limits and an empty list. The tests supply the
span records directly. They leave plan integration, queue reservation
and live delivery open.

The first interpreter checks exposed an unsupported nested union
classifier and repeated names. The storage helpers now destructure
the request, and the fixture uses distinct names. A combined case
timed out building at `-O0`. In two subsequent comparisons the runner
reported signal 15 for its direct child after both interpreter results
and before confirming a build. The cause remains unknown.

Separate callers kept every assertion. The direct and paired checks
passed in 105 seconds and the file version and split rule checks in
102 seconds. The earlier sparse and paired window controls passed in
97 seconds. All six passed both interpreter modes, hosted x86-64
builds, manifest checks and exact results at `-O0` and `-O2` under
512 MiB without swap and 60 seconds per invocation.

The [child](tools/device-tree/README.md#compare-the-child-read-inputs)
and [seven-window](tools/device-tree/README.md#compare-the-seven-window-inputs-and-expected-answer)
source comparisons identified these inputs. The 32,831-byte
seven-window caller still has the [earlier expected answer](#sizing-both-grants-for-the-segment-reads).
Its dependencies changed. Neither source comparison ran an application.

| Caller | Input SHA-256 |
| --- | --- |
| Publication | `4eca77ad285df88c18a682872f05f8bcf78111e6192da921e5f29e7e7fda5510` |
| Retry | `e58147c8a2477d14345a7fb7254fe9c90d7e9855ebbbbeac85f49628cf5b91e5` |
| Seven windows | `4c886363e14b5bee2375cb383418d8bc7d5841e02259e7cb3c457bf0b8d28409` |

### Confirming the assigned ticket range

[TK-DEC-630](design/root-block.md#tk-ext4-program-allocation-001)
keeps the first unassigned ticket with the proposed grants. The
[owner](kernel/filesystems/ext4.t) can now see how many tickets to
reserve without repeating the file walks. Confirmation checks the
three boundaries and the original version order against fresh views.
The [synthetic cases](tools/device-tree/README.md#check-renewal-of-block-tickets)
use the same two descriptions and spans as the sizing checks above.

| Load | Supply | Assigned | Unassigned |
| --- | --- | --- | --- |
| Main and interpreter | [25, 37) | [25, 31) and [31, 35) | [35, 37) |
| Same pair before either read | [35, 37) | None | [35, 37) |
| Main alone | [25, 32) | [25, 31) | [31, 32) |

The pair still matches storage after reversing both views and
versions together. Confirmation refused that order, an altered
inode generation, missing confirmation and each changed boundary.
The short supply [25, 34) and the collision at ticket 34 gave no
interval and no files. The unchanged pair needed explicit confirmation
of its empty assignment. Neither case reserved live queue space.

The interpreter refused a tuple result containing a union and a
helper with three operands. The compiler then refused equality of
optional triples at `-O0`. A named union, grouped arguments and a
separate check for absence let the same two cases pass in 109 seconds
in both interpreter modes, hosted builds, manifests and exact results
at `-O0` and `-O2` under 512 MiB without swap, with 60 seconds per
invocation.

Five existing comparisons also passed both interpreter and compiler
modes under those limits. They checked paired windows, direct and
paired spans, changed versions and split rules. For the separate
`test_cover_refusals` window case both interpreter results passed.
The bounded runner then reported signal 15 for its direct child
before the first build confirmation. The cause and both compiled
results for that case remain unknown.

The [child](tools/device-tree/README.md#compare-the-child-read-inputs)
and [seven-window](tools/device-tree/README.md#compare-the-seven-window-inputs-and-expected-answer)
source comparisons identify the changed dependency. The 32,727-byte
caller still expects the [same output](#using-the-same-plan-to-size-and-read).
These hashes give no execution evidence.

| Caller | Input SHA-256 |
| --- | --- |
| Publication | `e7a2cab626b94486e99e6b750abca9812f45fa3e5886bc0304eff200e5186969` |
| Retry | `70c66250301ce1f76e2d92f412145509da30d919dfc5e45aa6e85260474e31e0` |
| Seven windows | `32bda5ddec325d9d751ebb46a561a1d771dfc98bfe08636d2f60dbda9ee9da32` |

### Matching both files to one device

[TK-DEC-633](design/root-block.md#tk-block-program-queue-001) lets the
[ext4 owner](kernel/filesystems/ext4.t) derive the device and media
generation from the checked file views. The [ticket driver](kernel/drivers/block-tickets.t)
returns both with the three boundaries. Confirmation repeats the
view check and compares all five fields. The [paired cases](tools/device-tree/README.md#check-the-device-on-a-program-reservation)
keep the main and interpreter descriptions in reverse storage order.

On device 7, generation 3, the driver returned (7, 3, 25, 35, 37).
The main file got [25, 31) and the interpreter got [31, 35).
The next request needed no replacement. It still required an explicit
receipt for [35, 35). Reusing the first request left [35, 37) intact.
Receipts for the same boundaries on device 8 or generation 4 withheld
both files. Changing the split, changing only the inode generation
or reversing the file observations also prevented confirmation.

The other cases loaded a second synthetic root through the group
descriptor, bitmap and inode checks. Each lookup returned a valid
120-byte file. Only the main file needed two new tickets. The ordinary
allocation proposed [25, 27) from [25, 37). Even though the other
file retained its old grant, the pair could not use a single queue
across different devices or generations.

The nested optional result initially passed interpretation but
exceeded the compiler's supported result types at `-O0`. The request
and receipt now use one optional five-integer tuple. A second fixture
needed distinct names for the peer entry and query.

All four cases passed both interpreter modes, hosted x86-64 builds,
manifests and exact results at `-O0` and `-O2`. The two paired cases
took 97 seconds and the two mixed cases 92 seconds under 512 MiB
without swap and 60 seconds per invocation. Both original allocation
and reservation cases passed under the same conditions in 109 seconds
after sharing the file view check.

The [source comparisons](tools/device-tree/README.md#compare-the-child-read-inputs)
identified these inputs after the storage change. The [seven-window
caller](tools/device-tree/README.md#compare-the-seven-window-inputs-and-expected-answer)
remained 32,727 bytes with the same expected output. These checks do
not establish compiled results or live queue ownership.

| Caller | Input SHA-256 |
| --- | --- |
| Publication | `37378478bf6f4d9f64462a7986128ccdf472d43637b71820404d9febd8ea16cb` |
| Retry | `c7bcd29cd393d930b4a09b3ce25c2419be18d2bb26f55e22fba5dabec046c535` |
| Seven windows | `042b3537e885e8a9f15a3ef98e290720650ffd0e937f79d213afbb40aecf46dd` |

### Checking idle storage against both file versions

[TK-DEC-612](design/root-block.md#tk-ext4-program-versions-001)
requires agreement between the [current VFS views](step-4-elf-interpreter.md#observing-all-idle-file-views),
the object, description and size triples in file order, and all idle
[ext4 backings](kernel/filesystems/ext4.t). A completed window puts
the selected backing first. The comparison accepts either internal
order but requires the VFS and format owner to name the same file
in each position. It consumes no tickets. A file can still be
identified after using its last ticket.

The [storage test](tools/device-tree/README.md#check-paired-ext4-grants)
uses descriptions 41 and 42 of object 101 on inode 13. It changes each
of the nine fields on the second view, the object and the description
one at a time. It checks a matching control and direct, paired and
reordered storage. The other cases cover absent or busy storage,
missing and extra rows, a repeated reference, reversed views or
versions and a changed size. All failures return an empty list.

Both interpreters accepted whole-list comparison. The compiler
reported unsupported equality on the list of nested views at
`-O0`. Checking the first row and then the exact remaining length
and contents kept the same oracle. The revised case passed both
interpreters, hosted x86-64 builds, artifact checks and results at
`-O0` and `-O2` in 55 seconds under 512 MiB with swap disabled.

The [three-window test](#alternating-the-two-vfs-readers) takes the
views from the VFS itself. The first idle pair yields both versions.
An unretired VFS answer or an active storage read withholds both.
After the interpreter consumes its last ticket, the storage order is
42 then 41. The result remains 41 then 42. It stays in that order
after the main file consumes its last ticket too. Both interpreter
modes and the hosted builds, artifacts and results at both compiler
levels passed in 121 seconds under the same limit. The caller supplies
the expected versions. Live permissions and media remain unverified.

### Alternating the two VFS readers

The [combined comparison](tools/device-tree/README.md#check-interleaved-vfs-and-ext4-reads)
pins one ext4 member twice, for object 101 with two different
descriptions. Each [VFS window](kernel/vfs/immutable-file.t)
supplies its own ticket, provider request and receipt. The [ext4
owner](kernel/filesystems/ext4.t) selects the file and checks the
receipt. The VFS checks the resulting confirmation. Only its final
answer can resume storage.

| Reader | Description | Requested bytes | Returned bytes | Block tickets |
| --- | --- | --- | --- | --- |
| Main | 41 | 64 from 0 | 0 through 63 | 21, 22 |
| Interpreter | 42 | 64 from 0 | 0 through 63 | 25, 26 |
| Main | 41 | 128 from 64 | 64 through 119 | 23, 24 |

Both first requests use the same tag, object, offset and count.
The byte lists also agree. Applying the first confirmation to the
second request must still withhold the bytes. The last window
retains the original 128-byte request while the provider supplies
56 bytes. Both keys must remain available until close and disappear
from the two actual release results.

The names and approval records are supplied as data. This case
checks the private read protocol on a shared member. It does not
perform name resolution for both spellings, establish permission,
interpret an ELF file or run a guest.

The first caller used six explicit block deliveries. Both interpreter
modes and the hosted `-O0` checks passed. The `-O2` build exceeded
the 60-second command deadline. The revised caller folds each pair
of reports through one transition, retaining the selected request
before the last response as well as the final state.
The revised five-module comparison passed both interpreter modes,
hosted x86-64 builds, artifact checks and result comparisons at
`-O0` and `-O2` in 210 seconds under 512 MiB with swap disabled.

### Completing one private read across a hole

The [two-piece case](tools/device-tree/README.md#check-a-private-read-across-a-hole)
uses a synthetic 1,027-byte member with a single mapped block.
A 64-byte request at offset 1,022 has five bytes available. The
allocation and data reads consume tickets 21 and 22. The first
receipt confirms `AB` and requests three more bytes from offset
1,024. The [VFS](kernel/vfs/immutable-file.t) withholds the answer.
Starting another provider request would discard the partial data.

The [file loader](kernel/filesystems/ext4.t) supplies the remaining
three zeros from the hole. The second receipt must still name the
original five-byte interval on description 41. Repeating the first
receipt cannot complete the VFS read. Storage must reject premature
completion, the final piece alone and a changed last byte. The
whole VFS answer resumes the grant at ticket 23. This separates
the VFS check on the accumulated bytes from the storage check on
the last piece and the final length.

The five-module case passed both interpreter modes, hosted x86-64
builds, artifact checks and result comparisons at `-O0` and `-O2`
in 162 seconds under 512 MiB with swap disabled.

### Reading a complete image interval across a hole

The [same member](#completing-one-private-read-across-a-hole)
now exercises the [image window](design/interpreter-file.md#tk-vfs-image-window-001).
An ordinary 64-byte read at offset 1,022 returns the five available
bytes. An image request for 64 there gets no provider request or
storage. The exact five-byte image request keeps its original
ticket through the stored `AB` and the three zeros from the hole.
After the prefix only the remaining range at 1,024 is visible.
No second initial request or extra block read occurs.

The [comparison](tools/device-tree/test_ext4_program_ranges.py)
checked both confirmations against description 41. Repeating the
first receipt for the zero piece left neither ticket nor data.
The complete answer resumed storage at block ticket 23. Both
methods passed the [five-module comparison](tools/device-tree/README.md#check-a-private-read-across-a-hole)
in directory and file mode and at hosted x86-64 `-O0` and `-O2`
with manifest and output checks in 150 seconds under 512 MiB.
All blocks were synthetic. Live storage and application entry remain open.

### Reading ELF metadata from an ext4 member

The [combined caller](tools/device-tree/README.md#check-elf-inspection-on-ext4)
starts from the synthetic `bin//shell` search. The [main inspection](step-4-elf-interpreter.md#keeping-the-main-inspection-together)
chooses both windows. The VFS supplies the requests and confirms
the pieces from the retained ext4 file. The caller supplies the
inspection identity, the policy and file support decisions, and
invented storage reports.

| Phase | Request | Result | Allocation and data tickets |
| --- | --- | --- | --- |
| Prefix | 256 bytes from 0 | All 120 bytes, excluding the marker past EOF | 21, 22 |
| Table | 56 bytes from 64 | One read-only row already seen in the prefix | 23, 24 |

No table request exists before policy approval. With the original
reader still held, the file report supplies object 101, description
41 and a single interval at 4,096 with 120 stored bytes and 180
declared bytes. The release result supplies no current version.
The synthetic file has no executable segment. This observes the
input to placement and performs no mapping or program execution.

With the [storage check](step-4-elf-interpreter.md#confirming-storage-before-returning-load-inputs),
the same idle grant yields no version while the reader still
holds the table answer. Retiring it yields `(101, 41, 120)`.
The reader accepts that version and returns the original row.
The updated case passed both interpreter modes, hosted x86-64
builds, artifact checks and results at `-O0` and `-O2` in 101 seconds
under 512 MiB with swap disabled.

The original seven-module comparison passed both interpreter modes, hosted
x86-64 builds, artifact checks and results at `-O0` and `-O2` in
183 seconds under 512 MiB with swap disabled.
The [three-window comparison](#alternating-the-two-vfs-readers) also
passed with the shared delivery helper in 209 seconds.

### Reading a name across the prefix boundary

The [name case](tools/device-tree/README.md#check-elf-inspection-on-ext4)
starts at the root member `shell` on mount 8. Its synthetic file
contains 265 bytes. The table at offset 64 names a 17-byte window
at offset 248. The 256-byte prefix contains only `/disk/bi`.
Neither the prefix nor the completed table supplies a lookup.

The [inspection](design/elf-files.md#tk-x64-elf-inspection-001)
requests all 17 bytes through description 41. The first two windows
used tickets 21–24. The last checks the allocation bitmap with
ticket 25 and reads block 30 with ticket 26. The VFS reply includes
the terminator and excludes the marker after EOF. The format owner
checks the eight repeated bytes and returns the original spelling
`/disk/bin//shell` with object 101, description 41 and a fresh
40-link allowance. No direct file result is available.

This case stops at the search request. The caller releases its main
reference. It neither looks up the second name nor opens a second file.
Both the name case and the direct file control passed in 356 seconds
under 512 MiB with swap disabled. Each passed both interpreter modes
and hosted x86-64 builds, artifact checks and results at `-O0` and
`-O2`.

### Observing a short link

[TK-DEC-564](design/root-block.md#tk-ext4-stat-link-001) keeps
the [short link](knowledge/common/kernel-design.md#lk-core-ext4-017--metadata-of-a-short-symbolic-link)
separate from its target. The [component cases](tools/device-tree/README.md#check-a-short-link-stat-result)
use a directory containing `sh` and `busybox`. The selection of
`sh` ends at ticket 17, the last permitted read. With zero
expansions left and final following disabled, its seven target bytes
give size 7 and inode 13. A second link gives size 59 with the same
read budget even though its target name is absent from the directory.

The [mount comparison](design/immutable-file-description.md#tk-vfs-path-stat-001)
uses a synthetic reply for `bin//sh`. It expects mode `0120777`,
one link, zero allocated sectors and a preferred I/O size of 1024.
Even matching declarations of type 10 cannot publish a link for a
follow request, a terminal separator, a name with an embedded zero,
a size outside 1 through 59 or nonzero allocation. A different
allowance, type or visible user also prevents publication.

Following the last name, adding a separator or leaving a child name
all withheld the link record. So did an early zero in the stored text,
a stale generation, a changed request and missing stability or grant.
The six link cases and five controls passed in 609 seconds. The
four mount and file cases also passed. All fifteen passed both
interpreters, hosted x86-64 builds, artifact checks and results under
the 512 MiB limit. These checks cover no live media or permissions.

### Following a relative link during stat

[TK-DEC-565](design/root-block.md#tk-ext4-stat-follow-001) shares the
containing directory and ticket check with [open](#reading-the-target-of-a-relative-link).
The [stat decision](design/boot-stat.md#tk-vfs-stat-follow-001) retains
its own query. A new search can begin only with the checked link
version and permission to traverse that request. A fresh decision
for the next object must use the replacement name and allowance.

The [component checks](tools/device-tree/README.md#check-a-relative-link-during-stat)
start with one expansion unless indicated. The target case keeps
mount 7 and spends that expansion on `sh`. Ticket 17 supplied the link.
Tickets 18, 19 and 20 supply the bitmap, the same parent block and
inode 11 for `busybox`. The resulting regular file has five bytes and
two sectors. Neither the old request nor the link's view can grant
its attributes. No descriptor proposal is present.

| Selection | Expected observation |
| --- | --- |
| `bin//sh//x` with `sh` pointing to `gone` | Read parent block 27 again, retain `bin/gone//x` and report `ENOENT` on the confirmed miss. |
| `sh///` with final following disabled | Resolve `busybox///` and report `ENOTDIR` on the regular target. |
| `sh` pointing to itself | Spend one expansion, then report `ELOOP` only with the matching zero-allowance decision. |
| A final no-follow selection with zero allowance | Keep the [link itself](#observing-a-short-link) available without a continuation or limit error. |
| An unavailable ticket, unconfirmed grant or absolute target | Supply no relative search and no inferred error. |

The first directory interpreter check rejected an optional pair
containing a directory walk. The private `LinkOrigin` union now carries
the verified parent and ticket history in one alternative. No language
change was needed.

After that correction all eight stat cases passed in 583 seconds.
The existing relative and absolute open controls passed in 130
seconds. Both interpreter modes, the hosted x86-64 builds at
`-O0` and `-O2`, artifact checks and result comparisons passed
under the 512 MiB limit. The [namespace comparison](#returning-to-the-namespace-during-stat)
covers absolute text separately. Actual permission checks, mount
changes and native delivery remain unverified.

### Returning to the namespace during stat

[TK-DEC-566](design/boot-stat.md#tk-vfs-stat-restart-001) keeps the
checked namespace with the operation while the filesystem works
on its four-field request. The [namespace comparisons](tools/device-tree/README.md#check-a-stat-restart-in-the-namespace)
use the [same tree as open](#resuming-at-the-process-root).

* With two expansions, `/disk/a//ld` first redirects to `jump//ld`
  on mount 7. The next reply replaces `jump` by `//usr/bin`.
  The process root selects mount 8 with `bin//ld`, final following
  disabled and no expansions left. Replaying the first reply fails.
* `/` selects the local root, `/usr` selects mount 8 itself and
  `/lib/ld` selects local file 10. A trailing slash on that file
  gives a non-directory result. A missing name gives a lookup miss.
* Reaching file 10 through `/usr/jump/ld` needs two expansions in
  total. A single expansion gives the link limit at `jump`. A reply
  that claims to have spent an unavailable expansion is inconsistent.
* A changed request, empty or invalid replacement, missing reply,
  dropped separator or mismatched suffix gives no selection or error.

The directory interpreter initially rejected a nested tuple parameter.
Binding the view and request as separate fields worked in both interpreters.
The four stat cases passed in 26 seconds and all five open controls
passed in 36 seconds. Both hosted x86-64 builds, artifact and result
checks passed at `-O0` and `-O2` under 512 MiB. These checks supply
invented filesystem replies. They establish the namespace decision only.

### Returning an ext4 stat link to the namespace

[TK-DEC-567](design/root-block.md#tk-ext4-stat-restart-001)
separates the original request, link replacement and unconsumed
bytes. The [component comparisons](tools/device-tree/README.md#check-the-ext4-stat-restart)
use checksummed directory and inode records.

| Selection | Expected observation |
| --- | --- |
| `bin//sh//x` with relative text `gone` | Retain the original spelling, return replacement `bin/gone` and tail `//x`, then search the same parent. |
| `sh` pointing to `/bin/busybox` | Supply that text and an empty tail without starting a relative search. An unstable decision or a different inode view supplies no reply. |
| `sh//ld` with final following disabled | Keep the two leading slashes, `usr/`, byte 255 and the separate `//ld` tail. |
| An exhausted self-link | No continuation accompanies the confirmed link limit. |

For the third case the test owner supplies mount 8 and a new root
grant. The destination accepts ticket 18. It refuses the earlier
root, directory and link tickets 14, 16 and 17 and the destination
root ticket 24. A changed follow choice, unchanged or negative
allowance, invalid mount, missing grant, wrong inode or different
request cannot start the new walk. The filesystem checks the grant
against the request. The [namespace](#returning-to-the-namespace-during-stat)
is responsible for choosing that request and accounting for further
links in its view.

All nine component cases passed in 656 seconds under 512 MiB,
including the [relative controls](#following-a-relative-link-during-stat).
Both interpreter modes, the hosted x86-64 builds at `-O0` and `-O2`,
artifact checks and results passed. These inputs establish neither
live authorization nor native delivery.

### Following an absolute link across mounts during stat

The [combined comparison](tools/device-tree/README.md#check-a-stat-lookup-across-mounts)
uses two names for one synthetic volume. The original process view
selects mount 7 for `/disk/sh//busybox`. The filesystem receives
`sh//busybox` with final following disabled and one expansion left.

Ticket 17 supplies inode 13 for `sh`. Its target is `//usr`.
The [ext4 reply](#returning-an-ext4-stat-link-to-the-namespace)
separates that text from `//busybox`. The [retained view](#returning-to-the-namespace-during-stat)
selects mount 8 for `/usr` and delegates `busybox` with final
following still disabled and no expansions left. The original
grant cannot start this walk. Ticket 17 cannot supply its first read.

Tickets 18, 19 and 20 supply the bitmap, directory and inode 11.
The [target fields](design/root-block.md#tk-ext4-stat-result-001)
require the new request and the target's own view. Neither the old
request nor the link's view can release the fields. No slot is
proposed and no file contents are read.

The combined case passed in 99 seconds under 512 MiB. Both
interpreter modes and both hosted x86-64 builds, artifact checks
and results passed at `-O0` and `-O2`. This checks selection and
metadata on fixed records. The mounts share a single immutable
volume and ticket domain. Live mount changes remain unverified.

### Observing the mounted root

[TK-DEC-561](design/root-block.md#tk-ext4-root-stat-001) takes the
mount selected by the namespace and the [allocated root](#loading-the-allocated-root)
from the same volume. It uses no relative name, listing or additional
read. The [mount owner](design/immutable-file-description.md#tk-vfs-root-stat-001)
requires the selected mount, the reported mount and the current
permission to agree on the same operation.

The [fixed root cases](tools/device-tree/README.md#check-mounted-root-attributes)
use mount 9 on storage device 7. The checked inode 2 has three links,
4096 bytes, eight allocated sectors and a preferred I/O size of 4096.
The filesystem comparison checks both halves of the user and group
IDs and an access time one nanosecond before the epoch. An incomplete
load, changed volume, different generation or another inode withholds
the observation. An unsupported flag or invalid nanoseconds can still
leave a loaded root, but cannot supply attributes.

The mount cases compare the resulting mode `040755`, caller IDs,
device 256, link count, size, allocation and times. They also cover
missing and crossed replies, a changed view, invalid mode bits and
an absent grant. The four filesystem cases and four mount and file
cases passed both interpreter modes, both hosted x86-64 builds,
artifact checks and results under the 512 MiB limit. Live mounts,
credentials and changes during publication remain open.

### Observing an open directory

[TK-DEC-562](design/root-block.md#tk-ext4-listing-stat-001) keeps
the checked inode and mount with the completed listing. The root
and child cases use the same proposed description 9 on mount 7.
They return distinct views of inodes 2 and 11, each with its own
ordered rows. A pending walk, changed request, rejected proposal or
withdrawn stability confirmation supplies no observation.

The [directory owner](design/directory-description.md#tk-vfs-directory-stat-001)
checks the selected live reference and all rows against that observation.
Two references to description 5 give the same directory fields.
Crossing their serials, changing a row from `bin` to `lib`, or dropping
the last row from either side prevents publication. A second check
requires the current mount, inode view and visible IDs to agree.
The synthetic inode has three links, 4096 bytes and eight allocated
sectors. Those values come from the inode, independently of the listing.

The [three selection and four attribute cases](tools/device-tree/README.md#check-an-open-directory-observation)
passed both interpreter modes and both hosted builds, artifact checks
and result comparisons under the 512 MiB limit. Real directory
lifetimes and live mount and permission changes remain unverified.

### Continuing a delegated component

[TK-DEC-544](design/root-block.md#tk-ext4-component-continue-001)
keeps the unused ticket interval with a completed inode. The
[component loader](kernel/filesystems/ext4.t) derives the opening
request from the checked selection. `component-descend` takes the
load and an independent search grant. `component-open` checks the
final grant. `component-follow` uses the relative link decision to
start another component in the containing directory. None takes a
replacement request, walk, ticket or capacity.

Each open or descent resolves its target once. The request comparison
and access decision use that same target. Computing the selection
again would repeat the check of the completed directory search and
its allocation map.

The [comparisons](tools/device-tree/test_ext4_component_continue.py)
start with a request for `bin//shell`. The directory search selects
inode 11 on ticket 17. Its grant covers the full original spelling.
Ticket 18 checks the allocation of block 27. Ticket 19 supplies that
directory and ticket 20 selects inode 13 at byte 11264. The checked
path is `bin/shell`. A file grant with this shortened spelling must
fail because the pending request still has both separators.

The independent search control ends at the same inode 11 and has no
opening request. A mismatched proposal, prior directory grant, absent
decision, pending inode or cancellation cannot authorize descent.
An exhausted interval still leaves the checked directory visible.
Only a completed search can report a missing child. For a relative
link from `shell//sh` to `missing`, the miss belongs to `missing//sh`
with zero remaining expansions.

All five [continuation cases](tools/device-tree/README.md#check-a-delegated-continuation)
passed the directory and file interpreter modes and both x86-64
artifact and result comparisons at `-O0` and `-O2`. Together they took
362 seconds with a 512 MiB limit, swap disabled and 60 seconds per
invocation. These are arithmetic checks on invented records. The
owner still supplies independent access decisions and stable media.

Two [link comparisons](tools/device-tree/README.md#check-a-delegated-continuation)
also passed in all four modes. The link text `bin` replaces
`shell//sh` with `bin//sh`. After selecting inode 11 on ticket 20,
neither the original grant nor one with an unspent allowance can
start another read. The new grant with zero expansions remaining
can ask for the bitmap on ticket 21. With `/bin` as the link text,
the namespace gets the original request, absolute text and `//sh`
separately. There is no local selection, file backing or miss.

### Following the queue to a name

The [queue comparison](tools/device-tree/test_ext4_queue_search.py)
continues the [four metadata reads](#following-one-queue-to-inode-2)
on the same synthetic Q35 port. The [complete loader](#selecting-every-read-on-one-queue)
selects all four metadata reads. The first header sector leaves
the reader waiting with no delivery. Each complete report advances
the loader. After ticket 14, `RootReady` has no further request.
`loaded-root` supplies inode 2 for the same volume. The inode bitmap
marks 2, 11 and 13 as allocated. The descriptor carries the new
checksum.

The [exact search](design/root-block.md#tk-ext4-search-001) takes
the verified root, including its map, and the requested name.

| Submissions | Ticket | Sector range | Purpose |
| ---: | ---: | ---: | --- |
| 1 through 5 | 11 through 14 | [Metadata sectors](#following-one-queue-to-inode-2) | Load inode 2 |
| 6 through 13 | 15 | 2064 through 2071 | Check allocation of block 20 |
| 14 through 21 | 16 | 2208 through 2215 | Validate the entire directory block |

The comparison checks the first and last frame of each eight-sector
read. At seven sectors the reader must still be waiting without a
delivery. The directory begins with the two anchors and contains
`bin` in the first sector. Its checksum ends in the last sector.
An exact match needs both. The search supplies no directory listing.

Inode 11 is ten 256-byte slots into the table at block 8. Its byte
offset is `8 × 4096 + 10 × 256 = 35328`. The partition begins at
sector 2048, so ticket 17 selects sector `2048 + 35328 / 512 = 2117`.
Ticket 16 already belongs to the directory read.

All three [hosted cases](tools/device-tree/README.md#check-one-queue-through-directory-search)
passed both interpreter modes and compiled x86-64 at `-O0` and `-O2`
under 512 MiB with swap disabled. The comparison checked each fresh
artifact before execution. The name `bin` selected the slot above.
`Bin` yielded a definite miss. Changing only the final checksum byte
made the search unavailable. In both negative cases the port was idle
and no inode frame was available. This comparison stops at the frame
for inode 11. It does not establish a mount or live I/O.

#### Reading the selected inode

The [next two cases](tools/device-tree/test_ext4_queue_search.py)
add a 22nd transfer on that port. The group bitmap also marks block
21, which the new directory inode names. Both cases select inode 11
with ticket 17. The transport delivers the first 256 bytes of sector
2117 and returns to idle. The comparison checks the full delivery,
including partition, position and every byte. The second half of the
sector contains only padding.

The [member reader](design/root-block.md#tk-ext4-lookup-001) retained
`bin`, inode 11, type hint 4 and the verified directory metadata.
The directory had mode `040755`, two links, size 4096, extent flag
`0x80000` and generation `0x1234ABCE`. Recomputing the checksum for
inode 13 left the target unavailable even though both slots were
allocated. No traversal grant or child block read follows.

An earlier comparison ended with code 241 after the `-O0` artifact
check and before a confirmed result. Its cause is unknown. The
[geometry prefix](#primary-ext4-record) avoids repeated field scans
over the entire header. The wide count, legacy format, primary read,
last covered octet, explicit seed and check ordering cases all passed
after this change. Both member cases passed in both interpreter modes
and compiled x86-64 at `-O0` and `-O2` under the original 512 MiB limit
with swap disabled and a 60-second deadline for each invocation.

#### Moving the inode table

The [relocation case](tools/device-tree/test_ext4_queue_search.py)
moves the four table blocks from 8 through 11 to 16 through 19.
The descriptor gives the new location and the checksum of the revised
block bitmap. The bitmap locations and directory block stay fixed.
The relocation adds `8 × 4096 = 32768` bytes, or 64 sectors, to both
inode positions.

| Request | Ticket | Partition byte offset | Sector | Start within sector |
| --- | ---: | ---: | ---: | ---: |
| Root inode 2 | 14 | 65792 | 2176 | 256 |
| Selected inode 11 | 17 | 68096 | 2181 | 0 |

The provider still supplies exactly 22 transfers. A separate call to
`member-target` presents the same inode bytes, partition, ticket and
length with the previous offset 35328. Only the offset changes.
Both interpreter modes and compiled x86-64 at `-O0` and `-O2`
accepted the directory at 68096 and rejected the old position.
The port returned to idle. The same 512 MiB limit, disabled swap,
60-second deadlines and artifact checks applied.

#### Following a regular file open on the same queue

The [regular file case](tools/device-tree/test_ext4_queue_search.py)
starts with a delegated request for `shell` and a search decision
for the root. The [component loader](#scheduling-one-pathname-component)
selects all three reads after the root metadata. Its ticket interval
is 15 through 17 and it retains 4096 bytes of capacity. The reader
reports waiting after the seventh sector of each full block. Both
reports leave the exact selection unchanged. The eighth sector
completes each read.

The directory names inode 13. Ticket 17 therefore selects
`8 × 4096 + 12 × 256 = 35840` bytes from the partition start.
Transfer 22 supplies sector `2048 + 35840 / 512 = 2118`. The reader
returns exactly 256 bytes and releases the port. No further read
is pending. The [open decision](design/root-block.md#tk-ext4-open-001)
rejects the root search grant for this file. With a matching file
grant it offers description 9 and both copies of the five-byte file's
version. The comparison stops before installing a descriptor or
reading file data.

Both interpreter modes and both hosted x86-64 profiles passed with
the single retained walk. The 512 MiB limit, disabled swap, 60-second
deadlines and source, dependency and executable checks were unchanged.
The [earlier directory case](#reading-the-selected-inode) passed
again with the shared transfer fixture and the updated filesystem.

#### Installing a descriptor after the queue lookup

The [mount and file comparisons](tools/device-tree/test_ext4_queue_file.py)
start with the same four inherited references. The namespace resolves
`/disk/shell` with flag word zero and a zero link budget. It proposes
description 5. The mount contract includes status 32768, a successful
pathname copy, a clear close-on-exec bit and the delegation
`(7, Some "shell", 5, false, false, true, 0)`. The suffix is a byte list.

The queue caller takes those fixed observations as input. It obtains a
fresh proposal from the table and supplies independent root and file
grants. After the same 22 transfers, the [file owner](design/immutable-file-description.md#tk-vfs-range-descriptor-001)
must acquire a reference for that proposal. Reusing the root grant
produces no receipt. Even with the successful lookup outcome, the
table then retains descriptor 3 and leaves descriptor 4 free.

With the file grant, descriptor 4 refers to description 5, serial 1.
The [x86-64 adapter](kernel/arch/x86_64/vfs/descriptor-arguments.t)
routes a sequential request for seven bytes. The file has five bytes
and the caller supplies capacity for five. The resulting window carries
the verified inode version, offset zero and length five.

All [queue callers](tools/device-tree/test_ext4_queue_file.py) use
`component-open` to take the request and target from the same
completed component. The caller supplies only the file grant.
The [installation check](step-4-source-descriptors.md#confirming-a-new-file-description)
must return (5, 1) before the file owner can retain the candidate.
The two 22-transfer cases also try the withheld result with that
same candidate. Even the reference from the successful table cannot
select it for I/O.

Both sides of the contract passed in the directory and file interpreters
and on hosted x86-64 at `-O0` and `-O2`. The two callers compare against
the same values independently. An earlier single caller with all twelve
modules passed both interpreters and exited with code 241 before a
confirmed compiler build. The cause remains unknown.

After [early release of shared bodies](#releasing-duplicate-checked-bodies-before-emission)
the combined caller passed all four modes. It obtains the proposal and
delegation directly from the namespace and inherited table, then uses
the same selection and grant checks as the separate queue case. These
comparisons kept the 512 MiB limit, disabled swap and the 60-second
deadline for each invocation.

After adding open confirmation, all six queue cases passed again
in the two interpreters and hosted x86-64 at `-O0` and `-O2`. These
included both 22-transfer opens, both 14-transfer sequential reads,
the 18-transfer positional read and the 19-transfer child read.
The run took 860 seconds under the same limits and checked source,
dependency and executable digests for each compiled result. These
are synthetic queue reports. Live I/O and atomic publication of
the table and file remain unverified.

#### Scheduling a file window

[TK-DEC-542](design/root-block.md#tk-ext4-file-load-001) gives the
[ext4 provider](kernel/filesystems/ext4.t) a verified inode, an exact
VFS window, a ticket interval and reusable block capacity. The owner
submits the selection from `file-load-request` and passes the reader
report to `file-load-return`. A partial report preserves the same
selection. A completed block consumes one ticket. A failed transfer
and an invalid selection remain distinguishable.

The [two-block example](tools/device-tree/test_ext4_file_load.py)
reads seven bytes from offset 1021 in a 1029-byte file. Tickets 18
and 19 select the allocation bitmap and block 30. The provider offers
`XYZ` from the last three bytes of that block. It needs confirmation
of those bytes and a remaining request for four bytes at 1024 before
issuing another read. Tickets 20 and 21 then select a fresh bitmap
and block 27. The second piece is `HELL`. Only confirmation of that
piece with no remaining window ends the operation.

The sparse example covers offsets 1022 through 1026. A hole and an
unwritten extent supply two and three zero-valued bytes respectively
with no block capacity or tickets. A separate example uses an initialized
second block. The preceding hole leaves ticket 18 available for its
bitmap. A different file version, changed bytes, a shifted start or
a shorter remaining request prevents that selection.

All seven [hosted cases](tools/device-tree/README.md#check-the-ext4-file-loader)
passed the directory and file interpreters and x86-64 at `-O0` and
`-O2`. They include exhaustion between bitmap and data, a free block
in a valid bitmap, stale or incomplete reports and cancellation during
both reading and assembly. The first interpreter run rejected a named
tuple containing a file cursor. Binding its fields individually kept
the same values within the supported parameter forms. All seven passed
again in 372 seconds with the single retained cursor and the
[updated hosted compiler](#passing-an-unchanged-union-between-functions).

#### Sharing a cursor between file interfaces

[TK-DEC-621](design/root-block.md#tk-ext4-file-load-001) gives the
[direct reader and loader](kernel/filesystems/ext4.t) a common
`FileStep`. Previously, the scheduler consumed a `FileRead` with
cursor fields in both the waiting and piece alternatives. The
internal step now holds one cursor alongside the action. The loader
applies its own ticket and capacity checks to a block action. The
direct interface still returns `WaitingFile`, `FilePiece` or
`UnavailableFileRead`. Both retain the original target, extent
map, remaining count and consumed tickets when advancing.

The [new comparison](tools/device-tree/test_ext4_file_load.py) asks
for five bytes starting two bytes before the end of block 30.
Tickets 18 and 19 select the allocation bitmap and block 30. The
second logical block is a hole. Both interfaces offer `ab` at 1022
and, after acceptance, three zeros at 1024 with no further request.
The loader has no ticket left. It refuses to advance without the
receipt and finishes only after confirmation of the zeros.

Six [loader cases](tools/device-tree/README.md#check-the-ext4-file-loader)
passed in 114 seconds. They covered this boundary, admission, reports,
two initialized blocks, sparse pieces and receipt checks. Six [direct
cases](tools/device-tree/README.md#check-a-regular-file-read) passed
in 99 seconds. They covered a partial read, checked continuation,
pending and late failures, sparse EOF and ticket reuse. Each case
passed both interpreter modes and the hosted x86-64 builds, manifests
and exact results at `-O0` and `-O2`. The comparisons kept 512 MiB
without swap and 60 seconds per invocation. The [seven reads](#using-one-file-cursor-in-the-seven-reads)
exercise the same step through the program loader.

The [child source comparison](tools/device-tree/README.md#compare-the-child-read-inputs)
identified both callers with the changed ext4 module. It did not
build or run either caller.

| Caller | SHA-256 |
| --- | --- |
| Publication | `2de68704515382a974564804448d9c244d2e33c823705dfef95e3dd7cdc002eb` |
| Retry | `827752aec41693d9e548595c6c5e59ef826e424e3e2bc18086a2964c289b75df` |

#### Retaining the opened file for a read

[TK-DEC-546](design/root-block.md#tk-ext4-open-load-001) keeps the
verified target inside the regular file alternative of `MemberOpen`.
The VFS still receives the proposal and the two views from
`open-backing`. A read now passes that retained open and the
[initial provider request](step-4-source-descriptors.md#starting-a-read-on-the-right-open-description)
to `open-file-load`. The caller cannot select a different inode
between opening and starting the loader. The existing `file-load`
operation remains available for an independent verified target.

The [open comparison](tools/device-tree/test_ext4_open.py) opens
inode 13 twice. The views and windows are identical. Pairing either
open with the other's request supplies no block selection. Each
matching request can ask for block 3 with ticket 18. An old generation,
absent request, mismatched grant, reused inode ticket, 1023 bytes of
space or a window past EOF also supplies no selection. In the control,
ticket 19 selects block 30 and the loader offers exactly `abcde`.

The first directory comparison rejected a named tuple parameter
containing `MemberTarget` with `E-UNSUPPORTED-PARAMETER-CLASSIFIER`.
Passing the target directly and binding the remaining fields individually
kept the same values. This [case and the previous regular open](tools/device-tree/README.md#check-a-delegated-ext4-open)
then passed both interpreter modes and hosted x86-64 at `-O0` and
`-O2` under 512 MiB. The checks use synthetic records. Live association,
stable storage and release on last close remain owner obligations.

The [queue callers](tools/device-tree/test_ext4_queue_file.py) now
start the file loader from the same `picked` value that supplied the
backing at open. The file target is no longer a separate read input.
The [child read](#reading-through-a-child-directory-on-one-queue)
requests five bytes for description 5. A mismatched copy leaves
that same initial request available. After a successful sequential
read, EOF produces no provider request.

The [positional read](#reading-across-two-blocks-on-one-queue) starts
at offset 1021 on the same description. After accepting `XYZ`, the
VFS has a four-byte continuation but no new provider start. Only the
existing cursor can consume that acknowledgement and select the next
bitmap. A subsequent sequential call starts at zero.

The two 14-submission controls and both longer reads passed in both
interpreter modes and both hosted compiler profiles. The four checks
took 544 seconds under 512 MiB with swap disabled and a 60-second
deadline per invocation. Both compiled profiles verified the caller,
module identities, source and executable digests before each run.

#### Observing an open inode

[TK-DEC-554](design/root-block.md#tk-ext4-file-stat-001) keeps
three quantities separate in the [hosted comparison](tools/device-tree/README.md#check-allocation-and-times-on-an-open-file).
The file is 2049 bytes long. Its first 1024 bytes have no mapping.
An unwritten block follows, and one byte of the final initialized
block is visible. The checked inode reports four 512-byte sectors
and a preferred I/O size of 1024. Rounding the length up to five
sectors would give a different answer.

[Two grants](tools/device-tree/test_ext4_open.py) retain distinct
description identities with equal attributes. Both IDs use nonzero
upper halves. The access time is one nanosecond before the Unix
epoch, the modification time uses a signed low word with one epoch
bit, and the change time uses both bits. Refused grants, stale
sizes and an absent stability confirmation yield no observation.

The [extension cases](tools/device-tree/test_ext4_open.py) include
zero allocated sectors on a nonempty sparse member, a count of two
filesystem blocks converted to four sectors and a partially present
timestamp extension. A large record with zero declared extra size
keeps its original checksum width and uses all three time extensions.
An all-ones user or group, or a nanosecond value of one billion,
withholds the observation. These are checks on invented records.
Live identity mapping and pending reservations remain open.

The three file attribute cases, the existing sparse data comparison
and both [directory controls](tools/device-tree/test_ext4_inode.py)
passed the directory and file interpreters, hosted x86-64 at `-O0`
and `-O2` and both artifact checks within the 512 MiB wrapper.

#### Deriving logical data ranges

[TK-DEC-552](design/root-block.md#tk-ext4-data-ranges-001) keeps
the [file layout](kernel/filesystems/ext4.t) private. The [extent
decoder](kernel/filesystems/ext4-extents.t) checks the complete leaf,
directory exclusions and representation as it does for a read. It
then converts only initialized runs to logical byte intervals.

The [open example](tools/device-tree/README.md#check-the-data-ranges-of-an-open-file)
uses a 4099-byte file on 1024-byte blocks.

| Logical bytes | Backing | Reported data |
| --- | --- | --- |
| 0–1023 | Block 30 | [0, 1024) |
| 1024–2047 | Block 27 | [1024, 2048) |
| 2048–3071 | Unwritten block 32, no additional cached data | None |
| 3072–4095 | No mapping | None |
| 4096–4098 | Two-block run beginning at 34 | [4096, 4099) |

Two opens return the same intervals with identities 1 and 2.
Withholding the cache confirmation, repeating the first grant on
the second open or changing the granted size withholds the map.
The [leaf comparison](tools/device-tree/test_ext4_extents.py) also
checks empty files and an uninitialized mapping. A zero-length run
or a directory overlap past EOF still invalidates the whole leaf.
This operation makes no allocation claim and supplies no file bytes.

Five extent comparisons and two open comparisons passed the directory
and file interpreters, hosted x86-64 builds, artifact checks and results
at `-O0` and `-O2`. They used 512 MiB with no swap and a 60-second
deadline per invocation. The read controls cover the shared bounds,
representation checks, directory exclusions and ordinary loader.

#### Counting storage tickets for a file window

[TK-DEC-623](design/root-block.md#tk-ext4-file-demand-001) counts the
bitmap and data requests for a single file window. The [extent
decoder](kernel/filesystems/ext4-extents.t) checks the entire leaf,
then intersects the request with at most four initialized intervals.
Only the first and last logical block of each intersection enter
the calculation.

The [mixed file](tools/device-tree/test_ext4_extents.py) has initialized
blocks 0, 1, 2 and 5, a hole at 3 and unwritten storage at 4. Each
block is 1024 bytes. Only five bytes of block 5 belong to the file.

| Byte window | Initialized blocks touched | Tickets |
| --- | --- | ---: |
| [1, 1024) | 0 | 2 |
| [1023, 1025) | 0 and 1 | 4 |
| [2047, 2049) | 1 and 2 in different runs | 4 |
| [3072, 5120) | None | 0 |
| [3071, 5121) | 2 and 5 | 4 |
| [0, 5125) | 0, 1, 2 and 5 | 8 |

A second file spans 4,294,967,295 logical blocks. Its first 32,768
blocks and its last block hold data. The result was 65,538 tickets
without iterating through the holes. Invalid ranges, unsupported
block widths, external trees, a malformed later run and directory
overlaps withheld the count.

The first refusal comparison passed interpretation but stopped at
`-O0`. The compiler treated division with a compound positive-width
condition as fallible. An explicit zero-width branch, as in the
existing file reader, kept the division in the supported form.
The [two new comparisons and three controls](tools/device-tree/README.md#count-tickets-for-one-file-window)
then passed both interpreter modes, hosted x86-64 builds, manifests
and exact results at `-O0` and `-O2` in five seconds under 512 MiB
without swap and 60 seconds per invocation. No storage was reserved.

#### Counting tickets against the retained file

[TK-DEC-624](design/root-block.md#tk-ext4-file-demand-001) connects
the [window count](#counting-storage-tickets-for-a-file-window) to
the [idle program files](kernel/filesystems/ext4.t). The output
identifies the object and description, the original cursor and
exclusive end, and the number of tickets required. Checking the
count does not spend a ticket or renew a grant.

The [paired example](tools/device-tree/README.md#check-renewal-of-block-tickets)
uses two names for inode 13. The first 64 bytes and the next 56
each need two tickets from description 41. Its cursor stays at 18.
Reading the whole file through description 42 needs two tickets
from its distinct grant. Its cursor changes from 23 to 27 on
renewal. An exhausted grant still gives a count. An active transfer,
missing peer, mismatched object, unknown description or range past
EOF gives no count. The first read still selected bitmap ticket 18.

The [sparse example](tools/device-tree/test_ext4_renewal.py) starts
with no tickets left. A two-byte window across blocks 0 and 1 needs
four tickets. The actual loader refused it. A three-byte window from
2047 includes one stored byte and needs two tickets. Both bytes at
2048 lie in a hole. The count was zero and the loader offered two
zeros without a block request.

The paired count and renewal control passed in 114 seconds. The
sparse case passed in 34 seconds. Each passed both interpreter
modes, hosted x86-64 builds, manifests and exact results at `-O0`
and `-O2` under 512 MiB without swap and 60 seconds per invocation.

The [child](tools/device-tree/README.md#compare-the-child-read-inputs)
and [seven-window](tools/device-tree/README.md#compare-the-seven-window-inputs-and-expected-answer)
source comparisons identified the following inputs after the extent
and storage changes. Neither command built or executed a caller.

| Caller | Input SHA-256 |
| --- | --- |
| Publication | `78f52d3009da30e5023202af092cdc52ea43f7f94f75ee2aea46a0171bde5679` |
| Retry | `2bbe8ce0164a90ee8533cacbe0144fedd36e19aba99fac59f55563fadd3c22df` |
| Seven windows | `c780901beea3e0a607b0eb8bee24f0f61782de8472ac280ef9a72a2b22c1c57c` |

#### Decoding the main ELF table through an indexed file

The [mounted lookup comparison](tools/device-tree/README.md#inspect-an-indexed-elf-file)
starts with the name `/tmp/shell` in a frozen synthetic namespace.
The [same search](design/root-block.md#tk-ext4-program-acquire-001)
supplies the VFS reference and storage grant for inode 13.
The process owner supplies a successful access decision and
description 41. The format owner receives a fixed initial selection,
format decision and hook result. File contents supply the load row.

The [initial version check](design/elf-files.md#tk-x64-elf-inspection-versions-001)
matches the current opening to the idle reader. The map walk
uses tickets 18 and 19 for the allocation bitmap and block 27.
A different thread in the observation at completion withholds
the idle storage. With the original caller, both metadata
requests use [individual reservations](#reserving-one-metadata-window).

| Read | Requested | VFS window | New reservation | Bitmap and data tickets |
|---|---|---|---|---|
| Prefix | 256 bytes | `[0, 120)` | `[22, 22)` | 20 and 21 |
| Table | 56 bytes | `[64, 120)` | `[22, 24)` | 22 and 23 |

The prefix ended before the trailing four marker bytes. After
retiring that answer, the reader requested the table from block
30 using the same map. It rechecked the private reader and
storage after retiring the table. The [accepted load input](design/elf-loads.md#tk-x64-elf-backed-inputs-001)
had a single read-only row at 4096 with 120 stored bytes and
180 bytes in memory. The VFS released the reference.

Both interpreter modes, the hosted x86-64 `-O0` build, manifest
and executable comparison passed under 512 MiB. The `-O2` build
exceeded the 60-second deadline per invocation. The original
caller used separate steps for the two reads. The current caller
uses one fold and compares both complete receipts. Both callers
reached the same stage. The optimized artifact and result remain
unverified. This timeout does not explain the separate signal 15
in the [reservation comparison](#reserving-one-metadata-window).

The fixture does not install pages or execute the file. Live
storage, permission evaluation and native loading remain open.

#### Reserving one metadata window

[TK-DEC-680](design/root-block.md#tk-ext4-program-metadata-001)
lets the [storage owner](kernel/filesystems/ext4.t) reserve a
window using the format's [current ticket](step-4-elf-interpreter.md#checking-the-five-metadata-requests-against-the-readers)
before the tables are known. Check the original ticket on every
observation of the reservation. Use only its in-file portion to
count the block visits.

The [synthetic comparison](tools/device-tree/README.md#check-a-metadata-reservation)
kept the two remaining tickets for the 256-byte prefix of a
120-byte file. Changing the requested count to 120 preserved the
block count but invalidated the reservation. The interpreter had
spent both its tickets on its extent map. It received `[27, 29)`
from `[27, 32)` while the first grant stayed unchanged. A missing
or changed request, wrong reader, short or overlapping grant,
stale media generation and changed queue receipt were refused.
An empty window, a negative position or EOF supplied no offer.

Both interpreter modes passed under 512 MiB. The initial compiler
check rejected equality on an optional ticket. The reader now
matches presence explicitly and compares the five fields. On
the corrected source both interpreter modes passed again. The
bounded runner then reported signal 15 for its direct child
before the first hosted build was confirmed. Both compiled
results and the cause of the interruption remain unknown.

#### Reading a split ELF span from an indexed file

The [indexed segment comparison](tools/device-tree/README.md#read-a-split-elf-span-from-an-indexed-file)
uses a synthetic 120-byte file, a supplied execution decision
and one decoded read-only row. The VFS takes a private reference
on the lookup result. Its view supplies the observation for
[map preparation](design/root-block.md#tk-ext4-program-map-001).
Bitmap ticket 18 and node ticket 19 establish the mapping.

The whole window would fit the two remaining tickets. With a
64-byte limit the [ELF plan](design/elf-placement.md#tk-linux-elf-file-spans-001)
visits block 30 twice. The [allocator](design/root-block.md#tk-ext4-program-allocation-001)
rejected a proposal reusing 19 and another offering three tickets.
It assigned `[22, 26)` from `[22, 28)`, retiring the old grant.

| ELF ticket | File bytes | Bitmap | Data |
|---|---|---|---|
| 7 | `[0, 64)` | 22 | 23 |
| 8 | `[64, 120)` | 24 | 25 |

Both pieces matched independent byte expectations. No idle view
was available during the first outstanding answer. The second
piece began after retirement, checked allocation again and left
no unused ticket in the file grant. The policy confirmed the
[placement](design/elf-placement.md#tk-linux-elf-segments-001)
and the VFS released the reference.

Both interpreter modes passed under 512 MiB. The bounded runner
reported that its direct child terminated on signal 15 before
the first compiled build was confirmed. The cause and both
compiled results remain unknown. This comparison uses fixed
records. ELF decoding from an indexed file, live storage and
native loading remain open.

#### Preparing a private file before the first read

[TK-DEC-677](design/root-block.md#tk-ext4-program-map-001)
lets the [private reader](kernel/filesystems/ext4.t) request a
map by object and description. Only idle files with complete
matching views can start. The private file supplies the lookup,
inode, grant and capacity to the same decoder as an application
open. The caller must confirm both views in their original order
after the last node. A pending transfer supplies no idle files.

The [synthetic comparison](tools/device-tree/README.md#prepare-a-private-extent-map)
followed inode 13 to block 27. Before preparation the external
map supplied no count. After bitmap ticket 18 and node ticket 19,
description 41 had two tickets left for block 30. A repeat needed
no metadata. A leaf inside the inode could start with an empty
grant. A checksum for inode 12, an incomplete grant, a missing or
crossed report, a contradictory wait and cancellation supplied
no map. A late reply left cancellation unchanged.

With two descriptions of the same inode, description 42 spent
its own two tickets first. Description 41 still began at 18.
Changing only the peer's link count or reversing both observations
at confirmation withheld both files. The peer's spent tickets
remained unavailable to the first file. All five methods passed
both interpreter modes, the hosted x86-64 builds, manifest checks
and exact comparisons at `-O0` and `-O2` under 512 MiB.

#### Keeping a verified map after a private read

[TK-DEC-676](design/root-block.md#tk-ext4-file-demand-001)
keeps the [file map](kernel/filesystems/ext4.t) with its private
description when the VFS confirms the assembled bytes. A later
window and the [piece calculation](kernel/filesystems/ext4-extents.t)
use the same verified runs. The map survives grant replacement.
Each visit to initialized storage still starts with a bitmap read.

The [retained map comparison](tools/device-tree/README.md#count-visits-after-a-private-read)
spent tickets 18 and 19 on a 120-byte file. A collection waiting
for VFS confirmation supplied no idle count. After confirmation,
the last 56 bytes required two tickets even with none left. The
120-byte span with a 64-byte limit visits the block twice. An
overlapping eight-byte span visits it once more. A zero-length
span at EOF adds nothing. The owner rejected a grant starting at
19 and one with only five tickets. It assigned `[20, 26)` from
`[20, 28)`. The next read requested the bitmap with ticket 20.

This case and the sparse, paired allocation and two-window controls
passed directory and file interpretation and both hosted x86-64
profiles under 512 MiB with checked manifests and exact results.
These cases use inode leaves and synthetic storage observations.

#### Counting block visits across pieces

[TK-DEC-626](design/root-block.md#tk-ext4-piece-demand-001) counts
each read of a stored block when one span needs several transfers.
For example, the first 120 bytes in an initialized block need two
tickets with a limit of 120. With a limit of 64 the second piece
checks the same bitmap and block again, for four tickets in all.
At a cut exactly between blocks, the [counter](kernel/filesystems/ext4-extents.t)
counts that boundary once.

The [independent walk](tools/device-tree/README.md#count-block-tickets-across-split-reads)
visits every piece for 12 combinations of block width, page width
and transfer limit. The five spans per combination include an
unaligned start, a start in unwritten storage, repeated data and
an empty range at EOF. Logical blocks 0 to 2 and 5 to 13 hold
data. A hole and an unwritten block separate the first two runs.
The transfer limit still measures from the start of the piece
when the next initialized run begins.

The large file spans 4,294,967,295 blocks of 65,536 bytes. Only
32,769 blocks are initialized. With one byte per page or one
byte per request on a much larger page, both cases returned
4,295,098,368 tickets. The calculation uses the retained runs,
page portions and at most 16 alignment steps per portion.
Malformed maps, a missing span list, invalid pages, a zero limit
and a later span beyond EOF withheld the count.

Both split-read comparisons and the two single-window controls
passed in seven seconds. Each passed both interpreter modes,
hosted x86-64 builds, manifests and exact results at `-O0` and
`-O2` under 512 MiB without swap and 60 seconds per invocation.
These checks use invented extents and reserve no tickets.

#### Opening the same sparse inode twice

The [sparse comparison](tools/device-tree/test_ext4_open.py) opens
`/disk/shell` twice on the same table. Both grants name inode 13.
Slots 0 and 1 return distinct [first references](step-4-source-descriptors.md#confirming-a-new-file-description)
for descriptions 1 and 2. The second completion cannot confirm the
first proposal. Offering the second reference to the first file
owner leaves no provider request.

Both positional reads ask for five bytes at offset 1022. Neither
open can supply a piece for the other description. With the matching
request the loader offers two zero bytes from the hole. For the
second open the VFS accepts this prefix and confirms the remaining
window. The same loader supplies the final three zeros from the
unwritten extent. Neither piece requests storage, even with no
available tickets or block buffer. The comparison ends at the
five-byte VFS offer, before application delivery.

Both this case and the [single-open delivery](tools/device-tree/README.md#check-a-delegated-ext4-open)
passed the directory and file interpreters and hosted x86-64 at
`-O0` and `-O2` under 512 MiB. The delivery case also checked that
withholding installation discarded the candidate even when the
successful control supplied its reference.

#### Confirming a piece on the same open

[TK-DEC-549](design/root-block.md#tk-ext4-file-collection-001) keeps
the original description, start and amount with the [loader](kernel/filesystems/ext4.t).
The VFS [proposes a piece](step-4-source-descriptors.md#waiting-for-the-storage-provider).
`file-load-collect` compares the original window, checks the offered
bytes and attempts the transition. It returns the next load and the
reply together. `file-collected-load` selects that load.
`file-collection-reply` supplies the confirmation to the VFS.

The [two-open case](#opening-the-same-sparse-inode-twice) also
crossed a receipt after the initial requests. Both calls expect two
zero bytes from the same inode at offset 1022. A proposal from
description 1 failed against the loader for description 2. Its
reply carried no confirmation and the VFS could not continue.

The two correct receipts kept (2, 1022, 5) throughout. The final
receipt described three bytes at 1024. The VFS withheld delivery
when given the first reply again. Returning the last receipt to the
completed loader produced no second confirmation. The matching
control offered five bytes. This comparison and the independent
regular open passed both interpreters and hosted x86-64 at `-O0`
and `-O2` under 512 MiB.

The [loader comparisons](tools/device-tree/test_ext4_file_load.py)
also used a hole followed by an initialized extent. A direct inode
load offered the same two bytes but could not confirm a description.
The matching open confirmed them and selected the next bitmap with
ticket 18. Without that ticket the first two bytes received no
confirmation. Cancellation, a failed read and an early receipt
produced no reply. All eight loader comparisons passed in the same
four modes in 438 seconds with swap disabled and a 60-second
deadline per invocation.

The shorter `file-load-accept` receipt carries no open identity.
Supplying the same bytes and remainder to both active loads confirmed
that only a direct inode read could advance that way. The descriptor
read became unavailable. Both the paired comparison and the direct
two-block read passed the four modes after separating the interfaces.

#### Starting the next read on the same open

[TK-DEC-550](design/root-block.md#tk-ext4-file-series-001) keeps
the target and unused tickets together after a successful collection.
The [loader](kernel/filesystems/ext4.t) accepts the final collection
and a fresh VFS request through `file-collection-next`. It uses the
offset chosen by the VFS. The previous call may have been positional
or its application copy may have failed.

The final collection holds the original identity, target and unused
grant. Projecting its loader returns the ordinary completed state,
which carries no target or grant. A continuing or unconfirmed step
shares one loader field. Its reply is empty on failure. Only the
final collection can supply a file for a fresh call.

The [two-request comparison](tools/device-tree/test_ext4_file_load.py)
read `ab` with tickets 18 and 19. The next request for `cde` checked
the same bitmap and block with tickets 20 and 21. Replaying either
earlier delivery failed. Retrying offset zero also began at ticket
20. After the second call the exclusive stop at 22 prevented another
block selection. A different description, stale view, oversized
range, cancellation and repeated terminal receipt supplied no load.
Both interpreters and hosted x86-64 at `-O0` and `-O2` agreed.

With the [two sparse opens](#opening-the-same-sparse-inode-twice)
the final collection could offer two zero bytes again with an empty
ticket interval and zero block capacity. The first collection, a
repeated terminal receipt and the other open all failed to start
another read. This case and four loader cases passed in all four
modes under 512 MiB with swap disabled and 60 seconds per invocation.

The fixture tries alternative outcomes independently. A real owner
must retire the previous request and use each collection once. It
must still manage the lifetime of the description and its backing.

#### Reading through the installed descriptor

The [read comparison](tools/device-tree/test_ext4_queue_file.py) uses the
same delegated request, a fresh queue and the [1 KiB geometry](tools/device-tree/test_ext4_blocks.py).
This invented filesystem has a 32-byte group descriptor followed by
contrasting padding. The inode table starts at block 8. The partition
starts at sector 2048. Each block spans two 512-byte sectors.

| Submissions | Ticket | Sectors | Reader selection |
| --- | --- | --- | --- |
| 1–2 | 11 | 2050–2051 | Primary |
| 3 | 12 | 2052 | First 32 bytes of the descriptor sector |
| 4 | 13 | 2056 | Inode bitmap |
| 5 | 14 | 2064 | Second half, inode 2 |
| 6–7 | 15 | 2054–2055 | Allocation of directory block 25 |
| 8–9 | 16 | 2098–2099 | Directory containing `shell` |
| 10 | 17 | 2070 | First half, inode 13 |
| 11–12 | 18 | 2054–2055 | Fresh allocation check for file block 30 |
| 13–14 | 19 | 2108–2109 | File contents |

The [loader](design/root-block.md#tk-ext4-file-load-001) receives
the VFS window and the half-open ticket interval [18, 22). Starting
at 17 would reuse the inode ticket and yields no selection. One
cursor retains the verified target and ticket history. Its next
action either requests a block or offers bytes. The queue supplies
a report after each of submissions 11 to 14. After the first sector
of each block the same selection remains pending. Completing the
bitmap supplies no file bytes.

Sector 2108 starts with `abcdeTAIL`. Although the first five bytes
are already present, the queue withholds delivery until sector 2109
arrives. The [range owner](design/immutable-file-description.md#tk-vfs-range-descriptor-001)
gets only `abcde` with inode 13's version and offset zero. It returns
[the accepted piece](step-4-source-descriptors.md#confirming-a-piece-for-the-storage-provider)
and no remaining window from that same call. The loader finishes with
no outstanding selection or piece. The port returns to idle.

The two receipts exercise independent outcomes of that same offer.
With `abcdX` the adapter publishes no result and the original five
bytes remain pending at offset zero. A retry through the final
collection requests the bitmap with ticket 20. With `abcde` the
adapter publishes five. A subsequent sequential read from the updated
description returns zero without requesting storage or copy capacity.

Both interpreters passed before an initial exit of 241 with no
confirmed build. After [early release of shared bodies](#releasing-duplicate-checked-bodies-before-emission)
the same caller passed both interpreters and hosted x86-64 at `-O0`
and `-O2` under the same limits. The earlier exit remains unexplained.

The [combined cases](tools/device-tree/README.md#check-descriptor-installation-after-the-queue-lookup)
add the namespace and target open flags to the ten queue and file
modules. The application resolves `/disk/shell` and passes the resulting
delegation directly to the root and file decisions. The test checks
the delegation against the independent expectation. The 1 KiB case
then completes the same 14 submissions and both receipt outcomes in
one application. It passed in both interpreter modes and both compiler
profiles. The receipts are invented values. Live device access,
application memory transfers and mount lifetime are still unverified.

After connecting the loader and the VFS report, the twelve-module
caller stopped with code 241 after both interpreter checks. Storing
the cursor once and [sharing checked metadata](#sharing-checked-location-metadata)
each left the first build unconfirmed. With [union forwarding](#passing-an-unchanged-union-between-functions)
both the full pathname and the separate descriptor case passed both
interpreters, the artifact checks and the hosted x86-64 results at
`-O0` and `-O2`. The two cases took 234 seconds together under the same
512 MiB limit, with swap disabled and 60 seconds per invocation.
The earlier exits remain unexplained.

#### From a pathname to a stat record

The [two hosted callers](tools/device-tree/README.md#check-a-stat-record-after-the-queue-lookup)
resolve `/disk/shell` and use the same [x86-64 encoder](kernel/arch/x86_64/vfs/stat.t).
For each caller, submission ten on the synthetic queue delivers
inode 13 with ticket 17. The queue is idle after acknowledgement.
Neither caller needs another disk request for the attributes.

* The pathname caller uses `newfstatat` with `AT_SYMLINK_NOFOLLOW`
  and `AT_NO_AUTOMOUNT`. The absolute path ignores descriptor −1.
  Mount 7 receives the name `shell`, a final no-follow decision and
  an allowance of three links. The [retained search](#completing-a-stat-search)
  supplies the file view without opening a descriptor. This caller
  does not include the descriptor table.
* The second caller opens the file after inheriting four slots.
  The [slot check](design/boot-stat.md#tk-x64-range-stat-001) confirms
  that slot 4 selects description 5 and serial 1 with both the table
  and [file owner](step-4-source-descriptors.md#observing-regular-file-attributes-through-an-alias).
  Both `fstat` and [empty-name `newfstatat`](step-4-source-descriptors.md#observing-a-regular-file-with-an-empty-name)
  with `AT_EMPTY_PATH` use the [open inode](#observing-an-open-inode).

All three routes must match the [independent layout](tools/device-tree/test_mounted_stat.py)
in all 144 bytes, including negative and extended seconds, four
allocated sectors, the encoded mount device and zero reserved bytes.
An exact receipt returns zero and the same record. Both callers
check that a 143-byte destination gives `EFAULT` without any output.
The descriptor caller also checks that a withheld receipt gives
no result and that a seven-byte read would still begin at zero.

Both callers passed in the directory and file interpreters and in
the hosted x86-64 builds at `-O0` and `-O2`, including artifact
checks, under the 512 MiB limit. These are synthetic bytes and
capacity values. Native syscall delivery, user transfer and a guest
boot remain unverified.

#### From a directory name to a stat record

The [directory caller](tools/device-tree/README.md#check-a-stat-record-after-the-queue-lookup)
uses the same pathname operation and [mount decision](#observing-a-directory-member)
for `/disk/bin///`. Mount 7 receives the exact suffix `bin///`.
Submission ten selects sector 2069 and delivers inode 11 with ticket
17. The last three separators require a directory. No listing or
descriptor is needed to read the attributes.

The independent record specifies mode `042755`, three links, user
1000, group 1001, length 1024, preferred I/O size 1024 and two
allocated sectors. The access time is one nanosecond before the
epoch. Both the proposed and accepted records must match all 144
bytes. A 143-byte destination must return `EFAULT` without any bytes.

The directory caller and both regular file cases passed in both
interpreter modes and both hosted x86-64 profiles, including the
artifact checks. The caller uses invented inode records and copy
receipts. No native directory operation was exercised.

#### From a short link to a stat record

The [synthetic queue case](tools/device-tree/README.md#check-a-short-link-record-after-the-queue-lookup)
uses a mount at `/bin`. The two entries are `sh` (link inode 13)
and `busybox` (regular inode 11). The namespace passes `sh` with
final following disabled and three expansions left for both
`lstat` and `newfstatat` with `AT_SYMLINK_NOFOLLOW` and
`AT_NO_AUTOMOUNT`. The [retained observation](#observing-a-short-link)
ends at sector 2070, ticket 17, on the tenth submission. The caller
supplies no target inode. A `stat` request for the same name requires
following and cannot reuse that observation.

The independent x86-64 layout specifies device `0x12345678`, mode
`0120777`, one link, user 1000, group 1001, length 7, preferred I/O
size 1024 and zero sectors. The access time is one nanosecond before
the epoch. Compare both 144-byte records including reserved bytes.
A 143-byte destination must give `EFAULT` without bytes. A lost
receipt must leave both the result and the transfer unconfirmed.

The short link, named regular file and directory cases passed in
252 seconds under the 512 MiB limit. Both interpreter modes, the
hosted x86-64 builds at `-O0` and `-O2`, artifact checks and results
passed. The receipts are fixed values. Native memory transfer and
live access decisions remain open.

#### From a followed link to a stat record

The [target caller](tools/device-tree/README.md#check-the-target-record-after-a-relative-or-absolute-link)
observes `/bin/sh` using `stat`. It shares the directory and inode
records with the [open caller](#following-a-relative-link-on-one-queue).
The [no-follow comparison](#from-a-short-link-to-a-stat-record)
uses the same names but different owner and time fields on the link
to check those fields independently.

The namespace delegates `sh` on mount 7 with final following enabled
and one expansion left. The first ten submissions reach inode 13.
The [relative step](#following-a-relative-link-during-stat) replaces
the name by `busybox` and reduces the allowance to zero.

| Submission | Ticket | First sector | Selection |
| ---: | ---: | ---: | --- |
| 10 | 17 | 2070 | Link inode 13 |
| 11–12 | 18 | 2054 | Parent allocation bitmap |
| 13–14 | 19 | 2098 | Same parent directory block |
| 15 | 20 | 2069 | Regular inode 11 |

The caller checks the updated query, absence of an open proposal
and the idle queue after the last receipt. The original `sh` query
cannot grant attributes for the target. For `busybox`, compare
the proposed and accepted records against all 144 independently
packed bytes. The target has mode `0100755`, one link, length 5,
preferred I/O size 1024 and two sectors. A destination of 143 bytes
must give `EFAULT` without any bytes. No file data is read.

The target stat, link stat and open cases passed in 342 seconds under
the 512 MiB limit. Both interpreter modes and both hosted x86-64
builds, artifact checks and results passed. Only the open caller
installed descriptor 4. These synthetic transfers do not qualify
live storage, native copies or running the named application.

#### Comparing absolute and relative targets on one queue

The [paired stat callers](tools/device-tree/README.md#check-the-target-record-after-a-relative-or-absolute-link)
use the same mount, inode numbers, queue and [record expectation](#from-a-followed-link-to-a-stat-record).
Only the stored link text, corresponding inode fields and restart
decision differ. Both callers return the filesystem's checked reply
to the [original namespace](#returning-to-the-namespace-during-stat).

| Stored text in inode 13 | How the caller obtains the next read |
| --- | --- |
| `busybox` | Continue from the containing directory. Compare the ext4 request with the new namespace delegation. |
| `/bin/busybox` | The filesystem has no local request. The process root selects `/bin` on mount 7 again. Require the destination grant before starting a fresh search. |

Both searches require the exact name `busybox`, final following
enabled and zero expansions left. The first new selection must
be ticket 18 for bitmap block 3. Check all four final frames,
the idle port and the target record at submission 15. Compare the
144 bytes with the independently packed fields and check a short
destination. The no-follow and open controls use the relative text.

All four comparisons passed in 475 seconds under 512 MiB. Both
interpreter modes and both hosted x86-64 builds, artifact checks
and results passed at `-O0` and `-O2`. Both target records matched
all 144 bytes. The no-follow comparison stopped at link inode 13.
Only the open comparison installed descriptor 4. These synthetic
receipts leave live storage and application memory transfer open.

#### From a program name to a permission request

The [startup caller](tools/device-tree/README.md#check-a-program-name-on-the-queue)
starts with an [admitted request](step-4-runtime-environments.md#completing-the-admitted-search)
for `/bin/sh`. The process permits traversal of root 1 and mount 7.
This caller has the x86-64 startup allowance of 40. Its first
delegation requests `sh` with final following enabled.

The [same fifteen submissions](#from-a-followed-link-to-a-stat-record)
supply the link and regular file metadata. Inode 13 returns the
relative target `busybox` with an empty suffix. The namespace and
filesystem must independently reach the new query for `busybox`
with 39 expansions left. Check the bitmap, directory and inode 11
frames, the idle queue and the absence of an open proposal.

The mount assigns object 101 to the verified target. A grant for
the preceding `sh` query fails. The execution owner receives the
original six caller fields, `/bin/sh`, object 101, length 5 and
mode `0755`. The comparison ends at the request for permission,
before descriptor allocation, reading file contents or running a program.

The new comparison passed in 125 seconds. The absolute and relative
stat controls passed in 255 seconds with the same module selection
code. Each passed both interpreter modes, hosted x86-64 builds,
artifact checks and results at `-O0` and `-O2` under 512 MiB. The
[source comparison](tools/device-tree/ext4_queue_inputs.py) confirmed
that adding startup to the program caller left both measured
[child input identities](#retrying-a-child-read-after-a-failed-copy)
unchanged. It did not repeat the resource measurements.

#### From the program search to the first file bytes

The [combined comparison](tools/device-tree/README.md#check-a-private-read-on-the-queue)
continues the [same search](#from-a-program-name-to-a-permission-request)
on one synthetic Q35 queue. Submission 15 supplies regular inode 11.
The owner approves the original name and confirms VFS object 101,
private description 41 and the final `busybox` query. The [input
copy and inspection](step-4-runtime-environments.md#checking-the-first-bytes-of-a-mounted-program)
keep `/bin/sh` with its terminator. The phase 6 request asks for
256 bytes at offset 0. Only five are in the file.

| Submissions | Ticket | First sector | Checked result |
| ---: | ---: | ---: | --- |
| 16–17 | 21 | 2054 | The first sector leaves the bitmap request pending. The second confirms block 30. |
| 18–19 | 22 | 2108 | The partial block supplies no piece. The complete block supplies only `hello` from `helloTAIL`. |

The [private storage owner](#reading-a-private-program-from-the-completed-search)
acknowledges description 41, offset 0, amount 5, the complete
inode view, the five bytes and the absence of another piece.
The queue is idle. After the VFS checks this reply, the ELF
handler sees `hello` and declines the file. Releasing the private
reference ends the comparison. No application descriptor is installed.

The 19-submission case and 15-submission search control passed in
297 seconds. Each passed both interpreter modes, hosted x86-64
builds, artifact and result checks at `-O0` and `-O2` under 512 MiB.
All sectors, process identities, grants and receipts are synthetic.
This provides no evidence of a live mount, boot,
application launch or effective credential checks.

#### From a mount name to a stat record

The [mount caller](tools/device-tree/README.md#check-a-mounted-root-record-after-the-queue-load)
checks that `stat` and `lstat` on `/disk`, an empty name relative to
that working directory with `AT_EMPTY_PATH`, and `newfstatat` on
`/disk/` all select mount 7. Only the last route goes through the
complete record comparison. The namespace supplies no relative suffix
for it. In contrast, `/disk/bin` delegates `bin` and cannot consume
the saved root reply.

The [root load](#selecting-every-read-on-one-queue) ends on submission
five with ticket 14 at sector 2112. The [root observation](#observing-the-mounted-root)
reports inode 2, mode `040755`, three links, user 1000, group 1001,
4096 bytes, eight sectors and a preferred I/O size of 4096. All
144 bytes offered and returned agree with the independent record.
A 143-byte destination gives `EFAULT` without output. Withholding
the copy receipt yields no result. Both interpreter modes and both
hosted profiles passed, including the artifact checks. All queue and
copy reports were synthetic.

#### Following sparse seeks on one queue

The [paired callers](tools/device-tree/README.md#check-a-sparse-seek-before-a-read)
both open `/disk/shell` through the inherited descriptor table.
The [ordinary read](#reading-through-the-installed-descriptor)
begins at zero. The sparse file has a different inode record on
the tenth submission. The first logical block is unwritten on
block 27, the second is absent and the third uses block 30.
The file ends five bytes into that last block. The synthetic owner
confirms that no cached data augments the inode's initialized runs.

The [map from this open](#deriving-logical-data-ranges) contains
only [2048, 2053). The [descriptor operation](step-4-source-descriptors.md#searching-for-data-and-holes)
uses descriptor 4, description 5 and serial 1. Both searches start
at byte 1. `SEEK_HOLE` returns 1. `SEEK_DATA` returns 2048.
The caller observes the owner again after each decision. A
seven-byte sequential read must now request five bytes at 2048.

Both files need the same four final submissions. Ticket 18 checks
allocation and ticket 19 selects block 30. Neither search needs a
sector transfer. The offer is `abcde` in both cases. Rejecting a
copy leaves that file's own start available with ticket 20 for a
new allocation check. Accepting instead returns five and reaches
EOF. The two outcomes start from the same private offer.

Both 14-submission applications passed both interpreter modes and
the hosted x86-64 build, artifact and result checks at `-O0` and
`-O2` in 249 seconds. The 512 MiB limit, disabled swap and 60 seconds
per invocation were unchanged. Sharing the inode setup preserved
the two [recorded child caller digests](#retrying-a-child-read-after-a-failed-copy).

#### Reading twice through one descriptor

The [successive read case](tools/device-tree/test_ext4_queue_file.py)
uses the same five-byte file and one open of `/disk/shell`. It
repeats a three-byte read on descriptor 4. The first 14 submissions
follow the [same route](#reading-through-the-installed-descriptor).
The VFS checks the receipt for `abc` and publishes three. Its next
request identifies description 5 at offset 3 with just two bytes left.

The [completed collection](#starting-the-next-read-on-the-same-open)
supplies the file and ticket bounds. The idle port after submission
14 carries the next bitmap check on sectors 2054 and 2055 with ticket
20. Submissions 17 and 18 fetch sectors 2108 and 2109 again with
ticket 21. A partial data report supplies no piece.

The second proposal identifies (5, 3, 2). The first confirmation
cannot release its bytes. The matching confirmation permits `de`,
the copy receipt yields two and the next call returns zero. The
fixture checks the port is idle after both calls. No application
memory or live storage participates in the comparison.

The two-read case, positional case and both single-read controls
passed both interpreters and hosted x86-64 at `-O0` and `-O2`,
including source, dependency and executable digest checks. The
comparisons retained 512 MiB with swap disabled and a 60-second
deadline per invocation.

#### Reading across two blocks on one queue

The [positional case](tools/device-tree/test_ext4_queue_file.py) asks
for seven bytes at offset 1021 in a 1029-byte file. It uses the same
pathname and descriptor as the sequential read. Its checksummed inode
maps logical blocks 0 and 1 to physical blocks 30 and 27 respectively.
The first fourteen submissions use the sector positions above. The
last three bytes of sector 2109 are `XYZ`.

The [VFS proposal](step-4-source-descriptors.md#waiting-for-the-storage-provider)
returns that piece and a four-byte window at 1024. It retains
description 5, original start 1021 and length 7. The loader must
[confirm the transition](#confirming-a-piece-on-the-same-open)
before the VFS can advance. The VFS has no transfer for the caller
yet. The same port then carries four more submissions.

| Submissions | Ticket | Sectors | Reader selection |
| --- | --- | --- | --- |
| 15–16 | 20 | 2054–2055 | Fresh allocation check for block 27 |
| 17–18 | 21 | 2102–2103 | Second logical block |

Sector 2102 starts with `HELLO`. Completing the block supplied only
`HELL` to the VFS because the request ended one byte before EOF.
The second proposal still identifies (5, 1021, 7). It describes a
different piece with no remaining window. Returning the first reply
here must withhold the entire transfer. With the second reply, the
exact copy receipt `XYZHELL` yielded seven. The next ordinary
read on the published description requested seven bytes at offset
zero. The loader finished and the port returned to idle. Only the
last collection can start this sequential read with ticket 22.

The [hosted comparison](tools/device-tree/README.md#check-descriptor-installation-after-the-queue-lookup)
passed both interpreter modes and the x86-64 artifact and result
checks at `-O0` and `-O2`. It took 140 seconds under 512 MiB with
swap disabled and 60 seconds per invocation. All sectors, grants
and copy receipts are invented. The test stops at the next request.

#### Seeking before the two-block read

The [paired comparison](tools/device-tree/README.md#check-descriptor-installation-after-the-queue-lookup)
uses the same 1029-byte inode and 18 submissions in each application.
The [seek case](tools/device-tree/test_ext4_queue_file.py) asks the
x86-64 adapter for an end-relative move of −8 on descriptor 4.
The [range owner](design/immutable-file-description.md#tk-vfs-range-seek-001)
gets the file length from the view accepted at open. The caller
checks the adapter's result against the owner's proposed position
before looking up the descriptor for an ordinary read. The new
observation must still select description 5 and serial 1.

| How the read starts | Receipt | Next sequential request |
| --- | --- | --- |
| Seek to 1021, then read seven bytes | `XYZHELL` | One byte at 1028 |
| Read seven bytes with positional offset 1021 | `XYZHELL` | Seven bytes at zero |

Both use blocks 30 and 27 in that order. Neither seek nor positional
selection consumes a storage ticket. Only the second collection
can start the next allocation check with ticket 22. The comparison
stops there, before fetching any more sectors.

Both cases passed the directory and file interpreters, hosted x86-64
builds, artifact checks and results at `-O0` and `-O2` in 275 seconds.
The wrapper kept the 512 MiB limit with swap disabled and each
invocation had 60 seconds. Sharing the dispatch setup preserved
the recorded publication and retry input digests. Both cases use
synthetic sectors, grants and receipts throughout.

#### Reading through a child directory on one queue

The [child read](tools/device-tree/test_ext4_queue_file.py) starts at
`/disk/bin//shell`. The namespace delegates `bin//shell` for proposed
description 5. The first nine submissions use the same positions as
the [root file case](#reading-through-the-installed-descriptor).
The component grant allows tickets 15 through 20. The independent
directory decision authorizes the step from the verified `bin` to
the next search. It carries no new read tickets.

| Submissions | Ticket | Sectors | Reader selection |
| --- | --- | --- | --- |
| 10 | 17 | 2069 | First half, directory inode 11 |
| 11–12 | 18 | 2054–2055 | Allocation of directory block 27 |
| 13–14 | 19 | 2102–2103 | Directory under `bin` |
| 15 | 20 | 2070 | First half, file inode 13 |
| 16–17 | 21 | 2054–2055 | Allocation of file block 30 |
| 18–19 | 22 | 2108–2109 | File contents |

Both searches retain the original spelling, including both separators.
The [loader](#continuing-a-delegated-component) checks the file grant
against that spelling even though the verified path is `bin/shell`.
The descriptor owner checks the resulting backing before installing
slot 4. A separate read grant covers tickets 21 through 24. A
rejected copy leaves the offset at zero while the next selection
uses ticket 23. EOF after a matching copy starts no load.

The original caller passed both interpreter checks. Its two validation
runs ended with code 241 before confirming either hosted build, including
after [reducing the LLVM text](#keeping-only-the-field-reads-a-hosted-caller-uses).
The code alone cannot explain the exits.

With the same compiler, the 14- and 18-submission controls passed
in both interpreter modes and at both compiler levels in 261 seconds.
The [next caller](tools/device-tree/test_ext4_queue_file.py) builds
the same 256-byte inodes using the existing zero buffer. The fixture
compares every omitted interval with zeros before staging. It keeps
the mode, size, links, sector count, flags, extent records, generation,
both checksum halves, extra size and final sentinel as literal bytes.
All three cases still depend on the complete record checksum.

With shared padding and a single target lookup per access decision,
the child run again ended at 241 after the file interpreter result.
The final caller uses one Topal `fold` per two-sector child block.
Each iteration passes the actual report to `component-return` and
remembers the selection from before that report. In each pair the
first report must say waiting with no bytes. The last remembered
selection must still name the same bitmap or directory block. The
final loader state supplies the next request.

All 19 submissions passed together in both interpreter modes and in
hosted x86-64 executables at `-O0` and `-O2`. Both manifests, including
the application, twelve dependencies and executable digests, matched
before execution. The queue returned to idle. A copy of `abcdX` left
the five bytes available at offset zero. Confirming `abcde` returned
five and the next read returned zero. The run took 159 seconds under
512 MiB with swap disabled and 60 seconds per invocation. It used
invented sectors and receipts throughout.

The two 14-submission controls and the 18-submission positional read
also passed with the revised inode construction in all four modes.
Together those three checks took 345 seconds under the same limits.

With the [new confirmation step](#confirming-a-piece-on-the-same-open),
the child caller initially passed both interpreters and the `-O0`
artifact and result comparisons. The bounded run then exited with
code 241 before a confirmed `-O2` build. The cause remains unknown.

The [queue comparison](tools/device-tree/test_ext4_queue_file.py)
now applies the two file bitmap reports in order with one Topal
`fold`, as for the child directory bitmap. The first report must
be waiting with no bytes. The remembered selection immediately
before the second report must still be ticket 21 for block 3. The
second report must make data ticket 22 available. The file owner
obtains its next call from the reply of the same loader step.
All 19 submissions passed both interpreter modes, the two hosted
x86-64 builds, the artifact checks and both results under 512 MiB
with swap disabled and 60 seconds per invocation.

Both 14-submission controls and the 18-submission positional read
also passed with the same confirmation step. In the positional case,
the first reply could not release the second proposal. The four
queue reads took 552 seconds together. The fixtures used only
invented reports. Live device transfers, stable mounts and actual
application copies remain unverified.

With the check for [successive reads](#starting-the-next-read-on-the-same-open)
the child comparison reached both interpreter results but stopped
with status 241 before a confirmed `-O0` build. The same gap remained
after folding the two data reports, moving the grant to the final
collection and sharing the nonfinal loader field. No cause was
established. The data fold checks that the first report is waiting
with no delivery and that the loader has no piece before submission 19.

The child fixture now shares matching byte ranges of the three
single-extent inode records. For each of the two later inodes it
checks the intervals [8, 60), [64, 124) and [132, 255) against
the independently constructed root record before reusing them.
It keeps the first eight bytes, physical block, checksum fields
and final sentinel explicit. The child directory has only 40
leading bytes before the checked zero padding.

With the shared slices, exit 241 still followed the file interpreter
check. Separating intermediate observations from the next-call
checks allowed both applications to complete `-O0`. Each then
stopped at 241 before a confirmed `-O2` build.

The [child cases](tools/device-tree/README.md#check-descriptor-installation-after-the-queue-lookup)
run all 19 submissions from the pathname to the VFS offer in separate
applications. The first forwards both partial and complete reports
for the child and file blocks. It checks the intermediate frames,
the final offer and the idle port. It passed both interpreters and
hosted x86-64 at `-O0` and `-O2`.

With complete block reports alone, checking both copy outcomes
together or the rejected copy alone again stopped at 241 after a
matching `-O0` result. The exit code does not establish a cause.

The second case starts from the exact delegation checked in the
first. It proposes a fresh slot from the inherited table and checks
both copy outcomes. The ten-module comparison omits the namespace
and target open flags. With partial reports this also stopped at
241 after the `-O0` result. The current version passes only complete
blocks to the loaders, as in the root directory. Both interpreters,
both hosted builds, artifact checks and results passed in 153 seconds
under 512 MiB with swap disabled and 60 seconds per invocation. The
retry selected ticket 23. EOF required no load.

With [whole union joins](#joining-whole-hosted-unions), the
[combined test](tools/device-tree/test_ext4_queue_file.py)
`Ext4QueuePath.test_child_publication` passed both interpreter modes,
both hosted x86-64 builds, the artifact checks and both results in
162 seconds under the same limits. One application now checks the
pathname, every intermediate observation from the first case and
both copy outcomes from the second. Its two outcomes start from
the same five-byte offer. The rejected receipt leaves the next
request at zero with ticket 23. The matching receipt publishes
five bytes and the next call returns zero.

#### Retrying a child read after a failed copy

The [retry](tools/device-tree/README.md#check-descriptor-installation-after-the-queue-lookup)
uses the same 19 transfers for the first offer. It supplies `abcdX` as
the copy receipt for `abcde`. The VFS withholds the result. Calling
read on the resulting description asks for the same five bytes at
offset zero. The [final collection](design/root-block.md#tk-ext4-file-series-001)
starts the new load and the reader continues on the port returned
after submission 19.

| Submissions | Ticket | Sectors | Expected result |
| --- | ---: | --- | --- |
| 20–21 | 23 | 2054–2055 | A fresh allocation check for block 30 |
| 22–23 | 24 | 2108–2109 | No piece after the first sector, then all five bytes |

The [caller](tools/device-tree/test_ext4_queue_file.py) checks both
frames of each block. It uses the new collection's reply to advance the
second call and supplies the matching receipt only to that call. The
expected result is five, an idle port and EOF with no further request.
The immutable model still depends on a serialized owner and stable
backing. It uses synthetic receipts throughout.

With the compiler at `c1f8e9840324`, the retry passed both interpreter
checks. The run exited with code 241 before a confirmed `-O0` build.
The following two cases did not start. A separate `--retry` measurement
verified the emitted LLVM text and its manifest. With [projected
tags](#using-the-tag-of-a-projected-union) the same test again ended
with 241 between the file result and the first confirmed build. The
exits remain unexplained.

The retry now uses one ordered fold per block as in the child
directory walk. The map fold saves the request immediately before
the second report. The data fold saves both the request and the
piece at that point. The expected values are the original bitmap
selection, the original data selection and no piece. The folds use
the same returned port and the call and loader from the failed copy.
Both interpreter modes passed this 23-submission pathname comparison.
It still exited with 241 before a confirmed `-O0` build.

The [ten-module comparison](tools/device-tree/test_ext4_queue_file.py)
starts at the independently checked delegation of `bin//shell`
for description 5. It reconstructs the inherited table without
the namespace or x86-64 open flags. With the same partial reports
on both calls, this case passed both interpreter checks and the
`-O0` build and artifact checks. It stopped with code 241 before
confirming an application result. The [mocked runner](tools/device-tree/test_hosted_comparison.py)
checks for a failed application and for progress reporting both
passed. The available record does not confirm an application launch.

The current ten-module case uses the same complete-block reports
as the earlier delegated read through submission 19 and checks
the versioned piece before the first offer. It keeps both partial
reports and all four frames on the retry. The full pathname test
still uses partial reports on both calls.
The delegated case again passed both interpreter checks and the
`-O0` build and artifact checks, then stopped with 241. At that
point neither 23-submission case had a confirmed compiled result.

The [root file control](tools/device-tree/test_ext4_queue_file.py)
uses the namespace to resolve `/disk/shell`. It starts the same
retry after submission 14. The shorter path leaves ticket 20
for the allocation check and 21 for the file data. The retry
keeps both partial reports and checks all four frames. The first
run confirmed the directory interpreter result. Its session ended
without a report for the file interpreter or either compiler profile.

With the [revised sector selection](#selecting-bytes-from-a-sector),
the delegated 23-submission retry passed both interpreter checks and
the hosted x86-64 build, artifact and result checks at `-O0` and
`-O2`. The full pathname retry passed both interpreter checks and
again ended with 241 before a confirmed `-O0` build. The group stopped
there. The 18-submission root retry passed all eight checks separately
in 140 seconds. Both completed cases therefore rechecked allocation,
read the data again and returned five followed by EOF. The wrapper
kept the 512 MiB limit, no swap and 60 seconds per invocation.
The results do not explain the earlier exits.

After [reducing the inline size of checked expressions](#storing-custom-generator-metadata-with-its-traversal),
the full `Ext4QueuePath.test_child_retry` passed all eight checks
in 174 seconds with the same limits. The directory and file interpreters
agreed with the expected values. Both hosted x86-64 profiles (`-O0`
and `-O2`) built, passed the artifact checks and returned the expected
values. The test kept the full pathname, both partial reports per
block and the original source and dependency digest. It confirmed the
second offer after four fresh submissions, the five-byte result and
EOF. The earlier exits remain unexplained.

Adding [arithmetic seeks](step-4-source-descriptors.md#seeking-in-a-file-supplied-on-demand)
changed one of the twelve dependencies, `vfs immutable-file`.
The [source comparison](tools/device-tree/README.md#compare-the-child-read-inputs)
then reported the following SHA-256 values for the callers and their
ordered dependencies. The earlier compiler measurements belong to
the earlier inputs.

| Caller | Input SHA-256 with range seeks |
| --- | --- |
| Publication | `1ec12c32ca6a1c572ac12928c751ab1477d11af15bfdd86baa5a473652952a9e` |
| Retry | `9ab344506e48322fe786fc1edd9ef78af8af8e979fb72c8817f0498a6109ef03` |

The 23-submission retry passed all eight checks with this new input
in 178 seconds under the same limits. The publication row records
source identity only for this revision.

The [logical data map](#deriving-logical-data-ranges) and [sparse
seek operation](step-4-source-descriptors.md#searching-for-data-and-holes)
changed four modules in these same comparisons. The fixed callers
still select only reads. Their updated source identities include
the ext4 owner, extent decoder, file owner and x86-64 adapter.

| Caller | Input SHA-256 with sparse searches |
| --- | --- |
| Publication | `d77b61d4da642b9b6e4fff5d1b06bab313d3bd45f177348d2cdccb8ee38aed0e` |
| Retry | `5dc428c814444ce75a96a9d66b0da17a45d1729eec7eec85da330076886b7f57` |

The full 23-submission retry passed both interpreter checks and
both builds, artifact checks and results in 185 seconds with these
dependencies and the same resource limits. Only source identity
was checked for the separate publication caller at this revision.

The [inode attributes](#observing-an-open-inode) and [descriptor
binding](step-4-source-descriptors.md#observing-regular-file-attributes-through-an-alias)
changed two of the twelve dependencies. The [source comparison](tools/device-tree/README.md#compare-the-child-read-inputs)
now gives the following identities. Earlier compiler measurements
remain attached to their own inputs.

| Caller | Input SHA-256 with file attributes |
| --- | --- |
| Publication | `9d833d7129e780a0419fb38fdca816b879061e74d8d2c9ef4e14b9e04f4bfffc` |
| Retry | `386ce9cee5302c7fc7745d558ff7ec694edb7c634e8534ff503036077da20eef` |

The 23-submission retry passed both interpreter checks and the builds,
artifact checks and results at both optimization levels. The separate
publication caller was compared by source only. The new
[stat comparison](#from-a-pathname-to-a-stat-record) adds a thirteenth
module for that case alone.

The [retained stat search](#looking-up-a-stat-request-without-opening-the-file)
and [file observation](#completing-a-stat-search) changed the directory
decoder, ext4 owner and file owner. The [input comparison](tools/device-tree/README.md#compare-the-child-read-inputs)
still covers the twelve modules of each child read caller.

| Caller | Input SHA-256 with pathname attributes |
| --- | --- |
| Publication | `49677915ad19974bd0ecfdede0bb0abb17e536f70d7bb5c0e5076855d541db4d` |
| Retry | `86bf819ca4f9dbc9d1c161a96efc29884abd45ea922f31c8c8df049f4846da97` |

With these inputs the 23-submission retry passed in both interpreter
modes, with successful builds, artifact checks and results at both
optimization levels. The two stat callers and this retry took 364
seconds together under the same 512 MiB limit. The separate
publication caller was compared by source only.

The [directory observation](#observing-a-directory-member) changes the
ext4 and file owners. The same source comparison gives the following
identities for the two child reads.

| Caller | Input SHA-256 with directory attributes |
| --- | --- |
| Publication | `fecda0f5b01accddd76eb22a58172915a35c0835a81dfddad52996a7d371c9ef` |
| Retry | `9c15ab9b41c552517d3b61a83127cad7d9dc65bbd3179d872e14d1429b4ad208` |

The 23-submission retry passed both interpreter checks and both
hosted builds, artifact checks and results. The three stat cases
and this retry ran together in 437 seconds under the 512 MiB limit.
Only the source identity of the separate publication caller was
checked with these dependencies.

The [root observation](#observing-the-mounted-root) changes the two
owners used by these read comparisons. The same source comparison
identifies each caller and its twelve modules.

| Caller | Input SHA-256 with mounted root attributes |
| --- | --- |
| Publication | `4a40fa284e00fa5569b9bdffba048cb848225ef12652fff0ad855ec4c9c636ba` |
| Retry | `b6bc7b0d885523f19a04249a0d311484cf26def72049058662d53a1c7195e67a` |

The 23-submission retry passed both interpreter checks and both
hosted builds, artifact checks and result comparisons. The three
stat controls covering the mount, a directory and an open file ran
with the retry in 409 seconds under the 512 MiB limit. Only source
identity was compared for the separate publication caller.

The [open directory observation](#observing-an-open-directory)
changes the filesystem and mount modules in both callers. The
[source comparison](tools/device-tree/README.md#compare-the-child-read-inputs)
includes each caller's twelve modules.

| Caller | Input SHA-256 with open directory attributes |
| --- | --- |
| Publication | `f251f97086dce9528d3ff42f9edb2e08697dd51614b632f39291a5dd55d47616` |
| Retry | `e6dc01cb8fb6ef1832920dd0421baf8fc1bd8be7f98acf48ffaa5a26dc841c1c` |

The 23-submission retry and the mount and regular file stat cases
passed both interpreter modes, the two hosted builds, artifact checks
and result comparisons in 333 seconds under the 512 MiB limit.
Only the input digest was checked for the separate publication caller.

The [short link observation](#observing-a-short-link) changes the two
owners used by the same twelve-module comparisons. The following
[source identities](tools/device-tree/README.md#compare-the-child-read-inputs)
distinguish their inputs from earlier timed runs.

| Caller | Input SHA-256 with short link attributes |
| --- | --- |
| Publication | `aea39b39a136bb9228d7de70466bc94b0c90a26db6b8d11afcc98cd0d321b79b` |
| Retry | `428a9d68f4cb3479df30b62c32297fddd17b5d0e88b9b12dd22e810656e275e8` |

Only the two source identities were checked at this revision.

The [relative stat walk](#following-a-relative-link-during-stat) changes
the shared filesystem module. The [source comparison](tools/device-tree/README.md#compare-the-child-read-inputs)
distinguishes these two callers from earlier runs.

| Caller | Input SHA-256 with relative stat traversal |
| --- | --- |
| Publication | `8be23e05866b3762c760cda28806f2fd7d4fd479fdae10324b334751fc7f15cd` |
| Retry | `b853071e1b52428de4b0bdf739bcce2de1ed5630d6d1610f4558aaa04c0b8614` |

Only source identities were checked for these two read callers.

The [namespace restart](#returning-to-the-namespace-during-stat)
changes the VFS dependency. Only input identities were checked here.

| Caller | Input SHA-256 with the stat namespace restart |
| --- | --- |
| Publication | `04b4594ac1fd65d415a67d40ea9b04bf93f7f9f79686bbdf7f7ede0faa6ee0c0` |
| Retry | `cf5229a064d99e114304c38b74218efe76f1d2f828878183e484cfff4d9c6074` |

The [ext4 continuation](#returning-an-ext4-stat-link-to-the-namespace)
changes the filesystem dependency. These are source identities only.

| Caller | Input SHA-256 with the ext4 stat restart |
| --- | --- |
| Publication | `97838d257a6dd3d1180c85f409685d5aad4857638c9ed686f99d36cf488b2dfd` |
| Retry | `47d9bd8f67ab8cb2488f97c86bf87072cfa039456b2d9476245008785b3434d8` |

The [mounted file search](step-4-runtime-environments.md#continuing-a-program-search-at-a-mount)
changes the namespace dependency. Only source identities were checked.

| Caller | Input SHA-256 with the mounted file search |
| --- | --- |
| Publication | `186b3486bfc09538e085c6963a69ae80d02da78c0954141a82e804b5b552258f` |
| Retry | `8414529b7ce2b732e29625ca3e29c566b5631eca514a1339b245e1a3f4bca1a9` |

The [mounted member selection](step-4-runtime-environments.md#selecting-the-mounted-member)
changes the namespace and immutable file modules. These are source
identities only.

| Caller | Input SHA-256 with mounted member selection |
| --- | --- |
| Publication | `1302302b120ccfb466cbbab2584b065fe3434d340a8f13d8e1fe025df5d7ff82` |
| Retry | `f6941efbcd3f37ca170f20d14bcfad895b3d610ec47eb187ea5197fd2bc3cb09` |

The [private mounted program](step-4-runtime-environments.md#acquiring-the-mounted-program)
changes the immutable file module. Only the source identities were checked.

| Caller | Input SHA-256 with private mounted acquisition |
| --- | --- |
| Publication | `def0855181d15c80c4459059c8514f2c27253866cbb61da48db284c8257ce343` |
| Retry | `23fe9cc4d8c45a7e56b9c6f17ccead3e9b6ca0e973e7d872e76caf6bea213ad5` |

The [private windows](step-4-runtime-environments.md#reading-a-private-mounted-window)
change the immutable file module. Only the source identities were checked.

| Caller | Input SHA-256 with private mounted windows |
| --- | --- |
| Publication | `b21024608f170e77cc7762bf09fc1ee50c836729dde4cf0daa2f98ab8e3c3f13` |
| Retry | `54f7484a8efc83ba28578b427de0048ee42dfd846a084d31418a2a4f4af724e2` |

The [private program reader](#reading-a-private-program-from-the-completed-search)
changes the ext4 dependency. Only the source identities were checked.

| Caller | Input SHA-256 with private ext4 reads |
| --- | --- |
| Publication | `8f989708ec6ea57c5889cb3fcced48d575e1b68f03a98b6db3a16d15413ab1b7` |
| Retry | `796bbe8ac8fe23e70abcc648c3ffef2c4ecf03dca3371b4f94b67238bce2aa05` |

The [second private reference](step-4-elf-interpreter.md#retaining-a-mounted-interpreter)
changes the immutable file module. Only the source identities were checked.

| Caller | Input SHA-256 with interpreter retention |
| --- | --- |
| Publication | `81138070e1eb8fbb34de7282691d8e6620da4754bc39edcca5fac0459b4b105e` |
| Retry | `5a377f878a6dfee075975cc86207b6a5b23ca4a4610a88c53a976bbdd404365c` |

The [interpreter windows](step-4-elf-interpreter.md#reading-the-mounted-interpreter)
change the immutable file module. Only the source identities were checked.

| Caller | Input SHA-256 with interpreter windows |
| --- | --- |
| Publication | `33b88b573aebc6ef89bb02ba84a27c389e46e485226e4b13fb8a89f965fbffa8` |
| Retry | `39273df00ca229f284095af42056d63a631a371cb13c2883ee3698145a853b68` |

The [shared reader](step-4-elf-interpreter.md#choosing-the-private-reader)
and interpreter metadata reply change the immutable file module.
Only the [source identities](tools/device-tree/ext4_queue_inputs.py)
were checked for these two callers.

| Caller | Input SHA-256 with private reader selection |
| --- | --- |
| Publication | `54ba5288a0b6bf0984a68362caf7218a32118a52fc46660edba329265cc44711` |
| Retry | `936d66c43dbdd5cbf63bd499f526272fe5fce0ac6389685578fbb0dc109b7779` |

The [program search](step-4-runtime-environments.md#returning-an-ext4-search-error)
and [link continuations](step-4-elf-interpreter.md#following-an-interpreter-link-on-ext4)
change the namespace and ext4 dependencies. The [source comparison](tools/device-tree/ext4_queue_inputs.py)
gave these new identities. The earlier resource measurements refer
to different inputs. No resource measurement was repeated.

| Caller | Input SHA-256 with program search and link continuations |
| --- | --- |
| Publication | `b9b0fb37ebb68152c2c984f9c864f029bf7b91bd6baa719c492b36ce7159fb35` |
| Retry | `1f151e988fb55a44ddc2564cd9b01e2846175584bd8ddb92da39a3c337285710` |

Keeping the [reader's selection](step-4-elf-interpreter.md#keeping-the-mount-selection-with-a-private-reader)
and [acquiring storage](#acquiring-storage-from-the-program-search)
changes the immutable file and ext4 dependencies. These are
[source identities](tools/device-tree/ext4_queue_inputs.py) only.
The earlier resource measurements still refer to the earlier inputs.

| Caller | Input SHA-256 with private storage acquisition |
| --- | --- |
| Publication | `a34b32a1d1b0701d098c3faa2880e871f377b36c775d91fa324b1621b8528479` |
| Retry | `1ddaa13ceb7b1ae343e64d34f291ecaf42c7e2819a5c18880b6dd151761d55fd` |

After [checking both histories](#excluding-both-searches-from-storage-grants)
the [source comparison](tools/device-tree/ext4_queue_inputs.py)
identified these inputs. Resource measurements were not repeated.

| Caller | Input SHA-256 with storage history checks |
| --- | --- |
| Publication | `3dd04eeaa873e7b68eb8c5b225bf56e82ea877e3a9e14fe209d594f55b1e8109` |
| Retry | `70b5470d1f0beed10704d8293f27da97fab0811b5c03d24eddc3388244ba6500` |

After [adding the attachment](#attaching-a-second-search-to-existing-storage)
the [source comparison](tools/device-tree/ext4_queue_inputs.py)
identified these inputs. The earlier measurements cover their recorded
revisions only.

| Caller | Input SHA-256 with interpreter storage attachment |
| --- | --- |
| Publication | `87dc00ab6832eaa0e68440da28b20ad187796934222365a2f75866da6e2e07a4` |
| Retry | `5527138b560155ea2ab8b5b60a95044b40c711ad50755e8f82dbf0299f20c999` |

After [checking both file versions](#checking-idle-storage-against-both-file-versions),
the source comparison identified the following caller and module
sets. This only checks source identity. The earlier measurements
remain specific to their recorded revisions.

| Caller | Input SHA-256 with idle view checks |
| --- | --- |
| Publication | `2f2115af2f25416b7dffa471b5e81a5f2f26175ff4ee0bc6b0598378bce3f929` |
| Retry | `3b9fa81ba637e16a184cd811244f64325ad2d3a0c42c040714dadb91950a4d84` |

After [retaining the ticket intervals](#keeping-the-original-ticket-intervals),
the [source comparison](tools/device-tree/ext4_queue_inputs.py)
identified these inputs without building or running either caller.

| Caller | Input SHA-256 with the grant history |
| --- | --- |
| Publication | `3050448b0a69c8d4e16e2bc6dff211afc7e9a5460f07179d112b444414257f06` |
| Retry | `675f2a90d53f20bdec63d565fb97775b4a388395745b8f8f380f8bb90055e675` |

After [grant renewal](#renewing-a-grant-without-a-new-lookup) the
same source comparison produced these identities. The earlier
resource measurements remain specific to their recorded inputs.

| Caller | Input SHA-256 with grant renewal |
| --- | --- |
| Publication | `6ba0dfb57eabbfcff7b4f1b38b94d9bb64c57d558e33072d99ca668ae884f0d9` |
| Retry | `4f33159a94d7f1f6bff1844481940820988c38259822d4b6a9fb974db3e0eeff` |

After [grouped deliveries](#applying-completed-block-deliveries) the
ext4 module digest changed. The source comparison now gives the
following identities without running the child callers.

| Caller | Input SHA-256 with grouped deliveries |
| --- | --- |
| Publication | `711dbf185fc8bbbee4313ef97fad634a93045338444fa2532a6f579fc7d71fbb` |
| Retry | `6fe84d5f875c63b52955a402eb01ab1cb67b24adc50eb90d98cf43d681151b95` |

The [reader observation](step-4-elf-interpreter.md#returning-private-keys-and-views-together)
changed the immutable file module. The same source check gave
these identities without building the callers.

| Caller | Input SHA-256 with the reader observation |
| --- | --- |
| Publication | `de577424942ef674eb9ec675a208a10651f21eb5745f1310ab17fb9f1072d50a` |
| Retry | `bcde333ce03d9ce33e31c4f9a40ef68e91b63cf5f0ee24b399e842569840af73` |

#### Limiting lookahead in large modules

The interpreter and compiler share the [lexer](../src/topal-syntax/src/lib.rs)
and [statement parser](../src/topal-syntax/src/parser/statements.rs).
Both could repeatedly scan the rest of a module. In a file without
string literals the lexer searched to the end for a quote at each
potential token. For every ordinary statement the parser looked for
the next `foreach` before checking whether it belonged to a later line.

The lexer now stops at the first character outside the tag alphabet
and checks for an opening quote there. Closing tags still match
exactly. The parser stops at the first layout newline and reuses
the separator position when parsing a traversal. A newline inside
a string stays inside its token. These changes preserve
`TOPAL-SYN-LEX-001`, `TOPAL-SYN-STRING-001`, `TOPAL-SYN-INDENT-001`
and `TOPAL-GENERATOR-FOREACH-RESULT-001`.

The [regression](../src/topal-syntax/src/parser/tests/retains_generic_application_order.rs)
has 1,800 short functions, a multiline tagged string, a comment,
a traversal with a result binding and a final expression. Both
versions produced 57,630 tokens from the same 110,588 bytes.

| One local observation, Rust test optimization level 1 | Lexer | Parser |
| --- | ---: | ---: |
| Before | 93.9 ms | 199.8 ms |
| After | 16.6 ms | 5.6 ms |

These are individual measurements of the two calls. The test checks
structure and diagnostics without a timing threshold. All 15 selected
syntax tests passed under 512 MiB, including string spans, malformed
tags, comments, layout, operators and both forms of result binding.
The hosted interpreter and compiler were rebuilt with the
[documented profile](step-4-device-tree.md#hosted-verification).
At Rust optimization level 1 the [nested paired read](#excluding-both-searches-from-storage-grants)
passed both interpreter modes and the hosted `-O0` checks. The `-O2`
build still exceeded 60 seconds. The run stopped after 212 seconds
before the root control. The parser timings alone cannot predict
the cost of this comparison.

With the same sources and [both hosted tools built at Rust level 2](tools/device-tree/README.md#build-the-tools-for-paired-ext4-reads),
the nested read passed. Its directory and file evaluations each took
about 55 seconds. The `-O0` build took 32 seconds and `-O2` took 56.
Each compiled result took under a tenth of a second. These individual
observations include process startup. A slower host can still exceed
the deadline.

#### Sharing interpreted function declarations

The first hosted comparison with both files on one volume exceeded
60 seconds during directory evaluation. The standalone interpreter
and compiler stages never started. The timeout alone cannot establish
which part of evaluation took the most time.

The [interpreter](../src/topal-language/src/source/session_evaluate_block.rs)
used to copy all function declarations in the selected module for
each user function invocation. A call to a small helper in ext4
copied the declarations of unrelated operations too. The interpreter
now shares an immutable [function table](../src/topal-language/src/source/value.rs)
across calls, namespaces, snapshots and suspended generators. A local
declaration, a named call alias or a binding that shadows a function
detaches the table before changing it. An unrelated value binding
leaves it shared. Published declarations still keep their own
module's private scope. Captured values, call arguments and task
state retain their existing handling.

The [regression](../src/topal-language/src/source/tests/evaluate.rs)
checks sharing through an ordinary call and a named alias. Adding
a Boolean overload or shadowing an inherited function leaves the
original session and root snapshot intact. Seventeen exact tests
passed, including forward references, private helpers, overload
identity, generator resumption and close, task messages, streams
and reversible execution history. They exercise
`TOPAL-FUNCTION-FORWARD-DECLARATION-001`, `TOPAL-FUNCTION-OVERLOAD-001`,
`TOPAL-FUNCTION-NESTED-001` and `TOPAL-FUNCTION-RECURSION-OVERLOAD-IDENTITY-001`.
The shared library test build ran under 1,455 MiB with swap disabled.

#### Sharing checked modular declarations

The [compiler model](../src/topal-language/src/compiler_model/model.rs)
stores a checked type for every tuple and record field. Even a field
in a file view used to reserve room for two arbitrary precision
integer bounds, a sign flag and a name. The [declaration table](../src/topal-language/src/compiler_model/analyzer_install_modular_types.rs)
now allocates these once per modular declaration. The type, its
construction, validation and reduction expressions and the hosted
compiler's operands share that declaration. Equality still compares
the name, signedness and bounds. Rust code constructing
`CompilerType::Modular`, `IntToModular`, `ModularValidate` or
`ModularReduce` now supplies an `Arc<CompilerModularType>`.

| Rust value on the x86-64 build host | Before (`73442ffbcdd3`) | After |
| --- | ---: | ---: |
| `CompilerType` | 96 bytes | 56 bytes |
| `CompilerParameter` | 208 bytes | 168 bytes |
| `CompilerExpression` | 496 bytes | 456 bytes |
| `CompilerExpressionKind` | 256 bytes | 256 bytes |
| `CompilerModularType` | 96 bytes | 96 bytes |

These are `std::mem::size_of` measurements in the same arithmetic
test. They exclude referenced allocations and cannot establish
peak memory or the cause of an interrupted comparison.

Seven [compiler model tests](../src/topal-language/src/compiler_model/tests/models_fundamental_layout_policy_values_as_distinct_nominal_enums.rs)
passed, including a check that two types with the same bounds
keep distinct declarations and reject a mixed sum. They also cover
dynamic validation, lists and early returns. Two [emission tests](../src/topal-compiler/src/codegen/tests/emits_recursive_nominal_values_across_custom_generator_directions.rs)
checked the LLVM arithmetic, validation branches and debug types for
`TOPAL-COMPILER-MODULAR-001` and `TOPAL-COMPILER-MODULAR-CONSTRUCTION-001`.
Three [library tests](../src/topal-compiler/src/codegen/hosted_definitions_tests.rs)
compared emitted text for repeated calls, nested helpers and product
arguments. All five passed. No public Topal ABI or language rule changed.

#### Hosted compiler resources

The initial `bin` case passed both interpreter modes. The unoptimized
Rust build of `topalc` exceeded the 60-second deadline during the
`-O0` build. With Rust optimization level 1, another comparison ended
with code 241 after the file result and before a confirmed build.
That exit does not identify a cause.

The first [pipeline change](../src/topal-compiler/src/pipeline.rs)
handed ownership of the checked program and LLVM text to the
[toolchain](../src/topal-compiler/src/toolchain.rs). At that stage
the program stayed available through foreign symbol verification.
The compiler then retained the source and dependency digests,
language revision and link inputs. It releases the LLVM text after
writing the input file. The [hosted emitter](../src/topal-compiler/src/codegen/generator_new.rs)
also consumes emitted functions as it assembles the module and
writes debug metadata directly into the same string.

Nine focused compiler tests passed. The [artifact check](../src/topal-compiler/src/artifact.rs)
compared the encoded manifests while retaining and after releasing
the program. It checked the application digest and the identities,
order and digests of a source module and synthetic foreign input.
The five-transfer loader control passed again in both interpreter
modes and at both compiler levels. These checks cover
`TOPAL-COMPILER-ARTIFACT-001`. They do not measure peak memory or
establish the cause of the earlier exit.

With that change the caller using the complete loader and search
still timed out during the `-O0` build after passing both interpreters.
The first compiled comparisons used each of the four decoders directly
with the same queue, sectors, byte counts, checksums and expected answers.

The [hosted emitter](../src/topal-compiler/src/codegen/hosted_definitions.rs)
can share a private definition across calls to the same module function.
For example, reads of two different fields have different starting
offsets. The frontend infers different integer bounds and assigns a
fresh name to each computed pair passed to a helper. Neither affects
the emitted operations. The comparison works on temporary copies,
keeping the source spans, types, operands, checks and evaluation order.
The generated name for a pair is compared by source location and
lexical scope. Each call still supplies its own arguments.

The [regressions](../src/topal-compiler/src/codegen/hosted_definitions_tests.rs)
check different offsets, reversed projections, nested scopes and
compound operands under `TOPAL-COMPILER-LIBRARY-SOURCE-001` and
`TOPAL-COMPILER-O0-001`. If a use inside a renamed scope cannot be
compared, the compiler keeps separate definitions. The freestanding
emitter is unchanged.

For the same `test_found` caller and seven modules, the compiler
emitted the following LLVM text at Topal `-O0`. Both measurements
checked the caller, dependency and LLVM digests in the fresh manifest.
The definition count covers `topal.fn.` symbols. Removing the numeric
instance suffix gave 492 names in both measurements.

| Hosted compiler | LLVM bytes | Definitions | ext4 `little` | `root-load-return` | `reader-transfer` |
| --- | ---: | ---: | ---: | ---: | ---: |
| Before (`7fb7d81a39da`) | 99,296,558 | 2,943 | 397 | 4 | 11 |
| After (`e46c7341f6a3`) | 34,630,306 | 521 | 1 | 1 | 1 |

These are sizes of the emitted text. They do not measure peak memory
or the size of the linked executable.

With the complete loader in the caller, all three search cases and
both inode identity cases passed in both interpreter modes and on
hosted x86-64 at `-O0` and `-O2`. Each artifact was checked before
execution. The run kept the original 512 MiB limit, disabled swap
and allowed 60 seconds per invocation. This completes the hosted
comparison through transfer 22. Live device and mount checks remain open.

#### Releasing duplicate checked bodies before emission

The [hosted backend](../src/topal-compiler/src/backend.rs) now takes
ownership of the checked program. It records the source identity,
dependencies, archive and shared object inputs and every foreign
declaration before lowering. The toolchain still verifies the selected
libraries and their symbols before publication.

The [emitter](../src/topal-compiler/src/codegen/hosted_definitions.rs)
first finishes all definition comparisons. It then retains the alias
names and drops the duplicate bodies before building the LLVM text.
Each retained definition stays in its original relative order.
The freestanding emitters keep their original function tables.

Fourteen focused compiler tests passed. Three [comparisons](../src/topal-compiler/src/codegen/hosted_definitions_tests.rs)
checked byte-for-byte LLVM equality with and without early release
for repeated calls, nested helpers and computed products, including
debug information. A separate check retained a foreign declaration
alongside the first definition. The symbol check rejected a name found
only in another library. These checks cover `TOPAL-COMPILER-O0-001`,
`TOPAL-COMPILER-DEBUG-001`, `TOPAL-COMPILER-LIBRARY-SOURCE-001` and
`TOPAL-COMPILER-ARTIFACT-001`. They do not measure peak memory.

#### Sharing checked location metadata

The [compiler model](../src/topal-language/src/compiler_model/model.rs)
used to reserve space in every expression for a checked location,
including in the file comparison, which uses no external locations.
After validation the constructor now owns a shared, immutable record.
The analyzer keeps a reference under the binding name and reuses it
for the ordered write and read. Rust callers constructing these three
expression variants now supply an `Arc<CompilerLocation>`.

On this x86-64 host, Rust's `size_of` for `CompilerExpressionKind`
fell from 504 to 376 bytes and `CompilerExpression` from 744 to 616
bytes. The record itself stayed at 488 bytes. These measurements
exclude the referenced allocations and say nothing about peak use.

The [binding test](../src/topal-language/src/compiler_model/tests/models_fundamental_layout_policy_values_as_distinct_nominal_enums.rs)
checks that all three operations share one allocation. The rejection
cases and a nested list calculation also passed. Fifteen compiler checks
selected by exact name passed, including the [ordered calls](../src/topal-compiler/src/codegen/tests/emits_recursive_nominal_values_across_custom_generator_directions.rs)
and debug information required by
[TOPAL-COMPILER-EXTERNAL-LOCATION-001](../spec/compiler.md#topal-compiler-external-location-001--closed-checked-external-location).
The call-order check reads emitted LLVM text.

#### Storing custom generator metadata with its traversal

The [pathname retry](#retrying-a-child-read-after-a-failed-copy)
uses no custom generator. Every checked expression still reserved
inline space for a custom traversal parameter or a complete close
handler. The [compiler model](../src/topal-language/src/compiler_model/model.rs)
now stores the parameter of `CustomCharacterForeach` and
`CustomValueForeach` in a `Box<CompilerParameter>`. The analyzer
[binds local calls](../src/topal-language/src/compiler_model/analyzer_adapt_structural_equality.rs)
before sharing one `Arc<CompilerGeneratorCloseHandler>` between
`CustomCharacterGenerator` and `CustomCharacterHandledClose`.
Rust clients constructing these four variants directly must supply
the new field types. Other traversal parameters remain unchanged.

| Rust type on the x86-64 build host | Before (`2b54ba5e05a4`) | After |
| --- | ---: | ---: |
| `CompilerExpressionKind` | 376 bytes | 256 bytes |
| `CompilerExpression` | 616 bytes | 496 bytes |
| `CompilerParameter` | 208 bytes | 208 bytes |
| `CompilerGeneratorCloseHandler` | 224 bytes | 224 bytes |

These are `std::mem::size_of` observations in the compiler model test.
They exclude referenced allocations. Each checked custom traversal
now owns a separate parameter allocation. The numbers do not measure
process memory or a generated program's layout.

Nine model checks and eight compiler checks passed. The [close
tests](../src/topal-language/src/compiler_model/tests/models_custom_generator_local_character_alias.rs)
require the same handler allocation at construction and abandonment,
including the resolved local cleanup symbol. Two instances have
distinct cleanup symbols. Both branches of each handler select that
instance's cleanup. The [emission checks](../src/topal-compiler/src/codegen/tests/emits_recursive_nominal_values_across_custom_generator_directions.rs)
cover the selected close action, nominal values and lexical debug
bindings under `TOPAL-COMPILER-GENERATOR-CLOSE-HANDLER-001`,
`TOPAL-COMPILER-GENERATOR-LOCAL-CLOSE-001` and
`TOPAL-COMPILER-GENERATOR-LOCAL-BINDING-001`.
The [source comparison](tools/device-tree/README.md#compare-the-child-read-inputs)
matched the two recorded caller and dependency digests.

#### Passing an unchanged union between functions

The [hosted emitter](../src/topal-compiler/src/codegen/generator_new.rs)
keeps the original LLVM operand when it extracts a plain union or
variant from a parameter, call or nested field. Passing or returning
that same immutable value can use the operand directly. This preserves
the tag and all initialized payload slots, including inactive slots.
The compiler still emits the projections used by decisions and debug
information. A join of distinct branches must produce its own value.
It can now [select a whole operand](#joining-whole-hosted-unions)
when every branch supplies one. The freestanding path and sums with
function environments keep their previous lowering.

The [two new tests](../src/topal-compiler/src/codegen/hosted_definitions_tests.rs)
check the operand of the call and both returns, then a different
function whose choice needs a tag and payload from two predecessors.
They compare the LLVM text with and without early release. Both passed
alongside seven checks covering nested calls, private definitions,
products, nominal debug information, function environments and folds.
These checks cover [TOPAL-COMPILER-SUM-001](../spec/compiler.md#topal-compiler-sum-001--sealed-nominal-sum-lowering)
and [TOPAL-COMPILER-O0-001](../spec/compiler.md#topal-compiler-o0-001--unoptimized-semantic-reference).

For the [combined read](tools/device-tree/test_ext4_queue_file.py)
with the file loader, a separate measurement staged the same twelve
modules and requested hosted `-O0` LLVM text. Both manifests matched
the application, dependencies, target, profile and output digest.
Both modules contained 1,073 definitions beginning with
`define internal fastcc`. With the compiler at `1ced1d4` the text
occupied 88,730,747 bytes. Forwarding unchanged sums reduced that
to 58,395,285 bytes. This measures the text before LLVM assembly.
It does not measure process memory or executable size.

#### Keeping only the field reads a hosted caller uses

The first [child directory comparison](#reading-through-a-child-directory-on-one-queue)
passed both interpreter modes. The run ended with code 241 before a
confirmed `-O0` build. The exit code does not establish a cause.
In a [separate measurement](tools/device-tree/README.md#measure-the-child-read-llvm-text)
with the same twelve modules, field extractions accounted for over
a third of the LLVM text. Passing a whole union on to the next
function can leave many of its individual fields unused.

The [hosted emitter](../src/topal-compiler/src/codegen/ll_value.rs)
records which instructions extract tuple fields, record fields,
record order or sum payloads. The [later change](#using-the-tag-of-a-projected-union)
also tracks tags of projected unions. It retains all other lines,
including calls, checks, joins and debug information. It first finds
all values referenced by those lines, including loop inputs defined
later. A reverse pass then keeps every field needed by another field.
A nested extraction always follows its parent. The full aggregate
layout, source evaluation and freestanding output stay unchanged.

| Hosted compiler | LLVM bytes | Private fastcc definitions | Field extractions | Bytes in those lines |
| --- | ---: | ---: | ---: | ---: |
| Before (`78db87619512`) | 63,522,406 | 1,102 | 139,473 | 23,913,376 |
| After (`5baeb35ab62b`) | 55,381,259 | 1,102 | 76,175 | 15,772,229 |

Both measurements used the caller and modules at `881d0b5` and
verified the source, dependencies, target, profile
and output digest. They count lines containing ` = extractvalue `
in hosted `-O0` text. They do not measure memory or execution time.
All fourteen selected compiler tests passed. The [focused checks](../src/topal-compiler/src/codegen/hosted_definitions_tests.rs)
cover a debug-only nested field, a loop using `%v10` with unused
`%v1`, a call with no users and a whole union returned unchanged.
These exercise [TOPAL-COMPILER-DEBUG-001](../spec/compiler.md#topal-compiler-debug-001--gdb-observable-unoptimized-code),
[TOPAL-COMPILER-O0-001](../spec/compiler.md#topal-compiler-o0-001--unoptimized-semantic-reference)
and [TOPAL-COMPILER-SUM-001](../spec/compiler.md#topal-compiler-sum-001--sealed-nominal-sum-lowering).

#### Joining whole hosted unions

The [child publication comparison](tools/device-tree/README.md#measure-the-child-read-llvm-text)
threads a large immutable file state through decisions. The hosted
[compiler](../src/topal-compiler/src/codegen/generator_emit_decision_phi.rs)
can use one LLVM `phi` for the whole union when the result has nested
payloads and each branch supplies the exact aggregate. A branch can
return a parameter, a call result or a previous join. A payload-free
constructor can supply its declaration tag and zero-filled slots if
they match the compiler's ordinary inactive values. A record's field
order prevents that shortcut.

The [regressions](../src/topal-compiler/src/codegen/hosted_definitions_tests.rs)
check the two edges, zero and nonzero tags, one call, the returned
operand and the parameter's debug store. At that stage constructing
a selected payload still used field joins. A [later change](#constructing-a-nested-union-inside-a-branch)
handles nested union construction. A tuple containing a union keeps
field joins so that no field extraction separates sibling `phi`
instructions. The freestanding path and function environments keep
their previous lowering. Ten selected compiler tests passed,
including the DWARF, capture and list fold checks. The layout follows
[TOPAL-COMPILER-SUM-001](../spec/compiler.md#topal-compiler-sum-001--sealed-nominal-sum-lowering).

| Hosted compiler | LLVM bytes | `phi` | `insertvalue` | `extractvalue` |
| --- | ---: | ---: | ---: | ---: |
| Field joins (`bff3a4543cdf`) | 66,899,255 | 47,455 | 72,492 | 90,614 |
| Whole unions where available | 47,966,725 | 13,727 | 28,389 | 52,435 |

Both measurements used `--publication` at `5734202d6441` and emitted
1,156 private `fastcc` definitions at Topal `-O0`. The caller and twelve
module digests gave the same input SHA-256 in both comparisons,
`3ce3e27737e204a209ee589fa70e990d6d25458d12504bd7fb821dcbc339ae8a`.
The 28.3% reduction concerns LLVM text only. It does not measure
peak memory or establish the cause of the earlier exits.

#### Using the tag of a projected union

The [retry](#retrying-a-child-read-after-a-failed-copy) forwards
unions nested in file and directory state. Even when the caller
passed the whole state unchanged, the emitter used to retain a read
of each nested tag. That also kept every field needed to reach it.
The [hosted emitter](../src/topal-compiler/src/codegen/generator_new.rs)
now tracks the tag of a projected union like any other field. It
still emits the tag when a decision, comparison or debug record needs
it. Direct parameter and call handling stays the same.

The [test](../src/topal-compiler/src/codegen/hosted_definitions_tests.rs)
compares three uses of a message in an envelope. Forwarding the
envelope needs no payload extraction. Returning the message retains
its debug store. Comparing it with `Stop` requires its tag. The first
assertion counted the returned join's own tag as a use of the incoming
field. The corrected assertion follows that exact field. All eleven
selected compiler tests passed.

| Hosted compiler | LLVM bytes | `extractvalue` | Bytes in those lines |
| --- | ---: | ---: | ---: |
| Before (`c1f8e9840324`) | 48,283,975 | 52,831 | 17,165,569 |
| Tracking projected tags | 36,151,203 | 26,422 | 5,032,797 |

Both [measurements](tools/device-tree/README.md#measure-the-child-read-llvm-text)
used `--retry` at `65e0cb95caab` with input SHA-256
`9c7c2bbb5a4ed2ea228e51b9c4b8547faa43b5db846cb98124921dd8f7192e54`.
Both verified 1,156 private `fastcc` definitions, 13,709 joins and
28,730 field insertions. These counts describe the hosted `-O0` text.
With the compiler at `c7bb71c7a02c`, the 19-submission child read,
two successive reads and positional read passed both interpreter
modes and the hosted x86-64 artifact and result checks at both
levels in 436 seconds. The tests kept the 512 MiB wrapper, no swap
and 60 seconds per invocation.

#### Selecting bytes from a sector

After checking the reported length and status, [the block reader](kernel/transport/virtio-block.t)
uses `select-index (0 .. size)` to exclude the status byte. For one
512-byte sector the [hosted loop](../src/topal-compiler/src/runtime/list_int_range_selection.ll)
visits 513 entries. Previously it asked the allocator for 512 nonzero
positions and 512 result nodes. The revised loop makes eight allocation
calls for this selection. These are counts from the code for this input.
They do not measure peak memory or include construction of the reply.

Under `TOPAL-COMP-RANGE-SELECTION-001` and
[`TOPAL-COMPILER-RANGE-SELECTION-001`](../spec/compiler.md#topal-compiler-range-selection-001--private-range-selection),
the source remains immutable. The loop compares each positive position
below 2³² using one local Int with a single limb. Only the read-only
[membership check](../src/topal-compiler/src/runtime/value_core.ll)
sees it. Zero and wider positions keep the exact general conversion.
Value selection always compares the original entry.

The loop acquires space for 64 two-pointer nodes at the first match
and again on the first match after each full block. A skipped entry
consumes no space. The loop writes the original value and a null next
pointer before linking each fresh node. Neither the position scratch
space nor an unused slot is reachable from the returned list.

Both [compiler tests](../src/topal-compiler/src/codegen/tests/emits_target_platform_runtime_and_debug_metadata.rs)
passed, including omission of the fragment for basic list operations.
The [sector comparison](tools/device-tree/README.md#check-range-selection-on-a-sector)
passed the file and directory interpreters and both hosted x86-64
artifact and result checks at `-O0` and `-O2`. It covers a 101-bit
endpoint and entry. The wider position branch was reviewed in the
emitted loop without constructing a list of over 2³² entries.

#### Initializing inactive union fields

The [block port](kernel/transport/virtio-block.t) holds a cursor while
idle and an order with progress while busy. Constructing one alternative
used to build all the fields of the other one, including nested tuples
and unions. [`TOPAL-COMPILER-SUM-001`](../spec/compiler.md#topal-compiler-sum-001--sealed-nominal-sum-lowering)
requires the exact tag and active payload. `TOPAL-COMP-SUM-001` also
requires every machine slot to be initialized.

The [hosted emitter](../src/topal-compiler/src/codegen/generator_new.rs)
can start a constructor with a typed zero when at least one inactive
slot is a tuple or union and every inactive slot has exactly that
neutral representation. It writes the actual tag, then the active
payload if present. All alternatives count toward the tag. Only those
with payloads count toward the field index. An inactive record may
need a nonzero field selector, so the emitter keeps the existing
construction in that case. The same applies to dynamic tags, function
environments and freestanding lowering.

Eleven exact compiler tests passed. The [constructor checks](../src/topal-compiler/src/codegen/hosted_definitions_tests.rs)
include tag 3 with payload slot 2, a payload-free tag, an active pair
and an inactive record with two order selectors. Three [reader cases](tools/device-tree/test_virtio_reader.py)
passed both interpreters and hosted x86-64 at `-O0` and `-O2`. They
check a complete two-sector read, failed status, wrong length, late
completion and cancellation. The port retains the drain obligation.

Both [measurements](tools/device-tree/README.md#measure-the-child-read-llvm-text)
used the full 23-submission retry with input SHA-256
`22a5be9454acd803bad8e1250a1a9e4b73192e7bbc9533f649c7a1750cc9fa06`.

| Hosted compiler | LLVM bytes | Field insertions | Field extractions |
| --- | ---: | ---: | ---: |
| Before (`34d8c02c7fd8`) | 36,444,781 | 28,770 | 26,443 |
| With typed zeros | 35,816,268 | 26,520 | 26,443 |

Both modules had 1,160 private `fastcc` definitions and 13,747 joins.
The top-level caller used 1,194,795 bytes with 245 private calls,
140 joins and 1,205 insertions in both. The 1,972 integer definitions
had 187 distinct initializers and used 230,393 bytes. These counts
refer to the emitted text only. In the separate application comparison
the full pathname retry passed both interpreter checks. It again ended
with code 241 before a confirmed `-O0` build. A [later run](#retrying-a-child-read-after-a-failed-copy)
confirmed both compiled results.

## Reading a short symbolic link

[TK-DEC-498 to 500](design/root-block.md#tk-ext4-link-001) connect
an inode-resident target to the [delegated VFS read](design/proc-directory.md#tk-vfs-link-reply-001).
The [inode cases](tools/device-tree/test_ext4_link.py) use 256-byte
records. The text starts at byte 40. A length of 59 leaves byte 99
for the zero. A length of 60 would reach the generation field. The
reader checks the first zero at exactly the declared length. It
preserves nonzero bytes such as 255 and ignores the padding after
the terminator. It never follows the target.

Both halves of the sector count and external attribute block must
be zero in this profile. The storage comparison checks that all four
changed inodes and the control still have the same valid metadata
before comparing their text results. Only the control supplies text.
Other storage representations remain unavailable. For the Linux
classification and the narrower Topal profile, see
[LK-CORE-EXT4-013](knowledge/common/kernel-design.md#lk-core-ext4-013--short-symbolic-links).

The [path check](tools/device-tree/test_ext4_search.py) keeps the
selected suffix separately from the inode. The two names `alt` and
`shell` both select inode 13. The short name alone cannot identify
the selection under `bin`. Descent retains `bin/` and the final lookup
appends `shell`. The caller cannot supply a different prefix.

The [owner examples](tools/device-tree/test_ext4_readlink.py) supply
an explicit grant for mount 7, a suffix and nine version fields.
These are the device, media generation, partition start and span,
inode, inode generation, size, permission bits and link count. The
reply must match both the grant and the delegated request. An
unavailable source cannot answer a request. The final link consumes
no allowance for following intermediate links. The owner returns
the entire text even when the caller supplied a smaller buffer.

In the combined comparison, `/disk/bin/shell` selects mount 7 and
the exact suffix `bin/shell`. The [x86-64 argument decoder](kernel/arch/x86_64/vfs/descriptor-arguments.t)
reads the low word of 4294967302 as capacity six. The [namespace](kernel/vfs/namespace.t)
selects `../lib` from `../lib/tool` after the owner reply. With a
matching access decision and an exact receipt the result is 6.
The directory hint described a regular file. Only the verified
inode established the link type.

The first application combined two bindings named `prefix`. The
interpreter rejected the duplicate before a result. The revised
fixture keeps the bitmap prefix and names the six expected bytes
`clipped`. Its source and expected answers use only invented values.

The [reply checks](tools/device-tree/README.md#check-a-short-symbolic-link)
varied each of the nine version fields separately. No altered grant
produced a reply. The matching control did. An early zero in an
otherwise checksummed link left the selected path visible but supplied
no link view or reply. The delivery comparison withheld the count
for an incorrect six-byte receipt and for contradictory success and
fault reports. A confirmed copy fault with no receipt produced -14.
Denied access or permission for only the last component yielded no
payload.

Five inode link cases, two path checks, four reply checks and two
VFS transfers passed in stages under 512 MiB with swap disabled.
The [comparisons](tools/device-tree/README.md#check-a-short-symbolic-link)
checked both interpreter entry points and the hosted x86-64 artifacts
and results at `-O0` and `-O2`. The existing checksum and inode type
cases also passed with the shared table fixture.

The high-risk self-review followed the selected component sequence,
both halves of the block fields, the full target and the truncated
receipt through their respective owners. These checks assume an
authorized owner and stable media. They cannot establish live access
rights, actual user copies or a mounted root. Block-backed links,
external attribute blocks, encrypted text and following a link during
lookup remain open. No guest or paused diagnostic was used.

### Directory and file regression checks

The [ordinary child walk](tools/device-tree/test_ext4_walk.py)
still reached the second inode request. Its ancestor overlap case
then stopped with code 241 after both interpreter results and before
a confirmed first build. An experimental representation that stored
the file cursor once had the same outcome. The cause remains unknown.
The experiment was discarded. The public file read alternatives,
checked inputs and expected answers are unchanged.

The original fixture computed two unused values. It planned the
first root block separately before asking the walk to plan and check
that block. It also selected `shell` at the root before descending
through `bin` to select `shell` in the child. The shared fixture now
separates [block planning](tools/device-tree/test_ext4_blocks.py)
from supplying a checked root. The [listing](tools/device-tree/test_ext4_lookup.py)
supplies the same directory data and all original tickets. A caller
that selects a root file still asks for that name. The child case
selects only the two components of its own path.

The three file maps passed under the same time and memory limits.
The first initialized run starts at 30. A later run at 25 overlaps
the root. A run at 27 overlaps the containing directory. Both blocked
the file read. The disjoint control at 26 permitted the next bitmap
request at byte 3072. No filesystem image was involved.

The standalone block bitmap, ordinary root lookup, path aliases,
partial file read, VFS delivery and ordinary child walk also passed
with the revised fixture. After the partial read returned `bcde`,
an unsolicited second reply produced no bytes. The VFS case still
confirmed the five-byte file `abcde` from its exact receipt.
Counting each case once across the staged comparisons gives 13
link and path checks and ten regressions. All used the original
512 MiB budget with swap disabled.

## Opening an ext4 member

[TK-DEC-501](design/root-block.md#tk-ext4-open-001) connects the
[delegation](design/source-boot-open.md#tk-vfs-open-delegation-001)
to a [range description](design/immutable-file-description.md#tk-vfs-range-descriptor-001).
The [regular case](tools/device-tree/test_ext4_open.py) starts with
an empty descriptor table. Opening `/disk/shell` proposes description
1 for descriptor 0. Mount 7 receives the suffix `shell`. The two
names `shell` and `alt` identify the same inode. A decision and
request for `alt` cannot open the selection of `shell`. A changed
generation also leaves the backing unavailable.

In the matched case, description 1 supplied reference (1, 1) and the
table returned descriptor 0. The range owner offered `abcde` from
the first five bytes of block 30. A proposed description of 2 supplied
no receipt for this selection. Completing the original proposal with
that report left slot 0 empty and produced no return value.

The direct comparisons varied every field of the delegation and
included invalid proposals with matching grants. A directory request
for this regular member gave -20. A final no-follow request succeeded
with zero remaining expansions. Missing grants or requests withheld
the backing. These checks use a synthetic permission decision from
the owner. They cannot establish that a live task has that permission.

The hosted compiler rejected comparison of the full optional
delegation. The interpreter also rejected a helper parameter grouping
a named union in a single tuple classifier. The reader now unpacks
both names explicitly, compares each with the actual member path and
checks the six scalar fields together. The compiler rejected the
test's direct projection of `selected` on a call. The test now names
the outcome before checking its error. The slot test checks successful
selection through the table. All three regular cases passed both
interpreter modes and both compiler levels at this stage.

### Following the final name

The [link cases](tools/device-tree/test_ext4_follow.py) use invented
directory blocks and inode slots. For a link named `sh` pointing
to `sh`, allow one expansion. The first lookup holds tickets 11
through 17. The returned search needs fresh bitmap and directory
receipts. The same inode can be selected again with ticket 20.
Ticket 17 is no longer available. The next open has zero traversals
left and returns a link error (-40) without another search.

The combined open and the self-link case each ended with code 241
after both interpreter results and before a confirmed first compiler
build. The cause remains unknown. The reader now stores the selected
directory, length and tickets with the new request. Only the call to
resume the search maps the block. The self-link case still ended
with code 241 at the same stage after that change alone.

When only the completed page is needed, the fixture now folds the
bitmap and directory replies through one receiver. Both tickets,
positions, full byte lists and checksums remain distinct. The self-link
case then passed both interpreters and the two compiler profiles.

The [combined open](tools/device-tree/README.md#check-a-delegated-ext4-open)
uses a synthetic mount at `/bin`. A request for `/bin/sh` delegates
`sh` with one expansion available. Inode 13 contains the seven bytes
of `busybox`. The redirected request names that file with the same
proposal and zero expansions left. The regular file is inode 11.
Its read requires a different decision. Reusing the link decision
produced no backing. The correct decision, matching range owner
and descriptor table produced descriptor 0 and reference (1, 1).
The fixture does not contain or execute an application binary.

Sharing only the first pair left another code 241 exit before
a confirmed first build. The second pair now checks every request
inside its fold. It withholds the reply unless the region, ticket,
offset, size and capacity match. In particular, ticket 19 must
select block 25. An absent reply cannot reach the expected inode
request at byte 10752. The combined open then passed both interpreter
entry points and both compiler levels.

In the [child case](tools/device-tree/test_ext4_follow.py), `bin`
is itself a selected directory. The link text has bytes 120, 255
and 121. The new suffix kept `bin/` followed by all three bytes.
Neither the directory inode ticket nor the link inode ticket could
be reused. Ticket 22 had to select block 27, the child's block.
The completed search confirmed a miss. An unavailable search would
have failed this comparison.

With final following disabled, the directory requirement returned
-20 and an ordinary request returned -40. With following enabled
and no allowance remaining, the directory request returned -40.
An expired grant produced no redirect or lookup error. The text
`../busybox` needs the path owner. The reader supplied no backing,
search, redirect or synthetic error for it.

The five link cases and three regular opens passed in stages against
the final reader, including a repeat of all regular cases after adding
the redirect. The earlier `Ext4Lookup.test_names` also passed. Its
intermediate bitmap still supplied no lookup, and its complete listing
retained the expected inode requests. All nine cases used the directory
and file interpreter entry points, then artifact and result comparisons
on hosted x86-64 at `-O0` and `-O2`. Each run kept the 512 MiB limit
with swap disabled and the original per-command deadline.

This high-risk change was self-reviewed for the distinction between
a directory entry and its target, exact grant checks, ticket reuse,
shared link allowance and the point where a slot becomes visible.
Only one ordinary component per expansion is covered. Other link
storage, parent and mount crossings, intermediate links, live mount
stability, permission checks and native delivery remain unverified.
The cases used no disk, guest or paused diagnostic.

### Reading the target of a relative link

[The second linked-slot comparison](tools/device-tree/test_ext4_follow.py)
continues the same `/bin/sh` open through [descriptor confirmation](step-4-source-descriptors.md#confirming-a-new-file-description).
The target named `busybox` contains the five invented bytes `hello`.
The request asks for eight bytes. The [provider window](step-4-source-descriptors.md#starting-a-read-on-the-right-open-description)
selects description 1, inode 11, offset zero and length five.

The [retained open](#retaining-the-opened-file-for-a-read) must still
account for ticket 17 from the link and 20 from the target. Reusing
either ticket must leave the loader unavailable. The redirect and
the original grant for inode 13 cannot supply a read of inode 11.
Ticket 21 selects the allocation bitmap at byte 3072 and ticket 22
selects the data at byte 30720. The VFS offer must end before the
following `TAIL` bytes. Application copies use fixed receipts.

The linked read and the original open-only comparison both passed
in the directory and file interpreters and hosted x86-64 at `-O0`
and `-O2`. The two cases took 165 seconds under 512 MiB with swap
disabled and a 60-second deadline for each invocation. The fixture
supplies complete block reports directly. It does not exercise a
queue, live mount or executable image.

After adding [provider confirmation](#confirming-a-piece-on-the-same-open),
the linked read also cancelled the loader after the block arrived.
The VFS had a proposal for the entire five-byte file. The cancelled
loader kept its disposition, issued no confirmation and the VFS
withheld the transfer. With the original active loader, the reply
confirmed (1, 0, 5), the five bytes and no next window. Only that
case offered `hello`. The two interpreters and both hosted x86-64
profiles agreed under the same limits.

#### Reading through the surviving alias

The [linked read](tools/device-tree/test_ext4_follow.py) now publishes
five bytes with a fixed target decision. Slot 0 holds reference (1, 1).
Duplicating it into slot 1 acquires (1, 2). Closing slot 0 reports
that a reference remains. The table drops 0 and the owner rejects
the old serial. It can supply no VFS request for another load.

The alias requests three bytes at offset 1. Its [new window](#starting-the-next-read-on-the-same-open)
names the same description, so the final collection supplies tickets
23 and 24. A new bitmap check and a new read of block 30 yield `ell`.
Publishing that positional read leaves the next sequential call at
EOF. The last close releases the file and removes slot 1. Even a
positional call at offset 1 can no longer start a loader.

Both interpreters and hosted x86-64 at `-O0` and `-O2` passed in
128 seconds under 512 MiB with swap disabled and a 60-second
deadline per invocation. The fixture supplies the two target
decisions because this table starts empty. The [queue cases](#reading-twice-through-one-descriptor)
exercise the x86-64 adapter with inherited descriptors.

#### Following a relative link on one queue

The [pathname comparisons](tools/device-tree/README.md#check-a-relative-link-on-one-queue)
use the same [directory and file identity](tools/device-tree/test_ext4_follow.py)
as the earlier linked read. Here the namespace starts with four
inherited descriptors. It delegates `sh` on mount 7 with proposed
description 5 and one expansion left. [The component loader](kernel/filesystems/ext4.t)
retains that request through the first inode and uses
[`component-follow`](design/root-block.md#tk-ext4-component-continue-001)
to search the containing directory again. Both searches read the
same checksummed page from block 25. Each consumes its own tickets
and queue submissions.

| Submissions | Tickets | Data supplied to the reader |
| --- | --- | --- |
| 1–5 | 11–14 | Primary, descriptor, inode bitmap and root inode |
| 6–10 | 15–17 | Allocation bitmap, directory and inode 13 at sector 2070 |
| 11–15 | 18–20 | Allocation bitmap, same directory and inode 11 at sector 2069 |
| 16–19 | 21–22 | Allocation bitmap and file block 30 at sectors 2108–2109 |

The [link inode](tools/device-tree/test_ext4_link.py) contains
`busybox`, a zero and contrasting suffix bytes. The second request
must carry just those seven name bytes and no remaining expansion.
Neither the grant for the link nor a grant for the correct file
with the old allowance can supply the backing. Check descriptor 4
and reference (5, 1) only after the matching open.

The [read](tools/device-tree/test_ext4_queue_file.py) asks for seven
bytes. The version of inode 11 limits it to five. Check the bitmap
selection between the two reports, no early data piece and then
`hello` without the trailing `TAIL`. The caller confirms the five
bytes, publishes the x86-64 result and checks EOF without another
provider request. All data and receipts are invented. The paths
name no host files and the selected file is never executed.

The first directory comparison exposed a different name for the
second page in the shared inode step. After correcting that binding,
both cases passed the directory and file interpreters, hosted x86-64
builds, manifests and application results at `-O0` and `-O2`. Together
they took 268 seconds under 512 MiB with swap disabled and a 60-second
deadline per invocation. This checks the decisions on synthetic
records. Mounting a volume and executing a shell remain open.

After sharing the fixture code for these link cases, the
[source comparison](tools/device-tree/README.md#compare-the-child-read-inputs)
matched the recorded [publication](#joining-whole-hosted-unions)
and [retry](#initializing-inactive-union-fields) digests separately.
This confirms the two existing compiler inputs, including their
twelve dependencies. It leaves the missing retry results open.

## Searching from a delegated pathname

[TK-DEC-503](design/root-block.md#tk-ext4-path-001) checks the
original spelling before matching a stored member path. The
[component examples](tools/device-tree/test_ext4_path.py) start
with `usr///bin//sh/`. After `usr/bin` the remainder is `//sh/`.
After `usr/bin/sh` it is `/`. A grant for `usr/bin/sh/` cannot
replace one for the original spelling. A match for `usr/bi` would
stop inside a component and is rejected. The reader takes only one
ordinary name at a time. Thus `/bin/..` in the remaining input
first selects `bin`. Resolving the parent is a later obligation.

### Directory search grants

TK-DEC-504 starts with an allocated root at inode 2 and a delegated
request naming `bin//shell`. The first directory search selects inode
11. The second requires a separate decision for that directory.
The [reader](kernel/filesystems/ext4.t) carries the original request
through both searches. The caller supplies no separate name. Ticket
17 selects the directory inode and cannot select the next bitmap.
Tickets 18 and 19 must select byte offsets 3072 and 27648 in the same
partition. The next inode request uses ticket 20 at byte 11264.

The initial root comparison found no view. The allocation bit,
slot request, inode summary and explicit search were correct.
The new function used the parameter name `root` in value position.
[TOPAL-NAMESPACE-ROOT-001](../spec/modules.md#topal-namespace-root-001--executable-root-namespace)
selects the session namespace there. The [evaluator](../src/topal-language/src/source/session_evaluate_block.rs)
handles this identifier before the ordinary binding lookup. Naming
the parameter `directory` let the function match the allocated
directory. The four earlier observations remain in the comparison.

The grant comparison used the decision for inode 2 at inode 11,
changed just the final follow flag, then offered `bin/` and
`binary/sh` with matching decisions. None could start a child search.
The matched control did. A trailing slash can require a directory
without naming a child. It must not start a listing.

### Returning a descriptor

[TK-DEC-505](design/root-block.md#tk-ext4-path-001) shares the same
request comparison between search and open. The
[combined case](tools/device-tree/test_ext4_path_open.py) starts at
`/disk/bin//shell` with the x86-64 no-follow flag and zero link
allowance. The VFS delegates `bin//shell` to mount 7 with proposal 1.
The caller supplies neither component as a separate lookup argument.
Search decisions for the mounted root and `bin` let the reader select
`bin/shell`. The final grant refers to the original spelling, including
both separators. Inode 13 is a regular file. The table acquired
reference (1, 1) and returned descriptor 0.

### Keeping the remaining pathname

The [link cases](tools/device-tree/README.md#check-successive-components-of-an-open)
use the same bytes `bin//sh` in two different ways. With `shell//sh`,
the link named `shell` supplies only `bin`. The two separators
and `sh` come from the original request. The no-follow option
applies to the last name, so it remains set after this expansion.
With just `shell` and final following enabled, the link supplies
all seven bytes. Each case spends its last expansion and searches
for `bin` in the same directory. The checked directory reply
selects inode 11 for ticket 20.

A trailing slash after `shell` forces expansion even when final
following is disabled. The resulting request retains the slash
after `bin`. With no budget left to follow `shell`, this operation
returns the link limit error. When `shell` is a regular file,
both `shell/` and `shell/../bin` report -20. No component is
removed in anticipation of a parent lookup.

High-risk self-review covered the original spelling, exact grant
and directory version, component boundaries, follow flag and
shared allowance. These comparisons assume stable media and a
trusted serialized owner. Later stages cover [directory opens](#opening-a-directory-on-the-mount)
and [absolute targets](#resuming-at-the-process-root). Resolving
dot and parent components, reporting all lookup errors and enforcing
live access remain open. The fixtures use synthetic data
throughout. No disk or VM was used.

All 11 new comparisons passed, along with five existing link cases
and three regular-file regressions. Each stage ran under the 512 MiB
wrapper limit with swap disabled. Directory and file inputs agreed
in the interpreter. The hosted x86-64 artifacts passed the build,
artifact and result checks at both `-O0` and `-O2`.

## Confirming a missing component

[TK-DEC-506](design/root-block.md#tk-ext4-miss-001) keeps three
directory operations distinct. A listing supplies rows. An exact
search answers one name. A search for an open also retains the
authorized request that selected that name. The reader checks the
last kind before converting a negative search to an open result.
The generic `MissingMember` alone cannot identify the operation.

The [two-block example](tools/device-tree/test_ext4_miss.py) uses
`absent/../shell`. The first directory block lacks the name. There
is no answer yet. A failed next bitmap read provides no answer
either. With the second bitmap and block verified, the reader
returns the whole request as evidence of the missing component.
The later parent component cannot cancel the failed lookup.

A separate search and a listing lookup both report the name
`absent` missing. Neither returns a request. In `bin//absent` the
root search finds `bin`, and the child search establishes absence.
Only the latter returns the request with its two separators. There
is no inode read for a missing member.

The [link case](tools/device-tree/README.md#check-a-missing-open-component)
starts at `shell//sh`. Following `shell` spends the last expansion
and restarts in the same directory. The request attached to the
miss names `absent//sh`. It retains the final no-follow flag.

### Returning ENOENT

TK-DEC-507 compares the request from the completed search with
the owner's pending request. A change from `absent//sh` to
`absent/sh` with the same first name prevented an answer. So did
a changed follow flag, a missing request, a different or absent
proposal, a nonnegative error code and a pending search.

In the combined case the VFS delegated `absent/sh` from
`/disk/absent/sh` to mount 7. The [x86-64 adapter](kernel/arch/x86_64/vfs/open-flags.t)
supplied −2. With the original plan and an empty report the
[descriptor owner](kernel/vfs/descriptors.t) returned that number.
Slot 0 remained empty and the next open still proposed description
1. A report claiming acquisition of (1, 1) withheld the result
and left the slot empty.

High-risk self-review covered the source of the directory query,
end-of-directory checks, link restart, exact request, proposed
description and owner report. The mount and credentials must remain
stable throughout. These examples do not exercise live access,
creation, a guest filesystem or a native syscall.

All six new hosted cases passed. The three earlier exact searches
for an absent name, a child and a match across two blocks also
passed, as did the successful two-directory open and child listing.
Each stage used the 512 MiB wrapper with swap disabled. Directory
and file interpreter results agreed with the expected values. The
hosted x86-64 builds, artifact checks and results passed at `-O0`
and `-O2`.

## Opening a directory on the mount

[TK-DEC-508](design/root-block.md#tk-ext4-open-dir-001) keeps
the [VFS distinction](design/source-boot-open.md#tk-vfs-open-delegation-001)
between the mount and a name inside it. In the [selection cases](tools/device-tree/test_ext4_open_directory.py)
the mount accepts a request with no suffix. An empty byte list,
a missing request, a mismatched decision or a write request gives
no proposal. For a selected `usr/bin`, the spellings `usr//bin/`
and `usr/bin///` work under separate decisions. A further name,
dot or parent component prevents opening that directory here.

TK-DEC-509 keeps the [reader](kernel/filesystems/ext4.t) on the
same partition and inode view throughout the listing. The synthetic
root can start its bitmap request with ticket 15. After selecting
the child at ticket 17, that directory can use ticket 18. Neither
can reuse its inode ticket. A grant for the root cannot admit the
child. A single block subject to hash ordering can answer an exact
search while leaving enumeration unsupported.

The original child comparison ended with code 241 after both
interpreter results and before a confirmed first compiler build.
The cause is unknown. The revised fixture removes an unused mount
listing and runs the four refusals and a matching control through
one call in a fold. The ticket and search checks run separately.
Both comparisons passed under the same limit. The completed mount
read also withheld its rows from the independent listing, lookup,
search and missing-name operations.

TK-DEC-510 retains the open's selected path and delegation. At
the end of the walk, only the matching request and original slot
proposal yield a directory selection. A changed follow flag, a
different or absent proposal and an absent request each withheld
the result. The child comparison changed only `bin//` to `bin/`
after the read. That change withheld the rows too. Restoring the
original spelling yielded the three entries and proposal 9.

One case completed a separate listing for the same directory while
the open's own bitmap read failed. That listing was usable for an
independent lookup of `bin`. Neither walk supplied a selection or
a Linux error for the open.

### Directory descriptors

The [combined cases](tools/device-tree/test_ext4_directory_slot.py)
start with the three inherited streams and the executable. The
[x86-64 adapter](kernel/arch/x86_64/vfs/descriptor-arguments.t)
reserves description identities 1 through 4 for them. The next
proposal has identity 5. The synthetic mount is `/disk`.

Opening `/disk` with `O_DIRECTORY`, `O_NOFOLLOW` and `O_CLOEXEC`
gave the [directory owner](kernel/vfs/directory.t) all five rows
with their original cookies. It acquired reference (5, 1).
The table returned descriptor 4 with close-on-exec set and status
229376. The same selection with the acquisition omitted from the
report yielded no number and left slot 4 empty.

Opening `/disk/bin//` for reading with no extra flags delegated
the suffix `bin//`. The owner retained the root search and child
read decisions separately. The [listing call](design/directory-description.md#tk-vfs-directory-delivery-001)
resolved descriptor 4 through the table and confirmed the live
directory reference. With a request for 48 bytes and staging space
for 80, the first two entries fit. The last needed its own page.

| Entry | Inode | Next cookie | Linux type | Record bytes |
| --- | ---: | ---: | ---: | ---: |
| `.` | 11 | 12 | 4 | 24 |
| `..` | 2 | 24 | 0 | 24 |
| `shell` | 13 | 1024 | 8 | 32 |

The [target encoder](kernel/arch/x86_64/vfs/dirent64.t) matched
the independently packed records. The first receipt advanced the
shared cursor to the last record. Confirming the second page
returned 32. The next request offered no bytes and returned zero.
An earlier caller used the same local name for the block transfer
and page transfer. The interpreter rejected that duplicate binding.
Naming the page operation separately resolved the test error.

High-risk self-review covered the exact request, directory version,
order of operations, retained rows, acquisition and cursor advance.
The cases use invented media and synthetic receipts. They do not
establish live permissions, mount stability, indexed iteration,
native user copies or guest execution.

All 13 new hosted comparisons passed in stages under the 512 MiB
wrapper with swap disabled. Six regressions passed too, covering
three pathname checks, an ordinary file open, a missing-name
return and the independent two-block listing. Directory and file
interpreter results matched the expected values. The x86-64
builds, artifact checks and results passed at `-O0` and `-O2`.

### Metadata through a directory descriptor

[TK-DEC-563](design/boot-stat.md#tk-x64-directory-stat-001) uses
the [open directory observation](#observing-an-open-directory)
for `fstat` and an empty name with `newfstatat` and `AT_EMPTY_PATH`.
The [two callers](tools/device-tree/README.md#check-metadata-through-an-open-directory)
use the [directory descriptors](#directory-descriptors) above.
Each compares all 144 bytes with the [independently packed fields](tools/device-tree/test_mounted_stat.py).

| Opened path | Inode | Reference | Point of observation | Next record |
| --- | ---: | --- | --- | --- |
| `/disk` | 2 | (5, 1) | After installation | No read in this case |
| `/disk/bin//` | 11 | (5, 1) | After receiving 48 bytes for `.` and `..` | 32 bytes for `shell` |

These are separate opens on separate tables. In each, slot 4 gives
mode `040755`, two links, 1024 bytes, preferred size 1024 and two
sectors. The synthetic mount supplies device `0x12345678`. The user,
group and times are zero. The same directory cursor feeds the stat
observation and the next page. There is no position update in stat.

An unoccupied slot 5 gives `EBADF` even with no destination space.
A 143-byte destination gives `EFAULT` for the live slot. A lost
receipt gives neither a result nor bytes. A crossed slot, a relative
child request and either mismatch between directory and regular
file fields withhold the record before the capacity decision.

Both directory comparisons passed in 127 seconds. The five
[regular file controls](tools/device-tree/README.md#check-empty-names-on-a-mounted-file)
also passed, including alias selection, error ordering and
contradictory replies. All seven passed both interpreter modes,
both hosted x86-64 builds, artifact checks and result comparisons
under the 512 MiB limit. Live descriptor changes, credential checks,
native user copies and staging erasure remain unverified.

## Resuming at the process root

[TK-DEC-511](design/source-boot-open.md#tk-vfs-open-restart-001)
keeps the original namespace view with the pending open. In
the [VFS comparison](tools/device-tree/test_open_restart.py),
`/disk/alias//ld` reaches mount 7 with two expansions left.
The first link substitutes `jump` in the same directory. The
next substitutes `/usr/bin`. The process root selects mount 8
with suffix `bin//ld`, proposal 5 and no more expansions.
The final no-follow flag survives both steps. Replaying the
first reply at the second step gives no target or error number.

An absolute link to `/lib/ld` selected local object 10. Only a
positive access decision returned proposal 5. A target consisting
of a slash reached the root. A trailing slash on the file gave
a non-directory result. A link pointing to `/usr/jump/ld` needed
one further expansion in the retained view. The open reached
object 10 with two expansions and hit the link limit with one.

[TK-DEC-512](design/root-block.md#tk-ext4-open-restart-001) keeps
the link text and remainder separate. In the [ext4 comparison](tools/device-tree/test_ext4_restart.py),
the two leading slashes and final byte 255 survived unchanged. A
slash target followed by two separators kept all three bytes.
An expired inode version or different request withheld the reply.
A final no-follow request returned the link error, or the
non-directory error when opening a directory was required.
The absolute reply supplied no local search, file or descriptor.

The [relative child case](tools/device-tree/test_ext4_follow.py)
checked both sides of the handoff. After reading `bin/shell`,
ext4 included `bin/` in the replacement and preserved byte 255
between `x` and `y`. The next local request used that same suffix
and reduced the allowance from 40 to 39. Reads 17 and 20 were
unavailable. The checks confirmed the next two requests and the
resulting miss.

The expanded child case first ended with code 241 after both
interpreter results and before a confirmed compiler build. The
cause is unknown. A smaller fixture removed unused names and
checked three tickets in a fold. The compiler rejected the
intermediate list of optional records. Comparing the complete
request inside the fold kept every check and returned three
booleans. This version passed under the same bound.

### Returning to a mount

[TK-DEC-513](design/root-block.md#tk-ext4-open-restart-001)
starts a fresh search or listing under a separate grant. The
[combined test](tools/device-tree/test_ext4_restart.py) opened
`/disk/shell//sh` with final following disabled. The namespace
delegated `shell//sh` with proposal 1 and one expansion left.
After reading the inode for `shell` at ticket 17, the reader
supplied the original request, `/disk/bin` and `//sh`. The
namespace walked again from the process root. The new delegation
to the same mount kept proposal 1 and the final follow choice.
It carried `bin//sh` with no expansions left.

The new root walk rejected ticket 17, read the allocation bitmap
and directory at tickets 18 and 19 and selected inode 11. That
selection also rejected ticket 17 and offered the inode read at
20. The comparison ends before reading the inode or looking up
`sh`. No descriptor was installed.

Separate destination cases supplied the VFS decision as fixed
data. Switching from mount 7 to 8 retained the proposal and
flags. Changing any of them or failing to reduce the nonnegative
allowance prevented the search. An absent grant, stale root
identity or different suffix also prevented it. When the destination
was the mount itself, the reader rejected every ticket from 11
through 17 and the destination root's own ticket 24. With tickets
25 and 26 it completed a linear listing for proposal 3.

High-risk self-review covered the original namespace, link count,
separators, grants, ticket history and release of selections.
The [comparisons](tools/device-tree/README.md#resume-an-open-after-an-absolute-link)
use immutable, invented records. The owner must serialize the
operation, pin the mounts, use the actual VFS decision and
maintain one domain for read tickets. Scoped roots, parent
traversal across mounts, live permission checks, stable media and
guest execution remain unverified.

All ten new cases and five regressions passed in stages under the
512 MiB wrapper with swap disabled. The regressions covered the
relative child, namespace view and budget, intermediate relative
link and ordinary file selection. Directory and file inputs matched
the expected interpreter results. The hosted x86-64 builds,
artifact checks and results passed at `-O0` and `-O2`.

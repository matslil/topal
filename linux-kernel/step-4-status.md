# Step 4 implementation status

Step 4 remains in progress. Earlier revisions of the Topal kernel booted
and executed bounded static userspace under pinned x86-64 QEMU. The
[saved evidence](#diagnostic-handoff) does not verify the current source.
Distribution, Docker/Podman and VM-host qualification remain open.

The [language review](source-review.md) identifies remaining compiler
and tool dependencies. The [design review](design/source-architecture-review.md)
follows one read through the current owners. The [Q35 completion plan](plan/x86_64/q35-completion.md)
orders the remaining work and defines the evidence needed at each step.
The [Topal read report](plan/x86_64/read-ownership.md) identifies
the owners and gaps between a descriptor read and physical release.

The approved implementation target remains x86-64. Other architectures inform
systems abstractions; ARM64 implementation is outside the current focus.

## Diagnostic handoff

The private candidate build for double-fault qualification remains paused
after a reported safety interruption. The exact notice is unavailable.
The build also failed a final symbol check. That failure does not identify
the cause of the interruption. Leave the saved diagnostic work aside and
follow the [resumption guidance](../.agents/skills/topal-debug/SKILL.md#resume-from-evidence).

The [offline checks](labs/qemu/x86_64/debugging.md#check-the-records-first)
passed the four reference checks and the Topal board check. The Topal
evidence check failed. The [saved boot record](labs/qemu/x86_64/results/topal-toolchain-gate.json)
matches the source at `18bcaf1a1c39`. The [current source](kernel/arch/x86_64/toolchain-gate.t)
changed at `b1a2273d0fa9` and again at `f67760072002` for the console device
correction. The [direct digest comparison](labs/qemu/x86_64/debugging.md#compare-a-saved-boot-to-one-source-file)
also found a mismatch without importing the runner. Preserve the record
and the comparison. Booting this revision remains unverified.

The [Q35 file comparison](step-4-source-descriptors.md#reading-one-regular-file-through-the-q35-volume)
matched 227 observations with both file and directory input using
the production board, running configuration checks, revised transport
and ext4 provider. The [single queue comparison](step-4-source-descriptors.md#checking-one-installed-queue)
matched 321 observations in both interpreter modes, including
[55 release checks](step-4-source-descriptors.md#releasing-the-five-buffers),
[52 reservation checks](step-4-source-descriptors.md#reserving-the-five-buffers),
[94 creation and rollback checks](step-4-source-descriptors.md#creating-and-rolling-back-cpu-owned-buffers)
[41 checks against the current pool](step-4-source-descriptors.md#checking-the-current-reservation)
and [three declaration refusals](step-4-source-descriptors.md#which-actions-can-declare-storage).
These use supplied observations. Actual allocation remains open.
The separate 56-observation delivery comparison also passed both
interpreter modes with this transport. Leave the separate
expanded file comparison paused after the wrapper reported signal 15
for its direct child. Its cause and result are unknown.

The earlier hosted build remains paused. The wrapper's
direct child ended on signal 9 during the requested `-O0` check.
The cause, build result and both compiled answers are unknown.

The [open results](step-4-source-open.md#returning-an-open-result)
now check copy, capacity, lookup and access failures against the
original table. The [`openat` checks](step-4-source-open.md#choosing-an-openat-base)
resolve working directories, directory aliases, absent slots and
non-directory bases. [Hosted `newfstatat`](step-4-source-namespace.md#observing-metadata-with-newfstatat)
now compares empty names with and without `AT_EMPTY_PATH`, alias
observations and flag priority. [The compiler decisions](step-4-source-namespace.md#preserving-name-errors-until-flag-admission)
now defer saved errors for `newfstatat`. The [scalar checks](labs/qemu/x86_64/debugging.md#check-compiler-name-decisions)
leave native ordering and code size unverified. The [stat delivery
checks](step-4-source-namespace.md#completing-a-stat-request) cover
short destinations, early errors and mismatched receipts. The
[inherited descriptor checks](step-4-source-descriptors.md#inheriting-the-initial-descriptors)
preserve the reopened file offset and discard incomplete assignments.
The [console comparisons](step-4-source-descriptors.md#console-device-identity)
cover inherited streams, aliases, closed slots and reuse. Earlier
physical checks of the console used an incorrect device number.
The [seek comparisons](step-4-source-descriptors.md#seeking-through-a-descriptor)
follow all five modes through inherited, duplicated and reused slots.
The [read comparisons](step-4-source-descriptors.md#reading-through-a-descriptor)
check sequential and positional reads, including stale observations
and receipt mismatches. Native size, linking and execution remain open.
The [directory checks](step-4-source-descriptors.md#reading-a-directory)
now follow slot selection, shared positions and complete receipts through
synthetic listings, including the Device Tree base. The [four-level
range correction](step-4-source-descriptors.md#four-level-range-correction)
uses numerical inputs only. The [working directory calls](step-4-source-namespace.md#changing-directory-through-a-process-descriptor)
now check selection, slot reuse, permission failures and terminated
names. The [hosted Device Tree case](step-4-source-namespace.md#resource-failure-and-verification)
passed under the original 512 MiB cap after sharing immutable source
buffers. The [immutable system view](step-4-reusable-process-observations.md#checking-the-sealed-guest-view)
now has complete byte comparisons in the compiler and hosted Topal.
The [V6 selector](step-4-reusable-process-observations.md#following-the-selector-through-its-dependencies)
now agrees in both interpreter modes and both hosted compiler profiles.
The [mock checks](tools/device-tree/README.md#check-when-the-comparison-stops)
cover unexpected inputs and interpreter disagreements. In both single-file
and published module comparisons, missing metadata or a mismatched
executable digest stopped the comparison before launch or another build.
The [directory cursor examples](labs/qemu/x86_64/debugging.md#check-a-directory-position-with-ordinary-topal-values)
passed with the shared checks on fixed values.
[Retained process identity](step-4-reusable-process-observations.md#observing-the-current-process)
now covers fixed parent and child views, cursor wrap, missing observations
and x86-64 selector width. The compiler shares the four named operation
codes between its source bridge and provider. Keep authority, live handoff,
native delivery and erasure open. The [wait comparison](step-4-static-process-children.md#checking-the-hosted-wait-decision)
now follows fixed child states and synthetic receipts through a failed
copy, retry and second wait. The [Linux comparison](knowledge/x86_64/abi-and-entry.md#lk-x64-wait4-001--waiting-for-a-child)
records where the approved retry differs. [Argument and environment
checks](step-4-runtime-environments.md#checking-the-hosted-vector-copy)
now cover the copied bytes, failure order and relative startup layout.
The [copy and descriptor checks](step-4-repeated-static-exec.md#checking-successive-copies-before-commit)
now follow one shared offset through three proposed replacements and
a successful retry after a copy error. With a synthetic
[inherited table](step-4-source-descriptors.md#inheriting-the-initial-descriptors),
the file alias retains its position while marked standard input stays
closed. Keep live image replacement, access checks and erasure unverified.

The [raw boot file comparison](step-4-device-tree.md#reading-the-raw-boot-file)
now covers the complete fixed board, CRC, namespace and permission
receipts for `/sys/firmware/fdt`. The file can coexist with decoded
properties. The hosted compiler and interpreter use synthetic inputs.
Actual boot provenance, sanitization and guest delivery remain open.

The [procfs comparison](step-4-device-tree.md#following-the-procfs-directory-link)
now follows `/proc/device-tree` into the same synthetic system tree.
The VFS distinguishes the final link from the target and checks access
and exact receipt bytes for a link read. The live mount, credentials,
native dispatch and guest observations remain unverified.
The [x86-64 result checks](step-4-device-tree.md#returning-a-link-read-on-x86-64)
include capacity before copying, lookup failures and contradictory
receipts. Keep the existing native fallback separate from these results.

The [linked open checks](step-4-device-tree.md#opening-through-the-procfs-link)
cover final link selection, directory requirements, immutable writes,
slot priority and a relative property read through the acquired directory.
The [fixed inputs](tools/device-tree/README.md#check-opens-through-the-procfs-link)
exercise the VFS and descriptor owners. Live publication, permissions,
native calls and guest observations remain open.

The [link metadata comparisons](step-4-device-tree.md#observing-the-link-and-its-target)
now distinguish `stat`, `lstat` and `newfstatat`, including direct
descriptor observations. The hosted encoder accepts owner-supplied
times. The current [record checks](tools/device-tree/README.md#check-metadata-through-the-procfs-link)
use synthetic mount facts. Keep generation, identity mapping,
credential checks and native delivery unverified.

The [working directory checks](step-4-device-tree.md#entering-the-directory-through-the-link)
now connect linked lookup, permission on the resolved object, physical
name delivery and a descriptor observation. The [fixture](tools/device-tree/README.md#check-the-working-directory-through-the-procfs-link)
uses synthetic byte lists. A matching name cannot verify a live mount
or an actual change to a process directory.

The [delegated open](step-4-device-tree.md#forwarding-an-open-request)
retains the unresolved suffix and original lookup choices. A forwarded
request alone cannot complete an open. Live lookup and acquisition by
the other filesystem remain open.

The [procfs root](step-4-proc-directory.md) now answers a delegated
directory open in the retained profile. The [fixed inventory](tools/device-tree/README.md#check-a-procfs-root)
keeps the mount identity, visible dot inode, link inode and target
separate. Live process visibility, changing mounts and native directory
delivery remain open. No host process enumeration is needed for these
comparisons.

The [root attributes](step-4-proc-directory.md#root-attributes) combine
registered directory links with a separately supplied process count.
The [hosted checks](tools/device-tree/README.md#check-procfs-root-metadata)
compare the mount, direct descriptor and empty name on one stable view.
Live counts, credentials and native metadata calls remain unverified.

The [calling task link checks](step-4-proc-directory.md#calling-task-links)
cover the text of `self` and `thread-self` and a read of `self/exe`
from an owner-confirmed local file. All paths and identities in
the [comparison](tools/device-tree/README.md#check-calling-task-links)
are synthetic. This leaves the [native startup fallback](design/bounded-static-elf-initial-readlinkat-fallback.md),
access checks and actual image lifetime unqualified for replacement.

The [executable lifetime cases](step-4-proc-directory.md#executable-lifetime)
now use the file selected by the running owner. A failed copy preserves
the current image and descriptors. Replacement consumes the old image,
withholds the name during startup and requires a new access decision.
The [synthetic comparison](tools/device-tree/README.md#check-the-executable-across-replacement)
leaves live generation, admission, erasure and native entry open.

The [pathname cases](step-4-runtime-environments.md#binding-the-executable-name)
now carry one exact copied name through the boot namespace, startup
layout and descriptor proposal. An error retains the current slots.
The [comparison](tools/device-tree/README.md#check-the-executable-name-before-vector-copy)
checks the sixteen-byte execution name separately from argument zero and
rejects an old copy after replacement. Live access and native delivery
remain unverified.

The [startup record](step-4-runtime-environments.md#building-the-replacement-startup-record)
now carries the successor identity, vector words, nineteen auxiliary
pairs and five payloads. The [fixed cases](tools/device-tree/README.md#check-the-replacement-startup-records)
cover full buffers, changed identities and successive generations.
The compiler table agrees with the Topal policy. The tests supply
synthetic bytes. Live entropy, installation and erasure remain open.

The [auxiliary vector file](step-4-proc-directory.md#reading-the-saved-auxiliary-vector)
connects those pairs to the mounted calling task. The [fixed cases](tools/device-tree/README.md#check-the-auxiliary-vector-file)
exercise lookup, access, reads, seeking and a second replacement.
The [file owner](design/immutable-file-description.md#tk-vfs-snapshot-file-001)
keeps reported size separate from readable content. Live access decisions,
retention and native delivery remain unverified.

The [single-call cases](step-4-proc-directory.md#one-read-of-the-saved-vector)
now return all 304 bytes in one logical read. The [fixed comparisons](tools/device-tree/README.md#check-one-snapshot-read-across-pieces)
use a corrected compiler comparison for lists of pairs. A missing
piece leaves the original position intact. Native transfer, actual
permissions and serialization remain open. The private diagnostic
above remains paused.

The [shared read count](step-4-proc-directory.md#compiling-the-shared-read-count)
has a 384-byte temporary bound for the isolated calculation. The
[publication check](step-4-proc-directory.md#publishing-the-read-result-and-position)
keeps the original position when x86-64 rejects a complete receipt.
The next accepted read still starts with the first byte. These checks
leave the stack budget and live transfer open.

## Hosted comparisons

The [range file collection](step-4-source-descriptors.md#keeping-several-range-descriptions)
retains multiple confirmed regular file opens. A live slot reference
selects one description even when two opens name the same inode.
Duplicates and closes now apply only after the table confirms the
acquisition and all releases. Replacing a slot can retire one
description while adding an alias to another.
Sequential reads advance all aliases together. Positional reads and
rejected receipts leave the shared position unchanged.
The [copy offer](step-4-source-descriptors.md#checking-the-issuing-description-before-a-copy)
now checks the current request and live description before releasing
the assembled bytes. The four hosted read cases passed in both
interpreters and at `-O0` and `-O2`.
The [x86-64 read binding](step-4-source-descriptors.md#returning-a-range-read-through-the-x86-64-adapter)
selects the installed slot and checks the numerical destination
and byte receipt before publishing the signed result with the
collection. Five hosted comparisons passed. Actual copy and guest
execution remain open.
The [retained invocation](step-4-source-descriptors.md#keeping-the-original-destination-through-storage)
now carries the original arguments through each provider confirmation.
All six read comparisons passed with the updated tools. Two calls
with identical storage windows rejected one another's copy receipts.
The [provider delivery](step-4-source-descriptors.md#checking-the-final-provider-reply-before-copy-and-return)
retains the final piece and checks a current reply before copy and
return. All seven hosted binding cases passed. Withdrawal after an
offer withheld the result and left the shared offset unchanged.
The test supplied synthetic replies. Live storage remains open.
The [startup binding](step-4-source-descriptors.md#taking-each-reply-from-the-mounted-collection)
now requests each reply from the retained collection. A test double
with the same public function declaration passed both interpreters
and both hosted profiles.
The [delivery state](step-4-source-descriptors.md#carrying-a-delivery-across-confirmed-pieces)
keeps partial data private and distinguishes waiting for a piece
from completion and refusal. Four hosted read comparisons passed.
The [collector](step-4-source-descriptors.md#collecting-a-mounted-delivery-with-its-caller)
now returns that delivery with the root collection. The real ext4
module withheld delivery for a missing root. Two comparisons with
a synthetic provider passed, including a two-piece transfer.
Reading from a live mounted file remains open.
The [issuing assignment](step-4-source-descriptors.md#keeping-a-delivery-on-its-issuing-assignment)
now accompanies the read through each piece, copy and publication.
All three comparisons passed with the additional checks.
The [provider window](step-4-source-descriptors.md#checking-the-original-provider-window)
remains comparable after a confirmed prefix without issuing a new
request. All eight hosted read comparisons passed.
The [mounted read start](step-4-source-descriptors.md#starting-a-reader-on-the-saved-window)
checks that same window at startup, collection, copy and return.
Two synthetic provider cases and the missing-root case passed.
At `a7cb4c45932a` the [positional comparison](step-4-source-descriptors.md#clipping-a-mounted-positional-read-at-eof)
passed both interpreters and both hosted x86-64 builds. With
synthetic block data, the ext4 reader and VFS selected the last
byte and left the next sequential read at offset zero. The test
models a successful copy receipt. Guest copying and live storage
remain unverified.
The [ext4 collection](step-4-source-descriptors.md#keeping-the-mounted-reader-across-storage-waits)
now retains a waiting reader. The same positional case checks a
wait, duplicate reports before and after confirmation and loss of
the original assignment.
Leave the extended `PositionalDelivery.test_clipped` paused. Both
interpreters passed. The wrapper reported signal 15 before a confirmed
`-O0` build. The cause and compiled results are unknown.
The [delivery scheduler](step-4-source-descriptors.md#scheduling-a-pending-read-and-its-storage-request-together)
now keeps the VFS invocation with the collection while waiting for
storage. Three hosted comparisons passed with a synthetic provider.
The two-piece case returns 2 and the alias sees offset 2.
The [x86-64 volume adapter](step-4-source-descriptors.md#completing-a-scheduled-read-on-the-current-volume)
connects that scheduler to the virtio reader. A matching cancellation
returns a draining port without a file result. The comparison uses
fixed board and file observations. Live Q35 admission and return
of actual device bytes remain open.
The [ordered reader](step-4-root-block.md#keeping-the-admission-with-the-ordered-reader)
now keeps its original admission while requesting and accepting
individual operations. A changed installation or request withdraws
the reader before the next receipt can advance it.
The [delivery comparison](step-4-source-descriptors.md#publishing-a-scheduled-read-through-the-volume-adapter)
follows a one-byte block selection through the second piece of a
two-byte file read. The adapter checks the board observation at
the final receipt, copy offer and publication. The
[Topal comparison](tools/block/x86_64/q35-delivery.t) uses the
production Q35 grant checks with invented device observations.
The file provider remains a double and the copy receipt is simulated.
The [first read through an installed slot](step-4-root-block.md#reading-through-the-installed-slot)
now follows one synthetic ext4 lookup through the descriptor table,
file collection, storage receipts and x86-64 result.
The [next request](step-4-root-block.md#counting-tickets-for-the-next-descriptor-read)
uses the retained map to count fresh allocation and data reads.
The [file reader](step-4-root-block.md#renewing-an-open-files-tickets)
can reserve a new prefix from the device when its grant is too short.
The [two reads through EOF](step-4-root-block.md#following-the-same-descriptor-to-eof)
passed both interpreters. The bounded runner reported signal 15 for
its direct child before confirming the first hosted build. Leave
the combined test paused. Both compiled results remain open.

The [PCI capability walk](step-4-root-block.md#following-the-block-capability-list)
checks one supplied modern block function from ordered dwords.
The [layout checks](step-4-root-block.md#selecting-the-block-register-regions)
bind the register ranges to the supported BAR capacities and verify
the whole notification field.
The [interrupt status checks](step-4-root-block.md#selecting-the-interrupt-status-byte)
require a current MSI-X mode observation and preserve simultaneous
queue and configuration indications from one synthetic INTx byte.
The [Q35 selection](step-4-root-block.md#selecting-the-root-controller)
excludes the seed and carries the configuration length into negotiation
and sampling. The [queue check](step-4-root-block.md#checking-the-root-queue)
requires the same controller, a usable notification field and the
manifest's single 256-entry queue before planning transfers.
The [transfer limit](step-4-root-block.md#choosing-the-largest-whole-transfer)
rounds the tightest of the three byte budgets to whole logical blocks.
The [isolated compiler check](step-4-root-block.md#compiling-the-whole-block-limit)
verifies its x86-64 LLVM and bounds temporary storage at 13088 bytes.
Driver linkage and execution remain open.
The [storage planner](step-4-root-block.md#sizing-the-split-queue)
sizes the three queue buffers independently of the payload limit.
The [PCI setup](step-4-root-block.md#requiring-the-three-queue-references)
requires all three publication receipts in order before accepting
the enable readback. Live buffer ownership remains unverified.
The [feature exchange](step-4-root-block.md#checking-the-feature-exchange)
checks each common field from reset confirmation to feature acceptance.
The [field mapping](step-4-root-block.md#locating-the-feature-fields)
retains the selected controller and PCI region through each report.
The [ordered Q35 startup](step-4-root-block.md#from-ordered-features-to-partition-discovery)
now derives both feature records and carries the resulting session
through identity to the first partition ticket.
The [initial survey](step-4-root-block.md#discovering-the-disabled-queue)
selects queue zero and samples the negotiated configuration under
one generation. A change discards the entire sample.
The [PCI field check](step-4-root-block.md#binding-the-initial-queue-fields)
distinguishes the selector write from readback and checks the common
and device regions separately.
The [Q35 survey path](step-4-root-block.md#from-queue-selection-to-the-first-partition-ticket)
uses those reports for the queue and device sample through the
identity inquiry and partition handoff.
The [surveyed buffer requests](step-4-root-block.md#requesting-storage-after-the-survey)
now use the same calculation and receipt checks as queue activation.
The [preparation check](step-4-root-block.md#checking-a-prepared-buffer)
requires a fresh label and confirmation of clearing and device
ownership before proposing any queue reference.
The [reference fields](step-4-root-block.md#locating-the-three-queue-references)
retain each label with the controller and complete PCI field.
A partial access cannot confirm the logical publication.
The [Q35 publication path](step-4-root-block.md#publishing-the-surveyed-queue)
alternates buffer requests with publication of the matching reference.
Only the third confirmed reference starts activation.
The [stopped publication](step-4-root-block.md#retaining-buffers-on-publication-failure)
retains the confirmed parts and identifies a prepared buffer
whose publication may have taken effect.
The [block activation checks](step-4-root-block.md#confirming-block-queue-activation)
derive enablement and readiness from individual reports. The owner
must preserve all three buffers through any failed readback.
The [PCI activation fields](step-4-root-block.md#locating-activation-fields)
restrict the two writes to the selected controller's common region.
The [Q35 board](step-4-root-block.md#activating-the-surveyed-q35-queue)
retains the survey and publication through each reply. In the hosted
comparison only the final readback makes the identity inquiry possible.
The [first ordered inquiry](step-4-root-block.md#from-activation-through-the-first-interrupt)
uses the same installation through notification, a joint interrupt,
configuration recheck and handoff to partition discovery.
The [combined comparison](step-4-root-block.md#from-queue-publication-to-a-partition)
uses the returned port for each ordered primary GPT read and retains
the original assignment through volume selection.
The [installed port](step-4-root-block.md#keeping-the-installation-between-commands)
retains the domain and three queue labels even between commands.
An installed reader requires ordered completion for every transfer.
The [handoff](step-4-root-block.md#matching-the-port-at-handoff)
rechecks the installation after the last copy and before releasing
the identity or a table page on this path.
The [retained volume](step-4-root-block.md#keeping-the-partition-with-the-board-assignment)
now pairs a root metadata request with its current installation
after checking the original partition, ticket range and space.
The [ordered root session](step-4-root-block.md#from-ordered-startup-to-the-ext4-root)
reached inode 2 and retained eleven tickets in both interpreters.
The runner reported signal 15 before a confirmed hosted build.
Leave `Q35Startup.test_root_session` paused. The cause and both
compiled results remain unknown.
The [retained mount](step-4-root-block.md#checking-the-assignment-on-a-retained-mount)
now checks the whole assignment for budget queries, opens, stat
requests and renewal. The interrupted startup results above predate
this interface change.
The [Q35 reservation](step-4-root-block.md#renewing-the-volume-on-the-same-queue)
preserves the partition and installation when a mount needs more
tickets. It returns the driver's remaining supply separately.
An [issued lookup](step-4-root-block.md#keeping-the-lookup-with-its-mount)
now stays with the mount through each report. Leave
`Ext4RootSession.test_issue_owner` and `Ext4FirstRead.test_file_grant`
paused. Both interpreter modes passed before each run stopped
on signal 15. The causes and compiled results are unknown.
The short-prefix and Q35 first request cases passed both profiles.
The [six ordered reads](step-4-root-block.md#from-a-renewed-mount-to-the-first-file-bytes)
from a renewed volume to a file window returned `bcd` in both
interpreters. Leave `Q35MountRenewal.test_ordered_window` paused
after signal 15 before a confirmed build. The cause and both
compiled answers remain unknown.
The [renewal plan](step-4-root-block.md#binding-a-reservation-to-its-mount)
now derives its request from the driver's supply and checks both
assignments and the remaining tickets before changing the mount.
The [Q35 report](step-4-root-block.md#confirming-both-volumes-on-the-same-queue)
now supplies both selections from one reservation. A replaced queue
withholds both while preserving the driver's updated supply.
The [confirmed prefix](step-4-root-block.md#opening-or-inspecting-the-renewed-root)
feeds open or stat directly. A permission refusal preserves the
new interval. A failed renewal cannot spend the old tail.
The [mounted file reader](step-4-root-block.md#keeping-the-file-on-the-issuing-mount)
checks the assignment through the first byte offer. A changed
assignment on a storage report cancels active work.
Leave `Ext4MountedRead.test_withdrawal` paused. Both interpreters
agreed before signal 15. The cause and compiled answers are unknown.
The [ticket exhaustion case](step-4-root-block.md#keeping-the-path-and-request-with-the-selected-inode)
now passes both interpreters and hosted `-O0` and `-O2` under the
original limits. The bitmap consumed the last file ticket. The
mount kept its entire remaining interval.
The [mounted collection](step-4-root-block.md#confirming-mounted-bytes-with-the-vfs)
checks the assignment again when returning the VFS confirmation.
Leave `Ext4MountedCollection.test_receipt` and
`Ext4MountedSlot.test_publication` paused. Both interpreters
agreed on the unwritten extent and the installed descriptor before
signal 15 in each run. The causes and compiled answers are unknown.
The [two-piece positional read](step-4-root-block.md#reading-across-a-hole-with-one-vfs-call)
keeps the original call across a hole and an initialized block.
Both interpreters returned two zeros followed by `abc` and rejected
a new call claiming the suffix. Leave `Ext4MountTransfer.test_crossing`
paused after signal 15. The cause and compiled results are unknown.
The [next mounted window](step-4-root-block.md#checking-the-whole-mounted-read-before-spending-a-ticket)
now needs enough file tickets for the entire range before it can
offer a leading hole or request a bitmap.
Both boundary comparisons now pass the two interpreters and hosted
`-O0` and `-O2`. Their earlier optimized builds timed out. The
[nested field change](step-4-root-block.md#copying-nested-fields-in-the-mounted-reader),
[single pending block plan](step-4-root-block.md#sharing-the-pending-block-plan),
[shared file geometry](step-4-root-block.md#keeping-one-file-geometry-across-allocation-groups)
and [selected inode layout](step-4-root-block.md#keeping-the-path-and-request-with-the-selected-inode)
reduced the short grant's LLVM text from 19,547,735 to 15,726,355
bytes. The tests retain the original callers and deadlines.
The [file reservation](step-4-root-block.md#reserving-tickets-for-a-mounted-file)
excludes all tickets assigned to the original mount. Leave
`Ext4MountedWindow.test_fresh_volume` paused. Both interpreters
agreed before signal 15. The cause and compiled answers are unknown.
The [board submission check](step-4-root-block.md#checking-competing-reservations-at-submission)
compares a planned order with the current device supply. A delayed
order cannot restore a cursor already advanced by another reader.
The [board sequence](step-4-root-block.md#keeping-the-device-cursor-between-orders)
now carries the startup assignment and current supply across device
and filesystem reservations. A late renewal report can confirm its
own lookup without changing the next ticket. The owner must still
serialize submissions and discard earlier states.
The [volume check](step-4-root-block.md#checking-the-issuing-volume-before-reservation)
also binds each order to the selection held by the filesystem.
Submitting a renewal for the wrong volume on the same installation
leaves every ticket available to the intended reader.
The [startup handoff](step-4-root-block.md#from-a-retained-plan-to-the-installed-reader)
derives the order from the ext4 plan and checks the issued lookup
against one board observation. Hosted tests cover the first reader
frame and refusals. The live handoff remains open.
The [file order](step-4-root-block.md#renewing-an-open-file-after-the-directory-changes-volumes)
retains the volume that opened the file even when its directory
renews first. Both interpreter modes passed. Leave
`Q35MountRenewal.test_file_order` paused after signal 15.
The cause and both compiled answers are unknown.
The [board startup](step-4-root-block.md#starting-the-q35-storage-session)
now derives a session and budget together from the PCI function,
configuration and publication records.
The [reservation](step-4-root-block.md#reserving-the-root-inquiry)
keeps that layout with the identity ticket and returns the successor
supply immediately.
The [identity inquiry](step-4-root-block.md#from-pci-selection-to-partition-discovery)
now uses that function and the ready session to select the disk
for partition discovery after a matching serial reply.
The [consumption check](step-4-root-block.md#returning-the-identity-and-port)
returns the port with that reply and checks the full queue budget
before offering a scan.
The [partition scan](step-4-root-block.md#scanning-on-the-returned-port)
continues on that port and checks the current queue again before
publishing the partition and its remaining tickets.
Even with unchanged limits, [replacing queue buffers](step-4-root-block.md#rejecting-replacement-buffers)
or the translation domain invalidates the old assignment.
The [accepted features](step-4-root-block.md#retaining-negotiated-features)
and [notification field](step-4-root-block.md#retaining-the-pci-notification-field)
must also match at scan entry and publication. The board compares
the [original device words](step-4-root-block.md#retaining-device-limits-before-clipping)
even when the queue or mapping limits hide a change.
The [board scan](step-4-root-block.md#binding-a-scan-to-its-assignment)
retains the original assignment and identity evidence through both
the table handoff and partition selection.
These observations are synthetic. Live PCI access remains open.

The [root partition reader](step-4-root-block.md) selects the Q35
root device separately from the seed, checks partition bounds, splits
reads and verifies completion before supplying filesystem bytes.
[Session setup](step-4-root-block.md#deriving-the-disk-session)
derives geometry and transfer limits from consistent synthetic
configuration words and checks queue readiness. The compiler verified
the allocation bounds and LLVM for the transfer predicate and limit.
One [split queue](step-4-root-block.md#tracking-a-split-queue-request)
now retains each [virtio command](step-4-root-block.md#virtio-read-and-identity-messages)
from an invented identity reply through five reads to preliminary
ext4 geometry. The [logical reader](step-4-root-block.md#completing-a-logical-read)
accepts one ext4 request and schedules both transfers. A short
final completion or cancellation withholds the whole record.
The [combined handoff](step-4-root-block.md#collecting-a-report-and-its-port)
checks the same selection for the report and the returned port.
The [descriptor encoder](step-4-root-block.md#encoding-direct-block-descriptors)
selects each header or reply span and encodes length, flags and link
while keeping device references private to the provider.
The [available ring](step-4-root-block.md#encoding-the-available-ring)
uses the same order to choose the head slot and next index bytes.
The [used ring check](step-4-root-block.md#checking-the-used-ring-bytes)
selects the entry after index progress and checks every byte before
allowing a separate return of the payload.
The [two-transfer check](step-4-root-block.md#checking-both-transfers-of-a-logical-read)
rejects the old slot after progress and preserves the second request
for recovery without releasing the first part.
The [combined transfer](step-4-root-block.md#submitting-the-three-transfer-receipts-together)
accepts the original ring bytes and preserves all three receipt tokens.
The [Q35 comparison](step-4-root-block.md#using-ring-fields-from-identity-to-inode-2)
checks synthetic used fields for all 39 submissions from identity
to inode 2 and rejects the previous slot on the last read.
The [systems model](step-4-root-block.md#checking-dma-fields-against-buffer-declarations)
checks integer fields and full reference spans against declared DMA
buffer sizes and alignment while retaining the sealed entropy profile.
The [block requests](step-4-root-block.md#sizing-the-header-and-reply)
reserve space for the final status byte on every transfer.
The [provider receipt check](step-4-root-block.md#checking-the-buffer-receipt)
withholds header and status stores on stale requests or conflicting labels.
The [descriptor binding](step-4-root-block.md#binding-a-direct-descriptor)
and available stores use the same receipt and chain as the byte encoder.
The [Q35 installation](step-4-root-block.md#checking-the-installation-through-inode-2)
selects the original control buffers through the superblock and
inode reads. Changing the queue bounds withholds all three proposals.
The [construction phase](step-4-root-block.md#confirming-each-queue-operation)
checks each operation from CPU access through index visibility
and retains the drain key even on failure after the index store.
The [split reader](step-4-root-block.md#building-both-parts-of-a-split-read)
applies that sequence twice and withholds the first part on failure
or cancellation of the second.
The [notification decision](step-4-root-block.md#resolving-notification-after-publication)
checks synthetic suppression flags after publication and keeps a
failed notification separate from a completed read.
The [Q35 write check](step-4-root-block.md#selecting-the-q35-notification-write)
compares the PCI function, effective field and queue index before
accepting the provider report.
The [volume comparison](step-4-root-block.md#checking-publication-across-the-partition-boundary)
uses individual confirmations for identity, the last GPT page and
four metadata reads. The table passed both profiles. The inode
case passed both interpreters and hosted `-O0`. The runner reported
signal 15 before a confirmed `-O2` build. Leave the interrupted
case aside. The optimized result and cause remain unknown.
The [ordered completion checks](step-4-root-block.md#collecting-one-submission-in-order)
retain buffer labels from construction through copying the
serial. Aggregate receipts cannot advance that completion.
The [ordered byte reader](step-4-root-block.md#collecting-both-sectors-of-a-read)
keeps that choice across sector boundaries. Failure on the
second copy withholds the entire result.
The [Q35 signal check](step-4-root-block.md#matching-the-q35-interrupt-to-a-wait)
compares the operation number as well as the queue, buffers,
controller and field. The [combined signal](step-4-root-block.md#keeping-the-queue-indication-through-revalidation)
retains queue activity through a synthetic configuration recheck
before the identity request can advance to partition discovery.
Both port and reader require a [configuration receipt](step-4-root-block.md#matching-a-configuration-receipt)
for the pending operation. An ordinary completion cannot advance it.
The [running configuration check](step-4-root-block.md#checking-an-enabled-queue)
requires the exact queue and device fields between two matching
generation bytes. The [PCI projection](step-4-root-block.md#selecting-running-configuration-fields)
withholds the complete sequence if any read falls outside its region
or uses the wrong width. The [Q35 inquiry](step-4-root-block.md#rechecking-the-running-q35-queue)
now checks 13 synthetic reports against the active assignment and
the pending operation before accepting the used ring. Live
configuration changes remain open.
[Ordered shutdown](step-4-root-block.md#retiring-an-ordered-submission)
keeps the original request and all five buffer labels until separate
reset, drain, owner and retirement confirmations. The
[numbered status reads](step-4-root-block.md#distinguishing-reset-reads-from-the-write)
cannot use the write acknowledgement as a result. The
[failed inquiry](step-4-root-block.md#stopping-the-q35-inquiry-after-a-change)
now checks the Q35 reset field through the last buffer release.
The [split reader](step-4-root-block.md#withdrawing-a-split-read)
checks the complete selection before withdrawal and returns the
current sector's cleanup work after failure.
For an [installed reader](step-4-root-block.md#checking-the-installation-during-reader-cleanup)
the owner can also check the original session, budget and control
labels before cancellation and cleanup.
For a [held reply](step-4-root-block.md#rechecking-a-held-reply-before-release)
the transport retains the full byte selection and verifies it
with the current installation before releasing the successor.
After [consuming the report](step-4-root-block.md#keeping-the-port-after-consuming-the-reply)
the owner can keep just the port and its cleanup obligations.
[Q35 startup](step-4-root-block.md#releasing-a-held-lookup-or-file-reply-on-q35)
now derives that selection again from the pending lookup or file
read. The synthetic release checks cover cancelled requests.
The [lookup completion](step-4-root-block.md#returning-a-q35-bitmap-to-the-pending-lookup)
returns the next lookup with the checked handoff. Both interpreter
modes passed. Leave `Q35MountRenewal.test_lookup_completion` paused
after signal 15. The cause and both compiled answers are unknown.
The [file completion](step-4-root-block.md#returning-only-the-selected-bytes-of-a-q35-file)
returns three requested bytes through the mounted read. Both
interpreters passed. Leave `Q35MountRenewal.test_file_completion`
paused after signal 15. The cause and both compiled answers are
unknown. Neither case exercises a live device.
The [pending read check](step-4-root-block.md#rechecking-a-pending-read-when-storage-changes)
now derives the current observation from startup. Hosted cases
cover a pending directory lookup and a refused file grant.
The [granted file check](step-4-root-block.md#rechecking-a-granted-file-at-an-external-node)
now passes both interpreters and hosted `-O0` and `-O2` after
[sharing the block mapping](step-4-root-block.md#sharing-the-block-mapping-across-allocation-groups).
The two earlier optimized builds timed out.
Live queue ownership, reset and device I/O remain open.
The [Q35 identity request](step-4-root-block.md#assigning-the-q35-identity-and-table-reads)
now spends the first ticket of a checked device reservation and keeps
the whole session with the serial through the board decision.
Both saved Linux boots report ext4 at `/dev/vda1`. A [primary GPT scan](step-4-root-block.md#discovering-the-root-partition)
now derives the partition location from supplied blocks. Both 512-byte
and 4096-byte logical blocks led to the same synthetic byte range.
A [bounded discovery attempt](step-4-root-block.md#scheduling-partition-discovery)
now assigns the read tickets, checks the complete page budget and
selects the partition used for the first filesystem request.
The [GPT reservation](step-4-root-block.md#sizing-a-gpt-reservation)
uses the logical block size to count pages before reading the header.
The [startup reservation](step-4-root-block.md#reserving-startup-tickets)
adds the identity request and a filesystem allowance to that bound.
The [saved limit](step-4-root-block.md#preserving-the-filesystem-allowance)
controls both table admission and the cursor returned to the filesystem.
The [GPT request check](step-4-root-block.md#checking-a-table-assignment-during-discovery)
requires the original disk, slot, entry limit and grant before each read.
The [Q35 board](step-4-root-block.md#rechecking-the-queue-during-discovery)
withholds that grant if readiness or the queue binding changes.
The [128-slot comparison](step-4-root-block.md#scanning-128-slots-on-one-queue)
follows 34 reads on the identity port, including the final checksum.
The [next four reads](step-4-root-block.md#from-the-final-gpt-page-to-inode-2)
use the same synthetic queue to verify inode 2 and exhaust the grant.
The [ext4 request check](step-4-root-block.md#checking-the-selection-before-each-read)
requires the original selection throughout inode and group reads.
The [completed scan](step-4-root-block.md#returning-the-remaining-tickets-with-a-partition)
retains the original grant and first unused ticket with that partition.
The [Q35 handoff](step-4-root-block.md#from-one-reservation-to-the-first-ext4-request)
uses the unused part of the identity reservation for ext4 and stops
if the table leaves fewer than four tickets.
The [complete synthetic sequence](step-4-root-block.md#from-q35-identity-to-the-prepared-directory)
reaches inode 2 and all three group descriptors on that queue,
then verifies the original assignment again at release.
Both interpreters followed [the same queue to a file](step-4-root-block.md#looking-up-a-file-on-the-original-queue).
The bounded runner reported signal 15 for its direct child before
confirming a compiled build. The cause and both compiled answers
remain unknown.
The [reusable root session](step-4-root-block.md#reusing-the-prepared-root-for-separate-opens)
retains the directory across lookups and assigns a separate ticket
interval to each reader. A [fresh reservation](step-4-root-block.md#renewing-the-root-ticket-range)
can replace a short tail without repeating the metadata scan.
Both interpreters confirmed [stat and open](step-4-root-block.md#sharing-the-root-between-stat-and-open)
on one scan with independent permission checks and tickets.
Signal 15 interrupted the combined comparison before the first
confirmed build. The cause and both compiled answers remain unknown.
The [initial file read](step-4-root-block.md#reading-the-file-with-the-remaining-lookup-tickets)
uses only the remaining tickets from its own open. A provider window
still requires the description and file version.
Serialization and mount stability remain the responsibility of the owner.
One [compiled application](step-4-root-block.md#from-disk-identity-to-ext4-in-one-application)
now follows the same queue through identification, the scheduled
GPT reads and both ext4 transfers. Only the second transfer supplied
the preliminary geometry. Live discovery, alternate
table recovery and boot from that partition remain open. The [primary
geometry check](step-4-root-block.md#primary-ext4-record) uses invented
extents and records. The [checksum check](step-4-root-block.md#primary-checksum-and-metadata-seed)
retains a metadata seed only when the primary checksum and layout
agree with the delivered record. The [group descriptor check](step-4-root-block.md#ordinary-group-descriptors)
uses that seed, the group number and the exact delivered record.
The [root condition](step-4-root-block.md#checking-the-primary-before-root-preparation)
checks recovery indicators and the supported read-only profile
on the same primary delivery. Journal replay remains unimplemented.
The [inode reader](step-4-root-block.md#selecting-the-root-inode)
checks the selected group's bitmap and table locations, the inode
checksum and the dimensions of inode 2. The [allocation check](step-4-root-block.md#checking-root-allocation)
requires its bit to be set in the verified inode bitmap before both
request and delivery. The [root loader](step-4-root-block.md#loading-the-allocated-root)
schedules these four metadata reads on a pinned partition.
[Root preparation](step-4-root-block.md#preparing-the-root-across-all-groups)
also checks the primary condition, reserves tickets for every group
and rechecks the partition on release. A [delegated open](step-4-root-block.md#opening-a-name-with-the-remaining-root-tickets)
now carries the remaining tickets to a file in another group. This
hosted comparison ends before installing a descriptor. The
[queue comparison](step-4-root-block.md#following-one-queue-to-inode-2)
uses the individual decoders through inode 2. A free inode causes
no fifth transfer. The [ticket comparison](step-4-root-block.md#feeding-queue-reports-to-the-loader)
checks the same inode bytes under different tickets. In the
[complete schedule](step-4-root-block.md#selecting-every-read-on-one-queue)
the loader selects all four reads on one synthetic queue. Moving
the bitmap and table changes the final two sectors as expected.
The [external extent decoder](step-4-root-block.md#checking-external-extent-branches)
checks child ranges and retains their physical exclusions. Inode-only
readers still refuse external maps.
The [complete external walk](step-4-root-block.md#walking-the-complete-external-tree)
checks each child against the inode seed before returning the
initialized runs and occupied ranges.
The [indexed regular-file path](step-4-root-block.md#reading-an-indexed-regular-file)
checks each node's bitmap allocation and carries the lookup and
walk tickets into the direct file cursor. A [scheduled VFS read](step-4-root-block.md#scheduling-an-indexed-vfs-window)
shares that step and consumes one grant for metadata and data.
The [open member scheduler](step-4-root-block.md#keeping-the-open-description-through-the-index-walk)
retains the VFS description and original window until both pieces
are confirmed. A [second read through an alias](step-4-root-block.md#reading-again-from-the-same-verified-map)
uses the verified map and fresh allocation and data tickets.
The [indexed seek comparison](step-4-root-block.md#seeking-on-an-indexed-file-before-reading)
checks the complete map before any data read. The VFS and x86-64
adapter agree on both sparse seek modes and a miss at EOF. Live
cache state remains open. A [completed private read](step-4-root-block.md#keeping-a-verified-map-after-a-private-read)
retains the same map for ELF sizing and subsequent windows.
The [private map comparison](step-4-root-block.md#preparing-a-private-file-before-the-first-read)
checks external nodes before the first read and rechecks both
descriptions before returning either file.
One [read-only ELF row](step-4-root-block.md#reading-a-split-elf-span-from-an-indexed-file)
now drives allocation and two VFS deliveries from that map.
The row and execution decision are supplied. Both interpreter modes
passed. Both compiled results remain open after signal 15.
The [indexed ELF inspection](step-4-root-block.md#decoding-the-main-elf-table-through-an-indexed-file)
now derives a read-only row from a mounted synthetic file. The
prefix exhausted its grant. The table obtained two more block
tickets on the same description. Both interpreter modes and the
hosted unoptimized result passed. Optimized compilation exceeded
the 60-second deadline.
The [group interval check](step-4-root-block.md#reserving-group-headers)
accounts for sparse and dense backup reservations. Multiple flexible
groups require more than the first descriptor before a data read.

The [descriptor scan](step-4-root-block.md#accounting-for-movable-group-metadata)
now reserves movable metadata and every group header before
declaring the synthetic volume layout complete.

A [single root block](step-4-root-block.md#reading-a-root-block-in-another-group)
now yields checked names from the short final group. Its allocation
bitmap was in group zero. The [continuing walk](step-4-root-block.md#crossing-groups-during-a-directory-walk)
also switches allocation maps within one contiguous extent and
publishes the listing only after both blocks pass. The
[inode bitmap request](step-4-root-block.md#finding-the-inode-bitmap-across-groups)
now uses the retained descriptor for the inode's group. A
[lookup in a completed listing](step-4-root-block.md#looking-up-an-inode-in-another-group)
also checks that bitmap before exposing the target slot. The
[exact search](step-4-root-block.md#searching-the-grouped-root-by-name)
supports a single plain leaf even where listing would require hash
cookies. The [component loader](step-4-root-block.md#loading-a-component-across-groups)
requests the target group's inode bitmap and slot separately. A
[regular file read](step-4-root-block.md#reading-data-with-a-complete-group-scan)
can then use the physical data group's bitmap on the same scan.
The [sparse range projection](step-4-root-block.md#finding-sparse-ranges-across-groups)
uses the same leaf after checking the open and cache observation.
A [second grouped read](step-4-root-block.md#reading-a-grouped-file-again)
retains the map and remaining grant and rechecks allocation.
The [grouped open map](step-4-root-block.md#preparing-a-grouped-file-map-before-reading)
can also supply the ranges before the first read. The
[shared scan](step-4-root-block.md#sharing-a-completed-group-scan)
and [retained inode bitmap](step-4-root-block.md#sharing-checked-inode-bitmaps)
now pass all five grouped map comparisons in both interpreter modes
and both hosted x86-64 compiler profiles.
The [first read from a grouped open](step-4-root-block.md#starting-a-grouped-read-from-an-open-file)
can also start without preparing a separate map. It keeps the
description and interval through collection.
The [external file reader](step-4-root-block.md#following-external-extents-across-groups)
checks each index node and data block against the descriptor for
its physical group. With [the selected member](step-4-root-block.md#keeping-the-selected-member-with-the-inode)
retained by the target, the local index binding comparison now
passes both interpreter modes and both hosted profiles.
A [delegated open at the grouped root](step-4-root-block.md#opening-a-file-at-the-grouped-root)
now retains the request through the inode bitmap and slot reads.
A [grouped metadata query](step-4-root-block.md#reading-metadata-at-the-grouped-root)
can return a regular file's attributes or a confirmed miss. A
separate private grant allows a direct read of the synthetic
file. The [private storage owner](step-4-root-block.md#reserving-tickets-after-a-grouped-lookup)
checks both readers' lookup tickets, preserves the file across
renewal and uses its retained map for a second read. A
[program search at the grouped root](step-4-root-block.md#starting-a-program-search-at-the-grouped-root)
can receive a namespace delegation and select the checked file
or report a missing name. The [grouped VFS read](step-4-root-block.md#reading-a-grouped-program-file-through-the-vfs)
retains the original 256-byte ticket and returns the five bytes
of the synthetic file through release. A [grouped child search](step-4-root-block.md#following-a-directory-across-groups)
now reads `bin/sh` across groups and retains the parent’s block
reservations and earlier tickets. [Delegated open and stat](step-4-root-block.md#checking-delegated-paths-across-groups)
retain the exact request across that descent. The two-directory
stat case and the [nested program binding](step-4-root-block.md#binding-a-program-below-a-grouped-directory)
passed both interpreters. Each run ended with signal 15 before
confirmation of the first compiled build. Both compiled results
for each case remain open. The nested VFS read and two grouped
root controls did not run in that batch. The separate local
`Ext4PathStat.test_program_file` regression passed both
interpreters. Both compiled results remain open after signal 15.

[Grouped relative links](step-4-root-block.md#following-relative-links-across-groups)
now reuse the containing directory and require a new bitmap
for the replacement. Both interpreter modes resolved `bin//sh`
to `bin/busybox` for open and stat. In each comparison the
bounded runner reported signal 15 for its direct child before
confirming the first compiled build. Both compiled results
remain open for each case. Four grouped boundary cases and two
local regressions passed both interpreters and hosted profiles.

A [grouped listing](step-4-root-block.md#retaining-directory-attributes-across-groups)
can open the scanned mount or a selected child and report
the attributes of that directory. Five synthetic cases and four
regressions passed both interpreters and hosted x86-64 profiles.
Live descriptor and device checks remain open.

An [absolute link to a scanned mount](step-4-root-block.md#restarting-at-a-scanned-root-after-an-absolute-link)
can restart an open or metadata search with a new root grant
and both sets of ticket exclusions. Five synthetic cases and
three local regressions passed in all four modes. The grouped
cases supply the namespace decisions directly.

A [program search across scanned mounts](step-4-root-block.md#restarting-a-program-search-at-a-scanned-root)
retains the original caller, spelling and initial allowance.
The destination needs a fresh grant and a smaller remaining
allowance. Four cases with synthetic namespace decisions and
one local interpreter lookup passed in all four modes.

The [two-mount program lookup](step-4-root-block.md#acquiring-a-program-through-a-second-mount)
now uses the namespace for both decisions. The VFS binding
passed all four modes. Both interpreter modes confirmed the
clipped read and release. The runner reported signal 15 for
its direct child before confirming the first compiled build
of the read case. The cause and both compiled answers remain
unknown.

A [terminal scanned mount](step-4-root-block.md#reading-the-scanned-mount-itself)
can supply root attributes without an open or listing. Five
cases and four regressions passed in both interpreter modes
and both hosted x86-64 profiles.

The [scanned mount stat checks](step-4-root-block.md#delivering-a-scanned-mount-stat-record)
now cover direct lookup and an absolute link from a second
mount. Both cases passed in all four modes, including the
exact 144-byte x86-64 record. The copy receipts are synthetic.

The [direct directory index check](step-4-root-block.md#checking-a-direct-directory-index)
verifies both leading entries and the complete leaf table,
including its own checksum. Eight synthetic cases passed in
both interpreter modes and both hosted x86-64 profiles.

An [exact indexed search](step-4-root-block.md#searching-all-directly-indexed-leaves)
checks every leaf before returning one match or miss. Ten
synthetic cases and seven regressions passed in all four modes.
Hash placement and indexed cookies remain open.

A [delegated metadata request through an indexed child](step-4-root-block.md#crossing-groups-through-an-indexed-child)
and the plain child regression passed all four modes. Both
interpreters confirmed the indexed open and file read. The
runner reported signal 15 for its direct child before confirming
the first compiled build. The cause and compiled answers are
unknown. The parent and seed refusal cases did not run.

The [indexed directory metadata checks](step-4-root-block.md#reading-indexed-directory-attributes)
use the checked inode and volume without reading directory
pages. Six new cases and seven regressions passed in all four
modes. This leaves indexed iteration and live delivery open.

The [interior index checks](step-4-root-block.md#checking-one-interior-directory-level)
cover a depth-one root, inherited boundaries and disjoint
child pointers. Five cases and ten regressions passed in both
interpreters and both hosted x86-64 profiles.

The [one-level indexed walk](step-4-root-block.md#searching-through-interior-directory-blocks)
can now find a name even when its leaf precedes its parent
in the directory file. Ten hosted cases passed in all four
modes, including refusal of a checksummed but unreferenced
leaf. Deeper indexes and live directory reads remain open.

For [stat through a late interior block](step-4-root-block.md#returning-stat-through-a-late-interior-block),
both interpreters confirmed all 144 bytes and the refusal cases.
The runner reported signal 15 for its direct child before
confirming the first compiled build. The cause and both compiled
results are unknown. Leave that comparison paused.

The [root block reader](step-4-root-block.md#mapping-root-data)
checks inode-resident extents and group zero allocation before
accepting one full synthetic directory block. The [directory reader](step-4-root-block.md#checking-the-first-directory-block)
checks the first linear root block and retains its origin with the
names. The [linear walk](step-4-root-block.md#walking-the-linear-root)
keeps the same root for successive blocks and supplies a listing
only at EOF. [Ordinary root lookup](step-4-root-block.md#looking-up-a-root-member)
distinguishes a missing component from an unavailable lookup and
verifies an allocated target in the same group. The inode mode
supplies its type. A [child directory walk](step-4-root-block.md#walking-below-the-root)
checks the traversal grant, the current and parent inode numbers,
visited directories, reserved ranges and all previous tickets. The
synthetic `bin/shell` example reaches the second component's inode request.
An [exact search](step-4-root-block.md#searching-for-one-name) can
select one component in a plain directory even when listing it would
require hash cookies. A search result supplies no listing or second lookup.
The [component loader](step-4-root-block.md#scheduling-one-pathname-component)
selects each bitmap, directory block and inode slot within the owner's
ticket and capacity limits. Only a completed miss can retain a missing
open request. A granted child search continues with the parent's ticket
history and supplies a checked target for `bin/shell`.
The [delegated continuation](step-4-root-block.md#continuing-a-delegated-component)
keeps the original request and remaining read grant across a directory.
A relative link changes the request and consumes one expansion.
Only a matching grant for that new request can authorize descent.
An absolute link hands the text and unconsumed suffix to the namespace.
The [single queue comparison](step-4-root-block.md#following-the-queue-to-a-name)
uses the [full loader and search together](step-4-root-block.md#hosted-compiler-resources)
and follows 21 synthetic transfers to the inode request for `bin`.
A missing name and an invalid directory checksum give separate answers.
The [22nd transfer](step-4-root-block.md#reading-the-selected-inode)
supplies the selected inode. The reader rejects a record checksummed
for another allocated slot. [Moving the table](step-4-root-block.md#moving-the-inode-table)
changes both inode requests. The same bytes at the old offset no
longer supply a target. These hosted checks use invented sectors.
The [regular file comparison](step-4-root-block.md#following-a-regular-file-open-on-the-same-queue)
follows the same port to a verified `shell` inode. Offering a backing
for the open requires the separate grant for that file.
The [descriptor check](step-4-root-block.md#installing-a-descriptor-after-the-queue-lookup)
first checks the mount request separately. The combined caller
resolves `/disk/shell`, installs descriptor 4 and selects five bytes
in both interpreter modes and both hosted compiler profiles.
The [1 KiB block case](step-4-root-block.md#reading-through-the-installed-descriptor)
follows 14 transfers through a five-byte read and EOF, including
in the combined pathname comparison. A mismatched copy receipt leaves
the first five bytes available at offset zero.
The [ext4 file loader](step-4-root-block.md#scheduling-a-file-window)
retains the selection through partial reports and checks the accepted
piece and remaining VFS window before reading a second block.
The [VFS proposal](step-4-source-descriptors.md#waiting-for-the-storage-provider)
keeps the original description and window with the accepted bytes.
An [ext4 confirmation](step-4-root-block.md#confirming-a-piece-on-the-same-open)
is required before the VFS continues the read or offers a transfer.
The [next request on the same open](step-4-root-block.md#starting-the-next-read-on-the-same-open)
uses the unused tickets from the completed load and checks allocation
again even for the same block.
The [two-read queue case](step-4-root-block.md#reading-twice-through-one-descriptor)
uses the same descriptor for `abc`, the short read `de` and EOF.
The [positional read](step-4-root-block.md#reading-across-two-blocks-on-one-queue)
follows 18 transfers across two extents. It returns seven bytes
at offset 1021 and leaves the next sequential request at zero.
The [arithmetic seek checks](step-4-source-descriptors.md#seeking-in-a-file-supplied-on-demand)
use the size at open and share position across aliases. They cover
reads after a move, signed limits and stale references. An [end-relative
seek on the same queue](step-4-root-block.md#seeking-before-the-two-block-read)
selects offset 1021. An ordinary seven-byte read then leaves just the
last byte at 1028. The [data map](step-4-root-block.md#deriving-logical-data-ranges)
uses the open inode, checks the grant and clips initialized runs at EOF.
The [descriptor searches](step-4-source-descriptors.md#searching-for-data-and-holes)
distinguish a missing map from a confirmed `ENXIO` and publish the
position across aliases only on a matching decision. The [queue
comparison](step-4-root-block.md#following-sparse-seeks-on-one-queue)
follows an unwritten block and a gap to five bytes at 2048. Live
cache tracking and native sparse seeks remain open.
The [open inode comparison](step-4-root-block.md#observing-an-open-inode)
distinguishes allocated sectors, byte length and preferred I/O size.
It also checks ownership and all three file times on a stable view.
The [descriptor owner](step-4-source-descriptors.md#observing-regular-file-attributes-through-an-alias)
checks the live alias, inode view and mount confirmation together.
The [queue comparisons](step-4-root-block.md#from-a-pathname-to-a-stat-record)
match all 144 bytes for pathname `newfstatat`, empty-name `newfstatat`
and `fstat` after ten synthetic submissions per caller. The pathname
case needs no descriptor table. The other caller retains offset zero.
The [slot decision](step-4-source-descriptors.md#checking-a-missing-slot-before-stat-delivery)
distinguishes a confirmed `EBADF` from a stale response and checks
capacity only for a complete live record.
The [empty-name comparison](step-4-source-descriptors.md#observing-a-regular-file-with-an-empty-name)
checks mounted regular files through `newfstatat` and refuses
crossed alias replies. A regular file cannot be a relative base.
An [independent stat lookup](step-4-root-block.md#looking-up-a-stat-request-without-opening-the-file)
retains the request through two directory searches without proposing
a descriptor.
The [regular file observation](step-4-root-block.md#completing-a-stat-search)
checks path and descriptor agreement, confirmed misses and a
trailing separator on a regular file.
The [directory member](step-4-root-block.md#observing-a-directory-member)
keeps its type through the mount decision. A terminal separator
needs no directory listing. A remaining component requires resolution.
The [directory record](step-4-root-block.md#from-a-directory-name-to-a-stat-record)
matches all 144 bytes for `/disk/bin///` after ten synthetic submissions.
The [final no-follow selection](step-4-root-block.md#observing-a-short-link)
reports the link's own inode and byte length even if its target
is missing or the expansion allowance is zero.
The [queue comparison](step-4-root-block.md#from-a-short-link-to-a-stat-record)
checks the 144-byte record for `/bin/sh` with both `lstat` and
`newfstatat`. The target inode is absent from the deliveries.
The [relative stat walk](step-4-root-block.md#following-a-relative-link-during-stat)
restarts at the verified parent with one fewer expansion. The
destination requires its own permission and matching request.
The [followed queue lookup](step-4-root-block.md#from-a-followed-link-to-a-stat-record)
checks inode 11 for `busybox` after fifteen synthetic submissions.
The no-follow call ends at link inode 13 after ten.
The [namespace restart](step-4-root-block.md#returning-to-the-namespace-during-stat)
can cross mounts through an absolute target while preserving the
original view, follow choice and remaining expansion count.
The [ext4 continuation](step-4-root-block.md#returning-an-ext4-stat-link-to-the-namespace)
keeps link text separate from the remaining bytes. A new search
requires the destination grant and excludes reads from both walks.
The [combined stat comparison](step-4-root-block.md#following-an-absolute-link-across-mounts-during-stat)
uses mounts 7 and 8 of one synthetic volume and follows an
intermediate link with final following disabled.
The [paired queue callers](step-4-root-block.md#comparing-absolute-and-relative-targets-on-one-queue)
compare the full target record after resolving `busybox` and
`/bin/busybox` through the same namespace.
The [mounted root](step-4-root-block.md#observing-the-mounted-root)
uses the retained inode 2 with a separate confirmation of the
selected mount. No directory listing or further read is needed.
The [queue caller](step-4-root-block.md#from-a-mount-name-to-a-stat-record)
checks the four selectors and the full `/disk/` record after five
synthetic submissions. A child request cannot use that reply.
An [opened directory](step-4-root-block.md#observing-an-open-directory)
retains its own checked inode and listing. The directory owner
compares the selected reference and all rows before the mount
confirms the visible fields.
The [directory descriptor](step-4-root-block.md#metadata-through-a-directory-descriptor)
uses those fields for `fstat` and empty-name `newfstatat`. The
child case keeps the next directory entry after the first page.
The [initial storage request](step-4-source-descriptors.md#starting-a-read-on-the-right-open-description)
identifies the live open description. The [retained file](step-4-root-block.md#retaining-the-opened-file-for-a-read)
supplies the checked inode for that description. A different open
of the same file cannot start its loader.
The [installation check](step-4-source-descriptors.md#confirming-a-new-file-description)
requires the full proposed table and matching first acquisition.
With [two opens of the same sparse inode](step-4-root-block.md#opening-the-same-sparse-inode-twice),
the second description assembled a five-byte offer across a hole
and an unwritten extent without a storage request.
The [child directory read](step-4-root-block.md#reading-through-a-child-directory-on-one-queue)
follows 19 transfers for `/disk/bin//shell`, installs descriptor 4
and offers `abcde`. With [whole union joins](step-4-root-block.md#joining-whole-hosted-unions),
the same application also checks the rejected copy, the next request
at offset zero and the successful copy through EOF. Both interpreter
modes and the hosted x86-64 results at `-O0` and `-O2` passed.
The [longer retry](step-4-root-block.md#retrying-a-child-read-after-a-failed-copy)
starts four more transfers on the same queue after rejecting the first
receipt. With the [revised sector selection](step-4-root-block.md#selecting-bytes-from-a-sector),
the 23-submission delegated retry and 18-submission root retry both
passed both interpreter modes and the hosted x86-64 checks at `-O0`
and `-O2`. With [smaller checked expressions](step-4-root-block.md#storing-custom-generator-metadata-with-its-traversal),
the 23-submission full pathname retry also passed both interpreter
modes, both hosted builds, the artifact checks and both results.
The same description retries at offset zero, rechecks allocation,
reads `abcde` again, accepts the matching receipt and reaches EOF.
Live storage and a mounted root remain open.
The [short link reader](step-4-root-block.md#reading-a-short-symbolic-link)
keeps that path separate from the text in the inode. It checks the
mount, suffix and inode grant before replying to a delegated link read.
The [delegated open](step-4-root-block.md#opening-an-ext4-member)
can use one ordinary name from a final relative link to continue in
the containing directory. The synthetic `/bin/sh` open selects
`busybox` under a separate grant and returns descriptor 0. The
[first read](step-4-root-block.md#reading-the-target-of-a-relative-link)
rejects both earlier inode tickets and offers the five text bytes
`hello`. The [remaining alias](step-4-root-block.md#reading-through-the-surviving-alias)
reads `ell` at offset 1 after the original slot closes.
With [one synthetic queue and inherited descriptors](step-4-root-block.md#following-a-relative-link-on-one-queue),
the same `/bin/sh` request rechecks the directory for `busybox`.
The 15-submission open rejects stale grants. The 19-submission read
returns `hello` through descriptor 4 and reaches EOF. Both interpreter
modes and the hosted x86-64 checks at `-O0` and `-O2` passed. No
program was run from that file. A [pathname from the VFS](step-4-root-block.md#searching-from-a-delegated-pathname)
now supplies successive names to the root and child directory search.
The synthetic `/disk/bin//shell` comparison reaches the same descriptor
through two directory grants and a final regular-file decision.
For [a missing component](step-4-root-block.md#confirming-a-missing-component)
the read-only owner can return `ENOENT` without consuming a descriptor.
The search must finish under the same request and proposal.
[Directory opens](step-4-root-block.md#opening-a-directory-on-the-mount)
can use a complete linear listing from the mount itself or a selected
child. The x86-64 comparison retains the inherited streams and
executable and opens the directory at descriptor 4. Hash-ordered
iteration and a live mount still require qualification.
[Absolute links](step-4-root-block.md#resuming-at-the-process-root)
stored in a verified inode can return the walk to the original
namespace root. In the hosted `/disk/shell//sh` case, the link
to `/disk/bin` leaves `bin//sh` on the same mount and the next
search selects `bin`. Scoped roots, parent traversal across mounts
and other link storage representations remain open.
[Regular file reads](step-4-root-block.md#reading-a-regular-file)
clip each piece to the request, block and file size. Holes and unwritten
extents supply zeros. Initialized data requires a new bitmap check and a
matching block reply. The [VFS range owner](step-4-root-block.md#delivering-a-regular-file-read)
checks the supplied read grant and collects a bounded result.
The [descriptor path](step-4-source-descriptors.md#reading-a-regular-root-member-through-a-descriptor)
requires both an exact byte receipt and the matching target result
before advancing an alias. Live permission
checks, user copies, stable media, indexed directory iteration,
external directory extent nodes, multi-group path traversal, live
partition discovery, queue operation, full filesystem validation
and a live root mount remain open.

The [ELF interpreter decision](step-4-elf-interpreter.md) now reads
the table fields, program entries and selected name from one retained
immutable file version. The [fixed cases](tools/device-tree/README.md#check-the-interpreter-name-in-program-metadata)
keep both aliases at the original position. The [local lookup](step-4-elf-interpreter.md#resolving-the-interpreter-name)
now follows links in a frozen process namespace and checks a separate
execution decision for the selected file. The [first interpreter read](step-4-elf-interpreter.md#holding-the-selected-file)
uses a separate private reference and preserves the main file position.
The [next check](step-4-elf-interpreter.md#checking-the-interpreter-table)
orders the main file result before the interpreter format checks
and reads the complete requested table on the same reference.
The [initial reader identities](step-4-elf-interpreter.md#checking-reader-identities-before-the-first-metadata-read)
can now come from the pending prefix or interpreter header and the
current approval and idle keys before the tables are available.
Each [metadata ticket](step-4-elf-interpreter.md#checking-the-five-metadata-requests-against-the-readers)
can carry fresh versions for storage between reads.
The [metadata reservation](step-4-root-block.md#reserving-one-metadata-window)
keeps the original request when counting a shorter read. Both
interpreter modes passed. Both compiled results for the corrected
comparison remain open after signal 15.
The [combined records](step-4-elf-interpreter.md#retaining-both-program-tables)
now derive the main result and stack declaration from the accepted
table. The native x86-64 kernel reads no GNU property payload. An
explicit executable stack request stays outside the supported profile.
The [prefix and file checks](step-4-elf-interpreter.md#checking-the-main-prefix-and-file-types)
now start at the initial main read and retain both file types and
unrelocated entries with the tables. The [load calculations](step-4-elf-interpreter.md#checking-load-intervals)
preserve file and memory intervals, zero tails, entry coverage and
table translations for each file. The [placement policy](step-4-elf-interpreter.md#checking-proposed-positions)
checks final page positions against occupied ranges and retains
both the main and initial entry observations. The [ordinary auxiliary
vector](step-4-elf-interpreter.md#retaining-the-native-auxiliary-vector)
connects those observations to the procfs snapshot offer for the same
image. The [entry calculation](step-4-elf-interpreter.md#planning-the-ordinary-entry-stack)
now derives the payload locations and the saved bytes from one copy.
The [word encoder](step-4-elf-interpreter.md#encoding-the-initial-words)
selects and encodes the initial slots one page at a time.
The [stack page builder](step-4-elf-interpreter.md#constructing-initial-stack-pages)
combines those bytes with the saved vector, payloads and zero padding.
The [stack handoff](step-4-runtime-environments.md#rechecking-the-stack-at-approval)
checks capacity before the first page and all contents again before
descriptor approval. A changed filename terminator after confirmation
left the original process and descriptor intact.
The [ordinary replacement](step-4-runtime-environments.md#replacing-an-ordinary-program)
checks stack-dependent input limits, changes the main file and
descriptor table together, then waits for startup confirmation
before offering the saved vector to procfs. These are hosted
comparisons on synthetic observations. [Main file lookup](step-4-runtime-environments.md#looking-up-the-main-executable)
now carries the caller and original spelling through local link
traversal to a proposed execution check. A [mounted search](step-4-runtime-environments.md#continuing-a-program-search-at-a-mount)
can resume through a link on the same permission snapshot and
link budget. Its [error reply](step-4-runtime-environments.md#returning-a-mounted-search-error)
must identify both the original search and the current delegation.
The [ext4 walk](step-4-runtime-environments.md#returning-an-ext4-search-error)
retains that request from the first directory read through a missing
component, a regular file before a separator or an exhausted link.
The [mount confirmation](step-4-runtime-environments.md#selecting-the-mounted-member)
maps verified storage metadata to an object number disjoint from
the local namespace. [Startup](step-4-runtime-environments.md#completing-the-admitted-search)
can use that number and the original name to request an execution
decision for the same running image after the handoff. On the
[synthetic queue](step-4-root-block.md#from-a-program-name-to-a-permission-request),
the request keeps `/bin/sh` when the selected inode belongs to `busybox`.
The [private reference](step-4-runtime-environments.md#acquiring-the-mounted-program)
can carry an approved selection into the input request while keeping
the storage view separate from the VFS identity.
Its [positional windows](step-4-runtime-environments.md#reading-a-private-mounted-window)
return the requested ticket and complete bytes only after the
provider confirms each piece. EOF needs no storage request.
The [mounted prefix comparison](step-4-runtime-environments.md#checking-the-first-bytes-of-a-mounted-program)
follows argument copying and both policy decisions through the
ELF handler's decline of a five-byte text file.
One [main inspection](step-4-elf-interpreter.md#keeping-the-main-inspection-together)
now carries the prefix approval through the table and optional
interpreter name. It checks overlapping bytes before lookup.
A [missing interpreter on ext4](step-4-elf-interpreter.md#looking-up-a-missing-interpreter-on-ext4)
returns a search error bound to the main description.
The [relative link](step-4-elf-interpreter.md#following-an-interpreter-link-on-ext4)
keeps that identity through a second directory search. An
[absolute link](step-4-elf-interpreter.md#returning-an-absolute-interpreter-link-to-the-process-root)
returns to the process root before the new member is selected.
The [paired inspection](step-4-elf-interpreter.md#continuing-inspection-with-the-interpreter)
checks the selected name before requesting the second header and
keeps the original main records through the interpreter table.
When [two descriptions select one object](step-4-elf-interpreter.md#checking-two-descriptions-of-one-object),
the interpreter must agree with all overlapping main reads, including
the raw name field.
The [ext4 reader](step-4-root-block.md#reading-a-private-program-from-the-completed-search)
can use the retained lookup and a private grant to serve that
window without installing a descriptor.
The [storage acquisition](step-4-root-block.md#acquiring-storage-from-the-program-search)
compares the retained search, idle VFS reader and storage grant
before reading five bytes of text.
The [19-submission queue comparison](step-4-root-block.md#from-the-program-search-to-the-first-file-bytes)
connects the original name, mount, input copy, inspection, private
read and release. It uses text bytes and simulated owner reports.
The [mounted interpreter reference](step-4-elf-interpreter.md#retaining-a-mounted-interpreter)
checks the live main file, selected member and separate owner grant
before acquiring a second private description.
Its [private reads](step-4-elf-interpreter.md#reading-the-mounted-interpreter)
retain the selection and ticket through a short transfer and reject
replies for the original description.
The [VFS reader selection](step-4-elf-interpreter.md#choosing-the-private-reader)
keeps both references together. A single ticket picks the description
even when both names refer to the same file.
Each idle [private description](step-4-elf-interpreter.md#keeping-the-mount-selection-with-a-private-reader)
retains the original search and the final mount query with its storage view.
The [attachment step](step-4-elf-interpreter.md#attaching-to-the-completed-name-read)
acquires the interpreter from the completed main window and its exact
answer, so the owner can discard earlier reader states.
The [combined comparison](step-4-elf-interpreter.md#checking-both-files-through-a-mount)
follows two links and five reads from the submitted name through
both file tables. Both inspection states now supply the read requests.
The metadata case has no load segments. Two further cases use the
same handoff for read-only intervals and their contents.
The [ext4 comparison](step-4-root-block.md#reading-two-interpreter-windows-on-ext4)
separately checks delivery of two interpreter windows, including
fresh allocation checks when both use the same data block.
The [ELF and storage comparison](step-4-root-block.md#reading-the-interpreter-selected-by-the-main-file)
now feeds all five VFS replies back to the reader in one caller.
The main file uses supplied bytes. The completed name read selects
the interpreter on ext4. Both metadata windows come from the selected
inode. The version check sees both files until the references close.
The combined case passed both interpreter modes and both hosted
compiler profiles.
The [single volume comparison](step-4-root-block.md#reading-both-files-on-one-volume)
starts at admission of `/tmp/app`. It obtains all five windows from
two distinct ext4 inodes. The interpreter name returned by the first
file selects `/tmp/shell` on the same mount. Both interpreter modes
and hosted x86-64 builds and results at `-O0` and `-O2` passed.
Both files contain only ELF metadata and the caller supplies the
block replies.
The [second case](step-4-root-block.md#returning-both-load-inputs-from-one-volume)
includes a read-only load row in each file. It checks both pinned
views against the exhausted grants before returning the two rows.
The [content case](step-4-root-block.md#reading-both-segments-after-grant-renewal)
supplies those two rows and the five metadata requests. After
renewal it checks both file reads and a 113-byte zero tail against
the placement. The [combined case](step-4-root-block.md#using-the-same-plan-to-size-and-read)
connects both inspections to those content checks. Both callers
use the plan's [stored spans](step-4-elf-interpreter.md#returning-the-initial-file-spans)
and [retained block maps](step-4-root-block.md#sizing-grants-for-all-stored-spans)
to share four tickets
between two whole-file reads. A shortage or conflict withholds both files.
Both interpreter modes, the separate LLVM text checks at `-O0`
and `-O2` and the hosted x86-64 `-O0` executable comparison passed.
The bounded runner reported signal 15 for its direct child before
confirmation of the combined `-O2` executable build. The cause and
optimized result remain open. The separate content case passed
both executable comparisons. These results predate the
[page builder observation](step-4-elf-interpreter.md#sizing-storage-from-the-admitted-page-builder).
The [split-read case](step-4-root-block.md#filling-private-pages-from-an-ext4-file)
checks two private page lists from one ext4 file with supplied
format decisions. It passed both interpreter and compiler modes.
The [reservation decision](step-4-root-block.md#confirming-the-assigned-ticket-range)
reports the exact prefix assigned to both files and checks a supplied
confirmation against the original version order and current views.
The [single-queue check](step-4-root-block.md#matching-both-files-to-one-device)
binds both files and the receipt to one device and media generation.
All four hosted cases passed. Live device pinning, queue serialization
and reservations across devices remain open.
The [driver and page builder](step-4-root-block.md#reserving-the-split-reads-before-page-construction)
now check that reservation together for one file. A stale ticket
proposal and a [receipt for a later media generation](step-4-root-block.md#checking-the-device-before-the-first-private-read)
each withheld the first read. The seven-module comparison passed
both interpreter and compiler modes. The [full image comparison](step-4-root-block.md#rechecking-the-first-ext4-page-at-handoff)
also passed in all four modes. Changing the first byte after the last
confirmation withheld the proposal and filename even with the correct
second page and receipt. A separate [paired-window
refusal](step-4-root-block.md#confirming-the-assigned-ticket-range)
still lacks both compiled results after signal 15.
The [updated split-read caller](step-4-root-block.md#keeping-both-requests-from-the-file-read-to-the-page-receipt)
keeps the VFS and ELF requests through their independent confirmations.
Both interpreter modes passed. Both compiled results for this revision
of `Ext4PrivatePages.test_split` remain open after signal 15.
Live admission, page installation and execution remain open.
The [storage owner](step-4-root-block.md#keeping-storage-between-private-reads)
checks the original VFS ticket across a read clipped at EOF and
carries only unused block tickets to the next window.
The [second grant](step-4-root-block.md#retaining-both-storage-grants)
must be disjoint even from tickets the first file already used.
The storage owner also excludes [both lookup histories](step-4-root-block.md#excluding-both-searches-from-storage-grants)
from each original grant when the second reader joins.
The [renewal check](step-4-root-block.md#renewing-a-grant-without-a-new-lookup)
keeps the original files pinned as storage grants change. It
excludes all earlier intervals, even unused tickets from grants
retired before the second lookup.
The [attachment check](step-4-root-block.md#attaching-a-second-search-to-existing-storage)
ties the interpreter's search and provider to the retained VFS key
and the main file's idle storage before joining the two grants.
The [combined reader](step-4-root-block.md#alternating-the-two-vfs-readers)
alternates two descriptions of one object and checks their actual
VFS requests, ext4 confirmations and returned byte lists together.
A [two-piece read](step-4-root-block.md#completing-one-private-read-across-a-hole)
crosses from stored bytes into a hole under one VFS ticket.
The [same sparse interval](step-4-root-block.md#reading-a-complete-image-interval-across-a-hole)
requires an exact in-file length for the loader while an ordinary
read can stop at EOF.
The [direct metadata comparison](step-4-root-block.md#reading-elf-metadata-from-an-ext4-member)
connects inspection, both private windows and one read-only load
row to the same ext4 file. Release removes the current version.
The [name comparison](step-4-root-block.md#reading-a-name-across-the-prefix-boundary)
reads a name spanning the prefix boundary from an ext4 member.
It stops at the interpreter search request.
The [load inputs](step-4-elf-interpreter.md#checking-the-complete-set-of-files)
keep both current versions in order. A lost interpreter invalidates
the complete set even when the main file is still available.
The [VFS observation](step-4-elf-interpreter.md#observing-all-idle-file-views)
returns the full pinned views in that order only while both readers
are idle. A direct load gets a single view.
The [ext4 comparison](step-4-root-block.md#checking-idle-storage-against-both-file-versions)
withholds the versions if the complete VFS views and all stored
files disagree, even if the object numbers and sizes still match.
The [ELF reader](step-4-elf-interpreter.md#confirming-storage-before-returning-load-inputs)
returns the load inputs only when the storage report agrees with
the current readers and the versions derived from both tables.
The [mounted placement case](step-4-elf-interpreter.md#placing-both-mounted-files)
checks two read-only intervals, including a 114-byte zero tail.
Neither interval qualifies for entry.
The [segment policy](step-4-elf-interpreter.md#checking-segment-contents)
requests bounded pieces in file order. It checks matching byte
observations and a separate zero tail before reporting completion.
The [destination check](step-4-elf-interpreter.md#splitting-work-at-page-boundaries)
also splits stored bytes and zeros at the placed page boundary.
The [resource calculation](step-4-elf-interpreter.md#counting-pages-and-piece-tickets)
counts segment pages, reads and zero pieces without expanding the
declared memory intervals. A short ticket grant stops private page
construction before its first read. The [ticket comparison](step-4-elf-interpreter.md#checking-the-ticket-sum-at-full-word-width)
also passed isolated x86-64 LLVM verification with a 66-bit sum and
a 768-byte temporary storage bound. Freestanding execution remains open.
The [private page check](step-4-elf-interpreter.md#building-private-pages)
compares the whole page, including earlier bytes and zero padding,
before advancing to the next piece.
The [owner report](step-4-elf-interpreter.md#checking-the-final-storage-report)
must cover the original rows, last page and ticket, and usable
stack bounds before the storage handoff.
The [private image owner](step-4-elf-interpreter.md#checking-every-private-page-at-handoff)
also checks page capacity at admission and every observed page at
handoff, including earlier text and zero padding.
The [remaining supply](step-4-elf-interpreter.md#passing-the-remaining-capacity-to-the-stack)
identifies that successor and page size. It accounts separately
for tickets consumed by each piece and slots occupied by file pages.
The [mounted pair](step-4-elf-interpreter.md#checking-both-mounted-segments)
supplies those file pieces through two private readers. The caller
checks 420 logical bytes and withdraws completion on release.
The [freshness comparison](step-4-elf-interpreter.md#rechecking-both-readers)
uses the original tables to recheck the reader keys on every piece.
The [completed plan](step-4-elf-interpreter.md#retaining-the-original-placement)
returns the original layout even when another layout could fit the
same files. Completion cannot confer entry rights.
The [joint reservation check](step-4-elf-interpreter.md#checking-file-and-stack-reservations-together)
excludes all stack pages from both files while retaining the exact
byte window for the target.
The [load session](step-4-elf-interpreter.md#keeping-one-caller-through-all-segment-reads)
binds both files to one caller, successor and copied input. It
withholds the startup proposal until all receipts agree.
The [staging check](step-4-elf-interpreter.md#checking-the-source-before-staging)
retains the confirmed file bytes separately from the owner's observation.
The [owner comparison](step-4-runtime-environments.md#checking-the-current-load-owners)
checks the copied spelling, original decisions and current private
reader keys before returning a caller, successor or file versions.
The [combined reader case](step-4-runtime-environments.md#from-private-reads-to-an-entry-proposal)
checks 4 KiB text and zero pages against a numeric layout through entry planning.
A [changed main page](step-4-runtime-environments.md#rechecking-all-three-file-pages-before-entry),
earlier storage report for the same final file page or changed stack
terminator leaves the original process and marked descriptor intact.
The [stack receives the remaining tickets and slots](step-4-runtime-environments.md#sharing-file-and-stack-capacity)
from the file image. [Every stack operation](step-4-runtime-environments.md#carrying-the-file-delivery-through-every-stack-operation)
requires the original usable window and capacity even when two
different reservations produce the same entry and page keys. It
retains the [file versions and segment rows](step-4-runtime-environments.md#binding-the-file-layout-to-the-stack)
and the [first file ticket and occupied slot count](step-4-runtime-environments.md#retaining-the-original-file-reservation).
The [owner's slot observation](step-4-runtime-environments.md#confirming-the-slot-of-each-page)
must match each file piece and stack page before confirmation.
The [Topal storage action](step-4-runtime-environments.md#writing-and-checking-a-private-slot)
now writes, verifies and erases private page bytes in an ordinary
x86-64 array test. The [file and stack owners](step-4-runtime-environments.md#preparing-words-from-file-and-stack-offers)
derive its shared inputs, prior words and proposed words from
current offers. The [two-slot comparison](step-4-runtime-environments.md#passing-the-file-offers-to-two-storage-slots)
passes typed file offers into the compiled action. The [receipt
reader](step-4-runtime-environments.md#reading-complete-storage-receipts)
checks the header and page for each transfer. Both compiled results
for the synthetic file receipt case remain open after signal 15.
The [hosted exchange](step-4-runtime-environments.md#returning-the-stored-bytes-to-the-loader)
now returns four complete observations and a fresh inventory from
the two arrays to the interpreted file loader. The [stack inventory](step-4-runtime-environments.md#reading-the-stack-inventory-at-approval)
checks every header at handoff and passes the observed bytes to
approval. The [six-slot comparison](step-4-runtime-environments.md#sharing-six-slots-between-two-readers-and-the-stack)
passes the two readers and three stack pages through the same
compiled storage action. The interpreted loader rechecks the
file inventory before each stack transfer and checks all six
pages before returning descriptor approval. The [frame comparison](step-4-runtime-environments.md#comparing-retained-frame-bindings)
checks each first assignment, current grant and page read as data.
The [allocator model](step-4-runtime-environments.md#holding-six-pages-in-the-allocator-model)
holds six distinct frames through approval and releases partial
reservations on exhaustion. The [compiled page action](step-4-runtime-environments.md#writing-a-page-without-a-staging-header)
can write and check a separate header-free payload in a borrowed
array. The [binding action](step-4-runtime-environments.md#retaining-the-first-assignment-in-topal)
keeps the first page ticket, placement and grant in private metadata.
The [paired exchange](step-4-runtime-environments.md#reading-the-separate-page-at-every-transfer)
compares all 22 separate reads with the model and staging records.
Each read now returns the [stored assignment](step-4-runtime-environments.md#reading-the-first-assignment-alongside-each-page)
to the Topal inventory check. The model checks the expected identity
independently. The [withdrawal cases](step-4-runtime-environments.md#retiring-slots-when-an-offer-ends-early)
verify all three stores are clear after an incomplete offer.
The [target check](step-4-runtime-environments.md#checking-each-proposed-target-against-the-frame-owner)
now derives one run per proposed virtual page from the checked
grants. The [inactive space check](step-4-runtime-environments.md#accounting-for-the-complete-inactive-space)
accounts for reported gaps, pinned pages and guards throughout the
application interval. The [six-page handoff](step-4-runtime-environments.md#reading-the-inactive-space-before-descriptor-approval)
requires this check on the model's final walk before descriptor approval.
The [kernel handoff](step-4-runtime-environments.md#checking-one-reservation-across-the-final-handoff)
now checks the walk, frame inventory and requested ranges against
one reservation and its original file and stack counts.
The [construction request](step-4-runtime-environments.md#requesting-construction-before-the-walk)
checks proposed pages, the pinned set and guards before an inactive
space is built. The [model provider](step-4-runtime-environments.md#building-the-inactive-model-from-the-request)
uses that request to build its pages, then returns an independent walk.
The [paired loader](step-4-runtime-environments.md#receiving-page-proposals-from-the-provider)
uses the model provider's first assignments and nonconsecutive grants.
The [file and stack transfers](step-4-runtime-environments.md#carrying-requested-rights-with-each-transfer)
carry the requested application permissions with the original storage facts.
The [model provider](step-4-runtime-environments.md#proposing-pages-from-the-transfer-permissions)
uses those permissions for each proposal and refuses a change on a later piece.
The [compiled binding](step-4-runtime-environments.md#reading-the-original-permissions-from-topal)
retains those rights with the first grant and supplies the proposal on readback.
The [array caller](step-4-runtime-environments.md#retiring-the-original-assignment-on-a-refused-transfer)
keeps the previous ticket for cleanup on a refused continuation.
The [portable decoder](step-4-runtime-environments.md#decoding-the-binding-without-the-represented-page)
checks the observed bytes and reserved width before returning either identity or rights.
The [kernel inventory](step-4-runtime-environments.md#checking-compiled-binding-bytes-through-construction-and-launch)
checks each stored proposal against the independent target before handoff.
The [backing request](step-4-runtime-environments.md#requesting-backing-for-the-next-piece)
keeps the first page ticket separate from the most recent receipt.
The [pending write](step-4-runtime-environments.md#keeping-the-file-request-through-confirmation)
retains the request independently of the observed bytes. Both compiled
answers for each of `ElfImage.test_backing_records` and
`ElfImage.test_write_sequence` remain open.
The [two-slot test](step-4-runtime-environments.md#driving-the-two-slots-from-the-load-plan)
now uses the requested file ranges and backing throughout the exchange.
The [two-reader test](step-4-runtime-environments.md#keeping-both-readers-requests-through-storage)
also keeps the original requests and rejects an early zero-fill receipt
even when the preceding page has identical bytes.
The [VFS image window](step-4-elf-interpreter.md#keeping-a-single-image-ticket-through-partial-reads)
keeps the original ticket while a provider delivers several pieces,
without issuing a second initial request or exposing partial bytes.
The [file inventory request](step-4-runtime-environments.md#requesting-the-occupied-file-slots)
uses the original reservation, occupied slot count and retained page
width. The owner checks fresh records with the same live image.
The [two-slot comparison](step-4-runtime-environments.md#waiting-for-the-file-inventory-request)
withholds both final observations on a missing, short or mismatched
request and checks that both arrays are cleared.
The [final request](step-4-runtime-environments.md#using-only-the-confirmed-stack-pages)
takes counts and ranges from the completed stack even when the
reservation includes an unused page.
The [x86-64 owner](step-4-runtime-environments.md#checking-the-inventory-before-construction-on-x86-64)
now checks the whole file and stack inventory before issuing the
construction requirements and again at launch.
The [descriptor owner](step-4-runtime-environments.md#keeping-the-construction-through-startup)
retains the construction across commit and startup so a late receipt
from an earlier attempt cannot publish the executable.
The [paired check](step-4-runtime-environments.md#applying-the-checked-handoff-to-the-descriptor-table)
now follows the verified image through descriptor release, startup
confirmation and comparison of the saved auxiliary vector.
The [startup adapter](step-4-runtime-environments.md#retaining-the-entry-from-the-approved-stack)
now derives the file boundary from the plan and keeps the accepted
instruction position, stack position and auxiliary bytes together.
The [process owner](step-4-runtime-environments.md#publishing-the-saved-vector-with-the-executable)
requires both positions at confirmation and publishes only the
vector retained through the matching descriptor commit.
The [paired exchange](step-4-runtime-environments.md#checking-the-launch-request-from-the-paired-loader)
now checks those positions and reads the saved vector directly
from the confirmed process.
The [ordinary procfs reads](step-4-proc-directory.md#reading-the-ordinary-vector-across-launches)
return all 384 bytes in one logical read and retain an earlier
description's position across a later launch.
The freestanding provider still needs to bind and verify
actual frames, install the pages and start a live process.
The [requested access ranges](step-4-elf-interpreter.md#computing-the-requested-access-at-entry)
cover the complete memory extent of each load and the occupied
stack. [Descriptor approval](step-4-runtime-environments.md#checking-access-before-descriptor-approval)
requires the exact observed ranges after the last stack confirmation.
The [storage comparison](step-4-runtime-environments.md#checking-the-slots-behind-each-range)
also checks that the original file and stack slots cover those
ranges exactly, even when the owner reports a range in several parts.
Physical installation and protection remain unverified.
The [next action](step-4-elf-interpreter.md#choosing-the-next-private-image-action)
distinguishes a read, a zero fill, a pending confirmation, the final
storage check and two failure states. The [image owner](step-4-elf-interpreter.md#keeping-zero-fills-out-of-the-reader)
returns the ordered versions with each file ticket and stages
zero fills locally. The [private reader](step-4-elf-interpreter.md#checking-the-file-set-before-each-image-read)
checks both file versions and requires the entire interval to fit
before requesting any bytes. The [revised failure cases](step-4-runtime-environments.md#distinguishing-reader-loss-from-a-failed-load)
passed both hosted compiler levels, including withdrawal of the
reservation. The earlier cases stopped before confirming the optimized
build after signal 15. The cause remains unknown.
The [x86-64 adapter](step-4-runtime-environments.md#checking-the-entry-after-loading)
uses those exact bounds and rechecks the name and both vectors.
One missing byte of usable stack prevents the entry proposal.
The [final comparison](step-4-runtime-environments.md#rechecking-the-prepared-entry)
withholds descriptor approval on a changed payload, vector or
interpreter position even when the descriptor key matches.
The [stack session](step-4-runtime-environments.md#confirming-every-stack-page)
also requires independent observations of every initial page
and a current holding report for the entire stack.
The [ordinary startup module](step-4-runtime-environments.md#checking-the-process-limit-before-search)
orders the name copy, process limit recheck, directory search and
open decision. It directs the owner to clear the pending flag before
lookup even when the file is absent. The [accounting comparison](step-4-runtime-environments.md#carrying-the-process-limit-across-attempts)
follows counts through the parent namespaces and carries the pending
flag across attempts on the same image. Live accounting, credential
changes and serialization are still open. The [main file checks](step-4-runtime-environments.md#opening-the-main-program)
carry that same name through approval, private file acquisition and
copying. The first format read also needs a matching post-copy
decision. An empty file still goes through argument validation.
Live resolution, permission checks, file acquisition, address
selection, temporary reservations, mapping, stack installation
and dynamic startup remain open.

Work can continue independently on the [hosted Device Tree comparisons](tools/device-tree/README.md#compare-the-hosted-compiler-and-interpreter).
The [file checks](tools/device-tree/README.md#check-a-property-file)
now cover lookup, byte slices and listings on the same snapshot. The
[cursor checks](tools/device-tree/README.md#check-the-cursor-with-synthetic-record-sizes)
use synthetic record sizes. The [x86-64 comparisons](tools/device-tree/README.md#check-x86-64-directory-records)
check the pinned layout with fixed metadata. The [combined check](tools/device-tree/README.md#check-a-listing-through-to-the-target-bytes)
now connects the decoded listing to the cursor and encoder. The
[index checks](tools/device-tree/README.md#check-identities-across-directories)
compare each child with its parent and check direct property lookup.
The [published module checks](tools/device-tree/README.md#check-the-published-directory-modules)
now reproduce the same 128 bytes through five separate modules and reject
direct access to a private helper. The [cookie checks](tools/device-tree/README.md#check-a-continuation-cookie)
resume after 72 bytes using cookie 301. The [shared position checks](tools/device-tree/README.md#check-a-shared-directory-position)
use synthetic outcomes across duplicate, read and close. The
[transfer checks](tools/device-tree/README.md#check-the-encoded-pages-across-aliases)
now compare staged bytes and completion through both aliases on the root,
`/bin` and a synthetic Device Tree. The [compiler checks](step-4-device-tree.md#checking-two-decisions-before-kernel-integration)
verify two of the reader's decisions in isolation. The [complete scan](step-4-device-tree.md#checking-a-complete-directory-scan)
now handles the first refusal in a single pass, with verified LLVM and
allocation bounds for zero through 64 widths. The [hosted owner](step-4-device-tree.md#checking-the-returned-page)
now checks the five result fields and the retained record boundaries.
Rejected replies leave both aliases at the same index. The
[retained listing](step-4-device-tree.md#retaining-the-directory-listing)
distinguishes names, inodes, types and cookies even when every width
matches. The [boot namespace](step-4-source-namespace.md) now feeds the
same tree to lookup, metadata and directory reads. The [system tree](step-4-source-namespace.md#reading-the-system-tree)
checks now exercise synthetic paths below `/sys/firmware/devicetree/base`,
including invalid mounts, reads and a directory transfer. The [file checks](step-4-source-namespace.md#reading-through-two-file-references)
now compare sequential and positional reads through two aliases,
including simulated refusals. [Shared seeks](step-4-source-namespace.md#seeking-through-an-alias)
now cover all three immutable origins, with isolated LLVM checks of
the forward and backward distances. The [metadata comparisons](step-4-source-namespace.md#observing-an-immutable-file)
now check all 144 bytes by pathname and through an open description
after a seek, duplicate and close. The [working directory cases](step-4-source-namespace.md#selecting-a-working-directory)
now check selection, retained directory aliases, parent names and
simulated delivery of the terminated path. The [descriptor comparisons](step-4-source-descriptors.md)
now check slot reuse, exec filtering and release through both owners.
The [pathname cases](step-4-source-open.md) now check copy limits,
exhaustion before lookup, immutable access and owner confirmation. They
also follow a synthetic Device Tree property through two reads.
The [x86-64 open checks](step-4-source-open.md#x86-64-open-flags)
now decode fixed flag words. The [description table](step-4-source-descriptors.md#status-through-aliases)
retains status through shared references, flag changes and exec filtering
until final release. The [descriptor command checks](step-4-source-descriptors.md#descriptor-commands)
now follow `fcntl` requests from fixed integer arguments to a live slot
and a confirmed alias. The [replacement cases](step-4-source-descriptors.md#close-and-duplication)
distinguish `dup2` from `dup3` on equal normalized numbers and check
the target position before and after confirmation.
The [descriptor results](step-4-source-descriptors.md#return-values)
distinguish Linux errors, success on slot zero and a withheld result.
Live procfs, sysfs and credentials remain open.
The compiler checks do not establish a
callable library or a stack bound. Guest publication, access and delivery
remain unverified.

## Implementation and evidence

The [Device Tree input stage](step-4-device-tree.md) reads all four nodes,
14 properties and one reservation from the DTB compiled by standard `dtc`.
For two valid headers, 18 invalid headers and eight reservation tables,
the [wire checks](tools/device-tree/test_compiled_policy.py) matched the
expected results in the interpreter and both hosted x86-64 builds.
The [compiled structural decoder](step-4-device-tree.md#compiled-structural-decoding)
also returns all four result fields on five synthetic trees and rejects
49 malformed inputs without returning a partial tree.
The [individual node checks](step-4-device-tree.md#node-availability-and-compatibility-order)
compare status values and ordered compatibility strings across all three
executions. The [compiled node descriptions](step-4-device-tree.md#compiled-node-descriptions)
cover register widths and simple bus translations, including a region that
exceeds a window by one byte. In the full interpreted report, Topal retains the disabled
console, reports its local availability, preserves
compatibility identifiers in preference order and follows register spans
through nested simple buses. A [second fixture](labs/qemu/x86_64/device-tree/providers.dts)
resolves five references to clocks, resets and power domains, including a
disabled controller. The [fixed clock decoder](step-4-device-tree.md#fixed-clock-descriptions)
reads the oscillator's 24 MHz rate and distinguishes invalid fields from
an unrelated binding. Using typed property tables, the interpreter and
both hosted profiles agree on all [22 clock cases](step-4-device-tree.md#fixed-clock-descriptions).
The [compiled clock report](step-4-device-tree.md#compiled-clock-report)
also retains two valid rates and one binding error in order when reading
a synthetic tree with four children.
The [dependency policy](design/firmware-dependencies.md)
separates structural errors from supplier observations. Its [72 hosted cases](step-4-device-tree.md#single-dependency-decisions)
agree with the decision table under interpretation and compiled x86-64
Linux execution at `-O0` and `-O2`. The [graph check](step-4-device-tree.md#cycles-in-resolved-references)
distinguishes links on a cycle from other requests that lead to it.
Six hosted graphs and two rejected inputs agreed across the same three
executions.
The [driver ledger](design/driver-acquisitions.md) tracks the cleanup
owed after each successful acquisition. On synthetic records it transfers
the entire list after success or requires reverse release after failure.
The [ledger comparison](step-4-device-tree.md#acquiring-two-clock-references)
covers seven snapshots, four ticket checks and 24 event streams.
The interpreter and both compiled profiles preserve the ledger at the
first refusal and agree on transfer and rollback.
The [fixed clock registry](design/fixed-clock-registry.md) issues tickets,
checks rate queries and drains existing holders on retirement.
[Board shutdown](step-4-device-tree.md#shutting-down-the-clock-registry)
closes every service while retaining existing tickets until release.
The interpreter and both hosted profiles matched 708 replies across
[56 histories](tools/drivers/README.md#compare-fixed-clock-implementations).
The shared clock session confirmed two releases after successful setup
and one or zero during rollback. Native device shutdown remains open.
The [combined Device Tree report](step-4-device-tree.md#compiled-device-tree-report)
matches the expected values for all five board layouts in the interpreter
and both x86-64 Linux builds.
The [file service](step-4-device-tree.md#reading-the-system-tree-as-files)
walks one tree by name and reads binary property data by position.
The tests distinguish a missing key, a zero-byte flag and a single zero.
The [directory tests](step-4-device-tree.md#listing-system-tree-directories)
compare all 17 names with individual lookups, including the disabled console.
The [cursor policy](step-4-device-tree.md#reading-directory-entries-in-parts)
selects complete prefixes and retains the index after a rejected transfer.
The [x86-64 encoder](step-4-device-tree.md#encoding-x86-64-directory-records)
emits the exact bytes for each selected span, including the last cookie.
The [Linux binding](step-4-device-tree.md#binding-a-decoded-directory-to-records)
checks each supplied key against the listing before making records available.
The [snapshot index](step-4-device-tree.md#stable-identities-across-directories)
uses a single reservation for the four nodes and 14 properties on the board.
The hosted VFS binding and link still need live access checks and
procfs and sysfs publication before an application in a guest can use them.
The [clock selection](step-4-device-tree.md#selecting-fixed-clocks-for-a-consumer)
retains repeated requests for a 64-bit clock. It rejects a whole list
if a consumer or supplier has an unavailable ancestor. A separate sibling
can still request a zero-rate clock. External board data enters through
the interpreter's data input.
The [hosted session](tools/drivers/README.md#exercise-a-compiled-board)
connects those transitions to the board, policy and ledger. Native service
ownership, synchronization, waits, boot integration, additional bindings,
DMA and interrupt translation and device construction remain open.

The [double-fault qualification work](design/double-fault-native-qualification.md)
now checks the prepared pool and the ordering of both terminal records on
synthetic snapshots. The [model suites](tools/user-memory/README.md) passed
425 USER-memory and 83 process-memory tests, including thirteen new cases.
These results cover saved data. A separate [host-array check](tools/user-memory/check_double_view_predicates.py)
compiled the preparation and comparison templates with LLVM 22. The whole
pool matched the expected result. Both predicates rejected each of 65,536
single-bit changes and a stale source gate. The snapshot check was assumed.
The [compiler component tests](../src/topal-compiler/src/systems_boot_domain_double_native_tests.rs)
now construct the diagnostic objects and check their calls, roles and stack
bounds. Image selection, native delivery and post-detach halt for this
candidate remain open.

The [offline replay](tools/user-memory/run_double_fault_component.py) releases
each boot image after checking its binding and retains the ELF for observation
checks. All 14 saved cases matched the [previous receipt](tools/user-memory/results/stage-4-double-fault-component.json),
including the negative controls and artifact records. This run took 148.77 s
under a 399 MiB cap. It reached the cap with 109,122 memory-limit events,
zero out-of-memory events and swap disabled. No new image or VM was created.

The [double-fault component](step-4-double-fault-component.md) prepares an
unselected first-party diagnostic and a separate AP interrupt table. Exact object
checks, 512 table layouts, altered-byte rejection and linker refusal pass, along
with 548 selected tests and unchanged replay of 14 prior VM captures. No new
image or VM is constructed; hardware double-fault delivery and complete owned
table/current-context/terminal integration remain unqualified.

The [retained-frame native stage](step-4-retained-native.md) executes four
same-IST reentries before record reservation, during partial publication, before
acknowledgment and after coordinator completion. Every case preserves all 3968
retained-stack bytes and the original context/reason/owners. The first three keep
ack 0/pending 3 without inventing coordinator activity; the last retains both
records and ack 3. Separate hardware halt, 547 tests, three preserved image pairs
and ten unchanged prior-capture readbacks pass. Early asynchronous entry, public
initialization and the full Linux replacement goal remain unfinished.

The [retained-entry component](step-4-retained-entry-component.md) separates
hardware landing from a copied exception frame before compiled work. Its exact
256-vector object and 5120 ordinary host copy/rejection cases pass; the new image
role remains refused. All 48 selected compiler tests, 489 memory/observer tests
and the separate preservation test pass. Three preceding kernel/boot-image pairs
retain their bytes and ten saved VM captures replay unchanged. Native same-IST
entry, stack transfer and the early asynchronous copy window remain unqualified.

The [record-publication reentry stage](step-4-record-reentry.md) executes
three peer failures before record reservation, during a partial record and after
complete publication but before acknowledgment. Actual original NMI admission
and later nested rejection are independently bound. The exact record state,
first reason, owners and whole NMI stack remain retained; ack 1 and pending 2
persist through bounded-wait failure and separately verified hardware halt.
All 46 selected compiler tests and 489 memory/observer tests pass. Seven prior
VM captures replay unchanged and preceding post-ack image bytes are preserved.
Broader reentry, public initialization and full Linux replacement remain open.

The [post-ack reentry stage](step-4-terminal-reentry.md) executes a real
nested exception on the peer after its first record and acknowledgment. The
existing checks reject the unsupported context on a separate owned ordinary
stack, preserving both first records, ack mask 3 and all 4096 NMI-stack bytes.
Coordinator completion and both CPUs' later halt are independently observed.
All 44 selected compiler tests and 483 memory/observer tests pass; six preceding
VM captures replay unchanged and the preceding returned image is reproduced
byte-for-byte. Broader reentry and full Linux replacement remain unfinished.

The [four-case returned native stage](step-4-returned-native.md) executes
healthy cleanup, fully retired returned admission, earlier provider-cleanup
rejection and expired failed-effect rejection in four owned two-CPU VMs. It
binds the actual local purpose input and record-before-ack/peer completion,
retains pending membership in both rejected cases and separately verifies halt.
All 42 selected compiler tests and 480 memory/observer tests pass. Preceding
phase-selection image bytes are preserved; public initialization and the full
Linux replacement goal remain unfinished.

The [returned terminal component](step-4-returned-terminal-component.md)
connects winning selection to a separately revalidated local purpose, orders the
complete terminal record before ack and parks failed local admission without
fallback. All 41 selected compiler tests and 477 memory/observer tests pass;
19 assumed-predicate host cases remain distinct from native admission. Its
3559 / 4096-byte adapter/runtime preserves 51 preceding functions and their
references, call graphs and stack frames. New link roles remain refused. No VM
is launched in that component-only stage; the later native stage above
supplies the original four-case evidence.

The [one-shot phase-selection stage](step-4-phase-selection.md) validates the
complete current view and quiescent producer before lookup, binds the initial
invocation and retirement, then atomically selects phase 4 to 6 once. One VM
observes results 1 then 0 for two real attempts, with independent views and no
reopening. All 38 selected compiler tests and 477 memory/observer tests pass;
preceding view images retain their bytes. Selection changes no shared failure
or terminal acknowledgment. The component above adds the local protocol; all
four original native cases remain required before returned-purpose activation.

The [native normalized-view stage](step-4-normalized-view-native.md) binds a
distinct adapter to the actual local scalar/frame/owner/table checks and captures
its successful returned result in one owned two-CPU VM. All ten entry points,
five complete owners and 2560 hierarchy words are independently reconstructed.
The complete adapter/runtime bound is 3063 / 4096 bytes. All 35 selected compiler
tests and 474 memory/observer tests pass; preceding entry images retain their
bytes. Phase remains candidate 4, both members stay pending and the existing
handler rejects the still-unqualified returned purpose. The subsequent stage
above adds initial one-shot selection; the original four-case returned-purpose
gate remains unfinished.

The [normalized returned-view component](step-4-returned-view-component.md)
checks the exception-entry controls/frame separately from ordinary-call writers,
then retains complete five-owner and 2560-word bootstrap checks before any phase
lookup. Its compiled view closure excludes phase/terminal effects; direct record
references are checked separately. The component fits 2967 / 4096 stack bytes.
All 34 selected compiler tests, one fresh preservation-construction test and 471
memory-model tests pass. Thirty-two source-built local snapshot verdicts are
distinct from real exception execution. That component-only stage selects no
image; the subsequent native stage above supplies selected entry evidence.
The later stages above add selected consumption evidence; the original
returned gate remains unfinished.

The [interrupted-root entry stage](step-4-entry-anchor.md) preserves the
raw source register before compiled entry and passes it explicitly. A selected
BSP gate enables actual post-retirement vector-6/frame/argument observation and
existing-handler rejection, with pending membership and separate hardware halt.
All 31 selected compiler tests and 471 memory/observer tests pass; the preceding
writer images retain their bytes. The raw argument grants no ownership or new
terminal purpose. Complete normalized admission and the original returned-phase
native gate remain unfinished.

The [experimental returned-writer stage](step-4-returned-writers.md) binds
actual provider return, caller result admission, argument retirement and
expiration before subsequent effects. Healthy and failed-restoration native
selections pass, including local expired-candidate rejection and separate
post-detach halt evidence. All 28 selected compiler tests and 471 memory/observer tests pass;
the preceding content images retain their bytes. Candidate state grants no
returned terminal admission. The original four-case gate, normalized-entry
adaptation and full Linux replacement remain unfinished.

The [inactive invocation-content stage](step-4-returned-record-content.md)
defines the private provider/controller/caller-retirement/stack ABI and initializes
its suffix once after complete initial-view/freshness checks. One native VM
passes initialization and full ordinary retirement with 53 record captures,
31 saved controls and ten static producer controls. All 25 selected compiler
tests and 470 models pass; the preceding Healthy images retain their bytes.
Invocation/phase stay zero. Exact writers, safe later-root lookup and returned
admission remain unfinished; public initialization stays refused.

The [native returned-record rejection stage](step-4-returned-record-rejection.md)
qualifies repeated adoption and unsupported later-context adoption without
changing initializer checks. Actual second attempts perform one and zero word
lookups respectively, preserve the header and keep both member bits pending.
Separate post-detach observation verifies both CPUs halted while QEMU runs.
Final native cases, 24 selected compiler tests and 470 models pass; saved-record,
rehashed-byte and QMP controls remain separate evidence. Invocation/phase writers,
safe later-root lookup and returned-purpose activation remain unfinished.

The [returned-record adoption stage](step-4-returned-record-adoption.md)
checks the initial constructor view/RAM/ownership before lookup, writes and
reads back the declared header, and publishes it inactive. One native VM
passes adoption and ordinary retirement with 50 header captures and 13 saved
controls. All 23 selected compiler tests and 470 models pass over 924 unchanged
inputs; the preceding inactive kernel/boot pair retains its bytes. The selected
unknown-view/reused-record native cases are qualified above; invocation/phase
writers and actual returned admission remain pending. Public initialization stays refused.

The [inactive returned-storage stage](step-4-returned-provider-inactive-storage.md)
constructs and binds a separate 256-byte, 64-byte-aligned image object without
changing mailbox or immutable-snapshot checks. Independent readback and 20
controls pass; a fresh preceding Healthy kernel/boot pair retains its bytes.
Selected compiler checks and 470 models pass. There are zero new VM runs.
Live adoption, phase contents/writers, safe current lookup and native
positive/rejection cases remain pending; public initialization stays refused.

The [returned-phase model stage](step-4-returned-provider-phase-model.md)
separates internal completion, actual return, source result admission and outgoing
frame retirement. Its fifteen new model tests include 120/720 event permutations,
stale callbacks and expiration before failed effects. All 387 USER-memory and 83
process-memory tests and ten static producer controls pass over 913 unchanged
inputs. Compiler/runtime sources and inspected historical images retain their
identities. There are zero new VM runs or new native admission. The private
phase resource, emitted writers and complete native positive/rejection cases
remain required; public initialization stays refused.

The [provider-failure stage](step-4-boot-domain-provider-fatal.md) qualifies
five private native profiles: healthy continuation, bootstrap fatal, syscall
fatal, early unready AP and rejected syscall context. The frozen cohort passes
78 leaf commands over 1,088 unchanged inputs: 21 explicitly selected
VM protocols, 433 compiler-library tests, 661 frontend tests, 263 semantics
tests and 455 memory/model/reader tests. Full compiler tests also execute legacy
VM fixtures. Independent replay rejects 332 saved-record and 28 QMP controls.
All sixteen preceding kernel/boot pairs and the legacy build-only kernel preserve
their bytes. General fatal/transition/firmware/asynchronous paths, continuous
lifetime and all-root/alias/future-writer protection, public initialization and
distribution/container/VM-host replacement remain acceptance blockers.

The [checked source-operation stage](step-4-boot-participant-source-lowering.md)
emits actual initialization and immediate retained-domain validation from the
checked boot source. Console observations no longer trigger entry in this
explicit selection. All 57 leaf commands pass over 1,380 unchanged inputs:
sixteen explicitly selected VM protocols, 431 full
compiler-library tests, 661 frontend tests, 263 semantics tests and 439 memory/
model/reader tests. The full compiler suite also runs legacy VM integration
fixtures beyond those sixteen protocols. Independent readback rejects 28 source
and 110 domain saved-record controls. Twelve preceding native profiles and the
legacy build-only kernel preserve their recorded bytes. Public initialization,
general provider-fatal integration, remaining asynchronous/lifetime/protection
paths and distribution/container/VM-host replacement remain acceptance blockers.

The [native current-context stage](step-4-boot-domain-context.md) moves selected
controls/descriptor/session and source-owner checks into the terminal handler.
Kernel and actual USER interruption cases retain matching captures before ack.
An unqualified AP root is rejected on real fault and later NMI entry; it remains
pending despite both CPUs reaching hardware HLT. The frozen cohort passes
46 checks over 1,075 unchanged inputs: twelve VM protocols, 98 altered-record
controls and 434 memory models. Final formatting checks and four matching image
reconstructions pass separately. The eight preceding native profiles preserve
their bytes. Public initialization, general provider-fatal integration,
firmware/asynchronous paths and all-root/future-writer protection remain blockers.

The [retained-domain failure stage](step-4-boot-domain-failure.md) adds owned
BSP exception routes, a retained deadline clock and monotonic failure records.
Fresh healthy, kernel-fault and USER-interruption cases pass, including actual
peer terminal entry and a separate post-debugger hardware-halt observation.
All 44 leaf checks pass over 1,068 unchanged inputs: eleven VM protocols, 57 new
altered-record controls, 661 frontend tests, 263 semantics tests and 429 memory
models. Preceding native images retain their bytes. This qualifies the explicit
private AP-fault/BSP-notification profile; public initialization, general fatal
integration, firmware/asynchronous coverage and effective all-root protection
remain acceptance blockers.

The [private participant-continuation stage](step-4-boot-participant-continuation.md)
returns from actual CPU entry with the original caller context intact and retains
the armed domain through three successful execs, eight checked console copies
and whole inactive-bank retirement. All 36 leaf checks pass over 1,042 unchanged
inputs, including eight VM protocols, 67 new offline controls and 414 memory
models. Independent replay checks 40 retained-domain snapshots and actual target
mode/root/stack. Predecessor images retain their bytes. Public initialization,
unrun firmware/asynchronous/fatal lifetime paths and effective all-root protection
remain acceptance blockers; the private fixture does not certify those features.

The [terminal participant-entry stage](step-4-boot-participant-entry.md) checks
actual secondary-CPU execution and ordered acknowledgment, separately from
dispatch completion. Source-built withholding and late-publication cases retain
poison and all old/new owners. All 29 leaf commands pass over 1,030 stable inputs,
including five VM protocols, 90 new offline controls and 414 memory models.
Older images retain their bytes. This explicit experiment does not execute or
certify the ordinary source continuation. Public initialization, unrun firmware/
asynchronous/failure paths, continuous exclusion and all-root protection remain
acceptance blockers.

The [participant-backing stage](step-4-boot-participant-backing.md) binds
separately whole supporting-root owners and retains independent image-owned
root/stack/mailbox/exception storage. All 22 leaf commands pass over 1,017
stable inputs, including two VM runs and 414 memory-model tests. Independent
readback checks 41 support snapshots and 14 new offline controls. Both preceding
startup-storage images and the legacy kernel retain their bytes. Prepared
support remains inactive and grants no CPU-entry or protection witness; native
entry, mode/exception setup and failure/asynchronous coverage remain blockers.

The [startup-storage stage](step-4-boot-startup-storage.md) qualifies a whole
boot-owned low page before writes, probes/restores it and retains/revalidates
it through ordinary execution and final root restoration. All nineteen leaf
commands pass over 1,009 stable inputs, including one native VM run, two
independent readers and 406 memory-model checks. Readback checks 44 snapshots
and rejects 13 new offline controls; the legacy kernel remains byte-identical.
Native failure gaps, actual CPU entry and all-root/CPU protection remain
acceptance blockers. The page supplies no startup, arrival or protection witness.

The [boot-participant source stage](step-4-boot-participant-source.md) adds an
explicit initialization request, typed provider entry and exact affine lifetime
consumer to the checked source/IR pipeline. All fourteen commands pass over
1,002 stable watched inputs, including 661 frontend, 263 semantics and 401
memory-model tests. Native planning/emission refuse unqualified startup; the
legacy kernel rebuild remains byte-identical. Actual entry and all-root/CPU
protection still require implementation and native qualification.

The [boot-participant arrival stage](step-4-boot-participant-arrival.md) defines
and models an explicit target-local entry/acknowledgment protocol. Its 22 new
tests include exhaustive event-order oracles and retained-owner failure checks;
all 401 memory-model regressions pass over 345 stable watched inputs. Dispatch
completion and arrival remain distinct, including arrival before startup return.
Source lowering, native CPU entry and continuous exclusion remain unimplemented;
the unchanged two-CPU VM and protected-root acceptance obligations stay in scope.

The [scoped table-retention stage](step-4-retained-image-tables.md) retains exact
whole inactive banks/low leaf through the checked boot continuation. Native
checks and independent replay preserve IDs/generations/pins across allocator
issuance from 5 to 204, 33 exec/exit entries and actual root restoration, then
verify complete 69,632-byte retirement. All seventeen leaf validation commands
pass over 998 stable inputs, including three VM protocols and 379 memory models.
The immediate-discard, backing-only and original kernel identities remain
unchanged. The new lifetime grants no activation or effective protection;
complete root/alias/writer/CPU integration and original acceptance remain open.

The [inactive boot-coverage stage](step-4-inactive-boot-coverage.md) checks every
page of eleven retained boot/input/device roles through both actual inactive
banks, preserving effective table permissions, identity and cache encodings.
Independent replay checks 3,302 page views per completed check, exact native
journals and 22 new offline controls. All fifteen commands pass over 989 stable
inputs, including both VM protocols and 375 memory models. The new checker
activates no table and grants no effective protection or lifetime authority;
complete root/alias/writer/CPU integration and original acceptance remain open.

The [processor-inventory stage](step-4-boot-processor-topology.md) adds native
bounded firmware discovery, exact retained-copy decoding and actual BSP identity
binding. Independent replay checks five root entries, both advertised enabled
processors, 386 retained bytes, four native identity reads and 24 offline
controls. All fifteen commands pass over 985 stable inputs, including both
ordinary application/exec protocols and 371 memory models. Predecessor kernel
identities remain unchanged. Discovery grants no processor startup, parking,
hotplug, all-CPU exclusion, protected activation or continuous lifetime authority.

The [boot-binding stage](step-4-kernel-image-boot-binding.md) binds actual boot
handoff bytes, retained entry tables/descriptors/stack/resource and supported
interpretation state to inactive construction and discard. Independent replay
checks 64 MSR reads, both-CPU snapshots, complete boot bytes/cache indices and
23 altered boot records/rehashes. All fifteen commands pass over 979 stable
inputs, including 654 frontend, 257 semantics and 363 memory-model tests. Both
native protocols complete ordinary application/exec workloads; predecessor
kernel identities remain unchanged. These observations grant no activation,
all-CPU/writer lifetime or effective protected-context witness.

The [inactive table-construction stage](step-4-inactive-image-table-construction.md)
constructs and verifies complete bootstrap/process primary-view banks and a
distinct zero low USER leaf. Final reconstruction must match the full image
partition/template, not only its eight-page bank count. Five native snapshots
verify all three whole owners, 65,536 table bytes and complete 69,632-byte
erase/release. Independent replay rejects 22 altered-record/rehash controls.
All fifteen commands pass over 974 stable inputs, including 654 frontend,
257 semantics and 358 memory-model tests. The previous backing-only VM and
original-profile rebuild retain their kernel identities. Effective controls,
complete root/alias/writer/lifetime integration, activation and production
qualification remain unfinished.

The [inactive image-backing stage](step-4-image-backing-preparation.md) adds
source-bound reservation and affine discard of two actual image-sized banks.
The final reconstructed image determines both whole eight-page allocations;
native snapshots verify complete initialization, zeroing, erasure and release
without changing CR3. Ordinary shell and three exec replacements complete;
independent replay rejects twelve altered records. All thirteen commands pass
over 964 stable inputs, including 653 frontend, 256 semantics and 354 memory
model tests. The original-profile rebuild keeps its bytes. Table construction,
effective protection, complete root/alias/writer integration and production
qualification remain unfinished.

The [whole-root backing stage](step-4-root-backing-owners.md) retains distinct
bootstrap/process allocation purposes and compiler-derived whole owners, tied
to the actual root object and freshly reconstructed image. Its requirements
comparison exposes the remaining storage mismatch without granting native
selection or runtime ownership. All twelve commands pass over 950 stable inputs,
including four new owner tests, seven image/descriptor refusal controls and the
ordinary four-execution VM case. Kernel bytes remain unchanged. Actual
image-bound allocation, construction, effective protection and production
qualification remain unfinished.

The [provider-selected backing stage](step-4-provider-hierarchy-backing.md)
retains hierarchy purpose in source, checked IR, model transitions and provider
provenance. The current x86 realization uses its exact existing five-page owner
and lifecycle. All eleven commands pass over 948 stable inputs, including 651
frontend and 255 semantics tests, native owner/root equivalence and four
ordinary guest executions. Complete image-derived storage, effective protection
and production remain unfinished.

The [inactive table-data component](step-4-inactive-image-tables.md) now derives
draft x86 bank geometry and emits an initializer exercised as ordinary user
data. Seven static cases and one VM case pass; four program executions complete
16 valid and 92 refused requests. All nine validation commands and 354 host
models pass over 773 stable inputs. The running kernel and original-profile
rebuild retain the preceding image identity. Actual table ownership, effective
image protection, complete source integration and production qualification
remain unfinished.

The [closed private image stage](step-4-closed-private-image.md) reuses
canonical static/local compilation and source retention for the experimental
process-MM producer. It reconstructs all 23 objects and 862 allocated
contributions while preserving original audit inputs. All 51 unchanged pinned
workloads, four child-exec generations, sixteen ordinary failed execs, selected
compiler/static checks and 354 host models pass over 766 stable inputs.
Independent saved-record readers pass. Mapping builders that enforce image
protection, complete root-backing integration and production qualification
remain unfinished.

The [compiler image-layout component](step-4-compiler-image-layout.md) now derives
image roles and additional leaf storage after complete fresh source/native/link
reconstruction. Five Rust tests, workspace/static checks and 354 host models
pass over 764 stable inputs. An unowned GOT entry remains refused. This is an
opt-in descriptive compiler product; complete native backing, mapping builders,
effective protection and production integration remain unfinished.

The preceding [kernel-image protection design/model stage](step-4-kernel-image-protection.md)
adds an explicit role/ownership contract across all usable roots and aliases,
preserving bootstrap-equivalent meaning and core semantics. Twelve new model
tests include all 256 small role/hole patterns, current x86 subdivision and
larger-granule conflicts. All 353 host models and exact frozen replay pass.
This creates no live authority, native mapping, protected context or public
activation. The current kernel and its hardware-permission gaps are unchanged.

The preceding [calendar placement stage](tools/user-memory/results/stage-3-calendar-placement.md)
moves 4,864 Gregorian data bytes out of the process instruction body into
read-only/non-executable ELF data loads. Both fresh native builds produce the
same new kernel; all 51 pinned workloads, four child-exec generations, sixteen
ordinary rejected execs, selected compiler checks and 341 models pass. All 759
watched inputs remain stable. Frozen replay preserves the full native records.
Fresh listings agree on all 848 selected privileged controls. Saved mappings
still have writable supervisor routes and clear execute-disable bits where
resolved; 32 endpoint checks at final retirement remain unresolved. Hardware
protection, complete entries/lifetime and public activation remain unqualified.

The preceding [calendar-data audit](tools/user-memory/results/stage-3-calendar-data.md)
identifies the selected decoder discrepancy as the low byte of a Gregorian
day-count table entry. Exact table/consumer bytes, source reconstruction and
conditional graph checks pass, together with 337 host tests and frozen replay.
The differing linear listings remain retained. This does not prove complete
entry exclusion, hardware NX, runtime immutability or production qualification.

The [rejected child-exec cohort](tools/process-memory/results/stage-3-exec-failures.md)
adds sixteen ordinary failed execs with retained child/parent state, followed
by four successful replacements. Close-on-exec flags remain local to the child,
survive rejection and close its descriptor only on success. Native checks,
independent readback, eight new controls, 330 models and frozen replay pass.
The kernel and boot image are unchanged; broad acceptance remains unfinished.

The [ordinary child-exec signal cohort](tools/process-memory/results/stage-3-exec-signals.md)
now checks fork inheritance, child-only changes, successful-exec action reset,
blocked-mask persistence and parent restoration in four native generations.
The kernel and boot image are unchanged. Independent saved-record checks and
frozen replay preserve the initial reader failure; signal delivery, production
activation and the original distribution/container/VM-host target remain open.

The experimental [owned user-memory work](step-4-owned-user-extents.md) now
includes [selected clock/random stack retirement](tools/user-memory/results/stage-3-stack-retirement/README.md).
Thirteen normal-return cleanup blocks preserve registers/flags and the existing
stack bounds, with fresh native regressions and exact emission comparison.
The subsequent [ordinary metadata cohort](tools/user-memory/results/stage-3-source-metadata/README.md)
checks complete filesystem/descriptor transitions and observes the remaining
clock callers, giving all thirteen selected cleanup blocks in same-kernel union.
The subsequent [owner-boundary cohort](tools/user-memory/results/stage-3-owner-boundaries/README.md)
checks 104 actual allocation/translation snapshots around 52 stat/write helper
calls. Boundary equality does not establish a continuous mapping lifetime.
The [subsequent interval observation](tools/user-memory/results/stage-3-owner-intervals/README.md)
guards 26 selected identity-address ranges through each of those 52 copies.
It records twelve ordinary write controls and preserves the two-CPU VM; this
does not qualify physical aliases, DMA or all asynchronous behavior.
The subsequent [recorded mapping analysis](tools/user-memory/results/stage-3-mapping-aliases/README.md)
checks complete paging graphs at 156 observed boundaries, all 572 selected user
pages and unique supervisor identity routes to the 26 protected ranges.
Independent direct-table readback, 164 models and twenty offline controls pass.
There is no new native execution; stale TLB, DMA and continuous mode/asynchronous
exclusion remain required.
The subsequent [local heap-publication checkpoint](tools/user-memory/results/stage-3-translation-publication/README.md)
observes 20 publications across 36 requests, all 812 invalidation-loop states,
sixteen old-backing releases and final detached-root cleanup. Native observation
binds the flushing CR3 handoff; it does not treat bootstrap-context invalidations
as user-root invalidations. The complete ordinary VM, 177 models and eighteen
offline controls pass. Other mapping editors and general stable lifetime remain
unqualified.
The [linked paging-control inventory](tools/user-memory/results/stage-3-paging-controls/README.md)
retains 847 selected sites, ten control-register writes and 29 invalidation sites
across two full executable-section listings. Nine targeted tests and exact
frozen replay pass. The subsequent calendar audit explains the selected decoder
discrepancy's data context. Other unknown/overlapping rows and the embedded opcode
candidate retain entry questions; no new guest or mode proof runs.
The subsequent [image-publication checkpoint](tools/user-memory/results/stage-3-image-publication/README.md)
observes four RELRO edits, three exec restorations and all 86 image invalidation
states, retaining the previous heap/owner/metadata checks. The complete ordinary
VM, 196 models, sixteen image controls and eighteen heap controls pass. Remaining
editors, continuous mode/lifetime and production gates remain required.
Actual ownership/lifetime and complete caller qualification, canonical production
selection and original kernel acceptance remain required.

The [process-MM foundation](step-4-process-memory-ownership.md) addresses the
remaining fixed child/pair heap snapshot and shared active MM state. Its design
preserves qualified child/pipe behavior with independent frame-backed heaps.
Seventeen portable tests, 3,200 application-oracle transitions and saved-data
controls pass. This portable stage changes no native behavior; actual integration,
mapping-producer migration and public production qualification remain required.
Its [first native preparation component](step-4-process-memory-ownership.md#stage-2-first-native-preparationcancellation-component)
now copies, pins, cancels, erases and releases actual heaps in 32 ordinary `brk`
invocations, including four 67-page heaps. The complete VM, 196 existing models,
17 process-memory models, source/metadata readback and fourteen saved-data controls
pass. This does not switch processes or activate the replacement in production;
active/inactive binding, native failure paths and full process integration remain.
The subsequent [independent process/MM component](step-4-process-memory-ownership.md#stage-3-first-independent-processmm-integration)
passes eight real fork/clone creations and exits, eight handoffs, independent
parent/child resize at 67/101 pages, wait-output retry and three parent execs in the
complete ordinary ABI witness. Saved records cover 32 consumed/zeroed extents,
with twenty offline controls and thirteen byte-identical predecessor artifacts.
That archive is a test-only selection: child exec, live-child cancellation, complete
caller/loan/mode/publication/fatal proofs and production reconstruction remain
required. The full original step remains incomplete.
The subsequent [child-exec cohort](step-4-process-memory-ownership.md#child-exec-and-replacement-startup)
passes four child execs while retaining the parent, fresh empty/new child heaps,
actual FS/registration reset and later FS restoration. It also passes the full
ABI witness, checks 101 MM boundaries and 36 consumed/zeroed extents, and rejects
thirty saved-data controls. Imported process ownership now stays usable during
replacement startup independently of the image-stage counter. This remains a
test-only component; live-child cancellation, broader exec/mapping/lifetime/fatal
cases and production qualification remain required.
The subsequent [parent cancellation cohort](step-4-process-memory-ownership.md#parent-termination-with-a-live-inactive-child)
passes both parent exit operations at shell and early replacement startup with
a child parked on a real pipe read. It retains independent parent/child heaps,
writer aliases and a child-only dirty anonymous file, then observes complete
inactive retirement, descriptor/shared-service destruction and detached active
cleanup. Four native cases pass with the existing stack/physical bounds. This
remains an experimental selection; other wait/relationship shapes, complete
native lifetime/fatal proofs, application regressions and public activation
remain required.

The subsequent [blocked-writer cancellation cohort](step-4-process-memory-ownership.md#blocked-writer-cancellation-and-dirty-fifo-retirement)
passes both parent exit operations at shell and early replacement startup with
a child parked on a full FIFO write. It checks all dirty FIFO bytes, inverse
endpoint ownership and whole-store erasure using the byte-identical kernel from
the preceding cancellation stage. Four new VM cases and 64 saved-data controls
pass. This extends experimental cancellation evidence; allocation-miss, other
relationship, continuous lifetime/fatal and production gates remain open.
The subsequent [physical-refusal cohort](step-4-process-memory-ownership.md#physical-allocation-refusal-and-ordinary-retry)
passes real capacity and fragmentation failures in a 52-MiB guest using the
same kernel. Complete firmware/catalog/registry readback binds both failures;
ordinary ENOMEM return preserves descriptor/PID-policy state, followed by
successful one-page and empty-heap forks using PIDs 2 and 3. The native test,
27 process-memory tests, 21 new controls and retained-regression readback pass.
Other resource/identity/fatal, continuous lifetime and public-kernel gates
remain required.

The subsequent [maximum-copy cohort](step-4-process-memory-ownership.md#successful-maximum-copy-and-emptyone-page-handoff)
passes successful ordinary fork and fork-like clone with complete independent
519-page heap copies, followed by four zero/one-page child handoffs and retained
518-page parent contents in each case. Both native runs, 44 saved-data controls,
complete erasure readback and current readers for retained same-kernel
regressions pass. General process/MM geometry, all callers/loans, identity/fatal
and continuous lifetime/public-activation gates remain open.

The subsequent [runnable/zombie cohort](step-4-process-memory-ownership.md#runnable-and-zombie-child-relationships-at-parent-termination)
passes eight parent-termination cases across both exit operations and startup
positions. Runnable children retain their dirty heap/file until cancellation;
zombies retain unreaped status after their resources retire, with no duplicate
retirement during parent exit. All 176 saved-data controls and current readers
for twelve retained same-kernel native runs pass. This adds bounded lifetime
evidence; general orphan/init behavior, broader caller/loan/fatal and production
qualification remain open.

The [native ELF audit reader](step-4-process-memory-ownership.md#elf-symbol-scopes-in-native-audits)
now preserves distinct local symbols in complete address-based enumeration and
rejects ambiguous named lookups. Seven scope controls bring the user-memory
suite to 203 passing tests. This prepares ordinary-interface process-MM
regressions; it does not itself qualify new VM behavior or production use.

The subsequent [ordinary-interface matrix](step-4-process-memory-ownership.md#ordinary-application-interfaces-on-the-process-mm-kernel)
passes all nine existing source-built cohorts on the experimental process-MM
kernel: transfers, exec refusals, signals, poll, pipes, storage, metadata, serial
and stat. It records 36 source invocations, 2,032 application-interface syscalls,
702 MM boundaries and 354 retired extents, with 139 saved-data controls.
Whole MM histories and selected interface reconstruction pass, alongside fresh
203 user-memory and 31 process-memory tests. Twenty previous native histories
remain identified on the byte-identical kernel. An initial uninstrumented
metadata observer assertion remains unexplained despite two later successful
runs. Broader caller/loan/fatal, continuous lifetime, unchanged application-corpus
and public-activation gates remain required; initial Step 4 is incomplete.

The subsequent [unchanged application corpus](step-4-process-memory-ownership.md#unchanged-application-corpus-on-the-process-mm-kernel)
passes all **51 pinned BusyBox workloads** on the same experimental kernel.
It records **1,054 MM boundaries**, **333 retired extents / 25,694,208 erased
backing bytes**, and **859 saved-data controls**. Complete final catalog/registry
reconstruction binds all 152,008 firmware frames per VM. First-reach samples
cover 66 of 91 extent-helper sites, without every-path or lifetime qualification.
Fresh 203 user-memory and 37 process-memory tests pass. Nine interface and
twenty process histories remain identified as previous native executions on
the byte-identical kernel. Remaining caller/loan/mapping, identity-width/fatal,
continuous lifetime and public activation work still blocks initial Step 4 and
the original full Linux/distribution/container/VM-host objective.

The subsequent [process-publication matrix](step-4-process-memory-ownership.md#process-publication-and-retirement-observations)
passes all seven selected tests / **21 VMs** and complete source-bound readers.
It records **279 publications**, **26,191 invalidation states**,
**45 equal-size process publications** and **166 retired
extents / 46,915,584 erased bytes**, with 252 new saved-data controls.
The kernel remains byte-identical to the application-corpus kernel. Fresh
workspace/all-target and 203/59 model checks pass; seven LLVM modules verify per
build and thirteen predecessor contributions remain unchanged. Frozen replay
repeats the new records and identified previous 51 application, nine interface
and twenty process histories. Prepared-token cancellation, every caller/loan/
mapping writer, continuous/AP/DMA/asynchronous lifetime, fatal/identity/resource
and cold public reconstruction remain open. This completes the local observation
component, not initial Step 4 or the complete Linux/distribution/container/VM-host
objective.

The subsequent [source-built failure diagnostics](step-4-process-memory-ownership.md#source-built-process-policy-failure-diagnostics)
pass one fresh ordinary process VM and two diagnostic VMs. They check retained
performed effects, held child/parent/candidate identities, poison and declared
4,000-byte direct-MM caller retirement before and after replacement publication.
All 27 diagnostic altered-record controls reject; frozen saved-record replay,
fresh compiler/workspace/model checks and seven LLVM modules per build pass.
The broader suite's original temporary-filesystem quota failure is retained;
fresh qualification uses task-owned disk scratch with unchanged host protections.
The ordinary kernel remains byte-identical; deliberately incorrect diagnostic
policies have separate source/kernel identities. These selected failures do not
qualify every fatal path, the outer caller, continuous lifetime or public
activation. Initial Step 4 and the original full Linux objective remain open.

The subsequent [partial-source failure cohort](step-4-process-memory-ownership.md#partial-source-status-failures-after-performed-stores)
passes five fresh VMs: the ordinary cohort, both completed-invalid-delta
diagnostics and two source-status failures after 13 stores. Actual source-result
decoding and native fatal call sites bind retained metadata/issuance, every held
heap identity, poison and declared 4,000-byte direct-MM invocation retirement.
All 70 diagnostic saved-record controls, five-reader frozen replay, six fresh
validation commands and seven LLVM modules per build pass. A guarded reference
to the earlier full 383-test compiler suite is explicit; that suite is not newly
rerun for this private-test/observer increment. The older three kernel identities
remain unchanged. Other fatal paths, caller/loan/mapping lifetimes, asynchronous
access and public/full Linux qualification remain open.

The subsequent [combined caller census](step-4-process-memory-ownership.md#combined-first-reach-caller-census)
reconstructs first-reach evidence for 88 of 91 helper sites from the earlier
51 application and nine interface runs. Two old interface records lacking
first-reach fields are explicitly excluded. All ten census models, frozen
saved-data/native-byte replay and 73 surrounding process-memory tests pass.
This runs no new VM or compiler build. The three unsampled legacy branches
remain explicit gaps; samples do not establish admission, every path, private
loans or continuous lifetime. Step 4 and public activation remain unfinished.

The subsequent [pre-import missing-stat prefix](step-4-process-memory-ownership.md#native-pre-import-missing-stat-caller)
reaches helper 101,781 through an ordinary source-built syscall and observes
successful admission/return and all 4,080 actual caller bytes retired. A separate
fresh ordinary process/MM VM completes. Both native runs and frozen saved-data
readers pass, alongside a fresh full 383-test compiler suite, 203 user-memory
models and 74 process-memory models. The same-kernel union now samples 89/91
helper sites; offsets 88,215 and 94,687 remain unsampled. The prefix itself stops
at its userspace marker. Other caller/loan/fatal/continuous-lifetime, production
and full initial Linux acceptance remain required.

The subsequent [ordinary caller-retirement cohort](step-4-process-memory-ownership.md#normal-return-caller-retirement-across-ordinary-processmm)
observes 75 distinct normal returns, with 72 actual 80-byte and three 88-byte
outer adapters, complete caller/private erasure and retained whole MM bytes.
All three native VMs pass; the final fresh qualification and frozen replay pass
203 user-memory and 80 process-memory models. Two earlier reader/test-discovery
failures are preserved and reproduced. The preceding full 383-test compiler
suite is referenced over unchanged inputs, not rerun. The kernel, C workload
and application bytes remain unchanged. With the prior stat prefix, 76 sites
have selected normal-return evidence; historical first-reach remains 89/91.
Every-path, continuous/private-loan/fatal, production and initial Linux acceptance
remain unfinished.

The subsequent [interface caller-return cohort](step-4-process-memory-ownership.md#normal-return-callers-in-ordinary-interface-cohorts)
passes the existing poll, pipe, storage and serial VMs and adds thirteen sites,
bringing selected normal-return evidence to **89/91**. Both actual outer adapter
alignments and complete caller/private erasure are observed. The original new
reader's null-field failure is retained and reproduced; its corrected replay
and six supplementary checks pass, including 203 user-memory and **82**
process-memory models, without a VM rerun. Kernel/application bytes and the
original interface checks remain unchanged. Two review comparison errors are
also retained. Offsets 88,215 and 94,687, every-path/lifetime/fatal/publication,
production and full initial Linux requirements remain open.

The subsequent [conditional callee graph](step-4-owned-user-extents.md#stage-3-conditional-linked-callee-graph)
checks 71,457 linked instructions, six registered callback sites and six guarded
jump tables with 98 entries. Its selected edge set closes under explicit
entry/stability/call-return assumptions, with `qualification_complete=false`.
All 219 user-memory and 82 process-memory models and eleven altered native-record
controls pass; frozen replay preserves the graph and reproduces the retained
recovery-reader failure. No VM or kernel rebuild runs. Helpers 88,215/94,687,
global entry/lifetime/effect/return proofs, production and initial Linux acceptance
remain unfinished; native selected return coverage stays 89/91.

The subsequent [saved boot/IDT binding](step-4-owned-user-extents.md#saved-boot-and-initial-interrupt-entry-binding)
checks the private packaged image against its ELF loads, BSS, transition,
initial descriptors and tables. Five additional bound entries expand the
conditional graph to 206,533 instructions and 995 function identities. Thirteen
offline image controls, 229 user-memory models, 82 process-memory models and
exact frozen replay pass. It also finds an advertised independent 64-bit boot
entry pointing into zero-filled payload, which requires an adapter correction.
This adds no native execution or production provenance. Actual loader/CPU state,
complete asynchronous effects, runtime entries/lifetime and the original Linux
acceptance remain open; the 89/91 native helper coverage is unchanged.

The subsequent [boot-header correction](step-4-owned-user-extents.md#boot-header-advertisement-correction)
clears the unimplemented independent 64-bit entry advertisement in adapter
revision 154. A fresh source-built process-MM Q35 regression passes; its kernel
is byte-identical and its complete image changes only at header byte `0x236`.
Two targeted compiler tests, 230 user-memory tests, 82 process-memory tests and
the surrounding checks pass, with exact saved-data replay. The initial full
compiler run was intentionally stopped after identifying legacy debugger-injected
kernel-state cases and remains incomplete. The corrected native component is
unpublished; separate loader, full fatal/entry/lifetime/production and original
Linux acceptance obligations remain open.

The subsequent [saved gateway model](step-4-owned-user-extents.md#saved-pre-invocation-gateway-checks-and-retained-diagnostics)
checks 20,504 cases over four compiled gateways against an independent selected
pre-invocation predicate. Thirty-six weakened-guard controls and 248/82 model
tests pass, with exact frozen replay. Retained files also establish completion
of 36 predecessor diagnostic cases before the earlier stop, superseding the
previously unknown reach; the full compiler command remains interrupted. This
is fresh host interpretation and read-only inventory, with no new VM execution,
legacy-test removal, owner authority or production activation. Other operations,
real entry/caller/owner/lifetime and full original Linux acceptance remain open.

The [repeated-source milestone](step-4-repeated-source-tail-traversal.md) now has
a source-only tail-plan inspector and an ordinary byte-traversal source.
All 636 frontend and 295 compiler tests pass. Carried-value/storage-reuse proofs,
native execution and real allocator integration remain its subsequent stages;
this does not add an executed kernel capability.

## Current executed capabilities

Shared regular names now support hard links and rename/replacement/exchange
through actual ordinary source loans. The
[current qualification](step-4-shared-namespace-transactions.md) passes 2349 Rust
tests, 230 Topal VM observations, 51 unchanged BusyBox workloads and 45 lab
publication contracts. All four chmod-family calls retain shared inode behavior
under V6 canonical metadata admission. This covers the prepared root and bounded
object kinds; general credentials and filesystems remain required below.

The subsequent [frame-owner model repair](step-4-frame-allocator-readiness.md)
passes all 239 semantics tests and locked workspace all-target checking. It
strengthens the reference allocator's authority, refusal and range checks;
general native allocation remains required.

The [systems implementation maintenance](step-4-modular-systems-implementation.md)
restores the existing size ceiling across all 381 owned Rust sources. Complete
workspace checks, preserved function/assertion inventories and an independently
compared fresh primary VM pass. This changes no kernel capability or normative
contract; the preceding 137 VM observations remain separately retained evidence.

- Independently bound ordinary region instances, with exact caller-derived
  identities, separate private code/data/hooks and disjoint temporary storage.
  Root zero-fact Boolean and file-position two-fact callbacks coexist under one
  frame ABI; false root completion clears temporary storage before refusing
  owner resumption. Legacy contexts remain separately selectable. See the
  [instance report](step-4-instance-scoped-region-actions.md).

- Bounded framed inputs for ordinary region functions: exact caller-declared
  zero-to-sixteen Nat facts, full-u64 transport, complete immutable input-frame
  ownership/lifetime and stack/allocation evidence. The existing file-position
  caller supplies its two facts through owned staging, with complete cleanup
  and a separately selected legacy-ABI execution control. See the
  [framed-action report](step-4-framed-region-actions.md).

- Complete allocated code/read-only sections for every selected finite/numeric
  policy slot, including relocated tables, with exact object/manifest/linked
  bindings and independent changed-byte boot refusal. Source/native interfaces,
  resource certificates and caller/cleanup contracts retain their meanings.

- Complete immutable Unit/action region inputs bound independently of code,
  with exact object-to-linked comparison and changed-literal boot refusal;
  Unit entry ABI and empty-data functions retain their contracts.

- Ordinary Topal arithmetic and imported byte codecs update actual persistent
  shared file-position fields under an exclusive controller grant. Real syscall
  integration supplies effective base/count, preserves append/alias/fork/exec
  behavior and proves temporary cleanup/history retirement; positional/zero/EOF/
  error paths issue no action.

- Ordinary effectful Topal byte helpers on actual root-owned storage, suspended
  owner access, dynamic output guards and complete arena/control/retired-stack
  erasure before owner resumption, with physical debugger/refusal evidence.

- Positional pread64/pwrite64 over sparse and immutable files, invocation-owned
  offsets, Linux append placement and unchanged shared description positions.
- Named RAM files with creation/exclusive/truncating opens, independent positions,
  unlink-open lifetime, exact long directory records and complete reclamation.
- Versioned ordinary Topal file-open disposition for existing and missing targets,
  named/anonymous creation and truncation, with frozen compatibility.
- An ordinary Topal Boolean/Enum policy library with source-bound code ownership,
  actual helper calls, native ABI and stack evidence, and representation adaptation.
- Ordinary Topal numeric deadline policy using shared arbitrary-precision algorithms,
  exclusive owned arena lending, allocation/stack proofs and complete temporary erasure.
- Closed ordinary source-module snapshots for the selected policy interfaces, including
  transitive helpers, real module debug locations and digested dependency bytes.
- Nested immutable numeric Records with named fields/reconstruction, complete
  aggregate stack/allocation bounds and an imported structured deadline policy.
- Bounded immutable integer Arrays with checked Optional reads, exact per-entry
  allocation bounds and imported collection helpers using shared ordinary runtime.
- Source ELF64 header interpretation over copied owned bytes, precommit exec
  refusal, independently selected header/time policies and complete reclamation.
- Versioned ordinary source selection of 70 Linux operations plus Unsupported,
  with frozen 55/57/59/61/65-operation compatibility, actual nominal tag adaptation and
  cleanup before native argument/handler access.
- Source process-ID/cursor transitions over immutable Record snapshots, named
  scalar result extraction and owned state publication after complete cleanup.
- Actual ordinary identity-state Records retained between callbacks, with
  published graph borrowing, independent successor preparation, cleanup before
  publication, last-borrow retirement and complete store reclamation.
- Complete source-produced nested state with Boolean history, full 64-bit
  creation counts, ordinary nested presentation order and shared checked layout/
  projection/native validation over independently owned successor graphs.
- Generated privileged entry/return, checked memory/translation ownership,
  kernel contexts, notifications, clock/deadline preemption and complete rollback.
- A supplied static ELF in the qualified mapping profile, real user execution,
  caller-owned argv/environment, repeated exec and normal exit status.
- One independently owned child with private memory/registers/TLS, shared inherited
  descriptions, child exec/exit, restored parent and once-only native wait.
- Cooperative handoff between both live processes, native WNOHANG/blocking child
  wait, independent saved continuations and complete active/inactive teardown.
- Shared anonymous pipes with checked atomic/partial transfers, EOF, exact
  read/write readiness, native metadata and blocked-owner cancellation.
- Shared file descriptions and offsets, descriptor flags/aliases, an immutable
  boot-root namespace, cwd/directory observations and prepared root/PID/UTS views.
- Owned sparse RAM-file storage in `/tmp`: four named/anonymous regular
  objects over eight shared pages, actual read/write/seek/truncate,
  coherent directory/file metadata, private umask, alias/fork/exec sharing and
  complete last-reference and active/inactive termination reclamation.
- Signal registration/masks without user delivery; actual RTC seconds; borrowed
  monotonic time/resolution and relative sleeps with source-defined saturation.
- Unmodified pinned BusyBox utilities and interactive shell builtin/cwd/input
  cycles, file redirection/append/reopen/list/remove and command substitution through
  shared services, including transfers beyond FIFO capacity. Unknown syscall
  selectors return ENOSYS.

The [current runtime report](step-4-positional-file-transfers.md) records supplied
offsets, append/error ordering, exact native positions and bytes, all four source
dispatch versions, active/inactive cleanup and independent model/native/Linux/VM
evidence. The [named-file report](step-4-named-volatile-files.md),
[source-plan report](step-4-source-file-open-plans.md) and
[sparse-file report](step-4-owned-volatile-files.md) retain their earlier qualified
identities and foundations. Earlier interfaces remain explicit compatibility
controls. Each report identifies its scope and limitations. A successful bounded
witness does not establish general Linux compatibility.

## Remaining acceptance work

The [shared namespace increment](step-4-shared-namespace-transactions.md)
qualifies independently owned entries/inodes, ordinary source actions, all five
V6 adapters and changed table consumers. Its 47 namespace VM observations cover
refusals, source faults, clock failures, lifecycle, physical cleanup and unchanged
mv/ln workloads. The complete 230-observation refresh and all 45 publication
contracts pass; full initial acceptance remains below.

The [reusable-page action stage](step-4-source-ram-page-allocation.md) was qualified
at the TK278 checkpoint:
ordinary Topal updates the real filesystem allocation map, and the controller
validates exact deltas before association publication. Its portable model,
independent first/last-fit source components, actual x86-64 owner binding and
21 targeted VM dispositions pass, alongside 137 freshly repeated preceding
VM observations and all 42 lab contracts.

After the user freed host RAM, complete Rust qualification passed under the
unchanged memory policy: all-target workspace checking, all 2261 tests across
41 targets, and the separate doc-test command. The
[exact record and logs](tools/rust-qualification/results/tk278/final/qualification.json)
bind the qualified revision and tool identities. Formatting and the 2000-line
Rust ceiling also pass. Qualification corrected three stale controls: a legacy
fixture selecting the new page declaration, the systems-rule count, and the
provider-object relocation/import expectations. The latter now checks both
allocator profiles and proves that its forward descriptor reference has a
matching strong local BSS definition. The earlier failed attempt remains
archived. No production code or qualified kernel changed in those corrections.
The optional hosted workflow stays inactive; local qualification needs no
workflow-location exception.

This adds a bounded reusable RAM-page owner. General allocation and the initial
distribution/container/VM-hosting acceptance remain unfinished.

The next [unsigned-field stage](step-4-unsigned-region-fields.md) defines explicit
portable encodings on existing borrowed regions. Its actual-owner model and
all 190 semantics tests pass, with nine new encoding/refusal/lifetime tests.
Typed source, exact runtime/cost binding and independent native components now
pass: all sixteen formats, 92622 C calls and both byte-order GDB observations
over actual source values, payload access and complete temporary erasure.
The current file-position codec now uses the checked eight-byte store: its
complete temporary bound is 464 bytes and its combined owning stack is 712.
All eight source/native/binding tests and thirteen fresh targeted VM observations
pass, including actual field/primitive/cleanup evidence and frozen bytewise
interface controls. Complete locked Rust qualification now passes all 2280 tests
across 41 targets, all-target checking and the separate doc-test command, with
the [exact record/logs](tools/rust-qualification/results/tk279/final/qualification.json)
archived. Its complete affected machine cohort now passes **158 fresh VM
observations**, including forty unmodified BusyBox workloads; all **42 lab
publication contracts** pass. The existing source arena and core language
meaning are unchanged. This qualifies the unsigned-field increment; the initial
acceptance areas below remain unfinished.

The current [shared-inode mode stage](step-4-shared-inode-modes.md) executes all
four chmod-family calls through an ordinary source action on actual regular,
directory and pipe metadata. Its first two commits define the shared-state and
actual-loan models and qualify 36906 independent native component calls. The
third stage selects 65 operations, binds canonical inode geometry and complete
12208/1296/1544-byte temporary/source-stack/combined-stack bounds, passes 33
pinned Linux comparisons, twelve physical VM dispositions and five unchanged
BusyBox chmod/stat/shell workloads. Complete owner-byte deltas, actual Nat facts,
registers, frame/arena/retired-stack reclamation, generation lifetime,
inactive-child cleanup and pre-entry/post-store refusal controls pass. All 264
compiler unit tests, 628 language tests, 209 semantics tests, locked all-target
checking and four specification/requirement coverage checks pass. The complete
committed Rust rerun passes all **2305 tests across 41 targets**, locked all-target
checking and the separate doc-test command, with the
[exact record/logs](tools/rust-qualification/results/tk280/final/qualification.json)
archived. The complete affected machine cohort passes **176 Topal VM
observations**, including **45 unchanged BusyBox workloads**; all **43 lab
publication contracts** pass. Its [final manifest/logs](labs/qemu/x86_64/results/tk280/final/qualification.json)
retain current record hashes and exact counts, separately preserving failed
attempts. Host safeguards and core language meaning are unchanged. This qualifies
the inode-mode increment; preceding-kernel evidence remains historical and the
original acceptance areas below are unfinished.

Ordinary effectful functions now execute over actual
[borrowed kernel regions](design/borrowed-kernel-regions.md). The
[model foundation](step-4-borrowed-region-model.md) and
[source/object stage](step-4-source-region-functions.md) lead to the
[root invocation report](step-4-root-region-invocation.md): actual owner bytes,
ordinary helper frames, dedicated root hooks and physical cleanup. The
[persistent-field report](step-4-persistent-region-actions.md) adds a real
subsystem operation: ordinary source arithmetic and a checked codec on the
actual shared eight-byte position, with repeated invocation/terminal cleanup.
General persistent allocation, broader ownership and kernel subsystems still
need implementation and qualification.

The [framed-input refinement](step-4-framed-region-actions.md) removes the fixed
two-scalar transport restriction for qualified source objects while retaining
exact per-caller signatures. It changes no Linux operation or core-language
meaning and does not supply general persistent allocation or subsystem coverage.

The [instance refinement](step-4-instance-scoped-region-actions.md) removes the
single-object naming restriction and binds each qualified caller independently.
It retains the ordinary signature/frame transport and first integrates root and
field owners; general persistent allocation and broader callers remain required.

The [allocator and storage readiness inventory](knowledge/common/allocator-readiness.md)
connects the approved frame/region ownership and ordinary recursion contracts
to current compiler restrictions. General allocation still requires workload-
derived extents, proven repeated source execution and complete temporary and
persistent lifetime evidence.

| Area | Required result | Current limit |
| --- | --- | --- |
| Freestanding Topal libraries | Kernel policy/subsystems in ordinary Topal modules over qualified machine elements, as approved in Step 2 | Ordinary byte helpers with actual root loans and persistent file-position actions, explicit controller exclusion, complete code/data binding and cleanup; finite Boolean/Enum and bounded numeric policy with closed imports, immutable Records/Arrays, checked Optional reads, copied header interpretation, nominal syscall selection and source-produced nested retained identity state; broader types, general persistent allocation and subsystem effects remain; native adapters still carry substantial Linux policy |
| Processes and execution | Process/thread creation, wait, general executable/mapping selection, dynamic ELF and libraries | Initial parent and one additional resumable child. One pinned static executable/mapping profile. [Hosted replacement checks](step-4-runtime-environments.md#replacing-an-ordinary-program) cover copied input, proposed ELF positions, a new main object, descriptor state and confirmed auxiliary bytes. Live access, allocation, mapping and dynamic startup remain open. |
| Signals and scheduling | Delivery, interruption/restart, multiple runnable users, lifecycle and synchronization | Registration/masks, private thread registrations, kernel-context foundations, cooperative pair handoff and child/FIFO waits; no general user preemption, fairness or signal delivery |
| Filesystems/devices | Writable storage, root mount, general VFS and actual distribution device interfaces | Immutable boot files, `/tmp` and four named/anonymous sparse RAM files over eight shared pages; linked-file create/reopen/unlink, positional transfers and dynamic directory records; hard links and rename/replacement/exchange over independent entry slots; no persistent storage or new directories; four shared FIFOs and qualified serial/entropy/time hardware; broader pipe controls and nonignored SIGPIPE remain |
| Board descriptions and Device Tree | Interoperate with the DTS-to-DTB toolchain, validate DTB inputs and selected board bindings with provenance (`LK-DT-001`–`004`) | [Hosted DTB decoding, simple-bus translation and provider references](step-4-device-tree.md) and [binding inventory](knowledge/common/device-tree.md). Native consumption, other bindings and device construction remain open. |
| Networking and isolation | Network stack, namespaces, credentials/capabilities, cgroups and other retained UAPI contracts | Research/design plus bounded initial-process views |
| Reference distribution | Replace the Step 3 kernel and run declared command-line corpus from its ordinary prompt | Toolchain-gate VM and static BusyBox corpus |
| Containers | Docker and Podman acceptance in the replacement-kernel VM | Reference Linux controls only |
| VM hosting | Declared guest VM operation through Linux-compatible virtualization interfaces | Guest execution under QEMU only |
| Full pinned UAPI | Complete retained interface inventory and regression/drift evidence | Explicitly qualified subsets; ENOSYS does not imply implementation |

These are existing initial-plan/Step 2 obligations, not new scope. See the
[Step 2 architecture](design/topal-kernel-architecture.md),
[gap analysis](design/topal-gap-analysis.md), [baseline](baseline.md) and
[Step 3 reference VM](step-3-report.md). Systems-only refinements proceed under
standing authorization; a necessary core-language design change still requires
a human decision. Human merge remains required, without pausing implementation
merely because a PR is open.

## Review packaging

[PR #1027](https://github.com/matslil/topal/pull/1027) merged the earlier
Step 4 work and text-only artifact policy into `main` at `d474409854eb`.
The [follow-up PR #1041](https://github.com/matslil/topal/pull/1041)
ends at stage 464. The [language review](https://github.com/matslil/topal/pull/1043)
builds on that work. The [design review](https://github.com/matslil/topal/pull/1044)
builds on the language review and includes the plan in a separate
commit. Verify the current bases and heads before further work.
Earlier PRs retain their historical evidence. Each merge remains a
human decision.

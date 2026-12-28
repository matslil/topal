# Inspect a board file with Topal

Use this offline check when a node, property or address in a small board
fixture differs from the expected description. The [Topal decoder](../../kernel/firmware/device-tree.t)
owns DTB validation, property interpretation and translation. The
[report reader](inspect_dtb.py) feeds it data and presents its result as
JSON. The reader never runs the board, accesses a device or launches a VM.

## Try the x86-64 fixture

Run from the repository root with the [hosted interpreter built for this checkout](../../step-4-device-tree.md#hosted-verification).
Set `DTC` to the installed compiler path if `dtc` is absent from PATH.
Use the checked-in source or another trusted local fixture. Source
compilation can resolve includes, so inspect the inputs before invoking
`dtc`. The reader itself accepts only a saved blob.

```sh
rtk proxy mkdir -p linux-kernel/.cache/x86_64
board_dir=$(rtk proxy mktemp -d linux-kernel/.cache/x86_64/board-XXXXXXXX)
rtk proxy "${DTC:-dtc}" -I dts -O dtb -V 17 -o "$board_dir/board.dtb" linux-kernel/labs/qemu/x86_64/device-tree/board.dts
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/inspect_dtb.py "$board_dir/board.dtb"
```

Check the SHA-256 digest against the input you meant to inspect. On the
[fixture](../../labs/qemu/x86_64/device-tree/board.dts), find
`/bus@1000/serial@8`. Its `available` value should be false and its
register entry should show the following values.

```json
{"local": "0x8", "length": "0x8", "root": "0x1008"}
```

Compare `properties_hex.reg` before comparing translated addresses. The
raw bytes of the console's register should be `0000000800000008`.
The parent bus has one address cell and one size cell. Its `ranges` entry
maps child offset 0 to root address 0x1000. An absent mapping leaves
`root` null. Neither a translated address nor local availability proves a
working driver.

## Check a provider reference

Use the [provider fixture](../../labs/qemu/x86_64/device-tree/providers.dts)
with the same temporary directory and tools.

```sh
rtk proxy "${DTC:-dtc}" -I dts -O dtb -V 17 -H epapr -o "$board_dir/providers.dtb" linux-kernel/labs/qemu/x86_64/device-tree/providers.dts
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/inspect_dtb.py "$board_dir/providers.dtb"
```

Check `phandle_index_valid` first. If it is false, compare the raw
`phandle` and `linux,phandle` definitions for conflicts or invalid values.
No provider lookup can be trusted in that tree. If it is true, each
provider has a numeric `phandle` that is distinct in purpose from the
node's structure offset in `id`.

Find `/client` and check its `references`. The middle entry of `clocks`
should be `{"phandle": 42, "provider": "/controller", "arguments": [7]}`.
The same controller takes two arguments for `resets` and one for
`power-domains`. It stays disabled even though all references resolve.
The first and last clocks point to `/oscillator` and have no arguments.

An absent property has no entry in `references`. A null list means
resolution failed. Look up that property in `reference_errors` for the
[reason and byte offset](../../step-4-device-tree.md#failed-provider-lookups).
For example, `{"reason":"missing-provider","byte_offset":8}` points to
the third four-byte cell in the raw property. Compare that handle with
the provider index. A `truncated-arguments` error instead calls for
comparing the provider's cell count with the remaining bytes. Reference
resolution covers the three [supported lists](../../step-4-device-tree.md#provider-references).
The reader also preserves raw property bytes.

## Check block ticket reservations

Review the [driver](../../kernel/drivers/block-tickets.t) and
[fixed examples](test_block_tickets.py). The workspace contains
only that module and the numeric caller. Compare the [receipt and
remaining range](../../step-4-root-block.md#reserving-tickets-on-one-device)
after each request, including an old proposal submitted against
the new cursor. Check both device labels and each boundary. No
queue, volume or executable payload is needed.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_block_tickets.py -f -v \
  BlockTickets.test_supply BlockTickets.test_refusals
```

## Check a root partition read

For a question about the Debian root, read only the [manifest](../../labs/qemu/x86_64/manifest.json)
and the two saved `facts.block_devices` inventories in the [verification report](../../labs/qemu/x86_64/results/verification.json).
Look for `topal-root` on `vda` with `/dev/vda1` mounted at `/` as ext4
in both records. Neither inventory gives an exact partition extent.
Stop there for a question about the recorded layout.

The [block cases](test_block_read.py) use those files as data and
invent the partition start, lengths and contents. Inspect the
[reader](../../kernel/drivers/block-read.t), [sector conversion](../../kernel/transport/virtio-block.t),
[board selection](../../kernel/arch/x86_64/board/q35-root.t), [hosting](published_directory.py)
and [compiler output checks](test_compiled_policy.py) before running.
The [Q35 script](../block/x86_64/q35-read.t) combines the former
root, board, combined and last-sector cases and checks the disabled
queue. [Run it directly in Topal](../../source-review.md#check-the-q35-disk)
or include the independent Linux record and compiler checks below.
The 16 cases check alignment, transfer order, owner changes, error
delivery and byte selection. Stop on the first failure.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_block_read.py -f -v \
  BlockRead.test_bounds BlockRead.test_plan BlockRead.test_refusal \
  BlockRead.test_wide BlockRead.test_sequence BlockRead.test_status \
  BlockRead.test_routing BlockRead.test_payload BlockRead.test_partition \
  BlockRead.test_units BlockRead.test_transport BlockRead.test_errors \
  BlockRead.test_root BlockRead.test_delivery BlockRead.test_middle BlockRead.test_pieces
```

The [nine filesystem cases](test_ext4.py) use an invented superblock.
Every header case selects the [checksum](../../kernel/checksums/crc32c.t),
[extent](../../kernel/filesystems/ext4-extents.t) and
[directory](../../kernel/filesystems/ext4-directory.t) modules explicitly.
The controls expect a zero residue for a single zero byte seeded with
zero, no address for a one-byte block map and rejection of a one-byte
directory block.
The [geometry reader](../../kernel/filesystems/ext4.t) should receive
the same 1024 bytes from two 512-byte replies and from the middle
of a 4096-byte reply. Check byte 339 in the wide block count. Its
nonzero value makes the volume too large for the selected partition.
The [geometry prefix](../../step-4-root-block.md#primary-ext4-record)
must include this byte. Neither transfer qualifies a mount.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_ext4.py -f -v \
  Ext4.test_primary Ext4.test_four_k Ext4.test_identity \
  Ext4.test_shape Ext4.test_legacy Ext4.test_wide \
  Ext4.test_geometry Ext4.test_groups Ext4.test_records
```

See [results and limits](../../step-4-root-block.md). No disk image,
block device, lab runner, VM or guest program is needed.

## Check the Q35 root assignment

Review the [ticket supply](../../kernel/drivers/block-tickets.t),
[board](../../kernel/arch/x86_64/board/q35-root.t), [queue](../../kernel/transport/virtio-block.t)
and [invented inputs](test_q35_root_plan.py) before running the
[hosted comparison](published_directory.py). Expect identity ticket
55 and [table tickets](../../step-4-root-block.md#assigning-the-q35-identity-and-table-reads)
starting at 56. Confirm that a changed transfer limit invalidates the
identity even when the device, generation, ticket and name match.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_q35_root_plan.py -f -v \
  Q35RootPlan.test_identity Q35RootPlan.test_assignment Q35RootPlan.test_session Q35RootPlan.test_return
```

For the [complete handoff](../../step-4-root-block.md#from-one-reservation-to-the-first-ext4-request),
review the [table and queue inputs](test_q35_root_load.py),
[sector receipts](test_virtio_message.py), [GPT scheduler](../../kernel/drivers/gpt.t)
and [ext4 reader](../../kernel/filesystems/ext4.t).
The fifth table entry needs a second sector. Expect the same first
ext4 sector with a later ticket. Check that the corrupted table
and insufficient remaining grant each prevent the filesystem read.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_q35_root_load.py -f -v \
  Q35RootLoad.test_primary Q35RootLoad.test_short_page Q35RootLoad.test_bad_table Q35RootLoad.test_short_budget
```

For the [full root sequence](../../step-4-root-block.md#from-q35-identity-to-the-prepared-directory),
review the [primary fixture](test_ext4_root_prepare.py), [descriptor
and inode](test_ext4_inode.py) and [map](test_ext4_allocation.py).
Compare all three slices of the shared descriptor sector. Reject a
changed assignment even when the partition is unchanged.
Check the [selection before each read](../../step-4-root-block.md#checking-the-selection-before-each-read)
as well as at release. Run the synthetic metadata cases separately
from the queue comparison.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_ext4_root_prepare.py -f -v \
  Ext4RootPreparation.test_selected_requests Ext4RootPreparation.test_assignment \
  Ext4RootPreparation.test_schedule Ext4RootPreparation.test_single Ext4RootPreparation.test_group_failures
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_q35_root_load.py -f -v \
  Q35RootLoad.test_recovery Q35RootLoad.test_directory
```

The [selected open](../../step-4-root-block.md#looking-up-a-file-on-the-original-queue)
requires the original assignment and exact directory permission.
Compare the selection and previous opening behavior separately.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_ext4_root_prepare.py -f -v \
  Ext4RootPreparation.test_selected_open Ext4RootPreparation.test_handoff \
  Ext4RootPreparation.test_exhausted Ext4RootPreparation.test_single_handoff Ext4RootPreparation.test_open
```

Leave the combined `Q35RootLoad.test_file` comparison paused. The
last confirmed stage was the single-file interpreter result. The
runner reported signal 15 for its direct child. Both hosted builds
and executable comparisons remain unverified. Keep this gap separate
from the successful directory and selection cases above.

## Check repeated root opens

The [session cases](test_ext4_root_session.py) reuse the
[preparation fixture](test_ext4_root_prepare.py). The caller
supplies invented metadata, permissions and queue outcomes.
Check the cursor after both refusal and admission against the
[session sequence](../../step-4-root-block.md#reusing-the-prepared-root-for-separate-opens).
For [assignment changes](../../step-4-root-block.md#checking-the-assignment-on-a-retained-mount),
keep the partition and requested prefix fixed. Check that either
changed bound, different capacity or missing selection withholds
the budget and both reads without consuming a ticket.
The [issued lookup](../../step-4-root-block.md#keeping-the-lookup-with-its-mount)
keeps the active component with the session. Check cancellation
after a changed selection, the retained cursor and the terminal
file result against a different owner. Leave
`Ext4RootSession.test_issue_owner` paused. Both interpreters passed
before the runner reported signal 15 without a confirmed build.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_ext4_root_session.py -f -v \
  Ext4RootSession.test_assignment Ext4RootSession.test_pin Ext4RootSession.test_refusals \
  Ext4RootSession.test_bounds Ext4RootSession.test_reuse
```

The [renewal comparison](../../step-4-root-block.md#renewing-the-root-ticket-range)
also selects the [ticket driver](../../kernel/drivers/block-tickets.t).
Check both the driver's successor and the new range on the mount.
Confirm that the previous assignment and the full driver supply
both fail to identify the renewed mount.
For the [retained plan](../../step-4-root-block.md#binding-a-reservation-to-its-mount),
check the original four-ticket tail, the intervening driver cursor
at 29 and the five-ticket reservation. Change the reported remaining
supply independently of the receipt. Only the matching report
and pair of selections should move the mount to 29.
For the [board order](../../step-4-root-block.md#checking-the-issuing-volume-before-reservation)
check the original start at 11 even after the session advances to
21. A declined plan must carry no previous volume or ticket proposal.
For [open and stat](../../step-4-root-block.md#opening-or-inspecting-the-renewed-root)
check the two separate successors. Compare refusal before
confirmation with permission denial on a renewed interval.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_ext4_root_session.py -f -v \
  Ext4RootSession.test_renewal_prefix Ext4RootSession.test_confirmation Ext4RootSession.test_supply \
  Ext4RootSession.test_renew Ext4RootSession.test_proposal Ext4RootSession.test_receipt
```

The [stat admission and short-prefix comparisons](../../step-4-root-block.md#sharing-the-root-between-stat-and-open)
select the four original filesystem and checksum modules. Check the
grant and the boundary with a subsequent operation.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_ext4_root_session.py -f -v \
  Ext4RootSession.test_stat_access Ext4RootSession.test_short_prefix
```

Leave `Ext4RootSession.test_stat_then_open` paused. The combined
case passed both interpreters before the bounded runner reported
signal 15 for its direct child. Neither compiled build was confirmed.

The [first file window](../../step-4-root-block.md#reading-the-file-with-the-remaining-lookup-tickets)
uses a single regular file open and the same four modules plus the
[extent tree](../../kernel/filesystems/ext4-tree.t). The caller
supplies the provider range. The reader obtains its own remaining
tickets from the completed lookup. Check the first selected bitmap,
the boundary after its delivery and the exact bytes offered.
Leave `Ext4FirstRead.test_file_grant` paused. The updated case
passed both interpreter modes but the runner reported signal 15
before the first build confirmation.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_ext4_root_session.py -f -v \
  Ext4FirstRead.test_file_bound Ext4FirstRead.test_data
```

The [mounted reader](test_ext4_mounted_read.py) uses the same
group and inode constructors with invented contents. Review the
[assignment cases](../../step-4-root-block.md#keeping-the-file-on-the-issuing-mount)
and the selected modules before running them. Compare observations
against an overlapping range with reports against that range.
The latter must cancel the read. Check the last ticket when the
bitmap fits and the stored data does not.
An unfinished lookup must withhold the file order even with a
valid mount, a proposed file grant and enough device tickets.
Leave `Ext4MountedRead.test_withdrawal` paused after signal 15.
Both interpreters passed. Neither build was confirmed.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_ext4_mounted_read.py -f -v \
  Ext4MountedRead.test_pending_order Ext4MountedRead.test_assignment Ext4MountedRead.test_exhausted
```

For [mounted collection](../../step-4-root-block.md#confirming-mounted-bytes-with-the-vfs)
check the assignment at submission and on return to the VFS.
Leave `Ext4MountedCollection.test_receipt` and
`Ext4MountedSlot.test_publication` paused after signal 15 in
each run. Both interpreters agreed. Neither build was confirmed
for either case. The initialized file case adds the descriptor
adapter, slot table and immutable file owner. Compare the next
offset after accepting or withholding the same byte confirmation.

The [two-piece read](../../step-4-root-block.md#reading-across-a-hole-with-one-vfs-call)
uses synthetic ext4 records and a single positional VFS call.
The [fixture](test_ext4_mount_transfer.py) checks the original
request, hidden partial result, bitmap and data requests, final
five bytes and refusal of a fresh call at the same suffix.
Leave `Ext4MountTransfer.test_crossing` paused. Both interpreter
checks passed before signal 15. Neither compiled build was confirmed.

The [next window](../../step-4-root-block.md#checking-the-whole-mounted-read-before-spending-a-ticket)
starts on either side of a 1024-byte hole. Compare one file ticket
with two. Check that the retained mount budget cannot make up a
shortfall. Select each case separately so the second result does
not depend on the first compilation.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_ext4_mounted_read.py -f -v Ext4MountedWindow.test_short_tail
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_ext4_mounted_read.py -f -v Ext4MountedWindow.test_exact_tail
```

The [mounted file reservation](../../step-4-root-block.md#reserving-tickets-for-a-mounted-file)
adds the ticket driver to the same file with a leading hole.
Check the new grant against both the file and mount limits.
Leave `Ext4MountedWindow.test_fresh_volume` paused after signal 15.
Both interpreters agreed. Neither build was confirmed.

The [installed slot comparison](../../step-4-root-block.md#reading-through-the-installed-slot)
adds the x86-64 descriptor adapter, table and immutable file owner.
Check the provider interval from the installed reference, the storage
exchange and the next read after matching and mismatched copy receipts.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_ext4_root_session.py -f -v \
  Ext4SlotRead.test_delivery
```

Leave `Ext4SlotRead.test_second_read` paused. The
[next read through EOF](../../step-4-root-block.md#following-the-same-descriptor-to-eof)
adds the [ticket driver](../../kernel/drivers/block-tickets.t).
Both interpreters checked the second read beyond the mount's grant
and EOF without another provider request. The bounded runner
reported signal 15 for its direct child before confirming the first
hosted build. Both compiled results are unknown.

## Check partition discovery

Review the [scheduler](../../kernel/drivers/gpt.t), [reader](../../kernel/transport/virtio-block.t),
[invented records](test_gpt_discovery.py) and [hosted runner](published_directory.py)
before running a group. Use the same [source selection](#check-a-root-partition-read)
and stop at the first failure. All examples use ordinary values.
Leave disks, images and the VM idle.

The protective record and primary header spend two tickets. Five
128-byte entries require two more tickets on a 512-byte disk, one
on a 4096-byte disk. With only three tickets, the smaller unit must
stop before the first entry request. Check that the selected slot
stays private through the final checksum. The [handoff](../../step-4-root-block.md#returning-the-remaining-tickets-with-a-partition)
must preserve the starting ticket, next unused ticket, exclusive end
and byte budget together with the verified location.
Compare the [reservation estimate](../../step-4-root-block.md#sizing-a-gpt-reservation)
with exact and partial pages at each supported logical block size.
For the [current assignment](../../step-4-root-block.md#checking-a-table-assignment-during-discovery),
vary one field at a time before the final 128-byte request.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_gpt_discovery.py -f -v \
  GptDiscovery.test_budget GptDiscovery.test_start GptDiscovery.test_admission GptDiscovery.test_pages \
  GptDiscovery.test_grant GptDiscovery.test_empty_page GptDiscovery.test_logical_block \
  GptDiscovery.test_invalid GptDiscovery.test_cancel GptDiscovery.test_handoff \
  GptDiscovery.test_selected_requests
```

For [delayed release](../../step-4-root-block.md#rechecking-a-held-reply-before-release)
review the synthetic two-sector return and the device error,
short copy and cancellation. Keep the queue and byte request
fixed while changing only the result allowance. Check the
terminal decision, bytes, successor and outstanding drain key.
After [consumption](../../step-4-root-block.md#keeping-the-port-after-consuming-the-reply)
require the same port with no report or second release.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_virtio_reader.py -f -v VirtioReader.test_consumed_handoff VirtioReader.test_installed_release
```

In the [report tests](test_virtio_reader.py) a different view covers
the same physical bytes. It must receive neither the data nor the
port. After a match, compare the port returned for each failure
with the [logical read rules](#check-one-logical-read-across-transfers).
Repeat those checks through the [combined handoff](../../step-4-root-block.md#collecting-a-report-and-its-port),
including the original drain key on cancellation.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_virtio_reader.py -f -v \
  VirtioReader.test_waiting_report VirtioReader.test_matched_report VirtioReader.test_failed_report \
  VirtioReader.test_handoff VirtioReader.test_installed_handoff
```

The [combined case](test_virtio_root.py) assigns one interval
`[61, 64)`. Four entries fit one page. Check for sectors 0, 1 and
2 in order. A 1024-byte read at relative offset 1024 must then start
at sector 6146. The [separate filesystem comparison](#check-one-logical-read-across-transfers)
checks both that sector and the next before decoding the header.
See the [scope of the comparison](../../step-4-root-block.md#scheduling-partition-discovery).

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_virtio_root.py -f -v \
  VirtioRoot.test_discovery
```

## Check observations for one transfer

Review the [three event transitions](../../kernel/transport/virtio-block.t)
and the [synthetic observations](test_virtio_reader.py) before selecting
these comparisons. Follow the [same staging and failure checks](#check-partition-discovery).
The prepared reader must return the same five bytes whether the owner
submits each observation separately or hands over all three together.

Vary the submission identity independently for each record. Expect
`Prepared`, `Posted` and `Used` respectively. A delayed matching buffer
can complete the last case. A grouped observation must leave a partly
completed submission alone. A short control record and a device error
both withhold data, but only the latter can return an idle port.
For [successive used entries](../../step-4-root-block.md#checking-both-transfers-of-a-logical-read),
check the two slot offsets and the drain key after failure or cancellation.
When [all receipts are present](../../step-4-root-block.md#submitting-the-three-transfer-receipts-together),
compare both control representations and each stale token position.
For [incremental publication](../../step-4-root-block.md#building-both-parts-of-a-split-read),
acknowledge 24 operations on each transfer. Withhold the last
acknowledgement on the second and check cancellation and failure.
For [ordered collection](../../step-4-root-block.md#collecting-both-sectors-of-a-read),
try both aggregate transfer formats on the second prepared sector.
Check the second entry offsets, late first copy, short second copy
and device error. Only complete success releases the five bytes.
For a [configuration receipt](../../step-4-root-block.md#matching-a-configuration-receipt),
change the saved queue indication and try a generic empty completion.
Neither may release a prefix or lose the drain identity.
For [withdrawal](../../step-4-root-block.md#withdrawing-a-split-read),
keep the ticket while changing the region, offset, count or output
allowance. Inspect the second sector's labels and last release.
For [installed withdrawal](../../step-4-root-block.md#checking-the-installation-during-reader-cleanup)
keep the request fixed while changing each installation field,
then repeat with only one request field changed. Check both the
unfinished copy and the cancelled reader. A control label swap
must preserve all five bytes. Only the original pair can take the
second submission's cleanup.
For a [pending reader](../../step-4-root-block.md#rechecking-a-pending-read-when-storage-changes)
vary the original and the current pair separately. Check the
second copy before and after cancellation. A terminal result
must survive a later change in the current pair.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_virtio_reader.py -f -v \
  VirtioReader.test_used_fields VirtioReader.test_used_failure \
  VirtioReader.test_construction VirtioReader.test_construction_failure \
  VirtioReader.test_ordered VirtioReader.test_installed VirtioReader.test_ordered_failure VirtioReader.test_ordered_admission \
  VirtioReader.test_ordered_signals VirtioReader.test_ordered_withdrawal VirtioReader.test_ordered_retirement \
  VirtioReader.test_installed_retirement VirtioReader.test_installed_recheck \
  VirtioReader.test_ring_transfer VirtioReader.test_ring_keys \
  VirtioReader.test_transfer VirtioReader.test_transfer_keys \
  VirtioReader.test_partial_transfer VirtioReader.test_transfer_failure VirtioReader.test_transfer_order
```

The [complete comparison](test_virtio_root.py) uses the same invented
board and disk records as the separate checks. Follow the [six
submissions](../../step-4-root-block.md#from-disk-identity-to-ext4-in-one-application)
and verify that only the second ext4 transfer supplies geometry.
This hosted case needs no device, VM or guest program.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_virtio_root.py -f -v \
  VirtioRoot.test_discovery_to_ext4
```

## Check one logical read across transfers

Review the [read selection](../../kernel/drivers/block-read.t),
[driver](../../kernel/transport/virtio-block.t), [reader tests](test_virtio_reader.py)
and [hosted runner](published_directory.py). Use the same source
selection as the [block cases](#check-a-root-partition-read). Run
each group separately and stop at the first failed comparison.

For a five-byte read at relative offset 510, expect the last two
bytes of the first sector and the first three of the second.
The first buffer return must produce a new command without an
intermediate delivery. A short completion holds a broken queue
for drain. A complete I/O failure returns an idle queue after
the caller takes the error. Both withhold the first two bytes.
The status case checks two other replies in separate workspaces.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_virtio_reader.py -f -v \
  VirtioReader.test_start VirtioReader.test_admission VirtioReader.test_empty \
  VirtioReader.test_progress VirtioReader.test_complete VirtioReader.test_large_block \
  VirtioReader.test_cancel VirtioReader.test_broken VirtioReader.test_device_error VirtioReader.test_status
```

In the [combined comparison](test_virtio_root.py) use the existing
[queue path](#check-one-split-queue-across-requests) for identification
and GPT. Then pass the selected partition and one ext4 request to
the driver. Compare the two frames, withheld partial result, final
geometry and port state with the [storage report](../../step-4-root-block.md#completing-a-logical-read).
All device observations are synthetic.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_virtio_root.py -f -v \
  VirtioRoot.test_reader_to_ext4
```

## Check one ordered reader session

The [session cases](test_read_session.py) select only the
[block reader](../../kernel/drivers/block-read.t) and
[transport](../../kernel/transport/virtio-block.t) with fixed
observations. Check the [buffer request, drain key and final byte](../../step-4-root-block.md#keeping-the-admission-with-the-ordered-reader).
No board, disk image, guest or device access is involved.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_read_session.py -f -v \
  ReadSession.test_owner ReadSession.test_reply
```

## Check one split queue across requests

Follow the [hosted source selection](#check-a-root-partition-read)
and review the [port cases](test_virtio_port.py), [configuration](../../kernel/transport/virtio-config.t),
[queue](../../kernel/transport/virtio-block.t) and [reader](../../kernel/drivers/block-read.t).
These cases use numbers and byte lists, including invented observations
of publication, completion, buffer return and shutdown. A successful
test never establishes real transfer or ownership.

Check the full ordinal separately from the slot and 16-bit index.
At 65536 completed commands on a queue of depth 256 the next slot is
zero and the next index is one. A stale receipt must leave the current
command untouched. A short completion for the current submission must
stop new work. Closing the queue during the second piece must withhold
the entire read. Check that each of the three drain confirmations is
necessary. Run the following selections separately and stop on failure.

Check [buffer sizes](../../step-4-root-block.md#sizing-the-header-and-reply)
against the command key, including the status byte. Compare successive
submissions of a single read and refuse requests outside preparation.
For [message stores](../../step-4-root-block.md#checking-the-buffer-receipt)
compare a high sector with its packed header. Vary one label, queue
bound or command at a time and require an empty list on mismatch.
For [ordered construction](../../step-4-root-block.md#confirming-each-queue-operation)
compare each returned operation with the independent 17-sector
sequence. Include a failed final handoff, duplicate, skipped and
stale receipts. Check the original drain key after closure or failure.
For [suppression](../../step-4-root-block.md#resolving-notification-after-publication),
test both valid flag values and malformed records. Do not treat
notification as proof of completion.
For [ordered completion](../../step-4-root-block.md#collecting-one-submission-in-order),
compare every buffer label, field offset and operation number.
At an unchanged used index, expect a fresh signal only after
the provider has prepared the used ring again. Exercise a
substituted reply buffer and failed returns at every position.
For [direct descriptors](../../step-4-root-block.md#encoding-direct-block-descriptors),
compare the field bytes with the independent little-endian packing.
Match each [binding](../../step-4-root-block.md#binding-a-direct-descriptor)
to the full target span and check the three integer stores after it.
Inspect only the selected ends of the largest chain. The synthetic
caller needs no addresses, device access or large payload allocation.
Check the [two available writes](../../step-4-root-block.md#encoding-the-available-ring)
across both wrap points and require a matching prepared token.
For [used bytes](../../step-4-root-block.md#checking-the-used-ring-bytes),
keep the index sample separate from its optional entry. Confirm that
malformed fields retain the order for recovery.
For [ordered shutdown](../../step-4-root-block.md#retiring-an-ordered-submission),
try the aggregate stop flags, vary the ticket and buffer labels,
exhaust the status reads and fail each retirement. Confirm that
the failed step survives a second close without reissuing work.
Cross the [reset receipts](../../step-4-root-block.md#distinguishing-reset-reads-from-the-write)
while keeping the reported byte equal to zero.
For an [installed port](../../step-4-root-block.md#keeping-the-installation-between-commands),
compare a fully consistent receipt from a different domain with the
same receipt on an unbound port. Check each label again between
the two transfers of the [reader](test_virtio_reader.py).

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_virtio_port.py -f -v \
  VirtioPort.test_open VirtioPort.test_installed VirtioPort.test_budget VirtioPort.test_geometry \
  VirtioPort.test_reservation VirtioPort.test_wrap VirtioPort.test_publication \
  VirtioPort.test_buffers VirtioPort.test_buffer_stores VirtioPort.test_buffer_supply VirtioPort.test_buffer_sector \
  VirtioPort.test_begin VirtioPort.test_build VirtioPort.test_build_failure VirtioPort.test_build_identity \
  VirtioPort.test_notice VirtioPort.test_notice_failure \
  VirtioPort.test_collection VirtioPort.test_collection_wait \
  VirtioPort.test_collection_failure VirtioPort.test_collection_binding \
  VirtioPort.test_ordered_stop VirtioPort.test_cleanup VirtioPort.test_cleanup_failure \
  VirtioPort.test_cleanup_identity VirtioPort.test_reset_request \
  VirtioPort.test_bindings VirtioPort.test_descriptors VirtioPort.test_descriptor_bounds VirtioPort.test_reader_descriptors \
  VirtioPort.test_ring_update VirtioPort.test_available \
  VirtioPort.test_used_index VirtioPort.test_used_entry \
  VirtioPort.test_receipt VirtioPort.test_observation VirtioPort.test_invalid_completion \
  VirtioPort.test_reclamation VirtioPort.test_consumption VirtioPort.test_split_read \
  VirtioPort.test_read_status VirtioPort.test_close VirtioPort.test_drain VirtioPort.test_abort
```

The [combined case](test_virtio_root.py) uses the same fixed records
and libraries as the [board comparison](#check-virtio-read-and-identity-messages).
Check six successive commands on one port. The owner returns the
submission token and bytes. Only the expected frames specify which
sector should be read. Compare the stale, short and complete returns
for the final transfer with the [expected results](../../step-4-root-block.md#tracking-a-split-queue-request).

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_virtio_root.py -f -v \
  VirtioRoot.test_queue_to_ext4
```

## Check modern PCI block capabilities

The [PCI checks](test_virtio_pci.py) feed invented configuration
words to the [Topal walker](../../kernel/transport/virtio-pci.t).
Check each [link](../../step-4-root-block.md#following-the-block-capability-list),
the pending offset and the order of returned regions. A stale
lifetime, wrong function, overlap, malformed length or cycle must
invalidate the walk. No PCI device is accessed.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_virtio_pci.py -f -v \
  VirtioPCI.test_walk VirtioPCI.test_owner VirtioPCI.test_headers \
  VirtioPCI.test_links VirtioPCI.test_extensions
```

Check the [relative layout](../../step-4-root-block.md#selecting-the-block-register-regions)
with alternative capabilities, boundary offsets and zero or large
notification multipliers. Keep the assigned capacities synthetic.
For [interrupt status](../../step-4-root-block.md#selecting-the-interrupt-status-byte),
vary the mode observation and the one-byte extent. Check both
indications from the same byte, including a combined interrupt.
Check the [running fields](../../step-4-root-block.md#selecting-running-configuration-fields)
in order. Common and device offset 20 have different widths.
Check the [negotiation fields](../../step-4-root-block.md#locating-the-feature-fields)
against the [fixed exchange](test_virtio_negotiation.py). Require
each changed function or field to invalidate the corresponding row.
For [queue discovery](../../step-4-root-block.md#binding-the-initial-queue-fields)
swap the two regions and check that only the selector write at
step 19 carries an output. A block word needs all four bytes.
For [activation](../../step-4-root-block.md#locating-activation-fields)
check the two permitted writes in both directions. Change each
controller and field component independently.
For [queue references](../../step-4-root-block.md#locating-the-three-queue-references)
check the last eight bytes of a minimum common region. Require
the exact device, buffer label, domain, role and complete field.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_virtio_pci.py -f -v \
  VirtioPCI.test_regions VirtioPCI.test_notification VirtioPCI.test_bad_regions \
  VirtioPCI.test_interrupt_field VirtioPCI.test_interrupt_bits VirtioPCI.test_running_fields \
  VirtioPCI.test_feature_fields VirtioPCI.test_feature_reports \
  VirtioPCI.test_survey_fields VirtioPCI.test_survey_reports \
  VirtioPCI.test_reference_fields VirtioPCI.test_reference_reports \
  VirtioPCI.test_activation_fields VirtioPCI.test_activation_reports \
  VirtioPCI.test_preference VirtioPCI.test_gateway_limit
```

Check [root selection](test_virtio_pci_root.py) using the static
addresses from the [manifest](../../labs/qemu/x86_64/manifest.json).
Supply the root and seed with separate valid layouts. Require
the selected length to cover every negotiated field and reject
a sample when the device lifetime changes.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_virtio_pci_root.py -f -v \
  VirtioPCIRoot.test_source VirtioPCIRoot.test_offer VirtioPCIRoot.test_length VirtioPCIRoot.test_sample
```

Check the [root queue](../../step-4-root-block.md#checking-the-root-queue)
against that controller. Vary the queue count, size, offset, lifetime
and configuration length. Require space for a sector and the status
byte, then check enable and ready separately.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_virtio_pci_root.py -f -v \
  VirtioPCIRoot.test_queue VirtioPCIRoot.test_queue_source VirtioPCIRoot.test_queue_limits
```

Check the [three publication receipts](../../step-4-root-block.md#requiring-the-three-queue-references)
on invented buffer labels. Missing, crossed, repeated and extra
receipts must never admit a session. Verify both readbacks on the
complete sequence.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_virtio_pci_root.py -f -v \
  VirtioPCIRoot.test_population VirtioPCIRoot.test_receipts
```

Follow the [inquiry](../../step-4-root-block.md#from-pci-selection-to-partition-discovery)
from the same PCI function through the ready session. Check that
the transport reclaims the reply and the board confirms the serial
before offering a disk to the partition scanner.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_virtio_pci_root.py -f -v \
  VirtioPCIRoot.test_assignment VirtioPCIRoot.test_identified
```

## Check Q35 storage startup

For [ordered startup](../../step-4-root-block.md#from-ordered-features-to-partition-discovery)
review the [board](../../kernel/arch/x86_64/board/q35-storage.t),
[PCI reports](test_virtio_pci.py), [board examples](test_q35_storage.py)
and [hosted runner](published_directory.py). Expect all 15 operations,
the identity request at ticket 55 and partition discovery at 56.
Check the unchanged supply after refusal.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_q35_storage.py -f -v \
  Q35Storage.test_negotiation Q35Storage.test_negotiated_identity \
  Q35Storage.test_incomplete_exchange Q35Storage.test_negotiated_queue
```

For [ordered queue discovery](../../step-4-root-block.md#from-queue-selection-to-the-first-partition-ticket)
review the same inputs and the [queue reports](test_virtio_pci.py).
Check operations 16 through 29, the separate generation change
indication and the first partition ticket after a complete sample.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_q35_storage.py -f -v \
  Q35Storage.test_survey Q35Storage.test_survey_identity Q35Storage.test_survey_loss Q35Storage.test_survey_geometry
```

Check [publication before activation](../../step-4-root-block.md#requesting-storage-after-the-survey)
using the same survey. Verify that only an exact prefix can yield
the next buffer and that installation labels appear only after
three matching receipts.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_q35_storage.py -f -v \
  Q35Storage.test_survey_buffers Q35Storage.test_survey_buffer_failures
```

Check [publication on the board](../../step-4-root-block.md#publishing-the-surveyed-queue)
using the [three logical fields](test_virtio_pci.py). Follow each
preparation and confirmation separately. A failed operation must
withhold the next buffer, publication and activation requests.
Check the [retained parts](../../step-4-root-block.md#retaining-buffers-on-publication-failure)
at each possible stop and after a late success.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_q35_storage.py -f -v \
  Q35Storage.test_queue_publication Q35Storage.test_queue_preparation_loss Q35Storage.test_queue_publication_loss \
  Q35Storage.test_publication_stop Q35Storage.test_publication_hold
```

For [ordered board activation](../../step-4-root-block.md#activating-the-surveyed-q35-queue)
review the [activation replies](test_virtio_activation.py), their
[PCI fields](test_virtio_pci.py) and the [board caller](test_q35_storage.py).
Compare the pending field after each reply. Check the original ticket
supply on refusal and the first partition request after identity.
For [ordered completion](../../step-4-root-block.md#from-activation-through-the-first-interrupt)
follow the same installation through a joint interrupt. The caller
must withhold identity before copying the reply and after consuming it.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_q35_storage.py -f -v \
  Q35Storage.test_activation Q35Storage.test_activation_identity \
  Q35Storage.test_activation_binding Q35Storage.test_activation_refusal \
  Q35Storage.test_activation_completion Q35Storage.test_interrupt_inquiry
```

Review the [board sequence](../../kernel/arch/x86_64/board/q35-storage.t)
and [invented observations](test_q35_storage.py). Check that a
valid layout still accepts identity after refusing a stale read.
Compare two transfer limits. Confirm that a crossed function,
inconsistent sample or failed publication withholds the layout.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_q35_storage.py -f -v \
  Q35Storage.test_startup Q35Storage.test_function Q35Storage.test_publication
```

Check the [assignment](../../step-4-root-block.md#reserving-the-root-inquiry).
Use the returned supply for a later reservation. Expect the
original supply on refusal and no port layout or inquiry.
For [startup sizing](../../step-4-root-block.md#reserving-startup-tickets),
check the two disk units, a partial page and an interval one
ticket short. Keep the existing manual reservation cases.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_q35_storage.py -f -v \
  Q35Storage.test_supply Q35Storage.test_refused Q35Storage.test_sizing Q35Storage.test_shortage
```

Check the [identity return](../../step-4-root-block.md#returning-the-identity-and-port).
Require the matching submission and ticket. Check that the retained
reply still belongs to the original owner after a crossed receipt.
Vary the five session fields and five queue limits independently.
Check the [installation](../../step-4-root-block.md#checking-the-installation-through-inode-2)
after changing each control label. Require the original assignment
to fail and a fresh assignment to identify the new installation.
For the [Q35 notification](../../step-4-root-block.md#selecting-the-q35-notification-write)
use the original PCI field with queue index zero. Vary each part
of the receipt and move the field before acknowledgement.
For the [Q35 interrupt](../../step-4-root-block.md#matching-the-q35-interrupt-to-a-wait),
reuse the same synthetic byte for the two indications. Compare
the transaction fields independently and reject the first signal
receipt after the owner has returned to the wait.
Follow a [combined indication](../../step-4-root-block.md#keeping-the-queue-indication-through-revalidation)
through the [running queue check](../../step-4-root-block.md#rechecking-the-running-q35-queue)
and the original inquiry. Vary all seven parts of a device report.
Compare two offsets with both a shared and a displaced notification
field. Keep the generation unchanged when changing the segment count.
Keep the signal and configuration operations distinct. Confirm
that a replaced assignment or failed recheck preserves the drain key.
For [Q35 shutdown](../../step-4-root-block.md#stopping-the-q35-inquiry-after-a-change),
vary every controller and register field. From the rejected segment
count follow two status reads and check ticket 55 before the last
release. A crossed read must preserve the failed operation.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_q35_storage.py -f -v \
  Q35Storage.test_installation Q35Storage.test_identity Q35Storage.test_acknowledgement Q35Storage.test_binding \
  Q35Storage.test_notification Q35Storage.test_notification_receipt \
  Q35Storage.test_interrupt Q35Storage.test_interrupt_assignment Q35Storage.test_interrupt_receipt \
  Q35Storage.test_running_queue Q35Storage.test_running_reports \
  Q35Storage.test_reset_field Q35Storage.test_reset_result Q35Storage.test_reset_inquiry \
  Q35Storage.test_interrupt_recheck Q35Storage.test_interrupt_inquiry
```

For [one ordered startup](../../step-4-root-block.md#from-queue-publication-to-a-partition)
review the [caller](test_q35_startup.py), [board observations](test_q35_storage.py),
[invented GPT entries](test_gpt_read.py) and [hosted runner](published_directory.py).
Check the three read frames, notifications and interrupt indications,
refusal before the reply copy and the remaining ticket range.
Change the used ring after the copy and check that the [installed
handoff](../../step-4-root-block.md#matching-the-port-at-handoff)
withholds the report bytes and the port. Repeat between commands
and check that the next read has no frame.
Confirm that the modified second entry invalidates the table
even though the read succeeds and the first entry still matches.
For [root preparation](../../step-4-root-block.md#from-ordered-startup-to-the-ext4-root)
review the [synthetic ext4 inputs](test_ext4_root_prepare.py) as
data. Check tickets 59 through 62 and submissions five through
eight. The superblock spans two sectors and the inode occupies
the upper half of the final sector. Before the budget query took
the full selection, both interpreters passed and the runner then
reported signal 15 before confirming a build.
Leave `Q35Startup.test_root_session` paused. The following
selection covers only the partition boundary.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_q35_startup.py -f -v \
  Q35Startup.test_partition
```

Check the [partition handoff](test_q35_storage_scan.py) using
invented primary GPT sectors. Expect the first read on submission
two and the first unused ticket after scanning to be 59. Change
the segment limit without changing the transfer size and check
that the board withholds publication.
Compare two [entry limits](../../step-4-root-block.md#preserving-the-filesystem-allowance)
on one interval. A fifth slot requires a second 512-byte page.
For the [retained volume](../../step-4-root-block.md#keeping-the-partition-with-the-board-assignment)
check the two ticket boundaries and final byte. Try a changed
configuration after successful selection as well as during it.
For [renewal](../../step-4-root-block.md#renewing-the-volume-on-the-same-queue)
follow the intervening reservation from 74 to 82. Compare the
receipt, remaining supply and new volume. Try an overlapping
second interval and a changed queue. Check that the successor
supply is unchanged on refusal.
For the [paired report](../../step-4-root-block.md#confirming-both-volumes-on-the-same-queue),
compare a queue swap before and after the reservation. Both must
withhold the two selections. Only the latter consumes four tickets.
For [competing orders](../../step-4-root-block.md#checking-competing-reservations-at-submission)
check the cursor returned to the later reader after refusal.
Compare two disjoint volumes on the same queue and try each
request with both selections.
For the [sequence of orders](../../step-4-root-block.md#keeping-the-device-cursor-between-orders)
start once from the assignment. Carry each successor through the
next decision. Check that the same cursor on a different startup
interval or without the GPT limit cannot fund the original volume.
A device prefix must never supply a replacement volume.
Keep the proposed ticket split fixed and vary one volume field
at a time. Then submit an order for the file against the root
volume and check that the correct submission can still use it.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_q35_storage_scan.py -f -v \
  Q35StorageScan.test_change Q35StorageScan.test_buffers Q35StorageScan.test_features \
  Q35StorageScan.test_notification Q35StorageScan.test_assignment Q35StorageScan.test_limit \
  Q35StorageScan.test_device_limits Q35StorageScan.test_partition \
  Q35StorageScan.test_volume Q35StorageScan.test_volume_requests \
  Q35StorageScan.test_competing_orders Q35StorageScan.test_order_assignment Q35StorageScan.test_order_origin \
  Q35StorageScan.test_renewal_report \
  Q35StorageScan.test_volume_renewal Q35StorageScan.test_volume_renewal_refusals
```

The [mount renewal comparison](test_q35_mount_renewal.py) starts
from synthetic identity, partition and metadata reports. Review
the selected board, checksum, driver, filesystem and transport
modules before running it. Check the exhausted interval at 63,
the intervening reservation and the first bitmap request at 65.
For `test_confirmed_lookup` also review [startup](../../kernel/arch/x86_64/startup/root.t).
Keep the directory caller separate from the library root so it
shares the board and filesystem types with startup. Verify that
the old volume, wrong mount, changed buffers and a lost reservation
each withhold both the installation and the request.
The [installed reader](../../kernel/transport/virtio-block.t)
should select sectors 6150 and 6151 only for the renewed pair.
Compare the retained renewal plan with the lower-level calls.
Check the board receipt against the direct ticket calculation.
After another consumer advances to 71, the report showing 69
must still confirm the original lookup without restoring 69.
The next reservation must reject the volume starting at 59 and
accept the one starting at 65 with the same supply and proposal.
The lookup cases use a fresh port and stop before submission.
Recheck ticket 65 with another mount, queue, volume and issue.
After cancellation even the original observation must leave
the frame absent. For `test_unopened_file` also review
[the extent tree](../../kernel/filesystems/ext4-tree.t). The
proposed grant while lookup is pending cannot start a second
reader or withdraw the directory request.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_q35_mount_renewal.py -f -v Q35MountRenewal.test_unopened_file
```

For the [granted file](../../step-4-root-block.md#rechecking-a-granted-file-at-an-external-node),
also review the [index root](test_ext4_tree.py) and the bitmap
for block 32. Check the original file backing, the two distinct
access pairs and the frame retained for the node. A stale pair
cannot cancel the node. A stale observation with the right pair
must cancel it permanently. Stop before submitting the frame.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_q35_mount_renewal.py -f -v Q35MountRenewal.test_index_access
```

For [delayed Q35 release](../../step-4-root-block.md#releasing-a-held-lookup-or-file-reply-on-q35),
review the first directory grant and the granted file fixture
above. Both cases cancel the prepared read before submission.
Require the exact port drain key on the correct mount. A changed
queue or mount and the file's earlier bitmap must not release
the port. Passing the rejected result to the original owner
must leave it unavailable.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_q35_mount_renewal.py -f -v Q35MountRenewal.test_lookup_release Q35MountRenewal.test_index_release
```

The [lookup completion](../../step-4-root-block.md#returning-a-q35-bitmap-to-the-pending-lookup)
supplies one synthetic allocation bitmap. Check ticket 64 on
success and replay, distinguish a missing reply from a device
error and preserve the original drain key on a broken return.
Leave `Q35MountRenewal.test_lookup_completion` paused. Both
interpreters passed before signal 15. Neither build was confirmed.

The [file completion](../../step-4-root-block.md#returning-only-the-selected-bytes-of-a-q35-file)
uses a synthetic 1024-byte block and a three-byte window within
a five-byte file. Check the exact offer and the absence of a
second copy on the port. Leave `Q35MountRenewal.test_file_completion`
paused. Both interpreters passed before signal 15. Neither build
was confirmed.

For the [two-block file order](../../step-4-root-block.md#renewing-an-open-file-after-the-directory-changes-volumes)
the startup reservation ends at 71. A five-byte collection leaves
the file with no tickets. The directory receives 71 through 74.
The next file window crosses a block boundary. Its order must
identify the original volume and obtain 75 through 78 only there.
Leave `Q35MountRenewal.test_file_order` paused after signal 15.
Both interpreters agreed. Neither build was confirmed.

For the [file window](../../step-4-root-block.md#from-a-renewed-mount-to-the-first-file-bytes),
also review the [six ordered transfers](test_q35_startup.py)
and [extent tree](../../kernel/filesystems/ext4-tree.t). Check
the relative selections, absolute sectors and ordered handoffs.
Compare the two allocation reads of the same block on different
tickets. Require a separate file grant. Verify the three selected
bytes and the effect of replacing the queue after the first copy.
Leave `Q35MountRenewal.test_ordered_window` paused. Both interpreter
modes passed before signal 15 and neither build was confirmed.
The following command selects only the first frame.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_q35_mount_renewal.py -f -v \
  Q35MountRenewal.test_confirmed_lookup Q35MountRenewal.test_first_lookup
```

In the [replacement cases](../../step-4-root-block.md#rejecting-replacement-buffers),
confirm that the replacement has the same session and queue limits
before checking that the old assignment fails. Otherwise the test
could pass just because the new queue never became ready.
For [feature changes](../../step-4-root-block.md#retaining-negotiated-features),
also check a fresh assignment and an offer that differs only in
unselected bits.
For [device limits](../../step-4-root-block.md#retaining-device-limits-before-clipping),
change the reported count or size while keeping the effective limits
equal. Check both the assignment and partition publication.
For the [notification field](../../step-4-root-block.md#retaining-the-pci-notification-field),
move the displacement and shorten the region separately. Compare
two offsets that select a single field when the multiplier is zero.
For the [assignment check](../../step-4-root-block.md#binding-a-scan-to-its-assignment),
keep the same disk but change the ticket range. A shorter valid
request cannot publish a result for the original range. Restoring
the original queue cannot revive an attempt refused at entry.

Check a [128-slot primary table](../../step-4-root-block.md#scanning-128-slots-on-one-queue)
through all 34 reads. Review the [application](test_q35_storage_volume.py)
and the queue observations it imports. Confirm the final read uses
ticket 89, the next ticket is 90 and a changed last page prevents
publication even though the root slot is on the first page.
Check the [current queue](../../step-4-root-block.md#rechecking-the-queue-during-discovery)
at each read. A changed budget must withhold the next request and
lost readiness before the final page must withhold its frame.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_q35_storage_volume.py -f -v Q35StorageVolume.test_table
```

For the [continuation into ext4](../../step-4-root-block.md#from-the-final-gpt-page-to-inode-2),
also review the synthetic superblock, descriptor, allocation bits and
inode constructors. The case builds its own table and uses no disk.
Check tickets 90 through 93, refusal to read after a readiness or
resource change, the idle final port and refusal to release the root
after readiness or the assignment changes.
Follow the [ring fields](../../step-4-root-block.md#using-ring-fields-from-identity-to-inode-2)
across all 39 submissions. Check the final entry at offset 308 and
the retained drain key if the same bytes arrive at offset 300.
Compare message, descriptor and available stores at submissions 36
and 39 with their frames. Change the budget before the final
proposal and check that all three selections are withheld.
The [publication comparison](../../step-4-root-block.md#checking-publication-across-the-partition-boundary)
also requires the original PCI receipt on the final read. The
recorded root comparison stopped after its hosted `-O0` result.
Leave that interrupted workload aside under the
[diagnostic guidance](../../../.agents/skills/topal-debug/references/toolchain.md#unexpected-hosted-exit).

The affected case is `Q35StorageVolume.test_root`. Its optimized
build, artifact check and result remain unverified.

## Check virtio configuration and readiness

For [ordered negotiation](../../step-4-root-block.md#checking-the-feature-exchange)
review the [fixed reports](test_virtio_negotiation.py), the
[configuration source](../../kernel/transport/virtio-config.t) and
the [hosted runner](published_directory.py). Check all 15 requests.
Only the separate final status read can release the selected pair.
Continue with [queue discovery](../../step-4-root-block.md#discovering-the-disabled-queue).
Check the selector write and read separately, require the exact
negotiated fields and distinguish changed generation from refusal.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_virtio_negotiation.py -f -v \
  VirtioNegotiation.test_prefixes VirtioNegotiation.test_reports VirtioNegotiation.test_platform \
  VirtioNegotiation.test_survey VirtioNegotiation.test_survey_failures VirtioNegotiation.test_survey_offsets
```

Check [block activation](../../step-4-root-block.md#confirming-block-queue-activation)
with [fixed reports](test_virtio_activation.py). Inspect each next
request and the first point at which the configuration yields a
layout. These cases do not issue physical reads or writes.
Check [preparation](../../step-4-root-block.md#checking-a-prepared-buffer)
for each role and confirm that it leaves the next publication due.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_virtio_activation.py -f -v \
  VirtioActivation.test_preparation VirtioActivation.test_preparation_mismatch \
  VirtioActivation.test_prefixes VirtioActivation.test_reports VirtioActivation.test_publication
```

Review the [configuration module](../../kernel/transport/virtio-config.t),
[synthetic observations](test_virtio_config.py) and
[hosted runner](published_directory.py). Run the batches separately
and stop at the first failure. Expect a changed generation to discard
all words. Require the exact selected offsets, including both capacity
halves. Check that the calculated segment product, available space and
protocol length each constrain the data independently.
Compare the [whole-block maximum](../../step-4-root-block.md#choosing-the-largest-whole-transfer)
against independent block counts, including the last writable byte
and a product wider than either operand.
For the [enabled queue](../../step-4-root-block.md#checking-an-enabled-queue),
vary every field in the sample, including each bracketing status
and generation. A startup status cannot confirm a running queue.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_virtio_config.py -f -v \
  VirtioConfig.test_choice VirtioConfig.test_offer VirtioConfig.test_confirmation \
  VirtioConfig.test_offsets VirtioConfig.test_capacity VirtioConfig.test_generation \
  VirtioConfig.test_running_plan VirtioConfig.test_running \
  VirtioConfig.test_words VirtioConfig.test_logical_blocks VirtioConfig.test_transfer \
  VirtioConfig.test_transfer_limit \
  VirtioConfig.test_queue VirtioConfig.test_budget VirtioConfig.test_chain \
  VirtioConfig.test_activation VirtioConfig.test_readback VirtioConfig.test_segments
```

Check [queue storage](../../step-4-root-block.md#sizing-the-split-queue)
for three depths at two payload limits. Compare the exact byte
counts and alignments against the independent layout table.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_virtio_config.py -f -v \
  VirtioConfig.test_storage VirtioConfig.test_queue
```

The [session cases](test_virtio_session.py) compare the manifest's
model, serial, size and queue dimensions as data. The remaining fields
and payloads are invented. The 1024-byte transfer uses two 512-byte
segments. Only the five requested bytes belong to the result. A
changed generation during activation must leave both identity and
read commands unavailable. With four 1024-byte segments a 4096-byte
logical block still uses eight protocol sectors.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_virtio_session.py -f -v \
  VirtioSession.test_root_read VirtioSession.test_lost_readiness VirtioSession.test_large_block
```

For the [compiler comparison](../../../src/topal-compiler/src/systems_word_predicate.rs)
review the two named unit tests, compiler package and LLVM verifier.
Use the approved compiler budget. Expect two passes. This checks
allocation bounds and generated IR only. See the [results](../../step-4-root-block.md#deriving-the-disk-session).

```sh
rtk scripts/run_bounded.py --memory-limit 1455M -- env RUST_MIN_STACK=16777216 CARGO_PROFILE_DEV_DEBUG=0 CARGO_PROFILE_DEV_CODEGEN_UNITS=1024 CARGO_INCREMENTAL=0 CARGO_PROFILE_TEST_DEBUG=0 CARGO_PROFILE_TEST_CODEGEN_UNITS=1024 cargo test --locked --offline -j1 -p topal-compiler --lib -- --exact --test-threads=1 \
  systems_numeric_library::predicate::tests::block_transfer_preserves_the_segment_product_and_both_byte_bounds \
  systems_numeric_library::predicate::tests::block_range_keeps_the_carry_when_checking_partition_capacity
```

For the [whole-block count](../../step-4-root-block.md#compiling-the-whole-block-limit)
review the [count tests](../../../src/topal-compiler/src/systems_word_count.rs)
and [branch analysis](../../../src/topal-compiler/src/systems_numeric_library.rs)
alongside the predicate verifier. Check nine count cases and the
original fit predicate. Require the 128-bit intermediate, the exact
chain ceiling and the full cost of the remainder.

```sh
rtk scripts/run_bounded.py --memory-limit 1455M -- env RUST_MIN_STACK=16777216 CARGO_PROFILE_DEV_DEBUG=0 CARGO_PROFILE_DEV_CODEGEN_UNITS=1024 CARGO_INCREMENTAL=0 CARGO_PROFILE_TEST_DEBUG=0 CARGO_PROFILE_TEST_CODEGEN_UNITS=1024 cargo test --locked --offline -j1 -p topal-compiler --lib -- --exact --test-threads=1 \
  systems_numeric_library::count::tests::transfer_limit_uses_the_queue_source_and_charges_rounding \
  systems_numeric_library::count::tests::rounding_requires_the_same_nonnegative_dividend \
  systems_numeric_library::count::tests::minimum_bounds_only_the_smaller_local_and_keeps_equality \
  systems_numeric_library::count::tests::positive_fact_is_local_to_one_binding_and_branch \
  systems_numeric_library::count::tests::file_read_size_uses_the_complete_owner_source \
  systems_numeric_library::count::tests::exact_difference_and_checked_result \
  systems_numeric_library::count::tests::signed_paths_charge_each_operation_and_reject_unproven_lower_bounds \
  systems_numeric_library::count::tests::proof_budget_is_separate_from_runtime_storage \
  systems_numeric_library::count::tests::rejects_wrong_inputs_and_retains_predicate_limits \
  systems_numeric_library::predicate::tests::block_transfer_preserves_the_segment_product_and_both_byte_bounds
```

## Check virtio read and identity messages

Review the [hosted source selection](#check-a-root-partition-read)
and [message cases](test_virtio_message.py). These use fixed numbers
and byte lists. Compare the [transport](../../kernel/transport/virtio-block.t)
header against Python's little-endian packing. For a single sector
expect 16 readable and 513 writable bytes. The largest transfer case
checks the calculated length only. It allocates no such data buffer.
Check that a mismatched reply leaves the request pending. A matching
short reply must invalidate the read even with a success byte present.

Run each batch separately and stop at the first failure.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_virtio_message.py -f -v \
  VirtioMessage.test_header VirtioMessage.test_admission \
  VirtioMessage.test_completion VirtioMessage.test_routing \
  VirtioMessage.test_lengths VirtioMessage.test_errors \
  VirtioMessage.test_identity_frame VirtioMessage.test_serial \
  VirtioMessage.test_padding VirtioMessage.test_identity_response
```

The [board cases](test_virtio_root.py) use the
[Q35 selector](../../kernel/arch/x86_64/board/q35-root.t) and add
the [configuration](#check-virtio-configuration-and-readiness),
[GPT](#check-primary-gpt-discovery) and ext4 dependencies for
the combined test. An identity with an extra character, the seed
slot or a different ticket must yield no disk. With the expected
identity, check sectors 6146 and 6147 for the ext4 primary.
Only exact completion of both should yield geometry. See the
[results and limits](../../step-4-root-block.md#virtio-read-and-identity-messages).

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_virtio_root.py -f -v \
  VirtioRoot.test_binding VirtioRoot.test_partition_to_ext4
```

## Check primary GPT discovery

The [GPT reader](../../kernel/drivers/gpt.t) accepts completed
block observations. Use only the invented records below. Keep the
[hosted source selection](#check-a-root-partition-read) and both
compiler profiles. The [checksum cases](test_crc32.py) compare
the [reflected CRC-32](../../kernel/checksums/crc32.t) with Python's
`zlib.crc32`. The [header cases](test_gpt.py) recalculate the
checksum when varying layout fields. Check one 4096-byte header
per application, including both invalid placement examples.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_crc32.py -f -v \
  Crc32.test_values Crc32.test_transition Crc32.test_table
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_gpt.py -f -v \
  GptHeader.test_protective GptHeader.test_dimensions GptHeader.test_integrity \
  GptHeader.test_format GptHeader.test_placement GptHeader.test_backup GptHeader.test_large_blocks
```

In the [scan cases](test_gpt_read.py), a fifth slot follows a
512-byte page. Return exactly 128 more bytes for the array CRC.
An overlap in a later slot or a changed final byte must invalidate
even the first slot. For the [board comparison](test_gpt_root.py)
add the Q35 selector, byte reader and virtio conversion. A complete
128-entry table should give the same partition on either logical
block size. Check the first transfer for a 1024-byte read at relative
offset 1024. The transfer starts at sector 2050 for 512-byte
blocks and 2048 for 4096-byte blocks.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_gpt_read.py -f -v \
  GptRead.test_requests GptRead.test_source GptRead.test_delivery \
  GptRead.test_unused GptRead.test_checksum GptRead.test_intervals
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_gpt_root.py -f -v \
  GptRoot.test_owner GptRoot.test_sectors GptRoot.test_logical_blocks
```

The [combined reader](test_gpt_ext4.py) adds the ext4 modules
and their CRC-32C dependency. It changes the partition start to
sector 4096 and obtains the filesystem request from the ext4 reader.
Expect transfers at 4098 and 4099. Check the returned geometry
against the partition, including its byte offset and length.
Neither a partial result nor the whole disk can identify this
filesystem read.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_gpt_ext4.py -f -v GptExt4.test_primary
```

## Check the primary checksum and metadata seed

Start with the [independent polynomial calculation](test_crc32c.py).
The hosted [Topal checksum](../../kernel/checksums/crc32c.t) should
return the same raw residue, including when a message arrives in parts.
Starting from `0xFFFFFFFF`, eight zero bytes should give `0x73D74D75`.
Appending `0x80` changes the residue to `0xC6ECAC24`. These checks
distinguish processing zero padding from dropping it.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_crc32c.py -f -v \
  Crc32c.test_values Crc32c.test_basis Crc32c.test_parts \
  Crc32c.test_primary_size
```

The [integrity cases](test_ext4_integrity.py) build whole synthetic
superblocks, including the UUID and stored checksum. Review the same
source selection as for the [primary read](#check-a-root-partition-read).
With metadata checksums enabled, a successful result pairs geometry
with a seed for later metadata. An incomplete delivery or a checksum
mismatch must produce neither.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_ext4_integrity.py -f -v \
  Ext4Integrity.test_unsupported Ext4Integrity.test_checksum Ext4Integrity.test_covered \
  Ext4Integrity.test_order Ext4Integrity.test_layout Ext4Integrity.test_uuid \
  Ext4Integrity.test_explicit Ext4Integrity.test_zero Ext4Integrity.test_seed_change \
  Ext4Integrity.test_board
```

Check the [observed outcomes](../../step-4-root-block.md#primary-checksum-and-metadata-seed).
These applications operate on lists of integers without disk or VM access.

## Check a group descriptor

Review the [synthetic cases](test_ext4_descriptor.py) with the
[primary checksum inputs](#check-the-primary-checksum-and-metadata-seed).
The caller uses the same hosted modules and adds no device access.
A large group index is just an integer. Only the primary and individual
descriptor records become lists of bytes.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_ext4_descriptor.py -f -v \
  Ext4Descriptor.test_positions Ext4Descriptor.test_boundary Ext4Descriptor.test_narrow \
  Ext4Descriptor.test_layout Ext4Descriptor.test_table Ext4Descriptor.test_checksum \
  Ext4Descriptor.test_identity Ext4Descriptor.test_shape Ext4Descriptor.test_explicit \
  Ext4Descriptor.test_compact Ext4Descriptor.test_distributed Ext4Descriptor.test_order \
  Ext4Descriptor.test_board
```

Compare the [locations and outcomes](../../step-4-root-block.md#ordinary-group-descriptors).
The successful board case should keep the second 64-byte record
from a 512-byte reply, including its original checksum field.

## Check the inode table and root directory

Review the [inode cases](test_ext4_inode.py) and the [group inputs](#check-a-group-descriptor).
The caller stages the same Topal modules. Start with the table and
slot boundaries, then check delivery and checksum coverage. For the
board case, look for a fresh ticket at each stage. The last sector
contains a complete 256-byte record in its second half.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_ext4_inode.py -f -v \
  Ext4Inode.test_bounds Ext4Inode.test_overlap Ext4Inode.test_reservation \
  Ext4Inode.test_creator Ext4Inode.test_fraction Ext4Inode.test_flexible \
  Ext4Inode.test_last Ext4Inode.test_small Ext4Inode.test_positions \
  Ext4Inode.test_next Ext4Inode.test_refused Ext4Inode.test_checksum \
  Ext4Inode.test_extension Ext4Inode.test_low Ext4Inode.test_legacy \
  Ext4Inode.test_delivery Ext4Inode.test_identity Ext4Inode.test_generation \
  Ext4Inode.test_directory Ext4Inode.test_empty Ext4Inode.test_counts \
  Ext4Inode.test_wide Ext4Inode.test_board Ext4Inode.test_summary \
  Ext4Inode.test_types Ext4Inode.test_large_directory
```

Compare the [recorded results](../../step-4-root-block.md#selecting-the-root-inode).
All requests and replies are ordinary Topal values. A successful root
observation establishes neither allocation nor directory contents.

## Check a root allocation

The [bitmap comparisons](test_ext4_allocation.py) use the
[synthetic inode inputs](#check-the-inode-table-and-root-directory).
Check the 32-byte and 64-byte descriptors separately. The calculated
CRC must start at the metadata seed in both cases. After a successful
bitmap check, distinguish a free slot from an unavailable answer.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_ext4_allocation.py -f -v \
  Ext4Allocation.test_request Ext4Allocation.test_integrity Ext4Allocation.test_delivery \
  Ext4Allocation.test_compact Ext4Allocation.test_seed Ext4Allocation.test_table \
  Ext4Allocation.test_partial Ext4Allocation.test_bits Ext4Allocation.test_next \
  Ext4Allocation.test_plan Ext4Allocation.test_unknown Ext4Allocation.test_free \
  Ext4Allocation.test_load Ext4Allocation.test_board Ext4Allocation.test_unallocated \
  Ext4Allocation.test_not_a_directory Ext4Allocation.test_missing
```

Compare the [two board cases](../../step-4-root-block.md#checking-root-allocation).
Both should request the inode bitmap. Only the set bit permits an
inode read. The free-slot control also supplies the same synthetic
inode directly to the result check. It should still yield no root.

## Check the ext4 root condition

Review the [synthetic primaries](test_ext4_root_prepare.py), [header
builder](test_ext4.py), [checksum](test_ext4_integrity.py) and
[hosted comparison](published_directory.py). The [decision](../../design/root-block.md#tk-ext4-root-prepare-001)
requires the checksum before trusting even an error flag. Compare
the declared orphan file with and without the pending-work flag.
No device or VM is involved.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_ext4_root_prepare.py -f -v \
  Ext4RootCondition.test_clean Ext4RootCondition.test_recovery Ext4RootCondition.test_untrusted \
  Ext4RootCondition.test_features Ext4RootCondition.test_journal Ext4RootCondition.test_special
```

For [root preparation](../../step-4-root-block.md#preparing-the-root-across-all-groups),
review the [synthetic descriptor and inode](test_ext4_inode.py),
[map](test_ext4_allocation.py) and [extent](test_ext4_extents.py).
Compare the complete three-group grant with one missing ticket.
Check the one-group boundary, pending work, cancellation, stale
reports, overlapping metadata and changed source fields.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_ext4_root_prepare.py -f -v \
  Ext4RootPreparation.test_start Ext4RootPreparation.test_stop Ext4RootPreparation.test_schedule \
  Ext4RootPreparation.test_single Ext4RootPreparation.test_source \
  Ext4RootPreparation.test_metadata_failures Ext4RootPreparation.test_group_failures
```

Review the [directory records](test_ext4_directory.py) and [bitmap
construction](test_ext4_blocks.py) before comparing the [remaining
tickets](../../step-4-root-block.md#opening-a-name-with-the-remaining-root-tickets).
The directory grant applies to the lookup. Only a separate file
decision can bind the verified regular file.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_ext4_root_prepare.py -f -v \
  Ext4RootPreparation.test_handoff Ext4RootPreparation.test_exhausted \
  Ext4RootPreparation.test_single_handoff Ext4RootPreparation.test_open
```

## Check the ext4 root metadata sequence

Review the [root loader](../../kernel/filesystems/ext4.t),
[metadata records](test_ext4_root_load.py) and [hosted comparison](published_directory.py).
These cases use the same [invented group and inode](#check-a-root-allocation).
They leave the VM, storage devices and guest workloads idle.

The fixture releases each record only on the matching partition,
ticket, relative offset, count and result budget. Expect requests at
1024, 4096, 12288 and 33024. Stop after each prefix to check that
waiting keeps the request unchanged and no partial root escapes.
The [schedule](../../design/root-block.md#tk-ext4-root-load-001)
requires four tickets even when the primary transfer is split.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_ext4_root_load.py -f -v \
  Ext4RootLoad.test_admission Ext4RootLoad.test_prefixes Ext4RootLoad.test_root
```

In the negative cases, check the state immediately after a bad
record. An unallocated inode has a valid bitmap checksum. A
non-directory inode has a valid inode checksum. Neither can supply
the root. A read failure, contradiction, stale ticket or cancellation
followed by a good record must leave the load stopped. Each input
sequence runs in a fresh workspace.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_ext4_root_load.py -f -v \
  Ext4RootLoad.test_invalid_records Ext4RootLoad.test_reports
```

For the [Q35 comparison](test_ext4_root_load.py), review
[grouped transfers](#check-observations-for-one-transfer) first.
The partition starts at sector 2048. Expect the checked header
at sectors 2050 and 2051 and the next request at sector 2056.
The first half of the header must still be private.

For the full queue comparison, follow the per-record decoders after
the initial selection. The same port must carry all five transfers.
Expect the inode bitmap at sector 2072 and inode 2 in the upper
half of sector 2112. The [extent](test_ext4_extents.py) names
block 20 in the [group zero fixture](test_ext4_blocks.py). A
[search for `bin`](../../design/root-block.md#tk-ext4-search-001)
must request the block bitmap with a fresh ticket. The comparison
stops there. It does not read that bitmap or return a name.

With just bit 1 cleared in the inode bitmap and both affected
checksums recomputed, expect a valid free slot, an idle port and
no fifth frame. No disk, image, mount or VM is involved.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_ext4_root_load.py -f -v \
  Ext4RootLoad.test_board Ext4RootLoad.test_queue Ext4RootLoad.test_queue_free
```

To check the loader separately, use the same [queue reports](test_ext4_root_load.py)
with the last three selections fixed to the values checked above.
The loader receives five reports in order, including the wait after
the first sector. Compare every byte of the final delivery. Expect
the same 256 bytes and an idle port in both cases. Ticket 14 belongs
to the load and supplies the directory. Ticket 15 belongs to another
read and must leave the loader without an entry or a pending request.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_ext4_root_load.py -f -v \
  Ext4RootLoad.test_queue_reports Ext4RootLoad.test_queue_wrong_ticket
```

For the [complete schedule](../../step-4-root-block.md#selecting-every-read-on-one-queue),
follow the loader's selection through each submission, report and
acknowledgement. The provider supplies only ordinals and invented
bytes. Moving the bitmap to block 5 and the table to block 16 must
move the last two frames to sectors 2088 and 2176. Both layouts must
return the same directory. With inode 2 free, expect an idle port
after four transfers and no directory.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_ext4_root_load.py -f -v \
  Ext4RootLoad.test_scheduled Ext4RootLoad.test_scheduled_relocated Ext4RootLoad.test_scheduled_free
```

## Check allocation and times on an open file

Review the [inode builder](test_ext4_inode.py) and the [open file
cases](test_ext4_open.py). These comparisons seal invented records
before the directory walk. They use no disk image or guest.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_ext4_open.py -f -v \
  Ext4Open.test_stat Ext4Open.test_stat_extension Ext4Open.test_stat_invalid Ext4Open.test_data_ranges
```

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_ext4_inode.py -f -v \
  Ext4Inode.test_counts Ext4Inode.test_wide
```

Compare [the three independent sizes](../../step-4-root-block.md#observing-an-open-inode)
and both halves of each ID. The directory controls exercise the shared
sector decoder with the huge-file feature off and on. A size or
grant mismatch must supply no attributes.

## Check external extent nodes

The [structural tests](test_ext4_tree.py) use only the extents
module and invented little-endian records. Check every child and
its inherited limits, the full list of occupied ranges and the
initialized file runs. An invalid final entry must discard the
whole answer. The separate [inode tests](test_ext4_extents.py)
must still report an external tree without returning its addresses.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_ext4_tree.py -f -v \
  Ext4Tree.test_root Ext4Tree.test_index Ext4Tree.test_leaf
```

For the [complete walk](../../step-4-root-block.md#walking-the-complete-external-tree)
also review the checksum and tree modules. The caller checks both
dependencies directly. Expect five requests and six initialized
runs. A failed last receipt must withhold every earlier run.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_ext4_tree.py -f -v \
  Ext4Tree.test_walk Ext4Tree.test_receipts Ext4Tree.test_siblings Ext4Tree.test_descendants
```

## Check an indexed file read

The [indexed member tests](test_ext4_indexed_file.py) add the
[tree reader](../../kernel/filesystems/ext4-tree.t) to the four
ordinary filesystem comparison modules. Check the synthetic lookup,
inode, bitmap, external node and final data receipts in order.
The [shared block plan](../../step-4-root-block.md#sharing-the-pending-block-plan)
must reject a repeated bitmap ticket and a bitmap reply at the
data stage for the directory, external index and file. Check the
reverse order at the file too.
The [two-leaf case](../../step-4-root-block.md#reading-an-indexed-regular-file)
must reject a repeated leaf before reporting even the leading hole.
Each invalid metadata address should have a valid target observation
and no subsequent allocation request.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_ext4_indexed_file.py -f -v \
  IndexedFile.test_delivery IndexedFile.test_free IndexedFile.test_origin \
  IndexedFile.test_receipts IndexedFile.test_sparse
```

## Schedule an indexed VFS read

The [grant comparison](test_ext4_indexed_file.py) uses the same
five modules as the direct read. The VFS comparison adds only the
[immutable file owner](../../kernel/vfs/immutable-file.t).
Check the exact initial view, EOF clipping, the two index requests,
the first private piece, the remaining window, both data requests
and the final transfer with unchanged shared position. The
[scheduled result](../../step-4-root-block.md#scheduling-an-indexed-vfs-window)
also distinguishes unavailable, failed and cancelled loads.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_ext4_indexed_file.py -f -v \
  IndexGrants.test_schedule IndexedLoad.test_vfs
```

## Schedule a read from an open member

The [member comparisons](test_ext4_indexed_file.py) use the same
five modules as the direct read. Check two opens of one inode,
the identity on both sides of the metadata walk, direct and crossed
receipts, and a leaf with no metadata reads. The
[provider exchange](../../step-4-root-block.md#keeping-the-open-description-through-the-index-walk)
adds the immutable VFS file. It checks the original window on
both pieces and the original count on the final copy outcome.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_ext4_indexed_file.py -f -v \
  MemberSchedule.test_binding MemberSchedule.test_leaf MemberProvider.test_partial
```

## Repeat a read through an alias

The [series case](test_ext4_indexed_file.py) uses the same VFS
modules as the provider exchange. Check the first result and the
shared position before following the remaining grant through a
second read. The [sparse case](../../step-4-root-block.md#reading-again-from-the-same-verified-map)
uses just the storage modules. Compare initialized storage and an
unwritten extent when only the metadata tickets were available.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_ext4_indexed_file.py -f -v \
  MemberProvider.test_series MemberSchedule.test_remaining
```

## Check a map before the first read

The [storage cases](test_ext4_indexed_file.py) use the five modules
of the indexed reader. Check a completed tree and its remaining
grant, missing and crossed replies, the cache condition and an
empty leaf. Keep an unavailable map distinct from an empty one.
The [seek case](../../step-4-root-block.md#seeking-on-an-indexed-file-before-reading)
adds the [x86-64 descriptor adapter](../../kernel/arch/x86_64/vfs/descriptor-arguments.t)
and [VFS file](../../kernel/vfs/immutable-file.t). It supplies
fixed owner observations and checks publication, the offset
after a miss and the next allocation request.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_ext4_indexed_file.py -f -v \
  OpenMap.test_map OpenMap.test_refusals OpenMap.test_empty IndexedSeek.test_seek
```

## Check the data ranges of an open file

Review the [inode leaf cases](test_ext4_extents.py) and the [open
cases](test_ext4_open.py). The first caller needs only the extents
module. The second adds CRC32C, ext4 and the directory module to the
[hosted comparison](#check-the-published-directory-modules). All
inodes, grants and block numbers are invented.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_ext4_extents.py -f -v \
  Ext4Extents.test_data_ranges Ext4Extents.test_windows Ext4Extents.test_format \
  Ext4Extents.test_exclusions Ext4Extents.test_intervals
```

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_ext4_open.py -f -v \
  Ext4Open.test_data_ranges Ext4Open.test_open_load
```

Check the [three logical intervals](../../step-4-root-block.md#deriving-logical-data-ranges)
under both description identities. A missing cache confirmation or
stale grant must withhold the entire map. A hole-only file should
supply an empty list. A malformed leaf should supply no list.

## Count tickets for one file window

Review the [ticket rule](../../design/root-block.md#tk-ext4-file-demand-001)
and [invented leaves](test_ext4_extents.py). The [hosted comparison](#check-the-published-directory-modules)
uses only the extents module. Check the [initialized blocks](../../step-4-root-block.md#counting-storage-tickets-for-a-file-window)
by logical number. Count two tickets per touched initialized block,
including partial blocks. A window containing just a hole and an
unwritten extent should return `Some 0`. Invalid bounds or a malformed
leaf should return `None`, even for a request before the bad entry.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_ext4_extents.py -f -v \
  Ext4Extents.test_read_tickets Ext4Extents.test_read_ticket_refusals \
  Ext4Extents.test_data_ranges Ext4Extents.test_windows Ext4Extents.test_intervals
```

## Inspect an indexed ELF file

The [mounted comparison](test_ext4_indexed_inspection.py) follows
one admission and lookup, checks the idle reader before and after
the external node and compares both metadata receipts against
[fixed bytes](../../step-4-root-block.md#decoding-the-main-elf-table-through-an-indexed-file).
Check the load row and reference release after table retirement.

The shared read loop passed both interpreter checks and the hosted
`-O0` comparison. The `-O2` compiler exceeded the 60-second limit
before the artifact and answer checks.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_ext4_indexed_inspection.py -f -v IndexedInspection.test_direct
```

## Check a metadata reservation

The [reservation case](test_ext4_indexed_program.py) compares
the full request, its clipped block demand and both queue bounds.
Check the peer's original grant after the second file receives
[two more tickets](../../step-4-root-block.md#reserving-one-metadata-window).
The last confirmed stage of `IndexedProgram.test_metadata_reservations`
on the corrected source was the file interpreter result. The bounded
runner reported signal 15 for its direct child. Both compiled
results remain unverified.

## Read a split ELF span from an indexed file

The [indexed segment case](test_ext4_indexed_segments.py) supplies
one decoded load row and a numbered file. Follow the VFS view
through [map preparation and allocation](../../step-4-root-block.md#reading-a-split-elf-span-from-an-indexed-file).
Check both requests, byte slices, ticket counts, placement and
release. The fixture stays in the hosted comparison.

The last confirmed stage of `IndexedSegments.test_split` was the
file interpreter result. The bounded runner reported signal 15
for its direct child. Neither compiled result was confirmed.

## Prepare a private extent map

The [private map cases](test_ext4_indexed_program.py) compare the
metadata requests with the original grant and check the first
unused ticket. Exercise an inline leaf, an external leaf, a
checksum for another inode, two descriptions of one file and
interrupted deliveries. Check [both observations](../../step-4-root-block.md#preparing-a-private-file-before-the-first-read)
before using the returned storage.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_ext4_indexed_program.py -f -v \
  IndexedProgram.test_map IndexedProgram.test_refusals IndexedProgram.test_pair \
  IndexedProgram.test_owner IndexedProgram.test_leaf
```

## Count visits after a private read

The [renewal case](test_ext4_renewal.py) starts from a verified
private member and spends its entire first grant. Compare the
count before and after the final VFS receipt. The [split span](../../step-4-root-block.md#keeping-a-verified-map-after-a-private-read)
visits one block three times. Check the assigned interval, the
first bitmap request and rejection of a reused ticket.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_ext4_renewal.py -f -v \
  Ext4Renewal.test_retained_demand Ext4Renewal.test_sparse_demand Ext4Renewal.test_allocation
```

## Count block tickets across split reads

Review the [piece rule](../../design/root-block.md#tk-ext4-piece-demand-001)
and [small independent walk](test_ext4_extents.py). The walk restarts
at a new span, destination page or transfer limit. It counts every
initialized block visited by each piece. Compare the [large cases](../../step-4-root-block.md#counting-block-visits-across-pieces)
by multiplication. Only the extents module is staged. Keep the two
single-window controls for comparison.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_ext4_extents.py -f -v \
  Ext4Extents.test_piece_tickets Ext4Extents.test_piece_bounds \
  Ext4Extents.test_read_tickets Ext4Extents.test_read_ticket_refusals
```

## Check a root data block

Start with the [extent cases](test_ext4_extents.py) and the
[standalone decoder](../../kernel/filesystems/ext4-extents.t). A
valid match in the first entry must disappear if a later entry overlaps
it. A hole and an unwritten extent give distinct results. Neither
can supply an initialized block.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_ext4_extents.py -f -v \
  Ext4Extents.test_runs Ext4Extents.test_sparse Ext4Extents.test_boundary \
  Ext4Extents.test_header Ext4Extents.test_order Ext4Extents.test_physical \
  Ext4Extents.test_length Ext4Extents.test_shape Ext4Extents.test_windows \
  Ext4Extents.test_exclusions Ext4Extents.test_format Ext4Extents.test_intervals
```

Check the [group headers](test_ext4_groups.py) before selecting
movable metadata. Verify the [eight copies](../../step-4-root-block.md#reserving-group-headers)
and a missing last block in a copy. The local reader must withhold
data on a flexible two-group volume even with a valid inode bitmap.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_ext4_groups.py -f -v Ext4Groups.test_prefix Ext4Groups.test_layouts Ext4Groups.test_local
```

For the [descriptor scan](../../step-4-root-block.md#accounting-for-movable-group-metadata),
check each request and the first point where the full layout is
available. An earlier table can overlap a later backup header.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_ext4_groups.py -f -v Ext4Groups.test_scan Ext4Groups.test_overlap Ext4Groups.test_future_prefix Ext4Groups.test_ordinary
```

For the [shared block mapping](../../step-4-root-block.md#sharing-the-block-mapping-across-allocation-groups),
check the printed plan before and after allocation. Compare the
local bitmaps and table with the scanned group's descriptor
ticket interval and all eleven physical reservations. Check both
request types against earlier tickets and the bitmap receipt.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- env PYTHONPATH=linux-kernel/tools/device-tree python3 -B -m unittest -f -v test_ext4_blocks.Ext4Blocks.test_bitmap test_ext4_groups.Ext4Groups.test_tickets test_ext4_blocks.Ext4Blocks.test_location
rtk scripts/run_bounded.py --memory-limit 512M -- env PYTHONPATH=linux-kernel/tools/device-tree python3 -B -m unittest -f -v test_ext4_groups.Ext4Groups.test_block_placement test_ext4_blocks.Ext4Blocks.test_select_data test_ext4_groups.Ext4Groups.test_table_bit test_ext4_blocks.Ext4Blocks.test_delivery test_ext4_groups.Ext4Groups.test_delivery test_ext4_follow.Ext4Follow.test_child test_ext4_indexed_file.IndexedFile.test_delivery test_ext4_groups.Ext4Groups.test_index_map
```

For a [root block outside group zero](../../step-4-root-block.md#reading-a-root-block-in-another-group)
check the bitmap location and data position independently. Require
both halves of the table crossing the group boundary and all
padding in the short group. The [directory fixture](test_ext4_directory.py)
supplies only invented entries.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_ext4_groups.py -f -v \
  Ext4Groups.test_delivery Ext4Groups.test_tickets Ext4Groups.test_table_bit \
  Ext4Groups.test_last_bit Ext4Groups.test_free Ext4Groups.test_uninitialized \
  Ext4Groups.test_foreign_table Ext4Groups.test_middle Ext4Groups.test_run_tail
```

The [two-block walk](../../step-4-root-block.md#crossing-groups-during-a-directory-walk)
uses the same [linear entries and cookies](test_ext4_iteration.py).
Check for requests for blocks 25, 128, 43 and 129. Neither an
incomplete walk nor an invalid second block may expose earlier rows.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_ext4_groups.py -f -v Ext4Groups.test_walk Ext4Groups.test_late Ext4Groups.test_hash
```

Check the [inode group boundaries](../../step-4-root-block.md#finding-the-inode-bitmap-across-groups)
with all three bitmaps in the first physical group. Each group
holds 64 inodes. The first inode of group one is number 65.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_ext4_groups.py -f -v Ext4Groups.test_inode_groups Ext4Groups.test_inode_refusals
```

Check [which inode a grouped listing selects](../../step-4-root-block.md#looking-up-an-inode-in-another-group).
Observe the bitmap request, the separate slot request and the distinction
between a missing name and an unverified inode.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_ext4_groups.py -f -v Ext4Groups.test_member Ext4Groups.test_member_tickets Ext4Groups.test_member_replies Ext4Groups.test_member_free
```

Check [an exact name across groups](../../step-4-root-block.md#searching-the-grouped-root-by-name)
against a single plain leaf, a match before the last block, a corrupt
suffix and a case-sensitive miss.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_ext4_groups.py -f -v Ext4Groups.test_search Ext4Groups.test_search_crossing Ext4Groups.test_search_damaged Ext4Groups.test_search_missing
```

Follow [the grouped component load](../../step-4-root-block.md#loading-a-component-across-groups)
from the first directory bitmap to the target slot. Compare the ticket
budget for a hit and a miss, then check malformed and cancelled replies.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_ext4_groups.py -f -v Ext4Groups.test_component Ext4Groups.test_component_missing Ext4Groups.test_component_budget Ext4Groups.test_component_reports Ext4Groups.test_component_free
```

Check [a grouped regular file](../../step-4-root-block.md#reading-data-with-a-complete-group-scan)
with different directory and data groups. Verify the bitmap first,
then inspect the delivered slice and the rejection of a later overlap.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_ext4_groups.py -f -v Ext4Groups.test_file Ext4Groups.test_file_replies Ext4Groups.test_file_free Ext4Groups.test_file_exclusions Ext4Groups.test_file_uninitialized Ext4Groups.test_file_crossing Ext4Groups.test_file_sparse
```

Check [sparse ranges for a grouped file](../../step-4-root-block.md#finding-sparse-ranges-across-groups).
Compare two description identities, a metadata conflict and a valid
empty range list.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_ext4_groups.py -f -v Ext4Groups.test_file_ranges Ext4Groups.test_file_range_overlap Ext4Groups.test_file_range_empty
```

Follow [two reads of the same grouped file](../../step-4-root-block.md#reading-a-grouped-file-again).
The second read must use fresh allocation evidence. Check the original
ticket exclusions even if the first piece was a hole.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_ext4_groups.py -f -v Ext4Groups.test_file_again Ext4Groups.test_file_again_identity Ext4Groups.test_file_again_history
```

Check [the grouped file map before reading](../../step-4-root-block.md#preparing-a-grouped-file-map-before-reading).
The first stored read must still request the group's bitmap. Compare
the sparse and stale cases separately from malformed maps. Each
case has its own temporary application and stops at the first
failed stage. With an external index, expect a pending bitmap
request and no data ranges until every node has been checked.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_ext4_groups.py -v Ext4Groups.test_open_map Ext4Groups.test_open_map_identity Ext4Groups.test_open_map_hole Ext4Groups.test_open_map_overlap Ext4Groups.test_open_map_index
```

Check [two walks from a shared prefix](../../step-4-root-block.md#sharing-a-completed-group-scan).
Check the two bitmap offsets and cross the replies before accepting
the matching slot requests.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_ext4_groups.py -f -v Ext4Groups.test_scan_snapshot Ext4Groups.test_walk Ext4Groups.test_search_crossing Ext4Groups.test_component
```

Check [the retained bitmap](../../step-4-root-block.md#sharing-checked-inode-bitmaps)
against the five grouped map cases and the original allocation and
ticket checks.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_ext4_groups.py -f -v Ext4Groups.test_open_map_identity Ext4Groups.test_open_map_hole Ext4Groups.test_open_map_overlap Ext4Groups.test_open_map_index Ext4Groups.test_open_map Ext4Groups.test_scan_snapshot Ext4Groups.test_component_free Ext4Groups.test_member_tickets
```

Check the same change with a local leaf, lookup, link traversal,
stat and independent opens. Run the existing cases unchanged.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- env PYTHONPATH=linux-kernel/tools/device-tree python3 -B -m unittest -f -v test_ext4_indexed_file.MemberSchedule.test_leaf test_ext4_lookup.Ext4Lookup.test_history test_ext4_lookup.Ext4Lookup.test_free test_ext4_follow.Ext4Follow.test_child test_ext4_stat_follow.Ext4StatFollow.test_target test_ext4_open.Ext4Open.test_open_load
```

Check [a direct read on a grouped open](../../step-4-root-block.md#starting-a-grouped-read-from-an-open-file).
Check the two tickets and exact receipt, the refusal list with
a positive control, a hole with no tickets and an external index.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_ext4_groups.py -f -v Ext4Groups.test_member_read Ext4Groups.test_member_read_grant Ext4Groups.test_member_read_hole Ext4Groups.test_member_read_index
```

Check the local inode leaf and the external node path through
the same entry point, including the grant after a collection.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_ext4_indexed_file.py -f -v MemberSchedule.test_leaf MemberSchedule.test_binding MemberSchedule.test_remaining
```

Check [external extents across groups](../../step-4-root-block.md#following-external-extents-across-groups).
Use different physical groups for the file and its index. Check the
exact pending bitmap, exclusive ticket end, free child and metadata
exclusion. The inode-only reader must still reject an external tree.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_ext4_groups.py -f -v Ext4Groups.test_index_member Ext4Groups.test_index_map Ext4Groups.test_index_free Ext4Groups.test_index_reserved Ext4Groups.test_open_map_index Ext4Groups.test_member_read_index
```

Follow two levels, cross replies and check conflicts in the
unrequested tail against the whole scan. When returning to group 2,
check that the [retained file geometry](../../step-4-root-block.md#keeping-one-file-geometry-across-allocation-groups)
still requires the group 2 bitmap and excludes both earlier pairs
of tickets.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_ext4_groups.py -f -v Ext4Groups.test_index_nested Ext4Groups.test_index_replies Ext4Groups.test_index_exclusions
```

Check the [shared indexed file layout](../../step-4-root-block.md#sharing-the-indexed-file-layout)
with the local group's synthetic records. Follow the bitmap and
node tickets into the completed cursor. Sending the file bitmap
back to the tree must fail. A completed map can supply ranges
but requires a separate authorized read. Check the original
interval and ticket handoff, including a hole that must wait
for the second leaf.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_ext4_indexed_file.py -f -v IndexedFile.test_delivery OpenMap.test_map MemberSchedule.test_binding IndexedFile.test_sparse
```

For crossed replies also run the receipt case.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_ext4_indexed_file.py -f -v IndexedFile.test_receipts
```

Verify that the grouped inode leaf still supplies the first
piece and map without an external node request.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_ext4_groups.py -f -v Ext4Groups.test_file Ext4Groups.test_member_read Ext4Groups.test_open_map
```

Verify the [completed member selection](../../step-4-root-block.md#keeping-the-selected-member-with-the-inode)
with the original binding case. Include completed and refused
component loads, both file map forms, a child directory, relative
links, stat and independent opens. Run each command separately.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_ext4_indexed_file.py -f -v MemberSchedule.test_binding
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_ext4_groups.py -f -v Ext4Groups.test_component Ext4Groups.test_component_free Ext4Groups.test_open_map Ext4Groups.test_index_member Ext4Groups.test_index_nested
rtk scripts/run_bounded.py --memory-limit 512M -- env PYTHONPATH=linux-kernel/tools/device-tree python3 -B -m unittest -f -v test_ext4_path.Ext4DirectoryPath.test_descend test_ext4_follow.Ext4Follow.test_child test_ext4_stat_follow.Ext4StatFollow.test_target test_ext4_open.Ext4Open.test_stat
```

Check [a delegated open in a grouped root](../../step-4-root-block.md#opening-a-file-at-the-grouped-root).
Compare the root view, exact request, directory and member grants
and ticket exclusions. A free inode must not report a miss.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_ext4_groups.py -f -v Ext4Groups.test_grouped_open Ext4Groups.test_grouped_open_grant Ext4Groups.test_grouped_open_miss Ext4Groups.test_grouped_open_free
```

Verify the local root and miss rules as well as a grouped search
without a delegation, a listing and an external file read.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- env PYTHONPATH=linux-kernel/tools/device-tree python3 -B -m unittest -f -v test_ext4_path.Ext4DirectoryPath.test_root test_ext4_miss.Ext4Miss.test_binding test_ext4_groups.Ext4Groups.test_component test_ext4_groups.Ext4Groups.test_walk test_ext4_groups.Ext4Groups.test_index_member
```

Check [the grouped metadata request](../../step-4-root-block.md#reading-metadata-at-the-grouped-root)
through the directory hit, bitmap and slot reads. Compare a
missing name with a clear inode bit and require a separate
private grant to read the five synthetic bytes.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_ext4_groups.py -f -v Ext4Groups.test_grouped_stat Ext4Groups.test_grouped_stat_grant Ext4Groups.test_grouped_stat_miss Ext4Groups.test_grouped_stat_free Ext4Groups.test_grouped_program_file
```

The [local stat checks](test_ext4_path_stat.py) cover root
admission and the selected attributes. The private file comparison
stopped after the two interpreter results. See the [reported gap](../../step-4-root-block.md#reading-metadata-at-the-grouped-root)
and leave that comparison aside.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- env PYTHONPATH=linux-kernel/tools/device-tree python3 -B -m unittest -f -v test_ext4_path_stat.Ext4PathStat.test_admission test_ext4_path_stat.Ext4PathStat.test_observe
```

Check [private storage after a grouped lookup](../../step-4-root-block.md#reserving-tickets-after-a-grouped-lookup).
Exercise every search ticket, two readers, renewal and a read
clipped at EOF followed by a second request.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_ext4_groups.py -f -v Ext4Groups.test_grouped_storage Ext4Groups.test_grouped_renewal Ext4Groups.test_grouped_storage_pair Ext4Groups.test_grouped_storage_read
```

Recheck local ticket histories, renewal, repeated reads and the
grouped map's identity checks after sharing the search history.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- env PYTHONPATH=linux-kernel/tools/device-tree python3 -B -m unittest -f -v test_ext4_storage_pair.Ext4StoragePair.test_search_tickets test_ext4_renewal.Ext4Renewal.test_searches test_ext4_file_load.Ext4FileLoad.test_series test_ext4_groups.Ext4Groups.test_open_map_identity
```

Start [a namespace program search](../../step-4-root-block.md#starting-a-program-search-at-the-grouped-root)
from a complete group scan. Compare the selected member and
confirmed miss with an unavailable or cancelled request.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_ext4_group_program.py -f -v Ext4GroupProgram.test_request Ext4GroupProgram.test_selection Ext4GroupProgram.test_missing Ext4GroupProgram.test_unavailable
```

Recheck the original program request and missing-name paths
and the ordinary grouped name lookup with the shared fixture.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- env PYTHONPATH=linux-kernel/tools/device-tree python3 -B -m unittest -f -v test_ext4_program_search.Ext4ProgramSearch.test_request test_ext4_program_search.Ext4ProgramSearch.test_missing test_ext4_groups.Ext4Groups.test_search
```

Check [a grouped program file through the VFS](../../step-4-root-block.md#reading-a-grouped-program-file-through-the-vfs)
from the caller's pathname to the original ticket, five bytes of
file data and release. The fixture supplies the storage replies.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_ext4_group_acquire.py -f -v Ext4GroupAcquire.test_binding Ext4GroupAcquire.test_read
```

Check [the grouped child](../../step-4-root-block.md#following-a-directory-across-groups)
from root lookup through file data. The fixture supplies the
directory grants, sealed blocks, bitmaps and inode replies.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_ext4_group_child.py -f -v Ext4GroupChild.test_child Ext4GroupChild.test_grant_and_tickets Ext4GroupChild.test_directory_checks Ext4GroupChild.test_visited Ext4GroupChild.test_child_reservations Ext4GroupChild.test_missing Ext4GroupChild.test_unallocated Ext4GroupChild.test_child_data Ext4GroupChild.test_file_reservations
```

Compare local stat descent, grouped root lookup, ticket history,
private storage and indexed file selection after the change.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- env PYTHONPATH=linux-kernel/tools/device-tree python3 -B -m unittest -f -v test_ext4_path_stat.Ext4PathStat.test_observe test_ext4_groups.Ext4Groups.test_member_tickets test_ext4_groups.Ext4Groups.test_search test_ext4_groups.Ext4Groups.test_grouped_storage test_ext4_groups.Ext4Groups.test_index_member
```

Check [delegated paths](../../step-4-root-block.md#checking-delegated-paths-across-groups)
for a single child directory. Keep the interrupted two-directory
comparison out of this selection.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_ext4_group_path.py -f -v Ext4GroupPath.test_stat Ext4GroupPath.test_open Ext4GroupPath.test_stat_grants Ext4GroupPath.test_open_grants Ext4GroupPath.test_stat_miss Ext4GroupPath.test_stat_free Ext4GroupPath.test_open_interval
```

The [nested program comparison](../../step-4-root-block.md#binding-a-program-below-a-grouped-directory)
uses the same three groups with a namespace request for
`/tmp/bin/sh`. `Ext4GroupAcquire.test_child_binding` remains
paused after both interpreter results. The child read and both
grouped root controls in that batch did not run. Keep these
results separate from the earlier root checks.

Check [grouped relative links](../../step-4-root-block.md#following-relative-links-across-groups)
for ticket reuse, exact path tails, exhausted reads and parent
components. Leave the interrupted `Ext4GroupLink.test_open` and
`Ext4GroupLink.test_stat` comparisons paused.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_ext4_group_link.py -f -v Ext4GroupLink.test_open_history Ext4GroupLink.test_stat_tail Ext4GroupLink.test_stat_exhaustion Ext4GroupLink.test_parent
```

Check the local stat target and child open through the shared
link continuation.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- env PYTHONPATH=linux-kernel/tools/device-tree python3 -B -m unittest -f -v test_ext4_stat_follow.Ext4StatFollow.test_target test_ext4_follow.Ext4Follow.test_child
```

Check [grouped directory listings](../../step-4-root-block.md#retaining-directory-attributes-across-groups)
with distinct root and child metadata, exact grants and cookie rules.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_ext4_group_listing.py -f -v Ext4GroupListing.test_root Ext4GroupListing.test_child Ext4GroupListing.test_grants Ext4GroupListing.test_child_grants Ext4GroupListing.test_hash_order
```

Check the local root and child, an independent walk and a
two-block grouped listing.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- env PYTHONPATH=linux-kernel/tools/device-tree python3 -B -m unittest -f -v test_ext4_open_directory.DirectorySelection.test_request test_ext4_open_directory.DirectorySelection.test_child test_ext4_open_directory.DirectorySelection.test_independent test_ext4_groups.Ext4Groups.test_walk
```

Check [absolute links to scanned roots](../../step-4-root-block.md#restarting-at-a-scanned-root-after-an-absolute-link)
for a new name search or a listing, including both ticket histories.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_ext4_group_restart.py -f -v Ext4GroupRestart.test_open Ext4GroupRestart.test_stat Ext4GroupRestart.test_listing Ext4GroupRestart.test_open_grants Ext4GroupRestart.test_stat_grants
```

Check local mount listings, open permissions and metadata
requests that return to the namespace.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- env PYTHONPATH=linux-kernel/tools/device-tree python3 -B -m unittest -f -v test_ext4_restart.Ext4RestartRoot.test_listing test_ext4_restart.Ext4RestartRoot.test_grants test_ext4_stat_restart.Ext4StatRestart.test_return
```

Check [program search across scanned mounts](../../step-4-root-block.md#restarting-a-program-search-at-a-scanned-root)
with separate source and destination requests.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_ext4_group_program_restart.py -f -v Ext4GroupProgramRestart.test_member Ext4GroupProgramRestart.test_identity Ext4GroupProgramRestart.test_grants Ext4GroupProgramRestart.test_history
```

Check the local interpreter lookup through the shared restart.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- env PYTHONPATH=linux-kernel/tools/device-tree python3 -B -m unittest -f -v test_ext4_interpreter_search.Ext4InterpreterSearch.test_absolute
```

Check [program selection through two mounts](../../step-4-root-block.md#acquiring-a-program-through-a-second-mount).
Leave the interrupted `Ext4GroupProgramMount.test_window` comparison paused.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_ext4_group_program_mount.py -f -v Ext4GroupProgramMount.test_binding
```

Check [metadata on the scanned mount itself](../../step-4-root-block.md#reading-the-scanned-mount-itself)
without reading directory contents.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_ext4_group_root_stat.py -f -v Ext4GroupRootStat.test_mount Ext4GroupRootStat.test_grants Ext4GroupRootStat.test_flags Ext4GroupRootStat.test_times Ext4GroupRootStat.test_owner
```

Check the local root and grouped child against the shared
permission and directory metadata code.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- env PYTHONPATH=linux-kernel/tools/device-tree python3 -B -m unittest -f -v test_ext4_root_load.Ext4RootLoad.test_root_stat test_ext4_root_load.Ext4RootLoad.test_root_stat_flags test_ext4_root_load.Ext4RootLoad.test_root_stat_time test_ext4_group_listing.Ext4GroupListing.test_child
```

Check [the scanned mount stat record](../../step-4-root-block.md#delivering-a-scanned-mount-stat-record)
directly and through an absolute link.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_ext4_group_mount_stat.py -f -v Ext4GroupMountStat.test_delivery Ext4GroupMountStat.test_terminal_link
```

Check [direct directory index roots](../../step-4-root-block.md#checking-a-direct-directory-index)
with independent checksum and coverage examples.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_ext4_directory_index.py -f -v Ext4DirectoryIndex.test_checksum Ext4DirectoryIndex.test_large Ext4DirectoryIndex.test_bounds Ext4DirectoryIndex.test_anchors Ext4DirectoryIndex.test_format Ext4DirectoryIndex.test_table Ext4DirectoryIndex.test_order Ext4DirectoryIndex.test_capacity
```

Check [one interior level](../../step-4-root-block.md#checking-one-interior-directory-level)
with invented root and node tables. Only the directory and
CRC modules enter the comparison.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_ext4_indirect_directory.py -f -v Ext4IndirectDirectory.test_root Ext4IndirectDirectory.test_interior Ext4IndirectDirectory.test_checksum Ext4IndirectDirectory.test_header Ext4IndirectDirectory.test_references
```

Check [direct index searches](../../step-4-root-block.md#searching-all-directly-indexed-leaves)
through block allocation and inode selection.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_ext4_index_search.py -f -v Ext4IndexAdmission.test_feature Ext4IndexSearch.test_first_leaf Ext4IndexSearch.test_last_leaf Ext4IndexSearch.test_absent Ext4IndexSearch.test_no_feature Ext4IndexSearch.test_bad_index Ext4IndexSearch.test_unallocated Ext4IndexSearch.test_late_checksum Ext4IndexSearch.test_duplicate Ext4IndexSearch.test_repeated_dot
```

Check [lookups through interior blocks](../../step-4-root-block.md#searching-through-interior-directory-blocks)
with six synthetic pages and the bitmap and inode requests.
The caller uses the CRC, ext4, directory and extent modules.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_ext4_indirect_search.py -f -v Ext4IndirectSearch.test_early Ext4IndirectSearch.test_last Ext4IndirectSearch.test_missing Ext4IndirectSearch.test_unreferenced Ext4IndirectSearch.test_cross_node_alias Ext4IndirectSearch.test_range Ext4IndirectSearch.test_wrong_role Ext4IndirectSearch.test_bad_node Ext4IndirectSearch.test_free_node Ext4IndirectSearch.test_duplicate
```

Check the shared leaf decoder and the existing plain search restrictions.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- env PYTHONPATH=linux-kernel/tools/device-tree python3 -B -m unittest -f -v test_ext4_directory.Ext4Directory.test_checksum test_ext4_directory.Ext4Directory.test_format test_ext4_directory.Ext4Directory.test_profile test_ext4_search.Ext4SearchPolicy.test_feature test_ext4_search.Ext4Search.test_indexed test_ext4_search.Ext4Search.test_complete test_ext4_search.Ext4Search.test_duplicate
```

Check [metadata through an indexed child](../../step-4-root-block.md#crossing-groups-through-an-indexed-child).
Leave the interrupted open and read comparison and the rest of
its batch paused.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_ext4_index_path.py -f -v Ext4IndexPath.test_stat
```

The [indirect child stat case](test_ext4_indirect_stat.py)
adds the immutable file and x86-64 stat modules to the four
filesystem comparison inputs. It uses synthetic receipts.
Both interpreter checks passed. Leave the [interrupted comparison](../../step-4-root-block.md#returning-stat-through-a-late-interior-block)
paused, including its builds.

Check the original delegated metadata case with the plain child.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- env PYTHONPATH=linux-kernel/tools/device-tree python3 -B -m unittest -f -v test_ext4_group_path.Ext4GroupPath.test_stat
```

Check [indexed directory metadata](../../step-4-root-block.md#reading-indexed-directory-attributes)
for two mount observations and a named child.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_ext4_index_stat.py -f -v Ext4IndexStat.test_root Ext4IndexStat.test_feature Ext4IndexStat.test_partial_block Ext4IndexStat.test_extra_flag Ext4IndexMemberStat.test_directory
```

Check the metadata format, prior search decisions and plain
directory observations through the shared code.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- env PYTHONPATH=linux-kernel/tools/device-tree python3 -B -m unittest -f -v test_ext4_index_search.Ext4IndexAdmission.test_metadata_format test_ext4_index_search.Ext4IndexAdmission.test_feature test_ext4_index_search.Ext4IndexSearch.test_first_leaf test_ext4_group_root_stat.Ext4GroupRootStat.test_mount test_ext4_group_root_stat.Ext4GroupRootStat.test_flags test_ext4_path_stat.Ext4PathStat.test_directory test_ext4_path_stat.Ext4PathStat.test_directory_flags test_ext4_group_listing.Ext4GroupListing.test_child
```

The [allocation and read cases](test_ext4_blocks.py) reuse the
[synthetic root](#check-a-root-allocation). Check the staged source
files and the expected replies first. In the 1 KiB example, bits 57
through 8191 must be set even though the checksum covers only eight
bytes. Changing a metadata bit with a recalculated checksum must
still fail. In the 4 KiB example, the last sector of the bitmap must
arrive before the caller can request the data block.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_ext4_blocks.py -f -v \
  Ext4Blocks.test_location Ext4Blocks.test_bounds Ext4Blocks.test_layout \
  Ext4Blocks.test_representation Ext4Blocks.test_group Ext4Blocks.test_missing \
  Ext4Blocks.test_bitmap Ext4Blocks.test_requests Ext4Blocks.test_delivery \
  Ext4Blocks.test_bit Ext4Blocks.test_metadata Ext4Blocks.test_upper \
  Ext4Blocks.test_select_data Ext4Blocks.test_data Ext4Blocks.test_free \
  Ext4Blocks.test_board_bitmap Ext4Blocks.test_board Ext4Blocks.test_both_transfers
```

All three board cases report [completed stages](#check-when-the-comparison-stops).
The first checks the bitmap and the resulting request. The second
starts with a complete bitmap delivery. The third follows both
transfers in the same comparison.
Compare [the expected ranges and their limits](../../step-4-root-block.md#mapping-root-data).
These are ordinary hosted calculations over invented bytes. No test
needs to open an image or start the lab.

## Check a linear root directory

The [reader](../../kernel/filesystems/ext4-directory.t) consumes
ordinary bytes. Start with the [synthetic cases](test_ext4_directory.py)
and check the [hosted source selection](#check-a-root-partition-read).
The isolated comparisons stage only the checksum and directory modules.
The volume cases add the mapping, allocation and delivery checks.
Only the board case also needs the board, driver and transport modules.
None of these cases reads a real partition.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_ext4_directory.py -f -v \
  Ext4Directory.test_checksum Ext4Directory.test_coverage Ext4Directory.test_seed \
  Ext4Directory.test_marker Ext4Directory.test_shape Ext4Directory.test_format \
  Ext4Directory.test_large Ext4Directory.test_records Ext4Directory.test_unused \
  Ext4Directory.test_lengths Ext4Directory.test_names Ext4Directory.test_last \
  Ext4Directory.test_maximum Ext4Directory.test_octets Ext4Directory.test_root \
  Ext4Directory.test_anchors Ext4Directory.test_duplicates Ext4Directory.test_aliases \
  Ext4Directory.test_late Ext4Directory.test_damaged Ext4Directory.test_profile \
  Ext4Directory.test_root_large Ext4Directory.test_selected Ext4Directory.test_count \
  Ext4Directory.test_missing_type Ext4Directory.test_wrong_seed Ext4Directory.test_released \
  Ext4Directory.test_board
```

A matching checksum does not guarantee a valid record sequence.
Compare `test_late` and `test_count` with `test_selected`. Keep
the inode bound and the file type feature tied to the primary.
Use [the expected rows](../../step-4-root-block.md#checking-the-first-directory-block)
to check names, type hints and byte ends. The last row stops just
before the checksum tail. Further blocks remain unexamined.

## Check a linear root walk

Start with the [two fixed blocks](test_ext4_iteration.py). The
first contains an unused slot before `bin` and another at its end.
The second begins with an unused slot before `shell`. The next live
name after `bin` is at 1024 + 12. Compare the [expected positions](../../step-4-root-block.md#walking-the-linear-root)
before running anything. These examples cannot identify the contents
of any actual filesystem.

For a Topal comparison, review [the source selection](#check-a-linear-root-directory).
The first seven methods use the checksum and directory modules. The
walk cases add the ext4 reader and extent decoder. Only `test_pages`
adds the [VFS owner](../../kernel/vfs/directory.t) and
[x86-64 encoder](../../kernel/arch/x86_64/vfs/dirent64.t).
All inputs and receipts are invented. The test only computes values.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_ext4_iteration.py -f -v \
  Ext4Iteration.test_positions Ext4Iteration.test_gap Ext4Iteration.test_unused \
  Ext4Iteration.test_duplicate Ext4Iteration.test_late Ext4Iteration.test_cookies \
  Ext4Iteration.test_types Ext4Iteration.test_select Ext4Iteration.test_hash \
  Ext4Iteration.test_single Ext4Iteration.test_walk Ext4Iteration.test_receipt \
  Ext4Iteration.test_replay Ext4Iteration.test_free Ext4Iteration.test_invalid_last \
  Ext4Iteration.test_pages
```

Keep the type hint, inode number, next cookie and byte count separate.
A missing second allocation and a duplicate in the second block both
withhold the complete listing. An unavailable listing must never
become an empty directory at the VFS boundary.

## Check a root member

Read the [fixed entries and requests](test_ext4_lookup.py) and
[selection rules](../../design/root-block.md#tk-ext4-lookup-001).
The table begins at byte 8192 in group zero. Slot 13 starts at
8192 + 12 × 256, or 11264. A request at 10752 would select slot 11.
Both names `shell` and `alt` refer to slot 13. Only the first
provides a type hint. Work out the expected request before checking
[the results](../../step-4-root-block.md#looking-up-a-root-member).
The numbers require no device, mounted directory or image.

For a Topal comparison, review [the walk inputs](#check-a-linear-root-walk)
and the [synthetic inode layout](test_ext4_inode.py). The names,
table, allocation bits and replies all come from the fixtures.
The selected Topal modules use only the checksum and filesystem code.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_ext4_lookup.py -f -v \
  Ext4Lookup.test_reserved Ext4Lookup.test_revision Ext4Lookup.test_coverage \
  Ext4Lookup.test_components Ext4Lookup.test_width Ext4Lookup.test_names \
  Ext4Lookup.test_history Ext4Lookup.test_free Ext4Lookup.test_internal \
  Ext4Lookup.test_target Ext4Lookup.test_hint Ext4Lookup.test_receipt \
  Ext4Lookup.test_checksum
```

Check the outcome for each ticket. A two-block walk uses tickets
11 through 18. Number 19 can select the target with 256 bytes of
space. An absent name, an unavailable lookup and a selected name
awaiting a valid inode reply are different outcomes.

## Check a child directory

Start with the [synthetic directory records](test_ext4_descent.py)
and [walk](test_ext4_walk.py). The names `bin` and `shell` are lists
of bytes. No program with those names is opened or started. The
fixture supplies all grant fields, reply tickets and checksummed
blocks. The [expected offsets](../../step-4-root-block.md#walking-below-the-root)
can be checked from the table start and slot width alone.

Review the [hosted comparisons](#check-the-published-directory-modules)
before running a case. The first three use the checksum and directory
readers. The two range cases use only the extent reader. The combined
walk adds the same filesystem modules as the root lookup.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_ext4_descent.py -f -v \
  Ext4Descent.test_anchors Ext4Descent.test_positions Ext4Descent.test_continuation \
  Ext4Descent.test_ranges Ext4Descent.test_members
```

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_ext4_walk.py -f -v \
  Ext4Walk.test_path Ext4Walk.test_grant Ext4Walk.test_parent Ext4Walk.test_loop \
  Ext4Walk.test_overlap Ext4Walk.test_ancestor Ext4Walk.test_containing Ext4Walk.test_adjacent
```

In the complete example a fresh ticket 20 selects byte 11264.
Tickets 11 through 19 have already been used. A stale grant or
an overlapping directory must prevent the next bitmap request.
A wrong parent invalidates the result even with the correct checksum.
A component naming an ancestor is unavailable. An ordinary absent
name in a valid listing has a definite negative answer.

For the three file cases the target's first run is always at 30. A later
run at 25 overlaps the root. One at 27 overlaps the child. Both
must prevent the read even when the caller requests only the first
byte. A run at 26 must allow the read to start. The next request
asks for the bitmap at byte 3072 with ticket 21. This checks map
selection only. No file data has arrived.

## Check an exact directory search

The [search cases](test_ext4_search.py) distinguish finding one name
from listing a directory. With the compatible directory index feature
and a plain one-block inode, expect the listing to be unavailable.
An exact search can select `bin` at slot 11. Changing the first byte
to uppercase gives a definite miss. An actual index on the inode,
an unsuitable component or a later duplicate must prevent a result.

Work out the [expected requests](../../step-4-root-block.md#walking-below-the-root)
from the invented records first. The child search for `shell` should
select slot 13 only with the right traversal grant. A type hint of 8
can accompany a checked inode type of 4. In that case the regular
file view must be unavailable. The names stay as byte lists throughout.

For execution, review the [hosted comparisons](#check-the-published-directory-modules).
The policy tests use the checksum and directory modules. The other
cases add the extent and filesystem readers. Each comparison checks
both interpreter entry points and both compiler levels. Select only
the cases needed and stop at the first discrepancy.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_ext4_search.py -f -v \
  Ext4SearchPolicy.test_feature Ext4SearchPolicy.test_match
```

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_ext4_search.py -f -v \
  Ext4Search.test_root Ext4Search.test_absent Ext4Search.test_unallocated \
  Ext4Search.test_indexed Ext4Search.test_invalid Ext4Search.test_complete Ext4Search.test_duplicate
```

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_ext4_search.py -f -v \
  Ext4Search.test_child Ext4Search.test_grant Ext4Search.test_target Ext4Search.test_alias
```

### Check a stat lookup without an open

Review the [fixed component reports](test_ext4_path_stat.py) and
[inode and directory builders](test_ext4_component_continue.py).
Compare [the retained request](../../step-4-root-block.md#looking-up-a-stat-request-without-opening-the-file)
to the checked relative path. The earlier component and the final
inode both retain the same request. The negative cases include
the same inode reached by an unrelated search.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_ext4_path_stat.py -f -v \
  Ext4PathStat.test_child Ext4PathStat.test_admission Ext4PathStat.test_exhaustion Ext4PathStat.test_miss
```

### Check a stat result by name

Review the [component cases](test_ext4_path_stat.py) and [file
views](test_range_file.py). Compare the [expected attributes and
errors](../../step-4-root-block.md#completing-a-stat-search).
These calls use invented inode records and observations only.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_ext4_path_stat.py -f -v \
  Ext4PathStat.test_observe Ext4PathStat.test_not_directory Ext4PathStat.test_miss
```

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_range_file.py -f -v \
  RangeFile.test_path_stat RangeFile.test_path_stat_invalid RangeFile.test_grant RangeFile.test_metadata
```

### Check a private program on ext4

Review the [component callers](test_ext4_path_stat.py), the [block
inputs](test_ext4_blocks.py) and the [open control](test_ext4_open.py).
These hosted callers use the checksum, ext4, directory and extent
modules on synthetic records and text bytes. Check the [ticket
sequence, private receipts and refusals](../../step-4-root-block.md#reading-a-private-program-from-the-completed-search).
The separate `Ext4PathStat.test_program_file` regression stopped
after both interpreter checks. Keep [both compiled results](../../step-4-root-block.md#reading-metadata-at-the-grouped-root)
open and leave that comparison aside. The [local](#check-the-main-file-from-lookup-to-storage)
and [grouped VFS tests](test_ext4_group_acquire.py) check
different callers.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_ext4_path_stat.py -f -v \
  Ext4PathStat.test_program_nofollow \
  Ext4PathStat.test_program_directory Ext4PathStat.test_program_trailing
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_ext4_path_stat.py -f -v \
  Ext4PathStat.test_observe
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_ext4_open.py -f -v \
  Ext4Open.test_open_load
```

### Check the main file from lookup to storage

Review the [caller](test_ext4_program_acquire.py), [directory setup](test_ext4_program_search.py),
[reader](test_program_ranges.py) and [two block replies](test_ext4_program_ranges.py).
The caller stages CRC32C, ext4 with its directory and extent helpers,
startup lookup, immutable files and the namespace. Compare the
[five-byte read and refusal cases](../../step-4-root-block.md#acquiring-storage-from-the-program-search).
The path, file text, permissions and all storage replies are invented.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_ext4_program_acquire.py -f -v \
  Ext4ProgramAcquire.test_read Ext4ProgramAcquire.test_binding
```

### Build the tools for paired ext4 reads

The [nested comparison](../../step-4-root-block.md#limiting-lookahead-in-large-modules)
uses a higher Rust optimization level than the [small hosted checks](../../step-4-device-tree.md#hosted-verification).
Build both tools in order from the repository root. Stop on failure.
This keeps the Rust development profile, including debug assertions.
The comparison still builds each Topal caller at both `-O0` and `-O2`
and checks each artifact before running it. Keep the 60-second
timeout per invocation and the 512 MiB comparison limit.

```sh
rtk scripts/run_bounded.py --memory-limit 1455M -- env RUST_MIN_STACK=16777216 CARGO_PROFILE_DEV_OPT_LEVEL=2 CARGO_PROFILE_DEV_DEBUG=0 CARGO_PROFILE_DEV_CODEGEN_UNITS=1024 CARGO_INCREMENTAL=0 cargo build --offline --locked -j1 -p topal-interpreter --bin topal &&
rtk scripts/run_bounded.py --memory-limit 1455M -- env RUST_MIN_STACK=16777216 CARGO_PROFILE_DEV_OPT_LEVEL=2 CARGO_PROFILE_DEV_DEBUG=0 CARGO_PROFILE_DEV_CODEGEN_UNITS=1024 CARGO_INCREMENTAL=0 cargo build --offline --locked -j1 -p topal-compiler --bin topalc
```

### Check the interpreter storage attachment

Use the [paired read builds](#build-the-tools-for-paired-ext4-reads).
Review the [selection and grant cases](test_ext4_program_attach.py),
[single-file delivery](test_ext4_storage.py) and [root observations](test_ext4_blocks.py).
The caller supplies a retained key and provider binding. It stages
CRC32C, ext4 and the two filesystem helpers. Check the [two next
tickets](../../step-4-root-block.md#attaching-a-second-search-to-existing-storage)
and the field changes independently. The spelling and final component
differ even in the passing case.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_ext4_program_attach.py -f -v \
  Ext4ProgramAttach.test_selection
```

### Check both program files on one volume

Use the [paired read builds](#build-the-tools-for-paired-ext4-reads).
Inspect the [caller](test_ext4_program_files.py), [initial admission](test_ext4_program_search.py),
[main grant](test_ext4_program_acquire.py), [ELF fields](test_ext4_interpreter_acquire.py)
and [window delivery](test_ext4_program_ranges.py). The workspace
contains CRC32C, three ext4 modules, the x86-64 ELF reader, interpreter
policy, startup lookup, immutable files and the namespace. Follow the [directory, inode
and data requests](../../step-4-root-block.md#reading-both-files-on-one-volume)
from the admitted main name through release. For the [read-only load rows](../../step-4-root-block.md#returning-both-load-inputs-from-one-volume),
review the [fixed table fields](test_elf_loads.py) and compare the
two full inode views, ordered versions, row indices and lengths.
The original control has no load rows. Both cases compare all five
windows as data and stop after release.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_ext4_program_files.py -f -v \
  Ext4ProgramFiles.test_load_inputs Ext4ProgramFiles.test_files
```

### Check segment reads after renewal

Use the [paired read builds](#build-the-tools-for-paired-ext4-reads).
Review the [synthetic segment caller](test_ext4_segment_reads.py),
[two file records](test_ext4_program_files.py), [window delivery](test_ext4_program_ranges.py)
and [placement rows](test_elf_placement.py). The workspace contains
CRC32C, three ext4 modules, immutable files and the ELF load policy.
Check the [two read-only rows and zero tail](../../step-4-root-block.md#reading-both-segments-after-grant-renewal)
against each of the five earlier answers, the fresh storage tickets
and the independent content observations. Check that [sizing both grants](../../step-4-root-block.md#using-the-same-plan-to-size-and-read)
uses the original descriptions, the exhausted cursors at 24 and 31
and the stored spans of the initial segment plan.
Both segments cover the entire stored file in one window each.
Expect bitmap tickets 31 and 33 from one supply of four tickets.
No guest or disk is involved.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_ext4_segment_reads.py -f -v \
  Ext4SegmentReads.test_contents
```

### Check a split read into private pages

Use the [paired read builds](#build-the-tools-for-paired-ext4-reads).
Review the [caller](test_ext4_private_pages.py), [synthetic root](test_ext4_storage_pair.py),
[numbered bytes](test_ext4_storage.py) and [window delivery](test_ext4_program_files.py).
The seven modules are CRC32C, [block tickets](#check-block-ticket-reservations),
ext4 with its directory and extent helpers, ELF placement and immutable
files. The caller supplies the format and approval decisions. No file
contents are executed or mapped.

Check the [reservation for this page builder](../../step-4-root-block.md#reserving-the-split-reads-before-page-construction).
Have the [ext4 owner](#check-the-device-on-a-program-reservation) take
the device and generation from the pinned view. Expect the request
and receipt (7, 3, 21, 25, 30). The driver keeps [25, 30). Repeating
the proposal against that remainder must yield no receipt or read.
Supply a valid receipt for [generation 4](../../step-4-root-block.md#checking-the-device-before-the-first-private-read)
with the same boundaries and expect no first read. After both correct
reads the file must have no assigned tickets left.

Check [both reads and both zero pieces](../../step-4-root-block.md#filling-private-pages-from-an-ext4-file).
Use the [image reader](#check-private-reader-selection) with a 64-byte
limit and the versions from the idle storage check. Only file pieces
can ask for blocks. Both zero fills use the private page directly.
The first request reads 64 bytes and the second reads the final 56
from the same block. Expect the second allocation check at ticket 23.
The first eight zeros finish the first page. The last four start the
second. A changed byte from the first read must invalidate the later
zero confirmation. Compare the handoff before and after the last piece.
Supply both complete pages with final tickets 9 and 10. After both
confirmations, change only byte zero on the earlier page. Expect
[no proposal or filename](../../step-4-root-block.md#rechecking-the-first-ext4-page-at-handoff)
even with the correct final page and receipt. Check the original pair
against the expected entry, submitted name and reader release.
Check the [remaining image supply](../../step-4-elf-interpreter.md#passing-the-remaining-capacity-to-the-stack)
separately from block tickets. Both file slots are used even though
four piece tickets remain. Use the delivered row for the
[logical access comparison](#check-image-access-ranges) with an
adjacent hypothetical stack. This does not start a stack with
the exhausted file grant. A failed delivery must withhold both lists.
For [slot confirmation](../../design/elf-placement.md#tk-linux-elf-image-slot-001),
check that the eight-byte zero fill after the two reads retains
slot zero. The final four-byte zero fill must use slot one.
Check the whole [VFS and ELF exchange](../../step-4-root-block.md#keeping-both-requests-from-the-file-read-to-the-page-receipt)
against independent little-endian records. The two read answers
must pass the idle version check before staging. Compare both zero
transfers' headers and permissions. Exchange tickets 8 and 9 without
changing the page bytes and require both substitutions to fail.
Both compiled answers for this updated case remain unverified.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_ext4_private_pages.py -f -v Ext4PrivatePages.test_split
```

### Check both segments from the original name

Review the [paired read builds](#build-the-tools-for-paired-ext4-reads)
and the [nine inspection modules](#check-both-program-files-on-one-volume).
The [combined comparison](test_ext4_segment_reads.py) adds only the
[placement and segment policy](../../kernel/policy/elf-loads.t).
Follow the five metadata requests from `/tmp/app` through the selected
interpreter. Check that the [inspected inputs](test_ext4_program_files.py)
supply the file order and both load rows. Check the idle versions
before planning. The [initial plan](../../step-4-root-block.md#using-the-same-plan-to-size-and-read)
supplies the stored spans, page width and transfer limit to
[both grants](#check-renewal-of-block-tickets). Check the versions
again after renewal. Check both content replies and account for the zero
tail without a block request. Check that neither outstanding reply
contributes a version to the combined list and that released readers
cannot supply a completed layout. All observations use invented data
in a hosted comparison.

Each window uses the [ext4 storage operation](#check-a-program-window-and-its-requests)
with one bitmap and one data report. Keep the [active transfer](#check-a-transfer-through-vfs-confirmation)
until VFS confirms the reply. Only [idle files](#check-idle-files-between-program-windows)
pass to the next window. Confirm that the approval check and the
storage comparison use the [same reader observation](#check-private-reader-selection).
The [verification record](../../step-4-root-block.md#using-the-same-plan-to-size-and-read)
confirms both interpreter results, the hosted `-O0` executable
comparison and both separate LLVM text builds. The wrapper reported
signal 15 before confirmation of the `-O2` executable build. An [earlier run](../../step-4-root-block.md#carrying-idle-files-through-the-seven-windows)
reported an explicit timeout.
Keep the complete comparison below as the acceptance check for a change
to the workload or compiler. A successful interpreter result alone
leaves the two hosted compiler profiles open.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_ext4_segment_reads.py -f -v \
  Ext4InspectedSegments.test_from_name
```

### Compare the seven-window inputs and expected answer

Review the [caller](test_ext4_segment_reads.py), the fixed inputs in
[both files](test_ext4_program_files.py) and the [source comparison](ext4_queue_inputs.py).
The `--segments` selection calls the source builder directly. It
intercepts the comparison before workspace setup or tool use. It
checks the library declarations and ten module paths before reading
the modules. It reports the file caller length and hashes the source
and ordered dependencies separately from the expected standard output.
The output includes the terminating newline.

```sh
rtk proxy python3 -B linux-kernel/tools/device-tree/ext4_queue_inputs.py --segments
```

Compare the expected output digest with the [original observation](../../step-4-root-block.md#from-program-name-to-segment-contents).
An input change can preserve that answer. Neither digest establishes
that a tool produced it. The [source checks](test_ext4_measurement.py)
also verify that removing modules stops the comparison before hashing.

```sh
rtk proxy python3 -B linux-kernel/tools/device-tree/test_ext4_measurement.py -f -v \
  SegmentInputChecks.test_expected_stdout SegmentInputChecks.test_incomplete_sources
```

### Measure the combined ext4 caller

For a compiler output comparison, review the [ten modules and caller](#check-both-segments-from-the-original-name)
and the [measurement](measure_ext4_queue.py). The `--segments` case
intercepts that caller before either interpreter. It checks the source
selection, builds verified hosted `-O0` LLVM text, checks the manifest
and counts instructions as in the [child read measurement](#measure-the-child-read-llvm-text).
Match the printed input digest to the [recorded input](../../step-4-elf-interpreter.md#checking-every-private-page-at-handoff)
before comparing sizes. The [completed child counter](#measure-the-child-read-llvm-text)
cannot establish the whole command's peak memory, explain a termination
or verify the executable.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/measure_ext4_queue.py --segments
```

### Check optimized text for the seven reads

To check whether the [ten-module caller](#measure-the-combined-ext4-caller)
can produce verified optimized text, start with the [latest result](../../step-4-root-block.md#using-the-same-plan-to-size-and-read)
and [profile comparison](../../step-4-root-block.md#verifying-optimized-text-for-seven-reads).
For a changed input, check the [source selection](#compare-the-seven-window-inputs-and-expected-answer)
and the [measurement](measure_ext4_queue.py) first. These [mock checks](test_ext4_measurement.py)
cover the caller identity, transformed text and a missing pipeline.

```sh
rtk proxy python3 -B linux-kernel/tools/device-tree/test_ext4_measurement.py -f -v \
  SegmentInputChecks.test_optimized_segment_selection MeasurementChecks.test_optimized_text \
  MeasurementChecks.test_optimized_pipeline_required
```

Check the [compiler](../../../src/topal-compiler/src/toolchain.rs)
still stops at LLVM text. Compare the input digest with the `-O0`
measurement. Require the exact profile, `topal.optimization-plan/1`
and, only at `-O2`, `llvm.default-pipeline/22` in the manifest.
Verify the whole output before reporting bytes. LLVM may inline or
remove functions, so the optimized comparison omits the private
function counts. Neither measurement links or runs the application.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/measure_ext4_queue.py --segments --optimized
```

### Check the interpreter from name to storage

Use the [paired read builds](#build-the-tools-for-paired-ext4-reads).
Inspect the [two callers](test_ext4_interpreter_acquire.py), [header fields](test_elf_files.py),
[single table row](test_elf_interpreter.py) and [program search](test_ext4_program_search.py).
Check both sides of the [five VFS reads](../../step-4-root-block.md#reading-the-interpreter-selected-by-the-main-file)
against the same fixed tickets and contents. The first caller supplies
fixed replies to the x86-64 reader and interpreter policy. The second
adds CRC32C, ext4 with both helpers, immutable files and the namespace.
It uses the reader's requests directly, supplies three main provider
replies and uses the [ext4 window helper](test_ext4_program_ranges.py)
twice for the selected interpreter. Check file order and the versions
before and after release. Each case gets a fresh workspace.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_ext4_interpreter_acquire.py -f -v \
  InterpreterRequests.test_requests Ext4InterpreterAcquire.test_pair
```

### Check interpreter reads on ext4

Review the [two-window caller](test_ext4_interpreter.py), [synthetic
component walk](test_ext4_path_stat.py) and [second reader](test_range_retained_window.py).
This adds the immutable file module to the four ext4 comparison
dependencies. Check the [four block tickets and two byte lists](../../step-4-root-block.md#reading-two-interpreter-windows-on-ext4).
All storage observations come from fixed data. The separate [file
table comparison](#check-both-mounted-file-tables) checks who issues
the interpreter requests.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_ext4_interpreter.py -f -v \
  Ext4Interpreter.test_windows
```

### Check private storage between reads

Review the [storage cases](test_ext4_storage.py), [invented path](test_ext4_path_stat.py)
and [numbered file](test_ext4_interpreter.py). The caller uses the
four ext4 modules with synthetic VFS and block replies. Check the
[original ticket and clipped byte count](../../step-4-root-block.md#keeping-storage-between-private-reads)
separately. A later window uses only the remaining block tickets.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_ext4_storage.py -f -v \
  Ext4Storage.test_windows Ext4Storage.test_selection Ext4Storage.test_reply
```

### Check completed block deliveries

Use the [paired read builds](#build-the-tools-for-paired-ext4-reads).
Review the [storage caller](test_ext4_storage.py) and the [single
window](#check-private-storage-between-reads) first. Compare the
request before the final delivery with the resulting piece or
refusal. Check an empty list against an existing receipt and a
failed list against a later matching reply. All inputs are invented.
See the [delivery report](../../step-4-root-block.md#applying-completed-block-deliveries).

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_ext4_storage.py -f -v \
  Ext4Storage.test_deliveries
```

### Check a program window and its requests

Use the [paired read builds](#build-the-tools-for-paired-ext4-reads).
The [window comparison](test_ext4_storage.py) uses a synthetic
120-byte file and the four modules for [private storage](#check-private-storage-between-reads).
Check the initial and pre-final requests against tickets 21 and 22.
Continue a partial batch with the single-report operation. After a
matching receipt, expect ticket 23. A repeated allocation report
must withhold the piece, including when a valid block follows.
Check busy storage, a completed answer and a mismatched request too.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_ext4_storage.py -f -v \
  Ext4Storage.test_window_reports Ext4Storage.test_window_refusals
```

### Check idle files between program windows

Use the [paired read builds](#build-the-tools-for-paired-ext4-reads).
Review the [single file](test_ext4_storage.py), [two descriptions](test_ext4_storage_pair.py)
and the [storage transitions](../../kernel/filesystems/ext4.t).
Both comparisons use CRC32C and three ext4 modules with invented
blocks. Only an idle store or a matching final answer should supply
the files for the next window. Compare versions using fresh views
and check that the other description still has its original tickets.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_ext4_storage.py -f -v \
  Ext4Storage.test_idle Ext4Storage.test_reply
```

For the second comparison, check the two descriptions of inode 13.
Tickets 25 and 26 belong to description 42. A grant containing either
remains unavailable even after a matching receipt. The version control
also checks the original storage interface against changed pins.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_ext4_storage_pair.py -f -v \
  Ext4StoragePair.test_idle_pair Ext4StoragePair.test_versions
```

### Check a transfer through VFS confirmation

Use the [paired read builds](#build-the-tools-for-paired-ext4-reads).
Follow [one file](test_ext4_storage.py) through collection, conversion
to storage and back, and confirmation. Check the original ticket, all
120 bytes and the next free ticket. Compare the [window](#check-a-program-window-and-its-requests)
and separate delivery paths, including partial and refused batches.
An empty batch on an existing receipt must retain that receipt.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_ext4_storage.py -f -v \
  Ext4Storage.test_transfer Ext4Storage.test_window_reports Ext4Storage.test_window_refusals Ext4Storage.test_deliveries
```

In the [paired case](test_ext4_storage_pair.py), compare the active
transfer and the separate operations on the same invented inode. A
receipt for description 42 must leave ticket 21 for description 41.
Check the spent grant and a crossed ticket before accepting the
[transfer](../../design/root-block.md#tk-ext4-program-transfer-001).

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_ext4_storage_pair.py -f -v \
  Ext4StoragePair.test_transfer_pair Ext4StoragePair.test_idle_pair
```

### Check paired ext4 grants

Use the [paired read builds](#build-the-tools-for-paired-ext4-reads).
Review the [paired storage cases](test_ext4_storage_pair.py) and the
[single file setup](test_ext4_storage.py). Follow the [two searches](../../step-4-root-block.md#excluding-both-searches-from-storage-grants)
for `shell` and `alt` through the same [root directory](test_ext4_lookup.py).
Compare both grants against both histories, including an empty
interval and a gap in one history. Then check the [two ticket
intervals](../../step-4-root-block.md#retaining-both-storage-grants)
after the first file has already spent two tickets. Compare the same
reads and refusals for `bin//shell` and the root entry `shell`.
For the [interval checks](../../step-4-root-block.md#keeping-the-original-ticket-intervals)
try both file orders. Check adjacency, overlap, full containment,
an empty grant inside a nonempty one and a disjoint gap.
The conflicting size comes from a second synthetic inode observation.
The VFS replies are fixed values. The [idle storage comparison](../../step-4-root-block.md#checking-idle-storage-against-both-file-versions)
checks each field of the second view, the length of both lists
and the distinction between file order and storage order.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_ext4_storage_pair.py -f -v \
  Ext4StoragePair.test_nested_pair Ext4StoragePair.test_pair \
  Ext4StoragePair.test_grants Ext4StoragePair.test_search_tickets Ext4StoragePair.test_versions
```

### Check renewal of block tickets

Use the [paired read builds](#build-the-tools-for-paired-ext4-reads).
Review the [two synthetic searches](test_ext4_storage_pair.py) and
[renewal proposals](test_ext4_renewal.py). Compare the [old intervals,
gaps and first new ticket](../../step-4-root-block.md#renewing-a-grant-without-a-new-lookup)
against each lookup and each grant. These callers supply the views
and versions directly. The four modules are CRC32C, ext4 and its
directory and extent helpers.

For [paired renewal](../../step-4-root-block.md#renewing-both-grants-together),
compare two descriptions of the same inode. The pair is stored
in reverse file order. Expect allocation requests at 25 and 27
and check that both earlier grants remain excluded. Try a second
proposal for the first description with its updated cursor. Even
when two successive single renewals could succeed, the pair must
be unavailable. Check both orders of overlapping new grants.

Compare the [ticket count](../../step-4-root-block.md#counting-tickets-against-the-retained-file)
to the retained description and remaining grant. With no tickets
left, expect no block request for a hole and refusal of a stored
read. Check that counting leaves the next ticket unchanged.

For [two windows](../../step-4-root-block.md#sharing-one-ticket-interval-between-two-windows),
check both request orders against one supply of four tickets. A
one-ticket remainder cannot pay for half a replacement. A full
grant needs no replacement. Check that a collision on the second
file withholds both files even when the first two tickets are free.

For [split spans](../../step-4-root-block.md#sizing-grants-for-all-stored-spans),
split 120 bytes at 64 and revisit eight bytes in the same block.
Expect six tickets for the main file and four for the interpreter.
Check the direct load separately. A zero-length span needs no tickets.
An omitted file, stale size, conflicting split rules or insufficient
capacity must withhold the entire result.

For [queue reservation](../../step-4-root-block.md#confirming-the-assigned-ticket-range),
offer twelve tickets for the pair. Check that the first ten go to the
two descriptions and the remaining two stay with the owner. Cover the
same plan again and expect an explicit empty assignment. Check that a
short supply or a collision on the second file yields no interval.
Change each reservation boundary and the inode generation separately.
Also reverse both the views and the versions together.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_ext4_renewal.py -f -v \
  Ext4Renewal.test_history Ext4Renewal.test_searches \
  Ext4Renewal.test_pair Ext4Renewal.test_pair_refusals \
  Ext4Renewal.test_demand Ext4Renewal.test_sparse_demand \
  Ext4Renewal.test_cover_pair Ext4Renewal.test_cover_refusals \
  Ext4Renewal.test_cover_spans Ext4Renewal.test_stored_main_only \
  Ext4Renewal.test_span_versions Ext4Renewal.test_span_refusals \
  Ext4Renewal.test_allocation Ext4Renewal.test_reservation
```

### Check the device on a program reservation

The [five-module comparison](test_ext4_queue_reservation.py) adds
the [ticket driver](../../kernel/drivers/block-tickets.t) to the
[renewal cases](#check-renewal-of-block-tickets). Check both file
views, the exact receipt and the supply left over. Try the same
ticket numbers on another device and on a later media generation.
Reversing the file order or changing only the inode generation must
also prevent acceptance.

The [mixed cases](../../step-4-root-block.md#matching-both-files-to-one-device)
use a second synthetic partition and root lookup. Verify that both
views and the ordinary interval are available before checking that
the pair cannot share a queue. The second file already has enough
tickets. Neither case opens a device or mounts a filesystem.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_ext4_queue_reservation.py -f -v \
  Ext4QueueReservation.test_pair Ext4QueueReservation.test_receipt \
  Ext4QueueReservation.test_device Ext4QueueReservation.test_generation
```

### Check interleaved VFS and ext4 reads

Review the [three windows](test_ext4_program_ranges.py), [storage
setup](test_ext4_storage.py), [grants](test_ext4_storage_pair.py)
and [VFS readers](test_program_ranges.py). This caller adds the
immutable file module to the four ext4 comparison modules. Check
the [order of block tickets and confirmations](../../step-4-root-block.md#alternating-the-two-vfs-readers)
and both versions after each reader has used its last ticket.
The caller supplies numbered bytes and two approved selections
of one member. It does not interpret file contents.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_ext4_program_ranges.py -f -v \
  Ext4ProgramRanges.test_interleave
```

### Check a private read across a hole

Inspect the [sparse window](test_ext4_program_ranges.py) and the
[fixed one-block inode](test_ext4_path_stat.py). Use the same
five modules as the interleaved comparison. Check [both receipts
and the complete answer](../../step-4-root-block.md#completing-one-private-read-across-a-hole).
The hole requires no block report. Compare the [image request](../../step-4-root-block.md#reading-a-complete-image-interval-across-a-hole)
with an ordinary 64-byte read from the same starting byte. Only
the image read must refuse a count beyond EOF. Check its remaining
range after two bytes and verify that both paths resume at ticket 23.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_ext4_program_ranges.py -f -v \
  Ext4ProgramRanges.test_sparse_image Ext4ProgramRanges.test_sparse_window
```

### Check ELF inspection on ext4

Review the [synthetic file](test_ext4_inspection.py), the [two
block observations per window](test_ext4_program_ranges.py) and
the [private grant](test_ext4_storage.py). The five storage and VFS
modules are joined by the x86-64 metadata reader and interpreter
selection policy. Compare the [requests and read-only row](../../step-4-root-block.md#reading-elf-metadata-from-an-ext4-member)
with the fixed header and table. Check for an empty storage report
before the final answer is retired, one confirmed version afterwards
and no reader version after release.
For the [name case](../../step-4-root-block.md#reading-a-name-across-the-prefix-boundary),
check the 256-byte prefix, the complete 17-byte reply and both
separators in the returned spelling. The root member and its table
contain no load segments. Both cases use the same seven modules.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_ext4_inspection.py -f -v \
  Ext4Inspection.test_name Ext4Inspection.test_direct
```

### Check a directory stat result

Review the [inode cases](test_ext4_path_stat.py) and [mount grants](test_range_file.py).
Compare the [selected type, end of the name and mode](../../step-4-root-block.md#observing-a-directory-member).
The fixed directory and regular file cases share the same metadata
decoder. They use synthetic read reports and no disk.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_ext4_path_stat.py -f -v \
  Ext4PathStat.test_directory Ext4PathStat.test_directory_slashes Ext4PathStat.test_directory_dot \
  Ext4PathStat.test_directory_unallocated Ext4PathStat.test_directory_flags Ext4PathStat.test_observe \
  Ext4PathStat.test_not_directory Ext4PathStat.test_miss
```

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_range_file.py -f -v \
  RangeFile.test_directory_stat RangeFile.test_path_stat RangeFile.test_path_stat_invalid \
  RangeFile.test_grant RangeFile.test_metadata
```

### Check a short link stat result

Review the [inode builder](test_ext4_link.py), the [fixed component
reports](test_ext4_path_stat.py), the [mount checks](test_range_file.py)
and the [hosted harness](#check-the-published-directory-modules).
Compare the [selected inode, length and allocation](../../step-4-root-block.md#observing-a-short-link).
Names, targets, timestamps and disk blocks are values in memory.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_ext4_path_stat.py -f -v \
  Ext4PathStat.test_link Ext4PathStat.test_link_missing_target Ext4PathStat.test_link_follow \
  Ext4PathStat.test_link_slash Ext4PathStat.test_link_middle Ext4PathStat.test_link_text \
  Ext4PathStat.test_directory_slashes Ext4PathStat.test_directory_flags Ext4PathStat.test_observe \
  Ext4PathStat.test_not_directory Ext4PathStat.test_miss
```

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_range_file.py -f -v \
  RangeFile.test_link_stat RangeFile.test_directory_stat RangeFile.test_path_stat RangeFile.test_path_stat_invalid
```

### Check a relative link during stat

Review the [fixed walks](test_ext4_stat_follow.py), their [common
setup](test_ext4_path_stat.py) and the [hosted comparison](#check-the-published-directory-modules).
Compare the [tickets, names and error decisions](../../step-4-root-block.md#following-a-relative-link-during-stat).
The [open controls](test_ext4_component_continue.py) share the link
parent and ticket check. All block contents and permissions are
synthetic. Neither the name nor the link text goes to the host filesystem.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_ext4_stat_follow.py -f -v \
  Ext4StatFollow.test_target Ext4StatFollow.test_child Ext4StatFollow.test_trailing Ext4StatFollow.test_self \
  Ext4StatFollow.test_binding Ext4StatFollow.test_no_follow Ext4StatFollow.test_no_ticket
```

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_ext4_component_continue.py -f -v \
  Ext4ComponentContinue.test_relative Ext4ComponentContinue.test_absolute
```

### Check a stat restart in the namespace

Review the [synthetic replies](test_stat_restart.py) and the [shared
namespace](test_open_restart.py). Compare the [root, mount, limit
and suffix decisions](../../step-4-root-block.md#returning-to-the-namespace-during-stat).
Only the namespace module is staged. No filesystem reads or descriptor
requests are part of either comparison.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_stat_restart.py -f -v \
  StatRestart.test_chain StatRestart.test_root StatRestart.test_shared_budget StatRestart.test_inconsistent
```

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_open_restart.py -f -v \
  OpenRestart.test_chain OpenRestart.test_root OpenRestart.test_shared_budget OpenRestart.test_inconsistent OpenRestart.test_intent
```

### Check the ext4 stat restart

Review the [two absolute targets](test_ext4_stat_follow.py) and the
[expected bytes and ticket exclusions](../../step-4-root-block.md#returning-an-ext4-stat-link-to-the-namespace).
These callers use the [same synthetic source set](#check-a-relative-link-during-stat)
as the relative cases. The new mount request is an input to the
filesystem check.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_ext4_stat_follow.py -f -v \
  Ext4StatFollow.test_root_grant Ext4StatFollow.test_absolute
```

### Check a stat lookup across mounts

Review the [combined caller](test_ext4_stat_restart.py), the
[fixed namespace](test_open_restart.py) and the [synthetic ext4
observations](test_ext4_stat_follow.py). Compare the [handoff,
next three selections and target fields](../../step-4-root-block.md#following-an-absolute-link-across-mounts-during-stat).
This adds only the namespace module to the filesystem comparison.
Both mount names are byte lists.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_ext4_stat_restart.py -f -v \
  Ext4StatRestart.test_return
```

### Check mounted root attributes

Review the [fixed records](test_ext4_root_load.py) and [mount
confirmations](test_range_file.py). Compare [the selected volume,
inode, visible fields and refusals](../../step-4-root-block.md#observing-the-mounted-root).
Only invented bytes and mount values are used here.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_ext4_root_load.py -f -v \
  Ext4RootLoad.test_root_stat Ext4RootLoad.test_root_stat_flags Ext4RootLoad.test_root_stat_time Ext4RootLoad.test_root
```

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_range_file.py -f -v \
  RangeFile.test_root_stat RangeFile.test_directory_stat RangeFile.test_path_stat RangeFile.test_path_stat_invalid
```

### Check an open directory observation

Review the [selection cases](test_ext4_open_directory.py), the
[live reference and mount checks](test_range_file.py) and the
[hosted comparison](#check-the-published-directory-modules).
Compare the [two retained inodes and the alias cases](../../step-4-root-block.md#observing-an-open-directory).
These callers use synthetic listings and permission decisions.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_ext4_open_directory.py -f -v \
  DirectorySelection.test_request DirectorySelection.test_child DirectorySelection.test_independent
```

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_range_file.py -f -v \
  RangeFile.test_listing_stat RangeFile.test_root_stat RangeFile.test_directory_stat RangeFile.test_path_stat
```

### Check the component loader

Start with the [component contract](../../design/root-block.md#tk-ext4-component-load-001)
and the [synthetic cases](test_ext4_component_load.py). Review the
[hosted comparison](#check-the-published-directory-modules) first.
The loader uses the four checksum and filesystem modules from
the [root metadata sequence](#check-the-ext4-root-metadata-sequence).
The small fixture starts with an allocated root. It needs no device,
image or VM. Check the first block at 25 KiB and the inode 11 record
at `8192 + 10 × 256 = 10752` bytes. Each request retains the granted
capacity of 1024 bytes, even when it needs only 256.

Waiting must preserve the selection. Cancellation, mismatches and
failed reads must leave no target or evidence of absence. Two tickets
are sufficient to report a miss in one block. A hit needs a third.
Only a delegated miss should retain the original open request. For
two blocks the second bitmap request must use a new ticket, even
when the first block contained the name. An invalid final checksum
must prevent the inode request.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_ext4_component_load.py -f -v \
  Ext4ComponentLoad.test_selected Ext4ComponentLoad.test_admission Ext4ComponentLoad.test_reports \
  Ext4ComponentLoad.test_missing Ext4ComponentLoad.test_exhausted Ext4ComponentLoad.test_two_blocks \
  Ext4ComponentLoad.test_wrong_inode Ext4ComponentLoad.test_child
```

### Check a delegated continuation

Review the [continuation rules](../../design/root-block.md#tk-ext4-component-continue-001)
and [fixed records](test_ext4_component_continue.py). Use the same
four modules and fresh applications as the [component checks](#check-the-component-loader).
The directory and file have separate grants. Verify that only the
exact `bin//shell` spelling can authorize the descent and the open.
After inode 11 at ticket 17, expect the allocation check on ticket 18.
An exclusive end of 18 must leave the target available without a
further selection. Check the original spelling on a child miss and
the replacement request on a relative link miss.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_ext4_component_continue.py -f -v \
  Ext4ComponentContinue.test_descend Ext4ComponentContinue.test_binding \
  Ext4ComponentContinue.test_exhaustion Ext4ComponentContinue.test_miss \
  Ext4ComponentContinue.test_relative Ext4ComponentContinue.test_redirected_directory \
  Ext4ComponentContinue.test_absolute
```

For a redirected directory, only the rewritten path and reduced
allowance can authorize the next step. For an absolute link, verify
the [namespace handoff](../../design/root-block.md#tk-ext4-open-restart-001)
and the absence of a local read.

### Check one queue through directory search

Follow the [metadata schedule](#check-the-ext4-root-metadata-sequence)
and [derive the sector numbers](../../step-4-root-block.md#following-the-queue-to-a-name)
before running the [queue comparison](test_ext4_queue_search.py).
This uses the same seven Topal modules and a fresh workspace for
each case. The provider supplies invented 512-byte sectors. No
device, disk image, guest or mount is involved.

Check that `root-load-request` selects tickets 11 through 14. The
first sector alone must leave the header pending without a delivery.
Feed the four complete reports to `root-load-return`. Expect
`RootReady`, no further metadata request and the verified root from
`loaded-root`. Continue on the same port with the allocation bitmap
and directory block. Ticket 14 cannot be reused for the bitmap.

Expect a fresh inode request only for `bin`. Changing the first byte
to uppercase should give a definite miss. Changing the last checksum
byte should make the lookup unavailable even though the name bytes
are intact. Check that the port returns to idle in all three cases.

Use the [documented interpreter build](../../step-4-device-tree.md#hosted-verification).
Build `topalc` separately with the same Rust optimization level.
The caller still runs at both Topal `-O0` and `-O2`. Stop on the first
failed prerequisite.

```sh
rtk scripts/run_bounded.py --memory-limit 1455M -- env CARGO_INCREMENTAL=0 CARGO_PROFILE_DEV_DEBUG=0 CARGO_PROFILE_DEV_CODEGEN_UNITS=1024 CARGO_PROFILE_DEV_OPT_LEVEL=1 RUST_MIN_STACK=16777216 cargo build --offline --locked --package topal-compiler --bin topalc -j1
```

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_ext4_queue_search.py -f -v \
  Ext4QueueSearch.test_found Ext4QueueSearch.test_missing Ext4QueueSearch.test_invalid_tail
```

For the [member comparison](test_ext4_queue_search.py), keep inode
11 selected and supply sector 2117 as submission 22. Its first half
contains the record. The second half contains 256 bytes of padding.
Expect exactly the first 256 bytes and an idle port in both cases.
The [synthetic inode constructor](test_ext4_inode.py) uses the inode
number in the checksum seed. A record checksummed for inode 13 must
leave the target unavailable even though both slots are allocated.

For `test_relocated`, move the table to blocks 16 through 19 and
update the allocation bitmap and checksums. The [offset calculation](../../step-4-root-block.md#moving-the-inode-table)
changes both inode requests while the two bitmap locations and the
directory block stay fixed. Only the new offset should supply the target.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_ext4_queue_search.py -f -v \
  Ext4QueueSearch.test_member Ext4QueueSearch.test_other_inode Ext4QueueSearch.test_relocated
```

For [a regular file open](../../step-4-root-block.md#following-a-regular-file-open-on-the-same-queue)
follow the same seven modules through the [component loader](#check-the-component-loader).
The provider supplies the inode for `shell` in sector 2118. Check
that both waiting reports preserve the selected ranges. Expect no
backing under the root grant and a matching offer for description 9
under the file grant. The fixture supplies only synthetic metadata.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_ext4_queue_search.py -f -v \
  Ext4QueueSearch.test_component
```

## Check descriptor installation after the queue lookup

Review the [two callers](test_ext4_queue_file.py) and the
[mount contract](../../step-4-root-block.md#installing-a-descriptor-after-the-queue-lookup).
The first uses `descriptor-arguments`, `descriptors`, `namespace` and
`open-flags` to resolve the invented path `/disk/shell`. Check the
proposed description and the entire delegation. The second uses the
seven queue modules with `descriptor-arguments`, `descriptors` and
`immutable-file`. Both build the inherited table. The callers share
fixed expectations only. Neither runs the output of the other.

Check that `component-open` uses the request retained with the target.
Expect the mismatched grant to leave descriptor 4 free. Check that
the [file owner](../../step-4-source-descriptors.md#confirming-a-new-file-description)
discards the candidate when installation is withheld. The matching
grant should install descriptor 4, confirm description 5 and serial 1,
and select five bytes at offset zero. Check the source, dependency
and executable digests in each hosted comparison.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_ext4_queue_file.py -f -v \
  MountDelegation.test_request Ext4QueueFile.test_open
```

For the [complete read](../../step-4-root-block.md#reading-through-the-installed-descriptor),
use the ten modules from the second comparison. Check the smaller
filesystem's descriptor width and inode offsets. The [file loader](#check-the-ext4-file-loader)
must retain tickets 18 and 19 through the respective half-block
reports. Follow the [retained open](../../step-4-root-block.md#retaining-the-opened-file-for-a-read)
from `open-backing` to `open-file-load`. The [VFS provider request](../../step-4-source-descriptors.md#starting-a-read-on-the-right-open-description)
must name description 5. A failed copy permits the same initial
request and EOF has none. The reader needs both sectors of block 30 even though the
file ends in the first. Expect a [proposal](../../step-4-source-descriptors.md#waiting-for-the-storage-provider)
for (5, 0, 5), the piece `abcde` and no remaining window. Pass the
reply from that same loader step to the VFS before checking the
two copy receipts. A rejected copy leaves the offset unchanged but
the next allocation check needs ticket 20. A matching copy leads to
EOF and no new load. All data and receipts are fixed byte lists.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_ext4_queue_file.py -f -v \
  Ext4QueueFile.test_read
```

To check the whole path in one application, review the same ten
modules with [namespace](../../kernel/vfs/namespace.t) and
[open flags](../../kernel/arch/x86_64/vfs/open-flags.t). The
`Ext4QueuePath` cases inherit both sets of assertions. The application
obtains its delegation from the namespace. Only the grants and expected
answers depend on the fixture's choice of description and suffix.
Use the [hosted compiler build](#check-one-queue-through-directory-search)
with [early release of shared definitions](../../step-4-root-block.md#releasing-duplicate-checked-bodies-before-emission)
and [union forwarding](../../step-4-root-block.md#passing-an-unchanged-union-between-functions).

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_ext4_queue_file.py -f -v \
  Ext4QueuePath.test_open Ext4QueuePath.test_read
```

For [successive reads](../../step-4-root-block.md#reading-twice-through-one-descriptor),
use the same twelve modules and the five-byte inode. Make two
three-byte requests to descriptor 4. Expect `abc`, then `de`, then
EOF. Follow the returned port across submissions 14 and 15 and the
published file across calls. Only the second confirmation can release
the last two bytes. The second call needs its own bitmap and data
tickets even though the sectors repeat.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_ext4_queue_file.py -f -v \
  Ext4QueuePath.test_series
```

For [two reads across a block boundary](../../step-4-root-block.md#reading-across-two-blocks-on-one-queue),
review the same twelve modules and the two extents in `small_records`.
Starting at 1021 leaves three bytes in block 30. The VFS must
acknowledge those bytes and request four more before the loader
selects block 27. A partial assembly must give no new provider start.
Check both half-block reports. Both proposals should retain (5, 1021, 7).
Reusing the first reply for the second must give no transfer. Check
the final `XYZHELL` with the correct reply. Only the last collection
can start another request with ticket 22.

Compare [the following windows](../../step-4-root-block.md#seeking-before-the-two-block-read).
The positional case supplies 1021 to the read. Its next window begins
at zero. The seek case moves to eight bytes before the end of the
file. The read supplies no position. Its next window should contain
only the last byte, at offset 1028.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_ext4_queue_file.py -f -v \
  Ext4QueuePath.test_seek Ext4QueuePath.test_positional
```

For the [child directory case](../../step-4-root-block.md#reading-through-a-child-directory-on-one-queue),
review the same twelve hosted modules, the `bin` inode, its directory
data and the three independent access decisions. Follow tickets 15
through 20 across both components. The directory uses block 27 and
the file uses block 30. Compare every shared interval with both the
root record and the selected inode. The bitmap and directory folds
must preserve the selection before the second report. The data fold
must offer no bytes at that point. Verify the retained double
separator, the selected path and the complete offer in `Ext4QueuePath`.
`Ext4QueueFile` starts with the same delegation and runs all 19
submissions in a fresh application with the ten queue and file
modules. Only complete blocks go to the loaders in this case.
Check the same offer and idle port in both. After a rejected
copy the retry starts with ticket 23. After the accepted copy EOF
starts no load.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_ext4_queue_file.py -f -v \
  Ext4QueuePath.test_child_read Ext4QueueFile.test_child_read
```

To check the entire path in a single application, inspect
`Ext4QueuePath.test_child_publication`. It keeps all the pathname,
frame and partial delivery checks from `Ext4QueuePath.test_child_read`.
It also checks the same two outcomes as the ten-module case. A receipt
for `abcdX` should leave all five bytes at offset zero, with the next
bitmap request on ticket 23. A receipt for `abcde` should publish five
and leave the next read at EOF without a provider request.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_ext4_queue_file.py -f -v \
  Ext4QueuePath.test_child_publication
```

For the [retry on the same queue](../../step-4-root-block.md#retrying-a-child-read-after-a-failed-copy),
review `REJECTED_COPY`, `retry_read` and `following_block` in
[the test source](test_ext4_queue_file.py). Follow the rejected
publication to a new call at offset zero. Start with `/disk/shell`.
The 14th submission completes the first offer. Look for a new
bitmap request on ticket 20 and a data request on ticket 21.
The second offer must supply the five bytes before EOF.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_ext4_queue_file.py -f -v \
  Ext4QueuePath.test_retry
```

In the longer child comparison, submissions 20 and 21
must recheck the allocation bitmap with ticket 23. Submissions
22 and 23 must read the two data sectors with ticket 24. Follow the
two ordered folds. The observations before the second sector must
show the original selection and no early piece. The matching receipt
must use the second offer. Expect five bytes, an idle port and EOF.
The ten-module case starts at the same fixed delegation as the
shorter file test and supplies complete blocks for the first read.
Verify the version, offset and piece. The twelve-module case obtains
the delegation from the namespace and supplies partial reports on
both reads. Keep results for those cases separate.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_ext4_queue_file.py -f -v \
  Ext4QueueFile.test_child_retry
```

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_ext4_queue_file.py -f -v \
  Ext4QueuePath.test_child_retry
```

### Check a stat record after the queue lookup

Review the [three cases](test_ext4_queue_file.py), their fixed
[inodes](test_ext4_inode.py) and the [independent record packer](test_mounted_stat.py).
All add the x86-64 stat module. Only the second caller includes
the descriptor table and adapter. The queue and every reply are
ordinary Topal values.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_ext4_queue_file.py -f -v \
  Ext4QueuePath.test_named_stat Ext4QueuePath.test_stat Ext4QueuePath.test_directory_stat
```

Compare [the regular file observations](../../step-4-root-block.md#from-a-pathname-to-a-stat-record)
and [the directory record](../../step-4-root-block.md#from-a-directory-name-to-a-stat-record).
The pathname cases must ignore the descriptor and retain the original
delegation, including trailing slashes. The descriptor case must leave
the next read position at zero. Every byte must agree with the
independent layout.

### Check a short link record after the queue lookup

Review the [three callers](test_ext4_queue_file.py), the [two names](test_ext4_follow.py),
[inode builder](test_ext4_inode.py) and [independent layout](test_mounted_stat.py).
Compare the [selected name, link fields and receipts](../../step-4-root-block.md#from-a-short-link-to-a-stat-record).
The sample names are byte lists, never paths opened by the harness.
These [hosted comparisons](#check-the-published-directory-modules)
need no image, real device or guest.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_ext4_queue_file.py -f -v \
  Ext4QueuePath.test_link_stat Ext4QueuePath.test_named_stat Ext4QueuePath.test_directory_stat
```

### Check the target record after a relative or absolute link

Review the [four callers](test_ext4_queue_file.py), the [fixed directory
and target](test_ext4_follow.py) and the [hosted comparison](#check-the-published-directory-modules).
Compare [the two restart decisions](../../step-4-root-block.md#comparing-absolute-and-relative-targets-on-one-queue)
and [the four final selections and target record](../../step-4-root-block.md#from-a-followed-link-to-a-stat-record).
The absolute and relative names, sector contents and receipts are
fixed data. Only the open comparison uses a descriptor table.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_ext4_queue_file.py -f -v \
  Ext4QueuePath.test_absolute_stat Ext4QueuePath.test_follow_stat Ext4QueuePath.test_link_stat Ext4QueuePath.test_link_open
```

### Check a program name on the queue

Review `Ext4QueuePath.test_program_search` in the [queue comparisons](test_ext4_queue_file.py),
the [synthetic root](test_ext4_root_load.py) and the [startup inputs](test_exec_lookup.py).
The [hosted comparison](#check-the-published-directory-modules) adds
startup lookup, the immutable file module and namespace to the seven
board and storage modules. Compare the [delegations, frames and
permission request](../../step-4-root-block.md#from-a-program-name-to-a-permission-request).
The two stat controls use the same directory without the startup
module. These tests use no guest, disk image or program file.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_ext4_queue_file.py -f -v \
  Ext4QueuePath.test_program_search
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_ext4_queue_file.py -f -v \
  Ext4QueuePath.test_follow_stat Ext4QueuePath.test_absolute_stat
```

### Check a private read on the queue

Review `program_records`, `test_program_read` and `test_program_search`
in [the queue caller](test_ext4_queue_file.py), the [fixed startup
copy](test_program_input.py) and the [sector receipts](test_virtio_message.py).
The read adds the six input and format modules in `READ_MODULES`
to the ten [search modules](#check-a-program-name-on-the-queue).
The only file data is synthetic text. Compare the [ticket sequence
and exact accepted bytes](../../step-4-root-block.md#from-the-program-search-to-the-first-file-bytes).
The search control stops at the execution permission request.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_ext4_queue_file.py -f -v \
  Ext4QueuePath.test_program_read Ext4QueuePath.test_program_search
```

### Check a mounted root record after the queue load

Review the [mount caller](test_ext4_queue_file.py), [root schedule](test_ext4_root_load.py)
and [independent layout](test_mounted_stat.py). All inputs are fixed
values. Compare [the four mount selections and the record for the
trailing slash](../../step-4-root-block.md#from-a-mount-name-to-a-stat-record).
The directory and file controls use the same inode decoder.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_ext4_queue_file.py -f -v \
  Ext4QueuePath.test_mount_stat Ext4QueuePath.test_directory_stat Ext4QueuePath.test_stat
```

### Check a sparse seek before a read

Review the two callers in [the queue comparison](test_ext4_queue_file.py)
and the [same twelve modules](#check-descriptor-installation-after-the-queue-lookup).
Check the invented record for inode 13 and the two independent copy
receipts. The sparse example supplies an explicit cache confirmation
and uses ordinary byte lists. Neither application opens a disk.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_ext4_queue_file.py -f -v \
  Ext4QueuePath.test_sparse_seek Ext4QueuePath.test_read
```

Compare the [two read windows](../../step-4-root-block.md#following-sparse-seeks-on-one-queue).
The sparse example should return 1 for the hole and 2048 for data.
The ordinary read should start at zero. Both reach the same sector
pair, 2108 and 2109. No data should arrive after only the first one.

### Check a relative link on one queue

Review the [two synthetic applications](test_ext4_queue_file.py),
the [directory](test_ext4_follow.py) and [inline link](test_ext4_link.py)
with the twelve hosted modules used above. Follow [the submission
sequence](../../step-4-root-block.md#following-a-relative-link-on-one-queue)
from the mount at `/bin` through the two searches. The inputs are
byte lists. Keep actual paths, disks and applications out of the
comparison. Check the stale grant, remaining link allowance and
descriptor in the first case. In the second, check both intermediate
file reports, the selected version, five bytes and EOF.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_ext4_queue_file.py -f -v \
  Ext4QueuePath.test_link_open Ext4QueuePath.test_link_read
```

### Check range selection on a sector

Review [`SectorSelection.test_ranges`](test_ext4_queue_file.py) and the
[hosted comparison](published_directory.py). This case needs no kernel
modules. It builds two runs of the integers 0 through 255 and appends
a zero status. Compare the selected entries in order against the Python
byte slices, including the 63, 64 and 65 entry prefixes and two runs
of values 3 through 66 separated by skipped entries. Check the original
reply, disjoint, empty and inverted ranges, both endpoint conventions
and values outside a machine word. See the [allocation counts](../../step-4-root-block.md#selecting-bytes-from-a-sector).

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_ext4_queue_file.py -f -v \
  SectorSelection.test_ranges
```

### Compare the child read inputs

For a source change, first check whether the two measured callers and
their twelve modules still have the recorded input digests. Review
[the input comparison](ext4_queue_inputs.py) and the two methods it
uses in [the fixture](test_ext4_queue_file.py). Both must reach
`compare_text` using only fixed bytes and arithmetic. The comparison
checks the module paths before reading them, builds the caller text
in memory and hashes it with the ordered module identities and digests.
It refuses workspace creation and tool execution through the harness.

```sh
rtk proxy python3 -B linux-kernel/tools/device-tree/ext4_queue_inputs.py
```

Compare the two lines to the [inputs after adding ticket confirmation](../../step-4-root-block.md#confirming-the-assigned-ticket-range).
The [span sizing comparison](../../step-4-root-block.md#sizing-grants-for-all-stored-spans)
used an earlier storage module.
The [two-window comparison](../../step-4-root-block.md#sharing-one-ticket-interval-between-two-windows)
predates the split span calculation.
The [ticket count](../../step-4-root-block.md#counting-tickets-against-the-retained-file)
used an earlier storage module.
The [paired renewal](../../step-4-root-block.md#renewing-both-grants-together)
record predates the ticket calculation.
The [shared cursor](../../step-4-root-block.md#sharing-a-cursor-between-file-interfaces)
used an earlier ext4 module.
The [idle file](../../step-4-root-block.md#retaining-only-idle-files-between-reads)
and [active transfer](../../step-4-root-block.md#holding-only-the-active-transfer)
records identify earlier ext4 revisions.
The [first window comparison](../../step-4-root-block.md#comparing-the-seven-window-source-and-expected-output)
used an earlier ext4 module.
The [private reader selection](../../step-4-root-block.md#retrying-a-child-read-after-a-failed-copy)
predates that ext4 change.
The earlier [publication](../../step-4-root-block.md#joining-whole-hosted-unions)
and [retry](../../step-4-root-block.md#initializing-inactive-union-fields)
measurements used a different version of the file owner. A missing
line or mismatch leaves that identity unconfirmed.
Stop here for a source question. Agreement covers neither the expected
answers nor any compiler output or application result.

### Measure the grouped map LLVM text

Use the [grouped file map](../../step-4-root-block.md#sharing-a-completed-group-scan)
caller from `Ext4Groups.test_open_map`. Review its fixed input and
the five modules for CRC32C, ext4, directories, extents and external
trees. The [mock checks](test_ext4_measurement.py) compare the
caller and ordered modules with the ordinary test before measurement.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_ext4_measurement.py -f -v GroupMapInputChecks MeasurementChecks
```

After the checks pass, the [reader](measure_ext4_queue.py) requests
only hosted `-O0` LLVM text. It runs assembly and verification with
`llvm-as` and `opt`, checks the manifest and prints counts. No
application runs. For behavior use the original grouped file cases.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/measure_ext4_queue.py --group-map
```

### Measure the granted file LLVM text

Review [the Q35 caller](test_q35_mount_renewal.py) and the 15
modules in [index_access_case](measure_ext4_queue.py). Check
that the measurement uses the ordinary caller and modules,
stops on missing startup inputs and withholds counts on a
manifest mismatch. Run the measurement only after these pass.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_ext4_measurement.py -f -v IndexAccessInputChecks MeasurementChecks.test_completed_child MeasurementChecks.test_definition_bytes MeasurementChecks.test_mismatch_withholds_all_counts
```

Use the [hosted tools](#build-the-tools-for-paired-ext4-reads).
The measurement verifies unoptimized LLVM text without executing
the caller. It reports the ten largest private definitions with
debug references by byte count, including the header and closing
line. A missing name appears as `?`. Compare with the same caller
and compiler and record any changed modules.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/measure_ext4_queue.py --index-access
```

### Measure the mounted read LLVM text

Use the [short file grant](test_ext4_mounted_read.py) in
`Ext4MountedWindow.test_short_tail`. This synthetic caller reads
across a hole with only one ticket left. Review its source and
the same five modules as the grouped map. The checks compare
the caller and its ordered modules with the ordinary test.
They also check that selecting the VFS inputs stops the measurement.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_ext4_measurement.py -f -v MountedWindowInputChecks MeasurementChecks.test_mismatch_withholds_all_counts
```

After these checks pass, use the [hosted tools](#build-the-tools-for-paired-ext4-reads)
to measure verified `-O0` LLVM text. For [compiler changes](../../step-4-root-block.md#copying-nested-fields-in-the-mounted-reader)
require matching input digests. For changes to the reader, keep the
compiler and caller fixed, identify the changed modules and report
both input digests. This command never executes the caller.
The ordinary test checks behavior separately.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/measure_ext4_queue.py --mounted-window
```

### Measure the child read LLVM text

To compare [hosted compiler output sizes](../../step-4-root-block.md#keeping-only-the-field-reads-a-hosted-caller-uses),
review the twelve inputs and source builder above. The
[measurement](measure_ext4_queue.py) replaces the comparison with hosted
`-O0` LLVM emission. It checks the input list before staging. The
[compiler](../../../src/topal-compiler/src/toolchain.rs) assembles the
module with `llvm-as` and verifies it with `opt` before publishing the
original text. The measurement checks the entire file against the
manifest. With no arguments the measurement ends at the byte offer.
Use `--publication` to include the copy outcomes and EOF or `--retry`
for the 23-submission read. Compare the input digest across builds
of the same case before comparing LLVM bytes, private definitions or
counts of joins, field insertions and extractions. To compare the
generated functions across workspaces, use the second digest. It
covers every `define internal fastcc` function and `topal.main` in
file order, including their opening lines and closing braces with
newlines. It excludes the separate debug metadata with temporary
directory names. The `Main` line
counts only the definition of `topal.main` through its closing brace.
The integer counts cover private `.topal.int.` definitions in the
module. Distinct definitions compare the complete right-hand side,
including the sign, limb count, limb values and alignment.
The source location count covers non-distinct `DILocation` definitions
in the module, including the final newline of each line in the byte count.

On Linux the standalone measurement also reads
`getrusage(RUSAGE_CHILDREN).ru_maxrss` before and after the one compiler
invocation, following the [resource test runner](../../../scripts/test_resource_usage.py).
It prints the second reading in KiB only if the first was zero, the
second was positive and all comparisons succeeded. It cannot attribute
the peak to a particular tool or give the simultaneous memory use of
the runner and its children. The [mock checks](test_ext4_measurement.py)
cover a clean counter, prior usage and a changed file with unchanged
function text. They start no tools.

```sh
rtk proxy python3 -B linux-kernel/tools/device-tree/test_ext4_measurement.py -f -v \
  MeasurementChecks.test_completed_child MeasurementChecks.test_prior_usage_is_not_a_measurement \
  MeasurementChecks.test_mismatch_withholds_all_counts
```

For the actual text measurement, select one reviewed input.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/measure_ext4_queue.py
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/measure_ext4_queue.py --publication
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/measure_ext4_queue.py --retry
```

Keep the counts only if the command succeeds. This path skips both
interpreters, executable generation and application execution. Run the
separate read comparison above to verify actual results.

## Check a short symbolic link

Start with the [inode examples](test_ext4_link.py). In `test_limits`
the longest accepted target occupies bytes 40 through 98. Byte 99
must be zero. In `test_storage` check the matching inode summaries
before comparing the rejected records with the one that supplies
text. The [path examples](test_ext4_search.py) above show why the
inode number alone cannot determine the selected name.

For a comparison between tools, review the [hosted module setup](#check-the-published-directory-modules).
The link tests supply invented inode slots, checksums and directory
blocks to the same four modules as the exact search. Both interpreter
modes and the two compiler profiles use byte lists throughout.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_ext4_link.py -f -v \
  Ext4Link.test_limits Ext4Link.test_text Ext4Link.test_kind Ext4Link.test_storage Ext4Link.test_flags
```

For the [reply examples](test_ext4_readlink.py) compare the full link
text with the answer to the caller. The storage reader keeps all eleven
bytes of `../lib/tool` even with capacity three. The two transfer cases
also use the VFS namespace and x86-64 argument modules. Their request
names `/disk/bin/shell` with capacity six. Expect the delegated suffix
`bin/shell`, the delivered bytes `../lib` and count six. Changing
the receipt to `../bin` must withhold the count. No path is followed.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_ext4_readlink.py -f -v \
  Ext4LinkReply.test_text Ext4LinkReply.test_binding Ext4LinkReply.test_version Ext4LinkReply.test_malformed
```

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_ext4_readlink.py -f -v \
  Ext4LinkTransfer.test_copy Ext4LinkTransfer.test_delivery
```

## Check a delegated ext4 open

Trace the [regular open](test_ext4_open.py) on paper first. The
namespace selects mount 7 and passes the bytes of `shell` to it.
The [directory](test_ext4_lookup.py) also maps `alt` to inode 13.
Changing the request and its grant to `alt` while keeping the
selection of `shell` must withhold the backing. Check the original
slot separately. Description 1 may install at descriptor 0. A
different proposal cannot supply its receipt.

For [the retained file](../../step-4-root-block.md#retaining-the-opened-file-for-a-read),
keep the inode fixed and change only the description. Each matching
pair selects the bitmap. Neither crossed pair can start a read. Also
check the inode ticket, grant capacity and end of the requested range.

For [two sparse opens](../../step-4-root-block.md#opening-the-same-sparse-inode-twice),
keep both descriptions live. Verify the two confirmations, cross the
requests and check that neither produces bytes. With the second
matching open, expect two zero bytes from the hole followed by three
from the unwritten extent. Neither step needs a block request.

For [link traversal](test_ext4_follow.py), take `/bin` as the mount
point in `test_open`. The two names are `sh` and `busybox`. After
the first expansion look for a fresh bitmap request at byte 3072,
then a directory read at byte 25600 and inode 11 at byte 10752.
The final open requires a new decision even though the same slot
is pending. In `test_child` the starting directory is below the
mount. Expect block 27 again and a miss for the replacement name.

For the [first read through the link](../../step-4-root-block.md#reading-the-target-of-a-relative-link),
check the confirmed slot and inode 11 in the VFS request. Neither
the redirect nor the reused link grant can start the file loader.
Tickets 17 and 20 already served the two inode records. The next
two requests should use 21 for the bitmap and 22 for block 30.
Expect only the five text bytes `hello` from the nine-byte prefix.
Keep that same proposal for the cancelled loader and the matching
control. Cancellation after receipt of the block must withhold
the entire VFS transfer. On the successful branch check the
[surviving alias](../../step-4-root-block.md#reading-through-the-surviving-alias)
after closing the original slot. Only the live serial can start the
positional read of `ell` with tickets 23 and 24. Check sequential EOF
and removal of the final slot. The target decisions here are fixed
records for a table with no inherited streams.

The [hosted comparison](#check-the-published-directory-modules)
uses synthetic records throughout. Review the four lookup modules
and the selected method first. The slot cases also stage the x86-64
descriptor and flag adapters, descriptor table, immutable file
and namespace. They do not open the fixture paths on the host.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_ext4_open.py -f -v \
  Ext4Open.test_decision Ext4Open.test_binding Ext4Open.test_open_load \
  Ext4Slot.test_sparse_reopen Ext4Slot.test_delivery
```

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_ext4_follow.py -f -v \
  Ext4LinkedSlot.test_open Ext4LinkedSlot.test_read \
  Ext4Follow.test_self Ext4Follow.test_errors Ext4Follow.test_unsupported Ext4Follow.test_child
```

## Check successive components of an open

Start with [the pathname examples](test_ext4_path.py). For the
selected path `usr/bin` and request `usr///bin//sh/`, the remaining
bytes must be `//sh/`. A comparison with `usr/bi` must produce no
answer. The short comparison uses just the directory and checksum
modules in the [hosted setup](#check-the-published-directory-modules).

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_ext4_path.py -f -v \
  Ext4Path.test_components Ext4Path.test_refusals Ext4Path.test_next
```

The directory cases add the ext4 reader and extent decoder.
Check the root allocation, inode slot at byte 8448 and expected
metadata before looking at a grant. For `bin//shell`, compare
the selection of inode 11 in the root with the selection of inode
13 in the child. Use the same proposal and separate search grants.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_ext4_path.py -f -v \
  Ext4DirectoryPath.test_root Ext4DirectoryPath.test_descend Ext4DirectoryPath.test_directory_grant
```

The [open cases](test_ext4_path_open.py) retain the original flags
through directory and link decisions. Check that the intermediate
link keeps the two separators before `sh` and the final follow
choice. Changing the link text to `bin//sh` and removing the rest
of the input should also select `bin` first. The slot case adds
the five [VFS and target modules](#check-a-delegated-ext4-open).
All paths, inodes, grants and responses are constructed values.
No directory named by the caller is accessed on the host.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_ext4_path_open.py -f -v \
  Ext4PathSlot.test_open Ext4PathLink.test_intermediate Ext4PathLink.test_multiple \
  Ext4PathLink.test_slash Ext4PathLink.test_file_prefix
```

## Check a missing open component

The [comparisons](test_ext4_miss.py) use the same
[hosted setup](#check-the-published-directory-modules) and invented
records as [successive searches](#check-successive-components-of-an-open).
For `absent/../shell`, compare the unfinished first block and a
failed second receipt with a complete two-block search. Only the
last observation can establish that the first component is missing.
A separate lookup for the same name cannot answer the open.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_ext4_miss.py -f -v \
  Ext4Miss.test_complete Ext4Miss.test_independent Ext4Miss.test_child Ext4Miss.test_redirect
```

In the child case the miss belongs to `bin//absent`. After the
intermediate link in `shell//sh`, expect `absent//sh` and zero
remaining expansions. Compare a different spelling, changed flag
and unrelated proposal against the original request. The final
case adds the descriptor arguments, table, namespace and open flags.
Use the adapter's error value and check both the return number and
the next proposal. An acquisition in the report must withhold the
number even if it matches the provisional description.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_ext4_miss.py -f -v \
  Ext4Miss.test_binding Ext4MissingSlot.test_delivery
```

## Open an ext4 directory

Use the [hosted module setup](#check-the-published-directory-modules)
with the [directory cases](test_ext4_open_directory.py). The mount
itself has no suffix. For a selected `usr/bin`, both `usr//bin/`
and `usr/bin///` reach that directory under their own grants.
Changing the spelling after the grant or leaving a further component
must withhold the proposal.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_ext4_open_directory.py -f -v \
  DirectoryEndpoint.test_mount DirectoryEndpoint.test_grant DirectoryEndpoint.test_member
```

Check the read decision separately from the earlier search. The
one-block cases explicitly select the linear layout, except for
the hash-order comparison. That comparison must permit an exact
search and refuse unsupported iteration. The child case compares
four refused inputs and one valid control in a single fold.
The next bitmap read requires a different ticket from the child inode.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_ext4_open_directory.py -f -v \
  DirectoryRead.test_mount DirectoryRead.test_hash_order DirectoryRead.test_child_grants \
  DirectoryRead.test_child_plan DirectoryRead.test_private
```

An independent listing can support a lookup even if the directory
open's own bitmap read failed. It cannot supply the rows for that
open. Compare the retained request and proposal again at EOF.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_ext4_open_directory.py -f -v \
  DirectorySelection.test_request DirectorySelection.test_independent DirectorySelection.test_child
```

### Check metadata through an open directory

The [descriptor comparisons](test_ext4_directory_slot.py) add the
namespace, table, directory cursor, mount confirmation, open flags,
descriptor arguments and both x86-64 record encoders. Review the
[layout](test_mounted_stat.py) and [hosted comparison](#check-the-published-directory-modules).
The inherited streams and executable
occupy slots 0 through 3. Expect the next open to return 4. For
`/disk/bin//`, compare the first two records with 48 expected
bytes and the last record with 32 bytes. After both receipts,
expect zero bytes at EOF. All mounts, file records
and delivery replies are fixed data. These tests run no guest
workload and make no filesystem requests for the sample paths.

Compare the [two stat calls](../../step-4-root-block.md#metadata-through-a-directory-descriptor)
on the mount and child. Check the full record, failed copies,
incompatible types, missing slot, changed descriptor and relative
name. Check the [regular file controls](#check-empty-names-on-a-mounted-file)
when the common descriptor checks change.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_ext4_directory_slot.py -f -v \
  DirectorySlot.test_mount DirectorySlot.test_child
```

## Resume an open after an absolute link

Use the [hosted module setup](#check-the-published-directory-modules).
The [namespace cases](test_open_restart.py) use invented paths, two
mounts and a directory link. Following `alias` in `/disk/alias//ld`
first gives `jump//ld` on the same mount. Expanding `jump` to
`/usr/bin` leaves `bin//ld` on the other mount with no expansions
left. A reply for the first step must fail at the second step.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_open_restart.py -f -v
```

The [ext4 cases](test_ext4_restart.py) supply synthetic directory
blocks and inode records. Compare the original request, link text
and untouched suffix separately. A link to an absolute path
cannot produce a local search or an open description. Check that
the [relative case](test_ext4_follow.py) keeps the parent prefix.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_ext4_restart.py -f -v Ext4Restart
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_ext4_follow.py -f -v Ext4Follow.test_child
```

For the second delegation, check the destination grant and the
read tickets from both roots. In the combined comparison, follow
`/disk/shell//sh` with final following disabled. The target
`/disk/bin` restarts the search for `bin` on the same mount.
The [reader](../../kernel/filesystems/ext4.t) must reject the old
link inode ticket and select inode 11 for the next component.
The sample paths never refer to host files.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_ext4_restart.py -f -v Ext4RestartRoot Ext4NamespaceRestart
```

## Check a regular file read

Start with [the selected inode](#check-a-root-member) and
[the file comparisons](test_ext4_file.py). All payloads, block
numbers and replies are synthetic. For the five-byte file in
`test_partial`, a request for ten bytes at position 1 may return
only `bcde`. The bytes spelling `AFTER` are outside the file.
The [selection and receipt rules](../../design/root-block.md#tk-ext4-file-001)
let you check this answer without reading an image or starting a VM.

To compare Topal execution, review the [hosted module setup](#check-the-published-directory-modules).
The tests add invented data to the same checksum and filesystem
modules as the root lookup. The file name stays a list of bytes.
The host runs the comparison in a fresh temporary workspace.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_ext4_file.py -f -v \
  Ext4File.test_partial Ext4File.test_receipt Ext4File.test_free \
  Ext4File.test_directory Ext4File.test_metadata Ext4File.test_sparse \
  Ext4File.test_sparse_eof Ext4File.test_follow Ext4File.test_completion \
  Ext4File.test_mismatch Ext4File.test_tickets Ext4File.test_second_block \
  Ext4File.test_pending Ext4File.test_late
```

Compare [the byte intervals](../../step-4-root-block.md#reading-a-regular-file).
A hole followed by an unwritten extent supplies two pieces of zeros.
A hole followed by a free block in an initialized extent supplies the
first piece and then fails. Neither a pending read nor a failure
supplies an EOF response.

## Check delivery from a regular root member

Start with [the owner](../../design/immutable-file-description.md#tk-vfs-range-read-001)
and [the provider](../../design/root-block.md#tk-ext4-range-001).
Work out the offset and length before running a comparison. For
example, a five-byte file read from position zero with a four-byte
limit should offer four bytes. After accepting two bytes, the owner
still needs two at offset 2. At this point no bytes can be offered
to the application. The original alias should still be at zero.

The [owner examples](test_range_file.py) use invented views and
byte lists. The [combined cases](test_ext4_vfs.py) add the published
VFS module to the same synthetic directory and inode lookup as
[the file reader](#check-a-regular-file-read). The grant and copy
receipt are fixed inputs. Review the [hosted module setup](#check-the-published-directory-modules)
before running either comparison.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_range_file.py -f -v \
  RangeFile.test_aliases RangeFile.test_grant RangeFile.test_metadata \
  RangeFile.test_delivery RangeFile.test_position RangeFile.test_quantum \
  RangeFile.test_receipt RangeFile.test_storage RangeFile.test_admission
```

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_ext4_vfs.py -f -v \
  Ext4Vfs.test_delivery Ext4Vfs.test_sparse Ext4Vfs.test_stale
```

In the combined cases the limit is 256. Expect exactly `abcde`,
five zeros across a block boundary, and a refusal on a stale
generation. The last case must leave the next request at zero.
No case opens a real file for the guest or checks live permissions.

## Check the ext4 file loader

Review the [file window](../../design/root-block.md#tk-ext4-file-load-001)
and [fixed inputs](test_ext4_file_load.py). Each comparison stages
only CRC32C, ext4, directory and extent arithmetic in a fresh
[hosted application](#check-the-published-directory-modules). The
fixtures use invented inode slots, 1 KiB blocks and byte receipts.
No storage device or mount is involved.

Check that a waiting report preserves the selection. A replay, a
failed transfer, insufficient space or a free allocation bit must
withhold the file bytes. In the [two-block case](../../step-4-root-block.md#scheduling-a-file-window),
expect a fresh bitmap request only after the owner accepts the first
three bytes. For the sparse case expect five zero-valued bytes across
two pieces without a storage request.

For the [last ticket case](../../step-4-root-block.md#sharing-a-cursor-between-file-interfaces),
compare the direct reader and loader with the same five-byte request
at offset 1022. Both should select the bitmap and block 30, offer
`ab` and then offer three zeros at 1024 without another request.
The loader's ticket interval ends before 20. Withhold the first
receipt and check that the loader cannot offer the hole.

For [collection](../../step-4-root-block.md#confirming-a-piece-on-the-same-open),
compare a direct inode read with a read through a granted open.
Both offer the same two bytes from a hole. Only the matching open
can confirm them, and only if a ticket remains for the next bitmap.
Try the shorter direct receipt against both loads. Expect a bitmap
selection for the direct read and no continuation for the open file.
Check the reply after a cancelled read, an out-of-order report and
a failed transfer as well as a matching continuation.

For [successive reads](../../step-4-root-block.md#starting-the-next-read-on-the-same-open),
expect `ab` and `cde` from the same five-byte file. Check for four
distinct tickets even though both reads select the same bitmap and
data block. Retrying the first offset must also start with ticket 20.
The [sparse case](test_ext4_open.py) can offer zeros with no tickets
left. Its second open has a different identity despite the same bytes.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_ext4_file_load.py -f -v \
  Ext4FileLoad.test_delivery Ext4FileLoad.test_two_blocks Ext4FileLoad.test_sparse \
  Ext4FileLoad.test_hole_after_last_ticket \
  Ext4FileLoad.test_acceptance Ext4FileLoad.test_admission Ext4FileLoad.test_reports \
  Ext4FileLoad.test_unallocated Ext4FileLoad.test_collection Ext4FileLoad.test_series
```

## Check storage for a later descriptor read

The [file grant cases](test_ext4_file_grant.py) retain a verified
file map on an invented volume. Check the [ticket count](../../step-4-root-block.md#counting-tickets-for-the-next-descriptor-read)
across initialized data, unwritten runs and holes. Change the
description, file generation, partition observation and byte capacity
independently.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_ext4_file_grant.py -f -v \
  Ext4FileGrant.test_budget Ext4FileGrant.test_source Ext4FileGrant.test_sparse
```

The [renewal cases](../../step-4-root-block.md#renewing-an-open-files-tickets)
also select the block ticket driver. Check the first bitmap request,
the final map and the successor supply. Change each receipt field
and try an interval containing an earlier lookup ticket.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_ext4_file_grant.py -f -v \
  Ext4FileGrant.test_reservation Ext4FileGrant.test_refusal
```

## Check several open file descriptions

The [collection comparisons](test_range_files.py) use the
[x86-64 argument adapter](../../kernel/arch/x86_64/vfs/descriptor-arguments.t),
[descriptor table](../../kernel/vfs/descriptors.t) and
[file owner](../../kernel/vfs/immutable-file.t) with synthetic values.
Compare two [opens of the same view](../../step-4-source-descriptors.md#keeping-several-range-descriptions).
Only matching first references can add new descriptions.
Exercise duplicate, close and replacement with the same collection.
Check the source and finality of each release before publication.
Compare read positions on both aliases and the independent open.
Check stale results after a close and after adding and dropping an alias.
For the [copy offer](../../step-4-source-descriptors.md#checking-the-issuing-description-before-a-copy),
compare the issuing slot with its alias and a separate open of the
same inode. Check both offset choices at zero and the full count.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_range_files.py -f -v \
  RangeFiles.test_install RangeFiles.test_refused RangeFiles.test_copy_close \
  RangeFiles.test_replacement RangeFiles.test_edit_refusal \
  RangeFiles.test_before_copy RangeFiles.test_read_alias RangeFiles.test_read_stale RangeFiles.test_read_refusal
```

## Check the x86-64 range read binding

The [binding comparisons](test_range_read.py) use four explicit VFS
modules in an empty library root. The [x86-64 adapter](../../kernel/arch/x86_64/vfs/range-read.t)
selects a live reference from the table and file collection. Check
where each read would copy its bytes, then compare the receipt and
next shared offset. All addresses are ordinary integers. Check slot
loss and owner loss separately, including what the alias retains.
For the [retained destination](../../step-4-source-descriptors.md#keeping-the-original-destination-through-storage)
case compare two calls with identical storage windows. Check both
piece reports, the absence of an intermediate offer and rejection
of each crossed receipt.
For [provider delivery](../../step-4-source-descriptors.md#checking-the-final-provider-reply-before-copy-and-return)
vary the final reply independently of the copy receipt. Compare the
last piece with a reply for the whole transfer, then withdraw the
reply after the offer and check the position through the alias.
These cases supply synthetic observations without a mounted volume.
For [delivery progress](../../step-4-source-descriptors.md#carrying-a-delivery-across-confirmed-pieces)
compare the waiting and ready flags after each piece. Check a false
end at the prefix, an attempted restart and an extra piece.
Compare the [original window](../../step-4-source-descriptors.md#checking-the-original-provider-window)
after each confirmation. Only the initial state can start a cursor.
Vary the description, file generation, offset and amount separately.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_range_read.py -f -v \
  RangeRead.test_request RangeRead.test_positions RangeRead.test_retained_destination RangeRead.test_receipts \
  RangeRead.test_slot RangeRead.test_without_copy RangeRead.test_provider_delivery RangeRead.test_delivery_progress
```

## Check how the startup binding obtains the final reply

The [binding test](test_mounted_delivery.py) checks the
[startup adapter](../../kernel/arch/x86_64/startup/mounted-read.t)
with a test double that answers only for one assignment. Compare
the [offer and alias position](../../step-4-source-descriptors.md#taking-each-reply-from-the-mounted-collection)
when the mount changes or the volume disappears. The test compares
six ext4 declarations as text. All three cases stage the double,
startup adapter, [collector](../../kernel/filesystems/ext4-vfs.t)
and four VFS modules above. Compare the two
reports and withhold the last confirmation independently of its bytes.
Keep the collection and current observation fixed when varying the
[issuing assignment](../../step-4-source-descriptors.md#keeping-a-delivery-on-its-issuing-assignment).
Check [reader startup](../../step-4-source-descriptors.md#starting-a-reader-on-the-saved-window)
with a second open of the same view and a positional request
one byte later. Neither can use the original delivery source.
In the [scheduler case](../../step-4-source-descriptors.md#scheduling-a-pending-read-and-its-storage-request-together)
the first byte schedules ticket 7. An early report leaves the
offer alone. A wait retains the request. Check the alias position
after a successful two-byte copy and the refusal on a stale ticket.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_mounted_delivery.py -f -v \
  MountedDelivery.test_schedule MountedDelivery.test_binding MountedDelivery.test_exchange
```

The separate [missing-root check](test_root_delivery.py) selects
the actual ext4 module, directory, extents, extent tree and checksum
dependencies. It supplies no volume, path, file grant or block data.
Check the [refused delivery](../../step-4-source-descriptors.md#collecting-a-mounted-delivery-with-its-caller)
and the position through the alias. This case does not exercise a
successful mount.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_root_delivery.py -f -v RootDelivery.test_absent
```

The [positional test](test_root_positional.py) supplies synthetic
directory, allocation and data records to the same ext4 modules.
Check that a request for eight bytes at offset four of a five-byte
file offers [one byte at EOF](../../step-4-source-descriptors.md#clipping-a-mounted-positional-read-at-eof).
After a simulated copy receipt, the next sequential read must
start at zero. Check the [storage transitions](../../step-4-source-descriptors.md#keeping-the-mounted-reader-across-storage-waits)
too. A wait keeps the bitmap request. Duplicate data must leave
the offer and confirmation intact only on the issuing mount.

Leave `PositionalDelivery.test_clipped` paused. The extended
comparison passed both interpreters before the wrapper reported
signal 15. Neither compiled result is confirmed for that version.

## Check one scheduled volume handoff

The [handoff comparison](test_volume_delivery.py) runs the
[Topal application](../block/x86_64/q35-delivery.t) unchanged in
directory, file and hosted compiler modes. It checks the six shared
public functions of the [file fixture](../tests/x86_64/volume/filesystems/ext4.t)
against the declarations in ext4 before staging it. The
[board](../../kernel/arch/x86_64/board/q35-storage.t),
[x86-64 adapter](../../kernel/arch/x86_64/startup/volume-read.t),
[block selection](../../kernel/drivers/block-read.t) and
[transport reader](../../kernel/transport/virtio-block.t) use
ordinary Topal values. No device, guest or image is involved.
Read the output as three groups. First check the installation, ticket
interval and request capacity. Then check the
[retained request and port](../../step-4-source-descriptors.md#completing-a-scheduled-read-on-the-current-volume)
when the assignment disappears and when the reader is cancelled.
For [successful delivery](../../step-4-source-descriptors.md#publishing-a-scheduled-read-through-the-volume-adapter)
follow byte `b` through the final receipt. Only the matching
copy of `ab` at 4096 can advance the shared position to 2.
The [reader comparison](test_read_session.py) folds nine collection
receipts in Topal, in the same order as the provider requests them.

For this comparison build both host tools with the optimized
development profile below. The unoptimized host compiler exceeded
the 60-second limit on the combined program. The profile only affects
the host tools. Keep both target optimization levels and the existing
per-command deadline. Stop on any failure.

```sh
rtk scripts/run_bounded.py --memory-limit 1455M -- env RUST_MIN_STACK=16777216 \
  CARGO_PROFILE_DEV_OPT_LEVEL=1 CARGO_PROFILE_DEV_DEBUG=0 \
  CARGO_PROFILE_DEV_CODEGEN_UNITS=1024 CARGO_INCREMENTAL=0 \
  cargo build --offline --locked -j1 -p topal-interpreter -p topal-compiler --bin topal --bin topalc &&
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_volume_delivery.py -f -v VolumeDelivery.test_handoff_and_delivery
```

## Check a root member through a descriptor

Follow [the descriptor comparison](test_range_descriptor.py) from a
four-slot inherited table. The first free slot is 4. A duplicate in
slot 5 shares its description. Both see five bytes and two links.
Reusing 4 after a close must leave 5 intact. Compare the [request
and report](../../design/immutable-file-description.md#tk-vfs-range-descriptor-001)
before looking at the value returned to the caller.

For [open confirmation](../../step-4-source-descriptors.md#confirming-a-new-file-description),
compare the entire table for slot 4 with the proposal. Both alternate
tables still name description 5 and serial 1. Check that neither
confirms the open. Only the matching acquisition should leave the
new file available for I/O.

For the [initial provider request](../../step-4-source-descriptors.md#starting-a-read-on-the-right-open-description),
compare the alias on description 5 with the reopened slot on
description 6. The same file view can belong to both. After a partial
delivery only the collection report can advance the existing loader.

For [provider confirmation](../../step-4-source-descriptors.md#waiting-for-the-storage-provider),
compare the last three bytes of the sequential read with a separate
positional read of those same bytes. Crossing their replies must
withhold the transfer and preserve the original position. Check a
wrong continuation at the first piece and an extra one at the end.

The [combined case](test_ext4_vfs.py) supplies the regular file from
the synthetic root lookup above. The only extra published modules
are the descriptor table and x86-64 argument adapter. All register
values are integers, including the candidate in the range checks.
The host runs no file or memory operation on those numbers. Review
the [hosted module setup](#check-the-published-directory-modules)
before comparing interpreter and compiler results.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_range_descriptor.py -f -v \
  RangeDescriptor.test_refused RangeDescriptor.test_slots RangeDescriptor.test_reuse \
  RangeDescriptor.test_request RangeDescriptor.test_no_data RangeDescriptor.test_incomplete \
  RangeDescriptor.test_installed_reference RangeDescriptor.test_installed_owner \
  RangeDescriptor.test_provider_identity RangeDescriptor.test_provider_start \
  RangeDescriptor.test_provider_advance RangeDescriptor.test_provider_refusal \
  RangeDescriptor.test_collection RangeDescriptor.test_collection_failure \
  RangeDescriptor.test_publication RangeDescriptor.test_decision RangeDescriptor.test_report \
  RangeDescriptor.test_errors RangeDescriptor.test_failed_receipt
```

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_ext4_vfs.py -f -v \
  Ext4Vfs.test_descriptor
```

In the [storage receipt cases](../../step-4-source-descriptors.md#confirming-a-piece-for-the-storage-provider),
expect a receipt for `ab` and a request for the remaining three bytes.
The last piece has a receipt without another request. A failed
assembly has neither, including after a later matching suffix.

In the combined case look for description 5, serial 1, bytes `ab`,
a return of 2 and a second two-byte request at offset 2. In the
separate publication checks, an altered report must withhold the
result and leave the next sequential request at zero.

## Check seeks on a root member

Review the [three cases](test_range_descriptor.py) and the [hosted
module setup](#check-the-published-directory-modules). The callers
use only the x86-64 argument adapter, descriptor table and immutable
file owner. Their register values and file bytes are invented.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_range_descriptor.py -f -v \
  RangeDescriptor.test_seek_alias RangeDescriptor.test_seek_limits RangeDescriptor.test_seek_reference
```

Compare the [positions and next windows](../../step-4-source-descriptors.md#seeking-in-a-file-supplied-on-demand).
Check for position 1 after the confirmed read and backward move.
Compare overflow at the signed maximum with an empty read at 7.
Slot 5 must still report position 2 after rejection of the closed
reference. The [dense controls](#check-descriptor-seeks) also cover
the result conversion shared by both owners.

## Check file attributes through an alias

Review the [five comparisons](test_range_descriptor.py) with their
fixed table and synthetic owner replies. Confirm the [shared
position and surviving alias](../../step-4-source-descriptors.md#observing-regular-file-attributes-through-an-alias).
The mount and inode must each match the retained description.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_range_descriptor.py -f -v \
  RangeDescriptor.test_stat_alias RangeDescriptor.test_stat_owner RangeDescriptor.test_stat_access \
  RangeDescriptor.test_slots RangeDescriptor.test_reuse
```

## Check stat error ordering

Review the [descriptor cases](test_range_descriptor.py) and the
[mounted record controls](test_mounted_stat.py). All destinations
are integer capacities. The expected records contain only invented
values. Compare [the outcomes](../../step-4-source-descriptors.md#checking-a-missing-slot-before-stat-delivery)
and the [full queue case](#check-a-stat-record-after-the-queue-lookup).

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_range_descriptor.py -f -v \
  RangeDescriptor.test_stat_dispatch RangeDescriptor.test_stat_conflict
```

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_mounted_stat.py -f -v \
  MountedStat.test_times MountedStat.test_invalid_fields MountedStat.test_delivery
```

## Check empty names on a mounted file

Review the [fixed table and prefixes](test_range_stat_at.py), the
[direct controls](test_range_descriptor.py) and the [flag and name
controls](test_stat_at.py). Check [the alias and error results](../../step-4-source-descriptors.md#observing-a-regular-file-with-an-empty-name)
before using the slot decision in a larger caller. The file,
namespace and destinations are synthetic.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_range_stat_at.py -f -v \
  RangeStatAt.test_empty RangeStatAt.test_relative RangeStatAt.test_unselected
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_range_descriptor.py -f -v \
  RangeDescriptor.test_stat_dispatch RangeDescriptor.test_stat_conflict
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_stat_at.py -f -v \
  StatAt.test_flags StatAt.test_priority StatAt.test_absent
```

## Check searches for data and holes

Review the [seven comparisons](test_range_descriptor.py) with the same
three modules as the [arithmetic checks](#check-seeks-on-a-root-member).
The expected [positions](../../step-4-source-descriptors.md#searching-for-data-and-holes)
are fixed independently of the search. Check adjacent intervals,
an empty map, invalid starts, an invalid tail and a receipt from
another alias. The caller never accesses a disk or a host descriptor.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_range_descriptor.py -f -v \
  RangeDescriptor.test_extent_alias RangeDescriptor.test_extent_miss \
  RangeDescriptor.test_extent_map RangeDescriptor.test_extent_publication RangeDescriptor.test_extent_bounds \
  RangeDescriptor.test_extent_empty RangeDescriptor.test_extent_large_gap
```

In the bounds comparison, a hole may start at the supplied offset
or at EOF. A data byte must lie strictly before EOF. A start at
EOF is invalid for either search. The [dense controls](#check-descriptor-seeks)
retain their stricter result checks.

The empty file has a valid position at 3 but no searchable byte.
Both searches must leave the position unchanged. The large gap uses
one interval at the upper signed offset limit. Check the first byte
of that interval and a start strictly inside it. Only the endpoints
and size are supplied. No allocation depends on the size of the gap.

## Check a procfs root

Read the [inventory](test_proc_directory.py), [open and listing cases](test_proc_open.py)
and [hosted module setup](#check-the-published-directory-modules).
The programs take fixed registration rows, process numbers, paths and
owner replies as ordinary values. They never enumerate host processes
or read a host procfs. The first comparison uses the [Linux binding](../../kernel/linux/boot-namespace.t)
alone. The second includes the selected [mount and file modules](#check-opens-through-the-procfs-link),
descriptor table, directory cursor, encoder and metadata adapter as
needed. The harness writes temporary sources and hosted executables
in the repository cache.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_proc_directory.py -f -v \
  ProcDirectory.test_positions ProcDirectory.test_no_groups ProcDirectory.test_boundary \
  ProcDirectory.test_publication ProcDirectory.test_inodes ProcDirectory.test_groups \
  ProcDirectory.test_names ProcDirectory.test_unsigned_order ProcDirectory.test_components \
  ProcDirectory.test_identity ProcDirectory.test_registered_count
```

Check the [cookie sequence](../../knowledge/common/procfs.md#lk-proc-root-001--enumerating-the-root)
before continuing. With no visible groups the last link carries the
end position. The 254th registered entry hands off at position 256.
The next entry would overlap `self`. A rejected inventory supplies
no listing.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_proc_open.py -f -v \
  ProcOpen.test_attachment ProcOpen.test_stat ProcOpen.test_select ProcOpen.test_refusals \
  ProcOpen.test_observations ProcOpen.test_directory ProcOpen.test_write ProcOpen.test_cwd \
  ProcOpen.test_pages ProcOpen.test_mount_path
```

Compare the link inode in the [directory and stat records](../../step-4-proc-directory.md).
In `test_cwd`, the namespace object for `/proc` is 7 and both dot
entries have inode 1. In `test_pages` the first 128 bytes end with
`device-tree`. A second receipt for those same bytes must leave the
cursor at index 5. Confirm the next five entries and then EOF.
These comparisons leave live mount and process visibility unverified.

## Check procfs root metadata

Read the [fixed owner reports and expected records](test_proc_stat.py)
and the [published module setup](#check-the-published-directory-modules).
The first two cases compare counts and owner decisions using only
the Linux module. The path case uses the synthetic mounted tree and
its [metadata encoder](../../kernel/arch/x86_64/vfs/stat.t). The last
case adds the same slot and cursor modules as the [directory open](#check-a-procfs-root).
The checks use temporary hosted builds in the repository cache.
All process counts and paths are values in the fixtures.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_proc_stat.py -f -v \
  ProcStat.test_counts ProcStat.test_claim ProcStat.test_paths ProcStat.test_descriptor
```

Check the [root link count](../../knowledge/common/procfs.md#lk-proc-root-002--root-attributes)
against both the registration list and the separate system count.
Expect 15 even though only three process entries appear in the listing.
The direct descriptor and empty name should select object 7, with the
next read resuming at entry 2. Live counts and native transfers remain open.

## Check calling task links

Read the [fixed inputs and expectations](test_proc_links.py) and the
[published module setup](#check-the-published-directory-modules).
All names are byte lists, all task IDs are invented and the owner
reports are values in the example. No process enumeration, host path
resolution or image loading is involved. The first four cases need
the namespace, the Linux binding and the argument decoder. The
identity and image cases use [retained process observations](../../kernel/policy/process-observations.t).
The harness writes temporary hosted builds in the repository cache.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_proc_links.py -f -v \
  ProcLinks.test_request ProcLinks.test_reply ProcLinks.test_file ProcLinks.test_exhaustion \
  ProcLinks.test_caller ProcLinks.test_claim ProcLinks.test_identity ProcLinks.test_budget \
  ProcLinks.test_executable ProcLinks.test_initial
```

Check the [calling task and executable cases](../../step-4-proc-directory.md#calling-task-links)
against the fixture. The child reads `42/task/42` for `thread-self`.
Reading `self/exe` with an allowance of zero reaches the traversal
limit. A complete authorized read of file 5 returns twelve bytes.
A second file directly below the root has a non-UTF-8 byte in its
name. Keep the final byte intact. These tests do not establish which
image a live process owns or replace the native startup fallback.

## Check the executable across replacement

Read the [fixed inputs](test_process_image.py), [descriptor copy cases](test_exec_descriptors.py),
[task fixtures](test_proc_links.py) and [hosted comparison](published_directory.py).
The first five cases use the descriptor owner. The copy decisions also
use the [vector and auxiliary modules](#check-argument-and-environment-vectors).
Three link cases use the retained
[namespace](../../kernel/vfs/namespace.t), caller observations and
link argument decoder. The fallback check needs just the caller and
Linux binding. These cases never load the named executable. Keep the
paths, sizes, process IDs and permissions as values. No guest or host
process information is needed.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_process_image.py -f -v \
  ProcessImage.test_selection ProcessImage.test_copy_and_retry ProcessImage.test_owner_decision \
  ProcessImage.test_startup ProcessImage.test_three_generations ProcessImage.test_image_read \
  ProcessImage.test_access_identity ProcessImage.test_no_identity_fallback \
  ProcessImage.test_replacement_read
```

Look for nine named results. Each comparison checks directory and
file interpretation before the hosted compiler profiles. Stop at
the first discrepancy. In the [combined read](../../step-4-proc-directory.md#executable-lifetime),
the file keeps the same name through replacement. The old access
decision must cease to work. A matching decision after confirmed
startup must return all twelve bytes.

## Check a process count across attempts

Start with the [fixed counts](test_process_count.py) and [caller](test_exec_account.py).
Only invented labels, numbers and bytes enter the [count policy](../../kernel/policy/process-count.t)
and [startup decisions](../../kernel/arch/x86_64/startup/lookup.t).
No live process table, permission change or guest program is needed.
The boot case uses the [namespace](../../kernel/linux/boot-namespace.t)
and [running image](../../kernel/vfs/descriptors.t) as data.

For hosted execution, review the [selected modules](published_directory.py)
and [compiler checks](test_compiled_policy.py). Stop on the first failure.
The five count cases include a child with four threads and a parent
with six. Both fit their respective limits. Lowering the task limit or
raising the parent count by one must give excess. A missing parent
leaves the result unknown.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_process_count.py -f -v \
  ProcessCount.test_single ProcessCount.test_parents ProcessCount.test_incomplete \
  ProcessCount.test_labels ProcessCount.test_widths
```

The nine account cases include retries on the same image. Expect a
fresh query after `EAGAIN`. An admitted task stays clear after a missing
file or permission failure. A stale answer cannot admit a later call.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_exec_account.py -f -v \
  ExecAccount.test_request ExecAccount.test_threshold ExecAccount.test_names \
  ExecAccount.test_stale ExecAccount.test_displaced ExecAccount.test_invalid \
  ExecAccount.test_adoption ExecAccount.test_permission ExecAccount.test_boot
```

See [results and remaining obligations](../../step-4-runtime-environments.md#carrying-the-process-limit-across-attempts).

## Check the process limit before file search

Read the [fixed caller and observations](test_program_attempt.py).
The process owner supplies a pending flag and, only if needed,
the result of a fresh count check. The [startup module](../../kernel/arch/x86_64/startup/lookup.t)
orders copying, admission, search and the open decision. The
[directory module](../../kernel/vfs/namespace.t) checks the selected
working directory. The [boot comparison](../../kernel/linux/boot-namespace.t)
uses names and metadata only. Stop at source if the question concerns
those inputs. No application file or live count is needed.

For a hosted comparison, check the [runner](published_directory.py)
and its [output checks](test_compiled_policy.py). Each case also calls
the VFS copy directly on the alias and checks the exact returned name.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_program_attempt.py -f -v \
  ProgramAttempt.test_limit ProgramAttempt.test_order ProgramAttempt.test_binding \
  ProgramAttempt.test_local ProgramAttempt.test_early ProgramAttempt.test_lookup \
  ProgramAttempt.test_stale ProgramAttempt.test_boot
```

Expect eight results. Stop on the first failure. A failed name copy
takes priority over a pending limit failure. A continuing excess
takes priority over a missing file. Once the excess has gone away,
the pending flag must clear even if opening the file fails.
See [the limits of the comparison](../../step-4-runtime-environments.md#checking-the-process-limit-before-search).

## Check the main program before reading it

Start with the [open decision](test_program_open.py), [file lifetime](test_main_file.py)
and [copy and inspection](test_program_input.py). In these fixtures the
alias selects object 5. The first owner checks the original name and
caller and returns description 41. The second decision follows the
argument copy. It can still refuse the read. To check the fixture
alone, follow these values through the source and stop there.

For execution, review the [hosted comparison](published_directory.py)
and its [compiler checks](test_compiled_policy.py). The names, bytes,
permission decisions and private file numbers are fixed data. The
[lookup](../../kernel/arch/x86_64/startup/lookup.t), [file](../../kernel/vfs/immutable-file.t),
[copy](../../kernel/arch/x86_64/startup/exec.t) and [prefix](../../kernel/arch/x86_64/linux/elf64-programs.t)
operations use no live files or process state. Check each group before
starting the next one. Stop on the first failure.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_program_open.py -f -v \
  ProgramOpen.test_search ProgramOpen.test_outcome ProgramOpen.test_caller \
  ProgramOpen.test_binding ProgramOpen.test_unavailable
```

Expect five results. Neither a stale approval nor a stale refusal
can settle a different request.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_main_file.py -f -v \
  MainFile.test_selection MainFile.test_backing MainFile.test_windows \
  MainFile.test_empty MainFile.test_peer MainFile.test_same_object
```

Expect six results. A released file supplies no bytes. An empty
open file gives a successful read of zero bytes.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_program_input.py -f -v \
  ProgramInput.test_links ProgramInput.test_caller ProgramInput.test_file \
  ProgramInput.test_copy ProgramInput.test_owner ProgramInput.test_agreement \
  ProgramInput.test_prefix ProgramInput.test_late ProgramInput.test_empty \
  ProgramInput.test_attempt
```

Expect ten results. A failed copy prevents inspection. The last case
starts with a pending process limit and covers both a continuing
excess and a successful recheck through file release. In the
successful case, a request for 256 bytes from offset zero returns the
64 available bytes. A separate policy answer covers those same bytes.
See the [report and limits](../../step-4-runtime-environments.md#opening-the-main-program).

## Check the main executable name

For a question about spelling, start with the [fixed records](test_exec_lookup.py)
and [directory view](test_path_search.py). The starting directory is
object 2. A relative `ld` selects object 6. The two links in
`/lib64/alias` select object 5. The submitted spelling stays with the
selection. Stop there if the question concerns the fixture alone.

For a comparison, check the [x86-64 adapter](../../kernel/arch/x86_64/startup/lookup.t),
[VFS](../../kernel/vfs/namespace.t) and [hosted runner](published_directory.py).
The names are byte lists supplied to pure functions. No program
described by these records is opened or run.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_exec_lookup.py -f -v \
  ExecLookup.test_readable ExecLookup.test_identity ExecLookup.test_inconsistent \
  ExecLookup.test_boundary ExecLookup.test_short ExecLookup.test_missing ExecLookup.test_beyond \
  ExecLookup.test_follow ExecLookup.test_admission ExecLookup.test_report \
  ExecLookup.test_selection ExecLookup.test_failures ExecLookup.test_loop
```

Expect thirteen results. Each full-length case has its own comparison.
A terminator at byte 4096 leaves 4095 name bytes. An unreadable byte
there gives `EFAULT`. A readable nonzero byte there gives `ENAMETOOLONG`
even if a terminator follows. A valid selection still needs permission
and an immutable reference. See the [limits of these cases](../../step-4-runtime-environments.md#looking-up-the-main-executable).

## Check a program search at a mount

Review the [synthetic delegation replies](test_mounted_search.py)
and [local entries and search rights](test_path_search.py). Compare
the [original spelling, selected file and refusal cases](../../step-4-runtime-environments.md#continuing-a-program-search-at-a-mount).
Only the namespace module is staged. All names are byte lists.
No application named in the records is opened or started.
For [failure reports](../../step-4-runtime-environments.md#returning-a-mounted-search-error),
check the original spelling, both budgets and the pending suffix.
At zero remaining follows, an ordinary miss still differs from
a verified link that needs another expansion.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_mounted_search.py -f -v \
  MountedSearch.test_failure MountedSearch.test_failure_binding \
  MountedSearch.test_return MountedSearch.test_rights MountedSearch.test_budget MountedSearch.test_binding
```

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_path_search.py -f -v \
  PathSearch.test_follow PathSearch.test_delegation PathSearch.test_order PathSearch.test_search_right
```

## Check a program search on ext4

Review the [fixed records and calls](test_ext4_program_search.py),
[root entry](test_ext4_blocks.py), [directory and inode fixtures](test_ext4_path_stat.py)
and [namespace](test_path_search.py). The [hosted comparison](published_directory.py)
stages CRC32C, ext4 with its directory and extent helpers, startup
lookup and the namespace. Compare the [result and missing evidence](../../step-4-runtime-environments.md#returning-an-ext4-search-error).
All paths and block replies are values. The named applications and
host storage are outside the test.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_ext4_program_search.py -f -v \
  Ext4ProgramSearch.test_missing Ext4ProgramSearch.test_obstruction \
  Ext4ProgramSearch.test_request Ext4ProgramSearch.test_exhaustion
```

## Check the interpreter name on ext4

Inspect the [caller](test_ext4_interpreter_search.py), [table row](test_elf_interpreter.py)
and [ext4 setup](#check-a-program-search-on-ext4). This case stages
the Linux ELF reader and interpreter policy in place of startup lookup.
Compare the [missing name and mismatched identities](../../step-4-elf-interpreter.md#looking-up-a-missing-interpreter-on-ext4).
For the [relative case](../../step-4-elf-interpreter.md#following-an-interpreter-link-on-ext4),
check the [short link bytes](test_ext4_link.py), [directory](test_ext4_follow.py)
and both delegations, including the two separators after the link.
The [absolute case](../../step-4-elf-interpreter.md#returning-an-absolute-interpreter-link-to-the-process-root)
also stages [immutable-file](../../kernel/vfs/immutable-file.t). Check
the fresh read tickets, inode to object mapping and decision for the
original spelling before accepting the second description key.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_ext4_interpreter_search.py -f -v \
  Ext4InterpreterSearch.test_missing Ext4InterpreterSearch.test_relative \
  Ext4InterpreterSearch.test_absolute
```

## Check a mounted program member

Review the [mount reports](test_search_member.py) and [synthetic
search](test_mounted_search.py). Compare the [VFS identity,
metadata and refusals](../../step-4-runtime-environments.md#selecting-the-mounted-member).
These cases stage only the namespace and immutable file modules.
No application contents or real mounts participate.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_search_member.py -f -v \
  SearchMember.test_member SearchMember.test_backing SearchMember.test_kind SearchMember.test_binding
```

## Check a mounted program decision

Review the [startup inputs](test_program_mount.py) and the [admission
controls](test_program_attempt.py). The mounted cases include only
startup lookup, the immutable file module and namespace. The local
controls omit the immutable file module. Compare the [submitted
name, object and execution decision](../../step-4-runtime-environments.md#completing-the-admitted-search).
Both groups use synthetic observations without loading a program.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_program_mount.py -f -v \
  ProgramMount.test_choice ProgramMount.test_identity ProgramMount.test_order
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_program_attempt.py -f -v \
  ProgramAttempt.test_local ProgramAttempt.test_early ProgramAttempt.test_lookup ProgramAttempt.test_stale
```

## Check a private mounted program

Review the [synthetic observations](test_range_main.py) and [startup
decision](test_program_mount.py). Only the acquisition case adds
startup lookup and the namespace to the immutable file module.
Compare the [private key, input request and last release](../../step-4-runtime-environments.md#acquiring-the-mounted-program).
There is no file data transfer. The [mounted member](#check-a-mounted-program-member)
and [startup](#check-a-mounted-program-decision) cases check the
search report before acquisition.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_range_main.py -f -v \
  RangeMain.test_acquire RangeMain.test_storage RangeMain.test_approval RangeMain.test_member
```

## Check a private mounted window

Review the [window caller](test_range_main_window.py) and the [application
read controls](test_range_file.py). Both use the immutable file module
alone, fixed byte lists and synthetic provider reports. Compare the
[two pieces, bounds and retirement](../../step-4-runtime-environments.md#reading-a-private-mounted-window).

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_range_main_window.py -f -v \
  RangeMainWindow.test_pieces RangeMainWindow.test_bounds RangeMainWindow.test_receipts RangeMainWindow.test_retirement
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_range_file.py -f -v \
  RangeFile.test_delivery RangeFile.test_position RangeFile.test_receipt RangeFile.test_storage
```

## Check inspection of a mounted program

Review the [three startup callers](test_program_input.py) and the
[private reference](test_range_main.py). The shared input, auxiliary,
prefix, interpreter selection, startup and VFS modules operate on
invented identities, slot observations and text bytes. Check the
[original name, permission failures and format decision](../../step-4-runtime-environments.md#checking-the-first-bytes-of-a-mounted-program).
The text stays data throughout the comparison.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_program_input.py -f -v \
  ProgramInput.test_mounted_prefix ProgramInput.test_prefix ProgramInput.test_attempt
```

## Check a mounted interpreter reference

Review the [two pins](test_range_retention.py) and [original file](test_range_main.py).
These cases use the immutable file module with fixed metadata. Compare
the [identities, aliases and independent releases](../../step-4-elf-interpreter.md#retaining-a-mounted-interpreter).
The busy case starts a window without fetching bytes.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_range_retention.py -f -v \
  RangeRetention.test_acquire RangeRetention.test_confirmation RangeRetention.test_source RangeRetention.test_alias
```

## Check mounted interpreter reads

Review the [five-byte transfer](test_range_retained_window.py)
and [reference](test_range_retention.py). The immutable file module
receives fixed byte lists and owner reports. Compare the [short
transfer and retirement](../../step-4-elf-interpreter.md#reading-the-mounted-interpreter)
and the [main window controls](#check-a-private-mounted-window).

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_range_retained_window.py -f -v \
  RetainedWindow.test_delivery RetainedWindow.test_admission RetainedWindow.test_confirmation
```

## Check private reader selection

Review the [selection and byte lists](test_program_ranges.py),
[two grants](test_range_retention.py) and [private file owner](../../kernel/vfs/immutable-file.t).
Check the [alias and cancellation results](../../step-4-elf-interpreter.md#choosing-the-private-reader)
and [attachment from a completed answer](../../step-4-elf-interpreter.md#attaching-to-the-completed-name-read).
Check the [retained mount selections](../../step-4-elf-interpreter.md#keeping-the-mount-selection-with-a-private-reader)
for two descriptions of the same object. The provider case also
checks [all idle views](../../step-4-elf-interpreter.md#observing-all-idle-file-views)
before and after a read on either description. Compare the
[keys and views together](../../step-4-elf-interpreter.md#returning-private-keys-and-views-together)
with the separate consumer key query during a pending read.
Only the immutable file module is staged. No storage is opened.

For [image reads](../../design/interpreter-file.md#tk-vfs-program-image-read-001),
check a direct file, two files and two aliases. Change just the peer
size, reverse the list, exceed the reader's capacity and submit a
second ticket before retiring the first. Compare a five-byte request
at offset one on a five-byte file. The ordinary reader asks for four
bytes. The image reader must issue no request. Also test a sum
exceeding the largest unsigned 64-bit offset.

For the [image window](../../design/interpreter-file.md#tk-vfs-image-window-001),
check both files with two pieces under one ticket. Expect a single
dispatch. Check the [remaining range](../../step-4-elf-interpreter.md#keeping-a-single-image-ticket-through-partial-reads)
after the prefix and the exact answer after confirmation. A changed
reader, wrong range, invalid byte, missing piece or late confirmation
must withhold all progress. Verify that both references can close.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_program_ranges.py -f -v \
  ProgramRanges.test_image_window ProgramRanges.test_image_window_refusal \
  ProgramRanges.test_image ProgramRanges.test_observation ProgramRanges.test_provider \
  ProgramRanges.test_attach ProgramRanges.test_selection \
  ProgramRanges.test_alias ProgramRanges.test_delivery
```

## Check both mounted file tables

Review the [paired metadata](test_mounted_interpreter.py), [two mount
targets](test_program_mount.py) and [input copy](test_program_input.py).
The nine selected modules cover input and auxiliary data, startup,
ELF selection, immutable files and the namespace. Compare all [five
windows](../../step-4-elf-interpreter.md#checking-both-files-through-a-mount),
the two link budgets and the rejected pairing after release. These
inputs contain fields, a name and a null row. Nothing is mapped.
Check that the main and interpreter inspections issue all five tickets.
The table reply must fail in place of the name reply when attaching
the second file. The [placement](#check-mounted-file-placement) and
[segment](#check-both-mounted-segment-readers) cases repeat the sequence
with read-only intervals.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_mounted_interpreter.py -f -v \
  MountedInterpreter.test_pair
```

## Check the current load owners

Review the [synthetic observations](test_exec_readers.py) and [input
vectors](test_exec_image.py). Both the one-file and two-file controls
must preserve the complete caller, proposed successor and ordered
versions. Check every field of the private keys in turn. Expect three
empty results on failure, even if a changed spelling reaches the same
object or a missing interpreter leaves an apparently valid main file.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_exec_readers.py -f -v \
  ExecReaders.test_decisions ExecReaders.test_copy ExecReaders.test_keys
```

## Check entry from private reads

Review the [private reads](test_exec_ranges.py), [numeric rows](test_elf_session.py),
[page calls](test_elf_pages.py), [copied inputs](test_exec_loaded.py)
and [publication decision](test_loaded_commit.py). The first three cases
use six modules. The last adds the descriptor and boot namespace owners.
Compare the [four whole-page observations](../../step-4-runtime-environments.md#from-private-reads-to-an-entry-proposal)
and the [separate read-only admission check](#check-mounted-file-placement).
Check that each current owner report comes from the reader keys
and original decisions. Closing both readers before ticket 14 must
block even the final zero fill, which requests no bytes.
Compare the [next action](#check-every-private-image-page) for the
main and interpreter. Each requires a file read followed by a zero
fill, with an independent observation after each piece. Check the
same ordered pair of versions on file tickets 11 and 13. Retire
each read before staging the local zero fill. Only a
discarded construction can return `ImageDiscarded`. Keep a direct
comparison of the failed image alongside that result. Check reader
loss before the final fill, during confirmation and after completion.
The expired delivery must supply neither a grant nor a stack load.
Check that a storage report through ticket 13 cannot approve the
construction completed at ticket 14, even with identical page bytes.
Check the [three page snapshots](../../step-4-runtime-environments.md#rechecking-all-three-file-pages-before-entry)
against the [image owner](#check-every-private-image-page). Change
only the first text byte, only the last byte of the zero-only page
or just the ticket of the interpreter page. Keep the final receipt
and all load rows unchanged. Expect refusal in each case.
Check that closing the readers also withdraws the remaining capacity.
For ticket 15 review the [independent stack observation](test_stack_load.py)
and the [shared budget](../../step-4-runtime-environments.md#sharing-file-and-stack-capacity).
Expect one slot and the interval `[15,16)` from the four initial slots
and `[11,16)`. Report ticket 14 as available at approval with all pages
unchanged. This alternative must still produce the same descriptor key.
It must withhold the pending stack ticket, descriptor release and
successor auxiliary bytes. Withdrawing the interpreter decision or
changing the first file page must also withhold the pending ticket.
Check that changing the earlier main page, last filename byte or retained
interpreter mode preserves the marked descriptor and denies the
successor's procfs data. Test the changed filename byte twice, during
stack confirmation and in a new observation after successful confirmation.
Check both versions and all three segment rows from the file delivery.
Then change only the header flags in the delivery supplied to the
stack. Expect the same entry key but no stack ticket, publication
or descriptor release for the original construction.
Check the [four access ranges](#check-image-access-ranges) after
the stack page is confirmed. Supply a separate report that differs
only in permitting stack execution. Expect the original process
and descriptor, no releases and no successor auxiliary bytes.
Repeat with the correct permissions but assign slot two to both
the interpreter and stack. Require the same refusal. The control
uses slots zero through three under first file ticket 11.
Also check the staged slots before confirmation. Expect slots
zero, one, two and two for the four file pieces. The stack needs
slot three. Interchanging the last file and stack slots must fail
even when the page keys and contents are correct.
The providers use only synthetic records and lists. No program is installed.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_exec_ranges.py -f -v \
  ExecRanges.test_delivery ExecRanges.test_failed ExecRanges.test_storage ExecRanges.test_publication
```

## Check entry after loading

Before refreshing the tools, check the [hosted interpreter profile](../../step-4-device-tree.md#hosted-verification).
The default Rust development build exhausted its stack in the
[combined case](../../step-4-runtime-environments.md#checking-the-entry-after-loading).
The interpreter build profile and the two compiler levels for the
Topal caller are independent.

Review the [entry cases](test_exec_loaded.py), [load receipts](test_elf_session.py)
and [shared copies and machine reports](test_exec_image.py). The five
modules cover input copy, file and stack layout, auxiliary encoding,
the native stack and the entry proposal. All positions, byte lists and
process observations are invented. The caller uses no guest program.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_exec_loaded.py -f -v \
  ExecLoaded.test_entry ExecLoaded.test_copy ExecLoaded.test_owners ExecLoaded.test_last_byte
```

## Check approval after loading

Review the [five comparisons](test_loaded_commit.py) and the [preceding
entry case](#check-entry-after-loading). The first four comparisons add
the [descriptor owner](../../kernel/vfs/descriptors.t). The last adds
the [namespace](../../kernel/linux/boot-namespace.t) and [fixed access
reports](auxiliary_records.py). Compare the [key, full entry, releases
and saved vector](../../step-4-runtime-environments.md#rechecking-the-prepared-entry).
The modeled tables are ordinary values. No guest or host process is
the subject of these checks.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_loaded_commit.py -f -v \
  LoadedCommit.test_confirm LoadedCommit.test_compare LoadedCommit.test_refusal \
  LoadedCommit.test_initial_position LoadedCommit.test_visible_bytes
```

## Check ordinary ELF input and replacement

Read the [fixed input cases](test_exec_input.py), [placement and
entry cases](test_exec_image.py), [commit cases](test_exec_commit.py)
and [runner](published_directory.py). Check each selected module and
the application source built from these constants. The process IDs,
file names, stack limits, contents and access decisions are invented.
No address is accessed. No guest or live process is inspected.

The first group selects [the copy policy](../../kernel/policy/exec-input.t).
The next adds the [x86-64 owner](../../kernel/arch/x86_64/startup/exec.t),
[entry layout](../../kernel/arch/x86_64/linux/elf64-auxiliary.t) and
[encoder](../../kernel/arch/x86_64/policy/exec-auxiliary.t). Selected
methods also use [placement](../../kernel/policy/elf-loads.t) or
[descriptors](../../kernel/vfs/descriptors.t). The third group checks
descriptors alone before combining those owners. Its procfs case uses
the [namespace](../../kernel/linux/boot-namespace.t) and [fixture](auxiliary_records.py).

Run the groups in order. Confirm each named result before moving on.
Stop at the first discrepancy.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_exec_input.py -f -v \
  ExecInput.test_limit ExecInput.test_counts ExecInput.test_dimensions \
  ExecInput.test_string_limit ExecInput.test_aggregate ExecInput.test_normalize \
  ExecInput.test_octets ExecInput.test_slots_first ExecInput.test_reverse_priority \
  ExecInput.test_reports ExecInput.test_staging ExecInput.test_longer_vectors \
  ExecInput.test_string_order
```

Require thirteen results. The scalar checks use the full native
limits. The last case uses an artificial one-byte page to distinguish
string failures with small lists. This checks the policy's order.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_exec_image.py -f -v \
  ExecImage.test_request ExecImage.test_failures ExecImage.test_source \
  ExecImage.test_target ExecImage.test_descriptors ExecImage.test_proposal \
  ExecImage.test_running ExecImage.test_files ExecImage.test_direct \
  ExecImage.test_entry ExecImage.test_empty_file ExecImage.test_rebinding ExecImage.test_observation
```

Require thirteen results. The main entry is 20481 and the interpreter
entry is 28674. Both must survive. An empty main file can reach the
copy but cannot supply an entry. No descriptor should be dropped for
an incomplete or rejected copy.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_exec_commit.py -f -v \
  ExecCommit.test_replace ExecCommit.test_prepare ExecCommit.test_approval \
  ExecCommit.test_preserve ExecCommit.test_changed ExecCommit.test_terminal \
  ExecCommit.test_thread ExecCommit.test_next ExecCommit.test_from_entry \
  ExecCommit.test_procfs ExecCommit.test_confirmed_identity ExecCommit.test_incomplete
```

Require twelve results. The [replacement](../../step-4-runtime-environments.md#replacing-an-ordinary-program)
changes object 5 to object 8. The waiting state exposes neither
executable. Only a confirmed successor with a positive access report
can offer the 384 saved bytes. This check stops before live delivery.

## Check the construction through startup

The [installation cases](test_installation.py) use the
[descriptor owner](../../kernel/vfs/descriptors.t) and fixed numeric
records. The [runner](published_directory.py) stages that single module
and a fresh caller for each group. It compares directory and file
interpretation, then the hosted builds, manifests and results at
`-O0` and `-O2`. Stop at the first discrepancy.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_installation.py -f -v
```

Expect three groups covering preparation, commit and startup.
The same proposed executable can belong to two separate attempts.
Only a confirmation for the accepted attempt can expose the new
executable. These comparisons model the decision with data and leave
actual descriptor release, page installation and process startup open.

## Check process startup and the saved vector

The [launch cases](test_launch.py) stage the
[descriptor owner](../../kernel/vfs/descriptors.t). Only the procfs
case adds the [boot namespace](../../kernel/linux/boot-namespace.t).
The [caller records](auxiliary_records.py), [stack bytes](test_elf_stack.py)
and [construction](test_installation.py) use invented data. The
[runner](published_directory.py) checks directory and file interpretation
and hosted builds, manifests and results at both compiler levels.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_launch.py -f -v
```

Expect four groups covering commit, a second attempt, procfs access
and startup receipts. Only an exact positive confirmation exposes
the new image and vector. A failed next attempt must preserve both.
This tests no live process, register state or host procfs file.

## Check the ordinary x86-64 entry stack

Read the [fixed strings and records](test_elf_stack.py), the
[auxiliary fixtures](test_elf_auxiliary.py) and the [runner](published_directory.py).
The [stack calculation](../../kernel/arch/x86_64/linux/elf64-auxiliary.t)
uses the [platform bytes and encoder](../../kernel/arch/x86_64/policy/exec-auxiliary.t).
The final three methods add [placement](../../kernel/policy/elf-loads.t).
The last also uses a [synthetic procfs caller](auxiliary_records.py)
and [namespace](../../kernel/linux/boot-namespace.t). All positions
are numbers. The platform and filename are byte lists. There is no
guest, host process inspection or access through a computed address.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_elf_stack.py -f -v \
  ElfStack.test_packed ElfStack.test_termination ElfStack.test_bounds \
  ElfStack.test_sizes ElfStack.test_alignment ElfStack.test_adjustment \
  ElfStack.test_window ElfStack.test_empty ElfStack.test_capacity \
  ElfStack.test_filename ElfStack.test_entropy ElfStack.test_receipt \
  ElfStack.test_placement ElfStack.test_reserved ElfStack.test_snapshot
```

Require fifteen named results. Compare the complete [entry records](../../step-4-elf-interpreter.md#planning-the-ordinary-entry-stack).
Keeping the payloads fixed while adding four pairs must move the entry
from 65104 to 65040. In the capacity case, 64864 fits and 64865 leaves
too little space. The procfs comparison checks the saved auxiliary
bytes alone. No actual stack installation or file transfer occurs.

## Check entry words by page

Review the [numeric inputs](test_stack_words.py), the [seven
words](test_elf_stack.py) and the [only selected module](../../kernel/arch/x86_64/policy/exec-auxiliary.t).
Check [the byte order and split](../../step-4-elf-interpreter.md#encoding-the-initial-words),
including the highest unsigned word and an exclusive end at the
word limit. All positions are integers and no pointer is followed.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_stack_words.py -f -v \
  StackWords.test_orders StackWords.test_bounds StackWords.test_values StackWords.test_full_page
```

## Check complete initial stack pages

Review the [synthetic pages](test_stack_pages.py), [entry inputs](test_exec_image.py)
and [worked layout](test_elf_stack.py). The five Topal modules cover
load placement, input copying, the word encoder, auxiliary layout
and [entry planning](../../kernel/arch/x86_64/startup/exec.t).
Compare the [boundary cases](../../step-4-elf-interpreter.md#constructing-initial-stack-pages)
and a complete zero page between payloads. The caller operates
only on lists and integers. It never uses an address to read memory.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_stack_pages.py -f -v \
  StackPages.test_exact StackPages.test_words StackPages.test_vector StackPages.test_entropy \
  StackPages.test_arguments StackPages.test_gap StackPages.test_refusal
```

## Check stack confirmation and approval

Review the [three-page caller](test_stack_load.py), its independent
[page observations](test_stack_pages.py) and the same five modules
used for [stack construction](#check-complete-initial-stack-pages).
Check all [three tickets](../../step-4-runtime-environments.md#confirming-every-stack-page)
against the expected page contents. The wrong current proposal
has the right descriptor key. The owner decisions, pages and
positions are synthetic.

For the [complete stack report](../../step-4-runtime-environments.md#rechecking-the-stack-at-approval),
use the layout from the independent page calculation. With the final
key and approval unchanged, vary the order, number of rows, ticket,
generation, lifetime and page base. Alter the argument count, first
padding byte, blank middle page and final terminator separately.
Require three slots even if more tickets are available. An oversized
capacity must still begin with the same first page.
Check the remaining grant against the entry's lifetime, generation
and 4096-byte page size. With all pages confirmed, omit the grant
or change one field at a time, including increases in slots or in
the exclusive end. Only the original grant can pass.

For the [stack plan](../../design/exec-input.md#tk-x64-exec-stack-plan-001),
lower the usable byte boundary by one or add one unused slot.
Check that each plan independently starts with the same ticket and
passes the complete entry comparison. Switch plans partway through
the original stack. Expect refusal at request, stage, offer,
confirmation and approval. Keep the matching control.

For the [file reservation](../../design/elf-placement.md#tk-linux-elf-image-storage-001),
keep the first stack ticket at 71. Move the first file ticket from
63 to 62 and repeat the switch. Try a missing reservation, changed
owner or generation, zero first ticket or count and a reservation
starting at 68 with four file pages. None can start the stack.
Starting at 67 leaves exactly four tickets and succeeds.

For the [file layout](../../design/exec-input.md#tk-x64-exec-stack-layout-001)
repeat the comparison with a one-byte increase in interpreter size or
a change from read-only to writable header data. Also test missing
lists, fewer rows, an extra row and exchanged rows. These cases
supply synthetic layout records at the stack boundary.

For the [access report](../../design/exec-input.md#tk-x64-exec-stack-access-001),
check the two-page text range, adjacent interpreter and three
occupied stack pages against independent intervals. Withhold the
offer while a page is pending or the plan has changed. Check missing,
extra, reordered and shortened ranges. Change header, interpreter
and stack rights separately. Keep every observed byte and the last
stack ticket fixed. Require refusal even if an unavailable plan
and the supplied report both give empty lists.

Check the [handoff request](../../step-4-runtime-environments.md#using-only-the-confirmed-stack-pages)
before and after the last confirmation. With nine available stack slots
and an unused lower page, require four file pages and three stack
pages. Confirm the wider plan independently. Switching to it after
the original confirmations must withhold the request.

For the [slot report](../../design/elf-placement.md#tk-linux-elf-image-backing-001),
split the two text pages and three stack pages into separate runs.
Keep the four access ranges unchanged. Accept the stack in one run
or two. Refuse missing runs, overlap with the interpreter slot, a
stale first ticket, changed rights on the last page or an extra slot.
Check each [staged slot](../../design/exec-input.md#tk-x64-exec-stack-layout-001)
before confirmation. Require slots four through six. Retain all
three page keys and all bytes while changing the reported slot or
reservation. A stale plan cannot return a slot.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_stack_load.py -f -v \
  StackLoad.test_delivery StackLoad.test_receipt StackLoad.test_keys StackLoad.test_current \
  StackLoad.test_supply StackLoad.test_reservation StackLoad.test_storage StackLoad.test_layout \
  StackLoad.test_access StackLoad.test_requirements StackLoad.test_slots StackLoad.test_backing \
  StackLoad.test_inventory StackLoad.test_contents
```

## Check the startup values from a held inventory

Use the [stack comparison](#check-stack-confirmation-and-approval)
with four file records and three independent stack observations.
These three methods supply synthetic records in place of the earlier
file and frame checks. They use the same five modules and stop after
the first failed comparison.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_stack_load.py -f -v \
  StackLoad.test_construction StackLoad.test_launch StackLoad.test_launch_inventory
```

Before construction, expect one complete set of access requirements
and eleven refusals. Replace the latest ticket of the last file
page with its first ticket while preserving the page contents.
The [owner](../../design/exec-input.md#tk-x64-exec-stack-access-001)
must withhold all requirements. For the two launch methods expect
one complete result with an interpreter entry of 28674, a
stack position of 56848 and the full auxiliary bytes for main entry
20481. The other 18 comparisons must withhold every field. The
positions are data. The test starts no guest application.

## Check the ordinary x86-64 auxiliary vector

Review the [fixed inputs](test_elf_auxiliary.py), [shared procfs
fixture](auxiliary_records.py), [placement records](test_elf_placement.py)
and [runner](published_directory.py). The [x86-64 projection](../../kernel/arch/x86_64/linux/elf64-auxiliary.t)
and [encoder](../../kernel/arch/x86_64/policy/exec-auxiliary.t)
take numeric observations. The image cases add the [placement
policy](../../kernel/policy/elf-loads.t). The last two select the
[boot namespace](../../kernel/linux/boot-namespace.t). Only the final
case also selects the [file owner](../../kernel/vfs/immutable-file.t).
All addresses, IDs, feature decisions, locations and permissions
are fixture values. No caller reads a real procfs file, asks the
host for missing fields or enters a guest.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_elf_auxiliary.py -f -v \
  ElfAuxiliary.test_file_fields ElfAuxiliary.test_extent ElfAuxiliary.test_displacement \
  ElfAuxiliary.test_native ElfAuxiliary.test_conditions ElfAuxiliary.test_independent_flags \
  ElfAuxiliary.test_words ElfAuxiliary.test_negative_base ElfAuxiliary.test_unreported \
  ElfAuxiliary.test_machine ElfAuxiliary.test_task ElfAuxiliary.test_locations \
  ElfAuxiliary.test_identity ElfAuxiliary.test_versions ElfAuxiliary.test_successor \
  ElfAuxiliary.test_saved ElfAuxiliary.test_proc_access ElfAuxiliary.test_snapshot
```

Require all eighteen results. Check the first and last pairs and
the optional groups. The fixed examples occupy 320 and 384 bytes.
Descriptor zero must survive. In the final case the authorized
snapshot offers 256 and 128 bytes, while a changed reference offers
nothing. This [comparison](../../step-4-elf-interpreter.md#retaining-the-native-auxiliary-vector)
stops before delivery. The earlier [static cases](#check-the-auxiliary-vector-file)
retain their 304-byte requirement.

## Check ELF placement and startup values

Start with the [placement cases](test_elf_placement.py), [interval
fixtures](test_elf_loads.py) and [hosted runner](published_directory.py).
The [Topal policy](../../kernel/policy/elf-loads.t) takes numeric
proposals and returns numeric observations. The two reader cases
also use the [ELF reader](../../kernel/arch/x86_64/linux/elf64-programs.t),
[selection](../../kernel/policy/elf-interpreter.t)
and [immutable file owner](../../kernel/vfs/immutable-file.t).
Both use invented data-only tables. The last case additionally
selects the [x86-64 auxiliary policy](../../kernel/arch/x86_64/policy/exec-auxiliary.t)
for comparison with recorded numbers. Review each selected module.
Only the hosted comparisons run. No case reads a guest executable,
reserves the described pages or starts a guest.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_elf_placement.py -f -v \
  ElfPlacement.test_positions ElfPlacement.test_domain ElfPlacement.test_identity \
  ElfPlacement.test_fixed ElfPlacement.test_lower ElfPlacement.test_reserved \
  ElfPlacement.test_invalid_ranges ElfPlacement.test_zero_page ElfPlacement.test_program \
  ElfPlacement.test_file_order ElfPlacement.test_collision ElfPlacement.test_same_object \
  ElfPlacement.test_paired_reader ElfPlacement.test_single_reader ElfPlacement.test_startup \
  ElfPlacement.test_coverage ElfPlacement.test_static_numbers
```

Check all seventeen results. Require exact agreement on the file
intervals, shifted memory and page bounds, entry and table coverage.
A proposal that collides with just one zero-tail page must fail.
Dropping the interpreter cannot select a direct layout. An absent
entry observation leaves the placement visible and startup unknown.
Stop at these [observations](../../step-4-elf-interpreter.md#checking-proposed-positions).
The final page check cannot establish a temporary reservation or
the owner's right to publish a mapping.

## Check file and stack reservations

Review the [numeric cases](test_elf_reservation.py), the [shared file
facts](test_elf_placement.py) and the [placement policy](../../kernel/policy/elf-loads.t).
Compare the [whole pages and usable bytes](../../step-4-elf-interpreter.md#checking-file-and-stack-reservations-together)
separately. Check the same gap with and without a second file.
No actual allocator or stack is involved.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_elf_reservation.py -f -v \
  ElfReservation.test_rounding ElfReservation.test_bounds ElfReservation.test_joint ElfReservation.test_versions
```

## Check one load session

Review the [five comparisons](test_elf_session.py), the [reservation
inputs](test_elf_reservation.py) and the [policy](../../kernel/policy/elf-loads.t).
Check the [four paired receipts](../../step-4-elf-interpreter.md#keeping-one-caller-through-all-segment-reads)
and the two direct receipts. Input consists of invented numbers,
text and zeros. No file or guest supplies the data.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_elf_session.py -f -v \
  ElfSession.test_pair ElfSession.test_direct ElfSession.test_admission ElfSession.test_freshness ElfSession.test_withheld
```

## Check what can be staged

Review the [transfer cases](test_elf_transfer.py), [text and numeric
rows](test_elf_session.py) and [load policy](../../kernel/policy/elf-loads.t).
Check the [retained answer and observed bytes](../../step-4-elf-interpreter.md#checking-the-source-before-staging)
for the main file and interpreter, including both zero pieces.
The comparisons use ordinary list values throughout.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_elf_transfer.py -f -v \
  ElfTransfer.test_pair ElfTransfer.test_direct ElfTransfer.test_admission ElfTransfer.test_receipt
```

## Check segment content receipts

Review the [numeric intervals and byte observations](test_elf_segments.py).
These cases select only the [load policy](../../kernel/policy/elf-loads.t).
The large interval supplies one row and asks for its first piece.
Compare the [paired sequence](../../step-4-elf-interpreter.md#checking-segment-contents),
the separate zero-only case and the rejected replies. All positions
are integers. These callers perform no file or memory installation.
In the [two placements](../../step-4-elf-interpreter.md#retaining-the-original-placement)
compare the entire returned layout for each plan. A reply for the
other ticket must leave the placement unavailable.
Check the [page boundaries](../../step-4-elf-interpreter.md#splitting-work-at-page-boundaries)
with 16 KiB and 4 KiB pages. Compare the file and page offsets separately.
Check the [initial spans](../../step-4-elf-interpreter.md#returning-the-initial-file-spans)
against each file's stored bytes. Keep repeated offsets and zero lengths.
Neither partial progress nor arrival at the next row may supply a
fresh plan, even when the new displacement is zero.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_elf_segments.py -f -v \
  ElfSegments.test_file_spans ElfSegments.test_file_boundary ElfSegments.test_zero_boundary \
  ElfSegments.test_positions ElfSegments.test_pair ElfSegments.test_bounds ElfSegments.test_receipt ElfSegments.test_zeros \
  ElfSegments.test_zero_only ElfSegments.test_large_interval
```

## Check page and ticket counts

Review the [numeric cases](test_elf_demand.py), [input rows](test_elf_session.py)
and [portable policy](../../kernel/policy/elf-loads.t). The small
cases independently walk one piece at a time. The large case uses
the [worked counts](../../step-4-elf-interpreter.md#counting-pages-and-piece-tickets)
with one input row and no page data. Expect no estimate on a
failed reservation, changed files or nonpositive piece limit.
Check the initial state as well as the first request. Even one
missing zero ticket must give `NoPageLoad` before any file read.
The [construction case](#check-private-page-construction) then uses
exactly the four tickets needed for the two-page example.

For the [ticket interval](../../design/elf-placement.md#tk-linux-elf-ticket-range-001)
check the two counts independently, including a negative count offset
by a positive one. Compare the remaining capacity by subtraction.
Check the paired load with four tickets left at the top of the
unsigned 64-bit range, then move the first ticket forward by one.
Only the first case should issue a request.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_elf_demand.py -f -v \
  ElfDemand.test_sets ElfDemand.test_boundaries ElfDemand.test_large \
  ElfDemand.test_ticket_range ElfDemand.test_grants ElfDemand.test_page_crossing
```

For the separate [compiler test](../../../src/topal-compiler/src/systems_word_predicate.rs)
review the complete source module and the numeric helpers reachable
from `page-tickets-fit?`. The selected test checks the four word
conversions, storage bound and generated x86-64 LLVM with the verifier.
Use the approved compiler budget. Expect one matching test. This
check does not install or run the component.

```sh
rtk scripts/run_bounded.py --memory-limit 1455M -- env RUST_MIN_STACK=16777216 CARGO_PROFILE_DEV_DEBUG=0 CARGO_PROFILE_DEV_CODEGEN_UNITS=1024 CARGO_INCREMENTAL=0 CARGO_PROFILE_TEST_DEBUG=0 CARGO_PROFILE_TEST_CODEGEN_UNITS=1024 cargo test --locked --offline -j1 -p topal-compiler --lib -- --exact --test-threads=1 \
  systems_numeric_library::predicate::tests::elf_page_tickets_keep_both_carries_before_comparing_the_stop
```

## Check private page construction

Review the [fixed caller](test_elf_pages.py) and the
[load policy](../../kernel/policy/elf-loads.t), its only Topal module.
Check the [initial storage spans](../../step-4-elf-interpreter.md#sizing-storage-from-the-admitted-page-builder)
for both file sets. A changed caller, missing successor, short ticket
grant or any confirmed piece must withhold both entries.
Compare the [two pages](../../step-4-elf-interpreter.md#building-private-pages)
against the expected text and padding. Check the original page key
on continuation and the new key at the next base. Reject altered
observations even when all bytes of the current piece agree.
Check the [handoff](../../step-4-elf-interpreter.md#checking-the-final-storage-report)
with one row covering both pages, then with missing and changed fields.
These lists describe synthetic storage. The test maps no pages.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_elf_pages.py -f -v \
  ElfPages.test_file_spans ElfPages.test_build ElfPages.test_previous ElfPages.test_identity \
  ElfPages.test_confirmation ElfPages.test_owner ElfPages.test_handoff ElfPages.test_layout
```

## Check image access ranges

Review the [numeric cases](test_elf_access.py), [recorded intervals](test_elf_loads.py)
and [ELF policy](../../kernel/policy/elf-loads.t). Only that policy
module is staged. Compare the four [static ranges](../../design/bounded-static-elf-final-permissions.md#exact-bounded-plan)
at entry, combining the two writable portions before relocation.
Exercise all eight combinations of the permission bits, unsorted
ranges, adjacent endpoints and an extent of 2^34 pages with a
16 KiB page width. Check file and rounded memory overflow, width
disagreement, invalid stack bounds and page overlap. A late refusal
must withhold all earlier rows. These tests use no file contents,
page mappings or guest execution.

Compare [slot coverage](../../design/elf-placement.md#tk-linux-elf-image-backing-001)
for four file slots and three stack slots. Keep the sum fixed while
moving the boundary in either direction. Reject any run crossing
an original segment boundary, even with equal permissions. Use two
runs to cover the 16 KiB example without allocating a list of pages.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_elf_access.py -f -v \
  ElfAccess.test_ranges ElfAccess.test_rights ElfAccess.test_refusal ElfAccess.test_backing
```

## Check storage words from current offers

Review the [file owner](../../kernel/policy/elf-loads.t), [stack
owner](../../kernel/arch/x86_64/startup/exec.t) and the [framed storage
action](../../kernel/memory/image-slots.t). Only the first two are
selected by these hosted comparisons. Use the [paired reader tool
builds](#build-the-tools-for-paired-ext4-reads) and keep the original
512 MiB comparison budget and 60-second timeout per invocation.
Review the fixed inputs in the [small page](test_elf_image.py),
[two-reader](test_exec_ranges.py) and [stack](test_stack_load.py)
cases. Stop at the first discrepancy.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_elf_image.py -f -v ElfImage.test_transfer ElfImage.test_transfer_flags ElfImage.test_slot_words ElfImage.test_word_bounds ElfImage.test_slots ElfImage.test_supply ElfImage.test_inventory
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_exec_ranges.py -f -v ExecRanges.test_transfer ExecRanges.test_slot_words
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_stack_load.py -f -v StackLoad.test_transfer StackLoad.test_slot_words StackLoad.test_slots StackLoad.test_backing
```

Compare every shared fact and word triple. The reads sharing offset
64 on the small page must agree on the prior four bytes. In the
two-reader case, page ticket 13 remains fixed while piece ticket 14
confirms a zero fill. All stack pages have zero prior words. Missing
or stale offers must return `(None, Empty)`. These comparisons leave
storage and publication to the owner.

Check the [requested rights](../../design/elf-placement.md#tk-linux-elf-transfer-access-001)
alongside the words. Vary only the first segment's flags and keep
the entry in another segment. Verify the low three bits, reject
simultaneous write and execute, and require unsigned 32-bit flags.
The two interpreter pieces must carry the same read and execute
request. Every stack page must request read and write only.

## Check complete slot observations

Use the [same tool builds and bounds](#check-storage-words-from-current-offers).
Review the [file and boundary cases](test_elf_image.py) and the
[stack pages](test_stack_load.py). Each caller builds the header
from eight little-endian fields and supplies the expected bytes
independently. The boundary case uses just the file policy and
eight-byte payloads. The stack cases use the normal fixed plans.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_elf_image.py -f -v ElfImage.test_receipt_limits
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_stack_load.py -f -v StackLoad.test_storage_inventory StackLoad.test_storage_receipts StackLoad.test_slots StackLoad.test_backing
```

At [stack handoff](../../design/exec-input.md#tk-x64-exec-stack-handoff-001),
check the alignment page even though all its expected bytes are zero.
An incorrect header must invalidate the entire list. An accurate
header with a changed payload must carry the changed byte through
to approval, which must withhold the descriptor decision.

In the separate `ElfImage.test_storage_receipts` case, compare
tickets 22 and 23 with identical page bytes. A stale ticket must
fail even when the owner, slot and page key agree. Preserve the
[interrupted comparison](../../step-4-runtime-environments.md#reading-complete-storage-receipts)
as partial evidence. The two interpreter answers establish no
compiled result.

## Check the frame observations

Use the [same tool builds and bounds](#check-storage-words-from-current-offers).
Review the two modules [image-frames](../../kernel/memory/image-frames.t)
and [elf-loads](../../kernel/policy/elf-loads.t) and the [fixed caller](test_image_frames.py).
These cases compare numbers and byte lists only.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_image_frames.py -f -v ImageFrames.test_binding_record ImageFrames.test_binding_inventory ImageFrames.test_bindings ImageFrames.test_readback ImageFrames.test_targets
```

For `test_binding_record`, compare the [decoded proposal](../../design/elf-placement.md#tk-linux-elf-binding-read-001)
and first assignment together. Only the 96 metadata bytes are
required, even when the interval spans 2^62 bytes. Check that the
old extent, partial fields, invalid octets, mismatched width,
overflow and malformed rights all withhold both results.

For `test_binding_inventory`, supply two stored bindings and two
independently proposed targets. Vary each target field of the
second page. No prefix should survive a disagreement. A different
live grant can pass decoding but must fail the separate handoff
check before any page reaches the loader.

Check that two pages with identical bytes and distinct grants pass
in order. Repeating a grant or truncating the second read must leave
both the returned records and the subsequent file inventory empty.
The [frame binding](../../design/elf-placement.md#tk-linux-elf-image-frames-001)
keeps the first page ticket even when the last piece ticket advances.

For `test_targets`, compare the [target rows](../../design/elf-placement.md#tk-linux-elf-frame-targets-001)
with the first assignments before checking access. A changed grant
or interval must leave both records and runs empty. Changing the
stack to read-only should preserve the binding observations and fail
the independent access comparison. Granting both write and execute
must stop at the target comparison.

## Check the inactive application space

Use the [same tools and bounds](#check-storage-words-from-current-offers).
Review the [fixed intervals](test_image_space.py) and the [single
module](../../kernel/memory/image-space.t). This comparison handles
numbers and lists only. No live mappings or guest programs are involved.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_image_space.py -f -v
```

In the small [space](../../design/elf-placement.md#tk-linux-elf-inactive-space-001)
the stack precedes the file in virtual order. Expect file then stack
in the successful result. Require the exact pinned system page and
an absent guard even when the report and the targets both include an
extra page. The large case must cover a 2^62-byte domain with two rows.

## Check one reservation across the final handoff

Review the [three pages](test_image_handoff.py), [handoff](../../kernel/memory/image-handoff.t),
[frame check](../../kernel/memory/image-frames.t), [space check](../../kernel/memory/image-space.t)
and [load policy](../../kernel/policy/elf-loads.t). Only those four
modules and the fixed caller enter the hosted comparison. Use the
[same tools and bounds](#check-storage-words-from-current-offers).

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_image_handoff.py -f -v
```

Expect the placement exclusions and the first two records separately.
Before the walk, the [construction request](../../design/elf-placement.md#tk-linux-elf-construction-request-001)
must preserve the two successful plans in slot order. All 22 refusals
must withhold the owner, zero the domain fields and clear all three
lists. Distinguish shared grant numbers across providers from repeated
provider and grant pairs.
Require all three original records and one run per page on success.
Two matching requests for constructions 91 and 92 must each return
their own five-field identity. Require two empty lists and no identity
for a different file and stack split, even when the total count is
correct, and for a proposal and walk that agree on the wrong grant
or permissions.

## Check every private image page

Review the [image cases](test_elf_image.py), [shared page data](test_elf_pages.py)
and [load policy](../../kernel/policy/elf-loads.t). Only the policy
module and a numeric caller with fixed byte lists enter the workspace.
For the [next action](../../design/elf-placement.md#tk-linux-elf-image-step-001)
expect two file reads and two zero fills. Require a separate page
observation after each piece and a complete storage report after the
fourth. Change the successor during every step, then withhold the
caller or change the file list at the end. An unavailable observation
and a failed transition must give distinct answers. Check that the
request for a storage report cannot substitute for a valid report.

Check [file requests and local zero fills](../../design/elf-placement.md#tk-linux-elf-image-dispatch-001)
separately. Expect only the first two pieces to return file versions
and a ticket. Fill the end of the first page and then the second
page without supplying file data. Reject a stale successor, the
wrong backing page, a second change before confirmation and a fill
after completion. Check both offers against independent byte lists.

For `test_backing_requests`, the [backing request](../../design/elf-placement.md#tk-linux-elf-image-backing-request-001)
must name the page's first ticket and its most recent receipt
separately. Check the first key through the second read and first
zero fill. A new base needs a new key and no previous receipt.
`test_backing_records` also compares a wrong reservation, slot,
ticket, progress and payload. The [saved comparison](../../step-4-runtime-environments.md#requesting-backing-for-the-next-piece)
leaves both compiled answers for that method open.

For `test_write_sequence`, use the [pending write](../../design/elf-placement.md#tk-linux-elf-image-write-001)
for two reads followed by two zero fills. Return only the observed
record at each confirmation. Reject the same bytes under the wrong
ticket and different bytes under the right ticket. Check permissions
and every word at the first fill, then require a fresh inventory.
See the [comparison limits](../../step-4-runtime-environments.md#keeping-the-file-request-through-confirmation).

For `test_inventory_request` and `test_receive_inventory`, compare
[one and two occupied slots](../../step-4-runtime-environments.md#requesting-the-occupied-file-slots)
with the same seven-slot grant. Require the page width and first
ticket from the finished image. Supply the actual [slot records](../../design/elf-placement.md#tk-linux-elf-image-inventory-001)
and verify that a missing, extra or changed observation blocks delivery.

Compare the [complete inventory](../../step-4-elf-interpreter.md#checking-every-private-page-at-handoff)
against two independent observations. A short page budget must
prevent admission. Check the first page again after confirming the
second. Change a stored byte, a padding byte and the last ticket
without changing the segment row or the final receipt. Expect no
proposal, stack window or copies on failure.

For the [remaining supply](../../step-4-elf-interpreter.md#passing-the-remaining-capacity-to-the-stack),
compare a grant of seven slots and ten tickets with an exact grant
of two slots and four tickets. Both use the same two pages and four
pieces. Check the first unused ticket even on a zero fill. An invalid
image must withhold the remaining supply. Verify that only successful
delivery returns the [versions and rows](../../design/elf-placement.md#tk-linux-elf-image-layout-001).

For the [slot observation](../../design/elf-placement.md#tk-linux-elf-image-slot-001),
expect slot zero for the first three pieces and slot one for the
last. Keep the first ticket at 21. Change the slot, ticket or owner
without changing the original page reply. Each mismatch must
discard the construction.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_elf_image.py -f -v \
  ElfImage.test_backing_requests ElfImage.test_dispatch ElfImage.test_steps ElfImage.test_supply ElfImage.test_slots \
  ElfImage.test_inventory ElfImage.test_snapshot ElfImage.test_ownership
```

## Check mounted file placement

Review the [paired caller](test_mounted_interpreter.py) and [read-only
fields](test_elf_loads.py). The placement case adds the portable
load policy to the [five-window comparison](#check-both-mounted-file-tables).
Compare the [file identities, zero tail and absent startup](../../step-4-elf-interpreter.md#placing-both-mounted-files).
Expect the startup owner check to preserve both versions from the
decoded tables. Replacing the submitted name with the link destination
keeps the same numeric selection but withholds all current versions.
The proposed positions are integers only.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_mounted_interpreter.py -f -v \
  MountedInterpreter.test_pair MountedInterpreter.test_placement
```

## Check both mounted segment readers

Review the [fixed caller](test_mounted_interpreter.py) and the modules
used for [placement](#check-mounted-file-placement). The contents case
uses the same ten modules. It compares five slices of read-only data
and two zero pieces with [separate observations](../../step-4-elf-interpreter.md#checking-both-mounted-segments).
Check the provider identity, offset and count for each request through
the [shared reader](#check-private-reader-selection). Both zero pieces
pass through the same interface and issue no storage request.
Compare the startup and format owners' version lists on both sides
of each of the seven tickets, on a caller change and after release.
All inputs are constants in the caller.
There is no guest, page installation or third-party program.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_mounted_interpreter.py -f -v \
  MountedInterpreter.test_contents MountedInterpreter.test_pair MountedInterpreter.test_placement
```

## Check the complete set of files

Review the [direct and paired cases](test_elf_loads.py). Both use
the format reader, interpreter selection and immutable file modules.
Check the [ordered versions and failed observations](../../step-4-elf-interpreter.md#checking-the-complete-set-of-files)
over fixed, non-executable metadata. The two controls check the
individual readers.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_elf_loads.py -f -v \
  ElfLoads.test_direct_set ElfLoads.test_paired_set ElfLoads.test_owner ElfLoads.test_two_files
```

For the [current reader checks](../../step-4-elf-interpreter.md#rechecking-both-readers)
use the same three modules. Check the original spelling, caller and
description. The [storage case](../../step-4-elf-interpreter.md#confirming-storage-before-returning-load-inputs)
supplies fixed version lists. Compare both inputs and their absence
on disagreement. The [direct ext4 case](#check-elf-inspection-on-ext4)
derives its list from a storage grant.
Compare the [mounted sequence](#check-both-mounted-segment-readers)
separately for the request and response checks.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_elf_loads.py -f -v \
  ElfLoads.test_backing ElfLoads.test_direct_reader ElfLoads.test_paired_readers
```

## Check file and memory intervals

Review the [numeric cases](test_elf_loads.py), [hosted comparison](published_directory.py)
and [interval policy](../../kernel/policy/elf-loads.t). The reader cases
also use the [native format reader](../../kernel/arch/x86_64/linux/elf64-programs.t),
[interpreter selection](../../kernel/policy/elf-interpreter.t)
and [file owner](../../kernel/vfs/immutable-file.t). Their invented
tables describe data only. The BusyBox case takes numbers from the
[recorded intervals](../../knowledge/x86_64/static-busybox-launch.md)
and [auxiliary vector](../../kernel/arch/x86_64/policy/exec-auxiliary.t).
The runner compiles, checks and runs only the hosted comparison.
It never opens the BusyBox binary, maps the described segments or
starts a guest.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_elf_loads.py -f -v \
  ElfLoads.test_fields ElfLoads.test_owner ElfLoads.test_two_files \
  ElfLoads.test_intervals ElfLoads.test_bounds ElfLoads.test_widths \
  ElfLoads.test_alignment ElfLoads.test_order ElfLoads.test_limits \
  ElfLoads.test_metadata ElfLoads.test_span ElfLoads.test_entry \
  ElfLoads.test_translation ElfLoads.test_zero_address ElfLoads.test_layout \
  ElfLoads.test_direct ElfLoads.test_recorded_intervals
```

Check all seventeen results. Require the first rejected row even
when later rows are valid. A zero-byte file interval can supply a
nonempty zero tail. The last translation of the table's first byte
must carry its own coverage answer. Neither missing coverage nor a
valid address of zero means that the reader should fetch more bytes.
The two-file case must lose the interpreter input after release.
Stop at these observations. The [scope and remaining checks](../../step-4-elf-interpreter.md#checking-load-intervals)
include the distinction between declared spans and actual placement.

## Check reader identity before decoding

The [pending inspection cases](test_elf_paired_inspection.py)
check the approval and idle keys at the first metadata request
and again before [each read](../../step-4-elf-interpreter.md#checking-the-five-metadata-requests-against-the-readers).
Compare two descriptions of the same object and a changed caller.
The [completed reader controls](test_elf_loads.py) must still
require the [accepted tables](../../step-4-elf-interpreter.md#checking-reader-identities-before-the-first-metadata-read).

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_elf_paired_inspection.py -f -v \
  PairedInspection.test_metadata_reads PairedInspection.test_map_versions \
  PairedInspection.test_pair PairedInspection.test_alias
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_elf_loads.py -f -v \
  ElfLoads.test_direct_reader ElfLoads.test_paired_readers
```

## Check the main inspection

Review the [transaction cases](test_elf_inspection.py), [header](test_elf_files.py)
and [row](test_elf_interpreter.py) as fixed data. The caller stages
only the x86-64 program reader and interpreter selection policy.
Check the [phase transitions and overlapping windows](../../step-4-elf-interpreter.md#keeping-the-main-inspection-together)
against the original ticket and the complete byte list.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_elf_inspection.py -f -v \
  ElfInspection.test_direct ElfInspection.test_policy ElfInspection.test_errors \
  ElfInspection.test_prefix_overlap ElfInspection.test_table_overlap ElfInspection.test_inside_table
```

## Check the paired inspection

Review the [paired cases](test_elf_paired_inspection.py) and the
[main inspection setup](test_elf_inspection.py). Only the x86-64
metadata reader and interpreter selection policy are staged.
Check the [two names, two approvals and overlapping header](../../step-4-elf-interpreter.md#continuing-inspection-with-the-interpreter)
with the fixed decisions and byte lists.
In the [same-object cases](../../step-4-elf-interpreter.md#checking-two-descriptions-of-one-object),
check the last byte of the table and a byte after the first NUL
in the raw name. The prefix contains neither byte.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_elf_paired_inspection.py -f -v \
  PairedInspection.test_alias PairedInspection.test_alias_name PairedInspection.test_pair \
  PairedInspection.test_attach PairedInspection.test_reports PairedInspection.test_overlap
```

## Check the main prefix and file types

Review the [fixed inputs](test_elf_files.py), [table fixtures](test_program_records.py)
and [hosted comparison](published_directory.py). The three Topal modules
are the [native format reader](../../kernel/arch/x86_64/linux/elf64-programs.t),
[interpreter selection](../../kernel/policy/elf-interpreter.t)
and [immutable file owner](../../kernel/vfs/immutable-file.t).
Header fields, names, contents, policy decisions and file support
are invented. The rows contain no load segments or code. Keep the
fixtures as data. No input file is selected from the host or guest.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_elf_files.py -f -v \
  ElfFiles.test_interpreted ElfFiles.test_interpreter_type ElfFiles.test_interpreter_support \
  ElfFiles.test_interpreter_profile ElfFiles.test_single ElfFiles.test_position \
  ElfFiles.test_overlap ElfFiles.test_profile ElfFiles.test_handler \
  ElfFiles.test_policy ElfFiles.test_support ElfFiles.test_order \
  ElfFiles.test_short ElfFiles.test_invalid ElfFiles.test_errors \
  ElfFiles.test_empty ElfFiles.test_prefix ElfFiles.test_binding
```

Check all eighteen named results. The first case must retain both
entry values and the original table position. A later missing
reference withholds a new pair. A bad interpreter type still permits
the earlier interpreter table request. For the main file, check
the [order of evidence](../../design/elf-files.md) before comparing
the table. An unknown policy result, a refusal and a format decline
have different meanings. The short case also checks a field whose
high byte was absent. Live access decisions and mappings remain open.

## Check the main and interpreter records together

Review the [fixed records](test_program_records.py) and [hosted
comparison](published_directory.py) first. Each case stages the
[reader](../../kernel/arch/x86_64/linux/elf64-programs.t), [selection
policy](../../kernel/policy/elf-interpreter.t) and [immutable owner](../../kernel/vfs/immutable-file.t).
The first also stages the [namespace](../../kernel/vfs/namespace.t).
All names, flags, file contents and decisions are synthetic. No sample
contains program code or loadable segments. The examples only
compare Topal values. They create no mappings or guest images.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_program_records.py -f -v \
  ProgramRecords.test_from_namespace ProgramRecords.test_direct ProgramRecords.test_named \
  ProgramRecords.test_windows ProgramRecords.test_window_fields ProgramRecords.test_stack \
  ProgramRecords.test_default ProgramRecords.test_stack_limit ProgramRecords.test_matching \
  ProgramRecords.test_order ProgramRecords.test_direct_tables ProgramRecords.test_pair \
  ProgramRecords.test_pair_binding ProgramRecords.test_stack_profile ProgramRecords.test_direct_profile
```

Check all fifteen results. The first example follows two links and
returns the 112 main table bytes, 64 interpreter header bytes and 56
interpreter table bytes. The [main file](../../design/program-records.md)
determines the stack declaration. An unsupported request cannot
publish tables. Changing any window field must withhold the result.
Check that a released interpreter cannot supply a current selection.
Stop at the first discrepancy. These checks cover no live policy,
mapping or launch.

## Check the interpreter table

Review the [table cases](test_interpreter_table.py) and the [shared
file preparation](test_interpreter_header.py). Each case stages the
[reader](../../kernel/arch/x86_64/linux/elf64-programs.t), [selection
policy](../../kernel/policy/elf-interpreter.t) and [file owner](../../kernel/vfs/immutable-file.t)
in the [hosted comparison](published_directory.py). The names and
metadata are fixed values. Only the fields for this decision are set.
The samples have no image type, code or loadable segments. They stay
as data inside the comparison. No guest or executable input is needed.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_interpreter_table.py -f -v \
  InterpreterTable.test_table InterpreterTable.test_truncated InterpreterTable.test_io \
  InterpreterTable.test_binding InterpreterTable.test_request InterpreterTable.test_order \
  InterpreterTable.test_header_failure InterpreterTable.test_machine InterpreterTable.test_entries \
  InterpreterTable.test_width InterpreterTable.test_empty InterpreterTable.test_maximum
```

Check all twelve names. The [first example](../../design/interpreter-file.md#tk-x64-elf-interpreter-table-001)
returns two rows from offset 72 on description 42. A failed table read
must give `-80`. A stale observation must leave the decision open.
The maximum case checks request arithmetic only. Stop at the first
difference. Success here leaves later process and mapping policy open.

## Check the retained interpreter file

Use only the [fixed file examples](test_retained_file.py) and
[header examples](test_interpreter_header.py). Review the [comparison
helper](published_directory.py) and its selected sources first.
The first command stages only the [immutable owner](../../kernel/vfs/immutable-file.t).
Each test creates ordinary hosted Topal comparisons in a fresh directory.
All file contents, names, references and expected results are invented
values. These checks need no guest, filesystem image or application binary.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_retained_file.py -f -v \
  RetainedFile.test_release RetainedFile.test_origin RetainedFile.test_same_object \
  RetainedFile.test_backing RetainedFile.test_windows
```

Check all five results. A closed original reference cannot acquire the
second file. A live alias can. Releasing the second file must remove
its bytes from later observations and preserve the original position.

The next command adds the [x86-64 reader](../../kernel/arch/x86_64/linux/elf64-programs.t)
and [selection policy](../../kernel/policy/elf-interpreter.t).
The first case also uses the [namespace](../../kernel/vfs/namespace.t)
and its two symbolic names. The other cases supply fixed lookup
answers. The samples have no executable identity or program code.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_interpreter_header.py -f -v \
  InterpreterHeader.test_from_lookup InterpreterHeader.test_short InterpreterHeader.test_eof \
  InterpreterHeader.test_longer InterpreterHeader.test_acquisition \
  InterpreterHeader.test_reply InterpreterHeader.test_errors
```

Expect seven results. Compare the full [request and response](../../design/interpreter-file.md).
The first case uses description 42 and returns 64 bytes from zero.
An ordinary read through description 41 must still return `/l` from
offset 120. An observed EOF yields a short-read error. A missing
observation leaves the result unknown. Stop on the first difference.
These cases cannot establish format acceptance or actual file rights.

## Check local paths and interpreter lookup

Read the [search cases](test_path_search.py), [interpreter cases](test_interpreter_lookup.py)
and [comparison helper](published_directory.py) first. Use only the
invented tree, byte strings and access reports. No name in these
examples refers to a host file. The second check adds the [interpreter
reader](../../kernel/arch/x86_64/linux/elf64-programs.t) and [selection
policy](../../kernel/policy/elf-interpreter.t) to the [namespace](../../kernel/vfs/namespace.t).
Its first case uses the [immutable owner](../../kernel/vfs/immutable-file.t)
with filler, table metadata and a name. The sample contains no program.
Both checks build ordinary hosted Topal comparisons.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_path_search.py -f -v \
  PathSearch.test_follow PathSearch.test_components PathSearch.test_order \
  PathSearch.test_search_right PathSearch.test_inventory PathSearch.test_loop \
  PathSearch.test_delegation PathSearch.test_snapshot PathSearch.test_snapshot_checks
```

Check all nine results before continuing. From `/lib`, the name `ld`
selects object 6. The name `/lib64/alias` selects object 5 after two
links. With only one follow available it fails. A delegated path keeps
the remaining budget and the unseen suffix. A missing search decision
must withhold the result. The snapshot cases also check the working
directory. A failed selection can preserve the previous directory.
The new view must withhold its answer in that case.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_interpreter_lookup.py -f -v \
  InterpreterLookup.test_reader InterpreterLookup.test_decision \
  InterpreterLookup.test_binding InterpreterLookup.test_terminal \
  InterpreterLookup.test_empty InterpreterLookup.test_errors InterpreterLookup.test_link_limit
```

Expect seven more results. The [lookup](../../design/interpreter-lookup.md)
must preserve the main file, its version and the original name through
both links. A reported success for a different file must leave the
decision open. The final case returns the local file at 40 follows and
a loop error at 41. Stop at the first discrepancy. These examples
cannot establish live access rights, file retention or program startup.

## Check the interpreter name in program metadata

Review the [fixed records](test_elf_interpreter.py) and the [hosted comparison](published_directory.py).
The [portable selection](../../kernel/policy/elf-interpreter.t)
uses normalized integer fields. The [x86-64 reader](../../kernel/arch/x86_64/linux/elf64-programs.t)
decodes invented table rows. The last six cases also use the
[immutable owner](../../kernel/vfs/immutable-file.t). The sample
contains filler in place of any executable identity and no code.
Keep all names as byte lists. These comparisons build only ordinary
hosted Topal callers. They require no application binary, filesystem
image, path lookup or VM.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_elf_interpreter.py -f -v \
  ElfInterpreter.test_order ElfInterpreter.test_names ElfInterpreter.test_table \
  ElfInterpreter.test_geometry ElfInterpreter.test_multiple ElfInterpreter.test_sizes \
  ElfInterpreter.test_errors ElfInterpreter.test_binding ElfInterpreter.test_evidence \
  ElfInterpreter.test_lookup ElfInterpreter.test_maximum \
  ElfInterpreter.test_reader ElfInterpreter.test_windows \
  ElfInterpreter.test_lifetime ElfInterpreter.test_truncated ElfInterpreter.test_geometry_bytes \
  ElfInterpreter.test_owner
```

Check each of the seventeen names. For the [three reads](../../design/elf-interpreter.md#tk-x64-elf-window-001)
expect 26 bytes from 32, 56 from 64 and four from 120. The pathname
is `abc`. Reading through the other alias must still return `ab` from
120. Altering the generation, closing the reference or returning a
different phase must withhold the result. A short table gives `-8`
and a short name gives `-5`. A missing report leaves both unknown.
The largest table **request** has 1,170 rows. No example constructs
or decodes a table that large.

## Check the auxiliary vector file

The [procfs cases](test_proc_auxv.py) use invented process identities,
access decisions, argument bytes and a fixed startup sample. The expected
bytes come from the [independent pairs](test_exec_startup.py) packed as
little-endian unsigned words. Review [the hosted comparison](published_directory.py)
and [source selection](../../../.agents/skills/topal-debug/references/toolchain.md#review-the-selected-source-files)
first. All paths, offsets and addresses are data. Keep host process
information, actual devices and guest workloads out of this check.

* Encoding and boundaries need only the [auxiliary policy](../../kernel/arch/x86_64/policy/exec-auxiliary.t).
* Names, selection and access use the [Linux binding](../../kernel/linux/boot-namespace.t)
  with a synthetic procfs inventory. The open error case also uses
  the [descriptor table](../../kernel/vfs/descriptors.t) and x86-64
  [descriptor adapter](../../kernel/arch/x86_64/vfs/descriptor-arguments.t).
* The saved record and approved open use the eight [startup modules](#check-the-replacement-startup-records).
  The final two cases add the x86-64 [descriptor](../../kernel/arch/x86_64/vfs/descriptor-arguments.t)
  and [open](../../kernel/arch/x86_64/vfs/open-flags.t) adapters and
  [file owner](../../kernel/vfs/immutable-file.t). They preserve four
  inherited descriptions through the first replacement.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_proc_auxv.py -f -v \
  ProcAuxv.test_encoding ProcAuxv.test_boundaries ProcAuxv.test_saved \
  ProcAuxv.test_names ProcAuxv.test_selection ProcAuxv.test_access \
  ProcAuxv.test_open ProcAuxv.test_open_errors \
  ProcAuxv.test_descriptor ProcAuxv.test_replacement
```

Check all ten names. The two-call control should return 256 bytes
followed by 48 and then zero. Compare [a single read](#check-one-snapshot-read-across-pieces)
separately. The [last case](../../step-4-proc-directory.md#reading-the-saved-auxiliary-vector)
uses an unaligned positional read. The next sequential read must still
start at offset seven. A previous generation's record cannot serve a
new open. No result here establishes access to a live task.

## Check a file with zero reported size

Read [the four comparisons](test_snapshot_file.py) and [file owner](../../kernel/vfs/immutable-file.t).
These callers stage just the file module. Compare the reported length,
readable content and position separately using the fixed bytes `abcdef`.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_snapshot_file.py -f -v \
  SnapshotFile.test_acquisition SnapshotFile.test_seek \
  SnapshotFile.test_partial SnapshotFile.test_receipts
```

Expect four cases. Seeking to the reported end returns zero. Reading at
zero still returns data. When only three bytes fit, expect an offer of
`abc` and require that exact receipt. A failed receipt leaves the next
read at the original position. Ordinary files retain the [full capacity
requirement](../../design/immutable-file-description.md#tk-vfs-immutable-delivery-001).

## Read the ordinary vector across launches

The [ordinary launch reader](test_launch_read.py) supplies synthetic
startup decisions and the [shared inherited table](auxiliary_records.py).
Review the [Linux binding](../../kernel/linux/boot-namespace.t),
[descriptor adapter](../../kernel/arch/x86_64/vfs/descriptor-arguments.t),
[descriptor owner](../../kernel/vfs/descriptors.t) and
[snapshot owner](../../kernel/vfs/immutable-file.t). Only those four
modules enter the [hosted comparison](published_directory.py).
The input starts at an already delegated name. It opens no real
procfs file and supplies no bytes to an actual process.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_launch_read.py -f -v
```

Expect two cases. Confirming only the first piece must preserve the
position for a retry of the full 384 bytes. After a later launch,
descriptor 4 must continue the original read at offset 201. A new
open must reject the old generation's bytes.

## Check one snapshot read across pieces

Review the [fixed inputs](test_snapshot_read.py) and [hosted runner](published_directory.py)
first. Use only synthetic records and expected bytes. The first eight cases
load the [file owner](../../kernel/vfs/immutable-file.t). The next two
use the [slot table](../../kernel/vfs/descriptors.t) and [x86-64 adapter](../../kernel/arch/x86_64/vfs/descriptor-arguments.t).
The target case combines those two modules with the owner.
The last three use the same eleven modules and synthetic open as the
[auxiliary vector descriptor](#check-the-auxiliary-vector-file).
Keep the [failure checks](#check-when-the-comparison-stops) separate.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_snapshot_read.py -f -v \
  SnapshotRead.test_read_size \
  SnapshotRead.test_pieces SnapshotRead.test_prefix SnapshotRead.test_commit \
  SnapshotRead.test_receipts SnapshotRead.test_bounds SnapshotRead.test_status \
  SnapshotRead.test_selection SnapshotRead.test_sizes SnapshotRead.test_binding \
  SnapshotRead.test_target \
  SnapshotRead.test_one_call SnapshotRead.test_positional SnapshotRead.test_missing_piece
```

Check all fourteen names. Compare the offsets, bytes and single result.
Take the file state and the return value from the same
[publication](../../design/immutable-file-description.md#tk-vfs-snapshot-publication-001).
When the target rejects three two-byte pieces, the next successful
two-byte read must still start with `ab`. Refusal and EOF yield different
results even though neither transfers data.
One request should return all 304 bytes in two pieces. A positional
read from one returns 303 and leaves the sequential position at zero.
A missing second receipt must withhold the result. The next complete
request must still start at zero. These checks cover source decisions
and leave actual transfer unverified.

## Check the freestanding read count

The [source comparison](test_snapshot_read.py) above computes fourteen
expected answers by intersecting end positions. The largest numbers
are inputs to arithmetic only. The [file owner](../../kernel/vfs/immutable-file.t)
supplies the same function to the [compiler tests](../../../src/topal-compiler/src/systems_word_count.rs).
Use the approved compiler budget and LLVM tools. The tests verify
the emitted module with output disabled. They do not execute it,
build a guest, or access any process files.

```sh
rtk scripts/run_bounded.py --memory-limit 1455M -- env RUST_MIN_STACK=16777216 CARGO_PROFILE_DEV_DEBUG=0 CARGO_PROFILE_DEV_CODEGEN_UNITS=1024 CARGO_INCREMENTAL=0 CARGO_PROFILE_TEST_DEBUG=0 CARGO_PROFILE_TEST_CODEGEN_UNITS=1024 cargo test --locked -j1 -p topal-compiler --lib -- --exact \
  systems_numeric_library::count::tests::file_read_size_uses_the_complete_owner_source \
  systems_numeric_library::count::tests::exact_difference_and_checked_result \
  systems_numeric_library::count::tests::positive_fact_is_local_to_one_binding_and_branch \
  systems_numeric_library::count::tests::signed_paths_charge_each_operation_and_reject_unproven_lower_bounds \
  systems_numeric_library::count::tests::proof_budget_is_separate_from_runtime_storage \
  systems_numeric_library::count::tests::rejects_wrong_inputs_and_retains_predicate_limits
```

Expect six cases. Check the 384-byte bound for the [read count](../../design/immutable-file-description.md#tk-vfs-read-count-001).
It covers the count alone. Buffer access and all position changes
remain the caller's responsibility.

## Check the procfs link

The [link cases](test_device_tree_link.py) pass every name as a byte
list. Do not query host paths. Review the [caller](published_directory.py),
[profile checks](test_compiled_policy.py) and [fixture](test_firmware_namespace.py).
The empty application directory receives only the caller,
[decoder](../../kernel/firmware/device-tree.t), [Linux binding](../../kernel/linux/boot-namespace.t),
[property index](../../kernel/vfs/firmware-identities.t) and
[namespace](../../kernel/vfs/namespace.t). Both interpreters must agree
with the expected values before the first hosted build. Verify the
[stop conditions](#check-when-the-comparison-stops) before execution.

Start with `DeviceTreeLink.test_follow` alone. Expect object 101 for
the directory with 39 expansions left. Selecting the link itself keeps
all 40. For the boundary tests, each full walk has its own test method
and process deadline. A method that times out leaves its later profiles
and the rest of the batch unverified.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_device_tree_link.py -f -v \
  DeviceTreeLink.test_follow \
  DeviceTreeLink.test_raw_only \
  DeviceTreeLink.test_fortieth_link \
  DeviceTreeLink.test_forty_first_link \
  DeviceTreeLink.test_select_after_forty \
  DeviceTreeLink.test_bindings \
  DeviceTreeLink.test_delegation \
  DeviceTreeLink.test_contents \
  DeviceTreeLink.test_errors
```

The boundary cases return through four parents of the target and
select the link again. The 41st follow must fail, while selecting
its final component without following must work. Confirm the
[individual observations](../../step-4-device-tree.md#following-the-procfs-directory-link)
before interpreting the results as evidence about name resolution.

For a link read, keep all inputs and receipts synthetic.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_device_tree_link.py -f -v \
  DeviceTreeLink.test_readlink \
  DeviceTreeLink.test_receipts \
  DeviceTreeLink.test_readlink_errors
```

The short read should return `/sys` without a trailing zero. Require a
matching access decision for the same owner and component. A confirmed
four-byte copy reports four. The same length with different contents
must give no count. The tests perform no guest transfer.

### Check the x86-64 link results

Review the [five comparisons](test_readlink.py) and the [argument
adapter](../../kernel/arch/x86_64/vfs/descriptor-arguments.t). The first
case needs the adapter alone. The others also use the four modules
reviewed for the procfs link. Each example supplies fixed byte lists,
numbers and synthetic replies. No host paths, addresses or actual copy
faults are needed.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_readlink.py -f -v \
  LinkCall.test_capacity \
  LinkCall.test_admission \
  LinkCall.test_lookups \
  LinkCall.test_delivery \
  LinkCall.test_conflicting_reports
```

Compare the [ABI](../../knowledge/x86_64/abi-and-entry.md#lk-x64-readlink-001--link-read-arguments-and-results)
with the signed low four bytes of each input. A zero capacity must
return −22 even when the name lacks its terminator. For a successful
short read check the count 4 and confirm that changing one byte
withholds the result. A reported copy failure after permission gives
−14. A missing receipt alone cannot establish that error.

### Check opens through the procfs link

Review the [fixed callers](test_link_open.py), the [open modules](#check-immutable-open-results)
and the [procfs fixture](#check-the-procfs-link). These cases build
the mount from a synthetic tree containing an empty property, a
single zero byte and a child directory. The supplied names are lists
of bytes. No file in the host's procfs or sysfs supplies the answer.
Use the [published module checks](#check-the-published-directory-modules)
for source review, directory isolation and output verification.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_link_open.py -f -v \
  LinkOpen.test_final LinkOpen.test_property LinkOpen.test_order LinkOpen.test_budget \
  LinkOpen.test_views LinkOpen.test_delegation LinkOpen.test_priority LinkOpen.test_relative \
  LinkOpen.test_directory LinkOpen.test_openat_property
```

For [the final component](../../design/source-boot-open.md#tk-vfs-open-link-001),
check the normalized mode first. A selected link cannot yield a slot.
With a trailing slash, check the remaining allowance and compare
the listing with the expected rows for the canonical path. Below the
link, check the metadata before reading the backing. A missing index
must leave slot 1 available. For a relative lookup verify which slot
was queried in the original table. In `test_openat_property` check
the dot row against the retained directory listing. The relative open
should start at object 101 with a fresh allowance. Reading the property
must leave the directory at entry 2. Leave mount publication, access
rights and guest delivery to their owners.

For [delegated names](../../design/source-boot-open.md#tk-vfs-open-delegation-001),
check the proposed description separately from the directory object.
`/proc/` gives owner 7 with no suffix. After one link expansion, the
other example gives owner 6 with `item//../device-tree` unchanged.
Check the three decisions in order (write, directory, follow), then
the remaining count. Neither result can commit a slot here.

### Check metadata through the procfs link

Review the [selection tests](test_stat_link.py) and [mounted records](test_mounted_stat.py)
with the [published module setup](#check-the-published-directory-modules).
The programs reuse the [synthetic mount](#check-the-procfs-link),
[open owners](#check-opens-through-the-procfs-link) and
[stat delivery](#check-stat-delivery). They supply fixed directory
entries, descriptor responses, filesystem identities and times.
The host filesystem and clock cannot provide expected answers.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_stat_link.py -f -v \
  LinkStat.test_selectors LinkStat.test_names LinkStat.test_components \
  LinkStat.test_limits LinkStat.test_delegation LinkStat.test_relative LinkStat.test_empty
```

Check that all seven names appear in the report. Compare the selected
owner and remaining traversals before interpreting the error. A
selected link keeps all 40 traversals. Both `stat` of the link
and `lstat` with a trailing slash reach object 101 with 39 left.
A descriptor base needs a slot for a relative or admitted empty
name. Absolute paths and cwd selection skip that request. For a suffix
delegated after traversal, check the exact separators, final follow
choice and remaining allowance in the same response.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_mounted_stat.py -f -v \
  MountedStat.test_owners MountedStat.test_times MountedStat.test_owner_rejections \
  MountedStat.test_invalid_fields MountedStat.test_delivery \
  MountedStat.test_records MountedStat.test_path_and_description
```

Check all seven cases. Compare the [LP64 fields](../../knowledge/x86_64/abi-and-entry.md#lk-x64-stat-layout-001--native-stat-records)
with the independent little-endian layout, including both words of
each time. The differing receipt in `test_delivery` changes only the
modification time's nanoseconds at offset 96. It must yield no result.
For `test_path_and_description` compare both records and check the
second read still starts at EOF. These are [hosted observations](../../step-4-device-tree.md#observing-the-link-and-its-target).
They cannot establish a live mount or writable guest storage.

### Check the working directory through the procfs link

Read [the eight cases](test_link_cwd.py), the [working directory calls](#check-working-directory-calls)
and the [published module setup](#check-the-published-directory-modules).
The descriptor case adds the existing open policy, descriptor,
directory and record modules. All pathnames are lists of bytes.
The callers use a synthetic tree, supplied decisions and fixed sizes.
The programs never use those bytes as host paths. The harness writes
its own temporary sources and hosted outputs in the repository cache.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_link_cwd.py -f -v \
  LinkCwd.test_physical LinkCwd.test_permission LinkCwd.test_relative LinkCwd.test_errors \
  LinkCwd.test_views LinkCwd.test_copy_priority LinkCwd.test_delegation LinkCwd.test_descriptor
```

Compare the permission target with the observed dot entry. Both must
identify directory 101. Check the [physical name](../../design/source-namespace.md#tk-vfs-cwd-link-001)
before its length. It takes 30 bytes with the terminator. Returning the
shorter procfs name cannot confirm delivery. A mismatched view must
give no target even when it contains the same directory number.

## Check the raw boot file

The [raw file tests](test_boot_fdt.py) use invented bytes and the
fixed [board](../../labs/qemu/x86_64/device-tree/board.dts). All names,
including `/sys/firmware/fdt`, are inputs to the Topal namespace.
Never read the host's firmware or pass a capture as caller source.

Review [the fixture comparison](test_firmware_files.py), the
[byte builder](test_compiled_policy.py) and the [published caller](published_directory.py)
before running. Set `DTC` to the installed Device Tree compiler if
it is outside `PATH`. First check that the compiled board agrees
byte for byte with the fixed input. Stop if that comparison fails
or the dependency is missing.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- env DTC="${DTC:-dtc}" python3 -B linux-kernel/tools/device-tree/test_firmware_files.py -f -v FileFixture.test_board_identity
```

The next caller always selects the [decoder](../../kernel/firmware/device-tree.t)
and [raw file binding](../../kernel/linux/boot-fdt.t). View checks add
the [boot rows](../../kernel/linux/boot-namespace.t) and
[namespace](../../kernel/vfs/namespace.t). `test_raw_only` also uses the
[file owner](../../kernel/vfs/immutable-file.t). `test_alongside_properties`
adds the [property index](../../kernel/vfs/firmware-identities.t).

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_boot_fdt.py -f -v \
  BootFdt.test_checksum \
  BootFdt.test_reference_required \
  BootFdt.test_integrity_and_structure \
  BootFdt.test_raw_only \
  BootFdt.test_denied_or_mismatched_reads \
  BootFdt.test_unavailable_or_conflicting_file \
  BootFdt.test_alongside_properties \
  BootFdt.test_board
```

Expect eight cases. Start a discrepancy with the checksum of the
nine ASCII digits `123456789`, which must be `0x0376e6e7`. Then check
the declared length, boot reference, object, permission decision and
actual bytes in that order. The board file must have 546 bytes and
mode `0400`. See the [limits of these observations](../../step-4-device-tree.md#reading-the-raw-boot-file).

## Check a property file

The [file tests](test_firmware_files.py) read the immutable tree and
exercise the [file service](../../design/device-tree-files.md). Review
the [board](../../labs/qemu/x86_64/device-tree/board.dts) and the
[hosted comparison](test_compiled_policy.py) first. Use the same
interpreter and compiler builds as for the [hosted checks](#compare-the-hosted-compiler-and-interpreter).
Set `DTC` to an installed Device Tree compiler if needed.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- env DTC="${DTC:-dtc}" python3 -B linux-kernel/tools/device-tree/test_firmware_files.py -v FileFixture.test_board_identity FirmwareFiles
```

For a discrepancy, select `FirmwareFiles.test_intervals` alone to check
the slice of an already resolved property. Use
`FirmwareFiles.test_present_and_missing` to include wire decoding and
lookup. Inspect the first different owner, name or byte. Empty content
is valid for a flag. A missing file has no size at all.
The [board results](../../step-4-device-tree.md#reading-the-system-tree-as-files)
include unit addresses, binary values, aliases and terminating zeros.
Only fixed, reviewed bytes are used as source literals. Neither a live
firmware path nor a guest is needed.

## Check directory listings

Review the same fixtures and the `BytesComparison.bind_bytes` helper in
[test_compiled_policy.py](test_compiled_policy.py). It builds typed lists
from the fixed fixture. The board test uses the same bytes checked by
`FileFixture.test_board_identity`. Output from `dtc` stays in the data
comparison.

For a timeout, first identify the stage and check the
[hosted timeout guidance](../../../.agents/skills/topal-debug/references/toolchain.md#hosted-test-timeouts).
Use `FirmwareDirectories.test_typed_and_decimal_input` for a small control.
It checks the complete decoded trees before the two listings. It cannot
establish why a larger test timed out.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_firmware_files.py -v FirmwareDirectories.test_typed_and_decimal_input FirmwareDirectories.test_entries_and_failures FirmwareDirectories.test_listing_rejects_a_late_conflict_or_invalid_name FirmwareDirectories.test_board_listing_and_each_lookup
```

Compare the first differing row with its separate lookup and the
[expected board entries](../../step-4-device-tree.md#listing-system-tree-directories).
A child row names the child offset. A file row names the owner and
includes a length, even for an empty flag. If a valid prefix appears
before a conflict, the whole listing must fail. These checks use no
mounted filesystem and provide no evidence about native directory cookies.

## Check the cursor with synthetic record sizes

Review the [cursor checks](test_directory_cursor.py) and the same hosted
comparison helper. The [VFS policy](../../kernel/vfs/directory.t) accepts
integer widths, an index and two byte limits. The tests supply the
transfer outcome. They use the board names only to compute sizes.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_directory_cursor.py -f -v DirectoryCursor.test_complete_records DirectoryCursor.test_resume_after_rejection DirectoryCursor.test_invalid_input_and_eof DirectoryCursor.test_exact_widths DirectoryCursor.test_board_boundaries
```

Start with `DirectoryCursor.test_complete_records` for one prefix.
Compare its first index, exclusive end and byte count before looking
at the returned position. Use `DirectoryCursor.test_resume_after_rejection`
for a sequence. It should retain index 1 after the rejected transfer,
then advance to 2 on retry. The [boundary comparison](../../step-4-device-tree.md#reading-directory-entries-in-parts)
checks each capacity separately without performing a filesystem operation.

## Check x86-64 directory records

Review the [record comparisons](test_dirent64.py), the [cursor](../../kernel/vfs/directory.t)
and the [target encoder](../../kernel/arch/x86_64/vfs/dirent64.t).
The hosted harness builds ordinary applications from those sources and
fixed synthetic metadata. It compares all bytes with independently packed
Python records. No firmware or directory syscall is needed for the input.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_dirent64.py -v Dirent64.test_record_span Dirent64.test_alignment_and_limits Dirent64.test_bad_rows Dirent64.test_nonbytes_and_spans Dirent64.test_board_records Dirent64.test_cursor_to_encoder
```

For a size mismatch start with `Dirent64.test_record_span`. The two
names have lengths four and five. The record sizes must be 24 and 32.
Inspect the cookie separately from the length. Use
`Dirent64.test_cursor_to_encoder` to check the selected range when the
request or staging capacity limits the result. The [layout checks](../../step-4-device-tree.md#encoding-x86-64-directory-records)
include signed cookies, raw name bytes and all padding lengths.

## Check a listing through to the target bytes

Review the [object tests](test_firmware_directory.py),
[published module runner](published_directory.py) and
[Linux binding](../../kernel/linux/firmware-directory.t). The combined
comparison calls the separate firmware, VFS, binding and x86-64 encoder
modules in one hosted application. It uses no guest or live directory
input. Use the same bounded runner as the [record checks](#check-x86-64-directory-records).

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_firmware_directory.py -v FirmwareObjects.test_dot_entries_and_flag FirmwareObjects.test_refused_bindings FirmwareObjects.test_decoded_listing_to_records
```

If only the combined check fails, compare the listing and the supplied
identities first. The root offset is 4 and `port@2` is at 40. Changing
that target to 44 in the metadata must reject even a request that
would return only the two dot entries. If identities agree, compare the
[expected record boundaries](../../step-4-device-tree.md#binding-a-decoded-directory-to-records)
and each record's final cookie. A passing combined test leaves access
and guest delivery unverified.

## Check identities across directories

Review the [three comparisons](test_firmware_identities.py), their
[hosted runner](test_compiled_policy.py) and the [VFS index](../../kernel/vfs/firmware-identities.t).
The inputs are the hand-written board constants and one synthetic tree.
The checks need only the [hosted tools](#compare-the-hosted-compiler-and-interpreter).

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_firmware_identities.py -v FirmwareIdentities.test_reservation FirmwareIdentities.test_board FirmwareIdentities.test_decoded_listing
```

Compare the [expected rows](../../step-4-device-tree.md#stable-identities-across-directories)
by name and owner. If `port@2` and its own `.` disagree, check the single
reservation and decoded node order before the Linux binding. If only a
property differs, compare its owner and exact key. Repeated names in
different directories can have different inode numbers. A successful
comparison says nothing about authorization or a live mount.

## Check the published directory modules

Review the [selected methods](test_published_directory.py),
[module setup and input checks](published_directory.py) and
the [hosted runner](test_compiled_policy.py). For a question about input
selection, these three methods use temporary source, synthetic metadata
and mocks. They require no compiler or application execution.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_published_directory.py -v PublishedDirectory.test_module_declaration PublishedDirectory.test_fixture_order PublishedDirectory.test_metadata_before_execution
```

An unexpected declaration must stop the copy. A duplicate or reversed
fixture list must stop before staging. Missing or inconsistent compiler
metadata must leave the launch mock untouched. The ordered control calls
the mock once.

For comparison with tool output, use the
[hosted tools](#compare-the-hosted-compiler-and-interpreter) built for
this revision. The fixture stages unchanged source modules and uses
fixed application data. It needs no guest or DTB file.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_published_directory.py -v PublishedDirectory.test_record_module PublishedDirectory.test_private_helper PublishedDirectory.test_snapshot_modules PublishedDirectory.test_published_page
```

Follow
[published functions and build inputs](../../../.agents/skills/topal-debug/references/toolchain.md#published-functions-and-build-inputs).
Check the target, optimization level, caller digest and ordered dependency
names and digests before interpreting a byte difference. If the private
helper is visible, check the module boundary. If the rows match, compare
the page split against the [expected results](../../step-4-device-tree.md#published-directory-modules).

## Check a continuation cookie

Review the two [cookie comparisons](test_published_directory.py), the
[VFS lookup](../../kernel/vfs/directory.t) and the [hosted setup](#check-the-published-directory-modules).
The methods use fixed values and the same compiler input checks.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_published_directory.py -v PublishedDirectory.test_cookie_positions PublishedDirectory.test_cookie_pages
```

Check the [position table](../../step-4-device-tree.md#resuming-a-directory-by-cookie)
first. In this example, 301 selects index 3 after 72 bytes. If that lookup
passes, compare the emitted cookie with the final record of the first page
and check the exact names returned on the second. A duplicate in the last
row must prevent a result even when the first request ends before that row.

## Check a shared directory position

Review the [three methods](test_published_directory.py) and the
[hosted setup](#check-the-published-directory-modules). These cases
use fixed widths, reference numbers and transfer outcomes. They exercise
only the public [directory functions](../../kernel/vfs/directory.t).

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_published_directory.py -v PublishedDirectory.test_directory_open PublishedDirectory.test_shared_position PublishedDirectory.test_reference_lifetime
```

Compare each reply with the [position sequence](../../step-4-device-tree.md#sharing-a-directory-position).
If a new reference starts at zero, compare the description identity first.
If a refused read appears to have advanced the position, check the next
successful span through the surviving reference. Its first index must be
3. Check that the last close returns an inactive state and every later
attempt leaves it inactive.

## Check the encoded pages across aliases

Review the [seven cases](test_directory_transfer.py) and the
[module runner](published_directory.py). They use the
[hosted setup](#check-the-published-directory-modules) on fixed inputs
with a simulated receiver. They never open a host or guest directory
as the subject of a test.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_directory_transfer.py -v DirectoryTransfer.test_completion DirectoryTransfer.test_wrong_counts DirectoryTransfer.test_changed_description DirectoryTransfer.test_no_span DirectoryTransfer.test_root DirectoryTransfer.test_bin DirectoryTransfer.test_device_tree
```

Compare the [selected spans and bytes](../../step-4-device-tree.md#encoding-pages-across-aliases)
before interpreting the completion. For a directory with widths 24, 24
and 32, a request for 79 bytes must select just 48. A confirmation of
24 leaves the cursor at zero even though a single record fits. A later
confirmation of the entire 48 moves the cursor to two. For a different
result, check the reference, starting position and retained widths before
checking the target layout.

## Check the numeric decisions

Review the [hosted case](test_directory_transfer.py), the [module runner](published_directory.py)
and the [compiler tests](../../../src/topal-compiler/src/systems_word_predicate.rs).
Use the [hosted setup](#check-the-published-directory-modules) first.
The first check exercises 15 fixed expressions. The second uses the same
source in memory, checks acceptance and rejection, and passes generated
LLVM to the verifier with output disabled. It leaves guest execution open.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_directory_transfer.py -v DirectoryTransfer.test_numeric_decisions
rtk scripts/run_bounded.py --memory-limit 1455M -- env RUST_MIN_STACK=16777216 CARGO_PROFILE_DEV_DEBUG=0 CARGO_PROFILE_DEV_CODEGEN_UNITS=1024 CARGO_INCREMENTAL=0 CARGO_PROFILE_TEST_DEBUG=0 CARGO_PROFILE_TEST_CODEGEN_UNITS=1024 cargo test --locked -j1 -p topal-compiler --lib -- --exact systems_numeric_library::predicate::tests::directory_predicates_use_the_full_domain_and_ordered_arguments systems_numeric_library::predicate::tests::uses_declared_types_and_the_whole_reachable_closure systems_numeric_library::predicate::tests::refuses_unsupported_inputs_before_emission
```

Expect one Python test and three Rust tests. Compare the [bounds](../../step-4-device-tree.md#checking-two-decisions-before-kernel-integration)
to the declared input domain, including the carry bit in a sum. For a
rejection, [isolate the failed compiler decision](../../../.agents/skills/topal-debug/references/toolchain.md#isolate-a-systems-compiler-decision).

## Check a complete directory scan

Review the two [published calls](test_directory_transfer.py) and the
[hosted setup](#check-the-published-directory-modules). The [cursor test](test_directory_cursor.py)
uses [independent record sizes](test_dirent64.py) for the board names.
The [compiler tests](../../../src/topal-compiler/src/systems_directory_window_tests.rs)
check the pure source and its generated LLVM. The verifier reads the
module from standard input with output disabled.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_directory_transfer.py -v DirectoryTransfer.test_window DirectoryTransfer.test_window_extent
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_directory_cursor.py -f -v DirectoryCursor.test_aligned_boundaries
rtk scripts/run_bounded.py --memory-limit 1455M -- env RUST_MIN_STACK=16777216 CARGO_PROFILE_DEV_DEBUG=0 CARGO_PROFILE_DEV_CODEGEN_UNITS=1024 CARGO_INCREMENTAL=0 CARGO_PROFILE_TEST_DEBUG=0 CARGO_PROFILE_TEST_CODEGEN_UNITS=1024 cargo test --locked -j1 -p topal-compiler --lib -- --exact systems_numeric_library::window::tests::accounts_for_every_width_and_retains_the_ordered_fold systems_numeric_library::window::tests::adapter_links_only_the_requested_prefix_in_order systems_numeric_library::window::tests::refuses_missing_folds_and_unrepresentable_results systems_numeric_library::window::tests::ordinary_numeric_policies_keep_their_existing_subset systems_numeric_library::window::tests::proof_budget_is_distinct_from_the_invocation_limit
```

Expect three Python and five Rust tests. Check all fields against the
[decision table](../../design/directory-cursor.md#tk-vfs-directory-window-001)
and compare [storage bounds](../../step-4-device-tree.md#checking-a-complete-directory-scan)
separately. A successful hosted read beyond the adapter capacity is
evidence for the ordinary source only.

## Check the returned page

Review the [four owner tests](test_directory_transfer.py) and the
[hosted setup](#check-the-published-directory-modules). The caller uses
the public Topal functions on fixed lists. It also supplies synthetic
responses, including a missing response, to check refusal independently.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_directory_transfer.py -v DirectoryTransfer.test_window_owner DirectoryTransfer.test_window_stale DirectoryTransfer.test_window_rejections DirectoryTransfer.test_window_transport
```

Compare the [owner results](../../step-4-device-tree.md#checking-the-returned-page)
before looking at the [encoded bytes](#check-the-encoded-pages-across-aliases).
For a mismatch, check the saved widths and index, the exact sum, then
whether one more record would fit. An absent span alone is ambiguous.
Inspect the completion reply and compare the state before and after the
attempt. The hosted receiver simulates delivery.

## Check the retained listing

Review the two [listing tests](test_directory_transfer.py) and the
[hosted setup](#check-the-published-directory-modules). Both use fixed
rows and the public VFS and x86-64 modules. The first changes one field
in an entry outside the first page. The second includes a mismatched
width outside the selected span.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_directory_transfer.py -v DirectoryTransfer.test_retained_rows DirectoryTransfer.test_listing_validation
```

Check the [three observations](../../step-4-device-tree.md#retaining-the-directory-listing)
separately. A stale response must fail, staging an earlier preparation
must produce no rows, and its completion must leave the entire listing
available for a fresh read. Compare that read with the independently
packed bytes. Use the [alias checks](#check-the-encoded-pages-across-aliases)
for the same path on the synthetic Device Tree.

## Check the boot namespace

Review the [namespace cases](test_namespace.py), [transfer cases](test_directory_transfer.py)
and [hosted module setup](#check-the-published-directory-modules).
The paths below are byte lists supplied to Topal. None selects an actual
host or guest file. The runner checks the source, dependencies, target
and optimization level before running each hosted build.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_namespace.py -v Namespace.test_components Namespace.test_delegation Namespace.test_name_errors Namespace.test_component_limits Namespace.test_invalid_tree Namespace.test_nonstandard_tree Namespace.test_metadata Namespace.test_listing
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_directory_transfer.py -v DirectoryTransfer.test_root DirectoryTransfer.test_root_with_tmp DirectoryTransfer.test_bin DirectoryTransfer.test_absent_listing DirectoryTransfer.test_device_tree
```

Expect eight namespace and five transfer tests. Compare the
[two root views](../../step-4-source-namespace.md#data-flow) before
interpreting different counts. Check the selected object, its parent,
metadata and ordered children before comparing widths and bytes. A
delegated path keeps the remaining bytes for the next service.

## Check the system tree by path

Review the [fixed inputs and expectations](test_firmware_namespace.py),
[alias transfer](test_directory_transfer.py) and [hosted module setup](#check-the-published-directory-modules).
The test passes path bytes to the Topal namespace. It uses no files
from the host's system tree. For a lookup discrepancy select just
`FirmwareNamespace.test_paths` first. To compare the complete view,
use the following seven cases and two transfer checks.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_firmware_namespace.py -v FirmwareNamespace.test_paths FirmwareNamespace.test_metadata_and_children FirmwareNamespace.test_reads FirmwareNamespace.test_nested_properties FirmwareNamespace.test_inconsistent_metadata FirmwareNamespace.test_rejected_view FirmwareNamespace.test_conflicting_names
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_directory_transfer.py -v DirectoryTransfer.test_mounted_device_tree DirectoryTransfer.test_device_tree
```

Compare [objects and bytes](../../step-4-source-namespace.md#reading-the-system-tree)
before looking at the encoded records. A `TreeUnavailable` result
instead of `TreeConflict` means the example failed before it could
test the naming conflict. Check the decoder's separate rules for node
names and property keys. For example, `port@2` is a valid node name
but the property key cannot contain `@`. The conflict fixture uses
`clock` for both entries. None of these checks exercises live sysfs,
the procfs link, permissions or a guest application.

## Check reads through file aliases

Review the [fixed read sequences](test_immutable_file.py) and the
[hosted runner](#check-the-published-directory-modules). The receiver
is a supplied count or a refusal. The cases pass ordinary Topal values
and never open the named system tree on the host. For a position
discrepancy start with `ImmutableFile.test_positions` alone.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_immutable_file.py -v ImmutableFile.test_positions ImmutableFile.test_intervals ImmutableFile.test_quantum ImmutableFile.test_lifetime ImmutableFile.test_confirmation ImmutableFile.test_open ImmutableFile.test_system_tree ImmutableFile.test_small_profile
```

Expect eight tests. In `FileData` compare the starting offset, bytes
and resulting shared position separately. The [two-reference example](../../step-4-source-namespace.md#reading-through-two-file-references)
shows why the starting offset of a positional read can differ from
the current shared position. A mismatch in `test_system_tree` alone
calls for checking [path and backing selection](#check-the-system-tree-by-path)
before the read. Keep actual guest delivery unverified.

## Check file seeks

Read the [fixed sequences](test_immutable_file.py) and [hosted module setup](#check-the-published-directory-modules).
For a discrepancy past EOF, start with `ImmutableFile.test_seek_limits`.
For a change to the shared position compare all four cases, then run
the [eight read comparisons](#check-reads-through-file-aliases), including
the two properties in `test_system_tree`.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_immutable_file.py -v ImmutableFile.test_seek ImmutableFile.test_seek_limits ImmutableFile.test_seek_lifetime ImmutableFile.test_seek_decisions
```

Compare the [selected origin, resulting position and next read](../../step-4-source-namespace.md#seeking-through-an-alias).
The magnitude test compares 15 Boolean results, including sums that
require 65 bits. For a compiler question, first review the [predicate checks](../../../src/topal-compiler/src/systems_word_predicate.rs)
and [their setup](#check-the-numeric-decisions). The following single
test verifies both functions as LLVM with verifier output disabled.

```sh
rtk scripts/run_bounded.py --memory-limit 1455M -- env RUST_MIN_STACK=16777216 CARGO_PROFILE_DEV_DEBUG=0 CARGO_PROFILE_DEV_CODEGEN_UNITS=1024 CARGO_INCREMENTAL=0 CARGO_PROFILE_TEST_DEBUG=0 CARGO_PROFILE_TEST_CODEGEN_UNITS=1024 cargo test --locked -j1 -p topal-compiler --lib -- --exact systems_numeric_library::predicate::tests::file_position_predicates_bound_the_sum_and_unsigned_distance
```

The compiler inputs are unsigned magnitudes. Native decoding of signed
offsets and execution of these functions by a guest remain open.

## Check boot stat records

Review the [six cases](test_boot_stat.py) and [hosted module setup](#check-the-published-directory-modules).
The inputs are metadata and byte lists, including a four-byte stand-in
for an archive member. The Python comparison uses an explicit
little-endian layout independent of Topal's encoder.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_boot_stat.py -v BootStat.test_record BootStat.test_paths BootStat.test_description BootStat.test_sizes BootStat.test_unrepresentable BootStat.test_retained_facts
```

Compare [retained facts](../../step-4-source-namespace.md#observing-an-immutable-file)
before the packed bytes. In `test_record` every supplied field has
a distinct value. Inspect offsets 16 and 24 first for a link count
or mode discrepancy. Check the reserved bytes too. These checks
cannot establish live access checks or publication into user memory.

## Check a working directory

Review the [working directory cases](test_working_directory.py) and
[hosted module setup](#check-the-published-directory-modules).
The input consists of immutable rows, byte lists and supplied transfer
counts. The paths belong to the fixture. The test never changes the
host process's working directory to one of those paths.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_working_directory.py -v WorkingDirectory.test_change WorkingDirectory.test_resolved WorkingDirectory.test_delivery WorkingDirectory.test_delegation WorkingDirectory.test_unavailable WorkingDirectory.test_bytes WorkingDirectory.test_system_tree WorkingDirectory.test_aliases WorkingDirectory.test_listing WorkingDirectory.test_self_entry
```

Expect ten [working directory comparisons](../../step-4-source-namespace.md#selecting-a-working-directory).
Compare the selected object with the reported path before checking
the terminator and count. In `test_aliases` the closed reference fails,
the live reference selects 4 and its next read still returns 32 bytes.
In `test_listing` changing only the last name to another seven-byte
value prevents selection even though the widths agree.

## Check working directory calls

Read the [call cases](test_cwd_calls.py), their fixed fixtures and
the [comparison harness](published_directory.py). These calls pass
immutable values between Topal modules. Directory names, descriptor
numbers, permission replies and delivered bytes belong to the example.
The image replacement input is a Boolean.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_cwd_calls.py -v \
  CwdCalls.test_permission CwdCalls.test_copy CwdCalls.test_relative CwdCalls.test_descriptor \
  CwdCalls.test_absence CwdCalls.test_alias CwdCalls.test_reuse CwdCalls.test_mismatch \
  CwdCalls.test_bad_reply CwdCalls.test_sizes CwdCalls.test_getcwd \
  CwdCalls.test_receipt CwdCalls.test_unavailable
```

Expect thirteen cases. In `test_alias` the duplicate selects object 4
after the dot records. Its next read still returns 32 bytes. Once the
last reference closes, another change through that slot must fail and
the process must still find `busybox` under `/bin`. In `test_getcwd`
capacity four is too small for `/bin` and its terminator. Check
[which size failed](../../step-4-source-namespace.md#returning-the-current-name)
before interpreting the error.

For the [Device Tree case](test_cwd_calls.py), also review the synthetic
firmware snapshot, namespace and open policy. Use the same budget.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_cwd_calls.py -v CwdCalls.test_device_tree
```

Expect descriptor 4, description 5 and directory 101. Enter `port@2`
and try to enter `../zero`. That property is a file. The result should
be `ENOTDIR` with the absolute name still ending in `/base/port@2`.

## Check process descriptors

Review the [descriptor cases](test_descriptors.py) and the [hosted module setup](#check-the-published-directory-modules).
The table, release reports, names and contents are ordinary values.
All operations on descriptor numbers refer to the supplied Topal table.
The image replacement input is a Boolean.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_descriptors.py -v Descriptors.test_allocation Descriptors.test_duplicates Descriptors.test_replacement Descriptors.test_bounds Descriptors.test_exec Descriptors.test_sixteen Descriptors.test_owner_replies Descriptors.test_release_order Descriptors.test_stale
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_descriptors.py -v Descriptors.test_file_owners Descriptors.test_cross_owner_replacement Descriptors.test_refused_owner
```

The first nine cases compare [allocation, replacement and rejection](../../step-4-source-descriptors.md#failure-and-reuse).
The last three compare [the table and the actual Topal owners](../../step-4-source-descriptors.md#from-a-slot-to-a-read).
For a positional mismatch compare the returned reference before looking
at the bytes. A duplicate keeps the description number and gets a new
serial. Another open gets a new description number and starts at zero.

## Check shared description status

Review the [fixed inputs](test_descriptor_status.py), the [descriptor cases](test_descriptors.py)
and the [published module setup](#check-the-published-directory-modules).
The word and serials in each case belong to a synthetic process table.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_descriptor_status.py -v DescriptionStatus.test_capacity DescriptionStatus.test_stale_status DescriptionStatus.test_replacement DescriptionStatus.test_shared_position
```

In the [shared position case](../../step-4-source-descriptors.md#status-through-aliases),
switch the two close bits and check the same status through both slots.
The position must also survive. A read after the marked alias closes
must return `cd`. Check the original table in the stale proposal case
even if the slot numbers, serials and close bits all agree.

## Check descriptor commands

Review the [command cases](test_descriptor_control.py), the [descriptor cases](test_descriptors.py)
and the [published module setup](#check-the-published-directory-modules).
The command numbers are integers passed to the Topal decoder. All slot
lookups use the supplied table.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_descriptor_control.py -v DescriptorControl.test_argument_widths DescriptorControl.test_flag_and_status DescriptorControl.test_precedence DescriptorControl.test_minimum DescriptorControl.test_malformed DescriptorControl.test_owner
```

Check the [normalized arguments](../../step-4-source-descriptors.md#descriptor-commands)
before interpreting the reply. The flag change in `test_owner` clears
only the alias's bit. The query on the original slot must still return
`SlotFlag true`. The next read there must start at one.

## Check close and duplication

Review the [fixed cases](test_descriptor_arguments.py) and the
[published module setup](#check-the-published-directory-modules).
The x86-64 arguments are integers supplied to ordinary Topal functions.
Only the synthetic process table and file owners change.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_descriptor_arguments.py -v DescriptorArguments.test_equal DescriptorArguments.test_priority DescriptorArguments.test_invalid_inputs DescriptorArguments.test_flag_bits DescriptorArguments.test_owners
```

In [the replacement case](../../step-4-source-descriptors.md#close-and-duplication)
check the target's position first. A missing release leaves it at
zero. After confirmation and the original slot's close, the alias
must read from offset one. For the isolated compiler check, inspect
[the predicate test](../../../src/topal-compiler/src/systems_word_predicate.rs)
and verify the bound for each input count.

```sh
rtk scripts/run_bounded.py -- cargo test --locked -j1 -p topal-compiler --lib -- --exact systems_numeric_library::predicate::tests::descriptor_predicates_account_for_each_normalized_word
```

## Check descriptor results

Read the [fixed inputs](test_descriptor_results.py), the
[table](../../kernel/vfs/descriptors.t), the [target encoding](../../kernel/arch/x86_64/vfs/descriptor-arguments.t)
and the [published module setup](#check-the-published-directory-modules).
These calls use synthetic tables, reports and a four-byte file. No
application descriptor is opened or closed by the Topal functions.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_descriptor_results.py -v DescriptorResults.test_assignment DescriptorResults.test_errors DescriptorResults.test_private DescriptorResults.test_status DescriptorResults.test_replacement DescriptorResults.test_owner
```

In the [assignment case](../../step-4-source-descriptors.md#return-values)
compare the state and the optional number together. The same proposal
first has no receipt and then a matching one. Check for an absent slot
with `None` followed by a live slot with `Some 0`. A confirmed last-slot
allocation returns `Some 15`. Repeating that minimum with slot 15
occupied returns `Some -24`.

## Check immutable opens

Read the [fixed cases](test_open_path.py), the [module comparison](published_directory.py)
and the [published module setup](#check-the-published-directory-modules).
The byte lists describe synthetic readable prefixes. A missing next
byte is represented by the end of the list. No invalid address, live
descriptor or boot image is needed.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_open_path.py -v OpenPath.test_copy OpenPath.test_missing_last_byte OpenPath.test_last_byte OpenPath.test_unterminated_limit OpenPath.test_one_beyond
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_open_path.py -v OpenPath.test_priority OpenPath.test_walk OpenPath.test_access_matrix
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_open_path.py -v OpenPath.test_file OpenPath.test_directory OpenPath.test_failed_open OpenPath.test_property
```

Compare the [first reason to stop](../../step-4-source-open.md#where-an-open-can-stop)
before checking the slot number. The four large prefix cases each
use a separate interpreter call. For a wrong open decision, compare
the derived facts, named policy response and independent access check.
For a failed acquisition compare the selected object with the supplied
member, then check the receipt. The retry should get the same free slot.
For a [Device Tree property](../../step-4-source-open.md#device-tree-backing),
compare the selected inode with the index entry before checking file data.

## Check x86-64 open flags

Review the [fixed integer inputs](test_open_flags.py), [decoder](../../kernel/arch/x86_64/vfs/open-flags.t)
and [published module setup](#check-the-published-directory-modules).
These cases compare values supplied to pure functions. The constants
come from the pinned UAPI and are independent of the host.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_open_flags.py -f -v \
  OpenFlags.test_batch_isolation OpenFlags.test_width OpenFlags.test_modes OpenFlags.test_unknown_bits \
  OpenFlags.test_priority OpenFlags.test_read OpenFlags.test_linked_intent
```

Compare the [normalized mode and status](../../step-4-source-open.md#x86-64-open-flags)
first. A modifier in the high half must leave the low word alone.
With `O_CLOEXEC` the new slot must carry the bit. The shared status
must omit it. In `test_priority` an unsupported mode must
produce no slot, policy input or local identity even on a complete name.
In `test_linked_intent` check that both write modes preserve the
decision to follow the final link.
`test_batch_isolation` mocks the interpreter and compiler stages.
It expects two distinct directories and stops after the second
interpreter disagrees. Unexpected files in any application directory
must stop that comparison before staging. Keep the directory check
in place when splitting cases into batches.

## Check immutable open results

Read [the cases](test_open_results.py), [the shared table](../../kernel/vfs/descriptors.t)
and [the published module setup](#check-the-published-directory-modules).
The programs supply integer flags and byte lists to ordinary functions.
The [source mapping](../../design/source-boot-open.md#tk-vfs-open-result-001)
gives the expected failure stage. The profile uses sixteen slots.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_open_results.py -v OpenResults.test_limit OpenResults.test_component OpenResults.test_lookup OpenResults.test_full OpenResults.test_unavailable OpenResults.test_access
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_open_results.py -v OpenResults.test_receipt OpenResults.test_stages OpenResults.test_file OpenResults.test_directory OpenResults.test_property
```

In [the failure comparisons](../../step-4-source-open.md#returning-an-open-result),
check the original slot, status and next available pair along with
the number. For `test_stages` both the empty name and the missing
component should return −2. Interchanging the proposals must withhold
both numbers. For `test_property` compare the firmware index entry and
the file owner's receipt before interpreting the first byte.

## Check the base of an openat request

Read [the base cases](test_openat.py), [the lookup rules](../../design/x86_64-openat-base.md)
and [the published module setup](#check-the-published-directory-modules).
The programs supply integer arguments, a synthetic boot tree and
immutable file or directory descriptions. They never use a host
directory as the base.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_openat.py -v OpenAt.test_words OpenAt.test_priority OpenAt.test_routes OpenAt.test_file OpenAt.test_directory OpenAt.test_closed
```

In [the routing case](../../step-4-source-open.md#choosing-an-openat-base),
check `namespace-base-slot` before interpreting the result. It must
be absent for absolute names, the cwd, copy failures and exhaustion.
When slot 0 is both the requested base and the proposed allocation,
read the original table. In `test_directory`, check the listing and
serial before the object identity. The next directory read must still
start at index 2 after the relative file open.

## Check newfstatat metadata

Review the [selection cases](test_stat_at.py), [two flag decisions](../../design/boot-stat.md#tk-x64-stat-at-001)
and [published module setup](#check-the-published-directory-modules).
The input and output are ordinary values. A missing optional input
stands for a null name. An empty list means no byte could be copied.
A list containing a zero byte is a readable empty name.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_stat_at.py -v StatAt.test_flags StatAt.test_empty StatAt.test_priority StatAt.test_absent StatAt.test_file StatAt.test_directory StatAt.test_delegation
```

Trace the selected slot before comparing [the record](#check-boot-stat-records).
In `test_file` and `test_directory` the two synthetic slots are full.
The descriptor owner checks the same scaled capacity at completion.
The regular file contains `abcd` and the next read after observation
must yield `cd`. The next directory page starts at index 2. Compare
the [outcomes and gaps](../../step-4-source-namespace.md#observing-metadata-with-newfstatat).

## Check stat delivery

Read [the delivery cases](test_stat_delivery.py), the [record rules](../../design/boot-stat.md#tk-x64-stat-delivery-001)
and the [published module setup](#check-the-published-directory-modules).
The programs supply a synthetic count of writable bytes, an optional
receipt and the same [immutable owners](test_stat_at.py) as the
selection tests. They do not read host file metadata.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_stat_delivery.py -v StatDelivery.test_capacity StatDelivery.test_receipts StatDelivery.test_inconsistent StatDelivery.test_observation_errors StatDelivery.test_absent StatDelivery.test_file StatDelivery.test_directory
```

In `test_capacity` look at both the candidate offered to the owner
and the final result. At 143 bytes expect no candidate, −14 and no
output. At 144 expect the full record, zero and the same bytes. In
`test_receipts` the independent [LP64 layout](test_boot_stat.py)
generates the confirmation. A changed last byte must withhold the
result even when the size is correct. The [report](../../step-4-source-namespace.md#completing-a-stat-request)
separates this comparison from native delivery.

## Check inherited descriptors

Review the [handoff inputs](test_descriptor_handoff.py) and the
[published module setup](#check-the-published-directory-modules).
The stream replies are pairs of integers. The reopened file has four
synthetic bytes. No program opens a host stream or uses an archive.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_descriptor_handoff.py -v DescriptorHandoff.test_table DescriptorHandoff.test_transfer DescriptorHandoff.test_rejection DescriptorHandoff.test_used DescriptorHandoff.test_file_rejection DescriptorHandoff.test_limits DescriptorHandoff.test_rollback
```

In `test_transfer` the file owner reads `ab` before the handoff.
Compare its metadata with object five from the boot namespace.
Check the former reference and then read `cd` through slot three.
In `test_rollback` two standard replies arrive out of order. Expect
no table confirmation and the old owner at the same offset. A
successful second attempt lets an alias read `c` and slot three read
`d`. See the [evidence limits](../../step-4-source-descriptors.md#inheriting-the-initial-descriptors).

## Check console metadata

The [console cases](test_console_stat.py) pass fixed records, descriptor
replies and synthetic names through the [published module setup](#check-the-published-directory-modules).
The program never opens a terminal or looks up a host path. It uses
the same [delivery decision](#check-stat-delivery) as a regular file.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_console_stat.py -v ConsoleStat.test_inheritance ConsoleStat.test_record ConsoleStat.test_paths ConsoleStat.test_alias ConsoleStat.test_reuse ConsoleStat.test_receipts ConsoleStat.test_inconsistent
```

Compare `test_record` with the [LP64 device encoding](../../knowledge/x86_64/abi-and-entry.md#lk-x64-stat-device-001--native-special-device-identity).
The first eight bytes are zero. Bytes 40 and 41 are 64 and 4.
In `test_receipts` a full-length reply containing the former special
device number or the boot filesystem identity must withhold the result.
In `test_paths` compare a direct selection with a nonempty relative
name at the same slot. See [the report](../../step-4-source-descriptors.md#console-device-identity)
for the boundary between the hosted comparison and native delivery.

## Check descriptor seeks

The [seek comparison](test_descriptor_seek.py) uses register images,
synthetic table entries and four retained bytes. Inspect the selected
methods and [comparison helper](published_directory.py) first. It
stages separate modules and runs a hosted application after checking
the compiler's recorded inputs. No application descriptor or device
is used as the model's target.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_descriptor_seek.py -v \
  DescriptorSeek.test_precedence DescriptorSeek.test_alias DescriptorSeek.test_errors \
  DescriptorSeek.test_unavailable DescriptorSeek.test_reuse DescriptorSeek.test_inconsistent
```

In `test_errors` compare the last position with the two bytes already
read before handoff. In `test_reuse` the new file reference can seek
through descriptor zero. The former reference must yield no result.
See [the report](../../step-4-source-descriptors.md#seeking-through-a-descriptor)
for the separate provider obligations.

## Check descriptor reads

The [read comparison](test_descriptor_read.py) passes integer words and
short lists of bytes to ordinary Topal modules. Read the selected methods,
imported fixtures and [hosted comparison](published_directory.py) first.
The numerical inputs participate only in arithmetic. The applications
never pass them to a system call.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_descriptor_read.py -v \
  DescriptorRead.test_precedence DescriptorRead.test_alias DescriptorRead.test_delivery \
  DescriptorRead.test_receipts DescriptorRead.test_quantum DescriptorRead.test_intervals \
  DescriptorRead.test_observation DescriptorRead.test_maximum DescriptorRead.test_failures \
  DescriptorRead.test_capacity DescriptorRead.test_binding DescriptorRead.test_arithmetic
```

Expect exactly twelve cases. In `test_capacity` a missing observation
and a negative size give no number, zero capacity gives `EFAULT`, and
capacity two permits the original `cd` read. In `test_alias` swapping
the equal-length replies must yield two absent results. The
[report](../../step-4-source-descriptors.md#reading-through-a-descriptor)
explains when a zero result is valid and which evidence is still missing.

For the [Device Tree path](test_descriptor_read.py), review the extra
snapshot, namespace and access policy fixtures first. The comparison
opens a one-byte property in an entirely synthetic tree.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_descriptor_read.py -v DescriptorRead.test_device_tree
```

The positional and first sequential reads should each return one zero
byte. Only the sequential read advances the position. The next read
should return zero bytes.

## Check directory descriptors

The [directory cases](test_descriptor_directory.py) apply ordinary Topal
functions to synthetic descriptor tables, directory listings and copies.
Review the methods and [hosted harness](published_directory.py) before
running them. No fixture value becomes a real descriptor or address.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_descriptor_directory.py -v \
  DescriptorDirectory.test_independent DescriptorDirectory.test_bytes \
  DescriptorDirectory.test_owner DescriptorDirectory.test_select \
  DescriptorDirectory.test_types DescriptorDirectory.test_delivery DescriptorDirectory.test_capacity \
  DescriptorDirectory.test_limits DescriptorDirectory.test_alias
```

Expect nine cases. A byte read on a live directory gives `EISDIR`.
For `getdents64`, compare the returned bytes with the independent
[record builder](test_dirent64.py). Swapping the two initial records
keeps the byte count but must leave the cursor unchanged. Compare the
next two results through the duplicate and original descriptors with
the [shared position example](../../step-4-source-descriptors.md#reading-a-directory).

For the tenth case also review the synthetic firmware namespace, open
policy and directory fixtures. This case opens the Device Tree base on
the initial four-slot table and compares all five entries in one call.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_descriptor_directory.py -v DescriptorDirectory.test_device_tree
```

Expect 128 bytes and a final index of five. Compare the property names
and inode numbers before investigating any mismatch in the packed bytes.

## Check guest identity as data

Follow the [record comparison](../../../.agents/skills/topal-debug/references/toolchain.md#check-a-guest-record-as-data).
Read the [source adapter](../../kernel/arch/x86_64/linux/utsname.t),
[fixed fixtures](test_utsname.py) and [hosted comparison](published_directory.py)
first. Run from the repository root with matching `topal` and `topalc`
builds. Inputs are ordinary values. No host identity, guest build,
guest address or live copy is needed.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_utsname.py -f -v \
  UtsName.test_six_fields \
  UtsName.test_malformed_field \
  UtsName.test_capacity \
  UtsName.test_receipt \
  UtsName.test_invalid_view_has_no_result
```

Expect five named cases in the interpreter and both hosted profiles.
Compare all 390 bytes with six consecutive 65-byte strings. The
receipt case verifies that changing only byte 64 or 389 preserves
the length and prevents success. The capacity case distinguishes
an unknown measurement from a measured short destination.

For the [V6 selector](../../kernel/arch/x86_64/policy/static-linux-dispatch-v6.t)
and [its dependency](../../kernel/support/syscall.t), first
[review the selected source files](../../../.agents/skills/topal-debug/references/toolchain.md#review-the-selected-source-files).
The empty application directory receives only the adapter, selector,
support module and a caller built from literals. Both interpreter modes
use that directory as the library root. The standalone caller lives
outside it and declares all three libraries explicitly.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_utsname.py -f -v \
  UtsName.test_select_operation
```

Expect records only for both selections of 63. The directory comparison
must pass before the standalone file runs. Both must pass before hosted
compilation. The runner checks the three ordered identities and hashes
before executing each compiled application. See the [report](../../step-4-reusable-process-observations.md#following-the-selector-through-its-dependencies)
for the original failure and remaining native obligations.

### Check when the comparison stops

The [single-file](test_compiled_policy.py) and [published module](published_directory.py)
helpers share `run_profiles`. Check the [single-file mocks](test_hosted_comparison.py)
and [published module mocks](test_published_directory.py) first.
They stage inert text in disposable directories and replace tool
and application calls. Run each group separately. Expect six cases
and then nine cases with no tool launch.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_hosted_comparison.py -f -v \
  HostedChecks.test_missing_record \
  HostedChecks.test_wrong_record \
  HostedChecks.test_wrong_reply \
  HostedChecks.test_application_exit \
  HostedChecks.test_both_profiles \
  HostedChecks.test_progress
```

For long comparisons that set `show_stages`, read the fixed labels in
order. A build label confirms a successful compiler return with empty
output. The artifact label requires the expected inputs, profile and
output digest. Only the result label confirms the application returned
the expected bytes successfully. Missing labels leave later stages
unknown. The mock check covers each stopping point. Reports contain
no payloads or commands in these labels.

The original single-file helper requested both builds and both launches
when the compiler mock supplied no record. The corrected helper stops
after the first compiler call. A wrong digest or unexpected dependency
has the same result. A wrong application reply or a simulated nonzero
exit stops before the next build. The exit case checks the reported
profile even when the reply bytes match. Only the matching control
requests all five calls, including
the interpreter.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_published_directory.py -f -v \
  PublishedDirectory.test_module_declaration \
  PublishedDirectory.test_fixture_order \
  PublishedDirectory.test_unexpected_sibling_stops_before_staging \
  PublishedDirectory.test_existing_caller_stops_before_staging \
  PublishedDirectory.test_separate_library_callers \
  PublishedDirectory.test_file_disagreement_stops_before_compilation \
  PublishedDirectory.test_interpreter_disagreement_stops_comparison \
  PublishedDirectory.test_missing_metadata_stops_later_profiles \
  PublishedDirectory.test_metadata_before_execution
```

An unexpected sibling must stop before any tool call or fixture write.
With a separate library root, an existing caller directory must
stop the comparison before copying any module. Both interpreter
inputs must declare the same imports and use the same library root.
Disagreement in either interpreter mode must stop before writing the compiler input.
An absent first build record must stop before any application or second
build. A complete matching record reaches the launch mock once. Stop on
the first discrepancy and report later stages as unrun.

## Check process identity on fixed snapshots

Review the [caller](test_process_observations.py) and the [staging
rules](../../../.agents/skills/topal-debug/references/toolchain.md#review-the-selected-source-files)
first. Each case gets an empty application directory. The first two use
only the [portable projection](../../kernel/policy/process-observations.t).
The third adds the [allocator](../../kernel/policy/structured-process-identity.t)
and both of its helpers, [cursor](../../kernel/support/process-identity.t)
and [history](../../kernel/support/identity-history.t). The final three
use the projection, [x86-64 adapter](../../kernel/arch/x86_64/linux/process-query.t),
[selector](../../kernel/arch/x86_64/policy/static-linux-dispatch-v6.t)
and [predicate](../../kernel/support/syscall.t).

Use the matching hosted tools at the repository root.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_process_observations.py -f -v \
  ProcessObservations.test_selected_process \
  ProcessObservations.test_incomplete_or_inconsistent \
  ProcessObservations.test_creation_cursor_is_not_the_active_pid \
  ProcessObservations.test_select_fields \
  ProcessObservations.test_native_width \
  ProcessObservations.test_unavailable_identity
```

Expect six cases. In each, compare the directory and file interpreter
results with the fixed expectation before the O0 and O2 comparisons.
For example, PID 42 with live child 42 gives `(42, 42, 1)`. Changing
only the live ID to 43 leaves a selected query without a number.
The [report](../../step-4-reusable-process-observations.md#observing-the-current-process)
separates this arithmetic from evidence about a live child.

## Check one child wait with synthetic receipts

Review the [caller](test_child_wait.py) and [hosted comparison](published_directory.py)
before running a case. The first two cases use only the [portable wait
decision](../../kernel/policy/child-wait.t). The others add the
[x86-64 adapter](../../kernel/arch/x86_64/linux/wait4.t), the
[V6 selector](../../kernel/arch/x86_64/policy/static-linux-dispatch-v6.t)
and its [predicate](../../kernel/support/syscall.t). The numbers stand
for process and delivery observations. The cases never use them to
operate on a process or memory.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_child_wait.py -f -v \
  ChildWait.test_owner_and_selection \
  ChildWait.test_relationship_limits \
  ChildWait.test_retry_and_second_wait \
  ChildWait.test_live_and_null_output \
  ChildWait.test_words_and_error_priority \
  ChildWait.test_invalid_word_or_extent \
  ChildWait.test_receipt_must_match_each_field \
  ChildWait.test_reuse_and_contradictory_receipts \
  ChildWait.test_exit_byte_extremes
```

Expect nine cases. Each compares both interpreter modes with a fixed
expectation before either hosted compilation. For child 42 with exit
byte 37, expect `(0, 37, 0, 0)`. A confirmed transfer removes the child.
Changing only the lifetime in the receipt must leave the child intact
and withhold the result. See the [limits of the comparison](../../step-4-static-process-children.md#checking-the-hosted-wait-decision).

## Check argument and environment vectors

The [copy tests](test_exec_vectors.py) use fixed byte lists only.
Do not pass process environments, command lines or logs as fixture
source. Review [the hosted comparison](published_directory.py) and
[its inputs](../../../.agents/skills/topal-debug/references/toolchain.md#review-the-selected-source-files)
first. The first eight cases use only the [copy policy](../../kernel/policy/exec-vectors.t).
The last three add the [entry-relative layout](../../kernel/arch/x86_64/linux/exec-layout.t),
[auxiliary table](../../kernel/arch/x86_64/policy/exec-auxiliary.t),
[selector](../../kernel/arch/x86_64/policy/static-linux-dispatch-v6.t)
and [predicate](../../kernel/support/syscall.t).

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_exec_vectors.py -f -v \
  ExecVectors.test_null_and_empty \
  ExecVectors.test_order_and_octets \
  ExecVectors.test_incomplete_and_failed_prefixes \
  ExecVectors.test_slot_limits \
  ExecVectors.test_total_limits \
  ExecVectors.test_terminator_order \
  ExecVectors.test_count_and_byte_maxima_together \
  ExecVectors.test_malformed_observations \
  ExecVectors.test_native_selection_and_errors \
  ExecVectors.test_replacement_vectors \
  ExecVectors.test_maximum_layout
```

Expect eleven cases, each checked against a separate expectation in
directory and file interpreter modes and in the two hosted builds.
For one empty argument and no environment, the vector words must be
`[1, 544, 0, 0]`. Replacing the empty environment with one empty
string adds offset 800 before the final zero. These are positions in
a [layout calculation](../../step-4-runtime-environments.md#checking-the-hosted-vector-copy),
with no image replacement or address access.

## Check the executable name before vector copy

Review [the eight cases](test_exec_path.py) and [hosted comparison](published_directory.py).
The first three stage the [boot binding](../../kernel/linux/boot-namespace.t)
and [namespace](../../kernel/vfs/namespace.t). The others add the
[vector modules](#check-argument-and-environment-vectors) and [descriptor
owner](../../kernel/vfs/descriptors.t). Names, process IDs, vector contents
and receipts are fixed values. Neither the file named in the input nor
the host's argument or environment vectors are test inputs.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_exec_path.py -f -v \
  ExecPath.test_exact_name ExecPath.test_copy_bound ExecPath.test_namespace \
  ExecPath.test_execution_filename ExecPath.test_error_order ExecPath.test_inconsistent_target \
  ExecPath.test_selector ExecPath.test_copy_and_commit
```

Check the reported names and count. The first comparison distinguishes
an alias accepted for lookup from the exact executable name. The last
one checks an inaccessible pathname, a new copy on the original owner,
release of a marked slot and rejection of the old copy after startup.
The [startup record](../../step-4-runtime-environments.md#binding-the-executable-name)
uses an empty argument and an unrelated first argument as controls.
These are checks of values in both interpreter modes and two hosted
profiles. They leave native execution and cleanup unverified.

## Check the replacement startup records

Review the [seven cases](test_exec_startup.py) and [hosted comparison](published_directory.py).
The profile case needs only the [auxiliary table](../../kernel/arch/x86_64/policy/exec-auxiliary.t).
The other cases use the eight modules in the [combined name and vector
checks](#check-the-executable-name-before-vector-copy). All addresses are
integers. The sample for the random field is a fixed list. Keep the executable
name, argument bytes, environment, process identities and sample in the
fixture. Do not collect any of them from a running process.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_exec_startup.py -f -v \
  ExecStartup.test_profile ExecStartup.test_record ExecStartup.test_empty \
  ExecStartup.test_maximum ExecStartup.test_random_observation \
  ExecStartup.test_consumed_identity ExecStartup.test_lifetime
```

Check all seven named results. For an empty first argument and no
environment, expect `[1, 0x7ffa20, 0, 0]` followed by 19 auxiliary pairs.
The first payload holds one zero. The last holds the padded execution
name. A missing observation, stale generation or invalid byte leaves
the whole record absent. The [comparison](../../step-4-runtime-environments.md#building-the-replacement-startup-record)
covers values before delivery. Freshness, access checks and installation
still need separate evidence.

## Check descriptors after each copy

The [copy and descriptor tests](test_exec_descriptors.py) use the
[fixed inputs](test_exec_vectors.py) and the five modules from the
[layout tests](#check-argument-and-environment-vectors). They add the
[descriptor table](../../kernel/vfs/descriptors.t). The last two cases
also use an [immutable file](../../kernel/vfs/immutable-file.t).
The fifth adds the [x86-64 initial descriptors](../../kernel/arch/x86_64/vfs/descriptor-arguments.t).
Review the modules and [comparison](published_directory.py) first.
All slots, positions and contents are Topal values.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_exec_descriptors.py -f -v \
  ExecDescriptors.test_copy_before_filtering \
  ExecDescriptors.test_missing_or_changed_owner \
  ExecDescriptors.test_private_release_reports \
  ExecDescriptors.test_three_generations_keep_position \
  ExecDescriptors.test_inherited_member_alias
```

Expect all five names. On a missing or changed generation, expect
`OwnerMismatch` with an unchanged table and no drops. In the fourth
case the four one-byte reads must return `a`, `b`, `c` and `d`.
Only the final close can release the description. In the fifth, start
with `ab` already read. Expect the original reference to expire and
the alias in slot four to return `cd`. Stop at a discrepancy
or a missing observation. The [results](../../step-4-repeated-static-exec.md#checking-successive-copies-before-commit)
cover the proposed table and file states before a live commit.

## Check a fixed clock

On the provider board, follow either reference to `/oscillator` and
inspect the provider's `fixed_clock` field.

```json
{"frequency_hz":"24000000","accuracy_ppb":null,"output_name":null}
```

Frequency uses decimal text so a JSON consumer can retain all 64 bits.
An omitted accuracy is null, distinct from zero parts per billion. The
optional output name describes the supplier. Keep using the reference
list to locate it. The controller has a different binding and carries
neither a fixed clock description nor a fixed clock error.

If `fixed_clock_error` is present the node has no usable rate description.
Check the [binding fields in order](../../design/fixed-clock.md#tk-driver-fixed-clock-001).
For example, a nonzero `#clock-cells` can give a structurally complete
reference with arguments, but this binding reports `invalid-clock-cells`.
Unknown extensions give `unsupported-property` in the current profile.
A malformed compatibility list leaves `compatible` null and selects
no binding. Check `available` separately. A rate is a firmware value
and provides no evidence of a working service.

### Check a consumer's complete clock list

Find the consumer's `fixed_clock_requests` field. It is absent when there
is no `clocks` property. A null value means the whole selection failed.
Check the original `references` and `reference_errors` first. For resolved
links, check the consumer and provider ancestors, the argument list and
the binding on each target. Local availability remains visible separately.

On the [shared clock board](../../labs/qemu/x86_64/device-tree/fixed-clock.dts),
expect `[44, 44]` for `/client`. These are node offsets within this blob.
Handle 21 names that node. The [ancestry board](../../labs/qemu/x86_64/device-tree/clock-ancestry.dts)
has a disabled bus above a locally available consumer and a supplier.
Both `/bus/client` and `/client` have null selections. The latter has a
valid first and last request but its middle supplier is below that bus.
The independent `/sibling` has `[8]` and the selected rate is zero.

To exercise registration, repeated acquisition and rollback with the
hosted registry, use the [shared clock session](../drivers/README.md#exercise-a-compiled-board).

## Interpret the result

- Exit 0 means the decoder returned a tree. The report retains property
  bytes as hexadecimal strings. An empty string represents a present
  property with zero bytes. An absent property has no key. Addresses and
  lengths use hexadecimal strings to keep 64-bit values exact.
- A null derived field means that interpretation is unavailable. For
  example, malformed `compatible` yields null while a missing property
  gives an empty list. An omitted register length is null. A length
  encoded as zero is `"0x0"`.
- Exit 1 means the interpreter completed and the decoder rejected the blob.
- Exit 2 means the check could not establish a result. Examples include a
  missing input or interpreter, a file larger than 4096 bytes, the 60-second
  interpreter timeout and a change to the expected Topal display format.
  Keep these separate from decoder rejections.

The reader accepts only the expected product, list, integer, Boolean and
optional forms from `solve`. It checks correspondence between the node
table and derived results. It does not evaluate returned text. If the
display contract changes, check both the [decoder tests](test_device_tree.py)
and [reader tests](test_inspect_dtb.py).

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- env DTC="${DTC:-dtc}" python3 -B linux-kernel/tools/device-tree/test_inspect_dtb.py -v
```

These checks cover LK-DT-001 and LK-DT-002 on the host. See the
[Step 4 report](../../step-4-device-tree.md) for supported bindings,
limitations and remaining boot and driver evidence.

## Check a single dependency

The [decision policy](../../design/firmware-dependencies.md) accepts
one requirement, one reference outcome and one supplier observation as
whitespace-separated words. A test can exercise this boundary without a
live registry. For example, an entry for the disabled controller in the
provider fixture has the following input.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- target/debug/topal linux-kernel/kernel/firmware/provider-policy.t /dev/stdin <<'INPUT'
required resolved disabled
INPUT
```

Expect `DisabledProvider`. For the locally available oscillator, the
input `required resolved unchecked` gives `ObserveProvider`. A saved
board cannot establish that its driver has bound. Use `ready` only for
an explicit observation or a labeled synthetic case. Even the result
`AcquisitionCandidate` grants no service access.

| Field | Accepted words |
| --- | --- |
| Requirement from the selected binding | `required`, `optional` |
| Reference | `absent`, `invalid`, `unresolved`, `resolved` |
| Supplier | `unchecked`, `disabled`, `waiting`, `ready`, `failed`, `retiring`, `cycle`, `expired` |

For an absent consumer property use `absent`. A `missing-provider`
diagnostic maps to `unresolved`. Other reference errors map to `invalid`.
Use `unchecked` for all three as there is no target to observe. For a
resolved target, retain local availability separately from runtime state.
Unknown words or a wrong field count produce `InvalidInput`.

To check the finite matrix and the compiled provider fixture, use the
same interpreter and compiler as for the reader.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- env DTC="${DTC:-dtc}" python3 -B linux-kernel/tools/device-tree/test_provider_policy.py -v
```

## Compare the hosted compiler and interpreter

Build the [interpreter](../../step-4-device-tree.md#hosted-verification)
and `topalc` from the same checkout. The compiler needs its LLVM 22 tools.
Run from the repository root on x86-64 Linux.

```sh
rtk scripts/run_bounded.py --memory-limit 1455M -- env RUST_MIN_STACK=16777216 CARGO_PROFILE_DEV_DEBUG=0 CARGO_PROFILE_DEV_CODEGEN_UNITS=1024 CARGO_INCREMENTAL=0 cargo build --locked -p topal-compiler --bin topalc -j1
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_compiled_policy.py -f -v
```

The [comparison](test_compiled_policy.py) appends a fixed expression to
a temporary copy of the reader, policy, graph or ledger module. Each
application prints its result. The interpreter reads the source on standard
input. The compiler builds ordinary Linux applications at `-O0` and `-O2`.
For each fresh build, the [compiler](../../../src/topal-compiler/src/artifact.rs)
validates its manifest on emission. The comparison checks the schema,
target, level, source digest, ordered dependencies and sole executable
digest before launch. The single-file examples expect no dependencies.
These checks bind the [manifest](../../../spec/compiler.md#topal-compiler-artifact-001--complete-native-manifest)
to a local comparison. They cannot establish trust in an external artifact.
All three outputs must match the expected value byte for byte.
Each command must finish within 60 seconds with exit status
zero and empty standard error. The test removes its own temporary directory
under `linux-kernel/.cache/x86_64`.

To check the fixture setup alone, append `FixtureChecks` to the Python
command. These three tests replace the comparison with a mock. They check
that a multiline record retains its spacing, a disallowed character stops
the whole batch and a changed clock reference fails the board digest check.
They run neither Topal tool.

The test helper accepts only lowercase ASCII letters, digits, spaces,
line feeds and hyphens in its fixed text examples. This check is specific
to these fixtures. It cannot establish where a string came from. Keep
external data in input files even if its characters fit this alphabet.
See the [source and data guidance](../../../.agents/skills/topal-debug/references/toolchain.md#compiled-behavior-and-cost).

Append `CompiledReport` to check the [complete report](../../step-4-device-tree.md#compiled-device-tree-report).
For a quick control start with `CompiledReport.test_empty_root`. Then run
`CompiledReport.test_provider_report` for the 24 MHz oscillator and five
references, or `CompiledReport.test_board_report` for the disabled console.
Use `CompiledReport.test_cycle_report` to check the links before classifying
cycles. Use `CompiledReport.test_shared_clock_report` to check both requests
and the 64-bit rate before testing a registry session.
Use `CompiledReport.test_clock_ancestry` for the disabled bus.
The five board tests reconstruct each blob from reviewed constants and
check its SHA-256 before embedding decimal digits in a test expression. A digest
mismatch stops the comparison. Check layout, property order and string
offsets against the [reference artifacts](../../step-4-device-tree.md#hosted-verification).
Keep external blobs on the data path of the [offline reader](#check-a-fixed-clock).
The remaining report tests cover handle identities, count errors,
incomplete references and malformed input.

The two `CompiledClockSelection` tests use small typed tables directly.
They isolate inherited status and the all-or-nothing selection of an
ordered list.

Append `CompiledWire` to the Python command to check the header and
reservation readers independently. These cases use only byte literals
from the [synthetic fixtures](test_device_tree.py). They compare each
header decision and each reservation result, including the ranges and
the separate termination and validity flags.

Append `CompiledTree` to check the complete `decode` result. Start with
`CompiledTree.test_nested_tree` for one valid example with both node and
property tables. Check the first differing offset, parent or property
against the fixture. The shared wire cases require the complete expected
tree or `None`. Use `CompiledTree.test_clock_from_tree` for the additional
handoff to the fixed clock reader. A malformed tree must stop before
binding. A valid tree with a zero-length frequency must reach the binding
and return `InvalidFrequency`.

Run the shared fixtures through the interpreted report with the command
below. Keep external blobs as data for the reader.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_device_tree.py -v DeviceTree.test_nested_tree DeviceTree.test_wire_controls DeviceTree.test_header DeviceTree.test_reservations DeviceTree.test_nesting DeviceTree.test_properties
```

Append `CompiledNodeValues` for the
[availability and compatibility cases](../../step-4-device-tree.md#node-availability-and-compatibility-order).
The direct calls take optional byte lists. Run `DeviceTree.test_status`
and `DeviceTree.test_compatible` in the interpreter suite to check the
same values inside a tree. A missing property, an empty property and a
valid string with a trailing NUL exercise three different inputs.

Append `CompiledNodeViews` to the comparison command to check the
[complete node rows](../../step-4-device-tree.md#compiled-node-descriptions).
Start with `CompiledNodeViews.test_nested_ranges`. A 16-byte region has
a root address and a 17-byte region at the same offset has none. For
an unexpected result, compare the local address and length before
following each parent. Use `CompiledNodeViews.test_decoded_views` for
the handoff from bytes. The other cases use typed tables. Check the
same properties inside full interpreted reports with these selections.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_device_tree.py -v DeviceTree.test_registers DeviceTree.test_bus_defaults DeviceTree.test_nested_ranges DeviceTree.test_range_edges DeviceTree.test_identity_ranges DeviceTree.test_invalid_ranges
```

Append `CompiledProperties` to check lookup and allowed names. Check
that lookup distinguishes a missing property (`None`), zero bytes
(`Some Empty`) and one zero byte (`Some Entry ( 0, Empty )`).
Append `CompiledFixedClock` to the comparison command for the 22 shared
binding cases. For each typed property table, check both the public
decision and the report for a single root node. The
[full reader tests](test_device_tree.py) put those properties into
synthetic blobs and check the resulting tree and clock report.

Use `CompiledClockReport` for the [multi-node case](../../step-4-device-tree.md#compiled-clock-report).
It takes `clock-report` directly from the decoded tree. Check that the
three returned rows follow the order of the matching nodes and carry
their structure offsets. If they differ, compare the decoded properties
with the fixture before checking the binding and report conversion.
The two controls should give `Some Empty` for a tree without clocks
and `None` for a tree missing its closing node.

For a quick check, append `CompiledPolicy.test_typed_and_text` to the Python
command. Expect `(Defer, Defer, InvalidInput)` from the typed decision, its
text equivalent and an extra field. If only the last two results differ,
start at the adapter. If compilation fails, check the reported phase first.

The full comparison also checks every named combination in the
[decision table](../../design/firmware-dependencies.md#tk-driver-dependency-001),
seven invalid records and a valid observation with extra whitespace.
The graph tests compare the public rows with an [independent traversal](test_provider_graph.py)
and inspect a small reachability table separately. This isolates errors in
the flags from errors in the underlying paths. Use
`CompiledLedger.test_planning_and_cleanup` to check a refused generation
change and the order of outstanding receipts. It calls `prepare`,
`transfer` and `rollback` on independent snapshots.

Append `CompiledLedger` to include four ticket checks across suppliers and
24 fixed event streams as well.
The [replay guide](../drivers/README.md#inspect-the-rollback-order) gives
an example of the expected release order. If a snapshot passes and replay
fails, check the first differing event, the field count and the list
of receipts before and after that event. A compiler diagnostic or failed
process leaves the comparison incomplete. See the [hosted compiler
results](../../design/topal-gap-analysis.md#hosted-compiler-results).
The comparison uses fixed inputs and has no device or VM dependency.
Use the [fixed clock comparison](../drivers/README.md#compare-fixed-clock-implementations)
for registration, exact holdings and retirement.

## Find cycles in resolved references

Use `--dependencies` with the [cycle fixture](../../labs/qemu/x86_64/device-tree/cycle.dts).
Use the same temporary directory and tools as for the first board.

```sh
rtk proxy "${DTC:-dtc}" -I dts -O dtb -V 17 -H epapr -o "$board_dir/cycle.dtb" linux-kernel/labs/qemu/x86_64/device-tree/cycle.dts
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/inspect_dtb.py --dependencies "$board_dir/cycle.dtb"
```

Check `dependency_graph` first. Its scope is `resolved-firmware-references`.
The fixture has five resolved links. If `all_recognized_references_resolved`
is false, inspect `phandle_index_valid` and each node's `reference_errors`.
The graph excludes an entire erroneous list. A missing edge could change
the result for any other link. Even a complete result here covers only
clocks, resets and power domains.

Each resolved entry in `references` keeps its position and arguments.
The [Topal graph](../../kernel/firmware/provider-graph.t) adds two flags.

| Consumer | Supplier | on_cycle | leads_to_cycle |
| --- | --- | --- | --- |
| /client, both entries | /first | false | true |
| /first | /second | true | false |
| /second | /first | true | false |
| /second | /oscillator | false | false |

The disabled node `/second` participates in the firmware cycle. A live
driver wait requires separate [registry evidence](../../design/firmware-dependency-graph.md#two-callers).
Use the earlier provider fixture as an acyclic control. Both flags should
be false on all five entries. Omitting `--dependencies` keeps the standard
report unchanged. The graph runs as a second hosted call with its own
60-second timeout. An inconsistent result or timeout gives exit 2.

The [comparison suite](test_provider_graph.py) uses a separate traversal
to check every directed graph on three labelled nodes, including self-links.
It takes about three minutes on the reference host. The reader tests above
cover the option on compiled boards and partially resolved data.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_provider_graph.py -v
```

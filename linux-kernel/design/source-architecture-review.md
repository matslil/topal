# Topal design review of the x86-64 kernel

The [Step 2 design](topal-kernel-architecture.md) still fits the
target. The implementation is strongest where a Topal union represents
the next legal operation and the owner returns its successor. The
largest open question is which of these decisions the running kernel
actually delegates to Topal. The [language review](../source-review.md)
identifies compiler contributions to inspect before making that claim.

## What should follow Linux

Keep the [observable contracts](../baseline.md#lk-scope-002--meaning-of-complete-public-interface-support)
and the board and file formats. For example, two file descriptors
created by duplication can share a position. A positional read must
leave that position alone. The x86-64 syscall convention, errors,
buffer layout and short-read behavior are observable. The arrangement
of Linux file objects, callback tables, locks and request queues is
an implementation choice.

The following is a source review across the 96 implementation paths.
The [mapping ledger](linux-to-topal-mapping.md) remains the place to
trace an upstream change to the responsible service.

| Area | Keep | Improve or verify next |
| --- | --- | --- |
| Boot and CPU | [Typed boot operations](../kernel/arch/x86_64/toolchain-gate.t) describe dispositions and resource ownership. | Separate witness-specific sequencing from reusable start, fail and release transitions. Require evidence for each CPU. |
| Physical memory and exec | [Image construction](../kernel/memory/image-space.t) checks a proposed space. [Exec](../kernel/arch/x86_64/startup/exec.t) retains the running image separately. | Make the commit point and release of every failed proposal observable. Reconcile this with the native memory provider. |
| Process state | [Child wait](../kernel/policy/child-wait.t) distinguishes a running child, parking, collection and absence. [wait4](../kernel/arch/x86_64/linux/wait4.t) handles Linux results. | Extend from one child using lifetime-bound identities and one winner for each wake. Keep status encoding at the edge. |
| VFS and filesystems | [Slots](../kernel/vfs/descriptors.t), [open descriptions](../kernel/vfs/immutable-file.t) and [filesystem state](../kernel/filesystems/ext4.t) have different lifetimes. | Keep filesystem evidence out of the architecture adapter. Exercise reuse, cancellation and writes before adding a second provider. |
| Firmware and board | [Device Tree](../kernel/firmware/device-tree.t), [provider dependencies](../kernel/firmware/provider-graph.t) and [Q35 selection](../kernel/arch/x86_64/board/q35-root.t) separate descriptions from grants. | Feed firmware and PCI observations to the same resource owner without granting access by address or copying Linux device objects. |
| Drivers | [Acquisition](../kernel/drivers/acquisitions.t) and [virtio](../kernel/transport/virtio-block.t) use explicit protocols. | Preserve outstanding work during reset. Measure bounded storage, copies and teardown for each queue before sharing mechanisms with network and entropy. |
| UAPI | [Native dispatch](../kernel/arch/x86_64/policy/static-linux-dispatch-v6.t) selects operations. [Firmware views](../kernel/linux/firmware-directory.t) expose names. | Keep compatibility versions as tested history. Derive a single active mapping from the inventory. Keep service code independent of syscall numbers and procfs paths. |
| Algorithms and support | [Byte handling](../kernel/support/bytes.t), [checksums](../kernel/checksums/crc32c.t) and [search](../kernel/algorithms/find-zero.t) are separate from devices. | Share functions when their bounds, effects and failure semantics agree. Measure allocation and traversal cost on real input sizes. |

This review found no implemented general network stack, container
isolation stack or VM host in the source tree. Their behavior remains
an acceptance obligation. An architecture directory also contains
Linux adapters and board wiring. Moving the entire directory behind
one machine interface would mix unrelated responsibilities.

## TK-DEC-861 — A fresh view for each read boundary

The previous startup adapter unpacked the ext4 state, selected a
mount and queried the collection in two places. It handed the reply
to the descriptor adapter alongside table state, independently of
the retained request. That arrangement made startup responsible for
remembering the provider protocol.

1. The [volume adapter](../kernel/arch/x86_64/startup/volume-read.t)
   now derives a mount observation once per receipt or completion.
   The same value selects the request and rechecks the pending file.
   The board still independently validates its installation and grant.
2. The [filesystem bridge](../kernel/filesystems/ext4-vfs.t) owns
   `delivery-selection` privately. Its `delivery-view` takes the
   whole delivery and returns the held invocation paired with the
   provider reply for that observation. Missing or changed assignments
   still reach the ordinary rejection path.
3. The [mounted adapter](../kernel/arch/x86_64/startup/mounted-read.t)
   forwards this pair without opening the collection. Get a fresh
   view at copy and again at publication. A successful offer gives
   no authority to reuse the reply after a change.
4. The [descriptor adapter](../kernel/arch/x86_64/vfs/range-read.t)
   receives the current owners and copy receipt separately from the
   provider view. Its generic reply is constrained by the concrete
   `ranges-recheck` call. The VFS still checks the exact final proposal.
   Only a matching receipt and live owner can publish a position.

The pair expresses which inputs travel together. It does not enforce
freshness or unique ownership by itself. Keep the serialized owner,
current-state comparisons and draining transport obligation. No Linux
ABI, Topal language rule or hardware operation changes.

## TK-DEC-862 — Account for each allocation during retirement

The [ordered shutdown](root-block.md#tk-virtio-port-001) keeps
the release order with the port. A provider can already acknowledge
a whole retirement action. That interface leaves no way to tell
which part failed if the provider must regain CPU access, remove
references and free storage separately.

At settlement the provider can now select individual observations
with `port-settled`. Keep the same port, shutdown cause, allowance,
last reset index, token, command, domain and five labels. The
transport selects the label for each role from the original order.
The cleanup cursor determines the role. Within that role the
provider has a second, smaller choice.

1. Establish exclusive CPU ownership. If the device still holds
   the buffer, require a separate confirmation of CPU return.
   Reset alone cannot prove visibility.
2. Confirm removal of all references to that allocation.
3. Confirm release of the allocation. Only this receipt advances
   the existing role sequence. Only the last header can stop it.

Match the entire work item, including the step. Ignore a stale
item. An inconsistent result for the current item or an explicit
failure preserves the exact failed operation without retry. After
selection, a whole-action acknowledgement cannot advance the port.
Neither another close nor an aggregate stop discards the obligation.

These are decisions over immutable observations. The live provider
must serialize transitions, retain exclusive access to the original
device for reset and hold the real affine buffers. The [DMA
contract](../../spec/systems-profile.md#topal-systems-dma-001--dma-ownership-protocol)
requires the provider to discharge its own completion and visibility
obligations. A label never grants access. The same decision applies
to coherent and noncoherent providers.

## TK-DEC-863 — Reserve storage before exposing a buffer

The [DMA pool](../kernel/drivers/dma-pool.t) belongs to one device,
lifetime and translation domain. Its provider supplies a finite ordered
inventory of disjoint slots and a fresh half-open range of labels.
Slot numbers are opaque names. Neither a slot number nor a label is a
device address. The provider owns the real capabilities, zeroing,
transfer direction, mapping, ordering and visibility.

Reserve the three queue parts together before preparing the table.
Reserve the header and reply together for each command. For each
requirement in order, take the first free slot whose capacity and
guaranteed start alignment suffice. The caller can order slots to
preserve larger ones. Expose only the requested extent. The [queue
planner](root-block.md#tk-virtio-config-001) still decides each role,
size and alignment. The [port](root-block.md#tk-virtio-port-001)
retains the command and selects both message requirements.

Until all slots and labels fit, the candidate is private to the
reservation. Failure returns the original pool with no claims. No
provider action can take place inside this calculation. Once a batch
succeeds, keep its successor even if a later setup step fails. A
failed publication or a withdrawn grant cannot return storage.
A provider must account for each live allocation and discharge its
obligations before returning the matching reservation. Reusing the
slot consumes a fresh label. Never restart an exhausted range in the
same lifetime.

The port returns its successor and an optional confirmation together.
Only an accepted final free supplies the original owner and label.
Apply that confirmation to the current pool. Earlier steps, failures
and stale reports cannot make the slot available. The [comparison](../step-4-source-descriptors.md#reserving-the-five-buffers)
uses a slot again and replays its earlier confirmation.

This is a serialized allocator for a supplied inventory. The [native
provider](../plan/x86_64/read-ownership.md#who-can-release-the-allocations)
must prove that storage is real, disjoint, compatible with the
transfer and under exclusive control. A copied pool value cannot
prevent a second allocation from an old snapshot.

## Evidence

* [Range cases](../tools/device-tree/test_range_read.py) keep the
  same expected results for partial, stale, withdrawn, mismatched and
  correct replies. They also check the copy destination and shared
  position.
* [Mounted cases](../tools/device-tree/test_mounted_delivery.py)
  change the mount, assignment, file and window independently and
  compare the scheduling and receipt transitions.
* [Volume cases](../tools/device-tree/test_volume_delivery.py)
  use the [production board](../kernel/arch/x86_64/board/q35-storage.t)
  with fixed observations and one file double. The board rejects
  the old double's mismatched request capacity. A lost volume or
  replaced queue after an offer must leave the shared position
  unchanged. The owner still accounts for the port.

The original seven cases passed with directory and file input in the Topal
interpreter and on hosted x86-64 at `-O0` and `-O2`. Each compiled
run checked the source and dependency manifest and artifact digest
before comparing output. All four changed Topal modules passed lint.

The [combined volume test](../step-4-source-descriptors.md#publishing-a-scheduled-read-through-the-volume-adapter)
now runs both outcomes in one Topal application. Its 56 observations
passed in all four modes. The application and file fixture passed lint.
This closes the gap in the tested board grant.

The [file comparison](../step-4-source-descriptors.md#reading-one-regular-file-through-the-q35-volume)
uses production ext4 with the same board owner. A pending read
must retain the cursor, even when it has no piece to offer yet.
The filesystem determines the next request. The descriptor owner
publishes the shared offset and reports the last reference. The
interpreter with both directory and file input matched 227
observations covering
[queue installation](../step-4-source-descriptors.md#from-pci-observations-to-an-installed-port),
[identification and GPT](../step-4-source-descriptors.md#from-disk-identification-through-the-last-gpt-page),
[preparation and lookup](../step-4-source-descriptors.md#from-root-preparation-through-lookup),
[file delivery](../step-4-source-descriptors.md#passing-both-blocks-through-one-ordered-port)
and [cancellation](../step-4-source-descriptors.md#who-retires-a-cancelled-read).
One Topal queue driver asks each client for its access, the
current storage at receipt and the operation that accepts the
reply. The board checks notification, signal and configuration
observations against that storage. An interrupt that reports both
queue and configuration changes must retain the queue indication
until the fresh configuration agrees. The file comparison uses
this path on every submission, including disk identification.
The [startup adapter](../kernel/arch/x86_64/startup/root.t) checks
the original grant before accepting a handoff. A shorter grant
can include the very same bytes and still belong to another read.
Only the filesystem decides whether a complete sector contains a
valid structure. A failed checksum still leaves a port to return.
The port returned by the bitmap handoff supplies the data request.
Losing the volume on either second sector retains the drain key
and withholds the copy.

The board admits the port only after the last activation read.
Use the ordered survey to derive queue geometry. A mismatch during
publication leaves the already confirmed parts and the prepared part
with their owner. A change of labels at activation withholds the
installation even if the status byte is correct.

For a [running queue](../step-4-source-descriptors.md#checking-one-installed-queue)
the board asks the [block reader](../kernel/drivers/block-read.t)
whether a fully checked window still needs a transfer. The issuer
alone needs to construct the aligned command. Only `WaitingWindow`
has one. An empty read finishes without one.

The transport rechecks access once per poll. It projects the active
port once and asks only the selector for that phase. Every branch
returns the checked successor. The selector still checks the
installation. The board constructs one running check at receipt
and uses it for both field selection and value comparison. PCI
resolves the common and device regions once per plan. Nothing
is cached across the poll and receipt.

The same port starts with the identity command. The board keeps
the discovery grant with the installation. The GPT cursor selects
each read. Startup rechecks both owners at handoff. Replacing only
the last GPT page must withhold the root partition.

Five clients can lose the installation on either side of buffer
acceptance. Keep that distinction inside the transport. Each client
can abandon its result without knowing the PCI status field or ring
release order. The board projects the reset field from the retained
layout. Losing the gateway leaves that work pending. This division
avoids a second shutdown protocol in each caller. The [release
comparison](../step-4-source-descriptors.md#releasing-the-five-buffers)
checks the same role order with individual observations and whole
actions. The [provider audit](../plan/x86_64/read-ownership.md#who-can-release-the-allocations)
identifies where the live path stops. Actual provider ownership,
compiled results and live operation remain open.

These are semantic comparisons with synthetic observations. They
cannot establish live DMA, user-memory transfer, boot, throughput or
allocation cost. Evaluate performance separately from the reduction
in duplicated decisions.

## TK-DEC-864 — Confirm creation before using the reservation

[Reservation](#tk-dec-863--reserve-storage-before-exposing-a-buffer)
selects slots. The [split queue owner](../kernel/transport/virtio-storage.t)
also needs confirmation of the [CPU-owned buffers](../../spec/systems-profile.md#topal-systems-dma-buffer-001--bounded-cpu-owned-dma-buffers)
before using those slots. Match the batch to the original device,
lifetime, domain and ordered shapes. Keep authority to install the
queue or supply a command with the existing transport owners.

| Role | Device access |
| --- | --- |
| Descriptor table, available ring, command header | Read |
| Used ring, reply including status | Write |

Request only the access needed by each role. These directions describe
device access. CPU initialization, including the status sentinel, still
requires exclusive CPU ownership. The provider must ensure the requested
extent and alignment, disjoint backing, initial zeroes and managed
visibility on coherent and noncoherent machines. Retain the identity
of the slot and the fresh label throughout.

Accept a reply only for the current action. A batch supplies its labels
together after the last creation. No creation publishes a reference,
transfers ownership or requests device access. On confirmed absence of
storage, cancel each unused reservation from the failing part onward,
then release each created CPU buffer in reverse order. Each return
requires its own confirmation. An uncertain outcome or a failed return
leaves the owner stopped with the unresolved work and unreleased slots.
Neither a stale observation nor closing a completed batch can start
rollback. After handoff use the [ordinary retirement sequence](#tk-dec-862--account-for-each-allocation-during-retirement)
when exposure is possible.

This is a serialized provider protocol over supplied observations.
The provider still holds the real capabilities. It must keep the latest
pool and batch together and establish the physical properties above.
The sealed entropy implementation remains separate.

## TK-DEC-865 — Keep private backing separate from transport policy

The [Topal owner](../kernel/transport/virtio-storage.t) decides which
buffers the queue needs and which transitions a receipt can confirm.
The [provider object writer](../../src/topal-compiler/src/systems_dma_storage.rs)
can place a bounded set of named storage slots in an uninitialized
data section. It needs each slot's usable extent, private capacity
and start alignment. The layout calculation has no authority to
select a driver, interpret descriptors or grant access to a device.

Plan the whole section before emitting it. Align each start, include
intervening padding in the provider budget and keep padding outside
the preceding symbol. Reserve each private tail while limiting the
symbol to the usable extent. Check the provider alignment limit
independently of its byte budget. Reject duplicate names, invalid
extents or alignments, overflow and insufficient space. Keep offsets
private to the object. This calculation is independent of CPU instruction
selection and device address translation.

Use the [initial profile](../../spec/systems-profile.md#topal-systems-dma-buffer-001--bounded-cpu-owned-dma-buffers)
as the production caller. Derive the two entropy storage slots from
its typed declarations and keep the existing 8192-byte budget.
The five split queue extents are a separate data-only comparison.
An uninitialized object section cannot establish runtime zeroing,
disjoint physical mappings, domain compatibility, visibility, CPU
ownership or authorization for another device.

## TK-DEC-866 — Take storage dimensions from the Topal reservations

The [pool](../kernel/drivers/dma-pool.t) knows which requests fit its
slots. Ask it for the slot name, usable byte count, private capacity
and start alignment in inventory order. Require one live claim per
slot. A partial batch or a returned slot leaves the plan unavailable.
Reusing a slot must preserve its position even when the new label
arrives last. Keep labels and device identities out of this projection.

The [Topal comparison](../tools/block/x86_64/q35-backing.t) obtains
both batches from the transport. The compiler test consumes the typed
result, binds the expected slot identities to private symbols and
checks the emitted data against independent offsets and lengths.
This comparison grants no access to storage. The production provider
still accepts only its original entropy requests.

## TK-DEC-867 — Keep the driver replay in Topal

The [acquisition ledger](driver-acquisitions.md#tk-driver-acquisition-001)
owns the interpretation of a complete attempt. Share the existing
`solve` entry with the [Topal comparison](../tools/drivers/ledger-cases.t).
Keep the plan, acquisition prefixes, reverse acknowledgments and invalid
events in the comparison. Every history starts at the initial state.
The test supplies ordinary records. It never interprets a record as code.

Keep expected states and refusal reasons in [independent text](../tools/tests/drivers/ledger-cases.expected.txt).
Compare every outstanding request and every held receipt in order.
Check [file input](../tools/drivers/README.md#check-the-acquisition-ledger)
separately so successful calls within a module cannot hide a broken
application entry. The ledger describes obligations. A live provider
must still confirm each acquisition and release.

## TK-DEC-868 — Exercise fixed clocks through the registry owner

Make the [registry](../kernel/drivers/fixed-clock-registry.t) the sole
owner of a clock's slot, generation and outstanding tickets. Give
ordinary Topal callers typed requests and the successor of a transition.
Use that successor even after a refusal. A client can request publication,
retirement and shutdown without copying the representation of a slot or
constructing a registry snapshot. The serialized owner still has to
prevent reuse of an old state.

Keep the [typed checks](../tools/drivers/clock-state.t) independent
of the text adapter. Reach the second generation and seventh ticket
through real transitions. Verify the entire result of publication,
shutdown with a holder, a refused release and the final handoff.
The [fixed records](../tools/drivers/clocks/) and [release
orders](../tools/drivers/fixtures/clock-orders.t) use the ordinary replay entry.
Every history starts fresh. No tool turns input records into source
code. Keep expected replies outside the programs and compare the
interpreter and both hosted profiles against them.

The current compiler needs the replay callers to select `std.text`
and `std.parse` explicitly. The registry uses qualified calls to
these modules. Constructing the initial state locally also avoids a
reference to a defining module's value from a compiled caller.
These are implementation constraints on the [examples](../tools/drivers/README.md#compare-fixed-clock-implementations).
They add no core language rule.

## TK-DEC-869 — Bind each request to its live reservation

The split queue receives an immutable assignment. Its labels can
outlive the reservation they describe. Before asking the provider
to create a buffer, check the device, lifetime, domain and all the
claims in the batch against the current [pool](../kernel/drivers/dma-pool.t).
Include the pending slot's usable length, private capacity and start
alignment with the [transport action](../kernel/transport/virtio-storage.t).
Derive them from the inventory. Keep the requested alignment and
direction on the action. The provider may reserve more space or
guarantee stronger alignment without increasing the usable length.

Check again on the corresponding reply and before handing out the
completed labels. If the current action returns after the reservation
has disappeared, preserve the unresolved action and withhold the
return key. A reply for an earlier action leaves the batch unchanged.
During rollback check the specific claim being returned. Previously
acknowledged returns may already be absent.

The provider must serialize access to the latest pool and batch.
Matching these values cannot establish physical ownership, authorize
an address or recover an allocation whose outcome is unknown. The
same checks apply to coherent and noncoherent providers. Visibility
and mapping operations stay with each machine implementation.

## TK-DEC-870 — Keep split read directions through storage planning

The [transport](../kernel/transport/virtio-storage.t) owns the role
and transfer direction of each request. Export the two facts together.
Only a creation action can supply a declaration. A cancellation or a
CPU release can mention the same part without asking to allocate it.
Keep the lifetime, label and slot attached, even for equal sizes.

The [systems model](../../src/topal-semantics/src/systems_dma_plan.rs)
checks those requests against a separate current owner, ordered live
claims and inventory. The [planning rule](../../spec/systems-profile.md#topal-systems-dma-split-read-001--storage-planning-for-one-split-queue-read)
accepts memory-to-device access for the table, available ring and
command header. It requires device-to-memory access for the used ring
and reply. Both substitutions and widening to bidirectional access
fail. Inventory order can differ from transport order. Each slot
retains its role through that permutation.

The [x86-64 writer](../../src/topal-compiler/src/systems_dma_storage.rs)
accepts a complete checked plan. It emits only uninitialized storage.
The [Topal comparison](../tools/block/x86_64/q35-backing.t) supplies
the role, direction and claim from each pending action. Only the
[test adapter](../../src/topal-compiler/src/systems_dma_storage_topal_tests.rs)
knows this example's output shape. The compiler library takes typed
plans without depending on kernel module names, test labels or the
displayed text. There is no new source syntax or implicit host service.

Actual device allocation still requires a provider holding current
authority. Preserve the initial entropy operations unchanged. In a
separate block provider, recheck each reservation, bind a fresh opaque
identity and retain it through confirmed return. A plan alone cannot
establish that a device still exists or a label is still live.

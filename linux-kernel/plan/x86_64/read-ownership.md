# Who owns a Q35 read?

Use the [Topal report](../../tools/block/x86_64/read-owners.t) to
find the owner of a decision, the authority it needs and the evidence
still missing. It covers 50 operations from board discovery to release,
including the host, compiler and boot dependencies. This is the first
review in the [completion plan](q35-completion.md#start-with-these-three-changes).
The live disk read remains open.

## Follow a cancellation

1. Look up `withdraw`. Losing the volume prevents the file owner from
   accepting a result. The driver can still owe work to the transport.
2. Look up `cancel`. The transport retains the original token and
   pending key. The [session test](../../tools/device-tree/test_read_session.py)
   and [volume comparison](../../tools/device-tree/test_volume_delivery.py)
   use synthetic observations. Reaching `Draining` leaves the port busy.
3. Look up `retire`. The [five cancellation cases](../../step-4-source-descriptors.md#who-retires-a-cancelled-read)
   show how buffer acceptance changes the owner's obligations. Once
   the port tracks the buffers, only ordered cleanup can close it.
4. Follow `reset` back to `pci`. The board selects one status byte
   under the original installation. An absent gateway leaves work
   pending. Two busy reads in this comparison leave a failed action.
   The release order is checked with synthetic receipts. Confirm
   exclusive authority, quiescence and physical release separately.
5. At `release`, compare each role and step with the original
   `buffers`. Check `dma` for the [native provider limit](#who-can-release-the-allocations).

For a successful read, follow `descriptor`, `capture`, `window`,
`filesystem` and `schedule`. Follow the request down to `queue` and
back through `handoff` and `receipt`. Check `recheck` at both `copy`
and `publish`. The [design review](../../design/source-architecture-review.md)
explains why the first observation expires before publication.

Three comparisons cover different parts of that route.

* In the [file program](../../tools/block/x86_64/q35-file.t), start at
  `pci` for the controller. Follow `negotiate`, `survey`, `install`
  and `activate` through the [ordered board checks](../../step-4-source-descriptors.md#from-pci-observations-to-an-installed-port).
  Check for a generation change before requesting buffers. Compare
  the confirmed prefix with the prepared part on a failed publication.
  Only the final status under the original binding admits the port. Follow
  `inquiry`, `identity`, `partition` and `discovery` from the first
  queue token to the [last GPT page](../../step-4-source-descriptors.md#from-disk-identification-through-the-last-gpt-page).
  Check `assign`, `grant`, `metadata` and `mount` through the
  [root and file inodes](../../step-4-source-descriptors.md#from-root-preparation-through-lookup).
  At `filesystem`, `schedule` and `access` the provider requests
  the bitmap and block 26. Follow `queue`, `handoff` and `receipt`
  through both sectors of each request.
  At `withdraw` and `cancel`, the [expected output](../../tools/tests/x86_64/volume/q35-file.expected.txt)
  identifies the retained drain key. It also checks offset sharing
  and both closes. The [interpreter results](../../step-4-source-descriptors.md#passing-both-blocks-through-one-ordered-port)
  cover 50 ordered submissions with supplied device observations.
  Both interpreter modes passed. Compiled answers and physical
  cleanup remain unverified.
* In the [running queue program](../../tools/block/x86_64/q35-running.t),
  follow `geometry`, `pool` and `buffers` for the [reservations](../../step-4-source-descriptors.md#reserving-the-five-buffers).
  Compare `create` and `rollback` before handoff with `release` after
  shutdown. For the running queue use `pending`, `queue`, `notify`, `interrupt` and `configuration`.
  The [status table](../../step-4-source-descriptors.md#checking-one-installed-queue)
  distinguishes a new wait from permission to return the used ring.
  Check which numbered receipt carries the queue indication across
  the configuration sample. A stale receipt cannot restore a session.
* In the [queue program](../../tools/block/x86_64/q35-delivery.t),
  follow `grant`, `queue`, `handoff` and `receipt`. The production
  board [refuses the earlier request capacity](../../step-4-source-descriptors.md#completing-a-scheduled-read-on-the-current-volume).
  The [file fixture](../../tools/tests/x86_64/volume/filesystems/ext4.t)
  supplies the initial piece and requests one more byte. This program
  exercises the ordered queue independently of ext4.

The complete route through a live queue remains open.

## Who can release the allocations?

The [Q35 board](../../kernel/arch/x86_64/board/q35-storage.t)
and [block port](../../kernel/transport/virtio-block.t) know which
work is due. Only the provider that holds the live capabilities can
perform it. This table traces the successful handoffs and the
obligation left by an interruption.

| Boundary | Topal decision | What the provider must retain |
| --- | --- | --- |
| Queue allocation | `queue-allocation` plans the complete batch before `publication-buffer` asks for the [three parts](../../knowledge/common/driver-frameworks.md#lk-driver-block-005--split-queue-storage). The table needs 4096 bytes aligned to 16, available 518 aligned to 2 and used 2054 aligned to 4. | Three disjoint allocations in the selected device domain, their directions and their actual CPU or device ownership. Retain even an unconfirmed allocation. |
| Preparation and activation | `publication-prepared` checks the next receipt. `publication-received` confirms its reference. On interruption `publication-hold` distinguishes the confirmed prefix from a possible last publication. | Every live reference and prepared buffer, including any the board cannot confirm. A rejected activation gives no permission to free them. |
| Request allocation | `message-allocation` takes both shapes from `port-buffers`. For this read they need 16 bytes aligned to 8 and 513 bytes aligned to 1. `port-begin-ordered` binds them to the three queue labels. | Both actual allocations even if the request loses its grant at acceptance. Track successful stores, bindings and transfers. A provider with an unaccepted supply still owes cleanup. |
| Loss of access | `port-retire` preserves the old command and blocks admission. `storage-reset` and `storage-reset-result` select and check the same status field for the indexed write and reads. | Exclusive access to the original device, gateway and stable layout through reset. Suppress new signals, wait for a zero readback and drain callbacks and outstanding transfers. Loss of access leaves the work pending. |
| Settlement and release | `port-settled` selects individual work. `port-release` names the action for one role. `release-return` advances only on a matching receipt. Only the free step also returns the owner and label. | Retain each capability until the provider has CPU access, has removed references and has freed the allocation exactly once. Keep the failed role, step and all remaining obligations on error. |

The [Topal pool](../../kernel/drivers/dma-pool.t) checks slot
capacity and start alignment independently. The used ring needs
2054 usable bytes even when its start is aligned to four bytes.
The [reservation comparison](../../step-4-source-descriptors.md#reserving-the-five-buffers)
shows that a failed batch leaves the pool unchanged. No provider
action happens inside the batch. After a successful reservation,
keep the successor and every claim until the provider accounts for it.

The [creation owner](../../kernel/transport/virtio-storage.t) uses
that assignment to request CPU storage for the exact role, direction,
owner, slot, label and shape. `next-action` and `observe` select and
confirm one action at a time. Only `ready-labels` on a complete batch
may supply the next owner. The [rollback comparison](../../step-4-source-descriptors.md#creating-and-rolling-back-cpu-owned-buffers)
distinguishes confirmed nonallocation from an uncertain result.
A missing guarantee leaves the action in `failed-action` and
the provider retains its obligations. For a confirmed failure
before exposure, apply each returned key once to the current pool.

[TK-DEC-869](../../design/source-architecture-review.md#tk-dec-869--bind-each-request-to-its-live-reservation)
requires the current pool at issue, reply and handoff. The
[41 checks](../../step-4-source-descriptors.md#checking-the-current-reservation)
include a lost sibling reservation, a changed placement during creation
and a cancellation reply for a reused slot. The pool checks the entire
batch during creation and the individual return during rollback.

**The current native path stops before the first block allocation.**
The [boot source](../../kernel/arch/x86_64/toolchain-gate.t) creates
two page-sized buffers for entropy. The [x86 encoder](../../../src/topal-compiler/src/systems_root_encoder_devices.rs)
checks `create_dma_buffer` and `prepare_dma_buffer_for_device`
against `INITIAL_Q35_VIRTIO_RNG`. The [artifact check](../../../src/topal-compiler/src/systems_root_encoder_translation_completion.rs)
also expects that sequence. This matches the [initial profile](../../../spec/systems-profile.md#topal-systems-dma-buffer-001--bounded-cpu-owned-dma-buffers).
It supplies no block allocation, exclusive reset session or block
release evidence. Preserve the existing entropy qualification.

[TK-DEC-870](../../design/source-architecture-review.md#tk-dec-870--keep-split-read-directions-through-storage-planning)
adds a separate [planning profile](../../../spec/systems-profile.md#topal-systems-dma-split-read-001--storage-planning-for-one-split-queue-read).
It preserves the five roles and adds memory-to-device access for
the table, available ring and header. The [initial request parser](../../../src/topal-language/src/systems_source_memory_devices.rs)
still admits only the original entropy operations. The
[initial compiler check](../../../src/topal-compiler/se-requirements.md#topal-comp-systems-check-001--complete-systems-semantic-checking)
requires exactly the two entropy requests.

Keep transport decisions in Topal. The provider must bind the current device lifetime and
domain, issue fresh opaque identities and retain the mapping from
each identity to its reserved slot. A numeric slot or label alone
cannot supply that authority. Test rejection of a substituted role,
a wider direction, another device lifetime and a returned identity
before enabling the runtime provider.

Then bind these five typed creation requests to a native provider.
Verify transfer direction and role on each mapping. Check the same
shortages with real storage and a distinct live identity for every
success. Verify rollback of CPU-only storage before
publication. After possible publication require the original
device authority and completion obligations before reclaiming
accessible storage. The [release comparison](../../step-4-source-descriptors.md#releasing-the-five-buffers)
checks decision order on supplied data. Neither a successful
comparison nor a zero status byte grants a DMA capability.

### Where can the five slots fit?

[TK-DEC-865](../../design/source-architecture-review.md#tk-dec-865--keep-private-backing-separate-from-transport-policy)
separates placement of static data in the [compiler](../../../src/topal-compiler/src/systems_dma_storage.rs)
from the grant for a live allocation. Query `declaration` for role and
direction checks, `backing` for placement and `dma` for the current
native path. The object writer accepts a
private capacity for each symbol and a separate usable length. The
[Topal reservation](../../step-4-source-descriptors.md#reserving-the-five-buffers)
uses a 4096-byte slot for a 513-byte reply.

Under [TK-DEC-866](../../design/source-architecture-review.md#tk-dec-866--take-storage-dimensions-from-the-topal-reservations)
the [Topal program](../../tools/block/x86_64/q35-backing.t) sizes the
three queue parts and one read on a separate unbound port. It uses
the block reader, pool, configuration, block transport and split queue
storage protocol. It takes each row from the corresponding pending
action, using simulated CPU confirmations to reach the next action.
The inventory for this case is in request order. All five rows must
match the complete pool projection before the compiler sees them.
The [compiler test](../../../src/topal-compiler/src/systems_dma_storage_topal_tests.rs)
evaluates this program with the shared interpreter. It checks the
live claims and decodes each actual role and direction independently
of the expected slot numbers. The [model](../../../src/topal-semantics/src/systems_dma_plan.rs)
matches these with the current owner and inventory. The test compares
the emitted object with the independent table below. All offsets
are relative to one uninitialized data section with start alignment
16. They never reach the kernel.

Both file and directory inputs matched the six sizing cases and the
additional group of five typed proposals. The full pool
and the pool with reallocated controls yield the same inventory order.
An empty pool, controls only, a message for a different domain and
one returned slot each yield `None`. This comparison gives the reply
slot alignment 16 even though the request only needs 1. The plan
must retain the stronger guarantee.

| Part | Offset | Usable bytes | Capacity | Padding before |
| --- | ---: | ---: | ---: | ---: |
| Table | 0 | 4096 | 4096 | 0 |
| Available ring | 4096 | 518 | 518 | 0 |
| Used ring | 4616 | 2054 | 2054 | 2 |
| Header | 6672 | 16 | 16 | 2 |
| Reply | 6688 | 513 | 4096 | 0 |

All five symbols end by byte 7201 exclusive. With exact capacities
that is the section size. With the larger private reply slot the
section needs 10784 bytes. Both cases must reject a budget one byte
short without emitting partial storage. The tests also cover invalid
shapes, collisions, overflow and an independent alignment limit.

Seven in-memory object tests passed. Moving the reply to the first
slot moved its full private capacity with it. The table then began
at byte 4096 and the header at 10768. The checked object contained
five data symbols and no code or relocations. The two entropy slots
matched the previous data-only object byte for byte. An earlier test checked
the actual [provider section and symbols](../../../src/topal-compiler/src/systems_provider_object_tests.rs)
with the existing retained test profile. The initial boot emitter
still selects only the two entropy buffers. The five-slot comparison
does not change the selected image or qualify the live block path.

## Query a committed revision

From the repository root, use a reviewed Topal interpreter and a fresh
text input. Replace `cancel` with `index` for the keys, `all` for every
row or another key for a single operation. Stop if a command fails.

```sh
rtk proxy mkdir -p linux-kernel/.cache/read-owners &&
work=$(rtk scripts/run_bounded.py --reserve-dir linux-kernel/.cache/read-owners) &&
sample="$work/query.txt" &&
rtk proxy printf '%s\n' cancel > "$sample" &&
rtk proxy git ls-tree --format='%(objectmode) %(objectname) %(path)' HEAD -- \
  linux-kernel/kernel linux-kernel/tools/block/x86_64/q35-read.t \
  linux-kernel/tools/block/x86_64/q35-delivery.t linux-kernel/tools/block/x86_64/q35-file.t \
  linux-kernel/tools/block/x86_64/q35-backing.t \
  linux-kernel/tools/block/x86_64/q35-running.t linux-kernel/tools/tests/x86_64/volume/q35-running.expected.txt \
  linux-kernel/tools/device-tree linux-kernel/tools/tests/x86_64/volume/q35-file.expected.txt \
  linux-kernel/tools/tests/x86_64/volume/filesystems/ext4.t \
  linux-kernel/labs/qemu/x86_64/manifest.json \
  linux-kernel/labs/qemu/x86_64/results/verification.json src library/std \
  Cargo.lock Cargo.toml linux-kernel/labs/qemu/x86_64/results/topal-toolchain-gate.json \
  scripts/run_bounded.py >> "$sample" &&
rtk scripts/run_bounded.py --memory-limit 512M -- target/debug/topal linux-kernel/tools/block/x86_64/read-owners.t "$sample" &&
rtk proxy unlink "$sample" &&
rtk proxy rmdir "$work"
```

Only `Operations` or `ReadPath` returns the requested information.
Each read row gives the key, source, functions, required authority,
evidence category, basis and outstanding work. Resolve paths under
[kernel](../../kernel/) except those starting with `src/` or
`linux-kernel/`, which start at the repository root.

| Category | What the row establishes |
| --- | --- |
| `SourceReview` | The implementation names an owner. The reviewed comparison leaves this operation unverified. |
| `Synthetic` | A comparison exercises this decision with supplied observations. Other participants may be doubles. |
| `Substitute` | The relevant provider itself is replaced in the comparison. |
| `HostProcess` | Host software supplies this part of the test. |
| `ObjectLayout` | An in-memory ELF comparison checks section and symbol placement. Live storage and access remain unverified. |
| `Historical` | The saved result applies to earlier source. |

The report expects the eighteen file or tree identities from
`b14968e64577`, including their modes. Order is immaterial.
`ChangedSources` names missing or changed entries. Extra rows, including
duplicates, yield `UnexpectedRows` when all required entries are present.
`MissingQuery`, `UnknownOperation` and `InputTooLarge` also withhold
the report. Keep the ASCII input within 2,048 characters including
line endings. The interpreter can exit successfully for a refusal.

This comparison relies on the supplied Git listing. It cannot detect
uncommitted edits, authenticate the input, identify linked routines or
certify the interpreter, image or disk. Verify those independently.
The [saved boot](../../step-4-status.md#diagnostic-handoff) remains
historical even when its record matches. The report reads only text.
It never starts the named tests, a build or a VM.

## Maintain the map

When an identity changes, inspect the affected diff against the last
review. Check each owner and function, follow the evidence back to
its selected providers and review cleanup on both outcomes. Update
the rows and the reviewed identities together. Keep any unsupported
claim open. Use the reviewed commit to refresh the positive input and
retain a different revision for the refusal case.

The [positive case](../../tools/tests/x86_64/read-owners/selected.t)
checks the exact cancellation row. The [earlier revision](../../tools/tests/x86_64/read-owners/changed.t)
uses the `97a7ddcddcdb` listing. It must report changes to the bounded
runner, kernel, test and toolchain trees and the absence of the four applications,
the file fixture and both text expectations. These fixtures test the
query logic. Use the fresh listing above to check a candidate revision.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- target/debug/topal test --library-root library --jobs 1 linux-kernel/tools/tests/x86_64/read-owners/selected.t &&
rtk scripts/run_bounded.py --memory-limit 512M -- target/debug/topal test --library-root library --jobs 1 linux-kernel/tools/tests/x86_64/read-owners/changed.t
```

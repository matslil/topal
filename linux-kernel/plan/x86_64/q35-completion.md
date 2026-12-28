# Finishing the Topal kernel on Q35

**First deliverable** — Demonstrate one complete read through a real
open description on the pinned Q35 root disk. Before adding another
device or syscall family, show which Topal functions provide each
decision, which platform operations remain, and who returns every
resource when the read is cancelled.

The [implementation status](../../step-4-status.md) records earlier
bounded boots and static applications. Its [handoff](../../step-4-status.md#diagnostic-handoff)
explains why the saved boot does not establish a current boot.
The [read comparison](../../design/source-architecture-review.md#evidence)
uses synthetic inputs. The [Linux controls](../../step-3-report.md#verification-result)
are the only distribution and container results to date. Keep those
three classes of evidence separate.

## What stays fixed

Use the [machine manifest](../../labs/qemu/x86_64/manifest.json),
[reference configuration](../../labs/qemu/x86_64/reference-kernel.config)
and [Linux 7.2.9 inventory](../../inventory/coverage.md). Target native
x86-64 LP64. The reference is QEMU 10.2.2 under TCG, `pc-q35-10.2`,
`qemu64-v1`, two cores, 640 MiB and SeaBIOS 1.17.0. Keep the direct
Linux boot interface, root image, package snapshot, command line and
device topology unchanged. Use separate disposable overlays for
the reference and replacement. Retain the read-only base.

The success criterion is replacement of the kernel on the same
machine. Independent checks of a library or a special-purpose guest
are useful intermediate evidence. Only a source-matched replacement
boot can advance the distribution milestones.

## Work in dependency order

Each numbered step has a result that can be reviewed and reproduced.
Keep a commit for each independently verifiable change. Track
interfaces and failures from the first step, using the
[mapping ledger](../../design/linux-to-topal-mapping.md).

| Step | Work | Evidence needed to advance |
| --- | --- | --- |
| 1. Establish the baseline | Bind source revision, compiler, board manifest, image and reference evidence by digest. Inventory each linked entry point, its source owner, effects and bounds. Record the [language gaps](../../source-review.md) and open safety pauses. | Account for every component of the candidate. A mismatched digest, unreviewed provider or paused check stays open. Preserve old records without replaying saved commands. |
| 2. Establish the execution boundary | Give ordinary Topal code the required freestanding types, persistent storage, fallible allocation and cleanup. Separate machine operations from boot policy. Qualify boot memory, traps, serial, timer and both CPUs. | A permitted source-matched build reaches the static prompt through the normal entry and returns resources on controlled failure. Compare both CPU identities, memory exclusions, clock progress, console and shutdown. |
| 3. Admit the board | Validate ACPI, PCI discovery, interrupt routing, BAR ownership and DMA lifetimes. Bind the console at `0x3f8`/IRQ 4, root disk at `00:03.0`, network at `00:04.0`, entropy at `00:05.0` and seed at `00:06.0`. | Device identities and enabled features agree with the controls. A stale generation, a seed in place of the root disk or a failed bind grants no queue. No pending action is lost at reset. |
| 4. Close one storage path | Use one real virtio block queue. Verify serial `topal-root`, 12 GiB capacity and the actual GPT extent of partition 1. Mount ext4 read-only. Connect lookup, read, copy, publication and teardown through the existing owners. | Match Linux for an ordinary file, a sector crossing, a hole, EOF, duplicate descriptors and a positional read. Verify stale replies, cancellation, short copies, position and release. Use the real disk extent. The synthetic sector 2048 is a test value. |
| 5. Generalize execution | Support independent address spaces, page faults and protection, shared mappings, allocation failure, preemption, runnable and sleeping tasks, process creation, signals, waits, pipes, polling, timers and futexes. | Run the static corpus under concurrent use on both cores. Check signal interruption and restart, child collection, descriptor sharing, exhaustion and cleanup. Preserve the existing user-memory protections. |
| 6. Start the distribution loader | Complete native ELF, interpreter selection, relocation support, stack and auxiliary vectors, TLS, vDSO, credentials and descriptor inheritance across exec. | Run unchanged dynamic glibc programs from the image. Compare output, exit and signal status, mappings, TLS across threads and failures that must leave the old image usable. |
| 7. Provide a writable system | Add mount and directory operations, permissions, links, xattrs, durable writes, writeback, ordering, recovery and read-only fallback. Complete tty, entropy, pipes, IPC, procfs, sysfs, tmpfs, devtmpfs and event interfaces needed by init. | Writes survive an overlay reboot. Compare rename and unlink with open aliases, full storage, recovery, terminal control and resource exhaustion. Establish the required pseudo-file contents and notifications. |
| 8. Bring up networking and isolation | Add virtio-net queues, local and IP sockets, routing, Netlink, DNS support in userspace, namespaces, credentials, capabilities, cgroup v2, mount propagation, seccomp and required security decisions. | Match the configured reference network inside its existing boundary. Compare successful and denied operations and prove separation of mounts, PIDs, network state and resource accounting. |
| 9. Boot Debian | Replace only the reference kernel. Run the existing Debian 13.7 userspace, init and services from `/dev/vda1`. | Reach the normal serial login and shell, run the unchanged command corpus, check the existing guest login path and restart cleanly. Record missing services and explain every difference from the Linux control. |
| 10. Run both container engines | First reproduce the Step 3 rootful, local BusyBox image, network-disabled smoke test with Docker and with Podman. Then cover image layers, overlayfs, independent networks, resource limits, runtime lifecycle and applicable rootless behavior. | Compare each engine independently with Linux. Require ordinary prompt, container exit, isolation, teardown and repeatability. A smoke marker closes only the corresponding smoke test. |
| 11. Host a VM | Exercise QEMU software emulation as a guest application using a small declared workload within the available memory. Separately compare virtualization discovery and absence behavior. | Boot and stop an inner guest and reclaim its resources. Record KVM and nested hardware virtualization separately. A TCG result cannot qualify either. A hardware-backed profile requires a suitable separate control. |
| 12. Close the public interface ledger | Reconcile every retained x86-64 entry and subordinate protocol, including conditional and absent facilities. Check failure priority, restart, layouts and lifetimes. Repeat the reference comparison after any baseline change. | All applicable contracts have independent and differential evidence. Every absent facility has verified discovery and error behavior. List blockers explicitly. No unsupported default or unexamined entry counts as complete. |

### Device Tree alongside the Q35 work

At step 3, keep Q35 discovery on its actual ACPI and PCI path. In
parallel, verify the [DTS and DTB contract](../../knowledge/common/device-tree.md)
on reviewed fixtures. Compare the standard source compiler's output,
binding resolution, disabled devices, translations, missing providers,
cycles and publication through the same Topal device services. Native
consumption and binding coverage have their own acceptance results.
Do not fabricate a firmware tree for the reference machine. Other
architectures remain design inputs.

### Start with these three changes

1. **Report available.** The [Topal read map](read-ownership.md)
   identifies 50 operations, their owners, required authority and
   evidence. It includes [the board check](../../tools/block/x86_64/q35-read.t)
   and outstanding host, compiler and provider dependencies. Recheck
   the source identities before relying on a row.
2. **Ordered file read in the interpreter.** The [file comparison](../../step-4-source-descriptors.md#from-disk-identification-through-the-last-gpt-page)
   joins disk identification, 34 GPT reads and 15 ext4 sector
   transfers on one port. It checks the final GPT page, returned
   port, three file bytes, release sequence and loss of the
   volume between sectors. The [cancellation comparison](../../step-4-source-descriptors.md#who-retires-a-cancelled-read)
   follows five clients across buffer acceptance through ordered
   release. The [installation comparison](../../step-4-source-descriptors.md#from-pci-observations-to-an-installed-port)
   follows one invented PCI layout through negotiation, survey,
   publication and activation. All 50 submissions use that installation
   for interrupt and configuration checks. Two require a notification.
   The [running queue comparison](../../step-4-source-descriptors.md#checking-one-installed-queue)
   covers the four status bytes and stale receipts. The [release
   comparison](../../step-4-source-descriptors.md#releasing-the-five-buffers)
   checks all five roles after shutdown. The [Topal pool](../../step-4-source-descriptors.md#reserving-the-five-buffers)
   reserves the two batches, rejects shortages without consuming
   labels and checks reuse against stale confirmations. The [creation
   comparison](../../step-4-source-descriptors.md#creating-and-rolling-back-cpu-owned-buffers)
   orders the CPU-owned requests and follows partial failures through
   confirmed rollback. Unknown outcomes retain the failed action.
   The [provider audit](read-ownership.md#who-can-release-the-allocations)
   found that native allocation is still specific to entropy.
   The [object layout check](read-ownership.md#where-can-the-five-slots-fit)
   takes all five extents directly from the Topal pool and checks
   private capacity, alignment and placement. The [current reservation
   check](../../step-4-source-descriptors.md#checking-the-current-reservation)
   now ties each proposal and reply to the current pool and supplies
   the five proposed extents to the object check. The [systems
   plan](../../design/source-architecture-review.md#tk-dec-870--keep-split-read-directions-through-storage-planning)
   checks all five roles and minimum directions against the claims
   and inventory before emitting data. Next bind the typed
   actions to a native provider for the three queue parts
   and two request buffers. Check role, direction, disjoint backing and
   exact usable extent. Confirm rollback before publication and exclusive
   reset, quiescence and release after exposure.
   The [independent queue comparison](../../step-4-source-descriptors.md#completing-a-scheduled-read-on-the-current-volume)
   keeps its file double. Hosted compilation of the file case
   and physical cleanup are still unverified.
   Keep the [paused work](../../step-4-status.md#diagnostic-handoff)
   aside. If evidence depends on it, mark the gap explicitly.
3. Use steps 1 through 4 to close the remaining gap to a live read
   on the reference profile. Stop expansion if the actual owner,
   cleanup, failure outcome or source identity cannot be demonstrated.

## Remove language dependencies

Use the [source inventory](../../source-review.md#remaining-tool-sources)
at each step. Prioritize what runs in the image, then what produces
it, then the host comparisons. Work on one path end to end.

1. **Trace the linked inputs.** For the first disk read, follow
   [each operation](read-ownership.md) to its entry point, including
   generated helpers and runtime templates. Mark any policy in Rust,
   C or handwritten LLVM IR as open. Start with the transitions
   between reservation, creation, publication and release. A data
   symbol proves placement only.
2. **Move decisions to the owner.** Keep buffer roles, queue order,
   failure handling and operation lifetimes in Topal. Use the systems
   profile for machine operations. Verify the same behavior on a
   different placement and a stale device lifetime. Check any
   unavoidable assembly against the [architecture rules](../../source-review.md#what-belongs-where).
3. **Separate packaging from selection.** The [image adapter](../../tools/toolchain-gate-builder/src/main.rs)
   reads files and invokes the compiler. Keep binary handling in the
   standard toolchain. Move selection and validation of kernel inputs
   into Topal as the interfaces become available. Compare provenance,
   rejection of incomplete inputs and failure without partial output.
4. **Replace host comparisons by dependency.** Start with a caller
   that no other test imports. Keep its independent answers and
   failure cases. For the [volume handoff](../../source-review.md#check-delivery-on-a-q35-volume),
   the Topal caller already exists. Replace the remaining host work
   only when fixture signatures, selected modules, both interpreter
   modes, both compiler profiles and deadlines are checked. Convert
   shared helpers once all their callers have a replacement.
5. **Account for the remainder.** Review memory tools, the lab,
   inventory and publication separately. Leave paused work idle.
   Keep independent Linux and application controls outside the image.
   Repeat the path and linked-input checks. Account for every
   remaining foreign dependency before claiming compliance.

## Keep the design small

Apply these checks before accepting each increment.

1. **Identify the observable contract.** Name the inventory entry,
   its preconditions and one Linux observation that would distinguish
   correct behavior from a plausible mistake.
2. **Choose one state owner.** Document admission, terminal states,
   cancellation, reuse and release. Use named Topal records for facts
   and unions for mutually exclusive transitions. Keep numeric Linux
   errors, register words and file formats at the boundary.
3. **Keep implementation in Topal.** Move one decision and its tests
   together. Preserve independent expectations. Retire a superseded
   host path only after parity. Review any unavoidable target assembly
   separately. Do not put generic policy in a backend or generated text.
4. **Test the boundary.** Check one ordinary case, a wrong owner,
   a stale observation, exhaustion and cleanup when applicable. Compare
   a pure model, interpreter, compiler and permitted guest evidence
   separately. Preserve safety pauses, host boundaries and resource limits.
5. **Measure before optimizing.** Compare peak live pages, stack,
   temporary bytes, copies, queue turns and time per operation on the
   same inputs. Optimize the measured bottleneck. Retain a smaller
   implementation when a faster one cannot demonstrate equivalent
   ownership, ordering and failure behavior.
6. **Reconcile the result.** Record the change in [traceability](../../traceability.md)
   and the [interface disposition](../../baseline.md#lk-scope-004--conformance-and-implementation-status).
   Include text summaries and digests only. Remove duplicated decisions
   and report exact remaining limitations before beginning the next slice.

The [inventory](../../inventory/coverage.md) starts with 385 native
syscall rows, 1,025 headers, 6,289 documented ABI entries, 2,333 direct
ioctl definitions, 15 vDSO exports and 6,276 Device Tree bindings. The
sets overlap. Track coverage by contract and configuration rather than
adding those counts or estimating completion from the number of boots.

# Terminal native boot participant entry

`TK-DEC-297` implements the [terminal entry experiment](design/boot-participant-entry-experiment.md).
The private x86-64 fixture starts the second actual virtual CPU, checks its
local state and distinguishes its ordered acknowledgment from controller
dispatch completion. Source-built timeout and late-acknowledgment fixtures
retain the whole domain and reject publication after poison. Both success and
failure stop in the experiment; they do not execute or certify the ordinary
Topal source continuation. Public native participant initialization remains refused.

`TOPAL-REQ-SYSTEMS-KERNEL-IMAGE-001` and
`TOPAL-COMP-SYSTEMS-KERNEL-IMAGE-001` trace through
`TOPAL-SYSTEMS-BOOT-PARTICIPANT-EXPERIMENT-001` to the
[compiler entry component](../src/topal-compiler/src/systems_boot_participant_entry.rs),
[native coordinator and target](../src/topal-compiler/src/runtime/kernel_participant_entry.ll),
[read-only observer](labs/qemu/x86_64/participant_entry_inspect.py) and
[independent byte reader](tools/user-memory/participant_entry.py).
Systems-only design follows standing chat authorization; no core language or
existing source-operation meaning changes.

## Entry and retained ownership

The selected fixture consumes actual startup/support ready states into a
distinct experimental entry domain. It transfers the BSP to its owned stack
and enters a separate closed component. The old source continuation and
retirement code remain unreachable in this explicit fixture. Other profiles
keep their exact validators and bytes.

The compiler owns the complete low entry image, bootstrap lookup/GDT/IDT,
relocation fields and sixteen private early stacks. Real mode uses CS-relative
low-page data; high mailboxes become accessible after the flat protected-mode
transition. The target enters long mode using the independently retained root,
stack and initialized exception support. Native checks read back the complete
low image before dispatch. At the armed checkpoint, the read-only observer
captures all per-CPU descriptor bytes; independent replay checks those bytes
alongside actual descriptor-register observations. Initial exception support
does not qualify all asynchronous transition intervals.

The BSP keeps its original noncontiguous bootstrap hierarchy. The secondary CPU
uses the separate rebased root. Each CPU checks its own identity, capabilities,
active root, stack, descriptors and effective mode. Optional MSR access follows
local feature checks. The target configures compatible PAT/MTRRs before writing
shared diagnostics; complete fixed and variable MTRR values are then read back.
Both CPUs have write protection and NX enabled for this experiment. Their legacy
mapping permissions do not provide protected-image authority.

An exclusive boot-only HPET counter supplies measured INIT and arrival deadlines,
with finite guards for stopped counters and publication retries. Controller
delivery status records dispatch completion; it does not acknowledge entry.
One atomic control word contains phase, poison, acknowledgment and separate
dispatch bits. Target data precedes acknowledgment publication. Failure preserves
the first reason and prevents a late acknowledgment from restoring completion.
All original inactive banks and new support owners remain retained.

## Native evidence and validation

The final cohort executes three fresh entry fixtures in the unchanged two-CPU
Q35/qemu64 TCG VM:

- Normal entry checks both CPUs and publishes two ordered acknowledgments plus
  separate dispatch completion.
- Withholding acknowledgment after actual target entry causes the coordinator's
  measured timeout. The domain stays poisoned and retained with one acknowledgment.
- A target waiting for that actual poison then attempts the ordinary publication
  path. Publication fails, the first timeout reason remains latched and the domain
  gains neither a second acknowledgment nor completion.

The three runs capture **17 entry observations**, with actual distinct CPU
threads, registers and active roots. Every observation binds all **606,208 root
and slot bytes**, complete startup parameters/page, owner journals and the same
three pinned inactive table extents. The observer uses read-only hardware
breakpoints and injects no instructions, registers or acknowledgments. Valid
checkpoint ordering differences between CPUs are allowed; publication invariants
remain mandatory.

Independent replay rejects **30 altered saved-record controls per fixture**,
**90 total**, covering entry code/data, root bytes, actual memory-type state,
descriptors, identity, current CPU/root, ownership loss, missing evidence,
dispatch/acknowledgment confusion, poison revival and false source certification.
These are offline evidence checks, distinct from the two native failure fixtures.

All three kernels are **1,870,632 bytes**. Their SHA-256 identities are:

| Fixture | Kernel SHA-256 |
| --- | --- |
| Normal | `b589f89f638d5de118146c9baacb1e8cce01a5058f8f871b2b4b53716d702d99` |
| Withheld acknowledgment | `a98b37f0d6a3c45328d444c96c490e43ab5bdb28997824cc5d0dec910c0bc6dd` |
| Late acknowledgment | `5f349d2f1d37944d17f412d322d7857a6cc623cc349971321967e1a145e4fa79` |

The entry component has exact data-only imports, acyclic direct calls, complete
stack records and qualified architectural instruction sites. Its conservative
bound is **1,783 / 8,192 bytes**, including return words, inline flags storage,
fault alignment and hardware exception frame allowance. The original preparation
helper plus gateway remains **7,992 / 8,192 bytes**; that bound is not enlarged.

The [receipt](tools/user-memory/results/stage-4-boot-participant-entry.json)
records **29 leaf commands passing over 1,030 unchanged inputs** in
**1,357.31 seconds**. Five VM protocols execute: these three cases and both
preceding backing/startup protocols. The latter still complete their ordinary
application workloads and retain byte-identical kernel and boot images. The
legacy build-only kernel also retains its original bytes.

The cohort includes two new compiler component checks, prior component/provider/
owner/layout and public-refusal checks, **661 frontend**, **263 semantics** and
**414 memory-model tests**, default ABI, workspace/all-target checking, formatting
and Rust file ceilings. Ignored appearances in ordinary unit groups are not
counted as executed native tests. Peak/limit is **3,105,509,376 / 3,185,197,056 bytes**,
with zero memory events or validation swap. Host protections, VM boundaries and
pinned third-party binaries remain unchanged.

Risk is high for processor entry, cache compatibility, exception descriptors,
ownership and concurrent publication. One agent performed separate review passes
for ABI/code generation, memory/owner state and publication ordering. Independent
ELF/byte parsing, saved-record controls and native execution provide different
forms of evidence; they do not constitute separate-agent or human review.
An initial VM pilot stopped before dispatch because the consumer used the wrong
fixed-MTRR journal offset. The consumer was corrected and the full comparison
retained; that failed pilot is not counted as passing validation.

Reproduce using a fresh output directory:

```sh
rtk scripts/run_bounded.py -- python3 -B linux-kernel/tools/user-memory/run_participant_entry.py linux-kernel/.cache/x86_64/NEW-OUTPUT
```

## Remaining acceptance obligations

The public source/native gate remains closed. These results do not qualify
first-instruction firmware handoff, every NMI/SMI or mode-transition interval,
unsupported/corrupt native handoffs, controller delivery failures, actual exception
and later-writer paths, continuous exclusion or protected-image activation.
The timeout fixture starts a real target and withholds its acknowledgment;
it does not prove every failure before target entry. Those unrun paths remain
acceptance blockers.

Next work must integrate actual entry with the checked source/lifetime protocol
and qualify the remaining hardware and protection invariants. Step 4 and the
original Linux UAPI, Device Tree, distribution, Docker/Podman and VM-host
kernel-replacement acceptance remain unfinished.

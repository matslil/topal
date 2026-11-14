# Ordinary execution after private boot participant entry

`TK-DEC-298` integrates actual secondary-CPU entry with ordinary application
execution in a separate private x86-64 fixture. The boot processor returns with
its original caller stack, callee-saved registers, controls and descriptor/task
state intact. The target CPU remains on its independently retained root and
stack while applications execute and unrelated inactive table banks retire.
Public `InitializeBootParticipants` operations remain refused: this experiment
does not supply a `BootParticipantArrivals` value or protected-image authority.

`TOPAL-REQ-SYSTEMS-KERNEL-IMAGE-001` and
`TOPAL-COMP-SYSTEMS-KERNEL-IMAGE-001` trace through the
[systems design](design/boot-participant-continuation.md) and
`TOPAL-SYSTEMS-BOOT-PARTICIPANT-CONTINUATION-EXPERIMENT-001` to the
[private constructor](../src/topal-compiler/src/systems_boot_participant_continuation.rs),
[context bridge](../src/topal-compiler/src/systems_boot_participant_call_bridge.rs),
[lifetime validator](../src/topal-compiler/src/runtime/kernel_participant_continuation_state.ll),
[read-only observer](labs/qemu/x86_64/participant_continuation_inspect.py) and
[independent reader](tools/user-memory/participant_continuation.py).
Standing systems-only authorization applies; no core-language meaning changes.

## Context and retained owners

The selected fixture enters immediately after the existing retained-table
observation. Its compiler-owned bridge validates the complete original caller
stack before writes, preserves six SysV callee-saved registers, borrows the
separate 8 KiB participant stack and clears live saved-stack references before
return. The caller needs a separately bounded 64 bytes. Initial and late calls
are observed at their actual entry and return instructions; equal captured
contexts establish restoration for the executed paths.

The BSP keeps its original CR0/CR3/CR4/EFER, GDT, IDT and task state throughout
initialization. The constructor never enables and subsequently removes a
protection merely to satisfy historical checks. The AP enters its own qualified
mode and descriptor route. The exclusive boot HPET borrow restores its declared
prior configuration before ordinary execution without resetting its counter.

Armed startup storage cannot use the preceding storage-only validator. The new
explicit profile retains and checks the complete actual armed domain instead.
A 617,984-byte image-owned snapshot binds low code, parameters, roots, all
sixteen slots, support/startup/entry journals, boot observations and processor
inventory. Only hardware accessed/dirty bits in present root entries and the
two used 8 KiB stacks are normalized. Descriptors, mailboxes, unused capacity,
padding and all other bytes remain exact. Independent replay binds that snapshot
to the independently checked completed-entry event, then compares every later
captured domain against it.

The historical boot facts remain historical; ordinary execution can legitimately
change the BSP's mode and active root. Late validation does not treat the saved
initial state as current-state evidence. The observer separately checks the
AP's actual current mode, root, parked code and owned stack through exec/exit and
retirement. All three original inactive banks retain their owners/pins and use
their original whole-retirement contract. Their storage never backs the AP root.

## Native and independent evidence

The [receipt](tools/user-memory/results/stage-4-boot-participant-continuation.json)
records **36 leaf commands passing over 1,042 unchanged inputs**
in **2,088.79 seconds**. All **eight VM protocols** pass: the three new
cases, three preceding terminal-entry cases, and both backing/startup protocols.
Independent replay rejects **67 new altered saved-record controls** (37 normal,
15 withheld and 15 late). The predecessor terminal readers still reject their
90 controls with explicit per-CPU monitor binding.

The matrix also passes **661 frontend, 263 semantics and 414 memory-model tests**,
component/owner/provider/layout and public-refusal checks, default ABI,
workspace/all-target checking, formatting and Rust file ceilings. Ignored
appearances in unit groups are not counted as executed native tests. The five
preceding native kernels and boot images retain their bytes; the legacy kernel
also remains byte-identical in its build-only check.

The new constructor's conservative stack bound is **2,007 / 8,192 bytes**. The
new preparation/gateway/caller bound is **8,064 / 8,192 bytes**, including the
separate 64-byte bridge caller requirement. The preceding preparation/gateway
bound remains **7,992 / 8,192 bytes**. No stack allowance is enlarged.

All three new kernels are **1,872,120 bytes**:

| Fixture | Kernel SHA-256 |
| --- | --- |
| normal | `f3dbeb76a5f509f6d8430d969a15433c6910ddf2e1410b9972a36e8ba8d7a294` |
| withheld | `c33444b9732b5013a50557aff7e7c065ea5780ec5b1ccd0b10e52868405160f6` |
| late | `76243119b0bb44197369839e923fdc824a479682235657e7d21e9b520ee94a53` |

Peak/limit is **1,861,836,800 / 1,861,783,552 bytes**.
`memory.events` records **4,535 maximum-limit events**, with zero OOM
events or kills and zero validation swap. The bounded limit is retained.
Host protections, VM boundaries and pinned third-party binaries remain unchanged.

The normal protocol executes the source-built transfer workload through the
unchanged pinned BusyBox shell, three successful exec replacements, eight checked
console copies and ordinary final-root restoration. Its 33 exec/exit observations
include expected failing exec attempts. Both bridge returns preserve the actual
caller context; 40 later snapshots retain the complete armed domain.

Source-built withheld-acknowledgment and late-acknowledgment fixtures separately
exercise failure. Both failures retain the initial stack borrow; neither reaches
userspace or publishes a lifetime snapshot. The original caller reference, all participant
storage and unrelated inactive owners remain retained. Late publication cannot
revive poison or add completion. These native failures remain distinct from
altered saved-record controls.

The observer explicitly selects each monitor CPU and compares monitor PC, SP and
control registers with that CPU's stopped GDB registers. Switching GDB threads
alone did not select QEMU's monitor CPU in the first pilot. That pilot's
per-CPU-monitor attribution is insufficient and is excluded from final evidence.
Subsequent pilots also corrected 32/64-bit register spelling and reader assumptions
about a valid acknowledgment/completion race and the pre-call adopted state.
The guest protocol completed before those reader corrections; those combined
attempts remain failed validations. No result establishes a reason for an earlier
AI safeguard intervention.

Risk is high for stack identity, processor state, memory/owner lifetime and
concurrent acknowledgment. One agent performed separate ABI/code-generation,
owner/security-invariant and observer/replay reviews. Native execution,
independent ELF/byte parsing and altered saved-record controls provide distinct
evidence; they are not separate-agent or human review. Old profiles retain their
kernel bytes, native validators and public refusal. The monitor attribution correction
also applies to fresh terminal experiments; old saved evidence is not rewritten.

Reproduce in a fresh output directory:

```sh
rtk scripts/run_bounded.py -- python3 -B linux-kernel/tools/user-memory/run_participant_continuation.py linux-kernel/.cache/x86_64/NEW-OUTPUT
```

## Remaining acceptance obligations

The private fixture exercises ordinary continuation without lowering or certifying
public source initialization. Firmware-first-instruction, all NMI/SMI and
mode-transition intervals, malformed/unsupported handoffs, controller delivery
failures, real exception/later-writer paths, continuous exclusion and effective
all-root protection still require qualification. A successful snapshot is not a
proof of continuous exclusion, future safe writes or a production fatal route.

The next implementation must integrate qualified entry with the public typed
source lifetime while satisfying those remaining invariants. Step 4 and the
original Linux UAPI, Device Tree, distribution, Docker/Podman and VM-host
kernel-replacement acceptance remain unfinished.

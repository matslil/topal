# Retained participant entry backing

`TK-DEC-296` implements the [entry-backing design](design/boot-participant-backing.md).
Participant roots can name an ordered collection of separately whole owned
extents. A private native component prepares and retains static entry support
from the completely reconstructed allocated image. It supplies storage rather
than CPU-entry or protected-image authority.

`TOPAL-REQ-SYSTEMS-KERNEL-IMAGE-001` and
`TOPAL-COMP-SYSTEMS-KERNEL-IMAGE-001` trace through
`TOPAL-SYSTEMS-BOOT-PARTICIPANT-BACKING-001` to the
[portable owner collection](tools/user-memory/boot_participants.py),
[compiler/static binding](../src/topal-compiler/src/systems_boot_participant_backing.rs),
[native constructor](../src/topal-compiler/src/runtime/kernel_participant_backing.ll)
and [independent reader](tools/user-memory/participant_backing.py). Systems-only
design follows standing chat authorization. No core language operation or
existing source-entry meaning changes.

## Whole backing and lifetime

The current BSP hierarchy uses three contiguous pages and a separate MMIO
directory, with GDT/IDT/pointer storage between them. The model now requires an
explicit whole owner for every supporting-root member and exact sharing, rather
than inventing a contiguous allocation or changing the BSP root/context binding.
Existing frame issuers, leases, USER admission and native startup refusal retain
their meaning.

The opt-in support profile owns one separate 16,384-byte root and a 589,824-byte
static slot region. Each of sixteen slots reserves two stack pages, one mailbox
page and six exception-support pages. The complete actual firmware inventory,
including the BSP, selects records; unused slots stay zero and retained. These
are image-owned boot-domain resources, with no frame tokens or allocator release.
They are independent of the inactive image banks that retire normally.

Before writes, native checks bind actual symbols, mutable image roles, loaded
zero bytes, complete RAM provenance without conflicting claims, disjoint ranges
and boot/resource/ordinary-allocator exclusion. The provider validates every
original bootstrap table word, then constructs an independently rebased legacy
root. It writes/reads per-slot identity and backing records, verifies all stack,
exception and padding bytes, and revalidates the complete domain before table
retirement. The root remains inactive. Zero exception storage does not represent
initialized handlers, and the legacy root does not provide image protection.

## Native evidence and review

The two-CPU VM passes complete readback of **41 snapshots**: seven table phases,
33 ordinary syscall-entry checkpoints and final root restoration. The workload
completes three successful exec replacements and eight checked console copies.
Every snapshot binds all 16,384 root bytes and 589,824 slot bytes, the complete
native journal, actual ELF symbols, retained firmware identity, allocator
reservations and ordinary-owner exclusion. The root is at **44,982,272**, slots
at **44,998,656**; both remain retained after the unrelated banks retire.

The independent reader rejects **14 altered saved-record controls** covering
root edges/unused words, stack/exception bytes, mailbox identity/tail, unused
capacity, generation, missing evidence, region aliases, firmware conflicts and
claimed activation. These are offline checks, not injected native failures.
The retained-table and startup-page readers also pass their existing controls.

The new kernel is **1,851,392 bytes**, SHA-256
`2b3522a9ba8f185e5925bd672ac1c54a6888eb7cc09d05ed75846aeffc4e160d`.
Its closed helper bound is **3,896 bytes**, plus the unchanged 4,096-byte gateway
window, for **7,992 of 8,192 bytes**. The instruction validator retains its
control-write prohibition; no new privileged observation site is added.

A separate fresh VM reruns the preceding startup-storage protocol. Its kernel
retains SHA-256
`0678e5f55ee880714135a7efc51cd67aab05a26e1d647cd09c5d11424c71eadd`;
its complete boot image retains SHA-256
`65b6f7860ff61a4e0a1d8cc5eff0b8e300ea8965d8a0a7f1d2db4c9cf0ba2e38`.
That runtime and independent reader both pass.

The [receipt](tools/user-memory/results/stage-4-boot-participant-backing.json)
records **22 leaf commands passing over 1,017 unchanged inputs** in
**981.56 seconds**. Both native VM tests execute separately from their ignored
appearances in ordinary unit groups. Two new component tests and the preceding
two startup-storage component tests pass, together with four independent reader
commands. The fourteen-command predecessor matrix passes **661 frontend, 263
semantics, 331 user-memory and 83 process-memory tests**, participant/compiler/
provider/owner/layout regressions, default ABI, workspace/all-target checking,
Cargo/included-file formatting and Rust file ceilings. Three old backing VM
tests remain ignored and are not counted as executed native evidence.

This increment adds four owner-collection models, four byte-counterexample
models and two compiler component tests. The legacy build-only kernel remains
1,767,200 bytes, SHA-256
`28057d5606b6c59f704e861b2e22d0b6dd04e79f9d07ff4933546695214204c1`.
The full cohort peaks at **1,554,182,144 / 3,244,982,272 bytes**, with zero memory
events or validation swap. The two-CPU VM and host resource/security boundaries
remain unchanged.

Risk is high for image-derived ownership, noncontiguous table closure and lifetime
through ordinary execution. Separate single-agent self-review checked higher-level
ownership/publication/fatal intent, declared subregions, original/rebased table
topology, complete initial zero/provenance/exclusion checks, exact native records,
unused capacity, later full verification and byte-identical predecessor behavior.
Independent ELF/byte parsing, model counterexamples and read-only VM observations
provide separate evidence; they do not replace native enforcement or human review.

Reproduce with a fresh lab directory:

```sh
rtk scripts/run_bounded.py -- python3 -B linux-kernel/tools/user-memory/run_participant_backing.py linux-kernel/.cache/x86_64/NEW-OUTPUT
```

## Remaining work

Consume proven startup/storage backing into actual generated participant entry;
initialize real/protected/long-mode exception paths, validate each target's own
identity/capabilities/mode, publish ordered acknowledgments, and qualify bounded
dispatch/arrival and retained late-entry/fatal behavior. The source native gate
remains closed until the complete realization is qualified. This stage sends no
startup request and grants no arrival, scheduler, hotplug or protection witness.

Malformed native handoff, unsupported membership, changed live storage and
failure/asynchronous paths have not been exercised as negative native cohorts
here. Those coverage gaps remain acceptance blockers. All-root/alias/writer/CPU
protection and production qualification also remain required. Step 4 and the
original full Linux interfaces, Device Tree, distribution, Docker/Podman and
VM-host acceptance are unfinished.

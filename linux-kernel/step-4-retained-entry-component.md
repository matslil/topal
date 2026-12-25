# Retained exception entry component

`TK-DEC-316` implements the component part of
`TOPAL-SYSTEMS-BOOT-DOMAIN-RETAINED-ENTRY-001`, refining
`TOPAL-REQ-SYSTEMS-KERNEL-IMAGE-001` and
`TOPAL-COMP-SYSTEMS-KERNEL-IMAGE-001`. Standing systems-only authorization
applies; core-language meaning is unchanged. See the
[design](design/retained-exception-entry.md) and
[qualification receipt](tools/user-memory/results/stage-4-retained-entry-component.json).

The preceding native reentry cases use different NMI/ordinary stacks. The pinned
[QEMU implementation](https://github.com/qemu/qemu/blob/v10.2.2/target/i386/tcg/seg_helper.c)
reloads the selected IST stack top for each entry, so those cases cannot certify
same-IST nesting. The [Linux stack documentation](https://docs.kernel.org/arch/x86/kernel-stacks.html)
also describes this limitation. Source review identifies the obligation; it does
not supply hardware qualification.

## Component and review

The [compiler component](../src/topal-compiler/src/systems_boot_domain_retained_entry.rs)
reserves the top 128 bytes of each existing 4096-byte region for hardware landing
and early entry. A reference-free leaf checks saved SS before any retained write.
For a nonzero selector it copies all seven normalized words from `top - 56` to
`top - 184`; the shim then pivots/aligns the stack and calls the anchored adapter.
The raw interrupted R15 argument survives the leaf. Nonzero SS does not admit
context or ownership: the complete existing validation remains necessary.

Saved SS zero rejects the unsupported nested source in this pinned profile.
That path reaches the local non-returning CLI/HLT loop without another compiled
call, retained-frame store, shared access, record or acknowledgment. One temporary
call word is contained within the 64 actually used landing bytes. The lower
3968 bytes remain available for the retained frame and independently bounded
compiled work. The complete integrated runtime budget is still unqualified.

Review separately checks requirements/authority, all vector/error layouts,
source/destination bounds, register liveness, branch/relocation targets and
non-returning behavior. This is a single-agent review across those dimensions;
no independent reviewer or native execution is claimed. The fixed landing avoids
rebasing a live TSS pointer, but consumes stack capacity and leaves the early
copy interval to separate qualification. It is not a general nesting solution.

## Validation

The [tests](../src/topal-compiler/src/systems_boot_domain_retained_entry_tests.rs)
check all 256 vector blocks, both hardware-error layouts, the complete copy and
dispatch bytes/references, preserved anchor, pivot/alignment and stop loop.
Both preceding vector inspectors reject the new object. Nine altered generated
objects are rejected, and the image linker refuses the distinct new role.
No image plan, constructor, existing validator, adapter or selected vector changes.

A source-built ordinary C harness executes the exact copy/rejection leaf on
host-owned buffers: **5120 cases**, comprising **4096 exact copies** and **1024
store-free rejections**. It checks every buffer byte, including source and
surrounding canaries. Five malformed generated leaves fail that same harness.
A separate audit confirms each failure is a normal exit with code 1 or 2.
The host programs execute no privileged instruction, hardware exception entry
or stack pivot; their evidence cannot be promoted to native kernel execution.

The [bounded runner](tools/user-memory/run_retained_entry_component.py) passes
**48 selected compiler tests**, **406 USER-memory tests**, **83 process-memory
tests** and **one separately requested preservation-construction test**: **538
tests in total**. Non-test compiler checking, formatting, Rust file size and
whitespace also pass. All preceding selected compiler test names are retained.
The cohort covers **1003 unchanged source inputs** in
**537.30 seconds**. Its approved 1455 MiB wrapper retains host reserve,
disables cgroup swap and records peak **1408987136 bytes**,
with zero memory-max events or OOM kills.

Fresh construction reproduces all three preceding record-reentry `kernel.elf`
and `bzImage` pairs byte-for-byte. Current public readers replay **ten** preceding
actual VM captures with their exact summaries and saved controls, without new
VM execution or relabeling their contracts. The readback audit takes
**71.08 seconds** under its separate 1043 MiB wrapper.

The first qualification attempt passed all 34 selected domain tests, then its
receipt collector rejected Cargo's same-line test/path output. The collector was
fixed and the complete cohort rerun. That failure and its resource counters are
retained separately; it was neither a compiler failure nor an OOM kill.

## Remaining acceptance obligations

The component is unselected and public initialization remains refused. Complete
native frame geometry, constructors/validators/adapters/records/readers and stack
budgets must be integrated together before candidate execution. Actual same-IST
reentry after retention, interrupted publication, pending disposition, immutable
records/owners and separately observed halt remain required native evidence.

The original landing remains live until the full copy exists. Arbitrary same-IST
asynchronous entry in that interval is unqualified; an SS check cannot restore
an already overwritten landing. Fault-free backing and independent treatment of
machine-check/debug/firmware and other asynchronous classes remain blockers.
Continuous lifetime, all-root/alias/future-writer protection, production
activation and the original distribution/UAPI/DTS/container/VM-host goals remain
unfinished. No reset, retry, restart, release or reclamation is introduced.

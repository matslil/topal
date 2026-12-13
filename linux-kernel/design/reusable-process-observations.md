# Reusable prepared-process observations

Status: systems-only direction adopted under standing chat authorization;
implemented and physically qualified (`TK-DEC-247`); see the
[qualification report](../step-4-reusable-process-observations.md).

The prepared single-threaded PID-one process has stable process, thread and
parent observations. Repeated or reordered queries after qualified startup
must observe those retained facts rather than advance a shell-specific call
sequence. The private process owner imports the prepared identity; integer
values and mutable user auxiliary bytes do not grant process authority. In
this profile PID and TID are one and parent PID is zero. Exec retains these
facts and terminal process-table erasure releases their witness. PID namespaces,
process creation, thread groups and mutable identities remain later work.

The prepared system-information view also belongs to the selected artifact,
not an application or output address. Repeated native uname queries expose the
same six 65-byte fields already admitted by the existing profile. The adapter
checks the complete 390-byte writable destination before publishing any byte;
inaccessible/overflowing candidates return EFAULT and preserve process state.
This complete-transfer qualification does not establish partial fault-copy
behavior. Zero padding, all terminators, exact field order and native layout
belong to the ABI adapter. Host system values must not substitute for guest
identity. Broader UTS namespace mutation remains later work.

Queries ignore unused native argument registers, preserve all non-result
registers, retain no caller pointer and do not mutate startup, descriptor,
signal, cwd or image state. They may run across successful exec generations.
The first-image predecessor keeps its existing startup preparation; after the
process table is constructed and startup completes, shared services take over.

Qualification shall execute repeated/reordered PID/TID/parent and uname
queries before and after replacement, complete native bytes and boundary/fault
cases, continued inherited state and terminal rollback. Unmodified BusyBox
shall query system identity and run replacement shells which observe their PID
and execute further commands. Portable meaning remains retained process and
system views; target providers own selectors, widths, records and checked
copies. Core language semantics are unchanged.

Risk is high because kernel-owned identity and user writes are compatibility
and isolation boundaries. Review checks imported authority, observation-only
behavior, complete writable extents, immutable source provenance, native error
and register behavior, exec retention and terminal erasure. The pinned Linux
`kernel/sys.c` PID and uname implementations and existing process/UTS ABI
records are the primary comparison inputs.

## TK-X64-UTSNAME-001

TK-DEC-367 refines TK-DEC-247 and
[TOPAL-SYSTEMS-STATIC-PROCESS-UNAME-001](../../spec/systems-profile.md#topal-systems-static-process-uname-001--reusable-immutable-system-view).
Keep the six named values in the prepared view. The current source
handler admits just one set of strings. Use the same sealed profile
for checking that declaration and preparing compiler data. Keep the
expected test bytes independent. A future target can supply a different
machine name and its own layout without changing the observation owner.

The [x86-64 adapter](../knowledge/x86_64/abi-and-entry.md#lk-x64-uname-001--system-identity)
consumes already selected fields as unterminated byte lists. Require at
most 64 nonzero octets per field and add the terminator and zero fill.
Reject malformed input without a record. The encoder can exercise other
field lengths on synthetic data. That grants no authority to select an
alternative guest identity.

Keep record formation separate from delivery. An absent or inconsistent
capacity observation gives no application result. A measured writable
prefix shorter than 390 gives `-EFAULT` without a candidate. Otherwise
only the transfer owner receives the candidate. Confirm zero only for
an exact receipt including every padding byte. Never turn a missing or
contradictory receipt into success or a reported application fault.
This data comparison cannot establish caller access or a native copy.

## TK-LINUX-PROCESS-OBSERVATION-001

TK-DEC-368 extends TK-DEC-247 to the existing
[child](../../spec/systems-profile.md#topal-systems-static-process-child-001--owned-serialized-child-creation)
and [cooperative pair](../../spec/systems-profile.md#topal-systems-static-process-pair-001--owned-cooperative-handoff-and-blocking-wait)
profiles. Follow [retained observations](../../spec/systems-profile.md#topal-systems-static-process-identity-001--retained-process-observations)
on every call. The private owner supplies two facts from one validated
snapshot, the active PID and the PID of a live child if one exists.
Missing active state cannot supply an answer. An exited relationship
may still be waitable, but it supplies no live child.

The portable result is ordered as process, thread, parent. For the
initial parent it is `(1, 1, 0)` even while a live child is parked.
For the active child it is `(n, n, 1)` only when the live relationship
also names `n` and `2 <= n <= 2147483647`. A malformed live ID,
a disagreement or a missing relationship for an active child leaves
no result. Numerical agreement cannot establish liveness or ownership.
The owner checks both, preserves the witness across exec and erases it
at release. An ID can be reused after reaping. The [allocator](source-process-identity-transition.md)
supplies a successor cursor and the [structured history](../../spec/systems-profile.md#topal-systems-structured-process-identity-001--nested-source-identity-history)
counts creations. Neither determines the currently running process.

Keep the [x86-64 mapping](../knowledge/x86_64/abi-and-entry.md#lk-x64-process-id-001--process-thread-and-parent-observations)
in the target adapter. Reject observations outside the unsigned 64-bit
register domain before taking the low word. Use the existing V6 selector
once and distinguish an unrelated operation from a selected query with
missing state. Neither case supplies a numeric application result.
Another target can keep the same portable projection and supply its own
selector width, vocabulary mapping and scalar return rules.

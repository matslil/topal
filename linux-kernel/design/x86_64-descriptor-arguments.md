# Arguments for close and descriptor duplication

TK-DEC-351 applies the [existing alias and close rules](source-descriptors.md)
to the x86-64 LP64 entry arguments. Use the same slot and
description owners for these requests and the [control commands](x86_64-descriptor-control.md).

## TK-X64-DESCRIPTOR-ARGUMENTS-001

Use unsigned register images for the supplied arguments. Reject a
synthetic value outside the 64-bit domain. Use the low 32 bits for
each descriptor and the `dup3` flags. Keep the table limit with the
process owner.

1. `close` and `dup` select one slot. Validate liveness. Close proposes
   one release. Duplication proposes the lowest free slot and clears
   its close-on-exec bit.
2. `dup2` validates liveness even when the normalized numbers are
   equal. In that case preserve the slot, its flag and the current
   serial. A distinct target takes the source description with a new
   serial and a clear flag.
3. `dup3` first rejects flags other than zero or `O_CLOEXEC` (bit 19)
   and equal normalized descriptors with `EINVAL`. This precedes
   descriptor lookup, including for two identical out-of-range numbers.
   Select the flag from the validated word.
4. Either replacement requires a live source and an in-range target.
   Return `EBADF` if either check fails. For a distinct valid target
   use the existing alias plan. Confirm the new reference and any
   displaced release in the same operation. Failed confirmation keeps
   the source and the previous target unchanged.

The adapter supplies the selected source and target numbers, whether
a distinct target is required and an optional close bit. An absent
close bit indicates an invalid replacement request. Another architecture
can normalize its own argument widths and flags. The shared table also
rejects a close-on-exec request that allows self-replacement.

See the [pinned source](../baseline.md), `fs/file.c` at `dup`, `dup2`
and `ksys_dup3`, `fs/open.c` at `close`, and the
[existing x86-64 adapter](../../src/topal-compiler/src/systems_file_descriptions.rs).
See the [duplication](../../spec/systems-profile.md#topal-systems-static-process-fd-duplication-001--alias-allocation-and-replacement)
and [release](../../spec/systems-profile.md#topal-systems-static-process-fd-close-001--release-exec-filtering-and-reclamation)
rules. A separate [numeric compiler check](../../spec/systems-profile.md#topal-systems-numeric-runtime-001--owned-temporary-numeric-runtime)
may verify the two decisions on unsigned arguments. It cannot authorize
a call or establish a runtime resource bound for the complete operation.

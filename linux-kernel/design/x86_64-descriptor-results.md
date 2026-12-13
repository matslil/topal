# Returning descriptor results

TK-DEC-352 connects the [table and owners](source-descriptors.md) to
the [x86-64 result convention](../knowledge/x86_64/abi-and-entry.md#lk-x64-syscall-001--native-syscall-register-contract).
It covers slot assignment, [close and duplication](x86_64-descriptor-arguments.md)
and [descriptor controls](x86_64-descriptor-control.md) on an admitted
table. Pathname errors and pipe capacity still require their own owners.

## TK-VFS-DESCRIPTOR-RESULT-001

Accept the **current** table, a plan from the table owner, the actual
owner report for this operation and the provider's fixed encoding.
First check the current table against the selected profile. Use
`slots-finish` to verify the original snapshot, acquisition and ordered
releases. Never translate a provisional `Assigned` from `slots-reply`.

Produce the table and optional result together. Only successful
completion carries the new state. For a descriptor error keep the
current state and return the encoded error. For an owner mismatch,
a stale plan, invalid model input, incomplete lookup or delegated
operation, keep the current state and return no number. This applies
also to exec and retirement, even with a complete report. They use
the existing lifecycle operations. The caller must retain all original
owners in these cases. `None` and `Some 0` have distinct meanings.

The process owner supplies the trusted plan and encoding. A constructed
record cannot establish provenance or authority. The model still relies
on serialized publication of all owners.

## TK-X64-DESCRIPTOR-RESULT-001

Use the sixteen-slot profile and express the result as a signed integer
before register delivery. Other providers can supply their own encoding.
The portable table contains no target error numbers.

| Confirmed outcome | x86-64 Linux result |
| --- | --- |
| Assignment or live self-duplication | Selected slot number |
| Close or flag change | 0 |
| Flag observation | 1 for `FD_CLOEXEC`, otherwise 0 |
| Status observation | Unsigned 32-bit status widened to a signed 64-bit result |
| Invalid descriptor | −9 (`EBADF`) |
| Invalid argument | −22 (`EINVAL`) |
| No eligible free slot | −24 (`EMFILE`) |

Check status width both on assignment and observation. A missing
or unrepresentable status withholds the result and leaves the current
table intact. Width alone cannot admit a new open mode.
See the [pinned sources](../baseline.md),
`include/uapi/asm-generic/errno-base.h`, `include/uapi/asm-generic/fcntl.h`,
`include/linux/fs.h` (`file.f_flags`) and `fs/fcntl.c` (`do_fcntl`).
The [descriptor rules](../../spec/systems-profile.md#topal-systems-static-process-fd-table-001--owned-descriptor-and-description-state)
also require native entry and return behavior. The value comparison
alone cannot qualify it.

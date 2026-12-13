# Descriptor control in Topal

TK-DEC-350 connects the [reusable descriptor profile](reusable-static-file-descriptions.md)
to the [shared description rows](source-descriptors.md#tk-vfs-description-status-001).

## TK-X64-FCNTL-001

For the x86-64 LP64 `fcntl` binding, represent each argument register
by an unsigned 64-bit integer. An out-of-range model value has no
decoded descriptor. For valid inputs take the low 32 bits of the
unsigned descriptor and command. Interpret the low 32 bits of the
third argument as signed for a duplication minimum. The profile rejects
negative values just as `f_dupfd` rejects the converted unsigned value
against the sixteen-slot limit. Use only the low bit for a flag change.
Ignore the argument for observations.

| Command | Native value | Action |
| --- | ---: | --- |
| `F_DUPFD` | 0 | Duplicate at or above the minimum with a clear close bit |
| `F_GETFD` | 1 | Observe the slot's close bit |
| `F_SETFD` | 2 | Change only that bit |
| `F_GETFL` | 3 | Observe the description's status |
| `F_DUPFD_CLOEXEC` | 1030 | Duplicate at or above the minimum with a set close bit |
| `F_GETPIPE_SZ` | 1032 | Refer the live pair to the pipe owner |

The binding derives a request with named fields. Exactly one
operation can be selected. An absent flag change is distinct from
clearing the bit. Unsupported commands select no operation. Other
architectures can map their own numbers and widths to the same fields.

## TK-VFS-DESCRIPTOR-CONTROL-001

Check the normalized descriptor against the current table before
handling the action. An absent slot yields `EBADF` even with an
unsupported command or invalid minimum. A live slot with no selection
or conflicting selections yields `EINVAL` unchanged. Observing a slot
or status leaves all positions, flags, references and serials intact.
A successful flag change returns zero and affects only that slot.
At the Linux boundary the flag is zero or `FD_CLOEXEC`.

Use the existing duplication plan. An invalid minimum yields `EINVAL`,
exhaustion yields `EMFILE`, and a valid allocation requires the original
source owner to confirm the new serial before publication. Report the new
slot on success. A capacity request cannot derive the presence or size
of a pipe from a descriptor number or status word. The pipe owner still
has to validate the live endpoint and return its actual capacity.
Leave commands such as `F_SETFL` outside this profile.

## References

The [pinned source](../baseline.md) defines these operations in
`include/uapi/asm-generic/fcntl.h`, `include/uapi/linux/fcntl.h`,
`fs/fcntl.c` (`fcntl` and `do_fcntl`) and `fs/file.c` (`f_dupfd`).
Compare the existing [descriptor adapter](../../src/topal-compiler/src/systems_file_descriptions.rs)
and [pipe adapter](../../src/topal-compiler/src/systems_process_pipes.rs).
The [table](../../spec/systems-profile.md#topal-systems-static-process-fd-table-001--owned-descriptor-and-description-state),
[duplication](../../spec/systems-profile.md#topal-systems-static-process-fd-duplication-001--alias-allocation-and-replacement)
and [flag](../../spec/systems-profile.md#topal-systems-static-process-fd-flags-001--slot-flags-and-description-status)
rules remain in force.

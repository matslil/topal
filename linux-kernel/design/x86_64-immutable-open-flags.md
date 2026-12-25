# x86-64 arguments for immutable opens

TK-DEC-348 supplies the first step of [TK-VFS-OPEN-001](source-boot-open.md).
It keeps native flag encodings out of the [access policy](source-file-open-plans.md)
and [descriptor table](source-descriptors.md). Other architectures can supply
their own decoding for the same three facts.

## TK-X64-OPEN-FLAGS-001

For native LP64 `open` and `openat`, represent a register value as an
unsigned 64-bit integer. Reject out-of-range model inputs. Take the low
32 bits before interpreting any flag. This covers the previously qualified
[immutable access profile](readonly-open-access.md).

| Low word field | Use |
| --- | --- |
| Access mode in bits 0 and 1 | Preserve read-only, write-only and read/write. Exclude mode three. |
| `O_NOCTTY`, bit 8 | Admitted. No controlling terminal exists in this view. |
| `O_NONBLOCK`, bit 11 | Retain in status. |
| `O_LARGEFILE`, bit 15 | Admitted. LP64 sets it in status even if omitted. |
| `O_DIRECTORY`, bit 16 | Require a directory and retain in status. |
| `O_NOFOLLOW`, bit 17 | Retain in status. In a linked view also select the final link itself. |
| `O_CLOEXEC`, bit 19 | Set the slot flag only. |

Reject any other low bit in this profile. In particular a request for
creation, truncation, append, `O_PATH` or an anonymous temporary file
cannot reach the immutable copy or lookup path. Leave the disposition of
requests outside this profile to the owning adapter. Linux supports
broader operations and can ignore unknown bits on these calls.

Only a decoded mode supplies the portable facts `(write requested,
directory required, close on exec)`. Preserve both kinds of write intent
through decoding. Both require the same access check for this view.
Admission precedes name copying. Keep the facts together with the copy
result until the slot and lookup have consumed them. An unsupported
request cannot become a read through a default value.

The status projection is a candidate for the description owner after
a successful read-only open. It includes neither `O_CLOEXEC` nor
`O_NOCTTY`. Neither write mode can yield status for a new immutable
description. The [description table](source-descriptors.md#tk-vfs-description-status-001)
retains the candidate through aliases. Native publication and observation
still need separate evidence.

## TK-X64-OPEN-LINK-001

TK-DEC-375 adds a fourth fact for [opens through a directory link](source-boot-open.md#tk-vfs-open-link-001).
Use the same validated register image for the access mode, directory
requirement, close flag and final follow choice. Follow by default.
Clear that choice when bit 17 is set. Both write modes need the choice
even though neither supplies a status candidate. Keep `O_PATH` outside
the profile. Use the [pinned result order](../knowledge/x86_64/abi-and-entry.md#lk-x64-open-link-001--opening-a-directory-link)
and supply −40 for `ELOOP`. Other targets can bind their own flags and
error values without changing the walker.

## Source and trace

The [pinned kernel](../baseline.md) supplies `include/uapi/asm-generic/fcntl.h`
and `include/uapi/asm-generic/Kbuild`. See `fs/open.c` at `open`, `openat`,
`build_open_how`, `build_open_flags` and `do_dentry_open`, plus
`include/linux/fcntl.h` at `force_o_largefile`. Compare the
[existing adapter](../../src/topal-compiler/src/systems_process_namespace.rs)
at `emit_open` for the unextended mask `0x000b8903`. The
[open](../../spec/systems-profile.md#topal-systems-static-process-path-open-001--independent-read-only-opens),
[access](../../spec/systems-profile.md#topal-systems-static-process-path-open-access-001--access-intent-in-a-read-only-filesystem-view)
and [slot flags](../../spec/systems-profile.md#topal-systems-static-process-fd-flags-001--slot-flags-and-description-status)
rules remain unchanged.

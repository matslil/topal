# Reading Device Tree properties

TK-DEC-327 implements part of [LK-DT-005](../knowledge/common/device-tree.md#lk-dt-005--reading-the-system-tree-through-files).
Applications follow `/proc/device-tree` to the system tree. The firmware
service operates below that root. Its input is one immutable result of
`decode` and an ordered list of component byte strings. It never consults
a host path or decodes a binding to find the original bytes.

## TK-FIRMWARE-FILE-001

Use the [read-only namespace](reusable-readonly-namespace.md) for path
resolution and the [object model](topal-kernel-architecture.md#tk-kernel-object-001--kernel-objects-and-linux-handles)
for lifetimes. The VFS resolves mounts, symlinks, repeated separators and
dot components, checks directory search and file access, and retains the
exact tree for as long as any open description needs it. A native adapter
must check permissions before exposing contents, including any restricted
property. No tree offset, name or Topal value grants access by itself.

For a validated snapshot, an empty component list selects its root.
Use the actual root offset, including when padding tokens precede it.
A child matches both its parent and its complete name. A property matches
both its owner and its complete key. Keep unit addresses, case and byte
order. A disabled or unbound node still has a directory. Aliases contain
bytes like other properties.

| Input or observation | Lookup result |
| --- | --- |
| Decoder rejected the tree | `TreeUnavailable` |
| Named child only | `TreeDirectory` with that node's offset |
| Named property only | `TreeProperty` with owner, key and original bytes |
| Neither | `TreeMissing` |
| Property and child with the same name | `TreeConflict` |
| Another component after a property | `TreeNotDirectory` |
| Empty, dot, dot-dot, embedded slash or NUL, non-byte or more than 255 bytes | `TreeInvalidName` |

Stop at the first failed lookup. The conflict result leaves naming policy
open until there is Linux evidence for it. Never silently pick one object.
These results describe the internal interface. The syscall adapter owns
error selection and ordering.

Read a resolved property at an explicit position and count. For nonnegative
inputs return `FileBytes` with the full file length and the bytes at indexes
in the half-open interval from position to position plus count. The
calculation uses exact integers. A zero count or a position at or beyond
the end yields no bytes. An empty property returns length zero and no
bytes. Reject a negative interval with `InvalidInterval`. A directory
or failed lookup returns `NotProperty`. The open description advances only
by bytes actually transferred on a sequential read. A positional read
leaves it unchanged.

This is the portable file content service. It requires no new language
elements. The system tree, each detached tree and a raw boot blob have
distinct provenance. The [hosted system tree](firmware-snapshot-identities.md#tk-vfs-firmware-namespace-001)
now connects the bytes to the boot namespace. Publishing the procfs
link, mounting live sysfs, deciding access under credentials, delivering
native records, adding generated properties, handling overlays and
verifying actual file operations on the reference and replacement
kernels remain separate work.

## TK-FIRMWARE-DIRECTORY-001

TK-DEC-328 adds `firmware-list`. Walk the same components as
`firmware-lookup` in the same immutable snapshot. Selecting a property
returns `DirectoryFailure TreeNotDirectory`. Preserve the first lookup
failure in `DirectoryFailure`, including a decoder rejection.

For a directory return `DirectoryEntries` with its node offset and one
row per immediate entry. An empty list is a successful result. Each row
holds an offset, the exact name bytes and an optional length.

| Entry | Offset | Length |
| --- | --- | --- |
| Property | Owning node | `Some` of the byte count, including zero |
| Child directory | Child node | `None` |

Resolve each name with the same component check and lookup used for a
single path. If a name is invalid or ambiguous, fail the entire listing
without returning a prefix. A conflict in one directory does not prevent
an unambiguous lookup elsewhere. Include disabled devices and retain
unit addresses. Keep property order followed by child order for repeatable
comparisons. This internal order makes no claim about Linux traversal order.

The VFS owns search and read permissions, dot entries, inode numbers,
directory cookies and the [native record rules](reusable-readonly-namespace.md).
No row contains a property value. Compare visible names and kinds against
Linux separately from testing cookie progression. Before using this service
in the kernel, bound work and storage for the snapshot and retain its
identity across calls on an open description.

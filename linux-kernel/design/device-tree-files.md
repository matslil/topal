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
now connects the bytes to the boot namespace. The [procfs binding](#tk-linux-device-tree-link-001)
selects the same objects. Publishing the live link, mounting sysfs,
deciding access under credentials, delivering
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

## TK-LINUX-BOOT-FDT-001

TK-DEC-372 implements [LK-DT-006](../knowledge/common/device-tree.md#lk-dt-006--raw-boot-tree-file)
for one immutable boot image. Separate the raw file from the
[system hierarchy](firmware-snapshot-identities.md#tk-vfs-firmware-namespace-001).
The Linux binding owns the name, mode and checksum convention. The
[boot owner](topal-kernel-architecture.md#tk-kernel-boot-001--construction-graph-and-capability-refinement)
must first finish all required sanitization, retain a trusted reference
checksum for that image and pin its exact declared extent. Do not retain
a pre-sanitization copy to serve reads. The hosted checks use invented
data with no sensitive properties.

1. With no boot image, omit the file. With an image, require the
   reference and a fresh checksum over every byte, including padding.
   Distinguish missing evidence, invalid input and a mismatch. A
   mismatch needs a warning from the owner. Never derive a replacement
   reference from the bytes being checked.
2. Require the current [decoder](../kernel/firmware/device-tree.t)
   to accept the complete byte list, including its length. This
   restricts the Topal profile even where Linux only checks a header.
   Retain the original bytes with a fresh object number. Use no node
   or property identity for this file.
3. Attach `fdt` under `/sys/firmware` in a candidate namespace, with
   or without `devicetree/base`. A missing file leaves the original
   rows intact. Require [whole-tree validation](source-namespace.md)
   before adoption. A conflicting name or reservation cannot publish
   a partial result.
4. Match the regular file's identity, length, mode `0400` and single
   link to the retained object. Require an affirmative decision for
   this same object from the [access owner](topal-kernel-architecture.md#tk-kernel-security-001--credentials-and-policy).
   Supply its original bytes to the immutable file service only after
   both checks. A successful lookup or checksum cannot grant access.

The serialized owner must keep these observations together for one
mount and generation. Outstanding work includes trusted boot capture,
early transformations, warning delivery, live credentials, mount
lifetimes and qualified guest reads. This service changes no language
semantics and has no target-specific register or memory assumptions.

## TK-LINUX-DEVICE-TREE-LINK-001

TK-DEC-373 maps [LK-DT-007](../knowledge/common/device-tree.md#lk-dt-007--the-procfs-system-tree-link)
onto the [VFS directory link](source-namespace.md#tk-vfs-directory-link-001).
Add the delegated `proc` directory to the boot rows only when mounted.
Give the VFS its binding only when procfs confirms the entry and the
system tree owner has reserved the root object in that mount view.
Keep the name `device-tree` and target `/sys/firmware/devicetree/base`
in the Linux adapter. Start each fresh Linux lookup with 40 expansions.
A negative or missing publication decision must leave the ordinary
delegated path to its owner. No raw image, detached tree or convenient
string prefix can replace a system root.

For an [immutable open](source-boot-open.md#tk-vfs-open-link-001),
retain the mount view through base selection. Check it against the
same snapshot that provides the property or directory owner. Preserve
the [last-component choice](x86_64-immutable-open-flags.md#tk-x64-open-link-001)
even for a write. Neither the link name nor its directory number
is a file backing or an acquisition receipt.

For `readlink` or `readlinkat` on a nonempty copied name, reject an
invalid capacity before walking. Select the final link without
following it. The owner must confirm read access for this directory and
component. Prepare at most the requested number of bytes, with no added
zero. Count only a completely confirmed delivery of the prepared bytes.
An unresolved delegation, missing decision or wrong receipt supplies
no application result. Use a typed failure for a nonlink or traversal
limit. The syscall adapter owns error mapping, native arguments, copy
faults and the distinction between absent evidence and a denial.

Actual procfs mount and inode lifetimes, security decisions, link
metadata, empty-path descriptor requests, native publication and guest
checks remain open. The separate [bounded initial fallback](bounded-static-elf-initial-readlinkat-fallback.md)
is unchanged.

## TK-X64-READLINK-001

TK-DEC-374 applies [LK-X64-READLINK-001](../knowledge/x86_64/abi-and-entry.md#lk-x64-readlink-001--link-read-arguments-and-results)
to a preselected operation. Supply a checked current directory or
descriptor object, a synthetic pathname prefix, the path limit and the
remaining link allowance. The x86-64 adapter checks a complete unsigned
word and sign-extends the low 32 bits of the requested capacity. A
value outside the register domain is missing evidence.

| First established outcome | Native result |
| --- | ---: |
| Nonpositive capacity or ordinary nonlink | `EINVAL` (−22) |
| Missing copy byte or reported delivery fault | `EFAULT` (−14) |
| Name without terminator at the bound or oversized component | `ENAMETOOLONG` (−36) |
| Missing name, invalid base or non-directory | `ENOENT` (−2), `EBADF` (−9) or `ENOTDIR` (−20) |
| Expansion beyond the allowance | `ELOOP` (−40) |
| Positive access decision and exact delivery | Confirmed prefix length |

Use the [VFS copier](source-boot-open.md#tk-vfs-open-001) only after
size admission. Empty names, unsupported or delegated objects and
missing owner evidence have no numeric result here. Require no access
or delivery observation after a terminal lookup failure. Require matching
access before accepting a reported delivery fault. A receipt and a fault
together contradict one another. Keep the error for a denied operation
with the credential owner. No test in this mapping induces a fault or
uses an address. Native activation still needs the syscall selector,
live base selection, transfer and security checks.

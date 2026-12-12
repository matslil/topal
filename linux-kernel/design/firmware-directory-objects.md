# Binding a firmware listing to Linux directory records

TK-DEC-331 connects [firmware names](device-tree-files.md#tk-firmware-directory-001)
to the [VFS cursor](directory-cursor.md) and [x86-64 record encoder](x86_64-directory-records.md).
The [Linux personality](topal-kernel-architecture.md#tk-kernel-layers-001--layered-dependency-direction)
owns the type codes. The firmware service retains the source tree and
does not assign Linux inode numbers.

## TK-LINUX-FIRMWARE-DIRECTORY-001

For this immutable directory profile, the VFS retains one authorized
snapshot and supplies the identities of all direct entries in listing
order. It must handle search and visibility before calling the adapter.
A filtered view needs its own matching listing and metadata. No integers
or lists authorize access. Neither side may change during an operation.

`firmware-dirents` accepts the payload of a successful directory lookup
and the VFS metadata for that directory. Each begins with the directory
offset. Each metadata row consists of a key offset, exact component name,
inode number and continuation cookie. The first two keys use the directory
offset with `.` and `..`. Their inode numbers describe the directory
and its namespace parent. The parent can be outside the tree. For each
following key, match the offset and name of the corresponding listing row.

| Listing row | Metadata key | Type in the encoded row |
| --- | --- | ---: |
| Dot entries added by the adapter | Directory offset and dot name | 4 |
| Child directory | Child offset and full name | 4 |
| Property of any length | Owner offset and key | 8 |

Return `Some` of the ordered inode, cookie, type and name tuples on exact
agreement. A zero-byte property remains a regular file. Reject the entire
result on a wrong directory, unmatched key, reordered, missing or surplus
row. This profile requires distinct names and continuation cookies within
the directory, and distinct positive inodes except that the dot entries
can refer to the same object. It models a tree without hard links.
A failure returns `None` with no partial rows. These restrictions apply
to the internal immutable view. They make no general claim about Linux
directory cookies, hard links or visibility.

The adapter requires the payload from `DirectoryEntries`. Propagate
`DirectoryFailure` before binding. Identity allocation, credential checks,
mount traversal and retaining the right generation stay with the
[object owner](topal-kernel-architecture.md#tk-kernel-object-001--kernel-objects-and-linux-handles).
Even matching rows cannot detect substitution of an unrelated snapshot
with identical keys. A target adapter still checks numeric widths, name
representation and the exact selected span.

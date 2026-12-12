# Stable identities for one Device Tree snapshot

TK-DEC-332 supplies the identities required by the
[Linux directory binding](firmware-directory-objects.md) from a single
[decoded tree](device-tree-files.md). Two independently assembled lists
could otherwise disagree about the same child. For example, a parent
could list `port@2` as inode 102 while reading `port@2/.` returned 104.

## TK-VFS-FIRMWARE-IDENTITY-001

The [VFS owner](topal-kernel-architecture.md#tk-kernel-object-001--kernel-objects-and-linux-handles)
retains one immutable, fully visible tree and reserves an exclusive range
of inode numbers for it. It supplies the successful decoder output, the
positive first number, the exclusive limit and the namespace parent inode.
The parent must be positive and outside the reservation. It can equal
the first number only when this view is its own namespace parent.

`firmware-identities` returns `NoIndex` for an unavailable tree, an empty
node list, bad range, insufficient space or colliding parent. Otherwise
assign consecutive numbers starting at the first number. Use decoder
order across all nodes, followed by decoder order across all properties.
A node is keyed by its structure offset. A property is keyed by its owner
offset and exact name. Its length and contents play no role. This makes
the assignment independent of the order in which directories are opened.
All arithmetic is exact. Each target still checks representation limits.

`directory-identities` looks up a directory by offset. Return `None` if
the index, directory or parent is absent. Otherwise return these rows in
[listing order](device-tree-files.md#tk-firmware-directory-001).

| Key offset | Name | Inode |
| --- | --- | --- |
| Directory | `.` | Directory itself |
| Directory | `..` | Its parent node, or the supplied namespace parent for the root |
| Directory | Property key | The assigned property inode |
| Child | Full child name | The assigned child inode |

Each row also carries the position after it, starting at one. Zero is the
initial position. Treat these as [opaque continuation cookies](directory-cursor.md)
scoped to the retained listing. They can repeat across directories.
`property-inode` returns the same identity for an exact property key and
`None` for an unknown key or absent index.

The index consumes validated decoder output. It does not validate arbitrary
tables, resolve component conflicts or authorize a path. Require a successful
`firmware-list` and the matching index before binding a directory. Consult
a property identity only after successful lookup on that same snapshot.
The owner must enforce access, prevent reuse of a live reservation and
keep the tree, index and open descriptions together for their full lifetime.
A remount or filtered view needs separate treatment. The numbers here do
not predict the numbers another filesystem or Linux boot will allocate.

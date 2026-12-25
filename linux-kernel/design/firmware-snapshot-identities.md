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
offset and exact name. The assignment is independent of property length,
contents and the order in which directories are opened.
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
tables, resolve component conflicts or authorize a path. The standalone
[directory binding](firmware-directory-objects.md) requires a successful
`firmware-list` and the matching index. The combined namespace below
checks the names of all directories before exposing any of them. Consult
a property identity only after successful lookup on that same snapshot.
The owner must enforce access, prevent reuse of a live reservation and
keep the tree, index and open descriptions together for their full lifetime.
A remount or filtered view needs separate treatment. The numbers here do
not predict the numbers another filesystem or Linux boot will allocate.

## TK-VFS-FIRMWARE-NAMESPACE-001

TK-DEC-341 connects an admitted, immutable tree to the
[namespace walker](source-namespace.md) at the current
[Linux system tree path](../knowledge/common/device-tree.md#lk-dt-005--reading-the-system-tree-through-files).
The VFS owner must first establish full visibility of the selected view
and retain that exact tree, index, namespace and rights together. The
hosted comparison uses only synthetic properties. A restricted or
filtered view needs its own visibility and access decisions before
publication. The comparison grants no live permissions.

1. Retain the original bytes with each indexed property. Preserve the
   existing directory and property numbering. Directory records never
   include the contents.
2. Visit nodes in decoder order. Emit each directory followed by its
   own properties in original order. This puts each parent before its
   children and preserves the [listing order](device-tree-files.md#tk-firmware-directory-001).
   Obtain the namespace parent of the unnamed root from the reservation.
   The Linux binding supplies `base` as its visible name.
3. Join the subtree to its reserved parent under `/sys/firmware/devicetree`.
   Check the entire combined tree for duplicate objects, conflicting
   names, inadmissible components and missing parents before allowing
   any lookup. Use the same 255-byte limit as standalone firmware
   lookup. A failed join leaves the original boot namespace intact.
   Never publish part of an ambiguous tree. The standalone firmware
   lookup still reports the specific conflict.
4. Walk absolute paths and relative components using the same parent
   and object rules as the boot directories. For a read, match an
   observed local regular file to its retained property by object
   number and length. Apply the [existing read interval](device-tree-files.md#tk-firmware-file-001)
   to those exact bytes. A missing object, a directory and an unrelated
   regular file must not supply a property.

The view assumes a fresh exclusive reservation. Matching values cannot
identify the live generation. Live sysfs metadata, generated properties,
credentials, access filtering, live [procfs link traversal](device-tree-files.md#tk-linux-device-tree-link-001),
updates and guest publication require separate evidence.

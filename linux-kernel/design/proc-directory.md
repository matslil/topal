# Reading a mounted procfs root

## TK-LINUX-PROC-DIRECTORY-001

TK-DEC-380 maps [LK-PROC-ROOT-001](../knowledge/common/procfs.md#lk-proc-root-001--enumerating-the-root)
to the [shared listing](directory-description.md). Preserve distinct
[namespace identities and handles](topal-kernel-architecture.md#tk-kernel-object-001--kernel-objects-and-linux-handles).
The Linux owner supplies inode 1 for both dot entries. The mount object
remains the identity for path resolution. The system tree's root,
the procfs link inode and the proposed file description are separate.

Receive one retained inventory from the mount and process owners.
They supply the namespace object, a positive generation, the configured
PID limit, the registered entries, both special link inodes, a confirmed
Device Tree publication decision and the visible thread groups with
their inode numbers. A complete inventory requires the same credential
view throughout. No fallback to a host directory or synthesized list of
processes is permitted. An empty set of visible groups is meaningful.

Validate the whole inventory before offering any row.

* Accept one to 254 registered entries so positions 2 through 255
  cannot overlap the first special link. Require increasing length
  then strictly increasing bytes within a length, ordinary nonnumeric
  component names of 1 to 255 bytes and a supported kind. Reject both
  reserved link names. Match `device-tree` by name, type and inode
  against the publication decision. Confirmed absence excludes the key.
* Require distinct admitted inode numbers above 1 in this profile.
  Require strictly increasing positive thread group IDs below the
  configured limit. Convert the IDs to decimal without leading zeroes.
* The final cookie of each entry is the starting position of its
  successor. Keep the preceding entry pending until the next visible
  ID or end supplies its position. This preserves gaps in one pass.
  Treat every cookie as an opaque value in the portable cursor.
  Use the existing [x86-64 encoder](../kernel/arch/x86_64/vfs/dirent64.t)
  for widths, padding and delivery.

The retained profile deliberately excludes changing inventories, inode
reuse, failed instantiations and `subset=pid`. Unsupported or incomplete
inputs leave the listing unavailable. They cannot establish an empty
directory or an application error.

## TK-LINUX-PROC-OPEN-001

TK-DEC-381 consumes the [delegated request](source-boot-open.md#tk-vfs-open-delegation-001)
for the mount itself. Check the original object, generation, proposal
and a positive owner decision in the same serialized operation. Leave
a child suffix to its own resolver even when it resembles a known name.
The mount itself is a directory for both final follow choices. A write
to this directory uses the existing directory write error. A read
requires a checked inventory. Missing evidence withholds the result.

The [slot owner](source-boot-open.md#tk-vfs-open-result-001) retains
the original plan and requires a fresh acquisition matching its proposed
description. Only a measured listing can acquire a reference. For
subsequent [directory selection](source-namespace.md#tk-vfs-cwd-call-001),
match the live description and its observed rows with the same retained
open. Report the namespace object to the VFS. Never infer it from the
procfs dot inode. A changed generation requires a new owner observation.

An inventory, a matching reply and a directory reference are separate
obligations. The owner remains responsible for establishing freshness,
serialization, mount and PID namespace membership, permissions and
publication. Ordinary values alone cannot establish that authority.

## TK-LINUX-PROC-PUBLICATION-001

TK-DEC-382 binds the [link](device-tree-files.md#tk-linux-device-tree-link-001),
listing and [metadata](boot-stat.md#tk-linux-mount-stat-001) to the same
retained inventory. A confirmed publication supplies both the procfs
inode and the positive target object in the system tree. Check the
inode against the registered link. Let the VFS verify that the target
is the directory at the exact published path. A mismatched target
invalidates the view.

Attach the mount to an admitted candidate only for its own generation.
A failed inventory or stale attachment cannot substitute an ordinary
tree without the mount. Derive the link binding from the same inventory.
Confirmed absence leaves the procfs directory present with no such
binding. For link metadata require the selected parent and name, stored
text, generation, permission decision and reported procfs inode to
agree. Never substitute the system tree directory number for the
link inode. As with other mounts, the caller retains this generation
through final delivery.

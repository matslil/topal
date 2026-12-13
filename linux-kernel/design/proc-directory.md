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

## TK-LINUX-PROC-ROOT-STAT-001

TK-DEC-383 applies the [root attributes](../knowledge/common/procfs.md#lk-proc-root-002--root-attributes)
to the [terminal mount selection](boot-stat.md#tk-vfs-stat-link-001).
Extract only a confirmed external directory. A pending child, final
link, local object or failed lookup supplies no mount selection.
On a direct `fstat` use the same normalized descriptor request and
confirmed slot observation as for [descriptor metadata](boot-stat.md#tk-vfs-stat-result-001).
Use the mount-aware resolution already used for `AT_EMPTY_PATH`. Neither
route walks a name or consumes a directory entry.

Require a positive report from the selected owner for this retained
generation. Match inode 1, preferred block size 1024 and zero allocated
blocks. The owner supplies the device, mapped IDs, times and separate
system process count in one report. Require a nonnegative signed
32-bit count at least as large as the stable visible group set.
An incomplete, stale, denied or contradictory report leaves the
attributes unavailable.

Count directory rows up to and including cookie 256. These include both
dot entries and each registered subdirectory. Later directory rows
count visible groups for the consistency check only. Add the owner's
system process count to the first count, then offer directory mode
`040555` and zero size to the [mounted record encoder](boot-stat.md#tk-x64-mount-stat-001).
The stable view excludes concurrent changes and failed registration.
It requires a live owner for each of those observations before native use.

## TK-VFS-LINK-REPLY-001

TK-DEC-384 extends the [copied link request](device-tree-files.md#tk-x64-readlink-001)
when a walk leaves a suffix with a mounted owner. Keep the immutable
namespace and expose just the mount object, exact suffix, remaining
link allowance and decoded positive capacity. Check the same four
fields on the reply. A response to an unrelated lookup cannot replace
a prior error or a local selection.

The owner reports the number of intermediate links traversed and one
of two sources. Accept nonempty text without NUL or a local file
reference with a confirmed size and path limit. For a file, reconstruct
its absolute name from the selected object and its parents in the
original tree. Require a local regular file, a matching nonzero size
and room for the name and terminator within the path limit. A missing
object, duplicate sources or invalid bytes yield no result. Running
out of allowance on the next link requires explicit evidence of that
step and no offered source. Use the existing traversal error.

Apply the original output capacity only after source selection. Require
the final read decision for the same mount and entire suffix and the
existing exact transfer receipt. Confirmed failure and missing evidence
remain separate. No reply can introduce a new tree, increase capacity or
supply an application completion by itself.

## TK-LINUX-PROC-TASK-LINK-001

TK-DEC-385 joins the [retained procfs directory](#tk-linux-proc-directory-001)
and [active identity](reusable-process-observations.md#tk-linux-process-observation-001)
to answer [calling task link reads](../knowledge/common/procfs.md#lk-proc-link-001--links-for-the-calling-task).
Use the same serialized owner observation throughout. In the initial
single-thread profile the process and thread numbers agree and the
caller must appear among the visible groups in this mount. Require the
parent relationship of the selected profile. Withhold an answer for
a different generation, absent caller or unconfirmed mapping.

Return decimal names for `self` and `thread-self` without consuming an
expansion. For `self/exe` or `thread-self/exe` first spend one expansion.
For the caller's decimal group followed by `/exe` no expansion is needed.
A final `exe` requires an affirmative executable observation for the
same mount, generation, group and thread. Take the image object and
length from that owner. For this x86-64 profile the internal path
limit includes a terminator within 4096 bytes. Never infer the image
from a command name, argument vector or well-known path.

The owner establishes liveness, PID translation, access and image
stability across the observation. Matching values alone cannot establish
them. Other tasks, alternate spellings, unlinked or changing files,
independent thread IDs, owner error publication and empty names remain
separate obligations. Preserve the [native startup fallback](bounded-static-elf-initial-readlinkat-fallback.md)
until the replacement has been qualified.

## TK-LINUX-PROC-IMAGE-001

TK-DEC-387 connects [the process image](repeated-static-exec.md#tk-vfs-process-image-001)
to [the task link](#tk-linux-proc-task-link-001). For each read, the
access owner names the process lifetime, image generation, mount,
mount generation, visible process and thread. Match the first two
and both IDs against the running image. Only the image supplies
the file identity and length. Require approval and compare the
mount and both IDs with the current caller as before. Neither a
reused PID nor a matching filename supplies the missing observation.

The image-specific entry point requires a positive report. On missing
or inconsistent evidence, withhold the reply. A request to read `self`
or to report a traversal limit before image selection belongs to the
ordinary task link path.

Serialize selection, access, rendering and delivery together. Do not
cache the intermediate answer for a later read. The live owner must
establish this serialization and the provenance of each observation.

## TK-X64-AUXV-FILE-001

TK-DEC-392 preserves the [startup pairs](runtime-environments.md#tk-x64-exec-auxiliary-001)
for [the procfs file](../knowledge/common/procfs.md#lk-proc-auxv-001--saved-auxiliary-vector).
Take the pairs and successor identity from one complete startup record.
Encode each unsigned word in eight bytes, least significant first.
Reject an invalid word, incomplete termination or extra pair after
the terminator. Keep zero values for positive tags. Retain only the
lifetime, image generation and bytes for this interface. Exclude the
argument and environment data, pointed-to payloads and private staging.
The saved vector cannot confer access or prove that startup succeeded.

## TK-LINUX-PROC-AUXV-001

TK-DEC-393 resolves the [delegated open](source-boot-open.md#tk-vfs-open-delegation-001)
against the mounted [caller](#tk-linux-proc-task-link-001). Accept
`self/auxv` or the caller's decimal group followed by `/auxv`. Accept
`thread-self/auxv` and the explicit `task` route under the group or
`self` for the caller's thread. Spend one link for either special name.
A final no-follow flag applies to the regular file. Report exhaustion
before a directory requirement. TK-DEC-395 preserves these errors
through slot completion only with no access response or acquisition.
Leave other names and writes to the responsible owner.

Match a positive access report to the mount, generation, group, thread,
description proposal and choice of group or thread entry. Require the
reported process lifetime and image generation to agree with the
running image and the saved vector. Require a positive object number.
The access owner must confirm visibility and permission, including the
filesystem credential check. A missing, stale or negative observation
cannot supply content or a successful open. The live owner still owes
error selection on denial and evidence of serialization.

Hand the [snapshot](immutable-file-description.md#tk-vfs-snapshot-file-001)
to the file owner in the same operation. Publish a descriptor only with
the matching fresh acquisition. Once acquired, retain these bytes until
the final reference is released. A subsequent exec can affect which
slots remain open and which vector a new open selects. It cannot change
the bytes or shared position of a surviving description.

TK-DEC-398 connects this open to [one application read](immutable-file-description.md#tk-vfs-snapshot-transfer-001).
The caller can request the complete vector from zero. On the retained
x86-64 profile an offer of 256 bytes and a second of 48 belong to the
same request. The [adapter](immutable-file-description.md#tk-x64-snapshot-read-001)
reports 304 only after both are confirmed. Keep the two-call case as
an independent short-read control.

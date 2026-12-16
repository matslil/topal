# One source of boot directory names

TK-DEC-340 moves the object selection rules of the
[read-only namespace](reusable-readonly-namespace.md) into ordinary Topal.
It connects the [retained listing](directory-description.md#tk-vfs-directory-listing-001)
to the objects used for lookup and metadata. The caller retains the
same tree throughout an operation.

## TK-VFS-NAMESPACE-001

The VFS takes a positive component limit and an ordered table. Each
row contains a positive object number, parent number, component bytes,
directory and delegation flags, logical size and permission bits.
Check the entire table before exposing a result.

- The first row is an unnamed, local directory whose parent is itself.
- Other names are nonempty, contain no zero or slash, fit the component
  limit and differ from `.` and `..`. Names are bytes, including values
  outside UTF-8. Require unique object numbers and unique names per parent.
- A parent must already exist and be a local directory. This makes every
  row reachable from the root and excludes cycles and children of regular
  files. The local rows have no hard links or symbolic links. A delegated
  owner can supply a [directory link](#tk-vfs-directory-link-001) separately.
  The [local file search](interpreter-lookup.md#tk-vfs-local-search-001)
  accepts an additional inventory of links without changing these rows.
- Sizes are nonnegative. Directories have size zero in this profile.
  Only directories can delegate their contents to another service.
  Permissions use the low twelve bits. The caller binds the regular file
  to the corresponding immutable backing and retains its exact size.

Walk the already copied pathname bytes. The caller has removed
the terminator and checked the native whole-path bound. An embedded zero
or nonbyte is an invalid representation. An empty path has no component
to resolve. Explicit descriptor observation is a separate operation.
An absolute name starts at root even when the supplied base is absent.
A relative name requires the caller's resolved cwd or descriptor object.
An unknown base and a regular-file base have distinct errors.

Process each component in order. A slash requires the preceding result
to be a directory, including a final slash. Repeated slashes and `.`
keep the current directory. `..` takes its recorded parent. Stop at
the first lookup error. An ordinary name in a delegated directory
returns the directory identity and the unconsumed suffix to its owner.
Do not resolve `..` past such a name before the owner processes it.

Use the same object for descriptor and path observations. Count two
links plus the number of immediate directory children for a local
directory, and one for a regular file. Enumerate direct children in
declaration order. A delegated directory has its own live metadata and
enumeration service. Returning no local observation must never synthesize
an empty directory, missing name or success.

## TK-VFS-DIRECTORY-LINK-001

TK-DEC-373 adds an opt-in walk for an immutable absolute directory
link in a delegated filesystem. Its [first owner](device-tree-files.md#tk-linux-device-tree-link-001)
is procfs. Existing local lookup and the native static profile retain
their original contracts.

1. Retain one admitted tree, the delegated directory's absolute path
   and expected object, the link component, its absolute text and the
   expected local directory. Check both paths from the root using
   ordinary lookup without a relative base. Require the exact owners,
   kinds and a legal component. An unresolved binding gives no view.
   The admitted destination cannot itself require link traversal.
2. Walk copied bytes in order. Only at a component boundary can an
   exact delegated owner and key identify the link. At a slash follow
   it and continue from the pinned directory. Preserve the first error
   and leave every other delegated suffix unaltered. Never normalize
   a path past a missing component or an unresolved delegation.
3. If the last component is the link, the operation chooses between
   following and selecting the link itself. Charge once per expansion,
   even when the same link is visited again. Selection alone costs
   nothing. Return the remaining allowance for downstream owners.
   Stop on exhaustion. The adapter supplies the initial allowance once.
4. A followed result feeds existing object metadata, directory and
   property readers. An unfollowed link has its own identity within
   its owner's generation. It cannot provide local file metadata.
   Require a separate matching access decision before preparing any
   target bytes for delivery to an application.

The mount owner must retain the whole generation and check search
permission along both routes. A cached directory number grants no
access. Arbitrary relative, dangling or mutable targets need a richer
owner protocol. This path does not reinterpret any native flag.

## TK-LINUX-BOOT-NAMESPACE-001

The Linux binding supplies the prepared objects, attaches directory
and regular mode bits and root ownership, adds dot entries and assigns
the next cookies starting at one. Linux type codes and cookie policy
stay out of the walker. The [x86-64 encoder](x86_64-directory-records.md)
owns widths and layout. Another target can supply its own component
limit and record layout.

| Selection | Root entries | Root links | Other objects |
| --- | --- | ---: | --- |
| Initial read-only profile | `.`, `..`, `bin` | 3 | Root 3, `bin` 4, `busybox` 5 |
| With [RAM filesystem](owned-volatile-files.md#namespace-and-creation) | `.`, `..`, `bin`, `tmp` | 4 | Same objects plus delegated directory 6 |

The executable size is an input. An application name, command or host
path never selects a lookup result. The RAM filesystem retains its
[entry associations](shared-namespace-transactions.md) and slot cookies.
Walking to `/tmp/..` selects root. Walking to `/tmp/a/..` must consult
the owner of `a` first.

This source requires an admitted snapshot and prechecked access.
Object numbers carry no rights. Native name copying, flag and allocation
order, descriptor lifetime, access checks, resource bounds, publication
and cleanup remain obligations of the live services. See the
[lookup rule](../../spec/systems-profile.md#topal-systems-static-process-path-lookup-001--immutable-component-resolution)
and [temporary-file profile](../../spec/systems-profile.md#topal-systems-volatile-file-personality-001--temporary-files-and-native-evidence).

## TK-VFS-CWD-001

TK-DEC-345 implements the portable part of [current-directory selection](../../spec/systems-profile.md#topal-systems-static-process-cwd-001--process-current-directory-identity).
The process owner retains an admitted immutable tree and the selected
directory identity. Start at its root. Resolve absolute and relative
names with `namespace-lookup` on that tree. For a descriptor selection
the caller must first resolve a live description in the same namespace
and check access. A missing reference has no object. A regular file
is a different error. Neither a number nor a saved result grants access.

Only a directory replaces the selection. Return the original state and
the first error on failure. The mount point `/tmp` itself can be selected.
An unresolved suffix under it belongs to its owner. Leave the selection
unchanged until that owner resolves the request. The stored directory
does not depend on the input spelling or an open descriptor's position.

Derive the absolute name from the selected identity when requested.
Parents precede children, so one reverse walk can prepend each matching
directory component and slash. Ignore siblings. Stop at the root and
represent root itself by one slash. Preserve the component bytes exactly.
This construction relies on the single-parent immutable tree. Mutable
mounts, renames and unlinked directories require their own owner.

### Checking a directory reference

For a local directory, the owner can cross-check a resolved reference
against the [retained listing](directory-description.md#tk-vfs-directory-listing-001).
Use the same tree and object to produce the expected measured rows.
Require a live description and serial, and compare every row and width.
The directory position has no bearing on this observation. A closed
reference, a missing listing or a description with only record widths
cannot support it.

For this local profile, take the directory identity from the first row
of the verified listing. That row must describe `.` with directory type
and cookie one.
An observation leaves the listing and position unchanged. Selecting
the object retains it independently of later closes. This check assumes
the namespace owner supplied the canonical listing. Matching rows alone
cannot establish live descriptor rights or snapshot ownership.

## TK-VFS-CWD-MOUNT-001

TK-DEC-381 extends [descriptor selection](#tk-vfs-cwd-call-001) to a
mounted directory. Preserve the local selector and its dot check. A
[procfs root](proc-directory.md#tk-linux-proc-open-001) has a distinct
visible inode. Use the mount owner's observation of a live reference,
generation and complete listing. After the descriptor adapter confirms
the slot and serial, resolve the owner's absolute mount path in the
retained namespace. Require a delegated directory with the exact
confirmed identity. A local object or unresolved suffix cannot serve
as that directory. Only then request permission. The operation retains
the same process and mount view through this decision.

## TK-LINUX-BOOT-CWD-001

For the [read-only profile](reusable-readonly-namespace.md), Linux adds
one zero byte to the absolute name and counts it in the return value.
Check the supplied native capacity before considering delivery. A short
buffer gives `ERANGE` even when the caller could not write the output.
Only exact confirmation of the complete transfer yields a length and
bytes. A refused or inconsistent transfer yields no bytes.

The hosted comparison uses supplied counts. Native width conversion,
name copying, actual descriptor lifetime and permissions, preflight of
the entire output, exec inheritance and reclamation remain obligations
of the live process services. The portable code performs no host lookup
and requires no architecture-specific path representation.

## TK-VFS-CWD-CALL-001

TK-DEC-365 connects the [working directory owner](#tk-vfs-cwd-001) to
[Linux calls](../knowledge/x86_64/abi-and-entry.md#lk-x64-cwd-001--working-directory-calls).
Keep the original working directory until both resolution and permission
succeed in the same serialized operation. A pathname uses the ordinary
[copy and lookup](source-namespace.md#tk-vfs-namespace-001) rules.
A descriptor starts with a current table observation. Use the same
snapshot for the listing, directory identity and permission decision.
Represent permission by a reply bound to the selected object. A confirmed
denial in this profile gives `EACCES`. A missing or unrelated decision
leaves the result unknown. Preserve the old directory in both cases.
Only the object survives a successful change. Closing the original
descriptor or iterating an alias cannot change the selection.

For a descriptor, decode the low unsigned word even when it resembles
a special relative lookup base. Check the slot and inherited profile as
for [directory enumeration](directory-description.md#tk-x64-directory-io-001).
A confirmed non-directory is a type error. For a directory, match the
live description and serial and check the full measured listing against
the canonical rows. Keep the pair with the verified dot identity. A
missing, stale or conflicting report cannot authorize a change or
establish an application error. The caller must ensure serialization
and common namespace ownership. Matching integers cannot prove either.

## TK-VFS-CWD-LINK-001

TK-DEC-378 applies the [working directory calls](../knowledge/x86_64/abi-and-entry.md#lk-x64-cwd-001--working-directory-calls)
to the [mounted link](device-tree-files.md#tk-linux-device-tree-link-001).
Keep a copy failure even if mount evidence is missing. For a copied name,
require the same admitted namespace in cwd and the link view. Compare
the root, component limit and all rows even for absolute names. The
owner must still establish a shared live generation.

Follow the final link and require a directory. A spent allowance prevents
another expansion. Hand a delegated suffix to its owner with the remaining
allowance and the same directory requirement. Until resolved, it supplies
neither a permission target nor a numeric result. Reuse the
[permission decision](#tk-vfs-cwd-call-001) for a resolved directory.
Keep the old state on every outcome except confirmed success.

In the fixed tree, entering `/proc/device-tree` selects the same object
as `/sys/firmware/devicetree/base`. A subsequent `..` reaches
`/sys/firmware/devicetree`. Derive [the returned name](#tk-linux-cwd-delivery-001)
from parent identities. Neither the spelling nor a directory cursor
becomes part of cwd. This leaves shell handling of a logical `PWD`
outside the kernel.

## TK-LINUX-CWD-DELIVERY-001

TK-DEC-366 extends [current name delivery](#tk-linux-boot-cwd-001).
Use the selected x86-64 size width, the Linux path limit and the same
[complete transfer contract](../../spec/systems-profile.md#topal-systems-static-process-cwd-001--process-current-directory-identity).
Keep three sizes distinct. The path limit includes the terminator.
The application supplies the buffer size. The delivery owner confirms
the available writable prefix. An insufficient size gives `ERANGE`
before checking that prefix. An insufficient measured prefix gives
`EFAULT`. Missing evidence withholds a result. Offer the exact name
only on admission. Require the complete byte sequence, including the
terminator, before returning its length. A receipt without an offer
invalidates the reply. The hosted comparison cannot prove live copying,
permissions, unlink behavior, exec lifetime or erasure.

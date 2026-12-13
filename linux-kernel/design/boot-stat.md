# Immutable boot metadata by path and description

TK-DEC-344 connects the [namespace](source-namespace.md) and
[open description](immutable-file-description.md) to one target
representation. It applies the [path](../../spec/systems-profile.md#topal-systems-static-process-path-metadata-001--coherent-object-observation)
and [descriptor](../../spec/systems-profile.md#topal-systems-static-process-fd-metadata-001--description-derived-native-metadata)
observation rules to the boot view.

## TK-VFS-IMMUTABLE-METADATA-001

Retain the observed object number, kind, size, permission bits and link
count with its exact backing. Check the same twelve permission bits as
the namespace at open. Every alias of a live description returns these
same facts. Reads, seeks and closing another reference preserve them.
Check the reference with the same rule as a read. A closed reference,
foreign description or inactive state supplies no facts. Observation
does not walk a path, advance a position or transfer authority.
Mutable attributes need a live shared owner outside this profile.

## TK-LINUX-BOOT-STAT-001

Use the [boot binding](source-namespace.md#tk-linux-boot-namespace-001)
for device, inode, mode, link count, ownership and size. Add the supplied
positive I/O block size and the dense member size rounded up in units
of 512 bytes. Directories in this view have size and block count zero.
The [existing boot provider](../../src/topal-compiler/src/systems_process_namespace.rs)
uses 4096 for the preferred block size and 3955 allocated units for the
2,024,544-byte member. Preserve zero device number for special files and
zero time fields for these initial objects. The caller selects this
binding only for the immutable boot filesystem. Delegated and missing
observations stay absent. Live sysfs and sparse storage need their own
attributes and allocation accounting.

## TK-X64-BOOT-STAT-001

Check all nine supplied values against the [native layout](../knowledge/x86_64/abi-and-entry.md#lk-x64-stat-layout-001--native-stat-records)
before encoding. Require unsigned widths for device, inode, links,
mode and ownership. Size and allocated blocks must be nonnegative and
the preferred I/O size positive. All three must fit signed 64 bits.
Emit exactly 144 bytes with zero padding and reserved words. Return no
record for missing or unrepresentable fields. Other architectures can
consume the same observations with their own layout.

The caller retains the original error for disposition. An absent value
cannot stand for a zero-filled success. Lookup order, credentials,
native writable extent checks, private staging, transfer, erasure and
acceptance in the guest remain separate obligations.

## TK-X64-STAT-AT-001

TK-DEC-355 reuses the [base selector](x86_64-openat-base.md)
and the [immutable record](#tk-x64-boot-stat-001) for `newfstatat`.
Take the low 32 bits of each native `int`. A value outside the unsigned
64-bit register domain is an invalid test input. Keep the optional
descriptor, permission to observe an empty name and two separate flag
decisions for named and empty queries. This separation matters when
more than one argument is wrong.

The [Linux 7.2.9 source record](../knowledge/x86_64/newfstatat-research.json)
identifies the pinned `fs/stat.c`. Follow these calls in order.

1. `vfs_fstatat` (365–375) acquires the name. The helper
   `getname_maybe_null` in `include/linux/fs.h` (2541–2549) and
   `__getname_maybe_null` in `fs/namei.c` (240–255) map a null input and
   a copied empty name to the same selection when `AT_EMPTY_PATH` is
   set. A missing first byte from a non-null input remains a copy error.
2. That selection with a nonnegative signed descriptor goes straight to
   `vfs_fstat`. Even an extra unknown flag cannot route it to pathname
   lookup. An absent slot still gives `EBADF`.
3. Otherwise `vfs_statx` (341–359) checks flags before `filename_lookup`
   in `fs/namei.c` (2834–2841) returns a saved acquisition error.
   Unknown bits give `EINVAL` before `EFAULT`, `ENOENT`, `ENAMETOOLONG`
   or a bad relative base. The mask `0x7900` includes no-follow (`0x100`),
   no-automount (`0x800`), empty path (`0x1000`) and the sync field
   (`0x6000`) from `include/uapi/linux/fcntl.h` (132–145).
   The immutable local tree has no symlink, automount or remote I/O.
   This observation does not qualify the separate `statx` syscall.

The [source comparison at TK-DEC-355](../step-4-source-namespace.md#observing-metadata-with-newfstatat)
identified early copy, empty-name and negative-base errors in the compiler.
Keep the combined-error cases open for native comparison.

## TK-VFS-STAT-AT-001

Use a synthetic optional byte prefix. Absence represents a null name.
Keep it distinct from a present prefix with no readable byte and from
a zero terminator. Use the [bounded copy](source-boot-open.md#tk-vfs-open-001)
and the two flag decisions above. An invalid test input cannot give an
application result. A rejected flag set or copy failure requests no slot.

For a nonempty name use root, cwd or a confirmed directory as for
[relative opens](x86_64-openat-base.md#tk-vfs-openat-base-001). There
is no free-slot requirement. For an admitted empty name observe the
current directory itself or the live slot, including a regular file.
Preserve the retained snapshot, owner, position and cwd. Require the
[original table's confirmation](x86_64-openat-base.md#tk-vfs-openat-base-001)
and a matching object. Use the checked listing for a directory. Require
all five [live file facts](#tk-vfs-immutable-metadata-001) to agree
with the same tree for a direct file observation. Inconsistent evidence
withholds the result. Preserve lookup errors and delegation separately.

Only a local observation supplies values for encoding. Console owners,
other mounted filesystems, native delivery and erasure remain separate.

## TK-X64-NAME-ACQUISITION-001

TK-DEC-356 applies the [pinned ordering](#tk-x64-stat-at-001) to
the compiler's private namespace provider. Keep one bounded copy
loop. Its internal result is either a successful length from zero
through 4095 or a saved acquisition failure. A fault at byte zero
must remain distinct from a copied zero byte. Partial bytes never
enter lookup or the direct descriptor path.

* Open, chdir, unlink, the two names of a transaction and inode mode
  changes must consume a failure immediately, before any use of length
  or content. Their existing empty-name rules remain with the caller.
* For `newfstatat`, only a null input or a successfully copied empty
  string with `AT_EMPTY_PATH` selects the empty route. Only a
  nonnegative descriptor on that route goes directly to its owner.
  For a negative descriptor check the flags before selecting cwd or
  reporting a bad descriptor. For all other inputs check the flags
  before consuming a saved failure, rejecting an empty string or
  walking a name.

Preserve the checks on each byte, the name limit, private storage,
error cleanup and complete destination validation. Introduce no
extra name copy, stack frame, memory access or user-visible status
field. A check of the compiler's ordered decisions cannot establish
native control flow, storage erasure or boot compatibility.

## TK-VFS-STAT-RESULT-001

TK-DEC-357 connects [descriptor metadata](../../spec/systems-profile.md#topal-systems-static-process-fd-metadata-001--description-derived-native-metadata)
and [pathname metadata](../../spec/systems-profile.md#topal-systems-static-process-path-metadata-001--coherent-object-observation)
to a single completion decision for immutable files and directories.

For `fstat`, request the normalized descriptor directly. No number
selects cwd. In particular, the low word for `AT_FDCWD` is outside
the boot table. Use the same live pair, listing or retained file
metadata and object comparison as [empty-path observation](#tk-vfs-stat-at-001).
A confirmed absent slot returns `EBADF`. A stale owner response
cannot confirm absence. Preserve both position and descriptor flags.

Keep the observation until completion. Extract the local facts and
the application error from that same result. Use the existing path
error mapping for incomplete, overlong and empty names, missing
components, invalid bases and traversal through a file. Flag rejection
gives `EINVAL`. An unavailable observation or delegation to another
filesystem supplies neither a local error nor local facts. The caller
retains the original observation for that distinction.

## TK-X64-STAT-DELIVERY-001

Use the [boot attributes](#tk-linux-boot-stat-001) and
[checked LP64 layout](#tk-x64-boot-stat-001) for a local result.
A lookup or acquisition error needs no destination. Conflicting
attributes and error, a missing observation or an unsupported result
must never supply a record.

1. For a local result, a synthetic writable prefix of 0 through 143
   bytes gives `EFAULT`. Require a valid size and all 144 bytes before
   packing. Missing validation evidence leaves the result unconfirmed.
   Only successful encoding can offer a record to the transfer owner.
2. Keep the candidate private until complete confirmation. The hosted
   comparison represents a receipt by the bytes accepted by the
   synthetic owner. Compare them with the complete prepared record,
   including padding. An absent, short, long or different receipt
   withholds both success and output. A receipt without an offered
   record contradicts the request and also withholds the result.
3. Return zero and exactly the prepared bytes on success. A confirmed
   application error returns its negative number and no bytes. Neither
   case changes the descriptor table, description or cwd.

The supplied prefix and receipt are ordinary test values. They cannot
establish writable authority or justify reading a native destination
back. A native owner still has to hold the validated mapping throughout
the transfer, copy the complete record once and erase private storage.
Other targets may supply different layouts and sizes. The namespace
need not know either.

## TK-VFS-INHERITED-OBSERVATION-001

TK-DEC-360 connects the [initial table](source-descriptors.md#tk-vfs-descriptor-handoff-001)
to [descriptor observation](#tk-vfs-stat-result-001). At successful
handoff record the ordered identities and statuses of the installed
descriptions. Keep no predecessor references or live slot snapshots
in that list. A failed handoff or a capacity mismatch yields no list.
The serialized process owner supplies the same lifetime's current
table and initial identities. The table never recycles description
numbers in that lifetime.

For a normalized descriptor, compare the reported description and
serial with the live slot before observing its identity and status.
An absent slot with no report confirms absence. A stale report,
undecoded request, retired table or capacity mismatch cannot confirm
either presence or absence. An alias can keep a description alive
after the original slot closes. A later open in that slot has a new
identity even when its status matches. Neither slot number nor status
alone can identify a stream.

## TK-X64-CONSOLE-STAT-001

Require the [complete x86-64 profile](source-descriptors.md#tk-x64-descriptor-handoff-001).
Select a console only for an exact match to one of the first three
inherited descriptions. The fourth and subsequent descriptions remain
with their own providers. A confirmed missing slot gives `EBADF`.
Insufficient or contradictory observations withhold the result.

For a console use the [corrected console record](initial-descriptor-fstat.md)
and [complete delivery](#tk-x64-stat-delivery-001). All three streams
share device zero, inode one and special device 1088. Flags and
read/write status do not change the character mode. Both direct
`fstat` and a descriptor selected by the admitted empty path can use
this observation. Preserve the existing name and flag decisions. A
nonempty relative name instead uses the slot as a directory base.
A confirmed console there gives `ENOTDIR` before checking the stat
destination. A missing base still gives `EBADF`. Absolute names and
early errors supply no descriptor request to the console owner.
File and directory records retain zero in the special-device field.
Other targets supply their own layout and device encoding.

The hosted values model the lookup and publication decision. The
native owner must still establish liveness, destination authority,
complete transfer and erasure. No part of the comparison requires a
serial port or terminal operation.

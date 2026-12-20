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

## TK-VFS-STAT-LINK-001

TK-DEC-376 extends the [immutable observation](#tk-vfs-stat-at-001)
to a [checked directory link](source-namespace.md#tk-vfs-directory-link-001).
Supply the final follow choice with the already normalized base and
flag decisions. Keep that choice across a descriptor observation.
Do not reserve a slot or move the base's cursor.

1. Use the original flag, copy and empty-name ordering. A direct
   observation needs no link binding. A confirmed external directory
   may start a relative walk. Its owner still has to verify the
   descriptor and directory. An empty name on that directory belongs
   to its owner. No external object can supply local metadata.
2. Before walking a nonempty name, match the entire namespace as for
   [linked opens](source-boot-open.md#tk-vfs-open-link-001). Keep the
   first failure and remaining expansion allowance. For an unresolved
   suffix, pass the next owner the exact bytes, final follow choice
   and remaining allowance together. The original process operation
   retains its flags and credentials. A terminal external directory
   requires its owner's metadata without another name walk.
   The mount supplies the same generation for both paths.
3. Use the existing object observation when following the link. For a
   selected final link retain its parent, exact component and target
   text together. Return no local values for that selection. Only a
   matching link owner can supply its metadata.

## TK-VFS-STAT-FOLLOW-001

TK-DEC-565 continues a [delegated metadata request](#tk-vfs-stat-link-001)
through a relative link. The [Linux final component rule](https://github.com/gregkh/linux/blob/v7.2.9/fs/namei.c#L2097-L2127)
and [stat flags](https://github.com/gregkh/linux/blob/v7.2.9/fs/stat.c#L284-L294)
leave a final no-follow selection with the [link itself](root-block.md#tk-ext4-stat-link-001).
When the operation follows the link or any bytes remain after the
selected component, use the [containing directory and exact remainder](../knowledge/common/kernel-design.md#lk-core-vfs-003--continuing-a-delegated-pathname).
This includes a trailing separator. Preserve the final follow choice
for the replacement path.

The serialized owner must authorize the traversal and renewed search
for this request and link view. With zero [remaining expansions](https://github.com/gregkh/linux/blob/v7.2.9/fs/namei.c#L1979-L1985),
return the target's link limit error before inspecting the destination.
An unavailable observation, stale decision or lack of read tickets
cannot establish this error. Keep these outcomes distinct.

For a supported relative step keep the mount and replace the selected
name by the exact target bytes. Start from the verified parent with
its established prefix, append the unconsumed suffix unchanged and
charge one expansion. Keep the new request together with its walk.
Use a fresh grant for the next operation, including the final
attribute observation. Preserve credentials and storage state through
delivery. Do not construct an open request, spend a descriptor or
turn unsupported resolution into a negative lookup. Absolute text
needs the process root and a [separate namespace decision](#tk-vfs-stat-restart-001).

## TK-VFS-STAT-RESTART-001

TK-DEC-566 keeps the original checked link view with a delegated
[metadata request](#tk-vfs-stat-link-001). The filesystem sees the
same four fields as before. Its serialized owner returns those exact
fields, the replacement path and the unconsumed suffix from the
same authorized traversal. The reply carries no rights. Do not
accept a replacement namespace from the provider.

Check the positive mount, name, final follow choice and positive
remaining count against the pending operation. Require nonempty
replacement bytes without a terminator. Accept an empty suffix only
when final following was requested. Otherwise require every remaining
byte from the separator immediately after the selected component.
The filesystem identifies the component. The namespace checks the
boundary and exact suffix. Inconsistent or missing evidence yields
no observation, application error or delegation.

Spend one expansion. A relative replacement includes the checked
parent prefix and stays with the same mount. For [absolute text](../knowledge/common/kernel-design.md#lk-core-vfs-005--an-absolute-target-during-stat)
resolve the combined path at the process root in the retained view.
Keep the final follow choice and use the reduced budget for any
further links. A local object, a terminal mount, a new delegation
and a lookup error remain distinct. Require fresh authorization for
the selection. There is no descriptor proposal or second pathname
copy. This covers the immutable ordinary namespace. Live credentials,
mount changes, scoped roots and native transfer remain separate.

## TK-X64-STAT-LINK-001

Use the [pinned calls](../knowledge/x86_64/abi-and-entry.md#lk-x64-stat-link-001--link-and-target-observations).
Give `stat` and `lstat` the current directory and their respective
follow choices. For `newfstatat` keep bit 8 from the same validated
word that produced the [two flag decisions](#tk-x64-stat-at-001).
Charge only traversed links. Only exhaustion gives −40 here. Other
targets supply their own selectors, bit positions and errors.

## TK-LINUX-MOUNT-STAT-001

TK-DEC-377 binds the [system tree link](device-tree-files.md#tk-linux-device-tree-link-001)
and immutable sysfs observations to the [stat record](#tk-x64-stat-delivery-001).
Require the owner to confirm access and the exact selected object
in the serialized mount generation. For the procfs link, compare
the parent, name and stored bytes. Supply its own positive inode,
symbolic link type with `0777` permissions, link count one and
the byte length excluding NUL. For a sysfs file or directory,
match all five local facts and preserve its type and permissions.
The object number agrees with the inode used in the directory listing.

Both owners supply the encoded filesystem device, mapped user and
group, preferred block size, allocated units and three timestamps.
Do not infer allocated blocks from length or substitute boot defaults.
Withhold an unconfirmed, denied or inconsistent observation. Actual
identity mapping, access denials and mutable attributes require live
owners. A matching tuple alone cannot establish provenance.

## TK-X64-MOUNT-STAT-001

Encode confirmed fields in the [LP64 layout](../knowledge/x86_64/abi-and-entry.md#lk-x64-stat-layout-001--native-stat-records).
Require a 32-bit encoded filesystem device, no special device,
signed 64-bit seconds and nanoseconds from zero through 999,999,999.
Preserve the seconds' low 64 bits. Keep the final 24 reserved bytes
zero. Require a complete representable record before offering bytes.
Use the existing capacity and exact receipt rules. A recognized lookup
error, including exhausted traversals, precludes a record. Retain the
original boot and console contracts.

## TK-X64-RANGE-STAT-001

TK-DEC-556 handles the [regular file observation](immutable-file-description.md#tk-vfs-range-stat-001)
for an already selected `fstat` slot. Normalize the register with
the [descriptor adapter](../kernel/arch/x86_64/vfs/descriptor-arguments.t).
Use the [table's checked selection](../kernel/vfs/descriptors.t)
for both the reference sent to the file owner and the decision about
absence. The caller must keep these observations together for one
serialized request. Console and boot providers retain their own routes.

* A confirmed missing slot with neither owner, reference nor fields
  gives `EBADF` before any destination check. An invalid model input,
  a different live serial or a mismatched table profile cannot
  establish absence.
* For a present slot require matching positive description identities,
  a positive serial, a representable status and complete regular file
  fields. Use [mounted delivery](#tk-x64-mount-stat-001) for the
  writable prefix and copy receipt. Withhold an incomplete or
  contradictory observation even when capacity is zero.

The adapter consumes the field values returned for this selection.
The [owner's grant and exact view check](immutable-file-description.md#tk-vfs-range-stat-001)
must precede it. Neither a status word nor a record identifies its
origin independently.

## TK-X64-RANGE-STAT-AT-001

TK-DEC-557 extends the [regular descriptor route](#tk-x64-range-stat-001)
to a [slot selected by the namespace](#tk-vfs-stat-at-001). Keep
the normalized descriptor number with the table response. Require
that exact number even for two aliases of one open description. A
copy error, rejected flags, cwd selection or absolute name supplies
no slot to this route. Leave those requests with their original owner.

An admitted [empty or null name](https://man7.org/linux/man-pages/man2/stat.2.html)
uses the same fields, capacity and receipt as `fstat`. For a nonempty
relative name the [pinned base check](https://github.com/gregkh/linux/blob/v7.2.9/fs/namei.c#L2745-L2760)
selects `EBADF` for an absent slot or `ENOTDIR` for a regular file
before stat delivery. Require no file attributes on this branch.
Withhold contradictory evidence. Use the same checked descriptor
table and the regular owner's live reference through the decision.
Other descriptor types and other mount owners retain their own routes.

## TK-X64-DIRECTORY-STAT-001

TK-DEC-563 handles a [live measured directory](directory-description.md#tk-vfs-directory-stat-001)
for `fstat` and direct [empty-name selections](#tk-x64-range-stat-at-001).
Use the [same table and capacity ordering](#tk-x64-range-stat-001)
as a regular file. Check the directory mode range independently of
the status flags. Reject attributes for any other type, including a
regular file with the same permissions. Keep the existing regular
file route restricted to its own type.

For `newfstatat` require a direct observation and exact agreement
between the chosen descriptor and the checked table response.
Nonempty relative names still need resolution from the directory
and cannot use this direct operation. Present a confirmed absence as
`EBADF` before examining the destination. On success use the same
144-byte record, complete receipt and error handling as the
[mounted pathname operation](#tk-x64-mount-stat-001).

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

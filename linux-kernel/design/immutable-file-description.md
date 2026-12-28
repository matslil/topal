# Reading immutable files through aliases

TK-DEC-342 applies the [shared description rules](reusable-static-file-descriptions.md#shared-operations)
and [positional reads](positional-file-transfers.md) to an immutable
sequence of bytes in Topal. An admitted [Device Tree property](firmware-snapshot-identities.md#tk-vfs-firmware-namespace-001)
is one example. The service has no knowledge of property names.

## TK-VFS-IMMUTABLE-READ-001

One serialized owner retains a fresh positive description identity, a
positive object number, immutable contents, a position, the next serial
and the live serials. The caller supplies the target's largest signed
offset and the transfer quantum. The x86-64 comparison uses 2^63 − 1
and 256. Other targets can supply their own limits without changing the
portable decisions.

- Open only an observed local regular file with one link, the exact
  backing length, valid bytes, a representable size and a positive quantum.
  Distinguish absent contents from a present empty file. The owner
  supplies metadata and bytes from the same authorized view. The model
  cannot establish that association from size or object number.
- Use the [directory reference discipline](directory-description.md#tk-vfs-directory-description-001).
  An open begins at position zero with serial one. Duplicate shares
  the position and allocates a fresh serial. Close removes that serial.
  The last close returns an inactive state retaining no bytes or aliases.
  Distinct opens require distinct identities.
- Reject a negative explicit offset before checking a reference.
  Otherwise require the description identity and a live serial. After
  the caller's native numerical range checks, use the explicit offset
  when supplied and the shared position otherwise. Check the entire
  nonnegative count and its sum with this offset against the signed
  maximum before clipping or considering EOF.
- Select the minimum of the request, transfer quantum and bytes remaining
  at this offset. At or beyond EOF there are zero remaining. A zero
  selection needs no transfer and returns an empty list. For a positive
  selection the synthetic receiver must confirm exactly that length.
  A refusal or inconsistent count yields no bytes or progress. A
  successful sequential read advances the shared position by the
  selected length. A positional read never installs its offset.

This is one pure transition with a simulated observation. It assumes
the owner serializes the whole operation, keeps only the returned state,
and enforces access and identity lifetime. It makes no native transfer.
It cannot validate pointers, authenticate a receipt, enforce slot
capacity, prove erasure or implement live ordering by itself. A future
adapter still owes the [descriptor](../../spec/systems-profile.md#topal-systems-static-process-fd-table-001--owned-descriptor-and-description-state),
[immutable read](../../spec/systems-profile.md#topal-systems-static-process-fd-read-001--position-derived-immutable-file-reads)
and [positional transfer](../../spec/systems-profile.md#topal-systems-positional-file-transfer-001--invocation-owned-regular-position)
obligations. Mutable files, pipes and namespace publication remain separate.

## TK-VFS-IMMUTABLE-SEEK-001

TK-DEC-343 applies the [immutable seek rule](../../spec/systems-profile.md#topal-systems-static-process-fd-seek-001--checked-shared-file-positions)
to that same open description. The caller maps native selectors to
the three arithmetic origins, a [dense search](#tk-vfs-immutable-extent-001)
or an unsupported request. Keep target
numbers and errno values outside the VFS. Resolve the live reference
before acting on any of these requests. A missing reference wins even
when the origin or displacement would fail on a live file.

| Request | Origin |
| --- | --- |
| `SEEK_SET` | Zero |
| `SEEK_CUR` | Position shared by all aliases |
| `SEEK_END` | Exact length of the retained bytes |

Add the signed displacement using exact integers. For a forward move,
the origin and distance must be nonnegative and their sum must fit the
target's signed maximum. Apply that same test to a read's entire
requested interval. For a backward move the nonnegative distance may
equal the origin but cannot exceed it. The origin already fits by
construction. Take the magnitude in exact arithmetic so the most
negative signed input cannot wrap. A native binding must preserve that
magnitude and supply its own checked width and selector conversion.

On success return and retain the new position. Leave contents and
length intact even beyond EOF. Reject an unsupported origin or
out-of-range result without changing any alias. Keep the distinction
between a valid seek to the largest offset and an invalid one-byte read
there. The [positional read](positional-file-transfers.md) keeps using
its own offset. The [sparse page search](owned-volatile-files.md) and
nonseekable endpoint dispositions belong to their respective owners.

The two distance checks can be reviewed as [ordinary numeric predicates](directory-cursor.md#tk-vfs-directory-predicates-001)
over unsigned magnitudes. This narrower compiler evidence excludes
signed argument decoding, choosing the origin, updating the description
and delivering the result.

## TK-VFS-IMMUTABLE-EXTENT-001

TK-DEC-361 adopts the [generic dense convention](../knowledge/x86_64/abi-and-entry.md#lk-x64-lseek-001--dense-file-positions)
for an immutable member backed by exactly its declared bytes. The entire
half-open interval from zero to length is data. The first hole starts
at length. A search must start at a byte. A negative start, EOF itself,
any larger start and every start on an empty member produce `NoFileExtent`
without moving any alias. For a valid start install the start for data
or the length for a hole. Neither depends on the old position. Enforce
the same live pair check as for an [arithmetic seek](#tk-vfs-immutable-seek-001).

## TK-X64-DESCRIPTOR-SEEK-001

Check the inherited profile and current slot observation before dispatch.
Only confirmed absence maps to `EBADF`. The adapter narrows the descriptor
and selector to their low 32 bits and decodes the whole signed offset.
On a live descriptor reject an unknown mode with `EINVAL`, then return
`ESPIPE` for any inherited stream, including aliases. The remaining
request carries the observed description and serial, one named choice
and the displacement or absolute offset. Only the matching file owner
can act on it. A stale observation or unavailable owner provides no
application result. A failed arithmetic seek maps to `EINVAL` and a
missing extent to `ENXIO`.

The reusable x86-64 provider dispatches searches on the immutable kind
only after descriptor and mode admission. With length bounded by the
signed maximum, a single unsigned comparison against length also
excludes every negative offset. Publish through the same shared position
as arithmetic seeks. Keep directory rejection and volatile page searches
at their existing boundaries. The source and provider implementations
need separate evidence until the provider consumes the Topal decision.

## TK-VFS-SNAPSHOT-FILE-001

TK-DEC-394 adds a separate acquisition for a [saved procfs vector](proc-directory.md#tk-linux-proc-auxv-001).
The Linux owner supplies a positive description, a positive object and
nonempty immutable bytes from an authorized view. The ordinary open still
requires exact agreement between metadata and backing length. A snapshot
reports size zero with one link and owner read permission. Check the
backing length and all byte values before admitting either kind.

Keep the [reference and cursor rules](#tk-vfs-immutable-read-001).
Use reported size for end-relative and extent seeks. Read to the
backing end. For this snapshot only, a known positive writable prefix
can shorten the offer after checking the whole request interval and
applying the transfer quantum. A positive read with zero writable bytes
still fails. Require an exact receipt for the resulting offer under the
[existing delivery rules](#tk-vfs-immutable-delivery-001). An incomplete
receipt cannot revise the offer. Unpredicted faults during a live
transfer need separate evidence.

## TK-X64-DESCRIPTOR-READ-001

TK-DEC-362 connects the [read contracts](../knowledge/x86_64/abi-and-entry.md#lk-x64-read-001--shared-and-positional-reads)
to the [shared description](#tk-vfs-immutable-read-001). Supply ordinary
integers representing register values. Words outside the unsigned 64-bit
domain give no observation. A negative signed `pread64` offset gives
`EINVAL` before requesting a slot. Otherwise use the low descriptor word
and the same inherited profile and live pair check as for a seek.
Confirmed absence gives `EBADF`. A stale selection withholds the result.

For inherited streams positional access gives `ESPIPE` before direction
and count. Ordinary output-only reads give `EBADF`. An input read with
a valid zero count needs no stream data. Defer a positive input read
to the stream owner. This comparison covers inherited streams and
readable immutable descriptions. It gives no file authority to a
directory, pipe or mutable object.

For the bounded x86-64 profile check the exact sum of the numerical
candidate and full count against 2^47 minus 4096, inclusive. TK-DEC-363
corrects the earlier 2^47 limit in both source and the shared
[provider](../../src/topal-compiler/src/systems_file_descriptions.rs)
using [the four-level range checks](../knowledge/x86_64/file-transfer-research.json).
An excessive end gives `EFAULT` even at EOF. Never retain the candidate
in the portable request. Complete the signed interval check with the
chosen position before clipping. Only the resulting prefix needs
writable capacity. Match the decoded slot number against the observation
before accepting its owner or absence. The address limit and 256-byte
quantum are profile choices. No integer here denotes a host address to
access.

## TK-VFS-IMMUTABLE-DELIVERY-001

The serialized owner keeps the original state private while preparing
one read. Select the same prefix as the existing count-based service.
A zero or EOF result requires no writable capacity or delivery. If a
positive prefix exceeds a known nonnegative capacity, report `EFAULT`
without proposing any bytes. Missing or negative capacity leaves a
positive transfer unconfirmed.
Otherwise offer exactly those bytes. Only an identical complete receipt
permits publication. A missing, altered or unsolicited receipt withholds
the result and preserves the original state. A successful positional
transfer never installs its offset, even temporarily. Sequential success
advances every alias by the returned length.

Match the reference, supplied position or sequential choice and complete
count before reporting the result. A byte count alone cannot identify
an invocation. Keep the preparation and receipt together within one
serialized call.
Values cannot authenticate delivery or identify identical replies from
different calls. A real binding still owes the [live transfer rules](../../spec/systems-profile.md#topal-systems-static-process-fd-read-001--position-derived-immutable-file-reads)
and [positional obligations](../../spec/systems-profile.md#topal-systems-positional-file-transfer-001--invocation-owned-regular-position).

## TK-VFS-SNAPSHOT-TRANSFER-001

TK-DEC-396 selects a [generated file](#tk-vfs-snapshot-file-001) for
a single [procfs read](../knowledge/common/procfs.md#lk-proc-auxv-001--saved-auxiliary-vector).
Keep the [ordinary boot member](reusable-static-file-descriptions.md#shared-operations)
on its one-quantum path. Only the snapshot owner admits a nonempty
backing with reported size zero. Its read must still select the live
reference and validate the full signed interval before clipping,
including at EOF. Use the actual backing end and known writable prefix
for the logical result. Missing capacity cannot authorize a positive
offer. A confirmed zero capacity refuses a nonempty transfer.

Split that result into consecutive pieces of the description's quantum
with a possibly shorter last piece. Each piece carries a displacement
from the start of this transfer and the selected bytes. Bound work by
the retained content, never the untrusted requested count. Zero or EOF
requires no pieces. Validate the entire receipt against this one offer,
including order, boundaries and every byte. A mismatch or unsolicited
receipt withholds the result and preserves the original state. A known
partial extent limits the offer in advance. Missing evidence for a
later piece cannot establish successful delivery of an earlier one.

Keep the proposal private. Confirm all pieces together. Commit a
sequential position once for the total. A supplied offset leaves the
shared position unchanged. Retain the same owner and backing through
completion. The live owner must establish binding, access, serialization,
the exact writable prefix, actual copy and cleanup on every path.
Inconsistent reports cannot undo a physical transfer. The source checks
do not establish fault handling during a live transfer.

## TK-X64-SNAPSHOT-READ-001

TK-DEC-397 reuses [descriptor admission](#tk-x64-descriptor-read-001).
Match the completed reference, requested count and optional position.
For data, require contiguous pieces starting at displacement zero. Each
nonfinal piece must contain 256 bytes and the final one must contain
one to 256 bytes. Require the exact sum, at most the requested count.
Zero requires an empty sequence. Errors require no claimed data or
pieces and follow the existing result rules. A stale report, inconsistent
flags or malformed sequence yields no result. Publish the result and
position together only after these checks.

The quantum belongs to the target binding. Another architecture supplies
its own word and transfer bounds. No ordinary file, console, directory or
other owner gains a new result path through this adapter.

## TK-VFS-READ-COUNT-001

TK-DEC-399 makes the size calculation shared by ordinary files and
[snapshots](#tk-vfs-snapshot-transfer-001) available to the isolated
[numeric compiler check](../../spec/systems-profile.md#topal-systems-numeric-runtime-001--owned-temporary-numeric-runtime).
Given nonnegative length, offset, count and limit, return zero if
`length - offset` is nonpositive. Otherwise return the smallest of
the positive difference, count and limit. Keep the arithmetic exact
even when the offset is the largest unsigned word and the file is empty.

TK-DEC-400 uses the same public Topal function inside the read owner.
It supplies the transfer quantum for an ordinary read and the actual
backing length for one snapshot read. Selection still follows the
complete interval and reference checks. Writable extent, transfer
confirmation and the shared position remain separate decisions.
A target with a different word width needs its own range proof and
private conversions. The compiler check builds no runnable kernel,
takes no file or address and supplies no stack or cleanup evidence.

## TK-VFS-SNAPSHOT-PUBLICATION-001

TK-DEC-401 makes [joint publication](#tk-x64-snapshot-read-001)
an explicit owner operation. Keep the original file and the proposed
change through the target decision. Exact byte confirmation is
necessary but insufficient. For example, six bytes transferred in
three two-byte pieces pass the portable receipt check. The x86-64
adapter must withhold that result because the first two pieces are
short. Taking the proposed position at receipt time would lose data
for the next reader.

Pass the target's decision back with the report it checked. Require
the same reference, offset choice, count, amount, piece boundaries
and outcome flags. A data reply also requires the identical returned
count, including zero. Otherwise retain the original state and publish
no result. Preserve the portable failure for a matched error report.
The target supplies the signed Linux result before register encoding.
A refusal or invalid interval cannot justify a nonnegative result.
Only a report for an untouched owner permits an early zero without
file data. An unconfirmed receipt can never publish a number.
Return the resulting transition and target value together.

The binding must serialize the complete call and use the target
decision for this invocation. These data comparisons cannot distinguish
identical observations from separate calls or undo bytes already
transferred. Other targets can apply their own piece and error rules.

## TK-VFS-IMMUTABLE-WINDOW-001

TK-DEC-404 provides a bounded positional view of metadata already held
by the immutable owner. One consumer is the [program table reader](elf-interpreter.md#tk-x64-elf-window-001).
The authorized caller supplies a live reference and a positive bound
for this operation. The request names a correlation tag, object,
description, file offset and byte count. Preserve the tag verbatim.
Only the caller knows the meaning of the tag.

Require an ordinary file with the exact reported backing length and
a matching object and description. Check the live serial, the caller's
bound and the entire signed interval before selecting any data. Apply
[the shared read count](#tk-vfs-read-count-001) to the actual length.
Return the request with its bytes, including an empty list at EOF.
A closed reference, mismatch or unavailable observation yields no bytes.
Never advance the shared position.

This is an internal view of retained bytes. It has no application
destination or receipt. The application read quantum and copy
requirements still apply to all user transfers. The binding must
supply an independently bounded request and retain the backing and
the reference for the entire observation.

The [private file lifetime](interpreter-file.md#tk-vfs-retained-file-001)
uses this operation for a second file without placing it in the
application's descriptor table.

## TK-VFS-RANGE-READ-001

TK-DEC-485 opens an immutable regular file whose bytes are supplied
on demand. A sparse file can have several links and no complete byte
array in memory. Keep the [dense file](#tk-vfs-immutable-read-001)
and its extent operations separate. Use the same description and
serial discipline for aliases and last close.

Require a checked view and the same view from the owner that granted
read access. Compare device, media generation, partition base and
length, object, object generation, file size, permission and special
bits, and link count. Require positive device, media generation, span,
object and links, a nonnegative base and object generation, a size in
the target's offset range and mode bits below 4096. The owner pins
one stable view through the final close, supplies a fresh description
identity and serializes every operation. Matching numbers can detect
mix-ups. Only the owner can establish permission, freshness and stability.

TK-DEC-486 follows [the full request checks](#tk-vfs-immutable-read-001)
and [shared count calculation](#tk-vfs-read-count-001). Check a negative
explicit offset before resolving the reference. The binding must still
check native address arithmetic after reference and rights checks and
before interval admission. Require capacity for the entire selected
amount before requesting any bytes. Zero and EOF require no transfer.

Assemble one bounded result privately. Each provider piece must carry
the same view, the exact next offset and a nonempty sequence of octets
within the remaining amount. A missing, extra or inconsistent piece
invalidates the assembly. Never expose a prefix on an incomplete read.
Only a complete result can be offered for delivery. Require the exact
byte receipt for that offer and no receipt when no transfer was offered.
On failure preserve the original description. Advance the shared
position only on sequential success. Discard private state after each
call. The binding still owns destination checks, staging and erasure.

## TK-VFS-RANGE-DESCRIPTOR-001

TK-DEC-488 connects the [range owner](#tk-vfs-range-read-001) to
the [descriptor table](reusable-static-file-descriptions.md#shared-operations).
Use the proposed description identity when opening. Only a granted
view can supply the acquisition report. Duplication and close require
the exact live serial held by the slot. Report the new reference or
whether the released reference was the last. Retain the old owner and
table until both changes agree. Observe metadata through that same
reference. An old pair cannot identify a file after slot reuse.

TK-DEC-489 keeps the [decoded read request](#tk-vfs-immutable-delivery-001)
with the original description throughout assembly and copy. A missing
reference leaves the owner untouched and requests no file data.
Report the exact reference, offset choice, full count, confirmed bytes
and disposition. Preserve the difference between empty bytes, no
transfer, a refused destination and an invalid interval. An incomplete
or failed provider read has no confirmed byte count.

TK-DEC-543 supplies the [file loader](root-block.md#tk-ext4-file-load-001)
with one receipt for each piece accepted into this private assembly.
Derive the updated call and receipt together from the existing
[range checks](#tk-vfs-range-read-001). Report the exact accepted
view, offset and bytes with the next window of that same call.
A complete assembly has a receipt and no next window. A failed
assembly has neither. Keep the failed call so later input cannot
restart it. A receipt acknowledges storage only. The copy and
target decision below still govern publication and file position.

## TK-VFS-RANGE-FILES-001

TK-DEC-732 gives one serialized descriptor table a collection of its
live [range descriptions](#tk-vfs-range-descriptor-001). Keep one
entry for each successful open, even when two opens name exactly
the same file version. Other providers can occupy intervening
description identities. The slot number and inode number cannot
select an entry on their own.

Start empty with the table. Install only the result of the
[first reference check](source-boot-open.md#tk-vfs-open-install-001).
Require an identity greater than every one previously installed in
this collection. Preserve that bound across closes. Keep the complete
description including current position, live serials, next serial and
transfer limits together. Require both the identity and a live serial
on lookup. Absence, an unrelated reference or an expired serial
selects no owner.

Publish the successor collection with the descriptor table only on
agreement. A rejected update preserves the entire input collection
and cannot authorize the corresponding table change. The caller
must use the current table and collection together, pin the backing
for every installed description and retain only the successor.

TK-DEC-733 prepares a [duplicate, replacement or close](source-descriptors.md#tk-vfs-descriptor-001)
privately. Acquire the new reference first when copying. Retire
the proposed releases in slot order against the intermediate
collection. Check the actual finality of every close. A replacement
between aliases of the same description must keep the new alias.
On the last close remove the description and preserve every other
entry and the upper bound on identities.

Return the acquisition and ordered releases together only on
success. Use this operation when the affected references all belong
to this collection. A missing owner or incorrect finality invalidates
the whole report. For descriptor calls the table must confirm the
returned number, complete resulting state and original assignment or
close. Publish the collection only after matching that confirmation
to the whole report. Never release a file for a failed or withheld
operation. The unchanged self-target of `dup2` requires no edit.

TK-DEC-734 starts a [read](#tk-vfs-range-descriptor-001) with
the current description selected by the decoded reference. Retain
the original description through the copy receipt and the
[target decision](#tk-x64-range-read-001). For a selected reference,
require the same live description at publication, including the
position, next serial, all live references, file version and limits.
Check the successor still owns that reference. A mismatched receipt,
decision or owner withholds the result and preserves the current
collection. An immediate result without a reference needs no owner.

Publish the signed result with the updated collection. A sequential
read advances the position for all aliases together. A positional
read leaves it alone. Neither can change a separate open of the
same inode. Keep calls serialized through publication. Comparing
the retained fields cannot distinguish identical states.

TK-DEC-846 checks the [current request](#tk-vfs-range-descriptor-001)
before offering assembled bytes to the copy owner. Compare its
reference including the serial, offset choice and full count with
the saved call. Select the live description again and require the
same fields as at publication. In particular, closing an alias can
change the owner even when the issuing slot still exists. Changes to
another description need not suppress this offer.

Return only a complete nonempty transfer. Missing data, errors and
zero-length successes still go through their ordinary result checks.
Do not treat absence of an offer as a successful zero-byte read.
Keep the call private and the table serialized through the copy,
receipt check and publication. Recheck the description at publication
even after a successful offer. The copy owner remains responsible
for validating the destination and reporting what it actually copied.

## TK-VFS-RANGE-SEEK-001

TK-DEC-551 applies the [three arithmetic origins](#tk-vfs-immutable-seek-001)
to a [file supplied on demand](#tk-vfs-range-read-001). Use zero, the
position shared by all live aliases or the size in the pinned view.
An extent, a piece received from storage and the length of the last
read cannot establish file size. Seeking needs no storage request.

Use the [descriptor admission and result checks](#tk-x64-descriptor-seek-001).
Require the exact live description and serial and one selected origin.
Keep the signed limit supplied at open. Reject an unrepresentable
result with the original state. A successful move changes only the
shared position, even beyond EOF. The next sequential window starts
there. A positional read still supplies its own offset.

The serialized owner finishes any pending read and publication before
seeking. Keep the proposed description private until the adapter
confirms the result for this invocation. Withhold an owner result
for an absent or stale reference, conflicting choices or an extent
search. A range file may have holes. Applying the [dense rule](#tk-vfs-immutable-extent-001)
would invent an answer. Use the [separate extent operation](#tk-vfs-range-extent-001)
when the owner has a complete data map.

## TK-VFS-RANGE-EXTENT-001

TK-DEC-553 searches an ordered [data map](root-block.md#tk-ext4-data-ranges-001)
on one immutable range description. Use the same live pair and
single-choice checks as [arithmetic seeks](#tk-vfs-range-seek-001).
Require the exact description and all nine fields of its pinned view.
Each interval must start at or beyond the previous end and contain
at least one byte within the file. Check the entire list even after
finding an answer. Unknown, crossed or invalid inputs give no report.

Apply the [sparse file rule](../knowledge/common/kernel-design.md#lk-core-ext4-014--sparse-file-positions)
to the absolute start. For data take the first covered byte at or
after the start. For a hole carry the candidate forward through
every covering interval, including those beginning exactly at the
preceding end. A start outside the file or a data search with no
match gives a report with no position. A valid hole search can
return the file size. The shared position plays no role in the search.

Hold the original description and report together. Publish only
after the adapter returns that report with the exact selected position
or a negative result for a confirmed miss. Move the position for
success only. Withhold an absent, crossed or inconsistent decision.
The owner supplies complete intervals and serializes the operation.
An ordered list cannot prove completeness, stable backing or freshness.

## TK-X64-RANGE-EXTENT-001

After [native argument admission](#tk-x64-descriptor-seek-001),
check the report's live reference, absolute start and choice against
the decoded request. Require the size to fit the signed offset domain.
A position must be at least the valid start and below the size for
data, or at most the size for a hole. Return `ENXIO` for a confirmed
miss. Withhold a miss on a hole search starting inside the file.
Keep the report with the signed result for the [owner](#tk-vfs-range-extent-001).
The adapter checks the bounds. Only the owner knows which intervals
are data. Immediate errors and dense files retain their existing path.

## TK-VFS-RANGE-STAT-001

TK-DEC-555 joins the [open inode attributes](root-block.md#tk-ext4-file-stat-001)
to a [live reference](#tk-vfs-range-descriptor-001). Use the same
serial check as a read. Match the description and all nine retained
view fields against both the observation and the mount's confirmation.
The latter authorizes this observation and supplies the encoded
filesystem device and the IDs visible to this caller. This first
binding accepts identity mappings only. Require agreement with both
inode IDs. Never use the storage owner number as a filesystem device.

Return the regular file type with the retained permissions, object,
links and byte size. Preserve the observed preferred block size,
allocated sectors and three times. Any missing or mismatched input
withholds the record. The table owner distinguishes a known bad
descriptor from an incomplete observation. Neither observation nor
delivery changes the position or descriptor flags. Keep the table,
mount generation, credentials and attributes stable through delivery.
Value equality alone cannot establish that ownership.

Use the [mounted x86-64 encoder](boot-stat.md#tk-x64-mount-stat-001)
for field widths, capacity and the exact receipt. The [native
rule](../../spec/systems-profile.md#topal-systems-static-process-fd-metadata-001--description-derived-native-metadata)
also requires a live writable destination and erasure of private
staging. Other targets can supply their own layout for these fields.

## TK-VFS-PATH-STAT-001

TK-DEC-559 checks the [delegated stat request](root-block.md#tk-ext4-stat-path-001)
and complete regular view against the mount confirmation. The
confirmation binds the visible filesystem device and caller IDs to
that same request and view. Apply the [descriptor ownership rule](#tk-vfs-range-stat-001)
and use the same attribute assembly for this file. No descriptor,
slot reservation or read cursor participates in pathname observation.
Only the selected file's verified attributes may reach the mounted
encoder. An absent observation or failed confirmation supplies no
fields. The filesystem owner retains any confirmed lookup error.

The [path and descriptor rule](../../spec/systems-profile.md#topal-systems-static-process-path-metadata-001--coherent-object-observation)
requires identical results for the same stable object. A different
mount, suffix, final follow decision or remaining allowance cannot
use a saved reply, even for an identical inode. Keep this request,
the mount and the immutable object stable through delivery.

TK-DEC-560 includes the [verified member type](root-block.md#tk-ext4-stat-directory-001)
in both the pathname observation and mount grant. Accept type 4 for
a directory and 8 for a regular file, using the Linux mode's high
four bits. Require an exact match and combine the type with the
low twelve permission and special bits just once. The existing
regular description always supplies type 8. Directory observations
cannot open a regular description or change a directory position.

TK-DEC-564 admits type 10 for the [short link itself](root-block.md#tk-ext4-stat-link-001).
Confirm the same no-follow request, type and view, with a final name
ending in a non-separator, one through 59 target bytes and zero
allocated sectors. Keep the remaining traversal allowance unchanged.
The filesystem owner verifies the complete search and stored text.
The mount decision cannot establish those facts from a size alone.

## TK-VFS-SEARCH-MEMBER-001

TK-DEC-569 binds a [mounted program search](interpreter-lookup.md#tk-vfs-file-search-001)
to a [verified member](root-block.md#tk-ext4-stat-result-001).
The mount owner supplies a separate confirmation with the original
search identities and spelling, the exact delegation, file kind,
all nine fields of the storage view and a positive VFS object number.
It must keep the association between that number, mount and view
stable through the subsequent open and retention decisions. Two
different volumes can use the same inode number. The number in the
VFS report belongs to the mount owner's mapping.

Require the filesystem and mount to agree on the complete request,
kind and view. Follow final links. A link awaiting traversal cannot
supply a terminal result. Retain the verified size and permission
bits, including a zero length or absent execution bits. Require a
valid member view. A directory must have the [allocated directory
representation](root-block.md#tk-ext4-stat-directory-001).

Before returning the choice, require the same pending search origin,
mount, exact suffix, final follow choice and remaining allowance.
Reject numbers already assigned in the frozen namespace, including
the mount point itself. A directory gives the caller's directory
error. A regular file goes to the [independent execution decision](exec-input.md#tk-x64-exec-open-001).
The mount confirmation conveys no permission to read or execute
the file. It creates no descriptor. An absent, inconsistent or
stale observation gives no file and no application error.

## TK-VFS-ROOT-STAT-001

TK-DEC-561 consumes a [mounted root observation](root-block.md#tk-ext4-root-stat-001).
Require the positive mount selected by the pending namespace operation
to match both the reply and the current mount confirmation. Match the
entire view including volume, generation, size and permission bits.
Apply the [same ownership rules](#tk-vfs-path-stat-001) with the
confirmed device and caller IDs. Present the root as a directory.
The filesystem owner determines its inode number.

A missing or contradictory observation cannot supply fields or a
lookup error. A delegated child, an unresolved link and a local
directory cannot consume a root reply. Keep the mount, media and
access decision stable through the [complete transfer](boot-stat.md#tk-x64-stat-delivery-001).

## TK-VFS-RANGE-PROVIDER-001

TK-DEC-545 binds the initial [storage window](#tk-vfs-range-read-001)
to the open description that requested it. Two opens of one inode
may have equal views and positions. Only references to the same
description share a provider. Check the exact live serial as part
of [preparing the call](#tk-vfs-range-descriptor-001). Derive the
description identity and full view from that call's retained owner.
Return them together with the selected offset and bounded amount.
Do not pass a slot number or ask the caller to choose an identity.

Only a nonempty read with sufficient capacity and an empty private
assembly can start a provider. A stale reference, zero length, EOF,
error or failed assembly cannot do so. After the first piece the
remaining window belongs to the existing loader. Use the collection
report for continuation. It cannot authorize starting a second cursor.
As with all immutable states, the serialized owner must use the current
call and keep the description and its backing together until last close.

## TK-VFS-RANGE-ADVANCE-001

TK-DEC-548 makes a [provider read](#tk-vfs-range-provider-001) advance
only after both owners accept the same piece. Keep the collected call
private. Derive a report from the [collection](#tk-vfs-range-descriptor-001)
only if a piece was accepted. Include the description, original start
and selected amount, the exact versioned piece and the remaining window
or its absence. The original start and amount stay fixed even when a
later positional read could request the very same suffix.

Require the provider's confirmation of that entire report before using
the updated call. Two missing reports never agree. On a missing or
changed confirmation discard the private assembly and fail the call
as invalid backing. It offers no transfer, has no next window and
cannot be resumed by another piece. Preserve the original file and
position. A matching final confirmation permits the ordinary copy and
[target decision](#tk-x64-range-read-001). It does not publish either.

The serialized owner must keep proposal and reply paired, retire
outstanding work on failure and use each transition once. The report
detects disagreement. It cannot authenticate a provider or distinguish
identical observations from different invocations.

TK-DEC-848 carries an opaque caller value alongside the private
range call. Start both together from one selection. Form a proposal
with the same value and keep it through confirmation, including a
failed confirmation. Only the original provider window and the
ordinary piece report go to storage. Neither contains the caller
value. A partial confirmation keeps the remaining window with the
existing loader and cannot start another provider.

TK-DEC-849 keeps the final proposal with the invocation when the
provider can withdraw its confirmation. Accept it for delivery only
after a matching reply completes a nonempty transfer. A later reply
cannot repair a rejected or partial delivery. Before offering a copy
and again before publication, require a current reply matching that
same proposal. Compare the last piece, even if a different division
of the same bytes could produce the same completed transfer.

On disagreement discard the delivery. Withhold the copy offer or
return the current file collection without a signed result. This
check supplements the live descriptor, description and copy receipt
checks. The serialized owner supplies each fresh observation, keeps
the delivery with its provider and retires both on failure.

TK-DEC-851 carries the same invocation from the first provider
request through any number of confirmed pieces to the held delivery.
Admit only an initial nonempty request. A pending delivery accepts
the next piece for this call and exposes the ordinary report. On a
matching partial confirmation keep the updated call pending for
the existing loader. On a matching final confirmation retain the
proposal for the checks above. Distinguish both states from refusal
without exposing bytes or a second provider request.

Neither a pending nor a refused delivery can authorize copying or
return. Refuse an extra piece after completion and all subsequent
pieces after failure. The separate operation that requires a final
piece still refuses partial confirmations.

TK-DEC-854 lets a provider bind one delivery to its original
window. Only the initial pending delivery can supply that request.
For each pending or completed delivery the provider can check
whether a saved request still matches. Require the exact description,
file view, starting offset and selected amount. A confirmed prefix
changes the remaining window but keeps this identity. A refusal
matches no request. Checking a match never releases data or starts
a new cursor.

## TK-X64-RANGE-READ-001

TK-DEC-490 uses the [ordinary read adapter](#tk-x64-descriptor-read-001)
to return its decision together with the report it checked. Publish
the signed value and owner state in one step. The owner compares the
entire report, including each byte. Require the exact returned length
for data, including zero. Only a matched interval or capacity error, or
an untouched owner on an immediate return, can report a negative number.
Only the latter can also return zero without data. Withhold an absent
decision, a positive number without data or any mismatch. Keep the
original description in every withheld case, even after a correct
copy receipt.

The x86-64 binding supplies the signed offset maximum and 256-byte
quantum at open. Its decision is for this serialized invocation.
Equality checks cannot authenticate a target decision, distinguish
identical reports from separate calls or undo an actual copy. Other
targets supply their own read limits, argument checks and error codes.

TK-DEC-491 binds the slot proposal to those limits in the x86-64
adapter. Preserve an absent proposal. Use the same transfer limit
when opening and when checking a result. The [root member](root-block.md#tk-ext4-range-001)
supplies the file view and bytes. The table supplies the description
identity. A read grant, confirmation of delivery and the target's
decision still have separate owners.

TK-DEC-847 joins these checks for a process reading an installed
range file. The serialized owner retains the original x86-64 words,
inherited descriptions and private call. At request, offer and
return, select the slot from the decoded arguments. Require the
live file collection to confirm the exact pair and the table to
confirm its status. Use the existing descriptor adapter for rights,
interval and offset checks. Only a request with an owner belongs to
this path. Leave immediate results and other providers to their
ordinary handlers.

Keep the destination in the target binding. Pass only the portable
request and checked capacity to the range owner. Pair a nonempty
[current offer](#tk-vfs-range-files-001) with the original numerical
destination. Require the same destination on the copy receipt, then
check the bytes, derive the signed decision from that exact outcome
and publish it with the current collection. Missing or extra receipts
still follow the ordinary range checks. Never turn a wrong destination
into an absent receipt. A refused result retains the current collection.
Word equality cannot establish writable memory or actual delivery.

On x86-64 the [caller value](#tk-vfs-range-advance-001) retains
the inherited descriptions and original words at selection. Keep the
numerical destination there, outside the portable request. Take
the offer and return from the retained pair and current owners.
Neither operation accepts replacement arguments. A second call
can have the same provider window and different copy destination.
Its receipt cannot finish the first call. The serialized owner must
keep each pair together and discard it after return. Immutable pairs
alone cannot enforce exclusive ownership, erasure or one-time use.

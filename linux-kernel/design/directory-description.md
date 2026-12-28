# Sharing one directory position

TK-DEC-334 applies the [existing file description lifetime](reusable-static-file-descriptions.md#shared-operations)
to a [retained directory](directory-cursor.md). An alias sees the latest
position, including progress made through another alias. Two opens of the
same directory each start at zero.

## TK-VFS-DIRECTORY-DESCRIPTION-001

The [descriptor table](reusable-readonly-namespace.md#portable-model-and-copying)
owns native slots, their flags, allocation, replacement and the association
with a live description. After these checks, a serialized owner can model
one description using a positive identity, its immutable ordered record
widths, a single index, the next reference number and a set of live
references. The owner supplies a fresh description identity for each open
and keeps its listing and access rights valid. Numbers in this model carry
no rights.

Each operation returns the next state and one reply. The owner retains
only that next state. For a live description, the reference count is
the number of live references. A reference consists of the description
identity and a serial local to that description.

| Operation | Transition |
| --- | --- |
| Open | Validate the positive identity and every width. Create a description at zero and return reference 1. An empty listing is valid. Invalid input returns an inactive state and `InvalidSnapshot`. |
| Duplicate | Allocate the next serial and return the new reference. Retain the same position. Never reuse a serial within a description. |
| Read | Apply [directory-step](directory-cursor.md#tk-vfs-directory-001) once at the shared index. Keep the index on a refusal, a rejected transfer or EOF. A completed span advances every alias. |
| Close | Remove exactly the selected reference. Return `ReferenceClosed` while another remains. On the final close return `DirectoryReleased` and an inactive state containing no widths, position or references. |

For duplicate, read and close, first require a matching identity and live
serial. Otherwise return `NoDirectoryReference` and the unchanged state.
This includes repeated close and attempted use after final release.
A fresh open can assign serial 1 again under its new identity.

This is a pure transition over already resolved references. It assumes
one owner serializes all operations through completion. It cannot stop
replay of an old state, enforce identity freshness across opens, allocate
a Linux descriptor, authorize access or erase physical storage. The
live table and transfer service must meet the existing
[descriptor](../../spec/systems-profile.md#topal-systems-static-process-fd-table-001--owned-descriptor-and-description-state)
and [directory requirements](../../spec/systems-profile.md#topal-systems-static-process-directory-read-001--shared-directory-cookies).

## TK-VFS-DIRECTORY-TRANSFER-001

TK-DEC-335 separates record selection from the observation that the
selected bytes reached the caller. A service using the one-call
`directory-read` model has to supply an outcome before it sees the
records. A service that needs the bytes first uses these steps.

1. Retain the immutable listing, identity and access decision through
   completion. Serialize changes on the shared description. Call
   `directory-prepare` with that description, a resolved reference and
   the request and staging limits. Check the reference before computing
   the [plan](directory-cursor.md#tk-vfs-directory-001). Keep the original
   position unchanged.
2. `directory-span` yields `Some (start, end, size)` only for complete
   records. The target uses that span and the same listing. On x86-64,
   `stage-dirents64` applies the [existing encoding checks](x86_64-directory-records.md)
   and returns no bytes when there is no span or encoding fails.
3. Give `directory-finish` the current state, the preparation and
   `Some count` for a confirmed complete transfer or `None` on rejection.
   The owner supplies this observation. Constructing bytes alone cannot
   confirm delivery. If no reference was resolved, report
   `NoDirectoryReference`. Recheck a resolved reference and its position
   against the current description and repeat the plan with the saved limits.
   A closed or foreign reference returns `NoDirectoryReference`. A changed
   position, ordered widths or plan returns `StaleDirectoryPlan`. Preserve
   the current description on either refusal. For an unchanged plan, advance only on
   an exact count for a nonempty span. Retain the position on any other
   observation, including a short or excessive count. Preserve the plan's
   reason for EOF or insufficient capacity.

For example, one alias can prepare 72 bytes at index zero. If another
has already advanced to index three, repeating the earlier completion
must preserve index three. This check is a consistency guard. It cannot
replace serialization, owner identity, single use of a preparation,
validation of the destination or handling a partially visible transfer.
The [complete-transfer profile](reusable-readonly-namespace.md#resolution-and-operations)
assumes a rejected transfer has published nothing. A live implementation
needs separate evidence for Linux partial copies and staging erasure.

## TK-VFS-DIRECTORY-WINDOW-OWNER-001

TK-DEC-338 lets the owner check a result from the
[bounded scan](directory-cursor.md#tk-vfs-directory-window-001) before
offering a span to the encoder. The owner retains its reference, index,
complete ordered widths and both limits for the duration of the request.

1. `directory-request` resolves the reference. `directory-window-input`
   exposes just the widths, start and two capacities for the checked
   transport. Require at most 64 widths in 1 through 65535, a start
   between zero and the listing length, and unsigned 64-bit capacities.
   Return `None` if any condition fails. Never truncate the listing.
   The ordinary `directory-prepare` path keeps its exact arithmetic and
   accepts larger lists. Other targets can qualify a different transport.
2. `directory-accept-window` rechecks the reference and compares the
   current index and full width sequence with the retained values. A
   missing reference or stale request produces no span and preserves the
   [existing reply](#tk-vfs-directory-transfer-001) at completion.
3. Check all five returned fields. Check the index bounds before taking
   the slice. Its sum must fit both limits. If another record remains,
   adding its width must exceed at least one limit. Positive widths make
   these conditions sufficient for maximality. Require the exact sum,
   a valid result, EOF precisely when the **starting** index was at the
   end, and a short-request flag precisely when no record fit and the
   first exceeded the request. Missing, unsupported or inconsistent
   results yield no span and report `InvalidDirectoryWindow` on completion.
   There is no implicit retry or conversion to EOF.
4. An accepted result follows the same encoding and completion checks
   as an ordinary preparation. Compare all saved widths again, even if a
   changed listing would yield the same end and byte count. For example,
   `[24, 40]` and `[40, 24]` both fill a 64-byte request.
   They describe different record boundaries.

Equality of widths cannot establish the identity of names, cookies or
contents. The owner still pins the listing and serializes access. These
pure checks neither call freestanding code nor establish user access,
transfer success or resource bounds for a live caller.

## TK-VFS-DIRECTORY-LISTING-001

TK-DEC-339 binds the complete immutable listing to the open description.
Names such as `bin` and `lib` have equal encoded sizes. A width-only
description can model progress, but cannot supply records for this path.

1. After access and visibility checks, the target pairs each ordered
   listing with its exact widths. Each row carries an object number,
   continuation cookie, kind and component bytes. The VFS treats those
   fields as opaque values. The [Linux binding](firmware-directory-objects.md)
   supplies their meaning for firmware. The [x86-64 adapter](x86_64-directory-records.md)
   validates representation and calculates widths. Another architecture
   may supply a different layout for the same rows.
2. `directory-open-listing` requires a present listing, one positive width
   per row and a positive description identity. An empty listing is valid.
   Keep both sequences in the description, request and preparation.
   Duplicate, advance and nonfinal close preserve them. Final close drops
   them from the new state. Only widths and counts reach the numeric scan.
3. `directory-staging` rechecks the preparation against the current
   description. Require the same live reference, index, complete listing
   and plan, including rows beyond the selected page. Only a nonempty
   span from a retained listing gives the target both sequences and the
   span together. The target rechecks every width before encoding.
4. `directory-finish` compares the same retained values again. A stale
   preparation cannot consume the position even with an exact confirmation.
   The owner still must hold the snapshot, serialize the transfer and
   confirm only the bytes actually delivered. Equal rows cannot prove
   fresh identity or authority. Dropping a value establishes no physical
   erasure.

## TK-VFS-DIRECTORY-STAT-001

TK-DEC-562 observes an [open directory](root-block.md#tk-ext4-listing-stat-001)
without moving its shared position. The descriptor table, directory
owner and current access decision must refer to the same operation.

1. Select the live reference for the requested slot. Use the complete
   [measured listing](#tk-vfs-directory-listing-001) to confirm the
   current description, serial and ordered rows. Reject width-only,
   missing and stale references, including another live alias when
   the serial differs from the one selected.
2. Require the retained description and every row from the filesystem
   reply to match the checked directory. Use the [mount rules](immutable-file-description.md#tk-vfs-root-stat-001)
   for that directory's own view, visible device, ownership and mode.
   The listing and its length cannot supply the inode's byte size,
   link count or allocation.
3. Keep the table, mount, directory and metadata stable until the
   [stat transfer](boot-stat.md#tk-x64-stat-delivery-001) completes.
   Leave descriptor flags and the next directory cookie unchanged.
   A contradiction supplies no fields. Only the table can establish
   a missing descriptor.

## TK-X64-DIRECTORY-IO-001

TK-DEC-364 distinguishes [byte reads and directory iteration](../knowledge/x86_64/abi-and-entry.md#lk-x64-directory-io-001--byte-reads-and-directory-iteration).
Use the same [slot and owner observation](immutable-file-description.md#tk-x64-descriptor-read-001)
for both. An open flag can constrain lookup but cannot establish what
object was opened. Require a live description and serial. A model that
only retains widths cannot serve as a measured directory.

* `read` and `pread64` keep their existing ordering up to the owner.
  On a confirmed directory, test the full supplied positional interval
  before returning `EISDIR`. Count zero also gives `EISDIR`. Neither
  call prepares records, tests writable capacity or changes a cookie.
* `getdents64` uses the low 32 bits of the descriptor and count. Missing
  slots give `EBADF`. The inherited stream and executable descriptions
  and confirmed live regular files give `ENOTDIR`. Only a matching
  directory observation permits iteration. A stale, contradictory or
  missing observation gives no answer. Resolve type before checking
  record width. EOF and short requests require no destination.
* Use the [measured listing](#tk-vfs-directory-listing-001) and the
  private staging limit for selection. A short user count gives `EINVAL`.
  Insufficient private storage is an internal limit. Do not expose it
  as a short user count. The caller must report this gap.

## TK-VFS-DIRECTORY-DELIVERY-001

Keep selection, encoding, delivery and completion within one serialized
operation on the same live slot. The [encoder](x86_64-directory-records.md)
checks the retained page before offering bytes. Known writable capacity
below the selected size gives `EFAULT` for the bounded complete-copy
profile. An unknown capacity for a positive transfer withholds the
result. Neither advances the shared index. Partial copies and terminal
erasure still require separate evidence.

For a positive transfer compare the entire reported byte sequence with
the freshly encoded current page. Give the [owner](#tk-vfs-directory-transfer-001)
a count only after a match. The owner rechecks its reference, listing,
start and plan before advancing. Report success only when that advance
agrees with the transfer. Withhold the result on a missing or altered
receipt, or a receipt for a request without a page. An equal length
cannot identify the records. These checks do not authenticate an external
copy or distinguish identical replies from different calls.

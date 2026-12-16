# Process descriptor slots in Topal

TK-DEC-346 applies the [existing file description contract](reusable-static-file-descriptions.md)
to the [file owner](immutable-file-description.md) and [directory owner](directory-description.md).
All three use immutable values. The process owner serializes an operation
from input through publication. It retains only the resulting state.

## TK-VFS-DESCRIPTOR-001

A live table has a positive slot limit, a fresh description number, an
ordered set of occupied slots and a next serial and status per open description.
Each slot holds its number, description, serial and close-on-exec bit.
Slot numbers start at zero. A missing row denotes a free slot and holds
no reference or flag. Description numbers and serials are positive.

* Open selects the lowest free slot and a fresh description with serial
  one. Independent opens of the same object get separate identities.
  The caller must bind the backing, rights, status and initial position
  before publishing the slot. The [name and access checks](readonly-open-access.md)
  still apply even when a slot is available.
* A duplicate refers to the same description with a fresh serial.
  Never recycle a serial after a nonfinal close. The requested descriptor
  flag is independent of every other alias. Validate the source before
  allocating at or above a lower bound. Distinguish an invalid bound from
  a valid range with no space.
* For explicit replacement validate before changing either slot.
  A live self-target for `dup2` preserves the slot including its flags.
  `dup3` rejects a self-target. With distinct numbers, retain the new
  reference before dropping any former target. Two aliases can name
  the same description. In that case the replacement cannot be a final
  release.
* Close returns one release. Flag changes return none. A failed exec
  preserves the table. On success remove exactly the marked slots.
  Terminal cleanup releases all remaining references and retires the
  table. For each group of releases in ascending slot order only the
  last one can end a description's lifetime, and only if no alias
  survives. Remove the serial counter on that release.

The proposal retains its original table until confirmation. Compare the
current capacity, fresh identity, ordered slots, flags, next serials and status
with that snapshot. Closing and reusing a slot can restore the same set
of occupied numbers while changing an owner's next serial.

The owner checks the proposed allocation against the description's actual
reply and every release against the corresponding owner result, including
finality. Both the table and the affected descriptions remain private
until all changes agree. On mismatch discard all proposed states and
retain the originals. Neither a tuple nor equality of two values proves
authority or freshness. The owner must use the current table and the
matching descriptions throughout the operation. Only the resulting table
and confirmed owner states survive. Discard the proposal and receipts.

## TK-VFS-DESCRIPTOR-OWNERS-001

The caller supplies the proposed fresh description number to the file
or directory owner only for an open. For other operations resolve the
slot to the exact pair of description and serial. Missing slots cannot
produce a live reference. Bind the release outcome to the original
slot and pair, even when replacing a target with a different alias.

An open or duplicate returns the pair actually acquired. A successful
nonfinal close reports false and a final close reports true. Any other
close result invalidates the report. An acquisition without a release
cannot confirm a replacement of an occupied slot. A failure at any
step must leave all original owners available to the process.
The [source modules](../kernel/vfs/) use only ordinary values. Live
access checks, serialized publication and lifetime enforcement belong
to the process service.

The initial x86-64 profile has sixteen slots. Its Linux adapter owns
argument widths, command and flag decoding, error numbers and the existing
standard streams. Other targets can use the same semantic operations
after decoding their own arguments. A hosted table starts empty so a
caller can construct the desired inherited state explicitly. This does
not establish a live handoff, the native limit query, physical erasure,
a storage bound or simultaneous access by multiple processes.

See the [table](../../spec/systems-profile.md#topal-systems-static-process-fd-table-001--owned-descriptor-and-description-state),
[duplication](../../spec/systems-profile.md#topal-systems-static-process-fd-duplication-001--alias-allocation-and-replacement),
[flags](../../spec/systems-profile.md#topal-systems-static-process-fd-flags-001--slot-flags-and-description-status)
and [release](../../spec/systems-profile.md#topal-systems-static-process-fd-close-001--release-exec-filtering-and-reclamation)
rules.

## TK-VFS-DESCRIPTION-STATUS-001

TK-DEC-349 binds the [decoded status](x86_64-immutable-open-flags.md)
to an open description. Store the nonnegative status word once, next to
that description's next serial. The table treats this word as opaque.
The adapter supplies it from the admitted request and controls its
encoding. It conveys no rights. A slot lookup first establishes the
live description. `F_GETFL` observes its status. `F_GETFD` and `F_SETFD`
observe or change only that slot's close-on-exec bit.

For an [immutable pathname](source-boot-open.md), a write request has
no status eligible for publication. It must still check capacity and
walk the name before the access decision. Return a check-only proposal
with the fresh identity for lookup when space exists. It has no new
slot or description. It cannot accept an acquisition receipt. An
absent status cannot silently select status zero.

An eligible open proposes the selected slot, description, initial serial
and status together. Publication still needs the exact owner reply.
Duplication changes the next serial and preserves status. Replacement
selects the source description's status. Close and successful exec
drop the status only with the last alias. A failed operation preserves
the entire previous table. A proposal from a table with a different
status must fail confirmation even if the slot and reference numbers
match. The lifetime here is one serialized process. A fork needs a
shared owner across process tables.

## TK-VFS-DESCRIPTOR-HANDOFF-001

TK-DEC-358 applies the [process table rule](../../spec/systems-profile.md#topal-systems-static-process-fd-table-001--owned-descriptor-and-description-state)
at the [transfer from the prelude](reusable-static-file-descriptions.md#construction-and-executable-backing).
The serialized process owner holds the source descriptions, the fresh
table and all candidate states privately until the entire handoff agrees.

* Require a fresh table at the configured capacity. Reject a retired
  table, active slots or a previously used table whose last slot was
  closed. A second handoff cannot reset the next description number.
* Take one initial status and one owner receipt for each inherited
  description, in order. Use the ordinary lowest-slot proposal and
  [owner confirmation](#tk-vfs-descriptor-001) for each. Only an
  assigned slot can advance the preparation. Reject empty, mismatched
  and oversized lists. A failed step discards the entire prefix and
  retains the original table. Supply references for owner adoption
  only from a successfully installed table.
* The reopened file already has a position. Require the exact live
  predecessor reference, one initial serial, a matching immutable
  object, size, mode, kind and link count, and a positive proposed
  description. Keep the existing backing, position, transfer quantum
  and offset limit. Change only the description identity when the
  committed reference matches. A refused offer or failed table
  construction leaves the original owner in place. Never reopen the
  member to perform this transfer.

The outer owner must consume predecessor authority on success and
discard all uncommitted values on failure. Equality of supplied values
cannot prove ownership, backing identity or single use. Native handoff,
archive validation, register preservation and erasure remain mandatory.

## TK-X64-DESCRIPTOR-HANDOFF-001

The [x86-64 initializer](../../src/topal-compiler/src/systems_file_descriptions.rs)
uses sixteen slots. In order, serial input has status 0, console output
and error each have status 1, and the reopened immutable member has
status 32768. The four slots have independent descriptions and clear
close-on-exec flags. Initial serials are one. Slot three selects the
fourth description and its file object is inode five. The next open
can use slot four. Require three separate standard owner replies and
the file owner's offer. These numbers alone grant no stream or file
rights. Other targets can supply their own status words and capacity.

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
   position or plan returns `StaleDirectoryPlan`. Preserve the current
   description on either refusal. For an unchanged plan, advance only on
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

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

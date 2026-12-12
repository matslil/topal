# Reading a directory in parts

TK-DEC-329 applies the [read-only namespace rule](reusable-readonly-namespace.md#resolution-and-operations)
to an immutable directory, including a [firmware listing](device-tree-files.md#tk-firmware-directory-001).
The [open description](topal-kernel-architecture.md#tk-kernel-object-001--kernel-objects-and-linux-handles)
owns its cursor. Duplicate descriptors share that cursor. Independent opens
start separately. The service must hold the same snapshot and serialize
position changes through planning and publication.

## TK-VFS-DIRECTORY-001

The VFS first checks access and selects the visible entries in order,
including dot entries where required. The target adapter supplies the exact
positive byte width of each complete encoded record, including padding.
Use an internal index between records, initially zero. The adapter maps that
index to the filesystem's opaque continuation cookie. A byte count, a tree
offset or a caller-provided integer cannot establish an authorized cursor.

`plan-directory` takes the widths, current index, requested byte count and
private staging capacity. Use exact arithmetic. Given a valid index `i` and
`n` widths, choose the largest `j` in `[i, n]` for which the sum of widths in
`[i, j)` fits both capacities. Stop at the first record that does not fit.
The table specifies the result in priority order.

| Condition | Result |
| --- | --- |
| Any nonpositive width, negative capacity or index outside `[0, n]` | `InvalidDirectoryInput` |
| Index at the end | `DirectoryEnd` |
| The first record exceeds the request | `ShortRequest` |
| The first record fits the request but exceeds staging space | `ShortStaging` |
| At least one record fits | `RecordSpan (i, j, byte-count)` |

For widths 24, 40 and 24, a request for 48 with ample staging returns
only the first record. The third cannot replace the second. A request
for 64 covers the first two exactly. A later request at index 2 starts
with the third record.

`directory-step` models the outcome given a complete transfer or rejection.
Return the plan and the next index. Only a complete transfer of a nonempty
span yields `Advanced` with `j`. A refusal, EOF or rejection yields
`Retained` with `i`. The model accepts no handles and writes no state.
The live owner must establish the
actual transfer result and retain its lifetime and access checks.

This covers the [complete-transfer contract](../step-4-reusable-readonly-namespace.md).
Linux can return a prefix if copying a later record fails. See
[`LK-X64-DIRENT-EOF-001`](../knowledge/x86_64/file-transfer-research.json).
Partial copies, native layout, error selection, mutation, seeking and
concurrent use of the same description need separate evidence. Each
architecture must qualify its adapter with its own records and limits.

## TK-VFS-DIRECTORY-RESUME-001

TK-DEC-333 resolves a continuation cookie within a retained immutable
listing. The [Linux binding](firmware-directory-objects.md) checks that
the cookies in its rows are distinct. The [target encoder](x86_64-directory-records.md)
preserves each cookie in its record. The VFS can therefore locate a
position without decoding target bytes.

`directory-resume` takes the ordered cookies for that listing and a
cookie to locate. For exactly one match, return `Some` of the index
immediately after the matching row. A match on the last row gives the
end index. For a missing or ambiguous match, return `None` and leave
the existing position alone. Inspect the entire sequence, including
any suffix beyond the current page. Equality is the only operation on
the cookie. Starting a new traversal at index zero is a separate action.

For example, after the first three records with cookies 93, 47 and 301,
resuming from 301 selects index 3 even when those records occupy 72 bytes.
An earlier cookie can select an earlier position in the same listing.
The [firmware index](firmware-snapshot-identities.md) uses consecutive
numbers. That choice is local to its producer.

Call this pure lookup only after resolving the open description, checking
access and retaining the right listing. A match cannot establish which
listing supplied a number or whether an application received it. The owner
still serializes position changes. A successful lookup alone never commits
a transfer or implements a Linux seek operation.

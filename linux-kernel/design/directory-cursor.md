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

## TK-VFS-DIRECTORY-PREDICATES-001

TK-DEC-336 separates two pure decisions from the listing, descriptor and
delivery services. Use the same functions in the ordinary directory code
and in the compiler's [numeric check](../../spec/systems-profile.md#topal-systems-numeric-runtime-001--owned-temporary-numeric-runtime).

- `directory-fits? (used, width, requested, staging)` requires nonnegative
  progress and a positive width. The exact sum of progress and width must
  fit both limits. At a limit of 2⁶⁴ − 1, adding one byte to that much
  progress fails. The planner still distinguishes a short first request
  from insufficient staging and stops at the first gap.
- `directory-complete? (size, count)` requires a positive size and exactly
  that count. Only the owner can supply a [confirmed count](directory-description.md#tk-vfs-directory-transfer-001).
  A missing confirmation stays absent. A match alone cannot authorize a
  transfer or advance a stale position.

The x86-64 check converts unsigned 64-bit counts in source order. Another
target such as AArch64 can reuse both functions after establishing its
own conversion, calling convention and resource bounds. Keep the two
compiler outputs separate. Each describes one decision in isolation.
Neither establishes a callable kernel library, allocation lifetime,
record encoding, destination access or execution.

## TK-VFS-DIRECTORY-WINDOW-001

TK-DEC-337 computes the [complete prefix](#tk-vfs-directory-001) with one
[ordered fold](../../spec/containers.md#topal-collection-fold-001--left-ordered-list-fold)
over every width in the retained listing. `directory-window` returns
`(next, bytes, valid, eof, short-request)`. The planner uses these fields
in the following order.

| Condition | Result |
| --- | --- |
| Invalid input | `(start, 0, false, false, false)` |
| End of a valid listing | `(start, 0, true, true, false)` |
| First remaining entry exceeds the request | `(start, 0, true, false, true)` |
| First remaining entry fits only the request | `(start, 0, true, false, false)` |
| At least one complete entry | `(exclusive-end, byte-count, true, false, false)` |

After visiting `i` widths, the scan knows how many it has seen, the
exclusive end and byte count of the accepted prefix, whether selection
is still open, whether all inputs so far are valid and whether the
first remaining entry exceeded the request. Before reaching `start` it
only validates widths. On refusal it freezes the accepted prefix. A later
invalid width invalidates the entire result, even at EOF. The owner still
decides whether to [commit the position](directory-description.md#tk-vfs-directory-transfer-001).

The [x86-64 compilation check](../../spec/systems-profile.md#topal-systems-numeric-arrays-001--bounded-immutable-integer-sequences)
accepts a complete listing of up to 64 unsigned 16-bit widths by value.
The count selects the meaningful prefix of the input array. A larger
listing cannot be silently truncated or treated as EOF. This limit belongs
to the checked adapter. The ordinary source keeps exact arithmetic and
accepts longer listings. Another target such as AArch64 can use the same
source with its own transport, conversion and resource evidence.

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

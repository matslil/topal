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

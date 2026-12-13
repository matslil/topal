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
obligations. Seeking, mutable files, pipes and namespace publication
remain separate.

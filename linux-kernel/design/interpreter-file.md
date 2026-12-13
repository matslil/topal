# Holding the interpreter through the first read

The [lookup result](interpreter-lookup.md#tk-x64-elf-search-001) tells
the caller which file it may use. A matching execution decision alone
cannot supply the bytes. The process owner must keep the original
namespace, credentials and backing fixed until acquisition completes.
The [Linux contract](../knowledge/x86_64/abi-and-entry.md#lk-x64-elf-003--reading-the-interpreter-header)
requires a separate file lifetime. The following decisions use the
[existing object boundary](topal-kernel-architecture.md#tk-kernel-object-001--kernel-objects-and-linux-handles).
Numbers in hosted comparisons stand for identities assigned by the
owner. They confer no access rights.

## TK-VFS-RETAINED-FILE-001

TK-DEC-407 adds an internal reference to a second immutable file.
Carry the originating object, its description, the original name,
the selected object, length and mode, and a fresh description for
the selection. Check the original live reference and the exact
metadata of the selected file. The owner supplies contents from that
same snapshot. Size alone cannot establish that association.

* Require two distinct positive description identities. The allocator
  must prevent reuse across outstanding operations. A different live
  alias of the original description can establish the same origin.
* Require ordinary files. Reject generated snapshots even if their
  reported size happens to be the requested size. If both choices name
  one object, their complete metadata and bytes must agree.
* Apply the [immutable file rules](immutable-file-description.md#tk-vfs-immutable-read-001)
  to the second backing. Missing evidence yields no reference. Keep
  the new reference private. The original owner keeps its aliases
  and position. This operation creates no application descriptor.
* Use [bounded windows](immutable-file-description.md#tk-vfs-immutable-window-001)
  only while held. Echo the full selection so an answer from a
  different acquisition cannot finish this request. Release the sole
  private reference on failure or after the last consumer finishes.
  The released state carries no file, key or bytes.

The serialized owner must keep only the latest state. The model
cannot establish live writer exclusion, allocator freshness, access
policy or the absence of concurrent namespace changes. A real loader
also has to apply the process policy for a file that cannot be read
by the application. No application read permission follows from this
internal operation.

## TK-X64-ELF-HEADER-001

TK-DEC-408 adds a request for the interpreter header. Generate the
selection only after an affirmative execution decision. Compare all
seven fields on acquisition. The x86-64 binding supplies tag 4, the
selected object and its own description, offset zero and count 64.
The VFS knows neither the tag's meaning nor the ABI width. A different
process ABI can give its reader another width.

Check the selection and exact request again on reply. Missing, stale,
overlong, inconsistent and non-byte observations leave this stage
unresolved. Preserve a matching read failure in the Linux error range.
Report `-5` for a confirmed short read. A complete observation supplies
the header for later checks. It does not establish that the file is
a suitable interpreter. Keep the second file alive for those checks
and release it on every exit. The caller retains the main file
independently throughout.

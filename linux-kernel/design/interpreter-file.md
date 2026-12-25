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

## TK-VFS-RANGE-RETAINED-001

TK-DEC-574 extends the [second reference](#tk-vfs-retained-file-001)
to a [mounted main file](exec-input.md#tk-vfs-range-main-001) and a
separately [pinned member](immutable-file-description.md#tk-vfs-search-member-001).
Finish the main file's name read before acquisition. Check its live
reference, object and description against the interpreter selection.
The search origin contains those two identities and the spelling from
the program table. The program's own submitted name stays with the
main file.

Require the execution owner's seven-field selection and a matching
confirmation from the storage owner. Check the final mount query,
all nine storage fields, regular kind, VFS object, size and mode against
the pin. The new description must be positive and distinct. Require
the same complete view for two names of one VFS object. Two observations
of one storage version (device, medium, partition, inode and generation)
must also agree on size, mode and link count.

Acquire a separate [range description](immutable-file-description.md#tk-vfs-range-read-001)
with its own offset and capacity bounds. Neither file acquires an
application slot. Release each independently. The owner pins both
views, permissions and contents, serializes replies and prevents
identifier reuse. Matching numbers alone cannot establish those facts.

## TK-VFS-RANGE-RETAINED-WINDOW-001

TK-DEC-575 applies the [private window rules](exec-input.md#tk-vfs-range-main-window-001)
to the [second description](#tk-vfs-range-retained-001). Match the
ticket against the selected object and its own description. Keep the
seven-field key with every active reply, including a confirmed empty
read. Never use the original program as a substitute byte source.
The storage request uses the selected description and pinned view.
Only a complete sequence of matching provider confirmations can
supply nonempty bytes.

Finishing or cancelling the window retains the file for the next
consumer. Release discards both the file and any pending read. Keep
the program and interpreter lifetimes independent. The ABI owner
chooses the phase and width, checks both key and ticket, and translates
short transfers and read failures according to the current phase.

## TK-VFS-PROGRAM-RANGES-001

TK-DEC-584 keeps the private descriptions for one program in a
single VFS state. Accept an idle [main file](exec-input.md#tk-vfs-range-main-001)
alone for a direct program. For a pair acquire the [second file](#tk-vfs-range-retained-001)
against that same idle main file. A failed acquisition returns no
state. The caller still owns the original reference in that case.
Never downgrade a failed pair to a direct load.

Expose both selection keys from the current state. Admit only one
[positional ticket](#tk-vfs-range-retained-window-001) at a time.
The object and description together select the reader, even when
both names refer to the same inode. A missing ticket requests no
storage. A second submission before retirement cancels the old
window and admits neither request. Preserve both references.

Forward the original provider request, piece reports and confirmations
through the active reader. Only that reader can supply the ticket and
bytes. Stopping a window discards its partial or completed answer.
Release cancels any outstanding read and returns both close outcomes.
The owner serializes calls, keeps only the current state, checks the
keys with the format owner and retires any outstanding provider work
before reusing storage. The [segment policy](elf-placement.md#tk-linux-elf-segments-001)
checks sequence, completeness and zero tails separately.

TK-DEC-585 distinguishes an interpreter metadata reply from a
generic file reply. Return the retained selection with its own
ticket and data. A main read cannot supply either field for the
interpreter. Check file identities after close against the two
actual outcomes. Never reuse a pre-close selection for this check.

## TK-VFS-PROGRAM-ATTACH-001

TK-DEC-601 lets a [single reader](#tk-vfs-program-ranges-001)
retain its interpreter after the [name read](elf-files.md#tk-x64-elf-inspection-001).
Use the current completed window and the exact answer accepted by
the format owner. Match all five ticket fields and the entire
nonempty byte list. A missing, partial, retired or crossed answer
cannot transfer the reference. Never replace a second description.

On agreement, retire that window and use its own main reference for
the [second acquisition](#tk-vfs-range-retained-001). Keep the
original spelling and both private keys. Return the pair idle, with
no outstanding request or bytes. On refusal supply no pair. The
owner still holds the original state for cleanup and must retire
storage before release. Never fall back to a direct load on refusal.

Only the format owner interprets the phase and the name bytes.
It must check the spelling, resolution, permission and [retained
key](elf-files.md#tk-x64-elf-paired-inspection-001) before issuing
another read. This VFS step cannot establish those facts from a
matching receipt.

## TK-VFS-PROGRAM-PROVIDER-001

TK-DEC-607 keeps the [checked mount selection](immutable-file-description.md#tk-vfs-search-member-001)
with each private reference. The submitted spelling can differ from
the final path, including the remaining link allowance. Keep both
through [each window](#tk-vfs-program-ranges-001), retirement and
[attachment](#tk-vfs-program-attach-001).

Before acquiring storage, identify the requested description among
idle readers. Return its original search identities and spelling,
final delegation, VFS object, description and complete storage view
together. Require a live reference to the same description and view
and a regular file. Issue no binding during a pending or completed
window on either file. An absent reader, a directory, a closed
reference or a different description supplies no binding. Two
descriptions of one file retain their own paths.

The storage owner must match the binding to the completed search,
its own grant and the current namespace request. The binding
identifies an acquisition. It cannot itself authorize a read or
establish that the media or permissions remain unchanged.

## TK-VFS-PROGRAM-VIEWS-001

TK-DEC-611 reports the storage views of all [private readers](#tk-vfs-program-ranges-001)
at one idle boundary. The owner needs this comparison even when no
file read is due, for example before accepting a zero-filled tail.
Use the main file first, then the interpreter if attached. For each
held reference require a live serial, an exact description and the
same complete view as its regular-file pin. Check the pinned object,
size and mode against the corresponding approval. Report the object,
description and nine view fields. Keep two rows when the descriptions
refer to the same file.

An unavailable reader or a pending or completed window on either
description withholds the entire list. Do not stop a read to produce
this observation. Retire a completed answer only after its consumer
has accepted it. Release ends the right to use these views. The owner
must obtain them from the current state and separately establish the
current approvals and [program identities](elf-files.md#tk-x64-elf-files-001).
The list confers no authority to open, read or map a file.

## TK-VFS-PROGRAM-OBSERVATION-001

TK-DEC-617 binds the private reader keys and [ordered file views](#tk-vfs-program-views-001)
used for a [storage check](elf-loads.md#tk-x64-elf-backed-inputs-001)
to a single observation of the same reader state. Obtain all views
first. Return the main key and any retained key with those views.
For a direct file report only the main key and one view. For aliases
keep both descriptions and both original spellings.

If either view is unavailable, withhold both keys and every view.
In particular a pending read or an answer awaiting retirement cannot
supply even the idle peer's key through this operation. Preserve the
separate key query for window consumers, which can still identify a
busy reader. Neither query retires an answer. The owner must use a
fresh observation on each transition and still verify permission,
the accepted tables and the current storage versions independently.

## TK-VFS-PROGRAM-IMAGE-READ-001

TK-DEC-641 admits a [file piece](elf-placement.md#tk-linux-elf-image-dispatch-001)
to the [private readers](#tk-vfs-program-ranges-001) only after
checking the complete ordered list of object, description and size
triples from their current [idle views](#tk-vfs-program-views-001).
Require the exact list supplied with the ticket. A changed peer
invalidates even a read addressed to the unchanged main file.

Require a positive tag, a matching object and description, a
nonnegative offset and a positive count. The entire interval must
fit the selected file. Check its end with exact addition. A piece
cannot use the short reads that an ordinary positional reader
allows at EOF. Retain the reader's existing transfer limit, capacity
and provider checks. A failed submission admits no work and stops
any current window while preserving the private references.

The loader still owns the choice and order of pieces. This comparison
does not authenticate a ticket or establish current storage identity.
The owner must keep the original pins and permissions current and
check each storage response before confirming the bytes.

## TK-VFS-IMAGE-WINDOW-001

TK-DEC-667 retains one [image read](#tk-vfs-program-image-read-001)
from dispatch until its last provider confirmation. Keep the ordered
versions, original five-field ticket and [private readers](#tk-vfs-program-ranges-001)
together. Require an initial provider request. A failed submission
cancels any outstanding window and preserves both references for
retirement. A zero fill never starts this operation.

Show the initial provider request only before the first piece.
Keep the original ticket and report the remaining range separately.
Withhold all bytes, including any confirmed prefix. Use the existing
piece report and independent provider confirmation for each advance.
A remaining range continues the same ticket. When no bytes remain,
require a completed answer with that exact ticket, the full byte count
and the same versions on the stopped readers. Only then return the
assembled bytes with their ticket. Neither failure nor completion
offers another provider request.

An extra advance after completion invalidates the answer. A failed
window cannot recover on another piece. Stopping in any state returns
the idle references without a pending read or retained answer. The
owner must keep only the latest state, retire provider work and check
the idle views against storage again before [staging](elf-placement.md#tk-linux-elf-image-write-001).
This operation cannot extend storage grants or establish live ownership.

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

## TK-X64-ELF-INTERPRETER-TABLE-001

TK-DEC-409 applies the [next checks](../knowledge/x86_64/abi-and-entry.md#lk-x64-elf-004--checking-the-interpreter-program-table)
only to a complete first read. Preserve a header read error even if a
later report also fails. Once the header is available, require the main
file's intervening checks to report completion against the same object
and description. Zero permits the next decision. Preserve a negative
Linux error. A missing, unrelated or invalid result cannot advance.

Check the identification bytes and native machine. Decode the fields
at offsets 32, 54 and 56 using the [existing table geometry](elf-interpreter.md#tk-x64-elf-table-001).
Use `-80` when the interpreter fails these checks. A successful result
requests exactly the interpreter table with tag 5 on the held file.
Keep the full unsigned offset. A representable field can still describe
an interval that the owner cannot read.

TK-DEC-410 consumes the [retained file window](#tk-vfs-retained-file-001).
Require an exact selection, tag, object, description, offset and count.
Keep missing evidence distinct from a failed read. A confirmed short
read or a reported read failure gives `-80`. An answer with both data
and an error, a non-byte, an oversized transfer or bytes beyond the
retained extent is inconsistent. Leave the result unresolved.

Return the original header and complete table with the selection.
Do not start a recursive interpreter lookup. Later stages still need
to check the property records, architecture policy, file type and
mapping requirements. No result here can authorize a program launch.
The [next decision](program-records.md) applies the native x86-64
configuration and keeps both tables with the original name.

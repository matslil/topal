# Finding the interpreter of a Linux program

The [reference distribution](../step-3-report.md) needs dynamically
linked programs. The [static launch contract](bounded-static-elf-load-plan.md)
continues to require its pinned file with no interpreter. The new
decision handles the [main file's interpreter metadata](../knowledge/x86_64/abi-and-entry.md#lk-x64-elf-001--selecting-an-elf-interpreter)
independently. It gives no authority to open, map or run either file.

## TK-LINUX-ELF-INTERPRETER-001

TK-DEC-402 separates Linux selection from file representation. After
the process ABI adapter has decoded the program table, select the first
`PT_INTERP` in table order. Use its file offset and file size even if
a later entry has a smaller offset. An invalid first size fails the
format check. Absence of the tag means no interpreter request, including
for a position-independent file. It cannot establish that the main
program can run.

Require the entire name field, including a final NUL, within the
target's pathname limit. Give the resolver the bytes before the first
NUL. Preserve relative spellings, empty prefixes and non-text bytes.
A missing name field and a name with an empty prefix require different
decisions. Lookup must still check the path in the caller's namespace,
obtain its own file reference, check access and validate the interpreter.
Keep [the original execution name](runtime-environments.md#tk-linux-exec-name-001)
for `AT_EXECFN`.

## TK-X64-ELF-TABLE-001

TK-DEC-403 provides the x86-64 part of the [process ABI adapter](topal-kernel-architecture.md#tk-kernel-uapi-001--linux-compatibility-personality).
The inputs are a positive file identity and content generation, and
the main header's unsigned table offset, entry width and count. The
owner must establish the image type, machine and right to read this
version separately. The adapter does not invoke or broaden the static
image admission check.

1. For 56-byte entries and a total of 1 through 65,536 bytes, request
   exactly the table from that version. Reject other encoded geometries
   with `ENOEXEC`. Values outside the declared field widths cannot
   represent a decoded observation.
2. For a complete table, decode the type and the two file fields as
   little-endian integers. Ignore virtual addresses, flags and memory
   sizes for this decision. Apply the portable selection with a 4,096
   byte pathname limit. If present, request only the selected span.
3. Match each reply to the phase, identity, generation, offset and
   requested count. Accept exactly one of a byte list or a negative
   [native error](../knowledge/x86_64/abi-and-entry.md#lk-x64-syscall-001--native-syscall-register-contract).
   Table failures and short tables give `-8`. Preserve a name read
   error and use `-5` for a short name. Invalid length or termination
   gives `-8`. These are ELF handler outcomes.
4. Leave missing, stale, oversized, non-byte or contradictory observations
   unresolved. Never turn one into a direct launch or a Linux error.
   Preserve exact file offsets as data. The reader must check the actual
   file range and report its result without wrapping an offset.

A 32-bit process adapter would decode a different entry layout. A
big-endian one would change integer reconstruction. Both can supply
the same ordered fields and a pathname limit to the selection policy.
A live binding must retain the file across both reads and serialize the
operation. Matching observations are no proof of ownership or freshness.
The existing static layout and its zero `AT_BASE` do not describe a
program started by an interpreter.

## TK-X64-ELF-WINDOW-001

TK-DEC-404 connects the three metadata fields to the
[immutable file owner](immutable-file-description.md#tk-vfs-immutable-window-001).
For this owner the object number and the fresh description identity
identify one retained version. This is valid only while the same
immutable backing remains pinned. A new open requires a new decision.
The caller already selected the main file and established the native
ELF64 format independently.

| Tag | Requested bytes | Result after a complete observation |
| --- | --- | --- |
| 1 | File offsets 32 through 57 | Decode the table offset at 32, entry width at 54 and count at 56. Request the table if its geometry is valid. |
| 2 | The declared table range | Report no interpreter, reject the format or request the selected name. |
| 3 | The selected name range | Reject the format or return the byte spelling to the resolver. |

The header observation must be complete before decoding fields.
A short observation here leaves the format prerequisite unverified.
The table and name stages keep their existing short-read behavior.
A terminal result requests no window. Bind the reply to its exact
request before consuming it. Preserve an unavailable window as missing
evidence. The file adapter supplies a byte list only when it has a
matching live reference. A future reader reporting I/O errors can use
the separate checked error path.

Only `InterpreterPath` supplies a lookup input. Retain the main object
and description with the spelling, even when its first byte was NUL.
Keep the full result alongside that input. `NoInterpreterRequested`
requires different work from a format error or an incomplete read.
The [next decision](interpreter-lookup.md#tk-x64-elf-search-001)
checks the selected name in the process namespace.

This route selects no executable code, base or mapping. It neither
changes the shared position nor makes a user-visible read.

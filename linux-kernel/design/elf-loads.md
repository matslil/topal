# Load intervals before placement

[TK-MAP-ELF-001](linux-to-topal-mapping.md#processes-security-and-isolation)
needs the sizes and relative positions of loads for each file.
The [Linux record](../knowledge/x86_64/abi-and-entry.md#lk-x64-elf-007--load-intervals-before-placement)
distinguishes these values from an actual memory layout. Everything
below is immutable arithmetic. The [bounded static loader](bounded-static-elf-load-plan.md)
and [its qualification rule](../../spec/systems-profile.md#topal-systems-static-elf-plan-001--bounded-static-elf-load-plan)
remain unchanged.

## TK-X64-ELF-LOAD-INPUT-001

TK-DEC-417 uses the [file result](elf-files.md#tk-x64-elf-files-001)
for the main program or its interpreter. The main owner provides
the object, description and size of the still referenced file.
For the interpreter require the same complete private selection
again. A closed reference or different identity supplies no input.
The caller keeps both immutable versions through the transaction.

Check the selected table against its file length, offset and count.
Decode only load records, retaining the zero-based **program table**
index, flags, file offset, virtual start, file size, memory size and
alignment in order. Never use a physical address field. A complete
table with no loads is distinct from an unavailable table.

## TK-X64-ELF-LOAD-SET-001

TK-DEC-576 supplies the [placement owner](elf-placement.md#tk-linux-elf-program-001)
with one consistent observation of the [selected files](elf-files.md#tk-x64-elf-files-001).
Derive file order from the accepted tables. Recheck the main file against
the current opening and the original caller. For an interpreted program
require the [full interpreter key](interpreter-file.md#tk-vfs-range-retained-001)
again. A direct program must have no second reference.

Collect the checked load inputs and derive each object, description
and size from that same input in file order. Withhold the entire set
when a reference or table is missing, unexpected or inconsistent.
Never turn a failed pair into a single file. An observed table with
no load rows still has an identity. The interval policy decides whether
its rows suffice for placement.

Pass the ordered versions to the [startup check](exec-input.md#tk-x64-exec-input-001)
only while the files remain pinned. Use a fresh observation after any
change. The owner must serialize reports and prevent identifier reuse.
These records convey no permission to read storage or publish an image.

TK-DEC-586 checks the [current private readers](interpreter-file.md#tk-vfs-program-ranges-001)
at each segment request, reply and completion. Compare the complete
main key with the [opening rechecked for this caller](exec-input.md#tk-x64-exec-open-001).
Match the original table's object and description. For a pair compare
the entire interpreter selection, including its spelling and mode,
with the one in the accepted tables. Reject an unexpected second
reference for a direct program.

Return the ordered versions only on full agreement. This check can
read the retained identities without decoding the program tables
again. At admission also require the versions derived from the
decoded rows to agree. The owner must use the same opening, tables
and private state throughout. A changed caller or release withholds
the complete version list, even between two pieces of the same file.

## TK-X64-ELF-BACKED-INPUTS-001

TK-DEC-613 admits the [complete load set](#tk-x64-elf-load-set-001)
from a storage provider only when that provider confirms the same
ordered versions. Obtain the reader keys and the provider observations
after retiring the final metadata answer. Give the ordered reader
versions to the provider. For ext4 use the [idle backing check](root-block.md#tk-ext4-program-versions-001)
with the current [VFS views](interpreter-file.md#tk-vfs-program-views-001).

Recheck the approval and both keys against the accepted tables and
derive the versions from the decoded inputs. Require a nonempty
provider result equal to those versions. Otherwise withhold the
order, both inputs and every version. Neither a missing interpreter
nor a changed backing permits a direct load. The reader need not know
the storage format or block sizes. The owner must use fresh evidence
throughout, including the later segment and publication checks.

## TK-LINUX-ELF-INTERVALS-001

TK-DEC-418 applies the same arithmetic to both files. Use exact
integers with a supplied power-of-two page size and page-aligned
exclusive ceiling. For a virtual start `v`, file offset `o`,
file size `f`, memory size `m` and page size `p`, retain

- the file bytes `[o, o + f)` inside the immutable file,
- the initialized interval `[v, v + f)` and zero tail `[v + f, v + m)`,
- the page interval from `floor(v / p) * p` to `ceil((v + m) / p) * p`,
- the original index, flags and alignment.

Check field widths, ordered indices, `f <= m` and the exclusive
limits before publishing any result. Require equal in-page offsets.
Alignments zero and one impose no further restriction. For larger
values require a power of two and congruence at that alignment.
An empty file interval inside the file can describe a zero-only load.

This profile withholds empty memory loads, writable executable
loads, decreasing virtual starts and shared pages. Retain the first
reason and table index. A later valid entry cannot restore a partial
layout. These restrictions are local to the profile. They do not
imply a Linux error. The target must still check final permissions,
overlap and range after placement.

## TK-LINUX-ELF-SPAN-001

TK-DEC-419 summarizes the checked rows without filling gaps. Retain
the first page start, exclusive page end, highest exact memory end,
maximum alignment including the page size, and whether the file's
entry falls inside an executable memory interval. Record the last
translation of the first program-table byte separately from coverage
of the whole table by that load. An absent translation is distinct
from a translation to zero. Keep the two files' answers separate.

TK-DEC-420 checks the observations through the actual metadata
readers and compares the arithmetic with [the pinned BusyBox facts](../knowledge/x86_64/static-busybox-launch.md).
No result admits an executable. Placement, relocation, live access
checks, TLS, RELRO, backing, copy and entry all need further work.

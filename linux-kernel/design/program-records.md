# Keeping the main and interpreter tables together

[TK-MAP-ELF-001](linux-to-topal-mapping.md#processes-security-and-isolation)
needs the main table after [name selection](elf-interpreter.md#tk-x64-elf-window-001).
The loader uses the same table again for stack decisions and later
mapping checks. The [pinned ordering](../knowledge/x86_64/abi-and-entry.md#lk-x64-elf-005--which-program-records-apply)
requires looking beyond the first name entry.

## TK-X64-ELF-MAIN-RECORDS-001

TK-DEC-411 retains the complete byte list accepted by the main table
reader. Match the window to the outstanding request once. Keep the
reader's step with those same bytes. [TK-DEC-416](elf-files.md#tk-x64-elf-files-001)
also keeps their original file offset through both direct and paired
completion, so equal lengths cannot hide a different starting point.
With no requested interpreter
the main records are ready. With a name request keep the table pending
until the matching name window has been checked. Project the next step
to the existing lookup and admission path. A stale report, a read
error or a rejected name cannot publish records. Preserve the reader's
failure for its caller. The file owner must keep the original version
live through the entire operation.

## TK-X64-ELF-MAIN-CHECK-001

TK-DEC-412 supplies the intervening main file result to the
[interpreter table reader](interpreter-file.md#tk-x64-elf-interpreter-table-001).
A completed name choice must agree with the main object, description
and spelling retained by the header owner. Preserve the earlier read
error even if the main records are missing. The native x86-64 callback
requires no external observation for processor-specific records. Do
not manufacture a successful result for missing or pending main records.

Decode the type and flags of each main row in file order. Retain the
last stack declaration, including a zero flag word. Preserve absence
separately. A later interpreter table supplies no stack override.
The x86-64 kernel requires no GNU property payload read. A binding
that uses architecture state or property data would need to process
those records before reporting completion.

## TK-X64-ELF-TABLES-001

TK-DEC-413 separates the two outcomes available to later layout work.
A direct choice carries the original identity, table and stack flags.
An interpreted choice carries the same main records together with
the complete interpreter header, table and their shared selection.
Check the original main name and the current private file key before
combining the observations. Dropping that reference makes a later
combination unavailable. Missing, mismatched and failed inputs never
produce complete tables. The earlier steps retain their own errors.

The [bounded static plan](bounded-static-elf-load-plan.md) and
[its qualification rule](../../spec/systems-profile.md#topal-systems-static-elf-plan-001--bounded-static-elf-load-plan)
remain unchanged. In the new path, report an explicit executable stack
request as unsupported and withhold the tables from the next consumer.
No Linux error is inferred for this Topal limitation. For the native
NX profile a missing declaration and an explicit ordinary stack are
distinguishable. Neither establishes that the program can run. These
values grant no mapping, access or execution authority.

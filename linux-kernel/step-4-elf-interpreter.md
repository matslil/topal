# Selecting an ELF interpreter from file metadata

The [reference distribution](step-3-report.md) includes glibc. Before
the kernel can start a program through its interpreter, it must work
out whether to open one and which pathname to use. This increment
implements that decision over retained file data in Topal. The existing
[static launch](design/bounded-static-elf-load-plan.md) remains unchanged.

## From ordered fields to a name

[TK-DEC-402](design/elf-interpreter.md#tk-linux-elf-interpreter-001)
applies the [Linux 7.2.9 selection and string rules](knowledge/x86_64/abi-and-entry.md#lk-x64-elf-001--selecting-an-elf-interpreter).
The [portable policy](kernel/policy/elf-interpreter.t) keeps the first
matching row. Size checking happens after selection so a later valid
entry can never replace an invalid first entry. The final byte must be
zero even if an earlier zero ended the spelling.

The first directory and file interpreter comparisons agreed. At
`-O0` the [compiler](../src/topal-language/src/compiler_model/analyzer_analyze_collection_application.rs)
rejected folding a list of integer triples into a user-defined union.
The policy now folds into an optional row, then produces the selection.
That uses the [ordered fold](../spec/containers.md#topal-collection-fold-001--left-ordered-list-fold)
without carrying the target limit through the loop. The original
combination remains unsupported by the hosted compiler.

[TK-DEC-403](design/elf-interpreter.md#tk-x64-elf-table-001) supplies
the [x86-64 decoder](kernel/arch/x86_64/linux/elf64-programs.t). The
independent [Python fixtures](tools/device-tree/test_elf_interpreter.py)
use fixed-width records with distinct values in the unused fields.
The decoder extracts 4, 8 and 8 bytes at three different offsets.
A type of 259 must not match 3. A size of 2³² + 2 must fail the
limit. A large offset survives selection without narrowing. Separate
replies for the same interval verify that the phase also matters.

## Reading through the owner

[TK-DEC-404](design/elf-interpreter.md#tk-x64-elf-window-001) connects
the decoder to the [immutable owner](kernel/vfs/immutable-file.t).
A synthetic file uses filler instead of a program identity. Two aliases
share a position of 120. The table below describes the three requests
produced from the retained data.

| Offset | Count | Observation | Next decision |
| ---: | ---: | --- | --- |
| 32 | 26 | Table at 64 with one 56-byte entry | Request exactly one entry |
| 64 | 56 | Name at 120, size four | Request four bytes |
| 120 | 4 | `abc` and a terminator | Supply `abc` with object 8 and description 41 |

An ordinary read through the other alias still returns `ab` from 120.
It respects the two-byte application limit. A missing window withholds
the decision. A complete observation ending at EOF can instead supply
a short table or name, with distinct handler errors. A closed reference
loses its view even while the other alias remains live. The first
window test called a binding `first`. The interpreter recognized
`first ticket` as a [list projection](../src/topal-language/src/source/evaluate_rational_literal.rs).
Using `observed` for the record fixed that test without changing
language behavior.

## Verification and limits

All [seventeen cases](tools/device-tree/README.md#check-the-interpreter-name-in-program-metadata)
passed in both interpreter modes and both hosted compiler profiles.
They include a complete 4,096-byte name field with an earlier zero and
a second case with the final zero removed. The lookup input preserves
an empty prefix but remains absent after a stale reply or a read error.
A request for 1,170 table entries succeeds. Decoding the maximum table
and qualifying its costs remain open.

Ten ordinary file, four snapshot file and four snapshot read controls
passed. Hosted comparisons used 512 MiB. The three compiler checks
that include the [file owner](kernel/vfs/immutable-file.t) passed under
1,455 MiB. They cover the [isolated read count](../src/topal-compiler/src/systems_word_count.rs)
and [position and extent predicates](../src/topal-compiler/src/systems_word_predicate.rs).
Both budgets kept swap disabled.

I self-reviewed file identity, error distinctions and field widths as
high risk. All records and names are synthetic. Binding a name to the
main file is only the input to resolution. The caller must still check
the main file and its rights, resolve the name in the calling namespace,
admit the interpreter and provide mappings and startup state for both.
No live file, guest boot or dynamic program execution was checked here.
The [private diagnostic](step-4-status.md#diagnostic-handoff) remains
paused.

## Resolving the interpreter name

[TK-DEC-405](design/interpreter-lookup.md#tk-vfs-local-search-001)
adds a local [file search](kernel/vfs/namespace.t) over the existing
working directory. The caller supplies a closed set of symbolic names
and directory search results. The [path comparisons](tools/device-tree/test_path_search.py)
start in `/lib`. They distinguish a relative name from a path through
two links.

| Path | Result |
| --- | --- |
| `ld` | Object 6 under the current directory, 31 bytes |
| `/lib64/alias` | Follow `lib64` to `usr/lib` and `alias` to `ld`, yielding object 5, 64 bytes |
| `/lib64/alias/` | The trailing slash requires a directory |
| `missing/../ld` | The missing component stops the walk before the parent step |

An absent inventory, a duplicate key or a link under a delegated
directory invalidates the view. A refused directory search takes
priority over a missing or overlong name. The walk returns a delegated
suffix intact with the remaining budget. The interpreter adapter cannot
complete that handoff yet.

[TK-DEC-406](design/interpreter-lookup.md#tk-x64-elf-search-001)
connects the [three reads](#reading-through-the-owner) to this walk.
The [integrated case](tools/device-tree/test_interpreter_lookup.py)
keeps the original spelling `/lib64/alias` alongside main object 8
and description 41. The selected file has object number 5, length 64
and permission bits 365 in decimal. Only an execution answer for all
six fields can finish the decision. A reported writer conflict returns
`-26`. A stale answer leaves the result unknown.

The [Linux baseline](knowledge/x86_64/abi-and-entry.md#lk-x64-elf-002--opening-the-selected-interpreter)
allows 40 follows. Five links named `a` through `e` return to the same
directory in 1, 3, 7, 15 and 31 follows respectively. The path
`e/c/a/a/ld` reaches object 6. The equally long `e/c/b///ld` needs
41 follows and returns `-40`. An empty interpreter spelling gives
`-13` in the model. The interpretation of the empty case still needs
comparison against Linux.

### Review and limits

All [seven path cases and seven interpreter lookup cases](tools/device-tree/README.md#check-local-paths-and-interpreter-lookup)
passed as directory and file applications in the interpreter and at
both hosted compiler levels. Three [namespace controls](tools/device-tree/test_namespace.py)
covered components, delegation and errors. Eight [reader controls](tools/device-tree/test_elf_interpreter.py)
covered the table, geometry, errors, request binding, evidence, lookup,
alias reads and file windows. All eleven controls passed. Each batch
used the bounded runner at 512 MiB with swap disabled.

The interpreter required individually typed fields for a parameter
containing the namespace. The name `root` selected the session root
in a test, so the fixture uses `at-root` for the working directory.
The compiler rejected an optional decision with nested tuples at
`-O0`. The current request keeps all six fields in one flat tuple and
carries the optional status separately. The first overlong component
fixture supplied twelve bytes for an eleven-byte read. The reader
correctly withheld the result. The fixture now checks its own length.

I self-reviewed component order, directory search, link accounting
and admission as high risk. The owner must retain the same tree,
credentials and access observations throughout. Nothing here enforces
that lifetime across live operations. Link expansion costs for large
inputs, other filesystem owners, mount policy, writer exclusion,
pinning the interpreter, file verification and dynamic loading remain
open. All inputs were synthetic. The [private diagnostic](step-4-status.md#diagnostic-handoff)
remains paused.

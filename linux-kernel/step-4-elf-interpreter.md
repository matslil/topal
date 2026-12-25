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
suffix intact with the remaining budget. The [mounted comparison](#checking-both-files-through-a-mount)
continues that handoff with the original interpreter request.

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

### Looking up a missing interpreter on ext4

The [mounted comparison](tools/device-tree/README.md#check-the-interpreter-name-on-ext4)
starts with a single `PT_INTERP` record at offset 64. Its ten bytes
at offset 120 spell `/tmp/lost` and a terminating zero. Object 101
and description 41 identify the main file. The two metadata replies
carry that identity and distinct read tickets.

The [ext4 directory search](step-4-runtime-environments.md#returning-an-ext4-search-error)
confirms that `lost` is absent under mount 7. The [interpreter resolver](kernel/arch/x86_64/linux/elf64-programs.t)
returns `ENOENT` without requesting execution permission or retaining
a second description. An error for description 42 or for caller 31
and image 7 leaves the outcome unknown even with identical spelling.
The comparison supplies invented metadata and directory bytes. It
does not establish an executable image or launch an interpreter.
Both interpreter modes, hosted x86-64 builds, artifact checks and
results at `-O0` and `-O2` passed in 61 seconds under 512 MiB with
swap disabled.

### Following an interpreter link on ext4

[TK-DEC-605](design/root-block.md#tk-ext4-program-link-001) ties the
[link expansion](kernel/filesystems/ext4.t) to both namespace requests.
In the [relative case](tools/device-tree/README.md#check-the-interpreter-name-on-ext4),
the main file asks for `/tmp/sh//ld`. Inode 13 supplies `gone`.
The original request retains the spelling and initial allowance
of 40. Both owners must agree on `gone//ld` and 39 remaining follows
before the bitmap and directory reads at tickets 18 and 19.
The checked absence of `gone` supplies `ENOENT` only for that second
delegation. The first request cannot consume the error.

An unstable link, a grant for the root or another main description
withholds the replacement. Changing the description, initial allowance
or revised path withholds the next read. The caller initially embedded
an untyped list in a nested tuple. The interpreter reported
`E-UNBOUND-NAME` for `Entry`. The caller now binds the pathname as
a separate byte list. Both interpreter modes and hosted x86-64 builds,
artifact checks and results at `-O0` and `-O2` passed in 112 seconds
under 512 MiB with swap disabled.

### Returning an absolute interpreter link to the process root

[TK-DEC-606](design/root-block.md#tk-ext4-program-restart-001)
continues the same search after the namespace resolves an absolute
link. In the [hosted case](tools/device-tree/README.md#check-the-interpreter-name-on-ext4),
the main file requests `/tmp/sh//busybox`. Inode 13 returns `/tmp`
and the untouched suffix `//busybox`. The process root selects
mount 7 again with 39 expansions left. No relative search is available.

The root owner grants the new delegation. Reusing the link inode
ticket 17, the original request or another main description cannot
start that walk. Tickets 18 through 20 read the bitmap, directory
and inode 11. The mount maps the verified regular file to object
102. A changed request, unstable metadata or the old link version
cannot supply the fields for this mapping.

The permission request keeps main object 101, description 41 and the
original spelling alongside object 102, size 5 and mode `0755`. Only
approval for that request produces the key for description 42. The
five-byte fixture tests selection only. It supplies no interpreter
contents, live access decision or proof of writer exclusion.
The comparison passed both interpreter modes, hosted x86-64 builds,
artifact checks and results at `-O0` and `-O2` in 131 seconds under
512 MiB with swap disabled.

## Holding the selected file

[TK-DEC-407](design/interpreter-file.md#tk-vfs-retained-file-001)
gives the [immutable owner](kernel/vfs/immutable-file.t) a separate
private reference. It checks the original description and live serial,
the selected object's ordinary file metadata and every byte of the
new backing. If two opens refer to one object in the same immutable
view, their metadata and contents must match, even for equal-length
files. The descriptions must still differ.

The [lifetime tests](tools/device-tree/test_retained_file.py) also
exercise a closed reference with a surviving alias. Only the alias can
acquire the second file. Releasing it leaves the original position at
two. The original owner then returns `gh`. The released state has no
selection or bytes. The old handoff variant already used the name
`RetainedFile`. The new owner state is `FileRetention`.

[TK-DEC-408](design/interpreter-file.md#tk-x64-elf-header-001)
uses that reference for the [first read](knowledge/x86_64/abi-and-entry.md#lk-x64-elf-003--reading-the-interpreter-header).
The [integrated example](tools/device-tree/test_interpreter_header.py)
starts with the main file at offset 120. It reads all three metadata
windows, follows both links and checks the execution decision.
It then retains object 5 as description 42. The request names tag 4,
object 5, description 42, offset zero and count 64.

| Observation | Result |
| --- | --- |
| 64 bytes on the agreed reference | The exact 64 bytes and all seven selection fields survive |
| 66 bytes available | Only the first 64 enter the result |
| 63 bytes or confirmed EOF | Read failure `-5` |
| Negative I/O error with a matching request and no data | The original error |
| Missing, stale, contradictory or overlong answer | No decision |

The first sample contains 64 consecutive byte values starting at 65.
The check compares each one. An ordinary two-byte read through
description 41 still returns `/l` from 120. The test releases the
private file after its last observation. In the actual loader this
reference has to remain live for later validation and use.

### Comparing the file and header owners

All [five lifetime and seven first-read comparisons](tools/device-tree/README.md#check-the-retained-interpreter-file)
passed in both interpreter modes and both hosted compiler profiles.
Four [ordinary file tests](tools/device-tree/test_immutable_file.py)
checked open, positions, lifetime and transfer quantum. Five
[metadata tests](tools/device-tree/test_elf_interpreter.py) covered
the reader, windows, lifetime, truncation and lookup. Three
[lookup tests](tools/device-tree/test_interpreter_lookup.py) checked
the original reader, access decisions and terminal steps. All twelve
controls passed. Hosted comparisons used 512 MiB with swap disabled.

The three compiler tests that include the changed file owner also
passed at 1,455 MiB with swap disabled. They check the isolated
[read count](../src/topal-compiler/src/systems_word_count.rs) and
[position and extent predicates](../src/topal-compiler/src/systems_word_predicate.rs).
They provide no native execution evidence for the new file lifetime.

I self-reviewed identity, read outcomes and release as high risk.
The comparison uses synthetic contents throughout. It assumes
serialized ownership, fresh identifiers and a consistent view of
the files. Live writer exclusion, credentials, process policy, format
and architecture validation, mapping and startup remain open.
The [private diagnostic](step-4-status.md#diagnostic-handoff) remains
paused.

## Retaining a mounted interpreter

[TK-DEC-574](design/interpreter-file.md#tk-vfs-range-retained-001)
adds a second private reference in the [file owner](kernel/vfs/immutable-file.t).
The [synthetic comparison](tools/device-tree/test_range_retention.py)
starts with main object 101 on description 41. The interpreter request
names `/tmp/link`. Its final mount query names `ld` and the pin identifies
object 102 on inode 14. The owner confirms the selection on description
42. The first file keeps its own name, reference and view.

The [four acquisition comparisons](tools/device-tree/README.md#check-a-mounted-interpreter-reference)
passed both interpreter modes and hosted x86-64 at `-O0` and `-O2`
under 512 MiB with swap disabled. A closed main or pending main read
could not supply a reference. Changing any selection or storage field
in the confirmation prevented acquisition. Even two agreeing reports
failed when they disagreed with the live original or the selected
member. A second name for the same object succeeded with identical
storage and failed with a different generation. A different VFS number
could not change the metadata for the same storage version.

I reviewed identity reuse and inconsistent snapshots as high risk.
These cases supply the policy and storage decisions. They establish
neither live writer exclusion nor actual file permissions.

## Reading the mounted interpreter

[TK-DEC-575](design/interpreter-file.md#tk-vfs-range-retained-window-001)
shares interval admission, positional calls, provider confirmation
and complete byte delivery with the [main file](step-4-runtime-environments.md#reading-a-private-mounted-window).
The interpreter reply additionally carries the full selection.

The [second reader](tools/device-tree/test_range_retained_window.py)
requests 56 bytes at offset 115 in a 120-byte file. It asks for five
bytes from description 42. The first two bytes stay private until the
last three arrive with a matching report. The reply returns all five
with the original 56-byte ticket. A new request after retirement of
that window can start at zero on the same description.

All [three reader cases](tools/device-tree/README.md#check-mounted-interpreter-reads)
and four main window controls passed in both interpreter modes and
hosted x86-64 at `-O0` and `-O2` under 512 MiB with swap disabled.
I checked partial publication, cross-file replies and late delivery
after release as high risk. The cases use synthetic owner reports.
Storage scheduling and actual delivery remain open.

## Choosing the private reader

[TK-DEC-584](design/interpreter-file.md#tk-vfs-program-ranges-001)
moves file selection into the [VFS](kernel/vfs/immutable-file.t).
The [comparisons](tools/device-tree/test_program_ranges.py) use
descriptions 41 and 42. A direct load cannot read 42. In a pair,
crossing the two objects and descriptions leaves no request. When
both names refer to object 101 and the same storage, a reply for
41 cannot supply bytes for 42.

After a complete five-byte main read, the second reader accepts
two bytes and then three. The first two stay private. A new ticket
before retirement cancels the old window, even across files. The
late reply supplies no bytes. Both close outcomes remain observable
on cancellation.

All [three cases](tools/device-tree/README.md#check-private-reader-selection)
passed both interpreter modes and hosted x86-64 at `-O0` and `-O2`
under 512 MiB with swap disabled. The interpreter rejected an initial
tuple result containing two unions. A named result now carries both
close outcomes. The fixture also uses explicit names for the two key
records after `one` was interpreted as an operation. I reviewed
aliasing and cancellation as high risk. The cases use synthetic
confirmations and cannot establish storage quiescence or live pins.

## Attaching to the completed name read

[TK-DEC-601](design/interpreter-file.md#tk-vfs-program-attach-001)
transfers the [current main reference](kernel/vfs/immutable-file.t)
to a pair. The [reader comparison](tools/device-tree/README.md#check-private-reader-selection)
confirms five bytes for `/lib` including the terminator. Only that
answer and the exact second grant produce two idle descriptions.
An earlier four-byte prefix, EOF, a changed count or terminator,
a retired window and a different member cannot complete attachment.
Repeating the five-byte read on a pair cannot replace its interpreter.

The original single reader remains available for cleanup on refusal.
Both references can be released together after success. This VFS
decision checks the answered window and leaves interpretation of
the name and approval to the format and namespace owners.
The attachment, selection, alias and delivery cases passed in 47
seconds under 512 MiB with swap disabled. Both interpreter modes,
hosted x86-64 builds, artifact checks and results at `-O0` and `-O2`
agreed.

## Keeping the mount selection with a private reader

[TK-DEC-607](design/interpreter-file.md#tk-vfs-program-provider-001)
keeps the pin from acquisition with the private slot in
[immutable-file](kernel/vfs/immutable-file.t). Previously the grant
was checked at acquisition but the reader dropped the final path.
Storage can now ask the idle pair which lookup established a given
description. The query comes from the reader itself.

The [provider comparison](tools/device-tree/README.md#check-private-reader-selection)
gives two descriptions of object 101 the same storage view. The
returned fields still distinguish both paths.

| Description | Original identity and spelling | Mount, final suffix and remaining allowance |
| --- | --- | --- |
| 41 | Caller 31, generation 7, `/tmp/sh` | 7, `ld`, 39 |
| 42 | Object 101, description 41, `/tmp/link` | 8, `target`, 38 |

Both bindings disappear while either reader is busy. Even a complete
byte reply must be retired before the selection is available again.
Stopping the read restores both bindings. A released main file or
unknown description supplies none. Attaching from the accepted name
window also keeps the second pin.

The interpreter rejected two parameter forms containing a union
inside a single tuple classifier. The owner now names the pin as
a separate field in the private state and retention parameters.
This keeps the existing language and tool behavior.
All five reader cases passed in 71 seconds. The four main acquisition
and four interpreter retention cases passed in 22 seconds per group.
Each passed both interpreter modes, hosted x86-64 builds, artifact
checks and results at `-O0` and `-O2` under 512 MiB with swap disabled.
Live pin lifetime and permission enforcement remain open.

## Observing all idle file views

[TK-DEC-611](design/interpreter-file.md#tk-vfs-program-views-001)
adds one observation of all [private readers](kernel/vfs/immutable-file.t).
The program's file versions identify the object, description and size.
Storage also needs to compare the volume, inode, generation, permissions
and link count. The VFS takes that view from each regular file's pin,
after checking the live reference to its description. A missing or
busy reader withholds the entire result. Observing the views cannot
retire a read or grant access.

The [provider comparison](tools/device-tree/README.md#check-private-reader-selection)
checks one direct file, two different files and two descriptions of
one file. Object 101 on description 41 always comes first. The peer
uses description 42 even when both refer to the same object. Pending
main and peer windows and a completed peer answer all withhold the
views. Stopping the respective windows restores the original order.
A released main file supplies no views.

The provider case passed directory and file evaluation and hosted
x86-64 builds, artifact checks and results at `-O0` and `-O2` in
nine seconds under 512 MiB with swap disabled. This checks the
observations on synthetic state. The live owner must prevent use
of saved views after a release.

## Returning private keys and views together

[TK-DEC-617](design/interpreter-file.md#tk-vfs-program-observation-001)
lets the [VFS](kernel/vfs/immutable-file.t) report the keys and views
of one set of idle readers in a single call. The [comparison](tools/device-tree/README.md#check-private-reader-selection)
checks the complete main key, including the original path, the
retained key and the view list for each state.

| Reader state | Main description | Interpreter description | Views in order |
| --- | --- | --- | --- |
| Direct | 41 | None | Object 101 |
| Two files | 41 | 42 | Objects 101 and 102 |
| Released main, either read pending or peer answer outstanding | None | None | Empty |
| Peer answer retired on an alias | 41 | 42 | Object 101 twice |

During the pending peer read the ordinary consumer still observes
both keys and the same outstanding request. After a successful
five-byte read it can still obtain `hello` before retirement. The
observation never retires a window or approves either file.

The interpreter treated the original fixture name `one` as a
callable. Distinct sample names fixed the field selections. Both
the new case and the provider control passed directory and file
interpretation, hosted x86-64 builds, artifact checks and results at
`-O0` and `-O2` in 15 seconds with 512 MiB, swap disabled and 60
seconds per invocation. High-risk self-review covered busy readers,
the separate consumer query, aliases and the release boundary.

## Checking the interpreter table

[TK-DEC-409 and 410](design/interpreter-file.md#tk-x64-elf-interpreter-table-001)
connect the header to the [x86-64 reader](kernel/arch/x86_64/linux/elf64-programs.t).
The [Linux 7.2.9 checks](knowledge/x86_64/abi-and-entry.md#lk-x64-elf-004--checking-the-interpreter-program-table)
use the same table size rules for both files. The error and continuation
depend on which file the owner is reading.

| Observation | Result |
| --- | --- |
| Short interpreter header and later main file error | Preserve the first read error, `-5` |
| Bad format and an intervening main file error | Preserve that main file error |
| Bad format after main file success | `-80` |
| Short or failed interpreter table read | `-80` |
| Complete table on a different description | No decision |

The [hosted examples](tools/device-tree/test_interpreter_table.py)
use fixed metadata with no image type, code or loadable segments.
The machine and width cases each set an extra high byte while keeping
the expected low byte. The largest request covers 1,170 entries at an
unsigned offset of 2⁶⁴ − 1. The file owner cannot serve that interval.
The example checks the full request and absence of data. It does not
read a maximum table.

The successful comparison reads 112 bytes starting at 72, skipping
eight bytes after the header and leaving four at the end. It checks
the original header, both complete rows and the seven selection fields.
A row of type 3 in the interpreter table produces no further pathname
request. The caller must still keep the file while processing records.

### Comparing the two table roles

All [twelve interpreter table cases](tools/device-tree/README.md#check-the-interpreter-table)
passed in both interpreter modes and both hosted compiler profiles.
All seven [header cases](tools/device-tree/test_interpreter_header.py)
passed after sharing their file preparation. The [main file controls](tools/device-tree/test_elf_interpreter.py)
covered table selection, geometry, multiple entries, errors and
truncation. All five passed. Each batch used 512 MiB with swap disabled.

I self-reviewed identity checks, file extents and error order as high
risk. The main file completion is an input to the comparison. Producing
that result from live process state, processing architecture and
property records, validating mappings and running a dynamic program
remain open. The [private diagnostic](step-4-status.md#diagnostic-handoff)
stays paused.

## Retaining both program tables

[TK-DEC-411](design/program-records.md#tk-x64-elf-main-records-001)
keeps the complete main table alongside the result of the original
window check. This lets name selection stop at its first matching
entry while the stack decision still sees every entry.

The first directory comparison passed the direct and named cases.
The interpreter then reported a stack overflow before returning the
answer for `test_windows`. Neither compiler profile ran for that case.
Source review showed that a matched window rebuilt a reply with the
same five fields and entered the general reply path again. The
[reader](kernel/arch/x86_64/linux/elf64-programs.t) now takes the
matched window directly to the shared length and byte checks. The
one remaining comparison covers the phase, object, description,
offset and count before it passes any bytes. The general interface
still checks the entire reply, including error alternatives.

The same three comparisons passed under the original limits. A
separate case changes each of the five fields on the table and on
the name request. All ten mismatches withhold a result. This supports
the shorter call path for these cases. A general interpreter stack
bound remains unverified.

[TK-DEC-412](design/program-records.md#tk-x64-elf-main-check-001)
derives the native main result from the confirmed name and owner.
The [configuration review](knowledge/x86_64/abi-and-entry.md#lk-x64-elf-005--which-program-records-apply)
found no property payload read for native x86-64. The main table's
last stack declaration applies even after the name entry. A zero
flag word stays distinct from a missing declaration. An explicit
executable stack request remains unsupported.

[TK-DEC-413](design/program-records.md#tk-x64-elf-tables-001)
collects the two tables for later layout work. The [namespace case](tools/device-tree/test_program_records.py)
starts from a 112-byte main table on description 41. The lookup
follows `lib64` and `loader` to object 9. A separate affirmative
execution decision and the supplied backing produce description 42.
The result keeps the original spelling, both selection identities,
the complete main table, 64 interpreter header bytes and 56
interpreter table bytes. The interpreter's stack entry cannot
replace the main file's default. Releasing the private reference
before combining records prevents publication.

### Checking the combined records

All [fifteen record comparisons](tools/device-tree/README.md#check-the-main-and-interpreter-records-together)
passed. The regression checks covered ten [main file cases](tools/device-tree/test_elf_interpreter.py),
all seven [first reads](tools/device-tree/test_interpreter_header.py)
and four [interpreter table cases](tools/device-tree/test_interpreter_table.py)
for complete, short, failed and mismatched reads. All 36 passed with
both interpreter entry points and the hosted compiler at `-O0` and
`-O2` under a 512 MiB limit with swap disabled.

I treated the identity checks and stack decisions as high risk and
reviewed the changed call path against the original request fields.
The tests supply synthetic files and access decisions. They leave main
file selection, live credentials and reference lifetimes, executable
type checks, mapping and dynamic guest startup open. The
[private diagnostic](step-4-status.md#diagnostic-handoff) stays paused.

## Checking the main prefix and file types

[TK-DEC-414](design/elf-files.md#tk-x64-elf-prefix-001) takes a positional
read on the main file. The [fixture](tools/device-tree/test_elf_files.py)
has 257 bytes, two aliases, a position of three and an application
quantum of two. The prefix contains exactly the first 256 bytes. The
next ordinary read through the other alias still starts at three.
An unavailable view, a reported error and a successful empty read
remain distinct. Each of the five request fields is checked for both
data and error replies.

[TK-DEC-415](design/elf-files.md#tk-x64-elf-format-001) connects that
observation to the policy check and native table request. An explicit
refusal of `-8` ends the decision. A format decline leaves the other
handlers open. With 57 bytes the low count byte is enough to identify
one entry. The case then reaches the actual short table read. The
same input with only 56 observed bytes yields a zero count and no
request. The earlier fields-only entry point still requires a fully
checked header and keeps its exact 26-byte contract.

[TK-DEC-416](design/elf-files.md#tk-x64-elf-files-001) retains the
original file offset through the main table and name decisions.
Two identical rows at offsets 256 and 312 exercise that distinction
beyond the end of the prefix. Only the requested one matches. In a
second case eight bytes overlap the prefix. Changing just the eighth
withholds the result. A different length with matching overlap also
fails.

For an interpreted choice, the [private reader](design/interpreter-file.md)
and [paired record check](design/program-records.md) preserve two
different entries, the original name and both tables. An unsupported
interpreter type still gets the earlier table request. Its later
failure is distinct from a missing report or unsupported mapping
hooks. An unsupported class leaves the Topal profile unqualified.
These decisions do not reproduce the Linux process transition.

### Tool limitations and review

The [initial formulations](design/topal-gap-analysis.md#hosted-elf-file-decisions)
exposed two compiler rejections at `-O0` after the interpreter checks
and one interpreter rejection before compilation. The corrected
source compares two present requests, preserves the three observed
fields in a flat product and binds named union fields individually.
No language or compiler contract changed.

All [18 file cases](tools/device-tree/README.md#check-the-main-prefix-and-file-types),
[15 record cases](tools/device-tree/README.md#check-the-main-and-interpreter-records-together)
and [12 interpreter table cases](tools/device-tree/test_interpreter_table.py)
passed in both interpreter modes and at hosted `-O0` and `-O2`.
The bounded runs used 512 MiB with swap disabled. Four file cases
passed again after strengthening the controls. In particular, a
policy reply for a prefix of the same length with one changed byte
was withheld. Each inconsistent table was complete before the
comparison that rejected it.

I treated identity, refusal order and profile separation as high
risk and reviewed the source and observations myself. The tests
supply the policy replies, mapping support and file identities.
The fixtures have no loadable segments. Live acquisition, access
control, memory layout, deployment of either file and guest startup
remain open. The [private diagnostic](step-4-status.md#diagnostic-handoff)
stays paused.

## Checking the five metadata requests against the readers

[TK-DEC-679](design/elf-files.md#tk-x64-elf-inspection-read-001)
keeps each [pending request](kernel/arch/x86_64/linux/elf64-programs.t)
with the current ordered file identities. A subsequent table or
name can require more storage before the format decision is complete.

| Pending read | Object and description | Offset | Requested bytes |
|---|---|---|---|
| Main prefix | 8 and 41 | 0 | 256 |
| Main table | 8 and 41 | 64 | 56 |
| Interpreter name | 8 and 41 | 120 | 4 |
| Interpreter header | 9 and 42 | 0 | 64 |
| Interpreter table | 9 and 42 | 64 | 56 |

The [fixed comparison](tools/device-tree/README.md#check-reader-identity-before-decoding)
kept the full prefix request for a 124-byte file. It returned
neither a ticket nor identities at a policy pause, on completion
or after a caller, description, file set or spelling change.
The metadata requests, initial map checks and same-object control
passed both interpreter modes, hosted x86-64 builds, manifest
checks and exact results at `-O0` and `-O2` under 512 MiB.

## Checking reader identities before the first metadata read

The [ELF reader](kernel/arch/x86_64/linux/elf64-programs.t) needs
the file map to fetch an external extent's bytes. At that point
the tables cannot yet supply the versions required for
[private map preparation](design/root-block.md#tk-ext4-program-map-001).
[TK-DEC-678](design/elf-files.md#tk-x64-elf-inspection-versions-001)
uses the original inspection and a fresh approval matched against
the idle keys. It shares the identity comparisons with the
[completed reader check](design/elf-loads.md#tk-x64-elf-load-set-001).

At the pending prefix, object 8 had description 41 and size 124.
At the interpreter header, object 9 added description 42 and
size 120. Changing the caller, description or interpreter name
withheld the result. Two descriptions of object 8 both retained
size 404. After a header reply the preparation check supplied
nothing. Only completed tables could supply the later records.

The [five comparisons](tools/device-tree/README.md#check-reader-identity-before-decoding)
passed both interpreter modes and the hosted x86-64 builds,
manifests and exact answers at `-O0` and `-O2` under 512 MiB.
These cases use synthetic data and supplied approval observations.

## Keeping the main inspection together

[TK-DEC-599](design/elf-files.md#tk-x64-elf-inspection-001) keeps
the prefix decision, main table and optional name in the [x86-64
reader](kernel/arch/x86_64/linux/elf64-programs.t). It takes the
inspection identity and returns the first ticket. Only a policy
decision for those exact bytes can advance to the table. The stored
format and records determine each later request. The direct result
uses the original format decision. A name awaiting resolution never
produces a direct result.

The [six cases](tools/device-tree/README.md#check-the-main-inspection)
include a policy refusal of `-8`, a format decline and a table read
failure translated to `-8`. A name read failure preserves `-13`.
Missing, contradictory and late responses cannot issue another
request. Synthetic inputs have no loadable segments.

| Repeated bytes | Independent change | Expected observation |
| --- | --- | --- |
| Table inside prefix | Last table byte | No name request |
| Name inside prefix | Byte after first NUL | No lookup |
| Name starting two bytes before table | First shared byte | No lookup |
| Name inside table at a large offset | First name byte | No lookup |

The last comparison uses a numeric table offset of 2^63 + 44
and a two-byte slice. No file or allocation uses that offset.
These checks do not establish live file stability or authorize
inspection.

The first fixture used a positional argument for a keyword-only
expected value. After correction the directory interpreter passed,
but the file interpreter needed an explicit policy module selection.
The caller now checks a fixed name through that module. All six
cases passed both interpreter modes, hosted x86-64 builds, artifact
checks and results at `-O0` and `-O2` under 512 MiB with swap disabled.

## Continuing inspection with the interpreter

[TK-DEC-600](design/elf-files.md#tk-x64-elf-paired-inspection-001)
retains the original format and records across both interpreter
reads. The [four cases](tools/device-tree/README.md#check-the-paired-inspection)
give `/ld` and `/xx` separate approvals to the same file. Each
can start its own inspection. An approval for the other spelling
cannot supply the first ticket. Neither can a pending or refused
permission, a reused description or a different retained key.

The [reader](kernel/arch/x86_64/linux/elf64-programs.t) checks
the selection on both replies. The header starts at zero and the
ordinary table starts at 64. A second example puts the table at
60, overlapping the header by four bytes. Changing only the last
shared byte withholds both records. A short header gives `-5`.
A short table gives `-80`. A changed selection or a simultaneous
error and byte list supplies no decision.

With the current key, the final file check distinguishes missing
support evidence from the reported absence of mapping support.
Releasing or reopening the second description withdraws the pair.
The [live reader check](#rechecking-both-readers) remains necessary
for placement. The fixtures contain no load segments.

Both interpreter modes, hosted x86-64 builds, artifact checks and
results at `-O0` and `-O2` passed in 38 seconds under 512 MiB with
swap disabled.

## Checking two descriptions of one object

The [alias check](design/elf-files.md#tk-x64-elf-alias-001) keeps
the raw name field with the main records. When both descriptions
select the same object, all three original reads constrain the
interpreter header and table. Distinct objects have no shared spans.

The [first comparison](tools/device-tree/README.md#check-the-paired-inspection)
uses descriptions 41 and 42 of object 8. The 64-byte main prefix,
56-byte table at 320 and four-byte name at 400 fit a 404-byte file.
Both descriptions appear in order. A size of 403 prevents even the
header request. Changing just the entry field prevents a table
request. Changing only the last table byte prevents pairing. A short
header and a failed table read still give `-5` and `-80` respectively.

The second case uses a 58-byte prefix. Only the name read observes
positions 58 through 63 before the second header. Both header
observations agree on `/x` up to the first NUL. Changing a later byte
prevents the table request. Matching bytes allow the request but
cannot turn the short main prefix into a complete header. Neither
fixture contains load segments.

The first directory comparison stopped at a nested tuple binding
in the reader. A separate projection now extracts the table.
The six paired checks passed in 64 seconds, the six main checks in
47 seconds and the three mounted checks in 143 seconds. The two
same-object cases passed again after sharing the file result in
the caller. Each comparison covered both interpreter modes, hosted
x86-64 builds, artifact checks and results at `-O0` and `-O2`
under 512 MiB with swap disabled.
Both [ext4 callers](step-4-root-block.md#reading-elf-metadata-from-an-ext4-member)
also passed with the revised main inspection in 354 seconds under
the same conditions.

## Checking both files through a mount

The [combined caller](tools/device-tree/test_mounted_interpreter.py)
starts at program admission. A mounted link takes `/tmp/sh` to `app`.
The original spelling survives argument copying. After inspection
approval the [ELF reader](kernel/arch/x86_64/linux/elf64-programs.t)
and [file owner](kernel/vfs/immutable-file.t) exchange five windows.

| Phase | Object and description | Offset | Requested | Received |
| --- | --- | --- | --- | --- |
| 6, program prefix | 101 and 41 | 0 | 256 | 130 |
| 2, program table | 101 and 41 | 64 | 56 | 56 |
| 3, interpreter name | 101 and 41 | 120 | 10 | 10 |
| 4, interpreter header | 102 and 42 | 0 | 64 | 64 |
| 5, interpreter table | 102 and 42 | 64 | 56 | 56 |

The name read starts a new [search](design/interpreter-lookup.md#tk-vfs-file-search-001)
for `/tmp/link` with 40 follows. A link to `ld` leaves 39.
An unresolved delegation yields no permission request. A denial
returns `-13` and cannot acquire a second file. With approval, the
[two file records](design/elf-files.md#tk-x64-elf-files-001) preserve
the interpreter spelling and both complete tables. The interpreter
entry field exceeds 32 bits. A fresh pairing after release fails.

[TK-DEC-585](design/interpreter-file.md#tk-vfs-program-ranges-001)
now keeps the main file with the interpreter from acquisition through
both reads. The interpreter consumer sees a selection but no ticket
or bytes during a main read. The caller checks both close results and
uses the keys from those results for the failed pairing.

The [comparison](tools/device-tree/README.md#check-both-mounted-file-tables)
passed both interpreter modes and hosted x86-64 at `-O0` and `-O2`
under 512 MiB with swap disabled. I checked the separate grants,
read order and lifetimes as high risk. The nine modules consume
synthetic reports. Neither sample contains code or load segments.
This stops at metadata. Live file access, mappings and execution
remain open.

The [main inspection](#keeping-the-main-inspection-together) now
requests the first three windows. It waits for approval after the
prefix. The [VFS attachment](#attaching-to-the-completed-name-read)
uses the name reply accepted by that inspection. Substituting the
earlier table reply fails even with a valid second grant. On success
the first description stays open, with no pending read. The
[interpreter inspection](#continuing-inspection-with-the-interpreter)
then requests the last two windows.

The same sequence supplies [read-only placement](#placing-both-mounted-files)
and [segment observations](#checking-both-mounted-segments). All three
cases passed together in 139 seconds in both interpreter modes and on
hosted x86-64 at `-O0` and `-O2` under 512 MiB with swap disabled.

## Checking load intervals

[TK-DEC-417](design/elf-loads.md#tk-x64-elf-load-input-001) takes
the current object, description and size from the [main file owner](kernel/vfs/immutable-file.t).
A closed reference supplies no record, even when a duplicate remains
live. The [program reader](kernel/arch/x86_64/linux/elf64-programs.t)
checks the private interpreter selection separately. In a four-record
fixture only indices one and three describe loads. A distinct physical
field has no effect on their offsets or virtual starts. A table with
no loads still carries its file identity.

[TK-DEC-418](design/elf-loads.md#tk-linux-elf-intervals-001) checks
the declared fields with exact integers. A zero-byte file interval
at the end of the file can describe one full page of memory. Starting
one byte later fails. An end of 2⁶⁴ fails the corresponding file
or memory check. Adjacent bytes sharing a page fail the local page
rule. Any failure discards the partial layout and retains the original
index. These are [profile decisions](knowledge/x86_64/abi-and-entry.md#lk-x64-elf-007--load-intervals-before-placement).

[TK-DEC-419](design/elf-loads.md#tk-linux-elf-span-001) summarizes
each accepted sequence. A gap between intervals has no
entry coverage. With the table at offset 64 and five entries, 344
bytes from offset zero suffice. When a later load covers just the
first 343 bytes, the translation moves to that load and the complete
flag becomes false. A load ending at offset 64 leaves both answers
unchanged. A 16 KiB page example distinguishes a translation to
zero from an absent translation.

TK-DEC-420 connects the [interval policy](kernel/policy/elf-loads.t)
to the file readers. Two non-executable synthetic tables yield
distinct page starts of 0 and 8192, with table addresses 64 and
8256. Release prevents a new observation using the closed reference.
A separate arithmetic case uses only the [recorded BusyBox intervals](knowledge/x86_64/static-busybox-launch.md)
and [auxiliary values](kernel/arch/x86_64/policy/exec-auxiliary.t).
File keys and row numbers are invented. The result spans 503 pages
from `0x400000` to `0x5f7000` with an exact memory end of `0x5f61c8`.
It covers the entry and translates the complete table to `0x400040`.
Reducing the ceiling by one page withholds the span.

### Verification before placement

All [17 load cases](tools/device-tree/README.md#check-file-and-memory-intervals),
six [file controls](tools/device-tree/test_elf_files.py) and all five
[retained-file cases](tools/device-tree/test_retained_file.py) passed
both interpreter modes and hosted `-O0` and `-O2` under a 512 MiB limit.
The [initial rejections](design/topal-gap-analysis.md#hosted-load-calculations)
stopped at the first failing stage. Existing Topal supports the
revised decisions. Three compiler unit tests using the complete
file owner passed under the approved 1,455 MiB budget. Both budgets
kept swap disabled.

I reviewed file identity, bounds, rejection order and permission
checks as high risk. The calculations assume the caller retains
the original immutable versions. No span grants access or establishes
that a mapping exists. Live file acquisition, final placement,
relocation, storage, permissions, TLS, RELRO and startup remain open.
The [private diagnostic](step-4-status.md#diagnostic-handoff) stays
paused. The current kernel boot remains unverified.

## Checking the complete set of files

[TK-DEC-576](design/elf-loads.md#tk-x64-elf-load-set-001) makes the
[reader](kernel/arch/x86_64/linux/elf64-programs.t) produce the file
order, both load inputs and the ordered file versions together. In
the [paired case](tools/device-tree/test_elf_loads.py), the main table
selects object 8 on description 41 with length 179. The interpreter
has object 5, description 42 and length 120. Closing either file,
changing the interpreter spelling or substituting a description
withholds the whole observation. A direct table with no load rows
keeps its version. An unexpected interpreter invalidates that set.

The [two cases and two reader controls](tools/device-tree/README.md#check-the-complete-set-of-files)
passed both interpreter modes and hosted x86-64 at `-O0` and `-O2`
under 512 MiB with swap disabled. I checked stale observations and
partial results as high risk. The owner still supplies current
references and keeps each immutable file pinned.

### Rechecking both readers

[TK-DEC-586](design/elf-loads.md#tk-x64-elf-load-set-001) rechecks
the current opening and the [private reader keys](#choosing-the-private-reader)
against the original tables. The [format reader](kernel/arch/x86_64/linux/elf64-programs.t)
decodes the load rows at admission. It can then check both identities
without reading the table bytes again. A main mode change, different
interpreter spelling or extra reference on a direct load fails the
check even if the remaining object and description numbers match.

The [two new cases and two controls](tools/device-tree/README.md#check-the-complete-set-of-files)
passed both interpreter modes and hosted x86-64 at `-O0` and `-O2`
under 512 MiB with swap disabled. I reviewed stale keys and cross-file
substitution as high risk. The owner still supplies the original
tables and serializes the operation.

### Confirming storage before returning load inputs

[TK-DEC-613](design/elf-loads.md#tk-x64-elf-backed-inputs-001) requires
the same ordered versions from the storage provider and from the
decoded load inputs. This matters when the next piece contains
only zeros and will issue no read. The [paired case](tools/device-tree/README.md#check-the-complete-set-of-files)
keeps both rows with the complete report. An empty list, a missing
second file, reversed order or an interpreter one byte shorter
withholds the order, both inputs and all versions. A changed
interpreter key fails even with the original storage report.

The paired case and both reader controls passed in both interpreter
modes and hosted x86-64 at `-O0` and `-O2` under 512 MiB with swap
disabled. I reviewed stale reports and partial results as high risk.
Only the [ext4 owner](step-4-root-block.md#checking-idle-storage-against-both-file-versions)
can compare the pinned views with its grants. The format reader
depends on the caller obtaining that report afresh.

## Checking proposed positions

[TK-DEC-421](design/elf-placement.md#tk-linux-elf-placement-001) keeps
file offsets fixed while moving the declared memory intervals. In
the [worked example](tools/device-tree/test_elf_placement.py) the
first page moves from 4096 to 12288. The second load starts at
20481. Its file still starts at 4097. Moving the first page to
8192 would preserve page alignment but break the second load's
8192-byte alignment. The policy rejects that proposal. A separate
16 KiB case moves down one page and keeps the table incomplete.

TK-DEC-422 checks final page coverage against supplied occupied
ranges. In the first example the last byte of a zero tail lies at
24576. Occupying just the page starting there prevents placement.
The gap from 16384 to 20480 stays available. A malformed occupied
interval withholds the result even if the remaining ranges fit.

[TK-DEC-423](design/elf-placement.md#tk-linux-elf-program-001) uses
the [selected file order](kernel/arch/x86_64/linux/elf64-programs.t)
and live description observations. The interpreter can fit exactly
in that gap. Its final pages must avoid every main page and the
original occupied ranges. Reversing the key order, repeating a
description or supplying only the main file for a paired selection
withholds the layout. The [data-only readers](tools/device-tree/test_elf_loads.py)
produce single and paired cases with no covered entry. Closing the
main reference or releasing the interpreter prevents a new layout.

TK-DEC-424 checks six values from the same layout. In one synthetic
case the main entry is 20481 and the first table byte is at 12352.
The initial entry is 28674 and the interpreter displacement is
20480. The interpreter has no table translation and the main table
has three entries. A different case moves the interpreter below its
declared page and retains the signed displacement. No native word
conversion follows from this arithmetic.

The direct [recorded BusyBox example](knowledge/x86_64/static-busybox-launch.md)
has the same main and initial entry. The separate [auxiliary policy](kernel/arch/x86_64/policy/exec-auxiliary.t)
agrees on the page size, main entry, table address and count, and
zero interpreter base. The tests use numbers from the existing
record and synthetic file identities. They never open BusyBox.

### Placing both mounted files

The [mounted placement case](tools/device-tree/README.md#check-mounted-file-placement)
continues the [five reads](#checking-both-files-through-a-mount)
with one read-only load in each file. The main table now occupies
112 bytes and the name starts at offset 176. The caller rechecks
the current opening and the interpreter reference before passing
the [complete inputs](#checking-the-complete-set-of-files) to the
[placement policy](kernel/policy/elf-loads.t).

| File | Version | Declared data bytes | Zero tail | Table position |
| --- | --- | --- | --- | --- |
| Main | 101, 41, 186 | 186 | 114 | 4160 |
| Interpreter | 102, 42, 120 | 120 | 0 | 8256 |

Both proposed page intervals fit. Neither has a covered executable
entry, so startup stays unavailable. The [combined admission check](#checking-the-source-before-staging)
also fits a stack from 12288 through 16383 beside these files.
The copied request selects object 101 on description 41. The
reservation succeeds but no load session starts. A changed caller
or a dropped reference invalidates the inputs. Both hosted comparisons passed
in the two interpreter modes and at `-O0` and `-O2` under 512 MiB
with swap disabled. I checked the identity change, offsets and
coverage as high risk. No address was accessed.

### Reviewing the layout decisions

All [17 placement cases](tools/device-tree/README.md#check-elf-placement-and-startup-values)
and all [17 interval cases](tools/device-tree/README.md#check-file-and-memory-intervals)
passed through the directory and file interpreter entry points and
the hosted compiler at `-O0` and `-O2`. Both batches used a 512 MiB
limit with swap disabled.

I reviewed the identity, alignment, bounds, overlap and file-role
decisions as high risk. The [placement policy](design/elf-placement.md)
assumes one immutable transaction and an accurate occupied range
list. It leaves live rights, temporary reservations, address selection,
allocation, mapping, relocation, TLS, RELRO and startup open.
The [bounded static requirements](../spec/systems-profile.md#topal-systems-static-elf-plan-001--bounded-static-elf-load-plan)
remain unchanged. The [private diagnostic](step-4-status.md#diagnostic-handoff)
stays paused. This evidence does not establish a current boot.

## Checking segment contents

[TK-DEC-577 and TK-DEC-578](design/elf-placement.md#tk-linux-elf-segments-001)
add a [portable plan](kernel/policy/elf-loads.t) for the bytes declared
by placed segments. Each request identifies one description and one
original table row. The [paired case](tools/device-tree/test_elf_segments.py)
uses a three-byte limit and five tickets. The second main row has
index two and no file data.

| Ticket | Description | Row | Position within row | Source | Observed |
| --- | --- | --- | --- | --- | --- |
| 7 | 41 | 0 | 0 | File offset 3 | `abc` |
| 8 | 41 | 0 | 3 | File offset 6 | `de` |
| 9 | 41 | 0 | 5 | Zero tail | Three zeros |
| 10 | 41 | 2 | 0 | Zero-only segment | Two zeros |
| 11 | 42 | 0 | 0 | File offset 1 | `z` |

Each accepted piece consumes a positive byte count and a ticket.
The remaining declared length decreases by that count. At a row
boundary the next row starts at displacement zero. Completion
requires the last row to be exhausted and both versions to match.
The plan stores the remaining rows without expanding their lengths
into byte lists. A 16 KiB page example with a file offset above
2³² requests just four bytes. A separate nine-byte zero-only
interval uses three requests and no file reads.

The [six original cases](tools/device-tree/README.md#check-segment-content-receipts)
passed both interpreter modes and hosted x86-64 at `-O0` and `-O2`
under 512 MiB with swap disabled. I checked stale identities, ticket
exhaustion, overlap, malformed bytes and false completion as high
risk. These are numeric layouts and synthetic byte observations.
The owner must still verify actual contents, padding and permissions.
No live storage or memory was accessed by this policy.

### Splitting work at page boundaries

[TK-DEC-588](design/elf-placement.md#tk-linux-elf-page-piece-001)
keeps the [placed start](kernel/policy/elf-loads.t) with each row.
In the [16 KiB comparison](tools/device-tree/test_elf_segments.py),
the first two bytes land at offset 16382 on the proposed page
starting at 49152. The next three begin at offset zero on page
65536. The file offsets are 16382 and 16384. One five-byte reply
cannot cover both tickets. A one-ticket budget cannot finish.

The 4 KiB case moves a segment down one page. Two file bytes
and two zeros finish the first page. Three zeros start the next.
The last two tickets have destinations and no storage requests.
The paired case checks both files, a gap between segments and
the absence of a destination after completion. These are numeric
positions only.

All [nine cases](tools/device-tree/README.md#check-segment-content-receipts)
passed both interpreter modes and hosted x86-64 at `-O0` and `-O2`
under 512 MiB with swap disabled. I reviewed displacement, source
and page boundaries and ticket exhaustion as high risk.

### Returning the initial file spans

[TK-DEC-627](design/elf-placement.md#tk-linux-elf-file-spans-001)
lets the [placement policy](kernel/policy/elf-loads.t) report each
file's version, page width, piece limit and stored spans from the
same plan that supplies the reads. The [paired case](tools/device-tree/README.md#check-segment-content-receipts)
returns offsets and lengths (3, 5) and (120, 0) on description 41
and (1, 1) on description 42. A direct load can revisit offset 3
on two different rows. Both entries must survive.

The first three bytes advance the main row. After its file and
zero pieces, the second row has displacement zero again. Neither
state can supply a fresh estimate. The check compares all remaining
rows with the retained placement. It also withheld both entries
after retirement of the main file's rows, completion, invalid
initialization and a change of version or order.

The [16 KiB case](#splitting-work-at-page-boundaries) retains one
five-byte span even though delivery takes two reads. The large
interval returns eight stored bytes at an offset above 2³². A
zero-only file keeps a zero length at EOF. Storage can [count
repeated block visits](step-4-root-block.md#counting-block-visits-across-pieces)
using these inputs without reconstructing the file lengths.

Both interpreters accepted the initial list of grouped spans.
The hosted compiler rejected its nested list classifier, then a
record with a nested identity triple. The final record uses two
optional fields with flat identity components. Direct callers bind
the record before selecting its main field because the compiler
rejected inline selection on a qualified call. Six comparisons
passed both interpreter modes, hosted x86-64 builds, manifests and
results at `-O0` and `-O2` in 17 seconds under 512 MiB without swap
and 60 seconds per invocation. This observation allocates no storage.

### Sizing storage from the admitted page builder

[TK-DEC-629](design/elf-placement.md#tk-linux-elf-file-spans-001)
lets the [page builder](kernel/policy/elf-loads.t) supply the
[ext4 grant calculation](step-4-root-block.md#sizing-grants-for-all-stored-spans)
with the spans of its own plan. A direct load at file offset 4
returns length 122, page width 128 and transfer limit 64. Its
first request still asks for bytes 4 through 67. A paired load
keeps the zero-length row at offset 4,097 and the interpreter's
two stored bytes. Losing either owner, changing the caller or
successor, changing the file set or supplying one ticket too few
withholds both entries. No confirmed page state can size a fresh grant.

The [span, construction, ownership and handoff cases](tools/device-tree/README.md#check-private-page-construction)
passed both interpreter modes, hosted x86-64 builds, manifests and
exact results at `-O0` and `-O2` in 20 seconds under 512 MiB without
swap and 60 seconds per invocation. They use synthetic lists only.

The [source comparison](tools/device-tree/README.md#compare-the-seven-window-inputs-and-expected-answer)
found the same 32,727-byte caller and expected output as the
[earlier seven reads](step-4-root-block.md#using-the-same-plan-to-size-and-read).
With the changed policy the combined input SHA-256 is
`0b259917718e7d5d507119b4e72cc5b9da9420b423dd47f2ff9eccb364aa77a0`.
The earlier executable checks apply to the earlier input.

### Counting pages and piece tickets

[TK-DEC-595](design/elf-placement.md#tk-linux-elf-page-demand-001)
computes the resources needed by the [private page builder](#building-private-pages)
without walking every page. For example, 122 file bytes starting
four bytes into a 128-byte page leave two bytes on that page.
With a limit of 64, two tickets cover the file bytes. A seven-byte
zero tail needs two more tickets, one for those two bytes and one
for the remaining five. The construction touches just two pages.

The [comparisons](tools/device-tree/README.md#check-page-and-ticket-counts)
walk 40 small examples independently. A limit of 37 requires four
tickets per complete 128-byte page. A limit of 257 still cannot
cross a page. A separate 16 KiB example describes 2^34 pages with
one row. Its first nine bytes precede the segment. Eight stored
bytes then leave 2^48 minus 17 zero bytes. At four bytes per ticket
the calculation returns two reads and 2^46 minus four zero pieces.
The comparison expands neither the pages nor the tickets.

The three arithmetic cases passed both interpreter paths and hosted x86-64 at
`-O0` and `-O2` under 512 MiB with swap disabled. I checked the
two independent rounding boundaries, file order, stale reports
and arithmetic for very large spans. The 16 KiB case checks only
the portable calculation. No actual storage was allocated for the
described segments.

[TK-DEC-596](design/elf-placement.md#tk-linux-elf-page-demand-001)
requires the whole ticket grant up front. The 129-byte example
can begin at ticket 21 with exclusive stop 25. An exclusive stop
of 24 supplies neither a session nor a first request. The
[paired example](step-4-runtime-environments.md#from-private-reads-to-an-entry-proposal)
also needs four tickets. A limit of 231 instead of 256 splits
the first read and makes the same grant insufficient. A surplus
grant leaves the first 232-byte request unchanged.

The two grant cases check the initial state directly and the
absence of a first read after refusal. Both passed along with
the three arithmetic cases, the [seven page cases](tools/device-tree/README.md#check-private-page-construction)
and the [four reader cases](tools/device-tree/README.md#check-entry-from-private-reads).
The [logical segment controls](tools/device-tree/README.md#check-segment-content-receipts)
still allow inspection of the first piece of a large interval and
reject an incomplete plan when the tickets run out. These checks
used both interpreter paths and both hosted profiles under the
same resource limits. They do not measure live page availability.

### Checking the ticket sum at full word width

[TK-DEC-637](design/elf-placement.md#tk-linux-elf-ticket-range-001)
uses one calculation for the public predicate, private page
admission and the image owner's remaining capacity. For a first
ticket of `2^64 - 5`, two file pieces and two zero fills fit exactly
before the exclusive stop `2^64 - 1`. The [paired case](tools/device-tree/test_elf_demand.py)
requested the first 232 bytes. Moving the first ticket forward by
one left no session, request or destination.

The [hosted comparison](tools/device-tree/README.md#check-page-and-ticket-counts)
checked 17 combinations by subtracting from the stop independently.
With the first ticket and both counts each equal to `2^64 - 1`,
the sum exceeds any unsigned 64-bit stop. Ordinary Topal accepts
the exact larger stop and rejects one less. All six demand cases,
the four [private image cases](tools/device-tree/README.md#check-every-private-image-page)
and the [paired publication case](tools/device-tree/README.md#check-entry-from-private-reads)
passed both interpreter modes, hosted x86-64 builds, manifests and
exact results at `-O0` and `-O2` under 512 MiB without swap and 60
seconds per invocation.

The [seven-window comparison](tools/device-tree/README.md#compare-the-seven-window-inputs-and-expected-answer)
still has a 32,727-byte caller and the same expected output. The
input SHA-256 including the changed module is
`c2c38a9179040e94e8d30f89c8128be68f4d45cebc8ce2f79c7b97a08f812398`.
This check covered only source and expected output.

The [compiler test](../src/topal-compiler/src/systems_word_predicate.rs)
selected `page-tickets-fit?` from the complete module. The two
additions require up to 65 and 66 bits. The compiler bounded their
temporary storage at 640 bytes. Four word conversions use another
96 bytes and the header uses 32, for a total of 768 bytes. The
test checked the argument order, Boolean result conversion and
LLVM verification under 1,455 MiB without swap. This isolated
x86-64 result leaves stack bounds, execution and publication open.

### Building private pages

[TK-DEC-589](design/elf-placement.md#tk-linux-elf-private-page-001)
checks each [private page](kernel/policy/elf-loads.t) before returning
a startup proposal. The [small page comparison](tools/device-tree/test_elf_pages.py)
places 122 text bytes at offset four of a 128-byte page. The first
64 bytes leave a zero prefix of four bytes and 60 trailing zeros.
The next 58 text bytes leave two zeros. A separate ticket confirms
those two and the final ticket confirms five more on the next page.
Only the first two tickets request file data.

The first page keeps ticket 21 in its key through ticket 23.
The next page needs a fresh zeroed list and ticket 24. Substituting
another key, changing an earlier byte, modifying the current interval
or leaving a nonzero byte in the padding invalidates the construction.
The caller supplies expected pages independently of the offers.
An expired successor withholds both the offer and the result.

The interpreter rejected an earlier nested parameter. The helper now
unpacks the transfer directly. Two combined comparisons stopped after
the `-O0` result with status 241. The cause is unknown. The compiler
also rejected equality on a complete load state. The final caller
checks the actual rejection values in separate identity and contents
cases. All [five cases](tools/device-tree/README.md#check-private-page-construction)
and [four transfer controls](tools/device-tree/README.md#check-what-can-be-staged)
passed both interpreter modes and hosted x86-64 at `-O0` and `-O2`
under 512 MiB with swap disabled.

I reviewed page ownership, stale observations and byte preservation
as high risk. These checks cover one previous page and the current
piece. They cannot establish that an allocator keeps earlier pages
private, preserves their contents or releases them on failure.

### Checking the final storage report

[TK-DEC-590](design/elf-placement.md#tk-linux-elf-page-handoff-001)
requires the [storage report](kernel/policy/elf-loads.t) for a
second check of the entry. In the [direct case](tools/device-tree/test_elf_pages.py)
the owner reports page key `(31, 8, 24, 384)`, ticket 24 and the
usable stack window from 512 to 640. One row describes both pages.
It names object 8, description 41, index zero, file offset four,
122 stored bytes, 129 total bytes, placed start 260, width 128
and flags 5.

The comparison changes each of those nine values separately.
It also omits or duplicates the row, changes either stack bound
and supplies an earlier page or ticket. An incomplete construction
fails even with a matching last receipt. Missing receipt, lost
files and stale successor all withhold the result. For a missing
receipt the test also checks both bounds and all three byte lists.

The first helper exceeded the operand limit. The interpreter then
rejected a nested classifier. The compiler rejected the combined
optional payload and equality on lists of these rows. The final
helper unpacks the page state, checks the receipt and compares one
row per expected segment, requiring both lists to end together.
All [seven cases](tools/device-tree/README.md#check-private-page-construction)
passed both interpreter modes and hosted x86-64 at `-O0` and `-O2`
under 512 MiB with swap disabled. I reviewed ordering, stale
ownership and disclosure as high risk. The report is synthetic.
It cannot establish that the pages remain allocated or unchanged.

### Checking every private page at handoff

[TK-DEC-632](design/elf-placement.md#tk-linux-elf-private-image-001)
adds a storage owner around the [page builder](#building-private-pages).
The [owner](kernel/policy/elf-loads.t) checks the available page slots
and piece tickets against the same demand before the first read.
Only a confirmed page can enter the retained sequence. The first
three pieces of the [two-page comparison](tools/device-tree/README.md#check-every-private-image-page)
use the same key. Ticket 23 confirms zeros without changing the bytes.

| Page base | First ticket | Last ticket | Contents at handoff |
| ---: | ---: | ---: | --- |
| 256 | 21 | 23 | Four leading zeros, 122 text bytes, two trailing zeros |
| 384 | 24 | 24 | Five declared zero bytes and 123 padding zeros |

With the same segment row and final receipt, a change to the earlier
text, padding, first ticket or last ticket withheld the result.
Missing, additional, reversed, repeated, short and changed pages
also failed. A pending change supplied neither a read nor a result.
The valid observation preserved the proposed entry, exact stack
window and filename. These are synthetic lists. The comparison
does not check live frame ownership or permissions.

All three image cases passed both interpreter modes, hosted x86-64
builds, manifests and exact results at `-O0` and `-O2` in 25 seconds
under 512 MiB without swap and 60 seconds per invocation.
The [eight builder cases](tools/device-tree/README.md#check-private-page-construction)
passed in 60 seconds and the [large count, grant and crossing controls](tools/device-tree/README.md#check-page-and-ticket-counts)
in 12 seconds with the same checks and limits. I reviewed this change
as high risk for stale data, partial results and ownership. The image
interface exposes file spans, piece requests and offers while keeping
its builder internal. The only image result requires a fresh inventory.

The [source comparison](tools/device-tree/README.md#compare-the-seven-window-inputs-and-expected-answer)
identified the same 32,727-byte caller and expected output as the
[seven reads](step-4-root-block.md#using-the-same-plan-to-size-and-read).
With the changed policy the combined input SHA-256 is
`c2ddfdc24982f92e47f3708332fdec1a84f3b110ec0ce883f4e056e8869a179b`.
This identifies inputs only.

### Choosing the next private image action

[TK-DEC-639](design/elf-placement.md#tk-linux-elf-image-step-001)
adds a decision for the [image owner](kernel/policy/elf-loads.t).
The [two-page case](tools/device-tree/README.md#check-every-private-image-page)
required two file reads and two zero fills. After each piece the
decision requested a separate page observation. After the fourth
confirmation it requested a storage report. An empty inventory still
withheld the entry proposal. The request alone cannot establish
possession of any page.

Changing the successor before or during any of the four writes gave
`ImageUnavailable`. Losing the caller or changing the file list at
completion had the same result. A short grant and a confirmation
for the wrong piece both gave `ImageDiscarded`. The latter also
returned `NoPrivateImage` in the direct comparison.

An initial helper used three operands. Passing the page count and
last ticket as a pair corrected the declaration. All five image
cases passed both interpreter paths, hosted x86-64 builds, manifests
and exact results at `-O0` and `-O2` under 512 MiB without swap and
60 seconds per invocation. The [paired case](step-4-runtime-environments.md#distinguishing-reader-loss-from-a-failed-load)
checks alternating reads and zero fills with two file owners.
The [isolated ticket calculation](#checking-the-ticket-sum-at-full-word-width)
still passed the compiler test with the complete revised module
under 1,455 MiB without swap. Its 768-byte bound covers only that
arithmetic predicate.

The [seven-window input check](tools/device-tree/README.md#compare-the-seven-window-inputs-and-expected-answer)
gave SHA-256 `51fb93e517443d5c6695206f53eaec844e15700998aa3c256c0a4cf3f6f59402`
with the revised policy. The 32,727-byte caller and expected output
are unchanged. This source comparison leaves execution of that
combined ext4 case unverified on this revision.

### Keeping zero fills out of the reader

[TK-DEC-640](design/elf-placement.md#tk-linux-elf-image-dispatch-001)
adds two operations to the [private image](kernel/policy/elf-loads.t).
The [direct example](tools/device-tree/README.md#check-every-private-image-page)
returned the main file version with tickets 21 and 22 for 64 and
58 bytes at offsets 4 and 68. Other steps withheld both fields.
The local fill preserved the first page's data, then staged a
zero-only page. The last offer still needed independent confirmation
before the storage report could release a proposal.

The first attempt needed an explicit type for the absent request.
Both interpreters then accepted an optional pair containing a list
and ticket, but the hosted compiler rejected the result at `-O0`.
The supported record carries an empty list and an absent ticket
when no read is available. All six cases passed both interpreter
paths and hosted x86-64 builds, manifests and exact results at
`-O0` and `-O2` under 512 MiB without swap, with 60 seconds per
invocation. These are synthetic lists. Physical page ownership,
installation and execution remain open.

### Checking the file set before each image read

[TK-DEC-641](design/interpreter-file.md#tk-vfs-program-image-read-001)
checks an image request against every [idle reader](kernel/vfs/immutable-file.t).
The [direct and paired tests](tools/device-tree/README.md#check-private-reader-selection)
selected the right description even for two names of the same inode.
Changing only the interpreter size prevented a main read. Submitting
an interpreter read while the main reader was busy cancelled the
window. Both keys survived and the next submission succeeded.

The regular reader requested four bytes for a five-byte read starting
one byte into a five-byte file. The image path issued no request.
It also rejected an interval starting at the largest unsigned 64-bit
offset and extending two bytes. A read ending exactly at EOF passed.
An initial fold needed a single expression. Both interpreters then
accepted the reversed-list fixture but the compiler rejected tuple
list concatenation. Building the same list with two appends passed
all seven cases in both interpreter modes and at both compiler levels.

The [paired load](tools/device-tree/README.md#check-entry-from-private-reads)
carried both versions on tickets 11 and 13 and read 232 and two
bytes respectively. Tickets 12 and 14 filled zeros locally after
the corresponding read retired. All four cases passed, including
reader loss, the final storage check and descriptor approval.
The [ext4 case](tools/device-tree/README.md#check-a-split-read-into-private-pages)
passed through the same file check with one version and a limit of
64. The two reads returned 64 and 56 bytes. The two local fills
needed no further block tickets.

All twelve hosted cases passed directory and file interpretation,
builds, manifest checks and exact output at `-O0` and `-O2` under
512 MiB without swap, with 60 seconds per invocation. Four isolated
compiler tests checked the revised modules under 1,455 MiB without
swap. They verified the read size, file position, dense extent and
ELF ticket arithmetic. This leaves live pinning, I/O and mapping open.

The [seven-window comparison](tools/device-tree/README.md#compare-the-seven-window-inputs-and-expected-answer)
gave input SHA-256 `24aacb9de5a69a0100dd8422b01ae82e768a2d1b5df69e8e3289610080ebb316`.
Combining the current 32,727-byte caller with the modules from
`2859cc1a0297` reproduced the previous input digest. Only the ELF
and VFS modules changed. The expected output digest is unchanged.
This checked source only. The earlier optimized build gap remains.

### Keeping a single image ticket through partial reads

The [VFS](kernel/vfs/immutable-file.t) now retains the [image
window](design/interpreter-file.md#tk-vfs-image-window-001) across
each provider confirmation. For the interpreter's five bytes at
offset 115 the provider starts once on description 42. A two-byte
piece leaves three bytes at 117. The VFS withholds the prefix and
keeps ticket 8 until all five bytes arrive. Stopping returns both
references with no answer. The next read can select description 41.
The [direct case](tools/device-tree/test_program_ranges.py) also
checked a split on the main file and a single full delivery.

The first caller reused a binding. The first implementation treated
absence of a new dispatch as completion after the prefix. The VFS
now uses the existing call's remaining range. The compiler rejected
direct optional equality and a captured function in the test. The
owner now compares the ticket after matching its presence and the
caller passes explicit results.

The [hosted comparisons](tools/device-tree/README.md#check-private-reader-selection)
passed 23 progress and 22 refusal and recovery checks. A failed
confirmation, an extra piece and a missing suffix each left no
request, remaining range, ticket or bytes. The existing dispatch
and attachment methods also passed. All four methods checked
directory and file interpretation, x86-64 builds, manifests and
exact answers at `-O0` and `-O2` under 512 MiB. The examples use
synthetic views and replies. They cannot establish live file pins.

### Computing the requested access at entry

[TK-DEC-643](design/elf-placement.md#tk-linux-elf-image-access-001)
adds a compact [range calculation](kernel/policy/elf-loads.t)
over the delivered file layout and occupied stack. A separate
[numeric comparison](tools/device-tree/README.md#check-image-access-ranges)
used the [recorded static intervals](tools/device-tree/test_elf_loads.py).
The result agreed with the [entry roles](design/bounded-static-elf-final-permissions.md#exact-bounded-plan)
before the later RELRO change. The 503 file pages include 89 read-only,
396 executable and 18 writable pages. The supplied three stack pages
formed a separate writable range with execution disabled.

An unaligned extent spanning two pages kept both, with a gap before
the following lower range in file order. A 16 KiB example represented
2^34 pages in one row. Both writable executable combinations failed.
An intersection with a previous page or either edge of the stack
withheld the whole answer. All three groups passed both interpreter
paths and hosted x86-64 builds, manifests and exact results at
`-O0` and `-O2` under 512 MiB without swap, with 60 seconds per
invocation. The [ticket arithmetic](#checking-the-ticket-sum-at-full-word-width)
passed its isolated compiler test again under 1,455 MiB without swap.
This does not qualify freestanding range processing.

The [split ext4 read](tools/device-tree/README.md#check-a-split-read-into-private-pages)
passed the same hosted checks with one delivered file. Its 132-byte
extent covered two 128-byte pages, from 256 through 511. A hypothetical
stack began at 512. The grant had no remaining slots, so this compared
only the logical ranges. An inconsistent first page withheld both the
file version and the segment row.

The [seven-window input digest](tools/device-tree/README.md#compare-the-seven-window-inputs-and-expected-answer)
is `c2d4fdb92e4ad962427ba36972ecb313d2e677cfa1ca1f689c32508245b0b523`.
The 32,727-byte caller and expected output digest were unchanged.
Execution of that combined case remains unverified on this revision.

### Passing the remaining capacity to the stack

[TK-DEC-635](design/elf-placement.md#tk-linux-elf-image-supply-001)
keeps the first unused piece ticket, original exclusive end and
remaining slots with the [image](kernel/policy/elf-loads.t).
Delivery checks that the last confirmed ticket is exactly one below
that first unused ticket. It takes the lifetime, successor generation
and page width from the completed proposal.

The [synthetic case](tools/device-tree/README.md#check-every-private-image-page)
uses [21, 31) and seven slots. Two reads and two zero fills occupy
two 128-byte pages. The stack supply for lifetime 31 and generation 8
therefore has [25, 31) and five slots. With exactly four tickets and
two slots the file still completes and reports [25, 25) and zero slots.
Before the last confirmation, during a write, after a generation
change or with an incorrect final ticket the supply is absent. A
changed earlier page withholds the supply, proposal and filename.

All four image cases passed both interpreter modes, hosted x86-64
builds, manifests and exact results at `-O0` and `-O2` in 32 seconds
under 512 MiB without swap and 60 seconds per invocation. The
[seven-window source comparison](tools/device-tree/README.md#compare-the-seven-window-inputs-and-expected-answer)
identified input SHA-256
`ed23bfc967842dce7dc38b89bfc7f2f8afc6cf5fe2a2114a31c5cfa803bbcd72`.
The 32,727-byte caller and expected output remain unchanged. This
comparison supplies no fresh execution evidence for the seven reads.

The [split ext4 case](tools/device-tree/README.md#check-a-split-read-into-private-pages)
checked a third combination. Its four pieces left [11, 15) and zero
slots. The block driver still held its separate [25, 30) interval.
The early and changed-page cases supplied no stack resources.
Both interpreter modes, hosted builds, manifests and exact results
passed at both compiler levels in 68 seconds under the same limits.

### Checking both mounted segments

The [mounted caller](tools/device-tree/test_mounted_interpreter.py)
continues from [placement](#placing-both-mounted-files). Every ticket
goes to the same [VFS state](#choosing-the-private-reader), including
the absent read tickets for zeros. Only the VFS selects a reader. The provider
slices the whole synthetic file. The caller constructs the expected
contents separately from header, table and name fields. A 64-byte
limit splits the main table across two reads and the zero tail
across two observations.

| Tickets | Description | Positions within the segment | Piece sizes | Source |
| --- | --- | --- | --- | --- |
| 7–9 | 41 | 0, 64, 128 | 64, 64, 58 | Main reader |
| 10–11 | 41 | 186, 250 | 64, 50 | Explicit zeros |
| 12–13 | 42 | 0, 64 | 64, 56 | Interpreter reader |

The [comparison](tools/device-tree/README.md#check-both-mounted-segment-readers)
checks each piece and all five provider requests. Substituting
the first main reply for the interpreter header fails even when
the observed bytes agree with that reply. The last 56 bytes are
required. Completion covers 420 bytes with both current references
and becomes unavailable on interpreter release.

The [current key check](#rechecking-both-readers) runs before
every request and again at confirmation and completion. Changing
the caller after the first 64 bytes withholds the next ticket and
rejects an otherwise correct second reply. The three mounted cases
passed again with these checks.

The [startup check](step-4-runtime-environments.md#checking-the-current-load-owners)
uses the original main and interpreter decisions and the versions
decoded from the two tables. Its file list supplies the segment
requests and confirmations. The format owner derives its list
separately. The lists must agree before and after each piece, on
completion, on a changed caller and after release. Substituting
the link destination `app` for `/tmp/sh` in the copy preserves
the numeric choice of object 101, description 41 and size 186.
It still withholds the reader list, as does a refused interpreter.

Both interpreter modes and the hosted x86-64 builds and results
at `-O0` and `-O2` passed under 512 MiB with swap disabled. I
reviewed the file transition and reference lifetime as high risk.
All observations are invented. The caller establishes no live
backing, page permissions, application entry or boot evidence.

### Retaining the original placement

[TK-DEC-579](design/elf-placement.md#tk-linux-elf-segments-001)
keeps the original placement in the segment plan. File versions
alone cannot tell two proposed layouts apart. The [position case](tools/device-tree/test_elf_segments.py)
uses the same object 8, description 41 and length 256 twice. Both
plans request the three bytes `abc` at file offset 3.

| Ticket | Proposed page | Returned segment |
| --- | --- | --- |
| 20 | 4096 | [4099, 4102) |
| 21 | 8192 | [8195, 8198) |

The [policy](kernel/policy/elf-loads.t) returns the complete original
layout on success. A pending plan, a crossed ticket or stale versions
produce `UnconfirmedSegments`. This case supplies neither a new plan
nor startup data. The [mounted pair](#checking-both-mounted-segments)
returns both read-only layouts before release and no layout after
release. Even the completed pair has no entry.

The hosted interpreter rejected `Optional ProgramPlacement` as an
unsupported result classifier. The explicit alternative keeps this
decision in the kernel policy and preserves the existing language.
The owner must still keep the actual reservations and references
current and prevent ticket reuse.

All [seven segment cases](tools/device-tree/README.md#check-segment-content-receipts),
[three mounted comparisons](tools/device-tree/README.md#check-both-mounted-segment-readers)
and [17 placement checks](tools/device-tree/README.md#check-elf-placement-and-startup-values)
passed both interpreter modes and hosted x86-64 at `-O0` and `-O2`
under 512 MiB with swap disabled. I reviewed layout substitution,
stale versions and treatment of the new alternative as high risk.

## Checking file and stack reservations together

[TK-DEC-580](design/elf-placement.md#tk-linux-elf-reservation-001)
adds the stack to the [placement check](kernel/policy/elf-loads.t)
before either file can claim pages. The [four cases](tools/device-tree/README.md#check-file-and-stack-reservations)
use the following half-open intervals on 4096-byte pages.

| Usable bytes | Reserved pages | Result |
| --- | --- | --- |
| [65040, 65536) | [61440, 65536) | Both files fit. The stack keeps exactly 496 bytes. |
| [16384, 20480) | [16384, 20480) | The main file has a gap here. The interpreter would occupy it. |
| [16383, 20480) | [12288, 20480) | One byte in the preceding page conflicts with the main file. |
| [28671, 65536) | [24576, 65536) | The last byte of a zero tail needs the first page. |

The numeric tests also cover 16 KiB pages, stale versions, invalid
ranges, adjacent pages and a preexisting reservation. A direct file
fits with the stack in the gap. A selected pair cannot fall back to
that result on overlap. The live owner must still acquire and keep
the reservations. These comparisons allocate no guest memory.

The four new cases and five existing placement controls passed
both interpreter modes and hosted x86-64 at `-O0` and `-O2` under
512 MiB with swap disabled. I reviewed page rounding, occupied
ranges, boundary equality and file identity as high risk.

## Checking the source before staging

[TK-DEC-587](design/elf-placement.md#tk-linux-elf-transfer-001)
connects the [reservation](#checking-file-and-stack-reservations-together)
and [session](#keeping-one-caller-through-all-segment-reads) to the
private reader answer. The [four cases](tools/device-tree/test_elf_transfer.py)
use the same numeric positions and invented text as the session cases.
The [load policy](kernel/policy/elf-loads.t) now retains the original
ticket and data through a separate staging observation. The receipt
supplies only the piece identity and observed bytes.

The direct load has two pieces. The pair adds two more. An absent
reader answer is valid for zeros only. Supplying even an empty byte
list for zeros fails. A short, long or non-octet result for the
two-byte file request supplies no data for staging. Losing the second
file hides an accepted piece and its bytes. Changing the successor
or the observed data prevents advancement.

The [four comparisons](tools/device-tree/README.md#check-what-can-be-staged),
five [session cases](tools/device-tree/test_elf_session.py) and seven
[segment controls](tools/device-tree/test_elf_segments.py) passed
both interpreter modes and hosted x86-64 at `-O0` and `-O2`
under 512 MiB with swap disabled. I checked the retained source,
premature disclosure and exact receipt as high risk. The cases
provide no evidence of actual memory installation.

## Keeping one caller through all segment reads

[TK-DEC-581](design/elf-placement.md#tk-linux-elf-load-session-001)
connects the [combined placement](#checking-file-and-stack-reservations-together)
to a proposed successor and one immutable input copy. The [comparison](tools/device-tree/test_elf_session.py)
uses numbers for both file tables and list values for the contents.
The positions lie in a model. No application file or instructions
are constructed from these values.

| Ticket | Description | Table index | Required observation |
| --- | --- | --- | --- |
| 11 | 41 | 0 | 232 text bytes, covering the main table through its last byte |
| 12 | 41 | 2 | Two zeros, no read |
| 13 | 42 | 0 | Two text bytes |
| 14 | 42 | 0 | Two zeros, no read |

With the fourth receipt, the proposal keeps main entry 20481 and
initial entry 28674 for successor (31, 8). The direct case uses
tickets 21 and 22, reports the main position for both entries and
has zero bias.
These are coverage observations. Neither case establishes valid
instructions, live backing or permission to enter.

Shortening the first interval by one stored byte leaves the table
incomplete. No session starts. During a load the [policy](kernel/policy/elf-loads.t)
rechecks all six source fields, both successor fields and ordered
versions. A changed reply fails the session. A pending, stale or
failed result withholds the proposal, both bounds and all three
lists. The owner must discard obsolete values and prevent replay.

The [five cases](tools/device-tree/README.md#check-one-load-session)
passed both interpreter modes and hosted x86-64 at `-O0` and `-O2`
under 512 MiB with swap disabled. I reviewed stale owners, mixed
receipts, terminal failure and early disclosure as high risk.

## Retaining the native auxiliary vector

[TK-DEC-425](design/elf-auxiliary.md#tk-x64-elf-auxv-001) keeps
the main program entry distinct from the initial entry. In the
paired case the main entry is 20481 and the interpreter entry is
28674. The first is the value of `AT_ENTRY`. The interpreter
displacement supplies `AT_BASE`. A second example with a displacement
of −4096 produces the native word 2⁶⁴ − 4096. The projection checks
both the initial entry and the corresponding original value before
converting that displacement.

TK-DEC-426 supplies the [ordinary conditional entries](knowledge/x86_64/abi-and-entry.md#lk-x64-auxv-002--native-pair-order-and-conditions).
With the vDSO, descriptor and restartable sequence entries absent,
the vector occupies 320 bytes. With all present it occupies 384.
The latter example preserves descriptor zero and reports 33 and
64 for the feature size and alignment. The [existing encoder](kernel/arch/x86_64/policy/exec-auxiliary.t)
agrees byte for byte with the [independent little-endian fixture](tools/device-tree/auxiliary_records.py).
The fixed static profile still produces 304 bytes.

[TK-DEC-427](design/elf-auxiliary.md#tk-linux-elf-auxv-image-001)
requires the same ordered file observations in the placement and
the accepted receipt. Substituting either description, changing a
size or reversing the list withholds startup data. The owner of
the three reports must name the same lifetime and generation before
the encoder retains the bytes.

TK-DEC-428 takes the saved result through the existing [procfs
access decision](design/proc-directory.md#tk-linux-proc-auxv-001).
The example withholds the file on denial, a changed description,
a stale generation or an absent record. On success a 400-byte
request offers 256 and 128 bytes at offsets zero and 256. Changing
the file reference prevents the offer.

### Method and qualification limits

The initial hosted caller declared the policy library without
naming its module. The directory application passed. The standalone
interpreter stopped at the missing library before compilation.
Naming the encoder explicitly in the caller follows the [selection
rule](../spec/compiler.md#topal-compiler-library-module-selection-001--selective-source-graph).
The [receipt classifier](design/topal-gap-analysis.md#retaining-placed-file-identities)
also required a source change. Both decisions use existing Topal.

All [18 ordinary vector cases](tools/device-tree/README.md#check-the-ordinary-x86-64-auxiliary-vector),
five [procfs controls](tools/device-tree/test_proc_auxv.py) and seven
[placement controls](tools/device-tree/test_elf_placement.py) passed
in directory and standalone interpreter modes and at hosted `-O0`
and `-O2`. The bounded runs used 512 MiB with swap disabled.

I reviewed identity, word bounds, access and feature conditions as
high risk. The initial fixture changed the argument flag and the
secure indicator together. A separate control now changes each one
independently. These comparisons assume accurate, serialized reports
for the same transaction. The live checks, payload contents, stack
installation, transfer, descriptor publication and guest startup
remain open. The [private diagnostic](step-4-status.md#diagnostic-handoff)
stays paused.

## Planning the ordinary entry stack

[TK-DEC-429 and TK-DEC-430](design/elf-auxiliary.md#tk-x64-elf-stack-001)
connect the [ordinary auxiliary vector](#retaining-the-native-auxiliary-vector)
to the [x86-64 entry layout](knowledge/x86_64/abi-and-entry.md#lk-x64-stack-001--ordinary-process-entry).
The [Topal owner](kernel/arch/x86_64/linux/elf64-auxiliary.t) reads
copied byte lists. Its first result gives the argument count, both
vectors and their null slots. Its complete result adds the entry
position, auxiliary bytes and five payloads. The procfs observation
selects those same bytes from the completed record.

### Worked positions

The [fixed example](tools/device-tree/test_elf_stack.py) ends at 65536.
The ten-byte filename, five environment bytes and four argument bytes
start at 65526, 65521 and 65517 respectively. With no adjustment,
rounding down gives 65504. The seven-byte terminated platform starts
at 65497 and the sixteen supplied octets start at 65481.

| Case | Words before auxiliary data | Auxiliary bytes | Unaligned start | Entry |
| --- | ---: | ---: | ---: | ---: |
| Two arguments, two environment strings | 7 | 320 | 65105 | 65104 |
| Same strings, all conditional pairs | 7 | 384 | 65041 | 65040 |
| Eight empty arguments and sixteen empty environment strings | 27 | 384 | 64865 | 64864 |

The last case moves the arguments to 65502 and the sixteen octets to
65465. Its 600 bytes of words and pairs exceed the fixed argument
offset in the [static profile](design/runtime-environments.md#tk-x64-exec-auxiliary-001).
That profile keeps its original offsets and nineteen pairs.

### Evidence and limits

I treated placement, image identity, exact bounds and publication as
high risk. The controls include a one-byte shortage caused by alignment,
an empty environment, high octets, missing terminators, an incomplete
receipt and a denied procfs read. The interpreter page at 61440 fits
without a reservation. Including the same page in the stack reservation
rejects that placement and leaves no saved bytes.

All [15 stack cases](tools/device-tree/README.md#check-the-ordinary-x86-64-entry-stack)
and [18 auxiliary controls](tools/device-tree/README.md#check-the-ordinary-x86-64-auxiliary-vector)
passed in directory and standalone interpreter modes and hosted
`-O0` and `-O2`. Both bounded runs used 512 MiB with swap disabled.

The window, bytes and reports are invented. The calculation relies
on a consistent reservation and copy from the owner. It cannot
establish actual permissions, address selection, copy provenance,
randomness, stack initialization, erasure, delivery or execution.

### Encoding the initial words

[TK-DEC-591](design/elf-auxiliary.md#tk-x64-elf-stack-words-001)
selects only the argument count, pointer and null slots that land
on the requested page. The [encoder](kernel/arch/x86_64/policy/exec-auxiliary.t)
returns 56 bytes starting at 65040 for the seven words in the
worked example. The first auxiliary tag therefore belongs at 65096.

In the [boundary case](tools/device-tree/test_stack_words.py) two
words fit before 4096. The remaining four start on the next page.
The first word there has all 64 bits set. The zero following it
occupies a full slot. Each expected word uses an independent
little-endian encoding. Negative and oversized values fail on
their own page. Only a complete traversal can check every word.

Two earlier full-page comparisons stopped with status 241 after
the `-O0` artifact check. Neither supplied a compiled answer.
The cause is unknown. The final implementation concatenates one
eight-byte word at a time onto the completed suffix. With the
[hosted quotient improvement](step-4-device-tree.md#cost-of-extracting-eight-bytes),
512 copies of the eight distinct octets matched the first page
and word 513 appeared alone on the next page.

All [four encoding cases](tools/device-tree/README.md#check-entry-words-by-page)
and the first nine [stack controls](tools/device-tree/README.md#check-the-ordinary-x86-64-entry-stack)
passed both interpreter modes and hosted x86-64 at `-O0` and `-O2`
under 512 MiB with swap disabled. I reviewed ordering, clipping and
integer boundaries as high risk. The results concern invented words.

### Constructing initial stack pages

[TK-DEC-592](design/elf-auxiliary.md#tk-x64-elf-stack-page-001)
combines the [initial words](#encoding-the-initial-words), saved
auxiliary vector and five payloads of one [entry proposal](kernel/arch/x86_64/startup/exec.t).
The [independent calculation](tools/device-tree/test_stack_pages.py)
uses the worked offsets and fixed shifts. The hosted caller checks
the exact length and both outer zero runs, then returns the intervening
bytes for comparison, including the internal padding.

| Shift in upper bound | What crosses position 65536 |
| ---: | --- |
| 0 | Nothing. The filename ends exactly at the boundary. |
| 480 | The first two words fit below the boundary. The last five follow. |
| 160 | The first 280 auxiliary bytes fit below the boundary. The last 104 follow. |
| 48 | Seven of the sixteen supplied octets fit below the boundary. |
| 16 | Three of the four argument bytes fit below the boundary. |

With adjustment 8191 and no shift the entry moves to 56848.
The entire page beginning at 57344 is zero. The packed strings
retain their original positions. Stale owners, absent proposals,
out-of-range or unaligned pages and dirty or incorrectly sized
backing lists must supply no page.

The compiler rejected a nested optional result, a scalar fold over
payload rows and a fixture reference outside its function. The final
code returns four fields together and folds both bounds. The caller
checks the length before comparing padding directly with zero.
All [seven page cases](tools/device-tree/README.md#check-complete-initial-stack-pages)
passed both interpreter modes and hosted x86-64 at `-O0` and `-O2`
under 512 MiB with swap disabled. I reviewed bounds, owner identity,
padding and byte order as high risk. The lists are candidates only.
The [private diagnostic](step-4-status.md#diagnostic-handoff) stays
paused.

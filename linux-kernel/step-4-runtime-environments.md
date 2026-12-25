# Step 4 increment: caller-owned exec environments

Exec now transports bounded caller-owned environments instead of comparing four
fixed strings. Argument zero is independent caller data, and the execution name
has its own auxiliary-vector payload. Startup bytes remain intact during ordinary
stack growth. Pinned BusyBox can export a new variable before exec and observe
its value through `env`, or change cwd and observe it through `pwd`.

This advances Step 4; distribution replacement, Docker/Podman and VM hosting
remain unfinished. Systems decision `TK-DEC-245` introduces no core-language
change. The two formal rules are
`TOPAL-SYSTEMS-STATIC-PROCESS-EXEC-ENVIRONMENT-001` and
`TOPAL-SYSTEMS-STATIC-PROCESS-EXEC-PAYLOAD-001`. Artifact `/221`, root `/210`,
provider `/211`, provider object `/203`, boot `/121` and gate `/221` identify
this implementation.

The native observations below belong to that revision. See the [hosted
comparison](#checking-the-hosted-vector-copy) for the later source policy
and the [split staging area](step-4-owned-user-extents.md#stage-3-source-built-exec-vector-transfers)
for the shell input reservation.

## Copy and commit

The adapter admits one through eight arguments occupying at most 256 bytes,
and zero through sixteen environment entries occupying at most 1024 bytes;
both byte bounds include terminators. Null envp and an empty terminated vector
produce no environment entries. Duplicate keys, empty entries and arbitrary
bytes retain their input order without interpretation.

Each vector qword and string byte passes the live readable-mapping check before
access. The seventeenth nonnull pointer returns `E2BIG` without dereferencing
its string. Byte exhaustion also returns `E2BIG`; inaccessible input returns
`EFAULT`. Private staging retains only lengths, offsets and copied bytes.
Rejected requests erase/read back staging and preserve the old image,
descriptions, shared offsets, cwd, signals and prepared identity.

The 2048-byte aggregate occupies snapshot offsets `[0x9800,0xa000)`, after
pristine image bytes ending at `0x9728` and before the rollback-stack copy at
`[0xa000,0xb000)`. It reuses existing private storage. Argument bytes occupy
offsets 0 through 255; their offsets/count/size end at 336. Environment count
and byte size occupy 336 and 344; sixteen offsets start at 352, and environment
bytes occupy `[480,1504)`. Construction and all failure paths wipe the entire
2048 bytes. Successful construction consumes it before user entry.

## Native stack layout

The existing two-page stack remains `[0x7fe000,0x800000)`. Entry RSP is aligned
at `0x7ff800`. At maximum counts, argc/argv/envp and nineteen complete auxiliary
pairs end at `0x7ffa08`, before the first payload:

| Payload | Reserved interval |
| --- | --- |
| Argument strings | `[0x7ffa20,0x7ffb20)` |
| Environment strings | `[0x7ffb20,0x7fff20)` |
| Platform | `[0x7fff20,0x7fff28)` |
| Random bytes | `[0x7fff30,0x7fff40)` |
| Execution name | `[0x7fff40,0x7fff50)` |

Both vector terminators and the full `AT_NULL` pair are zero. All pointers
derive from actual owned offsets; the retained auxiliary identity follows the
actual counts. `AT_EXECFN` names `/bin/busybox` independently of argv[0]. The
whole stack prefix below entry is checked zero before entry. Kernel calls use
the private kernel stack. Portable meaning is isolation from the vector and
stack-growth regions; another architecture supplies its own layout and growth
direction as described in the [design](design/runtime-environments.md).

## Executed qualification

Independent Rust and Python encoders produce the default maximum fixture.
It executes eight arguments/256 bytes, a different argv-zero name, sixteen
environment entries/1024 bytes, repeated keys and empty strings. Additional
executed clean variants cover empty and null envp. Before successful exec,
each fixture checks overflowing/cross-guard vectors, inaccessible strings after
a copied prefix, count overflow with an invalid seventeenth pointer, missing
terminators and aggregate overflow. Failed attempts preserve inherited file
position and close-on-exec state. Post-exec checks compare every vector,
terminator and payload, write 4 KiB below the live stack pointer, verify payloads
again and complete nonzero-status reclamation.

The fifteen external workloads retain the twelve previous cases and add
`pwd-bin`, `export-token` and `export-token-changed`. They observe `/bin\n`,
`TOPAL_TOKEN=alpha` and `TOPAL_TOKEN=omega` through ordinary application output;
the full environment output is checked in the harness. No application name,
environment key or expected output participates in kernel environment policy.
Five RTC date/encoding cases remain regression evidence.

All 23 physical cases use linked kernel SHA-256
`cd1c318075b4599640b78fe78721c34b07240f58406e1c897205ad4645deb5fe`.
They complete ordered rollback, serial quiescence and a still-running QEMU.
The full bounded Cargo workspace passes, including 196 compiler tests, together
with ten lab contract tests. Formatting, whitespace, document links and the
233-rule inventory pass. Evidence resides in `labs/qemu/x86_64/results/` and
binds the actual executed fixture or pinned external image to the artifacts.

## Review and remaining scope

Risk is high because variable untrusted inputs cross destructive image commit.
Review checks byte/count error priority, checked reads, offset bounds, private
staging separation and erasure, stack direction, vector/payload separation,
generation-specific auxiliary identity and preserved state on failure. Existing
formal contracts, independent fixture encoders and executed boundary cases
support self-review; the PR still requires human review and merge.

The executable selection remains the separately admitted immutable object;
general exec-path selection, null/empty argv normalization and repeated exec
remain open. Larger argument/environment limits, dynamic ELF, multiple
processes, writable storage, networking, distribution boot, containers and VM
hosting remain required work. These bounded tests do not establish complete
Linux public-interface compatibility.

## Checking the hosted vector copy

[TK-DEC-370](design/runtime-environments.md#tk-linux-exec-vectors-001)
implements [the copy decision](kernel/policy/exec-vectors.t) over fixed
byte observations. A string and its terminator must fit together. A
complete result retains each start and length, including the zero, and
the two independent byte sequences. Missing evidence, a failed read,
excess input and an empty argument vector each withhold both aggregates.
The [x86-64 adapter](kernel/arch/x86_64/linux/exec-layout.t) accepts the
V6 `Execute` selection and reports the native error or relative layout.
The owner supplies executable selection separately.

All eleven [hosted comparisons](tools/device-tree/README.md#check-argument-and-environment-vectors)
passed in directory and file interpreter modes and compiled O0 and O2. They
check empty arguments, duplicate keys, non-text bytes, slot and byte
limits, failure after a prefix and retry with different bytes. With
eight arguments and sixteen environment entries, the 27 vector words
occupy 216 bytes. The nineteen auxiliary pairs then end at offset 520,
leaving 24 bytes before the argument payload. The comparison checks all
256 argument bytes and 1024 environment bytes together, including zeros.
One more payload byte in either sequence is too many.

At the count limit, an inaccessible closing slot gives `EFAULT`.
Another non-null slot gives `E2BIG` even without a string observation.
At the byte limit, failure to read a terminator matters only if there
is room to store one. For example, 255 nonzero argument bytes and an
inaccessible terminator give `EFAULT`. After 256 nonzero bytes the same
report gives `E2BIG`. See the [Linux comparison](knowledge/x86_64/abi-and-entry.md#lk-x64-exec-001--argument-and-environment-vectors)
for differences from Linux's count, normalization and copy sequence.

The compiler supports index selection on byte lists. It rejected that
operation on a list of string observations. The policy folds the supplied
rows and preserves the first failure. Later rows cannot enter the
string decision. These rows already exist as test data. This establishes
no claim about memory reads by the provider.

The [compiler layout](../src/topal-compiler/src/systems_exec_environment.rs)
now derives offset tables from the same counts and byte ceilings used
in its [argument copy](../src/topal-compiler/src/systems_process_runtime.rs).
Two data tests passed, checking the reservations and the complete final
`AT_NULL` pair. The 1504-byte aggregate fits the original 2048-byte reservation
and the 1536 bytes available when [shell input](../src/topal-compiler/src/systems_shell_input.rs)
owns the final 512 bytes. Comparing the sources with `dbd6d44bdfd9`
after substituting the checked constants preserved the provider operations
and all nineteen auxiliary pairs in order.

The new Topal policy has no native caller yet. Pointer provenance,
live access checks, staging erasure, protected image replacement,
generation-specific auxiliary values and stack isolation still need
native evidence for that path. The earlier VM results cannot qualify it.

## Binding the executable name

[TK-DEC-388](design/runtime-environments.md#tk-linux-exec-name-001)
derives the exact spelling from the [boot components](kernel/linux/boot-namespace.t)
and uses the [VFS](kernel/vfs/namespace.t) to copy and resolve the name.
[TK-DEC-389](design/runtime-environments.md#tk-x64-exec-request-001)
connects the [target adapter](kernel/arch/x86_64/linux/exec-layout.t)
to the [running owner](kernel/vfs/descriptors.t). The
[Linux comparison](knowledge/x86_64/abi-and-entry.md#lk-x64-exec-002--executable-pathname)
keeps the fixed profile separate from the general interface. Rechecking
the pinned sources also corrected the line references for syscall entry,
counting, copy order, stack limits and ELF startup.

| Fixed observation | Expected result |
| --- | --- |
| `/bin//busybox` | Ordinary lookup reaches object 5. The bounded exec request reports −2. |
| 255 nonzero bytes followed by a zero | A complete unsupported spelling, −2 |
| Same prefix ending before the next byte | An inaccessible input, −14 |
| 256 nonzero bytes followed by a zero | The terminator is beyond the bound, −36 |
| Byte outside 0 through 255 before termination | Missing evidence |
| Boot member moved to object 14 with size 77 | The VFS reports those two values with the name |
| Empty argument zero or `sh` | Unchanged name at offset 1856, followed by a terminator and three padding zeros |
| Failed name copy, then a confirmed replacement | The failure retains the marked slot. The replacement drops it once. |

The expected offset comes from the [existing reservations](#native-stack-layout).
The hosted caller compares the full sixteen bytes and the separately
calculated vectors. A completed file selection still needs a matching
running owner, exact name and length. The proposal must name that same
lifetime and generation when presented to the descriptor owner.

### Earlier failures

The first comparison passed both interpreters. Compilation at `-O0`
rejected the optional file, size and byte list with
`E-COMPILER-UNSUPPORTED`. The [classifier correction](design/topal-gap-analysis.md#hosted-compiler-results)
uses the existing three-pointer storage. The new [shared sample](../examples/language/optional-row-samples.t)
retains a negative integer and one above the unsigned 64-bit range.
An empty list remains distinguishable from an absent report.

The first combined request exhausted the directory interpreter stack
before compilation. The original source entered the vector copy while
still inside the selector, owner and pathname helpers. Selection now
returns first. The same combined inputs passed under the original limits.
This does not establish a general interpreter stack bound.

### Verification and limits

The [eight new cases](tools/device-tree/README.md#check-the-executable-name-before-vector-copy)
passed in directory and file interpreter modes and both hosted compiler
profiles. Eight controls passed for namespace components and metadata,
selector errors, replacement vectors, maximum layout, copy retry,
three generations and procfs reads across replacement. The two
namespace controls used directory mode and both compilers. All hosted
comparisons ran with a 512 MiB limit and swap disabled.

Both tools rebuilt with 20 compiler warnings. Five focused Rust tests
passed under the approved 1,455 MiB budget with swap disabled. They
cover the new and adjacent classifiers and generated storage plus the
manifest of 322 language examples. Only the new example ran in that
suite, separately at `-O0` and `-O2`. Formatting passed for both changed
crates and the repository Rust line limit passed.

I self-reviewed copy limits, image and descriptor lifetime, error
ordering and compiler representation as high risk. The cases assume
a trusted binding and serialized evidence. They do not prove live
access checks, the source of each byte, skipping later reads on a
failure, private staging erasure, native startup or atomic commit.
The [diagnostic pause](step-4-status.md#diagnostic-handoff) remains
in force.

## Building the replacement startup record

TK-DEC-390 uses a single [x86-64 layout](kernel/arch/x86_64/policy/exec-auxiliary.t)
for [vector placement and startup](kernel/arch/x86_64/linux/exec-layout.t).
The [compiler comparison](../src/topal-compiler/src/systems_exec_environment.rs)
evaluates the standalone Topal policy on fixed inputs. All seven layout
values and all nineteen pairs agreed with the provider constants. The
auxiliary vector occupies 304 bytes, including both words of `AT_NULL`.
These values describe the retained [static profile](knowledge/x86_64/abi-and-entry.md#lk-x64-auxv-001--elf-startup-information).

TK-DEC-391 uses the [waiting state](kernel/vfs/descriptors.t) to
[match the copy and the successor](design/runtime-environments.md#tk-vfs-exec-startup-001).
For an empty first argument and no environment, the four words occupy
32 bytes. The auxiliary vector ends at offset 336. With eight arguments
and sixteen environment entries the words occupy 216 bytes, so the
pairs end at offset 520. The argument bytes begin at 544 in both cases.
The [hosted checks](tools/device-tree/README.md#check-the-replacement-startup-records)
compare every word and the locations and contents of all five payloads.
They distinguish duplicate and empty strings, arbitrary nonzero bytes,
and the execution name independent of the first argument.

Changing any one field of the consumed identity prevented publication.
A stale confirmation left the transition available. Success and terminal
failure both removed it. A later replacement required the new copy and
a matching sample for its successor. Missing, short, long, out-of-range
and wrong-owner samples supplied no record. Sixteen zero bytes were a
valid shape.

### Checks and remaining obligations

The first vector caller only mentioned the new module indirectly.
The compiler stopped at `-O0`. The caller now [selects the module
directly](../spec/compiler.md#topal-compiler-library-module-selection-001--selective-source-graph)
and checks its size. The first combined comparison exposed an interpreter
restriction on a tuple containing a union, then a collision with the
built-in `absolute`. Naming the parameter fields and the reference
calculation explicitly resolved both without a language change.

Seven new comparisons passed along with three vector, three process image,
three descriptor and two pathname cases. Each used the directory and
file interpreters, `-O0` and `-O2` within 512 MiB. The compiler table test
and two existing capacity checks passed. Both tools rebuilt with 20
compiler warnings. The compiler checks used the approved 1,455 MiB
budget. Both budgets disabled swap. Compiler formatting and the Rust
source line limit passed.

I self-reviewed identity checks, offsets, bounds and failure paths as
high risk. The owner must serialize requests and retain exactly the
accepted copy. These checks cannot distinguish two competing copies
from the same image, attest random quality or global generation freshness,
or establish live access, atomic publication, installation and erasure.
No guest ran. The [paused diagnostic](step-4-status.md#diagnostic-handoff)
remains separate from these results.

## Replacing an ordinary program

[TK-DEC-431 to 436](design/exec-input.md) connect the calling image,
the proposed ELF layout and the descriptor table. The [three test
groups](tools/device-tree/README.md#check-ordinary-elf-input-and-replacement)
use invented byte strings, identities, address ranges and decisions.
No file named in the fixture is opened on the host.

- The [copy checks](tools/device-tree/test_exec_input.py) cover pointer
  space, empty arguments, exact exhaustion, duplicate entries and
  high octets. One copy has nine arguments and seventeen environment
  entries. The scalar checks use x86-64 limits. A one-byte model page
  makes it possible to distinguish an inaccessible terminator from
  a string already too long using a short list.
- The [entry checks](tools/device-tree/test_exec_image.py) distinguish
  a definite error for the original caller from missing observations.
  The original image remains current while the replacement is planned.
  Both retained files must match the placement in order. The main entry
  is 20481 and the interpreter starts at 28674 in the example.
- The [commit checks](tools/device-tree/test_exec_commit.py) follow
  `/bin/demo` from the copy to an entry at 65040. Moving the lower
  bound to 65041 prevents preparation and leaves descriptor zero
  untouched. A changed table, missing release report or mismatched
  approval also preserves the original state. A successful decision
  removes the marked descriptor and waits for confirmation. A matching
  startup failure is terminal. A separate case changes the calling
  thread ID to 47 and expects both successor IDs to be 42.
- The combined procfs case expects all 384 auxiliary bytes from the
  proposed stack for the confirmed generation and an authorized open.
  It withholds the file for a denied open and for both the original and
  waiting images. Changing any one of the six confirmed fields also
  withholds the vector.

During development the parser rejected a nested parameter pattern.
The copy now unpacks each argument separately. A fixture also reused
a library name as a binding and another omitted a required module.
The tests now select the dependencies explicitly. The hosted compiler
rejected a [nested target result](design/topal-gap-analysis.md#returning-the-old-image-and-the-new-file)
and [equality on an optional identity](design/topal-gap-analysis.md#comparing-the-source-of-a-proposed-replacement).
The revised functions preserve the same fields using existing Topal
forms. No compiler or language change was required.

All 42 hosted cases passed in both interpreter modes and at `-O0` and
`-O2` with 512 MiB and swap disabled. The total includes 13 input,
12 entry and 12 commit cases plus five [static checks](tools/device-tree/test_process_image.py)
for selection, copy and retry, owner decision, startup and three
generations.

I treated replacement and conditional disclosure as high risk and
reviewed the order of checks, state preserved on refusal and data
visible after confirmation. The owner must serialize changes, retain
one exact proposal, ensure fresh generations and independently check
permission and backing. The cases assume stable inputs. They cannot
verify live access, thread teardown, mapping, stack installation,
erasure or actual startup. No guest ran. The [paused diagnostic](step-4-status.md#diagnostic-handoff)
remains separate.

## Checking the entry after loading

[TK-DEC-582](design/exec-input.md#tk-x64-exec-loaded-001) connects
the [segment receipts](step-4-elf-interpreter.md#keeping-one-caller-through-all-segment-reads)
to the [x86-64 entry proposal](kernel/arch/x86_64/startup/exec.t).
The original request supplies the selected file and all three lists.
After completion the adapter rechecks the entire copy. Changing only
the name, arguments or environment prevents entry even if the source
and selected file are unchanged.

The [combined cases](tools/device-tree/README.md#check-entry-after-loading)
use the same two arguments, two environment entries and `/bin/demo`
as the earlier entry case. The computed position is 65040. With
the lower bound at 65040 the complete stack fits. With 65041 both
files and all receipts still agree, but the stack no longer fits.
The target receives no second set of bounds. A missing machine
report, mismatched successor or missing last piece supplies no key
for descriptor preparation.

The first directory comparison exposed an unused binding named
`startup` that shadowed the library. The shared fixture now declares
only the required inputs. A default, unoptimized Rust build of the
interpreter then exhausted its stack before the first answer. The
file and compiler checks had not run. After restoring the [documented
interpreter build](step-4-device-tree.md#hosted-verification), all four
cases passed both interpreter modes and hosted x86-64 at `-O0` and
`-O2` under 512 MiB with swap disabled. Inputs and command deadlines
were unchanged. This leaves the general interpreter stack bound open.

I reviewed the source and file checks, exact byte comparison and
usable stack bounds as high risk. The cases compare ordinary values.
No live reservation, stack installation or process startup was tested.

### From private reads to an entry proposal

The [hosted comparison](tools/device-tree/test_exec_ranges.py)
connects the [two private readers](step-4-elf-interpreter.md#choosing-the-private-reader)
to the [private page check](step-4-elf-interpreter.md#building-private-pages)
and the x86-64 stack calculation. The format owner supplies invented
numeric rows and current versions. The storage owner supplies text.
These fixtures contain no program files or instructions.

| Ticket | Source | Page base | Position in page | Observed piece |
| --- | --- | --- | --- | --- |
| 11 | Description 41, pieces of 128 and 104 bytes | 12288 | 0 | 29 copies of `abcdefgh` |
| 12 | No read | 20480 | 1 | Two zeros |
| 13 | Description 42, two bytes | 28672 | 0 | `ok` |
| 14 | No read | 28672 | 2 | Two zeros |

Each observation covers 4096 bytes. The last two have the same
contents and the same page key. They still need distinct piece
receipts. The last piece fails on a blank page, a replacement key
or a change at byte 4095, even though the two expected zeros agree.

The first 128 bytes alone cannot supply staging data. A main reply,
a confirmation for 41 on the second read and a cancelled window
all fail to supply interpreter bytes. A changed observation or
omitting the last pair of zeros prevents the entry proposal.
With every receipt the computed position is 65040 and the interpreter
entry is 28674. Both private descriptions can be released.

The [owner check](#checking-the-current-load-owners) now derives
each current version list from the private readers. The numeric
rows supply only the versions expected at admission. Closing the
readers after ticket 13 prevents the last zero request, staging,
offer, receipt and completion. No file read would have been needed
for those two bytes.

Before approval the [storage handoff](step-4-elf-interpreter.md#checking-the-final-storage-report)
checks two main rows and the interpreter row in order. Omitting
the zero-only row, changing the first row's flags, moving the
interpreter first or losing its current description prevents entry.
The key still names ticket 13 when ticket 14 completes. A report
with ticket 13 as its last confirmation is stale even though that
page has the expected contents.

Ticket 15 covers the [private stack](#confirming-every-stack-page)
at 61440. The caller supplies an independent observation of all
4096 bytes. Changing only the filename terminator at 65535 keeps
the current process, descriptor zero and an empty release list.
The same holds for the incomplete proposal and stale file report
even with the correct stack. Changing only the interpreter mode
from 0555 to 0755 in the final reader observation also withholds
approval. The [approved transition](#rechecking-the-prepared-entry)
releases descriptor zero.
The [procfs view](kernel/linux/boot-namespace.t) supplies the expected
384 auxiliary bytes only after startup confirmation and an access
decision. The old process left by a failed stack comparison cannot
read those bytes using the proposed successor's grant.

The native compiler rejected equality on an optional page. The
caller now checks for a present offer and compares its full tuple.
All [four cases](tools/device-tree/README.md#check-entry-from-private-reads)
and [five approval controls](tools/device-tree/README.md#check-approval-after-loading)
passed both interpreter modes and hosted x86-64 at `-O0` and `-O2`
under 512 MiB with swap disabled. I reviewed delivery, failed
commit and visibility as high risk. The cases use simulated owner
reports throughout.

The separate [mounted table comparison](step-4-elf-interpreter.md#placing-both-mounted-files)
decodes actual fields from synthetic read-only data. Those tables
cannot support entry. Generating the numeric rows and owner decisions
from a live source remains open.

### Rechecking all three file pages before entry

The [paired reader comparison](tools/device-tree/README.md#check-entry-from-private-reads)
now uses the [private image owner](step-4-elf-interpreter.md#checking-every-private-page-at-handoff)
for both the original proposal and the final entry check. Three
4096-byte slots hold the main text, a zero-only segment and the
interpreter text. The observations come from the fixed text and
padding, independently of the page offers.

The [entry decision](kernel/arch/x86_64/startup/exec.t) rejected a
changed first byte on the main page, changed final padding on the
zero-only page and swapped main pages. Reporting ticket 13 for the
interpreter page also failed with a correct final receipt for 14.
Both tickets leave exactly the same bytes. The last ticket must
match on the page itself and in the receipt.

With the correct stack observation, changing just the earlier main
page still left the original process visible and descriptor zero
marked. The release list stayed empty and the proposed successor's
auxiliary data remained unavailable. The matching controls still
released descriptor zero and returned the expected auxiliary bytes
after confirmation.

Delivery, storage and publication passed both interpreter modes,
hosted x86-64 builds, manifests and exact results at `-O0` and `-O2`
under 512 MiB without swap and 60 seconds per invocation. In the
separate `ExecRanges.test_failed` case both interpreter results and
all `-O0` checks passed. The bounded runner then reported signal 15
for its direct child before confirming the optimized build. The cause
and `-O2` result for that case remain open. No live process changed.

### Checking the current load owners

[TK-DEC-594](design/exec-input.md#tk-x64-exec-readers-001) connects
the [copy](kernel/arch/x86_64/startup/exec.t) and original decisions
to the current reader keys. The [three comparisons](tools/device-tree/README.md#check-the-current-load-owners)
use source generation 7 and proposed generation 8. The direct case
selects object 8 at description 41. The pair adds object 5 at
description 42. A changed thread, a filename with an extra slash
or a mode change can leave those numbers intact. In each case the
result withholds both process identities and all file versions.
Removing both interpreter keys still disagrees with a two-file
admission. Reusing the main description for the interpreter fails
even with corresponding version numbers.

The interpreter rejected a packaged type containing the request
union. Naming the request directly in the parameter pattern preserved
the existing interface. The first caller also needed typed lists
for embedded pathnames and a distinct name for the direct decision.
All three corrected comparisons passed both interpreter paths and
hosted x86-64 at `-O0` and `-O2` under 512 MiB with swap disabled.
I reviewed selection and stale observations as high risk. The cases
assume the owner actually holds the stated files and decisions.

### Rechecking the prepared entry

[TK-DEC-583](design/exec-input.md#tk-x64-exec-loaded-001) compares
the [whole entry](kernel/arch/x86_64/startup/exec.t) once more before
forwarding an independent approval to the [descriptor owner](kernel/vfs/descriptors.t).
The key names the source, main object 8, description 41, length
32768 and proposed generation 8. It stays the same in three of
the [rejection cases](tools/device-tree/test_loaded_commit.py).

| Changed observation | What the comparison catches |
| --- | --- |
| Last supplied random byte | Payload contents differ at the same address. |
| Effective group ID | Auxiliary bytes differ while the key still matches. |
| Interpreter entry 28675 instead of 28674 | The initial position changes while all 384 auxiliary bytes still agree. |

With the original proposal, the decision releases descriptor zero
and waits for startup. Only a confirmed successor and a separate
positive procfs check yield the expected 384 bytes. Refusing the
changed payload, changed vector or lost interpreter preserves the
old process and marked descriptor with no releases. The independent
owner approval is required even for identical entries.

The [five comparisons](tools/device-tree/README.md#check-approval-after-loading)
and four previous entry and commit controls passed both interpreter
modes and hosted x86-64 at `-O0` and `-O2` under 512 MiB with swap
disabled. I reviewed identity, stale observations, approval and
disclosure as high risk. The calculations use synthetic inputs.
No live descriptor, process or procfs file was accessed.

### Confirming every stack page

[TK-DEC-593](design/exec-input.md#tk-x64-exec-stack-001) takes a
prepared entry through [stack construction](kernel/arch/x86_64/startup/exec.t).
For the [three-page case](tools/device-tree/test_stack_load.py)
the adjustment is 8191 and the entry position is 56848. The
owner supplies tickets 71 through 73 for pages beginning at
53248, 57344 and 61440. Two tickets cannot begin the operation.
The [independent page calculation](step-4-elf-interpreter.md#constructing-initial-stack-pages)
supplies the observations, including the blank middle page.

The original unadjusted entry has the same descriptor key.
Substituting it during a request, preparation, offer, reply or
approval fails. No page can be skipped, duplicated or confirmed
with changed contents. A missing final holding report or missing
independent approval withholds the descriptor decision.

All [four cases](tools/device-tree/README.md#check-stack-confirmation-and-approval)
passed both interpreter modes and hosted x86-64 at `-O0` and `-O2`
under 512 MiB with swap disabled. I reviewed ticket reuse, stale
entries and early approval as high risk. The owner reports remain
synthetic. Live storage and release obligations are still open.

### Rechecking the stack at approval

[TK-DEC-634](design/exec-input.md#tk-x64-exec-stack-handoff-001)
requires the [stack owner](kernel/arch/x86_64/startup/exec.t) to
check the page budget before issuing a ticket. It keeps each confirmed
key and page through the final decision. Approval requires the current
entry, last key, complete page observations and independent decision.

The [three-page comparison](tools/device-tree/README.md#check-stack-confirmation-and-approval)
refused two slots even with all three tickets. Supplying 2⁶⁴ slots
still requested only the first page. With the correct last key the
owner rejected incomplete, duplicate, reordered and extra pages,
changed keys and short or long observations. Changing only the
argument count at offset 3600, the first padding byte, the last byte
of the alignment gap or the filename terminator prevented approval.

The [two-reader comparison](tools/device-tree/README.md#check-entry-from-private-reads)
confirmed all three file pages and one stack page. A changed filename
terminator at handoff then prevented the descriptor transition. The
original process and marked descriptor remained visible. No reference
was dropped and the proposed successor's auxiliary bytes stayed
unavailable. The unchanged stack still permitted the transition.

Direct equality of the nested page lists passed both interpreters.
The compiler declined it at `-O0`. The current comparison consumes
one reported row per confirmed page, compares the full key and bytes
and requires an empty remainder. All six stack cases and the
publication case passed both interpreter modes, hosted x86-64 builds,
manifests and exact results at `-O0` and `-O2` under 512 MiB without
swap and 60 seconds per invocation. These synthetic lists leave
frame ownership, installation, erasure and live execution open.

### Sharing file and stack capacity

[TK-DEC-636](design/exec-input.md#tk-x64-exec-stack-supply-001)
connects the [remaining file capacity](step-4-elf-interpreter.md#passing-the-remaining-capacity-to-the-stack)
to the x86-64 stack. The [paired readers](tools/device-tree/README.md#check-entry-from-private-reads)
start with four slots and tickets 11 through 15. Two main pages and
one interpreter page use three slots. The interpreter's zero fill
uses ticket 14 on its existing page. That leaves one 4096-byte slot
and ticket 15 for the stack at 61440, for lifetime 31 and generation 8.

The stack takes this remainder from the completed image and compares
it with a fresh delivery at approval. Changing the first main byte
withholds the remainder. Reporting ticket 14 as available after the
stack was confirmed leaves the original process and marked descriptor
in place, with no drops and no successor auxiliary bytes. The
[three-page stack](tools/device-tree/README.md#check-stack-confirmation-and-approval)
also refused an absent or exhausted supply, a different lifetime,
generation or width, and changes to any of the six fields at approval.
Even an increase in the ticket limit or slot count failed.

All seven stack cases and the delivery, storage and publication cases
passed both interpreter modes, hosted x86-64 builds, manifests and
exact results at `-O0` and `-O2` under 512 MiB without swap and 60
seconds per invocation. The revised `ExecRanges.test_failed` also
checked that closing the readers withdraws the supply. Both interpreter
results and all `-O0` checks passed. The bounded runner reported
signal 15 for its direct child before confirming the `-O2` build.
The cause and optimized result remain open. These synthetic checks
leave live allocation, serialization and publication unverified.

### Carrying the file delivery through every stack operation

[TK-DEC-638](design/exec-input.md#tk-x64-exec-stack-plan-001)
moves the choice of entry and remaining supply into the
[x86-64 startup module](kernel/arch/x86_64/startup/exec.t). It takes
one file delivery and prepares a stack plan with the copied request
and current machine report. Every operation requires a current plan.
The independent page report now supplies the last key and page
observations. The plan carries the grant throughout.

The [three-page comparison](tools/device-tree/README.md#check-stack-confirmation-and-approval)
changed the usable lower bound from 56848 to 56847 in one plan and
increased the slot count from three to four in another. Both passed
the complete entry comparison and started with the same ticket 71
at 53248. Switching plans after the first page withheld the request,
staging decision, offered bytes and confirmation for the middle page.
Switching only at the end withheld approval. The unchanged plan
completed all three pages and passed approval.

The [paired readers](tools/device-tree/README.md#check-entry-from-private-reads)
supplied the original and current file deliveries. A changed first
main byte or a lost interpreter decision withheld the stack ticket.
An earlier first ticket of 14 still gave the same descriptor key.
It could neither continue the pending stack nor authorize descriptor
release. The matching plan admitted ticket 15 and the expected
auxiliary bytes became available after startup confirmation.

The directory interpreter initially rejected a tuple parameter
containing the entry union. Binding its fields separately preserved
the comparison. All eight stack cases, the paired storage and
publication cases and the five [descriptor and procfs controls](tools/device-tree/test_loaded_commit.py)
passed the two interpreter paths, hosted x86-64
builds, manifests and exact results at `-O0` and `-O2` under 512 MiB
without swap and 60 seconds per invocation. These synthetic checks
cannot establish live ownership, protection or serialization.

### Binding the file layout to the stack

[TK-DEC-642](design/exec-input.md#tk-x64-exec-stack-layout-001)
preserves the [ordered file versions and segments](design/elf-placement.md#tk-linux-elf-image-layout-001)
with the stack plan. The file owner checks the rows against placement
and reuses the same comparison for the stack. Each attachment uses a
compact list with one row per segment, including zero-only segments.

The [three-page stack case](tools/device-tree/README.md#check-stack-confirmation-and-approval)
changed the interpreter size from 4096 to 4097 in one plan and the
first segment's flags from 4 to 6 in another. These inputs model two
different deliveries at the stack boundary. Both produced the same
entry and first stack key. Neither could continue the original
operation, confirm a page or approve the stack. Missing lists blocked
admission. Missing, extra or exchanged rows blocked approval.

The [direct image](tools/device-tree/README.md#check-every-private-image-page)
returned one version and one segment on success. A pending piece,
outstanding confirmation, stale owner, wrong ticket or changed
earlier page withheld both lists. The [paired load](tools/device-tree/README.md#check-entry-from-private-reads)
returned both versions and all three segments. Changing only the
header flags between delivery and stack approval left the descriptor
key unchanged. Approval failed, the original process and marked
descriptor survived, and the successor's auxiliary bytes stayed
unavailable.

Nine stack, six file image and four paired cases passed, as did
the [request and descriptor cases](tools/device-tree/test_exec_image.py)
with the smaller module selection. All used both interpreter paths
and hosted x86-64 builds, manifests and exact results at `-O0` and
`-O2` under 512 MiB without swap and 60 seconds per invocation.
The [seven-window input check](tools/device-tree/README.md#compare-the-seven-window-inputs-and-expected-answer)
gave SHA-256 `c07d10a1e1e86516e78e2a7b749f3e8e283cbdfad025f9eb58a4edccb83802c6`.
That source comparison leaves its optimized build unverified.
These cases do not establish physical ownership or installation.

### Retaining the original file reservation

[TK-DEC-645](design/elf-placement.md#tk-linux-elf-image-storage-001)
keeps the first confirmed file ticket and the number of occupied
file slots with the [stack plan](design/exec-input.md#tk-x64-exec-stack-layout-001).
The [direct comparison](tools/device-tree/test_elf_image.py) retained
ticket 21 and two slots after four pieces. Pending, stale and altered
observations supplied no reservation. The [split ext4 read](tools/device-tree/test_ext4_private_pages.py)
retained ticket 7 and two slots even though the last ticket was 10
and no spare slot remained.

The [stack comparison](tools/device-tree/README.md#check-stack-confirmation-and-approval)
kept the first stack ticket at 71. A second reservation starting at
62 instead of 63 produced the same entry and stack keys. It could
start separately but could not continue the original construction
or approve its result. The stack rejected missing, zero, mismatched
and insufficient reservations. The four-ticket boundary for four
slots checks a necessary condition at this interface. The file owner
still checks the actual number of pieces and every byte.

The [paired readers](tools/device-tree/README.md#check-entry-from-private-reads)
delivered first ticket 11 and three file slots. Publication retained
the fourth slot for the stack. Six image, four stack, one split ext4
and two paired entry comparisons passed in both interpreter modes
and the hosted x86-64 builds at `-O0` and `-O2`, including manifests
and exact results. The runner used 512 MiB with swap disabled and
60 seconds per tool invocation. Actual slot allocation remains open.

### Checking access before descriptor approval

[TK-DEC-644](design/exec-input.md#tk-x64-exec-stack-access-001)
requires a separate access report with the current [stack observations](kernel/arch/x86_64/startup/exec.t).
The [three-page comparison](tools/device-tree/README.md#check-stack-confirmation-and-approval)
withheld the [requested ranges](step-4-elf-interpreter.md#computing-the-requested-access-at-entry)
until the last confirmation. It then returned the header, two text
pages, the adjacent interpreter and the occupied stack as four
distinct ranges. A changed layout withheld every range. Supplying
an empty report in that case could not authorize replacement.

Both interpreters accepted equality of lists of five-field tuples
containing integers and Booleans. The hosted compiler rejected that
comparison at `-O0`. The current code checks each row in order and
requires the two lists to end together. It rejected missing, extra
and exchanged ranges, a shorter file or stack range, writable
headers, a non-executable interpreter and changed stack permissions.

The [paired entry case](tools/device-tree/README.md#check-entry-from-private-reads)
confirmed separate ranges for the read-only header, zero-filled
text, interpreter and writable stack. Changing only the reported
stack execute bit withheld approval. The descriptor owner returned
`OwnerMismatch`, kept the original process and descriptor zero,
released nothing and exposed no successor auxiliary bytes.

All ten stack and four paired entry cases passed in both interpreter
modes and the hosted x86-64 builds at `-O0` and `-O2`, including
manifest and exact result checks. The two request and descriptor
controls and five earlier loaded-entry cases also passed. The runner
limited each group to 512 MiB with swap disabled and each tool
invocation to 60 seconds. These synthetic lists leave hardware
permissions and live installation in the VM unverified.

### Checking the slots behind each range

[TK-DEC-646](design/elf-placement.md#tk-linux-elf-image-backing-001)
checks the logical slots reported by the storage owner at
[descriptor approval](design/exec-input.md#tk-x64-exec-stack-access-001).
The [policy](kernel/policy/elf-loads.t) advances through the
confirmed file and stack slots in construction order. Splitting a
range consumes successive slots. Gaps consume none. When the file
and stack counts change in opposite directions, the total stays
the same but the transition between them fails.

The [numeric comparison](tools/device-tree/README.md#check-image-access-ranges)
covered four file slots and three stack slots in either four or
six runs. It rejected stale reservations, skipped and repeated
slots, a partial page, changed rights, an incomplete stack and
a run spanning two adjacent executable segments. A separate case
covered 2^34 file slots at 16 KiB per page and a lower stack
address using two runs.

Both interpreters accepted nested observation rows. The hosted
compiler rejected the list classifier at `-O0`. The current row
keeps the same nine fields in a flat tuple. The first stack
fixture also repeated a name from the shared input. Renaming
the local one-run control resolved that interpreter error.

The [stack checks](tools/device-tree/README.md#check-stack-confirmation-and-approval)
accepted one or two runs for the three stack pages. Changing only
the [paired reader](tools/device-tree/README.md#check-entry-from-private-reads)
stack slot from three to two reused the interpreter slot. The
accurate permissions and matching bytes could not override this
error. Approval returned `None`. The process and descriptor zero
survived without releases or successor auxiliary bytes.

All four access, twelve stack and four paired reader cases passed
both interpreter modes, hosted x86-64 builds, manifests and exact
results at `-O0` and `-O2`. The bound was 512 MiB without swap and
60 seconds per tool invocation. These synthetic observations leave
actual frame identity, guard enforcement and installation unverified.

### Confirming the slot of each page

[TK-DEC-647](design/elf-placement.md#tk-linux-elf-image-slot-001)
requires the storage owner to report the reservation and slot
before the [file owner](kernel/policy/elf-loads.t) or
[stack owner](kernel/arch/x86_64/startup/exec.t) can accept a
page. A slot identifies the destination. A ticket identifies
one piece. The page key carries the first ticket for that page.

In the [direct file case](tools/device-tree/README.md#check-every-private-image-page),
two reads and a zero fill all used slot zero under ticket 21.
The next page used slot one. Its page key started with ticket
24 but the reservation still started with ticket 21. Substituting
24 for 21 discarded the image even with an accurate page reply.

In the [stack comparison](tools/device-tree/README.md#check-stack-confirmation-and-approval)
four file pages left slots four, five and six for the stack.
The stack tickets were 71 through 73. Using ticket 71 to identify
the reservation instead of the original 63 failed. Reusing the
last file slot or skipping a stack slot also failed with unchanged
keys and bytes. A different plan withheld the slot observation.

The [paired reader case](tools/device-tree/README.md#check-entry-from-private-reads)
used slots zero, one, two and two for tickets 11 through 14. The
stack required slot three with ticket 15. The last file confirmation
failed when it named the stack slot. The stack confirmation failed
when it named the interpreter slot. The independent final comparison
still rejected slot reuse after all page confirmations were correct.

The [synthetic ext4 reader](tools/device-tree/test_ext4_private_pages.py)
used slot zero for two reads and the following eight-byte fill.
The four-byte fill on the next page used slot one. Both reports
identified the same reservation beginning at ticket seven.

All 33 comparisons passed in both interpreter modes and the hosted
x86-64 builds at `-O0` and `-O2`, including manifests and exact
results. These covered seven image, thirteen stack, four paired
reader, one ext4, two standalone page, four access and two request
and descriptor cases. The limit was 512 MiB with swap disabled
and 60 seconds per tool invocation. The fixtures supply logical
slot observations. Binding slots to independently verified live
frames and retiring them still require provider evidence.

The [seven-window comparison](tools/device-tree/README.md#compare-the-seven-window-inputs-and-expected-answer)
gave input SHA-256 `34cbdee94e9d35fd1aedf187ff8c9905f543fcbc654bcc5c2f3c6cf4335e8c4c`.
The 32,727-byte caller and expected output digest were unchanged.
This source check leaves execution of that combined case unverified.

### Writing and checking a private slot

[TK-DEC-648](design/elf-placement.md#tk-linux-elf-slot-bytes-001)
adds a [Topal storage action](kernel/memory/image-slots.t) over an
exclusive ordinary byte region. The [compiler test](tools/toolchain-gate-builder/tests/image_slots.rs)
rebuilds the object and compares the complete certificate, source,
LLVM and object before linking a [data-only x86-64 caller](tools/toolchain-gate-builder/tests/x86_64/image_slots.c).
It also checks the linked immutable data before running the caller.
The test uses fixed arrays in an ordinary process. Its temporary
directory holds both builds and the executable only for this check.

The caller compared the entire array after every call, including
surrounding bytes and the unaligned header. **2,206 calls succeeded
and 58 were refused** as expected. Refusals preserved the whole array.

- A 128-byte file page retained slot zero across tickets 21, 22
  and 23. The third ticket advanced without changing any page byte.
- A 4,096-byte stack page in slot three kept reservation ticket 11
  and page ticket 15. All 512 words matched after verification.
  Changing any identity field, width or ticket prevented comparison
  and erasure.
- A write interrupted after eight bytes could neither publish a
  comparison nor advance the ticket. Erasure cleared all payload and
  header bytes. A dirty header and unexpected old bytes failed
  separately. The test also covered invalid extents, misalignment,
  a non-power-of-two width and the smallest supported page.

The native profile requires ordinary Boolean decisions and a
statically positive divisor. The final implementation uses helpers
and derives width from the last byte index. The earlier attempts
stopped at source or interval checking before linking the caller.
The two accepted builds matched at object SHA-256
`79387e08cfa627d6abd0c9d48c1f274fdb8e8ef9bb11d2d3c66619b43dba3aba`.
The compiler bounded source allocation at 54,264 bytes and the
object call path at 2,400 bytes. These bounds exclude a live
owner's separate caller obligations.

To reproduce on x86-64 with the pinned compiler tools, select
`private_slot_bytes` in the `image_slots` integration test of
`topal-kernel-toolchain-gate-builder`. Use the repository wrapper
with the approved 1,455 MiB budget and swap disabled. The run used
locked offline Cargo with one job, a 16 MiB Rust thread stack,
incremental compilation off, debug info off and 1,024 codegen units
in both dev and test profiles.

The caller supplies synthetic offers and bytes. A live owner must
still bind them to the loader, retain distinct private frames, keep
the loans exclusive, retire all temporary storage and establish the
final mappings. This test neither boots a kernel nor exercises
application memory.

### Preparing words from file and stack offers

[TK-DEC-649](design/elf-placement.md#tk-linux-elf-slot-words-001)
connects the [file owner](kernel/policy/elf-loads.t) and
[x86-64 stack builder](kernel/arch/x86_64/startup/exec.t) to the
input format of the [storage action](#writing-and-checking-a-private-slot).
The file owner now retains the original page during an update. Once
it has checked a fresh page for zeros, it can supply zero prior words
directly. A continued page still needs every earlier byte. Packing
steps through the page eight bytes at a time so the accumulator need
not carry an entire shrinking page on every byte.

The [comparisons](tools/device-tree/README.md#check-storage-words-from-current-offers)
use independent little-endian conversions. In the 128-byte case,
the second read starts at offset 68. Its first changed word starts at
64 and must retain the four earlier bytes. A zero fill on the next
page changes the slot and the page ticket together. The paired file
case covers 2,048 word triples over four offers. The three stack
pages cover another 1,536, including the zero alignment page.
Expired owners and missing offers must withhold both the shared
inputs and every word. The maximum unsigned word is preserved. A
single byte of 256 or a generation of 2^64 is refused.

An unoptimized joint build of the Rust tools exhausted the directory
interpreter stack in both a new case and an existing control.
The [separate tool builds](tools/device-tree/README.md#build-the-tools-for-paired-ext4-reads)
retain development assertions. The hosted compiler rejected the
first nested optional result. The revised pair returns optional
shared facts and an ordered word list. An old missing-value name in
one branch failed interpretation and was corrected.

All nine final comparisons passed both interpreter modes, the
hosted x86-64 builds, manifests and results at `-O0` and `-O2`.
The 512 MiB limit, disabled swap and 60-second timeout per invocation
were unchanged. The five small file cases took 42 seconds together.
The three stack cases took 57 seconds, down from 106 with a byte
at a time in the accumulator. The paired reader case took 90 seconds,
down from 131 when the encoder also packed each known zero prior
word from individual bytes. These timings describe the complete
test runs on this host. They establish no production throughput.
The outputs are requests for storage, and cannot confirm a write.

### Passing the file offers to two storage slots

The [integration test](tools/toolchain-gate-builder/tests/image_slots.rs)
evaluates a [fixed file request](tools/toolchain-gate-builder/tests/x86_64/slot-offers.t)
with just the [file policy](kernel/policy/elf-loads.t) in its library
root. The interpreter returns four typed transfers. The test checks
the tuple and list lengths, requires exact unsigned conversion of
each integer and passes 1,792 bytes of numeric input through a pipe.
The [x86-64 caller](tools/toolchain-gate-builder/tests/x86_64/image_slots.c)
checks the identities and offsets. The operation order is fixed in
the caller. No transfer can select a program or an operation.

The compiled [Topal storage action](kernel/memory/image-slots.t)
wrote two distinct 128-byte page arrays with separate owner identities
and generations. The first held two reads and a zero fill. The
second held the next zero fill. All four 128-byte observations
matched the independent expected pages in Rust. After both pages
were present, the caller compared all 32 words again, rejected
crossed page identities even with matching word values, then erased
each slot and checked that it could no longer be compared.

Both `private_slot_bytes` and `loader_to_private_slots` passed as
separate exact selections in the [same test target](#writing-and-checking-a-private-slot).
Use the same bounded settings with Rust optimization level 2 for
both dev and test so the in-process interpreter uses the hosted
comparison profile. The original 2,206 successes and 58 refusals
still matched. The new comparison required 260 successes and four
refusals. Both reproduced the same storage object and bounds.

This first version used independent expected confirmations to
advance the loader. The [updated comparison](#returning-the-stored-bytes-to-the-loader)
now supplies observations of the arrays instead.

### Reading complete storage receipts

[TK-DEC-650](design/elf-placement.md#tk-linux-elf-slot-receipt-001)
reads the owner's complete header and page. The [file
test](tools/device-tree/test_elf_image.py) uses four observations.
Tickets 22 and 23 leave identical bytes in slot zero. Substituting
one observation for the other failed at the piece check and using
22 at final handoff withheld the proposal. Missing or reordered
pages, a changed reservation and an incomplete second record could
not deliver the image. Both interpreter modes passed. The bounded
runner then reported signal 15 for its direct child before confirming
the first compiled build of `ElfImage.test_storage_receipts`. The
cause and both compiled results remain open. The remaining cases
in that invocation did not start.

The independent eight-byte boundary case accepted the maximum
unsigned ticket and returned all eight high-valued octets. It
withheld both facts and data for a wrapping end, misaligned base,
wrong progress or inconsistent ticket order. The [stack
test](tools/device-tree/test_stack_load.py) confirmed three 4,096-byte
records in slots 4 through 6. Changing the first page's current
ticket alone failed. A stale plan, wrong slot, partial verification,
changed padding and a short top page also failed.

The boundary, stack receipt and stack slot cases passed both
interpreter modes and both hosted x86-64 builds, manifests and
exact results at `-O0` and `-O2`. These [synthetic observations](tools/device-tree/README.md#check-complete-slot-observations)
use the existing 512 MiB budget without swap and 60 seconds per
invocation. They cannot establish that a live owner read its backing.

### Returning the stored bytes to the loader

The [fixed Topal request](tools/toolchain-gate-builder/tests/x86_64/slot-offers.t)
now gets the first transfer with empty application input. After each
of the first three transfers the [test](tools/toolchain-gate-builder/tests/image_slots.rs)
reads the complete 192-byte record from the [array owner](tools/toolchain-gate-builder/tests/x86_64/image_slots.c).
It compares that record with independent expected bytes in Rust.
It then passes the observed records to the interpreter as application
input, with three decimal digits per byte. Only the pure loader
decisions are recomputed. The owner performs each transfer once.
The loader uses each of the first two observations of slot zero as
the prior contents for the next update to that same page.

After transfer four, the owner compares both slots again and supplies
two separate observations before erasure. The [receipt reader](#reading-complete-storage-receipts)
checks all four transfers. The complete handoff uses the last two
observations and the expected segment layout. Only then did the
loader return storage `(31, 8, 21, 2)`. Replacing the third record
with the second withheld transfer four. Changing the fourth slot
index, omitting the last inventory record, changing the first page's
padding or reversing the inventory withheld delivery.

The interpreter rejected nested decisions and a three-operand helper
before the array caller started. Splitting decisions and packaging
the helper input resolved both. With the [same bounded profiles](#passing-the-file-offers-to-two-storage-slots)
both exact tests passed. The 260 accepted and four refused storage
calls, 2,206 accepted and 58 refused controls, object digest and both
resource bounds remained unchanged. The loader runs in the hosted
interpreter. The compiled action runs on ordinary x86-64 arrays.
This gives no compiled result for the interrupted file comparison.
The [six-slot case](#sharing-six-slots-between-two-readers-and-the-stack)
extends this exchange to full-size pages. Live frame ownership,
installation, permissions and application entry remain open.

### Reading the stack inventory at approval

[TK-DEC-651](design/exec-input.md#tk-x64-exec-stack-handoff-001)
checks the exact record count from the occupied interval. The
[entry module](kernel/arch/x86_64/startup/exec.t) starts at the
confirmed file page count and the first stack ticket. Each new
record must name the same reservation, next slot, page and ticket.
The [three-page comparison](tools/device-tree/test_stack_load.py)
rejected a changed middle slot, owner, reservation, base, either
ticket and incomplete verification. A duplicate, reordered, short
or extra inventory also returned no pages. With the correct header,
changing the last byte of the alignment page produced three observed
pages and withheld descriptor approval. The unchanged stack still
needed the independent last key and grant.

Both interpreters handled the first implementation. The compiler
rejected the optional list as a fold state. Keeping a validity flag
beside the accumulated rows preserves the complete rejection on
failure. The inventory, receipt and backing cases then passed both
interpreter modes and both x86-64 builds, manifests and results at
`-O0` and `-O2` under the [hosted bounds](tools/device-tree/README.md#check-complete-slot-observations).
These cases use synthetic records.

### Sharing six slots between two readers and the stack

The original [paired request](tools/toolchain-gate-builder/tests/x86_64/paired-slots.t)
uses synthetic immutable readers for a program and interpreter.
The [test](tools/toolchain-gate-builder/tests/x86_64/paired_slots.rs)
initially gave the interpreter seven fixed modules in an otherwise
empty library root. The [frame comparison](#holding-six-pages-in-the-allocator-model)
adds an eighth module and the [inactive space check](#reading-the-inactive-space-before-descriptor-approval)
adds a ninth. The [provider proposals](#receiving-page-proposals-from-the-provider)
use a tenth module for the final handoff.
The [array owner](tools/toolchain-gate-builder/tests/x86_64/image_slots.c)
uses the same [compiled action](kernel/memory/image-slots.t) as the
small file case. Every transfer has eight facts and 512 word triples.
Every observation has a 64-byte header and a 4,096-byte page.

| Transfer | Slot | Page base | Expected contents |
| --- | --- | --- | --- |
| 11 | 0 | 12288 | Two observations of 128 and 104 bytes from the main reader |
| 12 | 1 | 20480 | Zero-filled main segment |
| 13, 14 | 2 | 28672 | Two bytes from the interpreter followed by a zero fill on the same page |
| 15 | 3 | 53248 | Argument and environment pointers, auxiliary values, synthetic entropy and platform string |
| 16 | 4 | 57344 | Alignment space |
| 17 | 5 | 61440 | Copied argument, environment and filename bytes |

Rust constructs the expected header and payload independently.
Only the observed bytes enter the next loader decision. The test
passes one signed decimal row per record to `std parse integer-rows`.
A negative number counts consecutive observed zeros. The request
checks the expanded size of each row. Neither the records nor the
temporary executable enter version control.

The owner supplies a new inventory of all three file slots before
each stack transfer and again before approval. The fourth file piece
uses the prior observed page with ticket 13. Only the current ticket
advances to 14. The first stack page uses slot 3 and ticket 15.
The last decision requires a separate complete read of the stack as
well as the independent access, backing and descriptor observations.

All 22 observed records matched. The loader supplied the expected
descriptor decision for object 8 at description 41 and successor
generation 8. After retirement, two separate comparisons changed
copies of the observations. Reporting the interpreter page at
ticket 13 in the last file inventory withheld approval even with
identical bytes. Changing the final byte of the otherwise blank
alignment page in the stack inventory also withheld approval.
The action accepted 21,511 calls. It refused 15 crossed comparisons
and six comparisons after erasure. The owner checked the full
arrays and surrounding bytes after every call.

The initial caller named an unused direct library. The interpreter
reported that library unavailable. The startup module already
selects the x86-64 auxiliary module. Removing the extra declaration
let the first request produce all 512 words.

The exact `paired_slots::paired_file_and_stack` selection in the
`image_slots` integration target passed in 488 seconds under the
[same bounded Cargo profile](#passing-the-file-offers-to-two-storage-slots).
That time includes recomputing the pure loader state from the
observations for each decision. Both earlier exact tests passed
again with their original counts. All three reproduced the same
storage object, allocation and stack bounds. The file readers,
access reports and approval decision are synthetic. The test
changes no live descriptors and qualifies no physical allocation,
mapping, privilege transition or application execution.

### Comparing retained frame bindings

The [portable check](kernel/memory/image-frames.t) compares the
first assignment with a current storage record and an independent
page read. The [small cases](tools/device-tree/README.md#check-the-frame-observations)
use eight-byte pages. One pair has identical payloads. The second
page was first assigned at ticket 13 and last written at 14.
The comparison preserved both records, including the later ticket,
and the file inventory accepted two pages. A duplicate grant,
stale provider, changed key, bad progress, missing or surplus row
or incomplete second read left no inventory. The highest unsigned
64-bit identity worked. Zero and the next integer above the limit
failed for either identity.

The first hosted build required an explicit selection of the
policy library. The caller now also passes the result through
the file inventory reader. A second build identified the natural
slot count inside a tuple of integers. The check now widens the
count before constructing the key. Both interpreter modes and
both hosted builds at `-O0` and `-O2` agreed on the results and the
two manifests matched their inputs. These fixtures hold no frames.

### Holding six pages in the allocator model

The [owner](tools/toolchain-gate-builder/tests/x86_64/image_frames.rs)
uses the [frame allocator](../src/topal-semantics/src/systems_frames.rs)
and [mapping model](../src/topal-semantics/src/systems_mapping.rs).
The synthetic description alternates usable and reserved pages.
The owner reserves all six pages before the first transfer. Each
extent goes into its own read-write, non-executable mapping.
The owner initializes and checks all 4,096 bytes. Only the test
assertions see the mathematical frame indices. The first comparison
used provider 73 and grants 101 through 106. The [current comparison](#receiving-page-proposals-from-the-provider)
uses nonconsecutive grants.

The [exchange](tools/toolchain-gate-builder/tests/x86_64/paired_slots.rs)
uses each word offer twice. The model checks all offsets and
previous bytes before storing the new words. The compiled action
uses the existing independent arrays. The exchange compares each
mapped page with the array payload and checks the whole array
record against the separate expected layout. It retains the first
assignment from the original offer through the decision, including
the interpreter page shared by tickets 13 and 14.

The [Topal caller](tools/toolchain-gate-builder/tests/x86_64/paired-slots.t)
reads a separate row for each mapped page in the inventory. Each
row carries the eight fields of the first assignment, the current
provider and grant, the proposed target and then the page read.
The [binding comparison](kernel/memory/image-frames.t)
checks all three file pages before each stack transfer and all six
pages together before approval. Only then can the two owners check
their respective inventories. The caller constructs word triples
only for the next requested transfer.

The exact `paired_slots::frames::incomplete_reservation_releases_all_pages`
test covered one through five available frames. Every partial
reservation ended in exhaustion. The owner cleared and checked
each mapped page, recovered the original extent on unmap,
released it and completed the allocator.

With six usable frames, `paired_slots::paired_file_and_stack`
confirmed that a seventh allocation failed. All seven transfers,
22 array observations and the descriptor decision matched.
The owner retired all six pages after the decision. Three changes
to copies of the observations each withheld approval.

- A stale interpreter ticket retained the same page contents.
- The zero-filled segment and the blank alignment page reported
  the same grant in both the retained and current fields. Only the
  full inventory reveals this duplicate.
- Both reads of the alignment page agreed on a changed final
  byte. The original stack plan still required zero there.

The paired test took 241 seconds under the [bounded Cargo profile](#passing-the-file-offers-to-two-storage-slots).
The compiled storage action reproduced the same object and bounds.
This tests allocator ownership and byte access in the Rust reference
model. No host mappings change. A freestanding provider still has
to establish exclusive frame ownership, bind the grants, install
and check the target translations and safely retire them.

### Writing a page without a staging header

The [page action](kernel/memory/image-page.t) receives one exclusive
page and [nine facts](design/elf-placement.md#tk-linux-elf-frame-bytes-001).
It checks the retained and current provider and grant before
clearing, comparing or replacing an eight-byte word. The first
version used an ordered comparison decision. The [region closure
check](../src/topal-language/src/compiler_model/kernel_region_closure.rs)
admits that decision in the tail profile only. The bounded entry
now checks the operation limit and uses Boolean decisions.

The [test builder](tools/toolchain-gate-builder/tests/image_slots.rs)
compiled and reproduced the `image-page` instance and the existing
staging object in separate directories. It linked both with
independent hooks and checked their read-only data. The page object
had SHA-256 `da88ab69c87c2b0cf393c199d2a9abdd2e543024c08763296c4d3fc56cb9ec14`.
Its arena bound was 26,344 bytes and its stack bound was 1,136
bytes. These are object bounds. A kernel caller still needs its
own complete lifetime and resource evidence.

Both exact selections in the [bounded test target](#passing-the-file-offers-to-two-storage-slots)
passed. The [page caller](tools/toolchain-gate-builder/tests/x86_64/image_pages.c)
in `private_page_bytes` checked ten successes and 17 refusals.
It compared all six arrays and surrounding bytes after every call.
The cases included stale or missing identities, an incorrect
prior word, unsupported widths, a near-maximum offset and the
maximum unsigned word. The separate `private_slot_bytes` selection
retained the original 2,206 successes and 58 refusals. Both tests
use ordinary process memory.

### Reading the separate page at every transfer

The [paired test](tools/toolchain-gate-builder/tests/x86_64/paired_slots.rs)
passes the first and current provider and grant from the allocator
model alongside each transfer. The [staging caller](tools/toolchain-gate-builder/tests/x86_64/image_slots.c)
finishes verification before the [page caller](tools/toolchain-gate-builder/tests/x86_64/image_pages.c)
uses the second compiled object. A fresh array starts filled with
nonzero bytes. The action clears and verifies every word, checks
the whole prior page, then compares and replaces each word. The
second interpreter piece keeps its first binding and prior contents.

Each reply contains the complete 4,160-byte staging record followed
by the separate 4,096-byte page. Rust checks these against the
independently constructed layout and model mapping. The new page
read supplies the payload to the Topal binding check. The model
holds its grants until both compiled arrays have been erased and
the caller has exited successfully.

The exact `paired_slots::paired_file_and_stack` selection passed
in 243 seconds with the [same bounded Cargo profile](#passing-the-file-offers-to-two-storage-slots).
The new instance accepted 30,720 word operations. Six preparations
and retirements took 24 passes, seven transfers took 14 passes
and 22 independent reads took 22 passes, each of 512 words.
All 22 comparisons with a different grant failed without mutation.
All page reads matched. Both object identities and resource bounds
were unchanged. This establishes the byte flow through ordinary
arrays. It leaves the live binding from a physical frame to a
borrowed region and the subsequent address space transition open.

### Checking each proposed target against the frame owner

The [target comparison](kernel/memory/image-frames.t) checks the
complete readback and matches each proposed target against the
retained provider, grant and virtual interval. It produces separate
one-page runs for the [existing backing check](kernel/policy/elf-loads.t).
The [paired request](tools/toolchain-gate-builder/tests/x86_64/paired-slots.t)
derives its runs from these checks. This first version used fixed
synthetic proposals independent of the model grants returned with
the actual reads. All three contiguous stack pages must match
separately before the runs can cover the original stack range.

The [small comparison](tools/device-tree/README.md#check-the-frame-observations)
has 11 cases for a file and stack with identical bytes. A missing,
extra, reordered or mismatched target returned neither inventory
nor runs. A stale page observation or writable executable target
also returned neither. A read-only stack target preserved both
records and both runs. The separate comparison against the requested
access correctly refused that proposal.

The compiler rejected `empty?` on a list of lists and a test
function's reference to a caller binding. The source now checks
the count and the test keeps its expected access local. All 35
cases including the prior frame comparisons passed directory and
file interpretation and both hosted builds, manifests and results
at `-O0` and `-O2` under 512 MiB with swap disabled.

The [paired test](tools/toolchain-gate-builder/tests/x86_64/paired_slots.rs)
passed in 270 seconds with the [same bounded Cargo profile](#passing-the-file-offers-to-two-storage-slots).
It retained the three earlier refusals and added one where both
the recorded assignment and current read of the alignment page
reported grant 107. All grants were distinct and all bytes were
correct. The target still named grant 105, so approval was
withheld. This compares proposals only. The target has yet to
establish that actual translations give the proposed access
without exposing guards or writable aliases.

### Accounting for the complete inactive space

The [address space check](kernel/memory/image-space.t) follows
the reported virtual intervals from the minimum through the
exclusive ceiling. Every present page must match an image target
or a separately pinned page. Grant identity includes its provider.
The [small cases](tools/device-tree/README.md#check-the-inactive-application-space)
put the stack before the file in address order and require the
opposite order in the result. The pinned page has the same grant
number as the stack with a different provider. Giving both the
same provider and grant failed even when the plan and walk agreed.
Mapping the guard failed under the same conditions.

All 44 cases passed both interpreter modes and the hosted x86-64
builds, manifests and outputs at `-O0` and `-O2` under 512 MiB with
swap disabled. The compiler rejected list concatenation for this
element type. A typed fold now appends the pinned pages. A single
hole and a 16 KiB page covered a 2^62-byte domain. Work depends on
the supplied rows. The list searches can take quadratic time in
the number of present pages. This tests the completeness of a
reported walk. Actual hardware coverage and physical alias
exclusion still depend on the target provider.

### Reading the inactive space before descriptor approval

The [paired request](tools/toolchain-gate-builder/tests/x86_64/paired-slots.t)
excludes the pinned page and stack guard during placement. After the
seventh transfer the [allocator model](tools/toolchain-gate-builder/tests/x86_64/image_frames.rs)
consumes the writable owner. Its inactive state can report the space
or retire it. It has no operation to submit another transfer. The
model orders the retained page bases, assigns rights by page role
and checks a fresh read of each grant against the six final reads
from the compiled page action.

The walk covers `[4096, 65536)` in eleven intervals. Six pages belong
to the image and one to a separate provider. The four gaps include
`[36864, 53248)`, which contains the stack guard. The loader checks
the whole walk and construction identity before it passes the image
targets to the frame comparison. The [test](tools/toolchain-gate-builder/tests/x86_64/paired_slots.rs)
retains the grants until the compiled arrays have been erased. It
then drops the inactive map before clearing and returning the frames.

The paired test passed in 310 seconds with the [bounded Cargo profile](#passing-the-file-offers-to-two-storage-slots).
It rejected six altered copies after retirement. Two kept all six
pages intact. One split the last gap and placed an extra readable
page in the guard. The other reported construction 90 in place of
91. The earlier stale ticket, repeated grant, substituted grant and
incorrect alignment byte also failed. All four storage controls
passed. The walk is synthetic. Actual translations, alias exclusion
and entry into an application remain unverified.

### Checking one reservation across the final handoff

The [kernel handoff](kernel/memory/image-handoff.t) derives the walk
identity, expected frame inventory and backing comparison from the
same reservation. It checks the provider's proposed targets against
the complete inactive space, matches the retained page assignments
and verifies the requested ranges before returning either list.

The [three-page comparison](tools/device-tree/README.md#check-one-reservation-across-the-final-handoff)
uses identical bytes on every page. The stack comes first in virtual
order and last in construction order. Two file pages consume a single
requested range. One case changes both generation fields while the
actual pages still belong to the previous generation. Another moves
the file boundary by one page without changing the total. Both
failed, as did a substituted grant and a loss of execute permission
reported consistently by the proposal and the walk.

Both interpreter modes initially passed. The first hosted build
could not resolve the space check. The compiler selects modules
referenced by the application. The caller now checks the placement
exclusions and the file prefix directly too. Those controls and
all 13 handoff cases passed both interpreter modes and the hosted
builds, manifests and results at `-O0` and `-O2` under 512 MiB with
swap disabled. These comparisons use synthetic observations only.

### Receiving page proposals from the provider

The [paired request](tools/toolchain-gate-builder/tests/x86_64/paired-slots.t)
now reads each proposed page from the [model owner](tools/toolchain-gate-builder/tests/x86_64/image_frames.rs).
The owner retains a proposal on first assignment. The next piece
on the interpreter page keeps the original proposal. Provider 73
supplies grants 401, 17, 211, 32, 803 and 71 in slot order.
The [compiled array test](tools/toolchain-gate-builder/tests/x86_64/image_pages.c)
checks each binding against its own fixture. The Topal caller
has no list of grant numbers.

In this first comparison the model assigned rights by virtual address
and the walk obtained rights by slot role. The loader computes
its requested ranges from the original segments and occupied stack.
The [kernel handoff](kernel/memory/image-handoff.t) compares all three
before the file and stack decisions. The descriptor check still uses
the separate expected ranges and the completed startup plan.

The [paired test](tools/toolchain-gate-builder/tests/x86_64/paired_slots.rs)
passed in 336 seconds under the [bounded Cargo profile](#passing-the-file-offers-to-two-storage-slots).
It rejected all seven altered reports. In the new case the proposal
and walk both removed execute permission from the interpreter page
while every byte and grant stayed correct. This first fixture used
a window whose rounded bounds exactly matched the occupied pages.
It did not establish the bounds for larger windows.

### Using only the confirmed stack pages

The [startup adapter](kernel/arch/x86_64/startup/exec.t) now exposes
`stack-requirements` only for a completed load with a matching
current plan. It takes the lifetime, successor generation, first
file ticket and file count from the original reservation. It counts
confirmed stack pages and derives requested ranges from the retained
segments and occupied stack. A count of reserved slots or the full
usable byte window would include spare capacity.

The [stack comparison](tools/device-tree/README.md#check-stack-confirmation-and-approval)
uses four file pages, three occupied stack pages and a second plan
with an extra page below the stack and nine available stack slots.
Both returned the same request after their own confirmations.
Changing only the window, first file ticket or unused supply withheld
the request, as did each unfinished state. The ten comparisons and
the sixteen access controls passed both interpreter modes and the
hosted builds, manifests and outputs at `-O0` and `-O2` under 512 MiB
with swap disabled.

The [paired loader](tools/toolchain-gate-builder/tests/x86_64/paired-slots.t)
checks the three file records before constructing the stack plan.
After confirmation it requests a comparison of all six observations
from the same inventory. Its guard occupies `[45056, 49152)`.
The next page is reserved and unused. Only `[53248, 65536)` is
occupied, including the blank alignment page. The final descriptor
decision still checks all runs and the separate range report.

The paired test passed in 382 seconds under the [bounded Cargo profile](#passing-the-file-offers-to-two-storage-slots).
It accepted the intact walk and rejected all seven altered reports.
The guard case preserved the empty page above the guard. All four
other storage controls passed. This checks a hosted model and
compiled storage arrays. Physical installation, exclusion of aliases
and starting the application remain open.

### Keeping the construction through startup

The [descriptor owner](kernel/vfs/descriptors.t) retains the expected
construction with the prepared change under
[TK-DEC-656](design/exec-input.md#tk-vfs-image-installation-001).
Two attempts to install object 8 at generation 8 can use constructions
90 and 91. A report for 91 cannot complete the proposal for 90.
The old executable and its marked descriptor survive a refusal.
After a successful commit the new executable stays hidden until its
own startup confirmation. A matching failure ends the image.

The [hosted comparisons](tools/device-tree/README.md#check-the-construction-through-startup)
passed 12 preparation, 24 commit and 20 startup observations in both
interpreter modes and in the builds, manifests and results at `-O0`
and `-O2`. All 12 earlier program cases and both selected static
startup controls passed under the same 512 MiB limit with swap disabled.
These cases supply the observations as data. They cannot establish
freshness, atomic adoption or startup by a live process owner.

### Applying the checked handoff to the descriptor table

The [handoff](kernel/memory/image-handoff.t) returns the construction
identity only with the verified records and runs. The updated
[three-page comparison](tools/device-tree/README.md#check-one-reservation-across-the-final-handoff)
returned identities 91 and 92 on separate attempts with identical
page data. All 12 refusals withheld the identity and both lists.
These 14 cases and the two controls passed in directory and file
interpretation and in hosted builds, manifests and results at
`-O0` and `-O2` under 512 MiB with swap disabled.

The [paired request](tools/toolchain-gate-builder/tests/x86_64/paired-slots.t)
prepares the descriptor change from the entry proposal before
confirming the stack pages. It supplies the observed identity and
the stack approval to the same decision. The [Rust comparison](tools/toolchain-gate-builder/tests/x86_64/paired_slots.rs)
checks each descriptor, both release reports and the visible image
before and after each startup receipt.

| Observation | Accepted image | Each refused image |
| --- | --- | --- |
| Released references | Descriptor 0 shares its description with 1. Descriptor 2 drops the final reference to its description. | None |
| Surviving descriptors | 1 with its original serial and flag | 0, 1 and 2 unchanged |
| After commit, a generation-only receipt and a receipt for construction 90 | Hidden at all three points | Original executable at all three points |
| After confirmation for construction 91 | Object 8 at generation 8 | Object 5 at generation 7 |
| Successor auxiliary data | All 384 bytes match the independent stack layout after seven words | Absent |

The exact `paired_slots::paired_file_and_stack` selection passed in
390 seconds under the [bounded Cargo profile](#passing-the-file-offers-to-two-storage-slots).
It checked seven transfers and the intact handoff. The seven refusals
covered an occupied guard, an old construction, changed execute rights,
an old file ticket, a repeated grant, a substituted grant and a changed
alignment page. The descriptors, startup receipts and page assignments
are synthetic. This test leaves live ownership, application execution
and delivery through the process filesystem open.

### Retaining the entry from the approved stack

Under [TK-DEC-657](design/exec-input.md#tk-x64-exec-launch-001) the
[x86-64 startup module](kernel/arch/x86_64/startup/exec.t) compares
the file prefix from delivery with the corresponding records from
the final inventory. It uses the original file count to select the
stack records and checks the whole suffix. The result carries the
program decision, construction, two initial positions and auxiliary
bytes together. It discards the transient stack contents.

The [four-file-page example](tools/device-tree/README.md#check-the-startup-values-from-a-held-inventory)
returned interpreter entry 28674 and stack position 56848. The
384 saved bytes matched the independent layout, including main entry
20481. All 18 refusals withheld the complete result. They include
a rotated entropy input, a change to the final file byte, a changed
alignment page and an extra stack record. Both interpreter modes
and hosted builds, manifests and results at `-O0` and `-O2` passed
under 512 MiB with swap disabled. This case assumes the earlier file
and frame checks. The provider still owns actual process entry.

### Publishing the saved vector with the executable

The [descriptor owner](kernel/vfs/descriptors.t) now retains the
accepted auxiliary bytes under [TK-DEC-658](design/exec-input.md#tk-vfs-image-launch-001).
It requires confirmation of the construction and both positions.
Reporting main entry 20481 instead of interpreter entry 28674 left
the image waiting. A failed receipt at stack position 56832 also
left it waiting for 56848. Only a matching failure ended the image.

The [four hosted cases](tools/device-tree/README.md#check-process-startup-and-the-saved-vector)
checked 44 observations. A refused next attempt preserved the
original 384 bytes. A successful one installed a different vector
for generation 9. The procfs comparison returned the bytes only
with current permission. The initial retry fixture reused a name
from the shared setup. Renaming that local binding fixed the
interpreter error. All four cases and the three earlier construction
cases passed both interpreter modes and the builds, manifests and
results at `-O0` and `-O2` under 512 MiB with swap disabled.
Live adoption, real access decisions and startup remain open.

### Checking the launch request from the paired loader

The [paired caller](tools/toolchain-gate-builder/tests/x86_64/paired-slots.t)
supplies the file inventory used for delivery and the complete final
handoff to [the startup module](kernel/arch/x86_64/startup/exec.t).
The module selects the stack suffix after three file pages here
and after four in the [separate comparison](#retaining-the-entry-from-the-approved-stack).
The caller now reads the auxiliary bytes from the running image.
It supplies no entry proposal when retrieving them.

The [Rust comparison](tools/toolchain-gate-builder/tests/x86_64/paired_slots.rs)
requires the five construction fields and both positions before
confirmation. It checks visibility at six points, from commit through
the matching receipt. A receipt naming only the generation, a stale
construction, the main entry and a failure at a different stack
position must all leave the executable hidden. On refusal, every
observation must show the original executable with no new request
or auxiliary bytes.

The exact `paired_slots::paired_file_and_stack` selection passed in
421 seconds under the [bounded Cargo profile](#passing-the-file-offers-to-two-storage-slots).
It confirmed seven transfers, startup at 28674 with stack position
56848 and the full 384 bytes. All seven [previous refusals](#applying-the-checked-handoff-to-the-descriptor-table)
passed. The eighth changed the first file byte in both inventory
and page read while leaving the original confirmation intact.
Despite agreeing with each other, the two observations failed to
authorize replacement. The test used copies after retirement.
It establishes no live mapping, process entry or byte delivery.

### Retaining the first assignment in Topal

The original [binding action](kernel/memory/image-binding.t) kept the
[first assignment](design/elf-placement.md#tk-linux-elf-frame-binding-001)
in a separate 72-byte region. The [extended record](#reading-the-original-permissions-from-topal)
also preserves permissions. A second piece of the same page can
change its staging ticket without changing the saved assignment.
The action checks the complete record and the current provider
and grant before comparison or retirement.

The [builder](tools/toolchain-gate-builder/tests/image_slots.rs)
reproduced the x86-64 object in a fresh directory, linked all three
actions with separate hooks and checked their read-only data.
The binding object had SHA-256
`9698e4335e78fbdbb1f1bcdd03684cc9377efb6231ad272f9ef747d713421f19`,
an arena bound of 30,048 bytes and a stack bound of 1,504 bytes.
The page and staging object identities and bounds were unchanged.

The exact `private_binding_bytes` selection passed under the
[bounded Cargo profile](#passing-the-file-offers-to-two-storage-slots).
The [caller](tools/toolchain-gate-builder/tests/x86_64/image_bindings.c)
checked nine successes and 122 refusals. It placed a nonzero byte
at each possible position before assignment and varied every saved
word before comparison and retirement. It also checked stale grants,
invalid extents, page geometry and arithmetic near the unsigned limit.
Every call preserved the expected bytes in all six arrays and their
surroundings. Both separate byte tests, the file loader and partial
reservation cleanup also passed. These checks use ordinary arrays.
They cannot establish ownership of physical frames.

### Reading the first assignment alongside each page

The [staging caller](tools/toolchain-gate-builder/tests/x86_64/image_slots.c)
now sends the first six offer fields, the page extent and both
provider observations to the [binding caller](tools/toolchain-gate-builder/tests/x86_64/image_bindings.c)
before beginning each transfer. Six offers assign a slot. The
second interpreter piece compares the existing assignment. Its
current ticket advances to 14 while the first ticket stays 13.

On each read the caller decodes the six immutable words of the
staging header and uses the [page owner's](tools/toolchain-gate-builder/tests/x86_64/image_pages.c)
current provider and grant. After a stale grant fails and the
actual grant matches, the original caller returned 72 stored bytes following the
staging record and page. The [paired test](tools/toolchain-gate-builder/tests/x86_64/paired_slots.rs)
checks each field against the allocator model, then sends the
observed assignment and page to the [Topal inventory check](kernel/memory/image-frames.t).
The caller verifies erasure of the staging record and separate page
before retiring the assignment. All model grants remain held until
the caller finishes successfully.

The exact `paired_slots::paired_file_and_stack` selection passed in
450 seconds under the [bounded Cargo profile](#passing-the-file-offers-to-two-storage-slots).
The binding action accepted 35 calls and refused 22. All 22 reads
matched the independent model. The nine refusals after retirement
included substituting the latest transfer ticket for the first
ticket in a copy of the interpreter assignment. The successful
launch decision still required the exact positions and all 384
auxiliary bytes. This checks a hosted exchange on synthetic data.
It supplies no evidence of a live frame mapping or process entry.

### Retiring slots when an offer ends early

The [withdrawal test](tools/toolchain-gate-builder/tests/x86_64/paired_slots.rs)
uses fixed synthetic offers built from the expected page bytes.
It closes the input after zero through six complete transfers,
each time at three points. It stops before the next offer, one byte
short of the final word, or with only the first provider word. The
[caller](tools/toolchain-gate-builder/tests/x86_64/image_slots.c)
must return every preceding observation in order and produce no
observation for the incomplete transfer.

The caller checks the number of reads, comparisons and erasures.
It verifies every staging record, [page](tools/toolchain-gate-builder/tests/x86_64/image_pages.c)
and [binding](tools/toolchain-gate-builder/tests/x86_64/image_bindings.c)
is clear before reporting the count and returning failure. The
test requires both this receipt and exit code 1. Three and four
completed transfers each require three retirements because the
interpreter pieces share a page. The allocator model releases its
entire reservation only after the caller has exited.

The exact `paired_slots::incomplete_transfer_retires_held_slots`
selection passed all 21 cases under the [bounded Cargo profile](#passing-the-file-offers-to-two-storage-slots).
The five storage controls passed. The [full exchange](#reading-the-first-assignment-alongside-each-page)
passed again in 435 seconds with offers from the Topal loader.
This covers short input between complete actions. It leaves
interruption during a store, concurrent access and physical frame
cleanup unverified.

### Requesting construction before the walk

The [handoff module](kernel/memory/image-handoff.t) can now
[request an inactive space](design/elf-placement.md#tk-linux-elf-construction-request-001)
before the provider reports its contents. It checks the complete
frame inventory against the file and stack split and the requested
access. The [space check](kernel/memory/image-space.t) checks
the proposed and pinned pages together for repeated grants, overlap
with other pages or guards, invalid bounds and conflicting rights.
The request preserves the slot order even when the last slot has
the lowest address. A separate walk and final inventory comparison
remain mandatory.

The [construction cases](tools/device-tree/test_image_handoff.py)
passed twice with different construction identities and refused 22
other inputs. One valid pinned page shares a grant number with an
image page from another provider. Repeating the pair failed. Every
refusal returned no owner, zero domain fields and three empty lists.
All 14 handoff cases, two controls and the [44 walk cases](tools/device-tree/test_image_space.py)
passed in both interpreter modes and in hosted x86-64 builds at
`-O0` and `-O2`, including manifest and output comparisons.

The first hosted build rejected the optional result containing three
lists. The next rejected equality on an optional owner. The module
now returns a record and explicitly matches the owner before comparing
its fields. Both modules passed lint. These observations concern
numeric requests only. They do not establish that a provider built
an address space or bound it to live frames.

### Building the inactive model from the request

The [paired caller](tools/toolchain-gate-builder/tests/x86_64/paired-slots.t)
now has a separate decision between the seventh transfer and
the final walk. It supplies the complete inventory and confirmed
access requirements to the [construction request](#requesting-construction-before-the-walk).
The [Rust comparison](tools/toolchain-gate-builder/tests/x86_64/paired_slots.rs)
requires a request without a transfer, approval or descriptor
decision. A walk cannot double as another construction request.

The [model owner](tools/toolchain-gate-builder/tests/x86_64/image_frames.rs)
checks the request against the reservation, private grants and
original proposals. It takes the bounds, pinned page and three
permission bits from the request. Each image page still refers to
the owner's mapping by slot. Reading the model walks the resulting
pages in address order and reports gaps. An independent expectation
checks the owner and all eleven intervals, including the guard and
unused stack capacity in one absent interval. The Topal loader then
checks the walk and the original frame and access evidence again.

The exact `paired_slots::paired_file_and_stack` selection passed in
547 seconds under the [bounded Cargo profile](#passing-the-file-offers-to-two-storage-slots).
The launch positions, descriptor outcomes, auxiliary bytes and
all nine refusals still matched. Two additional decisions withheld
construction on a missing interpreter execute permission and a
changed stack byte, even when both byte reads agreed. The six other
storage tests passed. This version still proposed rights using known
virtual addresses. The [later comparison](#proposing-pages-from-the-transfer-permissions)
uses the original transfer. Real translations, activation and
application entry remain open.

### Checking the inventory before construction on x86-64

The [x86-64 owner](kernel/arch/x86_64/startup/exec.t) now checks
the [inventory before construction](design/exec-input.md#tk-x64-exec-stack-access-001).
It takes the original file count from the held reservation and
compares the delivery prefix before decoding the stack records.
Every key and byte must match the held pages. Only then can it
return the counts and requested ranges for the common frame check.
The [paired test](tools/toolchain-gate-builder/tests/x86_64/paired-slots.t)
supplies the complete inventory in place of a test-only comparison
of two fixed slices. The launch comparison still runs after the walk.

The [four selected methods](tools/device-tree/test_stack_load.py)
passed both interpreter modes, hosted builds at `-O0` and `-O2`,
artifact checks and output comparisons. The new construction cases
used four file pages and three stack pages. One complete inventory
passed. Eleven others withheld all requirements, including a stale
file ticket with unchanged bytes, a changed current plan and one
changed byte on the alignment page. The ten requirements controls
and nineteen launch observations still matched.

The [bounded paired exchange](#building-the-inactive-model-from-the-request)
passed again in 538 seconds with three file pages and three stack
pages. It checked the request, independent walk and launch, two
construction refusals and nine launch refusals. These results cover
the hosted adapter and ordinary byte arrays. Live ownership, address
space activation and process execution remain open.

### Carrying requested rights with each transfer

The [file owner](kernel/policy/elf-loads.t) now takes the
[requested permissions](design/elf-placement.md#tk-linux-elf-transfer-access-001)
from the destination of the same current piece that supplies
the page bytes. The [stack owner](kernel/arch/x86_64/startup/exec.t)
returns read and write requests only for a valid current transfer.
Both owners withhold permission information alongside missing
or stale words. Storage still takes the original eight facts.

The [small file cases](tools/device-tree/test_elf_image.py)
varied the flags of one segment while retaining the same placement,
first ticket, bytes and a separate executable entry. All eight low
bit combinations, two high-bit values and both out-of-range values
matched. The [two readers](tools/device-tree/test_exec_ranges.py)
returned a read-only header page and executable text and interpreter
pages. The second interpreter piece kept the same rights during
its zero fill. All [three stack pages](tools/device-tree/test_stack_load.py)
requested read and write access, including the blank middle page.

Both interpreter modes, hosted x86-64 builds at `-O0` and `-O2`,
manifests and outputs passed the [transfer comparisons](tools/device-tree/README.md#check-storage-words-from-current-offers).
The prior word comparisons and unsigned bounds also passed.
These are requests. The provider must still check its capabilities,
retain the original rights and return an independent observation.

### Proposing pages from the transfer permissions

The [paired caller](tools/toolchain-gate-builder/tests/x86_64/paired-slots.t)
returns the [requested rights](design/elf-placement.md#tk-linux-elf-transfer-access-001)
alongside the words. The [model provider](tools/toolchain-gate-builder/tests/x86_64/image_frames.rs)
combines them with its own grant and the requested page interval.
On the first piece it checks the prior bytes before retaining the
proposal. A continuation must match that proposal before any store.
The [array caller](tools/toolchain-gate-builder/tests/image_slots.rs)
still uses the same eight storage fields and ordered word triples.

The [provider test](tools/toolchain-gate-builder/tests/x86_64/paired_slots.rs)
`paired_slots::mismatched_rights_leave_the_page_unchanged` held the
address and bytes fixed. Separate reservations produced read-only,
read/write and read/execute proposals. The model refused the other
five combinations. Three changes to the interpreter's permissions
on its second piece left the grant, proposal and bytes intact even
with a different replacement word. The original zero fill then passed.

The six earlier controls and `paired_slots::paired_file_and_stack`
passed under the [bounded Cargo profile](#passing-the-file-offers-to-two-storage-slots).
The 566-second exchange checked all seven requests against the fixed program
and stack, compared 22 reads and verified the eleven intervals of
the inactive model. Removing execute access from both interpreter
observations still failed against the original segment at construction
and launch. The two construction refusals, nine launch refusals,
descriptor changes, startup values and retirement all matched.
In this comparison Rust held the proposals. The test exercises
synthetic pages and compiled Topal array operations only.

### Reading the original permissions from Topal

The [binding action](kernel/memory/image-binding.t) keeps all three
permissions with the original grant and page in a [96-byte record](design/elf-placement.md#tk-linux-elf-frame-binding-001).
It takes fifteen inputs. The [caller](tools/toolchain-gate-builder/tests/x86_64/image_bindings.c)
checks each read against both a changed grant and a changed permission
before comparing the original request. The [reader](tools/toolchain-gate-builder/tests/x86_64/paired_slots.rs)
derives the complete proposal from the compiled record, checking the
upper bound and all seven fields against the independent Rust model.
The model still supplies the live grant observation.

The [builder](tools/toolchain-gate-builder/tests/image_slots.rs)
reproduced the object and checked its linked read-only data. Its
SHA-256 was `f2a69701cc0c199bfb81057e2b13e66b2434e83dd2230b0dddf2a89e13391ede`.
The arena bound was 30,560 bytes and the stack bound was 1,808 bytes.
Both remained within the existing per-action limits.

The exact `private_binding_bytes` selection passed 27 successful
calls and 159 refusals under the [bounded Cargo profile](#passing-the-file-offers-to-two-storage-slots).
It covered every permission combination, a sum beyond 64 bits,
the old extent and a nonzero byte at every position. Each refused
call left the complete storage and surrounding bytes unchanged.
The 21 [short inputs](#retiring-slots-when-an-offer-ends-early)
passed with the wider record. The portable action preserves exact
rights even for a request without read access. The paired provider
separately requires read access on this target.

### Retiring the original assignment on a refused transfer

The [array caller](tools/toolchain-gate-builder/tests/x86_64/image_slots.c)
now reads the complete transfer and checks the [binding](tools/toolchain-gate-builder/tests/x86_64/image_bindings.c)
before advancing the staging ticket or held count. An unsupported
request stops before assignment. For a supported request, the
caller compares the compiled decision against an independent
expectation. A refusal leaves the preceding ticket available to
erase the staging record, page and binding in that order.

The [withdrawal cases](tools/toolchain-gate-builder/tests/x86_64/paired_slots.rs)
checked each complete prefix of zero to six transfers under the
[bounded Cargo profile](#passing-the-file-offers-to-two-storage-slots).
Each case required the earlier observations, then no further record,
the exact retirement receipt and the expected nonzero exit.

| Selection | Inputs | Expected stop |
| --- | --- | --- |
| `paired_slots::incomplete_transfer_retires_held_slots` | 49 | Exit 1 for the original three cuts, absent rights and a cut one byte short of each right. |
| `paired_slots::refused_transfer_retires_held_slots` | 21 | Exit 2 for missing read access, simultaneous write and execute, or a malformed flag. |
| Same refusal test | 9 | Exit 3 for seven wrong submitted grants and two otherwise supported changes to the interpreter's second piece. |

Both selections and the other six storage controls passed. The
live grants stayed available during cleanup. These results cover
refusal between calls. Loss of ownership and interruption within
a store remain open.

### Decoding the binding without the represented page

The [portable reader](kernel/policy/elf-loads.t) takes the reserved
width and [96 observed bytes](design/elf-placement.md#tk-linux-elf-binding-read-001).
It shares the staging decoder's word order, ticket checks and interval
rules. Length and octet checks precede any field read. A valid
observation yields the first assignment and proposed target together.
The inventory must still check the live grant and the actual page.

The [independent layout](tools/device-tree/test_image_frames.py)
covered 34 inputs, including all eight flag combinations, a base
16 bytes below 2^64 and a 2^62-byte interval. Eight returned both
results. The other 26 returned neither. The interpreter rejected an
initial nested decision. Separate length and octet decisions passed
both interpreter modes, hosted builds, manifests and outputs at
`-O0` and `-O2`. The [existing comparisons](tools/device-tree/README.md#check-the-frame-observations)
for bindings, reads and proposed targets passed in the same profiles.

### Checking compiled binding bytes through construction and launch

The [paired reader](tools/toolchain-gate-builder/tests/x86_64/paired_slots.rs)
passes the 96 bytes from the compiled action unchanged to the
[Topal caller](tools/toolchain-gate-builder/tests/x86_64/paired-slots.t).
The provider supplies an independent target row, live provider
and grant. The [kernel inventory](kernel/memory/image-frames.t)
decodes the binding and compares all seven target fields before
appending the retained key and decoded proposal together. A failed
read or mismatch discards the entire prefix. The next check still
requires the live grant, staging record and separate page read.

The [two-page comparison](tools/device-tree/test_image_frames.py)
passed eleven cases in both interpreter modes and hosted builds
at `-O0` and `-O2`, including manifests and outputs. A valid pair
reached the file loader. A changed live grant passed decoding and
stopped at handoff. A repeated or short second record and seven
changed target fields each withheld both lists. Earlier attempts
failed on a nested pattern, fixture argument packaging, library
selection and an unbound captured list. The passing
caller takes the list explicitly and checks the resulting pages.
The [four other frame comparisons](tools/device-tree/README.md#check-the-frame-observations)
passed alongside it.

The exact `paired_slots::paired_file_and_stack` selection passed in
582 seconds under the [bounded Cargo profile](#passing-the-file-offers-to-two-storage-slots).
It checked seven transfers and 22 reads, then the construction,
eleven intervals, launch positions, descriptor outcomes, 384 auxiliary
bytes and retirement. Three changes withheld construction. The
stored final byte index alone changed from 4095 to 4094 in one case.
In another the stored rights, independent proposal and walk agreed
on losing execute access while the interpreter segment still required
it. In the third both stack reads agreed on an incorrect byte.
All nine launch refusals and eight separate storage controls passed.
This tests ordinary arrays and a synthetic inactive space. Physical
translation, activation and process entry remain unverified.

### Requesting backing for the next piece

The [image owner](kernel/policy/elf-loads.t) now derives the
[backing request](design/elf-placement.md#tk-linux-elf-image-backing-request-001)
from the live piece and preceding page. In the [small case](tools/device-tree/test_elf_image.py)
page 256 keeps ticket 21 through a second read and a zero fill.
The preceding receipt changes from 21 to 22. The next zero fill
starts a fresh page at 384 with ticket 24. A continuation requires
the whole verified record. Its supplied key, slot, most recent
ticket and bytes must agree with the retained page.

All 19 `ElfImage.test_backing_requests` comparisons passed both
interpreter modes and hosted x86-64 builds, manifests and results
at `-O0` and `-O2`. Both interpreter modes passed the 23 inputs in
`ElfImage.test_backing_records`. The bounded runner then reported
signal 15 for its direct child before confirming the first compiled
build of that method. The cause and both compiled answers remain
unknown. The selection used the [512 MiB profile](tools/device-tree/README.md#check-every-private-image-page).

### Keeping the file request through confirmation

The [owner](kernel/policy/elf-loads.t) now retains the piece and
destination [before staging](design/elf-placement.md#tk-linux-elf-image-write-001).
The [four-write sequence](tools/device-tree/test_elf_image.py)
confirms each change with a separate 192-byte record. Ticket 23
preserves every word and proposes read and execute access. Swapping
the observations at 22 and 23 fails in either order. The complete
sequence still needs two fresh observations at handoff.

The first directory comparison rejected a packaged argument.
Explicit positional inputs corrected it. Both interpreter modes
then passed the 17 comparisons in `ElfImage.test_write_sequence`.
The 512 MiB runner reported signal 15 for its direct child before
confirming the first compiled build. The cause and both compiled
results are unknown.

### Driving the two slots from the load plan

The [small caller](tools/toolchain-gate-builder/tests/x86_64/slot-offers.t)
now folds the complete write observations in order. It reads the
requested range of a synthetic file and uses the requested page key.
A continuation gets the preceding 192-byte record. Only a fresh
page starts blank. The caller has no table of pieces, destinations
or offsets for confirmations. The four-write limit and separate
two-page inventory still belong to this example.

The [Rust comparison](tools/toolchain-gate-builder/tests/image_slots.rs)
checks each read and execute proposal before passing the words to
the [compiled array owner](tools/toolchain-gate-builder/tests/x86_64/image_slots.c).
The interpreter first rejected a third operand, a nested record
result and an untyped absent file answer. Pairing the backing inputs,
constructing the response at the call and typing the absence resolved
them. The four observations and both inventory records then matched.
The [earlier five refusals](#returning-the-stored-bytes-to-the-loader)
still passed. So did seven incomplete inputs and a full sequence
whose third observation repeated ticket 22. Later correct records
could not restore the failed load.

All eight offline storage controls passed with the 1,455 MiB
ceiling. The interpreter drives the loader. The compiled objects
handle storage on ordinary arrays. These checks leave the two
interrupted compiled loader comparisons open.

### Keeping both readers' requests through storage

The [six-slot caller](tools/toolchain-gate-builder/tests/x86_64/paired-slots.t)
uses [pending writes](design/elf-placement.md#tk-linux-elf-image-write-001)
for all four file pieces. The main file still supplies 232 bytes
through two reads. The interpreter supplies two bytes. Each zero
fill supplies no file answer. The second fill reuses the interpreter
page and requires the complete 4,160-byte receipt for ticket 13.
All four confirmations use only the retained write, current owners
and a separate observation. The test still supplies the expected
backing keys and checks its fixed segment layout independently.

The [comparison](tools/toolchain-gate-builder/tests/x86_64/paired_slots.rs)
checked that tickets 13 and 14 have identical page contents. After
retirement it substituted the later receipt for the earlier one
in a copy of the first three observations. Topal refused to offer
the fourth transfer. This checks ordering independently of the
stale final inventory case.

The exact `paired_slots::paired_file_and_stack` selection passed in
591 seconds under the [bounded offline profile](#passing-the-file-offers-to-two-storage-slots).
It checked the seven transfers, 22 reads, eleven intervals, launch
positions, descriptor releases, 384 auxiliary bytes and retirement.
All three construction refusals and nine launch refusals passed.
This tests the interpreted loader with compiled storage on ordinary
arrays. Physical mapping and application entry remain open.

### Requesting the occupied file slots

The [image owner](kernel/policy/elf-loads.t) now derives its
[inventory request](design/elf-placement.md#tk-linux-elf-image-inventory-001)
from the finished load. With seven slots available, three pieces
occupied one 128-byte page and four occupied two. Both requests
started at ticket 21. The owner withheld the request before the
last confirmation, after failure and on a change of live owners.

The [receipt cases](tools/device-tree/test_elf_image.py) checked
two fresh records against this request. A missing, extra, reordered,
repeated, stale, short or overlong record withheld delivery.
Changing only a byte on the first page also withheld storage,
supply, rows, versions, proposal and name. The correct records
still needed the independent final receipt and original layout.
The successful supply began at ticket 25 with five unused slots.

After correcting a duplicate name in the first caller, the 12
request and 23 receipt comparisons passed both interpreter modes,
hosted x86-64 builds, manifests and exact results at `-O0` and
`-O2` under 512 MiB. The observations were synthetic. These checks
cannot establish physical backing or freshness.

### Waiting for the file inventory request

The [two-slot caller](tools/toolchain-gate-builder/tests/x86_64/slot-offers.t)
now uses the [loader request](design/elf-placement.md#tk-linux-elf-image-inventory-001)
to decide when records become inventory. A wrong fourth receipt
produced no request. Four valid receipts produced lifetime 31,
generation 8, first ticket 21, two slots and a width of 128 bytes.
The [storage test](tools/toolchain-gate-builder/tests/x86_64/image_slots.c)
checked those values against both held slots before it returned
either final record. The loader accepted the two fresh observations.

The [comparison](tools/toolchain-gate-builder/tests/image_slots.rs)
repeated the same four writes in seven fresh processes. It omitted
the request, dropped the last byte or changed one of the five words
at a time. Every process returned only the four write acknowledgements
and checked erasure of both arrays. The test still fixes the size
of each record and the maximum number of input records.

The interpreter treated the first multiline fold body as a task
declaration and could not resolve the image type through the test
library. Small functions now route the records using only the public
request and receipt operations. The exact `loader_to_private_slots`
test passed with the interpreted loader and compiled storage.
The eight offline storage cases passed under the 1,455 MiB ceiling.
The separate full six-slot exchange was outside that selection.
This comparison covers ordinary arrays. It leaves physical ownership,
access authorization and application execution open.

### Distinguishing reader loss from a failed load

The [two readers](tools/device-tree/README.md#check-entry-from-private-reads)
use the [image action](step-4-elf-interpreter.md#choosing-the-next-private-image-action)
to distinguish two failures. After reader closure the pending zero
fill, staged page and completed file construction all reported
`ImageUnavailable`. The owner received no request, page offer,
entry proposal, remaining supply or stack load. With both readers
present the same completed construction requested the full storage
report.

Seven failed transitions cover the wrong file answer, a refused or
cancelled read, a blank or renamed interpreter page and staging or
confirming after closure. The comparison now checks the
`ImageDiscarded` action for each transition. Only `NoPrivateImage`
returns that action. A separate incorrect page confirmation checks
both the union result and its action directly. The successful control
alternates file reads and zero fills with four page observations.

The revised `ExecRanges.test_failed`, `test_delivery`, `test_storage`
and `test_publication` passed both interpreter modes, hosted x86-64
builds, manifests and exact results
at `-O0` and `-O2` under 512 MiB without swap and 60 seconds per
invocation. The earlier comparisons printed each full union directly.
Their missing optimized results and the cause of signal 15 remain
unknown. These checks use synthetic readers and private byte lists.

## Looking up the main executable

[TK-DEC-437 and 438](design/exec-input.md#tk-x64-exec-lookup-001) use
a stable readable prefix and the existing VFS component walk. The
[hosted checks](tools/device-tree/README.md#check-the-main-executable-name)
pass byte lists to ordinary functions. All identities and directory
entries are invented.

The first directory comparison of four long inputs together timed
out after 60 seconds. I used [separate comparisons](step-4-source-open.md#where-an-open-can-stop)
for each result under the same time and memory limits. With 4095
nonzero bytes, a final NUL fits. A failed next read gives `EFAULT`.
With 4096 nonzero bytes
both the unterminated case and the case with a later NUL give
`ENAMETOOLONG`. The first comparison remains a timeout. These checks
establish individual results only.

The [fixture](tools/device-tree/test_path_search.py) has two different
files named `ld`. The relative spelling selects object 6. The name
`/lib64/alias` follows two links and selects object 5. The direct name
`/usr/lib/ld` also selects object 5. Despite the equal file metadata,
the direct request cannot consume the alias reply. Missing permission
observations and a delegated suffix leave the target unknown.

The admission test initially [selected a field directly on a call](design/topal-gap-analysis.md#selecting-the-origin-of-a-search-request).
The first compiler profile rejected that form after both interpreter
modes passed. The test now names the same request before reading its
origin.

All 23 cases passed in both interpreter modes and in the two hosted
compiler profiles at `-O0` and `-O2` under 512 MiB with swap disabled.
The [new cases](tools/device-tree/test_exec_lookup.py) cover seven
copy checks at `9a06d4af2760` and six search checks after adding
lookup. I also ran all seven [local search cases](tools/device-tree/test_path_search.py)
and three [static checks](tools/device-tree/test_exec_path.py) for
exact spelling, the shorter copy bound and namespace identity.

I treated the boundary between search and execution as high risk.
I reviewed copy failures, the six caller fields, stale positive and
negative replies, and the independence of directory search and file
admission. The process owner must serialize requests and retain
the same namespace and credentials. The search report alone cannot
distinguish two requests for the same name within one generation.
The owner also supplies the result of the process limit check. This
stage proposes a check. It cannot grant execution, pin a file, or
show that the file reaches the input copy. No guest ran. The
[diagnostic handoff](step-4-status.md#diagnostic-handoff) still applies.

## Continuing a program search at a mount

[TK-DEC-568](design/interpreter-lookup.md#tk-vfs-file-search-001)
keeps the original identities, search view, name and starting link
budget. The [mounted search comparisons](tools/device-tree/README.md#check-a-program-search-at-a-mount)
start in directory 2 and use mount 7 for `/tmp`. The two files
named `ld` still have different identities.

With three expansions the submitted name `/tmp/a//ld` delegates
`a//ld`. The first reply replaces `a` with `alias`, preserving
both separators. The next replaces `alias` with `/lib64`. The
namespace resolves its own link to `usr/lib` and finds object 5.
The report keeps the submitted spelling. Replaying a reply, changing
an origin field or changing the initial allowance withholds the
result. An unresolved delegation supplies no file or error.

With permission to search the mount but a denial on `/usr`, the
absolute restart gives `EACCES`. Conflicting or missing observations
withhold the decision. Two expansions cannot cover a mounted link
followed by both local links in `/lib64/alias`. The result is `ELOOP`.

The four new cases passed in 25 seconds and four local search
controls passed in 24 seconds under 512 MiB. Both interpreter modes,
hosted x86-64 builds at `-O0` and `-O2`, artifact and result checks
passed. The filesystem replies were fixed data. The owner must
serialize replies for the same path and pin the permission view.
These checks do not authorize a program or load file contents.

### Returning a mounted search error

[TK-DEC-603](design/interpreter-lookup.md#tk-vfs-search-failure-001)
adds a failure reply to the [namespace](kernel/vfs/namespace.t).
For `/tmp/a//ld` on mount 7 with no link allowance left, the
[fixed reports](tools/device-tree/README.md#check-a-program-search-at-a-mount)
give `-2` for absence, `-20` for a file before a separator and
`-40` for a link requiring expansion. Changing only the caller's
directory error number changes just that result.

After a link changes the suffix from `alias` to `ld`, the starting
allowance stays at two and the remaining allowance falls to one.
The old request cannot report a miss for the new suffix. Changing
any origin field, either allowance, the mount, suffix or follow
choice also withholds the result. A late reply cannot supply a
second outcome.

The first request used a nested tuple rejected by the hosted compiler
at `-O0` after both interpreter checks. The request now carries the
same optional origin as a [member selection](#selecting-the-mounted-member).
An absent origin is explicitly rejected. All six cases passed both
interpreter modes and hosted x86-64 builds, artifact checks and results
at `-O0` and `-O2` in 35 seconds under 512 MiB with swap disabled.
These cases supply invented filesystem replies.

### Returning an ext4 search error

[TK-DEC-604](design/root-block.md#tk-ext4-program-search-001) keeps
the [namespace request](#returning-a-mounted-search-error) with the
[ext4 search](kernel/filesystems/ext4.t). The [hosted comparisons](tools/device-tree/README.md#check-a-program-search-on-ext4)
start with an admitted main name on mount 7. The caller supplies
the error numbers. No permission request follows a confirmed error.

| Name | Last observation | Startup result |
| --- | --- | --- |
| `/tmp/lost/child` | Checked root listing lacks `lost` | `ENOENT` (`-2`) |
| `/tmp/bin//shell/` | Child inode 13 is regular and a separator remains | `ENOTDIR` (`-20`) |
| `/tmp/sh` | Forty supplied link replies followed by a verified short link | `ELOOP` (`-40`) |

The first walk reads bitmap 3 and directory 25. An incomplete walk,
a repeated bitmap reply, cancellation, an unexpected grant or a
changed view cannot report absence. The second walk also reads inode
11, bitmap 3, directory 27 and inode 13. A root grant cannot authorize
the descent to inode 11. In the last walk only the final link comes
from an ext4 inode. The version and stable view are required even
when the allowance has reached zero.

The first two cases passed in 181 seconds. The request and link
cases passed in 145 seconds. Each passed both interpreter modes,
hosted x86-64 builds, artifact checks and results at `-O0` and `-O2`
under 512 MiB with swap disabled. Missing or invalid original names,
changed traversal grants, an excessive remaining allowance and a
request without final following all withheld the first block read.
These are synthetic records. The live owner must still confirm rights,
serialize reads and hold the mount and medium stable through the reply.

### Selecting the mounted member

[TK-DEC-569](design/immutable-file-description.md#tk-vfs-search-member-001)
requires the mount to confirm the delegation and complete storage
view. In the [member comparison](tools/device-tree/README.md#check-a-mounted-program-member),
inode 13 on storage device 5 maps to VFS object 101 on mount 7.
The search returns object 101, length 5 and mode `0755`. It also
identifies an empty file with mode zero. Execution still requires a
separate decision for either file. A directory gives `EACCES`.

Changing any one of the nine storage fields prevents selection.
A missing confirmation or caller identity, stale generation,
different name, wrong mount request, nonterminal regular file,
unfollowed link or unallocated directory cannot supply a choice.
The mount cannot assign local file 5 or mount point 7 to the
member. After a link changes the pending name and budget the old
selection no longer applies.

The first grant representation passed both interpreters. The
unoptimized compiler rejected a nested identity triple in an
optional payload. Its [product check](../src/topal-language/src/compiler_model/function_body_context_member_span.rs)
supports the existing optional search origin as a field. Passing
that origin unchanged also lets the mount explicitly reject an
absent one. The four member cases passed in 21 seconds under 512 MiB.
Both interpreter modes, both hosted x86-64 builds, artifact and result
checks passed at `-O0` and `-O2`. All four mounted link cases and
the four local controls passed again after sharing the file kind
decision between the two paths. The process owner must still keep
the number bound to its storage view through file acquisition.

### Completing the admitted search

[TK-DEC-570](design/exec-input.md#tk-x64-exec-mount-001) lets the
startup owner finish the same admitted request after a filesystem
reply. The [mounted comparisons](tools/device-tree/README.md#check-a-mounted-program-decision)
submit `/tmp/sh`, follow `sh` to `ld` and reduce the allowance from
40 to 39. The permission query keeps `/tmp/sh` with VFS object 101,
length 5 and mode `0755`. Approval returns private description 41.
Denial gives `EACCES`. Substituting `ld` or inode 13 for the original
name or object invalidates the approval.

Changing any one of the six running fields prevents both starting
and completing the search. An unanswered mount request supplies no
file. An unrelated selection cannot supersede the earlier `EFAULT`
or `EAGAIN` for the same caller. All inputs are invented. The test
models the owner's reports and never loads a program.

The unoptimized compiler rejected a field read directly on an
application result. Naming the record first kept all six comparisons.
The three cases passed both interpreter modes and the hosted x86-64
builds, artifact checks and result comparisons at `-O0` and `-O2`
in 22 seconds with a 512 MiB limit. Four local controls passed in
38 seconds after the local path began using the same two operations.

### Acquiring the mounted program

[TK-DEC-571](design/exec-input.md#tk-vfs-range-main-001) keeps the
verified member with the mount while the namespace and startup
owners decide whether to open it. The [private acquisition](tools/device-tree/README.md#check-a-private-mounted-program)
retains `/tmp/sh`, VFS object 101 and description 41. The underlying
inode is 13 with two links. The input request identifies object
101, description 41 and length 5 and uses the submitted name with
one terminator. A changed caller or a released reference prevents
that request. The last close succeeds only once.

The owner must confirm the complete approval, query and storage
view. Changing any of the six caller fields, spelling, object, size,
mode, description, any query field or any of the nine storage
fields prevents acquisition. Even agreeing reports cannot turn a
directory or different pinned object into the selected file. The
empty file can be acquired and released without reading it.

The interpreter first rejected an untyped byte list inside a nested
fixture. Naming the typed list preserved the exact bytes. Four cases
passed in 15 seconds under 512 MiB in both interpreter modes and both
hosted x86-64 builds, including artifact and result comparisons at
`-O0` and `-O2`. Four member controls and three startup controls
passed again in 22 seconds per group.
The tests use synthetic observations. They leave exclusion of writers,
permission enforcement and serialization to the live owner.

### Reading a private mounted window

[TK-DEC-572](design/exec-input.md#tk-vfs-range-main-window-001)
uses the existing range provider for a positional read on the
private reference. The [window comparisons](tools/device-tree/README.md#check-a-private-mounted-window)
request 256 bytes at offset 0. Description 41 asks the provider
for the five available bytes. The first acknowledgment accepts
`ab` and expects three bytes at offset 2. Only the matching final
acknowledgment of `cde` makes `abcde` available with the original
ticket. Neither operation uses an application buffer.

Capacity 5 admits the request and capacity 4 withholds it. A read
at offset 3 needs only two bytes. With a test maximum of 4096 the
interval starting at 3840 is valid and returns empty. Moving one
byte farther fails even at EOF. The wrong description and a short
caller bound also fail there. Wrong view, bytes, offset, origin or
remaining range, missing input and extra pieces supply no result.
Neither cancellation, overlap nor release allows a late answer.
After finishing the first window, a new ticket at offset 1 returns
`bc`. The owner still has to retire each storage operation.

The interpreter rejected a nested parameter and then a reference
to the later range call type. The read state now binds each field
separately and the shared declaration precedes its consumers. The
fixture also needed a distinct name for the zero-count observation.
Four window cases passed in 22 seconds with both interpreter modes,
hosted x86-64 builds, artifact and result comparisons at `-O0` and
`-O2` under 512 MiB. Four application read controls passed in 10 seconds.
The four private acquisition controls passed again in 17 seconds.

### Checking the first bytes of a mounted program

The [startup comparison](tools/device-tree/README.md#check-inspection-of-a-mounted-program)
uses the same [copy and inspection rules](design/exec-input.md#tk-x64-exec-inspect-001)
for the mounted file and the dense controls. The copy keeps
`/tmp/sh` with one terminator, one empty argument and an empty
environment. An unreadable argument slot gives `EFAULT` before
inspection. A refusal after copying gives `EACCES`. Neither case
can issue the prefix request. A released file cannot authorize one.

On approval, the phase 6 ticket for object 101 and description 41
asks for 256 bytes. Only five are available. The [format decision](design/elf-files.md#tk-x64-elf-format-001)
sees exactly `abcde` after the provider confirms the piece. Policy
approval lets the ELF handler decline the text. A policy refusal
ends the decision with `EACCES`. A report for different bytes leaves
the decision unresolved. No named application runs.

The mounted comparison and two dense controls passed in 32 seconds
under 512 MiB. Both interpreter modes and both hosted x86-64 builds,
artifact checks and results passed at `-O0` and `-O2`. These cases
use fixed provider replies and synthetic credentials.

## Opening the main program

[TK-DEC-439 and 440](design/exec-input.md#tk-x64-exec-open-001) separate
the permission to open a file from the decision to inspect its format.
The original [empty file case](tools/device-tree/test_exec_image.py)
returned no selection and two unconfirmed requests. That lost a copy
error when the file was empty. After the fix, failed argument access
gives `EFAULT` and insufficient staging gives `E2BIG`. A successful
copy can identify an empty target. Even with proposed placement data
it cannot produce an entry stack.

The [open cases](tools/device-tree/test_program_open.py) carry the
spelling `/lib64/alias` through two links to object 5. The execution
owner must confirm the same six caller fields, spelling, object, size
and mode. The successful example adds private description 41. The
refusal returns `-13` to the original caller without a description.
Changing the caller or replacing the alias with the direct name
invalidates both replies.

[TK-DEC-441](design/exec-input.md#tk-vfs-main-file-001) holds the
[main file](kernel/vfs/immutable-file.t) separately from an interpreter.
The [lifetime cases](tools/device-tree/test_main_file.py) distinguish
a missing read from a successful empty read. Releasing the main
reference prevents further reads and new interpreter retention.
A previously retained interpreter can still supply its bytes. Two
references to the same object need different description numbers
and consistent contents and metadata.

[TK-DEC-442 and 443](design/exec-input.md#tk-x64-exec-inspect-001)
connect the [opening](kernel/arch/x86_64/startup/lookup.t) to the
[copy](kernel/arch/x86_64/startup/exec.t) and [prefix](kernel/arch/x86_64/linux/elf64-programs.t).
The [integrated cases](tools/device-tree/test_program_input.py)
preserve the alias with one terminator. A changed caller or dropped
reference prevents inspection. A successful copy still requires
a post-copy decision from the owner. A request at offset zero for
256 bytes returns all 64 available bytes. A separate policy answer
must match those bytes. The sample text and the empty file both
reach a decline by the ELF handler when policy allows inspection.
Other handlers may still accept a file.

During development, a nested decision on the zero length passed
the interpreters but gave `E-TYPE-MISMATCH` at `-O0`. The entry
check now includes the positive length in its existing predicate.
The interpreter also rejected a whole tuple parameter containing
`ProgramTarget`. The function now binds its two fields separately.
Two fixture expressions gave `E-UNBOUND-NAME`. I named the typed
byte lists before constructing the records and renamed the empty
read result from `first` to `front`. After the compiler rejected
[equality on the optional caller](design/topal-gap-analysis.md#comparing-the-source-of-a-proposed-replacement),
I matched each optional value and compared the full payloads.
These changes preserve the original comparisons and expected errors.
No language rule or compiler behavior changed.

All 42 cases passed across directory and single-file interpretation
and the two hosted compiler profiles (`-O0` and `-O2`). The bounded
runner reported 512 MiB and zero swap. I ran the [twenty new cases](tools/device-tree/README.md#check-the-main-program-before-reading-it)
as I implemented each stage. At `7449d65fa22d` I also ran the
thirteen [image cases](tools/device-tree/test_exec_image.py), all
five [retention cases](tools/device-tree/test_retained_file.py) and
the first four [prefix cases](tools/device-tree/test_elf_files.py)
covering the read limit, empty input, errors and ticket identity.

I treated this as high risk and reviewed error order, identity,
stale approvals and refusals, and independent file release. These
are pure state transitions. The process owner still has to serialize
requests, avoid reusing identities, enforce permissions and exclusion
of writers, and supply current observations at each step. An earlier
immutable value cannot revoke itself. The owner must use only the
latest state and release every acquired reference on all exits.
Live acquisition, credential checks and startup remain unverified.
The [diagnostic pause](step-4-status.md#diagnostic-handoff) continues.

## Checking the process limit before search

[TK-DEC-444 to 446](design/exec-input.md#tk-x64-exec-admission-001)
move the ordering of executable name copying, the process limit,
local lookup and open completion into the [startup module](kernel/arch/x86_64/startup/lookup.t).
Previously a test caller could supply the admitted process directly.
The ordinary path now has three entry points.

| Function | Inputs and decision |
| --- | --- |
| `program-admit` | Copy the name before checking the running task's pending flag. Check the caller on the accounting report. If a check is pending, require a fresh excess decision and return `EAGAIN` while still over the limit. |
| `program-resolve` | For an admitted name, require the process owner's confirmation after applying `program-clear-limit`. Validate the [directory view](kernel/vfs/namespace.t), walk the copied name and retain its exact spelling. |
| `program-complete` | Return an earlier error only to the same caller. Require the separate permission decision for a regular file. Only a successful opening offers a private description. |

The [admission cases](tools/device-tree/test_program_attempt.py)
include a failed name copy with an outstanding limit and an absent
file after recovery. The first gives `EFAULT` and leaves the flag
alone. In the second the owner gets the clear directive even though
the lookup gives `ENOENT`. A stale permission approval cannot turn
either failure into a file. The [boot namespace](kernel/linux/boot-namespace.t)
supplies the metadata for `/bin/busybox`. The test never opens that file.

The [directory cases](tools/device-tree/test_path_search.py) distinguish
a missing directory from the root. The name `usr/lib/ld` resolves
from the root. It must give no observation for a missing working
directory, a file in that slot or an absent selection. In each of
those cases the directory change can preserve the previous root.
The snapshot builder checks the outcome before using that state.

The [combined comparison](tools/device-tree/test_program_input.py)
follows an admitted name through two links, a private reference,
argument copying, the first read and release. The reader receives
64 bytes of invented text. The ELF handler declines it. Reusing the
approval with a failed process limit supplies no file or read ticket,
even with a reported argument fault.

The initial standalone caller declared the VFS library without naming
a module directly. Directory interpretation passed. File interpretation
reported `E-UNSUPPORTED-LIBRARY`. The caller now also [selects the VFS
module directly](../spec/compiler.md#topal-compiler-library-module-selection-001--selective-source-graph)
and independently checks the copied bytes. Indirect selection alone
remains unverified by these examples. An early directory case used
[`root`](../spec/modules.md#topal-namespace-root-001--executable-root-namespace)
as a local name. The interpreter resolved the namespace and rejected
it as a file search view. Renaming that binding fixed the test.

The first combined lookup overflowed the directory interpreter's
stack before the other comparisons ran. Finishing the caller check
before entering the walk still overflowed. The VFS now extracts
the spelling before walking and translates the answer afterwards.
This removes two nested calls during the walk. The same case passed
under the original limits. The link budget and all fields checked
on return are unchanged. This establishes no general stack bound.

All 24 hosted cases passed in stages under 512 MiB with swap disabled.
Each case checked both interpreter entry points and hosted `-O0` and
`-O2` builds. The [first three admission cases](tools/device-tree/README.md#check-the-process-limit-before-file-search)
passed at the limit stage. All [nine directory cases](tools/device-tree/README.md#check-local-paths-and-interpreter-lookup)
passed at the snapshot stage. The combined changes passed five more
admission cases, the first-read comparison and six controls. For
[executable names](tools/device-tree/test_exec_lookup.py) I checked
link traversal, failure order and a cycle. For [interpreter names](tools/device-tree/test_interpreter_lookup.py)
I checked terminal outcomes, errors and the difference between
40 and 41 follows.

I treated the operation as high risk and reviewed the caller fields,
error order, pending state, working directory selection and delegation.
The process owner still has to serialize requests, supply current
accounting and permissions, commit the flag update and retain the same
namespace through file acquisition. The tests supply these observations.
A matching identifier alone cannot prove freshness. No guest ran.
The [diagnostic pause](step-4-status.md#diagnostic-handoff) continues.

## Carrying the process limit across attempts

[TK-DEC-447 to 449](design/process-count.md) replace a supplied excess
bit in the hosted scenario with a [Topal calculation](kernel/policy/process-count.t)
on [ordered account rows](knowledge/x86_64/abi-and-entry.md#lk-x64-nproc-001--process-count-on-ordinary-exec).
The owner supplies a consistent snapshot. The [startup module](kernel/arch/x86_64/startup/lookup.t)
copies the name, requests a count if needed and returns the next task
state. The owner installs the value from `step-account`. `program-result` checks
the installed state and running image before returning the outcome
for search.

The [account samples](tools/device-tree/test_process_count.py) use
counts of four, six and two. A soft limit of four and namespace
ceilings of six and two admit this chain. Lowering the first bound
or exceeding either parent bound reports excess. Each row has its
own account. Changing the parent user, repeating a namespace or
omitting the last row gives no answer. The 32-bit comparison exercises
the arithmetic with another width. It qualifies no other target.

The [attempt cases](tools/device-tree/test_exec_account.py) start
with attempt nine on one image. The outcomes below follow separate
branches from that state.

| First observation | State for attempt ten | Other evidence |
| --- | --- | --- |
| Missing terminator in the readable name | Still pending | No count requested for the failed copy |
| Four threads against three | Still pending | A fresh count against four admits the retry |
| Four against four, then file absent | Cleared | A request for `/bin/busybox` selects the expected metadata without another count |
| Four against four, then execution refused | Cleared | A new permission decision can admit the alias on a later attempt |
| Incomplete count | Still pending | No error number or search authorization inferred |

A receipt for another caller, attempt, namespace, user or width cannot
clear the flag. Supplying the old state or changing the running image
withholds the settled result. The test with boot metadata derives
the current identity from the [process image](kernel/vfs/descriptors.t)
and rejects a mismatched size. It opens no real file.

The interpreter initially reported `E-FUNCTION-ARGUMENT-TYPE` at the
settlement call. Naming the attempt and receipt separately in the
parameter pattern preserved the two input pairs and let the existing
interpreter and compiler accept the call. No language rule changed.

All 23 hosted cases passed in stages with a 512 MiB limit and swap
disabled. The [eight earlier admission cases](tools/device-tree/README.md#check-the-process-limit-before-file-search)
passed before removal of a direct result reader. After removal, all
[five count and nine account cases](tools/device-tree/README.md#check-a-process-count-across-attempts)
and the [combined first read](tools/device-tree/test_program_input.py)
passed. Each case checked the directory and file interpreter paths
and the hosted x86-64 compiler at `-O0` and `-O2`.

I treated this as high risk and reviewed the account order, signed
bounds, stale answers, changes of caller and adoption before lookup.
These tests establish behavior given the supplied records. Maintaining
the counts, changing credentials, serializing the owner and enforcing
the result on a live task remain open. No guest ran. The
[paused diagnostic](step-4-status.md#diagnostic-handoff) remains separate.

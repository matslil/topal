# Opening and reading the procfs root

The [Linux 7.2.9 inventory](knowledge/common/procfs.md#lk-proc-root-001--enumerating-the-root)
distinguishes the procfs inode from the object reached through the mount.
The [Linux binding](kernel/linux/boot-namespace.t) now constructs a
retained directory from registered entries, special link identities and
an ordered list of visible thread groups. The [namespace](kernel/vfs/namespace.t)
still owns pathname and mount traversal. This work concerns a stable
inventory supplied by the owners. No process information comes from
the machine running the comparisons.

## Entries and positions

[TK-DEC-380](design/proc-directory.md#tk-linux-proc-directory-001) takes
the process limit from the selected profile. The following fixture has
three registered names and three visible process IDs. The process IDs
have gaps. Inode numbers are supplied independently of the names.

| Entries in order | Inodes | Continuation positions |
| --- | --- | --- |
| `.`, `..` | 1, 1 | 1, 2 |
| `sys`, `stat`, `device-tree` | 31, 32, 65001 | 3, 4, 256 |
| `self`, `thread-self` | 40, 41 | 257, 259 |
| `1`, `72`, `1003` | 51, 52, 53 | 330, 1261, 4194562 |

The first algorithm reversed a list of integer pairs. The interpreter
agreed with the expected rows. The [compiler](../src/topal-language/src/compiler_model/analyzer_analyze_application.rs)
rejected prepending that pair type at `-O0`. The forward pass holds
one pending process entry until the next visible ID supplies its cookie.
The same input and expected positions passed. For the unsigned name
comparison the interpreter rejected nested list constructors inside a
tuple literal. Giving each byte list its own type preserved the test.

## Descriptor and cursor

[TK-DEC-381](design/proc-directory.md#tk-linux-proc-open-001) uses the
original slot proposal after delegation. The owner checks the mount
generation, proposed description and request before offering a listing.
An unresolved child suffix stays with its resolver. A write to the
directory returns `EISDIR`. A read with the wrong acquisition receipt
leaves slot 4 available.

The first `fchdir` comparison confirmed description 5, serial 1 and
mount object 7. The local selector then withheld a target because
the object was external. The [mounted selector](design/source-namespace.md#tk-vfs-cwd-mount-001)
checks the owner's path against the same namespace. The original local
check still withholds a target. Naming `/tmp` fails the mount check.
Permission for 7 selects `/proc`, from which `..` reaches object 3
and `device-tree` reaches object 101. Neither lookup rewinds the
directory.

The x86-64 comparison delivered two 128-byte pages, including all
names, types, cookies, terminators and padding. It compared each page
with bytes packed independently from the table. Presenting the first
page again as the receipt for the second page left the cursor at
entry 5 and withheld a count. The correct receipt advanced it to EOF.
The next call returned zero.

## One link publication

[TK-DEC-382](design/proc-directory.md#tk-linux-proc-publication-001) retains
one publication containing link inode 65001 and system root object 101.
The listing ends its first page with inode 65001 and type 10. Following
the link yields 101. The complete 144-byte `lstat` record instead reports
65001. Supplying 101 as the link inode, a different parent, a stale
generation, a denial, a missing selection or an absent publication
withholds the record. A stale attachment leaves the entire namespace
candidate unavailable. A mount confirmed without the link still accepts
delegation of the unresolved component. A mismatched target invalidates
the VFS binding.

A nested attachment comparison exhausted the interpreter stack.
Separating the mount, binding and walk into named steps preserved all
observations under the same limits. The compiler rejected equality on
an optional triple containing two byte lists. Matching the optional
first preserves the distinction between an absent link and a mismatch
while comparing all three fields of a present link. These changes do
not establish a general interpreter stack bound or compiler support
for those operations.

## Verification and limits

All 25 named hosted comparisons passed with a 512 MiB command limit
and swap disabled. The [11 inventory and 10 open cases](tools/device-tree/README.md#check-a-procfs-root)
used directory and single-file interpretation, then compiled x86-64 at
`-O0` and `-O2`. The [harness](tools/device-tree/published_directory.py)
checks the selected modules and the compiled output digest before launch.
The four controls also passed in the directory interpreter and both
compiled profiles. They covered [local and mismatched descriptors](tools/device-tree/test_cwd_calls.py),
[mounted attributes](tools/device-tree/test_mounted_stat.py) and
[delegation](tools/device-tree/test_link_open.py).

The last permitted registration, number 254, produced cookie 256.
Adding a 255th registration withheld the listing. The mount path
fixture first failed single-file interpretation because it imported
firmware while staging only the Linux and VFS modules. Limiting the
caller to those two libraries preserved the expected results. A matching
absolute mount path selected its owner. Relative paths, child paths,
local directories, missing mounts and contradictory replies did not.

I treated this as high risk and self-reviewed the identity, access,
acquisition and cursor checks. The fixed lists demonstrate how values
are handled once supplied. They do not prove which processes a caller
may see, establish live permissions, serialize changes or deliver bytes
through a native syscall. Inode uniqueness uses a growing list, so
these tests also leave large process populations unqualified. The
[paused build and current boot gap](step-4-status.md#diagnostic-handoff)
remain open.

## Root attributes

[TK-DEC-383](design/proc-directory.md#tk-linux-proc-root-stat-001)
takes the [system process count](knowledge/common/procfs.md#lk-proc-root-002--root-attributes)
from the owner. In the example above the link count is 15. Two dot
entries and `sys` supply three links. The owner reports twelve processes
although the listing contains only three visible groups. The last
registered entry contributes a link when it is a directory, even at
cookie 256. File and symlink rows do not contribute.

The [four root metadata cases](tools/device-tree/README.md#check-procfs-root-metadata)
passed both interpreter forms and both hosted compiler profiles. The
owner accepted a system count equal to the visible count. Smaller,
negative and out-of-range counts withheld the result. The cases also
rejected missing, denied, stale and inconsistent observations, including
an inode copied from the mount identity and a wrong block size.

Both `stat` and `lstat` selected mount 7. The `stat` comparison matched
all 144 bytes packed independently with inode 1, mode `040555`, 15 links,
block size 1024, zero size and zero blocks. A child delegated to procfs,
the final link itself and a local directory supplied no root selection.
Mount 6 selected its own owner and could not obtain the procfs record.

Direct `fstat` and `newfstatat` with `AT_EMPTY_PATH` both requested slot 4.
The original reference and complete listing yielded the same fields.
A stale reference or contradictory file facts yielded no selection.
The following directory read resumed at index 2 after both dot entries.
No live process count, mount generation or native transfer was observed.

I self-reviewed selection and count consistency as high risk. The
four new checks and four controls ran with the same 512 MiB command
limit and swap disabled. The controls passed for [local directory
metadata](tools/device-tree/test_stat_delivery.py), [empty names](tools/device-tree/test_stat_link.py),
[link metadata](tools/device-tree/test_proc_open.py) and [directory
positions](tools/device-tree/test_proc_directory.py).

## An optional file reference

[TK-DEC-384](design/proc-directory.md#tk-vfs-link-reply-001) keeps
the mount, suffix, allowance and capacity together with the original
namespace. The mounted owner may return text or a checked reference
to a local file. The reference contains three integers, the object,
the expected size and the internal path limit including the terminator.

The first interpreter comparisons agreed. At `-O0` the compiler
rejected the optional reference inside the reply with
`E-COMPILER-UNSUPPORTED`. The [row classifier](design/topal-gap-analysis.md#hosted-compiler-results)
now accepts the existing representation for this field. No language
rule, public ABI or compiled equality operation changed.

In the [shared example](../examples/language/optional-row-coordinates.t),
the first row contains `(-2, 0, 18446744073709551616)`. The second row
has no coordinates. A third observation is an absent row. Both compiled
profiles matched the interpreter and the expected projections. The
first rejection test expected a type mismatch for a wrong function
argument. The [call resolver](../src/topal-language/src/compiler_model/analyzer_analyze_resolved_call_from.rs)
reported `E-NO-APPLICABLE-OVERLOAD` before entering the function.
The corrected test checks that rejection.

Five targeted Rust tests passed under the approved 1,455 MiB budget.
They cover new and neighboring classifier and LLVM cases and verify
the manifest of 321 shared examples. Only the new example ran in that
suite. Both tools rebuilt. The compiler build still reported 20 warnings.
Formatting for both changed crates and the Rust file size check passed.

## Calling task links

[TK-DEC-385](design/proc-directory.md#tk-linux-proc-task-link-001) uses
the [active caller](kernel/policy/process-observations.t) and
[Linux binding](kernel/linux/boot-namespace.t) to answer the pending
read. The [fixtures](tools/device-tree/README.md#check-calling-task-links)
supply all names, sizes, identifiers and access decisions. The first
combined case reused an existing fixture name, `stale`. The interpreter
rejected it. Giving the wrong receipt a distinct name resolved the clash.

| Case | Hosted observation |
| --- | --- |
| Read `self` with no expansion left | The parent receives `1`, the child `42`. |
| Read `thread-self` | The corresponding texts are `1/task/1` and `42/task/42`. |
| Read `self/exe` with no expansion left | With no image observation the traversal reports −40. |
| Read `thread-self/exe` with one expansion, or `42/exe` with none | With room for four bytes the child receives `/bin`. |
| Read `/proc/self/exe` with room for 4096 bytes | Object 5 returns all twelve bytes of `/bin/busybox`. No NUL is appended. |
| Change the confirmed image object to 55 | Its root-level name yields `/app-` followed by byte 255. A receipt for the old name supplies no count. |
| Report a copy fault after access approval | The target adapter returns −14. |

Missing, stale, denied and contradictory reports withheld results.
The VFS rejected changes to every field of the original request,
a file of the wrong length, a directory, invalid text after the
requested prefix and ambiguous replies with both text and a file.
A path buffer of length 12 could not represent a twelve-byte name
and its terminator. Length 13 sufficed even for a four-byte read.

All ten new cases passed in directory and file interpretation and at
`-O0` and `-O2`. Six controls passed for [directory names](tools/device-tree/test_working_directory.py),
[active tasks](tools/device-tree/test_process_observations.py),
[Device Tree link reads](tools/device-tree/test_device_tree_link.py)
and [lookup errors](tools/device-tree/test_readlink.py). All hosted
comparisons used 512 MiB with swap disabled.

I self-reviewed image and task identity, access, link allowance,
receipt matching and compiler storage as high risk. The examples
assume a serialized observation from trusted owners. They cannot
establish the lifetime of an image, permissions, PID translation
or the result of a native copy. The [startup fallback](design/bounded-static-elf-initial-readlinkat-fallback.md)
is unchanged. Live dispatch and the [current boot](step-4-status.md#diagnostic-handoff)
remain unverified.

## Executable lifetime

[TK-DEC-386](design/repeated-static-exec.md#tk-vfs-process-image-001)
pairs the [descriptor proposal](kernel/vfs/descriptors.t) with the
running image. [TK-DEC-387](design/proc-directory.md#tk-linux-proc-image-001)
uses that observation in the [procfs binding](kernel/linux/boot-namespace.t).
Compare the [Linux reference](knowledge/common/procfs.md#lk-proc-image-001--executable-lifetime)
and the [fixed cases](tools/device-tree/test_process_image.py).
The hosted caller supplies invented observations. In the combined
read, it finds object 5 through namespace lookup. The access decision
contains no object number or file length.

| Fixed case | Expected result |
| --- | --- |
| Missing file, directory, different object or length | No running executable |
| Copy error followed by a new proposal | Keep the marked slot on error and release it once on success |
| Missing authority, different target or incorrect release list | Reject the proposal and keep the current table |
| Startup for an earlier generation or a different lifetime | Withhold the executable until the matching decision |
| Confirmed late failure followed by a success report | No image can reappear |
| Three replacements, with an old proposal against an identical table | Reject the stale proposal. Fresh decisions reach generation 10. |
| Same PID, mount and executable before and after a replacement | Only the new access decision can return the twelve bytes of `/bin/busybox` after startup |

The first version passed the new image reads but treated a missing
image as a request to try the ordinary task link handler. Source review
identified the ambiguity. The new fallback case reproduced it in the
directory interpreter, which returned a `self` result for the first
input. The comparison stopped before compilation. The image entry
point now requires a positive report before delegating. The ordinary
`self` control can still return `42` without an executable.

The [nine new comparisons](tools/device-tree/README.md#check-the-executable-across-replacement)
passed with both interpreter entry points and hosted x86-64 compilation
at `-O0` and `-O2`. Six existing [caller checks](tools/device-tree/test_proc_links.py)
and four [copy controls](tools/device-tree/test_exec_descriptors.py)
also passed, including the shared position across three replacements.
All ran under the bounded runner at 512 MiB with swap disabled.

I self-reviewed process lifetime, generation changes, access and joint
publication as high risk. The cases assume trusted, serialized owner
observations. They cannot establish live admission or generation
freshness, physical startup, cleanup, permission checks or delivery
to userspace. The native startup fallback and the [paused diagnostic](step-4-status.md#diagnostic-handoff)
remain unchanged.

## Reading the saved auxiliary vector

TK-DEC-392 through TK-DEC-395 connect the [Linux file](knowledge/common/procfs.md#lk-proc-auxv-001--saved-auxiliary-vector)
to the [startup record](step-4-runtime-environments.md#building-the-replacement-startup-record).
The [encoder](kernel/arch/x86_64/policy/exec-auxiliary.t) took the
actual pairs from the copy for generation 8. All 304 bytes agreed
with an independent little-endian fixture, including the final sixteen
zeros. An earlier zero value did not end the vector. The boundary cases
covered the largest unsigned word, negative and oversized fields,
missing termination and extra data after the terminator.

The [Linux binding](kernel/linux/boot-namespace.t) checked visibility,
the mount and its generation, process and thread numbers, group or
thread entry, description proposal, image lifetime and generation,
object and permission decision. The [file owner](kernel/vfs/immutable-file.t)
received just the selected description, object and bytes. Neither a
saved record nor an open request alone could install a slot.

| Hosted case | Observed result |
| --- | --- |
| Calling group and thread names | The special links require a remaining expansion. Explicit numeric paths can use a zero budget. |
| Exhausted traversal combined with a directory requirement | `ELOOP` precedes `ENOTDIR`. Neither result consumes a slot. Extra access or acquisition evidence withholds the reply. |
| Open `/proc/self/auxv` with final no-follow | The intermediate link resolves. A mismatched acquisition leaves slot 4 free. The matching one installs description 5. |
| Read from the new description | Size zero in the metadata, then reads of 256, 48 and zero bytes through the x86-64 adapter |
| Replace again after seven bytes | The slot survives. A six-byte positional read at offset 15 crosses a pair boundary. The next ten sequential bytes start at seven. |
| Open again with the same PID and object | The old record fails. Generation 9 supplies the new record for description 6 in slot 5. |
| Short writable prefix in a separate six-byte snapshot | Three bytes are delivered. A zero capacity refuses the next positive read. Wrong or short receipts preserve the position. |

The initial error test called a record producer directly inside a
field selection. The hosted compiler stopped at `-O0`. Naming the
intermediate results allowed the same expectations in both profiles.
Review then found that passing early lookup errors through the access
stage lost the error. The completion case now checks the full path
with empty and contradictory reports.

### Verification and limits

The [ten procfs comparisons](tools/device-tree/README.md#check-the-auxiliary-vector-file)
and [four snapshot cases](tools/device-tree/README.md#check-a-file-with-zero-reported-size)
passed in both interpreter modes and both hosted x86-64 compiler profiles.
Thirteen controls passed in directory mode and both profiles. They covered
five ordinary file cases, three descriptor deliveries, three startup cases
and two procfs root opens. The hosted runs used a 512 MiB limit. The
[compiler table comparison](../src/topal-compiler/src/systems_exec_environment.rs)
also passed with the extended policy under the approved 1,455 MiB
limit. Swap remained disabled in both budgets.

I self-reviewed access, lifetime and shared file changes as high risk.
The caller supplies fixed owner decisions and serialized observations.
The complete file is over the retained profile's 256-byte transfer
quantum. The two reads establish the bytes and position for that
profile. They leave single-call behavior for larger Linux transfers
open. The two generations share identical auxiliary values. Their
different labels and retained positions test selection separately
from content. Additional images, independent threads, changing mounts,
other names, writes and exact denial errors remain open.

These cases do not establish native installation, credential checks,
live concurrency, partial delivery during an unexpected fault or
physical cleanup. No guest or host process data was used. The
[diagnostic pause](step-4-status.md#diagnostic-handoff) remains in force.

## One read of the saved vector

[TK-DEC-396](design/immutable-file-description.md#tk-vfs-snapshot-transfer-001)
lets a single read of a generated file span several bounded pieces.
The [owner](kernel/vfs/immutable-file.t) prepares one position change.
It requires the receipt for the complete offered prefix before applying
that change. [TK-DEC-397](design/immutable-file-description.md#tk-x64-snapshot-read-001)
binds the [target result](kernel/arch/x86_64/vfs/descriptor-arguments.t)
to the original reference, position and request. The caller must retain
the prior state until the result is accepted.

[TK-DEC-398](design/proc-directory.md#tk-linux-proc-auxv-001) exercises
the same [synthetic startup and open](tools/device-tree/test_proc_auxv.py)
as the earlier two-call case. The [new comparisons](tools/device-tree/test_snapshot_read.py)
use independently packed expected bytes.

| Input | Observed result |
| --- | --- |
| Read 304 bytes from slot 4 | Two pieces at displacements 0 and 256. The single return value is 304. The next read returns zero. |
| Positional read at one | 303 bytes. The next sequential read starts at zero. |
| Writable prefix of 257 | A full piece and one byte. The remaining 47 bytes follow on the next call. |
| Missing second receipt | No return value. The next complete read still starts at zero. |
| Six-byte file, two-byte limit | Short, reordered, changed, extra and differently divided receipts fail. The exact receipt advances both aliases together. |
| Wrong reference, offset, count, status or piece sizes | No x86-64 result. Confirmed errors retain the ordinary result rules. |

### Compiler and runner evidence

The initial hosted compiler rejected the captured increment and the
inferred optional natural count. The owner now iterates over indices
and names the integer count before wrapping it. Nested fixture bytes
also need their own declared list types.

Both interpreter calls then agreed on the first piece test. The
first hosted program returned `-11` after its metadata check. The
runner stopped before `-O2`. I followed the [runner](tools/device-tree/test_compiled_policy.py)
and [compiler source](../src/topal-compiler/src/codegen/generator_emit_optional_payload_pointer.rs).
The compiler selected string equality for a pair's list payload.
[Structural equality](../spec/containers.md#topal-type-list-equality-001--structural-list-equality)
requires comparing corresponding entries. The compiler now uses
the declared types for both list payloads admitted by
[the pattern engine](../spec/compiler.md#topal-compiler-regex-001--source-defined-pattern-and-regex-execution).
The [compiler test](../src/topal-compiler/src/codegen/tests/embeds_and_validates_canonical_native_serialization.rs)
checks both payloads and the string control. The original exit code
alone cannot identify a cause.

All five [runner checks](tools/device-tree/test_hosted_comparison.py)
passed with simulated process results. A failed application with
matching output stopped the comparison before the second build.
Two targeted compiler tests passed and the compiler rebuilt under
the approved 1,455 MiB cap with 20 warnings. Compiler formatting
and the Rust file size check passed.

The [ten single-call cases](tools/device-tree/README.md#check-one-snapshot-read-across-pieces)
passed in both interpreter modes and both compiled profiles after
the correction. Fifteen controls passed in directory mode and both
compiled profiles. They covered the two-call descriptor case, four
snapshot checks, four descriptor read checks and six ordinary file
checks. Hosted runs used 512 MiB. Both budgets kept swap disabled.

I self-reviewed compiler selection, position changes and transfer
consistency as high risk. The cases use only synthetic data. They
leave live permissions, physical transfer, fault handling, concurrency
and cleanup open. The [private diagnostic](step-4-status.md#diagnostic-handoff)
remains paused.

## Reading the ordinary vector across launches

The [ordinary launch cases](tools/device-tree/README.md#read-the-ordinary-vector-across-launches)
use the [confirmed process](step-4-runtime-environments.md#publishing-the-saved-vector-with-the-executable)
and the same four inherited descriptions as the earlier 304-byte
profile. The input begins with a synthetic approved entry and a
delegated `self/auxv` name. The descriptor, access, snapshot and
read decisions run through the four kernel modules. The caller
supplies the identity and access observations.

At generation 8, descriptor 4 referred to description 5, serial 1.
One 400-byte request offered all 384 bytes in two pieces of 256
and 128. Confirming just the first piece returned no count. Retrying
from the retained position returned both pieces and a count of 384.
The next read returned zero.

The other case confirmed a read of 201 bytes before a second launch.
Descriptor 4 retained the same reference at generation 9 and delivered
the remaining 183 bytes of the earlier vector. A new open rejected
the old generation's vector. With the new vector it returned
descriptor 5 for description 6, serial 1.

Both cases and the earlier open error control passed with directory
and file interpretation and hosted builds, manifests and outputs at
`-O0` and `-O2` under 512 MiB with swap disabled. The two cases check
17 results, including the complete byte sequences. The test leaves
live access, process scheduling and application copy unverified.

## Compiling the shared read count

[TK-DEC-399 and 400](design/immutable-file-description.md#tk-vfs-read-count-001)
move the calculation shared by the two read paths through the
[isolated compiler check](../src/topal-compiler/src/systems_word_count.rs).
The checked function comes from the complete [file owner](kernel/vfs/immutable-file.t).
At or beyond EOF, the signed difference can be zero or negative.
Only the positive branch uses it as a length. The proof checks both
branches with a lower bound of one for that local on the true branch.
A check of another local cannot establish this fact.

The [six count checks](tools/device-tree/README.md#check-the-freestanding-read-count)
and fifteen neighboring compiler checks passed. LLVM verified the
fresh module before and after dead code removal. All four unsigned
arguments retain their order. Conversion costs at most 96 bytes and
signed subtraction costs at most 256. Adding the 32-byte header gives
a 384-byte temporary bound for the count. The proof rejects a negative
result, a result that could exceed a word and an excessive allocation.
The predicate profile still rejects subtraction.

The compiler rebuilt with 20 warnings. The compiler tests and rebuild
used the approved 1,455 MiB cap. The [eleven hosted comparisons](tools/device-tree/README.md#check-one-snapshot-read-across-pieces)
passed under 512 MiB with both interpreter entry points and both compiler
profiles. Fourteen count examples use a separate intersection of end
positions. The largest numbers are scalar inputs. No storage proportional
to the request is needed. Fifteen controls also passed for the two-call
descriptor case, four snapshot cases, four ordinary descriptor reads
and six immutable file operations. Both budgets kept swap disabled.

I self-reviewed branch refinement, resource bounds and conversion as
high risk. The isolated check does not link, publish or execute the
freestanding code. No bound on a full read, proof of stack usage or
evidence of live copy, ownership or cleanup follows from this calculation.

## Publishing the read result and position

[TK-DEC-401](design/immutable-file-description.md#tk-vfs-snapshot-publication-001)
closes a gap found by tracing the two consumers of a byte receipt.
The [owner](kernel/vfs/immutable-file.t) could expose the next position
before the [adapter](kernel/arch/x86_64/vfs/descriptor-arguments.t)
accepted the result. For example, a portable owner can offer `abcdef`
in three two-byte pieces. Even with an exact receipt, x86-64 must
reject this split because each piece before the last must contain
256 bytes. Advancing by six would make the next reader see EOF.

The owner now keeps both positions pending. The adapter returns its
decision with the fields it checked. The owner checks that report and
publishes the transition and signed result together. In the
[synthetic case](tools/device-tree/test_snapshot_read.py), a rejected
split and then a refused transfer leave `ab` available. Accepting
those two bytes makes `cd` the next offer. Ten missing or mismatched
approvals also withheld the result. An exact approval returned six.
A separate check distinguishes a refusal from an accepted zero at EOF.

The first directory comparison rejected a pair containing a typed
record and an optional result with `E-FUNCTION-RESULT-TYPE`. The
adapter now returns a single record including the decision. The
owner also packages three inputs as one tuple to respect Topal's
two-operand limit. The nested record result remains unqualified.
This change leaves the core language rules intact.

All [fourteen cases](tools/device-tree/README.md#check-one-snapshot-read-across-pieces)
passed with both interpreter entry points and both compiler profiles
under 512 MiB. Fifteen controls passed under the same limit, covering
four snapshot cases, four descriptor reads, six ordinary file cases
and the two-call descriptor case. All 21 selected compiler tests passed
again against the updated sources under 1,455 MiB. Swap remained disabled.

I self-reviewed the state change and result binding as high risk.
Identical reports alone cannot establish that they came from the
same invocation. Live serialization, copy, fault handling and cleanup
remain open. The [private diagnostic](step-4-status.md#diagnostic-handoff)
remains paused.

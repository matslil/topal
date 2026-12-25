# Step 4 boot namespace in Topal

[TK-DEC-340](design/source-namespace.md) gives the [directory owner](design/directory-description.md#tk-vfs-directory-listing-001)
real lookup results in the hosted application. The earlier comparisons
supplied the expected root and `/bin` rows directly. Now the caller
resolves a pathname and keeps the independent rows for comparison.

## Data flow

1. The [Linux binding](kernel/linux/boot-namespace.t) declares the boot
   objects. The caller supplies the member size and selects whether
   the RAM filesystem is present.
2. The [VFS](kernel/vfs/namespace.t) checks the ordered tree. It walks
   copied bytes and selects an object by path or by an already resolved
   descriptor identity. Both routes use the same metadata function.
   Link counts and listings use the same direct-child selection.
3. Linux supplies the type codes and next cookies. The [x86-64 adapter](kernel/arch/x86_64/vfs/dirent64.t)
   measures the optional listing. The same adapter handles the
   [Device Tree binding](design/firmware-directory-objects.md).
   A missing listing remains absent through open. A present empty list
   opens successfully.
4. The owner retains the listing through [two aliases](step-4-device-tree.md#encoding-pages-across-aliases).
   The first read confirms 48 bytes for the dot entries. The second
   alias stages the remaining records and receives a simulated refusal.
   The first retries the same bytes after the second closes.

| Path in the hosted caller | Profile | Object | Directory links | Bytes after the dot entries |
| --- | --- | ---: | ---: | ---: |
| `/` | Original boot view | 3 | 3 | 24 for `bin` |
| `/tmp/..` | With RAM filesystem | 3 | 4 | 48 for `bin` and `tmp` |
| `/bin/../bin//.` | With RAM filesystem | 4 | 2 | 32 for `busybox` |

The initial selection follows the [read-only profile](step-4-reusable-readonly-namespace.md).
The [later provider](../src/topal-compiler/src/systems_process_namespace.rs)
includes the [temporary directory](design/owned-volatile-files.md#namespace-and-creation).
Of these two selections, only the latter has a fourth root entry. A child request such
as `/tmp//./a//../bin/` yields owner 6 and the exact suffix `a//../bin/`.
A lookup that reaches `/tmp` itself yields the delegated directory.
The immutable service supplies neither its live metadata nor its contents.

## Reading the system tree

[TK-DEC-341](design/firmware-snapshot-identities.md#tk-vfs-firmware-namespace-001)
adds a third, synthetic view. The [firmware index](kernel/vfs/firmware-identities.t)
retains the original bytes with each property. The Linux binding adds
`sys`, `firmware` and `devicetree` as directories 18, 19 and 20.
The [VFS](kernel/vfs/namespace.t) checks every row before admitting the
combined namespace. All pathnames here are Topal byte lists.

The [fixture](tools/device-tree/published_directory.py) starts with
a padding token. Its root at structure offset 4 becomes object 101
at `/sys/firmware/devicetree/base`. Its parent is object 20. The
[hosted comparisons](tools/device-tree/README.md#check-the-system-tree-by-path)
use `0555` for directories and `0444` for properties as fixture inputs.

| Name within `base` | Object | Observed result |
| --- | ---: | --- |
| `flag` | 103 | A present file of length zero |
| `zero` | 104 | One zero byte, then an empty read at position one |
| `port@2` | 102 | A directory with two links whose parent is 101 |
| `unknown` | | Missing name and no property data |

The [transfer test](tools/device-tree/test_directory_transfer.py)
resolves `base` and uses the same open, duplicate and retry sequence
as the boot directories. The two dot entries occupy 48 bytes and the
three children occupy 80. The [standalone listing](step-4-device-tree.md#published-directory-modules)
and the pathname route both match all 128 independently packed bytes.
Another tree contains two four-byte properties named `raw`. Reading
the child at position one returns `ff 80 00`, while a full read of its
parent's property returns `64 61 74 61`.

A property and child both named `clock` under `port@2` produce
`TreeConflict` in the standalone service. The combined namespace
rejects the whole candidate, including its valid prefix. The previous
boot namespace still resolves `/bin/busybox` independently. A missing
index or inconsistent file kind, length or link count yields no bytes.
Matching metadata cannot prove snapshot identity or grant access.
The owner must keep the original index, tree and authorizations together.

## Reading through two file references

[TK-DEC-342](design/immutable-file-description.md) adds a [Topal file description](kernel/vfs/immutable-file.t)
to the hosted path. The owner checks the reference and the full signed
interval before selecting bytes. The caller supplies the observation of
how many bytes were delivered. Only the exact positive selection can
advance a sequential position.

The [eight comparisons](tools/device-tree/README.md#check-reads-through-file-aliases)
passed in the interpreter and both hosted x86-64 builds. With `abcd` and
two references to description 11, the following operations share one
position.

| Reference | Operation | Observed reply | Shared position |
| ---: | --- | --- | ---: |
| 1 | Read two | `ab` | 2 |
| 2 | Read two at offset one | `bc` | 2 |
| 2 | Read three, receiver refuses | `TransferRefused` | 2 |
| 1 | Read three, receiver accepts two | `cd` | 4 |
| 2 | Read one | Empty | 4 |
| 2 | Read one at offset zero | `a` | 4 |

Another open starts independently at zero. Closing a reference removes
it permanently from that description. A new duplicate gets serial three
after serial two closes. The final close returns `InactiveFile`. The
checks also reject 11 invalid openings, an overflowing full interval
even at EOF and incorrect confirmations including a positive short count.
A 258-byte fixture returns 256 bytes then two. A second profile limits
each read to two bytes and the offset to five.

The integration case resolves `/sys/firmware/devicetree/base/port@2/../zero`
through the same namespace and opens the retained one-byte property.
After a refusal, a successful sequential read reaches EOF for both
aliases. A positional read still gets the zero byte. The empty flag
opens at EOF. The unrelated boot member has no firmware backing and
fails this opening. This models serialized transitions with trusted
inputs. Live file identity, ordering of native access checks, staging
and copying need their own evidence.

## Seeking through an alias

[TK-DEC-343](design/immutable-file-description.md#tk-vfs-immutable-seek-001)
adds three seek origins to the [same file owner](kernel/vfs/immutable-file.t).
The [hosted cases](tools/device-tree/README.md#check-file-seeks) passed
in the interpreter and both x86-64 builds. With `abcd`, a seek from
the end by −1 through reference two selects position three. Reference
one reads `d`. A seek to seven followed by an end-relative seek of zero
returns four. The file did not grow.

The owner accepts position 2⁶³ − 1. There a zero-byte read succeeds
and a one-byte request fails the full interval check. A positional read
at one still returns `b` and preserves the shared position. Both +1
and −2⁶³ relative to the maximum fail and leave the maximum intact.
Subtracting 2⁶³ − 1 returns to zero. A closed reference wins over an
unsupported origin. A different open stays at zero.

The property test also seeks back one from the end of `zero`, then
reads the zero byte through the other alias. Seeking one past the end
of `flag` leaves its size at zero. These are ordinary Topal operations
on retained bytes. Live descriptor lookup and syscall translation
remain unverified for this implementation.

The [compiler checks](../src/topal-compiler/src/systems_word_predicate.rs)
use the exact two magnitude predicates from the file owner. They
verify argument order, Boolean result conversion and LLVM before
and after unused globals are removed. The [numeric runtime](../spec/systems-profile.md#topal-systems-numeric-runtime-001--owned-temporary-numeric-runtime)
reports the following conservative temporary bounds in bytes.

| Predicate | Widest operand in bits | Arguments | Evaluation | Header | Total |
| --- | ---: | ---: | ---: | ---: | ---: |
| `file-advance-fits?` | 65 | 72 | 320 | 32 | 424 |
| `file-retreat-fits?` | 64 | 48 | 0 | 32 | 80 |

These are separate checks with unsigned 64-bit inputs. The backward
case receives the already computed magnitude. Neither check covers
native signed decoding, choosing the origin, the complete state
transition, stack use, publication or execution of the generated LLVM.

## Observing an immutable file

[TK-DEC-344](design/boot-stat.md) keeps the original permission bits
with the object, kind, size and link count at open. The [Linux binding](kernel/linux/boot-namespace.t)
supplies ownership, mode and storage information for the immutable
boot view. The [target encoder](kernel/arch/x86_64/vfs/stat.t) checks
the widths and writes the [144-byte layout](knowledge/x86_64/abi-and-entry.md#lk-x64-stat-layout-001--native-stat-records).
The [six hosted cases](tools/device-tree/README.md#check-boot-stat-records)
matched independent expectations in the interpreter and both builds.

| Selection | Inode | Mode | Links | Size | Units of 512 bytes |
| --- | ---: | --- | ---: | ---: | ---: |
| Original root | 3 | `040755` | 3 | 0 | 0 |
| Root with `tmp` | 3 | `040755` | 4 | 0 | 0 |
| `bin` | 4 | `040755` | 2 | 0 | 0 |
| Boot member by name | 5 | `0100755` | 1 | 2,024,544 | 3,955 |
| Four-byte stand-in by name and through both references | 5 | `0100755` | 1 | 4 | 1 |

The four-byte case seeks through one alias, observes both, reads to
EOF and closes the first reference. The second keeps the same record.
Closed, foreign and released references yield no record. A different
file with permission bits `0440` retains them through a read of `bc`.
Missing and delegated names give no local record. The encoder also
rejects 20 absent or invalid inputs without returning a prefix.

Only the fixture's dense storage policy derives blocks from file size.
No live sysfs, sparse allocation, timestamp update or guest copy follows
from these comparisons.

## Observing metadata with newfstatat

[TK-DEC-355](design/boot-stat.md#tk-x64-stat-at-001) connects the
[x86-64 argument decoder](kernel/arch/x86_64/vfs/stat.t) to the
[retained namespace](kernel/vfs/namespace.t), the [original slots](kernel/vfs/descriptors.t)
and [live file facts](kernel/vfs/immutable-file.t). All [seven cases](tools/device-tree/README.md#check-newfstatat-metadata)
passed with the interpreter and hosted x86-64 builds at `-O0` and `-O2`.

| Synthetic request | Observed result |
| --- | --- |
| Null or copied empty name at cwd `/bin` with `AT_EMPTY_PATH` | Inode 4, mode `040755`, two links |
| Same two names without the flag | Incomplete copy for null, empty name for the terminator |
| Present input with no readable byte and valid flags | Incomplete copy even with `AT_EMPTY_PATH` |
| Unknown flag and a saved name error | Flag rejection before consuming the name error |
| Empty selection on a nonnegative descriptor with the empty flag and an extra unknown bit | Direct descriptor observation or invalid base for an absent slot |
| Empty selection on a negative descriptor with the same flags | Flag rejection |
| Absolute `/tmp/child/../bin` with an unrelated descriptor | Delegated object 6 keeps `child/../bin`, no local record |

The [owner comparisons](tools/device-tree/test_stat_at.py) fill a
two-slot table with two references to one description. Both the table
and completion profile use the same test capacity. The native profile
retains sixteen slots. After reading `ab`, observing the second file
reference and observing the absolute name each produced all 144
expected bytes for inode 5. The next read returned `cd`. A stale
reference or a different size or mode withheld the result. For the
directory, empty and relative names yielded inodes 4 and 5 respectively.
The next listing resumed at index 2 and cwd remained root.

Twelve neighboring comparisons passed, covering all six boot stat
cases, three `openat` cases, delegated lookup, open and lifetime.
The [compiler predicate checks](../src/topal-compiler/src/systems_word_predicate.rs)
include the immutable owner source. The five predicate and five
window checks passed after recompilation. They exercise selected
compiler decisions in isolation.

At `fa98138eeafe`, the compiler differed from the
[pinned ordering](design/boot-stat.md#tk-x64-stat-at-001) on combined
failures. With `AT_FDCWD`, an empty string and flags `1`, the Topal
model rejected the flag but the compiler chose `ENOENT` first.

## Preserving name errors until flag admission

[TK-DEC-356](design/boot-stat.md#tk-x64-name-acquisition-001) corrects
the [compiler decisions](../src/topal-compiler/src/systems_namespace_acquisition.rs)
for those combined failures. The [copier](../src/topal-compiler/src/systems_namespace_walk.rs)
still checks every byte before reading, keeps its 4096-byte bound and
checks the next address. Only a terminator yields a length. On failure
the result holds a saved error instead of the partial length. An
inaccessible first byte therefore cannot select a descriptor.

| Input to the compiler decision | Selected outcome |
| --- | --- |
| Empty string, `AT_FDCWD`, flags `1` | `EINVAL` |
| Empty string, `AT_FDCWD`, flags `0` | `ENOENT` |
| Empty name with `AT_EMPTY_PATH` and an unknown bit | Nonnegative descriptor goes to its owner. Negative base gives `EINVAL` |
| Unreadable byte or missing terminator with valid flags | `EFAULT` or `ENAMETOOLONG` |
| Same acquisition failure with an unknown flag | `EINVAL` |

The six callers requiring immediate rejection are
[open and chdir](../src/topal-compiler/src/systems_process_namespace.rs),
[unlink](../src/topal-compiler/src/systems_namespace_named.rs),
[both transaction names](../src/topal-compiler/src/systems_namespace_transactions_native.rs)
and [inode mode changes](../src/topal-compiler/src/systems_inode_services.rs).
Only `newfstatat` defers the error. Application errors still route
through the existing cleanup. A result outside both the valid lengths
and the two failure codes takes the existing fatal path. No additional
copy or call frame is needed.

The [compiler tests](../src/topal-compiler/src/systems_namespace_acquisition_tests.rs)
interpret the ordered comparisons on numbers. They cover all 4096
valid lengths for ordinary consumers, two failure codes, inconsistent
results, every individually unsupported flag bit and the signed base
boundary. [The lab guide](labs/qemu/x86_64/debugging.md#check-compiler-name-decisions)
identifies what to compare.

All four scalar tests and ten isolated predicate and window tests
passed. The hosted compiler rebuilt. The seven [Topal comparisons](tools/device-tree/README.md#check-newfstatat-metadata)
passed with the interpreter and both compiler profiles. A separate
interpreter rebuild under 512 MiB ran out of memory while compiling
`topal-language`. The comparisons used the existing interpreter.
Its 143 recorded source inputs were present and no newer than the
executable. The six input crates, workspace manifest and lockfile
were unchanged since `327c685fc785`, which preceded that build.

No guest ran. Native linking, code size, guest error precedence,
destination checks, publication and erasure still require separate
verification.

## Completing a stat request

[TK-DEC-357](design/boot-stat.md#tk-vfs-stat-result-001) takes a
[descriptor or pathname observation](kernel/vfs/namespace.t) through
[boot attributes](kernel/linux/boot-namespace.t) and the [x86-64
record owner](kernel/arch/x86_64/vfs/stat.t). A caller retains the
observation while the same serialized owner handles the transfer.
The low word for `AT_FDCWD` selects cwd only for `newfstatat`.
For `fstat` it requests slot 4,294,967,196 and the empty table
confirms `EBADF` even with a zero-byte destination.

| Input | Private candidate | Application result |
| --- | --- | --- |
| Missing component, zero writable bytes | None | −2, no bytes |
| Valid local object, 143 writable bytes | None | −14, no bytes |
| Valid local object, 144 or more writable bytes and matching receipt | All 144 bytes | Zero and all 144 bytes |
| Receipt missing, short, long or wrong at the last byte | All 144 bytes | Withheld |
| Delegated name, stale owner or incompatible facts | None | Withheld |

The [comparisons](tools/device-tree/README.md#check-stat-delivery)
use the independent [LP64 record](tools/device-tree/test_boot_stat.py)
for both successful and conflicting receipts. The expected file size
is four. A 143-byte destination failed after reading `ab`. A complete
request through the alias then matched the record by absolute name.
Both references retained status 32768 and the next read returned `cd`.
For the directory, `fstat` and an empty-name observation agreed on
the record for inode 4. The next listing started at index 2.

All seven delivery cases and fifteen related cases passed in the
interpreter and hosted x86-64 builds at `-O0` and `-O2`. These included
the seven selection cases, six earlier encoder checks and two
comparisons of open failures. Matching bytes cannot establish the
origin or freshness of a transfer. The service must keep the original
request and owner together. No live user mapping, guest copy or
erasure was exercised.

## Selecting a working directory

[TK-DEC-345](design/source-namespace.md#tk-vfs-cwd-001) keeps the selected
directory in the admitted namespace. No host paths take part. The
[ten comparisons](tools/device-tree/README.md#check-a-working-directory)
passed with the interpreter and both hosted x86-64 profiles.

| Input to the source modules | Observation |
| --- | --- |
| Start at root and enter `bin/../bin//.` | The absolute name is `/bin`. |
| Try `busybox` and then `x/..` | A regular file and a missing name both leave `/bin` selected. Relative lookup of `busybox` still finds object 5. |
| Enter `/tmp` and request `x//../bin` | The delegated owner gets the exact suffix. The caller stays in `/tmp`. |
| Enter `port@2` in the synthetic Device Tree and try `../flag` | The property resolves to 103 but cannot replace directory 102. The name still ends in `/base/port@2`. |
| Choose one of two identically named directories with bytes `ff fe` | The name includes the selected parent and preserves both bytes. |

The [owner](kernel/vfs/directory.t) reads the two dot entries in 48 bytes.
After the first reference closes it cannot select a directory. The other
alias still selects object 4, reads the 32-byte `busybox` entry and can
identify the same directory at end of listing. After final close neither
reference can select it again. The process keeps `/bin`. A replacement
name of identical width, a wrong width and a malformed self entry
each fail their own check.

The [VFS](kernel/vfs/namespace.t) uses `fold` and `prepend` to visit children
before parents. The hosted compiler rejects `reverse` on these seven-field
rows. The [Linux binding](kernel/linux/boot-namespace.t) includes the
terminator in the required count. Four bytes for `/bin` give a range error
before delivery. Five suffice with exact confirmation. Missing, short and
excess confirmations return no bytes.

With the same modules, the six directory transfer cases for retained
rows, listing validation, absent listings, `/bin` and both root views
passed. The eight namespace cases, six stat cases and four isolated
compiler checks passed as well.

These are source comparisons of retained values and simulated delivery.
They establish no live descriptor authority, access checks, exec or exit
behavior, allocation bound or transfer into user memory.

## Changing directory through a process descriptor

[TK-DEC-365](design/source-namespace.md#tk-vfs-cwd-call-001) connects
the [working directory calls](knowledge/x86_64/abi-and-entry.md#lk-x64-cwd-001--working-directory-calls)
to the [source owner](kernel/vfs/namespace.t). Both paths retain the
original working directory until `cwd-finish` receives a permission
decision for the selected object. Extract the resulting state and
return value together with `cwd-after` and `cwd-number`.

* `chdir` starts with `namespace-copy`. Use `cwd-by-path` with the same
  copy and lookup error codes as open. A regular file, a missing name,
  an empty path and an unreadable prefix all leave cwd intact. The
  temporary mount point can be selected. A suffix delegated to another
  owner leaves the request unresolved.
* `fchdir` uses `decode-descriptor` and `slots-io-source`. The
  [adapter](kernel/arch/x86_64/vfs/descriptor-arguments.t) shares slot
  and inherited type checks with directory enumeration. A confirmed
  missing slot gives `EBADF` and a confirmed file gives `ENOTDIR`.
  The value corresponding to `AT_FDCWD` is an ordinary descriptor here.
* `directory-cwd-observation` checks the live serial and canonical
  rows. `boot-cwd-identity` binds the dot entry to that exact reference.
  `descriptor-cwd` and `cwd-by-descriptor` require the observed slot,
  description, serial and local directory to agree. The directory
  cursor stays with its owner.

In the [alias case](tools/device-tree/README.md#check-working-directory-calls),
the first two entries take 48 bytes. Closing the original leaves the
duplicate at slot 5. A failed image replacement retains that alias.
Selecting it and reading again gives the 32-byte `busybox` record.
A successful replacement closes the alias. Attempting to select slot 5
now returns `EBADF`. The working directory still resolves `busybox`
to object 5. These comparisons model the descriptor changes with
explicit outcomes. They do not execute a replacement image.

Reusing slot 4 for a file changes the description from 5 to 6 while
both first serials are one. A stale report gives no result. Only the
current file establishes `ENOTDIR`. A confirmed permission denial gives
`EACCES`. Missing permission evidence or a reply for another object
gives no result. Two negative controls originally returned success for
a zero error or denial code. The common failure path now accepts only
negative codes. Both controls keep the old directory and withhold the
return value.

## Returning the current name

[TK-DEC-366](design/source-namespace.md#tk-linux-cwd-delivery-001)
uses the [Linux binding](kernel/linux/boot-namespace.t). Decode the
full unsigned size, pass `cwd-name` to `boot-cwd-plan` and inspect
`boot-cwd-required` before asking for a writable prefix. Pass the
complete reported bytes to `boot-cwd-result`.

| Observation | Result |
| --- | --- |
| Length 4096 before the final zero, even with size zero | `ENAMETOOLONG` |
| `/bin` with size four, regardless of available space | `ERANGE` |
| Size five and four writable bytes | `EFAULT` |
| Size five and no capacity report | No result |
| Receipt contains `/tmp` instead of `/bin`, both terminated | No result |
| Size 2³² and the exact terminated `/bin` | 5 |

Twelve arithmetic cases compare the exact sum with a separate strict
inequality. The [compiler check](../src/topal-compiler/src/systems_word_predicate.rs)
verifies LLVM for `boot-cwd-fits?`. The sum needs 65 bits for full-width
inputs. Its 400-byte allocation bound applies only to this comparison.

The [Device Tree case](tools/device-tree/test_cwd_calls.py) opens
`/sys/firmware/devicetree/base` at slot 4 with description 5. The
directory identity is 101. After `fchdir`, relative `chdir` selects
`port@2`, object 102. Trying `../zero` gives `ENOTDIR`. The property
still resolves to object 104. The returned absolute name still ends
with `/base/port@2` and includes the final zero.

### Resource failure and verification

The first Device Tree comparison stopped before the compiler input
was written. The validation scope reported an out-of-memory kill at
512 MiB. [Function declarations](../src/topal-language/src/source/execution.rs)
clone the source. [Invocation scopes](../src/topal-language/src/source/session_evaluate_block.rs)
clone the function table. Each source clone previously copied both
the normalized module text and its line index. [Shared source snapshots](../src/topal-source/src/lib.rs)
now retain both immutable buffers. The source test checks sharing,
normalization, slicing and Unicode positions after the original drops.
This changes storage only. The rule remains
[TOPAL-SYN-SOURCE-001](../spec/syntax.md#topal-syn-source-001--source-decoding).

After rebuilding the tools, the unchanged example passed under the
same cap. A repeat with [the named validation scope](../.agents/skills/topal-debug/references/toolchain.md#check-one-validation-scope)
reported a 133.1 MiB peak for the whole comparison. This measurement
applies to that input and build. It establishes no general bound.

All fourteen [call cases](tools/device-tree/README.md#check-working-directory-calls),
ten earlier [working directory cases](tools/device-tree/README.md#check-a-working-directory)
and ten [directory descriptor cases](tools/device-tree/README.md#check-directory-descriptors)
passed at 512 MiB in the interpreter and hosted x86-64 builds at
`-O0` and `-O2`. All 16 source, 100 syntax and 23 selected compiler
checks passed. Compiling the separate shared frontend test binary
first exhausted 512 MiB. The build alone used the approved 1,455 MiB
compiler budget and peaked at 806 MiB. All three named module tests
then passed at 512 MiB. Formatting and source size checks passed.
Clippy completed with warnings, including 1,120 in the compiler library.

The [native provider](../src/topal-compiler/src/systems_process_namespace.rs)
still selects among root, `/bin` and `/tmp` separately. These comparisons
use a serialized snapshot, supplied permissions and synthetic deliveries.
They leave native integration, actual access control, user copies, image
replacement, terminal erasure and a fresh kernel boot unverified.

## Keeping comments in scope

Two diagnostics appeared before any file operation could run.
In [the file owner](kernel/vfs/immutable-file.t) a comment just before
`FileData` separated it from its `Union` and produced `E-STATE-FIELD-CONTEXT`.
In [the stat encoder](kernel/arch/x86_64/vfs/stat.t) a comment before
the last field put `storage` out of scope and produced `E-UNBOUND-NAME`.

The [shared example](../examples/language/comment-layout.t) isolates both
cases using an integer and two alternatives. The parser now compares
lines of code and leaves the final newline of a `Union` to the enclosing
statement list. The original tokens and source locations remain available
to other tools. The [tests](../src/topal-syntax/src/parser/tests/comment_layout.rs)
also check a real dedent, a missing body and an invalid comment marker
under [the existing layout rules](../spec/syntax.md#topal-syn-lex-001--tokens).

The example returned `(42, 1)` and passed both hosted compiler profiles.
With the comments back inside the two declarations, all 12 file cases,
six stat cases and eight namespace cases passed in the interpreter and
both hosted builds. The four isolated compiler checks also passed.
This tests parsing and ordinary source behavior without a guest.

## Verification and limits

The [focused comparisons](tools/device-tree/README.md#check-the-boot-namespace)
use the interpreter and both hosted x86-64 profiles. They check the
following distinctions.

- The parent of `/bin` and the parent of root are both inode 3. Absolute
  names ignore a missing or regular-file base. Relative names distinguish
  invalid base, non-directory traversal and missing components. A final
  slash on a regular file fails.
- The executable reports inode 5 and mode `0100755` with the supplied
  length, including both 2,024,544 and zero. The first size comes from
  the [recorded application case](step-4-reusable-readonly-namespace.md).
- All 24 invalid tree cases fail before lookup. A different tree rooted
  at inode 91 distinguishes identically named children of different
  directories. A 255-byte name containing `ff` succeeds. The next
  byte exceeds the component limit. An earlier lookup error survives
  an overlong later component.
- A regular file, delegated directory or missing path cannot become an
  empty local directory. The transfer checks compare every staged byte
  with independently packed records.

These checks use fixed byte lists and simulated delivery. They establish
no native copy, descriptor rights, allocation, backing access, live
mount, execution of these modules by the kernel, or guest boot. The
existing native provider remains in place. The source walk uses linear
table searches and immutable lists. A live implementation still needs
work and storage bounds and a retained namespace owner.

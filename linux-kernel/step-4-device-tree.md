# Step 4 Device Tree input

## From board source to a description

The [x86-64 fixture](labs/qemu/x86_64/device-tree/board.dts) describes a
synthetic bus and a disabled console. The standard Device Tree compiler
resolves the label in the alias and produces a DTB. The [Topal decoder](kernel/firmware/device-tree.t)
reads that data without knowing which nodes describe devices. This exercises
[LK-DT-001 and LK-DT-002](knowledge/common/device-tree.md) with the separation
of discovery and binding in [TK-KERNEL-DRIVER-001](design/topal-kernel-architecture.md#tk-kernel-driver-001--devices-and-drivers).

The wire rules come from the [flattened format](https://devicetree-specification.readthedocs.io/en/stable/flattened-format.html)
and the [node and property definitions](https://devicetree-specification.readthedocs.io/en/stable/devicetree-basics.html).
The implementation and fixtures are independently authored under
[TK-LICENSE-001](design/license-and-provenance.md). The installed compiler
and its generated blob stay outside source control.

| Linux 7.2.9 responsibility | Topal representation and evidence |
| --- | --- |
| `scripts/dtc/` | Use an external `dtc` with output version 17. The installed tool is a test dependency, independent of the pinned Linux source. |
| `drivers/of/fdt.c` | `decode` consumes one bounded list of octets. It checks big-endian header fields, section order, alignment, reservation ranges and termination before walking the structure. |
| `drivers/of/base.c` | The result contains the boot CPU ID, ordered reservation pairs, nodes and properties. A node has a blob-local structure offset, parent offset (−1 for the root) and full name. A property has an owner offset, key and raw value. A structure offset has no identity across blobs and is distinct from a phandle. |
| `drivers/of/address.c` | `describe` retains each local register and checks its complete span through nested simple buses. |
| Provider argument parsing in `drivers/of/base.c` | `references` builds an index of node handles and resolves ordered lists using a separate count property for each binding. |
| Fixed clock binding | `fixed-clock` takes the property table and one provider offset. It returns a typed description or a diagnostic without registering a service. |
| Device Tree file contents in `Documentation/ABI/testing/sysfs-firmware-ofw` | `firmware-lookup` walks the component names of one decoded system tree. `firmware-read` returns the full length and the requested slice of the original property. |
| DMA, interrupt translation and population | Separate consumers must interpret the retained properties with their bindings. No part of this decoder creates a device or grants access to resources. |

The walker skips NOPs and consumes each payload as a unit. A child ends
its parent's property list. Closing a node restores its parent. A complete
tree requires one unnamed root, balanced nesting and one final end token.
Duplicate sibling names and duplicate keys on a node are rejected. A key
can start inside a shared string. The walker checks the complete span and
padding before slicing a property. Arithmetic uses exact integers, including
the exclusive end of a 64-bit reservation. This profile rejects zero-length
reservations other than the all-zero terminator.

The return value is optional. On rejection the caller receives no partial
tree. Version 17 requires compatibility field 16. A later version declaring
compatibility with 16 or 17 must still satisfy all checked layout rules.
The later-version control uses the same layout with a synthetic header.

The [hosted wire checks](tools/device-tree/test_compiled_policy.py) call
`valid-header?` and `reservations` separately. The interpreter and x86-64
Linux builds at `-O0` and `-O2` accepted both header controls and rejected
the same 18 invalid headers. Eight reservation tables checked the ordered
ranges and the two flags independently. A missing or partial terminator
leaves `done` false. An invalid range remains in the internal result with
`valid` false. The complete reader requires both flags before walking the
tree. The checks include adjacent ranges ending exactly at 2⁶⁴, overflow,
overlap and unused space after the terminator.

### Compiled structural decoding

The [shared wire cases](tools/device-tree/test_device_tree.py) exercise
`decode` from the first octet through the last token. On five valid trees,
the [compiled comparison](tools/device-tree/test_compiled_policy.py) checked
the complete CPU number, ordered reservations, node offsets and parents,
and property ownership, names and contents. In one fixture the root owns an
empty flag. Its child at structure offset 20 owns the two bytes 0 and 255.
The same tree has boot CPU 4,294,967,295 and a one-byte reservation starting
at 2⁶⁴ − 1. This distinguishes a large unsigned value from a negative parent
offset and an empty property from an absent entry.

The interpreter and hosted x86-64 builds at `-O0` and `-O2` returned `None`
for 18 invalid headers, four invalid reservation tables, 15 malformed node
structures and 12 property errors. Even a late failure discards the entire
tree. These are synthetic inputs. The [complete report](#compiled-device-tree-report)
also covers all five board layouts.

An [end-to-end binding check](tools/device-tree/test_compiled_policy.py)
passes the decoded property table to `fixed-clock` for the oscillator
at offset 8. Two cells containing 1 and 7 give 4,294,967,303 Hz with
explicit zero accuracy and no output name. An empty frequency produces
`InvalidFrequency`. Replacing the final end token with a close token
produces `MalformedTree` in the test application before it calls the
binding. This last result remains distinct from every clock diagnostic.

### Compiled Device Tree report

The [hosted comparison](tools/device-tree/test_compiled_policy.py) calls
`solve` on a complete decimal input. It checks the raw tree, node views,
provider references, fixed clocks and consumer selections together. The interpreter and
ordinary x86-64 Linux applications built at `-O0` and `-O2` must produce
the same complete value as the [fixture expectations](tools/device-tree/test_device_tree.py).

| Fixture | Report observations |
|---|---|
| Empty root | A valid tree, an available root and empty provider and clock tables |
| 546-byte board | The reservation above 4 GiB, four nodes, 14 properties and a disabled console translated to 0x1008 |
| 504-byte provider board | Two handle definitions, five ordered references including a repeated clock, the disabled controller and a 24 MHz oscillator |
| 351-byte [cycle](labs/qemu/x86_64/device-tree/cycle.dts) | Both client requests, the two reciprocal references and the disabled node's separate oscillator reference |
| 341-byte [shared clock](labs/qemu/x86_64/device-tree/fixed-clock.dts) | Two requests for handle 21 and one clock at 4,294,967,303 Hz with accuracy 25 ppb and output name `reference` |
| 450-byte [clock ancestry](labs/qemu/x86_64/device-tree/clock-ancestry.dts) | Five resolved references, two blocked consumers and an independent request for a zero-rate source |

For each board, the test assembles bytes from fixed node, property
and reservation constants. Before calling `solve`, it compares the digest
with the [recorded output of dtc](#hosted-verification). A separate
interpreter check reads newly compiled board data. The hosted compiler
checks fixed inputs only. They leave arbitrary external input, boot-time
delivery and service registration open. The cycle case checks the
resolved references. The [cycle classification](#cycles-in-resolved-references)
and [clock acquisition](#acquiring-two-clock-references) checks are separate.

The provider cases include seven identity checks, one case with three
different argument-count errors and six failed reference lists. A valid
reset list remains intact beside a failed clock list. These comparisons
check the [diagnostic offset and reason](#failed-provider-lookups) and
the absence of partial results. Two short final octets, an out-of-range
value, a nondigit and an unclosed root each yield `None` for the whole report.

## Reading the raw boot file

[TK-DEC-372](design/device-tree-files.md#tk-linux-boot-fdt-001) adds
the raw `/sys/firmware/fdt` view described by [LK-DT-006](knowledge/common/device-tree.md#lk-dt-006--raw-boot-tree-file).
The [binding](kernel/linux/boot-fdt.t) compares the retained reference
with a new checksum of the supplied publication image. It also checks
the complete extent with the [decoder](kernel/firmware/device-tree.t).
The [boot namespace](kernel/linux/boot-namespace.t) can now have the
raw file alone, the system tree alone or both under the same parent.

The [hosted cases](tools/device-tree/README.md#check-the-raw-boot-file)
compare a most-significant-bit-first calculation in Topal with an
independent reflected CRC implementation in Python. The standard
Device Tree compiler from Fedora's `kernel-devel-7.3.6-200.fc44.x86_64`
produced the exact [546-byte fixture](#hosted-verification). Its version
is a build input, separate from the Linux 7.2.9 compatibility baseline.
Only fixed, digest-checked values entered the Topal source.

All eight raw file cases passed in the file and directory interpreters
and in hosted builds at `-O0` and `-O2`. Seven existing [namespace
cases](tools/device-tree/test_firmware_namespace.py) passed in directory
mode and both hosted builds. Each suite ran under a 512 MiB limit.

The [application](tools/device-tree/test_boot_fdt.py) checks the decoder
directly on empty input as well as through the binding. The compiler
[selects modules](../spec/compiler.md#topal-compiler-library-module-selection-001--selective-source-graph)
by their complete path in the application. An earlier caller only named
the binding and failed selection. The successful cases establish no
support for loading an indirect dependency alone. See the [source
selection guide](../.agents/skills/topal-debug/references/toolchain.md#review-the-selected-source-files).

| Question | Observation |
| --- | --- |
| Can unchanged nodes hide a changed file? | Two blobs differing only in unused string bytes decode identically. The second returned `ChangedFdt` against the first checksum. |
| Can a matching CRC override a length mismatch? | The reference for the malformed image matched. The decoder still rejected it. |
| Can a failed join publish a prefix? | An occupied number, duplicate name, wrong ancestor or short reservation left the candidate unavailable. |
| Does the raw file replace property data? | The raw file had object 11 and mode `0400`. The two-byte property had object 102 and mode `0444`. Each reader rejected the other object. |
| Can a caller omit access evidence? | Missing, denied and wrong-object decisions yielded no backing. Changing any metadata field also failed. |
| Which bytes reach a read? | The immutable file returned the magic, then the final five bytes through a positional request, then the length field at the unchanged sequential position. All board bytes matched separately. |

I assessed publication as high risk and reviewed the data flow from
the owner-supplied checksum through the matching access decision.
These checks use synthetic owner observations. Trusted acquisition,
early sanitization, reporting a warning, credential enforcement,
atomic mount adoption and guest reads remain open. No host firmware,
driver, physical memory or guest image was used.

### Cost of the checksum

The first hosted arithmetic implementation exceeded the 512 MiB limit
on the small checksum test. [Integer division](../src/topal-compiler/src/runtime/value_core.ll)
constructs intermediate quotient and remainder values one bit at a time.
The [hosted compiler](../src/topal-compiler/src/codegen/generator_emit_optional_payload_pointer.rs)
now selects a [direct remainder](../src/topal-compiler/src/runtime/hosted_modulo.ll)
for two positive integers that fit in 64 bits. It reconstructs at most
two unsigned limbs after checking sign and length. All other inputs
take the general path. This preserves [Euclidean arithmetic](../spec/numbers.md#topal-num-int-modulo-001--euclidean-integer-modulo)
and the [exact runtime contract](../spec/compiler.md#topal-compiler-exact-001--finite-exact-number-runtime).
The original small case then passed at a measured 82.3 MiB peak.

The full board still exhausted 512 MiB. The final Topal implementation
shifts 32 Boolean coefficients and converts the result in four groups of eight.
The same full board comparison then passed with a 256.7 MiB peak.
These measurements describe the whole validation scope for each
specific run. They establish no worst-case bound.

I reviewed the arithmetic separately for zero, sign, truncation,
allocation and the independence of the certified kernel runtime.
The [boundary regression](../src/topal-compiler/tests/cli/hosted_modulo.rs)
compared 15 cases to exact Rust results at `-O0` and `-O2`, including
both sides of the 64-bit limit. The [code generation checks](../src/topal-compiler/src/codegen/tests/emits_required_nat_validation_for_dynamic_list_insertion.rs)
kept dynamic failure handling and kernel arithmetic on their existing
paths. The shared runtime digest is unchanged. No assembly or language
change was needed.

### Cost of extracting eight bytes

The [hosted arithmetic helper](../src/topal-compiler/src/runtime/hosted_modulo.ll)
also handles direct `/%` on two positive integers that fit in a word.
Splitting a 64-bit value into octets needs the quotient as well as
the residue. The [general implementation](../src/topal-compiler/src/runtime/value_core.ll)
builds intermediate values for each dividend bit.

For positive operands the unsigned quotient and remainder satisfy
the [Euclidean rule](../spec/numbers.md#topal-num-int-quotient-modulo-001--euclidean-integer-quotient-and-modulo).
Both fit the original width. Convert each back to the canonical
unbounded representation, including zero. The guard checks both
operands before either division instruction. A negative, zero or
wider input takes the exact general path. Dynamic errors and kernel
components retain their original lowering.

The [two compiler tests](../src/topal-compiler/src/codegen/tests/emits_required_nat_validation_for_dynamic_list_insertion.rs)
checked both direct operations, component selection and dynamic
failure selection. The [command-line regression](../src/topal-compiler/tests/cli/hosted_modulo.rs)
compared both operations on twenty operand pairs against Rust's
exact Euclidean results at `-O0` and `-O2`. It verified each
executable against its manifest before running it. All three
tests passed under the 1455 MiB compiler budget. I reviewed this
as high risk for sign, zero handling, truncation and the separation
of kernel arithmetic. These results cover hosted arithmetic only.

## Following the procfs directory link

[TK-DEC-373](design/device-tree-files.md#tk-linux-device-tree-link-001)
uses the [Linux 7.2.9 link contract](knowledge/common/device-tree.md#lk-dt-007--the-procfs-system-tree-link).
The [boot binding](kernel/linux/boot-namespace.t) supplies the Linux
names. The [VFS](kernel/vfs/namespace.t) checks the source owner and
local destination in the same immutable tree. It carries the current
walk and remaining expansions together. The original component rules
still own slash, dot, parent, length and delegation behavior.

The [synthetic mount](tools/device-tree/README.md#check-the-procfs-link)
uses the decoded firmware fixture and the same reserved objects as the
direct sysfs comparison. Delegated directory 7 is procfs and 6 is the
unrelated temporary filesystem. No host paths supply these values.
No new language feature was needed. Named unions carry the walk state
and result together with the allowance, following the pattern already
used by the working directory service.

The first caller combined three long paths in one evaluation. It
timed out in the directory interpreter at 60 seconds. Neither the file
interpreter nor the compiler ran on that attempt. I split the calls
into separate cases with unchanged paths and expectations, keeping
the 60-second command deadline and 512 MiB scope limit. The individual
cases passed. The cost of evaluating all three in one caller remains
unresolved.

| Synthetic observation | Expected and observed result |
| --- | --- |
| Absolute name and component relative to procfs | Both selected directory 101 with 39 expansions left. |
| Final link selected without following | The original 29 target bytes remained intact and the budget stayed at 40. Adding a slash selected directory 101. |
| Followed link then three parents | Directory 18 in sysfs. The walk used the target's ancestors. |
| Forty expansions in a 1,148-byte path | Directory 101 with zero left. |
| A further link in a 1,177-byte path | Following gave `LinkLimit`. Selecting the link itself still succeeded. |
| Another owner, a longer key or an unknown delegated component | The other owner received the exact remaining suffix, including dot components. |
| Missing mount, wrong identity, invalid component or regular file as target | No usable binding. A mount without a published link kept its ordinary delegation. |
| Directory and files through the link | All five entries matched. The empty flag and a one-byte zero property remained distinct. |

Three more [readlink cases](tools/device-tree/test_device_tree_link.py)
checked the selected bytes and confirmed length independently. Capacities
1, 4, 29 and 4096 gave the expected prefixes without a terminator. A
nonpositive size took precedence over an invalid binding or base.
Missing or denied permission, a different owner or key, a missing or
short receipt, a same-length substitution and an extra zero yielded no
count. A matching receipt yielded 4 for `/sys`. An early hosted build
rejected an inferred `Optional Nat` at the count boundary. Explicitly
typing the length as `Int` before wrapping it kept both alternatives
in the declared result type.

A twelfth case exposed object 11 as a raw file without a system
hierarchy. Procfs kept its ordinary delegation and lookup under sysfs
found no base. A positive link decision in that view failed admission.

All twelve separate cases passed in file and directory interpreter
modes and the hosted x86-64 compiler at `-O0` and `-O2`. The eight
original [namespace cases](tools/device-tree/test_namespace.py) passed
in directory mode and both compiler profiles. These checks exercise
the portable services on synthetic observations only.

I assessed this as high risk because a wrong match could change which
filesystem sees a name or which bytes a read returns. My review followed
the identity, component and allowance at each handoff. A static binding
requires prechecked permissions along both routes. A live mount owner
still needs to pin the observed generation, handle credentials and record
access. Native dispatch, general symlinks, open flags, link metadata and
guest reads remain unqualified.

### Returning a link read on x86-64

[TK-DEC-374](design/device-tree-files.md#tk-x64-readlink-001) takes
the capacity from the [architecture adapter](kernel/arch/x86_64/vfs/descriptor-arguments.t).
The [comparisons](tools/device-tree/README.md#check-the-x86-64-link-results)
use the signed little-endian interpretation of the first four bytes
of each fixed word as the independent expectation. The six low words
include both signed extrema, −1, zero, one and 29. Each occurs with
zero and all-one upper halves. Two numbers outside the unsigned word
domain have no interpretation.

The [request](kernel/vfs/namespace.t) admits the capacity before
copying a name. On the same unterminated input a nonpositive size
gave −22, a four-byte size with a 4096-byte path limit gave −14 and
the same size at the exact 17-byte path limit gave −36. The empty
name is outside this operation. Unknown procfs entries retained their
delegation. The limit case produced −40 from a zero remaining allowance
and a trailing slash.

The first composed caller reused a binding from the snapshot fixture.
After giving it a distinct name, the directory interpreter exhausted
its stack during lookup. File evaluation and both hosted builds stayed
unrun for that attempt. Returning the copied name from preparation
alone did not resolve it. I also flattened the retained view and made
validation return a starting state before calling the byte fold.
The same six lookup observations passed with the original inputs and
limits. This establishes no general bound on stack use.

All five named cases passed with the 512 MiB limit in both interpreter
modes and the two hosted builds. Beyond the 14 size inputs they cover
seven admission decisions, six lookups, eight delivery decisions and
four early outcomes. The positive results were 4 and 29. A reported
copy fault after approval yielded −14. No fault was induced. Neither
an absent receipt nor a conflicting report justified a count or error.

I reviewed the size conversion, short-circuit order, exact byte
comparison and conflicting reports as high risk. The cases supply
an already selected operation and base. They leave live descriptors,
empty-name handling, denial codes from the credential owner and guest
delivery open. The existing native fallback remains in place.

### Opening through the procfs link

[TK-DEC-375](design/source-boot-open.md#tk-vfs-open-link-001) connects
the [x86-64 arguments](design/x86_64-immutable-open-flags.md#tk-x64-open-link-001)
to a [checked mount](kernel/linux/boot-namespace.t) and the existing
slot, access and file owners. The [pinned result order](knowledge/x86_64/abi-and-entry.md#lk-x64-open-link-001--opening-a-directory-link)
matters for both write modes. Neither produces shared status for a new
description. The final follow choice must therefore travel with the
request independently of status.

The [comparisons](tools/device-tree/test_link_open.py) supply fixed
arguments, synthetic mount rows and owner observations. The directory
interpreter first rejected a nested argument type at the preparation
call. Naming the two fields separately got past that diagnostic. The
interpreter then exhausted its stack before the file and compiler
checks. I moved link validation to mount preparation and reduced the
call depth entering the component walk. Both interpreter modes passed.
The first hosted build then reported unsupported equality on the whole
namespace. The [VFS](kernel/vfs/namespace.t) now compares both root
and component limit and consumes the two lists of rows in lockstep.
The remaining list must be empty and every field must match. This
leaves the general stack bound and live generation check open.

| Synthetic request | Observed outcome |
| --- | --- |
| Select the link with `O_NOFOLLOW` | −40, no slot or description consumed |
| Also require a directory | −20, including with read/write intent |
| Follow the link for writing | −21 at the directory, −30 at the property |
| Follow with zero traversals left | −40 even before a directory check |
| Change the executable size elsewhere in the tree or change the component limit | Withhold the result |
| Keep procfs mounted without publishing the link | Preserve the delegated component and allowance |
| Open the `zero` property below the link | Keep `O_NOFOLLOW` in status, `O_CLOEXEC` on the slot and read one zero byte |

The [flag controls](tools/device-tree/test_open_flags.py) first stopped
before staging the second unknown-bit group. The earlier group had
already populated that application directory. Giving each batch an
independent temporary workspace preserved the input check. A mocked
disagreement in batch two stopped before a second compilation or a
third batch. All 256 combinations, both groups of 24 unknown bits
and the 19 examples for final link selection passed.

All nine linked-open cases passed in the directory and file interpreter
and in hosted builds at `-O0` and `-O2` under the 512 MiB command
limit. With a trailing slash the measured listing matched all five
expected directory rows. The [relative open](tools/device-tree/README.md#check-opens-through-the-procfs-link)
confirmed slot 1, description 2, serial 1 and object 101 after reading
both dot entries. It opened the child using a fresh allowance of 40,
obtained slot 2 and read its byte. The next directory read advanced
from entry 2 to 3. A stale base report in a separate comparison
withheld the result. A confirmed missing slot returned −9.

I reviewed binding consistency, the selection of the last component,
error priority and descriptor receipts as high risk. The tests use
prepared views and explicit owner responses. They do not establish
live mount provenance, credentials, search permission, concurrent
updates, native dispatch or guest delivery. The static native profile
remains unchanged.

### Observing the link and its target

[TK-DEC-376](design/boot-stat.md#tk-vfs-stat-link-001) keeps the
[x86-64 final component choice](knowledge/x86_64/abi-and-entry.md#lk-x64-stat-link-001--link-and-target-observations)
through the [VFS observation](kernel/vfs/namespace.t). In the
[synthetic system tree](tools/device-tree/test_stat_link.py),
`stat` and `lstat` of `/proc/device-tree` selected different owners.
The [Linux binding](kernel/linux/boot-namespace.t) under
[TK-DEC-377](design/boot-stat.md#tk-linux-mount-stat-001) requires
an affirmative response matching the selected object. Each mount
supplies its own device, inode, ownership, block accounting and times.

| Selection | Observed result |
| --- | --- |
| `lstat` on the link | Parent 7, exact component and target, mode `0120777`, size 29, one link |
| `stat` on the same name | Directory 101, mode `040555`, size zero, three links |
| `newfstatat` with `AT_SYMLINK_NOFOLLOW` on the slash form | Directory 101, one traversal charged |
| Same flags on the `zero` property below the link | File 104, mode `0100444`, size one |
| No traversals left | The link itself remains observable. Following it returns −40. |
| Stale relative base or mismatched mount | No confirmed record or error |
| Direct descriptor with `AT_EMPTY_PATH` | Observe the retained object without traversing the mount |

Review found that a suffix handed to another filesystem kept its
remaining count but lost the final follow choice. The VFS now returns
the owner, exact suffix, follow choice and remaining count together.
When the link was unpublished, procfs received `device-tree` with
following enabled and the full supplied allowance of one. After one
traversal and four parent components, the temporary directory owner
received `item//../device-tree` with following disabled and 39 left.
Neither local success nor exhaustion produced a delegated request.

The [record comparisons](tools/device-tree/test_mounted_stat.py)
checked all 144 bytes against a separately packed little-endian
layout. The [encoder](kernel/arch/x86_64/vfs/stat.t) preserved signed
seconds at both 64-bit limits, a pre-epoch time and 999,999,999
nanoseconds. Sixteen missing, conflicting or denied owner replies
and 22 invalid field combinations gave no record. Changing one byte
in the synthetic time receipt withheld both success and output.
The property opened through the link returned identical records by
name and descriptor after a read. Its next read remained at offset
one with no more bytes.

The first directory comparison needed explicit parameter fields for
the working directory tuple. A generated binding called `v0` was
rejected and was renamed. The first record test script lacked its
test entry point. The named-case check caught the empty run. Two
callers also needed typed byte lists and separate names for open and
stat preparation. No run that skipped cases established a result.

The [selection and record checks](tools/device-tree/README.md#check-metadata-through-the-procfs-link)
cover seven cases each with the directory interpreter, explicit file
interpreter and hosted builds at `-O0` and `-O2`. The 15 adjacent
controls cover boot fields and sizes, the console record, capacity,
receipts, existing `newfstatat` behavior, link reads and the property
open. The bounded command limit remained 512 MiB with swap disabled.

I reviewed selection, owner matching, field bounds, receipt integrity
and the shared header for boot and console records as high risk.
All inputs and receipts here are ordinary hosted values. Live mounts,
generation and credential checks, native dispatch, writable memory,
transfer and erasure remain open.

### Entering the directory through the link

TK-DEC-378 connects the [mounted lookup](design/source-namespace.md#tk-vfs-cwd-link-001)
to the existing directory and permission checks. The [fixed cases](tools/device-tree/README.md#check-the-working-directory-through-the-procfs-link)
used the following independent observations.

| Operation | Observation |
| --- | --- |
| Enter the procfs link from root | Only permission for directory 101 commits the change. A reply for 7 cannot substitute. |
| Read back the name | `/sys/firmware/devicetree/base` needs 30 bytes with its terminator. Capacity 29 gives `ERANGE`. A receipt for the link spelling cannot confirm delivery. |
| Enter `/proc`, `device-tree`, `./port@2//`, then `../..` | The identities are 7, 101, 102 and 20. Only the second walk spends a traversal. |
| Open the link, read two entries and use `fchdir` | Slot 4 refers to description 5. The canonical listing confirms 101. The next 24 bytes begin at entry 2. |

The old directory survives an invalid view, an exhausted allowance,
a missing child and a regular property. A copied name cannot select
an object under another tree even with the same object numbers.
An incomplete, empty or overlong copy kept its own error when the
view was invalid. A delegated path retained its bytes and remaining
allowance without requesting permission locally.

### Forwarding an open request

TK-DEC-379 closes a gap in [the open result](design/source-boot-open.md#tk-vfs-open-delegation-001).
A delegated name and a count did not tell the next owner which final
link choice, access intent, directory requirement or proposal to use.
The result now preserves those fields together. The original slot plan
remains with the caller.

* Opening `/proc/` as a directory selected owner 7 with no suffix.
  Without publication of the link, `/proc/device-tree` gave owner 7
  the key `device-tree` and the original allowance of 40.
* Following the link and returning through the four parents to
  `/tmp/item//../device-tree` selected owner 6. The suffix retained
  both slashes and `..`. With an allowance of one, the owner received
  zero. Starting with zero failed before delegation.
* Both a missing reply and an unsolicited receipt left slot 1 free.
  A local directory had no delegation and installed its own reference.

All eight working directory cases and ten [linked open cases](tools/device-tree/README.md#check-opens-through-the-procfs-link)
passed in the directory and explicit file interpreters and in hosted
x86-64 builds at `-O0` and `-O2`. The descriptor case passed again
after the open result changed. Each command used the bounded runner
at 512 MiB with swap disabled.

I self-reviewed both changes as high risk because a wrong directory
identity or a lost choice could affect access. The comparisons use
immutable data, fixed byte lists and supplied replies. They leave live
mount authority, permissions, external filesystem completion, process
updates and native delivery unverified.

## Reading the system tree as files

[LK-DT-005](knowledge/common/device-tree.md#lk-dt-005--reading-the-system-tree-through-files)
identifies the link that applications follow. After the VFS resolves
`/proc/device-tree`, the [file service](design/device-tree-files.md)
works with relative components. Lookup stays within one snapshot. It uses
the owner's full name and structure offset, independently of whether that
node can bind to a driver.

The [fixture check](tools/device-tree/test_firmware_files.py) compared
the complete 546-byte output of `dtc` with the independently reconstructed
[board](labs/qemu/x86_64/device-tree/board.dts). Every byte matched. Only
the fixed reconstruction entered the source of the hosted comparison.
The interpreter and the x86-64 Linux applications at `-O0` and `-O2`
agreed on all five file tests. Examples below show the bytes in hex or
the original text with its zero terminators.

| Components below the link | Observation |
| --- | --- |
| `bus@1000/serial@8` | Directory at offset 252, despite its disabled status |
| `bus@1000/serial@8/topal,data` | `00 ff 80` in full. One byte at position 1 is `ff`, with file length 3. |
| `bus@1000/serial@8/reg` | Two big-endian cells containing 8 and 8. The address stays bus-local. |
| `bus@1000/reg` | Three big-endian cells containing 0, 4096 and 256 |
| `aliases/serial0` | `/bus@1000/serial@8\0` |
| `compatible` | `topal,x86-test\0topal,lab\0` |

A separate tree starts with a NOP. The root at offset 4 exposes a flag
of length zero and a one-byte zero value. A missing key yields no file.
Ten interval cases compare signed positions and counts against explicit
rejections or ordinary byte slices, including a zero count, the end of
the property and exact integers above the x86-64 range. Lookup also checks
full unit addresses, case, a child and property sharing one name, traversal
through a property, first failure and the 255-byte component boundary.
These are internal decisions. Linux naming conflicts, mounts, permissions,
read syscalls against these files and behavior on a booted system remain open.

## Listing system tree directories

The [directory service](design/device-tree-files.md#tk-firmware-directory-001)
lists immediate entries on a decoded snapshot. The [board comparison](tools/device-tree/test_firmware_files.py)
uses the fixed 546 bytes as typed input to `decode`. It checks the listing
at each of four paths, then independently looks up each expected name.
The interpreter and both hosted x86-64 builds agreed on every name, offset,
kind and property length. The 14 file lookups also matched the original
bytes. These counts exclude the dot entries supplied by a VFS.

| Relative path | Node offset | Properties | Direct children |
| --- | ---: | ---: | --- |
| Root | 0 | 3 | `aliases`, `bus@1000` |
| `aliases` | 80 | 1 | None |
| `bus@1000` | 128 | 5 | `serial@8` |
| `bus@1000/serial@8` | 252 | 5 | None |

Two further comparisons exercise the boundaries. One starts its root at
offset 4 and distinguishes a zero-byte flag, a one-byte zero and an empty
directory at offset 40. It checks rejected input, missing and invalid
components and a file used as a directory. The other rejects a listing
after a valid prefix when it encounters a child and property named `bus`,
a property named `..` or a 256-byte child name. A separate child still
lists successfully in the conflict case.

The original full-board listing comparison exceeded the interpreter's
60-second deadline with decimal input. Supplying the fixed bytes directly
to `decode` passed twice with the same limits. A [small control](tools/device-tree/README.md#check-directory-listings)
uses both input forms for the same tree. Each produced the expected
decoded tree and listed a two-byte property and a child at offset 24
across all three executions. This leaves the cause of the timeout open.

The listing scans the node and property tables for each direct name.
Large-tree resource bounds, Linux visibility and order, shared cookies
and guest syscalls need independent qualification.

## Reading directory entries in parts

The [cursor policy](design/directory-cursor.md) takes a list of complete
record sizes. The [hosted comparison](tools/device-tree/test_directory_cursor.py)
uses synthetic records consisting of a name and a terminator. It adds
two dot names per directory to the 17 board names. At each of the 25
record boundaries it tries one byte less, the exact size and one byte
more, varying the request and staging limits separately. At each of the
29 possible start positions it models both completion and rejection.
The interpreter and the two compiled x86-64 profiles agreed with the
independent prefix sums in all 208 cases.

The [complete scan](#checking-a-complete-directory-scan) passed the same
208 comparisons using lengths from independently packed x86-64 records
for those names, including the header, terminator and alignment padding.

A separate example uses widths 24, 40 and 24. With 48 bytes available
the first record fits. Skipping ahead to the last record would also
use 48 bytes and break the order. The service returns only the first.
The next transfer fails at index 1. Its retry returns the 40-byte record.
The last record and EOF follow in order. A fresh traversal can still
return all 88 bytes. Further checks cover nonpositive widths, invalid
indices, negative limits, EOF with zero space and exact sums above
`2^64`.

This tests decisions given a retained snapshot and a supplied transfer
outcome. Descriptor aliasing, user copies, errors and
Linux cookie values for this tree require separate checks.

## Encoding x86-64 directory records

[TK-DEC-330](design/x86_64-directory-records.md) maps the [Linux 7.2.9 layout](knowledge/x86_64/abi-and-entry.md#lk-x64-dirent-layout-001--native-directory-records)
to a Topal width check and encoder. The [hosted comparisons](tools/device-tree/test_dirent64.py)
use Python's little-endian `struct` fields and a separately calculated
padding length. The interpreter and x86-64 Linux applications at `-O0`
and `-O2` matched all expected bytes.

- The four fixed directories contributed 25 names with dot entries.
  Inodes and cookies were synthetic. The test kept the cookies distinct
  from node offsets, entry indices and byte counts.
- Lengths one through eight cover all padding counts. A 255-byte name
  beginning with `80 ff` takes 280 bytes. Other rows include the largest
  unsigned inode and both signed cookie endpoints.
- Twelve bad rows cover integer range, type, empty or overlong names,
  slash, zero and non-byte values. A bad suffix invalidates the complete
  table. Empty, reversed, out-of-bounds and wrong-sized spans return no
  data.
- One hosted program combines the portable cursor and target encoder.
  For widths 24, 32 and 24, a request for 55 returns the first record
  with cookie 91. A request for 56 returns two with final cookie 512.
  Restricting staging to 55 also returns one. Resuming at index 1 returns
  the remaining two with final cookie 17.

This checks the supplied metadata and resulting bytes. The combined
test uses one source unit. It leaves separate module linkage, assignment
of live identities and cookies, access checks, guest transfers and Linux
error behavior open.

## Binding a decoded directory to records

[TK-DEC-331](design/firmware-directory-objects.md) connects the decoded
tree, directory listing, VFS metadata, cursor and x86-64 encoder in
one [hosted comparison](tools/device-tree/test_firmware_directory.py).
The tree is a fixed synthetic DTB. It begins with a padding token,
so the root is at offset 4. The VFS metadata is supplied independently.

| Name | Offset in the listing key | Inode | Next cookie | Record bytes |
| --- | ---: | ---: | ---: | ---: |
| `.` | 4 | 101 | 93 | 24 |
| `..` | 4 | 20 | 47 | 24 |
| `flag` | 4 | 102 | 301 | 24 |
| `zero` | 4 | 103 | 991 | 24 |
| `port@2` | 40 | 104 | 713 | 32 |

The interpreter and both hosted compiler profiles produced all 128
expected bytes. A 95-byte request took three complete records and ended
with cookie 301. The remaining two records at index 3 yielded 56 bytes.
The two slices matched the full result byte for byte. A mismatched final
key prevented even the dot entries from being returned. An absent path
also produced no rows. Separate comparisons exercised an empty directory,
a zero-byte flag, a namespace root with the same parent inode and 16
rejected metadata combinations.

The [shared example](../examples/language/list-product-sum-fold.t) covers
the compiler change needed for this binding. An ordered fold over inline
product rows now accepts a representable nominal union as its state. The
row keeps its own classifier. A missing score and a score of zero lead
to different outcomes. A foreign union or callable state remains rejected.
No core language semantics changed.

The first combined run exhausted the bounded runner's 512 MiB allowance.
The cursor, encoder and binding declared the standard library without
using any of its modules. Removing those declarations kept the same
source operations, data and limits. The focused run peaked at 471.8 MiB
and the combined case passed again in the suite.

After adding shared directory positions, the joined source comparison
again reached 512 MiB and the bounded runner recorded an out-of-memory
kill. The [shared runner](tools/device-tree/published_directory.py)
now keeps the four modules separate. The three firmware comparisons
passed together at a peak of 253.6 MiB with the same limit. The combined
check still compares all six results above. This does not resolve the
memory cost of the old joined source. Live inode and cookie allocation,
credentials, the retained mount, concurrent readers and native transfers
remain open.

## Stable identities across directories

[TK-DEC-332](design/firmware-snapshot-identities.md) assigns inode numbers
from one reservation before opening any directories. The
[hosted comparisons](tools/device-tree/test_firmware_identities.py)
passed in the interpreter and at both x86-64 optimization levels.

On the fixed board, `[101, 119)` fits all four nodes and 14 properties.
Reading the disabled console before and after the other directories
returned the same rows. Each child agreed with its parent's listing in
both directions. The three properties named `compatible` had inodes 105,
109 and 114 on the root, bus and console respectively. Looking up that
key under `aliases` returned no inode. Direct property lookup agreed
with each listing for the empty flag and binary data.

A second comparison decoded the small synthetic tree from the
[previous check](#binding-a-decoded-directory-to-records). This time the
VFS assigned numbers from `[101, 105)` with namespace parent 20. The Linux
binding returned the following rows, with cookies starting at one in each
directory. The preceding test used independently supplied numbers.

| Directory | Names in order | Inodes in the same order |
| --- | --- | --- |
| Root at offset 4 | `.`, `..`, `flag`, `zero`, `port@2` | 101, 20, 103, 104, 102 |
| Child at offset 40 | `.`, `..` | 102, 101 |

A missing path and a reservation one inode short both produced no rows.
The boundary cases include an absent tree, an empty table, a nonpositive
base or parent, empty and reversed ranges, a parent inside the unused part
of a reservation, and an orphan row supplied to the reader. A tree with
just a root could use inode `2^64 - 1` for both dot entries.

These tests use one hosted source unit per comparison. They exercise the
mapping inside a supplied reservation.

## Published directory modules

The [hosted application](tools/device-tree/test_published_directory.py)
keeps five source modules separate. It calls the public functions in
`firmware.device-tree`, `linux.firmware-directory`, `vfs.directory`,
`vfs.dirent64` and `vfs.firmware-identities`. The two VFS source directories
share a temporary library root. The interpreter loads a directory application.
The compiler selects the libraries explicitly and compiles the same caller
body for x86-64 Linux at `-O0` and `-O2`.

All three executions agreed on the parent and child rows above. For the
root, the 128 bytes matched the independent record encoder. A 95-byte
request returned the first 72 bytes. Resuming at index 3 returned the
remaining 56. At index 4, a request for 31 bytes could not fit the 32-byte
`port@2` entry. Both tools rejected direct access to the private
`record-size` helper. A reservation one inode short produced no rows.

The [checks](tools/device-tree/README.md#check-the-published-directory-modules)
compare the compiler's input record before running the hosted application.
The [handoff comparison](step-4-source-descriptors.md#inheriting-the-initial-descriptors)
initially expected a VFS module ahead of `linux.boot-namespace`.
Both compiler records followed the [identity order rule](../spec/compiler.md#topal-compiler-library-source-001--qualified-source-library-functions).
The fixture now checks its expectations before staging. Mocked cases
reject reversed or repeated fixture entries before invoking either
tool, and reject the same errors in the compiler record before launch.
The ordered record reaches the launch mock exactly once.

These comparisons exercise source composition. Live reservation ownership, generation
changes, access control, guest publication and transfer to an application
in the VM remain open.

## Resuming a directory by cookie

[TK-DEC-333](design/directory-cursor.md#tk-vfs-directory-resume-001)
uses the ordered cookies from the retained listing. The
[hosted comparisons](tools/device-tree/test_published_directory.py)
use a second set of cookies for the same five names so an index or byte
count cannot pass by coincidence.

| Last name returned | Cookie in that record | Next index | Bytes through that record |
| --- | ---: | ---: | ---: |
| `.` | 93 | 1 | 24 |
| `..` | 47 | 2 | 48 |
| `flag` | 301 | 3 | 72 |
| `zero` | -7 | 4 | 96 |
| `port@2` | 713 | 5 | 128 |

A 95-byte request ended at `flag`. The interpreter and both hosted x86-64
profiles agreed on all 72 bytes, including 301 in the final record.
Resuming with 301 returned the remaining 56 bytes. Using -7 returned only
`port@2`. Going back to 47 with a 24-byte request returned `flag`.
Neither 3 nor 72 matched a cookie. Repeating 301 in the last row stopped
binding. The VFS lookup also rejected this ambiguity when tested alone.

The [lookup checks](tools/device-tree/README.md#check-a-continuation-cookie)
cover the end index, an empty table, a zero cookie and both signed 64-bit
limits. The negative and zero values are synthetic. These results establish
lookup and packing on fixed data. They leave live file positions, seeking,
visibility and delivery to an application in the guest open.

## Sharing a directory position

[TK-DEC-334](design/directory-description.md) uses a single cursor per
open description. The [hosted application](tools/device-tree/test_published_directory.py)
supplied the five widths 24, 24, 24, 24 and 32. It kept the state returned
by each call and used the public functions in `vfs.directory`.

| Action on description 11 | Result | Shared index |
| --- | --- | ---: |
| Open and duplicate | References 1 and 2 | 0 |
| Request 95 bytes on 1 | Three records, 72 bytes | 3 |
| Reject transfer of 56 bytes on 2 | Two records planned, none delivered | 3 |
| Request 23 bytes on 1 | First remaining record too large | 3 |
| Close 1 and try to read through it | Reference closed, then lookup refused | 3 |
| Complete 56 bytes on 2 | Last two records | 5 |
| Read again on 2 | End of directory | 5 |
| Close 2 | Inactive state and final release | No position |

Description 12 opened the same widths independently. Its first read
planned all 128 bytes. A separate [lifetime check](tools/device-tree/README.md#check-a-shared-directory-position)
closed reference 2, rejected a second close and assigned 3 to the next
alias. Supplying the other description's identity failed before request
validation. No reference could read, duplicate or close after final
release. Empty directories opened at EOF. Nonpositive identities and
nonpositive widths failed to open.

All three checks agreed in the interpreter and both hosted x86-64
profiles. The calls use synthetic transfer outcomes. Slot allocation,
generation ownership, concurrency, storage reclamation and publication
to an application in the guest require separate evidence.

## Encoding pages across aliases

[TK-DEC-335](design/directory-description.md#tk-vfs-directory-transfer-001)
lets the VFS plan a read before the x86-64 adapter stages bytes. The
[hosted caller](tools/device-tree/test_directory_transfer.py) opens with
the widths returned by the adapter. A 71-byte request selects the two
dot entries. The first alias confirms the resulting 48 bytes. The second
alias stages the suffix and simulates a refusal. After closing that alias,
the first stages the same suffix again and confirms its length.

| Listing | Names after the dot entries | Suffix bytes |
| --- | --- | ---: |
| Initial root | `bin` | 24 |
| Initial `/bin` | `busybox` | 32 |
| Decoded synthetic Device Tree | `flag`, `zero`, `port@2` | 80 |

Both initial directories now use the [Topal namespace](step-4-source-namespace.md).
An additional check resolves `/tmp/..` in the later profile and gets a
48-byte suffix containing `bin` and `tmp`. The Device Tree case obtains
the rows through the [five separate modules](#published-directory-modules).
The [pathname comparison](step-4-source-namespace.md#reading-the-system-tree)
instead walks the boot namespace to the same directory through six
modules. Both routes return the same 48-byte prefix and 80-byte suffix.
The interpreter and both hosted x86-64 profiles matched every byte of
the independent records. A closed reference, EOF and a wrong encoder
count produced no staged bytes.

The [seven comparisons](tools/device-tree/README.md#check-the-encoded-pages-across-aliases)
also cover an old position after another alias made progress, a changed
plan at the same position, mismatched identities and a close between
preparation and completion. For a 48-byte plan, confirmation of -1, 0,
24, 47 or 49 bytes kept the original index. A confirmed 48 bytes advanced
it to two. The receiver supplies simulated observations. Native staging,
actual copies, synchronization, partial delivery and erasure remain open.

## Checking two decisions before kernel integration

[TK-DEC-336](design/directory-cursor.md#tk-vfs-directory-predicates-001)
uses the [reader's own functions](kernel/vfs/directory.t) in two checks.
First, the interpreter and both hosted x86-64 compiler profiles agree on
[15 results](tools/device-tree/test_directory_transfer.py). In particular,
adding one byte to 2⁶⁴ − 1 exceeds two limits of 2⁶⁴ − 1 and fits two
limits of 2⁶⁴. The second case uses full Topal integers and lies outside
the target adapter's input domain.

Second, the [compiler](../src/topal-compiler/src/systems_word_predicate.rs)
checks each public function and its reachable helpers separately.
It converts unsigned 64-bit inputs to ordinary `Int` values and emits
`x86_64-unknown-none` LLVM. The initial Boolean conjunction passed hosted
checks but failed numeric analysis. The profile now reports the unsupported
operator. The reader uses supported decisions. The [focused checks](tools/device-tree/README.md#check-the-numeric-decisions)
verify conversion order, Boolean result conversion and the module before
and after LLVM removes unused globals.

| Function | Widest value in bits | Argument bytes | Evaluation bytes | Header bytes | Total bytes |
| --- | ---: | ---: | ---: | ---: | ---: |
| `directory-fits?` | 65 | 96 | 320 | 32 | 448 |
| `directory-complete?` | 64 | 48 | 0 | 32 | 80 |

These are conservative temporary allocation bounds per invocation.
The [numeric rule](../spec/systems-profile.md#topal-systems-numeric-runtime-001--owned-temporary-numeric-runtime)
still requires the owner, stack proof, lifetime, erasure, target and
publication checks. No executable was produced from the freestanding
modules. The traversal, staging and transfer remain outside this check.

## Checking a complete directory scan

[TK-DEC-337](design/directory-cursor.md#tk-vfs-directory-window-001)
puts selection and validation in the same [Topal fold](kernel/vfs/directory.t).
For widths 24, 40 and 24, a limit of 48 accepts just the first record.
Appending a zero width makes the whole input invalid. This holds even
when the cursor already points to the end. The [hosted examples](tools/device-tree/test_directory_transfer.py)
compare all five fields of 18 decisions, including an out-of-range start
of 2⁶⁴ − 1 and a read of the 65th record in a longer source list.

The [isolated compiler](../src/topal-compiler/src/systems_directory_window.rs)
checks that same traversal with unsigned 16-bit widths and unsigned 64-bit
start and capacity arguments. It checks every input length from zero to
64. The [adapter](../src/topal-compiler/src/codegen/freestanding_directory_window.rs)
constructs the List from the last selected width back to the first.
A count above 64 returns the unchanged start, zero bytes and three false
flags before allocating. A caller must treat this as invalid input.

The [bounds check](../src/topal-compiler/src/systems_directory_window_tests.rs)
charges 32 bytes for the header and 72 for the three counts. Each width
costs at most 24 bytes for its integer and 16 for its List node. The
three additions per step cost at most 256 bytes each under the shared
numeric certificate. At length `n` the bound is `104 + 808 × n` bytes.
At 64 entries this is 51,816 bytes of the 65,536-byte arena. The compiler
has a separate budget of 262,144 expression visits across all lengths.
Neither figure measures execution.

The tests verify LLVM before and after dead global elimination and
check each input path, integer conversion and result position. They
reject a missing fold, an unsupported state shape, an oversized result
and an extra addition that exceeds the allocation limit. The earlier
numeric profiles still reject the fold. The [reviewed checks](tools/device-tree/README.md#check-a-complete-directory-scan)
build no guest image. Kernel selection, live storage, stack usage,
delivery, cleanup and longer native listings remain open.

## Checking the returned page

[TK-DEC-338](design/directory-description.md#tk-vfs-directory-window-owner-001)
connects the [directory owner](kernel/vfs/directory.t) to the five fields
from the scan. The hosted application uses the ordinary Topal function
on the exact bounded input. The owner checks the sum of the claimed slice
and whether another record would fit. A final page with records is a
successful read. Only a subsequent read starting at the end returns EOF.

The [alias comparisons](#encoding-pages-across-aliases) now follow this
path for the initial page, rejected suffix and retry. The interpreter and
both hosted x86-64 builds agreed on the bytes. The
[owner tests](tools/device-tree/README.md#check-the-returned-page)
also checked the following cases.

| Input or event | Observed result |
| --- | --- |
| Both capacities below the first width | `ShortRequest` takes priority |
| Only staging below the first width | `ShortStaging` |
| Missing result or inconsistent count, end or flags | All 13 cases produced no span and preserved the shared state |
| Another alias advances while a result is pending | `StaleDirectoryPlan` |
| Widths change from `[24, 40, 24]` to `[40, 24, 24]` | Rejected before encoding and again in a separate completion test, despite the identical 64-byte plan |
| Reference closes or the description is released | `NoDirectoryReference` |
| 64 records of 65,535 bytes each | A 4,194,240-byte span |
| Append a 24-byte record | The bounded input is absent. Ordinary preparation selects all 4,194,264 bytes. |

The last two cases compare counts without allocating the corresponding
pages. The owner still depends on a pinned listing and a serialized
caller. Checking record boundaries cannot detect a change of name that
leaves the widths unchanged. The freestanding component remains isolated.
No guest read, destination validation, delivery or cleanup follows from
these comparisons.

## Retaining the directory listing

[TK-DEC-339](design/directory-description.md#tk-vfs-directory-listing-001)
keeps every measured row in the [open description](kernel/vfs/directory.t).
The [x86-64 adapter](kernel/arch/x86_64/vfs/dirent64.t) supplies
`dirent64-listing` at open. At staging, the owner supplies the same
ordered rows, widths, start, end and byte count as one value. The adapter
rechecks the full width sequence before packing the page. A width-only
description still supports planning and can never supply records here.

The [hosted comparisons](tools/device-tree/README.md#check-the-retained-listing)
use `.`, `..` and `bin`, each 24 bytes. After selecting the first two
entries, change only the inode, cookie, type or name of the third in a
synthetic current state. Each change gives the same three observations.

| Check | Result |
| --- | --- |
| Accept the earlier scan response | `StaleDirectoryPlan` at completion |
| Stage a previously accepted preparation | `None` |
| Confirm 48 bytes for that preparation | `StaleDirectoryPlan` and a fresh read returns the current 72 bytes from index zero |

Duplicating the reference preserved the prepared page. Closing the
selected reference prevented staging even with another alias live. The
last close returned an inactive state. For records measuring 24 and 32
bytes the encoder refused both a swapped pair of widths and an incorrect
second width when encoding just the first record.

The compiler supports equality of one such row. Direct equality of a
List of these rows was rejected, so the owner compares corresponding rows
in order and requires both sequences to end together. The staging result
uses one five-field tuple because the compiler rejected the nested pair
of tuples. These are hosted implementation limits. This evidence leaves
live access checks, snapshot lifetime, synchronization, actual delivery
and erasure open.

## Node availability and compatibility order

`describe` accepts a decoded tree. It returns an entry for every node,
including disabled nodes and nodes with a malformed property. The entry
contains the node offset and independent optional results. The source
properties stay intact for diagnostics.

| Input | Availability | Compatibility list |
| --- | --- | --- |
| Property absent | `Some true` | `Some Empty` |
| Well-formed property | `Some true` for `okay` or `ok`, otherwise `Some false` | `Some` ordered pairs of zero-based rank and identifier bytes, preserving repeats |
| Malformed property | `None` | `None` for the whole list, even after a valid prefix |

The [hosted comparisons](tools/device-tree/test_compiled_policy.py) call
`availability` and `compatibility` independently. Both x86-64 builds and
the interpreter agree on missing properties, 11 status values and seven
compatibility lists. The ordered result for `x`, `y`, `x` retains both
occurrences of `x` at ranks 0 and 2. A missing status gives `Some true`,
a reserved status gives `Some false`, and an unterminated status gives
`None`. The [node report](#compiled-node-descriptions) also checks
availability and ordering alongside register descriptions.

The [Linux 7.2 DeviceTree API](https://docs.kernel.org/7.2/devicetree/kernel-api.html#c.of_device_is_available)
defines node-local availability. The [Device Tree property rules](https://devicetree-specification.readthedocs.io/en/stable/devicetree-basics.html#compatible)
give the most specific identifier first. For this stage, each interpreted
string must be nonempty printable ASCII with a terminating NUL. The status
property must contain exactly one string. These stricter malformed-data
diagnostics are local to the reader. A positive local availability result
does not check ancestors, providers or the existence of a matching driver.

## Bus-local register descriptions

The last result for each node describes `reg` in the address space of its
immediate parent. This stage uses the [Device Tree cell and register rules](https://devicetree-specification.readthedocs.io/en/stable/devicetree-basics.html#reg).
It accepts one or two address cells and up to two size cells. Each cell is
an unsigned big-endian 32-bit value. An absent count defaults to two for
addresses and one for sizes. A present count must occupy exactly one cell.
The parent width must be supported before calculating any tuple offsets.

- No `reg` property gives `Some Empty`.
- Each entry gives the local address, optional size and optional root
  address. An omitted size is `None`. A length encoded as zero is `Some 0`.
- An empty, truncated or unsupported entry makes the whole result `None`.
  The original property and other node results remain available.

## Translating a simple bus address

The board fixture has a bus at 0x1000 with a length of 256. Its disabled
console starts at offset 8 within that bus and has length 8. Topal reports
the local offset and the root address 0x1008. The console stays disabled.

The [simple-bus binding](https://devicetree-specification.readthedocs.io/en/stable/device-bindings.html#simple-bus-compatible-value)
can appear anywhere in a well-formed compatibility list. The reader uses
the [ranges format](https://devicetree-specification.readthedocs.io/en/stable/devicetree-basics.html#ranges)
for these buses. It supports one or two cells for each address and length.
An empty property gives an identity mapping. A missing property, an
unsupported binding or an invalid mapping leaves the root address absent.

The reader builds the bus table once, in reverse node order. Each register
starts in its parent's address space. A single walk over the table follows
only that chain of parents, checking address width at every step including
the root. Each nonempty window translates the offset from its child base
to its parent base. Both exclusive ends must fit the declared widths.

For this reader, a complete window table must have positive lengths,
whole entries and disjoint child spans. A bad later entry invalidates
the table even when the first entry matches. A positive register length
must fit in one window at each level. Two adjacent windows cannot jointly
cover a register. These are conservative rules for the current subset.
Each register gets its own result, so one untranslatable entry cannot
erase its siblings. Translation yields only a description. No code maps
memory or accesses a device.

### Compiled node descriptions

The [hosted comparisons](tools/device-tree/test_compiled_policy.py) call
`describe` on typed node and property tables. The [same fixtures](tools/device-tree/test_device_tree.py)
also supply full trees to the interpreter. Their expected values come
from the property definitions. Each node keeps its offset, availability,
ranked identifiers and register results.

| Case | Expected observation |
|---|---|
| 11 register layouts and one bus with default widths | Respect the immediate parent, retain high cells and distinguish omitted sizes, zero lengths and invalid entries. |
| Two nested buses | The 16-byte span at 0x100000070 maps to 0x1000080F0. The 17-byte span at the same offset has no root address. |
| Two boundary cases | Keep adjacent windows distinct and check the full span at the top of the address space. |
| Three cases with empty or absent ranges | An empty mapping on a supported bus can preserve the local address. Missing ranges and unrelated bindings cannot. |
| Six invalid window tables | Reject a partial tuple, partial cell, zero length, overlap or overflow in either address space, even after a matching entry. |

Both `reg` and `ranges` use the same [offset calculation](kernel/firmware/device-tree.t).
For a width of four bytes and twelve bytes of input, each complete group
prepends one offset, giving 0, 4 and 8 in that order. A leftover byte
invalidates the entire list. An empty list remains valid for identity
translation and invalid for a present `reg`.

A second test passes synthetic bytes through `decode` and then `describe`.
The disabled child retains identifiers `x`, `y`, `x` and an eight-byte
region at 4,294,967,303. An unclosed root yields no descriptions.
These checks use ordinary hosted applications. Firmware delivery at boot
and platform access remain unverified.

## Provider references

The [provider fixture](labs/qemu/x86_64/device-tree/providers.dts) puts
the client before both providers. It exercises three [binding families](knowledge/common/device-tree.md#provider-references).
The oscillator takes no clock arguments. The disabled controller takes one
clock argument, two reset arguments and one power domain argument.

| Client property | Resolved paths and argument cells, in order |
| --- | --- |
| `clocks` | `/oscillator []`, `/controller [7]`, `/oscillator []` |
| `resets` | `/controller [3, 5]` |
| `power-domains` | `/controller [0]` |

The first pass validates a tree-wide index of handle and node-offset pairs.
This reader accepts `phandle`, `linux,phandle` or both when their single
cells agree. It conservatively reserves 0 and 0xffffffff in a completed
tree. A malformed definition or conflicting identity makes the index
unavailable. The decoder still returns raw nodes and properties.

The second pass selects only the listed consumer properties. For each
handle, it reads the provider's corresponding count and checks the entire
argument span before iterating. Each result contains the original handle,
the target node offset and the unsigned argument cells. Repeated handles
are meaningful. An argument equal to a handle is still an argument.

A missing target, invalid index, missing or malformed count, empty list or
incomplete final entry makes that list unavailable. The reader never
publishes a partial list. Separate valid lists survive an error local to
one consumer property. This stage leaves optional holes, provider-specific
argument constraints and deferred probing open. A separate [graph check](#cycles-in-resolved-references)
uses the resolved lists. The controller's disabled status remains
independent of reference resolution.

### Failed provider lookups

The [driver dependency map](knowledge/common/driver-frameworks.md#lk-driver-dependency-001--firmware-nodes-links-and-deferred-probe)
requires distinct outcomes for missing suppliers and invalid descriptions.
Each selected consumer property has either a complete list or a diagnostic
and no entries. The first failing reference is identified by the byte
offset of its handle within the property. A trailing fragment instead
reports the first incomplete cell's offset. A whole-list problem uses 0.

| Reason | Evidence |
| --- | --- |
| `invalid-index` | Handle definitions cannot identify a unique provider. |
| `invalid-handle` | The consumer used 0 or 0xffffffff as a handle. |
| `missing-provider` | A valid handle was absent from a valid index. |
| `missing-count` | The provider lacks the count for this binding. |
| `invalid-count` | The count occupies something other than one cell. |
| `truncated-arguments` | The count exceeds the remaining data. |
| `partial-cell` | An incomplete handle follows any complete references. |
| `empty-list` | The consumer property is present with no cells. |

An absent property produces no entry. Whether a binding requires it is
a separate decision. A complete reference establishes only the target
identity. A driver may need to defer even after every reference has
resolved.

## Fixed clock descriptions

The [fixed clock binding](design/fixed-clock.md) uses the [reviewed schema](knowledge/common/device-tree.md#fixed-clock-requests).
The local 7.2.9 source, published kernel.org schema and inventory agree
on the file digest. Topal reads either four or eight bytes for the rate
and exactly four for optional accuracy. The rate and name belong to the
provider. A consumer reaches that provider through the existing reference
list, preserving order and repeated requests.

On the compiled provider board, the first and last clock requests target
node offset 96. Topal decoded 24,000,000 Hz with neither an output name
nor an accuracy supplied. The middle request uses another binding.
See the [reader example](tools/device-tree/README.md#check-a-fixed-clock)
for the JSON representation.

The [decoder tests](tools/device-tree/test_device_tree.py) cover four
numeric and optional-field cases, five matching cases and thirteen
failure cases. All 22 passed. They exercise zero, the largest unsigned
32-bit and 64-bit values, a distinct high cell, exact and mixed identifiers,
missing fields, incorrect widths, invalid names and an unknown extension.

The [hosted comparison](tools/device-tree/test_compiled_policy.py) uses
the same 22 cases as typed property tables. It calls `fixed-clock`
directly and compares all ten alternatives of `FixedClock`, including
the exact optional fields of each `FixedRate`. The interpreter and
x86-64 Linux applications at `-O0` and `-O2` matched the expected results.
Six direct lookups distinguish owners, names and the presence of empty
values. Seven checks of allowed property names include an unrelated
owner, a prefix, a longer name and an empty name. These calls start after
structural decoding. The [binding check from bytes](#compiled-structural-decoding)
also exercises the handoff from the walker.

The [reader tests](tools/device-tree/test_inspect_dtb.py) also join two
references in one synthetic tree. A disabled clock retains its maximum
64-bit rate and zero accuracy. A second node accepts one structural argument
but fails the fixed clock rule with `invalid-clock-cells`. It supplies no
rate. The report retains both references and their arguments.

The interpreter currently limits hosted library selection to `std` and
`advent-of-code`. It also rejects a return classifier containing a list
of pairs with a nominal union as the second element. The per-node Topal
API therefore lives with the decoder and returns the union directly.
The hosted `solve` result uses `clock-report` to build an ordered fourth
table of node offset, optional error name and optional rate description.
The other three tables retain their previous meaning. Separate hosted
source modules and native execution still require qualification.

### Compiled clock report

For each of the 22 typed tables, the [comparison](tools/device-tree/test_compiled_policy.py)
checks both the public decision and its report for a root node. A different
binding contributes no row. A failed clock contributes its reason and no
rate. A valid clock contributes the complete description and no error.

A separate check starts with bytes for a root and four children. It calls
`decode` and passes the resulting tree to `clock-report`. The interpreter
and both x86-64 Linux builds return three rows in structure order.

| Child | Report |
|---|---|
| `osc` | 4,294,967,303 Hz, accuracy 0, output name `src` |
| `bus` | No row for `simple-bus` |
| `bad` | `missing-frequency` with no rate |
| `zero` | 0 Hz with neither accuracy nor output name |

Each row retains its own node offset. A disabled oscillator still has a
description. The [binding rules](design/fixed-clock.md) keep availability
and registration separate. A valid tree without clocks yields `Some Empty`
and an unclosed root yields `None`. This checks the fourth table in
isolation. The [complete report](#compiled-device-tree-report) ties
the provider board's clock row to its node offset and references.

## Single dependency decisions

The [TK-DEC-320 policy](design/firmware-dependencies.md) classifies one
reference using an explicit requirement, reference result and supplier
observation. It uses ordinary Topal Boolean and Enum decisions. Its
[hosted adapter](tools/device-tree/README.md#check-a-single-dependency)
accepts named data. Tests can either supply observations explicitly or
use replies from a [hosted registry](design/fixed-clock-registry.md).

All nine [policy test groups](tools/device-tree/test_provider_policy.py)
passed. The product of two requirement choices, four reference outcomes
and eight supplier observations covered 64 cases. Only the two combinations
with a resolved link and a ready provider produced `AcquisitionCandidate`.
The adapter rejected seven malformed input cases. The three clock entries
from the compiled fixture produced `ObserveProvider`, `DisabledProvider`
and `ObserveProvider` in order. The test supplied no registry readiness.

The [hosted compiler comparison](tools/device-tree/README.md#compare-the-hosted-compiler-and-interpreter)
ran nine applications built from the full policy. All 72 decisions matched
the expected output in the interpreter and at both `-O0` and `-O2` on
`x86_64-unknown-linux-gnu`. In addition to the 64 combinations and seven
invalid inputs, an observation with extra whitespace produced
`AcquisitionCandidate`. The two test groups took 73 seconds under the
512 MiB command limit with swap disabled.

The original adapter used `drop` to index a `List String`. The compiler
accepted a direct typed decision and rejected the indexed operation in
`solve` with `E-COMPILER-UNSUPPORTED`. The adapter now consumes one
`Entry` per field and checks that the remainder is empty, as supported
by [TOPAL-COMPILER-LIST-STRING-CORE-001](../spec/compiler.md#topal-compiler-list-string-core-001--ordinary-immutable-string-lists).
Each application fixes its inputs in source. Runtime input handling in a
compiled kernel and freestanding compilation require separate evidence.

This checks the decision for given evidence. An actual registry must
validate supplier identity and lifetime, detect cycles and timeouts,
wake waiting consumers and acquire or release a service. None of those
operations occurred here.

## Cycles in resolved references

The [TK-DEC-321 graph](design/firmware-dependency-graph.md) takes a list
of consumer and supplier identities. The [Topal implementation](kernel/firmware/provider-graph.t)
derives reachability by expanding immutable rows. It identifies links
on cycles and separately marks links that reach a cycle without being
part of one. Repeated inputs keep their original positions.

The [hosted comparison](tools/device-tree/test_provider_graph.py) passed
all four groups under a 512 MiB command limit with swap disabled. A
separate traversal agreed on all 512 directed graphs on three labelled
nodes, including self-links. Further cases covered disconnected components,
duplicate requests, different input orders, a removed wait and six malformed
inputs. The suite took 166 seconds on this host.

The [hosted compiler comparison](tools/device-tree/test_compiled_policy.py)
also ran the complete graph module on x86-64 Linux. The interpreter and
both compiled profiles agreed with the independent traversal on six graphs.
These covered empty input, a cycle with an upstream link and an unrelated
exit, removal of a cycle edge, reversed order with a duplicate, a self-link
beside a disconnected component and a node identity above 32 bits. Both
an unmatched endpoint and a negative identity gave `None`. A separate
expression checked the three reachability rows before classification.
The exhaustive 512-graph result above remains interpreter evidence.

Two compiler fixes enabled this comparison. The [fold check](../src/topal-language/src/compiler_model/analyzer_analyze_collection_application.rs)
preserves signed entries unless it has evidence of nonnegativity. The
[output generator](../src/topal-compiler/src/codegen/generator_emit_decision_phi.rs)
prints both the nested reachability rows and the four fields of each
classified link. The [compiler notes](design/topal-gap-analysis.md#hosted-compiler-results)
explain how the separate Device Tree reader retains the nested reports.

The [reader option](tools/device-tree/README.md#find-cycles-in-resolved-references)
uses blob-local node offsets for the graph. It retains the firmware data
and attaches each flag pair to the corresponding reference. Only fully
resolved lists enter the graph. Missing providers, malformed lists or
an invalid index leave the result explicitly incomplete. Even complete
resolution covers only the three recognized property names.

In the [cycle fixture](labs/qemu/x86_64/device-tree/cycle.dts), two
references connect `/first` and `/second` in both directions. Both clock
requests from `/client` lead to the cycle. The separate oscillator link
leaves it. The disabled `/second` illustrates why a firmware cycle alone
cannot justify a `DependencyCycle` decision. Only a coherent snapshot
of outstanding service waits can establish that observation.

One policy group supplies a synthetic set of four outstanding
waits. The two cycle members produced `DependencyCycle`. The upstream
wait and the exit both produced `Defer`. After removing one cycle edge
and recomputing the graph, all three remaining waits produced `Defer`.
The test supplies the mapping to supplier observations. A live registry
still has to maintain that snapshot and act on changes.

## Selecting fixed clocks for a consumer

The [Topal reader](kernel/firmware/device-tree.t) now exposes `board-report`
for a tree returned by `decode`. It builds the views, references and clock
descriptions once. Its fifth table implements [TK-DRIVER-CLOCK-SELECTION-001](design/fixed-clock-selection.md#tk-driver-clock-selection-001).
It pairs each consumer that has a `clocks` property with an optional list
of provider offsets. Offsets belong to this board. A phandle, registry
service number or acquisition ticket cannot substitute for them.

The first fold collects locally available nodes. A parent-first traversal
admits only those with an available path to the root. An eligible supplier
also needs a valid fixed clock description. For each eligible consumer,
the request fold starts with an empty selection and appends the target of
each resolved, argument-free request. A failed list, missing supplier,
unexpected argument or blocked participant rejects the entire selection.
The [compiler notes](design/topal-gap-analysis.md#hosted-compiler-results)
cover the optional state that preserves this rejection.

Two [typed comparisons](tools/device-tree/test_compiled_policy.py) passed
in the interpreter and both hosted builds. Five ancestry cases include
an unterminated status, a disabled root and two different depths of
disabled ancestor. Seven request cases preserve the successful order
96, 44, 96 and reject all six invalid inputs without retaining a prefix.

The [ancestry board](labs/qemu/x86_64/device-tree/clock-ancestry.dts)
has a disabled bus at offset 96. Its consumer and its fixed clock both
retain their local availability. The reader keeps all five references.

| Consumer | Resolved node offsets | Selected offsets | Reason |
| --- | --- | --- | --- |
| `/bus/client` | 8 | None | The consumer is below the disabled bus. |
| `/client` | 8, 160, 8 | None | The middle supplier is below that bus. |
| `/sibling` | 8 | 8 | The source is available and has a valid rate of zero. |

The [offline reader](tools/device-tree/README.md#check-a-consumers-complete-clock-list)
checks each selection independently by walking paths back to the root.
The [session](tools/device-tree/clock_session.py) requires a matching
selection before publication. A successful selection describes requests.
Registration, service identity, readiness and acquisition remain separate.

The [ancestry session](tools/device-tree/test_provider_policy.py) verified
that neither rejected consumer sent a registry command. The sibling
acquired one ticket, read zero Hz, released the ticket and drained its
supplier. The two-source rollback check also rejected shortened, reordered
and substituted plans before any publication.

## Acquiring two clock references

The [shared clock board](labs/qemu/x86_64/device-tree/fixed-clock.dts)
gives one consumer two references to a single source. The board uses an
eight-byte frequency of 4,294,967,303 Hz, accuracy of 25 parts per billion
and the output name `reference`. The two entries survive resolution and
match the same provider. Its phandle is 21.

The [clock session](tools/device-tree/clock_session.py) checks Topal's
selection of offsets 44 and 44 for the same consumer.
It treats every listed clock as required. Explicit registration supplies
the decoded origin, rate and accuracy. The [Topal registry](kernel/drivers/fixed-clock-registry.t)
assigns service 1, generation 1 and two distinct tickets. The harness
routes the actual observations through the [dependency policy](kernel/firmware/provider-policy.t).
The [ledger](kernel/drivers/acquisitions.t) determines cleanup order and
verifies acknowledgments during rollback.

| Setup scenario | Policy and ledger | Service observations |
| --- | --- | --- |
| Both acquisitions succeed | Two candidates, then `Transferred` | Both reads return 4,294,967,303 Hz with accuracy 25 ppb. The session releases ticket 2 then 1. |
| Retire before request 2 | `ProviderRetiring`, then `RolledBack` | The first ticket keeps the supplier draining. The registry acknowledges release of ticket 1. |
| Retire before request 1 | `Defer`, then `RolledBack` | No tickets are held. The provider has already drained. |

The original [registry cases](tools/drivers/clocks/) passed
under interpretation and in [hosted x86-64 programs](tools/drivers/README.md#compare-fixed-clock-implementations)
at `-O0` and `-O2`. Each execution matched 390 expected replies across
29 histories, covering all 13 reply kinds. All 24 serialized orderings
of three releases and one retirement preserved the correct provider
state. The remaining histories cover independent services, repeated
acquisition, rate and accuracy limits, exact holder checks, replacement,
stale generations and malformed records. A separate typed call checked
the entire state after publication with explicit zero accuracy.

Those six interpreter groups took 71 seconds. The first compiled run
exhausted the 512 MiB command limit during the permutations with six
histories in one application. With at most two per application, all
seven groups passed in 403 seconds with a 304 MiB peak and swap disabled.
The [commands](tools/drivers/README.md#compare-fixed-clock-implementations)
use the same 512 MiB limit. Each history has a separate initial state.
The programs use fixed inputs and do not contact a device.

The [session commands](tools/drivers/README.md#exercise-a-compiled-board)
returned the recorded DTB digest and one drained service after cleanup.
A separate synthetic two-supplier case reached `Defer` with the first
supplier still held and then rolled back exactly that receipt. The
adapter checks also rejected an incomplete or changed reply history
without losing the last confirmed state.

The [acquisition checks](tools/drivers/ledger-cases.t) exercise the
[transition rules](design/driver-acquisitions.md) at every prefix of a
four-request plan. They check partial reversal after each release, refusal
of early transfer, mixed generations, stale confirmations, reused tickets,
out-of-order and repeated releases, terminal states and malformed records.
The [Topal suite](tools/drivers/README.md#check-the-acquisition-ledger)
replaces the Python runner. All 75 inputs and expected results matched
the six previous groups byte for byte. The original cases passed again
with the public replay function. Three direct application tests passed
with a 512 MiB command limit and swap disabled.

The [compiled ledger test](tools/device-tree/test_compiled_policy.py) checks
seven decisions on fixed snapshots. The interpreter and hosted
x86-64 programs at `-O0` and `-O2` returned the expected states and reasons.
Repeating a request kept both entries. A generation change preserved the
original plan and returned `MixedGenerations`. Beginning collection kept
the plan and started with no receipts. Transfer with work pending preserved
the complete state and reported `IncompletePlan`. Transfer after completion
and rollback with outstanding receipts retained tickets 8 then 7. Rollback
without holders finished immediately. These expressions call `prepare`,
`transfer` and `rollback` directly. Four calls to `advance` check ticket
identity across suppliers. Reusing the newest or oldest ticket fails.
Matching a service or generation number alone still allows acquisition.

The same comparison runs 24 complete event streams through `solve` and
`advance`. All three executions agreed with the expected ledger and reason
for every stream. The cases reach all five ledger states and all nine
refusal reasons. After acquiring tickets 7 and 8, releasing 8 first leaves
7 outstanding. In a separate attempt, releasing ticket 3 before ticket 7
gives `WrongRelease` and keeps both receipts. Later records cannot change
the first refusal. The cases also distinguish missing, nonnumeric and
extra fields and preserve ticket
4,294,967,303 across transfer. The [compiler notes](design/topal-gap-analysis.md#hosted-compiler-results)
explain how the state and receipt fields survive each fold.

The harness joins hosted programs and replays their prior input when a
new registry observation is needed. It checks every previous reply for
consistency. A live driver still needs a serialized owner for the current
state, bounded storage, provider capabilities, wait notifications and an
atomic handoff to publication. No device or guest takes part in the replay.

## Shutting down the clock registry

[TK-DEC-326](design/fixed-clock-shutdown.md) extends the same serialized
registry to shut down all origins on a board. The 27 additional histories
cover shutdown with and without holders, a service already retiring and
all 24 orderings of shutdown and three distinct ticket releases
on two services. The registry reports the number of tickets still held.
The last release acknowledges the ticket and drops the board state.
Subsequent publication fails even after every holding has drained.

The interpreter and the hosted x86-64 programs at `-O0` and `-O2`
matched all 708 expected replies in 56 histories, covering 16 reply
kinds. The shutdown cases contributed 318 of those replies. All nine
interpreter groups passed in 166 seconds. All eleven compiled groups,
including the two typed checks, passed in 1,255 seconds. Both runs
used the 512 MiB command limit with swap disabled.

Two fixture checks in the former Python harness tested input
preparation with a mock. Two histories produced separate
calls. Each of six unsupported characters in the last record stopped
the entire batch before comparison. These checks ran no Topal tool.

The [typed comparison](tools/drivers/clock-state.t)
checks more than the reply. At both optimization levels, shutdown preserved
the rate, explicit zero accuracy, generation, ticket 7 and next ticket 8.
Admission was closed. A different consumer could not release the holding.
The matching release returned `Detached` and `Released (1, 2, 7)` together.

[TK-DEC-868](design/source-architecture-review.md#tk-dec-868--exercise-fixed-clocks-through-the-registry-owner)
replaced both Python suites with [standalone Topal programs](tools/drivers/README.md#compare-fixed-clock-implementations).
All 56 input histories matched the earlier records byte for byte.
The 31 replay programs matched the 708 expected replies and the typed
program matched all four expected transitions under interpretation and
hosted x86-64 execution at `-O0` and `-O2`. The source, dependencies
and executable matched the manifest for each of the 64 builds. Both
direct file tests passed. These checks cover sequential registry behavior.

An earlier experiment combined eight histories in one application.
Interpretation matched. The bounded `-O0` execution returned status
247 without a result. The cause is unknown. That application was left
idle and its `-O2` build was skipped. The published cases use at most
two histories per application with the same 512 MiB command limit.

The [board session](tools/drivers/README.md#exercise-a-compiled-board)
checks the outstanding count against the acquisition ledger after setup
and each release. The shared clock board reported `[2, 1, 0]` after
successful setup. The command-line run with `--shutdown-before-release`
matched the [recorded digest](#hosted-verification), read 4,294,967,303 Hz
twice and released ticket 2 before ticket 1.
Retiring before request 2 gave `[1, 0]` during rollback,
and retiring before request 1 gave `[0]`. The board remained closed.
The default session checks for `waiting` from every retired provider
before shutting down the registry. A [synthetic reply](tools/device-tree/test_provider_policy.py)
of `drained` with one ticket outstanding stops the session at shutdown.
The same reply after the final release allows the session to finish.
A detached registry provides no evidence about device shutdown or
physical resource reclamation.

## Hosted verification

Use the [offline reader](tools/device-tree/README.md) for a JSON report on
one saved blob. The [reader tests](tools/device-tree/test_inspect_dtb.py)
cover inspection of three compiled fixtures, partial graphs, rejected
data, unavailable inputs, inconsistent selections and ambiguous paths.
All nine reader unit tests and nine command checks passed. The reader
checks the display format and node identities. Topal owns all decoding
and translation.

Build the interpreter from this checkout, then run the
[interoperability and rejection tests](tools/device-tree/test_device_tree.py)
from the repository root. Set `DTC` to an installed compiler path when
`dtc` is absent from PATH.

```sh
rtk scripts/run_bounded.py --memory-limit 1455M -- env RUST_MIN_STACK=16777216 CARGO_PROFILE_DEV_OPT_LEVEL=1 CARGO_PROFILE_DEV_DEBUG=0 CARGO_PROFILE_DEV_CODEGEN_UNITS=1024 CARGO_INCREMENTAL=0 cargo build -p topal-interpreter --locked -j1
rtk scripts/run_bounded.py --memory-limit 512M -- target/debug/topal test --jobs 1 linux-kernel/kernel/firmware linux-kernel/kernel/drivers
rtk scripts/run_bounded.py --memory-limit 512M -- env DTC="${DTC:-dtc}" python3 -B linux-kernel/tools/device-tree/test_device_tree.py -v
rtk scripts/run_bounded.py --memory-limit 512M -- env DTC="${DTC:-dtc}" python3 -B linux-kernel/tools/device-tree/test_inspect_dtb.py -v
rtk scripts/run_bounded.py --memory-limit 512M -- env DTC="${DTC:-dtc}" python3 -B linux-kernel/tools/device-tree/test_provider_policy.py -v
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_provider_graph.py -v
```

The Python harness invokes `dtc` on the checked-in source and supplies
each octet to the interpreter as three decimal digits because its input
is text. Only `solve` handles that transport. The public `decode` input
is a list of byte values. The test compares the full result with expected
values written independently from the fixture. A missing tool, timeout,
unexpected diagnostic or unsuccessful process fails the test. A rejection
requires the interpreter to finish successfully and return `None`.

All three firmware sources and both driver sources passed the Topal test
runner. The initial 22 decoder groups passed in three batches of one,
three and eighteen under a 512 MiB command limit with swap disabled.
The [nested structural case](#compiled-structural-decoding) later added
a twenty-third group. After the offset change, the board case and six
register and translation groups exercise the complete interpreted report.
The original three fixed clock groups took 201 s.
The four reference groups include the compiled fixture,
legacy aliases, invalid identities, mixed argument widths, opaque properties
and incomplete lists. The property groups include 18 cases for availability and
compatibility order and 12 cases for register descriptions and bus defaults.
The board test checks both the raw data and the derived entries for every
node. The translation groups exercise nested buses with changing widths,
partial coverage at an ancestor, exact 32-bit and 64-bit limits, identity
and absent mappings, unsupported bindings, incomplete tuples, overlapping
windows and overflow in either address space.

The installed `DTC 1.7.2-g53373d13` produced a 546-byte tree with four
nodes, 14 properties and one reservation above 32-bit address space.
The comparison covers ordered compatibility strings, an absolute alias,
a disabled node, empty property and non-text data. Synthetic controls
exercise free space, adjacent reservations ending at 2⁶⁴, shared strings,
opaque token-like bytes, malformed section boundaries, nesting and
transport errors.

| Reference artifact | SHA-256 |
| --- | --- |
| Installed compiler | `0f690efd51e6b32f42b3d286bc246bc49dfc3fe8fda24f1f58ddfe124988cdb5` |
| Board fixture source | `5fe46a6daa12d4a3029c5110edfa831349e3656b40d7466732a9a45005474c8d` |
| Board DTB, 546 bytes | `163f911bc80eb05f2ef9bf1dc2989e2bb9f43a9ca447643456f3e01cf7072324` |
| Provider fixture source | `5d0a049c2d1bda25c7017d9619f0c3c9e65e7d55c4392dd67c63f8b10326d473` |
| Provider DTB, 504 bytes | `968117172bf4b37018b4ff69391ad7555271fbe2debbfd96af691aaff1eaf9f4` |
| Cycle fixture source | `81e716bcb08372a6080a09cfc23c2fe5c95aa8c4d45d87ec99372b3718c980c7` |
| Cycle DTB, 351 bytes | `3e1ada09ad4d39fd9db471e08875c5fb190dca219cd7baeff3bbb808d95debf6` |
| Shared clock fixture source | `db870e229e013a7796d7ff17777c086798f84fc24ff31ffa98b9c0ebe362c246` |
| Shared clock DTB, 341 bytes | `6287994027869b634b9c88f4aeb55376c7d139eddebb4fb475d3b6ede758334f` |
| Clock ancestry fixture source | `f47dcd9acc4aad23fa92e15608e7ff50cb717aae28f8d9d7f99bb445d4abe93f` |
| Clock ancestry DTB, 450 bytes | `7cb1e641d1a12262fbae45b839fea82504ecdac01cb4938f640d4f6739ff44f0` |

## Acceptance limits

The hosted test accepts fixtures up to 4096 bytes and times out each
interpreter call after 60 seconds. Those are harness limits. The decoder
uses immutable lists and repeated scans. Before freestanding use it needs
a bounded boot input, explicit memory and time budgets, scale tests and a
qualified native build. No boot image or VM participated in this check.

The fixture supplies no hardware authority and leaves Q35 discovery through
ACPI and PCI unchanged. General binding validation, other bus types, DMA
and interrupt translation, population, firmware visibility, overlays and
qualification on a DTB boot path remain open under LK-DT-002 through LK-DT-004.

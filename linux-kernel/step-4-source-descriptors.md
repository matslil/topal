# Process descriptor comparisons in Topal

[TK-DEC-346](design/source-descriptors.md) connects the
[descriptor table](kernel/vfs/descriptors.t) to the
[immutable file](kernel/vfs/immutable-file.t) and
[directory](kernel/vfs/directory.t) owners. These ordinary Topal modules
run in the [hosted comparisons](tools/device-tree/README.md#check-process-descriptors).
The native provider still serves the guest.

All twelve descriptor cases passed in the interpreter and both hosted
x86-64 profiles under a 512 MiB limit. Five earlier file cases covering
lifetime, position, confirmation, open and seek lifetime passed. The
four directory comparisons for retained rows, listing validation,
`/bin` and completion also passed.

## From a slot to a read

1. Ask the table for an open proposal. `slots-opening` exposes a fresh
   description number only for a new open. The caller supplies the
   authorized backing and limits to the appropriate owner.
2. Use `slots-report` with the acquired reference, or no acquisition
   for a close. For a replacement, retain the new alias and close the
   former target privately. Use `slots-note` once per former reference
   with the original slot, original pair and actual close outcome.
3. Call `slots-finish` against the current table. Compare the original
   snapshot, the acquisition and every release in order. On
   `OwnerMismatch` keep the current table and all original owners.
   Only publish successful changes together. `slots-state` alone is
   a projection and can inspect a tentative proposal.
4. For a read, resolve the slot with `slots-reference` and use the
   matching owner. Only the owner retains the position.

For a file containing `abcd` the [file comparison](tools/device-tree/test_descriptors.py)
opens it twice and duplicates the first descriptor. The first descriptor
is marked close-on-exec.

| Operation | Description and serial | Result |
| --- | --- | --- |
| Read two bytes on 0 | 1, 1 | `ab` at offset 0 |
| Read one byte on 1 | 2, 1 | `a` at offset 0 |
| Read one byte on 2 | 1, 2 | `c` at offset 2 |
| Apply successful exec | 1, 1 | Close slot 0 and keep description 1 |
| Read through the old pair or slot 0 | Formerly 1, 1 | No reference |
| Read one byte on 2 | 1, 2 | `d` at offset 3 |
| Read two bytes on 1 | 2, 1 | `bc` at offset 1 |

A separate comparison reads both dot entries through a directory
description and replaces a file slot with an alias of that directory.
It releases the final file reference, observes an invalid old file pair
and reads the remaining 32-byte entry through the replacement. The
original directory alias now sees end of listing. Retiring the table
makes one nonfinal release followed by one final release.

## Failure and reuse

The sixteen-slot case fills the table, reuses a middle slot and then
reuses slot zero. Reusing an alias number allocates a new serial.
A failed exec preserves the original references. Successful exec can
release several aliases of different descriptions in interleaved order.

A regression first reproduced a stale proposal overwriting a changed
flag. Confirmation now compares the complete original slot rows, limit,
fresh description number, serial counters and status. Even an identical set of
live pairs can conceal an intervening open or duplicate followed by close.
The tests also reject incorrect acquisition, slot, reference, release
order, cardinality and finality. A failed backing check consumes no slot
or identity. The next valid attempt receives the expected number.

## Status through aliases

[TK-DEC-349](design/source-descriptors.md#tk-vfs-description-status-001)
retains status once per description. The four [hosted comparisons](tools/device-tree/README.md#check-shared-description-status)
passed with the interpreter and both x86-64 optimization levels.
The [flag case](tools/device-tree/test_open_flags.py) now observes the
word through the confirmed slot. The adapter supplies the native
value. The portable table treats it as opaque.

* With capacity available and no eligible status, `CheckOnly` allows
  lookup. Confirmation rejects both an empty receipt and a positive
  acquisition. Status zero on an eligible open remains observable.
* Two tables contain identical slot rows and serials but differ in
  status. A proposal from one fails against the other. The matching
  table accepts it and both aliases read the same status.
* Replacing a target changes the status observed through that number.
  An alias of the old target keeps its own description's status.
* A read of `ab` advances the shared position. Interchanging the
  close bits preserves status 165888 on both slots. Failed exec retains
  both references. Successful exec removes only the marked alias.
  The survivor still reports 165888 and reads `cd`. The last close
  removes the row. Reusing the slot starts a new description with
  status 32768.

The first lookup selected a list of three-integer rows. The interpreter
accepted it and both compiler profiles rejected that `select` subject
with `E-COMPILER-UNSUPPORTED`. A single ordered fold now carries the
optional status and avoids allocating a filtered list.

## Descriptor commands

[TK-DEC-350](design/x86_64-descriptor-control.md) separates the
[x86-64 argument decoder](kernel/arch/x86_64/vfs/fcntl.t) from the
[live table](kernel/vfs/descriptors.t). Six [command cases](tools/device-tree/README.md#check-descriptor-commands)
passed with the interpreter and both hosted x86-64 profiles.

The low word `0xffffffff` selects descriptor 4294967295. As a
duplication minimum the same word means −1. The checks include both
sides of the signed 32-bit boundary, upper register bits, invalid
model inputs and conflicting decoded actions. A dead descriptor
precedes an unsupported action or invalid minimum. A live descriptor
can distinguish a bad minimum from exhaustion above a valid minimum.

The owner comparison requests a close-on-exec alias at slot two.
Without an acquisition the slot remains absent. After confirmation,
reading `a` there advances the shared position. Clearing the new
slot's flag leaves the original flag set. The original slot reads
`bc`. Both retain status zero in this synthetic example.

`F_GETPIPE_SZ` selects a live pair for the pipe owner. The comparison
checks the pair and leaves endpoint validation and capacity open.
These command cases check semantic replies. See the [return values](#return-values)
for the separate numeric comparison. Delivery to an application remains open.

## Close and duplication

[TK-DEC-351](design/x86_64-descriptor-arguments.md) checks the low
32 bits of each descriptor and flag word. Five [cases](tools/device-tree/README.md#check-close-and-duplication)
passed in the interpreter and both hosted x86-64 profiles.

* With equal normalized descriptors, `dup2` keeps the live slot, its
  flag and its serial. An absent slot yields `BadDescriptor`. For
  `dup3`, equality yields `BadArgument` before either lookup.
* Of the 32 individual low flag bits, only bit 19 is accepted.
  High bits alone act like zero. The decoder also rejects synthetic
  inputs outside the unsigned 64-bit domain.
* After reading `a` on slot 0, a replacement missing the old target's
  release fails. Slot 1 still reads `ab` from its own position zero.
  With the release confirmed, slot 1 now names description 1, serial
  2 with close-on-exec set and status zero. Closing slot 0 leaves
  slot 1 able to read `bc` at offset one. Its final close removes
  the last reference.

The [isolated compiler test](../src/topal-compiler/src/systems_word_predicate.rs)
verifies LLVM for `dup3-flags?` and `dup3-valid?`. Each low-word
conversion accounts for 11,168 bytes of source evaluation and 24
bytes for the argument bridge. Adding 32 bytes once gives allocation
bounds of 11,224 and 33,608 bytes for one and three words respectively.
These bounds cover only the two predicates.

At TK-DEC-351 the combined regression run passed all 36 selected cases under a
512 MiB limit. It included 12 table, seven pathname, two open flag,
four status, six command and five close and duplication cases.

## Return values

[TK-DEC-352](design/x86_64-descriptor-results.md) uses the current
sixteen-slot table, a plan and its receipt. `slots-return` checks the
profile and calls `slots-finish` before selecting any number. The
[x86-64 adapter](kernel/arch/x86_64/vfs/descriptor-arguments.t) supplies
the status limit, flag and error numbers. Read `slots-return-state` and
`slots-return-value` from the **same** completion.

| Fixed input | Value | Table observation |
| --- | --- | --- |
| First assignment without a receipt | `None` | Slot 0 remains absent |
| Same assignment with the expected pair | `Some 0` | Slot 0 is live with its close bit set |
| Clear the bit, then query it | `Some 0` twice | Status remains 34816 |
| Duplicate at minimum 15, then repeat | `Some 15`, `Some -24` | Slot 15 retains its first alias |
| Minimum 16 on live and absent sources | `Some -22`, `Some -9` | The source check comes first |
| Equal absent slots for `dup3` | `Some -22` | Equality precedes lookup |
| Invalid source replacing slot 15 | `Some -9` | Slot 15 still holds description 1, serial 2 |
| Replace slot 1 without the correct final release | `None` | Description 2 remains live there |
| Confirm the same replacement | `Some 1` | Slot 1 now shares description 1 and status 34816 |

The [owner case](tools/device-tree/README.md#check-descriptor-results)
checks actual replies from the immutable Topal file model. A wrong
serial and a stale plan both withhold the number. After the new alias
reads `a`, a close missing its release retains that alias. A confirmed
close returns zero, a second close returns −9 and the survivor reads
`bc` starting at offset one.

The width case observes 4294967295 as a positive status. A synthetic
status one larger prevents assignment and cannot be returned by an
observation. A delegated capacity query, a missing open request,
invalid input words and a table with the wrong capacity also produce
no number. Even a matching report for exec or retirement leaves the
original table intact through this interface.

The interpreter rejected a result record containing the table union and
an optional integer with `E-UNSUPPORTED-RESULT-CLASSIFIER`. A dedicated
`SlotCompletion` union now carries either the table and a number or the
unchanged table alone. This preserves the distinction between no result
and success on slot zero.

All six result cases and 15 earlier comparisons passed in the
interpreter and both hosted x86-64 profiles in one 512 MiB run.
The earlier cases covered all five argument and six command checks,
capacity, stale status, sixteen slots and refused ownership. The five
isolated compiler checks passed again after adding the target encoding.
No guest received these results.

## Compiler coverage

Finding the lowest available number exposed a compiler rejection of an
integer accumulator over product rows. The [shared example](../examples/language/list-product-values.t)
checks order and the empty case. Selected identifiers 1 and 3 yield 13.
An empty scan returns its seed of −1. The [frontend test](../src/topal-language/src/compiler_model/tests/fold_product_rows_into_int.rs)
checks the destructured fields and rejects a Boolean result and traversal
control on these rows. The existing [fold rule](../spec/containers.md#topal-collection-fold-001--left-ordered-list-fold)
and the [separate traversal rule](../spec/compiler.md#topal-compiler-traversal-control-001--private-traversal-control)
are unchanged.

The four compiler model checks for integer, optional and sum state and
integer traversal control passed. The five isolated compiler tests
covering file, directory and descriptor sources also passed. Their LLVM
checks cover [individual predicates](step-4-device-tree.md#checking-two-decisions-before-kernel-integration).
They give no freestanding evidence for the complete table.

## Inheriting the initial descriptors

[TK-DEC-358](design/source-descriptors.md#tk-vfs-descriptor-handoff-001)
models the transfer after the final serial refill. The [x86-64 binding](kernel/arch/x86_64/vfs/descriptor-arguments.t)
supplies the four initial statuses. The serialized owner keeps the
originals until all four assignments agree. Each provisional open
uses the ordinary table and owner checks. Read the resulting reference
with `slots-handoff-reference`. Looking up the slot directly could find
an earlier reference after a rejected second handoff.

The seven [hosted comparisons](tools/device-tree/README.md#check-inherited-descriptors)
passed in the interpreter and both x86-64 builds under 512 MiB.
All twelve table comparisons, five descriptor argument comparisons
and four related immutable file cases also passed. Fourteen selected
compiler tests passed under the approved 1,455 MiB limit. They cover
name acquisition, predicates and bounded windows, including predicates
from the amended modules. They do not execute the handoff.

* Standard input, output and error occupy slots zero through two.
  The read-only member occupies slot three. All close flags are clear.
  The next open receives slot four and description five.
* Missing, extra, repeated or stale replies and a rejected final
  status leave slot zero available. The next open still receives
  description one. Closing the last slot of a previously used table
  does not make it fresh again.
* The member owner compares the retained facts with object five from
  the [boot namespace](kernel/linux/boot-namespace.t). With `ab` already
  read, slot three reads `cd`. The previous description number in the
  example no longer resolves. A smaller profile also preserves its
  two-byte transfer quantum and five-byte offset limit.
* A wrong predecessor, previous alias, missing or different metadata,
  or a wrong confirmation cannot transfer the file. Swapping the
  middle stream replies leaves the previous owner in place. After a
  successful retry a duplicate reads `c` and slot three reads `d`.

The three stream replies are synthetic. The test owns four bytes
of ordinary data. A successful comparison cannot establish authority
over an actual stream, validate a reserved archive or demonstrate
consumption of the predecessor. Those are obligations of the
[native owner](design/reusable-static-file-descriptions.md#construction-and-executable-backing).

## Console device identity

[TK-DEC-359](design/initial-descriptor-fstat.md) corrects two fields.
The [Linux 7.2.9 encoding](knowledge/x86_64/abi-and-entry.md#lk-x64-stat-device-001--native-special-device-identity)
gives ttyS0 major 4 and minor 64. The old value encoded major 68
and minor zero. Also, the reusable provider filled the containing
device with the boot filesystem identity before choosing the console.

| LP64 field | Previously | Required |
| --- | --- | --- |
| `st_dev` at offset 0 | 0 in the initial and shell paths, 1 in the reusable table | 0 in all three |
| `st_rdev` at offset 40 | `0x4400` | `0x0440` (1088) |

The [compiler fields](../src/topal-compiler/src/systems_console_stat.rs)
start with a cleared record. The [initial provider](../src/topal-compiler/src/systems_provider_emit_user_syscalls.rs)
and [shell](../src/topal-compiler/src/systems_process_entry_files.rs)
use the complete field list. The [reusable provider](../src/topal-compiler/src/systems_file_descriptions.rs)
adds the character fields only on the stream path. Boot objects,
volatile files and pipes continue to set their own device numbers.
No mapping, validation or transfer policy changed.

The regression reproduced 17408 in the checked source before the fix.
The production, [pre-frame](labs/qemu/x86_64/pre-frame-kernel-root.md)
and tail roots now yield 1088. Both the frontend and semantic validator
reject 17408. A separate comparison checks all 144 bytes of the
compiler field list against fixed LP64 offsets. The source change in
each root is confined to `console-special-device`.

### Following a stream after handoff

[TK-DEC-360](design/boot-stat.md#tk-vfs-inherited-observation-001)
uses the original description identities and statuses together with
the current slot's confirmed owner and serial. These facts identify
streams only within one serialized process lifetime. The
[x86-64 adapter](kernel/arch/x86_64/vfs/descriptor-arguments.t)
selects the same character device for input, output and error. The
[encoder](kernel/arch/x86_64/vfs/stat.t) shares record preparation
and completion with files and directories.

* The [console comparisons](tools/device-tree/README.md#check-console-metadata)
  check all three streams and a close-on-exec alias after the original
  closes. Following successful exec, the removed slot gives `EBADF`.
  A stale owner reply supplies no result.
* Duplicating output onto slot zero retains the console. After it
  closes, a new description with the old input status in slot zero
  cannot obtain the console record.
* Direct `fstat`, null and empty names with `AT_EMPTY_PATH` agree.
  A relative name based on a console returns `ENOTDIR` even with
  no writable destination. A missing base gives `EBADF`. Absolute
  names and early name errors stay with the namespace.
* A 143-byte destination gives `EFAULT` with no candidate. Either
  wrong device field in a full-length receipt prevents success.

### Verification boundary

Seventeen selected compiler tests passed under the approved 1,455 MiB
limit. They cover the three console checks, four name decisions and ten
predicate and window cases. The hosted compiler rebuilt with 20
unused-code warnings. The interpreter rebuilt under 512 MiB using the
same updated language dependencies. The seven console, six boot stat,
seven pathname stat, seven delivery and seven handoff cases passed
under 512 MiB in the interpreter and both hosted x86-64 profiles.

The compiler's existing shell fixture also checked the former device
value as two separate bytes. A follow-up corrected that expectation
and the corresponding lab data. The five changes to fixture and
observation source were checked against their previous values without
executing the lab. After those fixes and an explicit widening of the
32-bit device number, all 17 compiler checks and seven console cases
passed again with the rebuilt tools. Formatting and source size checks
passed. Clippy completed with warnings and no remaining warning on
the new conversion.

No existing application binary or saved evidence was changed.
The [earlier measurements](step-4-initial-descriptor-fstat.md)
predate this correction. Guest linking, the full native record, transfer
and staging erasure remain unverified on this revision.

## Seeking through a descriptor

[TK-DEC-361](design/immutable-file-description.md#tk-vfs-immutable-extent-001)
adds the two absolute searches in the [Linux 7.2.9 contract](knowledge/x86_64/abi-and-entry.md#lk-x64-lseek-001--dense-file-positions).
The [table](kernel/vfs/descriptors.t) compares the observed pair with
the current slot before forwarding its serial. The [x86-64 adapter](kernel/arch/x86_64/vfs/descriptor-arguments.t)
checks the inherited profile and the register images. A closed slot
gives `EBADF` even with selector five. That selector on a live stream
gives `EINVAL`. Every valid mode on the stream gives `ESPIPE`.

The [immutable owner](kernel/vfs/immutable-file.t) requires a single
named choice and a current reference. After inheriting a four-byte
member at position two the [alias case](tools/device-tree/test_descriptor_seek.py)
shares the description with a new slot.

| Request | Result | Observation |
| --- | ---: | --- |
| Search for data from byte one | 1 | The original slot reports position one |
| Search for a hole from zero | 4 | Position is at EOF |
| Seek from the end by minus one | 3 | The original slot reads `d` |

Failed searches at the signed minimum, minus one, EOF or beyond return
`ENXIO`. Two failing arithmetic seeks and an unsupported mode follow.
A final position query still gives two. The [owner cases](tools/device-tree/test_immutable_file.py)
also search an empty file and three zero bytes. Replacing descriptor
zero with a file alias permits a seek through zero. The old input
reference cannot authorize a second seek. Absent or contradictory
owner results withhold the application result.

### Provider and evidence

The [reusable provider](../src/topal-compiler/src/systems_file_descriptions.rs)
already accepted all five native selectors before dispatch. It then
rejected both searches for the immutable kind. The [new decision](../src/topal-compiler/src/systems_dense_seek.rs)
rejects directories first and compares the absolute word with the
retained length. Data uses the existing checked start path. A hole
publishes the retained size. Both share the arithmetic position store.
The volatile owner keeps its own resident-page search.

Twenty named compiler cases passed under the approved 1,455 MiB
limit. Two check the provider's branch destinations on scalar inputs.
One [predicate case](../src/topal-compiler/src/systems_word_predicate.rs)
verifies LLVM for `file-extent-present?` with two unsigned words and
an 80-byte allocation bound. Its negative-input case belongs to the
hosted source comparisons. The provider does not yet invoke that Topal
predicate. The other seventeen cases check adjacent console, name,
numeric predicate and window behavior.

The first hosted versions used a nested tuple parameter, a list of
union actions, an optional record result and a field access directly
on a call. At least one tool rejected each form. The current modules
use a pair check, a union tracking the selected action, a record with
an optional reference and named intermediate values. No core language
change was needed.

After rebuilding the hosted compiler, the 23 selected comparisons
passed in the interpreter and both x86-64 optimization profiles with
a 512 MiB limit. They include six [descriptor seeks](tools/device-tree/README.md#check-descriptor-seeks),
eight file cases and three each for handoff, descriptor arguments
and console identity. The selection matched the report exactly.
After adding a compile-time signed length check, all 20 compiler cases
and the six documented seek cases passed again with the rebuilt tools.
Rust formatting and source size checks passed. Clippy completed with
warnings elsewhere in the compiler. The dense seek module had none.

These are source and compiler checks. They leave native control flow,
code size, final linking, guest execution and physical ownership open.

## Reading through a descriptor

[TK-DEC-362](design/immutable-file-description.md#tk-x64-descriptor-read-001)
connects the [x86-64 arguments](kernel/arch/x86_64/vfs/descriptor-arguments.t)
to a [slot observation](kernel/vfs/descriptors.t) and the existing
[immutable owner](kernel/vfs/immutable-file.t). It implements the
[pinned read ordering](knowledge/x86_64/abi-and-entry.md#lk-x64-read-001--shared-and-positional-reads)
on ordinary values. The [comparison](tools/device-tree/test_descriptor_read.py)
includes the handoff of a four-byte `abcd` file after the first two
bytes were read.

| Request | Returned bytes | Shared position |
| --- | --- | ---: |
| Read one byte at offset zero through a duplicate | `a` | 2 |
| Read one byte sequentially through the original | `c` | 3 |
| Read nine sequentially through the duplicate with room for one | `d` | 4 |

A separate case seeks to the largest signed position. One sequential
byte would overflow, so the read returns `EINVAL` before checking EOF.
A positional read of two bytes at one returns `bc`. A zero-byte
sequential read still observes the maximum. No temporary seek is needed.

### Reading a Device Tree property

The [synthetic tree](tools/device-tree/test_descriptor_read.py) supplies
the bytes for `/sys/firmware/devicetree/base/zero`. After the four
inherited slots, normal lookup, access and open bind the one-byte
property at object 104 to descriptor 4, description 5 and serial 1.
The caller requests two bytes with capacity for one. A positional
read at zero and the next sequential read each return one zero byte.
Only the latter advances to position one. Another sequential read
returns an empty result without a transfer. This checks a new owner
outside the four inherited descriptions.

### Ordering and completion

1. `decode-read` withholds the descriptor on an invalid register image
   or a negative supplied offset. Only the latter gives `EINVAL`.
   Otherwise `read-descriptor` gives the low unsigned word.
2. `slots-io-source` confirms the selected descriptor and live serial.
   `descriptor-read` checks that the observation names this slot.
   Confirmed absence gives `EBADF`. The inherited streams reject
   positional reads with `ESPIPE` before testing access direction or
   the count. Positive sequential input is left to the stream owner.
3. Check numerical range before the signed file interval. The test
   compares exact addition with an independent subtraction bound.
   The file owner checks the entire count before clipping by remaining
   bytes and quantum. The 258-byte case selects 256, then a positional
   prefix of three and the two remaining sequential bytes.
4. `file-prepare-read` retains the initial and tentative states within
   the call. `file-read-transfer` offers a positive prefix only when
   the capacity covers it. `file-finish-read` requires all the exact
   bytes or no receipt when no transfer was offered. The caller uses
   `file-completed-read` for the resulting transition and matches
   `file-read-outcome` with the plan through `descriptor-read-result`.

Two negative controls first exposed incorrect results. The adapter
accepted interchanged one-byte reports and interpreted unknown capacity
as a confirmed failure. The [corrected controls](tools/device-tree/README.md#check-descriptor-reads)
retain the original description and serial, offset choice and requested
count. Missing capacity withholds a positive read. Zero known capacity
gives `EFAULT` for a positive transfer. An absent, truncated, altered or
overlong receipt preserves the old position. A successful zero-byte
result remains distinct from an absent result.

### Read verification boundary

All twelve named [read comparisons](tools/device-tree/README.md#check-descriptor-reads)
and the additional Device Tree comparison passed under 512 MiB in the
interpreter and both hosted x86-64 optimization profiles. Eighteen
adjacent cases passed with the rebuilt compiler, including all six
seek cases, six file cases and two each for handoff, descriptor
arguments and console identity. The compiler build emitted 20 warnings.
All 21 selected compiler tests passed under the approved 1,455 MiB
limit. Rust formatting and source size checks passed.

The [compiler test](../src/topal-compiler/src/systems_word_predicate.rs)
verifies LLVM for `read-range-fits?` on two unsigned words. The addition
needs 65 bits. The allocation bound of 400 bytes includes 48 bridge
bytes, 320 for source evaluation and 32 for the result. This bound
applies only to the predicate.

The [native read](../src/topal-compiler/src/systems_file_descriptions.rs)
and [native positional path](../src/topal-compiler/src/systems_positional_transfer.rs)
still implement the corresponding provider decisions separately.
These comparisons assume a single serialized owner, the declared
limits and a confirmed immutable backing. They cannot authenticate
identical reports from separate calls. They do not exercise live
memory, stream input, pipes, directories, mutable files or erasure.

## Four-level range correction

[TK-DEC-363](design/immutable-file-description.md#tk-x64-descriptor-read-001)
corrects the earlier boundary for a variable-size transfer. The
[pinned x86-64 sources](knowledge/x86_64/file-transfer-research.json)
reserve the last page of the four-level range. The largest admitted
sum is 140737488351232. An empty interval there fits. One byte
starting there exceeds the limit.

The [arithmetic check](tools/device-tree/test_descriptor_read.py) uses
subtraction on twelve pairs of nonnegative integers. Four results
disagreed before the correction. The [Topal predicate](kernel/arch/x86_64/vfs/descriptor-arguments.t)
and [shared compiler provider](../src/topal-compiler/src/systems_file_descriptions.rs)
now use the same end limit. The [128-byte case](../src/topal-compiler/src/systems_process_entry_files.rs)
already used that boundary and now derives it from the shared constant.
The native wrap and permission checks remain in place. The hosted
numbers are data throughout the comparison.

## Reading a directory

[TK-DEC-364](design/directory-description.md#tk-x64-directory-io-001)
uses the [Linux 7.2.9 directory contracts](knowledge/x86_64/abi-and-entry.md#lk-x64-directory-io-001--byte-reads-and-directory-iteration).
The [descriptor adapter](kernel/arch/x86_64/vfs/descriptor-arguments.t)
and [directory owner](kernel/vfs/directory.t) distinguish three
questions in a single serialized call.

1. A byte read resolves the current slot. The owner must confirm a
   measured directory and live serial. After range and positional
   checks it gives `EISDIR`, including at count zero. A missing
   confirmation cannot establish the type. The cursor stays put.
2. `decode-listing` takes the low 32 bits of both `getdents64` words.
   `descriptor-listing` checks the slot observation. Missing slots
   give `EBADF`. The inherited descriptions and a confirmed regular
   file give `ENOTDIR`. `confirm-listing` withholds the request on
   conflicting, incomplete or stale reports.
3. `directory-prepare-slot` retains the plan. The
   [encoder](kernel/arch/x86_64/vfs/dirent64.t) checks the selected
   entries and capacity. Pass the current `directory-staging` result
   and reported bytes to `dirent64-delivery`. Only its confirmation
   supplies the count to `directory-finish`. Check the transition
   with `directory-completion` and `dirent64-result`.

The [directory comparisons](tools/device-tree/README.md#check-directory-descriptors)
install a synthetic `/bin` listing without a directory-only open flag.
The owner has three entries.

| Observation | Result | Next index |
| --- | --- | --- |
| First request allows only 23 bytes | `EINVAL` | 0 |
| Private staging holds only 23 bytes | No result | 0 |
| Writable capacity is 47 for a selected 48 | `EFAULT` | 0 |
| Missing capacity or exchanged dot records | No result | 0 |
| Exact `.` and `..` records | 48 | 2 |
| Reuse the earlier plan | No result | 2 |
| Read `busybox` through the duplicate | 32 | 3 |
| Read through the original at EOF | 0 | 3 |

These are separate branches from the indicated starting states.
The comparison packs expected bytes independently using the pinned
layout. Matching bytes alone cannot identify another call that
produced the same records. The owner must remain serialized.

### Directory verification boundary

All ten [named comparisons](tools/device-tree/README.md#check-directory-descriptors)
passed under 512 MiB in the interpreter and hosted x86-64 builds at
`-O0` and `-O2`. A second open of the same listing got owner 6.
Both first serials were one. Neither owner could stage the other's
plan. The second open offered the dot entries while owner 5 still
offered `busybox`.

The Device Tree case starts with a synthetic flattened tree, opens
`/sys/firmware/devicetree/base` through the namespace and access policy
and installs owner 5 at descriptor 4. The listing contains `.`, `..`,
`flag`, `zero` and `port@2`. All 128 bytes matched the independent
records, including padding and next cookies. The index advanced to five.

The [compiler comparison](../src/topal-compiler/src/systems_word_predicate.rs)
checks generated LLVM for `directory-interval-fits?`. Its two unsigned
inputs require a 65-bit sum. The predicate alone has the same 400-byte
allocation bound as the range comparison. All 22 selected compiler
checks passed. The compiler rebuilt with 20 warnings. Formatting and
Rust source sizes passed. Clippy completed with 1,120 compiler library
warnings. The thirteen read comparisons passed again.

These results cover source decisions and synthetic receipts. They
leave live permission checks, actual copying, concurrent access,
partial transfers, terminal erasure and a fresh kernel boot open.
No guest was built or run for these checks.

## Keeping several range descriptions

[TK-DEC-732](design/immutable-file-description.md#tk-vfs-range-files-001)
keeps live regular file owners together. The
[comparison](tools/device-tree/test_range_files.py) starts from
four inherited slots. Opening inode 13 twice gives slot 4 reference
`(5, 1)` and slot 5 reference `(6, 1)`. The same five bytes,
mode and link count are visible through both. The
[collection](kernel/vfs/immutable-file.t) finds each description
from the [table's reference](kernel/vfs/descriptors.t). Neither
reference identifies the other open.

A missing backing, changed slot flag, mismatched first reference,
alias serial, repeated identity or older installation leaves the
collection unchanged. Both cases passed both interpreters and hosted
x86-64 at `-O0` and `-O2` under 512 MiB after renaming a test
binding shared with the seek fixture. These checks use synthetic
tables and file views. A serialized process owner must still keep
the table, descriptions and backing storage together.

[TK-DEC-733](design/immutable-file-description.md#tk-vfs-range-files-001)
duplicates slot 4 into 6 and closes the original and the alias in
turn. Replacing slot 5 twice first removes description 6 and then
replaces one alias of description 5 with another. The next open
uses description 7. A wrong source, stale serial, changed flag,
wrong finality, incomplete release or crossed confirmation cannot
publish the proposed edit.

The interpreter needed a destructured pair. The hosted compiler
needed a report with an explicit validity field and named intermediate
results. With those changes all five collection cases and the four
earlier installation, slot and reuse comparisons passed both
interpreters and hosted x86-64 at `-O0` and `-O2` under 512 MiB.
Mixed providers and process teardown remain separate obligations.

[TK-DEC-734](design/immutable-file-description.md#tk-vfs-range-files-001)
reads `ab` on slot 4. Slot 6 now asks for offset 2 while slot 5
still asks for offset 0. A positional read of `de` on slot 6
preserves both positions. Repeating the original sequential result,
closing the issuing slot or adding and dropping an alias invalidates
the saved description. The last case changes only the next serial.

The [read cases](tools/device-tree/test_range_files.py) also cover a
wrong copy receipt, a decision for a different description or serial,
an unavailable destination and an absent slot. The interpreter needed
separate functions for nested selections. The three new cases and
four earlier request, no-data, incomplete and provider identity
cases passed both interpreters and hosted x86-64 at `-O0` and `-O2`
under 512 MiB. Provider bytes and copy receipts are synthetic.

## Checking the issuing description before a copy

[TK-DEC-846](design/immutable-file-description.md#tk-vfs-range-files-001)
adds a check between private assembly and the first offer to the
copy owner. The [range collection](kernel/vfs/immutable-file.t)
looks up the original reference in the current collection and
compares the whole saved description. It also checks the reference,
offset choice and requested count from the current descriptor plan.
Publication still performs its own checks after the copy.

In the [comparison](tools/device-tree/test_range_files.py) slot 4
can offer `ab`. Closing the separate open in slot 5 preserves that
offer. Using the plan for slot 5 or the alias in slot 6 fails.
A positional read at zero and a sequential read starting at zero
cannot exchange plans. Neither a changed count nor an incomplete
assembly supplies bytes. Advancing the shared offset, closing the
issuer or closing the alias suppresses the old offer. Adding then
dropping an alias also invalidates a call from before the duplicate,
even though only the next serial changed.

Topal lint passed. The new comparison and three existing read cases
passed both interpreters, hosted x86-64 builds, artifact checks and
results at `-O0` and `-O2` under 512 MiB. The data and copy receipts
are synthetic. User memory access and live serialization remain open.

## Returning a range read through the x86-64 adapter

[TK-DEC-847](design/immutable-file-description.md#tk-x64-range-read-001)
puts selection, copy offer and publication in the
[x86-64 range binding](kernel/arch/x86_64/vfs/range-read.t).
The serialized caller keeps the original descriptor, destination,
count and offset words together. At each step the binding uses the
[argument decoder](kernel/arch/x86_64/vfs/descriptor-arguments.t)
and [slot table](kernel/vfs/descriptors.t) to confirm the current
file reference. Only selected range descriptions enter this path.
The portable file request never contains the destination.

The [comparisons](tools/device-tree/test_range_read.py) use a
five-byte file opened twice. A sequential read on slot 4 offers
`ab` at 4096. After receipt, its alias in slot 6 sees offset 2.
A positional read of `de` at file offset 3 uses destination 8192
and leaves that shared offset at 2. Slot 5 stays at offset 0.
Changing only the destination or bytes on the receipt withholds
the result. So does changing the slot or current owner. Repeating
a sequential receipt cannot advance the position again. Closing
the original slot leaves the alias live.

EOF and a zero count need no copy and return zero. Capacity for
only one of two bytes gives `-14` without requesting data. An
unsolicited receipt at EOF suppresses the result, including one
for a different destination. The words are fixed numerical inputs.
No live mapping, actual user copy, erasure or guest execution is
verified here.

The selection check also confirms that descriptor word 4294967300
selects slot 4. A stream, missing slot, absent file owner or negative
positional offset yields no range request. Topal lint passed. All five
[comparisons](tools/device-tree/README.md#check-the-x86-64-range-read-binding)
passed both interpreter modes and the hosted x86-64 builds, artifact
checks and results at `-O0` and `-O2` under 512 MiB.

## Checking nominal fields in a read result

Returning a generic caller value together with the VFS union
`RangeCall` exposed `E-UNSUPPORTED-RESULT-CLASSIFIER` in the
[interpreter](../src/topal-language/src/source/execution.rs).
The declaration check recognized a union at the outermost level
but lost the visible declarations inside positional products.
The [value check](../src/topal-language/src/source/supported_generator_value_classifier.rs)
also needed to compare the actual declaration at each nested field.

The [regressions](../src/topal-language/src/source/tests/evaluate.rs)
use a small independent union in a nested tuple. They cover a
generic result, a concrete argument, an unknown classifier, wrong
field types and two declarations with identical names and payloads.
Both regressions failed before the change. All 243 selected source
tests passed after it. This implements the existing
[recursive product and sum requirement](../src/topal-interpreter/se-requirements.md#topal-intp-subset-190--recursive-products-and-general-sums).

The next result paired a union with a record. The interpreter treated
the first field's colon as a [generic constraint](../spec/functions.md#topal-function-capability-generic-001--capability-constrained-type-variables)
on the entire pair. A separate regression reproduced the failure with
a generic value and a two-field record. Restricting the constraint
check to a single outer binding kept the real generic parameter and
restored the record checks. All 244 selected source tests then passed.

## Keeping the original destination through storage

[TK-DEC-848](design/immutable-file-description.md#tk-vfs-range-advance-001)
keeps the [x86-64 arguments](kernel/arch/x86_64/vfs/range-read.t)
with one [private call](kernel/vfs/immutable-file.t). Previously
the caller supplied the words again at offer and return. A different
valid destination left the portable request unchanged. The binding
now captures the words and inherited descriptions once. The VFS
carries that value unchanged through proposal and confirmation.
Copy and return accept the retained pair and current owners.

The [two-piece case](tools/device-tree/test_range_read.py) compares
independent reads from the same initial state. Both request two
bytes from description 5 at offset zero. Storage sees the same
request and reports for both destinations. Confirming `a` leaves
one byte at offset 1 and offers no copy. Confirming `b` against
the original request offers `ab` at 4096 or 8192 according to the
invocation. A receipt for the other destination leaves offset zero
unchanged. Confirming only the suffix as a new request gives no
transfer or result.

Topal lint passed. All six [adapter cases](tools/device-tree/test_range_read.py)
and nine [file collection cases](tools/device-tree/test_range_files.py)
passed both interpreters and hosted x86-64 builds, artifact checks
and results at `-O0` and `-O2` under 512 MiB. The caller must still
serialize each operation and preserve the returned pair. The checks
do not establish live storage, user copy or erasure.

## Checking the final provider reply before copy and return

[TK-DEC-849](design/immutable-file-description.md#tk-vfs-range-advance-001)
keeps the original invocation and the final provider proposal
together. Use [`ranges-hold`](kernel/vfs/immutable-file.t) for a
completed delivery. A partial confirmation belongs to the existing
loader. Passing it to this operation discards the assembly instead.
Both [target operations](kernel/arch/x86_64/vfs/range-read.t) check
the current provider reply before the usual slot and file checks.

The [synthetic comparison](tools/device-tree/test_range_read.py)
assembles `ab` from two pieces. Only the receipt for `b` at offset 1
with the original two-byte request can confirm the last step. A
receipt for `ab` at zero, a new owner, a different byte or a further
window blocks the copy. Restoring a missing reply cannot repair a
refused delivery. Withdrawal after the offer withholds the result
even given an exact copy receipt. The alias still reads at zero.
With a current reply at both checks and a matching copy at 4096,
the caller receives 2 and the alias starts at 2.

Topal lint and all seven binding comparisons passed under 512 MiB.
Both interpreters agreed with the expected values. Hosted x86-64
builds, artifact checks and results passed at `-O0` and `-O2`.
The interpreter rejected an earlier optional tuple result containing
a generic context and a named call. The delivery keeps the existing
failed call on refusal, so both branches return the ordinary pair.

The [mounted owner](design/root-block.md#tk-ext4-root-session-001)
must obtain each reply from the same collection on the current
assignment. The comparison supplies replies directly. It cannot
establish that a caller obtained a fresh observation, performed a
copy or retired the delivery once.

## Taking each reply from the mounted collection

[TK-DEC-850](design/root-block.md#tk-ext4-root-session-001) connects
the [startup binding](kernel/arch/x86_64/startup/mounted-read.t)
to the [file owner](kernel/filesystems/ext4.t). Pair the held
delivery with the collection that confirmed it. Both `offer` and
`finish` take a mount number and current volume selection. Each
obtains its own reply from that collection before calling the
[target adapter](kernel/arch/x86_64/vfs/range-read.t).

The [binding test](tools/device-tree/test_mounted_delivery.py)
compares the public declaration of `root-collection-reply` with
the declaration in a small test double. Only the double goes into
the test library. It has its own opaque collection and answers for
one fixed assignment. An unchanged assignment offers `ab` at 4096
and a matching receipt advances the alias to offset 2. A new mount,
a changed assignment or a missing volume withholds the offer.
Losing the volume at return leaves the alias at zero. A different
description in the collection reply blocks both operations even
on the right assignment.

Topal lint passed for the binding. Both interpreters and hosted
x86-64 builds, artifact checks and results at `-O0` and `-O2`
passed under 512 MiB. This checks how the adapter uses the public
interface. Actual ext4 collection, live assignment observations,
memory copies and guest execution remain unverified here.

## Carrying a delivery across confirmed pieces

[TK-DEC-851](design/immutable-file-description.md#tk-vfs-range-advance-001)
lets the [file owner](kernel/vfs/immutable-file.t) keep the target
invocation through an unknown number of pieces. Start with
`ranges-await` only when there is an initial provider request.
`ranges-submit` proposes a piece. Give the report to the same loader
and apply its confirmation with `ranges-continue`. Check
`ranges-progress` before choosing the next action.

| Waiting | Ready | Action |
| --- | --- | --- |
| Yes | No | Keep the call private and continue with its loader. |
| No | Yes | Retain the delivery for checked copy and publication. |
| No | No | Retire the operation without publishing a result. |

The [two-piece case](tools/device-tree/test_range_read.py) checks
that a confirmed prefix remains private. Confirming the suffix
offers both bytes at the original destination and a matching copy
advances the alias to 2. A false claim of completion on the prefix
refuses the read. Supplying the right suffix afterwards cannot
recover it. Restarting at the prefix and appending another piece
after completion also fail.

Topal lint passed. Delivery progress, final confirmation, retained
destination and reads without a copy passed both interpreters
and hosted x86-64 builds, artifact checks and results at `-O0`
and `-O2` under 512 MiB. These four comparisons supply synthetic
provider inputs.

## Collecting a mounted delivery with its caller

[TK-DEC-852](design/root-block.md#tk-ext4-root-session-001) keeps
the [VFS delivery](#carrying-a-delivery-across-confirmed-pieces)
and [root collection](kernel/filesystems/ext4.t) together. The
[collector](kernel/filesystems/ext4-vfs.t) takes a staged offer and
one current assignment. It derives the piece, proposes the report
and checks the reply internally. The returned values can pass directly
to the [startup binding](kernel/arch/x86_64/startup/mounted-read.t)
when the delivery is ready. A pending delivery still needs the
loader from the returned collection.

The [missing-root case](tools/device-tree/test_root_delivery.py)
uses the real ext4 module with no selected volume, path or grant.
The independent descriptor requests two bytes. There is no block
request and the collection returns three absent fields. The
delivery is neither waiting nor ready. It offers no copy and even
a matching destination and byte list give no signed result. The
alias still starts at zero. The first compiler comparison lacked
the extent tree dependency. Selecting it explicitly also checks
that a one-byte index cannot request a block.

The [two-piece exchange](tools/device-tree/test_mounted_delivery.py)
uses a synthetic provider in place of ext4. The four declarations
used by this exchange match the production interface. It returns the VFS
report only on acceptance. The first confirmation includes offset
1 and one byte remaining. The second keeps the original two-byte
request, confirms `b` and ends the window. Only then can `ab` go
to destination 4096. Missing assignment or refused confirmation on
the second piece prevents publication.

Topal lint passed for the collector. The missing-root case and
both comparisons with the test double passed both interpreters
and hosted x86-64 builds, artifact checks and results at `-O0`
and `-O2` under 512 MiB. Successful delivery from an actual mounted
file, device operation and user memory copy remain open.

## Keeping a delivery on its issuing assignment

[TK-DEC-853](design/root-block.md#tk-ext4-root-session-001) addresses
a case that comparing the provider replies alone cannot detect.
A different mounted collection could confirm the same description,
view, interval and bytes. Capture the original assignment with
[`delivery-source`](kernel/filesystems/ext4-vfs.t) at the first
request. Give `collect-delivery` the saved source, pending delivery
and staged offer. For another piece keep the returned source and
delivery. For [copy and return](kernel/arch/x86_64/startup/mounted-read.t)
pass the complete result along with a fresh observation each time.

The [synthetic provider](tools/device-tree/test_mounted_delivery.py)
would confirm the current collection. Keeping it fixed while
changing the issuing mount, assigned interval or capacity now
withholds the copy offer. A missing original selection cannot gain
authority later. The second piece also fails when the original
interval starts at ticket 2 and the current one starts at 1.
The [absent root](tools/device-tree/test_root_delivery.py) has
no original assignment or confirmation.

Both edited Topal modules passed lint. The binding, exchange and
missing-root comparisons passed both interpreters and hosted
x86-64 builds, artifact checks and results at `-O0` and `-O2`
under 512 MiB.

The serialized owner must keep the original source with the call.
These checks cannot establish whether the owner replaced the
entire operation or supplied an outdated volume observation.

## Checking the original provider window

[TK-DEC-854](design/immutable-file-description.md#tk-vfs-range-advance-001)
separates starting a cursor from checking its identity. The
[file owner](kernel/vfs/immutable-file.t) supplies the initial
request through `ranges-delivery-window`. After a confirmed prefix
the provider can still compare its saved window with
`ranges-for-window?`. It cannot obtain a second request.

The [delivery comparison](tools/device-tree/test_range_read.py)
keeps description 5 at offset zero for two bytes. After receiving
`a`, the suffix alone fails the identity check. After `b`, changing
only the description, generation, offset or length also fails.
A refused delivery rejects even the original window. The compiler
rejected direct equality on the optional tuple. The comparison now
handles absence explicitly before comparing the two windows.

Topal lint passed. All eight binding comparisons passed both
interpreters and hosted x86-64 builds, artifact checks and results at
`-O0` and `-O2` under 512 MiB. The provider inputs are synthetic.

## Starting a reader on the saved window

[TK-DEC-855](design/root-block.md#tk-ext4-root-session-001) binds
the issuing assignment and the initial VFS request in one
[`DeliverySource`](kernel/filesystems/ext4-vfs.t). Capture both
with `delivery-source` before using `delivery-start`. Pass its
result directly to [`root-file-read`](kernel/filesystems/ext4.t).
The filesystem still checks the open description, observed and
granted views and the interval against the file.

The [provider comparisons](tools/device-tree/test_mounted_delivery.py)
select two opens on one volume and a positional read one byte
later on the first open. Crossing their sources with the original
read blocks startup. After a prefix the original delivery cannot
start again. An unrelated open cannot confirm the suffix, offer
bytes or authorize return even on the current assignment.
The [missing-root case](tools/device-tree/test_root_delivery.py)
passes the checked start directly to the actual ext4 reader.

Both changed modules passed lint. Both provider comparisons and
the missing-root case passed the two interpreters and hosted
x86-64 builds, artifact checks and results at `-O0` and `-O2`
under 512 MiB. The successful provider is a test double here.

## Clipping a mounted positional read at EOF

The [positional comparison](tools/device-tree/test_root_positional.py)
uses the [ext4 reader](kernel/filesystems/ext4.t),
[file collector](kernel/filesystems/ext4-vfs.t), [VFS owner](kernel/vfs/immutable-file.t)
and [x86-64 adapter](kernel/arch/x86_64/startup/mounted-read.t)
together. The [prepared directory](tools/device-tree/test_ext4_root_prepare.py)
contains a five-byte file named `hello`. The test constructs metadata
and data as ordinary values. No storage device or guest is involved.

The lookup consumes tickets 17 through 20. The table installs
description 5 in slot 4 with serial 1. The caller requests eight
bytes at offset 4 with room for one byte. The original provider
window must select exactly that last byte. The file requests the
allocation bitmap with ticket 21 and the data block with ticket 22.
Ticket 23 stays with the mount.

The block begins with `TopalTAIL`. Only `Topal` belongs to the file.
The [checked delivery](#starting-a-reader-on-the-saved-window)
offers `l` at 8192. The test passes that offer back as a successful
copy receipt. The signed result must be 1. A subsequent sequential
request must still select all five bytes from offset zero.
This tests the positional contract without performing a user copy.

At `a7cb4c45932a` the comparison passed in both interpreters and in hosted x86-64
builds at `-O0` and `-O2` under a 512 MiB limit. Both compiled
artifacts passed the source, dependency and executable digest checks.

## Keeping the mounted reader across storage waits

[TK-DEC-856](design/root-block.md#tk-ext4-root-session-001)
adds an unconfirmed state to the [ext4 collection](kernel/filesystems/ext4.t).
It holds a complete reader until the VFS confirms a piece. The
reader can still be walking an index. Only the confirmed variant
can supply a reply or authorize further work from a retained map.

The [positional comparison](tools/device-tree/test_root_positional.py)
now sends a wait before the bitmap arrives. Ticket 21 still selects
the same 1024 bytes at 44032 and the collection has no reply.
The bitmap selects ticket 22 at 153600. Repeating the data report
before collection preserves the offer and supplies no confirmation.
After collection, a duplicate keeps the final reply for description
5, offset 4 and length 1. Submitting the duplicate on mount 8
discards that reply even when queried again on mount 7.

Topal lint passed. The first caller redeclared the shared wait
record. After removing that duplicate the directory and file
interpreters passed under 512 MiB. The bounded runner then reported
signal 15 before a confirmed `-O0` build. Its cause and both
compiled answers are unknown. Leave `PositionalDelivery.test_clipped`
paused. The earlier compiled comparison predates these changes.

This case uses a leaf extent. Retaining a pending external index
and resuming after a partial confirmation still need direct coverage.

## Scheduling a pending read and its storage request together

[TK-DEC-857](design/root-block.md#tk-ext4-root-session-001) joins
the [collector](kernel/filesystems/ext4-vfs.t) to the retained
storage state. Keep the whole result of each turn. The caller
supplies the current observation on each operation.

| Operation | Result |
| --- | --- |
| `delivery-request` | Select the outstanding request only for a pending delivery on its original assignment and file window. |
| `drive-delivery` | Wait for that request or collect one available piece. Preserve a final delivery on the current assignment. |
| `return-delivery` | Apply a storage report to the retained collection only when it has a request. Then drive the successor once. |

The [scheduler comparison](tools/device-tree/test_mounted_delivery.py)
uses a synthetic provider. An early report cannot consume the first
offer. Collecting `a` schedules ticket 7. A wait keeps that request
private to the operation. Neither a different open nor a missing
mount can select it. Restoring the mount after a refused turn cannot
release a copy. Ticket 6 cannot answer ticket 7.

The matching reply completes `ab`. A later stale report preserves
that answer. The x86-64 adapter returns 2 and the alias sees offset 2.
The test compares six provider declarations as text and stages only
the double alongside the real VFS, collector and target adapter.

Lint and the schedule, binding and exchange cases passed under
512 MiB. Each passed both interpreters and hosted x86-64 builds,
artifact checks and results at `-O0` and `-O2`. These checks leave
the actual ext4 continuation and device I/O unverified.

## Completing a scheduled read on the current volume

The [x86-64 adapter](kernel/arch/x86_64/startup/volume-read.t)
implements [TK-DEC-858](design/root-block.md#tk-x64-q35-root-001).
It takes the [scheduler result](#scheduling-a-pending-read-and-its-storage-request-together)
and current board observation. It derives the installation and
request together. Recheck a pending transport reader against that
pair, retaining its original admission for withdrawal. At completion
release the handoff only against a fresh pair. Give the scheduler
only the matching terminal report. Return its successor with the
consumed handoff so the owner can account for the port.

The [hosted comparison](tools/device-tree/test_volume_delivery.py)
uses the [board](kernel/arch/x86_64/board/q35-storage.t),
[block policy](kernel/drivers/block-read.t) and
[virtio reader](kernel/transport/virtio-block.t) with a
[file fixture](tools/tests/x86_64/volume/filesystems/ext4.t).
The first byte is immediately available.
The second requires ticket 7 at relative offset 2048. On a partition
starting at 1048576, the block selection covers 512 bytes at 1050624.

The earlier board double accepted a request with capacity 1 against
a grant of 4096. The real board requires equality. The
[Topal caller](tools/block/x86_64/q35-delivery.t) checks that the
old request fails and that a one-byte selection with capacity 4096
succeeds. The queue's writable space of 513 covers one sector and
its status. These three sizes serve different purposes.

The caller supplies fixed controller, queue and identity observations
and an invented partition result. The board reserves tickets 1
through 9. Identification takes ticket 1 and discovery of a four-slot
table accounts for three more. The board accepts 5 and 9 and refuses
4 and 10. A stale identity ticket yields no volume. Replacing only
the used-ring label leaves the layout equal but invalidates the
original assignment.

The waiting reader keeps its request and releases no port. A missing
volume retires the delivery. Only the original admission can cancel
the transport reader. On a separate branch, an explicit cancellation
returns a terminal handoff. The wrong mount cannot take its port.
The matching mount gets a refused delivery and a draining port.
Presenting the consumed handoff again releases nothing.

The adapter and scheduler passed lint. The handoff case passed
both interpreters, hosted x86-64 compilation, artifact checks and
execution at `-O0` and `-O2` under 512 MiB.
The three scheduler comparisons passed the same checks again
with the shared 512-byte block geometry.

There are no device events, queue submissions, guest copies or
mounts in the cancellation comparison. The following comparison
adds a successful handoff using synthetic observations.

## Publishing a scheduled read through the volume adapter

[TK-DEC-860](design/root-block.md#tk-x64-q35-root-001) connects
the [ordered session](step-4-root-block.md#keeping-the-admission-with-the-ordered-reader)
to the [x86-64 adapter](kernel/arch/x86_64/startup/volume-read.t).
Pass the updated session and scheduler state together through
`accept`. Keep both successors. Only `complete` may give the
scheduler a matching terminal report. Take the current board
observation again at `copy-offer` and `publish`.

The [delivery comparison](tools/device-tree/test_volume_delivery.py)
shares the board and file fixture with the cancellation case in
one [Topal program](tools/block/x86_64/q35-delivery.t). The first
file piece is `a`. The [ordered observations](tools/device-tree/test_read_session.py)
reach the last copy with ticket 7. Losing the volume at this point
retires the VFS request and keeps a draining transport port.
On the current volume, the reader selects `b` from the 512-byte
block. The scheduler completes `ab` and returns an idle port with
no payload left to submit.

The copy offer must be `ab` at 4096. A different mount or absent
volume at offer withholds the bytes. A receipt at 4097 cannot
publish a result. Loss after the offer also withholds the result,
leaving the alias at offset zero. With the current volume, returning
the offer as a simulated receipt gives 2 and the alias sees offset 2.
Descriptor 5, opened independently on the same file, remains at zero.
Changing only the queue installation after the offer also withholds
the result and leaves the alias at zero.

The first hosted build exposed a [packaged call scope error](step-4-root-block.md#binding-a-type-name-in-a-packaged-call).
After that correction, the unrolled comparison exceeded the 60-second
compiler deadline at `-O0`. Folding the same nine collection reports
in Topal kept the check within the original deadline. Both delivery
and cancellation passed in the directory and file interpreters and
on hosted x86-64 at `-O0` and `-O2`, including artifact checks. Both
standalone session comparisons passed those checks as well.

The [combined comparison](tools/device-tree/README.md#check-one-scheduled-volume-handoff)
keeps the original 32 observations and adds 24 checks. The interpreter
first rejected an unused checksum import. The compiler required direct
references to the board's dependencies. The Topal caller now checks
the controller, ticket remainder, discovery cost, transfer ceiling,
interrupt bits and the checksum of the offered bytes. The unoptimized
host compiler exceeded the original build deadline. With optimized
host tools all 56 observations passed in both interpreter modes and
hosted x86-64 at `-O0` and `-O2`. Both compiles verified the source,
17 module identities and digests, and the executable digest. The
60-second per-command deadline and 512 MiB test limit were unchanged.

This queue comparison leaves live Q35 admission, ext4 integration,
user memory and physical cleanup open. The comparison supplies
observations to ordinary Topal functions.

## Reading one regular file through the Q35 volume

The [Topal application](tools/block/x86_64/q35-file.t) uses the
production [board](kernel/arch/x86_64/board/q35-storage.t),
[ext4 provider](kernel/filesystems/ext4.t), [bridge](kernel/filesystems/ext4-vfs.t)
and [descriptor adapter](kernel/arch/x86_64/vfs/range-read.t).
It exercises [TK-EXT4-ROOT-SESSION-001](design/root-block.md#tk-ext4-root-session-001)
and [TK-DEC-861](design/source-architecture-review.md#tk-dec-861--a-fresh-view-for-each-read-boundary).
No module is a test double. Every observation of a device, process,
permission or user copy is synthetic.

Build the [expected result](tools/tests/x86_64/volume/q35-file.expected.txt)
from the layout and the three characters in `Q35`. Keep that expectation
independent of the application output. The partition begins at sector
2048. Its first allocation group has 57 usable 1 KiB blocks. The
group descriptor locates the two bitmaps in blocks 3 and 4 and the
inode table at block 8. Inode `n` begins at `8192 + 256 * (n - 1)`.
The primary uses UUID bytes from `Topal ext4 test!`. The fixed metadata
checksums use raw CRC-32C, seeded from that UUID for group metadata
and extended with inode number and generation for each inode. The
primary itself starts at 4294967295. No image or encoded archive
is an input.

| Tickets | Expected relative requests in bytes, given as offset and length | Evidence |
| --- | --- | --- |
| 36–39 | (1024, 1024), (2048, 32), (4096, 8), (8448, 256) | The prepared root retains tickets 40 through 48. |
| 40–43 | (3072, 1024), (25600, 1024), (4096, 8), (11264, 256) | The name `q35` resolves to inode 13. The open reserves through ticket 45, leaving 46 through 48 to the mount. |
| 44–45 | (3072, 1024), (26624, 1024) | The file reader checks the allocation bitmap and block 26. Each request covers two sectors. |

All ten replies go through the production [ordered transport](kernel/transport/virtio-block.t).
The fixed records only check the result. Keep the pending file read
with `root-retain-read`. The alternative `root-read-offer` requires
a piece already in hand and would discard the pending bitmap request.
Keep the separate [queue case](tools/block/x86_64/q35-delivery.t)
for its file double and independent failure cases.

An eight-byte read of fd 4 ends at three bytes, even though the block
also contains a trailing `!`. Both copy offers must contain just
`81, 51, 53` at 4096. CRC-32 of those bytes is 820460678.
After publication, `SEEK_CUR` on fd 4 and fd 5 reports 3. In a separate
outcome the volume disappears and the alias stays at zero. Closing fd 4
invalidates serial 1 and leaves serial 2 at offset 3. Only the close
of fd 5 reports the last reference. This tests logical release. DMA
and physical teardown require their own evidence.

### From disk identification through the last GPT page

Open one installed port on the supplied Q35 storage observation.
The queue starts with token 1 and both indices zero. Confirm the
[identity command](design/root-block.md#tk-virtio-port-001) with
a 20-byte field holding `topal-root`, ten zero bytes and a separate
status byte. A missing installation at handoff withholds the serial.

The [board](kernel/arch/x86_64/board/q35-storage.t) keeps the grant
and installation together. Its `discovery-access` checks the current
scan and the [driver's next request](kernel/drivers/gpt.t).
The [startup adapter](kernel/arch/x86_64/startup/root.t) repeats
the check before taking the report. An unavailable grant cancels the
attempt. A foreign reply cannot move a current cursor. Even a failed
table checksum leaves the owner responsible for the returned port.

| Ticket and token | Synthetic disk observation | Expected result |
| --- | --- | --- |
| 1 | Identity on the installed queue | Retain the checked disk and spend one ticket. |
| 2 | Protective record at sector 0 | Expect the primary header. |
| 3 | Header at sector 1, 128 slots of 128 bytes | Require all 32 pages. |
| 4 | First page at sector 2, slot 1 covers 2048 through 6143 | Withhold the partition. |
| 5–34 | Thirty empty pages | Check every ticket, offset, length and full reply. |
| 35 | Last page at sector 33, slot 128 covers 8192 through 9215 | Return slot 1 and the interval `[36, 49)` only after checking the whole array. |

The expected CRC-32 values are 2838839569 over the 16 KiB array
and 556258383 over the first 92 header bytes with its checksum
field cleared. Substituting an empty last page still completes
the transfer but fails validation. Losing the installation before
that page's buffer supply leaves the original port draining
token 35, sector 33. A restored observation cannot restart it.

The test uses fixed controller and device observations. It verifies
[discovery](design/root-block.md#tk-gpt-discovery-001) and port
continuity on invented sectors. Only the separate grant-change
control supplies a partition record directly.

### From root preparation through lookup

The [startup adapter](kernel/arch/x86_64/startup/root.t) obtains
the current board selection on each poll, receipt and handoff.
For [root preparation](design/root-block.md#tk-ext4-root-prepare-001)
the filesystem checks the original grant with `selected-root-request`.
The board independently checks the byte range. For [lookup](design/root-block.md#tk-x64-q35-root-001)
the filesystem also requires the mount identity. Each client pairs
its access and receipt functions in one Topal record. One queue
driver exercises GPT, preparation, lookup and file delivery.

Continue with the port returned after the last GPT page and the
assignment selected by the board. In each row compare the
checked handoff with the expected ticket, range and bytes. Use the
port from the consumed handoff for the next row. Require an idle
port and no second terminal reply after consumption.

| Ticket | Read | Sector | Token ordinal | Bytes in sectors, end excluded |
| --- | --- | --- | --- | --- |
| 36 | Primary | 2050, 2051 | 36, 37 | 0–1024 |
| 37 | Group descriptor | 2052 | 38 | 0–32 |
| 38 | Inode bitmap | 2056 | 39 | 0–8 |
| 39 | Root inode | 2064 | 40 | 256–512 |
| 40 | Block bitmap | 2054, 2055 | 41, 42 | 0–1024 |
| 41 | Directory | 2098, 2099 | 43, 44 | 0–1024 |
| 42 | Inode bitmap | 2056 | 45 | 0–8 |
| 43 | File inode | 2070 | 46 | 0–256 |

Fill unused bytes around short fields with 171. Check both visits
to the inode bitmap under their own tokens. In separate outcomes
verify that each owner rejects the wrong evidence.

* Replay the primary reply against ticket 37. The descriptor request
  stays pending and the old reply releases no port.
* Withdraw the board before receiving the second primary buffer.
  Preparation is cancelled. Only the original transport retains
  the drain key for token 37 and sector 2051. Restoring the old
  observation cannot produce another buffer request.
* Replace the upper ticket bound 49 with 48. The range of ticket
  36 still fits, yet preparation on the original grant must stop.
* Change the mount from 3 to 4 at lookup completion. The previous
  mount cannot recover the request or the port.
* Clear the second primary sector. A complete transport reply
  returns its idle port, while ext4 rejects the damaged checksum.

### Passing both blocks through one ordered port

[TK-DEC-859](design/root-block.md#tk-virtio-reader-001) and
[TK-DEC-860](design/root-block.md#tk-x64-q35-root-001) apply to
both file requests. Continue on the port returned after ticket 43.
Only the consumed bitmap handoff can supply the port for ticket 45.

| Ticket | Block | Sector | Token ordinal | Buffer labels |
| --- | --- | --- | --- | --- |
| 44 | Allocation bitmap | 2054 | 47 | 126, 127 |
| 44 | Allocation bitmap | 2055 | 48 | 128, 129 |
| 45 | File data | 2100 | 49 | 130, 131 |
| 45 | File data | 2101 | 50 | 132, 133 |

Each sector starts with fresh header and reply labels. Follow buffer supply
with 24 ordered publication receipts, the notice flags, a joint signal,
a configuration check and ten collection receipts. The used
index advances once per sector. Head zero writes 512 bytes and
one status byte into a 513-byte reply. Recheck access on each
poll and receipt. Preserve both the session returned by the poll
and the delivery returned at acceptance.

After each first sector the reader must still be waiting. It has
no report bytes and no copy offer, even when the whole file fits
in the first sector. Compare each completed report to a separate
two-sector block calculation using fixed addresses. Only the
ordered handoff may advance the file owner. After consumption the
port must be idle and the reply cannot authorize another release.

In separate outcomes withdraw the volume between polling for the
second sector and receiving its buffer supply. Restoring the old
observation must expose neither a request nor a copy. The draining
port keeps token 48 with sector 2055 or token 50 with sector 2101.
The read cannot restart. Actual reset and release of the physical
resources remain open.

### From PCI observations to an installed port

The [file application](tools/block/x86_64/q35-file.t) starts with
23 invented PCI configuration words for function `0000:00:03.0`.
Walk the linked capabilities and bind BAR 4 with length 16384.
Queue zero's notification index 1023 and multiplier 4 select
displacement 4092 within the region at 12288. The standalone
queue projection checks that arithmetic. The installation comes
from the following [board operations](kernel/arch/x86_64/board/q35-storage.t).

| Observations | Required outcome |
| --- | --- |
| Feature reports 1–15 | Reduce offered words 4164 and 5 to 68 and 1. Check the pending write of 11 at common offset 20 before accepting the separate readback. |
| Survey reports 16–29 | Check the selected field for the capacity read. Keep generation 42 across the queue and device words. A change to 43 at report 28 requests a fresh survey and offers neither a field nor a buffer. An extra report invalidates that attempt. |
| Three publications | Check the size and alignment of each part. Bind labels 31, 32 and 33 to the table and both rings. Compare the logical references at offsets 32, 40 and 48. |
| Activation reports 31–48 | Check both ends of the sequence against the binding, including the limits 4096 and 513 and domain 9. The last status read must confirm 15 with the same labels. |

Withhold the last activation receipt or change just label 33 to
34. Neither case supplies storage. Use the mismatched result as
the absent installation for separate withdrawal cases. The good
result alone feeds the reservation for identity, GPT and ext4.

On the successful route the same installation checks all 50
submissions. The identity request and last data sector require a
queue-zero notification. Supply the token, domain, PCI source,
field and written value independently. The intervening 48 read a
suppression flag of one and skip the write.

Each wait receives status 3 at operation zero from the interrupt
field. Carry the queue indication into operation one. At receipt,
use the client's current storage to check the source, operation,
labels and thirteen configuration fields. Supply the sample
separately from the request, including generation 42 at both ends.
Only after that check may collection begin. The [single queue
comparison](#checking-one-installed-queue) also covers the other
three status bytes and mismatched observations.

In another outcome, report the used ring at offset 40. Keep the two
confirmed parts separate from the prepared third part. A later
correct receipt must leave these obligations intact and must never
authorize activation. A real provider must retain ownership even
when an activation fails. These observations cannot establish that
a physical buffer was allocated, published or reclaimed.

### Who retires a cancelled read?

For each row, lose the installation during supply in one outcome
and on the first publication receipt in another. Each starts from
the same pending sector in a separate run of the transition.

| Client | Token | Ticket | Sector | Header and reply |
| --- | ---: | ---: | ---: | --- |
| Last GPT page | 35 | 35 | 33 | 102, 103 |
| Primary | 37 | 36 | 2051 | 106, 107 |
| Directory | 44 | 41 | 2099 | 120, 121 |
| Bitmap for file | 48 | 44 | 2055 | 128, 129 |
| File data | 50 | 45 | 2101 | 132, 133 |

* Before acceptance the proposed pair stays with the supplier.
  Expect no ordered cleanup. The matching token and confirmations
  of handling, quiescence and reclamation together close the port.
  Withhold reclamation or substitute an earlier token and it stays busy.
* After acceptance the [port](kernel/transport/virtio-block.t)
  retains the pair and controls `(9, 31, 32, 33)`. For every row
  check the exact first cleanup action and the final stopped port.
  A blanket confirmation cannot discharge a tracked submission.
* For token 50 also compare every intermediate action. Mask signals.
  The [board](kernel/arch/x86_64/board/q35-storage.t) selects the
  common status byte at offset 20 through gateway 132. Acknowledge a
  zero write, then report 1 and 0 on distinct reads. Drain access,
  settle the request and retire used ring, available ring, table,
  reply and header in that order. The stopped port has no drain key.
* Only the retained installation and its original layout are
  available for reset. Withhold either and the write stays pending.
  Replaying the mask confirmation has the same effect. Two busy
  reads exhaust the allowance. Even a new retirement request and
  aggregate confirmation leave the failed second read and key intact.

These are [protocol checks](design/root-block.md#tk-virtio-port-001)
with invented receipts. Keeping exclusive access after loss of
ordinary admission, reclaiming rejected supplies and releasing every
allocation exactly once still require provider evidence.

### Checking one installed queue

The [running queue comparison](tools/block/x86_64/q35-running.t)
takes one invented installation, a region starting at 1048576 and a
one-byte request at offset 2048. Ticket 7 therefore needs sector
2052. The active read reaches the proposal to return the used ring.
Separate outcomes exercise retirement. There is no device or file I/O.

For [TK-DEC-859](design/root-block.md#tk-virtio-reader-001), check
all four proposal slots at each phase. Start with a buffer request
for header 16 and reply 513. After receiving labels 34 and 35 the
first publication checks ownership. After 24 acknowledgements the
reader needs the two-byte suppression field. A value of one skips
the write. Zero requires the matching queue-zero write through
gateway 132 in BAR 4 at displacement 4092 within the last region.
Both routes reach the same numbered wait. Changing the used-ring
label before the receipt must withhold confirmation.

For [TK-DEC-782/783](design/root-block.md#tk-virtio-port-001),
compare four separate outcomes of the first status observation.

| Byte | Next action | After a matching configuration receipt |
| ---: | --- | --- |
| 0 | New wait numbered 1 | No configuration request |
| 1 | Return used ring 33 at operation 1 | No configuration request |
| 2 | Check configuration with no saved queue indication | Wait at operation 2 |
| 3 | Check configuration with the queue indication saved | Return used ring 33 at operation 2 |

The clear-on-read field is the first byte of the region at 4096.
A reply for wait zero cannot confirm wait one. Compare the thirteen
[configuration fields](step-4-root-block.md#checking-an-enabled-queue)
in order. Common status and device block size both have displacement
20 and differ in region and width. A bad field anywhere invalidates
the entire plan. Cover missing regions, a changed source, generation,
gateway, width or offset, a replaced queue, a missing or extra report,
a changed queue indication and a stale notification token.

An inconsistent receipt leaves a broken port with its original
drain key. Changing only the read allowance withdraws an active
session. Check that the successor stays inactive after restoring
the original access. Also compare admission for an ordinary request,
an empty range at the end, one byte beyond and the final valid byte.

#### Releasing the five buffers

For [TK-DEC-862](design/source-architecture-review.md#tk-dec-862--account-for-each-allocation-during-retirement)
withdraw the read before publication and again at the joint indication
in separate outcomes. Also take the broken port from a mismatched
configuration. Each case uses the original assignment for the reset
write and one zero read. Both observations name controller 7, lifetime
3, generation 42, submission 1, command `(7, 3, 7, 2052, 1)`, domain
9 and all five labels. The last read has index 1. One read remains.
Only after draining access and settling the request can release start.

| Group | Checks | Expected observations |
| --- | ---: | --- |
| Device ownership | 11 | Check ownership of used ring 33, return it to the CPU, remove references and free it. Repeat for available ring 32, table 31, reply 35 and header 34. Only then expect a stopped port with no drain key or release work. |
| Mixed ownership | 5 | Before publication the provider reports device ownership for the used ring and exclusive CPU ownership for the other four. A broken port retains its failure cause between roles. |
| Admission | 15 | Withhold release before settlement. Neither a whole-action acknowledgement, second close, changed cause, stale role, stale step nor absent receipt advances individual work. |
| Failed actions | 12 | Refuse premature actions at each stage. A failure removing references to reply 35 retains that action and the drain key after another close. No work is offered for retry. |
| Other labels | 6 | Hold the queue and token fixed. Replace header and reply with 97 and 52. Ignore a replay naming 34 and 35 even for the same used ring. Check both new labels and stale or premature settlement. |
| Whole actions | 6 | With the earlier provider continue in the same role order after the first used-ring proposal. Stop on the header receipt. |

Use `port-release` for current work and `port-release-failure` for
the precise failed stage. The [older failure view](step-4-root-block.md#retiring-an-ordered-submission)
still reports the failed role. Neither view proves physical release.

#### Reserving the five buffers

For [TK-DEC-863](design/source-architecture-review.md#tk-dec-863--reserve-storage-before-exposing-a-buffer)
the [pool](kernel/drivers/dma-pool.t) receives five invented slots
from provider `(7, 3, 9)` with labels 31 through 37. The installation
and first command take their labels from these reservations.

| Role | Slot | Capacity | Requested bytes | Start alignment | Label |
| --- | ---: | ---: | ---: | ---: | ---: |
| Table | 81 | 4096 | 4096 | 16 | 31 |
| Available ring | 37 | 518 | 518 | 2 | 32 |
| Used ring | 91 | 2054 | 2054 | 4 | 33 |
| Header | 63 | 16 | 16 | 8 | 34 |
| Reply | 15 | 4096 | 513 | 1 | 35 |

The 52 reservation checks cover the two plans and assignments (7),
shortages and rollback (8), invalid inputs and other owners (12),
retirement (12), rejected confirmations (9) and reuse (4).
Separate shortages stop before each role. With room for only one
more label, the pair fails and a header alone still gets 34.
After settlement, `release-return` supplies one key per confirmed
free in the original order. Check that five claims fall to zero.
Reusing slot 81 takes label 36. Replaying the confirmation for 31
leaves 36 live. Label 37 exhausts the range despite free slots.

The program supplies observations. It cannot prove slot separation,
hardware access, a provider's exclusive use of the current pool or
physical rollback after an attempted device operation.

#### Creating and rolling back CPU-owned buffers

For [TK-DEC-864](design/source-architecture-review.md#tk-dec-864--confirm-creation-before-using-the-reservation)
the [transport](kernel/transport/virtio-storage.t) checks each provider
observation before exposing the labels to the queue and command
owners. Keep the original plan, pool successor, batch and outstanding
action together. The provider reports a successful creation only after
confirming exclusive CPU access, disjoint storage, zero initialization,
managed visibility, capacity and alignment. The comparison supplies
those observations without allocating device storage.

| Group | Checks | Expected observations |
| --- | ---: | --- |
| Creation | 15 | The device reads the table, available ring and header. It writes the used ring and reply. Only complete batches supply labels. Creation never returns a slot. |
| Admission | 14 | Withhold work for an absent grant, wrong batch, changed owner, repeated or zero label or slot, short reply or changed alignment. |
| Queue rollback | 21 | On failure at the table, cancel 31, 32 and 33. At the available ring cancel 32 and 33, then release 31. At the used ring cancel 33, then release 32 and 31. |
| Command rollback and reuse | 16 | Cancel both unused slots or cancel 35 and release 34. Preserve the three queue buffers. A fresh command gets 36 and 37. The independent queue rollback leaves no live slots. |
| Incomplete creation | 6 | Remove one guarantee at a time for the available ring. Retain the exact failed action. |
| Stale and uncertain replies | 22 | Withhold return keys for unconfirmed operations. Replay a creation and cancellation with identical slot and shape after reuse. Stop on mismatched outcomes for the current action. Keep completed and stopped states closed. |

This rollback ends at the original batch handoff. After possible device
exposure, require the [separate shutdown checks](#releasing-the-five-buffers).

### Checking the current reservation

[TK-DEC-869](design/source-architecture-review.md#tk-dec-869--bind-each-request-to-its-live-reservation)
checks each action against the latest pool. For example, an old
assignment can still name slots 63 and 15 after their labels change
from 34 and 35 to 36 and 37. The old assignment must yield no action
and no labels. The queue's three labels remain valid. A matching
response to an outstanding operation after the backing has changed
keeps that operation unresolved.

| Group | Checks | Expected observations |
| --- | ---: | --- |
| Placement | 8 | Match all five slots, another reply capacity and alignment, a release and a fresh command. The reply is always 513 usable bytes. |
| Withheld proposals | 14 | Return `(Idle, None)` for missing, mismatched, foreign or returned claims, including a different claim in a batch being created. |
| Lost backing | 12 | Preserve five exact failed actions with no release keys. Restoring an old snapshot cannot resume the stopped batch or deliver labels. |
| Label handoff | 7 | Withhold incomplete or replaced batches. Preserve unaffected labels and issue the new command labels only after both confirmations. |

These are synthetic observations. The [object comparison](plan/x86_64/read-ownership.md#where-can-the-five-slots-fit)
checks the same request dimensions against the private data section.
An actual provider must still control the storage and the current pool.

### Which actions can declare storage?

[TK-DEC-870](design/source-architecture-review.md#tk-dec-870--keep-split-read-directions-through-storage-planning)
projects only a pending creation into a storage request. Check that
an idle queue, cancellation of an unused table and release of a
CPU-owned ring each yield `None`. The [sizing comparison](tools/block/x86_64/q35-backing.t)
checks the five successful declarations and their directions separately.

The [expected text](tools/tests/x86_64/volume/q35-running.expected.txt)
counts 321 observations. The first 76 include ten four-slot proposals.
The next 55 cover release, 52 cover reservation, 94 cover creation
and rollback, 41 cover the current reservation and three exclude
non-creation actions. Topal lint and both interpreter modes passed using eleven
production modules. Use a fresh directory, a reviewed release
interpreter and only these inputs.

```sh
rtk proxy mkdir -p linux-kernel/.cache &&
work=$(rtk proxy mktemp -d linux-kernel/.cache/file-XXXXXXXX) &&
review=$work/library &&
rtk proxy mkdir "$review" "$work/caller" &&
kernel=linux-kernel/kernel &&
arch=$kernel/arch/x86_64 &&
rtk proxy mkdir "$review/board" "$review/checksums" "$review/drivers" "$review/transport" &&
rtk proxy cp $arch/board/q35-root.t $arch/board/q35-storage.t "$review/board/" &&
rtk proxy cp $kernel/checksums/crc32.t "$review/checksums/" &&
rtk proxy cp $kernel/drivers/block-read.t $kernel/drivers/block-tickets.t $kernel/drivers/gpt.t $kernel/drivers/dma-pool.t "$review/drivers/" &&
rtk proxy cp $kernel/transport/virtio-block.t $kernel/transport/virtio-config.t $kernel/transport/virtio-pci.t $kernel/transport/virtio-storage.t "$review/transport/" &&
rtk proxy cp linux-kernel/tools/block/x86_64/q35-running.t "$work/caller/application.t" &&
rtk scripts/run_bounded.py --memory-limit 512M -- timeout 60s target/release/topal \
  --library-root "$review" "$work/caller" > "$work/directory.txt" &&
rtk proxy cmp linux-kernel/tools/tests/x86_64/volume/q35-running.expected.txt "$work/directory.txt" &&
rtk proxy printf 'Directory comparison passed\n' &&
rtk scripts/run_bounded.py --memory-limit 512M -- timeout 60s target/release/topal \
  --library-root "$review" linux-kernel/tools/block/x86_64/q35-running.t > "$work/actual.txt" &&
rtk proxy cmp linux-kernel/tools/tests/x86_64/volume/q35-running.expected.txt "$work/actual.txt"
```

### Reproduce the file comparison

Review the 22 production modules below. Build the release interpreter
from the same revision and stop on failure. Use an empty library root
and only the named caller. The two comparisons stop on the first
failed prerequisite or different output. Run from the repository root.

```sh
rtk scripts/run_bounded.py --memory-limit 1455M -- env RUST_MIN_STACK=16777216 \
  CARGO_PROFILE_RELEASE_CODEGEN_UNITS=256 cargo build --offline --locked --release -j1 -p topal-interpreter --bin topal
```

```sh
rtk proxy mkdir -p linux-kernel/.cache &&
work=$(rtk proxy mktemp -d linux-kernel/.cache/file-XXXXXXXX) &&
review=$work/library &&
rtk proxy mkdir "$review" "$work/caller" &&
kernel=linux-kernel/kernel &&
arch=$kernel/arch/x86_64 &&
rtk proxy mkdir "$review/board" "$review/checksums" "$review/drivers" "$review/filesystems" \
  "$review/startup" "$review/transport" "$review/vfs" &&
rtk proxy cp $arch/board/q35-root.t $arch/board/q35-storage.t "$review/board/" &&
rtk proxy cp $kernel/checksums/crc32.t $kernel/checksums/crc32c.t "$review/checksums/" &&
rtk proxy cp $kernel/drivers/block-read.t $kernel/drivers/block-tickets.t $kernel/drivers/gpt.t "$review/drivers/" &&
rtk proxy cp $kernel/filesystems/ext4.t $kernel/filesystems/ext4-directory.t $kernel/filesystems/ext4-extents.t $kernel/filesystems/ext4-tree.t $kernel/filesystems/ext4-vfs.t "$review/filesystems/" &&
rtk proxy cp $arch/startup/root.t $arch/startup/mounted-read.t $arch/startup/volume-read.t "$review/startup/" &&
rtk proxy cp $kernel/transport/virtio-block.t $kernel/transport/virtio-config.t $kernel/transport/virtio-pci.t "$review/transport/" &&
rtk proxy cp $arch/vfs/descriptor-arguments.t $arch/vfs/range-read.t "$review/vfs/" &&
rtk proxy cp $kernel/vfs/descriptors.t $kernel/vfs/immutable-file.t "$review/vfs/" &&
rtk proxy cp linux-kernel/tools/block/x86_64/q35-file.t "$work/caller/application.t" &&
rtk scripts/run_bounded.py --memory-limit 512M -- timeout 60s target/release/topal \
  --library-root "$review" "$work/caller" > "$work/directory.txt" &&
rtk proxy cmp linux-kernel/tools/tests/x86_64/volume/q35-file.expected.txt "$work/directory.txt" &&
rtk proxy printf 'Directory comparison passed\n' &&
rtk scripts/run_bounded.py --memory-limit 512M -- timeout 60s target/release/topal \
  --library-root "$review" linux-kernel/tools/block/x86_64/q35-file.t > "$work/actual.txt" &&
rtk proxy cmp linux-kernel/tools/tests/x86_64/volume/q35-file.expected.txt "$work/actual.txt"
```

Topal lint passed. Both interpreter modes matched all 227 observations
with the [updated transport](#releasing-the-five-buffers). This file
application still confirms each release as a whole action.
The first 72 cover structure, owner transitions, both file requests
and withdrawals. The next 54 check 11 metadata buffer requests,
eight triples of reply, port and consumption, and 19 refusal or
cancellation observations. Another 23 cover identification, all
34 table reads and the separate damaged and cancelled outcomes.
The next 56 check 16 aggregate outcomes, nine client observations,
five pairs of cleanup action and final phase, 11 ordered observations
and ten checks on selection, withdrawal and failed work.
The last 22 cover negotiation, survey, publication and activation.

Before the board checked the running samples, both interpreter
modes passed on this host. With the new checks the first file run
reached the 60-second timeout. Selecting the current proposal
alone brought a successful file comparison to 59.25 seconds.
With the pending-window check the [release interpreter](../src/topal-language/src/source/session_evaluate_block.rs)
matched the same expected text in 57.97 seconds. These earlier
timings apply only to the supplied observations on this host.

A separate extension with 44 additional observations passed lint.
The bounded runner then reported signal 15 for its direct child.
The cause and comparison result are unknown. That extension was
set aside. Leave it paused. The retained file program is the
227-observation version above.

The interpreter rejected a function returning `List QueueObservation`.
Keep the event list local to `transfer-events` and fold the receipt
function over it. Only the updated owner crosses that boundary.
The interpreter also rejected a record result with generic port
fields. The cleanup comparison returns a tuple of port states.

The earlier hosted build rejected an optional payload containing an
inferred length. The expected records declare their lengths explicitly.
At the next hosted `-O0` build the 512 MiB wrapper reported that its
direct child ended on signal 9. The cause and build outcome are
unknown. Leave that build paused. Neither compiled result nor a live
read is verified. The checks above only use the interpreter.

## Reading a regular root member through a descriptor

[TK-DEC-488](design/immutable-file-description.md#tk-vfs-range-descriptor-001)
uses the [descriptor table](kernel/vfs/descriptors.t) to allocate a
slot after the four inherited descriptions. The [range owner](kernel/vfs/immutable-file.t)
returns the reference only after it accepts the grant. In the
[slot comparisons](tools/device-tree/test_range_descriptor.py),
slot 4 holds description 5 with serial 1. Duplicating it into slot 5
gives serial 2. Both references observe inode 13, five bytes, mode
`0644` and two links. Closing slot 4 leaves serial 2 live. A new
open can reuse slot 4 with description 6. Neither owner accepts
the other description's reference. An absent grant leaves slot 4
unassigned in the initial table.

TK-DEC-489 keeps the request from [the read adapter](#reading-through-a-descriptor)
through all pieces and the copy receipt. With a seven-byte request
for this file, the sequential result is five bytes. A positional
request at 2 gets three. The adapter rejects swapped reports even
when the requested count is the same. No capacity is needed for
EOF. A known short capacity and missing evidence for a positive
read have different results.

[TK-DEC-490](design/immutable-file-description.md#tk-x64-range-read-001)
returns the checked report with the signed number. A positional
three-byte read at 2 leaves the next sequential request at zero.
An accepted two-byte read moves the alias to 2. A three-byte read
through that alias then reaches EOF. An absent decision, stale
request, changed content of the same length or incorrect number
cannot publish the new position. A missing provider piece or a
short copy receipt cannot stand in for EOF or a confirmed error.

TK-DEC-491 supplies the x86-64 read limits with the table's proposal.
The [combined comparison](tools/device-tree/README.md#check-a-root-member-through-a-descriptor)
uses the [regular root member](step-4-root-block.md#delivering-a-regular-file-read).
It takes the view from the checked inode, the grant and receipt from
the test and the assigned identity from the table. The first two bytes
of a five-byte file gave `ab`, a result of 2 and the next
request at offset 2.

### Confirming a new file description

[TK-DEC-547](design/source-boot-open.md#tk-vfs-open-install-001) ties a
provisional file to a completed open. The [table owner](kernel/vfs/descriptors.t)
returns the first live reference through `slots-open-reference` only
when the descriptor and the full table agree with the proposal. The
[file owner](kernel/vfs/immutable-file.t) uses `range-installed` to
retain a candidate with that same acquisition. A failed open leaves
no new file to read. The caller still owns the original table and
files until it publishes both results together.

The [hosted comparisons](tools/device-tree/test_range_descriptor.py)
confirmed description 5, serial 1 in slot 4. Changing just the
close-on-exec flag or description status preserved that pair but
invalidated the confirmation. An error, a withheld return, a capacity
check and a successful duplicate also gave no first reference.
The installed owner accepted the original pair. It rejected a
missing reference, a different description and the alias's serial.
Duplicate and close continue to use their existing transitions.

### Starting a read on the right open description

[TK-DEC-545](design/immutable-file-description.md#tk-vfs-range-provider-001)
adds `range-provider-request` to the [range owner](kernel/vfs/immutable-file.t).
The owner checks the live reference while preparing a read. Only
the initial nonempty window can select a provider. The description
identity accompanies the view, offset and bounded length.

The [slot reuse comparison](tools/device-tree/test_range_descriptor.py)
opens the same five-byte file twice. The original slot and its alias
share one description. Closing slot 4 leaves the alias usable. A new
open reuses slot 4 with the same view and a different description.

| Read | Reference | Provider | Offset | Length |
| --- | --- | ---: | ---: | ---: |
| Original slot 4 before close | (5, 1) | 5 | 0 | 5 |
| Positional read through slot 5 after close | (5, 2) | 5 | 2 | 3 |
| Reopened slot 4 | (6, 1) | 6 | 0 | 5 |

Neither the closed reference nor the alias used on the new owner
produced a provider request. After collecting `ab`, the next window
still requested three bytes at offset 2. Only the original loader
can continue. The provider start was absent for the partial, complete
and failed assemblies, a short destination, zero count and EOF.
The [two new cases](tools/device-tree/README.md#check-a-root-member-through-a-descriptor)
and the collection control passed in directory and file interpreter
modes and on hosted x86-64 at `-O0` and `-O2` under 512 MiB.

### Confirming a piece for the storage provider

[TK-DEC-543](design/immutable-file-description.md#tk-vfs-range-descriptor-001)
lets the [file owner](kernel/vfs/immutable-file.t) report each accepted
piece and its next request together. Both come from one call to
`range-call-collect`. Keep the returned call for the next piece or
copy decision. The [provider](step-4-root-block.md#scheduling-a-file-window)
receives the report only.

The [descriptor comparison](tools/device-tree/test_range_descriptor.py)
accepts `ab` at zero and requests three bytes at offset 2. At this
point there is no application transfer. Accepting `cde` reports that
piece with no further request. The complete offer is `abcde`.
Without a copy receipt the target still withholds the byte count.

An absent piece, stale view, wrong offset, empty or overlong piece,
non-byte value or extra delivery gives neither a storage receipt nor
a subsequent request. Supplying the expected suffix after failure
cannot revive the call. Both new comparisons and the earlier incomplete
and publication controls passed the directory and file interpreters
and hosted x86-64 at `-O0` and `-O2`.

### Waiting for the storage provider

[TK-DEC-548](design/immutable-file-description.md#tk-vfs-range-advance-001)
keeps the result of `range-provider-collect` in a proposal. The
[VFS](kernel/vfs/immutable-file.t) exposes three fields through
`range-provider-report`. They describe the original window, the piece
just accepted and any remaining window. Only `range-provider-advance`
checks the reply and returns the next call for a provider read.

The [comparisons](tools/device-tree/test_range_descriptor.py) ask for
seven bytes from a five-byte file. After `ab` the original window
remains (5, 0, 5) and the next request asks for three bytes at offset
two. A separate positional read has the same final piece `cde` but
starts at (5, 2, 3). Crossing the two replies withheld delivery,
even with the exact five-byte copy receipt. The next sequential
read still started at zero. Matching replies allowed all five bytes
to be delivered and the following read returned zero.

Changing the description, length, view, offset, bytes or continuation
also withheld the offer. A failed prefix could not accept later input.
These cases supply the provider's answer as data.

The first caller reused an existing local name. After correcting that
binding, both interpreters accepted the single optional report but
the compiler rejected its classifier. Renaming a private helper
did not resolve it. The [compiler's product rules](../src/topal-language/src/compiler_model/function_body_context_member_span.rs)
exclude a plain nested three-integer tuple from this boxed layout.
The three fields now travel together as separate optional values with
explicit comparisons. The two new cases and three existing provider
and collection controls passed both interpreter modes and hosted
x86-64 at `-O0` and `-O2` under 512 MiB.

### Verification of descriptor reads from a root member

The initial combined case confirmed both interpreter results and
ended with code 241. No label confirmed the first compiler build.
The [stage labels](../.agents/skills/topal-debug/references/toolchain.md#unexpected-hosted-exit)
cannot establish the cause. The fixture generated separate literals
for long runs of zeros in the two inodes and other records. The
[revised fixture](tools/device-tree/test_ext4_vfs.py) selects runs of
eight or more zeros from the existing 1024-byte padding. Each record
keeps its original length, contents, checksums and offsets. The
requests, returned bytes, limit and timeout are unchanged.

All eleven descriptor cases, the combined read and the three earlier
ext4 delivery, sparse and stale cases passed the directory and file
interpreter comparisons and hosted x86-64 at `-O0` and `-O2`.
The [dense owner tests](tools/device-tree/test_descriptors.py) for
file owners and refusal passed, along with three [descriptor tests](tools/device-tree/test_descriptor_read.py)
for aliases, binding and receipts and two [snapshot tests](tools/device-tree/test_snapshot_read.py)
for pieces and publication. The dense cases use the directory
interpreter. The snapshot cases use both entry points. All use both
compiler profiles under the same 512 MiB limit with zero swap.

High-risk self-review covered slot reuse, mismatched owner reports,
the association of each read with a single target decision and
preservation of the shared position. The fixture represents credentials
and storage stability by a supplied grant and fixed input. Actual
permission checks, writable destinations, live copies, erasure and
publication in a running kernel remain open.

## Seeking in a file supplied on demand

[TK-DEC-551](design/immutable-file-description.md#tk-vfs-range-seek-001)
uses the size stored at open, even when the file has several links
or no bytes have been fetched. The [range owner](kernel/vfs/immutable-file.t)
checks the selected live reference and reuses the dense owner's
arithmetic and result conversion. The [x86-64 adapter](kernel/arch/x86_64/vfs/descriptor-arguments.t)
handles the signed offset, selector and error numbers. The owner
requires a separate [data map](#searching-for-data-and-holes) for
an extent search.

The [three comparisons](tools/device-tree/README.md#check-seeks-on-a-root-member)
start with description 5 in slots 4 and 5. The file has five bytes.

| Case | Expected observations |
| --- | --- |
| Aliases | Seek to two bytes before EOF through 5. Read and confirm `de` through 4. A relative move by −4 through 5 must now return 1. Cancel a read, seek to 2 through 4 and observe a three-byte window. |
| Bounds | Set the maximum signed position. Moves by +1 and by the minimum signed offset fail and leave that position intact. Reading there returns `EINVAL`. Seeking two bytes beyond EOF returns 7. A read returns zero and a move by −7 reaches zero. |
| Reference | Close slot 4 and set position 2 through 5. The old serial, a different description, conflicting origins and both extent choices supply no result. A bad selector returns `EINVAL`. The surviving alias still reports 2. |

All three cases passed the directory and file interpreters and the
hosted x86-64 builds, artifact checks and results at `-O0` and `-O2`.
All six [existing seek cases](tools/device-tree/test_descriptor_seek.py)
passed the directory interpreter and both compiler profiles. Both
groups used the 512 MiB limit, no swap and 60 seconds per invocation.
The inputs are numbers and byte lists. These comparisons assume a
serialized owner. They establish no live syscall, storage access or
atomic publication in a running kernel.

## Searching for data and holes

[TK-DEC-553](design/immutable-file-description.md#tk-vfs-range-extent-001)
lets the [range owner](kernel/vfs/immutable-file.t) search the
[logical intervals](step-4-root-block.md#deriving-logical-data-ranges)
from one open file. It validates every interval while carrying one
candidate position. The data candidate starts at EOF and can only
decrease. The hole candidate starts at the supplied offset and
advances through every interval covering it. The scan depends on the
number of runs, even when a hole spans many blocks.

The [descriptor cases](tools/device-tree/README.md#check-searches-for-data-and-holes)
use the five-byte view with intervals [1, 2), [2, 3) and [4, 5).
Slot 4 finds data at 1 from zero. Slot 5 searches from 1 and finds
the first hole at 3. A read through 4 now asks for two bytes at 3.
After cancellation the next data is at 4 and its following hole at 5.
Both aliases see the final position.

The [x86-64 adapter](kernel/arch/x86_64/vfs/descriptor-arguments.t)
returns the checked report with its decision. There are three cases.

| Reference | Position | Observation |
| --- | --- | --- |
| Absent | Absent | No answer from this owner |
| Live | Absent | Confirmed miss, `ENXIO` and unchanged position |
| Live | Present | Exact position to publish for this request |

The VFS compares the returned pair, offset, selector, size, position
and value before committing. A decision from another alias or start
is rejected even if the resulting position would be the same. The
adapter owns error numbers. The VFS requires a negative value on
a miss. A bad map, a missing cache observation and a stale pair
cannot establish a miss.

Five sparse comparisons and three arithmetic controls passed both
interpreter modes. Six dense and stream controls passed the directory
interpreter. All fourteen passed hosted x86-64 builds, artifact checks
and results at `-O0` and `-O2` under 512 MiB with no swap and a
60-second limit per invocation. The comparisons use named fields.
The first hosted compiler attempt rejected a nested optional result.
A later one rejected an anonymous test function that captured the
name of a field. Direct projections in the caller preserve the
individual observations. No core language or compiler change was made.

### File size boundaries for sparse seeks

The [boundary callers](tools/device-tree/README.md#check-searches-for-data-and-holes)
vary the size in the view supplied at open. An empty file has no
searchable position, including zero. After a successful absolute move
to 3, data and hole searches from zero must both return `ENXIO`.
The shared position must remain 3.

For the second file let `M = 2^63 − 1`. Its entire data map is
[M − 4096, M). A search from zero must find M − 4096. Starting a
data search inside the run at M − 13 must return that exact offset.
Searching for a hole at M − 1 must install M. A subsequent data
search from M must return `ENXIO` and preserve M. These are VFS
limits. The comparison supplies no ext4 geometry and creates no
file of this size.

Both boundaries and the five preceding sparse cases passed in 40
seconds. Each used the directory and file interpreters and hosted
x86-64 at `-O0` and `-O2`, including both artifact checks. The 512 MiB
limit and 60 seconds per invocation were unchanged.

## Observing regular file attributes through an alias

[TK-DEC-555](design/immutable-file-description.md#tk-vfs-range-stat-001)
reuses the [same live reference check](kernel/vfs/immutable-file.t)
for reads, the five local metadata fields and the full observation.
In the [hosted cases](tools/device-tree/README.md#check-file-attributes-through-an-alias),
slots 4 and 5 share description 5. Both report the same inode and
three times after a seek to byte 3. A position query still gives 3.
The storage owner is 7 and the encoded filesystem device is
`0x12345678`. This nonempty file reports zero allocated sectors.

Closing slot 4 disables its old serial while slot 5 still works.
Final close withholds both. Even a matching pair of owner replies
for an earlier generation or a separate description cannot describe
this file. Missing replies, changed identity mappings and an invalid
user also supply no record. These withheld results do not determine
an application error.

Three observation cases and two descriptor controls passed both
interpreters, hosted x86-64 at `-O0` and `-O2` and the artifact checks
under the 512 MiB wrapper. The first implementation compared two
optional compound values. The interpreter accepted it and the
compiler rejected it. Explicitly selecting the present pair and
comparing identity and view separately works in both.

## Checking a missing slot before stat delivery

[TK-DEC-556](design/boot-stat.md#tk-x64-range-stat-001) sends the
confirmed reference from the table to the file owner. Only a
confirmed missing slot gives `EBADF`. The [dispatch case](tools/device-tree/README.md#check-stat-error-ordering)
closes slot 4, then checks the following results with the same table.

| Input | Result |
| --- | --- |
| Closed 4 with no owner and zero capacity | `EBADF` |
| Closed 4 with a stale serial or a mismatched table limit | Withheld |
| Register outside the model's unsigned domain | Withheld |
| All register bits set and no capacity information | `EBADF` |
| Live alias 5 with high register bits set and 143 writable bytes | `EFAULT`, no bytes |
| Same alias with 144 writable bytes and matching receipt | Zero and the full record |

Slot 5 retains its close-on-exec flag and status. The second case
withholds nine incomplete or contradictory combinations, including
an unrelated description, zero serial, oversized status and directory
attributes on the regular route. It returns no record even when a
short capacity could otherwise trigger an application error.

Both cases, the three mounted delivery controls and the complete
queue comparison passed the directory and file interpreters, hosted
x86-64 at `-O0` and `-O2` and both artifact checks. The queue
comparison took 86 seconds with the descriptor decision included.
The wrapper retained its 512 MiB limit and each tool invocation had
a 60-second timeout.

## Observing a regular file with an empty name

[TK-DEC-557](design/boot-stat.md#tk-x64-range-stat-at-001) keeps
the number chosen by the namespace through the table check. In
the [hosted comparison](tools/device-tree/README.md#check-empty-names-on-a-mounted-file)
an empty name on slot 4 and a null name on its surviving alias 5
both select the same 144 bytes with `AT_EMPTY_PATH`. High register
bits and an extra unknown flag on the admitted null case do not
change the result. Swapping the two table replies withholds both
records, even though the underlying file is the same.

A nonempty relative name on the regular slot gives `ENOTDIR`
without a capacity check. A confirmed missing slot gives `EBADF`
for either selection. A stale report and contradictory attributes
on the relative branch yield no record. Absolute names, cwd,
rejected flags, unreadable names and an empty name without permission
request no regular slot. Their results stay with the namespace.

The three new cases and two direct descriptor controls passed the
directory and file interpreters, both hosted x86-64 builds, artifact
checks and results. Three existing namespace controls passed their
directory and hosted comparisons. All used the 512 MiB wrapper.

## Limits

The examples start from explicit values. The caller supplies an admitted
table and descriptors for a single serialized process. A matching report
alone cannot verify access rights or distinguish identical values from
another process. The source checks use repeated scans of a bounded set
of rows. They establish no freestanding storage or stack bound. Native
argument decoding, live console handoff, user transfers, simultaneous
publication, process replacement and physical erasure remain unverified
for these modules. The [native profile](step-4-reusable-static-file-descriptions.md)
has separate evidence.

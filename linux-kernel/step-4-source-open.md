# Opening immutable paths through the process table

[TK-DEC-347](design/source-boot-open.md) connects a supplied byte prefix,
a [slot proposal](kernel/vfs/descriptors.t), [lookup and access](kernel/vfs/namespace.t)
and the [existing policy](kernel/policy/file-open-access.t). The
[hosted examples](tools/device-tree/README.md#check-immutable-opens) use
synthetic trees and ordinary Topal values. The test runner stages the
modules in a temporary directory. The programs resolve names only in the
supplied tree.

All twelve cases passed with the interpreter and hosted x86-64 compilation
at `-O0` and `-O2`. The [runner](tools/device-tree/published_directory.py)
checked the application digest, ordered module identities and digests,
target and optimization level before comparing each executable's output.

## Where an open can stop

| Observation | Result | What to check next |
| --- | --- | --- |
| First byte zero | `EmptyPath` | No slot requested |
| Next byte unavailable before 4096 | `IncompletePath` | No slot requested |
| No zero in 4096 bytes | `PathTooLong` | No slot requested |
| Last permitted byte zero after a nonempty prefix | `PathBytes` | Request the lowest slot |
| Full table and missing name | `NoFreeSlot` | No lookup or policy request |
| Retired table | `NoTable` | No lookup or policy request |
| Invalid relative base, missing child or traversal through a file | Original lookup result | No local policy request |
| Mounted directory or child | Delegated identity and any remaining suffix | No local description |
| Regular file required to be a directory | `RequireDirectory` | No read or write grant |
| Write to a directory or immutable file | `RejectDirectoryWrite` or `RejectReadOnly` | No grant even on a contradictory offer |

The initial comparison with four full-size scans in one interpreter call
timed out at 60 seconds. Separate cases distinguish a missing last byte,
a terminator in byte 4096, a full prefix without a zero and a terminator
in byte 4097 under the same deadline.

## Policy and ownership

The application obtains the eight facts from a reached target. It calls
the published policy and compares the nominal result with its result on
a known read. A direct unqualified match on `OpenDescription` in a
different module failed with `E-UNBOUND-NAME`. The comparison uses no
private constructor, tag number or modified provider source. A separate
expectation checks the actual named result and exact facts for every
combination of kind, write intent and directory requirement. A wrong
reference decision would fail that check. Equality with the control
alone cannot qualify an arbitrary provider.

The [namespace](kernel/vfs/namespace.t) checks kind and intent again.
An unexpected refusal on a valid read yields `InconsistentOpen`. A
positive answer cannot authorize a rejected request. The [file](kernel/vfs/immutable-file.t)
or [directory](kernel/vfs/directory.t) owner must acquire the reference
before the table can accept the proposal.

* Starting in `/bin`, `./busybox` selects object 5. The fixture has four
  bytes. A suffix after zero changes nothing. Reading twice returns
  `ab` and `cd` through the first close-on-exec slot.
* An absolute name with a parent component selects `/bin` despite
  the absent relative base. The [Linux listing](kernel/linux/boot-namespace.t)
  and [x86-64 layout](kernel/arch/x86_64/vfs/dirent64.t) give two records
  in 48 bytes and the remaining entry in 32.
* An inherited slot survives a forbidden write and a same-size backing
  for a different object. Neither operation has a receipt. Attempting to
  confirm either one gives `OwnerMismatch`. The original access error
  remains the caller's result. The next valid open still gets slot one,
  description two and serial one.

## Device Tree backing

The [synthetic snapshot](tools/device-tree/published_directory.py)
has an empty property `flag` and a one-byte property `zero`. Opening
`/sys/firmware/devicetree/base/zero` selects regular inode 104 with
mode 0444 and length one. The [firmware index](kernel/vfs/firmware-identities.t)
returns the inode with the original bytes. The namespace checks it
against the selected row before the file owner checks the data. A
rejected index gives no member. No second path lookup is needed.

The first request for two bytes returns one zero byte and advances
the position to one. The next request returns an empty list and
leaves the position at one. Both direct property reads and opens
select the same indexed row.

## x86-64 open flags

[TK-DEC-348](design/x86_64-immutable-open-flags.md) adds an
[x86-64 decoder](kernel/arch/x86_64/vfs/open-flags.t) before copying.
The [comparisons](tools/device-tree/README.md#check-x86-64-open-flags)
use independent bit masks in the expected results. The Topal decoder
uses integer quotients and remainders to reconstruct the admitted bits.
All five cases passed in the interpreter and both hosted x86-64 profiles.

* Four access modes times 64 subsets of the six modifiers give 256
  input words. The 64 with mode three have no request. The two write
  modes remain distinct until both project to write intent.
* Each of the other 24 low bit positions is checked by itself and
  together with read/write and all admitted modifiers. All must
  remain outside this profile. A negative model input or one at 2⁶⁴
  is invalid. All ones in the high half of a valid word leave the
  decoded request unchanged.
* With a missing terminator, the combination `O_CREAT | O_DIRECTORY`
  stops at admission. A write-only request reaches the copy failure.
  With the complete name, a directory requirement on a regular file
  still wins over write denial.
* The successful relative read includes `O_NOCTTY`, `O_NONBLOCK`,
  `O_NOFOLLOW` and `O_CLOEXEC`. The slot carries the close bit and
  the [shared description](step-4-source-descriptors.md#status-through-aliases)
  retains only `O_LARGEFILE`, `O_NONBLOCK` and `O_NOFOLLOW`. The read returns `ab`.

## Returning an open result

[TK-DEC-353](design/source-boot-open.md#tk-vfs-open-result-001) connects
the [namespace outcome](kernel/vfs/namespace.t) to the [descriptor result](step-4-source-descriptors.md#return-values).
The [target binding](kernel/arch/x86_64/vfs/open-flags.t) supplies the
error encoding. Keep the table, plan and owner receipt together until
`slots-open-return` has checked all three.

| Fixed request | Result | Observation |
| --- | --- | --- |
| Full table, first byte zero | −2 | The empty name stops before capacity |
| Full table, unterminated short prefix | −14 | The next byte was unavailable |
| First zero in byte 4097 | −36 | No slot requested |
| Full table, complete missing name or invalid relative base | −24 | No lookup |
| Absent relative descriptor, valid name | −9 | No local target |
| Missing child of root with 255 or 256 name bytes | −2, −36 | Only the latter exceeds the component limit |
| Require a directory for a regular file, even on a write | −20 | Type precedes access |
| Write to `/bin` or `/bin/busybox` | −21, −30 | Neither grants a writable handle |

In the [stages case](tools/device-tree/README.md#check-immutable-open-results)
an empty name and a missing component both return −2. The former
requires `NoOpenRequest`. The latter discards a fresh proposal.
Exchanging them yields no result in either direction. A retired
table cannot report exhaustion. A delegated path keeps its original
walk result and has no local number.

The receipt comparison tries an acquisition matching the provisional
pair on a failed lookup. It also tries an extra release, a stale plan,
conflicting outcomes and a positive error value. All must withhold the
number. The inherited slot remains live and the next open can still use
slot 1, description 2, serial 1.

The file case observes the same free slot after an unconfirmed open.
With a matching receipt, the first two bytes there are `ab`. Opening
`/bin/` as a directory retains status 98304 and reads the two dot
records in 48 bytes. Both cases use the actual Topal owner functions
on fixed inputs.

The [firmware case](tools/device-tree/test_open_results.py) starts
from the synthetic Device Tree. A reservation one inode short supplies
no backing and the open has no number. Using the retained complete
index with the same lookup returns slot 1 with status 32768. Reading
through that slot returns the property's single zero byte. The first
test application bound two functions to `decode` and stopped with
`E-DUPLICATE-BINDING`. The corrected caller names the flag decoder
by its full module path and preserves the firmware decoder.

All eleven open result cases and nine existing flag, path and
descriptor comparisons passed in the interpreter and both hosted
x86-64 profiles in one run under a 512 MiB limit.

## Choosing an openat base

[TK-DEC-354](design/x86_64-openat-base.md) resolves the native
`openat` directory argument through the [original table](kernel/vfs/descriptors.t)
and reads a local object through its owner. The [six checks](tools/device-tree/README.md#check-the-base-of-an-openat-request)
passed with the interpreter and both hosted x86-64 profiles.

* The ten input cases include `open`, three high-word variants of
  `AT_FDCWD`, four other descriptors and two out-of-domain values.
  The upper word cannot select a different base.
* With cwd `/bin`, `open` and `openat` using `AT_FDCWD` both find the
  regular file `busybox`. An absolute name finds it even with descriptor
  999. None requests a slot observation. A missing terminator, failed
  admission or absent proposal also makes no base request.
* In the empty table a relative open uses descriptor 0 as its base.
  Although the proposal assigns slot 0, the original table still has
  no reference. The result is −9 and slot 0 stays absent.
* A live file reference resolves to object 5. Using it as the base
  returns −20. A following file read still starts at zero.
* After reading the two dot entries, a directory alias at slot 1
  confirms object 4. A relative open through that alias returns
  slot 2, which reads `ab`. The next directory read starts at index
  2 and takes 32 bytes. The working directory stays at root.
* Closing the base removes its reference. Reusing the slot changes
  (1, 1) to (2, 1). The old pair, another descriptor's answer, an
  unexpected object for a closed slot, a mismatched listing and an
  unknown object all leave the base unconfirmed.

The first implementation entered the walker from the middle of
base selection and overflowed the interpreter stack on the routing
example. `namespace-begin-open` now retains the request and identifies
any observation needed. `namespace-finish-open` completes selection
before entering the existing walker. The same routing example passed
with unchanged limits. This establishes no general interpreter or
freestanding stack bound.

The [isolated directory scan](step-4-device-tree.md#checking-a-complete-directory-scan)
and [predicate checks](step-4-source-descriptors.md#compiler-coverage)
embed the directory and file modules. All ten compiler checks passed
with the updated source. They verify the previously selected decisions
and limits. They do not compile the complete `openat` path for the guest.
Eleven earlier comparisons covering working directories, open results,
flags and the file owner passed together in a separate 512 MiB run.

## Limits

These comparisons cover ordering and ordinary Topal transitions.
They do not establish native argument capture, live `F_GETFL`, readable memory, erasure,
credential checks, publication of a live slot, trusted backing provenance
or runtime use of these modules by the kernel. The [diagnostic handoff](step-4-status.md#diagnostic-handoff)
still applies.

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

## Limits

These comparisons cover ordering and ordinary Topal transitions.
They do not establish native flag handling, readable memory, erasure,
credential checks, publication of a live slot, trusted backing provenance
or runtime use of these modules by the kernel. The [diagnostic handoff](step-4-status.md#diagnostic-handoff)
still applies.

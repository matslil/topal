# From the first file read to program metadata

[TK-MAP-ELF-001](linux-to-topal-mapping.md#processes-security-and-isolation)
needs the main executable's type and entry as well as the
[combined tables](program-records.md). The [pinned ordering](../knowledge/x86_64/abi-and-entry.md#lk-x64-elf-006--main-prefix-and-image-types)
distinguishes a read failure, a policy decision, a handler declining
the file and a later interpreter failure.

## TK-X64-ELF-PREFIX-001

TK-DEC-414 starts after the caller has acquired an immutable regular
file for execution. Request one [positional window](immutable-file-description.md#tk-vfs-immutable-window-001)
of 256 bytes at zero with phase 6. Match phase, object, description,
offset and size before accepting bytes or a read error. Keep the actual
length, including zero. The policy owner needs the exact observation.
Invalid octets, too many bytes, stale replies and contradictory outcomes
supply no evidence. Reading the prefix leaves aliases and positions alone.

## TK-X64-ELF-FORMAT-001

TK-DEC-415 requires the policy result for the same object, description
and observed prefix. A refusal ends selection. On approval, interpret
missing high bytes as zeros for the native handler. A partial low byte
of a field can still matter. Check signature, type and machine before
requiring the file owner's mapping support observation. Bind that
observation to the same file version. A reported lack of support
declines this handler. Leave an unknown answer unresolved.

Derive the [table request](elf-interpreter.md#tk-x64-elf-window-001)
directly from this prefix. Skip the earlier fields-only read. A
decline allows other handlers to be considered. Preserve the difference
between that outcome and an underlying read or policy error, even
when the same numeric error could be observed.

## TK-X64-ELF-FILES-001

TK-DEC-416 takes the same prefix decision and [completed tables](program-records.md#tk-x64-elf-tables-001)
from one immutable transaction. Check the main identity, table length
and any overlap with the observed prefix. Preserve the original table
request through its reader. Keep the interpreter type and its file's
mapping support separate from the earlier table check. Report those
later conditions as facts for the layout owner. They cannot establish
the process transition or its error handling.

Retain each supported header's type, unrelocated entry, table offset
and entry count with the tables. Require a complete 64-byte header,
native class, byte order, current versions and header size for the
Topal profile. This restriction does not change the handler's initial
format decision. Requiring a valid table does not establish a valid
load layout. The caller must retain both original versions and the
private interpreter reference. No value grants access or establishes
that a mapping exists.

The [qualified static plan](bounded-static-elf-load-plan.md),
[header policy](../../spec/systems-profile.md#topal-systems-elf64-header-library-001--source-policy-over-owned-header-bytes)
and all existing memory protections stay in force. This independent
path processes data only. Another architecture can share the decisions
about read outcomes and policy binding with its own native field decoder.

## TK-X64-ELF-INSPECTION-001

TK-DEC-599 keeps the main file observations in one transaction. Start
only with the object and description approved for [inspection](exec-input.md#tk-x64-exec-inspect-001).
Issue the [prefix ticket](#tk-x64-elf-prefix-001) once. A successful
answer pauses reads until the policy owner confirms the actual bytes
and the [format owner](#tk-x64-elf-format-001) requests a table. Keep
the prefix decision with the table and optional name. The caller
supplies no replacement plan between reads.

Accept data or a read error only for the current five-field ticket.
Apply the [main file rules](elf-interpreter.md#tk-x64-elf-table-001)
for short reads and errors. A format decline leaves other handlers
available. Preserve it separately from a negative error and from
missing evidence. A contradictory report, missing decision or wrong
transition gives no inspection result and no further request.

The [pinned view](interpreter-file.md#tk-vfs-program-ranges-001)
must describe one immutable file. Before requesting the interpreter
name, compare all shared bytes of the table and prefix. Before
returning a name for lookup, compare the raw name window with both
earlier windows, including bytes after its first NUL. The name can
start before, inside or after a table. A disagreement supplies no
decision even if the spelling would be unchanged. Compare only the
intersection. Never expand a file offset into padding.

Only [completed records](program-records.md#tk-x64-elf-main-records-001)
can supply a direct file result or a lookup step. Keep the main
selection through the later file checks. The caller must retain
the references, confirm current approvals, serialize replies, retire
abandoned work and release the files on every exit. The transaction
cannot establish permissions, pin storage or start a process.

## TK-X64-ELF-INSPECTION-VERSIONS-001

TK-DEC-678 supplies the file identities needed to
[prepare a private extent map](root-block.md#tk-ext4-program-map-001)
before the first metadata read. Take the keys and views from one
[idle observation](interpreter-file.md#tk-vfs-program-observation-001).
Require the current main approval to match the complete held main
key, including the caller and spelling. Use the same identity checks
as for [completed readers](#tk-x64-elf-files-001).

* While the [main prefix](#tk-x64-elf-inspection-001) is pending,
  require the selected object and description and no second key.
  Supply the main object, description and size.
* While the [interpreter header](#tk-x64-elf-paired-inspection-001)
  is pending, match the main identity and the complete interpreter
  key retained at attachment. Supply both triples in file order,
  including for two descriptions of the same object.

Any other state or a mismatch supplies no versions. Repeat the
observation and approval check when the map returns. Storage must
match all views and triples at both boundaries. Only the serialized
owner can keep the approval and media current or prevent replay.
These observations allow preparation before decoding. They supply
no table, load row or placement. The completed records still need
their own approval and storage checks.

## TK-X64-ELF-INSPECTION-READ-001

TK-DEC-679 checks the reader set before **each** metadata window.
The [first map check](#tk-x64-elf-inspection-versions-001) remains
specific to the prefix and interpreter header. Further reads can
need new block grants before the tables are complete.

Observe the current approval and idle keys again. Return the exact
pending ticket and ordered versions together. The main prefix,
table and interpreter name must select the approved main object
and description with no interpreter attached. The interpreter
header and table must match both the main opening and the entire
retained interpreter selection, including its original spelling.
The pending inspection supplies the ticket. A caller cannot supply
a substitute offset, byte count or description.

A missing ticket or failed identity check withholds both fields.
This includes the pause for a format decision, an outstanding VFS
answer and a completed inspection. Use the views from the same
observation for storage. Keep the requested count even across EOF.
The VFS determines the provider window. A storage reservation
cannot retire that window or authorize the next request.

## TK-X64-ELF-PAIRED-INSPECTION-001

TK-DEC-600 continues a [completed main inspection](#tk-x64-elf-inspection-001)
with one [authorized interpreter](interpreter-lookup.md#tk-x64-elf-search-001).
Before issuing the [header ticket](interpreter-file.md#tk-x64-elf-header-001),
check the original main object, description and spelling against the
authorized selection. Require the exact retained key, including a
distinct description for the second file. An unrelated authorization
cannot trigger a read even when the file selected by it is identical.

Keep the main format and records with the outstanding header or
[table](interpreter-file.md#tk-x64-elf-interpreter-table-001). Require
each report to identify that same selection and request. Run the
main checks after the header. Require repeated bytes of the header
and complete interpreter table to agree. Preserve the earlier read
failure or invalid interpreter result. An inconsistent observation
gives no decision. The second table cannot trigger another search.

Only a completed table and a still-current interpreter key can
supply [both file records](#tk-x64-elf-files-001). Check the later
interpreter type and mapping support separately. A failure never
downgrades to a direct choice. The owner must maintain both pins
and check [both current readers](elf-loads.md#tk-x64-elf-load-set-001)
before placement, throughout loading and on release. The inspection
does not validate the live source of a permission or storage reply.

## TK-X64-ELF-ALIAS-001

TK-DEC-602 applies the [immutable file condition](interpreter-file.md#tk-vfs-range-retained-001)
when the authorized interpreter and main file share one VFS object.
The [paired inspection](#tk-x64-elf-paired-inspection-001) still
requires two permissions and two descriptions. Retain the actual
prefix, table and raw name spans, including bytes after the first
NUL. The selected size must cover every observed span before issuing
the second header request. A short prefix supplies only its actual
bytes, even when the main handler interpreted absent high bytes as
zero.

Check a complete interpreter header against all three spans before
using it to request the table. Check a complete interpreter table
against the same spans before accepting the pair. Compare only the
shared bytes at their file offsets. A disagreement withdraws the
decision without assigning an application error. Keep existing
read failures and short transfer outcomes.

Two distinct objects may have different bytes at every offset.
Object identity comes from the VFS owner. It remains responsible
for matching the actual pins and contents, including any shared
backing that the format owner cannot identify.

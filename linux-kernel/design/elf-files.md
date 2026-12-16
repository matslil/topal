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

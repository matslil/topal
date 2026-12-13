# Immutable boot metadata by path and description

TK-DEC-344 connects the [namespace](source-namespace.md) and
[open description](immutable-file-description.md) to one target
representation. It applies the [path](../../spec/systems-profile.md#topal-systems-static-process-path-metadata-001--coherent-object-observation)
and [descriptor](../../spec/systems-profile.md#topal-systems-static-process-fd-metadata-001--description-derived-native-metadata)
observation rules to the boot view.

## TK-VFS-IMMUTABLE-METADATA-001

Retain the observed object number, kind, size, permission bits and link
count with its exact backing. Check the same twelve permission bits as
the namespace at open. Every alias of a live description returns these
same facts. Reads, seeks and closing another reference preserve them.
Check the reference with the same rule as a read. A closed reference,
foreign description or inactive state supplies no facts. Observation
does not walk a path, advance a position or transfer authority.
Mutable attributes need a live shared owner outside this profile.

## TK-LINUX-BOOT-STAT-001

Use the [boot binding](source-namespace.md#tk-linux-boot-namespace-001)
for device, inode, mode, link count, ownership and size. Add the supplied
positive I/O block size and the dense member size rounded up in units
of 512 bytes. Directories in this view have size and block count zero.
The [existing boot provider](../../src/topal-compiler/src/systems_process_namespace.rs)
uses 4096 for the preferred block size and 3955 allocated units for the
2,024,544-byte member. Preserve zero device number for special files and
zero time fields for these initial objects. The caller selects this
binding only for the immutable boot filesystem. Delegated and missing
observations stay absent. Live sysfs and sparse storage need their own
attributes and allocation accounting.

## TK-X64-BOOT-STAT-001

Check all nine supplied values against the [native layout](../knowledge/x86_64/abi-and-entry.md#lk-x64-stat-layout-001--native-stat-records)
before encoding. Require unsigned widths for device, inode, links,
mode and ownership. Size and allocated blocks must be nonnegative and
the preferred I/O size positive. All three must fit signed 64 bits.
Emit exactly 144 bytes with zero padding and reserved words. Return no
record for missing or unrepresentable fields. Other architectures can
consume the same observations with their own layout.

The caller retains the original error for disposition. An absent value
cannot stand for a zero-filled success. Lookup order, credentials,
native writable extent checks, private staging, transfer, erasure and
acceptance in the guest remain separate obligations.

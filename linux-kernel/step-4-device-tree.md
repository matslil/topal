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
| Address translation, interrupt translation and population | Separate consumers must interpret the retained properties with their bindings. No part of this decoder creates a device or grants access to resources. |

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

## Hosted verification

Build the interpreter from this checkout, then run the
[interoperability and rejection tests](tools/device-tree/test_device_tree.py)
from the repository root. Set `DTC` to an installed compiler path when
`dtc` is absent from PATH.

```sh
rtk scripts/run_bounded.py -- env RUST_MIN_STACK=16777216 CARGO_PROFILE_DEV_DEBUG=0 CARGO_INCREMENTAL=0 cargo build -p topal-interpreter --locked -j1
rtk scripts/run_bounded.py --memory-limit 512M -- env DTC="${DTC:-dtc}" python3 -B linux-kernel/tools/device-tree/test_device_tree.py -v
```

The Python harness invokes `dtc` on the checked-in source and supplies
each octet to the interpreter as three decimal digits because its input
is text. Only `solve` handles that transport. The public `decode` input
is a list of byte values. The test compares the full result with expected
values written independently from the fixture. A missing tool, timeout,
unexpected diagnostic or unsuccessful process fails the test. A rejection
requires the interpreter to finish successfully and return `None`.

All seven groups passed with a 512 MiB command limit and swap disabled.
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
| Fixture source | `5fe46a6daa12d4a3029c5110edfa831349e3656b40d7466732a9a45005474c8d` |
| Recorded DTB | `163f911bc80eb05f2ef9bf1dc2989e2bb9f43a9ca447643456f3e01cf7072324` |

## Acceptance limits

The hosted test accepts fixtures up to 4096 bytes and times out each
interpreter call after 60 seconds. Those are harness limits. The decoder
uses immutable lists and repeated scans. Before freestanding use it needs
a bounded boot input, explicit memory and time budgets, scale tests and a
qualified native build. No boot image or VM participated in this check.

The fixture supplies no hardware authority and leaves Q35 discovery through
ACPI and PCI unchanged. Binding validation, resource translation, population,
firmware visibility, overlays and qualification on a DTB boot path remain
open under LK-DT-002 through LK-DT-004.

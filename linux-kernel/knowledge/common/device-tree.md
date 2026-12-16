# Device Tree support and board-description map

## LK-DT-001 — Source, binary, and runtime boundary

Device Tree Source (DTS) is an authoring format. `dtc` and related build tools
resolve includes, labels, and source syntax into a flattened Device Tree blob
(DTB). The kernel consumes the flattened tree; supporting DTS therefore means
interoperating with the standard DTS-to-DTB toolchain and correctly consuming
its DTB result. It does not require a DTS parser in the kernel.

The Linux 7.2.9 source boundary is:

| Concern | Pinned source location |
| --- | --- |
| compiler and FDT utilities | `scripts/dtc/` |
| kernel OF interfaces | `include/linux/of*.h` |
| flattened-tree parsing and unflattening | `drivers/of/fdt.c`, `drivers/of/base.c` |
| address/resource translation | `drivers/of/address.c` |
| interrupt translation | `drivers/of/irq.c` |
| platform-device population | `drivers/of/platform.c` |
| overlay/change-set behavior | `drivers/of/overlay.c`, `drivers/of/dynamic.c` |
| schema and legacy bindings | `Documentation/devicetree/bindings/` |

The generated [binding inventory](../../inventory/7.2.9/x86_64/devicetree-bindings.json)
indexes all 6,276 YAML and legacy text binding files in that source boundary.
These bindings are cross-architecture input; their existence does not imply
that all described hardware is present on the qualified x86-64 VM.

## LK-DT-002 — Typed tree and reference model

The wire input is an untrusted, bounded byte sequence with a header, reserve
map, structure block, and string block. Parsing must validate offsets, sizes,
alignment, token nesting, property bounds, string termination, and arithmetic
before creating typed nodes. A valid encoding can still violate a binding or
refer to an unsupported provider.

The semantic model retains:

- node identity, hierarchy, name, unit address, and enabled status;
- byte-valued properties plus binding-directed typed interpretations;
- `compatible` lists in preference order;
- phandles and references with provider-defined argument-cell counts;
- parent bus `#address-cells` and `#size-cells`, `reg`, and recursive `ranges`
  or `dma-ranges` translation;
- interrupt parents, domains, specifier cells, and mapping;
- clocks, resets, power domains, IOMMUs, GPIOs, pin control, and other
  provider/consumer references; and
- `/chosen`, memory nodes, `/reserved-memory`, aliases, CPU topology, and the
  other platform-level conventions selected by an architecture profile.

The [Device Tree cell rules](https://devicetree-specification.readthedocs.io/en/stable/devicetree-basics.html#address-cells-and-size-cells)
use the immediate parent's cell counts for a child's `reg`. Each bus defines
its own counts. If omitted, the specification recommends client defaults
of two address cells and one size cell. A zero size count omits the length.
Linux 7.2.9 compatibility for incomplete legacy descriptions, including
any ancestor fallback, needs separate evidence before relying on it.

For the [simple-bus binding](https://devicetree-specification.readthedocs.io/en/stable/device-bindings.html#simple-bus-compatible-value),
each [ranges entry](https://devicetree-specification.readthedocs.io/en/stable/devicetree-basics.html#ranges)
describes a child address, a parent address and a length. Their cell counts
come from the child bus, parent bus and child bus respectively. An empty
`ranges` property describes an identity mapping. A missing property supplies
no mapping. Repeat translation at every ancestor up to the root. Preserve
the bus-local description even when translation fails. CPU address
translation alone supplies no DMA, interrupt or device access authority.

### Provider references

A [phandle](https://devicetree-specification.readthedocs.io/en/stable/devicetree-basics.html#phandle)
identifies one node in one tree. The older `linux,phandle` spelling can
designate the same identity. A reader must distinguish that number from
the node's position in the flattened structure. Build the identity index
before resolving consumers so a reference can point forward or backward.

For the [Linux 7.2 provider argument API](https://docs.kernel.org/7.2/devicetree/kernel-api.html#c.of_parse_phandle_with_args),
the consumer property selects a family. Each target supplies the width of
its own argument list. Preserve the order and any repeated references.

| Consumer property | Provider count | Binding reference |
| --- | --- | --- |
| `clocks` | `#clock-cells` | [Common clock properties](https://github.com/devicetree-org/dt-schema/blob/7f5e7dc518de66b6ca1ad04fbefb60af09b84fdf/dtschema/schemas/clock/clock.yaml) |
| `resets` | `#reset-cells` | [Reset signals](https://www.kernel.org/doc/Documentation/devicetree/bindings/reset/reset.txt) |
| `power-domains` | `#power-domain-cells` | [Power domains](https://www.kernel.org/doc/Documentation/devicetree/bindings/power/power-domain.yaml) |

These references explain the property layout. The [Linux 7.2.9 inventory](../../inventory/7.2.9/x86_64/devicetree-bindings.json)
records the pinned binding files under `clock/`, `reset/` and `power/`.
A structurally resolved reference can still point to a disabled provider
or use an unsupported specifier. [LK-DRIVER-LIFECYCLE-001](driver-frameworks.md#lk-driver-lifecycle-001--discovery-matching-binding-and-removal)
requires separate binding, readiness and acquisition checks.

Raw properties do not become ambient driver authority. A binding-specific
decoder converts a validated node into resources and dependency references;
the relevant bus, interrupt, memory, DMA, or provider service then grants
narrow capabilities to the bound driver.

## LK-DT-003 — Binding, population, and lifecycle

Device creation is a policy operation over a validated tree, not a side effect
of parsing bytes. Bus population walks only supported nodes, preserves parent
and dependency relationships, matches compatible identifiers, and defers
consumers whose providers are not ready. Disabled, malformed, unknown, or
unbound nodes retain Linux-compatible visibility and diagnostics without
inventing a partial device.

The initial read-only boot-tree profile requires:

1. standard DTB validation and immutable typed-tree construction;
2. address, DMA, and interrupt translation;
3. binding-directed resource decoding and compatible matching;
4. platform/bus population with dependency-aware deferred binding; and
5. `/sys/firmware/devicetree` exposure when the profile boots from a tree.

Runtime overlays and dynamic changes are part of the complete Linux baseline,
but form a separate conditional profile. They require transactional change
sets, reference and notifier ordering, device removal, rollback, and explicit
rules for outstanding capabilities. Merely accepting an overlay blob is not
conformance.

### Fixed clock requests

The [fixed clock binding](https://www.kernel.org/doc/Documentation/devicetree/bindings/clock/fixed-clock.yaml)
describes one output. Its 1,135 bytes match the [Linux 7.2.9 inventory](../../inventory/7.2.9/x86_64/devicetree-bindings.json)
entry for `Documentation/devicetree/bindings/clock/fixed-clock.yaml`
with SHA-256 `1e9598c3709cedeea47464139f641bee3cbb8b3411e3a8a8912ac2d004d1efcb`.
The [common clock schema](https://github.com/devicetree-org/dt-schema/blob/7f5e7dc518de66b6ca1ad04fbefb60af09b84fdf/dtschema/schemas/clock/clock.yaml)
allows an unsigned 32-bit or 64-bit frequency. Keep both widths through
description decoding. The Linux binding requires the single identifier
`fixed-clock`, a zero specifier width and the frequency. An accuracy in
parts per billion occupies one cell. There can be at most one output name.

The [Topal binding](../../design/fixed-clock.md) interprets those fields
after structural validation. This is a mapping of the description to a
resource candidate for [LK-DRIVER-RESOURCE-001](driver-frameworks.md#lk-driver-resource-001--shared-driver-services).
It leaves clock registration, rate queries through the live service and
consumer lifetime checks to the driver framework.

## LK-DT-004 — Architecture relationship

Device Tree, ACPI, discoverable buses, and the Topal architecture model have
different provenance and authority. The shared firmware-node view may let a
driver request equivalent properties from ACPI or Device Tree, but must not
erase format-specific validity or lifecycle rules. On the first x86-64 QEMU
profile, ACPI and PCI are expected to describe the board. DTB boot remains a
required interoperability path and is the principal cross-architecture design
pressure from AArch64 and RISC-V.

The architecture model proves which operations and representations a backend
may provide. The runtime tree describes one machine instance. A mismatch is
handled by a stated reject, degradation, or diagnostic rule; neither input
silently overwrites the other.

## LK-DT-005 — Reading the system tree through files

Reviewed for the [Linux 7.2.9 baseline](../../baseline.md#lk-baseline-001--pinned-upstream-release)
when the kernel uses a Device Tree for enumeration and exposes it through
sysfs and procfs. This interface is architecture independent. The x86-64
reference machine's ACPI and PCI configuration alone does not establish
that a system tree exists.

The [pinned firmware ABI](https://github.com/gregkh/linux/blob/v7.2.9/Documentation/ABI/testing/sysfs-firmware-ofw)
is in the testing class. Applications follow the stable `/proc/device-tree`
link. Its target currently names `/sys/firmware/devicetree/base`.
Other trees can have different roots. Each node contributes a directory
named with its full component including any unit address. Each property
contributes a file containing its original bytes. In particular a string
terminator is data, a cell keeps its byte order and a flag with no bytes
still has a file.

The [ABI inventory](../../inventory/7.2.9/x86_64/abi-documents.json)
records two entries from that document. The second, `/sys/firmware/fdt`,
has separate boot-blob integrity and availability rules. A tree of nodes
does not suffice to reconstruct that file. Check both entries and the
stable link separately on a baseline update.

[LK-UAPI-PSEUDOFS-001](linux-uapi.md#lk-uapi-pseudofs-001--text-and-filesystem-shaped-interfaces)
and [LK-CORE-VFS-001](kernel-design.md#lk-core-vfs-001--vfs-and-filesystem-model)
also require namespace, permission, lifetime and file operation semantics.
The [Topal projection](../../design/device-tree-files.md) looks up names,
lists direct entries and reads the actual properties in one immutable
tree. Reference comparisons for synthetic properties, naming conflicts,
protected properties, native directory enumeration and live updates remain open.

## LK-DT-006 — Raw boot tree file

The [Linux 7.2.9 testing ABI](https://github.com/gregkh/linux/blob/v7.2.9/Documentation/ABI/testing/sysfs-firmware-ofw#L30-L52)
describes `/sys/firmware/fdt` separately from the live node hierarchy.
It can exist without using a tree to enumerate devices, for example
when AArch64 firmware passes boot information for an ACPI system.
A board selected through ACPI alone gives no evidence that a boot
blob was supplied. Check both filesystems independently.

* Under the early flattened tree and sysfs options,
  [early verification](https://github.com/gregkh/linux/blob/v7.2.9/drivers/of/fdt.c#L1208-L1221)
  establishes a checksum over the complete declared size. The
  [CRC definition](https://github.com/gregkh/linux/blob/v7.2.9/include/linux/crc32.h#L40-L59)
  uses most-significant bits first, polynomial `0x04c11db7`, an
  all-ones starting value for this caller and no final complement.
* An authorized early transformation can change the reference.
  For example, [consumption of the boot seed](https://github.com/gregkh/linux/blob/v7.2.9/drivers/of/fdt.c#L1111-L1120)
  updates the checksum after removing the property. A saved input
  from before that change is inappropriate for later publication.
* [Late publication](https://github.com/gregkh/linux/blob/v7.2.9/drivers/of/fdt.c#L1329-L1346)
  skips an absent blob and warns on a checksum mismatch. The matching
  file has size `totalsize` and [mode 0400](https://github.com/gregkh/linux/blob/v7.2.9/include/linux/sysfs.h#L386-L390).
  A CRC comparison detects changes. It supplies neither provenance
  nor permission to disclose the bytes.

For a baseline update, recheck the ABI text, reference lifetime,
checksum convention, conditional creation and permissions together.
The [Topal binding](../../design/device-tree-files.md#tk-linux-boot-fdt-001)
uses the admitted publication image without reconstructing the file
from the property index.

## LK-DT-007 — The procfs system tree link

Reviewed for Linux 7.2.9 across architectures. This refines
[LK-DT-005](#lk-dt-005--reading-the-system-tree-through-files).

* With procfs available, [OF initialization](https://github.com/gregkh/linux/blob/v7.2.9/drivers/of/base.c#L192-L216)
  requests a root-level `device-tree` symlink after registering the
  system hierarchy if there is an OF root. The stored absolute target
  is `/sys/firmware/devicetree/base`. [procfs](https://github.com/gregkh/linux/blob/v7.2.9/fs/proc/generic.c#L489-L510)
  sets the link count to one, permissions to `0777` and size to 29, the byte
  length of that target. Registration can fail. The application's
  mount view determines whether either name is reachable.
* Follow intermediate links and resolve later components from their
  targets, including `..`. A [trailing slash](https://github.com/gregkh/linux/blob/v7.2.9/fs/namei.c#L2784-L2790)
  requires directory traversal even for an operation that would
  otherwise select the final link. Linux [counts](https://github.com/gregkh/linux/blob/v7.2.9/fs/namei.c#L1979-L1985)
  each expansion toward a [limit of 40](https://github.com/gregkh/linux/blob/v7.2.9/include/linux/namei.h#L14)
  per lookup. A further expansion fails with `ELOOP`. See also
  [path resolution](https://man7.org/linux/man-pages/man7/path_resolution.7.html).
* For a positive capacity and a permitted final link, [readlinkat](https://github.com/gregkh/linux/blob/v7.2.9/fs/stat.c#L559-L594)
  returns the [copied prefix length](https://github.com/gregkh/linux/blob/v7.2.9/fs/namei.c#L6239-L6249)
  with no terminator. A nonpositive capacity fails with `EINVAL` before
  path lookup. A nonempty path resolving to an ordinary directory or
  regular file in this profile also gives `EINVAL`. Copy failure gives
  `EFAULT`. See [readlink(2)](https://man7.org/linux/man-pages/man2/readlink.2.html).

Recheck the creation condition and link text separately from the VFS
rules on each version change. The [Topal binding](../../design/device-tree-files.md#tk-linux-device-tree-link-001)
requires both an admitted target and the procfs owner's publication
decision. A raw file alone gives no such evidence.


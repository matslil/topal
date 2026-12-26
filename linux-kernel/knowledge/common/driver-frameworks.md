# Linux driver-framework map

## LK-DRIVER-CORE-001 — Device, driver, bus, class, and firmware model

Linux driver core relates devices to buses, drivers, classes, firmware nodes,
power-management state, sysfs objects, and uevents. Bus-specific matching binds
a driver to a device and invokes lifecycle callbacks. Class membership supplies
a userspace-oriented view independent of physical topology.

The Topal mapping should use distinct identities for physical/logical devices,
driver implementations, bus membership, firmware descriptions, user-visible
class endpoints, and acquired resources. One object should not impersonate all
of these roles because Linux embeds a common C structure in subsystem-specific
structures. The Linux [driver-model overview](https://docs.kernel.org/driver-api/driver-model/overview.html)
and [device-driver description](https://docs.kernel.org/driver-api/driver-model/driver.html)
are primary orientation sources.

The controlling Linux source families are `drivers/base/{core,bus,dd,class,
platform,property,devres}.c`, `include/linux/device*.h`, and the relevant bus
and functional-subsystem directories. Embedding `struct device` is a Linux C
composition technique, not an external requirement.

## LK-DRIVER-LIFECYCLE-001 — Discovery, matching, binding, and removal

The common lifecycle contains:

1. discover or describe a device through firmware, a bus, or explicit platform
   construction;
2. allocate an identity and enumerate address, interrupt, DMA, clock, reset,
   power, dependency, and configuration resources;
3. match a compatible driver;
4. probe while acquiring resources and allowing defer/failure;
5. publish functional and userspace-visible endpoints only after success;
6. suspend, resume, reset, quiesce, shut down, unbind, or remove under explicit
   dependency and in-flight-operation rules; and
7. release every acquired resource exactly once.

Topal resource lifetimes and protocols fit this structure better than implicit
cleanup lists, but hot removal, failed probes, asynchronous completions, and
external device disappearance require explicit cancellation and invalidation.

## LK-DRIVER-RESOURCE-001 — Shared driver services

The framework map must cover:

- MMIO and port-I/O resources, register layouts, regmap-like access, ordering,
  and device-specific side effects;
- interrupt domains, vectors, affinity, masking, threaded handlers, and shared
  interrupts;
- DMA masks, buffers, scatter/gather, cache ownership, IOMMU mappings, pinning,
  and completion;
- clocks, resets, regulators, pin control, GPIO, power domains, runtime power
  management, and device links;
- firmware loading, configuration data, error reporting, and hotplug events;
- device nodes, sysfs attributes, ioctl protocols, and subsystem publication;
  and
- concurrency between user operations, interrupts, work, reset, suspend, and
  removal.

Each service should grant a narrow capability with a lifetime and effect
identity. A driver should not receive ambient access to every address,
interrupt, DMA engine, or firmware property.

## LK-DRIVER-DEPENDENCY-001 — Firmware nodes, links, and deferred probe

Linux firmware-node interfaces let common drivers consume properties and
references originating from ACPI or Device Tree. Device links express
supplier/consumer ordering. Deferred probe permits discovery before a required
provider is ready. The Topal design should retain the shared query where the
meaning is genuinely common, while carrying provenance and binding-specific
validity in the returned typed resource.

A missing provider, a provider not yet ready, an optional resource, and an
invalid reference are distinct outcomes. Dependency cycles and permanent
deferral require diagnostics. Publishing a user endpoint before every required
supplier and rollback action is installed would expose a half-probed device.

## LK-DRIVER-MANAGEMENT-001 — Managed acquisition and teardown

Linux devres attaches cleanup actions to device lifetime and probe failure.
Topal lexical/resource lifetimes can make many acquisitions explicit, but
device removal is asynchronous with respect to open descriptors, interrupts,
DMA, queued work, mappings, and userspace. The protocol therefore needs both
ownership and revocation:

1. prevent new operations and unpublish discoverability;
2. mask new device observations and stop queues;
3. cancel or drain work, interrupts, and DMA under stated ordering;
4. invalidate or preserve outstanding userspace objects according to their
   subsystem contract; and
5. release dependencies and storage exactly once.

Probe rollback uses the same acquisitions in reverse dependency order. It must
be correct at every failure point rather than relying on process exit.

## LK-DRIVER-IRQ-DMA-001 — Interrupt and transfer services

`kernel/irq/`, `kernel/dma/`, `drivers/iommu/`, and architecture providers
jointly implement services used by drivers. The Topal mapping separates:

- interrupt source identity, domain translation, vector allocation, routing,
  affinity, masking, acknowledgement/completion, sharing, and handler context;
- physical storage ownership from CPU virtual mappings, DMA addresses, and
  IOMMU translations;
- coherent versus streaming mappings, device DMA masks, direction, cache
  ownership, scatter/gather, pinning, bounce behavior, and completion; and
- CPU-memory ordering from MMIO, DMA, and device-protocol ordering.

These cannot be represented by an integer IRQ and a generic pointer without
losing authority, address-space identity, or lifecycle guarantees.

## LK-DRIVER-PCI-VIRTIO-001 — Initial bus stack

PCI (`drivers/pci/`) owns configuration-space enumeration, BAR/resource
assignment, capability walking, DMA constraints, interrupt modes, error/reset,
power, hotplug, and driver binding. Virtio (`drivers/virtio/` plus transport
and functional drivers) negotiates feature bits and queue layout over a
transport. Virtio is not itself a discovery bus that replaces PCI in the
proposed VM profile.

The Topal split is a PCI function capability, a virtio transport session, one
negotiated device protocol, typed virtqueues, and functional publication. No
feature-dependent queue or configuration access is legal before negotiation;
reset/removal invalidates the session and every derived queue capability.

## LK-DRIVER-PCI-VIRTIO-002 — Modern block transport

The [Q35 manifest](../../labs/qemu/x86_64/manifest.json) selects
non-transitional PCI block devices. [VIRTIO 1.2](https://docs.oasis-open.org/virtio/virtio/v1.2/virtio-v1.2.html)
sections 4.1.2, 4.1.4 and 5 give vendor `0x1af4` and device
`0x1040 + 2` for this transport. That pair identifies the protocol.
The [board](../x86_64/platform-and-board.md#lk-x64-virtio-001--qualified-initial-virtual-device-set)
must still distinguish the root disk from the seed.

The [PCI header fields](https://github.com/torvalds/linux/blob/master/include/uapi/linux/pci_regs.h)
include a capability flag in status and a list pointer at byte
`0x34` for a normal function. Follow each link in list order.
The [virtio definitions](https://github.com/torvalds/linux/blob/master/include/uapi/linux/virtio_pci.h)
describe vendor capabilities for common registers, notification,
interrupt status, device registers and configuration access. The
last structure provides an access mechanism. Its mutable fields
cannot establish a BAR assignment. Use the first supported instance
of each required type. Ignore reserved types and BAR numbers and
allow extensions beyond the required prefix.

For the [split queue profile](../../design/root-block.md#tk-virtio-config-001),
the common prefix through the last queue address occupies 56 bytes.
The notification-data feature stays off. Under [VIRTIO 1.2 section 4.1.4](https://docs.oasis-open.org/virtio/virtio/v1.2/virtio-v1.2.html)
the two-byte notification starts at the reported queue offset times
the capability multiplier, relative to the selected notification
region. A zero multiplier shares the same location across queues.

## LK-DRIVER-PCI-VIRTIO-003 — PCI interrupt status

Reviewed for the Linux 7.2.9 baseline and the Q35 modern block
function. [VIRTIO 1.2 sections 4.1.4.5 and 4.1.5.3 through 4.1.5.5](https://docs.oasis-open.org/virtio/virtio/v1.2/virtio-v1.2.html)
define the one-byte ISR field at the start of capability type 3's
region. It may have an odd offset. Reading it acknowledges and
clears the status. With MSI-X disabled, bit zero indicates queue
activity and bit one indicates a configuration change. Both
can be set together. Preserve both before acting on either.
Inspect the queues for progress and recheck configuration when
indicated. An interrupt grants no buffer access.

[TK-DEC-781](../../design/root-block.md#tk-virtio-pci-001) handles
this INTx case. The [board description](../x86_64/platform-and-board.md#lk-x64-virtio-001--qualified-initial-virtual-device-set)
alone cannot determine the enabled mode. MSI-X queue interrupts
need a separate vector mapping and handling path. Revisit this
decision for additional queues, modes or status bits.

## LK-DRIVER-PCI-VIRTIO-004 — Stopping a live block queue

For the Linux 7.2.9 comparison and Q35 single-queue profile,
[VIRTIO 1.2 sections 2.4, 2.6.1, 3.3 and 4.1.4.3](https://docs.oasis-open.org/virtio/virtio/v1.2/virtio-v1.2.html)
distinguish device reset from optional individual queue reset.
The [selected features](../../design/root-block.md#tk-virtio-config-001)
exclude individual queue reset. A driver must stop a live queue before
removing exposed buffers. PCI device reset uses a zero write to the
common status byte. Wait for a zero readback. Clearing queue enable
is prohibited. A reset cannot establish whether an outstanding
request completed.

The [Topal teardown](../../design/root-block.md#tk-virtio-port-001)
also requires the owner to drain callbacks and DMA, settle the
request and account for each allocation. These are separate
[lifetime obligations](#lk-driver-management-001--managed-acquisition-and-teardown). Revisit this
choice for another transport, queue reset support or shared queues.

## LK-DRIVER-BLOCK-001 — Partition reads over modern virtio

Reviewed for Linux 7.2.9 and the [Step 3 devices](../x86_64/platform-and-board.md#lk-x64-virtio-001--qualified-initial-virtual-device-set).
The [VIRTIO 1.2 specification, sections 5.2.4 to 5.2.6](https://docs.oasis-open.org/virtio/virtio/v1.2/virtio-v1.2.html)
defines capacity and the read position in units of 512 bytes. A
negotiated block size does not change those units. The transfer length
is a multiple of 512 bytes. The device reports success, I/O error or
unsupported request in the final status byte (0, 1 or 2).

The Linux [block layer](https://github.com/gregkh/linux/blob/v7.2.9/block/blk-core.c#L599-L635)
checks the range within the partition before adding its start sector.
The [driver](https://github.com/gregkh/linux/blob/v7.2.9/drivers/block/virtio_blk.c#L234-L244)
uses the resulting disk position. [Queue limits](https://github.com/gregkh/linux/blob/v7.2.9/drivers/block/virtio_blk.c#L1170-L1213)
cover segment sizes and logical block size separately. Queue depth alone
does not determine the maximum transfer size. The [capacity and block
size fields](https://github.com/gregkh/linux/blob/v7.2.9/include/uapi/linux/virtio_blk.h#L60-L76)
belong to the device protocol. The partition location is a separate
discovery result.

For [Topal reads](../../design/root-block.md), recheck units, status
handling, queue restrictions and partition translation when the baseline
changes. These are storage dependencies for filesystem I/O. They do
not prescribe an application ABI for raw disk access.

## LK-DRIVER-BLOCK-002 — Read and identity messages

Reviewed for Linux 7.2.9 on the x86-64 Q35 modern block devices.
[VIRTIO 1.2 sections 2.7.8 and 5.2.6](https://docs.oasis-open.org/virtio/virtio/v1.2/virtio-v1.2.html)
define the split queue completion length and the block message.
The readable part starts with little-endian 32-bit type and reserved
words, followed by a little-endian 64-bit sector. A read uses type 0
and the [disk sector](#lk-driver-block-001--partition-reads-over-modern-virtio).
The writable part holds the data and one final status byte. On a
modern split queue only the reported prefix is available. If it ends
before the status, the driver has no usable status. The header does
not contribute to that length.

The [Linux submission path](https://github.com/gregkh/linux/blob/v7.2.9/drivers/block/virtio_blk.c#L130-L148)
keeps the completion association outside those bytes. Linux
[requests the identifier](https://github.com/gregkh/linux/blob/v7.2.9/drivers/block/virtio_blk.c#L759-L784)
separately. Type 8 takes sector zero and exactly 20 data bytes.
An ASCII identifier shorter than the field uses NUL padding. A
full-width identifier has no terminator.

[QEMU 10.2.2](../../labs/qemu/x86_64/manifest.json) can
[copy only through the first terminator](https://github.com/qemu/qemu/blob/v10.2.2/hw/block/virtio-blk.c#L825-L837)
while [counting the writable capacity](https://github.com/qemu/qemu/blob/v10.2.2/hw/block/virtio-blk.c#L749-L762)
in its [completion](https://github.com/qemu/qemu/blob/v10.2.2/hw/block/virtio-blk.c#L52-L62).
Initialize the entire identity field before use. Revisit padding,
length and status handling when changing the device model, queue
format or baseline. These are inputs to
[TK-VIRTIO-MESSAGE-001](../../design/root-block.md#tk-virtio-message-001)
and board selection, independent of application ABI.

## LK-DRIVER-BLOCK-003 — Negotiating a storage session

Reviewed against Linux 7.2.9 and the x86-64 Q35
[non-transitional PCI device](../../labs/qemu/x86_64/manifest.json).
[VIRTIO 1.2](https://docs.oasis-open.org/virtio/virtio/v1.2/virtio-v1.2.html)
sections 2.1, 2.2, 3.1 and 6 define status progression, feature
acceptance, modern version bit 32 and platform access bit 33.
The driver must confirm feature acceptance before proceeding with
setup. Queue use waits for driver readiness. The device identifier
for the block protocol is 2. Without multiqueue the request queue
has index zero.

[VIRTIO 1.2 sections 3.1 and 4.1.4.3](https://docs.oasis-open.org/virtio/virtio/v1.2/virtio-v1.2.html)
place the device feature selector and data at common offsets 0 and
4, and the driver selector and data at 8 and 12. Each is a 32-bit
little-endian field. Selector 0 addresses bits 0 through 31 and
selector 1 addresses bits 32 through 63. After reset, acknowledge
the device before claiming the driver. Write the chosen subset
before setting FEATURES_OK and read status again to confirm it.
The [Topal exchange](../../design/root-block.md#tk-virtio-config-001)
also checks intermediate status reads. Its two-word policy supports
the features listed above. Device reset, failure reporting and
exclusive access to the selectors belong to the owning provider.

Sections 2.5, 4.1.4 and 5.2.3 through 5.2.5 define the PCI
configuration generation and block layout. Read the generation
on both sides of the observations. Even the capacity alone can
span two accesses. The generation is an eight-bit consistency
indicator, separate from a driver session's lifetime.

For a running Q35 queue, [VIRTIO 1.2 sections 2.1, 2.5, 3.1 and 4.1.4.3](https://docs.oasis-open.org/virtio/virtio/v1.2/virtio-v1.2.html)
distinguish driver readiness from feature acceptance. The common
configuration has byte fields for status at 20 and generation at 21.
The 16-bit fields at 18, 22, 24, 28 and 30 give the queue count,
selector, size, enable state and notification offset respectively.
The selector determines which queue the following fields describe.
The [Topal running check](../../design/root-block.md#tk-virtio-config-001)
requires the original generation, the exact device words and status
15 on both sides as a conservative continuation policy.

During [initial discovery](../../design/root-block.md#tk-virtio-config-001)
the queue is still disabled. [VIRTIO 1.2 sections 4.1.4.3 and
4.1.5.1.3](https://docs.oasis-open.org/virtio/virtio/v1.2/virtio-v1.2.html)
describe queue selection and configuration. Select queue zero before
reading its size, enable state and notification offset. Reading back
the selector and checking status 11 on both sides are additional
checks in this profile. A generation change requires fresh observations
of all negotiated device fields, including both capacity halves.

[VIRTIO 1.2 sections 2.1, 3.1 and 4.1.4.3](https://docs.oasis-open.org/virtio/virtio/v1.2/virtio-v1.2.html)
require queue configuration before enablement. Setting DRIVER_OK
makes the configured queues live. The driver must withhold available
buffer notifications until then. The [Topal block policy](../../design/root-block.md#tk-virtio-config-001)
adds readbacks before admitting requests. A missing readback cannot
establish that a write had no effect. In particular a device could
already be live while the owner is still confirming readiness.

| Offset in device configuration | Little-endian value | Feature bit |
| ---: | --- | ---: |
| 0, 4 | Low and high halves of capacity in 512-byte sectors | Always |
| 8 | Byte ceiling for one segment | 1 |
| 12 | Maximum segments | 2 |
| 20 | Logical block size in bytes | 6 |

Section 2.7 bounds a split queue to a power of two through 32768
entries and limits a chain to 2³² bytes. The [Linux limits calculation](https://github.com/gregkh/linux/blob/v7.2.9/drivers/block/virtio_blk.c#L1182-L1213)
combines device and mapping limits, reserves space for the header
and status, and uses one data segment when the count is absent or
zero. [QEMU 10.2.2](https://github.com/qemu/qemu/blob/v10.2.2/hw/block/virtio-blk.c#L1057-L1088)
can derive the segment count from queue depth. Do not infer the
negotiated values from the board's queue size. These constraints
feed [TK-VIRTIO-CONFIG-001](../../design/root-block.md#tk-virtio-config-001)
and [block messages](#lk-driver-block-002--read-and-identity-messages).
Recheck status, layout and limits when the baseline, transport or
queue format changes.

## LK-DRIVER-BLOCK-004 — Associating split queue completions

Reviewed for Linux 7.2.9 and the [modern Q35 block device](../x86_64/platform-and-board.md#lk-x64-virtio-001--qualified-initial-virtual-device-set)
with a direct split queue. [VIRTIO 1.2](https://docs.oasis-open.org/virtio/virtio/v1.2/virtio-v1.2.html)
sections 2.7.6 through 2.7.8 and 2.7.13 through 2.7.14 distinguish
the available ring position, the used ring position and the head
of a descriptor chain. Both next-position counters start at zero
and wrap after 65535. The slot is the counter modulo queue depth.
An available entry cannot be withdrawn by moving the counter back.
The driver must tolerate a notification without any new used entry.

The device returns the chain head and written length. The
[Linux block completion path](https://github.com/gregkh/linux/blob/v7.2.9/drivers/block/virtio_blk.c#L329-L355)
obtains the associated request from the queue. The sector and
driver ticket are absent from the returned ring entry. The driver
needs its own association for as long as the chain is outstanding.
The index cannot distinguish two full laps of the same queue.
These observations constrain [TK-VIRTIO-PORT-001](../../design/root-block.md#tk-virtio-port-001)
above [queue configuration](#lk-driver-block-003--negotiating-a-storage-session)
and [block messages](#lk-driver-block-002--read-and-identity-messages).
Recheck the ordering and completion contract before negotiating
packed queues, in-order batching or a different transport.

## LK-DRIVER-BLOCK-005 — Split queue storage

For the modern split queue, [VIRTIO 1.2 sections 2.7 and 4.1.4](https://docs.oasis-open.org/virtio/virtio/v1.2/virtio-v1.2.html)
give three separately aligned parts. Count bytes using the selected
queue depth `N`, including both event fields in the reserved storage.
The [Q35 root device](../../labs/qemu/x86_64/manifest.json) uses 256 entries.

| Part | Bytes | Alignment in bytes | Q35 bytes |
| --- | ---: | ---: | ---: |
| Descriptor table | 16 × N | 16 | 4096 |
| Available ring | 6 + 2 × N | 2 | 518 |
| Used ring | 6 + 8 × N | 4 | 2054 |

These are storage requirements for the queue itself. A limit on
data segments in a single request cannot reduce them. Configure
the three references before enabling the queue. The provider owns
placement and alignment. Revisit these sizes for another queue
format or transport.

[VIRTIO 1.2 sections 4.1.4.3 and 4.1.4.9](https://docs.oasis-open.org/virtio/virtio/v1.2/virtio-v1.2.html)
place three 64-bit fields at common offsets 32, 40 and 48.
`queue_desc` refers to descriptors, `queue_driver` to the available
ring and `queue_device` to the used ring. The configuration access
window supports aligned transfers of one, two or four bytes.
The [provider contract](../../../spec/systems-profile.md#topal-systems-dma-publish-001--device-register-dma-references)
keeps any required low-to-high decomposition private. The
[block driver](../../design/root-block.md#tk-virtio-pci-001)
requires confirmation of one complete logical reference at a time.

## LK-DRIVER-BLOCK-006 — Direct descriptors

Reviewed for the modern split queue on the Linux 7.2.9 Q35 baseline.
[VIRTIO 1.2 sections 2.7.4, 2.7.5 and 2.7.13.1](https://docs.oasis-open.org/virtio/virtio/v1.2/virtio-v1.2.html)
define the device contract. In the [descriptor table](#lk-driver-block-005--split-queue-storage)
each 16-byte entry starts with an eight-byte device reference.
Little-endian fields at offsets 8, 12 and 14 give the 32-bit length,
16-bit flags and 16-bit index of the following entry. Flag bit zero
links the next entry and bit one makes this range device-writable.
Device-readable ranges precede writable ones. The chain must fit
the table and cover at most 2³² bytes in total.

[TK-DEC-763](../../design/root-block.md#tk-virtio-port-001) uses
consecutive entries for one [block message](#lk-driver-block-002--read-and-identity-messages)
and gives the reference field to the provider. This is a Topal
choice. Recheck the layout before adding indirect or packed chains.

## LK-DRIVER-BLOCK-007 — Split ring fields

Reviewed for the Q35 modern split queue on the Linux 7.2.9 baseline.
[VIRTIO 1.2 sections 2.7.6, 2.7.8, 2.7.13 and 2.7.14](https://docs.oasis-open.org/virtio/virtio/v1.2/virtio-v1.2.html)
place flags and index in two little-endian 16-bit fields at the
start of each ring. For slot `s`, the available head occupies two
bytes at `4 + 2s`. The used entry starts at `4 + 8s` and contains
two little-endian 32-bit fields, the chain head and written length.
The [positions](#lk-driver-block-004--associating-split-queue-completions)
advance independently of the size of each field.

The driver must make the descriptors and available head visible
before updating the available index. It must order that update
before checking notification suppression. A completion signal
alone cannot prove progress. Check the used index before relying
on the returned entry. [TK-DEC-764](../../design/root-block.md#tk-virtio-port-001)
keeps the two available writes separate. Revisit these rules for
packed queues or changes to notification negotiation.

## LK-DRIVER-BLOCK-008 — Available buffer notification

Reviewed for the Linux 7.2.9 baseline and the Q35 modern split
queue. [VIRTIO 1.2 sections 2.7.8, 2.7.10 and 2.7.13](https://docs.oasis-open.org/virtio/virtio/v1.2/virtio-v1.2.html)
put the device's suppression flags in the first two bytes of the
used ring. Initialize them to zero at allocation. With event index
unselected, order publication of the available index before
sampling those flags. Zero requires a notification. One advises
omitting it. The device may supply only those values.

[Sections 4.1.4.4 and 4.1.5.2](https://docs.oasis-open.org/virtio/virtio/v1.2/virtio-v1.2.html)
specify a 16-bit queue index at the queue's notification field
in the absence of both notification data features. For the
[selected profile](../../design/root-block.md#tk-virtio-config-001)
the value is zero. The [field displacement](#lk-driver-pci-virtio-002--modern-block-transport)
and the [available index](#lk-driver-block-007--split-ring-fields)
do not determine the written value.
Revisit [TK-DEC-776](../../design/root-block.md#tk-virtio-port-001)
when the negotiated features, queue format or transport change.

## LK-DRIVER-GPT-001 — Locating the root partition

Reviewed for Linux 7.2.9 with [EFI partition support](../../labs/qemu/x86_64/reference-kernel.config).
The [saved Linux inventories](../../labs/qemu/x86_64/results/verification.json)
show partitions 1, 14 and 15 and the distribution boot names a GUID
in `root=PARTUUID`. The reference boot requests `/dev/vda1`. These
observations motivate GPT support. They provide no partition bytes
or exact extent.

[UEFI 2.11, sections 5.2 and 5.3](https://uefi.org/specs/UEFI/2.11/05_GUID_Partition_Table_Format.html)
place a protective MBR at the start of the disk and the primary
header at logical block 1. The entry array has its own location.
Fields use little endian. For the [header and array checks](https://github.com/gregkh/linux/blob/v7.2.9/block/partitions/efi.c#L318-L420),
use [reflected CRC-32](https://github.com/gregkh/linux/blob/v7.2.9/block/partitions/efi.c#L105-L120)
with both complements. Zero the header checksum field for the
header calculation. Cover the declared entry bytes including empty
slots. Exclude padding beyond the array.

Linux [retains slot numbers](https://github.com/gregkh/linux/blob/v7.2.9/block/partitions/efi.c#L682-L702)
even when earlier slots are empty. Both endpoints belong to a
partition. Multiply the starting block and block count by the
logical block size divided by 512 to get [block layer sectors](#lk-driver-block-001--partition-reads-over-modern-virtio).
A protective record's [reported size may be stale](https://github.com/gregkh/linux/blob/v7.2.9/block/partitions/efi.c#L193-L212).
It cannot establish the partition extent.

When refreshing the [Topal reader](../../design/root-block.md#tk-gpt-read-001),
recheck protective and hybrid layouts, entry widths, slot limits,
logical sizes, resized media and [alternate selection](https://github.com/gregkh/linux/blob/v7.2.9/block/partitions/efi.c#L576-L633).
The primary path alone does not establish recovery support.

## LK-DRIVER-FUNCTIONAL-001 — Userspace-facing frameworks

Functional subsystems translate device completion into stable UAPI. Initial
implementation pressure comes from:

- TTY/serial: termios state, line disciplines, controlling terminals, job
  control, hangup, polling, and console paths;
- block: request queues, partitions, flush/FUA/discard, page-cache/filesystem
  interaction, device ioctls, and removal/error completion; and
- network: net-device lifecycle, queues/NAPI, packet ownership, addressing,
  namespaces, routing/filtering integration, socket readiness, and Netlink.

The framework boundary is therefore not only a driver callback interface. It
is where resource lifetimes and concurrency become externally visible Linux
protocols.

## Bus and functional framework families

The knowledge library will separately map at least:

| Family | Initial relevance |
| --- | --- |
| ACPI and firmware nodes | x86 board discovery and power/configuration |
| PCI/PCIe | QEMU device discovery, BARs, MSI/MSI-X, DMA |
| platform devices | non-discoverable and firmware-described devices |
| virtio over PCI | initial console/block/network/random devices |
| serial/TTY | boot console and interactive userspace |
| block and partitioning | root filesystem and container storage |
| network device/NAPI | sockets, container networking, QEMU host tests |
| input, graphics, sound, USB, SCSI, NVMe, HID, media, and others | complete UAPI target, later implementation increments |

Device Tree remains a required future data format and cross-architecture design
input, but it is not the primary firmware description for the initial x86 QEMU
board. DTS is compiled to a DTB outside the kernel; the kernel consumes the
validated flattened tree and bindings. See the Linux
[Device Tree usage model](https://docs.kernel.org/devicetree/usage-model.html)
and [the project Device Tree record](device-tree.md).

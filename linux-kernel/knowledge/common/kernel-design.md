# Linux kernel design map

## LK-CORE-001 — Subsystem decomposition

The Linux implementation is a modular monolithic kernel. Its important design
boundaries for this project are:

- architecture entry, CPU discovery, traps, interrupts, and context switching;
- initialization, configuration, firmware, and device discovery;
- physical and virtual memory, allocators, mappings, reclamation, faults, and
  user access;
- tasks, threads, scheduling classes, signals, timers, synchronization, and
  deferred work;
- VFS, page cache, block I/O, filesystems, namespaces, and pseudo-filesystems;
- networking, sockets, protocol stacks, routing, filtering, and network devices;
- credentials, capabilities, namespaces, cgroups, LSM, audit, seccomp, and BPF;
- driver core, buses, device classes, power management, DMA, IOMMU, and IRQs;
- tracing, perf, debugging, crash handling, and observability; and
- KVM, vhost, VFIO, and other virtualization facilities.

These are research partitions, not mandatory Topal modules. The future design
maps responsibilities, state, authority, effects, and protocols before choosing
implementation boundaries.

## LK-CORE-BOOT-001 — Staged initialization

Linux boot crosses machine-defined entry state, architecture setup, early
memory and console setup, interrupt/time initialization, allocator and scheduler
availability, subsystem initialization, device probing, root filesystem
selection, and the first userspace process. Dependencies currently expressed
through Linux init-call ordering must become explicit Topal construction and
capability dependencies.

The Topal kernel must state which operations are legal in each boot phase and
how capabilities are refined. A subsystem cannot acquire allocation,
scheduling, interrupt, device, or filesystem authority merely because a global
initialization function happened to run earlier.

## LK-CORE-MM-001 — Memory management

The required responsibilities include firmware memory discovery, reserved
ranges, page-frame ownership, bootstrap and steady-state allocation, kernel
virtual mappings, per-process address spaces, page faults, copy-on-write,
file-backed mappings, page cache interaction, reclaim, shared memory, locking,
DMA/IOMMU constraints, executable mappings, and validated user access.

Topal semantic values cannot substitute for page and mapping identities. The
design needs explicit physical, virtual, user, kernel, device, and DMA address
spaces; mapping lifetimes and permissions; translation invalidation; faultable
access; and ownership transfer.

## LK-CORE-SCHED-001 — Execution, interrupts, and scheduling

Linux combines process/thread state, per-CPU execution, preemption, interrupt
and exception contexts, kernel threads, scheduler classes, wait queues,
completion, work queues, timers, RCU, and several lock/atomic mechanisms.

Topal must model external interrupts and timing as declared observations while
retaining defined behavior. Kernel-safe concurrency cannot depend on the current
portable-source assumption that compiler synthesis alone hides every atomic or
lock. The design must resolve preemption points, interrupt context, scoped
masking, per-CPU state, blocking legality, ordering, progress, reclamation, and
the relationship between kernel scheduling and Topal tasks.

## LK-CORE-VFS-001 — VFS and filesystem model

Linux VFS presents shared concepts for superblocks, mounts, dentries, inodes,
open file descriptions, file descriptors, paths, credentials, caches, and
filesystem operations while permitting filesystem-specific semantics. The
Topal design should retain explicit identities and protocols rather than copy C
operation tables mechanically.

External compatibility is driven by path resolution, mount/name namespace
behavior, descriptor semantics, stat data, permissions, caching observations,
locking, notification, memory mapping, and filesystem-specific UAPI. Internal
objects may differ if those observations and resource guarantees remain equal.

## LK-CORE-EXT4-001 — Primary ext4 geometry

Reviewed for Linux 7.2.9. Both [reference lab inventories](../../labs/qemu/x86_64/results/verification.json)
identify the root mount as ext4 on `/dev/vda1`. Neither supplies the
partition's starting sector. The [default primary superblock](https://docs.kernel.org/filesystems/ext4/blockgroup.html)
occupies 1024 bytes starting 1024 bytes into the filesystem. Its
[fields](https://docs.kernel.org/filesystems/ext4/super.html) are
little-endian. The magic at byte 56 is 0xEF53. This signature alone
does not distinguish the ext family members or establish mountability.

Linux reads the [containing block](https://github.com/gregkh/linux/blob/v7.2.9/fs/ext4/super.c#L5137-L5187)
before deriving the filesystem block size. The [encoded fields](https://github.com/gregkh/linux/blob/v7.2.9/fs/ext4/ext4.h#L1363-L1435)
include a low block count and a high count used [only with the 64-bit feature](https://github.com/gregkh/linux/blob/v7.2.9/fs/ext4/ext4.h#L3461-L3469).
Check [revision and first inode](https://github.com/gregkh/linux/blob/v7.2.9/fs/ext4/super.c#L4562-L4578),
[descriptor and inode dimensions](https://github.com/gregkh/linux/blob/v7.2.9/fs/ext4/super.c#L5288-L5320),
[cluster consistency](https://github.com/gregkh/linux/blob/v7.2.9/fs/ext4/super.c#L4452-L4490)
and the [volume and group bounds](https://github.com/gregkh/linux/blob/v7.2.9/fs/ext4/super.c#L4842-L4891).
The block count can leave part of the partition unused. The last
group may be partial.

On updates compare these checks, feature masks, checksum rules and
superblock selection with the [Topal geometry reader](../../design/root-block.md#tk-ext4-primary-001).
The observation precedes any mount, journal operation or VFS publication.

## LK-CORE-EXT4-002 — Primary metadata checksum

Reviewed for Linux 7.2.9. The [superblock fields](https://docs.kernel.org/filesystems/ext4/super.html)
include the metadata checksum feature in the read-only compatibility
word (0x400), algorithm byte at 0x175, explicit seed at 0x270 and
little-endian checksum at 0x3FC. Algorithm 1 selects CRC-32C.
The [superblock calculation](https://github.com/gregkh/linux/blob/v7.2.9/fs/ext4/super.c#L289-L315)
uses the first 1020 bytes of this exact record, starting at all ones.
Those bytes [already include the UUID](https://docs.kernel.org/filesystems/ext4/checksums.html).
Do not include the stored checksum or prepend the UUID.

The [Linux primitive](https://github.com/gregkh/linux/blob/v7.2.9/include/linux/crc32.h#L61-L82)
processes the low bit first with reflected polynomial 0x82F63B78.
[ext4](https://github.com/gregkh/linux/blob/v7.2.9/fs/ext4/ext4.h#L2633-L2636)
uses the running value without a final complement. [Metadata initialization](https://github.com/gregkh/linux/blob/v7.2.9/fs/ext4/super.c#L4677-L4711)
distinguishes an unknown algorithm from a checksum mismatch. The seed
for subsequent checks comes from the explicit field with incompatibility
bit 0x2000, otherwise from a fresh CRC-32C of the 16 UUID bytes with
initial value 0xFFFFFFFF when metadata checksums are enabled.

Recheck [feature bits](https://github.com/gregkh/linux/blob/v7.2.9/fs/ext4/ext4.h#L2181-L2207),
coverage, order and seed selection together when updating the baseline.
See the [primary read decision](../../design/root-block.md#tk-ext4-checksum-001).
A matching checksum detects some accidental changes. It cannot establish
the origin of the contents or authorize their use.

## Mapping method

For each subsystem, the Step 2 design records:

1. externally observable Linux contracts;
2. Linux internal responsibilities and dependency relationships;
3. accidental implementation structure that need not survive;
4. proposed Topal values, resources, effects, interfaces, protocols, and
   implementation plans;
5. architecture- or board-qualified providers;
6. error, cancellation, interruption, and teardown behavior; and
7. differential, conformance, stress, and fault-injection evidence.

## LK-CORE-EXT4-003 — Group descriptor table

For Linux 7.2.9 the ordinary primary [table location](https://github.com/gregkh/linux/blob/v7.2.9/fs/ext4/super.c#L3552-L3566)
starts one filesystem block after the block holding the primary
superblock. [Group lookup](https://github.com/gregkh/linux/blob/v7.2.9/fs/ext4/balloc.c#L265-L309)
selects the descriptor block and then the record within that block.
Descriptors pack exactly into blocks. The contiguous rule need not
hold for [META_BG](https://github.com/gregkh/linux/blob/v7.2.9/fs/ext4/ext4.h#L2194-L2207)
(0x10 in the incompatibility word).

The [descriptor layout](https://docs.kernel.org/filesystems/ext4/group_descr.html)
places a little-endian 16-bit checksum at byte 30. With metadata
checksums, [the calculation](https://github.com/gregkh/linux/blob/v7.2.9/fs/ext4/super.c#L3246-L3271)
starts at the [metadata seed](#lk-core-ext4-002--primary-metadata-checksum).
Feed the four-byte little-endian group index, then the whole descriptor
with two zero octets in place of its checksum. Compare the low 16 bits.
Include the extension when present. The older CRC-16 mechanism has
different coverage.

When updating the baseline, recheck placement, [field widths](https://github.com/gregkh/linux/blob/v7.2.9/fs/ext4/ext4.h#L402-L427)
and both checksum algorithms before revising the
[reader](../../design/root-block.md#tk-ext4-descriptor-001).

## LK-CORE-EXT4-004 — Inode tables and root selection

Reviewed for Linux 7.2.9 with ordinary groups and metadata checksums.
The [superblock](https://docs.kernel.org/filesystems/ext4/super.html)
records the creator at byte 72 and the number of blocks reserved
for descriptor growth at byte 206. The [primary metadata span](https://github.com/gregkh/linux/blob/v7.2.9/fs/ext4/balloc.c#L923-L947)
includes those blocks after the descriptor table. Check the
[reservation limit](https://github.com/gregkh/linux/blob/v7.2.9/fs/ext4/super.c#L4824-L4829) of one quarter of the
block size in bytes.

The [group pointers](https://github.com/gregkh/linux/blob/v7.2.9/fs/ext4/super.c#L328-L350) for block bitmap, inode
bitmap and inode table occupy the first three little-endian words.
[Wide descriptors](https://docs.kernel.org/filesystems/ext4/group_descr.html)
add high words starting at byte 32. [Bounds](https://github.com/gregkh/linux/blob/v7.2.9/fs/ext4/super.c#L3309-L3426)
normally follow the group, clipped at the filesystem end. With
[flexible groups](https://github.com/gregkh/linux/blob/v7.2.9/fs/ext4/ext4.h#L2198-L2209) (0x200) these structures
can live in other groups. The [uninitialized flag](https://github.com/gregkh/linux/blob/v7.2.9/fs/ext4/ext4.h#L445-L449)
in the descriptor identifies an unused inode table and bitmap.
[Table size](https://github.com/gregkh/linux/blob/v7.2.9/fs/ext4/super.c#L5301-L5322) depends on the number of
inodes per block. [Addressing](https://github.com/gregkh/linux/blob/v7.2.9/fs/ext4/inode.c#L4892-L4914) uses inode
number minus one to find the group and the slot in its table.

For the [Linux creator](https://github.com/gregkh/linux/blob/v7.2.9/fs/ext4/ext4.h#L2130-L2135), the
[inode checksum](https://github.com/gregkh/linux/blob/v7.2.9/fs/ext4/inode.c#L60-L109) starts from the metadata
seed continued over the four-byte little-endian inode number and
generation. Check the [extension size and seed](https://github.com/gregkh/linux/blob/v7.2.9/fs/ext4/inode.c#L5379-L5406)
before interpreting optional fields. In a slot larger than 128 bytes,
the extension length at byte 128 must fit and be a multiple of four.
For the [on-disk fields](https://docs.kernel.org/filesystems/ext4/inodes.html),
zero the low checksum at 124 and the high half at 130 only when the
extension includes it. Include the whole slot. Compare just the low
half if the high field is absent. Bytes 130 and 131 in an extended
slot with zero extension length still participate as data.

The [root directory](https://docs.kernel.org/filesystems/ext4/special_inodes.html)
is inode 2. Linux checks [allocation](https://github.com/gregkh/linux/blob/v7.2.9/fs/ext4/inode.c#L5437-L5456),
[directory type, block count and size](https://github.com/gregkh/linux/blob/v7.2.9/fs/ext4/super.c#L5600-L5616).
The [directory size](https://github.com/gregkh/linux/blob/v7.2.9/fs/ext4/ext4.h#L3502-L3511) uses the high word
when large directories are enabled. The [block count](https://github.com/gregkh/linux/blob/v7.2.9/fs/ext4/inode.c#L5169-L5187)
can use 48 bits and filesystem-block units with huge files.
Recheck these field conditions, placement and checksum coverage
together when updating the baseline. See the [inode reader](../../design/root-block.md#tk-ext4-inode-001).

## LK-CORE-EXT4-005 — Inode allocation bitmap

Reviewed for Linux 7.2.9. The [group descriptor](https://docs.kernel.org/filesystems/ext4/group_descr.html)
records the inode bitmap block separately from the table and block
bitmap. The low checksum is at byte 26 and the high half, when present,
at byte 58. These fields are covered by the descriptor checksum.
The [bitmap calculation](https://github.com/gregkh/linux/blob/v7.2.9/fs/ext4/bitmap.c#L19-L41) uses the metadata
seed over the first `inodes_per_group / 8` whole bytes. The group number
is absent. A 32-byte descriptor carries only the low 16 bits.
[Verification](https://github.com/gregkh/linux/blob/v7.2.9/fs/ext4/ialloc.c#L81-L115) distinguishes a bad checksum
from an unused slot.

Each [bit](https://docs.kernel.org/filesystems/ext4/bitmaps.html)
describes the corresponding slot within that group. The [bit order](https://github.com/gregkh/linux/blob/v7.2.9/fs/ext4/ext4.h#L1331-L1337)
starts at the least significant bit of the first byte. For example,
the [orphan reader](https://github.com/gregkh/linux/blob/v7.2.9/fs/ext4/ialloc.c#L1386-L1401) subtracts one from an
inode number, selects the group and tests its bit. This is evidence
for numbering. It does not specify a required Linux root lookup
sequence. Recheck numbering, byte coverage and descriptor widths
when changing the baseline. See [Topal allocation checks](../../design/root-block.md#tk-ext4-allocation-001).

## LK-CORE-EXT4-006 — Extents and block allocation

Reviewed for Linux 7.2.9, ordinary block groups and metadata checksums.
The [inode block map](https://docs.kernel.org/filesystems/ext4/ifork.html)
occupies 60 bytes starting at byte 40. Check the [feature](https://github.com/gregkh/linux/blob/v7.2.9/fs/ext4/ext4.h#L2197-L2205)
and [inode flags](https://github.com/gregkh/linux/blob/v7.2.9/fs/ext4/ext4.h#L494-L512) before selecting its interpretation.
An [extent header](https://github.com/gregkh/linux/blob/v7.2.9/fs/ext4/ext4_extents.h#L33-L87) of 12 bytes leaves room
for up to four entries. Check the magic 0xF30A, count, capacity and
depth. Positive depth requires index traversal. Only a leaf carries
runs of data blocks. Its entries give the starting logical block,
encoded length and physical block in two parts (high 16 bits first,
then low 32 bits). Both parts use little-endian order.

[Length 32768](https://github.com/gregkh/linux/blob/v7.2.9/fs/ext4/ext4_extents.h#L133-L150) represents an initialized
run of that length. Larger encodings represent unwritten runs with
32768 subtracted. Check [all entries](https://github.com/gregkh/linux/blob/v7.2.9/fs/ext4/extents.c#L364-L427)
for zero length, wraparound, order, overlap and physical bounds.
[Header and node checks](https://github.com/gregkh/linux/blob/v7.2.9/fs/ext4/extents.c#L455-L502) distinguish the inode
root from separately checksummed nodes. A hole and an unwritten extent
supply no initialized storage for a directory read.

For an [index entry](https://docs.kernel.org/filesystems/ext4/ifork.html#extent-tree),
read the first logical block at byte 0 and the child block's low
32 bits at byte 4 and high 16 bits at byte 8. The last two bytes
are unused. Child keys increase strictly. In a nonempty external
node the [first key](https://github.com/gregkh/linux/blob/v7.2.9/fs/ext4/extents.c#L388-L453)
agrees with its parent. A positive-depth node must have children.
For filesystems using metadata checksums the [four-byte tail](https://github.com/gregkh/linux/blob/v7.2.9/fs/ext4/ext4_extents.h#L81-L97)
starts immediately after the declared capacity of the node, including
unused entry slots. [Extend the inode checksum seed](https://github.com/gregkh/linux/blob/v7.2.9/fs/ext4/extents.c#L48-L71)
with that prefix. Recheck the offsets, checksum features and parent
key constraints on a baseline change. Topal's [external reader](../../design/root-block.md#tk-ext4-external-tree-001)
additionally tracks physical exclusions across sibling subtrees.

Without bigalloc each [block bitmap bit](https://docs.kernel.org/filesystems/ext4/bitmaps.html)
represents one filesystem block relative to the group start. The
[descriptor](https://docs.kernel.org/filesystems/ext4/group_descr.html)
stores the bitmap block at offset 0 with the high word at 32 in wide
records. It stores the low checksum at byte 24 and the high half at
56 when present. [Coverage](https://github.com/gregkh/linux/blob/v7.2.9/fs/ext4/bitmap.c#L61-L84) starts with the
metadata seed and spans the group cluster count divided by eight.
[Padding](https://github.com/gregkh/linux/blob/v7.2.9/fs/ext4/balloc.c#L310-L324) beyond actual blocks must be set,
including in the final group. [Bitmap and table checks](https://github.com/gregkh/linux/blob/v7.2.9/fs/ext4/balloc.c#L344-L398)
depend on flexible group placement. Recheck all units, flags, checksum
coverage and the [mapping decision](../../design/root-block.md#tk-ext4-block-001)
when changing the baseline.

## LK-CORE-EXT4-018 — Group metadata placement

For the ordinary table format of the Linux 7.2.9 baseline, use the
[superblock feature words](https://docs.kernel.org/filesystems/ext4/super.html)
and the [group layout](https://docs.kernel.org/filesystems/ext4/blockgroup.html)
together. With read-only compatible bit 0 clear, each group starts
with a superblock and descriptors. With that bit set, use group zero,
group one and positive powers of 3, 5 or 7. Compatible bit 0x200
selects a different rule using explicit backup numbers.

Account for the [growth reservation](#lk-core-ext4-004--inode-tables-and-root-selection)
after the rounded descriptor table. With **incompatible** bit 0x200
the bitmaps or table of another group can occupy space here. A
descriptor still describes the allocation bitmap for its own group.
Recheck the three feature words, backup placement and group-relative
bit numbering when revisiting [Topal group coverage](../../design/root-block.md#tk-ext4-groups-001).

## LK-CORE-EXT4-007 — Linear directory blocks

Reviewed for Linux 7.2.9, with metadata checksums and the file type
feature. These records describe a storage format. The [directory
layout](https://docs.kernel.org/filesystems/ext4/directory.html)
differs from the records supplied to a Linux caller.

A [linear block](https://github.com/gregkh/linux/blob/v7.2.9/fs/ext4/ext4.h#L2478-L2510)
has little-endian inode numbers and record lengths. The file type
feature assigns one byte each to name length and type. Names are byte
sequences. The next record starts at the end of the declared stride,
including alignment and unused space. An inode of zero denotes an
unused slot in the ordinary sequence. A [typed tail](https://github.com/gregkh/linux/blob/v7.2.9/fs/ext4/ext4.h#L2532-L2560)
has a different purpose. The final 12 bytes of the block hold a zero
inode, length 12, an empty name length, marker 0xDE and a little-endian
checksum. The [verification](https://github.com/gregkh/linux/blob/v7.2.9/fs/ext4/namei.c#L336-L383)
uses the inode seed and every preceding byte in this block, including
padding. The entire tail is outside that calculation.

Check [encoded lengths](https://github.com/gregkh/linux/blob/v7.2.9/fs/ext4/ext4.h#L2562-L2596)
and [entry bounds](https://github.com/gregkh/linux/blob/v7.2.9/fs/ext4/dir.c#L79-L113)
before traversing. Zero and 65535 stand for a full block. Otherwise
the low two bits contribute the high two length bits. In this profile
a full block stride cannot leave room for the checksum. Entries must
be 4-byte aligned, fit their names and stay inside their block. Inode
numbers cannot exceed the filesystem's inode count.

Linux checks the [leading entries](https://github.com/gregkh/linux/blob/v7.2.9/fs/ext4/namei.c#L3080-L3109)
in their physical positions. The first names the directory itself.
The next names its parent. The Topal root check expects inode 2
in both positions. Repeated inode numbers for distinct ordinary
names can represent hard links.

[TK-EXT4-DIRECTORY-001](../../design/root-block.md#tk-ext4-directory-001)
limits these rules to plain leaves. Check the [file type and extra data features](https://github.com/gregkh/linux/blob/v7.2.9/fs/ext4/ext4.h#L2196-L2211)
and [inode flags](https://github.com/gregkh/linux/blob/v7.2.9/fs/ext4/ext4.h#L494-L512)
before interpreting records. Review indexed nodes, alternative
name representations and the VFS mapping separately. Recheck the
record, checksum and feature boundaries on baseline changes.

## LK-CORE-EXT4-008 — Linear directory iteration

Reviewed for Linux 7.2.9 and a stable directory of whole plain
[checksummed blocks](#lk-core-ext4-007--linear-directory-blocks).
Distinguish the format on disk from the choice of iterator. When the
[compatible directory index feature](https://github.com/gregkh/linux/blob/v7.2.9/fs/ext4/ext4.h#L2155-L2164)
is present, even a one-block directory without the inode index flag
can take the [hash path](https://github.com/gregkh/linux/blob/v7.2.9/fs/ext4/dir.c#L37-L55).
Keep [iterator selection and fallback](https://github.com/gregkh/linux/blob/v7.2.9/fs/ext4/dir.c#L147-L164)
separate from recognizing a plain block.

For a successful [linear pass](https://github.com/gregkh/linux/blob/v7.2.9/fs/ext4/dir.c#L275-L332),
the next live entry begins at the position passed to the
[directory callback](https://github.com/gregkh/linux/blob/v7.2.9/include/linux/fs.h#L3581-L3590).
The [native encoder](https://github.com/gregkh/linux/blob/v7.2.9/fs/readdir.c#L341-L374)
associates that position with the preceding entry. The
[last returned record](https://github.com/gregkh/linux/blob/v7.2.9/fs/readdir.c#L398-L412)
carries the stopping position. In an uninterrupted scan this is the
next active start or the directory length at EOF. Skip free slots and
checksum tails even across a block boundary. Applications must still
treat the [cookie as opaque](../x86_64/abi-and-entry.md#lk-x64-dirent-layout-001--native-directory-records).

The [ext4 hints](https://github.com/gregkh/linux/blob/v7.2.9/fs/ext4/ext4.h#L2549-L2558)
0 through 7 [map](https://github.com/gregkh/linux/blob/v7.2.9/fs/ext4/ext4.h#L3002-L3012)
to [directory types](https://github.com/gregkh/linux/blob/v7.2.9/include/linux/fs_dirent.h#L37-L44)
0, 8, 4, 2, 6, 1, 12 and 10 respectively. Unknown stays unknown.
Recheck these definitions, the iterator and both record writes on a
baseline change. [TK-EXT4-ITERATION-001](../../design/root-block.md#tk-ext4-iteration-001)
covers immutable linear results. Mutation, indexed order, signals,
partial copies and error recovery need separate observations.

## LK-CORE-EXT4-009 — Ordinary directory targets

Reviewed for Linux 7.2.9 on a stable plain directory. For an
[ordinary component](https://github.com/gregkh/linux/blob/v7.2.9/fs/ext4/namei.c#L1762-L1797),
a name can be absent, or it can refer to an invalid target. The two
cases have different consequences. A reference back to the directory
itself and a stale target are errors. Resolve `.` and `..` in the
path walker with the caller's root and mount context.

The [first ordinary number](https://github.com/gregkh/linux/blob/v7.2.9/fs/ext4/super.c#L4562-L4573)
is 11 at revision zero. Later revisions supply it at byte 84.
The [valid range](https://github.com/gregkh/linux/blob/v7.2.9/fs/ext4/ext4.h#L1910-L1915)
has a root exception. Ordinary [inode loading](https://github.com/gregkh/linux/blob/v7.2.9/fs/ext4/inode.c#L5326-L5337)
also excludes [special numbers](https://github.com/gregkh/linux/blob/v7.2.9/fs/ext4/ext4.h#L3202-L3211).
The [primary](https://docs.kernel.org/filesystems/ext4/super.html)
records the journal at 224, user and group quotas at 576 and 580,
project quota at 620 and the orphan file at 640. Each is a four-byte
little-endian number. The Topal reader also reserves a nonzero
journal number even when it lies above the ordinary threshold.

Use the [inode mode](https://github.com/gregkh/linux/blob/v7.2.9/include/uapi/linux/stat.h#L9-L16)
to identify the object. Preserve the directory hint separately.
Check [links](https://github.com/gregkh/linux/blob/v7.2.9/fs/ext4/inode.c#L5436-L5460)
outside orphan recovery. The [attribute inode flag](https://github.com/gregkh/linux/blob/v7.2.9/fs/ext4/ext4.h#L502-L507)
conflicts with [ordinary access](https://github.com/gregkh/linux/blob/v7.2.9/fs/ext4/inode.c#L5238-L5266).
The [upper size word](https://github.com/gregkh/linux/blob/v7.2.9/fs/ext4/ext4.h#L3502-L3512)
contributes for regular files or when the large-directory feature
is set. See the [inode layout](https://docs.kernel.org/filesystems/ext4/inodes.html).

[TK-EXT4-LOOKUP-001](../../design/root-block.md#tk-ext4-lookup-001)
checks target identity separately from data and access. Revisit
field offsets, reservation rules, mode and link semantics on a
baseline change. Other name encodings, mount traversal, recovery,
data validity and user-visible error mapping need separate review.

## LK-CORE-EXT4-010 — Regular file contents

Reviewed for Linux 7.2.9 and a stable regular file. A successful
[read](https://man7.org/linux/man-pages/man2/read.2.html) may be short.
At or past EOF the file supplies no bytes. The [file data path](https://github.com/gregkh/linux/blob/v7.2.9/mm/filemap.c#L2817-L2835)
limits the copy by both the request and current file size. Neither the
rest of a block nor an adjacent extent extends the file.

The [ext4 mapping classification](https://github.com/gregkh/linux/blob/v7.2.9/fs/ext4/inode.c#L3529-L3545)
distinguishes allocated unwritten storage from mapped data and holes.
[Reads of both holes and unwritten ranges](https://github.com/gregkh/linux/blob/v7.2.9/fs/iomap/direct-io.c#L632-L644)
supply [zero bytes](https://github.com/gregkh/linux/blob/v7.2.9/fs/iomap/direct-io.c#L590-L600) up to the
applicable boundary. A missing extent node, rejected bitmap or failed
transfer gives no evidence of a hole. Recheck
[inode representation flags](https://github.com/gregkh/linux/blob/v7.2.9/fs/ext4/ext4.h#L483-L512)
before interpreting a block as plain file data. Encrypted, compressed,
inline and verity-protected contents have additional requirements.

The [Topal provider](../../design/root-block.md#tk-ext4-file-001)
uses these byte semantics with the [existing extent format](#lk-core-ext4-006--extents-and-block-allocation).
It does not implement Linux direct I/O or its alignment contract.
Recheck EOF, zero-fill and representation rules when updating the
baseline. Concurrent updates and partial user copies remain separate.

## LK-CORE-EXT4-011 — Child directories

Reviewed for Linux 7.2.9 on a stable filesystem with
[linear directory blocks](#lk-core-ext4-007--linear-directory-blocks).
The [directory format](https://docs.kernel.org/filesystems/ext4/directory.html)
associates each name with an inode. When creating a block-backed
directory, Linux [passes the parent number](https://github.com/gregkh/linux/blob/v7.2.9/fs/ext4/namei.c#L2971-L2994)
and [writes the two leading entries](https://github.com/gregkh/linux/blob/v7.2.9/fs/ext4/namei.c#L2925-L2948).
The first names the new directory. The second names its parent.
The [empty directory check](https://github.com/gregkh/linux/blob/v7.2.9/fs/ext4/namei.c#L3080-L3109)
checks the self number and a nonzero parent. The [ordinary lookup](https://github.com/gregkh/linux/blob/v7.2.9/fs/ext4/namei.c#L1774-L1792)
rejects an entry pointing back to its containing directory.

For [Topal descent](../../design/root-block.md#tk-ext4-descent-001)
the retained lookup also identifies the expected parent. Check both
numbers against that traversal and keep every ancestor out of ordinary
descent. This is a consistency check for the stable Topal view.
Resolving a caller's `..` still requires its namespace and mount context.
Recheck directory initialization, lookup and [iteration](#lk-core-ext4-008--linear-directory-iteration)
on a baseline change.

## LK-CORE-EXT4-012 — Lookup and iteration

Reviewed against Linux 7.2.9 for ordinary names in a block-backed
[plain directory](https://docs.kernel.org/filesystems/ext4/directory.html).
For [name lookup](https://github.com/gregkh/linux/blob/v7.2.9/fs/ext4/namei.c#L1536-L1584)
the [index predicate](https://github.com/gregkh/linux/blob/v7.2.9/fs/ext4/ext4.h#L2616-L2617)
requires both the filesystem feature and the directory inode flag.
With the feature alone the plain [block search](https://github.com/gregkh/linux/blob/v7.2.9/fs/ext4/namei.c#L1611-L1644)
can still find a name. On that same filesystem the
[iterator](https://github.com/gregkh/linux/blob/v7.2.9/fs/ext4/dir.c#L37-L55)
can select hash order for a one-block directory without the flag.
Its [fallback rules](https://github.com/gregkh/linux/blob/v7.2.9/fs/ext4/dir.c#L147-L164)
are specific to iteration.

[Topal search](../../design/root-block.md#tk-ext4-search-001) checks
the whole plain directory for duplicates and consistency, even after
the requested entry. Linux can return a hit earlier. Keep this
difference explicit. Recheck both predicates and the checksum and
fallback paths when updating the baseline.

## LK-CORE-EXT4-019 — Indexed directory search

Reviewed for Linux 7.2.9 on ext4 with file types, directory
indexing, metadata checksums and ordinary byte names. The
[index flag](https://github.com/gregkh/linux/blob/v7.2.9/fs/ext4/ext4.h#L493-L498)
and the [feature](#lk-core-ext4-012--lookup-and-iteration)
distinguish an indexed inode from a plain one. The
[on-disk layout](https://docs.kernel.org/filesystems/ext4/directory.html)
puts both dot entries at the start of logical block zero.
The parent record extends to the end of the block. The index
information starts at byte 24 inside that space.

The [root shape and checksum](https://github.com/gregkh/linux/blob/v7.2.9/fs/ext4/namei.c#L414-L486)
are distinct from a [leaf](#lk-core-ext4-007--linear-directory-blocks).
With eight bytes of root information, the table starts at
byte 32. The first eight-byte slot holds capacity, count and
the first child. Both numbers include that slot. For a block
of size B, [capacity](https://github.com/gregkh/linux/blob/v7.2.9/fs/ext4/namei.c#L577-L586)
is (B − 40) / 8. Start CRC-32C with the directory inode seed.
Cover the prefix ending just past the used slots, then the
last eight bytes with only the checksum word zeroed. Omit
unused slots. The child numbers are [logical blocks](https://github.com/gregkh/linux/blob/v7.2.9/fs/ext4/namei.c#L537-L545)
in this directory. Depth zero points directly to leaves.

Linux [uses a name hash](https://github.com/gregkh/linux/blob/v7.2.9/fs/ext4/namei.c#L795-L904)
to choose a range. Later slots give lower bounds. The low bit
permits [continuation across leaves](https://github.com/gregkh/linux/blob/v7.2.9/fs/ext4/namei.c#L975-L1017)
when names share a hash. This internal routing does not supply
a Linux directory cookie. The [Topal index check](../../design/root-block.md#tk-ext4-directory-index-001)
requires complete coverage before walking leaves for one name.
Recheck flags, depth, range selection, continuation and checksum
coverage on a baseline change.

## LK-CORE-EXT4-020 — One interior directory level

Reviewed for Linux 7.2.9 with the same features as
[direct search](#lk-core-ext4-019--indexed-directory-search).
At depth one each root slot names an interior block. Its first
eight bytes mimic an empty entry covering the entire block.
The [layout guide](https://docs.kernel.org/filesystems/ext4/directory.html)
lists the first child at 0x0E. The pinned [node and slot layout](https://github.com/gregkh/linux/blob/v7.2.9/fs/ext4/namei.c#L232-L269)
and [count offset](https://github.com/gregkh/linux/blob/v7.2.9/fs/ext4/namei.c#L414-L452)
place it at 0x0C, after two 16-bit fields at offset eight.
The next boundary starts at 0x10. The full-block record uses
[65535 for 64 KiB](https://github.com/gregkh/linux/blob/v7.2.9/fs/ext4/ext4.h#L2588-L2607)
when written. Topal requires this canonical encoding.

The [interior capacity](https://github.com/gregkh/linux/blob/v7.2.9/fs/ext4/namei.c#L588-L596)
is (B − 16) / 8 with metadata checksums. The checksum uses
the same seed and tail as the root, with the shorter header.
The first child inherits its parent's lower bound. Review the
header, pointer offsets, continuation boundaries and checksum
span together on a baseline change. Topal checks complete
coverage independently of Linux's choice of a candidate leaf.

## LK-CORE-EXT4-021 — Recovery indicators at root selection

Reviewed for Linux 7.2.9. The [superblock](https://docs.kernel.org/filesystems/ext4/super.html)
stores the filesystem state at byte 58, independently of the three
feature words at 92, 96 and 100. The [state bits](https://github.com/gregkh/linux/blob/v7.2.9/fs/ext4/ext4.h#L1235-L1238)
include clean unmount, detected errors and orphan recovery. The
[mount path](https://github.com/gregkh/linux/blob/v7.2.9/fs/ext4/super.c#L5496-L5519)
checks for a nonzero orphan list head at 232, the orphan-present
flag and the journal recovery flag. The [feature definitions](https://github.com/gregkh/linux/blob/v7.2.9/fs/ext4/ext4.h#L2156-L2211)
distinguish an orphan file (compatible 0x1000) from possible work
in that file (read-only compatible 0x10000). A filesystem with a
journal can likewise have its recovery bit clear.

Even a [read-only Linux mount](https://docs.kernel.org/admin-guide/ext4.html)
can replay a journal and write to storage. The [Topal reader](../../design/root-block.md#tk-ext4-root-prepare-001)
has no replay or repair path. Recheck these indicators, the
[journal identity fields](https://github.com/gregkh/linux/blob/v7.2.9/fs/ext4/ext4.h#L1422-L1425)
and the supported feature set together on each baseline change.

## LK-CORE-EXT4-013 — Short symbolic links

Reviewed for Linux 7.2.9. The mode identifies a symbolic link. Its
[inode](https://docs.kernel.org/filesystems/ext4/inodes.html) can hold
the target in the [60 bytes at offset 40](https://docs.kernel.org/filesystems/ext4/ifork.html).
For an ordinary unencrypted short link, [creation](https://github.com/gregkh/linux/blob/v7.2.9/fs/ext4/namei.c#L3412-L3433)
clears the extent flag and writes the text and a terminating zero.
The recorded size excludes that zero. [Inode loading](https://github.com/gregkh/linux/blob/v7.2.9/fs/ext4/inode.c#L5597-L5639)
rejects append-only and immutable symbolic links. For a live short
link the first zero must follow exactly 1 through 59 target bytes.

Recheck [storage classification](https://github.com/gregkh/linux/blob/v7.2.9/fs/ext4/inode.c#L151-L164)
when widening the profile. External attributes can account for blocks.
The large attribute inode feature changes which test Linux uses.
Inline data and encrypted contents also need separate handling.
The [fields](https://github.com/gregkh/linux/blob/v7.2.9/fs/ext4/ext4.h#L803-L827)
and [flag mask](https://github.com/gregkh/linux/blob/v7.2.9/fs/ext4/ext4.h#L555-L575)
inform the narrower [Topal decoder](../../design/root-block.md#tk-ext4-link-001).
An unsupported representation cannot establish absence of a link.

For [readlink](../x86_64/abi-and-entry.md#lk-x64-readlink-001--link-read-arguments-and-results)
observe the final link itself. Keep relative names, slashes and arbitrary
nonzero bytes. Return at most the requested prefix without a terminator.
Following the text for another operation requires a separate path walk.

## LK-CORE-EXT4-014 — Sparse file positions

Reviewed for [Linux 7.2.9](../../baseline.md#lk-baseline-001--pinned-upstream-release)
on extent-mapped regular files. After [descriptor and selector
admission](../x86_64/abi-and-entry.md#lk-x64-lseek-001--dense-file-positions),
[ext4](https://github.com/gregkh/linux/blob/v7.2.9/fs/ext4/file.c#L953-L979)
uses an absolute signed start for [both searches](https://man7.org/linux/man-pages/man2/lseek.2.html).
On success the file description retains the returned position. A
failure preserves the old position.

| Start | [Data](https://github.com/gregkh/linux/blob/v7.2.9/fs/iomap/seek.c#L55-L100) | [Hole](https://github.com/gregkh/linux/blob/v7.2.9/fs/iomap/seek.c#L9-L53) |
| --- | --- | --- |
| Negative, at EOF or beyond | `ENXIO` | `ENXIO` |
| In data | Start itself | First following hole, or EOF |
| In a hole | First following data, or `ENXIO` | Start itself |

Use the [mapping class](https://github.com/gregkh/linux/blob/v7.2.9/fs/ext4/inode.c#L3529-L3545).
Stored zeros can be data. Physical discontinuity between logically
adjacent data runs creates no hole. For an unwritten mapping the
[iomap rules](https://docs.kernel.org/filesystems/iomap/operations.html#seek-data)
also consult cached file blocks. An up-to-date cached block can
count as data there. A read-only descriptor alone cannot settle this.

The [Topal provider](../../design/root-block.md#tk-ext4-data-ranges-001)
requires stable metadata and confirmation that no cached data needs
to augment the initialized runs. Recheck cache classification, EOF
and error behavior on a baseline update. This is separate from the
[byte values returned by a read](#lk-core-ext4-010--regular-file-contents).

## LK-CORE-EXT4-015 — Regular file attributes

Reviewed against [Linux 7.2.9](../../baseline.md#lk-baseline-001--pinned-upstream-release).
For a regular file, [generic attributes](https://github.com/gregkh/linux/blob/v7.2.9/fs/stat.c#L83-L108)
keep three independent quantities. The byte size can include holes,
the preferred I/O size follows the inode block size, and the allocated
count uses 512-byte units. An unwritten extent can contribute allocated
space even when a [data search](#lk-core-ext4-014--sparse-file-positions)
skips it.

* [Allocation](https://github.com/gregkh/linux/blob/v7.2.9/fs/ext4/inode.c#L5169-L5188)
  uses the low count alone unless the filesystem enables huge files.
  Then combine the high 16 bits with the low 32. Only a huge-file
  inode on that filesystem needs conversion from filesystem blocks.
  [Inline data and delayed allocation](https://github.com/gregkh/linux/blob/v7.2.9/fs/ext4/inode.c#L6319-L6351)
  can add to this count at observation time.
* The usual [Linux ownership fields](https://github.com/gregkh/linux/blob/v7.2.9/fs/ext4/inode.c#L5410-L5433)
  combine two halves each. Check the mount's UID handling, identity
  mappings and the caller's namespace before presenting these IDs.
* In the [inode layout](https://docs.kernel.org/filesystems/ext4/inodes.html)
  the order of the three base times differs from that of their extensions.
  [Decode](https://github.com/gregkh/linux/blob/v7.2.9/fs/ext4/ext4.h#L902-L912)
  signed low seconds before adding the two epoch bits. Each fitting
  extension supplies its own nanoseconds. For a larger inode with zero
  extra size, [Linux expands the effective size before decoding](https://github.com/gregkh/linux/blob/v7.2.9/fs/ext4/inode.c#L5539-L5555).

On a baseline refresh, recheck those additions, the timestamp fit
rules and the [native conversion](https://github.com/gregkh/linux/blob/v7.2.9/fs/stat.c#L472-L502)
before updating the [immutable owner](../../design/root-block.md#tk-ext4-file-stat-001).

## LK-CORE-EXT4-016 — Directory attributes

For [Linux 7.2.9](../../baseline.md#lk-baseline-001--pinned-upstream-release),
the [directory operations](https://github.com/gregkh/linux/blob/v7.2.9/fs/ext4/namei.c#L4224-L4239)
select [ext4_getattr](https://github.com/gregkh/linux/blob/v7.2.9/fs/ext4/inode.c#L6246-L6317).
For an ordinary directory use the [inode attributes](https://github.com/gregkh/linux/blob/v7.2.9/fs/stat.c#L83-L108)
including byte size, link count and allocated sectors. Counting names
in a directory listing would not supply these values. Keep the
[directory type bits](https://docs.kernel.org/filesystems/ext4/inodes.html)
separate from permissions. The [regular file adjustments](#lk-core-ext4-015--regular-file-attributes)
for pending allocation are specific to the file operation.

After [trailing slashes](https://man7.org/linux/man-pages/man7/path_resolution.7.html)
the [last component](https://github.com/gregkh/linux/blob/v7.2.9/fs/namei.c#L2779-L2789)
requires [directory resolution](https://github.com/gregkh/linux/blob/v7.2.9/fs/namei.c#L2819-L2826).
Recheck those rules and the selected inode operation on a baseline
refresh. A remaining component, even a dot, requires further resolution.

## LK-CORE-EXT4-017 — Metadata of a short symbolic link

Reviewed for [Linux 7.2.9](../../baseline.md#lk-baseline-001--pinned-upstream-release).
For an ordinary unencrypted [short link](#lk-core-ext4-013--short-symbolic-links)
[inode loading](https://github.com/gregkh/linux/blob/v7.2.9/fs/ext4/inode.c#L5597-L5621)
selects the [fast symlink operations](https://github.com/gregkh/linux/blob/v7.2.9/fs/ext4/symlink.c#L131-L136).
Their [attribute operation](https://github.com/gregkh/linux/blob/v7.2.9/fs/ext4/inode.c#L6246-L6317)
uses the [inode fields](https://github.com/gregkh/linux/blob/v7.2.9/fs/stat.c#L83-L108).
The size counts the target bytes without the terminator. In the
supported form with no external attributes the allocation is zero.
Keep the inode's own type, mode, link count, ownership, block size
and timestamps even if the target is missing.

The [choice of final object](../x86_64/abi-and-entry.md#lk-x64-stat-link-001--link-and-target-observations)
distinguishes [`lstat` and `AT_SYMLINK_NOFOLLOW`](https://man7.org/linux/man-pages/man2/stat.2.html)
from following the target. An intermediate link or a [trailing
slash](https://github.com/gregkh/linux/blob/v7.2.9/fs/namei.c#L2779-L2789)
still requires traversal. Recheck the operation and allocation rules
before widening the [Topal observation](../../design/root-block.md#tk-ext4-stat-link-001)
to encrypted, block-backed or external-attribute cases.

## LK-CORE-VFS-002 — A relative link at open

Reviewed for Linux 7.2.9. For an ordinary existing file, the
[last component](https://github.com/gregkh/linux/blob/v7.2.9/fs/namei.c#L2104-L2127)
can send an [open](https://github.com/gregkh/linux/blob/v7.2.9/fs/namei.c#L4855-L4864)
back to pathname lookup. Follow a relative link from its containing
directory. A leading slash requires [root selection](https://github.com/gregkh/linux/blob/v7.2.9/fs/namei.c#L2023-L2086).
For example, resolving `bin/sh` with text `busybox` continues in
`bin`, even if the caller's working directory is elsewhere.
The [walk](https://docs.kernel.org/filesystems/path-lookup.html)
has one [shared count](https://github.com/gregkh/linux/blob/v7.2.9/fs/namei.c#L1979-L1985)
across expansions. Reaching a regular file after the last permitted
expansion can still succeed.

On baseline refresh recheck the [final flags and error precedence](../x86_64/abi-and-entry.md#lk-x64-open-link-001--opening-a-directory-link),
mount restrictions and follow permission before using this rule.
The [ext4 owner](../../design/root-block.md#tk-ext4-open-001) needs
both the containing directory and an independent decision for the
new object. Directory search, permission to follow a link and read
access to the destination are distinct obligations.

## LK-CORE-VFS-003 — Continuing a delegated pathname

Reviewed for Linux 7.2.9. An ordinary open resolves a path through
directories. The [component walk](https://github.com/gregkh/linux/blob/v7.2.9/fs/namei.c#L2578-L2676)
checks directory search permission before resolving the next name.
Repeated separators introduce no extra component. A non-directory
before another name fails with `ENOTDIR`. A trailing separator also
[requires a directory](https://github.com/gregkh/linux/blob/v7.2.9/fs/namei.c#L4524-L4547).
Processing a later dot or parent component cannot undo an earlier
lookup error.

The [choice to follow](https://github.com/gregkh/linux/blob/v7.2.9/fs/namei.c#L2097-L2127)
distinguishes an intermediate link from the [last name](../x86_64/abi-and-entry.md#lk-x64-open-link-001--opening-a-directory-link).
For a relative target continue at its parent with the replacement
text and then the original remainder. Preserve the final follow
choice for the remaining name and share the [expansion limit](#lk-core-vfs-002--a-relative-link-at-open).
Recheck search order, trailing slashes and [link handling](https://docs.kernel.org/filesystems/path-lookup.html)
when refreshing the baseline. The [Topal walk](../../design/root-block.md#tk-ext4-path-001)
uses immutable observations and a separate owner decision per step.

## LK-CORE-VFS-004 — An absolute target during open

For the ordinary Linux 7.2.9 open profile, a leading slash in
[symbolic link text](https://github.com/gregkh/linux/blob/v7.2.9/fs/namei.c#L2023-L2086)
restarts lookup at the [calling process's root](https://man7.org/linux/man-pages/man7/path_resolution.7.html).
That root can differ from both the containing filesystem's root and
the caller's working directory. Retain the unconsumed input after
the target. A target consisting only of slashes can select the root
itself. The [path walk](https://docs.kernel.org/filesystems/path-lookup.html)
continues with the same [link count](https://github.com/gregkh/linux/blob/v7.2.9/fs/namei.c#L1979-L1985).

For example, opening `/disk/bin/sh` with `bin` pointing to `/usr/bin`
resumes at `/usr/bin/sh`. The final follow choice applies to `sh`.
On refresh recheck root selection, [final flags](../x86_64/abi-and-entry.md#lk-x64-open-link-001--opening-a-directory-link)
and mount restrictions before widening the [Topal continuation](../../design/source-boot-open.md#tk-vfs-open-restart-001)
to scoped or restricted lookups.

## LK-CORE-VFS-005 — An absolute target during stat

Linux 7.2.9 uses the [lookup flags](https://github.com/gregkh/linux/blob/v7.2.9/fs/stat.c#L284-L294)
for [pathname metadata](https://man7.org/linux/man-pages/man2/stat.2.html).
When a traversed link starts with a slash, the [name walk](https://github.com/gregkh/linux/blob/v7.2.9/fs/namei.c#L2074-L2086)
returns to the [process root](https://man7.org/linux/man-pages/man7/path_resolution.7.html).
The [expansion count](https://github.com/gregkh/linux/blob/v7.2.9/fs/namei.c#L1979-L1985)
applies across that transition. For example, with `a` pointing to
`/usr/bin`, `lstat("/disk/a/sh")` must resolve `a` and preserve the
no-follow choice for `sh`. No open file description is needed.

On refresh, check final component flags, root selection, traversal
limits and trailing separators against the [Topal metadata walk](../../design/boot-stat.md#tk-vfs-stat-restart-001).


# Knowledge catalog

The catalog is the coverage index for the initial research. `mapped` identifies
the design boundary and source families; `source-indexed` adds reproducible
breadth over a stated source set; `reviewed` means the human-readable contract
in the linked record has been examined. None means implemented or qualified.

| Stable ID | Subject | Scope | Status | Record |
| --- | --- | --- | --- | --- |
| `LK-BASELINE-001` | pinned upstream | Linux 7.2.9 | reviewed | [baseline](../baseline.md) |
| `LK-SCOPE-001` | implementation architecture | x86-64 native | reviewed | [baseline](../baseline.md) |
| `LK-SCOPE-002` | public-interface completeness | x86-64 native | reviewed | [baseline](../baseline.md) |
| `LK-UAPI-001` | UAPI inventory boundary | common/x86-64 | source-indexed | [UAPI](common/linux-uapi.md), [coverage](../inventory/coverage.md) |
| `LK-UAPI-SYSCALL-001` | native syscall protocol ledger | x86-64 | source-indexed | [UAPI](common/linux-uapi.md), [inventory](../inventory/7.2.9/x86_64/syscalls.json) |
| `LK-UAPI-PROCESS-001` | process/ELF/signal ABI family | x86-64 | mapped | [UAPI](common/linux-uapi.md) |
| `LK-UAPI-FD-001` | file descriptor and VFS ABI | common/x86-64 | mapped | [UAPI](common/linux-uapi.md) |
| `LK-X64-INODE-MODE-001` | chmod-family source semantics | Linux 7.2.9/x86-64, existing root credential | source-indexed | [exact source hashes/facts](x86_64/inode-mode-research.json), [implementation design](../design/shared-inode-mode-actions.md); reference VM/error-order qualification remains |
| `LK-UAPI-NET-001` | socket and Netlink ABI | common/x86-64 | mapped | [UAPI](common/linux-uapi.md) |
| `LK-UAPI-DEVICE-001` | ioctl and device ABI | common/x86-64 | mapped | [UAPI](common/linux-uapi.md) |
| `LK-UAPI-PSEUDOFS-001` | proc/sys/dev/cgroup surfaces | common/x86-64 | mapped | [UAPI](common/linux-uapi.md) |
| `LK-PROC-ROOT-001` | procfs root entries, inodes and continuation positions | Linux 7.2.9 | reviewed | [procfs](common/procfs.md#lk-proc-root-001--enumerating-the-root) |
| `LK-PROC-ROOT-002` | procfs root attributes and process count | Linux 7.2.9 | reviewed | [procfs](common/procfs.md#lk-proc-root-002--root-attributes) |
| `LK-PROC-LINK-001` | calling task and executable link text | Linux 7.2.9 | reviewed | [procfs](common/procfs.md#lk-proc-link-001--links-for-the-calling-task) |
| `LK-PROC-IMAGE-001` | executable reference across fork and exec | Linux 7.2.9 | reviewed | [procfs](common/procfs.md#lk-proc-image-001--executable-lifetime) |
| `LK-PROC-AUXV-001` | auxiliary vector file, access, lengths and lifetime | Linux 7.2.9 | reviewed | [procfs](common/procfs.md#lk-proc-auxv-001--saved-auxiliary-vector) |
| `LK-UAPI-CONTAINER-001` | container prerequisites | common/x86-64 | mapped | [UAPI](common/linux-uapi.md) |
| `LK-UAPI-KVM-001` | KVM host API | x86-64 | mapped | [UAPI](common/linux-uapi.md) |
| `LK-CORE-001` | kernel subsystem decomposition | common | mapped | [kernel design](common/kernel-design.md) |
| `LK-CORE-BOOT-001` | staged initialization | x86-64 | mapped | [kernel design](common/kernel-design.md) |
| `LK-CORE-MM-001` | memory management | common/x86-64 | mapped | [kernel design](common/kernel-design.md) |
| `LK-CORE-SCHED-001` | execution and scheduling | common/x86-64 | mapped | [kernel design](common/kernel-design.md) |
| `LK-CORE-VFS-001` | VFS and filesystem model | common | mapped | [kernel design](common/kernel-design.md) |
| `LK-CORE-EXT4-001` | primary ext4 geometry | common | reviewed | [ext4](common/kernel-design.md#lk-core-ext4-001--primary-ext4-geometry) |
| `LK-CORE-EXT4-002` | primary checksum and metadata seed | common | reviewed | [checksum](common/kernel-design.md#lk-core-ext4-002--primary-metadata-checksum) |
| `LK-CORE-EXT4-003` | group descriptor location and checksum | common | reviewed | [group table](common/kernel-design.md#lk-core-ext4-003--group-descriptor-table) |
| `LK-CORE-EXT4-004` | inode placement, checksum and root identity | common | reviewed | [inodes](common/kernel-design.md#lk-core-ext4-004--inode-tables-and-root-selection) |
| `LK-CORE-EXT4-005` | inode allocation bitmap and integrity | common | reviewed | [inode bitmap](common/kernel-design.md#lk-core-ext4-005--inode-allocation-bitmap) |
| `LK-CORE-EXT4-006` | extent runs and block allocation | common | reviewed | [block mapping](common/kernel-design.md#lk-core-ext4-006--extents-and-block-allocation) |
| `LK-CORE-EXT4-007` | linear directory blocks, records and checksums | common | reviewed | [directory](common/kernel-design.md#lk-core-ext4-007--linear-directory-blocks) |
| `LK-CORE-EXT4-008` | linear iterator selection, positions and file type hints | common | reviewed | [iteration](common/kernel-design.md#lk-core-ext4-008--linear-directory-iteration) |
| `LK-CORE-EXT4-009` | ordinary name lookup and target inode identity | common | reviewed | [lookup](common/kernel-design.md#lk-core-ext4-009--ordinary-directory-targets) |
| `LK-CORE-EXT4-010` | regular file bytes, holes and EOF | common | reviewed | [contents](common/kernel-design.md#lk-core-ext4-010--regular-file-contents) |
| `LK-CORE-EXT4-011` | child directory identities and ordinary descent | common | reviewed | [children](common/kernel-design.md#lk-core-ext4-011--child-directories) |
| `LK-CORE-EXT4-012` | exact name lookup and hash iteration on a plain directory | common | reviewed | [lookup selection](common/kernel-design.md#lk-core-ext4-012--lookup-and-iteration) |
| `LK-CORE-EXT4-013` | unencrypted symbolic link text stored in the inode | common | reviewed | [short links](common/kernel-design.md#lk-core-ext4-013--short-symbolic-links) |
| `LK-CORE-EXT4-014` | data and hole searches on regular ext4 files | common | reviewed | [sparse positions](common/kernel-design.md#lk-core-ext4-014--sparse-file-positions) |
| `LK-CORE-EXT4-015` | regular file ownership, timestamps and allocated sectors | common | reviewed | [inode attributes](common/kernel-design.md#lk-core-ext4-015--regular-file-attributes) |
| `LK-DRIVER-CORE-001` | device/driver/bus/class model | common | reviewed | [drivers](common/driver-frameworks.md) |
| `LK-DRIVER-LIFECYCLE-001` | discovery, binding, removal, PM | common | reviewed | [drivers](common/driver-frameworks.md) |
| `LK-DRIVER-RESOURCE-001` | IRQ/MMIO/DMA/clock/resource services | common | reviewed | [drivers](common/driver-frameworks.md) |
| `LK-DRIVER-DEPENDENCY-001` | firmware nodes, links, deferred probe | common | reviewed | [drivers](common/driver-frameworks.md) |
| `LK-DRIVER-MANAGEMENT-001` | managed acquisition and teardown | common | reviewed | [drivers](common/driver-frameworks.md) |
| `LK-DRIVER-IRQ-DMA-001` | interrupt and DMA services | common | reviewed | [drivers](common/driver-frameworks.md) |
| `LK-DRIVER-PCI-VIRTIO-001` | PCI and virtio transport stack | common/x86-64 | reviewed | [drivers](common/driver-frameworks.md) |
| `LK-DRIVER-BLOCK-001` | partition reads and modern virtio sector units | common/x86-64 | reviewed | [block](common/driver-frameworks.md#lk-driver-block-001--partition-reads-over-modern-virtio) |
| `LK-DRIVER-BLOCK-002` | read and identity messages | common/x86-64 | reviewed | [messages](common/driver-frameworks.md#lk-driver-block-002--read-and-identity-messages) |
| `LK-DRIVER-BLOCK-003` | feature selection, configuration and queue readiness | common/x86-64 | reviewed | [session](common/driver-frameworks.md#lk-driver-block-003--negotiating-a-storage-session) |
| `LK-DRIVER-BLOCK-004` | split queue completion and request identity | common/x86-64 | reviewed | [completion](common/driver-frameworks.md#lk-driver-block-004--associating-split-queue-completions) |
| `LK-DRIVER-GPT-001` | protective MBR, primary GPT and partition selection | common/x86-64 | reviewed | [partition](common/driver-frameworks.md#lk-driver-gpt-001--locating-the-root-partition) |
| `LK-DRIVER-FUNCTIONAL-001` | TTY, block, and network frameworks | common | reviewed | [drivers](common/driver-frameworks.md) |
| `LK-DT-001` | DTS/DTB/runtime boundary | cross-architecture | source-indexed | [Device Tree](common/device-tree.md), [bindings](../inventory/7.2.9/x86_64/devicetree-bindings.json) |
| `LK-DT-002` | typed tree and reference model | cross-architecture | reviewed | [Device Tree](common/device-tree.md) |
| `LK-DT-003` | binding, population, lifecycle | cross-architecture | reviewed | [Device Tree](common/device-tree.md) |
| `LK-DT-004` | architecture relationship | cross-architecture | reviewed | [Device Tree](common/device-tree.md) |
| `LK-DT-005` | system tree link, directory names and binary property files | cross-architecture | reviewed | [Device Tree](common/device-tree.md#lk-dt-005--reading-the-system-tree-through-files) |
| `LK-DT-006` | raw boot tree file, checksum and access | cross-architecture | reviewed | [Device Tree](common/device-tree.md#lk-dt-006--raw-boot-tree-file) |
| `LK-DT-007` | procfs system tree link and traversal | cross-architecture | reviewed | [Device Tree](common/device-tree.md#lk-dt-007--the-procfs-system-tree-link) |
| `LK-X64-ABI-001` | native processor ABI | x86-64 | reviewed | [x86-64 ABI](x86_64/abi-and-entry.md) |
| `LK-X64-USER-MEMORY-001` | user-range, transfer and translation-permission boundary | Linux 7.2.9/x86-64 | source-indexed | [facts](x86_64/user-memory.md), [exact source identities](x86_64/user-memory-research.json), [owned-extent design](../design/owned-user-extents.md); native and complete syscall qualification remain |
| `LK-X64-SYSCALL-001` | syscall register/error contract | x86-64 | reviewed | [x86-64 ABI](x86_64/abi-and-entry.md) |
| `LK-X64-EXEC-001` | argument and environment vectors | Linux 7.2.9/x86-64 | reviewed | [vectors](x86_64/abi-and-entry.md#lk-x64-exec-001--argument-and-environment-vectors) |
| `LK-X64-EXEC-002` | copied executable name and AT_EXECFN | Linux 7.2.9/x86-64 | reviewed | [pathname](x86_64/abi-and-entry.md#lk-x64-exec-002--executable-pathname) |
| `LK-X64-EXEC-003` | ordinary vector copy order and stack-dependent limits | Linux 7.2.9/native x86-64 | reviewed | [input limits](x86_64/abi-and-entry.md#lk-x64-exec-003--ordinary-vector-copy-and-limits) |
| `LK-X64-ELF-001` | main ELF program table and interpreter name | Linux 7.2.9/x86-64 | reviewed | [Interpreter selection](x86_64/abi-and-entry.md#lk-x64-elf-001--selecting-an-elf-interpreter) |
| `LK-X64-ELF-002` | interpreter pathname and execution checks | Linux 7.2.9/x86-64 | reviewed | [Interpreter lookup](x86_64/abi-and-entry.md#lk-x64-elf-002--opening-the-selected-interpreter) |
| `LK-X64-ELF-003` | interpreter file lifetime and first read | Linux 7.2.9/x86-64 | reviewed | [Interpreter header](x86_64/abi-and-entry.md#lk-x64-elf-003--reading-the-interpreter-header) |
| `LK-X64-ELF-004` | interpreter format and program table read | Linux 7.2.9/x86-64 | reviewed | [Interpreter table](x86_64/abi-and-entry.md#lk-x64-elf-004--checking-the-interpreter-program-table) |
| `LK-X64-ELF-005` | main and interpreter program record roles | Linux 7.2.9/native x86-64 | reviewed | [Stack and architecture records](x86_64/abi-and-entry.md#lk-x64-elf-005--which-program-records-apply) |
| `LK-X64-ELF-006` | main prefix, file support and image types | Linux 7.2.9/native x86-64 | reviewed | [Format ordering](x86_64/abi-and-entry.md#lk-x64-elf-006--main-prefix-and-image-types) |
| `LK-X64-ELF-007` | file, memory and page spans before placement | Linux 7.2.9/native x86-64 | reviewed | [Load intervals](x86_64/abi-and-entry.md#lk-x64-elf-007--load-intervals-before-placement) |
| `LK-X64-ELF-008` | per-file displacement and entry roles | Linux 7.2.9/native x86-64 | reviewed | [Placement](x86_64/abi-and-entry.md#lk-x64-elf-008--placement-and-entry-roles) |
| `LK-X64-AUXV-001` | ELF auxiliary vector and referenced startup data | Linux 7.2.9/x86-64 | reviewed | [auxiliary vector](x86_64/abi-and-entry.md#lk-x64-auxv-001--elf-startup-information) |
| `LK-X64-AUXV-002` | ordinary ELF auxiliary entries and conditional groups | Linux 7.2.9/native x86-64 | reviewed | [Native pairs](x86_64/abi-and-entry.md#lk-x64-auxv-002--native-pair-order-and-conditions) |
| `LK-X64-STACK-001` | ordinary process entry, vector positions and payload alignment | Linux 7.2.9/native x86-64 | reviewed | [Startup layout](x86_64/abi-and-entry.md#lk-x64-stack-001--ordinary-process-entry) |
| `LK-X64-READLINK-001` | link read size, order and native result | Linux 7.2.9/x86-64 | reviewed | [link reads](x86_64/abi-and-entry.md#lk-x64-readlink-001--link-read-arguments-and-results) |
| `LK-X64-OPEN-LINK-001` | final link and directory checks for open | Linux 7.2.9/x86-64 | reviewed | [directory link](x86_64/abi-and-entry.md#lk-x64-open-link-001--opening-a-directory-link) |
| `LK-X64-STAT-ORDER-001` | stat pathname lookup before metadata copy | Linux 7.2.9/x86-64 | source-reviewed | [exact source identities and ordering](x86_64/newfstatat-research.json); runtime qualification remains separate |
| `LK-X64-STAT-LAYOUT-001` | native stat field offsets and widths | Linux 7.2.9/x86-64 | reviewed | [stat records](x86_64/abi-and-entry.md#lk-x64-stat-layout-001--native-stat-records) |
| `LK-X64-STAT-LINK-001` | link selection and mounted metadata | Linux 7.2.9/x86-64 | reviewed | [link and target observations](x86_64/abi-and-entry.md#lk-x64-stat-link-001--link-and-target-observations) |
| `LK-X64-STAT-DEVICE-001` | native device fields and ttyS0 identity | Linux 7.2.9/x86-64 | reviewed | [device numbers](x86_64/abi-and-entry.md#lk-x64-stat-device-001--native-special-device-identity) |
| `LK-X64-DIRENT-EOF-001`, `LK-X64-READ-RANGE-001` through `004` | directory record copy, EOF and four-level numeric read range | Linux 7.2.9/x86-64 | source-reviewed | [source identities and ordering](x86_64/file-transfer-research.json) |
| `LK-X64-READ-001` | read and pread64 position ownership and error order | Linux 7.2.9/x86-64 | reviewed | [read positions](x86_64/abi-and-entry.md#lk-x64-read-001--shared-and-positional-reads) |
| `LK-X64-LSEEK-001` | descriptor and mode ordering, dense file data and hole positions | Linux 7.2.9/x86-64 | reviewed | [file positions](x86_64/abi-and-entry.md#lk-x64-lseek-001--dense-file-positions) |
| `LK-X64-DIRECTORY-IO-001` | byte-read and enumeration error order, argument widths and position | Linux 7.2.9/x86-64 | reviewed | [directory operations](x86_64/abi-and-entry.md#lk-x64-directory-io-001--byte-reads-and-directory-iteration) |
| `LK-X64-CWD-001` | working directory selection, permission order and returned name length | Linux 7.2.9/x86-64 | reviewed | [working directory calls](x86_64/abi-and-entry.md#lk-x64-cwd-001--working-directory-calls) |
| `LK-X64-UNAME-001` | six system identity fields, native order and result | Linux 7.2.9/x86-64 | reviewed | [system identity](x86_64/abi-and-entry.md#lk-x64-uname-001--system-identity) |
| `LK-X64-DIRENT-LAYOUT-001` | native getdents64 field sizes, alignment and cookie interpretation | Linux 7.2.9/x86-64 | reviewed | [directory records](x86_64/abi-and-entry.md#lk-x64-dirent-layout-001--native-directory-records) |
| `LK-X64-CHDIR-PATH-001`, `LK-X64-SIGACTION-COPY-001`, `LK-X64-POLL-COPY-001`, `LK-X64-IOCTL-UNUSED-001` | shell pathname, signal action, poll record and unused terminal argument | Linux 7.2.9/x86-64 | source-reviewed | [source identities and ordering](x86_64/shell-io-research.json) |
| `LK-X64-PROCESS-001` | ELF/process/TLS contract | x86-64 | reviewed | [x86-64 ABI](x86_64/abi-and-entry.md) |
| `LK-X64-SIGNAL-001` | native signal/restart contract | x86-64 | reviewed | [x86-64 ABI](x86_64/abi-and-entry.md) |
| `LK-X64-DEBUG-001` | ptrace/regset/core contract | x86-64 | reviewed | [x86-64 ABI](x86_64/abi-and-entry.md) |
| `LK-X64-VDSO-001` | vDSO/vvar publication | x86-64 | source-indexed | [x86-64 ABI](x86_64/abi-and-entry.md), [inventory](../inventory/7.2.9/x86_64/vdso-symbols.json) |
| `LK-X64-BOOT-001` | boot and kernel entry | x86-64 | mapped | [x86-64 ABI](x86_64/abi-and-entry.md) |
| `LK-X64-TRAP-001` | exception/interrupt/syscall entry | x86-64 | mapped | [x86-64 ABI](x86_64/abi-and-entry.md) |
| `LK-X64-BOARD-001` | firmware and board discovery | x86-64 QEMU | reviewed | [platform](x86_64/platform-and-board.md) |
| `LK-X64-BOARD-002` | qualified-board manifest schema | x86-64 QEMU | reviewed | [platform](x86_64/platform-and-board.md) |
| `LK-X64-DISCOVERY-001` | discovery and authority order | x86-64 | reviewed | [platform](x86_64/platform-and-board.md) |
| `LK-X64-VIRTIO-001` | initial virtual devices | x86-64 QEMU | proposed | [platform](x86_64/platform-and-board.md) |
| `TK-ELEMENT-001` | kernel-element design rules | cross-architecture | proposed | [Topal elements](../design/topal-kernel-primitives.md) |
| `LK-X64-NAMESPACE-TRANSACTIONS-001` | rename/link adapters, shared names, temporary-link eligibility and metadata laws | x86-64 | source-indexed | [verified primary files](x86_64/namespace-transactions-research.json), [design](../design/shared-namespace-transactions.md) |

The broad UAPI boundary is source-indexed, but most semantic families remain
`mapped`. They advance only when their command/layout/state ledgers reconcile
the indexed source with the pinned reference VM and reviewed behavior.

# Native x86-64 ABI and kernel-entry map

## LK-X64-ABI-001 — Native processor and Linux userspace ABI

The native profile combines several separately versioned contracts:

- AMD64 instruction-set and system architecture;
- System V AMD64 processor ABI for ELF, data layout, calling conventions, TLS,
  unwind information, and process conventions;
- Linux x86-64 syscall entry/return convention and syscall table;
- Linux-native signal, ptrace, register-set, vDSO, and auxiliary-vector layouts;
  and
- Linux UAPI structures whose native layout depends on C type sizes or
  architecture headers.

Kernel-internal Topal calls need not use the System V ABI. Every userspace,
firmware, boot, debugger, or tool boundary must use its selected external ABI
through an explicit adapter. The primary processor-ABI source is the
[x86-64 psABI](https://gitlab.com/x86-psABIs/x86-64-ABI); Linux-specific facts
come from the pinned source and installed UAPI.

The pinned source locations that control this record are:

| Boundary | Linux 7.2.9 source |
| --- | --- |
| native syscall numbers | `arch/x86/entry/syscalls/syscall_64.tbl` |
| register argument mapping | `arch/x86/include/asm/syscall_wrapper.h` |
| entry/return frame | `arch/x86/entry/entry_64.S`, `arch/x86/entry/syscall_64.c` |
| saved register layout | `arch/x86/include/asm/ptrace.h`, `arch/x86/include/uapi/asm/ptrace-abi.h` |
| ELF and auxiliary vectors | `arch/x86/include/asm/elf.h`, `arch/x86/include/uapi/asm/auxvec.h`, `include/uapi/linux/auxvec.h` |
| signal/ucontext layouts | `arch/x86/include/uapi/asm/sigcontext.h`, `arch/x86/include/uapi/asm/ucontext.h`, `arch/x86/kernel/signal_64.c` |
| ptrace register sets | `arch/x86/kernel/ptrace.c`, `arch/x86/kernel/fpu/regset.c` |
| vDSO exports | `arch/x86/entry/vdso/vdso64/vdso64.lds.S` |

## LK-X64-SYSCALL-001 — Native syscall register contract

For native 64-bit `SYSCALL`, the number is in `rax`; arguments one through six
are in `rdi`, `rsi`, `rdx`, `r10`, `r8`, and `r9`. The result is returned in
`rax`. Linux uses negated errno values for failures; raw values from `-4095`
through `-1` are the error range (`include/linux/err.h`). `rcx` and `r11` are
consumed by the architectural entry/return mechanism, and userspace must treat
them as clobbered. This boundary is not the System V function-call register
sequence for the fourth argument.

The syscall table contains 385 native `common` or `64` rows. Rows without an
entry implementation remain indexed as reserved/unimplemented numbers rather
than disappearing. The [generated syscall inventory](../../inventory/7.2.9/x86_64/syscalls.json)
is the number/name/source index; each row still needs argument, state,
interruption, restart, privilege, configuration, and subordinate-protocol
records before qualification.

Entry constructs a complete kernel-owned context before ordinary Topal handler
code runs. Return may use a fast path only when the restored instruction
pointer, flags, segments, and tracing state satisfy its architectural
preconditions; otherwise the fully general interrupt return path is required.
This distinction belongs to verified backend lowering, not source-visible
assembly or a handler-selected instruction.

## LK-X64-STAT-LAYOUT-001 — Native stat records

The [pinned x86-64 header](newfstatat-research.json) at
`arch/x86/include/uapi/asm/stat.h` defines the native `struct stat`
used by `fstat` and `newfstatat`. The cached Linux 7.2.9 header matches
the recorded SHA-256. With [native LP64 widths](#lk-x64-abi-001--native-processor-and-linux-userspace-abi),
the little-endian record occupies 144 bytes. Offsets below are in bytes.

| Offset | Width per field | Meaning |
| --- | ---: | --- |
| 0, 8, 16 | 8 | Device, inode and link count |
| 24, 28, 32 | 4 | Mode including type, user ID and group ID |
| 36 | 4 | Padding |
| 40 | 8 | Device number for special files |
| 48, 56, 64 | 8 | Signed size, preferred I/O block size and allocated 512-byte blocks |
| 72, 80, 88, 96, 104, 112 | 8 | Access, modification and change time, each as seconds then nanoseconds |
| 120, 128, 136 | 8 | Reserved words |

This reviewed layout excludes x32, i386 and `statx`. Allocation
accounting belongs to the filesystem. File size alone cannot determine
the number of allocated blocks for a sparse object. Follow the
[lookup and publication order](user-memory.md) separately. The
[boot record design](../../design/boot-stat.md) consumes these facts.

## LK-X64-STAT-LINK-001 — Link and target observations

The [Linux 7.2.9 inventory](../../inventory/7.2.9/x86_64/syscalls.json)
maps native `stat`, `lstat` and `newfstatat` to 4, 6 and 262.
The [first two calls](https://github.com/gregkh/linux/blob/v7.2.9/fs/stat.c#L505-L541)
use the [current directory](https://github.com/gregkh/linux/blob/v7.2.9/include/linux/fs.h#L3215-L3222)
with zero flags and `AT_SYMLINK_NOFOLLOW` respectively.
[ARM64](https://github.com/gregkh/linux/blob/v7.2.9/arch/arm64/tools/syscall_64.tbl#L102)
uses 79 for `newfstatat`. The portable operation needs a base and
a choice about the final component. See also [stat(2)](https://man7.org/linux/man-pages/man2/stat.2.html).

For [flag admission](https://github.com/gregkh/linux/blob/v7.2.9/fs/stat.c#L341-L375)
preserve the empty-name shortcut before rejecting unknown flags on
the pathname route. [Bit 8](https://github.com/gregkh/linux/blob/v7.2.9/fs/stat.c#L284-L294)
suppresses following the last link. Intermediate links and a
[trailing slash](../common/device-tree.md#lk-dt-007--the-procfs-system-tree-link)
still require traversal. Exhaustion gives `ELOOP`. Selecting the link
itself can succeed here.

The [procfs entry](https://github.com/gregkh/linux/blob/v7.2.9/fs/proc/generic.c#L489-L510)
and [its inode](https://github.com/gregkh/linux/blob/v7.2.9/fs/proc/inode.c#L628-L654)
supply the identity and attributes of `/proc/device-tree` itself.
Expect mode `0120777`, one link and size 29. The owner initializes
timestamps and supplies an inode distinct in meaning from the target.
The [kernfs observation](https://github.com/gregkh/linux/blob/v7.2.9/fs/kernfs/inode.c#L158-L221)
for the target refreshes attributes and counts subdirectories for an
active directory. Keep filesystem allocation and ownership with the
selected owner.

The [native conversion](https://github.com/gregkh/linux/blob/v7.2.9/fs/stat.c#L466-L502)
copies [three times](https://github.com/gregkh/linux/blob/v7.2.9/include/linux/stat.h#L47-L49)
in access, modification and change order. Preserve the bits of the
[signed seconds](https://github.com/gregkh/linux/blob/v7.2.9/include/linux/time64.h#L8-L16)
and each nanosecond fraction in the [LP64 fields](https://github.com/gregkh/linux/blob/v7.2.9/arch/x86/include/uapi/asm/stat.h#L83-L111).
Check selection, owner semantics, field widths and padding again on
baseline changes. This excludes `statx` and compatibility ABIs.

## LK-X64-STAT-DEVICE-001 — Native special device identity

Reviewed for Linux 7.2.9 and native x86-64. The
[device registry](https://docs.kernel.org/admin-guide/devices.html)
assigns the first UART serial port `ttyS0` character major 4, minor 64.
The [native stat conversion](https://github.com/gregkh/linux/blob/v7.2.9/fs/stat.c#L436-L460)
uses the [device number encoding](https://github.com/gregkh/linux/blob/v7.2.9/include/linux/kdev_t.h#L37-L42)
for both device fields. In the low 32 bits the low eight bits of the
minor occupy bits 0–7, the major occupies bits 8–19 and the high twelve
bits of the minor occupy bits 20–31. The upper half of the LP64 field
is zero.

The [stat record](#lk-x64-stat-layout-001--native-stat-records) for
`ttyS0` therefore carries `0x0440` (1088) at offset 40. In little-endian
order the first two bytes are `40 04` in hexadecimal. `0x4400` would
denote major 68, minor zero. Offset zero identifies the containing
filesystem. Its value is a separate choice in the
[Topal console contract](../../design/initial-descriptor-fstat.md).

## LK-X64-READ-001 — Shared and positional reads

Reviewed for Linux 7.2.9 and native x86-64. [Read](https://github.com/gregkh/linux/blob/v7.2.9/fs/read_write.c#L705-L726)
looks up an unsigned 32-bit descriptor. A successful regular read
publishes the resulting position on the shared description.
[Pread64](https://github.com/gregkh/linux/blob/v7.2.9/fs/read_write.c#L753-L773)
first rejects a negative signed offset with `EINVAL`. Then a missing
descriptor gives `EBADF` and an endpoint without positional reads gives
`ESPIPE`. Its position belongs to the call.

The [read path](https://github.com/gregkh/linux/blob/v7.2.9/fs/read_write.c#L554-L582)
checks read authority before numerical range admission. The
[interval check](https://github.com/gregkh/linux/blob/v7.2.9/fs/read_write.c#L453-L480)
uses the full count before clipping. On a regular file with signed
positions an unrepresentable count or end gives `EINVAL`. The
[Topal profile](../../design/immutable-file-description.md#tk-x64-descriptor-read-001)
uses the variable-count check below. Its transfer quantum and complete
delivery rule are bounded profile choices.

The [pinned source record](file-transfer-research.json) traces the
variable-size [unsigned sum and wrap check](https://github.com/gregkh/linux/blob/v7.2.9/arch/x86/include/asm/uaccess_64.h#L98-L107)
to the [inclusive maximum](https://github.com/gregkh/linux/blob/v7.2.9/arch/x86/include/asm/uaccess_64.h#L55-L58)
set at [boot](https://github.com/gregkh/linux/blob/v7.2.9/arch/x86/kernel/cpu/common.c#L2642-L2650).
For [four-level paging](https://github.com/gregkh/linux/blob/v7.2.9/arch/x86/include/asm/page_64.h#L138-L149)
the maximum is 2^47 minus one 4096-byte page. A sum of 140737488351232
passes this arithmetic check. One more fails even when the file is
at EOF. Admission says nothing about mapping permissions. This rule
does not describe five-level paging or the constant-size shortcut.

## LK-X64-READLINK-001 — Link read arguments and results

Reviewed for native x86-64 on Linux 7.2.9. The pinned inventory records
[readlink](../../inventory/7.2.9/x86_64/syscalls.json#L94) at 89 and
[readlinkat](../../inventory/7.2.9/x86_64/syscalls.json#L272) at 267.
The [syscall definitions](https://github.com/gregkh/linux/blob/v7.2.9/fs/stat.c#L596-L605)
take a signed `int` buffer size at position three or four respectively.
The low 32 bits determine that value. The first call uses the current
directory. The second takes a signed `int` directory descriptor first.
An absolute pathname ignores the base. On [ARM64](https://github.com/gregkh/linux/blob/v7.2.9/arch/arm64/tools/syscall_64.tbl#L100)
`readlinkat` is 78. Keep syscall selection outside the portable walk.

For the [system tree link](../common/device-tree.md#lk-dt-007--the-procfs-system-tree-link),
check [size before name](https://github.com/gregkh/linux/blob/v7.2.9/fs/stat.c#L559-L594),
the resolved object, the access decision and then
[delivery](https://github.com/gregkh/linux/blob/v7.2.9/fs/namei.c#L6239-L6249).
The result counts the transferred bytes even when truncated. Report
the negative native error for a known failure. Use the
[base errors](https://github.com/gregkh/linux/blob/v7.2.9/include/uapi/asm-generic/errno-base.h#L6-L26)
and [extended errors](https://github.com/gregkh/linux/blob/v7.2.9/include/uapi/asm-generic/errno.h#L8-L21).
An empty name can refer to an open link through `readlinkat`. It needs a
separate descriptor check. Recheck both syscall rows, argument widths,
error order and empty-name handling on a baseline update. The
[Topal mapping](../../design/device-tree-files.md#tk-x64-readlink-001)
currently covers copied nonempty names in an immutable mount view.

## LK-X64-OPEN-LINK-001 — Opening a directory link

For Linux 7.2.9 native x86-64 `open` and `openat`, consider an existing
directory link such as [the system tree link](../common/device-tree.md#lk-dt-007--the-procfs-system-tree-link).
Assume successful prefix lookup, adequate permissions, ordinary access
modes, no creation and no `O_PATH`. The [flag conversion](https://github.com/gregkh/linux/blob/v7.2.9/fs/open.c#L1279-L1284)
sets the directory requirement independently of final link following.
`O_NOFOLLOW` leaves an intermediate link traversable, including before
a [trailing slash](https://github.com/gregkh/linux/blob/v7.2.9/fs/namei.c#L4524-L4547).
See also [open(2)](https://man7.org/linux/man-pages/man2/open.2.html).

| Last component with `O_NOFOLLOW` | Result |
| --- | --- |
| Link without a slash, `O_DIRECTORY` set | `ENOTDIR` |
| Link without a slash, no directory requirement | `ELOOP` |
| Link followed by a slash | Follow and require a directory |
| Ordinary object below the link | Check the object itself |

The [directory test](https://github.com/gregkh/linux/blob/v7.2.9/fs/namei.c#L4680-L4699)
precedes [the access check](https://github.com/gregkh/linux/blob/v7.2.9/fs/namei.c#L4236-L4254)
even for a write. Running out of [link traversals](../common/device-tree.md#lk-dt-007--the-procfs-system-tree-link)
during the walk also gives `ELOOP`. Recheck these stages, the
[flag bits](../../design/x86_64-immutable-open-flags.md#tk-x64-open-flags-001)
and [error numbers](https://github.com/gregkh/linux/blob/v7.2.9/include/uapi/asm-generic/errno.h#L8-L21)
when refreshing the baseline.

## LK-X64-DIRECTORY-IO-001 — Byte reads and directory iteration

Reviewed for native x86-64 on Linux 7.2.9. The [generic directory read](https://github.com/gregkh/linux/blob/v7.2.9/fs/libfs.c#L223-L233)
returns `EISDIR` even for count zero once the [read checks](#lk-x64-read-001--shared-and-positional-reads)
admit the request. This describes the generic read operation on a
directory supporting positional reads. Filesystem-specific operations
can differ.

[Getdents64](https://github.com/gregkh/linux/blob/v7.2.9/fs/readdir.c#L384-L415)
uses unsigned 32-bit descriptor and count arguments. A missing slot
gives `EBADF`. [Iteration](https://github.com/gregkh/linux/blob/v7.2.9/fs/readdir.c#L87-L114)
requires directory operations or returns `ENOTDIR`. It uses the shared
position. [Record production](https://github.com/gregkh/linux/blob/v7.2.9/fs/readdir.c#L341-L382)
checks space before writing a record. If the first record cannot fit,
the result is `EINVAL`. End of listing requires no destination access.
See the [layout](#lk-x64-dirent-layout-001--native-directory-records)
and the [limits on partial copies](../../design/reusable-readonly-namespace.md#resolution-and-operations).

## LK-X64-CWD-001 — Working directory calls

Reviewed against Linux 7.2.9 for native x86-64. The
[syscall table](https://github.com/gregkh/linux/blob/v7.2.9/arch/x86/entry/syscalls/syscall_64.tbl#L91-L93)
assigns 79 to `getcwd`, 80 to `chdir` and 81 to `fchdir`.

* [Chdir](https://github.com/gregkh/linux/blob/v7.2.9/fs/open.c#L550-L569)
  starts relative names at cwd, follows the final symbolic link and
  requires a directory. Permission on the resolved directory precedes
  replacement of cwd. For the [procfs link](../common/device-tree.md#lk-dt-007--the-procfs-system-tree-link),
  the [immutable mapping](../../design/source-namespace.md#tk-vfs-cwd-link-001)
  assumes a stable mount. Live revalidation remains open.
* [Fchdir](https://github.com/gregkh/linux/blob/v7.2.9/fs/open.c#L571-L586)
  takes an unsigned 32-bit descriptor. A missing slot gives `EBADF`.
  An object without directory lookup gives `ENOTDIR`. Check permission
  on the directory before committing it. This call has no `AT_FDCWD`
  shortcut and consumes no directory entries.
* [Getcwd](https://github.com/gregkh/linux/blob/v7.2.9/fs/d_path.c#L413-L449)
  takes an unsigned long size, 64 bits here. For a reachable, linked
  directory reconstruct the path from the current directory and root.
  The spelling used to enter through a link is irrelevant. Count the
  final zero. Check the [4096-byte path limit](https://github.com/gregkh/linux/blob/v7.2.9/include/uapi/linux/limits.h#L13)
  before size and size before delivery. The errors in order are
  [`ENAMETOOLONG`](https://github.com/gregkh/linux/blob/v7.2.9/include/uapi/asm-generic/errno.h#L8),
  [`ERANGE` and `EFAULT`](https://github.com/gregkh/linux/blob/v7.2.9/include/uapi/asm-generic/errno-base.h#L6-L38).
  The raw return value on success is the byte count. Allocation failures,
  unlinked directories and roots outside the visible tree remain outside
  this source comparison.

## LK-X64-PROCESS-ID-001 — Process, thread and parent observations

Reviewed against [Linux 7.2.9](../../baseline.md#lk-baseline-001--pinned-upstream-release)
for native x86-64. The [entry rule](https://github.com/gregkh/linux/blob/v7.2.9/arch/x86/entry/entry_64.S#L108-L109)
uses the low 32 bits of the syscall number as an `int`. The
[pinned table](../../inventory/7.2.9/x86_64/syscalls.json) and
[three definitions](https://github.com/gregkh/linux/blob/v7.2.9/kernel/sys.c#L943-L975)
give the following argument-free scalar observations.

| Number | Call | Result |
| --- | --- | --- |
| [39](https://github.com/gregkh/linux/blob/v7.2.9/arch/x86/entry/syscalls/syscall_64.tbl#L51) | `getpid` | The calling process's thread group ID |
| [110](https://github.com/gregkh/linux/blob/v7.2.9/arch/x86/entry/syscalls/syscall_64.tbl#L122) | `getppid` | The real parent's thread group ID as visible to the caller |
| [186](https://github.com/gregkh/linux/blob/v7.2.9/arch/x86/entry/syscalls/syscall_64.tbl#L198) | `gettid` | The calling thread's ID |

Use the [register contract](#lk-x64-syscall-001--native-syscall-register-contract).
No user buffer participates in these calls. In the [prepared Topal
profile](../../design/reusable-process-observations.md#tk-linux-process-observation-001),
each process has one thread, so the first and third results coincide.
Keep the operations distinct for later thread groups. The profile only
covers PID one and its single additional child. Namespace visibility
changes, reparenting and additional threads require separate evidence.

## LK-X64-WAIT4-001 — Waiting for a child

Reviewed for native x86-64 on [Linux 7.2.9](../../baseline.md#lk-baseline-001--pinned-upstream-release).
The [pinned table](../../inventory/7.2.9/x86_64/syscalls.json) assigns
[61](https://github.com/gregkh/linux/blob/v7.2.9/arch/x86/entry/syscalls/syscall_64.tbl#L73)
to `wait4`. In [argument order](#lk-x64-syscall-001--native-syscall-register-contract)
it takes a signed 32-bit selector, an optional status destination,
32-bit options and an optional usage destination. Both destinations are
full native words. See [argument handling and output](https://github.com/gregkh/linux/blob/v7.2.9/kernel/exit.c#L1781-L1848).

Positive selectors name a child. Zero selects the caller's process group
and −1 selects any child. Linux also handles other negative group selectors
and returns `ESRCH` for the most negative 32-bit integer. With
[`WNOHANG`](https://github.com/gregkh/linux/blob/v7.2.9/include/uapi/linux/wait.h#L5),
a matching child with no reportable event gives zero. With no eligible
child the [wait decision](https://github.com/gregkh/linux/blob/v7.2.9/kernel/exit.c#L1609-L1651)
gives `ECHILD`. A normal [exit](https://github.com/gregkh/linux/blob/v7.2.9/kernel/exit.c#L1063-L1066)
places its low byte in bits 8–15 of the status integer. Successful
collection returns the child PID.

**Compatibility limit.** For an ordinary exited child Linux can
[release the child](https://github.com/gregkh/linux/blob/v7.2.9/kernel/exit.c#L1233-L1249)
before the [status copy](https://github.com/gregkh/linux/blob/v7.2.9/kernel/exit.c#L1814-L1819)
reports `EFAULT`. The [Topal profile](../../design/serialized-static-process-children.md#tk-linux-child-wait-001)
requires retention for retry. Its selector, option and accounting
restrictions also limit compatibility. Compare these cases explicitly
when updating the baseline.

## LK-X64-UNAME-001 — System identity

Reviewed for native x86-64 on Linux 7.2.9. The [syscall table](https://github.com/gregkh/linux/blob/v7.2.9/arch/x86/entry/syscalls/syscall_64.tbl#L75)
selects `newuname` for call 63. Its one output argument receives
[`new_utsname`](https://github.com/gregkh/linux/blob/v7.2.9/include/uapi/linux/utsname.h#L15-L32).
The six consecutive character arrays start at offsets 0, 65, 130, 195,
260 and 325 for system name, node name, release, version, machine and
domain name. Each has room for 64 payload bytes and a terminator.
The older five-field layout is a different interface.

The [implementation](https://github.com/gregkh/linux/blob/v7.2.9/kernel/sys.c#L1351-L1366)
takes a snapshot of the current UTS view and copies all 390 bytes.
Success returns zero. Failure to copy or apply a compatibility override
returns `EFAULT`. This sequence alone gives no all-or-nothing guarantee.
The [prepared Topal profile](../../design/reusable-process-observations.md#tk-x64-utsname-001)
requires a complete destination check before publication and a fixed,
zero-padded guest view. Namespace mutation, release and machine
overrides and partial copies need separate comparisons.

## LK-X64-LSEEK-001 — Dense file positions

Reviewed for native x86-64 on Linux 7.2.9. The
[syscall and VFS entry](https://github.com/gregkh/linux/blob/v7.2.9/fs/read_write.c#L387-L415)
take an unsigned 32-bit descriptor, signed 64-bit offset and unsigned
32-bit selector. A missing descriptor yields `EBADF` even for a bad
selector. A selector outside the [five UAPI values](https://github.com/gregkh/linux/blob/v7.2.9/include/uapi/linux/fs.h#L52-L57)
yields `EINVAL` before dispatch. A live stream without seek support
yields `ESPIPE` for each valid selector.

The [generic dense file convention](https://github.com/gregkh/linux/blob/v7.2.9/fs/read_write.c#L122-L138)
allows every byte before EOF to count as data, including zero bytes.
For selectors 3 (`SEEK_DATA`) and 4 (`SEEK_HOLE`) the supplied offset
is absolute. At a byte within the file the results are that offset and
the file length respectively. Negative offsets and offsets at or beyond
EOF yield `ENXIO` for both. The [interface description](https://man7.org/linux/man-pages/man2/lseek.2.html)
allows filesystems to report more detailed allocation information.
This convention applies to the [immutable member](../../design/immutable-file-description.md#tk-vfs-immutable-extent-001).

## LK-X64-DIRENT-LAYOUT-001 — Native directory records

Reviewed for Linux 7.2.9 and native x86-64. [Syscall 217](https://github.com/gregkh/linux/blob/v7.2.9/arch/x86/entry/syscalls/syscall_64.tbl#L229)
is `getdents64`. Each result record begins at an eight-byte boundary
relative to the start of the sequence. Multibyte fields are little-endian.

| Byte offset | Width | Application observation |
| ---: | ---: | --- |
| 0 | 8 | Unsigned inode number |
| 8 | 8 | Signed opaque continuation cookie |
| 16 | 2 | Unsigned complete record size in bytes |
| 18 | 1 | File type, including the possibility of unknown |
| 19 | Variable | Exact name bytes followed by a zero byte |

For a name of length `n`, round `20 + n` up to a multiple of eight.
Use this size to locate the next record. Keep the cookie independent
of both the byte position and the entry index. The last record in a
short result must carry the position at which to resume. Compare names
through their terminator. Do not rely on the contents of alignment padding.

The [userspace description](https://man7.org/linux/man-pages/man2/getdents.2.html)
gives the meaning of the fields. Check the [field widths](https://github.com/gregkh/linux/blob/v7.2.9/include/linux/dirent.h#L5-L11),
[name position](https://github.com/gregkh/linux/blob/v7.2.9/fs/readdir.c#L25),
[alignment and cookie publication](https://github.com/gregkh/linux/blob/v7.2.9/fs/readdir.c#L341-L415)
and [type codes](https://github.com/gregkh/linux/blob/v7.2.9/include/linux/fs_dirent.h#L34-L47)
together on a baseline update. For example, directory, regular file and
unknown use 4, 8 and 0 respectively.

This refines `LK-X64-SYSCALL-001` and the [copy and EOF records](file-transfer-research.json).
The [Topal adapter](../../design/x86_64-directory-records.md) maps metadata
to bytes. Filesystem ordering, object identity, access, partial transfers
and descriptor behavior belong to [the VFS](../common/kernel-design.md#lk-core-vfs-001--vfs-and-filesystem-model).
This record excludes legacy `getdents`, x32 and compatibility mode.

## LK-X64-EXEC-001 — Argument and environment vectors

Reviewed against [Linux 7.2.9](../../baseline.md#lk-baseline-001--pinned-upstream-release)
for native x86-64. The [pinned table](../../inventory/7.2.9/x86_64/syscalls.json)
selects [59](https://github.com/gregkh/linux/blob/v7.2.9/arch/x86/entry/syscalls/syscall_64.tbl#L71)
for [`execve`](https://github.com/gregkh/linux/blob/v7.2.9/fs/exec.c#L1965-L1973).
The [three arguments](#lk-x64-syscall-001--native-syscall-register-contract)
name the executable, the argument vector and the environment vector.
Each vector ends at a null pointer. An entry pointing to a single zero
byte represents one empty string.

Linux [counts entries](https://github.com/gregkh/linux/blob/v7.2.9/fs/exec.c#L331-L355)
before copying the strings. A null vector counts as zero. The
[copy sequence](https://github.com/gregkh/linux/blob/v7.2.9/fs/exec.c#L1855-L1896)
handles the environment strings before argument strings and inserts
an empty first argument when there were none. The [ELF startup tables](https://github.com/gregkh/linux/blob/v7.2.9/fs/binfmt_elf.c#L327-L358)
preserve the supplied order within each vector. The
[execution filename](https://github.com/gregkh/linux/blob/v7.2.9/fs/binfmt_elf.c#L276)
is independent of the caller's first argument.

The [Topal refinement](../../design/runtime-environments.md#tk-linux-exec-vectors-001)
requires at least one argument and admits an empty first string.
Its separate byte and count ceilings and its argument-first error order
are specific to this profile. In particular, do not infer Linux error
priority when both vectors have faults. Linux uses [stack-dependent limits](https://github.com/gregkh/linux/blob/v7.2.9/fs/exec.c#L403-L446).
Track these differences alongside the [process contract](#lk-x64-process-001--elf-initial-process-state-and-tls).

## LK-X64-EXEC-002 — Executable pathname

For [native execve](#lk-x64-exec-001--argument-and-environment-vectors)
in Linux 7.2.9, the [syscall entry](https://github.com/gregkh/linux/blob/v7.2.9/fs/exec.c#L1965-L1973)
obtains the filename independently of the vectors. The
[name copy](https://github.com/gregkh/linux/blob/v7.2.9/fs/namei.c#L180-L219)
can report a failed read or reject an empty name with `ENOENT`.
The [long copy](https://github.com/gregkh/linux/blob/v7.2.9/fs/namei.c#L161-L177)
bounds the search for the terminator by `PATH_MAX`.
See [execve errors](https://man7.org/linux/man-pages/man2/execve.2.html).

The [pathname bound](https://github.com/gregkh/linux/blob/v7.2.9/include/uapi/linux/limits.h#L13)
is 4096 bytes including the terminator. After copying the name,
the [common path](https://github.com/gregkh/linux/blob/v7.2.9/fs/exec.c#L1843-L1856)
can still return `EAGAIN` if a pending process limit check fails.
The [process limit recheck](https://github.com/gregkh/linux/blob/v7.2.9/fs/exec.c#L1837-L1853)
uses the task's pending flag. Without that flag, the count cannot
block this step. With it, a continuing excess leaves the check pending
and returns [error 11](https://github.com/gregkh/linux/blob/v7.2.9/include/uapi/asm-generic/errno-base.h#L15).
Otherwise the pending flag clears before opening the file. A later
open failure does not reinstate it. The [Topal admission](../../design/exec-input.md#tk-x64-exec-admission-001)
requires the accounting owner's answer for a pending check.

[Preparation](https://github.com/gregkh/linux/blob/v7.2.9/fs/exec.c#L1447-L1455)
[opens the file](https://github.com/gregkh/linux/blob/v7.2.9/fs/exec.c#L769-L805)
before counting argument slots. For ordinary `execve`, use the
[local search rules](#lk-x64-elf-002--opening-the-selected-interpreter)
including final link traversal and a separate execution decision.
The empty user name has already failed at copy time.

For an ordinary [current-directory request](https://github.com/gregkh/linux/blob/v7.2.9/fs/exec.c#L1465-L1474)
the kernel retains the submitted name. It [copies that string](https://github.com/gregkh/linux/blob/v7.2.9/fs/exec.c#L1869-L1874)
for [AT_EXECFN](https://man7.org/linux/man-pages/man3/getauxval.3.html),
which the [ELF handler](https://github.com/gregkh/linux/blob/v7.2.9/fs/binfmt_elf.c#L276)
includes in the auxiliary vector. The argument bytes, this spelling
and the [current file reference](../common/procfs.md#lk-proc-image-001--executable-lifetime)
have distinct sources.

The [bounded binding](../../design/runtime-environments.md#tk-linux-exec-name-001)
admits one spelling and searches only the first 256 bytes. Linux also
supports other files, aliases and relative names. The
[ordinary lookup](../../design/exec-input.md#tk-x64-exec-lookup-001)
keeps that spelling across link expansion. Recheck name copying,
lookup, failure order, executable identity and auxiliary data together
when refreshing the baseline.

## LK-X64-NPROC-001 — Process count on ordinary exec

Reviewed for Linux 7.2.9 with native x86-64 callers. The
[public limit](https://man7.org/linux/man-pages/man2/getrlimit.2.html)
counts threads for a real user. The [deferred exec error](https://man7.org/linux/man-pages/man2/execve.2.html)
can follow a change of real user. The [credential operation](https://github.com/gregkh/linux/blob/v7.2.9/kernel/sys.c#L536-L553)
can mark a task for recheck. The [exec path](https://github.com/gregkh/linux/blob/v7.2.9/fs/exec.c#L1837-L1853)
consumes that state after the [name copy](#lk-x64-exec-002--executable-pathname)
and before the open. It does not impose a new fork check on every
program replacement.

Linux identifies a [counter](https://github.com/gregkh/linux/blob/v7.2.9/kernel/ucount.c#L139-L145)
by user namespace and user. A [child namespace](https://github.com/gregkh/linux/blob/v7.2.9/kernel/user_namespace.c#L83-L97)
references its creator's account in the parent and [retains a ceiling](https://github.com/gregkh/linux/blob/v7.2.9/kernel/user_namespace.c#L133-L146).
The [creation policy](https://github.com/gregkh/linux/blob/v7.2.9/kernel/user_namespace.c#L63-L73)
can supply an unlimited value. [Charging a task](https://github.com/gregkh/linux/blob/v7.2.9/kernel/ucount.c#L247-L262)
affects the complete chain. The [exec comparison](https://github.com/gregkh/linux/blob/v7.2.9/kernel/ucount.c#L328-L341)
uses the task's current soft limit for the first account and the
preceding child's stored ceiling for each parent. Equal counts fit.
A negative signed count or a higher count indicates excess. The
[stored ceilings](https://github.com/gregkh/linux/blob/v7.2.9/include/linux/user_namespace.h#L158-L167)
and initial comparison saturate at the largest signed long.
Native [resource limits](https://github.com/gregkh/linux/blob/v7.2.9/include/uapi/asm-generic/resource.h#L26-L28)
use the [unsigned all-ones value](https://github.com/gregkh/linux/blob/v7.2.9/include/uapi/asm-generic/resource.h#L57-L59)
for infinity.

The [Topal accounting decision](../../design/process-count.md#tk-linux-process-count-001)
takes an ordered observation from the counter owner. Recheck account
selection, charging, widths, namespace creation and the point where
the pending flag changes together when updating the baseline.
The static stack limit query is a separate interface.

## LK-X64-EXEC-003 — Ordinary vector copy and limits

For ordinary native `execve` on Linux 7.2.9 with an MMU, the
[argument and environment limit](https://man7.org/linux/man-pages/man2/execve.2.html)
depends on the [soft stack limit](https://man7.org/linux/man-pages/man2/getrlimit.2.html).
Use the [pinned arithmetic](https://github.com/gregkh/linux/blob/v7.2.9/fs/exec.c#L403-L446)
and the [vector contract](#lk-x64-exec-001--argument-and-environment-vectors)
together.

1. [Count](https://github.com/gregkh/linux/blob/v7.2.9/fs/exec.c#L331-L355)
   arguments, then environment entries. Null vectors count as zero.
   Each permits up to [2147483647 strings](https://github.com/gregkh/linux/blob/v7.2.9/include/uapi/linux/binfmts.h#L12-L16).
2. Take a quarter of the soft stack limit, rounded down, with a
   [131072-byte floor](https://github.com/gregkh/linux/blob/v7.2.9/include/uapi/linux/limits.h#L8)
   and a ceiling of three quarters of [8 MiB](https://github.com/gregkh/linux/blob/v7.2.9/include/uapi/linux/resource.h#L64-L66).
   Deduct eight bytes per string, counting at least one argument.
   No space left after this deduction means `E2BIG`. Neither vector
   terminator is part of that deduction.
3. The [staging position](https://github.com/gregkh/linux/blob/v7.2.9/fs/exec.c#L374-L392)
   must cover the remaining allowance. Charge the [filename](#lk-x64-exec-002--executable-pathname)
   first, then [copy environment before arguments](https://github.com/gregkh/linux/blob/v7.2.9/fs/exec.c#L1855-L1896).
   Within a vector, visit the [last entry first](https://github.com/gregkh/linux/blob/v7.2.9/fs/exec.c#L453-L484).
   Charge one zero byte for an inserted empty first argument last.
4. Count every string terminator in the length. The
   [individual bound](https://github.com/gregkh/linux/blob/v7.2.9/fs/exec.c#L193-L196)
   is 32 pages, 131072 bytes here. An inaccessible slot or string can
   yield `EFAULT`. Excess count, length or total can yield `E2BIG`.
   Exactly consuming the remaining allowance is valid.

The [copy decision](../../design/exec-input.md) models stable reads.
Recheck the count, charge order, page size, pointer width and stack
resource limits when updating the baseline. This accounting precedes
[entry layout](#lk-x64-stack-001--ordinary-process-entry). The staging
position and final stack position need not agree.

## LK-X64-PROCESS-001 — ELF, initial process state, and TLS

The first profile accepts native little-endian `ELFCLASS64` objects with
`EM_X86_64`. Loading must validate program headers and ranges, map `PT_LOAD`
segments with Linux permissions and zero-fill behavior, honor `PT_INTERP` for
dynamic programs, implement PIE placement, and construct the initial stack
containing argument pointers, environment pointers, and the terminated
auxiliary-vector sequence. The selected page-size and randomization policies
are properties of the qualified machine/configuration and must be observed
differentially.

The auxiliary vector connects execution to credentials, page size, program
headers, entry address, random data, platform information, and the vDSO through
`AT_SYSINFO_EHDR`. Thread-local state is established and changed through the
native clone and `arch_prctl` contracts; `%fs`-base semantics must be preserved
without exposing a physical register as a general Topal language primitive.

## LK-X64-ELF-001 — Selecting an ELF interpreter

This refines [LK-X64-PROCESS-001](#lk-x64-process-001--elf-initial-process-state-and-tls)
for the main image on native x86-64 Linux 7.2.9. The [format check](https://github.com/gregkh/linux/blob/v7.2.9/fs/binfmt_elf.c#L855-L871)
considers both `ET_EXEC` and `ET_DYN`. The image type alone cannot
determine whether the program names an interpreter.

* The [table fields](https://github.com/gregkh/linux/blob/v7.2.9/include/uapi/linux/elf.h#L233-L247)
  give a file offset, entry width and count. The [table reader](https://github.com/gregkh/linux/blob/v7.2.9/fs/binfmt_elf.c#L520-L552)
  requires 56 bytes per [ELF64 entry](https://github.com/gregkh/linux/blob/v7.2.9/include/uapi/linux/elf.h#L268-L277)
  and 1 through 65,536 bytes in all. That permits 1 through 1,170 entries.
  A failed or short main table read leaves this handler at `ENOEXEC`.
* In each little-endian entry, the type occupies four bytes at offset
  zero. File offset and file size occupy eight bytes each at 8 and 32.
  The [first interpreter entry](https://github.com/gregkh/linux/blob/v7.2.9/Documentation/userspace-api/ELF.rst#L7-L20)
  in table order determines the name. The tag is [3](https://github.com/gregkh/linux/blob/v7.2.9/include/uapi/linux/elf.h#L31).
  There is no search for a better entry on failure. See the [Linux rule](https://docs.kernel.org/userspace-api/ELF.html#pt-interp)
  alongside the [generic ABI](https://gabi.xinuos.com/elf/07-pheader.html).
* The [name read](https://github.com/gregkh/linux/blob/v7.2.9/fs/binfmt_elf.c#L874-L935)
  requires 2 through [4,096 bytes](https://github.com/gregkh/linux/blob/v7.2.9/include/uapi/linux/limits.h#L13)
  including a final NUL. Invalid size or missing final NUL gives
  `ENOEXEC`. A [short read](https://github.com/gregkh/linux/blob/v7.2.9/fs/binfmt_elf.c#L480-L488)
  gives `EIO`. An underlying negative read error survives here.
  See [native error numbers](https://github.com/gregkh/linux/blob/v7.2.9/include/uapi/asm-generic/errno-base.h#L9-L12).
* [Interpreter lookup](https://github.com/gregkh/linux/blob/v7.2.9/fs/exec.c#L819-L823)
  uses the bytes [before the first NUL](https://github.com/gregkh/linux/blob/v7.2.9/fs/namei.c#L257-L290)
  and the current directory for a relative spelling. The name is
  independent of [the main execution name](#lk-x64-exec-002--executable-pathname).

When refreshing the baseline, recheck both read stages, entry order,
all widths and limits, string handling and the distinction between
handler failure and final executable selection. The [Topal decision](../../design/elf-interpreter.md)
ends before lookup.

## LK-X64-ELF-002 — Opening the selected interpreter

For native x86-64 on Linux 7.2.9 the [name selected from the main file](#lk-x64-elf-001--selecting-an-elf-interpreter)
goes to [open_exec](https://github.com/gregkh/linux/blob/v7.2.9/fs/exec.c#L769-L823).
The [open flags](https://github.com/gregkh/linux/blob/v7.2.9/fs/exec.c#L771-L790)
request execution and final link following. The following observations
assume stable ordinary files and directories.

* Start at the [process root or current directory](https://github.com/gregkh/linux/blob/v7.2.9/fs/namei.c#L2718-L2743).
  Check [search permission](https://github.com/gregkh/linux/blob/v7.2.9/fs/namei.c#L2597-L2609)
  before each component. A missing child gives `ENOENT`. A prefix
  that is a regular file gives [`ENOTDIR`](https://github.com/gregkh/linux/blob/v7.2.9/fs/namei.c#L2665-L2673).
  [Trailing slashes](https://github.com/gregkh/linux/blob/v7.2.9/fs/namei.c#L4539-L4546)
  also [require a directory](https://github.com/gregkh/linux/blob/v7.2.9/fs/namei.c#L4681-L4685).
* Resolve a relative link from the containing directory and an
  [absolute link from root](https://github.com/gregkh/linux/blob/v7.2.9/fs/namei.c#L2075-L2086).
  Continue with the remaining components in order. The
  [link count](https://github.com/gregkh/linux/blob/v7.2.9/fs/namei.c#L1979-L1983)
  permits [40](https://github.com/gregkh/linux/blob/v7.2.9/include/linux/namei.h#L14)
  follows across the lookup. The next one fails with `ELOOP`.
  See [pathname resolution](https://man7.org/linux/man-pages/man7/path_resolution.7.html).
* A selected directory gives [`EACCES`](https://github.com/gregkh/linux/blob/v7.2.9/fs/namei.c#L4247-L4275)
  for execution. A regular file still needs an executable mount,
  permission, successful open and [writer exclusion](https://github.com/gregkh/linux/blob/v7.2.9/fs/exec.c#L790-L805).
  Recheck [base](https://github.com/gregkh/linux/blob/v7.2.9/include/uapi/asm-generic/errno-base.h#L6-L24)
  and [additional](https://github.com/gregkh/linux/blob/v7.2.9/include/uapi/asm-generic/errno.h#L8-L21)
  error numbers when updating the baseline.

An empty prefix before the first NUL is a special case. The internal
[filename constructor](https://github.com/gregkh/linux/blob/v7.2.9/include/linux/fs.h#L2565)
[retains an empty string](https://github.com/gregkh/linux/blob/v7.2.9/fs/namei.c#L257-L290).
The [walk with no components](https://github.com/gregkh/linux/blob/v7.2.9/fs/namei.c#L2578-L2597)
and [last-component handling](https://github.com/gregkh/linux/blob/v7.2.9/fs/namei.c#L4560-L4576)
leave the starting directory selected. Under these assumptions the
[open check](https://github.com/gregkh/linux/blob/v7.2.9/fs/namei.c#L4697-L4700)
therefore gives `EACCES`. This is a source-derived expectation awaiting
a differential check. Keep it separate from an empty application
pathname passed to `execve`. The [Topal mapping](../../design/interpreter-lookup.md)
must preserve the main file's name and identity throughout.

## LK-X64-ELF-003 — Reading the interpreter header

On Linux 7.2.9, [opening the interpreter](#lk-x64-elf-002--opening-the-selected-interpreter)
gives the loader a separate file reference. Before consulting its
program table, the [loader reads one whole header from offset zero](https://github.com/gregkh/linux/blob/v7.2.9/fs/binfmt_elf.c#L907-L931).
For the [native x86-64 ABI](https://github.com/gregkh/linux/blob/v7.2.9/arch/x86/include/asm/elf.h#L67-L74)
the [header type](https://github.com/gregkh/linux/blob/v7.2.9/include/linux/elf.h#L50-L55)
has [64 bytes](https://github.com/gregkh/linux/blob/v7.2.9/include/uapi/linux/elf.h#L234-L249).
Use that fixed count even when the file is shorter. The contents of
the header cannot determine the size of this read.

A [short read](https://github.com/gregkh/linux/blob/v7.2.9/fs/binfmt_elf.c#L480-L489)
including EOF gives [`EIO`](https://github.com/gregkh/linux/blob/v7.2.9/include/uapi/asm-generic/errno-base.h#L9).
A reported I/O failure retains its own error. A complete header still
needs [format, architecture and program table checks](https://github.com/gregkh/linux/blob/v7.2.9/fs/binfmt_elf.c#L957-L972).
These can give [`ELIBBAD`](https://github.com/gregkh/linux/blob/v7.2.9/include/uapi/asm-generic/errno.h#L64).
See also [execve(2)](https://man7.org/linux/man-pages/man2/execve.2.html).

The interpreter reference and writer exclusion last beyond this
first read. Linux releases them on [failure](https://github.com/gregkh/linux/blob/v7.2.9/fs/binfmt_elf.c#L1386-L1392)
or [after using the interpreter](https://github.com/gregkh/linux/blob/v7.2.9/fs/binfmt_elf.c#L1254-L1276).
The [Topal design](../../design/interpreter-file.md) separates
retention and read completion from format acceptance and live policy.
Recheck read ordering, error precedence and both release paths when
updating the baseline.

## LK-X64-ELF-004 — Checking the interpreter program table

After the [first read](#lk-x64-elf-003--reading-the-interpreter-header),
Linux 7.2.9 processes [the main file's stack and architecture records](https://github.com/gregkh/linux/blob/v7.2.9/fs/binfmt_elf.c#L940-L956)
before [checking the interpreter and obtaining its table](https://github.com/gregkh/linux/blob/v7.2.9/fs/binfmt_elf.c#L957-L972).
On native x86-64, check the [four identification bytes](https://github.com/gregkh/linux/blob/v7.2.9/include/uapi/linux/elf.h#L362-L367)
and the [machine field](https://github.com/gregkh/linux/blob/v7.2.9/arch/x86/include/asm/elf.h#L142-L147)
against [62](https://github.com/gregkh/linux/blob/v7.2.9/include/uapi/linux/elf-em.h#L31).
The [default FDPIC predicate](https://github.com/gregkh/linux/blob/v7.2.9/fs/binfmt_elf.c#L66-L68)
adds no rejection on this target.

Read the [ELF64 fields](https://github.com/gregkh/linux/blob/v7.2.9/include/uapi/linux/elf.h#L234-L249)
for the file offset, entry width and count. The [same table limits](https://github.com/gregkh/linux/blob/v7.2.9/fs/binfmt_elf.c#L514-L550)
apply to both files. Each [native entry](https://github.com/gregkh/linux/blob/v7.2.9/include/uapi/linux/elf.h#L268-L277)
has 56 bytes. Require 1 through 1,170 entries. Failure of an
interpreter check or table acquisition at this stage yields
[`ELIBBAD`](https://github.com/gregkh/linux/blob/v7.2.9/include/uapi/asm-generic/errno.h#L64),
including a short table or an underlying read error. The corresponding
[main file failure](#lk-x64-elf-001--selecting-an-elf-interpreter)
has a different result.

A complete interpreter table still needs [architecture and property processing](https://github.com/gregkh/linux/blob/v7.2.9/fs/binfmt_elf.c#L974-L1010).
The [file type and mapping checks](https://github.com/gregkh/linux/blob/v7.2.9/fs/binfmt_elf.c#L657-L672)
also belong to later work. The [Topal mapping](../../design/interpreter-file.md#tk-x64-elf-interpreter-table-001)
keeps the original header and table together for these consumers.
Recheck ordering and the set of early rejections when changing ABI or
baseline.

## LK-X64-ELF-005 — Which program records apply

Linux 7.2.9 uses two different ordering rules for [ELF records](https://github.com/gregkh/linux/blob/v7.2.9/Documentation/userspace-api/ELF.rst#L16-L26).
The first interpreter entry supplies the name. The last stack entry
in the main file supplies its [stack flags](https://github.com/gregkh/linux/blob/v7.2.9/fs/binfmt_elf.c#L937-L956),
including entries after the name. The [interpreter pass](https://github.com/gregkh/linux/blob/v7.2.9/fs/binfmt_elf.c#L974-L991)
cannot override this choice. Check the [entry type](https://github.com/gregkh/linux/blob/v7.2.9/include/uapi/linux/elf.h#L36-L43)
and the [low flag bit](https://github.com/gregkh/linux/blob/v7.2.9/include/uapi/linux/elf.h#L255).
For native [x86-64 with NX](https://github.com/gregkh/linux/blob/v7.2.9/arch/x86/include/asm/elf.h#L261-L285)
an absent declaration does not make ordinary readable memory executable.
An explicit request for an executable stack is a separate case.

Two [configuration choices](https://github.com/gregkh/linux/blob/v7.2.9/fs/Kconfig.binfmt#L46-L56)
matter here. Reviewing the pinned Kconfig files shows no x86 selector
for `ARCH_BINFMT_ELF_STATE` or `ARCH_USE_GNU_PROPERTY`. The [default
architecture callbacks](https://github.com/gregkh/linux/blob/v7.2.9/fs/binfmt_elf.c#L555-L623)
succeed and the [property reader](https://github.com/gregkh/linux/blob/v7.2.9/fs/binfmt_elf.c#L775-L806)
returns before reading any note. This concerns the kernel ELF loader.
An application or dynamic linker can still consume the records.

The [documented fallback](https://github.com/gregkh/linux/blob/v7.2.9/Documentation/userspace-api/ELF.rst#L28-L34)
uses the main property's last occurrence when the interpreter has none.
The pinned [interpreter pass](https://github.com/gregkh/linux/blob/v7.2.9/fs/binfmt_elf.c#L974-L1008)
clears the previous choice before scanning the interpreter. This
difference has no effect on the native x86-64 kernel read above.
Reconcile it before qualifying a property-consuming target such as
[arm64](https://github.com/gregkh/linux/blob/v7.2.9/arch/arm64/Kconfig#L16-L67).
The [Topal decisions](../../design/program-records.md) retain both
tables and scope the callback behavior to the native x86-64 adapter.
Recheck selectors and loader ordering at a baseline change.

## LK-X64-ELF-006 — Main prefix and image types

Linux 7.2.9 [reads the prefix](https://github.com/gregkh/linux/blob/v7.2.9/fs/exec.c#L1646-L1656)
once at offset zero into a cleared [256-byte buffer](https://github.com/gregkh/linux/blob/v7.2.9/include/uapi/linux/binfmts.h#L19).
A short successful read leaves the suffix zero. A [read failure](https://github.com/gregkh/linux/blob/v7.2.9/fs/exec.c#L1697-L1728)
precedes the security check, which precedes format selection. A
handler can decline with `ENOEXEC` while another format is still
possible. A decision about this handler alone cannot settle `execve`.

For the [ordinary name](#lk-x64-exec-002--executable-pathname),
successful open and preparation precede [argument and environment
copying](https://github.com/gregkh/linux/blob/v7.2.9/fs/exec.c#L1851-L1898).
The [credential check](https://github.com/gregkh/linux/blob/v7.2.9/fs/exec.c#L1776-L1800)
then precedes [handler search](https://github.com/gregkh/linux/blob/v7.2.9/fs/exec.c#L1731-L1749).
This order matters even for a regular file of length zero. If opening
and preparation succeeded, an inaccessible argument slot can still
give [`EFAULT`](https://man7.org/linux/man-pages/man2/execve.2.html)
before any attempt to identify the format. A zero-byte prefix can
reach policy if copying and the intervening checks succeeded. See
the [main file handoff](../../design/exec-input.md#tk-x64-exec-open-001).

The [native ELF handler](https://github.com/gregkh/linux/blob/v7.2.9/fs/binfmt_elf.c#L855-L871)
checks the signature, [type 2 or 3](https://github.com/gregkh/linux/blob/v7.2.9/include/uapi/linux/elf.h#L74-L75),
[native machine](https://github.com/gregkh/linux/blob/v7.2.9/arch/x86/include/asm/elf.h#L142-L147)
and [file mapping support](https://github.com/gregkh/linux/blob/v7.2.9/include/linux/fs.h#L2042-L2053)
before reading the main table. Exactly one of the two supported
mapping hooks must be available. That file property cannot establish
a caller's rights. Arm64 has a [different machine predicate](https://github.com/gregkh/linux/blob/v7.2.9/arch/arm64/include/asm/elf.h#L97).

In [ELF64](https://github.com/gregkh/linux/blob/v7.2.9/include/uapi/linux/elf.h#L234-L249)
the type at 16 occupies two bytes. The unrelocated entry at 24 and
table offset at 32 occupy eight each. The native handler does not
test every [identification and version field](https://github.com/gregkh/linux/blob/v7.2.9/include/uapi/linux/elf.h#L356-L379).
Keep the supported [Topal profile](#lk-x64-process-001--elf-initial-process-state-and-tls)
separate from that initial decision.

For the interpreter the [early checks](https://github.com/gregkh/linux/blob/v7.2.9/fs/binfmt_elf.c#L957-L972)
precede its table read. The [type and mapping support](https://github.com/gregkh/linux/blob/v7.2.9/fs/binfmt_elf.c#L645-L673)
are checked [later](https://github.com/gregkh/linux/blob/v7.2.9/fs/binfmt_elf.c#L1245-L1269),
after [the transition](https://github.com/gregkh/linux/blob/v7.2.9/fs/binfmt_elf.c#L1008-L1015)
and main load processing. Do not turn that later failure into an
early table error. Recheck both orderings, helper predicates and
field widths on refresh. See the [Topal decisions](../../design/elf-files.md).

## LK-X64-ELF-007 — Load intervals before placement

For native x86-64 on Linux 7.2.9, the [ELF64 program table](https://github.com/gregkh/linux/blob/v7.2.9/include/uapi/linux/elf.h#L268-L277)
has 56-byte entries. For [type 1](https://github.com/gregkh/linux/blob/v7.2.9/include/uapi/linux/elf.h#L29)
read [flags](https://github.com/gregkh/linux/blob/v7.2.9/include/uapi/linux/elf.h#L253-L255)
at 4, file offset at 8, virtual start at 16, file and memory sizes
at 32 and 40, and alignment at 48. No physical location is required.
The [ELF ABI](https://gabi.xinuos.com/elf/07-pheader.html) orders loads
by virtual start. File bytes occupy the beginning of each interval.
The remaining memory bytes have value zero.

Linux [places file data](https://github.com/gregkh/linux/blob/v7.2.9/fs/binfmt_elf.c#L367-L385)
using the virtual start's in-page offset. [Zero file bytes](https://github.com/gregkh/linux/blob/v7.2.9/fs/binfmt_elf.c#L413-L461)
can still describe nonempty memory. The [span calculation](https://github.com/gregkh/linux/blob/v7.2.9/fs/binfmt_elf.c#L465-L479)
uses the lowest page start and highest memory end. The
[alignment calculation](https://github.com/gregkh/linux/blob/v7.2.9/fs/binfmt_elf.c#L491-L510)
ignores non-powers of two. [Native x86](https://github.com/gregkh/linux/blob/v7.2.9/arch/x86/include/asm/elf.h#L226)
uses 4096-byte execution pages. [Arm64 configuration](https://github.com/gregkh/linux/blob/v7.2.9/arch/arm64/Kconfig#L1419-L1443)
allows other page sizes.

The [main loop](https://github.com/gregkh/linux/blob/v7.2.9/fs/binfmt_elf.c#L1205-L1249)
records a translation whenever the first byte of the program table
lies in a load's file interval. The last match wins. The initial
[value is zero](https://github.com/gregkh/linux/blob/v7.2.9/fs/binfmt_elf.c#L834-L837).
The load displacement is applied later. This feeds
[the auxiliary vector](https://github.com/gregkh/linux/blob/v7.2.9/fs/binfmt_elf.c#L253-L260).
A first-byte match alone cannot prove the whole table is covered.

In both loops the file size cannot exceed memory size. The
[interpreter check](https://github.com/gregkh/linux/blob/v7.2.9/fs/binfmt_elf.c#L702-L717)
includes its placement adjustment. The [native task limit](https://github.com/gregkh/linux/blob/v7.2.9/arch/x86/include/asm/page_64_types.h#L51-L65)
is a target property. Check again after placement. The
[Topal calculations](../../design/elf-loads.md) impose additional
profile restrictions before any use. They do not predict Linux's
error order or mapping outcomes. Recheck field widths, alignment,
the table translation and both limits when changing the baseline.

## LK-X64-ELF-008 — Placement and entry roles

For native x86-64 on Linux 7.2.9, distinguish the first page
of a load from the [base address](https://gabi.xinuos.com/elf/07-pheader.html#base-address)
of the file. The displacement is the difference between the
actual first page and its declared page address. Each segment of
the same file moves by the same amount. The main executable and
the interpreter can have different displacements.

The [main file choice](https://github.com/gregkh/linux/blob/v7.2.9/fs/binfmt_elf.c#L1064-L1108)
keeps `ET_EXEC` at its declared addresses. For `ET_DYN`, an
[initial placement](https://github.com/gregkh/linux/blob/v7.2.9/fs/binfmt_elf.c#L1110-L1203)
depends on the interpreter, alignment, address selection and the
first mapping result. The [file mapping path](https://github.com/gregkh/linux/blob/v7.2.9/fs/binfmt_elf.c#L381-L400)
can temporarily require the entire span. Permanent load coverage
alone cannot establish that this step will succeed. The
[interpreter path](https://github.com/gregkh/linux/blob/v7.2.9/fs/binfmt_elf.c#L653-L720)
also derives its own displacement and checks final ranges.

The [entry choice](https://github.com/gregkh/linux/blob/v7.2.9/fs/binfmt_elf.c#L1245-L1297)
uses the adjusted interpreter entry when present and the adjusted
main entry otherwise. In both cases the [auxiliary vector](https://github.com/gregkh/linux/blob/v7.2.9/fs/binfmt_elf.c#L253-L260)
identifies the main `AT_ENTRY`, `AT_PHDR`, `AT_PHENT` and `AT_PHNUM`.
`AT_BASE` is the interpreter displacement, zero without an interpreter.
Recheck both roles, target page size, alignment and the initial span
reservation on a baseline change. The [Topal calculation](../../design/elf-placement.md)
checks proposed final positions. Choosing those positions and making
mappings are separate obligations.

## LK-X64-AUXV-001 — ELF startup information

For Linux 7.2.9 on native x86-64, the auxiliary vector follows the
[terminated argument and environment vectors](https://github.com/gregkh/linux/blob/v7.2.9/fs/binfmt_elf.c#L327-L362).
Each pair contains a [type number](https://github.com/gregkh/linux/blob/v7.2.9/include/uapi/linux/auxvec.h#L9-L38)
and a value, each one native word. A zero type marks the end. Values
can be zero on earlier records. Linux [clears the final pair](https://github.com/gregkh/linux/blob/v7.2.9/fs/binfmt_elf.c#L293-L300).

[Load and process entries](https://github.com/gregkh/linux/blob/v7.2.9/fs/binfmt_elf.c#L245-L291)
include page size, clock rate, entry and program header facts, credentials,
execution mode and machine features. Three values in the retained profile
refer to other startup data.

| Key | Object named by the value |
| --- | --- |
| `AT_EXECFN` | The [execution filename](#lk-x64-exec-002--executable-pathname), independently of the first argument |
| `AT_PLATFORM` | The [native platform](https://github.com/gregkh/linux/blob/v7.2.9/arch/x86/include/asm/elf.h#L219) string with its terminator |
| `AT_RANDOM` | [Sixteen newly supplied bytes](https://github.com/gregkh/linux/blob/v7.2.9/fs/binfmt_elf.c#L223-L230) |

Applications can query these entries through [getauxval](https://man7.org/linux/man-pages/man3/getauxval.3.html).
Key presence depends on the image, architecture and configuration.
For example, [additional x86 entries](https://github.com/gregkh/linux/blob/v7.2.9/arch/x86/include/asm/elf.h#L329-L335)
include the minimum signal stack size and, when enabled, the vDSO.
The [bounded Topal layout](../../design/runtime-environments.md#tk-x64-exec-auxiliary-001)
does not provide either. Its pair count and order are local choices.
When updating the baseline, recheck required and conditional tags,
word widths, pointer targets, payload lifetimes and termination.

## LK-X64-AUXV-002 — Native pair order and conditions

For the ordinary native x86-64 ELF path on Linux 7.2.9, the
[architecture entries](https://github.com/gregkh/linux/blob/v7.2.9/arch/x86/include/asm/elf.h#L329-L335)
come first. An enabled vDSO supplies [tag 33](https://github.com/gregkh/linux/blob/v7.2.9/arch/x86/include/uapi/asm/auxvec.h#L9-L12).
The minimum signal stack size follows with tag 51 even without
a vDSO. This [kernel requirement](https://docs.kernel.org/arch/x86/elf_auxvec.html)
depends on the machine. Native 64-bit applications do not get
the 32-bit `AT_SYSINFO` entry.

Read the [generic order](https://github.com/gregkh/linux/blob/v7.2.9/fs/binfmt_elf.c#L245-L298)
with the [tag numbers](https://github.com/gregkh/linux/blob/v7.2.9/include/uapi/linux/auxvec.h#L9-L42)
and [main and interpreter roles](#lk-x64-elf-008--placement-and-entry-roles).
Order is a baseline observation. Applications can look up entries
by type with [getauxval](https://man7.org/linux/man-pages/man3/getauxval.3.html).

| Group in order | Native values |
| --- | --- |
| Machine | First [feature mask](https://github.com/gregkh/linux/blob/v7.2.9/arch/x86/include/asm/elf.h#L236-L249), [page size](https://github.com/gregkh/linux/blob/v7.2.9/arch/x86/include/asm/elf.h#L219-L226), [accounting rate](https://github.com/gregkh/linux/blob/v7.2.9/include/asm-generic/param.h#L8-L10) of [100](https://github.com/gregkh/linux/blob/v7.2.9/include/uapi/asm-generic/param.h#L5-L7) |
| Files | Main table address, entry width, count, interpreter displacement, [preserve-argument-zero flag](https://github.com/gregkh/linux/blob/v7.2.9/include/uapi/linux/binfmts.h#L22-L23), main entry |
| Process | Real and effective user IDs, real and effective group IDs in the target user namespace, secure-execution indicator |
| Payloads and features | Random byte address, second feature mask, execution filename address and platform address |
| Conditional tail | Executable descriptor if supplied, then both restartable sequence entries if configured |
| End | Zero type and zero value |

The [interpreter displacement](https://github.com/gregkh/linux/blob/v7.2.9/fs/binfmt_elf.c#L684-L703)
is an unsigned native word. A downward shift has its value
modulo 2⁶⁴. Descriptor zero is distinct from an absent descriptor.
The [restartable sequence layout](https://github.com/gregkh/linux/blob/v7.2.9/include/uapi/linux/rseq.h#L175-L208)
puts the end marker at byte 33. The [allocation alignment](https://github.com/gregkh/linux/blob/v7.2.9/include/linux/rseq.h#L163-L173)
uses the [next power of two](https://github.com/gregkh/linux/blob/v7.2.9/include/linux/bitops.h#L216-L222),
64 bytes. These are specific to this revision. Native x86-64
defines two feature masks and no separate [base platform](https://github.com/gregkh/linux/blob/v7.2.9/fs/binfmt_elf.c#L155-L162).

The resulting vector contains 20 to 24 pairs including termination.
Recheck the architecture prefix, generic conditions, target word
width, mask definitions and restartable sequence structure when
changing the baseline. The [general Topal path](../../design/elf-auxiliary.md)
keeps the fixed nineteen-pair static qualification separate.

## LK-X64-STACK-001 — Ordinary process entry

For native x86-64 on Linux 7.2.9 the [execution copy](https://github.com/gregkh/linux/blob/v7.2.9/fs/exec.c#L1869-L1896)
places the filename above the environment strings and the argument
strings. The [vector rules](#lk-x64-exec-001--argument-and-environment-vectors)
apply after any empty argument insertion. Each string includes its
terminator. The filename has its own address even if the spelling
matches the first argument.

The [x86 alignment step](https://github.com/gregkh/linux/blob/v7.2.9/arch/x86/kernel/process.c#L1020-L1025)
can subtract a value below 8192 before rounding down to a multiple
of 16. The [downward allocation](https://github.com/gregkh/linux/blob/v7.2.9/fs/binfmt_elf.c#L148-L153)
places the [terminated platform name and sixteen random bytes](https://github.com/gregkh/linux/blob/v7.2.9/fs/binfmt_elf.c#L188-L231)
below that boundary. The [entry calculation](https://github.com/gregkh/linux/blob/v7.2.9/fs/binfmt_elf.c#L293-L314)
accounts for every native word, including the final auxiliary pair,
and rounds the lower address down to a multiple of 16 again.

In increasing address order the [initial words](https://github.com/gregkh/linux/blob/v7.2.9/fs/binfmt_elf.c#L326-L363)
are the argument count, argument addresses, zero, environment
addresses, zero and [auxiliary pairs](#lk-x64-auxv-002--native-pair-order-and-conditions).
There is no gap between the last environment slot and the first tag.
The adjustment, particular payload positions and amount of padding
are baseline observations. Recheck the direction, alignment, word
width, copy order and saved vector together when changing targets.
The [Topal calculation](../../design/elf-auxiliary.md#tk-x64-elf-stack-001)
takes an explicit window and adjustment.

## LK-X64-SIGNAL-001 — Signal frame and restart boundary

Signal delivery changes a running user context. It selects the normal or
alternate signal stack, validates and writes the native frame and extended
processor state, applies mask/disposition rules, enters the handler with the
native calling convention, and provides the restoration path through
`rt_sigreturn`. Restoration treats every user-supplied field as untrusted and
may require the general return path. Signal interruption also interacts with
syscall restart codes, remaining timeout values, partial completion, ptrace,
seccomp, and cancellation behavior.

The public frame is jointly defined by installed UAPI layouts and the pinned
signal implementation. It is not equivalent to exposing an internal kernel
trap-frame type. Extended state is feature- and format-qualified, so its
validation and size cannot be frozen from one development host.

## LK-X64-DEBUG-001 — Ptrace, regsets, and core state

Debuggers and core-dump readers observe register sets rather than Topal task
objects. Native general registers, floating-point/extended state, TLS bases,
debug registers, signal state, and process memory are exposed through the
Linux ptrace and `NT_*` regset contracts with their exact permission, stop,
short-buffer, and feature rules. A future internal context representation may
differ, but adapters must round-trip every writable field that Linux permits
and reject invalid restored states as Linux does.

## LK-X64-VDSO-001 — vDSO/vvar publication

Linux 7.2.9 declares 15 native x86-64 vDSO exports in the version script; some
are configuration-conditional. The [vDSO inventory](../../inventory/7.2.9/x86_64/vdso-symbols.json)
retains those conditions. Compatibility requires a valid mapped ELF image,
symbol versioning, auxiliary-vector discovery, associated vvar data and update
protocol, fallback syscall behavior, and per-symbol semantics. Publishing names
alone would not be compatible.

## LK-X64-BOOT-001 — Boot entry and image contract

The VM phase shall choose one exact boot path and image format. Candidate paths
include the Linux x86 boot protocol and a defined UEFI/PE entry. The kernel
artifact publisher must construct the required image rather than relying on an
ELF executable intended for a Linux process.

The selected contract records initial CPU mode, paging state, descriptor
tables, interrupt state, register inputs, memory map, command line, initramfs,
firmware tables, load address/alignment, relocations, secondary-CPU startup,
and ownership of temporary boot storage. The Linux
[x86 boot protocol](https://docs.kernel.org/arch/x86/boot.html) is the baseline
reference even if the project initially chooses a narrower supported entry.

## LK-X64-TRAP-001 — Exceptions, interrupts, syscalls, and return

The x86-64 implementation requires backend-owned entry lowering for events
that do not obey an ordinary function ABI. The contract includes:

- IDT and gate state, vector and error-code rules, privilege transitions, and
  interrupt-stack-table selection;
- complete saved/restored architectural context and debug/unwind representation;
- masking, nesting, preemption, non-maskable events, machine checks, and fault
  recursion;
- syscall entry through the qualified mechanism, user/kernel stack transition,
  argument capture, speculation/security state, restart, signal delivery, and
  safe return; and
- context-switch state including extended processor state selected by the
  qualified CPU feature profile.

Topal source shall not spell entry assembly, clobbers, or fixed registers. A
typed entry declaration must describe the semantic event and verified context;
the qualified backend owns the physical prologue, epilogue, and return
instruction.

## Privileged facility inventory

The design must account for, without directly exposing instruction spelling:

- CPU and feature discovery;
- descriptor tables and task/interrupt stack state;
- control, model-specific, debug, and extended-state registers;
- page-table roots, translation invalidation, protection keys, and cache
  maintenance;
- local APIC, I/O APIC, interrupt routing, timers, and interprocessor interrupts;
- interrupt enable/mask state, halt/wait, and ordering operations;
- port I/O as an x86-specific addressed-I/O facility; and
- VMX/SVM only in the later virtualization profile.

Each facility receives a target-qualified semantic operation with explicit
authority and state transition. Operations with no portable counterpart remain
x86-specific rather than receiving misleading generic names.

# Procfs directory interfaces

## LK-PROC-ROOT-001 — Enumerating the root

Reviewed for [Linux 7.2.9](../../baseline.md#lk-baseline-001--pinned-upstream-release),
a stable ordinary procfs mount with a nonempty set of registered entries,
successful inode lookups, no signal interruption and a fixed visible
set of processes. This supplements [LK-UAPI-PSEUDOFS-001](linux-uapi.md#lk-uapi-pseudofs-001--text-and-filesystem-shaped-interfaces).

* Procfs [creates its root](https://github.com/gregkh/linux/blob/v7.2.9/fs/proc/root.c#L291-L298) from
  [the root entry](https://github.com/gregkh/linux/blob/v7.2.9/fs/proc/root.c#L457-L466). Its [visible inode](https://github.com/gregkh/linux/blob/v7.2.9/include/uapi/linux/fs.h#L71)
  is 1. Both [dot entries](https://github.com/gregkh/linux/blob/v7.2.9/include/linux/fs.h#L3589-L3611)
  show 1 in the mounted root. The [parent inode](https://github.com/gregkh/linux/blob/v7.2.9/fs/dcache.c#L3416-L3438)
  is taken within the filesystem. The [root dentry](https://github.com/gregkh/linux/blob/v7.2.9/fs/dcache.c#L2213-L2226)
  begins as [its own parent](https://github.com/gregkh/linux/blob/v7.2.9/fs/dcache.c#L1949).
  Path traversal through `..` can cross the mount.
* Registered names follow in [length, then unsigned byte order](https://github.com/gregkh/linux/blob/v7.2.9/fs/proc/generic.c#L46-L65).
  The [iterator](https://github.com/gregkh/linux/blob/v7.2.9/fs/proc/generic.c#L289-L338) reports the
  registered inode and file type. A published [Device Tree entry](device-tree.md#lk-dt-007--the-procfs-system-tree-link)
  is a symbolic link. Its inode belongs to procfs even if following
  the link would reach a different filesystem.
* The [root iterator](https://github.com/gregkh/linux/blob/v7.2.9/fs/proc/root.c#L423-L432) switches
  to [position 256](https://github.com/gregkh/linux/blob/v7.2.9/fs/proc/internal.h#L162). Two links
  `self` and `thread-self` precede [visible thread groups](https://github.com/gregkh/linux/blob/v7.2.9/fs/proc/base.c#L3554-L3595).
  A process directory starts at position 258 plus its ID in the
  mounted PID namespace. Use the [observed inode](https://github.com/gregkh/linux/blob/v7.2.9/fs/proc/base.c#L2106-L2134).
  The [type values](https://github.com/gregkh/linux/blob/v7.2.9/include/linux/fs_dirent.h#L38-L45)
  for directories, regular files and symbolic links are 4, 8 and 10.
* The [record writer](https://github.com/gregkh/linux/blob/v7.2.9/fs/readdir.c#L341-L377) puts the next
  position in the preceding record. The [last record](https://github.com/gregkh/linux/blob/v7.2.9/fs/readdir.c#L398-L410)
  takes the iterator's final position. In this view the last registered
  entry therefore carries 256, `self` carries 257 and `thread-self`
  carries the first visible process position or the end. On a 64-bit
  build with `CONFIG_BASE_SMALL` off, [the end](https://github.com/gregkh/linux/blob/v7.2.9/include/linux/threads.h#L32-L35)
  is 4,194,304 plus 258. PID gaps persist in the cookies.

These positions describe the pinned implementation. Readers must treat
[continuation values as opaque](https://man7.org/linux/man-pages/man2/getdents.2.html).
On a version change recheck the iterator, visibility rules, registration
order, configured limit and [native layout](../x86_64/abi-and-entry.md#lk-x64-dirent-layout-001--native-directory-records).
The [Topal owner](../../design/proc-directory.md#tk-linux-proc-directory-001)
needs separate evidence for changing process sets, failed instantiation,
restricted mounts and live access.

## LK-PROC-ROOT-002 — Root attributes

In Linux 7.2.9 the [root entry](https://github.com/gregkh/linux/blob/v7.2.9/fs/proc/root.c#L457-L466)
starts with two links and directory permissions `0555`. Registering
a [subdirectory](https://github.com/gregkh/linux/blob/v7.2.9/fs/proc/generic.c#L112-L117)
adds a link. A file or symbolic link adds none.
[Root getattr](https://github.com/gregkh/linux/blob/v7.2.9/fs/proc/root.c#L405-L413)
replaces the generic count with the registration count plus
[the sum of process counts across CPUs](https://github.com/gregkh/linux/blob/v7.2.9/kernel/fork.c#L169-L178).
[Creating a group](https://github.com/gregkh/linux/blob/v7.2.9/kernel/fork.c#L2520-L2529)
increases this count. The listing's visible group count cannot supply
the system count. A change to either count can invalidate the observation.

[Mount setup](https://github.com/gregkh/linux/blob/v7.2.9/fs/proc/root.c#L269-L273)
uses a preferred block size of 1024. The [new inode](https://github.com/gregkh/linux/blob/v7.2.9/fs/inode.c#L228-L249)
inherits the block size and starts with size and blocks zero.
[Procfs inode initialization](https://github.com/gregkh/linux/blob/v7.2.9/fs/proc/inode.c#L628-L654)
takes the root's inode number and mode and leaves the zero size intact.
[Generic attributes](https://github.com/gregkh/linux/blob/v7.2.9/fs/stat.c#L87-L106)
include these values and the inode times. Keep the device, mapped
ownership and timestamps from the same observation. See the [retained
profile](../../design/proc-directory.md#tk-linux-proc-root-stat-001).

## LK-PROC-LINK-001 — Links for the calling task

Reviewed for Linux 7.2.9 and a mounted procfs with stable task and
executable references. A link read observes the caller at lookup time.
The two root entries have fixed names but caller-dependent text.

| Name | Returned text | Pinned decision |
| --- | --- | --- |
| [`self`](https://man7.org/linux/man-pages/man5/proc_self.5.html) | Decimal thread group ID | [Resolve in the mount's PID namespace](https://github.com/gregkh/linux/blob/v7.2.9/fs/proc/self.c#L11-L26) |
| [`thread-self`](https://man7.org/linux/man-pages/man5/proc_thread-self.5.html) | Decimal group ID, `/task/`, decimal thread ID | [Resolve both IDs in that namespace](https://github.com/gregkh/linux/blob/v7.2.9/fs/proc/thread_self.c#L11-L26) |
| [`exe`](https://man7.org/linux/man-pages/man5/proc_pid_exe.5.html) under a [process](https://github.com/gregkh/linux/blob/v7.2.9/fs/proc/base.c#L3317) or [thread](https://github.com/gregkh/linux/blob/v7.2.9/fs/proc/base.c#L3673) | Path of the selected executable file | [Retain the image and check access](https://github.com/gregkh/linux/blob/v7.2.9/fs/proc/base.c#L1761-L1796), then [format the path and copy a prefix](https://github.com/gregkh/linux/blob/v7.2.9/fs/proc/base.c#L1815-L1850) |

When the caller lacks the relevant ID in the mount's PID namespace,
the first two lookups can report `ENOENT`. A confirmed missing executable
and an access rejection are distinct. A pathname provided by the caller
cannot establish the image. A deleted file can have different displayed
text. Keep the final link itself for [`readlink`](https://man7.org/linux/man-pages/man2/readlink.2.html).
Only traversed links spend the [lookup allowance](device-tree.md#lk-dt-007--the-procfs-system-tree-link).
For `self/exe` this includes `self`. The [native size and copy rules](../x86_64/abi-and-entry.md#lk-x64-readlink-001--link-read-arguments-and-results)
apply to the result, without a terminating zero.

On a baseline change recheck the two ID mappings, file reference,
access, traversal, formatting and failure order. The [initial Topal
mapping](../../design/proc-directory.md#tk-linux-proc-task-link-001)
requires an attached, accessible image in the retained tree.

## LK-PROC-IMAGE-001 — Executable lifetime

For Linux 7.2.9 the [task lookup](https://github.com/gregkh/linux/blob/v7.2.9/kernel/fork.c#L1344-L1365)
takes the executable reference from the current memory context. The
[procfs link](#lk-proc-link-001--links-for-the-calling-task) depends on
this reference. A [forked copy](https://github.com/gregkh/linux/blob/v7.2.9/kernel/fork.c#L565-L576)
can retain the same file. The two processes can subsequently replace
their images independently. See [fork](https://man7.org/linux/man-pages/man2/fork.2.html).

A successful [execve](https://man7.org/linux/man-pages/man2/execve.2.html)
retains the process ID. The [replacement path](https://github.com/gregkh/linux/blob/v7.2.9/fs/exec.c#L1185-L1205)
handles [marked descriptors](https://github.com/gregkh/linux/blob/v7.2.9/fs/file.c#L890-L911)
separately from recording the new executable file and installing the
memory context. The file can still be identified without a descriptor
or an argument naming it. The [commit boundary](https://github.com/gregkh/linux/blob/v7.2.9/fs/exec.c#L1138-L1146)
precedes these actions. A [late failure](https://github.com/gregkh/linux/blob/v7.2.9/fs/exec.c#L1813-L1821)
cannot return control to the old program.

When a different thread executes the new program, it [takes the group
leader's ID](https://github.com/gregkh/linux/blob/v7.2.9/fs/exec.c#L964-L1019).
The [transition](https://github.com/gregkh/linux/blob/v7.2.9/fs/exec.c#L1142-L1150)
can still fail after the old program has been consumed. Recheck
file selection, thread identity, descriptor filtering, publication
and late failure together on baseline changes. The [static owner](../../design/repeated-static-exec.md#tk-vfs-process-image-001)
retains a single immutable executable. The [ordinary decision](../../design/exec-input.md#tk-vfs-program-image-001)
models a different executable on confirmation.

## LK-PROC-AUXV-001 — Saved auxiliary vector

Linux 7.2.9 exposes the [auxiliary vector](https://man7.org/linux/man-pages/man5/proc_pid_auxv.5.html)
as an owner-readable regular file for a [group](https://github.com/gregkh/linux/blob/v7.2.9/fs/proc/base.c#L3292)
or [thread](https://github.com/gregkh/linux/blob/v7.2.9/fs/proc/base.c#L3649).
At [open](https://github.com/gregkh/linux/blob/v7.2.9/fs/proc/base.c#L1057-L1060)
it requires a read access decision using filesystem credentials.
The [selection](https://github.com/gregkh/linux/blob/v7.2.9/fs/proc/base.c#L818-L849)
retains the selected memory context until [release](https://github.com/gregkh/linux/blob/v7.2.9/fs/proc/base.c#L965-L970).
Consequently an existing open description cannot silently switch to a
later program when the same PID executes again.

The [reader](https://github.com/gregkh/linux/blob/v7.2.9/fs/proc/base.c#L1062-L1082)
returns saved native unsigned word pairs through the complete zero pair.
The [x86-64 layout](../x86_64/abi-and-entry.md#lk-x64-auxv-001--elf-startup-information)
uses eight little-endian bytes per word. A reference contributes its
numerical value only. [Byte reads](https://github.com/gregkh/linux/blob/v7.2.9/fs/libfs.c#L1143-L1161)
may cross a word boundary. A positive delivered prefix counts as success.
Failure before any byte of a positive transfer gives `EFAULT`.
For a fully writable destination with sufficient count, the pinned
reader can return the whole remaining vector in one call. The [general
read contract](https://man7.org/linux/man-pages/man2/read.2.html)
also permits short results. A caller advances by the reported count.

The [new inode](https://github.com/gregkh/linux/blob/v7.2.9/fs/inode.c#L242-L250)
starts with zero size. [Task inode creation](https://github.com/gregkh/linux/blob/v7.2.9/fs/proc/base.c#L1923-L1942)
and [entry setup](https://github.com/gregkh/linux/blob/v7.2.9/fs/proc/base.c#L2660-L2681)
leave that size unchanged for this file. [Generic seeking](https://github.com/gregkh/linux/blob/v7.2.9/fs/read_write.c#L246-L254)
uses this inode size, so [`SEEK_END`](https://man7.org/linux/man-pages/man2/lseek.2.html)
starts at zero even when a read from zero can return data.

The [Topal mapping](../../design/proc-directory.md#tk-linux-proc-auxv-001)
covers the caller's saved startup view. Recheck access, retention,
word width, byte order, termination, size and short reads on each
baseline change. A different target supplies its own encoding.

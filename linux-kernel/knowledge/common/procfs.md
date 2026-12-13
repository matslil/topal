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

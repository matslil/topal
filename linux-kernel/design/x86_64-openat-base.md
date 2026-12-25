# Selecting the base of an immutable open

TK-DEC-354 uses the [working directory](source-namespace.md#tk-vfs-cwd-001)
and the [original descriptor table](source-descriptors.md) for
[immutable opens](source-boot-open.md). The base selects where to
start walking. It supplies no right to open the result.

## TK-X64-OPENAT-BASE-001

For native LP64 `open` use the current directory. For `openat`,
require an unsigned 64-bit register image and take the low 32 bits of
the `int` argument. The low word `0xffffff9c` represents `AT_FDCWD`
(−100). Accept either zero or sign extension and ignore other high
bits. Keep the low word for every other descriptor. All other negative
`int` values lie outside the sixteen slots. Do not reject them before
determining whether a descriptor is required.

Return either a current-directory selection or the descriptor to use.
A synthetic input outside the register domain produces neither.
Other architectures can supply these same choices using their own
argument representation.

## TK-VFS-OPENAT-BASE-001

1. Preserve [flag, copy and capacity priority](source-boot-open.md#tk-vfs-open-001).
   A missing intent, failed copy or absent proposal cannot request
   a base slot. A complete absolute name starts at root regardless
   of the supplied descriptor. A relative name using the current
   directory starts at its retained object.
2. Only a relative descriptor request with an eligible proposal needs
   a slot lookup. Retain the namespace snapshot, requested slot, name
   and intent during that observation. Use the original table even
   when a provisional assignment would occupy that very slot.
3. For a live reference the owner observes its object without moving
   the position. Check a local directory against its complete expected
   listing and take the identifier from the dot row. For an immutable
   regular file take the object from the live reference's metadata.
   A matching regular file is a non-directory base (`ENOTDIR`).
4. Confirm the requested slot and current description and serial. An
   absent slot with no observation yields `EBADF`. A stale reference,
   missing observation for a live slot, mismatched descriptor or
   object outside the retained tree is inconsistent. Withhold the
   result. Do not turn missing evidence into a Linux error.
5. For a confirmed object continue the same walk and use the normal
   [open result](source-boot-open.md#tk-vfs-open-result-001). Keep the
   working directory and base reference unchanged on every path.

The process owner serializes the operation and supplies the canonical
listing and owner observation for that same view. These checks cover
local directories and immutable files. Other owners, rights, live
access and publication require separate evidence.

See the [pinned sources](../baseline.md), `fs/open.c` at `open` and
`openat`, `include/uapi/linux/fcntl.h` at `AT_FDCWD` and the existing
[lookup rule](../../spec/systems-profile.md#topal-systems-static-process-path-lookup-001--immutable-component-resolution).

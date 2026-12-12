# Step 4 boot namespace in Topal

[TK-DEC-340](design/source-namespace.md) gives the [directory owner](design/directory-description.md#tk-vfs-directory-listing-001)
real lookup results in the hosted application. The earlier comparisons
supplied the expected root and `/bin` rows directly. Now the caller
resolves a pathname and keeps the independent rows for comparison.

## Data flow

1. The [Linux binding](kernel/linux/boot-namespace.t) declares the boot
   objects. The caller supplies the member size and selects whether
   the RAM filesystem is present.
2. The [VFS](kernel/vfs/namespace.t) checks the ordered tree. It walks
   copied bytes and selects an object by path or by an already resolved
   descriptor identity. Both routes use the same metadata function.
   Link counts and listings use the same direct-child selection.
3. Linux supplies the type codes and next cookies. The [x86-64 adapter](kernel/arch/x86_64/vfs/dirent64.t)
   measures the optional listing. The same adapter handles the
   [Device Tree binding](design/firmware-directory-objects.md).
   A missing listing remains absent through open. A present empty list
   opens successfully.
4. The owner retains the listing through [two aliases](step-4-device-tree.md#encoding-pages-across-aliases).
   The first read confirms 48 bytes for the dot entries. The second
   alias stages the remaining records and receives a simulated refusal.
   The first retries the same bytes after the second closes.

| Path in the hosted caller | Profile | Object | Directory links | Bytes after the dot entries |
| --- | --- | ---: | ---: | ---: |
| `/` | Original boot view | 3 | 3 | 24 for `bin` |
| `/tmp/..` | With RAM filesystem | 3 | 4 | 48 for `bin` and `tmp` |
| `/bin/../bin//.` | With RAM filesystem | 4 | 2 | 32 for `busybox` |

The initial selection follows the [read-only profile](step-4-reusable-readonly-namespace.md).
The [later provider](../src/topal-compiler/src/systems_process_namespace.rs)
includes the [temporary directory](design/owned-volatile-files.md#namespace-and-creation).
Only the latter selection has a fourth root entry. A child request such
as `/tmp//./a//../bin/` yields owner 6 and the exact suffix `a//../bin/`.
A lookup that reaches `/tmp` itself yields the delegated directory.
The immutable service supplies neither its live metadata nor its contents.

## Verification and limits

The [focused comparisons](tools/device-tree/README.md#check-the-boot-namespace)
use the interpreter and both hosted x86-64 profiles. They check the
following distinctions.

- The parent of `/bin` and the parent of root are both inode 3. Absolute
  names ignore a missing or regular-file base. Relative names distinguish
  invalid base, non-directory traversal and missing components. A final
  slash on a regular file fails.
- The executable reports inode 5 and mode `0100755` with the supplied
  length, including both 2,024,544 and zero. The first size comes from
  the [recorded application case](step-4-reusable-readonly-namespace.md).
- All 24 invalid tree cases fail before lookup. A different tree rooted
  at inode 91 distinguishes identically named children of different
  directories. A 255-byte name containing `ff` succeeds. The next
  byte exceeds the component limit. An earlier lookup error survives
  an overlong later component.
- A regular file, delegated directory or missing path cannot become an
  empty local directory. The transfer checks compare every staged byte
  with independently packed records.

These checks use fixed byte lists and simulated delivery. They establish
no native copy, descriptor rights, allocation, backing access, live
mount, execution of these modules by the kernel, or guest boot. The
existing native provider remains in place. The source walk uses linear
table searches and immutable lists. A live implementation still needs
work and storage bounds and a retained namespace owner.

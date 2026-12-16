# Encoding x86-64 directory records

TK-DEC-330 implements the [native record layout](../knowledge/x86_64/abi-and-entry.md#lk-x64-dirent-layout-001--native-directory-records)
for a directory snapshot. Keep target layout out of the [cursor policy](directory-cursor.md).
An architecture with a different ABI supplies its own width and encoding rules.

## TK-X64-DIRENT-001

The VFS supplies ordered rows containing an inode, the cookie that follows
that row, a type code and the component bytes. It owns access, visibility,
dot entries, type selection, cookie interpretation and the snapshot's
lifetime. No metadata grants authority. A Device Tree node offset alone
cannot serve as a file identity because several properties share one owner.

1. `dirent64-widths` checks the entire table before returning its record
   sizes. Return `None` if any row is invalid. The empty table gives
   `Some Empty`. A valid inode fits unsigned 64 bits, the cookie fits
   signed 64 bits and the type fits Linux's low four bits. This checks
   representation only. The VFS must supply a meaningful type.
2. Use the existing [component limit](reusable-readonly-namespace.md#resolution-and-operations)
   of 1 through 255 bytes. Reject a zero byte, slash or value outside
   the byte range. Retain all other bytes, including names outside UTF-8.
   The VFS can supply `.` and `..` here. The firmware service itself never
   synthesizes them.
3. Give the widths to `plan-directory` with the open description's current
   index, request and staging limits. Only a nonempty `RecordSpan` needs
   encoding. `encode-dirents64` accepts the same rows, first index,
   exclusive end and planned byte count. Recheck the table and require
   an in-bounds nonempty span with the exact selected size before
   constructing any record. A mismatch yields `None` without a prefix.
4. Emit only selected records. Encode integers least significant byte
   first, terminate each name and fill alignment space with zero for
   deterministic output. Preserve every supplied cookie, including the
   last in a partial batch. Return `Some` of the resulting byte list.

For example, the four bytes in `port` yield a 24-byte record. The five
bytes in `clock` yield a 32-byte record. A request for 55 bytes can take
only the first. Its cookie can be 91 even though the next index is 1.

The live adapter must obtain the plan and encode against the same
retained snapshot. A matching length alone cannot establish identity.
The caller still owns allocation, bounds on the retained table, any
transfer, cursor update and error mapping. The hosted encoder performs
no user memory access. It cannot verify partial copies or filesystem
cookie rules.

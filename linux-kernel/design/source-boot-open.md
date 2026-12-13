# Opening immutable names in Topal

TK-DEC-347 connects [path lookup](source-namespace.md), the
[process table](source-descriptors.md) and the existing
[open policy](source-file-open-plans.md). It covers ordinary read and
write intent after flag admission in the [immutable profile](readonly-open-access.md).
The native adapter still owns argument widths, invalid combinations,
flag decoding, access rights and Linux error numbers. No creation,
truncation, path-only request or unsupported access mode may enter here.

## TK-VFS-OPEN-001

1. Copy the name first. The model accepts a synthetic sequence of
   readable byte values and the maximum length including the zero.
   End of input before a terminator means the next byte is inaccessible.
   Reaching the limit without zero takes precedence over any later
   observation. The x86-64 limit is 4096. Ignore everything after the
   first zero. Reject a complete empty name. A non-byte before the
   terminator or an invalid bound is inconsistent model input.
2. Only a copied name can request a [slot proposal](source-descriptors.md).
   Without a fresh description stop before walking. Keep the table reply
   to distinguish exhaustion from a retired table. Preserve the original
   table until the whole open succeeds.
3. Walk the copied bytes once using the caller's resolved directory or
   working directory in the same tree. Absolute paths ignore that choice.
   Preserve lookup errors and delegated names, including the unconsumed
   suffix. Neither yields a local policy request.
4. For a reached local object, take the kind and metadata from that tree.
   Supply the policy with write intent, directory kind, directory requirement,
   an immutable view, an existing target and no creation, exclusion or
   truncation. Independently check the directory requirement before write
   intent. A directory rejects writing with `EISDIR`. A regular file
   rejects writing with `EROFS`. A regular file requested as a directory
   yields `ENOTDIR` first. Require agreement on opening even for a
   permitted read. A positive policy reply cannot override these checks.
5. Route a permitted read to exactly one backing owner. Match a file's
   backing by object identity before that owner checks size and bytes.
   Obtain a directory's children from the retained tree. Confirm the
   proposed description and serial against the resulting owner receipt
   and the original table. Discard all proposed state on failure.

The process owner must serialize these steps and supply a live base,
trusted immutable contents and an authenticated policy result. Matching
the inode alone cannot establish provenance across snapshots. The values
exercise ordering and data flow. They cannot establish native copy safety,
erasure, admission of flags, rights, atomic publication or lifetime.

See the [copy](../../spec/systems-profile.md#topal-systems-static-process-path-copy-001--owned-native-pathname-bytes),
[lookup](../../spec/systems-profile.md#topal-systems-static-process-path-lookup-001--immutable-component-resolution),
[open](../../spec/systems-profile.md#topal-systems-static-process-path-open-001--independent-read-only-opens),
[access](../../spec/systems-profile.md#topal-systems-static-process-path-open-access-001--access-intent-in-a-read-only-filesystem-view)
and [policy](../../spec/systems-profile.md#topal-systems-file-open-plan-001--source-defined-regular-file-open-plans)
rules.

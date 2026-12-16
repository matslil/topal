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

## TK-VFS-OPEN-RESULT-001

TK-DEC-353 joins the final access decision to the [descriptor completion](x86_64-descriptor-results.md).
Keep the original table and owners until the request finishes. A
failed read can still have a provisional slot. A write can pass the
capacity check without acquiring one. Neither fact implies success.

The process owner supplies a single serialized request, the provider's
fixed encodings, the current table, the proposal, the namespace outcome
and the actual owner report. The namespace identifies the point at
which the request stopped. Require agreement with the proposal.

| Outcome | Required table reply | Action |
| --- | --- | --- |
| Copy error | `NoOpenRequest` | Return the error with the current table |
| No opening available | `NoFreeSlot` | Return the table's exhaustion error |
| Lookup or access error | Fresh proposed description or `CheckOnly` | Discard the proposal and return the error |
| Local file or directory | Fresh assignment with the selected description | Confirm through the ordinary descriptor result operation |

A failure requires an empty report. Reject an acquisition or release
even if its numbers match the provisional slot. Preserve the current
table and withhold the number on stale state, a wrong profile, an
inconsistent outcome or an operation belonging to another owner.
Delegation leaves the original walk result available to that owner.
An unsupported flag profile, invalid model input or policy disagreement
cannot imply a Linux error. An alias cannot confirm a fresh open.

The outcome is an internal value. Only a trusted namespace can supply
it. Matching numbers alone cannot authenticate a path, enforce rights
or establish backing provenance across requests.

## TK-VFS-OPEN-INSTALL-001

TK-DEC-547 connects the [open result](#tk-vfs-open-result-001)
to a [range-backed file](immutable-file-description.md#tk-vfs-range-provider-001).
The table owner confirms a fresh assignment only when the returned
slot, the entire resulting table and the live reference at that slot
match the proposal. Require a positive description, serial one and
no releases. Reject a withheld return, an error, a provisional
capacity check or an alias. Comparing only the slot and reference
would miss a changed close-on-exec flag or description status.

The range owner may retain the new description only when that
confirmation agrees with its own first acquisition and the reference
is live in the proposed owner state. Otherwise discard the candidate.
An absent confirmation and an absent acquisition cannot confirm each
other. This operation is for a new file only. A failed duplicate or
close must preserve its existing description.

The serialized owner supplies the proposal, completion and acquisition
from the same open, publishes the table and file together and retains
the originals until then. Numeric agreement cannot distinguish two
byte-for-byte identical reports or grant access to a file.

## TK-X64-OPEN-RESULT-001

The x86-64 adapter supplies signed results for the admitted profile.
Use the [descriptor encoding](x86_64-descriptor-results.md#tk-x64-descriptor-result-001)
for an invalid relative descriptor (`EBADF`, −9), exhaustion (`EMFILE`,
−24) and success. Keep the remaining target numbers out of the
namespace and policy.

| Cause | Linux result |
| --- | --- |
| Inaccessible next byte | `EFAULT`, −14 |
| Missing terminator within the limit | `ENAMETOOLONG`, −36 |
| Empty name or missing component | `ENOENT`, −2 |
| Component longer than 255 bytes | `ENAMETOOLONG`, −36 |
| Non-directory base or traversal, or unmet directory requirement | `ENOTDIR`, −20 |
| Write to a directory | `EISDIR`, −21 |
| Write to the regular file in this view | `EROFS`, −30 |

See the [pinned sources](../baseline.md) at
`include/uapi/asm-generic/errno-base.h` and `include/uapi/asm-generic/errno.h`,
the [access order](readonly-open-access.md) and the [result convention](../knowledge/x86_64/abi-and-entry.md#lk-x64-syscall-001--native-syscall-register-contract).
A different target can supply its own error numbers and limits.

## TK-VFS-OPEN-LINK-001

TK-DEC-375 applies the [four decoded facts](x86_64-immutable-open-flags.md#tk-x64-open-link-001)
to the [directory link view](source-namespace.md#tk-vfs-directory-link-001).
Keep the final follow choice with the copied request across slot
selection and [base confirmation](x86_64-openat-base.md#tk-vfs-openat-base-001).
The original unlinked API has no such choice and cannot start this walk.

1. Stop on the same admission, copy, slot and base failures as an
   ordinary open. The mount prepares its checked link view once.
   Compare it with the retained namespace before the walk. Require
   the same root, component limit, number of rows and every field of
   each row in order. Only the mount owner can establish that equal
   facts still belong to the same live generation.
   An inconsistent binding withholds a result. An absent binding
   preserves delegation to the original owner.
2. Follow every intermediate link, including before a trailing slash.
   Charge each traversal once and retain the remaining count with
   the target, including an unresolved suffix. Only the last component
   can select a link without spending a traversal.
3. If the selected link itself must be a directory, return the
   non-directory error. Otherwise reject opening the link itself with
   the loop error. Exhaustion during traversal takes priority over
   any later kind or access check. Neither case can acquire an owner.
4. For a resolved local object use the original metadata, access policy,
   backing check and descriptor receipt. A link grants no access.
   The caller still owns serialization, mount consistency, credentials
   and search permissions. Hosted tests cover only the immutable model.

## TK-VFS-OPEN-DELEGATION-001

TK-DEC-379 keeps the [open request](#tk-vfs-open-link-001) intact when
the [next owner](source-namespace.md#tk-vfs-namespace-001) must finish
the lookup. Distinguish the mounted directory itself from an unresolved
name within it. In the first case there is no suffix. In the second,
retain every remaining byte, including separators and `..`. The next
owner receives its directory identity, that optional suffix, the proposed
description identity, write intent, directory requirement, final follow
choice and remaining traversal count. A spent count allows a lookup
that needs no further expansion.

This is the immutable profile's lookup information. The original slot
plan still owns the close-on-exec bit and status. Retain the original
request for any operation outside this profile. In particular, the
write bit alone cannot describe a writable open. Never infer permission
or install a descriptor from a delegation. A local target, lookup error
or stopped request has no handoff.

## TK-VFS-OPEN-RESTART-001

TK-DEC-511 retains the checked [link view](#tk-vfs-open-link-001)
with each delegation. An authorized filesystem can return the exact
pending request, the replacement path and the unconsumed suffix
as separate byte lists. For a relative link the provider includes
the verified parent prefix in the replacement. For an
[absolute link](../knowledge/common/kernel-design.md#lk-core-vfs-004--an-absolute-target-during-open)
it supplies the text from the first slash. Only the VFS knows the
process root. The serialized owner pins the view and supplies a
trusted reply from the same operation. The reply grants no rights.

Match the positive mount and description, nonempty original suffix,
read intent, directory requirement, final follow choice and positive
remaining count. Require nonempty replacement bytes and an exact
suffix starting at a component boundary. A final link requires
following enabled. A separator after it requires traversal even if
final following is disabled. A missing, stale or inconsistent reply
cannot produce a selection, Linux error or new delegation.

Spend one expansion. A relative replacement continues with the
same owner and the new suffix. For an absolute replacement, walk
the retained namespace from its root, with the original proposal
and flags. Use the same remaining count for any further links in
that view. Do not copy a second application pathname, select a new
base or allocate another slot. A local result still requires normal
policy and backing checks. A delegation requires a new decision.
These rules apply only to the immutable ordinary open profile.

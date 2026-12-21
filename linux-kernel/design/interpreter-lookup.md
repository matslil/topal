# Resolving the interpreter in the process namespace

[Interpreter metadata](elf-interpreter.md) supplies a byte spelling and
an identity for the retained main file. The next operation must resolve
that spelling in the caller's namespace. The interpreter is a separate
file. It need not be next to the executable. It may have a different
backing owner. The [Linux contract](../knowledge/x86_64/abi-and-entry.md#lk-x64-elf-002--opening-the-selected-interpreter)
includes links in intermediate and final positions.

## TK-VFS-LOCAL-SEARCH-001

TK-DEC-405 adds a search over a frozen [working directory and tree](source-namespace.md#tk-vfs-cwd-001).
It leaves the existing link-free lookup and the single delegated
[directory link](source-namespace.md#tk-vfs-directory-link-001) intact.
The new view adds local symbolic link entries. Each gives the parent
directory, component bytes and nonempty target bytes. Validate the
entire set before lookup. The parent must be a local directory, the
component must meet the ordinary name rules and its key must be
unique across links and ordinary children. Targets are paths, with
no embedded NUL. They can refer to absent names and to other links.
An absent link inventory cannot stand in for an observed empty set.

The owner also supplies the directories whose search checks succeeded
or failed for this caller and snapshot. Check a directory before
examining the next component, including `.` and `..`. No answer or
conflicting answers for a required check leave the result unavailable.
A refusal stops before revealing the child or reporting a component
length error. Repeated separators require no extra check.

Use the existing component walker and preserve lookup order. On a
link, retain its parent and all unconsumed separators and components.
Restart with the link text followed by the retained suffix. A leading
slash in the text selects the process root. Otherwise start at the
link's parent. Never simplify `..` across a missing child, regular file
or unresolved link. A slash after the last name requires a directory.
Every follow consumes one unit of the caller's budget, including the
final link. Running out fails only when another follow is required.

Return metadata for a selected ordinary file. Distinguish a directory,
absence, a non-directory prefix, an overlong component, a search
refusal and link exhaustion. Keep a delegated suffix with its owner
and remaining budget. A delegated path needs another resolver. No
lookup result changes cwd or grants access to the file. The owner
must pin the tree, link entries, credentials and policy decisions for
the entire walk. Link creation, separate link metadata, changing
mounts and live revalidation are outside this immutable view.

## TK-VFS-FILE-SEARCH-001

TK-DEC-568 retains the [local search](#tk-vfs-local-search-001) when
a mounted filesystem must resolve the next component. Use the same
operation for an [ordinary program](exec-input.md#tk-x64-exec-lookup-001)
or its [interpreter](#tk-x64-elf-search-001). Keep the original pair
of identities, submitted spelling, initial budget and frozen search
view. A pending delegation carries the mount, exact remaining path,
final following enabled and the remaining budget. The owner pins
one caller and serializes replies throughout the operation.

Use the [metadata walk](root-block.md#tk-ext4-stat-path-001) to
identify a member without allocating a descriptor. The directory
owner must supply a fresh traversal decision for each step. For
a [link reply](root-block.md#tk-ext4-stat-restart-001), check the
exact delegation, positive remaining budget, replacement bytes and
untouched suffix. Spend one expansion. A relative replacement keeps
the mount and already includes the checked parent prefix. An absolute
replacement starts another permission-checked search at the process
root in the original view. Local and mounted links share the limit.
Keep the submitted spelling even when every component changes.

Only a completed search with the same original identities, spelling
and starting budget can supply a selection or an error. Missing
decisions, stale replies and unresolved delegations give neither.
Retain the [ordinary search errors and permission checks](../knowledge/x86_64/abi-and-entry.md#lk-x64-elf-002--opening-the-selected-interpreter).
Neither searching nor seeing metadata admits execution or supplies
file contents. An immutable view cannot establish live credentials,
writer exclusion or a mount's execution policy.

## TK-VFS-SEARCH-FAILURE-001

TK-DEC-603 completes a [delegated program search](#tk-vfs-file-search-001)
when the filesystem establishes a pathname error. Issue the original
identities and spelling, initial link allowance and current delegation
together. The delegation contains the mount, unmodified suffix, final
follow choice and remaining allowance. A link can change the delegation
without changing the original request.

Accept exactly one of three observations for that entire pending request.

| Filesystem observation | Namespace outcome |
| --- | --- |
| A checked directory search found no matching component | Name absent |
| A verified regular file has a remaining separator | Directory required |
| A checked link requires following with no allowance left | Too many links |

A zero allowance still permits an ordinary search. Require the link
observation as well as a remaining allowance of zero for the last
outcome. Do not spend a link or begin another search on failure.
Missing, contradictory, stale, unexpected or late replies supply no
decision. A terminal result has no further delegation.

Preserve the frozen view and original request for the final identity
check. Only the ABI owner supplies error numbers. No failure supplies
a selected file, permission request or private reference. The live
owner must keep traversal decisions and media stable, serialize the
lookup and retire old replies before reusing an identical request.

## TK-X64-ELF-SEARCH-001

TK-DEC-406 binds this search to the [ELF file version and spelling](elf-interpreter.md#tk-x64-elf-window-001).
The Linux binding supplies 40 follows and checks the original pathname
limit. It selects the starting directory for a present empty interpreter
name. Ordinary empty user pathnames retain their existing handling.

Map failure to the pinned x86-64 error numbers. A directory cannot be
the interpreter. Require an independent execution decision for the
selected regular file. Bind that observation to the main identity and
name and to the exact selected file metadata. An absent, inconsistent
or unrelated observation must never permit opening a file. Preserve a
reported failure. An accepted decision supplies the resolved file
identity and size for the next owner. The selected file still requires
a separate live reference, pinned contents and ELF validation.

Keep search policy and link traversal portable. Other process ABI
adapters can supply their own pathname limits, error values and
file admission decisions without changing the walker. No part of
this operation changes the executable name in the auxiliary vector.

The [ABI adapter](../kernel/arch/x86_64/linux/elf64-programs.t)
supplies the spelling, budget and error numbers in `interpreter-search`.
For a local path, pass this request unchanged to [`namespace-search-report`](../kernel/vfs/namespace.t).
For a [mounted path](#tk-vfs-file-search-001), pass its origin and budget
to `namespace-begin-search`, then use the original request with
`namespace-end-search`. Keep the original program step for `interpreter-resolve`. The empty
name case translates ordinary absence only when this walk returned
that answer. A missing view still leaves the result unknown.

When `interpreter-check` returns a request, its six fields are the
main object, main description, original path, selected object, length
and mode. The execution owner returns that request with either zero
for success or the observed negative Linux error. It must keep the
namespace and caller context fixed throughout. The request identifies
a choice within that snapshot. It cannot authenticate a different
snapshot or replace a retained file reference. `interpreter-authorize`
accepts an answer only while that same check is pending.
The [next operation](interpreter-file.md) binds that choice to a
separate description before any header read.

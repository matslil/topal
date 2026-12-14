# Ordinary input for ELF startup

[TK-MAP-ELF-001](linux-to-topal-mapping.md#processes-security-and-isolation)
needs the [ordinary copy rules](../knowledge/x86_64/abi-and-entry.md#lk-x64-exec-003--ordinary-vector-copy-and-limits).
The [bounded copy](runtime-environments.md#tk-linux-exec-vectors-001)
still serves its static profile. Keep the two contracts separate.

## TK-X64-EXEC-LOOKUP-001

TK-DEC-437 separates [pathname copying](../knowledge/x86_64/abi-and-entry.md#lk-x64-exec-002--executable-pathname)
from file search for ordinary `execve`. Use the existing VFS copy over
a stable readable prefix. Only bytes up to the first NUL or the target
bound count. An empty name, an inaccessible next byte and exhaustion
of the bound give distinct errors. A missing observation or malformed
octet gives no decision. Pair the outcome with the running image.
Only a copied name can advance to the process limit check.

TK-DEC-438 uses the [local search](interpreter-lookup.md#tk-vfs-local-search-001)
after the owner has confirmed the process can proceed. Keep the saved
caller, namespace and permissions fixed for the duration of one request.
Recheck the running identity before search. Use its lifetime and
generation to qualify the spelling in the VFS report. Compare those
fields and the original bytes before consuming either success or failure.
Reject mixed results and unsupported error numbers. A delegated path
requires another resolver. Missing evidence cannot imply absence.

Return the original caller, original spelling, selected regular object,
size and mode for an independent execution decision. Even a zero-length
regular file can reach this decision. No file may supply bytes or enter
the [vector copy](#tk-x64-exec-input-001) on this evidence alone. The
owner must complete admission, pin the same file, and use the original
spelling with its terminator for `AT_EXECFN`. The 4096-byte bound,
40-link budget and error numbers belong to the ABI adapter. Other
targets can reuse the same VFS operations with their own settings.

## TK-LINUX-EXEC-INPUT-001

TK-DEC-431 separates the count and space calculation from byte
collection. The target supplies a pointer width and page size. The
process owner supplies the current soft stack limit and initial
staging position. Use exact arithmetic. Withhold an answer for
invalid observations. Preserve the difference between an exhausted
allowance after a complete string and a refusal of the pointer charge.

TK-DEC-432 accepts the same vector observations as the bounded path.
A null vector has no entries. Otherwise the entries represent the
non-null slots in application order. The final slot report indicates
a terminator, failed access or missing evidence. Within each entry,
the nonzero prefix and end report have the same three outcomes.
The provider must bound each observation and report stable contents.
An argument count of zero requires one empty argument in the copy.

Count both vectors before consulting any string. An inaccessible
argument slot takes precedence over an environment slot. A missing
report withholds a decision when reached. Deduct pointer space and
then charge the already accepted, terminated filename. Use reverse
order within the environment first and then within the arguments.
For each prefix, check only the observed bytes within the per-string
bound. Reaching that bound without a terminator establishes excess.
Otherwise check termination before charging the shared allowance.
Never infer an inaccessible byte from a missing observation.

Keep exactly the first failure. On success retain three byte lists in
application order, including all terminators. Preserve empty entries,
duplicate names, variables without an equals sign and arbitrary nonzero
octets. Stable copies are the only inputs to [ordinary stack layout](elf-auxiliary.md#tk-x64-elf-stack-001).
Active access, changes between counting and copying, interruptions,
resource acquisition and erasure remain duties of the live owner.

## TK-X64-EXEC-INPUT-001

TK-DEC-433 binds the ordinary policy to eight-byte native pointers,
4096-byte pages and a separately admitted pathname. A copy belongs
to the six fields of the running image that supplied it. Preserve
that identity on a definite `E2BIG` or `EFAULT`. Only a complete
copy permits preparation of a replacement. A missing or inconsistent
report cannot stand for a guest error. The input path cannot authorize
an executable or settle the caller's right to read a string.

TK-DEC-434 connects the retained copy to a proposed successor. Require
the same old identity, a distinct generation within that lifetime, a
matching placement and fresh reports for the proposed generation.
Do not require the successor to be running before building its stack.
A proposed record cannot make an image visible or complete a procfs
request. The [process owner](repeated-static-exec.md#tk-vfs-process-image-001)
controls the transition and confirms startup separately. Other targets
can supply their own word and page dimensions, error representation
and [entry layout](../knowledge/x86_64/abi-and-entry.md#lk-x64-stack-001--ordinary-process-entry).

## TK-VFS-PROGRAM-IMAGE-001

TK-DEC-435 extends [image replacement](repeated-static-exec.md#tk-vfs-process-image-001)
to a separately selected immutable program. Prepare a private descriptor
filter only for a complete entry proposal matching the running source.
Retain that source, the main object, private description, byte size and
proposed generation together. Require a separate owner decision matching
all those fields before commit. The owner must have validated both files,
the stack, their backing and every other admission prerequisite together.
The proposal alone supplies no authority.

Recheck the current source, exact original table and release report.
Any disagreement preserves the current image and table with no releases.
Adopt a successful filter together with a waiting image. The old
executable is consumed. Expose neither file as running during startup.
Keep the bounded static transition separate. A mismatched startup
confirmation leaves the image waiting. A matching failure is terminal.
On success publish the new main object and size, with the original
process ID as both process and thread ID. The [thread transition](../knowledge/common/procfs.md#lk-proc-image-001--executable-lifetime)
is an owner obligation. This projection does not stop sibling threads.

TK-DEC-436 retains the auxiliary bytes from the same entry for a
confirmed successor. Compare the process lifetime, generation, both
IDs, object and size before projecting them. Require the existing
[procfs access decision](proc-directory.md#tk-linux-proc-auxv-001)
on each open. Discard transient data after installation or failure.
The serialized owner must keep only the current generation, exclude
races, guarantee label freshness and erase abandoned copies.

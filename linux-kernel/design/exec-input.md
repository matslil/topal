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

## TK-X64-EXEC-ADMISSION-001

TK-DEC-444 orders [name copying and the process limit](../knowledge/x86_64/abi-and-entry.md#lk-x64-exec-002--executable-pathname)
inside the startup module. On a name error keep the original caller,
error and pending state. Only a copied name consults the accounting
report. Require the complete caller identity and a known pending flag.
With no pending check, proceed without consulting the count. Otherwise
require the accounting owner's current excess decision. A continuing
excess preserves the flag and gives `EAGAIN`. An absent or stale answer
leaves admission unresolved.

Admission carries the original caller and copied name. It also directs
the process owner to clear that caller's pending flag before attempting
the open. The change survives any later error, including absence of the
named file. Keep this update distinct from replacing the image. Only
the serialized process owner can supply the flag, evaluate the current
resource limits and commit changes. Never infer the count from the
process identifier or from the number of tasks visible to a reader.

The [account owner](process-count.md#tk-x64-exec-account-001) binds a
fresh observation to one attempt and retains the resulting flag across
later failures.

TK-DEC-445 builds a [local search view](interpreter-lookup.md#tk-vfs-local-search-001)
from the caller's frozen directory records. Validate the tree and check
the result of selecting the working directory. Failure can leave the
previous directory intact. Using that previous directory as a fallback
would resolve a relative name against the wrong object. A missing
directory, a non-directory or an incomplete inventory yields no answer.
Keep the existing link, permission and delegation rules.

TK-DEC-446 resolves an admitted name in the matching caller's view
and asks for an execution decision only on a regular file. Preserve
any earlier name, limit or search error for the same running caller.
A later permission answer cannot replace an earlier failure. Recheck
the running image for both outcomes. Reuse the [open decision](#tk-x64-exec-open-001)
with the exact submitted name and selected file. Another target may
change error numbers and path bounds without changing the VFS walk.
Keep the existing bounded boot profile independent.

## TK-X64-EXEC-MOUNT-001

TK-DEC-570 splits [ordinary name resolution](#tk-x64-exec-admission-001)
at a filesystem handoff. The serialized process owner first adopts
the current account and clears the pending limit flag as required.
Only that confirmed running image and its admitted name may start
the [retained search](interpreter-lookup.md#tk-vfs-file-search-001).
Supply the ordinary x86-64 error numbers and forty-link budget.

Return the [mounted selection](immutable-file-description.md#tk-vfs-search-member-001)
to the same lookup. Recheck all six running fields and the original
name before using a result. The copied spelling survives even if
the link target has a different name. Retain the earliest copy or
process-limit error. A directory cannot supply a regular file check.
Require the [execution owner](#tk-x64-exec-open-001) to decide on
the exact caller, spelling, VFS object, length and permission bits.
Neither the on-volume inode number nor the replacement name can
stand in for this choice. Keep the mounted binding pinned across
the decision. Missing confirmations leave the result unavailable.

## TK-X64-EXEC-OPEN-001

TK-DEC-439 preserves [the order of file and input checks](../knowledge/x86_64/abi-and-entry.md#lk-x64-elf-006--main-prefix-and-image-types).
An admitted regular file of length zero still takes part in argument
copying. Report a copy error before inspecting the format. A successful
copy can lead to a short or empty prefix. It cannot turn an empty file
into an ELF entry proposal. Keep the positive size requirement on the
running source and the successor.

TK-DEC-440 requires the execution owner to return the same six caller
fields, spelling, selected object, length and mode as the pending
[lookup](#tk-x64-exec-lookup-001). Check the running identity again
before accepting either outcome. A zero status requires one fresh,
positive private description. A negative Linux error requires none.
Keep that error with the original caller. Conflicting or missing
answers withhold the decision. The owner must have checked the actual
credentials, file and mount permissions, and exclusion of writers.
Only the owner can attest these conditions. Mode bits alone cannot.

## TK-VFS-MAIN-FILE-001

TK-DEC-441 keeps the main program in a private [regular file](immutable-file-description.md#tk-vfs-immutable-read-001).
Match the approved selection against the backing owner's description
identity and full metadata. Require the exact length and valid octets
from the same immutable view. The owner must prevent identity reuse,
retain that view and serialize operations. No application descriptor,
alias, position update or read permission follows from this acquisition.

Keep the complete selection until release. Use the same private
reference for [positional windows](immutable-file-description.md#tk-vfs-immutable-window-001)
and as the origin of [interpreter retention](interpreter-file.md#tk-vfs-retained-file-001).
Retain an interpreter separately even when both names select the
same object. Release each reference exactly once when its last
consumer finishes, including on failure. Only the current state may
be used. A released main file supplies no identity, bytes or new
retention. A previously acquired second reference remains independent.

## TK-VFS-RANGE-MAIN-001

TK-DEC-571 extends the [private main file](#tk-vfs-main-file-001)
to a [mounted member](immutable-file-description.md#tk-vfs-search-member-001)
whose bytes are available on demand. Retain the checked member across
the namespace and permission decisions. Use its public search facts
for lookup. Keep the final mount query, kind and complete storage view
with the owner. Never reconstruct that view from a VFS object number.

After [approval](#tk-x64-exec-open-001), require an independent
confirmation of the full approved selection, the final query and all
nine storage fields. Require a regular file, the original caller
identities and spelling, and the same VFS object, size and mode.
The owner serializes the operation, prevents reuse and keeps the
same mapping and permissions pinned until release. A changed or
missing confirmation cannot acquire a reference.

Open the [range description](immutable-file-description.md#tk-vfs-range-read-001)
with the approved private description identity, signed offset maximum
and positive staging bound. An empty file is valid. Keep the live
reference private. Only its full key can confirm the file to the
[input owner](#tk-x64-exec-inspect-001). Releasing it once retires
that key. This operation neither allocates an application descriptor
nor requests bytes. The target supplies all bounds and policy.

## TK-VFS-RANGE-MAIN-WINDOW-001

TK-DEC-572 gives the [mounted main file](#tk-vfs-range-main-001)
the same [positional window](immutable-file-description.md#tk-vfs-immutable-window-001)
contract as a dense file. The startup owner must first authorize
inspection. Start one window on the current idle reference. Keep
the correlation tag, VFS object, description, offset and requested
count together. Check the identities, positive caller bound and
full signed interval before clipping to EOF. Require space for
the complete result. A smaller staging area cannot justify a
shorter answer. Zero count and EOF give an empty success.

Use the [identified provider request](immutable-file-description.md#tk-vfs-range-provider-001)
for nonempty data. Require the [complete acknowledgment](immutable-file-description.md#tk-vfs-range-advance-001)
for each piece before retaining it. Only a complete window can
return bytes with its ticket. Withhold the bytes for invalid or
incomplete requests. Keep the original file position. No application
copy, receipt or descriptor participates.

Use each returned state once. Finish or cancel the current window
before beginning another. An overlapping start discards the old
window and admits neither request. A release discards any pending
window. The owner retires outstanding storage work before reuse,
keeps the pin live, and pairs replies even across identical reads.

## TK-X64-EXEC-INSPECT-001

TK-DEC-442 derives the [input request](#tk-x64-exec-input-001) from
the approved opening, current private file and still running caller.
Require an exact match and successful process preparation. Use the
original spelling with one NUL. Never obtain a second filename,
object or size from a vector provider.

TK-DEC-443 allows the [first prefix read](elf-files.md#tk-x64-elf-prefix-001)
only after a complete copy and a matching post-copy owner decision.
Recheck the running image, retained selection and copied spelling.
A refusal reports the observed negative error for the original caller.
Keep the later policy decision on the actual prefix separate. Other
targets can use the same private reference with their own file format,
permission reports and error conventions.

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

## TK-X64-EXEC-LOADED-001

TK-DEC-582 connects the original copy to the [load session](elf-placement.md#tk-linux-elf-load-session-001).
Supply the source, selected main file and three complete byte lists
from one successful copy. A failed or unconfirmed copy supplies no
selection and no bytes. Preserve the existing error decision for
the caller.

For a completed load compare arguments, environment and filename
byte for byte with that same request, including all terminators.
Use the retained usable bounds without accepting new bounds in
the processor and task report. Reapply the source, main file,
successor and [target stack checks](elf-auxiliary.md#tk-x64-elf-stack-001).
Withhold the entire entry proposal on any difference. A placement
check alone still serves planning but cannot establish content
completion. Only the owner can keep a single session current and
authorize the [subsequent transition](#tk-vfs-program-image-001).

TK-DEC-583 checks that the current entry still matches the proposal
used to prepare the descriptor filter. Recompute the entry from the
same completed session and current reports. Require the exact source,
main file, initial entry, successor identity, stack position, words,
auxiliary bytes and ordered payload addresses and contents. For
example, a new set of random bytes can change a payload while every
descriptor key field stays the same.

Forward an independent positive owner decision only if it names that
entry and both proposals agree. Missing or changed evidence withholds
approval. Discard transient copies after commit or refusal. The owner
still checks the actual reservations, installed bytes, protection and
file identities and serializes the final transition. Equality cannot
make an observation fresh or supply that independent decision.

## TK-X64-EXEC-READERS-001

TK-DEC-594 derives the [load session's current owners](elf-placement.md#tk-linux-elf-load-session-001)
from the copied request, original file decisions and a fresh observation
of the [private readers](interpreter-file.md#tk-vfs-program-ranges-001).
Keep the approved main key, optional approved interpreter key and
[ordered versions](elf-loads.md#tk-x64-elf-load-set-001) from admission.
Never replace those decisions with the latest reader observation.

Require the running source, target and terminated filename of the
copy to agree with the main opening. Match the entire main key,
including the mode and original spelling. Check the successor belongs
to the same lifetime and has a fresh generation. For a pair require
the exact interpreter key, including its link to the main description
and its own distinct description. A direct load requires both records
to omit that key.

Project the observed object, description and size in main-first order.
Compare the whole list with the admitted versions before returning
any owner fields. Missing or inconsistent evidence yields no caller,
successor or versions. In particular losing both interpreter keys
cannot turn an admitted pair into a direct load.

Repeat this check for each request and response, even for zero fill,
and again before the final handoff. The session still checks its
original successor and placement. The owner must serialize reports,
hold the original approvals current, prevent reuse and retire failed
work. Equality of records cannot prove these conditions.

## TK-X64-EXEC-STACK-001

TK-DEC-593 tracks [private stack pages](elf-auxiliary.md#tk-x64-elf-stack-page-001)
for a single prepared entry. Start with an unused range of positive
tickets with an exclusive limit. Reject insufficient capacity before
offering any work. Visit the occupied pages in increasing order,
including any page containing only alignment space. Bind the lifetime,
successor generation, next ticket and page base together.

Recheck the [complete proposal](#tk-x64-exec-loaded-001) for every
request, candidate, observation and final decision. Require the exact
key for the supplied fresh zero page. Retain the expected contents
privately. The owner returns the same key and an independent observation
of all 4096 bytes. No omitted page, shorter observation, wrong byte,
duplicate or stale key may advance the session. A failed stage or
failed confirmation cannot supply subsequent work or approval.

After confirming the last page, require a separate current report
that the owner still holds the whole private stack through this
final key. Reapply the full entry comparison and independent approval
decision before forwarding the change to the descriptor owner.
The [file handoff](elf-placement.md#tk-linux-elf-page-handoff-001)
must still be current. A descriptor key alone cannot attest to
either construction.

The owner serializes the operation, prevents ticket reuse, discards
superseded values, verifies actual storage, and frees all temporary
pages on refusal. The comparisons cannot create those guarantees.
The stack remains private and non-executable. Guards, unused storage,
live initialization and the transition remain separate obligations.

## TK-X64-EXEC-STACK-HANDOFF-001

TK-DEC-634 makes the [holding report](#tk-x64-exec-stack-001)
checkable for every page before forwarding the independent owner
decision. A last key alone cannot detect a change to an earlier
page after its confirmation.

Require enough private slots as well as enough tickets before
starting. Compare each capacity with the occupied page interval,
including alignment space. Do the arithmetic on exact integers.
Never expand the declared capacity into an allocation. Retain the
confirmed keys and full page values in increasing address order,
adding one row only after a successful independent confirmation.
Keep this history with the pending work and the final entry.

Require both the last key and an independent current report of
the whole stack. Match every row, including its lifetime, generation,
ticket, base, and all 4096 bytes. Reject missing, duplicated, reordered
or extra pages. A change to unused padding or a page occupied only by
alignment space also invalidates the report. Require the existing
full entry comparison, current file handoff and independent approval.
On disagreement supply no descriptor approval. The running process
and descriptor table stay with their existing owner.

These immutable observations give no authority over live frames.
The owner must keep the storage private and non-executable, serialize
the final observation with publication and dispose of transient
values. Other targets use their own stack layout and page width.

TK-DEC-651 checks the owner's new [complete slot
observations](elf-placement.md#tk-linux-elf-slot-receipt-001) at
handoff. Count the occupied pages in the current plan, including
alignment space. Require exactly that many records in increasing
address order. Starting at the original file page count, advance
one slot per page in the same reservation. Starting at the first
stack key, advance one ticket and 4,096 bytes per page. Require
both stored tickets to equal the expected page ticket.

On any failure withhold the entire list. Pass the observed keys
and payloads to the existing stack approval with the independent
last key, permissions, backing runs and owner decision. This step
checks the shape and identity of the inventory. Approval still
compares every byte to the confirmed stack and rechecks the full
plan. The file owner must recheck its own slots as well.

## TK-X64-EXEC-STACK-SUPPLY-001

TK-DEC-636 takes the [remaining file image supply](elf-placement.md#tk-linux-elf-image-supply-001)
and the loaded program from one delivery. Prepare the entry from that
program and the original copied request. Start the stack only if the
supply names the same lifetime, successor generation and 4096-byte
page width. Consume one slot and one ticket per occupied stack page,
starting at the first unused piece ticket. The exclusive end bounds
the whole operation. An absent supply or exhausted budget cannot
start a stack.

Retain the supplied interval and capacity through each confirmation.
At [stack handoff](#tk-x64-exec-stack-handoff-001), repeat the file
delivery with current readers and observations. Recompute the entry
and require the same six supply fields, including any surplus. An
identical descriptor key, entry and stack contents cannot compensate
for an absent or different reservation. A repeat observation checks
the original grant. It cannot grant the same slots or tickets again.
Only the live owner can ensure that both deliveries refer to one
serialized allocation and dispose of the unused suffix.

## TK-X64-EXEC-STACK-PLAN-001

TK-DEC-638 binds the [stack operation](#tk-x64-exec-stack-001)
to a complete [file delivery](elf-placement.md#tk-linux-elf-image-supply-001).
Use the copied request, that delivery and current processor and task
observations to prepare one plan. Derive the entry from its loaded
program and validate the remaining grant against that entry. Keep
the exact usable byte interval, the initial page key, the exclusive
ticket limit, the number of supplied slots and the end of the last
occupied page. No page key or entry follows from an invalid plan.

At each request, stage, offer, confirmation and final decision,
require a plan from the current delivery. Match all retained fields
and the complete [entry](#tk-x64-exec-loaded-001) against the original.
Changing an unused part of the window can leave every stack byte,
page key and descriptor key unchanged. That is still a different
reservation. A larger grant cannot replace the original during a
write. Withhold the page or approval on any difference. Discard a
failed confirmation. The final decision still needs the complete
independent page report and owner approval.

The storage owner must repeat delivery from the same private image
with current readers and observations. It must serialize the checks
and keep all backing private. Neither a plan nor equality of two
plans proves those facts. Other targets can apply the same checks
with their own page size and startup layout.

## TK-X64-EXEC-STACK-LAYOUT-001

TK-DEC-642 binds the [stack plan](#tk-x64-exec-stack-plan-001) to
the [file layout](elf-placement.md#tk-linux-elf-image-layout-001)
that supplied its entry. Require nonempty versions and segment rows
from the successful delivery. Retain them with the usable byte window.
At each plan comparison check the complete ordered lists. Include the
interpreter even when the main entry and descriptor key are unchanged.
Check every segment field, including the original table index and flags.
Do not accept an extra or missing row.

A different delivery can form its own valid plan. It cannot continue
an earlier one, confirm its pending change or approve its publication.
The same comparison applies to direct loads and pairs. The file owner
still verifies storage and serialized ownership for every new delivery.

TK-DEC-645 also retains the [storage reservation](elf-placement.md#tk-linux-elf-image-storage-001)
through every stack operation. Require its lifetime and generation
to match the unused supply. Require a positive first ticket and file
page count, with at least one spent ticket per file page before the
first stack ticket. A changed first ticket or occupied count cannot
continue a stack even when the remaining capacity, entries, layouts
and stack keys agree.

TK-DEC-647 extends the [file slot check](elf-placement.md#tk-linux-elf-image-slot-001)
to the stack. For each staged page under the same plan, take the
original reservation and add the number of already confirmed stack
pages to the file slot count. Require the owner's independent slot
observation alongside the page key and complete contents. Withhold
the slot when there is no staged change or the plan has changed.
Reject a mismatched slot before advancing. Never derive the stack
slot from the number of file pieces or the stack ticket alone.

TK-DEC-649 uses the [same word encoding](elf-placement.md#tk-linux-elf-slot-words-001)
for an occupied stack page. Require both the original plan and the
pending page key. The 4,096-byte blank checked by the stack builder
supplies 512 zero prior words. Keep the reservation's first file
ticket and use this page's ticket for both its key and single write.
Withhold all words when the plan, key or offer fails.

TK-DEC-662 couples the [requested rights](elf-placement.md#tk-linux-elf-transfer-access-001)
to that checked transfer. All occupied x86-64 stack pages request
read and write access with execution disabled, including a page
occupied only by alignment padding. No transfer or access request
is issued for unused capacity.

TK-DEC-650 takes a [complete slot observation](elf-placement.md#tk-linux-elf-slot-receipt-001)
for each stack confirmation. Require the 4,096-byte payload and
the same first and current page ticket. Compare the observed
reservation, slot, page key and bytes with the pending change
under its original plan. A different ticket cannot confirm a
stack page even if the entire payload agrees.

## TK-X64-EXEC-STACK-ACCESS-001

TK-DEC-644 requires a complete observation of entry permissions
before forwarding [stack approval](#tk-x64-exec-stack-handoff-001).
Offer the [requested ranges](elf-placement.md#tk-linux-elf-image-access-001)
only after the last stack page has been confirmed. Require the
same current [layout](#tk-x64-exec-stack-layout-001), entry and
grant. Use the occupied stack pages, including alignment gaps,
from that plan and the x86-64 width of 4096 bytes. Do not extend
the range over unused stack capacity.

The storage owner must independently check the whole private
image and supply its observed ranges together with the last key
and stack pages. Require the exact ordered start, exclusive end
and read, write and execute decisions of every segment and the
stack. Recompute the expected ranges from the retained plan.
An empty result cannot pass, even with an empty report. A mismatch
withholds the descriptor decision. Retain all existing checks of
page contents, ownership, the current entry and separate approval.

The owner cannot use the request as its own receipt. It must keep
the verified instance private and stable, check guards and unused
ranges, and refuse any rights the target cannot realize. A matching
record alone cannot prove those properties, identify backing frames
or perform a transition.

TK-DEC-646 additionally requires the [slot comparison](elf-placement.md#tk-linux-elf-image-backing-001)
for the same retained reservation, requested ranges and confirmed
stack count. Use 4096-byte pages for x86-64. An accurate list of
permissions cannot compensate for a missing slot or a run from a
different reservation. Keep every earlier access, page, entry and
descriptor check.

For the [inactive image handoff](elf-placement.md#tk-linux-elf-inactive-space-001)
return the lifetime, successor generation, first file ticket, file
page count, confirmed stack page count and requested ranges together.
Use the retained file reservation and count the pages held after the
last confirmation. Preserve the difference between unused capacity
and occupied alignment pages. A pending stack, a changed plan or
missing ranges withholds the entire request. The provider retains
its own identity, construction and independent observations.

TK-DEC-661 requires the x86-64 owner to recheck the complete
inventory before issuing a [construction request](elf-placement.md#tk-linux-elf-construction-request-001).
Use the held file reservation to separate the previously confirmed
file records from the stack. Compare the file prefix exactly,
including the latest piece tickets. Check all remaining headers,
keys and bytes against the original held stack and the current
plan, including any page occupied only by alignment padding.
Require the owner to match the lifetime, successor and first
ticket and to name a valid provider and construction.

Only a complete match supplies the file and stack counts and
requested ranges for construction. Do not infer the split from
input lengths or a provider's proposed slots. The common frame
and access checks still apply before construction. Repeat the
[launch comparison](#tk-x64-exec-launch-001) after the independent
walk. A request cannot approve descriptor replacement.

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

## TK-VFS-IMAGE-INSTALLATION-001

TK-DEC-656 binds [program replacement](#tk-vfs-program-image-001)
to a particular [inactive construction](elf-placement.md#tk-linux-elf-inactive-space-001).
Two attempts can propose the same program and generation. A delayed
observation from the first must never commit or start the second.

Before checking the provider's report, retain the expected lifetime,
successor generation, first file ticket, frame provider and construction
identity with the prepared descriptor change. Require five positive
unsigned 64-bit values. The first two must match the lifetime and
successor in the proposed program key. An invalid preparation offers
no releases. Keep the table, current image and private construction
stable through the decision.

Require both the independent [stack approval](#tk-x64-exec-stack-access-001)
and the complete [handoff](elf-placement.md#tk-linux-elf-inactive-space-001)
from the same decision. Compare all five handoff fields with the saved
expectation. Recheck the original program key, live source, descriptor
table and exact release report. A mismatch preserves the current image
and table without releasing any reference. On success adopt the filtered
table together with a waiting program bound to the construction.

Keep the executable hidden until the process owner confirms startup
for that exact construction. A shorter receipt naming only lifetime and
generation cannot finish this transition. Ignore a crossed confirmation.
A matching success publishes the successor. A matching failure ends the
image without restoring the old program or repeating descriptor releases.
Leave the earlier program and bounded static startup protocols separate.

This comparison grants no mapping authority. The serialized owner must
guarantee freshness, exclusive preparation, indivisible adoption and
actual startup or retirement. Other targets can use the same identities
with their own translation and cache completion rules.

## TK-X64-EXEC-LAUNCH-001

TK-DEC-657 carries one approved entry from the [checked inventory](elf-placement.md#tk-linux-elf-inactive-space-001)
to [installation](#tk-vfs-image-installation-001). Compare the lifetime,
successor and first file ticket with the plan. Require the exact file
records that established delivery as the prefix of this inventory.
Both observations must come from their existing file and frame checks.
Use the plan's file count to split the records. Check the entire
remaining suffix against the occupied stack, including the last
confirmation, permissions, backing and independent program approval.
Extra records, changed file bytes or a missing owner withhold the result.

Carry the approved program key, construction, initial instruction
position, stack position and saved auxiliary bytes together. Take all
three startup values from the same checked entry. A dynamically loaded
program starts at its interpreter while the main entry remains in
`AT_ENTRY`. Keep arguments, environment and entropy out of this result.
Only the serialized process owner can adopt it, after validating all
live bindings. The positions describe an x86-64 layout. They confer
no memory access or right to enter a process.

## TK-VFS-IMAGE-LAUNCH-001

TK-DEC-658 commits the [approved entry](#tk-x64-exec-launch-001)
with the [descriptor change](#tk-vfs-image-installation-001).
Require the matching key, construction, current image, original table
and complete release report. Positions must be nonnegative and the
saved vector must be a nonempty sequence of octets. The target checks
its own address range, stack alignment, permissions and vector layout.
If any prerequisite fails, retain the original table, executable and
any previously saved vector. Return no releases or startup request.

While waiting, expose only the construction and both positions to the
process owner. Keep the executable and vector unavailable. Require
an exact receipt for all three fields, including on failure. Earlier
confirmation protocols cannot finish this launch. A matching failure
ends the image. A matching success publishes the successor and its
own vector, dropping the startup request. Do not accept another
entry proposal to obtain these bytes. Apply the existing
[procfs permission check](proc-directory.md#tk-linux-proc-auxv-001)
on every open. Preserve the running image across refused later
program changes. Leave bounded static replacement separate.

This decision cannot prove that the target installed the accepted
positions or made the process runnable. The process owner must
serialize adoption with the descriptor table and preserve the
construction across installation and confirmation.

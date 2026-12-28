# Proposed ELF positions

[TK-MAP-ELF-001](linux-to-topal-mapping.md#processes-security-and-isolation)
needs two separate answers. Can the proposed final pages coexist?
Which file supplies each startup value? The [Linux 7.2.9 record](../knowledge/x86_64/abi-and-entry.md#lk-x64-elf-008--placement-and-entry-roles)
explains the distinction. This policy works with immutable integers
from the [load readers](elf-loads.md). It never chooses an address,
touches the described memory or grants any right. The [bounded static
plan](bounded-static-elf-load-plan.md) and its qualification remain
unchanged.

## TK-LINUX-ELF-PLACEMENT-001

TK-DEC-421 checks a proposal naming the file object, description
and first page. Start from the original reader input, recompute
the [checked rows](elf-loads.md#tk-linux-elf-intervals-001) and
use their own summary. Missing or stale input cannot become a
default position. The domain supplies a page size, inclusive floor
and exclusive ceiling. Both bounds are page aligned. The ceiling
also bounds the original layout in this profile.

Subtract the first declared page from the proposed one with exact
signed arithmetic. Fixed images require zero difference. A movable
image can move in either direction. The difference must preserve
the page size and every supported segment alignment. Checking
against their maximum suffices because each is a power of two,
except for the no-restriction forms zero and one.

Keep every file interval, flag, index and alignment. Shift both
page bounds, memory start, zero tail and memory end by the same
amount. Shift a covered entry and a translated table address with
their file. Keep absent observations absent and preserve the
whole-table indicator. Prove the final page bounds are inside the
domain before returning any row. A common shift preserves order,
internal disjointness and byte containment.

TK-DEC-422 checks each occupied interval as a nonempty half-open
range of complete pages inside the domain. Reject any intersection
with a final load page, including a zero-only page. Adjacent ranges
are disjoint. A gap in the image remains a gap. This check covers
only final pages. The allocator must separately validate temporary
reservations, alignment, address selection, current ownership and
publication at the time of use.

## TK-LINUX-ELF-PROGRAM-001

TK-DEC-423 derives the expected order of file identities from the
[accepted file decision](elf-files.md#tk-x64-elf-files-001), before
asking for the current inputs. Require the exact main file followed
by the exact interpreter if selected. A missing interpreter cannot
turn a two-file choice into a direct one. Both descriptions must
be distinct even when the file objects coincide.

Apply the same domain to both proposals. For the interpreter include
the final main pages among the occupied ranges. Withhold the pair
on failure. A source transaction still has to retain the same
versions and ensure that every supplied observation is current.

TK-DEC-424 separates the main entry and complete program table from
the initial entry and interpreter displacement. Require covered
entries and complete main table coverage for this observation.
Leave the interpreter's own header table out of the main file's
startup values. Keep a signed displacement as an exact number until
the target decides whether and how to represent it. A native
auxiliary vector, stack, relocation, TLS, RELRO and transfer of
control require separate qualification.

## TK-LINUX-ELF-SEGMENTS-001

TK-DEC-577 derives work for the [declared file bytes and zero tails](elf-loads.md#tk-linux-elf-intervals-001)
from a successful placement. Match the [current file versions](elf-loads.md#tk-x64-elf-load-set-001)
in order before starting. Visit the program first, then its interpreter
if present. Within each file retain the original table indices. Describe
positions relative to the start of each segment. Keep the placement
private to the owner. A position carries no address or write authority.

The owner supplies a positive maximum piece size and an unused range
of positive tickets with an exclusive end. Request one piece at a time.
Bound it by the remaining file bytes or the remaining zero tail and
the owner's limit. Also stop at the [destination page boundary](#tk-linux-elf-page-piece-001).
Never cross between the two or into another segment.
Only a file piece requests a [private read](exec-input.md#tk-vfs-range-main-window-001).
A zero-only segment starts with a zero request. Issue a new ticket
for every piece, including zeros. Exhaustion before completion fails
the plan. No list proportional to a declared byte size is needed.

TK-DEC-578 checks the current versions and the entire piece on reply.
Require the ticket, object, description, table index, displacement,
count and source kind. For a file piece require a matching positional
read ticket, a complete byte result and an identical independent
observation of the staged data. For a zero piece require no read
ticket or source bytes and an observation of exactly that many zeros.
Only a matching receipt can advance. Reject stale, partial, excess
and contradictory replies. A failed plan cannot resume. Recheck
both versions when observing completion.

TK-DEC-579 retains the original placement through every piece.
Two valid placements may name the same file versions and request
identical data while assigning different page ranges. Return the
retained placement only after the final piece and a fresh version
check. Never recover the layout from the versions or ask the caller
to supply a replacement. A Boolean completion check answers only
whether that result is available. The retained layout still depends
on the owner keeping the files pinned and the placement current.

This is a portable check on logical content. The live owner must
serialize work, bind each ticket to the same placement and pins,
verify actual storage and abandon partial work on failure. Page
padding, gaps, allocation, erasure, permissions, cache maintenance
and publication remain separate obligations. No receipt activates
a mapping, authorizes entry or changes the [bounded static copy](bounded-static-elf-payload-copy.md).

## TK-LINUX-ELF-FILE-SPANS-001

TK-DEC-627 exposes the storage work of a fresh [segment plan](#tk-linux-elf-segments-001)
without expanding the pieces. Require the exact ordered file versions,
zero displacement in the current row and the complete original row
list. A later row can also begin at displacement zero. A missing,
partly consumed, completed or stale plan supplies neither file.

Return a main entry and an interpreter entry if selected. Keep the object,
description and size, page width, actual piece limit and one
file offset and stored length per load row in table order. Retain
repeated offsets and a zero length for a zero-only row. Exclude
memory tails, page padding and unreferenced file bytes. The placement
checks ensure that the offset within each page is the same in
the file and in the destination.

The [storage owner](root-block.md#tk-ext4-piece-demand-001) can
count the block visits for the proposed reads. This observation
neither advances the plan nor grants storage. It does not prove a
sufficient piece budget, current permissions or successful delivery.
Use the same plan for the subsequent reads and check every receipt.

TK-DEC-629 lets the [private page builder](#tk-linux-elf-private-page-001)
supply these spans from its own admitted session. Check the original
caller and successor as for [each piece](#tk-linux-elf-load-session-001).
Require the initial state with no confirmed page or ticket. Apply the
same fresh plan and ordered version checks to the retained plan.
On any mismatch withhold both entries, including when a short
[piece grant](#tk-linux-elf-page-demand-001) prevented admission.
Observing the spans leaves the first request pending. The owner
still checks the independent block grant and the reader answers.

## TK-LINUX-ELF-RESERVATION-001

TK-DEC-580 checks the proposed [stack window](elf-auxiliary.md#tk-x64-elf-stack-001)
and both files in one domain. Supply the existing occupied pages
before adding the stack. The usable window has a positive first
byte and an exclusive upper bound. It can start or end inside a
page. Require a nonempty window inside the domain. Round its bounds
outwards using the supplied page size. Reject an intersection with
any occupied page. Adjacency is allowed.

Add these pages to the exclusions for [both placements](#tk-linux-elf-program-001).
A gap between file pages can hold the stack when it is otherwise
free. A page containing even one declared byte of a segment or its
zero tail cannot. Recheck the ordered versions against the result.
Retain the complete placement and the exact usable bounds together.
Page rounding cannot add usable bytes to the stack.

The owner supplies a consistent snapshot including other reservations,
guards and target limits. The result describes proposed positions.
Live reservation, protection, initialization and rollback remain with
the owner. Other targets can supply a different page size and stack
layout. No target-specific alignment or payload sizes enter this check.

## TK-LINUX-ELF-LOAD-SESSION-001

TK-DEC-581 binds the [reserved program](#tk-linux-elf-reservation-001)
to a complete [copied request](exec-input.md#tk-x64-exec-input-001)
and the proposed process generation. Retain the source identity,
selected main file, copied arguments, environment and name, usable
stack bounds and distinct successor in that lifetime. Require the
same source, ordered file versions and a complete startup proposal
before requesting the first [segment piece](#tk-linux-elf-segments-001).
This path needs a covered entry and table. The separate content
inspection path can check a read-only layout without entry coverage.

On each request, reply and final observation require a fresh report
of the same source, successor and file versions. An unavailable or
stale observation grants no request or result. A mismatched reply
ends the session. At completion derive startup fields from the retained
placement. Return the proposal, exact stack window and copies together.
Withhold every field on failure or while work remains. The target still
checks the copied request and its own entry rules.

The owner serializes the operation. It discards superseded values,
keeps the original approvals and reservations current, prevents ticket
and identity reuse and erases rejected copies. No record can attest
to its own freshness or authorize a process transition.

## TK-LINUX-ELF-TRANSFER-001

TK-DEC-587 starts one [session](#tk-linux-elf-load-session-001) from
the current load inputs, reservation offer, copied request and
owner observations. Use the same file versions for reservation and
the first piece. A successful placement without entry coverage
still cannot start this operation.

Before offering data for private staging, check the current session
and the [reader answer](interpreter-file.md#tk-vfs-program-ranges-001).
Require the exact ticket and a full list of octets for a file piece.
For a zero tail require both fields absent. Keep the session, ticket
and checked bytes together. Never synthesize a file response or
allocate a list of zeros from the declared size. A missing or
invalid answer leaves no transfer.

Recheck the current owners before exposing the piece and its bytes.
The zero flag and count specify a zero piece. An absent piece permits
no staging at all. The owner returns the complete piece identifier
and an independent observation of the staged data. Compare against
the retained source using the [segment receipt rules](#tk-linux-elf-segments-001)
and current owners. The reply cannot replace the original source.
Discard the transfer after one reply. The owner must serialize
delivery, retire earlier values, abandon failed sessions and check
the actual staging destination separately.

## TK-LINUX-ELF-PAGE-PIECE-001

TK-DEC-588 keeps the placed segment start, page width and original
flags with each [segment row](#tk-linux-elf-segments-001). For the
next byte at segment displacement `used`, let `position = start + used`.
Round that position down to the containing page. Retain its base,
width, the offset within it and the original flags with the piece.
The offset is independent of the file offset used by the reader.
Stop at the earliest of the owner's limit, the page end and the
remaining bytes of the current source kind. Consume a separate ticket
for every piece, including a continuation on the next page.

Use the retained placement for both direct and paired programs.
An unavailable piece has no destination. No address or page
permission follows from these numbers. The [bounded static loader](bounded-static-elf-payload-copy.md)
continues to use its own qualified plan.

## TK-LINUX-ELF-PAGE-DEMAND-001

TK-DEC-595 counts the private pages and [piece tickets](#tk-linux-elf-page-piece-001)
for one [reservation](#tk-linux-elf-reservation-001). Require the
same ordered file versions and a positive maximum piece size. Report
three numbers in order, the distinct segment pages, file pieces and
zero pieces. The separate stack reservation and storage block tickets
are outside these totals. Counts alone grant no storage or entry.

For each placed segment, count the pages touched by its whole
memory interval once. Segments in this profile have disjoint page
sets. Count pieces separately for the file interval and the zero
interval. Each starts at its own position in the destination page.
An empty interval needs no tickets. Split a nonempty interval into
its portion of the first page, any whole subsequent pages and the
final remainder. For each portion of length `n` count
`ceil(n / limit)` tickets. Multiply the whole-page count by
`ceil(page / limit)` even when the limit does not divide the page.

Use exact integers and count each retained segment once. A
declared memory span cannot require allocating one
record per page or ticket. A size estimate does not confirm delivery,
actual allocation or sufficient space in the live owner.

TK-DEC-596 checks the private page builder's ticket grant before
requesting any data. Given a positive first ticket and exclusive
stop, add the file and zero piece counts to the first ticket.
Reject missing demand, a nonpositive total or a sum above the stop.
Use that sum as the exclusive bound of the construction even when
the grant has space left. A larger grant cannot hide a missed
boundary in the calculation. The per-piece checks and the separate
[entry requirements](#tk-linux-elf-load-session-001) still apply.

This admission rule concerns the private page builder. A standalone
logical [segment comparison](#tk-linux-elf-segments-001) can still
inspect a prefix with a short grant and must refuse completion on
exhaustion. The owner retains control of unused tickets and supplies
the [unused suffix](#tk-linux-elf-image-supply-001) for
[stack construction](exec-input.md#tk-x64-exec-stack-supply-001).

## TK-LINUX-ELF-TICKET-RANGE-001

TK-DEC-637 makes the ticket calculation available for a separate
[numeric compilation check](../../docs/systems-profile.md#owned-runtime-for-pure-numeric-libraries).
Use the same calculation as [page admission](#tk-linux-elf-page-demand-001).
Given the first ticket, file piece count, zero piece count and
exclusive stop, require both counts to be nonnegative and at least
one to be positive. The first ticket must be positive. Accept exactly
when the sum of the first three inputs is at most the stop.

The portable calculation uses exact integers. For four unsigned
64-bit arguments the two counts can total 65 bits and adding the
first ticket can require 66. A target with a different word width
must establish its own bounds. The Boolean answer grants no tickets.
Admission still requires a current reservation and a positive page
count. It uses the exact end from the same calculation.

## TK-LINUX-ELF-PRIVATE-PAGE-001

TK-DEC-589 builds private page contents from the [checked reader answer](#tk-linux-elf-transfer-001).
Begin with a new reservation and load session. The page owner must
not adopt a partially checked logical session. Keep one previous
page at most. Distinct segments cannot share a page in the current
[interval profile](elf-loads.md#tk-linux-elf-intervals-001).

For each piece the owner supplies the current private page as a list
of exactly the proposed width. Its key is the proposed lifetime and
generation, ticket of the first piece on this page and placed page
base. Use a fresh zeroed page on the first piece at each base. A
continuation must present the same key and the complete previously
confirmed bytes. Require the current source, successor, files and
[destination](#tk-linux-elf-page-piece-001). Check the supplied
length before slicing. No declared length alone can allocate a page.

Replace only the selected interval with the checked file bytes.
An explicit zero piece retains the already zeroed interval. The
owner must keep these pages private and non-executable. The flags
describe the proposed final segment only. This construction checks
zero padding in private storage. It does not settle the Linux-visible
contents of file mappings outside the declared segment.

Recheck the live owners before offering the candidate or accepting
a reply. Require a separate observation of the entire page with the
same key, destination and piece. Compare every byte, including any
padding and earlier pieces. Pass the observed interval through the
ordinary [receipt check](#tk-linux-elf-segments-001) before advancing.
Withhold the startup proposal on failure or while work remains.

The storage owner serializes the operation, prevents ticket reuse,
binds the key to unique storage, retains all completed pages and
discards the construction on failure. Live allocation, revocation,
permissions, rollback and installation still require owner evidence.
These byte lists cannot serve as mapping capabilities.

## TK-LINUX-ELF-PAGE-HANDOFF-001

TK-DEC-590 distinguishes [page construction](#tk-linux-elf-private-page-001)
from the ownership check for [entry approval](exec-input.md#tk-x64-exec-loaded-001).
The completed construction supplies a planning result. To use it
again at approval, obtain a separate report from the storage owner.
The owner supplies this report only if it still holds the complete
private construction and the stack reservation for this operation.
It must check the actual pages and their identities and keep them
stable through the decision. Missing evidence means no receipt,
even when the owner can still name the rows.

Check the last confirmed page key and the last confirmed piece
ticket separately. The key names the first ticket on that page.
The last piece can be a zero tail that changes neither the key
nor the bytes. A report from before that tail cannot suffice.
Require the exact usable stack bounds and one row per segment in
the original [load order](#tk-linux-elf-segments-001). Compare the
object, description, table index, file offset, stored length, total
length, placed start, page width and flags in every row. This
preserves gaps and zero-only segments. A single row can describe
many pages. Do not expand an untrusted length into a list of pages.

Derive the expected rows from the completed placement, never from
the owner's report. Recheck the caller, successor and file versions.
On any discrepancy withhold the entire result, including copied
data. An agreeing report permits rechecking the entry. Independent
approval and the live checks on storage, protection and publication
remain necessary. A tuple cannot establish actual possession of
the pages or prove a report fresh.

## TK-LINUX-ELF-PRIVATE-IMAGE-001

TK-DEC-632 checks the complete private image at the [storage
handoff](#tk-linux-elf-page-handoff-001). The storage owner supplies
the number of available page slots before the first read. Use the
[page and piece counts](#tk-linux-elf-page-demand-001) for the same
reservation, current file versions and piece limit. Refuse insufficient
space or tickets. Only start from a new reservation. Never expand a
declared length into a list of empty pages.

Retain the [page builder](#tk-linux-elf-private-page-001) and a separate
sequence of completed page observations in construction order. The
builder still keeps just its current page. When a checked change moves
to a new key, save the previous page's key, last confirmed piece ticket
and complete contents. On the same key, keep just the latest confirmed
version. A zero piece can advance the last ticket without changing any
bytes. While a change awaits confirmation, withhold the next read and
the completed image. A failed stage or confirmation discards the result.
Neither an earlier builder nor another change can replace the one held
for this confirmation. Expose the initial file spans, next piece and
staged offer through the image owner. Keep its page builder internal so
the only result operation on this owner checks the complete inventory.

At handoff require a fresh observation of every retained page, including
the final one. Check the original page count, order, lifetime, generation,
first ticket, base, last ticket and every byte, including padding. Require
the independent last receipt, usable stack window, complete segment rows
and current owners as before. On failure withhold the proposal, bounds
and copies together. A single segment can occupy several slots. Distinct
segments and files can have gaps between their pages.

The sequence describes logical storage. It grows only as the owner
provides complete observations and is bounded by the admitted page
count. It grants no access to a physical frame. The live owner must
still bind slots to distinct private frames, serialize updates, keep
the observations current, erase abandoned data and control installation
and final permissions. These rules use the target's supplied page width.

## TK-LINUX-ELF-IMAGE-STEP-001

TK-DEC-639 tells the storage owner which observation the
[private image](#tk-linux-elf-private-image-001) needs next. An
absent file read alone cannot distinguish these cases.

| State with current owners | Next action |
| --- | --- |
| No construction remains | Discard the attempt and retire its resources. |
| Pending file piece | Request only the designated file bytes. |
| Pending zero piece | Prepare the zero fill without a file read. |
| Staged change with a current offer | Obtain an independent observation of the written page. |
| Completed load with matching page and ticket counts | Obtain the full storage report. |
| Any other combination, including lost ownership | Withhold all work and abandon the attempt. |

Use the same load, offer and owner checks as delivery. A lost
observation of an existing construction is distinct from a failed
transition that returned no image. Neither permits continuing.
Recheck the live inputs when acting on the answer. The step cannot
confirm a page, consume a ticket, replace the full storage report
or authorize an entry. It carries no addresses, bytes or authority.

## TK-LINUX-ELF-IMAGE-DISPATCH-001

TK-DEC-640 separates the two ways to obtain bytes for a
[private image](#tk-linux-elf-private-image-001). Recompute the
[pending work](#tk-linux-elf-image-step-001) from the current image
and owners. Never act on a saved step alone.

* For a file piece, pass the ordered list of all current file versions
  and the exact read ticket together to the reader. Include the other
  file even when the ticket names only one. Withhold the entire request
  in every other state. Staging still checks the returned ticket and data.
* For a zero piece, stage the change locally against the current
  private page. The caller supplies no file result. Refuse this operation
  for any other step, including an outstanding page observation.

Both paths require the usual independent page confirmation before
advancing. Neither provides an alternate route to delivery.

## TK-LINUX-ELF-IMAGE-BACKING-REQUEST-001

TK-DEC-665 selects the backing observation for the [next file or
zero piece](#tk-linux-elf-image-dispatch-001). Recheck the live
caller, successor and file versions before requesting backing and
again when using it. Return the page key, width and previous piece
ticket together. Withhold the entire request while waiting for a
write receipt, after completion and on failure or loss of ownership.

At a new page base use the current successor, piece ticket and base
for the key. Zero in the previous-ticket field denotes a fresh page
because the load session issues only positive tickets. Require the
owner's corresponding key and exactly one zeroed page. For a piece
on the preceding page keep its first key and request its most recent
confirmed ticket, even when a zero fill did not change the bytes.
Require the owner to supply that key and the [whole verified slot
record](#tk-linux-elf-slot-receipt-001). Check its reservation, slot,
page identity, current ticket and bytes against the retained state.
Never use a bare payload for a continuation.

Keep the existing source and page checks for both kinds of piece.
The request cannot confirm a store, reserve a slot, authorize access
or change the bounds. A mismatched response discards the attempt.
Page width comes from the placement, independently of target ABI.

## TK-LINUX-ELF-IMAGE-WRITE-001

TK-DEC-666 retains the next piece and its destination before
[preparing the page](#tk-linux-elf-image-backing-request-001).
Keep these request fields alongside a successful staged change.
A failed request or preparation yields no pending write. Issue
the [transfer](#tk-linux-elf-slot-words-001) only from that change
after checking the live owners. Preserve its requested permissions.

To finish, take only the pending write, current owners and the
[independently observed record](#tk-linux-elf-slot-receipt-001).
Use the saved request to check that record against the staged
change. A payload cannot substitute for a receipt even when the
write left all bytes unchanged. Discard the attempt on a missing
write, lost ownership, wrong ticket or any other failed check.
Require a new inventory at delivery. The caller still serializes
the exchange and prevents reuse of an old pending write.

## TK-LINUX-ELF-IMAGE-INVENTORY-001

TK-DEC-668 asks for fresh [slot records](#tk-linux-elf-slot-receipt-001)
when the [image step](#tk-linux-elf-image-step-001) requires its final
storage observation. Require current ownership, completed pieces and
the original page and ticket counts before exposing the request.
Return the lifetime, successor generation, first file ticket, number
of occupied file slots and target page width together. Take the key
from the first confirmed page and the width from the retained final
page. For a single page use its initial key even when later pieces
changed its ticket. Exclude unused capacity and stack slots.
Withhold the request for widths outside the slot transport.

On receipt derive the request again with the current owners. Require
the exact count before decoding any pages. Use only the requested
width. Require the complete matching reservation in slot order.
Check the full [private image](#tk-linux-elf-private-image-001)
including the independent last receipt, segment rows, every page
key, last ticket and byte. Withhold all delivery fields on failure.
An inventory request does not complete delivery or authorize a read.
The owner must keep the original backing pinned and take fresh
observations without intervening writers.

## TK-LINUX-ELF-IMAGE-LAYOUT-001

TK-DEC-642 carries the checked layout across the
[file handoff](#tk-linux-elf-private-image-001). Deliver the complete
ordered versions and the exact segment rows with the loaded program
and [remaining supply](#tk-linux-elf-image-supply-001). Use the versions
and rows just checked against the same completed placement. Withhold
both lists when delivery fails. A zero-only segment is still a row.

The entry, table address and number of remaining slots alone cannot
identify the file layout. Two programs can have those same observations
with different interpreter sizes or different flags on a data segment.
Keep the compact rows through [stack construction](exec-input.md#tk-x64-exec-stack-layout-001).
This adds no page copies or access rights. The live owner must still
retain the original image, compare every page at handoff and keep
permissions and storage current.

## TK-LINUX-ELF-IMAGE-STORAGE-001

TK-DEC-645 identifies the occupied part of the [page reservation](#tk-linux-elf-image-supply-001)
when the file owner delivers the image. Keep the lifetime, successor
generation and first file ticket from the first confirmed page key.
Include the count of confirmed file pages, in construction order.
Derive these values from the same complete inventory that passed the
[byte and ticket comparisons](#tk-linux-elf-private-image-001).
Withhold the entire observation if that handoff fails.

The owner reserves logical slots in order, starting at zero. Bind the
first slot for a page when its first piece arrives. A later piece on
the same page uses a new ticket and retains the slot. The stack starts
at the file page count. Neither the last ticket nor the next unused
ticket identifies where the reservation began. The owner must prevent
ticket reuse and keep the binding stable through approval or discard.
These numbers identify a reservation for comparison. They convey no
authority over the storage and impose no physical contiguity.

## TK-LINUX-ELF-IMAGE-SLOT-001

TK-DEC-647 binds each [staged change](#tk-linux-elf-private-image-001)
to a slot of the same [reservation](#tk-linux-elf-image-storage-001)
checked at publication. Offer the slot only for a staged page with a
current offer. Its label contains the lifetime, successor generation,
first file ticket and zero-based slot. Use the first retained page's
key for the reservation, or the staged page key while building the
first page. Count completed earlier pages for the slot. Neither a
split read nor a zero fill advances the slot within a page.

At confirmation recompute the slot and compare an independent
observation from the storage owner. A mismatch fails the construction,
including when every byte and the page key match. Retain the full
piece, page and owner checks. Keep the standalone page builder
independent of this whole-image reservation. It cannot deliver a
slot receipt for an image.

## TK-LINUX-ELF-SLOT-BYTES-001

TK-DEC-648 gives an exclusive storage owner a way to retain and
compare a [staged page](#tk-linux-elf-image-slot-001) in plain private
memory. Lend exactly 64 header bytes followed by one page to a
[framed action](framed-region-actions.md). The header is private to
the owner and must never appear in the application page. Use eight
little-endian unsigned words in order, each eight bytes long.

| Offset | Meaning |
| --- | --- |
| 0, 8, 16, 24 | Lifetime, successor generation, first file ticket, slot |
| 32, 40 | First ticket for this page, virtual page base |
| 48, 56 | Current piece ticket, progress in bytes |

The action takes the operation, the six identity fields in header
order, last page byte index, piece ticket, page offset, old word
and new word. Pass `w - 1` for the index after checking the original
width. Reconstructing the width by adding one makes the positive
divisor explicit to the compiler's interval analysis.
Admit only exact unsigned 64-bit inputs. Reject unrepresentable
source values before transport. Use [checked unsigned fields](unsigned-region-fields.md)
for both header and payload. The page width `w` must be a power of
two of at least eight bytes with a representable end and progress
through `3*w`. Choose it from the original layout. Pack each group
of eight consecutive page bytes least significant byte first on all
targets, regardless of the native order of scalar arguments.

| Operation | Preconditions and result |
| --- | --- |
| 0 Begin | All three trailing arguments zero. Start with a clear header and the page's first ticket, or the same completed page and exactly the next ticket. Set progress to zero. |
| 1 Write | At progress `offset`, compare the old word with storage, requiring zero on the first piece. Write the new word and advance eight bytes. |
| 2 Verify | At progress `w + offset`, compare storage with the staged new word and advance eight bytes. |
| 3 Compare | At progress `2*w`, compare any complete word with the expected new word without mutation. |
| 4 Erase | Start at offset zero from any active phase, then resume at progress `2*w + offset`. Clear eight bytes per call. Clear the complete header after the last word. |

All operations after begin require the exact held identity and
ticket. All word offsets are aligned and below the width. Unused
word arguments are zero. Only a completed verification permits
observation or advancing to another ticket. An erase in progress
permits only continued erasure. A refused comparison or transition
leaves the record unchanged. All stores are preflighted by extent,
width and value under a single exclusive writable loan. Any loss of
that guarantee is an invariant failure. Never assume a rollback of
earlier calls or stores.

The caller supplies a fresh cleared slot, protects the header and
bytes between calls, and binds the prior and staged words to the
same accepted offer. It must compare the whole page again at handoff.
Discard on any mismatch and erase all abandoned private contents
before reuse. A per-word success cannot serve as a page receipt.
Global slot order, ticket freshness after reuse, distinct physical
backing, ownership and installation remain the caller's obligations.
This format is for private staging only. No language rule or
application interface changes.

## TK-LINUX-ELF-SLOT-WORDS-001

TK-DEC-649 translates a [current page offer](#tk-linux-elf-image-slot-001)
into the input values for the [private storage action](#tk-linux-elf-slot-bytes-001).
Keep the checked original bytes alongside the staged file change until
confirmation or discard. In particular, a split read can modify a word
that also contains bytes of an earlier piece. A continued file page
must carry the exact prior bytes that passed staging. On a new file page
and on every stack page, staging already required a full zero page.

The file owner derives the slot, key, width, piece ticket and page
from one current change. The stack owner checks the current plan and
offered key and uses its target width and single ticket per page.
Withhold the entire transfer on a stale or absent offer, mismatched
owners, unsupported geometry, malformed bytes or a fact outside
the transport range. Check all facts before reporting any words.

Return the eight shared inputs in action order as `Some` alongside
ordered triples of byte offset, prior word and proposed word. On
failure return `(None, Empty)` together. Cover the full
page including padding, unchanged bytes and zero fills. Use the same
least-significant-byte-first encoding as the storage action. This
produces exactly one triple per eight bytes of one admitted page.
Pass the shared inputs unchanged through begin, every write, every
verification and later comparison. The issued values alone cannot
confirm storage. Preserve the independent [receipt and inventory
checks](#tk-linux-elf-private-image-001) and owner lifetime rules.

## TK-LINUX-ELF-TRANSFER-ACCESS-001

TK-DEC-662 carries the requested application rights with the
[slot words](#tk-linux-elf-slot-words-001) for a single transfer.
Return the eight original facts and three Booleans for read, write
and execute together in one optional header, alongside the ordered
word triples. Failure withholds the header and returns an empty
list. Keep the existing eight-field storage interface unchanged.

Take the original file destination and the data from the same
current offer. Require unsigned 32-bit segment flags. Decode the
low three bits as for the [complete layout](#tk-linux-elf-image-access-001).
Reject simultaneous write and execute. Every piece, including a
zero fill, carries the rights of its load segment. A continuation
must preserve the first request for that slot. A stack page requests
read and write access with execution disabled.

The provider must determine whether it can represent the request.
It must use its own live grant and the requested interval and
rights when proposing a [target](#tk-linux-elf-frame-targets-001).
Never infer rights from an address, slot number or equal payload.
Keep the staging mapping private and non-executable. These facts
cannot grant authority, change an existing mapping or confirm a
translation. Recompute the full requested ranges independently at
construction and launch. Target-specific restrictions still apply.

## TK-LINUX-ELF-SLOT-RECEIPT-001

TK-DEC-650 consumes an independent observation of a [private
slot](#tk-linux-elf-slot-bytes-001). The owner copies all 64 header
bytes and the entire page together while it excludes other users
and holds the same backing. Accept exactly the declared page width
after the header, with every element in 0..255. Decode the eight
header fields little-endian. Require valid [shared input
facts](#tk-linux-elf-slot-words-001) and progress exactly twice the
page width. Partial writes, partial verification, erasure and empty
headers cannot return a receipt. A malformed observation withholds
the identity and the payload together.

The file owner still needs the transfer's piece and destination
from the independently retained request. Check the observed current
ticket against that piece, even on a zero fill. Use the observed
reservation, slot, page key and complete payload with the existing
[confirmation](#tk-linux-elf-image-slot-001). Recheck the live
owners, retained transfer, whole page and destination before
advancing. Never reconstruct observed bytes from the offer.

For the [final inventory](#tk-linux-elf-private-image-001) take new
observations in slot order beginning at zero. Require a common
first file ticket and the expected slot index on every page. Drop
the entire inventory on failure. Preserve the final receipt, original
layout and exact ordered comparison of all keys, last tickets and
payloads against the retained image. A matching byte record alone
cannot establish exclusivity, physical identity or freshness.

## TK-LINUX-ELF-IMAGE-ACCESS-001

TK-DEC-643 describes the requested access at entry for a
[delivered image](#tk-linux-elf-image-layout-001) and its occupied
stack. Take one segment row per original load, the target page
width and the half-open interval of occupied stack pages. Produce
one half-open range per row in delivery order followed by the
stack range. Use separate read, write and execute decisions. Do
not expose page-table bits, allocate storage or enumerate pages.

Round each placed start down and the end of its full memory extent
up to the supplied page boundary. Preserve gaps, adjacent segments,
zero tails and wholly zero segments. Decode the three ELF permission
bits independently. Keep the original flags with the delivery for
target-specific checks. The private stack requests read and write
access with execution disabled.

Require at least one segment, a valid page width, an aligned
nonempty stack interval and the same page width on every row.
Require valid unsigned bounds including the rounded end, nonempty
memory extents and file lengths within them. Refuse any intersection
of rounded ranges, including with the stack, or any writable and
executable segment. Failure returns an empty list, never a prefix.

These are requested logical rights before any later relocation
protection changes. They cannot authorize installation or weaken
the [bounded static permission protocol](bounded-static-elf-final-permissions.md).
The provider must determine whether the target can realize the
rights, preserve guards and absent ranges, verify actual frame
identity and permissions, and serialize publication. AArch64 and
RISC-V can use the same observations with their own translation
and cache rules.

## TK-LINUX-ELF-IMAGE-BACKING-001

TK-DEC-646 compares the [requested ranges](#tk-linux-elf-image-access-001)
with an independent observation of the [reserved slots](#tk-linux-elf-image-storage-001).
Use the target page width, the confirmed file page count and the
confirmed stack page count. The input ranges come from the checked
placement and occupied stack. Keep the final stack row separate.

The storage owner reports runs in construction order. Each run
names the lifetime, successor generation, first file ticket, first
logical slot, half-open logical interval and observed read, write
and execute decisions. Within a run each successive page must use
the next slot with identical effective rights. The owner checks
this against every actual binding before reporting a run. It may
split one range into several runs. Stop at each segment boundary
even if the next segment is adjacent and has the same rights.

Start at slot zero. Require a nonempty whole-page prefix of the
current interval, the original reservation, the next unused slot
and the exact rights. Advance by the observed page count. A gap
between segments consumes no slot. The file runs must consume
exactly the file slots before the first stack run. Require both
sequences to end together with every occupied slot accounted for.
Consume only supplied observations, without expanding an extent
into pages. Any mismatch rejects the entire comparison.

The check deals in logical slots. Each target still owns frame
identity, alias exclusion, absent ranges, guard checks and any
translation or cache operations. It must keep bindings private,
stable and independently verified through the decision. A report
cannot turn a logical slot into a frame handle or attest to actual
hardware state by itself.

## TK-LINUX-ELF-IMAGE-FRAMES-001

TK-DEC-652 checks the binding behind each [logical slot](#tk-linux-elf-image-backing-001).
The [allocator owner](physical-frame-allocation.md) keeps the actual
extents and mappings private. It assigns a nonzero unsigned 64-bit
identity to the provider instance and a distinct nonzero unsigned
64-bit grant to each live page. Neither number conveys authority or
encodes an address. Never recycle either identity while an older
observation might still be accepted. Stop if fresh identities run out.

On first assignment retain the lifetime, successor generation, first
reservation ticket, slot, first page ticket, virtual base, provider
and grant independently of the storage header. Further pieces on
the same page must retain this binding. At handoff require exactly
the expected occupied prefix in slot order, starting at zero. Compare
each [complete receipt](#tk-linux-elf-slot-receipt-001) with that
binding and the current reservation. Check the current provider
and grant and compare a separate full read of the mapped page with
the payload, excluding the header. Check grant uniqueness across
the entire prefix, including the boundary between files and stack.
Withhold all records on any discrepancy.

Pass the original observations on success. The file and stack
owners still check the latest piece tickets, bytes and layout
against their plans. The provider must guarantee a one-to-one
association between grants and live frames throughout the decision.
Numbers and byte comparisons alone cannot prove this, exclude
aliases, install translations or authorize execution.

## TK-LINUX-ELF-FRAME-BINDING-001

TK-DEC-659 keeps the [first assignment](#tk-linux-elf-image-frames-001)
in a private metadata region for each occupied slot. This
storage is separate from the application page and the mutable staging
record. The owner initializes it to zero and lends the exact extent
as exclusive writable plain memory to the [instance action](instance-scoped-region-actions.md).

TK-DEC-663 extends the original nine words with the three
[requested permissions](#tk-linux-elf-transfer-access-001).
Use exactly 96 bytes. A 72-byte record cannot identify the original
permissions and must fail closed. There is no conversion or reuse
of a live record between these private formats.

Store twelve unsigned 64-bit words in little-endian order. The first
eight are lifetime, successor generation, first reservation ticket,
slot, first page ticket, virtual base, provider and grant. Word nine
is the inclusive final byte index of the page. The remaining words
are read, write and execute, each zero or one. Reject simultaneous
write and execute. Every target must separately check that it can
provide exactly the requested access. A new piece can
advance the staging ticket while retaining this entire binding.

The fifteen inputs are operation, the twelve words in record order,
current provider and current grant. Require the same nonzero provider
and grant as the independent current observation. Require positive
lifetime, generation and first reservation ticket. Apply the
[slot geometry](#tk-linux-elf-slot-bytes-001) and first-ticket rules,
including the exclusive upper address bound. Check sums exactly.

| Operation | Required contents | Result |
| --- | --- | --- |
| 0 Assign | Every byte zero | Store all twelve words once. |
| 1 Compare | Every word matches | Leave the record unchanged. |
| 2 Retire | Every word matches | Zero all twelve words. |

Reject any other operation. Validate all inputs and the complete
prior record before the first store. A refused operation changes
nothing. Do not rely on atomic multiword writes. The owner must
exclude concurrent observers and withhold reuse after interruption
or loss of authority. Require a comparison before using the binding
for a later piece and on every inventory read. Erase the record only
after verifying cleanup of both byte stores, while the grant is live.

Derive the [target proposal](#tk-linux-elf-frame-targets-001) from
the compared record. Take the provider, grant, virtual base and
three rights from that read. Compute the exclusive limit by adding
the inclusive final index and one to the base with checked arithmetic.
Keep the current provider observation and the original segment and
stack requirements independent of the stored data.

This instance retains a local observation. The provider must still
establish grant freshness and uniqueness, enforce the complete
ordered inventory, prevent aliases and own the actual mapping.
An erased record cannot prove retirement or authorize grant reuse.
Other targets can use this metadata format with their own supported
page widths and independent binding protocols.

## TK-LINUX-ELF-BINDING-READ-001

TK-DEC-664 decodes an observation of the [retained binding](#tk-linux-elf-frame-binding-001)
in portable Topal. Accept the page width from the reservation
and exactly 96 octets in storage order. Reject a missing, extra
or out-of-range byte before reading any field. Decode the twelve
unsigned fields in little-endian order. Check identity, ticket
order, page geometry and permission encoding as at assignment.
The stored inclusive index plus one must equal the supplied width.
Check the whole interval without allocating the page it describes.

Return the eight retained fields and the seven-field [proposal](#tk-linux-elf-frame-targets-001)
together or neither. Require the independent provider observation,
staging header and payload at the [inventory check](#tk-linux-elf-image-frames-001).
When the provider also reports its own target, require exact agreement
before accepting this row. A failed row invalidates the inventory.
Decoding alone grants no permission to use a page.

## TK-LINUX-ELF-FRAME-BYTES-001

TK-DEC-653 separates the [staging record](#tk-linux-elf-slot-bytes-001)
from the application page. Lend only the payload extent of one
exclusively owned, writable, non-executable plain page to the
[`image-page` instance](instance-scoped-region-actions.md).
Keep the header, first assignment, cursor and grant lifetime with
the owner. Neither header nor padding outside the page can occupy
any application byte.

The nine unsigned facts are operation, retained provider and grant,
observed provider and grant, last page byte index, byte offset,
prior word and proposed word. Require both [binding identities](#tk-linux-elf-image-frames-001)
to be nonzero and unchanged even for erasure. The region must be
exactly the stated power-of-two width in the staging profile,
from eight through 2^62 bytes. The offset must name an aligned
eight-byte word wholly inside it. Use the same little-endian word
encoding as the [offer](#tk-linux-elf-slot-words-001).

| Operation | Single word effect |
| --- | --- |
| 0 Clear | Both arguments zero. Store zero without reading uninitialized storage. |
| 1 Compare | Prior argument zero. Require equality with the proposed word. Leave storage unchanged. |
| 2 Replace | Require equality with the prior word before storing the proposed word. |

Any other input or comparison failure leaves the word unchanged.
Clear and verify a fresh page before use. After staging succeeds,
check the entire prior page before replacing any word. Then replace
in order and compare every word with the verified staging payload.
Recheck and read the complete page at handoff. No per-word result
can confirm an image. Hold the owner exclusively across these calls.
On interruption or refusal withhold publication, clear and verify
the whole abandoned page before unmapping and releasing it. If
ownership or cleanup cannot be established, stop reuse.

This boundary uses an existing closed Topal systems function.
The owner supplies the exact loan, operation order, live mapping
and independent observations. AArch64 and RISC-V can use the same
byte representation and their own page sizes. Each target still
requires separate caller, translation and reclamation evidence.

## TK-LINUX-ELF-FRAME-TARGETS-001

TK-DEC-654 joins the [complete page observations](#tk-linux-elf-image-frames-001)
to the target provider's proposed bindings before the [access
comparison](#tk-linux-elf-image-backing-001). Keep the existing
staging mappings private and non-executable. Target rights describe
the proposed application view. They cannot change staging rights.

Require one target row per occupied slot in construction order.
It carries the provider, grant, half-open virtual interval and
three independent read, write and execute decisions. Check the
complete inventory first. Match each row to the provider, grant
and virtual base retained for that slot and require exactly one
page. Reject simultaneous write and execute. Do not infer a grant
from an address, an array index or equality of bytes.

Return the verified records and a separate one-page run for every
slot together. Take lifetime, generation, first ticket and slot
from the retained binding and the observed interval and rights
from the corresponding target. A missing, extra or mismatched
target withholds both lists. Before approval, compare the runs with
the independently computed [requested ranges](#tk-linux-elf-image-access-001)
and file and stack counts. The provider must keep the original
bindings pinned through that decision. Actual translation checks,
guard pages and exclusion of writable aliases remain target duties.

## TK-LINUX-ELF-INACTIVE-SPACE-001

TK-DEC-655 checks a complete observation of the proposed application
address space before [frame handoff](#tk-linux-elf-frame-targets-001).
Use the page width and aligned half-open domain from [reservation](#tk-linux-elf-reservation-001).
The owner supplies the same guard intervals and independently pinned
pages at both steps. Include both in the placement exclusions. A
pinned system page must keep its own provider, grant, interval and
rights. A guard must remain absent. Neither consumes an image slot.

Bind the observation to the expected lifetime, successor generation,
first ticket, frame provider and a fresh construction identity. All
five are nonzero unsigned 64-bit facts. Require an inactive space.
Keep the construction exclusive and the snapshot stable until the
decision. A provider must never reuse a construction identity while
an earlier observation might be accepted.

Walk the provider's report in increasing virtual address order.
Start exactly at the lower bound. Every row must start where the
previous row ended and cover a nonempty whole-page interval inside
the domain. End exactly at the ceiling. Accept two kinds of row.

- A present page has the same seven fields as a target. Require a
  positive provider and grant, one page, no simultaneous write and
  execute, no guard overlap and an exact match to a proposed or
  pinned page. Each provider and grant pair may occur only once.
- An absent interval may span many pages. Require zero for both
  identities and false for all three rights. Never expand a hole.

Require exactly as many distinct present pages as proposed and
pinned pages together. The ordered walk cannot repeat a virtual
interval. Together with exact membership and unique grants this
checks the entire set, including when slot order differs from
virtual order. Only a complete match returns the image targets in
their original slot order. Any failure withholds the entire list.
The [backing check](#tk-linux-elf-image-backing-001) still compares
these pages with the independent requested rights.

For the final [handoff](../kernel/memory/image-handoff.t), use one
reservation for the walk, frame and backing checks. Supply the original
file and occupied stack counts separately and the [requested ranges](#tk-linux-elf-image-access-001)
from the loader. Take the proposed targets and the ordered walk from
the provider. A correct sum of counts cannot excuse a misplaced file
boundary. Even a proposal and walk that agree with each other must
match the retained grants and the loader's permissions. On success
return the checked construction identity alongside the records and
runs for [descriptor commit](exec-input.md#tk-vfs-image-installation-001).
Withhold all three on any failure. A successful handoff still requires
the file, stack and descriptor owners to confirm their own plans.

These observations convey no access or execution authority. A
provider must account for every translation in the domain, enforce
physical identity and alias exclusion across domains, and complete
the target's ordering and lifetime protocol. The same interval
contract admits different page widths on x86-64, AArch64 and RISC-V
without exposing hardware table entries. It leaves the [bounded
static profile](bounded-static-elf-final-permissions.md) unchanged.

## TK-LINUX-ELF-CONSTRUCTION-REQUEST-001

TK-DEC-660 separates the request to prepare a private, inactive
space from the [independent walk](#tk-linux-elf-inactive-space-001)
of the result. Issue a request only for a complete file and stack
inventory. Take the owner, page width, domain, guards, pinned pages,
file and stack counts and requested access from the original plan.
The provider supplies its proposed image pages in slot order.

Check all [frame bindings](#tk-linux-elf-frame-targets-001) and
[requested ranges](#tk-linux-elf-image-backing-001) before returning
any proposal. Check the same owner and domain constraints as for
the walk. Every proposed or pinned page must lie inside the domain,
be exactly one aligned page, avoid the guards and exclude simultaneous
write and execute. Across both sets require distinct virtual pages
and distinct positive provider and grant pairs. The image pages
must use the reserved provider. Compare only supplied pages and
intervals, without enumerating holes.

Return the five-field owner, width and domain bounds, guards,
pinned pages and proposed image pages together. Preserve slot
order even when it differs from address order. Failure returns
no owner, zero domain fields and empty lists. The provider must
match every opaque identity to its own live holdings before use
and retain the original plan through readback. This request
conveys no frame authority. It cannot
establish that a translation exists, authorize activation or
replace a fresh walk and the final handoff. Targets retain their
own page sizes, translation formats and synchronization rules.

## TK-LINUX-ELF-IMAGE-SUPPLY-001

TK-DEC-635 lets the [private image owner](#tk-linux-elf-private-image-001)
and the stack owner share one reservation. Keep the file page count,
the first unused piece ticket, the original exclusive end and the
unspent page slots together through staging and confirmation. Derive
these numbers once from the [admitted demand](#tk-linux-elf-page-demand-001).
Charge one slot per file page and one ticket per piece. A split read
can use several tickets on one page. A zero fill costs a ticket even
when the page already contains zeros.

Deliver the remaining supply only with a successful full file handoff.
Require the final piece ticket to precede the first unused ticket by
one. Use the lifetime, successor generation and page width from that
same completed proposal. A stale report, a pending write or a changed
earlier page withholds both the loaded program and the supply.
Represent exhausted tickets or slots explicitly. The stack owner must
check both capacities against the actual occupied pages in the approved
window. The size of the virtual window alone does not determine that
count. Native ownership, exclusivity and retirement remain separate
obligations. No ticket, slot count or report is a frame capability.

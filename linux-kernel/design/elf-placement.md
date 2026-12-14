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

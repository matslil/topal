# Returned-phase record adoption

`TK-DEC-304` implements the ownership/initialization prerequisite of
[returned-provider admission](returned-provider-phase.md) under standing
systems-only authorization. It adds no source operation or core-language rule.

## Constructor boundary

Adopt the separately reconstructed static object through the retained boot
instance, after the participant constructor's complete `p.inputs` checks and
domain preparation, before descriptor adoption, secondary startup or process
entry. The existing image/loader, RAM, disjoint-role and allocator-exclusion
contracts supply static ownership; a copied header or matching address does not.

The private x86 constructor runs through the unchanged owned stack bridge.
Before consulting any record word, require its original bootstrap control state
and independently check identity translation over the complete record and boot
observation extents. Check the complete boot-parameter view before reading E820.
Retain exact nonleaf/leaf attributes, allowing only the architecture's applicable
accessed/dirty bits. The native RAM check must cover the entire record with RAM,
reject overlapping non-RAM and overflowing claims, and match an actual mutable
image span inside the retained kernel reservation. These checks do not derive
readability from the record's adoption marker.

This is the closed initial-constructor boundary. Its retained entry supplies the
bootstrap table collection and memory-attribute interpretation; the unchanged
prefix has no translation or cache-attribute writer. It does not qualify lookup
from later owned roots, arbitrary current contexts or asynchronous entry. Such
lookups require their own independent current-view and complete owner proofs.

Reject locally without the domain abort route if this precondition or a fresh
zero record fails. Do not publish failure reasons, acknowledge entry, clear an
old record or retry adoption. The constructor is the sole writer in this stage;
the secondary and ordinary application paths cannot adopt or mutate the record.

## Private header ABI

The 32-word allocation remains separate from all mailboxes and immutable
continuation snapshots. Words 0 through 19 form the adoption header:

| Word | Meaning |
| --- | --- |
| 0 | adoption: 0 empty, 1 constructing, 2 adopted and phase-inactive |
| 1 | little-endian `RETPHDR1` format marker |
| 2 | header version 1 |
| 3 | complete extent, 256 bytes |
| 4 | existing static boot-domain issuer `SUPPORT1` |
| 5 | generation 1 in this retained boot instance |
| 6 | one kernel-lifetime retention pin |
| 7 | kernel-lifetime tag 1 |
| 8 | this actual record allocation |
| 9 | complete retained kernel reservation end |
| 10 | retained boot observation allocation |
| 11 | adopted failure-domain journal allocation |
| 12 | the actual prepared domain epoch, required to be 1 |
| 13 | retained participant supporting-root allocation |
| 14 | complete participant-slot allocation |
| 15 | adopted entry-domain allocation |
| 16 | actual retained boot-parameter page |
| 17 | actual retained initial-resource start |
| 18 | actual retained initial-resource end |
| 19 | retained domain vector allocation |

Words 20 through 31 remain zero at adoption and in the preceding profiles. The
separately selected [content constructor](returned-phase-content.md) may initialize
their declared invocation/phase ABI only after its complete additional checks.
Adoption itself does not initialize that ABI or open a returned phase.
The header's references bind the already-owned image/boot/domain instance; they
are not globally unique capabilities or a new session supplied by numbers.

After validating all 32 initial words, claim word 0 from 0 to 1 once. Write and
read back the exact header fields, verify the reserved suffix remains zero,
then release-publish word 0 as 2. An acquire reader may inspect the header only
after independently establishing its view. The marker never establishes its
own accessibility, ownership, current interpretation, entry readiness or phase.
The header and allocation remain retained until kernel halt; there is no reset,
reclamation, epoch renewal or second successful adoption.

## Qualification

Use a distinct private constructor and fixture schema. Preserve both earlier
provider profiles and the inactive-storage profile when adoption is absent.
Native evidence must show the record before lookup, after independent view/RAM
checks and after publication, along with actual constructor/bridge/stack, image,
boot and domain bindings. Follow the ordinary healthy workload and retained-bank
retirement, verifying the adopted record remains unchanged. Keep construction,
saved-record controls and actual native rejection as separate evidence.

### Native rejection fixtures

`TK-DEC-305` qualifies two source-built private misuse paths without changing
the healthy constructor or its validation. Repeated adoption calls the same
initializer twice at the initial valid view. Its second attempt must reject the
already-published header before another claim or write. A later-context fixture
calls the initializer from ordinary retained verification after actual bootstrap
root/control evolution; it must reject before any record-word lookup. Neither
fixture changes application binaries, injects state through the debugger or
weakens the initializer's prerequisites.

Give these fixtures an explicit selection, constructor role and schema. Bind
their exact source call sites, actual adoption/rejection entry, record lookup
count, retained header and unresolved membership. Observe local park separately
from actual hardware halt after debugger detachment while QEMU remains running.
Halt does not acknowledge participation or authorize release. In the early
repeated case, secondary startup has not occurred; in the later case, ordinary
workload progress and actual owned-root evolution remain separately checked.
Preserve the preceding healthy kernel/boot image bytes. These two cases do not
qualify every invalid E820/table/context combination or a returned terminal phase.

This high-risk prerequisite does not activate a new terminal purpose. Invocation
contents/writers, caller admission/frame retirement, expiration before effects,
later-current-root lookup and all four returned-phase native cases remain due.
Existing runtime/constructor stack limits, ordinary recovery, pending membership
and public refusal remain unchanged. Full kernel replacement remains unfinished.

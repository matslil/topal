# Retained backing for participant entry

`TK-DEC-296` refines the systems-only participant entry contract under standing
chat authorization. A root can reference several separately owned extents.
Its descriptor binds an ordered primary/supporting-root collection, without
exposing physical geometry in Topal source. Every member remains a complete
live pinned owner with its own issuer/identity/generation/extent. All actual
table edges must stay within the qualified collection. Exact sharing is
declared per owner; private stack/mailbox/exception storage cannot be shared.
Joining labels does not create provenance or an overlapping combined owner.

The existing x86 boot root illustrates the need: PML4/PDPT/low directory occupy
three pages at `0x101000`; its MMIO directory is separately at `0x107000`.
GDT/IDT/pointer storage lies between them. The provider must describe these
actual roles, rather than pretending the four tables are contiguous or changing
the BSP context to accommodate the descriptor. Existing frame/context guards
retain their exact meaning.

An entry-support provider may derive internal static boot-domain owners from
the completely reconstructed allocated image and qualified loader handoff.
Actual linked symbols, whole declared subregions, loaded zero bytes, page/RAM
coverage, disjoint roles and ordinary allocator exclusion must all be bound
before writes. The image/boot instance supplies provenance; addresses, section
names, reservation prefixes or copied journals alone do not. This is a separate
ownership issuer, never a fabricated frame token. Disjoint declared static
subregions can have separate roles while their aggregate remains retained.

The initial private x86 support component reserves a separate four-page root
and sixteen nine-page participant slots. Each slot has two stack pages, one
mailbox page and six exception-support pages. Inactive capacity stays zero and
retained. Actual firmware membership, including the BSP, selects slots; counts
outside the finite profile or runtime-enableable members are refused. No member
is dropped because its entry is unavailable. Geometry is provider-private and
does not constrain the portable entry contract.

The distinct private two-member
[double-fault candidate](double-fault-native-qualification.md) refines only its
post-snapshot diagnostic transition. A disjoint view in inactive slot 2 may
hold the alternate IDT and operand. The complete static owner remains
retained, membership remains two, all other unused capacity stays zero and no
successful ordinary continuation follows that transition. Every preceding
selection retains the complete inactive-zero rule above.

The constructor verifies original complete bootstrap table bytes and builds
an independent rebased legacy root in its own linked region. It initializes
per-slot identity/backing records and independently revalidates all bytes and
role bindings before ordinary table retirement. It retains the entire static
domain for kernel lifetime, including unused capacity. Existing inactive image
banks remain independent and retire normally. It never widens frame-owner or
USER-admission validators.

This component prepares storage only. Zero exception buffers are not initialized
handlers; a legacy root is not a protected-image root. Typed entry still needs
generated code, real/protected/long-mode exception setup, target-local identity
and capabilities, ordered acknowledgment, bounded dispatch/arrival and retained
fatal/late-entry behavior. Startup storage must be consumed explicitly into an
armed domain before repurposing its pattern. Existing native source refusal and
all publication/lifetime requirements remain mandatory. No CPU-startup request,
root activation, arrival or protected-context witness follows from preparation.

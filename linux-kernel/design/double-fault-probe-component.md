# Private double-fault probe component

`TK-DEC-318` addresses a missing native case after
[retained entry qualification](retained-entry-native-qualification.md): the
dedicated double-fault stack exists, but ordinary faults and NMI notifications
do not exercise hardware double-fault delivery. Standing systems-only approval
applies. Core-language meaning is unchanged.

Build an unselected compiler-owned diagnostic before integrating a new VM
candidate. Derive a separate 4096-byte AP IDT from the existing complete
exception-layout builder. Clear only the present bit of its vector-13 gate.
Preserve every target, selector, stack index, reserved bit and other gate,
especially vector 8 on IST3 and vector 2 on IST1. Do not change the original
live IDT, its validators, BSP application recovery gates or public selection.
Constructed bytes grant no owner, mapping, installation or lifetime authority.

The closed x86-64 probe takes a pointer to an independently qualified ten-byte
IDTR operand in RDI. It performs `LIDT [RDI]`, loads EAX with selector `0xfff8`,
attempts `MOV SS,AX`, then contains an unreachable `UD2` fallback. It has no
stack access, call, return, relocation or shared-memory store. The invalid
selector exceeds the supported GDT limit 63; the intended #GP encounters a
not-present delivery gate. These two contributory exceptions should produce
#DF with error zero. This expectation requires actual guest qualification;
neither decoding nor source review establishes native execution.

The architectural basis is the Intel system manual's
[#DF and #NP descriptions](https://cdrdv2-public.intel.com/835754/253668-sdm-vol-3a.pdf).
For the pinned QEMU v10.2.2 TCG provider, separately review
[segment loading and interrupt delivery](https://github.com/qemu/qemu/blob/v10.2.2/target/i386/tcg/seg_helper.c)
and [nested exception classification](https://github.com/qemu/qemu/blob/v10.2.2/target/i386/tcg/excp_helper.c).
This is a bounded diagnostic design, not a claim about every CPU/provider.
In particular #DF is an abort; its saved instruction pointer must not become
portable restart authority or a generally guaranteed fault-site identity.

Give the component a distinct role and exact contract. The existing linker
must refuse it, including in test builds. Inspect the entire closed generated
object, not just its opcode prefix. Test every instruction byte and each IDT
byte against independent expected gate geometry, including changed-byte
controls. Ordinary host tests may construct/decode bytes; they must not invoke
the privileged probe. Keep all preceding compiler test names and public-reader
results. Existing selected plans and image construction paths remain unchanged.

Before a future native candidate executes, bind separate owned alternate-IDT
and operand storage, actual base/limit, the complete contents and retention
through every terminal observation. Adopt that exact current-context identity
without weakening the original identity checks. Independently bind actual
probe execution, hardware vector 8/error zero, IST3 landing and retained frame,
complete local admission, immutable first reason, record-before-ack order,
peer notification, bounded coordinator disposition and post-detach halt.
Use read-only observation and first-party guest code; never inject guest
registers/memory, patch third-party applications or run this probe on the host.

Risk is high for eventual activation: changing exception delivery can lose the
only usable fatal route. Component review separately checks byte generation,
provider/architecture assumptions, disjoint storage and ownership requirements,
unchanged recovery gates, closed linkage and evidence boundaries. A single agent
may review this unselected component across those dimensions because no live
route or validator changes. Integration requires a fresh complete invariant
review and cannot inherit a native result from these component checks.

This stage does not qualify double-fault delivery, an early-copy asynchronous
window, general nesting, machine-check/debug/firmware treatment, fatal-domain
completion, continuous lifetime or all-root/alias/future-writer protection.
Public initialization and Linux distribution/UAPI/DTS/container/VM-host
acceptance remain open. No reset, retry, restart, release or reclamation is added.

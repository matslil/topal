# Interrupted root anchor at normalized entry

`TK-DEC-308` refines the [returned writers](returned-phase-writers.md) under
standing systems-only authorization. It introduces a private architecture entry
ABI, not a source-visible context witness or returned terminal purpose.

The portable input is the interrupted continuation's root-anchor value. Each
architecture must preserve its assigned source register before compiled entry
code may reuse it, and pass the value as an ordinary ABI argument. A current
register read inside an arbitrary compiled helper cannot recover that value.
The value alone establishes no issuer, generation, ownership, mapping, lifetime
or phase authority; those checks remain separate prerequisites.

For the selected x86-64 entry, copy interrupted R15 into the third System V
argument RDX in the compiler vector stub, before its first CALL. Preserve the
original seven-word vector/error/RIP/CS/RFLAGS/RSP/SS frame, original IST stack
selection, DF/IF establishment, 16-byte call alignment and nonreturning contract.
Every vector remains inside its existing 32-byte slot. Do not read an outgoing
return word from a one-past-end retired SP. Other architectures must supply
their own register, exception-frame and argument realization.

A separate thin adapter observes the vector, normalized-frame address and raw
anchor argument before forwarding the original vector/frame arguments to the
unchanged existing handler. Its own call/frame cost must be included with the
existing runtime's complete 4096-byte bound, retaining the constructor's
8192-byte bound. This stage must not let the raw anchor choose a memory read,
inspect a phase record, select purpose 5 or publish an acknowledgment. The
existing handler independently admits or rejects its existing purposes.

Qualify a real compiler-emitted UD2 immediately after successful result
admission and complete argument retirement, before the next operation's
expiration. The BSP normally preserves its original gates except NMI/double
fault. This fixture uses a distinct constructor/provider gate policy to install
the owned BSP vector-6 gate with ordinary-fault IST 2. Preserve every other BSP
gate, including the user-copy page-fault route, and the existing AP policy.
The old constructor inspector must reject the additional policy import.
Capture the exact fault site, hardware frame, raw argument/current
root, all complete source owners, current descriptors/controls and phase 4.
The existing handler must reject this still-unsupported returned context
without a reason, poison or acknowledgment, preserving pending membership.
Observe post-detach hardware halt separately. Keep saved observations/static
controls distinct from native execution; no application binary or debugger
state patching is involved.

Use distinct vector/adapter roles and schema guards; old vector inspection must
refuse the added argument ABI. Absent this explicit private selection, preserve
old vector bytes, constructors, handlers and full predecessor image bytes.
This entry experiment is not the admitted-returned-failure acceptance case.
Complete independently safe normalized current-view/owner/stack interpretation,
phase consumption and all four original native cases before returned terminal
activation. Existing source-operation expiration, public refusal and the
original Linux replacement goal remain intact.

Risk is high: confusing an interrupted register with a compiled helper's live
register can bind a foreign root. Review portable/architecture ABI, complete
frame/stack accounting, exact native fault observation, existing dispatch and
absence of new admission or acknowledgment. Core-language meaning is unchanged.

# Retained boot-domain failure and terminal participation

`TK-DEC-299` applies standing systems-only authorization to the fatal/lifetime
part of [boot-participant arrival](boot-participant-arrival.md). The public
source operation and affine arrival consumer keep their meanings. Core language
semantics do not change. This design does not certify an implementation or open
the public native gate by itself.

## Required behavior

Parking one failed CPU does not establish a terminal disposition for its whole
boot domain. After possible entry, the first fault or protocol failure must
poison the domain, close ordinary success admission and retain every affected
owner. Other CPUs may already be executing; notification and their actual
terminal participation are distinct events. A dispatch result alone must never
claim that a peer stopped, just as startup dispatch cannot acknowledge arrival.

Bind failure to the same complete inventory, boot/image instance and fresh epoch
as initialization. Keep the first failure reason immutable. Every relevant CPU
remains accounted for, including an unresponsive or not-yet-entered target.
Unknown terminal participation stays pending; it cannot shrink membership or
authorize reclamation. Terminal observations cannot revive arrival, initialization
or protected-execution authority. Supporting owners remain retained even after
all terminal acknowledgments.

Before ordinary continuation, each participating CPU must have an owned, reachable
exception/terminal route, adequate independently bounded entry storage, and the
required local interpretation state. Bind that route to the supported platform's
notification and deadline mechanisms. The selected provider must establish those
assumptions; a portable notification request is not a portable unmaskable
instruction. Unsupported routes must remain refused.

An early target whose local memory interpretation and terminal route are not
qualified must not publish shared failure or terminal records using unqualified
memory semantics. Its missing participation remains pending; the qualified
coordinator's bounded failure route retains the domain without inventing a
target acknowledgment or a diagnosis of an unobserved early fault.

Failure admission is monotonic. Already performed effects are not rolled back.
Initiated concurrent work may still be reaching its terminal route; that interval
must remain explicit and bounded by the qualified protocol. No ordinary success
result may be admitted from a poisoned session. A terminal acknowledgment means
the matching CPU has entered its retained non-returning terminal route, not merely
that it received a notification or was stopped by a debugger. Late or duplicate
events cannot create a new session. Reentry on an already terminal CPU must remain
safe and must not reset its exception storage or overwrite the first reason.

Expiry or notification failure preserves poison, unresolved membership and all
owners. It must take the platform's qualified fatal disposition; it must not
return a successful stop certificate. No retry, storage release or restart API
is introduced. Arrival and terminal participation remain separate from effective
image protection and continuous exclusion of all future writers.

## x86-64 realization

The next x86 implementation must bind the BSP's actual exception route, including
its TSS and separate owned exception stacks, before ordinary application execution.
Its GDT must preserve the existing kernel and user segment interpretation. Adopted
descriptor/task state needs its own current-context binding; an initial boot
snapshot cannot attest to that later state. Existing ordinary page-fault recovery,
debug, notification and deadline routes must preserve their contracts. An
application fault is not automatically a kernel participant failure.

For the pinned xAPIC VM, investigate NMI delivery to already qualified peers as
the terminal notification mechanism. Its controller completion is dispatch only.
Actual peer entry must bind local identity, retained descriptors/stack/root and
the same failed session. The handler must establish its native calling convention
before entering compiled code, without depending on a user stack, user pointers,
user direction flags, TLS or floating-point state. Nested fault, NMI and terminal
paths need explicit storage and lifetime treatment. A halt loop alone proves none
of these obligations.

Keep the deadline source owned and available for the entire protocol interval.
The preceding continuation fixture restores its temporary HPET borrow; a new
domain-lifetime route must explicitly establish its own compatible clock lifetime.
It must not silently borrow a disabled counter or reset another owner's clock.

Native tests must exercise a real kernel fault and actual peer terminal entry,
including notification while the BSP uses an ordinary process root. Source-built
programs and compiler-owned kernel probes must remain inside the authorized VM.
Pinned application binaries remain unchanged. Read-only observations must
distinguish native terminal entry from debugger suspension and, where claimed,
must separately establish actual halted state. Model events and altered saved
records do not supply that native evidence.

The explicit private USER fixture publishes the actual typed process call's
root and upper stack backing before entry. The AP resolves the corresponding
compiled whole-owner bindings with the existing complete token/registry/cell
validator, including pins and speculative barriers. It verifies both stack
leaves before reading an aligned atomic flag in the retained lower stack page.
A source-built C program releases that flag through its ordinary writable USER
mapping and stays in userspace. Only then does the AP execute the compiler-owned
kernel fault probe. This test introduces no syscall or application ABI, patches
no application, and grants no owner from a numeric address. Independent replay
must require the actual saved CPL-3 frame and source-program instruction bytes;
notification during a kernel interval cannot satisfy the USER case.

Current context includes legitimate provider transitions. The existing process
provider enables write protection and OS SIMD controls before USER entry. Native
observations must bind those exact current values, preserve the AP's distinct
scalar context and retain the historical boot record separately. Treating all
later control values as the boot values would reject ordinary execution; allowing
arbitrary values would fail to establish the required interpretation.

Where hardware halt is claimed, detach the debugger, leave the same VM running
and query every original CPU through the pinned provider's read-only monitor.
Keep negotiation, status, inventory and register-query transcripts. Require the
VM to be running before and after the reads and each actual HLT bit to be set.
Debugger suspension, missing CPUs, state-changing commands or asynchronous VM
state changes cannot certify this observation. This remains separate from native
terminal-entry evidence and never authorizes owner reclamation.

## Architecture mapping and qualification boundary

| Provider | Realization behind the same retained failure contract |
| --- | --- |
| x86-64 | Qualified exception/task/stack route, local controller mode, terminal notification and actual peer entry; preserve user-copy recovery and segment interpretation |
| AArch64 | Qualified exception-level/vector/stack ownership and platform terminal notification or firmware disposition; a masked SGI alone does not establish participation |
| RISC-V | Qualified trap/stack ownership and platform terminal notification or firmware disposition; a hart IPI alone does not establish participation |

Native geometry, controller IDs, vectors and registers remain private to the
provider. The source names typed participant initialization and lifetime rather
than a notification instruction. Existing terminal and continuation fixtures
retain their explicit scopes and exact native behavior. Public initialization
remains refused until complete entry, publication, deadline, failure and retained
lifetime realization is qualified. The remaining firmware/asynchronous paths and
all-root protection obligations stay in scope for full kernel acceptance.

Research inputs include the pinned QEMU
[APIC delivery implementation](https://github.com/qemu/qemu/blob/v10.2.2/hw/intc/apic.c)
and [64-bit interrupt implementation](https://github.com/qemu/qemu/blob/v10.2.2/target/i386/tcg/seg_helper.c).
They help identify the explicit delivery, TSS/IST and hardware-frame obligations;
source inspection alone does not qualify a native route or all hardware targets.

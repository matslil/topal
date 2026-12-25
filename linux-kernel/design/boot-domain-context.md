# Current context at terminal entry

`TK-DEC-300` refines [retained boot-domain failure](boot-domain-failure.md)
under the standing systems-only authorization. An earlier route-readiness bit
records successful adoption; it does not prove the CPU still uses that route.
The terminal handler must check its actual current interpretation before it
publishes terminal participation. Core-language semantics do not change.

Capture current controls, descriptor-register bases and limits, task selector,
code/stack selectors and flags in bounded local storage. Bind them to the same
retained inventory, image/session, participant and exception owner. Validate
the complete normalized hardware frame before following any frame pointer.
Publish the captured values with the participant's first immutable terminal
record only after these checks. External debugger observations independently
check this execution; they cannot replace the handler's admission check.

The initial x86 realization distinguishes the retained BSP bootstrap context,
the secondary participant's owned context, and the BSP's source-owned USER
process context. The expected controls come from their actual producer contracts:
initial boot facts, secondary entry preparation and typed process entry. USER
entry legitimately enables write protection, OS SIMD controls, NX and syscall
entry; equality with the original bootstrap controls is inappropriate.

The BSP's USER context must resolve the actual compiled whole-owner bindings
and validate their current issuer, identity/generation, registry, pins, complete
cells and physical extent. Numeric published root/stack addresses alone grant
no ownership. The current root and stack leaves must match those owners and
the saved USER stack view. The scalar terminal path does not use FS/GS or TLS;
it must not assume that an application's legitimate TLS base equals boot state.
This check grants no permission to resume or restore that context.

An unknown context cannot publish terminal acknowledgment. It retains its
local non-returning disposition while the qualified coordinator retains the
complete pending membership and bounded failure protocol. In particular, an
unobserved early fault must not be assigned an invented reason or entry record.
No context check authorizes reclamation, retry, restart or source arrival.

Context checking must have a closed nonrecursive native call graph and its own
entry-stack bound. Reused whole-owner validation keeps all original checks and
speculative barriers. Its failure disposition must not call through a constructor
back into the same terminal runtime. No existing USER validator is replaced.

Native qualification must cover both kernel and actual USER interruption,
independently compare the published captures with hardware observations, and
distinguish native rejection evidence from altered saved-record controls. Missing
native paths remain acceptance blockers. The private profile does not qualify
every kernel/provider-fatal path, firmware, asynchronous reentry, future roots or
writers, effective image protection, or public participant initialization.

The native rejection fixture uses a compiler-owned AP probe to select the valid
retained bootstrap root instead of its admitted participant root before its real
kernel fault. It changes only the authorized guest. Read-only observations must
show actual rejected fault/notification entries, no AP acknowledgment, a bounded
coordinator failure and complete pending membership. Both CPUs reaching hardware
HLT cannot turn that pending member into a terminal acknowledgment. No application
binary or debugger-injected state supplies the test input.

Other architectures supply the same current-context/owner/session contract with
their exception-level, translation, vector and stack mechanisms. Register names,
descriptor layout and selected control bits stay inside the x86 provider.

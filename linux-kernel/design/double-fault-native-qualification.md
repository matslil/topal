# Owned hardware double-fault qualification

`TK-DEC-319` specifies the conditions for integrating the
[unselected diagnostic](double-fault-probe-component.md) in one private
two-CPU VM candidate. This systems-only change preserves core-language meaning.
Construction and preflight cannot qualify hardware execution. Public
initialization remains refused.

## Storage and original obligations

The original static support issuer retains the complete sixteen-slot pool.
In this candidate alone, reserve the disjoint first 8192 bytes of slot 2
(`pool + 73728`) as a diagnostic view. It contains 4096 table bytes, a ten-byte
IDTR operand at offset 4096 and zero padding. The view uses the existing
retained static owner and creates no new owner or participant. Complete
firmware membership must remain exactly the two original CPUs in slots 0 and 1.
Refuse runtime-enableable or additional members. No existing source, mailbox,
descriptor or exception-stack range overlaps the view. Every other
unused-capacity byte remains zero.

This explicitly refines the [inactive-capacity zero rule](boot-participant-backing.md)
only for the guarded candidate after its diagnostic transition. Keep the
complete original zero state through initialization, the returning source
operations and actual source-built USER entry. After the AP observes the real
USER signal, repeat the existing complete retained snapshot verification,
including every original owner/descriptor binding and unused zero byte, before
preparing the view. Check the view is still zero, copy the unchanged original AP
IDT with only vector 13's present bit cleared, and initialize the exact operand.
Independently verify all 8192 resulting bytes before loading it. All subsequent
paths are nonreturning. No ordinary successful continuation may reuse the changed
capacity or claim the original snapshot still matches. Predecessor profiles
keep their complete zero-capacity requirements and exact validators.

The terminal path must check the complete table/operand/padding again and bind
the AP's actual IDTR to this exact view. The BSP retains its original IDTR and
application recovery gates. Preserve all original current controls, GDT/TSS,
whole USER-owner checks, membership, epoch and purpose requirements. Never
accept an arbitrary alternate base or input-supplied frame displacement. A
failed diagnostic preparation/admission must retain unresolved members and
owners. A single positive case cannot qualify every such fatal interval.

The [snapshot reader](../tools/user-memory/boot_domain_double_view.py) checks
the transition from the ordinary pool to the prepared pool before exception
delivery. It reconstructs both members' exception storage, checks their
mailbox identities against the original processor inventory, checks completed
dispatch, acknowledgment and padding, and compares the diagnostic view and
spare capacity byte for byte. The earlier entry-anchor fixture routes BSP
vector 6 through the domain table. This reader rejects that configuration
even if both captures agree on it. It allows the two
ordinary stacks to change. Its [synthetic cases](../tools/user-memory/test_boot_domain_double_view.py)
cannot establish when the captures were taken, that the AP reached this
transition or that the hardware used the observed bytes. The full snapshot
and subsequent terminal evidence remain separate obligations.

## Closed candidate and native case

Use distinct guarded plan, constructor, runtime, adapter, vector and probe
roles. Keep the original unselected component role refused. The selected probe
must be exactly its reviewed twelve-byte object. Preserve original BSP gates
other than the existing NMI/double-fault routes. Integrate retained-frame entry
at `top - 184` across local validation, records and independent readers, with
the complete compiled closure within the lower 3968 bytes. Bind all final
vector/dispatch/copy/probe bytes and relocation targets before execution.

Keep the original source-built USER handshake unchanged. The BSP must actually
be executing USER code when the AP attempts its invalid selector after LIDT.
Read-only hardware observation must bind the actual pre-fault probe state,
hardware vector 8/error zero on AP IST3, normalized retained frame, adapter
arguments, full thirteen-word local context input and complete AP terminal
publication before acknowledgment. Software INT8 cannot establish hardware
delivery. The architectural #DF saved IP is undefined. Bind the actual
observed value through copies and records without making it a portable
fault-site, restart or resumption guarantee.

Require the original AP purpose 2 and first reason 4104, then actual BSP NMI
hardware/retained entry and independent USER purpose 3. Preserve immutable
first records, actual membership/session/static owner identity, all five active
source owners, inactive owners, unchanged original exception metadata and the
exact diagnostic view through bounded notification/coordinator completion.
Both original records and ack mask 3 must precede completion. Separately observe
both CPUs halted after debugger detachment while the same VM remains running.
No event, owner or acknowledgment may be inferred from controller delivery.

The [publication reader](../tools/user-memory/boot_domain_double_terminal.py)
compares the two ordered record inputs with the original pool, prepared view
and subsequent journal snapshots. It expects independently established layout,
processor identities, pre-fault journal and USER controls. The AP double-fault
record occupies words 224–255. The earlier ordinary AP fault used words
192–223, which must stay unused here. The BSP notification occupies words
64–95. A complete record must be visible at each member's pre-ack observation
and remain unchanged. The post-ack stop can be absent when later evidence
retains the bit. The AP starts coordination after its own acknowledgment.

The [synthetic cases](../tools/user-memory/test_boot_domain_double_terminal.py)
cover the saved frame, local input, publication order and deadline. Hardware
entry and adapter arguments, the complete USER owner validation, actual
current-register comparisons, capture timing and post-detach halt still need
separate evidence.

Use at most four concurrent hardware observation sites. Never inject guest
register/memory state, modify pinned applications, execute privileged diagnostic
instructions on the host or relax host/network/filesystem/resource protections.
Host checks may execute the actual ordinary table preparation/check predicates
on host-owned buffers with nonprivileged stubs. Record that evidence separately.
Reject malformed generated predicates/objects and altered saved observations,
including consistently rehashed table/frame/context buffers. Preserve earlier
image identities and exact current-reader replay of preceding native captures.

The [host-array check](../tools/user-memory/check_double_view_predicates.py)
uses the compiler's [preparation](../../src/topal-compiler/src/runtime/kernel_boot_domain_double_prepare.ll)
and [comparison](../../src/topal-compiler/src/runtime/kernel_boot_domain_double_check.ll)
templates. It omits the probe declaration and binds the remaining operations
to [bounded array helpers](../tools/user-memory/double_view_arrays.c). The
fixture assumes snapshot success and observes the argument to the failure
check. Neither observation establishes live authority or the behavior of the
nonreturning guest handler.

## Review and remaining gates

Risk is high. Before VM execution review complete authority/lifetime, disjoint
storage and membership, construction order, exact generated/linked closure,
frame/stack bounds, first reason/publication/coordinator ordering and independent
observer limits. Failed invariant/preflight checks block execution. Record the
actual review method without claiming an independent reviewer.

Only a fresh successful native case can qualify this bounded profile. It does
not qualify general double-fault recovery, firmware/debug/machine-check classes,
early-copy asynchronous overwrite, general nesting, complete fatal-domain
coverage, continuous lifetime, all-root/alias/future-writer exclusion or public
initialization. The original Linux distribution/UAPI/DTS/container/VM-host
acceptance remains open. No reset, retry, restart, release or reclamation is added.

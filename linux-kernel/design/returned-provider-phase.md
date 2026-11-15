# Returned-provider phase admission

`TK-DEC-303` refines [provider-fatal integration](boot-domain-provider-fatal.md)
under standing systems-only authorization. Core-language meaning is unchanged.
This defines a private compiler/provider phase, not a new source context witness.

## Return, source admission and lifetime

An internal completed-process marker can precede substantial cleanup. Restoring
a parent root and privileged resume stack does not prove successful provider
return, caller result admission or complete outgoing-frame retirement. Treat
those as distinct ordered steps. A returned phase becomes eligible only after
all of them and its ownership/current-interpretation prerequisites hold.

Bind the phase to the exact retained image, session, domain epoch, provider and
invocation. A phase instance is consumed once: expiration or terminal selection
cannot reopen it or revive a stale callback. This introduces no new domain epoch,
failure retry, restart or reclamation authority.

Expire the phase before another native provider call or context-changing effect,
including entry/translation changes, owner release and unknown effects. Do not
wait for that effect to succeed or return. In particular, a failed restoration
call can leave the compiler's `CompletedProcess` enum unchanged while the
machine has already changed. Its error check retains the local unqualified
disposition. Native return, entry restoration, root restoration and owner
release require separate contracts; none inherits admission from another.

## Private resource and entry prerequisites

A provider may use an explicitly owned private phase record to distinguish the
admitted continuation from earlier cleanup. Its inactive initialization, exact
writers, entry/expiration order, memory view and complete lifetime must be
declared and bound before activation. Do not reuse apparently unused controller
words without an ownership/layout contract. Establish a record's readable view
from independent current-interpretation and retained-entry prerequisites before
consulting it; a readiness value cannot establish the safety of its own lookup.

Retain complete source-owner issuer/identity/generation, registry, cells,
physical extents, pins and barriers. Bind current root, restored controls,
entry/frame and privileged stack to the same producer and session. Preserve
the existing bootstrap, secondary, USER and privileged-syscall purposes and
ordinary errors/recovery. Unknown or expired contexts cannot acknowledge entry.
Terminal route selection remains distinct from actual admitted local entry,
acknowledgment and post-detach hardware halt.

## Architecture realization

The portable contract describes successful return, source admission, frame
retirement, resource lifetime and expiration before effects. Each architecture
provider supplies its actual return ABI, control/exception state, frame and
stack realization. It must account for return storage and alignment inside the
existing complete stack budget. A retired call frame does not supply a live
return word or grant ownership from numeric geometry.

In the current x86 investigation, the provider writes controller state `2`,
clears syscall registers and enters cleanup before its successful RET. The
self field clears earlier; six saved caller-register fields clear later.
The actual caller tests the result and retires 104 argument bytes. Its SP then
equals the retained adapter stack's end, so a later call must place its own
return word inside that resource without dereferencing beyond the end. Cleared
syscall resume/self fields cannot establish the later stack anchor.

Restored EFER must bind the actual owned-root entry phase, independently of CR4
and initial adapter-boot controls. Complete owner/mapping admission and exact
nonleaf/leaf status-bit masks remain required. The existing 4096-byte runtime
and 8192-byte constructor allowances remain unchanged. Hardware realization for
other architectures remains separate from these portable obligations.

## Model and activation obligations

### Inactive storage realization

The selected x86 storage candidate uses a separate 256-byte, 64-byte-aligned
zero-initialized object named `topal_x86_returned_phase_storage_v1` in the
retained image-table component. It does not repurpose mailbox words or change
the existing immutable continuation snapshot. Its 32 words are capacity for a
future private content ABI; declaring the object does not initialize a phase
record or permit a writer.

Bind the unique definition to its actual source object, allocation marker and
final linked symbol, complete writable/non-executable load extent, mutable image
role, kernel reservation exclusion and disjointness from all other defined data
objects. Add complete-region RAM/range and initial-zero checks through the
existing static boot-domain resource mechanism. Preserve previous profiles when
this explicit private storage selection is absent.

The inactive descriptor remains descriptive. Actual retained image/session
adoption, current mapping, initialization, allowed writers, ordered publication
and complete lifetime must be qualified before the object supplies phase state.
The content ABI and runtime purpose remain separate implementation stages.

The [ordering model](../tools/user-memory/boot_domain_returned_phase.py) starts
from assumed binding/frame contracts and checks phase transitions only. Its
identities and frame descriptions are model data; it creates no ownership,
memory interpretation, actual native entry or source authority. The
[tests](../tools/user-memory/test_boot_domain_returned_phase.py) distinguish
return, result admission, frame retirement, expiration and terminal selection.
An ordering-model pass cannot activate the native path.

Before activation, bind the actual phase resource, all emitted writers/effects,
producer, current interpretation, full owners/stack and normalized entry. Native
cases must cover healthy open/close, admitted returned failure, actual rejection
in earlier completed-marker cleanup/return, and rejection after expiration
while the old compiler enum still says `CompletedProcess`. Observe expiration
before the context-changing call, including its failure edge. Saved-record
mutations, static instruction controls and actual native rejection remain
separate evidence. Preserve preceding profile bytes and the public gate.

Risk is high: stale phase admission can acknowledge incomplete teardown or
foreign context. Review phase/compiler, resource/ownership, architecture/ABI and
independent-observer roles before native activation. The present model does
not implement the record or runtime purpose. General fatal sites, reentry,
firmware/asynchronous execution, continuous lifetime, all-root/alias/future-writer
protection and full Linux/DTS/distribution/container/VM-host acceptance remain
unfinished. Public initialization stays refused until the complete protocol
is qualified.

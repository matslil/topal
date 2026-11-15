# Reentry before terminal-record acknowledgment

`TK-DEC-315` extends [post-ack reentry](terminal-reentry-qualification.md)
under the existing [retained failure contract](boot-domain-failure.md).
Standing systems-only authorization applies; core-language meaning is unchanged.
The selected peer can enter a valid terminal route and then fail before its
record and acknowledgment obligations have both completed. Preserve that
distinction rather than inferring participation from notification, record
reservation, partial fields or even a completed record alone.

Use three explicit private candidates, sharing the preceding returned BSP
failure, actual peer NMI, unchanged source-built workload and retained owners:

| Candidate | Actual first-party diagnostic boundary | Required peer NMI-record state |
| --- | --- | --- |
| before-record | peer `d.record` entry, before its reservation CAS | all 32 words remain zero |
| partial-record | successful reservation, vector and frame-pointer stores, before frame-word copying | state 1 with only vector/frame fields initialized |
| before-ack | complete record release publication, actual peer kind-2 observation, before the acknowledgment OR | complete state-2 record with its original purpose-2 context |

Each diagnostic executes one reference-free UD2 on the peer only. An explicit
private stage/member predicate selects the first two boundaries; the original
kind/member arguments select the third. The diagnostic and its predicate grant
no access to shared state. Original record stores, CAS, publication order,
context checks and acknowledgment logic must remain intact. Other profiles keep
their original bytes. Bind actual compiled call sites and prove the diagnostic
cannot be reached through another caller or a wrong stage/member predicate.

Capture the peer's actual original `d.record` arguments and all thirteen local
context words before these probes. Prove this initial NMI entry was admitted
with purpose 2, its ordinary source frame and the actual AP descriptor/root
state. Keep this evidence separate from the later unsupported nested context.

The new ordinary exception must use the peer's separate owned ordinary IST
stack. Preserve the complete NMI stack from the diagnostic fault through nested
rejection, including the original frame and live context array. Bind actual
source fault, hardware/normalized nested frames, raw anchor, local view input,
rejected selection and local rejection to saved stack bytes and current controls.
Existing checks must reject the nested context without widening a purpose,
resuming either interrupted handler or publishing another record/acknowledgment.

The BSP's complete first record, first reason 4102, its original acknowledgment,
inventory/domain/epoch and all ownership must remain retained. The peer's record
must stay exactly at the selected boundary: never promote state 1 to complete,
reset it, or manufacture absent context fields. The peer acknowledgment bit must
remain clear, leaving ack mask 1 and pending mask 2, including after local nested
rejection. No successful terminal-completion certificate may appear.

Independently observe the coordinator's existing bounded-wait failure path and
its retained failure flag. Allow its exhaustion observation before or after
nested rejection; do not enforce scheduling through debugger writes. Distinguish
deadline exhaustion from finite-attempt exhaustion where the actual evidence
does so. Separately verify both original CPUs halted after debugger detachment
while the same VM runs. Halt must not certify missing terminal acknowledgment.

Retain exact private roles/schema/type guards, the four concurrent hardware-site
limit, read-only guest observation, existing stack budgets and public refusal.
Require all three fresh native cases, predecessor image preservation, replay of
the preceding captures and controls against incomplete-record promotion, false
acknowledgment, overwritten first reason, frame/stack inconsistency and missing
exhaustion/rejection evidence. Ordinary host predicates and altered saved buffers
remain distinct from native execution. Risk is high; review publication ordering,
partial-state retention, independent entry proofs, separate stack ownership and
coordinator observation independently before activating a candidate.

This matrix qualifies these three interrupted publication boundaries only.
Arbitrary repeated nesting, other asynchronous/firmware transitions, continuous
lifetime, all-root/alias/future-writer protection, public initialization and full
Linux replacement remain unfinished. No retry, release, reclamation, reset or
restart authority is introduced.

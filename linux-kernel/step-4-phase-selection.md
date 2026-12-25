# One-shot returned-phase selection

`TK-DEC-311` implements `TOPAL-SYSTEMS-BOOT-DOMAIN-PHASE-SELECTION-001`
under `TOPAL-REQ-SYSTEMS-KERNEL-IMAGE-001` and
`TOPAL-COMP-SYSTEMS-KERNEL-IMAGE-001`. The
[design](design/returned-phase-selection.md) connects the qualified normalized
view to a private one-shot consumer. Core-language meaning is unchanged.

The consumer establishes the complete independent view before any returned-
record lookup. It then validates the full adopted/content header and live
retained image/session/domain epoch, all complete source owners and the entire
624-byte quiescent controller. Its initial one-call contract binds invocation
exactly 1, actual provider/controller, compiled return label, 104-byte retirement,
saved SP equal to adapter end and recorded retired SP, current owned root,
success result 1 and candidate phase 4. The record cannot establish its own
readable view. Future invocations require a separately bound contract.

One acquire/release compare/exchange selects 4 to 6. Only the winner returns
success; repetition, expiration, stale binding or a lost compare/exchange cannot
retry, roll back or reopen the phase. The test adapter invokes the consumer
twice, observes each result as a machine word and forwards to the unchanged
handler regardless of either result. It introduces no terminal purpose or ack.
Source expiration before subsequent ordinary effects remains unchanged.

## Native evidence

One owned two-CPU QEMU run passes in **210.56 seconds**.
After 33 ordinary exec/exit observations and twelve ordered writer markers,
the actual compiler-emitted post-retirement UD2 supplies **21 captured points**:
the original source/vector/raw-argument/rejection points, two complete local
control/view/result sequences and five selection markers.

Each attempt independently validates the actual initialized twelve-word local
control input, scalar/frame conditions, all five whole owners and pins and
all 2560 bootstrap hierarchy words. The complete controller remains quiescent,
source saved SP equals adapter end and all other record/domain/owner bindings
remain unchanged. No one-past-end SP or unused purpose word is read.

The first attempt reaches bound phase 4, wins selection and returns **1** with
phase **6**. The second repeats the complete view and producer checks, finds
the already selected phase and returns **0**, with phase still **6**. Its binding
rejection occurs before another compare/exchange. The unchanged handler then
rejects the unsupported returned context. No reason, poison, terminal record or
acknowledgment is published; both members remain pending. Separate post-detach
QMP observation verifies both CPUs halted while QEMU runs. Selection and halt
are distinct from actual admitted terminal entry.

The [observer](labs/qemu/x86_64/boot_domain_phase_selection_observer.py) lends its
fourth hardware site sequentially, with at most four concurrent sites and no
application/register/memory state injection. Pinned applications remain unchanged.
Execution stops at the selected fault before full ordinary bank retirement.

## Construction and independent validation

Distinct adapter/runtime/fixture schemas retain old inspector refusal. The
view's compiled reachable path remains unable to access phase state. Consumer
call/reference checks reject terminal publication through both a source-built
call and a direct journal store. An ordinary host executable runs the exact
selection branch and compare/exchange with explicitly assumed view/producer
bindings, checking repetition, expiry and unknown-view rejection before lookup.
That isolated test grants no actual kernel view or native entry evidence.

Complete adapter plus runtime bound is **3239 / 4096 bytes** (96 + 3143),
constructor **6951 / 8192**. No allowance is raised. New roles are registered
only in the test-only link policy; old public roles and initialization refusal
remain unchanged. Fresh construction passes in **356.01 seconds**,
including a newly reconstructed preceding normalized-view kernel and boot image
matching the published bytes.

The [reader](tools/user-memory/boot_domain_phase_selection.py) and
[runner](tools/user-memory/run_boot_domain_phase_selection.py) require the new
exact schema/roles/types. Shared checks take an explicit 4/6 phase schedule only
behind that new guard; older public readers retain phase-4 expectations and no
contracts or observations are relabeled. Both older captured summaries and all
their 20/36 saved controls reproduce in **16.82 seconds**,
with zero new VMs and original receipts unchanged.

Frozen qualification passes **38 selected compiler tests**, **394 USER-memory
tests**, **83 process-memory tests**, non-test compiler checking, formatting,
Rust size and whitespace over **972 unchanged inputs**
in **43.85 seconds**. It repeats actual-data replay and rejects
**36 altered saved observations**, **eight rehashed generated-kernel byte-buffer
controls**, **four nonstack disassembly controls** and **seven saved QMP controls**.
These offline controls remain separate from native execution. Construction,
legacy replay and the final cohort launch zero VMs; this stage runs **one VM**.

All intensive commands use the bounded wrapper, zero swap and retained host
protections, with zero memory-limit/OOM events. Native peak/cap is
460136448/1736871936 bytes;
cohort peak/cap is 814657536/1763471360.
The [receipt](tools/user-memory/results/stage-4-phase-selection.json) binds
source/artifact identities, commands, complete captures and model/component
controls. This is selected validation, not full-workspace or distribution
acceptance, and provides no explanation of an earlier AI safeguard event.

## Review and remaining gate

Risk is high: stale selection or self-authorized lookup could admit an incomplete
continuation. One agent reviewed view-before-lookup, full immutable/producer/
invocation/retirement binding, atomic order, whole owners/mappings and stacks,
actual repetition evidence and unchanged admission gates. Standing systems-only
authorization applies; human merge remains required in the same Step 4 PR.

This selected initial-invocation experiment does not implement actual returned
terminal admission. Next implement the private purpose and qualify healthy
open/close, admitted returned failure, earlier completed-marker cleanup/return
rejection and expired failed-effect rejection before activating that purpose.
All four original native cases remain acceptance blockers. Public initialization,
general asynchronous/reentry/firmware/lifetime/alias/future-writer protection and
full Linux UAPI/DTS/distribution/CLI/Docker/Podman/VM-host replacement remain
unfinished. No reclamation, retry or restart authority is introduced.

Reproduce with the runner's `construct NEW_BUILD_DIRECTORY`,
`preflight CONSTRUCTION_JSON selection NEW_PREFLIGHT_DIRECTORY` and
`run PREFLIGHT_JSON NEW_phase-selection-native-N_DIRECTORY`, each through
`scripts/run_bounded.py -- python3 -B`. Outputs must be new directories inside
`linux-kernel/.cache/x86_64`.

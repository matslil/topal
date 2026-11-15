# Returned-provider phase ordering model

`TK-DEC-303` defines successful return, caller result admission, frame retirement
and phase expiration before later provider effects. It refines
`TOPAL-REQ-SYSTEMS-KERNEL-IMAGE-001` and `TOPAL-COMP-SYSTEMS-KERNEL-IMAGE-001`
through the [systems design](design/returned-provider-phase.md) and
`TOPAL-SYSTEMS-BOOT-DOMAIN-RETURNED-PHASE-001`.

The native producer writes controller state `2` before return cleanup completes.
That marker cannot establish caller admission. An opaque provider can also
change machine context before returning failure while the compiler still names
`CompletedProcess`. The phase therefore opens only after successful return,
actual result admission and complete argument retirement, and expires before
another provider/context-changing effect begins. Expired or selected instances
cannot reopen or revive stale callbacks. Selection does not acknowledge entry.

The [ordering model](tools/user-memory/boot_domain_returned_phase.py) assumes
binding and frame contracts; its values create no ownership, current-context
or source authority. The [transition tests](tools/user-memory/test_boot_domain_returned_phase.py)
cover all 120 five-event permutations and 720 permutations including another
effect, stale aliases/callbacks, foreign identity/frame descriptions, failed
results, repeated consumption and the separate selection/acknowledgment boundary.
These are linear ordering checks, not native concurrency or memory-lifetime proof.
Fresh invocation identity, resource ownership and actual atomic publication
remain implementation/qualification obligations.

## Validation and historical native binding

The [permanent runner](tools/user-memory/run_boot_domain_returned_phase.py)
passes **387 USER-memory and 83 process-memory tests**, including all **15 new
ordering-model tests**, over **913 unchanged inputs** in
**8.89 seconds**. These total 470 model/reader tests; the fifteen
selected tests are included in 387 rather than added again.

The [independent x86 decoder](tools/user-memory/boot_domain_returned_producer.py)
binds the existing 242-byte parent-root/resume/state2/register-clear transfer,
earlier self clear, actual cleanup branch, successful epilogue and caller
result/104-byte argument unwind. It rejects **ten altered byte-buffer controls**
without using a whole-image digest to reject those structural mutations.
Full kernel/function digests are checked separately.

All **376 compiler Rust/LLVM source files** retain their published
identities. The existing kernel, boot image, root source/object and application
image match their committed-stage qualification bindings. This validation reads
those already-qualified artifacts; it does not rebuild or execute a kernel.
The earlier four-checkpoint/19-control native observation is separately hash-bound
to its original preflight/cohort and publication. Its one VM run remains
historical evidence and was not reexecuted or counted in this stage.

New VM runs: **zero**. Returned-phase runtime qualification and public
initialization remain **false**. Peak/limit is
**81326080/1568632832 bytes**, swap disabled,
with zero OOM events or kills. The [receipt](tools/user-memory/results/stage-4-returned-provider-phase-model.json)
retains exact source/log/image bindings and reporting-only deltas.

Reproduce using an unused output directory under `linux-kernel/.cache/x86_64`:
`rtk scripts/run_bounded.py -- python3 -B linux-kernel/tools/user-memory/run_boot_domain_returned_phase.py OUTPUT`.
Its historical inputs must be available with the recorded identities.

## Review and next acceptance work

The intended native change is high risk because stale phases can admit incomplete
teardown or foreign context. One agent reviewed authority/phase, resource/lifetime,
ABI/provider and observation roles; independent byte decoding, historical native
facts and exhaustive event ordering provide complementary evidence. Human PR
review remains required. Core-language meaning and compiler/runtime implementation
remain unchanged; current changes define the systems contract and tools.

Next implement and bind the owned private phase resource, its initialization,
actual caller open/expiration writes, complete producer/current-root/control/
owner/stack view and bounded entry path. Before activation, qualify healthy
open/close, admitted returned failure, actual rejection during earlier state2
cleanup/return, and rejection after expiration while the old compiler enum is
unchanged. Preserve all preceding purposes, errors/recovery, image identities,
stack budgets and public refusal. No private record or new native purpose is
implemented by this model stage.

General fatal/reentry/firmware/asynchronous paths, continuous lifetime, effective
all-root/alias/future-writer protection and complete Linux UAPI/DTS/distribution/
ordinary CLI/Docker/Podman/VM-host replacement remain unfinished.

# Exception reentry after terminal acknowledgment

`TK-DEC-314` addresses the already-terminal reentry obligation in
[retained failure](boot-domain-failure.md), extending the
[four-case native qualification](returned-native-qualification.md) under
standing systems-only authorization. Core-language meaning is unchanged.
This is an explicit private qualification candidate, not public initialization
or a claim that arbitrary reentry is qualified.

Use the existing fully retired returned failure and its actual peer NMI. Only
after that peer has published its complete first record and acknowledged local
terminal entry may a first-party compiler diagnostic execute UD2 on that CPU.
Place the probe in the existing post-ack observation boundary, selected by its
actual kind 3 / participant 1 arguments. The probe itself follows no pointer and
reads or writes no shared state. Other profiles retain their original bytes.

The new ordinary exception uses the AP's separate ordinary IST stack while its
first terminal handler occupies the retained NMI stack. Bind both complete
resources to the same inventory/domain/epoch and actual descriptor state. Capture
the source fault, hardware and normalized nested frames, raw anchor, view input,
rejected selection and actual local rejection. The saved SS is the terminal
handler's current null SS, and its saved SP lies in the NMI stack, not the AP's
ordinary source stack. Existing local admission must reject this unsupported
context; do not widen a purpose or bypass any owner/context predicate.

Prove that the original two complete records, first reason, acknowledgment mask,
owner identities/generations/pins and descriptor support remain retained. The
peer's complete NMI-stack bytes must remain unchanged from the fault through
nested rejection; the new frame and compiled handler must fit the distinct
ordinary stack. No constructor, reset, release, retry or source continuation is
authorized. A prior acknowledgment remains evidence of the original admitted
terminal entry; it does not acknowledge the nested context.

The coordinator may finish before or after nested rejection. Observe both events
without enforcing a debugger-created scheduling order. Require unchanged first
records and monotonic legitimate notification/completion fields, no new ordinary
AP record and no additional acknowledgment event. After both events, separately
verify both original CPUs halted with the VM running. Retain all owners after
protocol completion.

Use distinct test-only roles/schema/type guards. Preserve the original native
profile and public refusal. Explicit closed-function/instruction checks may
admit the probe's one exact UD2 function only in this candidate. The existing
view/selector/local-admission closure checks and 4096/8192-byte budgets remain
required. Keep the observer read-only and within four concurrent hardware sites;
unused ordinary-retirement checkpoints may be disabled once the actual
nonreturning source fault is observed. Never inject guest registers or memory.

Fresh native evidence, predecessor image preservation and replay of previous
captures are separate obligations. Reentry before record completion, other fault
classes/transition windows, firmware, continuous lifetime, all-root/alias/future-
writer protection and the full Linux replacement goal remain unfinished. Risk
is high: review immutable record/ack meaning, separate stack ownership, hardware
reentry versus ordinary call graphs, actual nested rejection and observation
ordering independently.

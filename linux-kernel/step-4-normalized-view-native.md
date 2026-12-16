# Native normalized returned-view qualification

`TK-DEC-310` implements
`TOPAL-SYSTEMS-BOOT-DOMAIN-RETURNED-VIEW-NATIVE-001` under
`TOPAL-REQ-SYSTEMS-KERNEL-IMAGE-001` and
`TOPAL-COMP-SYSTEMS-KERNEL-IMAGE-001`. The
[design](design/normalized-returned-view-native.md) connects the
[view component](step-4-returned-view-component.md) to an explicit private
exception-entry fixture. Core-language meaning is unchanged.

A distinct plan, adapter and fixture/schema retain the complete source,
producer, constructor, owned-root activation, image/session and entry binding.
The selected vectors preserve interrupted R15 in RDX before compiled entry.
The new closed adapter observes raw arguments, invokes the view component,
observes its Boolean result as a machine word and forwards the original vector
and frame to the unchanged handler regardless of that result. No returned
terminal purpose is selected. Complete raw/renamed linked objects, their final
function markers and source call boundaries remain bound independently.

The constructor's complete BSP/AP gate policy is unchanged, including BSP
vector 6 on IST 2 and the preserved user-copy page-fault gate. Adapter plus
runtime bound is **3063 / 4096 bytes** (96 + 2967), constructor
**6951 / 8192 bytes**. No allowance is raised. New role names are registered
only in the test-only link policy; public link roles and source refusal remain
unchanged. Older adapter and fixture inspectors reject the new selection.

## Actual local validation and unchanged rejection

One owned two-CPU QEMU run passes capture, replay and separate post-detach halt
in **207.51 seconds**. It performs 33 ordinary exec/exit
observations and twelve writer markers, establishing actual provider return,
caller admission and complete 104-byte argument retirement. The compiler's
actual post-retirement UD2 then yields **ten separately captured points**:
source fault, hardware vector entry, raw argument, local scalar-predicate input,
successful scalar/frame/owner/table boundaries, returned view result and old
handler rejection.

The scalar input consists of the twelve initialized local control words. The
unused purpose word is not read. Their actual pointer is aligned and wholly
inside the captured owned IST stack; independently read stack bytes match the
input words. Actual current SS is 0, saved CS/SS remain 16/24, and the saved
SP equals the retired adapter end without a one-past-end read. Captured controls,
descriptors, the complete five-word hardware/seven-word normalized frame and
root argument match the independent observations.

Every point retains all five complete source owners, generations, registry/cells,
extents and pins, all 2560 bootstrap hierarchy words, support descriptors,
ordinary retained banks and the complete 624-byte quiescent controller. The
view returns **1** only after its actual local guard/owner/table path. The
record remains invocation 1, candidate phase 4; journal, reason, poison,
terminal records and acknowledgment remain unchanged. Both members stay pending.
The unchanged handler rejects the unsupported returned purpose. Separate QMP
observation confirms both CPUs halted while QEMU remains running. Neither a
successful view nor hardware halt establishes phase consumption or admission.

The [observer](labs/qemu/x86_64/boot_domain_normalized_view_observer.py) lends its
fourth hardware site sequentially and uses at most four concurrent sites. It
injects no application, memory or register state. Pinned application binaries
remain unchanged. Execution stops at the selected fault before complete
ordinary bank retirement; this is not distribution or general exception
qualification.

## Independent readers and frozen evidence

The [reader](tools/user-memory/boot_domain_normalized_view.py) and
[runner](tools/user-memory/run_boot_domain_normalized_view.py) retain exact
separate schema/role/type guards. Six shared read-only checks are factored with
explicit parameters; new contracts are never relabeled to satisfy older guards.
The preceding public reader reproduces its published actual-capture summary
and all 20 saved controls in **5.68 seconds**, with zero VMs.
Historical failed native receipts from that earlier stage remain unchanged;
this replay makes no normalized-view execution claim.

The new native observations reject **36 altered saved controls**. Frozen
qualification independently repeats replay, those controls, **eight rehashed
generated-kernel byte-buffer controls**, **four nonstack disassembly controls**
and **seven saved QMP controls**. These are offline controls, distinct from
actual native execution. The full selected compiler cohort also reruns local
snapshot and forbidden-record component tests.

Qualification passes **35 selected compiler tests**, **391 USER-memory tests**,
**83 process-memory tests**, non-test compiler checking, formatting, Rust size
and whitespace over **964 unchanged inputs** in
**40.90 seconds**. Fresh construction passes in
**361.13 seconds**, including a freshly reconstructed preceding
entry-anchor kernel/boot image matching the published bytes. The first build
attempt remains failed because the new component roles were not yet registered
in the test-only link policy; its log and original receipt are retained. Both
build attempts launch zero VMs; this stage runs **one VM total**.

All intensive work uses the bounded wrapper, zero swap and existing host
protections, with zero memory-limit/OOM events. Native peak/cap is
438304768/1833713664 bytes;
qualification peak/cap is 856334336/1895419904.
The [receipt](tools/user-memory/results/stage-4-normalized-view-native.json)
binds actual sources/artifacts, commands, complete captured files and independent
replay. These are selected checks, not full-workspace or Linux replacement
acceptance. Ordinary build/test outcomes establish no cause of an earlier AI
safeguard event.

## Review and remaining activation gate

Risk is high because a view result could be mistaken for terminal authority.
One agent reviewed portable/architecture ABI, closed linked provenance, complete
stack/gate preservation, actual local guard observations, full owners/mappings,
unchanged dispatch and independent readers/negative controls. Standing systems-
only authorization applies; human merge remains required in the same Step 4 PR.

Next bind the producer and complete quiescent controller to one-shot phase
consumption, then qualify all four original returned-phase native cases before
activating a returned purpose. Existing purposes, expiration before subsequent
effects and public refusal remain intact. General asynchronous/reentry/firmware,
continuous lifetime, all-root/alias/future-writer protection and full Linux
UAPI/DTS/distribution/CLI/Docker/Podman/VM-host replacement remain unfinished.

Reproduce construction using the runner's `construct NEW_BUILD_DIRECTORY`, then
`preflight CONSTRUCTION_JSON view NEW_PREFLIGHT_DIRECTORY` and
`run PREFLIGHT_JSON NEW_normalized-view-native-N_DIRECTORY`, each through
`scripts/run_bounded.py -- python3 -B`. Output directories must be new and inside
`linux-kernel/.cache/x86_64`; native runs use the existing bounded VM protocol.

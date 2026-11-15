# Experimental returned-invocation writers

`TK-DEC-307` implements `TOPAL-SYSTEMS-BOOT-DOMAIN-RETURNED-WRITERS-001`
under `TOPAL-REQ-SYSTEMS-KERNEL-IMAGE-001` and
`TOPAL-COMP-SYSTEMS-KERNEL-IMAGE-001`. The private selected kernel now records
begin, actual provider return, caller result admission, complete argument
retirement and expiration at their actual native boundaries. Ordinary execution
still completes. A separate negative selection expires before the next source
operation, passes null through the existing restoration interface, observes its
failed result and rejects attempted consumption of the expired candidate.

The [design](design/returned-phase-writers.md) defines the portable roles;
only their x86-64 implementation is selected. Candidate phase 4 and expired
phase 5 grant no returned terminal-admission purpose or acknowledgment. Public
initialization remains refused. The [preceding content stage](step-4-returned-record-content.md)
retains its separate initialization scope.

Each callback binds its exact compiled native return site, retained adapter
stack, affine R15 root, current controls, BSP selectors/descriptors and sealed
compiled entry/provider interpretation before allocator or record lookup. It
reconstructs all five complete issuer/identity/generation/registry/cell/pin
owners, requires disjoint physical extents and actual CR3 equal to the bootstrap
owner, and checks all 2560 words of that owner's five-page hierarchy. Only
applicable hardware accessed/dirty status bits may differ; unused entries remain
zero. This qualifies those exact private calls, not arbitrary native or
normalized interrupt entry. Initial memory-attribute provenance remains tied
to the retained closed entry/provider contracts.

The immutable header and fixed provider/controller/resource bindings precede
ordered compare/exchange transitions. Begin issues invocation 1 and binds the
actual provider-return label and retired SP. The provider result survives the
return and admission callbacks. The complete 104-byte unwind precedes candidate
publication. Expiration is emitted before lowering any subsequent operation's
calls, stores or ownership/context effects, including the later failure edge.
Compiler completion rejects an unclosed candidate. Failure parks locally
without recursive abort, shared reason, poison or terminal acknowledgment.

## ABI investigation and native qualification

An independent read-only investigation on the published predecessor captured
actual process-entry and post-unwind boundaries. It established EFER 0xd00,
CR4 32, CR0 changing from 0x80000011 to 0x80010011, SP ending exactly at 0x180000,
and eight-byte callback padding while arguments remain live. The one-past-end
retired SP is never read as a return word. Prepared entropy/self state and the
complete 624-byte quiescent controller are different contracts; initialization's
416-byte view and the 65536-byte allocation remain intact.

That investigation's overall harness result remains **failed**: it deliberately
stopped at the ABI boundary and subsequently missed the harness's later
`TOPAL_KERNEL_USER_BACKING_OK` requirement. Separate readback passed validation
of its completed captures. It supplies ABI evidence, not full retirement or an
explanation of any earlier AI safeguard interruption. No result is relabeled.

The initial Healthy writer run passed, but the first negative run failed in
its observer: GDB rejects a zero-byte memory read at the actual retired SP,
which equals the resource end. The observer now records an empty suffix without
reading memory there. A regression test exercises zero/live suffixes against a
GDB-like API that rejects zero-length reads. The original failure remains
failed; both final selections were rerun with the corrected frozen observer.
This was an instrumentation defect, not a guest assertion or AI safety notice.

Two final owned two-CPU QEMU qualification runs pass. Healthy completes in
**203.80 seconds**, with **15 writer markers** distinguishing
before view validation, after full checks before lookup, and after each write.
It also completes constructor adoption/content publication, three actual source
bridge returns, **33 exec/exit observations**, all five ordinary owner roles and
the full seven-phase retained-bank retirement. Invocation remains 1 and the
final candidate is expired. The failed-restoration case passes in
**196.43 seconds**, with **18 writer/rejection markers**, the
actual restoration result 0 and unchanged quiescent producer/expired record.
Static lowering binds the failure edge while the old compiler state is
`CompletedProcess`; that compiler enum is not a native memory observation.
Both domain member bits remain pending, with no reason or terminal ack.
Separate post-detach QMP observation verifies both CPUs halted while QEMU runs.
That hardware halt is not terminal admission.

The [observer](labs/qemu/x86_64/boot_domain_returned_writers_observer.py) hands
the fourth hardware site between source return, writer markers and actual
restoration return, and retains the ordinary checkpoints. It injects no guest
register, memory or application state. The [reader](tools/user-memory/boot_domain_returned_writers.py)
independently decodes exact native call sites, padding, result test, unwind and
expiration, and replays whole owner/table/controller/record/stack/support bytes.
It rejects **19 Healthy and 21 negative saved-record controls**. Separate
structural controls reject **eight Healthy and eleven negative altered copies
of generated kernel bytes**, with hashes rebound so instruction decoding must
reject them. These controls are not native rejection executions. Pinned
third-party application binaries remain unchanged.

## Frozen checks and review

Fresh construction passes in **531.61 seconds**, with zero VM
runs. The preceding content kernel and boot image match the published
predecessor byte-for-byte. A distinct runtime role/schema/inspector preserves
older inspector refusal. Runtime conservative stack is **2439 / 4096 bytes**;
the constructor remains **6935 / 8192 bytes**. No limit is raised.

The [runner](tools/user-memory/run_boot_domain_returned_writers.py) binds
construction and all existing construction inputs before preflight/launch.
Three observation tools and their regression test were added after construction without changing
any captured construction input. Frozen qualification passes **28 selected
compiler tests**, **388 USER-memory tests**, **83 process-memory tests**, non-test
compiler checking, formatting, Rust size and whitespace over
**945 unchanged inputs** in **38.57 seconds**.
It replays completed native results and launches zero additional VMs. Stage
accounting includes **five VMs total**: one ABI investigation with the original
overall failure retained, an initial passing Healthy run, a failed negative
observer run, and the two final passing qualification runs. This is selected
validation, not full-workspace, distribution or container acceptance.

All intensive commands use the bounded wrapper with swap disabled. Construction
peak/cap is 1301233664/1828044800
bytes; Healthy 346017792/1785741312;
negative 371982336/1790046208.
Zero memory-limit/OOM events and existing host protections are retained.

Risk is high because a stale phase or wrong current-view interpretation could
admit privileged execution. One agent reviewed authority/phase, complete
ownership and mapping, ABI/stack, all following operation effects and independent
observation. Compiled call-graph checks prove the prelookup view reaches no
record reader/writer or shared failure publisher. Closed object/import/stack
checks, fresh byte preservation, actual native ordering, independent replay and
separate saved/static controls provide complementary evidence. Standing chat
authorization covers these systems-only changes; core-language meaning remains
unchanged. Human merge remains required for the existing Step 4 PR.

The [receipt](tools/user-memory/results/stage-4-returned-writers.json) binds
commands, frozen sources, artifacts, the original failed ABI probe and passing
readback, both native runs, controls and reporting-only deltas. Reproduce
construction with the ignored compiler test
`systems_boot_image::domain_failure::returned_writers::tests::returned_writers_construct_both_selections_and_preserve_content_image`
through the bounded wrapper. The permanent runner's `preflight CONSTRUCTION
healthy|expired NEW_CACHE_DIRECTORY` and `run PREFLIGHT NEW_NATIVE_DIRECTORY`
commands keep build-only evidence separate from VM execution. Historical
unchanged-source guards remain strict.

Actual returned-failure admission, early-cleanup rejection and complete
normalized-entry/current-view adaptation remain required before enabling the
returned terminal purpose. All four cases in the original returned-phase design
remain the acceptance set; this experimental stage does not satisfy that gate.
General initialization/fatal/reentry/firmware/asynchronous paths, continuous
lifetime and all-root/alias/future-writer protection, and full Linux UAPI/DTS/
distribution/CLI/Docker/Podman/VM-host replacement remain unfinished.

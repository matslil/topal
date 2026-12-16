# Retained-domain handling for selected provider failures

`TK-DEC-302` connects selected nonreturning source/provider failures to the
retained participant domain in an explicit x86-64 qualification fixture. A new
privileged syscall purpose binds the actual process producer and its retained
kernel stack. Standing systems-only authorization applies; core-language meaning
is unchanged.

`TOPAL-REQ-SYSTEMS-KERNEL-IMAGE-001` and
`TOPAL-COMP-SYSTEMS-KERNEL-IMAGE-001` connect through the
[systems design](design/boot-domain-provider-fatal.md) and
`TOPAL-SYSTEMS-BOOT-DOMAIN-PROVIDER-FATAL-001` to the
[source emitter](../src/topal-compiler/src/systems_root_encoder_boot_participants.rs),
[syscall emitter](../src/topal-compiler/src/systems_process_entry_start.rs),
[private runtime](../src/topal-compiler/src/systems_boot_domain_syscall_context.rs),
[complete image construction](../src/topal-compiler/src/systems_boot_domain_native_tests.rs),
[independent producer reader](tools/user-memory/boot_domain_process_producer.py),
[native observer](labs/qemu/x86_64/boot_domain_provider_inspect.py) and
[permanent qualification runner](tools/user-memory/run_boot_domain_provider.py).

## Selected behavior and preserved interfaces

The checked source route becomes available after actual initialization and
immediate retention returns, retained tables, entered continuation and initial
bootstrap translation, with no preparation in progress. Result-check failures
before that admission retain their local disposition. Qualified conditionals
preserve the successful branch and use an ordinary aligned C ABI call into the
nonreturning route.

The syscall diagnostic runs only in the explicit owned/process provider test
selection, after all 15 USER register saves, privileged-stack switching, the
existing live-state check and syscall-number normalization. An unchanged
[source-built C application](labs/qemu/x86_64/user_extent_boot_domain_syscall_cases.c)
issues an ordinary getpid request before the synthetic startup path. This
diagnostic deliberately takes a fatal route; it does not qualify successful
getpid behavior. Default provider factories and other syscall behavior retain
their preceding implementation. No third-party application binary is patched.

The private selection and new runtime module exist only in test builds; linker
roles are confined to the existing test-build allowlist. Public initialization
continues to be refused. This work does not grant authority from an observation
record or publish a source current-context/protected-image witness.

## Producer, ownership and ABI admission

Kernel execution inside a syscall is purpose 4, distinct from bootstrap, AP and
interrupted USER execution. The new component keeps the original runtime and
USER-purpose templates, all five whole-owner checks and both USER-stack leaves.
It binds the compiled controller's live state, self, process root, source-owned
parent root, complete saved registers and saved privileged continuation.

The privileged stack is independently bound to the retained initial adapter's
actual stack resource, current producer and session. Numeric geometry alone
creates no ownership. Its complete identity translation is checked after owner
admission and a barrier. Only architected accessed bits at nonleaves and
accessed/dirty bits at actual leaves may differ. The terminal handler does not
follow the incoming stack or depend on USER GS/TLS.

Five saved producer words leave the saved resume value 8 modulo 16. The selected
call reserves 8 bytes before CALL, giving the callee an entry 16 bytes below that
value and the required 8 modulo 16 alignment. Padding and return word stay inside
the existing 4096-byte allowance. Runtime, native reader and static decoder bind
this exact producer shape. The constructor keeps its 8192-byte budget, including
the already reserved imported abort allowance; exception stacks remain separate.

The independent reader requires each original role's exact owner count and pins:
counts `[5,5,1,503,2]`, pins `[1,1,1,1,2]`. USER-stack ownership already required two
pins in the native validator. Issuer, identity/generation, registry, cells, extent,
mapping and pin checks remain required.

## Native evidence

The five distinct profiles are healthy continuation, bootstrap fatal, syscall
fatal, early unready AP and rejected syscall context. The two complete failure
profiles require actual matching hardware entry on both CPUs. The early AP
parks locally before producer lookup, reason/readiness publication or arrival;
the qualified BSP must retain it as pending after a bounded deadline. The
rejected syscall profile selects the retained initial adapter root, which cannot
satisfy process-purpose admission. It must publish no admitted record,
acknowledgment or coordinator. HLT is verified separately from completion.

Complete source, object, linked inputs, actual failure site, producer, application
and boot-resource bindings precede any native run. Read-only observations and
independent replay bind actual source calls/returns, application instruction and
arguments, all saved USER registers, retained owners, immutable hardware frames,
13 context words, support-root words and retained backing. The new BSP-first
reader does not alter the preceding AP-first profile's causal requirement.

The frozen cohort passes **78 leaf commands over
1,088 unchanged inputs** in **10,929.94 seconds**.
It includes **21 explicitly selected VM protocols**: five new provider profiles
and sixteen preceding source/domain/continuation/entry/backing/startup protocols.
The full compiler suite passes **433 tests**, with **53 ignored**,
and executes additional legacy VM fixtures beyond those 21 selected protocols.
Ignored test appearances, replay evaluations and altered records are not VM runs.

Broader checks pass **661 frontend tests, 263 semantics tests and 455 memory/
model/reader tests** (372 USER-memory and 83 process-memory). The 16 new provider
models are included in the USER-memory total. Provider/owner/layout/public-refusal,
non-test/default ABI, workspace/all-target, formatting and source-size checks pass.

| Profile | Actual terminal entries | Pending mask | Saved-record controls | Halt controls |
| --- | --- | --- | --- | --- |
| Healthy | — | — | 23 | 0 |
| BootstrapFatal | 2 | 0 | 69 | 7 |
| SyscallFatal | 2 | 0 | 89 | 7 |
| UnreadySecondary | 1 | 2 | 82 | 7 |
| RejectedSyscallContext | 0 | 3 | 69 | 7 |

The five profiles reject **332 saved-record controls** and **28 separate
QMP halt controls**. Independent CLI readback and the pre-report audit repeat
those evaluations on the same captures; repetition adds no distinct controls or
VM runs. Healthy continuation checks three bridge returns and seven retirement
phases. Bootstrap/syscall terminal completion, early pending membership and
rejected context remain separate outcomes.

Constructor bounds range from **6,471 to
6,487 / 8,192 bytes**; runtime bounds range from
**1,623 to 1,623 / 4,096 bytes**.
All sixteen preceding kernel/boot-image pairs and the legacy build-only kernel
preserve their committed identities. Original native runtime/USER/whole-owner
templates remain unchanged; only the explicit new runtime adds syscall purpose 4.
The five new kernel/boot pairs, root source/objects and application images also
preserve their bytes across the final two reader-only corrections.

Peak/limit is **2,010,644,480 /
2,010,546,176 bytes**, with **16,545 maximum-limit
events**, zero OOM events/kills and validation swap disabled. Workloads remain
inside the authorized VM with existing host and resource protections.

The initial build-only attempt failed because the test linker allowlist omitted
the two new private roles. That failure remains recorded. A later native attempt
timed out before terminal observation; review established the selected call's
incorrect saved-resume/callee alignment, which was corrected within the original
stack budget. A subsequent attempt captured actual syscall dispatch, both
terminal entries, completion and HLT, but failed independent readback because the
reader incorrectly assumed one pin for every owner. The native two-pin USER-stack
validator was unchanged. A focused replay on that existing capture rejected
three altered pin records; it was not an additional VM run or a complete cohort.
The next full attempt passed the healthy, bootstrap and syscall profiles, then
failed early-AP readback: it incorrectly expected NW set despite the compiled
trampoline clearing it, and expected a continuation snapshot before the failed
initialization could create one. Exact early controls and the still-live loan
with zero completed calls/snapshot are now required. A scoped replay of the
existing capture rejected 82 saved-record and seven QMP controls, with no new VM.
The reported qualification uses fresh complete builds and selected VM cases.
These engineering failures do not establish an AI safeguard decision.

The [receipt](tools/user-memory/results/stage-4-boot-domain-provider-fatal.json)
binds the raw frozen result, independent pre-report capture audit, source review,
evidence files and explicit reporting-only changes.

The post-run audit initially rejected its committed predecessor receipt under
a cache-only path guard. The repaired guard permits that exact receipt only
after checking its committed HEAD bytes; the retained failed audit record and
archived auditor distinguish this tool failure from the passing frozen cohort.
A second audit attempt confused an archive's source catalog with a QEMU manifest
of the same filename. Catalog entries now bind their explicit archived source
paths and hashes to the recorded frozen inputs. Both failed audit attempts are
retained separately and add no VM runs.

To reproduce the complete
cohort, choose an unused output directory under `linux-kernel/.cache/x86_64` and
run `rtk scripts/run_bounded.py -- python3 -B
linux-kernel/tools/user-memory/run_boot_domain_provider.py OUTPUT`.

## Review and remaining acceptance

Risk is high because privileged entry, phase interpretation, ownership,
concurrency and stack bounds interact. One agent reviewed design, provider,
ownership/security and independent-reader roles. Independent decoding, object
inspection, actual native captures and altered-record/model controls supply
complementary evidence. Human PR review remains required.

General fatal sites, transition/restorable roots, firmware/reentry/asynchronous
paths, continuous lifetime and effective all-root/alias/future-writer protection
remain acceptance blockers. Public initialization and full Linux UAPI, DTS,
distribution, ordinary CLI, Docker/Podman and VM-host replacement remain
unfinished. Other architectures continue to inform the portable contracts;
native implementation remains x86-64.

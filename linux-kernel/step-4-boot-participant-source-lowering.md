# Checked source initialization reaches native participant entry

`TK-DEC-301` connects checked participant initialization and its exact affine
lifetime consumer to actual native work in the explicit x86-64 qualification
fixture. The source, entry descriptor and resource keep their existing meanings.
Standing systems-only authorization applies; core-language meaning is unchanged.

`TOPAL-REQ-SYSTEMS-KERNEL-IMAGE-001` and
`TOPAL-COMP-SYSTEMS-KERNEL-IMAGE-001` connect through the
[systems design](design/boot-participant-source-lowering.md) and
`TOPAL-SYSTEMS-BOOT-PARTICIPANT-SOURCE-LOWERING-001` to the
[native emitter](../src/topal-compiler/src/systems_root_encoder_boot_participants.rs),
[provider selection](../src/topal-compiler/src/systems_provider.rs),
[compiler boundary tests](../src/topal-compiler/src/systems_artifact_tests_boot_participants.rs),
[native cases](../src/topal-compiler/src/systems_boot_participant_source_lowering.rs)
and [independent reader](tools/user-memory/boot_participant_source_lowering.py).

## Real operations and exact lifetime consumption

The complete checked boot source explicitly requests initialization after its
retained-table observation. That console observation has no startup effect in
this selection. Initialization consumes ready startup/support/entry states and
calls the existing bounded context bridge. Its successful actual return creates
the pending arrival result. The immediate consumer calls retained-domain
validation through a separate bridge invocation before ordinary continuation.

The native emitter independently tracks the initial admission window, pending
consumption and retained state. It rejects missing, duplicate, late, reordered
or interleaved operations and a selected fixture without the source operations.
Actual ownership, entry, controller, exception and failure checks remain in the
unchanged native components. Neither source operation constructs authority from
a numeric observation, releases supporting backing or requests another epoch.
Inactive-bank retirement later performs its own separate validation; participant
roots remain independent of those retired banks.

The explicit provider selection retains both semantic operation identities in
its plan. It is available only in the qualification build. Ordinary public
planning and native emission continue to refuse initialization. Earlier console
fixtures keep their original selection and native bytes.

## Native evidence

The artifact binds the exact checked source, semantic identities and operation
indices to the root object and final linked image. Read-only observations capture
each actual bridge call and its saved return address. Independent ELF decoding
requires two calls in the actual compiled boot root, operations zero and one,
with result admission and immediate consumption. The later inactive-bank
validator must call from a separate linked site. Console output cannot replace
these native observations.

Terminal replay requires actual pre-ack entries and complete immutable
frame/current-context records for both CPUs. A monotonic acknowledgment mask
may acknowledge only participants whose native entry was observed. The AP must
acknowledge before sending the BSP notification; every observed post-ack stop
must include its actor's bit, and coordinator completion must include both.
This preserves the obligations behind the old fixed-five-breakpoint check while
allowing a separate post-ack debugger record to be absent. The recorded entry
and the closed handler's target-local acknowledgment write remain necessary;
a mailbox value or hardware halt cannot replace either.

The healthy case returns from initialization, immediate retained validation and
late validation, prints the source arrival observation once, and executes three
ordinary application transfers. Kernel-fault and unqualified-root cases fail
before initialization returns: neither publishes source arrival nor executes
the consumer. Actual USER interruption occurs only after both source operations
returned and preserves the real owned process context. Domain fault, pending
membership and post-detach hardware halt retain their separate existing checks.

The frozen cohort passes **57 leaf commands over 1,380 unchanged inputs** in
**9,395.24 seconds**, including **sixteen explicitly selected VM protocols**: four
source-operation cases and twelve preceding domain, continuation, entry, backing
and startup cases. Three direct compiler-emission tests pass, as do five selected
terminal-ordering model tests. The full compiler library passes **431
tests**, with **52 ignored**; those ignored appearances are not native runs.
The full compiler suite also executes legacy VM integration fixtures. Those
additional runs are separate from the sixteen explicitly selected protocols.

The broader checks pass **661 frontend tests, 263 semantics tests and 439
memory/model/reader tests** (356 USER-memory and 83 process-memory), plus provider,
whole-owner, layout, public-refusal, default-ABI, workspace/all-target, formatter
and Rust source-size checks. The five selected terminal-ordering tests are also
included in the USER-memory total.

For the four new source cases, independent replay rejects **28 source-call
controls** and **110 domain frame/owner/halt controls**: 46 kernel, 51 USER and
13 rejected-context cases. Those controls alter saved records only. The preceding
domain cohort repeats its controls separately; repeated evaluations do not create
additional distinct controls or VM executions.

The constructor bounds are **6,487 / 8,192 bytes** for scalar
cases and **6,727 / 8,192 bytes** for USER. Runtime
bounds are **1,311 / 4,096 bytes** and
**1,535 / 4,096 bytes**, respectively. Sequential bridge
calls retain the existing separate caller and borrowed-stack bounds. The additional
retention call does not increase any native stack allowance.

| Profile | Kernel bytes | Kernel SHA-256 |
| --- | --- | --- |
| healthy | 1906384 | `1c2722f5c1c9f8f7e0a9401e1e4137ca2bf97b8ab2711c32b2e2a71560a22d4d` |
| kernel-fault | 1906384 | `a63e97c20cb3b02dc670f00b2755ca8eb2a7dc5315f040a0b29bbd7b728a429a` |
| userspace-fault | 1910240 | `a602b06463b3d366b085978118f4d0e98cdd3fff7d6f23712f6b2798b9133531` |
| unqualified-root | 1906384 | `ab9d2bbf246af814d1b61f547ddb3b2ecd8696a26c61caa0e58620c616dc6f18` |

All twelve preceding native kernel/boot-image pairs and the legacy build-only
kernel preserve their recorded bytes. The new source fixture images change
because their boot roots now emit explicit initialization and retention calls.
No native runtime template or original whole-owner validator changes.

Peak/limit is **2,204,020,736 /
2,203,869,184 bytes**, with **15,338 maximum-limit
events**, zero OOM events/kills and validation swap disabled. Host protections
and the bounded wrapper remain in force.

The initial full-suite attempt is retained as failed: its publication test
expected 65 placements while the unchanged public placement generator emitted
66. A guarded, one-line assertion correction was followed by an exact test
rerun and a fresh frozen cohort. This correction changes neither public
placement generation nor native runtime behavior. The receipt binds the failed
record, failure log, correction and successful rerun separately.

The [receipt](tools/user-memory/results/stage-4-boot-participant-source-lowering.json)
separates actual protocols, independent replay, saved-record controls, original
frozen inputs and final reporting identities. Native workloads stay inside the
authorized VM. Pinned application binaries, host protections, the bounded memory
wrapper and existing native stack allowances remain in force.

## Review and remaining acceptance boundaries

Risk is high because source admission, affine consumption, native entry and
retained concurrent failure interact. Single-agent source/IR, provider/ABI,
ownership and observation reviews are supported by direct emitter controls,
actual VM cases and independent ELF/frame/owner readers. Human PR review remains
required. This qualification fixture does not open public native publication.

General provider-fatal integration, early/unready-target and reentry evidence,
firmware/asynchronous paths, continuous lifetime and all-root/alias/future-writer
protection remain acceptance obligations. No source current-context or protected
image witness, scheduler, restart or reclamation operation is introduced.
Original Linux UAPI, DTS, distribution, Docker/Podman and VM-host replacement
acceptance remains unfinished.

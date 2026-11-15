# Provider failures in the retained participant domain

`TK-DEC-302` extends the [checked source connection](boot-participant-source-lowering.md)
and [current-context contract](boot-domain-context.md) under the standing
systems-only authorization. Core-language meaning is unchanged. The purpose is
to connect nonreturning source/provider failures to the retained domain while
preserving ordinary application errors and recovery.

## Phase and context prerequisites

A fatal dispatcher cannot establish memory interpretation by reading a readiness
flag from storage whose interpretation has not yet been established. Select a
retained terminal route only where the compiler/provider's existing phase,
producer and owner contracts establish its read and entry prerequisites. Retained
initialization alone does not qualify every later provider call site. Before
adoption, or when the current context is not qualified, keep the local
nonreturning disposition and retain unresolved membership elsewhere.

The initial selected realization uses the existing owned hardware-notification
entry and its normalized frame. Dispatch and delivery do not establish terminal
participation: only actual qualified local entry may acknowledge it. There is no
new software-interrupt frame contract, source assembly operation or source
current-context witness. A future different mechanism needs its own entry proof.

The kernel part of a syscall under a process root is a separate purpose from
interrupted USER execution and bootstrap execution. Before admitting it:

- bind the actual compiled process-entry producer, saved privileged continuation
  and live process state to the same retained image/session;
- resolve all five existing whole source owners without removing issuer,
  identity/generation, registry, cell, physical extent, pin or barrier checks;
- bind the privileged stack view to the retained initial adapter's actual stack
  resource and complete mapping, using the producer's saved continuation rather
  than an application pointer or a matching numeric stack range alone;
- keep the entire existing 4096-byte abort-call allowance inside that resource
  and admit an interrupted kernel SP only inside that continuation window;
- adapt the actual saved continuation to the callee's ABI, counting alignment
  storage inside that same allowance and preserving the original resume value;
- check the actual root, controls, selectors and normalized hardware frame;
- preserve the existing USER-purpose validator and independent USER stack view;
- avoid dependence on application TLS or an assumed USER GS value in the
  terminal handler, and preserve the complete syscall save/stack-switch contract.

The initial adapter's stack resource comes from its complete retained boot
binding, not a frame token invented from its address. An artifact description or
matching address alone grants no owner, current-context or restoration authority.
Any missing producer, mapping or lifetime binding remains an activation blocker.

## Failure integration and ownership

Route only failures already specified as nonreturning. Preserve errno results,
user-copy recovery, ordinary application exceptions, source cleanup and retirement
obligations. Review global provider references, containing process-entry fatal
labels and frame-gateway failure paths separately. Hosted component-adapter traps
are independent test dispositions; do not turn them into ring-0 entry routes.

The first reason, epoch, complete membership and retained owners remain monotonic.
Every local acknowledgment must follow its own admitted entry. A participant
that fails before readiness/arrival cannot publish an invented entry or reason;
the qualified coordinator retains that pending member and reaches bounded
failure. Hardware halt remains separate from protocol completion. No failure
permits source arrival, ordinary success, retry, another epoch or reclamation.

Keep the terminal native call graph nonrecursive and retain existing stack
allowances. Failure in owner/context checking must not recurse through the same
constructor or terminal validator. Unknown interpretation cannot justify a
shared-memory lookup or a borrowed stack.

## Qualification and architecture mapping

The explicit test-only image plan selects healthy continuation, bootstrap fatal,
syscall fatal, early-unready AP or rejected syscall context. It requires the
existing source/retained-domain plan and keeps default factories unchanged.
Source abort dispatch is available only after the real initialization and
retention returns are admitted, while the initial bootstrap translation remains
active. The result checks themselves keep their local failure target. Conditional
dispatch preserves the successful branch and uses an aligned ordinary call into
the nonreturning route; it does not jump into a C ABI function. Other source
phases keep their preceding disposition.

The selected syscall diagnostic requires the complete USER register save,
privileged-stack switch and live-state check before its getpid branch. It leaves
other requests and the early local fatal label unchanged. The rejection variant
selects the retained initial adapter root before dispatch; that valid but foreign
root must not grant process-purpose admission or acknowledgment. This is a
compiler-owned negative diagnostic inside the authorized VM.

The x86-64 process producer's saved continuation is 8 modulo 16 after its five
saved words. It is a resume boundary, not an already aligned C call boundary.
The selected nonreturning call reserves 8 bytes before CALL, so the callee entry
is 16 bytes below that saved value and has the required 8 modulo 16 alignment. Both
padding and return word remain inside the original 4096-byte depth bound. The
validator requires the actual producer's exact alignment and admits interrupted
SP only at or below that callee entry. It does not accept both incompatible
producer shapes or enlarge the runtime stack budget. Other architectures bind
their own producer and call ABI behind the same portable stack contract.

The build-only fixture must bind the final source, calls, result-check targets,
producer, exact failure site, linked inputs, adapter resource and application
before a future native run. The five complete image constructions remain
separate from live producer, stack ownership, current context and terminal-entry
qualification. No static binding or ignored test appearance establishes those
native obligations.

Use a distinct explicit qualification selection so earlier source and native
fixtures preserve their bytes. Bind complete source/IR, the actual failure site,
producer, linked code, owner/stack views, normalized frame and independently
captured current state. Required native cases cover healthy continuation, a BSP
fatal in a qualified bootstrap phase, a kernel fatal inside an ordinary syscall,
and an AP fatal before readiness or arrival. Cover actual rejection where native
rejection is required; saved-record and model controls remain separate evidence.

The [independent producer reader](../tools/user-memory/boot_domain_process_producer.py)
decodes the actual root argument, saved continuation/roots, LSTAR target and
complete syscall register-save/stack-switch sequence. This is instruction-binding
evidence only. Retained boot-resource ownership and actual current-context,
producer, privileged-stack and session observations remain separate requirements.

The selected syscall-fatal fixture uses a
[source-built ordinary getpid caller](../labs/qemu/x86_64/user_extent_boot_domain_syscall_cases.c).
It uses the existing direct-entry adapter before the synthetic ABI startup,
which itself issues getpid. Bind native evidence to this application's actual
syscall instruction and saved return address. An unexpected return attempts an
ordinary diagnostic exit and cannot fall through into that startup sequence.
The independent application binding checks source/linked/image hashes, the
complete copied code, actual ELF entry branch, complete entry adapter and its C
call target, and the syscall adapter bytes. This remains static evidence; native
application entry, request arguments and the saved return PC must be observed.
Its peer remains parked after normal owned entry and readiness, awaiting the
terminal notification. It does not use the preceding USER-signal fault trigger.
Any return to the application fails this deliberately nonreturning diagnostic.
This setup qualifies its actual coordinator/entry ordering only; it does not
establish a universal ordering between first reason and coordinator election.

The early-unready negative component enters a local nonreturning disposition
at the first compiled AP entry. It follows no producer pointer, writes no shared
reason and publishes no readiness or arrival. The BSP's actual bounded deadline
and qualified terminal route must retain that AP as pending; a local AP halt
cannot satisfy its missing terminal participation.

The portable contract names a qualified nonreturning terminal route and retained
ownership. The provider owns its hardware notification, vector/exception-level,
stack and frame realization. General fatal call sites, syscall transition windows,
firmware/asynchronous reentry, continuous lifetime and effective all-root/alias/
future-writer protection remain qualification obligations. Public initialization
stays refused until the complete protocol is qualified. Full Linux UAPI, DTS,
distribution, Docker/Podman and VM-host replacement acceptance remains in scope.

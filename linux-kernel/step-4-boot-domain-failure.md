# Retained processor failure during kernel and USER execution

`TK-DEC-299` adds an explicit private x86-64 failure profile to the continuing
participant fixture. Previously, a local failure could park one processor while
its peer continued. The new profile retains the failure reason, membership,
exception storage and supporting owners, then observes actual peer terminal
entry separately from notification delivery. Native tests distinguish faults
while the BSP runs kernel code from notification interrupting ordinary USER code.

`TOPAL-REQ-SYSTEMS-KERNEL-IMAGE-001` and
`TOPAL-COMP-SYSTEMS-KERNEL-IMAGE-001` trace through the
[systems design](design/boot-domain-failure.md) and
`TOPAL-SYSTEMS-BOOT-DOMAIN-FAILURE-001` to the
[portable protocol](tools/user-memory/boot_domain_failure.py),
[native entry objects](../src/topal-compiler/src/systems_boot_domain_failure.rs),
[constructor](../src/topal-compiler/src/systems_boot_domain_constructor.rs),
[terminal runtime](../src/topal-compiler/src/runtime/kernel_boot_domain_failure.ll),
[native tests](../src/topal-compiler/src/systems_boot_domain_native_tests.rs) and
[independent reader](tools/user-memory/boot_domain_failure_native.py).
Standing systems-only authorization applies. Core-language meaning and public
initialization refusal remain unchanged.

## Owned routes and monotonic failure

The BSP adopts its own GDT, TSS and IDT in the retained exception owner. The
first six GDT entries preserve the existing kernel/user segment interpretation;
the BSP TSS uses selector 48 and the AP keeps selector 32. Only the BSP's NMI
and double-fault gates change. Existing user-copy recovery, debug, deadline,
notification and ordinary exception gates keep their previous contracts.

Each complete 24 KiB exception owner contains metadata and three separate 4 KiB
stack views for notification, fault and double-fault entry. These views are not
fabricated suballocation owners. The compiler's vector object normalizes the
selected hardware frames, clears DF/IF, aligns the native stack and calls a
non-returning handler without USER pointers, TLS or floating-point assumptions.
Object inspection covers exact vector bytes/relocations, direct-call closure,
architectural instruction sites and conservative stack bounds.

The constructor preserves historical boot facts and separately checks its
adopted current route. Each CPU publishes readiness only after its local entry
checks. The qualified clock remains enabled and retained across ordinary work;
its counter is not reset. The preceding profile's temporary-clock behavior is
not silently reused as a domain-lifetime guarantee.

Failure atomically latches reason and actor together, poisons the entry/domain
journals and records actual owned exception entry. One notifier sends to the
peer and waits within a single bounded clock interval. Request, controller
delivery and terminal-entry masks remain separate. An ordinary constructor
failure requests self-notification; that request cannot publish a terminal ack.
An early unqualified CPU cannot write shared failure/terminal records. Missing
members remain pending and every supporting owner remains retained.

## Actual kernel and USER observations

The healthy profile returns through the existing stack bridge, executes the
ordinary source-built transfer workload through the pinned BusyBox shell and
checks the retained domain again before unrelated inactive-bank retirement.
The adopted BSP descriptors intentionally differ from the preceding profile's
unchanged original descriptors; the new oracle checks their complete contents.

The kernel-fault profile executes a compiler-owned AP `UD2` while the BSP stays
in its constructor. The USER profile uses a source-built C program rather than
patching an application. At the actual typed process call, the compiler
publishes its root and upper stack backing. The AP resolves the exact root and
two-frame stack bindings through the complete existing whole-owner validator,
including issuer, generation, provenance, pin count, registry and every cell.
It verifies both stack leaves before reading the lower stack page.

The C program releases an aligned atomic flag through its ordinary writable
USER stack mapping and stays in userspace. The AP acquire-loads that real flag
and executes its kernel fault probe. Read-only hardware breakpoints capture the
actual C entry and the resulting native terminal entries. Independent replay
requires the saved BSP frame to contain CPL 3, its owned process root and an
instruction inside the actual source-built probe. Source-image bytes, all five
active source owners and the three inactive preparation owners are checked.
Legitimate current CR0/CR4 transitions match the existing process provider,
including OS SIMD controls; the AP retains its distinct scalar context.

After GDB detaches, a task-owned Unix monitor observes the same two-CPU VM.
It sends only capability negotiation and read-only status/inventory/register
queries. The VM must remain running before and after the reads while both
actual HLT bits are set. Independent replay checks the complete transcript and
rejects debugger suspension, omitted CPUs, state-changing commands and VM-state
events. This hardware-halt evidence remains separate from terminal entry.

## Validation and resource evidence

The frozen cohort passes **44 leaf commands over 1,068
unchanged inputs** in **2,782.14 seconds**. All **11 VM protocols** pass:
three current healthy/kernel/USER cases and eight preceding continuation,
terminal-entry, backing and startup protocols. Current fault readbacks reject
**57 altered saved records** (26 kernel and 31 USER), separately from the
preceding readers' controls.

Seven current compiler-component tests and fifteen terminal-protocol tests pass.
The broader matrix passes **661 frontend, 263 semantics and 429 memory-model
tests** (346 USER-memory and 83 process-memory), along with the existing source
refusal, component/owner/provider/layout, default-ABI, workspace/all-target,
format and source-size checks. Ignored unit appearances are not counted as
executed native protocols.

The current constructors use conservative bounds **6,455 bytes**
for healthy/kernel mode and **6,695 bytes** for USER mode
within the existing **8,192-byte** stack. These bounds include the imported
runtime's entire 4,096-byte allowance. The independently bounded terminal runtime
uses **679 / 4,096 bytes**, including its normalized hardware frame,
alignment and call word. Preparation/gateway/bridge remains **8,064 / 8,192 bytes**;
no stack allowance increases.

| Profile | Kernel bytes | Kernel SHA-256 |
| --- | --- | --- |
| healthy | 1902152 | `ce25267b128d66834c1e2ed80d6454416a1dbae15c2fe91ceabb9b167019be9a` |
| kernel-fault | 1902152 | `0101b16e76f3e3ef872c1f74c2a3b1d449b60b0456c3de6d49ce6a9dc467a77c` |
| userspace-fault | 1904624 | `a67baa8bdee42e7346e7d6912d66563b9ce6b73ede5cc64ff76f6fa428974773` |

All eight preceding native kernel/boot-image pairs preserve their recorded
bytes, and the legacy build-only image remains unchanged. Peak/limit is
**1,981,476,864 / 1,981,366,272 bytes**.
`memory.events` records **10,087 maximum-limit events**, zero OOM events
or kills, and zero validation swap. The bounded cap and host protections remain
in force.

The [receipt](tools/user-memory/results/stage-4-boot-domain-failure.json)
retains the frozen command/source identities, native observations, exact linked
objects, readbacks and altered-record controls. The seven component tests and
portable interleavings are distinct from the explicitly executed native cases.
Counterexamples alter saved records only; they do not inject guest state or
modify pinned application binaries.

Prefix trials exposed observer integration errors: a scalar-read helper name,
metadata-versus-address lookup, duplicate local symbol names and an incorrect
assumption that USER CR4 equals boot CR4. The fixes preserve strict global
symbol uniqueness, bind locals to their actual producer ranges and check the
existing provider's exact control values. The frozen cohort rebuilds the final
implementation and does not count those earlier failed wrappers as passing.
None of these build/reader outcomes diagnoses an AI safety interruption.

Risk is high because this change crosses exception entry, concurrent failure,
ownership and retained lifetime. Review checks authority/traceability, unchanged
USER validators, whole-owner derivation, preserved recovery gates, bounded
native call graphs and the independent frame/owner/QMP oracles. Test-module
registrations move to a companion file to keep the existing 2,000-line source
ceiling; no ceiling, host protection or bounded resource allowance is raised.

## Remaining acceptance boundaries

This is qualification of the explicit AP-fault/BSP-notification profile on the
pinned two-CPU QEMU provider. It does not certify public
`InitializeBootParticipants`, produce source arrival/stop authority or prove
effective kernel-image protection. The runtime records normalized frames,
participant identity and first reason; this stage's current-context evidence
comes from independent native observation rather than a new source-publishable
context witness.

All synchronous BSP exception dispositions, global provider-fatal/admission
integration, native missing/unready peers and reentry/firmware/asynchronous
paths still need their required realization or qualification. Preserving an
ordinary application-fault gate is not proof of complete Linux signal handling.
All-root permissions, writable aliases and continuous future-writer exclusion
remain acceptance obligations. Neither arrival, delivery, terminal entry nor a
halt snapshot grants owner reclamation. The original distribution, complete
Linux UAPI, driver, DTS, container and VM-host replacement goal remains open.

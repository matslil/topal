# Interrupted root argument at normalized entry

`TK-DEC-308` implements `TOPAL-SYSTEMS-BOOT-DOMAIN-ENTRY-ANCHOR-001` under
`TOPAL-REQ-SYSTEMS-KERNEL-IMAGE-001` and
`TOPAL-COMP-SYSTEMS-KERNEL-IMAGE-001`. The private x86 vector stub now preserves
the interrupted continuation's root value as an explicit ABI argument before
compiled entry may reuse its register. The [design](design/returned-entry-anchor.md)
defines a portable interrupted-anchor input, with architecture-specific source
register, exception frame and argument realization. Core-language meaning is
unchanged.

Each of the 256 selected 32-byte x86 vector slots copies interrupted R15 into
RDX before its first CALL. The seven-word normalized frame, DF/IF establishment,
call alignment, original IST conventions and nonreturning tail are retained.
Static checks reconstruct every old slot by removing only that register copy.
Older vector inspection rejects the new argument ABI. A separate thin adapter
observes the vector, normalized frame address and raw anchor, then forwards
the original vector/frame arguments to the unchanged existing handler. The
raw value authorizes no pointed-to read, ownership, phase lookup or terminal
acknowledgment. A helper's subsequently reused live register is not a substitute
for the explicitly preserved interrupted value.

The selected constructor installs BSP vector 6 on ordinary-fault IST 2 through
a pure gate-policy provider. Every other BSP gate, including user-copy page
fault, and the AP gate policy retain their previous values. The separate
constructor role/schema/inspector rejects the policy import in older inspectors.
The adapter's compiled entry calls only observation and the old handler; its
policy function has no callees. Independent disassembly checks permit only
stack memory operands, excluding raw-anchor dereferences. Complete adapter plus
runtime bound is **2503 / 4096 bytes**, and constructor
**6951 / 8192 bytes**. No allowance is raised.

## Actual exception-entry evidence

One corrected owned two-CPU QEMU run completes its capture and post-detach
halt protocol in **195.72 seconds**. Its overall receipt remains
failed because post-processing lacked a `hashlib` import. A separate corrected
reader replays the exact captured bytes in **5.82 seconds**,
with zero new VMs. Only that import changed; all producer sources and observer
bytes remain unchanged, and the observer is independently regenerated exactly.
Historical source guards still refuse the changed reader rather than being
weakened. The new replay binds the original frozen sources, artifacts and exact
reader correction; it does not relabel the original overall result.
Twelve writer markers establish begin, actual provider return, source result
admission and complete 104-byte argument retirement. The compiler then emits
an actual UD2 inside this private retirement experiment, before the next source
operation's emitted expiration. That terminal probe introduces no exception to
expiration before ordinary source operations. The record remains invocation 1,
candidate phase 4; no returned terminal purpose is enabled.

The [read-only observer](labs/qemu/x86_64/boot_domain_entry_anchor_observer.py)
hands its fourth hardware site through the source fault instruction, actual
vector-6 entry, compiled anchor observation and old handler's local rejection.
It records actual source R15, the hardware five-word frame, the seven-word
normalized frame and the RDX argument independently. The raw argument equals
the actual interrupted register and owned bootstrap root. Current SS changes
from source 24 to entry 0; saved CS/SS remain 16/24. Actual retired SP equals
the adapter end and supplies an empty suffix, with no one-past-end memory read.

All four points bind the same BSP/thread, current root, complete five source
owners and pins, all 2560 bootstrap words, full 624-byte quiescent controller,
record, support descriptors and ordinary retained banks. The record and domain
journal remain unchanged. Both domain members stay pending: no shared reason,
poison, terminal record or acknowledgment is published. Separate post-debugger
QMP observation verifies both CPUs halted while QEMU runs. Hardware halt does
not establish terminal admission. The observer uses at most four hardware sites
and injects no guest register, memory or application state.

The same run completes the initial constructor's adoption/content markers,
two actual source bridge returns and **33 exec/exit observations** before the
selected terminal fault. It stops after four preparation phases and does not
complete ordinary bank retirement. This is raw-ABI and existing-handler rejection
evidence, not the admitted-returned-failure acceptance case or general exception
qualification. Pinned application binaries remain unchanged.

The first VM attempt remains **failed** after a 600-second timeout. It reached
the source fault site but not the intended vector observation. Independent
readback of its actual saved BSP IDT confirms vector 6 remained the original
zero gate. Its actual later exception path was not observed and is not inferred.
The corrected constructor/provider installs that gate explicitly. The failed
receipt and captured bytes are preserved separately; no result is relabeled.
These engineering outcomes establish no cause of an earlier AI safeguard event.

## Frozen validation and remaining work

Corrected fresh construction passes in **353.74 seconds**, with
zero VM runs. The preceding writer kernel and boot image match the published
predecessor byte-for-byte. Initial build-only evidence remains separately bound
to its original sources; it is not reused as the corrected construction.
The [runner](tools/user-memory/run_boot_domain_entry_anchor.py) preflights exact
source/artifact identities and the composed observer before launch. The
[independent reader](tools/user-memory/boot_domain_entry_anchor.py) decodes
all 256 stubs statically and qualifies the one actual vector-6 native path.
It checks the entire BSP/AP descriptor data, including every preserved gate.

Frozen qualification passes **31 selected compiler tests**, **388 USER-memory
tests**, **83 process-memory tests**, non-test compiler checking, formatting,
Rust size and whitespace over **952 unchanged inputs**
in **35.42 seconds**. Independent replay rejects **20 altered saved
observations**, **eight rehashed generated-kernel byte-buffer controls**, **four
nonstack disassembly controls** and **seven saved QMP controls**. These controls
are distinct from native rejection. The cohort launches zero additional VMs:
**two stage VMs total**: the original gate-misconfiguration timeout and corrected
capture/halt run with its original reader failure retained. Current replay
qualification passes separately.
This is selected validation, not full-workspace or distribution acceptance.

All intensive commands use the bounded wrapper, zero swap and existing host
protections, with zero memory-limit/OOM events. Construction peak/cap is
1070968832/1833164800 bytes;
native 386113536/1763340288;
code qualification 735350784/1826279424.

Risk is high because reading a reused register can silently bind a foreign
root. One agent reviewed authority/portable ABI, exact architecture entry,
whole frame/stack accounting, gate preservation, raw-value nonauthority,
unchanged handler dispatch and independent observations. Static closure/stack
checks, old-inspector refusal, fresh predecessor identity, actual exception
captures and independent replay provide complementary evidence. Standing
systems-only authorization applies; human merge remains required in the same
Step 4 PR. The [receipt](tools/user-memory/results/stage-4-entry-anchor.json)
binds exact commands, sources, artifacts, both failure/correction records and
reporting-only deltas.

Reproduce construction through the bounded ignored compiler test
`systems_boot_image::domain_failure::entry_anchor::tests::entry_anchor_constructs_and_preserves_preceding_writer_image`.
The permanent runner accepts `preflight CONSTRUCTION anchor NEW_CACHE_DIRECTORY`
and `run PREFLIGHT NEW_entry-anchor-native-N_DIRECTORY`, with native execution
through the same bounded wrapper. Historical source/schema guards remain strict.

Next establish independently safe normalized current-view/owner/stack admission
and phase consumption, then qualify actual returned-failure admission, early
completed-marker cleanup rejection and normalized expired-failure rejection.
All four original returned-phase cases remain the activation gate. Public
initialization, general fatal/reentry/firmware/asynchronous paths, continuous
lifetime, all-root/alias/future-writer protection and full Linux UAPI/DTS/
distribution/CLI/Docker/Podman/VM-host replacement remain unfinished.

# Four-case returned-purpose native qualification

`TK-DEC-313` implements `TOPAL-SYSTEMS-BOOT-DOMAIN-RETURNED-NATIVE-001`
under `TOPAL-REQ-SYSTEMS-KERNEL-IMAGE-001` and
`TOPAL-COMP-SYSTEMS-KERNEL-IMAGE-001`. The
[design](design/returned-native-qualification.md) connects the preceding closed
terminal component to explicit private qualification candidates. Standing
systems-only authorization applies; core-language meaning is unchanged.

Four owned two-CPU QEMU cases pass with unchanged source-built workloads and
pinned applications. Candidate roles remain test-only, with exact case/schema/
type guards and unchanged production/public refusal.

| Case | Seconds | Writer markers | Final phase | Observed disposition |
| --- | ---: | ---: | ---: | --- |
| healthy | 201.35 | 15 | 5 | ordinary retirement |
| returned | 206.99 | 12 | 6 | purpose 5 / peer purpose 2; ack 3 |
| early | 195.38 | 3 | 1 | no ack; pending 3 |
| expired | 200.84 | 15 | 5 | no ack; pending 3 |

Healthy execution jumps around the private fault, expires before the next effect
and completes ordinary restoration/cleanup. Returned failure executes the
compiler-owned post-retirement UD2. It independently establishes view before
lookup, binds the complete producer and initial invocation, selects 4 to 6 once,
repeats full local view/selected bindings and captures the actual thirteen-word
context input to record publication. The twelve initialized control words are
the same captured local array, with purpose 5 initialized afterward. Complete
record publication precedes BSP ack, peer NMI record/ack and terminal completion;
first reason 4102 remains preserved, with returned/secondary purposes 5 and 2.

Early cleanup faults in the first-party provider immediately after its state-2
store, before saved-register clearing, SWAPGS, successful RET or caller frame
retirement. Its captured scalar interpretation rejects before phase lookup.
Expired execution closes phase 4 to 5 before an ordinary null-argument restore,
observes its actual false result and faults on that failure edge. The lowering
method's state remains `CompletedProcess` there; the valid returned view cannot
reopen the expired phase. Both rejected cases retain pending mask 3 without
poison, terminal record or ack. Separate post-detach QMP observations verify
both CPUs halted in all three fault cases. Halt is distinct from acknowledgment.

## Binding and validation

The [reader](tools/user-memory/boot_domain_returned_native.py) independently binds
every selected source call/return/hook/fault and the early provider transfer or
null-restore failure branch. It reconstructs hardware and normalized frames,
actual local controls, complete source-owner issuers/generations/pins/cells and
all 2560 hierarchy words, controller and record state, retained support and
ordinary banks. The [observer](labs/qemu/x86_64/boot_domain_returned_native_observer.py)
lends at most four concurrent hardware sites without application/register/memory
state injection. Actual publication and peer events remain separate captures.

All preceding normalized-view and selector closure obligations remain required.
The complete selected adapter/runtime and constructor stay within 4096 and 8192
bytes respectively; no allowance is raised. Fresh construction preserves the
preceding phase-selection kernel and boot image byte-for-byte. Older fixture
guards refuse the new candidates without relabeling any prior receipt. Both
preceding public readers also reproduce their original captured summaries and
all 20/36 saved controls with zero new VMs. The
[compiler checks](../src/topal-compiler/src/systems_boot_domain_returned_native_tests.rs)
and [guard tests](tools/user-memory/test_boot_domain_returned_native.py) link
the rule to construction and exact candidate identity separately from execution.

Frozen qualification passes **42 selected compiler tests**, **397 USER-memory
tests**, **83 process-memory tests**, non-test compiler checking, formatting,
Rust size and whitespace over **985 unchanged inputs**
in **60.30 seconds**. It replays all four actual capture summaries and
rejects **24 altered saved-observation controls** and **9 rehashed
generated-kernel byte-buffer controls**, separately from native execution.
The final cohort launches zero VMs; this stage's successful matrix runs four.
The [receipt](tools/user-memory/results/stage-4-returned-native.json) binds
commands, source/artifact/observer identities, complete captured files, resources
and retained failed attempts. Host memory caps, zero cgroup swap, filesystem and
network boundaries and host security remain in place.

An initial host test compilation was killed by its cgroup's OOM limit. Reducing
host test debug information allowed compilation under the same requested cap;
kernel/LLVM code-generation settings and protections were unchanged. A later
construction failed on a missing older syscall marker in the early candidate.
The exporter condition was corrected and the complete set rebuilt. These are
separate resource/compiler failures and provide no AI-safeguard diagnosis.
Construction may reclaim file cache at its cap; complete recorded event counters
remain authoritative, with failed/killed runs retained separately.

## Review and remaining kernel acceptance

Risk is high: incomplete or stale context could otherwise acknowledge entry.
One agent reviewed exact compiler timing, enum versus machine state, independent
view before lookup, complete owners/controller/record, actual local purpose,
record-before-ack and peer order, stack accounting, source identity and unchanged
public gates. Human merge remains required in the existing Step 4 PR.

The four cases qualify this selected initial-invocation protocol only. Public
initialization and general asynchronous/reentry/firmware/continuous-lifetime/
alias/future-writer protection remain unfinished, as do full Linux UAPI, DTS,
distribution/CLI, Docker/Podman and VM-host replacement. No retry, reclamation,
owner release or restart authority is introduced.

Reproduce with the [runner](tools/user-memory/run_boot_domain_returned_native.py)
commands `construct NEW_BUILD`, `preflight CONSTRUCTION_JSON CASE NEW_PREFLIGHT`
and `run PREFLIGHT_JSON NEW_NATIVE`, through `scripts/run_bounded.py`, using new
directories under `linux-kernel/.cache/x86_64`. Case names are `healthy`,
`returned`, `early` and `expired`. Native directory names follow
`returned-native-CASE-N`; host test construction uses debug information level 0.

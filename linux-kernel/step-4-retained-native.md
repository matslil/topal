# Native retained frames and same-IST rejection

`TK-DEC-317` implements the private four-case matrix in
`TOPAL-SYSTEMS-BOOT-DOMAIN-RETAINED-NATIVE-001` under
`TOPAL-REQ-SYSTEMS-KERNEL-IMAGE-001` and
`TOPAL-COMP-SYSTEMS-KERNEL-IMAGE-001`. Standing systems-only authorization
applies; core-language meaning is unchanged. See the
[design](design/retained-entry-native-qualification.md) and
[receipt](tools/user-memory/results/stage-4-retained-native.json).

Four owned two-CPU QEMU runs pass. The original admitted BSP ordinary exception
is interrupted by a second vector 6 using the **same ordinary IST top**.

| Case | Seconds | BSP record state | Ack mask | Pending mask |
| --- | ---: | ---: | ---: | ---: |
| before-record | 209.20 | 0 | 0 | 3 |
| partial-record | 208.44 | 1 | 0 | 3 |
| before-ack | 210.41 | 2 | 0 | 3 |
| after-complete | 211.27 | 2 | 3 | 0 |

State 0 remains entirely empty. State 1 retains only reservation, vector and
frame-pointer stores. The pre-ack state-2 record is complete with its original
purpose-5 context, but still does not acknowledge entry. The final case first
completes the original BSP/AP records, acknowledgments and coordinator protocol.

## Complete entry integration and native evidence

The [entry component](step-4-retained-entry-component.md) keeps 128 bytes for
hardware landing and retains the seven-word frame at `top - 184`. The selected
local frame validator and normalized-view predicate use that address together;
the former landing at `top - 56` cannot qualify. Each complete adapter/runtime
fits **3591 / 3968 bytes**, separately from landing, within the original owned
4096-byte exception region. Owners, TSS/IST tops and descriptor geometry remain.

The [compiler](../src/topal-compiler/src/systems_boot_domain_retained_native.rs)
and [tests](../src/topal-compiler/src/systems_boot_domain_retained_native_tests.rs)
retain complete current-context/owner checks, original record CAS/stores/release/
ack order, 51 unaffected functions and their references/call graphs/frames in
each case. The snapshot's machine bytes stay unchanged; its single frame
relocation moves by 128 bytes. Distinct guarded vector/runtime/adapter identities
allow these private candidates while the original component role stays refused.
Public and production initialization remain closed.

The [reader](tools/user-memory/boot_domain_retained_native.py) independently
decodes all 256 final vectors, dispatch/copy/stop bytes and targets. Actual
original hardware/retained frames, local snapshots, all thirteen context words
and compiled return sites establish first admission separately from nesting.
The completed case additionally observes actual peer NMI hardware entry and its
admitted purpose-2 record input before publication and acknowledgment.

Every run captures actual diagnostic fault, reused hardware landing, zero copy
result and local-stop entry. The second saved SS is the actual current zero
selector; its saved SP lies in the original retained region. **All 3968 lower
stack bytes** remain identical through these points, including the first frame
and thirteen-word context. No second compiled adapter, view, local handler,
record or acknowledgment is admitted. The upper disposable landing may change.

The first reason 4102, inventory/domain/epoch and all owners remain retained.
In the first three cases the coordinator has not started: no notification,
delivery, wait expiry or peer terminal acknowledgment is invented. Both members
remain pending; the peer's preexisting parked state is not terminal entry.
The final case independently binds actual original coordinator completion.
Global observation ordinals allow the peer acknowledgment observation before or
after that completion without debugger scheduling injection.

The [observer](labs/qemu/x86_64/boot_domain_retained_native_observer.py) uses
read-only hardware-site loans and a watch for any second compiled entry; the
four-site limit and host/VM boundaries remain enforced. All four runs separately
verify both CPUs halted after debugger detachment while the same VM runs. Halt
does not supply missing acknowledgment or allow owner reclamation.

## Qualification and preservation

The [runner](tools/user-memory/run_boot_domain_retained_native.py) supplies
construction, snapshot, preflight and native commands. Fresh construction builds
all four candidates and reproduces all three preceding kernel/boot-image pairs
byte-for-byte in **1169.53 seconds**. Its **1005 construction
inputs** remain unchanged. Five explicitly named reader/observer files are not
construction dependencies; they are included in the subsequent complete
**1010-input** cohort frozen before preflight and VM execution.

All **51 selected compiler tests**, **412 USER-memory tests**, **83 process-memory
tests** and **one separate construction-preservation test** pass: **547 total**.
Non-test compiler checking, formatting, Rust size and whitespace pass; all prior
selected compiler test names remain. The affected offline checks take
**44.10 seconds**. Current readers replay all **ten** preceding
actual VM captures with exact summaries and saved controls, without relabeling
contracts or reexecuting those VMs.

An ordinary host harness exercises the actual selected frame predicate in
**3588 cases** and rejects two wrong geometries. Actual diagnostic predicates
exercise **192 argument pairs** and eight negative variants; twelve compiled
malformed components are rejected. The selected snapshot body passes **20 host
cases**, including permitted flags and all twelve control fields, and three
malformed variants. Its machine bytes and references match the selected object
in all four candidates. These host tests execute no privileged instruction or
stack pivot and grant no live ownership or native exception evidence.

Independent post-run relocation comparison binds **240 final runtime/adapter
functions** to their selected objects. The final cohort replays all four actual
captures in **66.66 seconds** and rejects **77 altered saved-record
controls**, **28 rehashed code/contract controls** and **12 altered saved-buffer
controls with matching digests**. Even changing the purpose in every frozen
lower-stack copy together is rejected by its independent original-context
binding. These controls execute no changed guest code and inject no guest state.

Compiler work retains the approved 1455 MiB wrapper; VMs/readback use 1043 MiB.
Host reserve and zero cgroup swap remain. The four-VM matrix takes **844.19
seconds**, peaks at **1053024256 bytes** and records no memory-max events or OOM
kills. Construction/readback file-cache reclaim events remain separate from OOM.
All counters and original preliminary failures are retained in the receipt.
The initial component preservation check needed the exact snapshot-relocation
change identified above. The initial host snapshot harness omitted `dso_local`;
preserving the selected declaration restored exact byte/reference identity.
Neither issue was a guest assertion, OOM kill or AI safety notice.

## Review and remaining acceptance

Risk is high. Single-agent review separately covers higher-level retention and
authority, complete frame/stack geometry, final code/references, initial versus
nested admission, publication/ordering and evidence limits. No independent
reviewer is claimed. Complete invariants and all four preflights passed before
candidate execution. The source/observer/kernel identities remain recorded.

The matrix qualifies these four post-copy reentry boundaries only. The original
landing remains live before copy completion; arbitrary asynchronous same-IST
entry there remains unqualified. Fault-free backing and independent machine-
check/debug/firmware treatment, full-domain fatal integration, continuous
lifetime and all-root/alias/future-writer protection remain blockers. Public
initialization and original distribution/UAPI/DTS/container/VM-host acceptance
remain unfinished. No reset, retry, restart, release or reclamation is introduced.

# Interrupted peer record publication before acknowledgment

`TK-DEC-315` implements `TOPAL-SYSTEMS-BOOT-DOMAIN-RECORD-REENTRY-001`
under `TOPAL-REQ-SYSTEMS-KERNEL-IMAGE-001` and
`TOPAL-COMP-SYSTEMS-KERNEL-IMAGE-001`. The
[design](design/record-reentry-qualification.md) distinguishes valid original
terminal entry, record reservation/publication and actual acknowledgment.
Standing systems-only authorization applies; core-language meaning is unchanged.

Three owned two-CPU QEMU cases pass with unchanged source-built workloads and
pinned applications. They retain the BSP's complete first purpose-5 record and
reason 4102 while an admitted peer is interrupted before its acknowledgment.

| Case | Seconds | Retained peer record state | Ack mask | Pending mask |
| --- | ---: | ---: | ---: | ---: |
| before-record | 210.57 | 0 | 1 | 2 |
| partial-record | 209.49 | 1 | 1 | 2 |
| before-ack | 210.06 | 2 | 1 | 2 |

The first case faults before the peer record's reservation CAS. The second
faults after reservation and vector/frame-pointer stores but before frame-word
copying. Its state-1 record remains incomplete, without invented context fields.
The third faults at the actual kind-2 / slot-1 boundary after complete release
publication but before the acknowledgment OR. Even this complete record does
not acknowledge the peer. No successful completion certificate is published.

## Independent entry, record and lifetime evidence

The [reader](tools/user-memory/boot_domain_record_reentry.py) binds the peer's
original `d.record` arguments and all thirteen local context words to actual AP
controls/TR, purpose 2, its ordinary source frame and saved stack bytes. Actual
probe return addresses bind the selected compiled helper/caller and record
boundary. A separate owned ordinary IST stack receives the nested exception;
the existing scalar/view and local-context checks reject its unsupported saved
SP/SS without another record or acknowledgment.

All 4096 NMI-stack bytes, including the original frame and live context array,
remain unchanged from diagnostic fault through six nested observation points.
The reader also reconstructs all owner identities/generations/pins, retained
ordinary banks and descriptor support. Actual global observation ordinals bind
record progress and permit coordinator exhaustion before or after rejection.
Earlier coordinator captures may contain only legitimate publication prefixes;
from the source fault onward the selected record state is retained exactly.

The coordinator executes its existing bounded-wait failure path, retaining flag
4, first reason, ack mask 1 and pending mask 2. This evidence does not distinguish
timer exhaustion from exhaustion of the finite-attempt bound. Separate post-
detach QMP observations verify both CPUs halted while the same VM runs. Hardware
halt does not supply the missing terminal acknowledgment or permit owner release.

The [observer](labs/qemu/x86_64/boot_domain_record_reentry_observer.py) uses at most
four concurrent hardware sites and injects no guest registers or memory. The
original peer-input loan is installed at the actual BSP acknowledgment boundary.
It stops only after both nested rejection and coordinator wait exhaustion.
Private roles, exact schemas/types and public refusal remain enforced.

## Validation and preservation

Fresh construction reproduces the preceding post-ack `kernel.elf` and `bzImage`
byte-for-byte. Current preceding readers replay all seven original VM captures
and their saved controls without relabeling input contracts or reexecuting VMs.
Every selected adapter/runtime remains within 4096 bytes, and each constructor
within 8192 bytes; per-case bounds and complete resource counters are in the
[receipt](tools/user-memory/results/stage-4-record-reentry.json).

Frozen qualification passes **46 selected compiler tests**, **406 USER-memory
tests** and **83 process-memory tests**, non-test compiler checking, formatting,
Rust size and whitespace over **999 unchanged inputs**.
All preceding selected compiler test names are retained. The final cohort runs
in **64.75 seconds**, launches zero VMs and replays all three actual
captures. It rejects **51 altered saved-observation controls**, **15 rehashed
generated-image controls**, **6 altered stack buffers with matching metadata
digests** and **6 modeled nonmonotonic publication traces**. Those controls are
offline evidence; this stage's successful matrix executes three VMs.

The [compiler tests](../src/topal-compiler/src/systems_boot_domain_record_reentry_tests.rs)
reject twelve compiled malformed components, including shared and argument-
derived selector stores. Actual predicate bodies exercise 144 ordinary host
argument pairs and six executed negative variants using a noreturn stub;
privileged guest instructions are not executed on the host. The
[guard/model tests](tools/user-memory/test_boot_domain_record_reentry.py)
separately reject profile substitution and premature record publication.

The approved 1455 MiB compiler budget remains inside `scripts/run_bounded.py`;
VMs and replay use bounded resources with zero cgroup swap. File-cache reclaim
at a cap is recorded separately from OOM kills. Host reserve, security,
filesystem and network boundaries remain enforced.

## Review and remaining acceptance

Risk is high. One agent reviewed original versus nested admission, CAS/store/
release/ack order, retained partial fields, immutable first reason and records,
current controls and whole ownership, exact diagnostic/predicate references,
separate stack bounds, saved frame/context bytes, observation ordinals and
independent failed completion/hardware halt. Human merge remains required in
the existing Step 4 PR.

These three selected boundaries do not qualify arbitrary repeated nesting,
other asynchronous or firmware transitions, continuous lifetime, all-root/
alias/future-writer protection or public initialization. Full Linux UAPI, DTS,
distribution/CLI, Docker/Podman and VM-host replacement remain unfinished.
No retry, reset, source continuation, owner release or reclamation is introduced.

Reproduce with the [runner](tools/user-memory/run_boot_domain_record_reentry.py)
commands `construct NEW_BUILD`, `preflight CONSTRUCTION_JSON CASE NEW_PREFLIGHT`
and `run PREFLIGHT_JSON record-reentry-CASE-native-N`, through the resource
wrapper and with fresh directories under `linux-kernel/.cache/x86_64`.
Cases are `before-record`, `partial-record` and `before-ack`. Host compilation
uses debug level 0, no incremental compilation and 256 code-generation units;
kernel LLVM settings remain unchanged.

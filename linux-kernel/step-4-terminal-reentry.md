# Exception reentry after terminal acknowledgment

`TK-DEC-314` implements `TOPAL-SYSTEMS-BOOT-DOMAIN-TERMINAL-REENTRY-001`
under `TOPAL-REQ-SYSTEMS-KERNEL-IMAGE-001` and
`TOPAL-COMP-SYSTEMS-KERNEL-IMAGE-001`. The
[design](design/terminal-reentry-qualification.md) qualifies one selected nested
exception after the peer's actual complete record and acknowledgment. Standing
systems-only authorization applies; core-language meaning is unchanged.

One owned two-CPU QEMU run passes in **212.84 seconds**. The
first-party diagnostic executes exactly one UD2 at the peer's actual kind-3 /
slot-1 observation boundary. The ordinary nested exception uses a separate
owned ordinary IST stack while the first handler occupies the retained NMI
stack. Hardware/normalized frames bind its source PC, saved SP and null SS.
The actual captured controls and TR select rejection before phase lookup;
the existing local handler also rejects the unsupported nested context.

Both complete first records, original first reason 4102, ack mask 3, complete
owners/generations/pins, ordinary banks and descriptor support remain retained.
All **4096 NMI-stack bytes** remain unchanged from the diagnostic fault through
the six actual nested observation points. No new AP ordinary record or ack event
appears. Coordinator completion is observed independently, allowing completion
before or after nested rejection. Separate post-detach QMP evidence verifies
both original CPUs halted while QEMU remains running.

## Binding and validation

The [reader](tools/user-memory/boot_domain_terminal_reentry.py) binds the actual
source fault, hardware frame, raw anchor/normalized arguments, stack-local view
input, rejected selector and local rejection. Complete current controls,
GDT/IDT/TR, all owners and retained state are reconstructed independently. The
[observer](labs/qemu/x86_64/boot_domain_terminal_reentry_observer.py) uses at most
four concurrent hardware sites, disables unused retirement checkpoints only
after the actual nonreturning source fault and injects no guest registers or
memory. Original acknowledgment certifies only the original admitted context.

The selected complete adapter/runtime bound is **3575 / 4096 bytes**;
constructor and both distinct stack resources retain their previous budgets.
Closed view/selector/admission checks remain required. Static inspection admits
the exact reference-free diagnostic only in its explicit test-only profile and
checks its sole caller. Host predicate tests exercise all 24 kind/member pairs
and two executed negative variants using an ordinary noreturn stub; they do not
execute the privileged guest route. Two compiled malformed component controls
are rejected. The [compiler tests](../src/topal-compiler/src/systems_boot_domain_terminal_reentry_tests.rs)
and [candidate guards](tools/user-memory/test_boot_domain_terminal_reentry.py)
retain exact profile identity and public refusal.

Fresh construction reproduces the preceding returned-case `kernel.elf` and
`bzImage` byte-for-byte. All four preceding native candidates and the older raw
anchor and normalized-view captures reproduce their original summaries and
saved controls without relabeling contracts or launching new VMs.

Frozen qualification passes **44 selected compiler tests**, **400 USER-memory
tests**, **83 process-memory tests**, non-test compiler checking, formatting,
Rust size and whitespace over **992 unchanged inputs**
in **38.31 seconds**. Every preceding selected test name is retained;
the default test suite is unchanged. The cohort replays this actual capture and
rejects **18 altered saved-observation
controls** and **3 rehashed generated-image
byte-buffer controls**, separately from native execution. The cohort launches
zero VMs; the stage launches one successful native VM.

A separate captured-stack audit binds the hardware frame, four normalized frame
captures and the original retained NMI frame to their actual saved bytes. It
also rejects two altered stack-buffer controls with matching metadata digests;
these offline controls do not mutate or reexecute the guest.

The [receipt](tools/user-memory/results/stage-4-terminal-reentry.json) binds
source, artifact, observer, command, captured-file and resource identities.
Compilation exceeded a temporary 1043 MiB cap. Debug/incremental/code-generation,
allocator and test-grouping diagnostics were retained; unsuccessful grouping
changes were removed. The human explicitly approved the original requested
1455 MiB compiler budget through the safety wrapper. It retains host reserve,
zero cgroup swap and all host/filesystem/network protections. These resource
failures provide no explanation of an AI safeguard interruption.

## Review and remaining acceptance

Risk is high. One agent reviewed first-record immutability, original versus
nested acknowledgment, complete ownership and descriptor bindings, separate
stack geometry and whole NMI-stack preservation, exact diagnostic/caller closure,
real nested rejection, observer ordering and unchanged public gates. Human merge
remains required in the existing Step 4 PR.

This selected post-ack rejection does not qualify reentry before first-record
completion, arbitrary other transition windows, firmware, continuous lifetime,
all-root/alias/future-writer protection or public initialization. Full Linux
UAPI, DTS, distribution/CLI, Docker/Podman and VM-host replacement remain
unfinished. No retry, reset, owner release, reclamation or source continuation
is introduced.

Reproduce with the [runner](tools/user-memory/run_boot_domain_terminal_reentry.py)
commands `construct NEW_BUILD`, `preflight CONSTRUCTION_JSON reentry NEW_PREFLIGHT`
and `run PREFLIGHT_JSON terminal-reentry-native-N`, through
`scripts/run_bounded.py`, using fresh directories under
`linux-kernel/.cache/x86_64`. Host construction uses debug level 0, no incremental
compilation and 256 code-generation units; kernel LLVM settings are unchanged.

# Normalized returned-view component before phase lookup

`TK-DEC-309` implements the component portion of
`TOPAL-SYSTEMS-BOOT-DOMAIN-RETURNED-VIEW-001` under
`TOPAL-REQ-SYSTEMS-KERNEL-IMAGE-001` and
`TOPAL-COMP-SYSTEMS-KERNEL-IMAGE-001`. The
[design](design/normalized-returned-view.md) separates normalized exception entry
from ordinary-call writer admission. Core-language meaning is unchanged.

The generated private component captures actual controls locally and checks
vector 6, the exact BSP ordinary-IST frame, current CR0/root/CR4/EFER,
GDT/IDT/limits/TR and current CS/SS 16/0 before external metadata. Under its
independently retained closed-entry/IST interpretation, it fences and checks
all seven normalized frame words, including the exact compiler fault label,
saved CS/SS 16/24, flags and the completely retired adapter SP. It never reads
through that one-past-end SP. Unsupported scalar/frame cases return false
before allocator, domain-journal or returned-record reads. Numeric comparisons
do not establish the retained interpretation or ownership by themselves.

After those guards, it binds actual BSP membership and retained session/epoch,
checks the allocator issuer and all five full owners, including every original
identity/generation/registry/cell/extent/pin check and pairwise exclusion, then
binds the owned bootstrap root to captured CR3 and the interrupted anchor.
Fenced translation validation reuses all 2560 hierarchy-word checks, including
unused entries, the fifth page and both device leaves with unchanged exact
accessed/dirty masks. The owner-binding generator is shared with ordinary
writers without changing their emitted text. Malformed owner descriptions are
rejected before token-offset or extent arithmetic; six invalid descriptions,
including maximum-sized slot/count values, are covered separately.

## Compiled component evidence

The complete conservative runtime bound is **2967 / 4096 bytes**. A future
adapter must add its frames against the same allowance; this result does not
qualify that adapter. The old normal, syscall and returned-writer inspectors
reject the additional functions/import. Inspection walks the actual compiled
view call graph and separately checks static references in every reachable
function. Two source-built component counterexamples are rejected: a call of
the phase reader and a direct phase-record load. These are component controls,
not guest execution or application-binary modifications. LLVM local calls use
unnamed section symbols; the reference inspector resolves only already-checked
direct whole-function calls and rejects unsupported section references.

The view path reads no returned record and changes no phase, reason, poison,
terminal record or acknowledgment. Existing writer code remains in the complete
runtime component, with its original separate call paths; the nonauthority
claim concerns the new view's reachable path, not every runtime function.

An ordinary source-built host executable runs the exact local control/frame
snapshot predicates and their array reader, without privileged capture, owner
lookup, guest code or phase access. Its **32 verdicts** cover valid snapshots,
each captured control and frame word, all three forbidden TF/IF/DF bits,
foreign vector/anchor/frame geometry and allowed arithmetic-flag variation.
This is compiled local snapshot execution, not actual exception, owner or
translation qualification.

## Frozen qualification

The [runner](tools/user-memory/run_returned_view_component.py) passes
**34 selected compiler tests**, **388 USER-memory tests**, **83 process-memory
tests**, non-test compiler checking, formatting, Rust size and whitespace.
One additional ignored preservation-construction test is explicitly run: both
the preceding entry-anchor kernel/boot image and its predecessor writer image
are freshly reconstructed and match their published bytes. All
**957 inputs** stay frozen for
**393.79 seconds**. The selected image retains kernel SHA-256
`a06bf7939ccb9fd73c83eaeb66490f3f47dd3126858f7cfa1bc503d99bcf8396`
and boot-image SHA-256
`b75e512188fe79f4d1086b5d62b59d91066b4f6d3f7a88659d1aad865f63df95`.

The first combined driver attempt remains failed: its path parser expected an
output line to start at column zero, whereas Rust's test harness prefixed the
line. The driver now recognizes the exact marker within that line. An interim
full run passes before the final owner-description guard; the final cohort
repeats qualification and reconstruction after that guard and its tests.
Neither historical result is relabeled. These are ordinary validation outcomes,
not evidence explaining any earlier AI safeguard event.

The cohort launches **zero VMs** and does not requalify the preceding raw-anchor
VM observations as execution of this component. All intensive work uses the
bounded wrapper, zero swap and existing host protections; memory peak/cap is
1376296960/1843900416 bytes,
with zero memory-limit/OOM events. This is selected validation, not full
workspace, distribution or Linux replacement acceptance. The
[receipt](tools/user-memory/results/stage-4-returned-view-component.json) binds
source identities, commands, generated source/object/disassembly, snapshot
executable, both source-built forbidden-record controls and preserved images.

## Review and remaining gate

Risk is high: allowing phase state to establish its own readable view could
admit a foreign or incompletely retired context. One agent reviewed authority
and portable obligations, scalar/frame guard ordering, retained interpretation,
whole-owner and complete-mapping preservation, phase-effect exclusion, static
references and complete stack accounting. Standing systems-only authorization
applies; human merge remains required in the same Step 4 PR.

No image selection or normalized adapter calls this component yet. Its closed
source/producer/entry interpretation is a required precondition, not a fact
established by these component tests. Next bind the actual linked vector,
adapter, constructor, fault site and retained resources and qualify the complete
view in the VM. Then implement independently bound producer/controller and
one-shot phase consumption and all four original returned-phase native cases.
Existing purposes, expiration before subsequent effects and public refusal
remain unchanged. General asynchronous/reentry/firmware/lifetime/alias/future-
writer paths and full Linux UAPI/DTS/distribution/CLI/Docker/Podman/VM-host
replacement remain unfinished.

Reproduce this cohort through `scripts/run_bounded.py -- python3 -B
linux-kernel/tools/user-memory/run_returned_view_component.py
linux-kernel/.cache/x86_64/NEW_DIRECTORY`. Each run requires a new cache directory
and performs no VM launch.

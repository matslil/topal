# Native returned-record rejection

`TK-DEC-305` qualifies two private source-built rejection paths under
`TOPAL-SYSTEMS-BOOT-DOMAIN-RETURNED-ADOPTION-001`,
`TOPAL-REQ-SYSTEMS-KERNEL-IMAGE-001` and `TOPAL-COMP-SYSTEMS-KERNEL-IMAGE-001`.
The [fixture design](design/returned-phase-adoption.md#native-rejection-fixtures)
extends the [preceding adoption evidence](step-4-returned-record-adoption.md).

The explicit `boot-domain-returned-rejection` constructor and fixture schema
select either two consecutive initial adoption calls or another call from late
ordinary verification after actual root/control evolution. Both preserve the
entire adopter body and its local rejection route. A fresh Healthy kernel and
boot image match the preceding published adoption stage byte-for-byte. Existing
schema guards, public refusal and constructor/runtime stack limits are unchanged.
The closed constructor bound remains **6855 / 8192 bytes** for both variants.
Source construction passes in **529.40 seconds**, with zero VMs.

## Native results and independent replay

The [observer](labs/qemu/x86_64/boot_domain_returned_rejection_observer.py) uses
read-only hardware sites, enforces the four-site budget, and observes actual
source call/return boundaries, adoption markers and second-attempt word lookups.
The ordinary final-success observer is disabled for these deliberately incomplete
executions. Only the exact expected rejection can complete observation.

Repeated adoption passes in **3.78 seconds**. Its actual stages
are **0,1,2,0,1,3**: initial publication succeeds, the second attempt reads word
zero once, observes adoption 2 and rejects before another claim or write. There
is no constructor return, descriptor adoption or secondary startup. All
**11 header samples** are zero before
adoption or retain the exact published header afterward.

The later-context case passes in **197.64 seconds**. Its actual
stages are **0,1,2,0,3**, with **zero second-attempt record-word lookups**.
Two source calls return successfully; the third remains outstanding. Ordinary
execution performs three successful exec commits, eight checked console copies
and **33 exec/exit observations**, checking all five ordinary owner roles at
each event. The restored bootstrap root is independently bound to its complete
live five-page owner. The actual later controls retain WP, a changed CR3 and
EFER **0xd01**, including the enabled syscall bit. The bridge still lends the
owned BSP stack. The initializer rejects this unsupported control tuple before
reading the record; this does not isolate which individual failed comparison
would have been sufficient. All **47
header samples** preserve initialization and subsequent header immutability.

Both cases preserve the complete header/reserved suffix, retained support and
three inactive banks. Shared reason, notification requests/deliveries and
acknowledgment remain zero; both member bits remain pending. After debugger
detach, independent read-only QMP transcripts verify **both CPUs HLT=1 while
QEMU remains running**. Early secondary firmware halt supplies no arrival or
acknowledgment. Hardware halt is separate from terminal participation.

The [reader](tools/user-memory/boot_domain_returned_rejection.py) checks the new
schema/selection, actual linked source sites, original boot inventory/table/
memory-attribute state, complete allocation, E820/reservation, journal/bridge
state, native contexts, static support, retained banks and actual lookup counts.
It replays the four initial phases and actual ordinary prefix without inventing
retirement completion. **26 altered saved-record controls**, **four coherently
rehashed root/exception-byte controls** and
**14 saved QMP controls**
are rejected. These are separate from the two passing native cases; no guest
state, application instructions or pinned third-party binaries are patched.

## Validation, failures and scope

The [runner](tools/user-memory/run_boot_domain_returned_rejection.py) requires a
fresh construction receipt, exact existing source/artifact bindings and a frozen
composed observer. Three new observation tools were added after construction;
no construction input changed. Each preflight launches zero VMs. The final
frozen cohort passes **24 selected compiler tests**, **387 USER-memory tests**,
**83 process-memory tests**, non-test compiler checking, formatting, Rust size
and whitespace over **929 unchanged inputs** in
**28.96 seconds**. This is selected validation, not a fresh full-suite
or full-kernel compatibility result. The aggregate launches no additional VM.

The first native capture of each case reached rejection and post-detach halt,
but its overall qualification failed in the new reader. The reader initially
used call-entry SP instead of SP minus the bridge's six saved registers, omitted
retained SCE from ordinary EFER, and confused prepared backing state with the
already-loaned state. It also needed to distinguish source-return snapshots
from marker snapshots that capture whole banks. Failed receipts and their exact
reader/observer/runner sources remain bound. Corrected offline replay passes;
fresh frozen native runs then pass with the unchanged kernel images. Total new
VMs in this stage is **four**, including both failed qualifications.

Construction peak/cap is **1033003008/1876275200 bytes**;
final repeated native **225472512/1790324736 bytes**;
final later native **302358528/1880387584 bytes**;
code validation **887603200/1931923456 bytes**.
These final checks retain the bounded wrapper, zero swap, and zero limit/OOM
events; no resource-limit override or host protection change is used. The early
standalone component check passed after reaching its memory cap without OOM;
its distinct resource record is retained. Reader failures and resource records
do not establish any explanation of an AI safeguard intervention.

Risk is high because incorrect view/freshness admission could permit privileged
access. One agent reviewed authority/phase, whole ownership, architecture/ABI,
constructor/writers and independent observation roles. Unchanged adopter IR,
complete object closure/stack, byte-identical Healthy images, actual native
markers/lookups, independent boot/owner replay and altered saved controls provide
complementary evidence. Systems-only changes use standing chat authorization;
core language and public source behavior are unchanged. Human merge remains
required for the existing Step 4 PR.

The [receipt](tools/user-memory/results/stage-4-returned-record-rejection.json)
binds construction, preflights, native sessions, failed attempts, frozen checks,
exact commands, reporting deltas and evidence files. Reproduce construction via
the ignored compiler test
`systems_boot_image::domain_failure::returned_rejection::tests::returned_rejection_images_preserve_preceding_healthy_kernel`
through the bounded wrapper. Run the permanent runner with `--preflight
CONSTRUCTION_RECEIPT --case Repeated` or `--case LaterView`, then `--run
PREFLIGHT_RECEIPT`, each with a new cache output directory and the recorded source
inputs. Historical unchanged-input guards remain strict.

These selected native rejection blockers are closed. Invocation/phase contents
and writers, caller activation after actual success/result admission/argument
retirement, expiration before effects, independently safe later-root lookup and
all four returned-phase native cases remain due. General invalid E820/table/
context combinations and fatal/reentry/firmware/asynchronous paths remain open.
Full Linux UAPI/DTS/distribution/CLI/Docker/Podman/VM-host replacement is unfinished.

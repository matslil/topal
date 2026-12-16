# Inactive returned-record adoption

`TK-DEC-304` implements the initial adoption/header prerequisite of
`TOPAL-SYSTEMS-BOOT-DOMAIN-RETURNED-PHASE-001` through
`TOPAL-SYSTEMS-BOOT-DOMAIN-RETURNED-ADOPTION-001`,
`TOPAL-REQ-SYSTEMS-KERNEL-IMAGE-001` and `TOPAL-COMP-SYSTEMS-KERNEL-IMAGE-001`.
The [design](design/returned-phase-adoption.md) defines the private boundary and
header; the [preceding storage stage](step-4-returned-provider-inactive-storage.md)
remains separate evidence.

The explicit constructor adopts the existing separate 256-byte image allocation
after complete initial participant-input/domain preparation, before descriptor
adoption or AP startup. It checks initial bootstrap controls, complete record/
boot-observation/domain-journal identity views, boot-parameter view, bounded E820
RAM coverage and conflicting claims, actual mutable image span and reservation,
owned stack and prepared domain. These precede the first record lookup.
Bootstrap table provenance and memory-attribute lifetime come from the retained
entry and unchanged closed constructor prefix; the new helper is not a generic
validator for later roots or arbitrary contexts.

The sole constructor verifies all 32 initial words are zero, claims adoption
once, writes/readbacks the 20-word header and reserved suffix, then release-
publishes adoption 2. Failed view/freshness checks use local observation/park,
without the domain abort route, shared reason, acknowledgment, reset or retry.
The header binds the actual image/boot/domain instance and complete allocation;
its copied fields do not create numeric capabilities. Words 20 through 31 remain
zero. No invocation/phase contents, caller open/expiration, later-root lookup or
returned terminal purpose is activated.

## Construction and actual native evidence

The new private constructor has its own role and inspection selection. The old
constructor inspector rejects it; old fixture schema guards remain unchanged.
Actual object closure contains 68 functions, with the original constructor driver
as the sole incoming caller of `p.r.adopt`. The conservative complete constructor
stack is **6855 / 8192 bytes**. Existing runtime and
constructor allowances are unchanged, and no historical validator is removed.

Fresh selected and preceding inactive-storage image constructions pass in
**360.80 seconds**. The preceding kernel and boot image
match the published inactive-storage stage byte-for-byte. Other profiles retain
their historical qualification and are not rebuilt by this stage.

One new pinned, owned two-CPU QEMU run passes in **200.23 seconds**.
The [read-only observer](labs/qemu/x86_64/boot_domain_returned_adoption_observer.py)
borrows the dormant healthy-abort observation site while retaining ordinary
checkpoints and the actual source-return observation; its four hardware-site
budget is checked throughout. It observes the record before view checking, before
first lookup after view/RAM checks, and after publication. The first two captures
are all zero; the third contains the exact header and zero reserved suffix.

The [independent reader](tools/user-memory/boot_domain_returned_adoption.py)
binds the original/marked allocation, final image/zero bytes, actual constructor,
source calls, boot inventory/table/memory-attribute observations, complete static
support, actual BSP/stack/controls, prepared epoch and E820/reservation. The VM
executes three successful exec commits, eight checked console copies and the
ordinary seven-phase retained-bank retirement with 33 exec/exit observations.
All five ordinary owners retain their existing complete checks. **50 header
observations** remain zero before adoption and unchanged after it. These observed
points do not prove continuous lifetime or all future writers.

The reader rejects **13 altered saved-record controls** for missing/reordered
stages, early/lost publication, reserved contents, foreign issuer/boot/epoch/
context/thread, lifetime, later header loss and invented phase state. These alter
saved observations only; no guest state or application binary is patched.
Unknown-view and repeated-adoption **native rejection cases remain unrun and are
acceptance blockers**, not passing results. Later-root and returned-phase native
positive/rejection cases remain separate obligations.

## Frozen validation and review

The [preflight/native runner](tools/user-memory/run_boot_domain_returned_adoption.py)
requires a completed fresh-construction receipt, matching existing source inputs,
actual artifact/constructor binding and an exact composed observer before VM
launch. The three new observation tools were added after construction; no
construction input changed. Preflight launches zero VMs. The subsequent frozen
code cohort passes **23 selected compiler tests**, **387 USER-memory tests** and
**83 process-memory tests**, non-test compiler checking, formatting, Rust file size
and whitespace over **924 unchanged inputs** in **27.71 seconds**.
It binds the separately completed native result and launches **zero additional
VMs**; total new VMs in this stage is **one**. This is selected code validation,
not a fresh full-workspace/full-compiler result.

Construction peak/cap is **1445982208/1926422528 bytes**;
native peak/cap is **371134464/1883697152 bytes**;
code-validation peak/cap is **695668736/1904373760 bytes**.
All use the bounded wrapper with swap disabled and zero OOM events/kills or
memory-max events; no limit override is used. An earlier complete-image attempt
failed because the new constructor role was paired with the old default runtime
filename. Its failed receipt/log and pre-repair source are retained; the corrected
linker selects the existing syscall runtime for both applicable constructors.

The [receipt](tools/user-memory/results/stage-4-returned-record-adoption.json)
binds source/commands, construction and preflight, native script/launch/captures,
the failed attempt and exact source snapshot, and reporting-only deltas.
Reproduce with the ignored compiler test
`systems_boot_image::domain_failure::returned_adoption::tests::returned_adoption_final_image_constructs_without_returned_phase_activation`
through the bounded wrapper. Capture its construction receipt as the recorded
driver does; then run the permanent runner with `--preflight CONSTRUCTION_RECEIPT
--output NEW_PREFLIGHT_DIRECTORY` and `--run PREFLIGHT_RECEIPT --output
NEW_returned-adoption-native-N_DIRECTORY`, each under the bounded wrapper. Exact
recorded inputs must remain available; historical receipts are not new source
authority and intentionally reject changed inputs.

Risk is high: mistaken view or stale record admission could permit an invalid
privileged lookup. One agent reviewed authority/phase, resource/ownership,
architecture/ABI, constructor/writers and independent observation roles. Actual
source/object/image reconstruction, old-inspector refusal, unchanged preceding
images, live markers/complete ordinary replay and saved-record controls provide
complementary evidence within the declared healthy initial-adoption scope.
Systems-only design changes use standing chat authorization. Core-language,
frontend/interpreter and public source behavior are unchanged; human PR review
remains required.

Next qualify native unknown-view/reused-record rejection, define invocation and
phase contents, implement caller activation only after successful provider return,
result admission and complete argument retirement, expire before every later
effect, and establish independently safe later-root lookup with full owners and
stack. All four returned-phase native cases remain due. General fatal/reentry/
firmware/asynchronous paths, continuous/all-root/alias/future-writer protection,
public initialization and full Linux UAPI/DTS/distribution/CLI/Docker/Podman/
VM-host replacement remain unfinished.

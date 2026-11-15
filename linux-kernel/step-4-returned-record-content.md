# Inactive returned-invocation content

`TK-DEC-306` implements `TOPAL-SYSTEMS-BOOT-DOMAIN-RETURNED-CONTENT-001`
under `TOPAL-REQ-SYSTEMS-KERNEL-IMAGE-001` and
`TOPAL-COMP-SYSTEMS-KERNEL-IMAGE-001`. The
[content design](design/returned-phase-content.md) defines the portable roles,
private x86 suffix layout, exact initialization writer and remaining activation
obligations. The [preceding native rejection stage](step-4-returned-record-rejection.md)
retains its separate scope.

The selected constructor runs immediately after adoption, before descriptors,
secondary startup or process entry. It repeats complete initial control/view/
RAM/mutable-role/reservation/owned-stack checks, checks the 416-byte controller
view within its actual 65536-byte allocation, and checks the complete retained
adapter-stack view/RAM coverage before any record lookup. It requires all 52
controller words zero and the exact adopted header plus twelve zero suffix words.
It claims word 20 once, writes/readbacks the content and release-publishes version
1. The original 20-word adoption header is unchanged. Failure retains the local
nonrecursive observation/park route without shared reason or acknowledgment.

The suffix binds the actual linked process-provider entry, controller, selected
104-byte stack-argument extent and actual retained adapter stack resource.
Invocation and phase remain **zero**. Caller return boundary, retired SP,
invocation root and native result remain zero. These references describe
already-owned resources; numeric geometry does not create an owner, current
context or invocation. No begin/return/admission/retirement/expiration/selection
writer or returned terminal purpose is activated.

The constructor has a separate role/schema and inspector. Earlier inspectors
reject its additional imports; earlier fixture guards stay strict. A small
header-value extraction preserves the predecessor's emitted header exactly.
Fresh selected and preceding Healthy builds pass in **353.28
seconds**; the Healthy kernel and boot image match the preceding published
stage byte-for-byte. Complete constructor stack is **6935
/ 8192 bytes**; the existing runtime allowance stays 4096 bytes.

## Native initialization and ordinary retention

One new owned two-CPU QEMU run passes in **204.79 seconds**.
The [read-only observer](labs/qemu/x86_64/boot_domain_returned_content_observer.py)
hands the fourth hardware observation site from adoption to content publication.
Three content markers distinguish before validation, before header lookup after
the complete view/controller-zero checks, and after release publication. They
capture actual controls, BSP/thread/borrowed stack, all record/controller words,
boot tables, retained support and complete inactive-bank owners/bytes. The
observer enforces at most four hardware sites and injects no state.

The [reader](tools/user-memory/boot_domain_returned_content.py) independently
binds the allocation/header, provider/controller image extents, retained stack
contract, actual constructor and initial boot/memory-attribute state. It decodes
the actual provider return/cleanup and caller success-test/104-byte unwind from
this kernel; **ten structural byte-buffer controls** reject altered producer
and caller instructions. These static controls execute no guest instruction.

Actual initialization publishes the exact inactive content. The same VM then
completes three successful exec commits, eight checked console copies and
**33 exec/exit observations**, checking all five ordinary owner roles and the
complete seven-phase retained-bank retirement. All
**53 record observations** follow zero
storage, adopted header and initialized inactive content in order. The final
record retains invocation/phase zero. These observed points do not prove
continuous lifetime, arbitrary later-root access or every future writer.

The reader rejects **31 altered saved-record controls**, covering adoption plus
content-stage loss/repetition, early publication, header/version loss, foreign
provider/controller/stack/caller/view, incorrect argument extent, premature
invocation/activation and invented result/root/SP. Saved-record controls are
distinct from actual native rejection. New content-initializer misuse cases
remain unrun; no positive or negative returned-phase case is claimed here.
Pinned application binaries remain unchanged.

## Frozen validation and review

The [runner](tools/user-memory/run_boot_domain_returned_content.py) binds fresh
construction, exact existing sources/artifacts, native producer decoding and
the composed observer before launch. Three new observation tools were added
after construction without changing any construction input. Preflight launches
zero VMs. The final cohort passes **25 selected compiler tests**, **387
USER-memory tests**, **83 process-memory tests**, non-test compiler checking,
formatting, Rust size and whitespace over **936
unchanged inputs** in **27.73 seconds**. It launches zero additional
VMs and binds the separately completed native receipt: **one new VM total**.
This is selected validation, not a fresh full-workspace or distribution result.

Construction peak/cap is **876851200/1849638912 bytes**;
native **379170816/1882890240 bytes**;
code validation **684302336/1847869440 bytes**.
The bounded wrapper, zero swap, zero memory-limit/OOM events and host protections
are retained; no resource-limit override is used. No failed image/native attempt
is hidden or relabeled as passing in this stage. Engineering outcomes establish
no explanation of an earlier AI safeguard intervention.

Risk is high because a wrong resource binding or premature publication could
admit stale privileged execution. One agent reviewed authority/phase,
whole-resource ownership, architecture/ABI, exact writer sites and independent
observations. Closed object/import/stack checks, old-inspector refusal, complete
fresh construction, predecessor byte identity, actual initialization/ordinary
execution and independent replay provide complementary evidence. Systems-only
changes use standing chat authorization; core-language and public source meaning
remain unchanged. Human merge remains required for the existing Step 4 PR.

The [receipt](tools/user-memory/results/stage-4-returned-record-content.json)
binds exact commands, source/artifact identities, build, preflight, native records,
static/saved controls, code validation and reporting-only deltas. Reproduce
construction using the ignored compiler test
`systems_boot_image::domain_failure::returned_content::tests::returned_content_constructs_and_preserves_preceding_healthy_images`
through the bounded wrapper. Then run the permanent runner with `--preflight
CONSTRUCTION_RECEIPT --output NEW_CACHE_DIRECTORY`, followed by `--run
PREFLIGHT_RECEIPT --output NEW_returned-content-native-N_DIRECTORY`, through
the same wrapper and with the exact recorded inputs. Historical source guards
remain strict and intentionally refuse newer source.

Next bind independently safe later-root access and complete invocation owners/
stack, implement exact caller/provider writers and expiration before effects,
and qualify all four returned-phase native cases. General invalid initialization,
fatal/reentry/firmware/asynchronous paths, continuous/all-root/alias/future-writer
protection and full Linux UAPI/DTS/distribution/CLI/Docker/Podman/VM-host replacement
remain unfinished. Public initialization remains refused.

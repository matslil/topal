# Topal Linux-compatible kernel project

This tree owns the [kernel source](kernel/), compatibility records,
design, research and test labs. The target is a Topal kernel with the
userspace-visible behavior of one pinned Linux release. The
[source review](source-review.md) distinguishes the kernel, supporting
tools, test programs and code supplied by the compiler.

The first implementation target is native 64-bit x86 userspace on an x86-64
kernel. Other architectures inform the abstraction of new Topal elements, but
they do not receive code generation, a boot target, or conformance commitments
in this phase.

The [Q35 completion plan](plan/x86_64/q35-completion.md) gives the
next three changes and the acceptance criteria for distribution boot,
Docker, Podman, VM hosting and interface coverage.

## Qualification artifacts

Git holds text files only. Keep binary artifacts and compressed logs
in ignored local storage or a separate artifact store, following
[TK-BINARY-001](design/license-and-provenance.md#tk-binary-001--firmware-and-binary-material).
Track the recipe, input identities, hashes and result summary.

Older reports describe the archives available at the time of each
experiment. The gzip files and three TK281 reconstruction recipes
containing Base64 gzip data have been removed from Git history.
The [archive guide](tools/archive-publication/README.md) explains
how to identify external copies by their recorded hashes.
The preserved manifests document those runs. A checkout alone cannot
replay checks that require the archived bytes. Verify any independently
retained inputs against their recorded hashes before use. If required
inputs are missing, report that gap and leave the check unverified.
Do not regenerate evidence from saved commands or run archived code.

<details>
<summary>Find the source revisions cited in earlier reports</summary>

The original records keep their historical identifiers. The following
commits have the corresponding source trees after archive removal.
Their full tree hashes changed. A matching source file alone cannot
establish that a recorded test ran on a new revision.

| Historical commit | Corresponding commit |
| --- | --- |
| `05268e8aae6a` | `00f682bcd32a` |
| `18bcaf1a1c39` | `939836accd2c` |
| `29d56bea5a46` | `cc086ee4115a` |
| `327c685fc785` | `894895ecf863` |
| `3dfc45b1c135` | `cca13b8418de` |
| `7041fe2c858d` | `37009dd65c3c` |
| `7449d65fa22d` | `62c74ee3468f` |
| `86c72c443be8` | `6a8de3663a5a` |
| `9a06d4af2760` | `fc904876a29f` |
| `9c84c21a305f` | `9b7c2821a8a3` |
| `9e3d0277c692` | `09c3a12adcb6` |
| `9e7875eb9731` | `e4fe0840242b` |
| `b1a2273d0fa9` | `1be6fb137586` |
| `dbd6d44bdfd9` | `be5dc82ec117` |
| `f67760072002` | `0a6601c88e5a` |
| `fa98138eeafe` | `05e6843a4534` |

</details>

## Implementation progress

The [Device Tree input stage](step-4-device-tree.md) checks five board
descriptions in the interpreter and hosted x86-64 builds.
The [offline reader](tools/device-tree/README.md) shows raw properties,
hierarchy, availability, translated register addresses and references to
clock, reset and power domain providers as JSON. It reports
[fixed clock descriptions](design/fixed-clock.md) and checks
[which consumers can request them](design/fixed-clock-selection.md).
It also distinguishes links on a [dependency cycle](design/firmware-dependency-graph.md)
from links that lead into it.
The [firmware file service](design/device-tree-files.md) looks up a
property by its full path below the system tree and reads its original
bytes. The [file checks](step-4-device-tree.md#reading-the-system-tree-as-files)
cover a disabled device as well as root properties.
The [directory checks](step-4-device-tree.md#listing-system-tree-directories)
compare each listed name with lookup. The [x86-64 encoder](design/x86_64-directory-records.md)
packs complete records selected by the [cursor policy](design/directory-cursor.md)
on fixed metadata. A [combined check](step-4-device-tree.md#binding-a-decoded-directory-to-records)
follows one decoded directory through two reads.
The [VFS index](step-4-device-tree.md#stable-identities-across-directories)
keeps inode numbers consistent across parent and child listings and
property lookups on one immutable tree. A [hosted application](step-4-device-tree.md#published-directory-modules)
uses five separate source modules to read that directory in two parts.
The [continuation check](step-4-device-tree.md#resuming-a-directory-by-cookie)
resumes at the next name using the cookie in the last complete record.
The [description model](step-4-device-tree.md#sharing-a-directory-position)
keeps that position shared across aliases until final close.
The [transfer checks](step-4-device-tree.md#encoding-pages-across-aliases)
compare complete records across reads through two aliases, including
a refused transfer and a retry. The [compiler checks](step-4-device-tree.md#checking-two-decisions-before-kernel-integration)
verify freestanding LLVM and allocation bounds for record fit and exact
completion. The [whole scan](step-4-device-tree.md#checking-a-complete-directory-scan)
also has a temporary allocation bound for every listing length up to 64.
The [hosted owner](step-4-device-tree.md#checking-the-returned-page)
checks each returned field and the saved record boundaries before encoding.
The [retained listing](step-4-device-tree.md#retaining-the-directory-listing)
keeps names, inodes, types and cookies with the shared position.
The [Topal boot namespace](step-4-source-namespace.md) now supplies those
rows from the same objects as pathname lookup and metadata. It distinguishes
the initial root from the later root with `/tmp`.
With a [synthetic Device Tree](step-4-source-namespace.md#reading-the-system-tree),
the same lookup also resolves `/sys/firmware/devicetree/base`, lists
its children and selects the original property bytes.
The [immutable file owner](step-4-source-namespace.md#reading-through-two-file-references)
uses those bytes for sequential and positional reads through two aliases.
Both references see [seeks from the start, current position or end](step-4-source-namespace.md#seeking-through-an-alias).
The [boot metadata checks](step-4-source-namespace.md#observing-an-immutable-file)
compare complete x86-64 stat records by name and by open reference.
The [working directory checks](step-4-source-namespace.md#selecting-a-working-directory)
also follow relative names, alias closure and complete name delivery.
The [working directory calls](step-4-source-namespace.md#changing-directory-through-a-process-descriptor)
connect `chdir`, `fchdir` and `getcwd` to the process table and
compare permission decisions, slot reuse and exact name delivery.
The [process table](step-4-source-descriptors.md) now connects descriptor
numbers to the file and directory owners in the hosted comparisons.
The [handoff cases](step-4-source-descriptors.md#inheriting-the-initial-descriptors)
check all four inherited slots and preserve the reopened file offset
through a rejected handoff, retry and duplication.
The [console checks](step-4-source-descriptors.md#console-device-identity)
follow stream aliases through replacement and correct the ttyS0 device
number in the compiler and Topal source.
The [seek comparisons](step-4-source-descriptors.md#seeking-through-a-descriptor)
exercise all five modes on inherited slots, including data and hole
searches on the dense immutable member.
The [read comparisons](step-4-source-descriptors.md#reading-through-a-descriptor)
exercise `read` and `pread64` on aliases and check delivery of the
selected bytes before publishing progress.
The [directory comparisons](step-4-source-descriptors.md#reading-a-directory)
distinguish byte reads from `getdents64`, check the four-level range
limit and follow exact records across two aliases.
The [pathname checks](step-4-source-open.md) follow a copied name through
lookup, policy and the first read, including a failed open and retry.
The [x86-64 flag decoder](step-4-source-open.md#x86-64-open-flags) supplies
the access request and separates close-on-exec from shared status.
The [open result checks](step-4-source-open.md#returning-an-open-result)
pair copy, lookup and access errors with the original descriptor table.
The [`openat` comparisons](step-4-source-open.md#choosing-an-openat-base)
resolve relative names from the working directory or a confirmed
directory reference without advancing its position.
The [`newfstatat` cases](step-4-source-namespace.md#observing-metadata-with-newfstatat)
compare name and descriptor records in a full table and check when
an empty name selects the current directory or a live file.
The [delivery checks](step-4-source-namespace.md#completing-a-stat-request)
compare `fstat` and `newfstatat` through both kinds of alias,
including failed preparation and incomplete receipts.
The [descriptor control cases](step-4-source-descriptors.md#descriptor-commands)
now observe that status through aliases and check flag changes and reuse.
The [close and duplication checks](step-4-source-descriptors.md#close-and-duplication)
follow a replacement through both file owners and the last close.
The [result cases](step-4-source-descriptors.md#return-values)
distinguish a confirmed return of zero from a withheld value.
The kernel does not yet call these functions.
The [hosted clock session](tools/drivers/README.md#exercise-a-compiled-board)
uses those descriptions to acquire and release clocks and to check
[registry shutdown](design/fixed-clock-shutdown.md) during cleanup.

The [double-fault component](step-4-double-fault-component.md) prepares an
unselected first-party diagnostic and a separate AP interrupt table. Exact object
checks, 512 table layouts, altered-byte rejection and linker refusal pass, along
with 548 selected tests and unchanged replay of 14 prior VM captures. No new
image or VM is constructed; hardware double-fault delivery and complete owned
table/current-context/terminal integration remain unqualified.

The [retained-frame native stage](step-4-retained-native.md) executes four
same-IST reentries before record reservation, during partial publication, before
acknowledgment and after coordinator completion. Every case preserves all 3968
retained-stack bytes and the original context/reason/owners. The first three keep
ack 0/pending 3 without inventing coordinator activity; the last retains both
records and ack 3. Separate hardware halt, 547 tests, three preserved image pairs
and ten unchanged prior-capture readbacks pass. Early asynchronous entry, public
initialization and the full Linux replacement goal remain unfinished.

The [retained-entry component](step-4-retained-entry-component.md) separates
hardware landing from a copied exception frame before compiled work. Its exact
256-vector object and 5120 ordinary host copy/rejection cases pass; the new image
role remains refused. All 48 selected compiler tests, 489 memory/observer tests
and the separate preservation test pass. Three preceding kernel/boot-image pairs
retain their bytes and ten saved VM captures replay unchanged. Native same-IST
entry, stack transfer and the early asynchronous copy window remain unqualified.

The [record-publication reentry stage](step-4-record-reentry.md) executes
three peer failures before record reservation, during a partial record and after
complete publication but before acknowledgment. Actual original NMI admission
and later nested rejection are independently bound. The exact record state,
first reason, owners and whole NMI stack remain retained; ack 1 and pending 2
persist through bounded-wait failure and separately verified hardware halt.
All 46 selected compiler tests and 489 memory/observer tests pass. Seven prior
VM captures replay unchanged and preceding post-ack image bytes are preserved.
Broader reentry, public initialization and full Linux replacement remain open.

The [post-ack reentry stage](step-4-terminal-reentry.md) executes a real
nested exception on the peer after its first record and acknowledgment. The
existing checks reject the unsupported context on a separate owned ordinary
stack, preserving both first records, ack mask 3 and all 4096 NMI-stack bytes.
Coordinator completion and both CPUs' later halt are independently observed.
All 44 selected compiler tests and 483 memory/observer tests pass; six preceding
VM captures replay unchanged and the preceding returned image is reproduced
byte-for-byte. Broader reentry and full Linux replacement remain unfinished.

The [four-case returned native stage](step-4-returned-native.md) executes
healthy cleanup, fully retired returned admission, earlier provider-cleanup
rejection and expired failed-effect rejection in four owned two-CPU VMs. It
binds the actual local purpose input and record-before-ack/peer completion,
retains pending membership in both rejected cases and separately verifies halt.
All 42 selected compiler tests and 480 memory/observer tests pass. Preceding
phase-selection image bytes are preserved; public initialization and the full
Linux replacement goal remain unfinished.

The [returned terminal component](step-4-returned-terminal-component.md)
connects winning selection to a separately revalidated local purpose, orders the
complete terminal record before ack and parks failed local admission without
fallback. All 41 selected compiler tests and 477 memory/observer tests pass;
19 assumed-predicate host cases remain distinct from native admission. Its
3559 / 4096-byte adapter/runtime preserves 51 preceding functions and their
references, call graphs and stack frames. New link roles remain refused. No VM
is launched in that component-only stage; the later native stage above
supplies the original four-case evidence.

The [one-shot phase-selection stage](step-4-phase-selection.md) validates the
complete current view and quiescent producer before lookup, binds the initial
invocation and retirement, then atomically selects phase 4 to 6 once. One VM
observes results 1 then 0 for two real attempts, with independent views and no
reopening. All 38 selected compiler tests and 477 memory/observer tests pass;
preceding view images retain their bytes. Selection changes no shared failure
or terminal acknowledgment. The component above adds the local protocol; all
four original native cases remain required before returned-purpose activation.

The [native normalized-view stage](step-4-normalized-view-native.md) binds a
distinct adapter to the actual local scalar/frame/owner/table checks and captures
its successful returned result in one owned two-CPU VM. All ten entry points,
five complete owners and 2560 hierarchy words are independently reconstructed.
The complete adapter/runtime bound is 3063 / 4096 bytes. All 35 selected compiler
tests and 474 memory/observer tests pass; preceding entry images retain their
bytes. Phase remains candidate 4, both members stay pending and the existing
handler rejects the still-unqualified returned purpose. The subsequent stage
above adds initial one-shot selection; the original four-case returned-purpose
gate remains unfinished.

The [normalized returned-view component](step-4-returned-view-component.md)
checks the exception-entry controls/frame separately from ordinary-call writers,
then retains complete five-owner and 2560-word bootstrap checks before any phase
lookup. Its compiled view closure excludes phase/terminal effects; direct record
references are checked separately. The component fits 2967 / 4096 stack bytes.
All 34 selected compiler tests, one fresh preservation-construction test and 471
memory-model tests pass. Thirty-two source-built local snapshot verdicts are
distinct from real exception execution. That component-only stage selects no
image; the subsequent native stage above supplies selected entry evidence.
The later stages above add selected consumption evidence; the original
returned gate remains unfinished.

The [interrupted-root entry stage](step-4-entry-anchor.md) preserves the
raw source register before compiled entry and passes it explicitly. A selected
BSP gate enables actual post-retirement vector-6/frame/argument observation and
existing-handler rejection, with pending membership and separate hardware halt.
All 31 selected compiler tests and 471 memory/observer tests pass; the preceding
writer images retain their bytes. The raw argument grants no ownership or new
terminal purpose. Complete normalized admission and the original returned-phase
native gate remain unfinished.

The [experimental returned-writer stage](step-4-returned-writers.md) binds
actual provider return, caller result admission, argument retirement and
expiration before subsequent effects. Healthy and failed-restoration native
selections pass, including local expired-candidate rejection and separate
post-detach halt evidence. All 28 selected compiler tests and 471 memory/observer tests pass;
the preceding content images retain their bytes. Candidate state grants no
returned terminal admission. The original four-case gate, normalized-entry
adaptation and full Linux replacement remain unfinished.

The [inactive invocation-content stage](step-4-returned-record-content.md)
defines the private provider/controller/caller-retirement/stack ABI and initializes
its suffix once after complete initial-view/freshness checks. One native VM
passes initialization and full ordinary retirement with 53 record captures,
31 saved controls and ten static producer controls. All 25 selected compiler
tests and 470 models pass; the preceding Healthy images retain their bytes.
Invocation/phase stay zero. Exact writers, safe later-root lookup and returned
admission remain unfinished; public initialization stays refused.

The [native returned-record rejection stage](step-4-returned-record-rejection.md)
qualifies repeated adoption and unsupported later-context adoption without
changing initializer checks. Actual second attempts perform one and zero word
lookups respectively, preserve the header and keep both member bits pending.
Separate post-detach observation verifies both CPUs halted while QEMU runs.
Final native cases, 24 selected compiler tests and 470 models pass; saved-record,
rehashed-byte and QMP controls remain separate evidence. Invocation/phase writers,
safe later-root lookup and returned-purpose activation remain unfinished.

The [returned-record adoption stage](step-4-returned-record-adoption.md)
adds a separately selected constructor that verifies the initial view before
lookup and publishes an inactive header once. One native VM and full ordinary
retirement pass, with 50 header observations, 13 saved controls, 23 selected
compiler tests and 470 models. Earlier inactive images retain their bytes.
That stage left native rejection pending; the selected cases are qualified above.
Invocation/phase writers and returned-purpose activation remain pending; public initialization and full kernel replacement are unfinished.

The [inactive returned-storage stage](step-4-returned-provider-inactive-storage.md)
adds a separately selected 256-byte image object, complete construction binding
and independent object/image/initial-byte readback. Preceding Healthy images
retain their bytes. Selected compiler checks, 470 models and 20 reader controls
pass. It implements no phase writer or runtime admission; public initialization
and full kernel replacement remain unfinished.

The [returned-phase model stage](step-4-returned-provider-phase-model.md)
defines caller admission and expiration before later provider effects. All 15 new
ordering tests, 470 combined model/reader tests and ten static instruction controls
pass. It binds historical native return evidence while preserving compiler and
image identities. The phase resource and native purpose remain unimplemented;
public initialization and full kernel replacement remain unfinished.

The [provider-failure stage](step-4-boot-domain-provider-fatal.md) qualifies
selected bootstrap/syscall fatal routes, early unready-participant failure and
actual context rejection, alongside healthy continuation. Its frozen cohort
passes 78 leaf commands over 1,088 unchanged inputs, including
21 explicitly selected VM protocols; the full compiler suite also runs legacy
VM fixtures. Privileged syscall admission retains complete source ownership and
the existing stack bounds. Public initialization and full kernel replacement
remain unfinished.

The [checked source-operation stage](step-4-boot-participant-source-lowering.md)
connects explicit initialization and immediate affine lifetime consumption to
actual native entry and retained validation. The frozen cohort passes 57 leaf
commands over 1,380 unchanged inputs, including sixteen explicitly selected VM
protocols; the full compiler suite also runs legacy VM integration fixtures.
Four new source cases distinguish successful continuation, kernel and USER
faults, and an unqualified participant root. Public initialization and full
Linux-compatible kernel replacement remain unfinished.

The [native current-context stage](step-4-boot-domain-context.md) checks actual
controls, owned exception routes and source process owners before terminal ack.
A real unqualified-root fault remains pending through a delivered peer NMI and
hardware HLT. The frozen cohort passes 46 checks over 1,075 unchanged inputs,
including twelve VM protocols and 98 altered-record controls. Final formatting
checks and four matching image reconstructions also pass. Public initialization,
general provider-fatal integration and complete kernel replacement remain open.

The [retained-domain failure stage](step-4-boot-domain-failure.md) preserves
owned exception routes and the first failure reason across ordinary execution.
Actual kernel and USER-context fault cases distinguish notification delivery,
terminal entry and hardware halt after debugger detach. All 44 leaf checks pass
over 1,068 unchanged inputs, including eleven VM protocols and 57 new altered-record
controls. Public initialization, complete fatal/asynchronous lifetime coverage,
effective image protection and full kernel replacement remain open.

The [private participant-continuation stage](step-4-boot-participant-continuation.md)
preserves the boot processor's caller context after actual secondary-CPU entry,
then completes ordinary application execution and inactive-owner retirement.
All 36 leaf checks pass over 1,042 unchanged inputs, including eight VM protocols
and 67 new offline controls. Forty retained-domain snapshots bind code, metadata,
roots and actual target state. Public initialization, asynchronous/fatal lifetime
qualification, effective image protection and full kernel replacement remain open.

The [terminal participant-entry stage](step-4-boot-participant-entry.md) observes
actual secondary-CPU execution, ordered acknowledgment and retained timeout/late
failure in three source-built VM fixtures. All 29 leaf commands pass over 1,030
stable inputs, including five VM protocols and 90 new offline controls. Older
images retain their bytes. Ordinary source integration, asynchronous qualification
and all-root protection remain unfinished; public initialization stays refused.

The [participant-backing stage](step-4-boot-participant-backing.md) binds
noncontiguous root owners and prepares independent static entry support.
All 22 leaf commands pass over 1,017 stable inputs, including two VM runs,
41 complete support snapshots and unchanged predecessor image bytes. Actual
CPU entry, exception initialization and all-root protection remain unfinished.

The [startup-storage stage](step-4-boot-startup-storage.md) qualifies a complete
boot-owned low page before writes and retains it through ordinary execution.
Independent native readback checks 44 snapshots across three successful exec
replacements and final root restoration. CPU startup, arrival and all-root
protection remain separate unfinished obligations.

The [boot-participant source stage](step-4-boot-participant-source.md) checks an
explicit typed entry request and affine domain retention. All fourteen commands
pass, and the legacy kernel rebuild retains its bytes. Native startup remains
refused until the actual entry and lifetime protocol are qualified.

The [boot-participant arrival stage](step-4-boot-participant-arrival.md) specifies
and models the target-local entry and acknowledgment needed to account for all
CPUs. All 401 memory-model checks pass, including 22 new arrival tests. It grants
no protected activation; source lowering and native CPU startup remain open.

The [scoped table-retention stage](step-4-retained-image-tables.md) keeps exact
pinned inactive owners through ordinary execution and root restoration, then
revalidates and releases them completely. All seventeen leaf commands pass over
998 stable inputs, including three VM protocols, 379 memory models and 33 actual
exec/exit-entry snapshots. Activation, full root/CPU protection and complete
kernel replacement remain unfinished.

The [inactive boot-coverage stage](step-4-inactive-boot-coverage.md) checks every
page of eleven retained boot/input/device roles in both constructed banks.
All fifteen commands pass over 989 stable inputs; independent replay checks
3,302 page views and rejects 22 new offline controls. Active protection,
all-root/CPU lifetime and full kernel replacement remain unfinished.

The [processor-inventory stage](step-4-boot-processor-topology.md) adds bounded
native ACPI discovery and decoding from validated retained bytes. All fifteen
commands pass over 985 stable inputs; both VM protocols and 371 memory models
pass. Independent replay checks the two-processor inventory, four identity reads
and 24 offline controls. Startup, parking, all-CPU lifetime and full kernel
replacement remain unfinished.

The [boot-binding stage](step-4-kernel-image-boot-binding.md) checks the actual
adapter, entry topology/descriptors, boot resource and capability-gated hardware
state during inactive table preparation and discard. All fifteen commands pass
over 979 stable inputs, including 64 independently observed MSR reads and 23
offline boot controls. Effective protection, all-root/CPU lifetime and full
kernel-replacement acceptance remain open.

The [inactive table-construction stage](step-4-inactive-image-table-construction.md)
now builds and verifies both image-sized table banks plus a separately owned
zero low USER leaf. All fifteen commands pass over 974 stable inputs, including
both native preparation protocols, independent table-byte replay and unchanged
predecessor kernel identities. The new tables remain inactive; effective
protection and complete production/kernel-replacement acceptance remain open.

The [inactive image-backing stage](step-4-image-backing-preparation.md) now
allocates, initializes, zeroes, erases and releases two actual image-sized
whole banks through the Topal allocator. All thirteen validation commands pass
over 964 stable inputs, including four native preparation snapshots, ordinary
shell/exec completion and independent replay. It does not activate these banks
or qualify effective image protection or production publication.

The [whole-root backing stage](step-4-root-backing-owners.md) connects distinct
bootstrap/process compiler-owner descriptors to fresh image requirements.
Larger native allocations and effective protection remain required.

The [provider-selected backing stage](step-4-provider-hierarchy-backing.md)
preserves static-hierarchy purpose through checking and lowering, while the
current x86 provider retains its exact five-page ownership lifecycle. Actual
image-derived backing and protected-context qualification remain required.

The [inactive table-data component](step-4-inactive-image-tables.md)
checks bank geometry and native buffer preparation with a source-built ordinary
VM program. Its output remains application data; full source/backing integration
and active image protection remain unfinished.

The preceding [private image reconstruction stage](step-4-closed-private-image.md)
closes static/local compilation and complete allocated-image checks for the
experimental process-MM producer. The fresh ordinary child-exec case and all
51 unchanged pinned BusyBox workloads pass independent readback. Complete native
image protection and the original distribution/container/VM-host acceptance
remain unfinished.

The experimental [owned user-memory work](step-4-owned-user-extents.md) now
qualifies selected [clock/random stack retirement](tools/user-memory/results/stage-3-stack-retirement/README.md).
Fresh VM regressions and exact emitted-byte comparison cover the new cleanup.
The subsequent [ordinary metadata cohort](tools/user-memory/results/stage-3-source-metadata/README.md)
joins named-file, mode, link/rename and truncation effects to all thirteen
selected cleanup blocks in the same kernel.
The subsequent [owner-boundary cohort](tools/user-memory/results/stage-3-owner-boundaries/README.md)
retains actual token/registry/cell and translation evidence for 52 successful
stat/write helper calls, including physical separation of selected allocations.
The [subsequent interval observation](tools/user-memory/results/stage-3-owner-intervals/README.md)
watches selected owner/translation records through all 52 actual copies, with
ordinary heap edits verifying the hardware watches. General lifetime and
physical-alias/DMA/asynchronous exclusion remain separate requirements.
The [recorded mapping analysis](tools/user-memory/results/stage-3-mapping-aliases/README.md)
now enumerates every descriptor and protected physical route at 156 boundaries.
A separate flat reader agrees, with 164 models and twenty saved-data controls
passing. This reuses the existing native run; stale TLB, DMA and continuous
asynchronous/mapping stability remain unqualified.
The subsequent [local heap-publication record](tools/user-memory/results/stage-3-translation-publication/README.md)
checks 20 publications, 812 invalidation-loop states, old-backing retirement and
the actual final CR3 handoff. The complete ordinary VM, 177 models and eighteen
offline controls pass. Other mapping editors and continuous/AP/DMA/asynchronous
lifetime protection remain required.
The [linked control inventory](tools/user-memory/results/stage-3-paging-controls/README.md)
retains 847 selected control sites from two complete section listings, including
ten control-register writes and 29 invalidation sites. Nine reader tests and
exact frozen replay pass. One decoder disagreement, unknown/padding rows and an
embedded opcode candidate remain explicit; this is not continuous-mode proof.
The [image-publication record](tools/user-memory/results/stage-3-image-publication/README.md)
adds four RELRO edits and three exec restorations with 86 actual invalidation
states and 21 owner boundaries. The complete ordinary VM, 196 models, sixteen
image controls and eighteen heap controls pass. General lifetime, other editors
and production activation remain unqualified.
Actual ownership/lifetime, complete caller qualification and canonical production
activation remain required. This does not complete Step 4 or distribution,
container or VM-host acceptance.

The preceding Step 4 maintenance [restores reviewable systems implementation
files](step-4-modular-systems-implementation.md). The unchanged source-size ceiling,
complete workspace checks and an independently compared primary VM pass; kernel
interfaces and capabilities retain their preceding scope.

The current functional Step 4 increment executes
[shared namespace transactions](step-4-shared-namespace-transactions.md): five
rename/link adapters use ordinary Topal source on the actual metadata owner,
with independent entry/inode slots, shared aliases and retained-open replacement
lifetime. Complete affected qualification passes 2349 Rust tests, 230 Topal VM
observations, 51 unchanged BusyBox workloads and 45 lab contracts, including
post-publication reconstruction checks. External BusyBox inputs remain outside
Git. The original distribution/container/VM-host goal is unfinished.

The preceding [shared inode mode increment](step-4-shared-inode-modes.md)
introduced all four chmod-family actions. Current V6 consumer qualification
additionally checks canonical shared-entry metadata and loan exclusion while
retaining earlier profile behavior.

An earlier functional Step 4 increment adds
[independent ordinary region instances](step-4-instance-scoped-region-actions.md):
separate source/code/data/hooks and caller storage for identical callable profiles,
with a zero-fact Boolean root callback alongside the two-fact file-position
callback. Legacy Unit/action/unscoped-frame contexts remain explicit controls.

The preceding increment adds
[framed inputs for ordinary region actions](step-4-framed-region-actions.md):
exact declared zero-to-sixteen Nat facts through caller-owned immutable frames,
full-width ordinary values, complete input lifetime/resource proofs and actual
file-position integration, with a separate frozen-ABI compatibility control.

The preceding increment binds
[complete linked finite/numeric policy inputs](step-4-policy-linked-inputs.md):
all object-owned code and read-only sections, actual relocated table bytes,
complete private boundaries and independent boot comparison in all five slots.

The preceding increment completes
[immutable region-source inputs](step-4-region-immutable-data.md): exact linked
literal binding, preserved Unit/action entry ABIs and pre-boot rejection of
altered data.

The preceding increment executes [ordinary source actions on persistent
file positions](step-4-persistent-region-actions.md): actual shared description
fields, ordinary arbitrary-precision arithmetic and imported byte codecs,
append/alias/fork/exec behavior, exclusive controller loans and physical
reclamation. [Positional transfers](step-4-positional-file-transfers.md) retain
their unchanged-position contract. The preceding [root-owner milestone](step-4-root-region-invocation.md)
and [standalone source/object stage](step-4-source-region-functions.md) retain
their distinct ownership and execution evidence.

## Current phase

The [Step 4 status](step-4-status.md) separates current executed capabilities
from the remaining distribution, container and VM-host acceptance work.
The [root storage report](step-4-root-block.md#tracking-a-split-queue-request)
follows one synthetic virtio queue from disk identification through GPT
selection to the first ext4 record. Live root disk access remains open.

The foundation and Step 1 research map define scope and Linux source coverage.
Step 2 adds an approved [Topal-native kernel design](step-2-report.md), Linux
responsibility mapping, and cross-architecture systems-element model. The
approved meaning is adopted in the authoritative Topal systems profile,
requirements, and formal rules. Step 3 adds a verified
[x86-64 Linux reference VM](step-3-report.md), including the direct replacement
kernel path and Docker/Podman smoke controls. The first Step 4 increment adds
the [checked systems-root semantic foundation](step-4-semantic-foundation.md)
and a model-only x86-64 QEMU kernel target. The second increment adds
[bounded bootstrap storage](step-4-bootstrap-storage.md) to that root and its
architecture-independent reference model. The third increment adds the
[sealed x86-64 provider plan](step-4-x86-provider-plan.md). The fourth adds a
[generated and structurally inspected provider object](step-4-x86-provider-object.md).
The fifth adds a [linked freestanding payload and atomic artifact set](step-4-linked-artifact.md).
The sixth adds the [generated Linux x86 boot adapter](step-4-x86-boot-adapter.md).
The seventh [passes the initial toolchain gate under pinned QEMU](step-4-toolchain-gate.md):
entry, polling serial output, debug-break recovery, checked kernel-owned-memory
use, and the fatal halt execute without a host runtime. The ordinary compiler
now exposes the [qualified systems-artifact publication path](step-4-compiler-publication.md)
without routing it through the Linux-process pipeline. Boot packaging remains
a separate qualified adapter, and the pinned-QEMU evidence consumes the
ordinary compiler output before packaging.

An earlier Step 4 kernel-foundation slice uses the approved
[portable boot-memory description contract](design/boot-memory-description.md)
to refine the provider-private Linux x86 handoff into architecture-neutral
physical-range capabilities before ordinary kernel initialization continues.
Its [checked model and initial x86 E820 provider](step-4-boot-memory.md) are
implemented and qualified by reproducible pinned-QEMU evidence.

The following Step 4 slice adds the approved
[affine physical-frame allocator](design/physical-frame-allocation.md). Its
[implementation and qualification report](step-4-frame-allocation.md) records
the architecture-neutral ownership model, sealed one-frame x86 provider
lowering, structural artifact checks, and two deterministic pinned-QEMU runs.

The later [bounded multi-frame refinement](design/bounded-multi-frame-extent.md)
qualifies one static contiguous three-frame request while retaining a single
indivisible affine extent. Its
[implementation and qualification report](step-4-bounded-multi-frame-extent.md)
records exact request-shape checking, complete-extent E820 selection, and two
deterministic pinned-QEMU runs without admitting dynamic or simultaneous
extents.

The next Step 4 slice adds the approved
[opaque kernel mapping](design/kernel-mapping.md). Its
[implementation and qualification report](step-4-kernel-mapping.md) records
affine map/access/unmap semantics, an adopted x86-64 bootstrap identity
mapping, real indirect frame access, structural checks, and two deterministic
pinned-QEMU runs.

An earlier Step 4 slice adds the approved
[translation-space lifecycle](design/translation-space.md). Its
[implementation and qualification report](step-4-translation-space.md) records
the architecture-independent affine builder/commit/activation model, a
replacement x86-64 four-level root, structural CR3 evidence, and two
deterministic pinned-QEMU runs.

An earlier Step 4 slice adds the approved
[active translation-edit lifecycle](design/active-translation-edit.md). Its
[implementation and qualification report](step-4-active-translation-edit.md)
records exclusive provisional map/unmap transactions, an opaque x86-64 4 KiB
mapping window, commit-time publication and invalidation, and two deterministic
pinned-QEMU runs.

An earlier Step 4 slice adds the approved
[local-interrupt critical scope](design/local-interrupt-critical-scope.md). Its
[implementation and qualification report](step-4-local-interrupt-critical-scope.md)
records the affine context refinement, exact prior-state restoration model,
private x86 flags lowering, structural instruction checks, and two
deterministic pinned-QEMU runs.

An earlier Step 4 slice adds the approved
[atomic-word location lifecycle](design/atomic-word-location.md). Its
[implementation and qualification report](step-4-atomic-word-location.md)
records the affine region transition, modification-order model, private x86
locked compare/exchange and acquire load, structural instruction checks, and
two deterministic pinned-QEMU runs.

An earlier Step 4 slice adds the approved
[local-notification interrupt lifecycle](design/local-notification-interrupt.md).
Its [implementation and qualification report](step-4-local-notification-interrupt.md)
records the affine send/wait observation model, mandatory typed-entry
completion, private x86-64 local-APIC delivery and EOI, generated interrupt
gate and state preservation, structural inspection, and two deterministic
pinned-QEMU runs.

An earlier Step 4 slice adds the approved
[monotonic-clock observation](design/monotonic-clock-observation.md). Its
[implementation and qualification report](step-4-monotonic-clock-observation.md)
records the same-clock nondecreasing observation model, private Q35 HPET
provider, initial and replacement MMIO mappings, structural inspection, and
two deterministic pinned-QEMU runs.

An earlier Step 4 slice adds the approved
[one-shot deadline event](design/deadline-event.md). Its
[implementation and qualification report](step-4-deadline-event.md) records
same-clock absolute-deadline semantics, affine arm/wait/completion, a private
Q35 HPET comparator and I/O APIC route, generated typed entry, structural
inspection, and two deterministic pinned-QEMU runs.

The latest Step 4 slice adds the approved
[kernel-context transfer](design/kernel-context-transfer.md). Its
[implementation and qualification report](step-4-kernel-context-transfer.md)
records affine continuation and stack ownership, terminal worker retirement,
exact suspended-caller resumption, private x86-64 callee-saved state, a
separate worker stack, structural inspection, and two deterministic pinned-QEMU
runs.

The current Step 4 slice adds the approved
[cooperative context handoff](design/cooperative-context-handoff.md). Its
[implementation and qualification report](step-4-cooperative-context-handoff.md)
records two affine worker contexts, source-level FIFO selection, one suspended
handoff, two terminal retirements and reclamations, a symmetric private x86-64
stack switch, structural inspection, and two deterministic pinned-QEMU runs.

The latest Step 4 slice adds the approved
[bounded affine runnable queue](design/affine-runnable-queue.md). Its
[implementation and qualification report](step-4-affine-runnable-queue.md)
records a capacity-two source-owned FIFO, full/empty ownership semantics,
provider-free queue lowering, a 99-transition artifact trace, and two
deterministic pinned-QEMU runs with unchanged kernel and serial hashes.

The current Step 4 slice adds the approved
[deadline-preemptible context transfer](design/deadline-preemptible-context-transfer.md).
Its [implementation and qualification report](step-4-deadline-preemptible-context-transfer.md)
records one deadline-bound worker, exact interrupt-continuation preservation,
return to the source dispatcher, affine queue re-enqueue, later restoration,
and two deterministic pinned-QEMU runs.

The latest Step 4 slice adds the approved
[one-shot affine kernel completion](design/one-shot-kernel-completion.md). Its
[implementation and qualification report](step-4-one-shot-kernel-completion.md)
records persistent signal-first readiness, an exact block-first dispatcher,
source-owned wakeup and FIFO selection, three private x86-64 context records,
and two deterministic pinned-QEMU runs.

The current Step 4 slice adds the approved
[initial user syscall round trip](design/user-syscall-roundtrip.md). Its
[implementation and qualification report](step-4-user-syscall-roundtrip.md)
records one affine PID-one user execution, typed Linux syscall entry,
`getpid` return, `exit_group(0)` termination, private x86-64 ring-3 and
`SYSCALL`/`SYSRETQ` lowering, structural inspection, and two deterministic
pinned-QEMU runs.

The current Step 4 slice adds the approved systems-only
[fault-contained `copy_to_user` and `uname`](design/user-copy-to-uname.md)
contract. It ties transfer authority to the exact syscall entry, preserves
untrusted user candidates as non-references, reports explicit prefix progress,
and qualifies successful and recovered-fault `uname` paths without introducing
file-descriptor or core-language exception semantics. Its
[implementation and qualification report](step-4-user-copy-to-uname.md)
records the checked lifecycle, generated recovery entry, and two deterministic
pinned-QEMU runs.

The latest Step 4 slice adds the approved systems-only
[fault-contained `copy_from_user` and zero-duration `nanosleep`](design/user-copy-from-timespec.md)
contract. It keeps input staging private until a complete selected layout is
validated and exposes no partial value on fault. Its
[implementation and qualification report](step-4-user-copy-from-timespec.md)
records the checked lifecycle, direction-specific generated recovery, and two
deterministic pinned-QEMU runs without changing the core language.

The allocator-backed user-probe refinement then applies the approved
[user-backing ownership contract](design/allocator-backed-user-probe.md).
Its [implementation and qualification report](step-4-allocator-backed-user-probe.md)
records exact three-frame ownership transfer into user execution, sealed x86-64
code/stack/translation roles, complete mapping revocation, exact extent return
and release, and two deterministic pinned-QEMU runs. It changes only the
systems profile and does not change the core language.

The next systems-only refinement separates that backing into an
[opaque user-address-space lifecycle](design/opaque-user-address-space.md).
Its [implementation and qualification report](step-4-opaque-user-address-space.md)
records distinct preparation, context binding, revocation, reclaim, and release
transitions; split x86-64 provider operations; and two deterministic pinned-
QEMU runs without changing core-language meaning.

The following systems-only refinement adds
[affine executable promotion](design/user-mapping-executable-promotion.md)
after read-only verification. Its
[implementation and qualification report](step-4-user-mapping-executable-promotion.md)
records W^X-preserving RO/NX-to-RO/X authority, provider-private completion,
structural inspection, and two deterministic pinned-QEMU runs.

The latest systems-only refinement qualifies a
[bounded disjoint live-frame extent](design/disjoint-live-frame-extent.md)
while the prepared address space retains its backing. Its
[implementation and qualification report](step-4-disjoint-live-frame-extent.md)
records distinct simultaneous ownership, provider-private interval exclusion,
exact release before user binding, structural x86-64 inspection, and two
deterministic pinned-QEMU runs without changing core-language meaning.

The current systems-only refinement consumes that disjoint frame in one
[sealed user-mapping round trip](design/sealed-user-mapping-round-trip.md).
Its [implementation and qualification report](step-4-sealed-user-mapping-round-trip.md)
records opaque map/access/revoke ownership, private x86-64 RW/NX leaf
publication and invalidation, exact extent return, structural inspection, and
two deterministic pinned-QEMU runs without changing core-language meaning.

The latest systems-only refinement splits that transaction into a
[bounded affine user-mapping lifecycle](design/affine-user-mapping-lifecycle.md).
Its [implementation and qualification report](step-4-affine-user-mapping-lifecycle.md)
records distinct map, store, load, and unmap refinements, persistent opaque
mapping ownership, exact frame return, structural x86-64 inspection, and two
deterministic pinned-QEMU runs without changing core-language meaning.

The next systems-only refinement permits
[two sequential mapping generations](design/sequential-user-mapping-generations.md)
over that exact returned frame. Its
[implementation and qualification report](step-4-sequential-user-mapping-generations.md)
records fresh opaque identities, complete inter-generation revocation,
provider-state reset, exact final frame return, and two deterministic pinned-
QEMU runs without changing core-language meaning.

The current systems-only refinement adds
[affine user-mapping permission tightening](design/user-mapping-permission-tightening.md)
to both generations. Its
[implementation and qualification report](step-4-user-mapping-permission-tightening.md)
records the stored-to-protected ownership transition, provider-private x86-64
RW-to-RO publication and invalidation, structural inspection, and two
deterministic pinned-QEMU runs without changing core-language meaning.

The following systems-only refinement assigns
[sealed immutable code and data roles](design/user-mapping-image-roles.md) to
the two verified generations. Its
[implementation and qualification report](step-4-user-mapping-image-roles.md)
records disjoint RO/X code and RO/NX data refinements, role-specific x86-64
validation, structural inspection, and two deterministic pinned-QEMU runs
without changing core-language meaning.

The next systems-only refinement keeps those roles in
[bounded resident code and data mappings](design/resident-user-image-mappings.md)
during construction. Its
[implementation and qualification report](step-4-resident-user-image-mappings.md)
records two separately allocated disjoint frames, concurrent RO/X and RO/NX
ownership, data-first teardown, structural x86-64 inspection, and two
deterministic pinned-QEMU runs without changing core-language meaning.

The latest systems-only refinement requires a
[bounded constructed-image data observation](design/bounded-constructed-image-data-observation.md)
before the sealed code payload transfers to the existing probe. Its
[implementation and qualification report](step-4-constructed-image-data-observation.md)
records exact payload installation and verification, a fail-closed immutable
sentinel read, ordered post-return witnesses, structural x86-64 inspection,
and two deterministic pinned-QEMU runs without changing core-language meaning.

The following systems-only refinement adds a
[bounded constructed-image syscall](design/bounded-constructed-image-syscall.md).
Its [implementation and qualification report](step-4-constructed-image-syscall.md)
records sealed transfer back into constructed code, direct `getpid` and PID-one
validation, terminal `exit_group(0)`, exact call-site inspection, and two
deterministic pinned-QEMU runs without changing core-language meaning.

The next systems-only refinement adds bounded pointer-bearing output through
[constructed-image `uname`](design/bounded-constructed-image-uname.md). Its
[implementation and qualification report](step-4-constructed-image-uname.md)
records sealed writable-stack staging, complete `copy_to_user`, returned
`Linux` validation, balanced disposal, exact call-site inspection, and two
deterministic pinned-QEMU runs without changing core-language meaning.

The following systems-only refinement adds bounded pointer-bearing input
through [constructed-image `nanosleep`](design/bounded-constructed-image-nanosleep.md).
Its [implementation and qualification report](step-4-constructed-image-nanosleep.md)
records sealed zero-duration stack staging, complete `copy_from_user`, input
validation, balanced disposal, exact call-site inspection, and repeated
pinned-QEMU qualification without changing core-language meaning.

The next systems-only refinement constructs a
[bounded Linux-compatible initial user stack](design/bounded-initial-user-stack.md).
Its [implementation and qualification report](step-4-initial-user-stack.md)
records exact `argc`/`argv`/empty-environment/`AT_NULL` initialization,
constructed validation and bounded consumption, structural inspection, and
two deterministic pinned-QEMU runs without changing core-language meaning.

The following systems-only refinement adds a
[bounded initial `AT_PAGESZ` auxiliary-vector entry](design/bounded-initial-auxv-pagesz.md).
It keeps the tag, value, word layout, and addresses provider-owned while
requiring constructed code to validate the Linux base-page-size fact before
continuing. Its
[implementation and qualification report](step-4-initial-auxv-pagesz.md)
records exact construction, validation, bounded consumption, structural
inspection, and two deterministic pinned-QEMU runs.

The next systems-only refinement binds a
[bounded initial `AT_ENTRY` fact](design/bounded-initial-auxv-entry.md) to the
first instruction selected by the provider. It keeps the tag, address, and
layout provider-owned while requiring constructed code to validate exact
agreement with its own sealed entry point. Its
[implementation and qualification report](step-4-initial-auxv-entry.md)
records exact construction, correspondence validation, bounded consumption,
structural inspection, and two deterministic pinned-QEMU runs.

The following systems-only refinement adds a
[bounded initial `AT_EXECFN` fact](design/bounded-initial-auxv-execfn.md) that
aliases the already validated `argv[0]` string. It keeps the tag, pointer, and
layout provider-owned while requiring constructed code to prove exact pointer
identity and in-block string validation. Its
[implementation and qualification report](step-4-initial-auxv-execfn.md)
records exact construction, alias validation, bounded consumption, structural
inspection, and two deterministic pinned-QEMU runs.

The next systems-only refinement adds the
[bounded initial credential fact group](design/bounded-initial-auxv-credentials.md)
for the sealed PID-one root profile. It keeps tag and credential encodings
provider-owned while requiring coherent real/effective user/group validation.
Its [implementation and qualification report](step-4-initial-auxv-credentials.md)
records exact construction, ordered validation, bounded consumption, structural
inspection, and two deterministic pinned-QEMU runs.

The following systems-only refinement adds a
[bounded ELF identity and program-header facts](design/bounded-elf-identity.md)
inside the existing code-role mapping. It binds the selected entry and
`AT_PHDR`/`AT_PHENT`/`AT_PHNUM` facts to one provider-sealed resident ELF64
header and table without admitting arbitrary ELF input or general loading. Its
[implementation and qualification report](step-4-bounded-elf-identity.md)
records exact image installation, entry and table correspondence, bounded
stack consumption, structural inspection, and two deterministic QEMU runs.

The next systems-only refinement adds a
[provider-neutral initial boot resource](design/initial-boot-resource.md).
Its [implementation and qualification report](step-4-initial-boot-resource.md)
records deterministic CPIO publication, opaque Linux ramdisk handoff,
reservation and allocator exclusion, complete identity validation, and two
deterministic pinned-QEMU runs without exposing transport details to source.

The following systems-only refinement performs a
[bounded external ELF load](design/bounded-external-elf-load.md) from that
resource into the existing allocator-backed code-role mapping. Its
[implementation and qualification report](step-4-bounded-external-elf-load.md)
records exact member discovery, resource-to-mapping population, W^X
finalization, structural inspection, and two deterministic pinned-QEMU runs.

The next systems-only refinement makes the
[external ELF payload authoritative](design/external-elf-payload-authority.md)
at runtime. Its
[implementation and qualification report](step-4-external-elf-payload-authority.md)
records sealed metadata validation, same-resource installation and post-copy
comparison, W^X publication, and two deterministic pinned-QEMU runs without a
provider-embedded executable equality oracle.

The next systems-only refinement adds a distinct
[external data segment and explicit BSS](design/bounded-external-data-bss.md).
Its [implementation and qualification report](step-4-bounded-external-data-bss.md)
records resource-backed initialized-data copying, complete BSS zeroing,
RO/NX publication, coherent three-entry program-header facts, and two
deterministic pinned-QEMU runs.

The following systems-only refinement derives the
[executable extent from runtime ELF metadata](design/runtime-derived-executable-extent.md).
Its [implementation and qualification report](step-4-runtime-derived-executable-extent.md)
records relational size validation, bounded copy and post-protection compare
loops, removal of the build-time unrolled extent, and two deterministic
pinned-QEMU runs.

The next systems-only refinement derives the
[initialized-data and BSS extents from runtime ELF metadata](design/runtime-derived-data-extent.md).
Its [implementation and qualification report](step-4-runtime-derived-data-extent.md)
records relational file/memory-size validation, complete bounded copy and
explicit-zero loops, post-protection comparison and zero verification, and two
deterministic pinned-QEMU runs.

The following systems-only refinement derives the
[initial instruction pointer from runtime ELF metadata](design/runtime-derived-entry.md).
Its [implementation and qualification report](step-4-runtime-derived-entry.md)
records executable-extent containment, one retained selected entry, consistent
`AT_ENTRY` and ring-3 entry use, resident-header comparison, and two
deterministic pinned-QEMU runs.

The next systems-only refinement makes the
[initial user ELF a canonical published artifact](design/published-initial-user-image.md).
Its [implementation and qualification report](step-4-published-initial-user-image.md)
records atomic publication, artifact-provenance binding, exact-byte boot
packaging, tamper rejection, and two deterministic pinned-QEMU runs.

The following systems-only refinement accepts one
[caller-supplied bounded initial ELF](design/supplied-initial-user-image.md).
Its [implementation and qualification report](step-4-supplied-initial-user-image.md)
records prepublication envelope validation, systems-only CLI selection,
content-based provenance, a payload distinct from the generated default, and
two deterministic pinned-QEMU runs.

The next systems-only refinement gives the initial ELF a typed
[writable non-executable data role](design/writable-user-data.md). Its
[implementation and qualification report](step-4-writable-user-data.md)
records verified RO/NX-to-RW/NX promotion, retained W^X, an in-program BSS
write/read proof, and two deterministic pinned-QEMU runs.

The following systems-only refinement performs one bounded
[initial-process standard-output write](design/bounded-constructed-image-write.md).
Its [implementation and qualification report](step-4-constructed-image-write.md)
records complete kernel staging before output, exact Linux x86-64 return
behavior, user-stack restoration, and two deterministic pinned-QEMU runs.

The next systems-only refinement performs one bounded
[initial-process standard-input read](design/bounded-constructed-image-read.md).
Its [implementation and qualification report](step-4-constructed-image-read.md)
records deterministic serial injection, provider-private staging, exact
copy-to-user and return behavior, byte validation, and two deterministic
pinned-QEMU runs.

The following systems-only refinement generalizes the
[bounded standard-output write](design/bounded-general-stdout-write.md) to
caller-selected one-to-256-byte extents in known readable mappings. Its
[implementation and qualification report](step-4-bounded-general-stdout-write.md)
records payload-neutral dispatch, complete private staging, Linux-compatible
argument errors, structural inspection, and two deterministic pinned-QEMU runs.

The next systems-only refinement generalizes the
[bounded standard-input read](design/bounded-general-stdin-read.md) to caller-
selected one-to-256-byte extents in known writable mappings. Its
[implementation and qualification report](step-4-bounded-general-stdin-read.md)
records input-value-neutral exact-fill reception, complete private staging
before user publication, Linux-compatible argument errors, structural
inspection, and two deterministic pinned-QEMU runs.

The following systems-only refinement adds a
[bounded initial-process program break](design/bounded-initial-brk.md) within
the existing writable data page. Its
[implementation and qualification report](step-4-bounded-initial-brk.md)
records runtime-ELF-derived private state, complete future-heap zeroing,
query/grow/write-read/shrink/failure behavior, teardown clearing, structural
inspection, and two deterministic pinned-QEMU runs.

The current systems-only driver refinement completes
[bounded virtio queue activation](design/bounded-virtio-queue-activation.md).
Its [implementation and qualification report](step-4-bounded-virtio-queue-activation.md)
records exact queue-enable and `DRIVER_OK` writes and readbacks, reuse of the
generic PCI-region access abstraction, final-action isolation from earlier
interrupt-sensitive tests, structural inspection, and two deterministic
pinned-QEMU runs.

The following systems-only driver refinement performs one
[bounded virtio queue notification](design/bounded-virtio-queue-notification.md).
Its [implementation and qualification report](step-4-bounded-virtio-queue-notification.md)
records source-owned queue-zero selection and notify-offset arithmetic, reuse
of generic PCI-region access, an exact event write with no synthetic readback,
structural inspection, and two deterministic pinned-QEMU runs.

The current systems-only entropy refinement binds the generation-three
generator and reserved first output into a
[reusable process `getrandom` service](design/reusable-process-getrandom.md).
Its [implementation and qualification report](step-4-reusable-process-getrandom.md)
records two consecutive successful calls, fresh generation after the reserved
output, non-consuming failures, complete key/output/service erasure, structural
inspection, and two deterministic pinned-QEMU runs.

The current full-output refinement raises both the initial reservation and the
reusable service to the complete
[32-byte provider output](design/full-output-process-getrandom.md). Its
[implementation and qualification report](step-4-full-output-process-getrandom.md)
records the existing two 16-byte successes followed by a fresh 32-byte call,
complete four-qword observation, non-consuming failures, full-output erasure,
structural inspection, and two deterministic pinned-QEMU runs.

The latest large-request refinement raises the explicit reusable-service bound
to [512 bytes and 16 outputs](design/bounded-large-request-getrandom.md) while
retaining whole-range validation and exact completion in the current
signal-free process profile. Its
[implementation and qualification report](step-4-bounded-large-request-getrandom.md)
records per-output key replacement and erasure, one-call accounting,
structural inspection, and two deterministic pinned-QEMU runs.

The following systems-only userspace refinement introduces
[bounded close state for the three initial descriptors](design/initial-descriptor-close.md).
Its [implementation and qualification report](step-4-initial-descriptor-close.md)
records successful `close(0)`, shared `read`/`write` availability checks,
repeated-close and post-close `EBADF`, terminal state clearing, structural
inspection, and two deterministic pinned-QEMU runs.

The next systems-only userspace refinement adds
[bounded duplication within the three initial descriptor slots](design/initial-descriptor-duplication.md).
Its [implementation and qualification report](step-4-initial-descriptor-duplication.md)
records fixed open-description identities and modes, lowest-free `dup`, atomic
`dup2` replacement, independent alias close, exact `EBADF`/`EMFILE`, terminal
mapping clearing, structural inspection, and two deterministic pinned-QEMU
runs.

The following systems-only userspace refinement adds
[bounded initial descriptor metadata](design/initial-descriptor-fcntl.md).
Its [implementation and qualification report](step-4-initial-descriptor-fcntl.md)
records `F_GETFD`, `F_SETFD`, and `F_GETFL`, separate per-slot `FD_CLOEXEC`,
shared access modes, duplication flag clearing, lookup-before-command error
precedence, terminal erasure, structural inspection, and two deterministic
pinned-QEMU runs.

The next systems-only userspace refinement adds
[bounded native metadata for the initial console descriptions](design/initial-descriptor-fstat.md).
Its [implementation and qualification report](step-4-initial-descriptor-fstat.md)
records the exact x86-64 144-byte `struct stat`, shared-object identity across
aliases, lookup-before-pointer error precedence, complete writable-range
validation, private staging, fault recovery, closed-slot `EBADF`, structural
inspection, and two deterministic pinned-QEMU runs.

The following systems-only userspace refinement adds
[bounded `TCGETS` terminal discovery](design/initial-console-tcgets.md).
Its [implementation and qualification report](step-4-initial-console-tcgets.md)
records the exact native 36-byte raw `termios`, shared input/output attributes,
descriptor/request/pointer error precedence, complete writable-range staging
and fault recovery, exact `EBADF`/`ENOTTY`/`EFAULT`, structural inspection, and
two deterministic pinned-QEMU runs.

The next systems-only userspace refinement adds
[bounded `TIOCGWINSZ` console geometry](design/initial-console-winsize.md).
Its [implementation and qualification report](step-4-initial-console-winsize.md)
records the exact native eight-byte `struct winsize`, truthful zero-valued
unspecified geometry, shared input/output identity, descriptor/request/pointer
error precedence, complete writable-range staging and fault recovery, exact
`EBADF`/`ENOTTY`/`EFAULT`, structural inspection, and two deterministic
pinned-QEMU runs.

The following systems-only userspace refinement adds
[bounded inherited-console `lseek` classification](design/initial-console-lseek.md).
Its [implementation and qualification report](step-4-initial-console-lseek.md)
records stream non-seekability without position state, descriptor-before-mode
precedence, exact `EBADF`/`EINVAL`/`ESPIPE`, input/output and closed-slot
probes, structural inspection, and two deterministic pinned-QEMU runs.

The next systems-only image refinement adds a
[bounded multipage initial executable](design/bounded-multipage-initial-executable.md).
Its [implementation and qualification report](step-4-bounded-multipage-initial-executable.md)
records one affine two-frame code extent, adjacent x86-64 leaves, complete
two-page copy and verification, extent-wide W^X transitions, a second-page
entry and terminal path, atomic whole-extent return, structural inspection,
and two deterministic pinned-QEMU runs.

The following systems-only compiler refinement adds a
[bounded static ELF load plan](design/bounded-static-elf-load-plan.md). Its
[implementation and qualification report](step-4-bounded-static-elf-load-plan.md)
records complete fail-closed ELF64 and program-header validation, immutable
R/RX/R/RW interval planning for the pinned 503-page BusyBox shape, malformed-
input coverage, deliberate runtime nonselection, and two unchanged pinned-QEMU
regression runs.

The next systems-only compiler refinement adds a
[bounded static ELF page realization](design/bounded-static-elf-page-realization.md).
Its [implementation and qualification report](step-4-bounded-static-elf-page-realization.md)
records one future affine 503-frame request, exact ordered page/frame facts,
whole-span zeroing before four copies, W^X-safe entry roles with staged RELRO,
malformed inherited-plan rejection, and two unchanged pinned-QEMU runs.

The following systems-only physical refinement adds the
[bounded static ELF frame extent](design/bounded-static-elf-frame-extent.md).
Its [implementation and qualification report](step-4-bounded-static-elf-frame-extent.md)
records exact 503-frame admission, one opaque indivisible extent, checked E820
whole-range and reservation validation, whole release, structural inspection,
and two deterministic pinned-QEMU runs.

The next systems-only physical refinement adds
[bounded static ELF mapping resources](design/bounded-static-elf-mapping-resources.md).
Its [implementation and qualification report](step-4-bounded-static-elf-mapping-resources.md)
records simultaneous disjoint 503-frame payload and one-frame metadata
ownership, explicit whole-payload provider exclusion, metadata-then-payload
rollback, structural rejection, and two deterministic pinned-QEMU runs.

The latest systems-only execution refinement adds
[bounded static ELF process entry](design/bounded-static-elf-process-entry.md).
Its [implementation and qualification report](step-4-bounded-static-elf-process-entry.md)
records one affine randomized-to-completed transition, real x86-64 CPL3 entry,
native `exit_group(0)` return, exact kernel-state restoration, provider-private
Accessed/Dirty normalization, a qualification-only inverse, and two
deterministic pinned-QEMU runs. The clean-room probe establishes the machine
boundary without yet claiming BusyBox or general userspace compatibility.

The following systems-only startup refinement adds the pinned executable's
[initial `brk(0)` query](design/bounded-static-elf-initial-brk-query.md).
Its [implementation and qualification report](step-4-bounded-static-elf-initial-brk-query.md)
records a provider-derived page-rounded initial break, one real nonterminal
`SYSCALL`/`SYSRETQ` round trip before terminal return, private ordering state,
structural inspection, and two deterministic pinned-QEMU runs without exposing
native syscall or address representation to source.

The next systems-only startup refinement adds one
[bounded initial program-break growth](design/bounded-static-elf-initial-brk-growth.md).
Its [implementation and qualification report](step-4-bounded-static-elf-initial-brk-growth.md)
records an artifact-owned zero-page reserve, one exact RW/NX user mapping, a
first-byte write/read proof, complete terminal revocation and erasure,
structural inspection, and two deterministic pinned-QEMU runs.

The following target-qualified startup refinement installs the pinned static
process's [initial x86-64 FS base](design/bounded-static-elf-initial-x86-fs-base.md).
Its [implementation and qualification report](step-4-bounded-static-elf-initial-x86-fs-base.md)
records one exact thread-pointer selection inside the live anonymous reserve,
an FS-relative access proof, exact pre-entry physical-base restoration, private
state clearing, structural inspection, and duplicate deterministic QEMU
evidence without exposing native controls to source.

The next systems-only startup refinement registers the pinned process's
[initial clear-child-TID word](design/bounded-static-elf-initial-clear-child-tid.md).
Its [qualification report](step-4-bounded-static-elf-initial-clear-child-tid.md)
records exact writable-word authority, sealed TID one, verified terminal
zeroing before address-space restoration, private-state clearing, and duplicate
pinned-QEMU evidence without adding futex or multi-thread policy.

The following systems-only startup refinement registers the pinned process's
[empty robust list](design/bounded-static-elf-initial-empty-robust-list.md).
Its [qualification report](step-4-bounded-static-elf-initial-empty-robust-list.md)
records the exact readable native head, deferred terminal copy and empty-state
validation, private-state clearing, no futex action, and duplicate pinned-QEMU
evidence.

The next systems-only startup refinement preserves the pinned process's
optional [`rseq` probe](design/bounded-static-elf-initial-rseq-fallback.md).
Its [qualification report](step-4-bounded-static-elf-initial-rseq-fallback.md)
records the observed native request, exact side-effect-free `-ENOSYS` result,
unchanged prior startup state, continued terminal dispatch, and repeated
pinned-QEMU evidence without introducing restartable-sequence policy.

The following systems-only startup refinement publishes the pinned process's
[initial stack limit](design/bounded-static-elf-initial-stack-limit-query.md).
Its [qualification report](step-4-bounded-static-elf-initial-stack-limit-query.md)
records the exact query-only `prlimit64`, complete immutable native pair,
temporary-stack non-overlap and erasure, continued terminal dispatch, and
duplicate deterministic QEMU evidence without adding resource enforcement.

The next systems-only startup refinement preserves the pinned process's
optional [`/proc/self/exe` probe](design/bounded-static-elf-initial-readlinkat-fallback.md).
Its [qualification report](step-4-bounded-static-elf-initial-readlinkat-fallback.md)
records exact `readlinkat` selection, side-effect-free `-ENOSYS`, unchanged
startup state, continued terminal dispatch, and duplicate deterministic QEMU
evidence without adding filesystem policy.

The pinned compatibility baseline is [Linux 7.2.9](baseline.md). “Latest” means
the complete observable native x86-64 interface of that immutable baseline
during a qualification run. Updating to a later stable release requires a
reviewed baseline-bump change and a complete interface-drift report.

## Project principles

- Preserve Linux userspace behavior; do not preserve Linux internal structure
  merely for familiarity.
- Target the complete baseline interface, while implementing and qualifying it
  through explicit dependency-ordered increments.
- Introduce typed Topal elements for irreducible machine and kernel operations.
  Source-level inline assembly, instruction strings, clobber lists, and
  programmer-selected physical registers are not part of the design.
- Define portable semantic operations where architectures share meaning, and
  target-qualified operations where they genuinely differ. Do not disguise an
  x86 instruction as a portable abstraction.
- Keep authority, effects, ordering, lifetime, address-space identity, and
  privilege explicit.
- Use generated inventories for breadth and reviewed design records for
  meaning. Absence from a handwritten list never silently removes an upstream
  interface from scope.
- Keep downloaded sources, VM images, package caches, and build products out of
  version control. Commit recipes, manifests, configurations, checksums, and
  results instead.

## Directory plan

```text
linux-kernel/
  baseline.md                 pinned upstream and compatibility contract
  knowledge/                  versioned Linux design knowledge library
    common/                   architecture-independent Linux design
    x86_64/                   native x86-64 ABI and platform facts
  design/                     kernel-specific Topal proposals and decisions
  kernel/                     future Topal kernel source
    common/
    arch/x86_64/
  labs/qemu/x86_64/           reproducible Linux reference/test VM
  tests/                      future differential and conformance tests
  tools/                      future inventory and drift tooling
  traceability.md             stable project identities and evidence links
```

Directories without an artifact are created only when their first reviewed
content exists.

## Phase gates

1. **Knowledge gate:** inventory the baseline UAPI and map Linux architecture,
   driver, board, container, and virtualization designs by stable identity.
2. **Language-design gate:** resolve the open kernel primitive decisions and
   approve any required changes to authoritative Topal design.
3. **Toolchain gate:** emit a bootable x86-64 image that writes to a defined
   console, handles a fault, and uses kernel-owned memory without host syscalls.
4. **Kernel-foundation gate:** boot, memory management, interrupts, time, SMP,
   ACPI/PCI discovery, and selected virtio devices work under pinned QEMU.
5. **Userspace gates:** advance from a static initramfs through dynamic libc and
   the complete baseline interface ledger, with differential Linux evidence.
6. **Container gate:** qualify both selected Docker and Podman profiles.
7. **Virtualization gates:** qualify QEMU software emulation first, then the
   separately scoped KVM host API and optional nested virtualization.

Every gate may use several reviewable pull requests. Its closing pull request
records the completed evidence, remaining gaps, risk assessment, and next gate.

## Navigation

- [Pinned baseline and compatibility contract](baseline.md)
- [Knowledge-library rules](knowledge/README.md)
- [Knowledge catalog](knowledge/catalog.md)
- [Step 1 report](step-1-report.md)
- [Step 2 design proposal](step-2-report.md)
- [Step 3 reference VM report](step-3-report.md)
- [Step 4 source ELF64 header policy](step-4-source-elf64-header.md)
- [Step 4 ordinary source syscall selection](step-4-source-linux-syscall-selection.md)
- [Step 4 systems-root semantic foundation](step-4-semantic-foundation.md)
- [Step 4 bounded bootstrap storage](step-4-bootstrap-storage.md)
- [Step 4 x86-64 provider plan](step-4-x86-provider-plan.md)
- [Step 4 generated x86-64 provider object](step-4-x86-provider-object.md)
- [Step 4 linked freestanding x86-64 artifact](step-4-linked-artifact.md)
- [Step 4 generated Linux x86 boot adapter](step-4-x86-boot-adapter.md)
- [Step 4 pinned-QEMU boot and exception gate](step-4-toolchain-gate.md)
- [Step 4 ordinary compiler systems publication](step-4-compiler-publication.md)
- [Step 4 boot-memory refinement](step-4-boot-memory.md)
- [Step 4 affine physical-frame allocation](step-4-frame-allocation.md)
- [Step 4 bounded multi-frame extent](step-4-bounded-multi-frame-extent.md)
- [Step 4 opaque kernel mapping](step-4-kernel-mapping.md)
- [Step 4 translation-space activation](step-4-translation-space.md)
- [Step 4 active translation edits](step-4-active-translation-edit.md)
- [Step 4 local-interrupt critical scope](step-4-local-interrupt-critical-scope.md)
- [Step 4 atomic-word location](step-4-atomic-word-location.md)
- [Step 4 local-notification interrupt](step-4-local-notification-interrupt.md)
- [Step 4 monotonic-clock observation](step-4-monotonic-clock-observation.md)
- [Step 4 one-shot deadline event](step-4-deadline-event.md)
- [Step 4 kernel-context transfer](step-4-kernel-context-transfer.md)
- [Step 4 cooperative context handoff](step-4-cooperative-context-handoff.md)
- [Step 4 bounded affine runnable queue](step-4-affine-runnable-queue.md)
- [Step 4 deadline-preemptible context transfer](step-4-deadline-preemptible-context-transfer.md)
- [Step 4 one-shot kernel completion](step-4-one-shot-kernel-completion.md)
- [Step 4 initial user syscall round trip](step-4-user-syscall-roundtrip.md)
- [Step 4 fault-contained `copy_to_user` and `uname`](step-4-user-copy-to-uname.md)
- [Step 4 fault-contained `copy_from_user` and zero-duration `nanosleep`](step-4-user-copy-from-timespec.md)
- [Step 4 allocator-backed user probe](step-4-allocator-backed-user-probe.md)
- [Step 4 opaque user-address-space lifecycle](step-4-opaque-user-address-space.md)
- [Step 4 disjoint live-frame extent](step-4-disjoint-live-frame-extent.md)
- [Step 4 sealed user-mapping round trip](step-4-sealed-user-mapping-round-trip.md)
- [Step 4 affine user-mapping lifecycle](step-4-affine-user-mapping-lifecycle.md)
- [Step 4 sequential user-mapping generations](step-4-sequential-user-mapping-generations.md)
- [Step 4 user-mapping permission tightening](step-4-user-mapping-permission-tightening.md)
- [Step 4 user-mapping executable promotion](step-4-user-mapping-executable-promotion.md)
- [Step 4 sealed user-mapping roles](step-4-user-mapping-image-roles.md)
- [Step 4 resident user-image mappings](step-4-resident-user-image-mappings.md)
- [Step 4 resident user-image readiness](step-4-resident-user-image-readiness.md)
- [Step 4 user-image execution residency](step-4-user-image-execution-residency.md)
- [Step 4 bounded constructed-image entry](step-4-constructed-image-entry.md)
- [Step 4 bounded constructed-image data observation](step-4-constructed-image-data-observation.md)
- [Step 4 bounded constructed-image syscall](step-4-constructed-image-syscall.md)
- [Step 4 bounded constructed-image `uname` output](step-4-constructed-image-uname.md)
- [Step 4 bounded constructed-image `nanosleep` input](step-4-constructed-image-nanosleep.md)
- [Step 4 bounded Linux-compatible initial user stack](step-4-initial-user-stack.md)
- [Step 4 bounded initial `AT_PAGESZ` auxiliary vector](step-4-initial-auxv-pagesz.md)
- [Step 4 bounded initial `AT_ENTRY` auxiliary-vector fact](step-4-initial-auxv-entry.md)
- [Step 4 bounded initial `AT_EXECFN` auxiliary-vector fact](step-4-initial-auxv-execfn.md)
- [Step 4 bounded initial credential auxiliary-vector facts](step-4-initial-auxv-credentials.md)
- [Step 4 bounded initial `AT_SECURE` fact](step-4-initial-auxv-secure.md)
- [Step 4 bounded initial `AT_CLKTCK` fact](step-4-initial-auxv-clktck.md)
- [Step 4 bounded initial `AT_PLATFORM` fact](step-4-initial-auxv-platform.md)
- [Step 4 initial scalar identity syscalls](step-4-initial-scalar-identity-syscalls.md)
- [Step 4 initial x86-64 FS-base control](step-4-initial-x86-fs-base.md)
- [Step 4 initial clear-child-TID word](step-4-initial-clear-child-tid.md)
- [Step 4 initial empty robust-list registration](step-4-initial-empty-robust-list.md)
- [Step 4 initial stack resource-limit queries](step-4-initial-stack-rlimit-query.md)
- [Step 4 initial thread signal mask](step-4-initial-signal-mask.md)
- [Step 4 bounded runtime anonymous page](step-4-bounded-runtime-anonymous-page.md)
- [Step 4 bounded runtime anonymous-page protection](step-4-bounded-runtime-anonymous-protection.md)
- [Step 4 bounded runtime anonymous-page advice](step-4-bounded-runtime-anonymous-advice.md)
- [Step 4 bounded monotonic `clock_gettime`](step-4-bounded-monotonic-clock-gettime.md)
- [Step 4 bounded monotonic `clock_getres`](step-4-bounded-monotonic-clock-getres.md)
- [Step 4 unsupported-syscall `ENOSYS` fallback](step-4-unsupported-syscall-enosys.md)
- [Step 4 bounded initial `sched_yield`](step-4-initial-sched-yield.md)
- [Step 4 bounded PCI configuration observation](step-4-bounded-pci-configuration-observation.md)
- [Step 4 bounded virtio-PCI capability discovery](step-4-bounded-virtio-pci-capability-discovery.md)
- [Step 4 bounded virtio-PCI feature negotiation](step-4-bounded-virtio-pci-feature-negotiation.md)
- [Step 4 bounded virtio-PCI queue discovery](step-4-bounded-virtio-pci-queue-discovery.md)
- [Step 4 bounded PCI bus-master authorization](step-4-bounded-pci-bus-master-authorization.md)
- [Step 4 bounded virtio DMA buffers](step-4-bounded-virtio-dma-buffers.md)
- [Step 4 bounded virtio split ring](step-4-bounded-virtio-split-ring.md)
- [Step 4 bounded DMA device preparation](step-4-bounded-dma-device-preparation.md)
- [Step 4 bounded virtio queue-address publication](step-4-bounded-virtio-queue-address-publication.md)
- [Step 4 bounded virtio queue activation](step-4-bounded-virtio-queue-activation.md)
- [Step 4 bounded virtio queue notification](step-4-bounded-virtio-queue-notification.md)
- [Step 4 bounded virtio completion signal](step-4-bounded-virtio-completion-signal.md)
- [Step 4 bounded virtio used-ring validation](step-4-bounded-virtio-used-ring-validation.md)
- [Step 4 bounded virtio payload completion](step-4-bounded-virtio-payload-completion.md)
- [Step 4 bounded entropy-sample capture](step-4-bounded-entropy-sample-capture.md)
- [Step 4 bounded entropy-sample quality attribution](step-4-bounded-entropy-sample-quality.md)
- [Step 4 bounded entropy-pool creation](step-4-bounded-entropy-pool-creation.md)
- [Step 4 bounded entropy-pool mixing](step-4-bounded-entropy-pool-mixing.md)
- [Step 4 bounded entropy-credit transfer](step-4-bounded-entropy-credit-transfer.md)
- [Step 4 bounded initial CRNG seeding](step-4-bounded-initial-crng-seeding.md)
- [Step 4 bounded CRNG extraction](step-4-bounded-crng-extraction.md)
- [Step 4 bounded initial `AT_RANDOM` delivery](step-4-bounded-initial-auxv-random.md)
- [Step 4 bounded initial `getrandom` delivery](step-4-bounded-initial-getrandom.md)
- [Step 4 reusable process `getrandom` service](step-4-reusable-process-getrandom.md)
- [Step 4 full-output process `getrandom`](step-4-full-output-process-getrandom.md)
- [Step 4 bounded small-request `getrandom`](step-4-bounded-small-request-getrandom.md)
- [Step 4 bounded large-request `getrandom`](step-4-bounded-large-request-getrandom.md)
- [Step 4 initial standard-descriptor close](step-4-initial-descriptor-close.md)
- [Step 4 initial standard-descriptor duplication](step-4-initial-descriptor-duplication.md)
- [Step 4 initial descriptor `fcntl` metadata](step-4-initial-descriptor-fcntl.md)
- [Step 4 initial descriptor `fstat` metadata](step-4-initial-descriptor-fstat.md)
- [Step 4 initial console `TCGETS`](step-4-initial-console-tcgets.md)
- [Step 4 initial console `TIOCGWINSZ`](step-4-initial-console-winsize.md)
- [Step 4 initial console `lseek`](step-4-initial-console-lseek.md)
- [Step 4 bounded multipage initial executable](step-4-bounded-multipage-initial-executable.md)
- [Step 4 bounded static ELF load plan](step-4-bounded-static-elf-load-plan.md)
- [Step 4 bounded static ELF page realization](step-4-bounded-static-elf-page-realization.md)
- [Step 4 bounded static ELF frame extent](step-4-bounded-static-elf-frame-extent.md)
- [Step 4 bounded static ELF mapping resources](step-4-bounded-static-elf-mapping-resources.md)
- [Step 4 bounded static ELF process entry](step-4-bounded-static-elf-process-entry.md)
- [Step 4 bounded static ELF initial `brk(0)` query](step-4-bounded-static-elf-initial-brk-query.md)
- [Step 4 bounded static ELF initial `brk` growth](step-4-bounded-static-elf-initial-brk-growth.md)
- [Step 4 bounded static ELF initial x86-64 FS base](step-4-bounded-static-elf-initial-x86-fs-base.md)
- [Step 4 bounded static ELF initial clear-child-TID word](step-4-bounded-static-elf-initial-clear-child-tid.md)
- [Step 4 bounded static ELF initial empty robust list](step-4-bounded-static-elf-initial-empty-robust-list.md)
- [Step 4 bounded static ELF initial `rseq` fallback](step-4-bounded-static-elf-initial-rseq-fallback.md)
- [Step 4 bounded static ELF initial stack-limit query](step-4-bounded-static-elf-initial-stack-limit-query.md)
- [Step 4 bounded static ELF initial `readlinkat` fallback](step-4-bounded-static-elf-initial-readlinkat-fallback.md)
- [Step 4 bounded static ELF initial `getrandom`](step-4-bounded-static-elf-initial-getrandom.md)
- [Step 4 bounded static ELF reusable `getrandom`](step-4-bounded-static-elf-reusable-getrandom.md)
- [Step 4 bounded static ELF post-random `brk(0)` query](step-4-bounded-static-elf-post-random-brk-query.md)
- [Step 4 bounded static ELF post-random `brk` growth](step-4-bounded-static-elf-post-random-brk-growth.md)
- [Step 4 bounded static ELF post-random `brk` page alignment](step-4-bounded-static-elf-post-random-brk-page-alignment.md)
- [Step 4 bounded static ELF RELRO `mprotect`](step-4-bounded-static-elf-relro-mprotect.md)
- [Step 4 bounded static ELF initial process-name query](step-4-bounded-static-elf-initial-process-name.md)
- [Step 4 bounded static ELF initial `getuid`](step-4-bounded-static-elf-initial-getuid.md)
- [Step 4 bounded static ELF initial configuration-stat miss](step-4-bounded-static-elf-initial-config-stat-miss.md)
- [Step 4 bounded static ELF startup credential normalization](step-4-bounded-static-elf-initial-credential-tail.md)
- [Step 4 bounded static ELF applet newline output](step-4-bounded-static-elf-applet-newline-write.md)
- [Step 4 pinned static BusyBox `echo`](step-4-pinned-static-busybox-echo.md)
- [Step 4 bounded static-process shell `getpid`](step-4-bounded-static-elf-shell-getpid.md)
- [Step 4 bounded static-process shell child disposition](step-4-bounded-static-elf-shell-sigchld-disposition.md)
- [Step 4 bounded static-process shell `getppid`](step-4-bounded-static-elf-shell-getppid.md)
- [Step 4 bounded static-process shell empty input](step-4-bounded-static-elf-shell-empty-input.md)
- [Step 4 bounded static-process shell exit command](step-4-bounded-static-elf-shell-exit-command.md)
- [Step 4 bounded static-process shell echo command](step-4-bounded-static-elf-shell-echo-command.md)
- [Step 4 bounded static-process shell console `fstat`](step-4-bounded-static-elf-shell-console-fstat.md)
- [Step 4 bounded static-process shell `/dev/tty` open miss](step-4-bounded-static-elf-shell-dev-tty-open-miss.md)
- [Step 4 bounded static-process shell standard-terminal probes](step-4-bounded-static-elf-shell-standard-terminal-probes.md)
- [Step 4 bounded static-process shell terminal warning](step-4-bounded-static-elf-shell-terminal-warning.md)
- [Step 4 bounded static-process shell `MAILPATH` metadata miss](step-4-bounded-static-elf-shell-mailpath-stat-miss.md)
- [Step 4 bounded static-process shell banner](step-4-bounded-static-elf-shell-banner.md)
- [Step 4 bounded static-process post-banner terminal probe](step-4-bounded-static-elf-shell-post-banner-terminal-probe.md)
- [Step 4 bounded static-process post-banner current directory](step-4-bounded-static-elf-shell-post-banner-getcwd.md)
- [Step 4 bounded static-process post-banner effective identity](step-4-bounded-static-elf-shell-post-banner-geteuid.md)
- [Step 4 bounded static-process system-profile open](step-4-bounded-static-elf-shell-profile-open.md)
- [Step 4 bounded static-process system-profile metadata](step-4-bounded-static-elf-shell-profile-fstat.md)
- [Step 4 bounded static-process system-profile EOF](step-4-bounded-static-elf-shell-profile-read.md)
- [Step 4 bounded static-process system-profile close](step-4-bounded-static-elf-shell-profile-close.md)
- [Step 4 bounded static-process root prompt](step-4-bounded-static-elf-shell-prompt.md)
- [Step 4 bounded static-process shell input refill](step-4-bounded-static-elf-shell-refill-input.md)
- [Step 4 bounded static-process shell `pwd`](step-4-bounded-static-elf-shell-pwd-command.md)
- [Step 4 bounded static-process shell root `cd`](step-4-bounded-static-elf-shell-cd-root-command.md)
- [Step 4 bounded static-process root-directory test](step-4-bounded-static-elf-shell-root-directory-test.md)
- [Step 4 bounded static-process root-directory condition](step-4-bounded-static-elf-shell-root-directory-condition.md)
- [Step 4 bounded static-process missing-directory condition](step-4-bounded-static-elf-shell-missing-directory-condition.md)
- [Step 4 bounded static-process root-glob enumeration](step-4-bounded-static-elf-shell-root-glob-enumeration.md)
- [Step 4 bounded static-process named-root glob match](step-4-bounded-static-elf-shell-named-root-glob-match.md)
- [Step 4 bounded static-process named-root directory condition](step-4-bounded-static-elf-shell-named-root-directory-condition.md)
- [Step 4 bounded static-process empty-bin glob enumeration](step-4-bounded-static-elf-shell-empty-bin-glob-enumeration.md)
- [Step 4 bounded static-process bin-busybox glob match](step-4-bounded-static-elf-shell-bin-busybox-glob-match.md)
- [Step 4 bounded static-process bin-busybox file condition](step-4-bounded-static-elf-shell-bin-busybox-file-condition.md)
- [Step 4 bounded static-process bin-busybox executable condition](step-4-bounded-static-elf-shell-bin-busybox-executable-condition.md)
- [Step 4 bounded static-process bin-busybox nonempty condition](step-4-bounded-static-elf-shell-bin-busybox-nonempty-condition.md)
- [Step 4 bounded static ELF leaf publication](step-4-bounded-static-elf-leaf-publication.md)
- [Step 4 bounded static ELF payload zeroing](step-4-bounded-static-elf-payload-zeroing.md)
- [Step 4 supplied static ELF artifact](step-4-supplied-static-elf-artifact.md)
- [Step 4 static ELF boot-resource transport](step-4-static-elf-boot-resource.md)
- [Step 4 bounded ELF identity and program-header facts](step-4-bounded-elf-identity.md)
- [Step 4 provider-neutral initial boot resource](step-4-initial-boot-resource.md)
- [Step 4 bounded external ELF load](step-4-bounded-external-elf-load.md)
- [Step 4 external ELF payload authority](step-4-external-elf-payload-authority.md)
- [Step 4 bounded external data and BSS](step-4-bounded-external-data-bss.md)
- [Step 4 runtime-derived executable extent](step-4-runtime-derived-executable-extent.md)
- [Step 4 runtime-derived data and BSS extent](step-4-runtime-derived-data-extent.md)
- [Step 4 runtime-derived ELF entry](step-4-runtime-derived-entry.md)
- [Step 4 published initial user image](step-4-published-initial-user-image.md)
- [Step 4 supplied initial user image](step-4-supplied-initial-user-image.md)
- [Step 4 bounded BusyBox `true` image replacement](step-4-bounded-static-elf-shell-busybox-true-execve.md)
- [Step 4 reusable bounded static-process execution](step-4-reusable-static-process-execution.md)
- [Step 4 reusable static-process file descriptions and signal setup](step-4-reusable-static-file-descriptions.md)
- [Step 4 reusable read-only namespace, realtime and root observations](step-4-reusable-readonly-namespace.md)
- [Step 4 caller-owned exec environments and startup payload isolation](step-4-runtime-environments.md)
- [Step 4 successive static image replacements](step-4-repeated-static-exec.md)
- [Step 4 completed deadline notification admission](step-4-deadline-entry-filter.md)

- [Step 4 reusable prepared-process and system observations](step-4-reusable-process-observations.md)
- [Step 4 immutable boot-root open access and interactive serial prompts](step-4-readonly-open-access.md)
- [Step 4 recoverable unknown static-process syscalls](step-4-static-syscall-fallback.md)
- [Step 4 prepared-process monotonic time and relative sleep](step-4-static-process-time.md)
- [Step 4 ordinary finite kernel policy library](step-4-kernel-policy-library.md)
- [Step 4 owned numeric kernel runtime](step-4-owned-numeric-runtime.md)
- [Step 4 independently owned static child processes](step-4-static-process-children.md)
- [Step 4 resumable parent and child](step-4-resumable-static-process-pair.md)
- [Step 4 anonymous pipes and blocked byte transfers](step-4-static-process-pipes.md)
- [Step 4 ordinary imported source modules](step-4-freestanding-source-modules.md)
- [Step 4 structured immutable numeric modules](step-4-freestanding-numeric-records.md)
- [Generated inventory coverage](inventory/coverage.md)
- [Kernel design set](design/README.md)
- [Open decision register](design/decision-register.md)
- [Traceability](traceability.md)

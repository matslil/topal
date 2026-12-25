# Owned user-memory model

The [historical archives](../../README.md#qualification-artifacts)
are external inputs. A missing snapshot leaves its verification open.
Keep the safety pause in the [diagnostic handoff](../../step-4-status.md#diagnostic-handoff)
in force independently of archive availability.

The [double-fault snapshot reader](boot_domain_double_view.py) checks the
[TK-DEC-319](../../design/double-fault-native-qualification.md) pool transition
using immutable inputs. Run its six synthetic cases from the repository root.

```sh
rtk proxy python3 -B linux-kernel/tools/user-memory/test_boot_domain_double_view.py -v
```

They cover spare capacity, inventory, mailbox identity, the original descriptors
and the complete diagnostic view. They provide no native execution evidence.

The [publication reader](boot_domain_double_terminal.py) checks the saved
double-fault and peer records against their retained frames, local inputs and
the original clock budget. Run the synthetic publication cases separately.

```sh
rtk proxy python3 -B linux-kernel/tools/user-memory/test_boot_domain_double_terminal.py -v
```

For each record input, supply the observed frame and thirteen context words
alongside the full saved pool. Keep the two pre-ack observations and the final
coordinator observation in capture order. Bind CPU identities, layout, USER
controls and the pre-fault journal independently. A passing comparison gives
no authority to claim hardware delivery, owner validity or halt.

Run the [ordinary array check](check_double_view_predicates.py) on an x86-64
Linux host with LLVM 22 and a C11 compiler.

```sh
rtk scripts/run_bounded.py --memory-limit 256M -- python3 -B linux-kernel/tools/user-memory/check_double_view_predicates.py
```

The [array fixture](double_view_arrays.c) supplies the pool and vector data.
It checks the order and bounds of reads and writes, compares the whole pool,
flips every bit of the view individually and checks the failed requirement
for an inconsistent source gate. The terminal handler and the original
snapshot verification are stubs. The runner prints the new cache directory.
Its `qualification.json` records the inputs, generated files, commands and
memory accounting. A missing native compiler build or VM run remains open.

The [retained-frame native matrix](../../step-4-retained-native.md) uses the
[runner](run_boot_domain_retained_native.py), [reader](boot_domain_retained_native.py)
and [observer](../../labs/qemu/x86_64/boot_domain_retained_native_observer.py)
to exercise four actual same-IST failures with an unchanged lower retained
region. The snapshot host check binds exact selected function bytes/references.
Unstarted coordinator, actual completion and separate halt remain distinct;
public initialization and the early asynchronous copy window remain unqualified.

The [double-fault component](../../step-4-double-fault-component.md) has a
[bounded check/replay runner](run_double_fault_component.py). `check` builds and
decodes an unselected guest diagnostic, checks all derived AP IDT bytes and
requires link refusal; it never executes the privileged probe. `replay` checks
14 preceding actual VM captures with their current readers and exact saved
controls. Neither mode builds a new image or launches a new VM; complete owned
table/current-context/terminal integration must precede native execution.

The same runner checks the [TK-DEC-319 compiler objects](../../../src/topal-compiler/src/systems_boot_domain_double_native.rs).
Use fresh output directories below `linux-kernel/.cache/x86_64`. Both modes
require the recorded predecessor artifacts in the local lab cache.

```sh
rtk scripts/run_bounded.py --memory-limit 1455M -- python3 -B linux-kernel/tools/user-memory/run_double_fault_component.py check linux-kernel/.cache/x86_64/double-view-check-next
rtk scripts/run_bounded.py --memory-limit 1043M -- python3 -B linux-kernel/tools/user-memory/run_double_fault_component.py replay linux-kernel/.cache/x86_64/double-view-replay-next
```

Compare the two `qualification.json` files for unchanged input hashes. The
component report records the distinct constructor, runtime and adapter objects,
the original probe and retained vectors, and the combined stack bound. Check
the list of ignored tests before making any claim about fresh guest execution.

The [retained-entry component](../../step-4-retained-entry-component.md) uses
[a bounded runner](run_retained_entry_component.py) for exact entry-object checks,
ordinary host copy/rejection and preceding-image preservation. It launches no VM,
executes no privileged host instruction and keeps the new image role refused.
Hardware entry, stack transfer, same-IST nesting and the early asynchronous copy
window require separate qualification before activation.

The [record-publication matrix](../../step-4-record-reentry.md) uses the
[runner](run_boot_domain_record_reentry.py), [reader](boot_domain_record_reentry.py)
and [observer](../../labs/qemu/x86_64/boot_domain_record_reentry_observer.py) to bind
empty, partial and complete peer records before acknowledgment. Separate original
NMI and nested-context evidence preserves pending membership through wait failure.
The matrix grants no public initialization or broader reentry qualification.

The [post-ack reentry stage](../../step-4-terminal-reentry.md) uses the
[runner](run_boot_domain_terminal_reentry.py),
[reader](boot_domain_terminal_reentry.py) and
[read-only observer](../../labs/qemu/x86_64/boot_domain_terminal_reentry_observer.py)
to bind actual nested rejection on a distinct owned stack while retaining first
records, acknowledgment and the complete NMI stack. Its selected native evidence
does not qualify broader reentry or public initialization.

The [four-case native stage](../../step-4-returned-native.md) uses the
[candidate runner](run_boot_domain_returned_native.py),
[independent reader](boot_domain_returned_native.py) and
[read-only observer](../../labs/qemu/x86_64/boot_domain_returned_native_observer.py)
to distinguish healthy retirement, actual returned local admission, early
provider-cleanup rejection and expired failed-effect rejection. Candidate
execution and selected qualification grant no public initialization authority.

The [returned terminal component](../../step-4-returned-terminal-component.md)
uses its [bounded runner](run_returned_terminal_component.py) and ordinary
[host harness](returned_terminal_component.c) to check actual compiled control
flow under explicit view/owner/CPU/route assumptions. Nineteen host cases and
three executed source-built controls verify rejection and record-before-ack
ordering separately from privileged execution. No image or native purpose is
activated by that component-only stage; the later native stage above supplies
the four-case evidence.

The [one-shot phase-selection stage](../../step-4-phase-selection.md) uses its
[runner](run_boot_domain_phase_selection.py), [reader](boot_domain_phase_selection.py)
and [observer](../../labs/qemu/x86_64/boot_domain_phase_selection_observer.py)
to bind two complete actual view/producer checks, one 4-to-6 selection and
repeated-attempt rejection. Old readers retain phase-4 expectations by default;
the distinct new guard validates the explicit selected-phase schedule. Selection
grants no terminal admission or acknowledgment.

The [native normalized-view stage](../../step-4-normalized-view-native.md)
uses its [runner](run_boot_domain_normalized_view.py),
[reader](boot_domain_normalized_view.py) and
[observer](../../labs/qemu/x86_64/boot_domain_normalized_view_observer.py)
to bind actual local validation and its returned result, unchanged-handler
rejection and separate hardware halt. Distinct schema/role guards retain older
refusal; shared checks reproduce the preceding captured summary and controls.
Successful view validation grants no phase or terminal admission.

The [normalized returned-view component](../../step-4-returned-view-component.md)
uses its [bounded component runner](run_returned_view_component.py) to bind
compiled call/reference closure, 32 ordinary host snapshot verdicts, complete
stack accounting and fresh predecessor byte preservation. That component-only
stage selects no image and launches no VM; the subsequent native stage supplies
selected entry and consumption evidence. Terminal activation remains gated.

The [interrupted-root entry stage](../../step-4-entry-anchor.md) uses its
[reader](boot_domain_entry_anchor.py), [runner](run_boot_domain_entry_anchor.py)
and [observer](../../labs/qemu/x86_64/boot_domain_entry_anchor_observer.py)
to qualify explicit raw argument preservation through actual exception entry,
selected BSP gate preservation and unchanged-handler rejection. The value grants
no ownership or returned terminal admission; saved/static controls stay separate.

The [experimental writer stage](../../step-4-returned-writers.md) uses its
[reader](boot_domain_returned_writers.py), [runner](run_boot_domain_returned_writers.py)
and [observer](../../labs/qemu/x86_64/boot_domain_returned_writers_observer.py)
to qualify exact private callback ordering, complete owned-root views and
expired-candidate rejection after a failed restoration call. Its separate schema
preserves old guards. Returned terminal admission remains gated.

The [inactive invocation-content stage](../../step-4-returned-record-content.md)
uses its [reader](boot_domain_returned_content.py),
[runner](run_boot_domain_returned_content.py) and
[read-only observer](../../labs/qemu/x86_64/boot_domain_returned_content_observer.py)
to qualify initial inactive content and complete ordinary retirement. Its exact
new schema preserves earlier guards. Invocation activation and later-root access
remain separate. The preceding [native rejection stage](../../step-4-returned-record-rejection.md)
qualifies selected adopter misuse with separate post-detach halt evidence.

The [returned-record adoption stage](../../step-4-returned-record-adoption.md)
uses its [reader](boot_domain_returned_adoption.py),
[preflight/native runner](run_boot_domain_returned_adoption.py) and
[read-only observer](../../labs/qemu/x86_64/boot_domain_returned_adoption_observer.py)
to bind one initial inactive-header adoption and ordinary retained execution.
The exact new fixture schema leaves earlier guards intact. Thirteen saved-record
controls do not substitute for unrun native rejection or returned-phase cases.

The [inactive returned-storage stage](../../step-4-returned-provider-inactive-storage.md)
uses an [independent reader](boot_domain_returned_resource.py) and
[runner](run_boot_domain_returned_resource.py) to bind the original/marked source
allocation, final ELF extent and initial boot bytes. Twenty in-memory controls
separate structural/descriptor rejection from digest checks. This grants no
live ownership, current mapping, writer or returned-phase admission.

The [returned-phase model stage](../../step-4-returned-provider-phase-model.md)
uses its [model](boot_domain_returned_phase.py),
[transition tests](test_boot_domain_returned_phase.py),
[historical x86 decoder](boot_domain_returned_producer.py) and
[runner](run_boot_domain_returned_phase.py) to distinguish return/admission/frame
retirement from internal completion, and expiration from a later effect's result.
Assumed model contracts and decoded instructions grant no live authority. The
private phase resource and native returned-purpose qualification remain pending.

The [provider-failure stage](../../step-4-boot-domain-provider-fatal.md) uses
its [runner](run_boot_domain_provider.py) for five selected native profiles and
the full predecessor cohort. The [producer decoder](boot_domain_process_producer.py),
[context/owner reader](boot_domain_provider_context.py),
[native replay](boot_domain_provider_native.py) and
[saved-record controls](boot_domain_provider_controls.py) bind actual phase,
compiled entry, privileged stack, complete owners and terminal evidence.
Early unready membership and actual rejected context remain pending; hardware
HLT is checked separately. Public initialization and remaining kernel acceptance
obligations stay open.

The [checked source-operation stage](../../step-4-boot-participant-source-lowering.md)
uses its [runner](run_boot_participant_source_lowering.py) to exercise actual
initialization and immediate lifetime consumption in an explicit qualification
fixture. The [source/call reader](boot_participant_source_lowering.py) binds
checked inputs, emitted root calls and saved native return sites; altered-record
controls remain separate. [Terminal ordering models](test_boot_domain_terminal_progress.py)
require actual pre-ack entries, immutable contexts and monotonic target-local
acknowledgment, without requiring a fixed number of debugger stops. Full compiler
VM integrations are separate from the sixteen explicitly selected protocols.
Public initialization and remaining kernel acceptance obligations stay open.

The [native current-context stage](../../step-4-boot-domain-context.md) binds
the handler's captured state to independent hardware observations with its
[capture reader](boot_domain_context.py) and [reader tests](test_boot_domain_context.py).
The [rejection reader](boot_domain_context_rejection.py) separately checks a real
AP fault and later NMI under an unqualified root. Pending membership stays explicit
even after hardware HLT. Source-owner validation preserves every original check;
the stage grants no public initialization, restoration or reclamation authority.
Explicit included-module formatting and four build-only reconstructions bind
the final sources to the same guest binaries used by the frozen VM tests.

The [retained-domain failure stage](../../step-4-boot-domain-failure.md)
checks healthy continuation and real kernel faults during kernel and USER
execution. Its [runner](run_boot_domain_failure.py), [portable protocol](boot_domain_failure.py)
and [independent replay](readback_boot_domain.py) distinguish request, delivery,
actual terminal entry and post-detach hardware halt. The source-built USER probe
uses its owned stack mapping; pinned application binaries remain unchanged.
Fifty-seven altered saved records are rejected separately from native evidence.
Public initialization and remaining fatal/asynchronous/protection obligations
remain acceptance blockers.

The [private continuation stage](../../step-4-boot-participant-continuation.md)
integrates actual CPU entry with ordinary application execution and retained
armed-domain validation. Its [runner](run_participant_continuation.py),
[byte oracle](participant_continuation.py) and
[offline replay](readback_participant_continuation.py) bind both real caller
returns and 40 complete retained-domain snapshots, rejecting 67 new altered
records. Explicit monitor CPU selection binds monitor and debugger registers.
Public initialization and unqualified asynchronous/fatal/protection obligations
remain separate acceptance blockers.

The [terminal entry stage](../../step-4-boot-participant-entry.md) observes
actual CPU entry, ordered acknowledgment, retained timeout and rejected late
publication in the authorized VM. The [runner](run_participant_entry.py),
[byte oracle](participant_entry.py) and [offline replay](readback_participant_entry.py)
bind complete code, actual mode/memory-type state and all retained owners. They
distinguish native failure evidence from altered saved records and preserve
public source refusal and unrun asynchronous/protection acceptance blockers.

The [participant-backing stage](../../step-4-boot-participant-backing.md) extends
the arrival model with separately whole supporting-root owners and validates
native static entry support. The [runner](run_participant_backing.py) executes
both new and preceding VM protocols. The [byte reader](participant_backing.py),
[counterexamples](test_participant_backing.py) and
[offline replay](readback_participant_backing.py) bind all root/slot bytes,
actual image symbols and retained membership without granting entry authority.

The [startup-storage stage](../../step-4-boot-startup-storage.md) binds actual
loaded setup bytes, whole RAM provenance, exclusions and lifetime to a private
boot owner. The [bounded runner](run_boot_startup_storage.py) exercises native
claim/probe/restore and ordinary continuation. The [byte oracle](boot_startup_storage.py),
[model controls](test_boot_startup_storage.py) and
[offline reader](readback_boot_startup_storage.py) distinguish real VM evidence
from altered saved records. They grant no CPU-startup or protection authority.

The [boot-participant source stage](../../step-4-boot-participant-source.md)
connects explicit source initialization and a typed provider entry to affine
semantic retention and native refusal boundaries. Its
[bounded runner](run_boot_participant_source.py) validates source/model/compiler
checks and an unchanged legacy image rebuild, with no VM or CPU startup.

The [boot-participant arrival stage](../../step-4-boot-participant-arrival.md)
adds [an explicit session/entry model](boot_participants.py), independent
event-order oracles and whole-owner failure controls in
[test_boot_participants.py](test_boot_participants.py). The bounded
[runner](run_boot_participants.py) executes both memory-model suites and records
input hashes and resource use. The model supplies no native arrival, protected
context or reclamation authority.

The [inactive table-construction stage](../../step-4-inactive-image-table-construction.md)
uses `run_image_backing.py --tables` to validate actual image-bound bootstrap/
process tables, their separately owned zero low USER leaf, whole erase/release,
ordinary application completion and the prior backing-only native protocol.
The [independent byte oracle](inactive_image_tables.py) and
[offline reader](readback_image_tables.py) check all native table bytes and
22 altered-record/rehash controls. No new bank is activated.

The [inactive image-backing stage](../../step-4-image-backing-preparation.md)
uses source-bound whole owners to prepare and discard two final-image-sized
banks. Its [bounded driver](run_image_backing.py) checks frontend/model/backend
protocols, complete image reconstruction, four read-only native snapshots,
ordinary application completion and the original-profile rebuild. The
[offline reader](readback_image_backing.py) verifies captured bytes, ownership,
controls and final bootstrap root, including twelve altered-record controls.
No prepared bank becomes an active protected hierarchy.

The [whole-root backing stage](../../step-4-root-backing-owners.md) adds compiler
allocation purposes, the separately retained bootstrap owner and fresh-image
requirements comparison. `run_hierarchy_backing.py --profile root-owners`
validates that path while preserving the existing native USER-table geometry.

The [provider-selected hierarchy stage](../../step-4-provider-hierarchy-backing.md)
adds a purpose-specific source/IR request resolved by the current x86 provider
to its existing five-page backing. `run_hierarchy_backing.py` checks source and
model refusals, native root/owner equivalence and ordinary serial-only guest
execution. Image-derived extra backing and effective protection remain open.

The [inactive table-data component](../../step-4-inactive-image-tables.md)
adds private bank geometry, a closed LLVM initializer, independent byte oracles
and a source-built ordinary guest program. Its
[bounded driver](run_image_table_data.py) runs seven static cases, one serial-only
VM case, existing compiler/model checks and an unchanged-profile rebuild.
Initializer output remains application data; no active table authority or
kernel image protection is granted.

The [compiler image-layout component](../../step-4-compiler-image-layout.md)
rebuilds complete source/native inputs before deriving image roles and additional
x86 leaf storage. Its bounded compiler/model matrix is available through
[run_compiler_image_layout.py](run_compiler_image_layout.py). It executes no
guest or generated host code and does not activate image protection.

The [closed private image stage](../../step-4-closed-private-image.md)
uses the same strict reconstruction for the expanded private process-MM image,
preserving original audit objects and linking separate marked copies.
[run_closed_private_image.py](run_closed_private_image.py) combines selected
compiler/static/model checks with ordinary child exec, all 51 unchanged pinned
BusyBox workloads and independent saved-record readers. It requires an explicit
pinned application path and the normal no-swap bounded wrapper. It does not
activate native image protection or qualify production publication.

This independent model exercises `TOPAL-SYSTEMS-USER-EXTENT-001` and the
[design](../../design/owned-user-extents.md). Its immutable inputs describe
already established table, backing and entry observations. Constructing those
Python objects does not create kernel authority. No user buffer is read or
written. Native ownership, all actual syscall callers, source/native/boot
publication and production execution remain separate stages.

From the repository root:

```sh
scripts/run_bounded.py -- python3 -m unittest discover -s linux-kernel/tools/user-memory -v
```

The cases cover complete checked words, no-touch empty ranges, noncanonical and
overflowing candidates, arbitrary mapped virtual placements, a 400-page extent,
all 8192 combinations of direction and four-level P/RW/US grants, holes at every
level and in the middle, page/directory/PDPT/PML4 crossings, independent owner
write rights, foreign/stale/unpinned/aliased owners, unsupported entry/mode
formats, hardware A/D and NX, and immutable snapshots. Read traces prove that a
foreign next-table candidate is not fetched in the model. Broken trusted owner
or entry invariants raise a distinct invariant failure rather than becoming a
normal pointer miss or successful transfer.

## Conditional linked callee inspection

[inspect_callee_graph.py](inspect_callee_graph.py) reads `kernel.elf`,
`process-access-inventory.json` and `callback-bindings.json` from a build folder,
plus complete LLVM/GNU listings. Use LLVM `-d -z --x86-asm-syntax=intel` and GNU
`-d -z -w -Mintel --insn-width=16` output for the same kernel. An optional
`--recovery ADDRESS LLVM_WINDOW GNU_WINDOW` binds a 128-byte targeted window;
the final fifteen bytes remain unapplied to avoid stop-truncated prefix rows.

```sh
rtk scripts/run_bounded.py -- python3 -B linux-kernel/tools/user-memory/inspect_callee_graph.py BUILD LLVM_LOG GNU_LOG OUTPUT
```

[callee_control.py](callee_control.py) checks complete bytes/control classes,
encoded direct destinations, selected guarded jump-table patterns and bypasses.
Callback targets are checked against the actual linked root call, argument
pushes and registration slices. The reader preserves ambiguous local symbol
identities by address. Inconsistent byte/control witnesses reject; unsupported
starts/calls remain explicit frontiers. Passing means a consistent saved-code report;
`selected_edge_set_closed` remains conditional on its declared entry, callback,
code/table/stack-stability and call-return assumptions. The report retains
`qualification_complete=false`; it grants no memory, entry or cleanup authority.

[test_callee_control.py](test_callee_control.py) supplies sixteen host-only
counterexample tests. The [closed archive](results/stage-3-callee-graph/report.json)
and [review](results/stage-3-callee-graph-review.json) bind 71,457 reached
instructions, 842 function symbol identities, six callback sites and six tables
with 98 entries. Full suites contain 219 user-memory and 82 process-memory
models. Frozen replay reproduces the graph/models and the retained original
recovery-reader failure; it runs no VM, decoder process or compiler build.
The earlier full compiler receipt is identified over unchanged inputs, not rerun.

Offsets 88,215/94,687 remain native coverage gaps. Absence from this graph is not
global unreachability, and presence is not path feasibility. Complete runtime
entries, effects, mutation/lifetime/return/ownership, production and full Linux
qualification remain separate blockers.

## Saved boot and initial interrupt entries

[inspect_boot_entries.py](inspect_boot_entries.py) and
[boot_layout.py](boot_layout.py) bind the private saved `bzImage` to its actual
ELF load segments, zero BSS, protected-to-long transition, GDT, IDT descriptor,
four installed gates and initial paging bytes. They accept only the selected
layout and run no guest. The component image has no production boot-provenance
record; these structural checks do not manufacture one.

```sh
rtk scripts/run_bounded.py -- python3 -B linux-kernel/tools/user-memory/inspect_boot_entries.py BUILD/kernel.elf BUILD/bzImage OUTPUT
```

Pass `--boot-image BUILD/bzImage` to the callee inspector to rederive the linked
boot handoff and four initial IDT targets as additional roots. They are checked
from actual image/ELF bytes, rather than trusted from a JSON target list. The
[composable evidence archive](results/stage-3-boot-entries/report.json) and
[review](results/stage-3-boot-entries-review.json) retain 206,533 instructions,
1,230,917 bytes, 995 function identities and nineteen declared roots. The same
six guarded tables and 98 entries remain conditional on the earlier assumptions.
The two pinned predecessor archives are explicit replay dependencies.

[run_boot_entry_stage.py](run_boot_entry_stage.py) restores those pinned native
and decoder inputs and runs fresh readback, thirteen offline image corruption
controls, 229 user-memory models and 82 process-memory models. It writes under
the kernel cache and requires the normal bounded cgroup. It invokes no VM,
compiler or disassembler. Ten new structure counterexample tests live in
[test_boot_layout.py](test_boot_layout.py).

```sh
rtk scripts/run_bounded.py -- python3 -B linux-kernel/tools/user-memory/run_boot_entry_stage.py linux-kernel/.cache/x86_64/NEW_OUTPUT
```

The saved pre-correction header advertises `XLF_KERNEL_64`, whose independent entry is at
payload offset `0x200`. That location instead starts 3,584 zero bytes. It is
distinct from the internal transition destination at offset `0x40`. This is a
boot-interface defect to repair; the reader does not qualify that route.
The [Linux boot protocol](https://docs.kernel.org/arch/x86/boot.html)
defines the separate entry; the [Intel SDM, Volume 3A](https://cdrdv2.intel.com/v1/dl/getContent/671190),
section 7.14.1 and Figure 7-8, define the sixteen-byte gates and target fields.

Initial supervisor writable identity mappings do not prove runtime W^X,
ownership or lifetime. The 252 zero IDT slots do not prove those events excluded
or safely handled. Real-mode/loader/CPU prerequisites, complete handler effects,
TSS/stack switching, runtime entry/mutation, AP/DMA and production reconstruction
remain open. Decoder disagreement 45,861,106 is outside this graph. The subsequent
[calendar-data audit](results/stage-3-calendar-data.md) identifies its data/consumer
context while retaining the differing listings and alternate-entry obligations.
Native helper gaps 88,215/94,687 and 89/91 coverage are unchanged.

## Boot-header advertisement correction

Adapter revision **154** clears that unsupported entry flag. Its implemented
setup/protected route still enters the same x86-64 kernel. This follows
`TOPAL-SYSTEMS-ARTIFACT-001`, `TOPAL-COMP-SYSTEMS-ARTIFACT-001` and
`LK-X64-BOOT-001`; it does not implement the separate 64-bit loader route.

The [correction archive](results/stage-3-boot-header-correction/report.json) and
[review](results/stage-3-boot-header-correction-review.json) retain one fresh
source-built process-MM Q35 regression, two targeted compiler tests, 230
user-memory tests, 82 process-memory tests and the workspace/ABI/format/size
checks. The 743 watched inputs stay stable. The kernel remains byte-identical
(`b8212e5e...`); the entire 45,243,376-byte image changes only at file offset
`0x236`, from one to zero. Saved readback and frozen replay check the actual
owner/publication history and reproduce the corrected boot report.

The initial full compiler run was intentionally stopped after review identified
legacy debugger-injected inconsistent kernel-state cases in
[systems_frame_memory_tests.rs](../../../src/topal-compiler/src/systems_frame_memory_tests.rs)
and its fault inspector. Its exact driver, partial results and pre-stop counters
are retained. This was a validation-selection correction, with no AI safeguard
notice; the reach of individual injected cases before stopping is unestablished.
The full suite is **incomplete**, not passed. The selected native regression
uses ordinary source-built syscalls and read-only state observation. Model-level
counterexamples and that regression do not discharge all remaining native fatal,
exception or inconsistent-state obligations. Future qualification must account
for those gaps explicitly.

The native component still has no production boot-provenance record. Its
nonfatal GDB `.debug_names` warning is retained; this stage grants no new debug
format qualification. Separate loader support, complete entries/effects/lifetime,
production reconstruction and full Linux acceptance remain open.

## Saved gateway admission model

[gateway_contract.py](gateway_contract.py) defines an independent predicate for
the selected `brk`, exec-reset and process-completion pre-invocation checks.
[gateway_machine.py](gateway_machine.py) interprets a strict subset of the
actual saved gateway bytes in Python. Unsupported instructions, inaccessible
model words and unexpected control flow raise a coverage gap. It models only
CF/ZF and IF/DF observations; the temporary flags word is a projection, not an
exact native stack observation. No machine code or guest runs.

[inspect_gateway_admission.py](inspect_gateway_admission.py) binds the gateway,
allocated data symbols, actual relative call/return sites, refusal marker and
pre-save boundary to the ELF before comparing those independent descriptions.
The report always retains `qualification_complete=false`. Source dictionaries
and numeric matches create no owner, caller or entry authority.

```sh
rtk scripts/run_bounded.py -- python3 -B linux-kernel/tools/user-memory/inspect_gateway_admission.py KERNEL_ELF OUTPUT
```

The [composable archive](results/stage-3-gateway-admission/report.json) and
[review](results/stage-3-gateway-admission-review.json) retain **5,126 cases per
kernel**, across the current process-MM kernel and three retained predecessors:
**20,504 interpretations**, with 1,173 reaching the modeled admission boundary
and 3,953 the refusal marker in each kernel. Thirty-six Python-only weakened-
guard controls are detected. Eighteen new counterexample tests bring the full
suites to **248 user-memory** and **82 process-memory** tests. Frozen replay
reproduces the four reports, controls, retained inventory and both suites.
The pinned boot-header-correction archive is an explicit source dependency.

Read-only inspection also establishes that the interrupted compiler run had
completed all twelve diagnostic modes on each of three predecessor kernels:
27 pre-entry refusals, six post-write fatal cases and three ordinary exhaustion
cases. The three corresponding individual Rust tests have `... ok` lines in
the retained partial log. Earlier reporting left their reach unestablished;
the newly inventoried files resolve that uncertainty. These are original
producer assertions. Complete CPU inputs and every before/after byte were not
retained, so this is not independent replay of all native semantics or fresh
execution on the current kernel. The full compiler command remains interrupted.

No legacy test, kernel check or production gate is removed. Actual ownership,
fresh nonwrapping entry generation, caller origin, hardware/mapping/lifetime,
asynchronous behavior, other gateway operation classes and post-admission fatal
effects remain separate obligations. Interpreter arithmetic/conditions follow
the [Intel SDM](https://www.intel.com/content/www/us/en/developer/articles/technical/intel-sdm.html),
Volume 2A (CMP/Jcc and encoding) and Volume 2B (MOV/RDMSR/PUSHFQ). This model is
an x86 adapter observation, not a portable language rule or activation authority.

## Separated calendar data

[inspect_calendar_placement.py](inspect_calendar_placement.py) checks independent
Gregorian object/linked bytes, read-only ELF sections and loads, exact process
layout transformation and all external bindings. Its four byte-model tests
reject unplanned changes without executing altered bytes.

The [placement report](results/stage-3-calendar-placement.md) binds provider
revision 235 to fresh child exec and the complete 51-workload pinned corpus,
341 models, selected compiler checks and exact frozen source/data replay.
It also preserves fresh decoder agreement, current-corpus 66/91 helper-entry
coverage and actual writable supervisor mapping samples with unresolved final
root coverage. It grants no hardware-protection or production qualification.

```sh
rtk scripts/run_bounded.py -- python3 -B linux-kernel/tools/user-memory/run_calendar_placement.py linux-kernel/.cache/x86_64/NEW_PLACEMENT_OUTPUT
```

This native driver currently uses the preceding local
`process-mm-applications-corpus/run.json` cache to locate the pinned image.
The report's retained frozen replay works from committed archives without that
original cache. This driver is not a cold production-reconstruction path.

## Kernel-image protection model

The [kernel-image protection model stage](../../step-4-kernel-image-protection.md)
uses [kernel_image_plan.py](kernel_image_plan.py) for supplied physical role
partitioning, necessary subdivision and primary/alias compatibility. Twelve
counterexample tests include 256 small role/hole patterns. Model values create
no native owner or protected context; entry binding, complete root discovery,
hardware mode, publication and lifetime remain native obligations.

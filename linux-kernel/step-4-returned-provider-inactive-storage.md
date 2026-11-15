# Inactive returned-provider storage

`TK-DEC-303` and `TOPAL-SYSTEMS-BOOT-DOMAIN-RETURNED-PHASE-001` now have a
separately selected storage component for later phase implementation. This
implements the inactive-storage portion of the [approved design](design/returned-provider-phase.md),
`TOPAL-REQ-SYSTEMS-KERNEL-IMAGE-001` and `TOPAL-COMP-SYSTEMS-KERNEL-IMAGE-001`.

The private compiler fixture declares a separate 256-byte, 64-byte-aligned,
zero-initialized image object with 32 words of capacity. It preserves all mailbox
words and immutable continuation snapshots. The existing support mechanism gains
whole-region range/RAM and initial-zero checks for this explicit selection.
Those emitted checks have not been executed in a VM in this stage.

The construction descriptor binds the actual marked linker input, its section
contribution and endpoint markers, final data symbol, writable/non-executable
load, mutable image role, kernel reservation and disjoint data extent. It does
not grant live ownership. Storage capacity is distinct from a phase content ABI:
no phase initialization, allowed writer, caller activation/expiration, current
mapping qualification or new returned-provider entry purpose is implemented.

## Validation

A fresh complete source/object/link/boot-image reconstruction passes. The selected
region starts at **46209920**, occupies **256 bytes**,
and is wholly inside the retained kernel reservation. The
[independent reader](tools/user-memory/boot_domain_returned_resource.py) parses
the actual original and marked objects and final ELF, checks allocation endpoints,
all overlapping loads/data objects/image roles, and reads all 256 initial bytes
from the materialized boot image. All are zero. This is packaging evidence,
not a live memory or hardware-translation observation.

The reader rejects **20 controls**: 18 structural/descriptor alterations with
coherently refreshed artifact hashes, plus two separate digest mismatches.
Controls alter only in-memory copies of generated artifacts and metadata; they
do not patch applications, modify guest files or execute negative VM cases.

A separately reconstructed preceding Healthy provider profile preserves both
the published kernel and boot image byte-for-byte. Its identities are checked
through the committed preceding receipt and recorded build artifacts. Other
native profiles retain their historical qualification; they are not rebuilt or
rerun by this stage.

The [runner](tools/user-memory/run_boot_domain_returned_resource.py) passes
**20 selected compiler tests**, **387 USER-memory tests** and
**83 process-memory tests**, non-test compiler checking, formatting, Rust file
size and whitespace checks. The compiler selections cover domain/context/ABI,
backing, provider refusal and source ordering. The 470 model/reader tests include
the existing fifteen returned-phase ordering tests. Ignored native cases remain
unrun. This is selected validation, not a fresh full-workspace or full-compiler
test result.

The construction took **360.78 seconds**; the subsequent
validation took **24.47 seconds** over **918 unchanged inputs**.
Construction peak/limit was **1913208832/1913208832 bytes**;
validation peak/limit was **182562816/1895170048 bytes**.
Both used the bounded wrapper with swap disabled and zero OOM events or kills.
No limit override was used. Resource counters and exact command,
artifact, source and reporting bindings are retained in the
[receipt](tools/user-memory/results/stage-4-returned-provider-inactive-storage.json).
New VM runs: **zero**. Runtime qualification and public initialization: **false**.

Earlier component checks failed on the pinned object API pattern and an invalid
test-only layout. Early complete constructions failed because the descriptor
used the pre-link object/unsuffixed marker and then the untransformed section
name. Their failed records, logs and pre-repair source snapshots remain bound
separately. These were compiler/validator defects; no claim about an AI safeguard
follows from them. A successful development construction and reader check preceded
the final formatted-source construction and frozen validation.

The first final-validation attempt stopped on a historical artifact reader's
incorrect expectation of a path field. Its failed record and exact previous
runner are retained. Only that observer runner changed after the successful
construction: the receipt binds its old and new hashes separately. The recorded
Cargo construction does not execute this Python runner. Every compiler and other
construction input remains unchanged; the corrected validation is freshly run.
The second attempt passed the functional checks but its default Git whitespace
check rejected the space indentation emitted by Rustfmt because of a local
tabs-only Git setting. The final command explicitly checks trailing whitespace,
blank EOF and spaces before tabs, consistently with the preceding stage and
repository formatting. No host Git configuration is changed. Both failed
validation attempts and pre-repair runner versions remain separate evidence.

Reproduce construction through the ignored compiler test
`systems_boot_image::domain_failure::returned_resource::tests::returned_resource_final_image_binds_declared_storage_without_phase_activation`
using the bounded wrapper and `cargo test -p topal-compiler --lib --locked -j1 TEST -- --ignored --exact --test-threads=1 --nocapture`.
The recorded construction driver captures the selected and predecessor builds,
logs and frozen inputs. Then run
`rtk scripts/run_bounded.py -- python3 -B linux-kernel/tools/user-memory/run_boot_domain_returned_resource.py OUTPUT --construction CONSTRUCTION_RECEIPT`
with fresh cache output paths and matching recorded inputs.
When replaying a construction made before the recorded observer-only repair,
also supply `--construction-reader-before ARCHIVED_PREVIOUS_RUNNER`.

## Review and remaining acceptance

Risk is high because the planned consumer will run at a privileged failure
boundary. One agent reviewed authority/phase, resource/ownership, ABI/provider and
independent-reader roles. Separate ELF decoding, rehashed structural controls,
real LLVM object compilation, complete image reconstruction and preceding-image
byte comparison support the current inactive scope. No historical memory check
was removed, and core-language semantics are unchanged under standing systems-only
authorization. Human PR review remains required.

Next define and implement actual retained image/session adoption, the private
phase content ABI, exact writers, activation after result admission/frame
retirement, expiration before later effects and independently safe record lookup.
Bind complete owners, controls, current root and stack. Native acceptance still
requires healthy open/close, admitted returned failure, rejection during earlier
state2 cleanup/return and rejection after expiration with the old compiler enum
unchanged. The [model-stage report](step-4-returned-provider-phase-model.md)
remains historical evidence rather than current compiler-identity qualification.

General fatal/reentry/firmware/asynchronous paths, continuous lifetime, effective
all-root/alias/future-writer protection and full Linux UAPI/DTS/distribution/
ordinary CLI/Docker/Podman/VM-host replacement remain unfinished.

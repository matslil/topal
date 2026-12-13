# Repeated replacement of the retained static executable

Status: systems-only refinement adopted under standing chat authorization;
implemented and physically qualified (`TK-DEC-246`); see the
[qualification report](../step-4-repeated-static-exec.md).

The retained immutable executable and pristine writable snapshot belong to the
process lifetime. Successful exec consumes an image generation, not that retained
execution authority. A later live generation may request the same replacement
after its admitted startup completes. The original shell command's phase is
not authority for that later request.

This refinement keeps the bounded executable, argv/envp, descriptor, signal,
identity, stack and mapping contracts. The initial native qualification still
requires the declared complete 34-page anonymous backing in its qualified
state; sparse/arbitrary memory layouts and general executable selection remain
later work. The adapter validates current address-space/backing identity before
copying, copies all inputs before commit, filters current close-on-exec slots,
resets caught dispositions and image/thread state, and retains shared offsets,
ignored dispositions, blocked signals, cwd and prepared credentials.

Every generation restores pristine bytes, clears BSS/old anonymous bytes,
revokes old mappings, constructs fresh value-derived startup vectors and random
bytes, erases staging and enters the new image. Failure before commit preserves
the current generation; failure after commit is terminal. Repetition must not
reuse native pointers or stack/auxiliary identity from an earlier generation.
Terminal cleanup releases retained authority once, regardless of successful
replacement count. No fixed replacement count or application identity grants
permission. A private qualification marker may record each committed entry;
it supplies evidence and no runtime authority.

Executed qualification shall cover at least three successful replacements,
failed-prefix retries after the first replacement, continuing shared offsets,
new close-on-exec filtering on each transition, retained cwd/ignored signal and
mask, fresh random bytes, final nonzero status and complete outer rollback.
External programs shall perform multiple exec calls through ordinary native
interfaces with one unchanged kernel. Portable meaning is image-generation
ownership; each architecture supplies its own entry, register reset, mapping
completion and native ABI adapter. Core language meaning is unchanged.

Risk is high because destructive transitions recur on one process owner.
Review follows live owner validation, complete pre-commit copies, retained
snapshot lifetime, repeated filtering/reset, generation-specific stack/random
state and exactly-once terminal reclamation. The pinned Linux `fs/exec.c`
process/image lifetime and exec commit rules are the primary comparison input.

## TK-VFS-EXEC-COPY-001

TK-DEC-371 connects [copied startup data](runtime-environments.md#tk-linux-exec-vectors-001)
to [close-on-exec filtering](source-descriptors.md#tk-vfs-descriptor-001)
before destructive commit. Under the [repeated replacement rule](../../spec/systems-profile.md#topal-systems-static-process-exec-repeat-001--successive-image-generations),
the process owner retains the original table, descriptions and generation.
It keeps one copy outcome associated with that generation. Even identical
slot tables cannot establish that the current generation made the request.

* A definite copy error leaves the table unchanged and requests no drops.
* A complete layout permits proposing the marked slots for removal. Keep
  their release list separate from the table that could result.
* An unrelated operation, incomplete copy, missing generation or changed
  generation cannot select an image transition.

When checking the private results, inspect the same copy again against
the current generation. Derive the expected removals again from the
saved table. Require the current table to match, no acquisition and an
exact ordered report including each final-release observation. Only then
can the owner adopt the filtered table together with the proposed file
states. Discard proposed states together on any disagreement. Retain the
position and status of a shared description as long as an alias survives.

Generation labels are opaque observations. The owner must guarantee their
provenance and uniqueness and serialize the operation. Neither a layout
nor a successful table comparison supplies permission to replace an
image. This decision covers pre-commit preparation. A failure after the
image has been consumed is still terminal.

## TK-VFS-PROCESS-IMAGE-001

TK-DEC-386 retains the [executable reference](../knowledge/common/procfs.md#lk-proc-image-001--executable-lifetime)
alongside [descriptor preparation](#tk-vfs-exec-copy-001). The serialized
owner of a running process identifies its lifetime, image generation,
process and thread IDs, and the admitted immutable object and size.
Check the latter two against the local file selected in the retained
namespace. The initial observation requires completed startup. The
owner establishes admission, mapping and the identity of the namespace.
A file lookup alone cannot confer execution permission.

Keep one preparation per owner. Save the whole image observation
alongside the copy and original table. At publication compare the
current image, recheck the descriptor proposal, and for replacement
require a distinct owner decision naming the same lifetime, generation,
object and length and a fresh generation. The owner guarantees unique
labels and supplies the decision only for the admitted target after
all other commit prerequisites. The checks can reject equal old and
new generations but cannot establish global freshness.

| Observation | State to publish |
| --- | --- |
| Definite copy error | Original image and table, no drops |
| Missing or inconsistent input before commit | Keep current state and reject the proposal |
| Confirmed replacement | Adopt the new generation and filtered table together. Withhold the executable during startup. |
| Startup observation for a different lifetime or generation | Keep waiting for the matching decision |
| Confirmed startup | Publish the running generation on success. A failure ends this image permanently. |

While waiting, retain the consumed identity and successor label together
for [startup construction](runtime-environments.md#tk-vfs-exec-startup-001).
Discard this association on confirmation or terminal failure. A stale
confirmation cannot change either label or make the executable visible.

The process owner must discard superseded values, apply file changes
atomically, and perform terminal cleanup. No later startup report
can roll a consumed generation back. These choices apply equally to
x86-64 and targets with different startup and register conventions.

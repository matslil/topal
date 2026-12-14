# Diagnose an x86-64 lab failure

Start with the [diagnostic method](../../../../.agents/skills/topal-debug/SKILL.md#choose-the-evidence-first),
[Step 4 handoff](../../../step-4-status.md#diagnostic-handoff),
[lab prerequisites](README.md), [machine manifest](manifest.json)
and [kernel traceability](../../../traceability.md). Identify the exact claim,
guest, boot profile, workload and first failed assertion. Keep all guest work
inside the authorized lab. Retain the pinned board, firmware, network and
filesystem boundaries and host protections. Run commands from the repository root.

## Paused diagnostic

The private build for double-fault qualification remains paused after
a reported safety interruption. The exact notice is unavailable. Leave
the saved work aside, including preparation for symbol checks. A failed
symbol check cannot explain the interruption. The [Step 4 review](https://github.com/matslil/topal/pull/1027)
tracks the remaining native evidence. To check a saved source identity,
use only the two files below. No outcome verifies a fresh boot.

## Compare a saved boot to one source file

For a question about the source revision, check `SOURCE_PATH` in
[the lab runner](topal_gate.py). If it still names the source below,
read the recorded digest and hash that one file. These commands do
not import the runner or the tests.

```sh
rtk proxy jq -er '.source_sha256 | strings | select(test("^[0-9a-f]{64}$"))' linux-kernel/labs/qemu/x86_64/results/topal-toolchain-gate.json
rtk proxy sha256sum linux-kernel/kernel/arch/x86_64/toolchain-gate.t
```

Compare the single digest from the first command with the first
field from the second. If either command fails or the first prints
anything other than one 64-digit hexadecimal digest, report the
comparison as unavailable. A difference
leaves the current boot unverified. A match establishes only that
the recorded digest agrees with this file. Check other inputs and
observations separately.

Keep the record intact in all three cases. In `topal_gate.py`,
`verify` calls `build_image` and `observe_gate` before checking
`write_evidence`. Even with writing disabled it can build a new
image and start QEMU. Never use it to fill a gap in an offline check.

## Check the records first

To check which container results the two Linux boots recorded, read the
[checked-in report](results/verification.json) directly. This checks for
three complete lines in each result without printing the logs, importing
the lab modules or invoking a container engine.

```sh
rtk proxy jq -se '
  length == 1 and (.[0].results |
    type == "array" and (map(.boot) | sort) == ["distro", "reference"] and
    all(.[]; .smoke | type == "string" and
      (["docker:ok", "podman:ok", "STEP3_SMOKE_OK"] - split("\n")) == []))
' linux-kernel/labs/qemu/x86_64/results/verification.json
```

Only `true` with a successful exit confirms that the single report has
one `distro` and one `reference` result and both contain all three
markers. Their order does not matter here. A missing file, parse error,
extra boot, partial line or missing marker leaves the comparison
unconfirmed. Stop and report the gap. Do not refresh the report.
This check establishes neither the input identities nor a current
boot. It makes no claim about containers on Topal.

For a separate question about coverage, read the assertions in
[the Linux tests](test_vm.py) and [the Topal tests](test_topal_gate.py)
as text. For example, the Linux evidence test also compares the manifest
and configuration digests and the PCI and ACPI observations. The Topal
board test depends on whether the selected profile has an entropy
device. Follow the [test selection guidance](../../../../.agents/skills/topal-verify/SKILL.md#check-the-claim-and-the-user-scenario)
before considering any run. Even listing tests can import the lab
helpers. A missing method or stale record gives no reason to run the
whole suite.

If the [Topal source digest](#compare-a-saved-boot-to-one-source-file)
differs, compare the source at the revision that recorded the evidence
with the current source. Use the record only for the matching
revision. Report the failed comparison and leave the current boot unverified.
Changing the recorded digest or relaxing the assertion would lose the link
between the source and the actual run.

| Question | Inspect | Limit |
| --- | --- | --- |
| Does the reference guest support this workload? | [Linux verification](results/verification.json) for the distribution and reference boots, board observations, shell, Docker and Podman results | Each smoke result applies to its tested guest and configuration. |
| Did the Topal boot reach the expected stage? | [Toolchain evidence](results/topal-toolchain-gate.json), source and artifact digests, ordered serial output and final liveness checks | A marker establishes progress only through the observation it represents. |
| Did an application interface change? | The pinned [Linux contract](../../../knowledge/README.md), a small source-built application and matching observations from each supported guest | Record an unavailable workload as a gap. A Linux result alone cannot qualify Topal. |

## Narrow the question before choosing a run

For a board-description discrepancy, use the [offline JSON reader](../../../tools/device-tree/README.md)
on the saved board fixture. Check the digest before interpreting the result.
Exit 1 is a decoder rejection. Exit 2 leaves the question open. See the
[hosted Device Tree tests](../../../step-4-device-tree.md#hosted-verification)
for controlled examples. Compare the [source](device-tree/board.dts), decoded bytes and
derived values in that order. For example, the console is disabled and
its register offset is 8 on its parent bus. Check the local offset before
following the bus mapping to 0x1008. The interpreter should preserve both
addresses, leave the console disabled and reject a partial entry. This answers
the parsing question without a VM, hardware access or a driver. A matching
description leaves actual device discovery and binding unverified.

For a missing or truncated Device Tree property, [check the file view](../../../tools/device-tree/README.md#check-a-property-file).
Use the fixed board's disabled serial node. One byte at position 1 of
`topal,data` must be `ff`, with a total length of three. Check the owner
and original octets before the interval. Keep a missing entry distinct
from an empty flag and a read at end of file. These checks do not require
reading firmware from the host or starting a guest.

For a discrepancy in the complete path, use the
[system tree cases](../../../tools/device-tree/README.md#check-the-system-tree-by-path).
Review the inputs and hosted runner, then select
`FirmwareNamespace.test_paths` and `FirmwareNamespace.test_reads`.
They pass byte lists to ordinary functions. In this fixture, `flag`
is present with zero bytes, `zero` has one byte of value zero and
`unknown` has no entry. If the read at offset one returns an empty
list, check the reported file length before concluding that the
property is empty. The two directory transfer checks on the same
fixture must each give 48 bytes followed by 80. Leave live
publication and access unverified.

For a file position discrepancy, check the [fixed alias sequence](../../../tools/device-tree/README.md#check-reads-through-file-aliases).
After a two-byte read of `abcd`, a positional read of `bc` must leave
the shared position at two. A refused sequential read must leave it
there too. The next successful sequential read returns `cd`. Compare
the source offset and shared position separately before investigating
the caller's observation of delivery.

For a seek past EOF, compare [seek and read separately](../../../tools/device-tree/README.md#check-file-seeks).
At the maximum signed position a zero-byte request succeeds while
one byte makes the requested interval too large. A positional read
at an earlier offset should still return data. Use the fixed cases
to check that the shared position survives all three observations.

For a metadata mismatch use the [hosted stat checks](../../../tools/device-tree/README.md#check-boot-stat-records).
Compare the retained object, size and mode through both aliases.
If those agree, compare the ABI record against the independent
layout. The four-byte fixture should still report size four after
the position moves to two. No live descriptor inspection is needed.

If a comment appears to end a function or a `Union`, isolate the
[layout example](../../../../examples/language/comment-layout.t)
first. The two alternatives must stay together and the local binding
must remain visible in both decision arms. The interpreter should
return `(42, 1)`. The [parser tests](../../../../src/topal-syntax/src/parser/tests/comment_layout.rs)
also check that a real dedent still ends the body. Compare those
results with the [two affected modules](../../../step-4-source-namespace.md#keeping-comments-in-scope)
before investigating file operations. No filesystem image is needed.

If a duplicate sees the wrong bytes, use the [descriptor cases](../../../tools/device-tree/README.md#check-process-descriptors).
In `test_file_owners` the duplicate should read `c` after the first
reference reads `ab`. The independent open should still read `a`.
For unexpected replacement, compare the flags and next serial in
`test_stale`. Neither case needs a live process's descriptor table.

For an unexpected open error, check the [pathname examples](../../../tools/device-tree/README.md#check-immutable-opens).
In `test_priority` the missing name with a full table stops at
`NoFreeSlot`. The same bytes without a terminator stop before requesting
a slot. Represent a missing byte by ending the input list. The
[policy comparison](../../../step-4-source-open.md#policy-and-ownership)
checks kind and write intent with Boolean values. These checks leave
native copy, erasure and resource publication open.

If lookup agrees but the numeric result differs, use the [open result cases](../../../tools/device-tree/README.md#check-immutable-open-results).
In `test_receipt` a missing name has a provisional slot. With an
empty receipt, the caller gets −2. Even a matching acquisition for
that slot contradicts the failed lookup. The result must be withheld
and the next allocation must still get slot 1, description 2, serial 1.

For a relative `openat` discrepancy, use [the base cases](../../../tools/device-tree/README.md#check-the-base-of-an-openat-request).
In `test_closed` the old reference is (1, 1). A confirmed close
leaves no base and the lookup returns −9. After reuse, slot 0
contains (2, 1). A stale reply for (1, 1) must leave the observation
unconfirmed. Compare both fields even when the serial is unchanged.

### Check compiler name decisions

For [combined `newfstatat` errors](../../../step-4-source-namespace.md#preserving-name-errors-until-flag-admission),
read the [decision tables](../../../../src/topal-compiler/src/systems_namespace_acquisition.rs)
and the [four scalar tests](../../../../src/topal-compiler/src/systems_namespace_acquisition_tests.rs)
first. These tests read numbers and branch names. They do not generate
or execute a guest. Check their imports before selecting the cases.

Start with `stat_preserves_acquisition_errors_unless_the_flags_reject`.
For a copied length of zero and flags `1` the path checks must select
`namespace-einval` before `namespace-enoent`. For a saved error of
−14 with `AT_EMPTY_PATH` the error must stay distinct from a copied
zero. Compare [the hosted cases](../../../tools/device-tree/README.md#check-newfstatat-metadata)
using the same inputs. A disagreement can be investigated in the
flag decoder, copier and first matching branch without constructing
a guest. Leave actual delivery and cleanup open.

For [`newfstatat`](../../../tools/device-tree/README.md#check-newfstatat-metadata),
separate name acquisition, flag validation, slot selection and metadata.
Start with `StatAt.test_empty`. The first zero byte differs from having
no byte at all. For `StatAt.test_file`, if both references are absent,
compare the table capacity with the completion profile before looking
at the record encoder. A two-slot table paired with the sixteen-slot
profile withheld the first assignment in an earlier fixture. If compiler
metadata disagrees, compare the first differing module identity with
the staged input order. Leave that build unrun.

If the interpreter stops with `E-UNSUPPORTED-PARAMETER-CLASSIFIER`,
check the parameter at the reported location before investigating
metadata. For example, [`namespace-begin-stat`](../../../kernel/vfs/namespace.t)
unpacks the working directory, optional bytes and limit in its
parameter list. The interpreter rejected the original single binding
for that tuple before reaching any lookup. Compare the same synthetic
caller after changing the declaration.

For [metadata delivery](../../../tools/device-tree/README.md#check-stat-delivery),
compare the observation, the private candidate and the final reply.
Use `StatDelivery.test_observation_errors` to check that a zero-byte
destination cannot replace a missing-name error. Then compare a
143-byte destination with a 143-byte receipt. The former gives
`EFAULT` before offering any bytes. The latter contradicts an
already prepared full record and leaves the result unconfirmed.
Keep the test on ordinary values. Neither observation establishes
actual mapping permissions or erasure.

### Check descriptors and directories

For an unexpected range result, use the [arithmetic check](../../../../.agents/skills/topal-debug/references/toolchain.md#check-arithmetic-and-delivery-with-data)
and `DescriptorRead.test_arithmetic`. Check the [four-level limit](../../../knowledge/x86_64/file-transfer-research.json)
and compare the twelve Boolean results. The inputs are numbers only.
For a skipped directory record, compare the [directory receipts](../../../tools/device-tree/README.md#check-directory-descriptors).
In `test_delivery`, exchanging two 24-byte records leaves the index
at zero. The exact prefix moves it to two. Stop after comparing the
bytes, index and result. This leaves real destination access untested.

For an unexpected read position, start with the
[fixed read cases](../../../tools/device-tree/README.md#check-descriptor-reads).
At the signed maximum a one-byte shared read fails. A positional read
at offset one still returns `bc`. The next zero-length shared read
reports the original maximum. Stop after comparing these three
decisions. Use `test_receipts` to distinguish a rejected transfer
from an unconfirmed delivery. Keep physical copying and erasure open.

For an unexpected seek result compare the [synthetic observations](../../../tools/device-tree/README.md#check-descriptor-seeks).
Start with slot identity, then the low selector word, then the signed
offset. In `DescriptorSeek.test_errors` the first four requests have
no extent. The last query must still return two. Stop at the first
different reply or position. This checks the source owner without a
guest, an actual descriptor operation or a privileged diagnostic.

For an unexpected ttyS0 number, read the [device encoding](../../../knowledge/x86_64/abi-and-entry.md#lk-x64-stat-device-001--native-special-device-identity)
and the [synthetic record](../../../tools/device-tree/README.md#check-console-metadata).
Compare the containing device at offset zero and special device at
offset 40 separately. `ConsoleStat.test_reuse` follows a stream alias
through slot zero, then a different owner with the original input
status. Only the alias gets a console record. An actual terminal or
guest trace adds no evidence about this arithmetic or table decision.

For an unexpected first offset, check the [handoff values](../../../tools/device-tree/README.md#check-inherited-descriptors).
In `DescriptorHandoff.test_rejection` the first three receipts match
and the fourth has a stale serial. Check that slot zero is still
absent and the next open receives description one. In `test_used`
the table already has a slot three. Its existing reference is visible,
but a second handoff must supply no confirmation. These cases use
ordinary Topal values and require no live console.

For differing slot flags, use [fixed x86-64 words](../../../tools/device-tree/README.md#check-x86-64-open-flags).
In `OpenFlags.test_read` all high bits are set. Check the decoded
intent, then compare the slot flag with the status in the description.
If the decoder agrees, check the [two aliases](../../../tools/device-tree/README.md#check-shared-description-status)
before and after switching their close-on-exec flags. The
application passes the flag words only to Topal functions.

For a descriptor command error, use the [fixed control requests](../../../tools/device-tree/README.md#check-descriptor-commands).
`test_precedence` supplies the same unsupported command on a live
and a closed slot. Check for `BadArgument` followed by `BadDescriptor`.
For a wrong duplication result, compare the signed minimum with the
first eligible free slot before checking the owner's receipt.

For a replacement discrepancy, compare the [fixed duplication cases](../../../tools/device-tree/README.md#check-close-and-duplication).
In `test_equal`, both numbers select slot zero after narrowing.
`dup2` keeps the live slot and `dup3` rejects equality. If the
numbers differ, check the displaced owner's release in `test_owners`
before comparing the new position.

For a return value discrepancy, compare the [synthetic receipts](../../../tools/device-tree/README.md#check-descriptor-results).
In `test_replacement`, the proposed target is 1 throughout. A missing
release or wrong finality must leave the target on description 2 with
no return value. Only a complete report moves the target to description
1 and returns `Some 1`. A proposed number alone cannot confirm success.

For a working directory discrepancy, use the [fixed path cases](../../../tools/device-tree/README.md#check-a-working-directory).
Check `test_change` first. After a failed change to a regular file,
lookup must still find `busybox` under `/bin`. If selection is right
but the count is wrong, compare `test_delivery`. The terminated name
needs five bytes. These cases distinguish a lookup failure from a size
or delivery error without observing any process's actual directory.

For `fchdir`, compare [the current slot and owner](../../../tools/device-tree/README.md#check-working-directory-calls)
before looking at the name. In `test_reuse` slot 4 changes from
description 5 to 6. Both serials are one. The earlier directory reply
must give no answer and the current file must give `ENOTDIR`. Stop
after comparing the pair, return value and retained path. A test that
stops before reporting a value needs [its own resource record](../../../../.agents/skills/topal-debug/references/toolchain.md#check-one-validation-scope).

For a directory read that returns the wrong name or cookie, compare the
[retained rows](../../../tools/device-tree/README.md#check-the-retained-listing)
before looking at the byte layout. For example, `bin` and `lib` both fit
a 24-byte record. Use the fixed cases to check which reference, position
and complete listing the owner accepted. Then compare the staged bytes
with the expected record. A refusal should leave the next read at the
same position. This isolates selection and packing without reading a live
directory. It leaves actual guest delivery unverified.

### Check a missing root block

For a question about the filesystem recorded at boot, start with the
[two saved inventories](../../../tools/device-tree/README.md#check-a-root-partition-read).
They cannot tell you whether a particular block belongs to the root.
Leave the image, device and VM alone.

For a decision in the [Topal reader](../../../kernel/filesystems/ext4.t),
compare the [fixed inputs](../../../tools/device-tree/test_ext4_blocks.py)
in `Ext4Blocks.test_bitmap` and `Ext4Blocks.test_free`. Both use a
valid checksum. In this example block 25 corresponds to bit 24 because
the group starts at 1. Clearing that bit must prevent both selection
and acceptance of supplied bytes. If execution is needed, follow the
[hosted comparison](../../../tools/device-tree/README.md#check-a-root-data-block)
with just those methods. Stop at the allocation, request and result.
Leave the contents of any real volume unknown.

### Check a missing root name

Start with the [invented directory](../../../tools/device-tree/test_ext4_directory.py)
in `Ext4Directory.test_root`. The entry named `bin` ends at byte
36. The last entry spans 976 bytes, ending at byte 1012 just before
the checksum. In `test_late` the first example changes the last
stride to 977 and computes a valid checksum for that input. The
second keeps the stride and gives the last entry inode 65 when the
volume has only 64. In both cases the [decoder](../../../kernel/filesystems/ext4-directory.t)
must withhold even `bin`. A good checksum alone cannot qualify a name.

For a question about those examples, stop at the [expected rows](../../../step-4-root-block.md#checking-the-first-directory-block).
For a discrepancy between Topal implementations, review the [hosted
comparison](../../../tools/device-tree/README.md#check-a-linear-root-directory)
and select just those two methods. Both use fixed bytes. Leave the
contents and condition of the guest filesystem open.

If the question is whether an unavailable listing implies a missing
name, compare the [search cases](../../../tools/device-tree/test_ext4_search.py)
in source. In `Ext4Search.test_root` a plain directory on a filesystem
with indexing enabled gives no listing. Searching for `bin` selects
inode 11. In `test_absent` the bytes spell `Bin` and the search returns
`Some false`. In `test_unallocated` the name matches but inode 11 has
no allocation bit. The answer is `None`. Only the second case establishes
a miss. These are [fixed records](../../../step-4-root-block.md#searching-for-one-name).
Stop at the decision. There is no need to open the path or mount an image.

For a question about a link target, keep the selected name, stored
bytes, offered prefix and delivery receipt separate. In the [short link
example](../../../tools/device-tree/README.md#check-a-short-symbolic-link)
the name is `bin/shell` and the stored bytes spell `../lib/tool`.
Counting six bytes from the start gives `../lib`. The same length for
`../bin` cannot confirm delivery. Stop at this comparison. Never resolve
the example names or use the host filesystem to supply expected bytes.

### Check providers and toolchain decisions

For an unresolved [provider reference](../../../tools/device-tree/README.md#check-a-provider-reference),
start with the reason and byte offset in `reference_errors`. Check the
tree-wide handle index, the consumer's cell list and the provider's
argument count. Confirm local availability separately. The [provider fixture](device-tree/providers.dts)
contains a disabled controller with valid references. Resolving those
references cannot establish a working clock, reset or power service.
Use the [single-dependency check](../../../tools/device-tree/README.md#check-a-single-dependency)
to compare a policy decision with the documented inputs. A synthetic
waiting, ready or expired observation tests only the decision. Retain
the evidence gap if the registry supplied no observation.

For a difference between the interpreter and compiler, use the
[hosted policy comparison](../../../tools/device-tree/README.md#compare-the-hosted-compiler-and-interpreter).
If the question concerns input preparation, select `FixtureChecks`.
It checks the fixed examples and digest guard without running Topal.
Start with `CompiledPolicy.test_typed_and_text` to isolate the text adapter.
For a graph, compare the reachability table before the public cycle flags.
For a ledger, compare `CompiledLedger.test_planning_and_cleanup` with
`CompiledLedger.test_complete_replays`. The first starts at known states.
The second also reads the text records and carries state between events.
This tests pure calculations without starting a guest.

For suspected supplier cycles, first check the [saved board graph](../../../tools/device-tree/README.md#find-cycles-in-resolved-references).
Check for unresolved lists before relying on the flags. Compare the
[cycle fixture](device-tree/cycle.dts) with the provider fixture. Two
links in the first form a cycle and two others lead to it. The disabled
node still has links. Preserve the distinction between those references
and a coherent record of drivers actually waiting for each other.

For incomplete driver setup, compare the [acquisition records](../../../tools/drivers/README.md)
with the plan. Check service identity and generation before checking the
receipt. Two requests for the [same oscillator](device-tree/fixed-clock.dts)
need distinct receipts. A failure after the first acquisition leaves one
release outstanding. Compare the [hosted clock session](../../../tools/drivers/README.md#exercise-a-compiled-board)
with and without retirement before the second request. Look for a matching
release before rollback completes. Keep the hardware evidence gap open.

For a fixed clock, [compare the typed publication and complete histories](../../../tools/drivers/README.md#compare-fixed-clock-implementations).
If a read fails during retirement, check whether the exact holding
remained present. After its release the same read must fail. After a
replacement, the old generation must fail even with a new ticket.

If a board reports shutdown too early, start with the [session checks](../../../tools/device-tree/test_provider_policy.py).
`ProviderPolicy.test_registry_reply_shape` rejects a zero count in
`draining`. `ProviderPolicy.test_premature_shutdown_confirmation` supplies
a well-formed `drained` while the ledger still holds one ticket. The
session must stop at that disagreement. Both cases use synthetic data
without running a compiler, interpreter or guest. Check the [typed state
and complete replay](../../../tools/drivers/README.md#compare-fixed-clock-implementations)
separately if the question concerns how the registry reached that state.

For a compiler or linker rejection, begin with the failing assertion and
the compiler's recorded contract. For example, a symbol visibility check
can fail after linking. Compare its expected role, visibility and binding
at the input and final stages. Have the validator report which field
differed. Test its decision on synthetic records, including a missing role,
an unexpected binding and duplicate definitions. Preserve the checks for
unique ownership and placement. This tests the decision without building
a special guest, inspecting live memory or editing executable bytes.

For a Topal boot, read the [gate](topal_gate.py) in order. Separate a
`topalc` source or target diagnostic, an artifact or provenance failure in
`topal-kernel-toolchain-gate-builder`, a QEMU startup error and a guest
observation. Use this checkout's expected marker sequence.

Compare the last matching marker, the next expected marker and the first
unexpected output. For example, seeing `TOPAL_KERNEL_BOOT` without the expected
`TOPAL_KERNEL_FAULT_RESUMED` narrows the interval to inspect. The cause
remains open until a focused check confirms it.
Check the final state even when all markers appeared. Preserve a minimal
sanitized excerpt from existing logs. Preserve the guest disk and
reference records.

For an internal event that is absent from the log, test the reader on
synthetic events in the required order and with one event missing.
Record whether the reader rejects the incomplete record. Leave actual
delivery, timing and final guest state open. Avoid creating a privileged
fault workload or attaching a live debugger to obtain the missing event.

## Check a directory position with ordinary Topal values

If a directory read appears to skip a name, check the selection rule
before considering a guest run. A pure model needs only record widths,
the current index, two space limits and a transfer outcome. With widths
24, 40 and 24, a 48-byte request can take only the first record. A
rejected transfer of the second must retain index 1. Its successful
retry should advance to 2.

On revisions with `linux-kernel/tools/device-tree/test_directory_cursor.py`,
review the two methods below and `HostedComparison.compare`. They use the
interpreter and both hosted compiler profiles on fixed values. Check that
the helper [stops before launch](../../../../.agents/skills/topal-verify/SKILL.md#check-where-a-run-stops)
on missing or inconsistent build evidence. If it does not, stay with
the calculation above and test the helper using mocks. With the matching
tools already built and the checks in place, run only these cases.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/test_directory_cursor.py -f -v DirectoryCursor.test_complete_records DirectoryCursor.test_resume_after_rejection
```

These tests never open a guest directory or perform the transfer. They
leave native packing, permissions and guest behavior open. If the fixture
is missing, review the rule against the example by hand and report the
test as unrun.

## When a normal guest workload is necessary

Use the [documented lab workflow](README.md) only for the specific authorized
application or boot check. Verify the selected profile, fixture and side
effects before running the bounded command. The Linux reference and
distribution boots can both change the writable guest disk. Keep the
standard workload and isolation settings intact. If the proposed operation
was denied, follow the [interruption guidance](../../../../.agents/skills/topal-debug/SKILL.md#when-execution-is-unavailable)
and leave the affected check open.

- Keep pinned applications unchanged. For a syscall difference, build a small
  source fixture that uses the ordinary interface in the guest. Compare
  return values, errors, byte counts and observable state for the same valid
  and rejected requests. Prefer harmless cases such as a zero-length request
  and a short successful request.
- Check inconsistent internal state with synthetic model inputs. On revisions
  with `linux-kernel/tools/user-memory/test_model.py`, use the following model
  test to check that an empty range requires no reads.

  ```sh
  rtk proxy python3 -B linux-kernel/tools/user-memory/test_model.py OwnedExtentTests.test_empty_has_no_table_or_context_or_buffer_access
  ```

- Use the matching stage's readback tool for an existing capture after
  checking the schema, input identities and provenance. Record model tests,
  archived observations and fresh VM runs separately.
- For a proposed memory check replacement, map every existing protection to
  its new check and evidence before activation. Keep unmet native obligations
  visible as acceptance blockers. If the harness lacks an observation, add a
  scoped assertion or source-level test to the owning component. Preserve the
  guard and rerun the original ordinary compatibility workload when permitted.

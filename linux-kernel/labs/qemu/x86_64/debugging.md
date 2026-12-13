# Diagnose an x86-64 lab failure

Start with the [diagnostic method](../../../../.agents/skills/topal-debug/SKILL.md#choose-the-evidence-first),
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

Read the selected methods in [the reference tests](test_vm.py) and
[the Topal tests](test_topal_gate.py) before using the commands below.
Both modules load helpers at import time. Check those imports, setup,
cleanup and called functions on the current revision. A name filter alone
cannot limit import or setup effects. If the code would build or launch a
workload, stay with the saved records and source review.

The board method in the second command is for the profile without guest
devices. If the checkout uses the entropy device, verify the corresponding
method and use
`TopalToolchainGateTests.test_command_uses_the_pinned_board_with_only_the_selected_entropy_device`
as the first test name in that command. Keep the evidence test selected.

```sh
rtk proxy python3 -B linux-kernel/labs/qemu/x86_64/test_vm.py -v \
  ReferenceVmContractTests.test_manifest_pins_immutable_inputs_and_artifacts \
  ReferenceVmContractTests.test_machine_command_has_no_unversioned_board_defaults \
  ReferenceVmContractTests.test_reference_configuration_covers_the_step3_runtime \
  ReferenceVmContractTests.test_evidence_uses_one_board_and_passes_both_boots
rtk proxy python3 -B linux-kernel/labs/qemu/x86_64/test_topal_gate.py -v \
  TopalToolchainGateTests.test_command_uses_the_pinned_board_without_guest_devices \
  TopalToolchainGateTests.test_evidence_binds_inputs_artifacts_and_runtime_observations
```

Confirm four reference checks and two Topal checks ran by name. If a
method is missing, inspect the source before choosing another method.
Avoid running the whole file as a fallback. These checks build command
descriptions in memory and read checked-in evidence.
They do not start QEMU. A pass cannot establish a fresh boot.

If `source_sha256` differs, compare the source at the revision that recorded
the evidence with the current source. Use the record only for the matching
revision. Report the failed comparison and leave the current boot unverified.
Changing the recorded digest or relaxing the assertion would lose the link
between the source and the actual run.

| Question | Inspect | Limit |
| --- | --- | --- |
| Does the reference guest support this workload? | [Linux verification](results/verification.json) for the distribution and reference boots, board observations, shell, Docker and Podman results | Each smoke result applies to its tested guest and configuration. |
| Did the Topal boot reach the expected stage? | [Toolchain evidence](results/topal-toolchain-gate.json), source and artifact digests, ordered serial output and final liveness checks | A marker establishes progress only through the observation it represents. |
| Did an application interface change? | The pinned [Linux contract](../../../knowledge/README.md), a small source-built application and matching observations from each supported guest | Record an unavailable workload as a gap. A Linux result alone cannot qualify Topal. |

## Narrow the question before choosing a run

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

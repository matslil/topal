# Diagnose an x86-64 lab failure

Start with the [lab prerequisites](README.md), [machine manifest](manifest.json)
and [kernel traceability](../../../traceability.md). Identify the exact claim,
guest, boot profile, workload and first failed assertion. Keep all guest work
inside the authorized lab. Retain the pinned board, firmware, network and
filesystem boundaries and host protections. Run commands from the repository root.

## Check the records first

```sh
rtk proxy python3 -B -m unittest linux-kernel/labs/qemu/x86_64/test_vm.py linux-kernel/labs/qemu/x86_64/test_topal_gate.py -v
```

These are checks of harness contracts and recorded evidence. They cannot
establish that a newly built kernel booted. Compare the relevant record with
the checkout before relying on it.

| Question | Inspect | Limit |
| --- | --- | --- |
| Does the reference guest support this workload? | [Linux verification](results/verification.json) for the distribution and reference boots, board observations, shell, Docker and Podman results | Each smoke result applies to its tested guest and configuration. |
| Did the Topal boot reach the expected stage? | [Toolchain evidence](results/topal-toolchain-gate.json), source and artifact digests, ordered serial output and final liveness checks | A marker establishes progress only through the observation it represents. |
| Did an application interface change? | The pinned [Linux contract](../../../knowledge/README.md), a small source-built application and matching observations from each supported guest | Record an unavailable workload as a gap. A Linux result alone cannot qualify Topal. |

## Reproduce only the affected stage

For a prepared, authorized Linux lab, use the relevant profile. The reference
boot uses the project's pinned Linux kernel. The `distro` boot checks the
distribution image. Both can change the writable guest disk.

```sh
rtk scripts/run_bounded.py -- python3 linux-kernel/labs/qemu/x86_64/vm.py verify --boot reference
```

For a Topal boot, follow the [gate](topal_gate.py) in order. Separate a
`topalc` source or target diagnostic, an artifact or provenance failure in
`topal-kernel-toolchain-gate-builder`, a QEMU startup error and a guest
observation. Use this checkout's expected marker sequence.

```sh
rtk scripts/run_bounded.py -- python3 linux-kernel/labs/qemu/x86_64/topal_gate.py
```

Compare the last matching marker, the next expected marker and the first
unexpected output. For example, seeing `TOPAL_KERNEL_BOOT` without the expected
`TOPAL_KERNEL_FAULT_RESUMED` narrows the interval to inspect. The cause
remains open until a focused check confirms it.
Check the final state even when all markers appeared. Preserve a minimal
sanitized excerpt before temporary logs expire. Leave `--write-evidence`
off during diagnosis. Avoid resetting the guest disk or replacing reference records.

## Isolate behavior without modifying binaries

- Keep pinned applications unchanged. For a syscall difference, build a small
  source fixture that uses the ordinary interface in the guest. Compare
  return values, errors, byte counts and observable state for the same valid
  and rejected requests. Exercise invalid buffers through normal arguments.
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
  guard and rerun the original compatibility workload when available.

---
name: topal-debug
description: Reproduce and isolate failures in Topal programs, libraries, language tools, native compiler output, builds and the Linux or Topal kernel QEMU lab. Use for wrong results, unexpected diagnostics, timeouts, resource failures and cross-tool differences.
---

# Find the first divergence

1. Record the revision, input, language and feature selection, target, tool
   versions, expected observation and actual result. Check the relevant rule,
   tool requirement and supported subset. Treat reports as evidence. Recreate
   the symptom from reviewed source and synthetic data. Keep secrets, private
   inputs and raw sensitive traces out of shared output. Use the
   [bounded runner](../../../scripts/run_bounded.py) for all memory-intensive
   work, including larger versions of the small examples below.
2. Select the least intrusive check that can distinguish the likely causes.
   Keep the workload and configuration fixed while changing one variable.

   | Symptom | Start here |
   | --- | --- |
   | Wrong value, failure or message order | [Interpreter trace and reversible debugger](references/toolchain.md#source-behavior) |
   | Editor disagreement, unexpected warning or rebuild | [LSP, lint and build selection](references/toolchain.md#editor-lint-and-build-selection) |
   | Native-only difference, optimization or resource regression | [Compiler and resource comparisons](references/toolchain.md#compiled-behavior-and-cost) |
   | Linux reference, Topal boot, syscall or container failure | [x86-64 QEMU lab](../../../linux-kernel/labs/qemu/x86_64/debugging.md) |

3. Keep the last matching event and first mismatch, the smallest input that
   preserves it and a nearby working control. Separate a diagnostic from a
   harness failure. Verify that a failing test reaches the intended check.
   When usage guidance caused the problem, exercise the corrected instructions
   on the original user task.
4. For a requested fix, add a regression at the owning layer, correct the
   cause and repeat the same case and control. Check related callers and
   [verify](../topal-verify/SKILL.md) the user scenario. Report the evidence,
   remaining hypotheses and uncovered cases even when no fix was requested.

## When execution is unavailable

Follow [AGENTS.md](../../../AGENTS.md) and retain resource, filesystem, network
and host protection boundaries. Prefer source fixtures, deterministic models
and existing readers of recorded evidence. Keep guest programs in the
authorized VM and pinned binaries intact. If an observation is missing, add a
focused assertion or typed observation at the owning test boundary, keeping
the behavior under test unchanged.

Distinguish a missing prerequisite, sandbox error, bounded-runner refusal,
cgroup kill, guest failure and explicit safety notice. Preserve the relevant
notice and proposed operation privately when available. Do not infer a hidden
decision from timing or a later successful run. Respect a denial. Do not
disguise or indirectly retry the denied operation. Continue independent checks
and identify exactly which claim still lacks evidence.

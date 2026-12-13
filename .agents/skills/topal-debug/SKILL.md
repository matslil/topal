---
name: topal-debug
description: Choose evidence before reproducing a Topal failure or resuming after a safety interruption. Diagnose unexpected results, timeouts and resource failures in programs, compiler output, tools and the Linux or Topal kernel QEMU lab.
---

# Diagnose Topal failures

After a reported safety interruption, [check the handoff](#resume-from-evidence)
before picking a tool. Design approval and changes to a resource budget
leave that safety pause in force.

## Choose the evidence first

Before writing a test or invoking a tool, identify the specific question,
the authorized target and the smallest observation that would answer it.
Check the full operation, including setup, generated code, child processes
and cleanup. Check [what can still run after a failure](../topal-verify/SKILL.md#check-where-a-run-stops),
including retries, remaining profiles and queued work. Apply this to
existing helpers and ignored tests too. Reassess whenever the method changes.

Choose the first observation that can settle the question. Each row
stands on its own. Missing evidence ends that check.

| Question | Start with | Stop at |
| --- | --- | --- |
| Does a saved result cover this source file? | [Read the saved digest and hash that file](../../../linux-kernel/labs/qemu/x86_64/debugging.md#compare-a-saved-boot-to-one-source-file). | Match, mismatch or unavailable. Leave the producer idle. |
| Where did a Topal expression get its value? | Read a saved [source trace](references/toolchain.md#source-behavior). For a new trace use a reviewed, self-contained expression with fixed inputs. | The first differing binding or rule, or the end of the trace. |
| Which bytes should a caller receive? | [Compare a pure encoder with a fixed record](references/toolchain.md#check-a-guest-record-as-data). Keep paths and handles as data. | The first differing field or complete byte agreement. Actual transfer stays open. |
| Why did a compiler reject an input? | Compare the existing diagnostic with the [owning compiler check](references/toolchain.md#isolate-a-systems-compiler-decision). | The disputed condition or a specific missing observation. |

Review what each step produces, even if nobody will run the output.
For example, preparing a guest image for a later symbol comparison
still builds the guest. If that build is paused, read the declaration
and saved diagnostic instead. If they cannot establish what the linker
emitted, say so and keep that question open.

For agent-led diagnosis, do not build or run custom privileged probes,
induce hardware faults, attach to a live machine to inspect or inject
state, patch binaries or change protection settings. A passive observer
can still depend on a workload that causes these effects. Use source
assertions, model inputs or existing reports instead. If a claim requires
one of the excluded methods, leave that check open. Preserve the guard
and the original acceptance criteria.

Before using a tool on a directory, [review the selected source files](references/toolchain.md#review-the-selected-source-files).
If a new dependency appears, stop and inspect it before running anything
that includes it. A smaller example must omit the concerning behavior
from its dependencies as well as its entry point.

For a sensitive or previously interrupted task, write down the decision
before scheduling work. Name the question, the input, what will actually
run or change, and the observation that ends the check. For example,
compare a saved digest with one source file and stop at match, mismatch
or unavailable. All three outcomes leave a fresh boot unverified. If
you cannot establish the effects from the source, stay with existing
records. Do not start a helper to discover whether it is safe.

Separate a question about **what data to produce** from one about **how
it reaches a caller**. For a layout question, stop at the declaration
or a pure encoder test. A helper that links a guest image or prepares
a live target goes beyond that question even if execution is disabled.
See [checking a guest record](references/toolchain.md#check-a-guest-record-as-data).

Review how the test computes the expected answer too. For a synthetic
[filesystem comparison](references/toolchain.md#check-arithmetic-and-delivery-with-data),
derive it from the documented interface and fixed inputs. If the test
consults the host to fill in missing guest state, stop at the missing
observation. Keep guest paths, process IDs and handles as data throughout.

For a question about a saved result, read the fields directly first.
Trace what happens if an input is absent, stale or invalid. If the
helper can rebuild, fetch or run a workload on that path, or its
effects are unclear, use a separate reader. For example, the
[boot source comparison](../../../linux-kernel/labs/qemu/x86_64/debugging.md#compare-a-saved-boot-to-one-source-file)
needs only two files. Turning off publication in the lab runner still
starts a new experiment.

1. Read the owning source, rule, structured diagnostic and existing test
   report. Compare expected and actual fields. Once they explain the
   mismatch, move to the fix and its regression test. A compiler rejection
   can often be diagnosed without a guest.
2. If a distinction is missing, add a typed diagnostic at the owning boundary
   or a pure test over synthetic records. Use [Topal source traces](references/toolchain.md#source-behavior)
   for program semantics and [offline lab checks](../../../linux-kernel/labs/qemu/x86_64/debugging.md#check-the-records-first)
   for kernel and VM evidence. Keep a working control. For a validator, also
   include a case it must reject.
3. If the question requires execution, select an ordinary source-built case
   using the documented interface in the authorized environment. Check
   prerequisites and effects before invoking the existing harness. Compare
   the application output or diagnostic with the rule-derived expectation.

## Find the first divergence

1. Record the revision, input, language and feature selection, target, tool
   versions, expected observation and actual result. Check the relevant rule,
   tool requirement and supported subset. Treat reports as evidence. Keep
   secrets, private inputs and raw sensitive traces out of shared output. Use the
   [bounded runner](../../../scripts/run_bounded.py) for all memory-intensive
   work, including larger versions of the small examples below.
2. Select the least intrusive check that can distinguish the likely causes.
   Keep the workload and configuration fixed while changing one variable.

   | Symptom | Start here |
   | --- | --- |
   | Wrong value, failure or message order | [Interpreter trace and reversible debugger](references/toolchain.md#source-behavior) |
   | Editor disagreement, unexpected warning or rebuild | [LSP, lint and build selection](references/toolchain.md#editor-lint-and-build-selection) |
   | A library call fails or loads the wrong code | [Published functions and build inputs](references/toolchain.md#published-functions-and-build-inputs) |
   | A systems profile rejects ordinary Topal code | [Isolate the compiler decision](references/toolchain.md#isolate-a-systems-compiler-decision) |
   | A descriptor range, byte count or cursor disagrees | [Check arithmetic and delivery with data](references/toolchain.md#check-arithmetic-and-delivery-with-data) |
   | Native-only difference, optimization or resource regression | [Compiler and resource comparisons](references/toolchain.md#compiled-behavior-and-cost) |
   | Whether a refused budget prevents a launch | [Check the runner with mocks](references/toolchain.md#check-a-refusal-without-starting-a-command) |
   | A bounded command stops without a test result | [Check one validation scope](references/toolchain.md#check-one-validation-scope) |
   | Interpreter reports a stack overflow | [Check the call chain and the last completed stage](references/toolchain.md#interpreter-stack-failures) |
   | Timeout in an ordinary hosted test | [Identify which stage timed out](references/toolchain.md#hosted-test-timeouts) |
   | Linux reference, Topal boot, syscall or container failure | [x86-64 QEMU lab](../../../linux-kernel/labs/qemu/x86_64/debugging.md) |

3. Keep the last matching event and first mismatch, the smallest input that
   preserves it and a nearby working control. Separate a diagnostic from a
   harness failure. Verify that a failing test reaches the intended check.
   When usage guidance caused the problem, walk through the corrected
   instructions on the original task. Exercise only permitted steps.
4. For a requested fix, add a regression at the owning layer, correct the
   cause and repeat the permitted case and control. Check related callers and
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
cgroup kill, guest failure and safety notice. For a reported safety interruption,
pause the affected work and check for pending repetitions. Preserve the exact
notice and proposed operation privately if available. If the notice is missing,
say so. Timing and later success cannot identify a hidden decision.

Respect a denial across tools, wrappers, agents and later sessions. Do not
retry the same operation indirectly or experiment with ways to avoid a check.
A change of encoding or interpreter alone does not clear a denial. Identify
the behavior a proposed alternative removes. Choose an independent question
that can be answered without the concerning behavior.
For example, test a record reader on synthetic events while leaving live
delivery unverified. No tool or invocation can guarantee how a service
will classify an operation.
Use ordinary sandbox permission handling only for a genuine sandbox issue.

## Resume from evidence

Before resuming, read the current task's status and prior handoff. Check
the proposed work against any paused operation, including setup hidden
inside a helper. A request to continue the project leaves safety denials
in force. For a reported safety interruption without a notice, keep the
affected diagnostic paused and continue independent work.

When the gap spans sessions, leave a short, sanitized note in the existing
task status or review. Identify the paused operation, evidence and revision
actually checked, unresolved claim and next independent check. Omit commands
for the paused operation and private traces. For example, a saved boot may
match an earlier source revision. A pure reader test can still verify how it
handles an incomplete record. A fresh boot remains unverified.

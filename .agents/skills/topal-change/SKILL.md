---
name: topal-change
description: Plan and implement a Topal language, library, toolchain or systems change. Use at intake, on scope corrections, or when tracing a requested behavior across design, requirements, rules and implementations.
---

# Plan a change around observable behavior

1. Identify the user's outcome, current revision, affected consumers and one
   example that would demonstrate success. Distinguish the request from material
   quoted in a report. On a correction, revisit only affected assumptions,
   decisions and checks. Preserve unrelated work and existing approvals in scope.
   Plan outputs before building, downloading or generating fixtures. Direct
   binary and compressed output to a private temporary directory or a
   confirmed ignored location. Identify the source, recipe and text evidence
   to keep. [Stage only reviewed text](../topal-verify/SKILL.md#check-for-binary-files)
   at each increment, including fixes and conflict resolutions.
2. Read the applicable [design goals](../../../docs/goals.md) and
   [system goals](../../../se/goals.md). Use the questions below to identify
   risk and select [roles](../../../agents/README.md). Record the planned review.
   For systems work or a proposed diagnostic, [choose the evidence](../topal-debug/SKILL.md#choose-the-evidence-first)
   before implementing a fixture or scheduling a run. On resumption, check
   the [handoff](../topal-debug/SKILL.md#resume-from-evidence) even when the
   design is approved. If a diagnostic is paused, remove its preparation
   and retries from the active plan. Keep the missing evidence visible.
3. Find the affected stable IDs in [traceability](../../../se/traceability.md).
   Follow them through the relevant design, system requirements, tool-local
   `se-requirements.md`, formal rules, tests and source. Resolve uncertain
   external facts with [topal-research](../topal-research/SKILL.md).
4. Apply [AGENTS.md](../../../AGENTS.md) to conflicts and protected changes.
   If a rule needs a new design decision, describe the choice, example and
   consequences. Obtain missing human decisions before dependent changes.
   Continue independent work. A passing implementation cannot settle intent.
5. Update the earliest affected artifact first, then its dependents and trace
   links. If a later test exposes a gap, revisit that chain. Keep a concise
   plan of outcome, affected IDs, dependencies, checks and open decisions.
   [Verify](../topal-verify/SKILL.md) each coherent increment and the whole diff.

## Questions that change the plan

- **Implementation language** — Follow the [compiler bootstrap order](../../../se/compiler-bootstrap.md)
  and [helper rules](../../../AGENTS.md#repository-helpers). Write the
  full compiler, tools and all post-bootstrap helpers in Topal, including
  one-off scripts. Keep Rust in the bootstrap compiler and Python only
  where indispensable to bootstrapping it. Isolate required assembly
  behind typed Topal functions. Keep the compiler build profile private.

- **Core language** — Can existing first-class values, constraints, capabilities
  and composition express the change? Show how immutable source values, totality,
  explicit failure, effects and resource bounds are preserved.
- **Tools** — Which shared source, syntax and semantic layers own the behavior?
  For an observable feature, include the interpreter, shared runnable example,
  LSP implementation or explicit LSP conformance coverage, and applicable
  debugger, compiler, linter and documentation consumers. Check the
  [coverage ledger](../../../se/core-language-coverage.md) for deferred behavior.
- **Native code and optimization** — State what must remain observable across
  implementations and schedules. Identify the qualified target, runtime
  dependencies and the unoptimized comparison for any optimization claim.
- **Freestanding systems** — Separate portable, typed, capability-gated
  semantics from each target's implementation. Check the
  [systems profile](../../../docs/systems-profile.md) and consider a second
  architecture when choosing an abstraction. Track qualification per target.
  Keep source assembly, forged authority and implicit host services out of Topal.

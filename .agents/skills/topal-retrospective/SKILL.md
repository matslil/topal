---
name: topal-retrospective
description: Review recurring Topal workflow friction, an incident, a correction with broader consequences or a substantial delivery. Use to propose a targeted improvement backed by evidence.
---

# Learn from a repeated problem

1. Reconstruct the intended outcome, revision, relevant constraints and first
   observable divergence. Use sanitized evidence from the original run.
   Distinguish confirmed facts, possible causes and unanswered questions.
   Leave attachments, compressed logs and dumps outside Git. Before writing
   the report, select the observations and reproduction steps to keep as
   [reviewed text](../topal-verify/SKILL.md#check-for-binary-files).
   For an artifact incident, identify the first operation that could have
   stored the bytes, even if the file never appeared in a commit.
2. Identify where a future contributor could have acted earlier. Was a rule
   ambiguous, a fixture missing, a diagnostic misleading, or an environment
   prerequisite unavailable? Check whether the workflow already covers it.
3. Choose the smallest durable correction. A regression belongs with the
   owning tests, an interface fact with its source record, and a repeatable
   diagnostic procedure with the relevant skill. A one-off local constraint
   can stay in the report. Preserve the [decision boundaries](../../../AGENTS.md).
4. Walk through the original case and a contrasting case. For example, a
   refused validation start and a guest assertion require different evidence.
   Verify that the proposed guidance helps with both and preserves protections.

For a reported safety interruption, review the [method selection](../topal-debug/SKILL.md#choose-the-evidence-first)
using existing reports. Identify the earlier point where source or model
evidence could have answered a narrower question. Do not reenact the
interruption to diagnose a safeguard. Record any missing notice or unresolved
native observation explicitly.

Summarize what happened, the evidence, the proposed change, how to check it
and any remaining decision. For workflow changes, request review through the
normal PR process. Keep a retrospective scoped to the requested work.

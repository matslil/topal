# Agent roles and skills

## Choose a workflow

Load the skill for the task at hand. Each skill works from this checkout and
uses the [repository rules](../AGENTS.md). Follow links to other skills only
when the task calls for them.

| Task | Skill |
| --- | --- |
| Plan a feature or follow a correction through the language and tools | [topal-change](../.agents/skills/topal-change/SKILL.md) |
| Resolve a disputed claim or check an external interface and its provenance | [topal-research](../.agents/skills/topal-research/SKILL.md) |
| Choose evidence for a bug, tool disagreement or guest failure | [topal-debug](../.agents/skills/topal-debug/SKILL.md) |
| Resume after a reported safety interruption, including a request to try again | [Check the handoff first](../.agents/skills/topal-debug/SKILL.md#resume-from-evidence) |
| Select files and stage reviewed text before committing | [Check for binary files](../.agents/skills/topal-verify/SKILL.md#check-for-binary-files) |
| Check a change, investigate a test result or review a PR | [topal-verify](../.agents/skills/topal-verify/SKILL.md) |
| Learn from a recurring problem or substantial delivery | [topal-retrospective](../.agents/skills/topal-retrospective/SKILL.md) |

## Choose responsibilities

Roles describe the focus an agent adopts for a change. They are not fixed
identities: one agent may perform several roles when the risk of error is low.
The root [`AGENTS.md`](../AGENTS.md) governs every role.

Available roles are:

- [language designer](language-designer.md);
- [systems engineer](systems-engineer.md);
- [specification engineer](specification-engineer.md);
- [implementer](implementer.md);
- [verifier](verifier.md); and
- [reviewer](reviewer.md).

Select roles during the initial risk assessment. High-risk work should use the
reviewer independently when that provides meaningful additional assurance.

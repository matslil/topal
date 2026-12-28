---
name: topal-verify
description: Verify Topal changes and review pull requests against stable rules and user scenarios. Use before staging files, choosing coverage, assessing results or reporting evidence and limits.
---

# Check the claim and the user scenario

Read [AGENTS.md](../../../AGENTS.md) and the affected IDs. Define expected
behavior independently of the patch. Use the [verification strategy](../../../se/verification-strategy.md)
to check each link and the [validation strategy](../../../se/validation-strategy.md)
to exercise the intended use. Select relevant cases from the
[test strategy](../../../se/test-strategy.md).

Before selecting a command or retry, [check the diagnostic method](../topal-debug/SKILL.md#choose-the-evidence-first).
If the question concerns a saved observation, read just the relevant
fields. For example, [check both Linux boot records](../../../linux-kernel/labs/qemu/x86_64/debugging.md#check-the-records-first)
for container results. Stop there. Importing the test module would
load lab helpers without adding evidence about those fields.
For an interrupted validation, [match the report to the runner](../topal-debug/references/toolchain.md#check-one-validation-scope).
Require evidence from the workload before reporting that it started.

Before rebuilding a hosted tool, check the selected comparison's
documented build profile and the last confirmed build. A newer source
file can establish that a binary needs attention. Timestamps alone
cannot identify its profile. For the [kernel policy comparisons](../../../linux-kernel/tools/device-tree/README.md#check-entry-after-loading),
check the [interpreter build](../../../linux-kernel/step-4-device-tree.md#hosted-verification)
separately from the caller's `-O0` and `-O2` builds. Rebuild only the
required tools. If a profile is unknown, record that gap. For a
[stack failure](../topal-debug/references/toolchain.md#interpreter-stack-failures),
identify which process stopped before changing any input or limit.

Before a test run, review the selected methods and their helpers for
builds, guest launches, external effects and writes. A suite can
exercise more than its name suggests.
When offline and live checks share a suite, read the method names from
source first. Check imports, setup and teardown before invoking a runner,
even in discovery or list mode. Select the reviewed methods by full name
and confirm the runner reported exactly those cases. If a name changed,
inspect the replacement before using it.

Before running a Python test file directly, follow the script entry
point to the runner. For example, check that `unittest.main()` receives
the selected names and fail-fast option. A file that only declares test
classes can run imports and exit successfully with no tests. If the
runner is missing or replaces the arguments, inspect the intended
invocation in source. Keep the selection narrow and verify the report.

For `topal test`, [trace the final value](../topal-debug/references/toolchain.md#check-what-one-topal-test-can-start)
before running a case. One selected test can start a separate application.
For a hosted comparison, [review the selected source files](../topal-debug/references/toolchain.md#review-the-selected-source-files)
for each tool before the first run. Verify that every supported entry
point uses the intended fixture. Compiler metadata checked after a build
cannot establish which files the interpreter already evaluated.

Before running a test, check what the runner reports if an assertion fails.
For example, a Python test can include compiler diagnostics in its
failure message or display both byte sequences. Use [invented values](../topal-debug/references/toolchain.md#check-arithmetic-and-delivery-with-data)
even for the expected answer. If a failure would reveal private
state, stay with source review or isolate the comparison on fixed data.
Check the reporting helper too. A fallback that prints the last lines
of a failed run can expose the whole command or the input. Report the
case, [last confirmed stage](../topal-debug/references/toolchain.md#unexpected-hosted-exit)
and first missing or differing result. Keep raw output private even
when the report is incomplete.

For Cargo, review the package, target, enabled features and build steps
separately from the test body. Even a list request can compile a target
and run build scripts. With Rust's standard test harness, use `-- --exact`
and the full path of each reviewed test. Ordinary filters match substrings.
For example, `artifact::tests::` also matches `systems_artifact::tests::`,
which includes [building and publishing temporary artifacts](../../../src/topal-compiler/src/systems_artifact_tests_publication.rs).
Check names as well as counts. If the selection is empty or unexpected,
stop dependent work, check the module paths and report any extra effects.
The [compiler example](../topal-debug/references/toolchain.md#check-compiler-options-without-running-a-workload)
shows how to verify the target without broadening the run.

## Check where a run stops

After a safety interruption, follow each proposed output to its next
consumer. Check that the steps together answer an independent question
and leave out the paused operation, including prerequisites, cache
misses and cleanup. A useful review question is “If every generated file were
missing, what would run?” Answer from source. Leave existing files
intact. If the answer is uncertain, use the [direct comparisons](../topal-debug/SKILL.md#choose-the-evidence-first)
that can be established from the available records.

Review the proposed method on paper first. Would a missing report
start a producer? Would a mismatch schedule a retry? If so, read
the saved fields directly and report missing or stale evidence.
Leave automatic recovery off the path of an offline check.

For an offline reader test, verify the failure path too. Use a fixed missing
field or malformed value in a synthetic record. Keep the original file
intact. If testing a consumer with a mock, check that it reports the
missing evidence without calling the producer. Leave regeneration to
a separately assessed operation.

For a mock, follow the selected method to each call that could launch a
tool. Check where it looks up the function and when the mock takes effect.
A mock of a helper cannot intercept a direct call in another method or
an earlier import. If any path is uncertain, stay with source review.
See the [bounded runner example](../topal-debug/references/toolchain.md#check-a-refusal-without-starting-a-command).

Check loops, queued jobs and test framework behavior. For example,
[`topalc test --exact`](../topal-debug/references/toolchain.md#compiled-behavior-and-cost)
still runs two profiles by default, even if the first fails. In Python,
`unittest.TestCase.subTest` can record a failure and let the next iteration
start. To check a sequence of dependent profiles, replace the tool
and application calls with mocks. Let the first compiler mock report
success but supply no metadata. Expect one compiler call, no launch,
no second build and an error identifying the first profile. Repeat with
a mismatched [output digest](../topal-debug/references/toolchain.md#published-functions-and-build-inputs).
Use plain text as the output and vary the synthetic record. Keep the
launch mocked even for the matching control. Check every helper the
example uses. Single-file and directory tests can have different loops.

Keep dependent steps in one comparison that propagates the first
failure. Select fail-fast mode for a diagnostic batch when later cases
depend on earlier results. It cannot stop work that already started.
For a safety notice, [stop affected work](../topal-debug/SKILL.md#when-execution-is-unavailable)
regardless of the runner's exit status.

If the hosted program itself [exits unexpectedly](../topal-debug/references/toolchain.md#unexpected-hosted-exit),
check the runner with a simulated unsuccessful return after a matching
manifest. Verify one application call, no later profile and a failure
that names the stage. Keep all launches mocked. This checks the runner
without reproducing the termination.

If a later comparison reports unexpected application inputs, stop
before staging or running it. Check the fixture setup for files left
by an earlier batch. Give each batch a fresh temporary directory for
the application, libraries and outputs. Keep the empty-directory check
and leave unfamiliar files alone. To test isolation, mock both the
interpreter and compiler stages. Make the first batch agree and the
second disagree in the interpreter. Verify distinct directories, one
compiler stage and no third batch. See [source selection](../topal-debug/references/toolchain.md#review-the-selected-source-files).

Use an independent source or model check only when its effects are
known and it leaves any denied behavior out. Record which integration
checks remain open. Never count an omitted or blocked run as a pass.

For [guest records](../topal-debug/references/toolchain.md#check-a-guest-record-as-data),
report source selection, byte encoding and observed delivery separately.
Two implementations sharing the same constants can agree on the wrong
answer. Derive the expected bytes from the pinned contract and fixture.

## Select evidence for the claim

Use [Topal for helpers](../../../AGENTS.md#repository-helpers) and
[numbered work directories](../../../README.md#bounded-commands-and-work-directories)
for fresh validation inputs and outputs. A reused name can refer to
different content. Check the actual selection and keep the command
and its arguments visible for review.

| Claim | Useful evidence |
| --- | --- |
| Design or formal rule | Trace the requirement to the rule and back. Work through a valid example, rejection, boundary and interaction. Check for ambiguity and an observable diagnostic. |
| Language behavior | Run a shared `examples/language/` fixture and relevant `examples/language-diagnostics/` cases through affected tools. Check editor behavior and compare results across tools where supported. |
| Library or application | List and select the intended `.t` identities with `topal test`. Include the real usage scenario and an error path. |
| Rust implementation | Focus Cargo tests on the owning crate, then affected consumers. Check formatting, Clippy, build and workspace suites as applicable. Cargo and Topal source suites have separate owners. |
| Safety, concurrency or performance | Identify the invariant or metric, assumptions and counterexample. Use the relevant proof, model, litmus test or resource comparison. Report the exact target and limits of each observation. |
| Instructions or skills | Check discovery, syntax, links and authority. Walk through success, expected failure and unavailable prerequisites. Verify commands against this checkout and distinguish inspection from execution. |

Run memory-intensive checks through [the bounded runner](../../../scripts/run_bounded.py),
including Cargo formatting, builds, tests and Clippy. For a selection
question about the [self-check](../../../tests/standard-library/harness.t),
use just its file from the repository root. Expect exactly its path and
stop. A missing or unexpected result leaves selection unverified.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- target/debug/topal test --list tests/standard-library/harness.t
```

For a separate execution check, review the self-check and its result
type first. Expect one `PASS` for that path and zero failures.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- target/debug/topal test tests/standard-library/harness.t
```

To check which diagnostic the editor test expects, read the
[LSP transcript](../../../src/topal-lsp/tests/protocol.rs). The fixture
sends `#` on open and expects `E-UNKNOWN-TOKEN`. That answers the
expectation question. Verifying actual delivery would require the Rust
integration test, which starts a [language server](../../../src/topal-lsp/src/main.rs)
over standard input and output.

Use binaries built for the revision being verified. Check the selection actually
ran. For a failed check, inspect the baseline, expected result, setup and first
divergence before changing code or expectations. A refused start leaves the case
unrun. A cgroup kill fails validation. Investigate both without dropping the
wrapper or increasing its limit merely to pass. For a passing check, identify
which changed behavior it could miss and add focused evidence for material gaps.

Review the complete diff, including trace links and unintended semantic changes.
Report the revision, scenario or ID, method, result, limits and remaining human
decisions. Distinguish failed, inconclusive and unrun checks. Record risk and
actual review independence.

## Check for binary files

**Before staging**, review the exact paths, contents and provenance. Keep
only source and genuine text records. Leave binary fixtures, archives,
build products and encoded copies outside Git, even when a suffix or a
UTF-8 check would permit them. Git can store a blob as soon as it stages a
file. A pre-commit check comes too late to prevent that write.

From the repository root, use the [text checker](../../../scripts/check_text_files.py)
with individual, literal paths. Replace the examples with the reviewed files.
The preview is optional. The staging command always checks the entire batch
again and writes only the bytes it checked. If the branch predates
`--stage`, run a reviewed copy of the checker from a trusted revision
with the current repository root as the working directory.

```sh
rtk proxy python3 -B scripts/check_text_files.py --files -- AGENTS.md agents/README.md
rtk proxy python3 -B scripts/check_text_files.py --stage -- AGENTS.md agents/README.md
```

Use this procedure for every addition and modification, including conflict
resolutions. Do not use direct `git add`, automatic staging, path arguments
to `git commit`, `commit -a` or stashing unchecked files. For an intended
deletion of an already removed file, use `rtk git --literal-pathspecs rm --cached --`
with its exact path. For a rename, stage the destination as checked text
and record the deletion.

The checker expects regular files without links or content conversions.
It rejects common binary names, invalid UTF-8, non-text controls including
NUL, and recognizable gzip data encoded as Base64. Text checks cannot
identify every encoded artifact. Review what each file represents.
Preserve other people's staged changes and partial edits. Stop if a file
is refused or a tool would import unchecked content. Separate outputs
from sources and review the selection again. Never force or rename a
rejected artifact to get it into Git.

### Before importing history

Fetching can write blobs even without a checkout. Look up commit IDs
through PR metadata or `rtk git ls-remote` first. Reuse an existing
text review only for the exact commits it covered. A clean final tree
can hide an archive added and then deleted.

For unfamiliar history, verify the incoming commits outside the project
before importing them. Use a disposable repository with its own object
store. A linked worktree shares the project's objects. Review the source
and contents. Run the [history check](#before-committing-and-pushing)
there with a trusted copy of the checker. Cover all new ancestors and
merge results back to verified history. Import only the reviewed commit
IDs without extra branches or tags. Recheck any changed tip.

If only a source change is needed, review the plain text patch, apply it
to working files only and [stage the checked files](#check-for-binary-files).

### Before committing and pushing

As a second check, inspect the index before committing and the PR range
before pushing. Substitute the actual base for `origin/main` on stacked
branches.

```sh
rtk proxy python3 -B scripts/check_text_files.py
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B scripts/check_text_files.py --history origin/main..HEAD
```

The first check reads the index, including staged versions of files
edited again afterwards. The second includes deleted files and merge
results. These checks read Git objects as data. If a binary has already
entered history, stop publication and identify affected commits and
branches before proposing a history rewrite.

## Check open pull requests

Before opening a PR, include every open PR in the repository, even
drafts and branches without auto-merge. Check each current head against
its actual base. When changes overlap, also check whether they can land
together. Resolve conflicts on the branches in scope and verify the
result. Recheck if the base or either head moves.

Report conflicts, draft status, reviews and checks separately. A clean
merge with no reported checks leaves CI unconfirmed. Commit each stage
and push to the existing PR for that step, or open one if needed.
Preserve draft and auto-merge settings unless explicitly asked to
change them. Leave the merge decision to the human.

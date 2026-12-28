# Debug with Topal's own tools

[Choose the evidence](../SKILL.md#choose-the-evidence-first) before building
or running a tool. For a saved trace, read its fields directly. A missing
field leaves that observation open. For a new run, review the selected
inputs and use binaries from the revision under test. The examples assume
the repository root and Cargo's default debug output. Build only the tool
needed for the reviewed check through the [bounded runner](../../../../scripts/run_bounded.py).
The packages are `topal-interpreter`, `topal-debugger`, `topal-linter`,
`topal-build` and `topal-compiler`.

## Read a saved trace

For a question about an earlier run, read the saved JSON Lines as
data. Keep diagnostics separate. Never redirect a trace or console
transcript into [the debugger](../../../../src/topal-debugger/src/main.rs).
It can take commands from standard input with or without `--script -`.

For example, to check a recording of [basic history](../../../../examples/debugger/basic-history.t),
look for [`topal.test-trace/1`](../../../../src/topal-language/src/trace.rs)
with both `debugging` and `testing` in `profiles`. Compare these fields
within each event, in this order. Other events can occur between them.

| Event | Rule | Detail |
| --- | --- | --- |
| `binding.bind` | `TOPAL-SYN-BIND-001` | `answer` |
| `evaluation.add` | `TOPAL-NUM-ADD-001` | `Int` |

A binding alone leaves the addition unconfirmed. Stop at a missing,
malformed or conflicting record. A matching pair confirms the decisions
shown. To confirm the result `42`, check saved stdout from the same
run. A missing result stays unknown. See [TOPAL-INTP-MODE-003](../../../../src/topal-interpreter/se-requirements.md#topal-intp-mode-003--conformance-test-mode).

## Source behavior

The [debugger](../../../../src/topal-debugger/src/main.rs) creates a fresh
session in `prepare_debuggee`. It can load a module tree before reading
the first script command. At the end of recorded history, `live_source_step`
can evaluate more source. A script containing only `quit` still runs setup.
Review the [source and library root](#review-the-selected-source-files)
as well as the script. Never use a fresh session to replay a paused workload.

Choose one observation at a time. Stop on an unexpected result or safety
notice. These examples use fixed, self-contained Topal programs.

For a new interpreter run, compare stderr and stdout with the
[expected trace fields and result](#read-a-saved-trace).

```sh
rtk proxy target/debug/topal --test examples/debugger/basic-history.t
```

For navigation, check the [debugger tests](../../../../src/topal-debugger/tests/cli/language_example.rs)
first. The basic script steps back to `context.selected` and later
reaches line 8.

```sh
rtk proxy target/debug/topal-debug --script examples/debugger/basic-history.debug examples/debugger/basic-history.t
```

`topal --test` traces one program. [`topal test`](../../topal-verify/SKILL.md)
discovers and runs source tests. For interactive inspection, use a terminal
and omit `--script` and its argument. With redirected input, the debugger
can read commands from stdin. Use `source-step`, `where` and `bindings`
to locate a change, `history` and `why` for the decision, and `reverse-step`
to revisit it. Reuse the debug variant declaration from the
[example script](../../../../examples/debugger/basic-history.debug)
and use full command names. Keep the application source unchanged.
Reverse navigation revisits Topal state. It cannot undo
external effects, reverse compiled code or rewind a VM.

The [failure fixture](../../../../examples/debugger/failing-history.t)
deliberately uses the unbound name `missing`. Expect the interpreter to
fail with `E-UNBOUND-NAME`. Stop there for a diagnostic question.

```sh
rtk proxy target/debug/topal --test examples/debugger/failing-history.t
```

To check whether the debugger retains the earlier binding after that
specific language error, review the [failure script](../../../../examples/debugger/failing-history.debug).
It evaluates the fixture again. If the interpreter stopped for a different
reason, leave this comparison unrun.

```sh
rtk proxy target/debug/topal-debug --script examples/debugger/failing-history.debug examples/debugger/failing-history.t
```

The debugger should report `E-UNBOUND-NAME` and still show `answer = 40`.
The debugger session can succeed even when the program fails.

For ordering questions, follow the transaction through `message.sent`,
`task.state.replaced` and `message.completed`. The example ends with `3`.

```sh
rtk proxy target/debug/topal-debug --script examples/debugger/scripts/finish-and-reverse.debug examples/language/task-declaration-order.t
```

See the [debugger design](../../../../docs/debugger-scripting.md) and
[tool requirements](../../../../src/topal-debugger/se-requirements.md).
Check actual support before assuming a designed trace facility exists.

## Editor, lint and build selection

- **Editor** — Compare the same open buffer and language context. Check
  document revisions, CRLF and UTF-16 ranges. The [stdio transcript](../../../../src/topal-lsp/tests/protocol.rs)
  checks the diagnostic on open and a completion request. For stale findings
  after editing, run the [server test](../../../../src/topal-lsp/src/lib.rs)
  with `rtk scripts/run_bounded.py -- cargo test -p topal-lsp --lib change_replaces_content_and_close_clears_diagnostics`.
  This exercises the editor lifecycle without evaluating the program.
- **Lint** — Check selection with `rtk proxy target/debug/topal-lint --list`.
  This example opts into one heuristic for one run. Expect
  `L-DESIGN-PATTERN-AP-03`. Review the confidence and suggested correction
  before deciding whether the finding applies.

  ```sh
  rtk proxy target/debug/topal-lint --explain 'lang best-practice design-pattern ap-03-algebraic-state'
  rtk proxy target/debug/topal-lint --enable 'lang best-practice design-pattern ap-03-algebraic-state' --format json examples/linter/design-pattern-ap-03-boolean-state.t
  ```

- **Build** — For a trusted project containing `topal-build.json`, use
  `rtk scripts/run_bounded.py -- target/debug/topal-build --dry-run --source-root PROJECT --build-root BUILD --library-root library`
  with the project's actual source and build directories. It can create the
  build directory. It reports selected units without executing actions or
  publishing new state. Check timestamps, missing outputs and dependents
  against the [incremental fixtures](../../../../src/topal-build/tests/incremental.rs).

## Compiled behavior and cost

For a compiler rejection, start with the source span, rule ID and the
failed validation stage. If an artifact check reports only a generic error,
add a diagnostic for the mismatched field and a unit test with synthetic
metadata. Keep validation intact. See the [linker example](../../../../linux-kernel/labs/qemu/x86_64/debugging.md#narrow-the-question-before-choosing-a-run).

Use the executable comparison below only for ordinary hosted programs.
Keep freestanding guest code in the [kernel lab](../../../../linux-kernel/labs/qemu/x86_64/debugging.md).

For a selection question, read the [compiler runner](../../../../src/topal-compiler/src/test_runner.rs).
Its `--list` path returns before evaluating, building or running a program.
This example should print exactly the named identity. Stop here for selection
alone or if the result differs.

```sh
rtk proxy target/debug/topalc test --list --exact examples/language/exact-arithmetic.t
```

For a hosted execution comparison, review [the arithmetic example](../../../../examples/language/exact-arithmetic.t)
and check target qualification with `rtk proxy target/debug/topalc --list-targets`.
Use the qualified hosted target with the required LLVM tools installed.
The runner evaluates the source, builds under `target/topalc-regressions`
and runs the executable. `--exact` selects a case. Without an explicit
profile the runner tries both levels and continues after a failure.
Select one level when the next decision depends on its result.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- target/debug/topalc test --exact examples/language/exact-arithmetic.t --profile O0
```

Expect one `PASS O0::examples/language/exact-arithmetic.t` and zero failures.
Stop on a missing result, failure or safety notice. If the check passed and
the question requires an optimized comparison, select `--profile O2` separately.
Each pass establishes agreement with the interpreter on that example.
If only O2 differs, inspect the optimization plan with
`--explain-optimizations` on a bounded `topalc` compilation to a fresh output.
If both differ, check shared lowering, runtime and target assumptions first.
Agreement still needs a rule-derived expectation.

### Measure hosted LLVM text without running an application

For a question about compiler output size, start with the
[recorded counts](../../../../linux-kernel/step-4-root-block.md#keeping-only-the-field-reads-a-hosted-caller-uses).
The same fixed input and two compiler revisions can show how many bytes
one lowering change saves. A different input needs a new baseline.

If the question is whether a fixture change preserved the two measured
inputs, use the [source comparison](../../../../linux-kernel/tools/device-tree/README.md#compare-the-child-read-inputs).
Check its imports, fixed module paths and both caller builders through
the overridden `compare_text`. They must still use only invented data
and arithmetic. The source comparison reads the modules and prints the
two digests without staging files or starting a Topal tool. Compare each
digest to its own record and stop there. A match says nothing about
expected answers, compiler output or a missing execution result.

For the [seven-window ext4 comparison](../../../../linux-kernel/tools/device-tree/README.md#compare-the-seven-window-inputs-and-expected-answer),
check the two digests separately. One covers the caller and ten modules.
The other covers the expected bytes including the final newline.
Use the source comparison for this question. The similarly named LLVM
measurement builds the caller. A changed input can still ask for the
same answer, and a matching expectation leaves execution unverified.

If a fresh comparison is necessary, review the [child read fixture](../../../../linux-kernel/tools/device-tree/test_ext4_queue_file.py),
[selected modules](#review-the-selected-source-files) and
[measurement path](../../../../linux-kernel/tools/device-tree/README.md#measure-the-child-read-llvm-text).
Check that the helper still intercepts the comparison before either
interpreter and requests only hosted LLVM text. Review the
[compiler path](../../../../src/topal-compiler/src/toolchain.rs) too.
Even at `-O0`, `--emit llvm-ir` runs `llvm-as` and `opt` before
publishing text. Check that the selected path stops before object
generation and linking. Running the test by its name would build and
run applications. Stop at the verified counts. A missing compiler,
failed build or digest mismatch leaves the measurement open.
Use the Linux child RSS line only for the completed text build.
If the line is absent, leave the memory observation open. That counter
cannot identify a compiler phase, total simultaneous memory use or
why a different command ended. Neither the counts nor the counter
establish application behavior or a guest boot.

For an [optimized text question](../../../../linux-kernel/tools/device-tree/README.md#check-optimized-text-for-the-seven-reads),
check the input digest and the recorded profile first. A compiler
can select different passes at the same profile through explicit
controls. Check the [manifest provenance](../../../../src/topal-compiler/src/artifact.rs)
against the [selected pipeline](../../../../src/topal-compiler/src/optimization.rs).
Use the [mock checks](../../../../linux-kernel/tools/device-tree/test_ext4_measurement.py)
for a missing pipeline. A separate verified text result leaves
object generation, linking and execution unverified. It cannot
locate a failure in a different invocation.

### Check compiler options without running a workload

To check which profiles `topalc test` accepts, first read `Arguments::parse`
and its [unit test](../../../../src/topal-compiler/src/test_runner.rs).
This test passes strings directly to the parser. The adjacent `execute`
function compiles and runs an application. The parser test never calls it.
Check the [binary target](../../../../src/topal-compiler/Cargo.toml) and
[module declaration](../../../../src/topal-compiler/src/main.rs) on the
current revision. Cargo can build dependencies and the test harness before
the harness applies `--exact`.

```sh
rtk scripts/run_bounded.py -- cargo test --locked -j1 -p topal-compiler --bin topalc -- --exact \
  test_runner::tests::profile_selection_defaults_to_both_and_accepts_focused_runs
```

Expect exactly that one test. It checks the default, each supported
profile and rejection of `O3`. Stop there for an option parsing question.
If the test is missing, inspect the target and module path in source.
Dropping the filter would select unrelated tests. This check provides no
evidence about the generated program or guest behavior.

### Isolate a systems compiler decision

Read the failing expression and the stage in the saved report first.
For example, a hosted comparison reported `E-COMPILER-UNSUPPORTED`
for a decision matcher during compilation at `-O0`. The subject was
`true` and the first rule compared it with a computed Boolean.
Follow `analyze_decision` to `analyze_boolean_decision` in the
[compiler model](../../../../src/topal-language/src/compiler_model/analyzer_closes_proven_mutual_bounded_cycle.rs).
That path accepts literal Boolean patterns and `otherwise`. The
comparison reaches the unsupported matcher branch. This explains
the rejection without compiling again or inspecting a running system.

Check the runner's failure path before reporting which stages ran.
A compiler error alone says nothing about another profile or the cause
of a separate safety interruption. If a pause applies, keep it in force
even when the source explains a build failure.

If a pure function passes hosted tests but a systems profile rejects it,
check the declared types, supported operators and allocation rules for
that profile. Locate the first failing stage. A type or bounds question
can often be answered by an ordinary compiler unit test on a source
string. Check what the test builds before running it. Some tests in the
same module can continue through linking or guest execution.

For example, one directory reader asked whether the next record fits.
Adding a byte to 2⁶⁴ − 1 must exceed a 64-bit limit. Both hosted profiles
agreed, but the freestanding checker reported `expected numeric bound`.
Its arithmetic path was trying to bound the operands of Boolean `and`.
A single comparison worked as a control. The directory code used explicit
decisions supported by that profile. A separate rejection test checked
that the diagnostic named the unsupported operation.

If the question concerns code generation, check the compiler's structured
output and verify its freshly generated intermediate representation for
that pure function. Stop there when that answers the question. Record the
input domain and the bound separately from runtime measurements. This
check leaves linking, execution and live storage ownership open. If the
only available helper builds a sensitive workload, use the independent
source check and record the missing evidence.

### Check arithmetic and delivery with data

Separate the questions a kernel call raises. Does a range fit? Which
bytes did the owner select? Did the caller confirm the transfer? Check
the first disputed answer with ordinary Topal values. Review the entire
path from input to output. A helper that turns a number into a pointer,
uses it as a real descriptor or allocates the requested length changes
the experiment. Keep these cases in pure functions.

* For nonnegative inputs and a documented end limit `L`, calculate the
  expected result independently. First check `start <= L`, then compare
  `count` with `L - start`. At a toy limit of 8, the pairs `(7, 1)` and
  `(8, 0)` fit. The pairs `(8, 1)` and `(9, 0)` fail. Compare only the
  Booleans with the interpreter or the reviewed hosted comparison. No
  mapping, allocation of the range or system call is needed.
* For a directory cursor, use a small list of invented entries. Compare
  the selected bytes with a separate expected list. Supply an exact
  receipt, then a different list of the same length from the same
  starting state. Check both the reported count and the next index.
  An unconfirmed transfer must leave the index unchanged.
* For a procfs lookup, supply the bytes of `/proc`, a mount with object
  7 and a listing whose dot entry has inode 1. Expect the path to select
  object 7. In a second fixture omit the mount and check that the same
  selection is unavailable. Use an explicit empty process list to test
  an empty set. A missing list leaves process visibility unknown. Do
  not resolve the path on the host or read host processes to compute
  either the inputs or the expected result.
* For a process startup record, use an invented argument and an
  environment entry such as `K=1`. For a required sixteen-byte field,
  start with sixteen zeros. Drop the last byte in one case and replace
  it with 256 in another. Reject both changes. Keep address
  fields as numbers. Do not copy command lines, environment values or
  random data from a running process. This tests the layout and byte
  checks. The source of random bytes and actual delivery remain open.

Stop once the values agree, diverge or cannot be obtained. If the
available helper also starts a guest or performs real I/O on the test
values, stay with source and saved results. Record what remains open,
including actual access permissions, copy behavior and native execution.

### Check a storage request on paper

For an unexpected inode offset, draw a table with 16 slots starting at
byte 8192 in group zero. Each slot spans 256 bytes. With a fresh ticket
and room for one slot, inode 1 starts at 8192 and inode 13 starts at
11264. Inode 17 belongs to the next group. Reducing the available space
to 255 must also prevent a request for inode 13.

Compare these answers with the request calculation in source. Treat
the offset as a number throughout. A helper that opens an image, reads
a device or mounts a filesystem would go beyond this question. Stop
at the request, even if a test helper could also fulfill it. This leaves
allocation, delivery and the contents of any real filesystem open.

### Check a guest record as data

For a reported `uname` discrepancy, separate the following claims.

| Claim | Smallest useful check | Stop when |
| --- | --- | --- |
| The checkout declares the expected guest identity | Read the six `uname-` fields of the [guest handler](../../../../linux-kernel/kernel/arch/x86_64/toolchain-gate.t) as text. | All six agree, one differs, or the declaration is missing or ambiguous. |
| A data encoder preserves the layout | Compare its result on fixed values with an independent byte fixture. A pure Topal function can use the interpreter. Review any [hosted comparison](#published-functions-and-build-inputs) separately. | One byte differs, the complete records agree, or the encoder cannot be checked in isolation. |
| A guest application received those bytes | Read a matching saved observation with the same revision, inputs and profile. | The observation agrees, differs or is unavailable. A printed subset leaves the other fields open. |

For the x86-64 six-field profile each slot is 65 bytes. With `Linux`
first and `topal` second, expect five letters and 60 zero bytes before
`topal` at offset 65. In a synthetic copy, changing only byte 64 must
fail comparison even though both displayed names still look right.
Check all 390 bytes. A missing declaration on an earlier branch leaves
the source comparison unavailable. Never fill it from host identity.

Keep the input as data. Reading a handler does not require passing its
source to a compiler. Checking padding does not require an address, a
copy into another process or a guest build. Record delivery and access
checks separately and preserve any [existing pause](../SKILL.md#resume-from-evidence).

### Review the selected source files

Before using `topal`, `topal-debug` or `topalc`, read the caller and follow
its library declarations through the modules they reference. Check the [directory
loader](../../../../src/topal-language/src/modules.rs) as well. Directory
evaluation can include sibling modules even when the caller never names
them. Module initialization can run before the expression under study.
Do not use a trial invocation to discover what would run.

For `topal`, follow `evaluate_input` in the [CLI](../../../../src/topal-interpreter/src/main.rs).
File mode passes the configured library root to the [interpreter service](../../../../src/topal-interpreter/src/lib.rs).
Directory mode loads the module tree before evaluating `application.t`.
Check which root this revision passes to each phase and which declared
libraries it supports. A successful directory lookup can depend on a
sibling that a standalone file cannot see.

For example, to check a qualified call, use a temporary fixture with a
caller, a published arithmetic function and its declared helper that
adds one. Review all three files. With input 40 and two applications of
the helper, expect 42. A missing helper should end the comparison with
a dependency diagnostic. Inspect the declaration and configured root.
Do not widen the root to the whole checkout to make the name resolve.

For `E-UNSUPPORTED-LIBRARY`, compare which source owns each reference.
On revisions with `resolve_source_file`, the interpreter can follow a
module's declared dependencies. Earlier file loaders may only support
built-in libraries. Check the revision before assuming either behavior.
The [compiler frontend](../../../../src/topal-compiler/src/frontend.rs)
selects ordinary modules by their [complete path in the application](../../../../spec/compiler.md#topal-compiler-library-module-selection-001--selective-source-graph).
A library declaration alone cannot select a helper used only by another
module.

For example, a boot file binding can call a firmware decoder. To check
both functions, give the caller a direct decoder case with a fixed input
and an independent expected result. Check the original binding too.
Report the two direct calls separately from the original question of
whether an indirect dependency alone loads. If the task is to verify
indirect loading, keep that original caller unchanged.

If a file is unexpected, a path leads outside the reviewed inputs, or
the loader's behavior is unclear, stop before evaluation. Record the
unresolved input and what source inspection established. A fixture
can verify argument lookup. It cannot verify delivery in a guest.

### Check what one Topal test can start

Read `discover`, `run` and `execute_application_manifest` in the
[interpreter runner](../../../../src/topal-interpreter/src/test_runner.rs).
Discovery walks the supplied paths before `--exact` filters the names.
Supply a single reviewed file for one case. `--list` returns before
evaluation. `--jobs 1` serializes cases but the worker still takes
another case after a failure.

For a question about a possible second launch, follow the final value
in source and stop there. Compare two cases.

- The [self-check](../../../../tests/standard-library/harness.t) returns
  a constrained Boolean. It cannot select the application branch.
- The [application case](../../../../tests/advent-of-code/2025/day01-part1.t)
  binds `application` to [`std test application`](../../../../library/std/test.t).
  The helper returns the four strings recognized by the runner under
  [TOPAL-LIB-TEST-001](../../../../spec/standard-library.md#topal-lib-test-001--topal-test-descriptions).
  The runner reads the expected output, then starts another interpreter
  with the library root, application source and input. A missing expected
  file stops that launch. A comparison failure can print both outputs.

Resolve relative paths for the source, input and expected output from
the runner's working directory. Check all three files, library selection
and possible failure output before any execution. If a value or its
effects are unclear, or the child would repeat a paused operation,
leave the test unrun. A listing cannot establish application behavior.

### Published functions and build inputs

When a function works in one source file but fails as a library call,
check the [published interface](../../../../docs/modules.md#private-by-default)
before investigating execution. Keep the module intact. Joining its
declarations to the caller can hide a missing helper or a name collision.
For example, have a published function call a private helper defined
later in the same file. Compare the returned value with the expected
answer. Direct access to the private helper must still fail. A caller
with its own same-named helper must leave the answer unchanged.

For `E-DUPLICATE-BINDING` in a composed test, check the reported file
and line before changing either module. For example, the Device Tree
and open flag fixtures can each declare a local `decode`. In a combined
caller, keep distinct aliases or use the full module path. Use synthetic
tree data and flag words. Verify that both results contribute to the
comparison without reading firmware or opening the named file on the host.

For a question about an existing hosted output, read the
[compiler metadata](../../../../src/topal-compiler/src/artifact.rs)
beside it. For output `example`, read `example.topal.json`. No launch
is needed to check the [manifest](../../../../spec/compiler.md#topal-compiler-artifact-001--complete-native-manifest).

- Check the target and optimization level. Compare `source_sha256` with
  the exact application bytes and the ordered `dependencies` with the
  expected identities and hashes. A standalone example with no imports
  or linked libraries should have an empty list.
- For a locally built hosted program, check that `native_slices` names
  exactly one `executable` with the SHA-256 digest of the actual output.
  The compiler's `validate_slice` checks both the manifest and the
  matching payload. A matching source digest alone misses a stale output.

Use the [module selection rule](../../../../spec/compiler.md#topal-compiler-library-module-selection-001--selective-source-graph)
to explain an unexpected dependency. If the record is missing or differs,
keep the output unrun and check the selected inputs. Matching hashes can
show agreement with a record. They cannot establish the trustworthiness
of its producer, describe program effects or authorize execution.

If only the order differs, compare both lists with the
[source dependency rule](../../../../spec/compiler.md#topal-compiler-library-source-001--qualified-source-library-functions).
For example, `linux.boot-namespace` precedes `vfs.descriptor-arguments`
even when the caller uses a descriptor first. Check the expected names
before staging the fixture. A reversed expectation can be fixed from
source alone. If the compiler record is reversed, preserve it and
diagnose the producer. Sorting the observed record would hide the defect.
To test the reader, swap two entries in a synthetic record and mock
the application launch. Verify zero calls, then one mock call for
the correctly ordered control.

### Hosted driver decisions

For a driver decision that is already an ordinary pure Topal function, use
its hosted tests before considering a guest run. Keep guest executables and
device operations out of the host application. For example, the three-field
dependency policy should return `Defer` for `required resolved waiting`
and `InvalidInput` for `required resolved waiting extra`.

- Compare the typed decision with the text adapter on fixed synthetic data.
  If only the adapter fails, check tokenization and field count first.
- Check the result against the rule in the interpreter and at each supported
  hosted optimization level. Ensure the final expression actually calls the
  function. A successful build of declarations alone leaves behavior open.
- Include a small input that reaches the operation in question. For example,
  an empty node table can return `Empty` without testing register translation.
  Supply a synthetic child with a known local address and length, then check
  the translated result. A partial entry should leave the register description
  absent. Both checks use only the table data.
- If checking succeeds but output generation fails, isolate display with a
  small value of the same type. Compare the complete result, including empty
  lists, field order and repeated entries. Keep live provider state, device
  access and boot behavior explicitly unverified.

For a stateful decision, compare one typed transition with a short synthetic
event sequence that reaches it. For example, after a failed setup with
tickets 7 and 8 acquired in that order, confirming 8 leaves 7 outstanding.
Confirming 7 first must refuse the release and retain both tickets. Check
the state as well as the reason. If only the sequence fails, compare each
prefix to find the first difference in parsing or state propagation.
This tests bookkeeping without issuing any device operation.

When checking a consumer of tool output, supply synthetic replies at the
call boundary. Replace every call that would start a tool. Test both a
malformed reply and a valid reply at the wrong step. For example, a clock
registry may report `drained` after the last ticket is released. Supply
that same reply while the consumer still holds a ticket. Verify that the
consumer stops at the disagreement. Then supply the correct order and
check the final result. This checks the consumer only. The producer and
live delivery need separate evidence.

Keep recorded input separate from executable code. Check the
[interpreter mode](../../../../src/topal-interpreter/src/main.rs).
`topal APPLICATION INPUT` passes the input file's text to `solve`.
With no application argument, `topal` reads **source** on standard input.
When a test appends an expression to a temporary source copy for that
mode, use only fixed, reviewed examples.
Never interpolate a log, board property or other external value into source
or a shell command. If the harness accepts only source, reduce the question
to a synthetic case and report the original input as untested.

For a question about input preparation, test the formatter alone. Replace
the tool call with a mock and check one fixed example, including whitespace.
For a harness that accepts only a small alphabet, put an unsupported
character in the last record. Verify that the entire batch stops before
the mock is called. A character check cannot establish input provenance.
This test covers the harness only. Report tool execution separately.

For a cost regression, separate compile and execution measurements. Consult
the [resource baseline procedure](../../../../se/test-strategy.md) and use
`scripts/test_resource_usage.py compare` through the bounded runner with the
appropriate `--domain` (`rust`, `topal`, `interpreter` or `compiler`). These are
domain-wide measurements. Preserve existing baselines during diagnosis.

## Check a refusal without starting a command

To check whether a low memory budget stops validation, inspect the
[runner](../../../../scripts/run_bounded.py) and its [tests](../../../../scripts/run_bounded_test.py).
In `main`, budget calculation precedes the scope lookup, budget
message and workload launch. The tests replace the lookup, launcher and
memory reading before entering `main`. Only a temporary lock file is
needed. Check that this is still true before selecting the four methods.

```sh
rtk proxy python3 -B scripts/run_bounded_test.py -f -v \
  MemoryBudgetTests.test_refused_budget_stops_before_launch \
  MemoryBudgetTests.test_budget_message_can_precede_a_failed_launch \
  MemoryBudgetTests.test_budget_message_identifies_only_the_selected_scope \
  MemoryBudgetTests.test_child_result_survives_exit_status_conversion
```

With 8 GiB total and 1 GiB available, expect a refusal, no scope
identifier and zero mock calls. With 4 GiB available, the mock raises
`FileNotFoundError` in the second test. In the third, `main` returns
the simulated exit code 17. Both capture a scope and call the mock
once. Neither starts a process. The fourth test supplies signed child
results through the mock. A simulated `-15` and an exit status of
`241` must produce distinct reports. Success adds no result line.
No signal is sent. Stop here. These tests cannot explain a prior
interruption.

## Check one validation scope

Use the saved validation report and the [runner source](../../../../scripts/run_bounded.py).
Find the last confirmed stage. Keep the scope identifier private.
Treat it as data. Leave host logs, private work directories and the
original workload alone.

The runner reuses the lowest available [scope and directory numbers](../../../../README.md#bounded-commands-and-work-directories).
Keep the budget, launch and outcome together in the same report. A
matching scope name or scratch path in a different report cannot
identify the same invocation.

| Saved observation | What it establishes |
| --- | --- |
| The runner refused the budget with `insufficient available memory`. | The workload never started. |
| Only the budget and `scope=` line is available. | The runner chose a budget. It prints this line before the launch attempt. Startup is unknown. |
| The runner reported `direct child exited with status N`. | Its direct child exited with that status. The report alone does not establish that the workload started. |
| The runner reported `direct child terminated by signal N`. | Its direct child ended on that signal. The sender, cause, and state of any other process are unknown. |
| An interpreter comparison failed before compilation. | That comparison ran. Neither compiler profile is verified by it. |
| A saved resource report records `oom-kill` for this exact scope. | Validation failed in that scope. A peak, a return code alone or another scope cannot establish this. |

Read these messages only from the runner's own report. The outer
status alone can represent more than one child result. Never infer a
signal from a number in an older report. Keep a completed stage in
the workload's report separate from the direct child's result.

If evidence is missing, report the gap and stop. For a question about
the runner itself, use the [mocked comparison](#check-a-refusal-without-starting-a-command).
Keep a separate [safety interruption](../SKILL.md#resume-from-evidence)
paused regardless of the resource result.

## Unexpected hosted exit

Start with the existing assertion and runner source. Identify the last
successful comparison and the first missing answer. For example, if
`check_output` checked the manifest and then reported a negative return
code for the `-O0` program, the build finished. The application failed
and `-O2` remains unverified. The code alone cannot explain the cause.

If a report ends at the case name, only the start of the case is
confirmed. For a future permitted comparison, record a fixed label
after each successful check. For example, `[checked -O0 artifact]`
can confirm the manifest and digest matched. Without a result label,
the program's launch and answer remain unknown unless separately
recorded. Verify with mocks that a failed check prints no success
label. Keep commands, paths and payloads out of labels.

Read only the ordered labels for **one comparison** in the saved
report. A second case or batch starts fresh. For example, if the
first case ends in `[checked -O2 result]` and the next ends in
`[checked -O0 artifact]`, report the second case as missing both
compiled answers. A label inside quoted error text does not count.
If the boundary or origin of a label is unclear, leave that stage
unconfirmed. Do not rerun an interrupted operation to fill in gaps.

Leave the failed executable and any memory dumps alone. Keep the report
to the case name, stage, return code and expected observation. If a
[safety interruption](../SKILL.md#resume-from-evidence) was reported,
keep the affected operation paused even if a separate bug is found.

For an ordinary data comparison, follow the value from the Topal source
through the compiler's type selection. For example, compare the declared
type of a list element with the type used for equality. Use a fixed pair
of equal rows and one changed field to specify the intended result.
An interpreter answer can settle the source question. It leaves compiled
behavior open. After a source correction, review the changed comparison
and its inputs before validating it under the original limits.

## Interpreter stack failures

When a hosted comparison reports `has overflowed its stack`, identify
the failing process from the runner. If the interpreter stopped before
compilation, both compiler comparisons remain unrun.

Compare the recorded build of the failing tool with the fixture's
documented profile. A joint Cargo build can replace `target/debug/topal`
while rebuilding `topalc`. The path alone cannot tell you the Rust
optimization level used for the interpreter. The Topal application's
`-O0` and `-O2` labels describe a separate choice. If the build record
is missing, mark the profile unknown. Check the source call chain,
termination and input depth before changing the test.

For example, one `openat` test entered the pathname walker from inside
several base selection helpers. Returning the selected base first let
the caller enter the same walker after selection finished.
Compare the same path, object, owner state and failure cases with the
original limits. A passing example leaves the general stack bound open.
Keep a reported safety interruption [paused](../SKILL.md#resume-from-evidence)
even if a separate stack failure is understood.

## Hosted test timeouts

Read the runner's error and the order of its calls. Identify which step
exceeded its deadline and which later checks never ran. A timeout alone
cannot identify a safety interruption or a memory failure. For a reported
safety interruption, [leave the affected operation paused](../SKILL.md#when-execution-is-unavailable).

For an ordinary pure test, separate input conversion from the decision.
For example, compare a small fixed board supplied as typed bytes with
the same bytes supplied through the decimal input reader. Check that the
two decoded trees agree before comparing directory names. Keep time and
memory limits intact. A typed fixture can establish the directory behavior
while the text conversion remains unverified for the original case.
Record both outcomes. A smaller or faster case cannot establish the cause
of the timeout. The [directory cursor example](../../../../linux-kernel/labs/qemu/x86_64/debugging.md#check-a-directory-position-with-ordinary-topal-values)
shows how to test a separate decision using only sizes and outcomes.

# Topal

Topal is an experimental, general-purpose programming language built from a
small set of recursively composable concepts. Its source language is pure and
functional, while implementations may use mutation, in-place updates, and
parallel execution when doing so preserves the program's meaning.

## Why Topal?

Topal explores what a language can provide when safety, composition, explicit
effects, deterministic parallelism, and machine-checkable contracts are parts
of one coherent model. Its goals include:

- immutable source-level values with safe implementation-level optimization;
- total functions and explicit errors rather than exceptions;
- constraints, capabilities, dependent relationships, and proof evidence;
- deterministic concurrency with compile-time prevention of data races and
  deadlocks;
- explicit layouts and access rules for systems and hardware programming; and
- language semantics precise enough to support independent, interoperable
  tools.

Topal remains experimental, with a Rust reference toolchain and a
[compiler written in Topal under development](se/compiler-bootstrap.md).
Its `v0.1` (`design-0`) core is supported as the repository's
standard-library development and interoperability baseline; see the
[bootstrap contract](se/standard-library-bootstrap.md).

## Repository layout

- [`docs/`](docs/) contains the human-readable language design and is the
  authority for design intent.
- [`decisions.md`](decisions.md) records settled fundamental design decisions.
- [`FUTURE.md`](FUTURE.md) records deliberately deferred work.
- [`se/`](se/) contains system-engineering goals, requirements, validation, and
  traceability information.
- [`spec/`](spec/) contains the normative formal language specifications.
- [`agents/`](agents/) describes the agent roles used to evolve and verify the
  project.
- `src/` contains language tools, shared libraries, and their tests.

Repository-wide agent instructions live in [`AGENTS.md`](AGENTS.md). Each implemented
tool will carry its tool-specific requirements in an `se-requirements.md` file
in that tool's directory.

## Build

For the [first compiler bootstrap](src/topal-bootstrap/README.md), build
only `topal-bootstrap`. The current Topal compiler translates a small
subset of Boolean expressions and String functions. The commands below
still exercise the reference tools.

Build and test the workspace with Rust 1.97 or newer:

```console
scripts/run_bounded.py -- cargo build --workspace
scripts/run_bounded.py -- cargo test --workspace --all-targets
```

The Cargo command tests the Rust tool implementations and bootstrap boundary.
After building `topal`, run tests owned by Topal separately:

```console
scripts/run_bounded.py -- target/debug/topal test tests/standard-library examples/data-transfer
scripts/run_bounded.py -- target/debug/topal test tests/advent-of-code/2025
```

Use `topal test --list`, `--exact`, or `--filter` to select individual Topal
tests. These source tests are not aggregated into Cargo test cases.

### Bounded commands and work directories

Write repository helpers in Topal by default. A [Topal application](src/topal-interpreter/se-requirements.md#topal-intp-application-input-001--application-input-file)
can read a UTF-8 input file through `solve` and return a result.
The [bounded runner](scripts/run_bounded.py) stays in Python because
it must launch the first build, lock the host budget and start a
systemd user scope. The same command form works before and after the
build.

Topal can compute a memory budget or select the first unused number
from supplied data. The launcher must check the actual host while
holding a lock and claim a directory atomically. It also has to
forward a command's arguments and exit status. Script input provides
no such authority, and the [current C interface](spec/foreign-c.md#topal-c-abi-function-001--initial-function-subset)
only admits functions without observable effects. Calling a locally
built interpreter to set its own limits would also run that interpreter
before the limits take effect.

The runner takes the per-user lock, checks available memory and asks
`systemctl --user` for loaded validation scopes. It picks the lowest
free positive number, normally `topal-bounded-1.scope`. A previous
scope can linger while systemd collects it. A failed lookup or launch
stops the run. Scope names can recur, so keep each run's own report.

For disposable output, choose an existing, trusted parent directory.
The runner creates a private directory named `1`, `2`, and so on,
taking the first available number. Existing files, directories and
links are left alone. For example, run this twice from the root.

```sh
rtk proxy mkdir -p target/bounded-check
rtk scripts/run_bounded.py --memory-limit 512M --scratch target/bounded-check -- /usr/bin/printf '%s\n' '{scratch}' '{scratch}/two words'
```

With `--scratch`, the command gets that directory as `TMPDIR`.
The runner expands `{scratch}` alone or at the start of a
`{scratch}/...` path argument after the executable. It preserves
argument boundaries and does no shell evaluation. The runner removes
the directory when the command returns, including on failure. Keep
outputs you need elsewhere. Without this option, arguments and
`TMPDIR` pass through unchanged.

For inputs or outputs shared by **several steps**, reserve a directory
before preparing the files.

```sh
rtk scripts/run_bounded.py --reserve-dir target/bounded-check
```

This prints the absolute path and runs no workload. Use that returned
path for the reviewed inputs and later bounded commands. It remains
reserved until you clean up your own files and remove the directory.
An interrupted run can leave a slot occupied. Never assume a previous
slot is yours or reuse its contents.

## Use

The `topal` binary defaults to script execution from a file or standard input:

```console
cargo run -p topal-interpreter -- program.topal
cargo run -p topal-interpreter < program.topal
```

Use `--interactive` for a persistent exploratory session, and `--test` for
script execution with stable JSON Lines decision traces on standard error. The
`topal test` subcommand is the distinct Topal source test harness. The
implemented subset and mode contracts are recorded in
[`src/topal-interpreter/se-requirements.md`](src/topal-interpreter/se-requirements.md).

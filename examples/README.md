# Topal examples

This directory contains runnable programs, supporting modules and deliberate
diagnostic cases. They are both learning material and automated compatibility
fixtures.

Programs under `language/` demonstrate language features independently of the
tool which consumes them. The interpreter, source debugger, language server,
and future compiler conformance suites share these source files rather than
maintaining tool-specific copies. Run one with the interpreter from the
repository root using:

```sh
cargo run -q -p topal-interpreter --bin topal -- examples/language/exact-arithmetic.t
```

Every language-feature increment adds to a related shared example or introduces
a coherent new one. The interpreter executes every file, the language server
opens every file to check diagnostics and editor presentation, and applicable
debugger scenarios select the same file.

Source files remain under `debugger/` only when they demonstrate debugger
control, history, or failure behavior rather than a language feature. Debugger
command scripts are necessarily tool-specific and also remain there.

Programs under `language-diagnostics/` are shared malformed or failing language
examples. Tools use them to compare diagnostics and retained failure behavior;
they are kept outside the successful `language/` corpus intentionally.

The four `linter/*-rule.t` modules explicitly select the `lint` language variant.
`topal-lint` checks admission before contained rule execution. The other
three files demonstrate the source patterns those rules inspect. The
[Boolean decision](linter/design-pattern-ap-03-boolean-state.t) evaluates
to `true`. The [state Union](linter/design-pattern-ap-03-state-explosion.t)
and [protocol binding](linter/design-pattern-ap-04-boolean-protocol.t)
contain declarations only.

Programs under `data-transfer/` are executable, self-checking application
policies built over the source standard library. `firewall.t` introduces
bounded layered views. `packet-filter.t` develops that idea into a fail-closed,
batch-oriented filter with an established-flow fast path, ordered policy, IPv4
and IPv6 equivalence, and explicit slow path. `rest-controller.t` demonstrates
a REST API whose typed controller functions are embedded in an `Interface`
implementation while HTTP routing and response policy remain reusable.

These examples simulate semantic inputs so they run on every host. They do not
claim to open sockets, attach XDP programs, or benchmark the current runtime.
Native endpoint adapters can supply the same inputs without moving portable
policy out of Topal.

Run all self-checking standard-library and data-transfer sources with:

```sh
cargo test -p topal-language --test standard_library
```

Each data-transfer source explicitly declares `std`, so it can also be run or
debugged directly from the repository root:

```sh
cargo run -q -p topal-interpreter --bin topal -- \
  examples/data-transfer/rest-controller.t
cargo run -q -p topal-debugger --bin topal-debug -- \
  examples/data-transfer/rest-controller.t
```

Use `--library-root DIR` or `TOPAL_LIBRARY_ROOT` when the standard library is
not available as `library/` beneath the current working directory.

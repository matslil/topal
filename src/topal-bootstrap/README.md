# Building the first Topal compiler

The Rust builder accepts [bootstrap-compiler/2](../../spec/compiler-bootstrap.md)
as a private build argument. It shares only the Rust source and syntax
crates with the existing tools. Its input is the [compiler written in
Topal](../compiler/compiler.t). Its output is a native compiler that reads
new source from standard input and writes LLVM IR. It never evaluates
that input as commands.

## Reproduce the bootstrap

Use Linux x86-64, Rust 1.97 with the LLVM 22 tools component and GNU
assembler. Run from the repository root with the locked dependencies
available offline. For a fresh build with no earlier Topal executables,
use a new numbered directory under the ignored Cargo output directory.

```sh
rtk proxy mkdir -p target/bootstrap &&
work=$(rtk scripts/run_bounded.py --reserve-dir target/bootstrap) &&
rtk scripts/run_bounded.py --memory-limit 1455M -- cargo build --offline --locked -j1 -p topal-bootstrap --target-dir "$work/build" &&
rtk scripts/run_bounded.py --memory-limit 512M -- "$work/build/debug/topal-bootstrap" bootstrap-compiler/2 src/compiler/compiler.t "$work/topalc" &&
rtk scripts/run_bounded.py --memory-limit 512M -- "$work/topalc" < src/topal-bootstrap/tests/fixtures/xor.t
```

The last step emits a module with an `xor i1` instruction. Inspect
the process status before using any output. The caller owns the
numbered directory. Build artifacts, including the compiler and emitted
modules, stay outside version control.

```sh
rtk scripts/run_bounded.py --memory-limit 1455M -- cargo test --offline --locked -j1 -p topal-bootstrap -- --test-threads=1
```

The [bootstrap tests](src/stages.rs) compile the same compiler, give it
fixed fresh sources, verify the resulting LLVM modules with LLVM 22,
generate and link separate executables, then compare their complete
output. A failed stage stops that chain. The tests also exercise
unsupported compiler constructs, input rejection, and preservation of
an earlier output on failed verification.

## Current boundary

The compiler being built accepts the canonical header
`use language (version is v0.1)`, a line feed and one of two forms.
Use single spaces between words and an optional final line feed.

* An unindented Boolean expression uses literals, optional initial
  `not` and left-associated `and`, `or`, `xor` with literal right
  operands. The compiler emits Boolean operations, then converts
  the computed result to a display record. See [Boolean semantics](../../spec/type-system.md#topal-type-boolean-logic-001--eager-logical-application)
  and [application order](../../docs/syntax.md#expressions-and-application).
* The [String fixture](tests/fixtures/transform.t) declares
  `solve is fn (source : String) -> String` with a two-space indented
  body on the following line. The body combines the parameter and
  ordinary single-line literals with `concat`. Each use of `source`
  observes the same input. A closing quote ends the literal. A
  backslash is data and is encoded as a single byte in LLVM.
  The bootstrap test adapter observes the returned bytes directly,
  including an empty result. It checks the full 1 MiB output capacity
  and failure without partial output when the result exceeds it.

The compiler rejects its own source today. A successful bootstrap
test demonstrates the first native compilation chain. A self-build,
full compiler conformance and tool migration are [separate milestones](../../se/compiler-bootstrap.md).

The builder checks ASCII literal contents. It accepts a compiler file
up to 1 MiB with at most 64 nested delimiter pairs, 128 local or unpacked
bindings per function and 257 items per application. Names begin with
a lowercase ASCII letter and contain lowercase letters, digits and
hyphens. Revision 1 supports flat products of Strings. Revision 2 adds
String lists for tokens and scope entries, and comparison against bound
String values. The [Linux adapter](platform/linux-x86_64.s) handles
short reads and writes, interrupted calls and I/O failure (status 74).
It calls the typed Topal `solve` function. Compiler input is ASCII up
to 1 MiB with LF line endings and no NUL. Status 65 means invalid
input or an empty compiler module. Temporary
immutable values occupy a bounded arena for the life of one process.
A large input can exhaust the arena (status 71) before reaching the
input limit. Long concatenations share immutable subtrees. Byte traversal
and output flatten the tree with an explicit stack inside the same arena.
The compiler does not yet have source spans, general error reporting,
optimized output, DWARF or production artifact metadata.

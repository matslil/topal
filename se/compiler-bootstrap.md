# Building the Topal toolchain in Topal

## TOPAL-BOOT-001 — Compiler construction

Keep the Rust bootstrap compiler small enough to audit. Compile the
full compiler from ordinary versioned Topal source. Build every other
tool with that compiler. This implements `TOPAL-GOAL-TOOLCHAIN-001`,
`TOPAL-GOAL-NATIVE-001` and `TOPAL-GOAL-EVOLVE-001`. The
[standard library](standard-library-bootstrap.md) retains its own
language baseline. No change to a language version is implied.

| Stage | Source and builder | Evidence required to advance |
| --- | --- | --- |
| 0 | Build [the bootstrap compiler](../src/topal-bootstrap/se-requirements.md) with Rust. | A clean build needs no installed Topal, interpreter, compiler executable, generated source or checked-in binary. Reject unsupported input before publication. |
| 1 | Compile [the compiler](../src/compiler/compiler.t) with stage 0. | The resulting native program accepts fresh source and generates independently verified code. Exercise the compiler corpus, including negative cases. |
| 2 | Compile that same source with stage 1. Repeat with stage 2. | Compare the second and third builds under identical target, source paths and tools. Require reproducible output and independent language and diagnostic tests. A fixed point alone cannot prove conformance. |
| Tools | Build the shared source, syntax, semantics and artifact support in Topal, then build each consumer with the full compiler. | Require feature and diagnostic parity against the [coverage ledger](core-language-coverage.md), the [compiler roadmap](compiler-conformance.md) and each tool's requirements. |
| Retirement | Remove replaced implementations, helper scripts, test drivers and non-Topal runtime code. | Rebuild from clean sources, run conformance and interoperability tests, and audit file contents, generated sources, dependencies and linked artifacts. Resume kernel work only after this migration. |

Use the existing Rust tools as comparison oracles during migration.
Do not require them to run the new compiler. Move the interpreter,
test runner and debugger together with shared evaluation and trace
support. Migrate lint, language server, documentation, build, data
transfer, serialization and foreign interface tools with their existing
fixtures. Preserve their external formats. Migrate post-bootstrap
helpers including resource control and repository checks. Keep necessary
machine operations in target assembly behind typed Topal functions.
Only the bootstrap compiler can depend on Rust and only its indispensable
bootstrap helpers may use Python. LLVM, the assembler and linker remain
external build tools under the [target contract](compiler-architecture.md).

## Choosing the profile

Version the [private profile](../spec/compiler-bootstrap.md) separately
from the source language. Start with the operations used by the compiler
source. For each addition identify a concrete missing operation, compare
an encoding with existing constructs, and add acceptance and refusal
tests. Remove unused operations. Before freezing a revision rebuild
the whole compiler and document the need for each retained construct.
Test a profile upgrade against the old compiler source or retain the
old bootstrap revision for that source. Never silently reinterpret a
released profile. Applications, libraries, other tools and the kernel
must remain independent of profile membership and revision.

The [second profile](../spec/compiler-bootstrap.md) built the first
self-hosting compiler. Revision 3 builds the UTF-8 reader.
The minimum subset for full language coverage
remains provisional. Track it separately from the set of programs the
resulting compiler can compile.

| Construct used to build the compiler | Current user in the [compiler source](../src/compiler/compiler.t) |
| --- | --- |
| Functions in dependency order, prefix and infix calls | Parse an operand, then combine the stream state with one character. |
| String and Character, tagged and plain literals, concatenation | Read tokens and construct LLVM text from known templates. |
| Positional products and destructuring | Carry parser phase, current word, previous result and instructions without mutable variables. |
| Local bindings | Share a generated instruction name between the line and its successor. |
| Ordered comparisons and a fallback | Dispatch by token and reject unsupported input. |
| Left fold over scalar characters | Traverse the input once in source order. |
| List String, prepend, ordered fold and decomposition | Retain token streams and pending expressions across nested products and calls. |
| Bound String comparison | Resolve function and local names and recognize closing literal tags. |
| UTF-8 byte count as a decision subject | Count bytes in generated LLVM String constants while traversing Unicode scalars. |

The revision 2 compiler needed no numbers. Its scalar counter could
also count bytes because the input was ASCII. In revision 3 a scalar
can require four bytes. The compiler tests widths 1, 2 and 3 and uses
the fallback for 4. It still needs no general numeric operations,
recursion, general indexing,
imports, user-defined type declarations, generics, effects or inline
assembly in its Topal source. It constructs LLVM text for the target
runtime. Only the bootstrap compiler uses Rust for frontend checks and
lowering. The existing Rust reference tools remain during migration.

The [fixed-point test](../src/topal-bootstrap/src/stages.rs) compares
successive LLVM modules and static executables. It covers the actual
compiler source, including String literals containing LLVM text.
Further work includes full Unicode and source position support, general
diagnostics, remaining type and effect rules, module resolution and
the native publication and debug contracts.

## Route to a self-build

1. Use the [bootstrap checks](../src/topal-bootstrap/README.md) to
   establish an independent working chain for closed expressions
   and a String function applied to fresh input.
2. Replace the first token scanner with a source reader that handles
   source normalization, spans, layout, comments and tagged literals.
   Compare the tokens of the entire compiler source with the shared
   syntax implementation. Preserve the existing expression checks.
3. Implement name binding, positional products, String operations,
   decisions and function calls in the Topal frontend. Exercise the
   checked function graph and invalid programs independently of LLVM.
4. Implement the fold, storage and entry conventions in Topal. Test
   the complete profile on independent sources. Verify the emitter's
   output, errors, cleanup and determinism before the first self-build.
5. Demonstrate the stage 2 fixed point. Then extend the compiler to the
   [remaining language obligations](compiler-conformance.md) and migrate
   tools against their own requirements, including the host interfaces
   needed for builds, diagnostics and resource limits.

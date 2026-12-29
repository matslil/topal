# Rust bootstrap compiler

## TOPAL-BOOT-COMP-001 — Private compiler input

Implement [TOPAL-BOOT-001](../../se/compiler-bootstrap.md) for a single
explicit [profile revision](../../spec/compiler-bootstrap.md). Reuse
source decoding and syntax. Check the entire program, including
unselected decisions and unused functions. Reject unsupported constructs,
unbound names, mismatched calls and incomplete return paths. Bind each
source name before lowering. Do not invoke a Topal interpreter or the
reference compiler. Preserve ordinary language semantics within the
selected subset.

## TOPAL-BOOT-NATIVE-001 — Build the compiler executable

Use the [qualified target](../../se/compiler-architecture.md) and LLVM
22 verifier, static PIE and private process entry. Preserve command
failure and publish only a completely linked executable. Take compiler
input as data. Keep machine operations at the platform boundary.
Test the generated compiler with new source, verify its generated
module, and run a separately compiled program on different inputs.
No stage may depend on the result of a failed earlier stage.

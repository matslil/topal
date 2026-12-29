# Topal compiler written in Topal

## TOPAL-SELF-COMP-001 — Compile new source

Implement [TOPAL-BOOT-001](../../se/compiler-bootstrap.md). Compile
ordinary versioned Topal programs to checked LLVM for the qualified
target. Follow the [compiler requirements](../topal-compiler/se-requirements.md)
and [compiler specification](../../spec/compiler.md) as coverage grows.
The private build profile constrains only the source used to construct
the compiler. An unsupported input must fail before producing output.
Neither a fallback to the Rust compiler nor invocation of the interpreter
is permitted. Verify the resulting module before native use.

# Finishing the Topal compiler

This is the implementation checklist for [TOPAL-SELF-COMP-001](se-requirements.md).
Use the [bootstrap order](../../se/compiler-bootstrap.md), the five
[parity gates](../../se/compiler-parity-plan.md), the detailed
[roadmap](../../se/compiler-conformance.md) and the
[coverage ledger](../../se/core-language-coverage.md). A completed Rust
compiler row identifies behavior to reproduce. It supplies no evidence
about [compiler.t](compiler.t).

## Example milestone

All 44 [bootstrap tests](../topal-bootstrap/src/stages.rs) passed on
Linux x86-64. Stages 2 and 3 produced identical LLVM modules and native
executables. The [rebuilt compiler check](../topal-bootstrap/src/stages/inventory.rs)
accounted for every one of the 365 Topal sources in [examples](../../examples).

| Source group | Native programs | Other checks |
| --- | ---: | --- |
| Shared language | 322 | All 306 original paths and 16 later additions |
| Advent of Code | 23 | Golden answers and changed inputs after linking |
| Data transfer | 3 | Source dependencies and policy results |
| Directory applications | 2 | Two companion modules compiled with their callers |
| Debugger | 3 | One expected failure |
| Linter | 1 | Six declaration files also run unchanged and with explicit callers |
| Language diagnostics | 0 | Two expected failures |

The 354 programs and six declaration files produced the expected
output. All three intentional failures exited 65 with no LLVM output.
See the [build instructions](../topal-bootstrap/README.md#reproduce-the-bootstrap)
to repeat the checks. The separate standard-library tests, public
interfaces and production qualification remain open. Multi-file cases
use explicitly supplied source sets and the application input adapter
currently accepts ASCII.

## Starting evidence

At `e2a60ccdc830` the private revision 3 builder constructs a Linux x86-64
compiler from Topal. Repeated builds agree on the LLVM and executable
bytes. The [stage tests](../topal-bootstrap/src/stages.rs) exercise 76
distinct shared language examples. Of the 306 in the parity plan's
original inventory, 75 have this evidence. The checkout has 322, leaving
246 without this evidence. An untested program may already work.
Count paths once across the stage tests and their submodules. Compare
them with tracked paths in [language](../../examples/language), including
additions since the parity plan. Review new sources before executing them.

Keep the two [diagnostic inputs](../../examples/language-diagnostics),
three [transfer programs](../../examples/data-transfer), 23
[application tests](../../tests/advent-of-code) and 25
[library tests](../../tests/standard-library) separate. Track the exact
file, revision, expected result or rejection, actual stage, and any
authority or target limitation. Synthetic tests and rejected programs
never increase the count of successful shared programs.

## Work in dependency order

1. **Keep the self-build reproducible as it grows.** Measure compiler
   source and emitted module size, avoid retaining temporary comparisons
   and redundant LLVM values, and test the resource boundaries in
   [TOPAL-BOOT-PROFILE-004 through 008](../../spec/compiler-bootstrap.md). Rebuild
   twice after stage one and compare both outputs. Before exceeding a
   private limit, assess a smaller encoding or separate compilation.
   Record a concrete need and compatibility tests for any profile change.
2. **Finish the checked front end and runtime (gate 1).** Start with
   nominal Union construction and exhaustive decisions
   (`TOPAL-COMPILER-SUM-001`), then Variant, equality, records, nested
   products and Result/Error. Use one representation description for
   constructors, signatures, projections and display. Add source spans,
   revision and feature selection, lossless Unicode syntax and structured
   diagnostics shared by later passes. Separate checked names, types,
   constraints, effects and control flow from emission. Complete exact
   numerics, recursion and termination, higher-order calls, patterns,
   generic specialization, ranges, containers and generators. Close each
   row against the [specification](../../spec/compiler.md), including
   unused bodies, negative inputs and interactions between features.
3. **Compile programs across files (gate 2).** Resolve explicit roots,
   imports and published names, preserve per-file context, specialize
   reachable library code, and report dependency and cycle errors. Emit
   and consume public interfaces, GEIR and separate compilation metadata.
   Compare standalone, library and application builds, including stale
   and incompatible inputs. Run the transfer, library and application
   inventories with reviewed inputs.
4. **Implement effects and targets (gate 3).** Check authority, resource
   lifetimes and typed boundaries before lowering. Cover tasks, streams,
   scheduling, time, layouts, locations, platform adapters and the
   systems profile. Compare deterministic observations and failure paths.
   Trace each target restriction to its rule and keep unqualified targets
   explicit. Keep machine operations behind typed Topal functions.
5. **Complete assurance (gate 4).** Carry contracts, evidence, contexts,
   information flow, introspection and serialization through checking,
   specialization, execution and artifact interchange. Compare success,
   failure, provenance and external bytes against the corresponding
   library and transfer cases.
6. **Qualify the full compiler (gate 5).** Audit every applicable
   [compiler requirement](../topal-compiler/se-requirements.md) and
   rule against executable evidence. Verify CLI behavior, diagnostics
   with locations and no partial publication, LLVM verification, O0
   static PIE, dependency freedom, DWARF and debugger observations,
   artifact metadata and each optimization level's disposition under
   the [target contract](../../se/compiler-architecture.md). Compare
   the entire current inventory with the reference tools. Record compiler
   build, compilation and execution resource results separately. Repeat
   from clean sources without an installed Topal. Any unexplained gap
   leaves this gate open.

## Evidence for each commit

Use the [bounded build and test commands](../topal-bootstrap/README.md).
Add explicit positive and negative inputs to the bootstrap conformance
tests. Compare the first and final compilers with independently derived
answers, inspect the affected IR, verify it before native execution and
stop a dependent chain at its first failure. Record the scope and the
next open case below. Preserve previously passing cases and review
the whole change against the owning stable IDs.

Keep the implementation in Topal. Rust is confined to the bootstrap
compiler. A comparison oracle must never be needed to run the new
compiler. Once the compiler is qualified, use it for the other tools,
then migrate helpers and retire the superseded code as specified by
`TOPAL-BOOT-001`. Kernel work stays paused through that migration.

## Implementation log

* **Step 1, temporary storage and IR size.** The
  [comparison regression](../topal-bootstrap/tests/fixtures/comparison-space.t)
  exhausted the original arena with exit 71. Both code generators now
  finish 65 equal and 65 unequal comparisons of 1 MiB values. Directly
  naming the first product field and shortening immutable copies reduced
  the self-build IR from 889,839 to 844,513 bytes on the same runtime.
  The fixed point still holds. Continue measuring as step 2 adds code.
* **Step 2, nominal Unions.** [Stage checks](../topal-bootstrap/src/stages/unions.rs)
  add four shared programs for decisions, state transitions and early
  return. The total is 80 of 322, including 76 of the original 306.
  Check tag and slot order, active-only projection, distinct types and
  arm-local names in addition to the interpreter results. Continue with
  equality and positional Variants. General payloads, debug rendering
  and structured diagnostics remain open.
* **Step 2, positions and equality.** The
  [nominal sum fixture](../topal-bootstrap/tests/fixtures/nominal-sums.t)
  checks `TOPAL-TYPE-VARIANT-001` and `TOPAL-COMPILER-SUM-EQUALITY-001`
  with repeated classifiers, distinct positions, display and both
  equality operators. The [return example](../../examples/language/function-return-variant-constructor.t)
  brings the total to 81 of 322, including 77 of the original 306.
  The full reader comparison first exhausted its arena while framing
  tokens. Reuse single-digit counters and keep comparing every token.
  Next address nested positional products, including payloads, exact
  private struct boundaries and recursive equality.
* **Step 2, two-field products.** The
  [pair fixture](../topal-bootstrap/tests/fixtures/pair-equality.t)
  covers the scalar pair cases of `TOPAL-COMPILER-TUPLE-RESULT-001`,
  `TOPAL-COMPILER-TUPLE-PARAMETER-001` and
  `TOPAL-COMPILER-TUPLE-EQUALITY-001`. Check that both operand calls
  precede projection and that neither construction nor comparison
  allocates a pair cell. The compiler now exercises this representation
  on its own String pairs. The shared example count is unchanged.
  Nested and wider products still need a structural classifier and
  exact field paths across construction, calls, matching and display.
* **Step 2, nested pairs.** The
  [parameter example](../../examples/language/tuple-function-parameters.t)
  and [Union payload example](../../examples/language/unions-and-recursive-products.t)
  bring the total to 83 of 322, including 79 of the original 306.
  [Stage checks](../topal-bootstrap/src/stages/products.rs) cover
  exact private prototypes, source-ordered overloads, typed discards,
  field paths, repeated Variant classifiers, active payload equality
  and rejection of mismatched shapes, including in unused functions.
  Nested fields currently have two children and scalar leaves. Wider
  products, Records, nested patterns, Tuple decision joins and debug
  descriptions remain open. The self-build also exposed a difference
  between folding a named List and folding a computed List.
* **Step 2, computed List folds.** The compiler now folds the
  computed field order directly when assigning nested projection
  paths. This previously triggered a second compilation attempt
  and exit 71 on the complete compiler source. Keep the revision 3
  resource limits. The [fold fixture](../topal-bootstrap/tests/fixtures/computed-folds.t)
  checks receiver and seed order, empty input, typed state and a
  product result under `TOPAL-COLLECTION-FOLD-001`. The shared count
  is unchanged. Continue with anonymous product patterns.
* **Step 2, anonymous product patterns.** The
  [shared example](../../examples/language/anonymous-product-functions.t)
  brings the total to 84 of 322, including 80 of the original 306.
  [Nested patterns](../topal-bootstrap/tests/fixtures/product-patterns.t)
  exercise `TOPAL-COMPILER-ANONYMOUS-PRODUCT-001` and
  `TOPAL-COMPILER-ANONYMOUS-NESTED-PATTERN-001`. Check source arity,
  both nesting directions, a passed Function, a returned Function,
  exact capture order and projections of one call result. The combined
  fixture required preserving one-byte Completed and Effect fields
  among wider results. Repeated names and captured results remain open.
* **Step 2, repeated scalar bindings.** The
  [identity fixture](../topal-bootstrap/tests/fixtures/repeated-scalars.t)
  covers the scalar leaves supported by nested pairs under
  `TOPAL-COMPILER-ANONYMOUS-REPEATED-PATTERN-001`. Test the first
  binding, ordered guards before the body, rejection of mismatched
  classifiers and the exact native failure status and diagnostic.
  The shared count is unchanged. The shared repeated-pattern program
  also needs Function identity. The nested-pattern program needs a
  captured Function result. Both remain outside the count.
* **Step 2, a captured Function result.** The
  [nested pattern](../../examples/language/nested-anonymous-patterns.t)
  and [result chain](../../examples/language/function-result-chains.t)
  examples bring the total to 86 of 322, including 82 of the original
  306. The [factory fixture](../topal-bootstrap/tests/fixtures/captured-results.t)
  tests `TOPAL-COMPILER-FUNCTION-CAPTURE-RESULT-001` and
  `TOPAL-COMPILER-FUNCTION-RESULT-CHAIN-001` with a scalar or Tuple
  input. Check one evaluation per capture, multiple calls to the
  same factory, aliasing, local and static factories, arity display
  and immediate application. Multiple captures and transitive
  forwarding still need exact result and parameter representations.
* **Step 1, remaining output capacity.** After the captured-result
  increment the compiler emitted 1,034,105 bytes of LLVM. Reusing the
  SSA operands of immutable local String and List String bindings
  reduced this to 1,008,400 bytes, leaving 40,176 bytes in revision 3.
  The executable grew from 370,512 to 371,912 bytes. The
  [binding fixture](../topal-bootstrap/tests/fixtures/binding-reuse.t)
  checks matching and folding across aliases under
  `TOPAL-FUNCTION-LOCAL-SCOPE-001`. Keep explicit transports for
  captures and root data. The next step 2 cases include multiple
  returned captures, Records and Result/Error. Recheck module size
  and the full reader for each increment. Neither the executable size
  nor the module size alone measures compiler working memory.
* **Step 2, two captures and forwarding.** The
  [shared example](../../examples/language/capturing-function-results.t)
  brings the total to 87 of 322, including 83 of the original 306.
  The [order fixture](../topal-bootstrap/tests/fixtures/capture-order.t)
  exercises `TOPAL-COMPILER-FUNCTION-CAPTURE-RESULT-001` with declaration
  order opposite to capture order. Check distinct invocations, a mixed
  Completed and Int result, and one direct identity call with both
  captures. Reject missing or mismatched forwarding and local name
  escape. General transitive forwarding, captures from local expressions
  and debugger frames remain open. The self-build emits 1,028,892 bytes
  of LLVM, leaving 19,684 bytes for growth.
* **Step 1, wide internal products.** Read the first pointer in an
  existing private product cell directly. Use one naming rule for
  unpacking and reusing a prefix. The [product check](../topal-bootstrap/src/stages.rs)
  verifies both projections and reconstruction with one changed field.
  The self-build fell to 990,751 LLVM bytes and 367,816 executable
  bytes from 1,028,892 and 378,736 respectively. This still leaves
  wider native Tuple boundaries under `TOPAL-COMPILER-TUPLE-PARAMETER-001`
  open. They require non-packed structs in place of product cells.
* **Step 2, root namespace values.** The [namespace checks](../topal-bootstrap/src/stages/roots.rs)
  add eight programs for a total of 95 of 322, including 91 of the
  original 306. They exercise `TOPAL-COMPILER-ROOT-NAMESPACE-001`,
  `TOPAL-COMPILER-NAMESPACE-FUNCTION-ALIAS-001`,
  `TOPAL-COMPILER-NAMESPACE-DATA-001` and `TOPAL-COMPILER-NAMESPACE-USE-001`.
  The [snapshot fixture](../topal-bootstrap/tests/fixtures/root-snapshots.t)
  checks one initializer, a typed alias, a chain and a direct static
  call. A separate native block-shadowing check uses the specified
  qualified identity. The reference interpreter rejected that local
  redeclaration with `E-DUPLICATE-BINDING`. Split overload sets, Scope
  parameters, structured diagnostics and debugger evidence remain open.
  The compiler emits 1,010,085 bytes of LLVM for its own source.
* **Step 2, local Records.** The [reconstruction example](../../examples/language/record-reconstruction.t)
  brings the total to 96 of 322, including 92 of the original 306.
  [Record checks](../topal-bootstrap/src/stages/products.rs) exercise
  `TOPAL-SYN-GRAMMAR-001`, `TOPAL-TYPE-PRODUCT-001`,
  `TOPAL-COMPILER-RECORD-001` and `TOPAL-COMPILER-RECONSTRUCT-001`.
  Equivalent inferred and explicit fields produce identical LLVM.
  Check type errors even in unused bindings, exact evaluation order,
  immutable updates and display order. The legacy interpreter needs
  parentheses around some selected arguments and rejects explicit
  classifiers. Keep those comparisons open alongside general Record
  expressions, equality, boundaries and diagnostics. The compiler
  emits 1,039,706 LLVM bytes, leaving 8,870 under revision 3.
* **Step 1, compiler output capacity.** The previous prefix reduction
  saved 38,141 bytes. The namespace and Record changes then used
  48,955 bytes. Further shortening private names would buy limited
  space. Separate compilation still requires the checked interfaces
  of step 3. [Revision 4](../../spec/compiler-bootstrap.md#topal-boot-profile-004--bootstrap-compiler4-provisional)
  keeps the same source subset, input and arena. Its private entry
  allows a 2 MiB module. Both revisions rebuilt the 357,793-byte
  compiler source with a 1,039,921-byte revision 4 module.
  [Stage checks](../topal-bootstrap/src/stages.rs) exercise exact
  output bounds and rejection one byte over for both emitters and
  all four compiler entries, including the 1 MiB transform boundary.
  The Rust-built stage now checks the output length before flattening
  too. Previously only the Topal-generated adapter enforced that limit.
* **Step 1, scalar traversal space.** The first build with Scope
  parameters exited with status 71 in stage one. Sharing immutable
  one-byte characters across folds let the same program reach the
  fixed point within the existing 128 MiB arena. Check both emitters
  against [nine full traversals](../topal-bootstrap/tests/fixtures/scalar-space.t)
  under `TOPAL-BOOT-PROFILE-003`. Without reuse, aligned scalar cells
  alone would occupy 144 MiB. Keep multibyte widths and values intact.
* **Step 2, unary Scope parameters.** The
  [shared example](../../examples/language/namespace-function-parameter.t)
  brings the total to 97 of 322, including 93 of the original 306.
  The [forwarding fixture](../topal-bootstrap/tests/fixtures/scope-parameters.t)
  exercises `TOPAL-COMPILER-NAMESPACE-BOUNDARY-001`. Compare a live
  root and an earlier alias, including an unused one-byte field and
  a qualified overloaded call. Check direct private calls, the full
  ordered signature on both forwarding edges, one initializer and
  stale data and function rejections. General bodies, packages,
  split overloads, diagnostics and debugger evidence remain open.
* **Step 2, fundamental Type and layout policy values.** The
  [constant checks](../topal-bootstrap/src/stages/singletons.rs)
  cover the seven [Type objects](../../examples/language/type-values.t),
  seven policy families and the previously uncounted empty Effect
  example. All twelve additions match the interpreter. This brings
  the total to 109 of 322, including 105 of the original 306.
  Exercise `TOPAL-COMPILER-TYPE-VALUE-001`,
  `TOPAL-COMPILER-LAYOUT-POLICY-001` and
  `TOPAL-COMPILER-EFFECT-EMPTY-001` with overloaded calls and negative
  classifier tests. The self-build emits 1,076,177 LLVM bytes. Debug
  views, general static introspection and layout construction remain open.
* **Step 2, qualified error codes.** The
  [arithmetic](../../examples/language/arithmetic-error-codes.t) and
  [generator](../../examples/language/generator-error-codes.t) cases
  bring the total to 111 of 322, including 107 of the original 306.
  The [combined fixture](../topal-bootstrap/tests/fixtures/error-codes.t)
  checks the four sealed arithmetic tags through scalar `ErrorCode`
  calls, mixed product display and the distinct generator type.
  Reject incomplete names and cross-vocabulary equality under
  `TOPAL-COMPILER-ERROR-CODE-001` and
  `TOPAL-COMPILER-GENERATOR-ERROR-CODE-001`. Structured Errors,
  Result propagation, generator control and debugger views remain open.
* **Step 2, static views and effect bounds.** The
  [introspection](../../examples/language/static-introspection.t) and
  [empty bound](../../examples/language/function-effect-bound.t) programs
  bring the total to 113 of 322, including 109 of the original 306.
  The [stage checks](../topal-bootstrap/src/stages/singletons.rs)
  compare full modules after erasure, inspect all four numeric Version
  fields and reject runtime use of static objects, ambiguous views,
  misplaced and nonempty bounds. This exercises
  `TOPAL-COMPILER-STATIC-INTROSPECTION-001` and
  `TOPAL-COMPILER-FUNCTION-EMPTY-EFFECT-001` in the empty-feature v0.1
  context. The self-build emits 1,112,956 LLVM bytes. General views,
  later contexts, effect inference beyond the pure subset, structured
  diagnostics and debugger evidence remain open.
* **Step 2, immutable defining contexts.** The
  [direct](../../examples/language/constructed-context.t) and
  [forwarded](../../examples/language/defining-context-forwarding.t)
  examples bring the total to 115 of 322, including 111 of the
  original 306. The [mixed fixture](../topal-bootstrap/tests/fixtures/context-selections.t)
  checks `TOPAL-COMPILER-CONTEXT-CAPTURE-001` and
  `TOPAL-COMPILER-CONTEXT-CAPTURE-FORWARD-001`. Keep source positions
  across declaration ordering. Verify separate ordered groups for
  context and live selections, omitted unused fields, one initializer
  and rejection of later bindings. The self-build emits 1,120,428 LLVM
  bytes. Overloaded and recursive environments, constructed packages
  and debugger frames remain open.
* **Steps 1 and 2, diagnostics on rejection.** A nonempty `solve`
  result denotes a module. Returning a report there would send it to
  LLVM, and returning a pair would break existing compiler entries.
  [Revision 5](../../spec/compiler-bootstrap.md#topal-boot-profile-005--bootstrap-compiler5-provisional)
  keeps the source operations, signature and bounds. It optionally
  evaluates a second pure function on rejection. The
  [entry tests](../topal-bootstrap/src/stages.rs) cover both emitters,
  earlier revisions, transforms, normalization, other signatures and
  the last accepted and first rejected byte. The Topal reader reuses
  lexical transitions to locate an unterminated String without keeping
  a second token list. [Compare](../topal-bootstrap/src/stages/reader.rs)
  its code, message and opening position against the shared lexer for
  `TOPAL-SYN-STRING-001`. The 389,937-byte compiler source produces
  1,131,968 LLVM bytes and a 418,760-byte executable. These negative
  tests leave the count at 115 of 322. General spans and diagnostics
  across checking and lowering remain open.
* **Steps 1 and 2, feature selection.** The
  [lint example](../../examples/language/lint-language-variant.t)
  brings the total to 116 of 322, including 112 of the original 306.
  Keep the canonical feature set with the revision across ordering,
  checking and static queries. The [context tests](../topal-bootstrap/src/stages/singletons.rs)
  check `TOPAL-SYN-CONTEXT-001` and `TOPAL-COMPILER-LINT-VARIANT-001`
  with duplicate selections, reordered fields, a classified Scope and
  an inaccessible root member. The [reader tests](../topal-bootstrap/src/stages/reader.rs)
  check the operation and unsupported feature locations. The larger
  compiler exhausted the private arena during stage 1. Dispatching on
  the lexer mode and scalar directly removes temporary argument products
  per character. The 397,633-byte source now rebuilds within the same
  arena, emitting 1,154,892 LLVM bytes and a 427,136-byte executable.
  Other features, lexical diagnostic controls and debugger evidence
  remain open.
* **Step 2, diagnostic controls.** The
  [shared example](../../examples/language/diagnostic-controls.t)
  brings the total to 117 of 322, including 113 of the original 306.
  The [control checks](../topal-bootstrap/src/stages/reader.rs) exercise
  `TOPAL-SYN-DIAG-001` and `TOPAL-COMPILER-DIAGNOSTIC-CONTROL-001`.
  Validate both spellings in source order at file scope and inside
  functions. Compare complete LLVM with the controls omitted. Check
  that an invalid unused body still fails. Compare the first stack or
  missing-target error, message and position with the shared parser,
  including after a decision and across function boundaries. The
  408,911-byte source emits 1,184,544 LLVM bytes and a 438,184-byte
  executable. Configurable diagnostic filtering, additional lexical
  contexts, malformed syntax parity and debugger evidence remain open.
  The next product boundary is a Record with a List field, shared by
  [List Boolean](../../examples/language/list-boolean-values.t) and
  [List String](../../examples/language/list-string-values.t).
* **Step 2, local Record fields containing Lists and Optionals.**
  Use the binding classifier reader for explicit fields. Preserve
  the expected element or payload during construction and replacement
  under `TOPAL-TYPE-LIST-CONSTRUCT-001`, `TOPAL-TYPE-OPTIONAL-CONTEXT-001`,
  `TOPAL-COMPILER-RECORD-001` and `TOPAL-COMPILER-RECONSTRUCT-001`.
  The interpreter and native code agree on the [inferred fixture](../topal-bootstrap/tests/fixtures/record-containers.t).
  The [product tests](../topal-bootstrap/src/stages/products.rs) compare
  both spellings, original and updated projections, mixed display and
  invalid classifiers. The count stays at 117 of 322. The 409,517-byte
  compiler source emits 1,185,896 LLVM bytes and a 438,592-byte
  executable. The shared List programs still need order-preserving
  Record parameters and results under `TOPAL-COMPILER-RECORD-BOUNDARY-001`,
  packaged operands and matching anonymous patterns.
* **Step 1, bootstrap argument storage.** Under `TOPAL-BOOT-COMP-001`,
  pass destructured parameters as individual binding slots in the
  private Rust emitter. The [stage regression](../topal-bootstrap/src/stages.rs)
  exercises a 1 MiB fold whose literal argument arrays alone previously
  required 144 MiB. Verify single evaluation of a computed product and
  preservation of List nodes alongside ordinary operands. The rebuilt
  438,592-byte Topal compiler is byte-identical to the preceding build.
  The profile and 128 MiB arena are unchanged.
* **Step 2, Tuples containing Lists and Optionals.** The
  [container fixture](../topal-bootstrap/tests/fixtures/tuple-containers.t)
  checks `TOPAL-COMPILER-TUPLE-PARAMETER-001`,
  `TOPAL-COMPILER-TUPLE-RESULT-001`, `TOPAL-LIST-UNCONS-001` and
  `TOPAL-COMPILER-ANONYMOUS-PRODUCT-001`. Compare both native stages
  with the interpreter for nested display, explicit Some and uncons
  payloads and a heterogeneous forwarding pattern. Reject mismatched
  List elements, Optional payloads and invalid unused bodies. The
  [product checks](../topal-bootstrap/src/stages/products.rs) inspect
  the private struct and projected parameters. The shared example
  count remains 117 of 322. General pattern inference remains open.
* **Step 2, packaged calls.** The [default](../../examples/language/packaged-function-operand.t)
  and [association](../../examples/language/packaged-function-association-order.t)
  examples bring the total to 119 of 322, including 115 of the
  original 306. Under `TOPAL-COMPILER-PACKAGED-OPERAND-001`,
  `TOPAL-COMPILER-PACKAGED-ASSOCIATION-ORDER-001` and
  `TOPAL-COMPILER-CONTAINER-PACKAGED-FIELD-001`, check the flattened
  private signature, source order of explicit arguments, declaration
  order of defaults and the actual SSA operands passed at the call.
  The [stage tests](../topal-bootstrap/src/stages/products.rs) also
  check unused defaults, missing, duplicate and unknown labels and
  mismatched classifiers. Positional-only declarations without defaults,
  compound packages, overloads, additional field types and debugger
  evidence still need work.
* **Step 2, order-preserving Record inputs.** Check
  `TOPAL-COMPILER-RECORD-BOUNDARY-001` with
  [three different field classifiers](../topal-bootstrap/tests/fixtures/record-boundaries.t)
  sharing one machine type. Match exact labeled classifiers independently
  of source order. Evaluate each initializer once, transport the complete
  permutation and project the returned fields. Compare selection, update
  and display with the interpreter. The [stage tests](../topal-bootstrap/src/stages/products.rs)
  combine this with Tuple results, anonymous forwarding and packaged calls
  for [Boolean](../../examples/language/list-boolean-values.t),
  [String](../../examples/language/list-string-values.t),
  [Unit](../../examples/language/list-unit-values.t),
  [Completed](../../examples/language/list-completed-values.t) and
  [Effect](../../examples/language/list-effect-values.t) Lists. This
  brings the total to 124 of 322, including 120 of the original 306.
  Only forwarded Record results have a known display order here.
  New results, dynamic order, nested fields, overloads, general call
  expressions and debugger coverage remain open.
* **Step 2, Lists of Optional values.** Keep the List node and
  Optional header separate under `TOPAL-COMPILER-LIST-OPTIONAL-INT-CORE-001`
  and `TOPAL-COMPILER-LIST-OPTIONAL-STRING-CORE-001`. Compare the
  [integer](../../examples/language/list-optional-int-values.t) and
  [String](../../examples/language/list-optional-string-values.t)
  examples with the interpreter. The [stage tests](../topal-bootstrap/src/stages/products.rs)
  distinguish a present None from Empty and from a present zero or
  empty String. Check the first differing Unicode payload, unequal
  lengths and exact classifier mismatches. The total reaches 126 of
  322, including 122 of the original 306. Optional Rational elements
  and debugger coverage remain open.
* **Step 2, fundamental Type and arithmetic ErrorCode Lists.** A
  shared Topal emitter specializes the traversal for 32-bit identity
  comparisons and display. One ordered set of fundamental names
  controls both the tags and their spelling. Exercise
  `TOPAL-COMPILER-TYPE-VALUE-001`, `TOPAL-COMPILER-LIST-TYPE-CORE-001`
  and `TOPAL-COMPILER-LIST-ERROR-CODE-CORE-001` with
  [all seven types](../../examples/language/list-type-values.t) and
  [all four arithmetic codes](../../examples/language/list-error-code-values.t).
  The [stage checks](../topal-bootstrap/src/stages/singletons.rs) inspect
  i32 arguments, projections and nodes, mixed Record display, empty Lists
  and rejection across vocabularies. This reaches 128 of 322, including
  124 of the original 306. Additional transforms and debugger evidence
  remain open.
* **Steps 1 and 2, Comparison Lists.** Under
  `TOPAL-COMPILER-LIST-COMPARISON-CORE-001` and
  `TOPAL-NUM-THREE-WAY-COMPARE-001`, use one private i32 representation
  in the Topal arithmetic library, scalar alternatives, decision
  tests, aggregate fields and List nodes. The
  [shared example](../../examples/language/list-comparison-values.t)
  brings the total to 129 of 322, including 125 of the original 306.
  [Stage checks](../topal-bootstrap/src/stages/singletons.rs) compare
  computed and literal identities, different lengths, three separate
  renderers and mismatched vocabularies. General nominal Enum Lists,
  additional transforms and debugger evidence remain open.
  At 453,178 source bytes stage two exhausted its private arena with
  status 71. Put the pending String last in the lexer state, so word
  and literal steps share the other four fields. The [fixed-point
  test](../topal-bootstrap/src/stages.rs) checks one new cell per
  transition. With unchanged limits the 453,380-byte source produces
  1,365,392 bytes of LLVM and a 481,560-byte executable.
* **Step 2, captures across packaged and Record calls.** Follow
  `TOPAL-COMPILER-CONTEXT-CAPTURE-001` and
  `TOPAL-COMPILER-FUNCTION-ROOT-DATA-001` for direct calls with
  flattened parameters or one structural Record. The
  [combined example](../topal-bootstrap/tests/fixtures/aggregate-captures.t)
  returns 42 in the interpreter and native code. [Stage checks](../topal-bootstrap/src/stages/roots.rs)
  inspect each hidden parameter and argument, initializer count and
  rejection of unavailable values. Reject unsupported mixed overload
  sets before emitting duplicate symbols in either declaration order.
  Full overload selection and debugger observations remain open.
* **Step 2, nominal Enum Lists.** Under
  `TOPAL-COMPILER-LIST-ENUM-CORE-001`, `TOPAL-DECISION-ENUM-001`
  and `TOPAL-COMPILER-LAYOUT-POLICY-001`, retain each nominal identity
  through argument checking and projection. Use declaration-ordered
  i32 tags for scalar values, private aggregates and List heads.
  The [shared example](../../examples/language/list-enum-values.t)
  raises coverage to 130 of 322, including 126 of the original 306.
  [Stage checks](../topal-bootstrap/src/stages/singletons.rs) compare
  the native output with the interpreter, check multi-digit tags and
  distinct renderers, and reject mismatched declarations, including
  on empty Lists. The lint namespace keeps its own display path.
  The existing positional discard program now needs an i32 field
  after a pointer prefix. Use the same field layout for construction
  and projection under `TOPAL-COMPILER-TUPLE-PARAMETER-001`. The
  previous unsupported three-field Effect declaration is now also a
  positive test. Check a real call and reject both a mismatched
  argument and a result with the wrong classifier in an unused body.
  General nested aggregates, additional List operations and debugger
  coverage remain open.
* **Step 2, Lists of two-field Tuples.** Check
  `TOPAL-COMPILER-LIST-INT-PAIR-CORE-001`,
  `TOPAL-COMPILER-LIST-INT-STRING-PAIR-CORE-001`,
  `TOPAL-COMPILER-LIST-STRING-INT-PAIR-CORE-001` and
  `TOPAL-COMPILER-LIST-STRING-PAIR-CORE-001`. Compare interpreter
  output with the [native stages](../topal-bootstrap/src/stages/products.rs)
  for [two Ints](../../examples/language/list-int-pair-values.t),
  [Int and String](../../examples/language/list-int-string-pair-values.t),
  [String and Int](../../examples/language/list-string-int-pair-values.t)
  and [two Strings](../../examples/language/list-string-pair-values.t).
  A single 24-byte allocation stores both immutable fields and the link.
  Inspect field order, early comparison exit, count and tail access.
  Preserve the inner Tuple when a pattern binds it as a whole and
  when a Record returns it with a List. Reject mismatched classifiers
  and unsupported transforms. This brings coverage to 134 of 322,
  including 130 of the original 306. Recursive Lists, general row
  patterns, additional transforms and debugging remain open.
* **Step 2, nested Int and String pair Lists.** For
  `TOPAL-COMPILER-LIST-RECURSIVE-001`, [preserve an outer List](../../examples/language/nested-lists.t)
  across a call. Its 16-byte nodes point to the 24-byte pair nodes.
  The [stage checks](../topal-bootstrap/src/stages/products.rs)
  distinguish `Some Empty` from `None` and compare rows whose order,
  length or inner values differ. Check the different link offsets,
  direct calls and ordered display. The reference example brings
  coverage to 135 of 322, including 131 of the original 306. Keep
  wider row classifiers, destructured folds, other recursive shapes
  and debugger observations open.
* **Step 2, mutually recursive Int functions.** Under
  `TOPAL-COMPILER-RECURSION-INT-MUTUAL-001`, check every call in a
  two-arm decision, then follow the selected successors back to the
  starting function. Require one direction throughout. Reserve the
  private signatures of proven members before ordering their callers.
  [Stage checks](../topal-bootstrap/src/stages/recursion.rs) exercise
  [decreasing](../../examples/language/mutual-int-recursion.t),
  [increasing](../../examples/language/mutual-increasing-int-recursion.t)
  and [repeated calls](../../examples/language/mutual-multiple-recursive-calls.t)
  against the interpreter, plus three members in different declaration
  orders. Reject incomplete cycles, a second target and a bad step even
  in an unused group. This brings coverage to 138 of 322, including 134
  of the original 306. Overloaded groups, captures, external dependencies
  in a cycle and debugger evidence remain open.
* **Step 1, token storage.** Under `TOPAL-BOOT-PROFILE-005` keep
  the output List last in both layout and literal interning. Pass
  only the mode and token to the classifier. For an ordinary token,
  [check the emitted code](../topal-bootstrap/src/stages.rs) for
  one List node and one cell referencing the unchanged prefix in
  each pass. Previously each pass allocated nine cells on this path,
  including the temporary argument. This leaves more space for the
  compiler within the existing private arena.
* **Step 2, finite Nat and bounded progress.** Carry the nonnegative
  evidence of `TOPAL-NUM-NAT-001` separately from the Int digits for
  [calls](../../examples/language/nat-functions.t), comparisons and
  arithmetic. For `TOPAL-COMPILER-RECURSION-NAT-001` and
  `TOPAL-COMPILER-RECURSION-NAT-MUTUAL-001` use the caller's own
  bound. Compare canonical step and limit lengths before digit order.
  The [stage tests](../topal-bootstrap/src/stages/recursion.rs) check
  [down](../../examples/language/nat-recursion.t),
  [up](../../examples/language/nat-increasing-recursion.t),
  [mutual down](../../examples/language/nat-mutual-recursion.t) and
  [mutual up](../../examples/language/nat-mutual-increasing-recursion.t)
  against the interpreter. Check a radix conversion, a carry beyond
  machine width, mixed classifiers, unsafe overshoot and attempts to
  reuse the proof at another call. Coverage reaches 143 of 322,
  including 139 of the original 306. Dynamic validation, infinity,
  general constraint inference and DWARF remain open.
* **Step 2, explicit measures.** For
  `TOPAL-COMPILER-FUNCTION-DECREASES-001` retain the selected
  parameter position on the checked declaration. Require the exact
  progress step at that position on every call. Check the other
  argument independently, including when both parameters are Nat.
  [Stage tests](../topal-bootstrap/src/stages/recursion.rs) compare
  [the shared example](../../examples/language/explicit-multi-parameter-decreases.t)
  with the interpreter, check either position and the single private
  prototype, and reject mismatched or invalid measures and steps.
  Coverage reaches 144 of 322, including 140 of the original 306.
  Wider argument packages, nested operands in the unmeasured field,
  lexicographic measures and recursive debug frames remain open.
* **Step 2, Euclidean recursion and division.** For
  `TOPAL-COMPILER-RECURSION-EUCLIDEAN-001` check the named absolute
  measure, zero test, base and recursive pair before relying on the
  nonzero second input. The [stage checks](../topal-bootstrap/src/stages/recursion.rs)
  compare [GCD](../../examples/language/euclidean-gcd.t) with the
  interpreter and reject a changed operand or measure. For
  `TOPAL-NUM-INT-MODULO-001` and `TOPAL-NUM-INT-QUOTIENT-MODULO-001`
  use Topal decimal long division. Check both signs, exact multiples,
  large operands and rejection of zero or unproven divisors. Coverage
  reaches 145 of 322, including 140 of the original 306. The
  [dynamic divisor program](../../examples/language/int-euclidean-modulo.t)
  still requires Result, Error and provenance. Keep it outside the
  passing count until that complete program runs.
* **Step 2, destructuring Int pairs in map.** Under
  `TOPAL-COMPILER-LIST-INT-PAIR-MAP-001` bind the two projections
  of the inline fields in pattern order. Read the next pair from
  offset sixteen and keep the ordinary Int List result builder.
  [Stage checks](../topal-bootstrap/src/stages/traversals.rs)
  compare the [shared map](../../examples/language/anonymous-product-pattern.t)
  with the interpreter. Check direct and bound functions, an empty
  receiver, exact arithmetic, order, original input and invalid patterns.
  Coverage reaches 146 of 322, including 141 of the original 306.
  Other product transforms, source diagnostics and debug views remain open.
* **Step 2, finite Rational values.** Under `TOPAL-COMPILER-EXACT-001`
  reduce each fraction by the exact Euclidean GCD of its magnitudes.
  Keep signs on the numerator and represent zero as 0/1. Check
  [construction](../../examples/language/rational-exact-construction.t),
  [identities](../../examples/language/exact-numeric-zero.t),
  [absolute value](../../examples/language/exact-numeric-absolute.t),
  [negation](../../examples/language/exact-numeric-negate.t),
  [division](../../examples/language/finite-exact-division-and-comparison.t),
  [three-way comparison](../../examples/language/exact-three-way-comparison.t),
  [Nat ordering](../../examples/language/nat-equality-and-ordering.t)
  and [decision operands](../../examples/language/comparison-decision-forms.t)
  against the interpreter. The [stage tests](../topal-bootstrap/src/stages/rational.rs)
  also exercise mixed arithmetic, pair equality, digit grouping,
  negative fractions between zero and minus one and invalid divisors.
  Coverage reaches 154 of 322, including 149 of the original 306.
  Decimal exponents, powers, dynamic arithmetic Results, general
  conversions, source diagnostics and debug inspection remain open.
* **Step 2, exact powers and numeric calls.** For
  `TOPAL-NUM-POW-001`, `TOPAL-NUM-RAT-POW-001` and
  `TOPAL-NUM-RAT-NEG-POW-001` halve the exponent magnitude by
  Euclidean division and square the factor. Check the original
  base before accepting a negative Rational power. Compare
  [Int](../../examples/language/exact-arithmetic.t),
  [Rational](../../examples/language/rational-exponentiation.t)
  and [reciprocal](../../examples/language/rational-negative-exponent.t)
  powers with the interpreter. The [stage tests](../topal-bootstrap/src/stages/rational.rs)
  cover the empty product, signs, source grouping, exponents beyond
  machine width, both argument positions and both declaration orders
  for competing Int and Nat binary functions under `TOPAL-SYN-ORDER-001`.
  Coverage reaches 157 of 322, including 152 of the original 306.
  Dynamic negative powers still require arithmetic Results.
* **Step 2, decimal exponents.** Use the two productions of
  `TOPAL-SYN-NUM-001` to validate the significand and exponent
  separately. Under `TOPAL-NUM-RATIONAL-LITERAL-001` scale the
  numerator or denominator with exact decimal zeroes before
  normalization. The [stage tests](../topal-bootstrap/src/stages/rational.rs)
  cover exponent-only and fractional forms, either sign, grouped
  digits, a zero with a very large exponent and malformed input.
  These synthetic checks leave the shared count at 157 of 322.
  Exact narrowing, dynamic arithmetic Results and inspection remain open.
* **Step 2, exact integer conversions.** For
  `TOPAL-NUM-RATIONAL-INT-EXACT-001` check divisibility at a classified
  binding of a decimal literal, a closed literal constructor or a
  quotient of integer literals. Keep division Rational until the
  conversion projects its numerator. Compare the [shared narrowing
  program](../../examples/language/exact-rational-int-narrowing.t) with
  the interpreter. Under `TOPAL-NUM-INT-RATIONAL-CONVERT-001` use
  denominator one for a named Int and in Rational bindings and
  function results. The [stage tests](../topal-bootstrap/src/stages/rational.rs)
  cover negative divisors, different bases, values beyond machine
  width, failure on a remainder and rejection of dynamic narrowing.
  Coverage reaches 158 of 322, including 153 of the original 306.
  General constant expressions, dynamic conversion Results, source
  diagnostics and debug inspection remain open.
* **Step 2, arithmetic Results.** For `TOPAL-TYPE-RESULT-001` and
  `TOPAL-COMPILER-RESULT-001` tag a successful Int, Nat or Rational
  once at its declared boundary. Check [Rational division](../../examples/language/result-division-error.t)
  by a parameter before dividing. Preserve its domain, code and divisor
  position on [propagation](../../examples/language/result-error-propagation.t)
  and [contextual projection](../../examples/language/result-success-projection.t).
  Check one subject evaluation, arm-local payloads and coverage under
  `TOPAL-DECISION-RESULT-001` and `TOPAL-DECISION-ERROR-CODE-001`.
  The [stage tests](../topal-bootstrap/src/stages/results.rs) compare
  eight programs with the interpreter and check a single typed join
  for [returning actions](../../examples/language/function-return-result-decision-actions.t).
  Coverage reaches 166 of 322, including 161 of the original 306.
  Other fallible operations, nested decisions, optional Error fields,
  structured diagnostics and debugger qualification remain open.
* **Step 1, storage for checked arithmetic.** As step 2 grew,
  stage two exhausted its 128 MiB arena. Pass the literal marker
  arguments directly and share joined text when a flat copy would
  exceed a 24-byte node. The [label test](../topal-bootstrap/tests/fixtures/join-space.t)
  creates three 33-byte labels per byte of an ASCII input over
  three passes. Copying all the labels would consume 144 MiB for
  a 1 MiB input. Check both emitters and the compiler fixed point
  without changing the private profile or its limits.
* **Step 2, checked arithmetic.** Store the source position of
  each fallible operand before reordering declarations. Use one
  structured error constructor for `TOPAL-COMPILER-RESULT-001`.
  The [stage tests](../topal-bootstrap/src/stages/results.rs)
  compare seven additional shared programs with the interpreter.
  Cover [dynamic construction](../../examples/language/dynamic-rational-construction.t),
  [returning actions](../../examples/language/function-return-error-code-decision-actions.t),
  [negative powers](../../examples/language/result-negative-power-error.t),
  [Int](../../examples/language/int-checked-construction.t) and
  [Nat](../../examples/language/nat-checked-construction.t) validation,
  [classified narrowing](../../examples/language/dynamic-rational-int-validation.t)
  and [Euclidean operations](../../examples/language/int-euclidean-modulo.t).
  Check signs, both zero-denominator codes, locations, pair payload
  boxing and projection, negative cases and unchanged Error forwarding.
  Coverage reaches 173 of 322, including 168 of the original 306.
  Dynamic checks currently recognize specific parameter operands.
  General expressions, other Result families, nested decisions,
  diagnostics, ABI qualification and debug inspection remain open.
  At this checkpoint the 582,340-byte compiler source emits
  1,738,871 bytes of LLVM for 1,411 functions. Clean and regular
  offline builds produce the same 616,608-byte executable.
  Next, preserve the stored fields of a failed Result under
  `TOPAL-ERROR-FIELD-001` and `TOPAL-COMPILER-ERROR-OPTIONAL-FIELDS-001`.
  The [composition example](../../examples/language/optional-result-composition.t)
  needs absent detail and cause and a present source location.
* **Step 2, structured Error fields.** Check the tag before
  [reading an arithmetic Error](../../examples/language/error-field-selection.t)
  from a retained Result. Under `TOPAL-ERROR-FIELD-001` and
  `TOPAL-COMPILER-ERROR-OPTIONAL-FIELDS-001` load stored fields and
  retain the distinction between Optional String, Optional Error
  and Optional SourceLocation. The [stage tests](../topal-bootstrap/src/stages/results.rs)
  compare both shared examples with the interpreter. The propagated
  location in the [composition example](../../examples/language/optional-result-composition.t)
  stays at the divisor on line 14, column 10. Check both Optional
  arm orders, function boundaries, invalid field selection and
  exit 70 on direct field access through a success. Coverage reaches
  175 of 322, including 170 of the original 306. Source construction
  of arbitrary Errors, nested decisions, DWARF and debugger evidence
  remain open. Next, carry the finite numeric classifiers through
  Optional and List construction, observation and equality.
* **Step 2, Optional Rational and positional equality.** Under
  `TOPAL-COMPILER-OPTIONAL-RATIONAL-001` compare the alternatives
  before reading two present values. Use exact Rational equality
  for those payloads. For `TOPAL-COMPILER-TUPLE-EQUALITY-001`
  check all leaves before lowering a comparison and walk the two
  existing products without allocating comparison cells. The
  [stage tests](../topal-bootstrap/src/stages/rational.rs) compare
  [Optional Rational](../../examples/language/optional-rational-values.t)
  and [positional products](../../examples/language/tuple-equality.t)
  with the interpreter. They check single evaluation, arity, matching
  classifiers and refusal of unsupported equality within nested pairs.
  Coverage reaches 177 of 322, including 172 of the original 306.
  The shared Nat and Rational Lists also need positive infinity.
  Keep those programs outside the count until their complete paths
  through construction, calls, decomposition and display pass.
* **Step 1, lexer storage.** The compiler reached the private 128 MiB
  arena limit while rebuilding the generator implementation. Keep the
  unchanged tag, suffix and mode together when finishing words and
  reuse the entire state for comment text. Check the generated lexer
  and compare its token stream with the shared reader under
  `TOPAL-BOOT-PROFILE-005`. Keep both memory limits unchanged.
* **Step 2, direct custom generators.** For the closed cases under
  [TOPAL-COMPILER-GENERATOR-SINGLE-YIELD-001](../../spec/compiler.md#topal-compiler-generator-single-yield-001--closed-custom-suspension)
  and the subsequent direction rules, check the sole owner and
  consumer before expanding typed bindings in suspension order.
  [Stage tests](../topal-bootstrap/src/stages/generators.rs) check
  22 shared sources, rejection before emission, ordered action and
  final additions, post-resume local activation and dormant actions.
  Preserve the distinct Nat successor rule without changing the type
  of ordinary mixed arithmetic. Coverage reaches 199 of 322, including
  194 of the original 306. Function transfers, abandonment, nested
  classifiers, full Character support and debug evidence remain open.
* **Step 2, lazy Int generators.** Under the
  [iterate and unfold rules](../../spec/compiler.md#topal-compiler-generator-iterate-construct-001--lazy-iterate-construction)
  keep checked dormant operations out of the construction module.
  Specialize direct bounded iterate collection and foreach and
  collection over an uncons unfold. The [stage tests](../topal-bootstrap/src/stages/generators.rs)
  cover the six shared sources, empty results, negative steps, a
  computed seed, emitted action order and rejection of captured
  steps, repeat consumption and unbounded collection. This brings
  the inventory to 205 of 322, including 200 of the original 306.
  General expressions, indirect transfers and debugging remain open.
* **Step 2, generator values and namespaces.** Preserve the tags and
  field order of `Optional (Int, String)` under
  `TOPAL-COMPILER-GENERATOR-NESTED-OPTIONAL-001` and
  `TOPAL-COMPILER-GENERATOR-NESTED-NONE-001`. Compare tags before
  projecting either pair. Carry both fields through decisions and
  calls. Check the post-resume Boolean decision in both directions
  (`TOPAL-COMPILER-GENERATOR-FINAL-DECISION-001`) and resolve the
  visible generator through root and a later alias
  (`TOPAL-COMPILER-NAMESPACE-GENERATOR-001`). The
  [stage tests](../topal-bootstrap/src/stages/generators.rs)
  cover 209 of 322 shared programs across all stage modules,
  including 204 of the original 306. Overload sets, arbitrary
  namespace chains and debug support remain open.
* **Step 1, short String storage.** Stage two reached status 71
  again while adding generator calls. Reuse repeated flat Strings
  of at most 16 bytes under `TOPAL-STRING-CONCAT-001`. Reserve 8 KiB
  inside the 128 MiB arena. Check equality before reuse and never
  publish a pointer to a temporary. The [fixture](../topal-bootstrap/tests/fixtures/short-joins.t)
  checks colliding keys, retained values, UTF-8 and repeated short
  joins from a 1 MiB input. The private profile stays at revision 5.
* **Step 2, transferring one suspension.** Under
  `TOPAL-COMPILER-CUSTOM-GENERATOR-RESULT-001`,
  `TOPAL-COMPILER-CUSTOM-GENERATOR-PARAMETER-001` and the scalar,
  product and List function boundary rules, check a factory or
  consumer against the full generator directions before lowering.
  Pass the retained operand privately alongside the ownership token.
  Check one List construction, count before append, absent captures
  and rejection of second consumption. Seven more [examples](../topal-bootstrap/src/stages/generators.rs)
  bring coverage to 216 of 322, including 211 of the original 306.
  Full ABI and debugger qualification and more general transfers
  remain open.
* **Step 2, closing a suspension.** Under
  `TOPAL-COMPILER-GENERATOR-CLOSE-001`, the close handler and
  qualified code pattern rules, and
  `TOPAL-COMPILER-CUSTOM-GENERATOR-PARAMETER-CLOSE-001`, close a
  Character suspension on function exit. Check the dormant arms
  and preserve the original yield position in an observed Error.
  [Stage comparisons](../topal-bootstrap/src/stages/generators.rs)
  now exercise 220 of 322, including 215 of the original 306.
  Local declarations and debug information remain open.
* **Step 2, successful products and fallible resumption.** Under
  `TOPAL-COMPILER-GENERATOR-NESTED-RESULT-001` and
  `TOPAL-COMPILER-GENERATOR-NESTED-FUNCTION-BOUNDARY-001`, preserve
  both fields of an arithmetic Result across calls. Compare both
  tags before projecting the successful pair. Exercise a proven
  Rational success, reflexive action and fallible division after
  resumption (`TOPAL-COMPILER-GENERATOR-RESULT-001`). Include
  [tuple decisions](../../examples/language/tuple-decision-results.t)
  across six families. The stage inventory reaches 224 of 322,
  including 219 of the original 306. General Result equality and
  arbitrary fallible expressions remain open.
* **Step 2, local declarations.** Check a third indentation level
  for nested decision arms and require dedents to return to a live
  width. Under `TOPAL-COMPILER-GENERATOR-LOCAL-FUNCTION-001` and
  `TOPAL-COMPILER-GENERATOR-LOCAL-CLOSE-001`, check the local Enum
  and function together, then restore them on resume or close.
  The [tests](../topal-bootstrap/src/stages/generators.rs) reverse
  declaration order, change the selected value and reject scope
  leaks and invalid dormant calls. This reaches 226 of 322, with
  221 of the original 306. General nested scopes remain open.
* **Step 1, bootstrap runtime parity.** The compiler exceeded the
  first stage's private budget at this size. Give the bootstrap
  runtime the same 8 KiB table inside its existing arena. Test
  short String collisions and repeated 1 MiB inputs in both
  runtimes. Retain the source, module and arena limits.
* **Step 2, ordered generator overloads.** Under
  `TOPAL-COMPILER-GENERATOR-OVERLOAD-001`, check the two distinct
  input signatures, specialize each producer with its consumer and
  bind the String results after traversal. Reject mismatched inputs,
  duplicate signatures and repeated consumption. The
  [stage tests](../topal-bootstrap/src/stages/generators.rs)
  cover 227 of 322 current examples and 222 of the original 306.
  Selection among arbitrary overload sets remains open.
* **Steps 1 and 2, finite ranges.** Shorten internal decision
  labels to keep the growing module under the existing output
  limit. Preserve endpoints and both inclusion flags in
  `TOPAL-COMPILER-RANGE-001`. Compare Rational endpoints by
  exact cross multiplication. A shared
  [generator](../../examples/language/custom-generator-range-values.t)
  also exercises membership before intersection under
  `TOPAL-COMPILER-GENERATOR-RANGE-001`. The stage tests now
  cover 231 of 322, with 226 of the original 306. Infinite
  endpoints, collection selection and debugging remain open.
* **Step 2, early exit from a fold.** Under
  `TOPAL-COMPILER-TRAVERSAL-CONTROL-001`, construct a private tag
  and one Int payload. Branch directly from the action to the
  result on Finish. Check the [shared program](../../examples/language/traversal-control.t),
  Continue across every entry, an empty List with a nonzero seed,
  and mismatched payloads. Stage coverage reaches 232 of 322,
  including 227 of the original 306. Debug history remains open.
* **Step 2, range selection.** Under
  `TOPAL-COMPILER-RANGE-SELECTION-001`, use one ordered input
  traversal for List Int entry or index selection. Apply closed
  index ranges to a retained ASCII String literal before emission.
  [Regressions](../topal-bootstrap/src/stages/generators.rs) check
  repeated entries, untouched inputs, equal and inverted endpoints,
  empty text and private-key spellings. Stage coverage reaches
  233 of 322, with 228 of the original 306. General grapheme
  segmentation and dynamic String selection remain open.
* **Step 2, nominal declarations and operand exits.** Under
  `TOPAL-COMPILER-CONSTRAINT-VALUE-001`, check a closed predicate
  with one Int parameter and retain the binding's own observation
  name. Check modular bounds and require an earlier declaration
  before a return inside a named constructor or reduction. The
  [tests](../topal-bootstrap/src/stages/exits.rs) check omitted
  calls, arithmetic and function tails under the three related
  lexical return rules. This reaches 237 of 322, with 232 of the
  original 306. General application of constraints and modular
  arithmetic remain open.
* **Step 1, compact operands.** The compiler reached 2,039,725
  bytes of LLVM under the 2 MiB limit. Shorten private temporary
  names and remove optional whitespace in product construction
  and projection. Preserve the checks for projection reuse,
  evaluation order and failure before payload access.
* **Step 1, immutable products.** With 237 shared examples the
  second compiler exhausted its 128 MiB arena. Reserve 512 pointers
  within that arena for fully constructed pointer pairs, separate
  from List and header allocation. Require pointer equality for
  both fields before reuse. Replacement never modifies the previous
  value. The [wide operand test](../topal-bootstrap/src/stages.rs)
  exercises sixteen pairs for each of 1 MiB of input in the
  self-hosted builder. The revision 5 build once again produces
  identical modules and executables across stages 2 and 3.
* **Steps 1 and 2, Unicode literals and closed transformations.**
  [Revision 6](../../spec/compiler-bootstrap.md#topal-boot-profile-006--bootstrap-compiler6-provisional)
  admits Unicode in compiler literal contents. ASCII descriptions
  such as U+00DF cannot be compared to source scalars or converted
  into them by the previous subset. Escaping bytes in LLVM alone
  cannot evaluate a closed source expression before emission.
  Preserve the previous revisions, process limits and entry points.
  The bootstrap emitter reuses a private destination for a direct
  fold step returning a flat product. Check field evaluation order,
  unchanged initial values and independent folds over a full input.
  Under `TOPAL-COMPILER-UNICODE-FOLD-001`, use exact scalar tables
  for a subset of Unicode 17. Compare the [closed operations](../topal-bootstrap/src/stages/unicode.rs)
  with `topal-source`, including contextual sigma, expansions and
  canonical equivalence. This adds six cases, reaching 243 of 322
  and 238 of the original 306. Full tables, canonical ordering of
  multiple marks and general closed-expression propagation remain open.
* **Step 2, Character traversal and ownership.** Under the
  `TOPAL-COMPILER-STRING-CHARACTERS` rules check direct collection,
  direct and named foreach, parameter transfer with consumption or
  close, and factory return. Compare the ordered Character constants
  and uses with the [Unicode 17 library](../topal-source/src/lib.rs)
  in addition to the observable Unit and String values. This reaches
  249 of 322, with 244 of the original 306. The admitted repertoire,
  actions and calls are limited. Debug information, arbitrary closed
  expressions and the remaining segmentation classes stay open.
* **Step 2, Character evidence and indexes.** Reuse the closed
  segmenter before binding a Character or checking a unary argument.
  Keep Character and Optional Character separate in signatures,
  decisions and products. Preserve the String pointer on conversion.
  Check `TOPAL-COMPILER-CHARACTER-001` and
  `TOPAL-COMPILER-CHARACTER-OBSERVATION-001` on empty, single and
  multiple clusters, negative and large indexes, and dynamic
  refusals. The two shared cases bring coverage to 251 of 322 and
  246 of the original 306. General index expressions remain open.
* **Step 2, immutable Character Lists.** Under
  `TOPAL-COMPILER-LIST-CHARACTER-CORE-001`, distinguish closed
  grapheme collection from Unicode scalar traversal. Reuse
  String descriptors after proving every Entry has the required
  evidence. Check decomposition, structural equality, products,
  packages, return values and intact observation of a joined
  emoji. The [two shared cases](../topal-bootstrap/src/stages/unicode.rs)
  bring coverage to 253 of 322, with 247 of the original 306.
  Dynamic materialization and general Character evidence remain open.
* **Step 2, extended root identifiers.** Under `TOPAL-SYN-LEX-001`,
  distinguish embedded plus from a separated operator and preserve
  the exact token for lookup. Accept precomposed letters and selected
  pictographs with known NFC spelling. Reject decomposed names,
  controls, duplicate bindings and mismatched annotations. Reuse
  the initializer operand to keep these names out of LLVM symbols.
  [Unicode identifiers](../../examples/language/unicode-identifiers.t)
  brings coverage to 254 of 322, with 248 of the original 306. Full
  Unicode identifiers and function names remain open.
* **Step 2, direct nested functions.** For
  `TOPAL-COMPILER-NESTED-FUNCTION-001`, snapshot represented scalar
  parameters and earlier locals in declaration order. Pass the
  already evaluated operands after the nested parameter, excluding
  any shadowed binding. Check the [direct call](../../examples/language/nested-functions.t),
  private prototype, repeated calls, elided local copies, shadowing
  and rejection of escapes and ill-typed unused bodies. This reaches
  255 of 322 and 249 of the original 306. Additional shapes, aliases,
  root environments, escape paths and debugger frames remain open.
* **Step 2, direct interfaces.** Check each v0.1 operation under
  `TOPAL-COMPILER-FUNCTION-INTERFACE-001`. Compare roles and classifier
  sequences independently of parameter spelling and declaration order,
  require exactly one implementation per role, and keep the selected
  identities with the checked context. Verify direct private calls,
  body checking, explicit empty effects and erasure of the interface.
  The [shared example](../../examples/language/function-interface.t)
  reaches 256 of 322 and 250 of the original 306. Additional interfaces,
  contract evidence and debugger inspection remain open.
* **Step 1, product call size.** At `e99f72d` the self-build emits
  2,084,587 bytes, including 8,518 calls to the immutable product
  helper. Shorten its private symbol by three bytes. Preserve
  the call counts, product reuse assertions, target layout and
  all `TOPAL-BOOT-PROFILE-006` limits.
* **Step 2, Capability composition.** Under
  `TOPAL-COMPILER-CAPABILITY-COMPOSE-001`, normalize the six
  v0.1 atoms and aliases to sorted sets of conjunctions. Test
  idempotence, grouped and left-associated expressions, distribution,
  discards, invalid uses and absence of runtime names. The
  [shared example](../../examples/language/capability-composition.t)
  brings coverage to 257 of 322 and 251 of the original 306. Generic
  evidence and library metadata remain open.
* **Step 1, self-build size and literal indexing.** Under
  `TOPAL-BOOT-PROFILE-006`, `88e00a9` emits 2,081,475 bytes. Omit
  redundant spaces in direct calls and separators in numbered
  branch labels while retaining the same prototypes, arm order and
  operands. Keep the scalar fold input in a named binding. The
  conservative literal-index scan treats a local called `upper`
  as a possible Unicode operation. That spelling caused status 71
  during self-translation. The more precise name `capitalized`
  avoids that work. Resolving names before choosing the index remains
  open for large input units.
* **Step 2, closed text and Record observations.** Under
  `TOPAL-COMPILER-CHARACTER-OBSERVATION-001`, propagate known text
  through field selection and a binary join before segmenting the
  result. Test a grapheme that spans the join. Keep each decomposed
  Record's field order and evaluated references when displaying a
  final Tuple under `TOPAL-COMPILER-RECORD-001`. Check repeated Records,
  unknown fields and question marks in value names. The
  [shared example](../../examples/language/strings-and-products.t)
  reaches 258 of 322 and 252 of the original 306. General Record
  containment, expression propagation and dynamic observations remain open.
* **Step 2, represented container packages.** Under
  `TOPAL-COMPILER-CONTAINER-PACKAGED-FIELD-001`, check complete
  field types, preserve supplied argument order, evaluate omitted
  closed defaults afterward and pass one operand per declared field.
  Keep the prefix of a Tuple return type while reading each Result
  domain and Range endpoint. Reuse typed projections for each wide
  member of the terminal Tuple. The
  [shared example](../../examples/language/container-packaged-fields.t)
  reaches 259 of 322 and 253 of the original 306. Compound packages,
  general nested products and debug evidence remain open.
* **Step 2, repeated symbolic Functions.** Under
  `TOPAL-COMPILER-ANONYMOUS-REPEATED-PATTERN-001`, check a repeated
  binder applied to a pair of Int operands. Give each occurrence an
  independent tag argument. Compare the tags before entering the
  statically selected operator. Test addition, multiplication, mixed
  classifiers and native mismatch reporting. The
  [shared example](../../examples/language/repeated-anonymous-patterns.t)
  reaches 260 of 322 and 254 of the original 306. General Function
  values, captures and aggregate identity remain open.
* **Steps 1 and 2, repeated aggregates.** The compiler at `a52c4c3`
  emitted 2,091,293 bytes. Shortening the private right projection
  saves four bytes per call across more than 5,000 sites. Keep the
  profile limits, signatures and ordering checks. Under
  `TOPAL-COMPILER-ANONYMOUS-REPEATED-AGGREGATE-001`, keep whole
  Tuple arguments together and compare their fields. Test Optional
  and List mismatches. Under `TOPAL-COMPILER-RECORD-BOUNDARY-001`,
  pass each Record in its canonical layout, compare field values and
  return the first Record with its original display permutation.
  The [shared example](../../examples/language/repeated-anonymous-aggregate-patterns.t)
  reaches 261 of 322 and 255 of the original 306. The Record path
  covers named inputs and an identity body inside a final Tuple.
  General patterns, nested Records and debugger checks remain open.
* **Step 1, private LLVM output.** After compacting projections,
  `b8a1fd8` emits 2,091,397 bytes, leaving 5,755. Adding the two
  captured Function guards produced status 71 during self-translation.
  Their completed compiler emits 2,110,077 bytes, 12,925 beyond
  revision 6. Another short symbol would recover only one small
  increment. Splitting the module needs the checked cross-file
  interfaces and linkage of step 3. Use
  [TOPAL-BOOT-PROFILE-007](../../spec/compiler-bootstrap.md)
  to admit up to 4 MiB of private LLVM. Keep all previous entries,
  source syntax, diagnostic, input, temporary and application limits.
  Test both emitters at and one byte past every output boundary.
* **Step 2, repeated captured Functions.** Under
  `TOPAL-COMPILER-ANONYMOUS-REPEATED-CAPTURED-FUNCTION-001` retain the
  tag and one or two typed captures of each factory invocation.
  Compare the tag first, then the captures in their retained order.
  Under `TOPAL-COMPILER-ANONYMOUS-REPEATED-CAPTURED-NAMED-FUNCTION-001`
  use the first lexical target directly after guarding both tags
  and their single captured value. Test equal values, independent
  mismatches and invalid operands. The
  [factory](../../examples/language/repeated-captured-function-patterns.t)
  and [nested](../../examples/language/repeated-captured-named-function-patterns.t)
  examples reach 263 of 322 and 257 of the original 306. General
  capture schemas, escaping environments and debug frames remain open.
* **Step 2, exact infinities and numeric Lists.** Under
  `TOPAL-COMPILER-INFINITY-001`, `TOPAL-NUM-INFINITY-001` and
  `TOPAL-NUM-INFINITY-ARITHMETIC-001`, retain the expected domain
  and direction. Compare total arithmetic, both kinds of range,
  private calls and Record returns. Check the original operator
  coordinates and both operand orders for a
  [dynamic product](../../examples/language/dynamic-infinity-results.t).
  Reject known indeterminate cases. Test the runtime guard when an
  invalid operand reaches a private helper. The shared input also
  exercises mixed-case identifier continuations under `TOPAL-SYN-LEX-001`.
  Under `TOPAL-COMPILER-LIST-NAT-CORE-001`,
  `TOPAL-COMPILER-LIST-RATIONAL-CORE-001` and
  `TOPAL-COMPILER-LIST-OPTIONAL-RATIONAL-CORE-001`, preserve the
  element type through calls, decomposition and aggregate fields.
  Compare reduced fractions after testing Optional alternatives.
  The [numeric tests](../topal-bootstrap/src/stages/rational.rs) add
  eight examples for 271 of 322 and 265 of the original 306.
  General propagation of numeric evidence through calls, products
  and expressions, recursive boundary diagnostics and debug metadata
  remain open.
* **Step 2, nominal modular arithmetic.** Under
  `TOPAL-COMPILER-MODULAR-001` check canonical literals against
  inclusive decimal bounds, including signed lower bounds. Preserve
  distinct names across calls, comparisons and products. Reduce by
  the interval width after shifting the origin, using exact Int
  operations. Under `TOPAL-COMPILER-LIST-MODULAR-CORE-001` retain the
  element identity in the List classifier. The [arithmetic](../../examples/language/modular-numbers.t)
  and [List](../../examples/language/list-modular-values.t) examples
  reach 273 of 322 and 267 of the original 306. Checked dynamic
  construction, named ranges and debug observations remain open.
* **Step 2, checked modular construction.** Under
  `TOPAL-COMPILER-MODULAR-CONSTRUCTION-001`, resolve an earlier
  named inclusive interval. Compare a dynamic Int parameter with
  both bounds. Return the original value or a located out-of-range
  Error with the constructor's own domain. Check malformed and
  forward ranges and both arms of a Result. The
  [shared example](../../examples/language/modular-checked-construction.t)
  reaches 274 of 322 and 268 of the original 306. General computed
  operands, interval expressions and debug metadata remain open.
* **Step 1, temporary allocation.** The checked modular change
  reached status 71 in stage 2 during self-translation. Keep the
  same arena and module limits. Direct common scalar and token
  types to the existing operator path. Reserve 64 KiB per arena
  for short String reuse and start the product table immediately
  after it. Check exact equality on collisions, prior bindings,
  large repeated traversals and complete self-translation.
* **Step 2, fundamental constraints.** Under
  `TOPAL-TYPE-CONSTRAINT-VALIDATE-001`,
  `TOPAL-COMPILER-CONSTRAINT-VALIDATE-001` and
  `TOPAL-COMPILER-CONSTRAINT-FUNDAMENTAL-BASES-001`, check the
  predicate in a scope containing its typed argument. Evaluate
  supported closed comparisons exactly, rejecting failed proofs.
  At a direct dynamic application call the retained predicate once
  and return the unchanged operand or a located out-of-range Error.
  The [tests](../topal-bootstrap/src/stages/rational.rs) cover
  all five bases, declaration order, mismatched evidence and
  arbitrary-width integer bounds. The two examples reach 276 of
  322 and 270 of the original 306. General predicate evaluation,
  refined debug metadata and computed operands remain open.
* **Step 2, nested sums and active payloads.** Under
  `TOPAL-COMPILER-ANONYMOUS-REPEATED-SUM-001` and
  `TOPAL-COMPILER-SUM-EQUALITY-001` retain the declared classifier
  separately from the exact layout of a nested payload. Compare
  only after selecting the common tag. Use canonical slots for
  a Record and keep the constructor's order for display.
  [Native comparisons](../topal-bootstrap/src/stages/unions.rs)
  include mismatched tags, aligned fields, missing and duplicate
  fields and nested positional variants. The shared tests reach
  278 of 322 and 272 of the original 306. Binding Record payloads,
  recursive declarations and debugger observations remain open.
* **Step 1, product reuse during self-translation.** Stage 2 reached
  status 71 with the nested sum change. Reserve 64 KiB for product
  reuse immediately after the short String table in the existing
  128 MiB arena. Mix just the two page offsets before selecting an
  aligned slot. Require exact identity of both fields for a hit.
  Repeat the complete fixed-point comparison with unchanged limits.
* **Step 2, structural comparison.** Under
  `TOPAL-COMPILER-STRUCTURAL-COMPARISON-001`, evaluate both operands
  once and align inline Record fields by label. Use canonical
  numeric conversions per field. For numeric pairs and nested
  pairs branch to the next comparison only after Equal. Compare
  all five operators, inferred and classified fields, incompatible
  shapes and duplicate labels. The
  [example](../../examples/language/equality-and-ordering.t) reaches
  279 of 322 and 273 of the original 306. General expression
  positions, wider products and nonnumeric order remain open.
* **Step 1, longer String joins.** The structural comparison change
  reached status 71 during stage 2. Both emitters now reserve a
  further 128 KiB of the same arena for linked String reuse. The
  index uses offsets within a page and both complete immutable
  operand pointers must match. Six traversals of a full input
  exercise reuse of the 24-byte nodes in the
  [label test](../topal-bootstrap/tests/fixtures/join-space.t).
  Retain earlier results across replacements. Avoid testing for
  the end of a table search until the key matches.
* **Step 2, compound packaged operands and nominal sum fields.**
  Under `TOPAL-COMPILER-COMPOUND-PACKAGED-OPERAND-001`, check
  positional arity or label membership against each operand before
  combining their fields. Preserve explicit evaluation order across
  the two operands and delay omitted defaults until both are ready.
  Keep the declared tag and payload representation for named sums
  under `TOPAL-COMPILER-SUM-PACKAGED-FIELD-001`. The
  [tests](../topal-bootstrap/src/stages/products.rs) check call
  order, signatures, wrong-side labels, duplicate fields and invalid
  defaults. These two examples bring coverage to 281 of 322 and
  275 of the original 306. Overloaded declarations and more general
  infix expressions still need checking.
* **Step 2, packaged Scope.** Keep the namespace and its binding
  position until all operands are supplied. Under
  `TOPAL-COMPILER-SCOPE-PACKAGED-FIELD-001`, pass the tag followed
  by the visible data in binding order. Check that later bindings
  and functions remain unavailable to the alias while a default
  `root` sees the new data. The [example](../../examples/language/scope-packaged-fields.t)
  brings first-stage coverage to 282 of 322. One Scope field
  and single-expression bodies are supported. General unused-body
  checking and debugging information remain open.
* **Step 2, packaged Function.** Under
  `TOPAL-COMPILER-FUNCTION-PACKAGED-FIELD-001`, retain the
  checked callable alongside its tag, reuse the private parameter
  path and forward its immutable captures. Check the single factory
  call, parameter order, closed symbolic default and rejection of
  invalid operands in the [example](../../examples/language/function-packaged-fields.t).
  This brings first-stage coverage to 283 of 322. Aggregate fields
  containing functions still need their own capture transport.
* **Step 2, remaining symbolic operators.** Keep the first tags
  stable under `TOPAL-COMPILER-SYMBOLIC-CALLABLE-EXPANDED-001`.
  Preserve proofs on both original operands for exact division,
  remainder and powers. Apply the existing range policy to each
  endpoint. Check zero divisors, negative exponents, invalid
  endpoints and arity. The [example](../../examples/language/expanded-callable-values.t)
  brings first-stage coverage to 284 of 322. Dynamic Result paths
  and evidence through arbitrary product bindings remain open.
* **Step 2, nominal values across a suspension.** Under
  `TOPAL-COMPILER-GENERATOR-RECURSIVE-NOMINAL-001`, check the
  declared enum, all three directions, the single consumption site,
  and the tag of each operand before emission. Load boxed tags only
  after the wrapper guards. Construct the final product after
  resumption and render each member through the enum declaration.
  The [tests](../topal-bootstrap/src/stages/generators.rs) vary
  names, vocabulary, ordinals and use sites. This brings first-stage
  coverage to 285 of 322. Debug metadata remains open.
* **Step 1, immutable List entries.** Stage two reached status 71
  during the nominal generator change. Reserve a separate 64 KiB
  table inside the same arena for initialized two-pointer cells.
  Keep all storage that needs a later write on the fresh allocation
  path, including singleton and Enum entries, control headers and
  Results. Compare both pointers and leave earlier cells intact
  on a collision. Check nine passes over a full input, Unicode
  and an empty source in the [entry test](../topal-bootstrap/tests/fixtures/entry-space.t).
  The full compiler reached a fixed point with these tables.
* **Step 2, nested numeric Lists and fold binders.** Keep the
  depth and Int or Nat leaf in a single classifier. Under
  `TOPAL-COMPILER-LIST-NESTED-INT-001`, generate a direct display
  and equality loop for each depth. Check empty, equal and differing
  rows, distinct leaf types and the count. The previously rejected
  empty nested List now has positive coverage. Keep the invalid
  scalar append as a separate rejection. Under
  `TOPAL-COLLECTION-FOLD-001` and `TOPAL-COMPILER-SUM-001`, unpack
  flat accumulator fields inside the loop and preserve evaluated
  entry bindings across a later Union declaration. The
  [example](../../examples/language/nested-list-sum-fold.t) brings
  first-stage coverage to 286 of 322. Arbitrary product rows and
  nested binder patterns still need separate handling.
* **Step 2, rows and optional tables.** Under
  `TOPAL-TYPE-PRODUCT-001` and `TOPAL-TYPE-OPTIONAL-BOUNDARY-001`,
  keep each field classifier through signatures, construction,
  selection, projection and display. Preserve the existing inline
  pair representations. A present empty table has a separate cell.
  Check first, filtered order and fold results under
  `TOPAL-COLLECTION-SELECT-001` and `TOPAL-COLLECTION-FOLD-001`.
  [Row tests](../topal-bootstrap/src/stages/products.rs) also compare
  the fields of a candidate for `TOPAL-LIST-CONTAINS-ENTRY-001`,
  including absence and zero. Reject duplicate binders, mixed Int and
  Nat lists and mismatched field types. These six examples bring
  first-stage coverage to 292 of 322. Equality of entire row containers
  and nested product binders remain open.
* **Step 2, row operands and Union alternatives.** Under
  `TOPAL-COMPILER-TUPLE-PARAMETER-001`, pass the second operand as
  one typed argument and project its fields at function entry. Keep
  flat row payloads distinct from inline pairs under
  `TOPAL-COMPILER-SUM-001` and `TOPAL-COMPILER-SUM-EQUALITY-001`.
  [Tests](../topal-bootstrap/src/stages/products.rs) compare selected
  payload fields and check prior values after `TOPAL-LIST-APPEND-001`
  on a List of inline pairs. A nested display visits the entire field
  graph before emitting text. These two examples bring first-stage
  coverage to 294 of 322. Further nested row patterns and mixed
  machine representations remain open.
* **Step 2, recursive scalar environments.** Under
  `TOPAL-COMPILER-RECURSIVE-SCALAR-ENVIRONMENT-001`, preserve both
  the termination proof and declaration visibility on the ordering
  pass. Propagate hidden scalar inputs across the certified graph
  before emitting direct calls. Check the [two-function example](../../examples/language/recursive-scalar-environments.t)
  and a [three-function cycle](../topal-bootstrap/src/stages/recursion.rs)
  with an intermediate function that selects neither value. Inspect
  parameter order and reject unproven edges and unavailable captures.
  Keep a returned row intact inside a larger product. First-stage
  coverage reaches 295 of 322 and 280 of the original 306. Debug
  information and recursive aggregate environments remain open.
* **Step 2, nested row reports.** Preserve each embedded product
  as one typed field. Under `TOPAL-COLLECTION-FOLD-001`, suspend
  the enclosing pattern during nested projections and check names
  across both levels. Under `TOPAL-LIST-CONTAINS-ENTRY-001`, emit
  typed comparisons for inner Lists, Optionals and products. Check
  missing values, equal contents, unequal fields and both length
  mismatches. The [example](../../examples/language/nested-row-reports.t)
  brings first-stage coverage to 296 of 322, including all 16 added
  since the 306-file inventory. General structural equality and
  debugger coverage remain open.
* **Step 1, symbol lookup.** The container implementation reached
  status 71 in stage two. Keep the search key and value in a pair
  across the lookup fold. Stop at the first key, including a key
  whose value is empty. The private Topal runtime also retains more
  short String prefixes inside the same 128 MiB arena. Stage two
  and stage three now agree on both module and executable bytes.
* **Step 2, fundamental containers and packaged fields.** Under
  `TOPAL-COMPILER-FUNDAMENTAL-CONTAINERS-001`, derive Array extents
  and Map key evidence from checked literal Lists. Test empty inputs,
  exact values beyond machine width, missing entries, all three
  collision policies and preservation of the input. Under
  `TOPAL-COMPILER-COLLECTION-PACKAGED-FIELD-001`, check the complete
  classifier and evaluate supplied operands once in source order.
  [Containers](../../examples/language/fundamental-containers.t) and
  [packages](../../examples/language/collection-packaged-fields.t)
  bring first-stage coverage to 298 of 322 and 282 of the original
  306. Dynamic evidence and debugger coverage remain open.
* **Step 1, lexer storage.** Stage two reached status 71 with the
  ordered List additions. Store only pending text and a stack in
  the scalar fold. The pair travels directly in the private calling
  convention. Check the two common append paths for reuse of the
  stack and absence of an allocated product. The diagnostic pass
  reconstructs the same lexer state at the recorded location.
* **Step 2, ordered List sequences.** Under
  `TOPAL-COMPILER-LIST-SEQUENCE-001`, compare exact positions with
  the known source count before emitting a segment traversal. Emit
  predicate actions in order. Preserve runtime `zip-exact` failures
  with their operation domain, code and source position. Check
  equal, unequal and empty inputs, both padding directions, one
  and many inserted values, invalid boundaries and action errors.
  The [sequence example](../../examples/language/list-sequence-operations.t)
  brings first-stage coverage to 299 of 322 and 283 of the original
  306. General count reasoning and debugger views remain open.
* **Step 2, forwarding captured parameters.** Under
  `TOPAL-COMPILER-FUNCTION-CAPTURE-PARAMETER-001`, check the
  classifier and argument order of each forwarding edge before
  specializing the chain. Pass the observation tag, source value
  and immutable captures to each private call. Keep the lexical
  parameter names separate from the caller's actual operands.
  Check a second forwarding edge, aggregate and scalar inputs,
  a nested declaration and rejected signatures and cycles. The
  [parameter example](../../examples/language/capturing-function-parameters.t)
  brings first-stage coverage to 300 of 322 and 284 of the original
  306. General callable bodies and debugger frames remain open.
* **Step 2, closed task transactions.** Under
  `TOPAL-COMPILER-TASK-DIRECT-001` and
  `TOPAL-COMPILER-TASK-STREAM-001`, check the private Nat field,
  lifecycle order and handler signatures, then lower the immediate
  FIFO to source-ordered actions on fresh instances. Finish a
  single-yield stream with Unit before the next delivery. Test
  instance isolation, arbitrary precision, renamed fields, message
  order, missing consumption, duplicate traversal and invalid bodies.
  [Declaration order](../../examples/language/task-declaration-order.t)
  and [message transactions](../../examples/language/task-message-transactions.t)
  bring first-stage coverage to 302 of 322 and 286 of the original
  306. General scheduling, effects and task debug views remain open.
* **Step 2, exact overloaded environments.** Under
  `TOPAL-COMPILER-OVERLOAD-ENVIRONMENT-001`, assign private names
  to distinct input families before checking the call graph. Check
  the complete argument, visibility and independent recursion proof
  using the same identity as the capture pass. Verify the precise
  ABI of cross-overload, root, context, recursive and product calls.
  Reject collisions, unavailable members and ambiguous conversions.
  The [overload example](../../examples/language/overload-environments.t)
  brings first-stage coverage to 303 of 322 and 287 of the original
  306. General overload evidence and debug views remain open.
* **Step 2, local named environments.** Under
  `TOPAL-COMPILER-LOCAL-FUNCTION-ENVIRONMENT-001`, follow a
  visible Function through aliases in a nullary body. Reject a
  later overload that would change the snapshot. Forward the
  nested target's qualified reads in enclosing declaration order.
  Keep them separate from lexical values and check each leaf when
  displaying a returned product containing pairs. The
  [local example](../../examples/language/local-function-environments.t)
  brings first-stage coverage to 304 of 322 and 288 of the original
  306. General alias scopes and debug frames remain open.
* **Step 2, checked external locations.** Under
  `TOPAL-COMPILER-EXTERNAL-LOCATION-001`, bind names and check
  the five layout schemas, range and offsets. Compute the inclusive
  final byte with exact decimal addition before selecting the
  private runtime. The runtime keeps the address as data, owns the
  initialized snapshot and emits distinct ordered write and read
  calls. Check alignment, exact fit, a one-byte overrun and both
  ends of the unsigned 32-bit domain. The [location example](../../examples/language/external-layout-location.t)
  brings first-stage coverage to 305 of 322 and 289 of the original
  306. General layouts, device adapters and debug views remain open.
* **Step 1, compiler input and working storage.** The 1,035,888-byte
  location revision left 12,688 bytes for new source. Its first pass
  rejected a scalar fold inside an argument. The retry exhausted
  working storage in both revisions. Split the fold into a binding.
  The protocol encoder, stream runtime and source checking together
  require more than the remaining space. Lexer and lookup pairs and
  immutable reuse tables had already reduced working storage.
  Removing comments would save about 68 KiB without reducing the
  checked declarations or their generated code. Separate compilation
  would require a new dependency and linkage contract for the single
  source profile. Under `TOPAL-BOOT-PROFILE-008` retain the same
  operations, with 2 MiB of compiler source and a 256 MiB private
  arena to maintain the same temporary space per input byte. Keep
  the module, diagnostic and application limits unchanged.
  Check exact and excessive source lengths, normalization boundaries
  and linked capacities in both emitters. Exercise the original
  allocation regression tests at the revision 7 limits.
* **Step 2, native serialization.** Under
  `TOPAL-COMPILER-NATIVE-SERIALIZATION-001`, encode a closed
  protocol 1.0 stream with exact decimal division, shortest
  varints, first-use type IDs and source-ordered Record fields.
  Copy the immutable expected bytes to a private descriptor.
  Verify the count and each byte before returning the retained
  value. Check the complete canonical example, a reused partial
  application, repeated IDs, large signed magnitudes, multi-byte
  lengths and rejected schemas. The [stream example](../../examples/language/native-serialization.t)
  brings first-stage coverage to 306 of 322 and 290 of the original
  306. General NFC text, dynamic streams and debug views remain open.
* **Step 2, structured package fields.** Under
  `TOPAL-COMPILER-STRUCTURED-PACKAGED-FIELD-001`, keep a complete
  Tuple or Record in one parameter. Use the same canonical Record
  schema for constructors, defaults, calls and local projections.
  Test the order and number of initializer calls, reordered labels,
  nested result display and rejected field types. A named `lang version`
  only selects serialization with the complete serialization operator.
  The [structured fields example](../../examples/language/structured-packaged-function-fields.t)
  brings first-stage coverage to 307 of 322 and 291 of the original
  306. Recursive Record fields and debug views remain open.
* **Step 2, exact Function products.** The
  [private call tests](../topal-bootstrap/src/stages/function_products.rs)
  cover seven additional programs for Tuple and Record transport,
  captured arguments, package fields, repeated patterns, overload
  selection and escaping nested functions. Track each value's source
  identity separately from its operand and hidden capture paths under
  `TOPAL-COMPILER-FUNCTION-AGGREGATE-001`,
  `TOPAL-COMPILER-FUNCTION-AGGREGATE-CAPTURE-001` and
  `TOPAL-COMPILER-FUNCTION-ENVIRONMENT-BOUNDARY-001`. Compare
  mismatched captures in both a Record and a nested Tuple. Require
  direct calls and preserve the original error and exit status.
  First-stage coverage reaches 314 of 322 and 298 of the original
  306. Dynamic function selection, complete checks for unused
  bodies, separate compilation and source debug views remain open.
* **Step 2, exact container environments.** The
  [container tests](../topal-bootstrap/src/stages/function_containers.rs)
  cover six more shared examples. Retain the selected Optional, nominal
  Sum or arithmetic Result, the finite List positions, the exact Array
  extent and the surviving Map keys. Preserve only the relevant
  captures across projections. Reuse the original Error on a failed
  Result projection and check its division site. Two earlier negative
  tests now execute valid forwarding programs, one with an explicit
  replacement argument and one with a returned captured parameter.
  First-stage coverage reaches 320 of 322 and 304 of the original
  306. General payloads, dynamically selected alternatives, checking
  every inactive action and source debug views remain open.
- [Aggregate environments and Record results](../topal-bootstrap/src/stages/record_boundaries.rs)
  cover `TOPAL-COMPILER-AGGREGATE-ENVIRONMENT-001` and
  `TOPAL-COMPILER-RECORD-BOUNDARY-001`. Private calls carry the
  defining or live root aggregate, including through a direct guarded
  predecessor call. Each Record decision joins fields and construction
  positions separately. Tests check the selected order, a reordered
  constructor, changed recursion counts, invalid measures, labels,
  captures and decisions. Under `TOPAL-COMPILER-SUM-FUNCTION-001` a
  nullary alternative is valid even if another alternative would need
  a Function. The focused native tests reach 322 of 322 shared language
  sources, including all 306 in the original inventory. Cross-file
  applications, wider branch and recursion forms and source debug
  views remain separate obligations.
* **Steps 2 and 3, additional application inventory.** The
  [unit tests](../topal-bootstrap/src/stages/units.rs) execute the three
  successful debugger sources and the two directory applications. Check
  line-leading documentation trivia under `TOPAL-DOC-LEX-001`, preserve
  private module bindings and match a complete published path under
  `TOPAL-NAMESPACE-ROOT-001`. Changing the dependency changes the result.
  The two diagnostic programs and failing debugger history reject with
  status 65 and no module. Precise diagnostics and debugger behavior
  remain separate. The rebuilt compiler test now compares the bytes of
  successful native cases with the shared language inventory. Directory
  discovery supplies no compiler input. The first call to stage two on
  the 322-example revision exhausted storage before a fixed point.
* **Step 1, remaining private String bounds.** Both emitters still
  compared a joined length and a pending right-operand pointer against
  the revision 7 capacity. Under `TOPAL-BOOT-PROFILE-008` derive both
  limits from the same linked arena size used by allocation. Reserve
  the eight bytes for the header or pending pointer, respectively.
  The [linked length test](../topal-bootstrap/tests/fixtures/join-bound.t)
  tests either side of that boundary. The
  [tail test](../topal-bootstrap/tests/fixtures/retained-tails.t)
  forces flattening after 144 MiB of reachable List nodes. Check
  both emitters and the previous compiler and application limits.
* **Step 3, dependency-only applications.** The
  [transfer tests](../topal-bootstrap/src/stages/transfer.rs) compile
  [packet-filter.t](../../examples/data-transfer/packet-filter.t)
  unchanged. Check `TOPAL-SYN-LIBRARY-001` declarations before erasing
  unused dependencies under `TOPAL-COMPILER-LIBRARY-DEPENDENCY-001`.
  Preserve exact Nat evidence at each homogeneous Tuple position.
  A root Boolean projection checks the predicate once, retaining the
  previous code and bindings when declaring a new constraint. A failed
  check ends execution with the Error and status 1. Compare both paths,
  noncanonical dependency declarations, collisions in predicate names
  and negative Tuple fields. This is one of three transfer programs.
  Qualified source dependencies and the application suite remain open.
* **Step 3, published function dependencies.** The
  [library tests](../topal-bootstrap/src/stages/libraries.rs) execute
  the two remaining transfer programs from their original application
  and library sources. Resolve qualified aliases against published
  members and follow each helper under its defining scope. Check the
  selected bodies separately from application names. Changing a
  helper changes the output. Reject private, absent, ambiguous and
  version-mismatched selections. Preserve field-level Nat evidence and
  destructure both operands of a pair call. A private application
  entry also checks fresh String inputs and returns an Int. This
  also distinguishes Scope from a (Nat, String) prefix. It covers
  parts of `TOPAL-COMPILER-LIBRARY-SOURCE-001` and
  `TOPAL-COMPILER-LIBRARY-MODULE-SELECTION-001`. First-stage coverage
  reaches 330 of 353 runnable examples. The 23 Advent of Code
  applications, public dependency metadata and wider library
  resolution remain open.
* **Steps 2 and 3, input-dependent applications.** The
  [application tests](../topal-bootstrap/src/stages/applications.rs)
  build private Linux x86-64 programs from unchanged Topal sources.
  Pass the input only to the published application. Compare stdout
  bytes against the independent files under
  [tests](../../tests/advent-of-code/2025), then change the input.
  Both day 1 programs select `std` functions for line splitting,
  prefix testing, dropping Characters and parsing signed text.
  Reuse exact arithmetic and retain the enclosing function's
  operands when compiling a nested declaration. Check field order
  at the private Tuple boundary and use the declared accumulator
  type when adapting a fold seed. The private ASCII transform
  adapter and checked source literals limit the reachable characters.
  Its freestanding Topal segmentation handles all ASCII scalars,
  including the CRLF boundary. Public Unicode traversal, broader
  source specialization and 21 other applications remain open.
* **Step 3, List payloads across modules.** The same native tests
  now compare day 9 part 1 and both day 11 outputs. Select and unpack
  nested Lists only on the present branch. Recheck the equality-only
  containment helpers with String operands. Use the complete
  `TOPAL-TYPE-LIST-CONSTRUCT-001` tail classifier and run a pure
  entry initializer once before the application body. Changed inputs
  cover signed coordinates, an extra field, a cycle, a missing
  mandatory node and the opposite visit order. The first-stage
  compiler has executed 335 of 353 runnable examples.
* **Step 3, scalar specialization and comparisons.** Build both
  day 7 applications and day 10 part 1. Specialize a selected
  single-variable generic declaration for private scalar operands,
  respecting parameter shadowing. Check its body again after each
  substitution. Altering the helper changes the output, while an
  incompatible element type or unresolved capability fails before
  publication. Preserve one subject across a sequence of comparison
  cases. This covers part of `TOPAL-COMPILER-LIBRARY-GENERIC-001`.
  First-stage native coverage reaches 338 of 353 runnable examples.
* **Steps 2 and 3, root data and direct finite iteration.** Check
  immutable initializers once in the application entry frame, then
  forward their operands across the ordered call graph. Evaluate
  each candidate before publishing it and advance only on acceptance
  under `TOPAL-COMPILER-GENERATOR-ITERATE-COLLECT-001`. Preserve
  exact integers and check the Nat refinement at the use site.
  Day 4 part 1 now exercises source-defined decimal formatting,
  mixed signed coordinate pairs and several root declarations.
  Regression cases compare yield order and an empty collection,
  and reject a captured step, a missing bound, a malformed binder
  and incorrect step and predicate results. First-stage coverage
  reaches 339 of 353 runnable examples.
* **Steps 2 and 3, specialization at the application call site.**
  The 339-example revision passed 43 bootstrap tests, including
  identical LLVM and native compiler rebuilds. The next
  [application tests](../topal-bootstrap/src/stages/applications.rs)
  exercise dependencies of the remaining programs independently.
  Select disjoint overloads and bind two classifier variables to
  actual shapes, then check the selected body in its defining
  context. This includes nested `zip` and `index-of` helpers,
  tuple item patterns, validation of a source String constraint,
  Range projections, natural exponents and List containment for
  Int pairs. Preserve source grouping under `TOPAL-SYN-GRAMMAR-001`.
  Carry a nonempty first-List obligation through calls using
  `entry-count` as a divisor. Only the matching receiver's fold
  body discharges it. Reject an unguarded call and a different
  List under `TOPAL-NUM-DIVZERO-001`. Synthetic tests do not
  add examples. The remaining 14 programs use immutable outer
  bounds under `TOPAL-COMP-GENERATOR-ITERATE-COLLECT-001`.
* **Steps 2 and 3, finite iteration with immutable bounds.**
  With the approved extension to
  [direct iteration](../../spec/compiler.md#topal-compiler-generator-iterate-collect-001--finite-iterate-collection),
  capture only invariant upper bounds and offsets for a unit
  increment. Resolve them in lexical scope and keep predicate
  evaluation inside the loop. Check the boundary with empty,
  shadowing, changing-input and rejection cases. Check Nat when
  appending to a List and infer signed fold results from operands.
  All 23 original Advent of Code applications pass first-stage
  compilation, golden output and changed-input runs. The test
  compares completed runs to the names in the fixture directory.
  The previous total of 353 omitted the Boolean program under
  `examples/linter`, which also contains declarations and lint rules.
* **Steps 2 and 3, declaration results and root decisions.**
  The 353-program revision passed 43 tests, including the native
  fixed point. Under `TOPAL-EXEC-BLOCK-001`, preserve initializer
  evaluation and return Unit for a final binding, checked Union
  or supported function declaration without a transform entry.
  Under `TOPAL-DECISION-BOOLEAN-001`, reuse the typed branch
  operations for a root Boolean decision. Check that the generated
  module evaluates the subject once and calls only on the chosen
  branch. The [linter cases](../topal-bootstrap/src/stages/lint_examples.rs)
  run all seven originals at stage one. Further Topal expressions
  use the two declarations and call all four static rules with
  literal facts. Check the original rule's size, signature and
  pure expression budget before use. The four original modules also
  pass `topal-lint --check-rule` under `TOPAL-LINT-VARIANT-001`.
  [Coverage](../topal-bootstrap/src/stages/inventory.rs) now checks
  every source under `examples/` after execution. Keep the two
  directory dependencies and three expected failures distinct from
  positive program checks.
  An earlier test treated the omission of a final Boolean
  expression as an error. The reference interpreter returned
  `()` for the preceding bindings and both declaration examples.
  The test now compares that value and rejects an unfinished
  initializer separately. The interpreter reports
  `E-DISCARDED-VALUE` at the subject of the Boolean example.
  The Topal compiler follows [the decision syntax](../../docs/syntax.md#decision-tables)
  and [the phrase grammar](../../spec/syntax.md#topal-syn-grammar-001--phrase-grammar),
  which admit the decision as a source statement.
* **Step 1, bootstrap storage under TOPAL-BOOT-PROFILE-008.**
  Stage one exhausted its private arena during the library work.
  Keep all profile limits. Share literal descriptors and short
  prefixes. Distinguish List construction from ordinary product
  construction so both emitters can reuse fully initialized List
  cells. Test nine traversals at the older limit. Reserve separate
  temporary products in functions returning String or List String
  only where a product cannot escape. Bound this space to 32 pointer
  slots per invocation and keep repeated sites out of the frame.
  Exercise empty, nonempty, nested and returned fold states.
  These storage checks alone could not establish why translation
  failed. A smaller source check separately exposed a rejected
  double parameter pattern in a new helper.
* **Steps 2 and 3, closed library calls.** The new
  [stage cases](../topal-bootstrap/src/stages/standard.rs) run 11 of
  the 25 [standard library programs](../../tests/standard-library)
  at stage one. The harness, HTTP, addresses, I²C, spans, build graph,
  store, queues, geometry, machine and packing cases produce the
  expected Boolean values. Resolve inline parameters before following
  module dependencies. Check source-defined predicates, specialize
  whole product arguments and compare nested products field by field.
  Check failure and rejection independently. Under
  `TOPAL-COMPILER-LIBRARY-NAT-PAIR-FOLD-001`, put the two pointers
  and link directly in the immutable node and follow the third word
  in the fold. All 23 application programs still pass at stage one.
  Replacing the two unpacked parameter groups with a single
  accumulator allowed the 1,392,134-byte compiler source to rebuild
  to identical LLVM and 1,476,912-byte stage 2 and 3 executables.
  The next parsing case requires equality over nested Lists and
  Optionals and traversal of strings with combining marks. Public
  dependency metadata and debug information remain open.

# Building the self-hosted Topal compiler

The Rust builder accepts [bootstrap-compiler/8](../../spec/compiler-bootstrap.md)
as a private build argument. It shares only the Rust source and syntax
crates with the existing tools. Its input is the [compiler written in
Topal](../compiler/compiler.t). Its output is a native compiler that reads
new source from standard input and writes LLVM IR. It never evaluates
that input as commands.

The [implementation plan](../compiler/PLAN.md) tracks the work from
this self-build to full compiler conformance.

## Reproduce the bootstrap

Use Linux x86-64, Rust 1.97 with the LLVM 22 tools component and GNU
assembler. Run from the repository root with the locked dependencies
available offline. This one Cargo invocation builds and publishes the
self-hosted compiler. It needs no preinstalled Topal or build script.
The repository's existing bounded runner provides host resource limits.

```sh
rtk scripts/run_bounded.py --memory-limit 1455M -- cargo run --offline --locked -j1 -p topal-bootstrap -- --self-host bootstrap-compiler/8 src/compiler/compiler.t target/topalc-self-hosted
```

Use `--self-host` only with trusted compiler source. It runs stages 1
and 2 on the checked source snapshot. It verifies and links the resulting
modules, compares module and executable bytes and publishes stage 3 by
rename. Any failure leaves the previous output intact. Omitting the flag
only builds stage 1 and never executes the supplied compiler.

To check stage 1 independently in a fresh build directory, use a new
numbered directory under the ignored Cargo output directory.

```sh
rtk proxy mkdir -p target/bootstrap &&
work=$(rtk scripts/run_bounded.py --reserve-dir target/bootstrap) &&
rtk scripts/run_bounded.py --memory-limit 1455M -- cargo build --offline --locked -j1 -p topal-bootstrap --target-dir "$work/build" &&
rtk scripts/run_bounded.py --memory-limit 512M -- "$work/build/debug/topal-bootstrap" bootstrap-compiler/8 src/compiler/compiler.t "$work/topalc" &&
rtk scripts/run_bounded.py --memory-limit 512M -- "$work/topalc" < src/topal-bootstrap/tests/fixtures/xor.t
```

The last step emits a module with an `xor i1` instruction. Inspect
the process status before using any output. The caller owns the
numbered directory. Build artifacts, including the compiler and emitted
modules, stay outside version control.

```sh
rtk scripts/run_bounded.py --memory-limit 1455M -- cargo test --offline --locked -j1 -p topal-bootstrap -- --test-threads=1
```

The [bootstrap tests](src/stages.rs) build stage 1 with Rust. Stage 1
compiles the same Topal source to produce stage 2, which compiles it
again to produce stage 3. Each build uses LLVM 22 verification, object
generation and static linking. The fixed-point test checks source
function identities, exact module text and executable bytes for stages
2 and 3. The generated module identifies its input as `stdin.t` so the
temporary LLVM filename cannot change the executable's file table.
The first and last compilers build the same independent programs
and reject invalid ones without emitting partial modules. The tests
run the results on fresh inputs. The [reader comparison](src/stages/reader.rs)
compiles the same Topal reader declarations at both stages and compares
each logical token of the complete compiler source with the shared
lexer after layout and literal composition. It also checks variable
indentation, BOM removal, CRLF conversion and tagged
String contents. The test records token byte lengths, which keeps
multiline contents distinct from layout markers.
A failed stage stops that chain. Other tests exercise
unsupported constructs, input rejection, and preservation of an earlier
output on failed verification.

After rebuilding, the [inventory check](src/stages/inventory.rs) matches
every Topal source under [examples](../../examples/) against the source
of a completed check. It distinguishes 360 native runs, two modules
compiled with their directory applications and three expected rejections.
Tests name each input explicitly. Discovery only checks coverage.

## Current boundary

The Topal compiler accepts the supported common subset of `v0.1` and
`v0.2` programs. The required `use language (version is v0.1)` or
`use language (version is v0.2)` header may follow a hashbang and comments.
The compiler accepts zero patch and build components, records the canonical
revision and Unicode context in the LLVM text and respects the
[`v0.2` property names](../../spec/contracts-and-evidence.md#topal-evidence-name-001--language-owned-property-vocabulary).
The [v0.1 lint context](../../examples/language/lint-language-variant.t)
retains the canonical feature in `lang context` and exposes the empty
`lang lint` Scope. That value grants no authority and carries no
root bindings. Duplicate selections of `lint` have the same meaning.
Both revisions accept an explicitly empty feature collection. Other
feature selections and assurance clauses are rejected. Both revisions
accept declarations, a closed program or declarations followed by a
closed program. The private builder still requires `v0.1` compiler source.

The [linter examples](src/stages/lint_examples.rs) include a root Boolean
decision with two delayed actions. A final binding, Union or supported
function declaration with no transform entry yields `()`. The suite also
uses the declared values and calls each of the four static rules with
literal facts after checking the original module's signature, pure syntax
and resource limits. These calls test ordinary compiled Topal expressions.
No application state or lint execution authority is supplied.

The compiler reader accepts UTF-8 in String literals and comments. Root value
names also admit a checked subset of NFC Latin and Greek letters,
pictographs, embedded plus signs and question marks. References to these names use
the checked initializer operand. Function names and literal tags
remain ASCII. It recognizes blank lines and ordinary and tagged
multiline String literals. It checks indentation at function-body and
decision-arm depth, continuing expressions inside parentheses and
preserving statement boundaries inside braces.
The [alternate layout](tests/fixtures/layout.t) must produce the same
module as the decision example. A final line feed is optional.
Ordinary units share identical String literals and decision keys.
In units with explicit returns, closed Unicode operations or index
selection the compiler emits literals as it reaches them,
keeping abandoned operands and unreachable tails out of the module.

The [closed Unicode checks](src/stages/unicode.rs) compare ordinary
literal and root String operands with the selected Unicode 17 context.
The compiler handles regular ASCII, Latin and Greek letter pairs from
its table, the listed special cases and contextual final sigma. NFC,
NFD and canonical equivalence cover ASCII and the explicit Latin
composition pairs. Unrecognized mappings and dynamic operands fail
checking. Full Unicode coverage remains open.

The same tests compare closed Character traversal with
`topal_source::characters`. Supported classes include printable
ASCII, controls after source normalization, the case table's
letters, U+0300 through U+036F, variation selectors, emoji
modifiers, regional indicators and the listed pictographs with
ZWJ. The compiler rejects unknown classes. A direct unmodified
collection returns the preserved String. The checked foreach
action discards the String conversion of the current Character.
A single named generator can transfer to a consumer or arrive
from a factory. A Unit-only consumer closes it on return.
The same boundary proof validates a literal Character and selects
an Optional Character with a closed literal index. A negative or
out-of-bounds index gives None. Both String counts use the number
of clusters, including for a sequence with several scalars per
Character. These operations reject unknown text or indexes.
An immutable List Character can also be constructed from checked
entries or by collecting a closed Character traversal. The tests
compare all entries with separate scalar traversal of the same
source, including accents and a joined emoji.

The [diagnostic controls](../../examples/language/diagnostic-controls.t)
are checked at file scope and in ordinary function bodies. Warning
controls take a single identifier. Structured controls recognize the
four [registered best-practice identities](../../best-practices/entries/lang).
Each context tracks its pending statement and its own suppression
stack. Balanced controls disappear before lowering. This compiler
does not yet emit configurable warnings. The
[parser comparisons](src/stages/reader.rs) check the first diagnostic
for an unmatched or mismatched pop, missing target and open region
at a context boundary. General syntax recovery and controls in other
lexical contexts remain open.

* [Boolean bindings](tests/fixtures/bindings.t) and
  [decision tables](tests/fixtures/decisions.t) exercise programs beyond
  the private profile. Boolean values can appear in function signatures,
  flat products, local bindings and root expressions. The compiler evaluates
  both operands before emitting `and`, `or` or `xor`. A table tests its
  subject once and evaluates the selected action. See
  [Boolean semantics](../../spec/type-system.md#topal-type-boolean-logic-001--eager-logical-application),
  [decisions](../../spec/decisions.md#topal-decision-boolean-001--complete-boolean-decision-table)
  and [application order](../../docs/syntax.md#expressions-and-application).
  A closed program ends in an unindented result of type Unit, Boolean,
  Int, String, a supported enum, Union, Variant, Optional or List, or a
  flat product of these types. A scalar result can also be `Completed`
  or an empty Effect.
  Root and local bindings may carry explicit classifiers. An unclassified
  discard evaluates its expression without introducing a name.
  The display record includes a line feed.
* [Completion evidence](../../examples/language/completed-evidence.t)
  remains distinct from Unit. A scalar `Completed` value uses a private
  `i8` with the sole value zero. Calls, bindings, returns, decisions and
  fold accumulators preserve that type. The test checks that the call
  returning completion evidence remains in the emitted module even when
  the display text is known.
* The empty [Effect row](../../examples/language/effect-function-boundary.t)
  has its own checked identity. `Effects ()` creates an inert value.
  The compiler rejects nonempty rows, implicit conversions to or from
  completion evidence and Unit, and effect annotations on functions.
  [Lists of Effect](../../examples/language/effect-list.t) and Lists
  of Completed use private nodes with a one-byte head. Their only
  admitted payloads are singletons, so equality compares lengths.
  Decisions and folds load the head only from a present entry.
  A [pair containing completion evidence or an empty Effect](../../examples/language/completion-effect-value.t)
  uses a private, unpacked LLVM struct. Construction, parameter
  decomposition, calls and results preserve both field types without
  allocating a pair. Wider positional results preserve the one-byte
  field in the nested prefix, including after a pointer-only prefix.
* Local and root Record bindings can [infer or check each field](tests/fixtures/record-classifiers.t)
  of type Int, String, Boolean, Unit, Completed or empty Effect.
  [Container fields](tests/fixtures/record-containers.t) can hold a
  List of any of those six types or an Optional Int, String, Boolean
  or Unit. A field classifier or the base field in a reconstruction
  supplies the context for bare `None`, `Empty` and `Entry`.
  Selection reuses the initializer's value. [Reconstruction](../../examples/language/record-reconstruction.t)
  evaluates replacements in source order using the original scope.
  The new value keeps the original [display order](tests/fixtures/record-display.t).
  A [final Tuple](../../examples/language/strings-and-products.t)
  can display bound Records alongside supported scalars and pairs.
  Character counts can retain a String selected from a Record and
  joined with another known String, including across a grapheme boundary.
  An ordinary function with [one Record input](tests/fixtures/record-boundaries.t)
  can select fields for a scalar result or return that input intact.
  At a binding or as the final result, a call can take a literal or a
  named Record. Its private struct holds values in canonical label order
  followed by their display indices. Forwarding preserves the input
  permutation, so the caller can reuse the known construction order.
  Nested Records, new Record results, decisions that change the
  permutation, calls in larger expressions and source diagnostics
  remain open. The reference interpreter currently rejects the explicit field
  classifier with `E-EXPECTED-EXPRESSION`. Compare its inferred spelling
  and check equal native IR for both forms.
* [Two-field products](tests/fixtures/pair-equality.t) of Int, String,
  Boolean, Unit, enum and [List or Optional fields](tests/fixtures/tuple-containers.t) use
  unpacked LLVM structs. The compiler constructs and unpacks both
  fields directly. Pair equality evaluates both operands before
  comparing corresponding fields. It also handles Completed and
  supported nominal sums, including a different active tag on either
  side. A Function field has no such comparison. Longer products
  of pointer fields still use private bootstrap cells. A longer mixed
  parameter can have a pointer prefix followed by typed fields.
  [Wider equality](../../examples/language/tuple-equality.t) walks
  the two evaluated products using those existing layouts. It
  requires matching classifiers and equality for every field,
  including the leaves of nested pairs.
  [Structural comparison](../../examples/language/equality-and-ordering.t)
  also supports lexicographic order of numeric pairs and trees of
  such pairs. Both complete operands run before comparison. Only
  tied fields advance to the next comparison. Two inline Records
  can compare equal with different field orders. Both paths use
  exact numeric conversions per field. Embedded comparisons,
  wider ordering and general field types remain open.
  Decomposition follows each intermediate layout, including discards.
  A [List of pairs](../../examples/language/list-int-string-pair-values.t)
  accepts Int and String in either field. The node stores both fields
  inline followed by the remaining List. Equality examines the first
  field before touching the second. The [pair List tests](src/stages/products.rs)
  also exercise an empty List, decisions, counting, display, labeled
  and anonymous calls, Tuple results and Record forwarding.
  An [Int pair map](../../examples/language/anonymous-product-pattern.t)
  loads both fields from each node in order. The action may be inline
  or retained in an anonymous Function binding. It must bind two
  distinct names and produce an Int.
  A [List of Int and String pair Lists](../../examples/language/nested-lists.t)
  keeps separate inner and outer links. Outer equality compares each
  pair List in order. The first row can be present and empty, which
  displays as `Some Empty`. This case supports neither arbitrary List
  depth nor other recursive element classifiers.
  An anonymous pair pattern forwarding to a named function can bind
  different field classifiers. The compiler checks the body at its
  definition and specializes again against the actual argument.
* [Nested pairs](tests/fixtures/nested-products.t) with Int, String,
  Boolean, Unit, Completed and empty Effect leaves preserve each
  boundary as a nested LLVM struct. The same field description drives
  [parameter and overload selection](../../examples/language/tuple-function-parameters.t),
  results, nominal payload slots, equality and display. A pair passed
  as one argument stays intact. A selected binary function receives
  the two fields after one evaluation of the argument. Wider nested
  products, general leaf types and nested named parameter patterns remain open.
* [Immutable local bindings](tests/fixtures/binding-reuse.t) of
  String and List String can reuse an existing operand within a
  function. This includes uses in String matchers, decision actions
  and fold receivers. Preserve named operands in units with Function
  values, braced initializers or root data selections.
* [Finite Int values](tests/fixtures/integers.t) retain all decimal
  digits through bindings, products, calls and return values. The reader
  validates decimal, [binary, octal and hexadecimal](tests/fixtures/radix.t)
  grouping, converts each magnitude exactly and canonicalizes negative zero. Equality
  and inequality require two values of the same supported scalar type
  (Unit, Boolean, Int, String, Completed, empty Effect or a declared enum).
* [Optional values](../../examples/language/optional-values.t) support
  Int, [finite Rational](../../examples/language/optional-rational-values.t),
  String, Unit, [Boolean](../../examples/language/optional-boolean-values.t),
  `List Int` and `(Int, List Int)` payloads.
  A classified binding or a function result can supply the type
  for bare `None`. Equality checks both alternatives before comparing
  payloads, including [exact String equality](../../examples/language/string-exact-equality.t).
  A [decision](../../examples/language/function-return-optional-decision-actions.t)
  binds its payload only in the selected `Some` action. A present cell
  distinguishes `Some false` from absence even when the Boolean uses a
  null pointer. Two present Rational values compare their reduced
  numerators and denominators. Optional Error and Optional SourceLocation
  support observation and decisions without derived equality.
  Nested Optionals remain unsupported.
* [Typed lists](tests/fixtures/typed-lists.t) support Int, String, Unit,
  Boolean, Completed, empty Effect, [Nat](../../examples/language/list-nat-values.t),
  [Rational](../../examples/language/list-rational-values.t),
  [Optional Rational](../../examples/language/list-optional-rational-values.t),
  [Optional Int](../../examples/language/list-optional-int-values.t)
  and [Optional String](../../examples/language/list-optional-string-values.t)
  elements. The Optional header stays inside the entry. A null head
  denotes a present entry holding None. A classified binding or
  a function result supplies the element type for an `Entry` chain ending in `Empty`.
  The compiler also checks [list operations](tests/fixtures/list-values.t)
  including `empty List T`, `one`, `prepend`, `append`, `concat`,
  `reverse`, `first`, `empty?`, `entry-count`, structural equality,
  ordered folds and
  [decisions](../../examples/language/function-return-list-decision-actions.t)
  in either arm order. Only the selected `Entry` action sees its two
  bindings. Local names take precedence over the `empty` constructor.
  Display and equality traverse immutable nodes iteratively. Reversing
  or extending a list preserves the original. For element types admitted
  in an Optional, `first` returns it without copying the tail.
  For [Int Lists](../../examples/language/lists.t), `uncons` returns
  an Optional pair of the head and tail. The `rest` projection returns
  `Some Empty` for a singleton and `None` for an empty List.
  [Inline anonymous functions](../../examples/language/anonymous-list-functions.t)
  support Int List `map`, `select` and Int-state `fold`, including
  inside product fields. The compiler specializes each body in a
  forward loop with lexical captures. Map and select reverse a private
  accumulator to preserve source order. The receiver runs once before
  the fold seed, even for an empty List. An inline
  [fold over a computed List](tests/fixtures/computed-folds.t)
  shares the named List loop and checks the accumulator against the
  initial state, including a two-field product.
  A [bound anonymous function](../../examples/language/bound-anonymous-functions.t)
  keeps its parameter names, body tokens and immutable defining scope.
  A caller can shadow a captured value without changing the callback.
  A fold seed sees the caller's bindings. The compiler checks the
  body before accepting a definition and checks its result against
  each operation. Its display includes the arity.
  [Nested numeric Lists](../../examples/language/nested-list-sum-fold.t)
  preserve both depth and the Int or Nat leaf. Equality checks
  corresponding entries before advancing at each level. A fold
  can retain a nominal sum or unpack a flat accumulator. A Union
  declared after entry bindings preserves their evaluated operands.
* Lists can contain [flat rows](../../examples/language/list-product-values.t).
  Selection preserves the original rows. Containment checks each
  comparable field, including [optional values](../../examples/language/optional-row-fields.t).
  A [fold](../../examples/language/optional-list-row-fold.t) can
  discard its accumulated result by returning None. An optional
  [sample](../../examples/language/optional-row-samples.t) keeps its
  Int or Nat list classifier. Nested [coordinates](../../examples/language/optional-row-coordinates.t)
  and [tables](../../examples/language/optional-row-tables.t) keep
  absence distinct from a missing field or an empty table. These
  cases use pointer-valued rows. The compact scalar pair layout
  remains unchanged. Whole row container equality remains unsupported.
  [Optional tables](../../examples/language/optional-tables.t)
  pass a group of Lists as one argument to a binary function. Appending
  an inline pair preserves both fields and the previous List. A
  [Union alternative](../../examples/language/list-product-sum-fold.t)
  can retain an entire flat row across a fold. The active alternative
  determines which row fields to compare or display.
  [Nested row reports](../../examples/language/nested-row-reports.t)
  unpack a product inside a fold binder. Containment checks nested
  field values, Optional presence and the lengths of inner Lists.
* [Fundamental containers](../../examples/language/fundamental-containers.t)
  preserve the extent of an Array of Int, the distinct elements of
  a Set, the total and per-element counts of a Bag and the chosen
  duplicate-key policy of a String-to-Int Map. Closed literal Lists
  supply the extent or uniqueness proof where needed. A duplicate
  under `reject` produces `E-MAP-KEY-COLLISION` before emission.
  [Packaged fields](../../examples/language/collection-packaged-fields.t)
  retain their exact classifiers across a call. An Array keeps its
  immutable source. Other builders update only fresh cells before
  publishing the header. Dynamic positions and runtime collision
  diagnostics remain open.
* [Overload environments](../../examples/language/overload-environments.t)
  support separated unary Int, Boolean, String, Tuple and Record
  input families. A literal or a known parameter can select a
  declaration before the capture graph is built. Each call then
  receives the selected declaration's ordered captures. Ambiguous
  choices and collisions with generated names fail closed.
* [Recursive scalar captures](../../examples/language/recursive-scalar-environments.t)
  keep the defining context and live root in distinct hidden
  arguments. Once a cycle passes its ordinary termination check,
  every member forwards the required values, including a member
  that reads neither directly. The entry point can retain each
  returned row as a distinct field of the result.
* [Direct nested functions](../../examples/language/nested-functions.t)
  support one ordinary unary declaration and an expression body.
  Int, Rational, Boolean, String and Unit can cross this boundary.
  The parameter precedes the lexical captures in the private call.
  The same-named outer value is hidden. A nullary enclosing function
  can also retain [local aliases](../../examples/language/local-function-environments.t)
  of a visible named function, another alias or a nested function.
  Each nested body receives its own defining-context and live-root
  inputs after the lexical arguments. Escaping values, calls between
  siblings and recursive nested calls remain unsupported.
* [Direct anonymous calls](../../examples/language/anonymous-function-application.t)
  accept one binding or two bindings supplied in a positional pair.
  Each call infers the argument types, emits one private `fastcc`
  function and passes immutable data captures in lexical name order
  after the explicit arguments. Aliases retain the original value.
  Definition checks try uniform Int, String and Boolean inputs. A
  two-leaf pattern can also use the checked inputs of a leading named
  call when validating a forwarding body.
  Other input types can work at a call site, for example when returning
  one parameter unchanged.
  [Product patterns](../../examples/language/anonymous-product-functions.t)
  accept nested pairs of supported scalar leaves in either argument.
  They flatten the parameters in source order while preserving
  [source arity and independent discards](tests/fixtures/product-patterns.t).
  The compiler projects each leaf from one evaluated operand.
  [Repeated scalar names](tests/fixtures/repeated-scalars.t) keep the
  first binding. Each later occurrence requires the same classifier.
  The callee checks exact identity in source order before the body.
  A mismatch writes `E-ANONYMOUS-PATTERN-IDENTITY` to standard error
  and exits 65. A [repeated symbolic Function](../../examples/language/repeated-anonymous-patterns.t)
  applied to an Int pair takes two private identity tags. The first
  symbol determines the operation statically. [Repeated aggregates](../../examples/language/repeated-anonymous-aggregate-patterns.t)
  cover whole pairs of Int and String, Optional Int, List Int and
  terminal calls returning the first of two named Records. The Record
  guard checks canonical fields and preserves the first argument's
  display order. Two [factory results](../../examples/language/repeated-captured-function-patterns.t)
  can compare their source tags and one or two captured values
  before running a body independent of the binder. Repeated
  [nested Functions](../../examples/language/repeated-captured-named-function-patterns.t)
  with one capture guard the declaration and value before calling
  the first target directly. General nested aggregates, collection
  callbacks and escaping closures remain open.
* A [named Function binding](../../examples/language/named-function-values.t)
  keeps the declared overload set across rebinding. A
  [symbolic binding](../../examples/language/callable-values.t) supports
  finite Int arithmetic with `+`, `-`, `*`, comparison and order
  predicates, plus equality and inequality for supported pairs of
  matching operands. Minus also takes a single Int.
  [Retained operators](../../examples/language/expanded-callable-values.t)
  also support the four Int range forms, division, quotient with
  remainder, modulo and exponentiation. Explicit Int operands
  retain nonzero and sign evidence at the application. The explicit
  [Function classifier](../../examples/language/function-classifier.t)
  preserves identity. Calls use the retained declaration or operation
  directly. The display value never selects a call.
  A [nullary function](../../examples/language/anonymous-function-captures.t)
  can return a declared function, a supported operator or a
  noncapturing anonymous function in a single expression. The caller
  receives a private observation tag and knows the returned identity
  at compile time. Uses of a returned anonymous function preserve its
  original static context.
  A [single-input factory](tests/fixtures/captured-results.t) can
  return an anonymous function that captures its immutable input.
  The caller extracts the capture once alongside the observation tag.
  [Immediate calls](../../examples/language/function-result-chains.t)
  and calls after aliasing pass this value directly, including to a
  [nested pattern](../../examples/language/nested-anonymous-patterns.t).
  A [two-input factory](../../examples/language/capturing-function-results.t)
  can capture both named data parameters. It accepts them in declaration
  order and returns them in [lexical name order](tests/fixtures/capture-order.t).
  Either factory can bind the literal locally with an explicit Function
  classifier and return it through one private identity template.
  A declaration with one [Function input](../../examples/language/function-value-boundary.t)
  can apply it to a fixed expression or
  [forward it](../../examples/language/function-results.t) as its
  result. Each call specializes the body for the supplied declaration,
  operator or bound anonymous function. When applying a capturing
  anonymous input, both calls pass the same typed data after the
  explicit operands. Outside the factory form above, a forwarding
  result requires a noncapturing input.
  The private `i32` parameter records identity and never selects an
  operation. A [Function and data parameter](../../examples/language/capturing-function-parameters.t)
  can also travel together through a chain of previously checked
  private calls. Each body either applies the operation to the
  data parameter or forwards both unchanged. The final target may
  be a capturing anonymous function or a non-escaping nested one.
  General higher-order bodies remain unsupported.
* [Input-dependent applications](src/stages/applications.rs)
  compile a selected source graph with a private `solve` entry.
  Application input arrives after compilation. The transform
  entry admits ASCII. For this domain a freestanding Topal fold
  segments at every scalar boundary except between CR and LF.
  The compiler rejects wider text literals in this path.
  Traversal produces immutable Character entries. Index selection
  uses the exact Range bounds and rejoins selected entries for
  String results. A checked List fold carries its seed across
  the empty path. A pair pattern binds both item components.
  Each nested function receives the enclosing operands explicitly.
  Evaluate immutable application data once before calling `solve`.
  A directly collected, bounded integer iteration tests before
  appending to its result and advancing. A unit increment may use
  a strict or inclusive upper bound from immutable outer data.
  The predicate can add an invariant offset or compute the bound
  by a pure call. The step cannot capture outer values.
  Tests compile all 23 original [Advent of Code programs](../../examples/advent-of-code/2025/).
  Both compiler stages run them on the supplied data and on additional
  inputs. The suite compares the successful cases with the source
  inventory to catch missing programs.
  The input directory is never used to discover executable code.
* [Published library functions](src/stages/libraries.rs) use a
  private source request with explicit scope components and the
  original source for each module. Selection checks the version,
  complete path and visibility. Follow transitive calls inside the
  defining module and check the selected graph in isolation before
  compiling the application. This covers the remaining two transfer
  programs and a small String-to-Int entry. No runtime filesystem
  lookup or public dependency manifest is involved. Private application
  calls can select disjoint String and List overloads or distinguish
  Lists of Ranges from Lists of endpoint pairs. Specialize a selected
  helper at the call's actual argument types, including two independent
  scalar variables and nested List or Optional prefixes. Retain the
  definition scope during that check. Reject inconsistent substitutions.
  General overload resolution and full Unicode traversal remain open.
* [Standard library programs](src/stages/standard.rs) also use explicit
  source requests. Check the original Boolean constraint and evaluate
  each initializer before printing the final value. Inline fold parameters
  can shadow a function from the same module. A classifier variable may
  bind a whole product, including a List field. A later operand must fit
  that binding. List nodes for pairs store both fields followed by the
  link. The test checks the scatter/gather constructors and fold in LLVM.
  The queue case also varies the expected head and tail independently,
  changes the predicate and rejects an inaccessible function and
  inconsistent classifiers before emitting any module.
* [Dependency-only programs](src/stages/transfer.rs) can explicitly
  select v0.1 of `std` and `advent-of-code` without resolving a member.
  Checking the two identities and versions adds no runtime operation.
  A private spelling for predicate names ending in `?` must be distinct
  from every source name. Root Boolean constraints support identity and
  equality with true. Failed dynamic projections report an Error on
  standard output and exit with status 1. The transfer test exercises
  this path using only the program's own immutable values.
* [Private source requests](src/stages/units.rs) admit a single
  application selecting one published value of a sibling or nested
  module. The input starts with `topal-files-v1` on its own line,
  followed by `application` and a tagged String containing the complete
  entry source. The third line starts with `module`, the space-separated
  scope components and a tagged String containing that unit's source.
  Use a tag absent from the source's closing delimiters. Each unit
  selects v0.1 independently. The compiler does no filesystem discovery.
  This private framing belongs to the compiler input channel. It
  introduces no source syntax, artifact format or runtime authority.
  Documentation lines are trivia for native execution. Attaching
  documentation to declaration views remains open.
* [Aggregate environments and Record results](src/stages/record_boundaries.rs)
  forward defining and live root Tuples, Records and two-way data Unions.
  Guarded subtraction by one supports direct recursion over one captured
  aggregate. Boolean, Int, Comparison, two-way Enum, Optional Int and
  arithmetic Result decisions can return Records with scalar fields.
  A join carries the selected field order as well as the field values.
* [Exact Function containers](src/stages/function_containers.rs) cover
  Optional, two-way nominal sums, arithmetic Result, finite List, fixed
  Array and String-keyed Map. A known alternative or position supplies
  the call target. A List node holds a tag and a link. An Array shares
  those nodes. A Map resolves collisions before assigning capture paths.
  Result projection supports known success and failure of a division by
  an exact Rational parameter. The runtime keeps the structured Error.
* [Exact Function products](../../examples/language/capturing-function-aggregate-boundaries.t)
  support statically known calls through nested Tuples, labeled Records
  and package fields. The compiler specializes each call and passes each
  immutable capture separately. An escaping function result includes the
  snapshot for that invocation. Repeated patterns check source values
  and corresponding captures before entering the body. The work list
  for this path admits at most seven steps per input token across the
  whole program. An incomplete expansion rejects the unit.
* [Structured package fields](../../examples/language/structured-packaged-function-fields.t)
  accept pairs and flat structural Records. A Record literal or a
  nullary Record producer supplies a single parameter. Labels select
  slots independently of source order. The callee projects fields after
  entry. An omitted closed Record default runs after the supplied values.
* [Native serialization](../../examples/language/native-serialization.t)
  accepts known Unit, Boolean, Int and ASCII String literals and
  their direct Tuple or Record products. A v0.1 serialization
  operation can produce multiple named streams. Deserialization
  checks the length and content of the private copy against the
  protocol 1.0 bytes before returning the retained value. Input
  streams from outside the program remain unsupported.
* The [closed external location](../../examples/language/external-layout-location.t)
  has an unsigned little-endian 32-bit word and a four-byte aligned
  positive offset. The compiler checks all five layout declarations
  and proves the entire word fits before emitting a write and read.
  The range start and offset remain numeric data in a private header.
  Reading returns the immutable stored value. The generated program
  has no device access or mapping.
* A [closed task definition](../../examples/language/task-declaration-order.t)
  has one private Nat, a start handler, addition events and state
  requests. A final no-op terminate declaration is optional. Every
  instance owns a fresh state slot. Each event commits before the
  next delivery. A [stream](../../examples/language/task-message-transactions.t)
  yielding the current state once must be consumed immediately by
  a single inert Unit traversal. The closed program ends with a
  state request. Observable context, concurrent deliveries, arbitrary
  handlers and general task scheduling remain open.
* Closed [Capability expressions](../../examples/language/capability-composition.t)
  at source root support all six atomic promises in v0.1, aliases,
  explicit classification, conjunction and alternatives. The compiler
  erases the static values and can display a final canonical result.
* A [v0.1 function interface](../../examples/language/function-interface.t)
  at the beginning of a unit can precede its direct implementation.
  Compare the set of unique operation names and signatures before
  lowering the ordinary functions. The interface itself has no
  runtime descriptor. Multiple interfaces and library metadata are open.
* At source root, [qualified calls](../../examples/language/root-namespace.t)
  use the ordinary direct call machinery. [Aliases](../../examples/language/namespace-alias-chain.t),
  including bindings with [Scope](../../examples/language/scope-classifier.t)
  and [use](../../examples/language/use-namespace.t), retain the earlier
  declaration snapshot. They can select [published data](../../examples/language/published-root-member.t)
  and [overloads](../../examples/language/namespace-overloads.t).
  An alias cannot yet select an overload set split across its binding.
* An ordinary unary [Scope parameter](../../examples/language/namespace-function-parameter.t)
  can select a represented root value, make a qualified call with
  a closed operand or [forward the same snapshot](tests/fixtures/scope-parameters.t).
  Direct calls pass a private tag and initialized data in declaration
  order. General Scope bodies, packages, nested namespaces, library
  interfaces and Scope debug information remain open.
* [Root data](../../examples/language/function-root-data.t) selections
  pass already initialized values to ordinary root functions in
  declaration order. The compiler checks the root bindings before
  emitting the functions, then checks availability again at each call.
  Intermediate functions [forward the required values](../../examples/language/function-root-data-forwarding.t)
  even when a parameter shadows the root name. This analysis covers
  distinct ordinary declarations with direct, acyclic calls. Overloads,
  static declarations and general namespace selection in those units
  are outside this implementation.
* A [defining-context selection](../../examples/language/constructed-context.t)
  such as `@ offset` requires a root binding visible when the selecting
  function was declared. Direct calls [forward the capture](../../examples/language/defining-context-forwarding.t)
  through intervening functions. Separate hidden arguments carry live
  root selections even when both refer to the same entry value.
  [Packaged and Record calls](tests/fixtures/aggregate-captures.t)
  append these arguments after the explicit operands. A scalar result
  bound at the root can supply a later capture. Static callers and
  mixed overload sets with these input forms remain unsupported.
* For `List Int`, [containment](../../examples/language/list-containment.t)
  distinguishes a matching entry, a consecutive sequence and an ordered
  subsequence with gaps. An empty pattern always matches.
  [Removal](../../examples/language/list-removal.t) can skip just the
  first matching entry or every match. Each operation evaluates the
  List before the search operand. The compiler builds the search and
  removal functions from private Topal source, separately from arithmetic.
* [Ordered List operations](../../examples/language/list-sequence-operations.t)
  use the extent of a closed literal List to check insertion, split,
  take, drop and removal. The segment builder copies the required prefix
  and shares the untouched suffix. Predicate removal and `foreach`
  evaluate the checked action inside the traversal. Zipping stops at
  the shorter List, pads the missing entries or returns a located
  `out-of-range` error, depending on the policy. Tests also cover
  `unzip`, indexed entries, identity collection and joining a List
  of Strings. General dependent count proofs and debugger views remain
  open.
* [Payload-free enums](../../examples/language/enum-values.t) have
  nominal identity in signatures, overloads, products and equality.
  The compiler accepts capitalized ASCII names and distinct labels in
  the declaration scope. A [decision](../../examples/language/enum-decisions.t)
  covers each alternative once or ends with a fallback. The built-in
  `Comparison` follows the same rules. On two finite Int operands
  `<=>` selects `Less`, `Equal` or `Greater` from their exact difference.
  The private arithmetic functions return the same 32-bit identity
  used in decision tests and [Comparison Lists](../../examples/language/list-comparison-values.t).
  [Lists of nominal Enums](../../examples/language/list-enum-values.t)
  also store 32-bit tags in declaration order. The compiler checks
  the exact Enum before comparing those tags or passing a List
  through Tuple, Record, labeled or anonymous operands. Scalar and
  List display share a renderer for each Enum. The tag numbers are
  private to the compiler. Debugger support remains open.
* The seven [fundamental Type objects](../../examples/language/type-values.t)
  retain their canonical identities as private 32-bit tags through
  equality, products, [Lists](../../examples/language/list-type-values.t) and
  [ordinary calls](../../examples/language/type-function-boundary.t).
  The [layout policies](../../spec/compiler.md#topal-compiler-layout-policy-001--closed-external-layout-policy-values)
  use distinct nominal families. These values alone grant no access
  to storage and construct no layout.
* [Arithmetic codes](../../examples/language/arithmetic-error-codes.t)
  use four private 32-bit tags through scalar `ErrorCode` calls
  and [List entries](../../examples/language/list-error-code-values.t).
  All three List classifiers support construction, decisions, equality,
  count, emptiness and display. Their identities remain disjoint.
  Other List transforms for these classifiers remain unsupported.
  The [generator code](../../examples/language/generator-error-codes.t)
  has its own identity and can occur in an immutable binding or product.
  Qualify each code with its namespace.
* [Named constraints](../../examples/language/constraint-classifier.t)
  support an Int base, closed Boolean predicate and separately
  named Constraint observation. A return inside a named Int
  constraint or modular constructor or reduction requires an
  already checked declaration. These [exit tests](src/stages/exits.rs)
  do not qualify execution of the abandoned operation.
  The compiler also checks [Int evidence](../../examples/language/constraints-and-derived-capabilities.t)
  and [the other scalar bases](../../examples/language/constraint-fundamental-bases.t).
  It recognizes closed Boolean identity, nonempty String and
  literal numeric comparisons, with a zero bound for fractions.
  A direct parameter at a checked application site runs the typed
  predicate once. Success carries the original value and failure
  records the domain and operand position. General proof evaluation,
  computed arguments and debug metadata remain open.
* [Traversal control](../../examples/language/traversal-control.t)
  supports Continue and Finish with an Int payload in a List Int
  fold. Finish returns from the current action without invoking the
  action on a later entry.
* [Finite ranges](../../examples/language/finite-range-observation.t)
  retain both endpoint values and inclusivity flags across observation,
  membership, intersection, display and ordinary unary calls. Mixed
  [Rational endpoints](../../examples/language/rational-ranges.t)
  use an exact denominator of one for an Int. A closed inclusive Int
  range can also cross one [suspension](../../examples/language/custom-generator-range-values.t).
  [Range selection](../../examples/language/range-selection.t) supports
  List Int values and indexes. String index selection requires a
  closed root ASCII literal and a literal finite Int range.
* [Custom generators](src/stages/generators.rs) support a closed
  declaration with a single input, Unit resumption and one direct
  consuming root `foreach`. The compiler expands the checked sequence
  into typed local bindings. The initial argument is evaluated once.
  Each action runs before its resumption and [later locals](../../examples/language/custom-generator-suspension.t).
  Early returns still require a valid action. The supported directions
  include single-scalar Character literals, String, Unit, Boolean,
  exact finite numbers, Comparison, Enum, Optional Int, positional
  products, [Optional pairs](../../examples/language/custom-generator-nested-optional-values.t)
  and [successful Result pairs](../../examples/language/custom-generator-nested-result-values.t).
  In the [recursive nominal example](../../examples/language/custom-generator-recursive-nominal-values.t),
  the initial value, comparison operand and result each hold two
  boxed Choice tags. The action checks both wrappers before loading
  either payload. Only the closed successful path specified for
  this generator is supported.
  A promoted Rational can resume into a [fallible division](../../examples/language/custom-generator-result-values.t).
  A successful Unit resumption can introduce its own local. A final
  Boolean decision can select a String. The generator can be called
  through the live root or a later [root alias](../../examples/language/namespace-generator.t).
  A [factory](../../examples/language/custom-generator-function-result.t)
  can return a single suspension. A
  [consumer](../../examples/language/custom-generator-generic-function-boundaries.t)
  can receive it and bind its final result. The private calls use
  an ownership token and pass the retained input as a hidden operand.
  An abandoned Character suspension can close locally or at a
  parameter boundary. A [local handler](../../examples/language/custom-generator-close-code-pattern.t)
  receives the structured close error at the original yield site.
  A local two-label Enum can supply an argument to a local
  [decision](../../examples/language/custom-generator-local-function.t)
  after resumption or a [Unit cleanup](../../examples/language/custom-generator-local-close-handler.t)
  on the close edge.
  The [ordered overload case](../../examples/language/custom-generator-overloads.t)
  specializes an Int input and a positional Int and String input
  with their respective actions and String result bindings.
  General grapheme segmentation, captures, further function shapes
  and debugger inspection remain open.
* [Lazy Int generators](../../examples/language/iterate-generator.t)
  check the next operation and optional `take-while` predicate
  without executing them during construction. Direct bounded
  [collection](../../examples/language/generated-collect.t) and
  [traversal](../../examples/language/generated-foreach.t) use a
  candidate loop. The rejected candidate reaches neither the body
  nor the next operation. [Unfold](../../examples/language/unfold-collect.t)
  with an exact `uncons` step reads each seed node once and appends
  to a fresh List. These paths currently require a closed root
  composition and capture-free operations.
* [Arithmetic Results](src/stages/results.rs) support explicit Int,
  Nat, Rational and `(Int, Int)` success types with `lang arithmetic ArithmeticErrorCode`.
  A [successful value](../../examples/language/result-success.t) enters
  the contract once. Passing or returning an existing Result preserves
  its tag and payload. Dividing a Rational by a Rational parameter in
  a function returning that Result can produce a structured Error with
  the reporting domain, code and one-based divisor position in `<stdin>`.
  A [classified binding](../../examples/language/result-success-projection.t)
  returns the original failure from a compatible enclosing function.
  A [decision](../../examples/language/result-decisions.t) checks one
  `Ok` and either a whole Error fallback or [all four codes](../../examples/language/exhaustive-error-code-decisions.t).
  A [failed Result](../../examples/language/error-field-selection.t)
  or selected whole Error exposes its stored `code` and `domain`.
  Reading an Error field directly from a success stops with status 70.
  [Optional fields](../../examples/language/optional-result-composition.t)
  retain their distinct classifiers through calls and decisions.
  Intrinsic arithmetic failures have absent `detail` and `cause`.
  A present `source` exposes the original `line` and `column` as
  canonical Int values. Nested decisions and debug views remain open.
  [Dynamic Rational construction](../../examples/language/dynamic-rational-construction.t)
  from two Int parameters distinguishes `indeterminate` for zero
  over zero from `division-by-zero` for other numerators over zero.
  [Returning actions](../../examples/language/function-return-error-code-decision-actions.t)
  can handle these cases separately.
* In v0.1 the [static queries](../../examples/language/static-introspection.t)
  cover the context, directly named fundamental types and comparisons
  of their identities. The numeric Version has four components.
  An ordinary pure function can declare an [empty effect bound](../../examples/language/function-effect-bound.t).
  Its view is available for a single visible declaration. Views and
  identities are checked at root and erased before execution.
* [Nominal Unions](../../examples/language/comment-layout.t) have
  payload-free alternatives or one Int, String, Boolean, Unit or
  [nested pair](../../examples/language/unions-and-recursive-products.t) payload.
  Tags follow declaration order. Only payload-bearing labels consume
  slots in private LLVM structs. [Decisions](../../examples/language/design-pattern-typestate-protocol.t)
  cover every label once and bind only the selected payload. The
  [state example](../../examples/language/design-pattern-algebraic-state.t)
  passes and returns Unions and displays a product of them. A
  [return](../../examples/language/function-return-unary-constructor.t)
  may precede construction. An invalid runtime tag in a decision or
  display exits with status 70. An earlier Union or Variant can be
  the payload of another alternative. [Repeated sum patterns](../../examples/language/repeated-sum-patterns.t)
  compare the active tag before inspecting the payload. A Union
  alternative can also declare a Record of Int, String and Boolean
  fields. [Equality](../../examples/language/sum-equality.t) aligns
  the labels and display retains the order of construction.
  Binding a Record payload in a decision, recursive declarations
  and debug metadata remain open.
* [Positional Variants](tests/fixtures/nominal-sums.t) use the same
  scalar, pair and nominal payload classifiers. Positions are
  zero-based decimal selectors.
  Construction, matching and [early returns](../../examples/language/function-return-variant-constructor.t)
  require a declared position. Union and Variant equality checks
  nominal identity, compares tags, then compares only the active
  payload for equal valid tags. Invalid tags compare unequal.
* [Exact arithmetic](tests/fixtures/arithmetic.t) supports addition,
  subtraction, multiplication, unary minus, `negate`, `absolute` and
  the four ordering predicates on finite Int values. The compiler
  carries the arithmetic library as a tagged Topal source literal.
  When needed it compiles those functions through the same frontend
  in an isolated scope. The library uses decimal digits and immutable
  folds. Arena exhaustion fails the run without rounding or wrapping.
  [Comparison decisions](../../examples/language/comparison-decisions.t)
  evaluate an Int subject once and evaluate each matcher operand only
  when the program reaches its rule.
* The reader combines adjacent String literals after resolving layout.
  `empty String` constructs an empty value. Both `empty?` and
  [`byte-count Utf8`](../../spec/strings.md#topal-string-utf8-byte-count-001--prospective-utf-8-byte-count)
  observe the stored length, including for a concatenation. The private Topal display
  library chooses [noncolliding delimiters](../../examples/language/string-display-delimiters.t)
  from the actual returned contents.
* An ordinary function with one [packaged operand](../../examples/language/packaged-function-operand.t)
  can accept [labeled arguments in any order](../../examples/language/packaged-function-association-order.t).
  For declarations with defaults or labeled calls, the compiler
  passes scalar, List, simple Optional, arithmetic Result, finite
  Range and [named sum](../../examples/language/sum-packaged-function-fields.t)
  fields as separate private parameters. The
  [container example](../../examples/language/container-packaged-fields.t)
  also displays two calls returning four fields each in a final Tuple.
  It evaluates supplied expressions in source order,
  then calls the omitted closed defaults in declaration order.
  Positional calls to these declarations must supply every field.
  Positional-only declarations without defaults still use the
  product path. The [compound example](../../examples/language/compound-packaged-function-operands.t)
  combines two packaged operands or a standalone operand and a
  package. Each side must supply its own fields. Overloaded labeled
  calls remain open.
  At an entry call, a [Scope field](../../examples/language/scope-packaged-fields.t)
  accepts the root, a retained root alias or the closed default
  `root`. The specialized body receives the data visible in that
  namespace. Function selection uses the same visibility boundary.
  A [direct Function field](../../examples/language/function-packaged-fields.t)
  can carry a symbolic operation, a symbolic factory result or an
  anonymous function with an immutable capture. One such specialized
  field can appear alongside ordinary fields in an entry call.
* Ordinary functions support empty argument lists and acyclic
  [calls to later declarations](../../examples/language/forward-function-declarations.t).
  The compiler first checks declarations in order. When that fails,
  it can order functions by their dependencies and recheck them.
  Bindings may precede or separate functions. Their initializers keep
  their original order. Functions cannot capture these bindings yet.
  Unresolved cycles fail.
  A unary Int function may also call itself in a two-arm decision over
  its parameter. The first arm must use an inclusive literal bound.
  In the fallback, [every call](../../examples/language/multiple-recursive-calls.t)
  must add or subtract a [positive literal](../../examples/language/positive-recursion-steps.t)
  toward that bound. The compiler checks all edges before exposing the
  recursive binding. For [mutual recursion](../../examples/language/mutual-int-recursion.t)
  the compiler follows the next function from each candidate until it
  returns to that declaration. All members must agree on direction.
  Each fallback can call its successor [more than once](../../examples/language/mutual-multiple-recursive-calls.t).
  The current cycle check requires distinct names, no other function
  dependencies in the group and no root captures. General measures
  remain open. Termination does not guarantee enough stack or arena space.
* [Finite Nat](../../examples/language/nat-functions.t) parameters
  and results preserve the exact Int digits. Nonnegative literals can
  initialize a Nat or supply a unary or binary argument. Addition and multiplication
  of two Nat values preserve Nat. Mixed arithmetic and subtraction
  produce Int. Comparisons reuse the same digits. For a [decreasing
  call](../../examples/language/nat-recursion.t) the compiler checks
  every step against the nonnegative bound plus one. Only the proven
  argument to the recursive function can recover Nat after subtraction.
  The same restriction applies to [mutual recursion](../../examples/language/nat-mutual-recursion.t).
  [Nat construction](../../examples/language/nat-checked-construction.t)
  checks the sign of a dynamic Int parameter before retaining its digits.
  General range proofs and full numeric conversions remain open.
* [Exact infinities](../../examples/language/infinity-arithmetic.t)
  use the expected Int, Nat or Rational domain. Nat excludes negative
  infinity. The two reserved spellings are distinct from every finite
  integer. Rational infinities pair them with denominator one. The
  [numeric tests](src/stages/rational.rs) check ranges, structural
  equality, Lists, private parameters, aggregate returns and root
  data. Multiplication by a factor of unknown sign and magnitude can
  produce a located indeterminate Error for zero. Direct bindings and
  aliases supply direction evidence. More complex expressions and
  private calls may lose this evidence. A runtime guard stops an invalid
  total operation with status 70. This leaves compile-time rejection,
  dynamic Result selection and debugger coverage incomplete.
* An [explicit measure](../../examples/language/explicit-multi-parameter-decreases.t)
  can name an Int or Nat parameter in a unary or binary declaration.
  The compiler checks the corresponding argument of every recursive
  call. A flat expression can update the other argument independently.
  Nested calls in that field and lexicographic measures remain open.
* [Euclidean descent](../../examples/language/euclidean-gcd.t) uses
  the absolute value of the second Int input. The zero branch returns
  the absolute first input. In the other branch only the checked
  `(right, left % right)` call can rely on the nonzero divisor.
  The compiler also accepts `%` and `/%` with finite nonzero integer
  literals as divisors. Decimal long division returns a nonnegative
  remainder for either divisor sign. With an Int divisor parameter,
  the two [dynamic operations](../../examples/language/int-euclidean-modulo.t)
  report their own domains for zero, and preserve a scalar or
  a pair of integers on success.
* [Modular numbers](../../examples/language/modular-numbers.t) have
  inclusive bounds containing zero. Literal construction checks the
  bounds. Explicit reduction, negation, addition, subtraction and
  multiplication use exact decimal intermediates. Declarations with
  identical ranges still have distinct types, including inside
  [Lists](../../examples/language/list-modular-values.t).
  A [checked constructor](../../examples/language/modular-checked-construction.t)
  can also use an earlier named inclusive range. An Int parameter
  gives a Result with either the original representative or a located
  Error. Test both outcomes and reject unavailable ranges.
* [Finite Rational values](src/stages/rational.rs) use a pair of
  immutable integer strings. The compiler constructs the pair at
  runtime from exact decimal fractions, single integer literals and
  closed literal pairs with nonzero denominators. Topal functions
  reduce both magnitudes by their GCD and normalize the sign.
  Arithmetic includes `+`, `-`, `*`, division by nonzero literals,
  `absolute`, `negate` and the numeric identities `zero` and `one`.
  Mixed comparisons use denominator one for Int and Nat, then compare
  exact cross-products. A type query alone needs no arithmetic code.
  A decimal `e` or `E` exponent shifts the numerator or denominator
  by an exact power of ten. A zero significand needs no expansion.
  The existing arena limits apply to materialized digit strings.
  [Exact narrowing](../../examples/language/exact-rational-int-narrowing.t)
  into a binding classified as Int requires a compile-time proof of
  divisibility. The current proof accepts decimal literals, literal
  Rational constructors and divisions of two integer literals.
  Unclassified division still produces a Rational. An Int value can
  also enter a Rational binding or function result with denominator one.
  [Int construction](../../examples/language/int-checked-construction.t)
  from a Rational parameter and a [classified initializer](../../examples/language/dynamic-rational-int-validation.t)
  such as an Int parameter divided by a nonzero literal check that
  the reduced denominator is one. A fractional value produces
  `not-representable` through the arithmetic Result.
* [Exact powers](../../examples/language/exact-arithmetic.t) take a
  Nat or a nonnegative literal exponent. Repeated squaring consumes
  one binary digit of the decimal exponent magnitude at a time.
  A [negative literal exponent](../../examples/language/rational-negative-exponent.t)
  takes the reciprocal when the Rational base is provably nonzero.
  A [Rational base parameter](../../examples/language/result-negative-power-error.t)
  with an Int exponent can instead report `division-by-zero`
  at the base occurrence through an arithmetic Result.
  Binary functions can use nonnegative Int literals in Nat positions
  in both infix and packaged calls. Overlapping Int and Nat signatures
  retain declaration order.
* Function selection follows the checked input types.
  [Overloads](../../examples/language/function-overloads.t) differ by
  their complete input types or staticness. Changing only a parameter
  name or result type cannot introduce a new overload. A runtime call
  selects the first applicable declaration in source order. Inside a
  static function only static candidates are eligible. See the
  [nullary and unary](../../examples/language/static-nullary-functions.t)
  and [binary](../../examples/language/static-product-functions.t) examples.
  Nullary and non-nullary overloads cannot yet share one name.
  A two-field positional argument can supply a binary function. The
  compiler evaluates the argument once and checks both fields, including
  [discarded parameters](../../examples/language/discard-function-pattern.t).
  An [explicit return](../../examples/language/function-return.t) may
  appear directly or in a single-statement block. If every
  [decision action](../../examples/language/function-return-ordered-comparison-decision-actions.t)
  returns, the compiler checks a trailing result without emitting it.
  When a [decision subject](../../examples/language/function-return-decision-subject.t)
  is a block that returns from the function, the compiler checks the
  table shape without emitting matcher or action instructions. It
  recognizes complementary Boolean, Optional, Result and List patterns
  and tables with a final fallback.
  A returning block can also be a direct
  [operator operand](../../examples/language/function-return-operator-operand.t),
  [argument of a single flat function](../../examples/language/function-return-call-argument.t)
  or [product field](../../examples/language/function-return-product-field.t).
  Earlier operands run once in order. The compiler omits the abandoned
  operation, later operands and binding. For direct `Some`, `Character`,
  `String`, `Int`, `Nat` and `Rational` constructors and built-in collection
  sources, a return can similarly precede construction. This checks the
  collection target or Map collision policy before entering the block.
  These paths only handle early exits. General collection values,
  nested argument exits and overloaded call exits remain unsupported.
  A [lexical block](../../examples/language/empty-block.t) used as a
  result or initializer produces Unit when empty. Otherwise it returns
  its final expression. Bindings can shadow outer names after their
  initializer finishes and remain local to the block. Earlier expressions
  must bind a value, explicitly discard it or produce Unit. Nested
  declarations and cleanup-bearing blocks remain unsupported.
  Functions can bind locals,
  construct and unpack flat positional products, concatenate Strings,
  compare against literals and bound Strings, decompose lists
  and fold over a named list or the scalar characters of a named String.
  The seed and body are expressions. Both must have the same type.
  The [capture fixture](tests/fixtures/captures.t) reads an enclosing
  binding and uses the same parameter names in two separate folds.
  The [lookup fixture](tests/fixtures/names.t) compares a list element
  against a captured String. A source containing only function declarations
  requires a unary String-to-String `solve` function. The
  [String fixture](tests/fixtures/transform.t) uses one input twice.
  The bootstrap test adapter observes the returned bytes directly,
  including an empty result. It checks the full 1 MiB output capacity
  and failure without partial output when the result exceeds it.

The fixed point covers this compiler source. Full language conformance
and tool migration are [separate milestones](../../se/compiler-bootstrap.md).

Revisions 1 through 5 check ASCII literal contents. Revision 6
preserves UTF-8 literal contents in the compiler's Unicode data
and decisions. The builder accepts a compiler file
up to 2 MiB in revision 8 and 1 MiB in earlier revisions. It allows
at most 64 nested delimiter pairs, 128 local or unpacked
bindings per function and 257 items per application. Names begin with
a lowercase ASCII letter and contain lowercase letters, digits and
hyphens. Revision 1 supports flat products of Strings. Revision 2 adds
String lists for tokens and scope entries, and comparison against bound
String values. Revision 3 adds a [byte width decision](tests/fixtures/scalar-width.t).
Scalar folds consume a complete Unicode scalar per iteration. The
[Linux adapter](platform/linux-x86_64.s) handles short reads and writes,
interrupted calls and I/O failure (status 74). It enforces the same
source byte bound before calling the typed Topal `solve` function.
Revisions 1 and 2 require ASCII input with LF line endings. Revisions 3 through 8 validate
UTF-8, remove one initial byte order mark and normalize CRLF to LF.
It rejects bare CR, NUL, invalid encodings and Unicode noncharacters.
Status 65 means invalid input or an empty compiler module.
Revisions 7 and 8 permit up to 4 MiB of emitted LLVM. Revisions 4 through 6
permit 2 MiB. Diagnostics still have a 2 MiB limit. Older compiler
entries and text transforms use 1 MiB. Both emitters check the byte limit before
flattening the result. A larger result exits with status 71 and no
output. Temporary immutable values occupy a bounded arena for the life
of one process. Revision 8 reserves 256 MiB for a compiler. Earlier
revisions and ordinary programs retain 128 MiB. The linker selects
the storage and allocator bound together. The [retained tails
test](tests/fixtures/retained-tails.t) checks exhaustion and flattening
above 128 MiB in both emitters. The [linked String test](tests/fixtures/join-bound.t)
checks that the logical length leaves room for its header within the
same bound. A String join copies up to 16 bytes.
Both builders share immutable String literals and reserve 256 KiB
inside the arena for 32,768 short String slots. A candidate must match every
byte. Replacing the pointer leaves earlier bindings valid. The
[short join test](tests/fixtures/short-joins.t) covers two different
Strings sharing a slot and six traversals of a full input.
The self-hosted builder reserves 64 KiB for 8,192 pointers
to immutable products. It mixes the offsets of both fields within
their pages. A hit requires both full field pointers to match.
The Rust bootstrap builder instead reserves one result array per
direct product-valued fold step before its loop. It evaluates all
new fields before storing any of them. A caller's original product
is never used as this destination.
For functions returning a String or List String, the bootstrap can
keep up to 32 pointer slots for temporary products in the call frame.
Neither result can retain a product. Each slot belongs to a distinct
site outside a repeated fold step. The arena holds larger sets of
temporaries, product results that might escape and nested fold storage.
Above 16 bytes both runtimes link the immutable operands in a
24-byte node. Each reserves a further 128 KiB within the arena
for 16,384 pointers to these nodes. Only identical left and right
operand pointers can reuse a node. The
[label test](tests/fixtures/join-space.t) builds a long label
per input scalar across six complete traversals.
Both builders use another 64 KiB for 8,192 pointers to immutable
List cells, with the same exact pointer checks as for products.
The [entry test](tests/fixtures/entry-space.t) traverses a full
input nine times. Headers and tag slots that need a subsequent
store always receive fresh storage.
Scalar traversal shares one immutable
value per ASCII byte in the single-threaded runtime. A
[repeated traversal](tests/fixtures/scalar-space.t) checks nine passes
over an entire 1 MiB input in both generated runtimes.
The lexer keeps pending text and its control stack in a pair. The
stack holds the current mode, any opening and closing tag state, then
the tokens already read. Ordinary word and literal characters leave
the stack unchanged. Diagnostics use the same transitions while
tracking the positions of newly emitted tokens.
The Rust bootstrap emitter passes the immediate fields of destructured
parameters directly. Literal fields evaluate in order without a temporary
argument array. A computed product is evaluated once before projection.
Whole products and List nodes keep their original representation. The
[operand test](src/stages.rs) exercises two nine-field calls per byte
across the entire input limit.
String comparisons release their private flattened copies as soon as
the result is known. The [space test](tests/fixtures/comparison-space.t)
exercises both equal and unequal concatenations in both code generators.
A large input can exhaust the arena (status 71) before reaching the
input limit. Long concatenations share immutable subtrees. Byte traversal
and output flatten the tree with an explicit stack inside the same arena.

Revisions 5 and 6 call the optional pure `compiler-diagnostic` function only
after `solve` returns the empty String. The compiler entry writes its
nonempty result to standard error under the same byte limit. The
[entry tests](src/stages.rs) check that earlier revisions and ordinary
text transforms stay silent. The current compiler reports
`E-UNTERMINATED-STRING` at the opening delimiter, including any tag.
The [lexer comparison](src/stages/reader.rs) checks one-based line and
scalar column after normalization. The compiler also reports
`E-LINT-VARIANT` for an unselected `lang lint` and
`E-COMPILER-UNSUPPORTED` for unsupported optional feature names in
the checked header. It checks the rejected tokens again to determine
the diagnostic and locates the relevant word or delimiter in the
normalized source. This work shares the compiler's arena. Large
rejected inputs may exhaust it. Other rejections can still exit 65
without a message. The compiler still needs general source spans,
diagnostics, optimized output, DWARF and production artifact metadata.

# Topal kernel-readiness gap analysis

## Conclusion

Linux-compatible kernel implementation in Topal is feasible as a language and
toolchain project, but not with the currently qualified compiler/profile.
Topal's existing design supplies useful foundations; the missing pieces are
concentrated at privileged entry, shared kernel synchronization, address-space
control, fault recovery, context transfer, and kernel artifact publication.

This inventory records the initial readiness assessment. Step 4 has since
qualified selected systems elements, bootable compiler artifacts and bounded
static userspace execution. The [current implementation status](../step-4-status.md)
separates those executed profiles from their remaining generalization and full
Linux, distribution, container and virtualization obligations. An initial gap
listed here is not evidence that every part of that facility is still missing;
equally, a qualified bounded profile does not close its full kernel requirement.

The gaps are not solved by writing ordinary library code because current
source cannot create the required authority or express the required machine
transition. They also do not justify a general assembly or unsafe-pointer
escape hatch. The proposed systems profile supplies narrow elements, after
which most of the kernel remains ordinary typed Topal modules.

## Reusable without changing meaning

| Existing Topal design | Kernel use | Constraint retained |
| --- | --- | --- |
| semantic values separated from layouts | UAPI, ELF, firmware, packet, descriptor, and register encoding | external bytes never become values without validation |
| addressed storage and resource identity | kernel memory and MMIO locations | numeric equality does not imply identity or authority |
| effects parameterized by resources | VFS, device, clock, security, and observation ordering | effects expose dependency, not ambient permission |
| capabilities and constructed contexts | subsystem authority and boot composition | architecture facts cannot mint runtime authority |
| resource ownership and regions | allocations, device sessions, mappings, queues | cleanup and non-escape remain explicit |
| task protocols and typed messages | selected services, work queues, control planes | ordinary task semantics are not stretched into hardware entry |
| architecture models and evidence seam | legality of target lowering and board facts | models stay declarative and authority-free |
| contracts, information flow, and trace identity | invariants, credential/policy flow, differential evidence | unverified claims cannot discharge protected obligations |

These foundations are design-level. Some remain planned in the compiler
coverage ledger and therefore also require implementation before kernel use.

## Mandatory semantic additions

| Gap | Why a library alone is insufficient | Proposed element |
| --- | --- | --- |
| boot/trap/interrupt/syscall entry | physical entry violates ordinary call ABI and creates privileged authority | `TK-ELEMENT-ENTRY-001` |
| external event and concurrent choice | current schedule equivalence cannot expose interrupt/coherence/scheduler winner selection | `TK-ELEMENT-OBSERVATION-001` |
| privileged state transitions | ordinary source cannot authorize or lower control/MMU/interrupt operations | `TK-ELEMENT-MACHINE-001` |
| distinct address spaces and page mappings | current provisional locations do not construct/activate translation state | `TK-ELEMENT-ADDRESS-001` |
| recoverable user-memory faults | failure arises at a generated machine access and recovery target | `TK-ELEMENT-USER-ACCESS-001`, `TK-ELEMENT-FAULT-001` |
| shared atomic kernel state | current design intentionally exposes no source atomics/locks | `TK-ELEMENT-ATOMIC-001` |
| interrupt/preemption scopes | state is CPU-local, nested, affine, and not an ordinary mutable Boolean | `TK-ELEMENT-CRITICAL-001` |
| CPU/device/DMA ordering | portable task order alone cannot establish hardware visibility | `TK-ELEMENT-FENCE-001` |
| scheduler context switching | control resumes a suspended stack rather than returning from a normal call | `TK-ELEMENT-CONTEXT-001` |
| device/DMA ownership transitions | asynchronous agents and IOMMU/cache state outlive ordinary evaluation | `TK-ELEMENT-DEVICE-001` |
| kernel allocation/static placement | current runtime/artifact assumes a Linux process and publisher | `TK-ELEMENT-STORAGE-001` |
| bootable kernel output and fatal path | current compiler emits a Linux static PIE using syscalls | `TK-ELEMENT-ARTIFACT-001`, fatal disposition |

## Required compiler and toolchain work

Even after semantics are approved, the current compiler must gain:

1. a distinct x86-64 kernel target/profile and architecture-provider
   qualification;
2. systems-feature parsing and semantic checks, including context and affine
   capability restrictions;
3. checked lowering for entry, privileged, atomic, address, fault, transfer,
   MMIO/DMA, and context operations;
4. a freestanding runtime with no Linux syscall or host allocation dependency;
5. kernel code/data/per-CPU/static placement and qualified relocation model;
6. backend-generated x86-64 entry/return/context stubs with unwind/debug data;
7. atomic link plus image packaging for the Step 3 boot path;
8. artifact inspection for sections, relocations, symbols, instructions,
   undefined dependencies, stack/entry rules, and provenance; and
9. interpreter/model transitions or explicit model-only diagnostics for every
   new element.

The existing Linux application target remains separate. Kernel work must not
quietly modify `x86_64-unknown-linux-gnu` into a target with two incompatible
entry/runtime meanings.

## Work that remains libraries and kernel modules

Once the mandatory elements exist, allocators, schedulers, synchronization
algorithms, VFS, filesystems, network protocols, driver frameworks, firmware
parsers, PCI/virtio drivers, namespaces, containers, syscall/UAPI adapters, and
KVM are implementable as Topal libraries/modules. Their size and difficulty
are substantial, but they do not require a new language construct merely
because Linux implements them with C-specific techniques.

Some algorithms may reveal a missing proof or progress facility during
formalization. Such a discovery returns to the protected design process; it is
not permission to introduce an unchecked intrinsic locally.

### Hosted firmware evidence

The [fixed clock decoder](../step-4-device-tree.md#fixed-clock-descriptions)
shows that ordinary integers, lists and a nominal union can express the
binding. Two interpreter limits affected its organization. The first
has since changed for ordinary source files.

1. Before `29d56bea5a46`, the interpreter's file loader selected
   dependencies for two built-in library names. A declared `firmware`
   library returned `E-UNSUPPORTED-LIBRARY` even with a configured root.
   The [interpreter](../../src/topal-interpreter/src/lib.rs) now calls
   `resolve_source_file` for [declared dependencies](../../spec/syntax.md#topal-syn-library-001--explicit-library-dependency).
   The [procfs comparisons](../step-4-device-tree.md#following-the-procfs-directory-link)
   evaluate a file with explicit `firmware`, `linux` and `vfs` libraries
   and a directory application with the same reviewed modules. This
   leaves the [freestanding path](freestanding-source-modules.md) and
   the compiler's [indirect dependency selection](../step-4-device-tree.md#reading-the-raw-boot-file)
   separate.
2. The evaluator accepts a declared union as a direct function result.
   The [recursive classifier check](../../src/topal-language/src/source/supported_generator_value_classifier.rs)
   does not receive the union table when descending into a list of pairs.
   The following minimal application returned
   `E-UNSUPPORTED-RESULT-CLASSIFIER` at `List (Int, Reading)`.

```topal
use language (version is v0.1)
Reading is Union
  NoRate
  Rate : Int

collect-rate is fn (n : Int) -> List (Int, Reading)
  empty : List (Int, Reading) is Empty
  empty append (0, Rate n)

collect-rate 24000000
```

Run the example with the [hosted interpreter](../step-4-device-tree.md#hosted-verification)
on standard input. Two controls isolate the second result. Returning
`Reading` directly with the body `Rate n` produced `Rate 24000000`.
Changing both list types to `List (Int, Int)` and appending `(0, n)`
produced the expected singleton list. These observations describe the
interpreter subset at this stage. They do not establish a conflict in
the [union design](../../spec/type-system.md#topal-type-union-001--nominal-labeled-sums-with-payloads).
Recheck both controls, nested nominal identity and the hosted reader
before changing the transport representation.

The [link walker](../kernel/vfs/namespace.t) encountered the same
result check with `(NameResult, Int)`. The [evaluator](../../src/topal-language/src/source/execution.rs)
checks for a named union at the outermost result. Returning the named
`LinkResolution` with a `ResolvedName` alternative preserved both the
lookup outcome and remaining allowance. Both hosted compiler profiles
and both interpreter modes accepted this representation. These results
demonstrate a tool limitation for the direct tuple spelling. They give
no reason to add special pathname syntax to the core language.

### Hosted compiler results

The [hosted checks](../tools/device-tree/README.md#compare-the-hosted-compiler-and-interpreter)
exercise the dependency policy, graph and [acquisition ledger](../kernel/drivers/acquisitions.t)
as x86-64 Linux applications. The [clock comparison](../tools/drivers/README.md#compare-fixed-clock-implementations)
uses the same hosted target. The [Device Tree reader](../kernel/firmware/device-tree.t)
now compiles through `decode`. Both hosted profiles match the interpreter on
20 header inputs, eight reservation tables and the [structural cases](../step-4-device-tree.md#compiled-structural-decoding).

The [function result check](../../src/topal-language/src/compiler_model/external_record_fields.rs)
delegates `Optional` to the [private representation check](../../src/topal-language/src/compiler_model/function_body_context_member_span.rs).
The [optional result](../../spec/type-system.md#topal-type-optional-boundary-001--optional-function-boundaries)
of `decode` holds a CPU number and three immutable tables. Boxing the
product preserves the table pointers and their distinct entry types. The
[shared example](../../examples/language/optional-tables.t) checks absent,
empty and populated reports through return, pattern matching and display.
The result type alone grants no additional list operations.

The call to `blocks` combines a byte list with a computed reservation result.
The [call checker](../../src/topal-language/src/compiler_model/analyzer_analyze_resolved_call_from.rs)
evaluates each [packaged operand](../../spec/compiler.md#topal-compiler-compound-packaged-operand-001--two-and-mixed-scalar-packages)
once in source order before projecting its fields. During traversal the
ordered fold over integer offsets preserves the nominal `Walk` state.
The Boolean fold over node triples detects duplicate siblings.

The [complete report](../step-4-device-tree.md#compiled-device-tree-report)
returned by `solve` now compiles for the fixed inputs. The earlier
`E-COMPILER-UNSUPPORTED` on `references` came from the result type.
Each reference row contains a nested pair holding an optional diagnostic
and a list of resolved targets. The [private layout check](../../src/topal-language/src/compiler_model/function_body_context_member_span.rs)
checks each field of the nested product. The handle index folds property
rows into an optional table of integer pairs. Neither operation requires
a public ABI change.

The [clock selection](fixed-clock-selection.md) folds rows of type
`(Int, Int, List Int)` into `Optional List Int`. The two hosted builds
originally rejected this combination even though both types already
had private representations. The [fold checker](../../src/topal-language/src/compiler_model/analyzer_analyze_collection_application.rs)
now admits the optional state with a final list of integers or naturals
in the row. The [shared example](../../examples/language/optional-list-row-fold.t)
preserves the empty initial selection, repeated targets and rejection in
the middle. A step producing a plain list or an optional integer still
fails the required state type. No language rule or backend layout changed.

The [nested report example](../../examples/language/nested-row-reports.t)
also checks membership using distinct but equal argument lists and
different inner and outer lengths. In an `(Int, Int, List Int)` entry
the third pointer refers to a list. The [comparator](../../src/topal-compiler/src/codegen/generator_emit_product_list.rs)
walks both lists in order and uses the declared field types for
[structural equality](../../spec/containers.md#topal-type-list-equality-001--structural-list-equality).

The empty root compiled before the provider case did. With the larger
input, the compiler exhausted its worker stack at both optimization
levels. It used to build one nested expression per known character.
The [checked model](../../src/topal-language/src/compiler_model/model.rs)
now keeps the ordered sequence together. The [generator](../../src/topal-compiler/src/codegen/generator_emit_string_range_characters_collect.rs)
emits the existing immutable nodes iteratively. The [Unicode example](../../examples/language/string-character-lists.t)
contains three grapheme clusters and seven scalars. Both decompositions
preserve the repeated accent and the original scalar order. The compiler
stack size and bounded validation limits are unchanged.

The [node descriptions](../step-4-device-tree.md#compiled-node-descriptions)
require optional tables inside list entries. The [example](../../examples/language/optional-row-tables.t)
preserves absent, empty and populated tables, including through `first`.
The [fold checker](../../src/topal-language/src/compiler_model/analyzer_analyze_collection_application.rs)
supports an optional list of integer triples while reading integers and
an optional integer while reading triples. A step returning the wrong
state type is rejected.

The original register and range loops captured the entry width in
the next operation of `iterate`. The [finite collection rule](../../spec/compiler.md#topal-compiler-generator-iterate-collect-001--finite-iterate-collection)
excludes that capture. The reader now uses a [left fold](../../spec/containers.md#topal-collection-fold-001--left-ordered-list-fold)
over the existing bytes. It counts complete groups and accumulates their
start offsets. This preserves the generator restriction and avoids a
division by a dynamic width.

The [node value checks](../step-4-device-tree.md#node-availability-and-compatibility-order)
isolate `availability` and `compatibility`. The first previously stopped
at `Some true`. The [classifier check](../../src/topal-language/src/compiler_model/known_constraint_predicate.rs)
now admits construction and equality of `Optional Boolean`. The existing
private header keeps absence separate from a present false value. The
[comparison](../../src/topal-compiler/src/codegen/generator_emit_optional_payload_pointer.rs)
checks both tags before loading either Boolean. The [example](../../examples/language/optional-boolean-values.t)
checks construction, function passage, decisions and [equality](../../spec/type-system.md#topal-type-optional-equality-001--derived-optional-equality).

The [fixed clock checks](../tools/device-tree/test_compiled_policy.py)
start with a typed table of properties. The compiler now handles the
`Optional List Int` state in `lookup` and `clock-output`. The state
type stays fixed across the [fold](../../spec/containers.md#topal-collection-fold-001--left-ordered-list-fold)
whether the entry is a property triple or a ranked pair. An absent value
and a present empty list remain distinct. The allowed-name check uses
[`contains-entry`](../../spec/containers.md#topal-list-contains-entry-001--list-entry-containment)
on `List List Int`. It compares the complete inner list using the existing
[nested list representation](../../spec/compiler.md#topal-compiler-list-nested-int-001--nested-int-lists).
This adds no sequence or subsequence operations for nested lists.

The [clock report](../step-4-device-tree.md#compiled-clock-report) folds
over the nodes and appends rows with two optional fields. One holds an
error string. The other holds a rate, optional accuracy and optional
output name. The [row classifier](../../src/topal-language/src/compiler_model/function_body_context_member_span.rs)
checks each optional payload before admitting the row to private storage.
The [example](../../examples/language/optional-row-fields.t) selects a
zero reading with an empty annotation and retains a separate failure in
the original list. A row can support storage without supporting equality.
The [containment check](../../src/topal-language/src/compiler_model/analyzer_analyze_collection_application.rs)
requires equality for the complete row. It admits the example's Boolean
and string flags and rejects a row containing an optional product for
which compiled equality is unavailable.

The [mounted link reply](proc-directory.md#tk-vfs-link-reply-001)
exposed another boundary. An `Optional (Int, Int, Int)` worked on its own
but the same field inside a larger optional product was rejected. The
existing [three-pointer payload](../../src/topal-compiler/src/codegen/generator_emit_optional_payload_pointer.rs)
can use the same Optional header as a field in a list row or a boxed
report. The [shared coordinates example](../../examples/language/optional-row-coordinates.t)
distinguishes a missing report from a present row with missing coordinates
and keeps a coordinate above the unsigned 64-bit range. See the [classifier
test](../../src/topal-language/src/compiler_model/tests/fold_product_rows_into_int.rs)
and [storage check](../../src/topal-compiler/src/codegen/tests/embeds_and_validates_canonical_native_serialization.rs).
[Product field order](../../spec/type-system.md#topal-type-product-001--products-records-sums-and-enums)
and [Optional identity](../../spec/type-system.md#topal-type-optional-boundary-001--optional-function-boundaries)
are unchanged. Compiled equality for the optional triple remains outside
this increment.

The [executable name](runtime-environments.md#tk-linux-exec-name-001)
needs `Optional (Int, Int, List Int)` to preserve the file identity,
length and copied name as one observation. The hosted compiler already
[stores](../../src/topal-compiler/src/codegen/generator_emit_optional_payload_pointer.rs)
and [loads](../../src/topal-compiler/src/codegen/generator_emit_custom_character_handled_close.rs)
the two numbers and immutable list as three pointers. The [constructor
check](../../src/topal-language/src/compiler_model/known_constraint_predicate.rs)
and [function and row classifiers](../../src/topal-language/src/compiler_model/function_body_context_member_span.rs)
now agree with that representation for `List Int` and `List Nat`.
The [samples example](../../examples/language/optional-row-samples.t)
keeps the element types distinct, exercises a present empty list and
absence, and selects a row holding the optional sample. This leaves
the native ABI, language semantics and compiled equality unchanged.

The [sum checker](../../src/topal-language/src/compiler_model/collect_interface_sources.rs)
resolved `Ledger` alone in `Advanced` but missed both names in the
`Refused` pair `(Ledger, Problem)`. It now uses the same visibility
checks inside that product. Each [tuple field](../../src/topal-language/src/compiler_model/analyzer_install_modular_types.rs)
keeps its actual classifier unless an admitted conversion applies.
An unrelated enum in the second field gives `E-UNION-PAYLOAD-CLASSIFIER`.
The [regressions](../../src/topal-language/src/compiler_model/tests/models_fundamental_layout_policy_values_as_distinct_nominal_enums.rs)
also reject later declarations, recursive references and a wrong field
in a positional alternative. This preserves nominal identity under
[TOPAL-COMPILER-SUM-001](../../spec/compiler.md#topal-compiler-sum-001--sealed-nominal-sum-lowering).

For replay, `solve` captures the immutable starting ledger with
[`@ initial`](../../spec/compiler.md#topal-compiler-context-capture-001--private-defining-context-capture).
Each line takes the previous `Change` and returns the same type. The
[fold generator](../../src/topal-compiler/src/codegen/generator_emit_list_select.rs)
carries the tag and payload together. The [checker](../../src/topal-language/src/compiler_model/analyzer_analyze_collection_application.rs)
excludes callable state and rejects a different result type. A separate
Boolean fold checks the ticket field of every held receipt.

The ledger matches `Entry` and `Empty` to keep each head paired with
its tail. A refusal retains the original list. Successful acquisition
uses [`prepend`](../../spec/containers.md#topal-list-prepend-001--front-insertion)
to put the newest receipt first. The [hosted comparison](../step-4-device-tree.md#acquiring-two-clock-references)
checks this order and the [left fold](../../spec/containers.md#topal-collection-fold-001--left-ordered-list-fold)
over complete event streams. These results establish application behavior
only. Storage bounds and capability ownership in the kernel remain open.

The [clock registry](../kernel/drivers/fixed-clock-registry.t) needs three
different kinds of rows. A slot contains a rate, optional accuracy and an
admission flag alongside its identities. Each holding keeps four integers.
Each reply pairs a label with the complete list of output numbers.
The [checked compiler model](../../src/topal-language/src/compiler_model/function_body_context_member_span.rs)
admits additional flat products of `Int`, `Boolean`, `String`, `Optional Int`
and `List Int`. Existing specialized representations remain in place.

The [native implementation](../../src/topal-compiler/src/codegen/generator_emit_product_list.rs)
stores the complete typed product before the next link. Code generation
and debug information use the same aligned offset. On x86-64 the link
starts at byte 48 for a slot, 32 for a holding and 16 for a reply.
[`select`](../../spec/containers.md#topal-collection-select-001--ordered-list-selection)
and [`append`](../../spec/containers.md#topal-list-append-001--back-insertion)
copy retained entries in order without changing a previous list. The
[shared example](../../examples/language/list-product-values.t) checks
this property, nested optional values and product patterns in a fold.
The increment leaves other field types, whole-list equality and sequence
containment for these new products outside its supported subset.

### Hosted ELF file decisions

The [x86-64 reader](elf-files.md) exposed three tool limits. All three
decisions can be expressed in existing Topal.

* The [compiler equality check](../../src/topal-language/src/compiler_model/known_constraint_predicate.rs)
  accepts a five-integer request but rejects equality on its `Optional`
  wrapper. The reader requires both requests to exist and compares
  the two complete products. Two absent requests cannot match.
* The compiler rejected the nested function result
  `Optional ((Int, Int), List Int)`. A three-field result carries the
  same object, description and bytes as `Optional (Int, Int, List Int)`.
* The [interpreter](../../src/topal-language/src/source/execution.rs)
  rejected a parameter classified as a tuple containing the named
  `ProgramTables` union. Binding the fields of the parameter separately
  makes that type visible to the existing union check.

The [hosted comparisons](../tools/device-tree/README.md#check-the-main-prefix-and-file-types)
exercise the resulting decisions. The original forms remain toolchain
gaps. None of these observations qualifies a freestanding file reader.

### Hosted load calculations

The [load interval policy](elf-loads.md) uses ordinary Topal.
Three early forms illustrate how to localize a rejection.

* Both interpreter entry points accepted a `true` subject with
  comparisons to computed Booleans. The [compiler](../../src/topal-language/src/compiler_model/analyzer_closes_proven_mutual_bounded_cycle.rs)
  rejected the first matcher at `-O0`. Each check now uses literal
  branches on its condition and retains the earliest failure.
* An equality on two dynamic remainders also failed at `-O0`.
  Without a local nonzero proof the [compiler](../../src/topal-language/src/compiler_model/analyzer_analyze_range_observation.rs)
  classifies modulo as [fallible arithmetic](../../spec/compiler.md#topal-compiler-result-001--dynamic-arithmetic-result-representation).
  The earlier check on the page size in the caller was insufficient.
  The helpers now decide `width = 0` before using `%`.
* The first interpreter run for the span rejected a nested parameter
  pattern at the first inner type annotation. A flat fold parameter
  can carry the entry, table bounds and optional translation together.

The [hosted cases](../tools/device-tree/README.md#check-file-and-memory-intervals)
exercise these forms without changing the language or claiming
support for the rejected expressions.

### Retaining placed file identities

The first [image receipt](elf-auxiliary.md#tk-linux-elf-auxv-image-001)
used `Optional (Int, Int, List (Int, Int, Int))`. The interpreter
accepted both callers. The [compiler](../../src/topal-language/src/compiler_model/known_constraint_predicate.rs)
rejected this payload at `-O0`. Its [product classifier](../../src/topal-language/src/compiler_model/function_body_context_member_span.rs)
excludes the specialized three-integer row from general inline
products. The outer optional product does not list it separately
among the supported list elements.

The receipt now keeps the optional lifetime and generation together
and the ordered file list in a separate field. Both must match
the transaction. The [tests](../tools/device-tree/test_elf_auxiliary.py)
include a missing owner and a missing interpreter. No compiler
or core language change was needed.

### Returning the old image and the new file

Both interpreter modes accepted a request selection of type
`Optional ((Int, Int, Int, Int, Int, Int), (Int, Int, Int))`. The
first hosted build reported an unsupported function result. The
[result check](../../src/topal-language/src/compiler_model/external_record_fields.rs)
uses the [ABI classifier](../../src/topal-language/src/compiler_model/function_body_context_member_span.rs).
It admits a three-integer payload directly. The recursive product
check excludes that specialized tuple as a nested product here.

The [x86-64 request](../kernel/arch/x86_64/startup/exec.t) keeps
all six source fields together and returns the three target fields
alongside them in the same optional value. The [comparison](../tools/device-tree/test_exec_image.py)
checks the full result. No language rule or compiler behavior changed.

### Comparing the source of a proposed replacement

For the [program replacement](exec-input.md#tk-vfs-program-image-001)
both interpreters compared the optional running identity directly.
The first hosted build rejected equality on an optional six-integer
payload. The [equality check](../../src/topal-language/src/compiler_model/known_constraint_predicate.rs)
admits structural equality of the six integers but only selected
optional types. The [descriptor owner](../kernel/vfs/descriptors.t)
now matches the running state explicitly and then compares all six
fields. A waiting or ended image cannot satisfy the check.

### Selecting the origin of a search request

Both interpreter modes accepted `(query (spelled, missing)) origin`
in the [main file tests](../tools/device-tree/test_exec_lookup.py).
The hosted compiler reported `E-COMPILER-UNSUPPORTED` at `-O0`.
Its [field selection check](../../src/topal-language/src/compiler_model/analyzer_analyze_function_value_chain.rs)
recognizes a labeled product or a name bound to a record. The result
of this call is neither syntactic form. Binding the request once and
then reading `origin` keeps the same check for every changed caller.
No compiler or language change was needed.

### Folding a path over a Device Tree

The [file service](device-tree-files.md) uses `List List Int` for component
bytes and a nominal `FirmwareEntry` for the current directory, property or
lookup error. The interpreter could evaluate that fold. The compiler
initially rejected the pairing with `E-COMPILER-UNSUPPORTED`. It already
had the [nested list representation](../../spec/compiler.md#topal-compiler-list-nested-int-001--nested-int-lists)
and the [sum representation](../../spec/compiler.md#topal-compiler-sum-001--sealed-nominal-sum-lowering).

The [checked model](../../src/topal-language/src/compiler_model/analyzer_analyze_collection_application.rs)
now permits an existing supported sum state over lists of integer lists.
Each step must return that same nominal type. The [backend](../../src/topal-compiler/src/codegen/generator_emit_list_select.rs)
reads the entry as an inner list with the source's exact element type.
It carries the state separately and keeps the original tag and payload
layout. The [shared example](../../examples/language/nested-list-sum-fold.t)
retains a prefix up to the first empty row. It also checks a tuple state
and a deeper list of natural numbers. The latter exposed a printer that
accepted only one inner `List Int` in this case. [List display](../../src/topal-compiler/src/codegen/generator_emit_decision_phi.rs)
now follows the same recursive integer list classifier as the fold.
The [file tests](../tools/device-tree/test_firmware_files.py)
also require the first lookup error to survive later components.

An earlier formulation using `select` on a list of node triples was
rejected by the compiler. One ordered fold suffices because the decoder
already checks sibling uniqueness. The file service does not depend on
constructing a filtered copy. Neither the core language nor a public ABI
changes here.

## Feasibility gates

| Gate | Evidence needed before claiming success |
| --- | --- |
| semantic | approved systems profile with formal rules for every mandatory element |
| compiler | negative and model tests plus inspected freestanding x86-64 objects |
| machine | boot/entry/fault/interrupt/context/memory tests under pinned QEMU |
| kernel core | SMP, allocator, scheduler, user transfer, VFS, time, and teardown stress evidence |
| ABI | every source/runtime inventory item has a disposition and differential evidence |
| application | pinned static/dynamic userspace corpus and distribution prompt |
| container | separate rootful/rootless Docker and Podman profiles |
| virtualization | QEMU software host, then separately qualified KVM API and optional nested profile |

The initial assessment established a credible route and mandatory semantic and
backend work. Current Step 4 kernel code exercises qualified parts of that
route. General kernel readiness still requires the complete feasibility gates
above; the executed profiles and outstanding work are recorded in the status
report rather than inferred from this initial inventory.

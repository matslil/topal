# Containers and algebraic data

Topal's container model is built from the same small set of recursively
composable concepts as the rest of the language. Products, sums, recursion,
constraints, and finite indexes provide the semantic foundation. Collection
capabilities provide shared functions without forcing every value into one
universal container hierarchy.

## Algebraic foundation

Products combine values that are present together. Sums select one of several
possible values:

```text
Tuple ( A, B, C )   = A * B * C
Variant ( A, B, C ) = A + B + C
Optional T          = Unit + T
Result ( T, Codes )             = T + Error
```

Records are labeled products and tagged unions are labeled sums. They do not
require separate composition mechanisms. A list additionally uses recursion:

```text
List T = Empty | Entry ( T, List T )
```

Unlike a general two-alternative variant, `Result` uses the common structured
[error representation](errors.md). Each fallible function supplies an explicit
error-code type expression containing one or more, possibly shared,
`ErrorCode` enums; the failure value itself remains `Error`.

This is a semantic construction, not a required storage representation. The
compiler may represent a list as a tree, flat buffer, shared slice, or another
equivalent form when no source-level observation changes.

The user-facing algebraic vocabulary follows two independent distinctions:

|                 | Positional | Labeled  |
|-----------------|------------|----------|
| Product         | `Tuple`    | `Record` |
| Sum             | `Variant`  | `Union`  |

`Union` is the source name for a tagged union. Because every declared union
alternative has a label, an additional `tagged` qualifier would not distinguish
another source construct. `Variant` remains the positional sum constructor,
primarily for generic and generated code.

An `Enum` is the payload-free nominal case of `Union`: every alternative has a
label and no associated value. It retains enum intent for matching,
introspection, display, and serialization without introducing another sum
mechanism. The shared object taxonomy and conceptual expansion to unit-valued
union alternatives are described in [object and type taxonomy](types.md#products-sums-and-enums).

### Tuples and records

A tuple type and value describe components by position:

```topal
Coordinate is Tuple ( Float, Float )
position is Coordinate ( 12.5, 7.0 )
```

When the expected type is known, the constructor may be omitted:

```topal
position : Coordinate
position is ( 12.5, 7.0 )
```

A record instead fixes a set of labeled fields and the type belonging to each
label:

```topal
Person is Record
  name : String
  age : Nat

ada is Person (
  name is "Ada",
  age is 36
)
```

Record construction is labeled. Field order is therefore not significant at a
construction site, although declaration order remains significant when a later
field's type depends on an earlier field. Selecting a declared field is total
and retains its precise type. Field selection places the static field label
after the record value:

```topal
name : String
name is ada name
```

An anonymous record declares and initializes its fields together.
It can infer each field's classifier from its initializer. An explicit
classifier checks the initializer against the stated type. For example,
`(age is 36)` and `(age : Int is 36)` have the same type and value.

```topal
point is (
  x : Float is 12.5,
  y : Float is 7.0
)
```

The field labels and classifications are part of the inferred record type.
Consequently, both of these values are records even though the second happens
to have a homogeneous field type:

```topal
mixed is ( a : Int is 5, b : String is "Hello" )
uniform is ( a : Int is 5, b : Int is 6 )
```

A homogeneous record can be converted explicitly to a map whose string keys
are the canonical field-label spellings:

```topal
mapping is uniform collect Map ( String, Int )
```

The conversion forgets the statically fixed shape. In particular, `uniform a`
is total, while looking up `"a"` in the resulting map has the ordinary partial
map-lookup type. Heterogeneous records cannot be converted to an ordinary map
unless their field values are first converted to one common value type.

Records and maps are therefore related labeled constructions, but a record is
not merely a map whose entries happen to be statically known. More precisely, a
record is a finite dependent product over static labels: each label may select
a different type, and later field types may depend on earlier field values. A
map is a dynamic finite association whose entries share one value type.

### Variants and unions

A variant describes alternatives by position:

```topal
Scalar is Variant ( String, Nat, Boolean )
text is Scalar at 0 "hello"
count is Scalar at 1 42
```

`at` selects the zero-based alternative using the same finite-index convention
as other positional containers. Construction must state the position even when
the alternative types differ; this keeps construction valid and unsurprising
when two alternatives have the same type. Matching uses the same shape:

```topal
scalar
  Scalar at 0 text then print text
  Scalar at 1 count then print count
  Scalar at 2 enabled then print enabled
```

Because numeric alternatives communicate little domain meaning and are
sensitive to reordering, application data normally uses a union instead:

```topal
State is Union
  Idle
  Running : Progress
  Paused : Progress
  Failed : Error
```

Each union alternative introduces a constructor associated with the union. An
alternative without a classification carries `Unit`; `Idle` above is shorthand
for `Idle : Unit`. An alternative with a payload is an ordinary unary
constructor:

```topal
initial : State
initial is Idle

active : State
active is Running progress
```

Construction and matching have the same structural spelling:

```topal
state
  Idle then start ()
  Running progress then display progress
  Paused progress then display-paused progress
  Failed problem then report problem
```

An alternative has zero or one payload. Several values are packaged using the
ordinary product constructions rather than adding a second union-specific
field mechanism:

```topal
Message is Union
  Move : Tuple ( Float, Float )
  Stop

message is Move ( 10.0, 20.0 )

message
  Move ( x, y ) then move-to ( x, y )
  Stop then stop ()
```

A payload position which is irrelevant to one action may use the ordinary
discard identifier without changing the matched constructor:

```topal
message
  Move ( _, 0 ) then stop-horizontal-motion ()
  Move ( x, y ) then move-to ( x, y )
  Stop then stop ()
```

`_` accepts exactly one required payload position, introduces no binding, and
does not match a different constructor or an absent payload.

When a union constructor name is unambiguous from its scope or expected union
type, the short name is sufficient. Otherwise it must be selected through the
union's ordinary declaration scope; unions do not introduce a separate global
constructor namespace.

A tuple is fundamentally a product rather than a homogeneous collection. A
homogeneous tuple may support sequence functions, but a heterogeneous tuple
cannot generally be mapped, folded, or selected using one entry type.

## Sequences and arrays

A sequence preserves entry order and multiplicity. Lists and arrays share
sequence operations such as traversal, selection, and indexed access where the
required index evidence is available.

A fixed-size array is one-dimensional and has the conceptual form:

```text
Array N T = ( < N ) Nat -> T
```

The constrained natural number contains evidence that it is within the array's
bounds, making access total. An array can also be understood as a sequence
constrained to have `N` entries:

```text
Array N T = Sequence T where entry-count = N
```

These views are compatible: the first emphasizes total indexing and the second
emphasizes reuse of sequence functions. Neither requires contiguous storage or
constant-time access as an observable language guarantee. Hardware layouts and
encoded arrays can add explicit representation constraints when those properties
matter at a boundary.

### Array-bound index types

A named type derived from an array may provide a nominal index domain. Its index
type is a refinement of `Nat` associated with that concrete array type:

```topal
Row is Array RowCount T
row-index : Index Row
```

`Index Row` proves both that its value is within the bounds of `Row` and that
the programmer intended it for that array domain. It is a subtype of `Nat`, not
of a general `Index Array`. Forgetting the evidence is safe and implicit;
constructing `Index Row` from a `Nat` requires a bounds check.

An unrefined `Array` does not determine one nominal domain or even one extent,
so there is no index type that can safely index every array. Access through the
general array interface accepts a `Nat` and exposes possible failure. Generic
code can instead match and preserve the concrete array type and its index
relationship:

```text
get is fn (
  array : A : Array N Element,
  index : Index A
) -> Element
```

When only an unrefined `Nat` is available, `array-at? (array, index)` performs
the bounds check and returns `Optional T`. It returns `None T` for every index
outside `0 <= index < N`; it does not clamp or wrap.

Deriving an array type from `Array` permits implicit conversion back to the
underlying array representation, but this does not make `Index A` a subtype of
`Index Array`. Erasing the concrete array type also erases the nominal indexing
guarantee.

Arrays remain one-dimensional. Higher-dimensional structures use ordinary
composition, and programmers can name each layer when confusing dimensions
would be harmful:

```topal
MatrixColumns is Array ColumnCount T
MatrixRows is Array RowCount MatrixColumns

matrix : MatrixRows
row : Index MatrixRows
column : Index MatrixColumns

matrix get row get column
```

The two index types remain distinct even when `RowCount` and `ColumnCount` are
equal. For arrays where this semantic distinction is unnecessary, bounds-only
indexes or checked `Nat` access avoid introducing nominal domains.

## Sets, maps, and bags

A set is a finite unordered collection whose members are unique. A map is a set
of key/value products constrained so that a key occurs at most once:

```text
Map ( K, V ) = Set ( K, V ) where each K occurs at most once
```

The key and value types form one positional type argument. `Map ( K, V )` is a
fully specified type; `Map K` is not an intermediate map type awaiting its value
type. Partial type construction remains useful where an intermediate type has
independent meaning, but a key-only map type does not.

Map values use `is` for key/value association:

```topal
scores is Map ( String, Nat ) (
  "Ada" is 10,
  "Lin" is 8
)

no-scores is Map ( String, Nat ) ()
```

The final `()` constructs the empty value after `Map ( String, Nat )` has
constructed the complete type. An expected type can supply that context:

```topal
no-scores : Map ( String, Nat )
no-scores is ()
```

Consequently, map entries use the ordinary product model, and generic set
operations can be reused when their laws remain meaningful. Lookup and other
key-oriented functions are derived from the uniqueness constraint.

The representation-dependent eliminators are `map-lookup (mapping, key)`,
`set-contains? (members, value)`, and `bag-multiplicity (bag, value)`. Lookup
returns `Optional V`; membership returns `Boolean`; multiplicity returns zero
for an absent value and otherwise its positive occurrence count. Each query
requires the exact key or element classifier. None exposes the internal
iteration order of an unordered collection.

A bag, or multiset, retains multiplicity without introducing order. It can be
constructed from a map of values to positive occurrence counts:

```text
Bag T = Map ( T, PositiveNat )
```

Removing an entry decrements its count and removes the association when the
count would reach zero. This keeps one canonical representation for an absent
entry.

`Set T` can alternatively be viewed as `Map ( T, Unit )`, but this is an
equivalence rather than a second foundational definition. The primary
construction remains a map as a constrained set of associations, avoiding
circular definitions.

## Collection capabilities

Shared behavior is expressed through the
[initial capability vocabulary](capabilities.md) rather than nominal
inheritance from a single `Container` type. The principal collection
distinctions are:

```text
Counted Container
  entry-count
  empty?

Foldable Container Value
  fold

Sequence Container Value
  preserves order and multiplicity

Indexed Container Value
  Index : Type
  get

Membership Container Value
  contains

Keyed Container Key Value
  get
  keys
  values
  entries

Collectible Container Value
  collect

Replaceable Container Value
  replace
```

Lists and arrays are sequences. `String` provides the read-only sequence
capabilities with `Character` as its entry type; this does not expose code
points, encoded bytes, mutable entries, or a constant-time indexing guarantee.
Sets provide uniqueness, bags provide multiplicity without order, and maps
provide key association with unique keys. All finite collections can support
folding and explicit entry counting where their entry type is uniform.

Ordering is independent of key association. An ordered map preserves a declared
key or insertion order by satisfying both associative and ordered traversal
capabilities; an ordinary map does not acquire an arbitrary observable order.

Capability composition, component objects such as `Element A` and `Index A`,
coherent claims, equality, ordering, and collection key strategies follow the
[generic abstraction model](abstractions.md). Ordinary maps and sets do not
expose hashing as part of their semantic interface.

A capability matcher can follow the same homogeneous container construction
used by the types themselves:

```topal
Sortable is ( Indexed and Replaceable ) Container ( TotalOrder Value )

sort is fn (
  values : ( C : Sortable )
) -> C
  sorting-implementation values
```

Matching `Sortable` decomposes `C` as `Container Value`, requires the container
operations from `Indexed` and `Replaceable`, and requires `TotalOrder` for that
entry `Value`. Returning the complete matched `C` preserves every other static
parameter and constraint.

## Iteration

Iteration is expressed as functions over collection entries rather than as a
separate mutable iterator object. The common vocabulary is:

```topal
source fold initial-state step
source reduce reduction
source map transformation
source select predicate
source foreach action
source entries
collect source
source collect Target
```

These functions share names only where they share laws. Differences in order,
uniqueness, multiplicity, keys, and retained size evidence remain visible.

`foreach` applies an action to every entry and returns `Unit` for a finite
collection:

```topal
values foreach { value }
  print value
```

Sequence traversal observes sequence order. Traversing an unordered collection
does not create an observable member order; an action requiring ordering must
first select one explicitly. Each call receives an entry according to the
ordinary ownership and lifetime rules. `foreach` does not itself promise that
an entry is copied, borrowed, or consumed.

The same spelling drives a `Unit`-resumed generator, where it additionally
returns the generator's final value. This is one traversal vocabulary over two
different sources, not a conversion of a generator into a collection.

Unary `collect` uses the traversal's ordinary materialized collection. The
binary form names the requested collector when more than one result kind is
meaningful. In particular, a finite sequence of `Character` or `String` entries
can be collected as text:

```topal
text is fragments collect String
```

This concatenates the entries' Unicode sequences in order. Character boundaries
are observed again in the resulting `String`, so boundaries from separate
entries can merge at a join. The operation preserves content rather than entry
boundaries.

### Fold and reduce

`fold` is the fundamental collection elimination. It consumes entries into an
accumulated result:

```topal
values fold 0
  fn ( sum : Int , value : Int ) -> Int
    sum + value
```

An ordered fold requires a sequence or an explicitly selected order. Folding an
ordinary set, bag, or map from left to right would otherwise invent an observable
order that the source does not have:

```topal
values fold-right initial-state step
members fold-by ascending initial-state step
```

`reduce` instead combines entries using an operation whose laws make evaluation
order unobservable. An unordered or parallel reduction requires an associative
and commutative operation; a freely partitionable reduction also requires an
identity value. The compiler may then choose grouping, traversal, and parallel
execution without changing the result:

```topal
members reduce Sum
```

### Map and select

`map` transforms entries while preserving as much of the source structure as its
laws permit:

```text
List A     map ( A -> B ) = List B
Array N A  map ( A -> B ) = Array N B
Set A      map ( A -> B ) = Set B
```

A set transformation may merge equal results, so it does not necessarily
preserve entry count. Mapping map values preserves keys and count:

```topal
mapping map-values format
```

Mapping keys can merge associations and therefore requires an explicit collision
policy:

```topal
mapping map-keys normalize-key resolving keep-first
```

An unconstrained transformation of whole map entries produces a general
collection unless its result is proven to satisfy map key uniqueness.

`select` retains entries satisfying a predicate and preserves the source's
semantic kind:

```topal
values select positive?
members select available?
mapping select-entry active?
```

Selecting an `Array N T` produces an array with some result size `M` and evidence
that `M <= N`; it does not retain the original size when entries were removed.
The result may expose the existential size or weaken to a general sequence when
that evidence is not needed.

### Expansion and collection

One-to-many transformation is most generally expressed by transforming values
and explicitly collecting the resulting traversal. Unary `collect` constructs
a list, so its source follows it according to the ordinary prefix rule:

```topal
collect
  source map expansion

collect-set
  source map expansion
```

This separates expansion from the laws used to combine its results. `collect`
concatenates in order to construct a `List`; `collect-set` removes duplicates,
`collect-bag` adds multiplicities, and `collect-map` requires a key-collision
policy. These are distinct operations rather than overloads selected by their
output types. `flat-map` can be an ordinary shorthand where the source and
target kind make those laws unambiguous.

For finite Lists, the fundamental library provides three derived folds with
explicit order contracts. `filter-map` applies an Optional-producing
transformation once per entry and retains only present payloads. `flat-map`
concatenates transformed Lists in source and expansion order. They allocate
only their result Lists and run in time linear in the number of visited source
and emitted result entries.

### Entry views

Every homogeneous collection exposes entries, allowing the same functions to
operate on values and on structural information:

```text
List T     entry: IndexedEntry T
Array N T  entry: IndexedEntry T
Set T      entry: T
Map ( K, V ) entry: Entry K V
Bag T      entry: CountedEntry T
```

Conceptually, the structured entries are ordinary products with descriptive
field names:

```topal
IndexedEntry T
  index
  value

Entry K V
  key
  value

CountedEntry T
  value
  count
```

Value-oriented functions are the convenient default. Entry-oriented forms
make indexes, keys, or counts explicit:

```topal
values map-entry
  fn ( entry : IndexedEntry T ) -> IndexedEntry U
    IndexedEntry ( entry index , transform entry value )

mapping select-entry
  fn ( entry : Entry String V ) -> Boolean
    entry key starts-with "user:"
```

Names such as `map-values`, `select-index`, and `select-key` are functions or
aliases built from these views, not independent iteration mechanisms. Maps also
offer `keys`, `values`, and `entries` projections, after which the same iteration
vocabulary applies.

A bag's canonical entry view visits each distinct value once with its count.
Explicit `occurrences` expands the bag when a function must visit each
occurrence separately.

### Products and sums

Heterogeneous tuples and variants do not participate in homogeneous collection
iteration. A tuple is eliminated by destructuring its product, and a variant by
matching its active sum alternative. Recursive values and homogeneous
collections are eliminated by folding:

```text
Product or tuple    destructure
Sum or variant      match
Recursive value     fold
Collection          fold entries
```

A homogeneous tuple may additionally satisfy sequence capabilities. This is a
derived property rather than a reason to treat every product as a collection.

## Fundamental operations

Collection operations use ordinary Topal application: the primary collection or
value is the left input and the other operand is the right input. For example:

```topal
value repeat count
sequence contains-sequence pattern
set contains-all other-set
```

Constructors, pattern matching, and folds form the minimal semantic kernel. The
operations below remain part of the standard vocabulary because their laws
carry useful meaning and permit implementations more efficient than a generic
fold.

### List decomposition

The constructors completely define a list:

```topal
Empty
Entry ( value, remaining-list )
```

Pattern matching is therefore the fundamental total way to inspect its front:

```topal
values
  Empty then empty-result
  Entry ( first, rest ) then use first rest
```

The standard `uncons` function packages the same decision for composition:

```text
uncons : List T -> Optional ( T, List T )
```

It returns no product for `Empty` and otherwise returns the first value and
remaining list. `first` and `rest` are projections from successful `uncons` and
therefore return `Optional T` and `Optional (List T)` unless non-emptiness evidence
is already available. There is no partial operation that silently fails on an
empty list.

Front insertion is the constructor expressed as an operation, while ordered
combination uses the general sequence vocabulary:

```topal
list prepend value
list append value
list concat other-list
```

Their defining results are `Entry ( value, list )`, the source followed by a
singleton, and the source followed by `other-list`, respectively. These names
do not promise a particular asymptotic cost or storage representation.

### Construction and counting

Finite homogeneous collections support empty and singleton construction where
their kind permits it:

```topal
empty CollectionType
one value
collection entry-count
collection empty?
```

An array whose size is part of its type is constructed over its finite bounds:

```topal
Array N
  fn (
    index : Nat constraint { index } index < N
  ) -> T
    value-at index
```

Products are constructed by supplying all components, variants by injecting one
alternative, and recursive lists by their `Empty` and `Entry` alternatives.
These algebraic constructions do not require collection insertion operations.

### Sequence insertion

Insertion into a sequence occurs at a boundary rather than at an element index.
A sequence with `N` entries has `N + 1` boundaries, including the positions
before its first and after its last entry:

```topal
sequence insert-at boundary value
sequence insert-at boundary other-sequence
```

Bulk insertion is foundational. Inserting one value is the specialization that
inserts a singleton sequence. The operation produces size evidence:

```text
insert one value:
  result-count = source-count + 1

insert another sequence:
  result-count = source-count + inserted-count
```

Unordered containers have no middle. Their corresponding bulk operations expose
the applicable combination laws instead:

```topal
set union other-set
bag sum other-bag
map merge other-map resolving collision-policy
```

Set union is idempotent, bag sum adds multiplicities, and map merge must account
for duplicate keys. They may reuse insertion machinery without hiding these
differences behind one universal bulk operation.

### Sequence regions and order

A sequence is divided at a boundary rather than at an entry index:

```topal
sequence split-at boundary
sequence take count
sequence drop count
sequence reverse
```

`split-at` returns the prefix and suffix meeting at the supplied boundary and
retains their size relationship with the source. A statically or evidentially
valid boundary makes it infallible; an unchecked runtime `Nat` produces a
`Result`. `take` and `drop` are the two projections of the same split and use
the same validity rule rather than silently clamping an excessive count.

`reverse` preserves entry count and multiplicity while reversing sequence
order. It is unavailable for an unordered collection because no order exists
to reverse. Sorting likewise requires an ordering function and produces a
sequence rather than pretending to preserve an unordered source kind:

```topal
collect ( collection order-by comparison )
```

For the exact numeric domains' ordinary total order, the fundamental
`stable-sort` and `stable-sort-descending` List operations provide the
allocation and comparison mechanism used by `std ordered`. Equal entries keep
their source order. Keeping the policy-free mechanism fundamental lets the
Topal standard library name and compose sorting algorithms without depending
on a host-specific container representation.

Pairwise traversal must state what happens when sizes differ:

```topal
left zip-exact right
left zip-shortest right
( left, left-default ) zip-longest ( right, right-default )
unzip pairs
```

`zip-exact` requires equal-size evidence or returns a `Result` after checking.
`zip-shortest` makes truncation explicit. `zip-longest` pairs each sequence with
the value used when that sequence has no entry at a position; the symmetric
products make the association of each default unambiguous. `unzip` separates a
sequence of products into a product of sequences and preserves its entry count
in both results.

### Removal

Sequence removal identifies whether it addresses positions or values:

```topal
sequence remove index
sequence remove-indexes index-predicate
sequence remove-indexes index-range
sequence remove-first value
sequence remove-all value
sequence remove-values value-predicate
```

An index range uses the ordinary range-as-predicate model. Removing a consecutive
range retains the strongest size relationship:

```text
removed-count = end - start
result-count = source-count - removed-count
```

The compiler may join retained regions or choose another representation as long
as the observable sequence is unchanged.

Unordered removal addresses members, counts, or keys:

```topal
set remove member
set remove-all members

bag remove-one value
bag remove value count
bag remove-all value

map remove-key key
map remove-keys keys
```

A range over set members is a value predicate, not a positional range:

```topal
numbers remove-members ( 10 ..= 20 )
```

Removing from a fixed-size array produces an array with a smaller evidenced size
or weakens to a general sequence when that evidence is not retained. Replacing
an entry preserves the array's size:

```topal
array replace index value
```

### Containment

Containment distinguishes a single entry, a consecutive sequence, an ordered
subsequence that may contain gaps, and inclusion of an unordered collection:

```topal
sequence contains-entry value
sequence contains-sequence pattern
sequence contains-subsequence pattern
set contains-all other-set
```

`contains-sequence` requires consecutive entries. `contains-subsequence`
preserves relative order but permits gaps. This parallels the distinction
between a general `SliceOf` relation and the stronger consecutive range
selection relation.

For unordered containers, `contains-all` means inclusion according to the
container's laws:

- A set contains another set when the other is its subset.
- A bag contains another bag when every required multiplicity is available.
- A map contains another map when every key maps to an equal value.
- `map contains-all-keys keys` tests key inclusion without comparing values.

Thus:

```text
left contains-all right = right subset-of left
```

Plain `contains` may be an alias for `contains-entry` when its meaning is
unambiguous. Explicit names remain available because an entry can itself be a
container:

```topal
lists contains-entry other-list
lists contains-sequence other-lists
```

### Search and quantification

Common short-circuiting eliminations are part of the standard vocabulary even
though folds can define them:

```topal
sequence find predicate
collection any predicate
collection all predicate
collection none predicate
```

`find` returns the first matching sequence value as an `Option`; unordered
collections instead use `find-any` when an arbitrary matching member is
acceptable. `any`, `all`, and `none` return `Boolean` and may stop once their
result is determined. Their result does not expose traversal order, so they are
also meaningful for sets and bags.

### Repetition

Finite repetition is a standard sequence operation derived from singleton
construction, emptiness, and concatenation:

```topal
value repeat count
sequence repeat count
```

Its defining laws are:

```text
sequence repeat 0 = empty
sequence repeat (n + 1) = sequence concat (sequence repeat n)
```

These laws do not prescribe an implementation; the compiler may allocate
directly or use repeated doubling. Repetition also establishes size evidence:

```text
(value repeat N) entry-count = N
(sequence repeat N) entry-count = sequence entry-count * N
```

Finite repetition is a traversal and may be collected into a list explicitly:

```topal
collect ( value repeat count )
collect ( sequence repeat count )
```

A static count can instead construct `Array N T` directly. A runtime-known
count produces an existentially sized array when that result kind is requested
through its explicit construction operation.

Repetition is primarily meaningful for values and sequences. Repeating a set or
map is idempotent for positive counts, while bag repetition multiplies
multiplicity. Bags therefore expose the more descriptive operation:

```topal
bag scale-counts factor
```

Unbounded repetition produces a productive [generator](generators.md) rather
than a finite container value. It remains a computation even if it shares the
`repeat` vocabulary.

### Set, map, and bag algebra

Sets provide the conventional finite set operations and relationships:

```topal
left union right
left intersect right
left difference right
left symmetric-difference right
left subset-of right
left proper-subset-of right
left disjoint-with right
```

Maps provide lookup, association, and policy-controlled combination:

```topal
map get key
map associate key value
map update-existing key transformation
map merge other-map resolving collision-policy
map merge-disjoint other-map
```

Lookup returns `Option V` unless membership evidence proves the key is present.
Association replaces the value when the key already exists. Operations that
combine independently produced associations require an explicit collision
policy or evidence that their key sets are disjoint.

Bags distinguish their possible count combinations:

```topal
left sum right
left union right
left intersect right
left difference right
```

Bag sum adds counts, union takes their maximum, intersection takes their minimum,
and difference subtracts without going below zero.

### Operation capabilities

As with iteration, small capabilities share operations without creating a
universal container interface:

```text
Empty Container
  empty

Counted Container
  entry-count

Indexed Container Value
  get

Keyed Container Key Value
  get

Replaceable Container Value
  replace

Membership Container Value
  contains-entry

Concatenable Container
  concat

SetAlgebra Container Value
  union
  intersect
  difference

Mergeable Container Key Value
  merge resolving ...
```

Single-entry operations are special cases of bulk operations, but operation
names continue to expose what is addressed and which combination laws apply.
Operations retain evidence established by their construction, including bounds,
result counts, membership, key association, subset relations, and disjointness.

## Derived structures

Many familiar structures are compositions or interfaces, not additional core
container kinds:

- Stacks, queues, and deques are sequence operation disciplines.
- Priority queues are collections paired with an ordering and priority-removal
  functions.
- Matrices are arrays indexed by products of finite indexes.
- Graphs can be maps from vertices to sets of vertices or edges.
- Trees are ordinary recursive products and variants.
- Strings remain semantic text values rather than arrays of bytes or characters.
- Ranges remain convex predicates and constraints rather than containers.
- Streams and [generators](generators.md) are productive computations rather
  than immutable container values.

The core named collection families are therefore `List`, `Array`, `Set`, `Map`,
and `Bag`. `Tuple` and `Variant` are the fundamental positional product and sum
constructions. `Record` and `Union` add static labels to those respective
constructions; together they build collections and other user-defined data.

## Design principles

- Products, sums, recursion, constraints, and finite indexes define structure.
- More specific collections retain the laws of the simpler structures from
  which they are constructed.
- Capabilities share functions without erasing semantic differences in order,
  uniqueness, multiplicity, or indexing.
- Iteration uses common entry views and vocabulary while retaining each
  collection's ordering and combination laws.
- Bulk operations expose their addressed positions, members, counts, or keys and
  retain the relationships established by construction.
- Storage layout and performance strategies remain compiler choices unless a
  program explicitly requests representation constraints or
  [resource complexity guarantees](performance.md).
- Specialized structures are composed from core collections and functions
  instead of multiplying primitive container kinds.

# Private compiler build profile

## TOPAL-BOOT-PROFILE-001 — bootstrap-compiler/1 (provisional)

The builder SHALL require the exact build profile separately from
[source selection](syntax.md#topal-syn-context-001--source-language-selection).
This profile selects a subset of `v0.1`. It adds no syntax, builtins,
library, type conversions or ambient authority. It is internal to
[compiler construction](../se/compiler-bootstrap.md).

* One source with a language header and no imports declares named,
  nonrecursive, first-order functions in dependency order. A single
  `solve` function takes and returns a String. No overloading, shadowing
  or global execution is required.
* String values carry tokens and generated text. String literals use
  [the ordinary delimiters](syntax.md#topal-syn-string-001--string-literals).
  Plain [concatenation](strings.md#topal-string-concat-001--plain-exact-concatenation)
  preserves all characters. Positional products carry state. Functions
  may unpack parameters and bind immutable local results.
* A decision matches a String against literal alternatives in order
  with a final `otherwise`. All results must have the same type.
* A [left fold](containers.md#topal-collection-fold-001--left-ordered-list-fold)
  over `unicode-scalar-characters` carries a fixed state type. A scalar
  Character can contribute to String concatenation. This provides a
  bounded traversal without general recursion, arithmetic or indexing.

Check and refuse any use outside the selected implementation before
publishing code. Only the bootstrap compiler and the compiler source
it builds may depend on this list. The compiled compiler's accepted
source language is assessed independently.

The initial implementation admits ASCII literals and ASCII compiler
input, so each byte is exactly one Unicode scalar. Reject non-ASCII
input, NUL and CR before traversing compiler input. The private compiler entry reads up to 1 MiB
from standard input and writes the returned module to standard output.
An empty module indicates rejection (exit 65). Exhausting the 128 MiB
private arena terminates with status 71 before output. No compiler
process interface is exposed inside Topal.

## TOPAL-BOOT-PROFILE-002 — bootstrap-compiler/2 (provisional)

Revision 2 extends the first private builder with `List String`.
Use an empty list (`Empty String`), prepend, exhaustive `Empty` and
`Entry` decisions, and the same ordered fold over list elements.
A field of a positional product can hold a list. A String decision
can compare against a bound String. These operations support token
stacks, scopes and lookup of names whose spelling is known only at
run time. Revision 1 continues to reject these additional forms.
Both use ordinary v0.1 semantics. No application profile changes.

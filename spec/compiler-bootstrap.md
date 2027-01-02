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

## TOPAL-BOOT-PROFILE-003 — bootstrap-compiler/3 (provisional)

Revision 3 retains the revision 2 compiler source subset, including
ASCII literal contents. A decision may also test a String's
[`byte-count Utf8`](strings.md#topal-string-utf8-byte-count-001--prospective-utf-8-byte-count)
against distinct decimal literals `1`, `2` and `3` with a final
`otherwise`. Evaluate the operand once. This is the only numeric use
in the private profile. It distinguishes the four encoded widths of an
individual scalar without admitting general arithmetic or Int bindings.

For this revision the native compiler entry SHALL validate the complete
input as [source text](syntax.md#topal-syn-source-001--source-decoding)
in UTF-8 before invoking `solve`. Measure the 1 MiB input limit on the
original bytes. Ignore one initial byte order mark, normalize CRLF to
LF, and preserve the remaining scalar sequence. Reject malformed or
truncated UTF-8, surrogate encodings, noncharacters, NUL and bare CR with
status 65 and no output. Each iteration of a scalar fold consumes one
complete scalar. The output and arena limits remain unchanged.

Revision 1 and 2 builders retain their original input restrictions.
The [source selection](syntax.md#topal-syn-context-001--source-language-selection)
of programs compiled by the resulting compiler is independent of this
private revision.

## TOPAL-BOOT-PROFILE-004 — bootstrap-compiler/4 (provisional)

Revision 4 SHALL accept exactly the compiler source subset of revision 3.
It retains the 1 MiB source input limit, UTF-8 validation, normalization
and 128 MiB private arena. Only the private compiler's returned LLVM
module gains space. Its maximum length SHALL be 2 MiB (2,097,152 bytes).
Check the byte length before flattening and writing the result. A larger
module SHALL terminate with status 71 and empty standard output. An empty
module still denotes rejection with status 65.

The bootstrap entry selects this bound at link time. Revisions 1 through
3 retain the 1 MiB module bound. A program compiled as a text transform
keeps its 1 MiB output bound even if revision 4 built its compiler.
Profile selection SHALL NOT change application syntax, introduce a
source operation or make the bound selectable by the input program.

## TOPAL-BOOT-PROFILE-005 — bootstrap-compiler/5 (provisional)

Revision 5 retains the source subset and resource limits of revision 4.
The private compiler entry MAY additionally use one ordinary function
`compiler-diagnostic is fn (source : String) -> String`. This is a second
pure function in the compiler source. It introduces no language operation
or access to output streams. A different signature is not a reporter.

Only the revision 5 compiler entry SHALL call the reporter, exactly once
when present and `solve` returns the empty String. Pass the same normalized
source. An empty diagnostic leaves standard error empty. For a nonempty
diagnostic check the same output byte bound before flattening and write
only the diagnostic bytes to standard error. Both cases SHALL leave
standard output empty and exit 65 on successful reporting. Preserve
status 71 for exhaustion and 74 for an I/O failure. Input rejected before
`solve` SHALL NOT invoke the reporter.

Successful compilation, previous profile entries, application execution
and text transforms SHALL NOT invoke the reporter. The build selects the
entry independently of the bytes being compiled. A diagnostic SHALL
never turn a rejection into a successful compilation.

## TOPAL-BOOT-PROFILE-006 — bootstrap-compiler/6 (provisional)

Revision 6 retains revision 5 and admits non-ASCII scalar values in
compiler String literal contents, including tagged literals and String
decision keys. Both builders SHALL preserve the exact decoded sequence
after [source decoding](syntax.md#topal-syn-source-001--source-decoding).
They SHALL NOT normalize the contents to NFC or use locale conversion.
The [String equality rule](strings.md) continues to distinguish
canonically equivalent sequences with different representations.

Revisions 1 through 5 SHALL continue rejecting non-ASCII compiler
literal contents. This addition changes neither source identifiers
nor the selected language of an application. Input, arena, module
and diagnostic limits and the private entry behavior remain those
of revision 5.

## TOPAL-BOOT-PROFILE-007 — bootstrap-compiler/7 (provisional)

Revision 7 SHALL admit the same source and operations as revision 6.
Only the private compiler entry's successful LLVM result gains space.
It SHALL accept up to 4 MiB (4,194,304 bytes) and reject any larger
result with status 71 and empty standard output before flattening it.
The same entry SHALL still enforce the 2 MiB limit on diagnostics,
the 1 MiB source limit and the 128 MiB temporary arena.

The linker input SHALL select the module bound independently of
program text. Revisions 4 through 6 SHALL retain their 2 MiB module
limit. Earlier entries and ordinary text transforms SHALL retain
their 1 MiB limit.

## TOPAL-BOOT-PROFILE-008 — bootstrap-compiler/8 (provisional)

Revision 8 SHALL accept the same Topal constructs as revision 7.
The builder SHALL admit a compiler source file up to 2 MiB (2,097,152
bytes). Its private compiler entry SHALL admit up to that many source
bytes before normalization. It SHALL reject larger input with status
65 and no output. Validation and normalization SHALL precede evaluation
as in revision 3. That entry SHALL have a 256 MiB temporary arena.
Exhaustion SHALL exit with status 71 before any output. The 4 MiB
module and 2 MiB diagnostic bounds SHALL remain unchanged.

The selected profile SHALL determine both capacities independently
of program text. Earlier profiles SHALL retain their 1 MiB source
and 128 MiB arena bounds. Ordinary transforms SHALL retain their
1 MiB input and output bounds and 128 MiB arena. These private limits
SHALL NOT change an application's language version or public ABI.

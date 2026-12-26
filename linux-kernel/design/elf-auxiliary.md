# Auxiliary values for a placed ELF program

[TK-MAP-ELF-001](linux-to-topal-mapping.md#processes-security-and-isolation)
needs the [ordinary native vector](../knowledge/x86_64/abi-and-entry.md#lk-x64-auxv-002--native-pair-order-and-conditions)
as well as the [static replacement record](runtime-environments.md#tk-x64-exec-auxiliary-001).
The latter keeps its fixed facts, order, 304-byte size and all
[qualification obligations](../../spec/systems-profile.md#topal-systems-static-elf-auxv-load-metadata-001--static-load-metadata).
The larger ordinary vector needs separate stack space. Neither path
can install an image from numeric observations.

## TK-X64-ELF-AUXV-001

TK-DEC-425 uses the six [startup observations](elf-placement.md#tk-linux-elf-program-001)
for one placement. Use the main entry for `AT_ENTRY` even if the
interpreter will run first. Keep the initial entry available to the
process owner. Represent a signed displacement as a native word only
after checking that it is the difference of two possible page starts.
Check the native page size, table count and complete table extent.
The earlier layout owner still owes the actual coverage proof.

Require three reports for this same startup. Missing information
withholds the vector. The processor supplies two feature masks,
the minimum signal stack size, the optional vDSO address and the
restartable sequence configuration. The process owner supplies four
namespace-relative IDs, secure execution, the preserve-argument-zero
decision and an optional executable descriptor. The stack owner
supplies the locations of the random bytes, filename and platform.
A reported absence of a conditional feature is a valid observation.
The generator must never query the host or infer credentials.

TK-DEC-426 checks the native scalar ranges, preserves the observed
order and terminates exactly once. Validate the known lengths of
the random and platform data and space for at least the filename
terminator. No integer check proves the contents or accessible
extent of a string. Encode the qualified pairs with the existing
[byte encoder](proc-directory.md#tk-x64-auxv-file-001). Keep all
target tags and word representation in the x86-64 tree. Other
targets can use the same startup observations with different tags,
order, word width and byte order.

## TK-LINUX-ELF-AUXV-IMAGE-001

TK-DEC-427 keeps the ordered object, description and size of each
placed file with the six observations. Before retaining bytes,
match the serialized owner's accepted file list and process lifetime
and generation. Require the current process observation to name
the same main object and size. A change to either description,
a missing interpreter, an extra file or a stale generation must
withhold the entire result. The owner must supply the reports
together in the same transaction. These data cannot establish
the truth of a report or the freshness of the execution.

TK-DEC-428 retains the bytes under the matching image identity for
the [procfs access decision](proc-directory.md#tk-linux-proc-auxv-001).
That decision must independently establish the caller, target and
positive access response. Its ordinary file owner controls descriptor
lifetime and read position. The live checks, provider observations,
entry stack construction and application delivery remain open.

## TK-X64-ELF-STACK-001

TK-DEC-429 consumes already copied argument and environment bytes,
a separate execution filename and sixteen supplied octets. Follow
[ordinary process entry](../knowledge/x86_64/abi-and-entry.md#lk-x64-stack-001--ordinary-process-entry).
Count one address per terminated string, including empty strings.
Require at least one argument after normalization. An empty environment
is valid. Reject a partial string, an invalid byte or a filename
other than one nonempty terminated string. Input acquisition, size
limits and Linux error order belong to the copy owner.

Use the supplied positive lower bound and exclusive upper bound for
this image. Subtract the actual string lengths from the upper bound.
Account for the supplied x86 adjustment before aligning down. Derive
the three auxiliary references from the resulting positions. Never
take a second set of payload locations from a caller. The stack owner
must already have accounted for reservations, including the placed
files. The adjustment and bytes in a comparison are fixed inputs.
Neither can provide a live random source.

TK-DEC-430 uses the [same image check](#tk-linux-elf-auxv-image-001)
to build the auxiliary bytes once. Place them immediately after the
vector words and align the entry down again. Reject a boundary crossing
including one caused only by alignment. A complete result contains
the image identity, entry stack position, words, saved bytes and
five addressed payloads. An incomplete result exposes none of them.
Padding has no payload. Its initialization remains a live obligation.

Keep this computation separate from the [bounded static stack](runtime-environments.md#tk-x64-exec-auxiliary-001).
For eight arguments and sixteen environment entries, the 27 vector
words and 24 auxiliary pairs require 600 bytes. The fixed argument
offset of 544 still applies to the nineteen-pair profile. Other
architectures can consume the same copied data with their own entry
rules. No result authorizes a memory access or establishes that a
stack has been installed.

## TK-X64-ELF-STACK-WORDS-001

TK-DEC-591 encodes the [planned words](#tk-x64-elf-stack-001) for
one x86-64 page. The vector starts at a positive multiple of 16.
Require a nonempty vector and a 4096-byte aligned page base. Both
intervals must fit the unsigned 64-bit domain, including a possible
exclusive end of 2 to the power 64. Use exact arithmetic throughout.

Take the intersection in whole eight-byte slots. Check each selected
value as an unsigned word and encode it least significant byte first
with the [auxiliary encoder](../kernel/arch/x86_64/policy/exec-auxiliary.t).
Zero slots are ordinary words here. Return the first covered position
and at most one page of bytes. A disjoint page receives its base
and an empty list. Invalid geometry or an invalid selected word
withholds the entire result.

The caller supplies the original complete vector. A successful slice
cannot attest to the contents of another page or authorize access
at a computed position. Page size, alignment and byte order belong
to the target. Other targets can select different encodings.

## TK-X64-ELF-STACK-PAGE-001

TK-DEC-592 builds a candidate private stack page for an
[entry proposal](exec-input.md#tk-x64-exec-loaded-001). Use its
original image identity, position, words, saved vector and ordered
payloads. Round the entry down and the exclusive end of the last
payload up to 4096-byte boundaries. This describes the initial
contents only. A larger reservation may include pages below the
entry that require separate initialization and growth checks.

Require the matching lifetime and successor generation, a page in
this interval and a complete zeroed backing list. Place the
[word bytes](#tk-x64-elf-stack-words-001), then the saved vector
beginning immediately after the final word, then each addressed
payload. Copy only each intersection with this page. The caller
cannot choose replacement positions or bytes. Leave the leading
and trailing space, alignment gaps and any whole intervening pages
zero. An empty environment contributes no payload bytes.

The private owner must retain the page through the decision,
exclude other uses and keep it non-executable. A candidate is a
list of expected bytes. Its presence cannot establish installation,
contents of live storage, approval or permission to expose the stack.

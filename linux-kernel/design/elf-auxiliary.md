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

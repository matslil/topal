# Caller-owned exec environments and stack payloads

Status: systems-feature direction adopted under the standing authorization;
implemented and physically qualified (`TK-DEC-245`); see the
[qualification report](../step-4-runtime-environments.md).

## Purpose and ownership

Exec must transport the caller's environment rather than recognize four chosen
strings. This refinement retains checked owned byte aggregates for argv and
envp independently of executable identity. Argument zero is caller data; it
must not grant execution authority or be required to equal the pathname.
The selected executable remains the separately qualified immutable object.

The initial adapter keeps one through eight arguments and 256 aggregate argument
bytes, and admits zero through sixteen environment entries occupying at most
1024 bytes including terminators. Null envp is an empty environment. Duplicate
keys, empty strings and arbitrary byte contents are transported without kernel
interpretation, sorting or key/payload comparison. A later binding may raise
these resource bounds with its own backing and qualification. Null/empty argv
normalization, general executable selection and unbounded ARG_MAX coverage
remain separately tracked; this profile does not claim all exec inputs.

Every vector qword and string byte must pass checked live readable-user
validation before access. A count overflow is detected at the first additional
nonnull vector entry without reading that entry's string. Aggregate exhaustion
returns `E2BIG`; bad input returns `EFAULT`. Failed requests preserve image,
descriptors, shared offsets, cwd, signal state and prepared identity, and erase
the entire private aggregate. No old user pointer survives the copy.

## Replacement stack

The fresh image receives argc, argv, envp and complete native auxiliary vectors
derived from owned lengths and offsets. Each pointer names this image's storage.
Both vector terminators and the full `AT_NULL` pair are explicit. `AT_EXECFN`
names the admitted execution pathname independently of argv[0]. Platform and
random payloads belong to the new image and use its actual auxiliary identity.

All argument/environment/execution-name/platform/random bytes shall be disjoint
from the vector area and ordinary stack-growth region. In the initial x86-64
binding they lie above the entry stack pointer, so downward growth cannot
overwrite startup strings. The fixed bounded x86-64
binding may use a new aligned entry and reserved maximum vector/payload areas
inside the existing two-page stack, while retaining a declared free stack
prefix. This changes placement, not source semantics or the public ownership
model. Kernel calls and staging still use the private kernel stack.

The snapshot's unused interval below its rollback-stack copy can hold the
larger aggregate without new native allocation. Its exact offset/size is private;
construction must prove separation from pristine image bytes and rollback data.
The whole aggregate is consumed and verified zero before image entry. Terminal
reclamation keeps complete snapshot/stack erasure. Startup providers must use
the actual generation's stack/auxiliary identity rather than a prior fixed
environment or payload address.

## Qualification and review

The clean executed corpus must cover null/empty/multiple environments, repeated
keys and empty entries, maximum entry/byte boundaries, inaccessible vector and
string prefixes, checked overflow and a nonnull seventeenth pointer whose
string must not be read. It must retry successfully after failures, verify exact
transported bytes and pointers, separate executable name from arbitrary argv[0],
prove payloads survive deliberate writes below initial RSP, and complete normal
nonzero-status reclamation. Exec failure must preserve inherited process state.

External cases shall change cwd or export variables before exec and observe
the resulting environment/cwd through ordinary applications. Existing argument,
file/directory, clock, signal, identity and rollback cases remain regressions.
No application name, environment key or output comparison may implement the
service. The harness alone compares expected observations.

Risk is high because untrusted variable aggregates and stack placement cross
image destruction. Review must check complete copies before commit, resource
limits/error order, offset arithmetic, vector/payload separation, downward stack
growth, generation identity and staging erasure. Portable meaning stays owned
argument/environment bytes and image lifetimes. X86-64, AArch64 and RISC-V use
their own vector widths, stack alignment/layout and entry adapters. No
core-language change or native-pointer escape is introduced.

Stack direction is a binding property: AArch64 and RISC-V also grow downward;
Linux PA-RISC selects `STACK_GROWSUP` in its pinned architecture Kconfig. A
future upward-growing binding must place payloads outside its own growth region
rather than inherit x86 address ordering or a register named RSP. The portable
contract is payload isolation, not that register name or one address order.

Primary reference is pinned Linux `fs/exec.c` (vector counting, copied strings,
exec failure/commit ordering) and x86 ELF startup. Existing bounded argument
and exec-lifetime rules remain the predecessor contract for this refinement.

## TK-LINUX-EXEC-VECTORS-001

TK-DEC-370 moves the copy decision in TK-DEC-245 into a portable
operation over immutable observations. It follows the [environment
rule](../../spec/systems-profile.md#topal-systems-static-process-exec-environment-001--caller-owned-environment-bytes)
and retains the [earlier argument bounds and failures](../../spec/systems-profile.md#topal-systems-static-process-exec-arguments-001--runtime-exec-argument-transfer).
The environment refinement replaces the earlier fixed strings and
pathname comparison for argument zero. See [LK-X64-EXEC-001](../knowledge/x86_64/abi-and-entry.md#lk-x64-exec-001--argument-and-environment-vectors)
for the remaining Linux compatibility limits.

A vector is null or has a sequence of non-null slots and an observation
of the next slot. Each non-null slot has a byte prefix and an observation
of the next byte. At either boundary the observation distinguishes
a terminator, an inaccessible input and a missing report. A missing
report supplies no application error or commit candidate. Empty strings
consume a byte and a slot. Null and empty environments produce the same
owned empty aggregate.

Check the argument vector first. For each non-null slot, check the
remaining count before considering the string. Reserve space for its
terminator before accepting any bytes. At a full count, a reported null
slot still succeeds, an inaccessible slot still faults and another
non-null slot is already too many. Only a complete pair of vectors can
return offsets, lengths including terminators and copied bytes. Failure
returns no prefix. Retrying starts with the original owner.

No address, access right or executable identity comes from a byte
sequence. A native binding must still check access before obtaining
each observation. Supplying an unavailable string in a data test can
check decision order. It cannot prove the binding skipped a memory read.
The owner retains responsibility for staging erasure, preserving the
old image on failure and deriving fresh storage on success.

## TK-LINUX-EXEC-NAME-001

TK-DEC-388 joins the [bounded argument rule](../../spec/systems-profile.md#topal-systems-static-process-exec-arguments-001--runtime-exec-argument-transfer)
to the [boot namespace](source-namespace.md#tk-vfs-namespace-001).
The Linux boot binding supplies one spelling derived from its component
names and a 256-byte search bound. Reuse the VFS copy decision. A
present prefix ends at the first unreadable byte unless the terminator
or bound was reached first. An absent prefix means no copy observation.
A null pathname supplies a known unreadable first byte.

| Observation | Outcome before vector copy |
| --- | --- |
| Missing observation or nonbyte before termination | Withhold the result |
| End of readable input before termination and before the bound | `EFAULT` |
| No terminator within the bound | `ENAMETOOLONG` |
| Terminated empty or different name, including an alternate spelling | `ENOENT` |
| Exact name but no matching local file in the retained tree | Withhold the result |
| Exact name and local regular file | Return its object, size and copied bytes for the image check |

The exact spelling is a limit of this profile. [Linux](../knowledge/x86_64/abi-and-entry.md#lk-x64-exec-002--executable-pathname)
resolves a wider set of names. The namespace comparison grants no
permission to execute a file.

## TK-X64-EXEC-REQUEST-001

TK-DEC-389 selects the native operation and requires the [running
image](repeated-static-exec.md#tk-vfs-process-image-001). Accept a
single name outcome for that observation. Check the selected file and
length against the retained executable and the reported name against
the boot binding before [copying the vectors](#tk-linux-exec-vectors-001).
A missing or inconsistent report cannot supply an application error
or a replacement proposal. A confirmed name error precedes vector
errors. In either error case retain the current image and slots.

On success keep the copied name independent of the argument strings
for [the startup payload](../../spec/systems-profile.md#topal-systems-static-process-exec-payload-001--startup-payload-isolation).
The x86-64 binding supplies its own relative offset and sixteen-byte
reservation. Include the terminator and zero fill the remainder. Other
targets choose their own layout. Carry the complete running identity
into descriptor preparation even when the file is unchanged. Check
it again there. Only the serialized owner can confirm admission,
backing, erasure and commit. Keep these obligations open until exercised
by the live binding.

## TK-X64-EXEC-AUXILIARY-001

TK-DEC-390 completes the data layout after [name and vector
selection](#tk-x64-exec-request-001) for the retained static file.
The [Linux interface](../knowledge/x86_64/abi-and-entry.md#lk-x64-auxv-001--elf-startup-information)
and [payload rule](../../spec/systems-profile.md#topal-systems-static-process-exec-payload-001--startup-payload-isolation)
govern the result.

Keep the provider's [nineteen pairs](../../src/topal-compiler/src/systems_exec_environment.rs),
including `AT_NULL` with value zero. Derive their extent from the
actual list. Retain the [program headers](bounded-static-elf-auxv-program-headers.md#exact-x86-64-realization)
and [machine feature masks](bounded-static-elf-auxv-hwcap.md#exact-x86-64-realization)
of this profile. Use the same entry-relative reservations for
arguments, environment, platform, random bytes and execution name
in both the vector calculation and the final record. Keep the
[platform string](bounded-static-elf-auxv-platform.md#exact-x86-64-realization)
separate from the execution name. Pointer values here are numerical
ABI data. They grant no memory access.

During construction, keep argc unchanged, leave both terminating
zeros in place and convert only string offsets to target values.
The auxiliary vector begins immediately after the second terminator.
Every pair and payload must fit its reservation. Leave the actual
transfer, backing checks, padding outside payloads and erasure to
the provider. A different target supplies its own ABI and layout.

## TK-VFS-EXEC-STARTUP-001

TK-DEC-391 binds the completed copy to the [accepted transition](repeated-static-exec.md#tk-vfs-process-image-001).
Only the starting state observes the consumed identity and its successor
together. The consumed identity establishes which request the serialized
owner retained. It can no longer serve an executable lookup. Require
the same process lifetime and new generation on a complete sixteen-byte
random data observation. Preserve all byte values, including zero.
The source checks association and shape. Only the random provider can
establish freshness and quality.

Publish the argument words, auxiliary pairs and all five payloads as
one record for that successor. Missing or inconsistent evidence supplies
no record. Never use an older name, arguments or random bytes to complete
a partial report. Keep one outstanding request per serialized owner.
A complete record alone cannot certify installation. Confirmation and
terminal failure still follow the existing startup rules.

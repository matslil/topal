# Private returned-invocation content

`TK-DEC-306` refines [returned-provider admission](returned-provider-phase.md)
and [record adoption](returned-phase-adoption.md) under standing systems-only
authorization. This is a private provider ABI, with no source-language operation
or core-language change. Initializing these fields does not activate admission.

## Portable contract and architecture mapping

A returned phase belongs to one actual provider invocation in the retained
image/boot/domain instance. Its record identifies the provider, private producer
controller, caller return boundary, complete outgoing-argument retirement,
retired stack position, admitted translation root, retained privileged stack
resource and native result. Those fields describe already-owned resources;
their values do not manufacture ownership, an invocation or a readable view.

The architecture provider supplies the native calling convention, success
representation, control/root realization and argument-retirement boundary. For
x86-64 the selected process entry has nineteen arguments, including thirteen
stack words (104 bytes). Its retained adapter stack supplies the privileged
resource. A future AArch64 or RISC-V provider must bind its own register/stack
arguments, return convention and translation controls; it must not inherit the
x86 offsets or frame size. The portable transitions are unchanged.

## Private x86-64 suffix ABI version 1

The existing 256-byte allocation and adoption header words 0 through 19 remain
unchanged. In the explicit content-initialization selection only, words 20
through 31 cease to be reserved after adoption and the complete content-view
checks. Earlier profiles retain their zero suffix and original image bytes.

| Word | Meaning | Initial value |
| --- | --- | --- |
| 20 | content publication/version: 0 absent, maximum u64 initializing, 1 version 1 | 1 after release publication |
| 21 | invocation phase | 0 inactive |
| 22 | invocation sequence in this retained instance | 0, no invocation issued |
| 23 | actual selected process-provider entry | linked function address |
| 24 | actual private producer controller | linked bootstrap storage plus 512 |
| 25 | exact caller return boundary of the invocation | 0 |
| 26 | complete selected outgoing stack-argument extent | 104 bytes |
| 27 | caller SP after complete argument retirement | 0 |
| 28 | root bound to this returned invocation | 0 |
| 29 | retained privileged stack resource start | actual adapter contract start |
| 30 | retained privileged stack resource end, exclusive | actual adapter contract end |
| 31 | native returned result | 0 |

Phase codes are 0 inactive, 1 in-provider, 2 native-returned, 3 result-admitted,
4 active, 5 expired and 6 selected. They are private record encodings; the
portable model's enum representation is not a serialization ABI. A future begin
writer must issue a positive strictly increasing, nonwrapping invocation number.
Callbacks must bind that exact invocation and caller boundary. An expired or
selected invocation cannot reopen. There is no epoch renewal or record reset.

## Initialization and permitted writers

Only the explicitly selected initial constructor initializes version 1. It runs
immediately after successful adoption, before descriptor adoption, secondary
startup or any process call. Independently repeat the original current controls,
complete record/boot/domain views, RAM, mutable role, reservation and owned-stack
checks before consulting any record word. Also establish the complete 416-byte
controller view inside its actual 65536-byte image allocation, and the complete
retained adapter stack view and RAM coverage. The constructor's retained initial
entry supplies the same table/memory-attribute provenance as adoption; this
does not qualify any later-root lookup.

Require the exact complete adoption header and all twelve suffix words zero.
Require all 52 controller words still zero at this pre-process boundary. Claim
word 20 once from 0 to maximum u64, write/read back words 21 through 31, then
release-publish version 1 and acquire-check it. Words 0 through 19 never change.
Failure uses the existing local observation/park route, without shared abort,
reason, acknowledgment, reset, reclamation or retry.

This stage implements only that one-shot initialization writer. It emits no
invocation-begin, native-return, result-admission, frame-retirement, expiration or
terminal-selection writer. The controller address and stack geometry remain
descriptive until bound to actual retained ownership and the invocation.

Future writers have separate obligations: the compiler must establish begin
before provider entry, distinguish actual native return and result admission,
open only after full frame retirement, and expire before another provider,
entry/translation, owner-release or unknown effect, including its failure edge.
Every reader/writer must establish its current view independently before reading
publication/phase state. Exact writer activation and all four returned-phase
native cases remain required; these initial values grant no returned purpose.

## Qualification

Use a distinct constructor role, selection and schema. Old inspectors must not
silently admit its additional producer imports. Bind the actual linked provider,
controller allocation and retained stack resource, and independently decode the
caller's checked result and 104-byte unwind. Native observation must distinguish
before lookup, after complete view checks and after publication, then verify
the header and inactive initialized suffix through ordinary exec/exit and full
retained-bank retirement. Keep static construction, native execution and altered
saved records separate. Preserve the preceding Healthy image bytes and existing
4096-byte runtime/8192-byte constructor limits. Public initialization and full
Linux/DTS/distribution/container/VM-host qualification remain unfinished.

Risk is high: premature publication, a wrong controller reference or unsafe
lookup could grant stale privileged admission. Review authority/phase,
whole-resource ownership, architecture/ABI, exact writers and independent
observation before any native activation.

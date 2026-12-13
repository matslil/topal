# Step 4 increment: reusable prepared-process observations

Prepared processes can now query PID, TID, parent PID and system information
repeatedly after startup. Queries observe retained process/artifact facts
without advancing a shell-specific sequence. An unmodified replacement BusyBox
shell can print its PID, change cwd, run several builtins and exec another
program or exit with a nonzero status. BusyBox `uname` observes the guest view.

Systems decision `TK-DEC-247` and rules
`TOPAL-SYSTEMS-STATIC-PROCESS-IDENTITY-001` and
`TOPAL-SYSTEMS-STATIC-PROCESS-UNAME-001` define this increment. Artifact `/224`,
root `/213`, provider `/214`, provider object `/206`, boot `/124` and gate `/224`
identify it. Core-language meaning is unchanged. Step 4 distribution boot,
Docker/Podman and VM hosting remain open.

## Authority, copying and lifetime

The private process table imports the prepared PID-one/single-thread view at
header offset 56. PID and TID observe one; parent PID observes zero. This is
the existing prepared process identity, retained across exec independently of
user memory. Queries ignore unused argument registers and preserve all
non-result registers, startup phase, descriptors/positions, cwd, signals and
image state. Terminal release erases the whole table, including this witness.

Native uname uses the same immutable guest record as the predecessor adapter:
six ordered 65-byte fields for `Linux`, `topal`, `7.2.9-topal`, `#1 Topal`,
`x86_64` and `(none)`, including complete zero padding. The adapter checks all
390 destination bytes against current writable mappings before copying. A
null, overflowing, unmapped, read-only or cross-guard destination returns
`EFAULT` without output. Success returns zero. Immutable source data needs no
copied user-input staging; native candidate registers are not retained after
return. Host uname values and application names do not select the record.

The original first-image preparation keeps its predecessor adapter. Shared
queries take over after the process table exists and qualified startup has
completed. Broader process identity, PID/UTS namespaces, mutable hostname/domain
and partial fault-copy semantics remain outside this qualification.

## Executed qualification

Rust and Python independently encode a clean query witness into the user
image. It runs before the first replacement and after each of the three
maximum-environment replacements. It repeats/reorders PID, TID and parent
queries with junk unused arguments; compares every uname byte; publishes at
different destinations including one ending exactly at the mapping boundary;
and checks null, overflowing, missing, read-only and one-byte-overrun buffers.
A canary proves rejected copies do not modify the accessible suffix. User-owned
scratch preserves upper-stack startup payloads around deliberate boundary
writes, then is cleared. Later file/signal/cwd/rollback witnesses still pass.

Four external cases extend the standard corpus:

| Case | Observation | Final status | Exec commits |
| --- | --- | --- | --- |
| `replacement-shell-pid` | `1\n`, followed by exec of `true` | 0 | 2 |
| `replacement-shell-cwd` | `1\n/bin\n` across another exec | 0 | 2 |
| `replacement-shell-script` | `one\n/\n/bin\n` from successive builtins | 7 | 1 |
| `uname-kernel` | `Linux 7.2.9-topal x86_64\n` | 0 | 1 |

The full matrix has three clean variants, twenty-two standard external cases
and five RTC cases. All use linked kernel SHA-256
`13720a9dad86cb2586eb4847d252ad651510fd289c614869008fa275aa9148bb`.
The controlled completed-deadline notification regression also runs on that
combined kernel, with its predecessor rejection retained separately.
Full bounded Cargo workspace tests, including 196 compiler tests, thirteen lab
contract tests, formatting, whitespace, document links and the 236-rule
inventory all pass. Evidence binds each executed input,
raw serial transcript, actual status, replacement count and complete rollback,
including a still-running QEMU and final serial quiescence.

## Risk review and remaining work

Risk is high because identity authority and user-copy boundaries affect
compatibility and isolation. Review checks imported private identity, unchanged
process state and phase, native register preservation, complete writable
extent validation, exact immutable record provenance, upper-stack fixture
preservation, exec retention and table erasure. Independent fixture encoders
and unmodified application/shell executions supplement self-review. Human PR
review and merge remain required.

Portable meaning is retained process/system views; native selectors, record
layout and copy mechanics remain target-owned. The
[design](design/reusable-process-observations.md) keeps broader namespaces and
process creation separate. General exec selection and mappings, dynamic ELF,
fork/wait, writable filesystems, networking, distribution boot, containers and
VM-host compatibility remain required work in the initial plan.

## Checking the sealed guest view

The execution report above describes the earlier TK-DEC-247 revision.
[TK-DEC-367](design/reusable-process-observations.md#tk-x64-utsname-001)
checks the current source and hosted values independently. It leaves
the [saved boot mismatch](step-4-status.md#diagnostic-handoff) open.

* The [guest handler](kernel/arch/x86_64/toolchain-gate.t) selects Linux,
  topal, 7.2.9-topal, #1 Topal, x86_64 and (none). The
  [source checker](../src/topal-language/src/systems.rs), [model validator](../src/topal-semantics/src/systems_model_program.rs),
  [root validator](../src/topal-compiler/src/systems_artifact_root_object.rs)
  and [compiler encoder](../src/topal-compiler/src/systems_utsname.rs)
  now use the same [sealed profile](../src/topal-semantics/src/systems_user.rs).
  Both compiler data consumers use that encoder. The record size is
  checked against the semantic extent at compile time. The executed
  observation fixture retains independent expected bytes.
* Three compiler tests checked the six absolute offsets and all remaining
  zero bytes, the 64-byte limit with a multibyte string, embedded zeros
  and a changed value at each source and model field. Three adjacent
  console tests passed. These checks use the source analyzer and pure
  encoder. No guest artifact was generated. The hosted tools rebuilt,
  formatting and Rust file sizes passed and Clippy completed with existing
  warnings. Three initial conversion warnings in the new module were
  resolved by using checked layout constants and widening conversions.
* The [Topal adapter](kernel/arch/x86_64/linux/utsname.t) and
  [five hosted cases](tools/device-tree/README.md#check-guest-identity-as-data)
  use fixed values only. The interpreter, O0 and O2 agreed with an
  independent six-string fixture. The tests include repeated records,
  malformed fields, missing and out-of-range observations, 389 and
  390 bytes of capacity, and receipts with one changed padding byte
  at offset 64 or 389. Only a matching complete receipt reports zero.
  The caller must retain the selected view and capacity for that request.
* The first comparison with the actual [V6 selector](kernel/arch/x86_64/policy/static-linux-dispatch-v6.t)
  stopped in the interpreter at `E-UNSUPPORTED-LIBRARY` for `support`.
  The [directory loader](../src/topal-interpreter/src/main.rs) and
  [library admission](../src/topal-language/src/source/execution.rs)
  did not provide this source dependency at that point. No compiler ran in that
  comparison. A separate hosted compiler case explicitly selected all
  three modules and checked their input hashes. Both profiles chose
  `KernelIdentity` for each 63 and withheld the record for 39, 110,
  186 and 62. The [follow-up](#following-the-selector-through-its-dependencies)
  checks the same expectation in both interpreter modes.
* [Mock checks](tools/device-tree/README.md#check-when-the-comparison-stops)
  exposed two attempted builds when the first record was absent.
  The runner now propagates that failure immediately. Five mock cases,
  the adjacent directory record and three stat delivery cases passed.
  All hosted comparisons ran under the 512 MiB wrapper limit.

Self-review treated identity provenance and complete publication as
high risk. The profile admits the same six fields, the native extent
checks remain in place and the source comparison has no transfer
authority. The hosted Topal function is separate from the compiler
encoder. Linking this source path into the guest, checking live
permissions, native delivery, exec retention and erasure on this
revision remain unverified.

### Following the selector through its dependencies

The [selector comparison](tools/device-tree/README.md#check-guest-identity-as-data)
now reaches `KernelIdentity` using three unmodified modules. All inputs
are fixed values. Neither the host identity nor a guest operation supplies
the expected record.

The original `E-UNSUPPORTED-LIBRARY` led to three smaller checks.

1. Under `TOPAL-SYN-LIBRARY-001` and `TOPAL-INTP-SUBSET-244`, the
   [shared loader](../src/topal-language/src/modules/resolver.rs) follows
   declared v0.1 dependencies in the configured library root. A nested
   arithmetic function can use its helper without exporting that helper
   to the caller. Missing and cyclic dependencies stop the comparison.
2. A qualified call initially looked up the argument in the selected
   module. The interpreter now evaluates it once in the caller and
   selects the overload in the named scope. Two different functions
   called `add` had also been mistaken for a recursive cycle. The
   selected declaration identifies an active call. Real cycles still
   require proof under `TOPAL-FUNCTION-RECURSION-OVERLOAD-IDENTITY-001`.
3. The next comparison stopped at `E-UNBOUND-NAME` for `KernelIdentity`.
   The returned enum now retains its declaration for matching, direct
   classifier checks and equality. This keeps private names out of the
   caller. Separately declared enums with identical labels remain
   distinct under `TOPAL-TYPE-ENUM-001` and `TOPAL-DECISION-ENUM-001`.

The [interpreter tests](../src/topal-interpreter/src/library_tests.rs)
include a shared dependency, a private helper, a trace counting argument
evaluation and decisions with explicit returns. Ten service tests, 19
shared-language tests, 17 CLI cases and the standard-library ordering
test passed. These checks cover one resolved graph at a time. They do
not establish identity across independently loaded graphs.

The directory application and standalone file agreed with both hosted
compiler profiles on two selections of 63, four other numbers and the
two helper results. The [comparison runner](tools/device-tree/published_directory.py)
requires a fresh application directory and checks the compiler record
before each compiled run. Seven mock checks, six identity cases, a
directory record and three stat cases passed with the 512 MiB limit.
The compiler builds used the previously approved bounded budget.

This closes the hosted selection gap for `TK-DEC-367`. The paused
diagnostic, current guest boot, live delivery, retention and erasure
remain outside this evidence.

## Observing the current process

[TK-DEC-368](design/reusable-process-observations.md#tk-linux-process-observation-001)
separates the retained PID from the [creation cursor](kernel/policy/structured-process-identity.t).
The [portable projection](kernel/policy/process-observations.t) accepts
only consistent observations of the initial process or its current child.
The [x86-64 adapter](kernel/arch/x86_64/linux/process-query.t) checks
the register word and passes the low 32 bits to the existing V6 policy.
It selects a field by operation name. A missing identity, another operation
and an invalid word give three distinct outcomes with no numeric result.

The [six hosted cases](tools/device-tree/README.md#check-process-identity-on-fixed-snapshots)
passed in the directory and file interpreters and in both compiled profiles.
The inputs come from literals, with no host process inspection.

* Repeated and reordered selections preserved `(1, 1, 0)` for the
  parent with and without a parked child. The active child gave
  `(42, 42, 1)`. Missing, stale and out-of-range observations gave no ID.
* The allocator returned 2147483647 at the boundary, with successor
  two. A query for that successor against the still-selected boundary
  child yielded no value. A separate snapshot with child two yielded
  `(2, 2, 1)`. Creation counts reached both 2³² and 2⁶⁴ − 1 without
  truncation. No further call used the exhausted history.
* The [three names](knowledge/x86_64/abi-and-entry.md#lk-x64-process-id-001--process-thread-and-parent-observations)
  were checked separately, since equal process and thread numbers can
  hide a swapped selector. Only in-range words lost their upper bits.
  An unrelated selection remained unrelated even with a missing snapshot.

During development, a test binding named `first` selected the collection
operation. After renaming it, the hosted compiler rejected an inferred
`Int` record where the allocator requires `Nat` fields. The final caller
constructs the declared nested record explicitly. It preserves the
original allocator and both support modules.

The [shared operation data](../src/topal-compiler/src/systems_observation_dispatch.rs)
supplies all six [compiler tables](../src/topal-compiler/src/systems_dispatch_choices.rs)
and the [provider dispatch](../src/topal-compiler/src/systems_process_observations.rs).
The four codes describe bridge outputs. The provider still receives
the selected operation. Three compiler tests checked unique bindings,
the complete nominal vocabulary and cross-version rejection. A direct
source comparison with `7041fe2c858d` confirmed the same table contents,
order and service destinations. This comparison cannot establish native
image size or generated bytes.

Self-review treated identity provenance and routing as high risk.
The new Topal code is hosted and separate from the live owner. The
checks leave witness import, scheduling, register preservation, exec
retention, erasure, guest linking and current VM execution open.

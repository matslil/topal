# Reproducible x86-64 Linux reference VM

The [qualification archives](../../../README.md#qualification-artifacts)
for older runs are external inputs. A text manifest alone cannot
establish a fresh boot or replace missing compressed evidence.

This lab is the Step 3 control environment for the Topal kernel project. It
boots one pinned QEMU board in two ways:

1. the Debian cloud image's distribution kernel, to prove that the image and
   provisioning are independently usable; and
2. the project's exact Linux 7.2.9 reference `bzImage`, supplied with QEMU's
   direct Linux boot interface, to establish the replacement-kernel path.

Both boots use the same writable root disk, firmware, CPU model, memory size,
PCI topology, ACPI tables, serial console, and network configuration. The
[machine manifest](manifest.json) is authoritative for the lab profile. The
[recorded evidence](results/verification.json) contains the observed board,
kernel, userspace, Docker, and Podman results.

For a failed check, [diagnose the affected stage](debugging.md) using the
recorded evidence, a focused test or the corresponding guest workload.

## Host prerequisites

The recorded run used QEMU 10.2.2, SeaBIOS 1.17.0, GCC 16.2.1, binutils
2.46.1, GNU Make 4.4.1, Python 3.14.7, `genisoimage` 1.1.11, OpenSSH, and the
repository's `scripts/run_bounded.py`. Exact identifying strings and firmware
hashes are in the manifest. The lab rejects a different QEMU version or
firmware digest. The expected reference configuration and `bzImage` hashes
also make a toolchain-induced build difference fail closed.

Generated state lives below `linux-kernel/.cache/qemu-x86_64` and
`linux-kernel/build/x86_64`; neither is versioned. The Debian and Linux
downloads are verified before every operation. The writable 12 GiB qcow2 is an
overlay, so the downloaded Debian image remains unchanged.

## Reproduce the lab

From the repository root:

```console
python3 linux-kernel/labs/qemu/x86_64/vm.py fetch
python3 linux-kernel/labs/qemu/x86_64/vm.py prepare --reset
scripts/run_bounded.py -- python3 linux-kernel/labs/qemu/x86_64/vm.py \
  configure-kernel
scripts/run_bounded.py -- python3 linux-kernel/labs/qemu/x86_64/vm.py \
  build-kernel
scripts/run_bounded.py -- python3 linux-kernel/labs/qemu/x86_64/vm.py \
  verify-all --write-evidence
```

The first provisioning boot downloads packages from the timestamped Debian
snapshot and can take several minutes under TCG. `verify-all` waits for that
operation, then runs the two boot profiles serially. To record the profiles in
separate invocations, use `verify --boot distro --write-evidence` followed by
`verify --boot reference --write-evidence`.

Regenerating the committed kernel configuration is an explicit review action:

```console
scripts/run_bounded.py -- python3 linux-kernel/labs/qemu/x86_64/vm.py \
  configure-kernel --write-config
```

Update the configuration and expected artifact hashes in the manifest in the
same reviewed change. A normal build does not modify the committed
configuration.

## Interactive prompts

Run either boot with a serial terminal:

```console
scripts/run_bounded.py -- python3 linux-kernel/labs/qemu/x86_64/vm.py \
  run --boot distro
scripts/run_bounded.py -- python3 linux-kernel/labs/qemu/x86_64/vm.py \
  run --boot reference
```

The disposable serial-console account is `topal` with password `topal`.
Password authentication over SSH is disabled. The only host-forwarded port is
localhost TCP 2222, and the generated SSH private key remains in ignored lab
state:

```console
ssh -i linux-kernel/.cache/qemu-x86_64/state/id_ed25519 \
  -p 2222 topal@127.0.0.1
```

## What the smoke test proves

The ordinary guest shell checks a dynamic glibc executable, files, processes,
`/proc`, `/sys`, device nodes, cgroup filesystems, and all namespace kinds.
Provisioning imports the installed static BusyBox into separate Docker and
Podman stores without relying on an external container registry. Each runtime
then starts a rootful, network-disabled container and exercises `/proc` from
inside it.

The evidence additionally records ACPI table hashes, PCI functions, the
firmware memory map, interrupt routing, clocksource, consoles, block topology,
kernel command line, package versions, and runtime versions. Matching ACPI and
PCI observations across the two boots guard against accidentally comparing
different virtual boards.

This is a Step 3 smoke profile, not container qualification. Rootless
operation, container networking, storage drivers beyond this local import,
security-policy combinations, and exhaustive OCI behavior remain under
`TK-DEC-014` and the later container gate.

## Replacement-kernel seam

The `reference` boot passes a Linux-protocol `bzImage` and command line to the
pinned SeaBIOS/QEMU board while retaining the same root disk and devices. Step
4 can replace that kernel path with the Topal-produced x86-64 boot artifact;
the userspace image, machine contract, and verification commands do not need
to change. This choice does not require a Topal source-assembly escape hatch:
the approved systems profile still requires the compiler backend to emit the
typed entry and machine support.

## Topal toolchain gate

Step 4 now exercises the initial Topal kernel image on the same pinned QEMU,
SeaBIOS, machine, CPU, memory, topology, UUID, RTC, and serial-console profile.
The focused gate intentionally attaches no root disk or network device because
this kernel increment tests boot-memory handoff validation, privileged entry,
console output, a resumable debug-break exception, checked kernel-owned-memory
use, one completed local-notification interrupt, two HPET-backed monotonic-clock
observations, and deadline-driven preemption and later restoration of one
kernel context, followed by one qualification-only ring-3 syscall sequence
covering `getpid`, `uname`, zero-duration `nanosleep`, and `exit_group` before
the nonreturning fatal path. It does not boot a general userspace or attach its
reference root disk.

From the repository root:

```console
scripts/run_bounded.py -- python3 \
  linux-kernel/labs/qemu/x86_64/topal_gate.py --write-evidence
python3 -m unittest \
  linux-kernel/labs/qemu/x86_64/test_topal_gate.py -v
```

Complete machine-proof archives can reference the pinned external BusyBox ELF
and generated initramfs blobs through the ignored external cache. Before
running publication contracts on a checkout without that cache, use the
[archive hydration command](../../../tools/archive-publication/README.md) with
the exact pinned BusyBox input. Every indexed artifact is reconstructed and
checked against its original digest; missing dependencies are not skipped.
The archive retains original producer records separately from publication
metadata, and keeps the external binary outside version control.

The first command first publishes the generated qualification image, derives a
structurally compatible fixture with distinct initialized data, and then
publishes the checked Topal source through the ordinary `topalc` systems target
using `--initial-user-image`. It passes that artifact and the exact published
user image to the packaging-only
`topal-kernel-toolchain-gate-builder`, and writes the Linux boot image into
ignored temporary state. The packager verifies the image against artifact
provenance instead of regenerating it. The harness then boots through QEMU's
direct Linux interface
and waits for the 90 ordered serial markers. The generated real-mode adapter
first collects the bounded SeaBIOS E820 continuation into the Linux zeropage;
the first marker is reachable only after the generated description validator
proves an allocatable page above the closed bootstrap reservation floor, the
provider's initial one-frame selector succeeds, and the root establishes and
releases its affine extent. The later `TOPAL_KERNEL_FRAME_EXTENT_OK` marker is
reachable only after the same provider proves that a complete static
three-frame extent lies in one E820 RAM run and the root releases it as a
whole. `TOPAL_KERNEL_STATIC_ELF_FRAME_EXTENT_OK` next proves that the exact
503-frame application extent also fits one qualified E820 RAM run and remains
one affine owner. `TOPAL_KERNEL_STATIC_ELF_MAPPING_RESOURCES_OK` then proves
that a separately owned metadata frame was selected outside that complete
payload interval while both owners remained live.
`TOPAL_KERNEL_STATIC_ELF_INITIAL_LEAVES_OK` proves that the provider consumed
that exact pair into one opaque inactive construction, cleared all 512 entries,
published and verified 503 adjacent present/user/writable/NX leaves backed by
the payload in ordinal order, and left the final nine entries absent. Source
then revokes all 512 entries, releases the returned metadata frame, reclaims
the payload, and releases that complete extent before continuing. Before that
revocation, `TOPAL_KERNEL_STATIC_ELF_PAYLOAD_ZEROED_OK` proves that the provider
revalidated the live leaves, wrote zero to all 2,060,288 payload bytes, read
back the complete extent, and verified the leaf table again. The construction
is not attached to an active address space and no ELF file bytes are copied in
this increment. The final context markers prove that the deadline interrupts
the worker in its sealed region, the handler returns to the exact dispatcher,
source runs the terminal and completion workers in the checked order, and
redispatch resumes then retires both suspended workers. The final user marker
is reachable only after a ring-3 probe receives PID one from Linux x86-64
`getpid`, completes and faults both output-direction `uname` and
input-direction zero-duration `nanosleep` transfers, issues `exit_group(0)`,
and restores the exact kernel continuation. The last marker additionally
requires the allocator-backed user code, stack, and leaf-table extent to have
its mappings revoked, its three relevant virtual locations invalidated, its
opaque address-space state reclaimed, its exact affine ownership returned, and
the extent released by source. Construction, user-context binding, revocation,
and reclaim are separate checked operations in the artifact trace. The
`TOPAL_KERNEL_USER_IMAGE_AUXV_RANDOM_OK` marker precedes user entry and is
reachable only after the first conditioned CRNG output has copied and verified
16 bytes in the enlarged initial stack, published native `AT_RANDOM`, wiped and
verified the complete 32-byte provider output, and refined the prepared address
space to its single-use entry-ready state. The ring-3 probe reads both random
qwords without constraining their values and validates the tag, pointer,
strings, terminator, and exact 336-byte stack extent. The later
`TOPAL_KERNEL_USER_GETRANDOM_OK` marker is reachable only after a second CRNG
extraction is reserved and bound with the live generator into the native Linux
x86-64 `getrandom` service. The ring-3 probe verifies zero length, unknown and
incompatible flags, a guard-crossing range, and one successful 16-byte copy
without advancing on a rejected call. The following
`TOPAL_KERNEL_USER_GETRANDOM_REPEATED_OK` marker additionally requires a fresh
ChaCha20 extraction and a second successful 16-byte copy. The following
`TOPAL_KERNEL_USER_GETRANDOM_FULL_OUTPUT_OK` marker requires another fresh
extraction, one successful complete 32-byte copy, and observation of all four
returned qwords without constraining their values. The following
`TOPAL_KERNEL_USER_GETRANDOM_SMALL_REQUEST_OK` marker requires a complete
256-byte request to be validated in full before extraction, split across eight
fresh 32-byte outputs, and returned only after its first and last qwords are
observable. Each output is wiped before its successor is produced, and the
service records one delivery for the complete request. The following
`TOPAL_KERNEL_USER_GETRANDOM_LARGE_REQUEST_OK` marker extends the same checked
policy to a 512-byte request and 16 fresh outputs in the signal-free profile.
All complete output objects are wiped after use; clean process teardown then
wipes and verifies the remaining generator key and service state. The
`TOPAL_KERNEL_FRAME_DISJOINT_OK` marker additionally requires the prepared
address space and one source-owned frame to coexist without overlap, followed
by release of that frame before user-context binding. The preceding
`TOPAL_KERNEL_USER_MAPPING_OK` marker requires the provider to map that frame
RW/NX at the sealed guard location, return distinct affine map, stored,
read-only protected, and verified refinements through two fresh sequential
generations and clear writable authority before verification. For the first
generation, the provider installs and verifies an exact opaque entry payload;
the second retains the fixed-byte data qualification. It then promotes the
first verified RO/NX mapping to role-specific RO/X code with target
invalidation and retains it while a separately allocated, disjoint frame is
mapped at the sealed data location. After content verification, the second
mapping is promoted through a distinct writable-data role from RO/NX to RW/NX
with target invalidation; execute authority remains absent. The intervening
`TOPAL_KERNEL_USER_IMAGE_READY` marker is emitted while both role owners still
coexist. The following `TOPAL_KERNEL_BOOT_RESOURCE_OK` marker proves that the
provider validated the complete deterministic CPIO resource supplied through
QEMU `-initrd` and kept its physical extent outside frame allocation. Both
mappings then remain resident while the existing sealed probe
begins at the constructed code mapping with an aligned sealed initial stack.
The constructed entry validates and consumes exact `argc`, `argv`, empty
environment, provider-consistent `AT_PAGESZ=4096`, `AT_ENTRY=0x604000` bound
to its own first instruction, `AT_EXECFN` aliased to `argv[0]`, terminating
zero-valued `AT_UID`/`AT_EUID`/`AT_GID`/`AT_EGID` root credentials,
resident `AT_PHDR`/`AT_PHENT`/`AT_PHNUM` facts, terminating auxiliary-vector,
and the shared string contents before
directly observing the initialized sentinel, proving the BSS byte starts at
zero, writing `0xa5` through the writable mapping, reading it back, and then
transferring to the existing syscall and fault-recovery probe. A mismatch
takes the payload's fail-closed trap instead. After its existing compatibility checks,
the probe transfers to a sealed continuation in the constructed mapping. That
continuation reserves a bounded buffer in the existing RW/NX user stack,
invokes Linux x86-64 `uname`, requires a complete transfer, validates the
returned `Linux` identity, and restores the stack. After output disposal it
stages a zero-duration native timespec in the same
stack, invokes `nanosleep` with no remainder candidate, requires complete
input transfer and a successful return, and restores the stack again. It then
constructs the 26-byte `TOPAL_KERNEL_USER_WRITE_OK` payload in another bounded
stack region and invokes Linux `write(1, candidate, 26)`. Dispatch admits a
caller-selected one-to-256-byte extent only when it is completely contained in
a known readable user mapping. It copies the complete extent to private kernel
staging before output, publishes the staged prefix through the checked Q35
serial provider, and returns the argument-derived byte count; the provider has
no embedded copy of the application payload and requires no baked call site.
The user validates that result and restores its stack, so the payload is
observable before the source-owned post-return witnesses. The harness connects
a pseudo-terminal to the same emulated serial device and injects `read` after
the boot-resource witness. The continuation next invokes
`read(0, candidate, 4)` into a bounded RW/NX stack region. Dispatch accepts a
caller-selected one-to-256-byte extent only when it lies completely within a
known writable user mapping. It polls until the exact requested count has been
received into private staging, then copies the complete prefix to user memory
under fault recovery and returns the argument-derived count. The provider
contains no expected input value or baked candidate/call-site equality oracle.
User mode validates the count and all four bytes before restoring its stack.
`TOPAL_KERNEL_USER_READ_OK` is the first source-owned post-return witness and
proves that path reached terminal completion.
The continuation then invokes Linux x86-64 `close(0)`, requires success, and
proves that the shared private descriptor state rejects a later `read(0, ...)`
and repeated `close(0)` with `-EBADF`. The rejected read occurs without user-
memory access or serial-input consumption. `TOPAL_KERNEL_USER_CLOSE_OK` is
reachable only after exact results return to ring 3; terminal teardown then
requires descriptors one and two to remain live, clears that bounded state,
and verifies it is empty before resuming the kernel continuation.
The same continuation first proves `dup(1)` returns `-EMFILE` while all three
slots are live. After closing zero it duplicates output into the lowest slot,
closes the original slot, restores it with `dup2(0, 1)`, and proves a read
through the output alias returns `-EBADF` without consuming input. It then
proves invalid-source `dup2` does not replace a closed destination, duplicates
the error description into zero, and closes that alias. The ordered
`TOPAL_KERNEL_USER_DUP_OK` witness and terminal identity checks establish
independent slot lifetime, preserved access mode, replacement ordering, and
complete mapping teardown.
The continuation also invokes Linux x86-64 `fcntl` to observe the output open
description's `O_WRONLY` mode, set and read back per-slot `FD_CLOEXEC`, and
reject an unsupported command. It proves `dup` leaves the source bit set but
clears the new slot, `dup2` clears the replaced destination bit, and a closed
slot returns `-EBADF` before command decoding. `TOPAL_KERNEL_USER_FCNTL_OK`
and terminal flag erasure establish the separation between descriptor flags
and shared open-description access modes.
The continuation additionally invokes Linux x86-64 `fstat` on standard output
and requires the complete native 144-byte `struct stat`: one shared console
object, character-device mode `0600`, root ownership, inode and link count one,
`ttyS0` device identity, 4 KiB preferred block size, and zero size, blocks,
timestamps, and padding. It then duplicates output into slot zero and proves
all eighteen qwords are identical before closing the alias. A final `fstat` on
that closed slot returns `-EBADF` before candidate access. Dispatch resolves the
description before pointer validation, admits only a complete overflow-free
writable mapping range, builds the whole layout in private staging, copies it
under fault recovery, and retains no user pointer. The ordered
`TOPAL_KERNEL_USER_FSTAT_OK` witness establishes this bounded native ABI path.
The continuation then issues `ioctl(TCGETS)` on input and output, validates the
complete native 36-byte raw `termios`, and proves both console descriptions
return identical attributes. An unsupported request on the live console
returns `-ENOTTY` without candidate access, while a later query on closed slot
zero returns `-EBADF` before request or pointer handling. The provider stages
all bytes privately, admits only a complete writable extent, copies under
fault recovery, and retains no user pointer. The ordered
`TOPAL_KERNEL_USER_TCGETS_OK` witness establishes terminal discovery without
claiming unimplemented canonical, echo, signal, or output-conversion behavior.
The continuation next invokes Linux x86-64 `ioctl(TIOCGWINSZ)` for input and
output into disjoint writable extents, validates both complete native
eight-byte layouts as zero-valued unspecified geometry, and thereby proves the
shared console value is identical. A later request on closed slot zero returns
`-EBADF` before request or pointer handling. The provider stages all four
unsigned 16-bit fields privately, admits only a complete writable extent,
copies under fault recovery, and retains no user pointer. The ordered
`TOPAL_KERNEL_USER_WINSIZE_OK` witness establishes truthful serial-console
geometry discovery without inventing host- or harness-dependent dimensions.
The continuation then invokes Linux x86-64 `lseek` on input and output with
`SEEK_CUR` and a nonzero offset, requiring exact `-ESPIPE` because the shared
console is a stream and owns no file position. Mode five on live output returns
`-EINVAL`; the same mode on closed slot zero later returns `-EBADF`, proving
descriptor lookup precedes mode classification. The ordered
`TOPAL_KERNEL_USER_LSEEK_OK` witness establishes non-seekability without
fabricating zero-position success or hidden per-description offset state.
The executable image now occupies one affine contiguous two-frame extent. Both
x86-64 leaves are copied and verified while RW/NX, made read-only before either
becomes executable, invalidated together after permission changes, and revoked
together before the original extent is returned. Entry is in the second page,
and `TOPAL_KERNEL_USER_IMAGE_MULTIPAGE_EXEC_OK` is emitted only after the
second-page terminal path returns to the exact kernel continuation.
The compiler additionally validates and derives a bounded static-ELF plan for
the pinned 503-page BusyBox shape, but deliberately rejects it as runtime-
selectable until its affine allocation and mapping lifecycle is implemented.
It now also derives all 503 ordered virtual-page/frame facts, whole-span zero
before four exact copies, and W^X-safe entry permissions with staged RELRO, while
granting no physical authority.
Consequently this planning refinement adds no marker and leaves all gate
artifacts and hashes unchanged.
The continuation then uses Linux x86-64 `brk` to query its runtime-ELF-derived
initial break, grow it by 16 bytes, write and read the first newly admitted
heap byte, shrink back to the initial break, and prove that an out-of-range
growth returns the unchanged prior break. The provider keeps current and
initial values in private process state, accepts calls from any finalized
executable continuation, and clears both values during data-role teardown.
Image construction zeroes the complete page tail from runtime `p_filesz`, so
bounded heap growth cannot reveal allocator residue. The continuation then
invokes the Linux x86-64 scalar identity family `getpid`, `gettid`, `getppid`,
`getuid`, `geteuid`, `getgid`, and `getegid`. It requires PID and TID one and
the single-process root namespace values zero, takes the same trap on any
mismatch, then uses `arch_prctl` to select an FS base in its writable data
mapping, read it back through a fault-contained writable stack word, disable it
with zero, and read back zero. The provider installs `IA32_FS_BASE`, retains no
user pointer, and clears private and physical state before data teardown. The
application also initializes a writable data word and registers it with
`set_tid_address`, requiring the TID-one result. Terminal dispatch zeros that
word under fault recovery and clears the private candidate before completing
the user lifecycle. It builds a native self-linked empty robust-list head on
its writable stack, registers it with exact length 24, and requires success.
Terminal dispatch copies all 24 bytes under fault recovery, proves the link is
self-referential and the pending pointer null, and clears that private
candidate before clear-child-TID processing. The application then queries the
initial stack resource limit through both Linux x86-64 `getrlimit` and
query-only `prlimit64`. Each call publishes the same 8 MiB soft limit and
infinite hard limit into a complete writable stack pair under fault recovery;
the application checks both complete results. It then replaces the initial
thread signal mask through Linux x86-64 `rt_sigprocmask`, proving the prior
empty word, removal of `SIGKILL` and `SIGSTOP`, query behavior, unblock
behavior, and the final empty word through fault-contained stack transfers.
It then issues
terminal `exit_group(0)` without returning to the provider probe. After the
exact kernel return,
`TOPAL_KERNEL_USER_IMAGE_ENTRY_OK` proves that entry path completed,
`TOPAL_KERNEL_USER_IMAGE_STACK_OK` proves initial-stack validation succeeded,
`TOPAL_KERNEL_USER_IMAGE_AUXV_OK` proves the provider-sealed base-page-size
entry was validated before `AT_NULL`,
`TOPAL_KERNEL_USER_IMAGE_AUXV_ENTRY_OK` proves the sealed executable-entry
fact matched the selected first instruction,
`TOPAL_KERNEL_USER_IMAGE_AUXV_EXECFN_OK` proves executable-name pointer identity
and shared in-block string validation,
`TOPAL_KERNEL_USER_IMAGE_AUXV_CREDENTIALS_OK` proves the coherent sealed root
credential fact group,
`TOPAL_KERNEL_USER_IMAGE_ELF_OK` proves the resident ELF64 header, three-entry
program-header table, selected entry, and initial PHDR facts agree,
`TOPAL_KERNEL_USER_IMAGE_EXTERNAL_OK` proves that the executable mapping was
populated from the validated external `init` member before W^X finalization,
`TOPAL_KERNEL_USER_IMAGE_EXTERNAL_COPY_OK` proves that the finalized mapping
was compared completely back to that same external payload without a second
provider-embedded executable identity,
`TOPAL_KERNEL_USER_IMAGE_RUNTIME_EXTENT_OK` proves executable copy and
post-protection comparison used the relationally validated runtime ELF extent
rather than a build-time unrolled byte count,
`TOPAL_KERNEL_USER_IMAGE_RUNTIME_ENTRY_OK` proves the initial instruction
pointer and `AT_ENTRY` were both taken from one ELF entry value validated
inside that executable extent rather than a provider-embedded runtime address,
`TOPAL_KERNEL_USER_IMAGE_RUNTIME_DATA_OK` proves initialized-data copying,
explicit BSS zeroing, and post-protection verification used the relationally
validated runtime ELF file and memory extents rather than fixed qword counts,
`TOPAL_KERNEL_USER_IMAGE_BSS_OK` proves initialized data was copied from the
same external ELF resource and the complete memory-only tail remained zero
after RO/NX publication,
`TOPAL_KERNEL_USER_IMAGE_DATA_OK` proves the data observation succeeded, and
`TOPAL_KERNEL_USER_IMAGE_WRITABLE_DATA_OK` proves the initialized user program
successfully changed and reread its BSS through the verified RW/NX data role,
and
`TOPAL_KERNEL_USER_IMAGE_COPY_TO_OK` proves the constructed output transfer,
`TOPAL_KERNEL_USER_IMAGE_COPY_FROM_OK` proves the constructed input transfer,
`TOPAL_KERNEL_USER_IMAGE_SYSCALL_OK` proves the bounded syscall succeeded, while
`TOPAL_KERNEL_USER_IMAGE_RETAINED` proves both role owners still
coexist before data-first and code-second revocation return their exact frames.
The private construction placements remain distinct from the probe's code,
stack, transfer candidates, and deliberate `0x602000` fault guard. The harness
proves QEMU is still running and the serial stream is quiescent in the fatal
halt before terminating it. The committed
[toolchain-gate evidence](results/topal-toolchain-gate.json) binds the source,
manifest, firmware, generated artifacts, external boot resource, provider,
QEMU identity, and observed serial bytes by digest.

The publication gate also creates a deterministic clean-room 2,024,544-byte
static ELF with the approved eleven program headers and 503-page plan, passes
it through `--static-user-image`, and verifies exact-byte `static-user.elf`
artifact and boot provenance. The deterministic initramfs contains `init`
followed by `static-user.elf`; the provider validates both archive records and
the static ELF metadata while excluding the complete resource from allocation.
This file is a clean ABI fixture. It is loaded and executed in the static-process
profile, including the rejected exec requests, maximum argument aggregate,
console bounds and nonzero status described in the
[reusable process qualification](../../../step-4-reusable-static-process-execution.md).

The external runtime corpus uses `--external-static-user-image PATH` with
`--process-workload true`, `false`, `echo`, `echo-changed`, `head-stdin`,
`head-alias`, `wc-stdin`, `dd-seek`, `head-file`, `head-normalized`, `wc-file`,
`ls-bin`, `pwd-bin`, `export-token`, `export-token-changed`, `exec-chain`,
`exec-chain-false`, `exec-chain-cwd`, `replacement-shell-pid`,
`replacement-shell-cwd`, `replacement-shell-script`, or `uname-kernel`. The harness sends
the selected final command over serial after the static entry marker; later
probe input is sent at its existing resource marker. `--write-evidence` records
the exact command, application output, observed status, linked kernel identity
and full rollback. All twenty-two external cases must use the same kernel executable.
The [file-description and signal qualification](../../../step-4-reusable-static-file-descriptions.md)
adds a clean executed boundary corpus, shared file offsets and immutable backing,
exec filtering, and retained native signal registration/mask semantics.

The [read-only namespace qualification](../../../step-4-reusable-readonly-namespace.md)
adds independent opens, component lookup, coherent metadata, native directory
records/cookies and cwd/exec inheritance. The declared semantic boundary cases
live in `namespace-cases.json`; Rust and Python encode that same data separately.

The [environment qualification](../../../step-4-runtime-environments.md) adds
caller-owned environment transport, independent argv-zero data and startup
payloads protected from stack growth. The clean fixture defaults to the maximum
sixteen entries and 1024 bytes. Run `topal_gate.py --clean-environment-mode empty`
or `--clean-environment-mode null` for the two empty-environment forms; add
`--write-evidence` to retain the corresponding result. These modes apply to the
clean fixture. External export cases observe two distinct values through the
pinned BusyBox `env` applet, and `pwd-bin` observes inherited cwd.

The [successive-exec qualification](../../../step-4-repeated-static-exec.md)
extends the maximum clean fixture to three replacements with inherited-resource
checks and failed retries on later generations. External chains use BusyBox
`env` to exec another image and finish with output, changed cwd or nonzero
status. Records retain `process_exec_commits` and the complete raw serial
transcript. Only the declared private commit markers are removed for exact
application-output comparison; their expected counts are checked separately.

The [deadline-entry correction](../../../step-4-deadline-entry-filter.md) uses
`deadline_gate.py --external-static-user-image PATH --write-evidence` to inject
a completed event's raw notification at suspended-worker resumption. It records
actual filter entry, exact saved-frame equality, restored test instrumentation
and full kernel rollback. An optional `--predecessor-artifact PATH` points to a
previous build's `artifact` directory and records its expected rejection of the
same injection separately. Run the harness through `scripts/run_bounded.py`.

The [process-observation qualification](../../../step-4-reusable-process-observations.md)
adds repeated PID/TID/parent queries and complete immutable guest uname records.
The clean fixture checks these before and after replacement, including full
record bytes, exact destination boundaries and rejected-copy canaries.
Replacement shell cases execute PID observations, builtin command sequences,
cwd changes, another exec and nonzero exit through ordinary application code.

Realtime calendar and representation cases use a separate harness:

```sh
rtk scripts/run_bounded.py -- env RUST_MIN_STACK=16777216 python linux-kernel/labs/qemu/x86_64/realtime_gate.py --external-static-user-image PATH --write-evidence
```

It builds one kernel and pinned BusyBox input, supplies four declared RTC dates,
adds a binary-representation case through QTest setup before the final command,
and checks actual `date +%s` output against the expected epoch interval. The
[RTC evidence](results/topal-realtime-seconds-gate.json) records these explicit
RTC overrides and encodings as well as the common artifact/runtime provenance.

The [open-access qualification](../../../step-4-readonly-open-access.md) retains
native write-intent copy/lookup/type/access error cases without granting
writable descriptions. `--process-workload interactive-prompt` and
`interactive-prompt-changed`, with the pinned external static image, run an
unmodified replacement shell through successive serial prompt/read/builtin
cycles, cwd changes and statuses 7/9. Caller environments select the prompt;
expected transcripts remain harness evidence. Process creation, a controlling
terminal and job control remain separately qualified.

The [static-process fallback qualification](../../../step-4-static-syscall-fallback.md)
adds repeated unknown native-selector probes before and after exec. Independent
fixture encoders check ENOSYS with invalid unused pointers, six preserved
argument registers, unchanged user canaries and a subsequent implemented call
whose selector has upper bits set. This retains recoverable failure without
claiming implementation of the requested interface.

The [prepared-process time qualification](../../../step-4-static-process-time.md)
adds native monotonic clock/resolution queries and relative sleeps, retaining the
root's clock identity/history across exec and terminal return. Standard workloads
`sleep-short` and `sleep-changed` run pinned BusyBox with different nonzero
intervals. Independent clean witnesses check time/interval boundaries, elapsed
observations and unchanged resources.

`time_gate.py --external-static-user-image PATH --write-evidence`, through the
bounded wrapper, additionally checks conversion saturation, addition saturation
and one-nanosecond resolution rounding at native wait boundaries. Its explicit
QTest HPET inputs disable the counter for setup writes and restore/verify its
configuration. Saturated waits are accelerated to the observed target; these
records do not claim that centuries passed in real time. They retain actual
counter readback, CPU-register preservation and the complete runtime rollback.

## Ordinary borrowed-region root invocation

Run `python linux-kernel/labs/qemu/x86_64/region_gate.py --write-evidence`
inside `scripts/run_bounded.py --` with serial Cargo builds. The
[root report](../../../step-4-root-region-invocation.md) describes the actual
root/helper/frame and full owner/control/arena/retired-stack checks. The harness
runs seven physical cases, including changed source, absence and pre-entry
controls; its record is `results/topal-root-region-gate.json`. It supplements
the preceding full runtime/BusyBox cohort. A passing region witness alone does
not qualify distribution replacement, containers or VM hosting.

## Systems source modularization qualification

The [TK277 preservation workflow](../../../tools/systems-source-audit/README.md)
compares the extracted systems compiler with an independent predecessor build.
`modular_gate.py --baseline-artifact PATH` rebuilds and boots the primary kernel,
checks every artifact and complete provenance, and verifies four refusal controls.
Only proven per-build LLVM/disassembly text headers are normalized for comparison;
production checksums and formats are preserved. Its separate JSON record identifies
one fresh primary VM and the retained preceding 137-observation cohort.

## Ordinary RAM-page allocator source component

The [source-component integration](../../../tools/toolchain-gate-builder/tests/ram_page_pool.rs)
executes first/last-fit ordinary objects through independent C and GDB oracles.
It uses the existing instance/frame ABI and strict source-object bounds. It
qualifies component behavior; actual kernel ownership/dispatch and retired-stack
reclamation require the subsequent VM stage. See the
[staged report](../../../step-4-source-ram-page-allocation.md).

With the host-safe Cargo environment used for workspace qualification:

```sh
rtk scripts/run_bounded.py -- env TOPAL_WRITE_RAM_PAGE_EVIDENCE=1 cargo test -p topal-kernel-toolchain-gate-builder --test ram_page_pool -j1 -- --nocapture
```

The explicit evidence variable writes the successful component record under
`results/`. Ordinary workspace tests leave committed evidence unchanged.

## Live RAM-page owner qualification

The [binding integration](../../../tools/toolchain-gate-builder/tests/ram_page_binding.rs)
uses the public compiler API to inspect the actual owning kernel and reject
metadata, source/code and missing-snapshot mismatches. The
[RAM-page VM harness](ram_page_gate.py) observes actual allocation/release,
first/last placement, alias/fork/exec lifetime, terminal cancellation, malformed
source effects and pre-entry refusal before payload erasure. It runs isolated
QEMU TCG guests using the same pinned machine and independent positional-file
caller. Use the same host-safe Cargo environment and existing memory wrapper:

```sh
rtk scripts/run_bounded.py -- cargo test -p topal-kernel-toolchain-gate-builder --test ram_page_binding -j1
rtk scripts/run_bounded.py -- python3 linux-kernel/labs/qemu/x86_64/ram_page_gate.py --write-evidence
```

`--smoke` executes the primary witness without publishing a complete record.
`--keep /tmp/NAME` retains artifacts, per-case observations, debugger output and
serial logs for investigation. The staged report distinguishes development
observations from completed qualification of the current primary revision.

## Owned first-image exit regression

The explicit interoperability regression below builds a fresh experimental
owned-profile kernel and runs the unchanged pinned BusyBox ELF. Set the input
path to the external dependency already used by the lab; its digest is checked
before use. The test remains ignored by default because it needs that external
ELF, QEMU and GDB.

```console
rtk proxy env TOPAL_PINNED_STATIC_USER_IMAGE=/path/to/pinned/busybox \
  RUST_MIN_STACK=16777216 scripts/run_bounded.py -- \
  cargo test -p topal-compiler --lib --locked -j1 \
  systems_frame_target::root_tests::owned_first_image_exit_retires_transferred_signal_state \
  -- --ignored --exact --test-threads=1 --nocapture
```

The observer checks signal ownership transfer, exact shell output, and
terminal retirement of process-owned signal state, command state,
thread registrations and heap ownership. It adds no guest register or data
assignments. Failure evidence is retained in the printed experiment directory.
This focused run does not qualify rejection of inconsistent private state,
all-caller migration, production publication or full Linux compatibility.
Unverified native obligations remain acceptance blockers under
[the agent instructions](../../../../AGENTS.md#kernel-and-systems-validation).

## Source-built user-buffer cases

The source-built interoperability fixture compiles
[`user_extent_source_cases.c`](user_extent_source_cases.c),
[`user_extent_startup_cases.c`](user_extent_startup_cases.c),
[`user_extent_file_cases.c`](user_extent_file_cases.c),
[`user_extent_shell_cases.c`](user_extent_shell_cases.c) and
[`user_extent_command_cases.c`](user_extent_command_cases.c), links them with backend
System V/Linux syscall and startup-call adapters, and constructs a fresh
first-party ABI witness containing normal calls to those functions. The default ABI constructor
retains its committed bytes. The source variant checks delivered command bytes
without assuming padding beyond a read's result. No completed application
binary is patched and no source-assembly language element is added.

```console
rtk proxy env RUST_MIN_STACK=16777216 scripts/run_bounded.py -- \
  cargo test -p topal-compiler --lib --locked -j1 \
  systems_frame_target::root_tests::owned_source_fixture_checks_native_user_buffer_boundaries \
  -- --ignored --exact --test-threads=1 --nocapture
```

This explicit native test needs a C compiler, QEMU and GDB. It writes its
artifacts under ignored `linux-kernel/.cache/x86_64`, including source hashes,
compiler identity, stack-usage output and the linked source component. The
freestanding flags apply to the guest object. The observer independently checks
fourteen shared-runtime calls per invocation, the startup request/result matrix,
System V callee and original syscall-register preservation, restored heap
contents, live credential-vector preservation and terminal ownership retirement.
A successful source-function return
alone is insufficient for acceptance.

Current source cases cover runtime `uname` output across page and directory
boundaries, refused copies without a partial write, read-only/supervisor and
unmapped candidates, console empty-transfer/error order, and heap restoration.
Startup cases cover `prlimit64`, both initial `getrandom` calls, `PR_GET_NAME`
and the optional-configuration `newfstatat` lookup. They exercise cross-page and
cross-directory output beyond the preceding heap limit, refused complete copies,
random zero-count/error order, split-page pathname input and absence without
access to the unused output pointer. A disjoint 1024-byte startup scratch area
protects the still-live initial vectors. The conservative complete source-call
stack cost is 1720 bytes within the existing 2048-byte fixture bound; this is
separate from the kernel caller reserve.

File cases cover four complete `fstat` records, five pathname-stat queries,
six opens, root/bin directory records and EOF, and profile-file EOF. They
exercise split-page pathnames, output beyond page 34, refused full copies,
unchanged staging/lifecycle flags on `EFAULT`, and EOF without destination
mapping admission. Each nonempty directory result uses an 80-byte mapped area
ending at an unmapped page while requesting 512 bytes. The kernel must admit
the actual 72/80-byte records. Independent readback reconstructs every stat and
directory byte, including padding.

The [startup checkpoint](../../../tools/user-memory/results/stage-3-source-startup/README.md)
records four image startups, twenty source callbacks, 200 startup syscalls and
56 shared-runtime syscalls, with exact kernel/boot-image and serial comparisons.
The [file checkpoint](../../../tools/user-memory/results/stage-3-source-files/README.md)
adds twenty bounded file callbacks and 176 syscalls, preserving the preceding
kernel and serial bytes. It accounts for the mutually exclusive runtime and
startup/delegated C call paths within the same stack bound.

The [shell checkpoint](../../../tools/user-memory/results/stage-3-source-shell/README.md)
adds 38 shell callbacks and five command callbacks: 299 and 65 observed syscalls.
Signal actions include valid read-only input, queried output and refused
complete transfers. Scalar shell output, pathname/cwd and one-byte header reads
use actual extents beyond page 34. Short command reads are collected in source
code; zero/refused retries leave input available. Independent readback checks
the exact sealed commands, received serial bytes, cursor/queue transitions and
physical erasure of consumed serial bytes.

Header-poll negative cases, specialized signal/reset and vector-output paths,
complete caller coverage and complete production qualification remain obligations
under `TOPAL-SYSTEMS-USER-EXTENT-001`.

## Source-built exec vector cases

The separate [`user_extent_exec_cases.c`](user_extent_exec_cases.c) cohort
uses normal `execve` requests for pathname, argv and environment admission.
It is linked before construction of the first-party witness. It runs in place
of the shared-runtime source cases and leaves startup/file/shell callbacks
unselected, keeping this coverage separate from the preceding combined cohort.

```console
rtk proxy env RUST_MIN_STACK=16777216 scripts/run_bounded.py -- \
  cargo test -p topal-compiler --lib --locked -j1 \
  systems_frame_target::root_tests::owned_source_fixture_checks_exec_vector_boundaries \
  -- --ignored --exact --test-threads=1 --nocapture
```

The [checkpoint](../../../tools/user-memory/results/stage-3-source-exec/README.md)
records four invocations, 116 rejected exec requests and twelve heap calls,
followed by the enclosing application's existing replacement and retirement
checks. Vectors and strings cross pages/directories beyond page 34; failures
include partial mappings, nested strings, missing terminators and count/byte
limits. Code-resident input exercises readable read-only storage. The observer
compares process and command state before/after every refusal and requires
complete private staging erasure. The conservative source stack bound is 1304
of 2048 bytes. Kernel/boot bytes, host protections and resource limits remain.

Selected input-prefix observations and separate ELF parsing are not a full
nested-load transcript or complete production qualification. Header-poll,
specialized signal/reset, vector-output and other remaining native obligations
are still required.

## Source-built signal transfer cases

The separate [`user_extent_signal_cases.c`](user_extent_signal_cases.c) cohort
uses ordinary action/mask syscalls on the active process-owned table. It covers
page/directory crossings beyond page 34, read-only input, partial/unmapped
buffers, validation order, normalization, reset/restore and block/unblock/set.
Input and old-value output may alias. Valid updates remain committed if copying
the old value fails, as required by the signal contracts.

```console
rtk proxy env RUST_MIN_STACK=16777216 scripts/run_bounded.py -- \
  cargo test -p topal-compiler --lib --locked -j1 \
  systems_frame_target::root_tests::owned_source_fixture_checks_signal_transfer_boundaries \
  -- --ignored --exact --test-threads=1 --nocapture
```

The [checkpoint](../../../tools/user-memory/results/stage-3-source-signals/README.md)
records 196 observed source calls across four invocations, complete expected
process-table changes, 256-byte staging erasure, original-state restoration and
terminal retirement. A separate set-based readback checks signal operations,
old-value output, all 36 code-resident inputs, eight successful overlap copies
and eight output-fault commits. The conservative source-call bound is 1496 of
2048 bytes; kernel/boot bytes and the preceding transfer fixture are unchanged.
The failed initial staging observer remains separately retained.

The [routing review](../../../tools/user-memory/caller-routing.md) distinguishes
the active service from old fallback labels and predecessor-only stack checks.
It is not a complete caller/reachability proof. The header-poll, remaining native
ownership/mode/stability and production obligations remain required.

## Source-built header-poll cases

The owned readiness refinement admits ordinary bounded polling from either
validated header form. The [`user_extent_poll_cases.c`](user_extent_poll_cases.c)
component is linked before construction of a fresh first-party ABI witness.
Four generated calls exercise the actual poll/read path without altering a
finished application or assigning private guest state.

```console
rtk proxy env RUST_MIN_STACK=16777216 scripts/run_bounded.py -- \
  cargo test -p topal-compiler --lib --locked -j1 \
  systems_frame_target::root_tests::owned_source_fixture_checks_poll_transfer_boundaries \
  -- --ignored --exact --test-threads=1 --nocapture
```

The [checkpoint](../../../tools/user-memory/results/stage-3-owned-poll/README.md)
records 120 source calls: complete/refused poll input and result fields,
repeated polling, ignored incoming `revents`, readiness retained over refused
reads, and consumption by actual header-byte delivery. Source stack accounting
remains within 2048 bytes. The existing 796-call source regression and unchanged
pinned BusyBox also pass on exactly matching kernel/boot bytes. The earlier
included-file formatting failure and subsequent rebuild proof are retained.

This remains descriptor-three, one-record, `POLLIN`, infinite-timeout polling
within the existing lifecycle. Predecessor profiles retain their exact bytes.
Complete caller/security/production qualification and general poll behavior
remain required by the full kernel goal.

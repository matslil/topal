# Kernel and tool language review

The [implementation tree](kernel/) has 96 Topal files, including 27
under [x86-64](kernel/arch/x86_64/). It has no assembler, foreign
source, embedded object or linker script. The whole project still
depends on other languages. In particular, the source of the boot
image extends beyond the implementation tree.

## What belongs where

* Write kernel policy, hardware protocols and board decisions in
  Topal. Keep target operations behind the [systems boundary](design/topal-kernel-architecture.md#tk-kernel-layers-001--layered-dependency-direction).
  Prefer the existing typed operations even for privileged work.
  Any necessary assembly needs a named target, a reason a typed
  operation cannot express it, an interface contract, a clobber and
  ordering review and a test. Keep it confined to that architecture.
  The current [design](step-2-report.md) excludes inline assembly.
* Use Topal applications for tools. Give a script its data through
  [application input](../src/topal-interpreter/se-requirements.md#topal-intp-application-input-001--application-input-file).
  Keep arbitrary data out of source, including generated calls.
  Use the standard toolchain for builds, file selection and QEMU.
  Do not add a per-tool interpreter, assembler or opaque executable.
* Keep independent Linux and application witnesses intact. A Linux
  reference program is evidence for an interface. Never link it
  into the replacement kernel or count it as a kernel implementation.

## Remaining tool sources

At `91369f74762c` all 96 [kernel paths](kernel/) are Topal. The
[checker](tools/source/check.t) found 52 more Topal paths in the tools,
no assembly candidates and **517 unresolved source paths** outside
`results/`. The ordered list matched a separate inventory of the Git
index. That leaves 497 Python files, 13 Rust files, five C files and
two headers. The [wider check](#reproduce-the-wider-check) also counts
386 historical source paths, which explains its total of 903.

| Tool area | Topal | Other sources | Of those, named `test_*` |
| --- | ---: | ---: | ---: |
| [Block](tools/block/), [drivers](tools/drivers/), [source](tools/source/) and [tests](tools/tests/) | 50 | 0 | 0 |
| [Device Tree and hosted comparisons](tools/device-tree/) | 0 | 234 | 228 |
| [User memory](tools/user-memory/) and [process memory](tools/process-memory/) | 0 | 255 | 70 |
| [Image packaging and its tests](tools/toolchain-gate-builder/) | 2 | 16 | 0 |
| [Inventory](tools/inventory_linux.py), [archive](tools/archive-publication/), [source audit](tools/systems-source-audit/) and [qualification](tools/rust-qualification/) | 0 | 12 | 3 |
| **Total** | **52** | **517** | **301** |

To repeat this check from the root, inspect the exclusions first.
At this revision they cover 2,767 saved files, eight Markdown files,
51 text input and answer files, a workflow example and a Cargo
manifest. Review changes to those inputs separately. The command
keeps unfamiliar suffixes visible in the rest of the tree. It passes
only file names to Topal. Use the existing release interpreter.

```sh
rtk proxy mkdir -p linux-kernel/.cache &&
review=$(rtk proxy mktemp -d linux-kernel/.cache/language-XXXXXXXX) &&
rtk proxy git ls-files --cached --others --exclude-standard -- linux-kernel/kernel linux-kernel/tools \
  ':(exclude,glob)linux-kernel/tools/**/results/**' \
  ':(exclude,glob)linux-kernel/tools/*/README.md' ':!linux-kernel/tools/user-memory/caller-routing.md' \
  ':(exclude,glob)linux-kernel/tools/tests/**/*.input.txt' \
  ':(exclude,glob)linux-kernel/tools/tests/**/*.expected.txt' \
  ':!linux-kernel/tools/rust-qualification/workflow.yml.example' \
  ':!linux-kernel/tools/toolchain-gate-builder/Cargo.toml' > "$review/paths.txt" &&
rtk scripts/run_bounded.py --memory-limit 512M -- timeout 60s target/release/topal \
  linux-kernel/tools/source/check.t "$review/paths.txt" > "$review/result.txt"
```

For these 665 names expect `Unresolved` with 148 Topal files, an
empty assembly list and the 517 paths above. Inspect the complete
list in `result.txt`. A path leaving this list needs an explanation.
Moving it to a record directory or generating the same code elsewhere
cannot demonstrate a migration.

The separate [lab](labs/qemu/x86_64/) has seven Topal files and 244
other source paths outside results, including three LLVM IR files.
Distinguish guest controls from kernel dependencies by checking the
selected inputs for each artifact. Follow the [migration order](plan/x86_64/q35-completion.md#remove-language-dependencies)
before treating a build as Topal-only.

## Inventory at the language review

Counts are repository paths, including historical copies. To reproduce
the counts, group the tracked paths by final suffix. Read the saved
records as data. No archive or old program needs to be restored.

| Area | Finding | Action |
| --- | --- | --- |
| Kernel | 67 common and 27 x86-64 Topal files | Review the source and verify what actually reaches the image. |
| Tools | 4 Topal files and 906 paths ending in `.py`, `.c`, `.h`, `.rs`, `.ld` or `.gdb` | 386 of the 906 are under `results/`. Preserve them as records. Of the rest, 304 have names starting with `test_`. Inspect the remaining 216 by use before retiring them. |
| Lab | 7 Topal, 194 Python, 51 C, 8 Rust, 3 LLVM IR and one C header | Separate guest applications and independent reference checks from host orchestration. Move work owned by the kernel out of the host. |
| Compiler | 53 files named `kernel_*.ll` in the [runtime](../src/topal-compiler/src/runtime/) plus Rust emitters | Audit the linked subset per artifact. File counts cannot tell which routines execute. |

The 216 remaining tool paths break down as follows. The name filter
alone misses tests, programs constructed inside strings and code that
can become part of a boot image. Track each role separately.

| Location | Paths | Next review |
| --- | ---: | --- |
| [User memory](tools/user-memory/) and [process memory](tools/process-memory/) | 185 | Separate the 181 Python paths from the two C and two Rust paths. Identify which decisions belong in the kernel. Preserve independent comparisons and safety pauses. |
| [Toolchain gate](tools/toolchain-gate-builder/) | 16 | Separate the [packaging adapter](tools/toolchain-gate-builder/src/main.rs) from the 15 files under `tests/`. Inspect generated Topal and native callers before replacing any fixture. |
| [Device Tree](tools/device-tree/) | 6 | Move fixed workloads to Topal scripts first. Preserve independent expected values, input checks and host process limits. |
| [Inventory](tools/inventory_linux.py), [source audit](tools/systems-source-audit/), [publication](tools/archive-publication/) and [qualification](tools/rust-qualification/) | 9 | Port text transformations independently of filesystem, compiler and archive operations. |

The [frame dispatcher](../src/topal-compiler/src/systems_frame_target.rs)
and [process memory emitter](../src/topal-compiler/src/systems_process_mm.rs)
include handwritten LLVM IR. [Device lowering](../src/topal-compiler/src/systems_root_encoder_devices.rs)
also recognizes particular sequences. Treat kernel policy in any of
these as outstanding implementation work. Moving a template into a
string, or translating policy into assembler, would leave the problem
in place. For each family, inventory the entry points and effects, move
the decision to a Topal owner, compare results and obligations, then
retire the redundant path after qualification. Keep machine instruction
selection and object writing in the shared compiler.

The [application input contract](../src/topal-interpreter/se-requirements.md#topal-intp-application-input-001--application-input-file)
supplies UTF-8 data and a displayed result. It grants no ambient file
access. Migrate pure transformations and synthetic workloads first.
Host process launch, binary artifact handling and VM lifecycle need
separate reviewed support. Retain the old checks until their replacements
cover the same outputs, failure paths and resource limits.

## Check source names

Use the [Topal script](tools/source/check.t) with a list of relative
source paths, one per line from the repository root. Start a fresh
temporary directory for each run. Include the complete kernel tree and
the tools being changed. For a tool directory with non-source files,
review those files before excluding them from the input.

```sh
rtk proxy mkdir -p linux-kernel/.cache &&
review=$(rtk proxy mktemp -d linux-kernel/.cache/language-XXXXXXXX) &&
rtk proxy git ls-files --cached --others --exclude-standard -- linux-kernel/kernel linux-kernel/tools/block linux-kernel/tools/source \
  linux-kernel/tools/tests/x86_64/read-owners/selected.t linux-kernel/tools/tests/x86_64/read-owners/changed.t \
  linux-kernel/tools/tests/x86_64/volume/filesystems/ext4.t linux-kernel/tools/tests/source/paths.t \
  linux-kernel/tools/drivers/ledger-cases.t 'linux-kernel/tools/tests/drivers/*.t' \
  linux-kernel/tools/drivers/clock-state.t linux-kernel/tools/drivers/clocks linux-kernel/tools/drivers/fixtures > "$review/paths.txt" &&
rtk scripts/run_bounded.py --memory-limit 512M -- target/debug/topal linux-kernel/tools/source/check.t "$review/paths.txt"
```

Only `Checked` with the full expected count passes the name check.
`NoSources` fails. `Unresolved` reports the number of Topal paths,
the assembly candidates for review and the rejected paths. A successful
interpreter exit alone says nothing about that result. Inspect the
contents, file modes, imports and any generated inputs separately.
An unlisted file, a misleading suffix or code in an emitter cannot
be cleared by this check.

The selection includes the [read report](plan/x86_64/read-ownership.md),
its two tests, the [delivery program](tools/block/x86_64/q35-delivery.t),
its file fixture, the [file program](tools/block/x86_64/q35-file.t),
the [running queue program](tools/block/x86_64/q35-running.t),
the [storage comparison](tools/block/x86_64/q35-backing.t), the
source checker test and the [driver ledger comparison](tools/drivers/README.md#check-the-acquisition-ledger)
with three application tests. It also covers the [fixed clocks](tools/drivers/README.md#compare-fixed-clock-implementations),
including the typed program, replay applications, shared fixture and
two file tests. This selection returned `Checked 146`.

At the language review the kernel and two tools returned `Checked 96`. The combined
kernel and tool list took over ten minutes as one input and was
interrupted manually. In batches of 40 paths, the same check classified
all 1,004 names. All 98 Topal names and all 906 rejected names matched
the independent Git inventory. No assembly candidate occurred.

An empty input returned `NoSources`. In a mixed list the two x86-64
assembly suffixes required review. A parent path, a similar architecture
name, assembly outside the target, foreign sources and an unrelated
Topal path were all rejected.

### Reproduce the wider check

The checker now reads prefixes at 1,024-character intervals. It
retains the start of an unfinished path and classifies each complete
line once. It still holds the input and results in memory. An unusually
long line can span several intervals. On the first 160 paths the
same interpreter and 512 MiB limit took 17.1 seconds before this
change and 3.8 seconds after it, with identical output.

Run from the root. Git supplies only names, including historical
paths. Do not execute anything named in the output.

```sh
rtk proxy mkdir -p linux-kernel/.cache &&
review=$(rtk proxy mktemp -d linux-kernel/.cache/language-XXXXXXXX) &&
rtk proxy git ls-files --cached --others --exclude-standard -- \
  'linux-kernel/kernel/*' 'linux-kernel/tools/*.t' 'linux-kernel/tools/*.rs' \
  'linux-kernel/tools/*.py' 'linux-kernel/tools/*.c' 'linux-kernel/tools/*.h' \
  'linux-kernel/tools/*.ld' 'linux-kernel/tools/*.gdb' 'linux-kernel/tools/*.s' \
  'linux-kernel/tools/*.S' > "$review/paths.txt" &&
rtk scripts/run_bounded.py --memory-limit 512M -- target/debug/topal linux-kernel/tools/source/check.t "$review/paths.txt"
```

With the new [boundary test](tools/tests/source/paths.t), the language
review covered 1,005 paths in one run of about 33 seconds. The Topal
count of 99 and the ordered list of 906 unresolved names matched the
independent inventory. Review other tool suffixes separately. The test
places one split after a newline and one inside an assembly name.
It also checks a single backslash, which is literal in
[Topal strings](../docs/syntax.md#string-literals).

With the delivery application and its file fixture, the wider check
covered 1,010 paths. It counted 104 Topal paths, no assembly candidates
and the same 906 unresolved paths in order. The new comparison removed
the board double and the Python construction of its caller. The host
comparison still selects inputs and checks the results, so its path
remains in the inventory.

With the [production ext4 comparison](step-4-source-descriptors.md#reading-one-regular-file-through-the-q35-volume)
the wider check covered 1,011 paths. The 105 Topal paths, zero assembly
candidates and the same 906 unresolved paths in order matched the
independent list. The new comparison uses Topal and a text expectation.
Its interpreter check needs the standard toolchain and a file comparison.

With the [running queue comparison](step-4-source-descriptors.md#checking-one-installed-queue)
the wider check covered 1,012 paths. All 106 Topal names, zero
assembly candidates and the ordered list of 906 unresolved names
matched the independent inventory. The focused case constructs the
installation, replies and failure cases in Topal. Its expected output
is plain text. The 386 records under `results/` remain in the count.

With the [Topal DMA pool](kernel/drivers/dma-pool.t) the wider
comparison covered 1,013 paths. All 107 Topal names and the 906
unresolved names in order matched the independent inventory.
There were no assembly candidates. The [reservation checks](step-4-source-descriptors.md#reserving-the-five-buffers)
run in the existing Topal queue application.

With [CPU-owned creation](kernel/transport/virtio-storage.t) the
wider check covered 1,014 paths. It found 108 Topal paths, no assembly
candidates and the same 906 unresolved paths in order. All matched
the independent inventory. The implementation and [rollback cases](step-4-source-descriptors.md#creating-and-rolling-back-cpu-owned-buffers)
use existing Topal constructs. The interpreter rejected a packaged
`List Part` parameter with a union element. Keeping a single ordered
assignment and cursor avoids maintaining two lists of those parts.

With the [storage comparison](plan/x86_64/read-ownership.md#where-can-the-five-slots-fit)
the wider check covered 1,015 paths. All 109 Topal paths, zero assembly
candidates and the 906 unresolved paths in order matched the independent
inventory. The Topal caller selects the requests and reservations.
Only the compiler test binds the result to private object symbols.

The [driver ledger comparison](tools/drivers/ledger-cases.t) replaces
one Python test runner. The [migration](design/source-architecture-review.md#tk-dec-867--keep-the-driver-replay-in-topal)
keeps all 75 histories and their independent expected results. The
wider check then covered 1,018 paths. The 113 Topal paths, zero assembly
candidates and 905 unresolved names matched the independent inventory.
The unresolved list lost only the retired runner. It still includes
386 historical records under `results/`.

The [fixed clock migration](design/source-architecture-review.md#tk-dec-868--exercise-fixed-clocks-through-the-registry-owner)
retired two Python suites. Of 1,051 paths, the checker now reports
148 Topal paths, zero assembly candidates and 903 unresolved names.
The entire ordered result matches the independent inventory. The
unresolved paths include 386 historical records, 301 other files with
names beginning with `test_` and 216 other paths. The [clock checks](step-4-device-tree.md#shutting-down-the-clock-registry)
do not cover the separate board session or firmware tooling.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- target/debug/topal test --library-root library --jobs 1 linux-kernel/tools/tests/source/paths.t
```

## Check the Q35 disk

The [Topal application](tools/block/x86_64/q35-read.t) exercises the
[board profile](kernel/arch/x86_64/board/q35-root.t), [byte reader](kernel/drivers/block-read.t)
and [sector protocol](kernel/transport/virtio-block.t). Only those
three files are required. Review them before copying them into a
fresh library root. Use a new directory if a step fails.

```sh
rtk proxy mkdir -p linux-kernel/.cache
review=$(rtk proxy mktemp -d linux-kernel/.cache/board-XXXXXXXX)
rtk proxy mkdir -p "$review/board" "$review/drivers" "$review/transport"
rtk proxy cp linux-kernel/kernel/arch/x86_64/board/q35-root.t "$review/board/"
rtk proxy cp linux-kernel/kernel/drivers/block-read.t "$review/drivers/"
rtk proxy cp linux-kernel/kernel/transport/virtio-block.t "$review/transport/"
rtk scripts/run_bounded.py --memory-limit 512M -- target/debug/topal --library-root "$review" linux-kernel/tools/block/x86_64/q35-read.t
```

Read the five groups in order. The first selects partition 1 at
sector 2048 and excludes the seed. The second rejects changed device,
generation and geometry. The third returns bytes 11 through 15 across
two sectors. A stale reply leaves sector 2049 pending. The fourth
distinguishes a read ending at the last byte from crossing the end
and reading zero bytes at EOF. The fifth accepts only the confirmed
controller and its single disabled 256-entry queue.

The [independent comparison](tools/device-tree/test_block_read.py)
reads the pinned manifest and both Linux inventories as data. It
checks the unmodified application in two interpreter modes and on
hosted x86-64 at both optimization levels. The partition extent and
data are synthetic. This provides no new boot or device evidence.

## Check delivery on a Q35 volume

The [Topal application](tools/block/x86_64/q35-delivery.t) owns the
controller observations, reservation, scheduling, port transitions,
simulated copy and descriptor calls. The
[host comparison](tools/device-tree/test_volume_delivery.py) selects
the modules, supplies independent expectations and checks both
compiled artifacts. It passes the same source to all four modes.
The [file fixture](tools/tests/x86_64/volume/filesystems/ext4.t)
is explicit Topal source, separate from the production filesystem.
Follow the [comparison instructions](tools/device-tree/README.md#check-one-scheduled-volume-handoff)
to keep those modules distinct.

The [file application](tools/block/x86_64/q35-file.t) uses the
production provider. Its [Topal setup](step-4-source-descriptors.md#from-pci-observations-to-an-installed-port)
supplies synthetic PCI field reports to the production negotiation,
survey, publication and activation code. It builds synthetic sectors and
carries one port across 50 submissions covering identification,
GPT discovery, ext4 preparation, lookup and file delivery. It
checks losses during all five stages. The [cleanup comparison](step-4-source-descriptors.md#who-retires-a-cancelled-read)
uses the same synthetic PCI layout to select the queue and reset
field. It checks which owner retains the buffers, when a port can
stop and what remains pending after reset failure.
Compare its output with the [independent text result](tools/tests/x86_64/volume/q35-file.expected.txt)
using the [isolated module list](step-4-source-descriptors.md#reproduce-the-file-comparison).
Keep the earlier file fixture outside this library root.

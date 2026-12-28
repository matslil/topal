# Check a driver binding attempt

The [acquisition ledger](../../kernel/drivers/acquisitions.t) records what
a driver owner still owes. Run it on a small synthetic example when setup
returns an incomplete session or releases a resource twice. The replay has
no device access. It cannot establish whether a live registry granted a
resource. See the [transition rules](../../design/driver-acquisitions.md)
and [hosted interpreter setup](../../step-4-device-tree.md#hosted-verification).

## Inspect the rollback order

Run from the repository root. This example takes two receipts from the same
service in one generation and then fails setup.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- target/debug/topal linux-kernel/kernel/drivers/acquisitions.t /dev/stdin <<'INPUT'
request 13 1
request 13 1
begin
acquired 13 1 7
acquired 13 1 8
failed
INPUT
```

Look for `Advanced Releasing`. The outstanding list starts with ticket
8 and ends with ticket 7. Appending `released 13 1 7` first must report
`WrongRelease` and preserve both entries. Appending the confirmations
for 8 and then 7 to the original example gives `Advanced RolledBack`.
Replacing `failed` with `succeeded` gives `Advanced Transferred` with
both receipts retained for session cleanup.

The input describes a single attempt. Blank lines have no effect. Use one
record per line and nonnegative decimal integers. Record service identity,
generation and ticket separately. A device path, handle or numeric address
cannot supply registry observations.

| Record | Meaning |
| --- | --- |
| `request S G` | Add one selected service S at generation G. Repeats are significant. |
| `begin` | Close planning before any acquisitions. |
| `acquired S G T` | Confirm a successful acquisition with unique ticket T. |
| `failed` | Begin reversing all successful acquisitions after failure or deferral. |
| `succeeded` | Confirm all setup and transfer the obligations to the session. |
| `released S G T` | Confirm completion of the next release in reverse order. |

A refused record ends replay at the first discrepancy. Read the prior
ledger and reason in `Refused`. A successful interpreter process may still
report rejection. An interpreter diagnostic, absent binary or timeout leaves
the ledger result unknown.

Use the [hosted comparison](../device-tree/README.md#compare-the-hosted-compiler-and-interpreter)
with `CompiledLedger.test_complete_replays` to check the same two tickets
in the interpreter and both compiled profiles. Select
`CompiledLedger.test_refusal_stops_replay` to isolate the first refusal
and `CompiledLedger.test_release_order_and_terminal_states` to check
out-of-order releases and closed attempts.

## Query a fixed clock

The [Topal registry](../../kernel/drivers/fixed-clock-registry.t) accepts
one board's operations in order. All identities below are local to the
example. Run this with the same hosted interpreter.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- target/debug/topal linux-kernel/kernel/drivers/fixed-clock-registry.t /dev/stdin <<'INPUT'
observe 0
publish 0 24000000
observe 0
acquire 1 1 99
rate 1 1 1 99
retire 1 1
observe 0
release 1 1 1 99
observe 0
publish 0 3 0
observe 0
INPUT
```

Look for one reply per nonblank line. The first observation returns
`waiting`. Registration assigns service 1, generation 1. Consumer 99
gets ticket 1 and reads 24,000,000 Hz with no accuracy supplied. Closing
admission changes the observation to `retiring` until that ticket is
released. The next publication gets generation 2 and a new rate with
explicit zero accuracy.

| Record | Purpose |
| --- | --- |
| `publish O H` or `publish O H A` | Register origin O with frequency H in Hz and optional accuracy A in parts per billion. |
| `observe O` | Get a supplier observation, including the current service and generation if ready. |
| `acquire S G C` | Request a fresh ticket for consumer C from service S at generation G. |
| `rate S G T C` | Read through the exact holding with ticket T. |
| `release S G T C` | Release that holding and acknowledge the receipt. |
| `retire S G` | Stop new admissions to that generation. |
| `shutdown` | Stop publication and admission across the board. Report the outstanding ticket count or confirm detachment. |

For [board shutdown](../../design/fixed-clock-shutdown.md), replace
`retire 1 1` in the example with `shutdown`. Expect `draining 1`.
Observations and publications now return `board-stopped`. The existing
ticket still permits a rate query and its release returns `released 1 1 1`.
Append another `shutdown` to confirm `drained`.

The [registry rules](../../design/fixed-clock-registry.md) explain the
owner's obligations. A refusal leaves the state unchanged. Further lines
can check what remains held. A new invocation starts an empty registry.
Supply only synthetic records or selected data from an authorized fixture.

## Compare fixed clock implementations

The [Topal programs](clocks/) cover 56 independent histories with 708
replies. Each application replays at most two histories. Keep the
[expected text](../tests/drivers/clock/) separate. No input file is
turned into source. To try other data use the [single registry](#query-a-fixed-clock)
directly.

| Application | What it checks |
| --- | --- |
| [clock-state](clock-state.t) | Typed publication and shutdown. Acquire and release six times before replacing the service. Ticket 7 survives shutdown and refusal for the wrong consumer. Its matching release detaches the board. |
| [widths](clocks/widths.t), [invalid](clocks/invalid.t), [malformed](clocks/malformed.t) | Zero and maximum rates, absent and explicit accuracy, incorrect fields, missing slots and invalid identities. |
| [services](clocks/services.t), [replacement](clocks/replacement.t) | Independent providers, generation changes, retained rates and exact holder checks. |
| [empty](clocks/empty.t), [outstanding](clocks/outstanding.t) | Separate initial states and shutdown with zero or two holders. |
| [retire-01](clocks/retire-01.t) through [retire-32](clocks/retire-32.t) | Observe the provider after each event and try replacement. |
| [stop-01](clocks/stop-01.t) through [stop-32](clocks/stop-32.t) | Count outstanding tickets after shutting down a board with two services. |

For the last two rows the [fixture](fixtures/clock-orders.t) maps event
0 to retirement or shutdown and events 1 through 3 to individual
releases. The digits identify the first two events. Each pair tests
both orders of the other two. Use `01 02 03 10 12 13 20 21 23 30 31 32`
for each family. That covers all 24 permutations twice, once per family.

Build the [host tools](../device-tree/README.md#check-one-scheduled-volume-handoff)
from this checkout. Only the build command there is needed. From the
repository root select the four library files and the test namespace
below in a fresh directory. Check all source files first. Stop at any
failure or unexpected diagnostic. The [release](../tests/drivers/clock/drain.t)
and [board](../tests/drivers/clock/stopped.t) application tests verify
the actual file interface. Expect two passes.

```sh
rtk proxy mkdir -p linux-kernel/.cache &&
clocks=$(rtk proxy mktemp -d linux-kernel/.cache/clocks-XXXXXXXX) &&
root="$clocks/library" &&
rtk proxy mkdir -p "$root/drivers" "$root/fixtures" "$root/std" &&
rtk proxy cp linux-kernel/kernel/drivers/fixed-clock-registry.t "$root/drivers/" &&
rtk proxy cp linux-kernel/tools/drivers/fixtures/clock-orders.t "$root/fixtures/" &&
rtk proxy cp library/std/text.t library/std/parse.t library/std/test.t "$root/std/" &&
rtk scripts/run_bounded.py --memory-limit 512M -- timeout 30s target/debug/topal test --library-root "$root" --jobs 1 \
  linux-kernel/tools/tests/drivers/clock/drain.t linux-kernel/tools/tests/drivers/clock/stopped.t
```

Choose one of the programs above. For the typed case use
`linux-kernel/tools/drivers/clock-state.t`. The interpreter must
produce exactly the expected output. Expect a silent `cmp`.

```sh
source=linux-kernel/tools/drivers/clocks/stop-01.t &&
case_name=$(rtk proxy basename "$source" .t) &&
expected="linux-kernel/tools/tests/drivers/clock/$case_name.expected.txt" &&
rtk scripts/run_bounded.py --memory-limit 512M -- timeout 30s target/debug/topal --library-root "$root" "$source" > "$clocks/observed" &&
rtk proxy cmp "$expected" "$clocks/observed"
```

Build one profile at a time. Inspect the new manifest before launching
anything. The explicit text and number aliases in each replay program
select the modules used by the registry under
[the compiler selection rule](../../../spec/compiler.md#topal-compiler-library-module-selection-001--selective-source-graph).

```sh
level=0 &&
output="$clocks/$case_name-O$level" &&
rtk scripts/run_bounded.py --memory-limit 512M -- timeout 60s target/debug/topalc "-O$level" \
  --target x86_64-unknown-linux-gnu --library-root "$root" -o "$output" "$source" &&
rtk proxy jq '{schema,target_triple,optimization,source_sha256,dependencies,native_slices}' "$output.topal.json" &&
rtk proxy sha256sum "$source" "$root/drivers/fixed-clock-registry.t" "$root/fixtures/clock-orders.t" \
  "$root/std/parse.t" "$root/std/text.t" "$output"
```

Require `topal.native-artifact/1`, target `x86_64-unknown-linux-gnu`,
the selected numeric optimization level and the matching source digest.
Compare dependency identities and digests in order. All cases use
`drivers.fixed-clock-registry`. Only the two permutation families use
`fixtures.clock-orders`. Every text replay also uses `std.parse` and
`std.text`. Require exactly one native slice of kind `executable`
with the matching output digest. Stop if anything differs.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- timeout 60s "$output" > "$clocks/result" &&
rtk proxy cmp "$expected" "$clocks/result"
```

After a match repeat the build, manifest check and comparison with
`level=2`. Start with a new directory for the next application.
The checks cover the hosted registry. They cannot establish live
board ownership or concurrent shutdown.

## Exercise a compiled board

The [clock session](../device-tree/clock_session.py) connects the Topal
decoder, dependency policy, registry and ledger on a small saved DTB.
This scenario treats every clock input of the named consumer as required.
It checks [Topal's complete selection](../device-tree/README.md#check-a-consumers-complete-clock-list)
against the provider paths, ancestry and order before any registration.
Missing or inconsistent selections stop setup. Inspect the
[source](../../labs/qemu/x86_64/device-tree/fixed-clock.dts)
first. Run from the repository root with `DTC` set to the installed path
if needed.

```sh
rtk proxy mkdir -p linux-kernel/.cache/x86_64
board_dir=$(rtk proxy mktemp -d linux-kernel/.cache/x86_64/board-XXXXXXXX)
rtk proxy "${DTC:-dtc}" -I dts -O dtb -V 17 -H epapr -o "$board_dir/fixed-clock.dtb" linux-kernel/labs/qemu/x86_64/device-tree/fixed-clock.dts
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/clock_session.py "$board_dir/fixed-clock.dtb" /client
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/clock_session.py "$board_dir/fixed-clock.dtb" /client --retire-before 2
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/device-tree/clock_session.py "$board_dir/fixed-clock.dtb" /client --shutdown-before-release
```

Compare the digest with the [recorded board](../../step-4-device-tree.md#hosted-verification).
In the first run expect two `4294967303` values in `rates_hz`, two
receipts for the same service generation, reverse cleanup order and one
drained provider. In the second run the registry closes admission before
the second acquisition. Look for `ProviderRetiring`, `RolledBack`, no
session rates and one acknowledged release. Positions count from one.
Closing before the first acquisition leaves no holders. The dependency
policy reports `Defer` and the ledger owes no cleanup.

The third run shuts down the board after setup, before reading rates
or releasing tickets. Expect two rates of `4294967303` Hz again.
`shutdown_remaining` should be `[2, 1, 0]`. Combining this option with `--retire-before 2` or
`--retire-before 1` gives `[1, 0]` or `[0]` during rollback.
The session checks every count against the ledger and confirms that no
provider becomes observable again. These are hosted state transitions.

The program returns exit 0 for a checked result, including expected
rollback. Exit 1 denotes DTB rejection. Exit 2 covers unavailable or
unsupported input, failed checks and tool errors. Each hosted call has
a 60-second timeout. The harness replays prior operations to check
continuity and is intended for small fixtures.

## Check the acquisition ledger

The [Topal comparison](ledger-cases.t) runs 75 independent histories
in six groups. It uses the same `solve` as file input. The [expected
text](../tests/drivers/ledger-cases.expected.txt) retains the results
specified by the earlier tests, including the complete ledger on
refusal. The groups appear in this order.

| Group | Histories | What to check |
| --- | ---: | --- |
| Acquisition and release prefixes | 25 | Stop after zero through four grants. Try to transfer, then fail and check every reverse release prefix separately. |
| Empty plan | 4 | Distinguish initial planning, transfer, rollback and an unexpected grant. |
| Acquisition evidence | 10 | Reject mixed generations and retain the first error through later records. |
| Rollback evidence | 10 | Refuse stale, out-of-order and repeated acknowledgments and other events during cleanup. |
| Closed attempts | 12 | Refuse every event kind after rollback and after transfer. |
| Input failures | 14 | Distinguish invalid identities, unexpected events and malformed input. |

From the repository root use a release interpreter built from this
revision. Review the four selected modules and the three single-file
tests first. The temporary root keeps the ledger and its text, number
and test dependencies together. A failed stage stops the comparison.

```sh
rtk proxy mkdir -p linux-kernel/.cache &&
ledger=$(rtk proxy mktemp -d linux-kernel/.cache/ledger-XXXXXXXX) &&
rtk proxy mkdir -p "$ledger/library/std" "$ledger/library/drivers" &&
rtk proxy cp library/std/text.t library/std/parse.t library/std/test.t "$ledger/library/std/" &&
rtk proxy cp linux-kernel/kernel/drivers/acquisitions.t "$ledger/library/drivers/" &&
rtk scripts/run_bounded.py --memory-limit 512M -- timeout 15s target/release/topal --library-root "$ledger/library" \
  linux-kernel/tools/drivers/ledger-cases.t > "$ledger/actual.txt" &&
rtk proxy cmp linux-kernel/tools/tests/drivers/ledger-cases.expected.txt "$ledger/actual.txt" &&
rtk scripts/run_bounded.py --memory-limit 512M -- timeout 15s target/release/topal test --library-root "$ledger/library" --jobs 1 \
  linux-kernel/tools/tests/drivers/first-refusal.t linux-kernel/tools/tests/drivers/partial-release.t \
  linux-kernel/tools/tests/drivers/transfer.t
```

Expect a silent `cmp` and three passing application tests. These check
the actual input-file interface, including stderr and exact stdout for
[a reused ticket](../tests/drivers/first-refusal.t), [one remaining
receipt](../tests/drivers/partial-release.t) and [full transfer](../tests/drivers/transfer.t).
The batch evaluates all 75 histories in one interpreter process.
The compiled comparison and any live provider evidence remain separate.

## Run the checks

The [ledger checks](#check-the-acquisition-ledger) compare complete ledger states
at each acquisition and rollback position. The [binding checks](../device-tree/test_provider_policy.py)
also exercise two requests for the same provider from a
[compiled board](../../labs/qemu/x86_64/device-tree/fixed-clock.dts).
Select `ProviderPolicy.test_clock_ancestry_session` to check that neither
rejected consumer reaches the registry and that the sibling can acquire,
read and release a clock at zero Hz.
Select `ProviderPolicy.test_shutdown_before_release` for the successful
shutdown and both rollback cases. To check handling of an early
confirmation with no Topal tool or tree compiler, follow the
[offline reply checks](../../labs/qemu/x86_64/debugging.md#check-the-records-first).
Read the source before invoking `dtc` and use the installed compiler path
in `DTC` if needed.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- target/debug/topal test --jobs 1 linux-kernel/kernel/firmware linux-kernel/kernel/drivers
rtk scripts/run_bounded.py --memory-limit 512M -- env DTC="${DTC:-dtc}" python3 -B linux-kernel/tools/device-tree/test_provider_policy.py -v
```

The board supplies identities within one tree, a rate and reference order.
The hosted registry assigns service identities, generations and tickets.
The harness requests registration and retirement. It cannot verify
concurrent operations, native ownership or driver publication.

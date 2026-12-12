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

The [registry rules](../../design/fixed-clock-registry.md) explain the
owner's obligations. A refusal leaves the state unchanged. Further lines
can check what remains held. A new invocation starts an empty registry.
Supply only synthetic records or selected data from an authorized fixture.

## Run the checks

The [ledger checks](test_acquisitions.py) compare complete ledger states
at each acquisition and rollback position. The [binding checks](../device-tree/test_provider_policy.py)
also exercise two requests for the same provider from a
[compiled board](../../labs/qemu/x86_64/device-tree/fixed-clock.dts).
Read the source before invoking `dtc` and use the installed compiler path
in `DTC` if needed.

```sh
rtk scripts/run_bounded.py --memory-limit 512M -- target/debug/topal test --jobs 1 linux-kernel/kernel/firmware linux-kernel/kernel/drivers
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/drivers/test_acquisitions.py -v
rtk scripts/run_bounded.py --memory-limit 512M -- python3 -B linux-kernel/tools/drivers/test_fixed_clock_registry.py -v
rtk scripts/run_bounded.py --memory-limit 512M -- env DTC="${DTC:-dtc}" python3 -B linux-kernel/tools/device-tree/test_provider_policy.py -v
```

The board supplies identities within one tree, a rate and reference order.
The test supplies registry identity, generation, state and receipts. Keep
that boundary explicit when diagnosing an actual acquisition discrepancy.

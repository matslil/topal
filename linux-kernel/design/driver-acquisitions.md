# Driver acquisition and rollback

TK-DEC-323 implements the bookkeeping part of [TK-MAP-PROBE-001](linux-to-topal-mapping.md#devices-firmware-and-power)
and [LK-DRIVER-MANAGEMENT-001](../knowledge/common/driver-frameworks.md#lk-driver-management-001--managed-acquisition-and-teardown).
The [kernel driver design](topal-kernel-architecture.md#tk-kernel-driver-001--devices-and-drivers)
requires a complete session on success and reversal of every acquired
resource on failure. A portable Topal value records the obligations of
one binding attempt. It contains no capability or device operation.

## TK-DRIVER-ACQUISITION-001

One owner serializes the attempt. Its input plan contains the ordered
service identities and generations selected after [dependency checks](firmware-dependencies.md).
Both values are nonnegative. They belong to the registry snapshot, never
to a raw firmware address or handle. Keep repeated requests separate,
including two requests for the same service generation. A coherent plan
cannot contain two generations of the same service. The owner retains
the mapping to the original request, binding and arguments.

The registry supplies a nonnegative receipt identity unique within the
attempt for each successful acquisition. The live owner must reserve
bookkeeping space and confirm the expected identity, generation and
authority together with the acquisition. An acknowledgment in the wrong
order is inconsistent evidence. Refusing it does not discharge responsibility
for a resource that might have been acquired outside the protocol.

| State | Accepted event | Result |
| --- | --- | --- |
| Planning | Add a request | Append the service and generation to the plan. |
| Planning | Begin | Freeze the complete plan, including an empty plan. |
| Collecting | Confirm the next acquisition | Match the next service and generation. Consume one request and prepend the fresh receipt to the cleanup list. |
| Collecting | Setup failed or must defer | Stop acquiring. Begin releasing from the front of the cleanup list, or finish rollback when empty. |
| Collecting | All setup succeeded | Only an empty remaining plan allows transfer of the entire cleanup list to the session. |
| Releasing | Confirm the next release | Require the exact most recent outstanding service, generation and receipt. Remove that one entry. Finish rollback when empty. |
| Transferred or rolled back | None | A new attempt needs a fresh ledger. |

A refused event returns the previous ledger with a typed reason. It cannot
silently consume a request, discharge a receipt or complete an attempt.
Failure to release leaves the obligation outstanding. Confirm release
only after it succeeds. A retry or late confirmation must use the current
state and cannot skip a newer obligation. Replaying a receipt after the
attempt is closed cannot affect the session.

The invariant during acquisition is that the cleanup list contains exactly
the successful prefix in reverse order. A successful confirmation extends
the prefix by one and prepends its receipt. Failure freezes that prefix.
Each release shortens the list at the front. By induction the only empty
rollback state has discharged every recorded obligation exactly once.
Transfer preserves the full list and closes the attempt. Unsuccessful
actions preserve the invariant by leaving the ledger unchanged.

## Boundary

The [Topal transitions](../kernel/drivers/acquisitions.t) make no inference
from a board alone. A session must still validate provider generations,
hold real resource capabilities, preserve synchronization and bind the
transfer to publication. The owner must use only the latest state.
Immutable ledger values alone cannot prevent an owner from reusing an old
snapshot. This stage leaves native storage, cancellation, recovery from
external inconsistency, concurrent removal and session teardown open.

The [Topal comparison](../tools/drivers/ledger-cases.t) exercises all
75 histories through the same public replay function as the [command
line](../tools/drivers/README.md#check-the-acquisition-ledger). Each
case starts from the initial ledger. The [expected states](../tools/tests/drivers/ledger-cases.expected.txt)
are independent of the transition functions.
The [hosted compiler comparison](../tools/device-tree/test_compiled_policy.py)
checks fixed transitions separately from complete event sequences.
It compares each result with the expected ledger and refusal reason,
including records that follow a refusal.
A real driver cannot substitute a receipt number for a capability.

# Fixed clock registry

TK-DEC-324 implements the fixed-rate service part of
[TK-KERNEL-DRIVER-001](topal-kernel-architecture.md#tk-kernel-driver-001--devices-and-drivers)
and [LK-DRIVER-RESOURCE-001](../knowledge/common/driver-frameworks.md#lk-driver-resource-001--shared-driver-services).
An immutable clock supplies a useful first service. Reading a rate requires
no device operation. This systems decision uses ordinary Topal data and
introduces no core language change.

## TK-DRIVER-CLOCK-REGISTRY-001

One registry belongs to one board instance. Its owner serializes requests,
keeps the latest state and identifies the calling session. An origin is
the provider identity within that board. For a Device Tree use the validated
node offset in that tree. Keep the tree identity, output name and other
provenance with the binding. Never combine offsets from different trees.

Registration is explicit. The binder first checks the [fixed clock](fixed-clock.md)
description, ancestry, availability and binding requirements. Registration
supplies the origin, the complete unsigned 64-bit rate and optional unsigned
32-bit accuracy. It cannot grant services simply because a phandle resolves.
The registry assigns a positive service number on first publication. Each
new publication for the same origin increments its generation. Retain the
slot across removal to prevent stale requests from matching a replacement.

| Operation | Result |
| --- | --- |
| Observe an origin | Report waiting before registration or after removal, ready with service and generation while open, or retiring while existing users drain. |
| Publish a description | Install one immutable rate. Refuse an existing open or draining slot. |
| Acquire for a consumer | Require the current open generation. Allocate a distinct positive ticket for every request, including repeated requests from the same consumer. |
| Read a rate | Require the exact service, generation, ticket and consumer. Return the original rate and optional accuracy. |
| Retire a generation | Close admission. Existing holders can still read this immutable value and release it. |
| Release | Match the same four fields as a read. Remove precisely one holding and acknowledge its receipt. The last release on a retired slot permits replacement. |

Zero is valid as a rate, accuracy, board offset or consumer identity.
There is no division by the rate. Keep a missing accuracy distinct from
zero. The registry uses exact integers for identifiers and does not wrap.
A bounded implementation must handle exhaustion before issuing an identity.
An invalid record or unsuccessful action leaves all registry state unchanged.

The [dependency policy](firmware-dependencies.md) can use a ready observation
as a candidate. Recheck the generation at acquisition. A successful response
supplies the service, generation and ticket needed by the [acquisition ledger](driver-acquisitions.md).
A release acknowledgment permits confirmation of that exact cleanup step.
The ledger orders rollback for a binding attempt. The registry allows
different consumers to release independently.

[Board shutdown](fixed-clock-shutdown.md) closes admission to every service
in one transition. Outstanding tickets still allow reads and releases.
Unlike retiring a generation, shutting down the registry prevents all
later publication, even after the last ticket has been released.

## Invariants and limits

A slot is created once for each origin. Its current generation is never
replaced while any ticket for that service exists. Tickets increase on
acquisition alone and the only removal operation matches a complete holding.
Consequently a read through a retained ticket returns the same description
across retirement. A released ticket cannot subsequently identify a new
holding. The [hosted checks](../tools/drivers/README.md#compare-fixed-clock-implementations)
exercise those properties with the same records and expected replies
under interpretation and compiled execution. The [typed checks](../tools/drivers/clock-state.t)
also expose the complete state on publication, shutdown, a refused release
and final detachment.

Under [TK-DEC-868](source-architecture-review.md#tk-dec-868--exercise-fixed-clocks-through-the-registry-owner)
callers start with `new-registry ()`. The typed operations, including
`publish-clock`, `acquire-clock` and `stop-board`, all use `apply`.
Inspect the reply and carry `successor` into the next call even on a
refusal. The file adapter uses the same operations.

The [registry](../kernel/drivers/fixed-clock-registry.t) implements sequential
bookkeeping and rate queries. Numeric identities are local records, not
capabilities. Live integration still needs ownership of the current state,
bounded storage, capability validation, synchronization with binding and
publication, and coordinated shutdown of other board services. A caller retaining
and replaying an old immutable snapshot could violate these assumptions.
No firmware parser, timer or hardware operation runs inside the registry.

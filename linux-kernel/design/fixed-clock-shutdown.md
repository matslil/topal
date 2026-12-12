# Shutting down one board's fixed clock registry

TK-DEC-326 refines [the fixed clock registry](fixed-clock-registry.md)
and [managed teardown](../knowledge/common/driver-frameworks.md#lk-driver-management-001--managed-acquisition-and-teardown).
A board owner needs to stop publication across all origins before draining
consumers. Retiring one generation alone still allows a new publication
after its last ticket is released.

## TK-DRIVER-CLOCK-SHUTDOWN-001

The same serialized owner that processes acquisitions can issue `Shutdown`.
It acts on one board instance. The owner must use the returned state for
every later request. All clocks have immutable rates. No hardware activity
is needed to keep a rate readable until release.

| State | Request | Result and next state |
| --- | --- | --- |
| Serving (`State`) | First shutdown | Close admission to every service at once. If no holdings exist, return `Drained` and enter `Detached`. Otherwise return `Draining n` and enter `Quiescing` with all n holdings intact. |
| Quiescing | Shutdown again | Return `Draining n` for the current number of outstanding tickets. Do not release any. |
| Quiescing | Rate query or release | Apply the existing exact service, generation, ticket and consumer checks. A successful release removes one holding and acknowledges it. The last release enters `Detached` in the same step. |
| Quiescing | Observe, publish, acquire or retire | Return `BoardStopped`. No new generation, ticket or readiness observation can appear. |
| Detached | Shutdown again | Return `Drained` and stay detached. |
| Detached | Any other typed request | Return `BoardStopped` and stay detached. |

During quiescence all slot admission flags are closed. Preserve the slot
identities, rates, optional accuracies and next ticket. A failed operation
cannot advance a generation, consume a ticket or remove a holding. Keep
the original release acknowledgment even for the final holding. Once
detached, the current registry retains no slot or holding records. This is
a statement about the returned value. Reclaiming storage and preventing
replay of prior snapshots remain the owner's obligations.

An empty registry can shut down immediately. A malformed text record never
becomes a request, including a shutdown with an extra field. It returns
`InvalidInput` in every state. Valid requests blocked by the board state
return `BoardStopped` before per-slot validation. While quiescing, the two
permitted operations still report the ordinary errors for an invalid
consumer, unknown service, stale generation or unmatched holding.

For example, one consumer can own two tickets on a service while another
owns a ticket on an already retiring generation. The first shutdown reports
three tickets even though there are two services. Each consumer remains
responsible for its own [release order](driver-acquisitions.md). One ticket
left on either service keeps the board quiescing.

This rule is portable across firmware sources. A fresh board needs a
distinct owner and provenance. The transition supplies no authority over
other boards, no synchronization between callers and no evidence that other
driver classes, interrupt handlers or devices have stopped. Live binding
must also withdraw endpoints and coordinate the remaining teardown in
[TK-KERNEL-DRIVER-001](topal-kernel-architecture.md#tk-kernel-driver-001--devices-and-drivers).

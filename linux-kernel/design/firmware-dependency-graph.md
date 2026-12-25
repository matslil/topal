# Firmware dependency cycles

TK-DEC-321 refines [the single-dependency policy](firmware-dependencies.md)
and [LK-DRIVER-DEPENDENCY-001](../knowledge/common/driver-frameworks.md#lk-driver-dependency-001--firmware-nodes-links-and-deferred-probe).
This systems-only design uses ordinary Topal integers, lists and finite
folds. The algorithm is shared across architectures. It has no device
access, resource acquisition or user ABI.

## TK-DRIVER-GRAPH-001

One input is an immutable list of directed links from consumer to supplier.
The caller identifies the participants within one snapshot. Preserve link
order and multiplicity so the caller can retain the property, position,
arguments and firmware provenance of each link. A second request for the
same service cannot disappear from the result.

For each input link return its two endpoints and two exclusive flags.

| On a cycle | Leads to a cycle | Meaning |
| --- | --- | --- |
| true | false | The supplier can reach the consumer, including a direct self-dependency. |
| false | true | The supplier reaches a cycle but has no return path to this consumer. |
| false | false | No cycle is reachable along this link. |

Determine reachability with at least one edge. Start with direct neighbours.
For each distinct consumer, extend the rows that reach it with every target
in its row. Use the same preceding table for the entire step. After each
step the processed consumers are precisely the allowed intermediate nodes.
A node belongs to a cycle exactly when it occurs in its own final row.
Nodes with no outgoing link need no row. The fold ends after one step per
distinct consumer regardless of cycles. Reachability needs at most one
entry per ordered pair of participants. The immutable list implementation
also incurs scanning and intermediate allocation costs.

## Two callers

- A firmware reader may analyze all resolved links, including disabled
  nodes. Results describe the selected properties of that tree alone.
  Incomplete resolution must stay visible. A clean partial graph cannot
  establish that the missing links are acyclic.
- The driver registry must instead supply only current outstanding waits
  for a single coherent observation. Only a link on a wait cycle supports
  the `Cycle` observation for [TK-DRIVER-DEPENDENCY-001](firmware-dependencies.md#tk-driver-dependency-001).
  An upstream waiter needs a separate diagnostic and continues to follow
  the waiting or deadline rule. Removing a wait or changing a generation
  requires recomputation before using the decision.

For example, if A waits for B, B for C and C for B, only B and C participate
in the cycle. A leads to the cycle. Removing the C-to-B wait eliminates all
cycle flags. A separate B-to-D request does not participate just because
B is on a cycle.

The [hosted checks](../tools/device-tree/test_provider_graph.py) use
first-party data. A live registry still needs to establish snapshot identity,
service-specific waits, locking, changes and wakeups. The graph supplies
no readiness evidence and cannot decide whether to relax a dependency.

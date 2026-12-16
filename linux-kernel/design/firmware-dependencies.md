# Firmware dependency decisions

TK-DEC-320 refines [TK-KERNEL-DRIVER-001](topal-kernel-architecture.md#tk-kernel-driver-001--devices-and-drivers)
and [LK-DRIVER-DEPENDENCY-001](../knowledge/common/driver-frameworks.md#lk-driver-dependency-001--firmware-nodes-links-and-deferred-probe).
This systems-only decision uses ordinary Topal values and introduces no
new language construct, machine operation or user ABI.

## Responsibility

Linux 7.2 [managed device links](https://docs.kernel.org/7.2/driver-api/device_link.html)
order supplier and consumer lifetimes. Topal keeps a pure decision for
one dependency separate from binding, service acquisition and publication.
The policy operates after selecting a consumer binding. It answers what
the binder should do next for this dependency, without performing that action.

The binding owns whether the dependency is required. The firmware reader
owns property presence and structural resolution. The binding-specific
validator checks the arguments. The device registry and wait graph own
supplier state, current generation, cycle and deadline observations. These
are independent inputs. Their origins remain attached to the caller's node
and link records. No file offset, handle or numeric address identifies a
live session.

## TK-DRIVER-DEPENDENCY-001

For each dependency, supply a required flag, a reference outcome and a
supplier observation. Use the same rule for each entry of a repeated
property. A property absent from the source has no entries, so the binding
checks its requirement once.

| Reference outcome | Supplier observation | Decision |
| --- | --- | --- |
| Absent | Unchecked | Report a missing requirement or skip an absent optional input. |
| Invalid | Unchecked | Report malformed input, even for an optional dependency. |
| Unresolved | Unchecked | Report a missing provider. |
| Any of the preceding three | Any other observation | Reject inconsistent evidence. |
| Resolved | Unchecked | Request an observation for that provider. |
| Resolved | Disabled | Report the disabled supplier. |
| Resolved | Waiting | Defer until a supplier state change or a deadline. |
| Resolved | Ready | Consider acquiring this service. |
| Resolved | Failed or retiring | Report the specific condition. |
| Resolved | Cycle or expired | Report the cycle or exhausted wait separately. |

For a Device Tree link, map [missing-provider](../step-4-device-tree.md#failed-provider-lookups)
to unresolved. Other structural errors map to invalid. A selected target
with a bad binding-specific argument is also invalid. A well-formed
reference to a disabled node remains resolved and carries a disabled
observation. A locally available node without a registry observation
stays unchecked. ACPI or other firmware adapters must establish their own
validity before reusing the decision.

An optional input may be skipped only when absent. Supplying a broken
reference cannot turn an error into a successful omission. Only a
resolved reference and a ready supplier produce an acquisition candidate.
The registry must still verify ownership, generation, argument constraints
and lifetime at acquisition. A changed observation requires a new
decision. The caller must [track every successful acquisition](driver-acquisitions.md) for rollback
and cannot publish an endpoint until all required dependencies and probe
actions succeed.

## Evidence boundary

The [policy](../kernel/firmware/provider-policy.t) can be checked on the
host by enumerating the finite input product. Its textual adapter accepts
only named observations. An unknown token or wrong field count must be
distinguished from a valid policy decision. The [checks](../tools/device-tree/test_provider_policy.py)
also use the saved-data path to establish how disabled and unobserved
suppliers differ.

The decision is architecture independent. The x86-64 lab supplies first-party
Device Tree fixtures. AArch64 and RISC-V may describe different suppliers
without changing the rule. The [graph rule](firmware-dependency-graph.md)
identifies links on a cycle for a given snapshot. Matching, live registry
and wait tracking, timed wakeups, probe execution, teardown, publication
and freestanding resource bounds require separate evidence. A reported
cycle or deadline in a hosted test cannot qualify a live detector or timer.

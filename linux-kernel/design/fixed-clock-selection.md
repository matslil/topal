# Selecting fixed clock requests

TK-DEC-325 moves the static checks before [clock registration](fixed-clock-registry.md)
into the Topal firmware reader. This applies [LK-DT-003](../knowledge/common/device-tree.md#lk-dt-003--binding-population-and-lifecycle)
to one consumer that needs every clock in its list. It uses ordinary
immutable values. No core language or user ABI change is needed.

## TK-DRIVER-CLOCK-SELECTION-001

Use one validated tree and the views, references and [clock descriptions](fixed-clock.md)
derived from it. Process nodes in parent-first order. A node is eligible
when its local availability is `Some true` and it is either the root or
a child of an eligible node. Reject a missing or malformed status result
(`None`). The absence of the status property itself still means available.
Keep local status intact for display even below an unavailable parent.

For every `clocks` property, in reference order, return the consumer's node
offset and an optional list of provider node offsets.

- The consumer must be eligible. The tree's handle index and this complete
  nonempty list must have resolved successfully.
- Each entry must have zero arguments and target an eligible provider
  with a successful fixed clock description. A zero rate is valid.
- Preserve order and multiplicity. On any failure return `None` for the
  whole property. No prefix can reach registration. Keep other consumers
  independent. A missing property has no row. Retain the original references
  and diagnostics even for a rejected request.

On the [shared clock board](../labs/qemu/x86_64/device-tree/fixed-clock.dts),
the selection for node 8 is `Some [44, 44]` in list notation. The provider
has handle 21. The binder can publish its description once, then request two
distinct tickets. On the [provider board](../labs/qemu/x86_64/device-tree/providers.dts),
the controller between two oscillator requests prevents the whole selection.

These offsets are local to the same tree. A binder still needs the validated
board identity, live [dependency decisions](firmware-dependencies.md) and
[acquisition records](driver-acquisitions.md). The hosted session checks the
selection against the paths and references before publication. It cannot
establish device presence or service lifetime on a running board. A future
ACPI source must establish its own equivalent description and ancestry
checks before sharing the registry.

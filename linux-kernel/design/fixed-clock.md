# Fixed clock descriptions

TK-DEC-322 applies [LK-DT-003](../knowledge/common/device-tree.md#fixed-clock-requests)
and [TK-KERNEL-DRIVER-001](topal-kernel-architecture.md#tk-kernel-driver-001--devices-and-drivers)
to the first clock binding. Use an ordinary Topal union. A successful
description contains the frequency in Hz, optional accuracy in parts per
billion and optional output name bytes. Node identity is the structure
offset in this particular tree. The design has no architecture-specific
clock operation, user ABI change or core language extension.

## TK-DRIVER-FIXED-CLOCK-001

Inspect the complete compatible list. A missing, malformed or unrelated
list selects no fixed clock. The ordinary node view distinguishes these
cases. If a valid list mentions `fixed-clock` alongside other entries,
report the incompatible list rather than accepting a fallback as this
specific binding. Use the same rule for a repeated identifier.

The [decoder](../kernel/firmware/device-tree.t) exposes `fixed-clock`
for a single target. Its result is `OtherBinding` for a non-match,
`FixedRate` on success or the first failing check below. The hosted
report collects matching nodes in tree order, including disabled nodes
and nodes without a phandle.

| Field | Accepted representation | Diagnostic |
| --- | --- | --- |
| compatible | One fixed clock identifier | `MixedClockIdentifiers` |
| #clock-cells | One cell equal to zero | `MissingClockCells` or `InvalidClockCells` |
| clock-frequency | One or two big-endian cells, preserving the complete unsigned value | `MissingFrequency` or `InvalidFrequency` |
| clock-accuracy | Absent or one unsigned cell | `InvalidAccuracy` |
| clock-output-names | Absent or one nonempty terminated printable ASCII name | `InvalidOutputName` |
| Other properties | The current profile also admits status, phandle and linux,phandle | `UnsupportedClockProperty` |

This deliberately limited property set and string repertoire describe the
current Topal profile. An unsupported extension remains available in the
raw tree. Presence of a zero frequency or accuracy differs from absence.
Do not coerce a frequency into the native word size or use a zero rate as
a time divisor.

The public decoder takes the property table from `decode` and an owner
offset from the same validated tree. A requester
follows the existing clock reference by target offset, preserving property
order and every repeated request. A successfully parsed argument list with
a nonzero provider width still fails this binding. An invalid provider
description supplies no rate and cannot become a waiting driver merely
because the phandle resolved.

The provider's local availability, its ancestors, handle validity and live
readiness are separate checks. Retain the [dependency policy](firmware-dependencies.md)
and [wait graph](firmware-dependency-graph.md). Keep driver access restricted
to the selected service. The [fixed clock registry](fixed-clock-registry.md)
owns service generations, acquisition records and rate queries. The
description alone cannot establish lifetime or publish an endpoint.

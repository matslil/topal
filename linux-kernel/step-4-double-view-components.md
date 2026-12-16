# Double-fault compiler component checks

The [TK-DEC-319 design](design/double-fault-native-qualification.md) calls for
five distinct diagnostic roles. The [test-only compiler code](../src/topal-compiler/src/systems_boot_domain_double_native.rs)
constructs the objects and checks their relationships. This covers the component
part of `TOPAL-SYSTEMS-BOOT-DOMAIN-DOUBLE-FAULT-NATIVE-001`. No new kernel image
was linked or booted.

## What was checked

The [Rust tests](../src/topal-compiler/src/systems_boot_domain_double_native_tests.rs)
derive owners from the existing checked source. They preserve the USER handshake,
check snapshot and zero validation before the first write, and require the
prepared view to be checked before invoking the diagnostic. They reject
inconsistent owner pins, ambiguous template changes, invalid call relationships
and stack estimates that are missing, zero, overflowing or too large.

The constructor and runtime require different inspectors from their original
USER counterparts. The runtime keeps the original descriptor and ownership
checks and validates the additional table after the existing route check.
The [runner](tools/user-memory/run_double_fault_component.py) checks the
probe against the separately built [unselected component](step-4-double-fault-component.md)
and the vectors against the [previous retained-entry result](step-4-retained-native.md).
Only their diagnostic role labels differ in those reports.

| Component | Conservative stack use | Available |
| --- | ---: | ---: |
| Constructor including abort allowance | 6,839 bytes | 8,192 bytes |
| Runtime and entry adapter | 1,599 + 64 = 1,663 bytes | 3,968 bytes |

These are bounds from the unlinked objects. Final placement, references and
the complete linked call graph still require review.

## Validation

See the [run summary](tools/user-memory/results/stage-4-double-view-components.json)
and [reproduction commands](tools/user-memory/README.md). Both final runs
checked the same 1,024 inputs before and after execution. The summary digests
for the source map and case map use UTF-8 JSON with sorted keys, compact
separators and no trailing newline. Full logs and individual captures reside
in the local lab cache.

* **563 selected tests passed** across 55 compiler, 425 USER-memory and 83
  process-memory tests. The 34 ignored Rust cases retained their previous
  identities. They are excluded from the pass count. Library checking,
  formatting, Rust file sizes and whitespace passed. The library check
  reported the same 20 warnings as the preceding retained-entry baseline.
* The final check took 70.95 seconds under a 1,455 MiB cap. Peak use was
  1,482,719,232 bytes with zero memory-limit events. A first successful
  retry reached the cap before the report checks were strengthened. The
  two runs produced identical component reports.
* The 14 offline replays matched all earlier summaries, negative controls
  and artifact records. Replay took 112.32 seconds under a 1,043 MiB cap
  and recorded 14,332 memory-limit events. Both final runs used zero swap
  and had zero out-of-memory events.

## Remaining work

Risk remains high for activation. Single-agent review covered preserved
checks, object roles, call relationships, stack arithmetic and the difference
between saved observations and live evidence. Before a guest run, verify the
private image selection, final linked bytes and references, owner lifetime,
local admission and observation limits. Fresh VM evidence must establish
hardware delivery, record publication before acknowledgment, both participants,
coordinator completion and post-detach halt. Public initialization remains
disabled. The [Step 4 Linux acceptance goals](step-4-status.md) remain open.

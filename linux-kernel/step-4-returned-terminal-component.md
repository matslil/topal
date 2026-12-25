# Returned terminal admission component

`TK-DEC-312` implements `TOPAL-SYSTEMS-BOOT-DOMAIN-RETURNED-TERMINAL-001`
under `TOPAL-REQ-SYSTEMS-KERNEL-IMAGE-001` and
`TOPAL-COMP-SYSTEMS-KERNEL-IMAGE-001`. The
[design](design/returned-terminal-component.md) extends one-shot selection with
the local terminal protocol. Standing systems-only authorization applies; core
language meaning is unchanged. This stage selects no image and launches no VM.

Only a winning selector reaches the new route. It checks caching, BSP identity,
route and frame, repeats the complete independent view before new record access,
then binds the full selected header, retained image/session/domain, initial
invocation, producer, all five owners, complete 624-byte controller, return site,
104-byte retirement, root and successful result. It recaptures twelve local
controls, validates their scalar interpretation and initializes word 12 to
private purpose 5. It compares the saved adapter-end SP without dereferencing it.

The admitted route preserves first reason, poisons, publishes the complete
existing terminal record and then acknowledges BSP before the existing
notification/wait protocol. Failed selection forwards to the unchanged handler.
Failed local admission after selection parks without fallback, poison, record or
ack. Selection stays consumed at phase 6. There is no return, retry, reset,
reclamation, owner release or restart authority.

## Component and host evidence

The closed compiler component preserves all **51 preceding functions'**
machine bytes, canonical relocation targets/addends/flags, call graphs and stack
frames. Independent view and selector inspections retain their no-record and
no-terminal-publication closures. Three source-built bad objects test an early
context poison call, a direct ack store and selector poisoning. Older raw/view/
selector inspectors refuse the new component and adapter. Actual link preparation
refuses both new roles, including the otherwise more permissive test policy.

Complete adapter/runtime uses **3559 / 4096 stack bytes**. No limit is raised;
constructor generation, image-plan selection and public link policy are unchanged.
This stage does not reconstruct or execute a new kernel image.

An ordinary source-built host harness executes the actual selector atomics,
producer predicates, terminal branch and local context routine with explicitly
assumed view, header/owner, controller, CPU and route helpers. **19 cases** cover
success, unknown view, expired/already selected phases, stale invocation/return/
SP/root/result, invalid caching/member/route/frame, failed second view, selected
binding rejection and recaptured scalar/control rejection. It checks complete
purpose initialization and record-before-ack-before-notification ordering.
Three further source-built host programs with wrong purpose, early ack or a
local scalar bypass must fail. These host results do not establish actual owners,
privileged controls, native exception entry, real terminal acknowledgment or halt.

## Qualification and resource audit

The [bounded runner](tools/user-memory/run_returned_terminal_component.py)
passes **41 selected compiler tests**, **394 USER-memory tests**, **83 process-
memory tests**, non-test compiler checking, formatting, Rust size and whitespace
over **978 unchanged inputs** in **28.35 seconds**.
Peak/cap is **73764864 / 1436549120 bytes**,
with zero swap and zero max/OOM events. Per-command memory samples are retained.
The [receipt](tools/user-memory/results/stage-4-returned-terminal-component.json)
binds source identities, commands, component/host artifacts and the failed first
cohort separately. Selected validation is not full-workspace acceptance.

The first cohort's commands and tests all exited successfully, but its stricter
resource audit failed after the cgroup reached its cap, with no OOM kill. That
cohort remains failed. Per-command memory diagnostics were then added; no kernel
or compiler behavior or resource pass criterion changed. The repeat used a
1370-MiB requested cap, no larger than the first actual cap, and passed. The first
run lacks per-command memory samples, so its exact pressure source is unresolved;
no AI-safeguard explanation follows from this resource event.

## Review and remaining native acceptance

Risk is high because incomplete or foreign context could otherwise publish a
terminal acknowledgment. One agent reviewed selection ownership, repeated
independent view, whole owners and producer binding, initialized purpose, call/
reference closure, publication order, stack accounting and unchanged link gates.
Human merge remains required in the existing Step 4 PR.

Next add explicitly private qualification fixtures and execute all four original
native cases: healthy open/close, admitted returned failure, earlier completed-
marker cleanup/return rejection and expired failed-effect rejection. Use actual
first-party compiler/provider fault sites and ordinary error arguments, with
unchanged pinned applications and no debugger state injection. All four remain
activation blockers. Public initialization, general asynchronous/reentry/
firmware/lifetime/alias/future-writer protection and the full Linux UAPI/DTS/
distribution/CLI/Docker/Podman/VM-host replacement goal remain unfinished.

Reproduce through `scripts/run_bounded.py --memory-limit 1370M -- python3 -B
linux-kernel/tools/user-memory/run_returned_terminal_component.py NEW_OUTPUT`,
where the output is a new directory under `linux-kernel/.cache/x86_64`.

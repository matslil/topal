# Native current-context admission at terminal entry

`TK-DEC-300` moves selected current-context checks into the retained-domain
failure handler before terminal acknowledgment. Previously the private fixture
checked adopted controls and descriptor state externally while the handler
relied on earlier route readiness. The handler now requires an actual matching
local capture, complete owned frame and retained participant/session binding.
It publishes that capture with its first immutable terminal record before ack.

`TOPAL-REQ-SYSTEMS-KERNEL-IMAGE-001` and
`TOPAL-COMP-SYSTEMS-KERNEL-IMAGE-001` connect through the
[systems design](design/boot-domain-context.md) and
`TOPAL-SYSTEMS-BOOT-DOMAIN-CONTEXT-001` to the
[native generator](../src/topal-compiler/src/systems_boot_domain_context.rs),
[capture/check code](../src/topal-compiler/src/runtime/kernel_boot_domain_context.ll),
[whole-owner adapter](../src/topal-compiler/src/runtime/kernel_boot_domain_context_user.ll),
[native tests](../src/topal-compiler/src/systems_boot_domain_native_tests.rs),
[hardware/capture reader](tools/user-memory/boot_domain_context.py) and
[rejection reader](tools/user-memory/boot_domain_context_rejection.py).
Standing systems-only authorization applies; core-language meaning is unchanged.

## Admission and retained captures

The handler first checks its cache mode, discovered membership and prior route
readiness, then validates the exact normalized owned IST frame before following
frame words. Its local capture records CR0/CR3/CR4, EFER, GDT/IDT bases and limits,
task selector, current CS/SS, flags and the admitted purpose. The selected
bootstrap, AP and source USER purposes bind their actual producers' controls;
legitimate USER write-protection, OS SIMD, NX and syscall changes remain explicit.
Current IST selectors (CS 16, SS 0) remain distinct from the saved kernel or USER
selectors. Scalar entry does not access application TLS or floating-point state.

Retained journal/inventory/entry/exception/vector identities, epoch and complete
membership must match. The source USER case resolves all five actual compiled
whole-owner bindings through the complete existing owner validator: bootstrap,
hierarchy, low leaf, image and stack. Issuer/identity/generation, registry, pins,
every cell and speculative barriers are preserved. The current root, published
handoff and both stack leaves must match the actual retained owners. Numeric
root/stack words cannot create ownership. The original USER validator is unchanged.

The runtime's owner-validation failure parks directly. It does not call through
the constructor's abort path and recurse back into the runtime. Closed function
and import sets, direct-call graphs, architectural-site inspection and conservative
stack bounds apply to both scalar and source-owner variants. The inline flags
read has an explicit additional stack-word allowance. No allowance is increased.

Thirteen capture words accompany the first terminal record. Independent replay
compares them with hardware register/descriptor observations and checks their
immutability through later events. A readiness bit, debugger suspension or
successful controller delivery cannot supply the missing native check.

## Actual rejection with pending membership

A compiler-owned negative fixture makes the AP select the valid retained
bootstrap root instead of its admitted participant root before its real `UD2`.
No application binary is patched and no debugger state is injected. Read-only
breakpoints observe the actual probe, hardware fault frame and rejection path.
The AP cannot publish a failure record or terminal acknowledgment from that
unqualified context. Its unknown participation remains pending.

The BSP reaches its bounded constructor failure, retains the first qualified
reason and enters its own matching terminal route through self-notification.
The reason records the coordinator's failure, rather than inventing an earlier
unobserved AP cause. Delivery of the later peer NMI is observed separately from
the AP's second rejected entry. The coordinator's finite deadline/guard route
retains poison, complete two-member inventory and all supporting owners.
The final saved counter is 100,018,483 ticks after the notifier's start against
its 100,000,000-tick span, independently confirming deadline expiry in this run.

After debugger detach, the same running VM reaches hardware HLT on both CPUs.
Only one participant has acknowledged matching terminal entry; the AP remains
pending and domain completion remains false. This native counterexample shows
why hardware halt cannot substitute for acknowledgment or grant reclamation.
The healthy, kernel-fault and actual USER-interruption cases remain separate
native protocols with independent readbacks.

## Validation and review

The frozen cohort passes **46 leaf commands over 1,075 unchanged inputs** in
**2,965.39 seconds**, including **twelve VM protocols**: four current
cases and the eight preceding continuation, entry, backing and startup cases.
Current independent readbacks reject **98 altered saved records**: 40 kernel,
45 USER and 13 rejected-context controls. Those controls do not mutate a VM.

Seven compiler-component tests pass. The broader matrix passes **661 frontend,
263 semantics and 434 memory-model tests** (351 USER-memory, including the five
new capture-reader tests, and 83 process-memory), plus provider/owner/layout,
public-refusal, default-ABI, locked workspace/all-target, formatting and source
size checks. Fifteen existing failure-order model tests are included in the
USER-memory total and are also selected separately. Ignored unit appearances
are not counted as native executions.

The constructor's conservative bound is **6,487 / 8,192 bytes**
for healthy/kernel/rejection modes and **6,727 / 8,192 bytes**
for USER mode, including the imported runtime's full 4,096-byte allowance.
The runtime bounds are **1,311 / 4,096 bytes** and
**1,535 / 4,096 bytes**, respectively. They include the
normalized hardware frame/alignment/call word and the additional 8-byte inline
flags-read temporary. Existing stack allowances remain unchanged.

| Profile | Kernel bytes | Kernel SHA-256 |
| --- | --- | --- |
| healthy | 1906064 | `82262d0357f0c61502747a15319204036a27cb128a9ce25251177f6c86301e66` |
| kernel-fault | 1906064 | `3de4d4705a3c82a51b740d6c4e428daea82d6065520ec1dc8ebc10be13c70ce3` |
| userspace-fault | 1909920 | `fdd5c99531da5c1a46f0ac6a690b2c8c410ccd63d3b443599a29e356d993d693` |
| unqualified-root | 1906064 | `d0f89a5a7455cf4477688bed7b5236b5bcc6cf4807cf906302eca8030d754306` |

All eight preceding native kernel/boot-image pairs preserve their recorded bytes,
as does the legacy build-only kernel. The current private domain images change
because they now contain the handler's admission checks and rejection probe.
Peak/limit is **2,053,341,184 / 2,184,953,856 bytes**,
with **0 maximum-limit events**, zero OOM events/kills and zero
validation swap. The bounded resource wrapper and host protections remain in force.

The [receipt](tools/user-memory/results/stage-4-boot-domain-context.json) retains
the frozen inputs, commands/logs, linked objects, native captures, independent
readbacks and evidence hashes. Altered saved records and Python tests are
identified separately from actual native execution and rejection.

Risk is high because local interpretation, exception stacks, concurrent failure
and ownership interact. Single-agent ABI, ownership/security-invariant and
observer/replay reviews are supported by separate hardware/ELF/frame parsing,
native positive and rejection paths and altered-record controls. Human PR review
remains required. Existing recovery gates, host boundaries and source/public
refusal remain intact.

## Included-module formatting and final image identity

The frozen cohort's implementation is preserved in
[commit `c065bbb`](https://github.com/matslil/topal/commit/c065bbb01265945a0eff13f22b384774cc46c00c).
An additional direct formatter check exposed seven boot-test module files
outside Cargo's `include!` module walk. The follow-up formats those files and
adds the companion module to the explicit formatter gate. Six Rust files have
layout-only changes; the seventh also expands the build-only reconstruction
driver. The validation runner's formatter command is the eighth changed input.
No native runtime template, original USER validator or source-language rule changes.

On the final sources, **ten additional bounded commands pass**: explicit
included-module formatting, seven compiler-component tests, four separate
build-only reconstructions, default-ABI, workspace/all-target, Cargo formatting
and Rust source-size checks. These commands run no VM. All **ten closed artifact
identities per profile** match the frozen native runs exactly, including each
complete kernel and boot image, Root, constructor/runtime/vector/bridge objects
and final binding contracts. This transfers the native evidence to identical
guest payloads without claiming another VM execution.
Actual initramfs images, delivered test ELFs and root-owner bindings also match
across all four profiles. The source-image facts agree; intermediate link-product
hashes are retained separately as build metadata.

The receipt separately binds the original frozen inputs, eight post-validation
source changes, final reporting files, all four reconstruction records and both
sets of commands. A final independent replay rechecks retained native frames,
owners, serial output, QMP records and all 98 altered-record controls. The
original 46-command cohort remains distinct from these final maintenance checks.

## Remaining acceptance boundaries

This qualifies selected native admission/rejection paths in the explicit pinned
two-CPU private fixture. It does not create a source-publishable current-context
witness or enable public `InitializeBootParticipants`. It does not intercept
every provider fatal or BSP exception. Continuous memory-attribute/writer lifetime,
other current/restorable roots, firmware, asynchronous reentry and effective
all-root/alias permissions remain acceptance obligations. The scalar check is
not a claim to capture or restore every CPU, TLS or floating-point register.

Original Linux UAPI, DTS, distribution, Docker/Podman and VM-host kernel-replacement
acceptance remains unfinished. Neither a capture, terminal record, rejection nor
HLT observation authorizes owner reclamation, retry, restart or protected execution.

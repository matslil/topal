# Separate hardware landing from retained exception storage

`TK-DEC-316` refines the existing [retained failure contract](boot-domain-failure.md)
under standing systems-only authorization. Core-language meaning does not change.
The [preceding native cases](record-reentry-qualification.md) use different IST
stacks for the original NMI and the nested ordinary exception. They do not
qualify reentry on the same IST.

The pinned QEMU [64-bit interrupt implementation](https://github.com/qemu/qemu/blob/v10.2.2/target/i386/tcg/seg_helper.c)
reloads the selected TSS stack pointer on each IST entry, aligns it and writes
SS, RSP, flags, CS, RIP and any hardware error code. It does not allocate a
fresh nested frame below the interrupted handler. The
[Linux stack documentation](https://docs.kernel.org/arch/x86/kernel-stacks.html)
also identifies the nesting limitation and describes changing IST pointers for
nested debug exceptions. Existing table ownership alone does not prevent reuse.

## Selected component

Keep each existing owned 4096-byte exception region, but reserve its highest
128 bytes exclusively for hardware landing and the small entry shim. Move the
seven-word normalized frame from `top - 56` to `top - 184` before entering any
compiled adapter or runtime. Compiled calls use only the lower 3968-byte region.
The original landing frame becomes disposable only after the complete copy;
the retained copy and interrupted compiled frames remain live and immutable
when another exception lands above them.

Each vector establishes clear DF/IF, normalizes the pinned error convention,
preserves the raw interrupted R15 argument and jumps to a common shim. Its
reference-free leaf checks the normalized saved SS before any retained write.
Saved SS zero identifies an unsupported nested source in this private profile:
hardware IST entry has loaded current SS zero, whereas the supported original
kernel/user source frames have their independently checked nonzero selectors.
The leaf returns zero without copying in that case. The shim enters a local
CLI/HLT loop without calling compiled code, resetting storage, accessing shared
records or publishing an acknowledgment. This is a rejection predicate, not
ownership or context admission. Nonzero saved SS still needs every existing
local frame/control/owner check after retention.

The leaf otherwise copies exactly seven words, without reading any pointer
contained in those words, and returns the retained frame address. The shim
then pivots/aligns the stack and calls the existing anchored adapter with that
frame and the preserved raw argument. Only one temporary return word, at
`top - 64`, is needed before retention. Repeated rejected entries may change
the landing region; they must not touch the first retained frame, live compiled
storage, first reason, record state, pending membership or any supporting owner.
No handler return, retry, reset, release or reclamation is introduced.

## Qualification and boundaries

The first increment is an **unselected component** with a distinct role. It
does not change existing vectors, constructors, frame validators, image plans
or production selection. The image linker must reject the new role. Exact
object checks must bind all 256 vectors, both error layouts, call/branch targets,
all seven copy offsets, register liveness, stack pivot/alignment, non-returning
fallback and the rejection path's lack of retained/shared writes or compiled
calls. Existing inspectors must refuse the new object.

Execute the exact ordinary copy/rejection leaf on host-owned data buffers, with
canaries around the source and destination, through a source-built C program.
Host execution must not enter the privileged shim, switch stacks or manufacture
native exception evidence. Deliberately malformed generated leaves must fail
the same harness. Preserve preceding image bytes and qualification readers.

Before a future image selection, qualify the changed complete stack budget and
frame geometry through every constructor, validator, adapter, record and reader.
Then require actual same-IST reentry after retention, including interrupted
publication and post-ack boundaries, exact retained-stack comparison, unchanged
record/ack semantics, bounded pending disposition and separate halt evidence.
Neither component checks nor the host leaf discharge those native obligations.

The copy interval itself is not qualified for arbitrary asynchronous same-IST
entry. Its instructions and memory need explicit fault-free backing, and event
classes that can still arrive there need independent storage or a separately
qualified platform treatment. An SS predicate cannot recover an already
overwritten original landing frame. NMI blocking, cleared IF or a fault-free
ordinary instruction sequence alone must not be generalized to machine checks,
firmware, debug or arbitrary hardware. Those remain acceptance blockers; the
retained-storage requirement is not weakened to permit their overwrite.

## Architecture mapping and review

The portable obligation is retaining a complete entry capture before ordinary
compiled work and disposing unsupported nesting without reusing live storage.
x86 IST landing, AArch64 exception-level saved registers and RISC-V trap CSRs
are different realizations; no x86 selector or byte count becomes a source-level
Topal element. Other providers must account for hardware overwriting their saved
state and their own early-entry windows rather than implement an x86 stack copy.

Risk is high. Review separately the authority/retention requirements, exact
object dataflow and references, source/destination bounds, register liveness,
non-returning control flow and evidence limits. All broader asynchronous,
firmware, continuous-lifetime, all-root/alias/future-writer protection and initial
Linux replacement obligations remain. Public initialization remains refused.

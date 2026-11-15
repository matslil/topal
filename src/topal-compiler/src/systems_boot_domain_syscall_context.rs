//! TOPAL-SYSTEMS-BOOT-DOMAIN-PROVIDER-FATAL-001: selected component only.
//! Explicit test-only construction/linking; no public or native qualification.
use crate::{CompileError, systems_user_extent::Owners};

pub(crate) const ROLE: &str = "boot-domain-syscall-runtime";
pub(crate) const CONSTRUCTOR_ROLE: &str = "boot-domain-syscall-constructor";

/// Explicit qualification selection only; no source or public plan creates it.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
#[repr(u64)]
pub(crate) enum Selection {
    Healthy = 0,
    BootstrapFatal = 1,
    SyscallFatal = 2,
    UnreadySecondary = 3,
    RejectedSyscallContext = 4,
}

pub(crate) const BOOTSTRAP_REASON: u32 = 30201;
pub(crate) const SYSCALL_REASON: u32 = 30202;

pub(crate) fn constructor_selected(selection: Selection) -> Result<String, CompileError> {
    if selection == Selection::UnreadySecondary {
        constructor_unready()
    } else {
        constructor()
    }
}

/// Keep the admitted peer parked on its owned stack until the BSP's real
/// fatal notification. The old USER-signal/fault constructor remains unchanged.
pub(crate) fn constructor() -> Result<String, CompileError> {
    let original = super::constructor::llvm(super::Mode::UserspaceFault);
    let from = "define internal void @p.domain.user_wait() nounwind noinline noreturn noredzone noimplicitfloat {\n  call void @p.fail(i64 611)\n  unreachable\n}\n";
    if original.matches(from).count() != 1 {
        return Err(CompileError::Tool(
            "E-SYSTEMS-BOOT-DOMAIN: missing exact secondary terminal disposition".into(),
        ));
    }
    Ok(original.replacen(from,
        "define internal void @p.domain.user_wait() nounwind noinline noreturn noredzone noimplicitfloat {\n  call void @p.park()\n  unreachable\n}\n", 1))
}

/// Selected negative component: fail locally at the first compiled AP entry,
/// before following producer state, publishing readiness or arriving. In
/// particular, this cannot call the shared abort route to qualify its own reads.
pub(crate) fn constructor_unready() -> Result<String, CompileError> {
    let mut text = constructor()?;
    let header = "define void @topal_x86_boot_participant_target_v1(i64 %base,i64 %slot) nounwind noinline noreturn noredzone noimplicitfloat {\n";
    if text.matches(header).count() != 1 {
        return Err(CompileError::Tool(
            "E-SYSTEMS-BOOT-DOMAIN: missing exact early secondary entry".into(),
        ));
    }
    let start = text.find(header).unwrap();
    let end = start
        + text[start..].find("\n}\n").ok_or_else(|| {
            CompileError::Tool("E-SYSTEMS-BOOT-DOMAIN: incomplete secondary entry".into())
        })?
        + 3;
    text.replace_range(
        start..end,
        &format!("{header}  call void @p.park()\n  unreachable\n}}\n"),
    );
    Ok(text)
}

const KERNEL_CONTEXT_BRANCH: &str = r#"  br i1 %bsp_ok,label %bsp_done,label %syscall_kernel
syscall_kernel:
  %sys0 = or i64 %boot0,65536
  %sys4 = or i64 %boot4,1536
  %syse = or i64 %boote,2049
  %sys0_ok = icmp eq i64 %cr0,%sys0
  %sys4_ok = icmp eq i64 %cr4,%sys4
  %syse_ok = icmp eq i64 %efer,%syse
  %sys_a = and i1 %sys0_ok,%sys4_ok
  %sys_b = and i1 %syse_ok,%kernel_frame
  %sys_controls = and i1 %sys_a,%sys_b
  br i1 %sys_controls,label %syscall_owner,label %bad
syscall_owner:
  %sys_owned = call i1 @d.syscall_kernel_context(i64 %cr3,i64 %saved_sp)
  br i1 %sys_owned,label %syscall_done,label %bad
syscall_done:
  call void @d.local_put(ptr %out,i64 12,i64 4)
  ret i1 true
"#;

pub(crate) fn runtime(owners: &Owners) -> Result<String, CompileError> {
    owners.validate()?;
    let original = super::context::llvm(Some(owners))?;
    let from = "  br i1 %bsp_ok,label %bsp_done,label %bad\n";
    if original.matches(from).count() != 1 {
        return Err(CompileError::Tool(
            "E-SYSTEMS-BOOT-DOMAIN: missing exact bootstrap context boundary".into(),
        ));
    }
    // Retain the original bootstrap and USER predicates and the complete
    // whole-owner implementation. Only this explicit component adds purpose4.
    let context = original.replacen(from, KERNEL_CONTEXT_BRANCH, 1);
    let (start, end) = super::super::image_contract::bootstrap_stack_range();
    // The actual static process producer maps this entire resource through
    // its first supervisor large leaf; reject a producer needing more leaves.
    if start >= end
        || end > 2_097_152
        || start % 4096 != 0
        || end % 4096 != 0
        || end - start < super::layout::STACK_BYTES
    {
        return Err(CompileError::Tool(
            "E-SYSTEMS-BOOT-DOMAIN: unqualified privileged stack producer".into(),
        ));
    }
    let body = include_str!("runtime/kernel_boot_domain_syscall_context.ll")
        .replace("{{STACK_START}}", &start.to_string())
        .replace("{{STACK_END}}", &end.to_string())
        .replace(
            "{{CONTINUATION_MIN}}",
            &(start + super::layout::STACK_BYTES).to_string(),
        )
        .replace(
            "{{CALL_STACK_BYTES}}",
            &super::layout::STACK_BYTES.to_string(),
        )
        .replace(
            "{{BOOTSTRAP_TOKEN}}",
            &(owners.bootstrap.slot * 24).to_string(),
        );
    if body.contains("{{") {
        return Err(CompileError::Tool(
            "E-SYSTEMS-BOOT-DOMAIN: unresolved syscall context producer".into(),
        ));
    }
    Ok(include_str!("runtime/kernel_boot_domain_failure.ll").to_owned() + &context + &body)
}

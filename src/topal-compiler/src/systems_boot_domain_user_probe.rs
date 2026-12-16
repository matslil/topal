//! Private native test handshake through an actual source-owned USER stack.
use crate::{CompileError, systems_user_extent::Owners};

pub(crate) const ROLE: &str = "boot-domain-user-constructor";

pub(crate) fn llvm(owners: &Owners) -> Result<String, CompileError> {
    owners.validate()?;
    let text = super::constructor::llvm(super::Mode::UserspaceFault);
    let stub = "define internal void @p.domain.user_wait() nounwind noinline noreturn noredzone noimplicitfloat {\n  call void @p.fail(i64 611)\n  unreachable\n}\n";
    assert_eq!(text.matches(stub).count(), 1);
    let original = include_str!("runtime/kernel_user_extent_target.ll");
    let start = original.find("define internal i64 @u.owner(").unwrap();
    let end = start
        + original[start..]
            .find("define internal i64 @u.static_owner(")
            .unwrap();
    // Reuse the complete existing whole-owner validator, including speculative
    // barriers, exact pins, issuer/generation, registry and every owned cell.
    // The original USER validator is not changed or replaced.
    let owner = original[start..end]
        .replace("@u.owner", "@p.domain.owner")
        .replace("@u.require", "@p.domain.owner_require");
    let body = include_str!("runtime/kernel_boot_domain_user_probe.ll")
        .replace(
            "{{ROOT_TOKEN_OFFSET}}",
            &(owners.roles[0].slot * 24).to_string(),
        )
        .replace(
            "{{STACK_TOKEN_OFFSET}}",
            &(owners.roles[3].slot * 24).to_string(),
        );
    Ok(text.replacen(stub, &body, 1) + &owner)
}

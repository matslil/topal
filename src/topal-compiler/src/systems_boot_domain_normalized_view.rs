//! TOPAL-SYSTEMS-BOOT-DOMAIN-RETURNED-VIEW-NATIVE-001. Explicit private fixture.
use crate::CompileError;

pub(crate) const ROLE: &str = "boot-domain-normalized-view-adapter";
pub(crate) const RESULT: &str = "topal_x86_boot_domain_view_result_v1";
pub(crate) const RULE: &str = "TOPAL-SYSTEMS-BOOT-DOMAIN-RETURNED-VIEW-NATIVE-001";

pub(crate) fn llvm() -> Result<String,CompileError> {
    let old=super::entry_anchor::llvm();
    let from=format!("  call void @{}(i64 %vector,i64 %frame,i64 %anchor)\n  call void @{}(i64 %vector,i64 %frame)",
        super::entry_anchor::OBSERVE,super::HANDLER);
    if old.matches(&from).count()!=1 {
        return Err(CompileError::Tool("E-SYSTEMS-NORMALIZED-VIEW: missing exact adapter boundary".into()));
    }
    let to=format!("  call void @{}(i64 %vector,i64 %frame,i64 %anchor)\n  %valid = call i1 @{}(i64 %vector,i64 %frame,i64 %anchor)\n  %word = zext i1 %valid to i64\n  call void @{RESULT}(i64 %vector,i64 %frame,i64 %anchor,i64 %word)\n  call void @{}(i64 %vector,i64 %frame)",
        super::entry_anchor::OBSERVE,super::returned_view::ENTRY,super::HANDLER);
    Ok(old.replacen(&from,&to,1)+&format!("\ndeclare i1 @{}(i64,i64,i64)\ndefine void @{RESULT}(i64 %vector,i64 %frame,i64 %anchor,i64 %result) nounwind noinline noredzone noimplicitfloat {{\n  call void asm sideeffect \"\",\"r,r,r,r,~{{memory}},~{{dirflag}},~{{fpsr}},~{{flags}}\"(i64 %vector,i64 %frame,i64 %anchor,i64 %result)\n  ret void\n}}\n",super::returned_view::ENTRY))
}

pub(crate) fn inspect(bytes: &[u8],disassembly: &str) -> Result<serde_json::Value,CompileError> {
    let mut proof=super::entry_anchor::inspect_with_view(bytes,disassembly)?;
    proof["normalized_view"]=contract();
    Ok(proof)
}

pub(crate) fn entry_contract() -> serde_json::Value {
    let mut c=super::entry_anchor::contract();
    c["schema"]="topal.boot-domain.normalized-view-entry.x86_64/1".into();
    c["rule"]=RULE.into();c["adapter_role"]=ROLE.into();c["raw_anchor_only"]=false.into();
    c
}

pub(crate) fn contract() -> serde_json::Value {
    serde_json::json!({"schema":"topal.boot-domain.normalized-view.x86_64/1","rule":RULE,
        "component_rule":"TOPAL-SYSTEMS-BOOT-DOMAIN-RETURNED-VIEW-001",
        "adapter":ROLE,"runtime":super::returned_view::ROLE,"entry":super::returned_view::ENTRY,
        "result_observer":RESULT,"snapshot":"e.snapshot","observe":"e.observe",
        "stages":["scalar","frame","owners","tables"],"record_lookup":false,
        "phase_consumption":false,"native_qualified":false,"returned_terminal_admission":false,
        "public_initialization":false})
}

#[cfg(test)]
#[path = "systems_boot_domain_normalized_view_tests.rs"]
mod tests;

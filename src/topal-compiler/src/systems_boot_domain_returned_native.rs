//! TOPAL-SYSTEMS-BOOT-DOMAIN-RETURNED-NATIVE-001. Qualification candidates only.
use crate::{CompileError, systems_user_extent::Owners};
pub(crate) const ROLE: &str = "boot-domain-returned-qualification-runtime";
pub(crate) const ADAPTER: &str = "boot-domain-returned-qualification-adapter";
pub(crate) const RULE: &str = "TOPAL-SYSTEMS-BOOT-DOMAIN-RETURNED-NATIVE-001";

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
#[repr(u64)]
pub(crate) enum Case {Healthy=0, Returned=1, Early=2, Expired=3}

pub(crate) fn runtime(owners: &Owners) -> Result<String,CompileError> {
    super::returned_terminal::runtime(owners)
}
pub(crate) fn adapter() -> Result<String,CompileError> {super::returned_terminal::adapter()}
pub(crate) fn inspect(bytes: &[u8], disassembly: &str) -> Result<serde_json::Value,CompileError> {
    let mut proof=super::returned_terminal::inspect(bytes,disassembly)?;
    proof["qualification_role"]=ROLE.into(); Ok(proof)
}
pub(crate) fn inspect_adapter(bytes: &[u8], disassembly: &str) -> Result<serde_json::Value,CompileError> {
    let mut proof=super::returned_terminal::inspect_adapter(bytes,disassembly)?;
    proof["qualification_role"]=ADAPTER.into(); Ok(proof)
}
pub(crate) fn contract(case: Case) -> serde_json::Value {
    serde_json::json!({"schema":"topal.boot-domain.returned-native-candidate.x86_64/1",
        "rule":RULE,"case":case as u64,"runtime":ROLE,"adapter":ADAPTER,
        "terminal_entry":super::returned_terminal::ENTRY,"purpose":5,"initial_invocation":1,"selector_attempts":1,
        "test_only":true,"image_selected":true,"native_qualified":false,
        "public_initialization":false,"production_qualified":false})
}
pub(crate) fn entry_contract() -> serde_json::Value {
    let mut c=super::entry_anchor::contract();
    c["schema"]="topal.boot-domain.returned-native-entry.x86_64/1".into();
    c["rule"]=RULE.into(); c["adapter_role"]=ADAPTER.into(); c
}

#[cfg(test)]
#[path = "systems_boot_domain_returned_native_tests.rs"]
mod tests;

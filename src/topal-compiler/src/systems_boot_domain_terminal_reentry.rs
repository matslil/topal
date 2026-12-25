//! TOPAL-SYSTEMS-BOOT-DOMAIN-TERMINAL-REENTRY-001. Private diagnostic only.
use crate::{CompileError,systems_user_extent::Owners};
use object::{Object,ObjectSection,ObjectSymbol};
pub(crate) const ROLE: &str="boot-domain-terminal-reentry-runtime";
pub(crate) const ADAPTER: &str="boot-domain-terminal-reentry-adapter";
pub(crate) const PROBE: &str="q.reentry";
pub(crate) const RULE: &str="TOPAL-SYSTEMS-BOOT-DOMAIN-TERMINAL-REENTRY-001";
pub(crate) const OBSERVE: &str="topal_x86_boot_domain_observe_v1";

pub(crate) fn runtime(owners: &Owners) -> Result<String,CompileError> {
    let text=super::returned_terminal::runtime(owners)?;
    let header=format!("define void @{OBSERVE}(i64 %kind,i64 %slot)");
    let start=text.find(&header).ok_or_else(||invalid("missing observation boundary"))?;
    let end=start+text[start..].find("\n}\n").ok_or_else(||invalid("missing observation end"))?+3;
    let replacement=format!("define void @{OBSERVE}(i64 %kind,i64 %slot) nounwind noinline noredzone noimplicitfloat {{\n  call void asm sideeffect \"\",\"~{{memory}},~{{dirflag}},~{{fpsr}},~{{flags}}\"()\n  %ack = icmp eq i64 %kind,3\n  %peer = icmp eq i64 %slot,1\n  %selected = and i1 %ack,%peer\n  br i1 %selected,label %probe,label %done\nprobe:\n  call void @{PROBE}()\n  unreachable\ndone:\n  ret void\n}}\n");
    Ok(text[..start].to_owned()+&replacement+&text[end..]+&format!(
        "\ndefine internal void @{PROBE}() nounwind noinline noreturn noredzone noimplicitfloat {{\n  call void asm sideeffect \"ud2\",\"~{{memory}},~{{dirflag}},~{{fpsr}},~{{flags}}\"()\n  unreachable\n}}\n"))
}

fn invalid(message: &str) -> CompileError {CompileError::Tool(format!("E-SYSTEMS-TERMINAL-REENTRY: {message}"))}

pub(crate) fn inspect(bytes: &[u8],disassembly: &str) -> Result<serde_json::Value,CompileError> {
    let mut proof=super::returned_terminal::inspect_with_reentry(bytes,disassembly)?;
    if proof["calls"][PROBE]!=serde_json::json!([]) || proof["calls"][OBSERVE]!=serde_json::json!([PROBE]) {
        return Err(invalid("changed post-ack diagnostic call boundary"));
    }
    for (name,children) in proof["calls"].as_object().ok_or_else(||invalid("missing graph"))? {
        if name!=OBSERVE && children.as_array().ok_or_else(||invalid("invalid graph"))?.iter().any(|v|v==PROBE) {
            return Err(invalid("probe has a caller outside the post-ack observation boundary"));
        }
    }
    let file=object::File::parse(bytes).map_err(|e|invalid(&e.to_string()))?;
    let symbol=file.symbol_by_name(PROBE).ok_or_else(||invalid("missing probe"))?;
    let section=file.section_by_index(symbol.section_index().ok_or_else(||invalid("missing probe section"))?)
        .map_err(|e|invalid(&e.to_string()))?;
    if symbol.address()!=0 || symbol.size()!=6 || section.data().map_err(|e|invalid(&e.to_string()))?!=[0x55,0x48,0x89,0xe5,0x0f,0x0b]
        || section.relocations().next().is_some() {
        return Err(invalid("probe must be the exact frame prologue and one UD2, with no references"));
    }
    proof["qualification_role"]=ROLE.into();proof["terminal_reentry"]=contract();Ok(proof)
}

pub(crate) fn adapter() -> Result<String,CompileError> {super::returned_terminal::adapter()}
pub(crate) fn inspect_adapter(bytes: &[u8],disassembly: &str) -> Result<serde_json::Value,CompileError> {
    let mut proof=super::returned_terminal::inspect_adapter(bytes,disassembly)?;
    proof["qualification_role"]=ADAPTER.into();proof["terminal_reentry"]=contract();Ok(proof)
}
pub(crate) fn entry_contract() -> serde_json::Value {
    let mut c=super::entry_anchor::contract();
    c["schema"]="topal.boot-domain.terminal-reentry-entry.x86_64/1".into();
    c["rule"]=RULE.into();c["adapter_role"]=ADAPTER.into();c
}
pub(crate) fn contract() -> serde_json::Value {
    serde_json::json!({"schema":"topal.boot-domain.terminal-reentry.x86_64/1","rule":RULE,
        "runtime":ROLE,"adapter":ADAPTER,"probe":PROBE,"observer":OBSERVE,"kind":3,"slot":1,
        "original_case":1,"test_only":true,"shared_probe_effects":false,"native_qualified":false,
        "public_initialization":false,"production_qualified":false})
}

#[cfg(test)]
#[path = "systems_boot_domain_terminal_reentry_tests.rs"]
mod tests;

//! TOPAL-SYSTEMS-BOOT-DOMAIN-PHASE-SELECTION-001. No terminal admission.
use crate::{CompileError,systems_user_extent::Owners};
use super::inspection::Reentry;
use object::{Object,ObjectSection,ObjectSymbol,RelocationTarget,SymbolKind};
pub(crate) const ROLE: &str="boot-domain-returned-phase-runtime";
pub(crate) const ADAPTER: &str="boot-domain-phase-selector-adapter";
pub(crate) const ENTRY: &str="topal_x86_returned_phase_select_v1";
pub(crate) const RESULT: &str="topal_x86_boot_domain_phase_result_v1";
pub(crate) const RULE: &str="TOPAL-SYSTEMS-BOOT-DOMAIN-PHASE-SELECTION-001";
pub(crate) const FUNCTIONS: [&str;3]=["r.observe","r.bindings",ENTRY];

pub(crate) fn runtime(owners: &Owners) -> Result<String,CompileError> {
    let (_,end)=super::super::image_contract::bootstrap_stack_range();
    Ok(super::returned_view::runtime(owners)?+&include_str!("runtime/kernel_boot_domain_phase_selection.ll")
        .replace("{{STACK_END}}",&end.to_string()))
}

pub(crate) fn adapter() -> Result<String,CompileError> {
    let old=super::entry_anchor::llvm();
    let from=format!("  call void @{}(i64 %vector,i64 %frame,i64 %anchor)\n  call void @{}(i64 %vector,i64 %frame)",
        super::entry_anchor::OBSERVE,super::HANDLER);
    if old.matches(&from).count()!=1 {return Err(CompileError::Tool("E-SYSTEMS-PHASE-SELECTION: missing adapter boundary".into()));}
    let mut body=format!("  call void @{}(i64 %vector,i64 %frame,i64 %anchor)\n",super::entry_anchor::OBSERVE);
    for attempt in 0..2 {
        body+=&format!("  %valid{attempt} = call i1 @{ENTRY}(i64 %vector,i64 %frame,i64 %anchor)\n  %word{attempt} = zext i1 %valid{attempt} to i64\n  call void @{RESULT}(i64 {attempt},i64 %vector,i64 %frame,i64 %anchor,i64 %word{attempt})\n");
    }
    body+=&format!("  call void @{}(i64 %vector,i64 %frame)",super::HANDLER);
    Ok(old.replacen(&from,&body,1)+&format!("\ndeclare i1 @{ENTRY}(i64,i64,i64)\ndefine void @{RESULT}(i64 %attempt,i64 %vector,i64 %frame,i64 %anchor,i64 %result) nounwind noinline noredzone noimplicitfloat {{\n  call void asm sideeffect \"\",\"r,r,r,r,r,~{{memory}},~{{dirflag}},~{{fpsr}},~{{flags}}\"(i64 %attempt,i64 %vector,i64 %frame,i64 %anchor,i64 %result)\n  ret void\n}}\n"))
}

pub(crate) fn inspect_adapter(bytes: &[u8],disassembly: &str) -> Result<serde_json::Value,CompileError> {
    let mut proof=super::entry_anchor::inspect_with_phase(bytes,disassembly)?;
    proof["phase_selection"]=contract();Ok(proof)
}

pub(crate) fn inspect(bytes: &[u8],disassembly: &str) -> Result<serde_json::Value,CompileError> {
    inspect_selected(bytes,disassembly,false,Reentry::None)
}
pub(super) fn inspect_with_terminal(bytes: &[u8],disassembly: &str) -> Result<serde_json::Value,CompileError> {
    inspect_selected(bytes,disassembly,true,Reentry::None)
}
pub(super) fn inspect_with_reentry(bytes: &[u8],disassembly: &str) -> Result<serde_json::Value,CompileError> {
    inspect_selected(bytes,disassembly,true,Reentry::PostAck)
}
pub(super) fn inspect_with_record_reentry(bytes: &[u8],disassembly: &str) -> Result<serde_json::Value,CompileError> {
    inspect_selected(bytes,disassembly,true,Reentry::Record)
}
pub(super) fn inspect_with_retained_native(bytes: &[u8],disassembly: &str) -> Result<serde_json::Value,CompileError> {
    inspect_selected(bytes,disassembly,true,Reentry::Retained)
}
fn inspect_selected(bytes: &[u8],disassembly: &str,terminal: bool,reentry: Reentry) -> Result<serde_json::Value,CompileError> {
    let inspect=match reentry {
        Reentry::Retained=>super::returned_view::inspect_with_retained_native,
        Reentry::Record=>super::returned_view::inspect_with_record_reentry,
        Reentry::PostAck=>super::returned_view::inspect_with_reentry,
        Reentry::None=>if terminal {super::returned_view::inspect_with_terminal} else {super::returned_view::inspect_with_phase},
    };
    let mut proof=inspect(bytes,disassembly)?;
    let calls=proof["calls"].as_object().unwrap();
    let mut pending=vec![ENTRY];let mut seen=std::collections::BTreeSet::new();
    while let Some(name)=pending.pop() {
        if !seen.insert(name) {continue;}
        if ["v.put","v.transition","d.poison","d.store","d.or","d.record","d.record_context",
            "d.notify_and_wait","d.send",super::HANDLER,super::ABORT].contains(&name) {
            return Err(CompileError::Tool(format!("E-SYSTEMS-PHASE-SELECTION: forbidden selection effect {name}")));
        }
        pending.extend(calls[name].as_array().unwrap().iter().map(|v|v.as_str().unwrap()));
    }
    if ![super::returned_view::ENTRY,"r.bindings","v.header","e.owners","v.quiescent","v.word"].iter().all(|n|seen.contains(n)) {
        return Err(CompileError::Tool("E-SYSTEMS-PHASE-SELECTION: incomplete selection prerequisites".into()));
    }
    let file=object::File::parse(bytes).map_err(|e|CompileError::Tool(e.to_string()))?;
    for name in FUNCTIONS {
        let symbol=file.symbol_by_name(name).unwrap();
        let section=file.section_by_index(symbol.section_index().unwrap()).map_err(|e|CompileError::Tool(e.to_string()))?;
        let code=section.data().map_err(|e|CompileError::Tool(e.to_string()))?;
        for (offset,relocation) in section.relocations() {
            let RelocationTarget::Symbol(index)=relocation.target() else {
                return Err(CompileError::Tool("E-SYSTEMS-PHASE-SELECTION: unknown consumer reference".into()));
            };
            let target=file.symbol_by_index(index).map_err(|e|CompileError::Tool(e.to_string()))?;
            if target.kind()==SymbolKind::Section {
                // Only the direct local calls already checked by the common
                // closed-function inspector may use unnamed section symbols.
                if offset==0 || code.get(offset as usize-1)!=Some(&0xe8) || relocation.addend()!=-4 {
                    return Err(CompileError::Tool("E-SYSTEMS-PHASE-SELECTION: non-call section reference".into()));
                }
                continue;
            }
            let target=target.name().map_err(|e|CompileError::Tool(e.to_string()))?;
            if !seen.contains(target) && ![super::returned_resource::SYMBOL,super::returned_writers::PROCESS_RETURN].contains(&target) {
                return Err(CompileError::Tool(format!("E-SYSTEMS-PHASE-SELECTION: forbidden consumer reference {target}")));
            }
        }
    }
    let closure=serde_json::to_value(seen).unwrap();
    proof["phase_selection"]=contract();
    proof["phase_selection"]["reachable_functions"]=closure;
    Ok(proof)
}

pub(crate) fn entry_contract() -> serde_json::Value {
    let mut c=super::normalized_view::entry_contract();
    c["schema"]="topal.boot-domain.phase-selector-entry.x86_64/1".into();
    c["rule"]=RULE.into();c["adapter_role"]=ADAPTER.into();c
}
pub(crate) fn contract() -> serde_json::Value {
    serde_json::json!({"schema":"topal.boot-domain.phase-selection.x86_64/1","rule":RULE,
        "runtime":ROLE,"adapter":ADAPTER,"entry":ENTRY,"view":super::returned_view::ENTRY,
        "result_observer":RESULT,"observer":"r.observe","bindings":"r.bindings",
        "attempts":2,"expected_invocation":1,"candidate":4,"selected":6,
        "record_lookup":true,"phase_consumption":true,"native_qualified":false,
        "returned_terminal_admission":false,"public_initialization":false})
}

#[cfg(test)]
#[path = "systems_boot_domain_phase_selection_tests.rs"]
mod tests;

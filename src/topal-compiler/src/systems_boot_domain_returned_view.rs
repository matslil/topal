//! TOPAL-SYSTEMS-BOOT-DOMAIN-RETURNED-VIEW-001. Component, no native admission.
use crate::{CompileError, systems_user_extent::Owners};
use super::inspection::Reentry;
use object::{Object,ObjectSection,ObjectSymbol,RelocationTarget,SymbolKind};

pub(crate) const ROLE: &str = "boot-domain-returned-view-runtime";
pub(crate) const ENTRY: &str = "topal_x86_returned_entry_view_v1";
pub(crate) const FUNCTIONS: [&str;5] = ["e.snapshot","e.frame_snapshot","e.observe","e.owners",ENTRY];

fn checks(base: &str, values: &[(usize,String)], result: &str) -> String {
    let mut text=String::new();
    for (n,(index,want)) in values.iter().enumerate() {
        text+=&format!("  %w{n} = call i64 @d.local(ptr %{base},i64 {index})\n");
        let compared=if (*index==11 && base=="context") || (*index==4 && base=="words") {
            text+=&format!("  %masked{n} = and i64 %w{n},1792\n");
            format!("%masked{n}")
        } else {format!("%w{n}")};
        text+=&format!("  %eq{n} = icmp eq i64 {compared},{want}\n");
        let prior=if n==0 {"true".to_owned()} else {format!("%all{}",n-1)};
        let name=if n+1==values.len() {result.to_owned()} else {format!("all{n}")};
        text+=&format!("  %{name} = and i1 {prior},%eq{n}\n");
    }
    text
}

pub(super) fn component() -> Result<String,CompileError> {
    let (_,end)=super::super::image_contract::bootstrap_stack_range();
    let slot="ptrtoint (ptr @topal_x86_participant_slots_v1 to i64)";
    let controls=vec![(0,"2147549201".into()),(1,"%root".into()),(2,"32".into()),
        (3,"3328".into()),(4,format!("add (i64 {slot},i64 12288)")),
        (5,format!("add (i64 {slot},i64 20480)")),(6,"48".into()),(7,"63".into()),
        (8,"4095".into()),(9,"16".into()),(10,"0".into()),(11,"0".into())];
    let frame=vec![(0,"6".into()),(1,"0".into()),
        (2,format!("ptrtoint (ptr @{} to i64)",super::entry_anchor::FAULT)),
        (3,"16".into()),(4,"0".into()),(5,end.to_string()),(6,"24".into())];
    let text=include_str!("runtime/kernel_boot_domain_returned_view.ll")
        .replace("{{CONTROL_CHECKS}}",&checks("context",&controls,"controls"))
        .replace("{{FRAME_CHECKS}}",&checks("words",&frame,"frame_ok"));
    Ok(text)
}

pub(crate) fn runtime(owners: &Owners) -> Result<String,CompileError> {
    owners.validate()?;
    let text=component()?.replace("{{OWNER_BINDINGS}}",&super::returned_writers::owner_bindings(owners));
    if text.contains("{{") {return Err(CompileError::Tool("E-SYSTEMS-RETURNED-VIEW: unresolved bindings".into()));}
    Ok(super::returned_writers::runtime(owners,super::returned_writers::Selection::Healthy)?+&text)
}

pub(crate) fn inspect(bytes: &[u8],disassembly: &str) -> Result<serde_json::Value,CompileError> {
    inspect_selected(bytes,disassembly,false,false,Reentry::None)
}
pub(super) fn inspect_with_phase(bytes: &[u8],disassembly: &str) -> Result<serde_json::Value,CompileError> {
    inspect_selected(bytes,disassembly,true,false,Reentry::None)
}
pub(super) fn inspect_with_terminal(bytes: &[u8],disassembly: &str) -> Result<serde_json::Value,CompileError> {
    inspect_selected(bytes,disassembly,true,true,Reentry::None)
}
pub(super) fn inspect_with_reentry(bytes: &[u8],disassembly: &str) -> Result<serde_json::Value,CompileError> {
    inspect_selected(bytes,disassembly,true,true,Reentry::PostAck)
}
pub(super) fn inspect_with_record_reentry(bytes: &[u8],disassembly: &str) -> Result<serde_json::Value,CompileError> {
    inspect_selected(bytes,disassembly,true,true,Reentry::Record)
}
pub(super) fn inspect_with_retained_native(bytes: &[u8],disassembly: &str) -> Result<serde_json::Value,CompileError> {
    inspect_selected(bytes,disassembly,true,true,Reentry::Retained)
}
fn inspect_selected(bytes: &[u8],disassembly: &str,phase: bool,terminal: bool,reentry: Reentry) -> Result<serde_json::Value,CompileError> {
    let inspect=match reentry {
        Reentry::Retained=>super::inspection::inspect_retained_native_runtime,
        Reentry::Record=>super::inspection::inspect_record_reentry_runtime,
        Reentry::PostAck=>super::inspection::inspect_reentry_runtime,
        Reentry::None=>if terminal {super::inspection::inspect_terminal_runtime} else if phase {super::inspection::inspect_phase_runtime} else {super::inspection::inspect_returned_view_runtime},
    };
    let mut proof=inspect(bytes,disassembly)?;
    let calls=proof["calls"].as_object().ok_or_else(||CompileError::Tool("E-SYSTEMS-RETURNED-VIEW: absent graph".into()))?;
    let mut pending=vec![ENTRY];
    let mut seen=std::collections::BTreeSet::new();
    while let Some(name)=pending.pop() {
        if !seen.insert(name) {continue;}
        if ["v.word","v.put","v.transition","v.header","d.poison","d.record","d.record_context",
            "d.store","d.or","d.notify_and_wait","d.send",super::HANDLER,super::ABORT].contains(&name) {
            return Err(CompileError::Tool(format!("E-SYSTEMS-RETURNED-VIEW: forbidden view effect {name}")));
        }
        let children=calls.get(name).and_then(|v|v.as_array()).ok_or_else(||CompileError::Tool("E-SYSTEMS-RETURNED-VIEW: incomplete graph".into()))?;
        for child in children {
            pending.push(child.as_str().ok_or_else(||CompileError::Tool("E-SYSTEMS-RETURNED-VIEW: invalid call".into()))?);
        }
    }
    if !["e.snapshot","e.frame_snapshot","d.capture","d.context_bindings","d.owner","v.tables"].iter().all(|n|seen.contains(n)) {
        return Err(CompileError::Tool("E-SYSTEMS-RETURNED-VIEW: missing view prerequisite".into()));
    }
    // Call closure alone cannot catch a direct load of the record. Inspect
    // static references in every reachable function as a separate obligation.
    let file=object::File::parse(bytes).map_err(|e|CompileError::Tool(e.to_string()))?;
    let allowed=std::collections::BTreeSet::from([super::JOURNAL,
        "topal_x86_entry_experiment_v1","topal_x86_boot_processors_v1",
        "topal_x86_participant_slots_v1","topal_x86_participant_root_v1",
        "topal_x86_image_boot_observation_v1","topal_x86_boot_domain_vectors_v1",
        "topal_x86_frame_context_v1","topal_x86_frame_registry_v1",
        "topal_x86_frame_table_v1","topal_x86_frame_root_tokens_v1",super::entry_anchor::FAULT]);
    let mut references=std::collections::BTreeMap::new();
    for symbol in file.symbols().filter(|s|s.is_definition() && s.kind()==SymbolKind::Text) {
        let name=symbol.name().map_err(|e|CompileError::Tool(e.to_string()))?;
        if !seen.contains(name) {continue;}
        let section=file.section_by_index(symbol.section_index().ok_or_else(||CompileError::Tool(
            "E-SYSTEMS-RETURNED-VIEW: missing function section".into()))?).map_err(|e|CompileError::Tool(e.to_string()))?;
        let code=section.data().map_err(|e|CompileError::Tool(e.to_string()))?;
        let mut targets=std::collections::BTreeSet::new();
        for (offset,relocation) in section.relocations() {
            if offset<symbol.address() || offset>=symbol.address()+symbol.size() {continue;}
            let RelocationTarget::Symbol(index)=relocation.target() else {
                return Err(CompileError::Tool("E-SYSTEMS-RETURNED-VIEW: non-symbol view relocation".into()));
            };
            let target=file.symbol_by_index(index).map_err(|e|CompileError::Tool(e.to_string()))?;
            let target_name=if target.kind()==SymbolKind::Section {
                // LLVM represents local direct calls through unnamed section
                // symbols. The common call inspector has already checked their
                // relative relocation, entry offset and whole-function section.
                let callee=file.symbols().find(|s|s.is_definition() && s.kind()==SymbolKind::Text
                    && s.section_index()==target.section_index() && s.address()==0)
                    .ok_or_else(||CompileError::Tool("E-SYSTEMS-RETURNED-VIEW: unknown section reference".into()))?;
                if offset==0 || code.get(offset as usize-1)!=Some(&0xe8) || relocation.addend()!=-4 {
                    return Err(CompileError::Tool("E-SYSTEMS-RETURNED-VIEW: non-call section reference".into()));
                }
                callee.name().map_err(|e|CompileError::Tool(e.to_string()))?
            } else {target.name().map_err(|e|CompileError::Tool(e.to_string()))?};
            if !seen.contains(target_name) && !allowed.contains(target_name) {
                return Err(CompileError::Tool(format!("E-SYSTEMS-RETURNED-VIEW: forbidden view reference {target_name}")));
            }
            targets.insert(target_name.to_owned());
        }
        references.insert(name.to_owned(),targets);
    }
    let closure=serde_json::to_value(&seen).map_err(|e|CompileError::Tool(e.to_string()))?;
    proof["returned_view"]=contract();
    proof["returned_view"]["reachable_functions"]=closure;
    proof["returned_view"]["static_references"]=serde_json::to_value(&references).map_err(|e|CompileError::Tool(e.to_string()))?;
    Ok(proof)
}

pub(crate) fn contract() -> serde_json::Value {
    serde_json::json!({"schema":"topal.boot-domain.returned-view-component.x86_64/1",
        "rule":"TOPAL-SYSTEMS-BOOT-DOMAIN-RETURNED-VIEW-001","role":ROLE,"entry":ENTRY,
        "current_ss":0,"saved_ss":24,"frame_words":7,"bootstrap_words":2560,"owners":5,
        "record_lookup":false,"phase_consumption":false,"linked_entry_qualified":false,
        "native_execution":false,"returned_terminal_admission":false,"public_initialization":false})
}

#[cfg(test)]
#[path = "systems_boot_domain_returned_view_tests.rs"]
mod tests;

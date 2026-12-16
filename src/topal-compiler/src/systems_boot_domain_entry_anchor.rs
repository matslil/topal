//! TOPAL-SYSTEMS-BOOT-DOMAIN-ENTRY-ANCHOR-001: raw argument ABI, no admission.
use crate::CompileError;
use object::{Object, ObjectSymbol, SymbolKind};
use std::collections::BTreeSet;

pub(crate) const VECTOR_ROLE: &str = "boot-domain-anchored-fault-entry";
pub(crate) const ROLE: &str = "boot-domain-root-anchor-adapter";
pub(crate) const CONSTRUCTOR_ROLE: &str = "boot-domain-entry-anchor-constructor";
pub(crate) const PRESERVE: &str = "topal_x86_boot_domain_anchor_preserve_gate_v1";
pub(crate) const ENTRY: &str = "topal_x86_boot_domain_anchored_entry_v1";
pub(crate) const OBSERVE: &str = "topal_x86_boot_domain_anchor_observe_v1";
pub(crate) const FAULT: &str = "topal_x86_returned_entry_anchor_fault_v1";

pub(crate) fn vectors() -> Result<Vec<u8>, CompileError> {
    super::anchored_vector_object()
}

pub(crate) fn inspect_vectors(bytes: &[u8]) -> Result<serde_json::Value, CompileError> {
    if bytes != vectors()?.as_slice() {
        return Err(CompileError::Tool("E-SYSTEMS-ENTRY-ANCHOR: changed anchored vectors".into()));
    }
    Ok(serde_json::json!({"role":VECTOR_ROLE,"object_sha256":crate::artifact::sha256(bytes),
        "schema":"topal.boot-domain.entry-anchor-vectors.x86_64/1",
        "vectors":256,"stride":32,"frame_words":7,"argument_register":"rdx",
        "interrupted_register":"r15","entry":ENTRY,"native_execution":false,
        "live_ownership_certified":false,"returned_terminal_admission":false}))
}

pub(crate) fn llvm() -> String {
    format!("target datalayout = \"{}\"\ntarget triple = \"x86_64-unknown-none\"\n{}",
        crate::X86_SYSTEMS_DATA_LAYOUT,include_str!("runtime/kernel_boot_domain_entry_anchor.ll"))
}

pub(crate) fn constructor(plan: &crate::systems_image_backing::Plan) -> Result<String,CompileError> {
    if !plan.has_entry_anchor() {
        return Err(CompileError::Tool("E-SYSTEMS-ENTRY-ANCHOR: explicit gate selection required".into()));
    }
    let text=super::returned_content::constructor(plan)?;
    let from="  %preserve = and i1 %bsp,%other\n";
    if text.matches(from).count()!=1 {
        return Err(CompileError::Tool("E-SYSTEMS-ENTRY-ANCHOR: missing exact BSP gate policy".into()));
    }
    Ok(text.replacen(from,&format!("  %preserve = call i1 @{PRESERVE}(i64 %v,i1 %bsp,i1 %other)\n"),1)
        +&format!("\ndeclare i1 @{PRESERVE}(i64,i1,i1)\n"))
}

pub(crate) fn inspect(bytes: &[u8],disassembly: &str) -> Result<serde_json::Value,CompileError> {
    inspect_selected(bytes,disassembly,false,false,false)
}

pub(super) fn inspect_with_view(bytes: &[u8],disassembly: &str) -> Result<serde_json::Value,CompileError> {
    inspect_selected(bytes,disassembly,true,false,false)
}

pub(super) fn inspect_with_phase(bytes: &[u8],disassembly: &str) -> Result<serde_json::Value,CompileError> {
    inspect_selected(bytes,disassembly,true,true,false)
}

pub(super) fn inspect_with_terminal(bytes: &[u8],disassembly: &str) -> Result<serde_json::Value,CompileError> {
    inspect_selected(bytes,disassembly,false,false,true)
}

fn inspect_selected(bytes: &[u8],disassembly: &str,view: bool,phase: bool,terminal: bool) -> Result<serde_json::Value,CompileError> {
    let invalid=||CompileError::Tool("E-SYSTEMS-ENTRY-ANCHOR: incomplete closed raw adapter".into());
    let file=object::File::parse(bytes).map_err(|_|invalid())?;
    let names=file.symbols().filter(|s|s.is_definition() && s.kind()==SymbolKind::Text)
        .map(|s|s.name().map(str::to_owned).map_err(|_|invalid())).collect::<Result<BTreeSet<_>,_>>()?;
    let imports=file.symbols().filter(|s|s.is_undefined()).filter_map(|s|s.name().ok())
        .filter(|s|!s.is_empty()).collect::<BTreeSet<_>>();
    let frames=crate::systems_library::stack_sizes(&file)?;
    let mut expected=BTreeSet::from([ENTRY.to_owned(),OBSERVE.to_owned(),PRESERVE.to_owned()]);
    let handler=if terminal {super::returned_terminal::ENTRY} else {super::HANDLER};
    let mut expected_imports=BTreeSet::from([handler]);
    let extra_result=if phase {super::phase_selection::RESULT} else {super::normalized_view::RESULT};
    let extra_entry=if phase {super::phase_selection::ENTRY} else {super::returned_view::ENTRY};
    if view {expected.insert(extra_result.to_owned());expected_imports.insert(extra_entry);}
    if names!=expected || imports!=expected_imports
        || frames.keys().cloned().collect::<BTreeSet<_>>()!=names {return Err(invalid());}
    let allowed=expected_imports.iter().copied().collect::<Vec<_>>();
    let calls=crate::systems_numeric_library::library_object_calls(&file,&names,&allowed)?;
    let mut entry_calls=BTreeSet::from([OBSERVE.to_owned(),handler.to_owned()]);
    if view {entry_calls.extend([extra_entry.to_owned(),extra_result.to_owned()]);}
    if calls[ENTRY]!=entry_calls
        || !calls[OBSERVE].is_empty() || !calls[PRESERVE].is_empty() {return Err(invalid());}
    if view && !calls[extra_result].is_empty() {return Err(invalid());}
    crate::systems_library::inspect_instructions(disassembly)?;
    let stack=frames.values().try_fold(0_u64,|sum,n|sum.checked_add(*n)?.checked_add(8)).ok_or_else(invalid)?;
    Ok(serde_json::json!({"schema":if terminal {"topal.boot-domain.returned-terminal-adapter.x86_64/1"} else if phase {"topal.boot-domain.phase-selector-adapter.x86_64/1"} else if view {"topal.boot-domain.normalized-view-adapter.x86_64/1"} else {"topal.boot-domain.entry-anchor-adapter.x86_64/1"},
        "role":if terminal {super::returned_terminal::ADAPTER} else if phase {super::phase_selection::ADAPTER} else if view {super::normalized_view::ROLE} else {ROLE},"object_sha256":crate::artifact::sha256(bytes),"imports":imports,
        "calls":calls,"frames":frames,"acyclic":true,"adapter_stack_bytes":stack,
        "raw_anchor_only":!view,"record_lookup":phase,"native_execution":false,
        "returned_terminal_admission":false,"public_initialization":false}))
}

pub(crate) fn contract() -> serde_json::Value {
    serde_json::json!({"schema":"topal.boot-domain.entry-anchor.x86_64/1",
        "rule":"TOPAL-SYSTEMS-BOOT-DOMAIN-ENTRY-ANCHOR-001","vector_role":VECTOR_ROLE,
        "adapter_role":ROLE,"constructor":CONSTRUCTOR_ROLE,"preserve_gate":PRESERVE,
        "bsp_probe_gate":6,"bsp_probe_ist":2,"entry":ENTRY,"observer":OBSERVE,"fault":FAULT,
        "anchor":"interrupted-source-root-register","register":"r15","argument":"rdx",
        "frame_words":7,"frame_unchanged":true,"old_handler":super::HANDLER,
        "raw_anchor_only":true,"native_qualified":false,"returned_terminal_admission":false,
        "public_initialization":false})
}

#[cfg(test)]
#[path = "systems_boot_domain_entry_anchor_tests.rs"]
mod tests;

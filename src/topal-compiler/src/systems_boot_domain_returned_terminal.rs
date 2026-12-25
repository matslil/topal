//! TOPAL-SYSTEMS-BOOT-DOMAIN-RETURNED-TERMINAL-001. No image activation.
use crate::{CompileError, systems_user_extent::Owners};
use super::inspection::Reentry;
use object::{Object, ObjectSection, ObjectSymbol, RelocationTarget, SymbolKind};
use std::collections::BTreeSet;

pub(crate) const ROLE: &str = "boot-domain-returned-terminal-runtime";
pub(crate) const ADAPTER: &str = "boot-domain-returned-terminal-adapter";
pub(crate) const ENTRY: &str = "topal_x86_returned_terminal_entry_v1";
pub(crate) const RULE: &str = "TOPAL-SYSTEMS-BOOT-DOMAIN-RETURNED-TERMINAL-001";
pub(crate) const FUNCTIONS: [&str; 4] = ["t.observe", "t.bindings", "t.context", ENTRY];

pub(super) fn bindings() -> Result<String, CompileError> {
    let text = include_str!("runtime/kernel_boot_domain_phase_selection.ll");
    let start = text.find("define internal i1 @r.bindings(")
        .ok_or_else(|| invalid("missing original producer binding"))?;
    let end = start + text[start..].find("\n}\n")
        .ok_or_else(|| invalid("missing producer boundary"))? + 3;
    let body = &text[start..end];
    if body.matches("%phase,4").count() != 1 {
        return Err(invalid("unknown original candidate predicate"));
    }
    let (_, end) = super::super::image_contract::bootstrap_stack_range();
    Ok(body.replace("@r.bindings(", "@t.bindings(")
        .replacen("%phase,4", "%phase,6", 1)
        .replace("{{STACK_END}}", &end.to_string()))
}

pub(crate) fn runtime(owners: &Owners) -> Result<String, CompileError> {
    Ok(super::phase_selection::runtime(owners)? + "\n" + &bindings()? + "\n"
        + include_str!("runtime/kernel_boot_domain_returned_terminal.ll"))
}

pub(crate) fn adapter() -> Result<String, CompileError> {
    let original = super::entry_anchor::llvm();
    let call = format!("call void @{}(i64 %vector,i64 %frame)", super::HANDLER);
    let import = format!("declare void @{}(i64,i64)", super::HANDLER);
    if original.matches(&call).count() != 1 || original.matches(&import).count() != 1 {
        return Err(invalid("missing original raw adapter boundary"));
    }
    Ok(original.replacen(&call,
        &format!("call void @{ENTRY}(i64 %vector,i64 %frame,i64 %anchor)"), 1)
        .replacen(&import, &format!("declare void @{ENTRY}(i64,i64,i64)"), 1))
}

pub(crate) fn inspect_adapter(bytes: &[u8], disassembly: &str) -> Result<serde_json::Value, CompileError> {
    let mut proof = super::entry_anchor::inspect_with_terminal(bytes, disassembly)?;
    proof["returned_terminal"] = contract();
    Ok(proof)
}

fn invalid(message: &str) -> CompileError {
    CompileError::Tool(format!("E-SYSTEMS-RETURNED-TERMINAL: {message}"))
}

pub(crate) fn inspect(bytes: &[u8], disassembly: &str) -> Result<serde_json::Value, CompileError> {
    inspect_selected(bytes,disassembly,Reentry::None)
}
pub(super) fn inspect_with_reentry(bytes: &[u8], disassembly: &str) -> Result<serde_json::Value, CompileError> {
    inspect_selected(bytes,disassembly,Reentry::PostAck)
}
pub(super) fn inspect_with_record_reentry(bytes: &[u8], disassembly: &str) -> Result<serde_json::Value, CompileError> {
    inspect_selected(bytes,disassembly,Reentry::Record)
}
pub(super) fn inspect_with_retained_native(bytes: &[u8], disassembly: &str) -> Result<serde_json::Value, CompileError> {
    inspect_selected(bytes,disassembly,Reentry::Retained)
}
fn inspect_selected(bytes: &[u8], disassembly: &str, reentry: Reentry) -> Result<serde_json::Value, CompileError> {
    // These independently verify the view's no-record closure and the
    // selector's no-terminal-effect closure even in the extended component.
    let inspector=match reentry {
        Reentry::Retained=>super::phase_selection::inspect_with_retained_native,
        Reentry::Record=>super::phase_selection::inspect_with_record_reentry,
        Reentry::PostAck=>super::phase_selection::inspect_with_reentry,
        Reentry::None=>super::phase_selection::inspect_with_terminal,
    };
    let mut proof = inspector(bytes, disassembly)?;
    let calls = proof["calls"].as_object().ok_or_else(|| invalid("missing graph"))?;
    let requirements: [(&str, Vec<&str>); 4] = [
        ("t.observe", vec![]),
        ("t.bindings", vec!["v.header", "e.owners", "d.local", "v.quiescent", "v.word", "d.read"]),
        ("t.context", vec![super::returned_view::ENTRY, "t.bindings", "d.capture", "e.snapshot", "d.local_put"]),
        (ENTRY, vec![super::phase_selection::ENTRY, super::HANDLER, "t.observe",
            "d.cache_ready", "d.apic", "d.slot", "d.route_ready", "d.frame", "t.context",
            "d.poison", "d.record", "topal_x86_boot_domain_observe_v1", "d.or",
            "d.notify_and_wait", "topal_x86_boot_domain_context_rejected_v1", "d.park"]),
    ];
    let file = object::File::parse(bytes).map_err(|e| invalid(&e.to_string()))?;
    for (name, required) in requirements {
        let required = required.into_iter().collect::<BTreeSet<_>>();
        let actual = calls[name].as_array().ok_or_else(|| invalid("missing function graph"))?
            .iter().map(|v| v.as_str().ok_or_else(|| invalid("invalid callee")))
            .collect::<Result<BTreeSet<_>, _>>()?;
        if actual != required {return Err(invalid("changed guarded local call closure"));}
        let symbol = file.symbol_by_name(name).ok_or_else(|| invalid("missing function"))?;
        let section = file.section_by_index(symbol.section_index().ok_or_else(|| invalid("missing section"))?)
            .map_err(|e| invalid(&e.to_string()))?;
        let code = section.data().map_err(|e| invalid(&e.to_string()))?;
        for (offset, relocation) in section.relocations() {
            let RelocationTarget::Symbol(index) = relocation.target() else {return Err(invalid("unknown reference"));};
            let target = file.symbol_by_index(index).map_err(|e| invalid(&e.to_string()))?;
            if target.kind() == SymbolKind::Section {
                if offset == 0 || code.get(offset as usize - 1) != Some(&0xe8) || relocation.addend() != -4 {
                    return Err(invalid("non-call section reference"));
                }
                continue; // Whole-function direct calls are independently checked above.
            }
            let target = target.name().map_err(|e| invalid(&e.to_string()))?;
            let binding_data = name == "t.bindings" &&
                [super::returned_resource::SYMBOL, super::returned_writers::PROCESS_RETURN].contains(&target);
            if !required.contains(target) && !binding_data {
                return Err(invalid("unqualified direct local reference"));
            }
        }
    }
    proof["returned_terminal"] = contract();
    Ok(proof)
}

pub(crate) fn contract() -> serde_json::Value {
    serde_json::json!({"schema":"topal.boot-domain.returned-terminal-component.x86_64/1",
        "rule":RULE,"runtime":ROLE,"adapter":ADAPTER,"entry":ENTRY,
        "purpose":5,"selected_phase":6,"expected_invocation":1,
        "local_protocol_implemented":true,"record_before_ack":true,
        "native_execution":false,"image_selected":false,"native_qualified":false,
        "returned_terminal_admission":false,"public_initialization":false})
}

#[cfg(test)]
#[path = "systems_boot_domain_returned_terminal_tests.rs"]
mod tests;

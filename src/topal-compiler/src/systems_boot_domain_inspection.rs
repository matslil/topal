//! Closed failure-component evidence; this never certifies native activation.
use crate::CompileError;
use object::{Object, ObjectSymbol, SymbolKind};
use std::collections::{BTreeMap, BTreeSet};

pub(crate) fn inspect_runtime(
    bytes: &[u8],
    disassembly: &str,
) -> Result<serde_json::Value, CompileError> {
    inspect_runtime_selected(bytes, disassembly, Extension::Base)
}

pub(crate) fn inspect_syscall_runtime(
    bytes: &[u8],
    disassembly: &str,
) -> Result<serde_json::Value, CompileError> {
    inspect_runtime_selected(bytes, disassembly, Extension::Syscall)
}

pub(crate) fn inspect_returned_writer_runtime(bytes: &[u8],disassembly: &str) -> Result<serde_json::Value,CompileError> {
    inspect_runtime_selected(bytes,disassembly,Extension::Writer)
}

pub(super) fn inspect_returned_view_runtime(bytes: &[u8],disassembly: &str) -> Result<serde_json::Value,CompileError> {
    inspect_runtime_selected(bytes,disassembly,Extension::View)
}

pub(super) fn inspect_phase_runtime(bytes: &[u8],disassembly: &str) -> Result<serde_json::Value,CompileError> {
    inspect_runtime_selected(bytes,disassembly,Extension::Phase)
}

pub(super) fn inspect_terminal_runtime(bytes: &[u8],disassembly: &str) -> Result<serde_json::Value,CompileError> {
    inspect_runtime_selected(bytes,disassembly,Extension::Terminal)
}

pub(super) fn inspect_reentry_runtime(bytes: &[u8],disassembly: &str) -> Result<serde_json::Value,CompileError> {
    inspect_runtime_selected(bytes,disassembly,Extension::Reentry)
}

pub(super) fn inspect_record_reentry_runtime(bytes: &[u8],disassembly: &str) -> Result<serde_json::Value,CompileError> {
    inspect_runtime_selected(bytes,disassembly,Extension::RecordReentry)
}

pub(super) fn inspect_retained_native_runtime(bytes: &[u8],disassembly: &str) -> Result<serde_json::Value,CompileError> {
    inspect_runtime_selected(bytes,disassembly,Extension::RetainedNative)
}

pub(super) fn inspect_double_fault_runtime(
    bytes: &[u8],
    disassembly: &str,
) -> Result<serde_json::Value, CompileError> {
    inspect_runtime_selected(bytes, disassembly, Extension::DoubleFault)
}

#[derive(Clone,Copy)]
pub(super) enum Reentry {None,PostAck,Record,Retained}

#[derive(Clone,Copy)]
enum Extension {Base,Syscall,Writer,View,Phase,Terminal,Reentry,RecordReentry,RetainedNative,DoubleFault}

fn inspect_runtime_selected(
    bytes: &[u8],
    disassembly: &str,
    extension: Extension,
) -> Result<serde_json::Value, CompileError> {
    // The diagnostic extends only the original USER context. It has no
    // syscall stack, returned writer or reentry helper.
    let syscall=!matches!(extension,Extension::Base | Extension::DoubleFault);
    let returned_writer=syscall && !matches!(extension,Extension::Syscall);
    let returned_view=matches!(extension,Extension::View | Extension::Phase | Extension::Terminal | Extension::Reentry | Extension::RecordReentry | Extension::RetainedNative);
    let phase=matches!(extension,Extension::Phase | Extension::Terminal | Extension::Reentry | Extension::RecordReentry | Extension::RetainedNative);
    let terminal=matches!(extension,Extension::Terminal | Extension::Reentry | Extension::RecordReentry | Extension::RetainedNative);
    let reentry=matches!(extension,Extension::Reentry | Extension::RecordReentry | Extension::RetainedNative);
    let invalid =
        || CompileError::Tool("E-SYSTEMS-BOOT-DOMAIN: incomplete closed failure component".into());
    let file = object::File::parse(bytes).map_err(|_| invalid())?;
    let names = file
        .symbols()
        .filter(|s| s.is_definition() && s.kind() == SymbolKind::Text)
        .map(|s| s.name().map(str::to_owned).map_err(|_| invalid()))
        .collect::<Result<BTreeSet<_>, _>>()?;
    let mut expected = [
        "d.cache_ready",
        "d.route_ready",
        "d.load",
        "d.store",
        "d.or",
        "d.read",
        "d.apic",
        "d.slot",
        "d.poison",
        "d.counter",
        "d.time_ok",
        "d.send",
        "d.park",
        "d.frame",
        "d.record",
        "d.notify_and_wait",
        "d.local",
        "d.local_put",
        "d.efer",
        "d.capture",
        "d.context_bindings",
        "d.context",
        "d.record_context",
        "d.user_context",
        super::HANDLER,
        super::ABORT,
        "topal_x86_boot_domain_observe_v1",
        "topal_x86_boot_domain_context_rejected_v1",
    ]
    .into_iter()
    .map(str::to_owned)
    .collect::<BTreeSet<_>>();
    let user = names.contains("d.owner");
    if user {
        expected.extend(["d.owner", "d.owner_require"].map(str::to_owned));
    }
    if matches!(extension, Extension::DoubleFault) {
        if !user {
            return Err(invalid());
        }
        expected.insert("d.df.check".into());
    }
    if syscall {
        if !user {
            return Err(invalid());
        }
        expected.insert("d.syscall_kernel_context".into());
    }
    if returned_writer {
        expected.extend(["v.observe","v.require","v.word","v.put","v.transition","v.site","v.tables","v.view","v.header","v.quiescent","v.prepared",super::returned_writers::HOOK].map(str::to_owned));
    }
    if returned_view {expected.extend(super::returned_view::FUNCTIONS.map(str::to_owned));}
    if phase {expected.extend(super::phase_selection::FUNCTIONS.map(str::to_owned));}
    if terminal {expected.extend(super::returned_terminal::FUNCTIONS.map(str::to_owned));}
    if reentry {expected.insert(super::terminal_reentry::PROBE.into());}
    if matches!(extension,Extension::RecordReentry) {
        expected.insert(super::record_reentry::case_in_object(&file)?.helper().into());
    }
    if matches!(extension,Extension::RetainedNative) {
        expected.insert(super::retained_native::case_in_object(&file)?.helper().into());
    }
    let imports = file
        .symbols()
        .filter(|s| s.is_undefined())
        .filter_map(|s| s.name().ok())
        .filter(|s| !s.is_empty())
        .collect::<BTreeSet<_>>();
    let mut expected_imports = BTreeSet::from([
        super::JOURNAL,
        "topal_x86_entry_experiment_v1",
        "topal_x86_boot_processors_v1",
        "topal_x86_participant_slots_v1",
        "topal_x86_participant_root_v1",
        "topal_x86_image_boot_observation_v1",
        "topal_x86_boot_domain_vectors_v1",
    ]);
    if user {
        expected_imports.extend([
            "topal_x86_frame_context_v1",
            "topal_x86_frame_registry_v1",
            "topal_x86_frame_table_v1",
            "topal_x86_frame_root_tokens_v1",
        ]);
    }
    if syscall {
        expected_imports.insert("topal_bootstrap_storage");
    }
    if returned_writer {
        use super::returned_writers as w;
        expected_imports.extend([super::returned_resource::SYMBOL,"topal_x86_kernel_reservation_end_v1",super::returned_content::PROVIDER,w::PROCESS_RETURN]);
        expected_imports.extend(w::SITES[..5].iter().copied());
        if imports.contains(w::SITES[5]) {expected_imports.insert(w::SITES[5]);}
    }
    if returned_view {expected_imports.insert(super::entry_anchor::FAULT);}
    let frames = crate::systems_library::stack_sizes(&file)?;
    if names != expected
        || imports != expected_imports
        || frames.keys().cloned().collect::<BTreeSet<_>>() != names
    {
        return Err(CompileError::Tool(format!(
            "E-SYSTEMS-BOOT-DOMAIN: closed functions/imports/frames differ: functions={names:?}; expected={expected:?}; imports={imports:?}; expected_imports={expected_imports:?}; frames={frames:?}"
        )));
    }
    let calls = crate::systems_numeric_library::library_object_calls(&file, &names, &[])?;
    fn visit(
        name: &str,
        calls: &BTreeMap<String, BTreeSet<String>>,
        active: &mut BTreeSet<String>,
        done: &mut BTreeSet<String>,
    ) -> bool {
        if done.contains(name) {
            return true;
        }
        if !active.insert(name.into()) {
            return false;
        }
        if calls[name]
            .iter()
            .any(|child| !visit(child, calls, active, done))
        {
            return false;
        }
        active.remove(name);
        done.insert(name.into());
        true
    }
    let mut done = BTreeSet::new();
    for name in &names {
        if !visit(name, &calls, &mut BTreeSet::new(), &mut done) {
            return Err(invalid());
        }
    }
    let stack = frames
        .values()
        .try_fold(0u64, |sum, size| sum.checked_add(*size)?.checked_add(8))
        .and_then(|sum| sum.checked_add(super::ENTRY_STACK_BYTES))
        .and_then(|sum| sum.checked_add(super::context::TEMPORARY_STACK_BYTES))
        .and_then(|sum| sum.checked_add(if syscall { 8 } else { 0 }))
        .and_then(|sum| sum.checked_add(if returned_writer {112} else {0}))
        .filter(|sum| *sum <= super::layout::STACK_BYTES)
        .ok_or_else(invalid)?;
    let mut function = "";
    let mut sites = BTreeMap::<String, u64>::new();
    let mut ordinary = String::new();
    for line in disassembly.lines() {
        if line.ends_with(">:")
            && let Some((_, name)) = line.split_once(" <")
        {
            function = name.trim_end_matches(">:");
        }
        let Some((address, body)) = line.split_once(':') else {
            continue;
        };
        if address.trim().is_empty() || !address.trim().chars().all(|c| c.is_ascii_hexdigit()) {
            continue;
        }
        let fields = body.split_whitespace().collect::<Vec<_>>();
        let Some(op) = fields.first().copied() else {
            continue;
        };
        if [
            "cpuid", "cli", "hlt", "rdmsr", "strw", "sgdtq", "sidtq", "pushfq",
        ]
        .contains(&op)
            || reentry && function==super::terminal_reentry::PROBE && op=="ud2"
            || body.contains("%cr")
            || op == "movw" && (body.contains("%cs") || body.contains("%ss"))
        {
            let site = match (function, fields.as_slice()) {
                ("d.apic", ["cpuid"]) => "cpuid",
                ("d.park", ["cli"]) => "cli",
                ("d.park", ["hlt"]) => "hlt",
                ("d.cache_ready", ["movq", "%cr0,", "%rax"]) => "read-cr0",
                ("d.capture", ["movq", "%cr0,", "%rax"]) => "read-cr0",
                ("d.capture", ["movq", "%cr3,", "%rax"]) => "read-cr3",
                ("d.capture", ["movq", "%cr4,", "%rax"]) => "read-cr4",
                ("d.efer", ["rdmsr"]) => "read-efer",
                ("d.capture", ["strw", "%ax"]) => "read-tr",
                ("d.capture", ["sgdtq", operand]) if operand.contains('(') => "read-gdt",
                ("d.capture", ["sidtq", operand]) if operand.contains('(') => "read-idt",
                ("d.capture", ["movw", "%cs,", "%ax"]) => "read-cs",
                ("d.capture", ["movw", "%ss,", "%ax"]) => "read-ss",
                ("d.capture", ["pushfq"]) => "read-flags",
                (name, ["ud2"]) if reentry && name==super::terminal_reentry::PROBE => "reentry-ud2",
                _ => {
                    return Err(CompileError::Tool(format!(
                        "E-SYSTEMS-BOOT-DOMAIN: unqualified architecture instruction in {function}: {body}"
                    )));
                }
            };
            *sites.entry(format!("{function}:{site}")).or_default() += 1;
        } else {
            if op.starts_with("jmp") && body.contains('*') {
                return Err(invalid());
            }
            ordinary.push_str(line);
            ordinary.push('\n');
        }
    }
    let mut expected_sites=BTreeMap::from([
            ("d.apic:cpuid".into(), 1),
            ("d.park:cli".into(), 1),
            ("d.park:hlt".into(), 1),
            ("d.cache_ready:read-cr0".into(), 1),
            ("d.capture:read-cr0".into(), 1),
            ("d.capture:read-cr3".into(), 1),
            ("d.capture:read-cr4".into(), 1),
            ("d.efer:read-efer".into(), 1),
            ("d.capture:read-tr".into(), 1),
            ("d.capture:read-gdt".into(), 1),
            ("d.capture:read-idt".into(), 1),
            ("d.capture:read-cs".into(), 1),
            ("d.capture:read-ss".into(), 1),
            ("d.capture:read-flags".into(), 1),
        ]);
    if reentry {expected_sites.insert(format!("{}:reentry-ud2",super::terminal_reentry::PROBE),1);}
    if sites!=expected_sites {
        return Err(CompileError::Tool(format!(
            "E-SYSTEMS-BOOT-DOMAIN: incomplete architecture sites: {sites:?}"
        )));
    }
    crate::systems_library::inspect_instructions(&ordinary)?;
    let mut result = serde_json::json!({
        "scope":"Closed fault-handler object; native entry, context ownership and terminal disposition remain unqualified",
        "object_sha256":crate::artifact::sha256(bytes),"imports":imports,"frames":frames,"calls":calls,
        "acyclic":true,"conservative_stack_bytes":stack,"exception_entry_stack_bytes":super::ENTRY_STACK_BYTES,
        "stack_allowance_bytes":super::layout::STACK_BYTES,"architectural_sites":sites,
        "context_words":super::context::WORDS,"context_record_fields":super::context::RECORD_FIELDS,
        "temporary_asm_stack_bytes":super::context::TEMPORARY_STACK_BYTES,"source_owner_validation":user,
        "native_execution":false,"public_source_initialization":false,"production_qualified":false,
    });
    if syscall {
        result["syscall_kernel_context"] = true.into();
        result["syscall_call_alignment_bytes"] = 8.into();
        result["privileged_stack_producer"] = serde_json::json!({
            "resource":"initial-adapter.bootstrap-stack",
            "geometry":super::super::image_contract::bootstrap_stack_range(),
            "continuation_stack_bytes":super::layout::STACK_BYTES,
            "saved_continuation_modulo16":8,"callee_entry_below_continuation":16,
            "native_qualified":false,
            "remaining":"Actual producer/session/stack binding and complete fatal-route native qualification"
        });
    }
    if returned_writer {
        result["returned_writer_runtime"]=true.into();
        result["expired_rejection_site"]=imports.contains(super::returned_writers::SITES[5]).into();
        result["source_argument_and_alignment_bytes"]=112.into();
        result["returned_terminal_admission"]=false.into();
    }
    Ok(result)
}

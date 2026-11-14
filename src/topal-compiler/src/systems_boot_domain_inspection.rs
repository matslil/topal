//! Closed failure-component evidence; this never certifies native activation.
use crate::CompileError;
use object::{Object, ObjectSymbol, SymbolKind};
use std::collections::{BTreeMap, BTreeSet};

pub(crate) fn inspect_runtime(
    bytes: &[u8],
    disassembly: &str,
) -> Result<serde_json::Value, CompileError> {
    let invalid =
        || CompileError::Tool("E-SYSTEMS-BOOT-DOMAIN: incomplete closed failure component".into());
    let file = object::File::parse(bytes).map_err(|_| invalid())?;
    let names = file
        .symbols()
        .filter(|s| s.is_definition() && s.kind() == SymbolKind::Text)
        .map(|s| s.name().map(str::to_owned).map_err(|_| invalid()))
        .collect::<Result<BTreeSet<_>, _>>()?;
    let expected = [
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
        super::HANDLER,
        super::ABORT,
        "topal_x86_boot_domain_observe_v1",
    ]
    .into_iter()
    .map(str::to_owned)
    .collect::<BTreeSet<_>>();
    let imports = file
        .symbols()
        .filter(|s| s.is_undefined())
        .filter_map(|s| s.name().ok())
        .filter(|s| !s.is_empty())
        .collect::<BTreeSet<_>>();
    let expected_imports = BTreeSet::from([
        super::JOURNAL,
        "topal_x86_entry_experiment_v1",
        "topal_x86_boot_processors_v1",
        "topal_x86_participant_slots_v1",
    ]);
    let frames = crate::systems_library::stack_sizes(&file)?;
    if names != expected
        || imports != expected_imports
        || frames.keys().cloned().collect::<BTreeSet<_>>() != names
    {
        return Err(invalid());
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
        if ["cpuid", "cli", "hlt"].contains(&op) || body.contains("%cr") {
            let site = match (function, fields.as_slice()) {
                ("d.apic", ["cpuid"]) => "cpuid",
                ("d.park", ["cli"]) => "cli",
                ("d.park", ["hlt"]) => "hlt",
                ("d.cache_ready", ["movq", "%cr0,", "%rax"]) => "read-cr0",
                _ => return Err(invalid()),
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
    if sites
        != BTreeMap::from([
            ("d.apic:cpuid".into(), 1),
            ("d.park:cli".into(), 1),
            ("d.park:hlt".into(), 1),
            ("d.cache_ready:read-cr0".into(), 1),
        ])
    {
        return Err(invalid());
    }
    crate::systems_library::inspect_instructions(&ordinary)?;
    Ok(serde_json::json!({
        "scope":"Closed fault-handler object; native entry, context ownership and terminal disposition remain unqualified",
        "object_sha256":crate::artifact::sha256(bytes),"imports":imports,"frames":frames,"calls":calls,
        "acyclic":true,"conservative_stack_bytes":stack,"exception_entry_stack_bytes":super::ENTRY_STACK_BYTES,
        "stack_allowance_bytes":super::layout::STACK_BYTES,"architectural_sites":sites,
        "native_execution":false,"public_source_initialization":false,"production_qualified":false,
    }))
}

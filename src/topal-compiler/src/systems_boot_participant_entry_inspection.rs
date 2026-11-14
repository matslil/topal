//! Closure and stack evidence for the private terminal entry component only.
use super::{DRIVER, TARGET};
use crate::CompileError;
use object::{Object, ObjectSymbol, SymbolKind};
use std::collections::{BTreeMap, BTreeSet};

fn invalid(message: &str) -> CompileError {
    CompileError::Tool(format!("E-SYSTEMS-PARTICIPANT-ENTRY: {message}"))
}

pub(crate) fn inspect(bytes: &[u8], disassembly: &str) -> Result<serde_json::Value, CompileError> {
    inspect_selected(bytes, disassembly, false)
}

pub(crate) fn inspect_continuation(
    bytes: &[u8],
    disassembly: &str,
) -> Result<serde_json::Value, CompileError> {
    inspect_selected(bytes, disassembly, true)
}

fn inspect_selected(
    bytes: &[u8],
    disassembly: &str,
    continuation: bool,
) -> Result<serde_json::Value, CompileError> {
    let file = object::File::parse(bytes).map_err(|_| invalid("invalid object"))?;
    let names = file
        .symbols()
        .filter(|s| s.is_definition() && s.kind() == SymbolKind::Text)
        .map(|s| {
            s.name()
                .map(str::to_owned)
                .map_err(|_| invalid("invalid function"))
        })
        .collect::<Result<BTreeSet<_>, _>>()?;
    let imports = file
        .symbols()
        .filter(|s| s.is_undefined())
        .filter_map(|s| s.name().ok())
        .filter(|s| !s.is_empty())
        .collect::<BTreeSet<_>>();
    let mut expected = BTreeSet::from([
        "topal_x86_participant_root_v1",
        "topal_x86_participant_slots_v1",
        "topal_x86_participant_support_v1",
        "topal_x86_boot_startup_storage_v1",
        "topal_x86_image_boot_observation_v1",
        "topal_x86_entry_experiment_v1",
        "topal_x86_boot_processors_v1",
        "topal_x86_kernel_reservation_end_v1",
    ]);
    if continuation {
        expected.extend([
            super::super::participant_continuation::bridge::STATE,
            super::super::participant_continuation::state::SNAPSHOT,
        ]);
    }
    let roots = [
        DRIVER,
        TARGET,
        "topal_x86_entry_experiment_fault_v1",
        "topal_x86_entry_experiment_observe_v1",
    ];
    let frames = crate::systems_library::stack_sizes(&file)?;
    if imports != expected
        || frames.keys().cloned().collect::<BTreeSet<_>>() != names
        || !roots.iter().all(|s| names.contains(*s))
        || continuation && !names.contains(super::super::participant_continuation::bridge::VERIFY)
    {
        return Err(invalid("incomplete imports, entries or stack records"));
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
            return Err(invalid("recursive entry component"));
        }
    }
    // Deliberately sum all frames, including mutually exclusive paths. Include
    // every call/initial return word, the inline pushfq and fault realignment.
    let stack = frames
        .values()
        .try_fold(0u64, |sum, size| sum.checked_add(*size)?.checked_add(8))
        .and_then(|sum| sum.checked_add(8 + 15 + 8 + 48))
        .filter(|sum| *sum <= 8192)
        .ok_or_else(|| invalid("owned stack bound exceeded"))?;
    let sites = instructions(disassembly, continuation)?;
    let scope = if continuation {
        "Private context-preserving entry constructor; no public initialization certification"
    } else {
        "Private terminal participant entry; no source continuation or production qualification"
    };
    Ok(serde_json::json!({
        "scope":scope,
        "object_sha256":crate::artifact::sha256(bytes),"imports":imports,"frames":frames,
        "calls":calls,"acyclic":true,"conservative_stack_bytes":stack,
        "stack_allowance_bytes":8192,"inline_flags_stack_bytes":8,"fault_alignment_bytes":15,
        "exception_hardware_frame_bytes":48,
        "initial_return_bytes":8,"architectural_sites":sites,"production_qualified":false,
    }))
}

fn instructions(text: &str, continuation: bool) -> Result<BTreeMap<String, u64>, CompileError> {
    let mut function = "";
    let mut sites = BTreeMap::<String, u64>::new();
    let mut ordinary = String::new();
    for line in text.lines() {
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
        let control = [
            "cpuid", "rdmsr", "wrmsr", "wbinvd", "cli", "hlt", "lgdtq", "lidtq", "lgdt", "lidt",
            "ltrw", "ltr", "sgdtq", "sidtq", "sgdt", "sidt", "strw", "str",
        ];
        let segment = body
            .split(|c: char| c.is_whitespace() || c == ',')
            .any(|operand| {
                ["%cs", "%ds", "%es", "%ss", "%fs", "%gs"].contains(&operand)
                    || operand.starts_with("%fs:")
                    || operand.starts_with("%gs:")
            });
        if control.contains(&op) || body.contains("%cr") || segment {
            let kind = match (function, fields.as_slice()) {
                ("p.cpuid", ["cpuid"]) => "cpuid",
                ("p.msr", ["rdmsr"]) => "rdmsr",
                ("p.wmsr", ["wrmsr"]) => "wrmsr",
                ("p.cr0", ["movq", "%cr0,", "%rax"]) => "read-cr0",
                ("p.cr3", ["movq", "%cr3,", "%rax"]) => "read-cr3",
                ("p.cr4", ["movq", "%cr4,", "%rax"]) => "read-cr4",
                ("p.wcr0", ["movq", reg, "%cr0"]) if reg.starts_with('%') => "write-cr0",
                ("p.cache", ["movq", reg, "%cr3"]) if reg.starts_with('%') => "write-cr3",
                ("p.snapshot", ["movw", "%cs,", reg]) if reg.starts_with('%') => "read-cs",
                ("p.descriptor_snapshot", ["movw", "%ds,", reg]) if reg.starts_with('%') => {
                    "read-ds"
                }
                ("p.descriptor_snapshot", ["movw", "%ss,", reg]) if reg.starts_with('%') => {
                    "read-ss"
                }
                ("p.descriptor_snapshot", ["sgdtq" | "sgdt", _]) => "sgdt",
                ("p.descriptor_snapshot", ["sidtq" | "sidt", _]) => "sidt",
                ("p.descriptor_snapshot", ["strw" | "str", reg]) if reg.starts_with('%') => "str",
                (DRIVER, ["lgdtq" | "lgdt", _]) => "lgdt",
                (DRIVER, ["lidtq" | "lidt", _]) => "lidt",
                (DRIVER, ["ltrw" | "ltr", "%ax"]) => "ltr",
                ("p.cache" | DRIVER, ["wbinvd"]) => "wbinvd",
                ("p.park", ["cli"]) => "cli",
                ("p.park", ["hlt"]) => "hlt",
                _ => {
                    return Err(CompileError::Tool(format!(
                        "E-SYSTEMS-PARTICIPANT-ENTRY: unexpected architectural instruction in {function}: {}",
                        line.trim()
                    )));
                }
            };
            *sites.entry(format!("{function}:{kind}")).or_default() += 1;
        } else {
            if op.starts_with("jmp") && body.contains('*') {
                return Err(invalid("indirect entry-component jump"));
            }
            if [
                "lldt", "lldtw", "invlpg", "invlpga", "invd", "clac", "stac", "clts", "lmsw",
                "xsetbv",
            ]
            .contains(&op)
            {
                return Err(invalid("unqualified architectural instruction"));
            }
            ordinary.push_str(line);
            ordinary.push('\n');
        }
    }
    let expected = [
        "p.cpuid:cpuid",
        "p.msr:rdmsr",
        "p.wmsr:wrmsr",
        "p.cr0:read-cr0",
        "p.cr3:read-cr3",
        "p.cr4:read-cr4",
        "p.wcr0:write-cr0",
        "p.cache:write-cr3",
        "p.cache:wbinvd",
        "p.snapshot:read-cs",
        "p.descriptor_snapshot:read-ds",
        "p.descriptor_snapshot:read-ss",
        "p.descriptor_snapshot:sgdt",
        "p.descriptor_snapshot:sidt",
        "p.descriptor_snapshot:str",
        "p.park:cli",
        "p.park:hlt",
    ]
    .into_iter()
    .map(str::to_owned)
    .chain(
        if continuation {
            vec!["wbinvd"]
        } else {
            vec!["lgdt", "lidt", "ltr", "wbinvd"]
        }
        .into_iter()
        .map(|s| format!("{DRIVER}:{s}")),
    )
    .collect::<BTreeSet<_>>();
    if sites.keys().cloned().collect::<BTreeSet<_>>() != expected || sites.values().any(|n| *n != 1)
    {
        return Err(invalid(
            "missing or duplicated architectural instruction site",
        ));
    }
    crate::systems_library::inspect_instructions(&ordinary)?;
    Ok(sites)
}

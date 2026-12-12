//! Closure and stack evidence for the private terminal entry component only.
use super::{DRIVER, TARGET};
use crate::CompileError;
use object::{Object, ObjectSymbol, SymbolKind};
use std::collections::{BTreeMap, BTreeSet};

fn invalid(message: &str) -> CompileError {
    CompileError::Tool(format!("E-SYSTEMS-PARTICIPANT-ENTRY: {message}"))
}

pub(crate) fn inspect(bytes: &[u8], disassembly: &str) -> Result<serde_json::Value, CompileError> {
    inspect_selected(bytes, disassembly, Constructor::Entry)
}

pub(crate) fn inspect_continuation(
    bytes: &[u8],
    disassembly: &str,
) -> Result<serde_json::Value, CompileError> {
    inspect_selected(bytes, disassembly, Constructor::Continuation)
}

pub(crate) fn inspect_domain(
    bytes: &[u8],
    disassembly: &str,
) -> Result<serde_json::Value, CompileError> {
    inspect_selected(bytes, disassembly, Constructor::Domain)
}

pub(crate) fn inspect_user_domain(
    bytes: &[u8],
    disassembly: &str,
) -> Result<serde_json::Value, CompileError> {
    inspect_selected(bytes, disassembly, Constructor::UserDomain)
}

pub(crate) fn inspect_double_fault(
    bytes: &[u8],
    disassembly: &str,
) -> Result<serde_json::Value, CompileError> {
    inspect_selected(bytes, disassembly, Constructor::DoubleFault)
}

pub(crate) fn inspect_returned_adoption(
    bytes: &[u8],
    disassembly: &str,
) -> Result<serde_json::Value, CompileError> {
    inspect_selected(bytes, disassembly, Constructor::Adoption)
}

pub(crate) fn inspect_returned_content(
    bytes: &[u8],
    disassembly: &str,
) -> Result<serde_json::Value, CompileError> {
    inspect_selected(bytes, disassembly, Constructor::Content)
}

pub(crate) fn inspect_returned_rejection(
    bytes: &[u8],
    disassembly: &str,
) -> Result<serde_json::Value, CompileError> {
    let mut record = inspect_returned_adoption(bytes, disassembly)?;
    record["returned_record_adoption"]["constructor"] =
        super::super::domain_failure::returned_rejection::ROLE.into();
    record["returned_adoption_misuse_fixture"] = true.into();
    Ok(record)
}

pub(crate) fn inspect_entry_anchor(bytes: &[u8],disassembly: &str) -> Result<serde_json::Value,CompileError> {
    inspect_selected(bytes, disassembly, Constructor::Anchor)
}

#[derive(Clone, Copy)]
enum Constructor {
    Entry,
    Continuation,
    Domain,
    UserDomain,
    DoubleFault,
    Adoption,
    Content,
    Anchor,
}

fn inspect_selected(
    bytes: &[u8],
    disassembly: &str,
    selection: Constructor,
) -> Result<serde_json::Value, CompileError> {
    use Constructor::*;
    let continuation = !matches!(selection, Entry);
    let domain = !matches!(selection, Entry | Continuation);
    let user_domain = matches!(selection, UserDomain | DoubleFault);
    let returned_adoption = matches!(selection, Adoption | Content | Anchor);
    let returned_content = matches!(selection, Content | Anchor);
    let entry_anchor = matches!(selection, Anchor);
    let double_fault = matches!(selection, DoubleFault);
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
    let mut external_code = if domain {
        use super::super::domain_failure as d;
        expected.extend([d::JOURNAL, d::TABLE, d::ABORT]);
        vec![d::ABORT]
    } else {
        Vec::new()
    };
    if user_domain {
        expected.extend([
            "topal_x86_frame_context_v1",
            "topal_x86_frame_registry_v1",
            "topal_x86_frame_table_v1",
            "topal_x86_frame_root_tokens_v1",
        ]);
    }
    if double_fault {
        let probe = super::super::domain_failure::double_fault::PROBE;
        expected.insert(probe);
        external_code.push(probe);
    }
    if returned_adoption {
        expected.insert(super::super::domain_failure::returned_resource::SYMBOL);
        if ![
            "p.r.adopt",
            "p.r.word",
            "p.r.view",
            "p.r.ram",
            "p.r.observe",
        ]
        .iter()
        .all(|name| names.contains(*name))
        {
            return Err(invalid("missing returned-adoption constructor functions"));
        }
    }
    if returned_content {
        use super::super::domain_failure::returned_content as content;
        expected.extend([content::PROVIDER, content::CONTROLLER_STORAGE]);
        if !names.contains(content::INITIALIZE) || !names.contains(content::OBSERVE) {
            return Err(invalid("missing returned-content constructor functions"));
        }
    }
    if entry_anchor {
        let policy=super::super::domain_failure::entry_anchor::PRESERVE;
        expected.insert(policy);
        external_code.push(policy);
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
    let calls =
        crate::systems_numeric_library::library_object_calls(&file, &names, &external_code)?;
    fn visit(
        name: &str,
        calls: &BTreeMap<String, BTreeSet<String>>,
        active: &mut BTreeSet<String>,
        done: &mut BTreeSet<String>,
    ) -> bool {
        if done.contains(name) || !calls.contains_key(name) {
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
        // The separately inspected runtime's full allowance covers its imported
        // non-returning abort path. Hardware IST entry uses a separate stack.
        .and_then(|sum| sum.checked_add(if domain { 4096 } else { 0 }))
        .filter(|sum| *sum <= 8192)
        .ok_or_else(|| invalid("owned stack bound exceeded"))?;
    let sites = instructions(disassembly, continuation, domain)?;
    let scope = if domain {
        "Private retained-domain constructor object; no native session or public initialization certification"
    } else if continuation {
        "Private context-preserving entry constructor; no public initialization certification"
    } else {
        "Private terminal participant entry; no source continuation or production qualification"
    };
    let mut result = serde_json::json!({
        "scope":scope,
        "object_sha256":crate::artifact::sha256(bytes),"imports":imports,"frames":frames,
        "calls":calls,"acyclic":true,"conservative_stack_bytes":stack,
        "stack_allowance_bytes":8192,"inline_flags_stack_bytes":8,"fault_alignment_bytes":15,
        "exception_hardware_frame_bytes":48,
        "initial_return_bytes":8,"architectural_sites":sites,"production_qualified":false,
    });
    if returned_adoption {
        result["returned_record_adoption"] =
            super::super::domain_failure::returned_adoption::contract();
    }
    if returned_content {
        use super::super::domain_failure::returned_content as content;
        result["returned_record_adoption"]["constructor"] = content::ROLE.into();
        result["returned_content"] = content::contract();
    }
    if entry_anchor {
        use super::super::domain_failure::entry_anchor as anchor;
        result["entry_anchor_constructor"]=anchor::contract();
        result["returned_record_adoption"]["constructor"]=anchor::CONSTRUCTOR_ROLE.into();
        result["returned_content"]["constructor"]=anchor::CONSTRUCTOR_ROLE.into();
    }
    Ok(result)
}

fn instructions(
    text: &str,
    continuation: bool,
    domain: bool,
) -> Result<BTreeMap<String, u64>, CompileError> {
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
            "ltrw", "ltr", "sgdtq", "sidtq", "sgdt", "sidt", "strw", "str", "ud2",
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
                ("p.domain.unqualified_root", ["movq", reg, "%cr3"])
                    if domain && reg.starts_with('%') =>
                {
                    "write-cr3"
                }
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
                ("p.domain.adopt", ["strw" | "str", reg]) if domain && reg.starts_with('%') => {
                    "str"
                }
                ("p.domain.adopt", ["lgdtq" | "lgdt", _]) if domain => "lgdt",
                ("p.domain.adopt", ["lidtq" | "lidt", _]) if domain => "lidt",
                ("p.domain.adopt", ["ltrw" | "ltr", "%ax"]) if domain => "ltr",
                (DRIVER, ["lgdtq" | "lgdt", _]) => "lgdt",
                (DRIVER, ["lidtq" | "lidt", _]) => "lidt",
                (DRIVER, ["ltrw" | "ltr", "%ax"]) => "ltr",
                ("p.cache" | DRIVER, ["wbinvd"]) => "wbinvd",
                ("p.park", ["cli"]) => "cli",
                ("p.park", ["hlt"]) => "hlt",
                ("topal_x86_boot_domain_kernel_probe_v1", ["ud2"]) if domain => "kernel-probe",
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
    .chain(
        if domain {
            vec!["str", "lgdt", "lidt", "ltr"]
        } else {
            Vec::new()
        }
        .into_iter()
        .map(|s| format!("p.domain.adopt:{s}")),
    )
    .chain(if domain {
        Some("topal_x86_boot_domain_kernel_probe_v1:kernel-probe".to_owned())
    } else {
        None
    })
    .chain(if domain {
        Some("p.domain.unqualified_root:write-cr3".to_owned())
    } else {
        None
    })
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

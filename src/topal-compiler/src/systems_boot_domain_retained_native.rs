//! TOPAL-SYSTEMS-BOOT-DOMAIN-RETAINED-NATIVE-001. Explicit private candidates.
use crate::{CompileError, systems_user_extent::Owners};
use object::{Object, ObjectSection, ObjectSymbol};
pub(crate) const RULE: &str = "TOPAL-SYSTEMS-BOOT-DOMAIN-RETAINED-NATIVE-001";
pub(crate) const ROLE: &str = "boot-domain-retained-native-runtime";
pub(crate) const ADAPTER: &str = "boot-domain-retained-native-adapter";
pub(crate) const VECTOR_ROLE: &str = "boot-domain-retained-native-fault-entry";
pub(crate) const HELPERS: [&str; 4] = [
    "q.retained.before",
    "q.retained.partial",
    "q.retained.ack",
    "q.retained.complete",
];
const PROBE: &str = super::terminal_reentry::PROBE;
const OBSERVE: &str = super::terminal_reentry::OBSERVE;
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub(crate) enum Case {
    BeforeRecord = 0,
    PartialRecord = 1,
    BeforeAck = 2,
    AfterComplete = 3,
}
impl Case {
    pub(crate) const ALL: [Self; 4] = [
        Self::BeforeRecord,
        Self::PartialRecord,
        Self::BeforeAck,
        Self::AfterComplete,
    ];
    pub(crate) fn helper(self) -> &'static str {
        HELPERS[self as usize]
    }
}
fn invalid(message: &str) -> CompileError {
    CompileError::Tool(format!("E-SYSTEMS-RETAINED-NATIVE: {message}"))
}
pub(super) fn case_in_object(file: &object::File<'_>) -> Result<Case, CompileError> {
    let found = Case::ALL
        .into_iter()
        .filter(|case| file.symbol_by_name(case.helper()).is_some())
        .collect::<Vec<_>>();
    if found.len() != 1 {
        return Err(invalid("one exact retained-entry case is required"));
    }
    Ok(found[0])
}
fn replace(text: String, from: &str, to: &str) -> Result<String, CompileError> {
    if text.matches(from).count() != 1 {
        return Err(invalid("changed original integration boundary"));
    }
    Ok(text.replacen(from, to, 1))
}
pub(crate) fn runtime(owners: &Owners, case: Case) -> Result<String, CompileError> {
    let mut text = super::returned_terminal::runtime(owners)?;
    text = replace(
        text,
        "  %wanted = sub i64 %top,56\n",
        "  %wanted = sub i64 %top,184\n",
    )?;
    text = replace(
        text,
        "ptr @topal_x86_participant_slots_v1 to i64),32712\n",
        "ptr @topal_x86_participant_slots_v1 to i64),32584\n",
    )?;
    let helper = case.helper();
    let start = "define internal void @d.record(i64 %slot,i64 %vector,i64 %frame,i64 %first,ptr %context) nounwind noinline noredzone noimplicitfloat {\n";
    text = replace(
        text,
        start,
        &format!("{start}  call void @{helper}(i64 0,i64 %slot)\n"),
    )?;
    text = replace(
        text,
        "  call void @d.store(i64 %frame_at,i64 %frame)\n  br label %words",
        &format!(
            "  call void @d.store(i64 %frame_at,i64 %frame)\n  call void @{helper}(i64 1,i64 %slot)\n  br label %words"
        ),
    )?;
    let barrier = "  call void asm sideeffect \"\",\"~{memory},~{dirflag},~{fpsr},~{flags}\"()\n";
    let predicate = |argument: &str, value: u8| {
        format!(
            "{barrier}  %stage_ok = icmp eq i64 %{argument},{value}\n  %bsp = icmp eq i64 %slot,0\n  %selected = and i1 %stage_ok,%bsp\n  br i1 %selected,label %probe,label %done\nprobe:\n  call void @{PROBE}()\n  unreachable\ndone:\n  ret void\n"
        )
    };
    let record_gate = if matches!(case, Case::BeforeRecord | Case::PartialRecord) {
        predicate("stage", case as u8)
    } else {
        format!("{barrier}  ret void\n")
    };
    text += &format!(
        "\ndefine internal void @{helper}(i64 %stage,i64 %slot) nounwind noinline noredzone noimplicitfloat {{\n{record_gate}}}\n"
    );
    let observed = if matches!(case, Case::BeforeAck | Case::AfterComplete) {
        predicate("kind", if case == Case::BeforeAck { 2 } else { 4 })
    } else {
        format!("{barrier}  ret void\n")
    };
    let header = format!("define void @{OBSERVE}(i64 %kind,i64 %slot)");
    let begin = text
        .find(&header)
        .ok_or_else(|| invalid("missing observer"))?;
    let end = begin
        + text[begin..]
            .find("\n}\n")
            .ok_or_else(|| invalid("missing observer end"))?
        + 3;
    text = text[..begin].to_owned()
        + &format!("{header} nounwind noinline noredzone noimplicitfloat {{\n{observed}}}\n")
        + &text[end..];
    Ok(text
        + &format!(
            "\ndefine internal void @{PROBE}() nounwind noinline noreturn noredzone noimplicitfloat {{\n  call void asm sideeffect \"ud2\",\"~{{memory}},~{{dirflag}},~{{fpsr}},~{{flags}}\"()\n  unreachable\n}}\n"
        ))
}
pub(crate) fn inspect(bytes: &[u8], disassembly: &str) -> Result<serde_json::Value, CompileError> {
    let mut proof = super::returned_terminal::inspect_with_retained_native(bytes, disassembly)?;
    let file = object::File::parse(bytes).map_err(|e| invalid(&e.to_string()))?;
    let case = case_in_object(&file)?;
    let helper = case.helper();
    let observed = matches!(case, Case::BeforeAck | Case::AfterComplete);
    let caller = if observed { OBSERVE } else { helper };
    for (name, children) in proof["calls"]
        .as_object()
        .ok_or_else(|| invalid("missing graph"))?
    {
        let children = children
            .as_array()
            .ok_or_else(|| invalid("invalid graph"))?;
        if children.iter().any(|v| v == PROBE) != (name == caller)
            || children.iter().any(|v| v == helper) != (name == "d.record")
        {
            return Err(invalid("diagnostic/helper has an unqualified caller"));
        }
    }
    if proof["calls"][PROBE] != serde_json::json!([])
        || proof["calls"][helper]
            != if observed {
                serde_json::json!([])
            } else {
                serde_json::json!([PROBE])
            }
        || proof["calls"][OBSERVE]
            != if observed {
                serde_json::json!([PROBE])
            } else {
                serde_json::json!([])
            }
    {
        return Err(invalid("changed diagnostic closure"));
    }
    let probe = file
        .symbol_by_name(PROBE)
        .ok_or_else(|| invalid("missing probe"))?;
    let section = file
        .section_by_index(
            probe
                .section_index()
                .ok_or_else(|| invalid("missing probe section"))?,
        )
        .map_err(|e| invalid(&e.to_string()))?;
    if probe.address() != 0
        || probe.size() != 6
        || section.data().map_err(|e| invalid(&e.to_string()))?
            != [0x55, 0x48, 0x89, 0xe5, 0x0f, 0x0b]
        || section.relocations().next().is_some()
    {
        return Err(invalid("probe must be one reference-free UD2"));
    }
    super::record_reentry::inspect_predicates(&file, disassembly, helper)?;
    if proof["conservative_stack_bytes"]
        .as_u64()
        .is_none_or(|n| n > 3968)
    {
        return Err(invalid("runtime exceeds the retained stack region"));
    }
    proof["qualification_role"] = ROLE.into();
    proof["retained_native"] = contract(case);
    proof["predicate_shared_memory_access"] = false.into();
    Ok(proof)
}
pub(crate) fn adapter() -> Result<String, CompileError> {
    super::returned_terminal::adapter()
}
pub(crate) fn inspect_adapter(
    bytes: &[u8],
    disassembly: &str,
) -> Result<serde_json::Value, CompileError> {
    let mut proof = super::returned_terminal::inspect_adapter(bytes, disassembly)?;
    proof["qualification_role"] = ADAPTER.into();
    Ok(proof)
}
pub(crate) fn inspect_vectors(bytes: &[u8]) -> Result<serde_json::Value, CompileError> {
    let mut proof = super::retained_entry::inspect(bytes)?;
    proof["qualification_role"] = VECTOR_ROLE.into();
    Ok(proof)
}
pub(crate) fn entry_contract() -> serde_json::Value {
    let mut c = super::entry_anchor::contract();
    c["schema"] = "topal.boot-domain.retained-native-entry.x86_64/1".into();
    c["rule"] = RULE.into();
    c["vector_role"] = VECTOR_ROLE.into();
    c["adapter_role"] = ADAPTER.into();
    c["frame_unchanged"] = false.into();
    c["retained_frame_below_top"] = 184.into();
    c["landing_bytes"] = 128.into();
    c
}
pub(crate) fn contract(case: Case) -> serde_json::Value {
    serde_json::json!({"schema":"topal.boot-domain.retained-native.x86_64/1","rule":RULE,
        "runtime":ROLE,"adapter":ADAPTER,"vectors":VECTOR_ROLE,"case":case as u8,"helper":case.helper(),
        "probe":PROBE,"bsp":0,"original_case":1,"ack_mask":if case==Case::AfterComplete {3} else {0},
        "pending_mask":if case==Case::AfterComplete {0} else {3},"expected_record_state":if case==Case::AfterComplete {2} else {case as u8},
        "retained_frame_below_top":184,"landing_bytes":128,"retained_bytes":3968,
        "test_only":true,"shared_probe_effects":false,"native_qualified":false,
        "public_initialization":false,"production_qualified":false})
}

#[cfg(test)]
#[path = "systems_boot_domain_retained_native_tests.rs"]
mod tests;

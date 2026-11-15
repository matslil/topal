//! TOPAL-SYSTEMS-BOOT-DOMAIN-RETURNED-ADOPTION-001. Private inactive header;
//! object construction does not certify live adoption or a returned phase.
use crate::{CompileError, systems_image_backing::Plan};

pub(crate) const ROLE: &str = "boot-domain-returned-constructor";
pub(crate) const MAGIC: u64 = u64::from_le_bytes(*b"RETPHDR1");
pub(crate) const OBSERVE: &str = "p.r.observe";

pub(crate) fn constructor(plan: &Plan) -> Result<String, CompileError> {
    if !plan.has_returned_adoption()
        || !plan.has_returned_resource()
        || plan.provider_failure() != Some(super::syscall_context::Selection::Healthy)
        || plan.participant_mutable().is_empty()
    {
        return Err(CompileError::Tool(
            "E-SYSTEMS-RETURNED-ADOPTION: exact initial constructor selection required".into(),
        ));
    }
    let original = super::syscall_context::constructor()?;
    let at = "  %low = call i64 @p.inputs()\n  call void @p.domain.prepare()\n";
    if original.matches(at).count() != 1 {
        return Err(CompileError::Tool(
            "E-SYSTEMS-RETURNED-ADOPTION: missing exact validated constructor boundary".into(),
        ));
    }
    let mut ranges = String::new();
    for (index, (start, end)) in plan.participant_mutable().iter().enumerate() {
        let previous = if index == 0 {
            "false".into()
        } else {
            format!("%any{}", index - 1)
        };
        ranges += &format!(
            "  %lo{index} = icmp uge i64 %base,{start}\n  %hi{index} = icmp ule i64 %end,{end}\n  %in{index} = and i1 %lo{index},%hi{index}\n  %any{index} = or i1 {previous},%in{index}\n"
        );
    }
    ranges += &format!(
        "  call void @p.r.check(i1 %any{})\n",
        plan.participant_mutable().len() - 1
    );
    let mut writes = String::new();
    for (index, value) in header_values().into_iter().skip(1).enumerate() {
        writes += &format!("  call void @p.r.put(i64 {},i64 {value})\n", index + 1);
    }
    Ok(
        original.replacen(at, &(at.to_string() + "  call void @p.r.adopt()\n"), 1)
            + &include_str!("runtime/kernel_boot_domain_returned_adoption.ll")
                .replace("{{MUTABLE_RANGES}}", &ranges)
                .replace("{{HEADER_WRITES}}", &writes),
    )
}

/// The exact adopted header, expressed in the constructor's validated locals.
pub(super) fn header_values() -> Vec<String> {
    vec![
        "2".into(),
        MAGIC.to_string(),
        "1".into(),
        "256".into(),
        super::super::participant_backing::ISSUER.to_string(),
        "1".into(),
        "1".into(),
        "1".into(),
        "%base".into(),
        "%reservation".into(),
        "ptrtoint (ptr @topal_x86_image_boot_observation_v1 to i64)".into(),
        "ptrtoint (ptr @topal_x86_boot_domain_failure_v1 to i64)".into(),
        "%epoch".into(),
        "ptrtoint (ptr @topal_x86_participant_root_v1 to i64)".into(),
        "ptrtoint (ptr @topal_x86_participant_slots_v1 to i64)".into(),
        "ptrtoint (ptr @topal_x86_entry_experiment_v1 to i64)".into(),
        "%boot".into(),
        "%resource".into(),
        "%resource_end".into(),
        "ptrtoint (ptr @topal_x86_boot_domain_vectors_v1 to i64)".into(),
    ]
}

pub(crate) fn contract() -> serde_json::Value {
    serde_json::json!({"schema":"topal.boot-domain.returned-adoption.x86_64/1",
        "rule":"TOPAL-SYSTEMS-BOOT-DOMAIN-RETURNED-ADOPTION-001","constructor":ROLE,
        "magic":MAGIC,"header_version":1,"header_words":20,"reserved_words":[20,32],
        "states":{"empty":0,"constructing":1,"adopted_inactive":2},
        "sole_writer":"p.r.adopt","observer":OBSERVE,"observer_stages":[0,1,2],
        "initial_view":"retained initial bootstrap constructor after complete participant inputs/domain preparation",
        "native_qualified":false,"phase_initialized":false,"runtime_qualified":false,
        "remaining":"Actual native adoption and instance binding; invocation/phase contents, writers, safe later-root lookup and returned-purpose qualification remain separate"})
}

#[cfg(test)]
#[path = "systems_boot_domain_returned_adoption_tests.rs"]
mod tests;

//! TOPAL-SYSTEMS-BOOT-DOMAIN-RETURNED-CONTENT-001: inactive content only.
use crate::{CompileError, systems_image_backing::Plan};

pub(crate) const ROLE: &str = "boot-domain-returned-content-constructor";
pub(crate) const PROVIDER: &str = "topal_x86_systems_static_image_process_enter";
pub(crate) const CONTROLLER_STORAGE: &str = "topal_bootstrap_storage";
pub(crate) const OBSERVE: &str = "p.r.phase.observe";
pub(crate) const INITIALIZE: &str = "p.r.phase.initialize";

pub(crate) fn constructor(plan: &Plan) -> Result<String, CompileError> {
    if !plan.has_returned_content() || plan.returned_rejection().is_some() {
        return Err(CompileError::Tool(
            "E-SYSTEMS-RETURNED-CONTENT: explicit initial content selection required".into(),
        ));
    }
    let original = super::returned_adoption::constructor(plan)?;
    let call = "  call void @p.r.adopt()\n";
    let function = "define internal void @p.r.adopt() nounwind noinline noredzone noimplicitfloat {\n";
    let start = original.find(function).ok_or_else(|| {
        CompileError::Tool("E-SYSTEMS-RETURNED-CONTENT: missing adopter".into())
    })? + function.len();
    let end = original[start..]
        .find("  call void @p.r.observe(i64 1)\n")
        .ok_or_else(|| CompileError::Tool("E-SYSTEMS-RETURNED-CONTENT: missing view boundary".into()))?
        + start;
    let prerequisites = original[start..end]
        .replace("call void @p.r.observe(i64 0)", "call void @p.r.phase.observe(i64 0)");
    if original.matches(call).count() != 1 {
        return Err(CompileError::Tool(
            "E-SYSTEMS-RETURNED-CONTENT: missing exact post-adoption boundary".into(),
        ));
    }
    let mut checks = String::new();
    for (index, value) in super::returned_adoption::header_values()
        .into_iter()
        .chain(std::iter::repeat_n("0".into(), 12))
        .enumerate()
    {
        checks += &format!(
            "  %header{index} = call i64 @p.r.word(i64 {index})\n  %same{index} = icmp eq i64 %header{index},{value}\n  call void @p.r.check(i1 %same{index})\n"
        );
    }
    let (low, high) = super::super::image_contract::bootstrap_stack_range();
    let values = [
        "0".into(), // phase inactive
        "0".into(), // no invocation issued
        format!("ptrtoint (ptr @{PROVIDER} to i64)"),
        "%controller".into(),
        "0".into(), // no caller return boundary
        "104".into(),
        "0".into(), // no retired caller SP
        "0".into(), // no invocation root
        low.to_string(),
        high.to_string(),
        "0".into(), // no native result
    ];
    let mut writes = String::new();
    for (index, value) in values.into_iter().enumerate() {
        writes += &format!("  call void @p.r.put(i64 {},i64 {value})\n", index + 21);
    }
    let body = include_str!("runtime/kernel_boot_domain_returned_content.ll")
        .replace("{{PREREQUISITES}}", &prerequisites)
        .replace("{{HEADER_CHECKS}}", &checks)
        .replace("{{CONTENT_WRITES}}", &writes)
        .replace("{{STACK_START}}", &low.to_string())
        .replace("{{STACK_BYTES}}", &(high - low).to_string())
        .replace("{{STACK_END}}", &high.to_string());
    if body.contains("{{") {
        return Err(CompileError::Tool("E-SYSTEMS-RETURNED-CONTENT: unresolved ABI".into()));
    }
    Ok(original.replacen(call, &(call.to_string() + "  call void @p.r.phase.initialize()\n"), 1) + &body)
}

pub(crate) fn contract() -> serde_json::Value {
    let (low, high) = super::super::image_contract::bootstrap_stack_range();
    serde_json::json!({"schema":"topal.boot-domain.returned-content.x86_64/1",
        "rule":"TOPAL-SYSTEMS-BOOT-DOMAIN-RETURNED-CONTENT-001","constructor":ROLE,
        "initializer":INITIALIZE,"observer":OBSERVE,"observer_stages":[0,1,2],
        "content_words":[20,32],"publication_word":20,"version":1,"initializing":u64::MAX,
        "phases":{"inactive":0,"in_provider":1,"native_returned":2,"result_admitted":3,"active":4,"expired":5,"selected":6},
        "provider":PROVIDER,"controller":{"symbol":CONTROLLER_STORAGE,"allocation_bytes":65536,"offset":512,"bytes":416},
        "argument_bytes":104,"stack_resource":[low,high],"initial_invocation":0,
        "initial_phase":0,"native_qualified":false,"writers_activated":false,
        "returned_admission_qualified":false,"public_initialization":false,
        "remaining":"Actual inactive content initialization; safe later-root access and exact invocation writers/returned-phase native qualification remain required"})
}

#[cfg(test)]
#[path = "systems_boot_domain_returned_content_tests.rs"]
mod tests;

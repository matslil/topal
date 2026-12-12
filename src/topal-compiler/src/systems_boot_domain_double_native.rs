//! TOPAL-SYSTEMS-BOOT-DOMAIN-DOUBLE-FAULT-NATIVE-001. Explicit VM candidate only.
use crate::{CompileError, systems_user_extent::Owners};
pub(crate) const RULE: &str = "TOPAL-SYSTEMS-BOOT-DOMAIN-DOUBLE-FAULT-NATIVE-001";
pub(crate) const ROLE: &str = "boot-domain-double-fault-runtime";
pub(crate) const CONSTRUCTOR: &str = "boot-domain-double-fault-constructor";
pub(crate) const ADAPTER: &str = "boot-domain-double-fault-adapter";
pub(crate) const VECTORS: &str = "boot-domain-double-fault-vectors";
pub(crate) const PROBE_ROLE: &str = "boot-domain-double-fault-native-probe";
pub(crate) const VIEW_OFFSET: u64 = 2 * super::layout::SLOT_BYTES;
const RETAINED_BYTES: u64 = super::layout::STACK_BYTES - super::retained_entry::LANDING_BYTES;

fn replace(text: String, from: &str, to: &str) -> Result<String, CompileError> {
    if text.matches(from).count() != 1 {
        return Err(CompileError::Tool(
            "E-SYSTEMS-DOUBLE-FAULT: changed integration boundary".into(),
        ));
    }
    Ok(text.replacen(from, to, 1))
}
pub(crate) fn check(prefix: &str) -> String {
    assert!(matches!(prefix, "p" | "d"));
    include_str!("runtime/kernel_boot_domain_double_check.ll").replace("{{PREFIX}}", prefix)
}
pub(crate) fn constructor(owners: &Owners) -> Result<String, CompileError> {
    let text = super::user_probe::llvm(owners)?;
    let text = replace(
        text,
        "\nfault:\n  call void @topal_x86_boot_domain_kernel_probe_v1()\n  unreachable\n}",
        "\nfault:\n  call void @p.df.prepare()\n  call void @topal_x86_boot_domain_double_fault_probe_v1(ptr getelementptr (i8,ptr @topal_x86_participant_slots_v1,i64 77824))\n  unreachable\n}",
    )?;
    Ok(text + include_str!("runtime/kernel_boot_domain_double_prepare.ll") + &check("p"))
}
pub(crate) fn runtime(owners: &Owners) -> Result<String, CompileError> {
    let text = super::runtime_for(Some(owners))?;
    let text = replace(
        text,
        "  %wanted = sub i64 %top,56\n",
        "  %wanted = sub i64 %top,184\n",
    )?;
    let text = replace(
        text,
        "  %idt = add i64 %ex,8192\n",
        "  %original_idt = add i64 %ex,8192\n  %secondary_idt = add i64 ptrtoint (ptr @topal_x86_participant_slots_v1 to i64),73728\n  %is_ap = icmp eq i64 %slot,1\n  %idt = select i1 %is_ap,i64 %secondary_idt,i64 %original_idt\n",
    )?;
    // Keep the original route rejection ahead of any diagnostic read.
    let text = replace(
        text,
        "  br i1 %route,label %interpret,label %bad\n",
        "  br i1 %route,label %check_view,label %bad\ncheck_view:\n  %view_ok = call i1 @d.df.check()\n  br i1 %view_ok,label %interpret,label %bad\n",
    )?;
    Ok(text + &check("d"))
}
pub(crate) fn adapter() -> Result<String, CompileError> {
    replace(
        super::entry_anchor::llvm(),
        "  %not_probe = icmp ne i64 %vector,6\n  %preserve = and i1 %old,%not_probe\n  ret i1 %preserve\n",
        "  ret i1 %old\n",
    )
}
pub(crate) fn inspect_runtime(
    bytes: &[u8],
    disassembly: &str,
) -> Result<serde_json::Value, CompileError> {
    let mut proof = super::inspection::inspect_double_fault_runtime(bytes, disassembly)?;
    if proof["calls"]["d.df.check"] != serde_json::json!(["d.read"])
        || !only_caller(&proof, "d.df.check", "d.context")
        || proof["conservative_stack_bytes"]
            .as_u64()
            .is_none_or(|v| v > RETAINED_BYTES)
    {
        return Err(CompileError::Tool(
            "E-SYSTEMS-DOUBLE-FAULT: invalid checked context closure".into(),
        ));
    }
    proof["qualification_role"] = ROLE.into();
    proof["double_fault"] = contract();
    Ok(proof)
}
pub(crate) fn inspect_constructor(
    bytes: &[u8],
    disassembly: &str,
) -> Result<serde_json::Value, CompileError> {
    let mut proof = super::super::participant_entry::inspect_double_fault(bytes, disassembly)?;
    let expected = serde_json::json!([
        "p.c.snapshot",
        "p.df.check",
        "p.read",
        "p.require",
        "p.write",
        "p.zero"
    ]);
    if proof["calls"]["p.df.prepare"] != expected
        || proof["calls"]["p.df.check"] != serde_json::json!(["p.read"])
        || !only_caller(&proof, "p.df.check", "p.df.prepare")
        || !only_caller(&proof, "p.df.prepare", "p.domain.user_wait")
        || !only_caller(&proof, super::double_fault::PROBE, "p.domain.user_wait")
    {
        return Err(CompileError::Tool(
            "E-SYSTEMS-DOUBLE-FAULT: invalid preparation closure".into(),
        ));
    }
    proof["qualification_role"] = CONSTRUCTOR.into();
    proof["double_fault"] = contract();
    Ok(proof)
}
pub(crate) fn inspect_adapter(
    bytes: &[u8],
    disassembly: &str,
) -> Result<serde_json::Value, CompileError> {
    let mut proof = super::entry_anchor::inspect(bytes, disassembly)?;
    proof["qualification_role"] = ADAPTER.into();
    Ok(proof)
}
pub(crate) fn inspect_vectors(bytes: &[u8]) -> Result<serde_json::Value, CompileError> {
    let mut proof = super::retained_entry::inspect(bytes)?;
    proof["qualification_role"] = VECTORS.into();
    Ok(proof)
}
pub(crate) fn inspect_probe(bytes: &[u8]) -> Result<serde_json::Value, CompileError> {
    let mut proof = super::double_fault::inspect(bytes)?;
    proof["qualification_role"] = PROBE_ROLE.into();
    Ok(proof)
}
pub(crate) fn entry_contract() -> serde_json::Value {
    serde_json::json!({"schema":"topal.boot-domain.double-fault-entry.x86_64/1","rule":RULE,
        "vectors":VECTORS,"adapter":ADAPTER,"runtime":ROLE,
        "entry":super::entry_anchor::ENTRY,"copy":super::retained_entry::COPY,
        "dispatch":super::retained_entry::DISPATCH,"stop":super::retained_entry::STOP,
        "retained_frame_below_top":184,"landing_bytes":128,"retained_bytes":3968,
        "raw_anchor_only":true,"bsp_original_recovery_gates":true,
        "native_qualified":false,"public_initialization":false})
}
pub(crate) fn contract() -> serde_json::Value {
    serde_json::json!({"schema":"topal.boot-domain.double-fault-native.x86_64/1","rule":RULE,
        "runtime":ROLE,"constructor":CONSTRUCTOR,"adapter":ADAPTER,"vectors":VECTORS,"probe_role":PROBE_ROLE,
        "probe":super::double_fault::PROBE,"view_slot":2,"view_offset":VIEW_OFFSET,"view_bytes":8192,
        "idt_bytes":4096,"operand_offset":4096,"operand_bytes":10,"membership":2,
        "first_reason":4104,"fault_member":1,"fault_vector":8,"fault_ist":3,"fault_error":0,
        "retained_frame_below_top":184,"landing_bytes":128,"retained_bytes":3968,
        "test_only":true,"new_owner":false,"native_qualified":false,
        "public_initialization":false,"production_qualified":false})
}

fn only_caller(proof: &serde_json::Value, target: &str, expected: &str) -> bool {
    let Some(calls) = proof["calls"].as_object() else {
        return false;
    };
    calls.contains_key(expected)
        && calls.iter().all(|(name, edges)| {
            edges.as_array().is_some_and(|edges| {
                edges.iter().all(serde_json::Value::is_string)
                    && edges.iter().any(|edge| edge.as_str() == Some(target)) == (name == expected)
            })
        })
}

// Component construction has no path to image publication. The runtime
// already counts exception entry, including the normalized seven words.
fn combined_stack(
    runtime: &serde_json::Value,
    adapter: &serde_json::Value,
) -> Result<u64, CompileError> {
    runtime["conservative_stack_bytes"]
        .as_u64()
        .zip(adapter["adapter_stack_bytes"].as_u64())
        .filter(|&(runtime, adapter)| runtime > 0 && adapter > 0)
        .and_then(|(runtime, adapter)| runtime.checked_add(adapter))
        .filter(|sum| *sum <= RETAINED_BYTES)
        .ok_or_else(|| {
            CompileError::Tool("E-SYSTEMS-DOUBLE-FAULT: unbounded retained stack".into())
        })
}

#[path = "systems_boot_domain_double_native_tests.rs"]
mod tests;

//! TOPAL-SYSTEMS-BOOT-DOMAIN-RETURNED-ADOPTION-001 / TK-DEC-305.
//! Source-built misuse fixtures, never a relaxation of adopter prerequisites.
use crate::{CompileError, systems_image_backing::Plan};

pub(crate) const ROLE: &str = "boot-domain-returned-rejection";

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
#[repr(u64)]
pub(crate) enum Selection {
    Repeated = 1,
    LaterView = 2,
}

pub(crate) fn constructor(plan: &Plan) -> Result<String, CompileError> {
    let selection = plan.returned_rejection().ok_or_else(|| {
        CompileError::Tool(
            "E-SYSTEMS-RETURNED-REJECTION: explicit misuse selection required".into(),
        )
    })?;
    let original = super::returned_adoption::constructor(plan)?;
    let (from, to) = match selection {
        Selection::Repeated => (
            "  call void @p.r.adopt()\n".to_string(),
            "  call void @p.r.adopt()\n  call void @p.r.adopt()\n".to_string(),
        ),
        Selection::LaterView => {
            let verify = super::super::participant_continuation::bridge::VERIFY;
            let from =
                format!("define i64 @{verify}() nounwind noinline noredzone noimplicitfloat {{\n");
            let to = format!(
                "{from}  %rejection_root = call i64 @p.cr3()\n  %initial_view = icmp eq i64 %rejection_root,1052672\n  br i1 %initial_view,label %ordinary,label %misuse\nmisuse:\n  call void @p.r.adopt()\n  br label %ordinary\nordinary:\n"
            );
            (from, to)
        }
    };
    if original.matches(&from).count() != 1 {
        return Err(CompileError::Tool(
            "E-SYSTEMS-RETURNED-REJECTION: missing exact native misuse boundary".into(),
        ));
    }
    Ok(original.replacen(&from, &to, 1))
}

pub(crate) fn contract(selection: Selection) -> serde_json::Value {
    serde_json::json!({"schema":"topal.boot-domain.returned-adoption-rejection.x86_64/1",
        "rule":"TOPAL-SYSTEMS-BOOT-DOMAIN-RETURNED-ADOPTION-001","selection":selection as u64,
        "constructor":ROLE,"adopter":"p.r.adopt","rejector":"p.r.check",
        "expected_stages":if selection == Selection::Repeated {vec![0,1,2,0,1,3]} else {vec![0,1,2,0,3]},
        "rejected_attempt_word_lookups":if selection == Selection::Repeated {1} else {0},
        "native_qualified":false,"phase_initialized":false,"runtime_qualified":false,
        "remaining":"Actual selected native rejection and post-detach halt; no returned-phase activation"})
}

#[cfg(test)]
#[path = "systems_boot_domain_returned_rejection_tests.rs"]
mod tests;

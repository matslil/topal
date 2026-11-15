//! TOPAL-SYSTEMS-BOOT-DOMAIN-RETURNED-WRITERS-001. Private experiment only.
use crate::{CompileError, systems_user_extent::Owners};

pub(crate) const ROLE: &str = "boot-domain-returned-writer-runtime";
pub(crate) const HOOK: &str = "topal_x86_returned_phase_hook_v1";
pub(crate) const PROCESS_RETURN: &str = "topal_x86_returned_process_return_v1";
pub(crate) const SITES: [&str; 6] = [
    "topal_x86_returned_hook_site_0_v1", "topal_x86_returned_hook_site_1_v1",
    "topal_x86_returned_hook_site_2_v1", "topal_x86_returned_hook_site_3_v1",
    "topal_x86_returned_hook_site_4_v1", "topal_x86_returned_hook_site_5_v1",
];

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
#[repr(u64)]
pub(crate) enum Selection { Healthy = 0, ExpiredRejection = 1 }

pub(crate) fn runtime(owners: &Owners, selection: Selection) -> Result<String, CompileError> {
    owners.validate()?;
    let mut declarations = format!("declare void @{PROCESS_RETURN}()\n");
    let mut cases = String::new();
    let mut returns = String::new();
    for (kind, site) in SITES.iter().enumerate().take(if selection == Selection::Healthy {5} else {6}) {
        declarations += &format!("declare void @{site}()\n");
        cases += &format!("i64 {kind},label %site{kind} ");
        returns += &format!("site{kind}:\n  ret i64 ptrtoint (ptr @{site} to i64)\n");
    }
    let bindings = owner_bindings(owners);
    let mut header = String::new();
    let (low, high) = super::super::image_contract::bootstrap_stack_range();
    let expected: Vec<(usize,String)> = vec![
        (0,"2".into()),(1,super::returned_adoption::MAGIC.to_string()),(2,"1".into()),(3,"256".into()),
        (4,super::super::participant_backing::ISSUER.to_string()),(5,"1".into()),(6,"1".into()),(7,"1".into()),
        (8,"ptrtoint (ptr @topal_x86_returned_phase_storage_v1 to i64)".into()),
        (9,"ptrtoint (ptr @topal_x86_kernel_reservation_end_v1 to i64)".into()),
        (10,"ptrtoint (ptr @topal_x86_image_boot_observation_v1 to i64)".into()),
        (11,"ptrtoint (ptr @topal_x86_boot_domain_failure_v1 to i64)".into()),(12,"1".into()),
        (13,"ptrtoint (ptr @topal_x86_participant_root_v1 to i64)".into()),
        (14,"ptrtoint (ptr @topal_x86_participant_slots_v1 to i64)".into()),
        (15,"ptrtoint (ptr @topal_x86_entry_experiment_v1 to i64)".into()),
        (16,"%boot16".into()),(17,"%boot17".into()),(18,"%boot18".into()),
        (19,"ptrtoint (ptr @topal_x86_boot_domain_vectors_v1 to i64)".into()),(20,"1".into()),
        (23,"ptrtoint (ptr @topal_x86_systems_static_image_process_enter to i64)".into()),
        (24,"ptrtoint (ptr getelementptr (i8,ptr @topal_bootstrap_storage,i64 512) to i64)".into()),
        (26,"104".into()),(29,low.to_string()),(30,high.to_string()),
    ];
    for (i, value) in expected {
        header += &format!("  %h{i} = call i64 @v.word(i64 {i})\n  %eq{i} = icmp eq i64 %h{i},{value}\n  call void @v.require(i1 %eq{i})\n");
    }
    let body = include_str!("runtime/kernel_boot_domain_returned_writers.ll")
        .replace("{{DECLARATIONS}}",&declarations).replace("{{SITE_CASES}}",&cases)
        .replace("{{SITE_RETURNS}}",&returns).replace("{{OWNER_BINDINGS}}",&bindings)
        .replace("{{HEADER_CHECKS}}",&header).replace("{{STACK_START}}",&low.to_string())
        .replace("{{STACK_END}}",&high.to_string()).replace("{{STACK_MIN}}",&(low+4096).to_string());
    if body.contains("{{") {return Err(CompileError::Tool("E-SYSTEMS-RETURNED-WRITERS: unresolved binding".into()));}
    Ok(super::syscall_context::runtime(owners)?+&body)
}

// Preserve the complete original validator and exclusion text in both paths.
pub(super) fn owner_bindings(owners: &Owners) -> String {
    let mut bindings = String::new();
    let all = std::iter::once(owners.bootstrap).chain(owners.roles).collect::<Vec<_>>();
    for (i, owner) in all.iter().enumerate() {
        bindings += &format!("  %token{i} = getelementptr i8,ptr @topal_x86_frame_root_tokens_v1,i64 {}\n  %owner{i} = call i64 @d.owner(ptr %token{i},i64 {},i64 {})\n  call void @d.local_put(ptr %owners,i64 {i},i64 %owner{i})\n",owner.slot*24,owner.count,owner.pins);
        for (j, prior) in all[..i].iter().enumerate() {
            bindings += &format!("  %end{i}_{j} = add i64 %owner{i},{}\n  %end{j}_{i} = add i64 %owner{j},{}\n  %lo{i}_{j} = icmp ule i64 %end{i}_{j},%owner{j}\n  %hi{i}_{j} = icmp ule i64 %end{j}_{i},%owner{i}\n  %apart{i}_{j} = or i1 %lo{i}_{j},%hi{i}_{j}\n  call void @v.require(i1 %apart{i}_{j})\n",owner.count*4096,prior.count*4096);
        }
    }
    bindings
}

pub(crate) fn contract(selection: Selection) -> serde_json::Value {
    serde_json::json!({"schema":"topal.boot-domain.returned-writers.x86_64/1",
        "rule":"TOPAL-SYSTEMS-BOOT-DOMAIN-RETURNED-WRITERS-001","selection":selection as u64,
        "runtime":ROLE,"hook":HOOK,"sites":&SITES[..if selection==Selection::Healthy {5} else {6}],
        "process_return":PROCESS_RETURN,"callback_kinds":["begin","returned","admitted","retired","expired","require-active"],
        "controller_bytes":624,"argument_bytes":104,"native_qualified":false,
        "returned_terminal_admission":false,"public_initialization":false})
}

#[cfg(test)]
#[path = "systems_boot_domain_returned_writers_tests.rs"]
mod tests;

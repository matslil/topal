// Private test components retain their original Rust module paths. Keeping
// registration here leaves the production boot adapter within its file bound.
#[path = "systems_boot_image_fixture.rs"]
mod fixture;
#[path = "systems_boot_image_contract.rs"]
pub(crate) mod image_contract;
pub(crate) use fixture::unpublished_component_fixture;

#[path = "systems_boot_domain_failure.rs"]
pub(crate) mod domain_failure;
#[path = "systems_boot_participant_backing.rs"]
pub(crate) mod participant_backing;
#[path = "systems_boot_participant_continuation.rs"]
pub(crate) mod participant_continuation;
#[path = "systems_boot_participant_entry.rs"]
pub(crate) mod participant_entry;
#[path = "systems_boot_startup.rs"]
pub(crate) mod startup;

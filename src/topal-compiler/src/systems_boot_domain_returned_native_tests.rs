//! Candidate construction is separate from executing the four native cases.
use super::*;
use std::{fs, path::Path};

#[test]
fn returned_native_cases_are_explicit_and_preserve_component_constructor_and_adapter() {
    let layout=super::super::returned_resource::tests::test_layout();
    let previous=crate::systems_image_backing::Plan::for_phase_selection(&layout).unwrap();
    assert!(previous.returned_native().is_none());
    for case in [Case::Healthy,Case::Returned,Case::Early,Case::Expired] {
        let plan=crate::systems_image_backing::Plan::for_returned_native(&layout,case).unwrap();
        assert_eq!(plan.returned_native(),Some(case));
        assert!(plan.has_normalized_view() && plan.has_entry_anchor() && !plan.has_phase_selection());
        assert_eq!(super::super::entry_anchor::constructor(&plan).unwrap(),super::super::entry_anchor::constructor(&previous).unwrap());
        assert_eq!(adapter().unwrap(),super::super::returned_terminal::adapter().unwrap());
        assert_eq!(contract(case)["native_qualified"],false);
    }
}

#[test]
#[ignore = "bounded full candidate reconstruction; no VM execution"]
fn returned_native_constructs_four_candidates_and_preserves_phase_image() {
    for case in [Case::Healthy,Case::Returned,Case::Early,Case::Expired] {
        let build=super::super::native_tests::prepare_returned_native_fixture(case);
        let contract:serde_json::Value=serde_json::from_slice(&fs::read(build.join("boot-domain-contract.json")).unwrap()).unwrap();
        assert_eq!(contract["schema"],"topal.boot-domain.returned-native-fixture.x86_64/1");
        assert_eq!(contract["returned_native"],super::contract(case));
        assert!(contract["entry_anchor"]["combined_runtime_stack_bytes"].as_u64().unwrap()<=4096);
        eprintln!("returned native candidate {case:?}: {}",build.display());
    }
    let previous=super::super::native_tests::prepare_phase_selection_fixture();
    let root=Path::new(env!("CARGO_MANIFEST_DIR")).join("../..");
    let receipt:serde_json::Value=serde_json::from_slice(&fs::read(root.join(
        "linux-kernel/tools/user-memory/results/stage-4-phase-selection.json")).unwrap()).unwrap();
    for name in ["kernel.elf","bzImage"] {
        let bytes=fs::read(previous.join(name)).unwrap();
        assert_eq!(crate::artifact::sha256(&bytes),receipt["artifacts"][name]["sha256"].as_str().unwrap());
        assert_eq!(bytes.len() as u64,receipt["artifacts"][name]["bytes"].as_u64().unwrap());
    }
    eprintln!("returned native preserved phase: {}",previous.display());
}

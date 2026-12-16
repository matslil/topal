//! Explicit construction/closure evidence; native qualification remains separate.
use super::*;

#[test]
fn normalized_view_plan_and_adapter_are_explicit_and_old_inspector_refuses() {
    let layout=super::super::returned_resource::tests::test_layout();
    let old=crate::systems_image_backing::Plan::for_entry_anchor(&layout).unwrap();
    assert!(!old.has_normalized_view());
    let plan=crate::systems_image_backing::Plan::for_normalized_view(&layout).unwrap();
    assert!(plan.has_normalized_view() && plan.has_entry_anchor());
    assert_eq!(super::super::entry_anchor::constructor(&old).unwrap(),
        super::super::entry_anchor::constructor(&plan).unwrap());
    let tools=crate::LlvmTools::discover(None).unwrap();
    let work=crate::systems_tail_publication::Scratch::new().unwrap();
    crate::systems_frame_publication::compile(ROLE,&llvm().unwrap(),&tools,&work.0).unwrap();
    let bytes=std::fs::read(work.0.join(format!("{ROLE}.o"))).unwrap();
    let disassembly=std::fs::read_to_string(work.0.join(format!("{ROLE}-disassembly.stdout.log"))).unwrap();
    let proof=inspect(&bytes,&disassembly).unwrap();
    assert!(super::super::entry_anchor::inspect(&bytes,&disassembly).is_err());
    assert_eq!(proof["raw_anchor_only"],false);
    assert_eq!(proof["record_lookup"],false);
    assert_eq!(proof["normalized_view"]["phase_consumption"],false);
    assert!(proof["adapter_stack_bytes"].as_u64().unwrap()<256);
}

#[test]
#[ignore = "requires bounded full construction; zero VM runs"]
fn normalized_view_constructs_and_preserves_preceding_entry_image() {
    let build=super::super::native_tests::prepare_normalized_view_fixture();
    let contract:serde_json::Value=serde_json::from_slice(&std::fs::read(build.join("boot-domain-contract.json")).unwrap()).unwrap();
    assert_eq!(contract["schema"],"topal.boot-domain.normalized-view-fixture.x86_64/1");
    assert_eq!(contract["normalized_view"],super::contract());
    assert!(contract["entry_anchor"]["combined_runtime_stack_bytes"].as_u64().unwrap()<=4096);
    eprintln!("normalized view build-only: {}",build.display());
    let prior=super::super::native_tests::prepare_entry_anchor_fixture();
    let repo=std::path::Path::new(env!("CARGO_MANIFEST_DIR")).join("../..");
    let reference:serde_json::Value=serde_json::from_slice(&std::fs::read(repo.join(
        "linux-kernel/tools/user-memory/results/stage-4-entry-anchor.json")).unwrap()).unwrap();
    for name in ["kernel.elf","bzImage"] {
        let actual=std::fs::read(prior.join(name)).unwrap();
        let expected=&reference["artifacts"][name];
        assert_eq!(crate::artifact::sha256(&actual),expected["sha256"].as_str().unwrap());
        assert_eq!(actual.len() as u64,expected["bytes"].as_u64().unwrap());
    }
    eprintln!("normalized view unchanged entry: {}",prior.display());
}

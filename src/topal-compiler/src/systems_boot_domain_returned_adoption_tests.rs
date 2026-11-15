use super::*;
use object::{Object, ObjectSymbol};

#[test]
fn returned_adoption_has_closed_constructor_and_preserves_old_inspector_refusal() {
    // TOPAL-SYSTEMS-BOOT-DOMAIN-RETURNED-ADOPTION-001: object evidence only.
    let layout = super::super::returned_resource::tests::test_layout();
    let plan = Plan::for_returned_adoption(&layout).unwrap();
    let text = constructor(&plan).unwrap();
    assert!(constructor(&Plan::for_returned_resource(&layout).unwrap()).is_err());
    let tools = crate::LlvmTools::discover(None).unwrap();
    let work = crate::systems_tail_publication::Scratch::new().unwrap();
    crate::systems_frame_publication::compile(ROLE, &text, &tools, &work.0).unwrap();
    let raw = std::fs::read(work.0.join(format!("{ROLE}.o"))).unwrap();
    let disassembly =
        std::fs::read_to_string(work.0.join(format!("{ROLE}-disassembly.stdout.log"))).unwrap();
    assert!(super::super::super::participant_entry::inspect_domain(&raw, &disassembly).is_err());
    let proof =
        super::super::super::participant_entry::inspect_returned_adoption(&raw, &disassembly)
            .unwrap();
    assert!(proof["conservative_stack_bytes"].as_u64().unwrap() <= 8192);
    assert_eq!(
        proof["returned_record_adoption"]["phase_initialized"],
        false
    );
    let object = object::File::parse(raw.as_slice()).unwrap();
    assert!(object.symbol_by_name(OBSERVE).unwrap().is_definition());
    let calls = &proof["calls"];
    assert_eq!(
        calls["p.r.check"],
        serde_json::json!(["p.park", "p.r.observe"])
    );
    assert!(
        !calls["p.r.controls"]
            .as_array()
            .unwrap()
            .iter()
            .any(|name| name == "p.r.word")
    );
    assert_eq!(text.matches("  call void @p.r.adopt()\n").count(), 1);
    assert!(text.contains(
        "  %low = call i64 @p.inputs()\n  call void @p.domain.prepare()\n  call void @p.r.adopt()\n"
    ));
}

#[test]
#[ignore = "requires bounded complete reconstruction; no VM is launched"]
fn returned_adoption_final_image_constructs_without_returned_phase_activation() {
    let build = super::super::native_tests::prepare_returned_adoption_fixture();
    let record: serde_json::Value =
        serde_json::from_slice(&std::fs::read(build.join("boot-domain-contract.json")).unwrap())
            .unwrap();
    assert_eq!(
        record["schema"],
        "topal.boot-domain.returned-adoption-fixture.x86_64/1"
    );
    assert_eq!(record["returned_adoption"]["phase_initialized"], false);
    eprintln!("returned adoption build-only: {}", build.display());
    let baseline = super::super::native_tests::prepare_returned_resource_fixture();
    let repository = std::path::Path::new(env!("CARGO_MANIFEST_DIR")).join("../..");
    let previous: serde_json::Value = serde_json::from_slice(&std::fs::read(repository.join(
        "linux-kernel/tools/user-memory/results/stage-4-returned-provider-inactive-storage.json"
    )).unwrap()).unwrap();
    let old = repository.join(previous["cases"]["selected"]["build"].as_str().unwrap());
    for name in ["kernel.elf", "bzImage"] {
        assert!(
            std::fs::read(baseline.join(name)).unwrap() == std::fs::read(old.join(name)).unwrap(),
            "adoption must preserve the preceding inactive-storage profile"
        );
    }
    eprintln!(
        "returned adoption unchanged inactive baseline: {}",
        baseline.display()
    );
}

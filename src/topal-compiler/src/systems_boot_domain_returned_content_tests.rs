use super::*;

#[test]
fn returned_content_is_explicit_once_only_and_rejected_by_old_inspectors() {
    // TOPAL-SYSTEMS-BOOT-DOMAIN-RETURNED-CONTENT-001: object evidence only.
    let layout = super::super::returned_resource::tests::test_layout();
    assert!(constructor(&Plan::for_returned_adoption(&layout).unwrap()).is_err());
    let plan = Plan::for_returned_content(&layout).unwrap();
    let text = constructor(&plan).unwrap();
    assert!(text.contains("  call void @p.r.adopt()\n  call void @p.r.phase.initialize()\n"));
    assert_eq!(text.matches("  call void @p.r.phase.initialize()\n").count(), 1);
    assert!(text.contains("cmpxchg ptr %claim_at,i64 0,i64 -1 acq_rel acquire"));
    assert!(text.contains("store atomic i64 1,ptr %claim_at release"));
    assert!(text.find("call void @p.r.view(i64 %controller,i64 416)").unwrap()
        < text.find("%header0 = call i64 @p.r.word(i64 0)").unwrap());
    let tools = crate::LlvmTools::discover(None).unwrap();
    let work = crate::systems_tail_publication::Scratch::new().unwrap();
    crate::systems_frame_publication::compile(ROLE, &text, &tools, &work.0).unwrap();
    let raw = std::fs::read(work.0.join(format!("{ROLE}.o"))).unwrap();
    let disassembly = std::fs::read_to_string(work.0.join(format!("{ROLE}-disassembly.stdout.log"))).unwrap();
    let entry = super::super::super::participant_entry::inspect_returned_content(&raw, &disassembly).unwrap();
    assert!(super::super::super::participant_entry::inspect_returned_adoption(&raw, &disassembly).is_err());
    assert!(super::super::super::participant_entry::inspect_returned_rejection(&raw, &disassembly).is_err());
    assert!(entry["conservative_stack_bytes"].as_u64().unwrap() <= 8192);
    assert_eq!(entry["returned_content"]["writers_activated"], false);
    assert_eq!(entry["calls"]["p.r.check"], serde_json::json!(["p.park", "p.r.observe"]));
    assert_eq!(entry["calls"].as_object().unwrap().iter()
        .filter(|(_,v)|v.as_array().unwrap().iter().any(|n|n==INITIALIZE)).count(), 1);
}

#[test]
#[ignore = "requires bounded complete construction; launches no VM"]
fn returned_content_constructs_and_preserves_preceding_healthy_images() {
    let build = super::super::native_tests::prepare_returned_content_fixture();
    eprintln!("returned content build-only: {}", build.display());
    let healthy = super::super::native_tests::prepare_returned_adoption_fixture();
    let repository = std::path::Path::new(env!("CARGO_MANIFEST_DIR")).join("../..");
    let prior: serde_json::Value = serde_json::from_slice(&std::fs::read(repository.join(
        "linux-kernel/tools/user-memory/results/stage-4-returned-record-rejection.json"
    )).unwrap()).unwrap();
    for name in ["kernel.elf", "bzImage"] {
        let bytes = std::fs::read(healthy.join(name)).unwrap();
        let old = &prior["cases"]["Repeated"]["baseline_artifacts"][name];
        assert_eq!(crate::artifact::sha256(&bytes), old["sha256"].as_str().unwrap());
        assert_eq!(bytes.len() as u64, old["bytes"].as_u64().unwrap());
    }
    eprintln!("returned content unchanged healthy: {}", healthy.display());
}

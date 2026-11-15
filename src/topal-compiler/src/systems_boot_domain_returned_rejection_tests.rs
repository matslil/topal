use super::*;

#[test]
fn returned_rejection_preserves_adopter_body_and_closed_local_disposition() {
    // TOPAL-SYSTEMS-BOOT-DOMAIN-RETURNED-ADOPTION-001: object evidence only.
    let layout = super::super::returned_resource::tests::test_layout();
    let healthy_plan = Plan::for_returned_adoption(&layout).unwrap();
    assert!(constructor(&healthy_plan).is_err());
    let healthy = super::super::returned_adoption::constructor(&healthy_plan).unwrap();
    let suffix = "@topal_x86_returned_phase_storage_v1 = external global";
    let tools = crate::LlvmTools::discover(None).unwrap();
    for selection in [Selection::Repeated, Selection::LaterView] {
        let plan = Plan::for_returned_rejection(&layout, selection).unwrap();
        let text = constructor(&plan).unwrap();
        assert_eq!(
            &healthy[healthy.find(suffix).unwrap()..],
            &text[text.find(suffix).unwrap()..]
        );
        assert_eq!(text.matches("  call void @p.r.adopt()\n").count(), 2);
        let work = crate::systems_tail_publication::Scratch::new().unwrap();
        crate::systems_frame_publication::compile(ROLE, &text, &tools, &work.0).unwrap();
        let proof: serde_json::Value = serde_json::from_slice(
            &std::fs::read(work.0.join(format!("{ROLE}-component.json"))).unwrap(),
        )
        .unwrap();
        assert!(proof["conservative_stack_bytes"].as_u64().unwrap() <= 8192);
        assert_eq!(
            proof["calls"]["p.r.check"],
            serde_json::json!(["p.park", "p.r.observe"])
        );
        let incoming = proof["calls"]
            .as_object()
            .unwrap()
            .iter()
            .filter(|(_, v)| v.as_array().unwrap().iter().any(|n| n == "p.r.adopt"))
            .map(|(k, _)| k.as_str())
            .collect::<Vec<_>>();
        assert_eq!(
            incoming.len(),
            if selection == Selection::Repeated {
                1
            } else {
                2
            }
        );
    }
}

#[test]
#[ignore = "requires bounded complete source builds; no VM is launched"]
fn returned_rejection_images_preserve_preceding_healthy_kernel() {
    for selection in [Selection::Repeated, Selection::LaterView] {
        let build = super::super::native_tests::prepare_returned_rejection_fixture(selection);
        eprintln!(
            "returned rejection build-only {selection:?}: {}",
            build.display()
        );
    }
    let healthy = super::super::native_tests::prepare_returned_adoption_fixture();
    let repository = std::path::Path::new(env!("CARGO_MANIFEST_DIR")).join("../..");
    let previous: serde_json::Value =
        serde_json::from_slice(
            &std::fs::read(repository.join(
                "linux-kernel/tools/user-memory/results/stage-4-returned-record-adoption.json",
            ))
            .unwrap(),
        )
        .unwrap();
    for name in ["kernel.elf", "bzImage"] {
        let old = &previous["artifacts"][name];
        let bytes = std::fs::read(healthy.join(name)).unwrap();
        assert_eq!(
            crate::artifact::sha256(&bytes),
            old["sha256"].as_str().unwrap()
        );
        assert_eq!(bytes.len() as u64, old["bytes"].as_u64().unwrap());
    }
    eprintln!(
        "returned rejection unchanged healthy: {}",
        healthy.display()
    );
}

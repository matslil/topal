use super::*;

fn layout() -> crate::SystemsKernelImageLayout {
    crate::SystemsKernelImageLayout {
        schema: "topal.kernel-image-layout.x86_64/1".into(),
        kernel_sha256: "compile-only".into(),
        minimum_granule: 4096,
        large_granule: 2097152,
        address_limit: 1073741824,
        spans: vec![
            crate::SystemsKernelImageSpan {
                start: 0x200000,
                end: 0x201000,
                role: crate::SystemsKernelImageRole::Immutable,
            },
            crate::SystemsKernelImageSpan {
                start: 0x201000,
                end: 0x400000,
                role: crate::SystemsKernelImageRole::Mutable,
            },
        ],
        subdivided_regions: vec![],
        image_leaf_storage_bytes: 0,
    }
}

#[test]
fn participant_backing_component_is_closed_and_does_not_enable_the_old_profile() {
    // TOPAL-SYSTEMS-BOOT-PARTICIPANT-BACKING-001.
    use crate::systems_image_backing as backing;
    let checked = crate::systems_frame_policy_binding::check(
        &backing::with_retained_image_tables(&crate::systems_frame_target::root_tests::root()),
        &crate::systems_frame_target::root_tests::input(),
    )
    .unwrap();
    let layout = layout();
    let plan = backing::Plan::for_participant_backing(&layout).unwrap();
    let (_, _, binding) =
        crate::systems_artifact::generate_image_backing_root(&checked, &plan).unwrap();
    let text = backing::llvm(&plan, &binding).unwrap();
    assert!(!text.contains("{{"));
    assert_eq!(text.matches("call void @e.support(i1 true)").count(), 1);
    assert_eq!(text.matches("call void @e.support(i1 false)").count(), 1);
    let old = backing::llvm(
        &backing::Plan::for_startup_storage(&layout).unwrap(),
        &binding,
    )
    .unwrap();
    assert!(!old.contains("@e.support"));
    let tools = crate::LlvmTools::discover(None).unwrap();
    let work = crate::systems_tail_publication::Scratch::new().unwrap();
    crate::systems_frame_publication::compile("image-tables", &text, &tools, &work.0).unwrap();
    let bytes = std::fs::read(work.0.join("image-tables.o")).unwrap();
    let record = backing::inspect_selected(&bytes, true).unwrap();
    assert!(record["combined_boot_stack_bytes"].as_u64().unwrap() <= 8192);
    crate::systems_tail_linked::prepare(&tools, &work.0.join("image-tables.o"), "image-tables")
        .unwrap();
}

#[test]
fn participant_backing_requires_exact_mutable_image_geometry() {
    use crate::systems_image_backing::Plan;
    let mut image = layout();
    let plan = Plan::for_participant_backing(&image).unwrap();
    assert!(plan.matches(&image).unwrap());
    image.spans[1].end -= 4096;
    assert!(!plan.matches(&image).unwrap());
    image.spans.pop();
    assert!(Plan::for_participant_backing(&image).is_err());
}

#[test]
#[ignore = "requires the bounded authorized VM and read-only GDB observations"]
fn participant_backing_is_owned_rebased_retained_and_verified_in_the_vm() {
    use crate::systems_image_backing::Plan;
    use std::{fs, path::Path, process::Command};
    let repo = Path::new(env!("CARGO_MANIFEST_DIR")).join("../..");
    let nonce = std::time::SystemTime::now()
        .duration_since(std::time::UNIX_EPOCH)
        .unwrap()
        .as_nanos();
    let work = repo.join(format!(
        "linux-kernel/.cache/x86_64/participant-backing-user-{}-{nonce}",
        std::process::id()
    ));
    fs::create_dir_all(&work).unwrap();
    let tools = crate::LlvmTools::discover(None).unwrap();
    let image = crate::systems_user_extent::source_fixture::build(&work, &tools);
    let (seed, mut actual) =
        crate::systems_frame_target::root_tests::prepare_image_backing_fixture(&image, &work, None);
    let mut attempts =
        vec![serde_json::json!({"build":seed,"seed_only":true,"loaded_during_sizing":false})];
    let mut selected = None;
    for _ in 0..6 {
        let plan = Plan::for_participant_backing(&actual).unwrap();
        let (candidate, layout) =
            crate::systems_frame_target::root_tests::prepare_image_backing_fixture(
                &image,
                &work,
                Some(&plan),
            );
        let matched = plan.matches(&layout).unwrap();
        attempts.push(
            serde_json::json!({"build":candidate,"matched_final_partition_and_template":matched,
            "pages":plan.pages(),"loaded_during_sizing":false}),
        );
        fs::write(
            work.join("sizing-attempts.json"),
            serde_json::to_vec_pretty(&attempts).unwrap(),
        )
        .unwrap();
        if matched {
            let bindings: serde_json::Value = serde_json::from_slice(
                &fs::read(candidate.join("image-backing-bindings.json")).unwrap(),
            )
            .unwrap();
            fs::write(candidate.join("image-tables-plan-binding.json"),serde_json::to_vec_pretty(&serde_json::json!({
                "kernel_sha256":layout.kernel_sha256,"layout":layout,"bindings":bindings,"retained":true,
                "startup_storage":true,"participant_backing":true,"matched_final_partition_and_template":true,
                "protected_context":false,"production_qualified":false})).unwrap()).unwrap();
            let binding =
                contract(&fs::read(candidate.join("kernel.elf")).unwrap(), &layout).unwrap();
            fs::write(
                candidate.join("participant-backing-contract.json"),
                serde_json::to_vec_pretty(&binding).unwrap(),
            )
            .unwrap();
            selected = Some(candidate);
            break;
        }
        actual = layout;
    }
    let guest = selected.expect("participant support did not converge; no candidate loaded");
    eprintln!("final participant backing candidate: {}", guest.display());
    crate::systems_tail_owner::run_tail_native_fixture(
        &guest,
        "image-tables-native",
        Command::new("python3")
            .arg(repo.join("linux-kernel/labs/qemu/x86_64/participant_backing_inspect.py"))
            .arg(&guest),
    );
    let record: serde_json::Value =
        serde_json::from_slice(&fs::read(guest.join("image-tables-observations.json")).unwrap())
            .unwrap();
    assert_eq!(record["passed"], true);
    assert_eq!(record["participant_backing"]["final_owner_retained"], true);
    assert_eq!(record["participant_backing"]["processor_startup"], false);
    assert_eq!(record["successful_execs"], 3);
}

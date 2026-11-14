use super::*;

fn prepare_fixture(mode: Mode) -> std::path::PathBuf {
    use crate::systems_image_backing::Plan;
    use std::{fs, path::Path};
    let repo = Path::new(env!("CARGO_MANIFEST_DIR")).join("../..");
    let nonce = std::time::SystemTime::now()
        .duration_since(std::time::UNIX_EPOCH)
        .unwrap()
        .as_nanos();
    let work = repo.join(format!(
        "linux-kernel/.cache/x86_64/participant-continuation-{}-{nonce}",
        std::process::id()
    ));
    fs::create_dir_all(&work).unwrap();
    let tools = crate::LlvmTools::discover(None).unwrap();
    let image = crate::systems_user_extent::source_fixture::build(&work, &tools);
    let (seed, mut actual) =
        crate::systems_frame_target::root_tests::prepare_image_backing_fixture(&image, &work, None);
    let mut attempts =
        vec![serde_json::json!({"build":seed,"seed_only":true,"loaded_during_sizing":false})];
    for _ in 0..6 {
        let plan = Plan::for_participant_continuation(&actual, mode).unwrap();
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
            let binding: serde_json::Value = serde_json::from_slice(
                &fs::read(candidate.join("image-backing-bindings.json")).unwrap(),
            )
            .unwrap();
            fs::write(candidate.join("image-tables-plan-binding.json"),serde_json::to_vec_pretty(&serde_json::json!({
                "kernel_sha256":layout.kernel_sha256,"layout":layout,"bindings":binding,
                "retained":true,"startup_storage":true,"participant_backing":true,"entry_experiment":true,
                "participant_continuation":true,"matched_final_partition_and_template":true,
                "source_initialization_certified":false,"protected_context":false,"production_qualified":false})).unwrap()).unwrap();
            let record = contract(
                &fs::read(candidate.join("kernel.elf")).unwrap(),
                &layout,
                mode,
            )
            .unwrap();
            fs::write(
                candidate.join("participant-continuation-contract.json"),
                serde_json::to_vec_pretty(&record).unwrap(),
            )
            .unwrap();
            fs::write(
                candidate.join("participant-backing-contract.json"),
                serde_json::to_vec_pretty(&record["backing"]).unwrap(),
            )
            .unwrap();
            eprintln!(
                "final participant continuation candidate: {}",
                candidate.display()
            );
            return candidate;
        }
        actual = layout;
    }
    panic!("participant continuation layout did not converge; no candidate loaded");
}

#[test]
#[ignore = "requires bounded complete native toolchain build; does not execute a VM"]
fn participant_continuation_final_image_binds_both_stack_domains_and_retained_snapshot() {
    let build = prepare_fixture(Mode::Normal);
    let record: serde_json::Value = serde_json::from_slice(
        &std::fs::read(build.join("participant-continuation-contract.json")).unwrap(),
    )
    .unwrap();
    assert_eq!(record["terminal"], false);
    assert_eq!(record["source_initialization_certified"], false);
    assert_eq!(record["bridge_caller_stack_bytes"], 64);
    assert_eq!(record["snapshot_words"], 77248);
}

fn run_native(mode: Mode) {
    let build = prepare_fixture(mode);
    let repo = std::path::Path::new(env!("CARGO_MANIFEST_DIR")).join("../..");
    let status = std::process::Command::new("python3")
        .arg(repo.join("linux-kernel/labs/qemu/x86_64/participant_continuation_inspect.py"))
        .arg(&build)
        .status()
        .unwrap();
    assert!(
        status.success(),
        "private continuation VM: {}",
        build.display()
    );
    let record: serde_json::Value = serde_json::from_slice(
        &std::fs::read(build.join("participant-continuation-observations.json")).unwrap(),
    )
    .unwrap();
    assert_eq!(record["passed"], true);
    assert_eq!(record["source_initialization_certified"], false);
    assert_eq!(record["source_continuation_executed"], mode == Mode::Normal);
    assert_eq!(
        record["bridge_returns"],
        if mode == Mode::Normal { 2 } else { 0 }
    );
}

#[test]
#[ignore = "requires bounded native QEMU and complete toolchain"]
fn source_root_retains_real_participants_through_ordinary_application_continuation() {
    run_native(Mode::Normal);
}

#[test]
#[ignore = "requires bounded native QEMU and complete toolchain"]
fn source_root_participant_continuation_withheld_acknowledgment_never_returns() {
    run_native(Mode::WithholdAcknowledgment);
}

#[test]
#[ignore = "requires bounded native QEMU and complete toolchain"]
fn source_root_participant_continuation_late_acknowledgment_never_returns() {
    run_native(Mode::LateAcknowledgment);
}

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
fn participant_continuation_support_has_distinct_lifetime_checks_and_preserves_old_stack_limit() {
    use crate::systems_image_backing as backing;
    use object::Object as _;
    let checked = crate::systems_frame_policy_binding::check(
        &backing::with_retained_image_tables(&crate::systems_frame_target::root_tests::root()),
        &crate::systems_frame_target::root_tests::input(),
    )
    .unwrap();
    let plan = backing::Plan::for_participant_continuation(&layout(), Mode::Normal).unwrap();
    let (root, _, binding) =
        crate::systems_artifact::generate_image_backing_root(&checked, &plan).unwrap();
    let file = object::File::parse(root.as_slice()).unwrap();
    assert!(file.symbol_by_name(bridge::CALL).is_some());
    assert!(
        file.symbol_by_name(entry::DRIVER).is_none(),
        "source caller must use the context bridge"
    );
    let text = backing::llvm(&plan, &binding).unwrap();
    assert_eq!(text.matches("call void @c.support.verify()").count(), 1);
    assert_eq!(text.matches("call void @e.support(i1 false)").count(), 0);
    assert_eq!(
        text.matches("call void @s.startup.verify(i64 %b,i64 %p)")
            .count(),
        0
    );
    assert!(text.contains(&format!(
        "@{} = global [{} x i64] zeroinitializer",
        state::SNAPSHOT,
        state::WORDS
    )));
    let tools = crate::LlvmTools::discover(None).unwrap();
    let work = crate::systems_tail_publication::Scratch::new().unwrap();
    crate::systems_frame_publication::compile(TABLE_ROLE, &text, &tools, &work.0).unwrap();
    let bytes = std::fs::read(work.0.join(format!("{TABLE_ROLE}.o"))).unwrap();
    let proof = backing::inspect_continuation(&bytes).unwrap();
    assert_eq!(proof["external_bridge_caller_bytes"], 64);
    assert!(proof["combined_boot_stack_bytes"].as_u64().unwrap() <= 8192);
    assert!(backing::inspect_selected(&bytes, true).is_err());
    crate::systems_tail_linked::prepare(
        &tools,
        &work.0.join(format!("{TABLE_ROLE}.o")),
        TABLE_ROLE,
    )
    .unwrap();
}

#[test]
fn participant_continuation_bridge_has_exact_imports_and_separate_stack_bounds() {
    use object::{Object as _, ObjectSection as _, ObjectSymbol as _};
    let bytes = bridge::object().unwrap();
    let proof = bridge::inspect(&bytes).unwrap();
    assert_eq!(proof["caller_stack_bytes"], 64);
    assert_eq!(proof["borrowed_stack_bytes"], 8192);
    let file = object::File::parse(bytes.as_slice()).unwrap();
    let imports = file
        .symbols()
        .filter(|s| s.is_undefined())
        .filter_map(|s| s.name().ok())
        .filter(|s| !s.is_empty())
        .collect::<std::collections::BTreeSet<_>>();
    assert_eq!(
        imports,
        std::collections::BTreeSet::from([
            entry::DRIVER,
            bridge::VERIFY,
            bridge::STATE,
            "topal_x86_participant_slots_v1",
            entry::JOURNAL,
            "topal_x86_systems_fatal"
        ])
    );
    let returned = file.symbol_by_name(bridge::RETURN).unwrap();
    let section = file
        .section_by_index(returned.section_index().unwrap())
        .unwrap();
    assert_eq!(section.data().unwrap()[returned.address() as usize], 0xc3);
    let (at, _) = section.file_range().unwrap();
    let mut changed = bytes.clone();
    changed[at as usize] ^= 1;
    assert!(bridge::inspect(&changed).is_err());
}

#[test]
fn participant_continuation_constructor_preserves_bsp_controls_and_has_a_bounded_return() {
    // TOPAL-SYSTEMS-BOOT-PARTICIPANT-CONTINUATION-EXPERIMENT-001.
    // Object evidence only. No VM or ordinary continuation is claimed here.
    let text = llvm(Mode::Normal);
    assert!(!text.contains("{{"));
    let driver = text
        .split("define i64 @topal_x86_boot_participant_experiment_v1()")
        .nth(1)
        .unwrap()
        .split("\n}")
        .next()
        .unwrap();
    for instruction in [
        "lgdt",
        "lidt",
        "ltr",
        "call void @p.wcr0",
        "call void @p.wmsr",
    ] {
        assert!(
            !driver.contains(instruction),
            "BSP control mutation: {instruction}"
        );
    }
    assert!(driver.contains("ret i64 1"));
    assert!(driver.contains("%clock_returned = icmp eq"));
    let tools = crate::LlvmTools::discover(None).unwrap();
    let work = crate::systems_tail_publication::Scratch::new().unwrap();
    crate::systems_frame_publication::compile(ROLE, &text, &tools, &work.0).unwrap();
    let bytes = std::fs::read(work.0.join(format!("{ROLE}.o"))).unwrap();
    let disassembly =
        std::fs::read_to_string(work.0.join(format!("{ROLE}-disassembly.stdout.log"))).unwrap();
    let proof = entry::inspect_continuation(&bytes, &disassembly).unwrap();
    assert!(proof["conservative_stack_bytes"].as_u64().unwrap() <= 8192);
    assert!(
        entry::inspect(&bytes, &disassembly).is_err(),
        "terminal validator cannot certify the new route"
    );
}

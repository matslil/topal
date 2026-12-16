use super::*;
use crate::systems_image_backing as backing;

pub(crate) fn test_layout() -> SystemsKernelImageLayout {
    SystemsKernelImageLayout {
        schema: "topal.kernel-image-layout.x86_64/1".into(),
        kernel_sha256: "compile-only".into(),
        minimum_granule: 4096,
        large_granule: 2097152,
        address_limit: 1073741824,
        spans: vec![
            crate::SystemsKernelImageSpan {
                start: 0x200000,
                end: 0x201000,
                role: SystemsKernelImageRole::Immutable,
            },
            crate::SystemsKernelImageSpan {
                start: 0x201000,
                end: 0x400000,
                role: SystemsKernelImageRole::Mutable,
            },
        ],
        subdivided_regions: vec![],
        image_leaf_storage_bytes: 0,
    }
}

#[test]
fn returned_resource_selection_keeps_old_immutable_backing_and_has_no_phase_writer() {
    // TOPAL-SYSTEMS-BOOT-DOMAIN-RETURNED-PHASE-001. Object evidence only.
    let layout = test_layout();
    let selected = backing::Plan::for_returned_resource(&layout).unwrap();
    assert!(selected.has_returned_resource());
    let old = backing::Plan::for_provider_failure(
        &layout,
        super::super::syscall_context::Selection::Healthy,
    )
    .unwrap();
    assert!(!old.has_returned_resource());
    let checked = crate::systems_frame_policy_binding::check(
        &backing::with_boot_participants(&crate::systems_frame_target::root_tests::root()),
        &crate::systems_frame_target::root_tests::input(),
    )
    .unwrap();
    let (_, _, bindings) =
        crate::systems_artifact::generate_image_backing_root(&checked, &selected).unwrap();
    let text = backing::llvm(&selected, &bindings).unwrap();
    let old_text = backing::llvm(&old, &bindings).unwrap();
    assert!(!old_text.contains(SYMBOL));
    assert_eq!(
        text.matches(
            format!("@{SYMBOL} = global [{WORDS} x i64] zeroinitializer,align {ALIGNMENT}")
                .as_str()
        )
        .count(),
        1
    );
    assert_eq!(
        text.matches(
            format!("call void @e.range(i64 ptrtoint (ptr @{SYMBOL} to i64),i64 {BYTES})").as_str()
        )
        .count(),
        1
    );
    assert_eq!(
        text.matches(
            format!(
                "call void @k.image.verify_zero(i64 ptrtoint (ptr @{SYMBOL} to i64),i64 {WORDS})"
            )
            .as_str()
        )
        .count(),
        1
    );
    // No controller/mailbox or immutable-snapshot exception was introduced.
    assert!(text.contains("call void @k.image.verify_zero(i64 %tail,i64 496)"));
    assert_eq!(text.matches(format!("@{SYMBOL}").as_str()).count(), 3);
    let tools = crate::LlvmTools::discover(None).unwrap();
    let work = crate::systems_tail_publication::Scratch::new().unwrap();
    crate::systems_frame_publication::compile(super::super::TABLE_ROLE, &text, &tools, &work.0)
        .unwrap();
    let bytes = std::fs::read(work.0.join(format!("{}.o", super::super::TABLE_ROLE))).unwrap();
    let object = object::File::parse(bytes.as_slice()).unwrap();
    let symbol = object.symbol_by_name(SYMBOL).unwrap();
    assert_eq!((symbol.size(), symbol.address() % ALIGNMENT), (BYTES, 0));
    let section = object
        .section_by_index(symbol.section_index().unwrap())
        .unwrap();
    assert_eq!(section.kind(), SectionKind::UninitializedData);
    let inspected = backing::inspect_continuation(&bytes).unwrap();
    assert!(inspected["combined_boot_stack_bytes"].as_u64().unwrap() <= 8192);
}

#[test]
fn returned_resource_extension_refuses_ambiguous_missing_and_duplicate_templates() {
    let template = "  call void @e.range(i64 %journal,i64 256)\n  call void @k.image.verify_zero(i64 %journal,i64 32)\n";
    let selected = table_support(template.into()).unwrap();
    assert!(table_support(String::new()).is_err());
    assert!(table_support(template.repeat(2)).is_err());
    assert!(table_support(selected).is_err());
}

#[test]
#[ignore = "requires bounded complete image construction; zero VM executions"]
fn returned_resource_final_image_binds_declared_storage_without_phase_activation() {
    // A complete fresh source/object/link/adapter reconstruction, not a data
    // symbol pasted into an existing image. This deliberately executes no VM.
    let build = super::super::native_tests::prepare_returned_resource_fixture();
    let bytes = std::fs::read(build.join("boot-domain-contract.json")).unwrap();
    let binding: serde_json::Value = serde_json::from_slice(&bytes).unwrap();
    assert_eq!(
        binding["schema"],
        "topal.boot-domain.returned-storage-fixture.x86_64/1"
    );
    let resource = &binding["returned_resource"];
    assert_eq!(
        resource["schema"],
        "topal.boot-domain.returned-storage.x86_64/1"
    );
    assert_eq!(resource["region"]["bytes"], BYTES);
    assert_eq!(
        resource["initial_words"],
        serde_json::json!(vec![0_u64; WORDS as usize])
    );
    for field in [
        "native_execution",
        "live_ownership_certified",
        "phase_initialized",
        "writers_qualified",
        "current_mapping_qualified",
        "runtime_qualified",
    ] {
        assert_eq!(resource[field], false);
    }
    eprintln!("returned resource build-only: {}", build.display());
    let baseline = super::super::native_tests::prepare_provider_fixture(
        super::super::syscall_context::Selection::Healthy,
    );
    let repository = std::path::Path::new(env!("CARGO_MANIFEST_DIR")).join("../..");
    let qualified: serde_json::Value = serde_json::from_slice(
        &std::fs::read(repository.join(
            "linux-kernel/tools/user-memory/results/stage-4-boot-domain-provider-fatal.json",
        ))
        .unwrap(),
    )
    .unwrap();
    let previous = repository.join(qualified["cases"]["Healthy"]["build"].as_str().unwrap());
    for name in ["kernel.elf", "bzImage"] {
        assert!(
            std::fs::read(baseline.join(name)).unwrap()
                == std::fs::read(previous.join(name)).unwrap(),
            "the inactive storage selection must not change the preceding provider profile"
        );
    }
    eprintln!(
        "returned resource unchanged baseline: {}",
        baseline.display()
    );
}

//! Full private-image integration. These tests never imply public admission.
use super::*;
use std::{
    fs,
    path::{Path, PathBuf},
};

fn prepare_fixture(mode: Mode) -> PathBuf {
    let repo = Path::new(env!("CARGO_MANIFEST_DIR")).join("../..");
    let nonce = std::time::SystemTime::now()
        .duration_since(std::time::UNIX_EPOCH)
        .unwrap()
        .as_nanos();
    let work = repo.join(format!(
        "linux-kernel/.cache/x86_64/boot-domain-{}-{nonce}",
        std::process::id()
    ));
    fs::create_dir_all(&work).unwrap();
    let tools = crate::LlvmTools::discover(None).unwrap();
    let image = if mode == Mode::UserspaceFault {
        crate::systems_user_extent::source_fixture::build_boot_domain(&work, &tools)
    } else {
        crate::systems_user_extent::source_fixture::build(&work, &tools)
    };
    let (seed, mut actual) =
        crate::systems_frame_target::root_tests::prepare_image_backing_fixture(&image, &work, None);
    let mut attempts =
        vec![serde_json::json!({"build":seed,"seed_only":true,"loaded_during_sizing":false})];
    for _ in 0..6 {
        let plan = crate::systems_image_backing::Plan::for_domain_failure(&actual, mode).unwrap();
        let (candidate, layout) =
            crate::systems_frame_target::root_tests::prepare_image_backing_fixture(
                &image,
                &work,
                Some(&plan),
            );
        let matched = plan.matches(&layout).unwrap();
        attempts.push(serde_json::json!({"build":candidate,"matched_final_partition_and_template":matched,"pages":plan.pages(),"loaded_during_sizing":false}));
        fs::write(
            work.join("sizing-attempts.json"),
            serde_json::to_vec_pretty(&attempts).unwrap(),
        )
        .unwrap();
        if matched {
            let record = contract(
                &fs::read(candidate.join("kernel.elf")).unwrap(),
                &layout,
                mode,
            )
            .unwrap();
            fs::write(
                candidate.join("boot-domain-contract.json"),
                serde_json::to_vec_pretty(&record).unwrap(),
            )
            .unwrap();
            let binding: serde_json::Value = serde_json::from_slice(
                &fs::read(candidate.join("image-backing-bindings.json")).unwrap(),
            )
            .unwrap();
            fs::write(candidate.join("image-tables-plan-binding.json"), serde_json::to_vec_pretty(&serde_json::json!({
                "kernel_sha256":layout.kernel_sha256,"layout":layout,"bindings":binding,
                "retained":true,"startup_storage":true,"participant_backing":true,"entry_experiment":true,
                "participant_continuation":true,"domain_failure":true,"matched_final_partition_and_template":true,
                "source_initialization_certified":false,"protected_context":false,"production_qualified":false})).unwrap()).unwrap();
            eprintln!("final retained domain candidate: {}", candidate.display());
            return candidate;
        }
        actual = layout;
    }
    panic!("retained domain layout did not converge; no candidate loaded");
}

#[test]
#[ignore = "requires bounded complete native toolchain build; does not execute a VM"]
fn boot_domain_failure_final_image_links_all_routes_and_retained_state() {
    use object::{Object as _, ObjectSymbol as _};
    let build = prepare_fixture(Mode::Healthy);
    let bytes = fs::read(build.join("kernel.elf")).unwrap();
    let file = object::File::parse(bytes.as_slice()).unwrap();
    for (symbol, size) in [(JOURNAL, 2048), (TABLE, 8192)] {
        assert_eq!(file.symbol_by_name(symbol).unwrap().size(), size);
    }
    for symbol in [
        HANDLER,
        ABORT,
        super::super::participant_continuation::bridge::CALL,
    ] {
        assert!(file.symbol_by_name(symbol).unwrap().is_definition());
    }
    let inputs: serde_json::Value =
        serde_json::from_slice(&fs::read(build.join("linked-inputs.json")).unwrap()).unwrap();
    for role in [ROLE, RUNTIME_ROLE, CONSTRUCTOR_ROLE, TABLE_ROLE] {
        assert_eq!(
            inputs
                .as_array()
                .unwrap()
                .iter()
                .filter(|r| r["role"] == role)
                .count(),
            1
        );
    }
}

#[test]
#[ignore = "requires bounded QEMU and complete toolchain; ordinary source-built workload"]
fn boot_domain_failure_healthy_domain_retains_routes_through_ordinary_execution() {
    let build = prepare_fixture(Mode::Healthy);
    let script = Path::new(env!("CARGO_MANIFEST_DIR"))
        .join("../../linux-kernel/labs/qemu/x86_64/boot_domain_inspect.py");
    let status = std::process::Command::new("python3")
        .arg(script)
        .arg(&build)
        .status()
        .unwrap();
    assert!(
        status.success(),
        "retained healthy domain VM: {}",
        build.display()
    );
}

#[test]
#[ignore = "requires bounded native QEMU and complete toolchain; compiler-owned AP fault"]
fn boot_domain_failure_real_kernel_fault_enters_both_terminal_routes() {
    let build = prepare_fixture(Mode::KernelFault);
    let script = Path::new(env!("CARGO_MANIFEST_DIR"))
        .join("../../linux-kernel/labs/qemu/x86_64/boot_domain_fault_inspect.py");
    let status = std::process::Command::new("python3")
        .arg(script)
        .arg(&build)
        .arg("--verify-halt")
        .status()
        .unwrap();
    assert!(
        status.success(),
        "retained domain fault VM: {}",
        build.display()
    );
}

#[test]
#[ignore = "requires bounded native QEMU; actual USER publication and AP kernel fault"]
fn boot_domain_failure_real_kernel_fault_interrupts_ordinary_userspace() {
    let build = prepare_fixture(Mode::UserspaceFault);
    let script = Path::new(env!("CARGO_MANIFEST_DIR"))
        .join("../../linux-kernel/labs/qemu/x86_64/boot_domain_fault_inspect.py");
    let status = std::process::Command::new("python3")
        .arg(script)
        .arg(&build)
        .args(["--verify-halt", "--userspace"])
        .status()
        .unwrap();
    assert!(
        status.success(),
        "retained domain USER fault VM: {}",
        build.display()
    );
}

#[test]
#[ignore = "requires bounded native QEMU; unqualified AP root remains pending"]
fn boot_domain_failure_unqualified_current_root_cannot_acknowledge_terminal_entry() {
    let build = prepare_fixture(Mode::UnqualifiedRoot);
    let script = Path::new(env!("CARGO_MANIFEST_DIR"))
        .join("../../linux-kernel/labs/qemu/x86_64/boot_domain_fault_inspect.py");
    let status = std::process::Command::new("python3")
        .arg(script).arg(&build).args(["--verify-halt","--reject-context"])
        .status().unwrap();
    assert!(status.success(),"unqualified current context VM: {}",build.display());
}

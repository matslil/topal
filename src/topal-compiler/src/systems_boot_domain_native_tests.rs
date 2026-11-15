//! Full private-image integration. These tests never imply public admission.
use super::*;
use std::{
    fs,
    path::{Path, PathBuf},
};

fn prepare_fixture(mode: Mode) -> PathBuf {
    prepare_fixture_selected(mode, false)
}

pub(super) fn prepare_fixture_selected(mode: Mode, source: bool) -> PathBuf {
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
        let plan = if source {
            crate::systems_image_backing::Plan::for_source_participants(&actual, mode)
        } else {
            crate::systems_image_backing::Plan::for_domain_failure(&actual, mode)
        }
        .unwrap();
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
            let mut record = contract(
                &fs::read(candidate.join("kernel.elf")).unwrap(),
                &layout,
                mode,
            )
            .unwrap();
            if source {
                record["source_lowering"] = super::source_lowering::binding(&candidate);
            }
            fs::write(
                candidate.join("boot-domain-contract.json"),
                serde_json::to_vec_pretty(&record).unwrap(),
            )
            .unwrap();
            let binding: serde_json::Value = serde_json::from_slice(
                &fs::read(candidate.join("image-backing-bindings.json")).unwrap(),
            )
            .unwrap();
            let mut plan_binding = serde_json::json!({
                "kernel_sha256":layout.kernel_sha256,"layout":layout,"bindings":binding,
                "retained":true,"startup_storage":true,"participant_backing":true,"entry_experiment":true,
                "participant_continuation":true,"domain_failure":true,"matched_final_partition_and_template":true,
                "source_initialization_certified":false,"protected_context":false,"production_qualified":false});
            if source {
                plan_binding["source_operations_lowered"] = true.into();
            }
            fs::write(
                candidate.join("image-tables-plan-binding.json"),
                serde_json::to_vec_pretty(&plan_binding).unwrap(),
            )
            .unwrap();
            eprintln!("final retained domain candidate: {}", candidate.display());
            return candidate;
        }
        actual = layout;
    }
    panic!("retained domain layout did not converge; no candidate loaded");
}

fn reconstruct_image(mode: Mode) {
    // TOPAL-SYSTEMS-BOOT-DOMAIN-CONTEXT-001. Build evidence only; no VM runs.
    use object::{Object as _, ObjectSymbol as _};
    let build = prepare_fixture(mode);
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
    let constructor = if mode == Mode::UserspaceFault {
        user_probe::ROLE
    } else {
        CONSTRUCTOR_ROLE
    };
    for role in [ROLE, RUNTIME_ROLE, constructor, TABLE_ROLE] {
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
    let names = vec![
        "kernel.elf".to_string(),
        "bzImage".into(),
        "root.o".into(),
        "image-tables-domain.o".into(),
        format!("{constructor}.o"),
        "boot-domain-runtime.o".into(),
        "boot-domain-fault-entry.o".into(),
        "participant-continuation-bridge.o".into(),
        "boot-domain-contract.json".into(),
        "image-tables-plan-binding.json".into(),
    ];
    let artifacts = names
        .into_iter()
        .map(|name| {
            let data = fs::read(build.join(&name)).unwrap();
            (
                name,
                serde_json::json!({"bytes":data.len(),"sha256":crate::artifact::sha256(&data)}),
            )
        })
        .collect::<serde_json::Map<_, _>>();
    let record = serde_json::json!({"build":build,"mode":mode as u64,"artifacts":artifacts,
        "native_execution":false,"scope":"Complete image reconstruction and link inspection only"});
    let path = build.join("boot-domain-reconstruction.json");
    fs::write(&path, serde_json::to_vec_pretty(&record).unwrap()).unwrap();
    eprintln!("linked boot-domain reconstruction: {}", path.display());
}

#[test]
#[ignore = "requires bounded complete native toolchain build; does not execute a VM"]
fn boot_domain_failure_final_image_links_all_routes_and_retained_state() {
    reconstruct_image(Mode::Healthy);
}

#[test]
#[ignore = "requires bounded complete image reconstruction; does not execute a VM"]
fn boot_domain_context_reconstruct_kernel_image() {
    reconstruct_image(Mode::KernelFault);
}

#[test]
#[ignore = "requires bounded complete image reconstruction; does not execute a VM"]
fn boot_domain_context_reconstruct_user_image() {
    reconstruct_image(Mode::UserspaceFault);
}

#[test]
#[ignore = "requires bounded complete image reconstruction; does not execute a VM"]
fn boot_domain_context_reconstruct_unqualified_root_image() {
    reconstruct_image(Mode::UnqualifiedRoot);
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
        .arg(script)
        .arg(&build)
        .args(["--verify-halt", "--reject-context"])
        .status()
        .unwrap();
    assert!(
        status.success(),
        "unqualified current context VM: {}",
        build.display()
    );
}

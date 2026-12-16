//! TOPAL-SYSTEMS-BOOT-PARTICIPANT-SOURCE-LOWERING-001.
//! Actual checked operations in a qualification fixture; public gate stays shut.
use super::Mode;
use std::{fs, path::Path};
use topal_language::compiler::CompilerSystemsOperation as O;

pub(super) fn binding(build: &Path) -> serde_json::Value {
    let source = fs::read_to_string(build.join("root.t")).unwrap();
    let checked = crate::systems_frame_policy_binding::check(
        &source,
        &crate::systems_frame_target::root_tests::input(),
    )
    .unwrap();
    let operations = &checked.program.bootstrap.handler.operations;
    let initializations = operations
        .iter()
        .enumerate()
        .filter_map(|(i, op)| matches!(op, O::InitializeBootParticipants { .. }).then_some(i))
        .collect::<Vec<_>>();
    let retentions = operations
        .iter()
        .enumerate()
        .filter_map(|(i, op)| matches!(op, O::RetainBootParticipantsForKernelLifetime).then_some(i))
        .collect::<Vec<_>>();
    assert_eq!(initializations.len(), 1);
    assert_eq!(retentions, vec![initializations[0] + 1]);
    assert!(
        matches!(&operations[initializations[0] - 1], O::ConsoleWrite { text }
        if text == "TOPAL_KERNEL_IMAGE_TABLES_RETAINED")
    );
    assert!(
        matches!(&operations[retentions[0] + 1], O::ConsoleWrite { text }
        if text == "TOPAL_BOOT_PARTICIPANTS_ARRIVED")
    );
    let trace = crate::systems_artifact::semantic_trace(&checked.program).unwrap();
    let participant_trace = trace
        .into_iter()
        .filter(|row| row.starts_with("topal.systems.boot-participants."))
        .collect::<Vec<_>>();
    assert_eq!(participant_trace.len(), 2);
    serde_json::json!({
        "rule":"TOPAL-SYSTEMS-BOOT-PARTICIPANT-SOURCE-LOWERING-001",
        "source_sha256":crate::artifact::sha256(source.as_bytes()),
        "root_object_sha256":crate::artifact::sha256(&fs::read(build.join("root.o")).unwrap()),
        "initialization_operation_index":initializations[0],"retention_operation_index":retentions[0],
        "initialization":"topal.systems.boot-participants.initialize/1",
        "retention":"topal.systems.boot-participants.retain-kernel-lifetime/1",
        "entry":"topal.systems.entry.boot-participant/1",
        "semantic_trace":participant_trace,
        "healthy_bridge_operations":[0,1,1],"console_starts_entry":false,
        "public_initialization_certified":false,
    })
}

fn run(mode: Mode) {
    let build = super::native_tests::prepare_fixture_selected(mode, true);
    let repo = Path::new(env!("CARGO_MANIFEST_DIR")).join("../..");
    let script = repo.join("linux-kernel/labs/qemu/x86_64/boot_domain_inspect.py");
    let mut command = std::process::Command::new("python3");
    if mode == Mode::Healthy {
        command.arg(script);
    } else {
        command.arg(repo.join("linux-kernel/labs/qemu/x86_64/boot_domain_fault_inspect.py"));
    }
    command.arg(&build);
    if mode != Mode::Healthy {
        command.arg("--verify-halt");
    }
    if mode == Mode::UserspaceFault {
        command.arg("--userspace");
    }
    if mode == Mode::UnqualifiedRoot {
        command.arg("--reject-context");
    }
    assert!(
        command.status().unwrap().success(),
        "source/native fixture: {}",
        build.display()
    );
}

#[test]
#[ignore = "requires bounded native QEMU and complete checked source/toolchain"]
fn boot_participant_source_native_healthy() {
    run(Mode::Healthy);
}

#[test]
#[ignore = "requires bounded native QEMU; real AP fault before source arrival"]
fn boot_participant_source_native_kernel_fault() {
    run(Mode::KernelFault);
}

#[test]
#[ignore = "requires bounded native QEMU; actual source retention and USER interruption"]
fn boot_participant_source_native_user_fault() {
    run(Mode::UserspaceFault);
}

#[test]
#[ignore = "requires bounded native QEMU; rejected context cannot return source arrival"]
fn boot_participant_source_native_rejected_context() {
    run(Mode::UnqualifiedRoot);
}

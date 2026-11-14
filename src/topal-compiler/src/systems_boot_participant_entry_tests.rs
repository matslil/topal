use super::*;

#[test]
fn participant_entry_component_has_closed_calls_local_register_sites_and_owned_stack_bound() {
    // TOPAL-SYSTEMS-BOOT-PARTICIPANT-EXPERIMENT-001. Compile-only evidence:
    // neither creating this object nor inspecting it acknowledges a CPU.
    let text = llvm(Mode::Normal);
    assert!(!text.contains("{{"));
    let tools = crate::LlvmTools::discover(None).unwrap();
    let work = crate::systems_tail_publication::Scratch::new().unwrap();
    crate::systems_frame_publication::compile(ROLE, &text, &tools, &work.0).unwrap();
    let bytes = std::fs::read(work.0.join(format!("{ROLE}.o"))).unwrap();
    let disassembly =
        std::fs::read_to_string(work.0.join(format!("{ROLE}-disassembly.stdout.log"))).unwrap();
    let record = inspect(&bytes, &disassembly).unwrap();
    assert!(record["conservative_stack_bytes"].as_u64().unwrap() <= 8192);
    // A control instruction transplanted into a regular helper is rejected.
    let changed = disassembly.replace("<p.cpuid>:", "<p.read>:");
    assert!(inspect(&bytes, &changed).is_err());
    let changed = disassembly.replace("cpuid", "rdtsc");
    assert!(inspect(&bytes, &changed).is_err());
    let changed = disassembly.clone() + "\n1: jmpq *%rax\n";
    assert!(inspect(&bytes, &changed).is_err());
    crate::systems_tail_linked::prepare(&tools, &work.0.join(format!("{ROLE}.o")), ROLE).unwrap();
}

#[test]
fn participant_entry_trampoline_is_owned_bounded_and_has_typed_fixups() {
    // TOPAL-SYSTEMS-BOOT-PARTICIPANT-EXPERIMENT-001.
    let t = trampoline();
    assert_eq!(t.bytes.len(), 2048);
    assert_eq!(&t.bytes[..2], &[0xfa, 0xfc]);
    assert_eq!(&t.bytes[0x1e0..0x1e4], &[0xfa, 0xf4, 0xeb, 0xfd]);
    assert_eq!(&t.bytes[0x3e0..0x3e4], &[0xfa, 0xf4, 0xeb, 0xfd]);
    assert_eq!(t.fixups.len(), 6);
    assert!(
        t.fixups
            .iter()
            .all(|f| f.offset + f.bytes <= 2048 && [4, 8].contains(&f.bytes))
    );
    assert!(
        t.fixups
            .windows(2)
            .all(|p| p[0].offset + p[0].bytes <= p[1].offset)
    );
    assert_eq!(
        t.fixups
            .iter()
            .filter(|f| f.target == "startup")
            .map(|f| f.addend)
            .collect::<Vec<_>>(),
        vec![512, 384, 1024, 768]
    );
    assert_eq!(t.fixups.last().unwrap().target, "target");
}

fn prepare_entry_fixture(mode: Mode) -> std::path::PathBuf {
    use crate::systems_image_backing::Plan;
    use std::{fs, path::Path};
    let repo = Path::new(env!("CARGO_MANIFEST_DIR")).join("../..");
    let nonce = std::time::SystemTime::now()
        .duration_since(std::time::UNIX_EPOCH)
        .unwrap()
        .as_nanos();
    let work = repo.join(format!(
        "linux-kernel/.cache/x86_64/participant-entry-{}-{nonce}",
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
        let plan = if mode == Mode::Normal {
            Plan::for_entry_experiment(&actual)
        } else {
            Plan::for_entry_experiment_mode(&actual, mode)
        }
        .unwrap();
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
                "matched_final_partition_and_template":true,"source_continuation_executed":false,
                "protected_context":false,"production_qualified":false})).unwrap()).unwrap();
            let entry = contract(
                &fs::read(candidate.join("kernel.elf")).unwrap(),
                &layout,
                mode,
            )
            .unwrap();
            fs::write(
                candidate.join("participant-backing-contract.json"),
                serde_json::to_vec_pretty(&entry["backing"]).unwrap(),
            )
            .unwrap();
            fs::write(
                candidate.join("participant-entry-contract.json"),
                serde_json::to_vec_pretty(&entry).unwrap(),
            )
            .unwrap();
            eprintln!("final participant entry candidate: {}", candidate.display());
            return candidate;
        }
        actual = layout;
    }
    panic!("participant entry image did not converge; no candidate loaded");
}

#[test]
#[ignore = "requires a bounded complete native toolchain build; does not execute a VM"]
fn participant_entry_final_image_is_closed_and_declares_terminal_scope() {
    let build = prepare_entry_fixture(Mode::Normal);
    let record: serde_json::Value = serde_json::from_slice(
        &std::fs::read(build.join("participant-entry-contract.json")).unwrap(),
    )
    .unwrap();
    assert_eq!(record["terminal"], true);
    assert_eq!(record["source_continuation_executed"], false);
    assert_eq!(record["required_members"], 2);
}

#[test]
#[ignore = "requires the authorized bounded two-CPU VM and read-only GDB observations"]
fn participant_entry_runs_on_the_actual_secondary_cpu_and_retains_the_domain() {
    run_entry_fixture(Mode::Normal);
}

#[test]
#[ignore = "requires the authorized bounded VM; source-built missing acknowledgment"]
fn participant_entry_withheld_acknowledgment_times_out_and_retains_the_domain() {
    run_entry_fixture(Mode::WithholdAcknowledgment);
}

#[test]
#[ignore = "requires the authorized bounded VM; source-built late acknowledgment"]
fn participant_entry_late_acknowledgment_cannot_revive_the_poisoned_domain() {
    run_entry_fixture(Mode::LateAcknowledgment);
}

fn run_entry_fixture(mode: Mode) {
    let build = prepare_entry_fixture(mode);
    let repo = std::path::Path::new(env!("CARGO_MANIFEST_DIR")).join("../..");
    crate::systems_tail_owner::run_tail_native_fixture(
        &build,
        "participant-entry-native",
        std::process::Command::new("python3")
            .arg(repo.join("linux-kernel/labs/qemu/x86_64/participant_entry_inspect.py"))
            .arg(&build),
    );
    let result: serde_json::Value = serde_json::from_slice(
        &std::fs::read(build.join("participant-entry-observations.json")).unwrap(),
    )
    .unwrap();
    assert_eq!(result["passed"], true);
    assert_eq!(result["actual_secondary_entry"], true);
    assert_eq!(result["source_continuation_executed"], false);
    assert_eq!(result["expected_failure"], mode != Mode::Normal);
}

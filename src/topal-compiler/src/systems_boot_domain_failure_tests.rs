use super::*;
use object::{Object as _, ObjectSection as _, ObjectSymbol as _, RelocationTarget};

#[test]
fn boot_domain_failure_vectors_bind_exact_hardware_frame_normalization_and_c_abi() {
    // TOPAL-SYSTEMS-BOOT-DOMAIN-FAILURE-001. Object evidence, not native entry.
    let bytes = vector_object().unwrap();
    let record = inspect_vectors(&bytes).unwrap();
    assert_eq!(record["native_execution"], false);
    assert_eq!(record["entry_stack_bytes"], 79);
    let file = object::File::parse(bytes.as_slice()).unwrap();
    let table = file.symbol_by_name(TABLE).unwrap();
    assert_eq!(table.size(), 8192);
    let section = file
        .section_by_index(table.section_index().unwrap())
        .unwrap();
    let data = section.data().unwrap();
    let calls = section.relocations().collect::<Vec<_>>();
    assert_eq!(calls.len(), 256);
    for vector in 0..256u64 {
        let symbol = file.symbol_by_name(&vector_name(vector)).unwrap();
        assert_eq!((symbol.address(), symbol.size()), (vector * 32, 32));
        let code = &data[vector as usize * 32..(vector as usize + 1) * 32];
        assert_eq!(&code[..2], &[0xfc, 0xfa]);
        let error_word = matches!(vector, 8 | 10 | 11 | 12 | 13 | 14 | 17);
        let header = if error_word { 2 } else { 4 };
        if !error_word {
            assert_eq!(&code[2..4], &[0x6a, 0]);
        }
        assert_eq!(code[header], 0x68);
        assert_eq!(
            u32::from_le_bytes(code[header + 1..header + 5].try_into().unwrap()),
            vector as u32
        );
        assert_eq!(&code[header + 5..header + 8], &[0x48, 0x89, 0xe6]);
        assert_eq!(code[header + 8], 0xbf);
        assert_eq!(
            u32::from_le_bytes(code[header + 9..header + 13].try_into().unwrap()),
            vector as u32
        );
        assert_eq!(
            &code[header + 13..header + 18],
            &[0x48, 0x83, 0xe4, 0xf0, 0xe8]
        );
        assert_eq!(&code[header + 22..header + 24], &[0x0f, 0x0b]);
        let call = calls
            .iter()
            .find(|(at, _)| *at == vector * 32 + header as u64 + 18)
            .unwrap();
        assert_eq!(call.1.addend(), -4);
        let RelocationTarget::Symbol(index) = call.1.target() else {
            panic!("direct typed handler required")
        };
        assert_eq!(
            file.symbol_by_index(index).unwrap().name().unwrap(),
            HANDLER
        );
    }
}

#[test]
fn boot_domain_failure_vector_mutations_cannot_certify_the_compiler_object() {
    let bytes = vector_object().unwrap();
    let file = object::File::parse(bytes.as_slice()).unwrap();
    let symbol = file.symbol_by_name(TABLE).unwrap();
    let section = file
        .section_by_index(symbol.section_index().unwrap())
        .unwrap();
    let (offset, _) = section.file_range().unwrap();
    for at in [0, 2, 8 * 32 + 2, 14 * 32 + 7, 255 * 32 + 25] {
        let mut changed = bytes.clone();
        changed[offset as usize + at] ^= 1;
        assert!(inspect_vectors(&changed).is_err());
    }
}

#[test]
fn boot_domain_failure_exception_owner_preserves_bsp_recovery_and_bounds_three_stacks() {
    use layout::*;
    let slot = 0x300000;
    let gdt = boot_gdt();
    let old_idt = std::array::from_fn(|i| (i as u8).wrapping_mul(37));
    let bsp = exception_bytes(slot, 0x11000, 0x500000, gdt, &old_idt, true, true).unwrap();
    assert_eq!(
        &bsp[..48],
        &gdt.into_iter()
            .flat_map(u64::to_le_bytes)
            .collect::<Vec<_>>()
    );
    for vector in 0..256 {
        if !matches!(vector, 2 | 8) {
            assert_eq!(
                &bsp[8192 + vector * 16..8192 + (vector + 1) * 16],
                &old_idt[vector * 16..(vector + 1) * 16]
            );
        }
    }
    let available = exception_bytes(slot, 0x11000, 0x500000, gdt, &old_idt, true, false).unwrap();
    assert_eq!(
        bsp.iter()
            .zip(available.iter())
            .filter(|(a, b)| a != b)
            .count(),
        1
    );
    assert_eq!(bsp[6 * 8 + 5] ^ available[6 * 8 + 5], 2);
    let mut stacks = stack_ranges(slot).unwrap();
    stacks.sort();
    assert_eq!(stacks[0].0, slot + EXCEPTION_OFFSET + METADATA_BYTES);
    assert_eq!(stacks[2].1, slot + SLOT_BYTES);
    for (i, (start, end)) in stacks.iter().enumerate() {
        assert_eq!(end - start, STACK_BYTES);
        assert_eq!(start % 4096, 0);
        if i != 0 {
            assert_eq!(*start, stacks[i - 1].1);
        }
    }
    assert!(bsp[METADATA_BYTES as usize..].iter().all(|v| *v == 0));
    let ap = exception_bytes(slot, 0x11000, 0x500000, gdt, &old_idt, false, true).unwrap();
    for vector in 0..256 {
        assert_eq!(
            ap[8192 + vector * 16 + 4] & 7,
            if vector == 2 {
                1
            } else if vector == 8 {
                3
            } else {
                2
            }
        );
    }
}

#[test]
fn boot_domain_failure_exception_layout_refuses_wrapping_geometry_and_user_segment_changes() {
    let gdt = layout::boot_gdt();
    let idt = [0; 4096];
    for (slot, low, vectors) in [
        (u64::MAX, 0x11000, 0x500000),
        (0x300001, 0x11000, 0x500000),
        (0x300000, 0x9f000 + 4096, 0x500000),
        (0x300000, 0x11000, u64::MAX),
        (0x300000, u64::MAX - 4095, 0x500000),
        (0x300000, 0x11000, 0x300000),
    ] {
        assert!(layout::exception_bytes(slot, low, vectors, gdt, &idt, true, false).is_err());
    }
    assert!(layout::stack_ranges(u64::MAX).is_err());
    for index in 1..6 {
        let mut changed = gdt;
        changed[index] ^= 1 << 45;
        assert!(
            layout::exception_bytes(0x300000, 0x11000, 0x500000, changed, &idt, true, false)
                .is_err()
        );
    }
    let mut accessed = gdt;
    for value in &mut accessed[1..] {
        *value |= 1 << 40;
    }
    assert!(
        layout::exception_bytes(0x300000, 0x11000, 0x500000, accessed, &idt, true, false).is_ok()
    );
}

#[test]
fn boot_domain_failure_runtime_has_closed_bounded_storage_and_native_calling_convention_inputs() {
    let tools = crate::LlvmTools::discover(None).unwrap();
    let work = crate::systems_tail_publication::Scratch::new().unwrap();
    crate::systems_frame_publication::compile(RUNTIME_ROLE, &runtime(), &tools, &work.0).unwrap();
    let bytes = std::fs::read(work.0.join("boot-domain-runtime.o")).unwrap();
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
            JOURNAL,
            "topal_x86_entry_experiment_v1",
            "topal_x86_boot_processors_v1",
            "topal_x86_participant_slots_v1",
            "topal_x86_participant_root_v1",
            "topal_x86_image_boot_observation_v1",
            "topal_x86_boot_domain_vectors_v1"
        ])
    );
    assert!(file.symbol_by_name(HANDLER).is_some());
    let frames = crate::systems_library::stack_sizes(&file).unwrap();
    let bound = frames.values().map(|n| n + 8).sum::<u64>()
        + ENTRY_STACK_BYTES
        + context::TEMPORARY_STACK_BYTES;
    assert!(
        bound <= layout::STACK_BYTES,
        "fault route exceeds its own complete IST owner: {bound}"
    );
    let text = runtime();
    let handler = text
        .split("define void @topal_x86_boot_domain_fault_entry_v1")
        .nth(1)
        .unwrap()
        .split("\n}\n")
        .next()
        .unwrap();
    assert!(!handler.contains("ret void"));
    assert!(handler.contains("call void @d.park()"));
    let disassembly =
        std::fs::read_to_string(work.0.join("boot-domain-runtime-disassembly.stdout.log")).unwrap();
    let proof = inspect_runtime(&bytes, &disassembly).unwrap();
    assert_eq!(proof["acyclic"], true);
    assert_eq!(proof["conservative_stack_bytes"], bound);
    let changed = disassembly.replace("cpuid", "wrmsr");
    assert!(inspect_runtime(&bytes, &changed).is_err());
}

#[test]
fn boot_domain_failure_constructor_binds_adopted_routes_and_retains_its_clock() {
    // Compilation/closure evidence only. No CPU has adopted this component.
    let tools = crate::LlvmTools::discover(None).unwrap();
    let work = crate::systems_tail_publication::Scratch::new().unwrap();
    let text = constructor::llvm(Mode::Healthy);
    crate::systems_frame_publication::compile(CONSTRUCTOR_ROLE, &text, &tools, &work.0).unwrap();
    let proof: serde_json::Value = serde_json::from_slice(
        &std::fs::read(work.0.join(format!("{CONSTRUCTOR_ROLE}-component.json"))).unwrap(),
    )
    .unwrap();
    assert_eq!(proof["acyclic"], true);
    assert_eq!(proof["production_qualified"], false);
    assert!(proof["conservative_stack_bytes"].as_u64().unwrap() <= 8192);
    assert!(!text.contains("%prior_cfg ="));
    assert!(text.contains("call void @p.domain.ready(i64 %slot)"));
    assert!(text.contains("call void @p.domain.ready(i64 0)"));
    assert!(text.contains("%wanted_tr = select i1 %initial,i64 48,i64 32"));
    assert!(text.contains("call void @p.domain.live()"));
}

#[test]
fn boot_domain_failure_user_probe_binds_actual_source_owners_and_preserves_global_inspection() {
    use crate::systems_image_backing as backing;
    use crate::{SystemsKernelImageLayout, SystemsKernelImageRole as R, SystemsKernelImageSpan};
    let checked = crate::systems_frame_policy_binding::check(
        &backing::with_retained_image_tables(&crate::systems_frame_target::root_tests::root()),
        &crate::systems_frame_target::root_tests::input(),
    )
    .unwrap();
    let layout = SystemsKernelImageLayout {
        schema: "topal.kernel-image-layout.x86_64/1".into(),
        kernel_sha256: "compile-only".into(),
        minimum_granule: 4096,
        large_granule: 2097152,
        address_limit: 1073741824,
        spans: vec![
            SystemsKernelImageSpan {
                start: 0x200000,
                end: 0x201000,
                role: R::Immutable,
            },
            SystemsKernelImageSpan {
                start: 0x201000,
                end: 0x400000,
                role: R::Mutable,
            },
        ],
        subdivided_regions: vec![],
        image_leaf_storage_bytes: 0,
    };
    let plan = backing::Plan::for_domain_failure(&layout, Mode::UserspaceFault).unwrap();
    let (root, owners, _) =
        crate::systems_artifact::generate_image_backing_root(&checked, &plan).unwrap();
    let file = object::File::parse(root.as_slice()).unwrap();
    let mut handoffs = Vec::new();
    for section in file.sections() {
        for (_, relocation) in section.relocations() {
            if let RelocationTarget::Symbol(index) = relocation.target()
                && file.symbol_by_index(index).unwrap().name().ok() == Some(JOURNAL)
            {
                handoffs.push(relocation.addend());
            }
        }
    }
    handoffs.sort();
    assert_eq!(handoffs, vec![172, 180, 188]);
    let text = user_probe::llvm(&owners).unwrap();
    let tools = crate::LlvmTools::discover(None).unwrap();
    let work = crate::systems_tail_publication::Scratch::new().unwrap();
    crate::systems_frame_publication::compile(user_probe::ROLE, &text, &tools, &work.0).unwrap();
    let bytes = std::fs::read(work.0.join(format!("{}.o", user_probe::ROLE))).unwrap();
    let disassembly = std::fs::read_to_string(
        work.0
            .join(format!("{}-disassembly.stdout.log", user_probe::ROLE)),
    )
    .unwrap();
    assert!(super::super::participant_entry::inspect_domain(&bytes, &disassembly).is_err());
    let proof = super::super::participant_entry::inspect_user_domain(&bytes, &disassembly).unwrap();
    assert!(proof["conservative_stack_bytes"].as_u64().unwrap() <= 8192);
    assert_eq!(proof["production_qualified"], false);
    let terminal = runtime_for(Some(&owners)).unwrap();
    crate::systems_frame_publication::compile(RUNTIME_ROLE, &terminal, &tools, &work.0).unwrap();
    let terminal_proof: serde_json::Value = serde_json::from_slice(
        &std::fs::read(work.0.join(format!("{RUNTIME_ROLE}-component.json"))).unwrap(),
    )
    .unwrap();
    assert_eq!(terminal_proof["source_owner_validation"], true);
    assert_eq!(terminal_proof["context_words"], 13);
    assert!(terminal_proof["conservative_stack_bytes"].as_u64().unwrap() <= 4096);
    // TOPAL-SYSTEMS-BOOT-DOMAIN-PROVIDER-FATAL-001: closed component evidence
    // only. No constructor selects it; actual fatal/producer cases remain due.
    let role = syscall_context::ROLE;
    let selected = syscall_context::runtime(&owners).unwrap();
    crate::systems_frame_publication::compile(role, &selected, &tools, &work.0).unwrap();
    let selected_object = std::fs::read(work.0.join(format!("{role}.o"))).unwrap();
    let selected_disassembly =
        std::fs::read_to_string(work.0.join(format!("{role}-disassembly.stdout.log"))).unwrap();
    assert!(inspect_runtime(&selected_object, &selected_disassembly).is_err());
    let selected_proof = inspect_syscall_runtime(&selected_object, &selected_disassembly).unwrap();
    assert_eq!(selected_proof["syscall_kernel_context"], true);
    assert_eq!(selected_proof["syscall_call_alignment_bytes"], 8);
    assert_eq!(
        selected_proof["privileged_stack_producer"]["saved_continuation_modulo16"],
        8
    );
    assert_eq!(selected_proof["stack_allowance_bytes"], 4096);
    assert_eq!(selected_proof["source_owner_validation"], true);
    assert_eq!(selected_proof["context_words"], 13);
    assert_eq!(selected_proof["native_execution"], false);
    assert_eq!(selected_proof["public_source_initialization"], false);
    assert!(selected_proof["conservative_stack_bytes"].as_u64().unwrap() <= 4096);
    let legacy_object = std::fs::read(work.0.join(format!("{RUNTIME_ROLE}.o"))).unwrap();
    let legacy_disassembly = std::fs::read_to_string(
        work.0
            .join(format!("{RUNTIME_ROLE}-disassembly.stdout.log")),
    )
    .unwrap();
    assert!(inspect_syscall_runtime(&legacy_object, &legacy_disassembly).is_err());
    let constructor_role = syscall_context::CONSTRUCTOR_ROLE;
    crate::systems_frame_publication::compile(
        constructor_role,
        &syscall_context::constructor().unwrap(),
        &tools,
        &work.0,
    )
    .unwrap();
    let constructor_proof: serde_json::Value = serde_json::from_slice(
        &std::fs::read(work.0.join(format!("{constructor_role}-component.json"))).unwrap(),
    )
    .unwrap();
    assert_eq!(constructor_proof["production_qualified"], false);
    assert!(
        constructor_proof["conservative_stack_bytes"]
            .as_u64()
            .unwrap()
            <= 8192
    );
    let unready_work = work.0.join("early-unready-component");
    std::fs::create_dir(&unready_work).unwrap();
    crate::systems_frame_publication::compile(
        constructor_role,
        &syscall_context::constructor_unready().unwrap(),
        &tools,
        &unready_work,
    )
    .unwrap();
    let unready_proof: serde_json::Value = serde_json::from_slice(
        &std::fs::read(unready_work.join(format!("{constructor_role}-component.json"))).unwrap(),
    )
    .unwrap();
    assert_eq!(unready_proof["production_qualified"], false);
    assert_eq!(
        unready_proof["calls"][super::super::participant_entry::TARGET],
        serde_json::json!(["p.park"])
    );
    let application_work = work.0.join("ordinary-syscall-application");
    std::fs::create_dir(&application_work).unwrap();
    let application = crate::systems_user_extent::source_fixture::build_boot_domain_syscall(
        &application_work,
        &tools,
    );
    let application_binding: serde_json::Value = serde_json::from_slice(
        &std::fs::read(application_work.join("source-component.json")).unwrap(),
    )
    .unwrap();
    assert_eq!(
        application_binding["image_sha256"],
        crate::artifact::sha256(&application)
    );
    assert_eq!(application_binding["mode"], "boot-domain-syscall");
    assert!(application_binding["boot_domain"].is_null());
    assert!(application_binding["image_entry"].as_u64().is_some());
    std::fs::write(application_work.join("application.elf"), &application).unwrap();
    let repository = std::path::Path::new(env!("CARGO_MANIFEST_DIR")).join("../..");
    let reader = r#"
import json,sys
from pathlib import Path
repository,work=map(Path,sys.argv[1:])
sys.path.insert(0,str(repository/'linux-kernel/tools/user-memory'))
from boot_domain_process_producer import bind_application
component=json.loads((work/'source-component.json').read_text())
record=bind_application((work/'application.elf').read_bytes(),
    (work/'source-user.elf').read_bytes(),component,
    (repository/'linux-kernel/labs/qemu/x86_64/user_extent_boot_domain_syscall_cases.c').read_bytes())
assert record['native_execution'] is record['current_context_certified'] is False
assert record['saved_user_return_pc']==component['syscall']+14
(work/'application-binding.json').write_text(json.dumps(record,indent=2)+'\n')
"#;
    assert!(
        std::process::Command::new("python3")
            .args(["-B", "-c", reader])
            .arg(repository)
            .arg(&application_work)
            .status()
            .unwrap()
            .success()
    );
}

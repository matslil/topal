//! TOPAL-SYSTEMS-BOOT-DOMAIN-ENTRY-ANCHOR-001: static ABI checks only.
use super::*;
use object::{ObjectSection,RelocationTarget};

#[test]
fn entry_anchor_vectors_capture_before_call_and_preserve_original_frames() {
    let old=super::super::vector_object().unwrap();
    let new=vectors().unwrap();
    assert!(super::super::inspect_vectors(&old).is_ok());
    assert!(super::super::inspect_vectors(&new).is_err());
    assert!(inspect_vectors(&old).is_err());
    assert!(inspect_vectors(&new).is_ok());
    let prior=object::File::parse(old.as_slice()).unwrap();
    let selected=object::File::parse(new.as_slice()).unwrap();
    let text=selected.section_by_name(".text.topal.boot.domain.vectors").unwrap();
    let before=prior.section_by_name(".text.topal.boot.domain.vectors").unwrap().data().unwrap();
    let after=text.data().unwrap();
    assert_eq!((before.len(),after.len()),(8192,8192));
    let relocations=text.relocations().collect::<Vec<_>>();
    assert_eq!(relocations.len(),256);
    for vector in 0..256 {
        let offset=if super::super::ERROR_VECTORS.contains(&(vector as u64)) {15} else {17};
        let chunk=&after[vector*32..vector*32+32];
        assert_eq!(&chunk[offset..offset+3], &[0x4c,0x89,0xfa]);
        assert_eq!(&chunk[offset+3..offset+8], &[0x48,0x83,0xe4,0xf0,0xe8]);
        // Deleting only the raw register copy reconstructs every prior byte,
        // including its frame preparation, CALL displacement and trap/padding.
        let mut restored=chunk[..offset].to_vec();
        restored.extend_from_slice(&chunk[offset+3..]);
        restored.extend_from_slice(&[0x90;3]);
        assert_eq!(restored,&before[vector*32..vector*32+32]);
        let (at,relocation)=&relocations[vector];
        assert_eq!(*at,(vector*32+offset+8) as u64);
        assert_eq!(relocation.addend(),-4);
        let RelocationTarget::Symbol(index)=relocation.target() else {panic!("direct entry symbol required")};
        assert_eq!(selected.symbol_by_index(index).unwrap().name().unwrap(),ENTRY);
    }
    let mut altered=new.clone();
    let at=text.file_range().unwrap().0 as usize+17;
    altered[at+2]=0xf2; // R14 instead of the interrupted source anchor.
    assert!(inspect_vectors(&altered).is_err());
}

#[test]
fn entry_anchor_adapter_has_only_observation_and_unchanged_handler_calls() {
    let tools=crate::LlvmTools::discover(None).unwrap();
    let work=crate::systems_tail_publication::Scratch::new().unwrap();
    crate::systems_frame_publication::compile(ROLE,&llvm(),&tools,&work.0).unwrap();
    let bytes=std::fs::read(work.0.join(format!("{ROLE}.o"))).unwrap();
    let disassembly=std::fs::read_to_string(work.0.join(format!("{ROLE}-disassembly.stdout.log"))).unwrap();
    let proof=inspect(&bytes,&disassembly).unwrap();
    assert_eq!(proof["record_lookup"],false);
    assert_eq!(proof["returned_terminal_admission"],false);
    assert!(proof["adapter_stack_bytes"].as_u64().unwrap()<256);
    assert!(super::super::inspect_returned_writer_runtime(&bytes,&disassembly).is_err());
    assert!(super::super::inspect_syscall_runtime(&bytes,&disassembly).is_err());
    assert_eq!(contract()["raw_anchor_only"],true);
}

#[test]
fn entry_anchor_constructor_selects_only_its_gate_and_preserves_old_inspector_refusal() {
    let layout=super::super::returned_resource::tests::test_layout();
    let old=crate::systems_image_backing::Plan::for_returned_content(&layout).unwrap();
    assert!(constructor(&old).is_err());
    let plan=crate::systems_image_backing::Plan::for_entry_anchor(&layout).unwrap();
    let text=constructor(&plan).unwrap();
    assert_eq!(text.matches(&format!("call i1 @{PRESERVE}(i64 %v,i1 %bsp,i1 %other)")).count(),1);
    let tools=crate::LlvmTools::discover(None).unwrap();
    let work=crate::systems_tail_publication::Scratch::new().unwrap();
    crate::systems_frame_publication::compile(CONSTRUCTOR_ROLE,&text,&tools,&work.0).unwrap();
    let bytes=std::fs::read(work.0.join(format!("{CONSTRUCTOR_ROLE}.o"))).unwrap();
    let disassembly=std::fs::read_to_string(work.0.join(format!("{CONSTRUCTOR_ROLE}-disassembly.stdout.log"))).unwrap();
    let proof=super::super::super::participant_entry::inspect_entry_anchor(&bytes,&disassembly).unwrap();
    assert!(super::super::super::participant_entry::inspect_returned_content(&bytes,&disassembly).is_err());
    assert!(proof["conservative_stack_bytes"].as_u64().unwrap()<=8192);
    assert_eq!(proof["entry_anchor_constructor"]["bsp_probe_gate"],6);
}

#[test]
#[ignore = "requires bounded full construction; launches no VM"]
fn entry_anchor_constructs_and_preserves_preceding_writer_image() {
    let build=super::super::native_tests::prepare_entry_anchor_fixture();
    let raw=std::fs::read(build.join("boot-domain-contract.json")).unwrap();
    let contract:serde_json::Value=serde_json::from_slice(&raw).unwrap();
    assert_eq!(contract["schema"],"topal.boot-domain.entry-anchor-fixture.x86_64/1");
    assert_eq!(contract["entry_anchor"]["raw_anchor_only"],true);
    assert!(contract["entry_anchor"]["combined_runtime_stack_bytes"].as_u64().unwrap()<=4096);
    eprintln!("entry anchor build-only: {}",build.display());
    let prior=super::super::native_tests::prepare_returned_writer_fixture(
        super::super::returned_writers::Selection::Healthy);
    let repo=std::path::Path::new(env!("CARGO_MANIFEST_DIR")).join("../..");
    let reference:serde_json::Value=serde_json::from_slice(&std::fs::read(repo.join(
        "linux-kernel/tools/user-memory/results/stage-4-returned-writers.json")).unwrap()).unwrap();
    for name in ["kernel.elf","bzImage"] {
        let actual=std::fs::read(prior.join(name)).unwrap();
        let expected=&reference["cases"]["healthy"]["artifacts"][name];
        assert_eq!(crate::artifact::sha256(&actual),expected["sha256"].as_str().unwrap());
        assert_eq!(actual.len() as u64,expected["bytes"].as_u64().unwrap());
    }
    eprintln!("entry anchor unchanged writer: {}",prior.display());
}

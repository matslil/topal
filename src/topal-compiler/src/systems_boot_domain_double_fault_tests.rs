//! Component construction and decoding only; never execute the guest probe here.
use super::*;
use object::{Object, ObjectSection, ObjectSymbol};
use std::{fs, path::PathBuf, process::Command};

fn work(label: &str) -> PathBuf {
    let nonce = std::time::SystemTime::now()
        .duration_since(std::time::UNIX_EPOCH)
        .unwrap()
        .as_nanos();
    let directory = PathBuf::from(env!("CARGO_MANIFEST_DIR")).join(format!(
        "../../linux-kernel/.cache/x86_64/double-fault-{label}-{}-{nonce}",
        std::process::id()
    ));
    fs::create_dir_all(&directory).unwrap();
    directory
}

#[test]
fn double_fault_closed_probe_has_only_exact_guest_instructions_and_is_refused() {
    let bytes = probe().unwrap();
    let proof = inspect(&bytes).unwrap();
    let file = object::File::parse(bytes.as_slice()).unwrap();
    assert_eq!(file.architecture(), Architecture::X86_64);
    assert!(file.is_little_endian());
    let definitions = file.symbols().filter(|s| s.is_definition()).collect::<Vec<_>>();
    assert_eq!(definitions.len(), 1);
    let symbol = &definitions[0];
    assert_eq!(symbol.name().unwrap(), PROBE);
    assert_eq!(symbol.kind(), SymbolKind::Text);
    assert_eq!((symbol.address(), symbol.size()), (0, 12));
    assert_eq!(file.symbols().filter(|s| s.is_undefined()).count(), 0);
    let section = file.section_by_index(symbol.section_index().unwrap()).unwrap();
    // Independent literal decodes LIDT [RDI], MOV EAX,0xfff8, MOV SS,AX, UD2.
    assert_eq!(section.data().unwrap(), &[15, 1, 31, 184, 248, 255, 0, 0, 142, 208, 15, 11]);
    assert_eq!(file.sections().filter(|s| s.kind() == SectionKind::Text).count(), 1);
    assert_eq!(file.sections().map(|s| s.relocations().count()).sum::<usize>(), 0);
    let (offset, _) = section.file_range().unwrap();
    for at in 0..12 {
        let mut bad = bytes.clone();
        bad[offset as usize + at] ^= 1;
        assert!(inspect(&bad).is_err());
    }
    let mut bad = bytes.clone();
    bad[18] ^= 1; // ELF e_machine, outside the code section.
    assert!(inspect(&bad).is_err());
    let directory = work("object");
    let path = directory.join(format!("{ROLE}.o"));
    fs::write(&path, &bytes).unwrap();
    let tools = crate::LlvmTools::discover(None).unwrap();
    let error = crate::systems_tail_linked::prepare(&tools, &path, ROLE).err().unwrap();
    assert!(error.to_string().contains("unqualified object role"));
    let output = Command::new(tools.tool_path("llvm-objdump"))
        .args(["-d", "--no-show-raw-insn"])
        .arg(&path)
        .output()
        .unwrap();
    assert!(output.status.success());
    let disassembly = String::from_utf8(output.stdout).unwrap();
    assert!(disassembly.contains("lidt") && disassembly.contains("%ss") && disassembly.contains("ud2"));
    fs::write(directory.join("disassembly.txt"), disassembly).unwrap();
    fs::write(directory.join("component-proof.json"), serde_json::to_vec_pretty(
        &serde_json::json!({"passed":true,"object":proof,"changed_object_controls":13,
            "image_role_refused":true,"new_vm_runs":0,"privileged_host_execution":false})
    ).unwrap()).unwrap();
    eprintln!("double fault component: {}", directory.display());
}

#[test]
fn double_fault_alternate_idt_changes_only_gp_present_and_preserves_df_and_nmi() {
    let directory = work("idt");
    let mut cases = 0;
    let mut rejects = 0;
    for slot_index in 0..8 {
        let slot = 0x200000 + slot_index * super::super::layout::SLOT_BYTES;
        for low_index in 0..8 {
            let low = 0x1000 + low_index * 0x1000;
            for vector_index in 0..8 {
                let vectors = 0x400000 + vector_index * 0x4000;
                let original = super::super::layout::exception_bytes(
                    slot, low, vectors, super::super::layout::boot_gdt(),
                    &[0; 4096], false, true,
                ).unwrap();
                let idt = alternate_idt(slot, low, vectors).unwrap();
                let inspected = inspect_idt(&idt, slot, low, vectors).unwrap();
                assert_eq!(inspected["gates"], 256);
                let old = &original[8192..12288];
                assert_eq!(idt.len(), 4096);
                let changed = old.iter().zip(&idt).enumerate()
                    .filter(|(_, (a, b))| a != b).map(|(i, _)| i).collect::<Vec<_>>();
                assert_eq!(changed, vec![13 * 16 + 5]);
                assert_eq!(old[13 * 16 + 5] ^ idt[13 * 16 + 5], 0x80);
                for vector in 0..256 {
                    let at = vector * 16;
                    let target = vectors + vector as u64 * 32;
                    let ist = if vector == 2 { 1 } else if vector == 8 { 3 } else { 2 };
                    let attributes = if vector == 13 { 0x0e } else { 0x8e };
                    let mut expected = [0u8; 16];
                    expected[0..2].copy_from_slice(&(target as u16).to_le_bytes());
                    expected[2..4].copy_from_slice(&16u16.to_le_bytes());
                    expected[4] = ist;
                    expected[5] = attributes;
                    expected[6..8].copy_from_slice(&((target >> 16) as u16).to_le_bytes());
                    expected[8..12].copy_from_slice(&((target >> 32) as u32).to_le_bytes());
                    assert_eq!(&idt[at..at + 16], &expected);
                }
                if cases == 0 {
                    fs::write(directory.join("original-owner.bin"), &original).unwrap();
                    fs::write(directory.join("alternate-idt.bin"), &idt).unwrap();
                    // Every byte of an altered table violates the exact expected contents.
                    for at in 0..4096 {
                        let mut bad = idt.clone();
                        bad[at] ^= 1;
                        assert!(inspect_idt(&bad, slot, low, vectors).is_err());
                        rejects += 1;
                    }
                }
                cases += 1;
            }
        }
    }
    let malformed = [
        (0, 0x1000, 0x400000), (0x200001, 0x1000, 0x400000),
        (0x40000000, 0x1000, 0x400000), (u64::MAX, 0x1000, 0x400000),
        (0x200000, 0, 0x400000), (0x200000, 0x1001, 0x400000),
        (0x200000, 0xa0000, 0x400000), (0x200000, u64::MAX, 0x400000),
        (0x200000, 0x1000, 0), (0x200000, 0x1000, 0x400001),
        (0x200000, 0x1000, 0x200000), (0x200000, 0x1000, 0x208000),
        (0x200000, 0x1000, 0x40000000), (0x200000, 0x1000, u64::MAX),
    ];
    for (slot, low, vectors) in malformed {
        assert!(alternate_idt(slot, low, vectors).is_err());
    }
    assert_eq!((cases, rejects), (512, 4096));
    fs::write(directory.join("idt-proof.json"), serde_json::to_vec_pretty(
        &serde_json::json!({"passed":true,"cases":cases,"gates_checked":cases*256,
            "altered_table_rejections":rejects,"malformed_geometry_rejections":malformed.len(),
            "original_owner_sha256":crate::artifact::sha256(&fs::read(directory.join("original-owner.bin")).unwrap()),
            "alternate_idt_sha256":crate::artifact::sha256(&fs::read(directory.join("alternate-idt.bin")).unwrap()),
            "new_vm_runs":0,"owner_authority":false,"native_execution":false})
    ).unwrap()).unwrap();
    eprintln!("double fault idt: {}", directory.display());
}
